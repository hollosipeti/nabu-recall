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


    async def _claimed(self, registry, trigger=TRIGGER):
        task_id = await registry.create("Test", trigger, recipient="person.test",
            deliver_enabled=True, allow_shared_voice=True, start_conversation=True)
        task = next(t for t in await registry.list_tasks() if t["id"] == task_id)
        await registry.mark_triggered(task_id, task["trigger"])
        return await registry.claim_delivery(task_id)

    async def test_acknowledgement_is_one_shot(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task = await self._claimed(registry)
        self.assertFalse(await registry.respond(task["id"], "wrong", "acknowledge"))
        self.assertTrue(await registry.respond(task["id"], task["delivery_started_at"], "acknowledge"))
        self.assertFalse(await registry.respond(task["id"], task["delivery_started_at"], "snooze", 20))
        self.assertFalse(await registry.finish_delivery(task["id"], "submitted"))
        self.assertEqual((await registry.list_tasks())[0]["status"], "acknowledged")

    async def test_snooze_persists_same_id_and_rearms(self):
        from datetime import datetime, timezone
        store = MemoryStorage()
        registry = TaskRegistry(store, True)
        task = await self._claimed(registry)
        self.assertTrue(await registry.respond(task["id"], task["delivery_started_at"], "snooze", 20))
        self.assertFalse(await registry.finish_delivery(task["id"], "submitted"))
        registry = TaskRegistry(store, True)
        current, = await registry.list_tasks()
        self.assertEqual(current["id"], task["id"])
        self.assertEqual(current["status"], "pending")
        self.assertEqual(current["original_trigger"], task["trigger"])
        self.assertEqual(current["snooze_count"], 1)
        self.assertNotIn("delivery_started_at", current)
        seconds = (datetime.fromisoformat(current["trigger"]["at"]) - datetime.now(timezone.utc)).total_seconds()
        self.assertGreater(seconds, 1190)
        self.assertLessEqual(seconds, 1200)
        self.assertTrue(await registry.mark_triggered(task["id"], current["trigger"]))
        current = await registry.claim_delivery(task["id"])
        self.assertFalse(await registry.respond(task["id"], task["delivery_started_at"], "acknowledge"))
        self.assertTrue(await registry.respond(task["id"], current["delivery_started_at"], "acknowledge"))

    async def test_snooze_limit(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task = await self._claimed(registry)
        for _ in range(3):
            self.assertTrue(await registry.respond(task["id"], task["delivery_started_at"], "snooze", 5))
            current, = await registry.list_tasks()
            await registry.mark_triggered(task["id"], current["trigger"])
            task = await registry.claim_delivery(task["id"])
        self.assertFalse(await registry.respond(task["id"], task["delivery_started_at"], "snooze", 5))
        self.assertTrue(await registry.respond(task["id"], task["delivery_started_at"], "acknowledge"))

    async def test_travel_snooze_disallowed(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task = await self._claimed(registry, {"type": "travel", "origin": "zone.home",
            "destination": "Test address", "arrival_at": "2099-01-01T18:00:00+01:00"})
        self.assertFalse(await registry.respond(task["id"], task["delivery_started_at"], "snooze", 20))
        self.assertTrue(await registry.respond(task["id"], task["delivery_started_at"], "acknowledge"))

    async def test_failed_response_save(self):
        store = MemoryStorage()
        registry = TaskRegistry(store, True)
        task = await self._claimed(registry)
        store.fail = True
        with self.assertRaises(OSError):
            await registry.respond(task["id"], task["delivery_started_at"], "acknowledge")
        self.assertEqual((await registry.list_tasks())[0]["status"], "delivering")
