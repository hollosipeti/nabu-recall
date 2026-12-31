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
    return (turn.get("entry_id"), turn["conversation_id"], turn.get("user_id"), turn.get("device_id"))


class SeriesConfirmationRequired(ValueError):
    def __init__(self, message, scope):
        super().__init__(message)
        self.scope = scope


def require_series_delete_confirmation(hass, calendar_id, item, entity_id, *, from_day=None):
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
    scope = "following" if from_day else "series"
    target = (f"a „{title}” esemény {from_day.isoformat()}-i és későbbi alkalmait"
              if from_day else f"a teljes {title} eseménysorozatot")
    prompt = f"Biztosan töröljem {target}? Igen vagy nem?"
    pending[key] = {"expires": now + 120, "entity_id": entity_id,
                    "calendar_id": calendar_id, "parent_id": item["id"],
                    "etag": item["etag"], "summary": title, "uid": item["iCalUID"],
                    "assistant": turn.get("calendar_assistant"), "scope": scope,
                    "prompt": prompt, "target": target}
    turn["series_confirmation_prompt"] = prompt
    block_calendar_write()
    raise SeriesConfirmationRequired(prompt, scope)


def take_series_delete_confirmation(hass, decision):
    """Resolve one pending confirmation in the same conversation/device/user."""
    turn = calendar_turn.get()
    if decision not in ("confirm", "cancel", "uncertain") or not turn or turn.get("series_confirmation_prompt"):
        return None
    key = _confirmation_key(turn)
    pending = hass.data.get("nabu_recall_series_confirmation", {})
    previous = pending.pop(key, None) if key else None
    if not previous or previous["expires"] <= monotonic():
        return None
    if decision == "confirm":
        return previous, True
    if decision == "cancel":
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
    if "original_start" in values and len(matches) == 1:
        matches = [event for event in matches if event.start == parse_bound(values["original_start"], day, now.tzinfo)]
    if len(matches) != 1:
        raise ValueError("Az esemény nem található vagy nem egyértelmű; pontosíts")
    return matches[0]


