"""Native HA capability isolation with mocked Assist transport, no real devices."""
import ast
import importlib.util
import sys
import unittest
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

ROOT=Path(__file__).resolve().parents[1]
HA=ROOT/"custom_components/nabu_recall"
spec=importlib.util.spec_from_file_location("semantic_ha_guard",HA/"ha_guard.py")
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

class Tool:
    pass

@dataclass
class ToolResult:
    data: dict
    error: bool=False

def native(name):
    return SimpleNamespace(name=name,title=name,description="Native action",
        parameters=object(),annotations=object(),integration="intent",
        async_call=AsyncMock(return_value=ToolResult({"response_type":"action_done",
            "data":{"success":[{"id":"light.test","type":"entity"}],"failed":[]}})))

def output(name,data,error=False):
    return SimpleNamespace(role="tool_result",tool_name=name,result=ToolResult(data,error))

READ="homeassistant__GetLiveContext"
ON="intent__HassTurnOn"
OFF="intent__HassTurnOff"
SUCCESS={"response_type":"action_done","data":{"success":[{"id":"light.test","type":"entity"}],"failed":[]}}

class HAGuardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        module=ModuleType("homeassistant.helpers.llm")
        module.Tool=Tool
        module.ToolResult=ToolResult
        mock=patch.dict(sys.modules,{"homeassistant.helpers.llm":module})
        mock.start()
        self.addCleanup(mock.stop)

    def chat(self,tools):
        chat=SimpleNamespace(content=[object()],extra_system_prompt="original",llm_api=object())
        async def provide(*args,**kwargs):
            chat.llm_api=SimpleNamespace(tools=list(tools))
        chat.async_provide_llm_data=provide
        return chat

    async def test_read_only(self):
        chat=self.chat([native(n) for n in (READ,"HassGetState","intent__HassClimateGetTemperature",
            ON,OFF,"script__spotify_artist_playback","nabu_recall__calendar_create","intent__HassStartTimer","web_search")])
        original=chat.async_provide_llm_data
        with guard.semantic_ha_scope(chat,"read"):
            await chat.async_provide_llm_data()
            used=chat.llm_api
            self.assertEqual({t.name for t in used.tools},{READ,"HassGetState","intent__HassClimateGetTemperature"})
        self.assertIsNone(chat.llm_api)
        self.assertIs(chat.async_provide_llm_data,original)
        self.assertEqual(len(used.tools),3)

    async def test_only_selected_control_and_single_attempt(self):
        on=native(ON)
        chat=self.chat([on,native(OFF),native(READ),native("intent__HassLightSet")])
        context=object()
        hass=object()
        args=SimpleNamespace(tool_args={"domain":["light"],"name":"Main Light","area":"Workroom"})
        with guard.semantic_ha_scope(chat,"control","HassTurnOn"):
            await chat.async_provide_llm_data()
            self.assertEqual({t.name for t in chat.llm_api.tools},{READ,ON})
            selected=next(t for t in chat.llm_api.tools if t.name==ON)
            self.assertIs(selected.parameters,on.parameters)
            self.assertFalse((await selected.async_call(hass,args,context)).error)
            # Even if the upstream asks HA to rebuild the tool list, the
            # attempt counter belongs to the enclosing turn.
            await chat.async_provide_llm_data()
            selected=next(t for t in chat.llm_api.tools if t.name==ON)
            self.assertTrue((await selected.async_call(hass,args,context)).error)
            on.async_call.assert_awaited_once_with(hass,args,context)
        self.assertIsNone(chat.llm_api)

    async def test_power_guard_rejects_unspecified_and_unsupported_domains(self):
        on=native(ON)
        chat=self.chat([on])
        with guard.semantic_ha_scope(chat,"control","HassTurnOn"):
            await chat.async_provide_llm_data()
            selected=chat.llm_api.tools[0]
            for domain in (None,[],["script"],["light","scene"],["lock"],"media_player"):
                args=SimpleNamespace(tool_args={"domain":domain,"name":"Test"})
                self.assertTrue((await selected.async_call(None,args,None)).error)
            on.async_call.assert_not_awaited()
            args=SimpleNamespace(tool_args={"domain":"light","name":"Main Light"})
            self.assertFalse((await selected.async_call(None,args,None)).error)
            on.async_call.assert_awaited_once()

    async def test_timeout_consumes_attempt(self):
        on=native(ON)
        on.async_call.side_effect=TimeoutError()
        chat=self.chat([on])
        with guard.semantic_ha_scope(chat,"control","HassTurnOn"):
            await chat.async_provide_llm_data()
            selected=chat.llm_api.tools[0]
            args=SimpleNamespace(tool_args={"domain":"light","name":"Main Light"})
            with self.assertRaises(TimeoutError):
                await selected.async_call(None,args,None)
            self.assertTrue((await selected.async_call(None,args,None)).error)
        on.async_call.assert_awaited_once()

    async def test_missing_selected_action_fails_closed(self):
        chat=self.chat([native(OFF),native(READ)])
        with self.assertRaises(RuntimeError):
            with guard.semantic_ha_scope(chat,"control","HassTurnOn"):
                await chat.async_provide_llm_data()
        self.assertIsNone(chat.llm_api)

    def test_control_requires_fresh_success_and_no_partial_failure(self):
        self.assertTrue(guard.semantic_ha_result([output(ON,SUCCESS)],"control","HassTurnOn"))
        self.assertFalse(guard.semantic_ha_result([output(OFF,SUCCESS)],"control","HassTurnOn"))
        self.assertFalse(guard.semantic_ha_result([output(ON,SUCCESS,True)],"control","HassTurnOn"))
        self.assertFalse(guard.semantic_ha_result([output(ON,{"response_type":"action_done","data":{"success":[]}})],"control","HassTurnOn"))
        self.assertFalse(guard.semantic_ha_result([output(ON,{"response_type":"action_done","data":{"success":[1],"failed":[2]}})],"control","HassTurnOn"))
        self.assertFalse(guard.semantic_ha_result([output(ON,SUCCESS),output(ON,SUCCESS)],"control","HassTurnOn"))
        self.assertFalse(guard.semantic_ha_result([output(READ,{"result":"State"})],"control","HassTurnOn"))

    def test_read_requires_native_evidence(self):
        self.assertTrue(guard.semantic_ha_result([output(READ,{"result":"Temperature: 20"})],"read"))
        self.assertTrue(guard.semantic_ha_result([output("HassGetState",{"response_type":"query_answer","data":{"success":[1],"failed":[]}})],"read"))
        self.assertFalse(guard.semantic_ha_result([output(READ,{"result":""})],"read"))
        self.assertFalse(guard.semantic_ha_result([output(READ,{"result":"On"}),output(ON,SUCCESS)],"read"))

    def test_app_and_ha_native_control_allowlists_agree(self):
        tree=ast.parse((ROOT/"nabu_recall/intent_plan.py").read_text())
        node=next(n for n in tree.body if isinstance(n,ast.Assign) and
            any(isinstance(t,ast.Name) and t.id=="HA_CONTROL_INTENTS" for t in n.targets))
        self.assertEqual(guard.HA_CONTROL_INTENTS,frozenset(ast.literal_eval(node.value.args[0])))

