"""Short-lived, server-owned semantic clarification state.

No plan or executable proposal is cached. A continuation always replans against
fresh memory candidates. The authenticated HA bridge supplies its endpoint
scope; this is not speaker identification.
"""
from dataclasses import dataclass
from time import monotonic
import re

TTL = 120
MAX_SESSIONS = 32
MAX_CLARIFICATIONS = 2
# Existing dialogue-lab reply guards, not a natural-language domain router.
APPROVALS = frozenset({
    "igen", "igen kérlek", "igen köszönöm", "igen úgy jó", "igen mehet",
    "rendben", "rendben köszönöm", "jó", "jóváhagyom", "megerősítem",
    "mehet", "oké", "persze", "legyen így", "úgy jó", "igen legyen így",
    "biztos", "biztosan", "persze hogy igen", "igen biztos", "igen biztosan",
})
CANCEL = frozenset({
    "nem", "ne", "mégsem", "mégse", "hagyd", "hagyjuk",
    "ne mentsd", "ne mentsd el", "töröld a kérést", "vond vissza a kérést",
    "felejtsd el ezt a kérést", "mégsem hagyjuk", "mégse hagyjuk",
    "nem köszönöm", "nem kérem", "inkább ne", "most mégsem",
    "most mégsem kérem", "mégsem kérem", "hagyjuk az egészet",
    "kérlek ne mentsd el",
})
UNDECIDED = frozenset({
    "talán", "nem tudom", "még nem tudom", "még gondolkodom",
    "egy pillanat", "várj egy kicsit", "még nem döntöttem",
    "nem biztos", "nem vagyok biztos benne", "még gondolkodom rajta",
})


def reply_kind(text):
    if not isinstance(text, str) or len(text) > 160 or "?" in text:
        return None
    normalized = " ".join(re.sub(r"[,;.!?…]+", " ", text.casefold()).split())
    if normalized in APPROVALS:
        return "approval"
    if normalized in CANCEL:
        return "cancel"
    if normalized in UNDECIDED:
        return "undecided"
    return None


def scope_key(conversation_id, scope):
    if (not isinstance(conversation_id, str) or not conversation_id.strip()
            or len(conversation_id) > 160 or type(scope) is not list or len(scope) != 3
            or not any(scope)
            or any(v is not None and (not isinstance(v, str) or not v.strip() or len(v) > 256)
                   for v in scope)):
        raise ValueError("Invalid clarification scope")
    return (conversation_id, *scope)


@dataclass(frozen=True)
class Pending:
    user_turns: tuple
    question: str
    rounds: int
    expires: float


class SemanticDrafts:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.pending = {}
        self.inflight = set()

    def prune(self):
        for key, draft in list(self.pending.items()):
            if self.expired(draft):
                self.pending.pop(key, None)

    def expired(self, draft):
        return self.clock() >= draft.expires

    def begin(self, key, continuation):
        self.prune()
        if key in self.inflight or len(self.inflight) >= MAX_SESSIONS:
            return "busy", None
        draft = self.pending.pop(key, None)
        if continuation and draft is None:
            return "expired", None
        self.inflight.add(key)
        # A fresh request never inherits old context merely because its
        # conversation ID matches.
        return "ready", draft if continuation else None

    def end(self, key):
        self.inflight.discard(key)

    def retain(self, key, draft):
        self.prune()
        if self.expired(draft):
            return False
        while len(self.pending) >= MAX_SESSIONS and key not in self.pending:
            self.pending.pop(next(iter(self.pending)))
        self.pending[key] = draft
        return True

    def clarify(self, key, text, question, started, previous=None):
        turns = (previous.user_turns if previous else ()) + (text,)
        rounds = previous.rounds + 1 if previous else 1
        expires = previous.expires if previous else started + TTL
        if rounds > MAX_CLARIFICATIONS:
            return False
        return self.retain(key, Pending(turns, question, rounds, expires))
