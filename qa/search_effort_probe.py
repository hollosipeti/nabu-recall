"""Opt-in search-terms reasoning-effort A/B screening, entirely outside HA.

Only synthetic text is sent; no HA, app data, files or credentials in results.
The production search-term prompt and retrieval methods below are pinned to
alpha.7. Unit tests check they remain identical. This measures shortlist
coverage and the first API call, NOT final answer quality or Assist latency.
"""
import argparse
import getpass
import http.client
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import statistics
import time
import unicodedata

PROMPT = (
    "Plan keyword and phrase search across Hungarian durable memories and "
    "45-day conversation transcripts. "
    "Include synonyms and Hungarian stems. Output JSON object with terms array only."
)
RETENTION_DAYS = 45
SOURCE = "2ed60c3770eda43ffca5fe4ce8acf9b5ab685dc5"

def _search_fold(value):
    """Accent-tolerant, Unicode-aware folding for Hungarian speech recognition."""
    if not isinstance(value, str):
        return ""
    return "".join(ch for ch in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(ch))


class SyntheticStore:
    """Production candidate methods, using only synthetic in-memory SQLite."""

    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.create_function("unicode_fold", 1, _search_fold, deterministic=True)
        self.db.executescript("""
            CREATE TABLE memories(id INTEGER PRIMARY KEY, created INTEGER, updated INTEGER, fact TEXT, source_turn INTEGER);
            CREATE TABLE turns(id INTEGER PRIMARY KEY, created INTEGER, user_text TEXT, assistant_text TEXT);
        """)

    def candidates(self, terms, recent=12, max_matches=45):
        cutoff = int(time.time()) - RETENTION_DAYS * 86400
        rows = [dict(r) for r in self.db.execute(
            "SELECT id,created,user_text,assistant_text FROM turns WHERE created>=? ORDER BY id DESC LIMIT ?",
            (cutoff, recent))]
        seen = {r["id"] for r in rows}
        for term in terms[:12]:
            if not isinstance(term, str) or not 2 <= len(term) <= 80:
                continue
            term = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            sql = ("SELECT id,created,user_text,assistant_text FROM turns WHERE created>=? "
                   "AND (user_text LIKE ? ESCAPE '\\' OR assistant_text LIKE ? ESCAPE '\\') "
                   "ORDER BY id DESC LIMIT ?")
            for r in self.db.execute(sql, (cutoff, "%" + term + "%", "%" + term + "%", max_matches)):
                if r["id"] not in seen:
                    rows.append(dict(r))
                    seen.add(r["id"])
                    if len(seen) >= recent + max_matches:
                        return rows
        return rows

    @staticmethod
    def memory_query_terms(text):
        """Extract useful Unicode tokens from natural-language user requests."""
        if not isinstance(text, str):
            return []
        stopwords = {
            "hogy", "mikor", "milyen", "miért", "miert", "van", "volt",
            "lesz", "egy", "ezt", "azt", "nekem", "meg", "kell",
            "tudod", "tudsz", "kérlek", "kerlek", "szeretném",
            "szia", "mondd", "mond", "kérdés", "kerdes", "jegyezd",
            "emlékszel", "emlekszel", "hozzá", "hozza",
        }
        words = re.findall(r"[^\W_]{3,}", text.casefold(), flags=re.UNICODE)
        return list(dict.fromkeys(w for w in words if w not in stopwords))[:12]

    def memory_search(self, terms, limit=160):
        """Rank matches across the FULL memory table; bounded output for AI.

        LIKE is deliberately used rather than relying on optional SQLCipher FTS5
        compile flags. Escaping treats all query text as data. No newest-first
        window is applied before matching.
        """
        if not isinstance(terms, (list, tuple)):
            return []
        clean = []
        for term in terms[:12]:
            if not isinstance(term, str):
                continue
            term = term.strip()
            if not 2 <= len(term) <= 80 or term in clean:
                continue
            clean.append(term)
        if not clean:
            return []
        limit = min(max(int(limit), 1), 200)
        # A single OR query includes matching old memories regardless of updated
        # time; score with all terms, then deterministic updated/id tie-breaks.
        conditions = ["unicode_fold(fact) LIKE ? ESCAPE '\\'" for term in clean]
        patterns = ["%" + _search_fold(term).replace("\\", "\\\\")
                    .replace("%", "\\%").replace("_", "\\_") + "%"
                    for term in clean]
        rows = [dict(r) for r in self.db.execute(
            "SELECT id, created, updated, fact, source_turn FROM memories "
            "WHERE " + " OR ".join(conditions), patterns
        )]
        folded = [_search_fold(s) for s in clean]
        exact = [s.casefold() for s in clean]
        rows.sort(key=lambda r: (
            -sum(1 for s in exact if s in r["fact"].casefold()),
            -sum(1 for s in folded if s in _search_fold(r["fact"])),
            -r["updated"], -r["id"]
        ))
        return rows[:limit]

