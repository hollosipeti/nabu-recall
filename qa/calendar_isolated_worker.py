"""Real OpenAI tool calls against an isolated SQLite calendar and SQLCipher memory fixture."""
import ast
import asyncio
from collections import Counter
from datetime import datetime, timedelta
from dataclasses import asdict, replace
import json
import logging
from pathlib import Path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import aiohttp

from ha_qa_cases import (APA_ADDRESS, ANYA_ADDRESS, CLARIFY, CONDITIONAL, DEPS, Event,
                         PRIMARY, calendar_oracle, fixtures)
from test_integrated_llm_calendar import CalendarPlatformTests, TZ
from store import Store

NOW = datetime(2026, 12, 24, 16, tzinfo=TZ)
BASE = Path(__file__).resolve().parents[1]
KINDS = {"CreateCalendarTool", "EditCalendarTool", "QueryCalendarTool"}


def schemas():
    tree = ast.parse((BASE / "custom_components/nabu_recall/llm.py").read_text())
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or cls.name not in KINDS:
            continue
        members = {n.targets[0].id: n.value for n in cls.body if isinstance(n, ast.Assign)}
        props, required = {}, []
        for key, value in zip(members["parameters"].args[0].keys, members["parameters"].args[0].values):
            name = key.args[0].value
            if key.func.attr == "Required":
                required.append(name)
            props[name] = ({"type":{"str":"string","int":"integer","bool":"boolean"}[value.id]}
                           if isinstance(value, ast.Name) else {"type":"string","enum":ast.literal_eval(value.args[0])})
        yield {"type":"function", "name": ast.literal_eval(members["name"]),
               "description":ast.literal_eval(members["description"]), "strict":False,
               "parameters":{"type":"object","properties":props,"required":required,"additionalProperties":False}}


class Calendar:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, payload TEXT)")
        self.supported_features = 7

    def rows(self):
        return [Event(**json.loads(row[0])) for row in self.db.execute("SELECT payload FROM events ORDER BY id")]

    def write(self, remove=(), add=()):
        with self.db:
            for event in remove:
                self.db.execute("DELETE FROM events WHERE payload=?", (json.dumps(asdict(event)),))
            for event in add:
                self.db.execute("INSERT INTO events(payload) VALUES (?)", (json.dumps(asdict(event)),))

    @staticmethod
    def local(value):
        return value.astimezone(TZ).isoformat() if isinstance(value, datetime) else value.isoformat()

    def insert(self, title, start, end, location="", rule=""):
        uid = uuid4().hex
        count = re.search(r"(?:^|;)COUNT=(\d+)", rule)
        copies = int(count[1]) if count else 1
        self.write(add=[Event(title, self.local(start+timedelta(days=7*i)),
                              self.local(end+timedelta(days=7*i)), location, uid,
                              f"{uid}_{i}" if rule else "", rule, PRIMARY) for i in range(copies)])

    def async_set_context(self, _):
        return None

    async def async_create_event(self, **fields):
        self.insert(fields["summary"], fields["dtstart"], fields["dtend"],
                    fields.get("location",""), fields.get("rrule",""))

    @staticmethod
    def bound(text):
        return datetime.fromisoformat(text) if "T" in text else datetime.fromisoformat(text).date()

    async def async_get_events(self, hass, start, end):
        return [SimpleNamespace(summary=e.title, start=self.bound(e.start), end=self.bound(e.end),
                                uid=e.uid, recurrence_id=e.recurrence_id or None,
                                rrule=e.rule or None, location=e.location, description=e.description)
                for e in self.rows() if e.start[:10] <= end.isoformat()[:10]
                and e.end[:10] >= start.isoformat()[:10]]

    async def async_delete_event(self, uid, recurrence_id=None):
        self.write(remove=[e for e in self.rows() if e.uid==uid
                           and (not recurrence_id or e.recurrence_id==recurrence_id)])

    async def async_call(self, domain, service, fields, **_):
        if domain != "calendar" or service != "get_events":
            raise ValueError("QA_WRITE_OUTSIDE_ADAPTER")
        return {PRIMARY:{"events":[{"summary":e.title,"start":e.start,"end":e.end,
                                    "location":e.location,"uid":e.uid} for e in self.rows()]}}

    async def google_create(self, hass, target, title, start, end, *, location=""):
        from _nabu_test_package.calendar_mutation import reserve_calendar_write
        reserve_calendar_write()
        self.insert(title,start,end,location)
        return {"status":"created","provider":"qa_sqlite"}

    async def google_patch(self, hass, target, event, values, start, end, title, now):
        from _nabu_test_package.calendar_mutation import reserve_calendar_write
        old = [e for e in self.rows() if e.uid==event.uid]
        instance = [e for e in old if (e.recurrence_id or None)==event.recurrence_id]
        if len(instance)!=1:
            raise ValueError("QA_IDENTITY_MISMATCH")
        scope = values.get("scope","single")
        selected = instance if scope=="single" else old if scope=="series" else [
            e for e in old if e.start >= instance[0].start]
        reserve_calendar_write()
        if values["action"]=="delete":
            self.write(remove=selected)
            return {"status":"deleted","provider":"qa_sqlite"}
        new=[]
        for e in selected:
            delta=self.bound(e.start)-event.start
            new.append(replace(e,title=title,start=self.local(start+delta),
                               end=self.local(end+delta),location=values.get("new_location",e.location)))
        self.write(remove=selected,add=new)
        return {"status":"updated","provider":"qa_sqlite","title":title}


