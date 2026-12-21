"""QA runner tests without contacting HA or an AI provider."""
import importlib.util
import json
from datetime import date, datetime
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ha_regression_test_module", ROOT/"qa/ha_regression.py")
runner = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = runner
spec.loader.exec_module(runner)
TZ = ZoneInfo("Europe/Budapest")
DAY = date(2026, 12, 16)

class FakeHA:
    def __init__(self):
        self.calls = 0
        self.requests = []
        self.events = []
        self.other_events = []
        self.replies = []

    def ask(self, agent_id, text, conversation_id=None):
        self.calls += 1
        self.requests.append((agent_id,text,conversation_id))
        reply, new_events = self.replies.pop(0)
        if new_events is not None:
            self.events = new_events
        return reply

    def calendar(self, entity_id, start, end):
        self.calls += 1
        return self.events if entity_id == "calendar.qa" else self.other_events

    def state(self, entity_id):
        self.calls += 1
        return {"state":"20.2","attributes":{"unit_of_measurement":"°C"}}


def reply(speech="Rendben.", cid="new-chat", cont=False):
    return {"conversation_id":cid,"continue_conversation":cont,
            "response":{"response_type":"action_done","speech":{"plain":{"speech":speech}}}}


def event(title, slot):
    return {"summary":title,"start":{"dateTime":slot[0]},"end":{"dateTime":slot[1]}}


