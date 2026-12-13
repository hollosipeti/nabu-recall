"""P-06 exploratory tests; no API. Do not equate shortlist with final answer."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
import search_rank_probe as p


class SearchRankProbeTests(unittest.TestCase):
    def test_independent_fixture_and_rank_invariants(self):
        self.assertEqual(len(p.CASES),15)
        self.assertFalse({x["query"] for x in p.CASES}&{x["query"] for x in p.v.CASES})
        self.assertTrue(any(len(c["gold"])>16 for c in p.CASES))
        rows=[{"id":i,"fact":"közös jelölés"} for i in range(1,21)]
        rows[0]["fact"]="közös jelölés ritka pontos azonosító"
        self.assertEqual(p.ranked(rows,["közös","ritka pontos azonosító"],lambda r:r["fact"],1)[0]["id"],1)
        self.assertEqual(len(p.ranked(rows,["közös"],lambda r:r["fact"],4,recent=12)),16)
        self.assertEqual(len({r["id"] for r in p.ranked(rows,["közös"],lambda r:r["fact"],4,recent=12)}),16)

    def test_fixed_four_cannot_preserve_broad_evidence(self):
        c=next(x for x in p.CASES if x["id"]=="broad_objects")
        r=p.analyze_case(c,180)
        self.assertGreater(len(r["variants"]["4"]["missing"]),0)

    def test_report_and_unchanged_legacy_caps(self):
        report=p.run()
        self.assertEqual(len(report["rows"]),30)
        for row in report["rows"]:
            self.assertLessEqual(row["variants"]["legacy"]["candidates"],217)
            self.assertLessEqual(row["variants"]["adaptive"]["candidates"],217)
        print("NR_P06_SUMMARY "+__import__("json").dumps(report["summary"],ensure_ascii=False,separators=(",",":")))
        print("NR_P06_FAILURES "+__import__("json").dumps([
            {"case":r["case"],"size":r["size"],"adaptive":r["variants"]["adaptive"]["missing"],
             "loss":r["variants"]["adaptive"]["baseline_lost"]}
            for r in report["rows"] if r["variants"]["adaptive"]["missing"]],ensure_ascii=False,separators=(",",":")))
