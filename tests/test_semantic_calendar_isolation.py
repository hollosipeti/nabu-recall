"""Calendar semantic capability checks using actual code and a simulated Assist API."""
import ast
import importlib.util
import unittest
from contextvars import ContextVar
from contextlib import nullcontext
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from time import monotonic

ROOT=Path(__file__).resolve().parents[1]
HA=ROOT/"custom_components/nabu_recall"
spec=importlib.util.spec_from_file_location("semantic_calendar_guard",HA/"calendar_guard.py")
guard=importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)
QUERY="nabu_recall__calendar_query"
CREATE="nabu_recall__calendar_create"
EDIT="nabu_recall__calendar_edit"


def tool(name):
    return SimpleNamespace(name=name)


def output(name,status=None,error=False,message=None,**data):
    if message is not None:
        data["error"]=message
    if status is not None:
        data["status"]=status
    return SimpleNamespace(role="tool_result",tool_name=name,
                           result=SimpleNamespace(error=error,data=data))


def extract(path,name,env,cls=None):
    nodes=ast.parse(path.read_text()).body
    if cls:
        nodes=next(n for n in nodes if isinstance(n,ast.ClassDef) and n.name==cls).body
    node=next(n for n in nodes if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name)
    node.decorator_list=[]
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),"exec"),env)
    return env[name]


class CalendarIsolationTests(unittest.IsolatedAsyncioTestCase):
    def make_chat(self,names):
        chat=SimpleNamespace(content=[object()],extra_system_prompt="old",llm_api=object())
        async def provide(*args,**kwargs):
            chat.llm_api=SimpleNamespace(tools=[tool(n) for n in names])
        chat.async_provide_llm_data=provide
        return chat

    async def test_capability_sets_and_cleanup(self):
        names=[QUERY,CREATE,EDIT,"calendar__get_events","HassTurnOn","HassStartTimer",
               "nabu_recall__proactive_task"]
        for action,expected in (("read",{QUERY}),("create",{QUERY,CREATE}),
                                ("update",{QUERY,EDIT}),("delete",{QUERY,EDIT})):
            with self.subTest(action=action):
                chat=self.make_chat(names)
                original=chat.async_provide_llm_data
                with guard.semantic_calendar_scope(chat,action):
                    await chat.async_provide_llm_data()
                    used=chat.llm_api
                    self.assertEqual({t.name for t in used.tools},expected)
                self.assertIsNone(chat.llm_api)
                self.assertIs(chat.async_provide_llm_data,original)
                self.assertEqual({t.name for t in used.tools},expected)

    async def test_missing_or_duplicate_tool_fails_closed(self):
        for names in ([QUERY],[QUERY,EDIT,EDIT]):
            chat=self.make_chat(names)
            with self.assertRaises(RuntimeError):
                with guard.semantic_calendar_scope(chat,"delete"):
                    await chat.async_provide_llm_data()
            self.assertIsNone(chat.llm_api)

    def test_write_guard_rejects_edit_action_swap_before_validation(self):
        turn=ContextVar("turn",default={"semantic_calendar_action":"update"})
        validation=Mock()
        fn=extract(HA/"calendar_mutation.py","ensure_calendar_write_allowed",
                   {"calendar_turn":turn,"validate_calendar_request":validation})
        with self.assertRaisesRegex(ValueError,"szemantikai"):
            fn("delete")
        validation.assert_not_called()
        fn("update")
        validation.assert_called_once_with("update")
        turn.get()["write_attempted"]=True
        with self.assertRaises(ValueError):
            fn("update")

    def test_read_only_backend_rejects_edit(self):
        turn=ContextVar("turn",default={"semantic_calendar_action":"read"})
        validation=Mock()
        fn=extract(HA/"calendar_mutation.py","ensure_calendar_write_allowed",
                   {"calendar_turn":turn,"validate_calendar_request":validation})
        with self.assertRaisesRegex(ValueError,"szemantikai"):
            fn("update")
        validation.assert_not_called()

    def test_results_require_current_matching_tool_status(self):
        self.assertTrue(guard.semantic_calendar_result([output(QUERY)],"read"))
        self.assertFalse(guard.semantic_calendar_result([output(QUERY,error=True)],"read"))
        self.assertFalse(guard.semantic_calendar_result([output(QUERY),output(EDIT,"deleted")],"read"))
        self.assertFalse(guard.semantic_calendar_result([output(QUERY)],"delete"))
        self.assertFalse(guard.semantic_calendar_result([output(EDIT,"updated")],"delete"))
        self.assertFalse(guard.semantic_calendar_result([output(EDIT,"deleted",error=True)],"delete"))
        self.assertFalse(guard.semantic_calendar_result([output(EDIT,"deleted"),output(EDIT,"deleted")],"delete"))
        self.assertTrue(guard.semantic_calendar_result([output(EDIT,"deleted")],"delete"))
        self.assertTrue(guard.semantic_calendar_result([output(CREATE,"service_call_succeeded")],"create"))
        self.assertTrue(guard.semantic_calendar_result([output(CREATE,"created")],"create"))
        self.assertFalse(guard.semantic_calendar_result([output(EDIT,"created")],"create"))

    def test_prewrite_error_then_verified_write_allowed(self):
        self.assertTrue(guard.semantic_calendar_result([output(EDIT,error=True),output(EDIT,"updated")],"update"))
        self.assertFalse(guard.semantic_calendar_result([output(EDIT,"updated"),output(EDIT,error=True)],"update"))


