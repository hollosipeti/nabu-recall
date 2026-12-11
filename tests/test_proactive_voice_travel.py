"""Offline tests for the voice-to-travel boundary, using mocked HA services."""
import importlib
from datetime import datetime, timedelta, timezone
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
            states={"person.test": SimpleNamespace(state="not_home", last_updated=datetime.now(timezone.utc),
                           attributes={"friendly_name": "Test", "latitude": 47.68, "longitude": 16.58, "gps_accuracy": 15}),
                    "notify.test": object(), "zone.home": SimpleNamespace(attributes={"friendly_name": "Otthon"})},
            services=SimpleNamespace(has_service=Mock(return_value=True), async_call=AsyncMock()))
        self.registry = SimpleNamespace(create=AsyncMock(return_value="task"))
        self.values = {"recipient": "person.test", "message": "Test trip", "destination": "Test destination",
                       "arrival_at": "2099-01-01T18:00:00+01:00"}

    async def test_build_and_confirm(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, self.values)
        self.assertEqual(trigger["origin"], "person.test")
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)
        self.registry.create.assert_not_awaited()
        self.hass.services.async_call.assert_not_awaited()
        spoken = confirmation.describe(self.hass, proposal, self.entry.options)
        self.assertNotIn("20 perc", spoken)
        self.assertNotIn("25 perc", spoken)
        self.assertEqual(confirmation.common_buffers(self.entry.options),
                         {"preparation": 20, "arrival_buffer": 25})
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.registry.create.assert_awaited_once()

    async def test_travel_voice_default_requires_opt_in_and_explicit_phone_wins(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, self.values)
        self.assertEqual(confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)["channel"], "phone")
        self.entry.options.update(proactive_travel_voice=True, proactive_satellites=["assist_satellite.primary"])
        self.hass.states["assist_satellite.primary"] = object()
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)
        self.assertEqual(proposal["channel"], "voice")
        spoken = confirmation.describe(self.hass, proposal, self.entry.options)
        self.assertNotIn("telefon", spoken.casefold())
        self.assertNotIn("hangasszisztens", spoken.casefold())
        await confirmation.commit(self.hass, self.entry, self.registry, proposal)
        self.assertTrue(self.registry.create.await_args.kwargs["allow_shared_voice"])
        explicit = confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger, "phone")
        self.assertEqual(explicit["channel"], "phone")
        self.assertIn("Csak telefonon", confirmation.describe(self.hass, explicit, self.entry.options))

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

    async def test_dynamic_origin_allowed_only_for_recipient(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, dict(self.values, origin="person.test"))
        self.assertEqual(confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", trigger)["trigger"], trigger)
        self.entry.options["proactive_recipients"]["person.other"] = ""
        with self.assertRaises(ValueError):
            await trip.build_travel_trigger(self.hass, self.entry, dict(self.values, origin="person.other"))
        with self.assertRaises(ValueError):
            confirmation.prepare(self.hass, self.entry, "person.test", "Test trip", dict(trigger, origin="person.other"))
        with self.assertRaises(ValueError):
            await trip.build_travel_trigger(self.hass, self.entry, dict(self.values, origin="device_tracker.other"))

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
            self.assertEqual(self.hass.services.async_call.call_args.args[2]["origin"], "47.68,16.58")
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
        for part in ("Nyugati pályaudvar, Budapest", "18 óra", "Mentsem"):
            self.assertIn(part, spoken)
        for part in ("English Home", "talált hely", "47.5108", "20 perc", "25 perc"):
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

    async def test_each_evaluation_uses_new_recipient_location_not_home(self):
        trigger=await trip.build_travel_trigger(self.hass,self.entry,self.values)
        self.hass.services.async_call.return_value={"routes":[{"duration":180}]}
        for lat,lon in ((47.68,16.58),(47.5,19.1)):
            self.hass.states["person.test"].attributes.update(latitude=lat,longitude=lon)
            status,plan=await trip.evaluate_travel(self.hass,self.entry,{"recipient":"person.test","trigger":trigger})
            self.assertEqual(status,"pending")
            self.assertEqual(self.hass.services.async_call.call_args.args[2]["origin"],f"{lat},{lon}")
            self.assertEqual(trigger["origin"],"person.test")
            self.assertNotIn("origin_coordinates",trigger)
            self.assertNotIn("origin_coordinates",plan)
        self.assertEqual(self.hass.services.async_call.await_count,2)

    async def test_fixed_home_override_preserves_existing_route(self):
        trigger=await trip.build_travel_trigger(self.hass,self.entry,dict(self.values,origin="zone.home"))
        self.hass.states["person.test"].state="unavailable"
        self.hass.services.async_call.return_value={"routes":[{"duration":30}]}
        await trip.evaluate_travel(self.hass,self.entry,{"recipient":"person.test","trigger":trigger})
        self.assertEqual(self.hass.services.async_call.call_args.args[2]["origin"],"zone.home")

    async def test_invalid_stale_or_low_accuracy_location_never_queries_waze(self):
        trigger=await trip.build_travel_trigger(self.hass,self.entry,self.values)
        state=self.hass.states["person.test"]
        base=dict(state.attributes)
        for changes,stamp,availability in (
            ({},datetime.now(timezone.utc)-timedelta(hours=2),"not_home"),
            ({"latitude":float("nan")},datetime.now(timezone.utc),"not_home"),
            ({"longitude":181},datetime.now(timezone.utc),"not_home"),
            ({"gps_accuracy":1500},datetime.now(timezone.utc),"not_home"),
            ({},datetime.now(timezone.utc),"unavailable"),
            ({"source":"device_tracker.missing"},datetime.now(timezone.utc),"not_home"),
        ):
            state.attributes={**base,**changes}
            state.last_updated=stamp
            state.state=availability
            with self.assertRaises(trip.RecipientLocationError):
                await trip.evaluate_travel(self.hass,self.entry,{"recipient":"person.test","trigger":trigger})
        self.hass.services.async_call.assert_not_awaited()

    async def test_stale_tracker_rejected_even_when_person_state_recent(self):
        state=self.hass.states["person.test"]
        state.attributes["source"]="device_tracker.test"
        self.hass.states["device_tracker.test"]=SimpleNamespace(state="not_home",
            last_updated=datetime.now(timezone.utc)-timedelta(hours=2),attributes={})
        with self.assertRaises(trip.RecipientLocationError):
            trip.recipient_position(self.hass,"person.test")

    async def test_short_deadline_preview_warns_and_preserves_requested_deadline(self):
        arrival=(datetime.now(timezone.utc)+timedelta(minutes=20)).isoformat()
        trigger=await trip.build_travel_trigger(self.hass,self.entry,dict(self.values,arrival_at=arrival))
        self.hass.services.async_call.return_value={"routes":[{"duration":180}]}
        plan=await trip.preview_travel(self.hass,self.entry,"person.test",trigger)
        self.assertTrue(plan["arrival_unreachable"])
        proposal=confirmation.prepare(self.hass,self.entry,"person.test","Test trip",trigger)
        proposal["travel_preview"]=plan
        spoken=confirmation.describe(self.hass,proposal,self.entry.options)
        self.assertIn("180 perc",spoken)
        self.assertIn("nem tartható",spoken)
        self.assertIn("legkorábbi érkezés",spoken)
        self.assertTrue(spoken.startswith("Test kért érkezése a Waze szerint nem tartható."))
        self.assertNotIn("47.68",spoken)
        self.assertNotIn("person.test",spoken)
        self.assertEqual(trigger["arrival_at"],arrival)
        self.registry.create.assert_not_awaited()
        await confirmation.commit(self.hass,self.entry,self.registry,proposal)
        self.registry.create.assert_awaited_once()
        self.assertEqual(self.hass.services.async_call.await_count,1)

    def test_joined_reminder_imperative_is_routed(self):
        for phrase in ("EmlékeztesdTesztet, hogy húsz perc múlva érjen a budapesti Nyugati pályaudvarra!",
                       "emlékeztesdtesztet holnap", "Kérlek, emlékeztesdTesztet holnap!"):
            self.assertEqual(routing.reminder_operation(phrase),"create")
        self.assertIsNone(routing.reminder_operation("Hozz létre egy emlékeztető nevű naptáreseményt."))

    def test_confirmed_home_without_gps_uses_configured_zone(self):
        state=self.hass.states["person.test"]
        state.state="home"
        state.attributes={"friendly_name":"Test"}
        self.hass.states["zone.home"].attributes.update(latitude=47.6,longitude=19.0)
        self.assertEqual(trip.recipient_position(self.hass,"person.test"),"47.6,19.0")
        state.state="not_home"
        with self.assertRaises(trip.RecipientLocationError):
            trip.recipient_position(self.hass,"person.test")

    async def test_travel_preview_compact_deduplication_preserves_actual_candidate(self):
        trigger=await trip.build_travel_trigger(self.hass,self.entry,dict(self.values,
            destination="Nyugati pályaudvar",destination_resolved="Budapest-Nyugati pályaudvar, Budapest",
            destination_coordinates="47.51,19.05",destination_source="https://example.org/station"))
        proposal=confirmation.prepare(self.hass,self.entry,"person.test","Indulási emlékeztető.",trigger)
        proposal["travel_preview"]={"travel_minutes":157,"arrival_unreachable":True,
                                    "earliest_arrival_at":"2099-01-02T13:23:00+01:00"}
        spoken=confirmation.describe(self.hass,proposal,self.entry.options)
        self.assertEqual(spoken.count("Budapest"),1)
        self.assertIn("157 perc",spoken)
        self.assertIn("nem tartható",spoken)
        self.assertIn("2099.01.02., 13 óra 23 perc",spoken)
        self.assertIn("Ennek ellenére mentsem?",spoken)
        self.assertNotIn("20 perc",spoken)
        self.assertNotIn("25 perc",spoken)
        self.assertTrue(spoken.startswith("Test kért érkezése a Waze szerint nem tartható."))
        self.assertEqual(trigger["destination_resolved"],"Budapest-Nyugati pályaudvar, Budapest")
        self.registry.create.assert_not_awaited()

    async def test_unreachable_warning_leads_and_overrides_are_retained(self):
        trigger = await trip.build_travel_trigger(self.hass, self.entry, dict(self.values,
            origin="Győr", origin_coordinates="47.68,17.63", origin_resolved="Győr",
            origin_source="https://example.org/city", destination="Nyugati pályaudvar",
            destination_resolved="Budapest-Nyugati pályaudvar, Budapest",
            destination_coordinates="47.51,19.05", destination_source="https://example.org/station",
            preparation=0, arrival_buffer=7))
        proposal = confirmation.prepare(self.hass, self.entry, "person.test", "Vidd a jegyed!", trigger, "phone")
        proposal["travel_preview"] = {"travel_minutes":115,"arrival_unreachable":True,
                                      "earliest_arrival_at":"2099-01-02T14:00:00+01:00"}
        spoken=confirmation.describe(self.hass,proposal,self.entry.options)
        self.assertTrue(spoken.startswith("Test kért érkezése a Waze szerint nem tartható."))
        for part in ("Győr","115 perc","18 óra","2099.01.02., 14 óra","0 perc készülődés",
                     "7 perc érkezési tartalék","Csak telefonon","Vidd a jegyed!","Ennek ellenére mentsem?"):
            self.assertIn(part,spoken)
        self.assertEqual(proposal["trigger"],trigger)
        self.registry.create.assert_not_awaited()

    async def test_reachable_and_deferred_proposals_are_short_without_promises(self):
        trigger=await trip.build_travel_trigger(self.hass,self.entry,self.values)
        proposal=confirmation.prepare(self.hass,self.entry,"person.test","Indulási emlékeztető.",trigger)
        deferred=confirmation.describe(self.hass,proposal,self.entry.options)
        self.assertIn("A Waze alapján számolom ki az indulást",deferred)
        self.assertNotIn("perc az út",deferred)
        self.assertNotIn("nem tartható",deferred)
        proposal["travel_preview"]={"travel_minutes":34}
        spoken=confirmation.describe(self.hass,proposal,self.entry.options)
        self.assertIn("34 perc",spoken)
        self.assertIn("18 óra",spoken)
        self.assertNotIn("tartalék",spoken)
        self.assertNotIn("telefon",spoken.casefold())
        self.assertNotIn("jelenlegi helyzet",spoken)
        self.assertLess(len(spoken.split()),30)
        self.assertTrue(spoken.endswith("Mentsem az emlékeztetőt?"))

    async def test_overdue_warning_precedes_destination(self):
        trigger=await trip.build_travel_trigger(self.hass,self.entry,self.values)
        proposal=confirmation.prepare(self.hass,self.entry,"person.test","Indulási emlékeztető.",trigger)
        proposal["travel_preview"]={"travel_minutes":34,"departure_overdue":True}
        spoken=confirmation.describe(self.hass,proposal,self.entry.options)
        self.assertTrue(spoken.startswith("Test tervezett indulási ideje már elmúlt."))
        self.assertTrue(spoken.endswith("Ennek ellenére mentsem?"))
