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
    def Optional(key, default=None, **_kwargs):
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
        mod("homeassistant.data_entry_flow", section=lambda schema, options: schema)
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

    def _flow(self, options=None, *, owner=True):
        flow = self.module.CalendarOptionsFlow()
        flow._config_entry = SimpleNamespace(entry_id="entry", data={}, options=options or {})
        flow.hass = SimpleNamespace(
            data={"agenda_owner": "entry" if owner else "other"},
            services=SimpleNamespace(async_services=lambda: {"notify": {"mobile_app_test": {}}}),
        )
        return flow

    async def test_one_form_and_calendar_update(self):
        flow = self._flow({"other_setting": "keep"})
        form = await flow.async_step_init()
        self.assertEqual(form["type"], "form")
        self.assertEqual(set(form["data_schema"]), {"connection", "calendar_settings", "agenda",
            "people_settings", "travel_settings", "delivery", "advanced"})
        self.assertNotIn("position_max_age_minutes", form["data_schema"]["travel_settings"])
        self.assertEqual(set(form["data_schema"]["people_settings"]), {"people"})
        self.assertTrue(form["data_schema"]["people_settings"]["people"]["multiple"])
        self.assertIn("locations", form["data_schema"]["travel_settings"])
        self.assertNotIn("test_phone", form["data_schema"]["delivery"])
        self.assertIn("notification_lead_minutes", form["data_schema"]["delivery"])
        nonowner = self._flow({"other_setting": "keep"}, owner=False)
        answer = await nonowner.async_step_init({"calendar_settings": {
            "calendar_entity": "calendar.other", "google_calendar_edit": True}})
        self.assertEqual(answer["data"], {"other_setting": "keep", "calendar_entity": "calendar.other",
                                          "google_calendar_edit": True})
        rejected = await nonowner.async_step_init({"calendar_settings": {"calendar_entity": "light.kitchen"}})
        self.assertEqual(rejected["errors"], {"base": "invalid_calendar"})
        cleared = await nonowner.async_step_init({"calendar_settings": {}})
        self.assertEqual(cleared["data"]["calendar_entity"], "")

    def _settings(self):
        return {
            "calendar_settings": {"calendar_entity": "calendar.family"},
            "agenda": {"calendars": ["calendar.work"]},
            "people_settings": {"people": [{"person_entity": "person.example",
                                "notification_targets": ["notify.mobile_app_test"]}]},
            "travel_settings": {"locations": [{"name": "Otthon", "waze_destination": "zone.home"}]},
            "advanced": {"paused": False, "allow_assist": True, "travel": "waze", "region": "eu"},
            "delivery": {"notifications": True, "voice_satellite": "assist_satellite.test"},
        }

    async def test_inline_save_retains_identity_and_migrates_waze_options(self):
        flow = self._flow({"agenda": {"enabled": True, "config": {
            "waze": {"region": "eu", "position_max_age_minutes": 60},
            "people": {"existing": {"person_entity": "person.example", "name": "Régi név"},
                       "alias": {"person_entity": "person.example", "name": "Másik név"}},
            "locations": {"home": "Régi otthon"},
        }}})
        settings = self._settings()
        settings["travel_settings"]["locations"][0]["id"] = "home"
        result = await flow.async_step_init(settings)
        raw = result["data"]["agenda"]["config"]
        self.assertEqual(set(raw["people"]), {"existing", "alias"})
        self.assertEqual(raw["people"]["existing"]["notification_targets"], ["notify.mobile_app_test"])
        self.assertEqual(raw["locations"], {"home": {"name": "Otthon", "waze_destination": "zone.home"}})
        self.assertNotIn("position_max_age_minutes", raw["waze"])
        settings["people_settings"]["people"].append({"person_entity": "person.example"})
        rejected = await flow.async_step_init(settings)
        self.assertEqual(rejected["errors"], {"base": "agenda_duplicate_person"})

    async def test_saving_settings_never_sends_test_notification(self):
        flow = self._flow({"agenda": {"enabled": False, "config": {"locations": {"home": "Otthon"}}}})
        settings = self._settings()
        flow.hass.services.async_call = AsyncMock()
        result = await flow.async_step_init(settings)
        self.assertEqual(result["type"], "create_entry")
        flow.hass.services.async_call.assert_not_awaited()

    async def test_list_removal_and_rename_preserve_unremoved_ids(self):
        flow = self._flow({"agenda": {"enabled": True, "config": {
            "people": {"a": {"person_entity": "person.example"}, "b": {"person_entity": "person.other"}},
            "locations": {"home": {"name": "Régi otthon", "waze_destination": "zone.home"},
                          "work": {"name": "Munka"}}}}})
        settings = self._settings()
        settings["travel_settings"]["locations"][0]["id"] = "home"
        result = await flow.async_step_init(settings)
        raw = result["data"]["agenda"]["config"]
        self.assertEqual(set(raw["people"]), {"a"})
        self.assertEqual(raw["locations"], {"home": {"name": "Otthon", "waze_destination": "zone.home"}})

    async def test_notification_lead_minutes_setting_and_validation(self):
        settings = self._settings()
        settings["delivery"]["notification_lead_minutes"] = 15.0
        flow = self._flow()
        result = await flow.async_step_init(settings)
        self.assertEqual(result["data"]["agenda"]["config"]["notification_lead_minutes"], 15)
        settings["delivery"]["notification_lead_minutes"] = -1
        flow = self._flow()
        result = await flow.async_step_init(settings)
        self.assertIn("base", result["errors"])

    async def test_arcgis_can_be_enabled_inline_without_changing_other_settings(self):
        settings = self._settings()
        flow = self._flow({"other_setting": "keep"})
        first = await flow.async_step_init(settings)
        original = first["data"]
        flow = self._flow(original)
        form = await flow.async_step_init()
        self.assertIn("arcgis_fallback", form["data_schema"]["advanced"])
        self.assertNotIn("arcgis_fallback", original["agenda"]["config"]["waze"])
        settings["advanced"]["arcgis_fallback"] = True
        settings["travel_settings"]["locations"][0]["id"] = next(iter(original["agenda"]["config"]["locations"]))
        enabled = (await flow.async_step_init(settings))["data"]
        self.assertIs(enabled["agenda"]["config"]["waze"].pop("arcgis_fallback"), True)
        self.assertEqual(enabled, original)


if __name__ == "__main__":
    unittest.main()
