"""Tools available only during an explicit, isolated reminder request."""
import logging
from datetime import datetime, timezone

import probatio
from homeassistant.components.llm import LLMTools
from homeassistant.helpers.llm import Tool, ToolAnnotations, ToolResult
from homeassistant.components.homeassistant import async_should_expose
from homeassistant.util import dt as dt_util

from .proactive import DOMAIN, RUNTIME_KEY
from .proactive_intent import reminder_turn
from .proactive_store import normalize_trigger, task_revision
from .proactive_people import recipient_ids, display_name, recipient_names
from .proactive_confirmation import prepare, CHANNELS, validate_fixed_trip
from .proactive_travel_task import build_travel_trigger

_LOGGER = logging.getLogger(__name__)


class ReminderTool(Tool):
    name = "nabu_recall__proactive_task"
    title = "Manage one proactive reminder"
    integration = DOMAIN
    description = (
        "Only for the current explicit reminder request. Live creation prepares a proposal for a separate user confirmation. Existing live tasks are managed by an administrator. List before selecting a test task for update/delete; "
        "use the exact returned ID and ask if ambiguous. For create or update provide message and either "
        "an offset-aware ISO timestamp (at) or exact exposed entity_id and target state (to). For an explicit departure reminder use travel fields instead. "
        "Do not guess identities, dates, entity IDs or missing fields. Only one mutation per turn. "
        "Choose phone by default; voice or conversation only when explicitly requested. Never claim a proposal was saved."
    )
    annotations = ToolAnnotations(read_only=False, destructive=True, idempotent=False, open_world=False)
    parameters = probatio.Schema({
        probatio.Required("operation"): probatio.In(["list", "create", "update", "delete", "clarify"]),
        probatio.Optional("task_id"): str,
        probatio.Optional("missing"): probatio.In(["recipient", "time", "message", "trigger", "destination", "origin", "calendar", "event_title", "event_day"]),
        probatio.Optional("message"): str,
        probatio.Optional("recipient"): str,
        probatio.Optional("channel"): probatio.In(list(CHANNELS)),
        probatio.Optional("at"): str,
        probatio.Optional("arrival_at"): str,
        probatio.Optional("origin"): str,
        probatio.Optional("destination"): str,
        probatio.Optional("calendar_entity"): str,
        probatio.Optional("event_title"): str,
        probatio.Optional("event_day"): str,
        probatio.Optional("arrival_buffer"): int,
        probatio.Optional("preparation"): int,
        probatio.Optional("entity_id"): str,
        probatio.Optional("to"): str,
    })

    def __init__(self, entry):
        self.entry = entry

    async def async_call(self, hass, tool_input, llm_context):
        turn = reminder_turn.get()
        if not turn or not turn.get("active") or turn["entry_id"] != self.entry.entry_id or not self.entry.options.get("proactive_enabled", False):
            return ToolResult(data={"error": "A proaktív tesztüzem nem elérhető."}, error=True)
        if turn.get("busy"):
            return ToolResult(data={"error": "Egyszerre csak egy feladatművelet engedélyezett."}, error=True)
        turn["busy"] = True
        try:
            values = self.parameters(tool_input.tool_args)
            op = values["operation"]
            resolved = turn.get("resolved_recipient")
            if resolved is not None and op == "create":
                if values.get("recipient", resolved) != resolved:
                    raise ValueError("A címzett nem egyezik az igazolt pontosítással.")
                values["recipient"] = resolved
            if resolved is not None and op == "clarify" and values.get("missing") == "recipient":
                raise ValueError("A címzettet már egyértelműen megadták.")
            registry = hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {}).get(self.entry.entry_id)
            if registry is None:
                raise ValueError("A feladatnyilvántartás nem elérhető.")
            if turn.get("proposal"):
                raise ValueError("A jóváhagyásra váró javaslat nem módosítható ebben a körben.")
            if op == "clarify":
                if turn["operation"] != "create" or turn.get("attempted"):
                    raise ValueError("A pontosítás nem engedélyezett.")
                questions = {"recipient": "Kit emlékeztessek?", "time": "Mikor emlékeztesselek?", "message": "Mire emlékeztesselek?", "trigger": "Milyen esemény bekövetkezésekor szóljak?", "destination": "Mi a pontos úti cél?", "origin": "Honnan indulsz?", "calendar": "Melyik naptárban van az esemény?", "event_title": "Mi az esemény pontos neve?", "event_day": "Melyik napon lesz az esemény?"}
                question = questions.get(values.get("missing"))
                if not question:
                    raise ValueError("Hiányzó pontosítás.")
                turn["question"] = question
                return ToolResult(data={"question": question, "saved": False})
            if op == "list":
                if turn["operation"] not in ("list", "update", "delete") or turn.get("attempted"):
                    raise ValueError("A listázás ebben a körben nem engedélyezett.")
                tasks = [task for task in await registry.list_tasks() if not task.get("deliver_enabled")]
                turn["listed"] = {task["id"]: task_revision(task) for task in tasks}
                if turn["operation"] == "list":
                    turn["verified"] = True
                return ToolResult(data={"tasks": tasks, "delivery_enabled": False})
            if op != turn["operation"] or turn.get("attempted"):
                raise ValueError("Ez a művelet nem engedélyezett ebben a kérésben.")
            task_id = values.get("task_id")
            if op in ("update", "delete") and task_id not in turn.get("listed", set()):
                raise ValueError("Először kérdezd le és azonosítsd a feladatot.")
            if op != "delete":
                travel_fields = {"arrival_at", "origin", "destination", "calendar_entity", "event_title", "event_day", "arrival_buffer", "preparation"}
                if turn.get("travel_requested") or travel_fields.intersection(values):
                    if op != "create" or not turn.get("travel_requested") or any(k in values for k in ("at", "entity_id", "to")):
                        raise ValueError("Az utazási feladatot külön, egyértelmű kérésben hozd létre.")
                    recipient = values.get("recipient")
                    if recipient not in recipient_ids(self.entry.options):
                        raise ValueError("Egyéni címzett szükséges.")
                    if "calendar_entity" in values and not async_should_expose(hass, llm_context.assistant, values["calendar_entity"]):
                        raise ValueError("A naptár nem elérhető az Assist számára.")
                    if turn.get("question"):
                        raise ValueError("Várd meg a pontosítást.")
                    trigger = await build_travel_trigger(hass, self.entry, values)
                    validate_fixed_trip(hass, self.entry, trigger)
                elif "at" in values and not any(k in values for k in ("entity_id", "to")):
                    trigger = normalize_trigger({"type": "time", "at": values["at"]})
                    if datetime.fromisoformat(trigger["at"]) <= datetime.now(timezone.utc):
                        raise ValueError("Jövőbeli időpont szükséges.")
                elif "at" not in values and "entity_id" in values and "to" in values:
                    entity = values["entity_id"]
                    if hass.states.get(entity) is None or not async_should_expose(hass, llm_context.assistant, entity):
                        raise ValueError("A kiválasztott entitás nem elérhető az Assist számára.")
                    trigger = normalize_trigger({"type": "state", "entity_id": entity, "to": values["to"]})
                else:
                    raise ValueError("Egyértelmű időpont vagy entitásállapot szükséges.")
                message = values.get("message", "")
            if not turn.get("active") or not self.entry.options.get("proactive_enabled"):
                raise ValueError("A feladatkérés már nem aktív.")
            if turn.get("question"):
                raise ValueError("Várd meg a felhasználó pontosítását.")
            if op == "create":
                recipient = values.get("recipient")
                if recipient != "household" and recipient not in recipient_ids(self.entry.options):
                    raise ValueError("A címzettet egyértelműen meg kell adni.")
                if self.entry.options.get("proactive_delivery_enabled") is True:
                    if recipient == "household":
                        raise ValueError("A tényleges értesítéshez egyéni címzett szükséges.")
                    turn["proposal"] = prepare(hass, self.entry, recipient, message, trigger,
                                               values.get("channel", "phone"))
                    return ToolResult(data={"saved": False, "confirmation_required": True})
                turn["attempted"] = True
                task_id = await registry.create(message, trigger, recipient=recipient)
            elif op == "update":
                turn["attempted"] = True
                await registry.update(task_id, message, trigger, expected_revision=turn["listed"][task_id])
            else:
                turn["attempted"] = True
                await registry.delete(task_id, expected_revision=turn["listed"][task_id])
            turn["verified"] = True
            return ToolResult(data={"id": task_id, "status": "deleted" if op == "delete" else "pending",
                                    "delivery_enabled": False})
        except (ValueError, KeyError) as exc:
            return ToolResult(data={"error": str(exc)}, error=True)
        except Exception:
            _LOGGER.warning("Nabu Recall proactive operation not verified")
            return ToolResult(data={"error": "A proaktív művelet nem igazolt."}, error=True)
        finally:
            turn["busy"] = False


