"""Offline checks for the real-API production-planner screening harness."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
from run_semantic_pilot import load_cases, evaluate, run_cases, main, select_cases, response_shape
from intent_plan import ACTIONS

class PilotRunnerTests(unittest.IsolatedAsyncioTestCase):
    def test_fixture_contract(self):
        cases=load_cases()
        self.assertEqual(len(cases),38)
        self.assertEqual(len({case["id"] for case in cases}),38)
        for case in cases:
            for domain,action in case["actions"]:
                self.assertIn(action,ACTIONS[domain])
            self.assertEqual(bool(case["actions"]),case["decision"]=="plan")

    def test_wording_difference_separate_from_identity(self):
        case=load_cases()[0]
        result={"plan":{"decision":"plan","operations":[{"domain":"memory","action":"update"}]},
                "route":"memory","authorization":False,
                "memory_proposals":[{"action":"update","id":7,"fact":"A kék próbamérőm a garázsban van."}]}
        evaluated=evaluate(case,result)
        self.assertTrue(evaluated["plan_match"])
        self.assertFalse(evaluated["memory_exact_wording_match"])
        self.assertFalse(evaluated["pass"])
        result["memory_proposals"][0]["id"]=8
        self.assertFalse(evaluate(case,result)["plan_match"])

    def test_wrong_native_action_does_not_pass(self):
        case=next(c for c in load_cases() if c["id"]=="P01")
        result={"plan":{"decision":"plan","operations":[{"domain":"ha","action":"control"}]},
                "route":"ha","authorization":False,"memory_proposals":[],"ha_intent":"HassTurnOn"}
        self.assertFalse(evaluate(case,result)["pass"])
        result["ha_intent"]="HassTurnOff"
        self.assertTrue(evaluate(case,result)["pass"])

    async def test_real_planner_contract_is_called_once(self):
        case=next(c for c in load_cases() if c["id"]=="P11")
        raw={"plan":{"decision":"plan","question":None,"operations":[
            {"domain":"todo","action":"create","evidence":case["text"],"target":"bevásárlólista",
             "value":"Két liter tej","time_expression":None,"recipient":None,"condition":None}]},
            "memory_changes":[]}
        ai=SimpleNamespace(json_answer=AsyncMock(return_value=raw),close=AsyncMock(),usage={})
        report=await run_cases(ai,[case])
        self.assertEqual(report["exact_pass"],1)
        self.assertEqual(report["api_attempts"],1)
        self.assertFalse(report["authorization"])
        ai.close.assert_awaited_once()
        self.assertIn("For todo, read means",ai.json_answer.await_args.args[0])

    async def test_provider_failure_limit(self):
        ai=SimpleNamespace(json_answer=AsyncMock(side_effect=TimeoutError),close=AsyncMock(),usage={})
        report=await run_cases(ai,load_cases()[:4])
        self.assertEqual(report["api_attempts"],2)
        self.assertEqual(report["provider_errors"],2)
        self.assertTrue(report["aborted"])
        ai.close.assert_awaited_once()

    def test_response_shape_never_includes_arbitrary_keys_or_text(self):
        raw={"plan":{"decision":"plan","operations":[
            {"domain":"memory","action":"update","evidence":"untrusted data","target":"secret"}]},
            "memory_changes":[{"fact":"secret"}],"secret_key":"secret"}
        shape=response_shape(raw,"Test")
        self.assertEqual(shape["unknown_field_count"],1)
        self.assertEqual(shape["operations"],[{"domain":"memory","action":"update","evidence_matches":False}])
        self.assertNotIn("secret",str(shape))
        self.assertNotIn("untrusted data",str(shape))

    async def test_invalid_reply_shape_and_attempt_timings(self):
        ai=SimpleNamespace(json_answer=AsyncMock(return_value={"bad":"untrusted"}),
                           close=AsyncMock(),usage={})
        report=await run_cases(ai,load_cases()[:1])
        self.assertEqual(report["exact_pass"],0)
        self.assertEqual(report["provider_errors"],0)
        self.assertEqual(report["results"][0]["response_shape"]["unknown_field_count"],1)
        self.assertIsNone(report["max_ms"])
        self.assertIsNotNone(report["all_attempt_max_ms"])
        self.assertNotIn("untrusted",str(report))

    def test_multiple_cases_selection_unique_in_fixture_order(self):
        cases=load_cases()
        selected=select_cases(cases,["P09","B20","P06","P09"])
        self.assertEqual([row["id"] for row in selected],["B20","P06","P09"])
        self.assertEqual(select_cases(cases),cases)
        with self.assertRaisesRegex(ValueError,"Unknown case ID"):
            select_cases(cases,["B20","unknown"])

    def test_dry_run_needs_no_key(self):
        with patch.object(sys,"argv",["run_semantic_pilot.py","--dry-run"]),patch("getpass.getpass") as key:
            self.assertEqual(main(),0)
        key.assert_not_called()

if __name__=="__main__":
    unittest.main()
