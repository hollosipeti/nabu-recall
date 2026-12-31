"""Structured Agenda configuration. Identifiers are opaque, not natural language."""
from dataclasses import dataclass, field, replace
from datetime import date, datetime
import re

from .simulation import DepartureSimulator, SimulatedPositions, SimulatedTravelTimes
from .geocoding import DEFAULT_ENDPOINT, location_key, valid_endpoint

ID = re.compile(r"[a-z0-9_]{1,64}")
ITEM_ID = re.compile(r"[a-f0-9]{32}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})")


class AgendaError(ValueError):
    """Fixed diagnostic codes safe to return to the client."""


def agenda_error_message(error):
    return {
        "event_not_verified": "Az esemény nem azonosítható. Frissítsd az Agendát.",
        "invalid_event_reference": "Az esemény címét az eseményszűrőben add meg. Az azonosító az Agenda találatából származik.",
        "unknown_id": "A kiválasztott személy vagy helyszín már nem érhető el.",
        "invalid_event_time": "Ellenőrizd az esemény dátumát és időpontját.",
        "event_exists": "Ugyanilyen esemény már szerepel ebben a naptárban.",
        "calendar_read_only": "A naptár ezt a műveletet nem támogatja.",
        "calendar_write_unverified": "A művelet eredménye nem igazolható. Ellenőrizd a naptárt, mielőtt újra próbálod.",
        "calendar_unavailable": "A naptár nem érhető el.",
        "legacy_link_conflict": "Az eseményhez már tartozik hozzárendelés.",
        "agenda_full": "Az Agenda megtelt.",
        "invalid_calendar_window": "Érvénytelen időszak.",
        "route_request_unverified": "Az útvonal módosítására vonatkozó kérés nem igazolható.",
    }.get(str(error), "Az Agenda művelete nem hajtható végre.")


def fields(value, allowed, required=()):
    if not isinstance(value, dict) or set(value) - set(allowed) or set(required) - set(value):
        raise AgendaError("invalid_fields")
    return value


def text(value, limit=200):
    if (not isinstance(value, str) or not 1 <= len(value) <= limit
            or not value.isprintable() or not value.strip()):
        raise AgendaError("invalid_text")
    return value


def identifier(value, pattern=ID):
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise AgendaError("invalid_id")
    return value


def entity_id(value, domain):
    if not isinstance(value, str) or not value.startswith(domain + "."):
        raise AgendaError("invalid_entity_id")
    identifier(value[len(domain) + 1:])
    return value


def number(value, lower, upper):
    if type(value) is not int or not lower <= value <= upper:
        raise AgendaError("invalid_number")
    return value


def resolve(mapping, key):
    if key is not None and identifier(key) not in mapping:
        raise AgendaError("unknown_id")
    return key


def when(value):
    if not isinstance(value, str):
        raise AgendaError("invalid_start")
    try:
        if DATE.fullmatch(value):
            result = date.fromisoformat(value)
        elif TIMESTAMP.fullmatch(value):
            result = datetime.fromisoformat(value)
        else:
            raise ValueError
        if not 2000 <= result.year <= 2200:
            raise ValueError
        return result
    except ValueError:
        raise AgendaError("invalid_start") from None


@dataclass(frozen=True)
class Person:
    name: str
    person_entity: str | None
    notification_targets: tuple[str, ...]
    device_tracker: str | None = None

    @property
    def position_entity(self):
        return self.person_entity or self.device_tracker


@dataclass(frozen=True)
class AgendaConfig:
    people: dict[str, Person]
    locations: dict[str, str]
    simulator: DepartureSimulator
    allow_assist: bool
    waze_region: str | None
    destinations: dict[str, str]
    notifications: bool
    calendars: tuple[str, ...]
    colors: dict[str, str]
    voice_satellite: str | None = None
    person_aliases: dict[str, str] = field(default_factory=dict)
    historical_names: dict[str, tuple[str, ...]] = field(default_factory=dict)
    simulation_enabled: bool = False
    geocoder_url: str = DEFAULT_ENDPOINT
    arcgis_fallback: bool = False
    notification_lead_minutes: int = 10

    def person_id(self, key):
        return self.person_aliases.get(key, key)

    def destination(self, value):
        if not value:
            return "needs_destination", None
        label = location_key(value)
        matches = {self.destinations[key] for key, name in self.locations.items()
                   if key in self.destinations and location_key(name) == label}
        if len(matches) > 1:
            return "geocode_ambiguous", None
        return "ok", next(iter(matches), value)


def boolean(value):
    if type(value) is not bool:
        raise AgendaError("invalid_boolean")
    return value


