"""Check optional calendar configuration without an installed HA runtime."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, patch
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"


class FakeFlowBase:
    _config_entry = None
    @property
    def config_entry(self):
        return self._config_entry
    async def async_set_unique_id(self, unique_id):
        self._unique_id = unique_id
    def _abort_if_unique_id_configured(self):
        pass
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__()
    def async_show_form(self, **kwargs):
        return {"type": "form", **kwargs}
    def async_create_entry(self, **kwargs):
        return {"type": "create_entry", **kwargs}
    def async_show_menu(self, **kwargs):
        return {"type": "menu", **kwargs}
    def async_abort(self, **kwargs):
        return {"type": "abort", **kwargs}
    def add_suggested_values_to_schema(self, schema, suggested):
        return schema


class FakeVol:
    UNDEFINED = object()
    @staticmethod
    def Schema(shape):
        return shape
    @staticmethod
    def Optional(key, default=None):
        return key
    @staticmethod
    def Required(key, default=None):
        return key


class CalendarOptionsTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.fake = {}
        def mod(name, **kwargs):
            m = ModuleType(name)
            m.__dict__.update(kwargs)
            self.fake[name] = m
            return m

        mod("voluptuous", Schema=FakeVol.Schema,
            Optional=FakeVol.Optional, Required=FakeVol.Required,
            UNDEFINED=FakeVol.UNDEFINED)
        mod("homeassistant")
        mod("homeassistant.config_entries",
            ConfigFlow=FakeFlowBase, OptionsFlow=FakeFlowBase)
        self.fake["homeassistant"].config_entries = self.fake["homeassistant.config_entries"]
        mod("homeassistant.helpers")
        selector = mod("homeassistant.helpers.selector",
                       BooleanSelector=lambda: bool,
                       EntitySelector=lambda config: config,
                       EntitySelectorConfig=lambda **config: config,
                       TextSelector=lambda config=None: config,
                       TextSelectorConfig=lambda type: type,
                       TextSelectorType=SimpleNamespace(PASSWORD="password"),
                       SelectSelector=lambda config: config, SelectSelectorConfig=dict,
                       SelectSelectorMode=SimpleNamespace(DROPDOWN="dropdown"),
                       NumberSelector=lambda config: config, NumberSelectorConfig=dict,
                       NumberSelectorMode=SimpleNamespace(BOX="box"),
                       ObjectSelector=lambda config: config, ObjectSelectorConfig=dict,
                       ColorRGBSelector=lambda: "rgb")
        self.fake["homeassistant.helpers"].selector = selector
        self.fake["homeassistant.helpers"].entity_registry = SimpleNamespace(
            async_get=lambda hass: SimpleNamespace(entities={}))
        mod("homeassistant.helpers.aiohttp_client",
            async_get_clientsession=lambda hass: None)
        package = mod("_calendar_config_test", AGENDA_OPTIONS="agenda", AGENDA_OWNER="agenda_owner")
        package.__path__ = [str(SOURCE)]
        agenda = mod("_calendar_config_test.agenda")
        agenda.__path__ = [str(SOURCE / "agenda")]
        mod("_calendar_config_test.agenda.providers", Mobile=None)
        class Bridge:
            def __init__(self, *args):
                pass
            async def ping(self):
                return True
        mod("_calendar_config_test.gateway", Bridge=Bridge)
        self.module_patch = patch.dict(sys.modules, self.fake)
        self.module_patch.start()
        spec = importlib.util.spec_from_file_location(
            "_calendar_config_test.config_flow", SOURCE / "config_flow.py")
        self.module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.module
        spec.loader.exec_module(self.module)

    async def asyncTearDown(self):
        sys.modules.pop("_calendar_config_test.config_flow", None)
        self.module_patch.stop()

    async def test_initial_flow_offers_calendar_and_keeps_selection(self):
        flow = self.module.ConfigFlow()
        flow.hass = object()
        form = await flow.async_step_user()
        self.assertIn("calendar_entity", form["data_schema"])
        answer = await flow.async_step_user({
            "upstream": "conversation.original",
            "url": "http://internal-addon:8765",
            "token": "x" * 32,
            "calendar_entity": "calendar.family",
        })
        self.assertEqual(answer["type"], "create_entry")
        self.assertEqual(answer["data"]["calendar_entity"], "calendar.family")

    async def test_choose_calendar_and_replace_it_without_reinstall(self):
        entry = SimpleNamespace(data={"calendar_entity": "calendar.first"},
                                options={})
        flow = self.module.CalendarOptionsFlow()
        flow._config_entry = entry
        menu = await flow.async_step_init()
        self.assertIn("agenda", menu["menu_options"])
        form = await flow.async_step_calendar()
        self.assertEqual(form["type"], "form")
        self.assertIn("calendar_entity", form["data_schema"])
        answer = await flow.async_step_calendar({"calendar_entity": "calendar.other"})
        self.assertEqual(answer["data"], {"calendar_entity": "calendar.other", "google_calendar_edit": False})
        self.assertEqual(answer["type"], "create_entry")

    async def test_calendar_is_optional_and_can_be_disabled(self):
        entry = SimpleNamespace(data={}, options={})
        flow = self.module.CalendarOptionsFlow()
        flow._config_entry = entry
        answer = await flow.async_step_calendar({})
        self.assertEqual(answer["type"], "create_entry")
        self.assertEqual(answer["data"], {"calendar_entity": "", "google_calendar_edit": False})

    async def test_google_opt_in_and_disable(self):
        flow = self.module.CalendarOptionsFlow()
        flow._config_entry = SimpleNamespace(data={}, options={"other_setting": "keep"})
        form = await flow.async_step_calendar()
        self.assertIn("google_calendar_edit", form["data_schema"])
        enabled = await flow.async_step_calendar({"calendar_entity": "calendar.family", "google_calendar_edit": True})
        self.assertIs(enabled["data"]["google_calendar_edit"], True)
        self.assertEqual(enabled["data"]["other_setting"], "keep")
        flow._config_entry.options = enabled["data"]
        disabled = await flow.async_step_calendar({"calendar_entity": "calendar.family", "google_calendar_edit": False})
        self.assertIs(disabled["data"]["google_calendar_edit"], False)

    async def test_reject_non_calendar_domain(self):
        entry = SimpleNamespace(data={}, options={})
        flow = self.module.CalendarOptionsFlow()
        flow._config_entry = entry
        answer = await flow.async_step_calendar(
            {"calendar_entity": "light.kitchen"})
        self.assertEqual(answer["type"], "form")
        self.assertEqual(answer["errors"]["calendar_entity"],
                         "invalid_calendar")

    async def test_agenda_options_support_calendars_people_and_location_lifecycle(self):
        flow = self.module.CalendarOptionsFlow()
        flow._config_entry = SimpleNamespace(entry_id="entry", options={"calendar_entity": "calendar.family"})
        flow.hass = SimpleNamespace(data={"agenda_owner": "entry"},
                                    services=SimpleNamespace(async_services=lambda: {"notify": {"mobile_app_test": {}}}))
        menu = await flow.async_step_agenda()
        self.assertIn("agenda_general", menu["menu_options"])
        chosen = await flow.async_step_agenda_general({
            "enabled": True, "allow_assist": True, "calendars": ["calendar.work"],
            "travel": "waze", "region": "eu", "position_max_age_minutes": 60, "notifications": False,
        })
        flow._config_entry.options = chosen["data"]
        self.assertEqual(chosen["data"]["calendar_entity"], "calendar.family")
        self.assertEqual(chosen["data"]["agenda"]["config"]["calendars"], ["calendar.work"])
        form = (await flow.async_step_agenda_person_add())["data_schema"]
        self.assertIn("notification_targets", form)
        self.assertNotIn("name", form)
        self.assertNotIn("device_tracker", form)
        chosen = await flow.async_step_agenda_person_add({"person_entity": "person.example",
            "notification_targets": ["notify.mobile_app_test"]})
        flow._config_entry.options = chosen["data"]
        person, = chosen["data"]["agenda"]["config"]["people"].values()
        self.assertEqual(person, {"person_entity": "person.example", "notification_targets": ["notify.mobile_app_test"]})
        duplicate = await flow.async_step_agenda_person_add({"person_entity": "person.example"})
        self.assertEqual(duplicate["errors"], {"base": "agenda_duplicate_person"})
        general = await flow.async_step_agenda_general()
        self.assertNotIn("people", general["data_schema"])
        self.assertNotIn("locations", general["data_schema"])
        self.assertIn("voice_satellite", general["data_schema"])
        changed = await flow.async_step_agenda_general({
            "enabled": True, "allow_assist": True, "calendars": ["calendar.work"],
            "travel": "waze", "region": "eu", "position_max_age_minutes": 60, "notifications": True,
            "voice_satellite": "assist_satellite.test",
        })
        self.assertEqual(changed["data"]["agenda"]["config"]["people"],
                         chosen["data"]["agenda"]["config"]["people"])
        self.assertEqual(changed["data"]["agenda"]["config"]["voice_satellite"], "assist_satellite.test")
        flow._config_entry.options = changed["data"]
        added = await flow.async_step_agenda_location_add({"name": "Munka", "zone": "zone.work"})
        flow._config_entry.options = added["data"]
        location, = added["data"]["agenda"]["config"]["locations"]
        await flow.async_step_agenda_location_select({"item": location})
        edited = await flow.async_step_agenda_location_edit({"name": "Iroda", "address": "Teszt utca 1."})
        flow._config_entry.options = edited["data"]
        self.assertEqual(edited["data"]["agenda"]["config"]["locations"][location],
                         {"name": "Iroda", "waze_destination": "Teszt utca 1."})
        removed = await flow.async_step_agenda_location_delete({"confirm": True})
        self.assertEqual(removed["data"]["agenda"]["config"]["locations"], {})

    async def test_test_notification_only_targets_the_selected_existing_phone(self):
        flow = self.module.CalendarOptionsFlow()
        flow._config_entry = SimpleNamespace(entry_id="entry", options={"agenda": {"enabled": False, "config": {}}})
        flow.hass = SimpleNamespace(services=SimpleNamespace(async_services=lambda: {
            "notify": {"mobile_app_first": {}, "mobile_app_second": {}},
        }))
        implementation = sys.modules["_calendar_config_test.agenda.options"]
        send = AsyncMock()
        with patch.object(implementation, "Mobile", return_value=SimpleNamespace(
                available=lambda target: target == "notify.mobile_app_first", async_send=send)):
            form = await flow.async_step_agenda_test_phone()
            self.assertIn("phone", form["data_schema"])
            rejected = await flow.async_step_agenda_test_phone({"phone": "notify.mobile_app_missing"})
            self.assertEqual(rejected["errors"]["base"], "agenda_phone_unavailable")
            send.assert_not_awaited()
            sent = await flow.async_step_agenda_test_phone({"phone": "notify.mobile_app_first"})
            self.assertEqual(sent["reason"], "agenda_phone_sent")
            send.assert_awaited_once_with("notify.mobile_app_first", "Nabu Recall Agenda próbaértesítés")


if __name__ == "__main__":
    unittest.main()
