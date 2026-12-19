"""Calendar instructions must reach upstream Home Assistant, not memory storage."""
import ast
import pathlib
import sys
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nabu_recall"))
from management import calendar_action, operation_kind

def get_agent_calendar_action():
    """Execute only the function definition from HA code without HA installed."""
    source=(ROOT / "custom_components/nabu_recall/conversation.py").read_text()
    tree=ast.parse(source)
    import re
    # The regex constant is assigned separately and the helper is AST-isolated.
    ns={"re":re}
    for statement in tree.body:
        if isinstance(statement, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id=="CALENDAR_DESTINATION"
                for t in statement.targets):
            exec(compile(ast.Module(body=[statement],type_ignores=[]),"<extract>","exec"),ns)
        if isinstance(statement, ast.FunctionDef) and statement.name=="calendar_action":
            exec(compile(ast.Module(body=[statement],type_ignores=[]),"<extract>","exec"),ns)
    return ns["calendar_action"]

class CalendarRoutingTests(unittest.TestCase):
    def test_upstream_and_server_agree(self):
        ha_calendar_action=get_agent_calendar_action()
        examples={
          "Mentsd el a naptárba holnap reggel nyolcra a próba eseményt":True,
          "mentsd el az alapértelmezett naptárba, holnap reggel 8-ra, hogy próba esemény":True,
          "De mentsd el a naptárba holnap reggel 8-ra.":True,
          "Töröld az eseményt a naptárból":True,
          "Hozz létre próba naptáreseményt":True,
          "Javítsd a naptárban a holnapi eseményt":True,
          "Jegyezd meg, hogy a kedvenc naptáram a Család":False,
          "Jegyezd meg, hogy a naptárba a Család nevűt használjuk":False,
          "Mentsd el, hogy Apa születésnapja májusban van":False,
          "Töröld a régi emléket":False,
          "Kapcsold fel a lámpát":False,
        }
        for phrase, expected in examples.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(calendar_action(phrase),expected)
                self.assertEqual(ha_calendar_action(phrase),expected)
                if expected: self.assertIsNone(operation_kind(phrase))
    def test_recurring_occurrence_inflections_route_to_calendar(self):
        action = get_agent_calendar_action()
        phrases = (
            "Töröld kizárólag a Nabu sorozatpróba január 20-i alkalmát!",
            "Töröld a Nabu sorozatpróba január 20-i alkalmát!",
            "Módosítsd a heti műhelypróba következő alkalmát!",
            "Töröld a Nabu sorozatpróba január 20-tól kezdődő alkalmait!",
            "Töröld a találkozó januárban esedékes alkalmait!",
            "Töröld a Nabu sorozatpróba teljes eseménysorozatát!",
            "Töröld a heti próba eseménysorozatait!",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertTrue(action(phrase))
                self.assertTrue(calendar_action(phrase))
                self.assertIsNone(operation_kind(phrase))

    def test_occurrence_routing_preserves_actual_memory_commands(self):
        action = get_agent_calendar_action()
        phrases = (
            ("Töröld a január 20-i alkalomról tárolt emléket!", "delete"),
            ("Töröld a memóriából a január 20-i alkalom adatait!", "delete"),
            ("Töröld a januárban használt alkalmazásom nevét!", "delete"),
            ("Módosítsd a január 20-i alkalmi munkám helyét!", "update"),
            ("Jegyezd meg, hogy január 20-án lesz a következő alkalmam!", "add"),
        )
        for phrase, kind in phrases:
            with self.subTest(phrase=phrase):
                self.assertFalse(action(phrase))
                self.assertFalse(calendar_action(phrase))
                self.assertEqual(operation_kind(phrase), kind)

    def test_calendar_not_intercepted_by_ha_memory_branch(self):
        source=(ROOT/"custom_components/nabu_recall/conversation.py").read_text()
        self.assertIn("if memory_command and not calendar_action(user_input.text):",source)
    def test_not_reclassified_as_durable_learning(self):
        source=(ROOT/"nabu_recall/ai.py").read_text()
        self.assertIn("calendar event creation requests are not durable memories",source)

    def test_ha_dated_and_undated_event_actions_not_memory_commands(self):
        action=get_agent_calendar_action()
        for verb in ("Töröld", "Módosítsd", "Javítsd", "Nevezd át", "Tedd át"):
            for day in ("mai", "holnapi", "holnaputáni", "tegnapi", "január 7-i", "következő", ""):
                phrase=f"{verb} a {day} próba eseményt!"
                with self.subTest(phrase=phrase):
                    self.assertTrue(action(phrase))
        for phrase in ("Töröld a holnapi eseményről szóló emléket!",
            "Töröld a memóriából a holnapi próba eseményt!",
            "Jegyezd meg, hogy holnap próba esemény lesz!",
            "Mentsd el, hogy holnap próba esemény lesz!",
            "Töröld a kedvenc tesztitalomra vonatkozó emléket!",
            "Töröld a szerszámos ládámra vonatkozó adatot!",
            "Kapcsold fel a lámpát!"):
            with self.subTest(phrase=phrase):
                self.assertFalse(action(phrase))
        self.assertTrue(action("Töröld az Emlék eseményt a naptárból!"))

    def test_memory_word_in_calendar_title(self):
        action=get_agent_calendar_action()
        for verb in ("Töröld", "Módosítsd", "Javítsd", "Nevezd át", "Tedd át"):
            for title in ("Memória audit próba", "Memóriateszt", "Emlék", "Memória karbantartás"):
                for destination in ("", "a naptárból "):
                    phrase=f"{verb} {destination}a holnapi {title} eseményt!"
                    with self.subTest(phrase=phrase):
                        self.assertTrue(action(phrase))

    def test_explicit_memory_target_with_calendar_words(self):
        action=get_agent_calendar_action()
        for phrase in ("Töröld a naptárban szereplő eseményről szóló emléket!",
                       "Töröld a memóriából a naptárban szereplő próba eseményt!",
                       "Jegyezd meg, hogy a naptárban van egy Memória audit esemény!"):
            with self.subTest(phrase=phrase):
                self.assertFalse(action(phrase))
