"""Pure relative time cases and ambiguity boundaries."""
import importlib
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
package = ModuleType("_recall_relative_time_test")
package.__path__ = [str(ROOT)]
sys.modules[package.__name__] = package
resolve = importlib.import_module(package.__name__ + ".proactive_relative_time").resolve_relative_time


class RelativeTimeTests(unittest.TestCase):
    now = datetime(2026, 12, 11, 10, 24, 14, tzinfo=timezone.utc)

    def test_numeric_and_hungarian_units(self):
        for phrase, seconds in (
            ("öt perc", 300), ("5 perc", 300), ("huszonkét perc", 1320),
            ("tizenhét perc", 1020), ("negyedóra", 900), ("negyed óra", 900),
            ("fél óra", 1800), ("félóra", 1800), ("másfél óra", 5400),
            ("másfélóra", 5400), ("háromnegyed óra", 2700),
            ("két óra", 7200), ("harminc másodperc", 30), ("egy nap", 86400),
        ):
            with self.subTest(phrase=phrase):
                result=resolve(f"Emlékeztesd Apát {phrase} múlva, hogy ez egy teszt!",self.now)
                self.assertEqual(result,{"field":"at","value":(self.now+timedelta(seconds=seconds)).isoformat(),
                                         "recipient_text":"apát"})

    def test_travel_deadline_not_departure_time(self):
        result=resolve("EmlékeztesdEnikőt, hogy húsz perc múlva érjen a Nyugati pályaudvarra!",self.now,travel=True)
        self.assertEqual(result,{"field":"arrival_at","value":(self.now+timedelta(minutes=20)).isoformat()})

    def test_ambiguous_or_message_time_not_locked(self):
        for text, travel in (
            ("Emlékeztesd Apát, hogy öt perc múlva kapcsolja le a lámpát!",False),
            ("Emlékeztesd Apát öt vagy tíz perc múlva!",False),
            ("Emlékeztesd Apát egy óra húsz perc múlva!",False),
            ("Emlékeztesd Apát öt perc múlva vagy tíz perc múlva!",False),
            ("Emlékeztesd Apát, amikor öt perc múlva bekapcsol a lámpa!",False),
            ("Emlékeztesd Apát nem öt perc múlva!",False),
            ('Emlékeztesd Apát „öt perc múlva” szöveggel!',False),
            ("Emlékeztesd Apát öt perc múlva indulásra!",True),
            ("Emlékeztesd Apát öt perc múlva, hogy délre érjen a Nyugati pályaudvarra!",True),
            ("Emlékeztesd Apát: öt perc múlva indulás!",False),
            ("Emlékeztesd Apát öt perc múlva, hogy a naptári eseményre érjen!",True),
            ("Emlékeztesd Apát nulla perc múlva!",False),
            ("Emlékeztesd Apát 0 perc múlva!",False),
            ("Indíts időzítőt öt perc múlva!",False),
        ):
            with self.subTest(text=text):
                self.assertIsNone(resolve(text,self.now,travel=travel))

    def test_time_clarification_is_scoped(self):
        self.assertIsNone(resolve("öt perc múlva",self.now))
        self.assertEqual(resolve("öt perc múlva",self.now,clarification=True),
                         {"field":"at","value":(self.now+timedelta(minutes=5)).isoformat()})

    def test_dst_elapsed_duration(self):
        local=datetime(2026,3,29,1,55,tzinfo=ZoneInfo("Europe/Budapest"))
        result=resolve("Emlékeztesd Apát tíz perc múlva!",local)
        self.assertEqual(datetime.fromisoformat(result["value"]).astimezone(ZoneInfo("Europe/Budapest")).hour,3)

    def test_channel_instructions_not_auto_recovered(self):
        result=resolve("Emlékeztesd Apát öt perc múlva, hogy ez egy teszt, hangosan!",self.now)
        self.assertEqual(result["field"],"at")
        self.assertNotIn("recipient_text",result)

    def test_draft_retains_original_deadline(self):
        Drafts=importlib.import_module(package.__name__+".proactive_draft").Drafts
        cache=Drafts()
        key=("chat","user",None,None)
        relative=resolve("Emlékeztesd Apát öt perc múlva, hogy ez egy teszt!",self.now)
        self.assertTrue(cache.put(key,"create","Kit emlékeztessek?","Teszt",relative_time=relative))
        saved=cache.take(key)
        self.assertEqual(saved["relative_time"]["value"],(self.now+timedelta(minutes=5)).isoformat())
        self.assertIsNotNone(saved["relative_time"])

    def test_relative_time_independent_word_order_and_notification_verb(self):
        for phrase in (
            "Szólj apának 5 perc múlva, hogy kezdjen el dolgozni.",
            "Öt perc múlva szólj Apának, hogy kezdjen el dolgozni!",
            "Figyelmeztesd Apát öt perc múlva, hogy kezdjen dolgozni!",
            "Tudnál szólni Apának öt perc múlva, hogy kezdje el a munkát?",
            "Öt perc múlva emlékeztesd Apát, hogy hívja fel a szerelőt!",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(resolve(phrase, self.now),
                                 {"field":"at","value":(self.now+timedelta(minutes=5)).isoformat(),
                                  "recipient_text":"apának" if "szólj" in phrase.casefold() or "szólni" in phrase.casefold() else "apát"})

    def test_no_partial_number_parsing(self):
        for phrase in (
            "Szólj Apának -5 perc múlva, hogy induljon!",
            "Szólj Apának mínusz öt perc múlva, hogy induljon!",
            "Szólj Apának 1,5 perc múlva, hogy induljon!",
            "Szólj Apának 1.5 perc múlva, hogy induljon!",
            "Emlékeztesd Apát 0 perc múlva!",
            "Öt perc múlva szólj Apának, hogy húsz perc múlva induljon!",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(resolve(phrase, self.now))

    def test_schedule_validation_respects_message_boundaries(self):
        check = importlib.import_module(package.__name__ + ".proactive_relative_time").impossible_schedule
        for phrase in (
            "Emlékeztess holnap a február 30-i hibás bejegyzés javítására!",
            "Emlékeztesd Apát holnap a 25:00-s hibás időjelölés javítására!",
            "Szólj Apának egy perc múlva, hogy javítsa ki a február 30-án szereplő dátumot!",
            'Emlékeztess holnap a „Február 30-án” című szövegre!',
            "Szólj Apának 1,0 perc múlva a találkozó miatt!",
            "Emlékeztess február 29-én a születésnapra!",
            "Emlékeztess 2096. február 29-én a találkozóra!",
            "Szólj este 24:00-kor a találkozó miatt!",
            "Mondd meg, mit jelent a február 30-i dátum!",
            "Szólj Apának öt perc múlva, hogy a 25:00-s felirat hibás!",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(check(phrase))
        for phrase in (
            "Emlékeztess 2099. február 29-én a találkozóra!",
            "Emlékeztesd Apát június 31-én a számlára!",
            "Szólj Apának 24:15-kor, hogy induljon!",
            "Szólj Apának -1,5 perc múlva, hogy induljon!",
            "Szólj Apának 0,0 perc múlva, hogy induljon!",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNotNone(check(phrase))
        self.assertIsNotNone(check("Február 30-án.", clarification=True))
        self.assertIsNone(check("2096. február 29-én.", clarification=True))
