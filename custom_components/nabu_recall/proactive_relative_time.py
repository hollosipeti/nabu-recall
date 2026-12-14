"""Resolve clear Hungarian relative reminder times once, at request receipt."""
import re
import calendar
from datetime import datetime, timedelta, timezone
from .proactive_intent import reminder_command, _CONTENT_START

_SMALL = ("", "egy", "két", "három", "négy", "öt", "hat", "hét", "nyolc", "kilenc")
_NUMBERS = {word: n for n, word in enumerate(_SMALL) if word}
_NUMBERS.update(kettő=2, tíz=10, húsz=20, száz=100)
for tens, prefix, exact in ((10, "tizen", "tíz"), (20, "huszon", "húsz"),
        (30, "harminc", "harminc"), (40, "negyven", "negyven"),
        (50, "ötven", "ötven"), (60, "hatvan", "hatvan"),
        (70, "hetven", "hetven"), (80, "nyolcvan", "nyolcvan"),
        (90, "kilencven", "kilencven")):
    _NUMBERS[exact] = tens
    for n, word in enumerate(_SMALL):
        if word:
            _NUMBERS[prefix + word] = tens + n
    _NUMBERS[prefix + "kettő"] = tens + 2

_AMOUNT = r"(?:\d{1,4}|[a-záéíóöőúüű]+)"
_DURATION = re.compile(
    rf"(?<![\w+−-])(?<!\d[.,])(?:(?P<quarter>negyedóra|félóra|másfélóra|háromnegyedóra)|"
    rf"(?P<amount>{_AMOUNT})\s+(?P<unit>perc|óra|másodperc|nap))\s+múlva\b",
    re.I,
)
_UNCERTAIN = re.compile(
    r"\b(?:vagy|illetve|esetleg|körülbelül|nagyjából|kb|legalább|legfeljebb|"
    r"nem|mínusz|negatív|helyett|előtt|után|ha|amikor|amennyiben|holnap|holnapután|"
    r"tegnap|majd|minden|naponta|hetente|ismétlődően)\b", re.I
)
_COMMAND = re.compile(r"^(?:kérlek,?\s+)?(?:emlékeztesd|emlékeztess|szólj)\s*", re.I)
_ARRIVAL = re.compile(r"\b(?:érj\w*|érkez\w*|megérkez\w*|odaér\w*)\b", re.I)
_CALENDAR = re.compile(r"\b(?:naptár\w*|esemény\w*)\b", re.I)
_CHANNEL = re.compile(r"\b(?:telefon\w*|mobil\w*|hangasszisztens\w*|hangosan|hangban|hanggal|bemond\w*|válasz\w*|nyugtáz\w*|kérdezz\w*|üzenetben|értesítés\w*|sms\w*|konyhában|emeleten)\b", re.I)


def resolve_relative_time(text, received_at=None, *, travel=False, clarification=False):
    """Return one canonical UTC time, or None; never infer uncertain grammar.

    A time answer is accepted only in the pending time clarification.
    Normal reminder content after 'hogy' is not interpreted as its schedule.
    Travel deadline is accepted in a clause with an arrival verb, not departure.
    """
    if not isinstance(text, str) or not text or len(text) > 1600:
        return None
    text = " ".join(text.casefold().split()).strip(" !?.")
    if any(c in text for c in '"“”„«»') or _UNCERTAIN.search(text):
        return None
    matches = list(_DURATION.finditer(text))
    if len(matches) != 1 or text.count("múlva") != 1:
        return None
    match = matches[0]
    command = reminder_command(text) or _COMMAND.match(text)
    front = bool(command and command.groupdict().get("when"))
    if clarification:
        if text != match[0]:
            return None
    elif not command:
        return None
    else:
        prefix, suffix = text[:match.start()], text[match.end():]
        if re.search(r"[+−-]\s*$", prefix):
            return None
        if front:
            # Only the entire leading duration, not a component of it.
            if travel or command.group("when") != match[0] or match.end() > command.end():
                return None
        elif match.start() < command.end():
            return None
        # Do not parse compound durations or digits/units preceding a duration.
        elif re.search(r"\b(?:óra|perc|másodperc|nap|\d+)\b", prefix[command.end():]):
            return None
        if travel:
            # "Remind in five minutes to arrive by noon" is not a five
            # minute arrival deadline. Do not bind a notification time.
            if re.match(r"^\s*[,;:]?\s*hogy\b", suffix):
                return None
            if _CALENDAR.search(text) or not _ARRIVAL.search(suffix):
                return None
            if re.search(r"\b(?:indulj\w*|indulás\w*)\b", suffix):
                return None
        elif not front and (_CONTENT_START.search(prefix[command.end():]) or re.search(r"[:;]", prefix)
                or re.search(r"\b(?:kor|időpontban)\b|\d{1,2}:\d{2}", suffix)):
            return None
    if match["quarter"]:
        seconds = {"negyedóra": 900, "félóra": 1800, "másfélóra": 5400,
                   "háromnegyedóra": 2700}[match["quarter"]]
    else:
        amount = match["amount"]
        if amount in ("negyed", "fél", "másfél", "háromnegyed") and match["unit"] == "óra":
            seconds = {"negyed": 900, "fél": 1800, "másfél": 5400, "háromnegyed": 2700}[amount]
        else:
            number = int(amount) if amount.isascii() and amount.isdigit() else _NUMBERS.get(amount)
            if number is None:
                return None
            seconds = number * {"másodperc": 1, "perc": 60, "óra": 3600, "nap": 86400}[match["unit"]]
    if not 0 < seconds <= 7 * 86400:
        return None
    now = received_at or datetime.now(timezone.utc)
    if now.tzinfo is None:
        return None
    # Compute elapsed time on the UTC timeline, including DST crossings.
    result = {"field": "arrival_at" if travel else "at",
              "value": (now.astimezone(timezone.utc) + timedelta(seconds=seconds)).isoformat()}
    # A narrowly recognized ordinary request can safely recover from a
    # mistaken clarify call if the exact recipient is independently resolved.
    if not travel and not clarification and not _CHANNEL.search(text):
        if front:
            body = text[command.end():]
            delimiter = re.search(r",\s*hogy\s+\S", body)
            name = body[:delimiter.start()].strip(" ,") if delimiter else ""
            suffix = body[delimiter.start():] if delimiter else ""
        else:
            name = text[command.end():match.start()].strip(" ,")
        if name and len(name) <= 80 and re.match(r"^,\s*hogy\s+\S", suffix):
            result["recipient_text"] = name
    return result


