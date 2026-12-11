"""Deterministic scale fixture checks; actual model runs in isolated CI."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
sys.path.insert(0,str(ROOT/"nabu_recall"))
from hybrid_scale_benchmark import corpus,includes,stats
from hybrid_fixture import DOCUMENTS
from hybrid_retrieval import Candidates


class ScaleBenchmarkTests(unittest.TestCase):
    def test_nested_corpus_is_unique_and_keeps_fixture(self):
        small=corpus(1000)
        large=corpus(10000)
        self.assertEqual(large[:1000],small)
        self.assertEqual(small[:len(DOCUMENTS)],list(DOCUMENTS))
        self.assertEqual(len({(d.kind,d.id) for d in large}),10000)
        self.assertEqual(len({d.text for d in large if d.kind=="memory"}),
                         sum(d.kind=="memory" for d in large))
        self.assertTrue(all(" Asszisztens: " in d.text for d in large if d.kind=="turn"))

    def test_fallback_is_not_a_quality_success(self):
        self.assertFalse(includes(Candidates([{"id":1}],[],"legacy"),[1],[]))
        self.assertFalse(includes(Candidates([{"id":1}],[],"hybrid"),[1,2],[]))
        self.assertTrue(includes(Candidates([{"id":1}],[{"id":2}],"hybrid"),[1],[2]))

    def test_latency_summary(self):
        self.assertEqual(stats([1,2,3])["p95_ms"],3)
        self.assertIsNone(stats([]))
