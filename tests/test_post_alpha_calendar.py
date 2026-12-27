"""Offline regression tests for the post-ALFA calendar extension."""
import importlib
import pathlib
import sys
import types
import unittest
from datetime import datetime, date, timedelta, timezone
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
    async def test_structured_conversion_requires_the_observed_source_and_preserves_uid(self):
        event,_ = fixture()
        event.start = NOW.date() + timedelta(days=1)
        event.end = event.start + timedelta(days=1)
        tomorrow = event.start.isoformat()
        start = datetime.combine(event.start, datetime.min.time(), TZ).replace(hour=19)
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[event]))
        args = {"action":"update", "scope":"single", "calendar":"calendar.test",
                "title":event.summary, "date":tomorrow, "observed_start":tomorrow,
                "event_uid":event.uid, "event_type":"timed", "new_start":start.isoformat()}
        token = mutation.calendar_user_text.set("A holnapi programot tedd át este hétre!")
        try:
            with patch.object(google, "patch_google_event", new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
                await mutation.edit_event(None, entity, args, NOW, google=object())
                self.assertEqual(backend.call_args.args[2].uid, event.uid)
                self.assertEqual(backend.call_args.args[5], start + timedelta(minutes=30))
                backend.reset_mock()
                for stale in ({"event_uid":"foreign"}, {"observed_start":NOW.date().isoformat()}):
                    with self.assertRaises(ValueError):
                        await mutation.edit_event(None, entity, {**args, **stale}, NOW, google=object())
                backend.assert_not_awaited()
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_move_preserves_duration(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        new_start=NOW+timedelta(days=1)
        with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
            await mutation.edit_event(None,entity,{"action":"update","title":"Test","date":"2026-12-01","new_start":new_start.isoformat()},NOW,google=object())
            self.assertEqual(backend.call_args.args[4],new_start)
            self.assertEqual(backend.call_args.args[5],new_start+timedelta(hours=1))
    async def test_ambiguous_no_write(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e,e]))
        with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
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
            with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
                with self.assertRaises(ValueError):
                    await mutation.edit_event(None,entity,args,NOW,google=object())
                backend.assert_not_awaited()
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_observed_event_id_can_disambiguate(self):
        e,_=fixture()
        later=types.SimpleNamespace(**vars(e))
        later.uid="other"
        later.start=e.start+timedelta(hours=7)
        later.end=e.end+timedelta(hours=7)
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e,later]))
        args={"action":"update","title":"Test","date":"2026-12-01",
              "event_uid":later.uid,"observed_start":later.start.isoformat(),"new_title":"New"}
        token=mutation.calendar_user_text.set("A délután 3 órakor kezdődő Test eseményt nevezd át New névre!")
        try:
            with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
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
            with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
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
            with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
                await mutation.edit_event(None,entity,{"action":"update","title":"Test","date":"2026-12-01",
                    "new_start":start.isoformat(),"new_end":end.isoformat(),"change_duration":True},NOW,google=object())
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
    async def test_conversion_to_all_day_clears_timed_bounds_and_keeps_identity(self):
        begin = self.event.start.date()
        end = begin + timedelta(days=1)
        self.item["start"]["timeZone"] = "Europe/Budapest"
        self.item["end"]["timeZone"] = "Europe/Budapest"
        await self.assert_type_conversion(
            "all_day", begin, end,
            {"date":begin.isoformat(),"dateTime":None,"timeZone":None},
            {"date":end.isoformat(),"dateTime":None,"timeZone":None},
        )

    async def test_conversion_clears_dates(self):
        self.event.start=NOW.date()
        self.event.end=NOW.date()+timedelta(days=1)
        self.item.update(start={"date":self.event.start.isoformat()},end={"date":self.event.end.isoformat()})
        end=NOW+timedelta(minutes=30)
        await self.assert_type_conversion(
            "timed", NOW, end,
            {"dateTime":NOW.isoformat(),"date":None},
            {"dateTime":end.isoformat(),"date":None},
        )

    async def assert_type_conversion(self, event_type, start, end, expected_start, expected_end):
        self.item.update(description="Fixture notes", location="Fixture address", colorId="5")
        key = "date" if event_type == "all_day" else "dateTime"
        updated = {**self.item, "start": {key: start.isoformat()}, "end": {key: end.isoformat()}}
        for fields in ({}, {"new_end": end.isoformat()}, {"new_start": start.isoformat()},
                       {"new_start": start.isoformat(), "new_end": end.isoformat()}):
            with self.subTest(fields=fields):
                self.session.request.reset_mock()
                self.plan(self.reply(200, {"items": [self.item]}), self.reply(200, updated))
                result = await self.execute({"event_type": event_type, **fields}, start, end, "Test")
                self.assertEqual(result["status"], "updated")
                self.assertEqual([call.args[0] for call in self.session.request.call_args_list],
                                 ["GET", "PATCH"])
                request = self.session.request.call_args
                self.assertTrue(request.args[1].endswith("/events/" + self.item["id"]))
                self.assertEqual(request.kwargs["headers"]["If-Match"], self.item["etag"])
                self.assertEqual(request.kwargs["json"], {"start": expected_start, "end": expected_end})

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

    def test_confirmation_identity_expiry_and_natural_reply(self):
        hass=types.SimpleNamespace(data={})
        parent={"id":"master","etag":"v1","summary":"Test","iCalUID":"uid"}
        identity={"conversation_id":"c","user_id":"u","device_id":"d"}
        turn=mutation.calendar_turn.set(dict(identity))
        utterance=mutation.calendar_user_text.set("Töröld az összes Test eseményt a naptárból!")
        def start(now=100):
            mutation.calendar_turn.set(dict(identity))
            mutation.calendar_user_text.set("Töröld a teljes Test sorozatot!")
            with patch.object(mutation,"monotonic",return_value=now):
                with self.assertRaisesRegex(ValueError,"Igen vagy nem"):
                    mutation.require_series_delete_confirmation(hass,"cal",parent,"calendar.test")
        def take(decision="confirm",now=101,**changes):
            mutation.calendar_turn.set({**identity,**changes})
            with patch.object(mutation,"monotonic",return_value=now):
                return mutation.take_series_delete_confirmation(hass, decision)
        try:
            self.assertIsNone(take())
            start()
            for change in ({"conversation_id":"other"},{"device_id":"other"},{"user_id":"other"},{"entry_id":"other"}):
                self.assertIsNone(take(**change))
            pending,accepted=take()
            self.assertTrue(accepted)
            self.assertEqual((pending["calendar_id"],pending["parent_id"],pending["etag"]),("cal","master","v1"))
            self.assertIsNone(take())
            start()
            self.assertIsNone(take(now=220))
            self.assertIsNone(take(now=221))
            start()
            self.assertFalse(take("cancel")[1])
            self.assertIsNone(take())
            start()
            self.assertIsNone(take("invalid"))
            waiting, accepted = take("uncertain")
            self.assertIsNone(accepted)
            self.assertEqual(waiting["expires"], 220)
            self.assertEqual(waiting["parent_id"], "master")
            self.assertTrue(take()[1])
            self.assertIsNone(take())
            start()
            for now in (101,150,219):
                waiting,accepted=take("uncertain",now=now)
                self.assertIsNone(accepted)
                self.assertEqual(waiting["expires"],220)
            self.assertIsNone(take(now=220))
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

    async def test_natural_confirmation_deletes_only_verified_parent(self):
        self.recurring_fixture()
        hass=types.SimpleNamespace(data={})
        turn=mutation.calendar_turn.set({"conversation_id":"c","device_id":"d"})
        text=mutation.calendar_user_text.set("Töröld a teljes Test eseménysorozatot!")
        try:
            self.plan(self.reply(200,self.item),self.reply(200,self.parent))
            with self.assertRaisesRegex(ValueError,"Igen vagy nem"):
                await google.patch_google_event(hass,self.target,self.event,
                   {"scope":"series","action":"delete"},self.event.start,self.event.end,"Test",NOW)
            self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET"])
            mutation.calendar_turn.set({"conversation_id":"c","device_id":"d"})
            mutation.calendar_user_text.set("Igen!")
            pending,accepted=mutation.take_series_delete_confirmation(hass, "confirm")
            self.assertTrue(accepted)
            self.session.request.reset_mock()
            self.plan(self.reply(200,self.parent),self.reply(204))
            outcome=await google.delete_confirmed_series(hass,self.target,pending)
            self.assertEqual(outcome["status"],"deleted")
            self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","DELETE"])
            self.assertTrue(self.session.request.call_args.args[1].endswith("/master"))
            self.assertEqual(self.session.request.call_args.kwargs["headers"]["If-Match"],self.parent["etag"])
            self.assertIsNone(mutation.take_series_delete_confirmation(hass, "confirm"))
        finally:
            mutation.calendar_turn.reset(turn)
            mutation.calendar_user_text.reset(text)

    async def test_following_from_first_slot_confirms_only_the_selected_provider_parent(self):
        self.recurring_fixture()
        self.event.start, self.event.end = NOW, NOW + timedelta(hours=1)
        self.item.update(start=self.parent["start"], end=self.parent["end"],
                         originalStartTime=self.parent["start"])
        hass = types.SimpleNamespace(data={})
        identity = {"conversation_id": "following"}
        turn = mutation.calendar_turn.set(dict(identity))
        try:
            self.plan(self.reply(200, self.item), self.reply(200, self.parent),
                      self.reply(200, {"items": [self.parent]}))
            with self.assertRaises(mutation.SeriesConfirmationRequired) as raised:
                await google.patch_google_event(
                    hass, self.target, self.event, {"scope":"following","action":"delete"},
                    self.event.start, self.event.end, "Test", NOW,
                )
            self.assertEqual(raised.exception.scope, "following")
            self.assertIn(NOW.date().isoformat(), str(raised.exception))
            self.assertEqual([call.args[0] for call in self.session.request.call_args_list],
                             ["GET", "GET", "GET"])
            mutation.calendar_turn.set(dict(identity))
            pending, accepted = mutation.take_series_delete_confirmation(hass, "confirm")
            self.assertTrue(accepted)
            self.assertEqual(pending["scope"], "following")
            self.session.request.reset_mock()
            self.plan(self.reply(200, self.parent), self.reply(204))
            await google.delete_confirmed_series(hass, self.target, pending)
            self.assertEqual([call.args[0] for call in self.session.request.call_args_list], ["GET", "DELETE"])
            self.assertTrue(self.session.request.call_args.args[1].endswith("/master"))
        finally:
            mutation.calendar_turn.reset(turn)

    async def test_confirmed_series_changed_parent_or_calendar_no_delete(self):
        self.recurring_fixture()
        pending={"calendar_id":self.target[2],"parent_id":self.parent["id"],
                 "etag":self.parent["etag"],"uid":self.parent["iCalUID"],"summary":self.parent["summary"]}
        for change in ({"etag":"other"},{"id":"other"},{"summary":"Other"},{"iCalUID":"other"},
                       {"recurrence":[]},{"locked":True},{"status":"cancelled"}):
            self.session.request.reset_mock()
            self.plan(self.reply(200,{**self.parent,**change}))
            with self.assertRaises(ValueError):
                await google.delete_confirmed_series(None,self.target,pending)
            self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET"])
        self.session.request.reset_mock()
        with self.assertRaises(ValueError):
            await google.delete_confirmed_series(None,self.target,{**pending,"calendar_id":"other"})
        self.session.request.assert_not_called()

    async def test_confirmed_series_precondition_or_uncertain_write_not_retried(self):
        self.recurring_fixture()
        pending={"calendar_id":self.target[2],"parent_id":self.parent["id"],
                 "etag":self.parent["etag"],"uid":self.parent["iCalUID"],"summary":self.parent["summary"]}
        for response in (self.reply(412),TimeoutError()):
            self.session.request.reset_mock()
            self.plan(self.reply(200,self.parent),response)
            with self.assertRaises((ValueError,TimeoutError)):
                await google.delete_confirmed_series(None,self.target,pending)
            self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","DELETE"])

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
                  self.reply(200,{"items":self.prior}),self.reply(500),self.reply(404))
        with self.assertRaisesRegex(ValueError,"eredeti változatlan"):
            await self.execute({"scope":"following","new_title":"New"})
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","POST","GET"])

    async def test_split_trim_failure_reports_partial(self):
        self.recurring_fixture()
        with patch.object(google,"uuid4",return_value=types.SimpleNamespace(hex="abcdef")):
            self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),
                      self.reply(200,{"items":self.prior}),
                      self.reply(200,{**self.item,"id":"abcdef","summary":"New","recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=4"]}),
                      self.reply(412),self.reply(200,self.parent))
            with self.assertRaisesRegex(ValueError,"Részleges művelet"):
                await self.execute({"scope":"following","new_title":"New"})
        self.assertEqual(self.session.request.call_count,7)
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list if c.args[0]!="GET"],["POST","PATCH"])

    async def test_delete_following_trims_only(self):
        self.recurring_fixture()
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),
                  self.reply(200,{"items":self.prior}),self.reply(200,{**self.parent,"recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=2"]}))
        result=await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual(result["status"],"deleted")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","PATCH"])


    async def test_alpha2_first_slot_rename_uses_parent_patch(self):
        self.recurring_fixture()
        self.parent["start"]=dict(self.item["start"],timeZone="Europe/Budapest")
        self.parent["end"]=dict(self.item["end"],timeZone="Europe/Budapest")
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),self.reply(200,{**self.parent,"summary":"New"}))
        result=await self.execute({"scope":"following","new_title":"New"})
        self.assertEqual(result["status"],"updated")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","PATCH"])
        self.assertTrue(self.session.request.call_args.args[1].endswith("/master"))
        self.assertEqual(self.session.request.call_args.kwargs["json"],{"summary":"New"})

    async def test_alpha2_first_slot_delete_retains_confirmation(self):
        self.recurring_fixture()
        self.parent["start"]=dict(self.item["start"],timeZone="Europe/Budapest")
        self.parent["end"]=dict(self.item["end"],timeZone="Europe/Budapest")
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}))
        with self.assertRaisesRegex(ValueError,"megerősítés"):
            await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET"])

    async def test_alpha2_first_slot_move_preserves_rule_and_duration(self):
        self.recurring_fixture()
        self.parent["start"]=dict(self.item["start"],timeZone="Europe/Budapest")
        self.parent["end"]=dict(self.item["end"],timeZone="Europe/Budapest")
        start=self.event.start+timedelta(hours=1)
        end=start+timedelta(hours=1)
        updated={**self.parent,"start":{"dateTime":start.isoformat(),"timeZone":"Europe/Budapest"},"end":{"dateTime":end.isoformat(),"timeZone":"Europe/Budapest"}}
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),self.reply(200,updated))
        result=await self.execute({"scope":"following","new_start":start.isoformat()},start,end,"Test")
        self.assertEqual(result["start"],start.isoformat())
        self.assertEqual(result["end"],end.isoformat())
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","PATCH"])

    async def test_alpha2_trim_readback_normalized_rule(self):
        self.recurring_fixture()
        with patch.object(google,"uuid4",return_value=types.SimpleNamespace(hex="abcdef")):
            created={**self.item,"id":"abcdef","summary":"New","recurrence":["RRULE:COUNT=4;FREQ=WEEKLY;INTERVAL=1;BYDAY=TU;WKST=MO"]}
            trimmed={**self.parent,"recurrence":["RRULE:COUNT=2;BYDAY=TU;FREQ=WEEKLY;INTERVAL=1"]}
            self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),self.reply(200,{"items":self.prior}),self.reply(200,created),TimeoutError(),self.reply(200,trimmed))
            result=await self.execute({"scope":"following","new_title":"New"})
        self.assertEqual(result["status"],"updated")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","POST","PATCH","GET"])

    async def test_alpha2_trim_readback_count_to_until_verified_instances(self):
        self.recurring_fixture()
        until=(self.event.start.astimezone(timezone.utc)-timedelta(seconds=1)).strftime("%Y%m%dT%H%M%SZ")
        trimmed={**self.parent,"recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;UNTIL="+until]}
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),self.reply(200,{"items":self.prior}),self.reply(200,trimmed),self.reply(200,trimmed),self.reply(200,{"items":self.prior}))
        result=await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual(result["status"],"deleted")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","PATCH","GET","GET"])

    async def test_alpha2_trim_readback_extra_instance_rejected(self):
        self.recurring_fixture()
        until=(self.event.start.astimezone(timezone.utc)+timedelta(days=1)).strftime("%Y%m%dT%H%M%SZ")
        trimmed={**self.parent,"recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;UNTIL="+until]}
        self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),self.reply(200,{"items":self.prior}),self.reply(200,trimmed),self.reply(200,trimmed),self.reply(200,{"items":[*self.prior,self.item]}))
        with self.assertRaisesRegex(ValueError,"törlése nem igazolt"):
            await self.execute({"scope":"following","action":"delete"},summary="Test")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","PATCH","GET","GET"])

    async def test_alpha2_create_timeout_readback_before_trim(self):
        self.recurring_fixture()
        with patch.object(google,"uuid4",return_value=types.SimpleNamespace(hex="abcdef")):
            created={**self.item,"id":"abcdef","summary":"New","recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=4"]}
            trimmed={**self.parent,"recurrence":["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=2"]}
            self.plan(self.reply(200,self.item),self.reply(200,self.parent),self.reply(200,{"items":[self.parent]}),self.reply(200,{"items":self.prior}),TimeoutError(),self.reply(200,created),self.reply(200,trimmed))
            result=await self.execute({"scope":"following","new_title":"New"})
        self.assertEqual(result["status"],"updated")
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["GET","GET","GET","GET","POST","GET","PATCH"])

    def test_alpha2_recurrence_equivalence_is_conservative(self):
        expected=["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=2"]
        self.assertTrue(google.same_recurrence(["RRULE:COUNT=2;INTERVAL=1;FREQ=WEEKLY;WKST=MO"],expected,NOW))
        self.assertEqual(google.provider_rule("FREQ=WEEKLY;WKST=MO;BYDAY=TU;COUNT=2",NOW),expected[0][6:])
        for rule in (["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=3"],["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=2;WKST=SU"],["RRULE:FREQ=WEEKLY;BYDAY=TU;COUNT=2","EXDATE:20261208T150000Z"]):
            self.assertFalse(google.same_recurrence(rule,expected,NOW))

