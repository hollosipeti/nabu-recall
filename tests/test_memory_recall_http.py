"""Bridge recall chooses historic, relevant durable facts across the full table."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nabu_recall"))
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from store import Store

db_home = tempfile.TemporaryDirectory()
os.environ["DB_PATH"] = os.path.join(db_home.name, "server-import.sqlite3")
import server


class FakeRecallAI:
    async def search_terms(self, query):
        return ["Reolink"]

    async def recall(self, query, turns, memories):
        selected = next(
            (x["id"] for x in memories if "Reolink" in x["fact"]), None
        )
        return {"turn_ids": [], "memory_ids": [selected] if selected else []}


class HistoricalRecallTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (server.store, server.ai, server.token)
        server.store = Store(Path(self.tmp.name) / "data.sqlite3")
        server.ai = FakeRecallAI()
        server.token = "test-bridge-token"
        app = web.Application(middlewares=[server.authorization])
        app.router.add_post("/bridge/recall", server.recall)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()

    async def asyncTearDown(self):
        await self.client.close()
        server.store.db.close()
        server.store, server.ai, server.token = self.old
        self.tmp.cleanup()

    async def test_two_distinct_durable_identifier_facts_both_reach_context(self):
        """Even if AI picks one memory, structured recall includes the other."""
        class FirstOnlyAI:
            async def search_terms(self, query):
                return ["Apa", "taj", "személyi"]
            async def recall(self, query, turns, memories):
                picked = next(x for x in memories if "TAJ" in x["fact"])
                return {"turn_ids": [], "memory_ids": [picked["id"]]}

        server.ai = FirstOnlyAI()
        server.store.apply([
            {"action": "add", "fact": "Apa (Peti) TAJ száma 123456789."},
            {"action": "add", "fact": "Apa személyi igazolvány száma: 111222AB."},
            {"action": "add", "fact": "Anya (Betti) személyi igazolvány száma: 222333CD."},
        ])
        response = await self.client.post(
            "/bridge/recall",
            json={"query": "Mi apa TAJ-száma és személyi igazolvány száma?"},
            headers={"X-Recall-Token": "test-bridge-token"}
        )
        self.assertEqual(response.status, 200)
        data = (await response.json())["context"]
        self.assertIn("123456789", data)
        self.assertIn("111222AB", data)
        self.assertNotIn("222333CD", data)

    async def test_unrelated_multiword_identity_is_filtered_out(self):
        """An LLM shortlist selecting a shared surname must not leak another ID."""
        class WrongPickAI:
            async def search_terms(self, query):
                return ["Teszt", "TAJ"]
            async def recall(self, query, turns, memories):
                return {"turn_ids": [], "memory_ids": [m["id"] for m in memories]}

        server.ai = WrongPickAI()
        server.store.apply([
            {"action": "add", "fact": "Teszt Béla TAJ száma 123456789."},
            {"action": "add", "fact": "Teszt Gábor TAJ száma 987654321."},
        ])
        response = await self.client.post(
            "/bridge/recall", json={"query": "Mi Teszt Géza TAJ-száma?"},
            headers={"X-Recall-Token": "test-bridge-token"}
        )
        self.assertEqual(response.status, 200)
        context = (await response.json())["context"]
        self.assertNotIn("123456789", context)
        self.assertNotIn("987654321", context)

    async def test_yesterday_recall_excludes_today_and_timeless_facts(self):
        """The assistant may not turn today's conversation into yesterday's."""
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from unittest.mock import patch
        tz = ZoneInfo("Europe/Budapest")
        today = int(datetime(2026, 11, 24, 8, 0, tzinfo=tz).timestamp())
        yesterday = int(datetime(2026, 11, 23, 9, 0, tzinfo=tz).timestamp())
        yesterday_id = server.store.add_turn(
            "Tegnap a műhelyben piros doboz volt.", "Értem.",
            created=yesterday)
        server.store.add_turn(
            "A műhelyben narancssárga doboz van.", "Értem.",
            created=today)
        server.store.apply([
            {"action": "add", "fact": "A műhelyben narancssárga doboz van."}
        ])
        class AllSelectingAI:
            async def search_terms(self, query):
                return ["doboz"]
            async def recall(self, query, turns, memories):
                return {"turn_ids": [t["id"] for t in turns],
                        "memory_ids": [m["id"] for m in memories]}
        server.ai = AllSelectingAI()
        day_begin = int(datetime(2026, 11, 23, 0, 0, tzinfo=tz).timestamp())
        day_end = int(datetime(2026, 11, 24, 0, 0, tzinfo=tz).timestamp())
        with patch.object(server, "journal_window", return_value=(day_begin, day_end)):
            response = await self.client.post(
                "/bridge/recall",
                json={"query": "Mit mondtam tegnap a dobozról?"},
                headers={"X-Recall-Token": "test-bridge-token"})
        result = (await response.json())["context"]
        self.assertIn("Tegnap a műhelyben piros", result)
        self.assertNotIn("narancssárga", result)
        self.assertNotIn("Fact:", result)

    async def test_current_preference_update_overrides_old_journal(self):
        """Do not treat old conversation answers as current authoritative data."""
        class AllAI:
            async def search_terms(self, query):
                return ["Orion", "kedvenc", "gyümölcse"]
            async def recall(self, query, turns, memories):
                return {"turn_ids": [row["id"] for row in turns],
                        "memory_ids": [row["id"] for row in memories]}
        server.ai = AllAI()
        old_fact = "Teszt Orion kedvenc gyümölcse az alma."
        revised_fact = "Teszt Orion kedvenc gyümölcse a barack."
        server.store.add_turn(
            "Jegyezd meg, hogy Teszt Orion kedvenc gyümölcse az alma.",
            "Megjegyeztem.")
        server.store.apply([{"action": "add", "fact": old_fact}])
        memory = server.store.memory_list()[0]
        server.store.apply_confirmed(
            {"action": "update", "id": memory["id"], "fact": revised_fact})
        response = await self.client.post(
            "/bridge/recall", json={"query": "Mi Teszt Orion kedvenc gyümölcse?"},
            headers={"X-Recall-Token": "test-bridge-token"})
        self.assertEqual(response.status, 200)
        context = (await response.json())["context"]
        self.assertIn("barack", context)
        self.assertNotIn("alma", context)
        self.assertNotIn("Previous conversation", context)
        # The 45-day journal remains untouched and is available for history.
        self.assertEqual(len(server.store.recent_turns()), 1)

    async def test_deleted_preference_does_not_reappear_from_old_turns(self):
        class AllAI:
            async def search_terms(self, query):
                return ["Orion"]
            async def recall(self, query, turns, memories):
                return {"turn_ids": [row["id"] for row in turns],
                        "memory_ids": [row["id"] for row in memories]}
        server.ai = AllAI()
        server.store.add_turn(
            "Teszt Orion kedvenc gyümölcse az alma.",
            "Teszt Orion kedvenc gyümölcse az alma.")
        response = await self.client.post(
            "/bridge/recall", json={"query": "Mi Teszt Orion kedvenc gyümölcse?"},
            headers={"X-Recall-Token": "test-bridge-token"})
        context = (await response.json())["context"]
        self.assertIn("NO CURRENT FACT STORED", context)
        self.assertNotIn("alma", context)
        self.assertNotIn("Previous conversation", context)
        self.assertEqual(len(server.store.recent_turns()), 1)

    async def test_generic_agenda_skips_all_memory_ai(self):
        class NoAI:
            async def search_terms(self, query):
                raise AssertionError('AI must not run')
        server.ai = NoAI()
        response = await self.client.post('/bridge/recall', json={'query':'Milyen események lesznek decemberben?'}, headers={'X-Recall-Token':'test-bridge-token'})
        self.assertEqual(await response.json(), {'context':''})

    async def test_unique_named_preference_needs_no_ai(self):
        class NoAI:
            async def search_terms(self, query):
                raise AssertionError("Unexpected AI call")
        server.ai = NoAI()
        server.store.apply([{"action":"add","fact":"Teszt Orion kedvenc gyümölcse a barack."}])
        response = await self.client.post("/bridge/recall", json={"query":"Mi Teszt Orion kedvenc gyümölcse?"}, headers={"X-Recall-Token":"test-bridge-token"})
        self.assertIn("barack", (await response.json())["context"])

    async def test_old_fact_is_recalled_beyond_latest_200(self):
        server.store.apply([{
            "action": "add",
            "fact": "A Reolink kamera a garázs fölött van."
        }])
        oldest = server.store.memory_list()[0]["id"]
        for i in range(500):
            server.store.apply([{
                "action": "add", "fact": "Egyedi villany mérőadat %06d" % i
            }])
        self.assertNotIn(oldest, [
            m["id"] for m in server.store.memory_list(200)
        ])
        response = await self.client.post(
            "/bridge/recall",
            json={"query": "Hol van a Reolink kamera?"},
            headers={"X-Recall-Token": "test-bridge-token"}
        )
        self.assertEqual(response.status, 200)
        payload = await response.json()
        self.assertIn("Reolink kamera a garázs fölött", payload["context"])

    async def test_current_ownership_after_historical_readback(self):
        class AllAI:
            async def search_terms(self, query):
                return ["multiméter", "Fluke"]
            async def recall(self, query, turns, memories):
                return {"turn_ids": [t["id"] for t in turns],
                        "memory_ids": [m["id"] for m in memories]}
        server.ai = AllAI()
        server.store.add_turn("A multiméterem Fluke 179.", "Értem.")
        server.store.apply([{"action":"add", "fact":"A multiméter Fluke 179."}])
        server.store.remove_memory(server.store.memory_list()[0]["id"])
        headers = {"X-Recall-Token":"test-bridge-token"}
        async def recall(query):
            response = await self.client.post("/bridge/recall", json={"query":query}, headers=headers)
            self.assertEqual(response.status, 200)
            return (await response.json())["context"]
        history = await recall("Milyen multiméterem volt korábban?")
        self.assertIn("Fluke 179", history)
        server.store.add_turn("Milyen multiméterem volt korábban?", "Fluke 179.")
        for query in ("Milyen multiméterem van jelenleg?", "Milyen multiméterem van?"):
            context = await recall(query)
            self.assertNotIn("Fluke 179", context)
            self.assertIn("CURRENT OWNERSHIP LOOKUP", context)
        self.assertEqual(server.store.memory_list(), [])
        self.assertEqual(len(server.store.recent_turns()), 2)
        server.store.apply([{"action":"add", "fact":"A multiméter Brymen BM869s."}])
        context = await recall("Milyen multiméterem van most?")
        self.assertIn("Brymen BM869s", context)
        self.assertNotIn("Fluke 179", context)

    async def test_current_ownership_without_candidates_has_explicit_context(self):
        class NoSelectionAI:
            async def search_terms(self, query):
                return ["multiméter"]
            async def recall(self, query, turns, memories):
                raise AssertionError("No candidates; selection unnecessary")
        server.ai = NoSelectionAI()
        response = await self.client.post("/bridge/recall",
            json={"query":"Milyen multiméterem van jelenleg?"},
            headers={"X-Recall-Token":"test-bridge-token"})
        context = (await response.json())["context"]
        self.assertIn("CURRENT OWNERSHIP LOOKUP", context)
        self.assertIn("unknown", context)

    def test_ownership_filter_is_narrow(self):
        from current_facts import current_ownership_question
        for query in ("Milyen autóm van?", "Milyen multimétereim vannak?", "Hány műszerem van jelenleg?", "Milyen multiméterem van most?"):
            with self.subTest(query=query):
                self.assertTrue(current_ownership_question(query))
        for query in ("Milyen autóm volt korábban?", "Milyen multiméterem van, és mi van a naptárban?",
                      "Milyen multiméterem van és kapcsold fel a lámpát!", "Milyen programom van holnap?",
                      "Milyen idő van?", "Mit mondtam tegnap a multiméteremről?"):
            with self.subTest(query=query):
                self.assertFalse(current_ownership_question(query))


    async def test_explicit_unknown_current_attribute_preserves_journal_and_call_count(self):
        from unittest.mock import AsyncMock
        server.store.apply([
            {"action":"add", "fact":"A kék műszerdoboz a garázsban van."},
            {"action":"add", "fact":"A próbalámpa elemei a kamrában vannak."},
        ])
        server.store.add_turn("Milyen színű a próbalámpa?", "Kék.")
        server.ai.search_terms = AsyncMock(return_value=["próbalámpa", "műszerdoboz"])
        server.ai.recall = AsyncMock(return_value={
            "memory_ids":[], "turn_ids":[], "unknown_current_fact":True})
        response = await self.client.post("/bridge/recall",
            json={"query":"Milyen színű a próbalámpa?"},
            headers={"X-Recall-Token":"test-bridge-token"})
        self.assertEqual(response.status, 200)
        context = (await response.json())["context"]
        self.assertIn("NO SUPPORTED CURRENT MEMORY ANSWER", context)
        self.assertNotIn("kék", context.casefold())
        self.assertEqual(len(server.store.recent_turns()), 1)
        self.assertEqual(len(server.store.memory_list()), 2)
        server.ai.search_terms.assert_awaited_once()
        server.ai.recall.assert_awaited_once()

    async def test_unknown_does_not_override_selected_evidence_or_history(self):
        from unittest.mock import AsyncMock
        server.store.apply([{"action":"add", "fact":"A próbalámpa zöld."}])
        turn = server.store.add_turn("A próbalámpa zöld.", "Értem.")
        mid = server.store.memory_list()[0]["id"]
        server.ai.search_terms = AsyncMock(return_value=["próbalámpa"])
        for query, selection in (
            ("Milyen színű a próbalámpa?", {"memory_ids":[mid], "turn_ids":[], "unknown_current_fact":True}),
            ("Mit mondtam korábban a próbalámpáról?", {"memory_ids":[], "turn_ids":[turn], "unknown_current_fact":True}),
            ("Milyen színű a próbalámpa?", {"memory_ids":[], "turn_ids":[], "unknown_current_fact":"true"}),
            ("Mit mondtam korábban a próbalámpáról?", {"memory_ids":[], "turn_ids":[], "unknown_current_fact":True}),
        ):
            with self.subTest(query=query, selection=selection):
                server.ai.recall = AsyncMock(return_value=selection)
                response = await self.client.post("/bridge/recall", json={"query":query},
                    headers={"X-Recall-Token":"test-bridge-token"})
                self.assertEqual(response.status, 200)
                context = (await response.json())["context"]
                self.assertNotIn("NO SUPPORTED CURRENT MEMORY ANSWER", context)
                if selection["memory_ids"] or selection["turn_ids"]:
                    self.assertIn("zöld", context)

    async def test_unknown_preserves_confirmed_deletion_evidence(self):
        from unittest.mock import AsyncMock
        server.store.add_turn("A próbalámpa kék.", "Értem.")
        server.store.add_turn("Töröld a próbalámpa emlékét!", "A kért tartós emléket töröltem.")
        server.ai.search_terms = AsyncMock(return_value=["próbalámpa"])
        server.ai.recall = AsyncMock(return_value={
            "memory_ids":[], "turn_ids":[], "unknown_current_fact":True})
        response = await self.client.post("/bridge/recall",
            json={"query":"Milyen színű a próbalámpa?"},
            headers={"X-Recall-Token":"test-bridge-token"})
        context = (await response.json())["context"]
        self.assertIn("NO SUPPORTED CURRENT MEMORY ANSWER", context)
        self.assertIn("CONFIRMED HISTORICAL MEMORY CHANGES", context)
        self.assertNotIn("A próbalámpa kék.", context)


    async def test_performance_routes_observe_existing_paths_without_extra_ai(self):
        from unittest.mock import AsyncMock, patch
        from performance import Performance
        metrics = Performance()
        server.ai.search_terms = AsyncMock(return_value=["Reolink"])
        server.ai.recall = AsyncMock(return_value={"memory_ids":[], "turn_ids":[]})
        headers = {"X-Recall-Token":"test-bridge-token"}
        async def recall(query):
            response = await self.client.post("/bridge/recall", json={"query":query}, headers=headers)
            self.assertEqual(response.status,200)
            return await response.json()
        with patch.object(server,"PERFORMANCE",metrics):
            self.assertEqual(await recall("Milyen események lesznek decemberben?"), {"context":""})
            server.store.apply([{"action":"add","fact":"Teszt Orion kedvenc gyümölcse a barack."}])
            self.assertIn("barack",(await recall("Mi Teszt Orion kedvenc gyümölcse?"))["context"])
            self.assertEqual(server.ai.search_terms.await_count,0)
            self.assertEqual(server.ai.recall.await_count,0)
            self.assertEqual(await recall("Hol van a Reolink kamera?"), {"context":""})
            server.store.apply([{"action":"add","fact":"A Reolink kamera a garázs fölött van."}])
            mid = next(x["id"] for x in server.store.memory_list() if "Reolink" in x["fact"])
            server.ai.recall.return_value={"memory_ids":[mid],"turn_ids":[]}
            self.assertIn("Reolink kamera",(await recall("Hol van a Reolink kamera?"))["context"])
            server.ai.recall.return_value={"memory_ids":[],"turn_ids":[]}
            self.assertEqual((await recall("Hol van a Reolink kamera?"))["context"],"")
            server.ai.search_terms.side_effect=RuntimeError("test API failure")
            self.assertEqual((await recall("Hol van a Reolink kamera?"))["warning"],"AI unavailable")
        snapshot = metrics.snapshot()
        for route in ("live_skip","local_preference","no_candidates","selected_context","selected_empty","unavailable"):
            self.assertEqual(snapshot["routes"][route],1,route)
        self.assertEqual(snapshot["stages"]["recall_total"]["count"],6)
        self.assertEqual(server.ai.search_terms.await_count,4)
        self.assertEqual(server.ai.recall.await_count,2)


    async def test_hu_mixed_preference_does_not_skip_other_question(self):
        from unittest.mock import AsyncMock
        server.store.apply([{"action":"add","fact":"Teszt Orion kedvenc gyümölcse a barack."}])
        server.ai.search_terms=AsyncMock(return_value=["Teszt Orion","gyümölcse"])
        server.ai.recall=AsyncMock(return_value={"memory_ids":[],"turn_ids":[]})
        response=await self.client.post("/bridge/recall",json={"query":"Mi Teszt Orion kedvenc gyümölcse, és hány fok van a garázsban?"},headers={"X-Recall-Token":"test-bridge-token"})
        self.assertEqual(response.status,200)
        self.assertNotIn("CURRENT CONFIRMED DURABLE FACTS ONLY", (await response.json())["context"])
        server.ai.recall.assert_awaited_once()

    async def test_hu_yesterday_object_descriptor_does_not_exclude_current_fact(self):
        from unittest.mock import AsyncMock
        server.store.apply([{"action":"add","fact":"A tegnap vett fúróm a garázsban van."}])
        mid=server.store.memory_list()[0]["id"]
        server.ai.search_terms=AsyncMock(return_value=["fúróm"])
        server.ai.recall=AsyncMock(return_value={"memory_ids":[mid],"turn_ids":[]})
        response=await self.client.post("/bridge/recall",json={"query":"Hol van a tegnap vett fúróm?"},headers={"X-Recall-Token":"test-bridge-token"})
        self.assertEqual(response.status,200)
        self.assertIn("garázsban",(await response.json())["context"])
        self.assertEqual(server.ai.recall.await_args.args[2][0]["id"],mid)


    async def test_hu_ambiguous_current_preference_keeps_semantic_selection(self):
        from unittest.mock import AsyncMock
        server.store.apply([
            {"action":"add","fact":"Teszt Orion kedvenc gyümölcse az alma."},
            {"action":"add","fact":"Teszt Orion kedvenc gyümölcse a barack."},
        ])
        server.ai.search_terms=AsyncMock(return_value=["Teszt Orion","gyümölcse"])
        server.ai.recall=AsyncMock(return_value={"memory_ids":[],"turn_ids":[]})
        response=await self.client.post("/bridge/recall",json={"query":"Mi Teszt Orion kedvenc gyümölcse?"},headers={"X-Recall-Token":"test-bridge-token"})
        self.assertEqual(response.status,200)
        self.assertNotIn("CURRENT CONFIRMED DURABLE FACTS ONLY",(await response.json())["context"])
        server.ai.recall.assert_awaited_once()
        self.assertEqual(len(server.ai.recall.await_args.args[2]),2)



if __name__ == "__main__":
    unittest.main()
