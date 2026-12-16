"""Real APP handler + encrypted temporary DB + real gateway HTTP transport.

Provider responses are mocked; no HA instance or cloud credentials required.
"""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web, ClientSession, ClientResponseError
from aiohttp.test_utils import TestServer

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"nabu_recall"))

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

TEXT="A próbamérőm most a garázsban van, javítsd ki a helyét!"
OLD="A próbamérőm a kamrában van, kék színű."
NEW="A próbamérőm a garázsban van, kék színű."

class IntentPreviewHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        with patch.dict(os.environ,{"DB_PATH":str(Path(self.temp.name)/"test.sqlite3"),
                                   "BRIDGE_TOKEN":"synthetic-token","OPENAI_API_KEY":"","NR_SEMANTIC_MEMORY":"false"}):
            self.server=load("intent_preview_test_server",ROOT/"nabu_recall/server.py")
        self.addCleanup(self.server.store.db.close)
        self.server.store.apply_confirmed_batch([{"action":"add","fact":OLD}])
        self.record=self.server.store.memory_list()[0]
        self.raw={"plan":{"decision":"plan","operations":[
            {"domain":"memory","action":"update","evidence":TEXT,"target":"próbamérőm",
             "value":"garázs","time_expression":None,"recipient":None,"condition":None}],
            "question":None},"memory_changes":[{"operation_index":0,"action":"update",
                "id":self.record["id"],"fact":NEW}]}
        self.ai=SimpleNamespace(json_answer=AsyncMock(return_value=self.raw), manage=AsyncMock(return_value=[]))
        self.server.ai=self.ai
        # Use the actual registered route and middleware without starting the
        # unrelated dashboard server or periodic learning worker.
        app=web.Application(middlewares=[self.server.authorization])
        for route_path in ("/bridge/intent_preview","/bridge/manage"):
            registered=next(r for r in self.server.app.router.routes()
                            if r.method=="POST" and r.resource.canonical==route_path)
            app.router.add_post(route_path,registered.handler)
        self.http=TestServer(app)
        await self.http.start_server()
        self.addAsyncCleanup(self.http.close)
        self.session=ClientSession()
        self.addAsyncCleanup(self.session.close)
        gateway=load("intent_preview_test_gateway",ROOT/"custom_components/nabu_recall/gateway.py")
        self.bridge=gateway.Bridge(self.session,str(self.http.make_url("/")),"synthetic-token")
        self.gateway=gateway

    async def test_real_transport_and_candidate_selection_no_write(self):
        result=await self.bridge.intent_preview(TEXT)
        self.assertEqual(result["status"],"preview")
        self.assertEqual(result["route"],"memory")
        self.assertFalse(result["authorization"])
        self.assertEqual(result["memory_proposals"],[{"action":"update","id":self.record["id"],"fact":NEW}])
        self.ai.json_answer.assert_awaited_once()
        candidates=self.ai.json_answer.call_args.args[1]["existing_memories"]
        self.assertEqual(candidates,[{"id":self.record["id"],"fact":OLD}])
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    async def test_authentication(self):
        bad=self.gateway.Bridge(self.session,str(self.http.make_url("/")),"bad-token")
        with self.assertRaises(ClientResponseError) as ctx:
            await bad.intent_preview(TEXT)
        self.assertEqual(ctx.exception.status,401)
        self.ai.json_answer.assert_not_awaited()

    async def test_invalid_input_never_calls_provider(self):
        for payload in [{"utterance":""},{"utterance":1},{"utterance":TEXT,"commit":True}]:
            with self.assertRaises(ClientResponseError) as ctx:
                await self.bridge.post("intent_preview",payload)
            self.assertEqual(ctx.exception.status,400)
        self.ai.json_answer.assert_not_awaited()

    async def test_provider_unavailable_no_fallback(self):
        self.server.ai=None
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.intent_preview(TEXT)
        self.assertEqual(ctx.exception.status,503)
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_invalid_plan_no_write(self):
        self.raw["memory_changes"][0]["id"]=999999
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.intent_preview(TEXT)
        self.assertEqual(ctx.exception.status,502)
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_clarify_no_write(self):
        self.ai.json_answer.return_value={"plan":{"decision":"clarify","operations":[],
            "question":"Hová került a próbamérő?"},"memory_changes":[]}
        result=await self.bridge.intent_preview("Javítsd ki a próbamérőm helyét!")
        self.assertEqual(result["route"],"clarify")
        self.assertFalse(result["authorization"])
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_manage_actual_commit_one_call(self):
        self.server.semantic_memory=True
        text="Javítsd ki: a próbamérőm a garázsban van!"
        self.raw["plan"]["operations"][0]["evidence"]=text
        result=await self.bridge.manage(text)
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual(result["effects"],[{"action":"update","before":OLD,"after":NEW}])
        self.assertEqual(self.server.store.memory_list()[0]["fact"],NEW)
        self.ai.json_answer.assert_awaited_once()
        self.ai.manage.assert_not_awaited()

    async def test_default_preserves_old_parser(self):
        self.ai.manage.return_value=[{"action":"update","id":self.record["id"],"fact":NEW}]
        result=await self.bridge.manage("Javítsd ki: a próbamérőm a garázsban van!")
        self.assertEqual(result["status"],"confirmed")
        self.ai.manage.assert_awaited_once()
        self.ai.json_answer.assert_not_awaited()

    async def test_semantic_manage_no_other_domain(self):
        self.server.semantic_memory=True
        text="Javítsd ki: a próbamérőm a garázsban van!"
        self.raw["plan"]["operations"][0]["evidence"]=text
        self.raw["plan"]["operations"].append(
            {"domain":"ha","action":"read","evidence":text,"target":"garázs",
             "value":None,"time_expression":None,"recipient":None,"condition":None})
        result=await self.bridge.manage(text)
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.ai.manage.assert_not_awaited()

    async def test_semantic_manage_no_action_conflict(self):
        self.server.semantic_memory=True
        text="Javítsd ki: a próbamérőm a garázsban van!"
        self.raw["plan"]["operations"][0].update(action="delete",evidence=text)
        self.raw["memory_changes"][0].update(action="delete",fact=None)
        result=await self.bridge.manage(text)
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.ai.manage.assert_not_awaited()

    async def test_semantic_manage_error_never_retries_old_parser(self):
        self.server.semantic_memory=True
        self.ai.json_answer.side_effect=ValueError("Invalid response")
        result=await self.bridge.manage("Javítsd ki: a próbamérőm a garázsban van!")
        self.assertEqual(result["status"],"error")
        self.ai.json_answer.assert_awaited_once()
        self.ai.manage.assert_not_awaited()
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_manage_bulk_policy_before_ai(self):
        self.server.semantic_memory=True
        result=await self.bridge.manage("Töröld az összes emléket!")
        self.assertEqual(result["status"],"blocked")
        self.ai.json_answer.assert_not_awaited()
        self.ai.manage.assert_not_awaited()

    async def test_semantic_manage_clarifies_without_write(self):
        self.server.semantic_memory=True
        self.ai.json_answer.return_value={"plan":{"decision":"clarify","operations":[],
            "question":"Hová került a próbamérő?"},"memory_changes":[]}
        result=await self.bridge.manage("Javítsd ki a próbamérőm helyét!")
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(result["message"],"Hová került a próbamérő?")
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.ai.manage.assert_not_awaited()

if __name__=="__main__":
    unittest.main()
