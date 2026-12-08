"""Actual tool with stubbed HA contracts."""
import asyncio
import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, patch
from test_integrated_llm_calendar import Schema, ToolResult, ToolAnnotations, LLMTools

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
NAME = "_recall_llm_boundary_test"


class ReminderToolTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        stubs = {}
        def mod(name, **attrs):
            m = ModuleType(name)
            m.__dict__.update(attrs)
            stubs[name] = m
            return m
        mod(NAME).__path__ = [str(ROOT)]
        mod(NAME + ".proactive", DOMAIN="nabu_recall", RUNTIME_KEY="proactive_registries")
        mod("probatio", Schema=Schema, Required=lambda s:s, Optional=lambda s:s, In=lambda v:v)
        mod("homeassistant")
        mod("homeassistant.components")
        mod("homeassistant.components.llm", LLMTools=LLMTools)
        mod("homeassistant.components.homeassistant", async_should_expose=lambda *args: True)
        mod("homeassistant.helpers")
        mod("homeassistant.helpers.llm", Tool=object, ToolAnnotations=ToolAnnotations, ToolResult=ToolResult)
        mod("homeassistant.util", dt=SimpleNamespace())
        self.patcher = patch.dict(sys.modules, stubs)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.module = importlib.import_module(NAME + ".proactive_llm")
        self.turn = {"entry_id": "test", "operation": "create", "active": True}
        token = self.module.reminder_turn.set(self.turn)
        self.addCleanup(self.module.reminder_turn.reset, token)
        self.entry = SimpleNamespace(entry_id="test", options={"proactive_enabled": True, "proactive_recipients": {"person.test": ""}})
        self.registry = SimpleNamespace(create=AsyncMock(return_value="task"), list_tasks=AsyncMock(return_value=[]))
        self.hass = SimpleNamespace(data={"nabu_recall": {"proactive_registries": {"test": self.registry}}})
        self.tool = self.module.ReminderTool(self.entry)
        self.args = {"operation": "create", "message": "Test", "recipient": "person.test", "at": "2099-01-01T10:00:00+00:00"}

    async def call(self, args):
        return await self.tool.async_call(self.hass, SimpleNamespace(tool_args=args), SimpleNamespace(assistant="conversation"))

    async def test_parallel_create_only_one_write(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def create(*args, **kwargs):
            started.set()
            await release.wait()
            return "task"
        self.registry.create.side_effect = create
        first = asyncio.create_task(self.call(self.args))
        try:
            await asyncio.wait_for(started.wait(), 2)
            self.assertTrue((await self.call(self.args)).error)
        finally:
            release.set()
        self.assertFalse((await first).error)
        self.registry.create.assert_awaited_once()

    async def test_expired_turn_rejected(self):
        self.turn["active"] = False
        self.assertTrue((await self.call(self.args)).error)
        self.registry.create.assert_not_awaited()

    async def test_create_cannot_list_existing_messages(self):
        self.assertTrue((await self.call({"operation": "list"})).error)
        self.registry.list_tasks.assert_not_awaited()

    async def test_second_create_rejected(self):
        self.assertFalse((await self.call(self.args)).error)
        self.assertTrue((await self.call(self.args)).error)
        self.registry.create.assert_awaited_once()


    async def test_resolved_recipient_cannot_be_substituted(self):
        self.turn["resolved_recipient"] = "person.test"
        self.entry.options["proactive_recipients"]["person.other"] = ""
        self.assertTrue((await self.call(dict(self.args, recipient="person.other"))).error)
        self.registry.create.assert_not_awaited()

    async def test_resolved_recipient_preserved_when_model_omits_it(self):
        self.turn["resolved_recipient"] = "person.test"
        args = dict(self.args)
        del args["recipient"]
        self.assertFalse((await self.call(args)).error)
        self.assertEqual(self.registry.create.call_args.kwargs["recipient"], "person.test")

    async def test_resolved_recipient_not_asked_again(self):
        self.turn["resolved_recipient"] = "person.test"
        self.assertTrue((await self.call({"operation":"clarify", "missing":"recipient"})).error)
        self.registry.create.assert_not_awaited()
