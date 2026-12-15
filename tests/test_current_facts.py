"""Regression: current factual preferences override journal without deleting it."""
from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nabu_recall"))
from current_facts import authoritative_preferences, current_preference_subject

QUERY = "Mi Teszt Orion kedvenc gyümölcse?"
OLD = {"id": 1, "fact": "Teszt Orion kedvenc gyümölcse az alma."}
CURRENT = {"id": 1, "fact": "Teszt Orion kedvenc gyümölcse a barack."}
DRINK = {"id": 2, "fact": "Teszt Orion kedvenc itala a víz."}
OTHER = {"id": 3, "fact": "Teszt Nova kedvenc gyümölcse a körte."}


class CurrentPreferenceTests(unittest.TestCase):
    def test_named_current_preference_is_recognized(self):
        self.assertEqual(current_preference_subject(QUERY), "teszt orion")
        self.assertEqual(authoritative_preferences(QUERY, [CURRENT, DRINK, OTHER]),
                         [CURRENT])

    def test_deleted_durable_fact_cannot_resurface_from_journal(self):
        self.assertEqual(authoritative_preferences(QUERY, []), [])

    def test_attribute_and_person_are_not_confused(self):
        self.assertEqual(authoritative_preferences(QUERY, [DRINK, OTHER]), [])
        self.assertEqual(authoritative_preferences(
            "Mi Teszt Orion kedvenc itala?", [CURRENT, DRINK, OTHER]), [DRINK])
        self.assertEqual(authoritative_preferences(
            "Mi Teszt Nova kedvenc gyümölcse?", [CURRENT, DRINK, OTHER]), [OTHER])

    def test_history_queries_keep_normal_journal_retrieval(self):
        for question in (
            "Mi volt korábban Teszt Orion kedvenc gyümölcse?",
            "Mit mondtam tegnap Teszt Orion kedvenc gyümölcséről?",
            "Emlékszel, mi volt Teszt Orion kedvenc gyümölcse?",
            "Mit beszéltünk Teszt Orion kedvenc gyümölcséről?",
        ):
            with self.subTest(question=question):
                self.assertIsNone(authoritative_preferences(question, [CURRENT]))
        self.assertIsNone(authoritative_preferences(
            "Mit tudsz a műhelyről?", [CURRENT]))

    def test_missing_person_does_not_copy_other_preference(self):
        self.assertEqual(authoritative_preferences(
            "Mi Teszt Géza kedvenc gyümölcse?", [CURRENT, OTHER]), [])


    def test_hungarian_current_and_history_scope_corpus(self):
        import json
        from journal_time import journal_window
        cases=json.loads((ROOT/"qa/hungarian_current_history.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"]):
                if case["kind"].startswith("pref_"):
                    self.assertEqual(current_preference_subject(case["text"]),
                                     "teszt orion" if case["kind"]=="pref_current" else None)
                else:
                    self.assertEqual(journal_window(case["text"]) is not None,case["kind"]=="yesterday")

    def test_same_name_in_value_or_other_subject_cannot_authorize_current_preference(self):
        for fact in (
            "Teszt Nova kedvenc gyümölcse az alma, Teszt Orion vette neki.",
            "Teszt Nova kedvenc gyümölcse a Teszt Orion által termesztett körte.",
            "Teszt Orion kedvenc itala a gyümölcse miatt a baracklé.",
            "Teszt Orion kedvenc gyümölcse korábban az alma volt.",
            "Teszt Orion kedvenc gyümölcse talán az alma.",
            "Teszt Orion kedvenc gyümölcse nem ismert.",
        ):
            with self.subTest(fact=fact):
                result=authoritative_preferences(QUERY,[{"id":99,"fact":fact}])
                self.assertFalse(result,result)

    def test_conflicting_preference_is_not_a_unique_authoritative_answer(self):
        old=dict(OLD,updated=100)
        new=dict(CURRENT,id=4,updated=100)
        self.assertIsNone(authoritative_preferences(QUERY,[old,new]))



    def test_hu_inflected_stored_subject_and_exact_attribute(self):
        for fact in (
            "Teszt Orionnak a kedvenc gyümölcse a barack.",
            "Teszt Orion kedvenc gyümölcse: barack.",
            "Teszt Orion kedvenc gyümölcse a barack.",
        ):
            with self.subTest(fact=fact):
                row={"id":7,"fact":fact}
                self.assertEqual(authoritative_preferences(QUERY,[row]),[row])
        anya={"id":8,"fact":"Anyának a kedvenc itala a tea."}
        self.assertEqual(authoritative_preferences("Mi Anya kedvenc itala?",[anya]),[anya])

    def test_hu_complex_and_negative_stored_preferences_are_not_authoritative(self):
        for fact in (
            "Teszt Orion kedvenc gyümölcse nem az alma.",
            "Teszt Orion kedvenc gyümölcse a barack. Teszt Nova kedvence a körte.",
            "Teszt Nova kedvenc gyümölcse az alma; Teszt Orion kedvenc gyümölcse a barack.",
            "A kedvenc gyümölcse Teszt Orionnak a barack.",
            "Teszt Orion szerint a kedvenc gyümölcse a barack.",
        ):
            with self.subTest(fact=fact):
                self.assertIsNone(authoritative_preferences(QUERY,[{"id":7,"fact":fact}]))
        self.assertEqual(authoritative_preferences(QUERY,[
            {"id":8,"fact":"Teszt Nova kedvenc gyümölcse a Teszt Orion által termesztett körte."}]),[])



if __name__ == "__main__":
    unittest.main()
