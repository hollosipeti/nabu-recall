"""Private SQLCipher vault for the APP API credential.

Both files are part of the add-on data backup. The database and its raw key are
separate owner-only files; a missing key must never create a new empty vault.
"""
import json
import os
import tempfile
from pathlib import Path

import aiohttp

from encryption import encrypted_connect


class KeyVault:
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.folder = self.data_dir / "key_vault"
        self.path = self.folder / "openai.sqlite3"
        self.key_path = self.path.with_suffix(".key")

    def _connect(self):
        self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.folder.is_symlink():
            raise RuntimeError("Credential vault directory is not trusted")
        os.chmod(self.folder, 0o700)
        if self.path.is_symlink() or self.key_path.is_symlink():
            raise RuntimeError("Credential vault file is not trusted")
        if self.path.exists() and not self.key_path.exists():
            raise RuntimeError("Credential vault key is missing")
        if self.key_path.exists() and not self.path.exists():
            raise RuntimeError("Credential vault database is missing")
        if self.path.exists() and self.path.stat().st_size == 0:
            raise RuntimeError("Credential vault database is empty")
        db = encrypted_connect(self.path)
        os.chmod(self.path, 0o600)
        os.chmod(self.key_path, 0o600)
        db.execute("CREATE TABLE IF NOT EXISTS credential (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)")
        return db

    def get(self):
        db = self._connect()
        try:
            row = db.execute("SELECT value FROM credential WHERE id=1").fetchone()
            return row[0] if row else None
        finally:
            db.close()

    def set(self, value):
        if not isinstance(value, str) or not 1 <= len(value) <= 4096 or "\x00" in value:
            raise ValueError("Invalid credential length")
        db = self._connect()
        try:
            with db:
                db.execute("INSERT INTO credential(id,value) VALUES(1,?) "
                           "ON CONFLICT(id) DO UPDATE SET value=excluded.value", (value,))
        finally:
            db.close()

    async def migrate_supervisor_option(self, options_path, supervisor_token):
        """Seal legacy value, then request removal from Supervisor's source of truth.

        Fail closed if removal cannot be confirmed. Never log response bodies.
        """
        if Path(options_path).is_symlink():
            raise RuntimeError("Supervisor options file is not trusted")
        options = json.loads(Path(options_path).read_text(encoding="utf-8"))
        legacy = options.get("openai_api_key")
        if not legacy:
            return False
        if not isinstance(legacy, str):
            raise RuntimeError("Legacy credential has invalid type")
        existing = self.get()
        if existing is None:
            self.set(legacy)
        elif existing != legacy:
            raise RuntimeError("Legacy credential differs from sealed credential")
        if not supervisor_token:
            raise RuntimeError("Supervisor access required to remove legacy credential")
        safe = {name: value for name, value in options.items() if name != "openai_api_key"}
        headers = {"Authorization": "Bearer " + supervisor_token}
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post("http://supervisor/addons/self/options",
                                    json={"options": safe}, headers=headers) as response:
                if response.status != 200 or (await response.json()).get("result") != "ok":
                    raise RuntimeError("Supervisor credential cleanup failed")
            async with session.get("http://supervisor/addons/self/info", headers=headers) as response:
                if response.status != 200:
                    raise RuntimeError("Supervisor credential cleanup not verified")
                body = await response.json()
                if body.get("result") != "ok" or "openai_api_key" in body.get("data", {}).get("options", {}):
                    raise RuntimeError("Supervisor still holds legacy credential")
        # Supervisor owns this file, but the current container can retain a
        # stale copy until restart. Replace it only after Supervisor confirms.
        fd, temporary = tempfile.mkstemp(prefix=".options-clean-", dir=str(Path(options_path).parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                json.dump(safe, file)
                file.flush()
                os.fsync(file.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, options_path)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return True
