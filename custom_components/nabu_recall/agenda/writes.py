"""Administrator-only Agenda card writes, using the shared calendar engine."""
from datetime import datetime
import logging
import re
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from .model import AgendaError, ITEM_ID, entity_id, fields, identifier, text, when

_LOGGER = logging.getLogger(__name__)


def supported(hass, overlay, calendar):
    from homeassistant.components.calendar.const import CalendarEntityFeature

    from ..google_calendar import google_target

    try:
        entity, _ = overlay.feed._entity(calendar)
    except AgendaError:
        return None, None, False, False
    features = getattr(entity, "supported_features", None)
    features = features if isinstance(features, int) else 0
    google = google_target(hass, calendar, overlay.google_edit)
    return entity, google, bool(features & CalendarEntityFeature.CREATE_EVENT), bool(
        google or features & CalendarEntityFeature.DELETE_EVENT)


def capabilities(hass, overlay, calendars):
    result = {}
    for calendar in dict.fromkeys(calendars):
        # Write capabilities are optional. A provider can still supply all
        # of its events while its write interface is unavailable.
        try:
            _, _, create, delete = supported(hass, overlay, calendar)
        except (AttributeError, ImportError, KeyError, OSError, RuntimeError, TypeError, ValueError) as exc:
            _LOGGER.warning("Agenda calendar write capabilities unavailable (%s)", type(exc).__name__)
            continue
        if create or delete:
            result[calendar] = {"create": create, "delete": delete}
    return result


def create_fields(args):
    fields(args, ("calendar", "title", "date", "start_time", "end_date", "end_time", "location", "all_day"),
           ("calendar", "title", "date", "all_day"))
    title = text(args["title"])
    start = when(args["date"])
    end = when(args["end_date"]) if "end_date" in args else None
    if isinstance(start, datetime) or isinstance(end, datetime) or type(args["all_day"]) is not bool:
        raise AgendaError("invalid_event_time")
    location = args.get("location", "")
    values = {"title": title, "date": start.isoformat(), "location": text(location, 1024) if location != "" else ""}
    if args["all_day"]:
        if {"start_time", "end_time"} & args.keys():
            raise AgendaError("invalid_event_time")
        values["schedule"] = "all_day"
        if end is not None:
            values["last_day_inclusive"] = end.isoformat()
    else:
        def clock(value):
            if not isinstance(value, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
                raise AgendaError("invalid_event_time")
            return map(int, value.split(":"))

        values["schedule"] = "timed"
        values["start_hour"], values["start_minute"] = clock(args.get("start_time"))
        if "end_time" in args:
            values["end_hour"], values["end_minute"] = clock(args["end_time"])
            if end is not None:
                values["end_date"] = end.isoformat()
        elif end is not None:
            raise AgendaError("invalid_event_time")
    return values


async def mutate(hass, connection, overlay, action, args):
    from homeassistant.core import Context
    from homeassistant.util import dt as dt_util

    from ..calendar_engine import CalendarDuplicateEvent, CalendarEngine, check_control
    from ..calendar_mutation import calendar_write_lock, edit_event
    from ..google_calendar import google_target

    if action == "create_event":
        values = create_fields(args)
    else:
        fields(args, ("calendar", "agenda_event_id", "observed_start", "revision"),
               ("calendar", "agenda_event_id", "observed_start", "revision"))
        reference = identifier(args["agenda_event_id"], ITEM_ID)
        revision = identifier(args["revision"], ITEM_ID)
        observed = when(args["observed_start"])

    calendar = entity_id(args["calendar"], "calendar")
    entity, google, writable, deletable = supported(hass, overlay, calendar)
    context = Context(user_id=connection.user.id)
    if action == "create_event":
        if not writable:
            raise AgendaError("calendar_read_only")
        engine = CalendarEngine(hass, SimpleNamespace(context=context, assistant="conversation"),
                                calendar, overlay.google_edit, google_target)
        try:
            result = await engine.create_verified(values, reject_duplicate=True)
        except CalendarDuplicateEvent:
            raise AgendaError("event_exists") from None
    else:
        if not deletable:
            raise AgendaError("calendar_read_only")
        now = dt_util.now().astimezone(ZoneInfo(hass.config.time_zone))
        start, end = overlay._window(observed, now.tzinfo)
        async with calendar_write_lock(hass, calendar):
            await check_control(hass, context, calendar)
            events = await overlay.feed.read(calendar, start, end)
            matches = [event for event in events if event.id == reference and event.start == observed
                       and event.delete_revision == revision]
            if len(matches) != 1:
                raise AgendaError("event_not_verified")
            event = matches[0]
            values = {"action": "delete", "scope": "single", "date": start.date().isoformat(),
                      "title": event.title, "event_uid": event.uid, "observed_start": observed.isoformat()}
            result = await edit_event(hass, entity, values, now, google,
                                      (event.uid, None, event.title, event.start, event.end, None),
                                      single_only=True, context=context)
            if result.get("verified_write"):
                overlay.live.pop(reference, None)
                overlay.live_events.pop(reference, None)
                overlay.registry.departures.pop(reference, None)
    if not result.get("verified_write"):
        raise AgendaError("calendar_write_unverified")
    return result
