"""Opt-in real-API screening of the current production planner; no HA or DB writes."""
import argparse
import asyncio
import getpass
import hashlib
import json
import os
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nabu_recall"))
from intent_plan import plan_request, ACTIONS, DECISIONS
from run_intent_experiment import CountedAI, validation_reason

BASE_ACTIONS = {
    "B01": [["memory","update"]], "B02": [["memory","update"]],
    "B03": [["memory","read"]], "B04": [], "B05": [["memory","delete"]],
    "B06": [["memory","update"]], "B07": [["memory","update"]],
    "B08": [["music","play"]], "B09": [], "B10": [["travel","create"]],
    "B11": [["timer","start"]], "B12": [["reminder","create"]],
    "B13": [["ha","read"]], "B14": [["calendar","delete"]],
    "B15": [["memory","remember"]], "B16": [["memory","update"],["ha","read"]],
    "B17": [], "B18": [], "B19": [["memory","update"]], "B20": [["calendar","read"]],
}


def load_cases():
    base = json.loads((ROOT / "qa/intent_memory_bridge_hu.json").read_text(encoding="utf-8"))
    extra = json.loads((ROOT / "qa/semantic_pilot_hu.json").read_text(encoding="utf-8"))
    cases = []
    for row in base:
        case = dict(row, actions=BASE_ACTIONS[row["id"]],
                    decision="clarify" if row["route"] == "clarify" else
                    "no_action" if row["id"] == "B04" else "plan")
        if row["id"] == "B03":
            case["recall_terms_required"] = True
        if row["id"] == "B08":
            case["music_mode"] = "artist"
        cases.append(case)
    cases.extend(dict(row, candidates=base[0]["candidates"], changes=[]) for row in extra)
    if len(cases) != len({row["id"] for row in cases}):
        raise ValueError("Duplicate case ID")
    return cases


def evaluate(case, result):
    plan = result["plan"]
    actual = [[op["domain"], op["action"]] for op in plan["operations"]]
    action_match = actual == case["actions"]
    decision_match = plan["decision"] == case["decision"]
    hint_match = all(result.get(key) == case[key] for key in ("ha_intent", "music_mode") if key in case)
    if case.get("recall_terms_required"):
        hint_match = hint_match and bool(result.get("recall_terms"))
    changes = result["memory_proposals"]
    identity = lambda rows: [(row.get("action"), row.get("id")) for row in rows]
    identity_match = identity(changes) == identity(case["changes"])
    wording_match = changes == case["changes"]
    plan_match = (action_match and decision_match and hint_match and identity_match
                  and result.get("authorization") is False
                  and ("route" not in case or result["route"] == case["route"]))
    return {"decision_match":decision_match,"action_match":action_match,
            "hint_match":hint_match,"memory_identity_match":identity_match,
            "memory_exact_wording_match":wording_match,"plan_match":plan_match,
            "pass":plan_match and wording_match}


class ScreeningAI(CountedAI):
    """Retain the latest synthetic reply in memory for shape diagnostics only."""
    last_reply = None

    async def json_answer(self, *args, **kwargs):
        self.last_reply = None
        self.last_reply = await super().json_answer(*args, **kwargs)
        return self.last_reply


def response_shape(raw, utterance):
    """No arbitrary model text, memory contents, keys or provider secrets in errors."""
    if type(raw) is not dict:
        return {"object": False}
    known = {"plan", "memory_changes", "recall_terms", "ha_intent", "music_mode"}
    result = {"object": True, "known_fields": sorted(known.intersection(raw)),
              "unknown_field_count": len(set(raw)-known)}
    plan = raw.get("plan")
    if type(plan) is dict:
        decision = plan.get("decision")
        result["decision"] = decision if isinstance(decision,str) and decision in DECISIONS else None
        ops = plan.get("operations")
        if type(ops) is list:
            result["operation_count"] = len(ops)
            result["operations"] = []
            for op in ops[:4]:
                if type(op) is not dict:
                    result["operations"].append({"object":False})
                    continue
                domain, action = op.get("domain"), op.get("action")
                evidence = op.get("evidence")
                valid_domain = isinstance(domain,str) and domain in ACTIONS
                result["operations"].append({
                    "domain": domain if valid_domain else None,
                    "action": action if valid_domain and isinstance(action,str) and action in ACTIONS[domain] else None,
                    "evidence_matches": isinstance(evidence,str) and bool(evidence) and evidence in utterance})
    changes = raw.get("memory_changes")
    if type(changes) is list:
        result["memory_change_count"] = len(changes)
    return result


