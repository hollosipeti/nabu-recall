"""Regression tests for the unified pilot response contract.

These are synthetic provider replies, not captured rejected model output.
"""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"nabu_recall"))
from intent_plan import plan_request, PILOT_SCHEMA


def reply(text, domain=None, action=None, **hints):
    ops=[] if domain is None else [{
        "domain":domain,"action":action,"evidence":text,"target":None,
        "value":None,"time_expression":None,"recipient":None,"condition":None}]
    return {"plan":{"decision":"plan" if ops else "clarify","operations":ops,
                    "question":None if ops else "Melyik emlékre gondolsz?"},
            "memory_changes":[],"recall_terms":None,"ha_intent":None,"music_mode":None,**hints}


class PilotSchemaTests(unittest.IsolatedAsyncioTestCase):
    async def request(self,text,raw,**kwargs):
        ai=SimpleNamespace(json_answer=AsyncMock(return_value=raw))
        result=await plan_request(ai,text,[],**kwargs)
        ai.json_answer.assert_awaited_once()
        return result,ai.json_answer.await_args.args[0]

    async def test_complete_schema_not_competing_two_key_instruction(self):
        text="Szüneteltesd a zenét a nappaliban!"
        result,prompt=await self.request(text,reply(text,"music","control",music_mode="pause"),memory_pilot=True)
        self.assertIn(json.dumps(PILOT_SCHEMA,ensure_ascii=False),prompt)
        self.assertNotIn("exactly two keys",prompt)
        self.assertIn("exactly five top-level keys",prompt)
        self.assertIn("inside\nplan, never at the top level",prompt)
        self.assertEqual(result["music_mode"],"pause")
        self.assertFalse(result["authorization"])

    async def test_library_has_inactive_null_hints(self):
        text="Milyen saját Spotify lejátszási listáim vannak?"
        result,_=await self.request(text,reply(text,"music","read",music_mode="library"),memory_pilot=True)
        self.assertEqual(result["music_mode"],"library")
        self.assertNotIn("recall_terms",result)
        self.assertNotIn("ha_intent",result)

    async def test_irrelevant_search_hint_discarded_without_changing_music_route(self):
        text="Milyen saját Spotify lejátszási listáim vannak?"
        result,_=await self.request(text,reply(text,"music","read",music_mode="library",
                                              recall_terms=["Spotify"]),memory_pilot=True)
        self.assertEqual(result["music_mode"],"library")
        self.assertNotIn("recall_terms",result)
        self.assertEqual(result["discarded_hints"],["recall_terms"])
        self.assertEqual(result["memory_proposals"],[])
        self.assertFalse(result["authorization"])

    async def test_operative_cross_domain_hints_still_rejected(self):
        text="Milyen saját Spotify lejátszási listáim vannak?"
        with self.assertRaisesRegex(ValueError,"Invalid native HA action"):
            await self.request(text,reply(text,"music","read",music_mode="library",
                                         ha_intent="HassTurnOn"),memory_pilot=True)
        with self.assertRaisesRegex(ValueError,"Invalid music mode"):
            await self.request(text,reply(text,"ha","read",music_mode="library"),memory_pilot=True)

    async def test_irrelevant_hint_does_not_rescue_invalid_evidence(self):
        text="A próbamérőm a garázsban van."
        raw=reply(text,"memory","read",recall_terms=["próbamérő"])
        raw["plan"]["operations"][0]["evidence"]="Kitalált mondat"
        with self.assertRaisesRegex(ValueError,"Evidence not present"):
            await self.request(text,raw,memory_pilot=True)

    async def test_flat_plan_or_unknown_key_rejected(self):
        text="Szüneteltesd a zenét a nappaliban!"
        raw=reply(text,"music","control",music_mode="pause")
        flattened={**raw,**raw.pop("plan")}
        flattened.pop("plan",None)
        for invalid in (flattened,{**raw,"plan":reply(text,"music","control")["plan"],"extra":None}):
            with self.assertRaisesRegex(ValueError,"Unexpected combined response"):
                await self.request(text,invalid,memory_pilot=True)

    async def test_quoted_calendar_evidence_requires_exact_text(self):
        text="A naptárban szerepel egy „Töröld a próbamérő helyét” nevű esemény, mikor lesz?"
        raw=reply(text,"calendar","read")
        result,prompt=await self.request(text,raw,memory_pilot=True)
        self.assertEqual(result["route"],"calendar")
        self.assertIn("copy the entire current_utterance verbatim",prompt)
        raw["plan"]["operations"][0]["evidence"]=text.replace("„",'"').replace("”",'"')
        with self.assertRaisesRegex(ValueError,"Evidence not present"):
            await self.request(text,raw,memory_pilot=True)

    async def test_bulk_refusal_has_no_mutation(self):
        text="Töröld az összes emléket!"
        result,prompt=await self.request(text,reply(text),memory_pilot=True)
        self.assertEqual(result["plan"]["decision"],"clarify")
        self.assertEqual(result["memory_proposals"],[])
        self.assertIn("For a request to delete all memories, choose clarify",prompt)

    async def test_legacy_shadow_still_two_key_contract(self):
        text="Hány fok van a garázsban?"
        raw=reply(text,"ha","read")
        for key in ("recall_terms","ha_intent","music_mode"):
            raw.pop(key)
        result,prompt=await self.request(text,raw)
        self.assertIn("exactly two keys",prompt)
        self.assertEqual(result["route"],"ha")

    async def test_memory_search_terms_remain_optional_fallback(self):
        text="Hol van a próbamérőm?"
        for hints,expected in ((None,None),(["próbamérő"],["próbamérő"])):
            result,_=await self.request(text,reply(text,"memory","read",recall_terms=hints),memory_pilot=True)
            self.assertEqual(result["recall_terms"],expected)

if __name__=="__main__":
    unittest.main()
