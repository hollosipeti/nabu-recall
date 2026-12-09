"""Offline tests of the read-only dashboard projection."""
import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_agenda_test")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
agenda = importlib.import_module(package.__name__ + ".agenda_data")


class AgendaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.task = {"id":"a", "message":"Test", "recipient":"person.test",
                     "status":"pending", "trigger":{"type":"travel", "arrival_at":"2099-01-01T14:00:00+00:00",
                     "origin":"private", "destination":"Station", "calendar":{"entity_id":"calendar.test","title":"Meeting","day":"2099-01-01","location":"private"}},
                     "delivery_report":{"message":"private report"}, "travel_plan":{"travel_minutes":34,"departure_at":"2099-01-01T13:16:00+00:00"}}
        self.registry = SimpleNamespace(list_tasks=AsyncMock(return_value=[self.task]))
        self.entries = {"test":SimpleNamespace(title="Test",options={"proactive_enabled":True})}
        self.hass = SimpleNamespace(data={"nabu_recall":{"proactive_registries":{"test":self.registry}}},
            config_entries=SimpleNamespace(async_get_entry=self.entries.get),
            states={"person.test":SimpleNamespace(attributes={"friendly_name":"Test person"})})

    async def test_minimal_read_only_projection(self):
        result = await agenda.agenda_payload(self.hass)
        self.assertEqual(result["status"], "ok")
        row, = result["tasks"]
        self.assertEqual(row["recipient_name"], "Test person")
        self.assertEqual(row["plan"]["travel_minutes"],34)
        self.assertEqual(row["calendar"]["entity_id"],"calendar.test")
        self.assertNotIn("location",row["calendar"])
        self.assertNotIn("delivery_report",row)
        self.assertNotIn("origin",row)
        self.assertFalse(row["history"])

    async def test_multiple_entries_require_explicit_selection(self):
        self.entries["second"] = SimpleNamespace(title="Second",options={"proactive_enabled":True})
        self.hass.data["nabu_recall"]["proactive_registries"]["second"] = self.registry
        self.assertEqual((await agenda.agenda_payload(self.hass))["status"],"choose_entry")
        self.registry.list_tasks.assert_not_awaited()
        self.assertEqual((await agenda.agenda_payload(self.hass,"test"))["status"],"ok")
        self.assertEqual((await agenda.agenda_payload(self.hass,"unknown"))["status"],"choose_entry")

    async def test_disabled_entry_not_exposed(self):
        self.entries["test"].options["proactive_enabled"] = False
        self.assertEqual((await agenda.agenda_payload(self.hass,"test"))["status"],"unavailable")
        self.registry.list_tasks.assert_not_awaited()
