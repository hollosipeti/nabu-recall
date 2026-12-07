"""On-demand Waze route estimate and deterministic departure calculation."""
import asyncio
import math
from datetime import datetime, timedelta, timezone

REGIONS = ("us", "na", "eu", "il", "au")


def parse_arrival(value):
    if not isinstance(value, str):
        raise ValueError("An ISO timestamp is required")
    arrival = datetime.fromisoformat(value)
    if arrival.tzinfo is None or arrival.utcoffset() is None:
        raise ValueError("Arrival must include a timezone offset")
    return arrival


def fastest_minutes(payload):
    routes = payload.get("routes") if isinstance(payload, dict) else None
    if not isinstance(routes, list):
        raise ValueError("Invalid Waze response")
    valid = []
    for route in routes:
        if not isinstance(route, dict):
            continue
        duration = route.get("duration")
        if type(duration) in (int, float) and 0 <= duration <= 10080 and math.isfinite(duration):
            valid.append(duration)
    if not valid:
        raise ValueError("No valid Waze routes")
    return math.ceil(min(valid))


def departure_plan(arrival_at, minutes, arrival_buffer=15, preparation=10):
    arrival = parse_arrival(arrival_at)
    if type(minutes) is not int or not 0 <= minutes <= 10080:
        raise ValueError("Invalid travel duration")
    if any(type(n) is not int or not 0 <= n <= 120 for n in (arrival_buffer, preparation)):
        raise ValueError("Invalid time buffer")
    departure = arrival - timedelta(minutes=minutes + arrival_buffer)
    reminder = departure - timedelta(minutes=preparation)
    return {"arrival_at": arrival.isoformat(), "travel_minutes": minutes,
            "arrival_buffer": arrival_buffer, "preparation": preparation,
            "departure_at": departure.isoformat(), "reminder_at": reminder.isoformat()}


async def quote(hass, origin, destination, arrival_at, arrival_buffer=15,
                preparation=10, region="eu", context=None):
    """No polling, retries, persistence or notification side effects."""
    if any(not isinstance(v, str) or not 0 < len(v.strip()) <= 300 for v in (origin, destination)):
        raise ValueError("Origin and destination are required")
    if region not in REGIONS:
        raise ValueError("Invalid Waze region")
    arrival = parse_arrival(arrival_at)
    if arrival <= datetime.now(timezone.utc):
        raise ValueError("Future arrival required")
    departure_plan(arrival_at, 0, arrival_buffer, preparation)
    if not hass.services.has_service("waze_travel_time", "get_travel_times"):
        raise RuntimeError("Waze action unavailable")
    async with asyncio.timeout(20):
        result = await hass.services.async_call(
            "waze_travel_time", "get_travel_times",
            {"origin": origin.strip(), "destination": destination.strip(),
             "region": region, "realtime": True, "units": "metric",
             "vehicle_type": "car"},
            blocking=True, return_response=True, context=context)
    plan = departure_plan(arrival_at, fastest_minutes(result), arrival_buffer, preparation)
    now = datetime.now(timezone.utc)
    return {**plan, "estimated_at": now.isoformat(),
            "departure_overdue": parse_arrival(plan["departure_at"]) <= now,
            "reminder_due": parse_arrival(plan["reminder_at"]) <= now,
            "source": "waze_current_traffic", "delivery_enabled": False}
