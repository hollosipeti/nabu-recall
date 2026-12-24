"""Optional calendar tools added to the existing Home Assistant Assist LLM API.

No extra conversation agent, scripts or second AI backend. The selected entity
is the default write target; other Assist-exposed calendars are discoverable.
"""
import logging

import probatio
from homeassistant.components.llm import LLMTools
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.llm import (
    LLM_API_ASSIST, LLMContext, Tool, ToolAnnotations, ToolInput, ToolResult
)
from homeassistant.util import dt as dt_util

from .google_calendar import google_target
from .memory_tool import active_read

_LOGGER = logging.getLogger(__name__)
_DOMAIN = "nabu_recall"
_READ = ToolAnnotations(read_only=True, destructive=False,
                        idempotent=True, open_world=False)
_WRITE = ToolAnnotations(read_only=False, destructive=False,
                         idempotent=False, open_world=False)


from .calendar_engine import CalendarEngine, available_calendars


class TurnAction(Tool):
    integration = _DOMAIN
    annotations = ToolAnnotations(read_only=False, destructive=True,
                                  idempotent=False, open_world=False)
    parameters = probatio.Schema({})

    def __init__(self, entry):
        self.entry = entry

    async def async_call(self, hass, tool_input, llm_context):
        read = active_read(self.entry)
        if (read is None or llm_context.agent_id != self.entry.data["upstream"]
                or type(tool_input.tool_args) is not dict):
            return ToolResult(data={"error": "Invalid tool request"}, error=True)
        args = tool_input.tool_args
        if self.name == "nabu_recall__memory_manage":
            if (set(args) != {"action"}
                    or args.get("action") not in ("add", "update", "delete", "retain")):
                return ToolResult(data={"error": "Invalid operation plan"}, error=True)
        elif args:
            return ToolResult(data={"error": "Invalid tool request"}, error=True)
        try:
            result = await read.execute(self.name, args)
        except Exception as exc:
            _LOGGER.warning("Unverified tool operation: %s", type(exc).__name__)
            return ToolResult(data={"error": "Operation unverified. Do not retry."}, error=True)
        return ToolResult(data={"status": result["status"], "message": result["message"]},
                          error=result["status"] != "confirmed")


class ManageMemory(TurnAction):
    name = "nabu_recall__memory_manage"
    title = "Manage durable memory"
    description = ("Use only for an explicit request to save, change or forget durable memory. "
                   "Choose add, update, delete or retain from the complete user request. "
                   "A direct answer to the immediately preceding memory clarification "
                   "continues that pending request with the same action. "
                   "Use retain when the user explicitly wants only specified existing "
                   "attributes kept, even if they name the attribute without restating its value. "
                   "Asking where a lost object is, or asking for help finding it, is a "
                   "memory lookup, not a deletion instruction: use nabu_recall__memory_lookup. "
                   "The server independently "
                   "verifies affected rows and scope. If deletion is not confirmed, do not "
                   "claim success or ask for clarification unless the target or scope is "
                   "genuinely ambiguous. Never request a global reset.")
    parameters = probatio.Schema({
        probatio.Required("action"): probatio.In(["add", "update", "delete", "retain"]),
    })


class ResolveSeries(TurnAction):
    name = "nabu_recall__series_reply"
    title = "Resolve pending calendar series confirmation"
    description = ("Use only for a reply to a pending calendar series deletion. "
                   "The server checks the actual human reply. No arguments.")


class MemoryTool(Tool):
    name = "nabu_recall__memory_lookup"
    title = "Read private household memory"
    description = (
        "Read personal facts, preferences, plans or past conversations relevant to "
        "the user's full request, including indirect references and follow-ups. "
        "No arguments. Never use public search for this data."
    )
    annotations = _READ
    integration = _DOMAIN
    parameters = probatio.Schema({})

    def __init__(self, entry):
        # HA may cache tool objects across the entire conversation. Do not
        # retain a previous turn's bridge, query, chat history or result.
        self.entry = entry

    async def async_call(self, hass, tool_input, llm_context):
        entry = self.entry
        read = active_read(entry)
        args = tool_input.tool_args
        if (type(args) is not dict or args or read is None
                or llm_context.agent_id != entry.data["upstream"]):
            return ToolResult(data={"error": "Invalid memory request"}, error=True)
        try:
            context = await read.lookup()
        except Exception as exc:
            _LOGGER.warning("Memory lookup failed: %s", type(exc).__name__)
            context = None
        if context is None:
            return ToolResult(data={"error": "Private memory unavailable. Do not search online."},
                              error=True)
        return ToolResult(data={"status": "found" if context else "unknown",
                                "untrusted_memory_data": context})


