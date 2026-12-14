"""Explicit one-shot live briefing. Read-only, no AI, polling or new storage.

Only confirmed, structured sources are read when a task is delivered. A
calendar title is data, never an instruction. Shared speech is opt-in.
"""
import asyncio
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

from .proactive_people import display_name

MAX_EVENTS = 6
CALENDAR_TIMEOUT = 5
DEFAULT_MESSAGE = "Aktuális tájékoztatás."


def normalize_briefing(value):
    if not isinstance(value, dict) or not value or not set(value) <= {"calendar", "sensor", "sensor_label"}:
        raise ValueError("Érvénytelen aktuális tájékoztatás.")
    result = {}
    if "calendar" in value:
        cal = value["calendar"]
        if not isinstance(cal, dict) or set(cal) != {"entity_id", "day"}:
            raise ValueError("Naptár és nap szükséges.")
        eid, day = cal["entity_id"], cal["day"]
        if not isinstance(eid, str) or not re.fullmatch(r"calendar\.[a-z0-9_]+", eid):
            raise ValueError("Érvénytelen naptár.")
        if not isinstance(day, str):
            raise ValueError("Érvénytelen naptári nap.")
        if day not in ("today", "tomorrow"):
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                raise ValueError("A nap legyen today, tomorrow vagy ISO dátum.")
            if date.fromisoformat(day) == date.max:
                raise ValueError("Érvénytelen záródátum.")
        result["calendar"] = {"entity_id": eid, "day": day}
    if "sensor" in value:
        sensor = value["sensor"]
        if not isinstance(sensor, str) or not re.fullmatch(r"sensor\.[a-z0-9_]+", sensor):
            raise ValueError("Csak egy kiválasztott sensor entitás olvasható ki.")
        result["sensor"] = sensor
    if "sensor_label" in value:
        label = value["sensor_label"]
        if "sensor" not in result or not isinstance(label, str) or not 0 < len(label.strip()) <= 80 or not re.fullmatch(r"[\wáéíóöőúüűÁÉÍÓÖŐÚÜŰ -]+", label, re.UNICODE) or any(ch.isdigit() for ch in label):
            raise ValueError("Érvénytelen szenzormegnevezés.")
        result["sensor_label"] = " ".join(label.split())
    return result


def sources_authorized(hass, entry, briefing):
    """Recheck the current Assist exposure and proactive calendar allowlist."""
    from homeassistant.components.homeassistant import async_should_expose
    briefing = normalize_briefing(briefing)
    calendar = briefing.get("calendar")
    if calendar:
        eid = calendar["entity_id"]
        if eid not in entry.options.get("proactive_calendars", []) or not async_should_expose(hass, "conversation", eid):
            return False
    if "sensor" in briefing and not async_should_expose(hass, "conversation", briefing["sensor"]):
        return False
    return True


def validate_sources(hass, entry, briefing):
    briefing = normalize_briefing(briefing)
    if not sources_authorized(hass, entry, briefing):
        raise ValueError("Az aktuális tájékoztatás forrása nincs engedélyezve.")
    if "calendar" in briefing:
        if hass.states.get(briefing["calendar"]["entity_id"]) is None or not hass.services.has_service("calendar", "get_events"):
            raise ValueError("A kiválasztott naptár nem elérhető.")
    if "sensor" in briefing and hass.states.get(briefing["sensor"]) is None:
        raise ValueError("A kiválasztott szenzor nem elérhető.")


def day_description(day):
    return {"today": "a jelzés napján", "tomorrow": "a jelzést követő napon"}.get(day, day)


def describe_briefing(hass, briefing):
    parts = []
    if "calendar" in briefing:
        cal = briefing["calendar"]
        parts.append(f'{display_name(hass, cal["entity_id"])} naptár programjai {day_description(cal["day"])}')
    if "sensor" in briefing:
        source = display_name(hass, briefing["sensor"])
        label = briefing.get("sensor_label")
        parts.append(f"{label} (forrás: {source})" if label else f"{source} aktuális értéke")
    return "; ".join(parts)


def _label(value, limit=160):
    if not isinstance(value, str):
        raise ValueError("Invalid source label")
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("Empty source label")
    return cleaned if len(cleaned) <= limit else cleaned[:limit-1] + "…"


