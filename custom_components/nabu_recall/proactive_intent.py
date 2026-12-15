"""Conservative routing for explicit reminder requests, not general memories."""
import re
import unicodedata
from contextvars import ContextVar

reminder_turn = ContextVar("nabu_recall_reminder_turn", default=None)


def native_timer_request(text):
    """Leave direct timer commands, queries and cancellation on the normal HA path."""
    if not isinstance(text, str):
        return False
    return bool(re.search(r"\b(?:időzítő\w*|időzítés\w*|visszaszámlál\w*|timer\w*)\b", text, re.I))


def timer_control_request(text):
    """Exclude direct timer controls from memory mutations, not timer-related facts."""
    if not isinstance(text, str):
        return False
    # A bare relative "szólj ... múlva" asks for a local alarm, not a
    # durable reminder. A recipient, message or state condition remains
    # outside this exact, standalone form.
    normalized = " ".join(text.casefold().strip().rstrip("?! .").split())
    if re.fullmatch(rf"{_POLITE}(?:szólj|jelezz|csipogj)\s+{_RELATIVE_CUE}", normalized):
        return True
    if re.fullmatch(rf"{_POLITE}{_RELATIVE_CUE}[ ,]+(?:szólj|jelezz|csipogj)", normalized):
        return True
    if not native_timer_request(text):
        return False
    if re.search(r"\b(?:emlék\w*|memóriá?\w*|jegyezd\s+meg|emlékezz|mentsd\s+el|tárold\s+el)\b", text, re.I):
        return False
    # Do not bypass retrieval for a timer request followed by a separate
    # question or action. A conjunction inside a duration/name is not enough.
    masked = re.sub(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»', " ", text)
    if re.search(r"[.!?;]\s+\S|\b(?:és|illetve|valamint|aztán|majd)\s+(?:mondd|hol|mi|mit|milyen|mikor|mennyi|hány|kapcsold|oltsd|indíts\w*|állíts\w*|töröld|mutasd|jegyezd)\b", masked, re.I):
        return False
    return bool(re.match(r"^\s*(?:kérlek,?\s+)?(?:indíts\w*|állíts\w*|töröld|törölj|módosíts\w*|változtasd|folytasd|szüneteltesd|mennyi|hány|mutasd|kérek|kérnék|stop)\b", text, re.I))


# A bare "érjen" is ambiguous (e.g. "érjen véget", "érjen rá").
# Accept an arrival inflection together with a directional place expression,
# not a deadline or the model's proposed fields alone.
_ARRIVAL_VERB = re.compile(
    r"\b(?:érj(?:ek|en(?:ek)?|ünk|etek|él)?|érn(?:em|ed|ie|ünk|etek|iük)|"
    r"(?:meg|be|haza)?érkez(?:z(?:ek|en(?:ek)?|ünk|etek|él)?|n(?:i|em|ed|ie|ünk|etek|iük)))\b",
    re.I,
)
_ARRIVAL_IDIOM = re.compile(
    r"\bérj(?:ek|en(?:ek)?|ünk|etek|él)?\s+(?:rá|véget|hozzá|utol|össze)\b", re.I
)
_ARRIVAL_PLACE = re.compile(
    r"\b(?:haza|ide|oda|(?:a|az)\s+(?:[\w-]+\s+){0,5}[\w-]{3,}(?:ra|re|ba|be|hoz|hez|höz))\b",
    re.I,
)
# Proper names without an article, such as Budapestre or Szentendrére.
_ARRIVAL_PROPER_PLACE = re.compile(
    r"\b[A-ZÁÉÍÓÖŐÚÜŰ][^\W\d_]{2,}(?:ra|re|ba|be|hoz|hez|höz)\b"
)


def travel_request(text):
    if not isinstance(text, str):
        return False
    # An explicit notification time belongs to the reminder, not to an
    # arrival mentioned inside its message. Keep calculated departure requests.
    normalized = " ".join(text.casefold().split())
    command = reminder_command(normalized)
    if command:
        body = normalized[command.end():]
        message = re.search(r"\bhogy\b", body)
        if message:
            schedule = body[:message.start()]
            if not _TRIGGER_CUE.search(schedule) and (command.group("when") or _TIME_CUE.search(schedule)):
                return False
    if re.search(
        r"\b(?:waze|menetidő\w*|indulás\w*|(?:el)?induljak|(?:el)?indulnom|(?:el)?indulnia|odaér\w*)\b",
        text, re.I):
        return True
    if not _ARRIVAL_VERB.search(text) or _ARRIVAL_IDIOM.search(text):
        return False
    return bool(_ARRIVAL_PLACE.search(text) or _ARRIVAL_PROPER_PLACE.search(text))


# Explicit reminder-list requests only. Keep calendar, timer, memory and
# combined device-control commands on their established routes.
_LIST_NOUN = r"emlékeztető(?:im|ink|k|imet|inket|ket|met|m|t)?"
_LIST_QUALIFIER = r"(?:aktív|függőben lévő|várakozó|esedékes|jövőbeli|lezárt|korábbi|lejárt|teljesített|nyugtázott|összes|minden|indulási|utazási)"
_LIST_OBJECT = rf"(?:az? )?(?:{_LIST_QUALIFIER} ){{0,2}}{_LIST_NOUN}"
_LIST_QUERY = re.compile(
    rf"(?:kérlek,? )?(?:(?:milyen|melyik|melyek|mik|hány) {_LIST_OBJECT}(?: vannak| van| maradtak| maradt| vannak még)?"
    rf"|(?:sorold fel|mutasd meg|listázd|listázd ki|mondd el) {_LIST_OBJECT}"
    rf"|(?:van|vannak) (?:még )?(?:{_LIST_QUALIFIER} ){{0,2}}{_LIST_NOUN}"
    rf"|{_LIST_OBJECT} (?:listája|listázása|előzményei|előzményeit))"
    r"[?!. ]*"
)


def _near_list_noun(a, b):
    """Bounded Damerau edit distance; two edits only on long read-only nouns."""
    limit = 2 if min(len(a), len(b)) >= 12 else 1
    if abs(len(a) - len(b)) > limit:
        return False
    rows = [list(range(len(b) + 1))]
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            cost = min(rows[-1][j] + 1, row[-1] + 1, rows[-1][j-1] + (x != y))
            if i > 1 and j > 1 and x == b[j-2] and a[i-2] == y:
                cost = min(cost, rows[-2][j-2] + 1)
            row.append(cost)
        rows.append(row)
    return rows[-1][-1] <= limit


def _fold_accents(value):
    return "".join(ch for ch in unicodedata.normalize("NFD", value)
                   if unicodedata.category(ch) != "Mn")


def _normalize_list_noun(text):
    """Allow bounded ASR/typing edits only inside an otherwise complete list request."""
    forms = ["emlékeztető" + suffix for suffix in ("", "im", "ink", "k", "imet", "inket", "ket", "met", "m", "t")]
    def fix(match):
        word = match.group()
        if len(word) < 10:
            return word
        if word in forms:
            return word
        candidates = [form for form in forms if _near_list_noun(_fold_accents(word), _fold_accents(form))]
        if len(candidates) == 1:
            return candidates[0]
        # Inflection does not change read scope; accept a shared unambiguous noun.
        return "emlékeztető" if candidates else word
    return re.sub(r"\b\w+\b", fix, text)


def reminder_list_travel(text):
    """An explicit journey qualifier filters the read-only task list."""
    return bool(re.search(r"\b(?:indulási|utazási)\b", (text or "").casefold()))


def reminder_list_scope(text):
    """Classify an explicit list request, never infer an authenticated speaker."""
    normalized = " ".join((text or "").casefold().split())
    if re.search(r"\blejárt\b", normalized):
        return "expired"
    if re.search(r"\b(?:teljesített|nyugtázott)\b", normalized):
        return "acknowledged"
    if re.search(r"\b(?:lezárt|korábbi|előzményei|előzményeit)\b", normalized):
        return "history"
    if re.search(r"\b(?:összes|minden)\b", normalized):
        return "all"
    return "active"


# Routing only: recognize a speech act and its scheduling clause separately.
# These patterns do not validate or compute a deadline. An invalid or ambiguous
# date must still reach the existing reminder validation/clarification path.
_POLITE = r"(?:(?:kérlek|légy szíves|légyszi|tudnál|tudnád|szeretném,?\s+ha|megtennéd,?\s+hogy),?\s+)?"
_DURATION_PART = r"(?:[\w-]+(?:\s+(?:vagy|illetve)\s+[\w-]+)?\s+(?:perc|óra|másodperc|nap|hét)|negyedóra|félóra|másfélóra|háromnegyedóra)"
_RELATIVE_CUE = rf"(?:(?:kb\.?|körülbelül|nagyjából)\s+)?{_DURATION_PART}(?:\s+{_DURATION_PART})?\s+(?:múlva|elteltével|után)"
_DAY_CUE = r"(?:(?:még\s+)?ma|holnap|holnapután|(?:jövő|következő)\s+(?:héten|hétfőn|kedden|szerdán|csütörtökön|pénteken|szombaton|vasárnap)|hétfőn|kedden|szerdán|csütörtökön|pénteken|szombaton|vasárnap)"
_DAYPART = r"(?:hajnalban|reggel|délelőtt|délben|délután|este|éjjel|éjfélkor)"
_HOUR_WORD = r"(?:egy|kettő|két|három|négy|öt|hat|hét|nyolc|kilenc|tíz|tizenegy|tizenkettő|tizenhárom|tizennégy|tizenöt|tizenhat|tizenhét|tizennyolc|tizenkilenc|húsz|huszonegy|huszonkettő|huszonhárom|huszonnégy)"
_CLOCK_CUE = rf"(?:(?:(?:fél|negyed|háromnegyed)\s+)?{_HOUR_WORD}kor|\d{{1,2}}:\d{{2}}(?:-?kor)?|\d{{1,2}}-?kor)"
_DATE_CUE = r"(?:(?:\d{4}\.?\s+)?(?:január|február|március|április|május|június|július|augusztus|szeptember|október|november|december)\s+[\w-]+(?:\.)?)"
_ABSOLUTE_CUE = rf"(?:(?:{_DAY_CUE}|{_DATE_CUE})(?:\s+{_DAYPART})?(?:\s+{_CLOCK_CUE})?|{_DAYPART}(?:\s+{_CLOCK_CUE})?|{_CLOCK_CUE})"
_TEMPORAL_CUE = rf"(?:{_RELATIVE_CUE}|{_ABSOLUTE_CUE}|majd|később|valamikor)"
_EXPLICIT_REMINDER = r"(?:emlékeztesd|emlékeztess|emlékeztetnél|emlékeztetnéd|emlékeztetni|emlékeztetsz|figyelmeztesd|figyelmeztess|figyelmeztetnél|figyelmeztetnéd|figyelmeztetni)"
_NOTIFICATION = r"(?:szólj|szólnál|szólni|szólsz|jelezd|jelezz|jeleznéd|jeleznél|jelezni|értesítsd|értesíts|értesítenéd|értesítenél|értesíteni|tájékoztass|tájékoztasd|mondd meg|mondd el)"
_REMINDER_HEAD = re.compile(
    rf"^{_POLITE}(?:(?P<when>{_TEMPORAL_CUE})[ ,]+{_POLITE})?"
    rf"(?:(?P<explicit>{_EXPLICIT_REMINDER})|(?P<notify>{_NOTIFICATION}))\b"
)
# Embedded reported content is not necessarily the notification schedule.
_CONTENT_START = re.compile(r"\b(?:hogy|hány|mennyi|milyen|melyik|mit|mi|ki)\b")
_TRIGGER_CUE = re.compile(r"\b(?:ha|amikor|amint|mihelyt|mikor)\b")
_TIME_CUE = re.compile(rf"(?<!\w){_TEMPORAL_CUE}(?!\w)")
_TIMER_EXPIRY = re.compile(r"\b(?:lejár\w*|jár le|letelik|telik le|letelt|véget ér|befejeződik)\b")


def reminder_command(text):
    """Recognize the main request, not words quoted inside another command."""
    if not isinstance(text, str) or len(text) > 1600:
        return None
    command = _REMINDER_HEAD.match(text)
    if command:
        verb = command.group("explicit") or command.group("notify")
        if verb in {"emlékeztetni", "emlékeztetsz", "figyelmeztetni", "szólni", "szólsz", "jelezni", "értesíteni"}:
            head = text[:command.start("explicit" if command.group("explicit") else "notify")]
            if not re.search(r"\b(?:tudnál|tudnád|szeretném|megtennéd)\b", head):
                return None
    return command


def _reminder_creation(text):
    command = reminder_command(text)
    if command is None:
        return False
    tail = text[command.end():]
    # Do not let an immediate information request become a future briefing
    # merely because its queried subject is in the future.
    boundary = _CONTENT_START.search(tail)
    # The interrogative clause of an information request may itself contain a
    # date, e.g. 'Mondd meg, mikor indul a vonat holnap'.
    if (command.group("notify") or "").startswith("mondd "):
        when_question = re.search(r"\bmikor\b", tail)
        if when_question and (boundary is None or when_question.start() < boundary.start()):
            boundary = when_question
    scheduling = tail[:boundary.start()] if boundary else tail
    # Keep HA's native timer expiry request, but a timer mentioned as the
    # content of an ordinary reminder does not own its scheduling path.
    if not command.group("when") and native_timer_request(scheduling) and _TIMER_EXPIRY.search(scheduling):
        return False
    if command.group("explicit") or command.group("when"):
        return True
    if _TIME_CUE.search(scheduling):
        return True
    # "Mondd meg, mikor van..." normally asks for an immediate answer.
    return bool(not command.group("notify").startswith("mondd ") and _TRIGGER_CUE.search(scheduling))


def reminder_operation(text):
    if not isinstance(text, str):
        return None
    text = " ".join(text.casefold().strip().split())
    # A missing separator after an imperative must not route to a calendar write.
    text = re.sub(r"^((?:kérlek,? )?emlékeztesd)(?=\w)", r"\1 ", text)
    if timer_control_request(text):
        return None
    if _reminder_creation(text):
        return "create"
    if native_timer_request(text):
        return None
    if _LIST_QUERY.fullmatch(text) or (len(text) <= 160 and _LIST_QUERY.fullmatch(_normalize_list_noun(text))):
        return "list"
    target = re.sub(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»', " ", text)
    # An emlék *about* a reminder is a memory, not a task cancellation.
    if re.search(r"\b(?:memóriából|memóriában|memóriába|emlékeimből|emlékeinkből)\b", target):
        return None
    if re.search(r"\b(?:emléket|emlékeket|emlékemet|emlékeimet|emlékeinket)\s*[.!? ]*$", target):
        return None
    if re.match(r"^(?:kérlek,? )?(?:töröld|törölj|módosítsd|tedd át)\b", target) and re.search(r"\bemlékeztető(?:t|ket|met|imet|inket|det|jét|jüket)\b", target):
        return "delete" if re.match(r"^(?:kérlek,? )?töröl", target) else "update"
    return None


from contextlib import contextmanager

MUTATION_ACK = {
    "create": "A tesztemlékeztetőt elmentettem. Automatikus jelzés még nincs.",
    "update": "A tesztemlékeztetőt módosítottam. Automatikus jelzés még nincs.",
    "delete": "A tesztemlékeztetőt töröltem.",
}


@contextmanager
def reminder_fast_ack(chat):
    """Complete a native HA stream after a verified mutation or prepared proposal.

    HA OpenAI's loop checks unresponded_tool_results after draining the stream.
    Append an ordinary AssistantContent after all actual tool results have been
    published. No cancellation, synthetic tool result or additional write.
    If the stream contract is absent, keep the original upstream loop.
    """
    turn = reminder_turn.get()
    original = getattr(chat, "async_add_delta_content_stream", None)
    if not turn or turn.get("operation") not in MUTATION_ACK or not callable(original):
        yield
        return
    try:
        from homeassistant.components.conversation.chat_log import AssistantContent
    except ImportError:
        yield
        return
    own = chat.__dict__.get("async_add_delta_content_stream")

    async def stream(agent_id, stream):
        last = None
        async for item in original(agent_id, stream):
            last = item
            yield item
        # The native generator has drained every tool call, including parallel
        # results, and notified subscribers. Never hide an error or stop discovery.
        result = getattr(last, "result", None)
        data = getattr(result, "data", None)
        if (reminder_turn.get() is not turn or not turn.get("active")
                or turn.get("question")
                or getattr(last, "role", None) != "tool_result"
                or getattr(last, "tool_name", None) != "nabu_recall__proactive_task"
                or getattr(result, "error", True) is not False
                or not isinstance(data, dict)
                or not chat.content or chat.content[-1] is not last):
            return
        if turn.get("proposal"):
            # This is only a prepared proposal. The outer turn must still
            # install the session-bound confirmation draft; never save here.
            describe = turn.get("describe_proposal")
            if (turn["operation"] != "create" or turn.get("attempted")
                    or turn.get("verified") or data.get("saved") is not False
                    or data.get("confirmation_required") is not True
                    or not callable(describe)):
                return
            try:
                spoken = describe(turn["proposal"])
            except Exception:
                # The optional acceleration must not break normal handling.
                return
            if not isinstance(spoken, str) or not spoken:
                return
        else:
            if (not turn.get("verified") or not turn.get("attempted")
                    or data.get("delivery_enabled") is not False
                    or data.get("status") != ("deleted" if turn["operation"] == "delete" else "pending")
                    or not turn.get("verified_task_id")
                    or data.get("id") != turn["verified_task_id"]):
                return
            spoken = MUTATION_ACK[turn["operation"]]
        answer = AssistantContent(agent_id=agent_id, content=spoken)
        chat.async_add_assistant_content_without_tools(answer)
        turn["fast_ack"] = answer
        yield answer

    chat.async_add_delta_content_stream = stream
    try:
        yield
    finally:
        if own is None:
            del chat.async_add_delta_content_stream
        else:
            chat.async_add_delta_content_stream = own



@contextmanager
def reminder_tool_scope(chat):
    """Build fresh tools for each isolated turn; never reuse cached normal tools."""
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    old_extra = getattr(chat, "extra_system_prompt", None)
    old_system = chat.content[0] if getattr(chat, "content", None) else None
    # Invalidate the cached API, including its previous system prompt.
    chat.llm_api = None

    async def provide(*args, **kwargs):
        chat.llm_api = None
        await original(*args, **kwargs)
        api = chat.llm_api
        if api is None:
            raise RuntimeError("Reminder tool API unavailable")
        before = api.tools
        allowed = {"nabu_recall__proactive_task", "nabu_recall__proactive_entities"}
        after = [tool for tool in before if tool.name in allowed]
        names = [tool.name for tool in after]
        if names.count("nabu_recall__proactive_task") != 1 or len(names) != len(set(names)):
            chat.llm_api = None
            raise RuntimeError("Unique reminder tools unavailable")
        api.tools = after

    chat.async_provide_llm_data = provide
    try:
        with reminder_fast_ack(chat):
            yield
    finally:
        # Never restore unrelated capabilities on an API instance retained by
        # an already-started tool coroutine. The next normal turn builds anew.
        chat.llm_api = None
        if hasattr(chat, "extra_system_prompt"):
            chat.extra_system_prompt = old_extra
        if old_system is not None and chat.content:
            chat.content[0] = old_system
        if own is None:
            del chat.async_provide_llm_data
        else:
            chat.async_provide_llm_data = own
