"""Fresh, exact single-event targeting; no destructive fallback."""
from datetime import date, datetime, time, timedelta, timezone
import re
from contextvars import ContextVar
from time import monotonic
import asyncio
from .calendar_ranges import iso_day, normalize_title, MONTHS

# Original human utterance, scoped to this async turn only; never supplied by the model.
calendar_user_text = ContextVar('calendar_user_text', default=None)
calendar_turn = ContextVar('calendar_turn', default=None)


def series_confirmation_reply(text):
    """Only whole, affirmative answers to an already bound delete question."""
    from .proactive_draft import normalize_reply
    return (isinstance(text, str) and "?" not in text
            and normalize_reply(text) in {
                "biztos", "biztosan", "persze", "igen biztos", "igen biztosan",
                "persze hogy igen", "igen", "igen kérlek", "igen köszönöm", "megerősítem",
                "jóváhagyom", "igen jóváhagyom", "igen megerősítem",
                "rendben", "rendben köszönöm", "mehet", "igen mehet", "oké",
            })


def require_series_delete_confirmation(hass, calendar_id, item):
    """Require a bound confirmation, same provider parent and ETag.

    Semantic mode accepts only a previously prepared target in a separately
    verified human reply. Legacy mode keeps the full confirmation phrase.
    Never accept confirmation from an LLM argument.
    """
    turn = calendar_turn.get()
    if not turn or not turn.get('conversation_id') or hass is None:
        raise ValueError('A sorozat törléséhez azonos beszélgetésben megerősítés szükséges')
    ensure_calendar_write_allowed()
    text = normalize_title(calendar_user_text.get() or '')
    title = normalize_title(item.get('summary', ''))
    # Semantic route: a prepared, exact target is carried by HA turn state,
    # never by an LLM-supplied confirmation argument.
    if turn.get("semantic_calendar_action") == "delete":
        expected = (calendar_id, item["id"], item["etag"], title)
        if "series_confirmation_expected" in turn:
            if turn["series_confirmation_expected"] != expected:
                block_calendar_write()
                raise ValueError("A sorozat időközben megváltozott; kérdezd le újra.")
            if turn.get("series_confirmation_expires", 0) <= monotonic():
                block_calendar_write()
                raise ValueError("A megerősítés lejárt.")
            return
        prepared = turn.get("series_confirmation_candidate")
        if not title or not prepared or prepared["values"].get("scope") != "series":
            block_calendar_write()
            raise ValueError("A teljes sorozat törléséhez új, egyértelmű kérés szükséges.")
        turn["series_confirmation_draft"] = {
            **prepared, "expected": expected, "expires": monotonic() + 120,
            "question": f"Biztosan töröljem a teljes {item['summary']} sorozatot a(z) {prepared['calendar_name']} naptárból?",
        }
        block_calendar_write()
        raise ValueError(turn["series_confirmation_draft"]["question"])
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
    block_calendar_write()
    raise ValueError(f'A teljes {item["summary"]} sorozat törléséhez két percen belül mondd: Megerősítem, töröld a teljes {item["summary"]} sorozatot a naptárból!')


