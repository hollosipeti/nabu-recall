"""Integrated candidate retrieval with real SQLCipher and fake model."""
import asyncio
import sys
import tempfile
import threading
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
sys.path.insert(0,str(ROOT/"nabu_recall"))
from embedding_cache import EmbeddingCache
from encoder_arbiter import EncoderArbiter
from hybrid_retrieval import Retrieval
from store import Store


class HybridRetrievalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name)/"test.sqlite3")
        self.cache = EmbeddingCache(self.store,"fake-model",3)
        self.calls = []
        self.legacy_calls = []
        self.release = threading.Event()
        self.started = threading.Event()
        self.arbiter = EncoderArbiter(self.encode)
        self.retrieval = Retrieval(self.cache,self.arbiter,self.legacy,timeout=1)

    async def asyncTearDown(self):
        self.release.set()
        await self.arbiter.close()
        self.store.db.close()
        self.tmp.cleanup()

    def encode(self,batch):
        self.calls.extend(batch)
        return [[1,2,3] for _ in batch]

    async def legacy(self,query):
        self.legacy_calls.append(query)
        return [{"fact":"legacy"}],[]

    def add(self,fact):
        self.store.apply([{"action":"add","fact":fact}])
        return next(r["id"] for r in self.store.memory_list() if r["fact"]==fact)

    def fill(self):
        for snap in self.cache.pending():
            self.assertTrue(self.cache.put(snap,[1,2,3]))

    async def test_complete_index_reuses_embeddings(self):
        ident = self.add("A tesztláda a polcon van.")
        turn = self.store.add_turn("Kérdés","Válasz")
        self.fill()
        result = await self.retrieval.retrieve("Hol a tesztláda?",eligible=True)
        self.assertEqual(result.path,"hybrid")
        self.assertEqual(result.memories[0]["id"],ident)
        self.assertEqual(result.turns[0]["id"],turn)
        self.assertEqual(self.calls,["query: Hol a tesztláda?"])
        self.assertEqual(self.legacy_calls,[])

    async def test_policy_and_missing_index_do_not_infer(self):
        self.add("Még nincs indexelve")
        for eligible,reason in ((False,"policy"),(True,"index_unavailable")):
            result = await self.retrieval.retrieve("Kérdés",eligible=eligible)
            self.assertEqual((result.path,result.reason),("legacy",reason))
        self.assertEqual(self.calls,[])
        self.assertEqual(len(self.legacy_calls),2)

    async def test_changed_source_during_inference_fallback(self):
        ident = self.add("Régi tény")
        self.fill()
        def blocked(batch):
            self.started.set()
            if not self.release.wait(5):
                raise RuntimeError("timeout")
            return [[1,2,3]]
        self.arbiter.encode = blocked
        task = asyncio.create_task(self.retrieval.retrieve("Kérdés",eligible=True))
        while not self.started.is_set():
            await asyncio.sleep(.001)
        self.store.remove_memory(ident)
        self.add("Új tény")
        self.release.set()
        result = await task
        self.assertEqual((result.path,result.reason),("legacy","source_changed"))
        self.assertEqual(result.memories,[{"fact":"legacy"}])
        self.assertEqual(len(self.legacy_calls),1)

    async def test_model_error_fallback_once(self):
        self.add("Tény")
        self.fill()
        def broken(batch):
            raise RuntimeError("broken")
        self.arbiter.encode = broken
        result = await self.retrieval.retrieve("Kérdés",eligible=True)
        self.assertEqual((result.path,result.reason),("legacy","hybrid_error"))
        self.assertEqual(len(self.legacy_calls),1)

    async def test_timeout_does_not_wait_for_native_call(self):
        self.add("Tény")
        self.fill()
        def blocked(batch):
            self.started.set()
            if not self.release.wait(5):
                raise RuntimeError("timeout")
            return [[1,2,3]]
        self.arbiter.encode = blocked
        self.retrieval.timeout = .05
        result = await self.retrieval.retrieve("Kérdés",eligible=True)
        self.assertEqual((result.path,result.reason),("legacy","timeout"))
        self.assertTrue(self.started.is_set())
        self.assertIsNotNone(self.arbiter._active)
        self.release.set()

    async def test_legacy_exception_is_not_retried(self):
        async def broken(query):
            self.legacy_calls.append(query)
            raise RuntimeError("legacy unavailable")
        self.retrieval.legacy = broken
        with self.assertRaises(RuntimeError):
            await self.retrieval.retrieve("Kérdés",eligible=False)
        self.assertEqual(self.legacy_calls,["Kérdés"])

    async def test_warm_index_reused_and_source_update_invalidates(self):
        from unittest.mock import patch
        ident = self.add("Eredeti tény")
        self.fill()
        with patch.object(self.cache,"complete_snapshot",wraps=self.cache.complete_snapshot) as load:
            first = await self.retrieval.retrieve("Kérdés",eligible=True)
            second = await self.retrieval.retrieve("Másik kérdés",eligible=True)
            self.assertEqual((first.path,second.path),("hybrid","hybrid"))
            self.assertEqual(load.call_count,1)
            self.store.apply([{"action":"update","id":ident,"fact":"Új tény"}])
            third = await self.retrieval.retrieve("Kérdés",eligible=True)
            self.assertEqual(third.path,"legacy")
            self.fill()
            fourth = await self.retrieval.retrieve("Kérdés",eligible=True)
            self.assertEqual(fourth.path,"hybrid")
            self.assertEqual(fourth.memories[0]["fact"],"Új tény")
            self.assertEqual(load.call_count,3)

    async def test_cache_damage_invalidates_prepared_index(self):
        self.add("Tény")
        self.fill()
        self.assertEqual((await self.retrieval.retrieve("Kérdés",eligible=True)).path,"hybrid")
        with self.store.db:
            self.store.db.execute("UPDATE experimental_embedding_cache_v1 SET vector=?",(b"bad",))
        result = await self.retrieval.retrieve("Kérdés",eligible=True)
        self.assertEqual((result.path,result.reason),("legacy","index_unavailable"))

    async def test_metadata_update_rebuilds_index(self):
        ident = self.add("Tény")
        self.fill()
        first = await self.retrieval.retrieve("Kérdés",eligible=True)
        with self.store.db:
            self.store.db.execute("UPDATE memories SET updated=updated+1 WHERE id=?",(ident,))
        second = await self.retrieval.retrieve("Kérdés",eligible=True)
        self.assertEqual(second.path,"hybrid")
        self.assertEqual(second.memories[0]["updated"],first.memories[0]["updated"]+1)

    async def test_retention_expires_without_database_write(self):
        import time
        from unittest.mock import patch
        from store import RETENTION_DAYS
        now = int(time.time())
        self.store.add_turn("Régi kérdés","Válasz",created=now-RETENTION_DAYS*86400)
        self.fill()
        first = await self.retrieval.retrieve("Kérdés",eligible=True)
        self.assertEqual(first.path,"hybrid")
        with patch("time.time",return_value=now+2):
            second = await self.retrieval.retrieve("Kérdés",eligible=True)
        self.assertEqual(second.path,"legacy")
        self.assertEqual(second.turns,[])

    async def test_second_connection_write_invalidates_index(self):
        ident = self.add("Régi tény")
        self.fill()
        self.assertEqual((await self.retrieval.retrieve("Kérdés",eligible=True)).path,"hybrid")
        other = Store(Path(self.tmp.name)/"test.sqlite3")
        try:
            other.remove_memory(ident)
        finally:
            other.db.close()
        result = await self.retrieval.retrieve("Kérdés",eligible=True)
        self.assertEqual(result.path,"legacy")
