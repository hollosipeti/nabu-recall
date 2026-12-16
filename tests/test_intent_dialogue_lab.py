"""Offline multi-turn contract tests using the real shadow response validator."""
import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
from intent_dialogue_lab import DialogueLab, TTL, MAX_SESSIONS

KEY=("conversation-a","user-a",None,None)
OTHER=("conversation-b","user-a",None,None)
SATELLITE=("conversation-a",None,"device-a","satellite-a")
MEM=[{"id":7,"fact":"A próbamérőm a kamrában van."}]

def clarification(question="A naptáreseményt vagy az emlékeztetőt?"):
    return {"plan":{"decision":"clarify","operations":[],"question":question},"memory_changes":[]}

def proposal(text,domain="calendar",action="update"):
    return {"plan":{"decision":"plan","operations":[
        {"domain":domain,"action":action,"evidence":text,"target":None,
         "value":None,"time_expression":None,"recipient":None,"condition":None}],"question":None},
         "memory_changes":[]}

class Clock:
    def __init__(self):
        self.now=1000
    def __call__(self):
        return self.now

class DialogueTests(unittest.IsolatedAsyncioTestCase):
    def make_lab(self,*responses):
        self.clock=Clock()
        self.ai=SimpleNamespace(json_answer=AsyncMock(side_effect=list(responses)))
        return DialogueLab(self.ai,clock=self.clock)

    async def test_short_answer_has_original_context(self):
        lab=self.make_lab(clarification(),proposal("A naptáreseményt!"))
        first=await lab.turn(KEY,"Tedd át holnapra!",MEM)
        second=await lab.turn(KEY,"A naptáreseményt!",MEM)
        self.assertEqual(first["status"],"clarify")
        self.assertEqual(second["route"],"calendar")
        self.assertFalse(second["authorization"])
        payload=self.ai.json_answer.call_args.args[1]
        self.assertEqual(payload["prior_user_turns"],["Tedd át holnapra!"])
        self.assertEqual(payload["current_utterance"],"A naptáreseményt!")
        self.assertEqual(payload["pending_clarification_question"],first["message"])
        self.assertFalse(lab.pending)

    async def test_cancellation_consumes_draft_without_model_call(self):
        lab=self.make_lab(clarification())
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        self.assertEqual((await lab.turn(KEY,"Mégsem!",MEM))["status"],"cancelled")
        self.assertEqual((await lab.turn(KEY,"Igen!",MEM))["status"],"unbound_reply")
        self.ai.json_answer.assert_awaited_once()

    async def test_cross_session_no_reuse(self):
        lab=self.make_lab(clarification(),proposal("Kapcsold fel a lámpát!","ha","control"))
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        self.assertEqual((await lab.turn(OTHER,"Igen!",MEM))["status"],"unbound_reply")
        await lab.turn(OTHER,"Kapcsold fel a lámpát!",MEM)
        payload=self.ai.json_answer.call_args.args[1]
        self.assertEqual(payload["prior_user_turns"],[])
        self.assertNotIn("pending_clarification_question",payload)
        self.assertIn(KEY,lab.pending)

    async def test_cross_endpoint_no_reuse(self):
        lab=self.make_lab(clarification())
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        self.assertEqual((await lab.turn(SATELLITE,"Igen!",MEM))["status"],"unbound_reply")
        self.ai.json_answer.assert_awaited_once()

    async def test_expired_reply_not_sent(self):
        lab=self.make_lab(clarification())
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        self.clock.now+=TTL
        self.assertEqual((await lab.turn(KEY,"Igen!",MEM))["status"],"expired")
        self.ai.json_answer.assert_awaited_once()

    async def test_after_proposal_no_replay(self):
        lab=self.make_lab(proposal("Töröld a találkozót a naptárból!","calendar","delete"))
        self.assertEqual((await lab.turn(KEY,"Töröld a találkozót a naptárból!",MEM))["status"],"proposal")
        self.assertEqual((await lab.turn(KEY,"Megerősítem!",MEM))["status"],"unbound_reply")
        self.ai.json_answer.assert_awaited_once()

    async def test_indecision_preserves_original_deadline(self):
        lab=self.make_lab(clarification())
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        old=lab.pending[KEY].expires
        self.clock.now+=30
        result=await lab.turn(KEY,"Még nem döntöttem!",MEM)
        self.assertEqual(result["status"],"clarify")
        self.assertEqual(lab.pending[KEY].expires,old)
        self.ai.json_answer.assert_awaited_once()

    async def test_two_clarifications_limit(self):
        lab=self.make_lab(clarification(),clarification("Melyik eseményt?"),clarification("Mikor?"))
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        self.assertEqual((await lab.turn(KEY,"A naptáreseményt!",MEM))["status"],"clarify")
        self.assertEqual((await lab.turn(KEY,"A találkozót!",MEM))["status"],"restart")
        self.assertFalse(lab.pending)
        self.assertEqual(self.ai.json_answer.await_count,3)

    async def test_yes_no_clarification_still_no_authorization(self):
        lab=self.make_lab(clarification("A naptári találkozóra gondolsz?"),proposal("Igen!"))
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        result=await lab.turn(KEY,"Igen!",MEM)
        self.assertEqual(result["status"],"proposal")
        self.assertFalse(result["authorization"])
        self.assertFalse(lab.pending)

    async def test_invalid_provider_discards_draft(self):
        lab=self.make_lab(clarification(),{"broken":True})
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        self.assertEqual((await lab.turn(KEY,"A naptáreseményt!",MEM))["status"],"invalid")
        self.assertFalse(lab.pending)
        self.assertEqual((await lab.turn(KEY,"Igen!",MEM))["status"],"unbound_reply")
        self.assertEqual(self.ai.json_answer.await_count,2)

    async def test_invalid_identity_no_provider(self):
        lab=self.make_lab()
        for key in [None,("conversation",None,None,None),("", "user",None,None)]:
            self.assertEqual((await lab.turn(key,"Tedd át holnapra!",MEM))["status"],"invalid_session")
        self.ai.json_answer.assert_not_awaited()

    async def test_provider_finishing_after_expiry_discarded(self):
        lab=self.make_lab(clarification())
        await lab.turn(KEY,"Tedd át holnapra!",MEM)
        async def late(*args,**kwargs):
            self.clock.now+=TTL
            return proposal("A naptáreseményt!")
        self.ai.json_answer.side_effect=late
        result=await lab.turn(KEY,"A naptáreseményt!",MEM)
        self.assertEqual(result["status"],"expired")
        self.assertFalse(lab.pending)

    async def test_overlapping_same_session_rejected(self):
        entered=asyncio.Event()
        release=asyncio.Event()
        lab=self.make_lab()
        async def slow(*args,**kwargs):
            entered.set()
            await release.wait()
            return clarification()
        self.ai.json_answer.side_effect=slow
        task=asyncio.create_task(lab.turn(KEY,"Tedd át holnapra!",MEM))
        await entered.wait()
        try:
            self.assertEqual((await lab.turn(KEY,"Igen!",MEM))["status"],"busy")
        finally:
            release.set()
            await task
        self.ai.json_answer.assert_awaited_once()

    async def test_session_count_bounded(self):
        lab=self.make_lab(*[clarification() for _ in range(MAX_SESSIONS+1)])
        for i in range(MAX_SESSIONS+1):
            await lab.turn((str(i),"user",None,None),"Tedd át holnapra!",MEM)
        self.assertEqual(len(lab.pending),MAX_SESSIONS)
        self.assertNotIn(("0","user",None,None),lab.pending)

if __name__=="__main__":
    unittest.main()
