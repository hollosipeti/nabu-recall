"""Offline regression tests for the post-ALFA calendar extension."""
import importlib
import pathlib
import sys
import types
import unittest
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock, patch

# Avoid importing the HA integration entry point; no HA or Google credentials.
ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = "recall_calendar_qa"
pkg = types.ModuleType(PACKAGE)
pkg.__path__ = [str(ROOT / "custom_components" / "nabu_recall")]
sys.modules[PACKAGE] = pkg
agenda = importlib.import_module(PACKAGE + ".calendar_agenda")
mutation = importlib.import_module(PACKAGE + ".calendar_mutation")
google = importlib.import_module(PACKAGE + ".google_calendar")
logic = importlib.import_module(PACKAGE + ".calendar_logic")

TZ = ZoneInfo("Europe/Budapest")
NOW = datetime(2026, 12, 1, 8, 0, tzinfo=TZ)

class CalendarTests(unittest.TestCase):
    def test_relative_windows(self):
        for question, last in [
            ("Mi van a következő két hétben?", "2026-12-14"),
            ("Mi van a következő három hétben?", "2026-12-21"),
            ("Mi van a következő tíz napban?", "2026-12-10"),
            ("Mi van a naptárban a következő két hétben?", "2026-12-14"),
        ]:
            with self.subTest(question=question):
                self.assertEqual(agenda.agenda_args(question, NOW),
                    {"period": "range", "start_date": "2026-12-01", "last_day_inclusive": last})
    def test_rollover(self):
        now = NOW.replace(month=12, day=28)
        self.assertEqual(agenda.agenda_args("Mi van a következő két hétben?", now)["last_day_inclusive"], "2027-01-10")
    def test_existing_agenda(self):
        self.assertEqual(agenda.agenda_args("Mi van mára?", NOW), {"period": "today"})
        self.assertEqual(agenda.agenda_args("Mi van a naptárban holnap?", NOW), {"period": "tomorrow"})
        self.assertEqual(agenda.agenda_args("Mi van a naptárban a jövő héten?", NOW), {"period": "next_week"})
    def test_non_calendar(self):
        for q in ["Mi lesz holnap?", "Milyen idő lesz a következő két hétben?", "Kapcsold le a lámpát!", "Töröld a következő két hét eseményeit!"]:
            self.assertIsNone(agenda.agenda_args(q, NOW))
    def test_half_open_range(self):
        start, end = logic.query_window("range", NOW, start_date="2026-12-01", end_date="2026-12-15")
        self.assertEqual((end.date()-start.date()).days, 14)
    def test_all_day_display(self):
        event = logic.present_event({"summary":"Test","start":"2026-12-01","end":"2026-12-06"})
        self.assertEqual(event["last_day_inclusive"], "2026-12-05")

def fixture():
    event = types.SimpleNamespace(uid="uid@example", summary="Test", start=NOW,
        end=NOW+timedelta(hours=1), recurrence_id=None, rrule=None)
    item = {"id":"google-id","iCalUID":event.uid,"etag":'"v1"',"summary":event.summary,
        "start":{"dateTime":event.start.isoformat()},"end":{"dateTime":event.end.isoformat()}}
    return event, item

class GoogleTests(unittest.TestCase):
    def test_disabled_no_ha_access(self):
        self.assertIsNone(google.google_target(None, "calendar.test", False))
    def test_exact_identity(self):
        e, item = fixture()
        self.assertEqual(google.match_google_event([item], e)["id"], "google-id")
    def test_ambiguous_stale_cancelled_locked_recurring(self):
        e, item = fixture()
        for items in [[item,item], [], [{**item,"summary":"Changed"}],
            [{**item,"status":"cancelled"}],[{**item,"locked":True}],
            [{**item,"recurringEventId":"series"}],[{**item,"etag":""}]]:
            with self.subTest(items=items), self.assertRaises(ValueError):
                google.match_google_event(items,e)
    def test_patch_only_requested_fields(self):
        e,_ = fixture()
        self.assertEqual(google.patch_body({"new_title":"New"},e.start,e.end,"New",TZ),{"summary":"New"})
        self.assertEqual(google.patch_body({"new_location":"Pomaz"},e.start,e.end,e.summary,TZ),{"location":"Pomaz"})
        self.assertEqual(set(google.patch_body({"new_end":"x"},e.start,e.end,e.summary,TZ)),{"end"})
        self.assertEqual(set(google.patch_body({"new_start":"x"},e.start,e.end,e.summary,TZ)),{"start","end"})
    def test_all_day_patch(self):
        body=google.patch_body({"new_start":"x"},date(2026,12,2),date(2026,12,4),"Test",TZ)
        self.assertEqual(body,{"start":{"date":"2026-12-02"},"end":{"date":"2026-12-04"}})

