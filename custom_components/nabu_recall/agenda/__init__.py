"""Optional Agenda setup, separate from the stable conversation platforms."""
from pathlib import Path

import probatio
from homeassistant.components import websocket_api
from homeassistant.components.http import StaticPathConfig

from .model import AgendaError, configuration
from .registry import Registry
from .storage import AgendaStorage

DATA_KEY = "nabu_recall_agenda"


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
            result = {"items": runtime.snapshot()}
    except AgendaError as exc:
        connection.send_error(msg["id"], str(exc), "Invalid Agenda operation")
    except (OSError, RuntimeError):
        connection.send_error(msg["id"], "agenda_unavailable", "Agenda storage unavailable")
    else:
        connection.send_result(msg["id"], result)


async def async_enable(hass, raw_config):
    config = configuration(raw_config)
    storage = AgendaStorage(hass.config.path(".storage", DATA_KEY + ".json"),
                            hass.async_add_executor_job)
    runtime = Registry(config, storage)
    await runtime.load()
    await hass.http.async_register_static_paths([
        StaticPathConfig("/nabu_recall/agenda-card.js",
                         str(Path(__file__).parent / "frontend" / "agenda-card.js"), False)
    ])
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

        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop)
    websocket_api.async_register_command(hass, async_agenda_command)
    hass.data[DATA_KEY] = runtime