class LiveBetaThreeRegressionTests(unittest.IsolatedAsyncioTestCase):
    def test_split_uses_actual_eight_count(self):
        start=datetime(2026,12,10,15,tzinfo=TZ)
        pivot=datetime(2026,12,24,15,tzinfo=TZ)
        parent={"start":{"dateTime":start.isoformat(),"timeZone":"Europe/Budapest"},
                "recurrence":["RRULE:FREQ=WEEKLY;COUNT=8;BYDAY=TH"]}
        before,after=google.split_rules(parent,pivot,2,{"action":"update"},pivot.replace(hour=11))
        self.assertIn("COUNT=2",before[0])
        self.assertIn("COUNT=6",after[0])

    async def test_missing_split_identity_rejected_before_provider_read(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        token=mutation.calendar_user_text.set("December 24-től kezdve nevezd át a Test eseménysorozatot Új névre a naptárban!")
        try:
            with self.assertRaisesRegex(ValueError,"alkalomazonosítás"):
                await mutation.edit_event(None,entity,{"action":"update","scope":"following",
                    "title":"Test","date":"2026-12-31","new_title":"Új"},NOW,google=object())
            entity.async_get_events.assert_not_awaited()
        finally:
            mutation.calendar_user_text.reset(token)

    async def test_recurring_delete_without_structured_scope_has_no_write(self):
        event,_ = fixture()
        event.recurrence_id = "instance"
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[event]))
        with patch.object(google, "patch_google_event", new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
            with self.assertRaisesRegex(ValueError, "strukturált hatókört"):
                await mutation.edit_event(None, entity, {"action":"delete",
                    "title":"Test","date":"2026-12-01"}, NOW, google=object())
            backend.assert_not_awaited()

    def test_literal_named_question_and_compound_exclusion(self):
        self.assertEqual(agenda.agenda_args("Mikor lesznek a Recall teszt események a naptárban?",NOW),
                         {"period":"search","title":"recall teszt"})
        self.assertIsNone(agenda.agenda_args("Mikor lesznek a Recall teszt események a naptárban, és kapcsold fel a lámpát!",NOW))
        self.assertIsNone(agenda.agenda_args("Mikor lesznek a következő események a naptárban?",NOW))


class BetaFiveRegressionTests(unittest.TestCase):
    def test_explicit_days(self):
        for question, expected in [
            ("Mi van a naptárban december 17-én?", "2026-12-17"),
            ("Mi van a naptárban 2026. december 17-én?", "2026-12-17"),
            ("Mi van a naptárban december 16-án?", "2026-12-16"),
        ]:
            with self.subTest(question=question):
                self.assertEqual(agenda.agenda_args(question, NOW),
                    {"period":"day","date":expected})

    def test_named_query_without_calendar_word(self):
        self.assertEqual(agenda.agenda_args("Mikor lesznek a Recall teszt események?", NOW),
                         {"period":"search","title":"recall teszt"})

    def test_named_two_months(self):
        self.assertEqual(agenda.agenda_args("Mikor lesznek a Recall teszt események a következő két hónapban?", NOW),
                         {"period":"range","start_date":"2026-12-01",
                          "last_day_inclusive":"2027-01-31","title":"recall teszt"})

    def test_single_day_inclusive_window(self):
        start, end = logic.query_window("range", NOW, start_date="2026-12-17", end_date="2026-12-18")
        self.assertEqual((end.date()-start.date()).days, 1)

    def test_no_interception_of_compound_action(self):
        self.assertIsNone(agenda.agenda_args("Mikor lesznek a Recall teszt események, és kapcsold fel a lámpát!",NOW))


class BetaSevenMutationTests(unittest.IsolatedAsyncioTestCase):
    async def test_short_original_time_and_move_preserves_duration(self):
        e,_ = fixture()
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]))
        with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
            await mutation.edit_event(None,entity,{"action":"update","title":"Test","date":"2026-12-01",
                "original_start":"08:00","new_start":"15:00"},NOW,google=object())
            self.assertEqual(backend.call_args.args[4],NOW.replace(hour=15))
            self.assertEqual(backend.call_args.args[5],NOW.replace(hour=16))

    async def test_preflight_failure_then_single_write(self):
        e,_ = fixture()
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]),async_delete_event=AsyncMock())
        token = mutation.calendar_turn.set({})
        args = {"action":"delete","title":"Test","date":"2026-12-01"}
        try:
            with self.assertRaises(ValueError):
                await mutation.edit_event(None,entity,{**args,"original_start":"25:00"},NOW)
            self.assertFalse(mutation.calendar_turn.get().get("write_attempted"))
            await mutation.edit_event(None,entity,{**args,"original_start":"08:00"},NOW)
            with self.assertRaises(ValueError):
                await mutation.edit_event(None,entity,args,NOW)
            entity.async_delete_event.assert_awaited_once()
        finally:
            mutation.calendar_turn.reset(token)

    async def test_unknown_write_outcome_blocks_retry(self):
        e,_ = fixture()
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]),async_delete_event=AsyncMock(side_effect=TimeoutError()))
        token = mutation.calendar_turn.set({})
        args = {"action":"delete","title":"Test","date":"2026-12-01"}
        try:
            with self.assertRaises(TimeoutError):
                await mutation.edit_event(None,entity,args,NOW)
            with self.assertRaises(ValueError):
                await mutation.edit_event(None,entity,args,NOW)
            entity.async_delete_event.assert_awaited_once()
        finally:
            mutation.calendar_turn.reset(token)

    def test_dst_local_time_rejected(self):
        for day in (date(2026,3,29),date(2026,10,25)):
            with self.assertRaises(ValueError):
                mutation.parse_bound("02:30",day,TZ)



