"""Deterministic algorithm tests. Fake vectors are not language-quality proof."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
from hybrid_search import Document, HybridIndex, features, unit
from hybrid_fixture import DOCUMENTS, CASES, NEGATIVE_QUERIES
from hybrid_search_runner import coverage, complete, stats, candidate_diagnostics
from hybrid_search_onnx import compare_reports, onnx_model_filename


class HybridSearchTests(unittest.TestCase):
    def setUp(self):
        self.docs=[Document("memory",1,"A fekete kávé édes."),
                   Document("memory",2,"Az ablaktörlő hibás."),
                   Document("turn",1,"A láda régebben a padláson volt.")]
        self.encoder=Mock(side_effect=lambda batch: [[1,0] if "kávé" in x or "ital" in x else [0,1] for x in batch])

    def test_precompute_once_and_query_once(self):
        index=HybridIndex(self.docs,self.encoder,batch_size=2)
        self.assertEqual(self.encoder.call_count,2)
        result=index.rank("reggeli ital",limit=1)
        self.assertEqual(self.encoder.call_count,3)
        self.assertEqual(result["memory"]["semantic"],[1])
        self.assertEqual(result["memory"]["hybrid"],[1])
        self.assertEqual(result["turn"]["hybrid"],[1])
        self.assertTrue(all(x.startswith("passage: ") for call in self.encoder.call_args_list[:2] for x in call.args[0]))
        self.assertEqual(self.encoder.call_args.args[0],["query: reggeli ital"])

    def test_accent_folding_and_no_fixed_dictionary(self):
        self.assertEqual(features("KÁVÉ"),features("kave"))
        self.assertIn("g:kav",features("kávémat"))
        self.assertIn("w:kavemat",features("kávémat"))

    def test_duplicate_identity_rejected(self):
        with self.assertRaises(ValueError):
            HybridIndex([self.docs[0],self.docs[0]],self.encoder)

    def test_invalid_embedding_batch_rejected(self):
        with self.assertRaises(ValueError):
            HybridIndex(self.docs,lambda batch: [[1,0]])
        with self.assertRaises(ValueError):
            HybridIndex(self.docs,lambda batch: [[0,0] for _ in batch])

    def test_dimension_mismatch_and_error_not_hidden(self):
        index=HybridIndex(self.docs,self.encoder)
        self.encoder.side_effect=lambda batch: [[1,0,0]]
        with self.assertRaises(ValueError):
            index.rank("reggeli ital")
        self.encoder.side_effect=RuntimeError("unavailable")
        with self.assertRaises(RuntimeError):
            index.rank("reggeli ital")

    def test_nonfinite_vector_rejected(self):
        for v in ([float("nan"),1],[float("inf"),1],[],[0,0]):
            with self.subTest(v=v),self.assertRaises(ValueError):
                unit(v)

    def test_ties_deterministic_and_limit(self):
        index=HybridIndex([Document("memory",i,"alma") for i in (3,1,2)],
                          lambda batch: [[1,1] for _ in batch])
        self.assertEqual(index.rank("alma",limit=2)["memory"]["hybrid"],[1,2])

    def test_fixture_reference_integrity(self):
        keys={(d.kind,d.id) for d in DOCUMENTS}
        self.assertEqual(len(keys),len(DOCUMENTS))
        self.assertEqual(len(CASES),300)
        self.assertEqual(len(DOCUMENTS),368)
        self.assertEqual(len({d.text for d in DOCUMENTS if d.kind=="memory"}),
                         sum(d.kind=="memory" for d in DOCUMENTS))
        self.assertTrue(set(NEGATIVE_QUERIES).isdisjoint(query for _,query,_,_ in CASES))
        self.assertEqual(len({query for _,query,_,_ in CASES}),len(CASES))
        for _,_,m,t in CASES:
            self.assertTrue(m or t)
            self.assertTrue(all(("memory",x) in keys for x in m))
            self.assertTrue(all(("turn",x) in keys for x in t))

    def test_coverage_requires_all_evidence(self):
        self.assertFalse(complete({"memory":[1],"turn":[2]},[1,3],[2]))
        self.assertTrue(complete({"memory":[1,3],"turn":[2]},[1,3],[2]))
        self.assertEqual(coverage([1],[1,3]),.5)
        self.assertIsNone(coverage([1],[]))
        self.assertEqual(stats([1,2,3])["p95_ms"],3)

    def test_wide_diagnostics_keep_partial_compound_failure(self):
        result = candidate_diagnostics({"memory":[1,4], "turn":[5]}, [1,2], [5,6])
        self.assertFalse(result["complete"])
        self.assertEqual(result["missing_memory"], [2])
        self.assertEqual(result["missing_turn"], [6])
        self.assertEqual(result["candidate_count"], 3)

    def test_onnx_backend_selection_is_explicit(self):
        self.assertEqual(onnx_model_filename("onnx-fp32"), "model.fp32.onnx")
        self.assertEqual(onnx_model_filename("onnx-int8"), "model.int8.onnx")
        self.assertEqual(onnx_model_filename("onnx-compact"), "model.compact.onnx")
        with self.assertRaises(ValueError):
            onnx_model_filename("unknown")

    def test_onnx_comparison_detects_regression_even_with_equal_total(self):
        def report(first, second):
            return {"documents": 10, "cases": 2, "limit_per_kind": 3,
                    "query_latency": {}, "rows": [
                        {"case": i, "repeat": 1, "category": "exact",
                         "hybrid": {"complete": value}}
                        for i, value in enumerate((first, second), 1)]}
        result = compare_reports(report(True, False), report(False, True))
        self.assertEqual(result["int8_regressions"], [1])
        self.assertEqual(result["int8_improvements"], [2])
        with self.assertRaises(ValueError):
            compare_reports(report(True, False), dict(report(True, False), cases=3))
        with self.assertRaises(ValueError):
            compare_reports(dict(report(True, False), fixture_sha256="a"),
                            dict(report(True, False), fixture_sha256="b"))

if __name__=="__main__":
    unittest.main()
