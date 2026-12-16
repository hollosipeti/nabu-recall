"""Regression: an unresolved reminder reply must never reach normal HA tools."""
import ast
import importlib.util
import sys
import unittest
from contextvars import ContextVar
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

drafts = load("proactive_draft")
# Test the production affirmation function, not a simplified test substitute.
confirmation_source = ast.parse((ROOT / "proactive_confirmation.py").read_text())
confirmation_node = next(n for n in confirmation_source.body if isinstance(n, ast.FunctionDef) and n.name == "is_confirmation")
confirmation_env = {"normalize_reply": drafts.normalize_reply, "is_affirmative": drafts.is_affirmative, "re": __import__("re")}
exec(compile(ast.Module(body=[confirmation_node], type_ignores=[]), "<actual affirmation>", "exec"), confirmation_env)
people = load("proactive_people")
routing = load("proactive_intent")

def process_turn(env):
    tree = ast.parse((ROOT / "conversation.py").read_text())
    node = next(n for c in tree.body if isinstance(c, ast.ClassDef)
                and c.name == "RecallAgent" for n in c.body
                if isinstance(n, ast.AsyncFunctionDef) and n.name == "_process_turn")
    exec(compile(ast.Module(body=[node], type_ignores=[]), "<actual routing>", "exec"), env)
    return env["_process_turn"]


class RecipientTests(unittest.TestCase):
    def test_explicit_alias_and_hungarian_forms(self):
        names = {"person.one": ["Test Parent", "Peti"], "person.two": ["Anna"]}
        for phrase in ("Peti", "Petit", "Petinek", "pontosítás: Peti"):
            self.assertEqual(people.resolve_recipient(phrase, names), "person.one")
        self.assertEqual(people.resolve_recipient("Annát", names), "person.two")
        self.assertIsNone(people.resolve_recipient("Someone", names))

    def test_ambiguity_not_guessed(self):
        self.assertIsNone(people.resolve_recipient("Peti", {
            "person.one": ["Peti"], "person.two": ["Peti"]}))
        self.assertIsNone(people.resolve_recipient("Peti és Anna", {"person.one": ["Peti"]}))


class DialogueTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from types import ModuleType
        from unittest.mock import patch
        self.key = ("chat", "user", None, None)
        self.chat = SimpleNamespace(conversation_id="chat", _nabu_reminder_pending=("entry", self.key))
        module = ModuleType("homeassistant.components.conversation.chat_log")
        module.current_chat_log = ContextVar("current_chat_log", default=self.chat)
        patcher = patch.dict(sys.modules, {module.__name__: module})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.cache = drafts.Drafts()
        self.cache.put(self.key, "create", "Kit emlékeztessek?", "Emlékeztesd a tesztcímzettet öt perc múlva.")
        self.agent = SimpleNamespace(
            entry=SimpleNamespace(entry_id="entry", data={"upstream":"conversation.upstream", "url":"local", "token":"test"},
                                  options={"proactive_enabled":True}),
            hass=object(), entity_id="conversation.recall", _reminder_drafts=self.cache,
            _process_reminder=AsyncMock(return_value="isolated"),
            _confirm_reminder=AsyncMock(return_value="confirmed"),
            _reminder_reply=Mock(return_value="direct"))
        self.agenda = AsyncMock(side_effect=AssertionError("normal route reached"))
        self.env = dict(Bridge=Mock(), async_get_clientsession=Mock(),
                        calendar_turn=ContextVar("calendar_turn", default={"conversation_id":"chat"}),
                        session_key=drafts.session_key, is_cancel=drafts.is_cancel,
                        is_confirmation=confirmation_env["is_confirmation"], is_undecided=drafts.is_undecided,
                        revise_confirmation_time=Mock(return_value=None), describe=Mock(return_value="Módosított időpont. Mentsem?"),
                        reminder_operation=routing.reminder_operation,
                        native_timer_request=routing.native_timer_request,
                        timer_control_request=routing.timer_control_request,
                        calendar_read_question=load("calendar_guard").calendar_read_question,
                        travel_request=routing.travel_request, calendar_action=lambda s:False, memory_command_kind=lambda s:None,
                        recipient_names=lambda *args:{"person.one":["Test Parent", "Peti"], "person.two":["Anna"]},
                        resolve_recipient=people.resolve_recipient, direct_agenda=self.agenda)
        import re
        self.env["re"] = re
        self.run_turn = process_turn(self.env)

    async def turn(self, text, user="user"):
        return await self.run_turn(self.agent, SimpleNamespace(
            text=text, context=SimpleNamespace(user_id=user), device_id=None,
            satellite_id=None, conversation_id="chat", agent_id="conversation.recall",
            language="hu"))


    async def test_h11_actual_wrapper_routes_before_normal_scheduler(self):
        self.cache.clear()
        self.chat._nabu_reminder_pending = None
        for phrase in (
            "Szólj apának 5 perc múlva, hogy kezdjen el dolgozni.",
            "Öt perc múlva szólj Apának, hogy kezdjen el dolgozni!",
            "Tudnád emlékeztetni Apát holnap a találkozóra?",
            "Mondd meg öt perc múlva, mennyi a garázs hőmérséklete!",
            "Emlékeztetnél?",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(await self.turn(phrase), "isolated")
                self.assertEqual(self.agent._process_reminder.call_args.args[2], "create")
                self.assertNotIn("draft", self.agent._process_reminder.call_args.kwargs)
        self.agenda.assert_not_awaited()
        self.agent._confirm_reminder.assert_not_awaited()

    async def test_h11_new_request_replaces_draft_without_old_confirmation(self):
        self.cache.put_confirmation(self.key, {"message":"Korábbi feladat"})
        self.assertEqual(await self.turn("Öt perc múlva szólj Apának a munkáról!"), "isolated")
        self.agent._confirm_reminder.assert_not_awaited()
        self.assertNotIn("draft", self.agent._process_reminder.call_args.kwargs)
        self.assertIsNone(self.cache.take(self.key))
        self.agenda.assert_not_awaited()

    async def test_unrecognized_name_stays_in_draft(self):
        self.assertEqual(await self.turn("Unknown"), "direct")
        self.agent._process_reminder.assert_not_awaited()
        self.agenda.assert_not_awaited()
        self.assertEqual(self.cache.take(self.key)["question"], "Kit emlékeztessek?")
        self.assertIn("Választható címzettek", self.agent._reminder_reply.call_args.args[1])

    async def test_alias_is_bound_to_isolated_tool(self):
        self.assertEqual(await self.turn("Peti"), "isolated")
        self.assertEqual(self.agent._process_reminder.call_args.kwargs["resolved_recipient"], "person.one")
        self.agenda.assert_not_awaited()

    async def test_unrelated_timer_cannot_escape_pending_clarification(self):
        self.assertEqual(await self.turn("Indíts egy ötperces időzítőt!"), "direct")
        self.agenda.assert_not_awaited()
        self.agent._process_reminder.assert_not_awaited()

    async def test_expired_or_missing_draft_does_not_fall_through(self):
        self.cache.clear()
        self.assertEqual(await self.turn("Peti"), "direct")
        self.assertIsNone(self.chat._nabu_reminder_pending)
        self.agenda.assert_not_awaited()

    async def test_different_endpoint_cannot_continue(self):
        self.assertEqual(await self.turn("Peti", user="other"), "direct")
        self.agent._process_reminder.assert_not_awaited()
        self.assertIsNotNone(self.cache.take(self.key))
        self.agenda.assert_not_awaited()

    async def test_disabled_during_clarification(self):
        self.agent.entry.options["proactive_enabled"] = False
        self.assertEqual(await self.turn("Peti"), "direct")
        self.assertIsNone(self.chat._nabu_reminder_pending)
        self.assertIsNone(self.cache.take(self.key))
        self.agenda.assert_not_awaited()

    async def test_cancel_closes_dialogue(self):
        self.assertEqual(await self.turn("Mégsem"), "direct")
        self.assertIsNone(self.chat._nabu_reminder_pending)
        self.assertIsNone(self.cache.take(self.key))
        self.agenda.assert_not_awaited()

    async def test_unknown_confirmation_does_not_escape(self):
        self.cache.put_confirmation(self.key, {"message":"test"})
        self.assertEqual(await self.turn("Talán"), "direct")
        self.agent._confirm_reminder.assert_not_awaited()
        self.assertEqual(self.cache.take(self.key)["operation"], "confirm")
        self.agenda.assert_not_awaited()

    async def test_natural_nonrecipient_clarification_is_isolated(self):
        self.cache.put(self.key, "create", "Mikor emlékeztesselek?", "Emlékeztess a tesztre.")
        self.assertEqual(await self.turn("Holnap reggel nyolckor"), "isolated")
        self.agenda.assert_not_awaited()

    async def test_standalone_timer_keeps_normal_route(self):
        self.cache.clear()
        self.chat._nabu_reminder_pending = None
        self.agenda.side_effect = None
        self.agenda.return_value = None
        # The next normal branch must be entered; abort at its first bridge call.
        self.env["direct_agenda"] = AsyncMock(side_effect=KeyboardInterrupt)
        with self.assertRaises(KeyboardInterrupt):
            await self.turn("Indíts egy ötperces időzítőt!")
        self.env["direct_agenda"].assert_awaited_once()


    async def test_list_supersedes_unfinished_trigger_clarification(self):
        self.cache.put(self.key, "create", "Mikor emlékeztesselek?", "Emlékeztesd a tesztcímzettet, amikor felkapcsolódik a tesztlámpa.")
        self.assertEqual(await self.turn("Milyen emlékeztetőim vannak?"), "isolated")
        self.assertEqual(self.agent._process_reminder.call_args.args[2], "list")
        self.assertNotIn("draft", self.agent._process_reminder.call_args.kwargs)
        self.assertIsNone(self.cache.take(self.key))
        self.assertIsNone(self.chat._nabu_reminder_pending)
        self.agenda.assert_not_awaited()

    async def test_list_supersedes_confirmation_without_committing(self):
        self.cache.put_confirmation(self.key, {"message":"test"})
        self.assertEqual(await self.turn("Milyen emlékeztetőim vannak?"), "isolated")
        self.assertEqual(self.agent._process_reminder.call_args.args[2], "list")
        self.agent._confirm_reminder.assert_not_awaited()
        self.assertIsNone(self.cache.take(self.key))

    async def test_new_reminder_replaces_old_draft(self):
        self.assertEqual(await self.turn("Emlékeztesd Annát holnap a tesztre."), "isolated")
        self.assertEqual(self.agent._process_reminder.call_args.args[2], "create")
        self.assertNotIn("draft", self.agent._process_reminder.call_args.kwargs)
        self.assertIsNone(self.cache.take(self.key))

    async def test_expired_draft_accepts_fresh_explicit_list(self):
        self.cache.clear()
        self.assertEqual(await self.turn("Milyen emlékeztetőim vannak?"), "isolated")
        self.assertEqual(self.agent._process_reminder.call_args.args[2], "list")
        self.assertIsNone(self.chat._nabu_reminder_pending)

    async def test_other_endpoint_cannot_replace_draft_with_list(self):
        self.assertEqual(await self.turn("Milyen emlékeztetőim vannak?", user="other"), "direct")
        self.agent._process_reminder.assert_not_awaited()
        self.assertIsNotNone(self.cache.take(self.key))


    async def test_retained_trigger_survives_unknown_name_then_valid_answer(self):
        trigger = {"type":"state", "entity_id":"light.test", "to":"on"}
        self.cache.put(self.key, "create", "Kit emlékeztessek?", "Emlékeztesd, ha a lámpa felkapcsol.", trigger=trigger)
        self.assertEqual(await self.turn("Unknown"), "direct")
        self.assertEqual(await self.turn("Peti"), "isolated")
        self.assertEqual(self.agent._process_reminder.call_args.kwargs["draft"]["trigger"], trigger)
        self.assertEqual(self.agent._process_reminder.call_args.kwargs["resolved_recipient"], "person.one")

    async def test_retained_trigger_is_not_inherited_by_fresh_request(self):
        self.cache.put(self.key, "create", "Kit emlékeztessek?", "Emlékeztesd, ha a lámpa felkapcsol.",
                       trigger={"type":"state", "entity_id":"light.test", "to":"on"})
        self.assertEqual(await self.turn("Emlékeztesd Annát holnap a tesztre."), "isolated")
        self.assertNotIn("draft", self.agent._process_reminder.call_args.kwargs)
        self.assertIsNone(self.cache.take(self.key))

    async def test_fresh_calendar_creation_replaces_reminder_clarification(self):
        self.cache.put(self.key,"create","Melyik naptárban van az esemény?","Emlékeztesd a tesztcímzettet a Waze alapján.",missing="calendar")
        self.env["calendar_action"]=lambda text: "naptárban" in text
        self.env["direct_agenda"]=AsyncMock(side_effect=KeyboardInterrupt)
        with self.assertRaises(KeyboardInterrupt):
            await self.turn("Hozz létre a naptárban egy teszteseményt!")
        self.agent._process_reminder.assert_not_awaited()
        self.assertIsNone(self.cache.take(self.key))
        self.assertIsNone(self.chat._nabu_reminder_pending)
        self.env["direct_agenda"].assert_awaited_once()

    async def test_calendar_briefing_uses_reminder_route(self):
        self.cache.clear()
        self.chat._nabu_reminder_pending = None
        self.env['calendar_action'] = lambda text: True
        for phrase in (
            'Emlékeztess két perc múlva arra, hogy milyen események vannak holnap a naptáramban.',
            'Emlékeztess két perc múlva a Család naptár holnapi programjaira.',
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(await self.turn(phrase), 'isolated')
                self.assertEqual(self.agent._process_reminder.call_args.args[2], 'create')
        self.agenda.assert_not_awaited()

    async def test_single_recipient_yes(self):
        self.env["recipient_names"] = lambda *args: {"person.one": ["Apa"]}
        # An open question cannot be answered with yes. Ask the actual
        # yes/no question first, then bind approval to the offered identity.
        self.assertEqual(await self.turn("Igen!"), "direct")
        self.assertEqual(self.agent._reminder_reply.call_args.args[1], "Apa legyen a címzett?")
        self.agent._process_reminder.assert_not_awaited()
        self.assertEqual(await self.turn("Persze!"), "isolated")
        self.assertEqual(self.agent._process_reminder.call_args.kwargs["resolved_recipient"], "person.one")
        self.agent._confirm_reminder.assert_not_awaited()

    async def test_recipient_changed_after_spoken_offer_cannot_be_approved(self):
        self.env["recipient_names"] = lambda *args: {"person.one": ["Apa"]}
        await self.turn("Nem tudom.")
        self.assertEqual(self.agent._reminder_reply.call_args.args[1], "Apa legyen a címzett?")
        self.env["recipient_names"] = lambda *args: {"person.two": ["Anya"]}
        self.assertEqual(await self.turn("Igen!"), "direct")
        self.agent._process_reminder.assert_not_awaited()
        self.assertEqual(self.agent._reminder_reply.call_args.args[1], "Anya legyen a címzett?")

    async def test_multiple_recipients_yes_does_not_guess(self):
        self.assertEqual(await self.turn("igen"), "direct")
        self.agent._process_reminder.assert_not_awaited()

    async def test_hu_unambiguous_affirmations_confirm_once(self):
        for phrase in ("Igen, köszönöm!", "Rendben, mentsd el!", "Jó, legyen így!",
                       "Igen, úgy jó.", "Mehet!", "Rendben.", "Jóváhagyom, köszönöm.", "Persze, hogy igen!", "Biztosan!"):
            with self.subTest(phrase=phrase):
                self.agent._confirm_reminder.reset_mock()
                self.chat._nabu_reminder_pending=("entry",self.key)
                self.cache.put_confirmation(self.key, {"message":"A jóváhagyott feladat"})
                self.assertEqual(await self.turn(phrase), "confirmed")
                self.agent._confirm_reminder.assert_awaited_once()
                self.assertIsNone(self.cache.take(self.key))
                self.assertIsNone(self.chat._nabu_reminder_pending)
        self.agenda.assert_not_awaited()

    async def test_hu_cancellation_closes_both_pending_states(self):
        for phrase in ("Mégsem, hagyjuk!", "Ne mentsd el!", "Nem, köszönöm.",
                       "Inkább ne!", "Most mégsem kérem.", "Nem kérem.", "Hagyjuk az egészet!",
                       "Vond vissza a kérést!", "Felejtsd el ezt a kérést!"):
            for confirm in (False, True):
                with self.subTest(phrase=phrase,confirm=confirm):
                    self.chat._nabu_reminder_pending=("entry",self.key)
                    if confirm:
                        self.cache.put_confirmation(self.key, {"message":"Nem mentendő"})
                    else:
                        self.cache.put(self.key,"create","Mikor emlékeztesselek?","Emlékeztess a levélre.")
                    self.assertEqual(await self.turn(phrase),"direct")
                    self.assertIsNone(self.cache.take(self.key))
                    self.assertIsNone(self.chat._nabu_reminder_pending)
        self.agent._confirm_reminder.assert_not_awaited()
        self.agent._process_reminder.assert_not_awaited()
        self.agenda.assert_not_awaited()

    async def test_hu_changed_intention_cannot_leave_old_proposal_approvable(self):
        for phrase in ("Igen, de inkább holnap!", "Ne Apának, hanem Anyának!",
                       "Inkább telefonon!", "Nem, legyen később!", "A lámpáról van szó, nem a sütőről.",
                       "Igen, és kapcsold fel a lámpát!", "Mégsem, inkább mást kérek!"):
            with self.subTest(phrase=phrase):
                self.chat._nabu_reminder_pending=("entry",self.key)
                self.cache.put_confirmation(self.key, {"message":"Régi javaslat"})
                self.assertEqual(await self.turn(phrase),"direct")
                self.assertIsNone(self.cache.take(self.key))
                self.assertEqual(self.chat._nabu_reminder_pending,("entry",self.key))
                # A following yes is not confirmation of the discarded proposal.
                self.assertEqual(await self.turn("Igen."),"direct")
                self.assertIsNone(self.chat._nabu_reminder_pending)
        self.agent._confirm_reminder.assert_not_awaited()
        self.agenda.assert_not_awaited()

    async def test_hu_relative_correction_requires_new_confirmation(self):
        old={"message":"Hívd fel a szerelőt!","recipient":"person.one","trigger":{"type":"time","at":"old"}}
        new=dict(old,trigger={"type":"time","at":"new"})
        self.cache.put_confirmation(self.key,old)
        self.env["revise_confirmation_time"].return_value=new
        self.assertEqual(await self.turn("Inkább tíz perc múlva!"),"direct")
        self.env["revise_confirmation_time"].assert_called_once_with(self.agent.hass,self.agent.entry,old,"Inkább tíz perc múlva!")
        self.agent._confirm_reminder.assert_not_awaited()
        self.assertEqual(await self.turn("Igen, mentsd el!"),"confirmed")
        self.agent._confirm_reminder.assert_awaited_once_with(self.agent._confirm_reminder.call_args.args[0],self.key,new)
        self.assertIsNone(self.cache.take(self.key))
        self.agenda.assert_not_awaited()

    async def test_hu_yes_is_not_an_answer_to_missing_information(self):
        for question,missing in (("Mikor emlékeztesselek?","time"),("Mire emlékeztesselek?","message"),
                                 ("Melyik eszköz állapotváltozásakor szóljak?","entity")):
            with self.subTest(question=question):
                self.cache.put(self.key,"create",question,"Eredeti kérés",recipient="person.one",missing=missing)
                self.assertEqual(await self.turn("Igen."),"direct")
                retained=self.cache.take(self.key)
                self.assertEqual(retained["missing"],missing)
                self.assertEqual(retained["recipient"],"person.one")
                self.assertEqual(self.agent._reminder_reply.call_args.args[1],question)
        self.agent._process_reminder.assert_not_awaited()
        self.agent._confirm_reminder.assert_not_awaited()

    async def test_hu_declining_cancellation_does_not_claim_existing_task_removed(self):
        self.cache.put_confirmation(self.key,{"operation":"cancel","message":"Meglévő emlékeztető"})
        self.assertEqual(await self.turn("Nem, köszönöm."),"direct")
        self.assertIn("nem vontam vissza",self.agent._reminder_reply.call_args.args[1])
        self.agent._confirm_reminder.assert_not_awaited()
        self.assertIsNone(self.cache.take(self.key))

    def use_production_domain_predicates(self):
        # The same calendar and memory classifiers as the full wrapper.
        from test_calendar_routing import get_agent_calendar_action
        import re
        tree = ast.parse((ROOT / "conversation.py").read_text())
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                    and n.name == "memory_command_kind")
        ns = {"re": re}
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual memory gate>","exec"),ns)
        self.env.update(calendar_action=get_agent_calendar_action(),
                        memory_command_kind=ns["memory_command_kind"],
                        timer_control_request=routing.timer_control_request,
                        calendar_read_question=load("calendar_guard").calendar_read_question)

    async def test_hu_pending_schedule_cross_domain_corpus(self):
        import json
        self.use_production_domain_predicates()
        cases=json.loads((ROOT.parents[1]/"qa/hungarian_pending_cross_domain.json").read_text(encoding="utf-8"))["cases"]
        trigger={"type":"time","at":"2099-01-01T10:00:00+00:00"}
        for case in cases:
            for missing,question in (("time","Mikor emlékeztesselek?"),
                                     ("trigger","Mikor vagy milyen esemény bekövetkezésekor szóljak?")):
                with self.subTest(id=case["id"], text=case["text"], missing=missing):
                    self.agent._process_reminder.reset_mock()
                    self.agent._confirm_reminder.reset_mock()
                    self.chat._nabu_reminder_pending=("entry",self.key)
                    self.cache.put(self.key,"create",question,"Emlékeztesd Petit a találkozóra!",
                                   recipient="person.one",trigger=trigger,missing=missing)
                    result=await self.turn(case["text"])
                    if case["kind"]=="interrupt":
                        self.assertEqual(result,"direct")
                        self.agent._process_reminder.assert_not_awaited()
                        self.assertIn(question,self.agent._reminder_reply.call_args.args[1])
                        self.assertIn("mégsem",self.agent._reminder_reply.call_args.args[1].casefold())
                        # No unrelated input appended to the original request.
                        draft=self.cache.take(self.key)
                        self.assertEqual(draft["original"],"Emlékeztesd Petit a találkozóra!")
                        self.assertEqual(draft["recipient"],"person.one")
                        self.assertEqual(draft["trigger"],trigger)
                        self.assertEqual(draft["missing"],missing)
                        self.assertEqual(self.chat._nabu_reminder_pending,("entry",self.key))
                    else:
                        self.assertEqual(result,"isolated")
                        self.agent._process_reminder.assert_awaited_once()
                        self.assertEqual(self.agent._process_reminder.call_args.kwargs["resolved_recipient"],"person.one")
                    self.agent._confirm_reminder.assert_not_awaited()
        self.agenda.assert_not_awaited()

    async def test_hu_imperative_message_is_not_confused_with_independent_command(self):
        self.use_production_domain_predicates()
        for text in ("Kapcsold le a lámpát!", "Indíts egy időzítőt!", "Töröld a régi emléket!",
                     "Jegyezd meg a kódot!", "Írd be a találkozót a naptárba!"):
            with self.subTest(text=text):
                self.agent._process_reminder.reset_mock()
                self.chat._nabu_reminder_pending=("entry",self.key)
                self.cache.put(self.key,"create","Mire emlékeztesselek?","Emlékeztesd Petit holnap!",
                               recipient="person.one",missing="message")
                self.assertEqual(await self.turn(text),"isolated")
                self.agent._process_reminder.assert_awaited_once()
                self.assertEqual(self.agent._process_reminder.call_args.kwargs["draft"]["missing"],"message")
        self.agent._confirm_reminder.assert_not_awaited()
        self.agenda.assert_not_awaited()

    async def test_hu_wrong_session_marker_cannot_consume_other_sessions_own_draft(self):
        other=("chat","other",None,None)
        self.cache.put(other,"create","Mikor emlékeztesselek?","Emlékeztess a levélre.",missing="time")
        self.assertEqual(await self.turn("Holnap reggel.",user="other"),"direct")
        self.agent._process_reminder.assert_not_awaited()
        self.agent._confirm_reminder.assert_not_awaited()
        self.assertIsNotNone(self.cache.take(self.key))
        self.assertIsNotNone(self.cache.take(other))
        self.agenda.assert_not_awaited()

    async def test_hu_incompatible_reply_then_valid_time_preserves_original_request(self):
        self.use_production_domain_predicates()
        for interruption in ("Indíts egy ötperces időzítőt!", "Töröld a régi emléket!",
                             "Kapcsold fel a garázs lámpáját!", "Mi van a naptárban holnap?"):
            with self.subTest(interruption=interruption):
                self.agent._process_reminder.reset_mock()
                self.chat._nabu_reminder_pending=("entry",self.key)
                self.cache.put(self.key,"create","Mikor emlékeztesselek?","Emlékeztesd Petit a találkozóra!",
                               recipient="person.one",missing="time")
                self.assertEqual(await self.turn(interruption),"direct")
                self.agent._process_reminder.assert_not_awaited()
                self.assertEqual(await self.turn("Holnap reggel nyolckor."),"isolated")
                self.agent._process_reminder.assert_awaited_once()
                kwargs=self.agent._process_reminder.call_args.kwargs
                self.assertEqual(kwargs["draft"]["original"],"Emlékeztesd Petit a találkozóra!")
                self.assertEqual(kwargs["resolved_recipient"],"person.one")
                self.assertEqual(kwargs["draft"]["missing"],"time")
        self.agent._confirm_reminder.assert_not_awaited()
        self.agenda.assert_not_awaited()

    async def test_hu_cancel_pending_schedule_then_native_timer_reaches_normal_route(self):
        self.use_production_domain_predicates()
        self.cache.put(self.key,"create","Mikor emlékeztesselek?","Emlékeztesd Petit a találkozóra!",
                       recipient="person.one",missing="time")
        self.assertEqual(await self.turn("Indíts egy ötperces időzítőt!"),"direct")
        self.assertEqual(await self.turn("Mégsem."),"direct")
        self.assertIsNone(self.cache.take(self.key))
        self.assertIsNone(self.chat._nabu_reminder_pending)
        self.env["direct_agenda"]=AsyncMock(side_effect=KeyboardInterrupt)
        with self.assertRaises(KeyboardInterrupt):
            await self.turn("Indíts egy ötperces időzítőt!")
        self.env["direct_agenda"].assert_awaited_once()
        self.agent._process_reminder.assert_not_awaited()
        self.agent._confirm_reminder.assert_not_awaited()
