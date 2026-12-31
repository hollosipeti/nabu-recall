"""Exercise the packaged combined lookup and its exact reference switch."""
import json
from pathlib import Path
from contextlib import closing
from uuid import uuid4
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from store import Store
from recall_search import ProjectionIndex, combined_recall
from test_memory_recall_http import server


class CombinedRecallTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "recall.db"
        self.store = Store(self.path)
        self.addCleanup(self.store.db.close)
        self.store.enable_fact_memory()
        self.index = ProjectionIndex(self.store.db)
        self.references = []

    def create(self, owner, label, value, property_name="hely"):
        bridge = self.store.fact_bridge
        snapshot, _, links = bridge.candidates([])
        return bridge.commit([{"op": "create", "owner": owner, "label": label,
                               "facts": [{"property": property_name, "value": value}]}],
                             snapshot, links, lambda: None, (uuid4().hex, b"synthetic", 0, "test", "ok"))

    async def reference(self, **payload):
        self.references.append(payload)
        return {"context": "Previous conversation (1): USER: retired\nFact: Ora: doboz — hely: kamra"}

    async def test_toggle_dispatch_and_rebuild_from_same_store(self):
        self.create("Ora", "doboz", "kamra")
        self.assertTrue(self.index.refresh())
        with closing(Store(self.path).db) as reopened:
            self.assertIn("kamra", ProjectionIndex(reopened).lookup("Hol van Ora doboza?", [])["fact"])
        request = SimpleNamespace(json=self.request)
        with patch.multiple(server, ai=object(), store=self.store, recall_index=self.index), \
             patch.object(server, "reference_recall", return_value={"context": "reference"}):
            with patch.object(server, "RECALL_SEARCH_MODE", "reference"):
                self.assertEqual(json.loads((await server.recall(request)).text)["context"], "reference")
            with patch.object(server, "RECALL_SEARCH_MODE", "combined"):
                self.assertIn("kamra", json.loads((await server.recall(request)).text)["context"])

    async def request(self):
        return {"query": "Hol van Ora doboza?", "on_demand": True}

    async def test_fallback_reuses_candidate_list_and_excludes_journal(self):
        self.create("Ora", "doboz", "kamra")

        async def reject(*_, **_options):
            return {"memory_ids": [-1], "turn_ids": [], "uncertain": False}

        result = await combined_recall(self.store, SimpleNamespace(json_answer=reject), self.index,
                                       "Hol találom Ora dobozát?", [], self.reference)
        self.assertEqual(len(self.references), 1)
        self.assertEqual(len(self.references[0]["memories"]), 1)
        self.assertFalse(self.references[0]["terms"].historical)
        self.assertEqual(result["context"], "Fact: Ora: doboz — hely: kamra")

    async def test_ambiguity_and_mixed_question(self):
        self.create("Ora", "doboz", "piros", "szín")
        self.create("Alma", "doboz", "kék", "szín")
        result = await combined_recall(self.store, object(), self.index,
                                       "Milyen színű a doboz?", [], self.reference)
        self.assertEqual(result, {"context": "RECALL SUBJECT AMBIGUOUS."})
        result = await combined_recall(self.store, object(), self.index,
                                       "Milyen színű Ora doboza, és mikor jegyeztem fel?", [], self.reference)
        self.assertIsNone(result)

    async def test_empty_shortlist_reuses_terms_without_calling_selector(self):
        ai = SimpleNamespace(json_answer=AsyncMock(side_effect=AssertionError("empty shortlist")))
        with patch("recall_search.plan", return_value=("semantic", ["próbatárgy"])):
            result = await combined_recall(self.store, ai, self.index, "Hol a próbatárgy?", [], self.reference)
        ai.json_answer.assert_not_awaited()
        self.assertEqual(len(self.references), 1)
        self.assertEqual(self.references[0]["terms"], ["próbatárgy"])
        self.assertEqual(result["context"], "")
