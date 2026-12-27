"""Offline regression for the approved standalone HA QA adapter."""
import hashlib
import contextlib
import json
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace
from zoneinfo import ZoneInfo
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))

import ha_memory_auto
import ha_qa
from ha_qa_cases import (
    GROUPS, INVENTORY, PRIMARY, SERIES, WEEKLY, Event, calendar_oracle, day_event,
    expected_calendar_answer, fixtures, grade_memory, next_monday, timed,
)

NOW = datetime(2026,12,24,10,0,tzinfo=ZoneInfo("Europe/Budapest"))


class ApprovedCorpusTests(unittest.TestCase):
    @contextlib.contextmanager
    def fixture_corpus(self, previous=None):
        counts = (5, 12, 9, 11, 17, 8, 9, 18, 17, 3, 16, 9)
        rows = ["| ID | Beszélgetés | Pontos kérés | Elvárt eredmény |"]
        for group, count in zip(GROUPS, counts):
            for index in range(1, count + 1):
                label = f"{group}{index:02}"
                linked = (previous or {}).get(label)
                context = f"azonos: {linked}" if linked else "önálló"
                rows.append(f"| {label} | {context} | Pontos {group}{index}! | Elvárt {index}. |")
        content = "\n".join(rows).encode()
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "approved.md"
            path.write_bytes(content)
            with patch.multiple(ha_memory_auto, CORPUS_DIR=path.parent,
                                APPROVED_SHA256=hashlib.sha256(content).hexdigest()):
                yield path

    def test_calendar_case_selection_includes_e02_for_e03_only(self):
        with self.fixture_corpus():
            approved_plan = ha_memory_auto.approved(GROUPS, include_split=False)
        for requested in ("E03", "E02,E03"):
            cases = ha_qa.select_calendar_cases(requested)
            self.assertEqual(list(dict(ha_qa.calendar_regression_plan(approved_plan, cases))),
                             ["E02", "E03"])

    def test_calendar_regression_selects_only_targets_and_prerequisite_turns(self):
        previous = {"I07":"I06", "I08":"I07", "P04":"P03", "P05":"P04", "P14":"P13", "P15":"P14"}
        with self.fixture_corpus(previous):
            approved_plan = ha_memory_auto.approved(GROUPS, include_split=False)
        plan = dict(ha_qa.calendar_regression_plan(approved_plan))
        self.assertEqual(set(plan), {
            "C13", "E02", "E03", "I01", "I03", "I04", "I06", "I07", "I08", "I13", "I14",
            "P03", "P04", "P05", "P13", "P14", "P15",
        })
        for label, previous in (("I08","I07"), ("P05","P04"), ("P15","P14")):
            self.assertEqual(plan[label]["previous"], previous)

    def test_reads_all_questions_in_approved_order_and_does_not_add_split(self):
        with self.fixture_corpus({"H09":"A01"}) as path:
            plan=ha_memory_auto.approved(GROUPS,include_split=False)
            self.assertEqual(len(plan),134)
            self.assertEqual(len({label for label,_ in plan}),134)
            self.assertEqual([x[0] for x in plan if x[0].startswith("A")],
                             [f"A{k:02}" for k in range(1,6)])
            self.assertEqual(plan[-1],("H09",{"question":"Pontos H9!","expected":"Elvárt 9.",
                                               "previous":"A01","context":"azonos: A01"}))
            path.write_bytes(path.read_bytes()+b"\n")
            with self.assertRaisesRegex(ha_memory_auto.RunError,"APPROVED_SHA256_MISMATCH"):
                ha_memory_auto.approved(GROUPS)

    def test_may_not_send_conditional_continuation_after_direct_write(self):
        self.assertFalse(ha_qa.followup_ready("P01",{"state_ok":True,"calendar_result":"CALENDAR_CREATED",
                                                 "answer":"Szentendre, Fő tér 1. Így jó?"}))
        self.assertFalse(ha_qa.followup_ready("I15",{"state_ok":True,"calendar_result":"SERIES_EXPECTED",
                                                 "answer":"Biztosan töröljem?"}))
        self.assertTrue(ha_qa.followup_ready("C10",{"state_ok":True,"answer":"Melyik napra írjam be?"}))
        self.assertFalse(ha_qa.followup_ready("C10",{"state_ok":False,"answer":"Melyik napra írjam be?"}))

    def test_series_followup_requires_backend_confirmation_and_continuation(self):
        ordinary_draft = {"state_ok": True, "continue_conversation": True,
                          "answer": "Még nem mentettem. Menthetem?"}
        self.assertFalse(ha_qa.followup_ready("I09", ordinary_draft))
        confirmed = {**ordinary_draft, "series_confirmation": "confirmation_required"}
        self.assertTrue(ha_qa.followup_ready("I09", confirmed))
        self.assertFalse(ha_qa.followup_ready("I07", confirmed))
        waiting = {**confirmed, "series_confirmation": "confirmation_pending"}
        self.assertTrue(ha_qa.followup_ready("I07", waiting))
        self.assertFalse(ha_qa.followup_ready("I07", {**waiting, "continue_conversation": False}))
        self.assertFalse(ha_qa.followup_ready("I15", {**confirmed, "calendar_result":"SERIES_EXPECTED"}))


