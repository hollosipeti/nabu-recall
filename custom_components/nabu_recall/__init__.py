"""Companion conversation integration for Nabu Recall."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .proactive import setup_registry, unload_registry
from .proactive_services import register_services
from .proactive_travel_service import register_travel_service, register_travel_create_service

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    register_services(hass)
    register_travel_service(hass)
    register_travel_create_service(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, ["conversation"])
    setup_registry(hass, entry)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, ["conversation"])
    if unloaded:
        await unload_registry(hass, entry)
    return unloaded
