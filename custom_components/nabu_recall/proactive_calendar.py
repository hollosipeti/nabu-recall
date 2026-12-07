"""Bounded, exact calendar lookup. No calendar scan or mutation."""
import asyncio
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from .proactive_travel import parse_arrival


async def calendar_snapshot(hass, entry, entity_id, title, day, context=None):
    if entity_id not in entry.options.get("proactive_calendars", []):
        raise ValueError("Calendar not enabled for proactive tasks")
    if not isinstance(title, str) or not 0 < len(title.strip()) <= 300:
        raise ValueError("Explicit event title required")
    tz = ZoneInfo(hass.config.time_zone)
    selected = date.fromisoformat(day)
    start = datetime.combine(selected, time.min, tz)
    end = datetime.combine(selected + timedelta(days=1), time.min, tz)
    async with asyncio.timeout(15):
        data = await hass.services.async_call(
            "calendar", "get_events",
            {"entity_id": entity_id, "start_date_time": start.isoformat(),
             "end_date_time": end.isoformat()},
            blocking=True, return_response=True, context=context)
    events = data.get(entity_id, {}).get("events") if isinstance(data, dict) else None
    if not isinstance(events, list):
        raise RuntimeError("Calendar response unavailable")
    matches = []
    for event in events:
        if not isinstance(event, dict) or str(event.get("summary", "")).strip().casefold() != title.strip().casefold():
            continue
        try:
            event_start = parse_arrival(event.get("start"))
        except (ValueError, TypeError):
            continue  # all-day events do not define an arrival time
        if event_start.astimezone(tz).date() == selected:
            matches.append((event_start, event))
    if len(matches) != 1:
        raise ValueError("Timed event missing or ambiguous")
    event_start, event = matches[0]
    location = event.get("location") or ""
    if not isinstance(location, str) or len(location) > 300:
        raise ValueError("Invalid calendar location")
    return {"arrival_at": event_start.astimezone(timezone.utc).isoformat(),
            "calendar": {"entity_id": entity_id, "title": title.strip(),
                         "day": selected.isoformat(), "location": location.strip()}}


async def revalidate_calendar(hass, entry, trigger):
    """Stop rather than guess if an event was moved, removed or changed."""
    link = trigger.get("calendar")
    if not link:
        return True
    try:
        current = await calendar_snapshot(hass, entry, link["entity_id"], link["title"], link["day"])
    except ValueError:
        return False
    return current["arrival_at"] == trigger["arrival_at"] and current["calendar"] == link
