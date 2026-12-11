"""APP runtime lifecycle with fake local encoder; no production data or API."""
import asyncio
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
sys.path.insert(0,str(ROOT/"nabu_recall"))
from hybrid_runtime import ShadowRuntime
from store import Store


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=Store(Path(self.tmp.name)/"test.sqlite3")
        self.runtime=None

    async def asyncTearDown(self):
        if self.runtime is not None:
            await self.runtime.close()
        self.store.db.close()
        self.tmp.cleanup()

    async def wait(self,predicate):
        async def poll():
            while not predicate():
                await asyncio.sleep(.005)
        await asyncio.wait_for(poll(),5)

    def test_default_and_invalid_mode_never_load(self):
        for mode in ("legacy","hybrid","invalid"):
            runtime=ShadowRuntime(self.store,mode=mode,loader=lambda p:self.fail("loaded"))
            runtime.start()
            self.assertEqual(runtime.status,"disabled")
            self.assertIsNone(runtime._task)

    async def test_missing_model_fails_open(self):
        def fail(path):
            raise FileNotFoundError("test")
        self.runtime=ShadowRuntime(self.store,mode="shadow",loader=fail)
        self.runtime.start()
        await self.wait(lambda:self.runtime.status=="unavailable")
        self.assertEqual(self.store.memory_list(),[])

    async def test_real_cache_worker_and_shadow_comparison(self):
        self.store.apply([{"action":"add","fact":"A tesztláda a kamrában van."}])
        row=self.store.memory_list()[0]
        self.runtime=ShadowRuntime(self.store,mode="shadow",
            loader=lambda p:lambda batch:[[1.0]*384 for _ in batch])
        self.runtime.start()
        await self.wait(lambda:self.runtime.status=="ready")
        await self.wait(lambda:self.runtime._cache.complete_vectors() is not None)
        self.runtime.observe("Hol a tesztláda?",[],[row],{"memory_ids":[row["id"]]})
        await self.wait(lambda:self.runtime.counts["covered"]==1)
        self.assertEqual(self.runtime.counts["hybrid"],1)
        self.assertEqual(self.store.memory_list()[0]["fact"],row["fact"])

    async def test_queue_is_bounded_and_submission_nonblocking(self):
        self.runtime=ShadowRuntime(self.store,mode="shadow")
        self.runtime.status="ready"
        class FakeCache:
            def revision(self):
                return 0
        self.runtime._cache=FakeCache()
        for _ in range(10):
            self.runtime.observe("Teszt",[],[],{})
        self.assertEqual(self.runtime._queue.qsize(),4)
        self.assertEqual(self.runtime.counts["queue_full"],6)

    async def test_close_during_model_load(self):
        release=threading.Event()
        started=threading.Event()
        def loader(path):
            started.set()
            if not release.wait(5):
                raise RuntimeError("test timeout")
            return lambda batch:[[1.0]*384 for _ in batch]
        self.runtime=ShadowRuntime(self.store,mode="shadow",loader=loader)
        self.runtime.start()
        try:
            await self.wait(started.is_set)
            close=asyncio.create_task(self.runtime.close())
            await asyncio.sleep(0)
            self.assertFalse(close.done())
        finally:
            release.set()
        await close
        self.assertEqual(self.runtime.status,"closed")
        self.assertIsNone(self.runtime._worker)
