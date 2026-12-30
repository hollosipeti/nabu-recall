"""Calendar drafts scoped to the current Assist conversation."""
from secrets import token_hex
from time import monotonic

from .calendar_mutation import calendar_turn
from .calendar_ranges import iso_day, normalize_title

_MAX_DRAFTS = 64
_TTL = 300


def draft_key(turn=None):
    turn = calendar_turn.get() if turn is None else turn
    if not turn or not turn.get("conversation_id"):
        return None
    return (turn.get("entry_id"), turn["conversation_id"], turn.get("user_id"), turn.get("device_id"))


def drafts(hass):
    items = hass.data.setdefault("nabu_recall_calendar_drafts", {})
    now = monotonic()
    for key in [key for key, draft in items.items() if draft["expires"] <= now]:
        del items[key]
    return items


def current_draft(hass):
    turn = calendar_turn.get()
    return drafts(hass).get(draft_key()) or (turn or {}).get("unbound_calendar_draft")


def save_draft(hass, draft):
    key = draft_key()
    if key is None:
        turn = calendar_turn.get()
        if turn is None:
            raise ValueError("A függő naptárművelethez Assist-beszélgetés szükséges")
        turn["unbound_calendar_draft"] = draft
        return
    items = drafts(hass)
    if key not in items and len(items) >= _MAX_DRAFTS:
        del items[next(iter(items))]
    items[key] = draft


def bind_draft(hass, turn, conversation_id):
    draft = turn.pop("unbound_calendar_draft", None)
    evidence = turn.pop("unbound_calendar_evidence", None)
    if conversation_id and (draft is not None or evidence is not None):
        turn["conversation_id"] = conversation_id
    if draft is not None and conversation_id:
        save_draft(hass, draft)
    if evidence is not None and conversation_id:
        remember_query(hass, evidence)


def query_evidence(hass):
    items = hass.data.setdefault("nabu_recall_calendar_evidence", {})
    now = monotonic()
    for key in [key for key, evidence in items.items() if evidence["expires"] <= now]:
        del items[key]
    return items


def remember_query(hass, evidence):
    key = draft_key()
    turn = calendar_turn.get()
    if key is None:
        if turn is not None:
            turn["unbound_calendar_evidence"] = evidence
        return
    items = query_evidence(hass)
    if key not in items and len(items) >= _MAX_DRAFTS:
        del items[next(iter(items))]
    items[key] = evidence


def record_query_targets(hass, events, *, complete):
    remember_query(hass, {"events": events[:100], "complete": complete and len(events) <= 100,
                          "expires": monotonic() + _TTL})


def query_target(hass, values):
    """Return one matching event from the current conversation's complete read."""
    if not values.get("title") or not values.get("date"):
        return None
    turn = calendar_turn.get() or {}
    evidence = query_evidence(hass).get(draft_key()) or turn.get("unbound_calendar_evidence")
    if evidence is None or evidence["expires"] <= monotonic() or not evidence["complete"]:
        return None
    title = normalize_title(values["title"])
    match = [event for event in evidence["events"]
             if event["date"] == values["date"] and normalize_title(event["title"]) == title
             and ("calendar" not in values or event["calendar"] == values["calendar"])
             and ("event_uid" not in values or event.get("event_uid") == values["event_uid"])
             and ("observed_start" not in values or event["observed_start"] == values["observed_start"])
             and ("original_start" not in values
                  or event["observed_start"] == values["original_start"]
                  or event["observed_start"][11:16] == values["original_start"])]
    return match[0] if len(match) == 1 else None


def resolve_query_target(hass, values):
    """Complete an identity only from a scoped, recent provider result."""
    if values.get("calendar") and values.get("action") != "move":
        return values
    target = query_target(hass, values)
    return {**values, **{key: target[key] for key in ("calendar", "observed_start", "event_uid")
                        if key in target}} if target else values


def clear_draft(hass):
    turn = calendar_turn.get()
    if turn:
        turn.pop("unbound_calendar_draft", None)
    drafts(hass).pop(draft_key(), None)


def draft_request(hass, values, kind):
    values = dict(values)
    mode = values.pop("mode", "commit")
    identity = values.pop("draft_id", None)
    hold = values.pop("hold", False)
    release_hold = values.pop("release_hold", False)
    old = current_draft(hass)
    if (old and (identity != old["draft_id"] or old["kind"] != kind)) or (identity and not old):
        raise ValueError("A függő naptárművelet azonosítója eltér vagy lejárt")
    if mode == "cancel":
        if not old or values or hold or release_hold:
            raise ValueError("Csak az azonosított naptártervezet vonható vissza")
        clear_draft(hass)
        return mode, None, False, None
    if mode not in ("stage", "commit") or (release_hold and (not old or mode != "commit" or hold)):
        raise ValueError("Érvénytelen tervezetművelet")
    held = (hold or bool(old and old["held"])) and not release_hold
    return mode, values, held, old


