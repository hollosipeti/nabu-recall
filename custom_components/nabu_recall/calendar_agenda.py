"""Conservative local agenda fast path. Unrecognized speech goes to the AI."""
import re
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from .calendar_ranges import MONTHS, hungarian_month_day
from .calendar_logic import query_window
from calendar import monthrange

_PERIODS = {"ma":"today", "mára":"today", "holnap":"tomorrow", "holnapra":"tomorrow",
            "hétvégén":"weekend", "jövő héten":"next_week", "a jövő héten":"next_week"}
_MONTHS = dict(zip(("januárban","februárban","márciusban","áprilisban","májusban","júniusban","júliusban","augusztusban","szeptemberben","októberben","novemberben","decemberben"), range(1,13)))


# Date/calendar qualifiers are not literal title text. If a standalone name
# cannot be separated confidently, let the existing semantic tool path handle
# the whole utterance (including any requested date/window).
_TITLE_CONTEXT = re.compile(
    r"\b(?:naptár\w*|nevű|ma|mai|mára|holnap\w*|tegnap\w*|jövő|múlt|"
    r"hétfő\w*|kedd\w*|szerd\w*|csütörtök\w*|péntek\w*|szombat\w*|vasárnap\w*|"
    + "|".join(month + r"\w*" for month in MONTHS)
    + r")\b|\b\d{4}[.-]\s*\d{1,2}|\b\d{1,2}-(?:án|én|ján|jén|i|ai|ei)\b"
)


def literal_event_title(value):
    """Recognize only simple, unqualified literal names on the fast path."""
    value = value.strip()
    value = re.sub(r"\s+nevű$", "", value).strip()
    # Quoted title is explicit; time words within it are part of the name.
    quoted = re.fullmatch(r'(?:"([^"]+)"|„([^”]+)”)', value)
    if quoted:
        title = next(group for group in quoted.groups() if group is not None).strip()
    else:
        title = value.strip(' "„”')
        if _TITLE_CONTEXT.search(title):
            return None
    if not title or re.search(r"\b(?:következő|összes|minden|egyéb|vagy|és|illetve|milyen|melyik)\b", title):
        return None
    return title


