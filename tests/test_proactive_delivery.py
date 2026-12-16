"""Offline delivery tests with simulated HA actions and entities."""
import importlib.util
import sys
import unittest
from datetime import datetime
from enum import IntFlag
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_delivery_test")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package


class Feature(IntFlag):
    ANNOUNCE = 1
    START_CONVERSATION = 2


satellite = ModuleType("homeassistant.components.assist_satellite")
satellite.AssistSatelliteEntityFeature = Feature
spec = importlib.util.spec_from_file_location(package.__name__ + ".proactive_delivery", ROOT / "proactive_delivery.py")
delivery = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {"homeassistant.components.assist_satellite": satellite}):
    spec.loader.exec_module(delivery)


class DeliveryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.task = {"id": "test", "message": "Test reminder", "recipient": "person.test"}
        self.entry = SimpleNamespace(options={
            "proactive_enabled": True, "proactive_delivery_enabled": True,
            "proactive_conversation_enabled": True,
            "proactive_recipients": {"person.test": "notify.test"},
            "proactive_satellites": ["assist_satellite.test"],
        })
        self.states = {"person.test": SimpleNamespace(state="home", attributes={"friendly_name": "Test"}),
                       "notify.test": SimpleNamespace(state="unknown"),
                       "assist_satellite.test": SimpleNamespace(state="idle", attributes={"supported_features": 3})}
        self.hass = SimpleNamespace(config=SimpleNamespace(time_zone="Europe/Budapest"),
                                    states=self.states, services=SimpleNamespace(
                                        has_service=Mock(return_value=True), async_call=AsyncMock()))
        self.clock = patch.object(delivery, "datetime", wraps=datetime)
        self.clock.start().now.return_value = datetime(2099, 1, 1, 12, tzinfo=ZoneInfo("Europe/Budapest"))
        self.addCleanup(self.clock.stop)

    async def test_disabled(self):
        self.entry.options["proactive_delivery_enabled"] = False
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "delivery_blocked")
        self.hass.services.async_call.assert_not_awaited()

    async def test_private_defaults_to_notify(self):
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        self.hass.services.async_call.assert_awaited_once_with("notify", "send_message", {"entity_id": "notify.test", "message": "Test, Test reminder", "title": "Nabu Recall"}, blocking=True)

    async def test_voice_idle(self):
        self.task["allow_shared_voice"] = True
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        self.hass.services.async_call.assert_awaited_once_with("assist_satellite", "announce", {"entity_id": "assist_satellite.test", "preannounce": False, "message": "Test, Test reminder"}, blocking=True)

    async def test_conversation_opt_in(self):
        self.task.update(allow_shared_voice=True, start_conversation=True)
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        args, kwargs = self.hass.services.async_call.call_args
        self.assertEqual(args[:2], ("assist_satellite", "start_conversation"))
        self.assertEqual(args[2]["start_message"], "Test, Test reminder")

    async def test_busy_satellite_uses_notify(self):
        self.task["allow_shared_voice"] = True
        self.states["assist_satellite.test"].state = "listening"
        await delivery.deliver(self.hass, self.entry, self.task)
        self.assertEqual(self.hass.services.async_call.call_args.args[:2], ("notify", "send_message"))

    async def test_service_failure_diagnostics_no_message_or_retry(self):
        self.task.update(allow_shared_voice=True, start_conversation=True,
                         trigger={"type":"time"}, delivery_started_at="test")
        self.hass.services.async_call.side_effect = RuntimeError("PRIVATE_MESSAGE")
        with self.assertLogs(delivery._LOGGER, level="WARNING") as logs:
            with self.assertRaises(RuntimeError):
                await delivery.deliver(self.hass, self.entry, self.task, SimpleNamespace())
        self.hass.services.async_call.assert_awaited_once()
        joined = " ".join(logs.output)
        self.assertIn("assist_satellite.ask_question", joined)
        self.assertIn("RuntimeError", joined)
        self.assertNotIn("PRIVATE_MESSAGE", joined)
        self.assertEqual(self.task["delivery_report"]["attempts"][0]["status"], "unknown")

    async def test_no_retry_after_unknown_result(self):
        self.task["allow_shared_voice"] = True
        self.hass.services.async_call.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            await delivery.deliver(self.hass, self.entry, self.task)
        self.hass.services.async_call.assert_awaited_once()

    async def test_night_uses_notify(self):
        self.task["allow_shared_voice"] = True
        delivery.datetime.now.return_value = datetime(2099, 1, 1, 23, tzinfo=ZoneInfo("Europe/Budapest"))
        await delivery.deliver(self.hass, self.entry, self.task)
        self.assertEqual(self.hass.services.async_call.call_args.args[:2], ("notify", "send_message"))

    def test_travel_message(self):
        self.task["travel_plan"] = {"travel_minutes": 48, "departure_at": "2099-01-01T15:57:00+00:00"}
        message = delivery.format_message(self.task, {"name": "Test"}, ZoneInfo("Europe/Budapest"))
        self.assertIn("48 perc", message)
        self.assertIn("16 óra 57 perc", message)


    async def test_delivery_report_matches_real_service_arguments(self):
        self.task.update(allow_shared_voice=True, trigger={"type": "travel"})
        self.hass.services.async_call.side_effect = [None, TimeoutError()]
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        report = self.task["delivery_report"]
        self.assertEqual(report["message"], self.hass.services.async_call.await_args_list[0].args[2]["message"])
        self.assertEqual([(a["channel"], a["status"]) for a in report["attempts"]], [("phone", "submitted"), ("voice", "unknown")])

    async def test_travel_both_primary_only_and_no_duplicate_phone(self):
        self.task.update(allow_shared_voice=True, trigger={"type": "travel"})
        self.entry.options["proactive_voice_both"] = True
        self.entry.options["proactive_satellites"].append("assist_satellite.other")
        self.states["assist_satellite.other"] = SimpleNamespace(state="idle", attributes={"supported_features": 3})
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        calls = self.hass.services.async_call.await_args_list
        self.assertEqual([c.args[:2] for c in calls], [("notify", "send_message"), ("assist_satellite", "announce")])
        self.assertEqual(calls[1].args[2]["entity_id"], "assist_satellite.test")

    async def test_travel_both_away_unknown_night_busy_or_private_phone_only(self):
        self.task.update(allow_shared_voice=True, trigger={"type": "travel"})
        for presence, hour, satellite_state, shared in (("not_home",12,"idle",True),
                ("unknown",12,"idle",True), ("unavailable",12,"idle",True),
                ("home",22,"idle",True), ("home",12,"listening",True), ("home",12,"idle",False)):
            with self.subTest(presence=presence, hour=hour, satellite=satellite_state, shared=shared):
                self.states["person.test"].state = presence
                self.states["assist_satellite.test"].state = satellite_state
                self.task["allow_shared_voice"] = shared
                delivery.datetime.now.return_value = datetime(2099, 1, 1, hour, tzinfo=ZoneInfo("Europe/Budapest"))
                self.hass.services.async_call.reset_mock()
                self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
                self.assertEqual(self.hass.services.async_call.await_count, 1)
                self.assertEqual(self.hass.services.async_call.call_args.args[:2], ("notify", "send_message"))

    async def test_travel_voice_failure_does_not_repeat_phone(self):
        self.task.update(allow_shared_voice=True, trigger={"type": "travel"})
        self.hass.services.async_call.side_effect = [None, TimeoutError()]
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        self.assertEqual(self.hass.services.async_call.await_count, 2)

    async def test_travel_phone_failure_does_not_prevent_voice(self):
        self.task.update(allow_shared_voice=True, trigger={"type": "travel"})
        self.hass.services.async_call.side_effect = [TimeoutError(), None]
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        self.assertEqual(self.hass.services.async_call.await_count, 2)

    async def test_travel_presence_changes_during_phone(self):
        self.task.update(allow_shared_voice=True, trigger={"type": "travel"})
        async def send(*args, **kwargs):
            self.states["person.test"].state = "not_home"
        self.hass.services.async_call.side_effect = send
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        self.assertEqual(self.hass.services.async_call.await_count, 1)

    def test_structured_travel_message_and_overdue(self):
        self.task.update(message="Indulási emlékeztető.",
            trigger={"type":"travel", "destination":"Nyugati pályaudvar", "destination_resolved":"Budapest-Nyugati railway station, Budapest, Hungary", "arrival_at":"2099-01-01T12:30:00+01:00"},
            travel_plan={"travel_minutes":34, "departure_at":"2099-01-01T11:46:00+01:00", "preparation":10})
        message = delivery.format_message(self.task, {"name":"Apa"}, ZoneInfo("Europe/Budapest"))
        for part in ("ideje készülődni", "Nyugati pályaudvar", "34 perc", "11 óra 46 perc", "12:30"):
            self.assertIn(part, message)
        self.assertNotIn("Indulási emlékeztető.", message)
        self.assertNotIn("railway station", message)
        self.assertEqual(message.count("Nyugati pályaudvar"), 1)
        self.task["travel_plan"]["departure_overdue"] = True
        self.assertIn("már elmúlt", delivery.format_message(self.task, {"name":"Apa"}, ZoneInfo("Europe/Budapest")))

    async def test_unmapped_phone_no_send(self):
        self.entry.options["proactive_recipients"] = {"person.test": ""}
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "delivery_blocked")
        self.hass.services.async_call.assert_not_awaited()

    async def test_old_profile_does_not_send(self):
        self.entry.options.pop("proactive_recipients")
        self.entry.options["proactive_people"] = {"person.test": {"notify_script": "script.old"}}
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "delivery_blocked")
        self.hass.services.async_call.assert_not_awaited()


    async def test_direct_question_snooze(self):
        self.task.update(allow_shared_voice=True, start_conversation=True,
                         trigger={"type": "time"}, delivery_started_at="dispatch")
        registry = SimpleNamespace(respond=AsyncMock(return_value=True))
        self.hass.services.async_call.side_effect = [{"sentence": "Szólj újra húsz perc múlva!"}, None]
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task, registry), "submitted")
        call = self.hass.services.async_call.await_args_list[0]
        self.assertEqual(call.args[:2], ("assist_satellite", "ask_question"))
        self.assertTrue(call.kwargs["return_response"])
        registry.respond.assert_awaited_once_with("test", "dispatch", "snooze", 20)
        self.assertIn("20 perc", self.hass.services.async_call.await_args_list[1].args[2]["message"])

    async def test_unrelated_response_no_mutation(self):
        self.task.update(allow_shared_voice=True, start_conversation=True,
                         trigger={"type": "time"}, delivery_started_at="dispatch")
        registry = SimpleNamespace(respond=AsyncMock())
        self.hass.services.async_call.return_value = {"sentence": "Kapcsold fel a lámpát!"}
        await delivery.deliver(self.hass, self.entry, self.task, registry)
        registry.respond.assert_not_awaited()
        self.hass.services.async_call.assert_awaited_once()

    async def test_reply_disabled_during_question(self):
        self.task.update(allow_shared_voice=True, start_conversation=True,
                         trigger={"type": "time"}, delivery_started_at="dispatch")
        registry = SimpleNamespace(respond=AsyncMock())
        async def answer(*args, **kwargs):
            self.entry.options["proactive_delivery_enabled"] = False
            return {"sentence": "Rendben"}
        self.hass.services.async_call.side_effect = answer
        await delivery.deliver(self.hass, self.entry, self.task, registry)
        registry.respond.assert_not_awaited()

    async def test_feedback_failure_does_not_repeat_response(self):
        self.task.update(allow_shared_voice=True, start_conversation=True,
                         trigger={"type": "time"}, delivery_started_at="dispatch")
        registry = SimpleNamespace(respond=AsyncMock(return_value=True))
        self.hass.services.async_call.side_effect = [{"sentence": "Megcsináltam"}, TimeoutError()]
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task, registry), "submitted")
        registry.respond.assert_awaited_once_with("test", "dispatch", "acknowledge", None)
        self.assertEqual(self.hass.services.async_call.await_count, 2)

    async def test_natural_acknowledgement_of_actual_question(self):
        for phrase in ("Igen!", "Rendben.", "Köszönöm!"):
            with self.subTest(phrase=phrase):
                self.task.update(allow_shared_voice=True, start_conversation=True,
                                 trigger={"type":"time"}, delivery_started_at="dispatch")
                registry = SimpleNamespace(respond=AsyncMock(return_value=True))
                self.hass.services.async_call.reset_mock()
                self.hass.services.async_call.side_effect = [{"sentence":phrase}, None]
                await delivery.deliver(self.hass, self.entry, self.task, registry)
                question = self.hass.services.async_call.await_args_list[0].args[2]["question"]
                self.assertIn("Rendben?", question)
                self.assertNotIn("mondd, hogy", question)
                registry.respond.assert_awaited_once_with("test","dispatch","acknowledge",None)

    def test_exact_reply_parser(self):
        for phrase in ("Rendben", "Igen", "Persze!", "Köszönöm.", "Értem.", "Megcsináltam", "Nyugtázom"):
            self.assertEqual(delivery.parse_reply(phrase), ("acknowledge", None))
        for phrase in ("Szólj újra húsz perc múlva!", "Szólj újra 20 perc múlva"):
            self.assertEqual(delivery.parse_reply(phrase), ("snooze", 20))
        self.assertEqual(delivery.parse_reply("Szólj újra tizenhét perc múlva!"), ("snooze", 17))
        self.assertEqual(delivery.parse_reply("Szólj újra tizenkét perc múlva!"), ("snooze", 12))
        for phrase in ("Igen?", "Rendben?", "Rendben, de mégsem", "Szólj újra 0 perc múlva",
                       "Szólj újra 121 perc múlva", "Indíts 20 perces időzítőt"):
            self.assertIsNone(delivery.parse_reply(phrase))

    def test_unreachable_delivery_warning_is_first(self):
        self.task.update(message="Vidd a jegyed!",
            trigger={"type":"travel","destination":"Nyugati pályaudvar","arrival_at":"2099-01-01T23:55:00+01:00"},
            travel_plan={"travel_minutes":115,"departure_at":"2099-01-01T22:00:00+01:00",
                         "arrival_unreachable":True,"earliest_arrival_at":"2099-01-02T00:15:00+01:00"})
        spoken=delivery.format_message(self.task,{"name":"Apa"},ZoneInfo("Europe/Budapest"))
        self.assertTrue(spoken.startswith("Apa, a kért érkezés a Waze szerint nem tartható!"))
        for part in ("Nyugati pályaudvar","115 perc","23:55","2099.01.02. 00:15","Vidd a jegyed!"):
            self.assertIn(part,spoken)


    def briefing_fixture(self, both=True):
        self.entry.options["proactive_calendars"] = ["calendar.test"]
        self.states["calendar.test"] = SimpleNamespace(state="off", attributes={"friendly_name":"Teszt naptár"})
        self.states["sensor.test"] = SimpleNamespace(state="12.5", attributes={"friendly_name":"Garázs hőmérséklet", "unit_of_measurement":"°C"})
        self.exposure = ModuleType("homeassistant.components.homeassistant")
        self.exposure.async_should_expose = Mock(return_value=True)
        patcher = patch.dict(sys.modules, {self.exposure.__name__:self.exposure})
        patcher.start()
        self.addCleanup(patcher.stop)
        briefing = {"calendar":{"entity_id":"calendar.test","day":"tomorrow"}}
        if both:
            briefing["sensor"]="sensor.test"
        self.task["trigger"]={"type":"time","briefing":briefing}
        self.task["message"]="Aktuális tájékoztatás."
        return briefing

    async def test_live_briefing_reads_at_delivery_and_reports_exact_message(self):
        self.briefing_fixture()
        self.states["sensor.test"].state="18.25"
        self.hass.services.async_call.side_effect=[
            {"calendar.test":{"events":[
                {"start":"2099-01-02T15:00:00+01:00","end":"2099-01-02T16:00:00+01:00",
                 "summary":"Új időpont", "description":"PRIVATE_DESC","location":"PRIVATE_LOCATION"},
                {"start":"2099-01-01","end":"2099-01-03","summary":"Egész napos program"},
                {"start":"2099-01-03","end":"2099-01-04","summary":"SPILLOVER"}
            ]}}, None]
        self.assertEqual(await delivery.deliver(self.hass,self.entry,self.task),"submitted")
        call, send=self.hass.services.async_call.await_args_list
        self.assertEqual(call.args[:2],("calendar","get_events"))
        self.assertEqual(call.args[2],{"entity_id":"calendar.test","start_date_time":"2099-01-02T00:00:00+01:00","end_date_time":"2099-01-03T00:00:00+01:00"})
        self.assertEqual(send.args[:2],("notify","send_message"))
        message=send.args[2]["message"]
        for expected in ("2099.01.02.","egész napos","15:00: Új időpont","18,3 °C"):
            self.assertIn(expected,message)
        for hidden in ("PRIVATE_DESC","PRIVATE_LOCATION","SPILLOVER","12,5 °C"):
            self.assertNotIn(hidden,message)
        self.assertEqual(self.task["delivery_report"]["message"],message)

    async def test_revoked_source_never_read_or_dispatched(self):
        self.briefing_fixture()
        self.exposure.async_should_expose.return_value=False
        self.assertEqual(await delivery.deliver(self.hass,self.entry,self.task),"delivery_blocked")
        self.hass.services.async_call.assert_not_awaited()

    async def test_revoked_during_calendar_read_blocks_dispatch(self):
        self.briefing_fixture()
        async def service(*args,**kwargs):
            self.exposure.async_should_expose.return_value=False
            return {"calendar.test":{"events":[]}}
        self.hass.services.async_call.side_effect=service
        self.assertEqual(await delivery.deliver(self.hass,self.entry,self.task),"delivery_blocked")
        self.hass.services.async_call.assert_awaited_once()

    async def test_configuration_change_during_read_blocks_dispatch(self):
        self.briefing_fixture(False)
        async def service(*args,**kwargs):
            self.entry.options["proactive_delivery_enabled"]=False
            return {"calendar.test":{"events":[]}}
        self.hass.services.async_call.side_effect=service
        self.assertEqual(await delivery.deliver(self.hass,self.entry,self.task),"delivery_blocked")
        self.hass.services.async_call.assert_awaited_once()

    async def test_calendar_failure_is_not_empty_and_sensor_unknown_is_not_value(self):
        self.briefing_fixture()
        self.states["sensor.test"].state="unavailable"
        self.hass.services.async_call.side_effect=[TimeoutError(),None]
        self.assertEqual(await delivery.deliver(self.hass,self.entry,self.task),"submitted")
        message=self.hass.services.async_call.await_args_list[-1].args[2]["message"]
        self.assertIn("friss programlista nem elérhető",message)
        self.assertIn("aktuális érték nem elérhető",message)
        self.assertNotIn("nincs bejegyzett program",message)
        self.assertEqual(self.hass.services.async_call.await_count,2)

    async def test_voice_policy_rechecked_after_live_read(self):
        self.briefing_fixture(False)
        self.task["allow_shared_voice"]=True
        async def service(domain,*args,**kwargs):
            if domain=="calendar":
                delivery.datetime.now.return_value=datetime(2099,1,1,23,tzinfo=ZoneInfo("Europe/Budapest"))
                return {"calendar.test":{"events":[]}}
        self.hass.services.async_call.side_effect=service
        self.assertEqual(await delivery.deliver(self.hass,self.entry,self.task),"submitted")
        self.assertEqual(self.hass.services.async_call.await_args_list[-1].args[:2],("notify","send_message"))

    async def test_numeric_sensor_only_has_no_calendar_call_and_bounds_decimal(self):
        self.briefing_fixture()
        self.task["trigger"]["briefing"]={"sensor":"sensor.test"}
        self.states["sensor.test"].state="0E-999999999"
        self.assertEqual(await delivery.deliver(self.hass,self.entry,self.task),"submitted")
        self.hass.services.async_call.assert_awaited_once()
        message=self.hass.services.async_call.await_args.args[2]["message"]
        self.assertIn("0 °C",message)
        self.assertLess(len(message),200)

    async def test_default_combined_home_away_and_quiet(self):
        self.task.update(allow_shared_voice=True, phone_and_primary=True, trigger={"type": "time"})
        for state, hour, count in (("home", 12, 2), ("not_home", 12, 1), ("home", 23, 1)):
            self.states["person.test"].state = state
            delivery.datetime.now.return_value = datetime(2099, 1, 1, hour, tzinfo=ZoneInfo("Europe/Budapest"))
            self.hass.services.async_call.reset_mock()
            self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
            self.assertEqual(self.hass.services.async_call.await_count, count)
            self.assertEqual(self.hass.services.async_call.await_args_list[0].args[:2], ("notify", "send_message"))
            if count == 2:
                self.assertEqual(self.hass.services.async_call.await_args_list[1].args[:2], ("assist_satellite", "announce"))

    async def test_briefing_natural_label_and_no_redundant_prefix(self):
        self.briefing_fixture()
        self.task["trigger"]["briefing"] = {"sensor": "sensor.test", "sensor_label": "A garázs hőmérséklete"}
        self.states["sensor.test"].state = "20.436"
        self.assertEqual(await delivery.deliver(self.hass, self.entry, self.task), "submitted")
        message = self.hass.services.async_call.await_args.args[2]["message"]
        self.assertEqual(message, "Test, a garázs hőmérséklete: 20,4 °C.")
        self.assertNotIn("Aktuális tájékoztatás", message)
