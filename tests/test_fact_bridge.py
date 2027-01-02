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

LEGACY_M09 = "A csavarhúzóm Bosch gyártmányú, piros, és a kamrában van."
REQUEST_M09 = "Felejtsd el a csavarhúzóm színét és márkáját!"
CONVERSION_APPROVAL = {"decomposition_ok": True, "deletion_ok": True}


def m09_draft(fact_id=1):
    return {"mode": "convert", "label": "csavarhúzó", "owner": "shared-assist-speaker",
            "rows": [{"fact_id": fact_id, "subject_quote": "csavarhúzóm", "facts": [
                {"property": "márka", "value": "Bosch", "quote": "Bosch gyártmányú",
                 "action": "delete", "after": None},
                {"property": "szín", "value": "piros", "quote": "piros",
                 "action": "delete", "after": None},
                {"property": "hely", "value": "kamra", "quote": "a kamrában van",
                 "action": "keep", "after": None},
            ]}]}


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

    async def test_agenda_reads_only_matching_current_durable_addresses(self):
        self.store.enable_fact_memory()
        db = self.store.db
        with db:
            eid = db.execute("INSERT INTO entity(label,owner) VALUES(?,?)", ("Teszt A", None)).lastrowid
            db.execute("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)",
                       (eid, "munkahely címe", "1000 Mintaváros, Fő utca 10."))
        with db:
            db.execute("INSERT INTO memories(created,updated,fact) VALUES(1,1,?)",
                       ("A Fogorvos címe: 1000 Mintaváros, Kert utca 15.",))
        self.store.fact_bridge.sync()
        self.store.add_turn("A Fogorvos címe: 1000 Mintaváros, Másik utca 9.", "", processed=True)

        async def lookup(label, people):
            request = AsyncMock()
            request.json.return_value = {"label": label, "people": people}
            return json.loads((await server.agenda_place(request)).body)

        with patch.object(server, "ai", None):
            self.assertEqual(await lookup("Munkahely", ["Teszt A"]),
                             {"status": "ok", "address": "1000 Mintaváros, Fő utca 10"})
            self.assertEqual(await lookup("Munkahely", ["Teszt B"]), {"status": "not_found"})
            self.assertEqual(await lookup("Fogorvos", ["Teszt A"]),
                             {"status": "ok", "address": "1000 Mintaváros, Kert utca 15"})
            with db:
                db.execute("INSERT INTO memories(created,updated,fact) VALUES(1,1,?)",
                           ("Fogorvos címe: 1000 Mintaváros, Másik utca 9.",))
            self.store.fact_bridge.sync()
            self.assertEqual(await lookup("Fogorvos", ["Teszt A"]), {"status": "ambiguous"})
            with db:
                db.execute("DELETE FROM memories")
            self.assertEqual(await lookup("Fogorvos", ["Teszt A"]), {"status": "not_found"})

    async def test_agenda_resolves_workplace_and_address_from_same_saved_entity(self):
        self.store.enable_fact_memory()
        db = self.store.db
        with db:
            workplace = db.execute("INSERT INTO entity(label,owner) VALUES('Próba Tévé',NULL)").lastrowid
            db.executemany("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)", [
                (workplace, "workplace_of", "Próba Apa"),
                (workplace, "address", "Mintaváros, Példa útja 64, 1234"),
            ])
        from agenda_places import lookup_address
        address = {"status": "ok", "address": "Mintaváros, Példa útja 64, 1234"}
        self.assertEqual(lookup_address(db, "Munkahely", ["Próba Apa"]), address)
        self.assertEqual(lookup_address(db, "Próba Tévé", ["Próba Apa"]), address)
        self.assertEqual(lookup_address(db, "Munkahely", ["Próba Anya"]), {"status": "not_found"})
        with db:
            other = db.execute("INSERT INTO entity(label,owner) VALUES('Próba Iroda',NULL)").lastrowid
            db.executemany("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)", [
                (other, "workplace_of", "Próba Apa"),
                (other, "address", "1234 Mintaváros, Csend útja 12"),
            ])
        self.assertEqual(lookup_address(db, "Munkahely", ["Próba Apa"]), {"status": "ambiguous"})
        self.assertEqual(lookup_address(db, "Próba Tévé", ["Próba Apa"]), address)
        with db:
            person = db.execute("INSERT INTO entity(label,owner) VALUES('Próba Anya',NULL)").lastrowid
            db.execute("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)",
                       (person, "workplace", "Próba Tévé"))
        self.assertEqual(lookup_address(db, "Munkahely", ["Próba Anya"]), address)

    async def test_memory_save_review_timeout_reports_no_write(self):
        self.store.enable_fact_memory()
        proposed = {"mode": "write", "operations": [{"op": "create", "label": "próbahely", "owner": None,
                    "facts": [{"property": "cím", "value": "Mintaváros, Példa utca 24–26"}]}]}
        before = self.archive_state()
        with patch.object(self.model, "_request", AsyncMock(side_effect=[proposed, TimeoutError()])) as calls:
            result = await self.request("Jegyezd meg a próbahely címét.", "add")
        self.assertEqual(result, {"status": "error", "reason": "scope_review_timeout",
                                 "message": "A mentés ellenőrzése időtúllépés miatt megszakadt. Az emléket nem mentettem el."})
        self.assertEqual(calls.await_args_list[1].args[2:], (7, "scope_review"))
        self.assertEqual(calls.await_count, 2)
        self.assertEqual(self.archive_state(), before)

    async def test_planning_timeout_and_real_clarification_keep_distinct_responses(self):
        self.store.enable_fact_memory()
        with patch.object(self.model, "_request", AsyncMock(side_effect=TimeoutError())):
            result = await self.request("Jegyezd meg a próbahely címét.", "add")
        self.assertEqual(result["message"], "A memóriaműveletet nem sikerült megerősíteni.")
        with patch.object(self.model, "_request", AsyncMock(return_value={
            "mode": "clarify", "question": "Melyik próbahelyre gondolsz?"
        })):
            result = await self.request("Jegyezd meg a próbahely címét.", "add")
        self.assertEqual((result["reason"], result["message"]), ("clarify", "Melyik próbahelyre gondolsz?"))
        self.assertEqual(self.store.memory_list(), [])

    async def test_conflicting_save_asks_then_explicit_reply_can_replace(self):
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        before, links = bridge.projected_snapshot()
        bridge.commit([{"op": "create", "label": "próbahely", "owner": None,
                        "facts": [{"property": "cím", "value": "Régi utca 10"},
                                  {"property": "név", "value": "Próba Iroda"}]}],
                      before, links, lambda: None, ("fixture", "fixture", False, "add", "OK"))
        original = bridge.engine.snapshot()
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode": "write", "operations": [{"op": "add", "entity_id": 1,
                                             "property": "CÍM", "value": "Új utca 25"}]},
            {"mode": "conflict", "fact_id": 1, "value": "Új utca 25"},
            {"mode": "write", "operations": [{"op": "update", "fact_id": 1, "value": "Új utca 25"}]},
            {"approved": True},
            {"mode": "write", "operations": [{"op": "update", "fact_id": 1, "value": "Harmadik utca 11"}]},
            {"approved": True},
        ])
        first = "Jegyezd meg, hogy a próbahely címe Új utca 25."
        for _ in range(2):
            result = await self.request(first, "add", "fixture-conversation")
            self.assertEqual((result["status"], result["reason"]), ("clarification_required", "fact_conflict"))
            self.assertIn("Régi utca 10", result["message"])
            self.assertIn("Új utca 25", result["message"])
            self.assertEqual(bridge.engine.snapshot(), original)
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.store.add_turn(first, result["message"], "fixture-conversation", processed=True)
        result = await self.request("Igen, váltsa fel a régit.", "add", "fixture-conversation")
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(self.model.json_answer.await_args.args[1]["dialogue"][-1]["user"], first)
        result = await self.request("Javítsd a címet Harmadik utca 11-re.", "update", "new-conversation")
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual({row["property"]: row["value"] for row in bridge.engine.snapshot()["facts"]},
                         {"cím": "Harmadik utca 11", "név": "Próba Iroda"})
        self.assertEqual(self.model.json_answer.await_count, 6)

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

    async def test_legacy_m09_converts_and_retires_historical_sources_in_one_commit(self):
        source = self.store.add_turn(LEGACY_M09, "Rendben.", processed=True)
        pending = self.store.add_turn("A csavarhúzóm piros és Bosch.", "Rendben.")
        self.store.apply([{"action": "add", "fact": LEGACY_M09}], source_turn=source)
        self.store.apply([{"action": "add", "fact": "Független kontroll."}])
        self.store.enable_fact_memory()
        self.model.json_answer = AsyncMock(side_effect=[m09_draft(), CONVERSION_APPROVAL])
        turns = self.store.recent_turns(10)
        original = self.store.memory_list()
        self.assertEqual((await self.request(REQUEST_M09, "delete"))["status"], "confirmed")
        self.assertEqual(self.model.json_answer.await_count, 2)
        audit = self.model.json_answer.await_args.args[1]
        self.assertNotIn("snapshot", audit)
        self.assertEqual(audit["plan"]["original_sources"][0]["text"], LEGACY_M09)
        self.assertEqual([fact["property"] for fact in audit["plan"]["decomposed_before_edit"]],
                         ["márka", "szín", "hely"])
        self.assertEqual([fact["property"] for fact in audit["plan"]["surviving_after_edit"]], ["hely"])
        self.assertEqual([fact["property"] for fact in audit["plan"]["requested_edit"]], ["márka", "szín"])
        self.assertEqual([fact["source_fact_id"] for fact in audit["plan"]["original_sources"]], [1])
        self.assertEqual([(fact["source_fact_id"], fact["fact"], fact["action"])
                          for fact in audit["unchanged_context"]], [(2, "Független kontroll.", "keep_unmodified")])
        remaining = self.store.memory_list()
        self.assertEqual(remaining, [original[0], {**original[1], "fact": "csavarhúzó — hely: kamra"}])
        self.assertEqual(self.store.recent_turns(10), turns)
        self.assertEqual(self.store.current_turns(turns), [])
        self.assertEqual([row["id"] for row in self.store.pending()], [pending])
        await server.process_pending()
        self.assertEqual(self.store.memory_list(), remaining)
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.assertIn("shared-assist-speaker", {e["owner"] for e in self.store.fact_bridge.engine.snapshot()["entities"]})

    async def test_legacy_conversion_audit_rejection_preserves_state(self):
        self.store.apply([{"action": "add", "fact": LEGACY_M09}])
        self.store.enable_fact_memory()
        before = self.archive_state()
        snapshot = self.store.fact_bridge.engine.snapshot()
        cases = [
            ({"decomposition_ok": False, "deletion_ok": True}, "conversion_decomposition_rejected"),
            ({"decomposition_ok": True, "deletion_ok": False}, "conversion_deletion_rejected"),
            ({"decomposition_ok": False, "deletion_ok": False}, "conversion_both_rejected"),
            ({"approved": True}, "conversion_audit_invalid"),
            ({"decomposition_ok": 1, "deletion_ok": True}, "conversion_audit_invalid"),
            ({"decomposition_ok": True}, "conversion_audit_invalid"),
        ]
        for reply, reason in cases:
            with self.subTest(reply=reply):
                self.model.json_answer = AsyncMock(side_effect=[m09_draft(), reply])
                result = await self.request(REQUEST_M09, "delete")
                self.assertEqual(result["reason"], reason)
                self.assertEqual(self.archive_state(), before)
                self.assertEqual(self.store.fact_bridge.engine.snapshot(), snapshot)

    async def test_legacy_conversion_write_failure_rolls_back_history_and_receipt(self):
        source = self.store.add_turn(LEGACY_M09, "", processed=True)
        self.store.apply([{"action": "add", "fact": LEGACY_M09}], source_turn=source)
        self.store.enable_fact_memory()
        before = self.archive_state()
        snapshot = self.store.fact_bridge.engine.snapshot()
        self.store.db.executescript("""
            CREATE TRIGGER reject_conversion_projection BEFORE INSERT ON fact_projection
            WHEN NEW.opaque=0 BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END;
        """)
        self.model.json_answer = AsyncMock(side_effect=[m09_draft(), CONVERSION_APPROVAL])
        self.assertEqual((await self.request(REQUEST_M09, "delete"))["status"], "error")
        self.assertEqual(self.archive_state(), before)
        self.assertEqual(self.store.fact_bridge.engine.snapshot(), snapshot)

    async def test_legacy_conversion_invalid_evidence_never_reaches_audit(self):
        self.store.apply([{"action": "add", "fact": LEGACY_M09}])
        self.store.enable_fact_memory()
        draft = m09_draft()
        draft["rows"][0]["facts"][2]["quote"] = "a garázsban van"
        self.model.json_answer = AsyncMock(return_value=draft)
        result = await self.request(REQUEST_M09, "delete")
        self.assertEqual(result["reason"], "conversion_quote_not_in_source")
        self.assertEqual(self.model.json_answer.await_count, 1)
        self.assertEqual(self.store.memory_list()[0]["fact"], LEGACY_M09)

    async def test_legacy_conversion_keeps_a_qualified_fact_and_owner_across_source_rows(self):
        north = "Éva fúrógépe zöld, és általában a kamrában van."
        south = "Éva fúrógépe csak fémhez használható."
        self.store.apply([{"action": "add", "fact": north}, {"action": "add", "fact": south}])
        self.store.enable_fact_memory()
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode": "convert", "label": "fúrógép", "owner": "Éva", "rows": [
                {"fact_id": 1, "subject_quote": "fúrógépe", "facts": [
                    {"property": "szín", "value": "zöld", "quote": "zöld", "action": "keep", "after": None},
                    {"property": "szokásos hely", "value": "általában a kamrában", "quote": "általában a kamrában",
                     "action": "update", "after": "általában a műhelyben"},
                ]},
                {"fact_id": 2, "subject_quote": "fúrógépe", "facts": [
                    {"property": "anyag", "value": "csak fémhez", "quote": "csak fémhez",
                     "action": "keep", "after": None},
                ]},
            ]},
            CONVERSION_APPROVAL,
        ])
        result = await self.request("Éva fúrógépe mostantól általában a műhelyben van.", "update")
        self.assertEqual(result["status"], "confirmed")
        snapshot = self.store.fact_bridge.engine.snapshot()
        self.assertEqual(len(snapshot["entities"]), 1)
        self.assertEqual(snapshot["entities"][0]["owner"], "Éva")
        self.assertEqual({f["property"]: f["value"] for f in snapshot["facts"]},
                         {"szín": "zöld", "szokásos hely": "általában a műhelyben", "anyag": "csak fémhez"})
        self.assertEqual({row["id"] for row in self.store.memory_list()} & {1, 2}, {1, 2})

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

    def seed_edit_candidates(self, repeated=False):
        self.store.enable_fact_memory()
        db = self.store.db
        identities = [("Zénó", "próbatermosz"), ("Dóra", "próbatermosz")]
        identities += [(f"Teszt {i}", "próbatermosz" if repeated else f"próbatárgy{i}") for i in range(140)]
        with db:
            for owner, label in identities:
                entity = db.execute("INSERT INTO entity(label,owner) VALUES(?,?)", (label, owner)).lastrowid
                fact = db.execute("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)",
                                  (entity, "hely", "a lila dobozban")).lastrowid
                rendered = f"{owner}: {label} — hely: a lila dobozban"
                row = db.execute("INSERT INTO memories(created,updated,fact) VALUES(1,1,?)", (rendered,)).lastrowid
                db.execute("INSERT INTO fact_projection VALUES(?,?,?,0)", (fact, row, rendered))

    async def test_edit_candidate_limit_ignores_matches_in_structured_property_names_alone(self):
        self.seed_edit_candidates()
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode": "write", "operations": [{"op": "update", "fact_id": 1, "value": "a felső fiókban"}]},
            {"approved": True},
            {"mode": "write", "operations": [{"op": "delete", "fact_id": 1}]},
            {"approved": True},
        ])
        changed = await self.request("Módosítsd Zénó próbatermoszának helyét: most a felső fiókban van.", "update")
        self.assertEqual(changed["status"], "confirmed")
        self.assertEqual(self.store.memory_by_id(1)["fact"], "Zénó: próbatermosz — hely: a felső fiókban")
        deleted = await self.request("Töröld a tartós emlékeidből Zénó próbatermoszának helyét.", "delete")
        self.assertEqual(deleted["status"], "confirmed")
        self.assertIsNone(self.store.memory_by_id(1))
        self.assertEqual(self.store.memory_by_id(2)["fact"], "Dóra: próbatermosz — hely: a lila dobozban")
        for call in self.model.json_answer.await_args_list:
            ids = {fact["id"] for fact in call.args[1]["snapshot"]["facts"]}
            self.assertTrue({1, 2} <= ids)
        self.assertEqual(len(self.store.memory_list()), 141)

    async def test_edit_candidate_limit_still_blocks_overwide_identity_matches(self):
        self.seed_edit_candidates(repeated=True)
        self.model.json_answer = AsyncMock(side_effect=AssertionError("Selection requires clarification"))
        for text, action in [("Töröld a próbatermosz helyét.", "delete"),
                             ("Csak a próbatermosz helyét tartsd meg.", "retain")]:
            with self.subTest(action=action):
                result = await self.request(text, action)
                self.assertEqual(result["status"], "not_found")
                self.assertIn("Pontosítanád", result["message"])
        self.model.json_answer.assert_not_awaited()
        self.assertEqual(len(self.store.memory_list()), 142)

    async def test_keep_only_gets_all_properties_and_ungrounded_edit_stays_pending(self):
        self.seed_edit_candidates()
        bridge = self.store.fact_bridge
        snapshot, _, links = bridge.candidates([])
        bridge.commit([{"op": "add", "entity_id": 1, "property": "szín", "value": "kék"}],
                      snapshot, links, lambda: None, ("seed", b"seed", 0, "add", "ok"))
        untouched = await self.request("Töröld a helyét.", "delete")
        self.assertEqual(untouched["status"], "not_found")
        self.assertEqual(untouched["reason"], "candidate_truncated")
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode": "write", "operations": [{"op": "delete", "fact_id": 143}]},
            {"approved": True},
        ])
        result = await self.request("Zénó próbatermoszának csak a helyét tartsd meg.", "retain")
        self.assertEqual(result["status"], "confirmed")
        facts = self.model.json_answer.await_args_list[0].args[1]["snapshot"]["facts"]
        self.assertEqual({row["property"] for row in facts if row["entity_id"] == 1}, {"hely", "szín"})
        self.assertIsNone(self.store.memory_by_id(143))
        self.assertIsNotNone(self.store.memory_by_id(1))

    async def test_edit_candidate_expansion_preserves_complete_entity_limit(self):
        self.store.enable_fact_memory()
        db = self.store.db
        with db:
            entity = db.execute("INSERT INTO entity(label) VALUES('próbatárgy')").lastrowid
            for index in range(161):
                prop, value = f"mező{index}", "lila doboz" if index == 0 else str(index)
                fact = db.execute("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)",
                                  (entity, prop, value)).lastrowid
                rendered = f"próbatárgy — {prop}: {value}"
                row = db.execute("INSERT INTO memories(created,updated,fact) VALUES(1,1,?)", (rendered,)).lastrowid
                db.execute("INSERT INTO fact_projection VALUES(?,?,?,0)", (fact, row, rendered))
        self.model.json_answer = AsyncMock(side_effect=AssertionError("Incomplete entity"))
        result = await self.request("Módosítsd a lila dobozban őrzött emléket.", "update")
        self.assertEqual((result["status"], result["reason"]), ("not_found", "candidate_truncated"))
        self.model.json_answer.assert_not_awaited()
        self.assertEqual(len(self.store.memory_list()), 161)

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

    async def test_learning_receives_complete_assertions_despite_hungarian_prefixes(self):
        self.store.enable_fact_memory()
        sentences = [
            "Tudod, a lányom vegetáriánus.",
            "Mi a feleségemmel Szegeden lakunk.",
            "Hogy tudd: a kapukulcs a fiókban van.",
            "Holnap javítsam meg a csapot, amit Józsi szerelt be.",
        ]
        ids = []
        with patch.object(server, "schedule_learning"):
            for sentence in sentences:
                result = await server.log_turn(AsyncMock(json=AsyncMock(return_value={
                    "user": sentence, "assistant": "Rendben."
                })))
                ids.append(json.loads(result.text)["id"])
        facts = [("lány", "étrend", "vegetáriánus"), ("házaspár", "lakhely", "Szeged"),
                 ("kapukulcs", "hely", "fiók")]
        self.model.json_answer = AsyncMock(return_value={"plans": [
            {"source_turn": source, "operations": [{"op": "create", "label": label,
                "owner": None, "facts": [{"property": prop, "value": value}]}]}
            for source, (label, prop, value) in zip(ids, facts)
        ]})
        await server.process_pending()
        self.model.json_answer.assert_awaited_once()
        actual = self.model.json_answer.await_args.args[1]["turns"]
        self.assertEqual([row["user_text"] for row in actual], sentences)
        self.assertTrue(all(set(row) == {"id", "user_text"} for row in actual))
        self.assertEqual({row["source_turn"] for row in self.store.memory_list()}, set(ids[:3]))
        self.assertEqual(self.store.pending(), [])

    async def test_rejected_learning_plan_is_not_acknowledged_and_other_turns_are_saved(self):
        self.store.enable_fact_memory()
        rejected = self.store.add_turn("A nővérem Anna Szegeden lakik.", "Rendben.")
        accepted = self.store.add_turn("A próbadoboz kék.", "Rendben.")
        self.model.json_answer = AsyncMock(return_value={"plans": [
            {"source_turn": rejected, "operations": [{"op": "create", "label": "Anna",
                "facts": [{"property": "lakhely", "value": "Szeged"}]}]},
            {"source_turn": accepted, "operations": [{"op": "create", "label": "próbadoboz",
                "owner": None, "facts": [{"property": "szín", "value": "kék"}]}]},
        ]})
        await server.process_pending()
        self.assertEqual(self.store.memory_list()[0]["source_turn"], accepted)
        states = {row["id"]: row["processed"] for row in self.store.recent_turns()}
        self.assertEqual(states[accepted], 1)
        self.assertEqual(states[rejected], 2)
        self.assertIn("1 párbeszéd átnézendő", server.state["last_learn"])
        from journal_delete import JournalDeletionConflict, deletion_preview
        with self.assertRaises(JournalDeletionConflict):
            deletion_preview(self.store, [rejected])
        await server.process_pending()
        self.model.json_answer.assert_awaited_once()
        restarted = Store(self.path)
        try:
            self.assertEqual(restarted.pending(), [])
            self.assertIn((rejected, 2), [(row["id"], row["processed"]) for row in restarted.recent_turns()])
        finally:
            restarted.db.close()

    async def test_learning_does_not_acknowledge_plan_past_operation_budget(self):
        self.store.enable_fact_memory()
        other = self.store.add_turn("A próbadoboz kék.", "Rendben.")
        cutoff = self.store.add_turn("A próbaláda piros.", "Rendben.")
        self.model.json_answer = AsyncMock(return_value={"plans": [
            {"source_turn": other, "operations": []} for _ in range(24)
        ] + [{"source_turn": cutoff, "operations": [{"op": "create", "label": "próbaláda",
            "owner": None, "facts": [{"property": "szín", "value": "piros"}]}]}]})
        await server.process_pending()
        self.assertEqual(self.store.memory_list(), [])
        self.assertNotEqual(self.store.recent_turns()[0]["processed"], 1)

    async def test_malformed_learning_envelope_is_not_treated_as_no_facts(self):
        self.store.enable_fact_memory()
        self.store.add_turn("A próbadoboz kék.", "Rendben.")
        self.model.json_answer = AsyncMock(return_value={"plans": None})
        await server.process_pending()
        self.assertEqual(self.store.memory_list(), [])
        self.assertNotEqual(self.store.recent_turns()[0]["processed"], 1)

    async def test_write_keeps_complete_relevant_entity_and_trims_optional_recency(self):
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        full, _, links = bridge.candidates([])
        bridge.commit([{"op": "create", "label": "próbadoboz", "owner": None, "facts": [
            {"property": "hely", "value": "pince"}, {"property": "szín", "value": "kék"},
        ]}], full, links, lambda: None, ("seed", b"seed", 0, "add", "ok"))
        target = next(row for row in self.store.memory_list() if "pince" in row["fact"])
        with self.store.db:
            self.store.db.executemany("INSERT INTO memories(created,updated,fact) VALUES(1,1,?)",
                                      [(f"Független emlék {i}",) for i in range(160)])
        bridge.sync()
        memories = self.store.memory_list(200)
        fid = next(fid for fid, link in bridge.projected_snapshot()[1].items() if link["memory_id"] == target["id"])
        self.model.json_answer = AsyncMock(side_effect=[
            {"mode": "write", "operations": [{"op": "update", "fact_id": fid, "value": "garázs"}]},
            {"approved": True},
        ])
        result, snapshot, links, legacy = await bridge.prepare(
            self.model, "A próbadoboz a garázsba került.", {"action": "update"}, memories, [],
            relevant_ids=[target["id"]])
        self.assertIsNone(legacy)
        selected = self.model.json_answer.await_args_list[0].args[1]["snapshot"]["facts"]
        self.assertEqual(len(selected), 160)
        self.assertTrue({"pince", "kék"} <= {fact["value"] for fact in selected})
        bridge.commit(result["plan"], snapshot, links, lambda: None, ("edit", b"edit", 0, "update", "ok"))
        self.assertIn("garázs", self.store.memory_by_id(target["id"])["fact"])
        self.assertEqual(len(self.store.memory_list(200)), 162)

    async def test_learning_reaches_ai_above_candidate_limit_and_keeps_relevant_entity(self):
        self.store.enable_fact_memory()
        db = self.store.db
        with db:
            for n in range(50):
                entity_id = db.execute("INSERT INTO entity(label,owner) VALUES(?,NULL)",
                                       (f"tárgy{n}",)).lastrowid
                for index in range(4):
                    prop, value = f"p{index}", f"v{n}"
                    fact_id = db.execute("INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)",
                                         (entity_id, prop, value)).lastrowid
                    rendered = f"tárgy{n} — {prop}: {value}"
                    mid = db.execute("INSERT INTO memories(created,updated,fact) VALUES(1,?,?)",
                                     (100 if index == 0 and n < 40 else 1, rendered)).lastrowid
                    db.execute("INSERT INTO fact_projection VALUES(?,?,?,0)", (fact_id, mid, rendered))
        source = self.store.add_turn("A tárgy49 a garázsban van.", "Rendben.")
        self.model.search_terms = AsyncMock(return_value=[])
        self.model.json_answer = AsyncMock(return_value={"plans": []})
        for _ in range(3):
            await server.process_pending()
        self.model.json_answer.assert_awaited_once()
        selection = self.model.json_answer.await_args.args[1]["snapshot"]
        self.assertLessEqual(len(selection["facts"]), 160)
        relevant, = [e for e in selection["entities"] if e["label"] == "tárgy49"]
        self.assertEqual(len([f for f in selection["facts"] if f["entity_id"] == relevant["id"]]), 4)
        self.assertEqual(self.store.recent_turns()[0]["id"], source)
        self.assertEqual(self.store.recent_turns()[0]["processed"], 1)

    async def test_omitted_relevant_entity_is_reported_without_creating_a_duplicate(self):
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        full, _, links = bridge.candidates([])
        bridge.commit([{"op": "create", "label": "próbadoboz", "owner": None, "facts": [
            {"property": "szín", "value": "kék"}, {"property": "hely", "value": "pince"},
        ]}], full, links, lambda: None, ("fixture", b"key", 0, "add", "ok"))
        # Trigger the large-store selection path using the same two facts as
        # ranked candidates, without padding this independent edge-case fixture.
        candidates = self.store.memory_list()
        turn = self.store.add_turn("A próbadoboz a garázsban van.", "Rendben.")
        self.model.search_terms = AsyncMock(return_value=["próbadoboz"])
        self.model.json_answer = AsyncMock(return_value={"plans": [
            {"source_turn": turn, "operations": [{"op": "create", "label": "próbadoboz",
                "owner": None, "facts": [{"property": "hely", "value": "garázs"}]}]},
        ]})
        with patch("fact_bridge.MAX_CANDIDATES", 1), patch.object(
            self.store, "memory_list", return_value=candidates * 21
        ), self.assertLogs("nabu_recall", level="WARNING") as logs:
            await server.process_pending()
        self.assertIn("1 matching entities omitted", logs.output[0])
        self.assertEqual(self.model.json_answer.await_args.args[1]["snapshot"], {"entities": [], "facts": []})
        self.assertEqual(self.store.memory_list(), candidates)
        self.assertEqual(self.store.recent_turns()[0]["processed"], 2)

    async def test_deleted_fact_is_not_relearned_from_alias_in_an_old_pending_turn(self):
        self.store.enable_fact_memory()
        bridge = self.store.fact_bridge
        original = self.store.add_turn("A kerékpárom piros.", "Rendben.", processed=True)
        alias = self.store.add_turn("Vettem egy piros bringát tegnapelőtt.", "Rendben.")
        unrelated = self.store.add_turn("A próbakendő is piros.", "Rendben.")
        full, _, links = bridge.candidates([])
        bridge.commit([{"op": "create", "label": "kerékpár", "owner": None, "facts": [
            {"property": "szín", "value": "piros"},
            {"property": "hely", "value": "garázs"},
        ]}], full, links, lambda: None, ("seed", b"seed", 0, "add", "ok"))
        old, = self.store.memory_search(["piros"])
        self.store.db.execute("UPDATE memories SET source_turn=? WHERE id=?", (original, old["id"]))
        self.store.db.commit()
        full, _, links = bridge.candidates([])
        fid = next(f["id"] for f in full["facts"] if f["property"] == "szín")
        bridge.commit([{"op": "delete", "id": fid}], full, links, lambda: None,
                      ("drop", b"drop", 0, "delete", "ok"))
        self.model.json_answer = AsyncMock(side_effect=[
            {"plans": [
                {"source_turn": alias, "operations": [{"op": "add", "entity_id": 1,
                    "property": "szín", "value": "piros"}]},
                {"source_turn": unrelated, "operations": [{"op": "create", "owner": None,
                    "label": "próbakendő", "facts": [{"property": "szín", "value": "piros"}]}]},
            ]},
            {"approved_plan_ids": [1, 2]},
        ])
        await server.process_pending()
        self.assertEqual({row["fact"] for row in self.store.memory_list()},
                         {"kerékpár — hely: garázs", "próbakendő — szín: piros"})
        self.assertIn(alias, [row["id"] for row in self.store.candidates(["bringa"], recent=0)])
        self.assertIn(unrelated, [row["id"] for row in self.store.current_turns(self.store.recent_turns())])

        from ai import SearchTerms
        historical = SearchTerms(["bringa"])
        historical.historical = True
        location, = self.store.memory_search(["kerékpár"])
        self.model.search_terms = AsyncMock(side_effect=[["bringa", "kerékpár"], historical])
        self.model.json_answer = AsyncMock(side_effect=[
            {"turn_ids": [alias], "memory_ids": [location["id"]]},
            {"turn_ids": [alias], "memory_ids": []},
        ])
        request = AsyncMock()
        request.json.return_value = {"query": "Hol van a bringám?", "on_demand": True}
        current = json.loads((await server.recall(request)).text)
        self.assertNotIn("piros bringát", current["context"])
        self.assertIn("garázs", current["context"])
        request.json.return_value["query"] = "Korábban mit mondtam a bringámról?"
        history = json.loads((await server.recall(request)).text)
        self.assertIn("piros bringát", history["context"])
        self.assertIn("EXPLICIT PAST-STATE LOOKUP", history["context"])

        added = self.store.add_turn("A kerékpárom ismét piros.", "Rendben.")
        self.model.json_answer = AsyncMock(return_value={"plans": [
            {"source_turn": added, "operations": [{"op": "add", "entity_id": 1,
                "property": "szín", "value": "piros"}]},
        ]})
        await server.process_pending()
        self.model.json_answer.assert_awaited_once()
        self.assertIn("kerékpár — szín: piros", [row["fact"] for row in self.store.memory_list()])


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
