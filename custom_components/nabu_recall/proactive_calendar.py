"""Bounded, exact calendar lookup. No background calendar scan or mutation."""
import asyncio
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from .proactive_travel import parse_arrival


class CalendarLookupError(ValueError):
    """Expected lookup failure, safe to explain without leaking calendar data."""

    def __init__(self, message, missing=None):
        super().__init__(message)
        self.missing = missing


async def _calendar_matches(hass, entry, ids, title, day, context=None):
    if not ids or any(eid not in entry.options.get("proactive_calendars", []) for eid in ids):
        raise CalendarLookupError("A naptár nincs engedélyezve a proaktív feladatokhoz.")
    if not isinstance(title, str) or not 0 < len(title.strip()) <= 300:
        raise CalendarLookupError("Mi az esemény pontos neve?", "event_title")
    try:
        selected = date.fromisoformat(day)
    except (TypeError, ValueError):
        raise CalendarLookupError("Melyik napon lesz az esemény?", "event_day") from None
    tz = ZoneInfo(hass.config.time_zone)
    start = datetime.combine(selected, time.min, tz)
    end = datetime.combine(selected + timedelta(days=1), time.min, tz)
    async with asyncio.timeout(15):
        data = await hass.services.async_call(
            "calendar", "get_events",
            {"entity_id": ids[0] if len(ids) == 1 else ids, "start_date_time": start.isoformat(),
             "end_date_time": end.isoformat()},
            blocking=True, return_response=True, context=context)
    matches = []
    for entity_id in ids:
        events = data.get(entity_id, {}).get("events") if isinstance(data, dict) else None
        if not isinstance(events, list):
            raise RuntimeError("Calendar response unavailable")
        for event in events:
            if not isinstance(event, dict) or str(event.get("summary", "")).strip().casefold() != title.strip().casefold():
                continue
            try:
                event_start = parse_arrival(event.get("start"))
            except (ValueError, TypeError):
                continue  # all-day events do not define an arrival time
            if event_start.astimezone(tz).date() != selected:
                continue
            location = event.get("location") or ""
            if not isinstance(location, str) or len(location) > 300:
                raise CalendarLookupError("Érvénytelen naptári helyszín.")
            matches.append({"arrival_at": event_start.astimezone(timezone.utc).isoformat(),
                            "calendar": {"entity_id": entity_id, "title": title.strip(),
                                         "day": selected.isoformat(), "location": location.strip()}})
    return matches


async def calendar_snapshot(hass, entry, entity_id, title, day, context=None):
    matches = await _calendar_matches(hass, entry, [entity_id], title, day, context)
    if len(matches) != 1:
        raise CalendarLookupError("A megadott naptári esemény nem található vagy nem egyértelmű.")
    return matches[0]


async def find_calendar_snapshot(hass, entry, ids, title, day, context=None):
    """Exact title/day, one read of explicitly allowed/exposed calendars.

    Default is ordered first by the caller, but it never hides duplicate matches.
    No successful partial result when a candidate calendar fails.
    """
    matches = await _calendar_matches(hass, entry, ids, title, day, context)
    if not matches:
        raise CalendarLookupError("Nem találtam ilyen időzített eseményt az engedélyezett naptárakban.")
    if len(matches) != 1:
        if len({match["calendar"]["entity_id"] for match in matches}) > 1:
            raise CalendarLookupError("Több naptárban is van ilyen esemény. Melyik naptárban keressem?", "calendar")
        raise CalendarLookupError("Több azonos nevű esemény van ezen a napon; pontosítsd az esemény nevét.", "event_title")
    return matches[0]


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