def agenda_args(text, now):
    if not isinstance(text, str):
        return None
    text = " ".join(text.casefold().strip().rstrip("?! .").split())
    # No standalone 'mi lesz holnap': weather, news and other topics can be meant.
    # Require explicit agenda vocabulary or the established 'mi van mára' idiom.
    if text == "mi van mára":
        return {"period":"today"}
    # Standalone named-event queries require the full title-search window.
    named = re.fullmatch(r'mikor (?:lesznek|lesz|van) (?:a |az )?(.+?) esemény(?:ek)?(?: (?:a )?naptár(?:amban|ban))?(?:,? és mi a helyszínük)?', text)
    if named:
        title = literal_event_title(named.group(1))
        if title:
            return {"period":"search", "title":title}
        return None
    exists = re.fullmatch(r'van(?:-e)? (?:még )?(?:a |az )?(.+?) nevű esemény (?:a )?naptár(?:amban|ban)', text)
    if exists:
        title = literal_event_title(exists.group(1))
        if title:
            return {"period":"search", "title":title}
        return None
    # Explicit bounded named-event search, independent of previous turns.
    bounded = re.fullmatch(r'mikor lesznek (?:a |az )?(.+?) események (?:a )?következő (egy|két|kettő|három|négy|[1-9]|1[0-2]) hónapban', text)
    if bounded:
        value, word = bounded.groups()
        title = literal_event_title(value)
        if title:
            count = {"egy":1,"két":2,"kettő":2,"három":3,"négy":4}.get(word)
            if count is None:
                count = int(word)
            first = now.date()
            index = first.month - 1 + count
            year, month = first.year + index // 12, index % 12 + 1
            after = date(year, month, min(first.day, monthrange(year, month)[1]))
            return {"period":"range","start_date":first.isoformat(),
                    "last_day_inclusive":(after-timedelta(days=1)).isoformat(),"title":title}
    # A bare "mi van/lesz a következő N hétben/napban" is an agenda
    # idiom. Keep the match anchored so unrelated questions are not intercepted.
    relative = re.fullmatch(
        r"(?:mi|mik) (?:van|vannak|lesz|lesznek) (?:a )?következő "
        r"(egy|két|kettő|három|négy|öt|hat|hét|nyolc|kilenc|tíz|[1-9][0-9]?) "
        r"(hét(?:ben|re)|nap(?:ban|ra))", text)
    if relative:
        word, unit = relative.groups()
        count = {"egy":1,"két":2,"kettő":2,"három":3,"négy":4,
                 "öt":5,"hat":6,"hét":7,"nyolc":8,"kilenc":9,"tíz":10}.get(word)
        if count is None:
            count = int(word)
        days = count * (7 if unit.startswith("hét") else 1)
        if days <= 366:
            first = now.date()
            return {"period":"range","start_date":first.isoformat(),
                    "last_day_inclusive":(first+timedelta(days=days-1)).isoformat()}

    if re.fullmatch(r"van (?:valami|esemény|program) (?:a )?naptár(?:amban|ban) mára", text):
        return {"period":"today"}
    m = re.fullmatch(r"(?:mi(?:lyen)? (?:program(?:jaim|jaink|jaid|jaitok|jaik|om|unk|od|ok)?|esemény(?:eim|eink|eid|eitek|eik|em|ünk|ed|ek)?) (?:van|vannak|lesz|lesznek)|(?:mi|mik) (?:van|vannak|lesz|lesznek)(?: beírva)? (?:a )?naptár(?:amban|ban|ba)) (.+)", text)
    if not m:
        m = re.fullmatch(r"(?:mi|mik) (?:van|vannak|lesz|lesznek) (.+) (?:a )?naptár(?:amban|ban|ba)", text)
    if not m:
        m = re.fullmatch(r"(?:a )?(jövő (?:héten|hétre|7-en|7-re)) (?:mi|mik) (?:van|vannak|lesz|lesznek)(?: beírva)? (?:a )?naptár(?:amban|ban|ba)", text)
    if not m:
        return None
    value = m.group(1)
    value = {"jövő 7-en":"jövő héten", "jövő 7-re":"jövő héten", "jövő hétre":"jövő héten"}.get(value,value)
    weeks = re.fullmatch(r"(?:a )?következő (?:(egy|két|három|négy|[1-9]|[1-4][0-9]|5[0-2]) )?hét(?:ben|re)", value)
    if weeks:
        word = weeks.group(1) or "egy"
        count = {"egy":1,"két":2,"három":3,"négy":4}.get(word)
        if count is None:
            count = int(word)
        first = now.date()
        return {"period":"range","start_date":first.isoformat(),"last_day_inclusive":(first+timedelta(days=7*count-1)).isoformat()}
    # A range contains both named endpoints; the inclusive last day is retained.
    # Reject reversed endpoints in the same month rather than silently adding a year.
    span = re.fullmatch(r"(.+? \d{1,2})-(?:tól|től|ától|étől|jától|jétől) (.+? \d{1,2})-ig", value)
    if span:
        try:
            first = hungarian_month_day(span.group(1), now)
            last = hungarian_month_day(span.group(2), now)
            if first is not None and last is not None:
                if last < first and first.month > last.month and not re.match(r"\d{4}", span.group(2)):
                    last = last.replace(year=first.year + 1)
                if first <= last and (last-first).days <= 366:
                    return {"period":"range", "start_date":first.isoformat(), "last_day_inclusive":last.isoformat()}
        except ValueError:
            return None
        return None
    short = re.fullmatch(r"(\d{1,2})-(?:án|én|ára|ére|ján|jén|jára|jére)", value)
    if short:
        day = int(short.group(1))
        if 1 <= day <= 31:
            for i in range(13):
                index = now.month - 1 + i
                year, month = now.year + index // 12, index % 12 + 1
                if day <= monthrange(year, month)[1]:
                    candidate = date(year, month, day)
                    if candidate >= now.date():
                        return {"period":"day", "date":candidate.isoformat()}
        return None
    try:
        concrete = hungarian_month_day(value, now)
    except ValueError:
        concrete = None
    if concrete is not None:
        return {"period":"day","date":concrete.isoformat()}
    if value in _PERIODS:
        return {"period":_PERIODS[value]}
    month_value = re.fullmatch(r"(?:(\d{4})[.]?\s+)?(" + "|".join(_MONTHS) + r")", value)
    if month_value:
        explicit_year, month_word = month_value.groups()
        month = _MONTHS[month_word]
        year = int(explicit_year) if explicit_year else now.year + int(month < now.month)
        if not 1 <= year <= 9998:
            return None
        first = date(year,month,1)
        after = date(year + int(month == 12), month % 12 + 1, 1)
        return {"period":"range","start_date":first.isoformat(),"last_day_inclusive":(after-timedelta(days=1)).isoformat()}
    return None


