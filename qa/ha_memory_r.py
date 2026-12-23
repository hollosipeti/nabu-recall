"""ha-dev only. Run with --live. Never retry a conversation or reset memory."""
import asyncio
from datetime import datetime
import html
import json
from pathlib import Path
import re
import sys
import time

import aiohttp
from ha_regression import DEFAULT_AGENT, parse_background, wait_plan

QA = Path(__file__).resolve().parent
DEV = QA.parents[1]
sys.path.insert(0, str(DEV / "nabu-tools"))
from check_memory import BASE, ingress
from virtual_home import identify, require
from safe_output import public_text, remote_error_code

CFG = Path.home() / ".config/nabu-dev"
clock = time.monotonic


def cases():
    registry = json.loads((QA / "validated_requests.json").read_text())["cases"]
    for n in range(1, 12):
        case, = [c for c in registry if c.get("test_id") == f"R{n:02}"]
        require(case["id"] == f"Q{4000+n}" and case["wording_status"] == "owner_approved",
                "Nem jóváhagyott eset")
        turn, = case["turns"]
        yield case["test_id"], turn


async def dashboard(client, url, tab=""):
    async with client.get(url + "?tab=" + tab, allow_redirects=False) as response:
        require(response.status == 200, "Dashboard HTTP hiba")
        return await response.text()


async def snapshot(client, url):
    page = await dashboard(client, url, "memories")
    total = int(re.search(r"<strong>(\d+)</strong><span>Tartós emlék</span>", page)[1])
    rows = {k: html.unescape(v) for k, v in re.findall(
        r"<article><small>#(\d+) · [^<]*</small><p>(.*?)</p></article>", page, re.S)}
    require(len(rows) == total and "Tartós emlékek</h2>" in page, "Hiányos emléklista")
    return dict(rows=rows, bg=parse_background(page))


async def journal(client, url):
    page = await dashboard(client, url, "turns")
    return [(int(i), state, html.unescape(q), html.unescape(a))
            for i, state, q, a in re.findall(
                r"<article><small>#(\d+) · [^<]+ · ([^<]+)</small><p><b>Kérdés:</b> "
                r"(.*?)</p><p><b>Válasz:</b> (.*?)</p></article>", page, re.S)]


async def conversation(ws, number, pipeline, question):
    start = clock()
    await ws.send_json(dict(id=number, type="assist_pipeline/run", pipeline=pipeline,
                            start_stage="intent", end_stage="intent", input={"text": question}))
    result = {"tools": [], "usage": []}
    async with asyncio.timeout(130):
        while True:
            msg = await ws.receive_json()
            require(msg["id"] == number, "Váratlan azonosító")
            if msg["type"] == "result":
                require(msg["success"], "Pipeline hiba")
                continue
            event = msg["event"]
            data = event.get("data") or {}
            delta = data.get("chat_log_delta") or {}
            for tool in delta.get("tool_calls") or []:
                name = tool.get("tool_name") or tool.get("name")
                require(isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,80}", name),
                        "Érvénytelen eszközazonosító")
                result["tools"].append(name)
            for obj in (data, delta):
                for key in ("usage", "token_usage"):
                    if key in obj and isinstance(obj[key], dict):
                        result["usage"].append({name: value for name, value in obj[key].items()
                            if name in ("input_tokens", "output_tokens", "total_tokens")
                            and type(value) is int and value >= 0})
            if event["type"] == "intent-start":
                require(data["engine"] == DEFAULT_AGENT and data["intent_input"] == question
                        and not data["prefer_local_intents"] and data["language"] == "hu-HU",
                        "Eltérő feldolgozási út")
                result["chat"] = data["conversation_id"]
            if event["type"] == "intent-end":
                require(data.get("processed_locally") is False, "Helyi feldolgozás")
                result["answer"] = public_text(
                    data["intent_output"]["response"]["speech"]["plain"]["speech"])
            if event["type"] == "error":
                raise RuntimeError("Assist hiba: " + remote_error_code(data))
            if event["type"] == "run-end":
                end = clock()
                result["seconds"] = round(end - start, 4)
                return result, start, end


