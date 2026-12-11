"""Real SQLCipher + deterministic fake encoder: no paid API or model download."""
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
from embedding_worker import EmbeddingWorker
from store import Store


class EmbeddingWorkerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name)/"test.sqlite3")
        self.cache = EmbeddingCache(self.store,"fake-model",3)
        self.worker = None
        self.task = None
        self.release = threading.Event()

    async def asyncTearDown(self):
        self.release.set()
        if self.worker:
            self.worker.stop()
        if self.task:
            await asyncio.wait_for(self.task, 5)
        self.store.db.close()
        self.tmp.cleanup()

    def add(self, fact):
        self.store.apply([{"action":"add","fact":fact}])
        return next(r["id"] for r in self.store.memory_list() if r["fact"]==fact)

    def launch(self, encode, **kwargs):
        self.worker = EmbeddingWorker(self.cache,encode,pause=.01,
                                      idle_interval=.01,error_interval=.02,**kwargs)
        self.task = asyncio.create_task(self.worker.run())

    async def wait_until(self, predicate):
        async def poll():
            while not predicate():
                await asyncio.sleep(.005)
        await asyncio.wait_for(poll(), 5)

    async def test_batches_persist_and_idle_does_not_reencode(self):
        for i in range(5):
            self.add(f"Mesterséges emlék {i}")
        calls = []
        main = threading.get_ident()
        def encode(batch):
            calls.append((threading.get_ident(),tuple(batch)))
            return [[1,2,3] for _ in batch]
        self.launch(encode,batch_size=2)
        await self.wait_until(lambda: self.cache.complete_vectors() is not None)
        self.assertEqual([len(batch) for _,batch in calls],[2,2,1])
        self.assertTrue(all(thread != main for thread,_ in calls))
        self.assertTrue(all(text.startswith("passage: ") for _,batch in calls for text in batch))
        await asyncio.sleep(.05)
        self.assertEqual(len(calls),3)
        self.add("Új emlék")
        await self.wait_until(lambda: self.cache.complete_vectors() is not None)
        self.assertEqual(len(calls),4)

    async def test_foreground_update_during_inference_discards_stale_vector(self):
        ident = self.add("Régi emlék")
        started = threading.Event()
        calls = []
        def encode(batch):
            calls.extend(batch)
            if len(calls)==1:
                started.set()
                if not self.release.wait(5):
                    raise RuntimeError("test timeout")
            return [[1,2,3] for _ in batch]
        self.launch(encode)
        await self.wait_until(started.is_set)
        self.store.apply([{"action":"update","id":ident,"fact":"Új emlék"}])
        self.assertIsNone(self.cache.complete_vectors())
        self.release.set()
        await self.wait_until(lambda: self.cache.complete_vectors() is not None)
        self.assertEqual(calls,["passage: Régi emlék","passage: Új emlék"])

    async def test_stop_during_inference_no_late_write(self):
        self.add("Megőrzött emlék")
        started = threading.Event()
        def encode(batch):
            started.set()
            if not self.release.wait(5):
                raise RuntimeError("test timeout")
            return [[1,2,3] for _ in batch]
        self.launch(encode)
        await self.wait_until(started.is_set)
        self.worker.stop()
        self.release.set()
        await asyncio.wait_for(self.task,5)
        self.assertIsNone(self.cache.complete_vectors())

    async def test_invalid_batch_retries_without_partial_write(self):
        self.add("Első")
        self.add("Második")
        attempts = 0
        def encode(batch):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return [[1,2,3],[0,0,0]]
            return [[1,2,3] for _ in batch]
        self.launch(encode,batch_size=2)
        await self.wait_until(lambda: self.cache.complete_vectors() is not None)
        self.assertEqual(attempts,2)
        self.assertEqual(len(self.cache.complete_vectors()),2)

    async def test_duplicate_run_rejected(self):
        self.add("Emlék")
        started = threading.Event()
        def encode(batch):
            started.set()
            if not self.release.wait(5):
                raise RuntimeError("test timeout")
            return [[1,2,3] for _ in batch]
        self.launch(encode)
        await self.wait_until(started.is_set)
        with self.assertRaises(RuntimeError):
            await self.worker.run()
        self.release.set()

    async def test_empty_database_no_encoder_call(self):
        def encode(batch):
            self.fail("Empty index should not call encoder")
        self.launch(encode)
        await asyncio.sleep(.05)
        self.assertEqual(self.cache.complete_vectors(),{})

    async def test_idle_repairs_corrupted_vector(self):
        self.add("Érvényes tény")
        for snap in self.cache.pending():
            self.assertTrue(self.cache.put(snap,[1,2,3]))
        with self.store.db:
            self.store.db.execute("UPDATE experimental_embedding_cache_v1 SET vector=?", (b"bad",))
        self.launch(lambda batch: [[1,2,3] for _ in batch])
        await self.wait_until(lambda: self.cache.complete_vectors() is not None)

    async def test_shared_arbiter_backfill(self):
        from encoder_arbiter import EncoderArbiter
        self.add("Új emlék")
        arbiter = EncoderArbiter(lambda batch: [[1,2,3] for _ in batch])
        def unused(batch):
            self.fail("Shared arbiter must own inference")
        self.launch(unused,arbiter=arbiter)
        await self.wait_until(lambda: self.cache.complete_vectors() is not None)
        self.worker.stop()
        await self.task
        await arbiter.close()
