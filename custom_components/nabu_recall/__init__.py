"""Companion conversation integration for Nabu Recall."""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    settings = config.get("nabu_recall")
    if isinstance(settings, dict) and "agenda" in settings:
        try:
            from .agenda import async_enable

            await async_enable(hass, settings["agenda"])
        except Exception as exc:
            _LOGGER.warning("Optional Nabu Recall Agenda unavailable (%s)", type(exc).__name__)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    await hass.config_entries.async_forward_entry_setups(entry, ["conversation"])
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, ["conversation"])
