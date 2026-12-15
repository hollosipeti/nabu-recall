"""Native HA event subscriptions and one-shot delivery."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from time import monotonic
from .proactive_travel import next_travel_check, parse_arrival
from .proactive_travel_task import evaluate_travel
from .proactive_calendar import revalidate_calendar
from .proactive_delivery import deliver
from .proactive_config import revision
from .proactive_retention import retention_days

from homeassistant.core import callback
from homeassistant.helpers.event import async_track_point_in_utc_time, async_track_state_change_event

_LOGGER = logging.getLogger(__name__)


class EventManager:
    def __init__(self, hass, entry, registry):
        self.hass = hass
        self.entry = entry
        self.registry = registry
        self._subscriptions = {}
        self._calendar_subscriptions = {}
        self._calendar_hints = {}
        self._refresh_task = None
        self._dirty = False
        self._closed = False
        self._jobs = set()
        self._travel_running = set()
        self._last_travel_check = float('-inf')
        self._travel_active = False
        self._delivery_lock = asyncio.Lock()
        self._recovered = False
        self._maintenance_cancel = None
        self._maintenance_days = None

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
                if not self._recovered:
                    await self.registry.recover_interrupted_delivery()
                    self._recovered = True
                await self._maintain_history()
                tasks = await self.registry.list_tasks()
                if self._closed:
                    return
                pending = {t["id"]: t["trigger"] for t in tasks if t["status"] == "pending"
                           and (t["trigger"]["type"] != "travel" or self.entry.options.get("proactive_waze_enabled", False))}
                for task_id, (trigger, cancel) in list(self._subscriptions.items()):
                    if pending.get(task_id) != trigger:
                        cancel()
                        self._subscriptions.pop(task_id)
                self._sync_calendar_hints(pending)
                for task_id, trigger in pending.items():
                    if task_id not in self._subscriptions and task_id not in self._travel_running:
                        self._subscribe(task_id, trigger)
        except Exception:
            self._clear()
            _LOGGER.warning("Nabu Recall proactive listener refresh failed")

    async def _maintain_history(self):
        days = retention_days(self.entry.options)
        if self._maintenance_cancel is not None and self._maintenance_days == days:
            return
        if self._maintenance_cancel is not None:
            self._maintenance_cancel()
            self._maintenance_cancel = None
        self._maintenance_days = days
        if not days:
            return

        @callback
        def maintenance_due(now):
            self._maintenance_cancel = None
            self.changed()

        self._maintenance_cancel = async_track_point_in_utc_time(
            self.hass, maintenance_due, datetime.now(timezone.utc) + timedelta(days=1))
        try:
            await self.registry.purge_history(days)
        except Exception:
            _LOGGER.warning("Nabu Recall history maintenance failed; retry next day")

    @callback
    def _clear(self):
        if self._maintenance_cancel is not None:
            self._maintenance_cancel()
            self._maintenance_cancel = None
        for _, cancel in self._subscriptions.values():
            cancel()
        self._subscriptions.clear()
        for cancel in self._calendar_subscriptions.values():
            cancel()
        self._calendar_subscriptions.clear()
        self._calendar_hints.clear()

    @callback
    def _sync_calendar_hints(self, pending):
        """Listen only to calendars referenced by pending trips, not all calendars."""
        calendars = {t["calendar"]["entity_id"] for t in pending.values() if t.get("calendar")}
        for entity in set(self._calendar_subscriptions) - calendars:
            self._calendar_subscriptions.pop(entity)()
        for entity in calendars - set(self._calendar_subscriptions):
            self._calendar_subscriptions[entity] = async_track_state_change_event(
                self.hass, [entity], self._calendar_changed)
        for task_id in set(self._calendar_hints) - set(pending):
            self._calendar_hints.pop(task_id, None)

    @callback
    def _calendar_changed(self, event):
        if self._closed or not self.entry.options.get("proactive_enabled") or not self.entry.options.get("proactive_waze_enabled"):
            return
        entity = event.data.get("entity_id")
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if new is None or new.state in ("unknown", "unavailable"):
            return
        if old is not None and old.state == new.state and old.attributes == new.attributes:
            return
        now = datetime.now(timezone.utc)
        for task_id, (trigger, cancel) in list(self._subscriptions.items()):
            if (trigger.get("calendar", {}).get("entity_id") != entity
                    or task_id in self._travel_running
                    or parse_arrival(trigger["arrival_at"]) <= now + timedelta(hours=6)
                    or monotonic() - self._calendar_hints.get(task_id, float("-inf")) < 60):
                continue
            self._calendar_hints[task_id] = monotonic()
            cancel()
            self._subscriptions.pop(task_id, None)
            self._subscribe_travel(task_id, trigger, now + timedelta(seconds=1))

    @callback
    def _launch(self, task_id, trigger, status):
        if self._closed or not self.entry.options.get("proactive_enabled", False):
            return
        job = self.hass.async_create_task(self._resolve(task_id, trigger, status))
        self._jobs.add(job)
        job.add_done_callback(self._jobs.discard)

    async def _resolve(self, task_id, trigger, status, plan=None, expected_config=None):
        try:
            changed = await self.registry.mark_triggered(task_id, trigger, status, plan)
            if changed and status == "triggered":
                await self._deliver_once(task_id, expected_config)
        except Exception:
            _LOGGER.warning("Nabu Recall proactive dry-run outcome not persisted")

    async def _deliver_once(self, task_id, expected_config=None):
        async with self._delivery_lock:
            if self._closed:
                return
            if not self.entry.options.get("proactive_enabled") or not self.entry.options.get("proactive_delivery_enabled"):
                await self.registry.block_unclaimed(task_id)
                return
            dispatch_config = revision(self.entry.options)
            task = await self.registry.claim_delivery(task_id)
            if task is None:
                return
            try:
                if self._closed or dispatch_config != revision(self.entry.options):
                    status = "delivery_blocked"
                elif task["trigger"]["type"] == "travel":
                    valid = self._travel_dispatch_valid(task, expected_config)
                    if valid and task["trigger"].get("calendar"):
                        valid = await revalidate_calendar(self.hass, self.entry, task["trigger"])
                        valid = valid and self._travel_dispatch_valid(task, expected_config)
                    if valid and not self._closed:
                        status = await deliver(self.hass, self.entry, task, self.registry)
                    else:
                        status = "delivery_blocked"
                else:
                    status = await deliver(self.hass, self.entry, task, self.registry)
            except Exception as exc:
                status = "delivery_unknown"
                _LOGGER.warning("Nabu Recall delivery result unknown; no retry (%s)", type(exc).__name__)
            if task.get("delivery_report"):
                await self.registry.finish_delivery(task_id, status, report=task["delivery_report"], expected_delivery=task.get("delivery_started_at"))
            else:
                await self.registry.finish_delivery(task_id, status, expected_delivery=task.get("delivery_started_at"))

    def _travel_dispatch_valid(self, task, expected_config):
        """Never dispatch stale estimates after a queued delivery or config change."""
        if not self.entry.options.get("proactive_waze_enabled") or expected_config != revision(self.entry.options):
            return False
        plan = task.get("travel_plan")
        if not plan:
            return False
        now = datetime.now(timezone.utc)
        try:
            age = now - parse_arrival(plan["estimated_at"])
            return timedelta(0) <= age <= timedelta(minutes=5) and now < parse_arrival(task["trigger"]["arrival_at"])
        except (ValueError, KeyError, TypeError):
            return False

    @callback
    def _subscribe(self, task_id, trigger):
        if trigger["type"] == "travel":
            now = datetime.now(timezone.utc)
            arrival = parse_arrival(trigger["arrival_at"])
            self._subscribe_travel(task_id, trigger, max(now + timedelta(seconds=1), arrival - timedelta(hours=6)))
            return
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

    @callback
    def _subscribe_travel(self, task_id, trigger, at):
        if self._closed or not self.entry.options.get("proactive_enabled") or not self.entry.options.get("proactive_waze_enabled"):
            return

        @callback
        def check(now):
            self._subscriptions.pop(task_id, None)
            if self._closed or task_id in self._travel_running:
                return
            self._travel_running.add(task_id)
            job = self.hass.async_create_task(self._travel_check(task_id, trigger))
            self._jobs.add(job)
            job.add_done_callback(self._jobs.discard)

        cancel = async_track_point_in_utc_time(self.hass, check, at)
        self._subscriptions[task_id] = (trigger, cancel)

    async def _travel_check(self, task_id, trigger):
        next_at = None
        arrival = parse_arrival(trigger["arrival_at"])
        try:
            if self._closed or not self.entry.options.get("proactive_enabled") or not self.entry.options.get("proactive_waze_enabled"):
                return
            tasks = await self.registry.list_tasks()
            task = next((t for t in tasks if t["id"] == task_id and t["status"] == "pending" and t["trigger"] == trigger), None)
            if task is None:
                return
            now = datetime.now(timezone.utc)
            if now >= arrival:
                await self.registry.mark_triggered(task_id, trigger, "expired")
                return
            if self._travel_active or monotonic() - self._last_travel_check < 30:
                next_at = min(arrival, now + timedelta(minutes=1))
                return
            self._travel_active = True
            self._last_travel_check = monotonic()
            try:
                expected_config = revision(self.entry.options)
                if now < arrival - timedelta(hours=6):
                    # Calendar hint only: do not contact Waze outside its normal window.
                    valid = await revalidate_calendar(self.hass, self.entry, trigger)
                    status, plan = ("pending", None) if valid else ("needs_review", None)
                else:
                    status, plan = await evaluate_travel(self.hass, self.entry, task)
            finally:
                self._travel_active = False
            if self._closed or not self.entry.options.get("proactive_enabled") or not self.entry.options.get("proactive_waze_enabled"):
                return
            now = datetime.now(timezone.utc)
            if now >= arrival:
                await self.registry.mark_triggered(task_id, trigger, "expired")
            elif expected_config != revision(self.entry.options):
                next_at = min(arrival, now + timedelta(minutes=1))
            elif status != "pending":
                await self._resolve(task_id, trigger, status, plan, expected_config)
            else:
                next_at = arrival - timedelta(hours=6) if plan is None else next_travel_check(now, arrival, plan)
        except Exception:
            _LOGGER.warning("Nabu Recall travel check unavailable; no estimate assumed")
            now = datetime.now(timezone.utc)
            next_at = min(arrival, now + timedelta(minutes=15)) if now < arrival else now + timedelta(minutes=15)
        finally:
            self._travel_running.discard(task_id)
            if next_at is not None and not self._closed and self.entry.options.get("proactive_enabled") and self.entry.options.get("proactive_waze_enabled"):
                try:
                    tasks = await self.registry.list_tasks()
                    if any(t["id"] == task_id and t["status"] == "pending" and t["trigger"] == trigger for t in tasks) and task_id not in self._subscriptions:
                        self._subscribe_travel(task_id, trigger, max(next_at, datetime.now(timezone.utc) + timedelta(seconds=1)))
                except Exception:
                    _LOGGER.warning("Nabu Recall travel listener could not be rearmed")
            # Reconcile a concurrently edited trigger, but never spin on a failed write.
            if not self._closed and self.entry.options.get("proactive_enabled"):
                try:
                    tasks = await self.registry.list_tasks()
                    if any(t["id"] == task_id and t["status"] == "pending" and t["trigger"] != trigger for t in tasks):
                        self.changed()
                except Exception:
                    _LOGGER.warning("Nabu Recall travel reconciliation failed")

    async def close(self):
        self._closed = True
        self._clear()
        jobs = set(self._jobs)
        if self._refresh_task is not None:
            jobs.add(self._refresh_task)
        for job in jobs:
            job.cancel()
        if jobs:
            await asyncio.gather(*jobs, return_exceptions=True)
