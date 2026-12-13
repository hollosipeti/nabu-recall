"""Verify real HTTP connection reuse and request contract without OpenAI."""
import unittest
from unittest.mock import patch
import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
from ai import AI, OpenAIRequestError

class SharedSessionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.transports = []
        self.requests = []
        async def handler(request):
            self.transports.append(request.transport)
            self.requests.append((await request.json(), request.headers.get("Authorization"),
                                  request.headers.get("Cookie")))
            if len(self.requests) == 2:
                return web.json_response({"error":{"code":"rate_limit"}}, status=429)
            response = web.json_response({"choices":[{"message":{"content":"{}"}}],
                                           "usage":{"prompt_tokens":10,"completion_tokens":2}})
            response.set_cookie("test", "not-persisted")
            return response
        app = web.Application()
        app.router.add_post("/v1/chat/completions", handler)
        self.server = TestServer(app)
        await self.server.start_server()
        self.addAsyncCleanup(self.server.close)
        self.ai = AI("synthetic-key")
        self.addAsyncCleanup(self.ai.close)

    async def test_reuse_after_http_error_and_per_request_timeout(self):
        original = aiohttp.ClientSession.post
        timeouts = []
        def redirected(session, url, **kwargs):
            timeouts.append(kwargs["timeout"].total)
            return original(session, self.server.make_url("/v1/chat/completions"), **kwargs)
        from performance import Performance
        telemetry = Performance()
        with patch("ai.PERFORMANCE", telemetry), patch.object(aiohttp.ClientSession, "post", redirected):
            self.assertEqual(await self.ai.json_answer("terms array only", {"q":"test"}, 7), {})
            session = self.ai._session
            with self.assertRaises(OpenAIRequestError) as error:
                await self.ai.json_answer("turn_ids", {}, 9)
            self.assertEqual(error.exception.status,429)
            self.assertEqual(await self.ai.json_answer("turn_ids", {}, 16), {})
            self.assertIs(self.ai._session,session)
        stages = telemetry.snapshot()["stages"]
        self.assertEqual(stages["api_search_terms"]["count"],1)
        self.assertEqual(stages["api_recall"]["errors"],1)
        self.assertEqual(stages["api_recall"]["count"],2)
        self.assertEqual(stages["api_maintenance"]["count"],0)
        self.assertEqual(timeouts,[7,9,16])
        self.assertTrue(all(t is self.transports[0] for t in self.transports))
        self.assertTrue(all(r[1]=="Bearer synthetic-key" and r[2] is None for r in self.requests))
        self.assertEqual(self.requests[0][0]["messages"][1]["content"], '{"q": "test"}')
        await self.ai.close()
        self.assertTrue(session.closed)
        await self.ai.close()

    async def test_lazy_session_creation(self):
        self.assertIsNone(self.ai._session)
        await self.ai.close()
        self.assertIsNone(self.ai._session)

    async def test_recall_unknown_contract_uses_single_existing_call(self):
        from unittest.mock import AsyncMock
        response = {"memory_ids":[], "turn_ids":[], "unknown_current_fact":True}
        with patch.object(self.ai, "json_answer", new=AsyncMock(return_value=response)) as call:
            result = await self.ai.recall("Milyen színű a próbalámpa?", [], [])
            self.assertEqual(result,response)
            call.assert_awaited_once()
            self.assertIn("unknown_current_fact: true",call.call_args.args[0])
            self.assertIn("Never set it for mixed, live, historical",call.call_args.args[0])
