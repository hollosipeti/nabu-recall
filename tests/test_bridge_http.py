"""HTTP bridge integration tests with fake AI. No network to OpenAI, no user data."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nabu_recall"))
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from store import Store
import tempfile as _tmpmod
_GLOBAL_DB = _tmpmod.TemporaryDirectory()
os.environ['DB_PATH'] = os.path.join(_GLOBAL_DB.name, 'server-import.sqlite3')
import server

def reviewed_delete(mid, target):
    before = next(row["fact"] for row in server.store.memory_list() if row["id"] == mid)
    return server.Plan(
        {"scope": "single", "operations": [{"action": "delete", "id": mid,
         "before": before, "after": None}]},
        {"approved": True, "anchors": [target]})


class FakeAI:
    def __init__(self, operations=None, error=None):
        self.operations=operations or []
        self.error=error
        self.calls=[]
    async def manage(self, utterance, kind, memories, recent_user_statement=None):
        self.calls.append((utterance,kind,recent_user_statement))
        if self.error:
            raise self.error
        return self.operations
    async def learn(self, turns, memories):
        self.calls.append(("learn",len(turns)))
        return self.operations

class HttpMemoryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.previous=(server.store,server.ai,server.token)
        server.store=Store(os.path.join(self.temp.name,"test.sqlite3"))
        server.token="unit-test-token"
        server.ai=FakeAI()
        # Only test bridge endpoints, no ingress port and no worker.
        app=web.Application(middlewares=[server.authorization])
        app.router.add_post("/bridge/turn",server.log_turn)
        app.router.add_post("/bridge/manage",server.manage)
        app.router.add_post("/bridge/recall",server.recall)
        self.client=TestClient(TestServer(app))
        await self.client.start_server()
    async def asyncTearDown(self):
        await self.client.close()
        server.store.db.close()
        server.store,server.ai,server.token=self.previous
        self.temp.cleanup()
    async def post(self,path,body,token=True):
        headers={"X-Recall-Token":"unit-test-token"} if token else {}
        response=await self.client.post("/bridge/"+path,json=body,headers=headers)
        return response.status, await response.json() if response.content_type=="application/json" else {}
    async def test_dashboard_number_deletes_old_structured_row_and_only_that_row(self):
        from unittest.mock import AsyncMock
        from uuid import uuid4

        db = server.store.db
        with db:
            db.execute("INSERT INTO memories(id,created,updated,fact) VALUES (80,1,1,'Korábbi fiktív tétel')")
        server.store.enable_fact_memory()
        bridge = server.store.fact_bridge
        snapshot, _, links = bridge.candidates([])
        bridge.commit([{"op": "create", "owner": None, "label": "próbatárgy",
                        "facts": [{"property": "típus", "value": "fizikai tárgy"},
                                  {"property": "hely", "value": "tároló"}]}],
                      snapshot, links, lambda: None, (uuid4().hex, b"fixture", 0, "add", "ok"))
        for index in range(50):
            server.store.apply([{"action": "add", "fact": f"Másik próbatétel {index}."}])
        self.assertNotIn(81, {row["id"] for row in server.store.memory_list(40)})
        internal = db.execute("SELECT fact_id FROM fact_projection WHERE memory_id=81").fetchone()[0]
        self.assertNotEqual(internal, 81)
        before = {row["id"]: row["fact"] for row in server.store.memory_list(200)}
        server.store.add_turn(before[81], "Rögzítve.", processed=True)
        server.ai.json_answer = AsyncMock(side_effect=AssertionError("An exact row needs no semantic guess"))
        request = {"utterance": "Töröld a #81 tartós emlékedet", "intent": {"action": "delete"},
                   "operation_id": uuid4().hex, "conversation_id": "synthetic"}
        _, result = await self.post("manage", request)
        self.assertEqual((result["status"], result["action"]), ("confirmed", "delete"))
        self.assertEqual(result["effects"], [{"action": "delete", "before": before.pop(81), "after": None}])
        self.assertEqual({row["id"]: row["fact"] for row in server.store.memory_list(200)}, before)
        self.assertIsNone(db.execute("SELECT id FROM fact WHERE id=?", (internal,)).fetchone())
        self.assertEqual(db.execute("SELECT count(*) FROM retired_memory_evidence").fetchone()[0], 1)
        _, replay = await self.post("manage", request)
        self.assertTrue(replay["replayed"])
        _, missing = await self.post("manage", {**request, "operation_id": uuid4().hex})
        self.assertEqual(missing["status"], "not_found")
        self.assertEqual({row["id"]: row["fact"] for row in server.store.memory_list(200)}, before)
        server.ai.json_answer.assert_not_awaited()

    def test_dashboard_number_recognizes_only_an_unqualified_single_row_command(self):
        from management import dashboard_delete_id

        self.assertEqual(dashboard_delete_id("Kérlek, töröld a #81-es tartós emléket!"), 81)
        for text in ('Idézet: "Töröld a #81 tartós emlékedet"',
                     "Ne töröld a #81 tartós emlékedet",
                     "Töröld a #81 és a #82 tartós emlékedet",
                     "Töröld a #81 tartós emléked helyét",
                     "Töröld a #81 tartós emlékedet, ha régi",
                     "Töröld a #9223372036854775808 tartós emlékedet"):
            with self.subTest(text=text):
                self.assertIsNone(dashboard_delete_id(text))

    async def test_structured_move_without_local_hungarian_verb(self):
        server.store.apply([{"action":"add","fact":"My green drill is in the cellar."}])
        server.ai = FakeAI([{"action":"update","id":1,"fact":"My green drill is in the garage."}])
        _, result = await self.post("manage", {"utterance":"I moved my drill to the garage.",
                                               "intent":{"action":"update"}})
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(server.store.memory_list()[0]["fact"], "My green drill is in the garage.")

    async def test_failed_edit_is_durable_without_learning(self):
        _, result = await self.post("turn", {"user":"I moved my drill to the garage.",
                                              "assistant":"Unverified", "memory_action":"rejected"})
        self.assertTrue(result["ok"])
        self.assertFalse(server.store.pending())

    async def test_zero_operations_and_independent_scope_validation(self):
        server.store.apply([{"action":"add","fact":"A zöld fúrógépemet a pincében tartom."}])
        original = server.store.memory_list()
        server.ai = FakeAI([])
        _, empty = await self.post("manage", {"utterance":"Forget the drill location.",
                                               "intent":{"action":"delete","scope":"fields","target":"drill"}})
        self.assertEqual(empty["reason"], "model_no_operations")
        server.ai = FakeAI(reviewed_delete(1, "drill"))
        _, conflict = await self.post("manage", {"utterance":"Forget the drill location.",
                                                  "intent":{"action":"delete","scope":"fields","target":"drill"}})
        self.assertEqual(conflict["reason"], "review_anchor_source")
        self.assertEqual(server.store.memory_list(), original)

    async def test_agent_and_planner_wording_may_differ(self):
        server.store.apply([{"action":"add","fact":"A zöld fúrógépemet a garázsban tartom."}])
        server.ai = FakeAI(server.Plan(
            {"scope":"all", "operations":[{"action":"delete","id":1,
             "before":"A zöld fúrógépemet a garázsban tartom.", "after":None}]},
            {"approved":True, "anchors":[3]}))
        _, result = await self.post("manage", {"utterance":"Felejts el mindent a fúrógépemről!",
                                                "intent":{"action":"delete","scope":"single",
                                                          "target":"a fúrógépem"}})
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(server.store.memory_list(), [])

    async def test_native_event_is_durable_without_learning(self):
        from unittest.mock import patch
        with patch.object(server, "schedule_learning") as schedule:
            status, body = await self.post("turn", {"user":"Illuminate the loft", "assistant":"OK",
                                                   "native_only":True})
            self.assertEqual(status, 200)
            self.assertEqual(server.store.recent_turns(1)[0]["user_text"], "Illuminate the loft")
            self.assertFalse(server.store.pending())
            schedule.assert_not_called()

    async def test_two_households_lazy_tool_full_context_and_native_restart(self):
        from unittest.mock import patch, AsyncMock
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components/nabu_recall"))
        from contextlib import nullcontext
        import aiohttp
        from memory_tool import MemoryRead
        from gateway import Bridge
        from ai import AI
        server.ai = AI("synthetic")
        url = str(self.client.make_url("/")).rstrip("/")
        original = "And which should I pack for that?"
        history = [{"id": 1, "role": "user", "text": "My next expedition"}]
        async with aiohttp.ClientSession() as session:
            bridge = Bridge(session, url, server.token)
            with patch.object(server.ai, "json_answer", new_callable=AsyncMock) as model:
                for text in ("Dim the gallery lamps", "Read the icebox sensor"):
                    await bridge.log(text, "OK", "a", native_only=True)
                await server.process_pending()
                model.assert_not_awaited()
                path = Path(self.temp.name) / "test.sqlite3"
                server.store.db.close()
                server.store = Store(path)
                self.assertEqual([r["user_text"] for r in reversed(server.store.recent_turns(2))],
                                 ["Dim the gallery lamps", "Read the icebox sensor"])
                self.assertFalse(server.store.pending())
                for term, fact in (("polar", "My polar kit is orange."),
                                   ("desert", "My desert flask is silver.")):
                    server.store.db.close()
                    server.store = Store(Path(self.temp.name) / (term + ".db"))
                    server.store.apply([dict(action="add", fact=fact)])
                    terms = server.store.memory_query_terms(original)
                    self.assertFalse(server.store.memory_search(terms))
                    self.assertEqual(server.store.memory_search([term])[0]["fact"], fact)
                    model.reset_mock()
                    model.side_effect = [{"terms":[term]}, {"memory_ids":[1,999], "turn_ids":[]}]
                    read = MemoryRead(object(), bridge, original, history, lambda _: nullcontext())
                    with read.scope():
                        result = await read.lookup()
                        self.assertIn(fact, result)
                        self.assertEqual(result, await read.lookup())
                    self.assertEqual(model.await_count, 2)
                    for call in model.await_args_list:
                        self.assertEqual(call.args[1]["query"], original)
                        self.assertEqual(call.args[1]["active_history"], history)
                    self.assertEqual(server.store.memory_list()[0]["fact"], fact)
                    self.assertEqual(len(server.store.memory_list()), 1)

    async def test_auth(self):
        status,_=await self.post("manage",{"utterance":"Töröld mindet"},False)
        self.assertEqual(status,401)
    async def test_calendar_occurrence_cannot_trigger_memory_writes(self):
        server.store.apply([{"action": "add", "fact": "A műhelypróba neve Nabu."}])
        original = server.store.memory_list()
        server.ai = FakeAI([{"action": "delete", "id": original[0]["id"]}])
        phrase = "Töröld a Nabu sorozatpróba január 20-i alkalmát!"
        status, body = await self.post("manage", {"utterance": phrase})
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "not_command")
        self.assertFalse(server.ai.calls)
        self.assertEqual(server.store.memory_list(), original)
        # Keep the transcript, but never re-learn a calendar mutation as a fact.
        from unittest.mock import patch
        with patch.object(server, "schedule_learning"):
            status, body = await self.post("turn", {"user": phrase, "assistant": "Törölve."})
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(len(server.store.pending()), 1)
        await server.process_pending()
        self.assertFalse(server.store.pending())
        self.assertEqual(server.store.recent_turns()[0]["user_text"], phrase)
        self.assertEqual(server.ai.calls, [("learn", 1)])
        self.assertEqual(server.store.memory_list(), original)

    async def test_insert_and_confirm(self):
        server.ai=FakeAI([{"action":"add","fact":"A tesztállatom neve Maszat."}])
        status,body=await self.post("manage",{"utterance":"Jegyezd meg, hogy a tesztállatom neve Maszat."})
        self.assertEqual(status,200)
        self.assertEqual(body["status"],"confirmed")
        self.assertEqual(server.store.memory_list()[0]["fact"],"A tesztállatom neve Maszat.")
    async def test_update_same_id_without_affecting_other_memories(self):
        server.store.apply([{"action":"add","fact":"Anna bevásárlólistáján zöldség és gyümölcs szerepel."},
                            {"action":"add","fact":"Apa születési dátuma 1973. október 23."}])
        original=next(m for m in server.store.memory_list() if "Anna" in m["fact"])
        server.ai=FakeAI([{"action":"update","id":original["id"],
                           "fact":"A bevásárlólistán zöldség és gyümölcs szerepel."}])
        _,body=await self.post("manage",{"utterance":"Javítsd az emléket, név nélkül maradjon a bevásárlólista."})
        self.assertEqual(body["status"],"confirmed")
        self.assertEqual(len(server.store.memory_list()),2)
        revised=next(m for m in server.store.memory_list() if m["id"]==original["id"])
        self.assertNotIn("Anna",revised["fact"])
    async def test_historical_memory_outside_latest_200_can_be_managed(self):
        server.store.apply([{"action": "add",
                            "fact": "Régi beállítás: műhelylámpa színe kék."}])
        oldest = server.store.memory_list()[0]
        for i in range(300):
            server.store.apply([{"action": "add",
                                "fact": "Független mesterséges naplóérték %d" % i}])
        self.assertFalse(any(x["id"] == oldest["id"]
                             for x in server.store.memory_list(200)))
        server.ai = FakeAI([{
            "action": "update", "id": oldest["id"],
            "fact": "Régi beállítás: műhelylámpa színe zöld."
        }])
        _, body = await self.post(
            "manage", {"utterance": "Javítsd a műhelylámpa színét zöldre"})
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(server.store.db.execute(
            "SELECT fact FROM memories WHERE id=?", (oldest["id"],)
        ).fetchone()[0], "Régi beállítás: műhelylámpa színe zöld.")

    async def test_unknown_id_not_confirmed(self):
        server.ai=FakeAI([{"action":"update","id":999,"fact":"Apa"}])
        _,body=await self.post("manage",{"utterance":"Javítsd az emléket"})
        self.assertEqual(body["status"],"not_found")
    async def test_bulk_delete_never_calls_ai(self):
        server.store.apply([{"action":"add","fact":"Faktum A"},{"action":"add","fact":"Faktum B"}])
        server.ai=FakeAI([{"action":"delete","id":1}])
        _,body=await self.post("manage",{"utterance":"Töröld minden emlékemet"})
        self.assertEqual(body["status"],"blocked")
        self.assertFalse(server.ai.calls)
        self.assertEqual(len(server.store.memory_list()),2)
    async def test_model_returns_two_deletes_blocked(self):
        server.store.apply([{"action":"add","fact":"Faktum A"},{"action":"add","fact":"Faktum B"}])
        server.ai=FakeAI([{"action":"delete","id":1},{"action":"delete","id":2}])
        _,body=await self.post("manage",{"utterance":"Töröld a Faktum A emléket"})
        self.assertEqual(body["status"],"not_found")
        self.assertEqual(len(server.store.memory_list()),2)
    async def test_model_error_is_not_success(self):
        server.ai=FakeAI(error=RuntimeError("synthetic"))
        _,body=await self.post("manage",{"utterance":"Jegyezd meg, hogy a tesztállatom neve Maszat"})
        self.assertEqual(body["status"],"error")
        self.assertEqual(server.store.memory_list(),[])
    async def test_elliptical_save_from_same_conversation(self):
        server.store.add_turn("Anya a feleségem.","Értem.","abc")
        server.ai=FakeAI([{"action":"add","fact":"Anya a felhasználó felesége."}])
        _,body=await self.post("manage",{"utterance":"Mentsd el!","conversation_id":"abc"})
        self.assertEqual(body["status"],"confirmed")
        self.assertEqual(server.ai.calls[-1][2],"Anya a feleségem.")
    async def test_elliptical_save_missing_context(self):
        server.store.add_turn("Anya a feleségem.","Értem.","someone-else")
        server.ai=FakeAI([{"action":"add","fact":"Anya a felhasználó felesége."}])
        _,body=await self.post("manage",{"utterance":"Mentsd el!","conversation_id":"abc"})
        self.assertEqual(body["status"],"not_found")
        self.assertFalse(server.ai.calls)
    async def test_elliptical_save_already_stored_is_idempotent(self):
        text = "A műhelyben van egy narancssárga tesztdoboz."
        server.store.apply([{"action": "add", "fact": text}])
        server.store.add_turn(text, "Értem.", "same-session")
        server.ai = FakeAI(operations=[])
        _, body = await self.post("manage", {
            "utterance": "Mentsd el!", "conversation_id": "same-session"})
        self.assertEqual(body["status"], "confirmed")
        self.assertIn("már", body["message"])
        self.assertEqual(len(server.store.memory_list()), 1)
        self.assertFalse(server.ai.calls)

    async def test_no_false_success_on_duplicate(self):
        server.store.apply([{"action":"add","fact":"Maszat"}])
        server.ai=FakeAI([{"action":"add","fact":"Maszat"}])
        _,body=await self.post("manage",{"utterance":"Jegyezd meg, hogy a tesztállatom Maszat"})
        self.assertEqual(body["status"],"confirmed")
        self.assertEqual(len(server.store.memory_list()),1)
    async def test_explicit_commands_not_relearned_on_log(self):
        _,body=await self.post("turn",{"user":"Mentsd el!","assistant":"Tényleg.","conversation_id":"abc"})
        self.assertTrue(body["ok"])
        self.assertFalse(server.store.pending())

    async def test_save_updates_existing_memory_and_reports_actual_action(self):
        server.store.apply([{"action": "add", "fact": "A tesztlaborban 48 voltos tápegység van."},
                            {"action": "add", "fact": "A műhely lámpája kék."}])
        original = next(m for m in server.store.memory_list() if "tesztlabor" in m["fact"])
        server.ai = FakeAI([{"action": "update", "id": original["id"],
                             "fact": "A tesztlaborban 96 voltos tápegység van."}])
        _, body = await self.post("manage", {"utterance":
            "Jegyezd meg, hogy a tesztlaborban mostantól 96 voltos tápegység van."})
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(body["action"], "update")
        rows = {m["id"]: m["fact"] for m in server.store.memory_list()}
        self.assertEqual(rows[original["id"]], "A tesztlaborban 96 voltos tápegység van.")
        self.assertEqual(len(rows), 2)
        self.assertIn("A műhely lámpája kék.", rows.values())

    async def test_two_facts_atomic(self):
        server.ai = FakeAI([{"action": "add", "fact": "Anna kedvence a körte."},
                            {"action": "add", "fact": "Anikó kedvence a szilva."}])
        _, body = await self.post("manage", {"utterance":
            "Jegyezd meg, hogy Anna kedvence a körte, Anikóé a szilva."})
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(len(server.store.memory_list()), 2)

    async def test_invalid_second_operation_does_not_write_first(self):
        server.ai = FakeAI([{"action": "add", "fact": "Első tény."},
                            {"action": "update", "id": 999, "fact": "Második tény."}])
        _, body = await self.post("manage", {"utterance": "Jegyezd meg a két tényt."})
        self.assertEqual(body["status"], "not_found")
        self.assertEqual(server.store.memory_list(), [])

    async def test_batch_rolls_back_on_unique_constraint(self):
        server.store.apply([{"action": "add", "fact": "A"}, {"action": "add", "fact": "B"}])
        rows = {m["fact"]: m["id"] for m in server.store.memory_list()}
        server.ai = FakeAI([{"action": "add", "fact": "C"},
                            {"action": "update", "id": rows["A"], "fact": "B"}])
        _, body = await self.post("manage", {"utterance": "Jegyezd meg a változásokat."})
        self.assertEqual(body["status"], "error")
        self.assertEqual({m["fact"] for m in server.store.memory_list()}, {"A", "B"})

    async def test_noop_update_requests_value(self):
        server.store.apply([{"action":"add","fact":"A raktárban nyolc biztosíték van."}])
        before = server.store.memory_list()
        server.ai = FakeAI([{"action":"update","id":before[0]["id"],"fact":before[0]["fact"]}])
        _, body = await self.post("manage", {"utterance":"Javítsd ki a biztosítékok számát!"})
        self.assertEqual(body["status"], "not_found")
        self.assertIn("új értéket", body["message"])
        self.assertEqual(server.store.memory_list(), before)

    async def test_elliptical_save_exact_existing(self):
        fact = "A próbamérő a fiókban van."
        server.store.apply([{"action":"add","fact":fact}])
        server.store.add_turn(fact, "Rendben.", "same")
        _, body = await self.post("manage", {"utterance":"Jegyezd meg ezt!", "conversation_id":"same"})
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(len(server.store.memory_list()), 1)
        self.assertFalse(server.ai.calls)


    async def test_committed_effects_update_delete_same_id(self):
        before = "A próbakulcs a garázsban van."
        after = "A próbakulcs a kamrában van."
        server.store.apply([{"action":"add","fact":before}])
        mid = server.store.memory_list()[0]["id"]
        server.ai = FakeAI([{"action":"update","id":mid,"fact":after}])
        _, body = await self.post("manage", {"utterance":"Javítsd ki: a próbakulcs a kamrában van!"})
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(body["effects"], [{"action":"update","before":before,"after":after}])
        self.assertEqual(server.store.memory_list()[0]["fact"], after)
        server.ai = FakeAI(reviewed_delete(mid, "próbakulcs"))
        _, body = await self.post("manage", {"utterance":"Töröld a próbakulcs emlékét!"})
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(body["effects"], [{"action":"delete","before":after,"after":None}])
        self.assertEqual(server.store.memory_list(), [])

    async def test_effects_exclude_unchanged_member_of_batch(self):
        server.store.apply([{"action":"add","fact":"A"}, {"action":"add","fact":"B"}])
        ids = {m["fact"]:m["id"] for m in server.store.memory_list()}
        server.ai = FakeAI([{"action":"update","id":ids["A"],"fact":"A"},
                            {"action":"update","id":ids["B"],"fact":"C"}])
        _, body = await self.post("manage", {"utterance":"Javítsd ki a két adatot!"})
        self.assertEqual(body["status"], "confirmed")
        self.assertEqual(body["effects"], [{"action":"update","before":"B","after":"C"}])
        self.assertEqual({m["fact"] for m in server.store.memory_list()}, {"A","C"})

    async def test_failed_transaction_never_emits_effects(self):
        server.store.apply([{"action":"add","fact":"A"}, {"action":"add","fact":"B"}])
        ids = {m["fact"]:m["id"] for m in server.store.memory_list()}
        server.ai = FakeAI([{"action":"update","id":ids["A"],"fact":"B"}])
        _, body = await self.post("manage", {"utterance":"Javítsd ki az emléket!"})
        self.assertEqual(body["status"], "error")
        self.assertNotIn("effects", body)
        self.assertEqual({m["fact"] for m in server.store.memory_list()}, {"A","B"})


    async def test_history_mask_ids_validated_at_authenticated_bridge(self):
        class RecallAI:
            def __init__(self):
                self.calls = []
            async def search_terms(self, query):
                self.calls.append("search")
                return ["próbakulcs"]
            async def recall(self, query, turns, memories, active_history=None):
                self.calls.append(("recall", active_history))
                return {"turn_ids": [], "memory_ids": [m["id"] for m in memories],
                        "obsolete_history_ids": [1, 2, 2, 3, 99, True, "2"]}
        server.store.apply([{"action":"add","fact":"A próbakulcs a kamrában van."}])
        server.ai = RecallAI()
        history = [{"id":1,"role":"user","text":"Hol volt a próbakulcs?"},
                   {"id":2,"role":"assistant","text":"A garázsban keresd."},
                   {"id":3,"role":"tool_result","text":"not eligible"},
                   {"id":4,"role":"assistant","text":"x"*501}]
        status, body = await self.post("recall", {"query":"Hol van a próbakulcs?",
                                                  "active_history":history})
        self.assertEqual(status, 200)
        self.assertIn("Fact: A próbakulcs a kamrában van.", body["context"])
        self.assertEqual(body["obsolete_history_ids"], [2])
        self.assertEqual(server.ai.calls, ["search", ("recall", history[:2])])
        server.ai.calls.clear()
        _, body = await self.post("recall", {"query":"Hol volt korábban a próbakulcs?",
                                              "active_history":history})
        self.assertEqual(body["obsolete_history_ids"], [])
        self.assertEqual(server.ai.calls, ["search", ("recall", None)])

    async def test_empty_current_ownership_does_not_add_model_call(self):
        class EmptyAI:
            async def search_terms(self, query):
                return ["próbaműszer"]
            async def recall(self, *args, **kwargs):
                raise AssertionError("Empty ownership must skip selection")
        server.ai = EmptyAI()
        _, body = await self.post("recall", {"query":"Milyen próbaműszerem van?",
                 "active_history":[{"id":1,"role":"assistant","text":"Régi műszer."}]})
        self.assertTrue(body["context"].startswith("CURRENT OWNERSHIP LOOKUP."))
        self.assertEqual(body["obsolete_history_ids"], [])

    async def test_response_lost_after_commit_replay_after_restart(self):
        from aiohttp import ClientConnectionError
        from uuid import uuid4
        payload = {"operation_id": uuid4().hex, "utterance": "Jegyezd meg, hogy a sálam lila."}
        server.ai = FakeAI([{"action": "add", "fact": "A sálam lila."}])
        async def lose_reply(request):
            response = await server.manage(request)
            request.transport.abort()
            return response
        app = web.Application(middlewares=[server.authorization])
        app.router.add_post("/bridge/manage", lose_reply)
        async with TestClient(TestServer(app)) as lost:
            with self.assertRaises(ClientConnectionError):
                await lost.post("/bridge/manage", json=payload,
                                headers={"X-Recall-Token": server.token})
        original = server.store.memory_list()
        self.assertEqual(len(original), 1)
        server.store.db.close()
        server.store = Store(os.path.join(self.temp.name, "test.sqlite3"))
        server.ai.operations = [{"action": "add", "fact": "Másik adat."}]
        _, result = await self.post("manage", payload)
        self.assertEqual(len(server.ai.calls), 1)
        self.assertEqual(result["operation_id"], payload["operation_id"])
        self.assertTrue(result["replayed"])
        self.assertEqual(result["status"], "confirmed")
        _, conflict = await self.post("manage", dict(payload, utterance="Jegyezd meg, hogy a sálam kék."))
        self.assertEqual(conflict["status"], "error")
        self.assertEqual(server.store.memory_list(), original)
        self.assertEqual(len(server.ai.calls), 1)

    async def test_simultaneous_legacy_retry(self):
        server.ai = FakeAI([{"action": "add", "fact": "A sálam lila."}])
        payload = {"utterance": "Jegyezd meg, hogy a sálam lila.", "conversation_id": "chat"}
        results = await asyncio.gather(*(self.post("manage", payload) for _ in range(2)))
        self.assertEqual(len(server.ai.calls), 1)
        self.assertEqual(len({result["operation_id"] for _, result in results}), 1)
        self.assertEqual(sum(bool(result.get("replayed")) for _, result in results), 1)

    async def test_delete_legacy_replay_after_restart(self):
        server.store.apply([dict(action="add", fact="A sálam lila.")])
        payload = {"utterance": "Felejts el mindent a sálamról!"}
        server.ai = FakeAI()
        server.ai.operations = reviewed_delete(1, "sálam")
        _, first = await self.post("manage", payload)
        self.assertEqual(first["status"], "confirmed")
        self.assertFalse(server.store.memory_list())
        server.store.db.close()
        server.store = Store(os.path.join(self.temp.name, "test.sqlite3"))
        _, again = await self.post("manage", payload)
        self.assertEqual(first["operation_id"], again["operation_id"])
        self.assertTrue(again["replayed"])
        self.assertEqual(len(server.ai.calls), 1)
        self.assertNotIn("lila", str(again))

    async def test_rollback_removes_receipt_and_fact(self):
        def expire():
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            server.store.apply_confirmed_batch(
                [dict(action="add", fact="A sálam lila.")], before_commit=expire,
                receipt=("test", b"test", False, "add", "OK"))
        self.assertIsNone(server.store.edit_receipt("test", b"test"))
        self.assertFalse(server.store.memory_list())
