"""Conservative routing for explicit reminder requests, not general memories."""
import re
from contextvars import ContextVar

reminder_turn = ContextVar("nabu_recall_reminder_turn", default=None)


def native_timer_request(text):
    """Leave direct timer commands, queries and cancellation on the normal HA path."""
    if not isinstance(text, str):
        return False
    return bool(re.search(r"\b(?:időzítő\w*|visszaszámlál\w*|timer\w*)\b", text, re.I))


def travel_request(text):
    return bool(isinstance(text, str) and re.search(
        r"\b(?:waze|menetidő\w*|utazás\w*|indulás\w*|elindul\w*|induljak|indulnom|indulnia|odaér\w*|megérkez\w*)\b",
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
    """Keep only the reminder tool on the turn-local API, restore afterwards."""
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    changed = []

    async def provide(*args, **kwargs):
        await original(*args, **kwargs)
        api = chat.llm_api
        if api is None:
            raise RuntimeError("Reminder tool API unavailable")
        before = api.tools
        after = [tool for tool in before if tool.name == "nabu_recall__proactive_task"]
        if not after:
            raise RuntimeError("Reminder tool unavailable")
        changed.append((api, before))
        api.tools = after

    chat.async_provide_llm_data = provide
    try:
        yield
    finally:
        for api, before in reversed(changed):
            api.tools = before
        if own is None:
            del chat.async_provide_llm_data
        else:
            chat.async_provide_llm_data = own
