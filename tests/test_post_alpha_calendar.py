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
    async def test_existing_delete(self):
        e,_=fixture()
        entity=types.SimpleNamespace(async_get_events=AsyncMock(return_value=[e]),async_delete_event=AsyncMock())
        result=await mutation.edit_event(None,entity,{"action":"delete","title":"Test","date":"2026-12-01"},NOW)
        entity.async_delete_event.assert_awaited_once_with(e.uid,recurrence_id=None)
        self.assertEqual(result["status"],"deleted")

if __name__ == "__main__":
    unittest.main(verbosity=2)