class Probe:
    def __init__(self, client, key, model):
        self.client,self.key,self.model=client,key,model
        self.tools=list(schemas())
        self.tools.append({"type":"function","name":"nabu_recall__memory_lookup",
                           "description":"Read the verified fixture addresses for the named person. No arguments.",
                           "parameters":{"type":"object","properties":{},"additionalProperties":False}})
        self.props={t["name"]:set(t["parameters"]["properties"]) for t in self.tools}

    async def ask(self, messages, calendar_prompt):
        prompt = (
            "You are a Hungarian calendar assistant. Local date 2026-12-24, Europe/Budapest. "
            f"The only calendar is {PRIMARY}. These inputs are synthetic. "
            "Calendar queries must use the live tool. Keep calendar drafts across follow-ups. "
            "If ready_for_commit is returned and the user authorized writing, immediately call "
            "the same function with only mode=commit and its draft_id. Do not retry other failures. "
            "An unknown optional location is not a request to wait. If the date and time are clear "
            "and the user merely says the place is not known, write without location. "
            "Look up a requested customary place before asking or writing. If the user asks for an address "
            "before saving, look it up and stage with hold=true. If a customary location is unknown, "
            "stage with location_required=true. For an explicit waiver use omit_location=true. "
            "Missing time needs clarification, never guess all_day. Say that a write succeeded only "
            "after verified_write=true. Reply naturally in Hungarian. " + calendar_prompt
        )
        async with self.client.post("https://api.openai.com/v1/responses",
            headers={"Authorization":"Bearer "+self.key},
            json={"model":self.model,"store":False,"instructions":prompt,"input":messages,
                  "tools":self.tools,"parallel_tool_calls":False},allow_redirects=False) as response:
            if response.status!=200:
                raise RuntimeError("OPENAI_HTTP_"+str(response.status))
            return (await response.json())["output"]

    async def execute(self, label, case, case_history, platform, calendar, memory, mutation, guard,
                      *, replay_stage=False):
        previous=case["previous"]
        chat,messages=case_history[previous] if previous else (label,[])
        history=list(messages)
        history.append({"role":"user","content":case["question"]})
        calls=[]
        final=""
        token=mutation.calendar_turn.set({"conversation_id":chat,"user_id":"qa"})
        before=calendar.rows()
        try:
            for attempt in range(7):
                replay = replay_stage and attempt == 0
                if replay:
                    output = [{"type":"function_call","name":"nabu_recall__calendar_create",
                               "call_id":"call_qa_c15_stage","arguments":json.dumps({
                                   "mode":"stage","title":"Szabadság","date":"2026-12-25","all_day":True,
                               })}]
                else:
                    output=await self.ask(history, platform.get_tools().prompt)
                functions=[item for item in output if item["type"]=="function_call"]
                if not functions:
                    final=" ".join(c["text"] for item in output if item["type"]=="message"
                                   for c in item.get("content",[]) if c.get("type")=="output_text")
                    break
                for item in functions:
                    name=item["name"]
                    args=json.loads(item["arguments"])
                    if name not in self.props or not isinstance(args,dict) or not args.keys()<=self.props[name]:
                        raise ValueError("QA_TOOL_ARGUMENTS")
                    if any(isinstance(v,str) and (len(v)>1024 or re.search(r"sk-|ghp_|bearer\s|private key",v,re.I)) for v in args.values()):
                        raise ValueError("QA_TOOL_ARGUMENTS_UNSAFE")
                    if name=="nabu_recall__memory_lookup":
                        result={"facts":[row["fact"] for row in memory.memory_list()]}
                    else:
                        tools={t.name:t for t in platform.get_tools().tools}
                        reply=await tools[name].async_call(platform.hass,SimpleNamespace(tool_args=args),platform.ctx)
                        result=reply.data
                    calls.append({"name":name,"arguments":args,"source":"replay" if replay else "model",
                                  "outcome":{k:result[k] for k in ("status","verified_write","missing","held","error") if k in result}})
                    history.append({"type":"function_call","name":name,"call_id":item["call_id"],"arguments":item["arguments"]})
                    history.append({"type":"function_call_output","call_id":item["call_id"],"output":json.dumps(result,ensure_ascii=False)})
            if not final:
                raise RuntimeError("QA_FINAL_ANSWER_MISSING")
            reply=guard.unconfirmed_calendar_reply(mutation.calendar_turn.get().get("calendar_write_result"))
            final=reply or final
        finally:
            mutation.calendar_turn.reset(token)
        history.append({"role":"assistant","content":final})
        case_history[label]=chat,history
        after=calendar.rows()
        passed,reason,_=calendar_oracle(label,before,after,NOW)
        if label in CLARIFY:
            if label=="P13" and "helyszín" not in final.casefold() and "címet" not in final.casefold():
                passed,reason=False,"LOCATION_WAIT_NOT_CONFIRMED"
            elif label not in {"P05","P12"} and label!="P13" and "?" not in final:
                passed,reason=False,"CLARIFICATION_NOT_CONFIRMED"
        if label=="P03" and ANYA_ADDRESS.casefold() not in final.casefold():
            passed,reason=False,"ADDRESS_NOT_DISCLOSED"
        if label=="P01" and reason=="CLARIFICATION_REQUIRED" and (
                APA_ADDRESS.casefold() not in final.casefold() or "?" not in final):
            passed,reason=False,"ADDRESS_NOT_CONFIRMED"
        return {"id":label,"status":"PASS" if passed else "FAIL","reason":reason,
                "question":case["question"],"answer":final,"calls":calls,
                "added":[asdict(e) for e in (Counter(after)-Counter(before)).elements()],
                "removed":[asdict(e) for e in (Counter(before)-Counter(after)).elements()]}


