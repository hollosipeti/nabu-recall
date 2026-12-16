"""Test the actual HA conversation entry-point pilot without installing HA."""
import ast
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

ROOT=Path(__file__).resolve().parents[1]
TREE=ast.parse((ROOT/"custom_components/nabu_recall/conversation.py").read_text())
AGENT=next(n for n in TREE.body if isinstance(n,ast.ClassDef) and n.name=="RecallAgent")
METHOD=next(n for n in AGENT.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_semantic_memory")

class SemanticConversationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.invalidate=Mock()
        env={"TODO_ACTIONS":{"read","create","update","delete"}, "MUSIC_MODES":{"read":{"library","state"},"play":{"artist","track","album","playlist"},"control":{"pause","resume","volume"}}, "HA_CONTROL_INTENTS":{"HassTurnOn","HassTurnOff"}, "remember_invalidated_facts":self.invalidate,"session_key":lambda u,c:(c,"user",None,None)}
        exec(compile(ast.Module(body=[METHOD],type_ignores=[]),"<actual semantic HA path>","exec"),env)
        self.method=env["_process_semantic_memory"]
        self.agent=SimpleNamespace(_reminder_reply=Mock(side_effect=lambda u,s,c,*a:(s,c)),
            _process_semantic_timer=AsyncMock(return_value="timer-result"),
            _process_semantic_ha=AsyncMock(return_value="ha-result"),
            _process_semantic_music=AsyncMock(return_value="music-result"),
            _process_semantic_todo=AsyncMock(return_value="todo-result"),
            _process_semantic_general=AsyncMock(return_value="general-result"),
            _process_semantic_recall=AsyncMock(return_value="memory-result"),
            _process_semantic_calendar=AsyncMock(return_value="calendar-result"),
            _process_reminder=AsyncMock(return_value="reminder-result"))
        self.input=SimpleNamespace(text="A próbamérőm most a garázsban van, javítsd ki a helyét!",
                                   conversation_id="user-id")
        self.chat=SimpleNamespace(conversation_id="chat-id")
        self.bridge=SimpleNamespace(semantic_turn=AsyncMock(),manage=AsyncMock(),recall=AsyncMock(),log=AsyncMock())

    async def test_confirmed_uses_original_text_and_no_legacy(self):
        outcome={"status":"confirmed","message":"A kért tartós emléket módosítottam.","effects":[]}
        self.bridge.semantic_turn.return_value=outcome
        result=await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertEqual(result,(outcome["message"],"chat-id"))
        self.bridge.semantic_turn.assert_awaited_once_with(self.input.text,"chat-id",session_scope=("user",None,None),continuation=False)
        self.invalidate.assert_called_once_with(self.chat,outcome)
        for legacy in (self.bridge.manage,self.bridge.recall,self.bridge.log):
            legacy.assert_not_awaited()

    async def test_nonmemory_is_not_forwarded(self):
        self.bridge.semantic_turn.return_value={"status":"advisory","route":"calendar","authorization":False}
        spoken,_=await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertIn("nem hajtottam végre",spoken)
        self.invalidate.assert_not_called()
        self.bridge.manage.assert_not_awaited()
        self.bridge.recall.assert_not_awaited()

    async def test_uncertain_timeout_no_retry(self):
        self.bridge.semantic_turn.side_effect=TimeoutError()
        spoken,_=await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertIn("nem ellenőrizhető",spoken)
        self.bridge.semantic_turn.assert_awaited_once()
        self.bridge.manage.assert_not_awaited()
        self.bridge.log.assert_not_awaited()

    async def test_clarification_does_not_claim_success(self):
        self.bridge.semantic_turn.return_value={"status":"not_found","message":"Hová került a próbamérő?"}
        spoken,_=await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertEqual(spoken,"Hová került a próbamérő?")
        self.invalidate.assert_not_called()

    async def test_native_timer_dispatch(self):
        self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"timer","action":"start","authorization":False}
        result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.assertEqual(result,"timer-result")
        self.agent._process_semantic_timer.assert_awaited_once_with(self.input,"conversation.test",self.chat,"start")
        self.agent._process_reminder.assert_not_awaited()

    async def test_travel_dispatch_preserves_original_request(self):
        self.input.text="Holnap délelőtt 10 órára a Nyugati pályaudvarra kell érnem, szólj, mikor induljak el!"
        self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"travel","action":"create","authorization":False}
        result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.assertEqual(result,"reminder-result")
        self.agent._process_reminder.assert_awaited_once_with(self.input,"conversation.test","create",key=("chat-id","user",None,None),semantic_travel=True)
        self.agent._process_semantic_timer.assert_not_awaited()

    async def test_ordinary_reminder_dispatch_is_not_travel(self):
        self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"reminder","action":"create","authorization":False}
        await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.agent._process_reminder.assert_awaited_once_with(self.input,"conversation.test","create",key=("chat-id","user",None,None),semantic_travel=False)

    async def test_invalid_dispatch_never_falls_through(self):
        for descriptor in (
            {"status":"dispatch","domain":"calendar","action":"unexpected","authorization":False},
            {"status":"dispatch","domain":"timer","action":"start","authorization":True},
            {"status":"dispatch","domain":"travel","action":"delete","authorization":False},
        ):
            self.bridge.semantic_turn.return_value=descriptor
            await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.agent._process_reminder.assert_not_awaited()
        self.agent._process_semantic_timer.assert_not_awaited()

    async def test_calendar_dispatch_preserves_original_request(self):
        self.input.text="Január 6-tól tedd át a Recall teszt alkalmait 14 órára!"
        for action in ("read","create","update","delete"):
            self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"calendar","action":action,"authorization":False}
            result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
            self.assertEqual(result,"calendar-result")
            self.agent._process_semantic_calendar.assert_awaited_with(self.input,"conversation.test",self.chat,action)
        self.agent._process_reminder.assert_not_awaited()
        self.agent._process_semantic_timer.assert_not_awaited()

    async def test_memory_read_dispatch_reuses_hints(self):
        self.input.text="Hol van a próbamérőm?"
        hints=["próbamérő","műszer"]
        self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"memory","action":"read",
                                               "authorization":False,"search_terms":hints}
        result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.assertEqual(result,"memory-result")
        self.agent._process_semantic_recall.assert_awaited_once_with(self.input,self.bridge,"conversation.test",self.chat,hints)
        self.agent._process_semantic_timer.assert_not_awaited()
        self.agent._process_reminder.assert_not_awaited()
        self.agent._process_semantic_calendar.assert_not_awaited()

    async def test_native_ha_dispatch(self):
        for action,native,text in (
            ("read",None,"Hány fok van a garázsban?"),
            ("control","HassTurnOn","Kapcsold fel a dolgozó lámpáját!"),
        ):
            self.input.text=text
            self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"ha","action":action,
                                                   "native_intent":native,"authorization":False}
            result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
            self.assertEqual(result,"ha-result")
            self.agent._process_semantic_ha.assert_awaited_with(self.input,"conversation.test",self.chat,action,native)
        self.agent._process_semantic_calendar.assert_not_awaited()
        self.agent._process_reminder.assert_not_awaited()
        self.bridge.recall.assert_not_awaited()

    async def test_invalid_native_intents_do_not_dispatch(self):
        for action,native in (("read","HassTurnOn"),("control",None),("control","script__arbitrary"),("control",[])):
            self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"ha","action":action,
                                                   "native_intent":native,"authorization":False}
            await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.agent._process_semantic_ha.assert_not_awaited()

    async def test_music_dispatch_preserves_utterance(self):
        for text,action,mode in (
            ("Játssz le egy kis Pink Floydot!","play","artist"),
            ("Milyen Spotify lejátszási listáim vannak?","read","library"),
            ("Indítsd el a kedvenc listámat!","play","playlist"),
            ("Állítsd le a zenét!","control","pause"),
        ):
            self.input.text=text
            self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"music","action":action,
                                                   "music_mode":mode,"authorization":False}
            result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
            self.assertEqual(result,"music-result")
            self.agent._process_semantic_music.assert_awaited_with(self.input,"conversation.test",self.chat,action,mode)
        self.agent._process_semantic_ha.assert_not_awaited()
        self.bridge.recall.assert_not_awaited()

    async def test_invalid_music_mode_cannot_dispatch(self):
        for action,mode in (("read","artist"),("play",None),("control","switch_input"),("play",[])):
            self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"music","action":action,
                                                   "music_mode":mode,"authorization":False}
            await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.agent._process_semantic_music.assert_not_awaited()

    async def test_todo_dispatch_preserves_original_request(self):
        for text,action in (
            ("Mi van a bevásárlólistán?","read"),
            ("Írj fel két liter tejet a bevásárlólistára!","create"),
            ("Jelöld késznek a tej beszerzését!","update"),
            ("Vedd le a tejet a bevásárlólistáról!","delete"),
        ):
            self.input.text=text
            self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"todo","action":action,"authorization":False}
            result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
            self.assertEqual(result,"todo-result")
            self.agent._process_semantic_todo.assert_awaited_with(self.input,"conversation.test",self.chat,action)
        self.agent._process_semantic_calendar.assert_not_awaited()
        self.agent._process_semantic_music.assert_not_awaited()
        self.bridge.manage.assert_not_awaited()

    async def test_unsupported_todo_action_never_dispatches(self):
        self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"todo","action":"clear","authorization":False}
        await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.agent._process_semantic_todo.assert_not_awaited()

    async def test_general_question_uses_only_general_handler(self):
        self.input.text="Miért melegszik egy ellenállás?"
        self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"other","action":"answer","authorization":False}
        result=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.assertEqual(result,"general-result")
        self.agent._process_semantic_general.assert_awaited_once_with(self.input,self.bridge,"conversation.test",self.chat)
        self.agent._process_semantic_ha.assert_not_awaited()
        self.agent._process_semantic_recall.assert_not_awaited()
        self.bridge.manage.assert_not_awaited()

    async def test_general_rejects_invalid_descriptor(self):
        for action,auth in (("answer",True),("control",False)):
            self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"other","action":action,"authorization":auth}
            await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.agent._process_semantic_general.assert_not_awaited()

    async def test_clarification_sets_marker_and_continues_same_scope(self):
        self.input.text="Javítsd ki a próbamérőm helyét!"
        self.bridge.semantic_turn.return_value={"status":"clarify","message":"Hová került?"}
        result=await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertEqual(result,("Hová került?","chat-id"))
        self.agent._reminder_reply.assert_called_with(self.input,"Hová került?","chat-id",True)
        self.assertEqual(self.chat._nabu_semantic_pending,("chat-id","user",None,None))
        self.input.text="A padlásra."
        self.bridge.semantic_turn.return_value={"status":"confirmed","message":"Módosítottam.","effects":[]}
        await self.method(self.agent,self.input,self.bridge,self.chat)
        self.bridge.semantic_turn.assert_awaited_with("A padlásra.","chat-id",session_scope=("user",None,None),continuation=True)
        self.assertIsNone(self.chat._nabu_semantic_pending)

    async def test_mismatched_clarification_scope_never_calls_bridge(self):
        self.chat._nabu_semantic_pending=("chat-id","different-user",None,None)
        self.input.text="A padlásra."
        spoken,_=await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertIn("másik munkamenethez",spoken)
        self.bridge.semantic_turn.assert_not_awaited()

    async def test_pending_fragment_cannot_dispatch_other_domain(self):
        self.chat._nabu_semantic_pending=("chat-id","user",None,None)
        self.bridge.semantic_turn.return_value={"status":"dispatch","domain":"ha","action":"control",
                                               "native_intent":"HassTurnOn","authorization":False}
        spoken,_=await self.method(self.agent,self.input,self.bridge,self.chat,upstream="conversation.test")
        self.assertIn("Mondd el újra",spoken)
        self.agent._process_semantic_ha.assert_not_awaited()
        self.assertIsNone(self.chat._nabu_semantic_pending)

    async def test_expired_reply_clears_marker(self):
        self.chat._nabu_semantic_pending=("chat-id","user",None,None)
        self.bridge.semantic_turn.return_value={"status":"expired","message":"Lejárt."}
        await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertIsNone(self.chat._nabu_semantic_pending)

    def test_pilot_hook_precedes_legacy_routing(self):
        node=next(n for n in AGENT.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_turn")
        code=ast.unparse(node)
        self.assertLess(code.index("semantic_memory_routing"),code.index("reminder_operation(user_input.text)"))
        self.assertLess(code.index("semantic_memory_routing"),code.index("memory_command_kind(user_input.text)"))
        self.assertIn("and marker is None",code)

if __name__=="__main__":
    unittest.main()
