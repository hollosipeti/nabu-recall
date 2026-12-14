"""H11: real Hungarian request forms, including close non-reminder controls."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "hu_stability_routing", ROOT / "custom_components/nabu_recall/proactive_intent.py")
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)


class HungarianRoutingTests(unittest.TestCase):
    def test_hungarian_route_corpus(self):
        cases = json.loads((ROOT / "qa/hungarian_reminder_routing.json").read_text(
            encoding="utf-8"))["cases"]
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        self.assertEqual(len({case["text"] for case in cases}), len(cases))
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"]):
                self.assertEqual(routing.reminder_operation(case["text"]), case["expected"])

    def test_independent_hungarian_boundaries(self):
        cases = json.loads((ROOT / "qa/hungarian_reminder_holdout.json").read_text(
            encoding="utf-8"))["cases"]
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"]):
                self.assertEqual(routing.reminder_operation(case["text"]), case["expected"])

    def test_reminder_words_in_statements_do_not_create_tasks(self):
        for phrase in (
            "Emlékeztetni valakit néha nem könnyű.",
            "Emlékeztetsz a régi kollégámra.",
            "Szólni Apának most nem lenne jó ötlet.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(routing.reminder_operation(phrase))

    def test_fixed_notification_time_not_travel_calculation(self):
        for phrase in (
            "Szólj nekem öt perc múlva, hogy indulnom kell!",
            "Öt perc múlva szólj Apának, hogy indulnia kell!",
            "Emlékeztess holnap reggel nyolckor, hogy nézzem meg a Waze alkalmazást!",
            "Szólj Apának öt perc múlva, hogy érjen oda a megbeszélésre!",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(routing.reminder_operation(phrase), "create")
                self.assertFalse(routing.travel_request(phrase))
        for phrase in (
            "Szólj, mikor kell elindulnom, hogy holnap tízre a Nyugati pályaudvarra érjek!",
            "Emlékeztesd Apát, hogy húsz perc múlva érjen a Keleti pályaudvarra!",
            "Emlékeztesd Apát az indulásra!",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(routing.travel_request(phrase))

