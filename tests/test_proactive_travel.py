"""Standalone calculation and mocked HA service tests (no network)."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

spec = importlib.util.spec_from_file_location("proactive_travel", Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/proactive_travel.py")
travel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(travel)
ARRIVAL = "2099-01-01T18:00:00+01:00"


class TravelTests(unittest.IsolatedAsyncioTestCase):
    def test_fastest_route_rounds_up(self):
        self.assertEqual(travel.fastest_minutes({"routes": [{"duration": 48.1}, {"duration": 52}]}), 49)

    def test_invalid_routes(self):
        for payload in (None, {}, {"routes": []}, {"routes": [{"duration": True}, {"duration": -1}, {"duration": float("nan")}]}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                travel.fastest_minutes(payload)

    def test_departure_and_preparation(self):
        plan = travel.departure_plan(ARRIVAL, 48, 15, 10)
        self.assertEqual(plan["departure_at"], "2099-01-01T16:57:00+01:00")
        self.assertEqual(plan["reminder_at"], "2099-01-01T16:47:00+01:00")

    def test_previous_day(self):
        plan = travel.departure_plan("2099-01-01T00:15:00+01:00", 20, 15, 10)
        self.assertEqual(plan["reminder_at"], "2098-12-31T23:30:00+01:00")

    def test_reject_naive_and_bad_buffer(self):
        with self.assertRaises(ValueError):
            travel.departure_plan("2099-01-01T18:00:00", 48)
        with self.assertRaises(ValueError):
            travel.departure_plan(ARRIVAL, 48, -1)

    async def test_native_call(self):
        services = SimpleNamespace(has_service=Mock(return_value=True), async_call=AsyncMock(return_value={"routes": [{"duration": 48}]}))
        result = await travel.quote(SimpleNamespace(services=services), "zone.home", "zone.work", ARRIVAL)
        services.async_call.assert_awaited_once_with("waze_travel_time", "get_travel_times", {"origin": "zone.home", "destination": "zone.work", "region": "eu", "realtime": True, "units": "metric", "vehicle_type": "car"}, blocking=True, return_response=True, context=None)
        self.assertEqual(result["travel_minutes"], 48)
        self.assertFalse(result["delivery_enabled"])

    async def test_missing_service(self):
        services = SimpleNamespace(has_service=Mock(return_value=False), async_call=AsyncMock())
        with self.assertRaises(RuntimeError):
            await travel.quote(SimpleNamespace(services=services), "zone.home", "zone.work", ARRIVAL)
        services.async_call.assert_not_awaited()

    async def test_past_arrival_no_call(self):
        services = SimpleNamespace(has_service=Mock(return_value=True), async_call=AsyncMock())
        with self.assertRaises(ValueError):
            await travel.quote(SimpleNamespace(services=services), "zone.home", "zone.work", "2000-01-01T18:00:00+01:00")
        services.async_call.assert_not_awaited()

    async def test_upstream_error_no_fabricated_quote(self):
        services = SimpleNamespace(has_service=Mock(return_value=True), async_call=AsyncMock(side_effect=TimeoutError()))
        with self.assertRaises(TimeoutError):
            await travel.quote(SimpleNamespace(services=services), "zone.home", "zone.work", ARRIVAL)


    def test_coordinate_validation(self):
        self.assertEqual(travel.coordinate_pair("47.51072, 19.05748"), "47.51072,19.05748")
        self.assertEqual(travel.coordinate_pair("-33.9,151.2"), "-33.9,151.2")
        for value in ("91,19", "47,181", "nan,19", "47,inf", "47,19,3", "zone.home", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                travel.coordinate_pair(value)

    def test_resolved_route_metadata_roundtrip(self):
        trigger = travel.normalize_travel_trigger({"type":"travel", "origin":"zone.home",
            "destination":"Test station", "arrival_at":ARRIVAL,
            "destination_coordinates":"47.51072, 19.05748",
            "destination_resolved":"Test station, Test city",
            "destination_source":"https://example.org/station"})
        self.assertEqual(trigger["destination"], "Test station")
        self.assertEqual(trigger["destination_coordinates"], "47.51072,19.05748")
        self.assertEqual(travel.route_point(trigger, "destination"), "47.51072,19.05748")
        self.assertEqual(travel.route_point(trigger, "origin"), "zone.home")
        self.assertEqual(travel.normalize_travel_trigger(trigger), trigger)

    def test_incomplete_or_invalid_geocode_metadata_is_rejected(self):
        base = {"type":"travel", "origin":"zone.home", "destination":"Station", "arrival_at":ARRIVAL}
        for extra in ({"destination_resolved":"Station"},
                      {"destination_coordinates":"47,19","destination_source":"javascript:evil"},
                      {"destination_coordinates":"91,19"},
                      {"destination_coordinates":"47,19","destination_source":"https://example.org"},
                      {"origin_coordinates":"47,19","origin_source":"https://user:pass@example.org","origin_resolved":"Home"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                travel.normalize_travel_trigger(dict(base, **extra))
