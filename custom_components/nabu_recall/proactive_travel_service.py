"""Diagnostic Waze action. No task writes, scheduling or delivery."""
from time import monotonic

import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service

from .proactive import DOMAIN, RUNTIME_KEY
from .proactive_travel import REGIONS, quote
from .proactive_people import recipient_ids, common_buffers
from .proactive_travel_task import create_travel_task

SERVICE = "proactive_travel_preview"
CREATE_SERVICE = "proactive_travel_create"


def register_travel_service(hass):
    if hass.services.has_service(DOMAIN, SERVICE):
        return
    last_request = {}

    async def handle(call):
        registries = hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {})
        entry_id = call.data.get("entry_id")
        if entry_id is None and len(registries) == 1:
            entry_id = next(iter(registries))
        entry = hass.config_entries.async_get_entry(entry_id) if entry_id in registries else None
        if entry is None:
            raise ServiceValidationError("Select a loaded Nabu Recall entry")
        options = entry.options
        if not options.get("proactive_enabled") or not options.get("proactive_waze_enabled"):
            raise ServiceValidationError("Enable proactive and Waze test modes first")
        person = call.data.get("recipient")
        recipients = recipient_ids(options)
        if person is not None and person not in recipients:
            raise ServiceValidationError("Select a configured recipient")
        profile = common_buffers(options)
        arrival_buffer = call.data.get("arrival_buffer", profile.get("arrival_buffer", 15))
        preparation = call.data.get("preparation", profile.get("preparation", 10))
        now = monotonic()
        if entry_id in last_request and now - last_request[entry_id] < 30:
            raise ServiceValidationError("Wait 30 seconds between Waze previews")
        last_request[entry_id] = now
        try:
            return await quote(hass, call.data["origin"], call.data["destination"],
                               call.data["arrival_at"], arrival_buffer, preparation,
                               call.data["region"], context=call.context)
        except ValueError as exc:
            raise ServiceValidationError("Invalid travel parameters or Waze response") from exc
        except Exception as exc:
            raise HomeAssistantError("Waze estimate unavailable; no travel time was verified") from exc

    async_register_admin_service(
        hass, DOMAIN, SERVICE, handle,
        schema=vol.Schema({
            vol.Optional("entry_id"): str,
            vol.Optional("recipient"): str,
            vol.Required("origin"): str,
            vol.Required("destination"): str,
            vol.Required("arrival_at"): str,
            vol.Optional("region", default="eu"): vol.In(REGIONS),
            vol.Optional("arrival_buffer"): vol.All(int, vol.Range(min=0, max=120)),
            vol.Optional("preparation"): vol.All(int, vol.Range(min=0, max=120)),
        }), supports_response=SupportsResponse.ONLY)


def register_travel_create_service(hass):
    if hass.services.has_service(DOMAIN, CREATE_SERVICE):
        return

    async def handle(call):
        registries = hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {})
        entry_id = call.data.get("entry_id")
        if entry_id is None and len(registries) == 1:
            entry_id = next(iter(registries))
        entry = hass.config_entries.async_get_entry(entry_id) if entry_id in registries else None
        if entry is None:
            raise ServiceValidationError("Select a loaded Nabu Recall entry")
        try:
            task_id = await create_travel_task(hass, entry, registries[entry_id],
                                               call.data, context=call.context)
        except (ValueError, KeyError) as exc:
            raise ServiceValidationError("Invalid or ambiguous travel task") from exc
        except Exception as exc:
            raise HomeAssistantError("Travel task not verified") from exc
        return {"id": task_id, "status": "pending", "delivery_requested": call.data.get("deliver_enabled", False)} if call.return_response else None

    async_register_admin_service(
        hass, DOMAIN, CREATE_SERVICE, handle,
        schema=vol.Schema({
            vol.Optional("entry_id"): str,
            vol.Required("recipient"): str,
            vol.Optional("deliver_enabled", default=False): bool,
            vol.Optional("allow_shared_voice", default=False): bool,
            vol.Optional("start_conversation", default=False): bool,
            vol.Required("message"): str,
            vol.Optional("origin", default="zone.home"): str,
            vol.Optional("destination"): str,
            vol.Optional("arrival_at"): str,
            vol.Optional("calendar_entity"): str,
            vol.Optional("event_title"): str,
            vol.Optional("event_day"): str,
            vol.Optional("region", default="eu"): vol.In(REGIONS),
            vol.Optional("arrival_buffer"): vol.All(int, vol.Range(min=0, max=120)),
            vol.Optional("preparation"): vol.All(int, vol.Range(min=0, max=120)),
        }), supports_response=SupportsResponse.OPTIONAL)