# Each case has a question, relevant durable facts, and required older journal
# evidence. The test corpus is synthetic, intentionally not household data.
CASES = (
    ("location", "Merre keressem a bíbor szerszámosládát?", ("A bíbor szerszámosláda a pincében van.",), ("A bíbor szerszámosládát a pincébe tettem.",)),
    ("synonym", "Hol találom a csavarhúzó készletet?", ("A csavarozó szett a polcon van.",), ("A csavarozó szettet a polcra raktam.",)),
    ("inflection", "Milyen színű a kerti metszőollónk?", ("A kerti metszőolló nyele narancssárga.",), ("A metszőolló nyele narancssárga.",)),
    ("accent-stt", "Hol a kek probamerom?", ("A kék próbamérő az alsó fiókban van.",), ("A kék próbamérő az alsó fiókban van.",)),
    ("person", "Milyen gyümölcsöt szeret legjobban Próba Boróka?", ("Próba Boróka kedvenc gyümölcse a meggy.",), ("Próba Boróka a meggyet szereti.",)),
    ("two-objects", "Hol vannak a lila és a zöld jelölődobozok?", ("A lila jelölődoboz a padláson van.", "A zöld jelölődoboz a kamrában van."), ("A lila jelölődobozt a padlásra vittem.", "A zöld jelölődobozt a kamrába vittem.")),
    ("compound", "Milyen fajta porszívója van Teszt Áronnak?", ("Teszt Áron porszívója Miele.",), ("Teszt Áron Miele porszívót vett.",)),
    ("english-name", "Melyik szobában van a Workshop Speaker?", ("A Workshop Speaker a műhelyben van.",), ("A Workshop Speaker a műhelybe került.",)),
    ("abbreviation", "Milyen NAS-t használunk?", ("A próba hálózati adattároló Synology DS224+.",), ("A NAS egy Synology DS224+.",)),
    ("preference", "Milyen zenét szeret Teszt Kende?", ("Teszt Kende szereti a jazzt és a soult.",), ("Teszt Kende kedveli a jazz műfajt.",)),
    ("history", "Mit mondtam régebben a próbakulcs helyéről?", (), ("A próbakulcs a garázsban volt.", "A próbakulcsot később a kamrába vittem.")),
    ("correction", "Merre van most a réz nyelű tesztkalapács?", ("A réz nyelű tesztkalapács a műhelyben van.",), ("A réz nyelű tesztkalapács a garázsban van.", "Javítsd: a réz nyelű tesztkalapács a műhelyben van.")),
    ("deletion", "Hol van jelenleg a próbajeladó?", (), ("A próbajeladó a pincében van.", "Töröld a próbajeladó helyéről tárolt emléket!")),
    ("plan", "Milyen autót nézeget Teszt Soma?", ("Teszt Soma egy elektromos autó vásárlását tervezi.",), ("Teszt Soma elektromos autót nézeget.",)),
    ("mixed", "Hol a tesztmultiméter és hány fok van a műhelyben?", ("A tesztmultiméter a szekrényben van.",), ("A tesztmultiméter a szekrényben van.",)),
    ("ellipsis", "És most hol keressem?", ("A próbadugó a kamrában van.",), ("A próbadugót a kamrába tettem.",)),
    ("unknown", "Milyen színű a próbalámpa?", (), ()),
    ("natural-word-order", "A tartalék elemét a tesztzseblámpának hova raktam?", ("A tesztzseblámpa póteleme a fiókban van.",), ("A tesztzseblámpa pótelemét a fiókba tettem.",)),
)

