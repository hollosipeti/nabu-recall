"""Offline regression tests for HA IntentResponse structure; no HA imports."""
import ast
from pathlib import Path
from time import monotonic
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
        from repo_instructions import compose_instructions
        from calendar_guard import calendar_tool_scope, unverified_calendar_read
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
        self.mutation = import_module(package.__name__ + '.calendar_mutation')
        self.calendar_turn = calendar_turn
        self.calendar_user_text = calendar_user_text
        self.chat_context = ContextVar('test_chat', default=None)
        self.fresh = False
        self.calendar_read_failed = False
        self.series_prompt = None
        self.undeliverable = False
        self.upstream_answer = "Az eredeti asszisztens válasza."
        self.manage_outcome = {"status": "confirmed", "message": "Rendben."}
        self.upstream_history = []
        self.history_candidates = []
        self.mask_ids = []
        self.lookups = []
        self.request_lookup = False
        self.native_tool = None
        self.dispositions = []
        self.read_results = []
        self.private = True
        from memory_tool import MemoryRead, active_read, native_only

        self.calls = []
        self.managed = []
        self.logged = []
        self.tasks = []
        self.context = (
            "Fact: Apa (Peti) születési dátuma 1980. január 2., "
            "TAJ száma 123456789.\n"
            "Fact: Apa személyi igazolvány száma: 111222AB.\n"
        )
        self.bridge_fail = False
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
                if parent.choice:
                    read = active_read(parent.agent.entry)
                    try:
                        await read.execute("nabu_recall__" + parent.choice, parent.tool_arguments)
                    except ValueError:
                        pass
                elif parent.request_lookup:
                    read = active_read(parent.agent.entry)
                    parent.assertIsNotNone(read)
                    parent.read_results.append(await read.lookup())
                chat = parent.chat_context.get()
                if chat is not None:
                    parent.upstream_history.append(list(chat.content))
                    await chat.async_provide_llm_data()
                    if parent.native_tool:
                        chat.content.append(SimpleNamespace(role="tool_result", tool_name=parent.native_tool))
                    if parent.fresh or parent.calendar_read_failed:
                        chat.content.append(SimpleNamespace(role="tool_result",
                            tool_name="nabu_recall__calendar_query",
                            result=SimpleNamespace(error=parent.calendar_read_failed)))
                r = IntentResponse()
                if parent.series_prompt is not None:
                    try:
                        parent.mutation.require_series_delete_confirmation(hass,"cal",
                            {"id":"master","etag":"v1","summary":"Test","iCalUID":"uid"},"calendar.test")
                    except ValueError as exc:
                        if isinstance(parent.series_prompt, str):
                            r.async_set_speech(parent.series_prompt)
                        else:
                            r.async_set_speech(str(exc) if parent.series_prompt else "Töröltem.")
                else:
                    r.async_set_speech(parent.upstream_answer)
                if chat is not None and (parent.series_prompt is not None or not parent.choice):
                    from dataclasses import dataclass
                    @dataclass(frozen=True)
                    class AssistantMessage:
                        role: str
                        content: str
                    chat.content.append(AssistantMessage("assistant", r.speech["plain"]["speech"]))
                if parent.undeliverable:
                    def failed_delivery(value):
                        raise RuntimeError("simulated delivery failure")
                    r.async_set_speech = failed_delivery
                return Result(r, kwargs["conversation_id"])

        class FakeBridge:
            def __init__(self, *args):
                pass
            async def recall(self, text, active_history=None):
                parent.lookups.append(text)
                parent.history_candidates = active_history or []
                self.obsolete_history_ids = parent.mask_ids
                if parent.bridge_fail:
                    raise ConnectionError("simulated outage")
                return parent.context
            async def manage(self, utterance, conversation_id, intent=None):
                parent.managed.append(utterance)
                return parent.manage_outcome
            async def log(self, user, assistant, cid, *, native_only=False, memory_action=None):
                parent.dispositions.append(native_only)
                parent.logged.append((user, assistant, cid))

        class Hass:
            def __init__(self):
                self.data = {}
            def async_create_background_task(self, task, name):
                parent.tasks.append(asyncio.create_task(task))

        class Agent:
            def __init__(self):
                self.entry = SimpleNamespace(data={
                    "upstream": "conversation.original", "url": "http://fake",
                    "token": "synthetic"})
                self.entity_id = "conversation.nabu_recall_memoria"
                self.hass = Hass()


        cls = next(node for node in TREE.body
                   if isinstance(node, ast.ClassDef) and node.name == "RecallAgent")
        method = next(node for node in cls.body
                      if isinstance(node, ast.AsyncFunctionDef)
                      and node.name == "async_process")
        namespace = {
            "__name__": package.__name__ + ".routing_fixture",
            "__package__": package.__name__,
            "MemoryRead": MemoryRead, "native_only": native_only,
            "assist_upstream": lambda hass, upstream: parent.private,
            "_replace_content": __import__("dataclasses").replace,
            "is_dataclass": __import__("dataclasses").is_dataclass,
            "contextmanager": __import__("contextlib").contextmanager,
            "calendar_user_text": calendar_user_text,
            "calendar_turn": calendar_turn,
            "RequestTrace": import_module(package.__name__ + ".request_trace").RequestTrace,
            "discard_series_delete_confirmation": self.mutation.discard_series_delete_confirmation,
            "confirm_series_delete": __import__("unittest.mock", fromlist=["AsyncMock"]).AsyncMock(return_value={"title":"Test","ha_sync_confirmed":True}),
            "direct_agenda": __import__("unittest.mock", fromlist=["AsyncMock"]).AsyncMock(return_value=None),
            "re": re, "Bridge": FakeBridge, "json": __import__("json"),
            "async_get_clientsession": lambda hass: None,
            "conversation": FakeConversation(),
            "compose_instructions": compose_instructions,
            "extract_spoken_answer": extract_spoken_answer,
            "_LOGGER": SimpleNamespace(warning=lambda *args: None),
            "calendar_tool_scope": calendar_tool_scope,
            "monotonic": monotonic,
            "unverified_calendar_read": unverified_calendar_read,
            "suppress_nested_text": nullcontext,
            "_passthrough": nullcontext,
        }
        engine_source = SOURCE.with_name("calendar_engine.py")
        engine = ast.parse(engine_source.read_text(encoding="utf-8"))
        resolve = next(node for node in engine.body if isinstance(node, ast.AsyncFunctionDef)
                       and node.name == "resolve_series_reply")
        exec(compile(ast.Module(body=[resolve], type_ignores=[]), str(engine_source), "exec"), namespace)
        turn = next(node for node in cls.body if isinstance(node, ast.AsyncFunctionDef) and node.name == "_process_turn")
        record = next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == "record_direct_reply")
        helpers = [node for node in TREE.body if isinstance(node, ast.FunctionDef)
                   and node.name in ("remember_invalidated_facts", "scoped_memory_history", "history_candidates")]
        log = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_log")
        exec(compile(ast.Module(body=[record, *helpers, method, turn, log], type_ignores=[]),
                     str(SOURCE), "exec"), namespace)
        Agent._log = namespace["_log"]
        Agent._process_turn = namespace["_process_turn"]
        self.agent = Agent()
        self.confirm_series_delete = namespace["confirm_series_delete"]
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

    async def ask(self, text, choice=None, *, decision=None):
        self.choice = choice
        self.tool_arguments = {"decision": decision} if decision is not None else None
        user = SimpleNamespace(
            text=text, agent_id="conversation.nabu_recall_memoria",
            conversation_id="same-conversation", context=None,
            language="hu-HU", device_id=None, satellite_id=None,
            extra_system_prompt=None)
        result = await self.process(self.agent, user)
        self.assertIsNone(self.calendar_user_text.get())
        self.assertIsNone(self.calendar_turn.get())
        return result

    async def test_memory_conflict_keeps_assist_listening_without_learning(self):
        question = "Az új érték váltja fel a régit?"
        self.manage_outcome = {"status": "clarification_required", "message": question}
        result = await self.ask("Jegyezd meg az új címet!", "memory_manage")
        self.assertTrue(result.continue_conversation)
        self.assertEqual(extract_spoken_answer(result), question)
        self.assertTrue(self.dispositions[-1])

    def seed_series_confirmation(self):
        token=self.calendar_turn.set({"conversation_id":"same-conversation","device_id":None,"user_id":None})
        try:
            with self.assertRaisesRegex(ValueError,"Igen vagy nem"):
                self.mutation.require_series_delete_confirmation(self.agent.hass,"cal",
                    {"id":"master","etag":"v1","summary":"Test","iCalUID":"uid"},"calendar.test")
        finally:
            self.calendar_turn.reset(token)

    async def test_series_prompt_requests_followup_and_only_delivered_prompt_is_valid(self):
        self.series_prompt=True
        result=await self.ask("Töröld a teljes Test eseménysorozatot!")
        self.assertIn("Igen vagy nem",extract_spoken_answer(result))
        self.assertTrue(result.continue_conversation)
        self.series_prompt=None
        await self.ask("Igen!", "series_reply", decision="confirm")
        self.confirm_series_delete.assert_awaited_once()
        self.confirm_series_delete.reset_mock()
        # A backend-prepared question replaces even a false success claim.
        self.series_prompt=False
        result=await self.ask("Töröld a teljes Test eseménysorozatot!")
        self.assertIn("Igen vagy nem",extract_spoken_answer(result))
        self.assertTrue(result.continue_conversation)
        self.series_prompt=None
        await self.ask("Nem!", "series_reply", decision="cancel")
        self.confirm_series_delete.assert_not_awaited()
        # If publishing the verified question fails, never arm a later yes.
        self.series_prompt=True
        self.undeliverable=True
        with self.assertRaisesRegex(RuntimeError,"delivery failure"):
            await self.ask("Töröld a teljes Test eseménysorozatot!")
        self.undeliverable=False
        self.series_prompt=None
        await self.ask("Igen!", "series_reply", decision="confirm")
        self.confirm_series_delete.assert_not_awaited()

    async def test_series_paraphrased_confirmation_cannot_lose_pending_state(self):
        # The live assistant surrounded the backend's title with quotes.
        self.series_prompt="Biztosan töröljem a teljes „Test” eseménysorozatot? Igen vagy nem?"
        result=await self.ask("Töröld a naptáramból a teljes Test eseménysorozatot!")
        self.assertEqual(extract_spoken_answer(result),"Biztosan töröljem a teljes Test eseménysorozatot? Igen vagy nem?")
        self.assertTrue(result.continue_conversation)
        self.series_prompt=None
        result=await self.ask("Nem vagyok benne biztos.", "series_reply", decision="uncertain")
        self.assertEqual(extract_spoken_answer(result),"Biztosan töröljem a teljes Test eseménysorozatot? Igen vagy nem?")
        self.assertTrue(result.continue_conversation)
        self.confirm_series_delete.assert_not_awaited()
        self.assertEqual(len(self.calls),2)
        result=await self.ask("Nem, ne töröld!", "series_reply", decision="cancel")
        self.assertIn("nem törlöm",extract_spoken_answer(result))
        self.confirm_series_delete.assert_not_awaited()
        self.assertEqual(len(self.calls),3)

    async def test_prepared_confirmation_corrects_chat_history_and_transcript(self):
        chat=self.active_chat()
        deltas=[]
        chat.delta_listener=lambda log, delta: deltas.append(delta)
        self.series_prompt="Biztosan töröljem a teljes „Test” eseménysorozatot? Igen vagy nem?"
        question="Töröld a teljes Test eseménysorozatot!"
        result=await self.ask(question)
        canonical="Biztosan töröljem a teljes Test eseménysorozatot? Igen vagy nem?"
        self.assertEqual(extract_spoken_answer(result),canonical)
        self.assertEqual(chat.content[-1].content,canonical)
        self.assertEqual(deltas[-1]["content"],canonical)
        self.assertTrue(result.continue_conversation)
        import asyncio
        await asyncio.gather(*self.tasks)
        self.assertEqual(self.logged[-1][1],canonical)

    async def test_model_only_confirmation_never_arms_backend_delete(self):
        self.upstream_answer="Biztosan töröljem a teljes Test eseménysorozatot? Igen vagy nem?"
        await self.ask("Töröld a teljes Test eseménysorozatot!")
        self.assertFalse(self.agent.hass.data.get("nabu_recall_series_confirmation"))
        self.upstream_answer="Nincs igazolt törlés."
        await self.ask("Igen!", "series_reply", decision="confirm")
        self.confirm_series_delete.assert_not_awaited()
        self.assertEqual(len(self.calls),2)

    async def test_series_yes_uses_agent_and_bypasses_memory(self):
        self.seed_series_confirmation()
        result=await self.ask("Igen!", "series_reply", decision="confirm")
        self.assertIn("Töröltem a teljes Test",extract_spoken_answer(result))
        self.confirm_series_delete.assert_awaited_once()
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.managed,[])
        await self.ask("Igen!", "series_reply", decision="confirm")
        self.confirm_series_delete.assert_awaited_once()
        self.assertEqual(len(self.calls),2)

    async def test_series_no_cancels_and_unknown_reply_prompts_again(self):
        self.seed_series_confirmation()
        result=await self.ask("Nem!", "series_reply", decision="cancel")
        self.assertIn("nem törlöm",extract_spoken_answer(result))
        self.assertEqual(len(self.calls),1)
        self.confirm_series_delete.assert_not_awaited()
        self.seed_series_confirmation()
        for text in ("Még nem döntöttem el.", "Igen, ha senki sem használja.", "Talán!"):
            result=await self.ask(text, "series_reply", decision="uncertain")
            self.assertEqual(extract_spoken_answer(result),"Biztosan töröljem a teljes Test eseménysorozatot? Igen vagy nem?")
            self.assertTrue(result.continue_conversation)
            self.confirm_series_delete.assert_not_awaited()
            self.assertEqual(self.calls[-1]["text"], text)
            self.assertEqual(self.managed,[])
        result=await self.ask("Igen!", "series_reply", decision="confirm")
        self.assertIn("Töröltem a teljes Test",extract_spoken_answer(result))
        self.confirm_series_delete.assert_awaited_once()
        self.assertEqual(len(self.calls),5)
        self.seed_series_confirmation()
        await self.ask("Talán!", "series_reply", decision="uncertain")
        result=await self.ask("Nem!", "series_reply", decision="cancel")
        self.assertIn("nem törlöm",extract_spoken_answer(result))
        self.confirm_series_delete.assert_awaited_once()
        await self.ask("Milyen idő van?")
        self.assertEqual(len(self.calls),8)

    async def test_compound_exact_answer_only_once_after_lookup(self):
        self.request_lookup = True
        self.upstream_answer = "Apa TAJ-száma: 1, 2, 3, 4, 5, 6, 7, 8, 9. A személyi igazolvány száma: 111222AB."
        result = await self.ask("Mi apa TAJ száma és személyi igazolvány száma?")
        self.assertEqual(len(self.calls), 1)
        reply = extract_spoken_answer(result)
        self.assertEqual(reply, self.upstream_answer)
        self.assertEqual(self.read_results, [self.context])
        self.assertIn("speak its digits individually", self.calls[0]["extra_system_prompt"])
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

    async def test_agent_first_even_when_no_tool_selected(self):
        for text in ("Felejtsd el, hol tartom a csavarhúzómat!", "Mi apa TAJ száma?",
                     "Mi Bodor Zalán kedvenc gyümölcse?", "Mi lesz holnap a naptárban?",
                     "  Jegyezd meg, hogy kék, és oltsd le a fényt!  "):
            self.calls.clear()
            await self.ask(text)
            self.assertEqual([x["text"] for x in self.calls], [text])
            self.assertFalse(self.lookups or self.managed)
        self.seed_series_confirmation()
        await self.ask("Igen!")
        self.confirm_series_delete.assert_not_awaited()
        self.assertEqual(self.calls[-1]["text"], "Igen!")

    async def test_native_turns_have_no_preflight_memory_request(self):
        for text in ("Dim the pendant in atrium two", "Mekkora a páratartalom a télikertben?"):
            await self.ask(text)
            self.assertEqual(self.calls[-1]["text"], text)
        self.assertEqual(self.lookups, [])

    async def test_embedded_question_is_not_a_second_request(self):
        text = "Felejtsd el, hol tartom a csavarhúzómat!"
        await self.ask(text, "memory_manage")
        self.assertEqual(self.managed, [text])
        self.assertEqual(len(self.calls), 1)

    async def test_direct_and_indirect_memory_requests(self):
        for phrase in ("Where is my travel bag?", "What should I pack for my usual trip?"):
            self.request_lookup = True
            self.context = "Fact: Synthetic preference."
            await self.ask(phrase)
            self.assertEqual(self.lookups[-1], phrase)
            self.assertEqual(self.read_results[-1], self.context)
        self.assertEqual(len(self.lookups), 2)

    async def test_native_service_evidence_and_mixed_turn(self):
        self.active_chat()
        for tool, text in [("intent__HassTurnOff", "Darken the upper gallery"),
                           ("homeassistant__GetLiveContext", "Milyen meleg van az üvegházban?")]:
            self.native_tool = tool
            await self.ask(text)
            self.assertTrue(self.dispositions[-1])
        self.assertFalse(self.lookups)
        self.request_lookup = True
        await self.ask("How warm is it and where is my coat?")
        self.assertFalse(self.dispositions[-1])
        self.assertEqual(len(self.lookups), 1)

    async def test_missing_assist_permission_prevents_dispatch(self):
        self.private = False
        result = await self.ask("Where was my equipment?")
        self.assertIn("Assist-vezérlésre", extract_spoken_answer(result))
        self.assertFalse(self.calls)
        self.assertFalse(self.lookups)

    async def test_confirmed_edit_and_separate_request_share_full_input(self):
        self.manage_outcome["additional_request"] = True
        text = "Jegyezd meg, hogy kék, és mennyi az idő?"
        result = await self.ask(text, "memory_manage")
        self.assertEqual(self.managed, [text])
        self.assertEqual(self.calls[0]["text"], text)
        self.assertIn("Rendben.", extract_spoken_answer(result))
        self.assertEqual(len(self.logged), 1)

    async def test_device_control_and_memory_commands_untouched(self):
        result = await self.ask("Kapcsold fel a nappali lámpát!")
        self.assertEqual(len(self.calls), 1)
        self.assertIn("Kapcsold", self.calls[0]["text"])
        self.calls.clear()
        result = await self.ask("Jegyezd meg ezt a próbaadatot!", "memory_manage")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(extract_spoken_answer(result), "Rendben.")

    async def test_repo_owned_instruction_is_passed_to_upstream(self):
        result = await self.ask("Kapcsold fel a nappali lámpát!")
        self.assertEqual(len(self.calls), 1)
        prompt = self.calls[0]["extra_system_prompt"]
        self.assertIn("REPOSITORY-MANAGED RULES", prompt)
        self.assertIn("Durable memories are the authoritative", prompt)

    async def test_current_preference_guides_agent_without_rewriting_speech(self):
        self.context = ("CURRENT CONFIRMED DURABLE FACTS ONLY. Historical "
                        "conversation text is not evidence of current preferences.\\n"
                        "Fact: Bodor Zalán kedvenc gyümölcse a mangó.")
        self.request_lookup = True
        self.upstream_answer = "Bodor Zalán leginkább a mangót szereti."
        result = await self.ask("Mi Bodor Zalán kedvenc gyümölcse?")
        self.assertEqual(extract_spoken_answer(result), self.upstream_answer)
        self.assertEqual(self.read_results, [self.context])
        self.assertEqual(len(self.calls), 1)

    async def test_general_calendar_answer_survives_without_private_calendar_read(self):
        self.active_chat()
        self.upstream_answer = "A Gergely-naptár a Julián-naptár reformja."
        result = await self.ask("Mi a Gergely-naptár?")
        self.assertEqual(extract_spoken_answer(result), self.upstream_answer)
        self.assertEqual(self.logged[-1][1], self.upstream_answer)
        self.native_tool = "web_search_call"
        self.upstream_answer = "Az első reformot 1582-ben vezették be."
        result = await self.ask("Milyen naptárreformok voltak a történelemben?")
        self.assertEqual(extract_spoken_answer(result), self.upstream_answer)
        self.assertEqual(self.logged[-1][1], self.upstream_answer)

    async def test_birthday_gift_and_guest_answers_are_not_replaced_by_birth_date(self):
        self.request_lookup = True
        self.context = "Fact: Kis Anna születési dátuma: 1990. május 3."
        for question, reply in (
            ("Mit vegyek Kis Anna születésnapjára?", "Egy könyv jó ajándék lehet."),
            ("Ki jön Kis Anna szülinapjára?", "A vendéglistát nem ismerem."),
        ):
            with self.subTest(question=question):
                self.active_chat()
                self.upstream_answer = reply
                result = await self.ask(question)
                self.assertEqual(extract_spoken_answer(result), reply)
                self.assertEqual(self.logged[-1][1], reply)

    async def test_bridge_error_preserves_original_agent(self):
        self.bridge_fail = True
        self.request_lookup = True
        result = await self.ask("Mi apa TAJ száma?")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(extract_spoken_answer(result),
                         "Az eredeti asszisztens válasza.")

    async def test_selected_calendar_read_requires_fresh_result_from_current_turn(self):
        class Chat:
            content = []
            llm_api = None
            def async_add_assistant_content_without_tools(self, item): self.content.append(item)
            async def async_provide_llm_data(self): pass
        chat = Chat()
        self.chat_context.set(chat)
        result = await self.ask("Mikor lesz a következő körmös?")
        self.assertEqual(extract_spoken_answer(result), self.upstream_answer)
        self.calendar_read_failed = True
        result = await self.ask("És az utána levő?")
        self.assertIn("nem kaptam ellenőrzött", extract_spoken_answer(result))
        self.fresh = True
        self.calendar_read_failed = False
        result = await self.ask("Mikor lesz a következő körmös?")
        self.assertEqual(extract_spoken_answer(result), "Az eredeti asszisztens válasza.")
        self.fresh = False
        self.calendar_read_failed = True
        result = await self.ask("Mikor lesz a következő körmös?")
        self.assertIn("nem kaptam ellenőrzött", extract_spoken_answer(result))
        self.assertEqual(len(self.calls),4)

    async def test_holnapi_delete_never_reaches_memory_bridge(self):
        await self.ask("Töröld a holnapi próba eseményt!")
        self.assertEqual(self.managed, [])
        self.assertEqual(len(self.calls), 1)
        self.calls.clear()
        await self.ask("Töröld a holnapi eseményről szóló emléket!", "memory_manage")
        self.assertEqual(len(self.managed), 1)
        self.assertEqual(len(self.calls), 1)

    async def test_recurring_occurrence_delete_reaches_upstream_not_memory(self):
        for phrase in (
            "Töröld kizárólag a Nabu sorozatpróba január 20-i alkalmát!",
            "Töröld a Nabu sorozatpróba január 20-i alkalmát!",
            "Töröld a műhelypróba január 20-tól kezdődő alkalmait!",
        ):
            with self.subTest(phrase=phrase):
                self.calls.clear()
                await self.ask(phrase)
                self.assertEqual(self.managed, [])
                self.assertEqual(len(self.calls), 1)
                self.assertEqual(self.calls[0]["text"], phrase)

    async def test_memory_audit_title_reaches_calendar_not_manage(self):
        phrase="Töröld a naptárból a holnapi Memória audit próba eseményt!"
        await self.ask(phrase)
        self.assertEqual(self.managed, [])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0]["text"], phrase)

    async def test_explicit_memory_object_not_calendar(self):
        phrase="Töröld a naptárban szereplő eseményről szóló emléket!"
        await self.ask(phrase, "memory_manage")
        self.assertEqual(self.managed, [phrase])
        self.assertEqual(len(self.calls), 1)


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
            result = await self.ask(phrase, "memory_manage")
            self.assertEqual(extract_spoken_answer(result), reply)
            self.assertEqual(chat.content[-1].content, reply)
        await self.ask("Hol van a kulcs?")
        self.assertIn(old, self.upstream_history[-1])
        self.assertEqual(self.upstream_history[-1][-1].content, "A kulcs emlékét töröltem.")
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(len(self.managed), 2)

    async def test_failed_management_records_actual_failure(self):
        chat = self.active_chat()
        self.manage_outcome = {"status":"error", "message":"Nem sikerült ellenőrizni."}
        result = await self.ask("Töröld a kulcs emlékét!", "memory_manage")
        self.assertEqual(chat.content[-1].content, extract_spoken_answer(result))
        self.assertEqual(chat.content[-1].content, "Nem sikerült ellenőrizni.")
        self.assertEqual(len(self.calls), 1)

    async def test_direct_preference_is_visible_after_agent_lookup(self):
        chat = self.active_chat()
        self.context = "CURRENT CONFIRMED DURABLE FACTS ONLY.\nFact: Bodor Zalán kedvenc gyümölcse a mangó."
        self.request_lookup = True
        self.upstream_answer = "Zalán kedvence a mangó."
        result = await self.ask("Mi Bodor Zalán kedvenc gyümölcse?")
        self.assertEqual(chat.content[-1].content, extract_spoken_answer(result))
        self.assertIn("mangó", chat.content[-1].content)
        self.assertEqual(len(self.calls), 1)


    async def test_verified_effects_not_published_and_current_context_retained(self):
        self.request_lookup = True
        chat = self.active_chat()
        effects = [{"action":"update", "before":"A kulcs a garázsban van.", "after":"A kulcs a kamrában van."}]
        self.manage_outcome = {"status":"confirmed", "message":"Módosítottam.", "effects":effects}
        result = await self.ask("Javítsd ki: a kulcs a kamrában van!", "memory_manage")
        self.assertEqual(extract_spoken_answer(result), "Módosítottam.")
        self.assertEqual(chat.content[-1].content, "Módosítottam.")
        self.assertEqual(chat.published, ["Módosítottam."])
        self.context = "Fact: A kulcs a kamrában van."
        await self.ask("Hol van a kulcs?")
        self.assertEqual(self.upstream_history[-1][-1].content, "Módosítottam.")
        self.assertEqual(self.context, self.read_results[-1])
        self.assertNotIn(self.context, self.calls[0]["extra_system_prompt"])
        self.assertNotIn("A kulcs a garázsban van.", self.calls[0]["extra_system_prompt"])
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.logged[0][1], "Módosítottam.")

    async def test_unconfirmed_effects_do_not_enter_context(self):
        chat = self.active_chat()
        self.manage_outcome = {"status":"error", "message":"Nem sikerült.", "effects":[{"action":"delete","before":"synthetic"}]}
        await self.ask("Töröld a kulcs emlékét!", "memory_manage")
        self.assertEqual(chat.content[-1].content, "Nem sikerült.")


    async def test_mixed_memory_live_queries_preserve_both_requests(self):
        self.request_lookup = True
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
                    self.assertEqual(self.context, self.read_results[-1])
                    self.assertEqual(self.lookups[-1], phrase)
                    self.assertNotIn(self.context, self.calls[0]["extra_system_prompt"])
                    self.assertEqual(self.calls[0]["conversation_id"],"same-conversation")


    async def test_deleted_internal_fact_never_copied_to_public_history(self):
        chat = self.active_chat()
        self.manage_outcome = {"status":"confirmed", "message":"Töröltem.",
                               "effects":[{"action":"delete","before":"synthetic-private-old-value","after":None}]}
        result = await self.ask("Töröld a próbaadatot!", "memory_manage")
        self.assertEqual(extract_spoken_answer(result),"Töröltem.")
        self.assertEqual(chat.published,["Töröltem."])
        self.assertEqual(chat.content[-1].content,"Töröltem.")
        self.assertEqual(self.logged[0][1],"Töröltem.")
        self.assertEqual(len(self.calls),1)


    async def test_authoritative_read_masks_only_verified_obsolete_text_temporarily(self):
        self.request_lookup = True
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
        await self.ask("Javítsd ki: a kulcs a kamrában van!", "memory_manage")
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
        self.assertEqual(len(self.calls),2)
        self.context = "Previous conversation: A kulcs a garázsban van."
        await self.ask("Hol volt régen a kulcs?")
        self.assertIs(self.upstream_history[-1][1],stale)


    async def test_semantic_mask_uses_only_original_assistant_snapshot(self):
        self.request_lookup = True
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
        self.request_lookup = True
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
