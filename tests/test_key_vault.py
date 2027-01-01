"""Synthetic credential migration, encryption, and backup restoration."""
import aiohttp
from aiohttp import web
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from key_vault import KeyVault


class _Reply:
    status = 200

    def __init__(self, value):
        self.value = value

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def json(self):
        return self.value


class _Session:
    def __init__(self, calls, *_, **__):
        self.calls = calls

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    def post(self, url, json, headers, *, allow_redirects):
        self.calls.append((url, json))
        return _Reply({"result": "ok"})

    def get(self, url, headers, *, allow_redirects):
        return _Reply({"result": "ok", "data": {"options": {"openai_model": "test"}}})


class VaultTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.vault = KeyVault(self.root)
        self.secret = "sk-synthetic-test-only"

    async def test_seal_rotate_and_restore_backup(self):
        self.vault.set(self.secret)
        self.assertEqual(self.vault.get(), self.secret)
        self.assertNotIn(self.secret.encode(), self.vault.path.read_bytes())
        self.assertNotEqual(self.vault.path.read_bytes()[:16], b"SQLite format 3\x00")
        self.assertEqual(self.vault.key_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.vault.path.stat().st_mode & 0o777, 0o600)
        saved = self.root / "backup"
        shutil.copytree(self.vault.folder, saved)
        self.vault.set("sk-synthetic-rotated")
        self.assertEqual(self.vault.get(), "sk-synthetic-rotated")
        restored = self.root / "restored" / "key_vault"
        restored.parent.mkdir()
        shutil.copytree(saved, restored)
        self.assertEqual(KeyVault(restored.parent).get(), self.secret)

    async def test_missing_key_fails_closed(self):
        self.vault.set(self.secret)
        self.vault.key_path.unlink()
        with self.assertRaises(RuntimeError):
            self.vault.get()

    async def test_missing_database_fails_closed(self):
        self.vault.set(self.secret)
        self.vault.path.unlink()
        with self.assertRaises(RuntimeError):
            self.vault.get()

    async def test_empty_database_fails_closed(self):
        self.vault.set(self.secret)
        self.vault.path.write_bytes(b"")
        with self.assertRaises(RuntimeError):
            self.vault.get()

    async def test_legacy_migration_removes_supervisor_option(self):
        options = self.root / "options.json"
        options.write_text(json.dumps({"openai_api_key": self.secret,
                                       "openai_model": "test", "bridge_token": "bridge"}))
        calls = []
        with patch("key_vault.aiohttp.ClientSession", side_effect=lambda *a, **k: _Session(calls)):
            self.assertTrue(await self.vault.migrate_supervisor_option(options, "synthetic-token"))
        self.assertEqual(self.vault.get(), self.secret)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("openai_api_key", calls[0][1]["options"])
        self.assertNotIn(self.secret, json.dumps(calls))
        self.assertNotIn(self.secret, options.read_text())
        self.assertNotIn("openai_api_key", options.read_text())

    async def test_current_installation_starts_without_supervisor_request(self):
        options = self.root / "options.json"
        options.write_text(json.dumps({"openai_model": "synthetic"}))
        self.vault.set(self.secret)
        with patch("key_vault.aiohttp.ClientSession") as session:
            self.assertFalse(await self.vault.migrate_supervisor_option(
                options, "", supervisor_socket=str(self.root / "missing.sock")))
        session.assert_not_called()
        self.assertEqual(self.vault.get(), self.secret)

    async def test_socket_migration_removes_only_legacy_option_without_token(self):
        options = self.root / "options.json"
        retained = {"openai_model": "synthetic", "developer_mode": True}
        options.write_text(json.dumps({**retained, "openai_api_key": self.secret}))
        socket = self.root / "supervisor.sock"
        calls = []
        active = {}

        async def change(request):
            self.assertNotIn("Authorization", request.headers)
            supplied = await request.json()
            calls.append("options")
            active.update(supplied["options"])
            return web.json_response({"result": "ok"})

        async def info(request):
            self.assertNotIn("Authorization", request.headers)
            calls.append("info")
            return web.json_response({"result": "ok", "data": {"options": active}})

        app = web.Application()
        app.router.add_post("/addons/self/options", change)
        app.router.add_get("/addons/self/info", info)
        runner = web.AppRunner(app)
        await runner.setup()
        self.addAsyncCleanup(runner.cleanup)
        await web.UnixSite(runner, str(socket)).start()
        self.assertTrue(await self.vault.migrate_supervisor_option(
            options, "unused-fallback-token", supervisor_socket=str(socket)))
        self.assertEqual(calls, ["options", "info"])
        self.assertEqual(active, retained)
        self.assertEqual(json.loads(options.read_text()), retained)
        self.assertEqual(self.vault.get(), self.secret)

    async def test_broken_socket_does_not_retry_over_tcp(self):
        options = self.root / "options.json"
        options.write_text(json.dumps({"openai_api_key": self.secret}))
        real_session = aiohttp.ClientSession
        with patch("key_vault.aiohttp.ClientSession", wraps=real_session) as session:
            with self.assertRaisesRegex(RuntimeError, "cleanup not verified"):
                await self.vault.migrate_supervisor_option(
                    options, "unused-fallback-token", supervisor_socket=str(self.root / "missing.sock"))
        session.assert_called_once()
        self.assertIsInstance(session.call_args.kwargs["connector"], aiohttp.UnixConnector)
        self.assertEqual(self.vault.get(), self.secret)
        self.assertIn("openai_api_key", json.loads(options.read_text()))

    async def test_failed_cleanup_keeps_sealed_key(self):
        options = self.root / "options.json"
        options.write_text(json.dumps({"openai_api_key": self.secret}))
        with self.assertRaises(RuntimeError):
            await self.vault.migrate_supervisor_option(options, "")
        self.assertEqual(self.vault.get(), self.secret)

    def test_new_supervisor_schema_and_run_script_have_no_key_option(self):
        addon = Path(__file__).parents[1] / "nabu_recall"
        self.assertNotIn("openai_api_key", (addon / "config.yaml").read_text())
        self.assertNotIn("openai_api_key", (addon / "run.sh").read_text())
        self.assertNotIn("OPENAI_API_KEY", (addon / "run.sh").read_text())
