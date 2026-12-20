"""Small, deterministic Hungarian calendar date/window helpers.

No HA imports, no persistence, no guessing missing event times.
"""
from datetime import date, datetime, time, timedelta, timezone
import re

from .calendar_ranges import hungarian_month_day, range_window, normalize_title

WEEKDAYS = {
    "hétfő": 0, "hétfőn": 0, "kedd": 1, "kedden": 1,
    "szerda": 2, "szerdán": 2, "csütörtök": 3, "csütörtökön": 3,
    "péntek": 4, "pénteken": 4, "szombat": 5, "szombaton": 5,
    "vasárnap": 6, "vasárnapon": 6,
}


def creation_day(value, now):
    """Accept an inflected day number only on create, never to identify an edit."""
    match = re.fullmatch(r"(\d{1,2})\s*[-–‑]?\s*(?:an|en|jen|je|ara|ere|jere)", normalize_title(value))
    if not match:
        return value
    day = int(match[1])
    if not 1 <= day <= 31:
        raise ValueError("Melyik napra írjam be?")
    today = now.date()
    for offset in range(3):
        year, month = divmod(today.month - 1 + offset, 12)
        try:
            candidate = today.replace(year=today.year + year, month=month+1, day=day)
        except ValueError:
            continue
        if candidate >= today:
            return candidate.isoformat()
    raise ValueError("Melyik hónapra gondoltál?")


def resolve_day(value: str, now: datetime, hour: int = 0, minute: int = 0) -> date:
    """Resolve a supported calendar date without inferring a missing year."""
    key = value.casefold().strip()
    today = now.date()
    if key == "ma":
        return today
    if key == "holnap":
        return today + timedelta(days=1)
    if key == "holnapután":
        return today + timedelta(days=2)
    if key.startswith("jövő hét "):
        weekday = WEEKDAYS.get(key[len("jövő hét "):])
        if weekday is None:
            raise ValueError("Ismeretlen hétköznap")
        return today + timedelta(days=7 - today.weekday() + weekday)
    if key in WEEKDAYS:
        delta = (WEEKDAYS[key] - today.weekday()) % 7
        candidate = today + timedelta(days=delta)
        if candidate == today and datetime.combine(candidate, time(hour, minute), now.tzinfo) <= now:
            candidate += timedelta(days=7)
        return candidate
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", key):
        return date.fromisoformat(key)
    if re.fullmatch(r"\d{2}-\d{2}", key):
        month, day = (int(part) for part in key.split("-"))
        for year in range(now.year, now.year + 9):
            try:
                candidate = date(year, month, day)
            except ValueError:
                continue
            if datetime.combine(candidate, time(hour, minute), now.tzinfo) > now:
                return candidate
        raise ValueError("Nincs érvényes jövőbeli dátum")
    named = hungarian_month_day(key, now)
    if named is not None:
        return named
    raise ValueError("Ismeretlen dátum; kérj pontosítást")



def _valid_local_time(value: datetime) -> bool:
    """Reject ambiguous or nonexistent local times around DST transitions."""
    if value.utcoffset() != value.replace(fold=1).utcoffset():
        return False
    roundtrip = value.astimezone(timezone.utc).astimezone(value.tzinfo)
    return roundtrip.replace(tzinfo=None) == value.replace(tzinfo=None)


def event_bounds(day: str, hour: int, minute: int, now: datetime,
                 duration: int | None = None, end_hour: int | None = None,
                 end_minute: int | None = None,
                 end_date: str | None = None) -> tuple[datetime, datetime]:
    """Convert request to a validated pair of local datetimes."""
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and (end_minute is None or 0 <= end_minute <= 59)):
        raise ValueError("Érvénytelen időpont")
    if duration is not None and not (1 <= duration <= 1440):
        raise ValueError("Érvénytelen időtartam")
    if end_hour is not None and not 0 <= end_hour <= 23:
        raise ValueError("Érvénytelen befejezési óra")
    resolved = resolve_day(day, now, hour, minute)
    start = datetime.combine(resolved, time(hour, minute), now.tzinfo)
    if not _valid_local_time(start):
        raise ValueError("Nem egyértelmű vagy nem létező helyi időpont")
    if start <= now:
        raise ValueError("A múltba nem hozható létre esemény")
    if end_date is not None and end_hour is None:
        raise ValueError("A befejezési dátumhoz befejezési óra szükséges")
    if end_hour is not None:
        # Explicit date only; never infer overnight from reversed hours.
        from .calendar_ranges import iso_day
        end_day = iso_day(end_date) if end_date is not None else resolved
        # If no ending minute was supplied, an explicit duration can supply it.
        # Never override a deliberately supplied, contradictory minute.
        if end_minute is None and duration is not None:
            implied = (start.astimezone(timezone.utc) + timedelta(minutes=duration)).astimezone(now.tzinfo)
            if implied.date() == end_day and implied.hour == end_hour:
                end_minute = implied.minute
        end = datetime.combine(end_day, time(end_hour, end_minute or 0), now.tzinfo)
        if not _valid_local_time(end):
            raise ValueError("Nem egyértelmű vagy nem létező befejezési időpont")
        if end <= start:
            raise ValueError("A befejezésnek a kezdés után kell lennie")
        if duration is not None and (end.astimezone(timezone.utc) - start.astimezone(timezone.utc)) != timedelta(minutes=duration):
            raise ValueError("A megadott időtartam és a befejezés eltér")
    else:
        end = (start.astimezone(timezone.utc) + timedelta(minutes=duration if duration is not None else 30)).astimezone(now.tzinfo)
    return start, end


