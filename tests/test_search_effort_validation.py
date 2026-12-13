"""Offline independent validation contracts. No paid calls."""
import ast
import importlib.util
from pathlib import Path
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
import search_effort_validation as v


class SearchValidationTests(unittest.TestCase):
    def test_exact_selector_method(self):
        def recall(path,name):
            cls=next(n for n in ast.parse(path.read_text()).body if isinstance(n,ast.ClassDef) and n.name==name)
            return ast.dump(next(n for n in cls.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="recall"),include_attributes=False)
        self.assertEqual(recall(ROOT/"nabu_recall/ai.py","AI"),recall(ROOT/"qa/search_effort_validation.py","Selector"))

    def test_frozen_word_rule_and_new_corpus(self):
        self.assertEqual(v.word_terms(['"Árnyék kulcs"','kulcs helye','kulcs*']),["árnyék","kulcs","helye"])
        self.assertEqual(len(v.CASES),15)
        self.assertEqual(len({c["id"] for c in v.CASES}),15)
        self.assertFalse({c["query"] for c in v.CASES}&{c[1] for c in v.probe.CASES})
        for c in v.CASES:
            store=v.build_store(c,v.STRESS_SIZE,int(time.time()))
            try:
                self.assertEqual(store.db.execute("SELECT COUNT(*) FROM memories").fetchone()[0],v.STRESS_SIZE+len(c["memories"]))
                self.assertEqual(store.db.execute("SELECT COUNT(*) FROM turns").fetchone()[0],v.STRESS_SIZE+len(c["turns"]))
                _,_,stats=v.shortlist(store,c,["szekrény"],True)
                self.assertLessEqual(stats["memory_count"],160)
                self.assertLessEqual(stats["journal_count"],57)
            finally:
                store.db.close()

    def test_selector_rejects_wrong_owner_unknown_and_missing(self):
        c=v.CASES[0]
        memories=[{"id":1},{"id":2}]
        turns=[{"id":1},{"id":2}]
        self.assertTrue(v.evaluate(c,{"memory_ids":[1],"turn_ids":[]},memories,turns)["pass"])
        self.assertFalse(v.evaluate(c,{"memory_ids":[1,2],"turn_ids":[]},memories,turns)["pass"])
        self.assertFalse(v.evaluate(c,{"memory_ids":[999],"turn_ids":[]},memories,turns)["pass"])
        self.assertFalse(v.evaluate(c,{"memory_ids":[],"turn_ids":[]},memories,turns)["pass"])
        unknown=next(c for c in v.CASES if c["unknown"])
        self.assertTrue(v.evaluate(unknown,{"memory_ids":[],"turn_ids":[],"unknown_current_fact":True},memories,turns)["pass"])
        self.assertFalse(v.evaluate(unknown,{"memory_ids":[],"turn_ids":[]},memories,turns)["pass"])

    def test_gate_requires_complete_pair_no_loss_quality_and_time(self):
        def row(variant,ms):
            evidence={"covered":["m:1"],"groups_covered":True,"candidate_count":2}
            return {"case":"fixture","repeat":1,"variant":variant,"status":"ok","retrieval_ms":ms,
                    "search":{"input":10,"output":5,"ms":100},
                    "selector":{"input":20,"output":10,"ms":100},
                    "used":evidence.copy(),"stress":evidence.copy(),
                    "selection":{"pass":True,"issues":[]}}
        a,b=row("default",400),row("none_words",300)
        self.assertEqual(v.summarize([a,b],1)["screening"],"PASS")
        self.assertEqual(v.summarize([a],1)["screening"],"FAIL_OR_INCOMPLETE")
        b["stress"]["covered"]=[]
        self.assertEqual(v.summarize([a,b],1)["screening"],"FAIL_OR_INCOMPLETE")
        b["stress"]["covered"]=["m:1"]
        b["selection"]["pass"]=False
        self.assertEqual(v.summarize([a,b],1)["screening"],"FAIL_OR_INCOMPLETE")
