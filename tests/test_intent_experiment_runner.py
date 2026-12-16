"""Offline tests for targeted reruns and non-sensitive validation diagnostics."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"qa"))
from run_intent_experiment import select_cases, validation_reason

class TargetedRunnerTest(unittest.TestCase):
    def setUp(self):
        self.single=[{"id":"B01"},{"id":"B16"}]
        self.dialogues=[{"id":"D01"}]

    def test_full_selection(self):
        self.assertEqual(select_cases(self.single,self.dialogues,None),(self.single,self.dialogues))

    def test_single_case_only(self):
        self.assertEqual(select_cases(self.single,self.dialogues,"B16"),([{"id":"B16"}],[]))

    def test_dialogue_only(self):
        self.assertEqual(select_cases(self.single,self.dialogues,"D01"),([],self.dialogues))

    def test_invalid_selection(self):
        with self.assertRaises(ValueError):
            select_cases(self.single,self.dialogues,"B99")

    def test_safe_diagnostic(self):
        msg="Evidence not present in current utterance"
        self.assertEqual(validation_reason(ValueError(msg)),msg)

    def test_untrusted_diagnostic_not_returned(self):
        self.assertIsNone(validation_reason(ValueError("untrusted response content")))

    def test_json_content_not_returned(self):
        self.assertEqual(validation_reason(json.JSONDecodeError("Bad JSON","private body",0)),"Invalid JSON response")

if __name__=="__main__":
    unittest.main()
