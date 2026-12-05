"""Offline checks for the opt-in semantic benchmark. No API credentials."""
import importlib.util
import pathlib
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("qa_context_runner", ROOT / "qa/context_runner.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


class ContextRunnerTests(unittest.TestCase):
    def test_corpus_is_unique_and_balanced(self):
        cases = list(runner.cases())
        self.assertEqual(len(cases), 90)
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
        for category in ("updated", "deleted", "history"):
            self.assertEqual(sum(c["category"] == category for c in cases), 30)
        for case in cases:
            self.assertIn(case["expected"], case["options"])

    def test_messages_keep_question_and_context(self):
        case = next(iter(runner.cases()))
        messages = runner.messages(case)
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn(case["context"], messages[0]["content"])
        self.assertEqual(messages[-1], {"role":"user","content":case["query"]})
        self.assertEqual(messages[1:-1], case["history"])

    def test_runner_counts_failures_and_errors_without_hiding_them(self):
        cases = list(runner.cases())[:3]
        def model(case, name, key):
            if case is cases[1]:
                return "wrong", {}
            if case is cases[2]:
                raise TimeoutError()
            return case["expected"], {"total_tokens":10}
        rows = runner.run(cases, "mock", "", 2, caller=model)
        self.assertEqual(len(rows), 6)
        self.assertEqual([r["status"] for r in rows], ["PASS","PASS","FAIL","FAIL","ERROR","ERROR"])
        summary = runner.summarize(rows)
        self.assertEqual(sum(x["total"] for x in summary.values()), 6)
        self.assertEqual(sum(x["pass"] for x in summary.values()), 2)
        self.assertEqual(sum(x["fail"] for x in summary.values()), 2)
        self.assertEqual(sum(x["error"] for x in summary.values()), 2)

    def test_default_dry_run_does_not_contact_api(self):
        with patch("sys.argv", ["context_runner.py"]), patch.object(runner, "run") as call:
            self.assertEqual(runner.main(), 0)
            call.assert_not_called()


    def test_baseline_profile_uses_baseline_prompt_and_missing_reply(self):
        case = next(iter(runner.cases()))
        original = runner.messages(case)
        baseline = runner.messages(case, composer=lambda p,c:"baseline "+p+" "+c, profile="stable")
        self.assertTrue(baseline[0]["content"].startswith("baseline"))
        self.assertIn("(no response)", [m["content"] for m in baseline])
        self.assertNotIn("(no response)", [m["content"] for m in original])
        self.assertEqual(original[-1], baseline[-1])
        self.assertEqual(runner.messages(case), original)

    def test_comparison_exposes_regressions_even_if_total_unchanged(self):
        def row(id,status):
            return {"id":id,"repeat":0,"category":"updated","expected":"new",
                    "status":status,"seconds":1.0}
        old = [row("a","PASS"),row("b","FAIL"),row("c","ERROR")]
        new = [row("a","FAIL"),row("b","PASS"),row("c","PASS")]
        result = runner.compare(old,new)
        self.assertEqual(result["regressions"], [["a",0]])
        self.assertEqual(result["improvements"], [["b",0]])
        self.assertEqual(result["inconclusive_errors"], [["c",0]])

    def test_comparison_rejects_mismatched_corpus(self):
        row = {"id":"a","repeat":0,"category":"updated","expected":"new","status":"PASS","seconds":1}
        for invalid in ([], [row,row], [{**row,"expected":"different"}], [{**row,"id":"b"}]):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    runner.compare([row],invalid)
