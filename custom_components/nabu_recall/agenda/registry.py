"""Agenda owns only its separate HA storage. No calendar or memory adapter."""
import asyncio
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4

from .model import (
    AgendaError, ITEM_ID, boolean, collection, entity_id, fields, identifier, number, resolve, text, when,
)

MAX_ITEMS = 500
MAX_RECEIPTS = MAX_ITEMS * 13 * 2
ITEM_FIELDS = ("title", "starts_at", "person_id", "location", "origin_id", "destination_id",
               "buffer_minutes", "remind")


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    starts_at: str
    person_id: str | None = None
    location: str | None = None
    origin_id: str | None = None
    destination_id: str | None = None
    buffer_minutes: int = 0
    remind: bool = False
    calendar_key: str | None = None
    migrated_to: str | None = None


@dataclass(frozen=True)
class Receipt:
    item_id: str
    target: str
    occurrence: str
    claimed_at: str


def occurrence(item):
    if item.calendar_key is not None:
        return sha256(item.id.encode()).hexdigest()
    return sha256((item.starts_at + "\0" + item.title).encode()).hexdigest()


def parse_item(item_id, data, config=None):
    fields(data, ITEM_FIELDS, ("title", "starts_at"))
    values = {}
    for name in ("person_id", "origin_id", "destination_id"):
        value = data.get(name)
        if value is not None:
            identifier(value)
            if config:
                if name == "person_id":
                    value = resolve(config.people, config.person_id(value))
                else:
                    resolve(config.locations, value)
        values[name] = value
    label = data.get("location")
    starts_at = when(data["starts_at"])
    if isinstance(starts_at, datetime):
        starts_at = starts_at.astimezone(timezone.utc)
    return Item(identifier(item_id, ITEM_ID), text(data["title"]), starts_at.isoformat(),
                location=text(label) if label is not None else None,
                buffer_minutes=number(data.get("buffer_minutes", 0), 0, 1440),
                remind=boolean(data.get("remind", False)), **values)


