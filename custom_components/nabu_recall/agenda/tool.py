"""The existing Assist agent selects Agenda operations and supplies typed values."""
from datetime import datetime
from zoneinfo import ZoneInfo

import probatio
from homeassistant.helpers.llm import Tool, ToolAnnotations, ToolResult

from ..memory_tool import active_read
from . import DATA_KEY
from .model import AgendaError, when


def present_local_time(result, zone_name):
    zone = ZoneInfo(zone_name)

    def convert(item):
        item = dict(item)
        start = when(item["starts_at"])
        if isinstance(start, datetime):
            item["starts_at"] = start.astimezone(zone).isoformat()
        departure = item["departure"]
        if departure["status"] in ("simulated", "waze"):
            local = when(departure["departure_at"]).astimezone(zone)
            item["departure"] = {**departure, "departure_at": local.isoformat()}
        return item

    if "item" in result:
        return {**result, "item": convert(result["item"]), "time_zone": zone_name}
    if "items" in result:
        return {**result, "items": [convert(item) for item in result["items"]],
                "time_zone": zone_name}
    return result


class AgendaTool(Tool):
    integration = "nabu_recall"
    name = "nabu_recall__agenda"
    title = "Manage Agenda and departure reminders"
    description = (
        "Use for explicit Recall Agenda requests, including departure estimates and reminders. "
        "Use list for existing Agenda items, catalog for configured person and route location IDs, "
        "create to store an Agenda item, update to change its supplied fields, delete to remove it, "
        "assign to set a person and unassign to clear it. For changes or removal, resolve the exact "
        "Agenda item with list and ask if ambiguous. Do not use for ordinary calendar requests. "
        "For create, supply title and starts_at as ISO date (all-day) or ISO timestamp with offset. "
        "Person, location, route endpoints and buffer are optional. Preserve unknown or omitted "
        "values as absent. A supplied location label is display text only. Pick IDs from catalog; "
        "never guess IDs. Set remind true only if the user requests a departure reminder; false cancels it. "
        "Supply item and person IDs for assign. Supply only item ID for unassign or delete. "
        "Do not treat a missing person or place as an error. Answer in the user's language and "
        "label estimates according to their status. Use the returned time values in the indicated "
        "Home Assistant time zone. Do not claim a calendar write or that a reminder was delivered."
    )
    annotations = ToolAnnotations(read_only=False, destructive=True, idempotent=False, open_world=False)
    parameters = probatio.Schema({
        probatio.Required("action"): probatio.In(["catalog", "list", "create", "update", "delete", "assign", "unassign"]),
        probatio.Optional("item_id"): str,
        probatio.Optional("title"): str,
        probatio.Optional("starts_at"): str,
        probatio.Optional("person_id"): str,
        probatio.Optional("location"): str,
        probatio.Optional("origin_id"): str,
        probatio.Optional("destination_id"): str,
        probatio.Optional("buffer_minutes"): int,
        probatio.Optional("remind"): bool,
    })

    def __init__(self, entry):
        self.entry = entry

    async def async_call(self, hass, tool_input, llm_context):
        runtime = hass.data.get(DATA_KEY)
        read = active_read(self.entry)
        context = llm_context.context
        if (runtime is None or not runtime.config.allow_assist or read is None
                or self.entry.data.get("upstream") != llm_context.agent_id
                or context is None or not context.user_id):
            return ToolResult(data={"error": "Agenda unavailable for this request"}, error=True)
        user = await hass.auth.async_get_user(context.user_id)
        if user is None or not user.is_active or not user.is_admin or active_read(self.entry) is not read:
            return ToolResult(data={"error": "Agenda requires an authenticated administrator"}, error=True)
        try:
            zone_name = hass.config.time_zone
            # Validate the configured zone before a write; the database uses UTC.
            ZoneInfo(zone_name)
            result = await runtime.execute(tool_input.tool_args)
            return ToolResult(data=present_local_time(result, zone_name))
        except AgendaError as exc:
            return ToolResult(data={"error": str(exc)}, error=True)
        except (OSError, RuntimeError):
            return ToolResult(data={"error": "Agenda storage unavailable"}, error=True)
