"""Thin adapters for the built-in HA Waze and Companion actions."""
import asyncio
from datetime import datetime, timedelta
import math

from homeassistant import exceptions
from homeassistant.helpers import entity_registry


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

    async def estimate(self, entity, destination, starts, buffer_minutes, now):
        state = self.hass.states.get(entity)
        origin = coordinates(state)
        if origin is None:
            return {"status": "needs_origin"}
        timestamp = getattr(state, "last_reported", None) or state.last_updated
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None or not (
                timedelta(0) <= now - timestamp <= self.max_age):
            return {"status": "needs_origin"}
        services = self.hass.services
        if not services.has_service("waze_travel_time", "get_travel_times"):
            return {"status": "route_unavailable"}
        try:
            async with asyncio.timeout(12):
                data = await services.async_call("waze_travel_time", "get_travel_times", {
                    "origin": origin, "destination": destination, "region": self.region, "realtime": True,
                }, blocking=True, return_response=True)
        except (exceptions.HomeAssistantError, OSError, RuntimeError, TimeoutError, ValueError):
            return {"status": "route_unavailable"}
        if coordinates(self.hass.states.get(entity)) != origin:
            return {"status": "needs_origin"}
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

    async def send(self, target, item, _plan):
        await self.async_send(target, f"Ideje elindulni: {item.title}")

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
