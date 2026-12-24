"""Verify the live runner's offline SQLCipher adapter and grading."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from store import Store

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qa"))
import ha_memory_auto as qa


class MemoryRunnerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "recall.sqlite3"
        self.store = Store(self.path)
        self.addCleanup(self.store.db.close)
        self.store.apply([{"action": "add", "fact": "Mesterséges kontroll."}])

    def run_db(self, obj, mode="snapshot", label=None):
        req = {"mode": mode, "object": obj, "sensitive_pattern": r"\btoken\b"}
        if label:
            req.update(batch=f"0000000000000000_{label}", fixture=qa.FIXTURES[label],
                       atoms=qa.STRUCTURED_FIXTURES.get(label))
        out = io.StringIO()
        with patch.object(sys, "argv", ["guest", json.dumps(req)]), contextlib.redirect_stdout(out):
            exec(qa.REMOTE.replace("/data/recall.sqlite3", str(self.path)), {})
        return json.loads(out.getvalue().split("=", 1)[1])

    def test_separate_tapes_keep_every_blue_fact_and_the_red_color(self):
        self.store.enable_fact_memory()
        baseline = self.run_db("tape")["state"]
        before = self.run_db("tape", "prepare", "M13")["state"]
        self.assertEqual(baseline["control_sha256"], before["control_sha256"])
        self.assertEqual(len(before["target"]), 4)
        self.assertEqual(qa.grade_data("M13", before, before)[:2], ("PASS", "DB_UNCHANGED"))
        blue = qa.matching_object(before["target"], "blue")
        self.assertEqual(len(blue), 2)
        red_place = next(r for r in qa.matching_object(before["target"], "red") if r["property"] == "hely")
        bridge = self.store.fact_bridge
        snapshot, _, links = bridge.candidates([])
        bridge.commit([{"op": "delete", "id": red_place["fact_id"]}], snapshot, links,
                      lambda: None, ("synthetic", b"fixture", 0, "delete", "ok"))
        after = self.run_db("tape")["state"]
        self.assertEqual(qa.grade_data("M14", before, after)[:2], ("PASS", "DB_EXPECTED"))
        self.assertEqual(qa.grade_data("M15", after, after)[:2], ("PASS", "BLUE_TAPE_INTACT"))
        self.assertEqual(set(qa.changes(before, after)["facts"]), {str(red_place["fact_id"])})
        modified = {**after, "target": [{**r, "fact_id": 999} if r == blue[0] else r
                                       for r in after["target"]]}
        self.assertEqual(qa.grade_data("M14", before, modified)[:2], ("FAIL", "BLUE_TAPE_CHANGED"))

    def test_m09_keeps_legacy_fixture_and_m10_exercises_fact_ids(self):
        self.store.enable_fact_memory()
        legacy = self.run_db("screwdriver", "prepare", "M09")["state"]
        self.store.fact_bridge.sync()
        self.assertEqual(self.run_db("screwdriver")["state"], legacy)
        before = self.run_db("screwdriver", "prepare", "M10")["state"]
        kept = [row for row in before["target"] if row["property"] == "hely"]
        self.assertEqual(len(before["target"]), 3)
        after = {**before, "target": kept}
        self.assertEqual(qa.grade_data("M10", before, after)[:2], ("PASS", "DB_EXPECTED"))
        after["target"] = [{**kept[0], "fact_id": 999}]
        self.assertEqual(qa.grade_data("M10", before, after)[:2], ("FAIL", "SURVIVING_FACT_CHANGED"))

    def test_structured_value_does_not_inherit_tags_from_entity_label(self):
        row = {"id": 1, "fact_id": 2, "entity_id": 3, "property": "location",
               "fact": "Green drill — location: garage", "value": "garage"}
        state = {"control_sha256": "same", "target": [row]}
        self.assertEqual(qa.grade_data("R05", state, state)[:2],
                         ("NOT_EVALUABLE", "DB_LANGUAGE_UNRECOGNIZED"))

    def test_r05_rejects_projection_only_update_even_if_the_location_text_is_correct(self):
        color = {"id": 3, "fact_id": 3, "entity_id": 3, "property": "color",
                 "fact": "Drill — color: green", "value": "green"}
        location = {"id": 4, "fact_id": 4, "entity_id": 3, "property": "location",
                    "fact": "Drill — location: basement", "value": "basement"}
        before = {"control_sha256": "same", "target": [color, location]}
        fixed = {**location, "fact": "Drill — location: garage", "value": "garage"}
        self.assertEqual(qa.grade_data("R05", before, {**before, "target": [color, fixed]})[:2],
                         ("PASS", "DB_EXPECTED"))
        legacy = {"id": 4, "fact": fixed["fact"]}
        self.assertEqual(qa.grade_data("R05", before, {**before, "target": [color, legacy]})[:2],
                         ("FAIL", "LOCATION_FACT_ID_LOST"))

    def test_guest_output_rejects_sensitive_text_before_serializing(self):
        self.store.apply([{"action": "add", "fact": "Test hammer token: synthetic"}])
        self.assertEqual(self.run_db("hammer"), {"ok": False, "code": "DB_OPERATION_REJECTED"})
