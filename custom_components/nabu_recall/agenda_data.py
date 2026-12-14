"""Read-only, minimal projection of the proactive registry for Lovelace."""
from datetime import datetime, timezone
from .proactive_store import is_history, closed_at
from .proactive_people import display_name
from .proactive_context import describe_briefing


def agenda_row(hass, task):
    trigger = task["trigger"]
    row = {
        "id": task["id"], "message": task["message"],
        "recipient": task.get("recipient"),
        "recipient_name": display_name(hass, task["recipient"]) if task.get("recipient") else "",
        "status": task["status"], "history": is_history(task),
        "kind": trigger["type"],
        "at": trigger.get("at") or trigger.get("arrival_at"),
    }
    if "briefing" in trigger:
        row["message"] += " – " + describe_briefing(hass, trigger["briefing"])
    if trigger["type"] == "state":
        row["condition"] = f'{display_name(hass, trigger["entity_id"])} → {trigger["to"]}'
    if trigger["type"] == "travel":
        row["destination"] = trigger.get("destination_resolved") or trigger["destination"]
        link = trigger.get("calendar")
        if link:
            row["calendar"] = {key: link[key] for key in ("entity_id", "title", "day")}
        plan = task.get("travel_plan")
        if plan:
            row["plan"] = {key: plan[key] for key in ("travel_minutes", "departure_at", "reminder_at", "estimated_at") if key in plan}
    ended = closed_at(task) if row["history"] else None
    if ended:
        row["closed_at"] = ended.isoformat()
    return row


async def agenda_payload(hass, entry_id=None):
    """Select one loaded enabled registry; never silently combine test and stable entries."""
    registries = hass.data.get("nabu_recall", {}).get("proactive_registries", {})
    entries = {}
    for key in registries:
        entry = hass.config_entries.async_get_entry(key)
        if entry is not None and entry.options.get("proactive_enabled") is True:
            entries[key] = entry
    choices = [{"id": key, "title": entry.title} for key, entry in sorted(entries.items())]
    selected = entry_id if entry_id is not None else (next(iter(entries)) if len(entries) == 1 else None)
    if selected not in entries:
        return {"entries": choices, "entry_id": None, "tasks": [],
                "status": "choose_entry" if entries else "unavailable"}
    tasks = await registries[selected].list_tasks()
    return {"entries": choices, "entry_id": selected, "status": "ok",
            "tasks": [agenda_row(hass, task) for task in tasks],
            "captured_at": datetime.now(timezone.utc).isoformat()}
