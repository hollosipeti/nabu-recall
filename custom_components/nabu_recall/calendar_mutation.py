"""Fresh, exact single-event targeting; no destructive fallback."""
from datetime import date, datetime, time, timedelta, timezone
import re
from contextvars import ContextVar
from time import monotonic
import asyncio
from .calendar_ranges import iso_day, normalize_title
from .calendar_logic import _valid_local_time

# Original human utterance, scoped to this async turn only; never supplied by the model.
calendar_user_text = ContextVar('calendar_user_text', default=None)
calendar_turn = ContextVar('calendar_turn', default=None)


def require_series_delete_confirmation(hass, calendar_id, item):
    """Two explicit requests in the same HA conversation, same parent and ETag.

    Never accept confirmation from an LLM argument or a generic yes.
    No durable storage; expire pending confirmations after two minutes.
    """
    turn = calendar_turn.get()
    if not turn or not turn.get('conversation_id') or hass is None:
        raise ValueError('A sorozat törléséhez azonos beszélgetésben megerősítés szükséges')
    text = normalize_title(calendar_user_text.get() or '')
    title = normalize_title(item.get('summary', ''))
    key = (turn['conversation_id'], turn.get('user_id'), turn.get('device_id'))
    pending = hass.data.setdefault('nabu_recall_series_confirmation', {})
    now = monotonic()
    for k, value in list(pending.items()):
        if value[0] <= now:
            pending.pop(k, None)
    expected = (calendar_id, item['id'], item['etag'], title)
    previous = pending.pop(key, None)
    confirmed = text.rstrip('!.?') == f'megerositem, torold a teljes {title} sorozatot a naptarbol' or text.rstrip('!.?') == f'megerositem torold a teljes {title} sorozatot a naptarbol'
    if previous and previous[1] == expected and confirmed:
        return
    if not title:
        raise ValueError('A sorozat címe hiányzik')
    pending[key] = (now + 120, expected)
    raise ValueError(f'A teljes {item["summary"]} sorozat törléséhez két percen belül mondd: Megerősítem, töröld a teljes {item["summary"]} sorozatot a naptárból!')


def reserve_calendar_write():
    turn = calendar_turn.get()
    if turn is not None:
        if turn.get('write_attempted'):
            raise ValueError('Egy kérésben csak egy naptárírás engedélyezett')
        turn['write_attempted'] = True


def calendar_write_lock(hass, entity_id):
    # Adopted design principle: ha-calendar-actions, per-calendar async lock.
    return hass.data.setdefault('nabu_recall_calendar_locks', {}).setdefault(entity_id, asyncio.Lock())

def explicit_original_times(text):
    """Recognize original clock times, not destination times or model hints."""
    normalized = normalize_title(text or '')
    pattern = (r'\b(?:(delelot[t]?|delutan|reggel|este)\s+)?'
               r'(\d{1,2})(?:[:.](\d{2}))?\s*-?\s*'
               r'(?:(?:orakor|oras|orai|kor)\s*(?:kezdodo|kezdodott|kezdodik|kezdodot)?'
               r'|(?:kezdodo|kezdodott|kezdodik|kezdodot))\b')
    clocks = set()
    for period, hour, minute in re.findall(pattern, normalized):
        h, m = int(hour), int(minute or 0)
        if period in ('delutan', 'este') and 1 <= h < 12:
            h += 12
        if not 0 <= h <= 23 or not 0 <= m <= 59:
            raise ValueError("Érvénytelen eredeti kezdőidő")
        if period in ('delelott', 'reggel') and h >= 12:
            raise ValueError("Érvénytelen eredeti kezdőidő")
        clocks.add((h, m))
    return clocks


def explicit_original_time(text, start, tz):
    if not isinstance(start, datetime):
        return False
    local = start.astimezone(tz)
    return (local.hour, local.minute) in explicit_original_times(text)

def explicit_duration_change(text):
    return bool(text and re.search(r'\b(?:idotartam\w*|hosszat|hosszabbitsd|rovidebb|roviditsd|meddig|vege\w*|befejez\w*|\d+\s*(?:ora|perc)\s*(?:hosszu|tartson))\b', normalize_title(text)))


