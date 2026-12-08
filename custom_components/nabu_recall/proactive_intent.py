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


def travel_request(text):
    return bool(isinstance(text, str) and re.search(
        r"\b(?:waze|menetidő\w*|indulás\w*|(?:el)?induljak|(?:el)?indulnom|(?:el)?indulnia|odaér\w*)\b",
        text, re.I))


def reminder_operation(text):
    if not isinstance(text, str) or native_timer_request(text):
        return None
    text = " ".join(text.casefold().strip().split())
    if re.match(r"^(?:kérlek,? )?(?:emlékeztess|emlékeztesd|szólj(?:[^.!?]{0,80})[ ,]+(?:ha|amikor|mikor|holnap|ma|holnapután))\b", text):
        return "create"
    if re.fullmatch(r"(?:milyen|mik|mik a|sorold fel|mutasd meg) (?:a )?emlékeztető(?:im|ink|k|imet|inket|ket)(?: vannak)?[?!. ]*", text):
        return "list"
    if re.match(r"^(?:kérlek,? )?(?:töröld|törölj|módosítsd|tedd át)\b", text) and re.search(r"\bemlékeztető\w*\b", text):
        return "delete" if re.match(r"^(?:kérlek,? )?töröl", text) else "update"
    return None


from contextlib import contextmanager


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
