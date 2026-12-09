"""Offline tests of the APP config contract and HTML form."""
import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock
from multidict import MultiDict

ROOT = Path(__file__).resolve().parents[1]
package = ModuleType("_recall_config_test")
package.__path__ = [str(ROOT / "custom_components/nabu_recall")]
sys.modules[package.__name__] = package


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


config = load(package.__name__ + ".proactive_config", ROOT / "custom_components/nabu_recall/proactive_config.py")
ui = load("recall_config_ui_test", ROOT / "nabu_recall/proactive_config_ui.py")


class States(dict):
    def async_all(self, domain):
        return [state for state in self.values() if state.entity_id.startswith(domain + ".")]


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.states = States()
        for name in ("person.test", "notify.phone", "assist_satellite.test", "calendar.test"):
            self.states[name] = SimpleNamespace(entity_id=name, attributes={"friendly_name": name}, state="home")
        self.entry = SimpleNamespace(options={"proactive_app_edit": True, "calendar_entity": "calendar.test"})
        self.hass = SimpleNamespace(states=self.states, config_entries=SimpleNamespace(
            async_update_entry=Mock(side_effect=lambda entry, options: setattr(entry, "options", options))))
        self.read = config.read_config(self.hass, self.entry)
        self.values = self.read["values"]

    def test_read_no_secret_or_state(self):
        self.assertNotIn("calendar_entity", self.read["values"])
        self.assertEqual(self.read["choices"]["notify"], [{"id": "notify.phone", "name": "notify.phone"}])
        self.assertEqual(self.values["proactive_preparation"], 10)

    def test_history_retention_settings(self):
        self.assertEqual(self.values["proactive_history_days"], 14)
        for days in (0, 7, 14, 30, 45, 90):
            self.assertEqual(config.validate_config(self.hass, dict(self.values, proactive_history_days=days))["proactive_history_days"], days)
        for days in (True, -1, 15, "14"):
            with self.assertRaises(ValueError):
                config.validate_config(self.hass, dict(self.values, proactive_history_days=days))
        self.assertIn("Megőrzési idő", ui.render_editor("test", self.read, "token"))

    def test_save_preserves_calendar(self):
        self.values["proactive_preparation"] = 20
        result = config.apply_config(self.hass, self.entry, self.read["revision"], self.values)
        self.assertEqual(self.entry.options["calendar_entity"], "calendar.test")
        self.assertEqual(result["values"]["proactive_preparation"], 20)
        self.assertNotEqual(result["revision"], self.read["revision"])

    def test_conflict(self):
        self.entry.options["calendar_entity"] = "calendar.changed"
        with self.assertRaises(RuntimeError):
            config.apply_config(self.hass, self.entry, self.read["revision"], self.values)
        self.hass.config_entries.async_update_entry.assert_not_called()

    def test_disabled(self):
        self.entry.options["proactive_app_edit"] = False
        with self.assertRaises(PermissionError):
            config.apply_config(self.hass, self.entry, config.revision(self.entry.options), self.values)

    def test_no_arbitrary_fields(self):
        with self.assertRaises(ValueError):
            config.validate_config(self.hass, dict(self.values, token="secret"))

    def test_missing_entity(self):
        self.values["proactive_recipients"] = {"person.test": "notify.missing"}
        with self.assertRaises(ValueError):
            config.validate_config(self.hass, self.values)

    def test_routing_change_cannot_enable_delivery(self):
        self.values.update(proactive_recipients={"person.test": "notify.phone"}, proactive_delivery_enabled=True)
        with self.assertRaises(ValueError):
            config.apply_config(self.hass, self.entry, self.read["revision"], self.values)
        self.hass.config_entries.async_update_entry.assert_not_called()

    def test_routing_then_enable(self):
        self.values["proactive_recipients"] = {"person.test": "notify.phone"}
        first = config.apply_config(self.hass, self.entry, self.read["revision"], self.values)
        first["values"]["proactive_delivery_enabled"] = True
        config.apply_config(self.hass, self.entry, first["revision"], first["values"])
        self.assertTrue(self.entry.options["proactive_delivery_enabled"])

    def test_legacy_requires_migration(self):
        self.entry.options["proactive_people"] = {}
        with self.assertRaises(ValueError):
            config.apply_config(self.hass, self.entry, config.revision(self.entry.options), self.values)

    def test_form_roundtrip(self):
        form = MultiDict({"entry": "test", "revision": self.read["revision"], "csrf": "test",
                          "confirm": "1", "proactive_voice_start": "08:00", "proactive_voice_end": "22:00",
                          "proactive_preparation": "10", "proactive_arrival_buffer": "15",
                          "recipient:person.test": "notify.phone", "satellites": "assist_satellite.test",
                          "primary": "assist_satellite.test", "calendars": "calendar.test", "proactive_enabled": "1"})
        entry, rev, values = ui.parse_form(form)
        self.assertEqual(entry, "test")
        self.assertEqual(rev, self.read["revision"])
        self.assertEqual(config.validate_config(self.hass, values)["proactive_recipients"], {"person.test": "notify.phone"})
        self.assertIn("Mentés a Home Assistantba", ui.render_editor(entry, self.read, "test"))
        form.add("entry", "other")
        with self.assertRaises(ValueError):
            ui.parse_form(form)

    def test_html_escaped(self):
        self.read["choices"]["person"][0]["name"] = "<script>alert(1)</script>"
        page = ui.render_editor("test", self.read, "test")
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
