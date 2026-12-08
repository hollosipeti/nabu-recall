"""Standalone policy tests: no Home Assistant dependencies."""
from datetime import datetime
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("voice_policy", Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/proactive_voice_policy.py")
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


class VoicePolicyTests(unittest.TestCase):
    def at(self, hour, minute=0):
        return datetime(2099, 1, 1, hour, minute)

    def test_default_boundaries(self):
        for hour, minute, allowed in [(7, 59, False), (8, 0, True), (21, 59, True), (22, 0, False)]:
            self.assertEqual(policy.voice_allowed(self.at(hour, minute)), allowed)

    def test_minute_precision(self):
        self.assertFalse(policy.voice_allowed(self.at(8, 14), "08:15", "21:45"))
        self.assertTrue(policy.voice_allowed(self.at(8, 15), "08:15", "21:45"))
        self.assertFalse(policy.voice_allowed(self.at(21, 45), "08:15", "21:45"))

    def test_midnight_wrap(self):
        self.assertTrue(policy.voice_allowed(self.at(23), "22:00", "06:00"))
        self.assertTrue(policy.voice_allowed(self.at(5, 59), "22:00", "06:00"))
        self.assertFalse(policy.voice_allowed(self.at(6), "22:00", "06:00"))

    def test_equal_disables(self):
        self.assertFalse(policy.voice_allowed(self.at(8), "08:00", "08:00"))

    def test_invalid(self):
        for value in ("24:00", "08:60", "8:00", None):
            with self.assertRaises(ValueError):
                policy.clock_minutes(value)