class MutationTests(unittest.IsolatedAsyncioTestCase):
    async def test_move_preserves_duration(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        new_start=NOW+timedelta(days=1)
        with patch.object(google,"patch_google_event",new_callable=AsyncMock) as backend:
            await mutation.edit_event(None,entity,{"action":"update","title":"Test","date":"2026-12-01","new_start":new_start.isoformat()},NOW,google=object())
            self.assertEqual(backend.call_args.args[4],new_start)
            self.assertEqual(backend.call_args.args[5],new_start+timedelta(hours=1))
    async def test_ambiguous_no_write(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e,e]))
        with patch.object(google,"patch_google_event",new_callable=AsyncMock) as backend:
            with self.assertRaises(ValueError):
                await mutation.edit_event(None,entity,{"action":"update","title":"Test","date":"2026-12-01","new_title":"New"},NOW,google=object())
            backend.assert_not_awaited()
    async def test_model_invented_original_start_rejected(self):
        e,_=fixture()
        later=types.SimpleNamespace(**vars(e))
        later.uid="other"
        later.start=e.start+timedelta(hours=7)
        later.end=e.end+timedelta(hours=7)
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e,later]))
        args={"action":"update","title":"Test","date":"2026-12-01",
              "original_start":later.start.isoformat(),"new_title":"New"}
        token=mutation.calendar_user_text.set("Nevezd át a december 1-i Test eseményt New névre!")
        try:
            with patch.object(google,"patch_google_event",new_callable=AsyncMock) as backend:
                with self.assertRaises(ValueError):
                    await mutation.edit_event(None,entity,args,NOW,google=object())
                backend.assert_not_awaited()
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_explicit_original_start_allowed(self):
        e,_=fixture()
        later=types.SimpleNamespace(**vars(e))
        later.uid="other"
        later.start=e.start+timedelta(hours=7)
        later.end=e.end+timedelta(hours=7)
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e,later]))
        args={"action":"update","title":"Test","date":"2026-12-01",
              "original_start":later.start.isoformat(),"new_title":"New"}
        token=mutation.calendar_user_text.set("A délután 3 órakor kezdődő Test eseményt nevezd át New névre!")
        try:
            with patch.object(google,"patch_google_event",new_callable=AsyncMock) as backend:
                await mutation.edit_event(None,entity,args,NOW,google=object())
                self.assertIs(backend.call_args.args[2],later)
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_all_day_move_ignores_invented_end(self):
        e,_=fixture()
        e.start=date(2026,12,10)
        e.end=date(2026,12,13)
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        token=mutation.calendar_user_text.set("Tedd át a december 10-én kezdődő Test eseményt december 15-re!")
        try:
            with patch.object(google,"patch_google_event",new_callable=AsyncMock) as backend:
                await mutation.edit_event(None,entity,{"action":"update","title":"Test","date":"2026-12-10",
                    "new_start":"2026-12-15","new_end":"2026-12-16"},NOW,google=object())
                self.assertEqual(backend.call_args.args[5],date(2026,12,18))
                self.assertNotIn("new_end",backend.call_args.args[3])
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_explicit_duration_change_allowed(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        start=NOW+timedelta(days=1)
        end=start+timedelta(hours=2)
        token=mutation.calendar_user_text.set("Tedd át holnapra a Test eseményt, és az időtartam legyen két óra!")
        try:
            with patch.object(google,"patch_google_event",new_callable=AsyncMock) as backend:
                await mutation.edit_event(None,entity,{"action":"update","title":"Test","date":"2026-12-01",
                    "new_start":start.isoformat(),"new_end":end.isoformat()},NOW,google=object())
                self.assertEqual(backend.call_args.args[5],end)
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_existing_delete(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]),async_delete_event=AsyncMock())
        result=await mutation.edit_event(None,entity,{"action":"delete","title":"Test","date":"2026-12-01"},NOW)
        entity.async_delete_event.assert_awaited_once_with(e.uid,recurrence_id=None)
        self.assertEqual(result["status"],"deleted")