def query_window(period: str, now: datetime, day: str | None = None,
                 start_date: str | None = None, end_date: str | None = None) -> tuple[datetime, datetime]:
    """Return half-open range in local HA timezone."""
    midnight = datetime.combine(now.date(), time.min, now.tzinfo)
    if period == "range":
        if day is not None or not start_date or not end_date:
            raise ValueError("Adj meg két ISO dátumot: start_date, end_date (kizáró)")
        return range_window(start_date, end_date, now)
    if start_date is not None or end_date is not None:
        raise ValueError("Egyedi dátumtartományhoz period=range szükséges")
    if day is not None and period not in ("day", "week"):
        raise ValueError("A date csak day vagy week módban használható")
    if period == "day":
        if not day:
            raise ValueError("Hiányzó nap a naptárlekérdezéshez")
        key = day.casefold().strip()
        # A weekday query includes the current day, even after midnight.
        resolved = now.date() if WEEKDAYS.get(key) == now.weekday() else resolve_day(day, now)
        start = datetime.combine(resolved, time.min, now.tzinfo)
        return start, start + timedelta(days=1)
    if period == "today":
        return midnight, midnight + timedelta(days=1)
    if period == "tomorrow":
        start = midnight + timedelta(days=1)
        return start, start + timedelta(days=1)
    if period == "weekend":
        saturday = midnight + timedelta(days=(5 - now.weekday()) if now.weekday() <= 5 else -1)
        return saturday, saturday + timedelta(days=2)
    if period == "week":
        if day:
            key = day.casefold().strip()
            if key == "jövő hét":
                first = midnight + timedelta(days=7 - now.weekday())
            else:
                resolved = now.date() if WEEKDAYS.get(key) == now.weekday() else resolve_day(day, now)
                first = datetime.combine(resolved, time.min, now.tzinfo)
            return first, first + timedelta(days=7)
        return midnight, midnight + timedelta(days=7)
    if period == "next_week":
        first = midnight + timedelta(days=7 - now.weekday())
        return first, first + timedelta(days=7)
    if period == "search":
        return now, now + timedelta(days=365)
    if period in ("next", "upcoming"):
        return now, now + timedelta(days=45)
    raise ValueError("Ismeretlen naptári időszak")


def event_overlaps(event: dict, start: datetime, end: datetime) -> bool:
    """Reject provider spillover; RFC5545 all-day end dates are exclusive."""
    def parse(value):
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=start.tzinfo)
        return parsed
    try:
        first = parse(event["start"])
        last = parse(event["end"])
        return first < end and last > start
    except (ValueError, TypeError, KeyError):
        return False



def present_event(event: dict) -> dict:
    """Make exclusive all-day end dates impossible to misread as event days.

    Calendar integrations use RFC5545 dates: end=2026-11-29 for a single
    all-day event on 2026-11-28. Only pass the inclusive displayed dates to
    the language model; keep timed events unchanged.
    """
    result = {k: event[k] for k in
              ("summary", "location", "description", "status") if k in event}
    start = event.get("start")
    end = event.get("end")
    if isinstance(start, str) and isinstance(end, str):
        try:
            if (len(start) == 10 and len(end) == 10 and
                    date.fromisoformat(start) < date.fromisoformat(end)):
                last_day = date.fromisoformat(end) - timedelta(days=1)
                result["all_day"] = True
                result["date"] = start
                if last_day.isoformat() != start:
                    result["last_day_inclusive"] = last_day.isoformat()
                result["display_time"] = start if last_day.isoformat() == start else f"{start} – {last_day.isoformat()} (inclusive)"
                return result
        except ValueError:
            pass
    result["all_day"] = False
    if start is not None:
        result["start"] = start
    if end is not None:
        result["end"] = end
    if start is not None and end is not None:
        result["display_time"] = f"{start} – {end}"
    return result
