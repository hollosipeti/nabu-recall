"""Compare exact pinned Nabu Recall local decision functions, without HA or AI."""
import argparse
import ast
import hashlib
import importlib.util
import json
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def definition(tree, name):
    return next(node for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name == name)


def execute_node(node, env):
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<production AST>", "exec"), env)


def git_sha(root):
    return subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()


class Evaluator:
    def __init__(self, root, tag):
        ha = root / "custom_components/nabu_recall"
        app = root / "nabu_recall"
        self.intent = module(ha / "proactive_intent.py", tag + "_intent")
        self.drafts = module(ha / "proactive_draft.py", tag + "_draft")
        self.management = module(app / "management.py", tag + "_management")
        self.learning = module(app / "learning_source.py", tag + "_learning")
        self.journal = module(app / "journal_time.py", tag + "_journal")
        tree = ast.parse((ha / "conversation.py").read_text(encoding="utf-8"))
        env = {"re": re}
        constant = next(node for node in tree.body if isinstance(node, ast.Assign)
                        and any(isinstance(t, ast.Name) and t.id == "CALENDAR_DESTINATION"
                                for t in node.targets))
        execute_node(constant, env)
        execute_node(definition(tree, "calendar_action"), env)
        self.calendar = env["calendar_action"]
        helper = next((node for node in tree.body if isinstance(node, ast.FunctionDef)
                       and node.name == "memory_command_kind"), None)
        if helper:
            execute_node(helper, env)
            self.memory = env["memory_command_kind"]
        else:
            assignment = next(node for cls in tree.body
                if isinstance(cls, ast.ClassDef) and cls.name == "RecallAgent"
                for method in cls.body if isinstance(method, ast.AsyncFunctionDef)
                and method.name == "_process_turn"
                for node in method.body if isinstance(node, ast.Assign)
                and any(isinstance(t, ast.Name) and t.id == "memory_command" for t in node.targets))
            compiled = compile(ast.Module(body=[assignment], type_ignores=[]), "<production gate>", "exec")
            def legacy_memory(text):
                namespace = {"re": re, "user_input": SimpleNamespace(text=text)}
                exec(compiled, namespace)
                return bool(namespace["memory_command"])
            self.memory = legacy_memory
        env = {"re": re}
        if hasattr(self.drafts, "normalize_reply"):
            env["normalize_reply"] = self.drafts.normalize_reply
        execute_node(definition(ast.parse((ha / "proactive_confirmation.py").read_text(encoding="utf-8")), "is_confirmation"), env)
        self.confirm = env["is_confirmation"]

    def route(self, text):
        # This is the standalone local route decision, not a full wrapper run.
        op = self.intent.reminder_operation(text)
        if op and (op == "create" or not self.calendar(text)):
            return "reminder:" + op
        if self.memory(text) and not self.calendar(text) and not self.intent.timer_control_request(text):
            return "memory"
        return "upstream"

    def run(self, case):
        text = case["text"]
        checks = {"route": self.route, "calendar_guard": self.calendar,
                  "timer_only": self.intent.timer_control_request,
                  "assertion": self.learning.assertion_turn,
                  "confirm": self.confirm, "cancel": self.drafts.is_cancel,
                  "travel": self.intent.travel_request,
                  "management": self.management.operation_kind,
                  "yesterday": lambda s: self.journal.journal_window(s, now=datetime(2026,12,15,12,tzinfo=ZoneInfo("Europe/Budapest"))) is not None}
        return checks[case["check"]](text)


def normalize(text):
    return " ".join(text.casefold().rstrip("?! .").split())


def existing_sentences(root):
    found = set()
    def visit(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if key in ("text", "query", "utterance", "user_text") and isinstance(child, str):
                    found.add(normalize(child))
                else:
                    visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)
    for path in (root / "qa").glob("hungarian_*.json"):
        visit(json.loads(path.read_text(encoding="utf-8")))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = args.corpus.read_bytes()
    corpus = json.loads(raw)
    cases = corpus["cases"]
    assert git_sha(args.baseline) == corpus["baseline"], "baseline SHA mismatch"
    assert git_sha(args.candidate) == corpus["candidate"], "candidate SHA mismatch"
    assert len({c["id"] for c in cases}) == len(cases), "duplicate case ID"
    known = existing_sentences(args.candidate)
    before, after = Evaluator(args.baseline, "baseline"), Evaluator(args.candidate, "candidate")
    results = []
    summary = defaultdict(Counter)
    for case in cases:
        row = dict(case)
        row["exact_development_overlap"] = normalize(case["text"]) in known
        for label, evaluator in (("baseline", before), ("candidate", after)):
            try:
                row[label] = evaluator.run(case)
                row[label+"_pass"] = row[label] == case["expected"]
            except Exception as exc:
                row[label+"_error"] = str(exc)
                row[label+"_pass"] = False
        if row.get("baseline_error") or row.get("candidate_error"):
            row["change"] = "error"
        elif row["candidate_pass"] and not row["baseline_pass"]:
            row["change"] = "improved"
        elif row["baseline_pass"] and not row["candidate_pass"]:
            row["change"] = "regressed"
        else:
            row["change"] = "unchanged_pass" if row["candidate_pass"] else "unchanged_fail"
        results.append(row)
        if row["exact_development_overlap"]:
            continue
        for area in ("TOTAL", case["area"]):
            s = summary[area]
            s["n"] += 1
            s["baseline_pass"] += int(row["baseline_pass"])
            s["candidate_pass"] += int(row["candidate_pass"])
            s[row["change"]] += 1
    report = {"baseline": corpus["baseline"], "candidate": corpus["candidate"],
              "corpus_sha256": hashlib.sha256(raw).hexdigest(),
              "frozen_cases": len(cases), "distinct_normalized_texts": len({normalize(c["text"]) for c in cases}),
              "excluded_exact_development_overlap": sum(r["exact_development_overlap"] for r in results),
              "summary": {area: dict(count) for area, count in summary.items()}, "results": results,
              "limitations": "Local gates only; no actual HA service, storage, LLM, latency, or STT evaluation. Exact overlap exclusion does not establish semantic independence. Not a statistical population estimate."}
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("HOLDOUT_SUMMARY " + json.dumps({k:v for k,v in report.items() if k != "results"}, ensure_ascii=False))
    for row in results:
        if row["change"] != "unchanged_pass" or row["exact_development_overlap"]:
            print("HOLDOUT_CASE " + json.dumps(row, ensure_ascii=False))
    if any(r["change"] == "error" for r in results):
        raise SystemExit(2)
    if any(not r["candidate_pass"] and not r["exact_development_overlap"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
