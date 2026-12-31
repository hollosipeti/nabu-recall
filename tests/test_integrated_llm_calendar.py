"""Exercise actual integrated LLM tool path without a running Home Assistant.

All calendar events and identities are fictional.
"""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import importlib.util
import sys
import unittest
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
TZ = ZoneInfo("Europe/Budapest")


class Schema:
    def __init__(self, fields):
        self.fields = fields
    def __call__(self, values):
        return values


class ToolAnnotations:
    def __init__(self, **kwargs):
        self.values = kwargs


class ToolResult:
    def __init__(self, data, error=False):
        self.data, self.error = data, error


class LLMTools:
    def __init__(self, tools, prompt=None):
        self.tools, self.prompt = tools, prompt


@dataclass
class TestEntry:
    data: dict
    options: dict


class TestServices:
    def __init__(self):
        self.calls = []
        self.fail = False

    async def async_call(self, domain, service, data, **kwargs):
        self.calls.append((domain, service, data, kwargs))
        if self.fail:
            raise RuntimeError("Service unavailable")
        if service == "get_events":
            return {"calendar.test": {"events": [
                {"start": "2026-11-27", "end": "2026-11-28",
                 "summary": "Friday only"},
                {"start": "2026-11-28", "end": "2026-11-29",
                 "summary": "Saturday event"},
            ]}}
        return None


class CalendarPlatformTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.stub = {}
        def module(name, **attributes):
            value = ModuleType(name)
            value.__dict__.update(attributes)
            self.stub[name] = value
            return value
        probatio = module("probatio", Schema=Schema, Required=lambda s: s,
                         Optional=lambda s, default=None: s,
                         In=lambda values: values)
        module("homeassistant")
        module("homeassistant.components")
        module("homeassistant.components.llm", LLMTools=LLMTools)
        module("homeassistant.components.homeassistant", async_should_expose=lambda hass, assistant, eid: eid in hass.exposed)
        module("homeassistant.components.calendar", WEBSOCKET_EVENT_SCHEMA=lambda x:x)
        module("homeassistant.components.calendar.const", DATA_COMPONENT="calendar", CalendarEntityFeature=SimpleNamespace(CREATE_EVENT=1, DELETE_EVENT=2, UPDATE_EVENT=4))
        module("homeassistant.helpers.entity_registry", async_get=lambda hass: SimpleNamespace(async_get=lambda eid: None))
        module("homeassistant.helpers.intent", async_get_entity_aliases=lambda hass, entry, state: [state.name])
        module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn)
        module("homeassistant.helpers")
        module("homeassistant.helpers.llm", LLM_API_ASSIST="assist",
               LLMContext=object, Tool=object, ToolAnnotations=ToolAnnotations,
               ToolInput=object, ToolResult=ToolResult)
        module("homeassistant.util")
        module("homeassistant.util.dt",
               now=lambda: datetime(2026, 11, 23, 14, tzinfo=TZ))
        package = module("_nabu_test_package")
        package.__path__ = [str(ROOT)]
        self.patcher = patch.dict(sys.modules, self.stub)
        self.patcher.start()
        name = "_nabu_test_package.llm"
        spec = importlib.util.spec_from_file_location(name, ROOT / "llm.py")
        self.library = importlib.util.module_from_spec(spec)
        sys.modules[name] = self.library
        spec.loader.exec_module(self.library)

        self.services = TestServices()
        self.entry = TestEntry(
            data={"upstream": "conversation.original",
                  "calendar_entity": "calendar.test"}, options={})
        self.states = [SimpleNamespace(entity_id="calendar.test", name="Default", state="off", attributes={"supported_features": 1})]
        self.hass = SimpleNamespace(
            data={}, exposed=set(),
            config_entries=SimpleNamespace(async_entries=lambda domain: [self.entry]),
            states=SimpleNamespace(get=lambda eid: next((s for s in self.states if s.entity_id == eid), None), async_all=lambda domain: self.states),
            services=self.services,
        )
        self.ctx = SimpleNamespace(agent_id="conversation.original",
                                   context=None, assistant="conversation")

    async def asyncTearDown(self):
        sys.modules.pop("_nabu_test_package.llm", None)
        sys.modules.pop("_nabu_test_package.calendar_logic", None)
        self.patcher.stop()

    def get_tools(self):
        return self.library.async_get_tools(self.hass, self.ctx, "assist")

    async def test_unrequested_calendar_does_not_override_default(self):
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        self.states.append(SimpleNamespace(entity_id="calendar.other", name="Másik",
                                          state="off", attributes={"supported_features": 1}))
        self.hass.exposed.add("calendar.other")
        tool = self.library.CreateCalendarTool("calendar.test")
        for request, extra, target in (
                ("Írd be a naptárba a Holnapi próbát 15 órára!", {"calendar": "calendar.other"}, "calendar.test"),
                ("Írd be a Másik naptárba a Holnapi próbát 15 órára!", {}, "calendar.other"),
                ("Írd be a „Másik” naptárba a Holnapi próbát 15 órára!", {}, "calendar.other")):
            turn = calendar_turn.set({})
            utterance = calendar_user_text.set(request)
            try:
                args = {"mode": "commit", "title": "Holnapi próba", "date": "2026-11-24",
                        "start_hour": 15, **extra}
                result = await tool.async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
                self.assertFalse(result.error, result.data)
                self.assertEqual(self.services.calls[-1][2]["entity_id"], target)
            finally:
                calendar_user_text.reset(utterance)
                calendar_turn.reset(turn)

    def test_calendar_prompt_separates_event_lookup_from_departure(self):
        from _nabu_test_package.repo_instructions import NABU_RULES
        tools = self.get_tools()
        self.assertIn("Configured default writing calendar: calendar.test", tools.prompt)
        self.assertIn("Use the Agenda tool directly for departure", tools.prompt)
        self.assertIn("Use Agenda directly for", NABU_RULES)
        self.assertNotIn("For every calendar read", tools.prompt)
        self.assertIn("move pending event_identity", tools.prompt)
        self.assertIn("Other pending or held drafts wait for the user.", tools.prompt)

    async def test_move_completes_verified_identity_and_only_spends_budget_on_provider_write(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package.calendar_draft import record_query_targets
        from _nabu_test_package.calendar_engine import CalendarEngine
        from _nabu_test_package.calendar_mutation import calendar_turn, reserve_calendar_write

        args = {"mode": "commit", "action": "move", "calendar": "calendar.test",
                "destination_calendar": "calendar.second", "title": "QA próba",
                "date": "2026-11-24", "observed_start": "2026-11-24T15:00:00+01:00"}
        evidence = {key: args[key] for key in ("calendar", "title", "date", "observed_start")}
        evidence["event_uid"] = "fixture@google"

        async def provider(*_):
            reserve_calendar_write()
            return {"status": "moved", "verified_write": True}

        for scenario in ("prior_query", "late_query", "no_identity", "failed_provider"):
            turn = calendar_turn.set({"conversation_id": scenario})
            engine = CalendarEngine(self.hass, self.ctx, "calendar.test", True, None)
            mover = AsyncMock(side_effect=provider)
            try:
                with patch.object(engine, "_move", mover):
                    if scenario in ("prior_query", "failed_provider"):
                        record_query_targets(self.hass, [evidence], complete=True)
                    if scenario == "failed_provider":
                        async def failed(*args):
                            await provider(*args)
                            raise ValueError("provider failed")
                        mover.side_effect = failed
                        with self.assertRaisesRegex(ValueError, "provider failed"):
                            await engine.edit(args)
                    else:
                        result = await engine.edit(args)
                        if scenario in ("late_query", "no_identity"):
                            self.assertEqual(result["missing"], ["event_identity"])
                            self.assertFalse(calendar_turn.get().get("write_attempted", False))
                            mover.assert_not_awaited()
                            if scenario == "late_query":
                                record_query_targets(self.hass, [evidence], complete=True)
                            result = await engine.edit({"mode": "commit", "draft_id": result["draft_id"]})
                        if scenario == "no_identity":
                            self.assertEqual(result["status"], "pending")
                            mover.assert_not_awaited()
                            continue
                        self.assertTrue(result["verified_write"])
                    self.assertEqual(mover.await_args.args[1]["event_uid"], evidence["event_uid"])
                    with self.assertRaisesRegex(ValueError, "további naptárírás"):
                        await engine.edit(args)
                    mover.assert_awaited_once()
            finally:
                calendar_turn.reset(turn)

    async def test_google_move_one_provider_write_and_both_readbacks(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package import google_calendar
        from _nabu_test_package.calendar_mutation import calendar_turn
        start = datetime(2026, 11, 24, 15, tzinfo=TZ)
        end = datetime(2026, 11, 24, 16, tzinfo=TZ)
        event = SimpleNamespace(uid="uid", summary="Próba", start=start, end=end, rrule=None, recurrence_id=None)
        item = {"id": "provider-id", "etag": "etag", "iCalUID": "uid", "summary": "Próba",
                "start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()},
                "description": "Szintetikus leírás", "location": "Teszt cím"}
        request = AsyncMock(side_effect=[{"items": [item]}, {"items": []}, item,
                                         {"items": []}, {"items": [item]}])
        token = calendar_turn.set({})
        try:
            with patch.object(google_calendar, "_google_request", return_value=request), \
                    patch.object(google_calendar, "refresh_result", AsyncMock(return_value=True)):
                outcome = await google_calendar.move_google_event(self.hass, (None, None, "A"), (None, None, "B"),
                                                                  "calendar.a", "calendar.b", event)
            writes = [call for call in request.await_args_list if call.args[0] != "GET"]
            self.assertEqual([call.args[0] for call in writes], ["POST"])
            self.assertEqual(writes[0].kwargs["params"]["destination"], "B")
            self.assertTrue(writes[0].args[1].endswith("/events/provider-id/move"))
            self.assertTrue(outcome["verified_write"])
            self.assertEqual(outcome["calendar"], "calendar.b")
        finally:
            calendar_turn.reset(token)

    async def test_move_resolves_uid_missing_from_calendar_service_and_checks_same_occurrence(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package import calendar_engine
        from _nabu_test_package.calendar_mutation import calendar_turn, reserve_calendar_write

        source, target = "calendar.test", "calendar.second"
        start = datetime(2026, 11, 24, 15, tzinfo=TZ)
        end = datetime(2026, 11, 24, 15, 30, tzinfo=TZ)
        item = {"start": start.isoformat(), "end": end.isoformat(), "summary": "QA próba"}
        calendars = {eid: {"name": name, "aliases": [], "available": True}
                     for eid, name in ((source, "Események"), (target, "Egyéb"))}
        data = {"action": "move", "calendar": source, "destination_calendar": target,
                "title": item["summary"], "date": "2026-11-24", "observed_start": item["start"]}
        auth = object()

        async def move(*_):
            reserve_calendar_write()
            return {"status": "moved", "verified_write": True}

        for scenario in ("valid", "late_query", "stale", "ambiguous", "invented_uid", "forged_retry"):
            turn = calendar_turn.set({"conversation_id": scenario})
            events = [SimpleNamespace(uid="real@google", summary=item["summary"], start=start,
                                      end=start if scenario == "stale" else end, rrule=None, recurrence_id=None)]
            if scenario == "ambiguous":
                events.append(SimpleNamespace(**{**vars(events[0]), "uid": "another@google"}))
            entity = SimpleNamespace(async_get_events=AsyncMock(return_value=events))
            engine = calendar_engine.CalendarEngine(self.hass, self.ctx, source, True,
                                                    lambda _, eid, __: (entity, auth, eid))
            service = AsyncMock(return_value={source: {"events": [item]}})
            mover = AsyncMock(side_effect=move)
            try:
                with patch.object(engine, "calendars", return_value=calendars), \
                        patch.object(calendar_engine, "read_calendars", service), \
                        patch.object(calendar_engine, "move_google_event", mover):
                    if scenario in ("late_query", "forged_retry"):
                        pending = await engine.edit(data)
                        self.assertEqual(pending["missing"], ["event_identity"])
                    result = await engine.query({"period": "day", "date": data["date"], "calendar": source})
                    self.assertNotIn("event_uid", result["events"][0])
                    if scenario in ("valid", "late_query"):
                        result = await engine.edit(data if scenario == "valid" else
                                                   {"mode": "commit", "draft_id": pending["draft_id"]})
                        self.assertTrue(result["verified_write"])
                        self.assertEqual(mover.await_args.args[5].uid, "real@google")
                        with self.assertRaisesRegex(ValueError, "további naptárírás"):
                            await engine.edit(data)
                        mover.assert_awaited_once()
                    else:
                        call = {**data, "event_uid": item["summary"]} if scenario == "invented_uid" else data
                        if scenario == "forged_retry":
                            call = {"mode": "commit", "draft_id": pending["draft_id"], "event_uid": item["summary"]}
                        with self.assertRaises(ValueError):
                            await engine.edit(call)
                        mover.assert_not_awaited()
            finally:
                calendar_turn.reset(turn)

    async def test_google_move_repairs_and_reads_back_provider_specific_fields(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package import google_calendar
        start = datetime(2026, 11, 24, 15, tzinfo=TZ)
        end = datetime(2026, 11, 24, 16, tzinfo=TZ)
        event = SimpleNamespace(uid="uid", summary="Próba", start=start, end=end, rrule=None, recurrence_id=None)
        base = {"id": "provider-id", "etag": "etag", "iCalUID": "uid", "summary": event.summary,
                "start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()}}
        original = {**base, "reminders": {"useDefault": False}, "extendedProperties": {"private": {"fixture": "1"}}}
        moved = {**base, "etag": "new-version", "reminders": {"useDefault": True}}
        request = AsyncMock(side_effect=[{"items": [original]}, {"items": []}, moved,
                                         {"items": []}, {"items": [moved]}, original, {"items": [original]}])
        backup = SimpleNamespace(async_remove=AsyncMock())
        save = AsyncMock(return_value=backup)
        with patch.object(google_calendar, "_google_request", return_value=request), \
                patch.object(google_calendar, "_save_move_metadata", save), \
                patch.object(google_calendar, "refresh_result", AsyncMock(return_value=True)):
            result = await google_calendar.move_google_event(self.hass, (None, None, "A"), (None, None, "B"),
                                                             "calendar.a", "calendar.b", event)
        writes = [call for call in request.await_args_list if call.args[0] != "GET"]
        self.assertEqual([call.args[0] for call in writes], ["POST", "PATCH"])
        self.assertEqual(writes[1].kwargs["headers"], {"If-Match": "new-version"})
        self.assertEqual(writes[1].kwargs["json"]["extendedProperties"], {"private": {"fixture": "1"}})
        save.assert_awaited_once()
        backup.async_remove.assert_awaited_once()
        self.assertTrue(result["verified_write"])

    def test_light_room_scope_distinguishes_single_multiple_and_verified_followup(self):
        from _nabu_test_package.assist_targets import _light_question
        room = {"light.counter": ("k", ("Pultvilágítás",)), "light.sink": ("k", ("Mosogató",)),
                "light.hall": ("h", ("Előszobai lámpa",)), "light.bath": ("b", ("Fürdő lámpa",))}
        self.assertIsNotNone(_light_question({"name": "Előszobai lámpa"}, "A konyhában.",
                                             ({"k"}, set(), room), ())[0])
        self.assertEqual(_light_question({"name": "Pultvilágítás"}, "A konyhában.",
                                        ({"k"}, set(), room), ())[0],
                         "Melyik lámpára gondolsz ebben a helyiségben?")
        self.assertEqual(_light_question({"name": "Pultvilágítás"}, "A pultvilágítás.",
                                        ({"k"}, set(), room), ()), (None, {"light.counter"}))
        self.assertEqual(_light_question({"area": "Fürdő"}, "A fürdőben.",
                                        ({"b"}, {"b"}, room), ()), (None, {"light.bath"}))
        self.assertEqual(_light_question({"area": ["Fürdő", "Konyha"]}, "Az összes lámpát.",
                                        ({"b", "k"}, {"b", "k"}, room), ()),
                         (None, {"light.bath", "light.counter", "light.sink"}))
        self.assertEqual(_light_question({"name": ["Pultvilágítás", "Mosogató"]},
                                        "Kapcsold fel a pultvilágítást és a mosogatót!",
                                        ({"k"}, set(), room), ()), (None, {"light.counter", "light.sink"}))
        self.assertEqual(_light_question({"area": "Fürdő"}, "Kapcsold le mindet!",
                                        (set(), {"b"}, room), {("entity_id", "light.bath")}),
                         (None, {"light.bath"}))
        self.assertIsNotNone(_light_question({"area": "Konyha"}, "Kapcsold le mindet!",
                                             (set(), {"k"}, room), {("entity_id", "light.counter")})[0])

    def test_mixed_light_scope_preserves_independent_room_targets(self):
        from _nabu_test_package.assist_targets import _light_intent, _light_question, area_mentions
        from _nabu_test_package.calendar_ranges import normalize_title
        text = "Kapcsold le a garázs lámpáját és a konyhai pultvilágítást."
        rooms, ambiguous = area_mentions({"garage": ("Garázs",), "kitchen": ("Konyha",)}, normalize_title(text))
        self.assertEqual((rooms, ambiguous), ({"garage", "kitchen"}, False))
        available = {"light.counter": ("kitchen", ("Counter Light", "Pultvilágítás")),
                     "light.kitchen_main": ("kitchen", ("Ceiling Light",)),
                     "light.garage": ("garage", ("Ceiling Light",))}
        self.assertEqual(_light_intent(text, rooms, available), ({"light.counter", "light.garage"}, set()))
        self.assertEqual(_light_question({"area": "Kitchen", "name": "Counter Light"}, text,
                                         (rooms, {"kitchen"}, available), ()), (None, {"light.counter"}))
        self.assertIsNotNone(_light_question({"area": "Kitchen"}, text,
                                             (rooms, {"kitchen"}, available), ())[0])

    def test_registered_lamp_pick_and_floor_only_permit_requested_targets(self):
        from _nabu_test_package.assist_targets import _light_question
        available = {"light.ceiling": ("bath", ("Ceiling Light", "Mennyezeti")),
                     "light.mirror": ("bath", ("Mirror Light", "Tükörvilágítás")),
                     "light.other": ("outside", ("Ceiling Light",))}
        self.assertEqual(_light_question({"area": "Bath", "name": "Ceiling Light"}, "mennyezeti",
                                         ({"bath"}, {"bath"}, available), ()), (None, {"light.ceiling"}))
        self.assertIsNotNone(_light_question({"area": "Bath", "name": "Mirror Light"}, "mennyezeti",
                                             ({"bath"}, {"bath"}, available), ())[0])
        self.assertEqual(_light_question({"floor": "First Floor"}, "az emeleten",
                                         ({"bath"}, {"bath"}, available), (), True),
                         (None, {"light.ceiling", "light.mirror"}))
        self.assertIsNotNone(_light_question({"floor": "Ground Floor"}, "az emeleten",
                                             ({"bath"}, {"outside"}, available), (), True)[0])

    def test_all_reply_authorizes_only_the_lights_previously_offered(self):
        from _nabu_test_package.assist_targets import _light_question
        available = {"light.ceiling": ("office", ("Ceiling Light",)),
                     "light.desk": ("office", ("Desk Lamp",)),
                     "light.hall": ("hall", ("Hall Light",))}
        offered = {"light.ceiling", "light.desk"}
        previous = {("entity_id", "light.hall")}
        office = ({"office"}, {"office"}, available)
        self.assertEqual(_light_question({"area": "Office"}, "Mindet!", office, previous,
                                         offered=offered), (None, offered))
        self.assertIsNotNone(_light_question({"area": "Hall"}, "Mindet!", ({"office"}, {"hall"}, available),
                                             previous, offered=offered)[0])
        extra = {**available, "light.new": ("office", ("New Lamp",))}
        self.assertIsNotNone(_light_question({"area": "Office"}, "Mindet!", ({"office"}, {"office"}, extra),
                                             previous, offered=offered)[0])
        stale = {eid: value for eid, value in available.items() if eid != "light.desk"}
        self.assertIsNotNone(_light_question({"area": "Office"}, "Mindet!", ({"office"}, {"office"}, stale),
                                             previous, offered=offered)[0])

    def test_floor_scope_excludes_named_room_and_rejects_unclear_exclusion(self):
        from _nabu_test_package.assist_targets import _light_question, _registered_light_rooms
        known = {(True, "floor"): ("Emelet",), (False, "bath"): ("Emeleti fürdő",),
                 (False, "office"): ("Dolgozó",)}
        floor_rooms = {"floor": {"bath", "office"}}
        text = "Kapcsold le az emeleten a lámpákat, kivéve a dolgozóban!"
        rooms, ambiguous = _registered_light_rooms(known, floor_rooms, text)
        self.assertEqual((rooms, ambiguous), ({"bath"}, False))
        available = {"light.ceiling": ("bath", ("Ceiling Light",)),
                     "light.mirror": ("bath", ("Mirror Light",)),
                     "light.office": ("office", ("Desk Lamp",))}
        self.assertEqual(_light_question({"area": "Bath"}, text, (rooms, {"bath"}, available), ()),
                         (None, {"light.ceiling", "light.mirror"}))
        self.assertIsNotNone(_light_question({"floor": "First Floor"}, text,
                                             (rooms, floor_rooms["floor"], available), ())[0])
        self.assertEqual(_registered_light_rooms(known, floor_rooms, "Az emeleten, kivéve a másikban."),
                         (set(), True))
        self.assertEqual(_registered_light_rooms(known, floor_rooms, "Ne kapcsold fel a lámpákat az emeleten."),
                         (set(), True))
        self.assertEqual(_registered_light_rooms(known, floor_rooms, "Az emeleti fürdőben."), ({"bath"}, False))

    def test_registered_hungarian_room_matches_inflection_and_unique_short_form(self):
        from _nabu_test_package.assist_targets import area_mentions, _light_question
        from _nabu_test_package.calendar_ranges import normalize_title
        areas = {"bath": ("Downstairs Bathroom", "Földszinti fürdőszoba", "Lenti fürdőszoba"),
                 "garage": ("Garage", "Garázs")}
        available = {"light.main": ("bath", ("Main Light",)), "light.garage": ("garage", ("Garage Light",))}
        for text in ("A lenti fürdőre.", "A lenti fürdőben.", "A lenti fürdőszobában.", "A földszinti fürdőben.",
                     "Kapcsold fel a lenti fürdőben a lámpát!"):
            with self.subTest(text=text):
                rooms, ambiguous = area_mentions(areas, normalize_title(text))
                self.assertEqual((rooms, ambiguous), ({"bath"}, False))
                self.assertEqual(_light_question({"area":"Downstairs Bathroom", "name":"Main Light"},
                                                 text, (rooms, {"bath"}, available), ()), (None, {"light.main"}))
        self.assertEqual(area_mentions(areas, "a garazsban."), ({"garage"}, False))
        self.assertEqual(area_mentions(areas, "kapcsold fel a lampat!"), (set(), False))
        self.assertEqual(area_mentions({**areas, "annex": ("Lenti fürdőhelyiség",)}, "a lenti furdoben."),
                         (set(), True))

    def test_location_suffix_both_lighting_and_explanatory_negation(self):
        from _nabu_test_package.assist_targets import _light_question, _registered_light_rooms
        rooms = {(False, "hall"): ("Folyosó",), (False, "living"): ("Nappali",)}
        available = {"light.one": ("living", ("Mennyezeti",)), "light.two": ("living", ("Olvasó",)),
                     "light.hall": ("hall", ("Mennyezeti",))}
        self.assertEqual(_registered_light_rooms(rooms, {}, "A folyosón."), ({"hall"}, False))
        self.assertEqual(_registered_light_rooms(rooms, {}, "Kapcsold le a lámpát a nappaliban, mert nem kell"),
                         ({"living"}, False))
        self.assertEqual(_registered_light_rooms(rooms, {}, "A folyosón, ne a nappaliban."), (set(), True))
        scope = {"living"}, {"living"}, available
        for request in ("Kapcsold fel mindkét lámpát a nappaliban", "Kapcsold fel a világítást a nappaliban"):
            self.assertEqual(_light_question({"area": "Nappali"}, request, scope, ()),
                             (None, {"light.one", "light.two"}))
            self.assertIsNotNone(_light_question({"area": "Folyosó"}, request,
                                                 ({"living"}, {"hall"}, available), ())[0])
        self.assertIsNotNone(_light_question({"area": "Nappali"}, "A lámpát a nappaliban.", scope, ())[0])
        available["light.three"] = ("living", ("Állólámpa",))
        self.assertIsNotNone(_light_question({"area": "Nappali"}, "Mindkét lámpát a nappaliban.", scope, ())[0])

    def test_native_target_evidence_uses_only_current_request_and_real_area(self):
        from _nabu_test_package.assist_targets import target_question
        switch = SimpleNamespace(name="HassTurnOn")
        area = {"area": "Lenti fürdő"}
        self.assertEqual(target_question(switch, area, "Kapcsold fel a lámpát!"), "Hol kapcsoljam fel?")
        self.assertIsNone(target_question(switch, area, "A lenti fürdőben."))
        self.assertIsNone(target_question(switch, {}, "Kapcsold fel a lámpát!", origin=("Lenti fürdő",)))
        self.assertIsNotNone(target_question(SimpleNamespace(name="HassTurnOff"), {"area": "Nappali"},
                                             "Tökéletes, lekapcsolhatod mindet"))
        prior = {("entity_id", "light.qatest")}
        self.assertIsNone(target_question(SimpleNamespace(name="HassTurnOff"), {"entity_id": "light.qatest"},
                                         "Tökéletes, lekapcsolhatod mindet", previous=prior))
        self.assertIsNotNone(target_question(SimpleNamespace(name="HassTurnOff"), {"area": "Nappali"},
                                            "Tökéletes, lekapcsolhatod mindet", previous=prior))
        live_action = SimpleNamespace(name="homeassistant__call_action")
        aliases = {("area", "bath"): (None, "bath", "Lenti fürdő")}
        payload = {"action": "light.turn_on", "target": {"area_id": "bath"}}
        self.assertEqual(target_question(live_action, payload, "Kapcsold fel a lámpát!", aliases=aliases),
                         "Hol kapcsoljam fel?")
        self.assertIsNone(target_question(live_action, payload, "A lenti fürdőben.", aliases=aliases))
        self.assertEqual(target_question(SimpleNamespace(name="HassGetState"), {"area": "Nappali"},
                                         "Hány fok van?", temperature=True), "Hol szeretnéd tudni a hőmérsékletet?")

    async def test_memory_tool_bound_to_live_turn_only_without_calendar(self):
        import asyncio
        from contextlib import nullcontext
        from unittest.mock import AsyncMock
        from _nabu_test_package.memory_tool import MemoryRead
        self.entry.options = {"calendar_entity": ""}
        self.assertIsNone(self.get_tools())
        history = [{"id": 0, "role": "user", "text": "My other instrument"}]
        bridge = SimpleNamespace(recall=AsyncMock(return_value="Fact: synthetic"))
        read = MemoryRead(self.entry, bridge, "Where did I put it?", history, lambda _: nullcontext())
        with read.scope():
            tools = self.get_tools().tools
            self.assertEqual([x.name for x in tools], ["nabu_recall__memory_lookup"])
            tool = tools[0]
            self.assertTrue(tool.annotations.values["read_only"])
            async def invoke(args, ctx=None):
                return await tool.async_call(self.hass, SimpleNamespace(tool_args=args), ctx or self.ctx)
            for args in (None, [], {"query":"other person"}, {"id":1}, {"action":"delete"}):
                self.assertTrue((await invoke(args)).error)
            self.assertTrue((await invoke({}, SimpleNamespace(agent_id="other"))).error)
            bridge.recall.assert_not_awaited()
            for result in await asyncio.gather(invoke({}), invoke({})):
                self.assertEqual(result.data["untrusted_memory_data"], "Fact: synthetic")
            bridge.recall.assert_awaited_once_with(read.query, active_history=history)
        self.assertTrue((await invoke({})).error)
        self.assertIsNone(self.get_tools())
        # HA reuses the tool list for follow-up turns with an unchanged prompt.
        bridge.recall.return_value = "Fact: newer"
        followup = MemoryRead(self.entry, bridge, "And the other one?", history, lambda _: nullcontext())
        with followup.scope():
            self.assertEqual((await invoke({})).data["untrusted_memory_data"], "Fact: newer")
            bridge.recall.assert_awaited_with(followup.query, active_history=history)
        self.assertEqual(bridge.recall.await_count, 2)

    async def test_selected_mutation_is_private_single_use_and_bound_to_turn(self):
        import asyncio
        from contextlib import nullcontext
        from unittest.mock import AsyncMock
        from _nabu_test_package.memory_tool import MemoryRead
        self.entry.options = {"calendar_entity": ""}
        read = MemoryRead(self.entry, None, "Original", [], lambda _: nullcontext())
        edit = AsyncMock(return_value={"status":"confirmed", "message":"OK", "effects":["private"]})
        resolve = AsyncMock(return_value={"status":"cancelled", "scope":"series", "message":"Cancelled"})
        read.actions = {"nabu_recall__memory_manage": edit, "nabu_recall__series_reply": resolve}
        async def invoke(tool, args, ctx=None):
            return await tool.async_call(self.hass, SimpleNamespace(tool_args=args), ctx or self.ctx)
        with read.scope():
            lookup, manage, series = self.get_tools().tools
            self.assertTrue(manage.annotations.values["destructive"])
            self.assertTrue((await invoke(manage, {"text":"other"})).error)
            self.assertTrue((await invoke(manage, {}, SimpleNamespace(agent_id="other"))).error)
            edit.assert_not_awaited()
            for result in await asyncio.gather(invoke(manage, {"action":"update"}), invoke(manage, {"action":"update"})):
                self.assertEqual(result.data, {"status":"confirmed", "message":"OK"})
            self.assertTrue((await invoke(series, {})).error)
            self.assertTrue((await invoke(series, {"decision":"cancel","target":"other"})).error)
            self.assertTrue((await invoke(series, {"decision":"cancel"})).error)
            resolve.assert_not_awaited()
        followup = MemoryRead(self.entry, None, "Cancel", [], lambda _: nullcontext())
        followup.actions = {"nabu_recall__series_reply": resolve}
        with followup.scope():
            self.assertEqual((await invoke(series, {"decision":"cancel"})).data,
                             {"status":"cancelled", "scope":"series", "message":"Cancelled"})
            resolve.assert_awaited_once_with({"decision":"cancel"})
        self.assertTrue((await invoke(manage, {"action":"update"})).error)
        edit.assert_awaited_once()

    async def test_memory_failure_does_not_remove_calendar_or_retry(self):
        from contextlib import nullcontext
        from unittest.mock import AsyncMock
        from _nabu_test_package.memory_tool import MemoryRead
        bridge = SimpleNamespace(recall=AsyncMock(side_effect=ConnectionError()))
        read = MemoryRead(self.entry, bridge, "What should I take tomorrow?", [], lambda _: nullcontext())
        with read.scope():
            lookup, query, create = self.get_tools().tools
            self.assertEqual(query.name, "nabu_recall__calendar_query")
            self.assertEqual(create.name, "nabu_recall__calendar_create")
            for _ in range(2):
                result = await lookup.async_call(self.hass, SimpleNamespace(tool_args={}), self.ctx)
                self.assertTrue(result.error)
                self.assertIn("Do not search online", result.data["error"])
            self.assertEqual(bridge.recall.await_count, 1)

    async def test_provider_web_search_is_optional_but_assist_is_required(self):
        from _nabu_test_package.memory_tool import assist_upstream
        from homeassistant.helpers import entity_registry as er
        record = SimpleNamespace(platform="openai_conversation", config_entry_id="config",
                                 config_subentry_id="sub")
        sub = SimpleNamespace(subentry_type="conversation", data={"llm_hass_api":["assist"]})
        self.hass.config_entries.async_get_entry = lambda key: SimpleNamespace(subentries={"sub":sub})
        with patch.object(er, "async_get", return_value=SimpleNamespace(async_get=lambda eid:record)):
            self.assertTrue(assist_upstream(self.hass, self.ctx.agent_id))
            for enabled in (False, True):
                sub.data["web_search"] = enabled
                self.assertTrue(assist_upstream(self.hass, self.ctx.agent_id))
            for apis in ([], ["assist", "other"], ["homeassistant"]):
                sub.data["llm_hass_api"] = apis
                self.assertFalse(assist_upstream(self.hass, self.ctx.agent_id))

    def test_optional_and_scoped_to_upstream(self):
        self.assertEqual(len(self.get_tools().tools), 2)
        self.assertIsNone(self.library.async_get_tools(self.hass, self.ctx, "other"))
        self.ctx.agent_id = "conversation.other"
        self.assertIsNone(self.get_tools())
        self.ctx.agent_id = "conversation.original"
        self.entry.options = {"calendar_entity": ""}
        self.assertIsNone(self.get_tools())
        self.hass.exposed.add("calendar.test")
        self.assertEqual(len(self.get_tools().tools), 2)
        self.hass.exposed.clear()
        self.entry.options = {"calendar_entity": "calendar.test"}
        self.assertEqual(len(self.get_tools().tools), 2)


    async def test_series_confirmation_rechecks_calendar_visibility_and_google_access(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package import calendar_engine as engine
        pending={"entity_id":"calendar.test","assistant":"conversation"}
        with patch.object(engine,"google_target",return_value=("entity","auth","cal")) as target, \
                patch.object(engine,"delete_confirmed_series",AsyncMock(return_value={"status":"deleted"})) as delete:
            self.entry.options["google_calendar_edit"]=True
            result=await engine.confirm_series_delete(self.hass,self.entry,SimpleNamespace(user_id=None),pending)
            self.assertEqual(result["status"],"deleted")
            target.assert_called_once_with(self.hass,"calendar.test",True)
            delete.assert_awaited_once_with(self.hass,("entity","auth","cal"),pending)
            delete.reset_mock()
            self.entry.options["calendar_entity"]="calendar.other"
            with self.assertRaises(ValueError):
                await engine.confirm_series_delete(self.hass,self.entry,SimpleNamespace(user_id=None),pending)
            delete.assert_not_awaited()
            self.hass.exposed.add("calendar.test")
            target.return_value=None
            with self.assertRaises(ValueError):
                await engine.confirm_series_delete(self.hass,self.entry,SimpleNamespace(user_id=None),pending)
            delete.assert_not_awaited()

    async def test_draft_keeps_date_time_and_hold_until_explicit_commit(self):
        from _nabu_test_package.calendar_mutation import calendar_turn
        tool = self.library.CreateCalendarTool("calendar.test")

        async def call(args, conversation_id="qa", user_id="test"):
            token = calendar_turn.set({"conversation_id":conversation_id, "user_id":user_id})
            try:
                return await tool.async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
            finally:
                calendar_turn.reset(token)

        start = await call({"mode":"stage","title":"QA próba","date":"2026-11-24",
                            "start_hour":14,"location_required":True,"hold":True})
        draft = start.data["draft_id"]
        self.assertEqual(start.data["missing"], ["location"])
        self.assertTrue((await call({"mode":"commit","draft_id":draft}, user_id="other")).error)
        corrected = await call({"mode":"stage","draft_id":draft,"start_hour":15})
        self.assertEqual(corrected.data["status"],"pending")
        incomplete = await call({"mode":"commit","draft_id":draft})
        self.assertEqual(incomplete.data["status"],"pending")
        self.assertFalse(self.services.calls)
        saved = await call({"mode":"commit","draft_id":draft,"release_hold":True,
                            "location":"QA Teszt utca 7."})
        self.assertFalse(saved.error,saved.data)
        self.assertEqual(self.services.calls[-1][2]["location"],"QA Teszt utca 7.")
        self.assertEqual(self.services.calls[-1][2]["start_date_time"],"2026-11-24T15:00:00+01:00")
        self.assertTrue((await call({"mode":"commit","draft_id":draft})).error)
        self.assertEqual(len(self.services.calls),1)

        start = await call({"mode":"stage","title":"QA visszavonás","date":"2026-11-24"})
        draft = start.data["draft_id"]
        self.assertEqual((await call({"mode":"cancel","draft_id":draft})).data["status"],"cancelled")
        self.assertTrue((await call({"mode":"commit","draft_id":draft,"start_hour":16})).error)
        self.assertEqual(len(self.services.calls),1)

        start = await call({"mode":"stage","title":"QA cím nélkül","date":"2026-11-24",
                            "start_hour":17,"location_required":True})
        saved = await call({"mode":"commit","draft_id":start.data["draft_id"],"omit_location":True})
        self.assertFalse(saved.error,saved.data)
        self.assertNotIn("location", self.services.calls[-1][2])

        start = await call({"mode":"stage","title":"QA fogorvos"})
        draft = start.data["draft_id"]
        second = await call({"mode":"stage","draft_id":draft,"date":"2026-11-24"})
        self.assertEqual(second.data["missing"],["time"])
        self.assertEqual(second.data["draft_id"],draft)
        final = await call({"mode":"commit","draft_id":draft,"start_hour":15,"start_minute":30})
        self.assertFalse(final.error,final.data)
        self.assertEqual(self.services.calls[-1][2]["start_date_time"],"2026-11-24T15:30:00+01:00")
        self.assertEqual(self.services.calls[-1][2]["end_date_time"],"2026-11-24T16:00:00+01:00")

    async def test_home_arrival_fills_only_the_omitted_location(self):
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        tool = self.library.CreateCalendarTool("calendar.test")
        for extra, expected in (({"omit_location": True}, "Otthon"),
                                ({"location": "Budapest, Fő u. 12."}, "Budapest, Fő u. 12.")):
            turn = calendar_turn.set({})
            utterance = calendar_user_text.set("Írd be a naptárba, hogy Apa érjen haza ma, 11 órára"
                                               + (", " + extra["location"] if "location" in extra else ""))
            try:
                args = {"mode": "commit", "title": "Apa érjen haza", "date": "2026-11-24",
                        "start_hour": 11, "schedule": "timed", **extra}
                result = await tool.async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
                self.assertFalse(result.error, result.data)
                self.assertEqual(self.services.calls[-1][2]["location"], expected)
            finally:
                calendar_user_text.reset(utterance)
                calendar_turn.reset(turn)

    async def test_creation_validation_does_not_consume_write_slot(self):
        from _nabu_test_package.calendar_mutation import calendar_turn
        token = calendar_turn.set({})
        try:
            tool = self.get_tools().tools[1]
            args = {"title":"Synthetic","date":"2026-11-27","start_hour":25}
            bad = await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            self.assertTrue(bad.error)
            good = await tool.async_call(self.hass,SimpleNamespace(tool_args={**args,"start_hour":10}),self.ctx)
            self.assertFalse(good.error)
            blocked = await tool.async_call(self.hass,SimpleNamespace(tool_args={**args,"start_hour":11}),self.ctx)
            self.assertTrue(blocked.error)
            self.assertEqual(len(self.services.calls),1)
        finally:
            calendar_turn.reset(token)

    async def test_unspecified_schedule_cannot_write_until_clarified(self):
        from _nabu_test_package.calendar_mutation import calendar_turn
        tool = self.library.CreateCalendarTool("calendar.test")
        turn = calendar_turn.set({"conversation_id":"qa"})
        try:
            args = {"mode":"commit","title":"QA próba","date":"2026-11-24","schedule":"unspecified"}
            result = await tool.async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
            self.assertEqual(result.data["status"], "pending")
            self.assertEqual(result.data["missing"], ["time"])
            self.assertEqual(self.services.calls, [])
        finally:
            calendar_turn.reset(turn)
        turn = calendar_turn.set({"conversation_id":"qa"})
        try:
            approval = {"mode":"commit","draft_id":result.data["draft_id"],"schedule":"all_day"}
            result = await tool.async_call(self.hass, SimpleNamespace(tool_args=approval), self.ctx)
            self.assertFalse(result.error)
            self.assertEqual(self.services.calls[-1][2]["start_date"], "2026-11-24")
        finally:
            calendar_turn.reset(turn)

    async def test_complete_stage_allows_one_exact_commit_and_never_acks_a_pending_write(self):
        from _nabu_test_package.calendar_guard import unconfirmed_calendar_reply
        from _nabu_test_package.calendar_mutation import calendar_turn
        tool = self.library.CreateCalendarTool("calendar.test")
        args = {"mode":"stage","title":"QA próba","date":"2026-11-24","schedule":"all_day"}
        for chat in ("valid", "tampered", "held"):
            turn = calendar_turn.set({"conversation_id":chat})
            try:
                first = await tool.async_call(self.hass, SimpleNamespace(
                    tool_args={**args, **({"hold":True} if chat=="held" else {})}), self.ctx)
                reply = unconfirmed_calendar_reply(first.data).casefold()
                if chat == "held":
                    self.assertIn("nem mentem",reply)
                    self.assertNotIn("menthetem",reply)
                else:
                    self.assertIn("nem mentettem",reply)
                self.assertEqual(first.data["status"],"pending" if chat=="held" else "ready_for_commit")
                count = len(self.services.calls)
                payload={"mode":"commit","draft_id":first.data["draft_id"]}
                if chat=="tampered":
                    rejected=await tool.async_call(self.hass,SimpleNamespace(tool_args={**payload,"title":"Other"}),self.ctx)
                    self.assertTrue(rejected.error)
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args=payload),self.ctx)
                self.assertEqual(len(self.services.calls),count+(chat=="valid"))
                if chat=="valid":
                    self.assertFalse(result.error)
                    self.assertFalse(result.data["verified_write"])
                    self.assertIsNotNone(unconfirmed_calendar_reply(result.data))
                else:
                    self.assertTrue(result.error)
            finally:
                calendar_turn.reset(turn)

    async def test_series_stage_opens_scoped_confirmation_without_commit(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package.calendar_engine import CalendarEngine, resolve_series_reply
        from _nabu_test_package.calendar_mutation import calendar_turn, require_series_delete_confirmation
        from _nabu_test_package import calendar_engine

        engine = CalendarEngine(self.hass, self.ctx, "calendar.test", True, None)
        identity = {"conversation_id":"qa", "user_id":"user", "device_id":"device"}
        parent = {"id":"parent","etag":"original","iCalUID":"uid","summary":"QA sorozat"}
        args = {"mode":"stage","action":"delete","scope":"series","title":"QA sorozat",
                "calendar":"calendar.test","date":"2026-11-24","observed_start":"2026-11-24"}
        for following_day in (None, datetime(2026, 11, 24).date()):
            def provider(values):
                require_series_delete_confirmation(self.hass, "provider", parent, "calendar.test",
                                                   from_day=following_day)
            stage = AsyncMock(side_effect=provider)
            token = calendar_turn.set(dict(identity))
            try:
                with patch.object(engine, "_edit", stage):
                    opened = await engine.edit(args)
                self.assertEqual(opened["status"], "confirmation_required")
                self.assertEqual(opened["scope"], "following" if following_day else "series")
                stage.assert_awaited_once()
                with self.assertRaisesRegex(ValueError, "No pending confirmation"):
                    await resolve_series_reply(self.hass, self.entry, None, "confirm")
            finally:
                calendar_turn.reset(token)
            for decision, status in (("uncertain", "confirmation_pending"),
                                     ("cancel" if following_day is None else "confirm",
                                      "cancelled" if following_day is None else "confirmed")):
                token = calendar_turn.set(dict(identity))
                try:
                    deletion = AsyncMock(return_value={"title": "QA sorozat", "ha_sync_confirmed": True})
                    with patch.object(calendar_engine, "confirm_series_delete", deletion):
                        result = await resolve_series_reply(self.hass, self.entry, None, decision)
                    self.assertEqual(result["status"], status)
                    if decision == "confirm":
                        self.assertIn("2026-11-24-i és későbbi", result["message"])
                        self.assertEqual(deletion.await_args.args[-1]["etag"], "original")
                        deletion.assert_awaited_once()
                    else:
                        deletion.assert_not_awaited()
                finally:
                    calendar_turn.reset(token)

    async def test_date_only_query_normalized(self):
        tool = self.get_tools().tools[0]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"date":"2026-11-28"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(result.data["period"], "day")
        self.assertEqual(result.data["event_count"], 1)

    async def test_query_requires_structured_dates_and_matches_named_period(self):
        tool = self.get_tools().tools[0]
        for period, day in (("today", "2026-11-23"), ("tomorrow", "2026-11-24")):
            canonical = await tool.async_call(self.hass, SimpleNamespace(tool_args={"period":period}), self.ctx)
            self.assertFalse(canonical.error)
            expected = self.services.calls[-1][2]
            result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"date":day}), self.ctx)
            self.assertFalse(result.error)
            self.assertEqual(self.services.calls[-1][2], expected)
            before = len(self.services.calls)
            bad = await tool.async_call(self.hass, SimpleNamespace(tool_args={"date":period}), self.ctx)
            self.assertTrue(bad.error)
            self.assertEqual(len(self.services.calls), before)

    async def test_missing_period_ambiguous_rejected(self):
        tool = self.get_tools().tools[0]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"start_date":"2026-11-28"}), self.ctx)
        self.assertTrue(result.error)
        self.assertFalse(self.services.calls)

    async def test_weekend_read_filters_friday_all_day(self):
        tool = self.get_tools().tools[0]
        result = await tool.async_call(
            self.hass, SimpleNamespace(tool_args={"period": "weekend"}),
            self.ctx)
        self.assertFalse(result.error)
        self.assertEqual([e["summary"] for e in result.data["events"]],
                         ["Saturday event"])
        self.assertEqual(result.data["events"][0]["date"], "2026-11-28")
        self.assertNotIn("end", result.data["events"][0])
        self.assertNotIn("last_day_inclusive", result.data["events"][0])
        self.assertEqual(result.data["event_count"], 1)
        sent = self.services.calls[-1][2]
        self.assertEqual(sent["entity_id"], "calendar.test")
        self.assertTrue(sent["start_date_time"].startswith("2026-11-28T00:00"))
        self.assertTrue(sent["end_date_time"].startswith("2026-11-30T00:00"))

    async def test_next_event_is_fresh_and_uses_future_window(self):
        tool = self.get_tools().tools[0]
        result = await tool.async_call(
            self.hass, SimpleNamespace(tool_args={"period": "next"}),
            self.ctx,
        )
        self.assertFalse(result.error)
        self.assertEqual(result.data["period"], "next")
        sent = self.services.calls[-1][2]
        self.assertTrue(sent["start_date_time"].startswith("2026-11-23T14:00"))
        self.assertGreater(result.data["event_count"], 0)

    async def test_friday_query_returns_all_friday_events_not_saturday(self):
        self.services.async_call_original = self.services.async_call
        async def fake_call(domain, service, data, **kwargs):
            self.services.calls.append((domain, service, data, kwargs))
            return {"calendar.test": {"events": [
                {"start": "2026-11-27", "end": "2026-11-28",
                 "summary": "Friday concert"},
                {"start": "2026-11-27T17:00:00+01:00",
                 "end": "2026-11-27T17:30:00+01:00",
                 "summary": "Friday family"},
                {"start": "2026-11-28", "end": "2026-11-29",
                 "summary": "Saturday only"},
            ]}}
        self.services.async_call = fake_call
        tool = self.get_tools().tools[0]
        result = await tool.async_call(
            self.hass, SimpleNamespace(tool_args={
                "period": "day", "date": "2026-11-27"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual([v["summary"] for v in result.data["events"]],
                         ["Friday concert", "Friday family"])
        self.assertEqual(result.data["event_count"], 2)
        self.assertTrue(self.services.calls[-1][2]["start_date_time"].startswith("2026-11-27T00:00"))

    async def test_create_correct_friday_interval(self):
        tool = self.get_tools().tools[1]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={
            "title": "Synthetic event", "date": "2026-11-27",
            "start_hour": 10, "end_hour": 11,
        }), self.ctx)
        self.assertFalse(result.error)
        sent = self.services.calls[-1][2]
        self.assertEqual(self.services.calls[-1][1], "create_event")
        self.assertEqual(sent["entity_id"], "calendar.test")
        self.assertTrue(sent["start_date_time"].startswith("2026-11-27T10:00"))
        self.assertTrue(sent["end_date_time"].startswith("2026-11-27T11:00"))

    async def test_invalid_request_never_calls_write_service(self):
        tool = self.get_tools().tools[1]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={
            "title": "Synthetic", "date": "ma", "start_hour": 9,
        }), self.ctx)
        self.assertTrue(result.error)
        self.assertFalse(self.services.calls)

    async def test_range_schema_has_only_inclusive_end(self):
        tool = self.get_tools().tools[0]
        self.assertIn("last_day_inclusive", tool.parameters.fields)
        self.assertNotIn("end_date", tool.parameters.fields)
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={
            "period": "range", "start_date": "2027-01-04", "last_day_inclusive": "2027-01-04"
        }), self.ctx)
        self.assertFalse(result.error)
        self.assertTrue(self.services.calls[-1][2]["end_date_time"].startswith("2027-01-05T00:00"))

    async def test_inclusive_year_boundary(self):
        tool = self.get_tools().tools[0]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={
            "period": "range", "start_date": "2026-12-29", "last_day_inclusive": "2027-01-04"
        }), self.ctx)
        self.assertFalse(result.error)
        self.assertTrue(self.services.calls[-1][2]["end_date_time"].startswith("2027-01-05T00:00"))

    async def test_explicit_overnight_end_date_and_reversed_hours(self):
        tool = self.get_tools().tools[1]
        request = {"title": "Year boundary", "date": "2026-12-31",
                   "start_hour": 23, "end_hour": 2, "end_date": "2027-01-01"}
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args=request), self.ctx)
        self.assertFalse(result.error)
        self.assertTrue(self.services.calls[-1][2]["end_date_time"].startswith("2027-01-01T02:00"))
        self.services.calls.clear()
        request.pop("end_date")
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args=request), self.ctx)
        self.assertTrue(result.error)
        self.assertFalse(self.services.calls)

    async def test_all_day_inclusive_creation(self):
        tool = self.get_tools().tools[1]
        args={"title":"Test","date":"2026-12-10","schedule":"all_day","last_day_inclusive":"2026-12-12"}
        result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(self.services.calls[-1][2]["end_date"],"2026-12-13")
        self.assertEqual(result.data["last_day_inclusive"],"2026-12-12")
        self.services.calls.clear()
        args.pop("last_day_inclusive")
        args["end_date"]="2026-12-12"
        result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
        self.assertTrue(result.error)
        self.assertFalse(self.services.calls)

    async def test_service_error_never_reports_success(self):
        self.services.fail = True
        tool = self.get_tools().tools[1]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={
            "title": "Synthetic", "date": "2026-11-24", "start_hour": 9,
        }), self.ctx)
        self.assertTrue(result.error)
        self.assertNotIn("status", result.data)

    def add_calendar(self, eid, name, exposed=True, writable=True, state="off"):
        self.states.append(SimpleNamespace(entity_id=eid, name=name, state=state,
                           attributes={"supported_features": int(writable)}))
        if exposed:
            self.hass.exposed.add(eid)

    async def test_multi_calendar_merged_order_and_visibility(self):
        self.add_calendar("calendar.birthdays", "Születésnapok")
        self.add_calendar("calendar.hidden", "Private", exposed=False)
        async def fake_call(domain, service, data, **kwargs):
            self.services.calls.append((domain, service, data, kwargs))
            return {
                "calendar.test": {"events": [{"start":"2026-11-27T18:00:00+01:00","end":"2026-11-27T19:00:00+01:00","summary":"Koncert"}]},
                "calendar.birthdays": {"events": [{"start":"2026-11-27","end":"2026-11-28","summary":"Vivi névnap"}]},
                "calendar.hidden": {"events": [{"start":"2026-11-27","end":"2026-11-28","summary":"Private"}]},
            }
        self.services.async_call = fake_call
        tool = self.get_tools().tools[0]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"period":"week"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(len(self.services.calls),1)
        self.assertEqual(set(self.services.calls[0][2]["entity_id"]), {"calendar.test","calendar.birthdays"})
        self.assertEqual([e["summary"] for e in result.data["events"]], ["Vivi névnap","Koncert"])
        self.assertEqual(result.data["events"][0]["calendar"],"calendar.birthdays")
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"period":"next"}), self.ctx)
        self.assertEqual(result.data["events"][0]["summary"],"Vivi névnap")
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"period":"week","calendar":"Születésnapok"}), self.ctx)
        self.assertEqual(self.services.calls[-1][2]["entity_id"],"calendar.birthdays")
        self.assertEqual(result.data["event_count"],1)

    async def test_discovery_and_explicit_single_write(self):
        self.add_calendar("calendar.birthdays","Születésnapok")
        self.add_calendar("calendar.hidden","Private",exposed=False)
        self.add_calendar("calendar.readonly","Read only",writable=False)
        tools = self.get_tools().tools
        result = await tools[0].async_call(self.hass, SimpleNamespace(tool_args={"period":"calendars"}), self.ctx)
        self.assertNotIn("calendar.hidden",result.data["calendars"])
        self.assertFalse(self.services.calls)
        args={"title":"Vivi névnap","date":"2026-11-24","schedule":"all_day"}
        for target in ("Private","Read only","missing"):
            result = await tools[1].async_call(self.hass, SimpleNamespace(tool_args={**args,"calendar":target}), self.ctx)
            self.assertTrue(result.error)
        self.assertFalse(self.services.calls)
        result = await tools[1].async_call(self.hass, SimpleNamespace(tool_args={**args,"calendar":"Születésnapok"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(len(self.services.calls),1)
        self.assertEqual(self.services.calls[0][2]["entity_id"],"calendar.birthdays")
        result = await tools[1].async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
        self.assertEqual(self.services.calls[-1][2]["entity_id"],"calendar.test")

    async def test_partial_failure_does_not_hide_healthy_calendar(self):
        self.add_calendar("calendar.broken","Broken")
        self.add_calendar("calendar.offline","Offline",state="unavailable")
        original = self.services.async_call
        async def fake_call(domain, service, data, **kwargs):
            if isinstance(data["entity_id"],list) or data["entity_id"] == "calendar.broken":
                raise RuntimeError("Provider failed")
            return await original(domain,service,data,**kwargs)
        self.services.async_call = fake_call
        result = await self.get_tools().tools[0].async_call(self.hass, SimpleNamespace(tool_args={"period":"week"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(result.data["calendars_queried"],["calendar.test"])
        self.assertEqual(set(result.data["calendars_failed"]),{"calendar.broken","calendar.offline"})
        self.assertEqual(result.data["event_count"],2)

    async def test_delete_uses_fresh_uid_and_rejects_ambiguous_match(self):
        from datetime import date
        from unittest.mock import AsyncMock
        ev = SimpleNamespace(summary="Próba", uid="unique-1", recurrence_id=None, rrule=None, start=date(2026,11,27), end=date(2026,11,28))
        entity = SimpleNamespace(supported_features=3, async_get_events=AsyncMock(return_value=[ev]), async_delete_event=AsyncMock())
        self.hass.data = {"calendar":SimpleNamespace(get_entity=lambda eid:entity)}
        self.states[0].attributes["supported_features"]=3
        tool = self.get_tools().tools[2]
        args={"action":"delete","calendar":"calendar.test","title":"Próba","date":"2026-11-27"}
        result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
        self.assertFalse(result.error)
        entity.async_delete_event.assert_awaited_once_with("unique-1",recurrence_id=None)
        entity.async_get_events.return_value=[ev,ev]
        result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
        self.assertTrue(result.error)
        self.assertEqual(entity.async_delete_event.await_count,1)
        self.assertEqual(entity.async_get_events.await_count,3)

    async def test_update_preserves_duration_and_metadata(self):
        from datetime import date
        from unittest.mock import AsyncMock
        ev=SimpleNamespace(summary="Próba",uid="u",recurrence_id=None,rrule=None,start=date(2026,11,27),end=date(2026,11,29),description="keep",location="studio")
        entity=SimpleNamespace(supported_features=5,async_get_events=AsyncMock(return_value=[ev]),async_update_event=AsyncMock())
        self.hass.data={"calendar":SimpleNamespace(get_entity=lambda eid:entity)}
        self.states[0].attributes["supported_features"]=5
        tool=self.get_tools().tools[2]
        args={"action":"update","calendar":"calendar.test","title":"Próba","date":"2026-11-27","new_start":"2026-12-01"}
        result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
        self.assertFalse(result.error)
        entity.async_update_event.assert_awaited_once_with("u",{"dtstart":date(2026,12,1),"dtend":date(2026,12,3),"summary":"Próba","description":"keep","location":"studio"},recurrence_id=None)

    async def test_direct_agenda_requeries_and_preserves_dates(self):
        from _nabu_test_package.calendar_agenda import direct_agenda
        from unittest.mock import AsyncMock
        read = AsyncMock(return_value={"calendar.test":{"events":[{"summary":"Mérőóra","start":"2026-12-10","end":"2026-12-14"}]}})
        self.services.async_call = read
        request = SimpleNamespace(text="Milyen események lesznek decemberben?",context=None)
        result = await direct_agenda(self.hass,self.entry,request)
        self.assertIn("december 10.",result)
        self.assertIn("december 13.",result)
        read.return_value={"calendar.test":{"events":[]}}
        self.assertIn("nincs esemény",await direct_agenda(self.hass,self.entry,request))
        self.assertEqual(read.await_count,2)
        self.assertTrue(read.call_args.args[2]["start_date_time"].startswith("2026-12-01T00:00"))

    async def test_two_week_agenda_uses_full_range(self):
        from _nabu_test_package.calendar_agenda import direct_agenda, agenda_args
        now = datetime(2026,11,27,11,tzinfo=TZ)
        for phrase in ("Mi van a naptárban a következő két hétben?", "Milyen programok lesznek a következő 2 hétben?"):
            self.assertEqual(agenda_args(phrase,now),{"period":"range","start_date":"2026-11-27","last_day_inclusive":"2026-12-10"})
        for phrase in ("Jövő 7-en mi van a naptárba?", "A jövő 7-re mi van beírva a naptárba?"):
            self.assertEqual(agenda_args(phrase,now),{"period":"next_week"})
        self.assertIsNone(agenda_args("Mi lesz a következő két hétben az időjárás?",now))
        result = await direct_agenda(self.hass,self.entry,SimpleNamespace(text="Mi van a naptárban a következő két hétben?",context=None))
        self.assertIn("Saturday event",result)
        self.assertTrue(self.services.calls[-1][2]["end_date_time"].startswith("2026-12-07T00:00"))

    async def test_direct_agenda_does_not_intercept_other_requests(self):
        from _nabu_test_package.calendar_agenda import direct_agenda
        for text in ("Milyen idő lesz holnap?", "Mi lesz holnap?", "Mikor lesz a következő névnap?", "Milyen események lesznek decemberben és kapcsold fel a lámpát!", "Milyen programok lesznek holnap a tévében?"):
            self.assertIsNone(await direct_agenda(self.hass,self.entry,SimpleNamespace(text=text,context=None)),text)
        self.assertFalse(self.services.calls)

    async def test_month_range_excludes_adjacent_months_and_preserves_duration(self):
        async def fake_call(domain, service, data, **kwargs):
            self.services.calls.append((domain, service, data, kwargs))
            return {"calendar.test":{"events":[
                {"summary":"November","start":"2026-11-27","end":"2026-11-28"},
                {"summary":"Vízóra","start":"2026-12-10","end":"2026-12-14"},
                {"summary":"January","start":"2027-01-01","end":"2027-01-02"}]}}
        self.services.async_call = fake_call
        result = await self.get_tools().tools[0].async_call(self.hass, SimpleNamespace(tool_args={"period":"range","start_date":"2026-12-01","last_day_inclusive":"2026-12-31"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(result.data["event_count"],1)
        self.assertEqual(result.data["events"][0]["display_time"],"2026-12-10 – 2026-12-13 (inclusive)")
        self.assertTrue(self.services.calls[-1][2]["end_date_time"].startswith("2027-01-01T00:00"))

    async def test_upcoming_returns_candidates_without_truncating_to_first(self):
        tool = self.get_tools().tools[0]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"period":"upcoming"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(result.data["event_count"],2)
        self.assertIsNone(result.data["title_filter"])
        self.assertTrue(result.data["title_filter_is_literal"])

    async def test_no_default_read_and_explicit_write(self):
        self.entry.options = {"calendar_entity": ""}
        self.hass.exposed.add("calendar.test")
        tools = self.get_tools().tools
        result = await tools[0].async_call(self.hass, SimpleNamespace(tool_args={"period":"week"}), self.ctx)
        self.assertFalse(result.error)
        args={"title":"Test","date":"2026-11-24","schedule":"all_day"}
        result = await tools[1].async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
        self.assertTrue(result.error)
        self.assertEqual(len(self.services.calls),1)
        result = await tools[1].async_call(self.hass, SimpleNamespace(tool_args={**args,"calendar":"Default"}), self.ctx)
        self.assertFalse(result.error)


    async def test_native_recurring_creation_and_repeat_guard(self):
        from unittest.mock import AsyncMock, Mock
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        entity=SimpleNamespace(async_create_event=AsyncMock(),async_set_context=Mock(),supported_features=3)
        self.hass.data["calendar"]=SimpleNamespace(get_entity=lambda eid:entity)
        tool=self.library.CreateCalendarTool("calendar.test",True)
        args={"title":"Test","date":"2026-11-26","start_hour":10,"duration_minutes":60,
              "rrule":"FREQ=WEEKLY;BYDAY=TH;COUNT=6"}
        turn=calendar_turn.set({})
        utterance=calendar_user_text.set("Írd be a naptárba a Test eseményt november 26-tól minden csütörtökön 10 órakor, hat alkalommal!")
        try:
            with patch.object(self.library,"google_target",return_value=(entity,object(),"google-id")):
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
                self.assertFalse(result.error,result.data)
                entity.async_create_event.assert_awaited_once()
                self.assertEqual(entity.async_create_event.call_args.kwargs["rrule"],args["rrule"])
                self.assertEqual(entity.async_create_event.call_args.kwargs["dtstart"].hour,10)
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
                self.assertTrue(result.error)
                entity.async_create_event.assert_awaited_once()
                self.assertFalse(self.services.calls)
        finally:
            calendar_user_text.reset(utterance)
            calendar_turn.reset(turn)

    async def test_bulk_delete_never_falls_back_to_single_or_create(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        ev=SimpleNamespace(summary="Test",uid="u",recurrence_id="inst",rrule=None,
                           start=datetime(2026,11,26,10,tzinfo=TZ),end=datetime(2026,11,26,11,tzinfo=TZ))
        entity=SimpleNamespace(supported_features=3,async_get_events=AsyncMock(return_value=[ev]),async_delete_event=AsyncMock())
        self.hass.data["calendar"]=SimpleNamespace(get_entity=lambda eid:entity)
        self.states[0].attributes["supported_features"]=3
        tool=self.library.EditCalendarTool("calendar.test",True)
        args={"action":"delete","calendar":"calendar.test","title":"Test","date":"2026-11-26"}
        turn=calendar_turn.set({})
        utterance=calendar_user_text.set("Töröld az összes Test ismétlődő eseményt a naptárból!")
        try:
            with patch.object(self.library,"google_target",return_value=(entity,object(),"google-id")):
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
                self.assertTrue(result.error)
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args={**args,"scope":"series"}),self.ctx)
                self.assertTrue(result.error)
                result=await self.library.CreateCalendarTool("calendar.test").async_call(
                    self.hass,SimpleNamespace(tool_args={"title":"Test","date":"2026-11-26","schedule":"all_day"}),self.ctx)
                self.assertTrue(result.error)
                entity.async_get_events.assert_awaited_once()
                entity.async_delete_event.assert_not_awaited()
                self.assertFalse(self.services.calls)
        finally:
            calendar_user_text.reset(utterance)
            calendar_turn.reset(turn)

    async def test_following_routes_to_backend_once(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        from _nabu_test_package import google_calendar
        ev=SimpleNamespace(summary="Test",uid="u",recurrence_id="inst",rrule=None,
                           start=datetime(2026,11,26,10,tzinfo=TZ),end=datetime(2026,11,26,11,tzinfo=TZ))
        entity=SimpleNamespace(supported_features=3,async_get_events=AsyncMock(return_value=[ev]))
        self.hass.data["calendar"]=SimpleNamespace(get_entity=lambda eid:entity)
        target=(entity,object(),"google-id")
        tool=self.library.EditCalendarTool("calendar.test",True)
        turn=calendar_turn.set({})
        utterance=calendar_user_text.set("November 26-tól nevezd át a Test eseménysorozatot Új névre a naptárban!")
        try:
            with patch.object(self.library,"google_target",return_value=target), patch.object(
                    google_calendar,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated","scope":"following"}) as backend:
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args={"action":"update","scope":"following",
                    "calendar":"calendar.test","event_uid":"u","title":"Test","date":"2026-11-26","new_title":"Új"}),self.ctx)
                self.assertFalse(result.error,result.data)
                backend.assert_awaited_once()
                self.assertEqual(backend.call_args.args[3]["scope"],"following")
        finally:
            calendar_user_text.reset(utterance)
            calendar_turn.reset(turn)

    async def test_live_named_series_query_uses_full_window(self):
        from datetime import timedelta
        from _nabu_test_package.calendar_agenda import direct_agenda
        from unittest.mock import AsyncMock
        now = datetime(2026,12,1,16,28,tzinfo=TZ)
        first = datetime(2026,12,10,15,tzinfo=TZ)
        records = [{"summary":"Recall teszt","location":"Pomáz",
                    "start":(first+timedelta(days=7*i)).isoformat(),
                    "end":(first+timedelta(days=7*i,hours=1)).isoformat()} for i in range(8)]
        records.append({"summary":"Körmös","start":"2026-12-21T13:30:00+01:00",
                        "end":"2026-12-21T14:30:00+01:00"})
        read = AsyncMock(return_value={"calendar.test":{"events":records}})
        self.services.async_call = read
        with patch.object(self.library.dt_util,"now",return_value=now):
            result = await self.get_tools().tools[0].async_call(
                self.hass,SimpleNamespace(tool_args={"period":"upcoming","title":"Recall teszt"}),self.ctx)
            self.assertFalse(result.error,result.data)
            self.assertEqual(result.data["period"],"search")
            self.assertEqual(result.data["event_count"],8)
            self.assertEqual(datetime.fromisoformat(result.data["range_end"])-now,timedelta(days=365))
            text = await direct_agenda(self.hass,self.entry,SimpleNamespace(
                text="Mikor lesznek a Recall teszt események a naptárban, és mi a helyszínük?",context=None))
            self.assertIn("8 találat",text)
            self.assertIn("január 28.",text)
            self.assertIn("Pomáz",text)
            self.assertNotIn("Körmös",text)
            self.assertEqual(read.await_count,2)

    async def test_live_split_keeps_structured_scope_and_ignores_unapproved_rule(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        from _nabu_test_package import google_calendar
        now=datetime(2026,12,1,16,28,tzinfo=TZ)
        start=datetime(2026,12,24,15,tzinfo=TZ)
        event=SimpleNamespace(summary="Recall teszt",uid="u",recurrence_id="inst",rrule=None,
                              start=start,end=start.replace(hour=16))
        entity=SimpleNamespace(supported_features=3,async_get_events=AsyncMock(return_value=[event]))
        self.hass.data["calendar"]=SimpleNamespace(get_entity=lambda eid:entity)
        tool=self.library.EditCalendarTool("calendar.test",True)
        args={"action":"update","scope":"following","calendar":"calendar.test","event_uid":"u","title":"Recall teszt",
              "date":"2026-12-24","new_title":"Recall folytatás","new_start":"2026-12-24T11:00:00+01:00",
              "new_end":"2026-12-24T12:00:00+01:00","new_rrule":"FREQ=WEEKLY;COUNT=4;BYDAY=TH"}
        turn=calendar_turn.set({})
        utterance=calendar_user_text.set("December 24-től kezdve nevezd át a Recall teszt eseménysorozatot Recall folytatásra, és tedd át délelőtt 11 órára a naptárban!")
        try:
            with patch.object(self.library.dt_util,"now",return_value=now), patch.object(
                    self.library,"google_target",return_value=(entity,object(),"google-id")), patch.object(
                    google_calendar,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated","scope":"following"}) as backend:
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
                self.assertFalse(result.error,result.data)
                backend.assert_awaited_once()
                actual=backend.call_args.args[3]
                self.assertEqual(actual["scope"],"following")
                self.assertNotIn("new_rrule",actual)
                self.assertEqual(backend.call_args.args[4].hour,11)
                self.assertEqual(backend.call_args.args[5].hour,12)
        finally:
            calendar_user_text.reset(utterance)
            calendar_turn.reset(turn)


    async def test_beta9_january_multiple_calendars_and_adjacent_spillover(self):
        from _nabu_test_package.calendar_agenda import direct_agenda
        self.states.append(SimpleNamespace(entity_id="calendar.second", name="Másik", state="off", attributes={"supported_features":1}))
        self.hass.exposed.add("calendar.second")
        async def read(domain, service, data, **kwargs):
            self.services.calls.append((domain,service,data,kwargs))
            return {"calendar.test":{"events":[
                {"summary":"Decemberi próba","start":"2026-12-03T10:00:00+01:00","end":"2026-12-03T11:00:00+01:00"},
                {"summary":"Recall januári teszt","start":"2027-01-07T10:00:00+01:00","end":"2027-01-07T11:00:00+01:00"},
                {"summary":"Februári próba","start":"2027-02-01","end":"2027-02-02"}]},
                "calendar.second":{"events":[{"summary":"Vízóra","start":"2027-01-10","end":"2027-01-14"}]}}
        self.services.async_call=read
        now=datetime(2026,12,2,16,21,tzinfo=TZ)
        with patch.object(self.library.dt_util,"now",return_value=now):
            text=await direct_agenda(self.hass,self.entry,SimpleNamespace(text="Milyen programjaink vannak januárban?",context=None))
        self.assertIn("2027. január 7.",text)
        self.assertIn("január 13.",text)
        self.assertIn("Vízóra",text)
        self.assertNotIn("Decemberi próba",text)
        self.assertNotIn("Februári próba",text)
        sent=self.services.calls[-1][2]
        self.assertEqual(set(sent["entity_id"]),{"calendar.test","calendar.second"})
        self.assertEqual(sent["start_date_time"],"2027-01-01T00:00:00+01:00")
        self.assertEqual(sent["end_date_time"],"2027-02-01T00:00:00+01:00")

    async def test_beta9_named_single_event_fresh_search_and_empty_after_delete(self):
        from _nabu_test_package.calendar_agenda import direct_agenda
        from unittest.mock import AsyncMock
        read=AsyncMock(return_value={"calendar.test":{"events":[
            {"summary":"Próba","start":"2026-12-03T18:00:00+01:00","end":"2026-12-03T19:00:00+01:00"},
            {"summary":"Más esemény","start":"2026-12-03T17:00:00+01:00","end":"2026-12-03T18:00:00+01:00"}]}})
        self.services.async_call=read
        now=datetime(2026,12,2,16,22,tzinfo=TZ)
        with patch.object(self.library.dt_util,"now",return_value=now):
            result=await direct_agenda(self.hass,self.entry,SimpleNamespace(text="Mikor lesz a próba esemény?",context=None))
            self.assertIn("18:00",result)
            self.assertNotIn("Más esemény",result)
            read.return_value={"calendar.test":{"events":[]}}
            result=await direct_agenda(self.hass,self.entry,SimpleNamespace(text="Van még próba nevű esemény a naptárban?",context=None))
            self.assertIn("0 találat",result)
        self.assertEqual(read.await_count,2)

    async def test_qualified_named_query_defers_to_semantic_calendar_tool(self):
        from _nabu_test_package.calendar_agenda import direct_agenda
        from _nabu_test_package.calendar_guard import calendar_read_question
        from unittest.mock import AsyncMock
        title = "Családi ebéd"
        read = AsyncMock(return_value={"calendar.test":{"events":[
            {"summary":title,"start":"2026-12-20T16:00:00+01:00","end":"2026-12-20T16:30:00+01:00"}]}})
        self.services.async_call = read
        question = "Mikor lesz holnap a naptáramban a családi ebéd nevű esemény?"
        now = datetime(2026,12,19,11,0,tzinfo=TZ)
        with patch.object(self.library.dt_util,"now",return_value=now):
            self.assertTrue(calendar_read_question(question))
            self.assertIsNone(await direct_agenda(self.hass,self.entry,SimpleNamespace(text=question,context=None)))
            read.assert_not_awaited()
            # Simulate the correct semantic tool arguments, not an actual LLM.
            result = await self.get_tools().tools[0].async_call(
                self.hass, SimpleNamespace(tool_args={"period":"tomorrow","title":title}), self.ctx)
            self.assertFalse(result.error)
            self.assertEqual(result.data["event_count"],1)
            self.assertEqual(result.data["events"][0]["summary"],title)
            self.assertEqual(read.call_args.args[2]["start_date_time"],"2026-12-20T00:00:00+01:00")
        read.assert_awaited_once()

    async def test_beta9_bad_month_result_rejected_not_paraphrased(self):
        from _nabu_test_package.calendar_agenda import direct_agenda
        from unittest.mock import AsyncMock
        wrong=self.library.ToolResult(data={"period":"next","title_filter":None,"events":[],"event_count":0})
        with patch.object(self.library.QueryCalendarTool,"async_call",new_callable=AsyncMock,return_value=wrong):
            text=await direct_agenda(self.hass,self.entry,SimpleNamespace(text="Milyen programjaink vannak januárban?",context=None))
        self.assertEqual(text,"A naptárat most nem sikerült lekérdezni.")
    async def test_beta9_full_create_move_query_delete_roundtrip(self):
        from _nabu_test_package.calendar_agenda import direct_agenda
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        from unittest.mock import AsyncMock
        stored = {}
        now = datetime(2026,12,2,16,21,tzinfo=TZ)
        async def service(domain, action, payload, **kwargs):
            self.services.calls.append((domain,action,payload,kwargs))
            if action == "create_event":
                self.assertFalse(stored)
                stored["id"] = SimpleNamespace(uid="id",summary=payload["summary"],
                    start=datetime.fromisoformat(payload["start_date_time"]),
                    end=datetime.fromisoformat(payload["end_date_time"]),
                    recurrence_id=None,rrule=None,description=None,location=None)
            elif action == "get_events":
                return {"calendar.test":{"events":[{"summary":e.summary,"start":e.start.isoformat(),
                    "end":e.end.isoformat()} for e in stored.values()]}}
            else:
                self.fail("unexpected service")
        async def get_events(hass,start,end):
            return [e for e in stored.values() if e.start < end and e.end > start]
        async def update(uid,payload,recurrence_id=None):
            e=stored[uid]
            e.summary=payload["summary"]
            e.start=payload["dtstart"]
            e.end=payload["dtend"]
        async def delete(uid,recurrence_id=None):
            del stored[uid]
        entity=SimpleNamespace(supported_features=7,async_get_events=AsyncMock(side_effect=get_events),
            async_update_event=AsyncMock(side_effect=update),async_delete_event=AsyncMock(side_effect=delete))
        self.hass.data["calendar"]=SimpleNamespace(get_entity=lambda eid:entity)
        self.states[0].attributes["supported_features"]=7
        self.services.async_call=service
        async def turn(tool,args,text):
            state=calendar_turn.set({})
            utterance=calendar_user_text.set(text)
            try:
                return await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            finally:
                calendar_user_text.reset(utterance)
                calendar_turn.reset(state)
        with patch.object(self.library.dt_util,"now",return_value=now):
            tools=self.get_tools().tools
            created=await turn(tools[1],{"title":"Próba","date":"2026-12-03","start_hour":17,"duration_minutes":60},
                "Írd be a naptárba holnap délután 5 órára, hogy próba, egyórás időtartammal!")
            self.assertFalse(created.error,created.data)
            edit={"action":"update","calendar":"calendar.test","title":"Próba","date":"2026-12-03",
                "original_start":"17:00","new_start":"18:00"}
            moved=await turn(tools[2],edit,"Tedd át a holnapi próba eseményt este 6 órára!")
            self.assertFalse(moved.error,moved.data)
            self.assertEqual(stored["id"].start.hour,18)
            self.assertEqual(stored["id"].end.hour,19)
            text=await direct_agenda(self.hass,self.entry,SimpleNamespace(text="Mikor lesz a próba esemény?",context=None))
            self.assertIn("18:00 – 19:00",text)
            removed=await turn(tools[2],{"action":"delete","calendar":"calendar.test","title":"Próba","date":"2026-12-03"},
                "Töröld a holnapi próba eseményt!")
            self.assertFalse(removed.error,removed.data)
            text=await direct_agenda(self.hass,self.entry,SimpleNamespace(text="Van még próba nevű esemény a naptárban?",context=None))
            self.assertIn("0 találat",text)
            self.assertFalse(stored)
        entity.async_update_event.assert_awaited_once()
        entity.async_delete_event.assert_awaited_once()
        self.assertEqual(sum(call[1]=="create_event" for call in self.services.calls),1)


    def setup_auto_edit(self):
        """Two exposed calendars, one matching event, one empty by default."""
        from unittest.mock import AsyncMock
        now = datetime(2026, 12, 2, 16, tzinfo=TZ)
        start = datetime(2026, 12, 3, 10, tzinfo=TZ)
        event = SimpleNamespace(uid="event-one", summary="Próba", start=start,
            end=start.replace(hour=11), recurrence_id=None, rrule=None)
        self.states[0].attributes["supported_features"] = 7
        self.states.append(SimpleNamespace(entity_id="calendar.second", name="Másik", state="off", attributes={"supported_features":7}))
        self.hass.exposed.add("calendar.second")
        empty = SimpleNamespace(supported_features=7, async_get_events=AsyncMock(return_value=[]),
            async_update_event=AsyncMock(), async_delete_event=AsyncMock())
        match = SimpleNamespace(supported_features=7, async_get_events=AsyncMock(return_value=[event]),
            async_update_event=AsyncMock(), async_delete_event=AsyncMock())
        self.hass.data["calendar"] = SimpleNamespace(get_entity={"calendar.test":empty,"calendar.second":match}.get)
        return now,event,empty,match

    async def auto_edit_call(self, now, args, text="Töröld a holnapi Próba eseményt!", retry=None):
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        turn=calendar_turn.set({})
        utterance=calendar_user_text.set(text)
        tool=self.library.EditCalendarTool("calendar.test")
        try:
            with patch.object(self.library.dt_util,"now",return_value=now):
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
                if retry is not None:
                    second=await tool.async_call(self.hass,SimpleNamespace(tool_args=retry),self.ctx)
                    self.assertTrue(second.error,second.data)
                return result
        finally:
            calendar_user_text.reset(utterance)
            calendar_turn.reset(turn)

    async def test_pending_edit_reuses_verified_target_after_a_correction(self):
        from _nabu_test_package.calendar_mutation import calendar_turn
        now,event,_,target = self.setup_auto_edit()
        tool = self.library.EditCalendarTool("calendar.test")

        async def edit(args):
            token = calendar_turn.set({"conversation_id":"qa-edit"})
            try:
                with patch.object(self.library.dt_util,"now",return_value=now):
                    return await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            finally:
                calendar_turn.reset(token)

        pending = await edit({"mode":"stage","action":"update","calendar":"calendar.second",
                              "event_uid":event.uid,"observed_start":event.start.isoformat(),
                              "title":event.summary,"date":event.start.date().isoformat()})
        self.assertEqual(pending.data["missing"],["change"])
        target.async_update_event.assert_not_awaited()
        saved = await edit({"mode":"commit","draft_id":pending.data["draft_id"],"new_title":"QA új cím"})
        self.assertFalse(saved.error,saved.data)
        self.assertEqual(target.async_update_event.await_args.args[0],event.uid)
        self.assertEqual(target.async_update_event.await_args.args[1]["summary"],"QA új cím")

    async def test_engine_auto_delete_unique_other_calendar_and_blocks_second_write(self):
        now,event,empty,match=self.setup_auto_edit()
        args={"action":"delete","title":"Próba","date":"2026-12-03"}
        result=await self.auto_edit_call(now,args,retry={**args,"calendar":"calendar.second"})
        self.assertFalse(result.error,result.data)
        self.assertEqual(result.data["calendar"],"calendar.second")
        match.async_delete_event.assert_awaited_once_with(event.uid,recurrence_id=None)
        empty.async_delete_event.assert_not_awaited()
        self.assertEqual(empty.async_get_events.await_count,1)
        self.assertEqual(match.async_get_events.await_count,3)

    async def test_engine_resolves_short_followup_from_fresh_scoped_query(self):
        for sentence in ("Igen, amelyik tízkor van.", "Azt töröld, amelyik tízkor van.", "Igen, az elsőt."):
            with self.subTest(sentence=sentence):
                await self._delete_verified_calendar_followup(sentence)

    async def _delete_verified_calendar_followup(self, sentence):
        from unittest.mock import AsyncMock
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        now, event, empty, match = self.setup_auto_edit()
        other = SimpleNamespace(**{**vars(event), "uid": "event-two", "summary": "Másik program",
                                  "start": event.start.replace(hour=13), "end": event.end.replace(hour=14)})
        empty.async_get_events.return_value = [other]
        self.services.async_call = AsyncMock(return_value={
            "calendar.test": {"events": [{"summary": other.summary, "uid": other.uid,
                "start": other.start.isoformat(), "end": other.end.isoformat()}]},
            "calendar.second": {"events": [{"summary": event.summary, "uid": event.uid,
                "start": event.start.isoformat(), "end": event.end.isoformat()}]},
        })
        state = {"conversation_id": "agenda-clarification-" + sentence, "entry_id": "test"}
        day = event.start.date().isoformat()
        with patch.object(self.library.dt_util, "now", return_value=now):
            token = calendar_turn.set(dict(state))
            try:
                tool = self.library.QueryCalendarTool("calendar.test")
                found = await tool.async_call(self.hass, SimpleNamespace(tool_args={"period": "tomorrow"}), self.ctx)
                self.assertFalse(found.error, found.data)
            finally:
                calendar_turn.reset(token)
            tool = self.library.EditCalendarTool("calendar.test")
            args = {"action": "delete", "title": event.summary, "date": day,
                    "event_uid": event.uid, "observed_start": event.start.isoformat()}
            for conversation_id, succeeds in (("other-chat", False), (state["conversation_id"], True)):
                token = calendar_turn.set({**state, "conversation_id": conversation_id})
                utterance = calendar_user_text.set(sentence)
                try:
                    result = await tool.async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
                    self.assertEqual(result.error, not succeeds, result.data)
                finally:
                    calendar_user_text.reset(utterance)
                    calendar_turn.reset(token)
            match.async_delete_event.assert_awaited_once_with(event.uid, recurrence_id=None)
            empty.async_delete_event.assert_not_awaited()

    async def test_engine_auto_move_preserves_duration(self):
        now,event,empty,match=self.setup_auto_edit()
        result=await self.auto_edit_call(now,{"action":"update","title":"Próba","date":"2026-12-03","new_start":"15:00"},
            "Tedd át a holnapi Próba eseményt délután három órára!")
        self.assertFalse(result.error,result.data)
        self.assertEqual(result.data["start"],"2026-12-03T15:00:00+01:00")
        self.assertEqual(result.data["end"],"2026-12-03T16:00:00+01:00")
        match.async_update_event.assert_awaited_once()
        empty.async_update_event.assert_not_awaited()

    async def test_engine_ambiguous_calendars_block_retry(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"event-two"})]
        args={"action":"delete","title":"Próba","date":"2026-12-03"}
        result=await self.auto_edit_call(now,args,retry={**args,"calendar":"calendar.second"})
        self.assertTrue(result.error,result.data)
        match.async_delete_event.assert_not_awaited()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_observed_identity_disambiguates_across_calendars(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"event-two","start":event.start.replace(hour=12),"end":event.end.replace(hour=13)})]
        args={"action":"delete","title":"Próba","date":"2026-12-03","calendar":"calendar.second","event_uid":"event-one","observed_start":"2026-12-03T10:00:00+01:00"}
        result=await self.auto_edit_call(now,args,"Töröld a holnap 10 órakor kezdődő Próba eseményt!")
        self.assertFalse(result.error,result.data)
        match.async_delete_event.assert_awaited_once()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_invented_time_does_not_disambiguate(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"event-two","start":event.start.replace(hour=12),"end":event.end.replace(hour=13)})]
        args={"action":"delete","title":"Próba","date":"2026-12-03","original_start":"10:00"}
        result=await self.auto_edit_call(now,args)
        self.assertTrue(result.error,result.data)
        match.async_delete_event.assert_not_awaited()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_unavailable_or_failed_calendar_prevents_automatic_write(self):
        now,event,empty,match=self.setup_auto_edit()
        args={"action":"delete","title":"Próba","date":"2026-12-03"}
        self.states[0].state="unavailable"
        result=await self.auto_edit_call(now,args,retry={**args,"calendar":"calendar.second"})
        self.assertTrue(result.error,result.data)
        match.async_get_events.assert_not_awaited()
        self.states[0].state="off"
        empty.async_get_events.side_effect=RuntimeError("Calendar offline")
        result=await self.auto_edit_call(now,args,retry={**args,"calendar":"calendar.second"})
        self.assertTrue(result.error,result.data)
        match.async_delete_event.assert_not_awaited()

    async def test_engine_rechecks_selected_identity(self):
        now,event,empty,match=self.setup_auto_edit()
        match.async_get_events.side_effect=[[event],[SimpleNamespace(**{**vars(event),"uid":"replacement"})]]
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"2026-12-03"})
        self.assertTrue(result.error,result.data)
        self.assertIn("megváltozott",result.data["error"])
        match.async_delete_event.assert_not_awaited()

    async def test_engine_no_automatic_write_when_title_not_in_utterance(self):
        now,event,empty,match=self.setup_auto_edit()
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"2026-12-03"},"Töröld a holnapi másik eseményt!")
        self.assertTrue(result.error,result.data)
        match.async_get_events.assert_not_awaited()
        match.async_delete_event.assert_not_awaited()

    async def test_engine_read_only_target_not_bypassed(self):
        now,event,empty,match=self.setup_auto_edit()
        match.supported_features=0
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"2026-12-03"})
        self.assertTrue(result.error,result.data)
        match.async_delete_event.assert_not_awaited()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_unexposed_calendar_not_searched(self):
        now,event,empty,match=self.setup_auto_edit()
        self.hass.exposed.clear()
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"2026-12-03"})
        self.assertTrue(result.error,result.data)
        match.async_get_events.assert_not_awaited()
        match.async_delete_event.assert_not_awaited()

    async def test_engine_read_and_control_permissions_enforced(self):
        from unittest.mock import AsyncMock
        now,event,empty,match=self.setup_auto_edit()
        module=ModuleType("homeassistant.auth.permissions.const")
        module.POLICY_CONTROL="control"
        module.POLICY_READ="read"
        self.ctx.context=SimpleNamespace(user_id="fictional-user")
        for denied in (("calendar.test","read"),("calendar.second","control")):
            self.hass.auth=SimpleNamespace(async_get_user=AsyncMock(return_value=SimpleNamespace(
                permissions=SimpleNamespace(check_entity=lambda eid,policy:(eid,policy)!=denied))))
            with patch.dict(sys.modules,{module.__name__:module}):
                result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"2026-12-03"})
                self.assertTrue(result.error,result.data)
            match.async_delete_event.assert_not_awaited()

    async def test_engine_opt_in_google_create_and_no_native_duplicate(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package import calendar_engine
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        now=datetime(2026,12,2,16,tzinfo=TZ)
        tool=self.library.CreateCalendarTool("calendar.test",True)
        args={"title":"Próba","date":"2026-12-03","start_hour":17,"duration_minutes":60}
        turn=calendar_turn.set({})
        utterance=calendar_user_text.set("Írd be holnap 17 órára a Próba eseményt a naptárba!")
        try:
            with patch.object(self.library.dt_util,"now",return_value=now), patch.object(self.library,"google_target",return_value=(object(),object(),"g")), patch.object(calendar_engine,"create_google_event",new_callable=AsyncMock,return_value={"status":"created","provider":"google"}) as backend:
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
                self.assertFalse(result.error,result.data)
                self.assertEqual(result.data["provider"],"google")
                backend.assert_awaited_once()
                self.assertEqual(backend.call_args.args[3].hour,17)
                self.assertEqual(backend.call_args.args[4].hour,18)
                self.assertEqual(self.services.calls,[])
        finally:
            calendar_user_text.reset(utterance)
            calendar_turn.reset(turn)

if __name__ == "__main__":
    unittest.main()
