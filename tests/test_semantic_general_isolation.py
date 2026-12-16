"""General information is conversational, not a live-device or memory operation."""
import ast
import importlib.util
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

ROOT=Path(__file__).resolve().parents[1]
HA=ROOT/"custom_components/nabu_recall"
spec=importlib.util.spec_from_file_location("general_guard",HA/"calendar_guard.py")
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
tree=ast.parse((HA/"conversation.py").read_text())
cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="RecallAgent")
methods=[n for n in cls.body if isinstance(n,ast.AsyncFunctionDef)
         and n.name in ("_process_semantic_general","_log_general")]

class GeneralAnswerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.chat=SimpleNamespace(conversation_id="session",content=[object()],
                                  llm_api=object(),delta_listener=Mock())
        async def provide(*args,**kwargs):
            self.chat.llm_api=SimpleNamespace(tools=[
                SimpleNamespace(name="HassTurnOn"),SimpleNamespace(name="web_search"),
                SimpleNamespace(name="nabu_recall__calendar_create"),
                SimpleNamespace(name="script__spotify_artist_playback")])
        self.chat.async_provide_llm_data=provide
        self.user=SimpleNamespace(text="Miért melegszik egy ellenállás?",
            conversation_id="session",context=object(),language="hu",device_id="device",
            satellite_id=None,extra_system_prompt="Existing caller context")
        self.reply=SimpleNamespace(conversation_id="session")
        self.spoken="Az ellenálláson disszipált villamos teljesítmény hővé alakul."
        self.outputs=[]
        self.used_api=None
        async def converse(*args,**kwargs):
            self.assertEqual(kwargs["text"],self.user.text)
            self.assertIs(kwargs["context"],self.user.context)
            self.assertIn("Existing caller context",kwargs["extra_system_prompt"])
            self.assertIn("If current verified information is necessary",kwargs["extra_system_prompt"])
            await self.chat.async_provide_llm_data()
            self.used_api=self.chat.llm_api
            self.assertEqual(self.used_api.tools,[])
            self.chat.content.extend(self.outputs)
            return self.reply
        self.converse=AsyncMock(side_effect=converse)
        self.bridge=SimpleNamespace(log=AsyncMock(),recall=AsyncMock(),manage=AsyncMock())
        self.agent=SimpleNamespace(hass=SimpleNamespace(async_create_background_task=Mock()),
            _reminder_reply=Mock(side_effect=lambda u,s,c:(s,c)),
            _log_general=Mock(return_value=None))
        self.logger=Mock()
        env={"conversation":SimpleNamespace(async_converse=self.converse),
             "semantic_memory_read_scope":guard.semantic_memory_read_scope,
             "suppress_nested_text":nullcontext,"extract_spoken_answer":lambda r:self.spoken,
             "_LOGGER":self.logger}
        exec(compile(ast.Module(body=methods,type_ignores=[]),"<actual general route>","exec"),env)
        self.fn=env["_process_semantic_general"]
        self.log_fn=env["_log_general"]

    async def run_turn(self):
        return await self.fn(self.agent,self.user,self.bridge,"upstream",self.chat)

    async def test_general_answer_without_tools_or_memory_lookup(self):
        original=self.chat.async_provide_llm_data
        result=await self.run_turn()
        self.assertIs(result,self.reply)
        self.converse.assert_awaited_once()
        self.assertEqual(self.used_api.tools,[])
        self.assertIsNone(self.chat.llm_api)
        self.assertIs(self.chat.async_provide_llm_data,original)
        self.chat.delta_listener.assert_called_once_with(self.chat,{"role":"assistant","content":self.spoken})
        self.agent._log_general.assert_called_once_with(self.bridge,self.user.text,self.spoken,"session")
        self.bridge.manage.assert_not_awaited()
        self.bridge.recall.assert_not_awaited()

    async def test_rejects_unexpected_tool_results_and_tool_calls(self):
        for item in (SimpleNamespace(role="tool_result"),SimpleNamespace(role="assistant",tool_calls=[object()])):
            self.outputs=[item]
            spoken,_=await self.run_turn()
            self.assertIn("nem ellenőrizhető",spoken)
        self.agent._log_general.assert_not_called()
        self.chat.delta_listener.assert_not_called()

    async def test_does_not_confuse_old_tool_result_with_fresh_call(self):
        self.chat.content.append(SimpleNamespace(role="tool_result"))
        self.assertIs(await self.run_turn(),self.reply)

    async def test_session_mismatch_is_not_forwarded(self):
        self.reply.conversation_id="other"
        spoken,_=await self.run_turn()
        self.assertIn("nem ellenőrizhető",spoken)
        self.agent._log_general.assert_not_called()

    async def test_empty_speech_is_not_logged(self):
        self.spoken=" "
        spoken,_=await self.run_turn()
        self.assertIn("nem tudtam",spoken)
        self.agent._log_general.assert_not_called()

    async def test_timeout_no_unsafe_fallback(self):
        self.converse.side_effect=TimeoutError()
        spoken,_=await self.run_turn()
        self.assertIn("nem tudtam",spoken)
        self.converse.assert_awaited_once()
        self.agent._log_general.assert_not_called()

    async def test_missing_chat_does_not_call_upstream(self):
        spoken,_=await self.fn(self.agent,self.user,self.bridge,"upstream",None)
        self.assertIn("Assist munkamenet",spoken)
        self.converse.assert_not_awaited()

    async def test_log_only_uses_processed_journal_endpoint(self):
        await self.log_fn(self.agent,self.bridge,self.user.text,self.spoken,"session")
        self.bridge.log.assert_awaited_once_with(self.user.text,self.spoken,"session",journal_only=True)

    async def test_log_failure_is_nonfatal(self):
        self.bridge.log.side_effect=TimeoutError()
        await self.log_fn(self.agent,self.bridge,self.user.text,self.spoken,"session")
        self.logger.warning.assert_called_once()

if __name__=="__main__":
    unittest.main()
