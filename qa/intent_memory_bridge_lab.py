"""Shadow experiment: one existing APP AI request for intent + memory proposal.

Uses the real APP's JSON transport and memory change validator, but never
imports server/store, registers a route, or calls a Home Assistant tool.
Synthetic candidate data only. Returned proposals are NOT authorization.
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nabu_recall"))
from intent_plan import (PROMPT, MEMORY_ACTIONS, FIELDS, MAX_CANDIDATES,
                         checked_candidates, validate_combined, plan_request as shadow_request)

async def run(args):
    from ai import AI
    key=os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SystemExit("OPENAI_API_KEY is not set")
    ai=AI(key,args.model)
    cases=json.loads(args.corpus.read_text(encoding="utf-8"))
    rows=[]
    try:
        for case in cases:
            row={"id":case["id"],"expected_route":case["route"],"expected_changes":case["changes"]}
            try:
                result=await shadow_request(ai,case["text"],case["candidates"],case.get("context",()))
                row.update(result)
                row["route_ok"]=result["route"]==case["route"]
                row["changes_ok"]=result["memory_proposals"]==case["changes"]
            except Exception as exc:
                row.update(route="invalid",route_ok=False,changes_ok=False,error_type=type(exc).__name__)
            rows.append(row)
    finally:
        await ai.close()
    report={"model":args.model,"n":len(rows),
        "route_ok":sum(r["route_ok"] for r in rows),
        "route_and_changes_ok":sum(r["route_ok"] and r["changes_ok"] for r in rows),
        "invalid":sum(r["route"]=="invalid" for r in rows),
        "usage":ai.usage,"authorization":False,"rows":rows}
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},ensure_ascii=False,indent=2))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",required=True)
    parser.add_argument("--allow-cloud",action="store_true")
    parser.add_argument("--corpus",type=Path,default=Path(__file__).with_name("intent_memory_bridge_hu.json"))
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if not args.allow_cloud:
        parser.error("Explicit --allow-cloud required (API billing and synthetic test text transfer)")
    asyncio.run(run(args))

if __name__=="__main__":
    main()
