"""Conservative routing for explicit reminder requests, not general memories."""
import re
from contextvars import ContextVar

reminder_turn = ContextVar("nabu_recall_reminder_turn", default=None)


def native_timer_request(text):
    """Leave direct timer commands, queries and cancellation on the normal HA path."""
    if not isinstance(text, str):
        return False
    return bool(re.search(r"\b(?:időzítő\w*|visszaszámlál\w*|timer\w*)\b", text, re.I))


def timer_control_request(text):
    """Exclude direct timer controls from memory mutations, not timer-related facts."""
    if not native_timer_request(text):
        return False
    if re.search(r"\b(?:emlék\w*|memóriá?\w*|jegyezd\s+meg|emlékezz|mentsd\s+el|tárold\s+el)\b", text, re.I):
        return False
    return bool(re.match(r"^\s*(?:kérlek,?\s+)?(?:indíts\w*|állíts\w*|töröld|törölj|módosíts\w*|változtasd|folytasd|szüneteltesd|mennyi|hány|mutasd|stop)\b", text, re.I))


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
_LIST_QUALIFIER = r"(?:aktív|függőben lévő|várakozó|esedékes|jövőbeli|lezárt|korábbi|lejárt|teljesített|nyugtázott|összes|minden)"
_LIST_OBJECT = rf"(?:az? )?(?:{_LIST_QUALIFIER} )?{_LIST_NOUN}"
_LIST_QUERY = re.compile(
    rf"(?:kérlek,? )?(?:(?:milyen|melyik|melyek|mik|hány) {_LIST_OBJECT}(?: vannak| van| maradtak| maradt| vannak még)?"
    rf"|(?:sorold fel|mutasd meg|listázd|listázd ki|mondd el) {_LIST_OBJECT}"
    rf"|(?:van|vannak) (?:még )?(?:{_LIST_QUALIFIER} )?{_LIST_NOUN}"
    rf"|{_LIST_OBJECT} (?:listája|listázása|előzményei|előzményeit))"
    r"[?!. ]*"
)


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


def reminder_operation(text):
    if not isinstance(text, str) or native_timer_request(text):
        return None
    text = " ".join(text.casefold().strip().split())
    # A missing separator after an imperative must not route to a calendar write.
    text = re.sub(r"^((?:kérlek,? )?emlékeztesd)(?=\w)", r"\1 ", text)
    if re.match(r"^(?:kérlek,? )?(?:emlékeztess|emlékeztesd|szólj(?:[^.!?]{0,80})[ ,]+(?:ha|amikor|mikor|holnap|ma|holnapután))\b", text):
        return "create"
    if _LIST_QUERY.fullmatch(text):
        return "list"
    if re.match(r"^(?:kérlek,? )?(?:töröld|törölj|módosítsd|tedd át)\b", text) and re.search(r"\bemlékeztető\w*\b", text):
        return "delete" if re.match(r"^(?:kérlek,? )?töröl", text) else "update"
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
