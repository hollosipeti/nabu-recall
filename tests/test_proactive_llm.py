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
        self.hass = SimpleNamespace(data={"nabu_recall": {"proactive_registries": {"test": self.registry}}})
        self.tool = self.module.ReminderTool(self.entry)
        self.args = {"operation": "create", "message": "Test", "recipient": "person.test", "at": "2099-01-01T10:00:00+00:00"}

    async def call(self, args):
        return await self.tool.async_call(self.hass, SimpleNamespace(tool_args=args), SimpleNamespace(assistant="conversation"))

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
        self.hass.states = {eid:SimpleNamespace(state="off") for eid in module.async_get_exposed_entities.return_value}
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