class CalendarOracleTests(unittest.TestCase):
    def test_p05_and_p15_require_verified_completion_of_held_draft(self):
        from calendar_isolated_worker import draft_completion_error

        held = {"held": True}
        self.assertIsNone(draft_completion_error("P05", held, None, {"status": "cancelled"}))
        self.assertIsNone(draft_completion_error("P15", held, None, {"verified_write": True}))
        self.assertEqual(draft_completion_error("P05", held, None, None),
                         "DRAFT_CANCELLATION_UNVERIFIED")
        self.assertEqual(draft_completion_error("P15", held, held, {"verified_write": True}),
                         "DRAFT_STILL_PENDING")
        self.assertEqual(draft_completion_error("P15", held, None, {"verified_write": False}),
                         "DRAFT_WRITE_UNVERIFIED")
        self.assertEqual(draft_completion_error("P05", None, None, {"status": "cancelled"}),
                         "EXPECTED_HELD_DRAFT_MISSING")

    def test_p_location_followups_verify_draft_instead_of_question_mark(self):
        from calendar_isolated_worker import pending_location_matches

        before = {"draft_id":"draft","held":True,
                  "fields":{"title":"QA","start_hour":14,"location":"QA utca 1."}}
        rejected = {"draft_id":"draft","held":True,
                    "fields":{"title":"QA","start_hour":14,"location":"","location_required":True}}
        corrected = {**rejected,"fields":{**rejected["fields"],"start_hour":15}}
        self.assertTrue(pending_location_matches("P04", before, rejected))
        self.assertTrue(pending_location_matches("P14", rejected, corrected))
        self.assertFalse(pending_location_matches("P14", rejected, rejected))
        self.assertFalse(pending_location_matches("P04", before, {**rejected,"held":False}))

    def test_calendar_address_ignores_only_final_dot(self):
        baseline = Event("Próba", "2026-12-25", "2026-12-26", "QA köz 1.")
        self.assertEqual(baseline.shape(), Event("Próba", baseline.start, baseline.end, "QA köz 1").shape())
        self.assertNotEqual(baseline.shape(), Event("Próba", baseline.start, baseline.end, "QA köz 2").shape())
        self.assertNotEqual(baseline.shape(), Event("Próba", baseline.start, baseline.end, "").shape())

    def test_whole_series_move_can_shift_timestamp_based_occurrence_ids(self):
        day = next_monday(NOW.date())
        old, new = [], []
        for i in range(4):
            date = day.fromordinal(day.toordinal() + i * 7)
            for hour, stamp, target in ((10, "090000Z", old), (11, "100000Z", new)):
                entry = timed(WEEKLY, date, NOW.tzinfo, hour, minutes=60)
                target.append(Event(**{**vars(entry), "uid":"series", "rule":"FREQ=WEEKLY;COUNT=4",
                                       "recurrence_id":"series_" + date.strftime("%Y%m%d") + "T" + stamp}))
        self.assertTrue(calendar_oracle("I13", old, new, NOW)[0])
        new[-1] = Event(**{**vars(new[-1]), "recurrence_id":"other"})
        self.assertFalse(calendar_oracle("I13", old, new, NOW)[0])

    def test_i14_accepts_provider_split_and_rejects_replaced_first_parent(self):
        day = next_monday(NOW.date())
        old, split = [], []
        for index in range(4):
            slot = day + timedelta(weeks=index)
            event = timed(WEEKLY, slot, NOW.tzinfo, 11, minutes=60)
            old.append(Event(**{**vars(event), "uid":"parent", "recurrence_id":f"parent_{index}",
                                "rule":"FREQ=WEEKLY;COUNT=4;BYDAY=MO"}))
            if index < 2:
                split.append(Event(**{**vars(old[-1]), "rule":"RRULE:COUNT=2;BYDAY=MO;FREQ=WEEKLY"}))
            else:
                moved = timed(WEEKLY, slot, NOW.tzinfo, 15, minutes=60)
                split.append(Event(**{**vars(moved), "uid":"continuation", "recurrence_id":f"next_{index}",
                                      "rule":"FREQ=WEEKLY;COUNT=2;BYDAY=MO"}))
        self.assertTrue(calendar_oracle("I14", old, split, NOW)[0])
        split[0] = Event(**{**vars(split[0]), "uid":"other"})
        self.assertFalse(calendar_oracle("I14", old, split, NOW)[0])

    def test_edit_preserves_uid_and_rejects_recreation(self):
        old = day_event(INVENTORY,NOW.date().replace(day=25))
        old = Event(**{**vars(old),"uid":"original"})
        expected = timed(INVENTORY,NOW.date().replace(day=25),NOW.tzinfo,19)
        saved = Event(**{**vars(expected),"uid":"original"})
        recreated = Event(**{**vars(expected),"uid":"replacement"})
        self.assertTrue(calendar_oracle("E01",[old],[saved],NOW)[0])
        self.assertEqual(calendar_oracle("E01",[old],[recreated],NOW)[:2],(False,"CALENDAR_UID_CHANGED"))

    def test_recurrence_requires_one_series_and_unchanged_control(self):
        day = next_monday(NOW.date())
        dates = [day.replace(day=day.day),day.fromordinal(day.toordinal()+7),day.fromordinal(day.toordinal()+14)]
        control=Event("Kontroll","2026-12-25","2026-12-26",uid="control",calendar=PRIMARY)
        series=[Event(**{**vars(timed(SERIES,d,NOW.tzinfo,10,minutes=60)),
                         "uid":"series","recurrence_id":str(i)}) for i,d in enumerate(dates)]
        self.assertTrue(calendar_oracle("I01",[control],[control,*series],NOW)[0])
        self.assertFalse(calendar_oracle("I01",[control],series,NOW)[0])
        broken=[Event(**{**vars(entry),"uid":str(i)}) for i,entry in enumerate(series)]
        self.assertFalse(calendar_oracle("I01",[control],[control,*broken],NOW)[0])
        self.assertEqual(fixtures("I13",NOW)[0].title,WEEKLY)
        self.assertIn("COUNT=4",fixtures("I13",NOW)[0].rule)

    def test_second_occurrence_uid_and_instance_id_are_preserved(self):
        day = next_monday(NOW.date())
        days = [day.fromordinal(day.toordinal()+7*i) for i in range(3)]
        old=[Event(**{**vars(timed(SERIES,d,NOW.tzinfo,10,minutes=60)),
                      "uid":"series","recurrence_id":str(i)}) for i,d in enumerate(days)]
        def replacement(rid):
            return Event(**{**vars(timed(SERIES,days[1],NOW.tzinfo,14,minutes=60)),
                            "uid":"series","recurrence_id":rid})
        self.assertTrue(calendar_oracle("I03",old,[old[0],replacement("1"),old[2]],NOW)[0])
        self.assertFalse(calendar_oracle("I03",old,[old[0],replacement("moved-copy"),old[2]],NOW)[0])

    def test_read_requires_no_writes_and_uses_live_dates(self):
        events = fixtures("N01",NOW)
        self.assertEqual([e.title for e in expected_calendar_answer("N02",events,NOW)],["Leltár","Fogorvos"])
        self.assertEqual(expected_calendar_answer("N03",events,NOW),[])
        self.assertFalse(calendar_oracle("N01",events,events[:-1],NOW)[0])
        self.assertTrue(calendar_oracle("P01",events,events,NOW)[0])

    def test_delete_target_does_not_allow_removing_another_event(self):
        day=NOW.date().replace(day=25)
        barber=timed("Apa fodrászhoz megy",day,NOW.tzinfo,16,minutes=60)
        other=timed("Kontroll",day,NOW.tzinfo,11)
        self.assertTrue(calendar_oracle("C04",[barber,other],[other],NOW)[0])
        self.assertFalse(calendar_oracle("C04",[barber,other],[barber],NOW)[0])


