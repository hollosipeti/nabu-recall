"""Dev-only persistent vector cache over the existing keyed Store connection.

Not imported by APP. Use only a temporary synthetic Store in tests.
No inference, external calls, plaintext sidecar or modification of source rows.
"""
from dataclasses import dataclass
import hashlib
import json
import math
import struct
import time

from store import RETENTION_DAYS

TABLE = "experimental_embedding_cache_v1"


@dataclass(frozen=True)
class Snapshot:
    kind: str
    id: int
    text: str
    digest: str


def _snapshot(kind, row):
    parts = [row["fact"]] if kind == "memory" else [row["user_text"], row["assistant_text"]]
    digest = hashlib.sha256(json.dumps(parts, ensure_ascii=False,
                                      separators=(",", ":")).encode("utf-8")).hexdigest()
    text = parts[0] if kind == "memory" else "Felhasználó: " + parts[0] + " Asszisztens: " + parts[1]
    return Snapshot(kind, int(row["id"]), text, digest)


class EmbeddingCache:
    """Single synchronous Store connection; no awaits/threads in transactions.

    model_key must identify the exact model revision, encoder, pooling, tokenizer
    and preprocessing format. Changing it invalidates coverage, not source data.
    """
    def __init__(self, store, model_key, dimension):
        if not isinstance(model_key, str) or not 1 <= len(model_key) <= 256:
            raise ValueError("Invalid model identity")
        if type(dimension) is not int or not 1 <= dimension <= 4096:
            raise ValueError("Invalid dimension")
        self.db = store.db
        self.model_key = model_key
        self.dimension = dimension
        if not self.db.execute("PRAGMA cipher_version").fetchone():
            raise ValueError("SQLCipher required")
        self._idle()
        # Insert triggers also invalidate reused IDs / explicit restore.
        self.db.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS experimental_embedding_cache_v1 (
                kind TEXT NOT NULL CHECK(kind IN ('memory','turn')),
                source_id INTEGER NOT NULL,
                model_key TEXT NOT NULL,
                dimension INTEGER NOT NULL,
                digest TEXT NOT NULL,
                vector BLOB NOT NULL,
                PRIMARY KEY(kind,source_id)
            );
            CREATE TRIGGER IF NOT EXISTS exp_embedding_memory_insert
            AFTER INSERT ON memories BEGIN
                DELETE FROM experimental_embedding_cache_v1
                WHERE kind='memory' AND source_id=NEW.id;
            END;
            CREATE TRIGGER IF NOT EXISTS exp_embedding_memory_update
            AFTER UPDATE OF fact,id ON memories BEGIN
                DELETE FROM experimental_embedding_cache_v1
                WHERE kind='memory' AND source_id IN (OLD.id,NEW.id);
            END;
            CREATE TRIGGER IF NOT EXISTS exp_embedding_memory_delete
            AFTER DELETE ON memories BEGIN
                DELETE FROM experimental_embedding_cache_v1
                WHERE kind='memory' AND source_id=OLD.id;
            END;
            CREATE TRIGGER IF NOT EXISTS exp_embedding_turn_insert
            AFTER INSERT ON turns BEGIN
                DELETE FROM experimental_embedding_cache_v1
                WHERE kind='turn' AND source_id=NEW.id;
            END;
            CREATE TRIGGER IF NOT EXISTS exp_embedding_turn_update
            AFTER UPDATE OF user_text,assistant_text,created,id ON turns BEGIN
                DELETE FROM experimental_embedding_cache_v1
                WHERE kind='turn' AND source_id IN (OLD.id,NEW.id);
            END;
            CREATE TRIGGER IF NOT EXISTS exp_embedding_turn_delete
            AFTER DELETE ON turns BEGIN
                DELETE FROM experimental_embedding_cache_v1
                WHERE kind='turn' AND source_id=OLD.id;
            END;
            CREATE TABLE IF NOT EXISTS experimental_embedding_revision_v1 (
                id INTEGER PRIMARY KEY CHECK(id=1),
                revision INTEGER NOT NULL
            );
            INSERT OR IGNORE INTO experimental_embedding_revision_v1 VALUES(1,0);
            COMMIT;
        """)
        # Revision changes transactionally, including direct SQL, maintenance,
        # metadata-only changes, cache repairs, and writes from other connections.
        # Keep trigger names separate from invalidation triggers.
        with self.db:
            for table in ("memories","turns",TABLE):
                for event in ("INSERT","UPDATE","DELETE"):
                    self.db.execute(
                        f"CREATE TRIGGER IF NOT EXISTS exp_revision_{table}_{event.lower()} "
                        f"AFTER {event} ON {table} BEGIN "
                        "UPDATE experimental_embedding_revision_v1 SET revision=revision+1 WHERE id=1; END;")

    def revision(self):
        self._idle()
        row = self.db.execute("SELECT revision FROM experimental_embedding_revision_v1 WHERE id=1").fetchone()
        if row is None:
            raise RuntimeError("Missing embedding revision")
        return int(row[0])

    def expiration(self, snapshot):
        """First instant any included journal row ages out, independent of writes."""
        return min((value[1]["created"] + RETENTION_DAYS*86400 + 1
                    for key,value in snapshot.items() if key[0]=="turn"),default=None)


    def _idle(self):
        if self.db.in_transaction:
            raise RuntimeError("Cache cannot commit a caller's transaction")

    def _cutoff(self, now):
        return int(time.time() if now is None else now) - RETENTION_DAYS * 86400

    def _sources(self, kind, cutoff, source_id=None):
        if kind == "memory":
            sql, params = "SELECT id,created,updated,fact,source_turn FROM memories WHERE 1=1", []
        elif kind == "turn":
            sql, params = ("SELECT id,created,user_text,assistant_text FROM turns WHERE created>=?",
                           [cutoff])
        else:
            raise ValueError("Unknown source kind")
        if source_id is not None:
            sql += " AND id=?"
            params.append(source_id)
        return self.db.execute(sql + " ORDER BY id", params)

    def pending(self, limit=32, now=None):
        """Bounded backfill batch. The caller encodes outside the DB transaction."""
        if type(limit) is not int or not 1 <= limit <= 128:
            raise ValueError("Invalid batch size")
        self._idle()
        cutoff = self._cutoff(now)
        result = []
        # Query missing or obsolete model/dimension entries, without scanning
        # and decoding the entire existing embedding table in each batch.
        for kind, source, fields, condition, params in (
            ("memory", "memories", "s.id,s.fact", "1=1", []),
            ("turn", "turns", "s.id,s.user_text,s.assistant_text", "s.created>=?", [cutoff]),
        ):
            remaining = limit - len(result)
            if not remaining:
                break
            rows = self.db.execute(
                f"SELECT {fields} FROM {source} s LEFT JOIN {TABLE} c "
                "ON c.kind=? AND c.source_id=s.id AND c.model_key=? AND c.dimension=? "
                f"WHERE {condition} AND c.source_id IS NULL ORDER BY s.id LIMIT ?",
                (kind, self.model_key, self.dimension, *params, remaining))
            result.extend(_snapshot(kind, r) for r in rows)
        return result

    def _encode(self, vector):
        values = tuple(float(v) for v in vector)
        if len(values) != self.dimension or not all(math.isfinite(v) for v in values):
            raise ValueError("Invalid vector")
        norm = math.sqrt(math.fsum(v*v for v in values))
        if not math.isfinite(norm) or norm <= 0:
            raise ValueError("Invalid vector norm")
        return struct.pack("<" + "f"*self.dimension, *(v/norm for v in values))

    def put(self, snapshot, vector, now=None):
        """CAS against source contents after inference. False means discard."""
        if not isinstance(snapshot, Snapshot):
            raise ValueError("Invalid snapshot")
        payload = self._encode(vector)
        self._idle()
        cutoff = self._cutoff(now)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self._sources(snapshot.kind, cutoff, snapshot.id).fetchone()
            if row is None or _snapshot(snapshot.kind, row) != snapshot:
                return False
            self.db.execute(
                f"INSERT OR REPLACE INTO {TABLE}(kind,source_id,model_key,dimension,digest,vector) "
                "VALUES(?,?,?,?,?,?)",
                (snapshot.kind, snapshot.id, self.model_key, self.dimension,
                 snapshot.digest, payload))
        return True

    def _decode(self, blob):
        if not isinstance(blob, bytes) or len(blob) != self.dimension*4:
            return None
        vector = struct.unpack("<" + "f"*self.dimension, blob)
        if not all(math.isfinite(v) for v in vector):
            return None
        if not math.isclose(math.fsum(v*v for v in vector), 1.0,
                            rel_tol=1e-5, abs_tol=1e-5):
            return None
        return vector

    def repair_page(self, after=None, limit=32, now=None):
        """Bounded keyset audit; delete only derived invalid entries.

        Returns (next cursor, removed count). No source data is modified.
        An exhausted page resets to None; worker may start next audit later.
        """
        if type(limit) is not int or not 1 <= limit <= 128:
            raise ValueError("Invalid audit page size")
        if after is not None and (not isinstance(after, tuple) or len(after)!=2
                or after[0] not in ("memory","turn") or type(after[1]) is not int):
            raise ValueError("Invalid audit cursor")
        self._idle()
        cutoff = self._cutoff(now)
        cursor = after or ("", 0)
        removed = 0
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = list(self.db.execute(
                f"SELECT * FROM {TABLE} WHERE kind>? OR (kind=? AND source_id>?) "
                "ORDER BY kind,source_id LIMIT ?", (cursor[0],cursor[0],cursor[1],limit)))
            for row in rows:
                source = self._sources(row["kind"],cutoff,row["source_id"]).fetchone()
                if (source is None or row["model_key"] != self.model_key
                        or row["dimension"] != self.dimension
                        or _snapshot(row["kind"],source).digest != row["digest"]
                        or self._decode(row["vector"]) is None):
                    removed += self.db.execute(
                        f"DELETE FROM {TABLE} WHERE kind=? AND source_id=?",
                        (row["kind"],row["source_id"])).rowcount
        next_cursor = (rows[-1]["kind"],rows[-1]["source_id"]) if len(rows)==limit else None
        return next_cursor, removed

    def complete_vectors(self, now=None, max_sources=10000):
        snapshot = self.complete_snapshot(now=now,max_sources=max_sources)
        return None if snapshot is None else {key: value[2] for key,value in snapshot.items()}

    def complete_snapshot(self, now=None, max_sources=10000):
        """Consistent full coverage or None. Never use a partial/stale index.

        A future runtime must fallback to legacy on None or exceptions. Source
        changes after this snapshot still need final validation before selection.
        """
        if type(max_sources) is not int or not 1 <= max_sources <= 10000:
            raise ValueError("Invalid source cap")
        self._idle()
        cutoff = self._cutoff(now)
        result = {}
        with self.db:
            self.db.execute("BEGIN")
            for kind in ("memory", "turn"):
                for row in self._sources(kind, cutoff):
                    if len(result) >= max_sources:
                        return None
                    snap = _snapshot(kind, row)
                    cached = self.db.execute(
                        f"SELECT digest,vector FROM {TABLE} WHERE kind=? AND source_id=? "
                        "AND model_key=? AND dimension=?",
                        (kind, snap.id, self.model_key, self.dimension)).fetchone()
                    if cached is None or cached["digest"] != snap.digest:
                        return None
                    vector = self._decode(cached["vector"])
                    if vector is None:
                        return None
                    result[(kind,snap.id)] = (snap,dict(row),vector)
        return result

    def sources_match(self, snapshot, now=None):
        """Recheck the entire source set after asynchronous ranking.

        No await between this check and handing over candidate copies.
        Source metadata and newly inserted/deleted records are included.
        """
        self._idle()
        cutoff = self._cutoff(now)
        count = 0
        with self.db:
            self.db.execute("BEGIN")
            for kind in ("memory","turn"):
                for row in self._sources(kind,cutoff):
                    count += 1
                    previous = snapshot.get((kind,row["id"]))
                    if previous is None or dict(row) != previous[1]:
                        return False
        return count == len(snapshot)
