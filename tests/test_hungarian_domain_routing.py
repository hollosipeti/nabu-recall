"""Domain boundary: actual HA routing expressions and APP memory classification."""
import ast
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"nabu_recall"))
from management import operation_kind, calendar_action as app_calendar_action
from test_calendar_routing import get_agent_calendar_action

spec = importlib.util.spec_from_file_location("hu_domain_reminder",ROOT/"custom_components/nabu_recall/proactive_intent.py")
routing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(routing)


def agent_memory_kind(text):
    """Use production helper when present, otherwise the existing branch regex."""
    tree=ast.parse((ROOT/"custom_components/nabu_recall/conversation.py").read_text())
    helper=next((n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="memory_command_kind"),None)
    if helper:
        ns={"re":re}
        exec(compile(ast.Module(body=[helper],type_ignores=[]),"<actual memory gate>","exec"),ns)
        return ns["memory_command_kind"](text)
    node=next(n for c in tree.body if isinstance(c,ast.ClassDef) and c.name=="RecallAgent"
              for m in c.body if isinstance(m,ast.AsyncFunctionDef) and m.name=="_process_turn"
              for n in m.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name)
              and t.id=="memory_command" for t in n.targets))
    from types import SimpleNamespace
    ns={"re":re,"user_input":SimpleNamespace(text=text)}
    exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual memory gate>","exec"),ns)
    return bool(ns["memory_command"])


def ha_domain(text):
    calendar=get_agent_calendar_action()(text)
    reminder=routing.reminder_operation(text)
    if reminder and (reminder=="create" or not calendar):
        return "reminder"
    if calendar:
        return "calendar"
    if agent_memory_kind(text) and not routing.timer_control_request(text):
        return "memory"
    return "normal"


class HungarianDomainTests(unittest.TestCase):
    def test_domain_routing_and_app_mutation_agreement(self):
        cases=json.loads((ROOT/"qa/hungarian_domain_routing.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len({case["text"] for case in cases}),len(cases))
        for case in cases:
            with self.subTest(id=case["id"],text=case["text"]):
                expected=case["expected"]
                domain="memory" if expected.startswith("memory_") or expected=="blocked" else expected
                self.assertEqual(ha_domain(case["text"]),domain)
                self.assertEqual(operation_kind(case["text"]),expected.removeprefix("memory_")
                                 if domain=="memory" else None)
                if domain=="calendar":
                    self.assertTrue(app_calendar_action(case["text"]))

    def test_ha_and_app_classification_source_stays_in_sync(self):
        def extract(path,name):
            tree=ast.parse(path.read_text())
            return ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                                 and n.name==name),include_attributes=False)
        ha=ROOT/"custom_components/nabu_recall/conversation.py"
        app=ROOT/"nabu_recall/management.py"
        for name in ("calendar_action","memory_command_kind"):
            self.assertEqual(extract(ha,name),extract(app,name))
