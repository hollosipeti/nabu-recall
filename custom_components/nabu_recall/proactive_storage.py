"""Strict task persistence; preserve the existing HA Store v1 file format.

Unlike HA Store.async_save, failed writes propagate to the caller. Only a
missing file means empty storage; unreadable or malformed data is never reset.
"""
import asyncio
import json
import os
import tempfile
from pathlib import Path


class StrictTaskStorage:
    def __init__(self, hass, key):
        self.hass = hass
        self.key = key
        self.path = Path(hass.config.path(".storage", key))

    def _read(self):
        try:
            with self.path.open("r", encoding="utf-8") as file:
                envelope = json.load(file)
        except FileNotFoundError:
            return None
        if (not isinstance(envelope, dict) or envelope.get("version") != 1
                or envelope.get("minor_version", 1) != 1 or envelope.get("key") != self.key
                or not isinstance(envelope.get("data"), dict)
                or not isinstance(envelope["data"].get("tasks"), dict)):
            raise ValueError("Invalid proactive storage envelope")
        return envelope["data"]

    def _write(self, data):
        if not isinstance(data, dict) or not isinstance(data.get("tasks"), dict):
            raise ValueError("Invalid proactive storage payload")
        envelope = {"version": 1, "minor_version": 1, "key": self.key, "data": data}
        # Never replace corrupt/unsupported existing data.
        self._read()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=self.key + ".", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(envelope, file, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
                file.flush()
                os.fsync(file.fileno())
            os.replace(tmp, self.path)
            # Ensure the rename is durable on HA's Linux filesystem.
            directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass

    async def async_load(self):
        return await self.hass.async_add_executor_job(self._read)

    async def async_save(self, data):
        # Keep the registry lock held until a cancelled executor write settles.
        job = asyncio.ensure_future(self.hass.async_add_executor_job(self._write, data))
        cancelled = False
        while not job.done():
            try:
                await asyncio.shield(job)
            except asyncio.CancelledError:
                cancelled = True
        job.result()
        if cancelled:
            raise asyncio.CancelledError
