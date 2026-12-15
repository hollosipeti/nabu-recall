"""Compare actual local route gates from pinned git revisions, without HA or AI.

'defer' is not an incorrect domain: upstream HA/OpenAI still owns the request.
The calendar flag is an exclusion/guard, not proof of a calendar tool call.
"""
import argparse
import ast
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
import statistics

from semantic_routing_lab import load_corpus

BASE = "custom_components/nabu_recall/"
REFS = ("candidate-3.3.0-alpha.4", "e7f10693d12699a1917d3d9ea9225ffc9ac6db54",
        "main", "dev-4.1.1-alpha.2-r33")

def git(*args):
    return subprocess.check_output(["git", *args], text=True, encoding="utf-8")

def source(sha, path):
    return git("show", f"{sha}:{BASE}{path}")

def definition(tree, name):
    return next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name), None)

def execute(nodes, env):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned source>", "exec"), env)

def load(sha):
    tree = ast.parse(source(sha, "conversation.py"))
    env = {"re": re}
    constant = next(n for n in tree.body if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "CALENDAR_DESTINATION" for t in n.targets))
    execute([constant, definition(tree, "calendar_action")], env)
    helper = definition(tree, "memory_command_kind")
    if helper:
        execute([helper], env)
        memory = env["memory_command_kind"]
    else:
        assignment = next(n for cls in tree.body if isinstance(cls, ast.ClassDef)
            and cls.name == "RecallAgent" for method in cls.body
            if isinstance(method, ast.AsyncFunctionDef)
            for n in method.body if isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "memory_command" for t in n.targets))
        def memory(text):
            ns = {"re": re, "user_input": SimpleNamespace(text=text)}
            execute([assignment], ns)
            return bool(ns["memory_command"])
    intent = {}
    if BASE + "proactive_intent.py" in git("ls-tree", "-r", "--name-only", sha).splitlines():
        # This pure module is also imported directly by the project's existing QA.
        intent = {"__name__": "routing_benchmark_intent"}
        exec(compile(source(sha, "proactive_intent.py"), "<pinned intent>", "exec"), intent)
    def route(text):
        cal = env["calendar_action"](text)
        op = intent.get("reminder_operation", lambda _: None)(text)
        timer = intent.get("timer_control_request", lambda _: False)(text)
        if op and (op == "create" or not cal):
            domain = "travel" if op == "create" and intent.get("travel_request", lambda _: False)(text) else "reminder"
        elif memory(text) and not cal and not timer:
            domain = "memory"
        elif timer:
            domain = "timer"
        else:
            domain = "defer"
        return domain, bool(cal)
    return route

def compare(cases, route):
    rows = []
    for expected, text in cases:
        start = perf_counter()
        actual, calendar = route(text)
        ms = (perf_counter()-start)*1000
        # A deferred request remains unclassified; do not score it as a wrong execution.
        outcome = "deferred" if actual == "defer" else "correct_gate" if actual == expected else "wrong_gate"
        rows.append(dict(text=text, expected=expected, gate=actual, calendar_guard=calendar,
                         outcome=outcome, latency_ms=round(ms, 4)))
    return dict(n=len(rows), outcomes=dict(Counter(r["outcome"] for r in rows)),
        p50_ms=statistics.median(r["latency_ms"] for r in rows), details=rows)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", action="append", default=None)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    corpus = load_corpus(Path(__file__).with_name("semantic_routing_hu.json"))
    reports = []
    for ref in args.ref or REFS:
        sha = git("rev-parse", "--verify", ref+"^{commit}").strip()
        reports.append(dict(ref=ref, sha=sha, **compare(corpus["holdout"], load(sha))))
    result = {"scope": "pure local gates only; no upstream AI, API response or execution", "reports": reports}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps([{k:v for k,v in r.items() if k != "details"} for r in reports], indent=2))

if __name__ == "__main__":
    main()
