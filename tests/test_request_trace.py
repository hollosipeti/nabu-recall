"""Ensure tracing is correlated, authenticated and limited to fixed metadata."""
import asyncio
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

_BOOT = tempfile.TemporaryDirectory()
with patch.dict(os.environ, {"DB_PATH": str(Path(_BOOT.name) / "boot.db")}):
    import server
from ai import AI
from dashboard import create_dashboard
from store import Store
from turn_trace import RequestTraces, report, sanitize_summary

PRIVATE = "titkos tartalom, API-kulcs és person.teszt"
IDENT = "a" * 32


class RequestTraceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        store = Store(str(Path(directory.name) / "db"))
        self.addCleanup(store.db.close)
        store.enable_fact_memory()
        traces = self.traces = RequestTraces()
        model = AI("synthetic-key")
        before = store.memory_list()
        self.store = store
        self.before = before
        variables = patch.multiple(server, store=store, token="fixture", lock=asyncio.Lock(),
                                   ai=model, traces=traces)
        variables.start()
        self.addCleanup(variables.stop)
        self.model = model
        bridge = web.Application(middlewares=[server.authorization, traces.observe])
        bridge.router.add_post("/bridge/manage", server.manage)
        bridge.router.add_post("/bridge/recall", server.recall)
        bridge.router.add_post("/bridge/turn", server.log_turn)
        self.client = TestClient(TestServer(bridge))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.headers = {"X-Recall-Token": "fixture", "X-Nabu-Trace": IDENT, "X-Nabu-Step": "1"}

    async def test_timeout_and_export_without_request_text_or_extra_calls(self):
        plan = {"mode": "write", "operations": [{"op": "create", "label": "próbahely", "owner": None,
                "facts": [{"property": "cím", "value": "Mintaváros, Példa utca 24–26"}]}]}
        data = {"utterance": "Jegyezd meg a próbahely címét.", "intent": {"action": "add"}}
        with patch.object(self.model, "_request", side_effect=[plan, TimeoutError()]) as model:
            response = await self.client.post("/bridge/manage", headers=self.headers, json=data)
            self.assertEqual((await response.json())["reason"], "scope_review_timeout")
        self.assertEqual(model.await_count, 2)
        response = await self.client.post("/bridge/turn", headers=self.headers, json={
            "user": PRIVATE, "assistant": PRIVATE, "conversation_id": PRIVATE, "native_only": True,
            "request_trace": {"elapsed_ms": 20, "outcome": "returned", "calls": [["manage", "returned", 12]],
                              "tools": [[PRIVATE, PRIVATE], ["memory_manage", "error"]], "secret": PRIVATE}})
        self.assertEqual(response.status, 200)
        trace = self.traces.items[IDENT]
        summary, lines = report(trace)
        self.assertIn("Az írás el sem indult", summary)
        self.assertIn("Írási terv ellenőrzése · Időtúllépés", "\n".join(lines))
        self.assertNotIn(PRIVATE, repr(trace))
        self.assertEqual(self.store.memory_list(), self.before)
        dashboard = create_dashboard(self.store, {"request_traces": self.traces}, "fixture")
        async with TestClient(TestServer(dashboard)) as client:
            response = await client.get(f"/diagnostics/{IDENT}")
            self.assertEqual(response.status, 403)
            await client.post("/login", data={"password": "fixture"}, allow_redirects=False)
            response = await client.get("/?tab=diagnostics")
            self.assertIn("Mi történt?", await response.text())
            response = await client.get(f"/diagnostics/{IDENT}")
            self.assertEqual(response.status, 200)
            self.assertNotIn(PRIVATE, await response.text())

    async def test_combined_reference_reuse_is_reported_as_reference(self):
        async def combined(store, model, index, query, history, reference):
            return await reference(terms=["próba"])

        with patch.multiple(server, RECALL_SEARCH_MODE="combined", combined_recall=combined):
            with patch.object(server, "reference_recall", return_value={"context": "fixture"}):
                result = await self.client.post("/bridge/recall", headers=self.headers,
                                                json={"query": "próba", "on_demand": True})
        self.assertEqual(await result.json(), {"context": "fixture"})
        events = self.traces.items[IDENT]["app"][1]["events"]
        self.assertEqual(events, [("route", "combined", None), ("route", "reference_reused", None)])

    async def test_legacy_or_forged_ids_do_not_fill_trace_buffer(self):
        for headers in ({}, {**self.headers, "X-Nabu-Trace": PRIVATE}):
            response = await self.client.post("/bridge/manage", headers=headers, json={})
            self.assertEqual(response.status, 401 if not headers else 200)
        self.assertEqual(self.traces.items, {})

    def test_bounds_and_wrong_types(self):
        summary = sanitize_summary({"tools": [[{}, []]] * 100, "calls": [[{}, "error", True]] * 100,
                                    "outcome": PRIVATE, "upstream_ms": float("inf")})
        self.assertEqual(summary["tools"], [("other_tool", "unverified")] * 16)
        self.assertEqual(summary["calls"], [])
        self.assertIsNone(summary["upstream_ms"])
        self.assertEqual(summary["outcome"], "unverified")
        for i in range(32):
            request = SimpleNamespace(headers={"X-Nabu-Trace": f"{i:032x}"})
            self.traces.append_turn(request, {"outcome": "returned"}, True)
        self.assertEqual(len(self.traces.items), 30)
        self.assertNotIn("0" * 32, self.traces.items)
