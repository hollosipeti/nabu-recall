"""Dev-only shadow adapter for the actual APP recall handler.

Attach only in a synthetic test process. No changes to server.py or APP
startup. The original AI instance still performs the original legacy calls
and decides the returned context. Shadow never invokes a second paid selector.
"""
import asyncio
from collections import Counter
import logging
from time import perf_counter

LOG = logging.getLogger(__name__)


def ids(rows):
    return {row["id"] for row in rows}


class ShadowAI:
    """Proxy around the existing AI object, used by server.recall.

    A completed original selector call is observed, then the experimental
    retrieval is compared. The original selector result is returned unchanged.
    Run requests sequentially for this test harness; do not install in APP.
    """
    def __init__(self, original, retrieval, *, timeout=10):
        self.original = original
        self.retrieval = retrieval
        self.timeout = timeout
        self.rows = []
        self.search_times = []
        self.shadow_errors = 0

    def __getattr__(self,name):
        return getattr(self.original,name)

    async def search_terms(self, query):
        start = perf_counter()
        result = await self.original.search_terms(query)
        self.search_times.append((perf_counter()-start)*1000)
        return result

    async def recall(self, query, turns, memories, **kwargs):
        start = perf_counter()
        result = await self.original.recall(query,turns,memories,**kwargs)
        selector_ms = (perf_counter()-start)*1000
        # Do not log questions, facts, history text or personal identifiers.
        selected_mem = ids(memories) & set(x for x in result.get("memory_ids",[]) if type(x) is int)
        selected_turn = ids(turns) & set(x for x in result.get("turn_ids",[]) if type(x) is int)
        start = perf_counter()
        try:
            candidate = await asyncio.wait_for(
                self.retrieval.retrieve(query,eligible=True),timeout=self.timeout)
            hybrid_mem,hybrid_turn = ids(candidate.memories),ids(candidate.turns)
            self.rows.append({
                "path":candidate.path,"reason":candidate.reason,
                "hybrid_ms":(perf_counter()-start)*1000,"selector_ms":selector_ms,
                "legacy_memory_count":len(memories),"legacy_turn_count":len(turns),
                "hybrid_memory_count":len(hybrid_mem),"hybrid_turn_count":len(hybrid_turn),
                "selected_count":len(selected_mem)+len(selected_turn),
                "selected_missing":len(selected_mem-hybrid_mem)+len(selected_turn-hybrid_turn),
                "selected_covered":candidate.path=="hybrid" and bool(selected_mem or selected_turn)
                                  and selected_mem<=hybrid_mem and selected_turn<=hybrid_turn,
                "legacy_memory_overlap":len(ids(memories)&hybrid_mem),
                "legacy_turn_overlap":len(ids(turns)&hybrid_turn),
                "active_history":bool(kwargs.get("active_history")),
            })
        except Exception as exc:
            self.shadow_errors += 1
            LOG.warning("Shadow comparison failed: %s",type(exc).__name__)
        return result

    def report(self):
        positive=[r for r in self.rows if r["selected_count"]]
        return {"selector_calls_observed":len(self.rows)+self.shadow_errors,
                "shadow_errors":self.shadow_errors,
                "legacy_search_calls":len(self.search_times),
                "legacy_search_ms":list(self.search_times),
                "positive_observations":len(positive),
                "positive_selected_covered":sum(r["selected_covered"] for r in positive),
                "empty_selection_observations":len(self.rows)-len(positive),
                "paths":dict(Counter(r["path"] for r in self.rows)),
                "rows":list(self.rows)}
