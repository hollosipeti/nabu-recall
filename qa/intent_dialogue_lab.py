"""Session-bound clarification shadow lab, never executes or authorizes plans."""
from dataclasses import dataclass
import importlib.util
from pathlib import Path
from time import monotonic

from intent_memory_bridge_lab import shadow_request

ROOT = Path(__file__).resolve().parents[1]
# Reuse the production reply normalization/cancellation policy without importing HA.
spec = importlib.util.spec_from_file_location("recall_draft_policy",
    ROOT/"custom_components/nabu_recall/proactive_draft.py")
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)

TTL = 120
MAX_SESSIONS = 32
MAX_CLARIFICATIONS = 2
BARE_APPROVALS = frozenset({
    "igen", "igen kérlek", "igen köszönöm", "igen úgy jó", "igen mehet",
    "rendben", "rendben köszönöm", "jó", "jóváhagyom", "megerősítem",
    "mehet", "oké", "persze", "legyen így", "úgy jó", "igen legyen így",
})

@dataclass(frozen=True)
class Pending:
    user_turns: tuple
    question: str
    rounds: int
    expires: float

def valid_key(key):
    # Same scope as production session_key(): conversation plus known endpoint/user.
    return (type(key) is tuple and len(key)==4 and
            isinstance(key[0],str) and bool(key[0].strip()) and
            all(x is None or (isinstance(x,str) and bool(x.strip()) and len(x)<=256) for x in key)
            and any(key[1:]))

def stopped(status, message):
    return {"status":status,"message":message,"authorization":False,
            "memory_proposals":[],"plan":None}

class DialogueLab:
    def __init__(self, ai, *, clock=monotonic):
        self.ai=ai
        self.clock=clock
        self.pending={}
        self.inflight=set()

    def _prune(self):
        now=self.clock()
        for key,draft in list(self.pending.items()):
            if draft.expires<=now:
                del self.pending[key]

    def _store(self,key,draft):
        self._prune()
        self.pending.pop(key,None)
        while len(self.pending)>=MAX_SESSIONS:
            self.pending.pop(next(iter(self.pending)))
        self.pending[key]=draft

    async def turn(self,key,utterance,candidates):
        if not valid_key(key):
            return stopped("invalid_session","A pontosításhoz nem azonosítható a beszélgetés.")
        if not isinstance(utterance,str) or not utterance.strip() or len(utterance)>4000:
            return stopped("invalid","Kérlek, fogalmazd meg a kérést.")
        if key in self.inflight or len(self.inflight)>=MAX_SESSIONS:
            return stopped("busy","A kérés feldolgozása még tart.")
        now=self.clock()
        old=self.pending.get(key)
        expired=old is not None and old.expires<=now
        self._prune()
        # Consume the old draft before awaiting the provider. No replay on error.
        draft=self.pending.pop(key,None)
        if policy.is_cancel(utterance) and not utterance.rstrip().endswith("?"):
            return stopped("cancelled","Rendben, nem hajtottam végre semmit.")
        if draft is None and policy.normalize_reply(utterance) in BARE_APPROVALS:
            return stopped("expired" if expired else "unbound_reply",
                "Nincs aktív pontosítandó kérés. Kérlek, mondd el a teljes kérést.")
        if draft and policy.is_undecided(utterance):
            self._store(key,draft)  # No TTL extension or new API call.
            return stopped("clarify",draft.question)
        self.inflight.add(key)
        try:
            result=await shadow_request(self.ai,utterance,candidates,
                draft.user_turns if draft else (),
                clarification_question=draft.question if draft else None)
            # Even a completed provider request after expiration is discarded.
            if draft and self.clock()>=draft.expires:
                return stopped("expired","A pontosítás lejárt. Kérlek, add meg újra a teljes kérést.")
            if result["plan"]["decision"]=="clarify":
                rounds=draft.rounds+1 if draft else 1
                expires=draft.expires if draft else now+TTL
                if rounds>MAX_CLARIFICATIONS or self.clock()>=expires:
                    return stopped("restart","Nem sikerült egyértelműsíteni. Kérlek, mondd el újra a teljes kérést.")
                turns=(draft.user_turns if draft else ())+(utterance,)
                self._store(key,Pending(turns,result["plan"]["question"],rounds,expires))
                return stopped("clarify",result["plan"]["question"])
            # No valid proposal is retained as a confirmation draft. A subsequent
            # "yes" must not replay it. Production commit is outside this lab.
            return dict(result,status="proposal" if result["plan"]["decision"]=="plan" else "no_action")
        except Exception:
            return stopped("invalid","A kérés értelmezése nem ellenőrizhető. Nem történt művelet.")
        finally:
            self.inflight.discard(key)
