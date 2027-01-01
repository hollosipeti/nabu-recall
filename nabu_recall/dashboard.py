"""Ingress diagnostics with an independent password and gated maintenance."""
import hashlib
import hmac
import re
import os
import secrets
import shutil
import time
from aiohttp import web
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from contextlib import nullcontext

from fact_bridge import SPEAKER
from maintenance import memory_digest, MaintenanceConflict
from store import LEARNING_REVIEW, LEARNING_DISMISSED
from turn_trace import TRACE_ID, conversation_groups, redact_transcript, report

SESSION_AGE = 10 * 60  # Absolute lifetime since successful login, not idle timeout.

# Reuse the existing HA integration brand icon directly in the Ingress header.
# Data URL avoids extra network routes and works behind HA Supervisor Ingress.
BRAND_ICON_DATA_URI = "data:image/png;base64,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"

def _time(value):
    return datetime.fromtimestamp(value, timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if value else "—"

def _bytes(value):
    if value is None:
        return "nem elérhető"
    if value < 1024 * 1024:
        return "%.1f KiB" % (value / 1024)
    return "%.2f MiB" % (value / (1024 * 1024))

def storage_metrics(store):
    """Read filesystem sizes, never alter SQLite, WAL or memory records."""
    try:
        row = store.db.execute("PRAGMA database_list").fetchone()
        path = Path(row[2])
        if not path.is_file():
            return {"database": None, "free": None}
        files = [path, Path(str(path) + "-wal"), Path(str(path) + "-shm")]
        size = sum(p.stat().st_size for p in files if p.is_file())
        free = shutil.disk_usage(path.parent).free
        return {"database": size, "free": free}
    except (OSError, ValueError, IndexError, TypeError):
        return {"database": None, "free": None}

CSS = """
body{background:#101722;color:#e9eef8;font:15px system-ui,sans-serif;
 max-width:900px;margin:20px auto;padding:0 16px}
a{color:#59d9db}h1{color:#64dbd4}header{display:flex;align-items:center;gap:16px}
.brain{width:42px;height:42px;object-fit:contain;flex-shrink:0}.metrics{display:grid;grid-template-columns:repeat(2,1fr);gap:10px}
.metric,article{background:#1c2837;border:1px solid #304052;border-radius:12px;padding:14px}
.metric strong{display:block;font-size:27px;color:#7fe7df}
.metric span,small{color:#b3bdc9}
article{margin:12px 0;overflow-wrap:anywhere}nav{margin:18px 0;line-height:2}
p{white-space:pre-wrap}footer{color:#98a7b6;margin:24px 0}
input{background:#101722;color:#fff;border:1px solid #536171;padding:12px;
 border-radius:8px;width:100%;box-sizing:border-box;font-size:16px}
button{background:#59d9db;color:#10202b;padding:10px 18px;border:0;
 border-radius:8px;font-weight:bold;cursor:pointer}
.app-nav{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:baseline}
.app-nav details a{display:block}.app-nav summary{cursor:pointer;color:#59d9db}
.app-nav form{margin-left:auto}.memory-field{padding:10px 0;border-top:1px solid #304052}
.memory-field p{margin:0 0 4px}.memory-field summary{color:#b3bdc9;cursor:pointer}
input[type=checkbox]{width:auto;accent-color:#59d9db}button.danger{background:#ffb2a8}
form{max-width:380px} form.approvals{max-width:none} .warn{color:#ffb2a8}
"""

def _page(body, version, header="Nabu Recall — állapot"):
    return ("<!doctype html><html lang='hu'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            "<title>Nabu Recall</title><style>%s</style></head><body>"
            "<header><img class='brain' src='%s' alt='Nabu Recall ikon'><div><h1>%s</h1>"
            "<small>v%s · HAOS ingress · jelszóval védett diagnosztika</small>"
            "</div></header>%s</body></html>" %
            (CSS, BRAND_ICON_DATA_URI, escape(header), escape(str(version)), body))

def login_page(version, configured=True, failed=False):
    if not configured:
        content = ("<article><h2>A diagnosztika zárolva</h2><p>Állíts be "
                   "Web UI jelszót a Nabu Recall alkalmazás konfigurációjában "
                   "(dashboard_password), majd indítsd újra az alkalmazást.</p>"
                   "<p>A memória és a beszélgetőasszisztens ettől függetlenül működik."
                   "</p></article>")
    else:
        message = "<p class='warn'>Hibás jelszó vagy túl sok próbálkozás.</p>" if failed else ""
        content = ("<article><h2>Web UI belépés</h2>%s"
                   "<form method='post' action='./login'>"
                   "<label for='password'>Jelszó</label><p>"
                   "<input id='password' type='password' name='password' "
                   "autocomplete='current-password' required maxlength='256'></p>"
                   "<button type='submit'>Belépés</button></form></article>" % message)
    return _page(content, version)

def app_nav(prefix="./"):
    return (
        f'<nav class="app-nav" aria-label="Fő navigáció"><a href="{prefix}?tab=memories">Tartós emlékek</a>'
        f'<a href="{prefix}maintenance/journal">45 napos napló</a>'
        f'<a href="{prefix}maintenance">Memóriakezelés</a>'
        '<details><summary>Rendszer</summary>'
        f'<a href="{prefix}">Állapot</a><a href="{prefix}?tab=storage">Memória és tárhely</a>'
        f'<a href="{prefix}?tab=diagnostics">Mi történt?</a>'
        f'<a href="{prefix}?tab=key">API-kulcs</a></details>'
        f'<form action="{prefix}logout" method="post"><button>Kijelentkezés</button></form></nav>'
    )


def memory_rows(store, ids=None):
    columns = "m.id,m.fact,m.updated"
    source = "memories m"
    if store.fact_bridge is not None:
        columns += ",e.id AS entity_id,e.label,e.owner,f.property,f.value"
        source += (" LEFT JOIN fact_projection p ON p.memory_id=m.id AND p.opaque=0"
                   " LEFT JOIN fact f ON p.fact_id=f.id LEFT JOIN entity e ON f.entity_id=e.id")
    else:
        columns += ",NULL AS entity_id,NULL AS label,NULL AS owner,NULL AS property,NULL AS value"
    where = "" if ids is None else " WHERE m.id IN (" + ",".join("?" for _ in ids) + ")"
    return list(store.db.execute(f"SELECT {columns} FROM {source}{where} ORDER BY m.updated DESC,m.id DESC", ids or ()))


def memory_view(store, search, page_number, token):
    groups = {}
    for row in memory_rows(store):
        entity = row["entity_id"]
        key = ("entity", entity) if entity is not None else ("legacy", row["id"])
        groups.setdefault(key, []).append(row)
    phrase = search.strip().casefold()
    groups = [rows for rows in groups.values() if not phrase or any(
        phrase in row["fact"].casefold() or phrase == f'#{row["id"]}' for row in rows
    )]
    fields = {"workplace": "Munkahely", "workplace_of": "Munkahelye",
              "workplace_address": "Munkahely címe", "munkahelyi_cím": "Munkahely címe",
              "munkahelyi_cim": "Munkahely címe", "address": "Cím", "location": "Hely",
              "type": "Típus"}
    page_size = 20
    parts = ['<h2>Tartós emlékek</h2><form action="./" method="get">'
             '<input type="hidden" name="tab" value="memories">'
             f'<label>Keresés<input type="search" name="search" maxlength="120" value="{escape(search)}"></label>'
             '<button>Szűrés</button></form>']
    if token:
        parts.append('<form class="approvals" action="./memories/delete" method="post">'
                     f'<input type="hidden" name="csrf" value="{token}">')
    current = groups[page_number * page_size:(page_number + 1) * page_size]
    for rows in current:
        entity = rows[0]
        parts.append("<article>")
        if entity["entity_id"] is not None:
            owner = entity["owner"]
            title = f'{owner}: {entity["label"]}' if owner and owner != SPEAKER else entity["label"]
            parts.append(f'<h3>{escape(title)}</h3>')
        for row in rows:
            field = row["property"]
            caption = (f'<strong>{escape(fields.get(field, field.replace("_", " ").capitalize()))}</strong> · '
                       f'{escape(row["value"])}' if field else escape(row["fact"]))
            checkbox = (f'<input type="checkbox" name="memory_id" value="{row["id"]}"> '
                        if token else "")
            caption = f'<label>{checkbox}{caption}</label>' if checkbox else caption
            parts.append(f'<div class="memory-field"><p>{caption}</p>'
                         f'<details><summary>Részletek</summary><small>#{row["id"]} · '
                         f'{escape(_time(row["updated"]))}</small></details></div>')
        parts.append("</article>")
    if token:
        if current:
            parts.append('<button>Kijelöltek törlése</button> <button type="reset">Kijelölés törlése</button>'
                         '<p>Egyszerre legfeljebb 20 emlékmező jelölhető ki.</p>')
        parts.append("</form>")
    if not current:
        parts.append("<p>Nincs találat.</p>")
    for index, label in ((page_number - 1, "← Előző oldal"), (page_number + 1, "Következő oldal →")):
        if 0 <= index and index * page_size < len(groups):
            url = urlencode({"tab": "memories", "search": search, "page": index})
            parts.append(f'<a href="./?{escape(url)}">{label}</a> ')
    return "".join(parts)


def learning_review_form(store, row, review_token, prefix="./", journal=False):
    fingerprint = store._fingerprint(row).hex()
    return (f'<form method="post" action="{prefix}learning-review">'
            f'<input type="hidden" name="row" value="{row["id"]}">'
            f'<input type="hidden" name="fingerprint" value="{fingerprint}">'
            f'<input type="hidden" name="csrf" value="{review_token(row["id"], fingerprint)}">'
            + ('<input type="hidden" name="view" value="journal">' if journal else "")
            + '<button name="action" value="retry">Újrapróbálás</button> '
            '<button name="action" value="dismiss">Tanulás elvetése</button></form>')


def trace_view(store, traces):
    body = '<h2>Mi történt?</h2>'
    if not traces or not traces.items:
        return body + "<p>Még nincs kérésnyomvonal.</p>"
    for index, group in enumerate(conversation_groups(store, traces)):
        ident, latest, row = group[0]
        question = row["user_text"].strip() if row is not None else ""
        heading = question[:120] + ("…" if len(question) > 120 else "") if question else report(latest)[0]
        opened = " open" if index == 0 else ""
        body += (f'<article><details{opened}><summary>{escape(_time(latest["time"]))} · '
                 f'{escape(heading)}</summary>')
        for _, trace, turn in reversed(group):
            summary, lines = report(trace)
            body += f'<section><h3>{escape(_time(trace["time"]))}</h3>'
            if turn is not None:
                body += (f'<p><strong>Kérés</strong><br>{escape(turn["user_text"])}</p>'
                         f'<p><strong>Válasz</strong><br>{escape(turn["assistant_text"] or "—")}</p>')
            else:
                body += "<p>A kapcsolódó naplóbejegyzés nem érhető el.</p>"
            body += f'<p><strong>{escape(summary)}</strong></p><ol>'
            body += "".join(f"<li>{escape(text)}</li>" for text in lines)
            body += "</ol></section>"
        body += (f'</details><p><a href="./diagnostics/{ident}" download>Hibajelentés letöltése</a></p>'
                 '</article>')
    return body


def render(store, state, tab="memories", review_token=None,
           search="", page_number=0, memory_token=None, notice=""):
    stats = store.statistics()
    title = "Nabu Recall — állapot"
    nav = app_nav()
    body = f'<p role="status">{escape(notice)}</p>' if notice else ""
    if tab == "memories":
        body += memory_view(store, search, page_number, memory_token)
    elif tab == "turns":
        review_rows = store.learning_review() if review_token is not None else []
        items = store.recent_turns(35)
        statuses = {0: "feldolgozásra vár", 1: "feldolgozva", LEARNING_REVIEW: "tanulás: átnézendő",
                    LEARNING_DISMISSED: "tanulás: elvetve"}
        body = ("<h2>Tanuláshoz átnézendő beszélgetések</h2>"
                + "".join(f'<article><small>#{row["id"]} · {escape(_time(row["created"]))}</small>'
                          f'<p>{escape(row["user_text"][:2000])}</p>{learning_review_form(store, row, review_token)}</article>'
                          for row in review_rows)) if review_rows else ""
        body += "<h2>Legutóbbi beszélgetések (maximum 35)</h2>" + (
            "".join("<article><small>#%d · %s · %s</small><p><b>Kérdés:</b> %s</p>"
                    "<p><b>Válasz:</b> %s</p></article>" %
                    (x["id"], escape(_time(x["created"])),
                     statuses.get(x["processed"], "ismeretlen állapot"),
                     escape(x["user_text"][:2000]), escape(x["assistant_text"][:2000]))
                    for x in items) or "<p>Nincs naplóbejegyzés.</p>")
    elif tab == "audit":
        audit = store.journal_integrity_summary()
        preview = store.journal_cleanup_preview()
        body = (
            "<h2>Naplóellenőrzés — csak előnézet</h2>"
            "<article><p>Hiányos sor: az asszisztens válasza üres, vagy csak szóközökből áll.</p>"
            "<p>A nézet kizárólag SELECT lekérdezést végez; nem töröl, nem javít.</p>"
            "<p><b>Összes napló:</b> %d</p>"
            "<p><b>Teljes kérdés–válasz:</b> %d</p>"
            "<p><b>Hiányzó válasz:</b> %d</p>"
            "<p><b>Ebből feldolgozott:</b> %d</p>"
            "<p><b>Ebből feldolgozásra vár:</b> %d</p>"
            "<p><b>Legfeljebb 20 érintett ID:</b> %s</p></article>"
            "<article><h3>Tartós emlékek forráshivatkozásai</h3>"
            "<p><b>Hiányos naplóhoz kötött emlékek:</b> %d</p>"
            "<p><b>Hivatkozott hiányos naplóbejegyzések:</b> %d</p>"
            "<p><b>Feldolgozott, hiányos, nem hivatkozott naplók:</b> %d</p>"
            "<p><b>Már hiányzó naplóra hivatkozó emlékek:</b> %d</p>"
            "<article><h3>Előzetes tisztítási besorolás</h3>"
            "<p><b>Feldolgozatlan: </b>%d (nem tisztítható)</p>"
            "<p><b>Tartós emlék forrása: </b>%d (forrásmegőrzést igényel)</p>"
            "<p><b>Feldolgozott, közvetlen hivatkozás nélkül: </b>%d (felülvizsgálandó)</p>"
            "<p><b>Minták — feldolgozatlan:</b> %s</p>"
            "<p><b>Minták — hivatkozott:</b> %s</p>"
            "<p><b>Minták — hivatkozás nélkül:</b> %s</p>"
            "<p>Ez nem törlési javaslat. A nem hivatkozott bejegyzések "
            "a beszélgetési előzmény miatt továbbra is hasznosak lehetnek.</p></article>"
            "<p><b>Legfeljebb 20 hivatkozott napló ID:</b> %s</p>"
            "<p>A nem hivatkozott bejegyzések sem automatikusan törölhetők; "
            "beszélgetési kontextust tartalmazhatnak.</p></article>"
            "<article><p><b>NINCS VÉGREHAJTÁS.</b> Tisztítás előtt konzisztens "
            "SQLCipher mentés és a recall.key megőrzése szükséges. A tartós emlékek "
            "source_turn hivatkozásait külön ellenőrizni kell.</p></article>"
            % (audit["total"], audit["complete"], audit["missing"],
               audit["missing_processed"], audit["missing_pending"],
               ", ".join("#%d" % x for x in audit["sample_missing_ids"]) or "—",
               audit["referenced_memories"], audit["referenced_turns"],
               audit["unreferenced_processed"], audit["orphan_sources"],
               preview["pending"]["count"],
               preview["linked"]["count"],
               preview["unlinked"]["count"],
               ", ".join("#%d" % x for x in preview["pending"]["sample_ids"]) or "—",
               ", ".join("#%d" % x for x in preview["linked"]["sample_ids"]) or "—",
               ", ".join("#%d" % x for x in preview["unlinked"]["sample_ids"]) or "—",
               ", ".join("#%d" % x for x in audit["sample_referenced_ids"]) or "—")
        )
    elif tab == "diagnostics":
        body = trace_view(store, state.get("request_traces"))
        events = state.get("diagnostics", [])[-30:]
        body += "<details><summary>Korábbi APP memóriadiagnosztika</summary>" + (
            "".join("<article><p>AI művelet: %s · Python: %s · ok: %s · végrehajtás: %s</p>"
                    "<p>Várakozás: %.1f ms · AI: %.1f ms · ellenőrzés: %.1f ms · DB: %.1f ms</p></article>" %
                    (escape(str(e["operation"])), escape(str(e["validation"])),
                     escape(str(e["reason"])), escape(str(e["execution"])),
                     e["lock_ms"], e["ai_ms"], e["validation_ms"], e["db_ms"])
                    for e in reversed(events)) or "<p>Még nincs művelet.</p>") + "</details>"
    elif tab == "key":
        body = ("<h2>APP API-kulcs</h2><p>%s</p>"
                "<form method='post' action='./key'><label for='new_key'>Új API-kulcs</label>"
                "<input type='password' id='new_key' name='new_key' autocomplete='new-password' required>"
                "<input type='hidden' name='csrf' value='%%CSRF%%'>"
                "<button type='submit'>Kulcs mentése / cseréje</button></form>" %
                ("Beállítva; az érték nem olvasható vissza." if state.get("key_configured")
                 else "Még nincs beállítva."))
    elif tab == "storage":
        disk = storage_metrics(store)
        body = ("<h2>Memória és tárhely</h2><div class='metrics'>"
                "<div class='metric'><strong>%d</strong><span>Tartós emlék</span></div>"
                "<div class='metric'><strong>%d</strong><span>45 napos naplóbejegyzés</span></div>"
                "<div class='metric'><strong>%s</strong><span>Adatbázis + WAL/SHM</span></div>"
                "<div class='metric'><strong>%s</strong><span>Szabad tárhely</span></div>"
                "</div><article><p>A tartós emlékeknek nincs rögzített darabszámkorlátja. "
                "A szabad hely a teljes adatpartícióra vonatkozik, nem külön "
                "Nabu Recall-kvóta. A méretek tájékoztató adatok.</p></article>" %
                (stats["memories"], stats["turns"],
                 escape(_bytes(disk["database"])),
                 escape(_bytes(disk["free"]))))
    else:
        body = "<h2>Utolsó visszakeresés</h2><article>%s</article>" % escape(
            state.get("last_recall", "Még nem történt visszakeresés."))
        body += "<h2>Utolsó AI-feldolgozás</h2><article>%s</article>" % escape(
            state.get("last_learn", "Még nem történt feldolgozás."))
        usage = state.get("token_usage", {})
        body += "<h2>APP OpenAI tokenfogyasztás (indítás óta)</h2>"
        body += "<p>Csak a Nabu Recall APP sikeres API-válaszai; a HA OpenAI ügynök fogyasztása nincs benne.</p>"
        for operation, row in sorted(usage.items()):
            body += "<article>%s: %d hívás, %d bemeneti, %d kimeneti token; %d usage nélküli válasz</article>" % (escape(operation), row["calls"], row["input"], row["output"], row["unreported"])
        body += "<p>A napló szó szerinti, és 45 nap után törlődik. "
        body += "A tartós emlékek ettől függetlenül megmaradnak.</p>"
    summary = "".join(
        "<div class='metric'><strong>%s</strong><span>%s</span></div>" % (v, label)
        for v,label in [(stats["turns"], "Naplózott párbeszéd"),
                        (stats["pending"], "Feldolgozatlan"),
                        (stats["memories"], "Tartós emlék"),
                        (45, "Megőrzés (nap)")])
    activity = " data-activity='%d,%d,%d'" % state["activity"]() if "activity" in state else ""
    content = ("<section class='metrics'%s>%s</section>%s<main>%s</main>"
               "<footer>A tartalomhoz Home Assistant bejelentkezés és "
               "külön Nabu Recall Web UI jelszó szükséges. "
               "A tanulás újrapróbálása az APP OpenAI-feldolgozását használja.</footer>" %
               (activity, summary, nav, body))
    return _page(content, state.get("version", "ismeretlen"), title)

def _signed_session(key, now=None):
    expiry = int(time.time() if now is None else now) + SESSION_AGE
    stamp = str(expiry)
    signature = hmac.new(key, stamp.encode(), hashlib.sha256).hexdigest()
    return stamp + "." + signature

def _valid_session(value, key, now=None):
    try:
        stamp, signature = value.split(".", 1)
        if not stamp.isdecimal() or len(stamp) > 12:
            return False
        if int(stamp) <= int(time.time() if now is None else now):
            return False
        expected = hmac.new(key, stamp.encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected)
    except (TypeError, ValueError, AttributeError):
        return False

def create_dashboard(store, state, password=None, ai=None, lock=None, vault=None, replace_key=None,
                     ai_getter=None, developer_mode=False, clear_test_memory=None, retry_learning=None):
    """HA ingress restriction plus independent fail-closed password session."""
    password = password if password is not None else os.getenv("DASHBOARD_PASSWORD", "")
    key = secrets.token_bytes(32)  # Restart revokes all web sessions.
    attempts = []

    def headers(response):
        response.headers.update({
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "SAMEORIGIN",
            "Content-Security-Policy": (
                "default-src 'none'; img-src data:; style-src 'unsafe-inline'; "
                "form-action 'self'; base-uri 'none'; frame-ancestors 'self'")})
        return response

    @web.middleware
    async def ingress_only(request, handler):
        if request.remote not in ("172.30.32.2", "127.0.0.1", "::1"):
            raise web.HTTPForbidden()
        return await handler(request)

    def authorized(request):
        return bool(password) and _valid_session(
            request.cookies.get("recall_ui", ""), key)

    def csrf(request, purpose="key"):
        return hmac.new(key, (request.cookies.get("recall_ui", "") + ":" + purpose).encode(),
                        hashlib.sha256).hexdigest()

    async def home(request):
        if not authorized(request):
            return headers(web.Response(
                text=login_page(state.get("version"), bool(password)),
                content_type="text/html"))
        tab = request.query.get("tab", "")
        search = request.query.get("search", "")
        try:
            page_number = int(request.query.get("page", "0")) if tab == "memories" else 0
            if len(search) > 120 or not 0 <= page_number <= 100000:
                raise ValueError()
        except ValueError:
            raise web.HTTPBadRequest(text="Érvénytelen keresés vagy oldalszám.")
        page = render(store, state, tab,
                      review_token=lambda row, fingerprint: csrf(request, f"learning-review:{row}:{fingerprint}"),
                      search=search, page_number=page_number,
                      memory_token=csrf(request, "memory-delete") if developer_mode else None,
                      notice="A kijelölt tartós emlékek törölve." if developer_mode and
                      request.query.get("deleted") == "yes" and tab == "memories" else "")
        if developer_mode and request.query.get("reset") == "done":
            page = page.replace("<main>", '<main><p role="status">A tesztmemória törlése sikerült.</p>', 1)
        if tab == "key":
            page = page.replace("%CSRF%", csrf(request))
        return headers(web.Response(text=page, content_type="text/html"))

    async def download_trace(request):
        if not authorized(request):
            raise web.HTTPForbidden()
        ident = request.match_info["trace_id"]
        traces = state.get("request_traces")
        if not traces or not TRACE_ID.fullmatch(ident) or ident not in traces.items:
            raise web.HTTPNotFound()
        group = next(group for group in conversation_groups(store, traces)
                     if any(item[0] == ident for item in group))
        model = ai_getter() if ai_getter is not None else ai
        credentials = (password, os.getenv("BRIDGE_TOKEN"), getattr(model, "key", None))
        content = ["Nabu Recall – műveleti nyomvonal"]
        for _, trace, turn in reversed(group):
            content.extend(("", _time(trace["time"])))
            if developer_mode and turn is not None:
                content.extend(("Kérés: " + redact_transcript(turn["user_text"], credentials),
                                "Válasz: " + redact_transcript(turn["assistant_text"], credentials)))
            summary, lines = report(trace)
            content.extend((summary, *lines))
        response = web.Response(text="\n".join(content) + "\n", content_type="text/plain")
        response.headers["Content-Disposition"] = 'attachment; filename="nabu-recall-muvelet.txt"'
        return headers(response)

    async def resolve_review(request):
        if not authorized(request):
            raise web.HTTPForbidden()
        form = await request.post()
        row, fingerprint = form.get("row", ""), form.get("fingerprint", "")
        action, supplied = form.get("action"), form.get("csrf", "")
        if (not isinstance(row, str) or not re.fullmatch(r"[1-9][0-9]{0,18}", row)
                or int(row) > 2**63 - 1
                or not isinstance(fingerprint, str) or not re.fullmatch(r"[a-f0-9]{64}", fingerprint)
                or not isinstance(supplied, str) or action not in ("retry", "dismiss")):
            raise web.HTTPBadRequest(text="Hibás űrlap.")
        if not hmac.compare_digest(supplied, csrf(request, f"learning-review:{row}:{fingerprint}")):
            raise web.HTTPForbidden()
        retry = action == "retry"
        if lock is None:
            changed = store.resolve_learning_review(int(row), fingerprint, retry)
        else:
            async with lock:
                changed = store.resolve_learning_review(int(row), fingerprint, retry)
        if not changed:
            raise web.HTTPConflict(text="Ez a naplósor már nem átnézendő. Frissítsd az oldalt.")
        if retry and retry_learning is not None:
            retry_learning()
        return headers(web.HTTPSeeOther(location="./maintenance/journal?review=1"
                                        if form.get("view") == "journal" else "./?tab=turns"))

    async def delete_memories(request):
        if not developer_mode or not authorized(request):
            raise web.HTTPForbidden()
        form = await request.post()
        if not hmac.compare_digest(str(form.get("csrf", "")).encode(), csrf(request, "memory-delete").encode()):
            raise web.HTTPForbidden()
        selected = form.getall("memory_id", [])
        if (not 1 <= len(selected) <= 20 or len(set(selected)) != len(selected)
                or any(not re.fullmatch(r"[1-9][0-9]{0,18}", item)
                       or int(item) > 2**63 - 1 for item in selected)):
            raise web.HTTPBadRequest(text="Jelölj ki 1–20 tartós emlékmezőt.")
        ids = sorted(map(int, selected))
        async with lock if lock is not None else nullcontext():
            try:
                digest = memory_digest(store, ids)
            except MaintenanceConflict:
                raise web.HTTPConflict(text="A kijelölés megváltozott. Válaszd ki újra az emlékeket.") from None
            rows = memory_rows(store, ids)
            signature = csrf(request, f'memory-confirm:{ids}:{digest}:{[tuple(row) for row in rows]}')
            confirmation = form.get("confirm")
            if confirmation is not None:
                if not hmac.compare_digest(str(confirmation).encode(), signature.encode()):
                    raise web.HTTPConflict(text="Az emlékek megváltoztak. Ellenőrizd újra a kijelölést.")
                operations = []
                for row in rows:
                    words = re.findall(r"\w+", row["label"] or row["fact"])
                    operations.append({"action": "delete", "id": row["id"], "before": row["fact"],
                                       "anchor": max(words, key=len, default=row["fact"]),
                                       "owner": row["owner"] if row["owner"] != SPEAKER else None,
                                       "value": row["value"]})
                store.apply_confirmed_batch(operations)
                return headers(web.HTTPSeeOther(location="../?tab=memories&deleted=yes"))

        body = app_nav("../") + '<h2>A kijelölt emlékek törlésének ellenőrzése</h2><ul>'
        body += "".join(f'<li>#{row["id"]} · {escape(row["fact"])}</li>' for row in rows)
        body += ('</ul><p>A felsorolt emlékmezők törlődnek a tartós memóriából.</p>'
                 '<form method="post" action="./delete">'
                 f'<input type="hidden" name="csrf" value="{csrf(request, "memory-delete")}">'
                 f'<input type="hidden" name="confirm" value="{signature}">')
        body += "".join(f'<input type="hidden" name="memory_id" value="{item}">' for item in ids)
        body += ('<button class="danger">Kijelöltek törlésének megerősítése</button> '
                 '<a href="../?tab=memories">Mégse</a></form>')
        return headers(web.Response(text=_page(body, state.get("version", "?")), content_type="text/html"))

    async def reset_page(request):
        if not developer_mode or clear_test_memory is None or not authorized(request):
            raise web.HTTPForbidden()
        body = (
            '<nav><a href="../maintenance">Vissza a memóriakezeléshez</a></nav>'
            '<h2>Fejlesztői tesztmemória törlése</h2>'
            '<article><p>A tartós és forgó memória, a függő tanulási adatok, '
            'valamint a visszaállításhoz és ismétléshez tárolt emlékadatok '
            'végleg törlődnek. A beállítások és kulcsok megmaradnak.</p>'
            '<form method="post" action="./reset">'
            '<input type="hidden" name="csrf" value="%s">'
            '<input type="hidden" name="confirm" value="yes">'
            '<button class="danger" type="submit">Teljes tesztmemória törlése</button>'
            '</form></article>' % escape(csrf(request, "reset"), quote=True))
        return headers(web.Response(text=_page(body, state.get("version", "ismeretlen")),
                                    content_type="text/html"))

    async def reset_execute(request):
        if not developer_mode or clear_test_memory is None or not authorized(request):
            raise web.HTTPForbidden()
        form = await request.post()
        supplied = form.get("csrf", "")
        if (not isinstance(supplied, str) or
                not hmac.compare_digest(supplied, csrf(request, "reset")) or
                form.get("confirm") != "yes"):
            raise web.HTTPForbidden()
        try:
            await clear_test_memory()
        except Exception:
            raise web.HTTPInternalServerError(text="A tesztmemória törlése sikertelen.") from None
        response = web.HTTPSeeOther(location="../?tab=memories&reset=done")
        return headers(response)

    async def set_key(request):
        if not authorized(request) or vault is None or replace_key is None:
            raise web.HTTPForbidden()
        form = await request.post()
        value = form.get("new_key", "")
        supplied = form.get("csrf", "")
        if (not isinstance(supplied, str) or not hmac.compare_digest(supplied, csrf(request))
                or not isinstance(value, str) or not 1 <= len(value) <= 4096):
            raise web.HTTPBadRequest(text="Hibás űrlap.")
        try:
            if lock is None:
                replace_key(value)
            else:
                async with lock:
                    replace_key(value)
            state["key_configured"] = True
        except Exception:
            raise web.HTTPInternalServerError(text="A kulcs mentése sikertelen.") from None
        response = web.HTTPSeeOther(location="./?tab=key")
        return headers(response)

    async def login(request):
        if not password:
            return headers(web.Response(
                text=login_page(state.get("version"), False),
                content_type="text/html", status=403))
        now = time.monotonic()
        attempts[:] = [x for x in attempts if now - x < 60]
        if len(attempts) >= 10:
            return headers(web.Response(
                text=login_page(state.get("version"), True, True),
                content_type="text/html", status=429))
        try:
            form = await request.post()
            supplied = form.get("password", "")
        except (ValueError, web.HTTPException):
            supplied = ""
        if not isinstance(supplied, str) or not hmac.compare_digest(
                supplied.encode("utf-8")[:1024], password.encode("utf-8")):
            attempts.append(now)
            return headers(web.Response(
                text=login_page(state.get("version"), True, True),
                content_type="text/html", status=401))
        attempts.clear()
        response = web.HTTPSeeOther(location="./")
        response.set_cookie("recall_ui", _signed_session(key),
                            max_age=SESSION_AGE, httponly=True,
                            samesite="Strict", path="/")
        headers(response)
        return response

    async def logout(request):
        response = web.HTTPSeeOther(location="./")
        response.del_cookie("recall_ui", path="/")
        headers(response)
        return response

    app = web.Application(middlewares=[ingress_only], client_max_size=4096)
    app.router.add_get("/", home)
    app.router.add_get("/diagnostics/{trace_id}", download_trace)
    app.router.add_post("/login", login)
    app.router.add_post("/logout", logout)
    app.router.add_post("/key", set_key)
    app.router.add_post("/learning-review", resolve_review)
    app.router.add_post("/memories/delete", delete_memories)
    app.router.add_get("/developer/reset", reset_page)
    app.router.add_post("/developer/reset", reset_execute)
    from maintenance_ui import setup_maintenance
    setup_maintenance(app, store, state, key, authorized, headers, _page,
                      ai_getter if ai_getter is not None else ai, lock, developer_mode,
                      clear_test_memory is not None, csrf)
    return app
