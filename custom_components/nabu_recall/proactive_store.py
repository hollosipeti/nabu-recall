"""Opt-in proactive task registry. No listeners, AI calls or delivery."""
import asyncio
import re
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from .proactive_people import normalize_recipient
from .proactive_travel import normalize_travel_trigger
from .proactive_reply import MAX_SNOOZES, MAX_MINUTES
from copy import deepcopy

MAX_TASKS = 500


def normalize_trigger(trigger):
    if not isinstance(trigger, dict):
        raise ValueError("Invalid trigger")
    kind = trigger.get("type")
    if kind == "travel":
        return normalize_travel_trigger(trigger)
    if kind == "time" and set(trigger) == {"type", "at"}:
        if not isinstance(trigger["at"], str):
            raise ValueError("Invalid timestamp")
        at = datetime.fromisoformat(trigger["at"])
        if at.tzinfo is None or at.utcoffset() is None:
            raise ValueError("Timestamp must include timezone")
        return {"type": kind, "at": at.astimezone(timezone.utc).isoformat()}
    if kind == "state" and set(trigger) == {"type", "entity_id", "to"}:
        entity = trigger["entity_id"]
        target = trigger["to"]
        if not isinstance(entity, str) or not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", entity):
            raise ValueError("Invalid entity")
        if entity.startswith("calendar.") or not isinstance(target, str) or not 0 < len(target) <= 128:
            raise ValueError("Invalid state trigger")
        return dict(trigger)
    raise ValueError("Unsupported trigger")


