"""Isolated QA checks for the hardware cases; no HA or model traffic."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from ha_qa import HADev, RunError
from ha_qa_cases import grade_memory
from store import Store


class HardwareFixtureTests(unittest.IsolatedAsyncioTestCase):
    async def test_h01_h04_isolated_timer_states_and_cleanup(self):
        created = datetime(2026, 12, 27, tzinfo=timezone.utc)
        original = {"control": {"status": "active", "created_duration": 300}}
        timers = dict(original)
        ha = HADev(None, None, None, {}, ())
        ha.timer_entity = "timer_list.qa"
        ha.timer_baseline = dict(timers)

        async def service(kind, *, domain, service, target, service_data):
            self.assertEqual((kind, domain, service, target),
                             ("call_service", "timer_list", "remove_timer", {"entity_id": ha.timer_entity}))
            del timers[service_data["timer_id"]]

        ha.timers = AsyncMock(side_effect=lambda: dict(timers))
        ha.rpc = AsyncMock(side_effect=service)
        timers["short"] = {"status": "finished", "created_duration": 20,
                           "created_at": created.isoformat(),
                           "ended_at": (created + timedelta(seconds=20)).isoformat()}
        self.assertTrue((await ha.timer_result("H01", original))[0])
        before = dict(timers)
        timers["long"] = {"status": "active", "created_duration": 120, "remaining": 120}
        self.assertTrue((await ha.timer_result("H02", before))[0])
        before = dict(timers)
        timers["long"] = {**timers["long"], "remaining": 89}
        self.assertTrue((await ha.timer_result("H03", before))[0])
        timers["long"] = {**timers["long"], "status": "cancelled"}
        self.assertTrue((await ha.timer_result("H04", before))[0])
        await ha.restore_timers()
        self.assertEqual(timers, original)
        self.assertEqual(ha.rpc.await_count, 2)

    async def test_timer_cleanup_does_not_remove_unknown_items(self):
        ha = HADev(None, None, None, {}, ())
        ha.timer_baseline = {}
        ha.timers = AsyncMock(return_value={"unknown": {"status": "active"}})
        ha.rpc = AsyncMock()
        with self.assertRaisesRegex(RunError, "TIMER_RESTORE_UNOWNED_ITEM"):
            await ha.restore_timers()
        ha.rpc.assert_not_awaited()

    async def test_h08_h09_isolated_shared_sqlcipher_fixture(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "hardware-qa.sqlite3"
            first_device = Store(path)
            second_device = None
            try:
                before = {"target": [], "control_sha256": "fixture-controls"}
                first_device.apply([{"action": "add", "fact": "A tartalék kulcs a fiókban van."}])
                self.assertEqual(first_device.db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                second_device = Store(path)
                observations = [dict(row) for row in second_device.memory_list()]
                after = {**before, "target": observations}
                self.assertEqual(grade_memory("H08", before, after), ("PASS", "TARGET_MEMORY_EXPECTED"))
                self.assertEqual(grade_memory("H09", after, after), ("PASS", "TARGET_MEMORY_EXPECTED"))
                self.assertEqual([dict(row) for row in first_device.memory_list()], observations)
            finally:
                if second_device is not None:
                    second_device.db.close()
                first_device.db.close()
        self.assertFalse(path.exists())
