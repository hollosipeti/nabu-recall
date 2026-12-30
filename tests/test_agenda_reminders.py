"""Simulated current positions, Waze responses and mobile pushes through the Agenda."""
import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import importlib
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, call, patch
from zoneinfo import ZoneInfo

from test_agenda_phase1 import PACKAGE, fixture, models, module, parent, setup

with patch.dict(sys.modules, {
    PACKAGE: parent,
    PACKAGE + ".agenda": setup,
    PACKAGE + ".agenda.model": models,
    "homeassistant": module("homeassistant", exceptions=SimpleNamespace(HomeAssistantError=ValueError)),
    "homeassistant.helpers": module("homeassistant.helpers", entity_registry=SimpleNamespace(
        async_get=lambda hass: hass.registry)),
}):
    providers = importlib.import_module(PACKAGE + ".agenda.providers")
    reminders = importlib.import_module(PACKAGE + ".agenda.reminders")

TARGET = "notify.mobile_app_qa_phone"
SECOND = "notify.mobile_app_qa_tablet"
NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)


def config():
    result = fixture()
    del result["simulation"]
    result["waze"] = {"region": "eu"}
    result["locations"]["studio"] = {"name": "Teszt cél", "waze_destination": "48.5,19.5"}
    result["people"]["qa_a"]["notification_targets"] = [TARGET, TARGET]
    result["notifications"] = True
    result["notification_lead_minutes"] = 0
    return result


class FixedDepartureTests(unittest.IsolatedAsyncioTestCase):
    async def test_mobile_override_resolution_uses_the_active_trackers_exact_device(self):
        tracker = SimpleNamespace(platform="mobile_app", device_id="right_device")
        target = SimpleNamespace(entity_id=TARGET, domain="notify", platform="mobile_app",
                                 device_id="right_device", disabled=False)
        other = SimpleNamespace(entity_id=SECOND, domain="notify", platform="mobile_app",
                                device_id="other_device", disabled=False)
        registry = SimpleNamespace(entities={TARGET: target, SECOND: other})
        registry.async_get = {"device_tracker.qa_phone": tracker, TARGET: target, SECOND: other}.get
        hass = SimpleNamespace(
            states={"person.agenda_qa": SimpleNamespace(attributes={"source": "device_tracker.qa_phone"}),
                    TARGET: SimpleNamespace(state="unknown"), SECOND: SimpleNamespace(state="unknown")},
            registry=registry, services=SimpleNamespace(has_service=Mock(return_value=True)),
        )
        person = models.configuration(config()).people["qa_a"]
        mobile = providers.Mobile(hass)
        self.assertEqual(mobile.automatic_targets(person), (TARGET,))
        other.device_id = tracker.device_id
        self.assertEqual(mobile.automatic_targets(person), ())

    async def test_notification_calls_at_0809(self):
        zone = ZoneInfo("Europe/Budapest")
        departure = datetime(2026, 12, 30, 8, 9, tzinfo=zone)
        starts = departure + timedelta(minutes=6)
        calendar = "calendar.qa"
        satellite = "assist_satellite.qa"
        event = setup.overlay.Event(calendar, "qa_calendar", "qa_event", None, "Teszt indulás",
                                    starts, starts + timedelta(minutes=30), "48.5,19.5")


        async def service(domain, operation, _data, **_kwargs):
            if (domain, operation) == ("waze_travel_time", "get_travel_times"):
                return {"routes": [{"duration": 6}]}
            self.assertIn((domain, operation), {("notify", "send_message"), ("assist_satellite", "announce")})

        for lead in (0, 10):
            raw = {**config(), "voice_satellite": satellite, "notification_lead_minutes": lead}
            settings = models.configuration(raw)
            message = {"message": (f"Teszt A, {lead} perc múlva indulnod kell. Program: Teszt indulás" if lead
                                   else "Teszt A, ideje elindulnod. Program: Teszt indulás")}
            push = call("notify", "send_message", {**message, "title": "Nabu Recall Agenda"},
                        blocking=True, target={"entity_id": TARGET})
            voice = call("assist_satellite", "announce", message, blocking=True, target={"entity_id": satellite})
            for presence, expected in (("home", [push, voice]), ("not_home", [push])):
                with self.subTest(presence=presence, lead=lead):
                    clock = SimpleNamespace(now=departure - timedelta(minutes=lead, microseconds=1))
                    runtime = setup.Registry(settings, SimpleNamespace(async_save=AsyncMock()))
                    feed = SimpleNamespace(read=AsyncMock(return_value=[event]), entity_id=lambda _: calendar,
                                           current_for_dispatch=AsyncMock(return_value=True))
                    overlay = setup.overlay.Overlay(runtime, feed)
                    await overlay.attach(calendar, event.id, starts, {"person_id": "qa_a"})
                    action = AsyncMock(side_effect=service)
                    hass = SimpleNamespace(
                        states={
                            "person.agenda_qa": SimpleNamespace(
                                state=presence, last_reported=clock.now,
                                attributes={"latitude": 47.1, "longitude": 18.2}),
                            TARGET: SimpleNamespace(state="unknown"),
                            satellite: SimpleNamespace(state="idle"),
                        },
                        registry=SimpleNamespace(async_get=Mock(return_value=SimpleNamespace(platform="mobile_app"))),
                        services=SimpleNamespace(has_service=Mock(return_value=True), async_call=action),
                    )
                    runner = reminders.Reminders(runtime, providers.Waze(hass, settings), providers.Mobile(hass),
                                                  lambda: clock.now, overlay=overlay)

                    def notification_calls():
                        return [record for record in action.await_args_list
                                if record.args[0] in ("notify", "assist_satellite")]

                    await runner.tick()
                    self.assertEqual(notification_calls(), [])
                    self.assertEqual(runtime.departures[event.id]["departure_at"], departure.isoformat())
                    clock.now = departure - timedelta(minutes=lead)
                    await runner.tick()
                    self.assertEqual(notification_calls(), expected)
                    clock.now += timedelta(minutes=1)
                    await runner.tick()
                    self.assertEqual(notification_calls(), expected)


class ReminderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.now = NOW
        self.config = models.configuration(config())
        self.store = setup.AgendaStorage(Path(tmp.name) / "agenda", asyncio.to_thread)
        self.runtime = setup.Registry(self.config, self.store)
        self.states = {"person.agenda_qa": SimpleNamespace(
            state="not_home", last_updated=NOW, attributes={"latitude": 47.1, "longitude": 18.2})}
        self.hass = SimpleNamespace(states=self.states, registry=SimpleNamespace(async_get=Mock(return_value=None)),
                                    services=SimpleNamespace(has_service=Mock(return_value=True),
                                                              async_call=AsyncMock(side_effect=self.service)))
        self.notifier = providers.Mobile(self.hass)
        self.pushes = []
        self.runner = reminders.Reminders(self.runtime, providers.Waze(self.hass, self.config),
                                          self.notifier, lambda: self.now)

    async def service(self, domain, name, data, **kwargs):
        if domain == "waze_travel_time":
            self.assertEqual(name, "get_travel_times")
            self.assertEqual(data, {"origin": "47.1,18.2", "destination": "48.5,19.5",
                                    "region": "eu", "realtime": True})
            self.assertEqual(kwargs, {"blocking": True, "return_response": True})
            return {"routes": [{"duration": 48.0}, {"duration": 34.2}, {"duration": False}]}
        self.assertEqual(domain, "notify")
        self.pushes.append((name, data, kwargs))

    async def create(self, **overrides):
        args = {"action": "create", "title": "Teszt indulás", "person_id": "qa_a", "destination_id": "studio",
                "starts_at": (NOW + timedelta(minutes=45)).isoformat(), "buffer_minutes": 5, "remind": True}
        return (await self.runtime.execute({**args, **overrides}))["item"]

    async def test_default_notice_ten_minutes_before_departure_and_no_duplicate(self):
        raw = config()
        raw.pop("notification_lead_minutes")
        self.config = self.runtime.config = models.configuration(raw)
        self.assertEqual(self.config.notification_lead_minutes, 10)
        self.runner = reminders.Reminders(self.runtime, providers.Waze(self.hass, self.config),
                                          self.notifier, lambda: self.now)
        item = await self.create(starts_at=(NOW + timedelta(minutes=65)).isoformat())
        self.now = NOW + timedelta(minutes=14, seconds=59)
        await self.runner.tick()
        self.assertEqual(self.pushes, [])
        self.assertEqual(self.runtime.departures[item["id"]]["departure_at"],
                         (NOW + timedelta(minutes=25)).isoformat())
        self.now = NOW + timedelta(minutes=15)
        await self.runner.tick()
        self.assertEqual(self.pushes[0][1]["message"],
                         "Teszt A, 10 perc múlva indulnod kell. Program: Teszt indulás")
        original_service = self.hass.services.async_call

        async def changed_route(domain, name, data, **kwargs):
            if domain == "waze_travel_time":
                return {"routes": [{"duration": 41}]}
            return await original_service(domain, name, data, **kwargs)

        self.now = NOW + timedelta(minutes=25)
        with patch.object(self.hass.services, "async_call", side_effect=changed_route):
            await self.runner.tick()
        self.assertEqual(self.runtime.departures[item["id"]]["travel_minutes"], 41)
        self.assertEqual(self.runtime.departures[item["id"]]["departure_at"],
                         (NOW + timedelta(minutes=19)).isoformat())
        self.assertEqual(len(self.pushes), 1)

    async def test_real_adapters_with_simulated_position_and_waze_response(self):
        item = await self.create()
        await self.runner.tick()
        self.assertEqual(self.pushes, [])
        self.assertEqual(self.runtime.snapshot()[0]["departure"]["travel_minutes"], 35)
        self.now += timedelta(minutes=5, microseconds=438261)
        await asyncio.gather(self.runner.tick(), self.runner.tick())
        await self.runner.tick()
        self.assertEqual(self.pushes, [("mobile_app_qa_phone", {
            "message": "Teszt A, ideje elindulnod. Program: Teszt indulás", "title": "Nabu Recall Agenda"}, {"blocking": True})])
        self.assertEqual(len(self.runtime.receipts), 1)
        restarted = setup.Registry(self.config, self.store)
        await restarted.load()
        self.assertEqual(restarted.items[item["id"]].title, item["title"])
        self.assertEqual(len(restarted.receipts), 1)
        await reminders.Reminders(restarted, providers.Waze(self.hass, self.config),
                                  self.notifier, lambda: self.now).tick()
        self.assertEqual(len(self.pushes), 1)

    async def test_native_event_uses_memory_only_if_location_is_absent(self):
        from test_agenda_calendar_overlay import event

        manual = event(title="Teszt A Fogorvos", start=NOW + timedelta(hours=2))
        manual_explicit = replace(manual, uid="explicit", location="48.5,19.5")
        feed = SimpleNamespace(read=AsyncMock(return_value=[manual, manual_explicit]))
        overlay = setup.overlay.Overlay(self.runtime, feed)
        overlay.default = manual.calendar
        memory = AsyncMock(return_value={"status": "ok", "address": "1000 Mintaváros, Fő utca 1"})
        geocoder = SimpleNamespace(resolve=AsyncMock(return_value=("ok", "48.5,19.5")))
        self.hass.config = SimpleNamespace(country="HU")
        self.hass.data = {"nabu_recall_agenda_geocoder": geocoder}
        runner = reminders.Reminders(self.runtime, providers.Waze(self.hass, self.config),
                                      clock=lambda: self.now, overlay=overlay, memory=memory)
        await runner.tick()
        memory.assert_awaited_once_with("Fogorvos", ["Teszt A"])
        geocoder.resolve.assert_awaited_once()
        self.assertEqual(overlay.row(manual, None)["location"], "Fogorvos")
        self.assertEqual(overlay.row(manual_explicit, None)["location"], "48.5,19.5")
        self.assertEqual(self.runtime.departures[manual.id]["status"], "waze")
        self.assertEqual(self.runtime.departures[manual_explicit.id]["status"], "waze")

    async def test_fresh_tracker_used_even_when_person_state_is_old(self):
        person = self.states["person.agenda_qa"]
        self.states["device_tracker.qa_phone"] = SimpleNamespace(
            state="not_home", last_updated=NOW, attributes=dict(person.attributes))
        person.last_updated = NOW - timedelta(hours=2)
        person.attributes = {"source": "device_tracker.qa_phone"}
        item = await self.create()
        await self.runner.tick()
        self.assertEqual(self.runtime.departures[item["id"]]["status"], "waze")

    async def test_due_reminder_pushes_and_announces_once_at_home(self):
        raw = config()
        raw["voice_satellite"] = "assist_satellite.qa"
        self.runtime.config = models.configuration(raw)
        self.states["person.agenda_qa"].state = "home"
        self.states["assist_satellite.qa"] = SimpleNamespace(state="idle")
        self.now += timedelta(minutes=5)
        await self.create()
        push_or_waze = self.service

        async def service(domain, name, data, **kwargs):
            if domain != "assist_satellite":
                return await push_or_waze(domain, name, data, **kwargs)
            self.assertEqual(name, "announce")
            self.assertEqual(data, {"message": "Teszt A, ideje elindulnod. Program: Teszt indulás"})
            self.assertEqual(kwargs["target"], {"entity_id": "assist_satellite.qa"})

        self.hass.services.async_call.side_effect = service
        runner = reminders.Reminders(self.runtime, providers.Waze(self.hass, self.runtime.config),
                                      self.notifier, lambda: self.now)
        await runner.tick()
        await runner.tick()
        self.assertEqual(len(self.pushes), 1)
        self.assertEqual(sum(call.args[0] == "assist_satellite"
                             for call in self.hass.services.async_call.await_args_list), 1)
        reloaded = setup.Registry(self.runtime.config, self.store)
        await reloaded.load()
        self.assertEqual(len(reloaded.receipts), 2)

        self.states["person.agenda_qa"].state = "not_home"
        await self.create(title="Teszt indulás távolról", starts_at=(NOW + timedelta(minutes=44)).isoformat())
        await runner.tick()
        self.assertEqual(len(self.pushes), 2)
        self.assertEqual(sum(call.args[0] == "assist_satellite"
                             for call in self.hass.services.async_call.await_args_list), 1)

    async def test_missing_person_location_untimed_and_disabled_reminders(self):
        no_person = await self.create(title="Nincs személy", person_id=None)
        no_destination = await self.create(title="Nincs cél", destination_id=None)
        await self.create(title="Egész nap", starts_at="2026-12-31")
        await self.create(title="Sima bejegyzés", remind=False)
        await self.runner.tick()
        view = {item["id"]: item["departure"]["status"] for item in self.runtime.snapshot()}
        self.assertEqual(view[no_person["id"]], "needs_origin")
        self.assertEqual(view[no_destination["id"]], "needs_destination")
        self.hass.services.async_call.assert_not_called()

    async def test_waze_accepts_old_valid_position_and_rejects_invalid_coordinates(self):
        item = await self.create(starts_at=(NOW + timedelta(hours=1)).isoformat())
        self.hass.services.has_service.return_value = False
        await self.runner.tick()
        self.assertEqual(self.runtime.departures[item["id"]], {"status": "waze_unavailable"})
        self.hass.services.has_service.return_value = True
        self.states["person.agenda_qa"].last_updated = NOW - timedelta(hours=2)
        self.now += timedelta(minutes=6)
        await self.runner.tick()
        self.assertEqual(self.runtime.departures[item["id"]]["status"], "waze")
        self.hass.services.async_call.assert_awaited_once()
        self.hass.services.async_call.reset_mock()
        self.states["person.agenda_qa"].last_updated = self.now
        self.states["person.agenda_qa"].attributes["latitude"] = float("nan")
        self.now += timedelta(minutes=6)
        await self.runner.tick()
        self.assertEqual(self.runtime.departures[item["id"]], {"status": "needs_origin"})
        self.hass.services.async_call.assert_not_called()

    async def test_reschedule_and_delete_while_route_is_in_flight(self):
        for action in ("update", "delete"):
            item = await self.create(title=action, starts_at=(NOW + timedelta(minutes=20)).isoformat())
            started, release = asyncio.Event(), asyncio.Event()

            async def delay(*args, **kwargs):
                started.set()
                await release.wait()
                return await self.service(*args, **kwargs)

            with patch.object(self.hass.services, "async_call", side_effect=delay):
                task = asyncio.create_task(self.runner.tick())
                await started.wait()
                change = {"starts_at": (NOW + timedelta(hours=6)).isoformat()} if action == "update" else {}
                await self.runtime.execute({"action": action, "item_id": item["id"], **change})
                release.set()
                await task
            self.assertEqual(self.pushes, [])
            self.assertNotIn(item["id"], self.runtime.departures)

    async def test_unknown_push_outcome_and_delete_recreate_do_not_repeat(self):
        start = (NOW + timedelta(minutes=20)).isoformat()
        item = await self.create(starts_at=start)
        normal = self.runner.notify.send

        async def unknown(*args):
            await normal(*args)
            raise TimeoutError

        with patch.object(self.runner.notify, "send", side_effect=unknown):
            await self.runner.tick()
        await self.runtime.execute({"action": "delete", "item_id": item["id"]})
        replacement = await self.create(starts_at=start)
        self.assertNotEqual(item["id"], replacement["id"])
        await self.runner.tick()
        self.assertEqual(len(self.pushes), 1)

    async def test_claim_persistence_failure_prevents_notification(self):
        await self.create(starts_at=(NOW + timedelta(minutes=20)).isoformat())
        with patch.object(self.store, "async_save", side_effect=OSError):
            await self.runner.tick()
        self.assertEqual(self.pushes, [])
        self.assertEqual(self.runtime.receipts, {})
        await self.runner.tick()
        self.assertEqual(len(self.pushes), 1)

    async def test_modern_mobile_entity_targets_only_its_phone(self):
        self.hass.registry.async_get.return_value = SimpleNamespace(platform="mobile_app")
        self.states[TARGET] = SimpleNamespace(state="unknown")
        await self.create(starts_at=(NOW + timedelta(minutes=20)).isoformat())
        await self.runner.tick()
        self.assertEqual(self.pushes[0][0], "send_message")
        self.assertEqual(self.pushes[0][2], {"blocking": True, "target": {"entity_id": TARGET}})
        self.assertEqual(len(self.pushes), 1)

    async def test_unavailable_target_never_falls_back_to_other_services(self):
        self.hass.registry.async_get.return_value = SimpleNamespace(platform="group")
        await self.create(starts_at=(NOW + timedelta(minutes=20)).isoformat())
        await self.runner.tick()
        self.assertEqual(self.pushes, [])
        self.assertEqual(self.runtime.receipts, {})

    async def test_position_change_during_waze_request_rejects_the_stale_estimate(self):
        item = await self.create(starts_at=(NOW + timedelta(minutes=20)).isoformat())

        async def changed(*args, **kwargs):
            result = await self.service(*args, **kwargs)
            self.states["person.agenda_qa"].attributes["latitude"] = 48.6
            return result

        with patch.object(self.hass.services, "async_call", side_effect=changed):
            await self.runner.tick()
        self.assertEqual(self.runtime.departures[item["id"]], {"status": "needs_origin"})
        self.assertEqual(self.pushes, [])

    async def test_storage_and_notification_opt_in_are_independent(self):
        await self.create(starts_at=(NOW + timedelta(minutes=20)).isoformat())
        await reminders.Reminders(self.runtime, providers.Waze(self.hass, self.config),
                                  clock=lambda: self.now).tick()
        self.assertEqual(self.runtime.snapshot()[0]["departure"]["status"], "waze")
        self.assertEqual(self.runtime.receipts, {})
        self.assertEqual(self.pushes, [])

    async def test_waze_setup_registers_one_timer_and_stops_it_at_shutdown(self):
        unsubscribe = Mock()
        track = Mock(return_value=unsubscribe)
        bus = SimpleNamespace(async_listen_once=Mock())
        self.hass.config = SimpleNamespace(path=lambda *_args: str(self.store.path))
        self.hass.http = SimpleNamespace(async_register_static_paths=AsyncMock())
        self.hass.data, self.hass.commands, self.hass.bus = {}, [], bus
        self.hass.async_add_executor_job = asyncio.to_thread
        with patch.dict(sys.modules, {
            "homeassistant.const": module("homeassistant.const", EVENT_HOMEASSISTANT_STOP="stop"),
            "homeassistant.exceptions": module("homeassistant.exceptions", HomeAssistantError=RuntimeError),
            "homeassistant.helpers.service": module("homeassistant.helpers.service", async_register_admin_service=Mock()),
            "homeassistant.helpers.event": module("homeassistant.helpers.event", async_track_time_interval=track),
            PACKAGE + ".agenda.providers": providers,
            PACKAGE + ".agenda.reminders": reminders,
        }):
            await setup.async_enable(self.hass, config())
        track.assert_called_once()
        self.assertEqual(track.call_args.args[2], timedelta(minutes=1))
        self.assertIn(setup.DATA_KEY, self.hass.data)
        await bus.async_listen_once.call_args.args[1](None)
        unsubscribe.assert_called_once()

    async def test_two_people_get_only_their_own_items(self):
        raw = config()
        raw["people"]["qa_b"].update(person_entity="person.agenda_qa2", notification_targets=[SECOND])
        self.states["person.agenda_qa2"] = self.states["person.agenda_qa"]
        self.runtime.config = models.configuration(raw)
        self.runner = reminders.Reminders(self.runtime, providers.Waze(self.hass, self.runtime.config),
                                          self.notifier, lambda: self.now)
        start = (NOW + timedelta(minutes=20)).isoformat()
        await self.create(starts_at=start)
        await self.create(title="Másik ember indulása", person_id="qa_b", starts_at=start)
        await self.runner.tick()
        actual = {(service, data["message"]) for service, data, _kwargs in self.pushes}
        self.assertEqual(actual, {("mobile_app_qa_phone", "Teszt A, ideje elindulnod. Program: Teszt indulás"),
                                  ("mobile_app_qa_tablet", "Teszt B, ideje elindulnod. Program: Másik ember indulása")})
        self.assertEqual(len(self.pushes), 2)
