"""Memory-only synthesis, evidence reuse and exact answers without a HA VM."""
import ast
import importlib.util
import re
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

ROOT=Path(__file__).resolve().parents[1]
HA=ROOT/"custom_components/nabu_recall"

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,HA/path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

guard=load("semantic_read_guard","calendar_guard.py")
exact=load("semantic_read_exact","exact_recall.py")
pref=load("semantic_read_preference","current_preference_reply.py")

class SemanticRecallTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tree=ast.parse((HA/"conversation.py").read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="RecallAgent")
        node=next(n for n in cls.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_semantic_recall")
        self.history=[{"id":2,"role":"assistant","text":"Régi hely."}]
        self.chat=SimpleNamespace(conversation_id="session",content=[object()],
                                  llm_api=object(),delta_listener=Mock())
        async def provide(*args,**kwargs):
            self.chat.llm_api=SimpleNamespace(tools=[
                SimpleNamespace(name="HassTurnOn"),SimpleNamespace(name="web_search"),
                SimpleNamespace(name="nabu_recall__calendar_create")])
        self.chat.async_provide_llm_data=provide
        self.bridge=SimpleNamespace(semantic_recall=AsyncMock(),recall=AsyncMock(),manage=AsyncMock())
        self.user=SimpleNamespace(text="Hol van a próbamérőm?",conversation_id="session",
            context=object(),language="hu",device_id="device",satellite_id=None,extra_system_prompt=None)
        self.agent=SimpleNamespace(hass=SimpleNamespace(async_create_background_task=Mock()),
            _reminder_reply=Mock(side_effect=lambda u,s,c:(s,c)),_log=Mock(return_value=None))
        self.reply=SimpleNamespace(conversation_id="session")
        self.used_api=None
        async def converse(*args,**kwargs):
            self.assertEqual(kwargs["text"],self.user.text)
            await self.chat.async_provide_llm_data()
            self.used_api=self.chat.llm_api
            self.assertEqual(self.used_api.tools,[])
            return self.reply
        self.converse=AsyncMock(side_effect=converse)
        self.mask=Mock(return_value=nullcontext())
        env={"history_candidates":lambda chat:self.history,
             "extract_precise":exact.extract_precise,
             "extract_current_preference":pref.extract_current_preference,
             "compose_instructions":lambda existing,memory:memory,
             "scoped_memory_history":self.mask,
             "semantic_memory_read_scope":guard.semantic_memory_read_scope,
             "suppress_nested_text":nullcontext,
             "conversation":SimpleNamespace(async_converse=self.converse),
             "extract_spoken_answer":lambda r:"A kamrában.", "re":re}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual semantic recall>","exec"),env)
        self.fn=env[node.name]

    async def turn(self,terms=None):
        return await self.fn(self.agent,self.user,self.bridge,"upstream",self.chat,terms)

    async def test_memory_synthesis_no_external_tools_and_masks_obsolete_history(self):
        context="RETRIEVED HISTORICAL DATA.\nFact: A próbamérőm a kamrában van."
        self.bridge.semantic_recall.return_value={"context":context,"obsolete_history_ids":[2]}
        original=self.chat.async_provide_llm_data
        result=await self.turn(["próbamérő"])
        self.assertIs(result,self.reply)
        self.bridge.semantic_recall.assert_awaited_once_with(self.user.text,self.history,["próbamérő"])
        self.mask.assert_called_once_with(self.chat,context,[2],self.history)
        self.assertIsNone(self.chat.llm_api)
        self.assertIs(self.chat.async_provide_llm_data,original)
        self.assertEqual(self.used_api.tools,[])
        self.bridge.recall.assert_not_awaited()
        self.bridge.manage.assert_not_awaited()

    async def test_unavailable_is_not_reported_as_no_match(self):
        self.bridge.semantic_recall.return_value={"context":"","warning":"AI unavailable"}
        spoken,_=await self.turn()
        self.assertIn("nem érhető el",spoken)
        self.converse.assert_not_awaited()

    async def test_no_evidence_does_not_invoke_upstream(self):
        self.bridge.semantic_recall.return_value={"context":""}
        spoken,_=await self.turn()
        self.assertIn("Nem találtam",spoken)
        self.converse.assert_not_awaited()

    async def test_structured_birth_date_readback_without_answer_model(self):
        self.user.text="Teszt Anna születési dátuma?"
        self.bridge.semantic_recall.return_value={"context":"CURRENT CONFIRMED DURABLE FACTS ONLY.\nFact: Teszt Anna születési dátuma: 2001. január 1."}
        spoken,_=await self.turn()
        self.assertIn("2001. január 1.",spoken)
        self.converse.assert_not_awaited()

    async def test_timeout_does_not_use_other_route(self):
        self.bridge.semantic_recall.side_effect=TimeoutError()
        spoken,_=await self.turn()
        self.assertIn("nem ellenőrizhető",spoken)
        self.converse.assert_not_awaited()
        self.bridge.semantic_recall.assert_awaited_once()
        self.bridge.recall.assert_not_awaited()

if __name__=="__main__":
    unittest.main()
