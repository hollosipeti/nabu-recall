"""Learning provenance regression with real SQLCipher and a simulated model."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nabu_recall"))
from store import Store
_IMPORT_DB = tempfile.TemporaryDirectory()
os.environ.setdefault("DB_PATH", str(Path(_IMPORT_DB.name) / "import.sqlite3"))
import server


class LearningProvenanceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "test.sqlite3")
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.store.db.close)

    async def run_worker(self, operations):
        class AI:
            async def learn(self, turns, memories):
                return operations
        with patch.object(server, "store", self.store), patch.object(server, "ai", AI()), patch.object(server, "lock", asyncio.Lock()):
            await server.process_pending()

    async def test_distinct_sources_and_skipped_last_turn(self):
        a = self.store.add_turn("A próbadoboz piros.", "Értem.")
        b = self.store.add_turn("A tesztmérő kék.", "Értem.")
        c = self.store.add_turn("Mi van ma a naptárban?", "Nincs esemény.")
        await self.run_worker([
            {"action":"add", "fact":"A próbadoboz piros.", "source_turn":a},
            {"action":"add", "fact":"A tesztmérő kék.", "source_turn":b},
            {"action":"add", "fact":"Ellenőrizetlen forrás.", "source_turn":c},
        ])
        rows = {r["fact"]:r["source_turn"] for r in self.store.memory_list()}
        self.assertEqual(rows, {"A próbadoboz piros.":a, "A tesztmérő kék.":b})
        self.assertEqual(self.store.pending(), [])

    async def test_missing_and_invalid_sources_do_not_write_unattributed_facts(self):
        self.store.add_turn("A próbadoboz piros.", "Értem.")
        self.store.add_turn("A tesztmérő kék.", "Értem.")
        await self.run_worker([
            {"action":"add", "fact":"A próbadoboz piros."},
            {"action":"add", "fact":"A tesztmérő kék.", "source_turn":99999},
            {"action":"add", "fact":"Harmadik tény.", "source_turn":True},
        ])
        self.assertEqual(self.store.memory_list(), [])
        self.assertEqual(self.store.pending(), [])

    async def test_single_learnable_source_ignores_skipped_turn(self):
        a = self.store.add_turn("A próbadoboz piros.", "Értem.")
        self.store.add_turn("Mi van ma a naptárban?", "Nincs esemény.")
        await self.run_worker([{"action":"add", "fact":"A próbadoboz piros."}])
        self.assertEqual(self.store.memory_list()[0]["source_turn"], a)

    async def test_update_changes_source_not_other_memory(self):
        a = self.store.add_turn("A próbadoboz piros.", "Értem.")
        self.store.apply([{"action":"add", "fact":"A próbadoboz piros."}], a)
        self.store.processed([a])
        mid = self.store.memory_list()[0]["id"]
        b = self.store.add_turn("A próbadoboz zöld lett.", "Értem.")
        c = self.store.add_turn("A tesztmérő kék.", "Értem.")
        await self.run_worker([
            {"action":"update", "id":mid, "fact":"A próbadoboz zöld.", "source_turn":b},
            {"action":"add", "fact":"A tesztmérő kék.", "source_turn":c}
        ])
        rows = {r["id"]:r for r in self.store.memory_list()}
        self.assertEqual(rows[mid]["source_turn"], b)
        self.assertEqual(rows[mid]["fact"], "A próbadoboz zöld.")
        self.assertEqual(len(rows), 2)

    async def test_explicit_invalid_source_never_becomes_an_authorized_write(self):
        a=self.store.add_turn("A próbadoboz piros.","Értem.")
        b=self.store.add_turn("Ne töröld a tesztkulcs emlékét!","A tesztkulcs a kamrában van.")
        self.store.apply([{"action":"add","fact":"A tesztkulcs a garázsban van."}])
        mid=self.store.memory_list()[0]["id"]
        await self.run_worker([
            {"action":"add","fact":"A próbadoboz piros.","source_turn":a},
            {"action":"add","fact":"A tesztkulcs a kamrában van.","source_turn":b},
            {"action":"update","id":mid,"fact":"A tesztkulcs a padláson van.","source_turn":99999},
            {"action":"delete","id":mid,"source_turn":a},
        ])
        self.assertEqual({r["fact"] for r in self.store.memory_list()},
                         {"A próbadoboz piros.","A tesztkulcs a garázsban van."})
        self.assertEqual(self.store.pending(),[])
        self.assertEqual(self.store.statistics()["turns"],2)

    async def test_learning_model_receives_user_assertions_only(self):
        from ai import AI
        from unittest.mock import AsyncMock
        a=self.store.add_turn("A próbadoboz piros.","A tesztkulcs a padláson van.")
        self.store.add_turn("Ugye a tesztkulcs a kamrában van","Igen, a kamrában.")
        self.store.add_turn("Ne jegyezd meg, hogy a mérő kék!","Rendben.")
        model=AI("synthetic")
        model.json_answer=AsyncMock(return_value={"operations":[
            {"action":"add","fact":"A próbadoboz piros.","source_turn":a}]})
        with patch.object(server,"store",self.store),patch.object(server,"ai",model),patch.object(server,"lock",asyncio.Lock()):
            await server.process_pending()
        model.json_answer.assert_awaited_once()
        payload=model.json_answer.await_args.args[1]
        self.assertEqual(payload["turns"],[{"id":a,"user_text":"A próbadoboz piros."}])
        self.assertEqual([r["fact"] for r in self.store.memory_list()],["A próbadoboz piros."])
        self.assertEqual(self.store.pending(),[])

    async def test_processed_explicit_command_is_not_replayed_and_pending_delete_is_not_authorized(self):
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, Mock
        self.store.apply([{"action":"add","fact":"A próbakulcs kék."}])
        mid=self.store.memory_list()[0]["id"]
        model=SimpleNamespace(learn=AsyncMock(return_value=[{"action":"delete","id":mid}]))
        async def log(user,assistant):
            return await server.log_turn(SimpleNamespace(json=AsyncMock(return_value={
                "user":user,"assistant":assistant,"conversation_id":"synthetic"})))
        with patch.object(server,"store",self.store),patch.object(server,"ai",model),patch.object(server,"lock",asyncio.Lock()),patch.object(server,"schedule_learning",Mock()):
            await log("Jegyezd meg, hogy a próbakulcs kék.","Megjegyeztem.")
            self.assertEqual(self.store.pending(),[])
            self.store.add_turn("Töröld a próbakulcsról szóló emléket!","Régi feldolgozatlan kérés.")
            await server.process_pending()
        model.learn.assert_not_awaited()
        self.assertEqual([r["fact"] for r in self.store.memory_list()],["A próbakulcs kék."])
        self.assertEqual(self.store.pending(),[])
        self.assertEqual(self.store.statistics()["turns"],2)

    async def test_single_assertion_cannot_relabel_explicitly_invalid_source(self):
        a=self.store.add_turn("A próbadoboz piros.","Értem.")
        await self.run_worker([
            {"action":"add","fact":"A próbadoboz piros.","source_turn":a},
            {"action":"add","fact":"Érvénytelen forrású állítás.","source_turn":99999},
            {"action":"add","fact":"Ismeretlen forrású állítás.","source_turn":None},
            {"action":"add","fact":"Logikai értékű forrás.","source_turn":True},
        ])
        self.assertEqual([(r["fact"],r["source_turn"]) for r in self.store.memory_list()],
                         [("A próbadoboz piros.",a)])
        self.assertEqual(self.store.pending(),[])

    async def test_old_pending_assertion_cannot_reverse_confirmed_explicit_change(self):
        import json
        from types import SimpleNamespace
        from unittest.mock import AsyncMock
        old_fact="A próbamérő a műhelyben van."
        new_fact="A próbamérő a kamrában van."
        independent="A szerelődoboz fedelének színe zöld."
        for action in ("update", "delete"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as tmp:
                store=Store(Path(tmp)/"lifecycle.sqlite3")
                try:
                    store.apply([{"action":"add","fact":old_fact}])
                    mid=store.memory_list()[0]["id"]
                    stale=store.add_turn(old_fact,"Értem.","synthetic")
                    fresh=store.add_turn(independent,"Értem.","synthetic")
                    change={"action":action,"id":mid}
                    if action=="update":
                        change["fact"]=new_fact
                    async def learn(turns, memories):
                        operations=[]
                        for turn in turns:
                            if turn["id"]==stale:
                                # Reproduce an old pending fact resurfacing.
                                op={"action":"update","id":mid} if action=="update" else {"action":"add"}
                                operations.append({**op,"fact":old_fact,"source_turn":stale})
                            elif turn["id"]==fresh:
                                operations.append({"action":"add","fact":independent,"source_turn":fresh})
                        return operations
                    model=SimpleNamespace(manage=AsyncMock(return_value=[change]),learn=AsyncMock(side_effect=learn))
                    text=("Javítsd a próbamérő helyéről szóló emléket, most a kamrában van!"
                          if action=="update" else "Töröld a próbamérő helyéről szóló emléket!")
                    with patch.object(server,"store",store),patch.object(server,"ai",model),patch.object(server,"lock",asyncio.Lock()):
                        response=await server.manage(SimpleNamespace(json=AsyncMock(return_value={"utterance":text,"conversation_id":"synthetic"})))
                        self.assertEqual(json.loads(response.text)["status"],"confirmed")
                        await server.process_pending()
                    expected={independent}
                    if action=="update":
                        expected.add(new_fact)
                    self.assertEqual({row["fact"] for row in store.memory_list()},expected)
                    self.assertEqual(store.pending(),[])
                    self.assertEqual(store.statistics()["turns"],2)
                    self.assertEqual(store.memory_search(["szerelődoboz"])[0]["source_turn"],fresh)
                finally:
                    store.db.close()

    async def test_learning_updates_follow_source_order_not_model_output_order(self):
        old=self.store.add_turn("A próbamérő a műhelyben van.","Értem.")
        self.store.apply([{"action":"add","fact":"A próbamérő a műhelyben van."}],old)
        self.store.processed([old])
        mid=self.store.memory_list()[0]["id"]
        earlier=self.store.add_turn("A próbamérő átkerült a kamrába.","Értem.")
        later=self.store.add_turn("Most már a próbamérő a padláson van.","Értem.")
        await self.run_worker([
            {"action":"update","id":mid,"fact":"A próbamérő a padláson van.","source_turn":later},
            {"action":"update","id":mid,"fact":"A próbamérő a kamrában van.","source_turn":earlier},
        ])
        self.assertEqual([(r["fact"],r["source_turn"]) for r in self.store.memory_list()],
                         [("A próbamérő a padláson van.",later)])
        self.assertEqual(self.store.pending(),[])

    async def test_exact_pending_suppression_is_atomic_and_does_not_consume_new_assertions(self):
        fact="A szervizdoboz a pincében van."
        replacement="A szervizdoboz a garázsban van."
        self.store.apply([{"action":"add","fact":fact}])
        mid=self.store.memory_list()[0]["id"]
        stale=self.store.add_turn(fact,"Értem.")
        compound=self.store.add_turn(fact+" A fedél kék.","Értem.")
        self.assertEqual(self.store.apply_confirmed_batch([{"action":"update","id":mid,"fact":fact}]),0)
        self.assertEqual([r["id"] for r in self.store.pending()],[stale,compound])
        # Failure of a later write rolls back both the earlier change and
        # its pending acknowledgement.
        with self.assertRaises(ValueError):
            self.store.apply_confirmed_batch([
                {"action":"update","id":mid,"fact":replacement},
                {"action":"delete","id":999999},
            ])
        self.assertEqual(self.store.memory_list()[0]["fact"],fact)
        self.assertEqual([r["id"] for r in self.store.pending()],[stale,compound])
        self.assertEqual(self.store.apply_confirmed_batch([{"action":"delete","id":mid}]),1)
        self.assertEqual([r["id"] for r in self.store.pending()],[compound])
        self.assertEqual(self.store.statistics()["turns"],2)
        # A fresh user assertion AFTER deletion is new authorization.
        fresh=self.store.add_turn(fact,"Értem.")
        await self.run_worker([
            {"action":"add","fact":"A szervizdoboz fedele kék.","source_turn":compound},
            {"action":"add","fact":fact,"source_turn":fresh},
        ])
        self.assertEqual({r["fact"]:r["source_turn"] for r in self.store.memory_list()},
                         {fact:fresh,"A szervizdoboz fedele kék.":compound})
        self.assertEqual(self.store.pending(),[])
