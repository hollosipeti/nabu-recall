"""Run one explicitly authorized synthetic API benchmark, no HA connection."""
import argparse
import asyncio
import getpass
import json
import os
from pathlib import Path
from statistics import median
from time import perf_counter

from intent_memory_bridge_lab import shadow_request
from intent_dialogue_lab import DialogueLab

ROOT=Path(__file__).resolve().parent

class CountedAI:
    def __init__(self,ai):
        self.ai=ai
        self.calls=0
        self.failed=0
    async def json_answer(self,*args,**kwargs):
        self.calls+=1
        try:
            return await self.ai.json_answer(*args,**kwargs)
        except Exception:
            self.failed+=1
            raise

class Clock:
    def __init__(self):
        self.now=1000
    def __call__(self):
        return self.now

async def run(model,key,output):
    from ai import AI
    ai=AI(key,model)
    counted=CountedAI(ai)
    single=json.loads((ROOT/"intent_memory_bridge_hu.json").read_text(encoding="utf-8"))
    dialogues=json.loads((ROOT/"intent_dialogue_hu.json").read_text(encoding="utf-8"))
    rows=[]
    dialogue_rows=[]
    aborted=False
    def provider_failure_limit():
        return counted.failed>=2
    try:
        for case in single:
            row={"id":case["id"],"expected_route":case["route"],"expected_changes":case["changes"]}
            start=perf_counter()
            try:
                result=await shadow_request(counted,case["text"],case["candidates"],case.get("context",()))
                row.update(result)
                row["pass"]=result["route"]==case["route"] and result["memory_proposals"]==case["changes"]
            except Exception as exc:
                row.update(route="invalid",error_type=type(exc).__name__,**{"pass":False})
            row["elapsed_ms"]=round((perf_counter()-start)*1000,3)
            rows.append(row)
            print(case["id"],"PASS" if row["pass"] else "REVIEW",flush=True)
            if provider_failure_limit():
                aborted=True
                break
        if not aborted:
            # All records are synthetic. New DialogueLab per scenario.
            candidates=single[0]["candidates"]
            for case in dialogues:
                clock=Clock()
                lab=DialogueLab(counted,clock=clock)
                for index,step in enumerate(case["turns"],1):
                    clock.now+=step.get("advance",0)
                    session=(case["id"]+"-"+step.get("session","main"),"synthetic-user",None,None)
                    before=counted.calls
                    start=perf_counter()
                    result=await lab.turn(session,step["text"],candidates)
                    plan=result.get("plan") or {}
                    actions=[[o["domain"],o["action"]] for o in plan.get("operations",[])]
                    ids=[o["id"] for o in result["memory_proposals"] if "id" in o]
                    ok=(result["status"]==step["status"] and
                        ("route" not in step or result.get("route")==step["route"]) and
                        ("actions" not in step or actions==step["actions"]) and
                        ("ids" not in step or ids==step["ids"]) and result["authorization"] is False)
                    row={"id":f"{case['id']}.{index}","expected":step,"result":result,
                         "api_calls":counted.calls-before,"elapsed_ms":round((perf_counter()-start)*1000,3),"pass":ok}
                    dialogue_rows.append(row)
                    print(row["id"],"PASS" if ok else "REVIEW",flush=True)
                    if provider_failure_limit():
                        aborted=True
                        break
                if aborted:
                    break
    finally:
        await ai.close()
    timings=[r["elapsed_ms"] for r in rows if r.get("route")!="invalid"]
    report={"model":model,"authorization":False,"aborted":aborted,
            "single_cases":len(rows),"single_expected":len(single),
            "single_exact_pass":sum(r["pass"] for r in rows),
            "dialogue_turns":len(dialogue_rows),
            "dialogue_expected_turns":sum(len(c["turns"]) for c in dialogues),
            "dialogue_pass":sum(r["pass"] for r in dialogue_rows),
            "api_attempts":counted.calls,"provider_errors":counted.failed,
            "single_p50_ms":round(median(timings),3) if timings else None,
            "usage":ai.usage,"single_results":rows,"dialogue_results":dialogue_rows}
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if not k.endswith("_results")},ensure_ascii=False,indent=2))
    print("Report:",output)
    return 2 if aborted else 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-cloud",action="store_true",help="Permit paid API requests for synthetic fixture text only.")
    parser.add_argument("--model",default=os.environ.get("OPENAI_MODEL"))
    parser.add_argument("--output",type=Path,default=Path.home()/"nabu-recall-intent-results.json")
    args=parser.parse_args()
    if not args.allow_cloud:
        parser.error("Explicit --allow-cloud required")
    model=args.model or input("OpenAI API model ID (the actual Recall APP model): ").strip()
    if not model:
        parser.error("An explicit API model identifier is required")
    key=os.environ.get("OPENAI_API_KEY") or getpass.getpass("OpenAI API key (hidden, not saved): ")
    if not key:
        parser.error("An API key is required")
    if args.output.exists():
        parser.error("Report already exists; choose a different --output path")
    raise SystemExit(asyncio.run(run(model,key,args.output)))

if __name__=="__main__":
    main()
