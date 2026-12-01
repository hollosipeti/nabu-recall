"""Conservative local agenda fast path. Unrecognized speech goes to the AI."""
import re
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace
from .calendar_ranges import MONTHS, normalize_title
from .calendar_mutation import following_date
from .calendar_logic import _valid_local_time

_PERIODS = {"ma":"today", "mára":"today", "holnap":"tomorrow", "holnapra":"tomorrow",
            "hétvégén":"weekend", "jövő héten":"next_week", "a jövő héten":"next_week"}
_MONTHS = dict(zip(("januárban","februárban","márciusban","áprilisban","májusban","júniusban","júliusban","augusztusban","szeptemberben","októberben","novemberben","decemberben"), range(1,13)))


def agenda_args(text, now):
    if not isinstance(text, str):
        return None
    text = " ".join(text.casefold().strip().rstrip("?! .").split())
    # No standalone 'mi lesz holnap': weather, news and other topics can be meant.
    # Require explicit agenda vocabulary or the established 'mi van mára' idiom.
    if text == "mi van mára":
        return {"period":"today"}
    # Standalone named-event queries require the full title-search window.
    named = re.fullmatch(r'mikor lesznek (?:a |az )?(.+?) események (?:a )?naptár(?:amban|ban)(?:,? és mi a helyszínük)?', text)
    if named:
        title = named.group(1).strip(' "„”')
        if title and not re.search(r'\b(?:következő|összes|minden|egyéb|vagy|és|illetve|milyen|melyik)\b', title):
            return {"period":"search", "title":title}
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
    m = re.fullmatch(r"(?:mi(?:lyen)? (?:program(?:jaim|om|ok)?|esemény(?:eim|em|ek)?) (?:van|vannak|lesz|lesznek)|(?:mi|mik) (?:van|vannak|lesz|lesznek) (?:a )?naptár(?:amban|ban|ba)) (.+)", text)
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
    if value in _PERIODS:
        return {"period":_PERIODS[value]}
    if value in _MONTHS:
        month = _MONTHS[value]
        year = now.year + int(month < now.month)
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



# A narrow grammar for a complete, explicitly dated, non-destructive edit.
# Do not interpret arbitrary compound commands or infer missing parameters.
_SPLIT_RENAME_MOVE = re.compile(
    r'(?P<day>(?:\d{4}\.?\s+)?(?:' + '|'.join(MONTHS) +
    r')\s+\d{1,2}[- ]?(?:től|tól|étől|ától|jétől|jától))\s*(?:kezdve\s+)?'
    r'nevezd át (?:a |az )?(?P<old>[^,;!?]+?) eseménysorozatot '
    r'(?P<new>[^,;!?]+?),?\s+és tedd át '
    r'(?:(?P<period>délelőtt|délután|reggel|este)\s+)?'
    r'(?P<hour>\d{1,2})(?::(?P<minute>\d{2}))?\s+órára\s+(?:a )?naptár(?:amban|ban)',
    re.IGNORECASE,
)


def direct_edit_args(text, now):
    if not isinstance(text, str) or text.rstrip().endswith('?'):
        return None
    match = _SPLIT_RENAME_MOVE.fullmatch(' '.join(text.strip().rstrip('!. ').split()))
    if match is None:
        return None
    fields = match.groupdict()
    old = fields["old"].strip(' "„”')
    new = fields["new"].strip()
    if new.casefold().endswith(" névre"):
        new = new[:-6].strip(' "„”')
    elif new.endswith(("ra", "re")):
        new = new[:-2].strip(' "„”')
    else:
        return None
    # Avoid interpreting additional instructions as part of a title.
    # Restrict the unquoted fast path to plain names, not arbitrary prose.
    for title in (old, new):
        if (not title or len(title) > 120 or not re.fullmatch(r'[\w -]+', title)
                or re.search(r'\b(?:és|vagy|illetve|de|ne|majd|töröld|módosítsd|kapcsold|ismétlődés)\b', title, re.I)):
            return None
    day = following_date(normalize_title(fields["day"]), now)
    if day is None:
        return None
    hour, minute = int(fields["hour"]), int(fields["minute"] or 0)
    period = (fields["period"] or "").casefold()
    if period in ("délután", "este") and 1 <= hour < 12:
        hour += 12
    if period in ("délelőtt", "reggel") and not 0 <= hour < 12:
        return None
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        return None
    start = datetime.combine(day, time(hour, minute), now.tzinfo)
    if not _valid_local_time(start) or start <= now:
        return None
    return {"action": "update", "scope": "following", "title": old,
            "date": day.isoformat(), "new_title": new, "new_start": start.isoformat()}


async def direct_edit(hass, entry, user_input, now):
    """Reuse the actual edit tool, its permissions, locks and verified result."""
    args = direct_edit_args(user_input.text, now)
    if args is None:
        return None
    # Once recognized, never fall back to another writer after any failure.
    try:
        from .llm import EditCalendarTool
        default = entry.options.get("calendar_entity", entry.data.get("calendar_entity"))
        if not default:
            return "A módosításhoz add meg a naptár nevét."
        args["calendar"] = default
        enabled = entry.options.get("google_calendar_edit", False)
        ctx = SimpleNamespace(assistant="conversation", context=user_input.context)
        result = await EditCalendarTool(default, enabled).async_call(
            hass, SimpleNamespace(tool_args=args), ctx)
        if result.error:
            return result.data.get("error") or "A naptári művelet nem igazolt."
        data = result.data
        if data.get("status") != "updated" or data.get("scope") != "following":
            return "A naptári művelet nem igazolt."
        answer = f"A sorozatot {day_label(args['date'])} napjától {data['title']} néven folytatom, {datetime.fromisoformat(data['start']).astimezone(now.tzinfo):%H:%M} órai kezdéssel."
        if data.get("ha_sync_confirmed") is False:
            answer += " A Google módosítása sikerült, a Home Assistant frissítése még nem igazolt."
        return answer
    except Exception:
        return "A naptári művelet nem igazolt. Ellenőrizd a naptárt, ne ismételd meg automatikusan."



async def direct_agenda(hass, entry, user_input):
    from homeassistant.util import dt as dt_util
    from .llm import QueryCalendarTool, available_calendars
    now = dt_util.now()
    edit = await direct_edit(hass, entry, user_input, now)
    if edit is not None:
        return edit
    args = agenda_args(user_input.text, now)
    if args is None:
        return None
    default = entry.options.get("calendar_entity", entry.data.get("calendar_entity"))
    ctx = SimpleNamespace(assistant="conversation", context=user_input.context)
    if not available_calendars(hass, ctx, default):
        return "Nincs elérhető naptár a lekérdezéshez."
    try:
        result = await QueryCalendarTool(default).async_call(hass, SimpleNamespace(tool_args=args), ctx)
        if not result.error:
            return format_agenda(result.data, now.tzinfo, include_location="helyszínük" in user_input.text.casefold())
    except Exception:
        pass
    return "A naptárat most nem sikerült lekérdezni."
