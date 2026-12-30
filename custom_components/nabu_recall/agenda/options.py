"""One native HA settings form with editable Agenda record lists."""
from copy import deepcopy
from uuid import uuid4

import voluptuous as vol
from homeassistant.data_entry_flow import section
from homeassistant.helpers import entity_registry, selector

from .. import AGENDA_OPTIONS, AGENDA_OWNER
from .geocoding import DEFAULT_ENDPOINT
from .model import AgendaError, configuration
from .providers import Mobile

_REGIONS = {"eu": "Európa", "us": "Egyesült Államok", "na": "Észak-Amerika",
            "il": "Izrael", "au": "Ausztrália"}
_PEOPLE_FIELDS = {"person_entity": "HA-személy", "notification_targets": "Telefonos cél felülírása"}
_LOCATION_FIELDS = {"name": "Helyszín neve", "waze_destination": "Cím, koordináta vagy HA-zóna"}
_COLOR_FIELDS = {"calendar": "Naptár", "rgb": "Tartalékszín"}


def pick(options, *, multiple=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=[{"value": value, "label": label} for value, label in options.items()],
        multiple=multiple, mode=selector.SelectSelectorMode.DROPDOWN,
    ))


def entity(domain, *, multiple=False):
    return selector.EntitySelector(selector.EntitySelectorConfig(
        filter=[{"domain": domain}], multiple=multiple,
    ))


def inline_fields(labels, selectors, rows):
    fields = {}
    for index, row in enumerate([*rows, {}], 1):
        for key, label in labels.items():
            description = {"suggested_value": row[key]} if key in row else {}
            fields[vol.Optional(f"{index}. {label}", description=description)] = selectors[key]
        if row:
            fields[vol.Optional(f"{index}. Sor törlése", default=False)] = selector.BooleanSelector()
    return fields


def inline_rows(layout, previous, submitted, required):
    rows = []
    for index, old in enumerate([*previous, {}], 1):
        if submitted.get(f"{index}. Sor törlése"):
            continue
        row = {**old, **{key: submitted[f"{index}. {label}"]
                        for key, label in layout.items() if f"{index}. {label}" in submitted}}
        if row.get(required) or row.get("legacy_id"):
            rows.append(row)
        elif any(row.values()):
            raise AgendaError("invalid_config_id")
    return rows


