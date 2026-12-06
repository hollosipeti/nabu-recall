"""Invalid model output must not acknowledge pending journal rows."""
import asyncio
import json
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

class LearningResponseTests(unittest.IsolatedAsyncioTestCase):
    async def test_invalid_shapes_and_valid_empty(self):
        model = AI("synthetic")
        for value in (None, [], {}, {"operations":None}, {"operations":"invalid"}):
            with self.subTest(value=value), patch.object(model,"json_answer",AsyncMock(return_value=value)):
                with self.assertRaises(LearningResponseError):
                    await model.learn([],[])
        with patch.object(model,"json_answer",AsyncMock(return_value={"operations":[]})):
            self.assertEqual(await model.learn([],[]),[])

    async def test_parse_errors_and_http_errors_distinct(self):
        model = AI("synthetic")
        for exc in (json.JSONDecodeError("invalid","",0), KeyError("choices"), IndexError(), TypeError()):
            with self.subTest(exc=type(exc)), patch.object(model,"json_answer",AsyncMock(side_effect=exc)):
                with self.assertRaises(LearningResponseError):
                    await model.learn([],[])
        with patch.object(model,"json_answer",AsyncMock(side_effect=OpenAIRequestError(429,"rate_limit"))):
            with self.assertRaises(OpenAIRequestError):
                await model.learn([],[])

    async def test_pending_preserved_and_successful_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "test.sqlite3")
            try:
                tid = store.add_turn("A próbadoboz piros.", "Értem.")
                model = AI("synthetic")
                answers = AsyncMock(side_effect=[{"operations":None},
                    {"operations":[{"action":"add","fact":"A próbadoboz piros.","source_turn":tid}]}])
                with patch.object(model,"json_answer",answers), patch.object(server,"store",store), patch.object(server,"ai",model), patch.object(server,"lock",asyncio.Lock()):
                    await server.process_pending()
                    self.assertEqual(len(store.pending()),1)
                    self.assertEqual(store.memory_list(),[])
                    self.assertEqual(answers.await_count,1)
                    await server.process_pending()
                    self.assertEqual(store.pending(),[])
                    self.assertEqual(store.memory_list()[0]["source_turn"],tid)
                    self.assertEqual(answers.await_count,2)
                self.assertNotIn("learning_failures",{r[1] for r in store.db.execute("PRAGMA table_info(turns)")})
            finally:
                store.db.close()
