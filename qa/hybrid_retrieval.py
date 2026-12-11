"""Dev-only candidate provider; legacy callback remains authoritative fallback.

This is not imported by the APP. Caller owns live/history/current-fact policies,
the existing AI selector, and final revalidation after the selector's await.
"""
import asyncio
from dataclasses import dataclass
import logging
from hybrid_search import Document, HybridIndex

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Candidates:
    memories: list
    turns: list
    path: str
    reason: str = ""


class Retrieval:
    def __init__(self, cache, arbiter, legacy, *, limit=40, timeout=0.25,
                 max_sources=10000):
        if type(limit) is not int or not 1 <= limit <= 160:
            raise ValueError("Invalid candidate limit")
        if not 0 < timeout <= 10:
            raise ValueError("Invalid retrieval timeout")
        if type(max_sources) is not int or not 1 <= max_sources <= 10000:
            raise ValueError("Invalid source cap")
        self.cache = cache
        self.arbiter = arbiter
        self.legacy = legacy
        self.limit = limit
        self.timeout = timeout
        self.max_sources = max_sources

    def _rank(self, snapshot, query, vector):
        # Pure CPU work over copies; never access SQLCipher in a worker thread.
        docs = [Document(snap.kind,snap.id,snap.text)
                for snap,_,_ in snapshot.values()]
        index = HybridIndex(docs,precomputed={key:value[2]
                                              for key,value in snapshot.items()})
        return index.rank_vector(query,vector,limit=self.limit)

    async def _hybrid(self, query):
        snapshot = self.cache.complete_snapshot(max_sources=self.max_sources)
        if snapshot is None or not snapshot:
            return None,"index_unavailable"
        vectors = await self.arbiter.infer(["query: "+query],foreground=True,
                                          wait_timeout=self.timeout)
        if len(vectors)!=1:
            raise ValueError("Invalid query vector count")
        rank = await asyncio.to_thread(self._rank,snapshot,query,vectors[0])
        if not self.cache.sources_match(snapshot):
            return None,"source_changed"
        memories = [snapshot[("memory",i)][1].copy() for i in rank["memory"]["hybrid"]]
        # Preserve the legacy recent-journal window in addition to the K40
        # semantic shortlist. No old or archived turns in this snapshot.
        recent = sorted((key[1] for key in snapshot if key[0]=="turn"),reverse=True)[:12]
        turn_ids = list(dict.fromkeys(recent+rank["turn"]["hybrid"]))
        turns = [snapshot[("turn",i)][1].copy() for i in turn_ids]
        return Candidates(memories,turns,"hybrid"),""

    async def retrieve(self, query, *, eligible):
        """One hybrid attempt, then exactly one legacy call if needed.

        Eligibility is explicitly supplied by the existing policy layer; this
        prototype must not choose fast paths or reinterpret historical intent.
        """
        reason = "policy"
        if eligible and isinstance(query,str) and query.strip() and len(query)<=4000:
            try:
                result,reason = await asyncio.wait_for(self._hybrid(query),
                                                      timeout=self.timeout)
                if result is not None:
                    return result
            except asyncio.TimeoutError:
                reason = "timeout"
            except Exception as exc:
                LOG.warning("Hybrid retrieval unavailable: %s",type(exc).__name__)
                reason = "hybrid_error"
        # Outside the try: do not swallow/retry errors from the legacy path.
        memories,turns = await self.legacy(query)
        return Candidates(memories,turns,"legacy",reason)
