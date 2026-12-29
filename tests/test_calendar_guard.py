import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

spec=importlib.util.spec_from_file_location("calendar_guard",Path(__file__).resolve().parents[1]/"custom_components/nabu_recall/calendar_guard.py")
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

class CalendarGuardTests(unittest.IsolatedAsyncioTestCase):
    def test_departure_reply_requires_one_verified_agenda_result(self):
        reference = "1" * 32
        data = {"verified_departure": reference, "items": [{"id": reference, "departure": {
            "status": "waze", "departure_at": "2026-12-29T14:43:00+01:00"}}]}
        agenda = SimpleNamespace(role="tool_result", tool_name="nabu_recall__agenda",
                                 result=SimpleNamespace(error=False, data=data))
        self.assertEqual(guard.agenda_departure_reply([agenda], "hu-HU"), "A javasolt indulás 14:43.")
        another = SimpleNamespace(role="tool_result", tool_name="nabu_recall__memory_lookup")
        self.assertIsNone(guard.agenda_departure_reply([agenda, another], "hu-HU"))
        data["verified_departure"] = "2" * 32
        self.assertIsNone(guard.agenda_departure_reply([agenda], "hu-HU"))

    def test_questions(self):
        for text in ("Mikor lesz a következő körmös?", "Mikor kell leolvasni a vízórát?", "Benne van még a próba a naptárban?"):
            self.assertTrue(guard.calendar_read_question(text))
        for text in ("Mikor lesz a következő napfogyatkozás?", "Töröld a naptárból a próbát", "Mikor született Petőfi?", "Kapcsold fel a lámpát"):
            self.assertFalse(guard.calendar_read_question(text))
    def test_fresh_results(self):
        result=lambda name,error: SimpleNamespace(role="tool_result",tool_name=name,result=SimpleNamespace(error=error))
        self.assertFalse(guard.fresh_calendar_result([]))
        self.assertFalse(guard.fresh_calendar_result([result("calendar__get_events",False)]))
        self.assertFalse(guard.fresh_calendar_result([result("nabu_recall__calendar_query",True)]))
        self.assertTrue(guard.fresh_calendar_result([result("nabu_recall__calendar_query",False)]))
        self.assertTrue(guard.has_write([result("nabu_recall__calendar_edit",False)]))
    async def test_tool_scope_restores_and_preserves_devices(self):
        original=[SimpleNamespace(name=n) for n in ("calendar__get_events","nabu_recall__calendar_query","HassTurnOn","nabu_recall__calendar_create")]
        api=SimpleNamespace(tools=original)
        class Chat:
            llm_api=api
            async def async_provide_llm_data(self,*args,**kwargs): pass
        chat=Chat()
        with self.assertRaises(RuntimeError):
            with guard.calendar_tool_scope(chat):
                await chat.async_provide_llm_data()
                self.assertEqual([t.name for t in api.tools],["nabu_recall__calendar_query","HassTurnOn","nabu_recall__calendar_create"])
                raise RuntimeError("test")
        self.assertIs(api.tools,original)
        self.assertNotIn("async_provide_llm_data",chat.__dict__)
    async def test_no_nabu_tool_keeps_native(self):
        api=SimpleNamespace(tools=[SimpleNamespace(name="calendar__get_events")])
        class Chat:
            llm_api=api
            async def async_provide_llm_data(self,*args,**kwargs): pass
        with guard.calendar_tool_scope(Chat()):
            self.assertEqual(len(api.tools),1)

    def test_successful_correction_supersedes_validation_error(self):
        def result(error):
            return SimpleNamespace(role="tool_result",tool_name="nabu_recall__calendar_edit",
                result=SimpleNamespace(error=error,data={"error":"validation"} if error else {"status":"updated"}))
        self.assertIsNone(guard.calendar_write_error([result(True),result(False)]))
        self.assertIsNotNone(guard.calendar_write_error([result(False),result(True)]))
        self.assertEqual(guard.calendar_write_error([result(True)]),"validation")

    def test_calendar_receipt_reply_uses_only_verified_facts(self):
        def result(tool, data):
            return SimpleNamespace(role="tool_result", tool_name=tool, result=SimpleNamespace(error=False, data=data))

        event = {"calendar": "calendar.qa", "title": "Agenda útvonalpróba",
                 "start": "2027-01-06T14:00:00+01:00", "end": "2027-01-06T14:30:00+01:00"}
        write = result("nabu_recall__calendar_create", {**event, "verified_write": True})
        catalog = result("nabu_recall__agenda", {"people": {}, "locations": {}})
        skipped = result("nabu_recall__agenda", {**event, "status": "calendar_saved"})
        turn = [write, catalog, skipped]
        self.assertEqual(guard.calendar_receipt_reply(turn, "hu-HU"),
                         "Beírtam a naptárba: „Agenda útvonalpróba”, 2027. 01. 06. 14:00–14:30.")
        self.assertIsNone(guard.calendar_receipt_reply([write], "hu-HU"))
        for done in (result("nabu_recall__agenda", {"item": {"destination_id": "studio"}}),
                     result("HassTurnOn", {"success": True}),
                     result("nabu_recall__calendar_query", {"events": []})):
            self.assertIsNone(guard.calendar_receipt_reply([*turn, done], "hu-HU"))
        other = result("nabu_recall__calendar_create", {**event, "title": "Másik cím", "verified_write": True})
        self.assertIsNone(guard.calendar_receipt_reply([other, skipped], "hu-HU"))
