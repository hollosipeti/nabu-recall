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



class RecurrenceRuleTests(unittest.TestCase):
    def test_supported_rules(self):
        for rule in ("FREQ=DAILY;COUNT=5", "FREQ=WEEKLY;BYDAY=TU;INTERVAL=2",
                     "FREQ=MONTHLY;BYMONTHDAY=1", "FREQ=YEARLY;BYMONTH=12;BYMONTHDAY=1",
                     "FREQ=DAILY;UNTIL=20261220T070000Z"):
            with self.subTest(rule=rule):
                self.assertEqual(mutation.validate_recurrence(rule,NOW),rule)

    def test_invalid_rules(self):
        for rule in ("FREQ=DAILY;COUNT=0","FREQ=DAILY;COUNT=2;UNTIL=20261220T070000Z",
                     "FREQ=WEEKLY;BYDAY=MO","FREQ=SECONDLY","FREQ=DAILY;FREQ=WEEKLY",
                     "FREQ=DAILY;UNTIL=20261130T070000Z","FREQ=MONTHLY;BYMONTHDAY=32",
                     "FREQ=DAILY\\nEXDATE:20261202"):
            with self.subTest(rule=rule),self.assertRaises(ValueError):
                mutation.validate_recurrence(rule,NOW)

    def test_all_day_until(self):
        self.assertEqual(mutation.validate_recurrence("FREQ=DAILY;UNTIL=20261231",NOW.date()),"FREQ=DAILY;UNTIL=20261231")
        with self.assertRaises(ValueError):
            mutation.validate_recurrence("FREQ=DAILY;UNTIL=20261231T000000Z",NOW.date())

    def test_write_reservation_shared_across_tasks(self):
        import asyncio
        async def run():
            token=mutation.calendar_turn.set({})
            async def write():
                try:
                    mutation.reserve_calendar_write()
                    return True
                except ValueError:
                    return False
            try:
                self.assertEqual(sorted(await asyncio.gather(write(),write())),[False,True])
            finally:
                mutation.calendar_turn.reset(token)
        asyncio.run(run())

    def test_confirmation_identity_expiry_and_exact_text(self):
        hass=types.SimpleNamespace(data={})
        parent={"id":"master","etag":"v1","summary":"Test"}
        turn=mutation.calendar_turn.set({"conversation_id":"c","device_id":"d"})
        utterance=mutation.calendar_user_text.set("Töröld az összes Test eseményt a naptárból!")
        try:
            with patch.object(mutation,"monotonic",return_value=100):
                with self.assertRaises(ValueError):
                    mutation.require_series_delete_confirmation(hass,"cal",parent)
            mutation.calendar_user_text.set("Megerősítem, töröld a teljes Test sorozatot a naptárból!")
            with patch.object(mutation,"monotonic",return_value=221):
                with self.assertRaises(ValueError):
                    mutation.require_series_delete_confirmation(hass,"cal",parent)
            with patch.object(mutation,"monotonic",return_value=222):
                mutation.require_series_delete_confirmation(hass,"cal",parent)
                with self.assertRaises(ValueError):
                    mutation.require_series_delete_confirmation(hass,"cal",parent)
                with self.assertRaises(ValueError):
                    mutation.require_series_delete_confirmation(hass,"cal",{**parent,"etag":"v2"})
        finally:
            mutation.calendar_user_text.reset(utterance)
            mutation.calendar_turn.reset(turn)