def reminder_tools(hass, entry):
    return LLMTools(tools=[ReminderTool(entry)], prompt=(
        f"This is an isolated explicit reminder request. Live delivery enabled: {entry.options.get('proactive_delivery_enabled') is True}. "
        "Use only the proactive task tool. Never create calendar events, control devices or save memories. For a departure reminder supply arrival_at and destination, or exact calendar_entity, event_title and event_day; calendar lookup supplies start and location. Ask for the missing destination when the event has no location. Origin defaults to zone.home; use explicit fixed addresses or existing zones only, never person or device tracker. Per-trip preparation and arrival_buffer are whole minutes, omit unless explicitly requested. Do not invent a Waze duration or a calendar event. "
        "For create with missing data call operation clarify with the appropriate missing field. Never save until complete. Ask for the explicitly named recipient for creation. Never infer the speaker. "
        f"Allowed recipients (IDs, display names and explicitly configured HA aliases): {list(recipient_names(hass, entry.options).items())}; household means everyone. "
        f"Allowed proactive calendars (IDs and display names): {[(key, display_name(hass, key)) for key in entry.options.get('proactive_calendars', []) if hass.states.get(key) is not None]}. Fixed zones: {[(state.entity_id, display_name(hass, state.entity_id)) for state in hass.states.async_all('zone')][:100]}. "
        "With live delivery enabled, create only prepares a proposal; a separate user confirmation is required. If disabled, creation stores a dry-run task. Never claim delivery or storage before confirmation. Default to phone; voice or conversation only if explicitly requested. Never put sensitive data into a reminder. "
        "Report a change only after confirmed tool success. "
        f"Current local date/time: {dt_util.now().isoformat()}."
    ))
