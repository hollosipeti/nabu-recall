"""Small, text-free summary of the existing Assist turn."""
from time import monotonic
from uuid import uuid4

TOOLS = {
    "nabu_recall__memory_lookup": "memory_lookup",
    "nabu_recall__memory_manage": "memory_manage",
    "nabu_recall__calendar_query": "calendar_query",
    "nabu_recall__calendar_create": "calendar_create",
    "nabu_recall__calendar_edit": "calendar_edit",
    "nabu_recall__series_reply": "calendar_edit",
    "nabu_recall__agenda": "agenda",
    "intent__HassTurnOn": "turn_on",
    "intent__HassTurnOff": "turn_off",
    "intent__HassGetState": "get_state",
    "intent__HassLightSet": "light_set",
    "GetLiveContext": "get_state",
    "call_action": "ha_action",
}
STATUSES = {
    "ambiguous", "blocked", "calendar_saved", "cancelled", "clarification_required", "confirmation_pending",
    "confirmation_required", "confirmed", "created", "deleted", "error", "event_started",
    "found", "moved", "needs_destination", "needs_origin", "needs_time", "no_route",
    "not_found", "pending", "person_not_identified", "route_unavailable",
    "service_call_succeeded", "simulated", "travel_disabled", "unverified",
    "unverified_event", "updated", "waze", "waze_unavailable",
}


def tool_outcome(result):
    data = getattr(result, "data", None)
    if not isinstance(data, dict):
        data = result if isinstance(result, dict) else {}
    status = data.get("status")
    if type(status) is str and status in STATUSES:
        return status
    if data.get("verified_write") is True and not getattr(result, "error", False):
        return "confirmed"
    details = data.get("data")
    if data.get("remaining_targets"):
        return "partial"
    if isinstance(details, dict) and details.get("failed"):
        return "partial" if details.get("success") else "error"
    if data.get("failed"):
        return "partial" if data.get("success") else "error"
    if getattr(result, "error", False) or data.get("error"):
        return "error"
    return "returned"


class RequestTrace:
    def __init__(self):
        self.id = uuid4().hex
        self.started = monotonic()
        self.upstream_ms = None
        self.outcome = "returned"
        self.calls = []
        self.tools = []
        self.truncated = False

    def begin_call(self, path):
        if len(self.calls) >= 16:
            self.truncated = True
            return None
        self.calls.append([path, "unverified", 0])
        return len(self.calls)

    def finish_call(self, step, status, started):
        self.calls[step - 1][1:] = [status, round((monotonic() - started) * 1000, 1)]

    def read_tools(self, contents):
        for row in contents:
            if getattr(row, "role", None) != "tool_result":
                continue
            if len(self.tools) >= 16:
                self.truncated = True
                break
            self.tools.append([TOOLS.get(getattr(row, "tool_name", None), "other_tool"),
                               tool_outcome(getattr(row, "result", None))])

    def record_targets(self, state):
        if len(self.tools) >= 16:
            if state.get("verified_device_targets") or state.get("target_clarification"):
                self.truncated = True
            return
        if state.get("target_clarification"):
            self.tools.append(["target_verification", "clarification_required"])
        elif state.get("unverified_light_targets"):
            self.tools.append(["target_verification", "partial"])
        elif state.get("verified_device_targets"):
            self.tools.append(["target_verification", "confirmed"])

    def summary(self):
        return {"elapsed_ms": round((monotonic() - self.started) * 1000, 1),
                "upstream_ms": self.upstream_ms, "outcome": self.outcome,
                "calls": self.calls, "tools": self.tools, "truncated": self.truncated}
