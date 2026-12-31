"""Agenda metadata attached to events already present in Home Assistant calendars."""
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, replace
from datetime import datetime, time, timedelta, timezone
from hashlib import sha256
import json
from urllib.parse import quote
from zoneinfo import ZoneInfo

from .model import AgendaError, collection, entity_id, fields, identifier, ITEM_ID, when
from .registry import ITEM_FIELDS, MAX_ITEMS, MAX_RECEIPTS, Item, occurrence, parse_item
from .geocoding import destination_in_title

METADATA = tuple(key for key in ITEM_FIELDS if key not in ("title", "starts_at"))


def calendar_ids(values):
    return [entity_id(value, "calendar") for value in collection(values, 12, list)]


def event_reference(calendar_key, uid, instance=None):
    if not calendar_key or not isinstance(uid, str) or not uid:
        return None
    return sha256(json.dumps([calendar_key, uid, instance], ensure_ascii=False).encode()).hexdigest()[:32]


@dataclass(frozen=True)
class Event:
    calendar: str
    calendar_key: str | None
    uid: str | None
    instance: str | None
    title: str
    start: object
    end: object
    location: str | None
    recurring: bool = False

    @property
    def id(self):
        return event_reference(self.calendar_key, self.uid, self.instance)


    @property
    def delete_revision(self):
        if not self.id or self.recurring or self.instance:
            return None
        values = [self.id, self.title, self.start.isoformat(), self.end.isoformat(), self.location]
        return sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()[:32]


def calendar_reference(hass, calendar, uid, instance=None):
    if not uid:
        return None
    from homeassistant.helpers import entity_registry as er

    record = er.async_get(hass).async_get(calendar)
    return event_reference(record.id if record else None, uid, instance)


class CalendarFeed:
    def __init__(self, hass):
        self.hass = hass

    def _entity(self, entity_id):
        from homeassistant.components.calendar.const import DATA_COMPONENT
        from homeassistant.helpers import entity_registry as er

        registry = er.async_get(self.hass)
        component = self.hass.data.get(DATA_COMPONENT)
        entity = component.get_entity(entity_id) if component else None
        if entity is None or not entity.available:
            raise AgendaError("calendar_unavailable")
        return entity, registry.async_get(entity_id)

    def entity_id(self, calendar_key):
        from homeassistant.helpers import entity_registry as er

        record = er.async_get(self.hass).async_get(calendar_key)
        return record.entity_id if record else None

    def color(self, calendar):
        from homeassistant.helpers import entity_registry as er

        record = er.async_get(self.hass).async_get(calendar)
        return record.options.get("calendar", {}).get("color") if record else None

    async def read(self, calendar, start, end):
        entity, record = self._entity(calendar)
        # Match the native HA calendar view's timezone when querying providers.
        zone = ZoneInfo(self.hass.config.time_zone)
        async with asyncio.timeout(12):
            values = await entity.async_get_events(self.hass, start.astimezone(zone), end.astimezone(zone))
        return [
            Event(calendar, record.id if record else None,
                  None if row.rrule and not row.recurrence_id else row.uid,
                  row.recurrence_id, row.summary, row.start, row.end, row.location or None, bool(row.rrule))
            for row in values
        ]

    async def current_for_dispatch(self, event):
        """Google can serve a cached HA snapshot. Confirm the exact live occurrence."""
        entity, record = self._entity(event.calendar)
        if record is None or record.platform != "google":
            return True  # Overlay.verify has just fetched the provider's window.
        from ..google_calendar import _BASE, _bound, _google_request

        description = getattr(entity, "entity_description", None)
        if description is None or description.search or description.event_type:
            return False
        entry = self.hass.config_entries.async_get_entry(record.config_entry_id)
        service = getattr(getattr(entry, "runtime_data", None), "service", None)
        auth = getattr(service, "_auth", None)
        calendar_id = getattr(entity, "calendar_id", None)
        if not calendar_id or not callable(getattr(auth, "async_get_access_token", None)):
            return False
        url = _BASE + quote(calendar_id, safe="") + "/events"
        request = _google_request(self.hass, auth)
        if event.instance:
            candidates = [await request("GET", url + "/" + quote(event.instance, safe=""))]
        else:
            result = await request("GET", url, params={"iCalUID": event.uid, "showDeleted": "false"})
            if result.get("nextPageToken"):
                return False
            candidates = result.get("items", [])
        matches = [raw for raw in candidates if raw.get("iCalUID") == event.uid
                   and raw.get("status") == "confirmed"
                   and (raw.get("id") == event.instance and raw.get("recurringEventId")
                        if event.instance else not (raw.get("recurringEventId") or raw.get("recurrence")))]
        if len(matches) != 1:
            return False
        raw = matches[0]
        return (_bound(raw["start"]) == event.start and _bound(raw["end"]) == event.end
                and raw.get("summary", "") == event.title and (raw.get("location") or None) == event.location)


class RouteEvidenceFromTitle(AgendaError):
    """The supplied evidence occurs only inside the event title."""


