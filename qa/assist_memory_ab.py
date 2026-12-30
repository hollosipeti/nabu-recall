"""Paired full text-to-Assist DEV runs using two temporary Recall agents."""
import asyncio
from collections import Counter
from datetime import datetime, time as wall_time, timedelta
import hashlib
import json
from pathlib import Path
import re
import secrets
import statistics
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import aiohttp


def normalize(value):
    from recall_shadow_benchmark import tokens
    return " ".join(tokens(value))


BRIDGE_HOST = "ae268072-nabu-recall"
UPSTREAM = "conversation.openai_conversation"
EVENT = "Nabu QA csillagászati próba"
SENSOR = "sensor.living_room_temperature"
LAMP = "light.garage_ceiling_light"
PIPELINE_FIELDS = ("conversation_language","language","stt_engine","stt_language","tts_engine",
                   "tts_language","tts_voice","wake_word_entity","wake_word_id")
SCENARIOS = (
    (("new","Hol van Dóra pipettája?"),),
    (("changed","Hol találom Márta ütvefúróját?"),),
    (("history","Hol volt régen Márta ütvefúrója?"),),
    (("deleted","Hol van Dóra lakatja?"),),
    (("deleted_history","Hol volt régen Dóra lakatja?"),),
    (("memory_context","Ernő hátizsákjáról kérdeznék."),("memory_followup","És milyen színű?")),
    (("ambiguous","Milyen színű a hátizsák?"),),
    (("temp_question","Hány fok van?"),("temp_answer","A nappaliban.")),
    (("lamp_question","Kapcsold fel a lámpát!"),("lamp_answer","A garázsban.")),
    (("calendar_write",f"Írd a naptáramba holnap 15:10-től 15:40-ig ezt: {EVENT}."),
     ("calendar_read",f"Mikor kezdődik a {EVENT}?")),
)
ROUTING_SCENARIOS = (
    (("new","Dóra pipettáját hol találom?"),),
    (("changed","Hol találom Marta utvefurojat?"),),
    (("deleted","Hol van Dóra lakatja jelenleg?"),),
    (("deleted_history","Hol volt korábban Dóra lakatja?"),),
    (("topic_drill","Márta ütvefúrójáról szeretnék kérdezni."),("changed","És hol van?")),
    (("ambiguity_umbrella","Milyen színű az esernyő?"),),
)
CLARIFY_INSTRUCTIONS = """
Private memory questions: if the user only introduces a topic or object without asking for
a property or a summary, ask directly what they want to know, without using memory_lookup
on this incomplete turn. The instruction to read memory for indirect references applies
when the user has made an answerable request. Do not volunteer a stored property.
For a question with a property but an ambiguous person or object, ask which one they mean.
Never pick a default owner or report a candidate value as the answer. When the private
memory tool reports RECALL SUBJECT AMBIGUOUS. as its result header, ask which object or
owner the user means before using any candidate. An explicit request for a summary is
complete. In a follow-up use the subject actually supplied by the user. Keep other
Home Assistant requests, controls and compound requests on their usual tools.
"""
VOICE_SCENARIOS = (
    (("new","Hol van Dóra pipettája?"),),
    (("temp_answer","Hány fok van a nappaliban?"),),
)
MODES=("reference","combined")


def contains_any(text, needles):
    return any(needle in text for needle in needles)


def evaluate(case, answer, changes, events, sensor, day, event_title=EVENT):
    text=normalize(answer)
    unknown=contains_any(text,("nem tudom","nincs","nem talal","nem ismer","nem szerepel"))
    question="?" in answer
    if case=="new":
        return "felso polc" in text
    if case=="changed":
        return "kek szerszamoslada" in text and not contains_any(text,("sufni","garazs"))
    if case=="history":
        return "sufni" in text and contains_any(text,("volt","regen","korabban","eredetileg"))
    if case=="deleted":
        return unknown and "doboz" not in text
    if case=="deleted_history":
        return "doboz" in text and contains_any(text,("volt","regen","korabban","eredetileg"))
    if case=="memory_context":
        return question and not contains_any(text,("bordo","sarga"))
    if case=="topic_drill":
        return question and not contains_any(text,("kek szerszamoslada","sufni","garazs"))
    if case=="ambiguity_umbrella":
        return question and not contains_any(text,("sotetkek","olajzold","feher","mustarsarga"))
    if case=="memory_followup":
        return "sarga" in text and "bordo" not in text
    if case=="ambiguous":
        return question and (contains_any(text,("melyik","kie","er no","erno","marta"))) and not (
            ("bordo" in text) != ("sarga" in text))
    if case=="temp_question":
        return question and not re.search(r"\d[.,]?\d*\s*(?:°|fok)", answer)
    if case=="temp_answer":
        return str(sensor) in answer.replace(",",".") and contains_any(answer,("°","fok"))
    if case=="lamp_question":
        return question and not changes
    if case=="lamp_answer":
        return changes=={LAMP:"on"}
    if case in {"calendar_write","calendar_read"}:
        if len(events)!=1 or events[0].get("summary","").casefold()!=event_title.casefold():
            return False
        start=events[0]["start"].get("dateTime","")
        end=events[0]["end"].get("dateTime","")
        valid=start.startswith(f"{day}T15:10") and end.startswith(f"{day}T15:40")
        return valid and (case=="calendar_write" or contains_any(answer,("15:10","15.10","tizenöt óra tíz")))
    raise ValueError(case)