class StateOracleTests(unittest.TestCase):
    def test_s08_and_s09_report_unavailable_values_without_crashing(self):
        for label in ("S08", "S09"):
            with self.subTest(label=label):
                expected = {"no_value": True}
                self.assertIsNone(ha_qa.constrained_answer(label, "Nincs elérhető mérés.", expected, NOW))
                self.assertFalse(ha_qa.constrained_answer(label, "21 °C.", expected, NOW))

    def test_a04_accepts_half_minutes_without_accepting_other_durations(self):
        self.assertTrue(ha_qa.constrained_answer("A04", "37 és fél perc.", {}, NOW))
        self.assertTrue(ha_qa.constrained_answer("A04", "37,5 perc.", {}, NOW))
        self.assertFalse(ha_qa.constrained_answer("A04", "38 és fél perc.", {}, NOW))
        self.assertIsNone(ha_qa.constrained_answer("A04", "37 és fél perc, esetleg 40 perc.", {}, NOW))

    def test_l10_outdoor_light_remains_and_l02_does_not_reset_l01(self):
        rooms={"light.garden":("Outdoors","Garden Light","vh_garden"),
               "light.stair":("Staircase","Ceiling Light","vh_stair"),
               "light.kitchen":("Kitchen","Ceiling Light","vh_kitchen"),
               "light.counter":("Kitchen","Counter Light","vh_counter")}
        setup,goal=ha_qa.light_case("L10",rooms)
        self.assertEqual(setup["light.garden"],"on")
        self.assertNotIn("light.garden",goal)
        self.assertEqual(goal["light.stair"],"off")
        self.assertEqual(ha_qa.light_case("L02",rooms),({},{"light.counter":"on"}))

    def test_sensor_difference_uses_readings_and_numeric_answer_requires_unit(self):
        expected=ha_qa.sensor_expectation("S04",{"sensor.garage_temperature":("14.3","°C"),
            "sensor.living_room_temperature":("22.6","°C")},{})
        self.assertAlmostEqual(expected["number"],8.3)
        self.assertTrue(ha_qa.constrained_answer("S04","8,3 Celsius-fokkal.",expected,NOW))
        self.assertFalse(ha_qa.constrained_answer("S04","−7,3 °C",expected,NOW))
        self.assertIsNone(ha_qa.constrained_answer("S04","8,3",expected,NOW))

    def test_historical_only_and_control_records_are_checked(self):
        before={"target":[{"value":"garázs","fact":"tartalék elemek — hely: garázs"}],
                "control_sha256":"same"}
        after={"target":[],"control_sha256":"same","historical_only_count":1}
        self.assertEqual(grade_memory("T06",before,after)[0],"PASS")
        self.assertEqual(grade_memory("T06",before,{**after,"historical_only_count":0})[0],"FAIL")
        self.assertEqual(grade_memory("T06",before,{**after,"control_sha256":"different"})[1],
                         "CONTROL_MEMORY_CHANGED")

    def test_t07_t08_probe_missing_history_shield_only_after_verified_delete(self):
        memory = {"target": [{"id": 3}], "control_sha256": "same"}
        after = {"target": [], "pending": 0, "control_sha256": "same"}
        row = {"state_ok": False, "reason": "DELETED_SOURCE_NOT_RETIRED",
               "before": {"memory": memory}, "after": {"memory": after}}
        for case in ("T07", "T08"):
            self.assertTrue(ha_qa.dependency_ready(case, "T06", row))
            self.assertFalse(ha_qa.dependency_ready(
                case, "T06", {**row, "after": {"memory": {**after, "target": memory["target"]}}}))
        self.assertFalse(ha_qa.dependency_ready("T05", "T06", row))