class AgendaOptions:
    def agenda_owner(self):
        return self.hass.data.get(AGENDA_OWNER) == self.config_entry.entry_id

    def _record(self):
        return deepcopy(self.config_entry.options.get(AGENDA_OPTIONS, {"enabled": False, "config": {}}))

    def _records(self, raw):
        config = configuration(raw)
        people = [
            {**({"person_entity": person.person_entity} if person.person_entity else {"legacy_id": key}),
             "notification_targets": list(person.notification_targets)}
            for key, person in config.people.items()
        ]
        locations = [{"id": key, **(value if isinstance(value, dict) else {"name": value})}
                     for key, value in raw.get("locations", {}).items()]
        colors = [{"calendar": key, "rgb": value} for key, value in raw.get("colors", {}).items()]
        return people, locations, colors

    def agenda_form(self):
        record = self._record()
        if not hasattr(self, "_agenda_form_record"):
            self._agenda_form_record = record
        raw = record["config"]
        config = configuration(raw)
        people, locations, colors = self._records(raw)
        phones = self._phones(target for person in config.people.values() for target in person.notification_targets)
        waze = raw.get("waze", {})
        modes = {"off": "Kikapcsolva", "waze": "Waze"}
        if "simulation" in raw:
            modes["simulation"] = "Korábbi szimuláció"
        fields = {
            vol.Required("agenda"): section(vol.Schema({
                vol.Required("enabled", default=record["enabled"]): selector.BooleanSelector(),
                vol.Required("allow_assist", default=config.allow_assist): selector.BooleanSelector(),
                vol.Optional("calendars", default=list(config.calendars)): entity("calendar", multiple=True),
                **inline_fields(_COLOR_FIELDS, {"calendar": entity("calendar"), "rgb": selector.ColorRGBSelector()},
                                colors),
            }), {"collapsed": False}),
            vol.Required("people_settings"): section(vol.Schema({
                **inline_fields(_PEOPLE_FIELDS, {"person_entity": entity("person"),
                                                "notification_targets": pick(phones, multiple=True)}, people),
            }), {"collapsed": False}),
            vol.Required("travel_settings"): section(vol.Schema({
                vol.Required("travel", default="waze" if waze else "simulation" if "simulation" in raw else "off"): pick(modes),
                vol.Required("region", default=waze.get("region", "eu")): pick(_REGIONS),
                vol.Optional("geocoder_url", default=waze.get("geocoder_url", DEFAULT_ENDPOINT)): selector.TextSelector(),
                vol.Optional("arcgis_fallback", default=config.arcgis_fallback): selector.BooleanSelector(),
                **inline_fields(_LOCATION_FIELDS,
                                {"name": selector.TextSelector(), "waze_destination": selector.TextSelector()},
                                locations),
            }), {"collapsed": False}),
            vol.Required("delivery"): section(vol.Schema({
                vol.Required("notifications", default=config.notifications): selector.BooleanSelector(),
                vol.Optional("voice_satellite", description={"suggested_value": config.voice_satellite}):
                    entity("assist_satellite"),
                vol.Optional("test_phone"): pick(phones),
            }), {"collapsed": False}),
        }
        return fields

    def agenda_options(self, data):
        record = self._record()
        if record != self._agenda_form_record:
            self._agenda_form_record = record
            raise AgendaError("agenda_settings_changed")
        raw = record["config"]
        old_people, old_locations, old_colors = self._records(raw)
        agenda, people, travel, delivery = (data[key] for key in ("agenda", "people_settings", "travel_settings", "delivery"))
        record["enabled"] = agenda["enabled"]
        raw["allow_assist"] = agenda["allow_assist"]
        raw["calendars"] = agenda.get("calendars", [])
        colors = inline_rows(_COLOR_FIELDS, old_colors, agenda, "calendar")
        if any(row.get("rgb") is None for row in colors):
            raise AgendaError("invalid_config_id")
        raw["colors"] = {row["calendar"]: row["rgb"] for row in colors}
        if len(raw["colors"]) != len(colors):
            raise AgendaError("duplicate_calendar_color")
        raw["notifications"] = delivery["notifications"]
        if satellite := delivery.get("voice_satellite"):
            raw["voice_satellite"] = satellite
        else:
            raw.pop("voice_satellite", None)
        if travel["travel"] == "waze":
            raw["waze"] = {"region": travel["region"], "geocoder_url": travel.get("geocoder_url", DEFAULT_ENDPOINT).strip()}
            if travel.get("arcgis_fallback"):
                raw["waze"]["arcgis_fallback"] = True
            raw.pop("simulation", None)
        elif travel["travel"] != "simulation":
            raw.pop("waze", None)
            raw.pop("simulation", None)
        self._save_people(raw, inline_rows(_PEOPLE_FIELDS, old_people, people, "person_entity"))
        self._save_locations(raw, inline_rows(_LOCATION_FIELDS, old_locations, travel, "name"))
        configuration(raw)
        return record

    @staticmethod
    def _save_people(raw, rows):
        config = configuration(raw)
        previous = raw.get("people", {})
        by_entity = {person.person_entity: key for key, person in config.people.items() if person.person_entity}
        stored, seen_entities = {}, set()
        for row in rows:
            person = row.get("person_entity")
            prior = row.get("legacy_id")
            if prior and (prior not in config.people or config.people[prior].person_entity):
                raise AgendaError("invalid_config_id")
            if person in seen_entities and person:
                raise AgendaError("duplicate_person")
            if person:
                seen_entities.add(person)
            key = by_entity.get(person) or prior or uuid4().hex
            if (not person and not prior) or key in stored:
                raise AgendaError("invalid_config_id")
            old = dict(previous.get(key, {}))
            if person:
                old["person_entity"] = person
            targets = row.get("notification_targets") or []
            aliases = [alias for alias, primary in config.person_aliases.items() if primary == key]
            if key not in config.people or list(config.people[key].notification_targets) != targets:
                old["notification_targets"] = targets
                stored[key] = old
                stored.update({alias: {field: value for field, value in previous[alias].items()
                                       if field != "notification_targets"} for alias in aliases})
            else:
                stored[key] = old
                stored.update({alias: previous[alias] for alias in aliases})
        raw["people"] = stored

    @staticmethod
    def _save_locations(raw, rows):
        previous = raw.get("locations", {})
        stored = {}
        for row in rows:
            key = row.get("id") or uuid4().hex
            if key in stored or row.get("id") and key not in previous:
                raise AgendaError("invalid_config_id")
            stored[key] = {"name": row["name"]}
            if destination := (row.get("waze_destination") or "").strip():
                stored[key]["waze_destination"] = destination
        raw["locations"] = stored
        if simulation := raw.get("simulation"):
            simulation["positions"] = {key: value for key, value in simulation.get("positions", {}).items()
                                       if value in stored}
            simulation["travel_times"] = [route for route in simulation.get("travel_times", [])
                                          if route["origin_id"] in stored and route["destination_id"] in stored]

    def _phones(self, saved=()):
        phones = {value: value for value in saved}
        for entry in entity_registry.async_get(self.hass).entities.values():
            if entry.domain == "notify" and entry.platform == "mobile_app" and not entry.disabled:
                state = self.hass.states.get(entry.entity_id)
                phones[entry.entity_id] = state.name if state else entry.name or entry.original_name or entry.entity_id
        for service in self.hass.services.async_services().get("notify", {}):
            if service.startswith("mobile_app_"):
                target = f"notify.{service}"
                phones.setdefault(target, service.removeprefix("mobile_app_").replace("_", " ").title())
        return phones

    async def test_phone(self, target):
        mobile = Mobile(self.hass)
        if target not in self._phones() or not mobile.available(target):
            raise AgendaError("agenda_phone_unavailable")
        try:
            await mobile.async_send(target, "Nabu Recall Agenda próbaértesítés")
        except (OSError, RuntimeError, TimeoutError):
            raise AgendaError("agenda_phone_failed") from None
