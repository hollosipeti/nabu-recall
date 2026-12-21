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

    def test_activity_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(os.path.join(d, "db.sqlite3"))
            self.addCleanup(store.db.close)
            page = render(store, {"activity": lambda: (True, False, 2)})
            self.assertIn("data-activity='1,0,2'", page)


class ActivityTests(unittest.IsolatedAsyncioTestCase):
    async def test_timeout_and_cancellation_release_counter(self):
        import asyncio
        from ai import AI
        from unittest.mock import patch
        ai = AI("synthetic")
        for error in (TimeoutError, asyncio.CancelledError):
            async def fail(*args):
                self.assertEqual(ai.active_calls, 1)
                raise error("secret-message")
            with patch.object(ai, "_request", fail), self.assertLogs("nabu_recall.ai") as logs:
                with self.assertRaises(error):
                    await ai.json_answer("secret-prompt", {})
            self.assertEqual(ai.active_calls, 0)
            self.assertIn(error.__name__, logs.output[-1])
            self.assertNotIn("secret", str(logs.output))
