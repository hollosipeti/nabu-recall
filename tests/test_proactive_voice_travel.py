"""Offline tests for the voice-to-travel boundary, using mocked HA services."""
import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_voice_trip_test")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
trip = importlib.import_module(package.__name__ + ".proactive_travel_task")
confirmation = importlib.import_module(package.__name__ + ".proactive_confirmation")
routing = importlib.import_module(package.__name__ + ".proactive_intent")


class VoiceTripTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.entry = SimpleNamespace(options={
            "proactive_enabled": True, "proactive_delivery_enabled": True,
            "proactive_waze_enabled": True, "proactive_recipients": {"person.test": "notify.test"},
            "proactive_calendars": ["calendar.test"],
            "proactive_arrival_buffer": 25, "proactive_preparation": 20,
        })
        self.hass = SimpleNamespace(config=SimpleNamespace(time_zone="Europe/Budapest"),
            states={"person.test": SimpleNamespace(attributes={"friendly_name": "Test"}),
                    "notify.test": object(), "zone.home": SimpleNamespace(attributes={"friendly_name": "Otthon"})},
            services=SimpleNamespace(has_service=Mock(return_value=True), async_call=AsyncMock()))
        self.registry = SimpleNamespace(create=AsyncMock(return_value="task"))
        self.values = {"recipient": "person.test", "message": "Test trip", "destination": "Test destination",
                       "arrival_at": "2099-01-01T18:00:00+01:00"}

    async def test_build_and_confirm(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, self.values)
        self.assertEqual(trigger["origin"], "zone.home")
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)
        self.registry.create.assert_not_awaited()
        self.hass.services.async_call.assert_not_awaited()
        self.assertIn("20 perc", confirmation.describe(self.hass, proposal, self.entry.options))
        self.assertIn("25 perc", confirmation.describe(self.hass, proposal, self.entry.options))
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.create.assert_awaited_once()

    async def test_travel_voice_default_requires_opt_in_and_explicit_phone_wins(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, self.values)
        self.assertEqual(confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)["channel"], "phone")
        self.entry.options.update(proactive_travel_voice=True, proactive_satellites=["assist_satellite.primary"])
        self.hass.states["assist_satellite.primary"] = object()
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)
        self.assertEqual(proposal["channel"], "voice")
        self.assertIn("Telefonos értesítést küldök", confirmation.describe(self.hass, proposal, self.entry.options))
        self.assertIn("elsődleges hangasszisztensen", confirmation.describe(self.hass, proposal, self.entry.options))
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.assertTrue(self.registry.create.await_args.kwargs["allow_shared_voice"])
        self.assertEqual(confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger, "phone")["channel"], "phone")

    async def test_evaluate_real_path(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, dict(self.values, arrival_buffer=0))
        self.hass.services.async_call.return_value = {"routes": [{"duration": 48}]}
        status, plan = await trip.evaluate_travel(self.hass, self.entry, {"recipient": "person.test", "trigger": trigger})
        self.assertEqual(status, "pending")
        self.assertEqual(plan["travel_minutes"], 48)
        self.assertEqual(plan["arrival_buffer"], 0)
        self.assertEqual(plan["preparation"], 20)

    async def test_removed_recipient(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, self.values)
        self.entry.options["proactive_recipients"] = {}
        self.assertEqual(await trip.evaluate_travel(self.hass, self.entry, {"recipient": "person.test", "trigger": trigger}), ("needs_review", None))
        self.hass.services.async_call.assert_not_awaited()

    async def test_calendar_commit_revalidation(self):
        self.hass.services.async_call.return_value = {"calendar.test": {"events": [
            {"summary": "Test event", "start": "2099-01-01T18:00:00+01:00", "location": "Test destination"}]}}
        values = {"recipient": "person.test", "calendar_entity": "calendar.test",
                  "event_title": "Test event", "event_day": "2099-01-01"}
        trigger = await trip.build_travel_trigger(self.hass, self.entry, values)
        self.assertEqual(trigger["destination"], "Test destination")
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)
        self.hass.services.async_call.return_value = {"calendar.test": {"events": []}}
        with self.assertRaises(ValueError):
            await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.create.assert_not_awaited()

    async def test_dynamic_origin_blocked_in_voice(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, dict(self.values, origin="person.test"))
        with self.assertRaises(ValueError):
            confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)

    async def test_unavailable_waze(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, self.values)
        self.hass.services.has_service.return_value = False
        with self.assertRaises(ValueError):
            confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)

    def test_native_timers(self):
        for phrase in ("Indíts egy 10 perces időzítőt!", "Mennyi idő van hátra az időzítőből?",
                       "Állítsd le az időzítőt!", "Szólj, amikor lejár az időzítő!",
                       "Indíts visszaszámlálást!", "Töröld a timert!"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(routing.reminder_operation(phrase))
                self.assertTrue(routing.native_timer_request(phrase))

    def test_departure_requests(self):
        for phrase in ("Szólj, mikor kell elindulnom!", "Emlékeztess, amikor indulnom kell!",
                       "Emlékeztesd Petit az indulásra!"):
            self.assertEqual(routing.reminder_operation(phrase), "create")
            self.assertTrue(routing.travel_request(phrase))
        self.assertFalse(routing.travel_request("Emlékeztess holnap a bevásárlásra!"))
        self.assertFalse(routing.travel_request("Szólj, amikor Betti megérkezik!"))
        self.assertFalse(routing.travel_request("Emlékeztess az utazásra való pakolásra!"))


    async def test_resolved_coordinates_are_used_for_each_waze_evaluation(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, dict(self.values,
            destination_coordinates="47.51072,19.05748", destination_resolved="Station, Test city",
            destination_source="https://example.org/station"))
        self.assertEqual(trigger["destination"], "Test destination")
        self.hass.services.async_call.return_value = {"routes":[{"duration":33.2666666667}]}
        for _ in range(2):
            status, plan = await trip.evaluate_travel(self.hass, self.entry, {"recipient":"person.test","trigger":trigger})
            self.assertEqual(status, "pending")
            self.assertEqual(plan["travel_minutes"], 34)
            self.assertEqual(self.hass.services.async_call.call_args.args[2]["destination"], "47.51072,19.05748")
            self.assertEqual(self.hass.services.async_call.call_args.args[2]["origin"], "zone.home")
        self.assertEqual(self.hass.services.async_call.await_count, 2)
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)
        self.assertIn("Station, Test city", confirmation.describe(self.hass, proposal, self.entry.options))
        self.assertNotIn("Test destination", confirmation.describe(self.hass, proposal, self.entry.options))

    async def test_compact_hungarian_travel_confirmation_keeps_actual_candidate(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, dict(self.values,
            message="Indulási emlékeztető.", destination="Budapesti Nyugati pályaudvar",
            destination_coordinates="47.5108,19.0575",
            destination_resolved="Nyugati pályaudvar, Budapest",
            destination_source="https://example.org/station"))
        self.hass.states["zone.home"].attributes["friendly_name"] = "English Home"
        proposal = confirmation.prepare(self.hass, self.entry, "person.test",
                                        "Indulási emlékeztető.", trigger)
        spoken = confirmation.describe(self.hass, proposal, self.entry.options)
        self.assertEqual(spoken.casefold().count("nyugati pályaudvar"), 1)
        for part in ("Nyugati pályaudvar, Budapest", "18 óra 00 perc", "20 perc", "25 perc", "Mentsem"):
            self.assertIn(part, spoken)
        for part in ("English Home", "talált hely", "47.5108"):
            self.assertNotIn(part, spoken)
        self.assertNotIn("Üzenet:", spoken)
        self.assertEqual(proposal["trigger"], trigger)
        self.registry.create.assert_not_awaited()

    async def test_other_origin_and_custom_message_and_distinct_candidate_are_preserved(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, dict(self.values,
            origin="Másik cím", origin_coordinates="47,19",
            destination="Állomás", destination_coordinates="48,20",
            destination_resolved="Keleti pályaudvar, Budapest",
            destination_source="https://example.org/station"))
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Vidd a jegyed!", trigger)
        spoken = confirmation.describe(self.hass, proposal, self.entry.options)
        for part in ("Másik cím", "47,19", "Keleti pályaudvar, Budapest", "Vidd a jegyed!"):
            self.assertIn(part, spoken)
        self.assertEqual(spoken.count("Keleti pályaudvar"), 1)
        self.assertNotIn("talált hely", spoken)

    async def test_calendar_coordinates_do_not_replace_event_location(self):
        self.hass.services.async_call.return_value = {"calendar.test":{"events":[
            {"summary":"Test event","start":"2099-01-01T18:00:00+01:00","location":"Station"}]}}
        trigger = await trip.build_travel_trigger(self.hass, self.entry, {
            "recipient":"person.test","calendar_entity":"calendar.test","event_title":"Test event",
            "event_day":"2099-01-01","destination_coordinates":"47,19",
            "destination_resolved":"Station, Test city","destination_source":"https://example.org"})
        self.assertEqual(trigger["calendar"]["location"], "Station")
        self.assertEqual(trigger["destination"], "Station")
        self.assertTrue(await trip.revalidate_calendar(self.hass, self.entry, trigger))