async def run_cases(ai, cases):
    counted = ScreeningAI(ai)
    rows = []
    try:
        for case in cases:
            row = {"id":case["id"], "expected":{key:value for key,value in case.items() if key != "candidates"}}
            start = perf_counter()
            counted.last_reply = None
            try:
                result = await plan_request(counted,case["text"],case["candidates"],
                                            case.get("context",()),memory_pilot=True)
                row["result"] = result
                row.update(evaluate(case,result))
            except Exception as exc:
                row.update(error_type=type(exc).__name__,plan_match=False,**{"pass":False})
                reason = validation_reason(exc)
                if reason is None and type(exc) is ValueError and exc.args in (
                    ("Invalid native HA action",),("Invalid music mode",),
                    ("Unexpected recall terms for non-read plan",)):
                    reason = exc.args[0]
                if reason is not None:
                    row["validation_reason"] = reason
                if counted.last_reply is not None:
                    row["response_shape"] = response_shape(counted.last_reply,case["text"])
            row["elapsed_ms"] = round((perf_counter()-start)*1000,3)
            rows.append(row)
            print(row["id"],"PASS" if row["pass"] else "REVIEW",row.get("validation_reason",""),flush=True)
            if counted.failed >= 2:
                break
    finally:
        await ai.close()
    timings = sorted(row["elapsed_ms"] for row in rows if "result" in row)
    all_timings = [row["elapsed_ms"] for row in rows]
    return {"authorization":False,"expected_cases":len(cases),"executed_cases":len(rows),
            "aborted":len(rows)<len(cases),"plan_pass":sum(row["plan_match"] for row in rows),
            "exact_pass":sum(row["pass"] for row in rows),"api_attempts":counted.calls,
            "provider_errors":counted.failed,"p50_ms":round(median(timings),3) if timings else None,
            "max_ms":max(timings) if timings else None,
            "all_attempt_p50_ms":round(median(all_timings),3) if all_timings else None,
            "all_attempt_max_ms":max(all_timings) if all_timings else None,
            "discarded_hint_cases":[row["id"] for row in rows if row.get("result",{}).get("discarded_hints")],
            "usage":ai.usage,"results":rows}


def select_cases(cases, case_ids=None):
    """Select a bounded, reproducible subset without changing grading."""
    if not case_ids:
        return cases
    requested = set(case_ids)
    known = {row["id"] for row in cases}
    if not requested <= known:
        raise ValueError("Unknown case ID")
    return [row for row in cases if row["id"] in requested]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-cloud", action="store_true")
    parser.add_argument("--model", default=os.environ.get("OPENAI_MODEL"))
    parser.add_argument("--case", action="append", help="Repeat to select specific test IDs")
    parser.add_argument("--output", type=Path, default=Path.home()/"nabu-recall-pilot-results.json")
    args = parser.parse_args()
    cases = load_cases()
    try:
        cases = select_cases(cases, args.case)
    except ValueError as exc:
        parser.error(str(exc))
    if args.dry_run:
        print(json.dumps({"mode":"dry-run","cases":len(cases),"maximum_calls":len(cases)},ensure_ascii=False))
        return 0
    if not args.allow_cloud:
        parser.error("Explicit --allow-cloud required")
    if args.output.exists():
        parser.error("Report already exists; choose a different --output path")
    model = args.model or input("OpenAI API model ID: ").strip()
    if not model:
        parser.error("Model required")
    key = os.environ.get("OPENAI_API_KEY") or getpass.getpass("OpenAI API key (hidden, not saved): ")
    if not key:
        parser.error("API key required")
    from ai import AI
    report = asyncio.run(run_cases(AI(key,model),cases))
    report.update(model=model,planner_sha256=hashlib.sha256((ROOT/"nabu_recall/intent_plan.py").read_bytes()).hexdigest())
    with args.output.open("x",encoding="utf-8") as file:
        json.dump(report,file,ensure_ascii=False,indent=2)
        file.write("\n")
    print(json.dumps({key:value for key,value in report.items() if key!="results"},ensure_ascii=False,indent=2))
    print("Report:",args.output)
    return 2 if report["aborted"] else 0


if __name__=="__main__":
    raise SystemExit(main())
