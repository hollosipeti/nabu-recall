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


class FastAckTests(unittest.IsolatedAsyncioTestCase):
    """Model the actual HA 2026.12.1 stream drain and upstream loop condition."""

    def setUp(self):
        import sys
        from types import ModuleType
        from unittest.mock import patch
        self.turn = {"operation":"create", "active":True}
        token = routing.reminder_turn.set(self.turn)
        self.addCleanup(routing.reminder_turn.reset, token)
        module = ModuleType("homeassistant.components.conversation.chat_log")
        module.AssistantContent = lambda **kwargs: SimpleNamespace(role="assistant", **kwargs)
        patcher = patch.dict(sys.modules, {module.__name__:module})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.chat = SimpleNamespace(content=[SimpleNamespace(role="user")], published=[])
        self.chat.async_add_assistant_content_without_tools = self.append
        self.chat.async_add_delta_content_stream = self.native_stream

    def append(self, item):
        self.chat.content.append(item)
        self.chat.published.append(item)

    async def native_stream(self, agent_id, stream):
        for item in stream:
            self.chat.content.append(item)
            yield item
            self.chat.published.append(item)

    def result(self, name="nabu_recall__proactive_task", error=False, **data):
        return SimpleNamespace(role="tool_result", tool_name=name,
                               result=SimpleNamespace(error=error, data=data))

    def verified(self, operation="create"):
        self.turn.update(operation=operation, verified=True, attempted=True, verified_task_id="task")
        return self.result(id="task", status="deleted" if operation=="delete" else "pending", delivery_enabled=False)

    async def consume(self, *items):
        return [v async for v in self.chat.async_add_delta_content_stream("agent", items)]

    async def test_native_loop_stops_after_verified_mutation(self):
        result = self.verified()
        original = self.chat.async_add_delta_content_stream
        with routing.reminder_fast_ack(self.chat):
            out = await self.consume(result)
            self.assertEqual(len(out), 2)
            self.assertIs(out[0], result)
            self.assertEqual(out[1].role, "assistant")
            self.assertEqual(out[1].content, routing.MUTATION_ACK["create"])
            self.assertIs(self.chat.content[-1], out[1])
            self.assertEqual(self.chat.published, out)
            self.assertIs(self.turn["fast_ack"], out[1])
            # This is the condition in HA OpenAI's iteration loop.
            self.assertFalse(self.chat.content[-1].role == "tool_result")
        self.assertIs(self.chat.async_add_delta_content_stream, original)

    async def test_update_and_delete_use_actual_ack(self):
        for op in ("update", "delete"):
            with self.subTest(op=op):
                self.turn.clear()
                self.turn.update(active=True, operation=op)
                result = self.verified(op)
                with routing.reminder_fast_ack(self.chat):
                    out = await self.consume(result)
                    self.assertEqual(out[-1].content, routing.MUTATION_ACK[op])

    async def test_discovery_keeps_upstream_loop_open(self):
        with routing.reminder_fast_ack(self.chat):
            out = await self.consume(self.result(name="nabu_recall__proactive_entities", entities=[]))
            self.assertEqual(len(out), 1)
            self.assertEqual(self.chat.content[-1].role, "tool_result")
            self.assertNotIn("fast_ack", self.turn)

    async def test_errors_unverified_and_wrong_id_never_ack(self):
        result = self.verified()
        bad_results = [self.result(error=True, id="task", status="pending", delivery_enabled=False),
                       self.result(id="other", status="pending", delivery_enabled=False),
                       self.result(id="task", status="pending", delivery_enabled=True),
                       self.result(id="task", status="wrong", delivery_enabled=False)]
        with routing.reminder_fast_ack(self.chat):
            for bad in bad_results:
                self.assertEqual(await self.consume(bad), [bad])
            self.turn["verified"] = False
            self.assertEqual(await self.consume(result), [result])
            self.assertNotIn("fast_ack", self.turn)

    async def test_list_proposal_and_question_keep_normal_loop(self):
        for operation, extra in (("list", {}), ("create", {"proposal":{"x":1}}),
                                 ("create", {"question":"Kit?"})):
            self.turn.clear()
            result = self.verified(operation)
            self.turn.update(extra)
            with routing.reminder_fast_ack(self.chat):
                self.assertEqual(await self.consume(result), [result])

    async def test_later_tool_error_is_not_hidden(self):
        result = self.verified()
        later = self.result(error=True)
        with routing.reminder_fast_ack(self.chat):
            self.assertEqual(await self.consume(result, later), [result, later])
            self.assertEqual(self.chat.published, [result, later])

    async def test_stream_exception_restores_method(self):
        original = self.chat.async_add_delta_content_stream
        with self.assertRaises(RuntimeError):
            with routing.reminder_fast_ack(self.chat):
                raise RuntimeError("test")
        self.assertIs(self.chat.async_add_delta_content_stream, original)

    async def test_inactive_context_never_ack(self):
        result = self.verified()
        with routing.reminder_fast_ack(self.chat):
            self.turn["active"] = False
            self.assertEqual(await self.consume(result), [result])

    async def test_no_native_stream_is_safe_fallback(self):
        del self.chat.async_add_delta_content_stream
        with routing.reminder_fast_ack(self.chat):
            self.assertFalse(hasattr(self.chat, "async_add_delta_content_stream"))


    async def test_prepared_proposal_closes_stream_without_write(self):
        proposal = {"recipient":"person.test","channel":"conversation"}
        self.turn.update(proposal=proposal, describe_proposal=lambda p:"Választ is várok. Mentsem?")
        result = self.result(saved=False, confirmation_required=True)
        with routing.reminder_fast_ack(self.chat):
            out = await self.consume(result)
            self.assertEqual(len(out), 2)
            self.assertEqual(out[-1].content, "Választ is várok. Mentsem?")
            self.assertIs(self.turn["fast_ack"], out[-1])
            self.assertIs(self.turn["proposal"], proposal)
            self.assertFalse(self.turn.get("verified"))
            self.assertFalse(self.turn.get("attempted"))
            self.assertEqual(self.chat.published, out)

    async def test_proposal_ack_requires_exact_success_and_no_mutation(self):
        self.turn.update(proposal={"channel":"conversation"}, describe_proposal=lambda p:"Mentsem?")
        with routing.reminder_fast_ack(self.chat):
            for bad in (self.result(error=True, saved=False, confirmation_required=True),
                        self.result(saved=True, confirmation_required=True),
                        self.result(saved=False, confirmation_required=False),
                        self.result(name="nabu_recall__proactive_entities", saved=False, confirmation_required=True)):
                self.assertEqual(await self.consume(bad), [bad])
            result = self.result(saved=False, confirmation_required=True)
            self.turn["attempted"] = True
            self.assertEqual(await self.consume(result), [result])
            self.turn["attempted"] = False
            self.turn["question"] = "Kit?"
            self.assertEqual(await self.consume(result), [result])
            self.assertNotIn("fast_ack", self.turn)

    async def test_proposal_formatting_failure_retains_original_loop(self):
        def fail(proposal):
            raise ValueError("formatting failed")
        self.turn.update(proposal={"channel":"conversation"}, describe_proposal=fail)
        result = self.result(saved=False, confirmation_required=True)
        with routing.reminder_fast_ack(self.chat):
            self.assertEqual(await self.consume(result), [result])
            self.assertNotIn("fast_ack", self.turn)
