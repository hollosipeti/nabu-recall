"""One native HA settings form with editable Agenda record lists."""
from copy import deepcopy
from uuid import uuid4

import voluptuous as vol
from homeassistant.data_entry_flow import section
from homeassistant.helpers import entity_registry, selector

from .. import AGENDA_OPTIONS, AGENDA_OWNER
from .geocoding import DEFAULT_ENDPOINT
from .model import AgendaError, configuration

_REGIONS = {"eu": "Európa", "us": "Egyesült Államok", "na": "Észak-Amerika",
            "il": "Izrael", "au": "Ausztrália"}


def pick(options, *, multiple=False):
    return selector.SelectSelector(selector.SelectSelectorConfig(
        options=[{"value": value, "label": label} for value, label in options.items()],
        multiple=multiple, mode=selector.SelectSelectorMode.DROPDOWN,
    ))


def entity(domain, *, multiple=False):
    return selector.EntitySelector(selector.EntitySelectorConfig(
        filter=[{"domain": domain}], multiple=multiple,
    ))


def record_selector(fields, label_field, description_field=None):
    """Use HA's native add/edit/delete list editor, not numbered switch rows."""
    config = {"fields": fields, "multiple": True}
    if label_field:
        config["label_field"] = label_field
    if description_field:
        config["description_field"] = description_field
    return selector.ObjectSelector(config)


def field(label, control, *, required=False):
    return {"label": label, "selector": control, "required": required}


def submitted_rows(data, key, previous):
    """A missing field preserves saved records; an explicit empty list removes them."""
    rows = data.get(key, previous)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise AgendaError("invalid_config_id")
    return deepcopy(rows)


def default_region(country):
    """Preselect a supported Waze region from HA's country, not its language."""
    country = str(country or "").upper()
    if country == "US":
        return "us"
    if country in {"CA", "MX"}:
        return "na"
    if country == "IL":
        return "il"
    if country in {"AU", "NZ"}:
        return "au"
    # Preserve the historical EU default for unknown countries; user may override.
    return "eu"


class AgendaOptions:
    def agenda_owner(self):
        return self.hass.data.get(AGENDA_OWNER) == self.config_entry.entry_id

    def _record(self):
        return deepcopy(self.config_entry.options.get(AGENDA_OPTIONS, {"enabled": True, "config": {}}))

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
        people_fields = {
            "person_entity": field("HA-személy", entity("person")),
            "notification_targets": field("Telefonos cél felülírása", pick(phones, multiple=True)),
        }
        legacy_people = {key: person.name for key, person in config.people.items() if not person.person_entity}
        if legacy_people:
            people_fields["legacy_id"] = field("Korábbi személy", pick(legacy_people))
        location_fields = {
            "name": field("Helyszín neve", selector.TextSelector(), required=True),
            "waze_destination": field("Cím, koordináta vagy HA-zóna", selector.TextSelector()),
        }
        if locations:
            location_fields["id"] = field(
                "Mentett helyszín (átnevezéskor hagyd változatlanul)",
                pick({row["id"]: row["name"] for row in locations}))
        fields = {
            vol.Required("agenda"): section(vol.Schema({
                vol.Optional("calendars", default=list(config.calendars)): entity("calendar", multiple=True),
                vol.Optional("colors", default=colors): record_selector({
                    "calendar": field("Naptár", entity("calendar"), required=True),
                    "rgb": field("Tartalékszín", selector.ColorRGBSelector(), required=True),
                }, "calendar", "rgb"),
            }), {"collapsed": False}),
            vol.Required("people_settings"): section(vol.Schema({
                vol.Optional("people", default=people): record_selector(
                    people_fields, None if legacy_people else "person_entity", "notification_targets"),
            }), {"collapsed": False}),
            vol.Required("travel_settings"): section(vol.Schema({
                vol.Optional("locations", default=locations): record_selector(
                    location_fields, "name", "waze_destination"),
            }), {"collapsed": False}),
            vol.Required("delivery"): section(vol.Schema({
                vol.Required("notifications", default=config.notifications): selector.BooleanSelector(),
                vol.Optional("notification_lead_minutes", default=config.notification_lead_minutes):
                    selector.NumberSelector(selector.NumberSelectorConfig(min=0, max=60, step=1,
                        mode=selector.NumberSelectorMode.BOX, unit_of_measurement="min")),
                vol.Optional("voice_satellite", description={"suggested_value": config.voice_satellite}):
                    entity("assist_satellite"),
            }), {"collapsed": False}),
            vol.Required("advanced"): section(vol.Schema({
                vol.Required("paused", default=not record["enabled"]): selector.BooleanSelector(),
                vol.Required("allow_assist", default=config.allow_assist): selector.BooleanSelector(),
                vol.Required("travel", default="waze" if waze else "simulation" if "simulation" in raw else "off"): pick(modes),
                vol.Required("region", default=waze.get("region", default_region(getattr(getattr(self.hass, "config", None), "country", None)))): pick(_REGIONS),
                vol.Optional("geocoder_url", default=waze.get("geocoder_url", DEFAULT_ENDPOINT)): selector.TextSelector(),
                vol.Optional("arcgis_fallback", default=config.arcgis_fallback): selector.BooleanSelector(),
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
        agenda, people, places, delivery, travel = (data[key] for key in ("agenda", "people_settings", "travel_settings", "delivery", "advanced"))
        record["enabled"] = not travel["paused"]
        raw["allow_assist"] = travel["allow_assist"]
        raw["calendars"] = agenda.get("calendars", [])
        colors = submitted_rows(agenda, "colors", old_colors)
        if any(not row.get("calendar") or row.get("rgb") is None for row in colors):
            raise AgendaError("invalid_config_id")
        raw["colors"] = {row["calendar"]: row["rgb"] for row in colors}
        if len(raw["colors"]) != len(colors):
            raise AgendaError("duplicate_calendar_color")
        raw["notifications"] = delivery["notifications"]
        lead = delivery.get("notification_lead_minutes", raw.get("notification_lead_minutes", 10))
        if type(lead) is float and lead.is_integer():
            lead = int(lead)
        raw["notification_lead_minutes"] = lead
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
        self._save_people(raw, submitted_rows(people, "people", old_people))
        self._save_locations(raw, submitted_rows(places, "locations", old_locations))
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
            if not isinstance(row.get("name"), str) or not row["name"].strip():
                raise AgendaError("invalid_config_id")
            same_name = [key for key, value in previous.items() if (value.get("name") if isinstance(value, dict) else value) == row["name"]]
            key = row.get("id") or (same_name[0] if len(same_name) == 1 else uuid4().hex)
            if key in stored or row.get("id") and key not in previous:
                raise AgendaError("invalid_config_id")
            old = previous.get(key, {})
            stored[key] = {**(old if isinstance(old, dict) else {}), "name": row["name"]}
            if destination := (row.get("waze_destination") or "").strip():
                stored[key]["waze_destination"] = destination
            else:
                stored[key].pop("waze_destination", None)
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
