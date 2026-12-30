"""Thin adapters for the built-in HA Waze and Companion actions."""
import asyncio
from datetime import timedelta
import logging
import math

from homeassistant import exceptions
from homeassistant.helpers import entity_registry
from .geocoding import (COORDINATE_TEXT, coordinate_pair, for_hass, home_label, literal_coordinates,
                        location_key, unresolved_location)

_LOGGER = logging.getLogger(__name__)


def coordinates(state):
    if state is None or state.state in ("unknown", "unavailable"):
        return None
    lat, lon = (state.attributes.get(key) for key in ("latitude", "longitude"))
    return coordinate_pair(lat, lon)


class Waze:
    def __init__(self, hass, config):
        self.hass = hass
        self.region = config.waze_region
        self.config = config

    def _origin(self, entity):
        state = self.hass.states.get(entity)
        if state is not None and entity.startswith("person."):
            source = state.attributes.get("source")
            if isinstance(source, str) and source.startswith("device_tracker."):
                entity = source
                state = self.hass.states.get(entity)
        point = coordinates(state)
        return (entity, point) if point is not None else None

    async def _destination(self, destination, *, memory=None, label=None, people=()):
        status, destination = self.config.destination(destination)
        if not destination:
            if status == "needs_destination" and memory and label:
                status, target = await self._memory_destination(memory, label, people)
                if target:
                    return await self._destination(target)
                return status, None
            return status, None
        if home_label(destination):
            destination = "zone.home"
        elif unresolved_location(destination):
            key = location_key(destination)
            zones = {point for zone in self.hass.states.async_all("zone")
                     if location_key(zone.name) == key and (point := coordinates(zone))}
            if len(zones) > 1:
                return "geocode_ambiguous", None
            if zones:
                return "ok", next(iter(zones))
            if memory:
                status, target = await self._memory_destination(memory, destination, people)
                if target:
                    return await self._destination(target)
                return status, None
            return "needs_destination", None
        if COORDINATE_TEXT.fullmatch(destination):
            point = literal_coordinates(destination)
            return ("ok", point) if point else ("geocode_not_found", None)
        if "." in destination and destination.split(".", 1)[0] in ("zone", "person", "device_tracker"):
            point = coordinates(self.hass.states.get(destination))
            if point is None and destination == "zone.home":
                cfg = self.hass.config
                point = coordinate_pair(getattr(cfg, "latitude", None), getattr(cfg, "longitude", None))
            return ("ok", point) if point else ("geocode_not_found", None)
        country = getattr(self.hass.config, "country", None)
        return await for_hass(self.hass).resolve(destination, self.config.geocoder_url, country,
                                                 arcgis_fallback=self.config.arcgis_fallback)

    @staticmethod
    async def _memory_destination(memory, label, people):
        if not people or not 1 <= len(label) <= 120:
            return "needs_destination", None
        result = await memory(label, list(people))
        address = result.get("address")
        status = result.get("status")
        if status == "ok" and isinstance(address, str) and 1 <= len(address) <= 200 and address.isprintable():
            return "ok", address
        return {"ambiguous": "geocode_ambiguous", "unavailable": "memory_unavailable"}.get(
            status, "needs_destination"), None

    async def estimate(self, entity, destination, starts, buffer_minutes, now, **destination_context):
        position = self._origin(entity)
        if position is None:
            _LOGGER.debug("Agenda: nem érhető el használható helyadat")
            return {"status": "needs_origin"}
        _, origin = position
        services = self.hass.services
        if not services.has_service("waze_travel_time", "get_travel_times"):
            return {"status": "waze_unavailable"}
        status, target = await self._destination(destination, **destination_context)
        if target is None:
            return {"status": status}
        try:
            async with asyncio.timeout(12):
                data = await services.async_call("waze_travel_time", "get_travel_times", {
                    "origin": origin, "destination": target, "region": self.region, "realtime": True,
                }, blocking=True, return_response=True)
        except (exceptions.HomeAssistantError, OSError, RuntimeError, TimeoutError, ValueError):
            return {"status": "route_unavailable"}
        if self._origin(entity) != position:
            return {"status": "needs_origin"}
        routes = data.get("routes") if isinstance(data, dict) else None
        if not isinstance(routes, list):
            return {"status": "route_unavailable"}
        durations = [route.get("duration") for route in routes if isinstance(route, dict)]
        valid = [time for time in durations if type(time) in (float, int) and 0 <= time <= 1440]
        if not valid:
            return {"status": "no_route"}
        minutes = math.ceil(min(valid))
        departure = starts - timedelta(minutes=minutes + buffer_minutes)
        plan = {"status": "waze", "departure_at": departure.isoformat(),
                "travel_minutes": minutes, "buffer_minutes": buffer_minutes}
        if not destination and destination_context.get("label"):
            plan["location_label"] = destination_context["label"]
        return plan


class Mobile:
    def __init__(self, hass):
        self.hass = hass

    def _service(self, target):
        registry = entity_registry.async_get(self.hass)
        entity = registry.async_get(target)
        if entity is not None:
            state = self.hass.states.get(target)
            if (entity.platform == "mobile_app" and state is not None
                    and state.state != "unavailable"
                    and self.hass.services.has_service("notify", "send_message")):
                return "send_message"
            return None
        service = target.split(".", 1)[1]
        if service.startswith("mobile_app_") and self.hass.services.has_service("notify", service):
            return service
        return None

    def available(self, target):
        return self._service(target) is not None

    def automatic_targets(self, person):
        state = self.hass.states.get(person.person_entity) if person.person_entity else None
        source = state.attributes.get("source") if state is not None else person.device_tracker
        if not isinstance(source, str) or not source.startswith("device_tracker."):
            return ()
        registry = entity_registry.async_get(self.hass)
        tracker = registry.async_get(source)
        if tracker is None or tracker.platform != "mobile_app" or not tracker.device_id:
            return ()
        matches = tuple(entry.entity_id for entry in registry.entities.values()
                        if entry.domain == "notify" and entry.platform == "mobile_app"
                        and entry.device_id == tracker.device_id and not entry.disabled
                        and self.available(entry.entity_id))
        return matches if len(matches) == 1 else ()

    async def send(self, target, item, _plan):
        await self.async_send(target, _plan.get("notification_message", f"Ideje elindulni: {item.title}"))

    def can_announce(self, target, person):
        presence = self.hass.states.get(person.person_entity or person.device_tracker or "")
        satellite = self.hass.states.get(target)
        return (presence is not None and presence.state == "home"
                and satellite is not None and satellite.state not in ("unknown", "unavailable")
                and self.hass.services.has_service("assist_satellite", "announce"))

    async def announce(self, target, item, *, message=None):
        try:
            async with asyncio.timeout(8):
                await self.hass.services.async_call(
                    "assist_satellite", "announce", {"message": message or f"Ideje elindulni: {item.title}"},
                    blocking=True, target={"entity_id": target})
        except exceptions.HomeAssistantError:
            raise RuntimeError("agenda_announcement_failed") from None

    async def async_send(self, target, message):
        service = self._service(target)
        if service is None:
            raise RuntimeError("mobile_notification_unavailable")
        data = {"message": message, "title": "Nabu Recall Agenda"}
        route = {"target": {"entity_id": target}} if service == "send_message" else {}
        try:
            async with asyncio.timeout(8):
                await self.hass.services.async_call("notify", service, data, blocking=True, **route)
        except exceptions.HomeAssistantError:
            raise RuntimeError("mobile_notification_failed") from None
