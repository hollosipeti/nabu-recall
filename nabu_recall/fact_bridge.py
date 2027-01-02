"""Transactional bridge between fact IDs and the existing APP memory projection."""
import re
import time
from collections import defaultdict

import snowballstemmer

from fact_memory import FactStore, Memory, PLAN, AUDIT, Rejected, canonical
import legacy_conversion
from store import LEARNING_REVIEW, _search_fold

SPEAKER = "shared-assist-speaker"
MAX_CANDIDATES = 160
BRIDGE_RULES = """
The HA conversation agent already selected a memory action. Respect that
requested_action. The speaker identifier denotes the shared Assist speaker,
not an authenticated personal identity. Never store credentials or personal
secrets. Opaque legacy rows have not been decomposed: their IDs are listed in
legacy_fact_ids. When a request targets only these rows and the conversion
rules do not apply, return exactly
{"mode":"legacy","fact_ids":[...]} selecting the opaque rows to handle using
the compatibility protocol. Never create a structured duplicate of a legacy
row, or combine a legacy mutation with a structured one. Clarify uncertainty.
For a separate non-memory request, include additional_request:true in the plan.
"""


class FactBridge:
    """The legacy table remains a live, backwards-compatible text projection."""

    def __init__(self, store):
        self.store = store
        self.db = store.db
        self.engine = FactStore(connection=self.db)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS fact_projection(
                fact_id INTEGER PRIMARY KEY REFERENCES fact(id) ON DELETE CASCADE,
                memory_id INTEGER NOT NULL UNIQUE,
                rendered TEXT NOT NULL,
                opaque INTEGER NOT NULL DEFAULT 0
            );
            CREATE TRIGGER IF NOT EXISTS fact_projection_delete
            AFTER DELETE ON memories BEGIN
                DELETE FROM fact WHERE id=(SELECT fact_id FROM fact_projection WHERE memory_id=OLD.id);
                DELETE FROM fact_projection WHERE memory_id=OLD.id;
                DELETE FROM entity WHERE NOT EXISTS (SELECT 1 FROM fact WHERE entity_id=entity.id);
            END;
            CREATE TRIGGER IF NOT EXISTS fact_projection_update
            AFTER UPDATE OF fact ON memories
            WHEN EXISTS (SELECT 1 FROM fact_projection WHERE memory_id=NEW.id AND rendered<>NEW.fact)
            BEGIN
                DELETE FROM fact WHERE id=(SELECT fact_id FROM fact_projection WHERE memory_id=NEW.id);
                DELETE FROM fact_projection WHERE memory_id=NEW.id;
                DELETE FROM entity WHERE NOT EXISTS (SELECT 1 FROM fact WHERE entity_id=entity.id);
            END;
        """)
        self.sync()

    def sync(self):
        """Lossless, idempotent backfill, including rows written by older APPs."""
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rows = self.db.execute(
                "SELECT m.id,m.fact FROM memories m LEFT JOIN fact_projection p ON p.memory_id=m.id "
                "WHERE p.fact_id IS NULL ORDER BY m.id").fetchall()
            for mid, text in rows:
                eid = self.db.execute("INSERT INTO entity(label,owner) VALUES('',NULL)").lastrowid
                fid = self.db.execute("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)",
                                      (eid, "legacy_text", text)).lastrowid
                self.db.execute("INSERT INTO fact_projection VALUES(?,?,?,1)", (fid, mid, text))

    def projected_snapshot(self):
        snapshot = self.engine.snapshot()
        links = {r["fact_id"]: dict(r) for r in self.db.execute("SELECT * FROM fact_projection")}
        return snapshot, links

    @staticmethod
    def select_entities(snapshot, selected_entities):
        return {
            "entities": [e for e in snapshot["entities"] if e["id"] in selected_entities],
            "facts": [f for f in snapshot["facts"] if f["entity_id"] in selected_entities],
        }

    def candidates(self, memory_ids):
        snapshot, links = self.projected_snapshot()
        wanted = set(memory_ids)
        selected_entities = {f["entity_id"] for f in snapshot["facts"]
                             if links[f["id"]]["memory_id"] in wanted}
        selected = self.select_entities(snapshot, selected_entities)
        if len(selected["facts"]) > MAX_CANDIDATES:
            raise Rejected("candidate_truncated")
        return snapshot, selected, links

    def has_named_candidate(self, utterance, memories):
        """Require a registered label before using a narrower mutation shortlist."""
        if not memories:
            return False
        stemmer = snowballstemmer.stemmer("hungarian")

        def stems(text):
            return [_search_fold(stemmer.stemWord(word))
                    for word in re.findall(r"[^\W_]+", text.casefold())]

        words = stems(utterance)
        placeholders = ",".join("?" for _ in memories)
        for (label,) in self.db.execute(
                "SELECT DISTINCT e.label FROM fact_projection p "
                "JOIN fact f ON f.id=p.fact_id JOIN entity e ON e.id=f.entity_id "
                f"WHERE p.opaque=0 AND p.memory_id IN ({placeholders})",
                [row["id"] for row in memories]):
            name = stems(label)
            if any(len(word) >= 3 for word in name) and any(
                words[start:start + len(name)] == name for start in range(len(words) - len(name) + 1)
            ):
                return True
        return False

    def learning_candidates(self, relevant_ids, recent_ids):
        """Pick complete entities in relevance order, then add recent context."""
        snapshot, links = self.projected_snapshot()
        by_memory = {}
        fact_counts = defaultdict(int)
        for fact in snapshot["facts"]:
            entity_id = fact["entity_id"]
            by_memory[links[fact["id"]]["memory_id"]] = entity_id
            fact_counts[entity_id] += 1
        relevant = dict.fromkeys(by_memory[mid] for mid in relevant_ids if mid in by_memory)
        recent = (by_memory[mid] for mid in recent_ids if mid in by_memory)
        selected = set()
        remaining = MAX_CANDIDATES
        for entity_id in dict.fromkeys((*relevant, *recent)):
            count = fact_counts[entity_id]
            if count <= remaining:
                selected.add(entity_id)
                remaining -= count
        omitted_relevant = len(relevant.keys() - selected)
        return snapshot, self.select_entities(snapshot, selected), links, omitted_relevant

    async def prepare(self, ai, utterance, intent, memories, dialogue, *, dashboard_row=None, relevant_ids=None):
        kind = intent["action"]
        if kind == "delete" and dashboard_row is not None:
            snapshot, links = self.projected_snapshot()
            binding = next((link for link in links.values() if link["memory_id"] == dashboard_row["id"]), None)
            if binding is None or binding["rendered"] != dashboard_row["fact"]:
                raise Rejected("stale_projection")
            # A precise row command refers to the displayed projection ID.
            # The internal fact may have a completely different identifier.
            if not binding["opaque"]:
                result = {"mode": "write", "plan": [{"op": "delete", "id": binding["fact_id"]}],
                          "additional_request": False}
                return result, snapshot, links, None
            # Keep the existing semantic review for verbatim legacy rows.
            return {"mode": "legacy", "additional_request": False}, snapshot, links, [dashboard_row["id"]]

        memory_ids = [row["id"] for row in memories]
        if relevant_ids is None:
            full, snapshot, links = self.candidates(memory_ids)
        else:
            full, snapshot, links, omitted = self.learning_candidates(relevant_ids, memory_ids)
            if omitted:
                raise Rejected("candidate_truncated")
        opaque = {r["id"] for r in snapshot["facts"] if links[r["id"]]["opaque"]}
        legacy = None
        additional = False
        conversion = None
        may_convert = bool(opaque) and kind in ("delete", "retain", "update")

        async def ask(prompt, payload):
            nonlocal legacy, additional, conversion
            if prompt == PLAN:
                prompt_text = prompt + BRIDGE_RULES + (legacy_conversion.RULES if may_convert else "")
            else:
                prompt_text = prompt
            context = {**payload, "requested_action": kind, "upstream_intent": intent,
                       "legacy_fact_ids": sorted(opaque), "additional_request": additional}
            result = await ai.json_answer(
                prompt_text, context,
                timeout=7 if prompt == AUDIT else 16)
            if prompt != PLAN or not isinstance(result, dict):
                return result
            if result.get("mode") == "conflict" and (kind not in ("add", "update")
                    or type(result.get("fact_id")) is not int or result["fact_id"] in opaque):
                return {}
            if result.get("mode") == "convert" and may_convert:
                draft = dict(result)
                additional = draft.pop("additional_request", False) is True
                try:
                    plan = legacy_conversion.canonical(draft, kind, snapshot, opaque)
                except Rejected as error:
                    conversion = {"mode": "rejected", "reason": str(error)}
                else:
                    conversion = await legacy_conversion.review(ai, plan, context)
                return {}
            if result.get("mode") == "legacy":
                ids = result.get("fact_ids")
                if (isinstance(ids, list) and ids and all(type(i) is int and i in opaque for i in ids)
                        and len(set(ids)) == len(ids)):
                    legacy = [links[i]["memory_id"] for i in ids]
                return {}
            # Never execute unsplit legacy text as an atomic mutation.
            if result.get("mode") == "write" and isinstance(result.get("operations"), list):
                result = dict(result)
                additional = result.pop("additional_request", False) is True
                allowed = {"add": ("create", "add", "update"), "update": ("update",),
                           "delete": ("delete",), "retain": ("delete",)}[kind]
                legacy_entities = {f["entity_id"] for f in snapshot["facts"] if f["id"] in opaque}
                for op in result["operations"]:
                    if not isinstance(op, dict):
                        return {}
                    fid, eid = op.get("fact_id"), op.get("entity_id")
                    if (type(fid) is int and fid in opaque or type(eid) is int and eid in legacy_entities):
                        return {}
                    if op.get("op") not in allowed:
                        return {}
            return result

        result = await Memory(self.engine, ask, SPEAKER).turn(
            utterance, dialogue, snapshot=snapshot, execute=False)
        if conversion is not None:
            result = conversion
        result["additional_request"] = additional
        return result, full, links, legacy

    def commit_conversion(self, plan, snapshot, links, check_open, receipt):
        return legacy_conversion.commit(self, plan, snapshot, links, check_open, receipt)

    @staticmethod
    def render_fact(fact, entity):
        owner = entity["owner"]
        label = entity["label"]
        if owner and owner != SPEAKER:
            label = f"{owner}: {label}"
        return f"{label} — {fact['property']}: {fact['value']}"

    def projection(self, fact, entity, existing_id):
        base = self.render_fact(fact, entity)
        text = base
        # Older binaries require unique text even for independent identical facts.
        index = 0
        while self.db.execute("SELECT 1 FROM memories WHERE fact=? AND id IS NOT ?",
                              (text, existing_id)).fetchone():
            index += 1
            text = f"{base} [#{fact['id']}.{index}]"
        return text

    def write_projection(self, fact, entity, link, now, source=None):
        memory_id = link["memory_id"] if link else None
        text = (fact["value"] if link and link["opaque"]
                else self.projection(fact, entity, memory_id))
        if link:
            # Keep the compatibility trigger from invalidating the fact ID.
            self.db.execute("UPDATE fact_projection SET rendered=? WHERE fact_id=?",
                            (text, fact["id"]))
            cursor = self.db.execute(
                "UPDATE memories SET fact=?,updated=?,source_turn=COALESCE(?,source_turn) "
                "WHERE id=? AND fact=?", (text, now, source, memory_id, link["rendered"]))
            if cursor.rowcount != 1:
                raise Rejected("stale_projection")
        else:
            cursor = self.db.execute("INSERT INTO memories(created,updated,fact,source_turn) VALUES(?,?,?,?)",
                                     (now, now, text, source))
            self.db.execute("INSERT INTO fact_projection VALUES(?,?,?,0)",
                            (fact["id"], cursor.lastrowid, text))
        return text

    def repeats_retired_fact(self, plan, facts, entities, links, retired):
        """Also block identical old projections even if a model approved them."""
        for op in plan:
            if op["op"] == "create":
                texts = [self.render_fact(fact, op) for fact in op["facts"]]
            elif op["op"] == "add":
                texts = [self.render_fact(op, entities[op["entity_id"]])]
            elif op["op"] == "update":
                original = facts[op["id"]]
                texts = [op["after"] if links[op["id"]]["opaque"] else self.render_fact(
                    {**original, "value": op["after"]}, entities[original["entity_id"]])]
            else:
                continue
            if any(text.casefold().strip() in retired for text in texts):
                return True
        return False

    def commit_learning(self, proposals, snapshot, candidate_snapshot, links, source_ids, pending_ids,
                        *, incomplete_candidates=False, retirement_evidence=()):
        """Validate user-backed additions/corrections and acknowledge the journal atomically."""
        opaque_entities = {fact["entity_id"] for fact in candidate_snapshot["facts"]
                           if links[fact["id"]]["opaque"]}
        supported = []
        review_ids = set()
        unattributed = not isinstance(proposals, list)
        for index, proposal in enumerate(proposals if isinstance(proposals, list) else ()):
            source = proposal.get("source_turn") if isinstance(proposal, dict) else None
            if type(source) is not int or source not in source_ids:
                unattributed = True
            elif index >= 24 or set(proposal) != {"source_turn", "operations"}:
                review_ids.add(source)
            else:
                supported.append(proposal)
        touched = set()
        properties = set()
        committed_sources = set()
        retired_by_source = defaultdict(set)
        for evidence in retirement_evidence:
            for source in evidence["turn_ids"]:
                retired_by_source[source].add(evidence["before"].casefold().strip())
        entities = {entity["id"]: entity for entity in snapshot["entities"]}
        changed = 0
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.engine.snapshot() != snapshot:
                raise Rejected("stale_snapshot")
            before = {fact["id"]: fact for fact in snapshot["facts"]}
            for proposal in sorted(supported, key=lambda item: item["source_turn"], reverse=True):
                source = proposal["source_turn"]
                try:
                    plan = canonical({"mode": "write", "operations": proposal["operations"]},
                                     candidate_snapshot)
                except Rejected:
                    review_ids.add(source)
                    continue
                updates = {op["id"] for op in plan if op["op"] == "update"}
                additions = {(op["entity_id"], op["property"].casefold()) for op in plan if op["op"] == "add"}
                if (any(op["op"] == "delete" for op in plan)
                        or (incomplete_candidates and any(op["op"] == "create" for op in plan))
                        or any(eid in opaque_entities for eid, _ in additions)
                        or updates & touched or additions & properties
                        or (source in retired_by_source and self.repeats_retired_fact(
                            plan, before, entities, links, retired_by_source[source]))):
                    review_ids.add(source)
                    continue
                superseded = [
                    {"id": links[op["id"]]["memory_id"], "before": links[op["id"]]["rendered"]}
                    for op in plan if op["op"] == "update"
                    and op["after"] != before[op["id"]]["value"]
                ]
                if superseded:
                    self.store._retire_sources(superseded, exact_only=True)
                self.engine.apply_operations(plan)
                after = self.engine.snapshot()
                entities = {entity["id"]: entity for entity in after["entities"]}
                now = int(time.time())
                for fact in after["facts"]:
                    if before.get(fact["id"]) != fact:
                        self.write_projection(fact, entities[fact["entity_id"]],
                                              links.get(fact["id"]), now, source)
                        changed += 1
                before = {fact["id"]: fact for fact in after["facts"]}
                touched.update(updates)
                properties.update(additions)
                committed_sources.add(source)
            if unattributed or incomplete_candidates:
                review_ids.update(source_ids - committed_sources)
            # Automatic retries are reserved for transient failures. A rejected
            # model plan remains visible and must not block unrelated pending rows.
            self.db.executemany("UPDATE turns SET processed=? WHERE id=? AND processed=0", [
                (LEARNING_REVIEW if turn_id in review_ids else 1, turn_id) for turn_id in pending_ids
            ])
        return changed, len(review_ids)

    def commit(self, plan, snapshot, links, check_open, receipt):
        """One commit for facts, legacy projection, history shielding and receipt."""
        rows = {f["id"]: f for f in snapshot["facts"]}
        entities = {e["id"]: e for e in snapshot["entities"]}
        now = int(time.time())
        effects = []
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            check_open()
            if self.engine.snapshot() != snapshot:
                raise Rejected("stale_snapshot")
            retire = []
            for op in plan:
                if op["op"] not in ("update", "delete"):
                    continue
                fact = rows[op["id"]]
                link = links[fact["id"]]
                words = re.findall(r"\w+", entities[fact["entity_id"]]["label"])
                if not words or link["opaque"]:
                    raise Rejected("unstructured_source")
                retire.append({"id": link["memory_id"], "before": link["rendered"],
                               "anchor": max(words, key=len),
                               "owner": entities[fact["entity_id"]]["owner"]
                               if entities[fact["entity_id"]]["owner"] != SPEAKER else None,
                               "value": fact["value"],
                               **({"fact": op["after"]} if op["op"] == "update" else {})})
            if retire:
                self.store._retire_sources(retire)
            self.engine.apply_operations(plan)
            current = self.engine.snapshot()
            current_ids = {f["id"] for f in current["facts"]}
            current_entities = {e["id"]: e for e in current["entities"]}
            for fid in rows.keys() - current_ids:
                link = links[fid]
                cursor = self.db.execute("DELETE FROM memories WHERE id=? AND fact=?",
                                         (link["memory_id"], link["rendered"]))
                if cursor.rowcount != 1:
                    raise Rejected("stale_projection")
                effects.append({"action": "delete", "before": link["rendered"], "after": None})
            for fact in current["facts"]:
                fid = fact["id"]
                if fid in rows and fact == rows[fid]:
                    continue
                link = links.get(fid)
                text = self.write_projection(fact, current_entities[fact["entity_id"]], link, now)
                if fid in rows:
                    effects.append({"action": "update", "before": link["rendered"], "after": text})
            self.db.execute(
                "INSERT INTO edit_receipts(operation_id,fingerprint,legacy,created,action,message) VALUES(?,?,?,?,?,?)",
                (*receipt[:3], now, *receipt[3:]))
            check_open()
        return effects
