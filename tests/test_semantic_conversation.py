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
        env={"remember_invalidated_facts":self.invalidate}
        exec(compile(ast.Module(body=[METHOD],type_ignores=[]),"<actual semantic HA path>","exec"),env)
        self.method=env["_process_semantic_memory"]
        self.agent=SimpleNamespace(_reminder_reply=Mock(side_effect=lambda u,s,c:(s,c)))
        self.input=SimpleNamespace(text="A próbamérőm most a garázsban van, javítsd ki a helyét!",
                                   conversation_id="user-id")
        self.chat=SimpleNamespace(conversation_id="chat-id")
        self.bridge=SimpleNamespace(semantic_turn=AsyncMock(),manage=AsyncMock(),recall=AsyncMock(),log=AsyncMock())

    async def test_confirmed_uses_original_text_and_no_legacy(self):
        outcome={"status":"confirmed","message":"A kért tartós emléket módosítottam.","effects":[]}
        self.bridge.semantic_turn.return_value=outcome
        result=await self.method(self.agent,self.input,self.bridge,self.chat)
        self.assertEqual(result,(outcome["message"],"chat-id"))
        self.bridge.semantic_turn.assert_awaited_once_with(self.input.text,"chat-id")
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

    def test_pilot_hook_precedes_legacy_routing(self):
        node=next(n for n in AGENT.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_turn")
        code=ast.unparse(node)
        self.assertLess(code.index("semantic_memory_routing"),code.index("reminder_operation(user_input.text)"))
        self.assertLess(code.index("semantic_memory_routing"),code.index("memory_command_kind(user_input.text)"))
        self.assertIn("and marker is None",code)

if __name__=="__main__":
    unittest.main()