def parse_bound(value):
    if not isinstance(value, str):
        raise ValueError("ISO dátum vagy időpont szükséges")
    if len(value) == 10:
        return iso_day(value)
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Teljes ISO dátum vagy időzónás időpont szükséges") from None
    if dt.tzinfo is None:
        raise ValueError("Időzóna szükséges")
    return dt

 
def normalize_edit_bound(value, tz):
    """User-facing edit boundary: offsetless ISO means HA's local wall clock.

    Provider data still uses strict parse_bound. Explicit offsets denote an
    instant; convert to the HA zone, never replace an existing offset.
    """
    if not isinstance(value, str):
        raise ValueError("ISO dátum vagy időpont szükséges")
    if len(value) == 10:
        return iso_day(value)
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Teljes ISO dátum és időpont szükséges") from None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
        if not _valid_local_time(dt):
            raise ValueError("Nem egyértelmű vagy nem létező helyi időpont")
        return dt
    return dt.astimezone(tz)


def recurrence_requested(text):
    """Recognize common explicit Hungarian recurrence expressions, not date ranges."""
    return bool(re.search(r'\b(?:ismetlod\w*|ismetl\w*|naponta|hetente|havonta|evente|mindennap|minden\s+(?:nap\w*|het\w*|honap\w*|ev\w*|hetfo\w*|kedd\w*|szerda\w*|csutortok\w*|pentek\w*|szombat\w*|vasarnap\w*))\b', normalize_title(text or '')))


def recurrence_change_requested(text):
    """A recurring event's name or scope is not a request to change its rule."""
    text = normalize_title(text or '')
    return bool(re.search(
        r'\b(?:ismetlodese\w*|ismetlesi szabaly\w*|ismetlodesi szabaly\w*|gyakorisag\w*|'
        r'naponta|(?:ket|harom|negy)?hetente|havonta|evente|mindennap|'
        r'minden\s+(?:nap\w*|het\w*|honap\w*|ev\w*|hetfo\w*|kedd\w*|szerda\w*|csutortok\w*|pentek\w*|szombat\w*|vasarnap\w*)|'
        r'(?:\d+|egy|ket|ketto|harom|negy|ot|hat|het|nyolc|kilenc|tiz)\s+alkalommal)\b', text))


def following_date(text, now):
    """Resolve an explicit Hungarian split date; never infer from an AI result."""
    from .calendar_ranges import MONTHS, hungarian_month_day
    months = '|'.join(normalize_title(m) for m in MONTHS)
    match = re.search(r'\b(?:(\d{4})[.]?\s+)?(' + months + r')\s+(\d{1,2})[- ]?(?:atol|etol|jatol|jetol|tol)\b', text)
    if not match:
        return None
    year, month, day = match.groups()
    original_month = MONTHS[[normalize_title(m) for m in MONTHS].index(month)]
    return hungarian_month_day((year + '. ' if year else '') + original_month + ' ' + day, now)


