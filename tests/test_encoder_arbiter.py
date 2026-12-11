"""Deterministic foreground priority and native cancellation tests."""
import asyncio
import sys
import threading
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
from encoder_arbiter import EncoderArbiter, EncoderBusy


class EncoderArbiterTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls = []
        self.started = threading.Event()
        self.release = threading.Event()
        def encode(batch):
            self.calls.extend(batch)
            if batch[0] == "first":
                self.started.set()
                if not self.release.wait(5):
                    raise RuntimeError("test timeout")
            return [[1,2,3] for _ in batch]
        self.arbiter = EncoderArbiter(encode,max_foreground=1)
        self.tasks = []

    async def asyncTearDown(self):
        self.release.set()
        await asyncio.gather(*self.tasks,return_exceptions=True)
        await self.arbiter.close()

    def task(self,*args,**kwargs):
        task = asyncio.create_task(self.arbiter.infer(*args,**kwargs))
        self.tasks.append(task)
        return task

    async def until(self,predicate):
        async def poll():
            while not predicate():
                await asyncio.sleep(.001)
        await asyncio.wait_for(poll(),5)

    async def test_foreground_before_waiting_background(self):
        first = self.task(["first"])
        await self.until(self.started.is_set)
        second = self.task(["background"])
        await asyncio.sleep(0)
        query = self.task(["query"],foreground=True)
        await self.until(lambda: self.arbiter._foreground==1)
        self.release.set()
        await asyncio.gather(first,second,query)
        self.assertEqual(self.calls,["first","query","background"])

    async def test_cancelled_native_call_still_owns_encoder(self):
        first = self.task(["first"])
        await self.until(self.started.is_set)
        first.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await first
        query = self.task(["query"],foreground=True)
        await self.until(lambda: self.arbiter._foreground==1)
        self.assertEqual(self.calls,["first"])
        self.release.set()
        await query
        self.assertEqual(self.calls,["first","query"])

    async def test_foreground_timeout_and_queue_cap(self):
        first = self.task(["first"])
        await self.until(self.started.is_set)
        query = self.task(["query"],foreground=True,wait_timeout=.05)
        await self.until(lambda: self.arbiter._foreground==1)
        with self.assertRaises(EncoderBusy):
            await self.arbiter.infer(["extra"],foreground=True)
        with self.assertRaises(EncoderBusy):
            await query
        self.assertEqual(self.calls,["first"])
        self.release.set()
        await first
        await self.arbiter.infer(["later"],foreground=True)
        self.assertEqual(self.calls,["first","later"])

    async def test_close_rejects_waiters(self):
        first = self.task(["first"])
        await self.until(self.started.is_set)
        query = self.task(["query"],foreground=True)
        await self.until(lambda: self.arbiter._foreground==1)
        close = asyncio.create_task(self.arbiter.close())
        with self.assertRaises(EncoderBusy):
            await query
        self.assertFalse(close.done())
        self.release.set()
        await first
        await close
        with self.assertRaises(EncoderBusy):
            await self.arbiter.infer(["later"],foreground=True)
