"""Exercise the actual HA options flow with real voluptuous and fake HA selectors."""
import ast
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
import voluptuous as vol
from test_proactive_config import config
from _recall_config_test.proactive_retention import retention_days, validate_days, CHOICES

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"


class FakeOptionsFlow:
    def async_show_form(self, **kwargs):
        return kwargs

    def async_create_entry(self, **kwargs):
        return kwargs

    def add_suggested_values_to_schema(self, schema, suggested):
        return schema


def load_flow():
    tree = ast.parse((ROOT / "config_flow.py").read_text())
    nodes = [n for n in tree.body if
             isinstance(n, ast.ClassDef) and n.name == "CalendarOptionsFlow"
             or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "BOOLEAN_OPTIONS" for t in n.targets)]
    selectors = SimpleNamespace(EntitySelector=lambda cfg: lambda value:value,
                                EntitySelectorConfig=lambda **kw:kw,
                                BooleanSelector=lambda:bool,
                                NumberSelector=lambda cfg:lambda value:value,
                                NumberSelectorConfig=lambda **kw:kw,
                                NumberSelectorMode=SimpleNamespace(BOX="box"))
    env = dict(vol=vol, selector=selectors, config_entries=SimpleNamespace(OptionsFlow=FakeOptionsFlow),
               normalize_recipients=config.normalize_recipients, normalize_satellites=config.normalize_satellites,
               common_buffers=config.common_buffers, clock_minutes=config.clock_minutes,
               DEFAULT_START=config.DEFAULT_START, DEFAULT_END=config.DEFAULT_END, revision=config.revision,
               retention_days=retention_days, validate_days=validate_days, CHOICES=CHOICES)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<actual HA options flow>", "exec"), env)
    return env["CalendarOptionsFlow"], env["BOOLEAN_OPTIONS"]


class OptionsFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        cls, self.flags = load_flow()
        self.flow = cls()
        self.flow.config_entry = SimpleNamespace(data={}, options={
            "proactive_enabled": True, "proactive_recipients": {"person.test":"notify.test"},
            "proactive_satellites": ["assist_satellite.test"], "proactive_app_edit": True,
            "proactive_delivery_enabled": False})
        self.flow.hass = SimpleNamespace(states={"person.test":object(), "assist_satellite.test":object()})

    async def test_switch_is_visible_with_actual_existing_default(self):
        form = await self.flow.async_step_init()
        values = form["data_schema"]({})
        self.assertEqual(values["proactive_history_days"], 14)
        self.assertIn("proactive_app_edit", values)
        self.assertTrue(values["proactive_app_edit"])
        self.assertTrue(set(self.flags) <= set(values))

    async def test_enable_and_disable_explicitly(self):
        for enabled in (False, True):
            form = await self.flow.async_step_init()
            values = form["data_schema"]({"proactive_app_edit":enabled})
            result = await self.flow.async_step_init(values)
            self.assertIs(result["data"]["proactive_app_edit"], enabled)
            self.assertFalse(result["data"]["proactive_delivery_enabled"])
            self.assertEqual(result["data"]["proactive_recipients"], {"person.test":"notify.test"})

    async def test_old_form_omission_preserves_app_edit_only(self):
        form = await self.flow.async_step_init()
        values = form["data_schema"]({})
        del values["proactive_app_edit"]
        result = await self.flow.async_step_init(values)
        self.assertTrue(result["data"]["proactive_app_edit"])

    async def test_app_edit_is_opt_in_for_new_install(self):
        self.flow.config_entry.options.pop("proactive_app_edit")
        form = await self.flow.async_step_init()
        self.assertFalse(form["data_schema"]({})["proactive_app_edit"])

    def test_all_boolean_options_have_labels_in_supported_languages(self):
        for path in (ROOT / "strings.json", ROOT / "translations/en.json", ROOT / "translations/hu.json"):
            data = json.loads(path.read_text())["options"]["step"]["init"]["data"]
            self.assertTrue(set(self.flags) <= set(data), str(path))
