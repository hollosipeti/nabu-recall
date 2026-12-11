"""Travel task orchestration using explicit origins, recipient and calendar."""
from datetime import datetime, timedelta, timezone
import math

from .proactive_people import recipient_ids, common_buffers
from .proactive_calendar import calendar_snapshot, revalidate_calendar
from .proactive_travel import effective_buffers, normalize_travel_trigger, parse_arrival, quote, ROUTE_METADATA, route_point


# HA timestamps are freshness proxies, not proof of a new GPS fix.
MAX_LOCATION_AGE = timedelta(minutes=60)
MAX_GPS_ACCURACY = 500


class RecipientLocationError(ValueError):
    """No trustworthy location: never silently substitute home."""


def recipient_position(hass, recipient, now=None):
    """Resolve locally; coordinates never enter the prompt or stored trigger."""
    now = now or datetime.now(timezone.utc)
    state = hass.states.get(recipient)
    if state is None or getattr(state, "state", None) in (None, "unknown", "unavailable"):
        raise RecipientLocationError("A címzett aktuális helyzete nem elérhető.")
    attrs = state.attributes
    # Prefer the source tracker's own timestamp when available. A fresh Person
    # state alone can reflect a different attribute change, not a GPS fix.
    source = attrs.get("source")
    tracker = hass.states.get(source) if isinstance(source, str) and source.startswith("device_tracker.") else None
    if isinstance(source, str) and source.startswith("device_tracker.") and (
            tracker is None or getattr(tracker, "state", None) in (None, "unknown", "unavailable")):
        raise RecipientLocationError("A címzett helyadatforrása nem elérhető.")
    sample = tracker if tracker is not None else state
    stamp = getattr(sample, "last_reported", None) or getattr(sample, "last_updated", None)
    if not isinstance(stamp, datetime) or stamp.tzinfo is None or not timedelta(0) <= now - stamp <= MAX_LOCATION_AGE:
        raise RecipientLocationError("A címzett helyadata nem elég friss.")
    lat, lon = attrs.get("latitude"), attrs.get("longitude")
    # A fresh, positively known home state can resolve the actual configured
    # home zone even when a non-GPS home tracker has no coordinates. This is
    # not a fallback for an absent, unknown or away recipient.
    if lat is None and lon is None and state.state == "home":
        home = hass.states.get("zone.home")
        if home is not None:
            lat, lon = home.attributes.get("latitude"), home.attributes.get("longitude")
    accuracy = attrs.get("gps_accuracy")
    if accuracy is None and tracker is not None:
        accuracy = tracker.attributes.get("gps_accuracy")
    if (type(lat) not in (int, float) or type(lon) not in (int, float)
            or not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180):
        raise RecipientLocationError("A címzett földrajzi koordinátája nem érvényes.")
    if accuracy is not None and (type(accuracy) not in (int, float) or not math.isfinite(accuracy)
                                 or not 0 <= accuracy <= MAX_GPS_ACCURACY):
        raise RecipientLocationError("A címzett helyadata nem elég pontos.")
    return f"{lat},{lon}"


async def preview_travel(hass, entry, recipient, trigger, context=None):
    """One foreground Waze estimate for a near-term explicit live request."""
    if recipient not in recipient_ids(entry.options):
        raise ValueError("A címzett nincs engedélyezve.")
    origin = trigger["origin"]
    if origin.startswith("person."):
        if origin != recipient:
            raise ValueError("Csak a kiválasztott címzett helyzete használható.")
        origin = recipient_position(hass, recipient)
    else:
        origin = route_point(trigger, "origin")
    buffer, prep = effective_buffers(trigger, common_buffers(entry.options))
    return await quote(hass, origin, route_point(trigger, "destination"), trigger["arrival_at"],
                       buffer, prep, trigger["region"], context)


async def build_travel_trigger(hass, entry, values, context=None):
    """Resolve a trip without writing a task or contacting Waze."""
    if not entry.options.get("proactive_enabled") or not entry.options.get("proactive_waze_enabled"):
        raise ValueError("Proactive and Waze test modes must be enabled")
    recipient = values["recipient"]
    if recipient not in recipient_ids(entry.options):
        raise ValueError("Select a configured individual recipient")
    origin = values.get("origin", recipient)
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
    # Re-read the selected recipient position at every scheduled check.
    # An unavailable/stale sample raises; the existing scheduler can retry,
    # never estimates a route from home as a fallback.
    plan = await preview_travel(hass, entry, recipient, trigger)
    return ("triggered" if plan["reminder_due"] else "pending"), plan
