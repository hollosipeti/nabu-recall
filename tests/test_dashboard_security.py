"""Ingress dashboard independent-password tests; no changes to SQLite content."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from aiohttp.test_utils import TestClient, TestServer
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"nabu_recall"))
from dashboard import create_dashboard, render, storage_metrics, _signed_session, _valid_session, SESSION_AGE
from store import Store

class DashboardAuthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.store = Store(os.path.join(self.folder.name, "db.sqlite3"))
        self.store.add_turn("private transcript", "private response")
        self.store.apply([{"action":"add", "fact":"confidential memory"}])
        self.state = {"version":"1.0.0"}
        self.clients=[]

    async def asyncTearDown(self):
        for client in self.clients:
            await client.close()
        self.store.db.close()
        self.folder.cleanup()

    async def client_for(self, password):
        app=create_dashboard(self.store,self.state,password)
        client=TestClient(TestServer(app), cookie_jar=None)
        await client.start_server()
        self.clients.append(client)
        return client

    async def test_missing_password_fails_closed(self):
        client=await self.client_for("")
        response=await client.get("/")
        page=await response.text()
        self.assertIn("zárolva",page)
        self.assertNotIn("confidential memory",page)
        self.assertNotIn("private transcript",page)
        response=await client.post("/login",data={"password":"x"})
        self.assertEqual(response.status,403)

    async def test_login_and_protected_tabs(self):
        client=await self.client_for("long test password 123")
        page=await (await client.get("/?tab=memories")).text()
        self.assertNotIn("confidential memory",page)
        bad=await client.post("/login",data={"password":"wrong"},allow_redirects=False)
        self.assertEqual(bad.status,401)
        ok=await client.post("/login",data={"password":"long test password 123"},allow_redirects=False)
        self.assertEqual(ok.status,303)
        cookie=ok.cookies["recall_ui"].value
        for tab, secret in [("memories","confidential memory"),("turns","private transcript"),("storage","Memória és tárhely")]:
            response=await client.get("/?tab="+tab, headers={"Cookie":"recall_ui="+cookie})
            self.assertEqual(response.status,200)
            self.assertIn(secret,await response.text())
        logout=await client.post("/logout",headers={"Cookie":"recall_ui="+cookie},allow_redirects=False)
        self.assertEqual(logout.status,303)

    async def test_tampered_cookie_rejected(self):
        client=await self.client_for("long test password 123")
        response=await client.get("/",headers={"Cookie":"recall_ui=12345.abcdef"})
        self.assertNotIn("confidential memory",await response.text())

    async def test_no_sensitive_state_mutation(self):
        before=self.store.statistics()
        page=render(self.store,self.state,"storage")
        self.assertIn("Memória és tárhely",page)
        self.assertIn("Szabad tárhely",page)
        self.assertIn("Adatbázis + WAL/SHM",page)
        self.assertEqual(before,self.store.statistics())
        self.assertGreater(storage_metrics(self.store)["database"],0)

    def test_expiry_and_signature(self):
        key=b"test secret"
        token=_signed_session(key,100)
        self.assertTrue(_valid_session(token,key,101))
        self.assertEqual(SESSION_AGE, 600)
        self.assertTrue(_valid_session(token,key,699))
        self.assertFalse(_valid_session(token,key,700))
        self.assertFalse(_valid_session(token,b"different key",101))
        self.assertFalse(_valid_session(token,key, 100 + SESSION_AGE))



    async def test_performance_tab_uses_same_password_and_never_renders_transcript(self):
        from performance import Performance
        self.state["performance"] = Performance()
        self.state["performance"].record("recall_total", 1234.0, "returned")
        self.state["performance"].route("live_skip")
        self.state["token_usage"] = {"recall":{"calls":1,"input":123,"output":45,"unreported":0}}
        client = await self.client_for("long test password 123")
        page = await (await client.get("/?tab=performance")).text()
        self.assertNotIn("Teljesítmény – APP", page)
        ok = await client.post("/login", data={"password":"long test password 123"}, allow_redirects=False)
        self.assertEqual(ok.status,303)
        response = await client.get("/?tab=performance",
            headers={"Cookie":"recall_ui="+ok.cookies["recall_ui"].value})
        page = await response.text()
        self.assertIn("Teljesítmény – APP",page)
        self.assertIn("<td>1.234</td>",page)
        self.assertIn("<td>123</td>",page)
        self.assertIn("<dt>Élő kérés – memória-AI kihagyva</dt><dd>1</dd>",page)
        self.assertNotIn("private transcript",page)
        self.assertNotIn("confidential memory",page)
        self.assertEqual(self.store.statistics()["turns"],1)
        self.assertEqual(self.store.statistics()["memories"],1)


    async def test_performance_export_is_protected_complete_and_read_only(self):
        from performance import Performance, STAGES, ROUTES
        from dashboard import performance_report
        metrics = Performance()
        for stage in STAGES:
            metrics.record(stage, 1234.5, "error" if stage == "api_recall" else "ok")
        for route in ROUTES:
            metrics.route(route)
        self.state["performance"] = metrics
        self.state["token_usage"] = {"recall":{"calls":1,"input":123,"output":45,"unreported":0}}
        before = metrics.snapshot()
        db_before = self.store.statistics()
        client = await self.client_for("long test password 123")
        url = "/?tab=performance&format=txt"
        blocked = await client.get(url)
        self.assertNotIn("stage\tcount", await blocked.text())
        self.assertNotIn("Content-Disposition", blocked.headers)
        ok = await client.post("/login", data={"password":"long test password 123"}, allow_redirects=False)
        response = await client.get(url, headers={"Cookie":"recall_ui="+ok.cookies["recall_ui"].value})
        self.assertEqual(response.status, 200)
        self.assertEqual(response.content_type, "text/plain")
        self.assertEqual(response.charset, "utf-8")
        self.assertIn("nabu_recall_performance.txt", response.headers["Content-Disposition"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        body = await response.text()
        for stage in STAGES:
            self.assertIn(stage+"\t1\t", body)
        for route in ROUTES:
            self.assertIn(route+"\t1", body)
        self.assertIn("recall\t1\t123\t45\t0", body)
        self.assertIn("Jelentett tokenek: 168", body)
        self.assertIn("Memória-AI kihagyása: 28.6% (2/7)", body)
        self.assertNotIn("private transcript", body)
        self.assertNotIn("confidential memory", body)
        self.assertNotIn("long test password", body)
        self.assertEqual(before, metrics.snapshot())
        self.assertEqual(db_before, self.store.statistics())
        self.assertIn("—", performance_report({}))
