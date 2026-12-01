"""Fresh, exact single-event targeting; no destructive fallback."""
from datetime import date, datetime, time, timedelta, timezone
import re
from contextvars import ContextVar

# Original human utterance, scoped to this async turn only; never supplied by the model.
calendar_user_text = ContextVar('calendar_user_text', default=None)

def explicit_original_time(text, start, tz):
    if not text or not isinstance(start, datetime):
        return False
    local = start.astimezone(tz)
    normalized = normalize_title(text)
    # Only a time explicitly connected to the original event, not its new destination.
    pattern = r'(?:(delelot[t]?|delutan|reggel|este)\s+)?(\d{1,2})(?::(\d{2}))?\s*(?:orakor|orai|oras|kor)?\s*(?:kezdodo|kezdodott|kezdodik|kezdodot)'
    for period, hour, minute in re.findall(pattern, normalized):
        h = int(hour)
        if period in ('delutan', 'este') and 1 <= h < 12:
            h += 12
        if h == local.hour and int(minute or 0) == local.minute:
            return True
    return False

def explicit_duration_change(text):
    return bool(text and re.search(r'\b(?:idotartam\w*|hosszat|hosszabbitsd|rovidebb|roviditsd|meddig|vege\w*|befejez\w*|\d+\s*(?:ora|perc)\s*(?:hosszu|tartson))\b', normalize_title(text)))
from .calendar_ranges import iso_day, normalize_title


def parse_bound(value):
    if not isinstance(value, str):
        raise ValueError("ISO dátum vagy időpont szükséges")
    if len(value) == 10:
        return iso_day(value)
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Időzóna szükséges")
    return dt


async def edit_event(hass, entity, values, now, google=None):
    scope = values.get('scope', 'single')
    text = normalize_title(calendar_user_text.get() or '')
    series_requested = bool(re.search(r'\b(?:osszes|teljes sorozat|egesz sorozat|minden alkalom|valamennyi)\b', text))
    following = bool(re.search(r'\b(?:mostantol|ettol kezdve|ettol az alkalomtol|innentol)\b', text))
    if following or scope == 'following':
        raise ValueError('A sorozat kettéválasztása még nem támogatott')
    if scope not in ('single', 'series') or series_requested != (scope == 'series'):
        raise ValueError('Pontosítsd: egy alkalom vagy a teljes ismétlődő sorozat?')
    if scope == 'series' and google is None:
        raise ValueError('A teljes sorozat kezeléséhez Google Naptár bővítés szükséges')
    day = iso_day(values["date"])
    start = datetime.combine(day, time.min, now.tzinfo)
    end = start + timedelta(days=1)
    title = normalize_title(values["title"])
    if not title:
        raise ValueError("Hiányzó eseménynév")
    events = await entity.async_get_events(hass, start, end)
    matches = [event for event in events
               if normalize_title(event.summary) == title
               and (event.start.astimezone(now.tzinfo).date()
                    if isinstance(event.start, datetime) else event.start) == day]
    if len(matches) > 1 and "original_start" in values:
        requested = parse_bound(values["original_start"])
        if explicit_original_time(calendar_user_text.get(), requested, now.tzinfo):
            matches = [event for event in matches if event.start == requested]
    elif len(matches) == 1 and "original_start" in values:
        matches = [event for event in matches if event.start == parse_bound(values["original_start"])]
    if len(matches) != 1:
        raise ValueError("Az esemény nem található vagy nem egyértelmű; pontosíts")
    event = matches[0]
    if not event.uid or not event.uid.strip():
        raise ValueError("Az eseménynek nincs használható azonosítója")
    if event.rrule and not event.recurrence_id:
        raise ValueError("Ismétlődő sorozat módosítása vagy törlése nem támogatott")
    if values["action"] == "delete":
        if any(k in values for k in ("new_title", "new_start", "new_end", "new_location")):
            raise ValueError("Törléshez nem adható új érték")
        if google is not None and (event.recurrence_id or scope == "series"):
            from .google_calendar import patch_google_event
            return await patch_google_event(hass, google, event, values, event.start, event.end, event.summary, now)
        if event.recurrence_id:
            raise ValueError("Ismétlődő alkalom törléséhez Google Naptár bővítés szükséges")
        await entity.async_delete_event(event.uid, recurrence_id=event.recurrence_id)
        return {"status": "deleted", "title": event.summary, "start": event.start.isoformat()}
    if values["action"] != "update":
        raise ValueError("Ismeretlen művelet")
    if not any(k in values for k in ("new_title", "new_start", "new_end", "new_location")):
        raise ValueError("Hiányzik az új érték")
    new_start = parse_bound(values["new_start"]) if "new_start" in values else event.start
    if isinstance(new_start, datetime) != isinstance(event.start, datetime):
        raise ValueError("Az egész napos és időzített típus közötti átalakítás nem támogatott")
    values = dict(values)
    if "new_start" in values and "new_end" in values and calendar_user_text.get() is not None and not explicit_duration_change(calendar_user_text.get()):
        values.pop("new_end")
    if "new_end" in values:
        new_end = parse_bound(values["new_end"])
    elif isinstance(new_start, datetime):
        duration = event.end.astimezone(timezone.utc) - event.start.astimezone(timezone.utc)
        new_end = (new_start.astimezone(timezone.utc) + duration).astimezone(new_start.tzinfo)
    else:
        new_end = new_start + (event.end - event.start)
    if isinstance(new_start, datetime) != isinstance(new_end, datetime) or new_end <= new_start:
        raise ValueError("Érvénytelen időtartam")
    summary = values["new_title"].strip() if "new_title" in values else event.summary
    if not summary.strip():
        raise ValueError("Üres eseménynév")
    if google is not None:
        from .google_calendar import patch_google_event
        return await patch_google_event(hass, google, event, values, new_start, new_end, summary, now)
    # Use the same validation schema as HA's calendar editor.
    from homeassistant.components.calendar import WEBSOCKET_EVENT_SCHEMA
    payload = {"dtstart": new_start, "dtend": new_end, "summary": summary}
    for key in ("description", "location"):
        value = getattr(event, key, None)
        if value is not None:
            payload[key] = value
    if "new_location" in values:
        payload["location"] = values["new_location"]
    payload = WEBSOCKET_EVENT_SCHEMA(payload)
    await entity.async_update_event(event.uid, payload, recurrence_id=event.recurrence_id)
    return {"status": "updated", "title": summary, "start": new_start.isoformat(), "end": new_end.isoformat()}