class TaskRegistry:
    """Serialize writes; acknowledge only after storage succeeds."""

    def __init__(self, storage, enabled=False, on_change=None):
        self._storage = storage
        self._enabled = enabled
        self._lock = asyncio.Lock()
        self._on_change = on_change

    async def _load(self):
        data = await self._storage.async_load()
        if data is None:
            return {}
        if not isinstance(data, dict) or not isinstance(data.get("tasks"), dict):
            raise ValueError("Invalid proactive storage")
        return data["tasks"]

    def _require_enabled(self):
        if not (self._enabled() if callable(self._enabled) else self._enabled):
            raise RuntimeError("Proactive tasks disabled")

    async def list_tasks(self):
        self._require_enabled()
        async with self._lock:
            tasks = await self._load()
            return deepcopy(list(tasks.values()))

    async def create(self, message, trigger, recipient=None, allow_shared_voice=False, deliver_enabled=False, start_conversation=False):
        self._require_enabled()
        if not isinstance(message, str) or not 0 < len(message.strip()) <= 500:
            raise ValueError("Invalid reminder message")
        trigger = normalize_trigger(trigger)
        recipient = normalize_recipient(recipient)
        if trigger["type"] == "travel" and (recipient is None or recipient == "household"):
            raise ValueError("Travel task requires an individual recipient")
        if any(type(v) is not bool for v in (allow_shared_voice, deliver_enabled, start_conversation)):
            raise ValueError("Invalid delivery permissions")
        if deliver_enabled and recipient in (None, "household"):
            raise ValueError("Delivery requires an individual recipient")
        if start_conversation and not (deliver_enabled and allow_shared_voice):
            raise ValueError("Conversation requires explicit delivery and voice permission")
        async with self._lock:
            tasks = dict(await self._load())
            if len(tasks) >= MAX_TASKS:
                raise ValueError("Task limit reached")
            task_id = uuid4().hex
            while task_id in tasks:
                task_id = uuid4().hex
            task = {"id": task_id, "message": message.strip(), "trigger": trigger,
                    "recipient": recipient, "allow_shared_voice": allow_shared_voice,
                    "deliver_enabled": deliver_enabled, "start_conversation": start_conversation,
                    "status": "pending", "created_at": datetime.now(timezone.utc).isoformat()}
            tasks[task_id] = task
            await self._storage.async_save({"tasks": tasks})
            if self._on_change is not None:
                self._on_change()
            return task_id

    async def update(self, task_id, message, trigger):
        self._require_enabled()
        if not isinstance(message, str) or not 0 < len(message.strip()) <= 500:
            raise ValueError("Invalid reminder message")
        trigger = normalize_trigger(trigger)
        async with self._lock:
            tasks = dict(await self._load())
            if task_id not in tasks or tasks[task_id]["status"] != "pending":
                raise KeyError(task_id)
            if trigger["type"] == "travel" and tasks[task_id].get("recipient") in (None, "household"):
                raise ValueError("Travel task requires an individual recipient")
            tasks[task_id] = dict(tasks[task_id], message=message.strip(), trigger=trigger)
            await self._storage.async_save({"tasks": tasks})
            if self._on_change is not None:
                self._on_change()

    async def delete(self, task_id):
        self._require_enabled()
        async with self._lock:
            tasks = dict(await self._load())
            if task_id not in tasks or tasks[task_id]["status"] == "delivering":
                raise KeyError(task_id)
            del tasks[task_id]
            await self._storage.async_save({"tasks": tasks})
            if self._on_change is not None:
                self._on_change()

    async def mark_triggered(self, task_id, expected_trigger, status="triggered", plan=None):
        """Persist dry-run outcome once; never deliver external notifications."""
        async with self._lock:
            self._require_enabled()
            tasks = dict(await self._load())
            task = tasks.get(task_id)
            if task is None or task["status"] != "pending" or task["trigger"] != expected_trigger:
                return False
            if status not in ("triggered", "expired", "needs_review"):
                raise ValueError("Invalid outcome")
            tasks[task_id] = dict(task, status=status,
                                  resolved_at=datetime.now(timezone.utc).isoformat())
            if plan is not None:
                tasks[task_id]["travel_plan"] = dict(plan)
            await self._storage.async_save({"tasks": tasks})
            if self._on_change is not None:
                self._on_change()
            return True


    async def claim_delivery(self, task_id):
        """Persist claim before dispatch. Never replay a claim after restart."""
        async with self._lock:
            self._require_enabled()
            tasks = dict(await self._load())
            task = tasks.get(task_id)
            if task is None or task["status"] != "triggered" or task.get("deliver_enabled") is not True:
                return None
            task = dict(task, status="delivering", delivery_started_at=datetime.now(timezone.utc).isoformat())
            tasks[task_id] = task
            await self._storage.async_save({"tasks": tasks})
            if self._on_change is not None:
                self._on_change()
            return deepcopy(task)

    async def finish_delivery(self, task_id, status):
        if status not in ("submitted", "delivery_unknown", "delivery_blocked"):
            raise ValueError("Invalid delivery outcome")
        async with self._lock:
            tasks = dict(await self._load())
            task = tasks.get(task_id)
            if task is None or task["status"] != "delivering":
                return False
            tasks[task_id] = dict(task, status=status, delivery_finished_at=datetime.now(timezone.utc).isoformat())
            await self._storage.async_save({"tasks": tasks})
            if self._on_change is not None:
                self._on_change()
            return True

    async def respond(self, task_id, expected_delivery, operation, minutes=None):
        """Apply one direct satellite answer to precisely the current dispatch."""
        if operation not in ("acknowledge", "snooze"):
            raise ValueError("Invalid response")
        if operation == "snooze" and (type(minutes) is not int or not 1 <= minutes <= MAX_MINUTES):
            raise ValueError("Invalid snooze duration")
        async with self._lock:
            self._require_enabled()
            tasks = dict(await self._load())
            task = tasks.get(task_id)
            if (not task or task["status"] != "delivering"
                    or task.get("start_conversation") is not True
                    or task.get("deliver_enabled") is not True
                    or not expected_delivery or task.get("delivery_started_at") != expected_delivery):
                return False
            now = datetime.now(timezone.utc)
            updated = dict(task)
            if operation == "acknowledge":
                updated.update(status="acknowledged", acknowledged_at=now.isoformat(),
                               delivery_finished_at=now.isoformat())
            else:
                if task["trigger"]["type"] == "travel" or task.get("snooze_count", 0) >= MAX_SNOOZES:
                    return False
                updated.setdefault("original_trigger", deepcopy(task["trigger"]))
                updated.update(status="pending", trigger={"type": "time", "at": (now + timedelta(minutes=minutes)).isoformat()},
                               snooze_count=task.get("snooze_count", 0) + 1,
                               last_snoozed_at=now.isoformat())
                for key in ("delivery_started_at", "delivery_finished_at", "resolved_at", "travel_plan"):
                    updated.pop(key, None)
            tasks[task_id] = updated
            await self._storage.async_save({"tasks": tasks})
            if self._on_change is not None:
                self._on_change()
            return True

    async def recover_interrupted_delivery(self):
        """An interrupted dispatch is ambiguous, not safe to retry."""
        async with self._lock:
            tasks = dict(await self._load())
            changed = False
            for key, task in list(tasks.items()):
                if task["status"] == "delivering":
                    tasks[key] = dict(task, status="delivery_unknown")
                    changed = True
            if changed:
                await self._storage.async_save({"tasks": tasks})
