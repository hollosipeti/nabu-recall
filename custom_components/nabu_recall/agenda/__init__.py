"""Optional Agenda setup, separate from the stable conversation platforms."""
import asyncio
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import probatio
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.http import StaticPathConfig

from .model import AgendaError, agenda_error_message, configuration, entity_id, fields, when
from .registry import Registry
from .storage import AgendaStorage
from . import overlay

DATA_KEY = "nabu_recall_agenda"
_LOADED = DATA_KEY + "_loaded"
_SCHEDULER = DATA_KEY + "_scheduler"
_LOCK = DATA_KEY + "_lock"
CARD_PATH = "/nabu_recall/agenda-card.js"
CARD_URL = "/nabu_recall/agenda-card-5.3.7.js"

_EVENT_FIELDS = {
    "calendar", "title", "starts_at", "end", "location", "destination_name",
    "person_name", "color", "fallback_color",
}
_DEPARTURE_FIELDS = {"status", "departure_at", "travel_minutes", "buffer_minutes"}
_DELETE_FIELDS = {"id", "observed_start", "delete_revision"}


def _family_event(event, calendar_writes):
    allowed = _EVENT_FIELDS
    if event.get("delete_revision") and calendar_writes.get(event["calendar"], {}).get("delete"):
        allowed = allowed | _DELETE_FIELDS
    return {**{key: event[key] for key in allowed if key in event},
            "departure": {key: value for key, value in event.get("departure", {}).items()
                          if key in _DEPARTURE_FIELDS}}


@websocket_api.websocket_command({
    probatio.Required("type"): "nabu_recall/agenda",
    probatio.Optional("start"): str,
    probatio.Optional("end"): str,
    probatio.Optional("calendars"): list,
    probatio.Optional("link_legacy"): dict,
    probatio.Optional("set_event"): dict,
    probatio.Optional("create_event"): dict,
    probatio.Optional("delete_event"): dict,
})
@websocket_api.async_response
async def async_agenda_command(hass, connection, msg):
    actions = set(msg) & {"link_legacy", "set_event", "create_event", "delete_event"}
    user = connection.user
    if actions & {"link_legacy", "set_event"} and not user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "Az Agenda-hozzárendelés módosításához adminisztrátori jogosultság kell.")
        return
    runtime = hass.data.get(DATA_KEY)
    if runtime is None:
        connection.send_error(msg["id"], "agenda_unavailable", "Az Agenda nem érhető el.")
        return
    try:
        if len(actions) > 1:
            raise AgendaError("invalid_fields")
        if actions & {"create_event", "delete_event"}:
            action, = actions
            calendar = entity_id(msg[action].get("calendar"), "calendar")
            if not user.is_admin and not all(user.permissions.check_entity(calendar, policy)
                                             for policy in (POLICY_READ, POLICY_CONTROL)):
                connection.send_error(msg["id"], "unauthorized", "Nincs jogosultság a naptár módosítására.")
                return

            from homeassistant.exceptions import HomeAssistantError
            from aiohttp import ClientError
            from .writes import mutate

            try:
                result = await mutate(hass, connection, runtime.overlay, action, msg[action])
            except AgendaError:
                raise
            except (ClientError, HomeAssistantError, KeyError, ValueError, OSError, RuntimeError, TimeoutError):
                raise AgendaError("calendar_write_unverified") from None
            connection.send_result(msg["id"], result)
            return
        if "link_legacy" in msg:
            keys = ("legacy_id", "calendar", "agenda_event_id", "observed_start")
            args = fields(msg["link_legacy"], keys, keys)
            result = await runtime.overlay.attach(entity_id(args["calendar"], "calendar"),
                args["agenda_event_id"], when(args["observed_start"]), {},
                zone=ZoneInfo(hass.config.time_zone), legacy_id=args["legacy_id"])
            connection.send_result(msg["id"], result)
            return
        if "set_event" in msg:
            keys = ("calendar", "agenda_event_id", "observed_start", "person_id", "remind")
            args = fields(msg["set_event"], keys, keys[:-1])
            result = await runtime.overlay.attach(entity_id(args["calendar"], "calendar"),
                args["agenda_event_id"], when(args["observed_start"]),
                {"person_id": args["person_id"]},
                zone=ZoneInfo(hass.config.time_zone))
            connection.send_result(msg["id"], result)
            return

        start = datetime.fromisoformat(msg["start"])
        end = datetime.fromisoformat(msg["end"])
        if start.tzinfo is None or end.tzinfo is None or not timedelta(0) < end - start <= timedelta(days=34):
            raise AgendaError("invalid_calendar_window")
        calendars = tuple(dict.fromkeys(overlay.calendar_ids(msg.get("calendars", runtime.overlay.calendars()))))
        if not user.is_admin:
            calendars = tuple(calendar for calendar in calendars if user.permissions.check_entity(calendar, POLICY_READ))
        result = await runtime.overlay.rows(calendars, start, end) if calendars or user.is_admin else {
            "events": [], "failed": [], "legacy": []}
        writable = calendars if user.is_admin else tuple(
            calendar for calendar in calendars if user.permissions.check_entity(calendar, POLICY_CONTROL))
        if writable:
            from .writes import capabilities

            result["calendar_writes"] = capabilities(hass, runtime.overlay, writable)
        if user.is_admin:
            result["people"] = runtime.catalog()["people"]
            result["default_calendar"] = runtime.overlay.default
        else:
            writes = result.get("calendar_writes", {})
            result["events"] = [_family_event(event, writes) for event in result["events"]]
            result["legacy"] = []
            if writes.get(runtime.overlay.default, {}).get("create"):
                result["default_calendar"] = runtime.overlay.default
    except AgendaError as exc:
        connection.send_error(msg["id"], str(exc), agenda_error_message(exc))
    except (KeyError, ValueError, OSError, RuntimeError):
        connection.send_error(msg["id"], "agenda_unavailable", "Az Agenda adatai nem érhetők el.")
    else:
        connection.send_result(msg["id"], result)


