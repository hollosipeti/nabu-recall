"""Offline screening contract, no API credentials or calls."""
import ast
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("effort_probe", ROOT / "qa/search_effort_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class SearchEffortProbeTests(unittest.TestCase):
    def test_exact_production_retrieval_methods_and_prompt(self):
        def methods(path, cls):
            tree = ast.parse(path.read_text())
            node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
            return {n.name: ast.dump(n, include_attributes=False) for n in node.body if isinstance(n, ast.FunctionDef)}
        a = methods(ROOT/"nabu_recall/store.py", "Store")
        b = methods(ROOT/"qa/search_effort_probe.py", "SyntheticStore")
        for name in ("memory_query_terms", "memory_search", "candidates"):
            self.assertEqual(a[name], b[name], name)
        tree = ast.parse((ROOT/"nabu_recall/ai.py").read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name=="AI")
        method = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef) and n.name=="search_terms")
        self.assertIn(probe.PROMPT, [n.value for n in ast.walk(method) if isinstance(n,ast.Constant)])
        a = probe.payload("model","query","default")
        b = probe.payload("model","query","none")
        self.assertEqual(b.pop("reasoning_effort"),"none")
        self.assertEqual(a,b)

    def test_older_journal_not_in_recent_window(self):
        case = ("test", "Hol a készülék?", ("A készülék a padláson van.",), ("A készülék a padláson van.",))
        self.assertEqual(probe.coverage(case, ["készülék"])["missing"], [])
        self.assertEqual(probe.coverage(case, [])["missing"], ["j:1"])

    def test_evidence_loss_blocks_screening(self):
        def row(variant, found, ms):
            return {"case":"case","repeat":1,"variant":variant,"status":"ok","ms":ms,
                    "input":10,"output":5,"reasoning":0,
                    "coverage":{"required":["m:1","j:1"],"covered":found}}
        a = row("default",["m:1","j:1"],2000)
        b = row("none",["m:1"],500)
        result = probe.summarize([a,b])
        self.assertEqual(result["screening"],"FAIL_OR_INCOMPLETE")
        self.assertEqual(result["paired_evidence_losses"][0]["lost"],["j:1"])
        self.assertEqual(probe.summarize([a])["screening"],"FAIL_OR_INCOMPLETE")
        b["coverage"]["covered"].append("j:1")
        self.assertEqual(probe.summarize([a,b])["screening"],"PASS")