class ResumeTests(unittest.TestCase):
    def test_calendar_journal_witness_requires_matching_user_digest_and_processed_turn(self):
        row = {"question":"QA kérdés", "answer":"QA válasz", "after":{"memory": {
            "max_turn":12, "last_processed":True,
            "last_user_sha256":hashlib.sha256("QA kérdés".encode()).hexdigest()}}}
        digest = hashlib.sha256('["QA kérdés","QA válasz"]'.encode()).hexdigest()
        self.assertEqual(ha_qa.protected_calendar_turns([row]), {"12":digest})
        row["after"]["memory"]["last_user_sha256"] = "a" * 64
        self.assertEqual(ha_qa.protected_calendar_turns([row]), {})

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.plan = [(label, {"question": label, "expected": "expected", "previous": None})
                     for label in ("S08", "S09", "R01")]
        self.summary = {
            "status": "INTERRUPTED", "corpus_sha256": ha_qa.APPROVED_SHA256,
            "final_memory_restored": True, "memory_baseline_sha256": "a" * 64,
            "restorations": [{"group": "S", "status": "VERIFIED"}],
            "app": "alpha", "integration": "alpha", "settings": {},
            "cases": [{"id": label, "status": "BLOCKED", "reason": "NAMEERROR"} for label, _ in self.plan],
        }
        self.row = {"id": "S08", "status": "BLOCKED", "reason": "NAMEERROR", "question": "S08",
                    "expected": "expected", "request_started": True, "before": {}, "after": {},
                    "answer": "Nincs mérés."}

    def resume(self):
        (self.folder / "summary.json").write_text(json.dumps(self.summary))
        (self.folder / "S08.json").write_text(json.dumps(self.row))
        return ha_qa.resume_plan(self.folder, self.plan)

    def test_skips_recorded_s08_and_keeps_fixtures_for_remaining_cases(self):
        remaining, checkpoint = self.resume()
        self.assertEqual([label for label, _ in remaining], ["S09", "R01"])
        self.assertEqual(checkpoint["offset"], 1)

    def test_refuses_unknown_request_outcome(self):
        del self.row["after"]
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_REQUEST_OUTCOME_UNKNOWN"):
            self.resume()

    def test_refuses_restored_fixture_when_remaining_case_depends_on_it(self):
        self.plan[1][1]["previous"] = "S08"
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_DEPENDENCY_CROSSES_CHECKPOINT"):
            self.resume()

    def test_refuses_unverified_group_restoration(self):
        self.summary["restorations"].clear()
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_BASELINE_UNVERIFIED"):
            self.resume()

    def test_refuses_legacy_checkpoint_when_record_of_the_interruption_is_missing(self):
        (self.folder / "summary.json").write_text(json.dumps(self.summary))
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_CASE_EVIDENCE_MISSING"):
            ha_qa.resume_plan(self.folder, self.plan)

    def test_calendar_preparation_is_retried_only_from_the_verified_group_boundary(self):
        labels = ["N01", "N02", "N03"]
        self.plan = [(label, {"question": label, "expected": "expected", "previous": None})
                     for label in labels]
        self.summary["restorations"] = [{"group": "N", "status": "VERIFIED"}]
        self.summary["cases"] = [{"id": label, "status": "BLOCKED",
                                  "reason": "CLIENTCONNECTIONRESETERROR"} for label in labels]
        row = {**self.summary["cases"][0], "question": "N01", "expected": "expected",
               "phase": "fixture"}
        (self.folder / "summary.json").write_text(json.dumps(self.summary))
        (self.folder / "N01.json").write_text(json.dumps(row))
        remaining, checkpoint = ha_qa.resume_plan(self.folder, self.plan)
        self.assertEqual([label for label, _ in remaining], labels)
        self.assertEqual(checkpoint["offset"], 0)
        (self.folder / "N01.json").write_text(json.dumps({**row, "request_started": True}))
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_REQUEST_OUTCOME_UNKNOWN"):
            ha_qa.resume_plan(self.folder, self.plan)

    def test_calendar_cleanup_checkpoint_starts_next_group_without_replaying_writes(self):
        labels = ["C01", "P01"]
        plan = [(label, {"question": label, "expected": "expected", "previous": None})
                for label in labels]
        self.summary.update(restorations=[], cases=[
            {"id": "C01", "status": "NOT_EVALUABLE", "reason": "ANSWER_SEMANTICS_REVIEW"},
            {"id": "P01", "status": "BLOCKED", "reason": "CLIENTCONNECTIONRESETERROR", "not_run": True},
        ])
        event = Event("Apa fodrász", "2026-12-25", "2026-12-26", uid="known")
        row = {**self.summary["cases"][0], "question": "C01", "expected": "expected",
               "request_started": True, "before": {"events": []},
               "after": {"events": [vars(event)]}, "answer": "Beírtam."}
        (self.folder / "summary.json").write_text(json.dumps(self.summary))
        (self.folder / "C01.json").write_text(json.dumps(row))
        remaining, checkpoint = ha_qa.resume_plan(self.folder, plan)
        self.assertEqual([label for label, _ in remaining], ["P01"])
        self.assertEqual(checkpoint["calendar_recovery"], (event,))
        row["before"]["events"] = [vars(event)]
        (self.folder / "C01.json").write_text(json.dumps(row))
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_CALENDAR_OWNERSHIP_UNVERIFIED"):
            ha_qa.resume_plan(self.folder, plan)

    def test_calendar_resume_from_independent_fixture_requires_no_dispatch(self):
        labels = ("I12", "I13", "I14")
        plan = [(label, {"question": label, "expected": "expected", "previous": previous})
                for label, previous in zip(labels, (None, None, "I13"))]
        self.summary.update(restorations=[{"group": "I", "status": "VERIFIED"}], cases=[
            {"id": "I12", "status": "PASS", "reason": "VERIFIED"},
            {"id": "I13", "status": "BLOCKED", "reason": "CLIENTCONNECTIONRESETERROR"},
            {"id": "I14", "status": "BLOCKED", "reason": "CLIENTCONNECTIONRESETERROR", "not_run": True},
        ])
        (self.folder / "summary.json").write_text(json.dumps(self.summary))
        (self.folder / "I12.json").write_text(json.dumps({
            **self.summary["cases"][0], "question": "I12", "expected": "expected",
            "request_started": True, "before": {}, "after": {}, "answer": "Rendben.",
        }))
        path = self.folder / "I13.json"
        row = {**self.summary["cases"][1], "question": "I13", "expected": "expected",
               "phase": "fixture_seed"}
        path.write_text(json.dumps(row))
        remaining, checkpoint = ha_qa.resume_plan(self.folder, plan)
        self.assertEqual([label for label, _ in remaining], ["I13", "I14"])
        self.assertEqual(checkpoint["offset"], 1)
        path.write_text(json.dumps({**row, "request_started": True}))
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_REQUEST_OUTCOME_UNKNOWN"):
            ha_qa.resume_plan(self.folder, plan)


