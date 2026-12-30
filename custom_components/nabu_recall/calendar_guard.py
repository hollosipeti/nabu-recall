"""Turn-local calendar verification; no global HA API mutation or replay of writes."""
from datetime import datetime
import re
from contextlib import contextmanager

_QUERY = "nabu_recall__calendar_query"
_NATIVE = "calendar__get_events"
_WRITES = {"nabu_recall__calendar_create", "nabu_recall__calendar_edit"}


def unconfirmed_calendar_reply(result):
    """Render the outcome of an attempted write from backend state only."""
    if not result or result.get("verified_write"):
        return None
    status = result.get("status")
    if status == "confirmation_required":
        return result["message"]
    if status == "cancelled":
        return "Visszavontam a naptártervezetet. A naptár nem változott."
    if status in {"pending", "ready_for_commit"}:
        labels = {"title":"esemény neve", "date":"nap", "time":"kezdési időpont",
                  "location":"helyszín", "calendar":"naptár", "event_identity":"esemény",
                  "action":"művelet", "change":"módosítás", "destination_calendar":"cél naptár"}
        missing = [labels[key] for key in result.get("missing", []) if key in labels]
        location = result.get("location")
        prefix = f"A helyszín: {location}. " if location else ""
        if missing:
            if result.get("held"):
                return prefix + "Nem mentettem a naptárba. Erre várok: " + ", ".join(missing) + "."
            return prefix + "Nem mentettem a naptárba. Mi legyen a következő adat: " + ", ".join(missing) + "?"
        if result.get("held") and not location:
            return "A tervezetet megtartottam. Várom a további adatokat, addig nem mentem a naptárba."
        return prefix + "Még nem mentettem a naptárba. Menthetem?"
    return "A naptár nem igazolta a műveletet. Nem ismételtem meg."


def calendar_receipt_reply(contents, language):
    """Render a verified calendar-only receipt for an ignored title-derived route attempt."""
    if not language or language.split("-", 1)[0].lower() != "hu":
        return None
    results = [item for item in contents if getattr(item, "role", None) == "tool_result"]
    calendar_results = []
    route_receipt = None
    for item in results:
        result = getattr(item, "result", None)
        if result is None or getattr(result, "error", True) or not isinstance(getattr(result, "data", None), dict):
            return None
        data = result.data
        if item.tool_name == "nabu_recall__calendar_create":
            calendar_results.append(data)
        elif item.tool_name == "nabu_recall__agenda" and data.get("status") == "calendar_saved":
            route_receipt = data
        elif item.tool_name != "nabu_recall__agenda" or not {"people", "locations"} <= data.keys():
            return None
    if route_receipt is None or len(calendar_results) != 1:
        return None
    saved = calendar_results[0]
    if (saved.get("verified_write") is not True
            or any(saved.get(key) != route_receipt.get(key) for key in ("calendar", "title", "start", "end", "date"))):
        return None
    try:
        if saved.get("all_day"):
            date = saved["date"]
            end = saved["last_day_inclusive"]
            when = date if date == end else f"{date} és {end} között"
        else:
            start = datetime.fromisoformat(saved["start"])
            end = datetime.fromisoformat(saved["end"])
            when = f"{start:%Y. %m. %d. %H:%M}–{end:%H:%M}" if start.date() == end.date() else (
                f"{start:%Y. %m. %d. %H:%M} – {end:%Y. %m. %d. %H:%M}")
    except (KeyError, TypeError, ValueError):
        return None
    return f"Beírtam a naptárba: „{saved['title']}”, {when}."


def agenda_departure_reply(contents, language):
    """Render a standalone, verified departure without relying on model transcription."""
    if not language or language.split("-", 1)[0].lower() != "hu":
        return None
    reads = [item for item in contents if getattr(item, "role", None) == "tool_result"
             and item.tool_name != "llm__GetDateTime"]
    if len(reads) != 1 or reads[0].tool_name != "nabu_recall__agenda":
        return None
    result = getattr(reads[0], "result", None)
    if result is None or getattr(result, "error", True) or not isinstance(getattr(result, "data", None), dict):
        return None
    data = result.data
    reference = data.get("verified_departure")
    items = data.get("items")
    if not isinstance(reference, str) or not re.fullmatch(r"[a-f0-9]{32}", reference) or not isinstance(items, list):
        return None
    if len(items) != 1 or items[0].get("id") != reference:
        return None
    plan = items[0].get("departure") or {}
    if plan.get("status") != "waze":
        return None
    try:
        departure = datetime.fromisoformat(plan["departure_at"])
    except (KeyError, ValueError, TypeError):
        return None
    return f"A javasolt indulás {departure:%H:%M}."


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


def unverified_calendar_read(contents):
    """Only a selected calendar query can trigger a read failure message."""
    attempted = any(
        (getattr(item, "role", None) == "tool_result" and getattr(item, "tool_name", None) == _QUERY)
        or (getattr(item, "role", None) == "assistant"
            and any(getattr(call, "tool_name", None) == _QUERY
                    for call in getattr(item, "tool_calls", None) or ()))
        for item in contents
    )
    if attempted and not fresh_calendar_result(contents) and not has_write(contents):
        return "A naptárból most nem kaptam ellenőrzött, friss választ."
    return None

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
    if any(not getattr(r, "error", True) and isinstance(getattr(r, "data", None), dict)
           and r.data.get("verified_write") is True for r in results):
        return "Egy naptári művelet sikerült, a további nem. " + message
    return message


@contextmanager
def calendar_tool_scope(chat_log, text=None, turn=None, previous_targets=(), pending_light=None):
    """Filter only the current chat's API object, after HA prepares its tools.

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
            after = [tool for tool in before if tool.name != _NATIVE or not any(
                item.name == _QUERY for item in before)]
            if text is not None:
                from .assist_targets import guarded_tool, VerifiedTarget
                after = [VerifiedTarget(tool, text, turn, previous_targets, pending_light) if guarded_tool(tool) and
                         not isinstance(tool, VerifiedTarget) else tool for tool in after]
            if after != before:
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
