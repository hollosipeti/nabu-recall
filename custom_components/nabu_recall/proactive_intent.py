"""Conservative routing for explicit reminder requests, not general memories."""
import re
from contextvars import ContextVar

reminder_turn = ContextVar("nabu_recall_reminder_turn", default=None)


def reminder_operation(text):
    if not isinstance(text, str):
        return None
    text = " ".join(text.casefold().strip().split())
    if re.match(r"^(?:kérlek,? )?(?:emlékeztess|szólj(?: nekem)?[ ,]+(?:ha|amikor))\b", text):
        return "create"
    if re.fullmatch(r"(?:milyen|mik|mik a|sorold fel|mutasd meg) (?:a )?emlékeztető(?:im|ink|k|imet|inket|ket)(?: vannak)?[?!. ]*", text):
        return "list"
    if re.match(r"^(?:kérlek,? )?(?:töröld|törölj|módosítsd|tedd át)\b", text) and re.search(r"\bemlékeztető\w*\b", text):
        return "delete" if re.match(r"^(?:kérlek,? )?töröl", text) else "update"
    return None
