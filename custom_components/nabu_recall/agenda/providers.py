"""Thin adapters for the built-in HA Waze and Companion actions."""
import asyncio
from datetime import datetime, timedelta
import logging
import math
from time import monotonic

from homeassistant import exceptions
from homeassistant.helpers import entity_registry

_LOGGER = logging.getLogger(__name__)


def coordinates(state):
    if state is None or state.state in ("unknown", "unavailable"):
        return None
    lat, lon = (state.attributes.get(key) for key in ("latitude", "longitude"))
    if (type(lat) not in (int, float) or type(lon) not in (int, float)
            or not -90 <= lat <= 90 or not -180 <= lon <= 180):
        return None
    return f"{lat},{lon}"


class Waze:
    def __init__(self, hass, config):
        self.hass = hass
        self.region = config.waze_region
        self.max_age = timedelta(minutes=config.position_max_age)

    def _origin(self, entity, now):
        state = self.hass.states.get(entity)
        if state is not None and entity.startswith("person."):
            source = state.attributes.get("source")
            if isinstance(source, str) and source.startswith("device_tracker."):
                entity = source
                state = self.hass.states.get(entity)
        origin = coordinates(state)
        if origin is None:
            return "needs_origin", None
        timestamp = getattr(state, "last_reported", None) or state.last_updated
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None or not (
                timedelta(0) <= now - timestamp <= self.max_age):
            return "stale_origin", None
        return "ok", (entity, origin)

    async def estimate(self, entity, destination, starts, buffer_minutes, now):
        started = monotonic()
        status, position = self._origin(entity, now)
        if position is None:
            _LOGGER.debug("Agenda: nem érhető el friss helyadat")
            return {"status": status}
        _, origin = position
        services = self.hass.services
        if not services.has_service("waze_travel_time", "get_travel_times"):
            return {"status": "waze_unavailable"}
        try:
            async with asyncio.timeout(12):
                data = await services.async_call("waze_travel_time", "get_travel_times", {
                    "origin": origin, "destination": destination, "region": self.region, "realtime": True,
                }, blocking=True, return_response=True)
        except (exceptions.HomeAssistantError, OSError, RuntimeError, TimeoutError, ValueError):
            return {"status": "route_unavailable"}
        status, fresh = self._origin(entity, now + timedelta(seconds=monotonic() - started))
        if fresh != position:
            return {"status": status if fresh is None else "needs_origin"}
        routes = data.get("routes") if isinstance(data, dict) else None
        if not isinstance(routes, list):
            return {"status": "route_unavailable"}
        durations = [route.get("duration") for route in routes if isinstance(route, dict)]
        valid = [time for time in durations if type(time) in (float, int) and 0 <= time <= 1440]
        if not valid:
            return {"status": "route_unavailable"}
        minutes = math.ceil(min(valid))
        departure = starts - timedelta(minutes=minutes + buffer_minutes)
        return {"status": "waze", "departure_at": departure.isoformat(),
                "travel_minutes": minutes, "buffer_minutes": buffer_minutes}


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
        await self.async_send(target, f"Ideje elindulni: {item.title}")

    def can_announce(self, target, person):
        presence = self.hass.states.get(person.person_entity or person.device_tracker or "")
        satellite = self.hass.states.get(target)
        return (presence is not None and presence.state == "home"
                and satellite is not None and satellite.state not in ("unknown", "unavailable")
                and self.hass.services.has_service("assist_satellite", "announce"))

    async def announce(self, target, item):
        try:
            async with asyncio.timeout(8):
                await self.hass.services.async_call(
                    "assist_satellite", "announce", {"message": f"Ideje elindulni: {item.title}"},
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
