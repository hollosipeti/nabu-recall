"""Retain matching confirmed memory changes from existing journal candidates."""
from current_facts import fold
from management import operation_kind

_CONFIRMATIONS = {
    "delete": "A kért tartós emléket töröltem.",
    "update": "A kért tartós emléket módosítottam.",
    "add": "A kért tartós emléket módosítottam.",
}


def confirmed_change(row):
    """Use exactly the existing successful management acknowledgement."""
    expected = _CONFIRMATIONS.get(operation_kind(row.get("user_text", "")))
    assistant = row.get("assistant_text", "")
    return bool(expected and (assistant == expected or assistant.startswith(expected + " ")))


def relevant_confirmed_changes(turns, terms):
    """Bounded lexical evidence, not a semantic deletion classifier.

    Only the existing exact bridge acknowledgement counts. No inferred
    deleted fact or suppression of other journal content.
    """
    needles = {fold(term.strip()) for term in terms
               if isinstance(term, str) and 4 <= len(term.strip()) <= 80}
    needles -= {"tartos", "emlek", "emleket", "milyen", "jelenleg",
                "korabban", "kepzeletbeli", "tudsz", "mondtam"}
    if not needles:
        return []
    matches = []
    for row in turns:
        user = row.get("user_text", "")
        if confirmed_change(row):
            if any(term in fold(user) for term in needles):
                matches.append(row)
    return sorted(matches, key=lambda row: (row["created"], row["id"]), reverse=True)[:6]
