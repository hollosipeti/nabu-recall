"""Private HAOS application HTTP bridge."""
import aiohttp
import logging
from time import perf_counter

LOG = logging.getLogger(__name__)

class Bridge:
    def __init__(self, session, url, token):
        self.session = session
        self.base = url.rstrip("/")
        self.headers = {"X-Recall-Token": token}

    async def post(self, path, payload, timeout=5):
        started = perf_counter()
        try:
            return await self._post(path, payload, timeout)
        finally:
            LOG.info("NR_PERF stage=bridge_%s ms=%.3f", path if path in ("ping", "recall", "manage", "turn", "intent_preview", "semantic_turn") else "other", (perf_counter()-started)*1000)

    async def _post(self, path, payload, timeout):
        async with self.session.post(
            self.base + "/bridge/" + path,
            json=payload, headers=self.headers,
            timeout=aiohttp.ClientTimeout(total=timeout),
            allow_redirects=False,
        ) as response:
            response.raise_for_status()
            return await response.json()

    async def ping(self):
        return (await self.post("ping", {})).get("ok") is True

    async def recall(self, query, active_history=None):
        payload = {"query": query}
        if active_history:
            payload["active_history"] = active_history
        result = await self.post("recall", payload, timeout=20)
        self.obsolete_history_ids = result.get("obsolete_history_ids", [])
        return result.get("context", "")

    async def semantic_recall(self, query, active_history=None, search_terms=None):
        """Read-only retrieval; keep warnings distinct from an empty result."""
        payload = {"query": query}
        if active_history:
            payload["active_history"] = active_history
        if search_terms is not None:
            payload["semantic_terms"] = search_terms
        return await self.post("recall", payload, timeout=20)

    async def manage(self, utterance, conversation_id=""):
        return await self.post("manage", {"utterance": utterance, "conversation_id": conversation_id}, timeout=25)

    async def intent_preview(self, utterance):
        """Explicit advisory request; never dispatch or commit the returned plan."""
        return await self.post("intent_preview", {"utterance": utterance}, timeout=20)

    async def semantic_turn(self, utterance, conversation_id, *, session_scope=None, continuation=False):
        """Server-owned transactional pilot; do not retry an uncertain write."""
        payload = {"utterance": utterance, "conversation_id": conversation_id}
        if session_scope is not None:
            payload.update(session_scope=list(session_scope), continuation=continuation)
        elif continuation:
            raise ValueError("Missing clarification scope")
        return await self.post("semantic_turn", payload, timeout=25)

    async def log(self, user, assistant, conversation_id, *, journal_only=False):
        payload = {"user": user, "assistant": assistant, "conversation_id": conversation_id}
        if journal_only:
            payload["journal_only"] = True
        return await self.post("turn", payload)
