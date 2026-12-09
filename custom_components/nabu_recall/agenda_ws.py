"""Authenticated, administrator-only Lovelace data and static card resource."""
from pathlib import Path
import probatio
from homeassistant.components import websocket_api
from homeassistant.components.http import StaticPathConfig
from .agenda_data import agenda_payload


@websocket_api.require_admin
@websocket_api.websocket_command({
    probatio.Required("type"): "nabu_recall/agenda",
    probatio.Optional("entry_id"): str,
})
@websocket_api.async_response
async def ws_agenda(hass, connection, msg):
    try:
        result = await agenda_payload(hass, msg.get("entry_id"))
    except Exception:
        connection.send_error(msg["id"], "agenda_unavailable", "Reminder registry unavailable")
        return
    connection.send_result(msg["id"], result)


async def register_agenda(hass):
    websocket_api.async_register_command(hass, ws_agenda)
    # Serve exactly the JS file, not the integration directory or task data.
    await hass.http.async_register_static_paths([
        StaticPathConfig("/nabu_recall/agenda-card.js",
                         str(Path(__file__).parent / "frontend" / "agenda-card.js"), False)
    ])
