"""Native HA event subscriptions. Dry run only; no external delivery."""
import asyncio
import logging
from datetime import datetime, timezone

from homeassistant.core import callback
from homeassistant.helpers.event import async_track_point_in_utc_time, async_track_state_change_event

_LOGGER = logging.getLogger(__name__)


class EventManager:
    def __init__(self, hass, entry, registry):
        self.hass = hass
        self.entry = entry
        self.registry = registry
        self._subscriptions = {}
        self._refresh_task = None
        self._dirty = False
        self._closed = False
        self._jobs = set()

    @callback
    def changed(self):
        if self._closed:
            return
        self._dirty = True
        if self._refresh_task is None or self._refresh_task.done():
            self._refresh_task = self.hass.async_create_task(self._refresh())

    async def _refresh(self):
        try:
            while self._dirty and not self._closed:
                self._dirty = False
                if not self.entry.options.get("proactive_enabled", False):
                    self._clear()
                    continue
                tasks = await self.registry.list_tasks()
                if self._closed:
                    return
                pending = {t["id"]: t["trigger"] for t in tasks if t["status"] == "pending"}
                for task_id, (trigger, cancel) in list(self._subscriptions.items()):
                    if pending.get(task_id) != trigger:
                        cancel()
                        self._subscriptions.pop(task_id)
                for task_id, trigger in pending.items():
                    if task_id not in self._subscriptions:
                        self._subscribe(task_id, trigger)
        except Exception:
            self._clear()
            _LOGGER.warning("Nabu Recall proactive listener refresh failed")

    @callback
    def _clear(self):
        for _, cancel in self._subscriptions.values():
            cancel()
        self._subscriptions.clear()

    @callback
    def _launch(self, task_id, trigger, status):
        if self._closed or not self.entry.options.get("proactive_enabled", False):
            return
        job = self.hass.async_create_task(self._resolve(task_id, trigger, status))
        self._jobs.add(job)
        job.add_done_callback(self._jobs.discard)

    async def _resolve(self, task_id, trigger, status):
        try:
            await self.registry.mark_triggered(task_id, trigger, status)
        except Exception:
            _LOGGER.warning("Nabu Recall proactive dry-run outcome not persisted")

    @callback
    def _subscribe(self, task_id, trigger):
        if trigger["type"] == "time":
            at = datetime.fromisoformat(trigger["at"])
            if at <= datetime.now(timezone.utc):
                self._launch(task_id, trigger, "expired")
                return

            @callback
            def time_reached(now):
                self._launch(task_id, trigger, "triggered")

            cancel = async_track_point_in_utc_time(self.hass, time_reached, at)
        elif trigger["type"] == "state":
            @callback
            def state_changed(event):
                old = event.data.get("old_state")
                new = event.data.get("new_state")
                if old is not None and new is not None and old.state not in ("unknown", "unavailable") and new.state not in ("unknown", "unavailable") and old.state != new.state and new.state == trigger["to"]:
                    self._launch(task_id, trigger, "triggered")

            cancel = async_track_state_change_event(self.hass, [trigger["entity_id"]], state_changed)
        else:
            return
        self._subscriptions[task_id] = (trigger, cancel)

    async def close(self):
        self._closed = True
        self._clear()
        if self._refresh_task is not None:
            await asyncio.gather(self._refresh_task, return_exceptions=True)
        if self._jobs:
            await asyncio.gather(*tuple(self._jobs), return_exceptions=True)
