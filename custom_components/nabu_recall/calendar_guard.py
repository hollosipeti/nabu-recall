"""Turn-local calendar verification; no global HA API mutation or replay of writes."""
import re
from contextlib import contextmanager

_QUERY = "nabu_recall__calendar_query"
_NATIVE = "calendar__get_events"
_WRITES = {"nabu_recall__calendar_create", "nabu_recall__calendar_edit"}

def calendar_read_question(text):
    """Recognize explicit calendar questions, not general knowledge or actions."""
    text = " ".join(text.casefold().strip().rstrip("?! .").split())
    if not re.match(r"^(?:és )?(?:mi(?:k|kor|lyen|t)?|meddig|van(?:-e)?|benne van|hány)\b", text):
        return False
    if re.search(r"\b(?:kapcsold|töröld|írd be|mentsd|hozz létre|módosítsd)\b", text):
        return False
    if re.search(r"\b(?:naptár\w*|naptáresemény\w*)\b", text):
        return True
    if re.fullmatch(r"(?:és )?mikor (?:lesznek|lesz|van|kezdődik) .+? esemény(?:ek)?(?: .+)?", text):
        return True
    # Explicit next appointments and calendar occurrences, not arbitrary future facts.
    return bool(re.match(r"^(?:és )?mikor (?:lesz|van|kezdődik) (?:a |az )?következő (?:névnap|születésnap|körmös|fodrász|vízóra[- ]leolvasás|villanyóra[- ]leolvasás)\b", text)
                or re.match(r"^mikor kell leolvasni (?:a |az )?(?:vízórát|villanyórát)\b", text))

def fresh_calendar_result(contents):
    """Only results produced in this turn, not previous assistant claims."""
    return any(getattr(item, "role", None) == "tool_result"
               and getattr(item, "tool_name", None) == _QUERY
               and not getattr(getattr(item, "result", None), "error", True)
               for item in contents)

def has_write(contents):
    return any(getattr(item, "role", None) == "tool_result"
               and getattr(item, "tool_name", None) in _WRITES for item in contents)

def calendar_write_error(contents):
    """Report the actual rejected operation, not a model's claim of success."""
    results = [getattr(item, "result", None) for item in contents
               if getattr(item, "role", None) == "tool_result"
               and getattr(item, "tool_name", None) in _WRITES]
    failed = [r for r in results if getattr(r, "error", False)]
    if not failed:
        return None
    # Only errors before the one verified mutation can be superseded.
    if results and not getattr(results[-1], "error", True):
        return None
    data = getattr(failed[0], "data", {})
    message = data.get("error") if isinstance(data, dict) else None
    message = message if isinstance(message, str) and message else "A naptári művelet nem igazolt."
    if any(not getattr(r, "error", True) for r in results):
        return "Egy naptári művelet sikerült, a további nem. " + message
    return message


# Home Assistant intent tools may be exposed with or without the intent
# namespace. Only native timer operations are allowed in a standalone timer
# turn; a delayed arbitrary command is not a timer.
_TIMER_INTENTS = {
    "HassStartTimer", "HassCancelTimer", "HassCancelAllTimers",
    "HassTimerStatus", "HassPauseTimer", "HassUnpauseTimer",
    "HassIncreaseTimer", "HassDecreaseTimer",
}


def is_timer_tool(name):
    return isinstance(name, str) and name.removeprefix("intent__") in _TIMER_INTENTS


def fresh_timer_result(contents):
    return any(getattr(item, "role", None) == "tool_result"
               and is_timer_tool(getattr(item, "tool_name", None))
               and not getattr(getattr(item, "result", None), "error", True)
               and not _intent_response_error(getattr(getattr(item, "result", None), "data", None))
               for item in contents)


def _intent_response_error(data):
    return isinstance(data, dict) and (data.get("response_type") == "error" or bool(data.get("error")))


@contextmanager
def calendar_tool_scope(chat_log, *, timer_only=False):
    """Filter only the current chat's API object, after HA prepares its tools.
    
    For a standalone native timer, expose only timer intents; otherwise
    retain the normal calendar filtering and all other native tools.

    HA 2026.11 ChatLog is per conversation. Restore the instance method and
    original tool list, even if the upstream request fails.
    """
    if chat_log is None:
        yield calendar_write_error
        return
    original = chat_log.async_provide_llm_data
    own = chat_log.__dict__.get("async_provide_llm_data")
    changed = []
    async def provide(*args, **kwargs):
        await original(*args, **kwargs)
        api = chat_log.llm_api
        if api is not None:
            before = api.tools
            if timer_only:
                after = [tool for tool in before if is_timer_tool(tool.name)]
            elif any(tool.name == _QUERY for tool in before):
                after = [tool for tool in before if tool.name != _NATIVE]
            else:
                after = before
            if len(after) != len(before):
                changed.append((api, before))
                api.tools = after
    chat_log.async_provide_llm_data = provide
    try:
        yield calendar_write_error
    finally:
        for api, before in reversed(changed):
            api.tools = before
        if own is None:
            del chat_log.async_provide_llm_data
        else:
            chat_log.async_provide_llm_data = own

# Scope each semantic timer action to its actual native HA intent. No delayed
# command, calendar tool, or alternative timer mutation is exposed.
SEMANTIC_TIMER_INTENTS = {
    "start": {"HassStartTimer"}, "read": {"HassTimerStatus"},
    "pause": {"HassPauseTimer"}, "resume": {"HassUnpauseTimer"},
    "update": {"HassIncreaseTimer", "HassDecreaseTimer"},
    "cancel": {"HassCancelTimer"},  # No cancel-all in the semantic pilot.
}


