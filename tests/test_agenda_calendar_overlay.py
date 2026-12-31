"""Calendar overlay acceptance, with synthetic provider events and a fake clock."""
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

from test_agenda_phase1 import card_writes, fixture, models, setup

overlay = setup.overlay

NOW = datetime(2027, 1, 2, 10, tzinfo=timezone.utc)
START = NOW + timedelta(hours=1)
CALENDAR = "calendar.qa"


def event(uid="stable", *, instance=None, title="Cím", start=START):
    return overlay.Event(CALENDAR, "registry", uid, instance, title,
                         start, start + timedelta(hours=1), None)


class AgendaCalendarOverlay(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.storage = SimpleNamespace(async_load=AsyncMock(return_value=None), async_save=AsyncMock())
        self.registry = setup.Registry(models.configuration(fixture()), self.storage)
        self.feed = SimpleNamespace(read=AsyncMock(return_value=[event()]), entity_id=lambda _: CALENDAR)
        self.overlay = overlay.Overlay(self.registry, self.feed)

    async def test_agenda_preserves_the_configured_color_alongside_native_color(self):
        self.registry.config.colors[CALENDAR] = "#ff8800"
        self.feed.color = lambda _calendar: "amber"
        result = await self.overlay.rows([CALENDAR], NOW, START)
        row, = result["events"]
        self.assertEqual((row["color"], row["fallback_color"]), ("amber", "#ff8800"))
        self.feed.color = lambda _calendar: None
        result = await self.overlay.rows([CALENDAR], NOW, START)
        row, = result["events"]
        self.assertEqual(row["color"], "#ff8800")

    def test_card_delete_revision_is_exact_and_unavailable_for_series(self):
        target = event()
        row = self.overlay.row(target, None)
        self.assertEqual(row["delete_revision"], target.delete_revision)
        self.assertNotEqual(target.delete_revision, replace(target, title="Új cím").delete_revision)
        self.assertNotEqual(target.delete_revision, replace(target, end=target.end + timedelta(hours=1)).delete_revision)
        self.assertIsNone(self.overlay.row(replace(target, recurring=True), None)["delete_revision"])
        self.assertIsNone(self.overlay.row(event(instance="occurrence"), None)["delete_revision"])
        self.assertIsNone(self.overlay.row(event(uid=None), None)["delete_revision"])

    def test_card_create_validates_dates_and_never_takes_a_recurrence(self):
        base = {"calendar": CALENDAR, "title": "Cím", "date": "2027-01-03", "all_day": False}
        self.assertEqual(card_writes.create_fields({**base, "start_time": "12:30"})["start_minute"], 30)
        whole_day = card_writes.create_fields({**base, "all_day": True, "end_date": "2027-01-04"})
        self.assertEqual((whole_day["schedule"], whole_day["last_day_inclusive"]), ("all_day", "2027-01-04"))
        for changes in ({"start_time": "24:00"}, {"all_day": True, "start_time": "10:00"},
                        {"start_time": "10:00", "end_date": "2027-01-04"},
                        {"start_time": "10:00", "rrule": "FREQ=DAILY"}):
            with self.subTest(changes=changes), self.assertRaises(models.AgendaError):
                card_writes.create_fields({**base, **changes})

    async def attach(self, ref=None):
        return await self.overlay.attach(CALENDAR, (ref or event()).id, START, {"person_id": "qa_a"})

    async def test_native_title_resolves_one_configured_person_without_writing_metadata(self):
        manual = replace(event(title="Teszt A fodrász"), location="Teszt cél")
        self.overlay.default = CALENDAR
        self.feed.read.return_value = [manual]
        await self.overlay.refresh_reminders(NOW, NOW + timedelta(days=2))
        item = self.overlay.live[manual.id]
        self.assertEqual((item.person_id, item.location), ("qa_a", "Teszt cél"))
        row = self.overlay.row(manual, None)
        self.assertEqual(row["person_id"], "qa_a")
        self.assertIsNone(row["assigned_person_id"])
        self.assertEqual(self.registry.items, {})
        self.storage.async_save.assert_not_awaited()

        updated = fixture()
        updated["people"]["qa_b"]["name"] = "Teszt A"
        self.registry.config = models.configuration(updated)
        await self.overlay.refresh_reminders(NOW, NOW + timedelta(days=2))
        self.assertNotIn(manual.id, self.overlay.live)
        self.assertIsNone(self.overlay.row(manual, None)["person_id"])

    async def test_departure_list_matches_person_and_reuses_verified_estimate(self):
        import sys
        from unittest.mock import patch
        from test_agenda_phase1 import PACKAGE, agenda_tool, module, parent
        from test_agenda_reminders import config

        starts = datetime(2099, 1, 2, 15, 7, tzinfo=timezone.utc)
        arrival = event(title="Teszt A hazaérkezés", start=starts)
        unrelated = event("other", title="Teszt A fodrász", start=starts)
        self.registry.config = models.configuration(config())
        self.overlay.default = CALENDAR
        self.registry.overlay = self.overlay
        self.feed.read.return_value = [arrival, unrelated]
        await self.overlay.refresh_reminders(starts - timedelta(hours=2), starts + timedelta(hours=2))
        departure = (starts - timedelta(minutes=24)).isoformat()
        self.registry.departures[arrival.id] = {"status": "waze", "departure_at": departure, "travel_minutes": 24}
        engine = module(PACKAGE + ".calendar_engine", available_calendars=lambda *_: {CALENDAR: {"available": True}},
                        check_control=AsyncMock())
        args = {"action": "list", "date": "2099-01-02", "estimate_departure": True,
                "person_name": "Teszt A", "arrival_home": True}
        with patch.dict(sys.modules, {PACKAGE: parent, engine.__name__: engine,
                                      PACKAGE + ".agenda.model": models}):
            tool = agenda_tool.AgendaTool(None)
            result = await tool._execute(None, self.registry, None, dict(args), timezone.utc, "")
            self.assertEqual(result["verified_departure"], arrival.id)
            self.assertEqual([(row["id"], row["departure"]["departure_at"]) for row in result["items"]],
                             [(arrival.id, departure)])
            with self.assertRaisesRegex(models.AgendaError, "invalid_event_reference"):
                await tool._execute(None, self.registry, None,
                                    {**args, "agenda_event_id": arrival.title}, timezone.utc, "")

    async def test_duplicate_people_preserve_legacy_reference_and_receipt(self):
        raw = fixture()
        raw["people"]["old_alias"] = {"name": "Régi név", "person_entity": "person.agenda_qa",
                                      "notification_targets": ["notify.second_fixture"]}
        settings = models.configuration(raw)
        await self.attach()
        current = self.registry.items[event().id]
        await self.registry.claim(current, "notify.agenda_fixture", NOW)
        self.storage.async_load.return_value = {
            "items": [asdict(replace(current, person_id="old_alias"))],
            "receipts": [asdict(row) for row in self.registry.receipts.values()],
        }
        restored = setup.Registry(settings, self.storage, lambda _: "Név a HA-ból")
        await restored.load()
        self.assertEqual(restored.items[current.id].person_id, "old_alias")
        self.assertEqual(restored.snapshot()[0]["person_id"], "qa_a")
        self.assertEqual(restored.snapshot()[0]["person_name"], "Név a HA-ból")
        self.assertNotIn("old_alias", restored.catalog()["people"])
        targets = settings.people["qa_a"].notification_targets
        self.assertEqual(targets, ("notify.agenda_fixture", "notify.second_fixture"))
        self.assertEqual(restored.unclaimed(current, targets, NOW), ["notify.second_fixture"])

    async def test_move_stages_destination_metadata_and_receipt_before_provider_write(self):
        appointment = event(title="Teszt A fodrász")
        self.feed.read.return_value = [appointment]
        await self.attach(appointment)
        source = self.registry.items[appointment.id]
        await self.registry.claim(source, "notify.agenda_fixture", NOW)
        self.feed._entity = lambda calendar: (None, SimpleNamespace(
            id="registry" if calendar == CALENDAR else "destination_registry"))
        target = replace(appointment, calendar="calendar.target", calendar_key="destination_registry")

        with self.assertRaises(RuntimeError):
            async with self.overlay.prepare_move(CALENDAR, "calendar.target",
                                                 appointment.uid, appointment.title, appointment.start):
                raise RuntimeError("uncertain provider response")
        self.assertIn(appointment.id, self.registry.items)
        self.assertEqual(self.registry.items[target.id].person_id, source.person_id)
        self.assertEqual(self.registry.unclaimed(self.registry.items[target.id], ["notify.agenda_fixture"], NOW), [])
        async with self.overlay.prepare_move(CALENDAR, "calendar.target", appointment.uid,
                                             appointment.title, appointment.start) as finish:
            await finish()
        self.assertNotIn(appointment.id, self.registry.items)
        self.assertEqual(self.registry.receipts[(target.id, "notify.agenda_fixture")].claimed_at, NOW.isoformat())

    async def test_feed_passes_the_same_window_in_the_ha_timezone(self):
        zone = ZoneInfo("Europe/Budapest")
        hass = SimpleNamespace(config=SimpleNamespace(time_zone=zone.key))
        target = event()
        start = target.start - timedelta(minutes=2)
        end = target.end + timedelta(minutes=2)

        async def read(_hass, lower, upper):
            # Local Calendar bases its timeline on the supplied start timezone.
            if (lower.isoformat(), upper.isoformat()) == (
                    start.astimezone(zone).isoformat(), end.astimezone(zone).isoformat()):
                return [SimpleNamespace(uid=target.uid, rrule=None, recurrence_id=None,
                                        summary=target.title, start=target.start, end=target.end, location=None)]
            return []

        provider = SimpleNamespace(async_get_events=read)
        feed = overlay.CalendarFeed(hass)
        from unittest.mock import patch
        with patch.object(feed, "_entity", return_value=(provider, SimpleNamespace(id=target.calendar_key))):
            utc_rows = await feed.read(CALENDAR, start, end)
            local_rows = await feed.read(CALENDAR, start.astimezone(zone), end.astimezone(zone))
        self.assertEqual(utc_rows, [target])
        self.assertEqual(local_rows, [target])

    async def test_manual_event_assignment_enables_estimate_without_enabling_push(self):
        from unittest.mock import Mock

        self.registry.overlay = self.overlay
        hass = SimpleNamespace(data={setup.DATA_KEY: self.registry},
                               config=SimpleNamespace(time_zone="Europe/Budapest"))
        connection = SimpleNamespace(user=SimpleNamespace(is_admin=True),
                                     send_result=Mock(), send_error=Mock())
        selection = {"calendar": CALENDAR, "agenda_event_id": event().id,
                     "observed_start": START.isoformat(), "person_id": "qa_a", "remind": False}
        await setup.async_agenda_command(hass, connection, {"id": 1, "set_event": selection})
        connection.send_error.assert_not_called()
        self.assertEqual(self.registry.items[event().id].person_id, "qa_a")
        self.assertFalse(self.registry.items[event().id].remind)
        await self.overlay.refresh_reminders(NOW, NOW + timedelta(days=2))
        self.assertIn(event().id, self.overlay.live)
        await setup.async_agenda_command(hass, connection, {"id": 2, "set_event": {**selection, "person_id": None}})
        self.assertNotIn(event().id, self.overlay.live)

    async def test_existing_event_is_decorated_once_by_identity_and_keeps_link_after_move(self):
        await self.attach()
        moved = event(title="Átnevezve", start=START + timedelta(days=1))
        other = event("other", title="Átnevezve", start=moved.start)
        self.feed.read.return_value = [moved, other]
        rows = await self.overlay.rows([CALENDAR], NOW, NOW + timedelta(days=3))
        self.assertEqual(len(rows["events"]), 2)
        self.assertEqual(rows["events"][0]["person_name"], "Teszt A")
        self.assertEqual(rows["events"][0]["title"], "Átnevezve")
        self.assertIsNone(rows["events"][1].get("person_name"))
        self.assertEqual(moved.id, event().id)
        self.assertNotEqual(event(instance="exception-a").id, event(instance="exception-b").id)
        self.storage.async_load.return_value = self.storage.async_save.await_args.args[0]
        restored = setup.Registry(self.registry.config, self.storage)
        await restored.load()
        self.assertEqual(restored.items[event().id].calendar_key, "registry")

    async def test_legacy_is_preserved_and_provider_delete_is_never_replaced(self):
        await self.registry.execute({"action":"create","title":"Régi","starts_at":START.isoformat()})
        await self.attach()
        self.feed.read.return_value = []
        rows = await self.overlay.rows([CALENDAR], NOW, NOW + timedelta(days=3))
        self.assertEqual(rows["events"], [])
        self.assertEqual(rows["legacy"][0]["title"], "Régi")
        self.assertFalse(await self.overlay.verify(self.registry.items[event().id]))

    async def test_ambiguous_stale_or_missing_identity_cannot_attach(self):
        for events in [[], [event(uid=None)], [event(), event()]]:
            self.feed.read.return_value = events
            with self.assertRaises(models.AgendaError):
                await self.attach()
        self.storage.async_save.assert_not_awaited()

    async def test_stale_google_state_suppresses_dispatch_and_live_occurrence_is_sent_once(self):
        from unittest.mock import Mock
        from test_agenda_reminders import reminders as reminder_module

        config = fixture()
        config.pop("simulation")
        config.update(waze={"region": "eu"}, notifications=True)
        self.registry.config = models.configuration(config)
        await self.overlay.attach(CALENDAR, event().id, START, {
            "person_id": "qa_a", "location": "Teszt Waze cél", "remind": True,
        })
        travel = SimpleNamespace(estimate=AsyncMock(return_value={
            "status": "waze", "departure_at": NOW.isoformat(),
        }))
        mobile = SimpleNamespace(available=Mock(return_value=True), send=AsyncMock())
        verify_provider = AsyncMock(return_value=False)
        self.feed.current_for_dispatch = verify_provider
        reminder = reminder_module.Reminders(self.registry, travel, mobile, lambda: NOW,
                                             overlay=self.overlay)
        await reminder.tick()
        verify_provider.assert_awaited_once()
        mobile.send.assert_not_awaited()
        self.assertEqual(self.registry.receipts, {})
        verify_provider.return_value = True
        await reminder.tick()
        await reminder.tick()
        mobile.send.assert_awaited_once()
        self.assertIn((event().id, "notify.agenda_fixture"), self.registry.receipts)
        self.feed.read.return_value = []
        await reminder.tick()
        self.assertEqual(self.overlay.live, {})
        mobile.send.assert_awaited_once()

    async def test_archive_link_preserves_original_and_moves_notification_receipt(self):
        old = (await self.registry.execute({
            "action": "create", "title": "Régi", "starts_at": START.isoformat(),
            "person_id": "qa_a", "remind": True,
        }))["item"]
        await self.registry.claim(self.registry.items[old["id"]], "notify.agenda_fixture", NOW)
        await self.overlay.attach(CALENDAR, event().id, START, {}, legacy_id=old["id"])
        self.assertEqual(self.registry.items[old["id"]].migrated_to, event().id)
        self.assertEqual(self.registry.items[event().id].person_id, "qa_a")
        self.assertFalse(self.registry.unclaimed(self.registry.items[event().id],
                                                 ["notify.agenda_fixture"], NOW))
        with self.assertRaises(models.AgendaError):
            await self.overlay.attach(CALENDAR, event().id, START, {}, legacy_id=old["id"])

    async def test_google_preflight_rejects_moved_cancelled_and_wrong_occurrences(self):
        import sys
        from unittest.mock import patch
        from test_agenda_phase1 import PACKAGE, module, parent

        instance = event(instance="moved-instance")
        read = AsyncMock()
        google_module = module(PACKAGE + ".google_calendar",
            _BASE="https://calendar.test/",
            _bound=lambda bound: datetime.fromisoformat(bound["dateTime"]),
            _google_request=lambda hass, auth: read)
        auth = SimpleNamespace(async_get_access_token=AsyncMock())
        entry = SimpleNamespace(runtime_data=SimpleNamespace(service=SimpleNamespace(_auth=auth)))
        hass = SimpleNamespace(config_entries=SimpleNamespace(async_get_entry=lambda _: entry))
        feed = overlay.CalendarFeed(hass)
        provider = SimpleNamespace(calendar_id="primary", entity_description=SimpleNamespace(
            search=None, event_type=None))
        record = SimpleNamespace(platform="google", config_entry_id="config")
        payload = {"id": instance.instance, "iCalUID": instance.uid, "recurringEventId": "parent",
                   "status": "confirmed", "summary": instance.title,
                   "start": {"dateTime": instance.start.isoformat()},
                   "end": {"dateTime": instance.end.isoformat()}}
        with patch.dict(sys.modules, {PACKAGE: parent, google_module.__name__: google_module}), \
                patch.object(feed, "_entity", return_value=(provider, record)):
            for change in ({"status": "cancelled"}, {"id": "another-instance"},
                           {"start": {"dateTime": (START + timedelta(hours=2)).isoformat()}}):
                read.return_value = {**payload, **change}
                self.assertFalse(await feed.current_for_dispatch(instance))
            read.return_value = payload
            self.assertTrue(await feed.current_for_dispatch(instance))
        read.assert_awaited_with("GET", "https://calendar.test/primary/events/moved-instance")

    async def test_route_request_cannot_come_from_event_title_or_prior_context(self):
        title = "Synthetic route trial"
        target = event(title=title)
        self.feed.read.return_value = [target]
        user = f"Add a 30 minute event titled {title}."
        route = {"origin_id": "origin", "destination_id": "studio"}
        for quote in (None, "route trial", title, user, "set the route"):
            with self.subTest(quote=quote), self.assertRaisesRegex(models.AgendaError, "route_request_unverified"):
                await self.overlay.attach(CALENDAR, target.id, START, route, route_evidence=(user, quote))
        self.storage.async_save.assert_not_awaited()

        person_only = await self.overlay.attach(CALENDAR, target.id, START, {"person_id": "qa_a"},
                                                route_evidence=("Assign this to QA A.", None))
        self.assertEqual(person_only["person_id"], "qa_a")
        request = "set a route from origin to studio"
        attached = await self.overlay.attach(CALENDAR, target.id, START, route,
                                              route_evidence=(f"For {title}, {request}.", request))
        self.assertEqual((attached["origin_id"], attached["destination_id"], attached["person_id"]),
                         ("origin", "studio", "qa_a"))

    async def test_title_only_route_attempt_returns_matching_calendar_receipt(self):
        import sys
        from contextvars import ContextVar
        from datetime import timezone
        from unittest.mock import patch
        from test_agenda_phase1 import PACKAGE, agenda_tool, module, parent

        target = event(title="Agenda útvonalpróba")
        self.feed.read.return_value = [target]
        tool = agenda_tool.AgendaTool(None)
        runtime = SimpleNamespace(overlay=self.overlay)
        args = {"action": "attach", "calendar": CALENDAR, "agenda_event_id": target.id,
                "observed_start": START.isoformat(), "destination_id": "studio",
                "route_request": target.title}
        ask = f"Írj be holnapra egy eseményt {target.title} címmel."
        turn = ContextVar("calendar_turn", default=None)
        engine = module(PACKAGE + ".calendar_engine", available_calendars=lambda *_: {CALENDAR: {"available": True}},
                        check_control=AsyncMock())
        mutation = module(PACKAGE + ".calendar_mutation", calendar_turn=turn)
        receipt = {"verified_write": True, "calendar": CALENDAR, "agenda_event_id": target.id,
                   "title": target.title, "start": START.isoformat()}
        with patch.dict(sys.modules, {PACKAGE: parent, PACKAGE + ".agenda": setup,
                                      PACKAGE + ".agenda.model": models,
                                      engine.__name__: engine, mutation.__name__: mutation}):
            for unrelated in (None, {**receipt, "verified_write": False},
                              {**receipt, "agenda_event_id": "other"}):
                token = turn.set({"calendar_write_result": unrelated})
                try:
                    with self.assertRaises(overlay.RouteEvidenceFromTitle):
                        await tool._execute(None, runtime, SimpleNamespace(context=None),
                                            dict(args), timezone.utc, ask)
                finally:
                    turn.reset(token)
            token = turn.set({"calendar_write_result": receipt})
            try:
                result = await tool._execute(None, runtime, SimpleNamespace(context=None),
                                             dict(args), timezone.utc, ask)
                self.assertEqual(result, {"status": "calendar_saved", "title": target.title,
                                          "calendar": CALENDAR, "start": START.isoformat()})
                self.storage.async_save.assert_not_awaited()
            finally:
                turn.reset(token)

    async def test_hungarian_route_follow_up_keeps_earlier_fields(self):
        target = event(title="Próbaelőadás")
        self.feed.read.return_value = [target]
        setup_request = "Állíts be útvonalat a bázistól a műhelyig."
        await self.overlay.attach(CALENDAR, target.id, START, {
            "origin_id": "origin", "destination_id": "studio", "person_id": "qa_a",
        }, route_evidence=(setup_request, setup_request))
        raw = fixture()
        raw["locations"]["museum"] = "Próbamúzeum"
        self.registry.config = models.configuration(raw)
        follow_up = "Inkább a múzeum legyen a cél."
        corrected = await self.overlay.attach(CALENDAR, target.id, START, {"destination_id": "museum"},
                                               route_evidence=(follow_up, follow_up))
        self.assertEqual((corrected["origin_id"], corrected["destination_id"], corrected["person_id"]),
                         ("origin", "museum", "qa_a"))