class RecurringHTTPTests(HTTPTests):
    # Reuse only the HTTP fixture methods; inherited regression cases also run.
    def recurring_fixture(self):
        self.event.start=NOW+timedelta(days=14)
        self.event.end=self.event.start+timedelta(hours=1)
        self.event.recurrence_id="instance"
        self.item.update(id="instance",recurringEventId="master",
                         originalStartTime={"dateTime":self.event.start.isoformat()},
                         start={"dateTime":self.event.start.isoformat()},
                         end={"dateTime":self.event.end.isoformat()})
        self.parent={"id":"master","etag":'"parent"',"iCalUID":self.event.uid,
                     "summary":"Test","recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=6"],
                     "start":{"dateTime":NOW.isoformat(),"timeZone":"Europe/Budapest"},
                     "end":{"dateTime":(NOW+timedelta(hours=1)).isoformat(),"timeZone":"Europe/Budapest"},
                     "description":"Keep description","location":"Keep location",
                     "reminders":{"useDefault":True}}
        self.prior=[]
        for i in (0,7):
            slot=NOW+timedelta(days=i)
            self.prior.append({**self.item,"id":f"prior{i}",
                "originalStartTime":{"dateTime":slot.isoformat()},"start":{"dateTime":slot.isoformat()},
                "end":{"dateTime":(slot+timedelta(hours=1)).isoformat()}})

    async def test_instance_rename_and_delete(self):
        self.recurring_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,{**self.item,"summary":"New"}))
        result=await self.execute()
        self.assertEqual(result["scope"],"single")
        self.assertTrue(self.session.request.call_args.args[1].endswith("/instance"))
        self.session.request.reset_mock()
        self.plan(self.reply(200,self.item),self.reply(204))
        result=await self.execute({"action":"delete"},summary="Test")
        self.assertEqual(result["status"],"deleted")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","DELETE"])
        self.assertTrue(self.session.request.call_args.args[1].endswith("/instance"))

    async def test_moved_instance_original_slot_preserved(self):
        self.recurring_fixture()
        self.item["originalStartTime"]={"dateTime":(self.event.start-timedelta(hours=2)).isoformat()}
        self.plan(self.reply(200,self.item),self.reply(200,{**self.item,"summary":"New"}))
        self.assertEqual((await self.execute())["status"],"updated")

    async def test_wrong_instance_id_no_write(self):
        self.recurring_fixture()
        self.plan(self.reply(200,{**self.item,"id":"wrong"}))
        with self.assertRaises(ValueError):
            await self.execute()
        self.assertEqual(self.session.request.call_count,1)

    async def test_parent_rename(self):
        self.recurring_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{**self.parent,"summary":"New"}))
        result=await self.execute({"scope":"series","new_title":"New"})
        self.assertEqual(result["scope"],"series")
        self.assertTrue(self.session.request.call_args.args[1].endswith("/master"))
        self.assertEqual(self.session.request.call_args.kwargs["headers"]["If-Match"],'"parent"')

    async def test_series_delete_requires_confirmation(self):
        self.recurring_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent))
        with self.assertRaises(ValueError):
            await self.execute({"scope":"series","action":"delete"},summary="Test")
        self.assertEqual(self.session.request.call_count,2)

    async def test_series_move_and_change_rule(self):
        self.recurring_fixture()
        new_start=self.event.start+timedelta(hours=5)
        new_end=new_start+timedelta(hours=1)
        parent_start=NOW+timedelta(hours=5)
        parent_end=parent_start+timedelta(hours=1)
        rule=["RRULE:FREQ=WEEKLY;COUNT=4"]
        updated={**self.parent,"recurrence":rule,
                 "start":{"dateTime":parent_start.isoformat(),"timeZone":"Europe/Budapest"},
                 "end":{"dateTime":parent_end.isoformat(),"timeZone":"Europe/Budapest"}}
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),self.reply(200,updated))
        result=await self.execute({"scope":"series","new_start":new_start.isoformat(),"new_rrule":rule[0][6:]},new_start,new_end,"Test")
        self.assertEqual(result["start"],parent_start.isoformat())
        self.assertEqual(self.session.request.call_args.kwargs["json"]["recurrence"],rule)

    async def test_exception_prevents_structural_update(self):
        self.recurring_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[{**self.item,"status":"cancelled"}]}))
        with self.assertRaises(ValueError):
            await self.execute({"scope":"series","new_rrule":"FREQ=DAILY"})
        self.assertTrue(all(c.args[0]=="GET" for c in self.session.request.call_args_list))

    async def test_split_finite_count_and_metadata(self):
        self.recurring_fixture()
        new_start=self.event.start+timedelta(hours=5)
        new_end=new_start+timedelta(hours=1)
        new_rule=["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=4"]
        old_rule=["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=2"]
        with patch.object(google,"uuid4",return_value=types.SimpleNamespace(hex="abcdef")):
            self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),
                      self.reply(200,{"items":self.prior}),
                      self.reply(200,{"id":"abcdef","summary":"New","start":{"dateTime":new_start.isoformat()},"end":{"dateTime":new_end.isoformat()},"recurrence":new_rule}),
                      self.reply(200,{**self.parent,"recurrence":old_rule}))
            result=await self.execute({"scope":"following","new_title":"New","new_start":new_start.isoformat()},new_start,new_end)
        self.assertEqual(result["scope"],"following")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","POST","PATCH"])
        body=self.session.request.call_args_list[-2].kwargs["json"]
        self.assertEqual(body["recurrence"],new_rule)
        self.assertEqual(body["description"],"Keep description")
        self.assertEqual(body["location"],"Keep location")
        self.assertEqual(body["reminders"],{"useDefault":True})
        self.assertEqual(self.session.request.call_args.kwargs["json"],{"recurrence":old_rule})

    async def test_split_create_error_does_not_trim(self):
        self.recurring_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),
                  self.reply(200,{"items":self.prior}),self.reply(500))
        with self.assertRaisesRegex(ValueError,"eredeti változatlan"):
            await self.execute({"scope":"following","new_title":"New"})
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","POST"])

    async def test_split_trim_failure_reports_partial(self):
        self.recurring_fixture()
        with patch.object(google,"uuid4",return_value=types.SimpleNamespace(hex="abcdef")):
            self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),
                      self.reply(200,{"items":self.prior}),
                      self.reply(200,{**self.item,"id":"abcdef","summary":"New","recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=4"]}),
                      self.reply(412))
            with self.assertRaisesRegex(ValueError,"Részleges művelet"):
                await self.execute({"scope":"following","new_title":"New"})
        self.assertEqual(self.session.request.call_count,6)

    async def test_delete_following_trims_only(self):
        self.recurring_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),
                  self.reply(200,{"items":self.prior}),self.reply(200,{**self.parent,"recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=2"]}))
        result=await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual(result["status"],"deleted")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","PATCH"])


    def cancelled_prior_fixture(self):
        self.recurring_fixture()
        # Live sequence: six slots from Dec 24, deleted Dec 31, Jan 14 pivot.
        base=datetime(2026,12,24,11,tzinfo=TZ)
        pivot=base+timedelta(days=21)
        self.event.start=pivot
        self.event.end=pivot+timedelta(hours=1)
        self.item.update(start={"dateTime":pivot.isoformat()},
                         end={"dateTime":self.event.end.isoformat()},
                         originalStartTime={"dateTime":pivot.isoformat()})
        self.parent.update(start={"dateTime":base.isoformat(),"timeZone":"Europe/Budapest"},
                           end={"dateTime":(base+timedelta(hours=1)).isoformat(),"timeZone":"Europe/Budapest"},
                           recurrence=["RRULE:FREQ=WEEKLY;BYDAY=TH;COUNT=6"])
        self.prior=[]
        for i in (0,7,14):
            slot=base+timedelta(days=i)
            self.prior.append({**self.item,"id":f"prior{i}",
                "originalStartTime":{"dateTime":slot.isoformat()},"start":{"dateTime":slot.isoformat()},
                "end":{"dateTime":(slot+timedelta(hours=1)).isoformat()}})
        self.cancelled={"id":"prior7","recurringEventId":"master","status":"cancelled",
                        "originalStartTime":self.prior[1]["originalStartTime"]}
        self.prior[1]=self.cancelled
        self.trimmed={**self.parent,"recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TH;COUNT=3"]}

    async def test_live_cancelled_prior_tail_delete_counts_original_slots(self):
        self.cancelled_prior_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                  self.reply(200,{"items":[self.parent,self.cancelled]}),
                  self.reply(200,{"items":self.prior}),self.reply(200,self.trimmed))
        result=await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual(result["status"],"deleted")
        self.assertEqual(result["scope"],"following")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","PATCH"])
        self.assertEqual(self.session.request.call_args.kwargs["json"],{"recurrence":self.trimmed["recurrence"]})
        self.assertEqual(self.session.request.call_args.kwargs["headers"]["If-Match"],'"parent"')

    async def test_prior_cancelled_pages_counted(self):
        self.cancelled_prior_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                  self.reply(200,{"items":[self.parent],"nextPageToken":"e2"}),
                  self.reply(200,{"items":[self.cancelled]}),
                  self.reply(200,{"items":self.prior[:1],"nextPageToken":"p2"}),
                  self.reply(200,{"items":self.prior[1:]}),self.reply(200,self.trimmed))
        result=await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual(result["status"],"deleted")
        self.assertEqual(self.session.request.call_args.kwargs["json"],{"recurrence":self.trimmed["recurrence"]})

    async def test_missing_cancelled_slot_no_write(self):
        self.cancelled_prior_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                  self.reply(200,{"items":[self.parent,self.cancelled]}),
                  self.reply(200,{"items":[self.prior[0],self.prior[2]]}))
        with self.assertRaisesRegex(ValueError,"lekérdezése nem teljes"):
            await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertTrue(all(c.args[0]=="GET" for c in self.session.request.call_args_list))

    async def test_unverified_cancelled_slot_no_write(self):
        self.cancelled_prior_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                  self.reply(200,{"items":[self.parent]}),self.reply(200,{"items":self.prior}))
        with self.assertRaises(ValueError):
            await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertTrue(all(c.args[0]=="GET" for c in self.session.request.call_args_list))

    async def test_duplicate_cancelled_slot_no_write(self):
        self.cancelled_prior_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                  self.reply(200,{"items":[self.parent,self.cancelled]}),
                  self.reply(200,{"items":[*self.prior,self.cancelled]}))
        with self.assertRaises(ValueError):
            await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertTrue(all(c.args[0]=="GET" for c in self.session.request.call_args_list))

    async def test_future_or_modified_exception_still_blocks(self):
        for kind in ("future","moved","rename","bad_type"):
            with self.subTest(kind=kind):
                self.cancelled_prior_fixture()
                exception=dict(self.cancelled)
                if kind=="future":
                    exception["originalStartTime"]={"dateTime":(self.event.start+timedelta(days=7)).isoformat()}
                elif kind=="bad_type":
                    exception["originalStartTime"]={"date":"2026-12-31"}
                else:
                    exception["status"]="confirmed"
                    exception["summary"]="Changed"
                    if kind=="moved":
                        exception["start"]={"dateTime":(self.event.start+timedelta(hours=2)).isoformat()}
                self.session.request.reset_mock()
                self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                          self.reply(200,{"items":[self.parent,exception]}))
                with self.assertRaises(ValueError):
                    await self.execute({"scope":"following","action":"delete"},summary="Test")
                self.assertTrue(all(c.args[0]=="GET" for c in self.session.request.call_args_list))

    async def test_cancelled_prior_does_not_allow_split_update(self):
        self.cancelled_prior_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                  self.reply(200,{"items":[self.parent,self.cancelled]}))
        with self.assertRaises(ValueError):
            await self.execute({"scope":"following","new_title":"New"})
        self.assertTrue(all(c.args[0]=="GET" for c in self.session.request.call_args_list))

    async def test_cancelled_prior_etag_conflict_not_retried(self):
        self.cancelled_prior_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),
                  self.reply(200,{"items":[self.parent,self.cancelled]}),
                  self.reply(200,{"items":self.prior}),self.reply(412))
        with self.assertRaisesRegex(ValueError,"nem igazolt"):
            await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","PATCH"])



