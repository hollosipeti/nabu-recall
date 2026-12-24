"""Fresh, exact single-event targeting; no destructive fallback."""
from datetime import date, datetime, time, timedelta, timezone
import re
from contextvars import ContextVar
from time import monotonic
import asyncio
from .calendar_ranges import iso_day, normalize_title

# Original human utterance, scoped to this async turn only; never supplied by the model.
calendar_user_text = ContextVar('calendar_user_text', default=None)
calendar_turn = ContextVar('calendar_turn', default=None)


def _confirmation_key(turn):
    if not turn or not turn.get("conversation_id"):
        return None
    return (turn["conversation_id"], turn.get("user_id"), turn.get("device_id"))


def require_series_delete_confirmation(hass, calendar_id, item, entity_id):
    """Bind the next human reply to the verified parent; no LLM confirmation."""
    turn = calendar_turn.get()
    key = _confirmation_key(turn)
    if key is None or hass is None:
        raise ValueError("A sorozat törléséhez azonos beszélgetésben megerősítés szükséges")
    ensure_calendar_write_allowed("delete")
    title = item.get("summary", "")
    if not normalize_title(title):
        raise ValueError("A sorozat címe hiányzik")
    pending = hass.data.setdefault("nabu_recall_series_confirmation", {})
    now = monotonic()
    for k, value in list(pending.items()):
        if value["expires"] <= now:
            pending.pop(k, None)
    pending[key] = {"expires": now + 120, "entity_id": entity_id,
                    "calendar_id": calendar_id, "parent_id": item["id"],
                    "etag": item["etag"], "summary": title, "uid": item["iCalUID"],
                    "assistant": turn.get("calendar_assistant")}
    prompt = f"Biztosan töröljem a teljes {title} eseménysorozatot? Igen vagy nem?"
    turn["series_confirmation_prompt"] = prompt
    block_calendar_write()
    raise ValueError(prompt)


def take_series_delete_confirmation(hass):
    """Resolve one pending confirmation in the same conversation/device/user."""
    key = _confirmation_key(calendar_turn.get())
    pending = hass.data.get("nabu_recall_series_confirmation", {})
    previous = pending.pop(key, None) if key else None
    if not previous or previous["expires"] <= monotonic():
        return None
    text = normalize_title(calendar_user_text.get() or "").rstrip("!?., ")
    title = normalize_title(previous["summary"])
    if text in ("igen", "igen, torold", "igen torold", "rendben", "megerositem",
                f"megerositem, torold a teljes {title} sorozatot a naptarbol",
                f"megerositem torold a teljes {title} sorozatot a naptarbol"):
        return previous, True
    if text in ("nem", "megsem", "ne torold", "nem, ne torold", "nem ne torold"):
        return previous, False
    # Ask again without changing the original target or extending its deadline.
    pending[key] = previous
    return previous, None


def discard_series_delete_confirmation(hass):
    pending = hass.data.get("nabu_recall_series_confirmation", {})
    pending.pop(_confirmation_key(calendar_turn.get()), None)


def ensure_calendar_write_allowed(operation=None):
    """Keep one logical operation per turn; allow only pre-write corrections."""
    turn = calendar_turn.get()
    if turn is None:
        return
    if turn.get('write_blocked') or turn.get('write_attempted'):
        raise ValueError('Ebben a kérésben további naptárírás nem engedélyezett')
    if operation is not None:
        if turn.setdefault('write_operation', operation) != operation:
            raise ValueError('A kért naptárművelet nem változtatható meg ugyanabban a kérésben')


def block_calendar_write():
    turn = calendar_turn.get()
    if turn is not None:
        turn['write_blocked'] = True


def reserve_calendar_write():
    ensure_calendar_write_allowed()
    turn = calendar_turn.get()
    if turn is not None:
        turn['write_attempted'] = True


def calendar_write_lock(hass, entity_id):
    # Adopted design principle: ha-calendar-actions, per-calendar async lock.
    return hass.data.setdefault('nabu_recall_calendar_locks', {}).setdefault(entity_id, asyncio.Lock())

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


def parse_bound(value, day=None, tz=None):
    """Accept an unambiguous local clock time only with an explicit date.
    
    Reject nonexistent or ambiguous DST wall times instead of guessing.
    Full offset-aware timestamps retain their existing meaning.
    """
    if isinstance(value, str) and re.fullmatch(r'\d{2}:\d{2}(?::\d{2})?', value):
        if day is None or tz is None:
            raise ValueError("Az időponthoz dátum és időzóna szükséges")
        try:
            local = datetime.combine(day, time.fromisoformat(value))
        except ValueError:
            raise ValueError("Érvénytelen időpont") from None
        first = local.replace(tzinfo=tz, fold=0)
        second = local.replace(tzinfo=tz, fold=1)
        if first.utcoffset() != second.utcoffset():
            raise ValueError("Az óraátállítás miatt teljes, időzónás időpont szükséges")
        return first
    if not isinstance(value, str):
        raise ValueError("ISO dátum vagy időpont szükséges")
    if len(value) == 10:
        return iso_day(value)
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("Érvénytelen dátum vagy időpont") from None
    if dt.tzinfo is None:
        raise ValueError("Időzóna szükséges")
    return dt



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


def event_identity(event):
    return (event.uid, event.recurrence_id, event.summary, event.start, event.end, event.rrule)


