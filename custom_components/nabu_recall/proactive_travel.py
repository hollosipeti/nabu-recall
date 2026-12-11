"""On-demand Waze route estimate and deterministic departure calculation."""
import asyncio
import math
import re
from urllib.parse import urlsplit
from datetime import datetime, timedelta, timezone

REGIONS = ("us", "na", "eu", "il", "au")


# Fixed route points are persisted, not a provider's transient route estimate.
ROUTE_METADATA = {f"{point}_{field}" for point in ("origin", "destination")
                  for field in ("coordinates", "resolved", "source")}
_COORDINATE_PATTERN = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)\s*,\s*[+-]?(?:\d+(?:\.\d+)?|\.\d+)"


def coordinate_pair(value):
    """Validate latitude/longitude and retain meaningful decimal precision."""
    if not isinstance(value, str) or not re.fullmatch(_COORDINATE_PATTERN, value.strip()):
        raise ValueError("Érvényes szélesség, hosszúság koordinátapár szükséges.")
    lat, lon = (float(part) for part in value.split(","))
    if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("Érvénytelen földrajzi koordináta.")
    return ",".join(part.strip() for part in value.strip().split(","))


def explicit_coordinate(value, text):
    """An explicit numeric pair in the current request or calendar location."""
    target = tuple(float(part) for part in coordinate_pair(value).split(","))
    for match in re.finditer(r"(?<![\d.])" + _COORDINATE_PATTERN + r"(?![\d.])", text or ""):
        try:
            if tuple(float(part) for part in coordinate_pair(match.group()).split(",")) == target:
                return True
        except ValueError:
            continue
    return False


def route_point(trigger, point):
    return trigger.get(point + "_coordinates", trigger[point])


def _normalize_route_metadata(result):
    for point in ("origin", "destination"):
        coordinates, resolved, source = (point + "_" + field for field in ("coordinates", "resolved", "source"))
        if coordinates not in result:
            if resolved in result or source in result:
                raise ValueError("Hiányzó helykoordináta.")
            # Preserve legacy address-based tasks. Validate a literal numeric pair.
            if re.fullmatch(_COORDINATE_PATTERN, result[point]):
                result[point] = coordinate_pair(result[point])
            continue
        if re.fullmatch(r"[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+", result[point]):
            raise ValueError("HA-entitás koordinátája nem írható felül.")
        result[coordinates] = coordinate_pair(result[coordinates])
        if resolved in result:
            label = result[resolved]
            if not isinstance(label, str) or not 0 < len(label.strip()) <= 300:
                raise ValueError("Érvénytelen feloldott helynév.")
            result[resolved] = label.strip()
        if source in result:
            url = result[source]
            if (not isinstance(url, str) or len(url) > 500 or re.search(r"\s|[\x00-\x1f]", url)
                    or resolved not in result):
                raise ValueError("A keresési forrás és feloldott helynév szükséges.")
            parsed = urlsplit(url)
            if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("Érvénytelen keresési forrás.")
    return result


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
    earliest = now + timedelta(minutes=plan["travel_minutes"])
    return {**plan, "estimated_at": now.isoformat(),
            "earliest_arrival_at": earliest.isoformat(),
            "arrival_unreachable": earliest > arrival,
            "departure_overdue": parse_arrival(plan["departure_at"]) <= now,
            "reminder_due": parse_arrival(plan["reminder_at"]) <= now,
            "source": "waze_current_traffic", "delivery_enabled": False}


def normalize_travel_trigger(value):
    """Persist only explicit route intent, not GPS history or a cached estimate."""
    if not isinstance(value, dict) or value.get("type") != "travel":
        raise ValueError("Invalid travel trigger")
    required = {"type", "origin", "destination", "arrival_at"}
    allowed = required | {"arrival_buffer", "preparation", "region", "calendar"} | ROUTE_METADATA
    if not required <= value.keys() or value.keys() - allowed:
        raise ValueError("Invalid travel fields")
    result = dict(value)
    for key in ("origin", "destination"):
        item = result[key]
        if not isinstance(item, str) or not 0 < len(item.strip()) <= 300:
            raise ValueError("Origin and destination are required")
        result[key] = item.strip()
    _normalize_route_metadata(result)
    result["arrival_at"] = parse_arrival(result["arrival_at"]).astimezone(timezone.utc).isoformat()
    result.setdefault("region", "eu")
    if result["region"] not in REGIONS:
        raise ValueError("Invalid Waze region")
    for key in ("arrival_buffer", "preparation"):
        if key in result and (type(result[key]) is not int or not 0 <= result[key] <= 120):
            raise ValueError("Invalid time buffer")
    if "calendar" in result:
        link = result["calendar"]
        if not isinstance(link, dict) or set(link) != {"entity_id", "title", "day", "location"}:
            raise ValueError("Invalid calendar link")
        import re
        from datetime import date
        if not isinstance(link["entity_id"], str) or not re.fullmatch(r"calendar\.[a-z0-9_]+", link["entity_id"]):
            raise ValueError("Invalid calendar")
        if not isinstance(link["title"], str) or not 0 < len(link["title"].strip()) <= 300:
            raise ValueError("Invalid event title")
        if not isinstance(link["location"], str) or len(link["location"]) > 300:
            raise ValueError("Invalid event location")
        if not isinstance(link["day"], str) or date.fromisoformat(link["day"]).isoformat() != link["day"]:
            raise ValueError("Invalid event day")
        result["calendar"] = dict(link)
    return result


def effective_buffers(trigger, profile):
    """Event overrides win over person defaults, including explicit zero."""
    return (trigger.get("arrival_buffer", profile.get("arrival_buffer", 15)),
            trigger.get("preparation", profile.get("preparation", 10)))


def next_travel_check(now, arrival, plan=None):
    """Bounded checks in the final six hours; earlier trips need a fixed reminder."""
    if now >= arrival:
        return None
    start = arrival - timedelta(hours=6)
    if now < start:
        return start
    if plan is None:
        return min(arrival, now + timedelta(minutes=15))
    due = parse_arrival(plan["reminder_at"])
    if due <= now:
        return now
    return min(arrival, due, now + timedelta(minutes=5 if due - now <= timedelta(hours=1) else 15))