class LiveBetaThreeRegressionTests(unittest.IsolatedAsyncioTestCase):
    def test_split_uses_actual_eight_count(self):
        start=datetime(2026,12,10,15,tzinfo=TZ)
        pivot=datetime(2026,12,24,15,tzinfo=TZ)
        parent={"start":{"dateTime":start.isoformat(),"timeZone":"Europe/Budapest"},
                "recurrence":["RRULE:FREQ=WEEKLY;COUNT=8;BYDAY=TH"]}
        before,after=google.split_rules(parent,pivot,2,{"action":"update"},pivot.replace(hour=11))
        self.assertIn("COUNT=2",before[0])
        self.assertIn("COUNT=6",after[0])

    async def test_wrong_split_date_rejected_before_provider_read(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        token=mutation.calendar_user_text.set("December 24-től kezdve nevezd át a Test eseménysorozatot Új névre a naptárban!")
        try:
            with self.assertRaisesRegex(ValueError,"dátuma eltér"):
                await mutation.edit_event(None,entity,{"action":"update","scope":"following",
                    "title":"Test","date":"2026-12-31","new_title":"Új"},NOW,google=object())
            entity.async_get_events.assert_not_awaited()
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_delete_scope_not_promoted(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        token=mutation.calendar_user_text.set("December 24-től töröld a Test eseményeket a naptárból!")
        try:
            with self.assertRaises(ValueError):
                await mutation.edit_event(None,entity,{"action":"delete","scope":"single",
                    "title":"Test","date":"2026-12-24"},NOW,google=object())
            entity.async_get_events.assert_not_awaited()
        finally:
            mutation.calendar_user_text.reset(token)

    def test_literal_named_question_and_compound_exclusion(self):
        self.assertEqual(agenda.agenda_args("Mikor lesznek a Recall teszt események a naptárban?",NOW),
                         {"period":"search","title":"recall teszt"})
        self.assertIsNone(agenda.agenda_args("Mikor lesznek a Recall teszt események a naptárban, és kapcsold fel a lámpát!",NOW))
        self.assertIsNone(agenda.agenda_args("Mikor lesznek a következő események a naptárban?",NOW))


class OriginalClockRegressionTests(unittest.IsolatedAsyncioTestCase):
    """Reproduce the live 15:00 hint against the actual 11:00 occurrence."""
    def setUp(self):
        self.day = "2026-12-31"
        self.event = types.SimpleNamespace(
            uid="series@example", recurrence_id="instance", rrule=None,
            summary="Recall folytatás",
            start=datetime(2026,12,31,11,tzinfo=TZ),
            end=datetime(2026,12,31,12,tzinfo=TZ))
        self.other = types.SimpleNamespace(**vars(self.event))
        self.other.uid = "other@example"
        self.other.recurrence_id = "other-instance"
        self.other.start = self.event.start.replace(hour=15)
        self.other.end = self.event.end.replace(hour=16)
        self.text = "Nevezd át a december 31-i Recall folytatás eseményt Recall egyedi próba névre a naptárban!"
        self.args = {"action":"update","scope":"single","title":"Recall folytatás",
                     "date":self.day,"new_title":"Recall egyedi próba"}

    async def run_case(self, text, events, args, expected=None, now=NOW):
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=events),
                                      async_delete_event=AsyncMock(),async_update_event=AsyncMock())
        token = mutation.calendar_user_text.set(text)
        try:
            with patch.object(google,"patch_google_event",new_callable=AsyncMock) as backend:
                if expected is None:
                    with self.assertRaises(ValueError):
                        await mutation.edit_event(None,entity,args,now,google=object())
                    backend.assert_not_awaited()
                    entity.async_delete_event.assert_not_awaited()
                    entity.async_update_event.assert_not_awaited()
                else:
                    await mutation.edit_event(None,entity,args,now,google=object())
                    backend.assert_awaited_once()
                    self.assertIs(backend.call_args.args[2],expected)
                entity.async_get_events.assert_awaited_once()
                return backend.call_args.args if expected is not None else None
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_live_time_only_hint(self):
        actual = await self.run_case(self.text,[self.event],{**self.args,"original_start":"15:00"},self.event)
        self.assertEqual(actual[4].hour,11)
        self.assertEqual(actual[5].hour,12)
        self.assertEqual(actual[6],"Recall egyedi próba")

    async def test_live_stale_iso_hint(self):
        await self.run_case(self.text,[self.event],{**self.args,"original_start":"2026-12-31T15:00:00+01:00"},self.event)

    async def test_no_hint_and_invalid_unused_hints(self):
        for hint in (None,"", "not-a-date", "25:90", "2026-12-30", "2026-12-31T11:00:00"):
            with self.subTest(hint=hint):
                args = self.args if hint is None else {**self.args,"original_start":hint}
                await self.run_case(self.text,[self.event],args,self.event)

    async def test_multiple_candidates_no_user_clock(self):
        for hint in (None,"11:00","15:00",self.event.start.isoformat(),self.other.start.isoformat(),"bad"):
            with self.subTest(hint=hint):
                args = self.args if hint is None else {**self.args,"original_start":hint}
                await self.run_case(self.text,[self.event,self.other],args)

    async def test_user_clock_without_hint(self):
        await self.run_case("Nevezd át a december 31-i délelőtt 11 órakor kezdődő Recall folytatás eseményt Recall egyedi próba névre!",
                            [self.other,self.event],self.args,self.event)

    async def test_user_clock_beats_conflicting_model_hint(self):
        await self.run_case("Nevezd át a december 31-i délelőtt 11 órakor kezdődő Recall folytatás eseményt Recall egyedi próba névre!",
                            [self.other,self.event],{**self.args,"original_start":self.other.start.isoformat()},self.event)

    async def test_user_clock_mismatch_single_candidate(self):
        text = "Nevezd át a december 31-i délután 3 órakor kezdődő Recall folytatás eseményt Recall egyedi próba névre!"
        for args in (self.args,{**self.args,"original_start":self.event.start.isoformat()}):
            await self.run_case(text,[self.event],args)

    async def test_user_clock_mismatch_delete_never_writes(self):
        args = {"action":"delete","scope":"single","title":"Recall folytatás","date":self.day}
        await self.run_case("Töröld a december 31-i délután 3 órakor kezdődő Recall folytatás eseményt!",
                            [self.event],{**args,"original_start":self.event.start.isoformat()})

    async def test_explicit_clock_formats(self):
        for clock in ("11 órakor kezdődő","11:00-kor kezdődő","11:00 kezdődő","11.00 kezdődő","délelőtt 11 órás"):
            with self.subTest(clock=clock):
                await self.run_case(f"Nevezd át a december 31-i {clock} Recall folytatás eseményt Recall egyedi próba névre!",
                                    [self.event,self.other],self.args,self.event)

    async def test_wrong_title_or_day_never_writes(self):
        await self.run_case(self.text,[self.event],{**self.args,"title":"Recall"})
        await self.run_case(self.text,[self.event],{**self.args,"date":"2026-12-30"})
        await self.run_case(self.text,[],self.args)

    async def test_all_day_ignores_model_clock_only_when_not_requested(self):
        event = types.SimpleNamespace(**vars(self.event))
        event.start = date(2026,12,31)
        event.end = date(2027,1,2)
        actual = await self.run_case(self.text,[event],{**self.args,"original_start":"15:00"},event)
        self.assertEqual(actual[5],date(2027,1,2))
        await self.run_case("Nevezd át a december 31-i 11 órakor kezdődő Recall folytatás eseményt Recall egyedi próba névre!",[event],self.args)

    async def test_move_destination_not_original_clock(self):
        args={k:v for k,v in self.args.items() if k!="new_title"}
        args.update(new_start="2026-12-31T14:00:00+01:00",original_start="15:00")
        actual=await self.run_case("Tedd át a december 31-i Recall folytatás eseményt délután 2 órára a naptárban!",[self.event],args,self.event)
        self.assertEqual(actual[4].hour,14)
        self.assertEqual(actual[5].hour,15)

    async def test_explicit_origin_and_destination_differ(self):
        args={k:v for k,v in self.args.items() if k!="new_title"}
        args["new_start"]="2026-12-31T14:00:00+01:00"
        actual=await self.run_case("Tedd át a december 31-i 11 órakor kezdődő Recall folytatás eseményt délután 2 órára!",[self.event,self.other],args,self.event)
        self.assertEqual(actual[4].hour,14)

    async def test_dst_fold_ambiguous_clock(self):
        event=types.SimpleNamespace(**vars(self.event))
        event.start=datetime(2026,10,25,2,30,tzinfo=TZ,fold=0)
        event.end=datetime(2026,10,25,3,30,tzinfo=TZ)
        other=types.SimpleNamespace(**vars(event))
        other.uid="fold-other"
        other.start=event.start.replace(fold=1)
        await self.run_case("Nevezd át az október 25-i 2:30 kezdődő Recall folytatás eseményt Recall egyedi próba névre!",[event,other],{**self.args,"date":"2026-10-25"})

    async def test_nonexistent_dst_clock_no_match(self):
        event=types.SimpleNamespace(**vars(self.event))
        event.start=datetime(2027,3,28,3,30,tzinfo=TZ)
        event.end=event.start+timedelta(hours=1)
        await self.run_case("Nevezd át a március 28-i 2:30 kezdődő Recall folytatás eseményt Recall egyedi próba névre!",[event],{**self.args,"date":"2027-03-28"})

    async def test_conflicting_explicit_clocks(self):
        await self.run_case("Nevezd át a december 31-i 11 órakor vagy 15 órakor kezdődő Recall folytatás eseményt Recall egyedi próba névre!",[self.event,self.other],self.args)

    async def test_nonconversation_strict_hint(self):
        await self.run_case(None,[self.event],{**self.args,"original_start":self.event.start.isoformat()},self.event)
        await self.run_case(None,[self.event],{**self.args,"original_start":self.other.start.isoformat()})
        await self.run_case(None,[self.event],{**self.args,"original_start":"15:00"})