class BetaEightSafetyTests(unittest.TestCase):
    def test_write_kind_cannot_change(self):
        token=mutation.calendar_turn.set({})
        try:
            mutation.ensure_calendar_write_allowed("update")
            with self.assertRaises(ValueError):
                mutation.ensure_calendar_write_allowed("create")
            with self.assertRaises(ValueError):
                mutation.ensure_calendar_write_allowed("delete")
            mutation.ensure_calendar_write_allowed("update")
            mutation.reserve_calendar_write()
            with self.assertRaises(ValueError):
                mutation.ensure_calendar_write_allowed("update")
        finally:
            mutation.calendar_turn.reset(token)

    def test_confirmation_cannot_be_replayed_in_same_turn(self):
        hass=types.SimpleNamespace(data={})
        parent={"id":"master","etag":"v1","summary":"Test","iCalUID":"uid"}
        token=mutation.calendar_turn.set({"conversation_id":"c","device_id":"d"})
        utterance=mutation.calendar_user_text.set("Töröld a teljes Test sorozatot!")
        try:
            for _ in range(2):
                with self.assertRaises(ValueError):
                    mutation.require_series_delete_confirmation(hass,"cal",parent,"calendar.test")
            self.assertFalse(mutation.calendar_turn.get().get("write_attempted"))
            self.assertIsNone(mutation.take_series_delete_confirmation(hass, "confirm"))
            mutation.calendar_turn.set({"conversation_id":"c","device_id":"d"})
            mutation.calendar_user_text.set("Igen!")
            self.assertTrue(mutation.take_series_delete_confirmation(hass, "confirm")[1])
            self.assertIsNone(mutation.take_series_delete_confirmation(hass, "confirm"))
        finally:
            mutation.calendar_user_text.reset(utterance)
            mutation.calendar_turn.reset(token)