def collection(value, limit, kind):
    if not isinstance(value, kind) or len(value) > limit:
        raise AgendaError("invalid_collection")
    return value


def configuration(raw):
    fields(raw, ("people", "locations", "simulation", "allow_assist", "waze", "notifications", "calendars",
                 "colors", "voice_satellite", "notification_lead_minutes"))
    notification_lead = number(raw.get("notification_lead_minutes", 10), 0, 60)
    satellite = raw.get("voice_satellite")
    if satellite is not None:
        satellite = entity_id(satellite, "assist_satellite")
    calendars = tuple(dict.fromkeys(entity_id(item, "calendar") for item in
                                    collection(raw.get("calendars", []), 12, list)))
    colors = {}
    for key, rgb in collection(raw.get("colors", {}), 50, dict).items():
        if not isinstance(rgb, list) or len(rgb) != 3:
            raise AgendaError("invalid_calendar_color")
        colors[entity_id(key, "calendar")] = "#" + "".join(f"{number(channel, 0, 255):02x}" for channel in rgb)
    allow_assist = boolean(raw.get("allow_assist", False))
    notifications = boolean(raw.get("notifications", False))
    waze = raw.get("waze")
    region, geocoder_url, arcgis_fallback = None, DEFAULT_ENDPOINT, False
    if waze is not None:
        fields(waze, ("region", "position_max_age_minutes", "geocoder_url", "arcgis_fallback"), ("region",))
        region = waze["region"]
        if region not in ("us", "na", "eu", "il", "au"):
            raise AgendaError("invalid_waze_region")
        geocoder_url = waze.get("geocoder_url", DEFAULT_ENDPOINT)
        if not valid_endpoint(geocoder_url):
            raise AgendaError("invalid_geocoder_url")
        arcgis_fallback = boolean(waze.get("arcgis_fallback", False))
    if waze is not None and "simulation" in raw:
        raise AgendaError("mixed_travel_providers")
    if notifications and waze is None:
        raise AgendaError("notifications_require_waze")
    locations, destinations = {}, {}
    for key, value in collection(raw.get("locations", {}), 100, dict).items():
        key = identifier(key)
        if isinstance(value, dict):
            fields(value, ("name", "waze_destination"), ("name",))
            if "waze_destination" in value:
                destinations[key] = text(value["waze_destination"], 300)
            value = value["name"]
        locations[key] = text(value)
    people, known_people, aliases, names = {}, {}, {}, {}
    for key, value in collection(raw.get("people", {}), 100, dict).items():
        fields(value, ("name", "person_entity", "notification_targets", "device_tracker"))
        person = value.get("person_entity")
        tracker = value.get("device_tracker")
        targets = tuple(dict.fromkeys(entity_id(target, "notify") for target in
                                      collection(value.get("notification_targets", []), 12, list)))
        key = identifier(key)
        person = entity_id(person, "person") if person is not None else None
        tracker = entity_id(tracker, "device_tracker") if tracker is not None else None
        name = text(value["name"]) if "name" in value else person
        if name is None:
            raise AgendaError("invalid_fields")
        primary = known_people.get(person) if person else None
        if primary is not None:
            aliases[key] = primary
            previous = people[primary]
            merged = tuple(dict.fromkeys((*previous.notification_targets, *targets)))
            people[primary] = replace(previous, notification_targets=merged)
            if "name" in value:
                names[primary].append(name)
        else:
            people[key] = Person(name, person, targets, tracker)
            names[key] = [name] if "name" in value else []
            if person:
                known_people[person] = key
    sim = fields(raw.get("simulation", {}), ("positions", "travel_times"))
    positions = {}
    for key, value in collection(sim.get("positions", {}), 100, dict).items():
        positions[entity_id(key, "person")] = resolve(locations, identifier(value))
    routes = {}
    for route in collection(sim.get("travel_times", []), 500, list):
        keys = ("origin_id", "destination_id", "minutes")
        fields(route, keys, keys)
        pair = tuple(resolve(locations, identifier(route[name])) for name in keys[:2])
        if pair in routes:
            raise AgendaError("duplicate_route")
        routes[pair] = number(route["minutes"], 0, 1440)
    return AgendaConfig(people, locations,
                        DepartureSimulator(SimulatedPositions(positions), SimulatedTravelTimes(routes)),
                        allow_assist, region, destinations, notifications, calendars, colors, satellite,
                        aliases, {key: tuple(value) for key, value in names.items()}, "simulation" in raw,
                        geocoder_url, arcgis_fallback, notification_lead)
