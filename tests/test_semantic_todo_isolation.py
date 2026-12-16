"""Native list capability isolation, with actual guard and mocked Assist."""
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
spec=importlib.util.spec_from_file_location("semantic_todo_guard",HA/"todo_guard.py")
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

class Tool:
    pass

@dataclass
class ToolInput:
    tool_name: str
    tool_args: dict
    id: str="test-call"
    external: bool=False

@dataclass
class ToolResult:
    data: dict
    error: bool=False

READ=guard.READ
ADD="todo__HassListAddItem"
COMPLETE="todo__HassListCompleteItem"
DELETE="todo__HassListRemoveItem"
ITEMS={"items":[{"uid":"milk-id","summary":"Két liter tej","status":"needs_action"},
                {"uid":"bread-id","summary":"Kenyér","status":"completed"}]}
SUCCESS={"response_type":"action_done","data":{"success":[{"id":"todo.test"}],"failed":[]}}
LIST="Test shopping list"

def tool(name,data):
    return SimpleNamespace(name=name,title=name,description=name,parameters=object(),
        annotations=object(),integration="todo",async_call=AsyncMock(return_value=ToolResult(data)))

def output(name,data,error=False):
    return SimpleNamespace(role="tool_result",tool_name=name,result=ToolResult(data,error))

async def call(tool,args,context=None):
    return await tool.async_call(None,ToolInput(tool.name,args),context)

class TodoGuardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        module=ModuleType("homeassistant.helpers.llm")
        module.Tool=Tool
        module.ToolInput=ToolInput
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

    def tools(self):
        return [tool(READ,ITEMS),tool(ADD,SUCCESS),tool(COMPLETE,SUCCESS),tool(DELETE,SUCCESS),
                tool("todo__remove_completed_items",{}),tool("HassTurnOn",SUCCESS),
                tool("nabu_recall__calendar_create",{}),tool("script__spotify_library",{})]

    def byname(self,tools):
        return {t.name:t for t in tools}

    async def test_capability_sets_and_cleanup(self):
        for action,expected in (("read",{READ}),("create",{READ,ADD}),
                                ("update",{READ,COMPLETE}),("delete",{READ,DELETE})):
            chat=self.chat(self.tools())
            original=chat.async_provide_llm_data
            with guard.semantic_todo_scope(chat,action):
                await chat.async_provide_llm_data()
                used=chat.llm_api
                self.assertEqual({t.name for t in used.tools},expected)
            self.assertIsNone(chat.llm_api)
            self.assertIs(chat.async_provide_llm_data,original)
            self.assertEqual({t.name for t in used.tools},expected)

    async def test_add_preserves_quantity_and_only_one_attempt(self):
        tools=self.tools()
        chat=self.chat(tools)
        args={"name":LIST,"item":"Két liter tej"}
        ctx=object()
        with guard.semantic_todo_scope(chat,"create"):
            await chat.async_provide_llm_data()
            add=self.byname(chat.llm_api.tools)[ADD]
            self.assertTrue((await call(add,{"item":"Tej"})).error)
            self.assertFalse((await call(add,args,ctx)).error)
            await chat.async_provide_llm_data()
            self.assertTrue((await call(self.byname(chat.llm_api.tools)[ADD],args)).error)
        tools[1].async_call.assert_awaited_once_with(None,ToolInput(ADD,args),ctx)

    async def test_complete_requires_fresh_full_list_and_resolves_uid(self):
        tools=self.tools()
        chat=self.chat(tools)
        args={"name":LIST,"item":"két liter tej"}
        ctx=object()
        with guard.semantic_todo_scope(chat,"update"):
            await chat.async_provide_llm_data()
            scoped=self.byname(chat.llm_api.tools)
            self.assertTrue((await call(scoped[COMPLETE],args)).error)
            await call(scoped[READ],{"todo_list":LIST})
            self.assertTrue((await call(scoped[COMPLETE],args)).error)
            await call(scoped[READ],{"todo_list":LIST,"status":"all"})
            self.assertTrue((await call(scoped[COMPLETE],dict(args,name="Other list"))).error)
            self.assertTrue((await call(scoped[COMPLETE],dict(args,item="Kenyér"))).error)
            self.assertFalse((await call(scoped[COMPLETE],args,ctx)).error)
        tools[2].async_call.assert_awaited_once_with(None,ToolInput(COMPLETE,dict(args,item="milk-id")),ctx)
        tools[3].async_call.assert_not_awaited()

    async def test_duplicate_label_denied_before_delete(self):
        tools=self.tools()
        tools[0].async_call.return_value=ToolResult({"items":[
            {"uid":"a","summary":"Tej","status":"needs_action"},
            {"uid":"b","summary":"TEJ","status":"completed"}]})
        chat=self.chat(tools)
        with guard.semantic_todo_scope(chat,"delete"):
            await chat.async_provide_llm_data()
            scoped=self.byname(chat.llm_api.tools)
            await call(scoped[READ],{"todo_list":LIST,"status":"all"})
            self.assertTrue((await call(scoped[DELETE],{"name":LIST,"item":"Tej"})).error)
            tools[3].async_call.assert_not_awaited()
            self.assertFalse((await call(scoped[DELETE],{"name":LIST,"item":"b"})).error)
        tools[3].async_call.assert_awaited_once()

    async def test_failed_refresh_invalidates_prior_evidence(self):
        tools=self.tools()
        tools[0].async_call.side_effect=[ToolResult(ITEMS),ToolResult({"error":"Unavailable"},True)]
        chat=self.chat(tools)
        with guard.semantic_todo_scope(chat,"delete"):
            await chat.async_provide_llm_data()
            scoped=self.byname(chat.llm_api.tools)
            args={"todo_list":LIST,"status":"all"}
            await call(scoped[READ],args)
            self.assertTrue((await call(scoped[READ],args)).error)
            self.assertTrue((await call(scoped[DELETE],{"name":LIST,"item":"milk-id"})).error)
        tools[3].async_call.assert_not_awaited()

    async def test_timeout_consumes_write_attempt(self):
        tools=self.tools()
        tools[1].async_call.side_effect=TimeoutError()
        chat=self.chat(tools)
        with guard.semantic_todo_scope(chat,"create"):
            await chat.async_provide_llm_data()
            add=self.byname(chat.llm_api.tools)[ADD]
            args={"name":LIST,"item":"Tej"}
            with self.assertRaises(TimeoutError):
                await call(add,args)
            self.assertTrue((await call(add,args)).error)
        tools[1].async_call.assert_awaited_once()

    async def test_missing_tool_does_not_fallback(self):
        chat=self.chat([tool(READ,ITEMS),tool(ADD,SUCCESS)])
        with self.assertRaises(RuntimeError):
            with guard.semantic_todo_scope(chat,"delete"):
                await chat.async_provide_llm_data()
        self.assertIsNone(chat.llm_api)

    def test_result_contracts(self):
        read=output(READ,ITEMS)
        remove=output(DELETE,SUCCESS)
        self.assertTrue(guard.semantic_todo_result([output(READ,{"items":[]})],"read"))
        self.assertFalse(guard.semantic_todo_result([output(READ,{"items":[{}]})],"read"))
        self.assertFalse(guard.semantic_todo_result([read,remove],"read"))
        self.assertTrue(guard.semantic_todo_result([output(ADD,SUCCESS)],"create"))
        self.assertFalse(guard.semantic_todo_result([output(ADD,SUCCESS),output(ADD,SUCCESS)],"create"))
        self.assertTrue(guard.semantic_todo_result([read,remove],"delete"))
        self.assertFalse(guard.semantic_todo_result([remove],"delete"))
        self.assertFalse(guard.semantic_todo_result([remove,read],"delete"))
        self.assertFalse(guard.semantic_todo_result([read,output(COMPLETE,SUCCESS)],"delete"))
        self.assertFalse(guard.semantic_todo_result([read,output(DELETE,SUCCESS,True)],"delete"))

