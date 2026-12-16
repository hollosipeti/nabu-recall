"""Action-scoped timer tool isolation, with actual guard and mocked HA API."""
import importlib.util
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

guard=load("semantic_timer_guard","custom_components/nabu_recall/calendar_guard.py")
drafts=load("semantic_timer_drafts","custom_components/nabu_recall/proactive_draft.py")

def tool(name):
    return SimpleNamespace(name=name)

def result(name,error=False,data=None):
    return SimpleNamespace(role="tool_result",tool_name=name,
                           result=SimpleNamespace(error=error,data=data or {}))

class TimerIsolationTests(unittest.IsolatedAsyncioTestCase):
    def make_chat(self,tools):
        chat=SimpleNamespace(content=[object()],extra_system_prompt="old",llm_api=object())
        async def provide(*args,**kwargs):
            chat.llm_api=SimpleNamespace(tools=list(tools))
        chat.async_provide_llm_data=provide
        return chat

    async def test_start_exposes_only_native_start(self):
        chat=self.make_chat([tool("intent__HassStartTimer"),tool("HassCancelTimer"),
                             tool("HassTimerStatus"),tool("HassTurnOn"),tool("nabu_recall__calendar_create")])
        original=chat.async_provide_llm_data
        with guard.semantic_timer_scope(chat,"start"):
            self.assertIsNone(chat.llm_api)
            await chat.async_provide_llm_data()
            used=chat.llm_api
            self.assertEqual([t.name for t in used.tools],["intent__HassStartTimer"])
        self.assertIsNone(chat.llm_api)
        self.assertIs(chat.async_provide_llm_data,original)
        self.assertEqual([t.name for t in used.tools],["intent__HassStartTimer"])

    async def test_read_cannot_mutate(self):
        chat=self.make_chat([tool("HassStartTimer"),tool("intent__HassTimerStatus"),tool("HassCancelAllTimers")])
        with guard.semantic_timer_scope(chat,"read"):
            await chat.async_provide_llm_data()
            self.assertEqual([t.name for t in chat.llm_api.tools],["intent__HassTimerStatus"])

    async def test_no_native_timer_never_exposes_unrelated_tools(self):
        chat=self.make_chat([tool("HassTurnOn"),tool("nabu_recall__calendar_create")])
        with self.assertRaises(RuntimeError):
            with guard.semantic_timer_scope(chat,"start"):
                await chat.async_provide_llm_data()
        self.assertIsNone(chat.llm_api)

    async def test_cancel_does_not_expose_cancel_all(self):
        chat=self.make_chat([tool("HassCancelTimer"),tool("HassCancelAllTimers")])
        with guard.semantic_timer_scope(chat,"cancel"):
            await chat.async_provide_llm_data()
            self.assertEqual([t.name for t in chat.llm_api.tools],["HassCancelTimer"])

    def test_result_must_match_action_and_succeed(self):
        self.assertFalse(guard.semantic_timer_result([result("HassTimerStatus")],"start"))
        self.assertFalse(guard.semantic_timer_result([result("HassStartTimer",True)],"start"))
        self.assertFalse(guard.semantic_timer_result([result("HassStartTimer",data={"response_type":"error"})],"start"))
        self.assertFalse(guard.semantic_timer_result([],"start"))
        self.assertTrue(guard.semantic_timer_result([result("intent__HassStartTimer")],"start"))

    def test_travel_flag_retained_in_draft(self):
        store=drafts.Drafts()
        key=("conversation","user",None,None)
        self.assertTrue(store.put(key,"create","Kit emlékeztessek?","Eredeti kérés",semantic_travel=True))
        draft=store.take(key)
        self.assertIs(draft["semantic_travel"],True)
        self.assertIsNone(store.take(key))

if __name__=="__main__":
    unittest.main()
