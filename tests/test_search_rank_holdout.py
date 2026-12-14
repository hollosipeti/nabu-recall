"""Holdout screening contracts: no paid API calls."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
import search_rank_holdout as h


class SearchRankHoldoutTests(unittest.TestCase):
    def test_floor8_matches_frozen_p06(self):
        for c in h.CASES:
            store=h.build(c,180, __import__("time").time_ns()//1000000000)
            try:
                m,j=h.p.get_rows(store)
                terms=h.p.normalized_terms(c["query"],c["terms"])
                for rows,field,limit,recent in ((m,"fact",160,0),(j,"user_text",45,12)):
                    fn=lambda r:r[field]+(" "+r["assistant_text"] if field=="user_text" else "")
                    self.assertEqual(h.rank(rows,terms,fn,limit,recent,8,False),
                                     h.p.ranked(rows,terms,fn,limit,recent,True))
            finally:
                store.db.close()

    def test_rare_reserve_protects_weak_subject(self):
        rows=[{"id":i,"fact":"közös gyakori jelölés"} for i in range(1,21)]
        rows[0]["fact"]="egyedi A ritka pontos jelölés"
        rows[1]["fact"]="egyedi B"
        terms=["ritka pontos jelölés","egyedi A","egyedi B"]
        got=h.rank(rows,terms,lambda r:r["fact"],160,minimum=0,reserve=True)
        self.assertIn(2,[r["id"] for r in got])

    def test_holdout_reports_losses_without_claiming_pass(self):
        report=h.run()
        self.assertEqual(len(report["rows"]),len(h.CASES)*len(h.SIZES))
        self.assertFalse({x["query"] for x in h.CASES}&{x["query"] for x in h.p.CASES})
        for row in report["rows"]:
            for result in row["variants"].values():
                self.assertLessEqual(result["candidates"],217)
                self.assertGreater(result["bytes"],0)
        print("NR_P07_SUMMARY "+json.dumps(report["summary"],ensure_ascii=False,separators=(",",":")))
        print("NR_P07_LOSSES "+json.dumps([
            {"case":r["case"],"size":r["size"],
             "variants":{n:{"missing":a["missing"],"loss":a["loss"]}
                         for n,a in r["variants"].items() if a["missing"]}}
            for r in report["rows"] if any(a["missing"] for a in r["variants"].values())],
            ensure_ascii=False,separators=(",",":")))
