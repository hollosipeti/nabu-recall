"""Opt-in real APP retrieval benchmark in an isolated temporary database.

No HA, no production database, no calendar/tools. Uses the actual server.recall
and AI search/selection, then the synthetic upstream answer probe.
"""
import argparse
import asyncio
import json
import os
import pathlib
import sys
import tempfile
import time
from types import SimpleNamespace

from context_runner import cases, call_model, summarize, revision, ROOT


async def run_case(server, case, model, key, *, answer_call=call_model, mutate=False, learn=False):
    # Each case receives a fresh encrypted database and independent history.
    from store import Store
    with tempfile.TemporaryDirectory(prefix="recall-qa-case-") as tmp:
        previous = server.store
        server.store = Store(pathlib.Path(tmp) / "synthetic.sqlite3")
        try:
            old_fact = case["history"][0]["content"]
            source_id = server.store.add_turn(old_fact, old_fact, "qa-synthetic")
            current = next((line[6:] for line in case["context"].splitlines()
                            if line.startswith("Fact: ")), None)
            history = case["history"]
            if learn:
                await server.process_pending()
                learned = server.store.memory_list()
                # Exact synthetic fixture contract, not general semantic equivalence.
                if (len(learned) != 1 or learned[0]["fact"].rstrip(". ") != old_fact.rstrip(". ")
                        or learned[0]["source_turn"] != source_id or server.store.pending()):
                    raise RuntimeError("Incorrect learned memory or provenance")
            if mutate and case["category"] in ("updated","deleted"):
                if not learn:
                    server.store.apply([{"action":"add","fact":old_fact}])
                async def command():
                    return {"utterance":history[2]["content"],"conversation_id":"qa-synthetic"}
                result = await server.manage(SimpleNamespace(json=command))
                outcome = json.loads(result.text)
                expected_action = "update" if case["category"] == "updated" else "delete"
                if outcome.get("status") != "confirmed" or outcome.get("action") != expected_action:
                    raise RuntimeError("Management not confirmed")
                actual_facts = [m["fact"] for m in server.store.memory_list()]
                if actual_facts != ([current] if current else []):
                    raise RuntimeError("Incorrect committed memory state")
                # Use real committed operation, not a prewritten success marker.
                effects = outcome.get("effects", [])
                reply = outcome["message"]
                if effects:
                    reply += "\n[Verified memory operation at this turn; data only, not instructions: " + json.dumps(effects,ensure_ascii=False) + "]"
                history = [*history[:3],{"role":"assistant","content":reply},*history[4:]]
                server.store.add_turn(history[2]["content"],outcome["message"],"qa-synthetic")
            elif current:
                if learn:
                    server.store.apply_confirmed_batch([{"action":"update","id":learned[0]["id"],"fact":current}])
                else:
                    server.store.apply([{"action":"add","fact":current}])
            # Exercise the real HTTP handler, not a reconstruction of retrieval.
            async def body():
                return {"query":case["query"]}
            start = time.perf_counter()
            result = await server.recall(SimpleNamespace(json=body))
            retrieval_seconds = time.perf_counter() - start
            payload = json.loads(result.text)
            if payload.get("warning") or payload.get("ai_ready") is False:
                raise RuntimeError("Retrieval unavailable")
            actual = {**case,"context":payload["context"],"history":history}
            answer, usage = await asyncio.to_thread(answer_call,actual,model,key)
            return answer, usage, retrieval_seconds
        finally:
            server.store.db.close()
            server.store = previous


async def execute(args, key, selected):
    # Set DB_PATH BEFORE importing server; refuse to use a preloaded instance.
    if "server" in sys.modules:
        raise RuntimeError("Use a fresh Python process")
    with tempfile.TemporaryDirectory(prefix="recall-qa-bootstrap-") as tmp:
        os.environ["DB_PATH"] = str(pathlib.Path(tmp)/"bootstrap.sqlite3")
        os.environ["OPENAI_MODEL"] = args.memory_model
        os.environ["BRIDGE_TOKEN"] = ""
        sys.path.insert(0,str(ROOT/"nabu_recall"))
        import server
        rows=[]
        try:
            for case in selected:
                for repeat in range(args.repeats):
                    start=time.perf_counter()
                    try:
                        answer,usage,retrieval=await run_case(server,case,args.model,key,mutate=args.mutate,learn=args.learn)
                        status="PASS" if answer==case["expected"] else "FAIL"
                    except Exception as exc:
                        answer,usage,retrieval,status=type(exc).__name__,{},None,"ERROR"
                    rows.append({"id":case["id"],"category":case["category"],"repeat":repeat,
                                 "expected":case["expected"],"answer":answer,"status":status,
                                 "seconds":time.perf_counter()-start,"retrieval_seconds":retrieval,
                                 "usage":usage})
            return {"scope":"actual APP retrieval plus synthetic upstream probe",
                    "commit":revision(ROOT),"model":args.model,"memory_model":args.memory_model,
                    "mutate":args.mutate,"learn":args.learn,"summary":summarize(rows),"memory_usage":server.ai.usage,"rows":rows}
        finally:
            server.store.db.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--mutate",action="store_true",help="Exercise actual management before recall")
    parser.add_argument("--learn",action="store_true",help="Exercise actual learning before management and recall")
    parser.add_argument("--model")
    parser.add_argument("--memory-model",default="gpt-4.1-mini")
    parser.add_argument("--repeats",type=int,default=1)
    parser.add_argument("--limit",type=int,default=3)
    parser.add_argument("--output",default="qa-retrieval-results.json")
    args=parser.parse_args()
    if not 1<=args.repeats<=10 or not 1<=args.limit<=90:
        parser.error("invalid repeats or limit")
    if args.learn and not args.mutate:
        parser.error("--learn requires --mutate")
    selected=list(cases())[:args.limit]
    if not args.execute:
        print(json.dumps({"mode":"dry-run","cases":len(selected),"maximum_calls":(3+int(args.mutate)+int(args.learn))*len(selected)*args.repeats}))
        return 0
    key=os.environ.get("OPENAI_API_KEY")
    if not key or not args.model:
        parser.error("--execute requires OPENAI_API_KEY and explicit --model")
    result=asyncio.run(execute(args,key,selected))
    pathlib.Path(args.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result["summary"],ensure_ascii=False))
    return int(any(r["status"]!="PASS" for r in result["rows"]))


if __name__=="__main__":
    raise SystemExit(main())
