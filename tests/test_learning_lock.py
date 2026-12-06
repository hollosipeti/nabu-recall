"""Exercise actual worker and explicit management with deterministic contention."""
import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from store import Store
_IMPORT_DB = tempfile.TemporaryDirectory()
os.environ.setdefault("DB_PATH", str(Path(_IMPORT_DB.name) / "import.sqlite3"))
import server

class LearningLockTests(unittest.IsolatedAsyncioTestCase):
    async def test_waiting_manage_runs_between_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "test.sqlite3")
            self.addCleanup(store.db.close)
            for i in range(13):
                store.add_turn(f"A próbadoboz száma {i}.", "Értem.")
            started = asyncio.Event()
            release = asyncio.Event()
            order = []
            class Model:
                async def learn(self, turns, memories):
                    order.append("learn")
                    if len(order) == 1:
                        started.set()
                        await release.wait()
                    else:
                        self.assert_current = any(m["fact"] == "A próbakulcs kék." for m in memories)
                    return []
                async def manage(self, utterance, kind, memories, context):
                    order.append("manage")
                    return [{"action":"add","fact":"A próbakulcs kék."}]
            model = Model()
            async def body():
                return {"utterance":"Jegyezd meg, hogy a próbakulcs kék."}
            with patch.object(server,"store",store), patch.object(server,"ai",model), patch.object(server,"lock",asyncio.Lock()):
                worker = asyncio.create_task(server.process_pending())
                try:
                    await asyncio.wait_for(started.wait(),2)
                    command = asyncio.create_task(server.manage(SimpleNamespace(json=body)))
                    await asyncio.sleep(0)
                    self.assertFalse(command.done())
                    release.set()
                    result = await asyncio.wait_for(command,2)
                    await asyncio.wait_for(worker,2)
                    self.assertEqual(json.loads(result.text)["status"],"confirmed")
                    self.assertEqual(order,["learn","manage","learn"])
                    self.assertTrue(model.assert_current)
                    self.assertEqual(store.pending(),[])
                finally:
                    release.set()
                    await asyncio.gather(worker,return_exceptions=True)

    def test_followup_prompt_uses_actual_newline(self):
        import ast
        path = Path(__file__).resolve().parents[1] / "custom_components/nabu_recall/conversation.py"
        literals = [node.value for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                    if isinstance(node,ast.Constant) and isinstance(node.value,str)
                    and "The memory operation is already complete" in node.value]
        self.assertEqual(len(literals),1)
        self.assertTrue(literals[0].startswith("\nThe memory operation"))