@dataclass
class Assistant:
    role: str="assistant"
    content: str="Felkapcsoltam."

class HAConversationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tree=ast.parse((HA/"conversation.py").read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="RecallAgent")
        node=next(n for n in cls.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_semantic_ha")
        self.chat=SimpleNamespace(conversation_id="session",content=[object()],delta_listener=Mock())
        self.user=SimpleNamespace(text="Kapcsold fel a dolgozó lámpáját!",conversation_id="session",
            context=object(),language="hu",device_id="device",satellite_id=None,extra_system_prompt=None)
        self.reply=SimpleNamespace(conversation_id="session",response=SimpleNamespace(async_set_speech=Mock()))
        self.agent=SimpleNamespace(hass=object(),_reminder_reply=Mock(side_effect=lambda u,s,c:(s,c)))
        self.outputs=[]
        self.scope=Mock(return_value=nullcontext())
        async def converse(*args,**kwargs):
            self.assertEqual(kwargs["text"],self.user.text)
            self.assertIs(kwargs["context"],self.user.context)
            self.assertEqual(kwargs["device_id"],self.user.device_id)
            self.chat.content.extend(self.outputs+[Assistant()])
            return self.reply
        self.converse=AsyncMock(side_effect=converse)
        env={"conversation":SimpleNamespace(async_converse=self.converse),
             "semantic_ha_scope":self.scope,"semantic_ha_result":guard.semantic_ha_result,
             "suppress_nested_text":nullcontext,"extract_spoken_answer":lambda r:"Felkapcsoltam.",
             "_replace_content":replace}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual semantic HA control>","exec"),env)
        self.fn=env[node.name]

    async def test_success_confirmed_only_from_fresh_result(self):
        self.outputs=[output(ON,SUCCESS)]
        result=await self.fn(self.agent,self.user,"upstream",self.chat,"control","HassTurnOn")
        self.assertIs(result,self.reply)
        self.reply.response.async_set_speech.assert_called_once_with("Felkapcsoltam.")
        self.scope.assert_called_once_with(self.chat,"control","HassTurnOn")
        self.converse.assert_awaited_once()

    async def test_no_fresh_write_replaces_success_claim(self):
        self.chat.content.append(output(ON,SUCCESS))
        self.outputs=[output(READ,{"result":"On"})]
        await self.fn(self.agent,self.user,"upstream",self.chat,"control","HassTurnOn")
        spoken=self.reply.response.async_set_speech.call_args.args[0]
        self.assertIn("nem igazolt",spoken)
        self.assertEqual(self.chat.content[-1].content,spoken)
        self.converse.assert_awaited_once()

    async def test_read_rejects_unexpected_write(self):
        self.outputs=[output(ON,SUCCESS)]
        await self.fn(self.agent,self.user,"upstream",self.chat,"read",None)
        self.assertIn("nem kaptam ellenőrzött",self.reply.response.async_set_speech.call_args.args[0])

    async def test_no_session_no_upstream(self):
        await self.fn(self.agent,self.user,"upstream",None,"control","HassTurnOn")
        self.converse.assert_not_awaited()

    async def test_timeout_never_retries(self):
        self.converse.side_effect=TimeoutError()
        spoken,_=await self.fn(self.agent,self.user,"upstream",self.chat,"control","HassTurnOn")
        self.assertIn("nem ellenőrizhető",spoken)
        self.converse.assert_awaited_once()

if __name__=="__main__":
    unittest.main()