async def async_register(hass):
    if hass.data.get(_LOADED):
        return
    card_file = str(Path(__file__).parent / "frontend" / "agenda-card.js")
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_URL, card_file, False),
        StaticPathConfig(CARD_PATH, card_file, False),
    ])
    websocket_api.async_register_command(hass, async_agenda_command)
    # A test is a separate, admin-only operation, never an options-save side effect.
    from homeassistant.exceptions import HomeAssistantError
    from homeassistant.helpers.service import async_register_admin_service
    from .providers import Mobile

    async def test_notification(call):
        target = call.data.get("target")
        person_entity = call.data.get("person")
        mobile = Mobile(hass)
        if bool(target) == bool(person_entity):
            raise HomeAssistantError("Egy személyt vagy egy telefoncélt válassz.")
        if person_entity:
            runtime = hass.data.get(DATA_KEY)
            person = next((p for p in runtime.config.people.values() if p.person_entity == person_entity), None) if runtime else None
            if person is None:
                raise HomeAssistantError("A személy nincs beállítva az Agendában.")
            targets = person.notification_targets or mobile.automatic_targets(person)
        else:
            targets = (target,)
        targets = tuple(dict.fromkeys(targets))
        if not targets or any(not t.startswith("notify.") or not mobile.available(t) for t in targets):
            raise HomeAssistantError("A Companion-telefon jelenleg nem érhető el.")
        try:
            for t in targets:
                await mobile.async_send(t, "Nabu Recall Agenda próbaértesítés")
        except (OSError, RuntimeError, TimeoutError):
            raise HomeAssistantError("A próbaértesítést nem sikerült elküldeni.") from None

    async_register_admin_service(
        hass, "nabu_recall", "agenda_test_notification", test_notification,
        schema=probatio.Schema({probatio.Optional("target"): str, probatio.Optional("person"): str}),
    )
    hass.data[_LOADED] = True


async def async_enable(hass, raw_config, *, enabled=True, default_calendar=None, memory=None, google_edit=False):
    config = configuration(raw_config)
    lock = hass.data.setdefault(_LOCK, asyncio.Lock())
    async with lock:
        await async_register(hass)
        runtime = hass.data.get(DATA_KEY)
        if runtime is None:
            if not enabled:
                return
            storage = AgendaStorage(hass.config.path(".storage", DATA_KEY + "_overlay.json"),
                                    hass.async_add_executor_job,
                                    fallback=hass.config.path(".storage", DATA_KEY + ".json"))
            def person_name(entity):
                state = getattr(hass, "states", {}).get(entity)
                return state.name if state is not None else None

            runtime = Registry(config, storage, person_name)
            await runtime.load()
            runtime.overlay = overlay.Overlay(runtime, overlay.CalendarFeed(hass))
        async with runtime.lock:
            previous = hass.data.pop(_SCHEDULER, None)
            if previous:
                previous()
            runtime.config = config
            runtime.memory = memory
            runtime.overlay.default = default_calendar
            runtime.overlay.google_edit = google_edit
            runtime.overlay.live = {}
            runtime.overlay.live_events = {}
            runtime.departures.clear()
            if not enabled:
                hass.data.pop(DATA_KEY, None)
                return
            _schedule(hass, runtime, config, memory)
            hass.data[DATA_KEY] = runtime


def _schedule(hass, runtime, config, memory=None):
    if config.waze_region:
        from homeassistant.const import EVENT_HOMEASSISTANT_STOP
        from homeassistant.helpers.event import async_track_time_interval

        from .providers import Mobile, Waze
        from .reminders import Reminders

        reminders = Reminders(runtime, Waze(hass, config),
                              Mobile(hass) if config.notifications else None, overlay=runtime.overlay, memory=memory)
        unsubscribe = async_track_time_interval(hass, reminders.tick, timedelta(minutes=1))

        async def stop(_event):
            unsubscribe()

        stop_listening = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop)

        def detach():
            unsubscribe()
            stop_listening()

        hass.data[_SCHEDULER] = detach
