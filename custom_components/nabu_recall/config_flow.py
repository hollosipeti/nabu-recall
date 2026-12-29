"""Create an agent that wraps the existing OpenAI Conversation agent."""
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .gateway import Bridge
from .agenda.options import AgendaOptions, entity
from .agenda.model import AgendaError
from . import AGENDA_OPTIONS

DOMAIN = "nabu_recall"

class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input["url"].rstrip("/")
            token = user_input["token"]
            upstream = user_input["upstream"]
            calendar_entity = user_input.get("calendar_entity", "")
            if not re.fullmatch(r"http://[a-zA-Z0-9._-]+:\d{2,5}", url):
                errors["url"] = "invalid_url"
            elif len(token) < 32:
                errors["token"] = "invalid_token"
            elif calendar_entity and not calendar_entity.startswith("calendar."):
                errors["calendar_entity"] = "invalid_calendar"
            elif not upstream.startswith("conversation."):
                errors["upstream"] = "invalid_agent"
            else:
                try:
                    bridge = Bridge(async_get_clientsession(self.hass), url, token)
                    if await bridge.ping():
                        await self.async_set_unique_id(url + "/" + upstream)
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(
                            title="Nabu Recall (" + upstream + ")", data=user_input)
                    errors["base"] = "cannot_connect"
                except Exception:
                    errors["base"] = "cannot_connect"
        schema = vol.Schema({
            vol.Required("upstream"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="conversation")),
            vol.Required("url", default="http://YOUR_ADDON_HOST:8765"): str,
            vol.Required("token"): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)),
            vol.Optional("calendar_entity"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="calendar")),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    def async_get_options_flow(config_entry):
        return CalendarOptionsFlow()


class CalendarOptionsFlow(AgendaOptions, config_entries.OptionsFlow):
    """Change the optional calendar without reinstalling the integration."""

    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        current_calendar = entry.options.get("calendar_entity", entry.data.get("calendar_entity", ""))
        password = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))
        fields = {
            vol.Required("connection"): section(vol.Schema({
                vol.Optional("upstream", default=entry.data.get("upstream", "")): entity("conversation"),
                vol.Optional("url", default=entry.data.get("url", "")): str,
                vol.Optional("token"): password,
            }), {"collapsed": True}),
            vol.Required("calendar_settings"): section(vol.Schema({
                vol.Optional("calendar_entity", description={"suggested_value": current_calendar}): entity("calendar"),
                vol.Optional("google_calendar_edit", default=entry.options.get("google_calendar_edit", False)):
                    selector.BooleanSelector(),
            }), {"collapsed": False}),
        }
        owner = self.agenda_owner()
        if owner:
            fields.update(self.agenda_form())
        errors = {}
        if user_input is not None:
            options = dict(entry.options)
            data = dict(entry.data)
            connection = user_input.get("connection", {})
            calendar = user_input.get("calendar_settings", {})
            options["calendar_entity"] = calendar.get("calendar_entity") or ""
            options["google_calendar_edit"] = bool(calendar.get("google_calendar_edit", False))
            for key in ("upstream", "url", "token"):
                if connection.get(key):
                    data[key] = connection[key].rstrip("/") if key == "url" else connection[key]
            if options["calendar_entity"] and not options["calendar_entity"].startswith("calendar."):
                errors["base"] = "invalid_calendar"
            elif data != entry.data:
                url, token, upstream = (data.get(key, "") for key in ("url", "token", "upstream"))
                if not re.fullmatch(r"http://[a-zA-Z0-9._-]+:\d{2,5}", url) or len(token) < 32 or not upstream.startswith("conversation."):
                    errors["base"] = "invalid_connection"
                else:
                    unique = url + "/" + upstream
                    if any(item.entry_id != entry.entry_id and item.unique_id == unique
                           for item in self.hass.config_entries.async_entries(DOMAIN)):
                        errors["base"] = "duplicate_connection"
                    else:
                        try:
                            bridge = Bridge(async_get_clientsession(self.hass), url, token)
                            if not await bridge.ping():
                                errors["base"] = "cannot_connect"
                        except Exception:
                            errors["base"] = "cannot_connect"
            if owner and not errors:
                try:
                    options[AGENDA_OPTIONS] = self.agenda_options(user_input)
                    if target := user_input["delivery"].get("test_phone"):
                        await self.test_phone(target)
                except AgendaError as exc:
                    errors["base"] = {
                        "duplicate_person": "agenda_duplicate_person",
                        "notifications_require_waze": "agenda_waze_required",
                        "invalid_geocoder_url": "invalid_geocoder_url",
                        "agenda_phone_failed": "agenda_phone_failed",
                        "agenda_phone_unavailable": "agenda_phone_unavailable",
                        "agenda_settings_changed": "agenda_settings_changed",
                    }.get(str(exc), "agenda_invalid")
            if not errors:
                if data != entry.data:
                    self.hass.config_entries.async_update_entry(entry, data=data, unique_id=unique, options=options)
                return self.async_create_entry(title="", data=options)
        return self.async_show_form(step_id="init", data_schema=vol.Schema(fields), errors=errors)
