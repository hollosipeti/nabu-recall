"""Simple dashboard tests; no HA installation or API credentials needed."""
import sys, os, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "nabu_recall"))
from store import Store
from dashboard import render

class DashboardStorageTests(unittest.TestCase):
    def test_statistics_and_original_text(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(os.path.join(d, "db.sqlite3"))
            store.add_turn("a <test>", "válasz")
            stats = store.statistics()
            self.assertEqual(stats["turns"], 1)
            self.assertEqual(stats["pending"], 1)
            self.assertEqual(stats["retention_days"], 45)
            self.assertEqual(store.recent_turns()[0]["user_text"], "a <test>")
            store.processed([1])
            self.assertEqual(store.statistics()["pending"], 0)
            page=render(store, {"version":"1.0.1"}, "turns")
            self.assertIn("v1.0.1 · HAOS ingress",page)
            self.assertNotIn("v0.2.0 · HAOS ingress",page)
            audit=render(store, {"version":"1.0.1"}, "audit")
            self.assertIn("Naplóellenőrzés",audit)
            self.assertIn("Hiányzó válasz",audit)
            self.assertIn("NINCS VÉGREHAJTÁS",audit)
            self.assertIn("Előzetes tisztítási besorolás",audit)
            self.assertIn("Feldolgozatlan",audit)
            self.assertNotIn("a <test>",audit)
            self.assertEqual(stats["turns"],store.statistics()["turns"])
            store.db.close()

    def test_performance_compact_preserves_all_metrics(self):
        from dashboard import render_performance
        from performance import Performance, STAGES, ROUTES
        from html.parser import HTMLParser
        class DetailsParser(HTMLParser):
            def __init__(self):
                super().__init__()
                self.details = []
            def handle_starttag(self, tag, attrs):
                if tag == "details":
                    self.details.append(dict(attrs))
        metrics = Performance()
        for key in STAGES:
            metrics.record(key, 1234.0, "error" if key == "api_recall" else "returned")
        for key in ROUTES:
            metrics.route(key)
        before = metrics.snapshot()
        usage = {"recall": {"calls": 1, "input": 123, "output": 45, "unreported": 0}}
        page = render_performance({"performance": metrics, "token_usage": usage})
        parser = DetailsParser()
        parser.feed(page)
        self.assertEqual(len(parser.details), 4)
        self.assertTrue(all("open" not in attrs for attrs in parser.details))
        for label in STAGES.values():
            self.assertEqual(page.count(label), 1)
        for label in ROUTES.values():
            self.assertIn(label, page)
        self.assertIn("<strong>168</strong>", page)
        self.assertIn("28.6%", page)
        self.assertIn("<td>123</td>", page)
        self.assertIn("<td>45</td>", page)
        self.assertIn("<td>1.234</td>", page)
        self.assertEqual(before, metrics.snapshot())

    def test_performance_empty_data_is_not_zero_latency(self):
        from dashboard import render_performance
        page = render_performance({})
        self.assertIn("<strong>—</strong>", page)
        self.assertIn("Még nincs jelentett API-válasz.", page)
        self.assertNotIn("0.000", page)
        self.assertIn("Memória-AI kihagyása: <strong>—</strong> (0/0 APP recall útvonal)", page)
