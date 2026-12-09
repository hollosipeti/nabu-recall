"""Companion conversation integration for Nabu Recall."""
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
import logging

_LOGGER = logging.getLogger(__name__)

async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    try:
        from .proactive_services import register_services
        from .proactive_travel_service import register_travel_service, register_travel_create_service
        register_services(hass)
        register_travel_service(hass)
        register_travel_create_service(hass)
    except Exception:
        _LOGGER.warning("Nabu Recall proactive services unavailable; ordinary conversation remains enabled", exc_info=True)
    try:
        from .agenda_ws import register_agenda
        await register_agenda(hass)
    except Exception:
        _LOGGER.warning("Nabu Recall Lovelace agenda unavailable; conversation remains enabled", exc_info=True)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, ["conversation"])
    try:
        from .proactive import setup_registry
        setup_registry(hass, entry)
    except Exception:
        _LOGGER.warning("Nabu Recall proactive setup failed; ordinary conversation remains enabled", exc_info=True)
        try:
            from .proactive import unload_registry
            await unload_registry(hass, entry)
        except Exception:
            _LOGGER.warning("Nabu Recall proactive cleanup failed", exc_info=True)
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, ["conversation"])
    if unloaded:
        try:
            from .proactive import unload_registry
            await unload_registry(hass, entry)
        except Exception:
            _LOGGER.warning("Nabu Recall proactive unload failed", exc_info=True)
    return unloaded
