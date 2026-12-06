"""Summarize NR_PERF/NR_USAGE logs without retaining transcript text."""
import argparse
import json
import math
import re
import statistics
from collections import defaultdict

STAGES = {"assist_total", "upstream", "bridge_ping", "bridge_recall", "bridge_manage",
          "bridge_turn", "bridge_other", "recall_total", "manage_total", "learning_total",
          "manage_lock_wait", "manage_lock_hold", "learning_lock_wait", "learning_lock_hold"}
OPERATIONS = {"search_terms", "recall", "manage", "learn", "maintenance"}
STAGES |= {"api_" + op for op in OPERATIONS}
PERF = re.compile(r"NR_PERF stage=([a-z_]+)(?: status=([a-z_]+))? ms=([0-9]+(?:\.[0-9]+)?)\s*$")
USAGE = re.compile(r"NR_USAGE operation=([a-z_]+) input=(\d+) output=(\d+) reported=([01])\s*$")

def summarize(lines):
    timings = defaultdict(list)
    usage = defaultdict(lambda: {"responses": 0, "input": 0, "output": 0, "unreported": 0})
    for line in lines:
        match = PERF.search(line)
        if match and match[1] in STAGES:
            value = float(match[3])
            if math.isfinite(value):
                timings[(match[1], match[2] or "unspecified")].append(value)
        match = USAGE.search(line)
        if match and match[1] in OPERATIONS:
            row = usage[match[1]]
            row["responses"] += 1
            if match[4] == "1":
                row["input"] += int(match[2])
                row["output"] += int(match[3])
            else:
                row["unreported"] += 1
    stages = {}
    for (stage, status), values in sorted(timings.items()):
        values.sort()
        stages[stage + "/" + status] = {
            "count": len(values), "median_ms": round(statistics.median(values), 3),
            "p95_ms": values[math.ceil(.95 * len(values)) - 1],
            "total_ms": round(sum(values), 3)}
    return {"stages": stages, "usage": dict(usage)}

def compare(baseline, candidate):
    result = {}
    for key in sorted(baseline["stages"].keys() & candidate["stages"].keys()):
        a, b = baseline["stages"][key], candidate["stages"][key]
        result[key] = {"baseline_count": a["count"], "candidate_count": b["count"]}
        for metric in ("median_ms", "p95_ms"):
            result[key][metric + "_delta_pct"] = (
                round(100 * (b[metric] / a[metric] - 1), 2) if a[metric] else None)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", nargs="+", help="APP and/or HA Core log files for one run")
    parser.add_argument("--baseline", help="Earlier JSON summary; compare only matched stages")
    args = parser.parse_args()
    def lines():
        for path in args.logs:
            with open(path, encoding="utf-8", errors="replace") as f:
                yield from f
    report = summarize(lines())
    if not report["stages"]:
        parser.error("No NR_PERF records found")
    if args.baseline:
        with open(args.baseline, encoding="utf-8") as f:
            report["comparison"] = compare(json.load(f), report)
    print(json.dumps(report, indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