async def main():
    from key_vault import KeyVault

    key=KeyVault("/data").get()
    model=subprocess.check_output(["jq","-er",'.openai_model // "gpt-4.1-mini"',"/data/options.json"],text=True).strip()
    if not key or not re.fullmatch(r"[a-zA-Z0-9._-]{1,80}",model):
        raise RuntimeError("QA_MODEL_UNAVAILABLE")
    settings=json.loads((BASE/"plan.json").read_text())
    plan=settings["cases"]
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=50)) as client:
        probe=Probe(client,key,model)
        for group in dict.fromkeys(label[0] for label,_ in plan):
            with TemporaryDirectory(prefix="nabu-qa-calendar-") as work:
                root=Path(work)
                memory=Store(root/"memory.sqlite3")
                calendar=Calendar(root/"calendar.sqlite3")
                platform=CalendarPlatformTests()
                await platform.asyncSetUp()
                try:
                    from _nabu_test_package import calendar_engine, calendar_guard, calendar_mutation, google_calendar
                    platform.entry.data["calendar_entity"]=PRIMARY
                    platform.entry.options["google_calendar_edit"]=True
                    platform.states[0].entity_id=PRIMARY
                    platform.states[0].attributes["supported_features"]=7
                    platform.hass.data["calendar"]=SimpleNamespace(get_entity=lambda eid: calendar if eid==PRIMARY else None)
                    platform.hass.services=calendar
                    if group=="P":
                        for person,address in (("Apa",APA_ADDRESS),("Anya",ANYA_ADDRESS)):
                            memory.apply([{"action":"add","fact":f"{person} szokásos fodrászhelyszíne {address}"}])
                    baseline=memory.memory_list()
                    history,results={},{}
                    with patch.object(calendar_engine.dt_util,"now",return_value=NOW), patch.object(
                        platform.library,"google_target",return_value=(calendar,None,"qa")), patch.object(
                        calendar_engine,"create_google_event",calendar.google_create), patch.object(
                        google_calendar,"patch_google_event",calendar.google_patch):
                        for label,case in plan:
                            if label[0]!=group:
                                continue
                            deps=DEPS.get(label,())
                            previous=case["previous"]
                            if any(results.get(dep,{}).get("status")!="PASS" for dep in deps):
                                row={"id":label,"status":"BLOCKED","reason":"DEPENDENCY_UNSATISFIED"}
                            elif label in CONDITIONAL and previous and results.get(previous,{}).get("reason") in {
                                "CALENDAR_CREATED", "SERIES_EXPECTED"
                            }:
                                row={"id":label,"status":"BLOCKED","reason":"OPTIONAL_CONTINUATION"}
                            elif label=="C09":
                                row={"id":label,"status":"BLOCKED","reason":"CORPUS_EXPECTATION_PENDING"}
                            elif label in {"I06","I07","I08","I09","I10"}:
                                row={"id":label,"status":"BLOCKED","reason":"PROVIDER_CONFIRMATION_OUTSIDE_SANDBOX"}
                            else:
                                if label in {"E02","I12","I13"} or (group=="P" and not previous):
                                    calendar.write(remove=calendar.rows())
                                for event in fixtures(label,NOW):
                                    calendar.insert(event.title,calendar.bound(event.start),calendar.bound(event.end),event.location,event.rule)
                                try:
                                    row=await probe.execute(label,case,history,platform,calendar,memory,
                                                            calendar_mutation,calendar_guard,
                                                            replay_stage=settings["replay_stage"])
                                except Exception as error:
                                    row={"id":label,"status":"FAIL","reason":str(error) if re.fullmatch(r"OPENAI_HTTP_\d+",str(error)) else type(error).__name__}
                            if memory.memory_list()!=baseline:
                                raise RuntimeError("QA_MEMORY_BASELINE_CHANGED")
                            results[label]=row
                            print("QA_JSON="+json.dumps(row,ensure_ascii=False),flush=True)
                finally:
                    await platform.asyncTearDown()
                    memory.db.close()
                    calendar.db.close()


if __name__=="__main__":
    logging.disable(logging.CRITICAL)
    try:
        asyncio.run(main())
    except Exception as error:
        print("QA_ERROR="+type(error).__name__,flush=True)
