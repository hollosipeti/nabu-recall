"""Bounded request diagnostics. The transcript stays in the existing journal."""
from collections import OrderedDict
from contextvars import ContextVar
from hashlib import sha256
import math
import re
from time import monotonic, time

from aiohttp import web

TRACE_ID = re.compile(r"[a-f0-9]{32}")
ROUTES = {"manage", "recall", "agenda_place"}
STEPS = frozenset(str(num) for num in range(1, 17))
AI_STEPS = {"manage", "scope_review", "search_terms", "recall", "maintenance", "learn"}
TOOL_LABELS = {
    "memory_lookup": "Memóriakeresés", "memory_manage": "Tartós memória módosítása",
    "calendar_query": "Naptár lekérdezése", "calendar_create": "Naptáresemény létrehozása",
    "calendar_edit": "Naptáresemény szerkesztése", "agenda": "Agenda",
    "turn_on": "Bekapcsolás", "turn_off": "Kikapcsolás", "get_state": "Állapot lekérdezése",
    "light_set": "Világítás beállítása", "other_tool": "Egyéb HA-eszköz",
    "ha_action": "HA-művelet", "target_verification": "HA-célpont ellenőrzése",
}
ROUTE_LABELS = {"manage": "Memóriaművelet", "recall": "Memóriakeresés",
                "agenda_place": "Mentett hely feloldása"}
AI_LABELS = {"manage": "Mentési vagy módosítási terv", "scope_review": "Írási terv ellenőrzése",
             "search_terms": "Keresőkifejezések kiválasztása", "recall": "Találatok értékelése",
             "maintenance": "Memóriafeldolgozás", "learn": "Tanulási terv"}
STATUS_LABELS = {
    "returned": "Válasz érkezett", "ok": "Lefutott", "error": "Hiba",
    "timeout": "Időtúllépés", "cancelled": "Megszakadt",
    "unverified": "Nincs igazolt eredmény", "partial": "Részleges eredmény",
    "clarification_required": "Pontosítást kér", "confirmation_pending": "Jóváhagyásra vár",
    "confirmation_required": "Jóváhagyásra vár", "pending": "Függőben",
    "upstream_unavailable": "A beállított Assist-ügynök nem elérhető",
    "confirmed": "Igazolt művelet", "created": "Létrehozva", "updated": "Módosítva",
    "deleted": "Törölve", "moved": "Áthelyezve", "found": "Találat",
    "ambiguous": "Több lehetséges találat", "blocked": "A műveletet a védelem leállította",
    "not_found": "Nincs találat", "calendar_saved": "Naptáresemény mentve",
    "unverified_event": "A naptáresemény nincs visszaigazolva",
    "waze": "Útvonalbecslés készült", "waze_unavailable": "A Waze nem elérhető",
    "no_route": "Nincs útvonal", "route_unavailable": "Útvonal nem elérhető",
    "needs_origin": "Hiányzó indulási hely", "needs_destination": "Hiányzó célhelyszín",
    "needs_time": "Hiányzó időpont", "person_not_identified": "A személy nem azonosítható",
    "event_started": "Az esemény már elkezdődött", "travel_disabled": "Az útvonaltervezés ki van kapcsolva",
    "service_call_succeeded": "A HA-művelethívás sikeres",
    "simulated": "Szimulált eredmény",
    "reference": "Referencia-memóriakeresés", "combined": "Kombinált keresési próba",
    "reference_reused": "Referencia-keresés a meglévő köztes eredményekkel",
    "fallback": "Visszatérés a referencia-kereséshez", "ai_unavailable": "Az APP AI nem elérhető",
    "scope_review_timeout": "Az írás ellenőrzése időtúllépés miatt megszakadt",
    "candidate_truncated": "Túl sok lehetséges memóriajelölt",
    "fact_conflict": "A régi és az új emlék ütközik. Megerősítés szükséges.",
    "committed": "Adatbázisba írva", "not_started": "Az írás el sem indult",
    "unchanged": "Nem változott adat", "recorded": "A naplóbejegyzés mentve",
    "queued": "A napló mentve, tanulásra vár",
}
_current = ContextVar("nabu_turn_trace", default=None)


def allowed(value, choices, default="unverified"):
    return value if type(value) is str and value in choices else default


