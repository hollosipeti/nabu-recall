"""SQLite journal and durable memories. Verbatim transcript retention: 45 days."""
import sqlcipher3 as sqlite3
from encryption import encrypted_connect
import hashlib
import time
import re
import unicodedata
from functools import lru_cache
import snowballstemmer
from pathlib import Path

def _search_fold(value):
    """Accent-tolerant, Unicode-aware folding for Hungarian speech recognition."""
    if not isinstance(value, str):
        return ""
    return "".join(ch for ch in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(ch))


_RETIREMENT_STEMMER = snowballstemmer.stemmer("hungarian")


def _retirement_words(text):
    return frozenset(_search_fold(_RETIREMENT_STEMMER.stemWord(word))
                     for word in re.findall(r"\w{3,}|\b\d+\b", text.casefold()))

RETENTION_DAYS = 45
LEARNING_REVIEW = 2
LEARNING_DISMISSED = 3

class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = encrypted_connect(path)
        self.db.row_factory = sqlite3.Row
        # SQLite LIKE does not case-fold Hungarian accented letters itself.
        # Multiple LIKE alternatives examine the same fact consecutively.
        # Cache only the most recent fold per connection, not the database.
        self.db.create_function("unicode_fold", 1,
                                lru_cache(maxsize=1)(_search_fold),
                                deterministic=True)
        self.db.create_function("word_prefix_match", 2,
                                lambda value, pattern: bool(re.search(pattern, value)),
                                deterministic=True)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS turns(
            id INTEGER PRIMARY KEY, created INTEGER NOT NULL,
            conversation_id TEXT, user_text TEXT NOT NULL,
            assistant_text TEXT NOT NULL, processed INTEGER NOT NULL DEFAULT 0);
        CREATE INDEX IF NOT EXISTS turns_created ON turns(created);
        CREATE TABLE IF NOT EXISTS historical_only(
            turn_id INTEGER PRIMARY KEY, created INTEGER NOT NULL, digest BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS retired_memory_evidence(
            id INTEGER PRIMARY KEY, retired_at INTEGER NOT NULL, last_turn_id INTEGER NOT NULL,
            before_text TEXT NOT NULL, after_text TEXT);
        CREATE TABLE IF NOT EXISTS edit_receipts(
            operation_id TEXT PRIMARY KEY NOT NULL, fingerprint BLOB NOT NULL,
            legacy INTEGER NOT NULL, created INTEGER NOT NULL,
            action TEXT NOT NULL, message TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS edit_receipts_legacy ON edit_receipts(fingerprint,created)
            WHERE legacy=1;
        CREATE TABLE IF NOT EXISTS memories(
            id INTEGER PRIMARY KEY, created INTEGER NOT NULL,
            updated INTEGER NOT NULL, fact TEXT NOT NULL,
            source_turn INTEGER, UNIQUE(fact));
        """)
        self.db.commit()
        from maintenance import init_schema
        init_schema(self)
        self.fact_bridge = None
        self._appends = 0

    def enable_fact_memory(self):
        from fact_bridge import FactBridge
        if self.fact_bridge is None:
            self.fact_bridge = FactBridge(self)

    def edit_revision(self):
        """Detect changed inputs across awaits, ignoring newly appended journal rows."""
        return (self.db.total_changes - self._appends,
                self.db.execute("PRAGMA data_version").fetchone()[0])

    def add_turn(self, user, assistant, conversation_id="", created=None, *, processed=False):
        with self.db:
            timestamp = int(time.time()) if created is None else int(created)
            # SQLite INTEGER PRIMARY KEY may reuse the last deleted ID.
            # Preserve exact-ID restoration of archived journal rows.
            highest_archive = self.db.execute(
                "SELECT MAX(id) FROM journal_archive"
            ).fetchone()[0]
            if highest_archive is not None:
                highest_active = self.db.execute(
                    "SELECT MAX(id) FROM turns"
                ).fetchone()[0] or 0
                next_id = max(highest_active, highest_archive) + 1
                turn_id = self.db.execute(
                    "INSERT INTO turns(id,created,conversation_id,user_text,assistant_text,processed)"
                    " VALUES(?,?,?,?,?,?)",
                    (next_id, timestamp, conversation_id, user, assistant, int(processed))
                ).lastrowid
            else:
                turn_id = self.db.execute(
                    "INSERT INTO turns(created,conversation_id,user_text,assistant_text,processed)"
                    " VALUES(?,?,?,?,?)",
                    (timestamp, conversation_id, user, assistant, int(processed))).lastrowid
        self._appends += 1
        return turn_id

    def pending(self, limit=20):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM turns WHERE processed=0 ORDER BY id LIMIT ?", (limit,))]

    def learning_review(self):
        return [dict(row) for row in self.db.execute(
            "SELECT * FROM turns WHERE processed=? ORDER BY id LIMIT 35", (LEARNING_REVIEW,))]

    def resolve_learning_review(self, turn_id, fingerprint, retry):
        with self.db:
            row = self.db.execute("SELECT * FROM turns WHERE id=? AND processed=?",
                                  (turn_id, LEARNING_REVIEW)).fetchone()
            if row is None or self._fingerprint(row).hex() != fingerprint:
                return False
            self.db.execute("UPDATE turns SET processed=? WHERE id=? AND processed=?",
                            (0 if retry else LEARNING_DISMISSED, turn_id, LEARNING_REVIEW))
            return True

    def clear_test_memory(self):
        """Atomically erase test memories and every replay/undo source, not keys."""
        tables = ("memories", "turns", "journal_archive", "historical_only",
                  "maintenance_history", "edit_receipts")
        with self.db:
            counts = {table: self.db.execute(
                f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in tables}
            for table in tables:
                self.db.execute(f"DELETE FROM {table}")
            self.db.execute("DELETE FROM retired_memory_evidence")
        return counts

    def processed(self, ids):
        if ids:
            with self.db:
                self.db.executemany("UPDATE turns SET processed=1 WHERE id=?", [(i,) for i in ids])

    def purge(self, now=None):
        cutoff = (int(time.time()) if now is None else int(now)) - RETENTION_DAYS * 86400
        with self.db:
            self.db.execute("DELETE FROM edit_receipts WHERE legacy=1 AND created < ?", (cutoff,))
            deleted = self.db.execute("DELETE FROM turns WHERE created < ?", (cutoff,)).rowcount
            self.db.execute("DELETE FROM historical_only WHERE created < ?", (cutoff,))
            self.db.execute("DELETE FROM retired_memory_evidence WHERE retired_at < ?", (cutoff,))
            # Archived transcripts have exactly the same 45-day retention.
            self.db.execute("DELETE FROM journal_archive WHERE created < ?", (cutoff,))
            # Reversible old memory edits expire after seven days, so deleted facts
            # cannot be retained indefinitely in maintenance history.
            self.db.execute(
                "DELETE FROM maintenance_history WHERE kind='memory' AND created < ?",
                ((int(time.time()) if now is None else int(now)) - 7 * 86400,)
            )
            return deleted

    def candidates(self, terms, recent=12, max_matches=45):
        cutoff = int(time.time()) - RETENTION_DAYS * 86400
        rows = [dict(r) for r in self.db.execute(
            "SELECT id,created,user_text,assistant_text FROM turns WHERE created>=? ORDER BY id DESC LIMIT ?",
            (cutoff, recent))]
        seen = {r["id"] for r in rows}
        for term in terms[:12]:
            if not isinstance(term, str) or not 2 <= len(term) <= 80:
                continue
            term = _search_fold(term)
            if len(term) < 2:
                continue
            term = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            sql = ("SELECT id,created,user_text,assistant_text FROM turns WHERE created>=? "
                   "AND (unicode_fold(user_text) LIKE ? ESCAPE '\\' "
                   "OR unicode_fold(assistant_text) LIKE ? ESCAPE '\\') "
                   "ORDER BY id DESC LIMIT ?")
            for r in self.db.execute(sql, (cutoff, "%" + term + "%", "%" + term + "%", max_matches)):
                if r["id"] not in seen:
                    rows.append(dict(r))
                    seen.add(r["id"])
                    if len(seen) >= recent + max_matches:
                        return rows
        return rows

    def memory_list(self, limit=200):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM memories ORDER BY updated DESC, id DESC LIMIT ?", (limit,))]

    def memory_by_id(self, memory_id):
        row = self.db.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
        return dict(row) if row is not None else None

    def memory_page(self, after_id=0, limit=200):
        """Stable keyset paging over every durable fact, not the latest 200."""
        if type(after_id) is not int or after_id < 0:
            raise ValueError("Invalid memory cursor")
        limit = min(max(int(limit), 1), 200)
        return [dict(r) for r in self.db.execute(
            "SELECT id, created, updated, fact, source_turn FROM memories "
            "WHERE id > ? ORDER BY id LIMIT ?", (after_id, limit)
        )]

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

    @classmethod
    def recall_search_terms(cls, query, ai_terms):
        """Keep semantic and lexical evidence, including Hungarian stems.

        Stemming is retrieval-only: never rewrite a fact, a name in a response,
        or the text used by identity checks.
        """
        local = cls.memory_query_terms(query)
        semantic = list(ai_terms[:10])
        stemmer = snowballstemmer.stemmer("hungarian")
        stems = [stemmer.stemWord(word) for word in local if len(word) >= 5
                 and word.isalpha()]
        primary = semantic[:6] + local[:6]
        supplemental = semantic[6:] + local[6:]
        supplemental += [stem for stem in stems if len(stem) >= 4]
        return primary, supplemental

    def memory_search(self, terms, limit=160, *, supplemental=(), without_property_names=False):
        """Rank matches across the FULL memory table; bounded output for AI.

        Preserve the original substring search for primary terms. Supplemental
        terms match at word starts, so e.g. "hely" does not retrieve every
        "műhely" fact. The relevance selector still receives the original query.
        """
        if not isinstance(terms, (list, tuple)):
            return []

        def normalize(values, cap):
            result = []
            for term in values[:cap]:
                if not isinstance(term, str):
                    continue
                term = term.strip()
                if 2 <= len(term) <= 80 and term not in result:
                    result.append(term)
            return result

        clean = normalize(terms, 12)
        folded = [_search_fold(s) for s in clean]
        exact = [s.casefold() for s in clean]
        extra = []
        seen = set(folded)
        for term in normalize(supplemental, 22):
            folded_term = _search_fold(term)
            if folded_term and folded_term not in seen:
                extra.append(term)
                seen.add(folded_term)
        if not clean and not extra:
            return []
        limit = min(max(int(limit), 1), 200)
        source = "memories"
        content = "fact"
        if without_property_names:
            # Structured property names describe fields, not target identities.
            # Verbatim legacy text is still searched in full.
            source = """(
                SELECT m.*, CASE WHEN p.opaque=0 AND p.rendered=m.fact
                    THEN coalesce(e.owner, '') || ' ' || e.label || ' ' || f.value
                    ELSE m.fact END AS searchable
                FROM memories m LEFT JOIN fact_projection p ON p.memory_id=m.id
                LEFT JOIN fact f ON f.id=p.fact_id LEFT JOIN entity e ON e.id=f.entity_id
            )"""
            content = "searchable"
        # One full-table search; no newest-first window before matching.
        conditions = [f"unicode_fold({content}) LIKE ? ESCAPE '\\'" for term in clean]
        patterns = ["%" + term.replace("\\", "\\\\")
                    .replace("%", "\\%").replace("_", "\\_") + "%"
                    for term in folded]

        def prefix_expression(terms):
            return r"(?<!\w)(?:" + "|".join(re.escape(term) for term in terms) + ")"

        extra_exact = [re.compile(prefix_expression([term.casefold()])) for term in extra]
        extra_folded = [re.compile(prefix_expression([_search_fold(term)])) for term in extra]
        if extra:
            conditions.append(f"word_prefix_match(unicode_fold({content}), ?)")
            patterns.append(prefix_expression([_search_fold(term) for term in extra]))
        extra_field = ", searchable" if without_property_names else ""
        rows = [dict(r) for r in self.db.execute(
            f"SELECT id, created, updated, fact, source_turn{extra_field} "
            f"FROM {source} WHERE " + " OR ".join(conditions), patterns
        )]

        def rank(row):
            text = row[content]
            fact = text.casefold()
            folded_fact = _search_fold(text)
            return (-sum(1 for term in exact if term in fact)
                    -sum(1 for term in extra_exact if term.search(fact)),
                    -sum(1 for term in folded if term in folded_fact)
                    -sum(1 for term in extra_folded if term.search(folded_fact)),
                    -row["updated"], -row["id"])

        rows.sort(key=rank)
        selected = rows[:limit]
        if without_property_names:
            for row in selected:
                del row["searchable"]
        return selected

    def memory_duplicate_page(self, after_id=0, max_memories=120):
        """Find exact or reordered-token duplicates across ALL durable memories.

        This conservative lexical prefilter is not semantic equivalence and does
        not authorize deletion. Keyset cursor follows the smallest group ID.
        """
        if type(after_id) is not int or after_id < 0:
            raise ValueError("Invalid cursor")
        max_memories = min(max(int(max_memories), 2), 160)
        excluded = {"a", "az", "egy", "és", "es", "van", "volt"}
        groups = {}
        for r in self.db.execute(
                "SELECT id,fact FROM memories ORDER BY id"):
            tokens = re.findall(r"[^\W_]+", r["fact"].casefold(),
                                flags=re.UNICODE)
            key = tuple(sorted(t for t in tokens if t not in excluded))
            if len(key) < 2:
                continue
            group = groups.setdefault(key, [])
            if len(group) < 8:
                group.append(int(r["id"]))
        distinct = sorted((g for g in groups.values()
                           if len(g) >= 2 and g[0] > after_id),
                          key=lambda g: g[0])
        selected = []
        capacity = 0
        last_group_start = after_id
        consumed_groups = 0
        for group in distinct:
            if capacity + len(group) > max_memories:
                break
            selected.extend(group)
            capacity += len(group)
            consumed_groups += 1
            last_group_start = group[0]
        rows = []
        if selected:
            values = ",".join("?" * len(selected))
            rows = [dict(r) for r in self.db.execute(
                "SELECT id,created,updated,fact,source_turn FROM memories "
                "WHERE id IN (%s) ORDER BY id" % values, selected
            )]
        return {"memories": rows, "groups": consumed_groups,
                "cursor": last_group_start,
                "more": len(distinct) > consumed_groups}

    def _apply_operations(self, operations, source_turn=None):
        now = int(time.time())
        for op in operations:
            if not isinstance(op, dict):
                continue
            action = op.get("action")
            fact_source = op.get("source_turn", source_turn)
            if type(fact_source) is not int:
                fact_source = None
            fact = str(op.get("fact", "")).strip()[:1500]
            if action == "add" and fact:
                self.db.execute(
                    "INSERT OR IGNORE INTO memories(created,updated,fact,source_turn) VALUES(?,?,?,?)",
                    (now, now, fact, fact_source))
            elif action == "update" and fact and type(op.get("id")) is int:
                self.db.execute(
                    "UPDATE memories SET fact=?,updated=?,source_turn=? WHERE id=?",
                    (fact, now, fact_source, op["id"]))
            elif action == "delete" and type(op.get("id")) is int:
                self.db.execute("DELETE FROM memories WHERE id=?", (op["id"],))

    def apply(self, operations, source_turn=None):
        with self.db:
            self._apply_operations(operations, source_turn)

    def apply_learning_batch(self, operations, turn_ids, source_turn=None):
        """Commit learned facts and journal acknowledgements together."""
        ids = [x for x in turn_ids if type(x) is int]
        with self.db:
            self._apply_operations(operations, source_turn)
            if ids:
                self.db.executemany(
                    "UPDATE turns SET processed=1 WHERE id=?",
                    [(x,) for x in ids])

    def apply_confirmed(self, op):
        """Apply one checked operation and confirm a real database change."""
        action = op["action"]
        with self.db:
            if action == "delete":
                cursor = self.db.execute("DELETE FROM memories WHERE id=?", (op["id"],))
                return cursor.rowcount == 1
            if action == "update":
                cursor = self.db.execute(
                    "UPDATE memories SET fact=?,updated=? WHERE id=?",
                    (op["fact"].strip(), int(time.time()), op["id"]))
                return cursor.rowcount == 1
            if action == "add":
                cursor = self.db.execute(
                    "INSERT OR IGNORE INTO memories(created,updated,fact) VALUES(?,?,?)",
                    (int(time.time()), int(time.time()), op["fact"].strip()))
                return cursor.rowcount == 1
        return False

    @staticmethod
    def _fingerprint(turn):
        # IDs can be reused after purge. Never suppress a different new turn.
        content = (turn["created"], turn["user_text"], turn["assistant_text"])
        return hashlib.sha256(repr(content).encode()).digest()

    def current_turns(self, turns):
        if not turns:
            return []
        if not self.db.execute("SELECT 1 FROM historical_only LIMIT 1").fetchone():
            return turns
        marks = ",".join("?" for _ in turns)
        suppressed = dict(self.db.execute(
            f"SELECT turn_id,digest FROM historical_only WHERE turn_id IN ({marks})",
            [t["id"] for t in turns]))
        return [t for t in turns if t["id"] not in suppressed
                or self._fingerprint(t) != suppressed[t["id"]]]

    def retirements_for(self, turns):
        """Local evidence, bounded by the turn timestamps and IDs, for write validation."""
        if not turns:
            return
        rows = self.db.execute(
            "SELECT retired_at,last_turn_id,before_text FROM retired_memory_evidence "
            "WHERE retired_at >= ? AND last_turn_id >= ?",
            (min(turn["created"] for turn in turns), min(turn["id"] for turn in turns)))
        for row in rows:
            old_ids = [turn["id"] for turn in turns if turn["id"] <= row["last_turn_id"]
                       and turn["created"] <= row["retired_at"]]
            if old_ids:
                yield {"turn_ids": old_ids, "before": row["before_text"]}

    def retired_journal_ids(self, turns, *, hints=""):
        """Find old candidate transcripts containing a retired value, without exporting it."""
        words = {turn["id"]: _retirement_words(turn["user_text"]) | _retirement_words(turn["assistant_text"])
                 for turn in turns}
        subjects = _retirement_words(hints)
        affected = set()
        for item in self.retirements_for(turns):
            before = item["before"]
            label, delimiter, detail = before.partition(" — ")
            value = detail.partition(": ")[2] if delimiter else ""
            retired = _retirement_words(value or before)
            if retired:
                subject = _retirement_words(label.rsplit(": ", 1)[-1]) if value else frozenset()
                # The search terms can bind an alias. A matching value alone
                # does not make an unrelated old transcript historical-only.
                affected.update(turn_id for turn_id in item["turn_ids"] if retired <= words[turn_id]
                                and subject <= (words[turn_id] | subjects))
        return affected

    def current_journal(self, turns, *, hints=""):
        eligible = self.current_turns(turns)
        retired = self.retired_journal_ids(eligible, hints=hints)
        return [turn for turn in eligible if turn["id"] not in retired]

    def _retire_sources(self, operations, *, exact_only=False):
        """Keep transcripts readable as history, including after archive restore."""
        stemmer = snowballstemmer.stemmer("hungarian") if not exact_only else None
        evidence_words = []
        sources = set()
        last_turn_id = self.db.execute(
            "SELECT COALESCE(MAX(id),0) FROM "
            "(SELECT id FROM turns UNION ALL SELECT id FROM journal_archive)").fetchone()[0]
        now = int(time.time())
        for op in operations:
            row = self.db.execute("SELECT fact,source_turn FROM memories WHERE id=?",
                                  (op["id"],)).fetchone()
            if row is None or row["fact"] != op["before"]:
                raise ValueError("Stale memory plan")
            sources.add(row["source_turn"])
            if stemmer:
                anchor = stemmer.stemWord(op["anchor"].casefold())
                words = {stemmer.stemWord(word) for word in re.findall(r"\w{3,}", op["before"].casefold())}
                required = {
                    stemmer.stemWord(word)
                    for field in ("owner", "value")
                    for word in re.findall(r"\w+", (op.get(field) or "").casefold())
                }
                evidence_words.append((anchor, words, required))
            if last_turn_id:
                self.db.execute(
                    "INSERT INTO retired_memory_evidence(retired_at,last_turn_id,before_text,after_text) "
                    "VALUES(?,?,?,?)", (now, last_turn_id, op["before"], op.get("fact")))
        for table in ("turns", "journal_archive"):
            for turn in self.db.execute(
                    f"SELECT id,created,user_text,assistant_text FROM {table}"):
                turn_words = {stemmer.stemWord(word) for word in re.findall(
                    r"\w+", (turn["user_text"] + " " + turn["assistant_text"]).casefold())} if stemmer else set()
                if turn["id"] in sources or any(
                        anchor in turn_words and required <= turn_words
                        and len(words & turn_words) >= min(2, len(words))
                        for anchor, words, required in evidence_words):
                    self.db.execute("INSERT OR REPLACE INTO historical_only VALUES(?,?,?)",
                                    (turn["id"], turn["created"], self._fingerprint(turn)))

    def edit_receipt(self, operation_id, fingerprint):
        if operation_id is not None:
            return self.db.execute("SELECT * FROM edit_receipts WHERE operation_id=?",
                                   (operation_id,)).fetchone()
        return self.db.execute(
            "SELECT * FROM edit_receipts WHERE legacy=1 AND fingerprint=? AND created>=? "
            "ORDER BY created DESC LIMIT 1", (fingerprint, int(time.time()) - 60)).fetchone()

    def apply_confirmed_batch(self, operations, *, before_commit=None, receipt=None):
        """All-or-nothing explicit writes; exact repeats are successful no-ops."""
        changed = 0
        with self.db:
            if operations and "anchor" in operations[0]:
                self.db.execute("BEGIN IMMEDIATE")
                self._retire_sources(operations)
            for op in operations:
                action = op["action"]
                if action == "delete":
                    cursor = self.db.execute("DELETE FROM memories WHERE id=?", (op["id"],))
                elif action == "update":
                    fact = op["fact"].strip()
                    row = self.db.execute("SELECT fact FROM memories WHERE id=?", (op["id"],)).fetchone()
                    if row is None:
                        raise ValueError("Missing target")
                    if row[0] == fact:
                        continue
                    cursor = self.db.execute("UPDATE memories SET fact=?,updated=? WHERE id=?",
                                             (fact, int(time.time()), op["id"]))
                elif action == "add":
                    fact = op["fact"].strip()
                    cursor = self.db.execute("INSERT OR IGNORE INTO memories(created,updated,fact) VALUES(?,?,?)",
                                             (int(time.time()), int(time.time()), fact))
                    if cursor.rowcount == 0:
                        if self.db.execute("SELECT 1 FROM memories WHERE fact=?", (fact,)).fetchone():
                            continue
                        raise ValueError("Insert not confirmed")
                else:
                    raise ValueError("Unknown action")
                if cursor.rowcount != 1:
                    raise ValueError("Write not confirmed")
                changed += 1
            if receipt is not None:
                operation_id, fingerprint, legacy, action, message = receipt
                if changed or action != "update":
                    if not changed:
                        message = "Ez az információ már szerepel a memóriában."
                    self.db.execute(
                        "INSERT INTO edit_receipts(operation_id,fingerprint,legacy,created,action,message) "
                        "VALUES(?,?,?,?,?,?)",
                        (operation_id, fingerprint, legacy, int(time.time()), action, message))
            if before_commit is not None:
                before_commit()  # Any exception rolls back facts and historical markers.
        return changed

    def remove_memory(self, id):
        with self.db:
            return self.db.execute("DELETE FROM memories WHERE id=?", (id,)).rowcount

    def statistics(self):
        row = self.db.execute(
            "SELECT COUNT(*) AS turns, COALESCE(SUM(CASE WHEN processed=0 THEN 1 ELSE 0 END),0) AS pending, "
            "MIN(created) AS oldest, MAX(created) AS newest FROM turns"
        ).fetchone()
        memories = self.db.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
        return {"turns": row["turns"], "pending": row["pending"],
                "memories": memories, "oldest": row["oldest"], "newest": row["newest"],
                "retention_days": RETENTION_DAYS}

    def journal_integrity_summary(self):
        """Read-only audit; no user or assistant text in the report."""
        row = self.db.execute(
            "SELECT COUNT(*) AS total, "
            "COALESCE(SUM(CASE WHEN TRIM(assistant_text) = '' THEN 1 ELSE 0 END),0) AS missing, "
            "COALESCE(SUM(CASE WHEN TRIM(assistant_text) = '' AND processed = 1 THEN 1 ELSE 0 END),0) AS missing_processed, "
            "COALESCE(SUM(CASE WHEN TRIM(assistant_text) = '' AND processed = 0 THEN 1 ELSE 0 END),0) AS missing_pending, "
            "COALESCE(SUM(CASE WHEN TRIM(assistant_text) <> '' THEN 1 ELSE 0 END),0) AS complete "
            "FROM turns"
        ).fetchone()
        sample_ids = [int(item[0]) for item in self.db.execute(
            "SELECT id FROM turns WHERE TRIM(assistant_text) = '' "
            "ORDER BY id DESC LIMIT 20"
        )]
        # Provenance statistics are read-only; never interpret as deletion approval.
        refs = self.db.execute(
            "SELECT "
            "(SELECT COUNT(*) FROM memories m WHERE m.source_turn IN "
            "(SELECT t.id FROM turns t WHERE TRIM(t.assistant_text) = '')) AS referenced_memories, "
            "(SELECT COUNT(*) FROM turns t WHERE TRIM(t.assistant_text) = '' "
            "AND EXISTS (SELECT 1 FROM memories m WHERE m.source_turn=t.id)) AS referenced_turns, "
            "(SELECT COUNT(*) FROM turns t WHERE TRIM(t.assistant_text) = '' AND t.processed=1 "
            "AND NOT EXISTS (SELECT 1 FROM memories m WHERE m.source_turn=t.id)) AS unreferenced_processed, "
            "(SELECT COUNT(*) FROM memories m WHERE m.source_turn IS NOT NULL "
            "AND NOT EXISTS (SELECT 1 FROM turns t WHERE t.id=m.source_turn)) AS orphan_sources"
        ).fetchone()
        referenced_ids = [int(x[0]) for x in self.db.execute(
            "SELECT t.id FROM turns t WHERE TRIM(t.assistant_text) = '' "
            "AND EXISTS (SELECT 1 FROM memories m WHERE m.source_turn=t.id) "
            "ORDER BY t.id DESC LIMIT 20"
        )]
        return {
            "total": int(row["total"]),
            "missing": int(row["missing"]),
            "missing_processed": int(row["missing_processed"]),
            "missing_pending": int(row["missing_pending"]),
            "complete": int(row["complete"]),
            "sample_missing_ids": sample_ids,
            "referenced_memories": int(refs["referenced_memories"]),
            "referenced_turns": int(refs["referenced_turns"]),
            "unreferenced_processed": int(refs["unreferenced_processed"]),
            "orphan_sources": int(refs["orphan_sources"]),
            "sample_referenced_ids": referenced_ids,
        }

    def journal_cleanup_preview(self):
        """Read-only classification of incomplete journal rows, no deletion approval.

        Classes are disjoint and total exactly the count of blank assistant replies.
        A source_turn link is provenance, not an authorization to delete anything.
        """
        cases = (
            ("pending", "t.processed = 0"),
            ("linked", "t.processed = 1 AND EXISTS "
             "(SELECT 1 FROM memories m WHERE m.source_turn = t.id)"),
            ("unlinked", "t.processed = 1 AND NOT EXISTS "
             "(SELECT 1 FROM memories m WHERE m.source_turn = t.id)"),
        )
        result = {}
        for name, condition in cases:
            where = "TRIM(t.assistant_text) = '' AND " + condition
            result[name] = {
                "count": int(self.db.execute(
                    "SELECT COUNT(*) FROM turns t WHERE " + where
                ).fetchone()[0]),
                "sample_ids": [int(r[0]) for r in self.db.execute(
                    "SELECT t.id FROM turns t WHERE " + where +
                    " ORDER BY t.id DESC LIMIT 10"
                )],
            }
        return result

    def recent_turns(self, limit=35):
        return [dict(r) for r in self.db.execute(
            "SELECT id,created,conversation_id,user_text,assistant_text,processed "
            "FROM turns ORDER BY id DESC LIMIT ?", (min(int(limit), 100),))]
