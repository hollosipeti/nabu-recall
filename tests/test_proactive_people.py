"""Offline validation tests for simplified proactive settings."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("proactive_people", Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/proactive_people.py")
people = importlib.util.module_from_spec(spec)
spec.loader.exec_module(people)


class PeopleTests(unittest.TestCase):
    def test_mapping(self):
        value = {"person.a": "notify.phone_a", "person.b": ""}
        self.assertEqual(people.normalize_recipients(value), value)

    def test_duplicate_phone(self):
        with self.assertRaises(ValueError):
            people.normalize_recipients({"person.a": "notify.phone", "person.b": "notify.phone"})

    def test_no_script(self):
        with self.assertRaises(ValueError):
            people.normalize_recipients({"person.a": "script.old"})

    def test_primary_order(self):
        self.assertEqual(people.normalize_satellites(["assist_satellite.a", "assist_satellite.b"], "assist_satellite.b"),
                         ["assist_satellite.b", "assist_satellite.a"])

    def test_unselected_primary(self):
        with self.assertRaises(ValueError):
            people.normalize_satellites(["assist_satellite.a"], "assist_satellite.b")

    def test_common_buffers(self):
        self.assertEqual(people.common_buffers({}), {"arrival_buffer": 15, "preparation": 10})
        self.assertEqual(people.common_buffers({"proactive_arrival_buffer": 0, "proactive_preparation": 20}),
                         {"arrival_buffer": 0, "preparation": 20})

    def test_legacy_not_authorized(self):
        self.assertEqual(people.recipient_ids({"proactive_people": {"person.a": {"notify_script": "script.old"}}}), {})


    def test_exact_configured_id_and_invalid_inputs(self):
        names = {"person.one":["Parent"], "person.two":["person.unknown"]}
        self.assertEqual(people.resolve_recipient("person.one", names), "person.one")
        self.assertIsNone(people.resolve_recipient("person.unknown", names))
        self.assertIsNone(people.resolve_recipient(None, names))
