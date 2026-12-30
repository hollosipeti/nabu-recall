"""Automatic departure reminders for explicitly scheduled Agenda items."""
import asyncio
from datetime import datetime, timedelta, timezone
import logging
import math
import re

from .model import AgendaError, when

_LOGGER = logging.getLogger(__name__)
LOOKAHEAD = timedelta(days=2)
LOOKUP_INTERVAL = timedelta(minutes=5)

def memory_route_context(registry, person_id, person, title, memory):
    if not memory:
        return {}
    names = tuple(dict.fromkeys(filter(None, (registry.person_name(person),
        *registry.config.historical_names.get(person_id, ())))))
    title = title.strip()
    for name in sorted(names, key=len, reverse=True):
        match = re.match(re.escape(name) + r"(?:[\s:–—-]+|$)", title, re.IGNORECASE)
        if match:
            title = title[match.end():].strip()
            break
    return {"memory": memory, "people": names[:12], "label": title}


class Reminders:
    def __init__(self, registry, travel, notifier=None, clock=None, overlay=None, memory=None):
        self.registry = registry
        self.config = registry.config
        self.travel = travel
        self.notify = notifier
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.overlay = overlay
        self.memory = memory
        self._running = False
        self._previous = {}
        self._routes = asyncio.Semaphore(4)

    async def tick(self, _scheduled_at=None):
        if self._running or self.registry.config is not self.config:
            return
        self._running = True
        try:
            now = self.clock()
            if self.overlay:
                await self.overlay.refresh_reminders(now, now + LOOKAHEAD)
            current = self._items()
            self._previous = {key: value for key, value in self._previous.items()
                              if current.get(key) is value[0]}
            items = tuple(item for item in current.values()
                          if item.remind or (self.overlay and item.person_id))
            await asyncio.gather(*(self._evaluate(item, now) for item in items))
        finally:
            self._running = False

    async def _evaluate(self, item, now):
        registry = self.registry
        starts = when(item.starts_at)
        if not isinstance(starts, datetime) or not now < starts <= now + LOOKAHEAD:
            registry.departures.pop(item.id, None)
            return
        person = self.config.people.get(self.config.person_id(item.person_id))
        if not person or not person.position_entity:
            _LOGGER.debug("Agenda: nincs az eseményhez rendelt helyzetforrás")
            registry.departures[item.id] = {"status": "needs_origin"}
            return
        destination = self.config.destinations.get(item.destination_id)
        if destination is None and self.overlay:
            destination = item.location
        if not destination and not (self.overlay and self.memory):
            registry.departures[item.id] = {"status": "needs_destination"}
            return
        dispatch = self.notify and (self.overlay is not None or item.remind)
        configured_targets = (person.notification_targets or self.notify.automatic_targets(person)) if dispatch else ()
        targets = registry.unclaimed(item, configured_targets, now) if configured_targets else []
        if configured_targets and not targets:
            return
        voice = self.config.voice_satellite
        if targets and voice:
            targets += registry.unclaimed(item, (voice,), now)

        async with self._routes:
            if not self._current(item, starts):
                return
            previous = self._previous.get(item.id)
            if (previous and previous[0] is item and now - previous[1] < LOOKUP_INTERVAL
                    and previous[2]["status"] != "needs_origin"):
                plan = previous[2]
            else:
                plan = await self._estimate(item, person, destination, starts)
                self._previous[item.id] = (item, self.clock(), plan)

        async with registry.lock:
            now = self.clock()
            if not self._current(item, starts):
                return
            registry.departures[item.id] = plan
            if (not targets or plan["status"] != "waze"
                    or now < when(plan["departure_at"]) - timedelta(minutes=self.config.notification_lead_minutes)):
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
                plan = await self._estimate(item, person, destination, starts)
                self._previous[item.id] = (item, self.clock(), plan)

        async with registry.lock:
            now = self.clock()
            if not self._current(item, starts):
                return
            registry.departures[item.id] = plan
            if plan["status"] != "waze" or now < when(plan["departure_at"]) - timedelta(minutes=self.config.notification_lead_minutes):
                return
        for target in targets:
            async with registry.lock:
                if not self._current(item, starts):
                    return
                try:
                    available = (self.notify.can_announce(target, person) if target == voice
                                 else self.notify.available(target))
                    if not available:
                        continue
                    if self.overlay and not await self.overlay.verify(item):
                        registry.departures.pop(item.id, None)
                        return
                    if self._current(item, starts) and await registry.claim(item, target, self.clock()):
                        remaining = max(0, math.ceil((when(plan["departure_at"]) - self.clock()).total_seconds() / 60))
                        name = registry.person_name(person)
                        title = item.title.strip()
                        if name:
                            title = re.sub(r"^" + re.escape(name) + r"[\s:–—-]+", "", title, count=1, flags=re.IGNORECASE) or title
                        prefix = f"{name}, " if name else ""
                        message = (f"{prefix}{remaining} perc múlva indulnod kell. Program: {title}" if remaining
                                   else f"{prefix}ideje elindulnod. Program: {title}")
                        if target == voice:
                            if self.notify.can_announce(target, person):
                                await self.notify.announce(target, item, message=message)
                        else:
                            await self.notify.send(target, item, {**plan, "notification_message": message})
                except (AgendaError, OSError, RuntimeError, TimeoutError):
                    # An ambiguous push result must not produce an automatic retry.
                    _LOGGER.warning("Az Agenda indulási értesítése nem igazolható")

    async def _estimate(self, item, person, destination, starts):
        context = memory_route_context(self.registry, item.person_id, person, item.title,
                                       self.memory if self.overlay else None)
        return await self.travel.estimate(person.position_entity, destination,
                                          starts, item.buffer_minutes, self.clock(), **context)

    def _items(self):
        return self.overlay.live if self.overlay else self.registry.reminder_items()

    def _current(self, item, starts):
        return (self.registry.config is self.config and self._items().get(item.id) is item
                and self.clock() < starts)