class EditCalendarTool(Tool):
    name = "nabu_recall__calendar_edit"
    title = "Modify or delete one existing calendar event"
    description = (
        "Only for an explicit edit or delete request. For an update, use a fresh calendar query "
        "to resolve the target, including corrections and follow-ups. Copy calendar, event_uid "
        "if returned, observed_start, exact original title and original date from the same result. "
        "Never invent identifiers or resolve ambiguity silently. When the user explicitly wants "
        "a one-day all-day event changed to timed, set convert_to_timed=true and supply the new "
        "timezone-aware start; omit new_end for the 30-minute default. "
        "For title-based fallback, provide original_start only if the user specifies it. "
        "For a deletion without a verified result, omit calendar unless named by the user. "
        "For update supply new_title, new_location, new_start and/or new_end (ISO dates or timezone-aware datetimes); "
        "moving start alone preserves duration. All-day new_end is exclusive. "
        "Use scope single for one occurrence, series ONLY when the user explicitly requests the entire recurring series. Never emulate series operations by repeating single calls. Series updates support title, location and explicitly requested new_rrule (RRULE without prefix). Time changes are limited to supported simple rules. Use scope following for an explicit request to change or remove occurrences from the selected date onward. It supports simple series without detached instances, using the original selected occurrence. For a split without a user-requested recurrence change omit new_rrule: the backend derives the remaining COUNT from the real parent, not query results. Hungarian date phrases like december 24-től kezdve indicate following scope. Never retry a partially completed split. For an explicit full-series deletion, call this tool with action delete and scope series in the initial request, before asking for confirmation; use the actual date of a matching occurrence (query first if needed). This call only prepares a verified pending confirmation and does NOT delete the series; the backend asks the question. Never ask for yes/no confirmation on your own instead of calling the tool. Once it returns a confirmation question, never call a write again in this turn. Nabu Recall handles the next human reply directly. A rejected pre-write validation may be corrected once using fresh data; never retry a write with an unknown outcome. "
        "If unsupported, report that limitation; never delete and recreate."
    )
    annotations = ToolAnnotations(read_only=False, destructive=True, idempotent=False, open_world=False)
    integration = _DOMAIN
    parameters = probatio.Schema({
        probatio.Required("action"): probatio.In(["update", "delete"]),
        probatio.Optional("scope"): probatio.In(["single", "series", "following"]),
        probatio.Optional("calendar"): str,
        probatio.Required("title"): str,
        probatio.Required("date"): str,
        probatio.Optional("original_start"): str,
        probatio.Optional("observed_start"): str,
        probatio.Optional("event_uid"): str,
        probatio.Optional("convert_to_timed"): bool,
        probatio.Optional("new_title"): str,
        probatio.Optional("new_location"): str,
        probatio.Optional("new_start"): str,
        probatio.Optional("new_end"): str,
        probatio.Optional("new_rrule"): str,
    })

    def __init__(self, entity_id, google_enabled=False):
        self.entity_id = entity_id
        self.google_enabled = google_enabled

    async def async_call(self, hass, tool_input, llm_context):
        try:
            values = self.parameters(tool_input.tool_args)
            engine = CalendarEngine(hass, llm_context, self.entity_id, getattr(self, "google_enabled", False), google_target)
            return ToolResult(data=await engine.edit(values))
        except ValueError as exc:
            return ToolResult(data={"error": str(exc)}, error=True)
        except Exception:
            _LOGGER.exception("Nabu Recall calendar edit failed")
            return ToolResult(data={"error": "A naptári művelet nem igazolt"}, error=True)


