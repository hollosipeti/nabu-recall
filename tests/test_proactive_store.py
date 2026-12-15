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
    async def test_history_views_and_retention(self):
        from datetime import datetime, timedelta, timezone
        store = MemoryStorage()
        registry = TaskRegistry(store, True)
        now = datetime.now(timezone.utc)
        old = (now - timedelta(days=14)).isoformat()
        recent = (now - timedelta(days=13, hours=23)).isoformat()
        ids = {}
        for label in ("pending", "delivering", "triggered_live", "triggered_test", "submitted", "acknowledged", "expired", "needs_review", "delivery_unknown", "delivery_blocked", "cancelled", "recent", "undated"):
            ids[label] = await registry.create(label, TRIGGER)
        for label, key in ids.items():
            task = store.data["tasks"][key]
            task["status"] = "triggered" if label.startswith("triggered") else "submitted" if label in ("recent", "undated") else label
            task["deliver_enabled"] = label == "triggered_live"
            if label != "undated":
                task["resolved_at"] = recent if label == "recent" else old
        # A late acknowledgement resets the start of retention.
        store.data["tasks"][ids["acknowledged"]]["acknowledged_at"] = recent
        self.assertEqual((await registry.admin_page("active"))["total"], 3)
        self.assertEqual((await registry.admin_page("history"))["total"], 10)
        self.assertEqual(await registry.purge_history(0, now), 0)
        self.assertEqual(await registry.purge_history(14, now), 7)
        self.assertEqual(await registry.purge_history(14, now), 0)
        self.assertEqual(set(store.data["tasks"]), {ids[k] for k in ("pending", "delivering", "triggered_live", "acknowledged", "recent", "undated")})

    async def test_report_persisted_after_acknowledgement_without_changing_status(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task = await self._claimed(registry)
        self.assertTrue(await registry.respond(task["id"], task["delivery_started_at"], "acknowledge"))
        report = {"message": "actual message", "attempts": []}
        self.assertFalse(await registry.finish_delivery(task["id"], "submitted", report=report, expected_delivery="wrong"))
        self.assertTrue(await registry.finish_delivery(task["id"], "submitted", report=report, expected_delivery=task["delivery_started_at"]))
        row, = (await registry.admin_page("history"))["tasks"]
        self.assertEqual(row["status"], "acknowledged")
        self.assertEqual(row["delivery_report"], report)

    async def test_failed_history_write_leaves_records(self):
        from datetime import datetime, timedelta, timezone
        store = MemoryStorage()
        registry = TaskRegistry(store, True)
        key = await registry.create("old", TRIGGER)
        store.data["tasks"][key].update(status="expired", resolved_at=(datetime.now(timezone.utc)-timedelta(days=15)).isoformat())
        store.fail = True
        with self.assertRaises(OSError):
            await registry.purge_history()
        self.assertIn(key, store.data["tasks"])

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
        self.assertFalse(await registry.finish_delivery(task["id"], "submitted", expected_delivery=task["delivery_started_at"]))
        self.assertEqual((await registry.list_tasks())[0]["status"], "acknowledged")

    async def test_snooze_persists_same_id_and_rearms(self):
        from datetime import datetime, timezone
        store = MemoryStorage()
        registry = TaskRegistry(store, True)
        task = await self._claimed(registry)
        self.assertTrue(await registry.respond(task["id"], task["delivery_started_at"], "snooze", 20))
        self.assertFalse(await registry.finish_delivery(task["id"], "submitted", expected_delivery=task["delivery_started_at"]))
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


    async def test_admin_page_and_cancel_while_disabled(self):
        store = MemoryStorage()
        registry = TaskRegistry(store, True)
        task_id = await registry.create("Test", TRIGGER)
        registry = TaskRegistry(store, False)
        page = await registry.admin_page("pending", time_zone="Europe/Budapest")
        task, = page["tasks"]
        self.assertIn("18:00 +0100", task["local_time"])
        result = await registry.admin_change(task_id, task["revision"], "cancel")
        self.assertEqual(result["status"], "cancelled")
        current, = (await registry.admin_page("cancelled"))["tasks"]
        with self.assertRaises(RuntimeError):
            await registry.admin_change(task_id, task["revision"], "delete")
        await registry.admin_change(task_id, current["revision"], "delete")
        self.assertEqual((await registry.admin_page())["total"], 0)

    async def test_admin_edit_reschedule_conflict(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task_id = await registry.create("Test", TRIGGER, recipient="person.test", deliver_enabled=True)
        task, = (await registry.admin_page())["tasks"]
        await registry.admin_change(task_id, task["revision"], "edit", "Changed", "2099-01-01T10:00:00+01:00")
        current, = await registry.list_tasks()
        self.assertEqual(current["message"], "Changed")
        self.assertEqual(current["trigger"]["at"], "2099-01-01T09:00:00+00:00")
        self.assertTrue(current["deliver_enabled"])
        self.assertEqual(current["recipient"], "person.test")
        self.assertFalse(await registry.mark_triggered(task_id, task["trigger"]))
        with self.assertRaises(RuntimeError):
            await registry.admin_change(task_id, task["revision"], "cancel")

    async def test_admin_cannot_interrupt_active_delivery(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task = await self._claimed(registry)
        row, = (await registry.admin_page())["tasks"]
        for operation in ("cancel", "delete", "acknowledge", "edit"):
            with self.assertRaises(ValueError):
                await registry.admin_change(task["id"], row["revision"], operation, "Test")
        await registry.finish_delivery(task["id"], "submitted", expected_delivery=task["delivery_started_at"])
        row, = (await registry.admin_page())["tasks"]
        result = await registry.admin_change(task["id"], row["revision"], "acknowledge")
        self.assertEqual(result["status"], "acknowledged")

    async def test_admin_cancel_triggered_prevents_claim(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task_id = await registry.create("Test", TRIGGER, recipient="person.test", deliver_enabled=True)
        row, = (await registry.admin_page())["tasks"]
        await registry.mark_triggered(task_id, row["trigger"])
        row, = (await registry.admin_page())["tasks"]
        await registry.admin_change(task_id, row["revision"], "cancel")
        self.assertIsNone(await registry.claim_delivery(task_id))

    async def test_admin_pagination(self):
        registry = TaskRegistry(MemoryStorage(), True)
        for i in range(13):
            await registry.create(str(i), TRIGGER)
        first = await registry.admin_page("all", 0)
        second = await registry.admin_page("all", 10)
        self.assertEqual(first["total"], 13)
        self.assertEqual(len(first["tasks"]), 10)
        self.assertEqual(len(second["tasks"]), 3)
        self.assertFalse({t["id"] for t in first["tasks"]} & {t["id"] for t in second["tasks"]})

    def test_local_time_dst(self):
        self.assertEqual(module.local_time_to_iso("2027-01-01T18:00", "Europe/Budapest"), "2027-01-01T17:00:00+00:00")
        for value in ("2027-03-28T02:30", "2027-10-31T02:30", "2027-01-01T18:00+01:00"):
            with self.assertRaises(ValueError):
                module.local_time_to_iso(value, "Europe/Budapest")


    async def test_saved_task_survives_refresh_callback_failure(self):
        def broken():
            raise RuntimeError("refresh failed")
        registry = TaskRegistry(MemoryStorage(), True, on_change=broken)
        with self.assertLogs(level="WARNING"):
            task_id = await registry.create("Test", TRIGGER)
        self.assertEqual((await registry.list_tasks())[0]["id"], task_id)

    async def test_restart_no_replay_after_trigger_or_claim(self):
        registry = TaskRegistry(MemoryStorage(), True)
        waiting = await registry.create("Waiting", TRIGGER, recipient="person.test", deliver_enabled=True)
        for task in await registry.list_tasks():
            await registry.mark_triggered(task["id"], task["trigger"])
        claimed = await self._claimed(registry)
        await registry.recover_interrupted_delivery()
        tasks = {t["id"]: t for t in await registry.list_tasks()}
        self.assertEqual(tasks[waiting]["status"], "delivery_blocked")
        self.assertEqual(tasks[claimed["id"]]["status"], "delivery_unknown")
        self.assertIsNone(await registry.claim_delivery(waiting))
        self.assertIsNone(await registry.claim_delivery(claimed["id"]))


    async def test_model_mutation_rejects_stale_revision_and_live_task(self):
        registry = TaskRegistry(MemoryStorage(), True)
        task_id = await registry.create("Test", TRIGGER)
        row, = (await registry.admin_page())["tasks"]
        await registry.admin_change(task_id, row["revision"], "edit", "Changed")
        with self.assertRaises(RuntimeError):
            await registry.update(task_id, "Stale", TRIGGER, expected_revision=row["revision"])
        with self.assertRaises(RuntimeError):
            await registry.delete(task_id, expected_revision=row["revision"])
        live_id = await registry.create("Live", TRIGGER, recipient="person.test", deliver_enabled=True)
        live = next(t for t in (await registry.admin_page())["tasks"] if t["id"] == live_id)
        with self.assertRaises(RuntimeError):
            await registry.delete(live_id, expected_revision=live["revision"])
        with self.assertRaises(RuntimeError):
            await registry.update(live_id, "Wrong", TRIGGER, expected_revision=live["revision"])


    async def test_briefing_storage_and_admin_reschedule_preserve_sources(self):
        registry=TaskRegistry(MemoryStorage(),True)
        trigger=dict(TRIGGER,briefing={"calendar":{"entity_id":"calendar.test","day":"tomorrow"},"sensor":"sensor.test"})
        key=await registry.create("Aktuális tájékoztatás.",trigger,recipient="person.test",deliver_enabled=True)
        row,=(await registry.admin_page("active"))["tasks"]
        self.assertEqual(row["trigger"]["briefing"],trigger["briefing"])
        await registry.admin_change(key,row["revision"],"edit",message="Updated",at="2099-01-01T10:00:00+01:00")
        current,=await registry.list_tasks()
        self.assertEqual(current["trigger"]["briefing"],trigger["briefing"])
        self.assertEqual(current["trigger"]["at"],"2099-01-01T09:00:00+00:00")
        self.assertEqual(current["message"],"Updated")

    async def test_briefing_validation_and_no_interactive_dispatch(self):
        registry=TaskRegistry(MemoryStorage(),True)
        for briefing in ({},{"sensor":"light.test"},{"calendar":{"entity_id":"calendar.test","day":"tomorrow","extra":True}},
                         {"calendar":{"entity_id":"calendar.test","day":"9999-12-31"}}):
            with self.assertRaises(ValueError):
                await registry.create("Test",dict(TRIGGER,briefing=briefing))
        with self.assertRaises(ValueError):
            await registry.create("Test",dict(TRIGGER,briefing={"sensor":"sensor.test"}),
                                  recipient="person.test",deliver_enabled=True,start_conversation=True)
        self.assertEqual(await registry.list_tasks(),[])

    async def test_admin_page_combined_delivery_flag(self):
        registry = TaskRegistry(MemoryStorage(), True)
        await registry.create("Test", TRIGGER, recipient="person.test", deliver_enabled=True,
                              allow_shared_voice=True, phone_and_primary=True)
        row, = (await registry.admin_page("active"))["tasks"]
        self.assertIs(row["phone_and_primary"], True)


    async def test_stale_reportless_finish_cannot_close_a_new_snoozed_dispatch(self):
        registry=TaskRegistry(MemoryStorage(),True)
        first=await self._claimed(registry)
        self.assertTrue(await registry.respond(first["id"],first["delivery_started_at"],"snooze",5))
        pending=(await registry.list_tasks())[0]
        self.assertTrue(await registry.mark_triggered(first["id"],pending["trigger"]))
        second=await registry.claim_delivery(first["id"])
        self.assertNotEqual(first["delivery_started_at"],second["delivery_started_at"])
        self.assertFalse(await registry.finish_delivery(first["id"],"delivery_unknown",
                            expected_delivery=first["delivery_started_at"]))
        self.assertEqual((await registry.list_tasks())[0]["status"],"delivering")
        self.assertTrue(await registry.finish_delivery(second["id"],"submitted",
                            expected_delivery=second["delivery_started_at"]))
        self.assertEqual((await registry.list_tasks())[0]["status"],"submitted")