# Validate only explicit calendar language here. The AI still interprets
# the request; these are independent pre-write contradiction guards.
_WRITE_HEAD = re.compile(
    r"^(?:(?:kérlek|légy szíves|légyszi|megerősítem),?\s+)*"
    r"(?:(?P<delete>töröld|törölj|távolítsd el)|"
    r"(?P<update>tedd át|helyezd át|nevezd át|módosítsd|javítsd|írd át|változtasd meg)|"
    r"(?P<create>írd be|hozz létre|vedd fel|vegyél fel|rögzítsd|mentsd el))\b", re.I
)
_NEGATED_WRITE = re.compile(
    r"^(?:(?:kérlek|légy szíves|légyszi),?\s+)*(?:ne|mégse|mégsem)\s+"
    r"(?:írd be|írd át|hozd létre|hozz létre|vedd fel|rögzítsd|mentsd el|"
    r"töröld|törölj|távolítsd el|tedd át|helyezd át|nevezd át|módosítsd|javítsd)\b", re.I
)
_RELATIVE_DAY = re.compile(
    r"\b(?P<day>holnapután|holnap|ma)(?:i|ra|re)?\b", re.I
)
_DAYPART = r"(?:délután|este|délelőtt|reggel|hajnalban)"
_NUMBER = r"(?:\d{1,2}|egy|kettő|két|három|négy|öt|hat|hét|nyolc|kilenc|tíz|tizenegy|tizenkettő|tizenkét|tizenhárom|tizennégy|tizenöt|tizenhat|tizenhét|tizennyolc|tizenkilenc|húsz|huszonegy|huszonkettő|huszonkét|huszonhárom|huszonnégy|huszonöt|huszonhat)"
_CLOCK_VALUE = re.compile(
    rf"(?<![\w:])(?:(?P<period>{_DAYPART})\s+)?"
    rf"(?:(?P<hour>\d{{1,2}}):(?P<minute>\d{{2}})(?P<colon_suffix>-?(?:kor|ra|re|tól|től|ig))?"
    rf"|(?:(?P<quarter>háromnegyed|negyed|fél)\s+)?(?P<spoken>{_NUMBER})"
    r"\s*(?P<spoken_suffix>órakor|órára|órától|óráig|kor|ra|re))"
    r"(?![\w:-])", re.I
)
_NUMERIC_ALTERNATIVE = re.compile(
    rf"(?<!\w)(?:{_NUMBER}|\d{{1,2}}:\d{{2}})(?:-?(?:kor|ra|re)|\s+órakor|\s+órára)?"
    rf"\s+vagy\s+(?:{_NUMBER}|\d{{1,2}}:\d{{2}})(?:-?(?:kor|ra|re)|\s+órakor|\s+órára)\b", re.I
)
_MONTH_DATE = re.compile(
    r"(?<!\w)(?:(?P<year>\d{4})\.\s*)?(?P<month>" + "|".join(MONTHS)
    + r")\s+(?P<day>\d{1,2})(?:\s*-\s*(?:án|én|jén|je|ától|étől|tól|től|ig|ra|re)|\.)(?![\w-])", re.I
)


def _clock_mentions(text):
    """Recognize explicitly marked Hungarian clock values, not bare numbers."""
    from .proactive_relative_time import _NUMBERS
    result = []
    for match in _CLOCK_VALUE.finditer(text):
        number = match["hour"] or match["spoken"]
        hour = int(number) if number.isdigit() else _NUMBERS.get(number)
        if hour is None:
            continue
        minute = int(match["minute"] or 0)
        if match["quarter"]:
            if not 1 <= hour <= 24:
                raise ValueError("Érvénytelen negyedórás időpont.")
            minute = {"negyed": 15, "fél": 30, "háromnegyed": 45}[match["quarter"]]
            hour -= 1
        period = match["period"]
        # For an unqualified spoken hour 1–12, both AM and PM remain
        # plausible. This is a contradiction check, not an AM/PM guess.
        if period in ("délután", "este") and hour < 12:
            hour += 12
        if hour > 24 or minute > 59 or (hour == 24 and minute != 0):
            raise ValueError("A megadott időpont érvénytelen.")
        suffix = match["colon_suffix"] or match["spoken_suffix"] or ""
        hours = {hour}
        if not period and match["spoken"] and hour < 12:
            hours.add(hour + 12)
        result.append((hours, minute, suffix))
    return result

_DAY_ALTERNATIVE = re.compile(
    r"\b(?:ma|holnap|holnapután)(?:i|ra|re)?\s+vagy\s+"
    r"(?:ma|holnap|holnapután)(?:i|ra|re)?\b", re.I
)
_ALL_DAY = re.compile(r"\b(?:egész\s+nap(?:ra|os|osan)?|egésznapos)\b", re.I)


