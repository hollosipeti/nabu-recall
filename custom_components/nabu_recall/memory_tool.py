"""One private read capability per Recall turn. No arbitrary model-supplied query."""
import asyncio
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar

_current = ContextVar("nabu_memory_read", default=None)


def private_upstream(hass, upstream):
    """Provider web search is not an Assist tool. Check its actual config before dispatch."""
    from homeassistant.helpers import entity_registry as er

    record = er.async_get(hass).async_get(upstream)
    if record is None or record.platform != "openai_conversation":
        return False
    entry = hass.config_entries.async_get_entry(record.config_entry_id)
    if entry is None:
        return False
    sub = entry.subentries.get(record.config_subentry_id)
    return bool(sub and sub.subentry_type == "conversation"
                and sub.data.get("web_search") is False
                and sub.data.get("llm_hass_api") in (["assist"], ("assist",)))


class MemoryRead:
    """Bound to the caller, original utterance and a snapshot of the active chat."""

    def __init__(self, entry, bridge, query, history, mask):
        self.entry = entry
        self.bridge = bridge
        self.query = query
        self.history = history
        self.mask = mask
        self.lock = asyncio.Lock()
        self.actions = {}
        self.action = None
        self.outcome = None
        self.context = None
        self.failed = False
        self.web_search_started = False
        self.stack = None

    @contextmanager
    def scope(self):
        token = _current.set(self)
        try:
            with ExitStack() as stack:
                self.stack = stack
                yield
        finally:
            self.stack = None
            _current.reset(token)

    async def execute(self, name, args=None):
        """One selected mutation per turn, including failures and concurrent calls."""
        async with self.lock:
            if self.stack is None or self is not _current.get() or name not in self.actions:
                raise ValueError("Inactive tool")
            if self.action is not None:
                if name != self.action:
                    raise ValueError("Conflicting operations")
                return self.outcome
            self.action = name
            self.outcome = {"status": "error", "message": "A művelet nem igazolt."}
            value = await self.actions[name](args or {})
            if isinstance(value, dict) and isinstance(value.get("message"), str):
                self.outcome = value
            return self.outcome

    async def lookup(self):
        async with self.lock:
            if self.stack is None or self is not _current.get():
                raise RuntimeError("Inactive memory read")
            if self.context is None and not self.failed:
                self.failed = True
                try:
                    value = await self.bridge.recall(self.query, active_history=self.history)
                    if self.stack is None or not isinstance(value, str) or len(value) > 10000:
                        return None
                    self.stack.enter_context(self.mask(value))
                    self.context = value
                    self.failed = False
                except (TimeoutError, ConnectionError, ValueError):
                    return None
            return self.context


def active_read(entry):
    read = _current.get()
    if read is not None and read.entry is entry and read.stack is not None:
        return read
    return None


def native_only(contents):
    """Use completed native tool records, never the model's spoken claim."""
    names = [getattr(item, "tool_name", "") for item in contents
             if getattr(item, "role", None) == "tool_result"]
    return bool(names) and all(isinstance(name, str) and
                               (name.startswith("intent__") or name == "homeassistant__GetLiveContext")
                               for name in names)
