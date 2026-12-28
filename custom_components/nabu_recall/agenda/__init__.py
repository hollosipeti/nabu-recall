"""Optional Agenda setup, separate from the stable conversation platforms."""
import asyncio
from pathlib import Path

import probatio
from homeassistant.components import websocket_api
from homeassistant.components.http import StaticPathConfig

from .model import AgendaError, configuration
from .registry import Registry
from .storage import AgendaStorage

DATA_KEY = "nabu_recall_agenda"
_LOADED = DATA_KEY + "_loaded"
_SCHEDULER = DATA_KEY + "_scheduler"
_LOCK = DATA_KEY + "_lock"
CARD_PATH = "/nabu_recall/agenda-card.js"
CARD_URL = CARD_PATH + "?v=5.1.1"


@websocket_api.websocket_command({
    probatio.Required("type"): "nabu_recall/agenda",
    probatio.Optional("operation"): dict,
})
@websocket_api.require_admin
@websocket_api.async_response
async def async_agenda_command(hass, connection, msg):
    runtime = hass.data.get(DATA_KEY)
    if runtime is None:
        connection.send_error(msg["id"], "agenda_unavailable", "Agenda unavailable")
        return
    try:
        if "operation" in msg:
            result = await runtime.execute(msg["operation"], admin=True)
        else:
            result = {"items": runtime.snapshot(), "calendars": runtime.config.calendars}
    except AgendaError as exc:
        connection.send_error(msg["id"], str(exc), "Invalid Agenda operation")
    except (OSError, RuntimeError):
        connection.send_error(msg["id"], "agenda_unavailable", "Agenda storage unavailable")
    else:
        connection.send_result(msg["id"], result)


async def async_register(hass):
    if hass.data.get(_LOADED):
        return
    await hass.http.async_register_static_paths([
        StaticPathConfig(CARD_PATH,
                         str(Path(__file__).parent / "frontend" / "agenda-card.js"), False)
    ])
    websocket_api.async_register_command(hass, async_agenda_command)
    hass.data[_LOADED] = True


async def async_enable(hass, raw_config, *, enabled=True):
    config = configuration(raw_config)
    lock = hass.data.setdefault(_LOCK, asyncio.Lock())
    async with lock:
        await async_register(hass)
        runtime = hass.data.get(DATA_KEY)
        if runtime is None:
            if not enabled:
                return
            storage = AgendaStorage(hass.config.path(".storage", DATA_KEY + ".json"),
                                    hass.async_add_executor_job)
            runtime = Registry(config, storage)
            await runtime.load()
        async with runtime.lock:
            previous = hass.data.pop(_SCHEDULER, None)
            if previous:
                previous()
            runtime.config = config
            runtime.departures.clear()
            if not enabled:
                hass.data.pop(DATA_KEY, None)
                return
            _schedule(hass, runtime, config)
            hass.data[DATA_KEY] = runtime


def _schedule(hass, runtime, config):
    if config.waze_region:
        from datetime import timedelta

        from homeassistant.const import EVENT_HOMEASSISTANT_STOP
        from homeassistant.helpers.event import async_track_time_interval

        from .providers import Mobile, Waze
        from .reminders import Reminders

        reminders = Reminders(runtime, Waze(hass, config),
                              Mobile(hass) if config.notifications else None)
        unsubscribe = async_track_time_interval(hass, reminders.tick, timedelta(minutes=1))

        async def stop(_event):
            unsubscribe()

        stop_listening = hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop)

        def detach():
            unsubscribe()
            stop_listening()

        hass.data[_SCHEDULER] = detach
