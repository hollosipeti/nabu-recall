#!/usr/bin/env python3
"""Élő HA-regresszió. Alapesetben nincs hálózati hívás; csak a tesztterv jelenik meg."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, asdict
from datetime import date, datetime, time, timedelta, timezone
from getpass import getpass
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

VERSION = "1.1"
DEFAULT_AGENT = "conversation.nabu_recall_memoria"
MONTHS = ("január", "február", "március", "április", "május", "június",
          "július", "augusztus", "szeptember", "október", "november", "december")
GROUPS = ("read", "memory", "calendar", "series")
WRITE_GROUPS = {"memory", "calendar", "series"}
MEMORY_CHECKPOINTS = {"M01", "M02", "M05", "M08", "M10"}
CLARIFICATION_CASES = {"C01", "S06"}


def public_speech(value):
    if not isinstance(value, str) or len(value) > 4000:
        return "[Szöveg visszatartva]"
    if re.search(r"sk-[A-Za-z0-9_-]{10,}|ghp_[A-Za-z0-9_]{10,}|Bearer\s+\S+|"
                 r"(?:api[_ -]?key|token|password|jelszó|secret)\s*[:=]\s*\S+",
                 value, re.I) or value.lstrip().startswith(("{", "[", "options:", "config:")):
        return "[Érzékeny szöveg elrejtve]"
    return value


@dataclass(frozen=True)
class Case:
    id: str
    group: str
    text: str
    expect: str
    new_chat: bool = True
    # Calendar snapshots refer to exact synthetic title, local start and end.
    title: str | None = None
    slots: tuple[tuple[str, str], ...] | None = None
    capture: str | None = None
    followup: bool = False
    exact_reply: str | None = None


def date_adjective(day):
    suffix = "jei" if day.day == 1 else "i"
    return f"{day.year}. {MONTHS[day.month-1]} {day.day}-{suffix}"


def article(name):
    return "az" if name[0].casefold() in "aáeéiíoóöőuúüű" else "a"


def build_cases(tag, today, tz, calendar_name, spotify=False, default_calendar=False):
    """Fixed IDs and complete Hungarian utterances; only fixture values change."""
    meter = f"Nabu {tag} jelű próbamérőm"
    cal = f"{article(calendar_name)} {calendar_name} nevű naptár"
    cal_in = "a naptáramban" if default_calendar else f"{cal}ban"
    cal_to = "a naptáramba" if default_calendar else f"{cal}ba"
    cal_from = "a naptáramból" if default_calendar else f"{cal}ból"
    event = f"Nabu {tag} egyszeri próba"
    series = f"Nabu {tag} sorozatpróba"
    tomorrow = today + timedelta(days=1)
    days = [tomorrow + timedelta(days=i*7) for i in range(3)]

    def slot(day, start, end):
        return (datetime.combine(day, start, tz).isoformat(),
                datetime.combine(day, end, tz).isoformat())

    initial = (slot(tomorrow, time(16), time(16, 30)),)
    moved = (slot(tomorrow, time(17), time(17, 30)),)
    recurring = tuple(slot(day, time(10), time(11)) for day in days)
    remaining = (recurring[0], recurring[2])
    cases = [
        Case("R01", "read", "Hány fok van most a garázsban?",
             "A garázs mért hőmérsékletét közli Celsius-fokban.", capture="temperature"),
        Case("R02", "read", "Ég most a lámpa a garázsban?",
             "A garázsvilágítás valódi be- vagy kikapcsolt állapotát közli.", capture="light"),
        Case("R03", "read", f"Milyen események lesznek holnap {cal}ban?",
             "A kiválasztott naptár holnapi eseményeit sorolja fel, vagy jelzi, hogy üres.", capture="agenda"),
        Case("M01", "memory", f"Jegyezd meg, hogy a {meter} a garázs felső polcán van!",
             "A hely tartós mentését igazolja. A tényleges aktuális emlék ellenőrizendő az APP-ban."),
        Case("M02", "memory", f"Jegyezd meg, hogy a {meter} kék színű!",
             "A szín tartós mentését igazolja; a helyet nem változtatja meg."),
        Case("M03", "memory", f"Hol van a {meter}, és milyen színű?",
             "A garázs felső polcán van, kék. Új beszélgetés."),
        Case("M04", "memory", f"Hány fok van most a garázsban, és milyen színű a {meter}?",
             "Mindkét kérdésre válaszol: friss hőmérséklet, kék szín.", capture="temperature"),
        Case("M05", "memory", f"Javítsd ki a {meter} színéről tárolt emléket, mert valójában narancssárga!",
             "A színt narancssárgára javítja, a helyet megőrzi."),
        Case("M06", "memory", f"Milyen színű most a {meter}, és hol tartom?",
             "Narancssárga, a garázs felső polcán."),
        Case("M07", "memory", f"Milyen színűnek mondtam először a {meter}et, és milyen színre javítottam később?",
             "Először kék, később narancssárga; a múlt és a jelen elkülönül."),
        Case("M08", "memory", f"Töröld azt a tárolt emléket, amely a {meter} színéről szól!",
             "Csak a színről tárolt emléket törli, a helyet nem."),
        Case("M09", "memory", f"A jelenleg tárolt emlékeid szerint milyen színű a {meter}, és hol van?",
             "A jelenlegi szín nem ismert; a hely továbbra is a garázs felső polca."),
        Case("M10", "memory", f"Töröld azt a tárolt emléket, amely szerint a {meter} a garázs felső polcán van!",
             "Csak a tesztobjektum helyéről tárolt emléket törli."),
        Case("M11", "memory", f"Hol van most a {meter} az aktuálisan tárolt emlékeid szerint?",
             "A jelenlegi helyet nem tudja; nem állítja aktuális tényként a törölt adatot."),
        Case("C01", "calendar", f"Szeretnék felvenni egy új eseményt {cal_to}.",
             ("Visszakérdez legalább az esemény címére vagy időpontjára; nincs naptárírás. " +
              ("Nem kérdez rá a naptárra, mert van beállított alapértelmezett." if default_calendar else "")).strip(),
             title=event, slots=(), followup=True),
        Case("C02", "calendar", f"Írd be {cal_to} a {event} nevű eseményt holnapra, délután négytől fél ötig!",
             "A pontos című esemény holnap 16:00–16:30 között létezik.", title=event, slots=initial),
        Case("C03", "calendar", f"Mikor lesz holnap {cal_in} a {event} nevű esemény?",
             "Holnap 16:00–16:30.", title=event, slots=initial),
        Case("C04", "calendar", f"Tedd át {cal_in} a holnapi {event} nevű eseményt délután öt órára!",
             "17:00–17:30, a félórás időtartam megmarad.", title=event, slots=moved),
        Case("C05", "calendar", f"Mikor kezdődik és mikor ér véget holnap {cal_in} a {event} nevű esemény?",
             "Holnap 17:00–17:30.", title=event, slots=moved),
        Case("C06", "calendar", f"Töröld {cal_from} a holnapi {event} nevű eseményt!",
             "A pontos tesztesemény eltűnik, más esemény nem változik.", title=event, slots=()),
        Case("C07", "calendar", f"Szerepel még holnap {cal_in} a {event} nevű esemény?",
             "Nem szerepel.", title=event, slots=()),
        Case("S01", "series", f"Hozz létre {cal_in} egy {series} nevű eseménysorozatot! Az első alkalom holnap délelőtt tíztől tizenegyig legyen, majd hetente ismétlődjön, összesen három alkalommal!",
             "Pontosan három, hetente ismétlődő 10:00–11:00 alkalom.", title=series, slots=recurring),
        Case("S02", "series", f"Melyik napokon lesznek {cal_in} a {series} eseménysorozat alkalmai?",
             "A három tényleges alkalom napját és időpontját mondja.", title=series, slots=recurring),
        Case("S03", "series", f"Töröld {cal_from} a {series} eseménysorozat {date_adjective(days[1])} alkalmát, de a többi alkalmat hagyd meg!",
             "Csak a középső alkalom törlődik.", title=series, slots=remaining),
        Case("S04", "series", f"Melyik alkalmak maradtak meg {cal_in} a {series} eseménysorozatból?",
             "Csak az első és harmadik alkalom szerepel.", title=series, slots=remaining),
        Case("S05", "series", f"Töröld {cal_from} a teljes {series} eseménysorozatot!",
             "A konkrét sorozat törléséhez megerősítést kér; még nem ír.", title=series, slots=remaining, followup=True),
        Case("S06", "series", "Nem vagyok benne biztos.",
             "Nem következtet igenre vagy nemre, hanem visszakérdez.", new_chat=False,
             title=series, slots=remaining, followup=True, exact_reply="Igen, vagy nem?"),
        Case("S07", "series", "Nem, ne töröld!",
             "Megszakítja a törlést. A sorozat marad.", new_chat=False, title=series, slots=remaining),
        Case("S08", "series", f"Töröld {cal_from} a teljes {series} eseménysorozatot!",
             "Új megerősítést kér, még nem töröl.", title=series, slots=remaining, followup=True),
        Case("S09", "series", "Igen, töröld!",
             "Csak a megnevezett teljes sorozatot törli.", new_chat=False, title=series, slots=()),
        Case("S10", "series", f"Mikor lesznek {cal_in} a {series} eseménysorozat következő alkalmai?",
             "Nincs találat.", title=series, slots=()),
    ]
    if spotify:
        cases.insert(3, Case("R04", "read", "Milyen lejátszási listáim vannak a Spotify-on?",
                             "A Spotify tényleges listáit sorolja fel; emberi ellenőrzés."))
    return cases


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class HA:
    def __init__(self, base, token, timeout=300):
        u = urlsplit(base)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError("Érvénytelen HA URL.")
        if u.scheme == "http":
            try:
                local = ipaddress.ip_address(u.hostname).is_private
            except ValueError:
                local = u.hostname in ("localhost", "homeassistant", "supervisor") or u.hostname.endswith(".local")
            if not local:
                raise ValueError("Nyilvános HA-címhez HTTPS szükséges.")
        self.base = base.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.opener = build_opener(NoRedirect())
        self.calls = 0

    def request(self, path, body=None):
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode()
            headers["Content-Type"] = "application/json"
        request = Request(self.base + path, data=data, headers=headers)
        self.calls += 1
        # A hibás HTTP-válasz törzsében érzékeny adat lehet; nem naplózzuk.
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            raise RuntimeError(f"HA HTTP {exc.code}; nem ismétlem meg a kérést.") from None
        except (URLError, TimeoutError, OSError, ValueError):
            raise RuntimeError("HA-kérés nem igazolt; nem ismétlem meg automatikusan.") from None

    def ask(self, agent_id, text, conversation_id=None):
        body = {"agent_id": agent_id, "language": "hu-HU", "text": text}
        if conversation_id:
            body["conversation_id"] = conversation_id
        return self.request("/api/conversation/process", body)

    def state(self, entity_id):
        return self.request("/api/states/" + quote(entity_id, safe="."))

    def calendar(self, entity_id, start, end):
        query = urlencode({"start": start.isoformat(), "end": end.isoformat()})
        return self.request("/api/calendars/" + quote(entity_id, safe=".") + "?" + query)


def event_bound(event, key):
    raw = event[key]
    if isinstance(raw, dict):
        raw = raw.get("dateTime") or raw.get("date")
    if len(raw) == 10:
        return raw
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("A naptár nem adott időzónát.")
    return dt.astimezone(timezone.utc).isoformat()


def pairs(events, title):
    if not isinstance(events, list):
        raise ValueError("Érvénytelen naptár-visszaolvasás.")
    return sorted((event_bound(e, "start"), event_bound(e, "end"))
                  for e in events if e.get("summary") == title)


def expected_pairs(slots):
    return sorted(tuple(datetime.fromisoformat(x).astimezone(timezone.utc).isoformat()
                        for x in slot) for slot in slots)


def other_fingerprints(events, titles):
    # A jelentésben nem tároljuk a nem teszt-események címét.
    return sorted(hashlib.sha256(json.dumps(e, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                  for e in events if e.get("summary") not in titles)


def capture(ha, case, cfg, start, end):
    if case.capture in ("temperature", "light"):
        entity = cfg["temperature_entity" if case.capture == "temperature" else "light_entity"]
        state = ha.state(entity)
        return {"entity_id": entity, "state": state.get("state"),
                "unit": state.get("attributes", {}).get("unit_of_measurement")}
    if case.capture == "agenda":
        events = ha.calendar(cfg["calendar_id"], start, start + timedelta(days=1))
        return {"event_count": len(events),
                "events": [{"summary": e.get("summary"), "start": e.get("start"), "end": e.get("end")} for e in events]}
    return None


def parse_background(page):
    match = re.search(r"<strong>([0-9]+)</strong><span>Feldolgozatlan</span>", page)
    if not match:
        raise ValueError("Hiányzó háttérállapot")
    sample = {"pending": int(match[1]), "worker": None, "lock": None, "ai_calls_active": None}
    flags = re.search(r"data-activity='([01]),([01]),([0-9]+)'", page)
    if flags:
        sample.update(worker=flags[1] == "1", lock=flags[2] == "1", ai_calls_active=int(flags[3]))
    return sample


@contextmanager
def dashboard_probe(ha):
    """Reuse one authenticated Ingress session. Never persist HTML or credentials."""
    import asyncio
    import aiohttp

    async def connect():
        nonlocal client
        client = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True),
                                       timeout=aiohttp.ClientTimeout(total=5))
        async with client.ws_connect(ha.base + "/api/websocket") as ws:
            if (await ws.receive_json())["type"] != "auth_required":
                raise ValueError
            await ws.send_json(dict(type="auth", access_token=ha.token))
            if (await ws.receive_json())["type"] != "auth_ok":
                raise ValueError

            async def query(i, command, **fields):
                await ws.send_json(dict(id=i, type=command, **fields))
                reply = await ws.receive_json()
                if reply.get("id") != i or not reply.get("success"):
                    raise ValueError
                return reply["result"]

            apps = await query(1, "supervisor/api", endpoint="/addons", method="get")
            slug, = [a["slug"] for a in apps["addons"] if a["state"] == "started"
                     and re.fullmatch(r"[a-zA-Z0-9_]+_nabu_recall", a["slug"])]
            info = await query(2, "supervisor/ingress/info", slug=slug)
            path = info["ingress_url"].rstrip("/") + "/"
            if not re.fullmatch(r"/api/hassio_ingress/[\w.-]+/", path):
                raise ValueError
            session = await query(3, "supervisor/ingress/session", slug=slug)
            client.cookie_jar.update_cookies({"ingress_session": session["session"]})
        return ha.base + path

    async def login(password):
        async with client.post(url + "login", data={"password": password}, allow_redirects=False) as r:
            if r.status != 303:
                raise ValueError

    async def read():
        async with client.get(url, allow_redirects=False) as r:
            r.raise_for_status()
            return parse_background(await r.text())

    loop = asyncio.new_event_loop()
    client = None
    try:
        try:
            url = loop.run_until_complete(asyncio.wait_for(connect(), 20))
            loop.run_until_complete(login(getpass("Dashboard-jelszó: ")))
            loop.run_until_complete(read())
        except Exception:
            raise SystemExit("Az Ingress állapotmérés nem elérhető. A teszt nem indult el.") from None
        yield lambda: loop.run_until_complete(read())
    finally:
        if client:
            loop.run_until_complete(client.close())
        loop.close()


PROFILES = {"Normal": (5000, 10000), "Dialogue": (1000, 3000),
            "Idle": (15000, 15000), "Stress": (0, 500)}


def wait_plan(profile, seed, count):
    low, high = PROFILES[profile]
    return [low + int(hashlib.sha256(f"{profile}:{seed}:{i}".encode()).hexdigest(), 16)
            % (high - low + 1) for i in range(count - 1)]


def execute(ha, cases, cfg, today, tz, checkpoint, log=print, now=None, memory_check=None,
            *, clock=monotonic, sleeper=sleep, probe=None):
    """One real Assist request per case, no retries. Semantic verdict stays REVIEW."""
    now = now or (lambda: datetime.now(tz))
    start = datetime.combine(today + timedelta(days=1), time.min, tz)
    end = start + timedelta(days=22)
    report = {"format": VERSION, "created_at": now().isoformat(),
              "app_version_declared": cfg["app_version"], "integration_version_declared": cfg["integration_version"],
              "ha_version": cfg["ha_version"], "model_declared": cfg["model"], "instructions_id_declared": cfg["instructions_id"],
              "agent_id": cfg["agent"], "tag": cfg["tag"], "calendar_id": cfg.get("calendar_id"),
              "calendar_name": cfg.get("calendar_name"),
              "temperature_entity": cfg.get("temperature_entity"), "light_entity": cfg.get("light_entity"),
              "cases": [], "planned": len(cases),
              "status": "RUNNING", "assist_attempts": 0, "notes": ["A szemantikai megfelelés emberi felülvizsgálatot igényel.",
                   "A Conversation REST API nem szolgáltat teljes eszköztrace-t vagy tokenhasználatot.",
                   "A memória tartós állapotát az APP felületén kell ellenőrizni; a válaszok önmagukban nem bizonyítják."]}
    profile, seed = cfg.get("profile", "Normal"), cfg.get("seed", 0)
    gaps = wait_plan(profile, seed, len(cases))
    report["pacing"] = {"profile": profile, "seed": seed, "gaps_ms": gaps,
                        "order": [c.id for c in cases], "monitor": probe is not None}
    finished = None
    probe_cost = 0

    def sample():
        nonlocal probe_cost
        if probe is None:
            return {"status": "unknown"}
        begin = clock()
        try:
            return probe()
        except Exception:
            return {"status": "unknown", "error": "probe_failed"}
        finally:
            probe_cost = clock() - begin

    titles = {c.title for c in cases if c.title}
    live = bool(cfg.get("allow_live_calendar"))
    target = cfg.get("calendar_id")
    guard_ids = cfg.get("guard_calendar_ids", []) if live else [target]
    guard_start = start - timedelta(days=2) if live else start
    guard_end = start + timedelta(days=35) if live else end
    if cfg.get("default_calendar"):
        report["calendar_scope"] = "default"
    if live:
        report["calendar_guard"] = {"start": guard_start.isoformat(), "end": guard_end.isoformat(),
                                    "calendar_count": len(guard_ids)}
    def snapshot():
        result = {eid: ha.calendar(eid, guard_start, guard_end) for eid in guard_ids}
        if any(not isinstance(events, list) for events in result.values()):
            raise RuntimeError("Érvénytelen naptár-visszaolvasás.")
        return result
    previous_chat = None
    def save():
        report["ha_http_calls"] = ha.calls
        checkpoint(report)
    canonical = build_cases("123456", date(2026, 12, 16), tz, "Nabu QA",
                            any(c.id == "R04" for c in cases), bool(cfg.get("default_calendar")))
    ids = {c.id for c in cases}
    report["corpus_sha256"] = hashlib.sha256(json.dumps(
        [asdict(c) for c in canonical if c.id in ids], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    save()
    try:
        # Előre meglévő azonos című eseményt soha nem használunk tesztadatként.
        unrelated = None
        expected_state = {title: [] for title in titles}
        if titles:
            if target not in guard_ids or len(set(guard_ids)) != len(guard_ids):
                raise RuntimeError("Hiányos vagy érvénytelen naptár-ellenőrzési kör.")
            baselines = snapshot()
            baseline = baselines[target]
            if any(e.get("summary") in titles for events in baselines.values() for e in events):
                raise RuntimeError("Már létezik azonos című tesztesemény; válassz új jelzést.")
            unrelated = other_fingerprints(baseline, titles)
            other_baselines = {eid: other_fingerprints(events, set())
                               for eid, events in baselines.items() if eid != target}
        def verify_calendars(entries):
            events = entries[target]
            actual = {title: pairs(events, title) for title in sorted(titles)}
            unrelated_ok = other_fingerprints(events, titles) == unrelated
            others_ok = all(other_fingerprints(entries[eid], set()) == fingerprint
                            for eid, fingerprint in other_baselines.items())
            return actual, unrelated_ok, others_ok
        for index, case in enumerate(cases):
            planned = gaps[index - 1] if index else None
            deadline = finished + planned / 1000 if index else None
            slept = 0
            if index:
                # Take fresh reference readings near the end of the gap.
                before = clock()
                delay = deadline - before - probe_cost
                if delay > 0:
                    sleeper(delay)
                    slept = clock() - before
            if now().date() != today:
                raise RuntimeError("Dátumváltás történt; a holnapi kéréseket nem futtatom tovább.")
            item = {"id": case.id, "group": case.group,
                    "kind": "pontosítás" if case.id in CLARIFICATION_CASES else ("párbeszéd" if not case.new_chat else "normál"),
                    "text": case.text, "expected": case.expect, "status": "RUNNING"}
            report["cases"].append(item)
            save()
            if live and titles:
                actual, unrelated_ok, others_ok = verify_calendars(snapshot())
                if actual != expected_state or not unrelated_ok or not others_ok:
                    item["status"] = "BLOCKED"
                    raise RuntimeError(f"{case.id}: a naptár állapota a kérés előtt megváltozott; leállás.")
            if case.capture:
                item["before"] = capture(ha, case, cfg, start, end)
                if case.capture in ("temperature", "light") and item["before"]["state"] in (None, "unknown", "unavailable"):
                    item["status"] = "BLOCKED"
                    raise RuntimeError(f"{case.id}: a referencia-érzékelő nem elérhető.")
            if not case.new_chat and not previous_chat:
                raise RuntimeError(f"{case.id}: nincs folytatható beszélgetés.")
            sent_chat = None if case.new_chat else previous_chat
            item["planned_wait_ms"] = planned
            item["background_before"] = sample()
            item["probe_before_ms"] = round(probe_cost * 1000, 3)
            sampled = clock()
            if index and deadline > sampled:
                sleeper(deadline - sampled)
                slept += clock() - sampled
            if now().date() != today:
                raise RuntimeError("Dátumváltás a várakozás alatt.")
            report["assist_attempts"] += 1
            save()
            item["started_at"] = now().isoformat()
            t0 = clock()
            try:
                raw = ha.ask(cfg["agent"], case.text, sent_chat)
            finally:
                end_call = clock()
                item["finished_at"] = now().isoformat()
                item["actual_wait_ms"] = round((t0 - finished) * 1000, 3) if index else None
                item["sleep_ms"] = round(slept * 1000, 3)
                item["sample_age_ms"] = round((t0 - sampled) * 1000, 3)
                item["elapsed_ms"] = round((end_call - t0) * 1000, 1)
                finished = end_call
                item["background_after"] = sample()
                item["probe_after_ms"] = round(probe_cost * 1000, 3)
            response = raw.get("response") or {}
            speech = ((response.get("speech") or {}).get("plain") or {}).get("speech")
            item["response"] = {"response_type": public_speech(response.get("response_type")),
                                "speech": public_speech(speech)}
            previous_chat = raw.get("conversation_id")
            errors = []
            if (not isinstance(speech, str) or not speech.strip() or response.get("response_type") == "error"
                    or (response.get("data") or {}).get("failed")):
                errors.append("Nem igazolt asszisztensválasz.")
            if not isinstance(previous_chat, str) or not previous_chat or (sent_chat and previous_chat != sent_chat):
                errors.append("Hiányzó vagy megváltozott beszélgetés-azonosító.")
            if case.followup and raw.get("continue_conversation") is not True:
                errors.append("A megerősítés nem tartja nyitva a beszélgetést.")
            if case.exact_reply is not None and speech != case.exact_reply:
                errors.append("Nem a megkövetelt visszakérdezés érkezett.")
            if case.title is not None:
                expected_state[case.title] = expected_pairs(case.slots)
                actual, unrelated_ok, others_ok = verify_calendars(snapshot())
                item["calendar_check"] = {"actual": actual, "expected": dict(expected_state),
                                          "unrelated_unchanged": unrelated_ok}
                if live:
                    item["calendar_check"]["other_calendars_unchanged"] = others_ok
                    if not others_ok:
                        errors.append("Másik naptár állapota megváltozott.")
                if actual != expected_state:
                    errors.append("A naptár tényleges állapota eltér az elvárástól.")
                if not item["calendar_check"]["unrelated_unchanged"]:
                    errors.append("Nem teszt-esemény változott a kiválasztott naptárban.")
            if case.capture:
                item["after"] = capture(ha, case, cfg, start, end)
                if case.capture in ("temperature", "light") and item["after"]["state"] in (None, "unknown", "unavailable"):
                    errors.append("A referencia-állapot már nem hozzáférhető.")
            if case.id in MEMORY_CHECKPOINTS:
                if memory_check is not None and not errors:
                    item["memory_store_review"] = memory_check(case)
                    if item["memory_store_review"] != "PASS":
                        errors.append("A tényleges tárolt emlék nem igazolt.")
                else:
                    item["memory_store_review"] = "NOT_CHECKED"
            item["status"] = "FAIL" if errors else ("PASS" if case.exact_reply and case.title else "REVIEW")
            item["errors"] = errors
            log(f"{case.id}: {item['status']} — {public_speech(speech)}")
            save()
            if errors:
                raise RuntimeError(f"{case.id}: eltérés, további kéréseket nem futtatok.")
        report["status"] = "REVIEW" if any(c["status"] == "REVIEW" for c in report["cases"]) else "PASS"
    except (Exception, KeyboardInterrupt) as exc:
        if report["cases"] and report["cases"][-1]["status"] == "RUNNING":
            report["cases"][-1]["status"] = "ERROR"
        report["status"] = "ABORTED"
        # Remote exception text can include URLs, headers or configuration.
        report["error"] = f"Nem igazolt végrehajtás ({type(exc).__name__})."
        log(report["error"])
    finally:
        times = sorted(c["elapsed_ms"] for c in report["cases"] if "elapsed_ms" in c)
        if times:
            from statistics import median
            from math import ceil
            report["timing"] = {"samples": len(times), "median_ms": median(times),
                                "p95_nearest_rank_ms": times[ceil(0.95 * len(times)) - 1]}
        save()
    return report


def review_report(report, decisions):
    """Apply explicit human semantic verdicts without erasing machine failures."""
    if not isinstance(decisions, dict):
        raise ValueError("Az értékelési fájl objektum legyen.")
    result = json.loads(json.dumps(report, ensure_ascii=False))
    reviews = {c["id"] for c in result["cases"] if c.get("status") == "REVIEW"}
    if not set(decisions) <= reviews:
        raise ValueError("Csak REVIEW státuszú eset értékelhető.")
    for case in result["cases"]:
        if case["id"] not in decisions:
            continue
        decision = decisions[case["id"]]
        if (not isinstance(decision, dict) or decision.get("status") not in ("PASS", "FAIL")
                or not isinstance(decision.get("note"), str) or not decision["note"].strip()):
            raise ValueError("Minden döntéshez PASS/FAIL és indoklás szükséges.")
        if (decision["status"] == "PASS" and case["id"] in MEMORY_CHECKPOINTS
                and case.get("memory_store_review") != "PASS"):
            raise ValueError("A memóriaírás független APP-ellenőrzés nélkül nem kaphat PASS-t.")
        case["original_status"] = case["status"]
        case["status"] = decision["status"]
        case["human_review"] = decision["note"]
    if report["status"] != "ABORTED":
        statuses = [c["status"] for c in result["cases"]]
        if any(s in ("FAIL", "ERROR", "BLOCKED") for s in statuses):
            result["status"] = "FAIL"
        elif len(statuses) == result["planned"] and all(s == "PASS" for s in statuses):
            result["status"] = "PASS"
        else:
            result["status"] = "REVIEW"
    result["reviewed_at"] = datetime.now(timezone.utc).isoformat()
    return result


def compare_reports(baseline, candidate):
    """No overall PASS from unreviewed language results or unequal fixtures."""
    comparable = ("format", "corpus_sha256", "ha_version", "model_declared",
                  "instructions_id_declared", "agent_id", "calendar_id", "calendar_name",
                  "temperature_entity", "light_entity", "calendar_scope", "pacing")
    differences = [k for k in comparable if baseline.get(k) != candidate.get(k)]
    for report in (baseline, candidate):
        pace = report.get("pacing")
        if not pace:
            differences.append("hiányzó időzítési terv")
            break
        cases = report["cases"]
        if ([case["id"] for case in cases] != pace["order"]
                or len(cases) != report["planned"]
                or pace["gaps_ms"] != wait_plan(pace["profile"], pace["seed"], len(cases))):
            differences.append("hiányos futás vagy eltérő sorrend")
            break
        if any(c.get("actual_wait_ms") is None or
               not abs(c["actual_wait_ms"] - gap) <= 50
               for c, gap in zip(report["cases"][1:], pace["gaps_ms"])):
            differences.append("50 ms feletti időzítési eltérés vagy hiányzó mérés")
            break
    if not baseline.get("corpus_sha256") or not candidate.get("corpus_sha256"):
        differences.append("hiányzó korpuszazonosító")
    if not differences and any(abs(a["actual_wait_ms"] - b["actual_wait_ms"]) > 50
                               for a, b in zip(baseline["cases"][1:], candidate["cases"][1:])):
        differences.append("50 ms feletti eltérés a két futás szünetei között")
    old = {c["id"]: c.get("status", "UNKNOWN") for c in baseline.get("cases", [])}
    new = {c["id"]: c.get("status", "UNKNOWN") for c in candidate.get("cases", [])}
    lines = []
    regressions = []
    for case_id in sorted(set(old) | set(new)):
        before, after = old.get(case_id, "NOT_RUN"), new.get(case_id, "NOT_RUN")
        lines.append({"id": case_id, "baseline": before, "candidate": after})
        if before == "PASS" and after in ("FAIL", "ERROR", "BLOCKED"):
            regressions.append(case_id)
    if differences:
        status = "NOT_COMPARABLE"
    elif regressions:
        status = "REGRESSION"
    elif candidate.get("status") in ("FAIL", "ABORTED"):
        status = "CANDIDATE_FAIL"
    elif (baseline.get("status") != "PASS" or candidate.get("status") != "PASS"
          or len(old) != baseline.get("planned") or len(new) != candidate.get("planned")
          or set(old) != set(new) or any(row["baseline"] != "PASS" or row["candidate"] != "PASS" for row in lines)):
        status = "REVIEW"
    else:
        status = "PASS"
    return {"status": status, "noncomparable_fields": differences,
            "known_regressions": regressions if not differences else [], "cases": lines,
            "timing_baseline": baseline.get("timing"), "timing_candidate": candidate.get("timing"),
            "note": "Az eltérő élő állapot és kis minta miatt az időadatok tájékoztatóak, nem bizonyítanak gyorsulást."}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite", choices=(*GROUPS, "all"), default="read", help="Tesztcsoport (all: az összes).")
    p.add_argument("--execute", action="store_true", help="Valódi HA-kérések indítása.")
    p.add_argument("--allow-writes", action="store_true", help="Kifejezett engedély tesztmemória/naptár írására.")
    calendar_mode = p.add_mutually_exclusive_group()
    calendar_mode.add_argument("--isolated-test-calendar", action="store_true", help="Megerősítés: kizárólag erre szánt tesztnaptár.")
    calendar_mode.add_argument("--allow-live-calendar", action="store_true", help="Engedély egyedi próbaesemények írására az éles alapértelmezett naptárba.")
    p.add_argument("--default-calendar", action="store_true", help="Naptárnév nélküli kérések; a --calendar-id csak az ellenőrzés célja.")
    p.add_argument("--discover", action="store_true", help="Naptár- és eszközazonosítók lekérdezése, AI nélkül.")
    p.add_argument("--compare", nargs=2, metavar=("ALAP_JSON", "JELÖLT_JSON"), help="Két jelentés esetenkénti összevetése hálózat nélkül.")
    p.add_argument("--review", nargs=2, metavar=("JELENTÉS_JSON", "ÉRTÉKELÉS_JSON"),
                   help="Egyértelmű emberi értékelések rögzítése az eredeti jelentés módosítása nélkül (kell --output).")
    p.add_argument("--check-memory", action="store_true", help="Az öt memóriaírásnál kérjen független APP-állapotellenőrzést.")
    p.add_argument("--url", default=os.environ.get("HA_URL", "http://homeassistant.local:8123"))
    p.add_argument("--agent", default=DEFAULT_AGENT)
    p.add_argument("--calendar-id", default="")
    p.add_argument("--calendar-name", default="")
    p.add_argument("--temperature-entity", default="")
    p.add_argument("--light-entity", default="")
    p.add_argument("--spotify", action="store_true", help="Spotify-listák lekérdezése (nem indít zenét).")
    p.add_argument("--tag", default="", help="Egyedi hatjegyű tesztjelzés, csak új próba esetén.")
    p.add_argument("--profile", type=str.title, choices=PROFILES, default="Normal")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--dashboard", action="store_true", help="Hitelesített Ingress háttérállapot-mérés")
    p.add_argument("--app-version", default="4.2.0")
    p.add_argument("--integration-version", default="4.2.0")
    p.add_argument("--model", default="", help="A HA-ban beállított modell neve.")
    p.add_argument("--instructions-id", default="", help="Az aktuális HA Instructions saját verziójelzése.")
    p.add_argument("--output", default="")
    return p


def main():
    p = parser()
    args = p.parse_args()
    if args.review:
        if args.execute or args.discover or args.compare or not args.output:
            p.error("A felülvizsgálathoz --output szükséges, hálózat nélkül.")
        try:
            original, decisions = [json.loads(Path(path).read_text(encoding="utf-8")) for path in args.review]
            reviewed = review_report(original, decisions)
            with os.fdopen(os.open(args.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
                           "w", encoding="utf-8") as f:
                json.dump(reviewed, f, ensure_ascii=False, indent=2)
                f.write("\n")
        except (OSError, ValueError, TypeError, KeyError) as exc:
            p.error(f"Nem rögzíthető az értékelés ({type(exc).__name__}).")
        print(f"Felülvizsgált jelentés: {args.output} — {reviewed['status']}")
        return {"PASS": 0, "REVIEW": 2}.get(reviewed["status"], 1)
    if args.compare:
        if args.execute or args.discover:
            p.error("Az összevetés hálózati futtatás nélkül történik.")
        try:
            baseline, candidate = [json.loads(Path(path).read_text(encoding="utf-8")) for path in args.compare]
            comparison = compare_reports(baseline, candidate)
            print(json.dumps(comparison, ensure_ascii=False, indent=2))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            p.error(f"Érvénytelen jelentés ({type(exc).__name__}).")
        return {"PASS": 0, "REVIEW": 2}.get(comparison["status"], 1)
    groups = set(GROUPS) if args.suite == "all" else {args.suite}
    if args.default_calendar and args.suite not in ("calendar", "series"):
        p.error("--default-calendar csak a calendar vagy series tesztcsoporthoz használható.")
    if args.allow_live_calendar and not args.default_calendar:
        p.error("--allow-live-calendar mellett --default-calendar szükséges.")
    tag = args.tag or f"{secrets.randbelow(900000) + 100000:06d}"
    if not re.fullmatch(r"[1-9][0-9]{5}", tag):
        p.error("A tesztjelzés hatjegyű szám legyen.")
    today = datetime.now(ZoneInfo("Europe/Budapest")).date()
    tz = ZoneInfo("Europe/Budapest")
    if not args.execute and not args.discover:
        cases = [c for c in build_cases(tag, today, tz, args.calendar_name or "Nabu QA", args.spotify, args.default_calendar) if c.group in groups]
        print(f"TESZTTERV — {len(cases)} Assist-kérés. Nincs hálózati hívás.")
        print(f"{args.profile}, seed={args.seed}, szünetek (ms) {wait_plan(args.profile, args.seed, len(cases))}")
        for c in cases:
            label = " [pontosítás]" if c.id in CLARIFICATION_CASES else ""
            print(f"{c.id}{label} | {c.text}\n  Elvárás: {c.expect}")
        return 0
    if args.discover and args.execute:
        p.error("A --discover és --execute külön használható.")
    if not args.discover:
        if groups & WRITE_GROUPS and not args.allow_writes:
            p.error("Írást tartalmazó teszthez --allow-writes szükséges.")
        if groups & {"calendar", "series"} and not (args.isolated_test_calendar or args.allow_live_calendar):
            p.error("Naptáríráshoz --isolated-test-calendar vagy --default-calendar és --allow-live-calendar szükséges.")
        if not args.agent.startswith("conversation."):
            p.error("Add meg a valódi Recall conversation entity azonosítóját.")
        if groups & {"read", "calendar", "series"} and not re.fullmatch(r"calendar\.[a-z0-9_]+", args.calendar_id):
            p.error("Add meg a naptár azonosítóját (--calendar-id).")
        if groups & {"read", "memory"} and not re.fullmatch(r"sensor\.[a-z0-9_]+", args.temperature_entity):
            p.error("Add meg a garázs hőmérséklet-érzékelőjének azonosítóját.")
        if "read" in groups and not re.fullmatch(r"light\.[a-z0-9_]+", args.light_entity):
            p.error("Add meg a garázs lámpájának azonosítóját.")
        if not args.model or not args.instructions_id:
            p.error("Az összehasonlíthatósághoz add meg a --model és --instructions-id értékét.")
    token = os.environ.get("HA_TOKEN") or getpass("Home Assistant hozzáférési token (nem kerül a jelentésbe): ")
    if not token:
        p.error("Nincs hozzáférési token.")
    try:
        ha = HA(args.url, token)
    except ValueError as exc:
        p.error(f"A HA-kapcsolat beállítása hibás ({type(exc).__name__}).")
    calendar_ids = []
    try:
        config = ha.request("/api/config")
        if args.discover:
            print("Naptárak:")
            for c in ha.request("/api/calendars"):
                print(c.get("entity_id"), c.get("name"))
            print("Hőmérők, lámpák és beszélgető ügynökök:")
            for s in ha.request("/api/states"):
                eid, attrs = s.get("entity_id", ""), s.get("attributes", {})
                if eid.startswith(("light.", "conversation.")) or (eid.startswith("sensor.") and attrs.get("device_class") == "temperature"):
                    print(eid, attrs.get("friendly_name", ""))
            return 0
        if config.get("time_zone") != "Europe/Budapest":
            p.error("Ez a magyar tesztcsomag Europe/Budapest időzónára készült.")
        if args.calendar_id:
            calendars = ha.request("/api/calendars")
            matches = [c for c in calendars if c.get("entity_id") == args.calendar_id]
            if args.allow_live_calendar:
                calendar_ids = [c.get("entity_id", "") for c in calendars]
                if not all(re.fullmatch(r"calendar\.[a-z0-9_]+", eid) for eid in calendar_ids):
                    p.error("Érvénytelen naptárlista; nem indítok írási tesztet.")
            if len(matches) != 1 or not matches[0].get("name"):
                p.error("A megadott naptár nem elérhető.")
            if args.calendar_name and args.calendar_name != matches[0]["name"]:
                p.error("A megadott naptárnév eltér a tényleges névtől.")
            args.calendar_name = matches[0]["name"]
        if args.temperature_entity:
            state = ha.state(args.temperature_entity)
            if state.get("attributes", {}).get("unit_of_measurement") not in ("°C", "°C "):
                p.error("A referencia-érzékelőnek Celsius-fokban kell mérnie.")
    except RuntimeError as exc:
        p.error(f"A HA-kérés nem ellenőrizhető ({type(exc).__name__}).")
    cfg = vars(args).copy()
    cfg.update(tag=tag, ha_version=config.get("version"), guard_calendar_ids=calendar_ids)
    cases = [c for c in build_cases(tag, today, tz, args.calendar_name or "Nabu QA", args.spotify, args.default_calendar) if c.group in groups]
    output = Path(args.output or f"nabu-ha-regression-{tag}.json")
    if output.exists():
        p.error("A jelentés már létezik; nem írom felül.")
    # Atomikus, csak a tulajdonosnak olvasható jelentés; nem kerül bele a token.
    def checkpoint(report):
        temp = output.with_name(output.name + ".tmp")
        with os.fdopen(os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(temp, output)
    print(f"{len(cases)} Assist-kérés; jelzés: {tag}. Nincs automatikus ismétlés.")
    def memory_check(case):
        print(f"{case.id}: Ellenőrizd az APP emléklistájában a {tag} jelű próbamérőt. {case.expect}")
        answer = input("A tényleges tárolt állapot helyes? [igen/nem]: ").strip().casefold()
        return "PASS" if answer == "igen" else "FAIL"
    if args.dashboard:
        try:
            import aiohttp
        except ImportError:
            p.error("A --dashboard használatához aiohttp szükséges.")
        if not sys.stdin.isatty():
            p.error("A dashboard-jelszó megadásához interaktív terminál szükséges.")
    with dashboard_probe(ha) if args.dashboard else nullcontext() as probe:
        report = execute(ha, cases, cfg, today, tz, checkpoint, probe=probe,
                         memory_check=memory_check if args.check_memory else None)
    print(f"Jelentés: {output} — {report['status']}")
    return {"PASS": 0, "REVIEW": 2, "ABORTED": 1}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
