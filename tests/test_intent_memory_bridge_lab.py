"""Offline shadow adapter tests. No provider, database or HA side effects."""
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"qa"))
from intent_memory_bridge_lab import shadow_request, validate_combined

TEXT="A próbamérőm a garázsban van, javítsd ki a helyét!"
MEM=[{"id":7,"fact":"A próbamérőm a kamrában van, kék színű."}]
FACT="A próbamérőm a garázsban van, kék színű."

def operation(domain="memory",action="update",evidence=TEXT):
    return {"domain":domain,"action":action,"evidence":evidence,"target":None,
            "value":None,"time_expression":None,"recipient":None,"condition":None}

def change(index=0,action="update",id=7,fact=FACT):
    return {"operation_index":index,"action":action,"id":id,"fact":fact}

def combined(ops=None,changes=None,decision="plan",question=None):
    return {"plan":{"decision":decision,"operations":[operation()] if ops is None else ops,"question":question},
            "memory_changes":[change()] if changes is None else changes}

class CombinedTests(unittest.TestCase):
    def test_existing_app_validator_accepts_update_proposal(self):
        result=validate_combined(combined(),TEXT,MEM)
        self.assertEqual(result["memory_proposals"],[{"action":"update","id":7,"fact":FACT}])
        self.assertFalse(result["authorization"])

    def test_unknown_id(self):
        with self.assertRaises(ValueError):
            validate_combined(combined(changes=[change(id=88)]),TEXT,MEM)

    def test_bool_id_is_not_integer(self):
        with self.assertRaises(ValueError):
            validate_combined(combined(changes=[change(id=True)]),TEXT,MEM)

    def test_no_memory_change_on_other_domain(self):
        with self.assertRaises(ValueError):
            validate_combined(combined(ops=[operation("ha","control")]),TEXT,MEM)

    def test_missing_memory_change(self):
        with self.assertRaises(ValueError):
            validate_combined(combined(changes=[]),TEXT,MEM)

    def test_wrong_operation(self):
        with self.assertRaises(ValueError):
            validate_combined(combined(changes=[change(action="delete",fact=None)]),TEXT,MEM)

    def test_remember_may_reconcile_existing_fact(self):
        result=validate_combined(combined(ops=[operation(action="remember")]),TEXT,MEM)
        self.assertEqual(result["memory_proposals"][0]["action"],"update")

    def test_clarify_never_carries_change(self):
        raw=combined(ops=[],decision="clarify",question="Melyik emlékre gondolsz?")
        with self.assertRaises(ValueError):
            validate_combined(raw,TEXT,MEM)
        raw["memory_changes"]=[]
        self.assertEqual(validate_combined(raw,TEXT,MEM)["route"],"clarify")

    def test_no_action(self):
        result=validate_combined(combined(ops=[],changes=[],decision="no_action"),TEXT,MEM)
        self.assertEqual(result["route"],"other")

    def test_read_only(self):
        result=validate_combined(combined(ops=[operation(action="read")],changes=[]),TEXT,MEM)
        self.assertEqual(result["memory_proposals"],[])

    def test_add_cannot_have_id(self):
        with self.assertRaises(ValueError):
            validate_combined(combined(ops=[operation(action="remember")],
                changes=[change(action="add")]),TEXT,MEM)

    def test_duplicate_existing_id(self):
        raw=combined(ops=[operation(),operation(evidence="javítsd ki a helyét!")],
                     changes=[change(),change(index=1,fact="Másik tény")])
        with self.assertRaises(ValueError):
            validate_combined(raw,TEXT,MEM)

    def test_multiple_memory_delete_rejected(self):
        raw=combined(ops=[operation(action="delete"),operation(evidence="javítsd ki a helyét!")],
                     changes=[change(action="delete",fact=None),change(index=1)])
        with self.assertRaises(ValueError):
            validate_combined(raw,TEXT,MEM)

    def test_nonmemory_action_is_only_a_proposal(self):
        result=validate_combined(combined(ops=[operation("travel","create")],changes=[]),TEXT,MEM)
        self.assertFalse(result["authorization"])
        self.assertEqual(result["memory_proposals"],[])

class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_existing_transport_call(self):
        ai=SimpleNamespace(json_answer=AsyncMock(return_value=combined()))
        result=await shadow_request(ai,TEXT,MEM)
        ai.json_answer.assert_awaited_once()
        self.assertEqual(ai.json_answer.call_args.args[1]["current_utterance"],TEXT)
        self.assertFalse(result["authorization"])

    async def test_malformed_provider_data_no_retry(self):
        ai=SimpleNamespace(json_answer=AsyncMock(return_value={"bad":"result"}))
        with self.assertRaises(ValueError):
            await shadow_request(ai,TEXT,MEM)
        ai.json_answer.assert_awaited_once()

if __name__=="__main__":
    unittest.main()
