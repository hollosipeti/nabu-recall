"""Travel task orchestration using explicit origins, recipient and calendar."""
from datetime import datetime, timezone

from .proactive_people import recipient_ids, common_buffers
from .proactive_calendar import calendar_snapshot, revalidate_calendar
from .proactive_travel import effective_buffers, normalize_travel_trigger, parse_arrival, quote, ROUTE_METADATA, route_point


async def build_travel_trigger(hass, entry, values, context=None):
    """Resolve a trip without writing a task or contacting Waze."""
    if not entry.options.get("proactive_enabled") or not entry.options.get("proactive_waze_enabled"):
        raise ValueError("Proactive and Waze test modes must be enabled")
    recipient = values["recipient"]
    if recipient not in recipient_ids(entry.options):
        raise ValueError("Select a configured individual recipient")
    origin = values.get("origin", "zone.home")
    # Never resolve an arbitrary other person's live location.
    if origin.startswith("person.") and origin != recipient:
        raise ValueError("Live origin must be the recipient")
    if origin.startswith("device_tracker."):
        raise ValueError("Use the configured recipient or explicit origin")
    trigger = {"type": "travel", "origin": origin, "region": values.get("region", "eu")}
    if "calendar_entity" in values:
        if "arrival_at" in values:
            raise ValueError("Choose either calendar or explicit arrival")
        snapshot = await calendar_snapshot(hass, entry, values["calendar_entity"],
                                           values["event_title"], values["event_day"], context)
        trigger.update(snapshot)
        trigger["destination"] = values.get("destination") or snapshot["calendar"]["location"]
    else:
        if "event_title" in values or "event_day" in values:
            raise ValueError("Calendar entity required")
        trigger["arrival_at"] = values["arrival_at"]
        trigger["destination"] = values["destination"]
    for key in ("arrival_buffer", "preparation", *ROUTE_METADATA):
        if key in values:
            trigger[key] = values[key]
    trigger = normalize_travel_trigger(trigger)
    if parse_arrival(trigger["arrival_at"]) <= datetime.now(timezone.utc):
        raise ValueError("Future arrival required")
    return trigger


async def create_travel_task(hass, entry, registry, values, context=None):
    trigger = await build_travel_trigger(hass, entry, values, context)
    return await registry.create(values["message"], trigger, recipient=values["recipient"],
                                 allow_shared_voice=values.get("allow_shared_voice", False),
                                 deliver_enabled=values.get("deliver_enabled", False),
                                 start_conversation=values.get("start_conversation", False))


async def evaluate_travel(hass, entry, task):
    trigger = task["trigger"]
    recipient = task.get("recipient")
    recipients = recipient_ids(entry.options)
    if not entry.options.get("proactive_waze_enabled") or recipient not in recipients:
        return "needs_review", None
    if not await revalidate_calendar(hass, entry, trigger):
        return "needs_review", None
    origin = trigger["origin"]
    if origin.startswith("device_tracker.") or (origin.startswith("person.") and origin != recipient):
        return "needs_review", None
    if origin.startswith("person."):
        state = hass.states.get(origin)
        if state is None or state.state in ("unknown", "unavailable") or not all(
                isinstance(state.attributes.get(k), (int, float)) for k in ("latitude", "longitude")):
            raise RuntimeError("Recipient location unavailable")
    buffer, prep = effective_buffers(trigger, common_buffers(entry.options))
    plan = await quote(hass, route_point(trigger, "origin"), route_point(trigger, "destination"), trigger["arrival_at"],
                       buffer, prep, trigger["region"])
    return ("triggered" if plan["reminder_due"] else "pending"), plan