@dataclass
class Assistant:
    role: str="assistant"
    content: str="Töröltem."

class TodoConversationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tree=ast.parse((HA/"conversation.py").read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="RecallAgent")
        node=next(n for n in cls.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_semantic_todo")
        self.chat=SimpleNamespace(conversation_id="session",content=[object()],delta_listener=Mock())
        self.user=SimpleNamespace(text="Vedd le a tejet a bevásárlólistáról!",conversation_id="session",
            context=object(),language="hu",device_id="device",satellite_id=None,extra_system_prompt=None)
        self.reply=SimpleNamespace(conversation_id="session",response=SimpleNamespace(async_set_speech=Mock()))
        self.agent=SimpleNamespace(hass=object(),_reminder_reply=Mock(side_effect=lambda u,s,c:(s,c)))
        self.outputs=[]
        self.scope=Mock(return_value=nullcontext())
        async def converse(*args,**kwargs):
            self.assertEqual(kwargs["text"],self.user.text)
            self.assertIs(kwargs["context"],self.user.context)
            self.chat.content.extend(self.outputs+[Assistant()])
            return self.reply
        self.converse=AsyncMock(side_effect=converse)
        env={"conversation":SimpleNamespace(async_converse=self.converse),
             "semantic_todo_scope":self.scope,"semantic_todo_result":guard.semantic_todo_result,
             "suppress_nested_text":nullcontext,"extract_spoken_answer":lambda r:"Töröltem.",
             "_replace_content":replace}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual semantic todo>","exec"),env)
        self.fn=env[node.name]

    async def test_fresh_result_confirmed(self):
        self.outputs=[output(READ,ITEMS),output(DELETE,SUCCESS)]
        result=await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.assertIs(result,self.reply)
        self.reply.response.async_set_speech.assert_called_once_with("Töröltem.")
        self.scope.assert_called_once_with(self.chat,"delete")

    async def test_old_or_missing_write_does_not_claim_success(self):
        self.chat.content.extend([output(READ,ITEMS),output(DELETE,SUCCESS)])
        self.outputs=[output(READ,ITEMS)]
        await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        spoken=self.reply.response.async_set_speech.call_args.args[0]
        self.assertIn("nem igazolt",spoken)
        self.assertEqual(self.chat.content[-1].content,spoken)

    async def test_timeout_no_automatic_retry(self):
        self.converse.side_effect=TimeoutError()
        spoken,_=await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.assertIn("nem ellenőrizhető",spoken)
        self.converse.assert_awaited_once()

if __name__=="__main__":
    unittest.main()
