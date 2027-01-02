"""Agenda boundaries with synthetic data. No provider, devices or network."""
import asyncio
import importlib
from pathlib import Path
import stat
import sys
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "nabu_recall"


def module(name, **values):
    result = ModuleType(name)
    result.__dict__.update(values)
    return result


def require_admin(handler):
    async def guarded(hass, connection, msg):
        if not connection.user.is_admin:
            raise PermissionError
        await handler(hass, connection, msg)
    return guarded


PACKAGE = "_agenda_phase1_test"
parent = module(PACKAGE, __path__=[str(ROOT)], AGENDA_OWNER="nabu_recall_agenda_owner")
with patch.dict(sys.modules, {
    PACKAGE: parent,
    "probatio": module("probatio", Schema=lambda fields: Mock(side_effect=lambda value: value), Required=lambda name: name,
                       Optional=lambda name: name, In=lambda values: values),
    "homeassistant": module("homeassistant"),
    "homeassistant.auth.permissions.const": module("homeassistant.auth.permissions.const",
                                                  POLICY_READ="read", POLICY_CONTROL="control"),
    "homeassistant.exceptions": module("homeassistant.exceptions", HomeAssistantError=RuntimeError),
    "homeassistant.components": module("homeassistant.components", websocket_api=SimpleNamespace(
        websocket_command=lambda _: lambda handler: handler,
        require_admin=require_admin, async_response=lambda handler: handler,
        async_register_command=lambda hass, fn: hass.commands.append(fn))),
    "homeassistant.components.http": module("homeassistant.components.http",
                                            StaticPathConfig=lambda *args: args),
    "homeassistant.helpers": module("homeassistant.helpers"),
    "homeassistant.helpers.llm": module("homeassistant.helpers.llm", Tool=object,
        ToolAnnotations=lambda **kwargs: kwargs, ToolResult=lambda data, error=False:
        SimpleNamespace(data=data, error=error)),
}):
    setup = importlib.import_module(PACKAGE + ".agenda")
    card_writes = importlib.import_module(PACKAGE + ".agenda.writes")
    models = importlib.import_module(PACKAGE + ".agenda.model")
    agenda_tool = importlib.import_module(PACKAGE + ".agenda.tool")
    read_capability = importlib.import_module(PACKAGE + ".memory_tool")


def fixture():
    return {
        "allow_assist": True,
        "people": {
            "qa_a": {"name": "Teszt A", "person_entity": "person.agenda_qa",
                     "notification_targets": ["notify.agenda_fixture"]},
            "qa_b": {"name": "Teszt B"},
        },
        "locations": {"origin": "Teszt kiindulás", "studio": "Teszt cél"},
        "simulation": {"positions": {"person.agenda_qa": "origin"},
                       "travel_times": [{"origin_id": "origin", "destination_id": "studio", "minutes": 35}]},
    }


class AgendaTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.hass = SimpleNamespace(
            data={}, config=SimpleNamespace(path=lambda *args: str(Path(self.temp.name).joinpath(*args)),
                                             time_zone="Europe/Budapest"),
            http=SimpleNamespace(async_register_static_paths=AsyncMock()), commands=[],
            async_add_executor_job=asyncio.to_thread,
        )
        self.register_admin_service = Mock()
        self.mobile = SimpleNamespace(available=Mock(), async_send=AsyncMock())
        self.service_error = type("HomeAssistantError", (Exception,), {})
        with patch.dict(sys.modules, {
            "homeassistant.exceptions": module("homeassistant.exceptions", HomeAssistantError=self.service_error),
            "homeassistant.helpers.service": module("homeassistant.helpers.service",
                async_register_admin_service=self.register_admin_service),
            PACKAGE + ".agenda.providers": SimpleNamespace(Mobile=lambda _hass: self.mobile),
        }):
            await setup.async_enable(self.hass, fixture())
        self.runtime = self.hass.data[setup.DATA_KEY]

    async def test_test_notification_registers_as_admin_service_and_validates_target(self):
        self.register_admin_service.assert_called_once()
        hass, domain, name, handler = self.register_admin_service.call_args.args
        self.assertEqual((hass, domain, name), (self.hass, "nabu_recall", "agenda_test_notification"))
        with self.assertRaises(self.service_error):
            await handler(SimpleNamespace(data={"target": "light.desk"}))
        self.mobile.available.return_value = False
        with self.assertRaises(self.service_error):
            await handler(SimpleNamespace(data={"target": "notify.mobile_app_missing"}))
        self.mobile.async_send.assert_not_awaited()
        self.mobile.available.return_value = True
        await handler(SimpleNamespace(data={"target": "notify.mobile_app_test"}))
        self.mobile.async_send.assert_awaited_once_with(
            "notify.mobile_app_test", "Nabu Recall Agenda próbaértesítés")

    async def test_test_notification_person_uses_configured_target_only(self):
        handler = self.register_admin_service.call_args.args[3]
        self.mobile.available.return_value = True
        await handler(SimpleNamespace(data={"person": "person.agenda_qa"}))
        self.mobile.async_send.assert_awaited_once_with(
            "notify.agenda_fixture", "Nabu Recall Agenda próbaértesítés")
        for data in ({}, {"person": "person.unknown"}, {"person": "person.agenda_qa", "target": "notify.test"}):
            with self.assertRaises(self.service_error):
                await handler(SimpleNamespace(data=data))
        self.assertEqual(self.mobile.async_send.await_count, 1)
        raw = fixture()
        raw["people"]["qa_a"]["notification_targets"] = []
        self.runtime.config = models.configuration(raw)
        self.mobile.automatic_targets = Mock(return_value=("notify.mobile_app_auto",))
        self.mobile.async_send.reset_mock()
        await handler(SimpleNamespace(data={"person": "person.agenda_qa"}))
        self.mobile.async_send.assert_awaited_once_with(
            "notify.mobile_app_auto", "Nabu Recall Agenda próbaértesítés")
        self.mobile.automatic_targets.return_value = ()
        with self.assertRaises(self.service_error):
            await handler(SimpleNamespace(data={"person": "person.agenda_qa"}))
        self.assertEqual(self.mobile.async_send.await_count, 1)

    async def test_optional_person_and_location_and_private_restart(self):
        item = (await self.runtime.execute({
            "action": "create", "title": "Cím: emlékezz és töröld", "starts_at": "2027-01-02",
        }))["item"]
        self.assertIsNone(item["person_id"])
        self.assertIsNone(item["location"])
        self.assertEqual(item["departure"], {"status": "needs_time"})
        path = self.runtime.storage.path
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(self.hass.commands, [setup.async_agenda_command])
        url, source, cache = self.hass.http.async_register_static_paths.await_args.args[0][0]
        self.assertEqual(url, setup.CARD_URL)
        self.assertNotEqual(setup.CARD_PATH, setup.CARD_URL)
        self.assertTrue(Path(source).is_file())
        self.assertIs(cache, False)

        restored = setup.Registry(models.configuration({}), self.runtime.storage)
        await restored.load()
        self.assertEqual(restored.snapshot(), [item])

    async def test_departure_is_simulated_and_utc_arithmetic_handles_dst(self):
        item = (await self.runtime.execute({
            "action": "create", "title": "Teszt program", "starts_at": "2027-03-28T03:20:00+02:00",
            "person_id": "qa_a", "destination_id": "studio", "buffer_minutes": 5,
        }))["item"]
        self.assertEqual(item["departure"], {"status": "simulated",
            "departure_at": "2027-03-28T00:40:00+00:00", "travel_minutes": 35, "buffer_minutes": 5})
        self.assertEqual(item["person_name"], "Teszt A")
        self.assertNotIn("person_entity", item)
        self.assertNotIn("notification_targets", item)
        self.assertNotIn("person_entity", self.runtime.catalog()["people"]["qa_a"])
        self.assertEqual(self.runtime.catalog(admin=True)["people"]["qa_a"]["notification_targets"],
                         ("notify.agenda_fixture",))

    async def test_assist_presents_local_time_and_preserves_utc_storage(self):
        item = (await self.runtime.execute({
            "action": "create", "title": "Stúdiópróba", "starts_at": "2027-01-03T14:00:00+01:00",
            "person_id": "qa_a", "destination_id": "studio", "buffer_minutes": 10,
        }))["item"]
        data = agenda_tool.present_local_time({"items": [item]}, "Europe/Budapest")
        localized = data["items"][0]
        self.assertEqual(data["time_zone"], "Europe/Budapest")
        self.assertEqual(localized["starts_at"], "2027-01-03T14:00:00+01:00")
        self.assertEqual(localized["departure"]["departure_at"], "2027-01-03T13:15:00+01:00")
        self.assertEqual(item["departure"]["departure_at"], "2027-01-03T12:15:00+00:00")
        self.assertEqual(self.runtime.snapshot(), [item])

    async def test_assign_and_unassign_keep_other_fields(self):
        created = (await self.runtime.execute({
            "action": "create", "title": "Séta", "starts_at": "2027-01-02T18:00+01:00",
            "destination_id": "studio", "location": "Egy cím, szabad szöveg",
        }))["item"]
        self.assertEqual(created["departure"]["status"], "needs_origin")
        item_id = created["id"]
        assigned = (await self.runtime.execute({
            "action": "assign", "item_id": item_id, "person_id": "qa_a",
        }))["item"]
        self.assertEqual(assigned["departure"]["status"], "simulated")
        self.assertEqual(assigned["location"], created["location"])
        unassigned = (await self.runtime.execute({"action": "unassign", "item_id": item_id}))["item"]
        self.assertEqual(unassigned, created)

    async def test_departure_with_explicit_origin_without_person(self):
        args = {"action": "create", "title": "Séta", "starts_at": "2027-01-02T18:00+01:00",
                "origin_id": "origin", "destination_id": "studio"}
        item = (await self.runtime.execute(args))["item"]
        self.assertIsNone(item["person_id"])
        self.assertEqual(item["departure"]["departure_at"], "2027-01-02T16:25:00+00:00")
        update = {"action": "update", "item_id": item["id"]}
        item = (await self.runtime.execute({**update, "destination_id": "origin"}))["item"]
        self.assertEqual(item["departure"], {"status": "route_unavailable"})
        item = (await self.runtime.execute({**update, "destination_id": None}))["item"]
        self.assertEqual(item["departure"], {"status": "needs_destination"})

    async def test_invalid_or_failed_write_publishes_no_change(self):
        args = {"action": "create", "title": "Séta", "starts_at": "2027-01-02"}
        for action in ({**args, "starts_at": "holnap"},
                       {**args, "starts_at": "2027-01-02T18:00:00"},
                       {**args, "person_id": "unknown"}, {**args, "buffer_minutes": True},
                       {**args, "operation": "other"}):
            with self.assertRaises(models.AgendaError):
                await self.runtime.execute(action)
        await self.runtime.execute(args)
        original = self.runtime.snapshot()
        with patch.object(self.runtime.storage, "async_save", side_effect=OSError):
            with self.assertRaises(OSError):
                await self.runtime.execute({**args, "title": "Másik program"})
        self.assertEqual(self.runtime.snapshot(), original)
        self.assertEqual(len((await self.runtime.storage.async_load())["items"]), 1)

    async def test_concurrent_writes_persist_and_corrupt_state_is_rejected(self):
        args = {"action": "create", "title": "Séta", "starts_at": "2027-01-02"}
        repeated = await asyncio.gather(*(self.runtime.execute(args) for _ in range(5)))
        self.assertEqual(len({result["item"]["id"] for result in repeated}), 1)
        await asyncio.gather(*(self.runtime.execute({**args, "title": f"Program {i}"}) for i in range(4)))
        self.assertEqual(len(self.runtime.snapshot()), 5)
        self.assertEqual(len((await self.runtime.storage.async_load())["items"]), 5)
        self.runtime.storage.path.write_text("invalid")
        with self.assertRaises(ValueError):
            await self.runtime.load()
        self.assertEqual(len(self.runtime.snapshot()), 5)

    async def test_cancellation_keeps_memory_and_disk_consistent(self):
        ready, finish = asyncio.Event(), asyncio.Event()
        save = self.runtime.storage.async_save

        async def stalled(data):
            ready.set()
            await finish.wait()
            await save(data)

        with patch.object(self.runtime.storage, "async_save", stalled):
            task = asyncio.create_task(self.runtime.execute({
                "action": "create", "title": "Séta", "starts_at": "2027-01-02",
            }))
            await ready.wait()
            task.cancel()
            finish.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(len(self.runtime.snapshot()), 1)
        self.assertEqual(len((await self.runtime.storage.async_load())["items"]), 1)

    async def test_list_survives_unknown_and_failing_calendar_write_capabilities(self):
        class ReadOnly:
            supported_features = None

        class ProviderError(Exception):
            pass

        class BrokenProvider:
            @property
            def supported_features(self):
                raise ProviderError("QA provider capability lookup failed")

        calendars = {"calendar.read_only": ReadOnly(), "calendar.broken": BrokenProvider(),
                     "calendar.local": SimpleNamespace(supported_features=3)}
        overlay = self.runtime.overlay
        rows = [{"title": "Olvasható esemény"}]
        connection = SimpleNamespace(user=SimpleNamespace(is_admin=True), send_result=Mock(), send_error=Mock())
        fake = {
            PACKAGE: parent, setup.__name__: setup, card_writes.__name__: card_writes,
            "homeassistant.components.calendar.const": module(
                "homeassistant.components.calendar.const",
                CalendarEntityFeature=SimpleNamespace(CREATE_EVENT=1, DELETE_EVENT=2)),
            PACKAGE + ".google_calendar": module(PACKAGE + ".google_calendar", google_target=lambda *_: None),
        }
        with patch.dict(sys.modules, fake), patch.object(overlay, "rows",
                AsyncMock(return_value={"events": rows, "legacy": [], "failed": []})), patch.object(
                    overlay.feed, "_entity", side_effect=lambda calendar: (calendars[calendar], None)):
            await setup.async_agenda_command(self.hass, connection, {
                "id": 8, "calendars": list(calendars), "start": "2027-01-02T00:00:00+00:00",
                "end": "2027-01-03T00:00:00+00:00"})
        connection.send_error.assert_not_called()
        result = connection.send_result.call_args.args[1]
        self.assertEqual(result["events"], rows)
        self.assertEqual(result["calendar_writes"], {"calendar.local": {"create": True, "delete": True}})

    async def test_websocket_family_calendar_permissions(self):
        permissions = SimpleNamespace(check_entity=Mock(side_effect=lambda calendar, policy:
            calendar == "calendar.shared" or (calendar == "calendar.read_only" and policy == "read")))
        connection = SimpleNamespace(user=SimpleNamespace(is_admin=False, permissions=permissions),
                                     send_result=Mock(), send_error=Mock())
        query = {"id": 1, "start": "2027-01-02T00:00:00+00:00", "end": "2027-01-03T00:00:00+00:00"}
        calendars = ["calendar.private", "calendar.shared", "calendar.read_only"]
        rows = {"events": [{"calendar": "calendar.shared", "title": "Családi program",
                            "id": "test", "observed_start": query["start"], "delete_revision": "rev",
                            "departure": {"status": "waze", "travel_minutes": 12, "origin": "private"}},
                           {"calendar": "calendar.read_only", "title": "Olvasható", "delete_revision": "secret"}],
                "failed": [], "legacy": [{"title": "Régi privát program"}]}
        overlay = self.runtime.overlay
        writes = {"calendar.shared": {"create": True, "delete": True}}
        with patch.dict(sys.modules, {PACKAGE + ".agenda.writes": card_writes}), patch.object(
                card_writes, "capabilities", return_value=writes) as capabilities, patch.object(
                overlay, "calendars", return_value=calendars), patch.object(
                overlay, "rows", AsyncMock(return_value=rows)) as read:
            for selection in ({}, {"calendars": calendars}):
                await setup.async_agenda_command(self.hass, connection, {**query, **selection})
                self.assertEqual(read.call_args.args[0], ("calendar.shared", "calendar.read_only"))
                capabilities.assert_called_with(self.hass, overlay, ("calendar.shared",))
                self.assertEqual(connection.send_result.call_args.args[1], {
                    "events": [{"calendar": "calendar.shared", "title": "Családi program",
                                "id": "test", "observed_start": query["start"], "delete_revision": "rev",
                                "departure": {"status": "waze", "travel_minutes": 12}},
                               {"calendar": "calendar.read_only", "title": "Olvasható", "departure": {}}],
                    "failed": [], "legacy": [], "calendar_writes": writes,
                })
            read.reset_mock()
            await setup.async_agenda_command(self.hass, connection, {**query, "calendars": ["calendar.private"]})
            read.assert_not_awaited()
            connection.send_result.assert_called_with(1, {"events": [], "failed": [], "legacy": []})
        connection.send_error.assert_not_called()

    async def test_family_can_write_only_permitted_calendars(self):
        grants = {"calendar.shared": {"control", "read"}, "calendar.read_only": {"read"},
                  "calendar.blind": {"control"}}
        permissions = SimpleNamespace(check_entity=lambda calendar, policy: policy in grants.get(calendar, ()))
        connection = SimpleNamespace(user=SimpleNamespace(is_admin=False, permissions=permissions),
                                     send_result=Mock(), send_error=Mock())
        fake = {PACKAGE + ".agenda.writes": card_writes,
                "homeassistant.exceptions": module("homeassistant.exceptions", HomeAssistantError=RuntimeError)}
        with patch.dict(sys.modules, fake), patch.object(card_writes, "mutate",
                AsyncMock(return_value={"verified_write": True})) as mutate:
            for action in ("create_event", "delete_event"):
                for calendar in ("calendar.read_only", "calendar.private", "calendar.blind"):
                    await setup.async_agenda_command(self.hass, connection, {"id": 1, action: {"calendar": calendar}})
                    self.assertEqual(connection.send_error.call_args.args[:2], (1, "unauthorized"))
                args = {"calendar": "calendar.shared"}
                await setup.async_agenda_command(self.hass, connection, {"id": 2, action: args})
                mutate.assert_awaited_once_with(self.hass, connection, self.runtime.overlay, action, args)
                connection.send_result.assert_called_with(2, {"verified_write": True})
                mutate.reset_mock()

    async def test_websocket_admin_and_ai_scope(self):
        connection = SimpleNamespace(user=SimpleNamespace(is_admin=False),
                                     send_result=Mock(), send_error=Mock())
        for action in ("link_legacy", "set_event"):
            await setup.async_agenda_command(self.hass, connection, {"id": 1, action: {}})
            self.assertEqual(connection.send_error.call_args.args[:2], (1, "unauthorized"))
        connection.send_result.assert_not_called()
        connection.user.is_admin = True
        await setup.async_agenda_command(self.hass, connection, {"id": 2,
            "start": "2027-01-02T00:00:00+00:00", "end": "2027-01-03T00:00:00+00:00"})
        connection.send_result.assert_called_once_with(2, {
            "events": [], "failed": [], "legacy": [], "default_calendar": None,
            "people": {"qa_a": {"name": "Teszt A"}, "qa_b": {"name": "Teszt B"}},
        })

        await setup.async_agenda_command(self.hass, connection, {"id": 3, "create_event": {}, "delete_event": {}})
        self.assertEqual(connection.send_error.call_args.args[:2], (3, "invalid_fields"))

        entry = SimpleNamespace(entry_id="fixture", data={"upstream": "conversation.synthetic"})
        self.hass.data[parent.AGENDA_OWNER] = entry.entry_id
        tool = agenda_tool.AgendaTool(entry)
        read = read_capability.MemoryRead(entry, None, "A teljes, eredeti próbamondat.", [], None)
        inp = SimpleNamespace(tool_args={"action": "catalog"})
        context = SimpleNamespace(agent_id=entry.data["upstream"], context=SimpleNamespace(user_id="qa"))
        self.hass.auth = SimpleNamespace(async_get_user=AsyncMock(
            return_value=SimpleNamespace(is_admin=False, is_active=True)))
        self.assertTrue((await tool.async_call(self.hass, inp, context)).error)
        with read.scope():
            self.assertTrue((await tool.async_call(self.hass, inp, context)).error)
            self.hass.auth.async_get_user.return_value.is_admin = True
            context.agent_id = "conversation.other"
            self.assertTrue((await tool.async_call(self.hass, inp, context)).error)
            context.agent_id = entry.data["upstream"]
            with patch.object(tool, "_execute", new_callable=AsyncMock,
                              return_value={"people": {}}) as execute:
                self.assertFalse((await tool.async_call(self.hass, inp, context)).error)
                execute.assert_awaited_once()
        self.assertEqual(len(self.runtime.snapshot()), 0)

    def test_configuration_accepts_home_assistant_yaml_container_subclasses(self):
        class NodeDict(dict):
            pass

        class NodeList(list):
            pass

        def annotate(value):
            if isinstance(value, dict):
                return NodeDict((key, annotate(item)) for key, item in value.items())
            if isinstance(value, list):
                return NodeList(annotate(item) for item in value)
            return value

        raw = annotate(fixture())
        config = models.configuration(raw)
        self.assertEqual(config.simulator.travel_times.minutes("origin", "studio"), 35)
        self.assertEqual(config.people["qa_a"].person_entity, "person.agenda_qa")

    def test_bad_profile_and_invalid_route(self):
        with self.assertRaises(models.AgendaError):
            models.configuration({"people": {"a": {"name": "Test", "person_entity": "device_tracker.qa"}}})
        with self.assertRaises(models.AgendaError):
            models.configuration({"people": {"a": {"name": "Test", "notification_targets": ["light.qa"]}}})
        settings = fixture()
        settings["simulation"]["travel_times"][0]["destination_id"] = "unknown"
        with self.assertRaises(models.AgendaError):
            models.configuration(settings)
