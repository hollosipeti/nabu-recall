"""Opt-in proactive task registry. No listeners, AI calls or delivery."""
import asyncio
import hashlib
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo
from .proactive_people import normalize_recipient
from .proactive_context import normalize_briefing
from .proactive_travel import normalize_travel_trigger
from .proactive_reply import MAX_SNOOZES, MAX_MINUTES
from .proactive_retention import DEFAULT_DAYS, validate_days
from copy import deepcopy

MAX_TASKS = 500
_LOGGER = logging.getLogger(__name__)


def task_revision(task):
    return hashlib.sha256(json.dumps(task, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def local_time_to_iso(value, time_zone):
    """Reject nonexistent or ambiguous DST wall times instead of guessing."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
        raise ValueError("Invalid local time")
    naive = datetime.fromisoformat(value)
    tz = ZoneInfo(time_zone)
    candidates = set()
    for fold in (0, 1):
        instant = naive.replace(tzinfo=tz, fold=fold).astimezone(timezone.utc)
        if instant.astimezone(tz).replace(tzinfo=None) == naive:
            candidates.add(instant)
    if len(candidates) != 1:
        raise ValueError("Ambiguous or nonexistent local time")
    return candidates.pop().isoformat()


TERMINAL = frozenset({'submitted', 'acknowledged', 'expired', 'needs_review', 'delivery_unknown', 'delivery_blocked', 'cancelled'})


def is_history(task):
    return task["status"] in TERMINAL or (task["status"] == "triggered" and task.get("deliver_enabled") is not True)


def closed_at(task):
    """Use only the timestamps of actual resolution, never creation or due date."""
    values = []
    for key in ("resolved_at", "delivery_finished_at", "acknowledged_at"):
        raw = task.get(key)
        if raw is not None:
            try:
                at = datetime.fromisoformat(raw)
                if at.tzinfo is None or at.utcoffset() is None:
                    return None
                values.append(at)
            except (ValueError, TypeError):
                return None
    return max(values) if values else None


def prune_history(tasks, days, now):
    if not validate_days(days):
        return 0
    cutoff = now - timedelta(days=days)
    expired = [key for key, task in tasks.items() if is_history(task)
               and (at := closed_at(task)) is not None and at <= cutoff]
    for key in expired:
        del tasks[key]
    return len(expired)


def normalize_trigger(trigger):
    if not isinstance(trigger, dict):
        raise ValueError("Invalid trigger")
    kind = trigger.get("type")
    if "briefing" in trigger:
        if kind not in ("time", "state"):
            raise ValueError("Aktuális tájékoztatás csak idő- vagy állapotjelzésnél használható.")
        base = normalize_trigger({k: v for k, v in trigger.items() if k != "briefing"})
        return dict(base, briefing=normalize_briefing(trigger["briefing"]))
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

    def __init__(self, storage, enabled=False, on_change=None, history_days=None):
        self._storage = storage
        self._enabled = enabled
        self._lock = asyncio.Lock()
        self._on_change = on_change
        self._history_days = history_days or (lambda: DEFAULT_DAYS)

    async def _load(self):
        data = await self._storage.async_load()
        if data is None:
            return {}
        if not isinstance(data, dict) or not isinstance(data.get("tasks"), dict):
            raise ValueError("Invalid proactive storage")
        return data["tasks"]

    async def _save(self, tasks):
        await self._storage.async_save({"tasks": tasks})
        if self._on_change is not None:
            try:
                self._on_change()
            except Exception:
                _LOGGER.warning("Nabu Recall task saved; refresh callback failed", exc_info=True)

    def _require_enabled(self):
        if not (self._enabled() if callable(self._enabled) else self._enabled):
            raise RuntimeError("Proactive tasks disabled")

    async def list_tasks(self):
        self._require_enabled()
        async with self._lock:
            tasks = await self._load()
            return deepcopy(list(tasks.values()))

    async def purge_history(self, days=None, now=None):
        """One atomic write under the same lock as creation and delivery."""
        async with self._lock:
            tasks = dict(await self._load())
            count = prune_history(tasks, self._history_days() if days is None else days,
                                  now if now is not None else datetime.now(timezone.utc))
            if count:
                await self._save(tasks)
                _LOGGER.info("Nabu Recall removed %s expired history records", count)
            return count

    async def admin_page(self, status="all", offset=0, time_zone="UTC"):
        """Read even when disabled; bounded response over the local APP channel."""
        if not isinstance(status, str) or status not in {"all", "active", "history", "pending", "delivering", "triggered", *TERMINAL}:
            raise ValueError("Invalid status")
        if type(offset) is not int or not 0 <= offset < MAX_TASKS or offset % 10:
            raise ValueError("Invalid offset")
        async with self._lock:
            tasks = await self._load()
            ordered = sorted((t for t in tasks.values() if status == "all"
                              or (status == "active" and not is_history(t))
                              or (status == "history" and is_history(t))
                              or t["status"] == status),
                             key=lambda t: ((closed_at(t).isoformat() if status == "history" and closed_at(t) else t["created_at"]), t["id"]), reverse=True)
            page = []
            tz = ZoneInfo(time_zone)
            for task in ordered[offset:offset+10]:
                row = {key: deepcopy(task[key]) for key in ("id", "message", "recipient", "trigger", "status",
                       "created_at", "deliver_enabled", "allow_shared_voice", "start_conversation", "phone_and_primary",
                       "snooze_count", "last_snoozed_at", "acknowledged_at", "delivery_finished_at", "resolved_at", "travel_plan", "delivery_report") if key in task}
                row["revision"] = task_revision(task)
                ended = closed_at(task) if is_history(task) else None
                if ended:
                    row["closed_local"] = ended.astimezone(tz).strftime("%Y.%m.%d. %H:%M:%S %z")
                timestamp = task["trigger"].get("at") or task["trigger"].get("arrival_at")
                if timestamp:
                    row["local_time"] = datetime.fromisoformat(timestamp).astimezone(tz).strftime("%Y.%m.%d. %H:%M %z")
                page.append(row)
            return {"tasks": page, "total": len(ordered), "offset": offset, "status": status, "limit": 10, "time_zone": time_zone}

    async def admin_change(self, task_id, expected_revision, operation, message=None, at=None, *, precondition=None):
        """Revision check and mutation occur inside the same registry lock."""
        if operation not in ("edit", "cancel", "delete", "acknowledge"):
            raise ValueError("Invalid operation")
        async with self._lock:
            tasks = dict(await self._load())
            task = tasks.get(task_id)
            if task is None or task_revision(task) != expected_revision:
                raise RuntimeError("Task changed; reload")
            status = task["status"]
            now = datetime.now(timezone.utc)
            if operation == "edit":
                self._require_enabled()
                if status != "pending" or not isinstance(message, str) or not 0 < len(message.strip()) <= 500:
                    raise ValueError("Only pending tasks can be edited")
                updated = dict(task, message=message.strip())
                if at is not None:
                    if task["trigger"]["type"] != "time":
                        raise ValueError("Only fixed-time reminders can be rescheduled here")
                    trigger = normalize_trigger(dict(task["trigger"], at=at))
                    if datetime.fromisoformat(trigger["at"]) <= now:
                        raise ValueError("Future time required")
                    updated["trigger"] = trigger
                tasks[task_id] = updated
            elif operation == "cancel":
                if status not in ("pending", "triggered"):
                    raise ValueError("Only waiting tasks can be cancelled")
                tasks[task_id] = dict(task, status="cancelled", resolved_at=now.isoformat())
            elif operation == "acknowledge":
                if status != "submitted":
                    raise ValueError("Only submitted reminders can be acknowledged")
                tasks[task_id] = dict(task, status="acknowledged", acknowledged_at=now.isoformat())
            else:
                if not is_history(task):
                    raise ValueError("Cancel waiting tasks first; active delivery cannot be deleted")
                del tasks[task_id]
            # Voice-confirmed mutations must still be authorized after the
            # storage await; administrative actions keep their own policy.
            if precondition is not None:
                precondition()
            await self._save(tasks)
            return {"id": task_id, "status": tasks[task_id]["status"] if task_id in tasks else "deleted"}

    async def create(self, message, trigger, recipient=None, allow_shared_voice=False, deliver_enabled=False, start_conversation=False, phone_and_primary=False, *, precondition=None):
        self._require_enabled()
        if not isinstance(message, str) or not 0 < len(message.strip()) <= 500:
            raise ValueError("Invalid reminder message")
        trigger = normalize_trigger(trigger)
        recipient = normalize_recipient(recipient)
        if "briefing" in trigger and start_conversation:
            raise ValueError("Az aktuális tájékoztatás egyirányú jelzés.")
        if trigger["type"] == "travel" and (recipient is None or recipient == "household"):
            raise ValueError("Travel task requires an individual recipient")
        if any(type(v) is not bool for v in (allow_shared_voice, deliver_enabled, start_conversation, phone_and_primary)):
            raise ValueError("Invalid delivery permissions")
        if deliver_enabled and recipient in (None, "household"):
            raise ValueError("Delivery requires an individual recipient")
        if phone_and_primary and not (deliver_enabled and allow_shared_voice and not start_conversation):
            raise ValueError("Invalid combined delivery permissions")
        if start_conversation and not (deliver_enabled and allow_shared_voice):
            raise ValueError("Conversation requires explicit delivery and voice permission")
        async with self._lock:
            tasks = dict(await self._load())
            if len(tasks) >= MAX_TASKS:
                prune_history(tasks, self._history_days(), datetime.now(timezone.utc))
            if len(tasks) >= MAX_TASKS:
                raise ValueError("Task limit reached")
            task_id = uuid4().hex
            while task_id in tasks:
                task_id = uuid4().hex
            task = {"id": task_id, "message": message.strip(), "trigger": trigger,
                    "recipient": recipient, "allow_shared_voice": allow_shared_voice,
                    "deliver_enabled": deliver_enabled, "start_conversation": start_conversation,
                    "status": "pending", "created_at": datetime.now(timezone.utc).isoformat()}
            if phone_and_primary:
                task["phone_and_primary"] = True
            tasks[task_id] = task
            self._require_enabled()
            if precondition is not None:
                precondition()
            await self._save(tasks)
            return task_id

    async def update(self, task_id, message, trigger, expected_revision=None):
        self._require_enabled()
        if not isinstance(message, str) or not 0 < len(message.strip()) <= 500:
            raise ValueError("Invalid reminder message")
        trigger = normalize_trigger(trigger)
        async with self._lock:
            tasks = dict(await self._load())
            if task_id not in tasks or tasks[task_id]["status"] != "pending":
                raise KeyError(task_id)
            if expected_revision is not None and (tasks[task_id].get("deliver_enabled") or task_revision(tasks[task_id]) != expected_revision):
                raise RuntimeError("Task changed; reload")
            if trigger["type"] == "travel" and tasks[task_id].get("recipient") in (None, "household"):
                raise ValueError("Travel task requires an individual recipient")
            if "briefing" in tasks[task_id]["trigger"]:
                raise ValueError("Az aktuális tájékoztatás forrása nem módosítható hanggal; hozd létre újra.")
            tasks[task_id] = dict(tasks[task_id], message=message.strip(), trigger=trigger)
            await self._save(tasks)

    async def delete(self, task_id, expected_revision=None):
        self._require_enabled()
        async with self._lock:
            tasks = dict(await self._load())
            if task_id not in tasks or tasks[task_id]["status"] == "delivering":
                raise KeyError(task_id)
            if expected_revision is not None and (tasks[task_id].get("deliver_enabled") or task_revision(tasks[task_id]) != expected_revision):
                raise RuntimeError("Task changed; reload")
            del tasks[task_id]
            await self._save(tasks)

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
            await self._save(tasks)
            return True


    async def block_unclaimed(self, task_id):
        """Close a live trigger when delivery has been disabled before its claim."""
        async with self._lock:
            tasks = dict(await self._load())
            task = tasks.get(task_id)
            if task is None or task["status"] != "triggered" or task.get("deliver_enabled") is not True:
                return False
            tasks[task_id] = dict(task, status="delivery_blocked",
                                  delivery_finished_at=datetime.now(timezone.utc).isoformat())
            await self._save(tasks)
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
            await self._save(tasks)
            return deepcopy(task)

    async def finish_delivery(self, task_id, status, report=None, expected_delivery=None):
        if status not in ("submitted", "delivery_unknown", "delivery_blocked"):
            raise ValueError("Invalid delivery outcome")
        async with self._lock:
            tasks = dict(await self._load())
            task = tasks.get(task_id)
            if task is None:
                return False
            if not expected_delivery or task.get("delivery_started_at") != expected_delivery:
                return False
            if task["status"] == "acknowledged" and report is not None:
                tasks[task_id] = dict(task, delivery_report=deepcopy(report))
            elif task["status"] == "delivering":
                tasks[task_id] = dict(task, status=status, delivery_finished_at=datetime.now(timezone.utc).isoformat())
                if report is not None:
                    tasks[task_id]["delivery_report"] = deepcopy(report)
            else:
                return False
            await self._save(tasks)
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
                updated.pop("delivery_report", None)
            tasks[task_id] = updated
            await self._save(tasks)
            return True

    async def recover_interrupted_delivery(self):
        """An interrupted dispatch is ambiguous, not safe to retry."""
        async with self._lock:
            tasks = dict(await self._load())
            changed = False
            for key, task in list(tasks.items()):
                if task["status"] == "delivering":
                    tasks[key] = dict(task, status="delivery_unknown", delivery_finished_at=datetime.now(timezone.utc).isoformat())
                    changed = True
                elif task["status"] == "triggered" and task.get("deliver_enabled") is True:
                    tasks[key] = dict(task, status="delivery_blocked", delivery_finished_at=datetime.now(timezone.utc).isoformat())
                    changed = True
            if changed:
                await self._save(tasks)
