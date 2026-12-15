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


    async def test_creation_validation_does_not_consume_write_slot(self):
        from _nabu_test_package.calendar_mutation import calendar_turn
        token = calendar_turn.set({})
        try:
            tool = self.get_tools().tools[1]
            args = {"title":"Synthetic","date":"2026-11-27"}
            bad = await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            self.assertTrue(bad.error)
            good = await tool.async_call(self.hass,SimpleNamespace(tool_args={**args,"start_hour":10}),self.ctx)
            self.assertFalse(good.error)
            blocked = await tool.async_call(self.hass,SimpleNamespace(tool_args={**args,"start_hour":11}),self.ctx)
            self.assertTrue(blocked.error)
            self.assertEqual(len(self.services.calls),1)
        finally:
            calendar_turn.reset(token)

    async def test_date_only_query_normalized(self):
        tool = self.get_tools().tools[0]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={"date":"2026-11-28"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual(result.data["period"], "day")
        self.assertEqual(result.data["event_count"], 1)

    async def test_live_mixed_request_date_alias_matches_canonical_period(self):
        tool = self.get_tools().tools[0]
        for alias in ("today", "tomorrow"):
            canonical = await tool.async_call(self.hass, SimpleNamespace(tool_args={"period":alias}), self.ctx)
            self.assertFalse(canonical.error)
            expected = self.services.calls[-1][2]
            for args in ({"date":alias}, {"period":"day","date":alias}, {"date":alias.upper()}):
                with self.subTest(args=args):
                    before = len(self.services.calls)
                    result = await tool.async_call(self.hass, SimpleNamespace(tool_args=args), self.ctx)
                    self.assertFalse(result.error)
                    self.assertEqual(result.data, canonical.data)
                    self.assertEqual(self.services.calls[-1][2], expected)
                    self.assertEqual(len(self.services.calls), before+1)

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
                "period": "day", "date": "pénteken"}), self.ctx)
        self.assertFalse(result.error)
        self.assertEqual([v["summary"] for v in result.data["events"]],
                         ["Friday concert", "Friday family"])
        self.assertEqual(result.data["event_count"], 2)
        self.assertTrue(self.services.calls[-1][2]["start_date_time"].startswith("2026-11-27T00:00"))

    async def test_create_correct_friday_interval(self):
        tool = self.get_tools().tools[1]
        result = await tool.async_call(self.hass, SimpleNamespace(tool_args={
            "title": "Synthetic event", "date": "pénteken",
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
        args={"title":"Test","date":"2026-12-10","all_day":True,"last_day_inclusive":"2026-12-12"}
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
            "title": "Synthetic", "date": "holnap", "start_hour": 9,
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
        args={"title":"Vivi névnap","date":"holnap","all_day":True}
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
        self.assertEqual(entity.async_get_events.await_count,2)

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
        args={"title":"Test","date":"holnap","all_day":True}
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
                    self.hass,SimpleNamespace(tool_args={"title":"Test","date":"2026-11-26","all_day":True}),self.ctx)
                self.assertTrue(result.error)
                entity.async_get_events.assert_not_awaited()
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
                    "calendar":"calendar.test","title":"Test","date":"2026-11-26","new_title":"Új"}),self.ctx)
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

    async def test_live_split_ignores_model_count_and_corrects_scope(self):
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
        args={"action":"update","scope":"single","calendar":"calendar.test","title":"Recall teszt",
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
            created=await turn(tools[1],{"title":"Próba","date":"holnap","start_hour":17,"duration_minutes":60},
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

    async def test_engine_auto_delete_unique_other_calendar_and_blocks_second_write(self):
        now,event,empty,match=self.setup_auto_edit()
        args={"action":"delete","title":"Próba","date":"holnapi"}
        result=await self.auto_edit_call(now,args,retry={**args,"calendar":"calendar.second"})
        self.assertFalse(result.error,result.data)
        self.assertEqual(result.data["calendar"],"calendar.second")
        match.async_delete_event.assert_awaited_once_with(event.uid,recurrence_id=None)
        empty.async_delete_event.assert_not_awaited()
        self.assertEqual(empty.async_get_events.await_count,1)
        self.assertEqual(match.async_get_events.await_count,2)

    async def test_engine_auto_move_preserves_duration(self):
        now,event,empty,match=self.setup_auto_edit()
        result=await self.auto_edit_call(now,{"action":"update","title":"Próba","date":"holnap","new_start":"15:00"},
            "Tedd át a holnapi Próba eseményt délután három órára!")
        self.assertFalse(result.error,result.data)
        self.assertEqual(result.data["start"],"2026-12-03T15:00:00+01:00")
        self.assertEqual(result.data["end"],"2026-12-03T16:00:00+01:00")
        match.async_update_event.assert_awaited_once()
        empty.async_update_event.assert_not_awaited()

    async def test_engine_ambiguous_calendars_block_retry(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"event-two"})]
        args={"action":"delete","title":"Próba","date":"holnap"}
        result=await self.auto_edit_call(now,args,retry={**args,"calendar":"calendar.second"})
        self.assertTrue(result.error,result.data)
        match.async_delete_event.assert_not_awaited()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_explicit_time_disambiguates_across_calendars(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"event-two","start":event.start.replace(hour=12),"end":event.end.replace(hour=13)})]
        args={"action":"delete","title":"Próba","date":"holnap","original_start":"10:00"}
        result=await self.auto_edit_call(now,args,"Töröld a holnap 10 órakor kezdődő Próba eseményt!")
        self.assertFalse(result.error,result.data)
        match.async_delete_event.assert_awaited_once()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_invented_time_does_not_disambiguate(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"event-two","start":event.start.replace(hour=12),"end":event.end.replace(hour=13)})]
        args={"action":"delete","title":"Próba","date":"holnap","original_start":"10:00"}
        result=await self.auto_edit_call(now,args)
        self.assertTrue(result.error,result.data)
        match.async_delete_event.assert_not_awaited()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_unavailable_or_failed_calendar_prevents_automatic_write(self):
        now,event,empty,match=self.setup_auto_edit()
        args={"action":"delete","title":"Próba","date":"holnap"}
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
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"holnap"})
        self.assertTrue(result.error,result.data)
        self.assertIn("megváltozott",result.data["error"])
        match.async_delete_event.assert_not_awaited()

    async def test_engine_no_automatic_write_when_title_not_in_utterance(self):
        now,event,empty,match=self.setup_auto_edit()
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"holnap"},"Töröld a holnapi másik eseményt!")
        self.assertTrue(result.error,result.data)
        match.async_get_events.assert_not_awaited()
        match.async_delete_event.assert_not_awaited()

    async def test_engine_read_only_target_not_bypassed(self):
        now,event,empty,match=self.setup_auto_edit()
        match.supported_features=0
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"holnap"})
        self.assertTrue(result.error,result.data)
        match.async_delete_event.assert_not_awaited()
        empty.async_delete_event.assert_not_awaited()

    async def test_engine_unexposed_calendar_not_searched(self):
        now,event,empty,match=self.setup_auto_edit()
        self.hass.exposed.clear()
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"holnap"})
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
                result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"holnap"})
                self.assertTrue(result.error,result.data)
            match.async_delete_event.assert_not_awaited()

    async def test_engine_opt_in_google_create_and_no_native_duplicate(self):
        from unittest.mock import AsyncMock
        from _nabu_test_package import calendar_engine
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        now=datetime(2026,12,2,16,tzinfo=TZ)
        tool=self.library.CreateCalendarTool("calendar.test",True)
        args={"title":"Próba","date":"holnap","start_hour":17,"duration_minutes":60}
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

    async def test_creation_location_default_and_explicit_calendar(self):
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        from unittest.mock import AsyncMock
        self.add_calendar("calendar.other", "Other")
        tool = self.get_tools().tools[1]
        args = {"title":"Place test","date":"holnap","start_hour":10,"duration_minutes":30,"location":"Test station"}
        self.assertIn("location", tool.parameters.fields)
        for text, extra, target in (
            ("Hozz létre egy Place test eseményt a naptárban", {}, "calendar.test"),
            ("Hozz létre egy Place test eseményt az Other naptárban", {"calendar":"Other"}, "calendar.other"),
        ):
            stored = {}
            async def service(domain, action, data, **kwargs):
                if action == "create_event":
                    stored.update(data)
                    return None
                return {target: {"events":[{"summary":stored["summary"],"location":stored["location"],
                    "start":stored["start_date_time"],"end":stored["end_date_time"]}]}}
            self.services.async_call = AsyncMock(side_effect=service)
            turn, utterance = calendar_turn.set({}), calendar_user_text.set(text)
            try:
                result = await tool.async_call(self.hass, SimpleNamespace(tool_args={**args, **extra}), self.ctx)
                self.assertFalse(result.error, result.data)
                self.assertEqual(stored["entity_id"],target)
                self.assertEqual(stored["location"],args["location"])
                self.assertTrue(result.data["location_verified"])
                self.assertEqual([c.args[1] for c in self.services.async_call.call_args_list],["create_event","get_events"])
            finally:
                calendar_user_text.reset(utterance)
                calendar_turn.reset(turn)

    async def test_unmentioned_nondefault_calendar_rejected_before_write(self):
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        self.add_calendar("calendar.other", "Other")
        turn = calendar_turn.set({})
        utterance = calendar_user_text.set("Hozz létre a naptárban holnap egy Place test eseményt!")
        try:
            tool = self.get_tools().tools[1]
            args = {"title":"Place test","date":"holnap","start_hour":10}
            wrong = await tool.async_call(self.hass,SimpleNamespace(tool_args={**args,"calendar":"Other"}),self.ctx)
            self.assertTrue(wrong.error)
            self.assertEqual(self.services.calls, [])
            good = await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            self.assertFalse(good.error,good.data)
            self.assertEqual(self.services.calls[0][2]["entity_id"],"calendar.test")
        finally:
            calendar_user_text.reset(utterance)
            calendar_turn.reset(turn)

    async def test_native_location_missing_in_readback_blocks_retry(self):
        from _nabu_test_package.calendar_mutation import calendar_turn
        from unittest.mock import AsyncMock
        args = {"title":"Place test","date":"holnap","start_hour":10,"location":"Test station"}
        self.services.async_call=AsyncMock(side_effect=[None,{"calendar.test":{"events":[]}}])
        token=calendar_turn.set({})
        try:
            tool=self.get_tools().tools[1]
            result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            self.assertTrue(result.error)
            self.assertIn("helyszín mentése nem igazolt",result.data["error"])
            second=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            self.assertTrue(second.error)
            self.assertEqual(self.services.async_call.await_count,2)
        finally:
            calendar_turn.reset(token)

    async def test_google_create_tool_passes_location(self):
        from _nabu_test_package import calendar_engine
        from unittest.mock import AsyncMock
        tool = self.library.CreateCalendarTool("calendar.test", True)
        args={"title":"Place test","date":"holnap","start_hour":10,"location":"Test station"}
        with patch.object(self.library,"google_target",return_value=(object(),object(),"g")), patch.object(calendar_engine,"create_google_event",new_callable=AsyncMock,return_value={"status":"created","provider":"google","location_verified":True}) as backend:
            result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
            self.assertFalse(result.error,result.data)
            self.assertEqual(backend.call_args.kwargs["location"],args["location"])
            self.assertEqual(result.data["location"],args["location"])
            self.assertEqual(self.services.calls,[])

    async def test_reminder_intent_never_creates_calendar_event(self):
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        for request in ("EmlékeztesdTesztet, hogy húsz perc múlva érjen a pályaudvarra!",
                        "Emlékeztesd Tesztet, hogy húsz perc múlva érjen a pályaudvarra!"):
            turn=calendar_turn.set({})
            utterance=calendar_user_text.set(request)
            try:
                tool=self.get_tools().tools[1]
                result=await tool.async_call(self.hass,SimpleNamespace(tool_args={"title":"Test","date":"holnap","start_hour":10}),self.ctx)
                self.assertTrue(result.error,result.data)
                self.assertIn("emlékeztető kérés",result.data["error"])
                self.assertEqual(self.services.calls,[])
            finally:
                calendar_user_text.reset(utterance)
                calendar_turn.reset(turn)


    async def test_hu_calendar_request_grounding_corpus(self):
        import json
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        cases=json.loads((ROOT.parents[1]/"qa/hungarian_calendar_writes.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"], args=case["args"]):
                self.services.calls.clear()
                args={k:v for k,v in case["args"].items() if v is not None}
                if case["op"]=="edit":
                    now,event,empty,match=self.setup_auto_edit()
                    try:
                        result=await self.auto_edit_call(now,args,case["text"])
                        self.assertEqual(not result.error,case["expected"],result.data)
                        match.async_delete_event.assert_not_awaited()
                        match.async_update_event.assert_not_awaited()
                    finally:
                        self.states=self.states[:1]
                        self.hass.exposed.clear()
                        self.hass.data.clear()
                        self.states[0].attributes["supported_features"]=1
                    continue
                turn=calendar_turn.set({})
                utterance=calendar_user_text.set(case["text"])
                try:
                    tool=self.get_tools().tools[1]
                    result=await tool.async_call(self.hass,SimpleNamespace(tool_args=args),self.ctx)
                    self.assertEqual(not result.error,case["expected"],result.data)
                    writes=[c for c in self.services.calls if c[1]=="create_event"]
                    self.assertEqual(len(writes),int(case["expected"]))
                    if case["expected"]:
                        self.assertEqual(writes[0][2]["entity_id"],"calendar.test")
                finally:
                    calendar_user_text.reset(utterance)
                    calendar_turn.reset(turn)



    async def test_hu_calendar_second_boundary_corpus(self):
        import json
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        self.states[0].name="Család"
        self.add_calendar("calendar.other","Egyéb")
        cases=json.loads((ROOT.parents[1]/"qa/hungarian_calendar_boundary.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"], args=case["args"]):
                self.services.calls.clear()
                turn=calendar_turn.set({})
                utterance=calendar_user_text.set(case["text"])
                try:
                    tool=self.get_tools().tools[1]
                    result=await tool.async_call(self.hass,SimpleNamespace(tool_args=case["args"]),self.ctx)
                    self.assertEqual(not result.error,case["expected"],result.data)
                    writes=[c for c in self.services.calls if c[1]=="create_event"]
                    self.assertEqual(len(writes),int(case["expected"]))
                    if case["expected"]:
                        self.assertEqual(writes[0][2]["entity_id"],case["target"])
                finally:
                    calendar_user_text.reset(utterance)
                    calendar_turn.reset(turn)



    async def test_hu_edit_original_and_destination_time_grounding(self):
        for phrase,args,expected in (
            ("Tedd át a holnapi Próba eseményt délután három órára!",{"new_start":"15:00"},True),
            ("Tedd át a holnapi Próba eseményt délután három órára!",{"new_start":"16:00"},False),
            ("Tedd át a holnapi Próba eseményt holnaputánra!",{"new_start":"2026-12-05T10:00:00+01:00"},False),
            ("Tedd át a holnapi Próba eseményt holnaputánra!",{"new_start":"2026-12-04T10:00:00+01:00"},True),
            ("Töröld a holnapi 11 órakor kezdődő Próba eseményt!",{},False),
            ("Töröld a holnapi délelőtt tíz órakor kezdődő Próba eseményt!",{},True),
            ("Töröld a holnapi tíz órakor kezdődő Próba eseményt!",{"original_start":"11:00"},False),
            ("Nevezd át a holnapi Próba eseményt Tesztre!",{"new_title":"Teszt","new_start":"15:00"},False),
        ):
            with self.subTest(phrase=phrase,args=args):
                now,event,empty,match=self.setup_auto_edit()
                try:
                    action="delete" if phrase.startswith("Töröld") else "update"
                    values={"action":action,"title":"Próba","date":"holnap","calendar":"calendar.second",**args}
                    result=await self.auto_edit_call(now,values,phrase)
                    self.assertEqual(not result.error,expected,result.data)
                    self.assertEqual(match.async_delete_event.await_count+match.async_update_event.await_count,int(expected))
                    empty.async_delete_event.assert_not_awaited()
                    empty.async_update_event.assert_not_awaited()
                finally:
                    self.states=self.states[:1]
                    self.hass.exposed.clear()
                    self.hass.data.clear()
                    self.states[0].attributes["supported_features"]=1

    async def test_hu_spoken_original_time_disambiguates_without_invented_model_time(self):
        now,event,empty,match=self.setup_auto_edit()
        later=SimpleNamespace(**{**vars(event),"uid":"event-two","start":event.start.replace(hour=12),"end":event.end.replace(hour=13)})
        match.async_get_events.return_value=[event,later]
        result=await self.auto_edit_call(now,{"action":"delete","title":"Próba","date":"holnap","calendar":"calendar.second"},
            "Töröld a holnapi délelőtt tíz órakor kezdődő Próba eseményt!")
        self.assertFalse(result.error,result.data)
        match.async_delete_event.assert_awaited_once_with(event.uid,recurrence_id=None)

    async def test_hu_named_edit_calendar_not_overridden_by_model(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"default-copy"})]
        args={"action":"delete","title":"Próba","date":"holnap"}
        result=await self.auto_edit_call(now,{**args,"calendar":"calendar.test"},
            "Töröld a holnapi Próba eseményt a Másik naptárból!")
        self.assertTrue(result.error,result.data)
        empty.async_delete_event.assert_not_awaited()
        match.async_delete_event.assert_not_awaited()
        result=await self.auto_edit_call(now,args,"Töröld a holnapi Próba eseményt a Másik naptárból!")
        self.assertFalse(result.error,result.data)
        match.async_delete_event.assert_awaited_once_with(event.uid,recurrence_id=None)
        empty.async_delete_event.assert_not_awaited()



    async def test_hu_calendar_duration_and_recurrence_corpus(self):
        import json
        from unittest.mock import AsyncMock, Mock
        from _nabu_test_package.calendar_mutation import calendar_turn, calendar_user_text
        cases=[]
        for filename in ("hungarian_calendar_duration_recurrence.json","hungarian_calendar_duration_boundary.json"):
            cases.extend(json.loads((ROOT.parents[1]/"qa"/filename).read_text(encoding="utf-8"))["cases"])
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"], args=case["args"]):
                self.services.calls.clear()
                if case["kind"]=="edit":
                    now,event,empty,match=self.setup_auto_edit()
                    try:
                        result=await self.auto_edit_call(now,case["args"],case["text"])
                        self.assertEqual(not result.error,case["expected"],result.data)
                        self.assertEqual(match.async_update_event.await_count,int(case["expected"]))
                        empty.async_update_event.assert_not_awaited()
                        if case["expected"]:
                            actual=match.async_update_event.await_args.args[1]
                            self.assertEqual((actual["dtend"]-actual["dtstart"]).total_seconds()/60,case["expected_minutes"])
                    finally:
                        self.states=self.states[:1]
                        self.hass.exposed.clear()
                        self.hass.data.clear()
                        self.states[0].attributes["supported_features"]=1
                    continue
                turn=calendar_turn.set({})
                utterance=calendar_user_text.set(case["text"])
                try:
                    if case["kind"]=="recurrence":
                        entity=SimpleNamespace(async_create_event=AsyncMock(),async_set_context=Mock(),supported_features=3)
                        self.hass.data["calendar"]=SimpleNamespace(get_entity=lambda eid:entity)
                        tool=self.library.CreateCalendarTool("calendar.test",True)
                        with patch.object(self.library,"google_target",return_value=(entity,object(),"google-id")):
                            result=await tool.async_call(self.hass,SimpleNamespace(tool_args=case["args"]),self.ctx)
                        self.assertEqual(not result.error,case["expected"],result.data)
                        self.assertEqual(entity.async_create_event.await_count,int(case["expected"]))
                        if case["expected"]:
                            actual=entity.async_create_event.await_args.kwargs
                            self.assertEqual(actual["rrule"],case["args"]["rrule"])
                            self.assertEqual((actual["dtend"]-actual["dtstart"]).total_seconds()/60,case["expected_minutes"])
                        self.assertFalse(self.services.calls)
                    else:
                        tool=self.get_tools().tools[1]
                        result=await tool.async_call(self.hass,SimpleNamespace(tool_args=case["args"]),self.ctx)
                        self.assertEqual(not result.error,case["expected"],result.data)
                        writes=[c for c in self.services.calls if c[1]=="create_event"]
                        self.assertEqual(len(writes),int(case["expected"]))
                        if case["expected"]:
                            actual=writes[0][2]
                            start=datetime.fromisoformat(actual["start_date_time"])
                            end=datetime.fromisoformat(actual["end_date_time"])
                            self.assertEqual((end-start).total_seconds()/60,case["expected_minutes"])
                finally:
                    self.hass.data.clear()
                    calendar_user_text.reset(utterance)
                    calendar_turn.reset(turn)



    async def test_hu_calendar_original_and_new_constraints_cross_regression(self):
        import json
        cases=json.loads((ROOT.parents[1]/"qa/hungarian_calendar_original_new.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"], args=case["args"]):
                now,event,empty,match=self.setup_auto_edit()
                try:
                    result=await self.auto_edit_call(now,case["args"],case["text"])
                    self.assertEqual(not result.error,case["expected"],result.data)
                    self.assertEqual(match.async_delete_event.await_count+match.async_update_event.await_count,int(case["expected"]))
                    empty.async_delete_event.assert_not_awaited()
                    empty.async_update_event.assert_not_awaited()
                    if case["expected"] and case["args"]["action"]=="update":
                        payload=match.async_update_event.await_args.args[1]
                        self.assertEqual((payload["dtend"]-payload["dtstart"]).total_seconds()/60,case["expected_minutes"])
                        if "new_start" in case["args"]:
                            self.assertEqual(payload["dtstart"].strftime("%H:%M"),case["args"]["new_start"])
                        if "new_title" in case["args"]:
                            self.assertEqual(payload["summary"],case["args"]["new_title"])
                finally:
                    self.states=self.states[:1]
                    self.hass.exposed.clear()
                    self.hass.data.clear()
                    self.states[0].attributes["supported_features"]=1



    async def test_hu_original_duration_disambiguates_same_title_across_calendars(self):
        now,event,empty,match=self.setup_auto_edit()
        second=SimpleNamespace(**{**vars(event),"uid":"long-event","end":event.end.replace(hour=12)})
        empty.async_get_events.return_value=[second]
        result=await self.auto_edit_call(now,
            {"action":"update","title":"Próba","date":"holnap","new_start":"15:00"},
            "Tedd át a holnapi egy órás Próba eseményt délután háromra!")
        self.assertFalse(result.error,result.data)
        self.assertEqual(result.data["calendar"],"calendar.second")
        self.assertEqual(result.data["end"],"2026-12-03T16:00:00+01:00")
        match.async_update_event.assert_awaited_once()
        empty.async_update_event.assert_not_awaited()

    async def test_hu_original_range_does_not_authorize_ambiguous_delete(self):
        now,event,empty,match=self.setup_auto_edit()
        empty.async_get_events.return_value=[SimpleNamespace(**{**vars(event),"uid":"same-time"})]
        args={"action":"delete","title":"Próba","date":"holnap"}
        result=await self.auto_edit_call(now,args,
            "Töröld a holnapi 10:00-tól 11:00-ig tartó Próba eseményt!",
            retry={**args,"calendar":"calendar.second"})
        self.assertTrue(result.error,result.data)
        empty.async_delete_event.assert_not_awaited()
        match.async_delete_event.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
