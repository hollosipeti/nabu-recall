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
    async def test_learning_review_requires_session_and_row_csrf_and_preserves_journal(self):
        import re
        from aiohttp.test_utils import TestClient, TestServer
        from dashboard import create_dashboard, _signed_session
        from store import LEARNING_DISMISSED, LEARNING_REVIEW
        from unittest.mock import Mock, patch

        with tempfile.TemporaryDirectory() as directory:
            store = Store(os.path.join(directory, "db.sqlite3"))
            self.addCleanup(store.db.close)
            ids = [store.add_turn(f"Próba {index}", "Válasz") for index in range(2)]
            with store.db:
                store.db.execute("UPDATE turns SET processed=?", (LEARNING_REVIEW,))
            retry = Mock()
            key = b"synthetic dashboard key"
            with patch("dashboard.secrets.token_bytes", return_value=key):
                app = create_dashboard(store, {}, password="fixture", retry_learning=retry)
            async with TestClient(TestServer(app)) as client:
                response = await client.post("/learning-review", data={})
                self.assertEqual(response.status, 403)
                client.session.cookie_jar.update_cookies({"recall_ui": _signed_session(key)})
                page = await (await client.get("/?tab=turns")).text()
                forms = re.findall(r'name="row" value="(\d+)".*?name="fingerprint" value="(\w+)".*?name="csrf" value="(\w+)"', page)
                self.assertEqual([int(row) for row, _, _ in forms], ids)
                for (row, fingerprint, csrf), action in zip(forms, ("retry", "dismiss")):
                    fields = dict(row=row, fingerprint=fingerprint, csrf="0" * 64, action=action)
                    self.assertEqual((await client.post("/learning-review", data=fields)).status, 403)
                    fields["csrf"] = csrf
                    result = await client.post("/learning-review", data=fields, allow_redirects=False)
                    self.assertEqual(result.status, 303)
                    self.assertEqual((await client.post("/learning-review", data=fields)).status, 409)
            retry.assert_called_once_with()
            self.assertEqual([row["id"] for row in store.pending()], [ids[0]])
            self.assertEqual(store.recent_turns()[0]["processed"], LEARNING_DISMISSED)
            self.assertEqual(len(store.recent_turns()), 2)

    async def test_app_session_reuse_keeps_per_request_credentials_and_timeout(self):
        from ai import AI
        from test_memory_recall_http import server
        from unittest.mock import AsyncMock, MagicMock, patch

        response = AsyncMock(status=200)
        response.json.return_value = {"choices": [{"message": {"content": "{}"}}]}
        session = MagicMock()
        session.post.return_value.__aenter__.return_value = response
        manager = MagicMock()
        manager.__aenter__.return_value = session
        app = {}
        with patch.object(server, "ClientSession", return_value=manager) as create:
            transport = server.openai_transport(app)
            await anext(transport)
            try:
                for key, timeout in [("fixture-first", 7), ("fixture-second", 12)]:
                    await AI(key, session=app["openai_session"]).json_answer("Test", {}, timeout=timeout)
            finally:
                await transport.aclose()
        create.assert_called_once_with()
        manager.__aexit__.assert_awaited_once()
        self.assertEqual([call.kwargs["timeout"].total for call in session.post.call_args_list], [7, 12])
        self.assertEqual([call.kwargs["headers"]["Authorization"] for call in session.post.call_args_list],
                         ["Bearer fixture-first", "Bearer fixture-second"])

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