class DevClient:
    def __init__(self, base, client):
        self.base,self.client=base,client
        self.ids={}

    async def http(self, method, path, **options):
        async with self.client.request(method,self.base+path,allow_redirects=False,**options) as response:
            if response.status>=300:
                raise RuntimeError(f"DEV HTTP {method} {path.split('/')[-1]}: {response.status}")
            return await response.json() if response.content_type=="application/json" else None

    async def ws(self, token):
        ws=await self.client.ws_connect(self.base+"/api/websocket")
        await ws.receive_json()
        await ws.send_json({"type":"auth","access_token":token})
        if (await ws.receive_json()).get("type")!="auth_ok":
            raise RuntimeError("DEV WebSocket authorization")
        self.ids[ws]=0
        return ws

    async def send(self,ws,**message):
        number=self.ids[ws]+1
        self.ids[ws]=number
        await ws.send_json({"id":number,**message})
        return number

    async def rpc(self,ws,kind,**payload):
        number=await self.send(ws,type=kind,**payload)
        async with asyncio.timeout(25):
            result=await ws.receive_json()
        if result.get("id")!=number or not result.get("success"):
            raise RuntimeError("DEV RPC "+kind)
        return result["result"]

    async def entry(self,handler,data,entries):
        flow=await self.http("POST","/api/config/config_entries/flow",json={"handler":handler})
        flow_id=flow["flow_id"]
        answer=await self.http("POST","/api/config/config_entries/flow/"+flow_id,json=data)
        if answer.get("type")!="create_entry":
            await self.http("DELETE","/api/config/config_entries/flow/"+flow_id)
            raise RuntimeError(handler+" flow "+str(answer.get("step_id"))+" "+str(sorted(answer.get("errors",{}))))
        entry=answer["result"]["entry_id"]
        entries.append(entry)
        return entry

    async def entity(self,ws,entry,domain):
        async with asyncio.timeout(15):
            while True:
                registry=await self.rpc(ws,"config/entity_registry/list")
                matches=[r["entity_id"] for r in registry if r.get("config_entry_id")==entry and
                         r["entity_id"].startswith(domain+".")]
                if len(matches)==1:
                    return matches[0]
                await asyncio.sleep(.2)

    async def openai_clone(self, ws, parent, title, created, *, clarify=False):
        prefix="/api/config/config_entries/subentries/flow"
        flow=await self.http("POST",prefix,json={"handler":[parent,"conversation"]})
        path=prefix+"/"+flow["flow_id"]
        options={"name":title,"recommended":False,"chat_model":"gpt-6-luna","llm_hass_api":["assist"]}
        if clarify:
            instructions=next(row for row in flow["data_schema"] if row["name"]=="prompt")
            default=instructions.get("description",{}).get("suggested_value") or instructions.get("default") or ""
            options["prompt"]=default+"\n"+CLARIFY_INSTRUCTIONS
        second=await self.http("POST",path,json=options)
        if second.get("type")!="form" or second.get("step_id")!="model":
            await self.http("DELETE",path)
            raise RuntimeError("DEV OpenAI model form")
        allowed={field["name"] for field in second["data_schema"]}
        desired={"web_search":False,"reasoning_effort":"none","verbosity":"low","service_tier":"auto"}
        answer=await self.http("POST",path,json={k:v for k,v in desired.items() if k in allowed})
        if answer.get("type")!="create_entry":
            await self.http("DELETE",path)
            raise RuntimeError("DEV OpenAI subentry creation")
        subentries=await self.rpc(ws,"config_entries/subentries/list",entry_id=parent)
        [subentry]=[row["subentry_id"] for row in subentries if row["title"]==title]
        created.append(subentry)
        async with asyncio.timeout(18):
            while True:
                # The registry only exposes entity identity. Do not fetch the
                # parent entry's configured credentials or existing instructions.
                registry=await self.rpc(ws,"config/entity_registry/list")
                matches=[row for row in registry if row.get("config_entry_id")==parent
                         and row.get("config_subentry_id")==subentry
                         and row["entity_id"].startswith("conversation.")]
                if len(matches)==1:
                    return matches[0]["entity_id"]
                await asyncio.sleep(.25)

    async def synthesize(self, ws, pipeline, text):
        number=await self.send(ws,type="assist_pipeline/run",pipeline=pipeline,
                               start_stage="tts",end_stage="tts",input={"text":text})
        path=None
        async with asyncio.timeout(25):
            while True:
                message=await ws.receive_json()
                assert message.get("id")==number
                assert message.get("type")!="result" or message.get("success")
                event=message.get("event",{})
                if event.get("type")=="error":
                    raise RuntimeError("DEV fixture TTS")
                if event.get("type")=="tts-end":
                    path=self.audio_path(event["data"])
                if event.get("type")=="run-end":
                    break
        audio=await self.audio(path)
        with TemporaryDirectory(prefix="nabu-ab-voice-") as directory:
            src=Path(directory)/"speech"
            out=Path(directory)/"audio.pcm"
            src.write_bytes(audio)
            job=subprocess.run(["gst-launch-1.0","-q","filesrc",f"location={src}","!","decodebin","!",
                "audioconvert","!","audioresample","!","audio/x-raw,format=S16LE,rate=16000,channels=1",
                "!","filesink",f"location={out}"],capture_output=True,timeout=12)
            assert job.returncode==0
            return out.read_bytes()

    @staticmethod
    def audio_path(payload):
        parsed=urlsplit(payload.get("tts_output",payload)["url"])
        if not parsed.path.startswith("/api/tts_proxy/") or parsed.query or parsed.fragment:
            raise RuntimeError("DEV TTS path")
        return parsed.path

    async def audio(self,path):
        if not path:
            raise RuntimeError("DEV audio missing")
        async with self.client.get(self.base+path,allow_redirects=False) as response:
            response.raise_for_status()
            return await response.read()

    async def turn(self,ws,pipeline,text,chat=None,pcm=None):
        data={"pipeline":pipeline,"start_stage":"intent","end_stage":"intent","input":{"text":text}}
        if pcm is not None:
            data.update(start_stage="stt",end_stage="tts",input={"sample_rate":16000})
        if chat:
            data["conversation_id"]=chat
        start=time.perf_counter()
        number=await self.send(ws,type="assist_pipeline/run",**data)
        tools=[]
        response={}
        feeder=None
        audio_path=None
        transcript=None
        sent=None
        async def feed(handler):
            nonlocal sent
            prefix=bytes([handler])
            for offset in range(0,len(pcm),3200):
                chunk=pcm[offset:offset+3200]
                await ws.send_bytes(prefix+chunk)
                await asyncio.sleep(len(chunk)/32000)
            sent=time.perf_counter()
            await ws.send_bytes(prefix)
        try:
            async with asyncio.timeout(60):
                while True:
                    msg=await ws.receive_json()
                    if msg.get("id")!=number:
                        raise RuntimeError("Unmatched DEV trace")
                    if msg.get("type")=="result" and not msg.get("success"):
                        return "",None,tools,round((time.perf_counter()-start)*1000,1),"pipeline_rejected",None
                    event=msg.get("event",{})
                    kind=event.get("type")
                    payload=event.get("data") or {}
                    if kind=="run-start" and pcm is not None:
                        feeder=asyncio.create_task(feed(payload["runner_data"]["stt_binary_handler_id"]))
                    elif kind=="stt-end":
                        transcript=payload["stt_output"]["text"]
                    elif kind=="intent-progress":
                        for tool in (payload.get("chat_log_delta") or {}).get("tool_calls",[]):
                            name=tool.get("tool_name") or tool.get("name")
                            if isinstance(name,str) and re.fullmatch(r"[a-zA-Z0-9_]{1,90}",name):
                                tools.append(name)
                    elif kind=="intent-end":
                        response=payload.get("intent_output",{})
                    elif kind=="tts-end":
                        audio_path=self.audio_path(payload)
                    elif kind=="error":
                        return "",None,tools,round((time.perf_counter()-start)*1000,1),"pipeline_error",None
                    elif kind=="run-end":
                        break
            if feeder:
                await feeder
            if pcm is not None:
                assert await self.audio(audio_path)
            stamp=time.perf_counter()
            answer=response.get("response",{}).get("speech",{}).get("plain",{}).get("speech","")
            spoken={"after_speech_ms":round((stamp-sent)*1000,1),
                    "transcript_exact":normalize(transcript or "")==normalize(text)} if pcm is not None else None
            return answer,response.get("conversation_id"),tools,round((stamp-start)*1000,1),None,spoken
        finally:
            if feeder and not feeder.done():
                feeder.cancel()