async def run(plan, output):
    identify()
    require(BASE == "http://192.168.122.100", "Eltérő célgép")
    gaps = [0] + wait_plan("Normal", 0, len(plan))
    async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as client:
        url = await ingress(client)
        async with client.post(url + "login", allow_redirects=False, data={
                "password": (CFG / "dashboard-password").read_text().strip()}) as r:
            require(r.status == 303, "Dashboard belépési hiba")
        ws = await client.ws_connect(BASE + "/api/websocket")
        await ws.receive_json()
        await ws.send_json(dict(type="auth", access_token=(CFG / "ha-token").read_text().strip()))
        require((await ws.receive_json())["type"] == "auth_ok", "HA hitelesítési hiba")
        await ws.send_json(dict(type="assist_pipeline/pipeline/list", id=1))
        p = (await ws.receive_json())["result"]
        h, = [i for i in p["pipelines"] if i["name"] == "HUN"]
        require(h["id"] == p["preferred_pipeline"] and h["language"] == "hu"
                and h["conversation_engine"] == DEFAULT_AGENT and not h["prefer_local_intents"],
                "Eltérő HUN beállítás")
        initial = await snapshot(client, url)
        controls = initial["rows"]
        require(not any(initial["bg"].values()), "Folyamatban lévő háttérmunka")
        require(not any("fúró" in v.casefold() for v in controls.values()),
                "Már van fúrógépes emlék. Nem indult kérés és nem történt törlés.")
        def evidence(s):
            require(all(s["rows"].get(k) == v for k, v in controls.items()), "Kontrollemlék változott")
            return dict(bg=s["bg"], facts={k:public_text(v) for k,v in s["rows"].items()
                                           if k not in controls})
        old = await journal(client, url)
        previous = old[0][0] if old else 0
        chats = set()
        last = None
        print("Eredmény", output, "Kontroll", len(controls), flush=True)
        for n, ((key, turn), gap) in enumerate(zip(plan, gaps), 1):
            if last:
                await asyncio.sleep(max(0, last + gap/1000 - clock()))
            before = evidence(await snapshot(client, url))
            row = dict(id=key, **turn, before=before, planned_ms=gap,
                       start=datetime.now().astimezone().isoformat())
            path = output / (key + ".json")
            path.write_text(json.dumps(row, ensure_ascii=False))
            result, start, end = await conversation(ws, n+1, h["id"], turn["request"])
            row.update(result, gap=round(start-last, 4) if last else None)
            last = end
            require(result["chat"] and result["chat"] not in chats, "Ismételt beszélgetés")
            chats.add(result["chat"])
            row["samples"] = []
            while True:
                sample = evidence(await snapshot(client, url))
                recent = [j for j in await journal(client, url) if j[0] > previous]
                sample["elapsed"] = round(clock()-end, 4)
                row["samples"].append(sample)
                path.write_text(json.dumps(row, ensure_ascii=False, indent=2))
                if recent:
                    item, = recent
                    require(item[2] == row["request"], "Váratlan naplóbejegyzés")
                    row.update(journal_id=item[0], processed=item[1]=="feldolgozva",
                               answer_match=public_text(item[3])==row["answer"])
                    if row["processed"] and not any(sample["bg"].values()):
                        break
                require(clock()-end < 120, "Nem igazolt háttérbefejezés")
                await asyncio.sleep(.35)
            previous = row["journal_id"]
            path.write_text(json.dumps(row, ensure_ascii=False, indent=2))
            print(key, result["seconds"], result["answer"], result["tools"], sample["facts"],
                  sample["elapsed"], flush=True)
        await ws.close()


if __name__ == "__main__":
    plan = list(cases())
    if sys.argv[1:] != ["--live"]:
        for key, turn in plan:
            print(key, turn["request"], turn["expected"])
        sys.exit("Élő futtatáshoz --live szükséges." if len(sys.argv)>1 else 0)
    folder = DEV / "nabu-tools" / ("R-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    folder.mkdir(mode=0o700)
    try:
        asyncio.run(run(plan, folder))
    except Exception as error:
        raise SystemExit(f"A HA-teszt nem ellenőrizhető ({type(error).__name__}).") from None
