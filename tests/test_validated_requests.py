"""Structural checks for the owner-approved Hungarian request registry.

This does not run requests against HA or imply any kind of live acceptance.
"""
import json
from datetime import date
from pathlib import Path
import unittest

REGISTRY = Path(__file__).resolve().parents[1] / "qa" / "validated_requests.json"


class RequestRegistryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_schema_and_unique_original_cases(self):
        self.assertEqual(self.data["schema_version"], 1)
        self.assertEqual(self.data["language"], "hu-HU")
        ids, signatures = set(), set()
        for case in self.data["cases"]:
            with self.subTest(case=case["id"]):
                self.assertRegex(case["id"], r"^[QFX][0-9]{3,}$")
                self.assertNotIn(case["id"], ids)
                ids.add(case["id"])
                self.assertIn(case["kind"], {"normal", "dialogue", "safety"})
                self.assertTrue(case["category"].strip())
                self.assertTrue(case["setup"].strip())
                self.assertTrue(case["turns"])
                self.assertIsInstance(case["observations"], list)
                for turn in case["turns"]:
                    self.assertTrue(turn["request"].strip())
                    self.assertTrue(turn["expected"].strip())
                sig = (case["setup"], tuple(t["request"] for t in case["turns"]))
                self.assertNotIn(sig, signatures)
                signatures.add(sig)

    def test_no_invented_acceptance_or_failure(self):
        for case in self.data["cases"]:
            with self.subTest(case=case["id"]):
                prefix = case["id"][0]
                self.assertIn(case["wording_status"], {"owner_approved", "reported", "invalid_test"})
                if prefix == "Q":
                    self.assertEqual(case["wording_status"], "owner_approved")
                if prefix == "F":
                    self.assertIn(case["wording_status"], {"reported", "owner_approved"})
                    self.assertTrue(any(x["outcome"] in {"FAIL", "PARTIAL", "ERROR"} for x in case["observations"]),
                                    "A hibaesethez megőrzött sikertelen mérés kell")
                if prefix == "X":
                    self.assertEqual(case["wording_status"], "invalid_test")
                    self.assertFalse(case["observations"])
                for obs in case["observations"]:
                    date.fromisoformat(obs["date"])
                    self.assertIn(obs["source"], {"owner_live_report", "local_reproduction", "ci", "automated_qa"})
                    self.assertIn(obs["outcome"], {"PASS", "FAIL", "PARTIAL", "ERROR", "BLOCKED"})
                    self.assertTrue(obs["observed"].strip())
                    self.assertIs(type(obs["step"]), int)
                    self.assertIn(obs["step"], range(1, len(case["turns"]) + 1))
                    self.assertIs(type(obs["attempts"]), int)
                    self.assertGreater(obs["attempts"], 0)
                    for version in (obs["app"], obs["integration"]):
                        self.assertRegex(version, r"^(?:\d+\.\d+\.\d+(?:-[a-zA-Z0-9.]+)?|unknown)$")

    def test_original_regression_requests_are_preserved(self):
        # The first reported failure corpus is the permanent regression base.
        cases = {case["id"]: case for case in self.data["cases"]}
        originals = {
            "F001": "A holnapi Recall leltárpróbát tedd át 19 órára, nem egész napos!",
            "F002": "A holnapi egésznapos Recall leltárpróbát tedd át 19 órára, nem egész napos!",
            "F003": "Töröld a január 8-i Recall karbantartást!",
            "F004": "Január 4-től három egymást követő hétfőn 10-től 11-ig lesz a Recall sorozatpróba. Írd be!",
            "F005": "sorozat",
            "F006": "Január 4-től három egymást követő hétfőn 10-től 11-ig lesz a Recall sorozatpróba. Írd be a naptárba!",
            "F007": "Felejtsd el, hogy hol van a próbakábelem!",
            "F008": "Nem tudom, hogy hol van a próbakábelem!",
            "F009": "Milyen színű a próbakábelem?",
            "F010": "Nem, mégse!",
            "X001": "Törölj minden tartós emléket a Recall próbakábelemről!",
        }
        for case_id, expected in originals.items():
            with self.subTest(case=case_id):
                self.assertEqual(cases[case_id]["turns"][0]["request"], expected)


if __name__ == "__main__":
    unittest.main()
