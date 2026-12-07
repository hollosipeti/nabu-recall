"""Offline tests for APP snapshot validation and read-only rendering."""
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("proactive_ui", Path(__file__).resolve().parents[1] / "nabu_recall/proactive_ui.py")
ui = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ui)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.cache = {}
        self.data = {"entry_id": "test", "captured_at": "2026-12-07T20:00:00+00:00",
                     "enabled": True, "delivery": False, "waze": True, "conversation": False,
                     "voice_both": False, "voice_start": "08:00", "voice_end": "22:00",
                     "buffers": {"preparation": 10, "arrival_buffer": 15},
                     "recipients": {"person.test": "notify.phone"},
                     "satellites": ["assist_satellite.test"], "calendars": ["calendar.test"],
                     "counts": {"pending": 2, "submitted": 1}}

    def test_valid(self):
        ui.accept_snapshot(self.cache, self.data)
        page = ui.render_proactive(self.cache)
        self.assertIn("notify.phone", page)
        self.assertIn("pending: 2", page)
        self.assertIn("Készülődés: 10 perc", page)
        self.assertNotIn("<form", page)

    def test_missing(self):
        self.assertIn("Még nem érkezett", ui.render_proactive(self.cache))

    def test_stale(self):
        with patch.object(ui, "monotonic", return_value=0):
            ui.accept_snapshot(self.cache, self.data)
        with patch.object(ui, "monotonic", return_value=301):
            self.assertIn("régebbi, mint 5 perc", ui.render_proactive(self.cache))

    def test_older_snapshot(self):
        ui.accept_snapshot(self.cache, self.data)
        with self.assertRaises(ValueError):
            ui.accept_snapshot(self.cache, dict(self.data, captured_at="2026-12-07T19:00:00+00:00"))
        self.assertEqual(self.cache["test"][0], self.data)

    def test_extra_fields(self):
        with self.assertRaises(ValueError):
            ui.accept_snapshot(self.cache, dict(self.data, token="secret"))

    def test_invalid_entity(self):
        with self.assertRaises(ValueError):
            ui.accept_snapshot(self.cache, dict(self.data, recipients={"person.test": "<script>"}))

    def test_bad_counts(self):
        with self.assertRaises(ValueError):
            ui.accept_snapshot(self.cache, dict(self.data, counts={"pending": 500, "submitted": 1}))

    def test_disabled_counts_unknown(self):
        ui.accept_snapshot(self.cache, dict(self.data, enabled=False, counts=None))
        self.assertIn("Nem elérhető", ui.render_proactive(self.cache))

    def test_invalid_time(self):
        with self.assertRaises(ValueError):
            ui.accept_snapshot(self.cache, dict(self.data, voice_end="24:00"))

    def test_cache_limit(self):
        for i in range(ui.MAX_ENTRIES):
            ui.accept_snapshot(self.cache, dict(self.data, entry_id=str(i)))
        with self.assertRaises(ValueError):
            ui.accept_snapshot(self.cache, self.data)
