"""Offline developer-only reset of synthetic encrypted memory."""
import asyncio
from pathlib import Path
import re
import tempfile
import unittest
from types import SimpleNamespace
from urllib.parse import urljoin, urlsplit, parse_qsl
from unittest.mock import AsyncMock

from aiohttp import web
from dashboard import create_dashboard, render
from store import Store


class ResetStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.sqlite3"
        self.store = Store(self.path)
        self.store.add_turn("synthetic pending", "answer")
        self.store.apply([{"action": "add", "fact": "Synthetic fact."}])
        with self.store.db:
            self.store.db.execute("INSERT INTO historical_only VALUES(1,1,?)", (b"digest",))
            self.store.db.execute("INSERT INTO journal_archive VALUES(2,'batch',1,'c','old','answer',1,1)")
            self.store.db.execute("INSERT INTO maintenance_history(kind,created,payload) VALUES('memory',1,'{}')")
            self.store.db.execute("INSERT INTO edit_receipts VALUES('operation',?,0,1,'delete','done')", (b"digest",))

    def tearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    def test_reset_erases_all_replay_sources_and_preserves_encryption_key(self):
        key_path = self.path.with_suffix(".key")
        key_before = key_path.read_bytes()
        counts = self.store.clear_test_memory()
        self.assertEqual(set(counts), {"memories", "turns", "journal_archive",
                                       "historical_only", "maintenance_history", "edit_receipts"})
        self.assertTrue(all(count == 1 for count in counts.values()))
        self.assertEqual(self.store.pending(), [])
        self.assertEqual(self.store.memory_list(), [])
        self.assertEqual(key_path.read_bytes(), key_before)
        self.assertTrue(self.store.db.execute("PRAGMA cipher_version").fetchone()[0])
        self.store.db.close()
        self.store = Store(self.path)
        self.assertEqual(self.store.memory_list(), [])

    def test_reset_rolls_back_every_table_on_error(self):
        self.store.db.execute("CREATE TRIGGER stop_reset BEFORE DELETE ON turns BEGIN SELECT RAISE(ABORT,'stop'); END")
        with self.assertRaises(Exception):
            self.store.clear_test_memory()
        for table in ("memories", "turns", "journal_archive", "historical_only",
                      "maintenance_history", "edit_receipts"):
            self.assertEqual(self.store.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 1)


class ResetDashboardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "test.sqlite3")
        self.store.apply([{"action": "add", "fact": "Synthetic fact."}])

    async def asyncTearDown(self):
        self.store.db.close()
        self.tmp.cleanup()

    @staticmethod
    def handler(app, method):
        return next(route.handler for route in app.router.routes()
                    if route.method == method and route.resource.canonical == "/developer/reset")

    async def test_hidden_by_default_and_rejected_without_developer_mode(self):
        config = (Path(__file__).parents[1] / "nabu_recall/config.yaml").read_text()
        self.assertIn("developer_mode: false", config)
        self.assertNotIn("Teljes tesztmemória törlése", render(self.store, {"version": "test"}))
        app = create_dashboard(self.store, {"version": "test"}, "password",
                               clear_test_memory=AsyncMock())
        with self.assertRaises(web.HTTPForbidden):
            await self.handler(app, "GET")(SimpleNamespace(cookies={}))
        self.assertEqual(len(self.store.memory_list()), 1)

    async def test_single_confirmed_post_requires_session_and_csrf(self):
        callback = AsyncMock(side_effect=self.store.clear_test_memory)
        app = create_dashboard(self.store, {"version": "test"}, "password",
                               developer_mode=True, clear_test_memory=callback)
        login = next(route.handler for route in app.router.routes()
                     if route.method == "POST" and route.resource.canonical == "/login")
        response = await login(SimpleNamespace(post=AsyncMock(return_value={"password": "password"})))
        cookie = response.cookies["recall_ui"].value
        page = await self.handler(app, "GET")(SimpleNamespace(cookies={"recall_ui": cookie}))
        csrf = re.search(r'name="csrf" value="([^"]+)"', page.text).group(1)
        execute = self.handler(app, "POST")
        with self.assertRaises(web.HTTPForbidden):
            await execute(SimpleNamespace(cookies={"recall_ui": cookie},
                                          post=AsyncMock(return_value={"csrf": "bad", "confirm": "yes"})))
        self.assertEqual(callback.await_count, 0)
        response = await execute(SimpleNamespace(cookies={"recall_ui": cookie},
                                      post=AsyncMock(return_value={"csrf": csrf, "confirm": "yes"})))
        callback.assert_awaited_once()
        self.assertEqual(self.store.memory_list(), [])
        target = urlsplit(urljoin("http://ha/api/hassio_ingress/test/developer/reset",
                                  response.headers["Location"]))
        self.assertEqual(target.path, "/api/hassio_ingress/test/")
        home = next(route.handler for route in app.router.routes()
                    if route.method == "GET" and route.resource.canonical == "/")
        dashboard = await home(SimpleNamespace(cookies={"recall_ui": cookie},
                                               query=dict(parse_qsl(target.query))))
        self.assertIn("A tesztmemória törlése sikerült.", dashboard.text)


if __name__ == "__main__":
    unittest.main()