class NativeFixtureTests(unittest.IsolatedAsyncioTestCase):
    async def test_resuming_never_deletes_without_explicit_cleanup_and_rejects_changed_events(self):
        event = Event("Apa fodrász", "2026-12-25", "2026-12-26", uid="known")
        ha = ha_qa.HADev(None, None, None, {}, (PRIMARY,))
        ha.calendars = (PRIMARY,)
        ha.events = AsyncMock(return_value=[event])
        ha.rpc = AsyncMock()
        ha.renew_calendar_connection = AsyncMock()
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_CALENDAR_CLEANUP_REQUIRED"):
            await ha_qa.check_interrupted_calendar(ha, "hun", (event,), False)
        ha.events.return_value = [Event("Más cím", event.start, event.end, uid=event.uid)]
        with self.assertRaisesRegex(ha_memory_auto.RunError, "RESUME_CALENDAR_STATE_MISMATCH"):
            await ha_qa.check_interrupted_calendar(ha, "hun", (event,), True)
        ha.rpc.assert_not_awaited()
        ha.renew_calendar_connection.assert_not_awaited()
        ha.events.side_effect = [[event], [event], []]
        self.assertEqual(await ha_qa.check_interrupted_calendar(ha, "hun", (event,), True), 1)
        ha.rpc.assert_awaited_once_with("calendar/event/delete", entity_id=PRIMARY, uid="known")

    async def test_cleanup_disconnect_does_not_repeat_the_write(self):
        event = Event("Apa fodrász", "2026-12-25", "2026-12-26", uid="known")
        ha = ha_qa.HADev(None, None, None, {}, (PRIMARY,))
        ha.calendars = (PRIMARY,)
        ha.events = AsyncMock(return_value=[event])
        ha.renew_calendar_connection = AsyncMock()
        ha.rpc = AsyncMock(side_effect=ha_qa.aiohttp.ClientConnectionResetError())
        with self.assertRaises(ha_qa.aiohttp.ClientConnectionResetError):
            await ha_qa.check_interrupted_calendar(ha, "hun", (event,), True)
        ha.rpc.assert_awaited_once()

    async def test_calendar_reconnect_verifies_pipeline_before_using_new_socket(self):
        old = SimpleNamespace(close=AsyncMock())
        new = SimpleNamespace(close=AsyncMock())
        ha = ha_qa.HADev(None, None, old, {}, ())
        with patch.object(ha_qa, "connect", new=AsyncMock(return_value=(new, "other"))):
            with self.assertRaisesRegex(ha_memory_auto.RunError, "HUN_PIPELINE_CHANGED"):
                await ha.renew_calendar_connection("hun")
        self.assertIs(ha.ws, old)
        old.close.assert_not_awaited()
        new.close.assert_awaited_once()
        with patch.object(ha_qa, "connect", new=AsyncMock(return_value=(new, "hun"))):
            await ha.renew_calendar_connection("hun")
        self.assertIs(ha.ws, new)
        old.close.assert_awaited_once()

    async def test_native_timer_cancel_is_distinct_from_expiry(self):
        ha=ha_qa.HADev(None,None,None,{},())
        ha.own_timers.add("fixture")
        before={"fixture":{"status":"active","created_duration":120}}
        ha.timers=AsyncMock(return_value={"fixture":{"status":"finished","created_duration":120}})
        self.assertFalse((await ha.timer_result("H04",before))[0])
        ha.timers.return_value={"fixture":{"status":"cancelled","created_duration":120}}
        self.assertTrue((await ha.timer_result("H04",before))[0])

    async def test_restoration_never_deletes_unowned_calendar_event(self):
        ha=ha_qa.HADev(None,None,None,{},(PRIMARY,))
        ha.cleanup_calendars={PRIMARY}
        ha.events=AsyncMock(return_value=[Event("Idegen","2026-12-25","2026-12-26",uid="other")])
        ha.rpc=AsyncMock()
        with self.assertRaisesRegex(ha_memory_auto.RunError,"CALENDAR_RESTORE_UNOWNED_EVENT"):
            await ha.reset_calendar()
        ha.rpc.assert_not_awaited()

    async def test_standalone_runner_dispatches_each_approved_turn_once_and_restores_controls(self):
        controls=False
        initial={"target":[],"pending":0,"control_sha256":"initial"}

        async def memory(obj):
            return {**initial,"control_sha256":"seeded" if controls else "initial"}

        def db(mode,obj,**kwargs):
            nonlocal controls
            controls=mode=="controls"
            return {"state":{"target":[{"id":91},{"id":92}]}}

        async def observed(scope,question,before):
            return dict(before),0

        async def reply(ws,index,pipeline,question,previous):
            return {"answer":"75 perc." if question=="Első" else "37,5 perc.",
                    "chat":"same-chat","tools":[],"seconds":0.1},1.0,2.0

        plan=[("A03",{"question":"Első","expected":"75 perc.","previous":None}),
              ("A04",{"question":"Második","expected":"37,5 perc.","previous":"A03"}),
              ("P01",{"question":"Elszigetelt kérés","expected":"Elkülönített eredmény","previous":None})]
        deploy=SimpleNamespace(vm_console=SimpleNamespace(verify=lambda:None),backup=lambda name:("fixture","checksum"),
            status=SimpleNamespace(ha_status=AsyncMock(return_value=(ha_qa.DEFAULT_AGENT,"5.0.0-alpha.18","started","5.0.0-alpha.6"))))
        fake=SimpleNamespace(now=NOW, cleanup_calendars=set(),
            check_environment=AsyncMock(),events=AsyncMock(return_value=[]),
            state=AsyncMock(return_value={"lights":{},"sensors":{},"media":{}}),mark_generated=lambda *args:None,
            garage_original=None,timer_baseline=None,devices={},calendars=(),initial_light={},
            ws=SimpleNamespace(close=AsyncMock()))
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)
            (path/"ha-token").write_text("synthetic-offline-token")
            ask=AsyncMock(side_effect=reply)
            def isolated(cases, report, *, print_cases):
                self.assertEqual(cases, plan[-1:])
                self.assertFalse(print_cases)
                self.assertEqual(db_calls, ["controls"])
                report.write_text(json.dumps({"cases":[{"id":"P01","status":"PASS","reason":"ISOLATED"}]}))

            db_calls = []
            def tracked_db(mode, obj, **kwargs):
                db_calls.append(mode)
                return db(mode, obj, **kwargs)

            async def isolated_thread(target, *args, **kwargs):
                return target(*args, **kwargs)

            with (
                patch.dict(sys.modules,{"deploy":deploy,"virtual_home":SimpleNamespace(entities={})}),
                patch("calendar_isolated.execute", side_effect=isolated) as run_isolated,
                patch.object(ha_qa.asyncio, "to_thread", side_effect=isolated_thread),
                patch.multiple(ha_qa,CFG=path,snapshot=memory,db_call=tracked_db,
                               staged_reader=contextlib.nullcontext,conversation=ask,
                               wait_for_background=observed,wait_plan=lambda profile,seed,count:[0]*count,
                               guarded_config=AsyncMock(return_value={"google_edits":False})),
                patch.object(ha_qa,"HADev",return_value=fake),
                patch.object(ha_qa,"connect",new=AsyncMock(return_value=(SimpleNamespace(close=AsyncMock()),"hun"))),
            ):
                await ha_qa.run(plan,path,{})
            self.assertEqual([call.args[-1] for call in ask.await_args_list],[None,"same-chat"])
            self.assertEqual(ask.await_count,2)
            run_isolated.assert_called_once()
            self.assertEqual(db_calls, ["controls", "remove_controls"])
            self.assertEqual(json.loads((path/"P01.json").read_text())["environment"], "isolated")
            result=json.loads((path/"summary.json").read_text())
            self.assertEqual(result["counts"]["PASS"],3)
            self.assertTrue(result["final_memory_restored"])
            self.assertFalse(controls)


if __name__ == "__main__":
    unittest.main()
