"""Real HTTP handler with actual SQLCipher and a fake local model.

The fake selector tests routing and source safety, not natural-language quality.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
sys.path.insert(0,str(ROOT/"nabu_recall"))
from aiohttp import web
from aiohttp.test_utils import TestClient,TestServer
from store import Store
from embedding_cache import EmbeddingCache
from hybrid_retrieval import Retrieval
from encoder_arbiter import EncoderArbiter
from hybrid_runtime import ShadowRuntime
from hybrid_search_vectorized import VectorizedHybridIndex
_import_tmp=tempfile.TemporaryDirectory()
os.environ.setdefault("DB_PATH",str(Path(_import_tmp.name)/"import.sqlite3"))
import server


class ActiveHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=(server.store,server.ai,server.token,server._shadow_runtime)
        server.store=Store(Path(self.tmp.name)/"test.sqlite3")
        server.token="hybrid-test-token"
        self.runtime=ShadowRuntime(server.store,mode="hybrid")
        self.runtime.status="ready"
        self.cache=EmbeddingCache(server.store,"synthetic",3)
        self.arbiter=EncoderArbiter(lambda batch:[[1,2,3] for _ in batch])
        async def no_paid(query):
            return [],[]
        self.runtime._retrieval=Retrieval(self.cache,self.arbiter,no_paid,timeout=1,
                                          index_factory=VectorizedHybridIndex)
        server._shadow_runtime=self.runtime
        self.add("A tesztláda a kamrában van.")
        self.fill()
        self.ai=server.ai=type("AI",(),{})()
        self.ai.search_terms=AsyncMock(return_value=["tesztláda"])
        async def select(query,turns,memories,**kwargs):
            return {"memory_ids":[m["id"] for m in memories if "tesztláda" in m["fact"]],
                    "turn_ids":[]}
        self.ai.recall=AsyncMock(side_effect=select)
        app=web.Application(middlewares=[server.authorization])
        app.router.add_post("/bridge/recall",server.recall)
        self.client=TestClient(TestServer(app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        await self.arbiter.close()
        server.store.db.close()
        server.store,server.ai,server.token,server._shadow_runtime=self.old
        self.tmp.cleanup()

    def add(self,fact):
        server.store.apply([{"action":"add","fact":fact}])

    def fill(self):
        for snap in self.cache.pending():
            self.assertTrue(self.cache.put(snap,[1,2,3]))

    async def query(self,text="Hol van a tesztláda?"):
        response=await self.client.post("/bridge/recall",json={"query":text},
                      headers={"X-Recall-Token":"hybrid-test-token"})
        self.assertEqual(response.status,200)
        return await response.json()

    async def test_active_skips_search_terms_same_final_context(self):
        self.runtime.mode="legacy"
        baseline=await self.query()
        self.ai.search_terms.reset_mock()
        self.ai.recall.reset_mock()
        self.runtime.mode="hybrid"
        self.assertEqual(await self.query(),baseline)
        self.assertIn("kamrában",baseline["context"])
        self.ai.search_terms.assert_not_awaited()
        self.ai.recall.assert_awaited_once()

    async def test_missing_index_fallback_once(self):
        self.add("Még indexeletlen új adat.")
        self.assertIn("kamrában",(await self.query())["context"])
        self.ai.search_terms.assert_awaited_once()
        self.ai.recall.assert_awaited_once()

    async def test_live_and_historical_policy(self):
        self.assertEqual(await self.query("Hány fok van a garázsban?"),{"context":""})
        self.ai.search_terms.assert_not_awaited()
        await self.query("Mit mondtam korábban a tesztládáról?")
        self.ai.search_terms.assert_awaited_once()

    async def test_confirmed_deletion_evidence_uses_legacy(self):
        server.store.add_turn("Töröld a tesztláda emlékét!","A kért tartós emléket töröltem.")
        self.fill()
        await self.query()
        self.ai.search_terms.assert_awaited_once()

    async def test_unrelated_management_evidence_cannot_be_omitted_from_selector(self):
        ident=server.store.add_turn("Töröld a másik tárgy emlékét!","A kért tartós emléket töröltem.")
        self.fill()
        await self.query()
        self.ai.search_terms.assert_not_awaited()
        self.assertIn(ident,{r["id"] for r in self.ai.recall.call_args.args[1]})

    async def test_empty_selection_fallback_not_false_absence(self):
        self.ai.recall.side_effect=[{"memory_ids":[],"turn_ids":[]},
                                    {"memory_ids":[server.store.memory_list()[0]["id"]],"turn_ids":[]}]
        self.assertIn("kamrában",(await self.query())["context"])
        self.ai.search_terms.assert_awaited_once()
        self.assertEqual(self.ai.recall.await_count,2)

    async def test_source_deleted_during_selector_never_leaks_old_fact(self):
        ident=server.store.memory_list()[0]["id"]
        async def stale(query,turns,memories,**kwargs):
            server.store.remove_memory(ident)
            return {"memory_ids":[ident],"turn_ids":[]}
        self.ai.recall.side_effect=stale
        result=await self.query()
        self.assertNotIn("kamrában",result["context"])
        self.ai.search_terms.assert_awaited_once()
        self.ai.recall.assert_awaited_once()

    async def test_supported_durable_fact_does_not_fall_back_for_unneeded_history(self):
        # The model returned a relevant journal snippet, but explicitly
        # identified the current durable fact as complete evidence.
        unrelated=server.store.add_turn("Töröld a másik tárgy emlékét!","A kért tartós emléket töröltem.")
        history=server.store.add_turn("Hol van a tesztláda?","A kamrában.")
        self.fill()
        ident=server.store.memory_list()[0]["id"]
        self.ai.recall.side_effect=None
        self.ai.recall.return_value={"memory_ids":[ident],"turn_ids":[history],
            "answerability":"supported","support_memory_ids":[ident],
            "support_turn_ids":[],"change_turn_ids":[]}
        result=await self.query()
        self.assertIn("kamrában",result["context"])
        self.assertNotIn("Previous conversation",result["context"])
        self.ai.search_terms.assert_not_awaited()
        self.ai.recall.assert_awaited_once()
        self.assertIn(unrelated,{r["id"] for r in self.ai.recall.call_args.args[1]})

    async def test_unknown_attribute_legacy_does_not_forward_unrelated_color(self):
        self.runtime.mode="legacy"
        self.add("A kék tesztdoboz a garázsban van.")
        self.add("A próbalámpa elemei a kamrában vannak.")
        history=server.store.add_turn("Milyen színű a próbalámpa?","Kék.")
        self.ai.search_terms.return_value=["próbalámpa","tesztdoboz"]
        self.ai.recall.side_effect=None
        self.ai.recall.return_value={"memory_ids":[m["id"] for m in server.store.memory_list()
            if "tesztdoboz" in m["fact"] or "próbalámpa" in m["fact"]],
            "turn_ids":[history],"answerability":"unknown",
            "support_memory_ids":[],"support_turn_ids":[],"change_turn_ids":[]}
        result=await self.query("Milyen színű a próbalámpa?")
        self.assertIn("NO SUPPORTED CURRENT MEMORY ANSWER",result["context"])
        self.assertNotIn("kék",result["context"].casefold())
        self.ai.recall.assert_awaited_once()

    async def test_unknown_hybrid_shortlist_still_checks_legacy(self):
        ident=server.store.memory_list()[0]["id"]
        self.ai.recall.side_effect=[
            {"memory_ids":[],"turn_ids":[],"answerability":"unknown",
             "support_memory_ids":[],"support_turn_ids":[],"change_turn_ids":[]},
            {"memory_ids":[ident],"turn_ids":[],"answerability":"supported",
             "support_memory_ids":[ident],"support_turn_ids":[],"change_turn_ids":[]}]
        self.assertIn("kamrában",(await self.query())["context"])
        self.ai.search_terms.assert_awaited_once()
        self.assertEqual(self.ai.recall.await_count,2)

    async def test_supported_contract_cannot_bypass_matching_deletion(self):
        server.store.add_turn("Töröld a tesztláda emlékét!","A kért tartós emléket töröltem.")
        self.fill()
        ident=server.store.memory_list()[0]["id"]
        self.ai.recall.side_effect=None
        self.ai.recall.return_value={"memory_ids":[ident],"turn_ids":[],
            "answerability":"supported","support_memory_ids":[ident],
            "support_turn_ids":[],"change_turn_ids":[]}
        await self.query()
        self.ai.search_terms.assert_awaited_once()

    async def test_invalid_support_id_falls_back_without_accepting_false_absence(self):
        ident=server.store.memory_list()[0]["id"]
        self.ai.recall.side_effect=[
            {"memory_ids":[ident],"turn_ids":[],"answerability":"supported",
             "support_memory_ids":[999999],"support_turn_ids":[],"change_turn_ids":[]},
            {"memory_ids":[ident],"turn_ids":[]}]
        self.assertIn("kamrában",(await self.query())["context"])
        self.ai.search_terms.assert_awaited_once()
        self.assertEqual(self.ai.recall.await_count,2)

    async def test_prior_assistant_readback_is_not_current_support(self):
        self.runtime.mode="legacy"
        history=server.store.add_turn("Milyen színű a próbalámpa?","Kék.")
        turns=server.store.recent_turns()
        self.assertIsNone(server.semantic_evidence(
            {"memory_ids":[],"turn_ids":[history],"answerability":"supported",
             "support_memory_ids":[],"support_turn_ids":[history],"change_turn_ids":[]},
            [],turns))

    async def test_semantically_selected_change_still_forces_fallback(self):
        change=server.store.add_turn("Töröld a másik tárgy emlékét!","A kért tartós emléket töröltem.")
        self.fill()
        ident=server.store.memory_list()[0]["id"]
        self.ai.recall.side_effect=[
            {"memory_ids":[ident],"turn_ids":[change],"answerability":"supported",
             "support_memory_ids":[ident],"support_turn_ids":[],"change_turn_ids":[change]},
            {"memory_ids":[ident],"turn_ids":[]}]
        self.assertIn("kamrában",(await self.query())["context"])
        self.ai.search_terms.assert_awaited_once()

    async def test_unknown_status_does_not_override_explicit_history(self):
        self.runtime.mode="legacy"
        history=server.store.add_turn("Milyen színű a próbalámpa?","Kék.")
        self.ai.search_terms.return_value=["próbalámpa"]
        self.ai.recall.side_effect=None
        self.ai.recall.return_value={"memory_ids":[],"turn_ids":[history],
            "answerability":"unknown","support_memory_ids":[],"support_turn_ids":[],"change_turn_ids":[]}
        result=await self.query("Mit mondtam korábban a próbalámpáról?")
        self.assertIn("Previous conversation",result["context"])
        self.assertNotIn("NO SUPPORTED CURRENT MEMORY ANSWER",result["context"])
