"""Exercise the actual APP HTTP recall handler with an isolated shadow proxy."""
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
from hybrid_retrieval import Candidates,Retrieval
from hybrid_search_vectorized import VectorizedHybridIndex
from embedding_cache import EmbeddingCache
from encoder_arbiter import EncoderArbiter
from hybrid_shadow import ShadowAI

# Preserve the existing imported server if the wider suite loaded it first.
_import_tmp=tempfile.TemporaryDirectory()
os.environ.setdefault("DB_PATH",str(Path(_import_tmp.name)/"import.sqlite3"))
import server


class FakeAI:
    """Deterministic plumbing only; not a model-quality evaluation."""
    def __init__(self):
        self.search_calls=0
        self.selector_calls=0

    async def search_terms(self,query):
        self.search_calls+=1
        return ["tesztláda"]

    async def recall(self,query,turns,memories,**kwargs):
        self.selector_calls+=1
        return {"memory_ids":[m["id"] for m in memories if "tesztláda" in m["fact"]],
                "turn_ids":[]}


class ShadowHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=(server.store,server.ai,server.token)
        server.store=Store(Path(self.tmp.name)/"shadow.sqlite3")
        server.token="test-shadow-token"
        self.original=FakeAI()
        server.ai=self.original
        server.store.apply([{"action":"add","fact":"A tesztláda a kamrában van."}])
        self.cache=EmbeddingCache(server.store,"synthetic-fake",3)
        for snapshot in self.cache.pending():
            self.cache.put(snapshot,[1,2,3])
        self.arbiter=EncoderArbiter(lambda batch:[[1,2,3] for _ in batch])
        async def fallback(query):
            return [],[]
        self.retrieval=Retrieval(self.cache,self.arbiter,fallback,
                                 timeout=1,index_factory=VectorizedHybridIndex)
        self.shadow=ShadowAI(self.original,self.retrieval)
        app=web.Application(middlewares=[server.authorization])
        app.router.add_post("/bridge/recall",server.recall)
        self.client=TestClient(TestServer(app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        await self.arbiter.close()
        server.store.db.close()
        server.store,server.ai,server.token=self.old
        self.tmp.cleanup()

    async def query(self,text):
        response=await self.client.post("/bridge/recall",json={"query":text},
                      headers={"X-Recall-Token":"test-shadow-token"})
        self.assertEqual(response.status,200)
        return await response.json()

    async def test_real_http_context_unchanged_with_shadow(self):
        baseline=await self.query("Hol van a tesztláda?")
        server.ai=self.shadow
        observed=await self.query("Hol van a tesztláda?")
        self.assertEqual(observed,baseline)
        self.assertIn("kamrában",observed["context"])
        report=self.shadow.report()
        self.assertEqual(report["positive_selected_covered"],1)
        self.assertEqual(report["legacy_search_calls"],1)
        self.assertEqual(self.original.selector_calls,2)

    async def test_live_fast_path_does_not_run_shadow(self):
        server.ai=self.shadow
        self.assertEqual(await self.query("Milyen események lesznek decemberben?"),{"context":""})
        self.assertEqual(self.shadow.report()["selector_calls_observed"],0)
        self.assertEqual(self.original.search_calls,0)

    async def test_shadow_exception_preserves_legacy_response(self):
        baseline=await self.query("Hol van a tesztláda?")
        self.shadow.retrieval.retrieve=AsyncMock(side_effect=RuntimeError("test"))
        server.ai=self.shadow
        self.assertEqual(await self.query("Hol van a tesztláda?"),baseline)
        self.assertEqual(self.shadow.report()["shadow_errors"],1)

    async def test_missing_index_is_not_counted_as_success(self):
        baseline=await self.query("Hol van a tesztláda?")
        server.store.apply([{"action":"add","fact":"Még indexeletlen új adat."}])
        server.ai=self.shadow
        self.assertEqual(await self.query("Hol van a tesztláda?"),baseline)
        report=self.shadow.report()
        self.assertEqual(report["positive_observations"],1)
        self.assertEqual(report["positive_selected_covered"],0)
        self.assertEqual(report["paths"],{"legacy":1})

    async def test_empty_selector_result_not_positive_coverage(self):
        server.ai=self.shadow
        self.original.recall=AsyncMock(return_value={"memory_ids":[],"turn_ids":[]})
        await self.query("Hol van a tesztláda?")
        report=self.shadow.report()
        self.assertEqual(report["empty_selection_observations"],1)
        self.assertEqual(report["positive_selected_covered"],0)
