"""Actual tool with stubbed HA contracts."""
import asyncio
import importlib
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch
from test_integrated_llm_calendar import Schema, ToolResult, ToolAnnotations, LLMTools

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
NAME = "_recall_llm_boundary_test"


class ReminderToolTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        stubs = {}
        def mod(name, **attrs):
            m = ModuleType(name)
            m.__dict__.update(attrs)
            stubs[name] = m
            return m
        mod(NAME).__path__ = [str(ROOT)]
        mod(NAME + ".proactive", DOMAIN="nabu_recall", RUNTIME_KEY="proactive_registries")
        mod("probatio", Schema=Schema, Required=lambda s:s, Optional=lambda s:s, In=lambda v:v)
        mod("homeassistant")
        mod("homeassistant.components")
        mod("homeassistant.components.llm", LLMTools=LLMTools)
        mod("homeassistant.components.homeassistant", async_should_expose=lambda *args: True)
        mod("homeassistant.helpers")
        mod("homeassistant.helpers.llm", Tool=object, ToolAnnotations=ToolAnnotations, ToolResult=ToolResult)
        mod("homeassistant.util", dt=SimpleNamespace())
        self.patcher = patch.dict(sys.modules, stubs)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.module = importlib.import_module(NAME + ".proactive_llm")
        self.turn = {"entry_id": "test", "operation": "create", "active": True}
        token = self.module.reminder_turn.set(self.turn)
        self.addCleanup(self.module.reminder_turn.reset, token)
        self.entry = SimpleNamespace(entry_id="test", options={"proactive_enabled": True, "proactive_recipients": {"person.test": ""}})
        self.registry = SimpleNamespace(create=AsyncMock(return_value="task"), list_tasks=AsyncMock(return_value=[]))
        self.hass = SimpleNamespace(data={"nabu_recall": {"proactive_registries": {"test": self.registry}}},
            states={"person.test": SimpleNamespace(attributes={"friendly_name":"Test Parent"})})
        self.tool = self.module.ReminderTool(self.entry)
        self.args = {"operation": "create", "message": "Test", "recipient": "person.test", "at": "2099-01-01T10:00:00+00:00"}

    async def call(self, args):
        return await self.tool.async_call(self.hass, SimpleNamespace(tool_args=args), SimpleNamespace(assistant="conversation"))

    def reminder_rows(self):
        trigger = {"type":"time", "at":"2099-01-01T10:00:00+00:00"}
        return [dict(id=id, message="Test", recipient="person.test", trigger=trigger,
                     status=status, deliver_enabled=live, delivery_report={"private":"internal"})
                for id, status, live in (("live","pending",True), ("dry","pending",False),
                                        ("sent","submitted",True), ("drydone","triggered",False),
                                        ("expired","expired",True), ("ack","acknowledged",True),
                                        ("triggered","triggered",True))]

    async def test_read_only_live_active_and_history(self):
        self.registry.list_tasks.return_value = self.reminder_rows()
        self.turn["operation"] = "list"
        for text, expected, scope in (
            ("Milyen aktív emlékeztetőim vannak?", {"live","dry","triggered"}, "active"),
            ("Milyen lezárt emlékeztetőim vannak?", {"sent","drydone","expired","ack"}, "history"),
            ("Milyen lejárt emlékeztetőim vannak?", {"expired"}, "expired"),
            ("Milyen nyugtázott emlékeztetőim vannak?", {"ack"}, "acknowledged"),
            ("Mutasd meg az összes emlékeztetőt!", {t["id"] for t in self.reminder_rows()}, "all"),
        ):
            self.turn["request_text"] = text
            result = await self.call({"operation":"list"})
            self.assertFalse(result.error)
            self.assertEqual(result.data["scope"], scope)
            self.assertEqual({t["id"] for t in result.data["tasks"]}, expected)
            self.assertFalse(result.data["identity_verified"])
            self.assertTrue(result.data["read_only"])
            self.assertTrue(all("delivery_report" not in t for t in result.data["tasks"]))
            self.assertNotIn("listed",self.turn)
        self.registry.create.assert_not_awaited()

    async def test_live_ids_never_become_voice_update_candidates(self):
        self.registry.list_tasks.return_value = self.reminder_rows()
        self.registry.delete = AsyncMock()
        self.registry.update = AsyncMock()
        for op in ("update",):
            self.turn["operation"] = op
            result = await self.call({"operation":"list"})
            self.assertFalse(result.error)
            self.assertNotIn("live",self.turn["listed"])
            self.assertTrue((await self.call({"operation":op,"task_id":"live"})).error)
        self.registry.delete.assert_not_awaited()
        self.registry.update.assert_not_awaited()

    def test_reminder_list_routing_natural_and_bounded(self):
        from importlib import import_module
        routing = import_module(NAME + ".proactive_intent")
        for text in ("Milyen aktív emlékeztetőim vannak?", "Milyen emlékeztetőim vannak?",
                     "Mutasd meg az összes emlékeztetőt!", "Mutasd meg az összes emlékeztetőmet!", "Milyen aktív indulási emlékeztetőim vannak?", "Milyen aktív inemlékeztetőim vannak?", "Listázd a lezárt utazási emlékeztetőimet!", "Sorold fel a lezárt emlékeztetőket!",
                     "Listázd az aktív emlékeztetőimet!", "Van még emlékeztetőm?",
                     "Mik az aktív emlékeztetőink?", "Melyek a függőben lévő emlékeztetők?",
                     "Hány aktív emlékeztetőm van?", "Az emlékeztetők előzményei"):
            self.assertEqual(routing.reminder_operation(text), "list", text)
        for text in ("Mi van a naptárban?", "Milyen emlékeztetőim vannak a naptárban?",
                     "Milyen aktív emlékeztetőim vannak, és kapcsold fel a lámpát!",
                     "Milyen időzítőim vannak?", "Mit jegyeztél meg rólam?"):
            self.assertIsNone(routing.reminder_operation(text), text)

    async def test_parallel_create_only_one_write(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def create(*args, **kwargs):
            started.set()
            await release.wait()
            return "task"
        self.registry.create.side_effect = create
        first = asyncio.create_task(self.call(self.args))
        try:
            await asyncio.wait_for(started.wait(), 2)
            self.assertTrue((await self.call(self.args)).error)
        finally:
            release.set()
        self.assertFalse((await first).error)
        self.registry.create.assert_awaited_once()

    async def test_expired_turn_rejected(self):
        self.turn["active"] = False
        self.assertTrue((await self.call(self.args)).error)
        self.registry.create.assert_not_awaited()

    async def test_create_cannot_list_existing_messages(self):
        self.assertTrue((await self.call({"operation": "list"})).error)
        self.registry.list_tasks.assert_not_awaited()

    async def test_second_create_rejected(self):
        self.assertFalse((await self.call(self.args)).error)
        self.assertTrue((await self.call(self.args)).error)
        self.registry.create.assert_awaited_once()


    async def test_resolved_recipient_cannot_be_substituted(self):
        self.turn["resolved_recipient"] = "person.test"
        self.entry.options["proactive_recipients"]["person.other"] = ""
        self.hass.states["person.other"] = SimpleNamespace(attributes={"friendly_name":"Other"})
        self.assertTrue((await self.call(dict(self.args, recipient="person.other"))).error)
        self.registry.create.assert_not_awaited()

    async def test_resolved_recipient_preserved_when_model_omits_it(self):
        self.turn["resolved_recipient"] = "person.test"
        args = dict(self.args)
        del args["recipient"]
        self.assertFalse((await self.call(args)).error)
        self.assertEqual(self.registry.create.call_args.kwargs["recipient"], "person.test")

    async def test_resolved_recipient_not_asked_again(self):
        self.turn["resolved_recipient"] = "person.test"
        self.assertTrue((await self.call({"operation":"clarify", "missing":"recipient"})).error)
        self.registry.create.assert_not_awaited()


    def discovery_fixture(self):
        module = ModuleType("homeassistant.components.homeassistant.llm")
        module.async_get_exposed_entities = Mock(return_value={
            "light.test_garage": {"names":"Ceiling Light, Mennyezeti lámpa", "domain":"light", "areas":"Garage, Garázs"},
            "light.test_kitchen": {"names":"Ceiling Light", "domain":"light", "areas":"Kitchen, Konyha"},
            "switch.test_garage": {"names":"Wall Switch", "domain":"switch", "areas":"Garage, Garázs"},
        })
        patcher = patch.dict(sys.modules, {module.__name__:module})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.hass.states.update({eid:SimpleNamespace(state="off") for eid in module.async_get_exposed_entities.return_value})
        self.hass.states["light.hidden"] = SimpleNamespace(state="off")
        self.discovery = self.module.ReminderEntityTool(self.entry)
        return module.async_get_exposed_entities

    async def discover(self, args):
        return await self.discovery.async_call(self.hass, SimpleNamespace(tool_args=args), SimpleNamespace(assistant="conversation"))

    def state_args(self, entity="light.test_garage"):
        return {"operation":"create", "message":"Test", "recipient":"person.test",
                "entity_id":entity, "to":"on"}

    async def test_state_trigger_discovery_uses_area_alias_and_domain(self):
        exposed = self.discovery_fixture()
        result = await self.discover({"area":"garázs", "domain":"light"})
        self.assertFalse(result.error)
        self.assertEqual([x["entity_id"] for x in result.data["entities"]], ["light.test_garage"])
        exposed.assert_called_once_with(self.hass, "conversation", include_state=False)
        self.registry.create.assert_not_awaited()
        self.assertFalse((await self.call(self.state_args())).error)
        self.assertEqual(self.registry.create.call_args.args[1], {"type":"state", "entity_id":"light.test_garage", "to":"on"})

    async def test_no_hidden_or_invented_state_target(self):
        self.discovery_fixture()
        await self.discover({"area":"Garage", "domain":"light"})
        for entity in ("light.hidden", "light.test_kitchen", "light.nonexistent"):
            self.assertTrue((await self.call(self.state_args(entity))).error)
        self.registry.create.assert_not_awaited()

    async def test_explicit_entity_id_preserves_existing_path(self):
        self.discovery_fixture()
        self.turn["request_text"] = "Emlékeztesd a tesztcímzettet, amikor light.test_garage állapota on lesz."
        self.assertFalse((await self.call(self.state_args())).error)

    async def test_discovery_no_unfiltered_dump_or_unauthorized_turn(self):
        exposed = self.discovery_fixture()
        self.assertTrue((await self.discover({})).error)
        self.turn["operation"] = "list"
        self.assertTrue((await self.discover({"domain":"light"})).error)
        self.turn["operation"] = "create"
        self.turn["active"] = False
        self.assertTrue((await self.discover({"domain":"light"})).error)
        exposed.assert_not_called()

    async def test_discovery_limit_refinement_and_no_unreturned_ids(self):
        exposed = self.discovery_fixture()
        exposed.return_value = {f"light.test_{i:02}": {"names":"Lamp", "domain":"light", "areas":"Test"} for i in range(25)}
        self.hass.states.update({eid:SimpleNamespace(state="off") for eid in exposed.return_value})
        result = await self.discover({"domain":"light"})
        self.assertFalse(result.error)
        self.assertTrue(result.data["truncated"])
        self.assertEqual(result.data["total"], 25)
        self.assertEqual(len(result.data["entities"]), 20)
        self.assertTrue((await self.call(self.state_args("light.test_24"))).error)
        self.registry.create.assert_not_awaited()

    async def test_exposure_revalidated_before_state_creation(self):
        self.discovery_fixture()
        await self.discover({"area":"Garage", "domain":"light"})
        with patch.object(self.module, "async_should_expose", return_value=False):
            self.assertTrue((await self.call(self.state_args())).error)
        self.registry.create.assert_not_awaited()

    async def test_discovery_is_bounded_per_turn(self):
        exposed = self.discovery_fixture()
        for _ in range(4):
            self.assertFalse((await self.discover({"domain":"light"})).error)
        self.assertTrue((await self.discover({"domain":"light"})).error)
        self.assertEqual(exposed.call_count, 4)

    async def test_state_trigger_does_not_need_timestamp(self):
        self.discovery_fixture()
        await self.discover({"name":"Mennyezeti lámpa", "area":"Garage"})
        self.assertFalse((await self.call(self.state_args())).error)
        self.registry.create.assert_awaited_once()

    async def test_missing_entity_can_be_clarified_without_time(self):
        result = await self.call({"operation":"clarify", "missing":"entity"})
        self.assertFalse(result.error)
        self.assertEqual(result.data["question"], "Melyik eszköz állapotváltozásakor emlékeztesselek?")
        self.registry.create.assert_not_awaited()


    async def test_configured_name_creates_state_reminder(self):
        self.discovery_fixture()
        self.hass.states["person.test"].attributes["friendly_name"] = "Parent"
        await self.discover({"area":"Garage", "domain":"light"})
        self.assertFalse((await self.call(dict(self.state_args(), recipient="Parent"))).error)
        self.registry.create.assert_awaited_once_with("Test",
            {"type":"state", "entity_id":"light.test_garage", "to":"on"}, recipient="person.test")

    async def test_unknown_recipient_continues_with_verified_trigger(self):
        self.discovery_fixture()
        await self.discover({"area":"Garage", "domain":"light"})
        result = await self.call(dict(self.state_args(), recipient="Unknown"))
        self.assertFalse(result.error)
        self.assertEqual(result.data, {"question":"Kit emlékeztessek?", "saved":False})
        self.registry.create.assert_not_awaited()
        trigger = self.turn["retained_trigger"]
        self.assertEqual(trigger, {"type":"state", "entity_id":"light.test_garage", "to":"on"})
        self.turn.clear()
        self.turn.update(entry_id="test", operation="create", active=True,
                         resolved_recipient="person.test", retained_trigger=trigger)
        result = await self.call({"operation":"create", "message":"Test", "recipient":"Test Parent"})
        self.assertFalse(result.error)
        self.registry.create.assert_awaited_once_with("Test", trigger, recipient="person.test")

    async def test_ambiguous_recipient_clarifies_without_write(self):
        self.entry.options["proactive_recipients"]["person.other"] = ""
        self.hass.states["person.other"] = SimpleNamespace(attributes={"friendly_name":"Test Parent"})
        result = await self.call(dict(self.args, recipient="Test Parent"))
        self.assertFalse(result.error)
        self.assertFalse(result.data["saved"])
        self.assertEqual(self.turn["question"], "Kit emlékeztessek?")
        self.registry.create.assert_not_awaited()

    async def test_unconfigured_or_removed_person_never_creates(self):
        for person in ("person.unknown", "person.test"):
            self.hass.states.pop("person.test", None)
            self.turn.pop("question", None)
            result = await self.call(dict(self.args, recipient=person))
            self.assertFalse(result.error)
            self.assertFalse(result.data["saved"])
        self.registry.create.assert_not_awaited()

    async def test_retained_state_cannot_change_or_bypass_exposure(self):
        self.discovery_fixture()
        self.turn["retained_trigger"] = {"type":"state", "entity_id":"light.test_garage", "to":"on"}
        self.assertTrue((await self.call(self.state_args("light.test_kitchen"))).error)
        self.assertTrue((await self.call(dict(self.state_args(), to="off"))).error)
        self.assertTrue((await self.call(self.args)).error)
        with patch.object(self.module, "async_should_expose", return_value=False):
            self.assertTrue((await self.call(self.state_args())).error)
        self.registry.create.assert_not_awaited()

    async def test_time_trigger_and_name_clarification(self):
        result = await self.call(dict(self.args, recipient="Unknown"))
        self.assertFalse(result.error)
        trigger = self.turn["retained_trigger"]
        self.turn.clear()
        self.turn.update(entry_id="test", operation="create", active=True,
                         resolved_recipient="person.test", retained_trigger=trigger)
        self.assertFalse((await self.call({"operation":"create", "message":"Test", "recipient":"Test Parent"})).error)
        self.registry.create.assert_awaited_once_with("Test", trigger, recipient="person.test")

    async def test_recipient_name_resolved_before_travel_builder(self):
        self.turn["travel_requested"] = True
        trigger = {"type":"travel","origin":"zone.home","destination":"zone.work","arrival_at":"2099-01-01T10:00:00+00:00"}
        self.hass.states.update({"zone.home":object(), "zone.work":object()})
        with patch.object(self.module, "build_travel_trigger", new=AsyncMock(return_value=trigger)) as build, patch.object(self.module, "validate_fixed_trip"):
            result = await self.call({"operation":"create", "recipient":"Test Parent", "message":"Test",
                                      "arrival_at":"2099-01-01T10:00:00+00:00", "destination":"zone.work"})
        self.assertFalse(result.error)
        self.assertEqual(build.call_args.args[2]["recipient"], "person.test")
        self.registry.create.assert_awaited_once_with("Test", trigger, recipient="person.test")

    async def test_unknown_travel_recipient_asks_before_lookup(self):
        self.turn["travel_requested"] = True
        with patch.object(self.module, "build_travel_trigger", new=AsyncMock()) as build:
            result = await self.call({"operation":"create", "recipient":"Unknown", "message":"Test",
                                      "arrival_at":"2099-01-01T10:00:00+00:00", "destination":"Test destination"})
        self.assertFalse(result.error)
        self.assertFalse(result.data["saved"])
        build.assert_not_awaited()
        self.registry.create.assert_not_awaited()

    async def test_live_name_resolution_does_not_skip_confirmation(self):
        self.entry.options["proactive_delivery_enabled"] = True
        with patch.object(self.module, "prepare", return_value={"recipient":"person.test"}) as prepare:
            result = await self.call(dict(self.args, recipient="Test Parent"))
        self.assertFalse(result.error)
        self.assertEqual(result.data, {"saved":False,"confirmation_required":True})
        self.assertEqual(prepare.call_args.args[2], "person.test")
        self.registry.create.assert_not_awaited()

    async def test_retained_time_revalidated_after_expiry(self):
        self.turn["retained_trigger"] = {"type":"time", "at":"2000-01-01T10:00:00+00:00"}
        self.assertTrue((await self.call({"operation":"create","message":"Test","recipient":"person.test"})).error)
        self.registry.create.assert_not_awaited()


    async def test_real_reminder_wrapper_keeps_recipient_dialogue_open(self):
        import ast
        from contextlib import nullcontext
        from contextvars import ContextVar
        self.discovery_fixture()
        drafts = importlib.import_module(NAME + ".proactive_draft")
        routing = importlib.import_module(NAME + ".proactive_intent")
        key = ("chat", "user", None, None)
        chat = SimpleNamespace(conversation_id="chat")
        chat_module = ModuleType("homeassistant.components.conversation.chat_log")
        chat_module.current_chat_log = ContextVar("current_chat_log", default=chat)
        patcher = patch.dict(sys.modules, {chat_module.__name__:chat_module})
        patcher.start()
        self.addCleanup(patcher.stop)
        calls = 0

        async def upstream(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                self.assertFalse((await self.discover({"area":"Garage", "domain":"light"})).error)
                result = await self.call(dict(self.state_args(), recipient="Unknown"))
                self.assertFalse(result.error)
                self.assertFalse(result.data["saved"])
            else:
                result = await self.call({"operation":"create", "recipient":"Test Parent", "message":"Test"})
                self.assertFalse(result.error)
            return SimpleNamespace(conversation_id="chat")

        env = dict(MUTATION_ACK=routing.MUTATION_ACK, travel_request=routing.travel_request, reminder_turn=self.module.reminder_turn,
                   resolve_relative_time=importlib.import_module(NAME + ".proactive_relative_time").resolve_relative_time,
                   reminder_tool_scope=lambda chat:nullcontext(), suppress_nested_text=nullcontext,
                   conversation=SimpleNamespace(async_converse=upstream), session_key=drafts.session_key,
                   recipient_names=self.module.recipient_names, extract_spoken_answer=lambda result:"",
                   _LOGGER=Mock())
        tree = ast.parse((ROOT / "conversation.py").read_text())
        node = next(n for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "RecallAgent"
                    for n in c.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_process_reminder")
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<actual reminder wrapper>", "exec"), env)
        agent = SimpleNamespace(entry=self.entry, hass=self.hass, _reminder_drafts=drafts.Drafts(),
                                _reminder_reply=lambda user, speech, cid, continuing:(speech, continuing))
        user = SimpleNamespace(text="Emlékeztesd, ha a lámpa felkapcsol.", context=SimpleNamespace(user_id="user"),
                               device_id=None, satellite_id=None, conversation_id="chat", language="hu")
        first = await env["_process_reminder"](agent, user, "upstream", "create", key=key)
        self.assertTrue(first[1])
        self.assertIn("legyen a címzett?", first[0])
        self.assertEqual(chat._nabu_reminder_pending, ("test", key))
        self.registry.create.assert_not_awaited()
        draft = agent._reminder_drafts.take(key)
        self.assertEqual(draft["trigger"], {"type":"state", "entity_id":"light.test_garage", "to":"on"})
        self.assertEqual(draft["offered_recipient"], "person.test")
        self.assertEqual(draft["spoken_question"], first[0])
        user.text = "Test Parent"
        second = await env["_process_reminder"](agent, user, "upstream", "create",
                                                  key=key, draft=draft, resolved_recipient="person.test")
        self.assertFalse(second[1])
        self.assertIn("elmentettem", second[0])
        self.assertIsNone(chat._nabu_reminder_pending)
        self.registry.create.assert_awaited_once_with("Test", draft["trigger"], recipient="person.test")


    async def test_channel_contract_distinguishes_response_from_announcement(self):
        # This checks the actual instruction contract, not model semantic accuracy.
        self.assertIn("conversation", self.tool.description)
        self.assertIn("wait for a reply", self.tool.description)
        self.assertIn("one-way", self.tool.description)
        self.assertIn("phone", self.tool.description)

    async def test_explicit_conversation_prepares_correct_channel_without_saving(self):
        self.entry.options.update(proactive_delivery_enabled=True, proactive_conversation_enabled=True)
        self.discovery_fixture()
        await self.discover({"area":"Garage", "domain":"light"})
        proposal = {"channel":"conversation"}
        with patch.object(self.module, "prepare", return_value=proposal) as prepare:
            result = await self.call(dict(self.state_args(), channel="conversation"))
        self.assertFalse(result.error)
        self.assertEqual(result.data, {"saved":False, "confirmation_required":True})
        self.assertIs(self.turn["proposal"], proposal)
        self.assertEqual(prepare.call_args.args[-1], "conversation")
        self.registry.create.assert_not_awaited()


    async def test_real_wrapper_fast_proposal_still_requires_separate_confirmation(self):
        import ast
        from contextlib import nullcontext
        from contextvars import ContextVar
        self.discovery_fixture()
        self.entry.options.update(proactive_delivery_enabled=True, proactive_conversation_enabled=True)
        self.hass.config = SimpleNamespace(time_zone="Europe/Budapest")
        self.hass.services = SimpleNamespace(has_service=Mock(return_value=True))
        self.entry.options["proactive_satellites"] = ["assist_satellite.test"]
        self.hass.states["assist_satellite.test"] = object()
        self.hass.states["light.test_garage"].attributes = {"friendly_name":"Garage light"}
        drafts = importlib.import_module(NAME + ".proactive_draft")
        routing = importlib.import_module(NAME + ".proactive_intent")
        confirmation = importlib.import_module(NAME + ".proactive_confirmation")
        key = ("chat", "user", None, None)
        chat = SimpleNamespace(conversation_id="chat", content=[])
        chat_module = ModuleType("homeassistant.components.conversation.chat_log")
        chat_module.current_chat_log = ContextVar("current_chat_log", default=chat)
        chat_module.AssistantContent = lambda **kwargs: SimpleNamespace(role="assistant", **kwargs)
        patcher = patch.dict(sys.modules, {chat_module.__name__:chat_module})
        patcher.start()
        self.addCleanup(patcher.stop)
        chat.async_add_assistant_content_without_tools = chat.content.append

        async def native_stream(agent_id, stream):
            for item in stream:
                chat.content.append(item)
                yield item

        chat.async_add_delta_content_stream = native_stream

        async def upstream(*args, **kwargs):
            self.assertFalse((await self.discover({"area":"Garage", "domain":"light"})).error)
            result = await self.call(dict(self.state_args(), channel="conversation"))
            self.assertFalse(result.error)
            item = SimpleNamespace(role="tool_result", tool_name="nabu_recall__proactive_task", result=result)
            output = [v async for v in chat.async_add_delta_content_stream("agent", [item])]
            self.assertEqual(len(output), 2)
            self.assertIn("választ is várok", output[-1].content)
            return SimpleNamespace(conversation_id="chat")

        env = dict(MUTATION_ACK=routing.MUTATION_ACK, travel_request=routing.travel_request,
                   resolve_relative_time=importlib.import_module(NAME + ".proactive_relative_time").resolve_relative_time,
                   reminder_turn=self.module.reminder_turn, reminder_tool_scope=routing.reminder_fast_ack,
                   suppress_nested_text=nullcontext, describe=confirmation.describe,
                   conversation=SimpleNamespace(async_converse=upstream), session_key=drafts.session_key,
                   recipient_names=self.module.recipient_names, extract_spoken_answer=lambda result:"",
                   _LOGGER=Mock())
        tree = ast.parse((ROOT / "conversation.py").read_text())
        node = next(n for c in tree.body if isinstance(c, ast.ClassDef) and c.name == "RecallAgent"
                    for n in c.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "_process_reminder")
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<actual reminder wrapper>", "exec"), env)
        agent = SimpleNamespace(entry=self.entry, hass=self.hass, _reminder_drafts=drafts.Drafts(),
                                _reminder_reply=lambda user, speech, cid, continuing, recorded=False:(speech, continuing, recorded))
        user = SimpleNamespace(text="Emlékeztesd, ha a lámpa felkapcsol, és várj választ.",
                               context=SimpleNamespace(user_id="user"), device_id=None, satellite_id=None,
                               conversation_id="chat", language="hu")
        reply = await env["_process_reminder"](agent, user, "upstream", "create", key=key)
        self.assertTrue(reply[1])
        self.assertTrue(reply[2])
        self.assertEqual(reply[0], chat.content[-1].content)
        self.assertEqual(chat._nabu_reminder_pending, ("test", key))
        self.registry.create.assert_not_awaited()
        draft = agent._reminder_drafts.take(key)
        self.assertEqual(draft["operation"], "confirm")
        self.assertEqual(draft["proposal"]["channel"], "conversation")
        await confirmation.commit(self.hass, self.entry, self.registry, draft["proposal"])
        self.registry.create.assert_awaited_once()
        self.assertTrue(self.registry.create.call_args.kwargs["start_conversation"])


    async def test_first_clarification_cannot_be_overwritten(self):
        self.turn["travel_requested"] = True
        first = await self.call({"operation":"clarify","missing":"time"})
        self.assertFalse(first.error)
        self.assertIn("érkez", first.data["question"])
        second = await self.call({"operation":"clarify","missing":"destination"})
        self.assertTrue(second.error)
        self.assertEqual(self.turn["question"], first.data["question"])
        self.registry.create.assert_not_awaited()

    async def test_answered_travel_field_is_not_asked_again_in_same_draft(self):
        self.turn.update(travel_requested=True, answered_missing="destination")
        result = await self.call({"operation":"clarify","missing":"destination"})
        self.assertTrue(result.error)
        self.assertNotIn("question", self.turn)
        self.registry.create.assert_not_awaited()

    def test_arrival_intent_inflections_and_non_travel_boundaries(self):
        routing = importlib.import_module(NAME + ".proactive_intent")
        for text in (
            "Emlékeztesd Apát, hogy holnap délelőtt tízre érjen a budapesti Nyugati pályaudvarra!",
            "Emlékeztesd Apát, hogy a pályaudvarra tízre érjen!",
            "Emlékeztess, hogy délre érjek Budapestre!",
            "Emlékeztesd Apát, hogy hatra érjen haza!",
            "Emlékeztesd Apát, hogy tízre érkezzen a munkahelyére!",
            "Emlékeztess, hogy délre a Test stationhoz érjen.",
            "Emlékeztess, mikor kell elindulnom!",
        ):
            self.assertTrue(routing.travel_request(text), text)
        for text in (
            "Emlékeztess öt perc múlva, hogy igyak vizet!",
            "Emlékeztesd Apát, hogy tízre érjen rá!",
            "Emlékeztesd Apát, hogy tízre érjen véget a teszt!",
            "Emlékeztesd Apát, hogy ne érjen hozzá a kábelhez!",
            "Emlékeztesd Apát, ha megérkezik a futár!",
            "Emlékeztesd Apát, hogy tízre érjen meg a sütemény!",
            "Emlékeztesd Apát, hogy tízre legyen kész a teszt!",
        ):
            self.assertFalse(routing.travel_request(text), text)

    async def test_natural_arrival_prepares_live_proposal_without_mutation(self):
        routing = importlib.import_module(NAME + ".proactive_intent")
        text = "Emlékeztesd Apát, hogy holnap délelőtt tízre érjen a budapesti Nyugati pályaudvarra!"
        self.turn.update(travel_requested=routing.travel_request(text), request_text=text)
        self.entry.options.update(proactive_waze_enabled=True, proactive_delivery_enabled=True)
        self.hass.services = SimpleNamespace(has_service=Mock(return_value=True))
        self.hass.states["zone.home"] = object()
        self.hass.states["person.test"].attributes["friendly_name"] = "Apa"
        args = {"operation":"create","recipient":"Apa","message":"Indulási emlékeztető.",
                "arrival_at":"2099-01-01T10:00:00+01:00","destination":"budapesti Nyugati pályaudvar",
                "destination_coordinates":"47.510364,19.056870",
                "destination_resolved":"Nyugati pályaudvar, Budapest, Hungary",
                "destination_source":"https://example.org/station"}
        with patch.object(self.module, "completed_web_search", return_value=False):
            self.assertTrue((await self.call(args)).error)
        self.registry.create.assert_not_awaited()
        with patch.object(self.module, "completed_web_search", return_value=True), patch.object(
                self.module, "prepare", return_value={"recipient":"person.test"}) as prepare:
            result = await self.call(args)
            self.assertFalse(result.error)
            self.assertTrue(result.data["confirmation_required"])
            self.assertFalse(result.data["saved"])
            self.assertEqual(prepare.call_args.args[4]["type"], "travel")
            self.assertEqual(prepare.call_args.args[4]["destination"], args["destination"])
        self.registry.create.assert_not_awaited()

    async def test_non_travel_request_cannot_be_promoted_by_model_fields(self):
        routing = importlib.import_module(NAME + ".proactive_intent")
        text = "Emlékeztesd Apát, hogy tízre érjen véget a teszt!"
        self.turn.update(travel_requested=routing.travel_request(text), request_text=text)
        self.assertTrue((await self.call({"operation":"create","recipient":"person.test",
            "message":"Test","arrival_at":"2099-01-01T10:00:00+01:00",
            "destination":"zone.home"})).error)
        self.registry.create.assert_not_awaited()

    async def test_named_route_requires_coordinates_and_real_search(self):
        self.turn.update(travel_requested=True, request_text="Emlékeztesd, hogy délre a Test stationhoz érjen.")
        self.entry.options["proactive_waze_enabled"] = True
        self.hass.services = SimpleNamespace(has_service=Mock(return_value=True))
        self.hass.states["zone.home"] = object()
        args = {"operation":"create","recipient":"person.test","message":"Indulj",
                "arrival_at":"2099-01-01T12:00:00+01:00","destination":"Test station"}
        result = await self.call(args)
        self.assertTrue(result.error)
        self.assertIn("Test station", result.data["error"])
        resolved = dict(args, destination_coordinates="47.51072,19.05748",
                        destination_resolved="Test station, Test city",
                        destination_source="https://example.org/station")
        with patch.object(self.module, "completed_web_search", return_value=False):
            self.assertTrue((await self.call(resolved)).error)
        self.registry.create.assert_not_awaited()
        with patch.object(self.module, "completed_web_search", return_value=True):
            self.assertFalse((await self.call(resolved)).error)
        self.registry.create.assert_awaited_once()
        trigger = self.registry.create.call_args.args[1]
        self.assertEqual(trigger["destination"], "Test station")
        self.assertEqual(trigger["destination_coordinates"], "47.51072,19.05748")
        self.assertEqual(trigger["origin"], "person.test")

    async def test_explicit_coordinates_need_no_web_search(self):
        self.turn.update(travel_requested=True, request_text="Waze, cél: 47.51072, 19.05748")
        self.entry.options["proactive_waze_enabled"] = True
        self.hass.services = SimpleNamespace(has_service=Mock(return_value=True))
        self.hass.states["zone.home"] = object()
        args = {"operation":"create","recipient":"person.test","message":"Indulj",
                "arrival_at":"2099-01-01T12:00:00+01:00","destination":"47.51072,19.05748"}
        with patch.object(self.module, "completed_web_search", return_value=False) as search:
            self.assertFalse((await self.call(args)).error)
        self.registry.create.assert_awaited_once()
        search.assert_not_called()

    async def test_invented_coordinates_cannot_bypass_named_place_resolution(self):
        self.turn.update(travel_requested=True, request_text="Waze, cél: Test station")
        self.entry.options["proactive_waze_enabled"] = True
        self.hass.services = SimpleNamespace(has_service=Mock(return_value=True))
        self.hass.states["zone.home"] = object()
        result = await self.call({"operation":"create","recipient":"person.test","message":"Indulj",
                "arrival_at":"2099-01-01T12:00:00+01:00","destination":"47.51072,19.05748"})
        self.assertTrue(result.error)
        self.registry.create.assert_not_awaited()

    def test_search_completion_is_scoped_to_current_turn(self):
        from contextvars import ContextVar
        old = SimpleNamespace(role="tool_result",tool_name="web_search_call",
                              result=SimpleNamespace(error=False,data={"status":"completed"}))
        failed = SimpleNamespace(role="tool_result",tool_name="web_search_call",
                                 result=SimpleNamespace(error=True,data={"status":"failed"}))
        chat = SimpleNamespace(content=[old,failed])
        mod = ModuleType("homeassistant.components.conversation.chat_log")
        mod.current_chat_log = ContextVar("chat",default=chat)
        self.turn["web_search_start"] = 1
        with patch.dict(sys.modules, {mod.__name__:mod}):
            self.assertFalse(self.module.completed_web_search(self.turn))
            chat.content.append(old)
            self.assertTrue(self.module.completed_web_search(self.turn))


    def calendar_trip_fixture(self, location="zone.work"):
        self.turn.update(travel_requested=True,request_text="Emlékeztesd Apát a Test event eseményre a Waze alapján!")
        self.entry.options.update(calendar_entity="calendar.default",proactive_calendars=["calendar.other","calendar.default"],
                                  proactive_waze_enabled=True)
        for eid,name in (("calendar.default","Default"),("calendar.other","Other")):
            self.hass.states[eid]=SimpleNamespace(state="off",attributes={"friendly_name":name})
        self.hass.states.update({"zone.home":object(),"zone.work":object()})
        self.hass.config=SimpleNamespace(time_zone="Europe/Budapest")
        event={"summary":"Test event","start":"2099-01-01T10:00:00+01:00","location":location}
        self.hass.services=SimpleNamespace(has_service=Mock(return_value=True),async_call=AsyncMock())
        async def service(domain,action,data,**kwargs):
            ids=data["entity_id"]
            ids=ids if isinstance(ids,list) else [ids]
            return {eid:{"events":[dict(event)] if eid=="calendar.default" else []} for eid in ids}
        self.hass.services.async_call.side_effect=service
        return event

    def calendar_args(self, operation="calendar_lookup", **extra):
        return {"operation":operation,"event_title":"Test event","event_day":"2099-01-01",**extra}

    async def test_calendar_lookup_default_and_create_link_without_named_calendar(self):
        self.calendar_trip_fixture()
        result=await self.call(self.calendar_args())
        self.assertFalse(result.error,result.data)
        self.assertEqual(result.data["calendar"]["entity_id"],"calendar.default")
        self.assertEqual(result.data["calendar"]["location"],"zone.work")
        self.assertEqual(self.hass.services.async_call.call_args.args[2]["entity_id"],["calendar.default","calendar.other"])
        self.registry.create.assert_not_awaited()
        result=await self.call(self.calendar_args("create",recipient="person.test",message="Test"))
        self.assertFalse(result.error,result.data)
        trigger=self.registry.create.call_args.args[1]
        self.assertEqual(trigger["destination"],"zone.work")
        self.assertEqual(trigger["calendar"]["entity_id"],"calendar.default")
        self.assertEqual(trigger["arrival_at"],"2099-01-01T09:00:00+00:00")
        self.assertEqual(self.hass.services.async_call.await_count,2)

    async def test_calendar_lookup_honors_named_calendar_and_exposure(self):
        self.calendar_trip_fixture()
        result=await self.call(self.calendar_args(calendar_entity="Default"))
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.hass.services.async_call.call_args.args[2]["entity_id"],"calendar.default")
        with patch.object(self.module,"async_should_expose",return_value=False):
            result=await self.call(self.calendar_args(calendar_entity="calendar.default"))
            self.assertTrue(result.error or result.data.get("question"))
        self.registry.create.assert_not_awaited()
        self.assertEqual(self.hass.services.async_call.await_count,1)

    async def test_calendar_lookup_ambiguous_never_guesses_default(self):
        event=self.calendar_trip_fixture()
        self.hass.services.async_call.side_effect=None
        self.hass.services.async_call.return_value={eid:{"events":[event]} for eid in self.entry.options["proactive_calendars"]}
        result=await self.call(self.calendar_args())
        self.assertFalse(result.error)
        self.assertEqual(self.turn["missing"],"calendar")
        self.assertIn("Több naptárban",result.data["question"])
        self.registry.create.assert_not_awaited()

    async def test_calendar_lookup_partial_response_never_selects(self):
        event=self.calendar_trip_fixture()
        self.hass.services.async_call.side_effect=None
        self.hass.services.async_call.return_value={"calendar.default":{"events":[event]}}
        result=await self.call(self.calendar_args())
        self.assertTrue(result.error)
        self.assertNotIn("calendar_snapshot",self.turn)
        self.assertIn("lekérdezése nem igazolt",self.turn["failure_message"])
        self.registry.create.assert_not_awaited()

    async def test_empty_calendar_location_asks_and_explicit_destination_can_continue(self):
        self.calendar_trip_fixture(location="")
        result=await self.call(self.calendar_args())
        self.assertTrue(result.data["location_missing"])
        result=await self.call(self.calendar_args("create",recipient="person.test",message="Test"))
        self.assertEqual(self.turn["missing"],"destination")
        self.assertIn("nincs helyszíne",result.data["question"])
        self.registry.create.assert_not_awaited()
        self.turn.clear()
        self.turn.update(entry_id="test",operation="create",active=True,travel_requested=True,
                         answered_missing="destination",request_text="Test event. User clarification: zone.work")
        result=await self.call(self.calendar_args("create",recipient="person.test",message="Test",destination="zone.work"))
        self.assertFalse(result.error,result.data)
        trigger=self.registry.create.call_args.args[1]
        self.assertEqual(trigger["destination"],"zone.work")
        self.assertEqual(trigger["calendar"]["location"],"")

    async def test_calendar_lookup_changed_event_blocks_proposal(self):
        event=self.calendar_trip_fixture()
        self.assertFalse((await self.call(self.calendar_args())).error)
        event["start"]="2099-01-01T11:00:00+01:00"
        result=await self.call(self.calendar_args("create",recipient="person.test",message="Test"))
        self.assertTrue(result.error)
        self.assertIn("megváltozott",result.data["error"])
        self.registry.create.assert_not_awaited()

    async def test_calendar_lookup_only_on_travel_creation(self):
        self.calendar_trip_fixture()
        self.turn["travel_requested"]=False
        self.assertTrue((await self.call(self.calendar_args())).error)
        self.hass.services.async_call.assert_not_awaited()
        self.registry.create.assert_not_awaited()

    async def test_live_near_term_trip_preview_and_missing_gps(self):
        from datetime import datetime, timedelta, timezone
        self.turn.update(travel_requested=True,request_text="EmlékeztesdTesztet, hogy húsz perc múlva érjen a célhoz!")
        self.entry.options.update(proactive_waze_enabled=True,proactive_delivery_enabled=True,
                                  proactive_recipients={"person.test":"notify.test"})
        self.hass.states["notify.test"]=object()
        self.hass.states["zone.work"]=object()
        self.hass.services=SimpleNamespace(has_service=Mock(return_value=True),async_call=AsyncMock(return_value={"routes":[{"duration":180}]}))
        self.hass.config=SimpleNamespace(time_zone="Europe/Budapest")
        args={"operation":"create","recipient":"person.test","message":"Indulási emlékeztető.",
              "arrival_at":(datetime.now(timezone.utc)+timedelta(minutes=20)).isoformat(),
              "destination":"zone.work","origin":"zone.home"}
        # Stale model default does not replace the recipient origin.
        result=await self.call(args)
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.turn["missing"],"origin")
        self.assertNotIn("proposal",self.turn)
        self.hass.services.async_call.assert_not_awaited()
        self.registry.create.assert_not_awaited()
        self.turn.clear()
        self.turn.update(entry_id="test",operation="create",active=True,travel_requested=True,
                         request_text="EmlékeztesdTesztet, hogy húsz perc múlva érjen a célhoz!")
        self.hass.states["person.test"]=SimpleNamespace(state="not_home",last_updated=datetime.now(timezone.utc),
                                    attributes={"friendly_name":"Test Parent","latitude":47.68,"longitude":16.58})
        result=await self.call(args)
        self.assertFalse(result.error,result.data)
        self.assertTrue(result.data["confirmation_required"])
        self.assertEqual(self.turn["proposal"]["trigger"]["origin"],"person.test")
        self.assertTrue(self.turn["proposal"]["travel_preview"]["arrival_unreachable"])
        self.assertEqual(self.hass.services.async_call.call_args.args[2]["origin"],"47.68,16.58")
        self.registry.create.assert_not_awaited()
        self.assertEqual(self.hass.services.async_call.await_count,1)

    async def test_explicit_fixed_home_is_not_replaced(self):
        self.turn.update(travel_requested=True,request_text="Emlékeztesd, hogy otthonról induljon a Waze szerint!")
        self.entry.options["proactive_waze_enabled"]=True
        self.hass.services=SimpleNamespace(has_service=Mock(return_value=True))
        self.hass.states.update({"zone.home":object(),"zone.work":object()})
        result=await self.call({"operation":"create","recipient":"person.test","message":"Test",
            "origin":"zone.home","destination":"zone.work","arrival_at":"2099-01-01T10:00:00+00:00"})
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.registry.create.call_args.args[1]["origin"],"zone.home")

    async def test_r16_false_time_clarification_recovers_without_second_call(self):
        from datetime import datetime, timedelta, timezone
        from importlib import import_module
        resolver=import_module(NAME+".proactive_relative_time").resolve_relative_time
        received=datetime.now(timezone.utc)
        self.hass.states["person.test"].attributes["friendly_name"]="Apa"
        text="Emlékeztesd Apát öt perc múlva, hogy ez egy konfigurációs teszt!"
        self.turn.update(request_text=text, relative_time=resolver(text,received),travel_requested=False)
        self.entry.options.update(proactive_delivery_enabled=True, proactive_recipients={"person.test":"notify.test"})
        self.hass.states["notify.test"]=object()
        self.hass.services=SimpleNamespace(has_service=Mock(return_value=True))
        self.hass.config=SimpleNamespace(time_zone="Europe/Budapest")
        result=await self.call({"operation":"clarify","missing":"time","message":"Ez egy konfigurációs teszt!"})
        self.assertFalse(result.error,result.data)
        self.assertTrue(result.data["confirmation_required"])
        self.assertNotIn("question",self.turn)
        self.assertEqual(self.turn["proposal"]["recipient"],"person.test")
        self.assertEqual(self.turn["proposal"]["trigger"]["at"],(received+timedelta(minutes=5)).isoformat())
        self.registry.create.assert_not_awaited()

    async def test_resolved_relative_time_wins_over_model_clock_drift(self):
        from datetime import datetime, timedelta, timezone
        received=datetime.now(timezone.utc)
        value=(received+timedelta(minutes=5)).isoformat()
        self.turn["relative_time"]={"field":"at","value":value}
        result=await self.call(dict(self.args,at=(received+timedelta(minutes=15)).isoformat()))
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.registry.create.await_args.args[1]["at"],value)

    async def test_relative_time_clarification_never_invents_travel_or_recipient(self):
        from datetime import datetime, timedelta, timezone
        value=(datetime.now(timezone.utc)+timedelta(minutes=20)).isoformat()
        for travel,field in ((True,"arrival_at"),(False,"at")):
            self.turn.update(relative_time={"field":field,"value":value},travel_requested=travel)
            result=await self.call({"operation":"clarify","missing":"time","message":"Test"})
            self.assertTrue(result.error)
            self.assertEqual(result.data[field],value)
            self.assertNotIn("question",self.turn)
        self.registry.create.assert_not_awaited()

    async def test_relative_arrival_uses_canonical_deadline(self):
        from datetime import datetime, timedelta, timezone
        value=(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()
        self.turn.update(relative_time={"field":"arrival_at","value":value},travel_requested=True,
                         request_text="Emlékeztesd Apát, hogy egy óra múlva érjen a célhoz!")
        self.entry.options["proactive_waze_enabled"]=True
        self.hass.services=SimpleNamespace(has_service=Mock(return_value=True))
        self.hass.states["zone.work"]=object()
        result=await self.call({"operation":"create","recipient":"person.test","message":"Test","destination":"zone.work"})
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.registry.create.await_args.args[1]["arrival_at"],value)


    def live_briefing_fixture(self):
        self.entry.options.update(proactive_delivery_enabled=True,
            proactive_recipients={"person.test":"notify.test"},
            proactive_calendars=["calendar.test"],calendar_entity="calendar.test")
        self.hass.states.update({
            "notify.test":object(),
            "calendar.test":SimpleNamespace(state="off",attributes={"friendly_name":"Teszt naptár"}),
            "sensor.test":SimpleNamespace(state="12.5",attributes={"friendly_name":"Teszt hőmérséklet","unit_of_measurement":"°C"})})
        self.hass.config=SimpleNamespace(time_zone="Europe/Budapest")
        self.hass.services=SimpleNamespace(has_service=Mock(return_value=True),async_call=AsyncMock())
        self.turn["request_text"]="Emlékeztesd Tesztet öt perc múlva, mondd el a jelzést követő nap programjait és a szenzor aktuális értékét."
        self.turn["discovered_entities"]={"sensor.test"}

    async def test_live_briefing_proposal_stores_source_not_value(self):
        self.live_briefing_fixture()
        args=dict(self.args,briefing_calendar="default",briefing_day="tomorrow",briefing_sensor="sensor.test")
        del args["message"]
        result=await self.call(args)
        self.assertFalse(result.error,result.data)
        self.assertTrue(result.data["confirmation_required"])
        proposal=self.turn["proposal"]
        self.assertEqual(proposal["message"],"Aktuális tájékoztatás.")
        self.assertEqual(proposal["trigger"]["briefing"],{"calendar":{"entity_id":"calendar.test","day":"tomorrow"},"sensor":"sensor.test"})
        self.assertNotIn("12.5",str(proposal))
        self.registry.create.assert_not_awaited()
        self.hass.services.async_call.assert_not_awaited()
        confirmation=importlib.import_module(NAME+".proactive_confirmation")
        spoken=confirmation.describe(self.hass,proposal)
        self.assertIn("Teszt naptár",spoken)
        self.assertIn("jelzést követő napon",spoken)
        self.assertIn("Teszt hőmérséklet",spoken)
        self.assertIn("Mentsem",spoken)
        self.assertEqual(await confirmation.commit(self.hass,self.entry,self.registry,proposal),"task")
        self.registry.create.assert_awaited_once()
        self.assertEqual(self.registry.create.await_args.args[1],proposal["trigger"])
        self.hass.services.async_call.assert_not_awaited()

    async def test_live_briefing_rejects_unconfirmed_sources_and_interactive(self):
        self.live_briefing_fixture()
        self.turn["discovered_entities"]=set()
        for fields in ({"briefing_sensor":"sensor.test"},
                       {"briefing_calendar":"calendar.other","briefing_day":"today"},
                       {"briefing_calendar":"default"},
                       {"briefing_calendar":"default","briefing_day":"today","channel":"conversation"}):
            result=await self.call(dict(self.args,**fields))
            self.assertTrue(result.error,result.data)
        self.registry.create.assert_not_awaited()
        self.hass.services.async_call.assert_not_awaited()
        self.assertNotIn("proposal",self.turn)

    async def test_live_briefing_survives_recipient_clarification(self):
        self.live_briefing_fixture()
        args=dict(self.args,briefing_calendar="default",briefing_day="today")
        del args["recipient"]
        result=await self.call(args)
        self.assertFalse(result.error,result.data)
        retained=self.turn["retained_trigger"]
        self.assertEqual(retained["briefing"]["calendar"]["day"],"today")
        self.turn.clear()
        self.turn.update(entry_id="test",operation="create",active=True,retained_trigger=retained)
        result=await self.call({"operation":"create","recipient":"person.test"})
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.turn["proposal"]["trigger"],retained)
        self.registry.create.assert_not_awaited()

    async def test_state_briefing_uses_discovered_trigger_and_sensor(self):
        self.live_briefing_fixture()
        self.turn["discovered_entities"].add("person.test")
        args={"operation":"create","recipient":"person.test","entity_id":"person.test","to":"home",
              "briefing_sensor":"sensor.test"}
        result=await self.call(args)
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.turn["proposal"]["trigger"],
                         {"type":"state","entity_id":"person.test","to":"home","briefing":{"sensor":"sensor.test"}})
        self.registry.create.assert_not_awaited()

    async def test_live_briefing_omitted_calendar_uses_default(self):
        self.live_briefing_fixture()
        result = await self.call(dict(self.args, briefing_day="tomorrow"))
        self.assertFalse(result.error, result.data)
        self.assertTrue(result.data["confirmation_required"])
        self.assertEqual(self.turn["proposal"]["trigger"]["briefing"]["calendar"],
                         {"entity_id": "calendar.test", "day": "tomorrow"})
        self.hass.services.async_call.assert_not_awaited()

    async def test_live_briefing_without_default_asks_calendar(self):
        self.live_briefing_fixture()
        self.entry.options["calendar_entity"] = None
        result = await self.call(dict(self.args, briefing_day="tomorrow"))
        self.assertFalse(result.error, result.data)
        self.assertFalse(result.data["saved"])
        self.assertEqual(self.turn["missing"], "calendar")
        self.assertNotIn("proposal", self.turn)
        self.registry.create.assert_not_awaited()

    async def test_live_briefing_explicit_calendar_overrides_default(self):
        self.live_briefing_fixture()
        self.entry.options["proactive_calendars"].append("calendar.other")
        self.hass.states["calendar.other"] = SimpleNamespace(state="off", attributes={"friendly_name": "Másik naptár"})
        result = await self.call(dict(self.args, briefing_calendar="calendar.other", briefing_day="tomorrow"))
        self.assertFalse(result.error, result.data)
        self.assertEqual(self.turn["proposal"]["trigger"]["briefing"]["calendar"]["entity_id"], "calendar.other")

    async def test_live_delete_prepares_only(self):
        self.registry.list_tasks.return_value = self.reminder_rows()
        self.registry.delete = AsyncMock()
        self.turn["operation"] = "delete"
        self.assertFalse((await self.call({"operation": "list"})).error)
        self.assertIn("live", self.turn["listed"])
        self.assertNotIn("sent", self.turn["listed"])
        result = await self.call({"operation": "delete", "task_id": "live"})
        self.assertFalse(result.error, result.data)
        self.assertTrue(result.data["confirmation_required"])
        self.assertEqual(self.turn["proposal"]["operation"], "cancel")
        self.registry.delete.assert_not_awaited()

    async def test_travel_list_filters_only_travel(self):
        rows = self.reminder_rows()
        rows.append(dict(rows[0], id="trip", trigger={"type": "travel", "destination": "Station", "arrival_at": "2099-01-02T10:00:00+00:00"}))
        rows.append(dict(rows[-1], id="oldtrip", status="submitted"))
        self.registry.list_tasks.return_value = rows
        self.turn.update(operation="list", request_text="Milyen aktív indulási emlékeztetőim vannak?")
        result = await self.call({"operation": "list"})
        self.assertFalse(result.error, result.data)
        self.assertEqual([task["id"] for task in result.data["tasks"]], ["trip"])
        self.assertEqual(result.data["scope"], "active")

    async def test_briefing_natural_sensor_label_and_canonical_message(self):
        self.live_briefing_fixture()
        args = dict(self.args, briefing_sensor="sensor.test", briefing_sensor_label="A garázs hőmérséklete", message="Mondd el a szenzor aktuális értékét.")
        result = await self.call(args)
        self.assertFalse(result.error, result.data)
        proposal = self.turn["proposal"]
        self.assertEqual(proposal["message"], "Aktuális tájékoztatás.")
        self.assertEqual(proposal["trigger"]["briefing"]["sensor_label"], "A garázs hőmérséklete")
        self.assertEqual(proposal["trigger"]["briefing"]["sensor"], "sensor.test")

    async def test_hu_incomplete_create_asks_only_missing_schedule(self):
        for text in ("Emlékeztesd Apát a bevásárlásra!", "Figyelmeztesd Apát, hogy hívja fel a szerelőt!"):
            with self.subTest(text=text):
                self.turn.update(request_text=text)
                self.hass.states["person.test"].attributes["friendly_name"]="Apa"
                result=await self.call({"operation":"create","recipient":"Apa","message":"Hívd fel a szerelőt!"})
                self.assertFalse(result.error, result.data)
                self.assertEqual(self.turn["missing"],"trigger")
                self.assertEqual(self.turn["resolved_recipient"],"person.test")
                self.assertFalse(result.data["saved"])
                self.assertNotIn("proposal",self.turn)
                self.turn.clear()
                self.turn.update(entry_id="test",operation="create",active=True)
        self.registry.create.assert_not_awaited()

    async def test_hu_missing_message_retains_valid_time_and_recipient(self):
        self.hass.states["person.test"].attributes["friendly_name"]="Apa"
        self.turn["request_text"]="Emlékeztesd Apát holnap reggel nyolckor!"
        result=await self.call({"operation":"create","recipient":"Apa","at":self.args["at"]})
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.turn["missing"],"message")
        self.assertEqual(self.turn["resolved_recipient"],"person.test")
        self.assertEqual(self.turn["retained_trigger"],{"type":"time","at":self.args["at"]})
        self.assertFalse(result.data["saved"])
        self.assertNotIn("proposal",self.turn)
        self.registry.create.assert_not_awaited()

    async def test_hu_explicit_clarification_retains_known_recipient(self):
        self.hass.states["person.test"].attributes["friendly_name"]="Apa"
        self.turn["request_text"]="Emlékeztesd Apát a bevásárlásra!"
        result=await self.call({"operation":"clarify","missing":"time","recipient":"Apa"})
        self.assertFalse(result.error,result.data)
        self.assertEqual(self.turn["resolved_recipient"],"person.test")
        self.assertEqual(self.turn["missing"],"time")
        self.registry.create.assert_not_awaited()

    async def test_hu_malformed_model_time_never_writes_or_claims_success(self):
        self.live_briefing_fixture()
        for value in ("2099-02-30T10:00:00+00:00","2099-01-01T25:00:00+00:00",
                      "2099-01-01T10:99:00+00:00","2099-01-01T10:00:00","2000-01-01T10:00:00+00:00"):
            with self.subTest(value=value):
                self.turn["request_text"]="Emlékeztesd Apát a bevásárlásra!"
                result=await self.call(dict(self.args,at=value))
                self.assertTrue(result.error or result.data.get("question"),result.data)
                self.assertNotIn("proposal",self.turn)
                self.assertNotIn("verified",self.turn)
                self.turn.pop("question",None)
        self.registry.create.assert_not_awaited()
        self.hass.services.async_call.assert_not_awaited()

    async def test_hu_wrong_explicit_recipient_cannot_override_resolved_clarification(self):
        self.hass.states["person.test"].attributes["friendly_name"]="Apa"
        self.entry.options["proactive_recipients"]["person.other"]=""
        self.hass.states["person.other"]=SimpleNamespace(attributes={"friendly_name":"Anya"})
        self.turn.update(request_text="Apát, ne Anyát!",resolved_recipient="person.test")
        result=await self.call(dict(self.args,recipient="Anya"))
        self.assertTrue(result.error)
        self.assertNotIn("proposal",self.turn)
        self.registry.create.assert_not_awaited()

    async def test_hu_impossible_explicit_schedule_cannot_be_silently_substituted(self):
        self.live_briefing_fixture()
        self.hass.states["person.test"].attributes["friendly_name"]="Apa"
        for text in (
            "Emlékeztesd Apát február 30-án, hogy induljon!",
            "Február harmincadikán emlékeztesd Apát a számlára!",
            "Szólj Apának április 31-én a találkozó miatt!",
            "Szólj Apának 2027. február 29-én, hogy induljon!",
            "Emlékeztesd Apát holnap 25:00-kor a találkozóra!",
            "Szólj Apának 8:75-kor, hogy induljon!",
            "Szólj Apának mínusz öt perc múlva, hogy induljon!",
            "Szólj Apának -5 perc múlva, hogy induljon!",
            "Emlékeztesd Apát nulla perc múlva a találkozóra!",
        ):
            with self.subTest(text=text):
                self.turn.clear()
                self.turn.update(entry_id="test",operation="create",active=True,request_text=text)
                # A plausible-looking valid ISO date supplied by the model
                # is NOT evidence that the explicitly invalid user date was fixed.
                result=await self.call(dict(self.args,recipient="Apa"))
                self.assertFalse(result.error,result.data)
                self.assertEqual(self.turn["missing"],"time")
                self.assertIn("?",result.data["question"])
                self.assertFalse(result.data["saved"])
                self.assertNotIn("proposal",self.turn)
        self.registry.create.assert_not_awaited()
        self.hass.services.async_call.assert_not_awaited()

    async def test_hu_invalid_date_mentioned_in_message_is_not_schedule(self):
        self.live_briefing_fixture()
        self.turn["request_text"]="Emlékeztesd Apát holnap, hogy javítsa ki a február 30-án szereplő hibás dátumot!"
        result=await self.call(dict(self.args,message="Javítsd ki a február 30-i hibás dátumot!"))
        self.assertFalse(result.error,result.data)
        self.assertTrue(result.data["confirmation_required"])
        self.assertNotIn("question",self.turn)
        self.registry.create.assert_not_awaited()

    async def test_hu_valid_explicit_correction_does_not_repeat_old_invalid_date(self):
        self.live_briefing_fixture()
        self.turn.update(request_text="Emlékeztesd Apát február 30-án!\nQuestion: Mikor?\nUser clarification: Március 2-án.",
                         schedule_text="2099. március 2-án.",answered_missing="time")
        result=await self.call(dict(self.args,at="2099-03-02T10:00:00+00:00"))
        self.assertFalse(result.error,result.data)
        self.assertTrue(result.data["confirmation_required"])
        self.assertNotIn("question",self.turn)
        self.registry.create.assert_not_awaited()

    async def test_hu_wrapper_correction_and_missing_trigger_keep_recipient_and_require_confirmation(self):
        import ast
        from contextlib import nullcontext
        from contextvars import ContextVar
        from datetime import datetime, timedelta, timezone

        self.live_briefing_fixture()
        self.hass.states["person.test"].attributes["friendly_name"]="Apa"
        drafts=importlib.import_module(NAME+".proactive_draft")
        routing=importlib.import_module(NAME+".proactive_intent")
        confirmation=importlib.import_module(NAME+".proactive_confirmation")
        relative=importlib.import_module(NAME+".proactive_relative_time")
        key=("chat","user",None,None)
        chat=SimpleNamespace(conversation_id="chat",content=[])
        chat_module=ModuleType("homeassistant.components.conversation.chat_log")
        chat_module.current_chat_log=ContextVar("current_chat_log",default=chat)
        patcher=patch.dict(sys.modules,{chat_module.__name__:chat_module})
        patcher.start()
        self.addCleanup(patcher.stop)
        calls=[]
        async def upstream(*args,**kwargs):
            calls.append(kwargs["text"])
            if len(calls)==1:
                result=await self.call(first_args)
                self.assertFalse(result.error,result.data)
                self.assertFalse(result.data["saved"])
                self.assertEqual(self.module.reminder_turn.get()["missing"],expected_missing)
            else:
                result=await self.call({"operation":"create","message":"Hívd fel a szerelőt!",
                                        "at":"2099-01-01T10:00:00+00:00"})
                self.assertFalse(result.error,result.data)
                self.assertTrue(result.data["confirmation_required"])
            return SimpleNamespace(conversation_id="chat")

        env=dict(MUTATION_ACK=routing.MUTATION_ACK,travel_request=routing.travel_request,
                 reminder_turn=self.module.reminder_turn,resolve_relative_time=relative.resolve_relative_time,
                 reminder_tool_scope=lambda chat:nullcontext(),suppress_nested_text=nullcontext,
                 conversation=SimpleNamespace(async_converse=upstream),session_key=drafts.session_key,
                 recipient_names=self.module.recipient_names,describe=confirmation.describe,
                 extract_spoken_answer=lambda result:"",_LOGGER=Mock())
        tree=ast.parse((ROOT/"conversation.py").read_text())
        node=next(n for c in tree.body if isinstance(c,ast.ClassDef) and c.name=="RecallAgent"
                  for n in c.body if isinstance(n,ast.AsyncFunctionDef) and n.name=="_process_reminder")
        exec(compile(ast.Module(body=[node],type_ignores=[]),"<actual reminder wrapper>","exec"),env)
        for text,expected_missing,first_args in (
            ("Emlékeztesd Apát, hogy hívja fel a szerelőt!","trigger",
             {"operation":"create","recipient":"Apa","message":"Hívd fel a szerelőt!"}),
            ("Emlékeztesd Apát február 30-án, hogy hívja fel a szerelőt!","time",
             {"operation":"create","recipient":"Apa","message":"Hívd fel a szerelőt!","at":self.args["at"]}),
        ):
            with self.subTest(text=text):
                calls.clear()
                chat._nabu_reminder_pending=None
                self.registry.create.reset_mock()
                agent=SimpleNamespace(entry=self.entry,hass=self.hass,_reminder_drafts=drafts.Drafts(),
                                      _reminder_reply=lambda user,speech,cid,continuing,recorded=False:(speech,continuing))
                user=SimpleNamespace(text=text,context=SimpleNamespace(user_id="user"),device_id=None,
                                     satellite_id=None,conversation_id="chat",language="hu")
                reply=await env["_process_reminder"](agent,user,"upstream","create",key=key)
                self.assertTrue(reply[1],reply)
                draft=agent._reminder_drafts.take(key)
                self.assertEqual(draft["recipient"],"person.test")
                self.assertEqual(draft["missing"],expected_missing)
                self.registry.create.assert_not_awaited()
                user.text="Öt perc múlva."
                before=datetime.now(timezone.utc)
                reply=await env["_process_reminder"](agent,user,"upstream","create",key=key,draft=draft,
                                                      resolved_recipient=draft["recipient"])
                after=datetime.now(timezone.utc)
                self.assertTrue(reply[1],reply)
                proposed=agent._reminder_drafts.take(key)
                self.assertEqual(proposed["operation"],"confirm")
                proposal=proposed["proposal"]
                self.assertEqual(proposal["recipient"],"person.test")
                at=datetime.fromisoformat(proposal["trigger"]["at"])
                self.assertLessEqual(before+timedelta(minutes=5),at)
                self.assertLessEqual(at,after+timedelta(minutes=5))
                self.registry.create.assert_not_awaited()
                await confirmation.commit(self.hass,self.entry,self.registry,proposal)
                self.registry.create.assert_awaited_once()
                self.assertEqual(self.registry.create.await_args.kwargs["recipient"],"person.test")