class Registry:
    def __init__(self, config, storage, person_name=None):
        self.config = config
        self.storage = storage
        self.lock = asyncio.Lock()
        self.items = {}
        self.receipts = {}
        self.departures = {}
        self._person_name = person_name

    async def load(self):
        raw = await self.storage.async_load()
        if raw is None:
            return
        items = fields(raw, ("items", "receipts"), ("items",))["items"]
        parsed = {}
        for data in collection(items, MAX_ITEMS, list):
            fields(data, ("id", "calendar_key", "migrated_to", *ITEM_FIELDS), ("id",))
            item = parse_item(data["id"], {k: v for k, v in data.items() if k not in ("id", "calendar_key", "migrated_to")})
            if data.get("calendar_key") is not None:
                item = replace(item, calendar_key=text(data["calendar_key"]))
            if data.get("migrated_to") is not None:
                item = replace(item, migrated_to=identifier(data["migrated_to"], ITEM_ID))
            if item.id in parsed:
                raise AgendaError("duplicate_item")
            parsed[item.id] = item
        receipts = {}
        for row in collection(raw.get("receipts", []), MAX_RECEIPTS, list):
            keys = ("item_id", "target", "occurrence", "claimed_at")
            fields(row, keys, keys)
            stamp = when(row["claimed_at"])
            digest = row["occurrence"]
            if (not isinstance(stamp, datetime) or not isinstance(digest, str)
                    or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest)):
                raise AgendaError("invalid_receipt")
            target = row["target"]
            domain = "assist_satellite" if isinstance(target, str) and target.startswith("assist_satellite.") else "notify"
            receipt = Receipt(identifier(row["item_id"], ITEM_ID), entity_id(target, domain),
                              digest, stamp.isoformat())
            key = (receipt.item_id, receipt.target)
            if key in receipts:
                raise AgendaError("duplicate_receipt")
            receipts[key] = receipt
        self.items, self.receipts = parsed, receipts

    def catalog(self, *, admin=False):
        people = {key: {**(asdict(value) if admin else {}), "name": self.person_name(value)}
                  for key, value in self.config.people.items()}
        return {"people": people, "locations": self.config.locations, "calendars": self.config.calendars,
                "notifications_enabled": self.config.notifications}

    def person_name(self, person):
        return ((self._person_name(person.person_entity) if self._person_name and person.person_entity else None)
                or person.name)

    def view(self, item, *, include_estimate=True):
        person_id = self.config.person_id(item.person_id)
        person = self.config.people.get(person_id)
        destination = item.destination_id if item.destination_id in self.config.locations else None
        origin = item.origin_id if item.origin_id in self.config.locations else None
        if not isinstance(when(item.starts_at), datetime):
            estimate = {"status": "needs_time"}
        elif self.config.waze_region:
            estimate = self.departures.get(item.id) if include_estimate else None
            if estimate is None:
                if person is None:
                    status = "needs_person"
                elif not person.position_entity:
                    status = "needs_origin"
                elif not (self.config.destinations.get(destination) or item.location):
                    status = "needs_destination"
                else:
                    status = "pending_estimate"
                estimate = {"status": status}
        elif self.config.simulation_enabled:
            estimate = self.config.simulator.estimate(
                starts_at=when(item.starts_at), person_entity=person.position_entity if person else None,
                origin=origin, destination=destination, buffer_minutes=item.buffer_minutes,
            )
        else:
            estimate = {"status": "travel_disabled"}
        return {**asdict(item), "person_id": person_id, "person_name": self.person_name(person) if person else None,
                "destination_name": self.config.locations.get(destination), "departure": estimate}

    def reminder_items(self):
        return self.items

    def snapshot(self):
        return [self.view(item) for item in sorted(self.items.values(), key=lambda row: row.starts_at)]

    async def _commit(self, items, receipts):
        async def save():
            await self.storage.async_save({"items": [asdict(row) for row in items.values()],
                                           "receipts": [asdict(row) for row in receipts.values()]})
            self.items, self.receipts = items, receipts

        commit = asyncio.create_task(save())
        try:
            await asyncio.shield(commit)
        except asyncio.CancelledError:
            await commit
            raise

    def unclaimed(self, item, targets, now):
        digest = occurrence(item)
        cutoff = now - timedelta(days=2)
        active = {receipt.target for receipt in self.receipts.values()
                  if receipt.occurrence == digest and when(receipt.claimed_at) >= cutoff}
        return [target for target in targets if (item.id, target) not in self.receipts and target not in active]

    async def claim(self, item, target, now):
        """Caller holds lock through dispatch. Persist before the external call."""
        if not self.unclaimed(item, (target,), now):
            return False
        cutoff = now - timedelta(days=2)
        staged = {key: receipt for key, receipt in self.receipts.items()
                  if (receipt.item_id in self.items or when(receipt.claimed_at) >= cutoff
                      or receipt.occurrence == sha256(receipt.item_id.encode()).hexdigest())}
        if len(staged) >= MAX_RECEIPTS:
            raise AgendaError("reminder_receipts_full")
        key = (item.id, target)
        staged[key] = Receipt(item.id, target, occurrence(item), now.replace(microsecond=0).isoformat())
        await self._commit(self.items, staged)
        return True

    async def execute(self, args, *, admin=False):
        if type(args) is not dict:
            raise AgendaError("invalid_fields")
        action = args.get("action")
        payload = {key: value for key, value in args.items() if key != "action"}
        if action in ("list", "catalog"):
            fields(payload, ())
            return {"items": self.snapshot()} if action == "list" else self.catalog(admin=admin)

        async with self.lock:
            staged = dict(self.items)
            if action == "create":
                item = parse_item(uuid4().hex, payload, self.config)
            elif action in ("assign", "unassign", "update", "delete"):
                allowed = {"assign": ("person_id",), "unassign": (), "update": ITEM_FIELDS, "delete": ()}
                keys = ("item_id", *allowed[action])
                fields(payload, keys, keys if action == "assign" else ("item_id",))
                target = identifier(payload["item_id"], ITEM_ID)
                if target not in staged:
                    raise AgendaError("unknown_item")
                if action == "delete":
                    del staged[target]
                    self.departures.pop(target, None)
                    await self._commit(staged, self.receipts)
                    return {"deleted_id": target}
                current = staged[target]
                if action == "update":
                    changes = {key: value for key, value in payload.items() if key != "item_id"}
                    values = {key: getattr(current, key) for key in ITEM_FIELDS}
                    item = parse_item(target, {**values, **changes}, self.config)
                else:
                    person = identifier(payload["person_id"]) if action == "assign" else None
                    item = replace(current, person_id=resolve(self.config.people, self.config.person_id(person)))
            else:
                raise AgendaError("invalid_action")
            duplicate = next((other for other in staged.values()
                              if other.id != item.id and other.person_id == item.person_id
                              and occurrence(other) == occurrence(item)), None)
            if duplicate:
                if action == "create" and item == replace(duplicate, id=item.id):
                    return {"item": self.view(duplicate)}
                raise AgendaError("duplicate_item")
            if item.id not in staged and len(staged) >= MAX_ITEMS:
                raise AgendaError("agenda_full")
            if item == staged.get(item.id):
                return {"item": self.view(item)}
            staged[item.id] = item
            self.departures.pop(item.id, None)
            await self._commit(staged, self.receipts)
            return {"item": self.view(item)}
