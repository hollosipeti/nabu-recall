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
    async def test_room_fast_paths_skip_both_memory_api_calls(self):
        class NoAI:
            def __init__(self):
                self.calls=[]
            async def search_terms(self, query):
                self.calls.append("search")
                raise AssertionError("Unexpected search")
            async def recall(self, *args, **kwargs):
                self.calls.append("recall")
                raise AssertionError("Unexpected recall")
        server.ai=NoAI()
        for query in ("Hány fok van a garázsban?", "Kapcsold fel a garázsban a lámpát!", "Kapcsold le a konyhában a világítást!"):
            status, body=await self.post("recall", {"query":query})
            self.assertEqual(status,200)
            self.assertEqual(body,{"context":""})
        self.assertEqual(server.ai.calls,[])

    async def test_mixed_and_history_keep_semantic_recall(self):
        class RecordingAI:
            def __init__(self):
                self.calls=[]
            async def search_terms(self, query):
                self.calls.append("search")
                return ["próbadoboz"]
            async def recall(self, query, turns, memories, **kwargs):
                self.calls.append("recall")
                return {"memory_ids":[m["id"] for m in memories],"turn_ids":[]}
        server.store.apply([{"action":"add","fact":"A próbadoboz piros."}])
        server.ai=RecordingAI()
        for query in ("Hány fok van a garázsban és milyen teát szeretek?", "Kapcsold fel a kedvenc lámpámat!", "Hány fok volt korábban a garázsban?"):
            server.ai.calls.clear()
            status, body=await self.post("recall", {"query":query})
            self.assertEqual(status,200)
            self.assertEqual(server.ai.calls,["search","recall"])
            self.assertIn("A próbadoboz piros.",body["context"])

    async def test_confirmed_change_survives_selector_omission(self):
        class SelectOld:
            async def search_terms(self, query):
                return ["kalapács"]
            async def recall(self, query, turns, memories, **kwargs):
                return {"turn_ids":[old_id], "memory_ids":[]}
        old_id = server.store.add_turn("Van egy piros nyelű kalapácsom a garázsban.", "Értem.")
        change_id = server.store.add_turn("Töröld a piros nyelű kalapáccsal kapcsolatos tartós emlékedet!", "A kért tartós emléket töröltem.")
        server.store.add_turn("Töröld a tesztkulcs emlékét!", "A kért tartós emléket töröltem.")
        server.store.add_turn("Töröld a kalapács emlékét!", "Nem sikerült egyértelműen azonosítani az emléket.")
        server.ai = SelectOld()
        status, body = await self.post("recall", {"query":"Hol van a piros nyelű kalapácsom?"})
        self.assertEqual(status, 200)
        self.assertIn("CONFIRMED HISTORICAL MEMORY CHANGES", body["context"])
        self.assertIn(f"journal ID {change_id}", body["context"])
        self.assertNotIn("tesztkulcs", body["context"])
        self.assertNotIn("Nem sikerült", body["context"])
        self.assertIn("Van egy piros nyelű kalapácsom", body["context"])
        status, body = await self.post("recall", {"query":"Mit mondtam korábban a kalapácsomról?"})
        self.assertEqual(status, 200)
        self.assertNotIn("CONFIRMED HISTORICAL MEMORY CHANGES", body["context"])
        self.assertIn("Van egy piros nyelű kalapácsom", body["context"])

    async def test_auth(self):
        status,_=await self.post("manage",{"utterance":"Töröld mindet"},False)
        self.assertEqual(status,401)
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
        server.ai = FakeAI([{"action":"delete","id":mid}])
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