# Reject only explicitly impossible schedule values. This is a validation
# guard, not a second natural-language date resolver. In particular a date
# mentioned in the reminder's message is not its schedule.
_MONTHS = {name: index for index, name in enumerate((
    "január", "február", "március", "április", "május", "június",
    "július", "augusztus", "szeptember", "október", "november", "december"), 1)}
_MONTH_DAY = re.compile(
    r"(?<!\w)(?:(?P<year>\d{4})\.?\s+)?(?P<month>" + "|".join(_MONTHS) + r")\s+"
    r"(?:(?P<day>\d{1,2})(?:\s*-\s*(?:án|én|ja|je)|\.)?|"
    r"(?P<ordinal>huszonkilencedikén|harmincadikán|harmincegyedikén))(?![\w-])"
)
_ORDINAL_DAYS = {"huszonkilencedikén": 29, "harmincadikán": 30, "harmincegyedikén": 31}
_CLOCK = re.compile(r"(?<![\w:])(?P<hour>\d{1,2}):(?P<minute>\d{2})(?:-?kor)?(?![\w:-])")
_NONPOSITIVE = re.compile(
    r"(?<![\w+−-])(?<!\d[.,])(?:(?:mínusz|negatív)\s+(?:\d+(?:[.,]\d+)?|[a-záéíóöőúüű]+)|"
    r"[-−]\s*\d+(?:[.,]\d+)?|0+(?:[.,]0+)?|nulla|zéró)\s+(?:perc|óra|másodperc|nap|hét)\s+múlva\b"
)


def impossible_schedule(text, *, clarification=False):
    """Return a short Hungarian reason for a plainly impossible schedule.

    Only look in the scheduling clause, or a scoped answer to a time/trigger
    question. Do not invent a date when language is ambiguous.
    """
    if not isinstance(text, str) or not text or len(text) > 1600:
        return None
    normalized = " ".join(text.casefold().split())
    # Quotes are message content. Do not validate dates inside them.
    normalized = re.sub(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»', " ", normalized)
    command = reminder_command(normalized)
    if command:
        tail = normalized[command.end():]
        boundary = _CONTENT_START.search(tail)
        scheduling = (command.group("when") or "") + " " + (
            tail[:boundary.start()] if boundary else tail)
    elif clarification:
        scheduling = normalized
    else:
        return None
    for match in _MONTH_DAY.finditer(scheduling):
        month = _MONTHS[match["month"]]
        day = int(match["day"]) if match["day"] else _ORDINAL_DAYS[match["ordinal"]]
        # With no explicit year, February 29 is potentially valid.
        year = int(match["year"]) if match["year"] else 2000
        if not 1 <= year <= 9999 or not 1 <= day <= calendar.monthrange(year, month)[1]:
            return "A megadott dátum nem létezik."
    for match in _CLOCK.finditer(scheduling):
        hour, minute = int(match["hour"]), int(match["minute"])
        if hour > 24 or minute > 59 or (hour == 24 and minute != 0):
            return "A megadott időpont érvénytelen."
    if _NONPOSITIVE.search(scheduling):
        return "Jövőbeli, pozitív időtartam szükséges."
    return None
