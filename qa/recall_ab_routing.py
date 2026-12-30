"""DEV-only routing inside an Assist-selected memory lookup."""
import re

import snowballstemmer

import recall_shadow_validity as shadow
from recall_shadow_validity import normalized

_LOCATION = r"(?:hol van|hol talalom|merre keressem)"
_COLOUR = r"milyen szinu"
_QUESTION = re.compile(rf"(?:es )?(?P<property>{_LOCATION}|{_COLOUR})(?: (?P<subject>.+))?")
_STEMMER = snowballstemmer.stemmer("hungarian")
CLARIFICATION_MARKER = "RECALL SUBJECT AMBIGUOUS."


def forms(word):
    # Reuse Hungarian stemming for retrieval. Productive case endings on a
    # possessive form can leave the entire word intact in the stemmer.
    values={word, normalized(_STEMMER.stemWord(word))}
    for suffix in ("rol","bol","tol","nak","nek","ban","ben","ra","re","t"):
        if word.endswith(suffix) and len(word)-len(suffix)>=4:
            values.add(word[:-len(suffix)])
    return values


def stems(text):
    return {form for word in normalized(text).split() for form in forms(word)}


def named_rows(index, text, prop=None):
    words=stems(text)
    return {(owner, row["id"]):(entity,row) for (owner, entity, field), values in index.rows.items()
            if (prop is None or prop==field) and forms(owner) & words and forms(entity) & words
            for row in values}


def opaque_match(store, owner, entity):
    bases={form for form in forms(entity) if len(form)>=3}
    return any(store.db.execute("""
        SELECT 1 FROM memories m LEFT JOIN fact_projection p ON p.memory_id=m.id
        WHERE (p.opaque IS NULL OR p.opaque<>0)
              AND unicode_fold(m.fact) LIKE ? AND unicode_fold(m.fact) LIKE ?
    """, (f"%{owner}%",f"%{base}%")).fetchone() for base in bases)


def plan(store, index, query, history):
    """Return a fast result or a retrieval scope and grounded search terms."""
    direct = index.lookup(query, history)
    if direct:
        return "index", direct["fact"]
    if store.db.in_transaction or not index.refresh():
        return "reference", None

    text = normalized(query)
    match = _QUESTION.fullmatch(text)
    if match:
        selector = match["property"]
        prop = "szin" if selector == _COLOUR else "hely"
        subject = match["subject"] or ""
        if not subject:
            # The user's latest mention can ground an elliptical property
            # question. Facts asserted only by Assist cannot ground a target.
            previous = next((row["text"] for row in reversed(history)
                             if row.get("role") == "user"), "")
            rows=named_rows(index,previous,prop)
            if len(rows)==1:
                (owner,_), (entity,row)=next(iter(rows.items()))
                if not opaque_match(store,owner,entity):
                    return "index_followup", row["fact"]
            return "reference", None

        words = re.sub(r" (?:jelenleg|most)$", "", subject).split()
        if not history and len(words) == 2 and words[0] in {"a", "az"}:
            owners = {owner for owner, entity, field in index.rows if entity == words[1] and field == prop}
            if len(owners) > 1:
                return "clarify", None
        if not history and len(words) == 2 and words[0] not in {"a", "az"} and prop == "hely":
            owner, entity = words
            # Retired structured projections retain their owner, label and
            # property. A lifted tombstone or a new/opaque fact keeps search open.
            candidates=store.db.execute("""
                SELECT before_text, after_text FROM retired_memory_evidence
                WHERE unicode_fold(before_text) LIKE ?
                ORDER BY retired_at DESC, id DESC
            """, (f"{owner}: % — hely: %",))
            for before, after in candidates:
                _, _, tail=before.partition(": ")
                label, _, _=tail.partition(" — ")
                label=normalized(label)
                if entity not in {label,label+"ja",label+"je",label+"a",label+"e"}:
                    continue
                if (not after and not named_rows(index,subject,prop) and not opaque_match(store,owner,label)):
                    return "retired", None
                break

    scope = shadow.scope(query, history)
    if history or not scope:
        return "reference", None
    local_terms = store.memory_query_terms(query)
    words = stems(query)
    if scope == "current":
        # Only optimize well-grounded current queries. Misspellings or
        # aliases without an unambiguous binding retain semantic planning.
        bindings=named_rows(index, query)
        if len(bindings)==1:
            return scope, local_terms
    elif scope == "history":
        rows = store.candidates(local_terms)
        if any(len(words & stems(row["user_text"])) >= 2 for row in rows):
            return scope, local_terms
    return "reference", None