async def edit_event(hass, entity, values, now, google=None, expected_identity=None, *, single_only=False, context=None):
    ensure_calendar_write_allowed(values.get('action'))
    scope = values.get("scope", "single")
    values = dict(values)
    if scope not in ("single", "series", "following"):
        raise ValueError("Érvénytelen naptári hatókör")
    if scope == "following" and not (values.get("calendar")
                                    and (values.get("event_uid") or values.get("observed_start"))):
        raise ValueError("A sorozat kettéválasztásához ellenőrzött alkalomazonosítás szükséges")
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
    if single_only and (event.rrule or event.recurrence_id or scope != "single"):
        raise ValueError("A kártyáról csak egyszeri esemény törölhető")
    if event.rrule and not event.recurrence_id:
        raise ValueError("Ismétlődő sorozat módosítása vagy törlése nem támogatott")
    if values["action"] == "delete":
        if event.recurrence_id and "scope" not in values:
            block_calendar_write()
            raise ValueError("Ismétlődő törléshez add meg a strukturált hatókört")
        if any(k in values for k in ("new_title", "new_start", "new_end", "new_location", "new_rrule",
                                     "event_type", "change_duration", "replace_recurrence")):
            raise ValueError("Törléshez nem adható új érték")
        if google is not None and (single_only or event.recurrence_id or scope in ("series", "following")):
            from .google_calendar import patch_google_event
            result = await patch_google_event(hass, google, event, values, event.start, event.end, event.summary, now)
            return {**result, "verified_write": result.get("status") == "deleted"}
        if event.recurrence_id:
            raise ValueError("Ismétlődő alkalom törléséhez Google Naptár bővítés szükséges")
        if context is not None:
            entity.async_set_context(context)
        reserve_calendar_write()
        await entity.async_delete_event(event.uid, recurrence_id=event.recurrence_id)
        remaining = await entity.async_get_events(hass, start, end)
        return {"status": "deleted", "title": event.summary, "start": event.start.isoformat(),
                "verified_write": all(row.uid != event.uid for row in remaining)}
    if values["action"] != "update":
        raise ValueError("Ismeretlen művelet")
    if values.get("event_type") != "all_day" and not any(
        k in values for k in ("new_title", "new_start", "new_end", "new_location", "new_rrule")
    ):
        raise ValueError("Hiányzik az új érték")
    replace_rule = values.pop("replace_recurrence", False)
    if "new_rrule" in values and not replace_rule:
        values.pop("new_rrule")
    if replace_rule and ("new_rrule" not in values or scope not in ("series", "following") or google is None):
        raise ValueError("Ismétlődési szabály csak sorozatműveletben módosítható")
    new_start = parse_bound(values["new_start"], day, now.tzinfo) if "new_start" in values else event.start
    old_timed = isinstance(event.start, datetime)
    if values.get("event_type") == "all_day" and old_timed and isinstance(new_start, datetime):
        new_start = new_start.astimezone(now.tzinfo).date()
    if scope == "series" and "new_start" in values and not values.get("move_series_date"):
        old_day = event.start.astimezone(now.tzinfo).date() if old_timed else event.start
        requested_day = new_start.astimezone(now.tzinfo).date() if isinstance(new_start, datetime) else new_start
        if requested_day != old_day:
            raise ValueError("A teljes sorozat napja csak külön kért dátummódosítással változhat")
    new_timed = isinstance(new_start, datetime)
    if "event_type" in values and values["event_type"] != ("timed" if new_timed else "all_day"):
        raise ValueError("Az eseménytípus és a dátumformátum eltér")
    if old_timed != new_timed:
        old_day = event.start.astimezone(now.tzinfo).date() if old_timed else event.start
        new_day = new_start.astimezone(now.tzinfo).date() if new_timed else new_start
        old_end_day = event.end.astimezone(now.tzinfo).date() if old_timed else event.end - timedelta(days=1)
        if (scope != "single" or event.rrule or event.recurrence_id
                or old_day != old_end_day or old_day != new_day or new_day < now.date()
                or (new_timed and (new_start <= now or new_start.second or new_start.microsecond))
                or not values.get("event_type") or not values.get("calendar")
                or not (values.get("event_uid") or values.get("observed_start"))
                or any(k in values for k in ("new_title", "new_location", "new_rrule"))):
            raise ValueError("Csak azonosított egyszeri, egynapos esemény alakítható át ugyanazon a napon")
        if "new_end" not in values:
            if new_timed:
                values["new_end"] = (new_start.astimezone(timezone.utc) + timedelta(minutes=30)).isoformat()
            else:
                values["new_end"] = (new_start + timedelta(days=1)).isoformat()
        elif not new_timed:
            bound = parse_bound(values["new_end"], new_day, now.tzinfo)
            end_day = bound.astimezone(now.tzinfo).date() if isinstance(bound, datetime) else bound
            if end_day != new_day + timedelta(days=1):
                raise ValueError("Az átalakítás kizáró végdátuma a következő nap")
            values["new_end"] = end_day.isoformat()
    if (old_timed == new_timed and "new_start" in values and "new_end" in values
            and not values.pop("change_duration", False)):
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
        result = await patch_google_event(hass, google, event, values, new_start, new_end, summary, now)
        return {**result, "verified_write": result.get("status") == "updated"}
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
    updated_day = new_start.astimezone(now.tzinfo).date() if isinstance(new_start, datetime) else new_start
    boundary = datetime.combine(updated_day, time.min, now.tzinfo)
    rows = await entity.async_get_events(hass, boundary, boundary + timedelta(days=1))
    confirmed = [row for row in rows if row.uid == event.uid and row.recurrence_id == event.recurrence_id
                 and row.summary == summary and row.start == new_start and row.end == new_end
                 and ("new_location" not in values
                      or (getattr(row, "location", None) or "") == values["new_location"])]
    return {"status": "updated", "title": summary, "start": new_start.isoformat(),
            "end": new_end.isoformat(), "verified_write": len(confirmed) == 1}
