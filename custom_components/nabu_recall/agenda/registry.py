"""Agenda owns only its separate HA storage. No calendar or memory adapter."""
import asyncio
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from uuid import uuid4

from .model import (
    AgendaError, ITEM_ID, collection, fields, identifier, number, resolve, text, when,
)

MAX_ITEMS = 500
ITEM_FIELDS = ("title", "starts_at", "person_id", "location", "origin_id", "destination_id", "buffer_minutes")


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


def parse_item(item_id, data, config=None):
    fields(data, ITEM_FIELDS, ("title", "starts_at"))
    values = {}
    for name in ("person_id", "origin_id", "destination_id"):
        value = data.get(name)
        if value is not None:
            identifier(value)
            if config:
                resolve(config.people if name == "person_id" else config.locations, value)
        values[name] = value
    label = data.get("location")
    starts_at = when(data["starts_at"])
    if isinstance(starts_at, datetime):
        starts_at = starts_at.astimezone(timezone.utc)
    return Item(identifier(item_id, ITEM_ID), text(data["title"]), starts_at.isoformat(),
                location=text(label) if label is not None else None,
                buffer_minutes=number(data.get("buffer_minutes", 0), 0, 1440), **values)


class Registry:
    def __init__(self, config, storage):
        self.config = config
        self.storage = storage
        self.lock = asyncio.Lock()
        self.items = {}

    async def load(self):
        raw = await self.storage.async_load()
        if raw is None:
            return
        items = fields(raw, ("items",), ("items",))["items"]
        parsed = {}
        for data in collection(items, MAX_ITEMS, list):
            fields(data, ("id", *ITEM_FIELDS), ("id",))
            item = parse_item(data["id"], {k: v for k, v in data.items() if k != "id"})
            if item.id in parsed:
                raise AgendaError("duplicate_item")
            parsed[item.id] = item
        self.items = parsed

    def catalog(self, *, admin=False):
        people = {key: asdict(value) if admin else {"name": value.name}
                  for key, value in self.config.people.items()}
        return {"people": people, "locations": self.config.locations}

    def view(self, item):
        person = self.config.people.get(item.person_id)
        destination = item.destination_id if item.destination_id in self.config.locations else None
        origin = item.origin_id if item.origin_id in self.config.locations else None
        estimate = self.config.simulator.estimate(
            starts_at=when(item.starts_at), person_entity=person.person_entity if person else None,
            origin=origin, destination=destination, buffer_minutes=item.buffer_minutes,
        )
        return {**asdict(item), "person_name": person.name if person else None,
                "destination_name": self.config.locations.get(destination), "departure": estimate}

    def snapshot(self):
        return [self.view(item) for item in sorted(self.items.values(), key=lambda row: row.starts_at)]

    async def _commit(self, staged):
        await self.storage.async_save({"items": [asdict(row) for row in staged.values()]})
        self.items = staged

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
                if len(staged) >= MAX_ITEMS:
                    raise AgendaError("agenda_full")
                item = parse_item(uuid4().hex, payload, self.config)
            elif action in ("assign", "unassign"):
                keys = ("item_id", "person_id") if action == "assign" else ("item_id",)
                fields(payload, keys, keys)
                target = identifier(payload["item_id"], ITEM_ID)
                if target not in staged:
                    raise AgendaError("unknown_item")
                person = identifier(payload["person_id"]) if action == "assign" else None
                item = replace(staged[target], person_id=resolve(self.config.people, person))
            else:
                raise AgendaError("invalid_action")
            staged[item.id] = item
            commit = asyncio.create_task(self._commit(staged))
            try:
                await asyncio.shield(commit)
            except asyncio.CancelledError:
                # The atomic rename may already have started. Keep memory and
                # disk in sync before releasing the mutation lock.
                await commit
                raise
            return {"item": self.view(item)}