class HTTPTests(unittest.IsolatedAsyncioTestCase):
    async def test_timezone_preserved(self):
        start=self.event.start+timedelta(days=1)
        end=self.event.end+timedelta(days=1)
        self.item["start"]["timeZone"]="Europe/Paris"
        self.item["end"]["timeZone"]="Europe/Paris"
        self.plan(self.reply(200,{"items":[self.item]}),self.reply(200,{**self.item,
            "start":{"dateTime":start.isoformat()},"end":{"dateTime":end.isoformat()}}))
        await self.execute({"new_start":start.isoformat()},start,end,"Test")
        body=self.session.request.call_args.kwargs["json"]
        self.assertEqual(body["start"]["timeZone"],"Europe/Paris")
        self.assertEqual(body["end"]["timeZone"],"Europe/Paris")


    """Run the actual backend against fake aiohttp responses, never the network."""
    def setUp(self):
        from unittest.mock import Mock, MagicMock
        self.event,self.item=fixture()
        self.session=Mock()
        self.auth=types.SimpleNamespace(async_get_access_token=AsyncMock(return_value="fake-token"))
        self.coordinator=types.SimpleNamespace(async_refresh=AsyncMock(),last_update_success=True)
        self.target=(types.SimpleNamespace(coordinator=self.coordinator),self.auth,"calendar@example")
        self.modules={}
        for name in ("aiohttp","homeassistant","homeassistant.helpers","homeassistant.helpers.aiohttp_client"):
            self.modules[name]=types.ModuleType(name)
        self.modules["aiohttp"].ClientTimeout=lambda **kw: kw
        self.modules["homeassistant.helpers.aiohttp_client"].async_get_clientsession=lambda hass:self.session
        p=patch.dict(sys.modules,self.modules)
        p.start()
        self.addCleanup(p.stop)

    def reply(self,status,data=None):
        from unittest.mock import MagicMock
        cm=MagicMock()
        cm.__aenter__.return_value=types.SimpleNamespace(status=status,json=AsyncMock(return_value=data))
        return cm

    async def execute(self,values=None,start=None,end=None,summary="New"):
        return await google.patch_google_event(None,self.target,self.event,
            values if values is not None else {"new_title":"New"},
            start or self.event.start,end or self.event.end,summary,NOW)

    def plan(self,*responses):
        self.session.request.side_effect=list(responses)

    async def test_success_and_headers(self):
        self.plan(self.reply(200,{"items":[self.item]}),
                  self.reply(200,{**self.item,"summary":"New"}))
        result=await self.execute()
        self.assertEqual(result["status"],"updated")
        self.assertTrue(result["ha_sync_confirmed"])
        get,write=self.session.request.call_args_list
        self.assertEqual(get.args[0],"GET")
        self.assertEqual(write.args[0],"PATCH")
        self.assertTrue(write.args[1].endswith("/calendar%40example/events/google-id"))
        self.assertEqual(write.kwargs["headers"]["If-Match"],'"v1"')
        self.assertEqual(write.kwargs["headers"]["Authorization"],"Bearer fake-token")
        self.assertFalse(write.kwargs["allow_redirects"])
        self.assertEqual(write.kwargs["json"],{"summary":"New"})
        self.coordinator.async_refresh.assert_awaited_once()

    async def test_read_errors_never_write(self):
        for status in (401,403,404,429,500,302):
            with self.subTest(status=status):
                self.session.request.reset_mock()
                self.plan(self.reply(status))
                with self.assertRaises(ValueError):
                    await self.execute()
                self.assertEqual(self.session.request.call_count,1)
        self.coordinator.async_refresh.assert_not_awaited()

    async def test_write_errors_never_retry(self):
        for status in (401,403,404,412,429,500):
            with self.subTest(status=status):
                self.session.request.reset_mock()
                self.plan(self.reply(200,{"items":[self.item]}),self.reply(status))
                with self.assertRaises(ValueError):
                    await self.execute()
                self.assertEqual(self.session.request.call_count,2)
        self.coordinator.async_refresh.assert_not_awaited()

    async def test_timeout_no_retry(self):
        self.plan(self.reply(200,{"items":[self.item]}),TimeoutError())
        with self.assertRaises(TimeoutError):
            await self.execute()
        self.assertEqual(self.session.request.call_count,2)
        self.coordinator.async_refresh.assert_not_awaited()

    async def test_pagination(self):
        self.plan(self.reply(200,{"items":[],"nextPageToken":"p2"}),
                  self.reply(200,{"items":[self.item]}),
                  self.reply(200,{**self.item,"summary":"New"}))
        result=await self.execute()
        self.assertEqual(result["status"],"updated")
        self.assertEqual(self.session.request.call_count,3)
        self.assertEqual(self.session.request.call_args_list[1].kwargs["params"]["pageToken"],"p2")

    async def test_pagination_limit_no_write(self):
        self.plan(*(self.reply(200,{"items":[],"nextPageToken":"more"}) for _ in range(10)))
        with self.assertRaises(ValueError):
            await self.execute()
        self.assertEqual(self.session.request.call_count,10)
        self.assertTrue(all(c.args[0]=="GET" for c in self.session.request.call_args_list))

    async def test_mismatch_no_success(self):
        self.plan(self.reply(200,{"items":[self.item]}),self.reply(200,self.item))
        with self.assertRaises(ValueError):
            await self.execute()
        self.coordinator.async_refresh.assert_not_awaited()

    async def test_refresh_failure_does_not_repeat_write(self):
        self.coordinator.async_refresh.side_effect=RuntimeError("refresh failed")
        self.plan(self.reply(200,{"items":[self.item]}),self.reply(200,{**self.item,"summary":"New"}))
        result=await self.execute()
        self.assertFalse(result["ha_sync_confirmed"])
        self.assertEqual(result["status"],"updated")
        self.assertEqual(self.session.request.call_count,2)

    async def test_location_only(self):
        self.plan(self.reply(200,{"items":[self.item]}),
                  self.reply(200,{**self.item,"location":"Pomaz"}))
        await self.execute({"new_location":"Pomaz"},summary="Test")
        self.assertEqual(self.session.request.call_args.kwargs["json"],{"location":"Pomaz"})

    async def test_move_only(self):
        start=self.event.start+timedelta(days=1)
        end=self.event.end+timedelta(days=1)
        self.plan(self.reply(200,{"items":[self.item]}),self.reply(200,{**self.item,
            "start":{"dateTime":start.isoformat()},"end":{"dateTime":end.isoformat()}}))
        result=await self.execute({"new_start":start.isoformat()},start,end,"Test")
        self.assertEqual(result["start"],start.isoformat())
        self.assertEqual(set(self.session.request.call_args.kwargs["json"]),{"start","end"})



class TargetTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock
        self.auth=types.SimpleNamespace(async_get_access_token=AsyncMock(return_value="fake"))
        self.entity=types.SimpleNamespace(available=True,supported_features=1,
            entity_description=types.SimpleNamespace(read_only=False,search=None,event_type=None),
            calendar_id="calendar@example",coordinator=types.SimpleNamespace(async_refresh=AsyncMock()))
        self.entry=types.SimpleNamespace(domain="google",runtime_data=types.SimpleNamespace(
            service=types.SimpleNamespace(_auth=self.auth)))
        self.record=types.SimpleNamespace(platform="google",config_entry_id="entry")
        self.registry=types.SimpleNamespace(async_get=Mock(return_value=self.record))
        self.hass=types.SimpleNamespace(data={"calendar":types.SimpleNamespace(get_entity=Mock(return_value=self.entity))},
            config_entries=types.SimpleNamespace(async_get_entry=Mock(return_value=self.entry)))
        modules={}
        for name in ("homeassistant","homeassistant.components","homeassistant.components.calendar",
                     "homeassistant.components.calendar.const","homeassistant.helpers","homeassistant.helpers.entity_registry"):
            modules[name]=types.ModuleType(name)
        modules["homeassistant.components.calendar.const"].DATA_COMPONENT="calendar"
        modules["homeassistant.components.calendar.const"].CalendarEntityFeature=types.SimpleNamespace(CREATE_EVENT=1)
        modules["homeassistant.helpers.entity_registry"].async_get=lambda hass:self.registry
        modules["homeassistant.helpers"].entity_registry=modules["homeassistant.helpers.entity_registry"]
        p=patch.dict(sys.modules,modules)
        p.start()
        self.addCleanup(p.stop)

    def test_existing_oauth_target(self):
        self.assertEqual(google.google_target(self.hass,"calendar.family",True),
                         (self.entity,self.auth,"calendar@example"))
        self.auth.async_get_access_token.assert_not_awaited()

    def test_unavailable_and_read_only(self):
        self.entity.available=False
        self.assertIsNone(google.google_target(self.hass,"calendar.family",True))
        self.entity.available=True
        self.entity.entity_description.read_only=True
        self.assertIsNone(google.google_target(self.hass,"calendar.family",True))

    def test_missing_component_or_auth(self):
        component=self.hass.data.pop("calendar")
        self.assertIsNone(google.google_target(self.hass,"calendar.family",True))
        self.hass.data["calendar"]=component
        self.entry.runtime_data.service._auth=None
        self.assertIsNone(google.google_target(self.hass,"calendar.family",True))

    def test_non_google_and_filtered_targets(self):
        self.record.platform="local_calendar"
        self.assertIsNone(google.google_target(self.hass,"calendar.family",True))
        self.record.platform="google"
        self.entity.entity_description.search="filtered"
        self.assertIsNone(google.google_target(self.hass,"calendar.family",True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
