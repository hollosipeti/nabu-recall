"""Offline tests for travel normalization, policy and buffer precedence."""
import importlib.util
from pathlib import Path
from datetime import datetime, timedelta, timezone
import unittest

spec = importlib.util.spec_from_file_location("proactive_travel", Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/proactive_travel.py")
travel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(travel)


class DynamicTravelTests(unittest.TestCase):
    def setUp(self):
        self.arrival = datetime(2099, 1, 1, 17, tzinfo=timezone.utc)
        self.trigger = {"type": "travel", "origin": "zone.home", "destination": "Test address", "arrival_at": "2099-01-01T18:00:00+01:00"}

    def test_normalize(self):
        result = travel.normalize_travel_trigger(self.trigger)
        self.assertEqual(result["arrival_at"], self.arrival.isoformat())
        self.assertEqual(result["region"], "eu")

    def test_blank_destination(self):
        with self.assertRaises(ValueError):
            travel.normalize_travel_trigger(dict(self.trigger, destination=" "))

    def test_override_zero(self):
        self.assertEqual(travel.effective_buffers({"arrival_buffer": 0}, {"arrival_buffer": 30, "preparation": 20}), (0, 20))

    def test_system_defaults(self):
        self.assertEqual(travel.effective_buffers({}, {}), (15, 10))

    def test_outside_window(self):
        now = self.arrival - timedelta(hours=10)
        self.assertEqual(travel.next_travel_check(now, self.arrival), self.arrival - timedelta(hours=6))

    def test_normal_check(self):
        now = self.arrival - timedelta(hours=3)
        plan = travel.departure_plan(self.arrival.isoformat(), 48)
        self.assertEqual(travel.next_travel_check(now, self.arrival, plan), now + timedelta(minutes=15))

    def test_near_due(self):
        plan = travel.departure_plan(self.arrival.isoformat(), 48)
        due = travel.parse_arrival(plan["reminder_at"])
        now = due - timedelta(minutes=3)
        self.assertEqual(travel.next_travel_check(now, self.arrival, plan), due)

    def test_expired(self):
        self.assertIsNone(travel.next_travel_check(self.arrival, self.arrival))

    def test_calendar_link_validation(self):
        link = {"entity_id": "calendar.test", "title": "Test", "day": "2099-01-01", "location": ""}
        self.assertEqual(travel.normalize_travel_trigger(dict(self.trigger, calendar=link))["calendar"], link)
        with self.assertRaises(ValueError):
            travel.normalize_travel_trigger(dict(self.trigger, calendar=dict(link, entity_id="sensor.test")))