def coverage(case, terms):
    """Actual Legacy candidate methods on isolated synthetic SQLite.
    Required evidence coverage is necessary, not sufficient, for a correct reply.
    This intentionally does not approximate later semantic selection.
    """
    _, query, memories, journal = case
    store = SyntheticStore()
    now = int(time.time())
    try:
        # Required journal rows are older than the recent-12 safety window.
        store.db.executemany("INSERT INTO turns VALUES(?,?,?,?)",
                             [(i, now-3600, text, "") for i, text in enumerate(journal, 1)])
        store.db.executemany("INSERT INTO memories VALUES(?,?,?,?,?)",
                             [(i, now-3600, now-3600, text, None) for i, text in enumerate(memories, 1)])
        for i in range(1, 25):
            text = f"Független mesterséges naplóbejegyzés: időjárás, tészta, koncert, {i}."
            store.db.execute("INSERT INTO turns VALUES(?,?,?,?)", (100+i, now, text, "Rendben."))
            store.db.execute("INSERT INTO memories VALUES(?,?,?,?,?)", (100+i, now, now, text, None))
        found_mem = {r["id"] for r in store.memory_search(terms[:6] + store.memory_query_terms(query)[:6], limit=160)}
        found_journal = {r["id"] for r in store.candidates(terms)}
        required = {f"m:{i}" for i in range(1, len(memories)+1)} | {f"j:{i}" for i in range(1, len(journal)+1)}
        found = {f"m:{i}" for i in found_mem} | {f"j:{i}" for i in found_journal}
        return {"required": sorted(required), "covered": sorted(required & found),
                "missing": sorted(required-found), "candidate_count": len(found)}
    finally:
        store.db.close()


def payload(model, query, effort):
    request = {
        "model": model,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": PROMPT + "\nRespond with a valid JSON object only."},
            {"role": "user", "content": json.dumps({"query": query}, ensure_ascii=False)},
        ],
    }
    if effort != "default":
        request["reasoning_effort"] = effort
    return request


class APIError(Exception):
    pass


