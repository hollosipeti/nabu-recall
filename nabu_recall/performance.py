"""Bounded, process-local APP metrics. No transcript, persistence or network IO."""
from collections import deque
from math import ceil, isfinite
from statistics import median

SAMPLE_LIMIT = 512
STAGES = {
    "recall_total": "Memóriakeresés – teljes APP idő",
    "api_search_terms": "AI keresőkifejezések",
    "api_intent_plan": "AI szemantikai művelettervezés",
    "semantic_turn_total": "Szemantikai művelet – teljes APP idő",
    "intent_preview_total": "Szemantikai előnézet – teljes APP idő",
    "api_recall": "AI emlékkiválasztás",
    "manage_total": "Memóriaművelet – teljes APP idő",
    "api_manage": "AI memóriaművelet",
    "learning_total": "Háttértanulás – teljes ciklus",
    "api_learn": "AI tanulás",
    "api_maintenance": "AI karbantartás",
    "learning_lock_wait": "Tanulási zárolás – várakozás",
    "learning_lock_hold": "Tanulási zárolás – tartás",
    "manage_lock_wait": "Memóriaművelet – zárolás várakozása",
    "manage_lock_hold": "Memóriaművelet – zárolás tartása",
}
ROUTES = {
    "live_skip": "Élő kérés – memória-AI kihagyva",
    "local_preference": "Helyi preferencia – memória-AI kihagyva",
    "searched_preference": "Preferencia keresés után",
    "semantic_search_terms": "Szemantikai keresőkifejezések újrafelhasználva",
    "no_candidates": "Keresés után nincs jelölt",
    "selected_context": "Kiválasztás után van kontextus",
    "selected_empty": "Kiválasztás után üres kontextus",
    "unavailable": "AI nincs konfigurálva vagy nem elérhető",
}


class Performance:
    """Single event loop; constant work per observation, sort only on UI read."""

    def __init__(self):
        self._rows = {stage: [deque(maxlen=SAMPLE_LIMIT), 0, 0] for stage in STAGES}
        self._routes = dict.fromkeys(ROUTES, 0)

    def record(self, stage, ms, status):
        # Telemetry must not interfere with the request or hide its exception.
        try:
            row = self._rows.get(stage)
            if row is None or not isfinite(ms) or ms < 0:
                return
            row[0].append(ms)
            row[1] += 1
            row[2] += int(status == "error")
        except Exception:
            pass

    def route(self, name):
        try:
            if name in self._routes:
                self._routes[name] += 1
        except Exception:
            pass

    def snapshot(self):
        rows = {}
        for stage, (samples, count, errors) in self._rows.items():
            values = sorted(samples)
            n = len(values)
            rows[stage] = {
                "count": count, "errors": errors, "samples": n,
                "median": median(values) if n else None,
                "p95": values[ceil(n * .95) - 1] if n else None,
                "mean": sum(values) / n if n else None,
                "max": values[-1] if n else None,
            }
        return {"stages": rows, "routes": self._routes.copy()}


PERFORMANCE = Performance()
