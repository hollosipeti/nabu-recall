"""Offline contract tests. Mocked AI responses, not evidence of AI accuracy."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("structured_intent_lab", ROOT/"qa/structured_intent_lab.py")
lab = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lab)

def op(domain="memory", action="update", evidence="A fogóm a kamrában van"):
    return {"domain":domain,"action":action,"evidence":evidence,
            "target":"fogóm","value":"kamra","time_expression":None,
            "recipient":None,"condition":None}

def plan(*ops):
    return {"decision":"plan","operations":list(ops),"question":None}

class StructuredIntentLabTest(unittest.TestCase):
    def test_valid_plan(self):
        text = "A fogóm a kamrában van, ezt javítsd ki!"
        self.assertEqual(lab.route(lab.validate(plan(op()),text)),"memory")

    def test_wrong_domain_operation_rejected(self):
        with self.assertRaises(ValueError):
            lab.validate(plan(op("calendar","remember")),"A fogóm a kamrában van")

    def test_evidence_not_in_request_rejected(self):
        with self.assertRaises(ValueError):
            lab.validate(plan(op()),"Hány fok van a garázsban?")

    def test_extra_tool_fields_rejected(self):
        item=op()
        item["tool"]="intent__HassTurnOn"
        with self.assertRaises(ValueError):
            lab.validate(plan(item),"A fogóm a kamrában van")

    def test_clarify_cannot_carry_operation(self):
        with self.assertRaises(ValueError):
            lab.validate({"decision":"clarify","operations":[op()],"question":"Melyiket?"},"A fogóm a kamrában van")

    def test_no_action_cannot_carry_operation(self):
        with self.assertRaises(ValueError):
            lab.validate({"decision":"no_action","operations":[op()],"question":None},"A fogóm a kamrában van")

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            lab.validate(plan(op(),op()),"A fogóm a kamrában van")

    def test_empty_plan_rejected(self):
        with self.assertRaises(ValueError):
            lab.validate(plan(),"Igen!")

    def test_clear_question(self):
        result=lab.validate({"decision":"clarify","operations":[],"question":"A naptári eseményt vagy az emlékeztetőt?"},"Tedd át!")
        self.assertEqual(lab.route(result),"clarify")

    def test_mixed_order_preserved(self):
        a=op()
        b=op("ha","control","Kapcsold fel a lámpát")
        text="A fogóm a kamrában van. Kapcsold fel a lámpát!"
        self.assertEqual(lab.route(lab.validate(plan(a,b),text)),"mixed")
        self.assertEqual(lab.validate(plan(a,b),text)["operations"],[a,b])

    def test_one_call_no_tools_no_storage(self):
        client=Mock()
        client.responses.create.return_value=SimpleNamespace(status="completed",output_text=json.dumps(plan(op())),usage=None)
        lab.propose(client,"test-model","A fogóm a kamrában van")
        client.responses.create.assert_called_once()
        kwargs=client.responses.create.call_args.kwargs
        self.assertNotIn("tools",kwargs)
        self.assertFalse(kwargs["store"])
        self.assertTrue(kwargs["text"]["format"]["strict"])

    def test_incomplete_response_rejected(self):
        client=Mock()
        client.responses.create.return_value=SimpleNamespace(status="incomplete",output_text=json.dumps(plan(op())),usage=None)
        with self.assertRaises(ValueError):
            lab.propose(client,"test-model","A fogóm a kamrában van")

    def test_context_is_bounded_and_no_tool_exposure(self):
        client=Mock()
        with self.assertRaises(ValueError):
            lab.propose(client,"test-model","Igen!",["prior"]*5)
        client.responses.create.assert_not_called()

    def test_corpus_contract(self):
        cases=json.loads((ROOT/"qa/structured_intent_hu.json").read_text())
        self.assertEqual(len({c["id"] for c in cases}),len(cases))
        for c in cases:
            for domain,action in c["actions"]:
                self.assertIn(action,lab.ACTIONS[domain])
            if c["route"]=="clarify":
                self.assertFalse(c["actions"])

if __name__=="__main__":
    unittest.main()
