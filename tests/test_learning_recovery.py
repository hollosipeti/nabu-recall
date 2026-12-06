"""Real encrypted journal, deterministic malformed learning results."""
import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock
from store import Store
from ai import AI, LearningResponseError, OpenAIRequestError
_IMPORT_DB = tempfile.TemporaryDirectory()
os.environ.setdefault("DB_PATH", str(Path(_IMPORT_DB.name) / "import.sqlite3"))
import server

class LearningRecoveryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "test.sqlite3")
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(lambda: self.store.db.close())
        self.bad = self.store.add_turn("A próbadoboz piros.", "Értem.")
        self.good = self.store.add_turn("A próbakulcs kék.", "Értem.")

    async def test_invalid_operation_list_is_not_success(self):
        model = AI("synthetic")
        with patch.object(model,"json_answer",AsyncMock(return_value={"operations":None})):
            with self.assertRaises(LearningResponseError):
                await model.learn([],[])
        with patch.object(model,"json_answer",AsyncMock(return_value={"operations":[]})):
            self.assertEqual(await model.learn([],[]),[])

    async def test_bad_record_deferred_good_record_learned(self):
        bad = self.bad
        good = self.good
        class Model:
            async def learn(self, turns, memories):
                if any(t["id"] == bad for t in turns):
                    raise LearningResponseError("synthetic")
                return [{"action":"add","fact":"A próbakulcs kék.","source_turn":good}]
        with patch.object(server,"store",self.store), patch.object(server,"ai",Model()), patch.object(server,"lock",asyncio.Lock()):
            for n in range(3):
                await server.process_pending()
                self.assertEqual(self.store.learning_failures(bad),n+1)
        self.assertEqual(self.store.pending(),[])
        self.assertEqual(self.store.deferred_learning_count(),1)
        self.assertEqual(self.store.db.execute("SELECT processed FROM turns WHERE id=?", (bad,)).fetchone()[0],0)
        self.assertEqual(self.store.memory_list()[0]["source_turn"],good)
        self.store.db.close()
        self.store = Store(Path(self.tmp.name) / "test.sqlite3")
        self.assertEqual(self.store.deferred_learning_count(),1)

    async def test_http_failure_preserves_all_pending(self):
        class Model:
            async def learn(self, turns, memories):
                raise OpenAIRequestError(429,"rate_limit")
        with patch.object(server,"store",self.store), patch.object(server,"ai",Model()), patch.object(server,"lock",asyncio.Lock()):
            await server.process_pending()
        self.assertEqual(len(self.store.pending()),2)
        self.assertEqual(self.store.learning_failures(self.bad),0)