class BetaNineAgendaTests(unittest.TestCase):
    def test_all_months_all_possessive_forms_and_year_rollover(self):
        from calendar import monthrange
        for year in (2026, 2027, 2028):
            for current in (1, 6, 12):
                now = NOW.replace(year=year, month=current, day=2)
                for name, month in agenda._MONTHS.items():
                    y = year + (month < current)
                    expected = {"period":"range", "start_date":date(y,month,1).isoformat(),
                        "last_day_inclusive":date(y,month,monthrange(y,month)[1]).isoformat()}
                    for noun in ("programjaink", "programjaim", "programjaitok", "programok", "eseményeink", "események"):
                        with self.subTest(now=now, month=name, noun=noun):
                            self.assertEqual(agenda.agenda_args(f"Milyen {noun} vannak {name}?", now), expected)

    def test_explicit_year_and_leap_month(self):
        self.assertEqual(agenda.agenda_args("Milyen programjaink vannak 2028. februárban?",NOW),
            {"period":"range","start_date":"2028-02-01","last_day_inclusive":"2028-02-29"})

    def test_short_dates_and_same_day_interval(self):
        for phrase in ("Mi van a naptárban 17-én?", "Mi van beírva a naptárba 17-ére?", "Milyen programjaink vannak 17-én?"):
            with self.subTest(phrase=phrase):
                self.assertEqual(agenda.agenda_args(phrase,NOW),{"period":"day","date":"2026-12-17"})
        for now, day in ((NOW.replace(day=20),"2027-01-17"),(NOW.replace(month=4,day=2),"2026-04-17")):
            self.assertEqual(agenda.agenda_args("Mi van a naptárban 17-én?",now)["date"],day)
        self.assertEqual(agenda.agenda_args("Mi van a naptárban december 17-től december 17-ig?",NOW),
            {"period":"range","start_date":"2026-12-17","last_day_inclusive":"2026-12-17"})
        self.assertEqual(agenda.agenda_args("Mi van a naptárban december 30-tól január 3-ig?",NOW),
            {"period":"range","start_date":"2026-12-30","last_day_inclusive":"2027-01-03"})
        self.assertIsNone(agenda.agenda_args("Mi van a naptárban december 18-tól december 16-ig?",NOW))
        self.assertIsNone(agenda.agenda_args("Mi van a naptárban 32-én?",NOW))

    def test_named_event_singular_plural_existence(self):
        for text in ("Mikor lesz a próba esemény?", "Mikor lesznek a próba események?", "Van még próba nevű esemény a naptárban?"):
            with self.subTest(text=text):
                self.assertEqual(agenda.agenda_args(text,NOW),{"period":"search","title":"próba"})

    def test_named_event_qualifiers_are_not_literal_titles(self):
        for question in (
            "Mikor lesz holnap a naptáramban a Nabu 869644 egyszeri próba nevű esemény?",
            "Mikor lesz holnap a családi ebéd esemény?",
            "Mikor lesz a naptáramban a fogorvos esemény?",
            "Mikor lesz a holnapi szerviz esemény?",
            "Mikor lesz január 20-án a próba esemény?",
            "Mikor lesz szerdán a próba esemény?",
            "Van még holnap a próba nevű esemény a naptárban?",
            "Mikor lesznek holnap a próba események a következő két hónapban?",
        ):
            with self.subTest(question=question):
                self.assertIsNone(agenda.agenda_args(question,NOW))
        self.assertEqual(agenda.agenda_args("Mikor lesz a családi ebéd nevű esemény?", NOW),
                         {"period":"search", "title":"családi ebéd"})

    def test_does_not_intercept_mixed_noncalendar_or_memory_requests(self):
        for text in ("Milyen programjaink vannak januárban, és hány fok van a nappaliban?",
            "Milyen programok lesznek januárban a tévében?", "Milyen idő lesz januárban?",
            "Mi a kedvenc italom?", "Jegyezd meg, hogy januárban lesz egy próba esemény!",
            "Töröld a holnapi próba eseményt!", "Kapcsold fel a lámpát!",
            "Mikor lesz a próba esemény, és hány fok van a nappaliban?",
            "Mikor lesznek a következő események a naptárban?"):
            with self.subTest(text=text):
                self.assertIsNone(agenda.agenda_args(text,NOW))

    def test_verified_result_rejects_wrong_period_window_title_and_missing_calendar(self):
        args={"period":"range","start_date":"2027-01-01","last_day_inclusive":"2027-01-31"}
        correct={"period":"range","range_start":"2027-01-01T00:00:00+01:00",
            "range_end":"2027-02-01T00:00:00+01:00","title_filter":None,
            "calendars_queried":["calendar.a","calendar.b"],"calendars_failed":[],"events":[],"event_count":0}
        self.assertTrue(agenda.agenda_result_matches(args,correct,NOW,["calendar.a","calendar.b"]))
        for change in ({"period":"next"},{"range_start":"2026-12-01T00:00:00+01:00"},
                       {"range_end":"2027-01-16T00:00:00+01:00"},{"title_filter":"Recall teszt"},
                       {"calendars_queried":["calendar.a"]},{"event_count":1}):
            with self.subTest(change=change):
                self.assertFalse(agenda.agenda_result_matches(args,{**correct,**change},NOW,["calendar.a","calendar.b"]))
        partial={**correct,"calendars_queried":["calendar.a"],"calendars_failed":["calendar.b"]}
        self.assertTrue(agenda.agenda_result_matches(args,partial,NOW,["calendar.a","calendar.b"]))
        self.assertIn("hiányos",agenda.format_agenda(partial,TZ))