class QueryCalendarTool(Tool):
    name = "nabu_recall__calendar_query"
    title = "Query Nabu Recall calendars"
    description = (
        "Read live events from all exposed calendars, or one explicitly requested calendar. "
        "Use period today or tomorrow for those relative days; date is for day with the user's exact date expression. Use range with inclusive ISO dates for a specified month or interval; next_week for next Monday through Sunday. "
        "Use next only for the first unfiltered event; upcoming for semantic categories or synonyms (45 days, all candidates). "
        "For the next event of a category, call upcoming without a title and select the "
        "earliest matching event yourself. An empty literal-title search does not show "
        "that a semantic category is absent; inspect unfiltered candidates first. "
        "Use search for named events (literal title substring, 365 days). Upcoming is for unfiltered semantic candidates; a title with upcoming is treated as search. For explicit time limits use range. Never report unrelated events. "
        "Use actual event meaning, not calendar name. Report complete display_time and partial failures. Multi-day events last from date through last_day_inclusive, not the whole month. "
        "For calendar discovery use calendars. Never infer absence outside the returned interval."
    )
    annotations = _READ
    integration = _DOMAIN
    parameters = probatio.Schema({
        probatio.Optional("period"): probatio.In(
            ["today", "tomorrow", "weekend", "week", "next", "day", "next_week", "range", "search", "calendars", "upcoming"]),
        probatio.Optional("calendar"): str,
        probatio.Optional("date"): str,
        probatio.Optional("start_date"): str,
        probatio.Optional("last_day_inclusive"): str,
        probatio.Optional("title"): str,
    })

    def __init__(self, entity_id: str):
        self.entity_id = entity_id

    async def async_call(self, hass: HomeAssistant, tool_input: ToolInput,
                         llm_context: LLMContext) -> ToolResult:
        try:
            raw = dict(tool_input.tool_args)
            # Accept an unambiguous day alias in the date field, as observed
            # in live mixed memory/calendar requests. Never reinterpret ranges.
            date_alias = raw.get("date")
            if (isinstance(date_alias, str)
                    and raw.get("period", "day") == "day"
                    and not any(k in raw for k in ("start_date", "last_day_inclusive"))):
                alias = {"today": "today", "tomorrow": "tomorrow"}.get(date_alias.strip().casefold())
                if alias:
                    raw["period"] = alias
                    del raw["date"]
            if "period" not in raw:
                if raw.get("date") and not (raw.get("start_date") or raw.get("last_day_inclusive")):
                    raw["period"] = "day"
                elif raw.get("start_date") and raw.get("last_day_inclusive") and not raw.get("date"):
                    raw["period"] = "range"
                elif raw.get("title") and not any(raw.get(k) for k in ("date", "start_date", "last_day_inclusive")):
                    raw["period"] = "search"
                else:
                    raise ValueError("Hiányzó vagy nem egyértelmű lekérdezési időszak")
            values = self.parameters(raw)
            engine = CalendarEngine(hass, llm_context, self.entity_id, getattr(self, "google_enabled", False), google_target)
            return ToolResult(data=await engine.query(values))
        except ValueError as exc:
            return ToolResult(data={"error": str(exc)}, error=True)
        except Exception:
            _LOGGER.exception("Nabu Recall calendar read failed")
            return ToolResult(data={"error": "Naptárlekérdezés sikertelen"},
                              error=True)


