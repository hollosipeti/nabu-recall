"""One-way, event-driven snapshot. HA remains the only settings/task authority."""
import asyncio
import logging
from collections import Counter
from datetime import datetime, timezone

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .gateway import Bridge
from .proactive_people import common_buffers, recipient_ids, normalize_satellites
from .proactive_voice_policy import DEFAULT_START, DEFAULT_END

_LOGGER = logging.getLogger(__name__)


async def snapshot(entry, registry):
    options = entry.options
    enabled = options.get("proactive_enabled") is True
    counts = None
    if enabled:
        tasks = await registry.list_tasks()
        counts = dict(Counter(task["status"] for task in tasks))
    return {
        "entry_id": entry.entry_id,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "enabled": enabled,
        "delivery": options.get("proactive_delivery_enabled") is True,
        "waze": options.get("proactive_waze_enabled") is True,
        "conversation": options.get("proactive_conversation_enabled") is True,
        "voice_both": options.get("proactive_voice_both") is True,
        "voice_start": options.get("proactive_voice_start", DEFAULT_START),
        "voice_end": options.get("proactive_voice_end", DEFAULT_END),
        "buffers": common_buffers(options),
        "recipients": recipient_ids(options),
        "satellites": normalize_satellites(options.get("proactive_satellites", [])),
        "calendars": options.get("proactive_calendars", []),
        "counts": counts,
    }


class SnapshotPublisher:
    def __init__(self, hass, entry, registry):
        self.hass = hass
        self.entry = entry
        self.registry = registry
        self._job = None
        self._dirty = False
        self._closed = False

    def changed(self):
        if self._closed:
            return
        self._dirty = True
        if self._job is None or self._job.done():
            self._job = self.hass.async_create_task(self._publish())

    async def _publish(self):
        while self._dirty and not self._closed:
            self._dirty = False
            # Coalesce storage and settings changes; never delay the caller.
            await asyncio.sleep(0.5)
            if self._closed:
                return
            try:
                payload = await snapshot(self.entry, self.registry)
                bridge = Bridge(async_get_clientsession(self.hass), self.entry.data["url"], self.entry.data["token"])
                await bridge.post("proactive_snapshot", payload, timeout=5)
            except Exception:
                _LOGGER.debug("Proactive dashboard snapshot unavailable")

    async def close(self):
        self._closed = True
        if self._job is not None:
            self._job.cancel()
            await asyncio.gather(self._job, return_exceptions=True)