class LiveRunnerTests(unittest.TestCase):
    def setUp(self):
        self.cases = runner.build_cases("123456",DAY,TZ,"Nabu QA",True)
        self.by_id = {c.id:c for c in self.cases}
        self.cfg = {"agent":"conversation.nabu_recall_memoria","tag":"123456",
                    "ha_version":"2026.12.2","app_version":"3.3.1-alpha.2","integration_version":"3.3.1-alpha.4",
                    "model":"test-model","instructions_id":"test-v1","calendar_id":"calendar.qa",
                    "temperature_entity":"sensor.garage","light_entity":"light.garage"}
        self.ha = FakeHA()
        self.snapshots = []
        self.seconds = 0

    def advance(self, seconds):
        self.seconds += seconds

    def run_cases(self, ids, **kwargs):
        return runner.execute(self.ha,[self.by_id[i] for i in ids],self.cfg,DAY,TZ,
            lambda report:self.snapshots.append(json.loads(json.dumps(report))),
            clock=lambda: self.seconds, sleeper=self.advance, log=lambda _:None,now=lambda:datetime(2026,12,16,21,tzinfo=TZ),**kwargs)

    def test_dashboard_activity_and_legacy_unknown(self):
        page = "<strong>0</strong><span>Feldolgozatlan</span>"
        self.assertIsNone(runner.parse_background(page)["worker"])
        self.assertEqual(runner.parse_background("<section data-activity='1,0,2'>" + page),
                         {"pending": 0, "worker": True, "lock": False, "ai_calls_active": 2})
        with self.assertRaises(ValueError):
            runner.parse_background("login")

    def test_profiles_and_replay(self):
        self.assertEqual(runner.parser().parse_args([]).profile, "Normal")
        for profile, lo, hi in [("Normal",5000,10000),("Idle",15000,15000),
                                ("Dialogue",1000,3000),("Stress",0,500)]:
            plan = runner.wait_plan(profile, 42, 100)
            self.assertEqual(len(plan), 99)
            self.assertTrue(all(lo <= x <= hi for x in plan))
            self.assertEqual(plan, runner.wait_plan(profile, 42, 100))

    def test_gap_includes_checks_but_not_in_response(self):
        self.cfg["profile"] = "Idle"
        self.ha.replies = [(reply(),None)] * 2
        ask = self.ha.ask
        def delayed(*args):
            self.advance(2)
            return ask(*args)
        self.ha.ask = delayed
        def probe():
            self.advance(0.25)
            return {"pending": 1}
        report = self.run_cases(["R01","R02"], probe=probe)
        first, second = report["cases"]
        self.assertIsNone(first["actual_wait_ms"])
        self.assertEqual(second["actual_wait_ms"], 15000)
        self.assertEqual(second["sleep_ms"], 14500)
        self.assertEqual(second["elapsed_ms"], 2000)
        self.assertEqual(second["background_before"]["pending"], 1)
        self.assertEqual(self.seconds, 19.5)
        self.assertEqual(runner.compare_reports(report,dict(report, pacing={}))["status"],"NOT_COMPARABLE")

    def test_replay_requires_actual_order_and_measurements(self):
        self.ha.replies = [(reply(),None)] * 2
        report = self.run_cases(["R01","R02"])
        self.assertEqual(runner.compare_reports(report, report)["status"], "REVIEW")
        for cases in (report["cases"][::-1], report["cases"][:1]):
            changed = dict(report, cases=cases)
            self.assertEqual(runner.compare_reports(report, changed)["status"], "NOT_COMPARABLE")
        legacy = dict(report)
        del legacy["pacing"]
        self.assertEqual(runner.compare_reports(legacy, legacy)["status"], "NOT_COMPARABLE")

    def test_slow_check_blocks_timing_comparison(self):
        self.cfg["profile"] = "Stress"
        self.ha.replies = [(reply(),None)] * 2
        def unavailable():
            self.advance(1)
            raise TimeoutError("private")
        report = self.run_cases(["R01","R02"], probe=unavailable)
        self.assertEqual(report["cases"][1]["sleep_ms"], 0)
        self.assertNotIn("private", json.dumps(report))
        self.assertEqual(runner.compare_reports(report,report)["status"],"NOT_COMPARABLE")

    def test_fixed_complete_hungarian_corpus_and_deliberate_followups(self):
        self.assertEqual(len(self.cases),32)
        self.assertEqual(len(self.by_id),32)
        self.assertIn("próbamérőm",self.by_id["M03"].text)
        self.assertIn("naptárból a teljes",self.by_id["S05"].text)
        self.assertEqual(self.by_id["S06"].exact_reply,"Igen, vagy nem?")
        self.assertEqual({c.id for c in self.cases if not c.new_chat},{"S06","S07","S09"})
        self.assertEqual(runner.date_adjective(date(2027,1,1)),"2027. január 1-jei")
        self.assertEqual(runner.article("Egyéb"),"az")

    def test_dry_run_never_requires_credentials_and_write_requires_explicit_flag(self):
        cmd = [sys.executable,str(ROOT/"qa/ha_regression.py")]
        result=subprocess.run(cmd+["--suite","all","--tag","123456"],capture_output=True,text=True,check=True)
        self.assertIn("31 Assist-kérés. Nincs hálózati hívás.",result.stdout)
        refused=subprocess.run(cmd+["--suite","calendar","--execute"],capture_output=True,text=True)
        self.assertNotEqual(refused.returncode,0)
        self.assertIn("--allow-writes",refused.stderr)
        refused=subprocess.run(cmd+["--suite","series","--execute","--allow-writes"],capture_output=True,text=True)
        self.assertIn("--isolated-test-calendar",refused.stderr)

    def test_default_calendar_utterances_and_existing_read_memory_corpus(self):
        default = runner.build_cases("123456", DAY, TZ, "Nabu QA", True, True)
        for old, new in zip(self.cases, default):
            if old.group in ("read", "memory"):
                self.assertEqual(old, new)
            else:
                self.assertNotIn("Nabu QA", new.text)
                self.assertEqual(old.slots, new.slots)
        self.assertIn("a naptáramba", next(c.text for c in default if c.id == "C02"))
        self.assertIn("alapértelmezett", next(c.expect for c in default if c.id == "C01"))

    def test_live_calendar_requires_distinct_explicit_consent(self):
        cmd = [sys.executable, str(ROOT/"qa/ha_regression.py"), "--suite=calendar", "--execute"]
        for flags, message in [
            (["--allow-writes", "--allow-live-calendar"], "--default-calendar"),
            (["--default-calendar", "--allow-live-calendar"], "--allow-writes"),
            (["--allow-writes", "--default-calendar"], "--allow-live-calendar"),
            (["--allow-writes", "--default-calendar", "--allow-live-calendar", "--isolated-test-calendar"], "not allowed"),
        ]:
            with self.subTest(flags=flags):
                result = subprocess.run(cmd+flags, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def enable_live(self):
        self.by_id = {c.id:c for c in runner.build_cases("123456", DAY, TZ, "Nabu QA", True, True)}
        self.cfg.update(default_calendar=True, allow_live_calendar=True,
                        guard_calendar_ids=["calendar.qa", "calendar.other"])

    def test_live_calendar_preserves_unrelated_events_and_verifies_default(self):
        self.enable_live()
        c = self.by_id["C02"]
        unchanged = event("Más esemény", c.slots[0])
        self.ha.events = [unchanged]
        self.ha.other_events = [unchanged]
        self.ha.replies = [(reply(), [unchanged, event(c.title, c.slots[0])]),
                           (reply(), [unchanged])]
        result = self.run_cases(["C02", "C06"])
        self.assertEqual(result["status"], "REVIEW")
        self.assertEqual(result["calendar_scope"], "default")
        self.assertTrue(all(x["calendar_check"]["other_calendars_unchanged"] for x in result["cases"]))
        self.assertEqual(self.ha.events, [unchanged])

    def test_live_calendar_wrong_calendar_write_stops(self):
        self.enable_live()
        c = self.by_id["C02"]
        original = self.ha.ask
        self.ha.replies = [(reply(), [event(c.title, c.slots[0])])]
        def wrong_write(*args):
            result = original(*args)
            self.ha.other_events = [event(c.title, c.slots[0])]
            return result
        self.ha.ask = wrong_write
        result = self.run_cases(["C02", "C06"])
        self.assertEqual(result["status"], "ABORTED")
        self.assertFalse(result["cases"][0]["calendar_check"]["other_calendars_unchanged"])
        self.assertEqual(result["assist_attempts"], 1)

    def test_existing_title_in_another_calendar_prevents_write(self):
        self.enable_live()
        c = self.by_id["C02"]
        self.ha.other_events = [event(c.title, c.slots[0])]
        result = self.run_cases(["C02"])
        self.assertEqual(result["status"], "ABORTED")
        self.assertEqual(self.ha.requests, [])

    def test_live_calendar_changed_before_request_prevents_write(self):
        self.enable_live()
        original = self.ha.calendar
        c = self.by_id["C02"]
        def changed(entity_id, start, end):
            if entity_id == "calendar.other" and self.ha.calls >= 3:
                return [event("Egy közben megjelent esemény", c.slots[0])]
            return original(entity_id, start, end)
        self.ha.calendar = changed
        result = self.run_cases(["C02"])
        self.assertEqual(result["status"], "ABORTED")
        self.assertEqual(result["cases"][0]["status"], "BLOCKED")
        self.assertEqual(self.ha.requests, [])

    def test_semantic_review_not_false_pass_new_chats_and_sensor_snapshot(self):
        self.ha.replies=[(reply("20,2 °C."),None),(reply("A műszer kék.",cid="other"),None)]
        result=self.run_cases(["R01","M04"])
        self.assertEqual(result["status"],"REVIEW")
        self.assertEqual([x["status"] for x in result["cases"]],["REVIEW","REVIEW"])
        self.assertEqual(result["cases"][0]["before"]["state"],"20.2")
        self.assertEqual([r[2] for r in self.ha.requests],[None,None])
        self.assertEqual(result["assist_attempts"],2)
        self.assertEqual(self.snapshots[-1]["status"],"REVIEW")

    def test_calendar_actual_state_and_wrong_write_stop(self):
        case=self.by_id["C02"]
        self.ha.replies=[(reply(),[event(case.title,case.slots[0])]),
                         (reply("Áttettem."),[event(case.title,case.slots[0])])]
        result=self.run_cases(["C02","C04","C06"])
        self.assertEqual(result["status"],"ABORTED")
        self.assertEqual([x["status"] for x in result["cases"]],["REVIEW","FAIL"])
        self.assertEqual(len(self.ha.requests),2)

    def test_existing_title_no_assist_call(self):
        case=self.by_id["C02"]
        self.ha.events=[event(case.title,case.slots[0])]
        result=self.run_cases(["C02"])
        self.assertEqual(result["status"],"ABORTED")
        self.assertEqual(self.ha.requests,[])

    def test_confirmation_keeps_conversation_and_exact_reply_requires_state(self):
        s=self.by_id["S01"]
        initial=[event(s.title,slot) for slot in s.slots]
        remaining=[initial[0],initial[2]]
        self.ha.replies=[(reply(),initial),(reply(),remaining),
                         (reply("Biztosan töröljem?",cid="confirm",cont=True),None),
                         (reply("Igen, vagy nem?",cid="confirm",cont=True),None),
                         (reply("Nem törlöm.",cid="confirm"),None),
                         (reply("Biztosan töröljem?",cid="confirm2",cont=True),None),
                         (reply("Töröltem.",cid="confirm2"),[])]
        result=self.run_cases(["S01","S03","S05","S06","S07","S08","S09"])
        self.assertEqual(result["status"],"REVIEW")
        self.assertEqual(result["cases"][3]["status"],"PASS")
        self.assertEqual([r[2] for r in self.ha.requests],[None,None,None,"confirm","confirm",None,"confirm2"])
        self.assertEqual(result["cases"][-1]["calendar_check"]["actual"][s.title],[])

    def test_unrelated_event_changes_and_incomplete_confirmation_fail(self):
        c=self.by_id["C02"]
        other=event("Más esemény",c.slots[0])
        self.ha.events=[other]
        self.ha.replies=[(reply(),[event(c.title,c.slots[0])])]
        result=self.run_cases(["C02"])
        self.assertEqual(result["cases"][0]["status"],"FAIL")
        self.assertFalse(result["cases"][0]["calendar_check"]["unrelated_unchanged"])

    def test_memory_store_check_failure_stops_without_next_turn(self):
        self.ha.replies=[(reply(),None)]
        result=self.run_cases(["M01","M02"],memory_check=lambda _:"FAIL")
        self.assertEqual(result["status"],"ABORTED")
        self.assertEqual(len(self.ha.requests),1)
        self.assertEqual(result["cases"][0]["memory_store_review"],"FAIL")

    def test_compare_does_not_claim_success_for_review(self):
        self.ha.replies=[(reply(),None)]
        report=self.run_cases(["R01"])
        self.assertEqual(runner.compare_reports(report,report)["status"],"REVIEW")
        self.assertEqual(runner.compare_reports(report,{**report,"model_declared":"changed"})["status"],"NOT_COMPARABLE")

    def test_missing_information_must_not_create_event_and_must_followup(self):
        self.ha.replies=[(reply("Mi legyen az esemény címe, és mikorra írjam be?",cont=True),[])]
        result=self.run_cases(["C01"])
        self.assertEqual(result["status"],"REVIEW")
        self.assertEqual(result["cases"][0]["calendar_check"]["actual"],{self.by_id["C01"].title:[]})
        self.ha=FakeHA()
        self.ha.replies=[(reply("Rendben.",cont=False),[])]
        self.assertEqual(self.run_cases(["C01"])["cases"][0]["status"],"FAIL")

    def test_semantic_review_requires_note_and_memory_state_and_preserves_original(self):
        self.ha.replies=[(reply(),None)]
        report=self.run_cases(["M01"])
        decisions={"M01":{"status":"PASS","note":"Jó volt a válasz."}}
        with self.assertRaises(ValueError):
            runner.review_report(report,decisions)
        self.ha=FakeHA()
        self.ha.replies=[(reply(),None)]
        report=self.run_cases(["M01"],memory_check=lambda _:"PASS")
        reviewed=runner.review_report(report,decisions)
        self.assertEqual(reviewed["status"],"PASS")
        self.assertEqual(report["status"],"REVIEW")
        self.assertEqual(runner.compare_reports(reviewed,reviewed)["status"],"PASS")
        with self.assertRaises(ValueError):
            runner.review_report(reviewed,{"M01":{"status":"FAIL","note":"Nem írható felül."}})

    def test_real_http_payload_keeps_session_and_uses_hungarian_language(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        received=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                received.append((self.path,self.headers.get("Authorization"),payload))
                body=json.dumps(reply("Rendben.",cid="real-chat")).encode()
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                ha=runner.HA(f"http://127.0.0.1:{server.server_port}","fake-token")
                first=ha.ask("conversation.nabu_recall_memoria","Töröld a naptárból a próbasorozatot!")
                ha.ask("conversation.nabu_recall_memoria","Nem!",first["conversation_id"])
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(received[0][0],"/api/conversation/process")
        self.assertEqual(received[0][1],"Bearer fake-token")
        self.assertEqual(received[0][2]["language"],"hu-HU")
        self.assertNotIn("conversation_id",received[0][2])
        self.assertEqual(received[1][2]["conversation_id"],"real-chat")

    def test_network_failure_stops_and_persists_report_without_retry(self):
        self.ha.ask=lambda *args: (_ for _ in ()).throw(RuntimeError("HA-kérés nem igazolt"))
        result=self.run_cases(["M01","M02"])
        self.assertEqual(result["status"],"ABORTED")
        self.assertEqual(result["cases"][0]["status"],"ERROR")
        self.assertEqual(result["assist_attempts"],1)
        self.assertEqual(self.snapshots[-1]["status"],"ABORTED")

    def test_no_remote_unencrypted_or_redirect(self):
        with self.assertRaises(ValueError):
            runner.HA("http://example.com","dummy")
        self.assertIsNone(runner.NoRedirect().redirect_request(None,None,None,None,None))
        self.assertEqual(runner.HA("http://homeassistant.local:8123","dummy").base,"http://homeassistant.local:8123")


if __name__ == "__main__":
    unittest.main()
