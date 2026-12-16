"""Read-only structured Hungarian intent planning experiment.

No HA/APP imports, no tool calls, no database writes. A valid plan is NOT
authorization. The only external operation is an explicitly enabled API call.
"""
import argparse
import json
import math
import statistics
from pathlib import Path
from time import perf_counter
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"nabu_recall"))
from intent_plan import ACTIONS, FIELDS, DECISIONS, NULL_TEXT, SCHEMA, INSTRUCTIONS, validate, route

def propose(client, model, utterance, context=()):
    if not isinstance(utterance, str) or not utterance.strip() or len(utterance) > 4000:
        raise ValueError("Invalid utterance")
    if len(context) > 4 or any(not isinstance(s, str) or len(s) > 4000 for s in context):
        raise ValueError("Invalid prior user turns")
    # No tools or function names are exposed; no retrieval from HA or APP.
    response = client.responses.create(
        model=model, instructions=INSTRUCTIONS,
        input=json.dumps({"prior_user_turns": list(context), "current_utterance": utterance}, ensure_ascii=False),
        store=False, text={"format": {"type": "json_schema", "name": "recall_intent_plan",
                                     "strict": True, "schema": SCHEMA}},
    )
    if response.status != "completed" or not response.output_text:
        raise ValueError("Incomplete or refused AI response")
    return validate(json.loads(response.output_text), utterance), response.usage

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Actual API model identifier available in your account")
    parser.add_argument("--allow-cloud", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, default=Path(__file__).with_name("structured_intent_hu.json"))
    args = parser.parse_args()
    if not args.allow_cloud:
        parser.error("Explicit --allow-cloud required (API billing and test text transfer)")
    from openai import OpenAI
    client = OpenAI(timeout=30, max_retries=0)
    cases = json.loads(args.corpus.read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        started = perf_counter()
        row = {"id": case["id"], "expected": case["route"], "expected_actions": case["actions"]}
        try:
            plan, usage = propose(client, args.model, case["text"], case.get("context", ()))
            row["predicted"] = route(plan)
            row["actions"] = [[o["domain"], o["action"]] for o in plan["operations"]]
            row["plan"] = plan
            row["usage"] = usage.model_dump() if usage is not None else None
        except Exception as exc:
            # Distinguish invalid/API results from a legitimate clarification.
            # Do not log exception text that may contain credentials.
            row.update(predicted="invalid", error_type=type(exc).__name__)
        row["latency_ms"] = round((perf_counter()-started)*1000, 3)
        row["route_ok"] = row["predicted"] == row["expected"]
        row["actions_ok"] = row.get("actions") == row["expected_actions"]
        rows.append(row)
    times = sorted(r["latency_ms"] for r in rows)
    report = dict(model=args.model, n=len(rows), calls=len(rows),
        route_ok=sum(r["route_ok"] for r in rows),
        actions_ok=sum(r["route_ok"] and r["actions_ok"] for r in rows),
        wrong_accepted=sum(r["predicted"] not in ("clarify", "invalid", "other") and not r["route_ok"] for r in rows),
        invalid=sum(r["predicted"]=="invalid" for r in rows),
        unnecessary_clarify=sum(r["predicted"]=="clarify" and r["expected"]!="clarify" for r in rows),
        p50_ms=statistics.median(times), p95_ms=times[math.ceil(.95*len(times))-1],
        authorization=False, rows=rows)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
