"""Exercise integration setup with simulated optional-component failures."""
import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"
NAME = "_recall_failopen_test"


class FailOpenTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        config = ModuleType("homeassistant.config_entries")
        config.ConfigEntry = object
        core = ModuleType("homeassistant.core")
        core.HomeAssistant = object
        self.proactive = ModuleType(NAME + ".proactive")
        self.proactive.setup_registry = Mock(side_effect=RuntimeError("test setup failure"))
        self.proactive.unload_registry = AsyncMock(side_effect=RuntimeError("test cleanup failure"))
        services = ModuleType(NAME + ".proactive_services")
        services.register_services = Mock(side_effect=RuntimeError("test service failure"))
        travel = ModuleType(NAME + ".proactive_travel_service")
        travel.register_travel_service = Mock()
        travel.register_travel_create_service = Mock()
        spec = importlib.util.spec_from_file_location(NAME, ROOT / "__init__.py",
                                                       submodule_search_locations=[str(ROOT)])
        self.integration = importlib.util.module_from_spec(spec)
        patches = patch.dict(sys.modules, {"homeassistant.config_entries": config, "homeassistant.core": core,
                                           NAME: self.integration, self.proactive.__name__: self.proactive,
                                           services.__name__: services, travel.__name__: travel})
        patches.start()
        self.addCleanup(patches.stop)
        spec.loader.exec_module(self.integration)
        self.hass = SimpleNamespace(config_entries=SimpleNamespace(
            async_forward_entry_setups=AsyncMock(), async_unload_platforms=AsyncMock(return_value=True)))
        self.entry = object()

    async def test_service_setup_failure_is_optional(self):
        with self.assertLogs(NAME, "WARNING"):
            self.assertTrue(await self.integration.async_setup(self.hass, {}))

    async def test_registry_setup_failure_does_not_disable_conversation(self):
        with self.assertLogs(NAME, "WARNING"):
            self.assertTrue(await self.integration.async_setup_entry(self.hass, self.entry))
        self.hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(self.entry, ["conversation"])
        self.proactive.unload_registry.assert_awaited_once_with(self.hass, self.entry)

    async def test_cleanup_failure_does_not_prevent_conversation_unload(self):
        with self.assertLogs(NAME, "WARNING"):
            self.assertTrue(await self.integration.async_unload_entry(self.hass, self.entry))
