"""Real filesystem tests; no Home Assistant installation required."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("recall_strict_storage_test", Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/proactive_storage.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class StrictStorageTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.hass = SimpleNamespace(config=SimpleNamespace(path=lambda *parts: str(Path(self.temp.name).joinpath(*parts))),
                                    async_add_executor_job=asyncio.to_thread)
        self.key = "nabu_recall.proactive.test"
        self.storage = module.StrictTaskStorage(self.hass, self.key)

    async def test_old_ha_store_envelope(self):
        self.storage.path.parent.mkdir()
        original = {"version": 1, "minor_version": 1, "key": self.key, "data": {"tasks": {"a": {"status": "pending"}}}}
        self.storage.path.write_text(json.dumps(original))
        self.assertEqual(await self.storage.async_load(), original["data"])
        await self.storage.async_save({"tasks": {"b": {"status": "pending"}}})
        saved = json.loads(self.storage.path.read_text())
        self.assertEqual(saved["version"], 1)
        self.assertEqual(saved["key"], self.key)
        self.assertEqual(saved["data"], {"tasks": {"b": {"status": "pending"}}})
        self.assertEqual(self.storage.path.stat().st_mode & 0o777, 0o600)

    async def test_missing_and_corrupt_are_different(self):
        self.assertIsNone(await self.storage.async_load())
        self.storage.path.parent.mkdir()
        self.storage.path.write_text("invalid json")
        with self.assertRaises(ValueError):
            await self.storage.async_load()
        with self.assertRaises(ValueError):
            await self.storage.async_save({"tasks": {}})
        self.assertEqual(self.storage.path.read_text(), "invalid json")

    async def test_future_version_never_overwritten(self):
        self.storage.path.parent.mkdir()
        original = {"version": 2, "key": self.key, "data": {"tasks": {}}}
        self.storage.path.write_text(json.dumps(original))
        with self.assertRaises(ValueError):
            await self.storage.async_save({"tasks": {}})
        self.assertEqual(json.loads(self.storage.path.read_text()), original)

    async def test_failed_rename_preserves_prior_file(self):
        before = {"tasks": {"a": {"status": "pending"}}}
        await self.storage.async_save(before)
        with patch.object(module.os, "replace", side_effect=OSError("disk failure")):
            with self.assertRaises(OSError):
                await self.storage.async_save({"tasks": {}})
        self.assertEqual(await self.storage.async_load(), before)
        self.assertEqual(list(self.storage.path.parent.iterdir()), [self.storage.path])

    async def test_cancelled_write_waits_for_executor(self):
        started, release = threading.Event(), threading.Event()
        real_write = self.storage._write
        def delayed(data):
            started.set()
            if not release.wait(5):
                raise TimeoutError("test")
            real_write(data)
        with patch.object(self.storage, "_write", side_effect=delayed):
            task = asyncio.create_task(self.storage.async_save({"tasks": {}}))
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 2))
                task.cancel()
                await asyncio.sleep(0)
                self.assertFalse(task.done())
            finally:
                release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(await self.storage.async_load(), {"tasks": {}})