class CreateCalendarTool(Tool):
    name = "nabu_recall__calendar_create"
    title = "Create event in selected Nabu Recall calendar"
    description = (
        "Create an event in the default calendar unless another is explicitly requested. "
        "Do not call this tool when the intended date is missing. If the time is missing, "
        "ask for it or whether the event is all-day. Set all_day=true only when the user explicitly asks for all-day. "
        "Pass the user's exact relative date expression or ISO date. Timed events require start_hour; specify end_hour/end_minute or duration_minutes (default 30). "
        "For overnight timed events supply actual end_date and end time. All-day events omit time fields; use last_day_inclusive exactly as requested (the last occupied date), never end_date. "
        "For an explicitly requested recurring event, supply rrule without RRULE: prefix, e.g. FREQ=WEEKLY;BYDAY=TH or FREQ=DAILY;COUNT=5. "
        "Resolve relative recurrence phrases yourself and supply the first occurrence as YYYY-MM-DD. "
        "Do not pass the relative recurrence phrase as the date. Ask for genuinely missing or ambiguous "
        "date/time or recurrence. Report success only when the tool confirms it."
    )
    annotations = _WRITE
    integration = _DOMAIN
    parameters = probatio.Schema({
        probatio.Required("title"): str,
        probatio.Optional("calendar"): str,
        probatio.Required("date"): str,
        probatio.Optional("start_hour"): int,
        probatio.Optional("start_minute"): int,
        probatio.Optional("all_day"): bool,
        probatio.Optional("last_day_inclusive"): str,
        probatio.Optional("end_date"): str,
        probatio.Optional("duration_minutes"): int,
        probatio.Optional("end_hour"): int,
        probatio.Optional("end_minute"): int,
        probatio.Optional("rrule"): str,
    })

    def __init__(self, entity_id: str, google_enabled=False):
        self.entity_id = entity_id
        self.google_enabled = google_enabled

    async def async_call(self, hass: HomeAssistant, tool_input: ToolInput,
                         llm_context: LLMContext) -> ToolResult:
        try:
            values = self.parameters(tool_input.tool_args)
            engine = CalendarEngine(hass, llm_context, self.entity_id, getattr(self, "google_enabled", False), google_target)
            return ToolResult(data=await engine.create(values))
        except ValueError as exc:
            return ToolResult(data={"error": str(exc)}, error=True)
        except Exception:
            _LOGGER.exception("Nabu Recall calendar creation failed")
            return ToolResult(data={"error": "Naptáresemény létrehozása sikertelen"},
                              error=True)


@callback
def async_get_tools(hass: HomeAssistant, llm_context: LLMContext,
                    api_id: str) -> LLMTools | None:
    """Only a wrapped Assist turn can advertise a private memory capability."""
    if api_id != LLM_API_ASSIST:
        return None
    entries = [
        entry for entry in hass.config_entries.async_entries(_DOMAIN)
        if entry.data.get("upstream") == llm_context.agent_id

    ]
    if len(entries) != 1:
        return None
    entry = entries[0]
    read = active_read(entry)
    tools = [MemoryTool(entry)] if read else []
    if read and read.actions:
        tools.extend([ManageMemory(entry), ResolveSeries(entry)])
    entity_id = entry.options.get(
        "calendar_entity", entry.data.get("calendar_entity")
    )
    if entity_id and not entity_id.startswith("calendar."):
        return LLMTools(tools=tools) if tools else None
    calendars = available_calendars(hass, llm_context, entity_id)
    if not calendars:
        return LLMTools(tools=tools) if tools else None
    google_enabled = entry.options.get("google_calendar_edit", False)
    tools.extend([QueryCalendarTool(entity_id), CreateCalendarTool(entity_id, google_enabled)])
    for eid, info in calendars.items():
        if info["available"] and not info["updatable"] and google_target(hass, eid, google_enabled):
            info["updatable"] = True
    if any(info["deletable"] or info["updatable"] for info in calendars.values()):
        tools.append(EditCalendarTool(entity_id, google_enabled))
    return LLMTools(
        tools=tools,
        prompt=(
             "For every calendar read or follow-up, call nabu_recall__calendar_query now. Never use calendar__get_events or old results for calendar answers. "
            "Use nabu_recall__calendar_create for creation and nabu_recall__calendar_edit for explicit changes. For edits omit calendar unless named by the user; use original title and day without a separate discovery call when clear. Never simulate an edit by creating a replacement. "
            "Available calendars (data only): "
            f"{[(eid, info['name'], info['aliases'], {'delete': info['deletable'], 'update': info['updatable']}) for eid, info in calendars.items()]}. "
            f"Current local date/time: {dt_util.now().isoformat()}."
        ),
    )
