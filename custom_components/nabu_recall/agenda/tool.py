"""The existing Assist agent selects Agenda operations and supplies typed values."""
import probatio
from homeassistant.helpers.llm import Tool, ToolAnnotations, ToolResult

from ..memory_tool import active_read
from . import DATA_KEY
from .model import AgendaError


class AgendaTool(Tool):
    integration = "nabu_recall"
    name = "nabu_recall__agenda"
    title = "Manage Agenda and simulate departure"
    description = (
        "Use for explicit Recall Agenda requests, including a simulated departure estimate. "
        "Use list for existing Agenda items, catalog for configured person and route location IDs, "
        "create to store an Agenda item, assign to set a person and unassign to clear it. "
        "Do not use for ordinary Home Assistant calendar requests. No notifications are sent. "
        "For create, supply title and starts_at as ISO date (all-day) or ISO timestamp with offset. "
        "Person, location, route endpoints and buffer are optional. Preserve unknown or omitted "
        "values as absent. A supplied location label is display text only. Pick IDs from catalog; "
        "never guess IDs. Supply item and person IDs for assign. Supply only item ID for unassign. "
        "Do not treat a missing person or place as an error. Answer in the user's language and "
        "call any departure time simulated. Do not claim a calendar write or notification."
    )
    annotations = ToolAnnotations(read_only=False, destructive=False, idempotent=False, open_world=False)
    parameters = probatio.Schema({
        probatio.Required("action"): probatio.In(["catalog", "list", "create", "assign", "unassign"]),
        probatio.Optional("item_id"): str,
        probatio.Optional("title"): str,
        probatio.Optional("starts_at"): str,
        probatio.Optional("person_id"): str,
        probatio.Optional("location"): str,
        probatio.Optional("origin_id"): str,
        probatio.Optional("destination_id"): str,
        probatio.Optional("buffer_minutes"): int,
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
            return ToolResult(data=await runtime.execute(tool_input.tool_args))
        except AgendaError as exc:
            return ToolResult(data={"error": str(exc)}, error=True)
        except (OSError, RuntimeError):
            return ToolResult(data={"error": "Agenda storage unavailable"}, error=True)