def validate_recurrence(rule, start):
    """Validate a deliberately small, predictable RFC5545 subset.
    
    HA's own schema validates again when creating. Reject conflicting bounds
    and a weekly/monthly DTSTART outside the requested recurrence pattern.
    """
    if not isinstance(rule, str) or len(rule) > 250 or not rule:
        raise ValueError("Érvénytelen ismétlődési szabály")
    parts = {}
    for part in rule.upper().split(";"):
        key, sep, value = part.partition("=")
        if not sep or not value or key in parts or key not in {
                "FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "BYMONTHDAY", "BYMONTH"}:
            raise ValueError("Nem támogatott ismétlődési szabály")
        parts[key] = value
    freq = parts.get("FREQ")
    if freq not in {"DAILY", "WEEKLY", "MONTHLY", "YEARLY"}:
        raise ValueError("Nem támogatott ismétlődési gyakoriság")
    for key, limit in (("INTERVAL", 366), ("COUNT", 10000)):
        if key in parts and (not re.fullmatch(r'[1-9][0-9]*', parts[key]) or int(parts[key]) > limit):
            raise ValueError("Érvénytelen ismétlődési darabszám vagy intervallum")
    if "COUNT" in parts and "UNTIL" in parts:
        raise ValueError("COUNT és UNTIL együtt nem használható")
    if "UNTIL" in parts:
        try:
            if isinstance(start, datetime):
                last = datetime.strptime(parts["UNTIL"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
            else:
                last = datetime.strptime(parts["UNTIL"], "%Y%m%d").date()
            if last < start:
                raise ValueError()
        except ValueError:
            raise ValueError("Érvénytelen ismétlődési záródátum") from None
    if "BYDAY" in parts:
        days = parts["BYDAY"].split(",")
        if freq != "WEEKLY" or len(set(days)) != len(days) or any(d not in ("MO","TU","WE","TH","FR","SA","SU") for d in days) or ("MO","TU","WE","TH","FR","SA","SU")[start.weekday()] not in days:
            raise ValueError("A kezdőnap nem illik a heti ismétlődéshez")
    for key, maximum, actual in (("BYMONTHDAY",31,start.day), ("BYMONTH",12,start.month)):
        if key in parts:
            items = parts[key].split(",")
            if freq not in ({"MONTHLY","YEARLY"} if key == "BYMONTHDAY" else {"YEARLY"}) or any(not re.fullmatch(r'[1-9][0-9]*', v) or int(v)>maximum for v in items) or len(set(items)) != len(items) or actual not in map(int,items):
                raise ValueError("A kezdődátum nem illik az ismétlődési szabályhoz")
    return ";".join(f"{key}={value}" for key, value in parts.items())


async def edit_event(hass, entity, values, now, google=None):
    scope = values.get('scope', 'single')
    text = normalize_title(calendar_user_text.get() or '')
    series_requested = bool(re.search(r'\b(?:osszes|teljes|egesz|minden alkalom|valamennyi)\b', text))
    split_day = following_date(text, now)
    following = split_day is not None or bool(re.search(r'\b(?:mostantol|ettol kezdve|ettol az alkalomtol|ettol az idoponttol|innentol|ezentul|jovoben)\b', text))
    if following:
        requested_scope = 'following'
    elif series_requested:
        requested_scope = 'series'
    else:
        requested_scope = 'single'
    values = dict(values)
    # Correct a model's wrong scope only for a clear, dated update with the
    # actual title present in the utterance. Never promote a deletion.
    if (requested_scope == 'following' and values.get('action') == 'update'
            and split_day is not None and not series_requested
            and normalize_title(values.get('title', '')) in text
            and normalize_title(values.get('title', ''))):
        scope = values['scope'] = 'following'
    if scope != requested_scope:
        raise ValueError('Pontosítsd: egy alkalom, ettől az alkalomtól, vagy a teljes sorozat?')
    if scope == 'following' and split_day is not None and iso_day(values["date"]) != split_day:
        raise ValueError('A sorozat kettéválasztásának dátuma eltér a kérésben megadott naptól')
    if scope in ('series', 'following') and google is None:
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
    # Resolve original clock constraints from the human request, never from
    # a model hint. A destination time ("órára") is not an original time.
    user_text = calendar_user_text.get()
    time_text = text
    for key in ("title", "new_title", "new_location"):
        literal = normalize_title(values.get(key, ""))
        if literal:
            time_text = time_text.replace(literal, " ")
    original_times = explicit_original_times(time_text)
    if original_times:
        if len(original_times) != 1:
            raise ValueError("Az eredeti kezdőidő nem egyértelmű")
        clock = next(iter(original_times))
        matches = [event for event in matches
                   if isinstance(event.start, datetime)
                   and (event.start.astimezone(now.tzinfo).hour,
                        event.start.astimezone(now.tzinfo).minute) == clock]
    elif user_text is None and "original_start" in values and matches:
        # Non-conversation callers retain strict optimistic identity checks.
        requested = parse_bound(values["original_start"])
        matches = [event for event in matches if event.start == requested]
    elif matches and re.search(
            r'\b(?:\d{1,2}[:.]\d{2}|\d{1,2}\s*(?:orakor|oras|orai|kor)|'
            r'kezdodo|kezdodott|kezdodik|kezdodot)\b', time_text):
        # If a time is present but its role is not understood, do not silently
        # discard it. Exact destination-only moves are handled separately.
        destination = values.get("new_start")
        if not destination or not re.search(r'\b(?:tedd at|helyezd at|rakd at|modositsd)\b', time_text):
            raise ValueError("Az eredeti kezdőidő nem egyértelmű")
        if len(matches) != 1:
            raise ValueError("Az esemény nem található vagy nem egyértelmű; pontosíts")
        # A supplied hint may only narrow this unique match, not override it.
        if "original_start" in values:
            requested = parse_bound(values["original_start"])
            matches = [event for event in matches if event.start == requested]
    if len(matches) != 1:
        raise ValueError("Az esemény nem található vagy nem egyértelmű; pontosíts")
    event = matches[0]
    if not event.uid or not event.uid.strip():
        raise ValueError("Az eseménynek nincs használható azonosítója")
    if event.rrule and not event.recurrence_id:
        raise ValueError("Ismétlődő sorozat módosítása vagy törlése nem támogatott")
    if values["action"] == "delete":
        if any(k in values for k in ("new_title", "new_start", "new_end", "new_location", "new_rrule")):
            raise ValueError("Törléshez nem adható új érték")
        if google is not None and (event.recurrence_id or scope in ("series", "following")):
            from .google_calendar import patch_google_event
            return await patch_google_event(hass, google, event, values, event.start, event.end, event.summary, now)
        if event.recurrence_id:
            raise ValueError("Ismétlődő alkalom törléséhez Google Naptár bővítés szükséges")
        await entity.async_delete_event(event.uid, recurrence_id=event.recurrence_id)
        return {"status": "deleted", "title": event.summary, "start": event.start.isoformat()}
    if values["action"] != "update":
        raise ValueError("Ismeretlen művelet")
    if not any(k in values for k in ("new_title", "new_start", "new_end", "new_location", "new_rrule")):
        raise ValueError("Hiányzik az új érték")
    # Ignore an invented RRULE only when another requested edit can proceed.
    # The Google backend computes the remaining COUNT from the real parent.
    intent_text = text
    for key in ("title", "new_title", "new_location"):
        literal = normalize_title(values.get(key, ""))
        if literal:
            intent_text = intent_text.replace(literal, " ")
    if "new_rrule" in values and (scope not in ("series", "following") or google is None or not recurrence_change_requested(intent_text)):
        values.pop("new_rrule")
        if not any(k in values for k in ("new_title", "new_start", "new_end", "new_location")):
            raise ValueError("Az ismétlődési szabály csak kifejezett sorozatmódosítással változtatható")
    new_start = normalize_edit_bound(values["new_start"], now.tzinfo) if "new_start" in values else event.start
    if isinstance(new_start, datetime) != isinstance(event.start, datetime):
        raise ValueError("Az egész napos és időzített típus közötti átalakítás nem támogatott")
    if "new_start" in values and "new_end" in values and calendar_user_text.get() is not None and not explicit_duration_change(calendar_user_text.get()):
        values.pop("new_end")
    if "new_end" in values:
        new_end = normalize_edit_bound(values["new_end"], now.tzinfo)
    elif isinstance(new_start, datetime):
        duration = event.end.astimezone(timezone.utc) - event.start.astimezone(timezone.utc)
        new_end = (new_start.astimezone(timezone.utc) + duration).astimezone(new_start.tzinfo)
    else:
        new_end = new_start + (event.end - event.start)
    if isinstance(new_start, datetime) != isinstance(new_end, datetime):
        raise ValueError("Érvénytelen időtartam")
    if ((new_end.astimezone(timezone.utc) <= new_start.astimezone(timezone.utc))
            if isinstance(new_start, datetime) else new_end <= new_start):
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
