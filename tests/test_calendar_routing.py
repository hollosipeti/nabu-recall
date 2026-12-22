"""Calendar instructions must reach upstream Home Assistant, not memory storage."""
import pathlib
import sys
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "nabu_recall"))
from management import calendar_action, operation_kind

class CalendarRoutingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from test_response_extraction import RealAgentRoutingTests
        self.wrapper = RealAgentRoutingTests()
        await self.wrapper.asyncSetUp()
        self.addAsyncCleanup(self.wrapper.asyncTearDown)

    async def check_forwarded(self, phrase):
        self.wrapper.calls.clear()
        await self.wrapper.ask(phrase)
        self.assertEqual([x["text"] for x in self.wrapper.calls], [phrase])
        self.assertFalse(self.wrapper.managed or self.wrapper.lookups)

    async def test_upstream_and_server_agree(self):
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
                await self.check_forwarded(phrase)
                if expected: self.assertIsNone(operation_kind(phrase))
    async def test_recurring_occurrence_inflections_route_to_calendar(self):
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
                await self.check_forwarded(phrase)
                self.assertTrue(calendar_action(phrase))
                self.assertIsNone(operation_kind(phrase))

    async def test_occurrence_routing_preserves_actual_memory_commands(self):
        phrases = (
            ("Töröld a január 20-i alkalomról tárolt emléket!", "delete"),
            ("Töröld a memóriából a január 20-i alkalom adatait!", "delete"),
            ("Töröld a januárban használt alkalmazásom nevét!", "delete"),
            ("Módosítsd a január 20-i alkalmi munkám helyét!", "update"),
            ("Jegyezd meg, hogy január 20-án lesz a következő alkalmam!", "add"),
        )
        for phrase, kind in phrases:
            with self.subTest(phrase=phrase):
                await self.check_forwarded(phrase)
                self.assertFalse(calendar_action(phrase))
                self.assertEqual(operation_kind(phrase), kind)

    async def test_calendar_not_intercepted_by_ha_memory_branch(self):
        source=(ROOT/"custom_components/nabu_recall/conversation.py").read_text()
        self.assertNotIn("memory_command", source)
        self.assertNotIn("calendar_action(user_input.text)", source)
    async def test_not_reclassified_as_durable_learning(self):
        source=(ROOT/"nabu_recall/ai.py").read_text()
        self.assertIn("calendar event creation requests are not durable memories",source)

    async def test_ha_dated_and_undated_event_actions_not_memory_commands(self):
        for verb in ("Töröld", "Módosítsd", "Javítsd", "Nevezd át", "Tedd át"):
            for day in ("mai", "holnapi", "holnaputáni", "tegnapi", "január 7-i", "következő", ""):
                phrase=f"{verb} a {day} próba eseményt!"
                with self.subTest(phrase=phrase):
                    await self.check_forwarded(phrase)
        for phrase in ("Töröld a holnapi eseményről szóló emléket!",
            "Töröld a memóriából a holnapi próba eseményt!",
            "Jegyezd meg, hogy holnap próba esemény lesz!",
            "Mentsd el, hogy holnap próba esemény lesz!",
            "Töröld a kedvenc tesztitalomra vonatkozó emléket!",
            "Töröld a szerszámos ládámra vonatkozó adatot!",
            "Kapcsold fel a lámpát!"):
            with self.subTest(phrase=phrase):
                await self.check_forwarded(phrase)
        await self.check_forwarded("Töröld az Emlék eseményt a naptárból!")

    async def test_memory_word_in_calendar_title(self):
        for verb in ("Töröld", "Módosítsd", "Javítsd", "Nevezd át", "Tedd át"):
            for title in ("Memória audit próba", "Memóriateszt", "Emlék", "Memória karbantartás"):
                for destination in ("", "a naptárból "):
                    phrase=f"{verb} {destination}a holnapi {title} eseményt!"
                    with self.subTest(phrase=phrase):
                        await self.check_forwarded(phrase)

    async def test_explicit_memory_target_with_calendar_words(self):
        for phrase in ("Töröld a naptárban szereplő eseményről szóló emléket!",
                       "Töröld a memóriából a naptárban szereplő próba eseményt!",
                       "Jegyezd meg, hogy a naptárban van egy Memória audit esemény!"):
            with self.subTest(phrase=phrase):
                await self.check_forwarded(phrase)
