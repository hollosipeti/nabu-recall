"""Offline tests of the live reminder confirmation boundary."""
import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_confirmation_test")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
confirmation = importlib.import_module(package.__name__ + ".proactive_confirmation")
drafts = importlib.import_module(package.__name__ + ".proactive_draft")


class ConfirmationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.entry = SimpleNamespace(options={
            "proactive_enabled": True, "proactive_delivery_enabled": True,
            "proactive_recipients": {"person.test": "notify.test"},
            "proactive_satellites": ["assist_satellite.test"],
        })
        self.hass = SimpleNamespace(config=SimpleNamespace(time_zone="Europe/Budapest"),
            states={"person.test": SimpleNamespace(attributes={"friendly_name": "Test"}),
                    "notify.test": object(), "assist_satellite.test": object(),
                    "sensor.test": SimpleNamespace(attributes={"friendly_name": "Sensor"})},
            services=SimpleNamespace(has_service=Mock(return_value=True)))
        self.registry = SimpleNamespace(create=AsyncMock(return_value="task"))
        self.trigger = {"type": "time", "at": "2099-01-01T10:00:00+01:00"}

    def proposal(self, channel="phone"):
        return confirmation.prepare(self.hass, self.entry, "person.test",
                                    "Test reminder", self.trigger, channel)

    async def test_proposal_then_save(self):
        proposal = self.proposal()
        self.registry.create.assert_not_awaited()
        self.assertIn("2099.01.01. 10:00", confirmation.describe(self.hass, proposal))
        self.assertEqual(await confirmation.commit(self.hass, self.entry, self.registry, proposal), "task")
        self.registry.create.assert_awaited_once_with("Test reminder", proposal["trigger"],
            recipient="person.test", deliver_enabled=True, allow_shared_voice=False, start_conversation=False)

    async def test_revision_changed(self):
        proposal = self.proposal()
        self.entry.options["proactive_voice_both"] = True
        with self.assertRaises(ValueError):
            await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.create.assert_not_awaited()

    async def test_target_removed(self):
        proposal = self.proposal()
        self.hass.states.pop("notify.test")
        with self.assertRaises(ValueError):
            await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.create.assert_not_awaited()

    async def test_voice_requires_separate_permission(self):
        proposal = self.proposal("voice")
        self.assertIn("közös hangos bemondás", confirmation.describe(self.hass, proposal))
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.assertTrue(self.registry.create.call_args.kwargs["allow_shared_voice"])
        self.assertFalse(self.registry.create.call_args.kwargs["start_conversation"])

    async def test_conversation_opt_in(self):
        with self.assertRaises(ValueError):
            self.proposal("conversation")
        self.entry.options["proactive_conversation_enabled"] = True
        proposal = self.proposal("conversation")
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.assertTrue(self.registry.create.call_args.kwargs["start_conversation"])

    def test_expired_time_rejected(self):
        self.trigger["at"] = "2000-01-01T10:00:00+01:00"
        with self.assertRaises(ValueError):
            self.proposal()

    def test_confirmation_exact(self):
        for text in ("Igen.", "Igen, mentsd el!", "Jóváhagyom"):
            self.assertTrue(confirmation.is_confirmation(text))
        for text in ("igen, de holnap", "nem", "kapcsold fel a lámpát", "igen és töröld"):
            self.assertFalse(confirmation.is_confirmation(text))

    def test_session_single_use(self):
        cache = drafts.Drafts()
        key = ("conversation", None, "device", "satellite")
        self.assertTrue(cache.put_confirmation(key, self.proposal()))
        self.assertIsNone(cache.take(("conversation", None, "other", "satellite")))
        self.assertEqual(cache.take(key)["operation"], "confirm")
        self.assertIsNone(cache.take(key))

    def test_expiry(self):
        cache = drafts.Drafts()
        key = ("conversation", None, "device", "satellite")
        with patch.object(drafts, "monotonic", return_value=0):
            cache.put_confirmation(key, self.proposal())
        with patch.object(drafts, "monotonic", return_value=drafts.TTL + 1):
            self.assertIsNone(cache.take(key))

    def test_unknown_session(self):
        self.assertFalse(drafts.Drafts().put_confirmation(None, self.proposal()))
