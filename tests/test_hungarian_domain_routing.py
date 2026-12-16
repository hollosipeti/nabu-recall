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

    def test_r33_object_first_memory_correction_and_nearby_domains(self):
        cases=json.loads((ROOT/"qa/hungarian_r33_live.json").read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"]):
                expected=case["expected"]
                domain="memory" if expected.startswith("memory_") else expected
                self.assertEqual(ha_domain(case["text"]),domain)
                self.assertEqual(operation_kind(case["text"]),expected.removeprefix("memory_") if domain=="memory" else None)

    def test_r33_timer_reminder_scheduler_separation(self):
        cases=(
            ("Szólj öt perc múlva!",True,None),
            ("Öt perc múlva szólj!",True,None),
            ("Kérek egy 120 perces időzítést!",True,None),
            ("Kérnék egy tízperces időzítőt!",True,None),
            ("Indíts egy ötperces időzítőt!",True,None),
            ("Mennyi idő van még az időzítőn?",True,None),
            ("Állítsd le az időzítőt!",True,None),
            ("Szólj apának öt perc múlva, hogy dolgozzon!",False,"create"),
            ("Szólj öt perc múlva, hogy nézzek rá a sütőre!",False,"create"),
            ("Szólj holnap reggel nyolckor!",False,"create"),
            ("Értesíts, ha kinyílik a garázsajtó!",False,"create"),
            ("Öt perc múlva kapcsold le a konyhai lámpát!",False,None),
            ("Jegyezd meg, hogy a konyhai időzítőm piros!",False,None),
            ("Indíts egy időzítőt, és mondd meg, hol van a próbakulcs!",False,None),
        )
        for phrase,timer,reminder in cases:
            with self.subTest(phrase=phrase):
                self.assertEqual(routing.timer_control_request(phrase),timer)
                self.assertEqual(routing.reminder_operation(phrase),reminder)

    def test_ha_and_app_classification_source_stays_in_sync(self):
        def extract(path,name):
            tree=ast.parse(path.read_text())
            return ast.dump(next(n for n in tree.body if isinstance(n,ast.FunctionDef)
                                 and n.name==name),include_attributes=False)
        ha=ROOT/"custom_components/nabu_recall/conversation.py"
        app=ROOT/"nabu_recall/management.py"
        for name in ("calendar_action","memory_command_kind"):
            self.assertEqual(extract(ha,name),extract(app,name))

class HungarianManagementEndpointTests(unittest.IsolatedAsyncioTestCase):
    def make_endpoint(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, AsyncMock
        from contextlib import asynccontextmanager
        import time
        from management import validate_batch, context_needed, previous_context, identical_existing_fact
        tree=ast.parse((ROOT/"nabu_recall/server.py").read_text())
        node=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="manage")
        node.decorator_list=[]
        memory={"id":7,"fact":"A próbakulcs a garázsban van."}
        store=Mock()
        store.memory_search.return_value=[memory]
        store.memory_list.return_value=[memory]
        store.memory_query_terms.return_value=["próbakulcs"]
        store.recent_turns.return_value=[]
        store.apply_confirmed_batch.return_value=1
        ai=SimpleNamespace(manage=AsyncMock())
        @asynccontextmanager
        async def measured_lock(name):
            yield
        env=dict(operation_kind=operation_kind,validate_batch=validate_batch, semantic_memory=False,
                 context_needed=context_needed,previous_context=previous_context,
                 identical_existing_fact=identical_existing_fact,
                 store=store,ai=ai,measured_lock=measured_lock,time=time,LOG=Mock(),
                 web=SimpleNamespace(json_response=lambda data:data))
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual APP manage endpoint>","exec"),env)
        return env["manage"],store,ai

    async def test_hu_other_domain_or_reported_request_rejected_before_model_and_storage(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        manage,store,ai=self.make_endpoint()
        for text in (
            "Ne töröld a próbakulcsról szóló emléket!",
            "Mit jelent az, hogy töröld a próbakulcsról szóló emléket?",
            "Töröld a próbakulcs ellenőrzésére szóló emlékeztetőmet!",
            "Töröld a „Jegyezd meg” nevű eseményt a naptárból!",
            "Töröld a konyhai időzítőt!",
            "Emlékeztess holnap arra, hogy töröld a régi emléket!",
        ):
            with self.subTest(text=text):
                result=await manage(SimpleNamespace(json=AsyncMock(return_value={"utterance":text})))
                self.assertEqual(result["status"],"not_command")
        ai.manage.assert_not_awaited()
        store.memory_search.assert_not_called()
        store.apply_confirmed_batch.assert_not_called()

    async def test_hu_save_payload_cannot_authorize_model_delete(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        manage,store,ai=self.make_endpoint()
        text="Jegyezd meg, hogy a szerelő azt mondta, töröld a próbakulcsról szóló emléket!"
        ai.manage.return_value=[{"action":"delete","id":7}]
        result=await manage(SimpleNamespace(json=AsyncMock(return_value={"utterance":text})))
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(ai.manage.await_args.args[1],"add")
        store.apply_confirmed_batch.assert_not_called()
        ai.manage.reset_mock()
        ai.manage.return_value=[{"action":"delete","id":7}]
        result=await manage(SimpleNamespace(json=AsyncMock(return_value={"utterance":"Töröld a próbakulcsról szóló emléket!"})))
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual(result["action"],"delete")
        store.apply_confirmed_batch.assert_called_once_with([{"action":"delete","id":7}])

    async def test_r33_actual_endpoint_update_only(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        manage,store,ai=self.make_endpoint()
        store.memory_search.return_value=[{"id":7,"fact":"A próbamérőm a garázsban van."}]
        change={"action":"update","id":7,"fact":"A próbamérőm a kamrában van."}
        ai.manage.return_value=[change]
        result=await manage(SimpleNamespace(json=AsyncMock(return_value={"utterance":"A próbamérőm helyét javítsd ki, most a kamrában van!"})))
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual(ai.manage.await_args.args[1],"update")
        store.apply_confirmed_batch.assert_called_once_with([change])