class LocalEditTimezoneTests(unittest.IsolatedAsyncioTestCase):
    setUp = OriginalClockRegressionTests.setUp
    run_case = OriginalClockRegressionTests.run_case
    async def test_local_naive_move_across_seasons(self):
        for day, offset in (("2026-12-31",1),("2027-07-01",2)):
            with self.subTest(day=day):
                args={k:v for k,v in self.args.items() if k!="new_title"}
                args["new_start"]=day+"T14:00:00"
                actual=await self.run_case("Tedd át a Recall folytatás eseményt délután 2 órára!",[self.event],args,self.event)
                self.assertEqual(actual[4].utcoffset(),timedelta(hours=offset))
                self.assertEqual(actual[4].hour,14)
                self.assertEqual(actual[5].hour,15)

    def test_normalization_strict_provider_boundary(self):
        self.assertEqual(mutation.normalize_edit_bound("2026-12-31T13:00:00Z",TZ).hour,14)
        self.assertEqual(mutation.normalize_edit_bound("2026-12-31",TZ),date(2026,12,31))
        for value in ("2027-03-28T02:30:00","2026-10-25T02:30:00","14:00","2026-12-31T25:00"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                mutation.normalize_edit_bound(value,TZ)
        with self.assertRaises(ValueError):
            mutation.parse_bound("2026-12-31T14:00:00")
        self.assertEqual(mutation.normalize_edit_bound("2026-10-25T02:30:00+01:00",TZ).fold,1)

    async def test_explicit_naive_end(self):
        args={k:v for k,v in self.args.items() if k!="new_title"}
        args.update(new_start="2026-12-31T14:00",new_end="2026-12-31T16:30")
        actual=await self.run_case("Tedd át a Recall folytatás eseményt, az időtartam legyen két és fél óra!",[self.event],args,self.event)
        self.assertEqual(actual[5]-actual[4],timedelta(hours=2,minutes=30))

    async def test_invalid_dst_no_write(self):
        args={k:v for k,v in self.args.items() if k!="new_title"}
        for value in ("2027-03-28T02:30","2026-10-25T02:30"):
            await self.run_case("Tedd át a Recall folytatás eseményt!",[self.event],{**args,"new_start":value})


if __name__ == "__main__":
    unittest.main(verbosity=2)
