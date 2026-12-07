"""Diagnostic Waze action. No task writes, scheduling or delivery."""
from time import monotonic

import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.service import async_register_admin_service

from .proactive import DOMAIN, RUNTIME_KEY
from .proactive_travel import REGIONS, quote

SERVICE = "proactive_travel_preview"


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
        profiles = options.get("proactive_people", {})
        if person is not None and person not in profiles:
            raise ServiceValidationError("Select a configured recipient")
        profile = profiles.get(person, {})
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
