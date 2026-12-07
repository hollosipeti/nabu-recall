"""Create an agent that wraps the existing OpenAI Conversation agent."""
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .gateway import Bridge
from .proactive_people import normalize_profiles
from .proactive_voice_policy import clock_minutes, DEFAULT_START, DEFAULT_END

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


class CalendarOptionsFlow(config_entries.OptionsFlow):
    """Change the optional calendar without reinstalling the integration."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            calendar_entity = user_input.get("calendar_entity") or ""
            if calendar_entity and not calendar_entity.startswith("calendar."):
                return self.async_show_form(
                    step_id="init", data_schema=self._schema(),
                    errors={"calendar_entity": "invalid_calendar"},
                )
            proactive_calendars = user_input.get("proactive_calendars", [])
            if not isinstance(proactive_calendars, list) or any(not isinstance(c, str) or not c.startswith("calendar.") for c in proactive_calendars):
                return self.async_show_form(step_id="init", data_schema=self._schema(), errors={"proactive_calendars": "invalid_calendar"})
            try:
                profiles = normalize_profiles(user_input.get("proactive_people", {}))
                if any(self.hass.states.get(person) is None for person in profiles):
                    raise ValueError("Unknown person")
            except ValueError:
                return self.async_show_form(step_id="init", data_schema=self._schema(), errors={"proactive_people": "invalid_people"})
            start = user_input.get("proactive_voice_start", DEFAULT_START)
            end = user_input.get("proactive_voice_end", DEFAULT_END)
            try:
                clock_minutes(start)
                clock_minutes(end)
            except ValueError:
                return self.async_show_form(step_id="init", data_schema=self._schema(), errors={"base": "invalid_voice_window"})
            return self.async_create_entry(
                title="", data={**self.config_entry.options, "calendar_entity": calendar_entity,
                                "proactive_voice_start": start,
                                "proactive_voice_end": end,
                                "proactive_voice_both": user_input.get("proactive_voice_both", False),
                                "proactive_people": profiles,
                                "proactive_enabled": bool(user_input.get("proactive_enabled", False)),
                                "proactive_delivery_enabled": bool(user_input.get("proactive_delivery_enabled", False)),
                                "proactive_conversation_enabled": bool(user_input.get("proactive_conversation_enabled", False)),
                                "proactive_waze_enabled": bool(user_input.get("proactive_waze_enabled", False)),
                                "proactive_calendars": list(dict.fromkeys(proactive_calendars)),
                                "google_calendar_edit": bool(user_input.get("google_calendar_edit", False))}
            )
        return self.async_show_form(step_id="init", data_schema=self._schema())

    def _schema(self):
        current = self.config_entry.options.get(
            "calendar_entity", self.config_entry.data.get("calendar_entity", "")
        )
        if current:
            key = vol.Optional("calendar_entity", default=current)
        else:
            key = vol.Optional("calendar_entity")
        return vol.Schema({
            key: selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar")),
            vol.Optional("google_calendar_edit", default=self.config_entry.options.get("google_calendar_edit", False)): selector.BooleanSelector(),
            vol.Optional("proactive_people", default=self.config_entry.options.get("proactive_people", {})): selector.ObjectSelector(),
            vol.Optional("proactive_voice_start", default=self.config_entry.options.get("proactive_voice_start", DEFAULT_START)): str,
            vol.Optional("proactive_voice_end", default=self.config_entry.options.get("proactive_voice_end", DEFAULT_END)): str,
            vol.Optional("proactive_voice_both", default=self.config_entry.options.get("proactive_voice_both", False)): selector.BooleanSelector(),
            vol.Optional("proactive_delivery_enabled", default=self.config_entry.options.get("proactive_delivery_enabled", False)): selector.BooleanSelector(),
            vol.Optional("proactive_conversation_enabled", default=self.config_entry.options.get("proactive_conversation_enabled", False)): selector.BooleanSelector(),
            vol.Optional("proactive_waze_enabled", default=self.config_entry.options.get("proactive_waze_enabled", False)): selector.BooleanSelector(),
            vol.Optional("proactive_enabled", default=self.config_entry.options.get("proactive_enabled", False)): selector.BooleanSelector(),
            vol.Optional("proactive_calendars", default=self.config_entry.options.get("proactive_calendars", [])): selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar", multiple=True)),
        })
