"""Private atomic file for Agenda items. I/O errors reach the caller."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .model import AgendaError


class AgendaStorage:
    def __init__(self, path, executor, *, fallback=None):
        self.path = Path(path)
        self.executor = executor
        self.fallback = Path(fallback) if fallback is not None else None

    async def async_load(self):
        return await self.executor(self._load)

    async def async_save(self, data):
        await self.executor(self._save, data)

    def _load(self):
        record = self._read(self.path)
        return self._read(self.fallback) if record is None and self.fallback else record

    @staticmethod
    def _read(path):
        if path.is_symlink():
            raise AgendaError("invalid_storage")
        try:
            with path.open(encoding="utf-8") as file:
                record = json.load(file)
        except FileNotFoundError:
            return None
        if not isinstance(record, dict) or record.get("version") != 1 or "data" not in record:
            raise AgendaError("invalid_storage")
        return record["data"]

    def _save(self, data):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.path.is_symlink():
            raise AgendaError("invalid_storage")
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                    prefix=".agenda-", delete=False) as file:
                temporary = Path(file.name)
                json.dump({"version": 1, "data": data}, file, ensure_ascii=False)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
