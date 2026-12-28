"""Automatic departure reminders for explicitly scheduled Agenda items."""
import asyncio
from datetime import datetime, timedelta, timezone
import logging

from .model import AgendaError, when

_LOGGER = logging.getLogger(__name__)
LOOKAHEAD = timedelta(days=2)
LOOKUP_INTERVAL = timedelta(minutes=5)


class Reminders:
    def __init__(self, registry, travel, notifier=None, clock=None):
        self.registry = registry
        self.config = registry.config
        self.travel = travel
        self.notify = notifier
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self._running = False
        self._previous = {}
        self._routes = asyncio.Semaphore(4)

    async def tick(self, _scheduled_at=None):
        if self._running or self.registry.config is not self.config:
            return
        self._running = True
        try:
            self._previous = {key: value for key, value in self._previous.items()
                              if self.registry.items.get(key) is value[0]}
            now = self.clock()
            items = tuple(item for item in self.registry.items.values() if item.remind)
            await asyncio.gather(*(self._evaluate(item, now) for item in items))
        finally:
            self._running = False

    async def _evaluate(self, item, now):
        registry = self.registry
        starts = when(item.starts_at)
        if not isinstance(starts, datetime) or not now < starts <= now + LOOKAHEAD:
            registry.departures.pop(item.id, None)
            return
        person = self.config.people.get(item.person_id)
        if not person or not person.position_entity:
            registry.departures[item.id] = {"status": "needs_origin"}
            return
        destination = self.config.destinations.get(item.destination_id)
        if not destination:
            registry.departures[item.id] = {"status": "needs_destination"}
            return
        targets = registry.unclaimed(item, person.notification_targets, now) if self.notify else []
        if self.notify and person.notification_targets and not targets:
            return

        async with self._routes:
            if not self._current(item, starts):
                return
            previous = self._previous.get(item.id)
            if previous and previous[0] is item and now - previous[1] < LOOKUP_INTERVAL:
                plan = previous[2]
            else:
                plan = await self.travel.estimate(person.position_entity, destination,
                                                  starts, item.buffer_minutes, self.clock())
                self._previous[item.id] = (item, self.clock(), plan)

        async with registry.lock:
            now = self.clock()
            if not self._current(item, starts):
                return
            registry.departures[item.id] = plan
            if (not targets or plan["status"] != "waze"
                    or now < when(plan["departure_at"])):
                return
            # At the due boundary, refresh even a recent forecast unless this
            # evaluation just obtained it. Failed refreshes never send an alert.
            if previous and previous[2] is plan:
                self._previous.pop(item.id, None)
                refresh = True
            else:
                refresh = False
        if refresh:
            async with self._routes:
                if not self._current(item, starts):
                    return
                plan = await self.travel.estimate(person.position_entity, destination,
                                                  starts, item.buffer_minutes, self.clock())
                self._previous[item.id] = (item, self.clock(), plan)

        async with registry.lock:
            now = self.clock()
            if not self._current(item, starts):
                return
            registry.departures[item.id] = plan
            if plan["status"] != "waze" or now < when(plan["departure_at"]):
                return
        for target in targets:
            async with registry.lock:
                if not self._current(item, starts):
                    return
                try:
                    if not self.notify.available(target):
                        continue
                    if await registry.claim(item, target, self.clock()):
                        await self.notify.send(target, item, plan)
                except (AgendaError, OSError, RuntimeError, TimeoutError):
                    # An ambiguous push result must not produce an automatic retry.
                    _LOGGER.warning("Agenda reminder could not be completed")

    def _current(self, item, starts):
        return (self.registry.config is self.config and self.registry.items.get(item.id) is item
                and self.clock() < starts)