def call(connection, key, model, query, effort):
    start = time.perf_counter()
    connection.request("POST", "/v1/chat/completions",
        body=json.dumps(payload(model, query, effort), ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    response = connection.getresponse()
    raw = response.read()
    ms = (time.perf_counter()-start)*1000
    if response.status != 200:
        raise APIError(f"HTTP {response.status}")
    result = json.loads(raw)
    choice = result["choices"][0]
    if choice.get("finish_reason") != "stop":
        raise APIError("Incomplete completion")
    output = json.loads(choice["message"]["content"])
    terms = [v for v in output.get("terms", []) if isinstance(v, str)][:10]
    if not terms:
        raise APIError("No valid search terms")
    usage = result.get("usage") or {}
    reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    return terms, {"ms": round(ms, 3), "input": usage.get("prompt_tokens"),
                   "output": usage.get("completion_tokens"), "reasoning": reasoning}


def summarize(rows):
    by_variant = {}
    for variant in ("default", "none"):
        all_rows = [r for r in rows if r["variant"] == variant]
        good = [r for r in all_rows if r["status"] == "ok"]
        times = sorted(r["ms"] for r in good)
        by_variant[variant] = {
            "calls": len(all_rows), "errors": len(all_rows)-len(good),
            "median_ms": round(statistics.median(times), 3) if times else None,
            "p95_ms": times[math.ceil(.95*len(times))-1] if times else None,
            "required": sum(len(r["coverage"]["required"]) for r in good),
            "covered": sum(len(r["coverage"]["covered"]) for r in good),
            "input": sum(r["input"] or 0 for r in good),
            "output": sum(r["output"] or 0 for r in good),
            "reasoning": sum(r["reasoning"] or 0 for r in good),
            "usage_missing": sum(r["input"] is None or r["output"] is None for r in good),
            "reasoning_missing": sum(r["reasoning"] is None for r in good),
        }
    pairs = {}
    for row in rows:
        pairs.setdefault((row["case"], row["repeat"]), {})[row["variant"]] = row
    losses = []
    for (case, repeat), pair in pairs.items():
        a, b = pair.get("default"), pair.get("none")
        if not a or not b or a["status"] != "ok" or b["status"] != "ok":
            continue
        lost = set(a["coverage"]["covered"]) - set(b["coverage"]["covered"])
        if lost:
            losses.append({"case": case, "repeat": repeat, "lost": sorted(lost)})
    a, b = by_variant["default"], by_variant["none"]
    complete = bool(pairs) and all(set(pair) == {"default", "none"} for pair in pairs.values())
    screening_pass = (complete and not losses and not a["errors"] and not b["errors"]
                      and a["calls"] == b["calls"]
                      and a["median_ms"] is not None and b["median_ms"] is not None
                      and a["median_ms"] > b["median_ms"] and a["p95_ms"] >= b["p95_ms"]
                      and not a["usage_missing"] and not b["usage_missing"]
                      and b["input"] + b["output"] <= a["input"] + a["output"])
    return {"variants": by_variant, "paired_evidence_losses": losses,
            "screening": "PASS" if screening_pass else "FAIL_OR_INCOMPLETE",
            "scope": "search-term API and synthetic candidate coverage only; no final answer or release approval"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Make paid API requests")
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--output", default="recall_search_effort.json")
    args = parser.parse_args()
    if not 1 <= args.repeats <= 5:
        parser.error("--repeats must be 1..5")
    plan = len(CASES)*args.repeats*2
    print(f"Synthetic cases: {len(CASES)}, paired API calls: {plan}")
    if not args.execute:
        print("Dry-run only; no API call.")
        return 0
    key = os.environ.get("OPENAI_API_KEY") or getpass.getpass("OpenAI API key (hidden): ")
    if not key:
        parser.error("API key required")
    rows = []
    connection = http.client.HTTPSConnection("api.openai.com", timeout=15)
    try:
        for repeat in range(args.repeats):
            for i, case in enumerate(CASES):
                variants = ("default", "none") if (i+repeat)%2 == 0 else ("none", "default")
                for variant in variants:
                    row = {"case": case[0], "repeat": repeat+1, "variant": variant}
                    try:
                        terms, stats = call(connection, key, args.model, case[1], variant)
                        row.update(stats, status="ok", coverage=coverage(case, terms), terms=terms)
                    except (APIError, OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as exc:
                        row.update(status="error", error=str(exc) if isinstance(exc, APIError) else type(exc).__name__)
                        rows.append(row)
                        print(f"{case[0]} {variant}: {row['error']}; stopping, no retry.", flush=True)
                        raise StopIteration
                    rows.append(row)
                    print(f"{case[0]} {variant}: {row['ms']:.0f} ms; evidence {len(row['coverage']['covered'])}/{len(row['coverage']['required'])}", flush=True)
    except StopIteration:
        pass
    finally:
        connection.close()
    report = {"source": SOURCE, "model": args.model, "planned_calls": plan,
              "summary": summarize(rows), "rows": rows}
    if len(rows) != plan:
        report["summary"]["screening"] = "FAIL_OR_INCOMPLETE"
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print("Report: " + args.output)
    return int(report["summary"]["screening"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
