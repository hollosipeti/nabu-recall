"""Read-only ingress diagnostics, with an independent password gate."""
import hashlib
import hmac
import os
import secrets
import shutil
import time
from aiohttp import web
from proactive_ui import render_proactive
from proactive_config_ui import render_editor, parse_form
from proactive_tasks_ui import render_tasks, parse_task_form, page_link, LABELS
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from performance import STAGES, ROUTES, SAMPLE_LIMIT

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
form{max-width:380px} form.approvals{max-width:none} .warn{color:#ffb2a8}

.performance .perf-export{display:inline-block;padding:8px 12px;border:1px solid #59d9db;border-radius:8px;text-decoration:none;font-weight:600}
.performance .perf-summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}
.performance .metric{padding:10px;min-width:0}
.performance .metric strong{font-size:clamp(18px,2.7vw,25px);font-variant-numeric:tabular-nums}
.performance .metric span{font-size:12px}
.performance h2{margin:12px 0 8px}.performance h3{margin:14px 0 6px;font-size:15px}
.performance .perf-note{font-size:12px;color:#b3bdc9;line-height:1.45;margin:8px 0}
.performance .perf-scroll{overflow-x:auto;border:1px solid #304052;border-radius:8px}
.performance table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
.performance th,.performance td{padding:7px 9px;border-bottom:1px solid #304052;text-align:right;white-space:nowrap}
.performance th:first-child,.performance td:first-child{text-align:left;white-space:normal}
.performance thead{background:#1c2837;color:#b3bdc9}
.performance tr:last-child td{border-bottom:0}
.performance details{margin:8px 0;border:1px solid #304052;border-radius:8px;padding:8px 10px}
.performance summary{cursor:pointer;font-weight:600;line-height:1.6}
.performance .perf-routes{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:5px 12px;font-size:13px}
.performance .perf-routes dt,.performance .perf-routes dd{margin:0}
.performance .perf-routes dd{text-align:right;font-variant-numeric:tabular-nums}
@media(max-width:600px){.performance .perf-summary{grid-template-columns:repeat(2,minmax(0,1fr))}.performance th,.performance td{padding:6px}.performance table{font-size:12px}}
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

def performance_report(state):
    """Read-only UTF-8 snapshot; never include transcript, identity or credentials."""
    source = state.get("performance")
    snapshot = source.snapshot() if source is not None else {"stages": {}, "routes": {}}
    stages, routes = snapshot["stages"], snapshot["routes"]
    usage = state.get("token_usage", {})
    lines = [
        "Nabu Recall – teljes APP teljesítményjelentés",
        "Verzió: " + str(state.get("version", "ismeretlen")),
        "Export UTC: " + datetime.now(timezone.utc).isoformat(timespec="seconds"),
        f"Indítás óta; idők ms-ban, műveletenként az utolsó {SAMPLE_LIMIT} mintából.",
        "Nincs HA upstream, STT/TTS vagy teljes Assist idő; átfedő idők nem összegezhetők.",
        "Újraindításkor nullázódik. Üres kontextus nem bizonyít felesleges keresést.",
        "Hiba: a mérőből kiszökő kivétel; kezelt recall hibák az útvonalaknál.",
        "",
        "stage\tcount\terrors\tsamples\tmean_ms\tmedian_ms\tp95_ms\tmax_ms",
    ]
    def fmt(value):
        return "—" if value is None else "%.3f" % value
    for stage in STAGES:
        row = stages.get(stage, {})
        lines.append("\t".join([stage, *(str(row.get(k, 0)) for k in ("count", "errors", "samples")),
                               *(fmt(row.get(k)) for k in ("mean", "median", "p95", "max"))]))
    total_routes = sum(routes.get(key, 0) for key in ROUTES if key != "semantic_search_terms")
    skipped = routes.get("live_skip", 0) + routes.get("local_preference", 0)
    ratio = f"{100 * skipped / total_routes:.1f}%" if total_routes else "—"
    lines += ["", f"Memória-AI kihagyása: {ratio} ({skipped}/{total_routes})", "route\tcount"]
    for key in ROUTES:
        lines.append(f"{key}\t{routes.get(key, 0)}")
    lines += ["", "APP tokenek: provider által jelentett, HA upstream és sikertelen HTTP nélkül.",
              "operation\tresponses\tinput\toutput\tunreported"]
    operations = [stage[4:] for stage in STAGES if stage.startswith("api_")]
    for op in operations:
        row = usage.get(op, {})
        lines.append("\t".join([op, *(str(row.get(k, 0)) for k in ("calls", "input", "output", "unreported"))]))
    attempts = sum(stages.get("api_" + op, {}).get("count", 0) for op in operations)
    errors = sum(stages.get("api_" + op, {}).get("errors", 0) for op in operations)
    tokens = sum(usage.get(op, {}).get("input", 0) + usage.get(op, {}).get("output", 0) for op in operations)
    lines += ["", f"APP AI-hívások: {attempts}", f"AI-hibák: {errors}", f"Jelentett tokenek: {tokens}"]
    return "\n".join(lines) + "\n"


def render_performance(state):
    source = state.get("performance")
    snapshot = source.snapshot() if source is not None else {"stages": {}, "routes": {}}
    stages, routes = snapshot["stages"], snapshot["routes"]
    usage = state.get("token_usage", {})

    def fmt(value):
        return "—" if value is None else "%.3f" % (value / 1000)

    def number(value):
        return f"{value:,}".replace(",", " ")

    def table(headers, rows, label):
        return ('<div class="perf-scroll" role="region" tabindex="0" aria-label="%s">'
                '<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>'
                % (escape(label), "".join('<th scope="col">%s</th>' % escape(h) for h in headers),
                   "".join("<tr>" + "".join(
                       ('<th scope="row">%s</th>' if i == 0 else "<td>%s</td>") % escape(str(v))
                       for i, v in enumerate(row)) + "</tr>" for row in rows)))

    def timing_rows(keys):
        for key in keys:
            row = stages.get(key, {})
            yield (STAGES[key], row.get("count", 0), fmt(row.get("mean")),
                   fmt(row.get("median")), fmt(row.get("p95")), fmt(row.get("max")),
                   row.get("samples", 0), row.get("errors", 0))

    def details(title, content):
        return "<details><summary>%s</summary>%s</details>" % (escape(title), content)

    recall = stages.get("recall_total", {})
    api_attempts = sum(row.get("count", 0) for key, row in stages.items() if key.startswith("api_"))
    api_errors = sum(row.get("errors", 0) for key, row in stages.items() if key.startswith("api_"))
    tokens = sum(row["input"] + row["output"] for row in usage.values())
    route_count = sum(routes.get(key, 0) for key in ROUTES if key != "semantic_search_terms")
    skipped = routes.get("live_skip", 0) + routes.get("local_preference", 0)
    skip_label = f"{100 * skipped / route_count:.1f}%" if route_count else "—"
    body = ('<section class="performance"><h2>Teljesítmény – APP</h2>'
            '<p><a class="perf-export" href="./?tab=performance&amp;format=txt" download="nabu_recall_performance.txt">Teljes jelentés letöltése (.txt)</a></p>'
            '<div class="perf-summary">')
    for value, label in ((fmt(recall.get("mean")) + " s" if recall.get("mean") is not None else "—",
                          "Recall átlag"),
                         (number(api_attempts), "APP AI-hívások"),
                         (number(api_errors), "AI-hibák"),
                         (number(tokens), "Jelentett tokenek")):
        body += '<div class="metric"><strong>%s</strong><span>%s</span></div>' % (escape(value), escape(label))
    body += ('</div><p class="perf-note">Memória-AI kihagyása: <strong>%s</strong> (%d/%d APP recall útvonal). '
             'Indítás óta; idők az utolsó %d mintából műveletenként. Frissítés: oldal újratöltése.</p>'
             % (skip_label, skipped, route_count, SAMPLE_LIMIT))
    headers = ("Művelet", "Db", "Átlag", "Medián", "p95", "Max.", "Minta", "Hiba")
    primary = ("recall_total", "api_search_terms", "api_recall", "api_learn")
    body += "<h3>Feldolgozási idők (s)</h3>" + table(headers, timing_rows(primary), "Fő mérési adatok")
    body += details("További idők és zárolások",
                    table(headers, timing_rows(key for key in STAGES if key not in primary), "További mérések"))
    route_body = '<dl class="perf-routes">'
    for key, label in ROUTES.items():
        route_body += "<dt>%s</dt><dd>%d</dd>" % (escape(label), routes.get(key, 0))
    route_body += '</dl><p class="perf-note">Az üres kontextus nem bizonyít felesleges keresést. A kontextus lehet negatív vagy történeti is; ez nem pontossági mérés.</p>'
    body += details("Memóriakeresési útvonalak", route_body)
    token_rows = [(operation, row["calls"], number(row["input"]), number(row["output"]), row["unreported"])
                  for operation, row in sorted(usage.items())]
    token_body = table(("Művelet", "Válasz", "Bemenet", "Kimenet", "Usage nélkül"), token_rows,
                       "APP tokenfogyasztás") if token_rows else "<p>Még nincs jelentett API-válasz.</p>"
    body += details("APP tokenfogyasztás", token_body +
                    '<p class="perf-note">Provider által jelentett APP tokenek; HA upstream és sikertelen HTTP-hívások nélkül. Az AI-hívásszám a mért API-műveleteket tartalmazza, a sikerteleneket is.</p>')
    body += details("Mérési tudnivalók",
                    '<p class="perf-note">Az adatok újraindításkor nullázódnak. Nincs automatikus frissítés, tartós mentés vagy új API-hívás. A HA upstream, STT/TTS és teljes Assist válaszidő nem része ennek a nézetnek. Az átfedő időket nem szabad összeadni. A Hiba oszlop a mérőből kiszökő kivételeket jelzi; a kezelt recall hibák az útvonalaknál láthatók. Nulla minta esetén nincs időadat.</p>')
    return body + "</section>"


def render(store, state, tab="memories"):
    stats = store.statistics()
    title = "Nabu Recall — állapot"
    nav = ('<nav><a href="./?tab=memories">Tartós emlékek</a> · '
           '<a href="./?tab=turns">45 napos napló</a> · '
           '<a href="./?tab=storage">Memória és tárhely</a> · <a href="./?tab=performance">Teljesítmény</a> · <a href="./maintenance">Memóriakezelés</a> · '
           '<a href="./proactive">Proactive Intelligence</a> · <a href="./">Állapot</a></nav>'
           '<form action="./logout" method="post">'
           '<button type="submit">Kijelentkezés</button></form>')
    body = ""
    if tab == "memories":
        items = store.memory_list(100)
        body = "<h2>Tartós emlékek</h2>" + (
            "".join("<article><small>#%d · %s</small><p>%s</p></article>" %
                    (x["id"], escape(_time(x["updated"])), escape(x["fact"])) for x in items)
            or "<p>Még nincs tartós emlék.</p>")
    elif tab == "turns":
        items = store.recent_turns(35)
        body = "<h2>Legutóbbi beszélgetések (maximum 35)</h2>" + (
            "".join("<article><small>#%d · %s · %s</small><p><b>Kérdés:</b> %s</p>"
                    "<p><b>Válasz:</b> %s</p></article>" %
                    (x["id"], escape(_time(x["created"])),
                     "feldolgozva" if x["processed"] else "feldolgozásra vár",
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
    elif tab == "performance":
        body = render_performance(state)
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
    content = ("<section class='metrics'>%s</section>%s<main>%s</main>"
               "<footer>A tartalomhoz Home Assistant bejelentkezés és "
               "külön Nabu Recall Web UI jelszó szükséges. "
               "A Web UI nem továbbít naplóadatot az OpenAI API-hoz.</footer>" %
               (summary, nav, body))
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

def create_dashboard(store, state, password=None, ai=None, lock=None, config_channels=None):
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

    async def home(request):
        if not authorized(request):
            return headers(web.Response(
                text=login_page(state.get("version"), bool(password)),
                content_type="text/html"))
        tab = request.query.get("tab", "")
        if tab == "performance" and request.query.get("format") == "txt":
            return headers(web.Response(
                text=performance_report(state), content_type="text/plain", charset="utf-8",
                headers={"Content-Disposition": 'attachment; filename="nabu_recall_performance.txt"'}))
        return headers(web.Response(
            text=render(store, state, tab), content_type="text/html"))

    async def proactive(request):
        if not authorized(request):
            return headers(web.Response(text=login_page(state.get("version"), bool(password)), content_type="text/html", status=401))
        body = render_proactive(state.get("proactive_snapshots", {}))
        if config_channels:
            for entry in config_channels.entries():
                body += '<article><a href="./proactive-settings?entry=' + escape(entry, quote=True) + '">Beállítások szerkesztése (' + escape(entry) + ')</a> · <a href="' + escape(page_link(entry, "active"), quote=True) + '">Feladatok kezelése</a></article>'
        if not config_channels or not config_channels.entries():
            body += '<article><p>A szerkesztéshez engedélyezd az APP konfigurációs kapcsolatot a HA integráció beállításaiban.</p></article>'
        return headers(web.Response(text=_page(body, state.get("version"), "Nabu Recall — Proactive Intelligence"), content_type="text/html"))

    def config_csrf(request):
        return hmac.new(key, ("proactive-config:" + request.cookies.get("recall_ui", "")).encode(), "sha256").hexdigest()

    def config_page(body, status=200):
        return headers(web.Response(text=_page(body, state.get("version"), "Nabu Recall — Proactive Intelligence"),
                                    content_type="text/html", status=status))

    async def proactive_settings(request):
        if not authorized(request):
            return config_page('<p>Jelentkezz be újra.</p><a href="./">Belépés</a>', 401)
        entry = request.query.get("entry", "")
        try:
            if config_channels is None:
                raise ConnectionError()
            result = await config_channels.request(entry, "read")
            if "config" not in result:
                raise ConnectionError()
            return config_page(render_editor(entry, result["config"], config_csrf(request)))
        except Exception:
            return config_page('<p class="warn">A HA beállításai most nem érhetők el.</p><a href="./proactive">Vissza</a>', 503)

    async def proactive_save(request):
        if not authorized(request):
            return config_page('<p>Jelentkezz be újra.</p><a href="./">Belépés</a>', 401)
        try:
            form = await request.post()
            supplied = form.get("csrf", "")
            if not isinstance(supplied, str) or not hmac.compare_digest(supplied, config_csrf(request)):
                return config_page('<p>Érvénytelen munkamenet.</p><a href="./proactive">Vissza</a>', 403)
            entry, revision, values = parse_form(form)
        except (ValueError, KeyError, TypeError, web.HTTPException):
            return config_page('<p class="warn">Érvénytelen vagy túl nagy űrlap; nincs mentés.</p><a href="./proactive">Vissza</a>', 400)
        try:
            if config_channels is None:
                raise ConnectionError()
            result = await config_channels.request(entry, "save", revision=revision, values=values)
        except Exception:
            return config_page('<p class="warn">A mentés eredménye nem igazolt. Újrapróbálás előtt olvasd be újra a HA beállításait.</p><a href="./proactive">Vissza</a>', 503)
        if "config" in result:
            return config_page('<article><p>A HA visszaigazolta a beállítások módosítását.</p></article>' +
                               render_editor(entry, result["config"], config_csrf(request)))
        message = {"conflict": "A HA beállításai időközben változtak. Nyisd meg újra a szerkesztőt.",
                   "disabled": "Az APP szerkesztés nincs engedélyezve.",
                   "invalid": "Érvénytelen beállítás vagy célpont. Célpontmódosítás előtt kapcsold ki a kézbesítést."}.get(result.get("error"), "A mentés eredménye nem igazolt.")
        return config_page('<p class="warn">' + escape(message) + '</p><a href="./proactive">Vissza</a>', 409)

    async def proactive_tasks(request):
        if not authorized(request):
            return config_page('<p>Jelentkezz be újra.</p><a href="./">Belépés</a>', 401)
        entry = request.query.get("entry", "")
        try:
            status = request.query.get("status", "active")
            offset = int(request.query.get("offset", "0"))
            if status not in LABELS or not 0 <= offset < 500 or offset % 10:
                raise ValueError()
        except (ValueError, TypeError):
            return config_page('<p>Érvénytelen szűrés.</p><a href="./proactive">Vissza</a>', 400)
        try:
            if config_channels is None:
                raise ConnectionError()
            result = await config_channels.request(entry, "tasks", status=status, offset=offset)
            if "page" not in result:
                raise ConnectionError()
            return config_page(render_tasks(entry, result["page"], config_csrf(request)))
        except Exception:
            return config_page('<p class="warn">A HA feladatlistája most nem elérhető.</p><a href="./proactive">Vissza</a>', 503)

    async def proactive_task_change(request):
        if not authorized(request):
            return config_page('<p>Jelentkezz be újra.</p><a href="./">Belépés</a>', 401)
        try:
            form = await request.post()
            supplied = form.get("csrf", "")
            if not isinstance(supplied, str) or not hmac.compare_digest(supplied, config_csrf(request)):
                return config_page('<p>Érvénytelen munkamenet.</p><a href="./proactive">Vissza</a>', 403)
            entry, payload = parse_task_form(form)
        except (ValueError, KeyError, TypeError, web.HTTPException):
            return config_page('<p>Érvénytelen feladatművelet.</p><a href="./proactive">Vissza</a>', 400)
        back = '<p><a href="' + escape(page_link(entry, "active"), quote=True) + '">Feladatlista újraolvasása</a></p>'
        try:
            if config_channels is None:
                raise ConnectionError()
            result = await config_channels.request(entry, "task_change", **payload)
        except Exception:
            return config_page('<p class="warn">A művelet eredménye nem igazolt. Ismétlés előtt olvasd újra a listát.</p>' + back, 503)
        if isinstance(result.get("changed"), dict) and result["changed"].get("id") == payload["task_id"]:
            return config_page('<p>A HA visszaigazolta a feladatműveletet.</p>' + back)
        return config_page('<p class="warn">A feladat megváltozott, vagy a művelet nem engedélyezett. Olvasd újra a listát.</p>' + back, 409)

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
    app.router.add_get("/proactive", proactive)
    app.router.add_get("/proactive-settings", proactive_settings)
    app.router.add_post("/proactive-save", proactive_save)
    app.router.add_get("/proactive-tasks", proactive_tasks)
    app.router.add_post("/proactive-task-change", proactive_task_change)
    app.router.add_post("/login", login)
    app.router.add_post("/logout", logout)
    from maintenance_ui import setup_maintenance
    setup_maintenance(app, store, state, key, authorized, headers, _page, ai, lock)
    return app
