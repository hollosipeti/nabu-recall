"""Verify real recall handler is exercised using isolated synthetic data."""
import importlib.util
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
from retrieval_runner import run_case, cases, main
from test_bridge_http import server, Store, reviewed_delete


class AllAI:
    async def search_terms(self, query):
        return ["próbakulcs"]
    async def recall(self, query, turns, memories):
        return {"turn_ids":[t["id"] for t in turns],
                "memory_ids":[m["id"] for m in memories]}


class RetrievalRunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_retrieval_supplies_actual_context_and_restores_store(self):
        old_store=server.store
        old_ai=server.ai
        server.ai=AllAI()
        seen=[]
        def answer(case, model, key):
            seen.append(case["context"])
            return case["expected"], {}
        try:
            for case in list(cases())[:3]:
                result=await run_case(server,case,"mock","",answer_call=answer)
                self.assertEqual(result[0],case["expected"])
                self.assertIs(server.store,old_store)
            self.assertIn("Fact: A próbakulcs a kamrában van.",seen[0])
            self.assertNotIn("Fact:",seen[1])
            self.assertIn("garázsban",seen[1])
        finally:
            server.ai=old_ai

    async def test_failure_restores_store(self):
        old_store=server.store
        old_ai=server.ai
        server.ai=None
        try:
            with self.assertRaises(RuntimeError):
                await run_case(server,next(iter(cases())),"mock","")
            self.assertIs(server.store,old_store)
        finally:
            server.ai=old_ai

    def test_dry_run_no_execution(self):
        with patch("sys.argv",["retrieval_runner.py"]), patch("retrieval_runner.execute") as call:
            self.assertEqual(main(),0)
            call.assert_not_called()


    async def test_real_mutations_precede_recall(self):
        class MutationAI(AllAI):
            async def manage(self, utterance, kind, memories, recent_user_statement=None):
                self.kind = kind
                if kind == "update":
                    return [{"action":"update","id":memories[0]["id"],"fact":"A próbakulcs a kamrában van."}]
                return reviewed_delete(memories[0]["id"], "próbakulcs")
        old_ai = server.ai
        old_store = server.store
        server.ai = MutationAI()
        seen = []
        def answer(case, model, key):
            seen.append((case["context"], case["history"][3]["content"]))
            return case["expected"], {}
        try:
            for case in list(cases())[:2]:
                await run_case(server,case,"mock","",answer_call=answer,mutate=True)
                self.assertIs(server.store,old_store)
            self.assertIn("Fact: A próbakulcs a kamrában van.",seen[0][0])
            self.assertNotIn("Verified memory operation",seen[0][1])
            self.assertIn("módosítottam",seen[0][1])
            self.assertNotIn("Fact:",seen[1][0])
            self.assertIn("töröltem",seen[1][1])
        finally:
            server.ai=old_ai

    async def test_wrong_mutation_never_scores_success(self):
        class WrongAI(AllAI):
            async def manage(self, utterance, kind, memories, recent_user_statement=None):
                return [{"action":"update","id":memories[0]["id"],"fact":"A próbakulcs a padláson van."}]
        old_ai=server.ai
        old_store=server.store
        server.ai=WrongAI()
        try:
            def answer(*args):
                self.fail("Incorrect DB state must not reach scoring")
            with self.assertRaisesRegex(RuntimeError,"Incorrect committed memory state"):
                await run_case(server,next(iter(cases())),"mock","",answer_call=answer,mutate=True)
            self.assertIs(server.store,old_store)
        finally:
            server.ai=old_ai


    async def test_real_learning_then_update_or_delete(self):
        class LearningAI(AllAI):
            async def learn(self, turns, memories):
                return [{"action":"add","fact":turns[0]["user_text"],"source_turn":turns[0]["id"]}]
            async def manage(self, utterance, kind, memories, recent_user_statement=None):
                self.source = memories[0]["source_turn"]
                if kind == "update":
                    return [{"action":"update","id":memories[0]["id"],"fact":"A próbakulcs a kamrában van."}]
                return reviewed_delete(memories[0]["id"], "próbakulcs")
        old_ai, old_store = server.ai, server.store
        server.ai=LearningAI()
        try:
            for case in list(cases())[:2]:
                result=await run_case(server,case,"mock","",answer_call=lambda c,m,k:(c["expected"],{}),mutate=True,learn=True)
                self.assertEqual(result[0],case["expected"])
                self.assertEqual(server.ai.source,1)
                self.assertIs(server.store,old_store)
        finally:
            server.ai=old_ai

    async def test_wrong_learned_fact_cannot_pass(self):
        class BadAI(AllAI):
            async def learn(self, turns, memories):
                return [{"action":"add","fact":"A próbakulcs a padláson van."}]
        old_ai, old_store = server.ai, server.store
        server.ai=BadAI()
        try:
            with self.assertRaisesRegex(RuntimeError,"Incorrect learned memory"):
                await run_case(server,next(iter(cases())),"mock","",mutate=True,learn=True)
            self.assertIs(server.store,old_store)
        finally:
            server.ai=old_ai