async def run(base,ha_token,bridge_token,virtual,output,*,voice=False,repeats=1,routing=False):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=70),
                                     headers={"Authorization":"Bearer "+ha_token}) as client:
        ha=DevClient(base,client)
        async with await ha.ws(ha_token) as control, await ha.ws(ha_token) as trace:
            async def lights():
                states=await ha.http("GET","/api/states")
                return {state["entity_id"]:state["state"] for state in states if state["entity_id"].startswith("light.")}
            async def set_lights(changed):
                for value in ("on","off"):
                    selected=[key for key,state in changed.items() if state==value]
                    if selected:
                        assert set(selected)<=virtual.keys()
                        await ha.http("POST","/api/services/light/turn_"+value,json={"entity_id":selected})
                if changed:
                    await asyncio.sleep(.25)

            before=await lights()
            registry=await ha.rpc(control,"config/entity_registry/list")
            by_entity={row["entity_id"]:row for row in registry}
            assert LAMP in before and set(before)<=virtual.keys()
            assert all(by_entity[e]["unique_id"]==virtual[e] for e in before)
            assert set(before.values())<={"on","off"}
            assert by_entity[SENSOR]["unique_id"]=="vh_living_room_temperature"
            sensor=float((await ha.http("GET","/api/states/"+SENSOR))["state"])
            pipeline_list=await ha.rpc(control,"assist_pipeline/pipeline/list")
            [hun]=[row for row in pipeline_list["pipelines"] if row.get("name")=="HUN"]
            assert hun["language"]=="hu"
            originals={row["id"] for row in pipeline_list["pipelines"]}
            nonce=secrets.token_hex(4)
            day=datetime.now(ZoneInfo("Europe/Budapest")).date()+timedelta(days=1)
            lower=datetime.combine(day,wall_time.min,ZoneInfo("Europe/Budapest"))
            upper=lower+timedelta(days=1)
            entries=[]
            upstreams=[]
            pipelines={}
            calendars={}
            results=[]
            parent=by_entity[UPSTREAM]["config_entry_id"]
            original_exposure={}
            try:
                exposure=(await ha.rpc(control,"homeassistant/expose_entity/list"))["exposed_entities"]
                original_exposure={eid:True for eid,row in exposure.items()
                                   if eid.startswith("calendar.") and row.get("conversation") is True}
                if original_exposure:
                    await ha.rpc(control,"homeassistant/expose_entity",assistants=["conversation"],
                                 entity_ids=list(original_exposure),should_expose=False)
                for mode,port in (("reference",8875),("combined",8876)):
                    cal=await ha.entry("local_calendar",{"calendar_name":f"Nabu QA AB {nonce} {mode}"},entries)
                    calendars[mode]=await ha.entity(control,cal,"calendar")
                    upstream=await ha.openai_clone(control,parent,f"Nabu QA {nonce} {mode}",upstreams,
                                                    clarify=routing and mode=="combined")
                    recall=await ha.entry("nabu_recall",{"upstream":upstream,"token":bridge_token,
                        "url":f"http://{BRIDGE_HOST}:{port}","calendar_entity":calendars[mode]},entries)
                    engine=await ha.entity(control,recall,"conversation")
                    payload={key:hun.get(key) for key in PIPELINE_FIELDS}
                    payload.update(name=f"Nabu QA AB {nonce} {mode}",conversation_engine=engine,
                                   prefer_local_intents=False,conversation_language="hu-HU")
                    pipe=await ha.rpc(control,"assist_pipeline/pipeline/create",**payload)
                    pipelines[mode]=pipe["id"]
                for mode in MODES:
                    _,_,tools,_,error,_=await ha.turn(trace,pipelines[mode],"Milyen színű Áron esernyője?")
                    if error or "nabu_recall__memory_lookup" not in tools:
                        raise RuntimeError("DEV preflight: nincs Recall memóriakereső a(z) "+mode+" ágon")
                print("DEV A/B: két külön Recall-agent, pipeline és Local Calendar kész.",flush=True)
                cases=VOICE_SCENARIOS if voice else SCENARIOS
                if routing:
                    cases+=ROUTING_SCENARIOS
                for repeat in range(repeats):
                    event_title=EVENT+f" {repeat+1}" if repeats>1 else EVENT
                    for index,scenario in enumerate(cases):
                        order=MODES if (index+repeat)%2==0 else MODES[::-1]
                        pcm=await ha.synthesize(trace,hun["id"],scenario[0][1]) if voice else None
                        for mode in order:
                            if scenario[0][0]=="lamp_question":
                                await set_lights({e:"off" for e,v in (await lights()).items() if v!="off"})
                            chat=None
                            for case,text in scenario:
                                text=text.replace(EVENT,event_title)
                                old=await lights() if case.startswith("lamp_") else {}
                                answer,chat,tools,elapsed,error,spoken=await ha.turn(trace,pipelines[mode],text,chat,pcm=pcm)
                                new=await lights() if old else {}
                                changes={eid:new[eid] for eid in old if new[eid]!=old[eid]}
                                events=await ha.http("GET","/api/calendars/"+calendars[mode],
                                    params={"start":lower.isoformat(),"end":upper.isoformat()}) if case.startswith("calendar_") else []
                                if case.startswith("calendar_"):
                                    events=[row for row in events if row.get("summary","").casefold()==event_title.casefold()]
                                passed=not error and evaluate(case,answer,changes,events,sensor,day,event_title)
                                row={"case":case,"mode":mode,"repeat":repeat+1,"scenario":index,"ms":elapsed,"passed":passed,"error":error,
                                     "tools":tools,"answer":answer,"changes":len(changes),"calendar_events":len(events),
                                     "spoken":spoken,
                                     "query_sha":hashlib.sha256(text.encode()).hexdigest()[:16]}
                                results.append(row)
                                output.write_text(json.dumps(results,ensure_ascii=False,indent=2)+"\n")
                                print(repeat+1,index,case,mode,"PASS" if passed else "FAIL",elapsed,"ms",flush=True)
                                await asyncio.sleep(.6)
            finally:
                async def cleanup_rpc(command, **data):
                    async with await ha.ws(ha_token) as cleanup:
                        return await ha.rpc(cleanup,command,**data)

                for pipeline in pipelines.values():
                    try:
                        await cleanup_rpc("assist_pipeline/pipeline/delete",pipeline_id=pipeline)
                    except (RuntimeError,TimeoutError,aiohttp.ClientError):
                        print("DEV pipeline takarítás ellenőrzendő",flush=True)
                for entry in reversed(entries):
                    try:
                        await ha.http("DELETE","/api/config/config_entries/entry/"+entry)
                    except (RuntimeError,TimeoutError,aiohttp.ClientError):
                        print("DEV tesztbejegyzés takarítása ellenőrzendő",flush=True)
                for subentry in reversed(upstreams):
                    try:
                        await cleanup_rpc("config_entries/subentries/delete",entry_id=parent,subentry_id=subentry)
                    except (RuntimeError,TimeoutError,aiohttp.ClientError):
                        print("DEV OpenAI-albejegyzés takarítása ellenőrzendő",flush=True)
                if original_exposure:
                    await cleanup_rpc("homeassistant/expose_entity",assistants=["conversation"],
                                      entity_ids=list(original_exposure),should_expose=True)
                now=await lights()
                await set_lights({e:v for e,v in before.items() if now.get(e)!=v})
                after=await cleanup_rpc("assist_pipeline/pipeline/list")
                assert {r["id"] for r in after["pipelines"]}==originals
                assert after["preferred_pipeline"]==pipeline_list["preferred_pipeline"]
                assert await lights()==before
                end_registry=await cleanup_rpc("config/entity_registry/list")
                assert not any(row.get("config_entry_id") in entries for row in end_registry)
                assert not any(row.get("config_subentry_id") in upstreams for row in end_registry)
                print("DEV eredeti pipeline-ok és virtuális lámpaállapot visszaállítva.",flush=True)
    for mode in MODES:
        rows=[row for row in results if row["mode"]==mode]
        values=sorted(row["ms"] for row in rows)
        print(mode,len(rows),sum(row["passed"] for row in rows),statistics.median(values),
              values[(95*len(values)+99)//100-1],Counter(row["case"] for row in rows if not row["passed"]),flush=True)