class Alpha32GoogleCreateTests(unittest.IsolatedAsyncioTestCase):
    setUp = HTTPTests.setUp
    reply = HTTPTests.reply
    plan = HTTPTests.plan

    def set_response(self, all_day=False):
        from unittest.mock import patch
        fixed_id="0123456789abcdef0123456789abcdef"
        p=patch.object(google,"uuid4",return_value=types.SimpleNamespace(hex=fixed_id))
        p.start()
        self.addCleanup(p.stop)
        start,end=(NOW.date(),NOW.date()+timedelta(days=2)) if all_day else (NOW,NOW+timedelta(hours=1))
        key="date" if all_day else "dateTime"
        item={"id":fixed_id,"summary":"Próba","status":"confirmed","start":{key:start.isoformat()},"end":{key:end.isoformat()}}
        return item,start,end

    async def test_single_post_and_exact_confirmation(self):
        item,start,end=self.set_response()
        self.plan(self.reply(200,item))
        result=await google.create_google_event(None,self.target,"Próba",start,end)
        self.assertEqual(result["status"],"created")
        self.assertFalse(result["recovered_by_readback"])
        self.assertTrue(result["ha_sync_confirmed"])
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["POST"])
        self.assertEqual(self.session.request.call_args.kwargs["json"],{k:v for k,v in item.items() if k!="status"})
        self.coordinator.async_refresh.assert_awaited_once()

    async def test_all_day_exclusive_end(self):
        item,start,end=self.set_response(all_day=True)
        self.plan(self.reply(201,item))
        result=await google.create_google_event(None,self.target,"Próba",start,end)
        self.assertEqual(result["status"],"created")
        self.assertEqual(self.session.request.call_args.kwargs["json"]["end"],{"date":end.isoformat()})

    async def test_timeout_readback_same_id_no_second_post(self):
        item,start,end=self.set_response()
        self.plan(TimeoutError(),self.reply(200,item))
        result=await google.create_google_event(None,self.target,"Próba",start,end)
        self.assertTrue(result["recovered_by_readback"])
        calls=self.session.request.call_args_list
        self.assertEqual([c.args[0] for c in calls],["POST","GET"])
        self.assertTrue(calls[1].args[1].endswith("/"+item["id"]))
        self.assertEqual(calls[0].kwargs["json"]["id"],item["id"])

    async def test_conflict_readback_exact_match(self):
        item,start,end=self.set_response()
        self.plan(self.reply(409),self.reply(200,item))
        result=await google.create_google_event(None,self.target,"Próba",start,end)
        self.assertTrue(result["recovered_by_readback"])
        self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["POST","GET"])

    async def test_unknown_outcome_blocks_retry(self):
        item,start,end=self.set_response()
        self.plan(TimeoutError(),self.reply(404))
        turn=mutation.calendar_turn.set({})
        try:
            with self.assertRaisesRegex(ValueError,"nem igazolt"):
                await google.create_google_event(None,self.target,"Próba",start,end)
            with self.assertRaisesRegex(ValueError,"további naptárírás"):
                await google.create_google_event(None,self.target,"Próba",start,end)
            self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["POST","GET"])
        finally:
            mutation.calendar_turn.reset(turn)

    async def test_wrong_readback_never_accepted(self):
        item,start,end=self.set_response()
        for changed in ({"id":"other"},{"summary":"Más"},{"status":"cancelled"},{"end":item["start"]},{"recurrence":["RRULE:FREQ=DAILY"]}):
            with self.subTest(changed=changed):
                self.session.request.reset_mock()
                self.plan(TimeoutError(),self.reply(200,{**item,**changed}))
                with self.assertRaisesRegex(ValueError,"nem igazolt"):
                    await google.create_google_event(None,self.target,"Próba",start,end)
                self.assertEqual([c.args[0] for c in self.session.request.call_args_list],["POST","GET"])

    async def test_sync_failure_does_not_retry_confirmed_post(self):
        item,start,end=self.set_response()
        self.coordinator.async_refresh.side_effect=RuntimeError("HA offline")
        self.plan(self.reply(200,item))
        result=await google.create_google_event(None,self.target,"Próba",start,end)
        self.assertEqual(result["status"],"created")
        self.assertFalse(result["ha_sync_confirmed"])
        self.assertEqual(self.session.request.call_count,1)