def save_or_commit(hass, kind, mode, old, fields, missing, held):
    if mode == "stage" or missing or held:
        draft = {"kind": kind, "draft_id": old["draft_id"] if old else token_hex(8),
                 "fields": fields, "held": held, "expires": old["expires"] if old else monotonic() + _TTL}
        save_draft(hass, draft)
        result = {"status": "pending", "draft_id": draft["draft_id"], "missing": missing, "held": held}
        if fields.get("location"):
            result["location"] = fields["location"]
        return None, result
    return fields, None


def create_plan(hass, values):
    """Merge a structured patch. A pending location or hold cannot silently disappear."""
    kind = "create"
    mode, patch, held, old = draft_request(hass, values, kind)
    if mode == "cancel":
        return None, {"status": "cancelled"}
    values = patch
    omit_location = values.pop("omit_location", False)
    if omit_location and values.get("location", "").strip():
        raise ValueError("A helyszín megadása és elhagyása egymást kizárja")
    merged = dict(old["fields"] if old else {})
    schedule = values.get("schedule")
    if schedule not in (None, "all_day", "timed", "unspecified"):
        raise ValueError("Érvénytelen időzítés")
    if schedule is None and "start_hour" in values:
        schedule = values["schedule"] = "timed"
    if schedule in ("all_day", "unspecified"):
        for name in ("start_hour", "start_minute", "end_hour", "end_minute", "end_date", "duration_minutes"):
            if name in values:
                raise ValueError("A választott időzítéshez nem adható meg óra vagy időtartam")
            merged.pop(name, None)
    if schedule in ("timed", "unspecified"):
        merged.pop("last_day_inclusive", None)
    if "start_hour" in values and "start_minute" not in values:
        merged.pop("start_minute", None)
    if "end_hour" in values and "end_minute" not in values:
        merged.pop("end_minute", None)
    if "start_hour" in values and "end_hour" not in values:
        if "end_hour" in merged and "duration_minutes" not in merged:
            day_offset = ((iso_day(merged["end_date"]) - iso_day(merged["date"])).days
                          if "end_date" in merged and "date" in merged else 0)
            duration = (day_offset * 1440 + 60 * (merged["end_hour"] - merged["start_hour"])
                        + merged.get("end_minute", 0) - merged.get("start_minute", 0))
            if not 1 <= duration <= 1440:
                raise ValueError("A kezdés módosításához erősítsd meg a befejezést")
            merged["duration_minutes"] = duration
        for name in ("end_hour", "end_minute", "end_date"):
            merged.pop(name, None)
    merged.update(values)
    if "location" in merged:
        merged["location"] = merged["location"].strip()
    for field in ("date", "end_date", "last_day_inclusive"):
        if field in merged:
            iso_day(merged[field])
    if "end_hour" in merged and "start_hour" not in merged:
        raise ValueError("A befejezéshez kezdési időpont is szükséges")
    if old and old["fields"].get("location_required"):
        merged["location_required"] = True
    if omit_location:
        merged["location_required"] = False
        merged.pop("location", None)
    missing = [key for key in ("title", "date") if not merged.get(key)]
    if merged.get("schedule") != "all_day" and "start_hour" not in merged:
        missing.append("time")
    if merged.get("location_required") and not merged.get("location"):
        missing.append("location")
    return save_or_commit(hass, kind, mode, old, merged, missing, held)


def edit_plan(hass, values):
    kind = "edit"
    mode, patch, held, old = draft_request(hass, values, kind)
    if mode == "cancel":
        return None, {"status": "cancelled"}
    merged = dict(old["fields"] if old else {})
    if "action" in merged and "action" in patch and patch["action"] != merged["action"]:
        raise ValueError("A függő módosítás művelettípusa nem cserélhető")
    merged.update(patch)
    missing = [key for key in ("action", "title", "date") if not merged.get(key)]
    if "date" in merged:
        iso_day(merged["date"])
    merged = resolve_query_target(hass, merged)
    series_delete = merged.get("action") == "delete" and merged.get("scope") == "series"
    if mode == "stage" or old or series_delete:
        missing.extend(key for key in ("calendar",) if not merged.get(key))
        if not (merged.get("event_uid") or merged.get("observed_start")):
            missing.append("event_identity")
    if merged.get("action") == "move":
        if not merged.get("destination_calendar"):
            missing.append("destination_calendar")
        evidence = query_target(hass, merged) if not merged.get("event_uid") else None
        if "event_identity" not in missing and (not merged.get("calendar") or not merged.get("observed_start")
                or not (merged.get("event_uid") or evidence and evidence.get("observed_end"))):
            missing.append("event_identity")
    if merged.get("action") == "update" and merged.get("event_type") != "all_day" and not any(
        key in merged for key in ("new_title", "new_location", "new_start", "new_end", "new_rrule")
    ):
        missing.append("change")
    if series_delete and not missing and not held:
        # The provider validates the target and opens a confirmation without writing.
        return merged, None
    return save_or_commit(hass, kind, mode, old, merged, missing, held)