def duration(value):
    if type(value) in (int, float) and 0 <= value <= 300000 and math.isfinite(value):
        return round(value, 1)
    return None


def say(status):
    return STATUS_LABELS.get(status, STATUS_LABELS["unverified"])


def mark(kind, outcome, ms=None):
    span = _current.get()
    if span is not None and len(span["events"]) < 16:
        span["events"].append((kind, outcome, duration(ms)))


def ai_step(operation, outcome, elapsed_ms):
    if operation in AI_STEPS:
        mark(operation, allowed(outcome, ("ok", "timeout", "error", "cancelled")), elapsed_ms)


def mutation(event):
    reason = allowed(event["reason"], ("scope_review_timeout", "candidate_truncated", "fact_conflict"), "unverified")
    execution = allowed(event["execution"], ("committed", "not_started", "unchanged", "error"))
    if reason != "unverified":
        mark("reason", reason)
    mark("database", execution, event["db_ms"])


def sanitize_summary(raw):
    if type(raw) is not dict:
        return None
    tools, calls = [], []
    raw_tools = raw.get("tools")
    raw_calls = raw.get("calls")
    if type(raw_tools) is list:
        for item in raw_tools[:16]:
            if type(item) is list and len(item) == 2:
                tools.append((allowed(item[0], TOOL_LABELS, "other_tool"),
                              allowed(item[1], STATUS_LABELS)))
    if type(raw_calls) is list:
        for item in raw_calls[:16]:
            if type(item) is list and len(item) == 3 and allowed(item[0], ROUTES) in ROUTES:
                calls.append((item[0], allowed(item[1], ("returned", "timeout", "error", "unverified")),
                              duration(item[2])))
    return {"tools": tools, "calls": calls, "elapsed_ms": duration(raw.get("elapsed_ms")),
            "upstream_ms": duration(raw.get("upstream_ms")),
            "outcome": allowed(raw.get("outcome"),
                               ("returned", "upstream_unavailable", "clarification_required", "unverified")),
            "truncated": raw.get("truncated") is True}


class RequestTraces:
    def __init__(self):
        self.items = OrderedDict()

    def clear(self):
        self.items.clear()

    def entry(self, ident):
        item = self.items.setdefault(ident, {"time": int(time()), "app": {}})
        self.items.move_to_end(ident)
        if len(self.items) > 30:
            self.items.popitem(last=False)
        return item

    def append_turn(self, request, raw, done, journal_turn=None):
        if type(raw) is not dict:
            return
        ident = request.headers.get("X-Nabu-Trace", "")
        if TRACE_ID.fullmatch(ident) and (summary := sanitize_summary(raw)) is not None:
            trace = self.entry(ident)
            trace.update(ha=summary, journal="recorded" if done else "queued")
            if journal_turn is not None:
                trace["journal_link"] = (journal_turn["id"], journal_fingerprint(journal_turn))

    @web.middleware
    async def observe(self, request, handler):
        ident = request.headers.get("X-Nabu-Trace", "")
        path = request.path.removeprefix("/bridge/")
        step = request.headers.get("X-Nabu-Step", "")
        if path not in ROUTES or not TRACE_ID.fullmatch(ident) or step not in STEPS:
            return await handler(request)
        span = {"path": path, "events": [], "status": "error"}
        token = _current.set(span)
        started = monotonic()
        try:
            response = await handler(request)
            span["status"] = "returned" if response.status < 400 else "error"
            return response
        finally:
            _current.reset(token)
            span["elapsed_ms"] = duration((monotonic() - started) * 1000)
            self.entry(ident)["app"][int(step)] = span


def journal_fingerprint(row):
    fields = ("created", "conversation_id", "user_text", "assistant_text")
    return sha256(repr(tuple(row[field] for field in fields)).encode()).digest()


def conversation_groups(store, traces):
    """Join only active, still-matching journal rows when the dashboard is read."""
    ids = {trace["journal_link"][0] for trace in traces.items.values() if "journal_link" in trace}
    rows = {}
    if ids:
        markers = ",".join("?" for _ in ids)
        rows = {row["id"]: row for row in store.db.execute(
            f"SELECT id, created, conversation_id, user_text, assistant_text "
            f"FROM turns WHERE id IN ({markers})", tuple(ids))}
    groups = {}
    for ident, trace in reversed(traces.items.items()):
        journal_id, digest = trace.get("journal_link", (None, None))
        row = rows.get(journal_id)
        if row is not None and journal_fingerprint(row) != digest:
            row = None
        thread = row["conversation_id"] if row is not None else None
        key = ("conversation", thread) if thread not in (None, "", "None") else ("request", ident)
        groups.setdefault(key, []).append((ident, trace, row))
    return groups.values()