@dataclass
class Assistant:
    role: str="assistant"
    content: str="Nem ellenőrzött állítás"


class CalendarConversationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.turn=ContextVar("turn",default={"conversation_id":"session"})
        self.agent=SimpleNamespace(hass=object(),entry=SimpleNamespace(entry_id='entry'),
            _reminder_reply=Mock(side_effect=lambda u,s,c,*a:(s,c)))
        self.chat=SimpleNamespace(conversation_id="session",content=[object()],
                                  delta_listener=Mock())
        self.user=SimpleNamespace(text="Töröld a holnapi találkozót a naptárból!",
            conversation_id="session",context=object(),language="hu",device_id="device",satellite_id=None)
        self.reply=SimpleNamespace(conversation_id="session",response=SimpleNamespace(async_set_speech=Mock()))
        self.direct=AsyncMock(return_value=None)
        self.scope=Mock(return_value=nullcontext())
        self.payload=[]
        async def converse(*args,**kwargs):
            self.assertEqual(kwargs["text"],self.user.text)
            self.assertEqual(self.turn.get()["semantic_calendar_action"],self.expected_action)
            self.chat.content.extend(self.payload+[Assistant()])
            return self.reply
        self.converse=AsyncMock(side_effect=converse)
        self.fn=extract(HA/"conversation.py","_process_semantic_calendar",{
            "calendar_turn":self.turn,"direct_agenda":self.direct,
            "semantic_calendar_scope":self.scope,"suppress_nested_text":nullcontext,
            "conversation":SimpleNamespace(async_converse=self.converse),
            "semantic_calendar_result":guard.semantic_calendar_result,
            "calendar_write_error":guard.calendar_write_error,
            "extract_spoken_answer":lambda r:"A kérés teljesült.",
            "_replace_content":replace, "monotonic":monotonic,
            "session_key":lambda u,c:(c,"user","device",None)},cls="RecallAgent")
        self.expected_action="delete"

    async def test_verified_write_uses_fresh_result(self):
        self.payload=[output(EDIT,"deleted")]
        result=await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.assertIs(result,self.reply)
        self.reply.response.async_set_speech.assert_called_once_with("A kérés teljesült.")
        self.assertNotIn("semantic_calendar_action",self.turn.get())
        self.converse.assert_awaited_once()
        self.scope.assert_called_once_with(self.chat,"delete")

    async def test_unverified_write_cannot_claim_success(self):
        self.payload=[output(QUERY)]
        await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        spoken=self.reply.response.async_set_speech.call_args.args[0]
        self.assertIn("nem igazolt",spoken)
        self.assertEqual(self.chat.content[-1].content,spoken)
        self.converse.assert_awaited_once()

    async def test_series_confirmation_error_preserved(self):
        message="A teljes sorozat törléséhez megerősítés szükséges."
        self.payload=[output(EDIT,error=True,message=message)]
        await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.reply.response.async_set_speech.assert_called_once_with(message)

    async def test_only_fresh_matching_rejection_opens_confirmation(self):
        message="Biztosan töröljem a teljes Recall teszt sorozatot?"
        draft={"values":{"action":"delete","scope":"series","calendar":"calendar.test"},
               "assistant":"conversation","original":self.user.text,
               "expected":("provider","parent","etag","recall teszt"),
               "expires":monotonic()+120,"question":message}
        self.turn.get()["series_confirmation_draft"]=draft
        self.payload=[output(EDIT,error=True,message=message)]
        result=await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.assertEqual(result,(message,"session"))
        self.agent._reminder_reply.assert_called_once_with(self.user,message,"session",True)
        self.assertEqual(self.chat._nabu_calendar_confirmation["expected"],draft["expected"])
        self.assertEqual(self.chat._nabu_calendar_confirmation["key"],("session","user","device",None))
        self.assertNotIn("series_confirmation_draft",self.turn.get())

    async def test_unrelated_tool_error_does_not_open_confirmation(self):
        self.turn.get()["series_confirmation_draft"]={"question":"Ellenőrzött kérdés"}
        self.payload=[output(EDIT,error=True,message="Más hiba")]
        await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.assertFalse(hasattr(self.chat,"_nabu_calendar_confirmation"))

    async def test_direct_agenda_skips_second_ai_request(self):
        self.direct.return_value="Holnap nincs esemény."
        result=await self.fn(self.agent,self.user,"upstream",self.chat,"read")
        self.assertEqual(result,("Holnap nincs esemény.","session"))
        self.converse.assert_not_awaited()

    async def test_mismatched_session_no_upstream(self):
        self.turn.get()["conversation_id"]="other-session"
        await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.converse.assert_not_awaited()

    async def test_returned_session_mismatch_is_not_forwarded(self):
        self.reply.conversation_id="other-session"
        self.payload=[output(EDIT,"deleted")]
        result=await self.fn(self.agent,self.user,"upstream",self.chat,"delete")
        self.assertEqual(result,("A naptári művelet eredménye nem ellenőrizhető.","session"))
        self.assertNotIn("semantic_calendar_action",self.turn.get())


if __name__=="__main__":
    unittest.main()
