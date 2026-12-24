"""SQLCipher upgrade and HA bridge regressions for independently stored facts."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from ai import AI
from fact_bridge import FactBridge
from store import Store

_IMPORT = tempfile.TemporaryDirectory()
with patch.dict(os.environ, DB_PATH=str(Path(_IMPORT.name)/"import.db")):
    import server


class FactBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "recall.sqlite3"
        self.store = Store(self.path)
        self.model = AI("synthetic")
        self.enterContext(patch.multiple(server, store=self.store, ai=self.model,
                                         lock=asyncio.Lock(), learning_lock=asyncio.Lock()))
        self.addCleanup(lambda: self.store.db.close())

    def archive_state(self):
        return {table: [tuple(r) for r in self.store.db.execute(f"SELECT * FROM {table}")]
                for table in ("memories", "turns", "journal_archive",
                              "maintenance_history", "historical_only", "edit_receipts")}

    async def request(self, text, action, conversation_id="", operation_id=None):
        data = {"utterance": text, "intent": {"action": action},
                "conversation_id": conversation_id}
        if operation_id:
            data["operation_id"] = operation_id
        req = AsyncMock()
        req.json.return_value = data
        return json.loads((await server.manage(req)).text)

    async def test_upgrade_roundtrip_preserves_rows_and_key(self):
        source = self.store.add_turn("Mesterséges régi mondat.", "Mesterséges válasz.")
        self.store.apply([{"action":"add", "fact":" Régi tény, változatlan tartalom. "}],
                         source_turn=source)
        self.store.db.execute("UPDATE memories SET fact='  Árvíztűrő tény.  '")
        self.store.db.commit()
        self.store.apply_confirmed_batch([], receipt=("synthetic", b"receipt", 0, "delete", "ok"))
        before = self.archive_state()
        key = self.path.with_suffix(".key")
        key_bytes = key.read_bytes()
        self.store.enable_fact_memory()
        facts = self.store.fact_bridge.engine.snapshot()["facts"]
        self.assertEqual(facts[0]["value"], "  Árvíztűrő tény.  ")
        self.assertEqual(self.archive_state(), before)
        self.assertEqual(self.path.with_suffix(".key").read_bytes(), key_bytes)
        self.assertTrue(self.store.db.execute("PRAGMA cipher_version").fetchone()[0])
        self.store.db.close()
        self.store = Store(self.path)
        self.assertEqual(self.archive_state(), before)
        self.store.enable_fact_memory()
        self.assertEqual(self.store.fact_bridge.engine.snapshot()["facts"], facts)

    async def test_new_atomic_facts_follow_same_bridge_and_only_location_is_deleted(self):
        self.store.enable_fact_memory()
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode":"write","operations":[{"op":"create","label":"mérőszalag","owner":"tesztelő",
              "facts":[{"property":"szín","value":"piros"},{"property":"hely","value":"kamra"}]}]},
            {"approved":True},
            {"mode":"write","operations":[{"op":"create","label":"mérőszalag","owner":"tesztelő",
              "facts":[{"property":"szín","value":"piros"},{"property":"hely","value":"garázs"}]}]},
            {"approved":True},
            {"mode":"clarify","question":"Melyik mérőszalagra gondolsz?"},
            {"mode":"write","operations":[{"op":"delete","fact_id":2}]}, {"approved":True},
        ])
        self.assertEqual((await self.request("Piros próbaeszköz a kamrában.", "add"))["status"],"confirmed")
        self.assertEqual((await self.request("Másik piros próbaeszköz a garázsban.", "add"))["status"],
                         "confirmed")
        initial = self.store.fact_bridge.engine.snapshot()["facts"]
        self.assertEqual(len(initial),4)
        clarify = await self.request("Felejtsd el a mérőszalag helyét.", "delete","case")
        self.assertEqual(clarify["status"],"not_found")
        self.store.add_turn("Felejtsd el a mérőszalag helyét.",clarify["message"],"case")
        operation_id = "00000000-0000-4000-8000-000000000001"
        deleted = await self.request("A kamrában lévőre gondolok.", "delete","case",operation_id)
        self.assertEqual(deleted["status"],"confirmed")
        audit = self.model.json_answer.await_args.args[1]
        self.assertEqual(audit["snapshot"]["facts"], initial)
        self.assertEqual(audit["dialogue"][0]["assistant"],clarify["message"])
        self.assertEqual(audit["plan"][0]["id"],2)
        self.assertEqual(self.store.fact_bridge.engine.snapshot()["facts"],
                         [f for f in initial if f["id"]!=2])
        self.assertEqual([x["action"] for x in deleted["effects"]],["delete"])
        self.assertEqual(len(self.store.memory_list()),3)
        replay = await self.request("A kamrában lévőre gondolok.", "delete","case",operation_id)
        self.assertTrue(replay["replayed"])
        self.assertEqual(self.model.json_answer.await_count,7)

    async def test_legacy_partial_edit_changes_only_selected_opaque_row(self):
        self.store.apply([{"action":"add","fact": "A lámpám piros, és a kamrában van."},
                          {"action":"add","fact": "Független kontroll."}])
        self.store.enable_fact_memory()
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode":"legacy","fact_ids":[1]},
            {"scope":"fields","operations":[{"id":1,"action":"update",
                                               "remove":[", és a kamrában van"]}]},
            {"approved":True,"anchors":["lámpám"]},
        ])
        result = await self.request("Felejtsd el a lámpám helyét.", "delete")
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual({x["fact"] for x in self.store.memory_list()},
                         {"A lámpám piros.","Független kontroll."})
        self.assertEqual(len(self.store.fact_bridge.engine.snapshot()["facts"]),1)
        self.store.fact_bridge.sync()
        self.assertEqual(len(self.store.fact_bridge.engine.snapshot()["facts"]),2)

    async def test_block_structured_plan_that_attempts_to_delete_opaque_legacy(self):
        self.store.apply([{"action":"add","fact":"Összetett régi emlék."}])
        self.store.enable_fact_memory()
        self.model.json_answer = AsyncMock(return_value={
            "mode":"write","operations":[{"op":"delete","fact_id":1}]})
        result = await self.request("Felejtsd el a részletet.", "delete")
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(self.store.memory_list()[0]["fact"],"Összetett régi emlék.")

    async def test_transaction_rolls_back_fact_projection_and_receipt(self):
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        full,_,links = bridge.candidates([])
        raw = [{"op":"create","label":"próba","owner":None,
                "facts":[{"property":"típus","value":"mesterséges"}]}]
        checks = iter((False,True))
        def deadline():
            if next(checks):
                raise TimeoutError
        with self.assertRaises(TimeoutError):
            bridge.commit(raw,full,links,deadline,("one",b"key",0,"add","ok"))
        self.assertEqual(self.store.memory_list(),[])
        self.assertEqual(bridge.engine.snapshot(),full)
        self.assertIsNone(self.store.edit_receipt("one",b"key"))

    async def test_old_path_edits_one_projection_without_touching_siblings(self):
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        full,_,links = bridge.candidates([])
        bridge.commit([{"op":"create","label":"próba","owner":None,"facts":[
            {"property":"szín","value":"piros"},{"property":"hely","value":"kamra"}]}],
            full,links,lambda:None,("one",b"key",0,"add","ok"))
        original = bridge.engine.snapshot()["facts"]
        self.store.db.close()
        # A binary using the old memory table writes.
        self.store = Store(self.path)
        self.assertEqual(len(self.store.memory_list()),2)
        self.store.apply([{"action":"update","id":2,"fact":"Régi íróval módosított hely."}])
        self.store.enable_fact_memory()
        facts = self.store.fact_bridge.engine.snapshot()["facts"]
        self.assertIn(original[0],facts)
        self.assertNotIn(original[1],facts)
        self.assertEqual({x["value"] for x in facts},{"piros","Régi íróval módosított hely."})
        self.store.clear_test_memory()
        self.assertEqual(self.store.fact_bridge.engine.snapshot(),{"entities":[],"facts":[]})

    async def test_structured_update_keeps_ids_and_removed_fact_remains_history_only(self):
        self.store.enable_fact_memory()
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode": "write", "operations": [{"op": "create", "label": "kalapács", "owner": None,
              "facts": [{"property": "szín", "value": "piros"}, {"property": "hely", "value": "padlás"}]}]},
            {"approved": True},
            {"mode": "write", "operations": [{"op": "update", "fact_id": 1, "value": "kék"}]},
            {"approved": True},
            {"mode": "write", "operations": [{"op": "delete", "fact_id": 2}]},
            {"approved": True},
        ])
        self.store.add_turn("A kalapács piros és a padláson van.", "Rendben.", "source")
        original_turns = self.store.recent_turns(10)
        self.assertEqual((await self.request("Jegyezd meg a kalapács adatait.", "add"))["status"],
                         "confirmed")
        row_id = self.store.memory_search(["piros"])[0]["id"]
        self.assertEqual((await self.request("A kalapács most kék.", "update"))["status"], "confirmed")
        self.assertEqual(self.store.memory_search(["kék"])[0]["id"], row_id)
        self.assertEqual((await self.request("Felejtsd el a kalapács helyét.", "delete"))["status"],
                         "confirmed")
        self.assertEqual(self.store.memory_search(["padlás"]), [])
        self.assertEqual(self.store.recent_turns(10), original_turns)
        self.assertEqual(self.store.current_turns(original_turns), [])
        self.assertEqual([f["id"] for f in self.store.fact_bridge.engine.snapshot()["facts"]], [1])

    async def test_background_correction_keeps_fact_and_object_ids_then_explicit_delete_uses_id(self):
        self.store.enable_fact_memory()
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode": "write", "operations": [{"op": "create", "label": "fúrógép", "owner": None,
              "facts": [{"property": "szín", "value": "zöld"}, {"property": "hely", "value": "pince"}]}]},
            {"approved": True},
            {"plans": [{"source_turn": 1, "operations": [{"op": "update", "fact_id": 2, "value": "garázs"}]}]},
            {"mode": "write", "operations": [{"op": "delete", "fact_id": 2}]},
            {"approved": True},
        ])
        self.assertEqual((await self.request("Jegyezd meg, hogy a fúrógép zöld és a pincében van.",
                                            "add"))["status"], "confirmed")
        bridge = self.store.fact_bridge
        original = bridge.engine.snapshot()
        location = self.store.memory_search(["pince"])[0]
        turn = self.store.add_turn("Átvittem a fúrógépemet a garázsba.", "Rendben, a garázsban van.")
        await server.process_pending()
        after = bridge.engine.snapshot()
        self.assertEqual(after["entities"], original["entities"])
        self.assertEqual(after["facts"], [original["facts"][0], {**original["facts"][1], "value": "garázs"}])
        self.assertEqual(self.store.memory_search(["pince"]), [])
        stored = self.store.memory_search(["garázs"])[0]
        self.assertEqual((stored["id"], stored["source_turn"]), (location["id"], turn))
        self.assertEqual(self.store.pending(), [])
        self.assertEqual(self.model.json_answer.await_args.args[1]["snapshot"], original)
        self.assertEqual((await self.request("Felejtsd el, hogy hol tartom a fúrógépemet!",
                                            "delete"))["status"], "confirmed")
        self.assertEqual(bridge.engine.snapshot()["facts"], [original["facts"][0]])
        self.assertEqual(self.store.memory_search(["garázs"]), [])
        self.assertEqual(self.store.current_turns(self.store.recent_turns(10)), [])

    async def test_background_adds_structured_facts_and_rolls_back_if_text_write_fails(self):
        self.store.enable_fact_memory()
        turn = self.store.add_turn("A próbadoboz kék.", "Rendben.")
        self.model.json_answer = AsyncMock(return_value={
            "plans": [{"source_turn": turn, "operations": [{"op": "create",
                "label": "próbadoboz", "owner": None, "facts": [{"property": "szín", "value": "kék"}]}]}]})
        self.store.db.executescript("""
            CREATE TRIGGER reject_test_projection BEFORE INSERT ON memories
            BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END;
        """)
        await server.process_pending()
        self.assertEqual(self.store.fact_bridge.engine.snapshot(), {"entities": [], "facts": []})
        self.assertEqual(self.store.memory_list(), [])
        self.assertEqual([row["id"] for row in self.store.pending()], [turn])
        self.store.db.execute("DROP TRIGGER reject_test_projection")
        await server.process_pending()
        self.assertEqual(self.store.fact_bridge.engine.snapshot()["facts"][0]["value"], "kék")
        self.assertEqual(self.store.memory_list()[0]["source_turn"], turn)
        self.assertEqual(self.store.pending(), [])

    async def test_learning_rejects_deletion_and_an_unrelated_source(self):
        self.store.apply([{"action": "add", "fact": "A próbadoboz kék, és a pincében van."}])
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        before = bridge.engine.snapshot()
        fid = before["facts"][0]["id"]
        earlier = self.store.add_turn("Átvittem a próbadobozt a garázsba.", "Rendben.")
        turn = self.store.add_turn("Átvittem a próbadobozt a kamrába.", "Rendben.")
        self.model.json_answer = AsyncMock(return_value={"plans": [
            {"source_turn": earlier, "operations": [{"op": "update", "fact_id": fid,
                                                      "value": "A próbadoboz kék, és a garázsban van."}]},
            {"source_turn": turn + 1, "operations": [{"op": "update", "fact_id": fid, "value": "másik adat"}]},
            {"source_turn": turn, "operations": [{"op": "delete", "fact_id": fid}]},
            {"source_turn": turn, "operations": [{"op": "update", "fact_id": fid,
                                                   "value": "A próbadoboz kék, és a kamrában van."}]},
        ]})
        await server.process_pending()
        fact = bridge.engine.snapshot()["facts"][0]
        self.assertEqual(fact, {**before["facts"][0], "value": "A próbadoboz kék, és a kamrában van."})
        self.assertEqual(self.store.memory_list()[0]["fact"], fact["value"])
        self.assertEqual(self.store.memory_list()[0]["source_turn"], turn)
        self.assertEqual(self.store.pending(), [])

    async def test_lookup_distinguishes_missing_property_from_missing_subject(self):
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        snapshot, _, links = bridge.candidates([])
        bridge.commit([{"op": "create", "label": "fúrógép", "owner": None,
                        "facts": [{"property": "szín", "value": "zöld"}]}],
                      snapshot, links, lambda: None, ("fixture", b"key", 0, "add", "ok"))
        mid = self.store.memory_list()[0]["id"]
        self.model.search_terms = AsyncMock(return_value=["fúrógép"])
        self.model.json_answer = AsyncMock(return_value={
            "memory_ids": [], "turn_ids": [], "related_memory_id": mid})
        req = AsyncMock()
        req.json.return_value = {"query": "Hol van a fúrógépem?", "on_demand": True}
        context = json.loads((await server.recall(req)).text)["context"]
        self.assertIn("REQUESTED CURRENT PROPERTY UNKNOWN", context)
        self.assertIn("A different durable fact exists for the same subject", context)
        self.assertNotIn("zöld", context)
        self.assertIn("related_memory_id", self.model.json_answer.await_args.args[0])
        self.model.json_answer.return_value["related_memory_id"] = mid + 1
        context = json.loads((await server.recall(req)).text)["context"]
        self.assertNotIn("A different durable fact exists for the same subject", context)
        self.store.clear_test_memory()
        context = json.loads((await server.recall(req)).text)["context"]
        self.assertEqual(context, "")