_PEM = re.compile(r"-----BEGIN [^-\r\n]*PRIVATE KEY-----.*?(?:-----END [^-\r\n]*PRIVATE KEY-----|\Z)", re.DOTALL)
_TOKENS = re.compile(r"(?i)\b(?:sk-[a-z0-9_-]{12,}|eyJ[a-z0-9_-]+\.[a-z0-9_-]+\.[a-z0-9_-]+)")
_CREDENTIAL = re.compile(
    r"(?i)(\b(?:bearer[ \t]+|(?:api[-_ ]?kulcs|api[-_ ]?key|jelsz[óo]|jelszavam|password|"
    r"bridge[-_ ]?token|supervisor[-_ ]?token|access[-_ ]?token|token)\s*[:=]\s*))"
    r"""(?:"[^"\r\n]*"|'[^'\r\n]*'|[^\s,;]+)"""
)


def redact_transcript(text, secrets):
    for secret in secrets:
        if isinstance(secret, str) and secret:
            text = text.replace(secret, "[kitakarva]")
    text = _PEM.sub("[kitakarva]", text)
    text = _TOKENS.sub("[kitakarva]", text)
    return _CREDENTIAL.sub(r"\1[kitakarva]", text)


def report(trace):
    def line(label, status, ms=None):
        timing = f" ({ms:g} ms)" if ms is not None else ""
        return f"{label} · {say(status)}{timing}"

    ha = trace.get("ha")
    reason = next((outcome for span in trace["app"].values() for kind, outcome, _ in span["events"]
                   if kind == "reason"), None)
    if reason == "scope_review_timeout":
        summary = "A memóriaírás ellenőrzése időtúllépés miatt megszakadt. Az írás el sem indult."
    elif reason == "candidate_truncated":
        summary = "A memóriaművelethez túl sok találat volt. Az írás el sem indult."
    elif reason == "fact_conflict":
        summary = "A régi és az új emlék ütközik. Az írás megerősítésre vár."
    elif ha:
        important = ("scope_review_timeout", "confirmation_required", "confirmation_pending",
                     "clarification_required", "pending", "needs_origin", "needs_destination",
                     "needs_time", "person_not_identified", "waze_unavailable", "route_unavailable",
                     "no_route", "unverified_event", "not_found", "partial", "error")
        last = ha["tools"][-1][1] if ha["tools"] else None
        summary = say(last if last in important else ha["outcome"])
    else:
        summary = "Az APP-hívás látszik, az Assist befejezése nem érkezett meg."
    lines = []
    if ha:
        if ha["upstream_ms"] is not None:
            lines.append(line("Assist-ügynök és eszközei", "returned", ha["upstream_ms"]))
        for tool, status in ha["tools"]:
            lines.append(line(TOOL_LABELS[tool], status))
    calls = ha["calls"] if ha else []
    for step in sorted(set(range(1, len(calls) + 1)) | trace["app"].keys()):
        span = trace["app"].get(step)
        if step <= len(calls):
            path, status, ms = calls[step - 1]
            lines.append(line("HA → APP: " + ROUTE_LABELS[path], status, ms))
        if span:
            lines.append(line("APP: " + ROUTE_LABELS[span["path"]], span["status"], span["elapsed_ms"]))
            for kind, status, ms in span["events"]:
                lines.append(line("  " + AI_LABELS.get(kind, {"database": "Adatbázis",
                                  "reason": "Ellenőrzés", "route": "Keresési út", "place": "Címkeresés"}.get(kind, "APP")), status, ms))
        else:
            lines.append("  Az APP nyomvonala nem érhető el.")
    if ha:
        if ha["elapsed_ms"] is not None:
            lines.append(line("Recall Assist-forduló a naplózás megkezdéséig", "returned", ha["elapsed_ms"]))
        lines.append(line("Beszélgetésnapló", trace["journal"]))
        if ha["truncated"]:
            lines.append("A nyomvonal elérte a lépések felső határát.")
    return summary, lines
