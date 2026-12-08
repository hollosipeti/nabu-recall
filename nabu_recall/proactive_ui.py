"""Read-only dashboard cache. Never used as operational configuration."""
import re
from datetime import datetime, timezone
from html import escape
from time import monotonic

MAX_ENTRIES = 16
STATUSES = ("pending", "triggered", "delivering", "submitted", "delivery_unknown",
            "delivery_blocked", "expired", "needs_review", "acknowledged", "cancelled")


def entity(value, domain):
    return isinstance(value, str) and len(value) <= 150 and re.fullmatch(domain + r"\.[a-z0-9_]+", value) is not None


def accept_snapshot(cache, value):
    """Validate a narrow schema; reject arbitrary text, locations and credentials."""
    if not isinstance(value, dict):
        raise ValueError("Invalid snapshot")
    fields = {"entry_id", "captured_at", "enabled", "delivery", "waze", "conversation",
              "voice_both", "voice_start", "voice_end", "buffers", "recipients",
              "satellites", "calendars", "counts"}
    if set(value) != fields:
        raise ValueError("Invalid snapshot fields")
    key = value["entry_id"]
    if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", key):
        raise ValueError("Invalid entry")
    captured = datetime.fromisoformat(value["captured_at"])
    if captured.tzinfo is None:
        raise ValueError("Missing timezone")
    if any(type(value[k]) is not bool for k in ("enabled", "delivery", "waze", "conversation", "voice_both")):
        raise ValueError("Invalid flags")
    for k in ("voice_start", "voice_end"):
        if not isinstance(value[k], str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value[k]):
            raise ValueError("Invalid time")
    buffers = value["buffers"]
    if not isinstance(buffers, dict) or set(buffers) != {"arrival_buffer", "preparation"} or any(type(n) is not int or not 0 <= n <= 120 for n in buffers.values()):
        raise ValueError("Invalid buffers")
    people = value["recipients"]
    if not isinstance(people, dict) or len(people) > 50 or any(not entity(p, "person") or (n != "" and not entity(n, "notify")) for p, n in people.items()):
        raise ValueError("Invalid recipients")
    for field, domain, limit in (("satellites", "assist_satellite", 20), ("calendars", "calendar", 100)):
        values = value[field]
        if not isinstance(values, list) or len(values) > limit or any(not entity(v, domain) for v in values):
            raise ValueError("Invalid entity list")
    counts = value["counts"]
    if counts is not None and (not isinstance(counts, dict) or any(k not in STATUSES or type(n) is not int or not 0 <= n <= 500 for k, n in counts.items()) or sum(counts.values()) > 500):
        raise ValueError("Invalid counts")
    if key not in cache and len(cache) >= MAX_ENTRIES:
        raise ValueError("Too many entries")
    if key in cache and captured < datetime.fromisoformat(cache[key][0]["captured_at"]):
        raise ValueError("Older snapshot")
    cache[key] = (value, monotonic())


def render_proactive(cache):
    parts = ['<nav><a href="./">Vissza az állapothoz</a></nav>',
             '<article><h2>Proactive Intelligence</h2><p>Csak olvasható HA-pillanatkép. A beállítások a Home Assistant integrációban módosíthatók. Ez nem élő kapcsolatjelző.</p></article>']
    if not cache:
        parts.append('<article><p class="warn">Még nem érkezett HA-pillanatkép. Futtasd a HA nabu_recall.proactive_refresh_snapshot műveletét, majd töltsd újra ezt az oldalt.</p></article>')
    for key, (data, received) in cache.items():
        age = max(0, int(monotonic() - received))
        parts.append('<article><h3>Integráció: ' + escape(key) + '</h3><p>Mintavétel: ' + escape(data["captured_at"]) + ' · ' + str(age) + ' másodperce érkezett.</p>')
        if age > 300:
            parts.append('<p class="warn">A pillanatkép régebbi, mint 5 perc; az aktuális állapot nincs igazolva. Frissítés: HA nabu_recall.proactive_refresh_snapshot.</p>')
        for field, label in (("enabled","Proaktív működés"),("delivery","Kézbesítés"),("waze","Waze"),("conversation","Párbeszéd"),("voice_both","Több hangasszisztens")):
            parts.append('<p>' + label + ': <strong>' + ("Engedélyezve" if data[field] else "Kikapcsolva") + '</strong></p>')
        parts.append('<h3>Utazási alapértékek</h3><p>Készülődés: %d perc · Érkezési tartalék: %d perc</p>' % (data["buffers"]["preparation"], data["buffers"]["arrival_buffer"]))
        parts.append('<h3>Hangasszisztensek</h3><p>' + escape(data["voice_start"]) + ' – ' + escape(data["voice_end"]) + '</p>')
        for index, target in enumerate(data["satellites"]):
            parts.append('<p>' + escape(target) + (' (elsődleges)' if index == 0 else '') + '</p>')
        parts.append('<h3>Telefonos célpontok</h3>')
        for person, target in data["recipients"].items():
            parts.append('<p>' + escape(person) + ' → ' + escape(target or "Nincs hozzárendelve") + '</p>')
        parts.append('<h3>Proaktív naptárak</h3>')
        for calendar in data["calendars"]:
            parts.append('<p>' + escape(calendar) + '</p>')
        parts.append('<h3>Feladatok állapota</h3>')
        counts = data["counts"]
        if counts is None:
            parts.append('<p>Nem elérhető (proaktív működés kikapcsolva).</p>')
        else:
            for status in STATUSES:
                parts.append('<p>' + status + ': ' + str(counts.get(status, 0)) + '</p>')
        parts.append('</article>')
    return "".join(parts)
