"""Private HAOS application HTTP bridge."""
from time import monotonic

import aiohttp

class Bridge:
    def __init__(self, session, url, token):
        self.session = session
        self.base = url.rstrip("/")
        self.headers = {"X-Recall-Token": token}
        self.trace = None

    async def post(self, path, payload, timeout=5):
        trace = self.trace
        tracked = trace is not None and path in ("recall", "manage", "agenda_place")
        step = trace.begin_call(path) if tracked else None
        headers = self.headers
        started = monotonic() if step is not None else 0
        outcome = "error"
        if trace is not None and (step is not None or path == "turn"):
            headers = {**headers, "X-Nabu-Trace": trace.id}
            if step is not None:
                headers["X-Nabu-Step"] = str(step)
            else:
                payload = {**payload, "request_trace": trace.summary()}
        try:
            async with self.session.post(
                self.base + "/bridge/" + path,
                json=payload, headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
                allow_redirects=False,
            ) as response:
                response.raise_for_status()
                result = await response.json()
                outcome = "returned"
                return result
        except TimeoutError:
            outcome = "timeout"
            raise
        finally:
            if step is not None:
                trace.finish_call(step, outcome, started)

    async def ping(self):
        return (await self.post("ping", {})).get("ok") is True

    async def agenda_place(self, label, people):
        try:
            response = await self.post("agenda_place", {"label": label, "people": people}, timeout=3)
        except aiohttp.ClientResponseError as error:
            if error.status == 404:
                return {"status": "not_found"}
            return {"status": "unavailable"}
        except (aiohttp.ClientError, OSError, TimeoutError, ValueError):
            return {"status": "unavailable"}
        return response if isinstance(response, dict) else {"status": "unavailable"}

    async def recall(self, query, active_history=None):
        payload = {"query": query, "on_demand": True}
        if active_history:
            payload["active_history"] = active_history
        result = await self.post("recall", payload, timeout=20)
        if not isinstance(result, dict) or result.get("warning") or result.get("ai_ready") is False:
            raise ConnectionError("Memory lookup unavailable")
        self.obsolete_history_ids = result.get("obsolete_history_ids", [])
        return result["context"]

    async def manage(self, utterance, conversation_id="", intent=None):
        return await self.post("manage", {"utterance": utterance, "conversation_id": conversation_id, **({"intent": intent} if intent is not None else {})}, timeout=25)

    async def log(self, user, assistant, conversation_id, *, native_only=False, memory_action=None):
        return await self.post(
            "turn", {"native_only": native_only, "user": user, "assistant": assistant, "conversation_id": conversation_id, **({"memory_action": memory_action} if memory_action else {})})