def find_event_candidates(events, values, now):
    day = iso_day(values["date"])
    title = normalize_title(values["title"])
    if not title:
        raise ValueError("Hiányzó eseménynév")
    uid = values.get("event_uid")
    if "event_uid" in values and (not uid or not uid.strip()):
        raise ValueError("Hiányzó eseményazonosító")
    observed = parse_bound(values["observed_start"], day, now.tzinfo) if "observed_start" in values else None
    return [event for event in events if normalize_title(event.summary) == title
            and (uid is None or uid == event.uid)
            and (observed is None or observed == event.start)
            and (event.start.astimezone(now.tzinfo).date()
                 if isinstance(event.start, datetime) else event.start) == day]


def select_event_candidate(matches, values, now):
    day = iso_day(values["date"])
    if len(matches) > 1 and "original_start" in values:
        requested = parse_bound(values["original_start"], day, now.tzinfo)
        if explicit_original_time(calendar_user_text.get(), requested, now.tzinfo):
            matches = [event for event in matches if event.start == requested]
    elif len(matches) == 1 and "original_start" in values:
        matches = [event for event in matches if event.start == parse_bound(values["original_start"], day, now.tzinfo)]
    if len(matches) != 1:
        raise ValueError("Az esemény nem található vagy nem egyértelmű; pontosíts")
    return matches[0]


async def edit_event(hass, entity, values, now, google=None, expected_identity=None):
    ensure_calendar_write_allowed(values.get('action'))
    scope = values.get('scope', 'single')
    text = normalize_title(calendar_user_text.get() or '')
    series_requested = bool(re.search(r'\b(?:osszes|teljes|egesz(?!\s+nap\w*\b)|minden alkalom|valamennyi)\b', text))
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
        block_calendar_write()
        raise ValueError('Pontosítsd: egy alkalom, ettől az alkalomtól, vagy a teljes sorozat?')
    if scope == 'following' and split_day is not None and iso_day(values["date"]) != split_day:
        raise ValueError('A sorozat kettéválasztásának dátuma eltér a kérésben megadott naptól')
    if scope in ('series', 'following') and google is None:
        raise ValueError('A teljes sorozat kezeléséhez Google Naptár bővítés szükséges')
    day = iso_day(values["date"])
    start = datetime.combine(day, time.min, now.tzinfo)
    end = start + timedelta(days=1)
    events = await entity.async_get_events(hass, start, end)
    event = select_event_candidate(find_event_candidates(events, values, now), values, now)
    if expected_identity is not None and event_identity(event) != expected_identity:
        raise ValueError("Az esemény időközben megváltozott; kérdezd le újra")
    if not event.uid or not event.uid.strip():
        raise ValueError("Az eseménynek nincs használható azonosítója")
    if event.rrule and not event.recurrence_id:
        raise ValueError("Ismétlődő sorozat módosítása vagy törlése nem támogatott")
    if values["action"] == "delete":
        if any(k in values for k in ("new_title", "new_start", "new_end", "new_location", "new_rrule", "convert_to_timed")):
            raise ValueError("Törléshez nem adható új érték")
        if google is not None and (event.recurrence_id or scope in ("series", "following")):
            from .google_calendar import patch_google_event
            return await patch_google_event(hass, google, event, values, event.start, event.end, event.summary, now)
        if event.recurrence_id:
            raise ValueError("Ismétlődő alkalom törléséhez Google Naptár bővítés szükséges")
        reserve_calendar_write()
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
    new_start = parse_bound(values["new_start"], day, now.tzinfo) if "new_start" in values else event.start
    conversion = not isinstance(event.start, datetime) and isinstance(new_start, datetime)
    if "convert_to_timed" in values and (values["convert_to_timed"] is not True or not conversion):
        raise ValueError("Érvénytelen egész napos átalakítás")
    if conversion:
        # Only convert a named, one-day, non-recurring Google event in place.
        local = new_start.astimezone(now.tzinfo)
        name = normalize_title(event.summary)
        clocks = re.findall(r"(?<![\d:])(\d{1,2})(?::(\d{2})\b|\s*ora(?:ra|kor)\b|-(?:ra|re)\b)", text)
        grounded = bool(values.get("calendar") and (values.get("event_uid") or values.get("observed_start"))
                        and values.get("convert_to_timed") is True)
        supported = (google is not None and scope == "single" and not event.rrule and not event.recurrence_id
                     and event.end == event.start + timedelta(days=1) and local.date() == event.start
                     and local > now and not local.second and not local.microsecond
                     and not any(k in values for k in ("new_title", "new_location", "new_rrule")))
        if not supported:
            raise ValueError("Csak egyszeri, egynapos Google-esemény alakítható át ugyanazon a napon")
        if not grounded and (not name or not re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text)
                or not re.search(r"\bnem egesz nap\w*", intent_text)
                or [(int(h), int(m or 0)) for h,m in clocks] != [(local.hour,local.minute)]
                or explicit_duration_change(text)):
            raise ValueError("Pontosítsd az egynapos esemény nevét és az új kezdési időpontot.")
        values["new_end"] = (local.astimezone(timezone.utc) + timedelta(minutes=30)).astimezone(now.tzinfo).isoformat()
    elif isinstance(new_start, datetime) != isinstance(event.start, datetime):
        raise ValueError("Az időzített esemény egész napossá alakítása nem támogatott")
    elif "new_start" in values and "new_end" in values and calendar_user_text.get() is not None and not explicit_duration_change(calendar_user_text.get()):
        values.pop("new_end")
    if "new_end" in values:
        new_end = parse_bound(values["new_end"], new_start.astimezone(now.tzinfo).date() if isinstance(new_start, datetime) else new_start, now.tzinfo)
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
    reserve_calendar_write()
    await entity.async_update_event(event.uid, payload, recurrence_id=event.recurrence_id)
    return {"status": "updated", "title": summary, "start": new_start.isoformat(), "end": new_end.isoformat()}
