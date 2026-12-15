"""Offline regression tests for HA IntentResponse structure; no HA imports."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/conversation.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
FUNC = next(node for node in TREE.body if isinstance(node, ast.FunctionDef)
            and node.name == "extract_spoken_answer")
NAMESPACE = {}
exec(compile(ast.Module(body=[FUNC], type_ignores=[]), str(SOURCE), "exec"), NAMESPACE)
extract_spoken_answer = NAMESPACE["extract_spoken_answer"]


class ResponseExtractionTests(unittest.TestCase):
    def test_home_assistant_actual_dict_response(self):
        result = SimpleNamespace(response=SimpleNamespace(
            speech={"plain": {"speech": "A kocsid egy Suzuki."}}))
        self.assertEqual(extract_spoken_answer(result), "A kocsid egy Suzuki.")

    def test_legacy_attribute_response(self):
        result = SimpleNamespace(response=SimpleNamespace(
            speech=SimpleNamespace(plain=SimpleNamespace(speech="Rendben."))))
        self.assertEqual(extract_spoken_answer(result), "Rendben.")

    def test_empty_or_missing(self):
        for result in (
            SimpleNamespace(), SimpleNamespace(response=None),
            SimpleNamespace(response=SimpleNamespace(speech={})),
            SimpleNamespace(response=SimpleNamespace(speech={"plain": {}})),
            SimpleNamespace(response=SimpleNamespace(speech={"plain": {"speech": None}})),
            SimpleNamespace(response=SimpleNamespace(speech={"plain": {"speech": 123}}))
        ):
            with self.subTest(result=result):
                self.assertEqual(extract_spoken_answer(result), "")


class RealAgentRoutingTests(unittest.IsolatedAsyncioTestCase):
    """Run the actual wrapper async_process with fake HA and fake bridge."""

    async def asyncSetUp(self):
        import asyncio
        import re
        import sys
        from types import ModuleType
        from unittest.mock import patch
        sys.path.insert(0, str(SOURCE.parents[0]))
        from exact_recall import extract_precise
        from current_preference_reply import extract_current_preference
        from repo_instructions import compose_instructions
        from calendar_guard import calendar_read_question, fresh_calendar_result, has_write, calendar_tool_scope, fresh_timer_result, is_timer_tool
        from contextlib import nullcontext
        from contextvars import ContextVar
        # Load the actual calendar mutation module with its relative imports.
        from importlib import import_module
        from types import ModuleType
        package = ModuleType('_recall_routing_test')
        package.__path__ = [str(SOURCE.parent)]
        sys.modules[package.__name__] = package
        calendar_user_text = import_module(package.__name__ + '.calendar_mutation').calendar_user_text
        calendar_turn = import_module(package.__name__ + '.calendar_mutation').calendar_turn
        self.calendar_turn = calendar_turn
        self.calendar_user_text = calendar_user_text
        self.chat_context = ContextVar('test_chat', default=None)
        self.fresh = False
        self.manage_outcome = {"status": "confirmed", "message": "Rendben."}
        self.upstream_history = []
        self.history_candidates = []
        self.mask_ids = []

        self.calls = []
        self.managed = []
        self.recalled = []
        self.logged = []
        self.tasks = []
        self.context = (
            "Fact: Apa (Peti) születési dátuma 1980. január 2., "
            "TAJ száma 123456789.\n"
            "Fact: Apa személyi igazolvány száma: 111222AB.\n"
        )
        self.bridge_failure = False
        parent = self

        class IntentResponse:
            def __init__(self, language=None):
                self.speech = {"plain": {"speech": ""}}
            def async_set_speech(self, value):
                self.speech["plain"]["speech"] = value

        class Result:
            def __init__(self, response, conversation_id):
                self.response = response
                self.conversation_id = conversation_id

        class FakeConversation:
            ConversationResult = Result
            async def async_converse(self, hass, **kwargs):
                parent.calls.append(kwargs)
                parent.assertEqual(parent.calendar_user_text.get(), kwargs["text"])
                parent.assertEqual(parent.calendar_turn.get()["conversation_id"], kwargs["conversation_id"])
                chat = parent.chat_context.get()
                if chat is not None:
                    parent.upstream_history.append(list(chat.content))
                    await chat.async_provide_llm_data()
                    if parent.fresh:
                        chat.content.append(SimpleNamespace(role='tool_result', tool_name='nabu_recall__calendar_query', result=SimpleNamespace(error=False)))
                r = IntentResponse()
                r.async_set_speech("Az eredeti asszisztens válasza.")
                return Result(r, kwargs["conversation_id"])

        class FakeBridge:
            def __init__(self, *args):
                pass
            async def recall(self, text, active_history=None):
                parent.recalled.append(text)
                parent.history_candidates = active_history or []
                self.obsolete_history_ids = parent.mask_ids
                if parent.bridge_failure:
                    raise ConnectionError("simulated outage")
                return parent.context
            async def manage(self, utterance, conversation_id):
                parent.managed.append(utterance)
                return parent.manage_outcome
            async def log(self, user, assistant, cid):
                parent.logged.append((user, assistant, cid))

        class Hass:
            def async_create_background_task(self, task, name):
                parent.tasks.append(asyncio.create_task(task))

        class Agent:
            def __init__(self):
                self.entry = SimpleNamespace(data={
                    "upstream": "conversation.original", "url": "http://fake",
                    "token": "synthetic"})
                self.entity_id = "conversation.nabu_recall_memoria"
                self.hass = Hass()
            async def _log(self, bridge, user, assistant, cid):
                await bridge.log(user, assistant, cid)

        cls = next(node for node in TREE.body
                   if isinstance(node, ast.ClassDef) and node.name == "RecallAgent")
        method = next(node for node in cls.body
                      if isinstance(node, ast.AsyncFunctionDef)
                      and node.name == "async_process")
        namespace = {
            "_replace_content": __import__("dataclasses").replace,
            "is_dataclass": __import__("dataclasses").is_dataclass,
            "contextmanager": __import__("contextlib").contextmanager,
            "calendar_user_text": calendar_user_text,
            "calendar_turn": calendar_turn,
            "direct_agenda": __import__("unittest.mock", fromlist=["AsyncMock"]).AsyncMock(return_value=None),
            "re": re, "Bridge": FakeBridge, "json": __import__("json"),
            "timer_control_request": import_module(package.__name__ + ".proactive_intent").timer_control_request,
            "async_get_clientsession": lambda hass: None,
            "conversation": FakeConversation(),
            "calendar_action": __import__("test_calendar_routing").get_agent_calendar_action(),
            "extract_precise": extract_precise,
            "extract_current_preference": extract_current_preference,
            "compose_instructions": compose_instructions,
            "extract_spoken_answer": extract_spoken_answer,
            "_LOGGER": SimpleNamespace(warning=lambda *args: None, info=lambda *args: None),
            "perf_counter": __import__("time").perf_counter,
            "calendar_read_question": calendar_read_question,
            "fresh_calendar_result": fresh_calendar_result,
            "has_write": has_write,
            "calendar_tool_scope": calendar_tool_scope,
            "fresh_timer_result": fresh_timer_result,
            "is_timer_tool": is_timer_tool,
            "suppress_nested_text": nullcontext,
            "_passthrough": nullcontext,
        }
        turn = next(node for node in cls.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "_process_turn")
        record = next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == "record_direct_reply")
        helpers = [node for node in TREE.body if isinstance(node, ast.FunctionDef)
                   and node.name in ("remember_invalidated_facts", "scoped_memory_history", "history_candidates", "memory_command_kind")]
        exec(compile(ast.Module(body=[record, *helpers, method, turn], type_ignores=[]),
                     str(SOURCE), "exec"), namespace)
        Agent._process_turn = namespace["_process_turn"]
        self.agent = Agent()
        self.process = namespace["async_process"]
        ha = ModuleType("homeassistant")
        helpers = ModuleType("homeassistant.helpers")
        helpers.intent = SimpleNamespace(IntentResponse=IntentResponse)
        chat_module = ModuleType("homeassistant.components.conversation.chat_log")
        chat_module.current_chat_log = self.chat_context
        chat_module.AssistantContent = lambda **kw: SimpleNamespace(role="assistant", **kw)
        self.patch = patch.dict(sys.modules, {
            "homeassistant": ha, "homeassistant.helpers": helpers,
            "homeassistant.components.conversation.chat_log": chat_module})
        self.patch.start()

    async def asyncTearDown(self):
        import asyncio
        if self.tasks:
            await asyncio.gather(*self.tasks)
        self.patch.stop()

    async def ask(self, text):
        user = SimpleNamespace(
            text=text, agent_id="conversation.nabu_recall_memoria",
            conversation_id="same-conversation", context=None,
            language="hu-HU", device_id=None, satellite_id=None,
            extra_system_prompt=None)
        result = await self.process(self.agent, user)
        self.assertIsNone(self.calendar_user_text.get())
        self.assertIsNone(self.calendar_turn.get())
        return result

    async def test_compound_exact_answer_only_once_no_upstream(self):
        result = await self.ask("Mi apa TAJ száma és személyi igazolvány száma?")
        self.assertEqual(self.calls, [])
        reply = extract_spoken_answer(result)
        self.assertIn("1, 2, 3", reply)
        self.assertIn("111222AB", reply)
        self.assertEqual(reply.count("TAJ-száma"), 1)
        self.assertEqual(reply.count("igazolvány száma"), 1)
        self.assertEqual(result.conversation_id, "same-conversation")

    async def test_open_question_unchanged_no_result_mutation(self):
        question = "Mi apa TAJ száma és mit tudsz róla?"
        result = await self.ask(question)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0]["text"], question)
        self.assertEqual(extract_spoken_answer(result),
                         "Az eredeti asszisztens válasza.")

    async def test_timer_delete_not_memory_mutation(self):
        self.active_chat()
        await self.ask("Töröld az időzítőt!")
        self.assertEqual(self.managed, [])
        self.assertEqual(self.calls[-1]["text"], "Töröld az időzítőt!")

    async def test_device_control_and_memory_commands_untouched(self):
        result = await self.ask("Kapcsold fel a nappali lámpát!")
        self.assertEqual(len(self.calls), 1)
        self.assertIn("Kapcsold", self.calls[0]["text"])
        self.calls.clear()
        result = await self.ask("Jegyezd meg ezt a próbaadatot!")
        self.assertEqual(len(self.calls), 0)
        self.assertEqual(extract_spoken_answer(result), "Rendben.")

    async def test_repo_owned_instruction_is_passed_to_upstream(self):
        result = await self.ask("Kapcsold fel a nappali lámpát!")
        self.assertEqual(len(self.calls), 1)
        prompt = self.calls[0]["extra_system_prompt"]
        self.assertIn("REPOSITORY-MANAGED RULES", prompt)
        self.assertIn("Durable memories are the authoritative", prompt)

    async def test_current_preference_does_not_ask_stale_upstream(self):
        self.context = ("CURRENT CONFIRMED DURABLE FACTS ONLY. Historical "
                        "conversation text is not evidence of current preferences.\\n"
                        "Fact: Bodor Zalán kedvenc gyümölcse a mangó.")
        result = await self.ask("Mi Bodor Zalán kedvenc gyümölcse?")
        self.assertIn("mangó", extract_spoken_answer(result))
        self.assertEqual(self.calls, [])

    async def test_bridge_error_preserves_original_agent(self):
        self.bridge_failure = True
        result = await self.ask("Mi apa TAJ száma?")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(extract_spoken_answer(result),
                         "Az eredeti asszisztens válasza.")

    async def test_explicit_calendar_requires_fresh_result(self):
        class Chat:
            content = []
            llm_api = None
            async def async_provide_llm_data(self): pass
        chat = Chat()
        self.chat_context.set(chat)
        result = await self.ask("Mikor lesz a következő körmös?")
        self.assertIn("nem kaptam ellenőrzött", extract_spoken_answer(result))
        self.fresh = True
        result = await self.ask("Mikor lesz a következő körmös?")
        self.assertEqual(extract_spoken_answer(result), "Az eredeti asszisztens válasza.")
        self.fresh = False
        result = await self.ask("Mikor lesz a következő körmös?")
        self.assertIn("nem kaptam ellenőrzött", extract_spoken_answer(result))
        self.assertEqual(len(self.calls),3)

    async def test_holnapi_delete_never_reaches_memory_bridge(self):
        await self.ask("Töröld a holnapi próba eseményt!")
        self.assertEqual(self.managed, [])
        self.assertEqual(len(self.calls), 1)
        self.calls.clear()
        await self.ask("Töröld a holnapi eseményről szóló emléket!")
        self.assertEqual(len(self.managed), 1)
        self.assertEqual(self.calls, [])


    async def test_hu_embedded_negated_and_other_domain_commands_never_call_manage(self):
        for phrase in (
            "Mit mondtam arról, hogy töröld a próbaemléket?",
            "Nem kértem, hogy módosítsd a kávéról szóló emléket!",
            "Ne töröld a kalapácsról szóló emléket!",
            "Ne jegyezd meg ezt!",
            "Töröld a „Jegyezd meg” nevű eseményt a naptárból!",
            "Módosítsd a nappali lámpa fényerejét ötven százalékra!",
            "Töröld a konyhai időzítőt!",
        ):
            with self.subTest(phrase=phrase):
                self.calls.clear()
                self.active_chat()
                await self.ask(phrase)
                self.assertEqual(self.managed, [])
                self.assertEqual([call["text"] for call in self.calls], [phrase])

    async def test_hu_explicit_memory_about_other_domain_reaches_manage_once(self):
        for phrase in (
            "Jegyezd meg, hogy a könyv címe „Töröld a múltat”!",
            "Töröld a holnapi emlékeztetőről szóló emléket!",
            "Töröld a memóriából a régi időzítőről szóló adatot!",
        ):
            with self.subTest(phrase=phrase):
                self.managed.clear()
                self.calls.clear()
                await self.ask(phrase)
                self.assertEqual(self.managed,[phrase])
                self.assertEqual(self.calls,[])

    async def test_memory_audit_title_reaches_calendar_not_manage(self):
        phrase="Töröld a naptárból a holnapi Memória audit próba eseményt!"
        await self.ask(phrase)
        self.assertEqual(self.managed, [])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0]["text"], phrase)

    async def test_explicit_memory_object_not_calendar(self):
        phrase="Töröld a naptárban szereplő eseményről szóló emléket!"
        await self.ask(phrase)
        self.assertEqual(self.managed, [phrase])
        self.assertEqual(self.calls, [])


    def active_chat(self):
        class Chat:
            llm_api = None
            def __init__(self):
                self.content = [SimpleNamespace(role="system", content="system")]
                self.published = []
            def async_add_assistant_content_without_tools(self, item):
                self.content.append(item)
                self.published.append(item.content)
            async def async_provide_llm_data(self):
                pass
        chat = Chat()
        self.chat_context.set(chat)
        return chat

    async def test_memory_mutations_are_visible_to_next_upstream_turn(self):
        chat = self.active_chat()
        old = SimpleNamespace(role="assistant", content="A kulcs a garázsban van.")
        chat.content.append(old)
        for phrase, reply in (
            ("Javítsd ki: a kulcs a kamrában van!", "A kulcs helyét kamrára módosítottam."),
            ("Töröld a kulcs emlékét!", "A kulcs emlékét töröltem."),
        ):
            chat.content.append(SimpleNamespace(role="user", content=phrase))
            self.manage_outcome = {"status":"confirmed", "message":reply}
            result = await self.ask(phrase)
            self.assertEqual(extract_spoken_answer(result), reply)
            self.assertEqual(chat.content[-1].content, reply)
        await self.ask("Hol van a kulcs?")
        self.assertIn(old, self.upstream_history[-1])
        self.assertEqual(self.upstream_history[-1][-1].content, "A kulcs emlékét töröltem.")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(len(self.managed), 2)

    async def test_failed_management_records_actual_failure(self):
        chat = self.active_chat()
        self.manage_outcome = {"status":"error", "message":"Nem sikerült ellenőrizni."}
        result = await self.ask("Töröld a kulcs emlékét!")
        self.assertEqual(chat.content[-1].content, extract_spoken_answer(result))
        self.assertEqual(chat.content[-1].content, "Nem sikerült ellenőrizni.")
        self.assertFalse(self.calls)

    async def test_direct_preference_is_visible_without_upstream_call(self):
        chat = self.active_chat()
        self.context = "CURRENT CONFIRMED DURABLE FACTS ONLY.\nFact: Bodor Zalán kedvenc gyümölcse a mangó."
        result = await self.ask("Mi Bodor Zalán kedvenc gyümölcse?")
        self.assertEqual(chat.content[-1].content, extract_spoken_answer(result))
        self.assertIn("mangó", chat.content[-1].content)
        self.assertFalse(self.calls)


    async def test_verified_effects_not_published_and_current_context_retained(self):
        chat = self.active_chat()
        effects = [{"action":"update", "before":"A kulcs a garázsban van.", "after":"A kulcs a kamrában van."}]
        self.manage_outcome = {"status":"confirmed", "message":"Módosítottam.", "effects":effects}
        result = await self.ask("Javítsd ki: a kulcs a kamrában van!")
        self.assertEqual(extract_spoken_answer(result), "Módosítottam.")
        self.assertEqual(chat.content[-1].content, "Módosítottam.")
        self.assertEqual(chat.published, ["Módosítottam."])
        self.context = "Fact: A kulcs a kamrában van."
        await self.ask("Hol van a kulcs?")
        self.assertEqual(self.upstream_history[-1][-1].content, "Módosítottam.")
        self.assertIn(self.context, self.calls[0]["extra_system_prompt"])
        self.assertNotIn("A kulcs a garázsban van.", self.calls[0]["extra_system_prompt"])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.logged[0][1], "Módosítottam.")

    async def test_unconfirmed_effects_do_not_enter_context(self):
        chat = self.active_chat()
        self.manage_outcome = {"status":"error", "message":"Nem sikerült.", "effects":[{"action":"delete","before":"synthetic"}]}
        await self.ask("Töröld a kulcs emlékét!")
        self.assertEqual(chat.content[-1].content, "Nem sikerült.")


    async def test_mixed_memory_live_queries_preserve_both_requests(self):
        # Actual wrapper routing; the upstream model and HA services are mocked.
        self.context = "Fact: A próbakulcs a kamrában van."
        memory_questions = (
            "Hol van a próbakulcs",
            "Milyen multiméterem van",
            "Hogyan iszom a kávémat",
            "Mi a kedvenc italom",
            "Milyen színű a próbadoboz",
        )
        live_questions = (
            "mi van holnap a naptárban?",
            "mi van ma a naptárban?",
            "milyen események lesznek a hétvégén?",
            "hány fok van a garázsban?",
            "mennyi a nappali hőmérséklete?",
            "kapcsold fel a dolgozószobai lámpát!",
        )
        for first in memory_questions:
            for second in live_questions:
                phrase = first + ", és " + second
                with self.subTest(phrase=phrase):
                    self.active_chat()
                    self.calls.clear()
                    self.managed.clear()
                    self.fresh = True
                    await self.ask(phrase)
                    self.assertEqual(self.managed, [])
                    self.assertEqual(len(self.calls), 1)
                    self.assertEqual(self.calls[0]["text"], phrase)
                    self.assertIn(self.context,self.calls[0]["extra_system_prompt"])
                    self.assertEqual(self.calls[0]["conversation_id"],"same-conversation")



    async def test_r33_object_first_correction_reaches_bridge_not_upstream(self):
        phrase="A próbamérőm helyét javítsd ki, most a kamrában van!"
        self.manage_outcome={"status":"confirmed","message":"A próbamérő helyét kamrára módosítottam."}
        result=await self.ask(phrase)
        self.assertEqual(self.managed,[phrase])
        self.assertEqual(self.calls,[])
        self.assertEqual(extract_spoken_answer(result),self.manage_outcome["message"])

    async def test_r33_timer_does_not_expose_delayed_command_tool(self):
        chat=self.active_chat()
        original=[SimpleNamespace(name=name) for name in
                  ("intent__schedule_command","intent__HassStartTimer","intent__HassTimerStatus",
                   "intent__HassCancelTimer","nabu_recall__calendar_query","calendar__get_events")]
        seen=[]
        # The existing fake upstream calls provide, then returns. Capture
        # the scoped list from the API setter when the wrapper filters it.
        class API:
            def __init__(self):
                self._tools=original
            @property
            def tools(self):
                return self._tools
            @tools.setter
            def tools(self,value):
                seen.append([t.name for t in value])
                self._tools=value
        async def provide(*args,**kwargs):
            chat.llm_api=API()
        chat.async_provide_llm_data=provide
        await self.ask("Indíts egy ötperces időzítőt!")
        self.assertTrue(any("intent__HassStartTimer" in names and "intent__schedule_command" not in names for names in seen),seen)
        self.assertIs(chat.llm_api.tools,original)
        seen.clear()
        await self.ask("Öt perc múlva kapcsold le a konyhai lámpát!")
        self.assertTrue(seen)
        self.assertTrue(all("intent__schedule_command" in names for names in seen))

    async def test_r33_timer_without_native_tools_or_fresh_result_never_claims_success(self):
        chat=self.active_chat()
        for names, result_name, error, expected in (
                (["intent__schedule_command"],None,False,"Ezen a felületen"),
                (["intent__HassTimerStatus"],None,False,"nem igazolt"),
                (["intent__HassTimerStatus"],"intent__HassTimerStatus",True,"nem igazolt"),
                (["intent__HassTimerStatus"],"intent__HassTimerStatus",False,"Az eredeti asszisztens válasza.")):
            with self.subTest(names=names,result_name=result_name,error=error):
                # An earlier successful timer result cannot verify this turn.
                chat.content.append(SimpleNamespace(role="tool_result",tool_name="intent__HassTimerStatus",
                    result=SimpleNamespace(error=False)))
                async def provide(*args,**kwargs):
                    chat.llm_api=SimpleNamespace(tools=[SimpleNamespace(name=name) for name in names])
                    if result_name:
                        chat.content.append(SimpleNamespace(role="tool_result",tool_name=result_name,
                            result=SimpleNamespace(error=error)))
                chat.async_provide_llm_data=provide
                result=await self.ask("Mennyi idő van még az időzítőn?")
                self.assertIn(expected,extract_spoken_answer(result))
        self.assertEqual(self.managed,[])
        self.assertEqual(self.recalled,[])

    async def test_r33_timer_without_scoped_chat_never_calls_unfiltered_upstream(self):
        result=await self.ask("Szólj öt perc múlva!")
        self.assertEqual(self.calls,[])
        self.assertIn("nem érhető el",extract_spoken_answer(result))

    async def test_hu_native_and_mixed_route_corpus(self):
        import json
        cases=json.loads((SOURCE.parents[2]/"qa/hungarian_native_mixed.json").read_text(encoding="utf-8"))["cases"]
        self.context="Fact: A próbakulcs a kamrában van."
        for case in cases:
            with self.subTest(id=case["id"], text=case["text"]):
                self.calls.clear()
                self.managed.clear()
                self.recalled.clear()
                if case["kind"]=="timer":
                    self.active_chat()
                else:
                    self.chat_context.set(None)
                await self.ask(case["text"])
                if case["kind"]=="memory":
                    self.assertEqual(self.managed,[case["text"]])
                    self.assertFalse(self.calls)
                    continue
                self.assertEqual(self.managed,[])
                self.assertEqual([c["text"] for c in self.calls],[case["text"]])
                if case["kind"]=="timer":
                    self.assertEqual(self.recalled,[])
                elif case["kind"]=="mixed":
                    self.assertEqual(self.recalled,[case["text"]])
                    self.assertIn(self.context,self.calls[0]["extra_system_prompt"])

    async def test_hu_exact_fact_shortcut_preserves_unrelated_native_or_memory_request(self):
        for phrase in (
            "Mi Apa születési dátuma, illetve hol van a próbakulcs?",
            "Mi Apa születési dátuma, valamint mennyi a garázs hőmérséklete?",
            "Mi Apa születési dátuma? Indíts egy ötperces időzítőt!",
            "Mi Apa születési dátuma, aztán indíts egy időzítőt!",
            "Mi Apa születési dátuma; oltsd le a nappali lámpáját!",
        ):
            with self.subTest(phrase=phrase):
                self.calls.clear()
                await self.ask(phrase)
                self.assertEqual([c["text"] for c in self.calls],[phrase])

    async def test_deleted_internal_fact_never_copied_to_public_history(self):
        chat = self.active_chat()
        self.manage_outcome = {"status":"confirmed", "message":"Töröltem.",
                               "effects":[{"action":"delete","before":"synthetic-private-old-value","after":None}]}
        result = await self.ask("Töröld a próbaadatot!")
        self.assertEqual(extract_spoken_answer(result),"Töröltem.")
        self.assertEqual(chat.published,["Töröltem."])
        self.assertEqual(chat.content[-1].content,"Töröltem.")
        self.assertEqual(self.logged[0][1],"Töröltem.")
        self.assertEqual(self.calls,[])


    async def test_authoritative_read_masks_only_verified_obsolete_text_temporarily(self):
        from dataclasses import dataclass
        @dataclass(frozen=True)
        class Message:
            role: str
            content: str
        chat = self.active_chat()
        stale = Message("assistant", "A kulcs a garázsban van. A kávé egy cukorral jó.")
        other = Message("assistant", "A lámpa fel van kapcsolva.")
        chat.content.extend([stale, other])
        self.manage_outcome = {"status":"confirmed", "message":"Módosítottam.",
            "effects":[{"action":"update","before":"A kulcs a garázsban van.","after":"A kulcs a kamrában van."}]}
        await self.ask("Javítsd ki: a kulcs a kamrában van!")
        question = Message("user", "Hol van a kulcs?")
        chat.content.append(question)
        self.context = "CURRENT OWNERSHIP LOOKUP.\nFact: A kulcs a kamrában van."
        await self.ask(question.content)
        seen = self.upstream_history[-1]
        self.assertNotIn("garázsban", seen[1].content)
        self.assertIn("A kávé egy cukorral jó.", seen[1].content)
        self.assertIs(seen[2], other)
        self.assertIs(seen[-1], question)
        self.assertIs(chat.content[1], stale)
        self.assertEqual(len(self.calls),1)
        self.context = "Previous conversation: A kulcs a garázsban van."
        await self.ask("Hol volt régen a kulcs?")
        self.assertIs(self.upstream_history[-1][1],stale)


    async def test_semantic_mask_uses_only_original_assistant_snapshot(self):
        from dataclasses import dataclass
        @dataclass(frozen=True)
        class Message:
            role: str
            content: str
        chat = self.active_chat()
        old_user = Message("user", "Mi volt a kulcs régi helye?")
        stale = Message("assistant", "A garázsban keresd.")
        other = Message("assistant", "A lámpa fel van kapcsolva.")
        current = Message("user", "Hol keressem most a kulcsot?")
        chat.content.extend([old_user, stale, other, current])
        self.context = "Fact: A kulcs a kamrában van."
        self.mask_ids = [1, 2, 4, 99, True, "3"]
        await self.ask(current.content)
        seen = self.upstream_history[-1]
        self.assertIs(seen[1], old_user)
        self.assertNotIn("garázsban", seen[2].content)
        self.assertIs(seen[3], other)
        self.assertIs(seen[4], current)
        self.assertIs(chat.content[2], stale)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual([x["id"] for x in self.history_candidates], [1,2,3])


    async def test_history_answer_is_not_current_ownership_evidence(self):
        from dataclasses import dataclass
        @dataclass(frozen=True)
        class Message:
            role: str
            content: str
        chat = self.active_chat()
        old = Message("assistant", "Korábban a Brymen és Fluke műszerekről beszéltünk.")
        chat._nabu_historical_answers = (old,)
        unrelated = Message("assistant", "A lámpa világít.")
        user = Message("user", "Milyen műszereim vannak jelenleg?")
        chat.content.extend([old, unrelated, user])
        self.context = "CURRENT OWNERSHIP LOOKUP. No current fact."
        await self.ask(user.content)
        seen = self.upstream_history[-1]
        self.assertNotIn("Brymen", seen[1].content)
        self.assertIs(seen[2], unrelated)
        self.assertIs(seen[3], user)
        self.assertIs(chat.content[1], old)
        self.assertEqual(len(self.calls), 1)
        self.active_chat()
        self.assertFalse(hasattr(self.chat_context.get(), "_nabu_historical_answers"))
