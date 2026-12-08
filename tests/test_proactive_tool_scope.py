"""Offline tests of the exact turn-local Assist tool scope."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location("recall_tool_scope_test", Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/proactive_intent.py")
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)


class Chat:
    def __init__(self):
        self.llm_api = SimpleNamespace(tools=[SimpleNamespace(name="normal")])
        self.extra_system_prompt = "normal prompt"
        self.content = ["normal system", "user"]
        self.built = 0

    async def async_provide_llm_data(self):
        if self.llm_api is not None:
            return
        self.built += 1
        self.llm_api = SimpleNamespace(tools=[SimpleNamespace(name="normal"),
            SimpleNamespace(name="nabu_recall__proactive_task")])
        self.extra_system_prompt = "isolated"
        self.content[0] = "isolated system"


class ScopeTests(unittest.IsolatedAsyncioTestCase):
    async def test_fresh_scope_and_no_capability_restore(self):
        chat = Chat()
        original_api = chat.llm_api
        with routing.reminder_tool_scope(chat):
            self.assertIsNone(chat.llm_api)
            await chat.async_provide_llm_data()
            scoped = chat.llm_api
            self.assertEqual([t.name for t in scoped.tools], ["nabu_recall__proactive_task"])
            await chat.async_provide_llm_data()
            self.assertEqual(chat.built, 2)
        self.assertIsNone(chat.llm_api)
        self.assertEqual(chat.extra_system_prompt, "normal prompt")
        self.assertEqual(chat.content[0], "normal system")
        self.assertEqual([t.name for t in scoped.tools], ["nabu_recall__proactive_task"])
        self.assertEqual([t.name for t in original_api.tools], ["normal"])
        self.assertNotIn("async_provide_llm_data", chat.__dict__)

    async def test_missing_tool_fails_closed(self):
        chat = Chat()
        async def provide():
            chat.llm_api = SimpleNamespace(tools=[SimpleNamespace(name="normal")])
        chat.async_provide_llm_data = provide
        with self.assertRaises(RuntimeError):
            with routing.reminder_tool_scope(chat):
                await chat.async_provide_llm_data()
        self.assertIsNone(chat.llm_api)
        self.assertIs(chat.async_provide_llm_data, provide)


    async def test_only_exact_read_only_discovery_and_task_are_retained(self):
        chat = Chat()
        async def provide():
            chat.llm_api = SimpleNamespace(tools=[
                SimpleNamespace(name="intent__schedule_command"),
                SimpleNamespace(name="homeassistant__GetLiveContext"),
                SimpleNamespace(name="nabu_recall__proactive_task"),
                SimpleNamespace(name="nabu_recall__proactive_entities"),
                SimpleNamespace(name="nabu_recall__calendar_edit")])
        chat.async_provide_llm_data = provide
        with routing.reminder_tool_scope(chat):
            await chat.async_provide_llm_data()
            self.assertEqual([t.name for t in chat.llm_api.tools],
                ["nabu_recall__proactive_task", "nabu_recall__proactive_entities"])
        self.assertIsNone(chat.llm_api)

    async def test_duplicate_discovery_fails_closed(self):
        chat = Chat()
        async def provide():
            chat.llm_api = SimpleNamespace(tools=[
                SimpleNamespace(name="nabu_recall__proactive_task"),
                SimpleNamespace(name="nabu_recall__proactive_entities"),
                SimpleNamespace(name="nabu_recall__proactive_entities")])
        chat.async_provide_llm_data = provide
        with self.assertRaises(RuntimeError):
            with routing.reminder_tool_scope(chat):
                await chat.async_provide_llm_data()
        self.assertIsNone(chat.llm_api)