def _calendar_words():
    text = calendar_user_text.get()
    if not isinstance(text, str) or not text.strip():
        return ""
    return " ".join(re.sub(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»', " ", text.casefold()).split())


# Reuse the established Hungarian number vocabulary, without interpreting
# a bare number as a duration or occurrence count.
_QUOTED_TEXT = re.compile(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»')
_AMOUNT_WORD = r"(?:[+-]?\d{1,4}(?:[.,]\d{1,2})?|[a-záéíóöőúüű]+)"
_AMOUNT_START = r"(?<![\w.,+−-])"
_DURATION_VALUE = re.compile(
    rf"{_AMOUNT_START}(?P<amount>{_AMOUNT_WORD})\s+(?P<unit>perces|percig|órás)\b"
)
_FRACTION_HOURS = {"negyed": 15, "fél": 30, "háromnegyed": 45, "másfél": 90}
_FRACTION_DURATION = re.compile(r"\b(negyed|fél|háromnegyed|másfél)\s*órás\b")
_BARE_DURATION = re.compile(
    rf"{_AMOUNT_START}(?P<amount>{_AMOUNT_WORD})\s+(?P<unit>perc|óra)\b"
)
_COMPOUND_DURATION = re.compile(
    rf"{_AMOUNT_START}(?P<hours>{_AMOUNT_WORD})\s+óra\s+(?:és\s+)?"
    rf"(?P<minutes>{_AMOUNT_WORD})\s+(?P<unit>perces|percig|perc)\b"
)
_DURATION_ALTERNATIVE = re.compile(
    rf"{_AMOUNT_START}({_AMOUNT_WORD})(?:\s+(?:perces|órás))?\s+vagy\s+"
    rf"({_AMOUNT_WORD})\s+(?:perces|percig|órás)\b"
)


def _number_value(word):
    from .proactive_relative_time import _NUMBERS
    from decimal import Decimal
    if re.fullmatch(r"[+-]?\d{1,4}(?:[.,]\d{1,2})?", word):
        return Decimal(word.replace(",", "."))
    if word in ("nulla", "zéró"):
        return 0
    return _NUMBERS.get(word)


def _duration_constraints(text):
    """Recognize explicitly qualified durations; not dates, clock times or titles."""
    text = _QUOTED_TEXT.sub(" ", (text or "").casefold())
    values = set()
    for match in _DURATION_ALTERNATIVE.finditer(text):
        if all(_number_value(word) is not None for word in match.groups()):
            raise ValueError("Több lehetséges időtartamot adtál meg. Melyiket használjam?")
    def negative_prefix(match):
        return bool(re.search(r"\b(?:mínusz|negatív)\s+$|−\s*$", text[max(0, match.start()-12):match.start()]))

    # Consume a compound duration once; its minute component must not be
    # interpreted as a second, independent duration.
    compound_spans = []
    for match in _COMPOUND_DURATION.finditer(text):
        hours, minutes = _number_value(match["hours"]), _number_value(match["minutes"])
        if hours is None or minutes is None:
            continue
        if match["unit"] == "perc":
            before = text[max(0, match.start()-48):match.start()]
            after = text[match.end():match.end()+48]
            if not (re.search(r"\bidőtartam(?:a|át)?\s+(?:legyen\s+)?$", before)
                    or re.match(r"\s+(?:legyen\s+)?(?:az\s+)?időtartam(?:a)?\b", after)):
                continue
        if negative_prefix(match) or hours < 0 or minutes < 0:
            raise ValueError("Pozitív időtartam szükséges.")
        values.add(hours * 60 + minutes)
        compound_spans.append(match.span())
    if compound_spans:
        masked = list(text)
        for start, end in compound_spans:
            masked[start:end] = " " * (end-start)
        text = "".join(masked)
    for match in _FRACTION_DURATION.finditer(text):
        if negative_prefix(match):
            raise ValueError("Pozitív időtartam szükséges.")
        values.add(_FRACTION_HOURS[match[1]])
    mentions = list(_DURATION_VALUE.finditer(text))
    # Bare 'két óra' is a duration only with an explicit duration phrase.
    for match in _BARE_DURATION.finditer(text):
        before = text[max(0, match.start()-48):match.start()]
        after = text[match.end():match.end()+48]
        if (re.search(r"\bidőtartam(?:a|át)?\s+(?:legyen\s+)?$", before)
                or re.match(r"\s+(?:legyen\s+)?(?:az\s+)?időtartam(?:a)?\b", after)):
            mentions.append(match)
    for match in mentions:
        word, unit = match["amount"], match["unit"]
        if unit in ("óra", "órás") and word in _FRACTION_HOURS:
            values.add(_FRACTION_HOURS[word])
            continue
        value = _number_value(word)
        if value is not None:
            prefix = text[max(0, match.start()-12):match.start()]
            if re.search(r"\b(?:mínusz|negatív)\s+$|−\s*$", prefix):
                value = -value
            values.add(value * (60 if unit in ("óra", "órás") else 1))
    if any(v <= 0 or v != int(v) for v in values):
        raise ValueError("Pozitív, egész percben megadható időtartam szükséges.")
    if len(values) > 1:
        raise ValueError("Ellentmondásos időtartamot adtál meg. Pontosítsd.")
    return next(iter(values)) if values else None


def validate_requested_duration(text, start, end):
    requested = _duration_constraints(text)
    if requested is None:
        return
    if not isinstance(start, datetime) or not isinstance(end, datetime):
        raise ValueError("A megadott időtartamhoz időzített esemény szükséges.")
    actual = end.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    if actual != timedelta(minutes=int(requested)):
        raise ValueError("Az esemény időtartama eltér a kérésben megadottól.")


_WEEKDAY_CODES = dict(zip(
    ("hétfőn", "kedden", "szerdán", "csütörtökön", "pénteken", "szombaton", "vasárnap"),
    ("MO", "TU", "WE", "TH", "FR", "SA", "SU")))
_WEEKDAY = "(?:" + "|".join(_WEEKDAY_CODES) + ")"
_WEEKLY = re.compile(r"\b(?:(?P<interval>két|kettő|három|négy|\d{1,2})\s*)?(?:hetente|hetenként)\b")
_EVERY_OTHER_WEEK = re.compile(r"\bminden második héten\b")
_DAY_SEQUENCE = rf"(?P<days>{_WEEKDAY}(?:(?:\s*,\s*|\s+és\s+){_WEEKDAY})*)\b"
_REPEAT_DAYS = re.compile(rf"\bminden\s+{_DAY_SEQUENCE}")
_AFTER_WEEKLY = re.compile(rf"\s+(?:minden\s+)?{_DAY_SEQUENCE}")
_COUNT = re.compile(rf"{_AMOUNT_START}(?P<count>{_AMOUNT_WORD})\s+alkalommal\b")
_COUNT_ALTERNATIVE = re.compile(rf"{_AMOUNT_START}({_AMOUNT_WORD})\s+vagy\s+({_AMOUNT_WORD})\s+alkalommal\b")


def validate_requested_recurrence(rule, start, text):
    """Check explicit constraints against a structurally validated RRULE.

    Do not use this for existing provider rules or derived split rules:
    the utterance authorizes only the new rule, not rewriting history.
    """
    text = _QUOTED_TEXT.sub(" ", (text or "").casefold())
    parts = dict(part.split("=", 1) for part in rule.split(";"))
    frequencies = set()
    for pattern, freq in ((r"\b(?:naponta|mindennap|minden nap)\b", "DAILY"),
                          (r"\b(?:havonta|minden hónapban)\b", "MONTHLY"),
                          (r"\b(?:évente|minden évben)\b", "YEARLY")):
        if re.search(pattern, text):
            frequencies.add((freq, 1))
    weekly = list(_WEEKLY.finditer(text))
    for match in weekly:
        interval = _number_value(match["interval"]) if match["interval"] else 1
        frequencies.add(("WEEKLY", interval))
    other_weeks = list(_EVERY_OTHER_WEEK.finditer(text))
    if other_weeks:
        frequencies.add(("WEEKLY", 2))
    days = set()
    day_matches = list(_REPEAT_DAYS.finditer(text))
    for match in weekly + other_weeks:
        following = _AFTER_WEEKLY.match(text, match.end())
        if following:
            day_matches.append(following)
    for match in day_matches:
        days.update(_WEEKDAY_CODES[day] for day in re.findall(_WEEKDAY, match["days"]))
    if days and not weekly and not other_weeks:
        frequencies.add(("WEEKLY", 1))
    if len(frequencies) > 1:
        raise ValueError("Ellentmondásos ismétlődési gyakoriság. Pontosítsd.")
    if frequencies:
        freq, interval = next(iter(frequencies))
        if parts["FREQ"] != freq or int(parts.get("INTERVAL", 1)) != interval:
            raise ValueError("Az ismétlődési gyakoriság eltér a kérésben megadottól.")
    if days:
        actual = set(parts.get("BYDAY", ("MO","TU","WE","TH","FR","SA","SU")[start.weekday()]).split(","))
        if days != actual:
            raise ValueError("Az ismétlődési napok eltérnek a kérésben megadottaktól.")
    for match in _COUNT_ALTERNATIVE.finditer(text):
        if all(_number_value(word) is not None for word in match.groups()):
            raise ValueError("Több lehetséges ismétlődési darabszám. Pontosítsd.")
    counts = {_number_value(match["count"]) for match in _COUNT.finditer(text)}
    counts.discard(None)
    if counts and (len(counts) != 1 or next(iter(counts)) <= 0
                   or int(parts.get("COUNT", 0)) != next(iter(counts))):
        raise ValueError("Az ismétlődési darabszám eltér a kérésben megadottól.")


_EVENT_NOUN = r"(?:esemény|találkozó|megbeszélés|program|alkalom|időpont)\w*"
_ORIGINAL_RANGE = re.compile(
    r"(?P<range>(?:\d{1,2}:\d{2}-?(?:tól|től)|" + _NUMBER + r"\s*órától)\s+"
    r"(?:\d{1,2}:\d{2}-?ig|" + _NUMBER + r"\s*óráig))\s+"
    r"(?:tartó|tartott)\b")
_ORIGINAL_DURATION = re.compile(
    rf"(?P<duration>(?:(?:{_AMOUNT_WORD})\s+óra\s+(?:és\s+)?{_AMOUNT_WORD}\s+perces|"
    rf"{_AMOUNT_WORD}\s+(?:perces|órás)|(?:negyed|fél|háromnegyed|másfél|egy|két|három|négy)\s*órás))"
    rf"\s+(?:[\w-]+\s+){{0,3}}{_EVENT_NOUN}\b")


def edit_time_constraints(text):
    """Separate clear original-event descriptors from requested new values.

    Only attributive ranges ('10-től 11-ig tartó') and duration phrases
    attached to the event noun are recognized here. Do not interpret a
    duration introduced by 'legyen' as a selector. Keep all other text for
    the existing destination validator. No inferred changes to event data.
    """
    text = _QUOTED_TEXT.sub(" ", (text or "").casefold())
    original_ranges = []
    original_durations = []
    spans = []
    for match in _ORIGINAL_RANGE.finditer(text):
        clocks = _clock_mentions(match["range"])
        if len(clocks) == 2:
            original_ranges.append(tuple(clocks))
            spans.append(match.span())
    for match in _ORIGINAL_DURATION.finditer(text):
        phrase = match["duration"]
        # A predicative request such as 'legyen két órás ...' is not a
        # description of the old event.
        before = text[max(0, match.start()-48):match.start()]
        if re.search(r"\b(?:legyen|tartson)\s+(?:egy\s+)?$", before):
            continue
        if re.search(r"\b(?:legyen|tartson)\b", match[0][len(phrase):]):
            continue
        phrase = re.sub(r"\b(egy|két|három|négy)órás\b", r"\1 órás", phrase)
        duration = _duration_constraints(phrase)
        if duration is not None:
            original_durations.append(duration)
            spans.append(match.span("duration"))
    masked = list(text)
    for start, end in spans:
        masked[start:end] = " " * (end-start)
    return "".join(masked), original_ranges, original_durations


def event_matches_original_constraints(event, ranges, durations, tz):
    if not ranges and not durations:
        return True
    if not isinstance(event.start, datetime) or not isinstance(event.end, datetime):
        return False
    if any(not clock_matches(start, event.start, tz) or
           not clock_matches(end, event.end, tz) for start, end in ranges):
        return False
    actual = event.end.astimezone(timezone.utc) - event.start.astimezone(timezone.utc)
    return all(actual == timedelta(minutes=int(duration)) for duration in durations)


def validate_calendar_request(operation):
    """Reject clear contradictions before any provider write or lookup."""
    text = _calendar_words()
    if not text:
        return
    from .calendar_guard import calendar_read_question
    from .proactive_relative_time import impossible_schedule
    if _NEGATED_WRITE.match(text) or calendar_read_question(text):
        raise ValueError("A kérés nem engedélyez naptárírást.")
    command = _WRITE_HEAD.match(text)
    if command and command.lastgroup != operation:
        raise ValueError("A naptárművelet eltér a kérésben megadott művelettől.")
    # Range suffixes belong to time values, not event titles. Quotes above
    # have already been masked; reuse the reminder impossibility guard.
    schedule = re.sub(r"(\d{1,2}:\d{2})-?(?:tól|től|ig|ra|re)\b", r"\1", text)
    reason = impossible_schedule(schedule, clarification=True)
    if reason:
        raise ValueError(reason + " Pontosítsd a naptári időpontot.")
    if _NUMERIC_ALTERNATIVE.search(text) or _DAY_ALTERNATIVE.search(text):
        raise ValueError("Több lehetséges időpontot adtál meg. Melyiket használjam?")
    _clock_mentions(text)
    if operation in ("update", "delete"):
        destination, _, _ = edit_time_constraints(text)
        _duration_constraints(destination)
    else:
        _duration_constraints(text)


def validate_calendar_dates(operation, now, start, end=None):
    """Check explicit relative day and colon-clock evidence, without guessing."""
    text = _calendar_words()
    if not text:
        return
    days = {_RELATIVE_DAY_OFFSET[m["day"].casefold()] for m in _RELATIVE_DAY.finditer(text)}
    if operation in ("create", "delete"):
        actual_day = start.astimezone(now.tzinfo).date() if isinstance(start, datetime) else start
        named = list(_MONTH_DATE.finditer(text))
        if len(days) == 1 and not named:
            if actual_day != now.date() + timedelta(days=next(iter(days))):
                raise ValueError("A naptári dátum eltér a kérésben megadott naptól.")
        elif len(named) == 1 and not days:
            match = named[0]
            # An explicitly stated year is fixed; without one only compare
            # month/day. Existing engine chooses the applicable year.
            if (actual_day.month != MONTHS.index(match["month"]) + 1
                    or actual_day.day != int(match["day"])
                    or (match["year"] and actual_day.year != int(match["year"]))):
                raise ValueError("A naptári dátum eltér a kérésben megadott naptól.")
    if operation != "create":
        return
    validate_requested_duration(text, start, end)
    clocks = _clock_mentions(text)
    if _ALL_DAY.search(text) and isinstance(start, datetime):
        raise ValueError("Egész napos eseményt kértél, nem időzítettet.")
    if clocks and not isinstance(start, datetime):
        raise ValueError("Időpontot adtál meg, nem egész napos eseményt.")
    if not clocks or not isinstance(start, datetime):
        return
    def matches(clock, actual):
        hours, minute, _ = clock
        return actual.hour in hours and actual.minute == minute
    if len(clocks) == 1 or (len(clocks) == 2 and clocks[0][2].endswith(("tól", "től"))
                           and clocks[1][2].endswith("ig")):
        local = start.astimezone(now.tzinfo)
        if not matches(clocks[0], local):
            raise ValueError("A kezdési időpont eltér a kérésben megadott időtől.")
        if len(clocks) == 2 and isinstance(end, datetime):
            local_end = end.astimezone(now.tzinfo)
            valid = matches(clocks[1], local_end)
            if 24 in clocks[1][0]:
                valid = local_end.date() == local.date() + timedelta(days=1) and (local_end.hour, local_end.minute) == (0, 0)
            if not valid:
                raise ValueError("A befejezési időpont eltér a kérésben megadott időtől.")


_RELATIVE_DAY_OFFSET = {"ma": 0, "holnap": 1, "holnapután": 2}


def ensure_calendar_write_allowed(operation=None):
    """Keep one logical operation per turn; allow only pre-write corrections."""
    # Independent guard: never turn a reminder into a calendar event,
    # even if routing was disabled or upstream misinterpreted the utterance.
    if operation == "create":
        from .proactive_intent import reminder_operation
        if reminder_operation(calendar_user_text.get()) == "create":
            raise ValueError("Ez emlékeztető kérés, nem naptáresemény létrehozása.")
    turn = calendar_turn.get()
    if operation is not None and turn is not None and 'semantic_calendar_action' in turn:
        if turn['semantic_calendar_action'] != operation:
            raise ValueError('A naptárírás nem egyezik az aktuális szemantikai művelettel.')
    if operation is not None:
        validate_calendar_request(operation)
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

def original_clock_mentions():
    """Only clock values grammatically attached to the original event."""
    text = _calendar_words()
    return [clock for match in _CLOCK_VALUE.finditer(text)
            if re.match(r"\s+(?:kezdődő|kezdődött|kezdődik|kezdődőnek)\b", text[match.end():])
            for clock in _clock_mentions(match[0])]


def clock_matches(clock, start, tz):
    if not isinstance(start, datetime):
        return False
    local = start.astimezone(tz)
    hours, minute, _ = clock
    return local.hour in hours and local.minute == minute


def validate_edit_destination(values, new_start, now):
    """Check narrowly explicit edit fields; do not silently add an edit."""
    text, _, _ = edit_time_constraints(_calendar_words())
    if not text.strip():
        return
    move = bool(re.search(r"\b(?:tedd át|helyezd át|ütemezd át|rakd át|hozd előre|halaszd el)\b", text))
    rename = bool(re.search(r"\b(?:nevezd át|neve legyen|címe legyen)\b", text))
    if rename and not move and ("new_start" in values or "new_end" in values) and not explicit_duration_change(text):
        raise ValueError("Átnevezést kértél, időpontváltoztatást nem.")
    if not move:
        return
    if "new_start" not in values:
        raise ValueError("Hiányzik az új kezdési időpont.")
    # Relative date in destination case (-ra/-re), not the adjective
    # describing the old event. Do not equate 'holnapi' with 'holnapra'.
    days = {_RELATIVE_DAY_OFFSET[m[1]] for m in re.finditer(r"\b(holnapután|holnap|ma)(?:ra|re)\b", text)}
    if len(days) == 1:
        actual = new_start.astimezone(now.tzinfo).date() if isinstance(new_start, datetime) else new_start
        if actual != now.date() + timedelta(days=next(iter(days))):
            raise ValueError("Az új dátum eltér a kérésben megadott naptól.")
    clocks = []
    for match in _CLOCK_VALUE.finditer(text):
        if re.match(r"\s+(?:kezdődő|kezdődött|kezdődik)\b", text[match.end():]):
            continue
        clock = _clock_mentions(match[0])[0]
        if clock[2].endswith(("ra", "re", "kor")):
            clocks.append(clock)
    # A single clear destination time can be validated independently.
    if len(clocks) == 1 and not clock_matches(clocks[0], new_start, now.tzinfo):
        raise ValueError("Az új kezdési időpont eltér a kérésben megadott időtől.")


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
    if not text:
        return False
    text, _, _ = edit_time_constraints(text)
    if _duration_constraints(text) is not None or any(
            clock[2].endswith("ig") for clock in _clock_mentions(text)):
        return True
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
    text = _QUOTED_TEXT.sub(" ", (text or "").casefold())
    if _WEEKLY.search(text) or _EVERY_OTHER_WEEK.search(text):
        return True
    return bool(re.search(r'\b(?:ismetlod\w*|ismetl\w*|naponta|hetente|havonta|evente|mindennap|minden\s+(?:nap\w*|het\w*|honap\w*|ev\w*|hetfo\w*|kedd\w*|szerda\w*|csutortok\w*|pentek\w*|szombat\w*|vasarnap\w*))\b', normalize_title(text or '')))


def recurrence_change_requested(text):
    """A recurring event's name or scope is not a request to change its rule."""
    text = normalize_title(text or '')
    return bool(re.search(
        r'\b(?:ismetlodese\w*|ismetlesi szabaly\w*|ismetlodesi szabaly\w*|gyakorisag\w*|'
        r'naponta|(?:ket|ketto|harom|negy|\d+)\s*(?:hetente|hetenkent)|hetente|hetenkent|minden masodik heten|havonta|evente|mindennap|'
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
    return [event for event in events if normalize_title(event.summary) == title
            and (event.start.astimezone(now.tzinfo).date()
                 if isinstance(event.start, datetime) else event.start) == day]


def select_event_candidate(matches, values, now):
    day = iso_day(values["date"])
    original_clocks = original_clock_mentions()
    _, original_ranges, original_durations = edit_time_constraints(_calendar_words())
    matches = [event for event in matches if event_matches_original_constraints(
        event, original_ranges, original_durations, now.tzinfo)]
    if len(original_clocks) == 1:
        matches = [event for event in matches if clock_matches(original_clocks[0], event.start, now.tzinfo)]
        if "original_start" in values:
            requested = parse_bound(values["original_start"], day, now.tzinfo)
            # If the user gave an ambiguous AM/PM hour, the model's chosen
            # time cannot resolve multiple remaining candidates on its own.
            if len(matches) == 1:
                matches = [event for event in matches if event.start == requested]
    elif len(matches) > 1 and "original_start" in values:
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
        if any(k in values for k in ("new_title", "new_start", "new_end", "new_location", "new_rrule")):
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
    validate_edit_destination(values, new_start, now)
    if isinstance(new_start, datetime) != isinstance(event.start, datetime):
        raise ValueError("Az egész napos és időzített típus közötti átalakítás nem támogatott")
    if "new_start" in values and "new_end" in values and calendar_user_text.get() is not None and not explicit_duration_change(calendar_user_text.get()):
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
    destination_text, _, _ = edit_time_constraints(_calendar_words())
    validate_requested_duration(destination_text, new_start, new_end)
    ending = [clock for clock in _clock_mentions(destination_text) if clock[2].endswith("ig")]
    if len(ending) == 1:
        if 24 in ending[0][0]:
            valid_end = (isinstance(new_start, datetime) and isinstance(new_end, datetime)
                         and new_end.astimezone(now.tzinfo).date() == new_start.astimezone(now.tzinfo).date() + timedelta(days=1)
                         and (new_end.astimezone(now.tzinfo).hour, new_end.astimezone(now.tzinfo).minute) == (0, 0))
        else:
            valid_end = clock_matches(ending[0], new_end, now.tzinfo)
        if not valid_end:
            raise ValueError("Az új befejezési időpont eltér a kérésben megadottól.")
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
