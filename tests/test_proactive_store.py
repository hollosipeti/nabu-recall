"""Standalone registry tests; no HA installation required."""
import asyncio
import copy
import importlib.util
from pathlib import Path
import unittest
import sys
from types import ModuleType

root = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_registry_test")
package.__path__ = [str(root)]
sys.modules[package.__name__] = package
spec = importlib.util.spec_from_file_location("_recall_registry_test.proactive_store", root / "proactive_store.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
TaskRegistry = module.TaskRegistry
TRIGGER = {"type": "time", "at": "2027-01-01T18:00:00+01:00"}


class MemoryStorage:
    def __init__(self):
        self.data = None
        self.fail = False

    async def async_load(self):
        return copy.deepcopy(self.data)

    async def async_save(self, data):
        if self.fail:
            raise OSError("test failure")
        self.data = copy.deepcopy(data)


class RegistryTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled(self):
        store = MemoryStorage()
        with self.assertRaises(RuntimeError):
            await TaskRegistry(store).create("Test", TRIGGER)
        self.assertIsNone(store.data)

    async def test_reload_update_delete(self):
        store = MemoryStorage()
        task = await TaskRegistry(store, True).create("Test", TRIGGER)
        registry = TaskRegistry(store, True)
        self.assertEqual((await registry.list_tasks())[0]["id"], task)
        await registry.update(task, "Updated", TRIGGER)
        self.assertEqual((await registry.list_tasks())[0]["message"], "Updated")
        await registry.delete(task)
        self.assertEqual(await registry.list_tasks(), [])

    async def test_validation(self):
        registry = TaskRegistry(MemoryStorage(), True)
        for trigger in ({"type": "time", "at": "2027-01-01T18:00:00"}, {"type": "state", "entity_id": "calendar.test", "to": "on"}):
            with self.assertRaises(ValueError):
                await registry.create("Test", trigger)
        with self.assertRaises(ValueError):
            await registry.create(" ", TRIGGER)

    async def test_parallel_create(self):
        registry = TaskRegistry(MemoryStorage(), True)
        ids = await asyncio.gather(*(registry.create("Test", TRIGGER) for _ in range(10)))
        self.assertEqual(len(set(ids)), 10)
        self.assertEqual(len(await registry.list_tasks()), 10)

    async def test_failed_save(self):
        store = MemoryStorage()
        registry = TaskRegistry(store, True)
        store.fail = True
        with self.assertRaises(OSError):
            await registry.create("Test", TRIGGER)
        self.assertEqual(await registry.list_tasks(), [])


    async def test_travel_recipient_and_outcome(self):
        registry = TaskRegistry(MemoryStorage(), True)
        trigger = {"type": "travel", "origin": "zone.home", "destination": "Test address", "arrival_at": "2099-01-01T18:00:00+01:00"}
        with self.assertRaises(ValueError):
            await registry.create("Trip", trigger)
        task_id = await registry.create("Trip", trigger, recipient="person.test")
        task = (await registry.list_tasks())[0]
        self.assertTrue(await registry.mark_triggered(task_id, task["trigger"], plan={"travel_minutes": 48}))
        self.assertFalse(await registry.mark_triggered(task_id, task["trigger"]))
        self.assertEqual((await registry.list_tasks())[0]["travel_plan"]["travel_minutes"], 48)
