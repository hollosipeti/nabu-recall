"""Companion conversation integration for Nabu Recall."""
import logging
import asyncio

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)
AGENDA_OPTIONS = "agenda"
AGENDA_OWNER = "nabu_recall_agenda_owner"
_AGENDA_YAML = "nabu_recall_agenda_yaml"
_AGENDA_LOCK = "nabu_recall_agenda_entry_lock"


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    settings = config.get("nabu_recall")
    if isinstance(settings, dict) and "agenda" in settings:
        hass.data[_AGENDA_YAML] = settings["agenda"]
    return True


async def _async_agenda_options(hass, entry):
    if hass.data.get(AGENDA_OWNER) != entry.entry_id:
        return
    from .agenda import async_enable
    from .agenda.model import AgendaError
    from .gateway import Bridge
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    record = entry.options.get(AGENDA_OPTIONS, {})
    url, token = entry.data.get("url"), entry.data.get("token")
    memory = Bridge(async_get_clientsession(hass), url, token).agenda_place if url and token else None
    try:
        await async_enable(hass, record.get("config", {}), enabled=record.get("enabled", False),
                           default_calendar=entry.options.get("calendar_entity", entry.data.get("calendar_entity")),
                           memory=memory, google_edit=entry.options.get("google_calendar_edit", False))
    except (AgendaError, OSError, RuntimeError) as exc:
        _LOGGER.warning("Optional Nabu Recall Agenda unavailable (%s)", type(exc).__name__)


async def _async_setup_agenda(hass, entry):
    from homeassistant.components.frontend import add_extra_js_url
    from .agenda import CARD_URL, async_register
    from .agenda.model import AgendaError, configuration

    lock = hass.data.setdefault(_AGENDA_LOCK, asyncio.Lock())
    async with lock:
        await async_register(hass)
        if "frontend" in hass.config.components:
            add_extra_js_url(hass, CARD_URL)
        if AGENDA_OWNER not in hass.data:
            existing = next((candidate for candidate in hass.config_entries.async_entries(entry.domain)
                             if candidate.disabled_by is None and AGENDA_OPTIONS in candidate.options), None)
            hass.data[AGENDA_OWNER] = (existing or entry).entry_id
        if hass.data[AGENDA_OWNER] != entry.entry_id:
            return
        if AGENDA_OPTIONS not in entry.options and _AGENDA_YAML in hass.data:
            legacy = hass.data[_AGENDA_YAML]
            try:
                configuration(legacy)
            except AgendaError as exc:
                _LOGGER.warning("Invalid legacy Agenda configuration (%s)", str(exc))
            else:
                # Preserve the original YAML and the Agenda storage. Imported
                # options are authoritative even after the user disables Agenda.
                hass.config_entries.async_update_entry(entry, options={
                    **entry.options, AGENDA_OPTIONS: {"enabled": True, "config": legacy},
                })
        record = entry.options.get(AGENDA_OPTIONS, {})
        raw = record.get("config", {})
        waze = raw.get("waze")
        if isinstance(waze, dict) and "position_max_age_minutes" in waze:
            current_waze = {key: value for key, value in waze.items() if key != "position_max_age_minutes"}
            hass.config_entries.async_update_entry(entry, options={
                **entry.options, AGENDA_OPTIONS: {**record, "config": {**raw, "waze": current_waze}},
            })
        await _async_agenda_options(hass, entry)
        entry.async_on_unload(entry.add_update_listener(_async_agenda_options))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    try:
        await _async_setup_agenda(hass, entry)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        _LOGGER.warning("Optional Nabu Recall Agenda setup failed (%s)", type(exc).__name__)
    await hass.config_entries.async_forward_entry_setups(entry, ["conversation"])
    return True

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, ["conversation"])