if __name__ == "__main__":
    unittest.main(verbosity=2)

class MainCalendarRegression(unittest.IsolatedAsyncioTestCase):
    async def test_timed_to_all_day_uses_selected_event_local_day(self):
        event, _ = fixture()
        event.start = datetime(2026, 12, 2, 19, tzinfo=TZ)
        event.end = event.start + timedelta(minutes=30)
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[event]))
        args = dict(action="update",scope="single",title="Test",date="2026-12-02",
                    calendar="calendar.test",event_uid=event.uid,event_type="all_day")
        with patch.object(google,"patch_google_event",new_callable=AsyncMock,
                          return_value={"status":"updated"}) as backend:
            for patch_fields in ({}, {"new_start":"2026-12-02T18:00:00Z",
                                      "new_end":"2026-12-03T19:00:00+01:00"}):
                result = await mutation.edit_event(None,entity,{**args,**patch_fields},NOW,google=object())
                self.assertTrue(result["verified_write"])
                self.assertEqual(backend.await_args.args[4:6], (date(2026,12,2), date(2026,12,3)))
            backend.reset_mock()
            with self.assertRaises(ValueError):
                await mutation.edit_event(None,entity,{**args,"new_start":"2026-12-03T00:00:00Z"},
                                          NOW,google=object())
            backend.assert_not_awaited()

    async def test_series_clock_change_cannot_use_another_occurrences_date(self):
        event, _ = fixture()
        event.start = datetime(2026, 12, 2, 11, tzinfo=TZ)
        event.end = event.start + timedelta(hours=1)
        event.recurrence_id = "instance"
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[event]))
        args = dict(action="update",scope="series",title="Test",date="2026-12-02",
                    calendar="calendar.test",event_uid=event.uid,new_start="2026-12-16T15:00:00+01:00")
        with patch.object(google,"patch_google_event",new_callable=AsyncMock,
                          return_value={"status":"updated"}) as backend:
            with self.assertRaisesRegex(ValueError, "külön kért dátummódosítással"):
                await mutation.edit_event(None,entity,args,NOW,google=object())
            backend.assert_not_awaited()
            await mutation.edit_event(None,entity,{**args,"move_series_date":True},NOW,google=object())
            backend.assert_awaited_once()

    async def test_only_grounded_same_day_conversion(self):
        event,_ = fixture()
        event.start = date(2026,12,2)
        event.end = date(2026,12,3)
        entity = types.SimpleNamespace(async_get_events=AsyncMock(return_value=[event]))
        args = dict(action="update",scope="single",title="Test",date="2026-12-02",
                    calendar="calendar.test",event_uid=event.uid,event_type="timed",
                    new_start="2026-12-02T19:00:00+01:00")
        with patch.object(google,"patch_google_event",new_callable=AsyncMock,return_value={"status":"updated"}) as backend:
            await mutation.edit_event(None,entity,args,NOW,google=object())
            start,end=backend.await_args.args[4:6]
            self.assertEqual(end-start,timedelta(minutes=30))
            backend.reset_mock()
            for overrides in ({"event_type":"all_day"}, {"event_uid":"other"},
                              {"new_start":"2026-12-03T19:00:00+01:00"}):
                with self.assertRaises(ValueError):
                    await mutation.edit_event(None,entity,{**args,**overrides},NOW,google=object())
            backend.assert_not_awaited()