def day_label(value):
    d = date.fromisoformat(value)
    return f"{d.year}. {MONTHS[d.month-1]} {d.day}."


def format_agenda(data, tz, include_location=False):
    lines = []
    for event in data["events"]:
        title = event["summary"]
        if event["all_day"]:
            first = day_label(event["date"])
            last = event.get("last_day_inclusive")
            when = first + (" – " + day_label(last) if last else "")
        else:
            start = datetime.fromisoformat(event["start"]).astimezone(tz)
            end = datetime.fromisoformat(event["end"]).astimezone(tz)
            when = f"{day_label(start.date().isoformat())} {start:%H:%M} – "
            if end.date() != start.date():
                when += day_label(end.date().isoformat()) + " "
            when += f"{end:%H:%M}"
        location = event.get("location")
        where = f" Helyszín: {location}." if include_location and location else (" A helyszín nincs megadva." if include_location else "")
        lines.append(f"{when}: {title}.{where}")
    if data.get("calendars_failed"):
        lines.append("Nem minden naptár volt elérhető, ezért a lista hiányos lehet.")
    if data.get("period") == "search":
        lines.insert(0, f"A következő 365 napban {len(data['events'])} találat van.")
    return " ".join(lines) if lines else "A lekérdezett időszakban nincs esemény."


def agenda_result_matches(args, data, now, calendar_ids):
    """Check the local plan against actual tool result, not an AI paraphrase."""
    if not isinstance(data, dict) or data.get("period") != args["period"]:
        return False
    if data.get("title_filter") != args.get("title"):
        return False
    if set(data.get("calendars_queried", [])) | set(data.get("calendars_failed", [])) != set(calendar_ids):
        return False
    if not data.get("calendars_queried") or not isinstance(data.get("events"), list):
        return False
    if data.get("event_count") != len(data["events"]):
        return False
    try:
        actual_start = datetime.fromisoformat(data["range_start"])
        actual_end = datetime.fromisoformat(data["range_end"])
        if actual_start.tzinfo is None or actual_end.tzinfo is None:
            return False
        last = args.get("last_day_inclusive")
        exclusive = (date.fromisoformat(last) + timedelta(days=1)).isoformat() if last else None
        # Search is anchored to the query's clock tick, within a small interval
        # of the caller's current time. Calendar-day ranges must match exactly.
        if args["period"] == "search":
            if abs((actual_start - now).total_seconds()) > 5:
                return False
            now = actual_start.astimezone(now.tzinfo)
        expected = query_window(args["period"], now, args.get("date"), args.get("start_date"), exclusive)
        return (actual_start, actual_end) == expected
    except (KeyError, ValueError, TypeError, OverflowError):
        return False


async def direct_agenda(hass, entry, user_input):
    from homeassistant.util import dt as dt_util
    from .llm import QueryCalendarTool, available_calendars
    now = dt_util.now()
    args = agenda_args(user_input.text, now)
    if args is None:
        return None
    default = entry.options.get("calendar_entity", entry.data.get("calendar_entity"))
    ctx = SimpleNamespace(assistant="conversation", context=user_input.context)
    try:
        calendars = available_calendars(hass, ctx, default)
        if not calendars:
            return "Nincs elérhető naptár a lekérdezéshez."
        result = await QueryCalendarTool(default).async_call(hass, SimpleNamespace(tool_args=args), ctx)
        if not result.error and agenda_result_matches(args, result.data, now, calendars):
            return format_agenda(result.data, now.tzinfo, include_location="helyszínük" in user_input.text.casefold())
    except Exception:
        pass
    return "A naptárat most nem sikerült lekérdezni."
