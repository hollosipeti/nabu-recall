"""APP broker transport tests, using an in-process aiohttp server."""
import asyncio
import importlib.util
from pathlib import Path
import unittest
from aiohttp import web
from aiohttp.test_utils import TestServer, TestClient

spec = importlib.util.spec_from_file_location("recall_broker_test", Path(__file__).resolve().parents[1] / "nabu_recall/proactive_config_channel.py")
broker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(broker)


class BrokerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.broker = broker.ConfigChannels()
        app = web.Application()
        app.router.add_get("/channel", self.broker.connect)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.addAsyncCleanup(self.broker.close)

    async def connect(self):
        ws = await self.client.ws_connect("/channel")
        await ws.send_json({"entry_id": "test"})
        for _ in range(50):
            if "test" in self.broker.entries():
                return ws
            await asyncio.sleep(0.01)
        self.fail("HA channel handshake did not finish")

    async def test_roundtrip(self):
        ws = await self.connect()
        task = asyncio.create_task(self.broker.request("test", "read"))
        request = await ws.receive_json(timeout=2)
        self.assertEqual(request["operation"], "read")
        await ws.send_json({"id": "wrong", "config": {"bad": True}})
        await ws.send_json({"id": request["id"], "config": {"ok": True}})
        self.assertEqual((await asyncio.wait_for(task, 2))["config"], {"ok": True})
        await ws.close()

    async def test_busy_and_disconnect(self):
        ws = await self.connect()
        task = asyncio.create_task(self.broker.request("test", "save", revision="test"))
        await ws.receive_json(timeout=2)
        with self.assertRaises(ConnectionError):
            await self.broker.request("test", "read")
        await ws.close()
        with self.assertRaises(ConnectionError):
            await asyncio.wait_for(task, 2)

    async def test_unavailable(self):
        with self.assertRaises(ConnectionError):
            await self.broker.request("missing", "read")
