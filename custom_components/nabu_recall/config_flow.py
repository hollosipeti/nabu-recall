"""Create an agent that wraps the existing OpenAI Conversation agent."""
import re
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .gateway import Bridge
from .proactive_people import normalize_recipients, normalize_satellites, common_buffers, display_name
from .proactive_voice_policy import clock_minutes, DEFAULT_START, DEFAULT_END
from .proactive_config import revision
from .proactive_retention import retention_days, validate_days, CHOICES

DOMAIN = "nabu_recall"
BOOLEAN_OPTIONS = ("google_calendar_edit", "proactive_enabled", "proactive_delivery_enabled",
                   "proactive_conversation_enabled", "proactive_waze_enabled", "proactive_voice_both",
                   "proactive_app_edit", "proactive_travel_voice", "semantic_memory_routing")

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
    """Common settings and explicit Person-to-Notify assignment."""

    async def async_step_init(self, user_input=None):
        opts = self.config_entry.options
        if not hasattr(self, "_base_revision"):
            self._base_revision = revision(opts)
        if user_input is not None:
            if self._base_revision != revision(opts):
                return self._conflict()
            calendar = user_input.get("calendar_entity") or ""
            if calendar and (not isinstance(calendar, str) or not calendar.startswith("calendar.")):
                return self.async_show_form(step_id="init", data_schema=self._schema(), errors={"calendar_entity": "invalid_calendar"})
            try:
                calendars = user_input.get("proactive_calendars", [])
                people = user_input.get("proactive_recipients", [])
                satellites = normalize_satellites(user_input.get("proactive_satellites", []), user_input.get("primary_satellite"))
                if not isinstance(calendars, list) or any(not isinstance(c, str) or not c.startswith("calendar.") for c in calendars):
                    raise ValueError("Invalid calendars")
                if not isinstance(people, list) or len(people) > 50:
                    raise ValueError("Invalid people")
                people = list(dict.fromkeys(people))
                normalize_recipients(dict.fromkeys(people, ""))
                if any(self.hass.states.get(entity) is None for entity in people + satellites):
                    raise ValueError("Unknown person or satellite")
                history = validate_days(user_input.get("proactive_history_days", retention_days(opts)))
                start = user_input.get("proactive_voice_start", DEFAULT_START)
                end = user_input.get("proactive_voice_end", DEFAULT_END)
                clock_minutes(start)
                clock_minutes(end)
                arrival = user_input.get("proactive_arrival_buffer", common_buffers(opts)["arrival_buffer"])
                prep = user_input.get("proactive_preparation", common_buffers(opts)["preparation"])
                if any(type(n) not in (int, float) or not 0 <= n <= 120 or int(n) != n for n in (arrival, prep)):
                    raise ValueError("Invalid time buffer")
            except (ValueError, KeyError, TypeError):
                return self.async_show_form(step_id="init", data_schema=self.add_suggested_values_to_schema(self._schema(), user_input), errors={"base": "invalid_proactive_settings"})
            previous = opts.get("proactive_recipients", {})
            mapping = {person: previous.get(person, "") for person in people}
            self._pending_options = {**opts, "calendar_entity": calendar,
                "proactive_calendars": list(dict.fromkeys(calendars)),
                "proactive_recipients": mapping,
                "proactive_satellites": satellites,
                "proactive_arrival_buffer": int(arrival),
                "proactive_preparation": int(prep),
                "proactive_voice_start": start,
                "proactive_history_days": history,
                "proactive_voice_end": end,
                **{key: bool(user_input.get(key, opts.get(key, False) if key == "proactive_app_edit" else False)) for key in BOOLEAN_OPTIONS},
            }
            # Do not silently migrate private delivery settings into shared targets.
            if "proactive_recipients" not in opts and opts.get("proactive_people"):
                self._pending_options["proactive_delivery_enabled"] = False
            self._pending_options.pop("proactive_people", None)
            self._people_to_edit = [p for p in people if p not in previous or user_input.get("edit_notify_targets")]
            if self._people_to_edit:
                return await self.async_step_notify_target()
            return self._save_options()
        return self.async_show_form(step_id="init", data_schema=self._schema())

    def _conflict(self):
        self._base_revision = revision(self.config_entry.options)
        return self.async_show_form(step_id="init", data_schema=self._schema(), errors={"base": "proactive_config_conflict"})

    def _save_options(self):
        if self._base_revision != revision(self.config_entry.options):
            return self._conflict()
        return self.async_create_entry(title="", data=self._pending_options)

    def _schema(self):
        opts = self.config_entry.options
        current = opts.get("calendar_entity", self.config_entry.data.get("calendar_entity", ""))
        calendar_key = vol.Optional("calendar_entity", default=current) if current else vol.Optional("calendar_entity")
        number = selector.NumberSelector(selector.NumberSelectorConfig(min=0, max=120, step=1,
            mode=selector.NumberSelectorMode.BOX, unit_of_measurement="min"))
        buffers = common_buffers(opts)
        satellites = opts.get("proactive_satellites", [])
        schema = {
            calendar_key: selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar")),
            vol.Optional("proactive_calendars", default=opts.get("proactive_calendars", [])): selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar", multiple=True)),
            vol.Optional("proactive_recipients", default=list(opts.get("proactive_recipients", opts.get("proactive_people", {})))): selector.EntitySelector(selector.EntitySelectorConfig(domain="person", multiple=True)),
            vol.Optional("edit_notify_targets", default=False): selector.BooleanSelector(),
            vol.Optional("proactive_satellites", default=satellites): selector.EntitySelector(selector.EntitySelectorConfig(domain="assist_satellite", multiple=True)),
            vol.Optional("primary_satellite"): selector.EntitySelector(selector.EntitySelectorConfig(domain="assist_satellite")),
            vol.Required("proactive_arrival_buffer", default=buffers["arrival_buffer"]): number,
            vol.Required("proactive_preparation", default=buffers["preparation"]): number,
            vol.Optional("proactive_history_days", default=retention_days(opts)): vol.In(CHOICES),
            vol.Optional("proactive_voice_start", default=opts.get("proactive_voice_start", DEFAULT_START)): str,
            vol.Optional("proactive_voice_end", default=opts.get("proactive_voice_end", DEFAULT_END)): str,
        }
        for key in BOOLEAN_OPTIONS:
            schema[vol.Optional(key, default=opts.get(key, False) if key != "proactive_delivery_enabled" or "proactive_recipients" in opts else False)] = selector.BooleanSelector()
        result = vol.Schema(schema)
        if satellites:
            result = self.add_suggested_values_to_schema(result, {"primary_satellite": satellites[0]})
        return result

    async def async_step_notify_target(self, user_input=None):
        if self._base_revision != revision(self.config_entry.options):
            return self._conflict()
        person = self._people_to_edit[0]
        mapping = self._pending_options["proactive_recipients"]
        errors = {}
        if user_input is not None:
            target = user_input.get("notify_entity") or ""
            try:
                normalize_recipients({**mapping, person: target})
                if target and self.hass.states.get(target) is None:
                    raise ValueError("Unknown notify entity")
            except ValueError:
                errors["base"] = "invalid_notify_target"
            else:
                mapping[person] = target
                self._people_to_edit.pop(0)
                if self._people_to_edit:
                    return await self.async_step_notify_target()
                return self._save_options()
        schema = vol.Schema({vol.Optional("notify_entity"): selector.EntitySelector(selector.EntitySelectorConfig(domain="notify"))})
        if mapping.get(person):
            schema = self.add_suggested_values_to_schema(schema, {"notify_entity": mapping[person]})
        return self.async_show_form(step_id="notify_target", data_schema=schema, errors=errors,
            description_placeholders={"person": display_name(self.hass, person)}, last_step=len(self._people_to_edit) == 1)