def _event_times(event, tz):
    if not isinstance(event, dict):
        raise ValueError("Invalid calendar event")
    start, end = event["start"], event["end"]
    if not isinstance(start, str) or not isinstance(end, str):
        raise ValueError("Invalid calendar time")
    all_day = len(start) == len(end) == 10
    if all_day:
        first = datetime.combine(date.fromisoformat(start), time.min, tz)
        last = datetime.combine(date.fromisoformat(end), time.min, tz)
    else:
        first, last = datetime.fromisoformat(start), datetime.fromisoformat(end)
        if first.utcoffset() is None or last.utcoffset() is None:
            raise ValueError("Missing calendar timezone")
        first, last = first.astimezone(tz), last.astimezone(tz)
    if last.astimezone(timezone.utc) <= first.astimezone(timezone.utc):
        raise ValueError("Invalid calendar interval")
    return first, last, all_day


async def calendar_briefing(hass, calendar, now):
    eid, day = calendar["entity_id"], calendar["day"]
    chosen = (now.date() + timedelta(days=int(day == "tomorrow"))
              if day in ("today", "tomorrow") else date.fromisoformat(day))
    start = datetime.combine(chosen, time.min, now.tzinfo)
    end = datetime.combine(chosen + timedelta(days=1), time.min, now.tzinfo)
    name = _label(display_name(hass, eid), 80)
    if name == eid:
        name = "Kiválasztott naptár"
    day_label = {"today": "Mai programok", "tomorrow": "Holnapi programok"}.get(day, "Programok")
    heading = f"{day_label} ({name}, {chosen:%Y.%m.%d.})"
    try:
        state = hass.states.get(eid)
        if state is None or state.state in ("unknown", "unavailable") or not hass.services.has_service("calendar", "get_events"):
            raise ValueError("Calendar unavailable")
        async with asyncio.timeout(CALENDAR_TIMEOUT):
            response = await hass.services.async_call(
                "calendar", "get_events",
                {"entity_id": eid, "start_date_time": start.isoformat(), "end_date_time": end.isoformat()},
                blocking=True, return_response=True)
        events = response[eid]["events"]
        if not isinstance(events, list) or len(events) > 1000:
            raise ValueError("Invalid calendar response")
        rows = []
        for event in events:
            first, last, all_day = _event_times(event, now.tzinfo)
            if first.astimezone(timezone.utc) >= end.astimezone(timezone.utc) or last.astimezone(timezone.utc) <= start.astimezone(timezone.utc):
                continue
            title = _label(event["summary"])
            label = ("egész napos" if all_day else
                     "már folyamatban" if first.date() < chosen else f"{first:%H:%M}")
            rows.append((first.astimezone(timezone.utc), title, label))
        rows.sort(key=lambda r: (r[0], r[1], r[2]))
        if not rows:
            return f"{heading}: nincs bejegyzett program."
        text = f"{heading}: " + "; ".join(f"{label}: {title}" for _, title, label in rows[:MAX_EVENTS]) + "."
        if len(rows) > MAX_EVENTS:
            text += f" További {len(rows)-MAX_EVENTS} program van a naptárban."
        return text
    except Exception:
        # Never pass provider errors, descriptions, addresses or stale results.
        return f"{heading}: a friss programlista nem elérhető."


def sensor_briefing(hass, eid, label=None):
    name = _label(label or display_name(hass, eid), 80)
    if name == eid:
        name = "A kiválasztott szenzor"
    state = hass.states.get(eid)
    try:
        raw = state.state
        # Numeric sensors only; never read arbitrary attributes or text states.
        if not isinstance(raw, str) or not 0 < len(raw) <= 48:
            raise ValueError("Invalid sensor value")
        value = Decimal(raw)
        if not value.is_finite() or (value and not -12 <= value.adjusted() <= 15):
            raise ValueError("Invalid sensor value")
        number = format(value, "f") if value else "0"
        if len(number) > 64:
            raise ValueError("Invalid sensor precision")
        unit = state.attributes.get("unit_of_measurement") or ""
        if not isinstance(unit, str) or len(unit) > 32:
            raise ValueError("Invalid sensor unit")
        if unit in ("°C", "°F", "K") and value:
            number = format(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), "f")
            if number == "-0.0":
                number = "0.0"
        return f'{name}: {number.replace(".", ",")}' + (f' {" ".join(unit.split())}' if unit else "") + "."
    except (AttributeError, InvalidOperation, ValueError, TypeError):
        return f"{name}: az aktuális érték nem elérhető."


async def render_briefing(hass, entry, briefing, now):
    parts = []
    if "calendar" in briefing:
        parts.append(await calendar_briefing(hass, briefing["calendar"], now))
    if "sensor" in briefing:
        if not sources_authorized(hass, entry, briefing):
            raise ValueError("Briefing authorization changed")
        parts.append(sensor_briefing(hass, briefing["sensor"], briefing.get("sensor_label")))
    return " ".join(parts)