def semantic_timer_tool(name, action):
    return isinstance(name, str) and name.removeprefix("intent__") in SEMANTIC_TIMER_INTENTS.get(action, ())


def semantic_timer_result(contents, action):
    return any(getattr(item, "role", None) == "tool_result"
               and semantic_timer_tool(getattr(item, "tool_name", None), action)
               and not getattr(getattr(item, "result", None), "error", True)
               and not _intent_response_error(getattr(getattr(item, "result", None), "data", None))
               for item in contents)


@contextmanager
def semantic_timer_scope(chat, action):
    """Build fresh isolated tools; never restore capabilities to the used API."""
    if chat is None or action not in SEMANTIC_TIMER_INTENTS:
        raise RuntimeError("Timer scope unavailable")
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    old_extra = getattr(chat, "extra_system_prompt", None)
    old_system = chat.content[0] if getattr(chat, "content", None) else None
    chat.llm_api = None

    async def provide(*args, **kwargs):
        chat.llm_api = None
        await original(*args, **kwargs)
        api = chat.llm_api
        if api is None:
            raise RuntimeError("Timer API unavailable")
        api.tools = [tool for tool in api.tools if semantic_timer_tool(tool.name, action)]
        if not api.tools:
            chat.llm_api = None
            raise RuntimeError("Native timer action unavailable")

    chat.async_provide_llm_data = provide
    try:
        yield
    finally:
        chat.llm_api = None
        if hasattr(chat, "extra_system_prompt"):
            chat.extra_system_prompt = old_extra
        if old_system is not None and chat.content:
            chat.content[0] = old_system
        if own is None:
            del chat.async_provide_llm_data
        else:
            chat.async_provide_llm_data = own


_SEMANTIC_CALENDAR_TOOLS = {
    "read": {_QUERY},
    "create": {_QUERY, "nabu_recall__calendar_create"},
    "update": {_QUERY, "nabu_recall__calendar_edit"},
    "delete": {_QUERY, "nabu_recall__calendar_edit"},
}
_CALENDAR_SUCCESS = {
    "create": {"created", "service_call_succeeded"},
    "update": {"updated"},
    "delete": {"deleted"},
}


@contextmanager
def semantic_calendar_scope(chat, action):
    """Expose only the chosen calendar capability, using fresh Assist tools.

    Update and delete share one tool name; calendar_mutation independently
    checks the selected action before any backend write.
    """
    if chat is None or action not in _SEMANTIC_CALENDAR_TOOLS:
        raise RuntimeError("Calendar scope unavailable")
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    old_extra = getattr(chat, "extra_system_prompt", None)
    old_system = chat.content[0] if getattr(chat, "content", None) else None
    chat.llm_api = None

    async def provide(*args, **kwargs):
        chat.llm_api = None
        await original(*args, **kwargs)
        api = chat.llm_api
        if api is None:
            raise RuntimeError("Calendar API unavailable")
        api.tools = [tool for tool in api.tools if tool.name in _SEMANTIC_CALENDAR_TOOLS[action]]
        names = [tool.name for tool in api.tools]
        if set(names) != _SEMANTIC_CALENDAR_TOOLS[action] or len(names) != len(set(names)):
            chat.llm_api = None
            raise RuntimeError("Required calendar tools unavailable")

    chat.async_provide_llm_data = provide
    try:
        yield
    finally:
        chat.llm_api = None
        if hasattr(chat, "extra_system_prompt"):
            chat.extra_system_prompt = old_extra
        if old_system is not None and chat.content:
            chat.content[0] = old_system
        if own is None:
            del chat.async_provide_llm_data
        else:
            chat.async_provide_llm_data = own


def semantic_calendar_result(contents, action):
    """Check actual current-turn tool output, not the upstream speech."""
    if action == "read":
        return not has_write(contents) and fresh_calendar_result(contents)
    if action not in _CALENDAR_SUCCESS:
        return False
    expected_tool = "nabu_recall__calendar_create" if action == "create" else "nabu_recall__calendar_edit"
    writes = [item for item in contents if getattr(item, "role", None) == "tool_result"
              and getattr(item, "tool_name", None) in _WRITES]
    if not writes or calendar_write_error(contents) is not None:
        return False
    successful = [item for item in writes if not getattr(getattr(item, "result", None), "error", True)]
    if len(successful) != 1 or successful[0].tool_name != expected_tool:
        return False
    data = getattr(successful[0].result, "data", None)
    return isinstance(data, dict) and data.get("status") in _CALENDAR_SUCCESS[action] and not data.get("error")


@contextmanager
def semantic_memory_read_scope(chat):
    """For memory-only synthesis, expose no HA, web or external tools."""
    if chat is None:
        raise RuntimeError("Memory read session unavailable")
    original = chat.async_provide_llm_data
    own = chat.__dict__.get("async_provide_llm_data")
    old_extra = getattr(chat, "extra_system_prompt", None)
    old_system = chat.content[0] if getattr(chat, "content", None) else None
    chat.llm_api = None

    async def provide(*args, **kwargs):
        chat.llm_api = None
        await original(*args, **kwargs)
        if chat.llm_api is not None:
            chat.llm_api.tools = []

    chat.async_provide_llm_data = provide
    try:
        yield
    finally:
        chat.llm_api = None
        if hasattr(chat, "extra_system_prompt"):
            chat.extra_system_prompt = old_extra
        if old_system is not None and chat.content:
            chat.content[0] = old_system
        if own is None:
            del chat.async_provide_llm_data
        else:
            chat.async_provide_llm_data = own