def verify_route_request(source_text, request, title):
    """Check provenance outside the event title; the model interprets the clause."""
    quote = request.strip().casefold() if isinstance(request, str) else ""
    literal_title = title.strip().casefold()
    if not quote or len(quote) > 500 or not source_text or not literal_title:
        raise AgendaError("route_request_unverified")
    # Require the supplied clause to occur outside every literal title mention.
    # This compares data boundaries only, independent of the language in use.
    surrounding_text = source_text.casefold().split(literal_title)
    if any(quote in segment for segment in surrounding_text):
        return
    if len(surrounding_text) > 1 and quote in literal_title:
        raise RouteEvidenceFromTitle("route_request_unverified")
    raise AgendaError("route_request_unverified")


class Overlay:
    def __init__(self, registry, feed):
        self.registry = registry
        self.feed = feed
        self.default = None
        self.google_edit = False
        self.live = {}
        self.live_events = {}

    def calendars(self):
        return list(self.registry.config.calendars or ((self.default,) if self.default else ()))

    def legacy(self):
        return [self.registry.view(item) for item in self.registry.items.values() if item.calendar_key is None]

    @staticmethod
    def _window(observed, zone):
        day = observed.astimezone(zone).date() if isinstance(observed, datetime) else observed
        return datetime.combine(day, time.min, zone), datetime.combine(day + timedelta(days=1), time.min, zone)

    async def _read(self, calendar, start, end):
        try:
            return await self.feed.read(calendar, start, end)
        except Exception:
            return None

    async def attach(self, calendar, reference, observed, values, *, zone=None, remove=False,
                     legacy_id=None, route_evidence=None):
        from datetime import timezone

        identifier(reference, ITEM_ID)
        fields(values, METADATA)
        events = await self._read(calendar, *self._window(observed, zone or timezone.utc))
        matches = [event for event in events or [] if event.id == reference and event.start == observed]
        if len(matches) != 1:
            raise AgendaError("event_not_verified")
        event = matches[0]
        if route_evidence is not None and any(values.get(key) is not None for key in ("origin_id", "destination_id")):
            verify_route_request(*route_evidence, event.title)
        async with self.registry.lock:
            staged = dict(self.registry.items)
            current = staged.get(reference)
            receipts = dict(self.registry.receipts)
            legacy = None
            if legacy_id is not None:
                legacy = staged.get(identifier(legacy_id, ITEM_ID))
                if (legacy is None or legacy.calendar_key or legacy.migrated_to
                        or current is not None or remove):
                    raise AgendaError("legacy_link_conflict")
                staged[legacy.id] = replace(legacy, migrated_to=reference)
            if current is not None and current.calendar_key != event.calendar_key:
                raise AgendaError("event_not_verified")
            if remove:
                if current is not None:
                    staged.pop(reference)
                    await self.registry._commit(staged, self.registry.receipts)
                    self.registry.departures.pop(reference, None)
                    self.live.pop(reference, None)
                    self.live_events.pop(reference, None)
                return {"metadata_removed": reference}
            if current is None and len(staged) >= MAX_ITEMS:
                raise AgendaError("agenda_full")
            source = current or legacy
            metadata = {key: getattr(source, key) for key in METADATA} if source else {}
            item = parse_item(reference, {**metadata, **values, "title": event.title,
                                         "starts_at": event.start.isoformat()}, self.registry.config)
            item = replace(item, calendar_key=event.calendar_key)
            if item != current:
                if legacy is not None:
                    for (item_id, target), receipt in self.registry.receipts.items():
                        if item_id == legacy.id:
                            receipts[(reference, target)] = replace(receipt, item_id=reference, occurrence=occurrence(item))
                    if len(receipts) > MAX_RECEIPTS:
                        raise AgendaError("reminder_receipts_full")
                staged[reference] = item
                await self.registry._commit(staged, receipts)
                self.registry.departures.pop(reference, None)
                self.live.pop(reference, None)
                self.live_events.pop(reference, None)
            return self.registry.view(self._event_item(event, item), include_estimate=False)

    @asynccontextmanager
    async def prepare_move(self, source, target, uid, title, starts):
        """Stage destination metadata durably before any provider write."""
        _, origin = self.feed._entity(source)
        _, destination = self.feed._entity(target)
        if origin is None or destination is None:
            raise AgendaError("event_not_verified")
        src, dst = (event_reference(record.id, uid) for record in (origin, destination))
        registry = self.registry
        async with registry.lock:
            items, receipts = dict(registry.items), dict(registry.receipts)
            source_item = items.get(src, Item(src, title, starts.isoformat(), calendar_key=origin.id))
            dest_item = replace(source_item, id=dst, title=title, starts_at=starts.isoformat(),
                                calendar_key=destination.id)
            if dst in items and items[dst] != dest_item:
                raise AgendaError("legacy_link_conflict")
            for (reference, target_id), receipt in registry.receipts.items():
                if reference != src:
                    continue
                moved = replace(receipt, item_id=dst, occurrence=occurrence(dest_item))
                if receipts.get((dst, target_id), moved) != moved:
                    raise AgendaError("legacy_link_conflict")
                receipts[(dst, target_id)] = moved
            items[dst] = dest_item
            if len(items) > MAX_ITEMS or len(receipts) > MAX_RECEIPTS:
                raise AgendaError("agenda_full")
            await registry._commit(items, receipts)

            async def finish():
                remaining = {key: (replace(item, migrated_to=dst) if item.migrated_to == src else item)
                             for key, item in items.items() if key != src}
                await registry._commit(remaining, {key: value for key, value in receipts.items() if key[0] != src})
                registry.departures.pop(src, None)
                self.live.pop(src, None)
                self.live_events.pop(src, None)

            yield finish

    def _event_item(self, event, saved=None):
        config = self.registry.config
        item = saved or Item(event.id, event.title, event.start.isoformat(), calendar_key=event.calendar_key)
        person_id = config.person_id(item.person_id)
        if person_id is None:
            title = " ".join(event.title.casefold().split())
            matches = set()
            for key, person in config.people.items():
                names = (self.registry.person_name(person), *config.historical_names.get(key, ()))
                for name in names:
                    prefix = " ".join(name.casefold().split())
                    if (prefix and title.startswith(prefix)
                            and title[len(prefix):len(prefix) + 1] in ("", " ", ":", "-", "–", "—")):
                        matches.add(key)
            if len(matches) == 1:
                person_id, = matches
        location = item.location or event.location
        if not (location or item.destination_id) and person_id:
            location = destination_in_title(event.title)
        return replace(item, title=event.title, starts_at=event.start.isoformat(), person_id=person_id,
                       location=location)

    def row(self, event, color):
        saved = self.registry.items.get(event.id)
        item = self._event_item(event, saved)
        current = self.live.get(event.id) == item and self.live_events.get(event.id) == event
        metadata = self.registry.view(item, include_estimate=current)
        if event.id is None and isinstance(event.start, datetime) and self.registry.config.waze_region:
            metadata["departure"] = {"status": "unverified_event"}
        elif (metadata["departure"]["status"] == "pending_estimate"
              and isinstance(event.start, datetime) and event.start <= datetime.now(timezone.utc)):
            metadata["departure"] = {"status": "event_started"}
        return {**metadata, "id": event.id, "calendar": event.calendar, "color": color,
                "assigned_person_id": self.registry.config.person_id(saved.person_id) if saved else None,
                "title": event.title, "starts_at": event.start.isoformat(), "end": event.end.isoformat(),
                "location": metadata.get("location") or event.location or metadata["departure"].get("location_label"),
                "observed_start": event.start.isoformat(), "delete_revision": event.delete_revision,
                "departure": metadata["departure"]}

    async def rows(self, calendars, start, end):
        groups = await asyncio.gather(*(self._read(calendar, start, end) for calendar in calendars))
        events, unavailable = [], []
        for calendar, group in zip(calendars, groups):
            if group is None:
                unavailable.append(calendar)
                continue
            color = self.feed.color(calendar) if hasattr(self.feed, "color") else None
            fallback = self.registry.config.colors.get(calendar)
            events.extend({**self.row(event, color or fallback), "fallback_color": fallback}
                          for event in group)
        return {"events": events, "failed": unavailable, "legacy": self.legacy()}

    async def refresh_reminders(self, now, end):
        saved = self.registry.items
        linked = {item.calendar_key: self.feed.entity_id(item.calendar_key)
                  for item in saved.values() if item.calendar_key}
        calendars = tuple(dict.fromkeys((*self.calendars(), *(value for value in linked.values() if value))))
        groups = await asyncio.gather(*(self._read(calendar, now, end) for calendar in calendars))
        events = {}
        for group in groups:
            for event in group or ():
                if event.id is not None:
                    events.setdefault(event.id, []).append(event)
        async with self.registry.lock:
            current, current_events = {}, {}
            if saved is self.registry.items:
                for reference, matches in events.items():
                    if len(matches) == 1:
                        event = matches[0]
                        fresh = self._event_item(event, saved.get(reference))
                        if not fresh.person_id:
                            continue
                        previous = self.live.get(reference)
                        current[reference] = (previous if previous == fresh and
                                              self.live_events.get(reference) == event else fresh)
                        current_events[reference] = event
            for reference, previous in self.live.items():
                if reference not in current or current[reference] is not previous:
                    self.registry.departures.pop(reference, None)
            self.live, self.live_events = current, current_events

    async def verify(self, item):
        calendar = self.feed.entity_id(item.calendar_key)
        if not calendar:
            return False
        start = when(item.starts_at)
        try:
            events = await self.feed.read(calendar, start, start + timedelta(seconds=1))
            candidates = [event for event in events if event.id == item.id]
            return (len(candidates) == 1 and candidates[0].start == start
                    and candidates[0] == self.live_events.get(item.id)
                    and await self.feed.current_for_dispatch(candidates[0]))
        except Exception:
            return False
