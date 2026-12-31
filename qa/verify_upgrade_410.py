"""Offline release gate: seed with the pinned 4.1.0 code; verify in the new image.

Only synthetic data, no actual Home Assistant volume, no OpenAI requests.
The clean fixture models a graceful Supervisor stop; the WAL fixture includes
committed but uncheckpointed data. Verify complete rows, not just row counts.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

TABLES = ("turns", "memories", "journal_archive", "maintenance_history")
HEADER = b"SQLite format 3\x00"
VERSION = "5.3.1-alpha.1"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def snapshot(store):
    return {table: [dict(row) for row in store.db.execute(
        f"SELECT * FROM {table} ORDER BY id")] for table in TABLES}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed(root, legacy, candidate, legacy_version="4.1.0"):
    import yaml
    old_config = yaml.safe_load((legacy / "config.yaml").read_text())
    new_config = yaml.safe_load((candidate / "config.yaml").read_text())
    require(old_config["version"] == legacy_version, "Unexpected legacy APP version")
    require(new_config["version"] == VERSION, "Unexpected candidate APP version")
    for field in ("slug", "name", "arch", "ports", "ingress", "ingress_port"):
        require(old_config[field] == new_config[field], f"APP identity changed: {field}")
    old_run = (legacy / "run.sh").read_text()
    if legacy_version == "4.1.0":
        # Account for the previously introduced key vault and developer toggle.
        del old_config["options"]["openai_api_key"]
        del old_config["schema"]["openai_api_key"]
        old_config["options"]["developer_mode"] = False
        old_config["schema"]["developer_mode"] = "bool"
        old_run = old_run.replace('export OPENAI_API_KEY="$(jq -r \'.openai_api_key // ""\' /data/options.json)"\n', "")
        old_run = old_run.replace("export DB_PATH=", 'export DEVELOPER_MODE="$(jq -r \'.developer_mode // false\' /data/options.json)"\nexport DB_PATH=')
    defaults = new_config["options"]
    require(defaults["recall_search_mode"] == "reference", "Upgrade must opt in to combined search")
    require(defaults["openai_model"] == "gpt-6-luna", "Unexpected new installation model")
    require(new_config["schema"]["recall_search_mode"] == "list(reference|combined)", "Invalid mode schema")
    legacy_has_mode = "recall_search_mode" in old_config["options"]
    if not legacy_has_mode:
        new_config["options"].pop("recall_search_mode")
        new_config["schema"].pop("recall_search_mode")
    defaults["openai_model"] = old_config["options"]["openai_model"]
    for field in ("options", "schema"):
        require(old_config[field] == new_config[field], f"APP options changed: {field}")
    new_run = (candidate / "run.sh").read_text().replace("gpt-6-luna", old_config["options"]["openai_model"])
    mode_lines = [line for line in new_run.splitlines(keepends=True) if line.startswith("export RECALL_SEARCH_MODE=")]
    require(len(mode_lines) == 1 and 'reference' in mode_lines[0], "Invalid mode fallback")
    require(old_run == (new_run if legacy_has_mode else new_run.replace(mode_lines[0], "")),
            "APP run configuration/data path changed")
    require((legacy / "encryption.py").read_bytes() == (candidate / "encryption.py").read_bytes(),
            "Encryption implementation changed")
    require((legacy.parent / "repository.yaml").read_bytes() ==
            (candidate.parent / "repository.yaml").read_bytes(), "Repository identity changed")
    sys.path.insert(0, str(legacy))
    from store import Store
    from maintenance import cleanup_preview, cleanup_commit
    clean = root / "clean"
    wal = root / "wal"
    data = clean / "data"
    data.mkdir(parents=True)
    (wal / "data").mkdir(parents=True)
    path = data / "recall.sqlite3"
    options = data / "options.json"
    options.write_text(json.dumps({
        "openai_api_key": "synthetic-not-an-api-key",
        "openai_model": "synthetic-model",
        "bridge_token": "synthetic-test-bridge-token-0000000000",
        "dashboard_password": "synthetic-test-password",
    }, ensure_ascii=False))
    store = Store(path)
    try:
        # Keep committed writes in WAL until the old connection closes.
        store.db.execute("PRAGMA wal_autocheckpoint=0")
        now = int(time.time())
        recent = store.add_turn("A próbadoboz a felső polcon van.", "Rendben.", "teszt", now - 60)
        expired = store.add_turn("Régi próbanapló.", "Rendben.", "régi", now - 46 * 86400)
        blank = store.add_turn("Archiválható mesterséges sor.", "", "archív", now - 300)
        pending = store.add_turn("Feldolgozásra váró próbasor.", "Rendben.", "függő", now - 10)
        store.processed([recent, expired, blank])
        store.apply([{"action": "add", "fact": "A próbadoboz a felső polcon van."}], source_turn=recent)
        store.apply([{"action": "add", "fact": "A nagyon régi próbatény megmarad."}], source_turn=expired)
        store.apply([{"action": "add", "fact": f"Mesterséges tartós próbatény {i}."} for i in range(250)])
        with store.db:
            store.db.execute("UPDATE memories SET created=?,updated=? WHERE source_turn=?",
                             (now - 46 * 86400, now - 46 * 86400, expired))
        preview = cleanup_preview(store)
        cleanup_commit(store, preview["digest"], preview["count"])
        # All rows, every column, including IDs, timestamps, source_turn,
        # pending state, audit records, and archived transcripts.
        expected = {
            "now": now, "expired": expired, "pending": pending,
            "legacy_version": legacy_version,
            "rows": snapshot(store), "key_sha256": sha(path.with_suffix(".key")),
            "options_sha256": sha(options),
        }
        require(len(expected["rows"]["memories"]) == 252, "Incomplete fixture")
        require(len(expected["rows"]["journal_archive"]) == 1, "Missing archive fixture")
        require(len(expected["rows"]["maintenance_history"]) == 1, "Missing history fixture")
        require(path.read_bytes()[:16] != HEADER, "Fixture is not encrypted")
        wal_path = Path(str(path) + "-wal")
        require(wal_path.stat().st_size > 32, "No committed WAL fixture")
        for file in data.iterdir():
            if file.is_file():
                shutil.copy2(file, wal / "data" / file.name)
        for directory in (clean, wal):
            (directory / "expected.json").write_text(json.dumps(expected, ensure_ascii=False))
    finally:
        store.db.close()
    code = legacy_version.replace(".", "")
    print(f"LEGACY_{code}_SEED_OK: 252 memories; active, archived, pending and expired journal; clean and WAL fixtures")


def verify(root, source):
    sys.path.insert(0, str(source))
    path = root / "data" / "recall.sqlite3"
    expected = json.loads((root / "expected.json").read_text())
    require(path.is_file() and path.with_suffix(".key").is_file(), "Missing legacy database/key")
    os.environ["DB_PATH"] = str(path)
    os.environ.pop("OPENAI_API_KEY", None)
    from store import Store
    import server
    store = server.store
    try:
        store.enable_fact_memory()
        require(server.state["version"] == VERSION, "Incorrect runtime version")
        require(server.ai is None, "Network AI must be disabled")
        require(store.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Database integrity failure")
        require(snapshot(store) == expected["rows"], "Rows changed during candidate startup")
        mapped = list(store.db.execute(
            "SELECT p.memory_id, f.value FROM fact_projection p JOIN fact f ON f.id=p.fact_id "
            "WHERE p.opaque=1 ORDER BY p.memory_id"))
        require([tuple(row) for row in mapped] ==
                [(row["id"], row["fact"]) for row in expected["rows"]["memories"]],
                "Lossy fact migration")
        require(sha(path.with_suffix(".key")) == expected["key_sha256"], "Legacy key changed")
        require(sha(root / "data" / "options.json") == expected["options_sha256"], "APP options changed")
        # Confirm both old and oldest durable rows are accessible, including
        # records older than the dashboard's single-page cap.
        paged = store.memory_page()
        paged += store.memory_page(after_id=paged[-1]["id"])
        require(paged == expected["rows"]["memories"], "Durable memory paging lost rows")
        results = store.memory_search(["próbadoboz", "felső polcon"])
        require(any(row["fact"] == "A próbadoboz a felső polcon van." for row in results),
                "Existing durable memory cannot be retrieved")
        require([row["id"] for row in store.pending()] == [expected["pending"]], "Pending journal changed")
        asyncio.run(server.process_pending())
        require(snapshot(store) == expected["rows"], "Offline worker changed old rows")
        # Exercise only the established retention rule: the obsolete journal
        # row may expire; the linked old durable fact must survive unchanged.
        require(store.purge(now=expected["now"]) == 1, "Unexpected retention result")
        after = dict(expected["rows"])
        after["turns"] = [row for row in after["turns"] if row["id"] != expected["expired"]]
        require(snapshot(store) == after, "Retention changed non-expired rows or durable memories")
        # One controlled write after migration, then restart and prove all
        # preexisting data plus the new fact are still there.
        new_fact = "Új mesterséges emlék a frissítés után."
        require(store.apply_confirmed({"action": "add", "fact": new_fact}), "New durable write failed")
        new_rows = snapshot(store)
        require(new_rows["memories"][:-1] == after["memories"], "Existing durable rows modified by new write")
        require(new_rows["memories"][-1]["fact"] == new_fact, "New durable fact missing")
        require(all(new_rows[t] == after[t] for t in TABLES if t != "memories"), "Unrelated rows changed")
    finally:
        store.db.close()
    reopened = Store(path)
    try:
        reopened.enable_fact_memory()
        require(snapshot(reopened) == new_rows, "Data changed after restart")
        require(reopened.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Restart integrity failure")
        require(sha(path.with_suffix(".key")) == expected["key_sha256"], "Key changed after restart")
        require(sha(root / "data" / "options.json") == expected["options_sha256"], "Options changed after restart")
        require(path.read_bytes()[:16] != HEADER, "Database no longer encrypted")
    finally:
        reopened.db.close()
    code = expected.get("legacy_version", "4.1.0").replace(".", "")
    print(f"UPGRADE_{code}_OK ({root.name}): 252/252 durable rows, journal, archive, history, key and options; restart/writes OK")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("seed")
    make.add_argument("root", type=Path)
    make.add_argument("legacy", type=Path)
    make.add_argument("candidate", type=Path)
    make.add_argument("--legacy-version", default="4.1.0")
    check = sub.add_parser("verify")
    check.add_argument("root", type=Path)
    check.add_argument("source", type=Path)
    args = parser.parse_args()
    if args.command == "seed":
        seed(args.root.resolve(), args.legacy.resolve(), args.candidate.resolve(), args.legacy_version)
    else:
        verify(args.root.resolve(), args.source.resolve())


if __name__ == "__main__":
    main()
