"""Real APP handler + encrypted temporary DB + real gateway HTTP transport.

Provider responses are mocked; no HA instance or cloud credentials required.
"""
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web, ClientSession, ClientResponseError
from aiohttp.test_utils import TestServer

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"nabu_recall"))

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

TEXT="A próbamérőm most a garázsban van, javítsd ki a helyét!"
OLD="A próbamérőm a kamrában van, kék színű."
NEW="A próbamérőm a garázsban van, kék színű."

class IntentPreviewHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        with patch.dict(os.environ,{"DB_PATH":str(Path(self.temp.name)/"test.sqlite3"),
                                   "BRIDGE_TOKEN":"synthetic-token","OPENAI_API_KEY":"","NR_SEMANTIC_MEMORY":"false"}):
            self.server=load("intent_preview_test_server",ROOT/"nabu_recall/server.py")
        self.addCleanup(self.server.store.db.close)
        self.server.store.apply_confirmed_batch([{"action":"add","fact":OLD}])
        self.record=self.server.store.memory_list()[0]
        self.raw={"plan":{"decision":"plan","operations":[
            {"domain":"memory","action":"update","evidence":TEXT,"target":"próbamérőm",
             "value":"garázs","time_expression":None,"recipient":None,"condition":None}],
            "question":None},"memory_changes":[{"operation_index":0,"action":"update",
                "id":self.record["id"],"fact":NEW}]}
        self.ai=SimpleNamespace(json_answer=AsyncMock(return_value=self.raw), manage=AsyncMock(return_value=[]))
        self.server.ai=self.ai
        # Use the actual registered route and middleware without starting the
        # unrelated dashboard server or periodic learning worker.
        app=web.Application(middlewares=[self.server.authorization])
        for route_path in ("/bridge/intent_preview","/bridge/manage","/bridge/semantic_turn","/bridge/recall","/bridge/turn"):
            registered=next(r for r in self.server.app.router.routes()
                            if r.method=="POST" and r.resource.canonical==route_path)
            app.router.add_post(route_path,registered.handler)
        self.http=TestServer(app)
        await self.http.start_server()
        self.addAsyncCleanup(self.http.close)
        self.session=ClientSession()
        self.addAsyncCleanup(self.session.close)
        gateway=load("intent_preview_test_gateway",ROOT/"custom_components/nabu_recall/gateway.py")
        self.bridge=gateway.Bridge(self.session,str(self.http.make_url("/")),"synthetic-token")
        self.gateway=gateway

    async def test_real_transport_and_candidate_selection_no_write(self):
        result=await self.bridge.intent_preview(TEXT)
        self.assertEqual(result["status"],"preview")
        self.assertEqual(result["route"],"memory")
        self.assertFalse(result["authorization"])
        self.assertEqual(result["memory_proposals"],[{"action":"update","id":self.record["id"],"fact":NEW}])
        self.ai.json_answer.assert_awaited_once()
        candidates=self.ai.json_answer.call_args.args[1]["existing_memories"]
        self.assertEqual(candidates,[{"id":self.record["id"],"fact":OLD}])
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    async def test_authentication(self):
        bad=self.gateway.Bridge(self.session,str(self.http.make_url("/")),"bad-token")
        with self.assertRaises(ClientResponseError) as ctx:
            await bad.intent_preview(TEXT)
        self.assertEqual(ctx.exception.status,401)
        self.ai.json_answer.assert_not_awaited()

    async def test_invalid_input_never_calls_provider(self):
        for payload in [{"utterance":""},{"utterance":1},{"utterance":TEXT,"commit":True}]:
            with self.assertRaises(ClientResponseError) as ctx:
                await self.bridge.post("intent_preview",payload)
            self.assertEqual(ctx.exception.status,400)
        self.ai.json_answer.assert_not_awaited()

    async def test_provider_unavailable_no_fallback(self):
        self.server.ai=None
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.intent_preview(TEXT)
        self.assertEqual(ctx.exception.status,503)
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_invalid_plan_no_write(self):
        self.raw["memory_changes"][0]["id"]=999999
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.intent_preview(TEXT)
        self.assertEqual(ctx.exception.status,502)
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_clarify_no_write(self):
        self.ai.json_answer.return_value={"plan":{"decision":"clarify","operations":[],
            "question":"Hová került a próbamérő?"},"memory_changes":[]}
        result=await self.bridge.intent_preview("Javítsd ki a próbamérőm helyét!")
        self.assertEqual(result["route"],"clarify")
        self.assertFalse(result["authorization"])
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_manage_actual_commit_one_call(self):
        self.server.semantic_memory=True
        text="Javítsd ki: a próbamérőm a garázsban van!"
        self.raw["plan"]["operations"][0]["evidence"]=text
        result=await self.bridge.manage(text)
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual(result["effects"],[{"action":"update","before":OLD,"after":NEW}])
        self.assertEqual(self.server.store.memory_list()[0]["fact"],NEW)
        self.ai.json_answer.assert_awaited_once()
        self.ai.manage.assert_not_awaited()

    async def test_default_preserves_old_parser(self):
        self.ai.manage.return_value=[{"action":"update","id":self.record["id"],"fact":NEW}]
        result=await self.bridge.manage("Javítsd ki: a próbamérőm a garázsban van!")
        self.assertEqual(result["status"],"confirmed")
        self.ai.manage.assert_awaited_once()
        self.ai.json_answer.assert_not_awaited()

    async def test_semantic_manage_no_other_domain(self):
        self.server.semantic_memory=True
        text="Javítsd ki: a próbamérőm a garázsban van!"
        self.raw["plan"]["operations"][0]["evidence"]=text
        self.raw["plan"]["operations"].append(
            {"domain":"ha","action":"read","evidence":text,"target":"garázs",
             "value":None,"time_expression":None,"recipient":None,"condition":None})
        result=await self.bridge.manage(text)
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.ai.manage.assert_not_awaited()

    async def test_semantic_manage_no_action_conflict(self):
        self.server.semantic_memory=True
        text="Javítsd ki: a próbamérőm a garázsban van!"
        self.raw["plan"]["operations"][0].update(action="delete",evidence=text)
        self.raw["memory_changes"][0].update(action="delete",fact=None)
        result=await self.bridge.manage(text)
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.ai.manage.assert_not_awaited()

    async def test_semantic_manage_error_never_retries_old_parser(self):
        self.server.semantic_memory=True
        self.ai.json_answer.side_effect=ValueError("Invalid response")
        result=await self.bridge.manage("Javítsd ki: a próbamérőm a garázsban van!")
        self.assertEqual(result["status"],"error")
        self.ai.json_answer.assert_awaited_once()
        self.ai.manage.assert_not_awaited()
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_manage_bulk_policy_before_ai(self):
        self.server.semantic_memory=True
        result=await self.bridge.manage("Töröld az összes emléket!")
        self.assertEqual(result["status"],"blocked")
        self.ai.json_answer.assert_not_awaited()
        self.ai.manage.assert_not_awaited()

    async def test_semantic_manage_clarifies_without_write(self):
        self.server.semantic_memory=True
        self.ai.json_answer.return_value={"plan":{"decision":"clarify","operations":[],
            "question":"Hová került a próbamérő?"},"memory_changes":[]}
        result=await self.bridge.manage("Javítsd ki a próbamérőm helyét!")
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(result["message"],"Hová került a próbamérő?")
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.ai.manage.assert_not_awaited()

    async def test_semantic_turn_fact_first_transaction(self):
        from management import operation_kind
        self.assertIsNone(operation_kind(TEXT))  # Former gate misses this request.
        self.server.semantic_memory=True
        result=await self.bridge.semantic_turn(TEXT,"synthetic-session")
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual(result["effects"],[{"action":"update","before":OLD,"after":NEW}])
        self.assertEqual(self.server.store.memory_list()[0]["fact"],NEW)
        self.assertEqual(self.server.store.pending(),[])
        row=self.server.store.recent_turns(1)[0]
        self.assertEqual(row["user_text"],TEXT)
        self.assertEqual(row["processed"],1)
        self.assertEqual(row["conversation_id"],"synthetic-session")
        self.ai.json_answer.assert_awaited_once()
        self.ai.manage.assert_not_awaited()

    async def test_semantic_turn_disabled(self):
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.semantic_turn(TEXT,"synthetic-session")
        self.assertEqual(ctx.exception.status,503)
        self.ai.json_answer.assert_not_awaited()
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_turn_mixed_cannot_partially_commit(self):
        self.server.semantic_memory=True
        self.raw["plan"]["operations"].append(
            {"domain":"ha","action":"read","evidence":TEXT,"target":"garázs",
             "value":None,"time_expression":None,"recipient":None,"condition":None})
        result=await self.bridge.semantic_turn(TEXT,"synthetic-session")
        self.assertEqual(result,{"status":"advisory","route":"mixed","authorization":False})
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    async def test_semantic_turn_unsupported_ha_is_advisory(self):
        self.server.semantic_memory=True
        text="Kapcsold fel a dolgozó lámpáját!"
        self.raw["plan"]["operations"][0].update(domain="ha",action="control",evidence=text)
        self.raw["memory_changes"]=[]
        result=await self.bridge.semantic_turn(text,"synthetic-session")
        self.assertEqual(result,{"status":"advisory","route":"ha","authorization":False})
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_turn_wrong_delete_denied(self):
        self.server.semantic_memory=True
        self.raw["plan"]["operations"][0].update(action="delete")
        self.raw["memory_changes"][0].update(action="delete",fact=None)
        result=await self.bridge.semantic_turn(TEXT,"synthetic-session")
        self.assertEqual(result["status"],"blocked")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_turn_bulk_blocked_before_provider(self):
        self.server.semantic_memory=True
        result=await self.bridge.semantic_turn("Az összes emléket töröld!","synthetic-session")
        self.assertEqual(result["status"],"blocked")
        self.ai.json_answer.assert_not_awaited()

    async def test_semantic_turn_invalid_target(self):
        self.server.semantic_memory=True
        self.raw["memory_changes"][0]["id"]=999999
        result=await self.bridge.semantic_turn(TEXT,"synthetic-session")
        self.assertEqual(result["status"],"error")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_turn_no_client_supplied_plan(self):
        self.server.semantic_memory=True
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.post("semantic_turn",{"utterance":TEXT,"conversation_id":"s","plan":self.raw})
        self.assertEqual(ctx.exception.status,400)
        self.ai.json_answer.assert_not_awaited()

    async def test_semantic_turn_clarify_not_a_write(self):
        self.server.semantic_memory=True
        self.ai.json_answer.return_value={"plan":{"decision":"clarify","operations":[],
            "question":"Hová került a próbamérő?"},"memory_changes":[]}
        result=await self.bridge.semantic_turn("Javítsd ki a próbamérőm helyét!","s")
        self.assertEqual(result["status"],"not_found")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_semantic_turn_second_fact_first_case(self):
        from management import operation_kind
        text="A tartalék multiméteremet áttettem a dolgozóba, módosítsd a helyét!"
        self.assertIsNone(operation_kind(text))
        self.server.semantic_memory=True
        old="A tartalék multiméterem a garázsban van."
        new="A tartalék multiméterem a dolgozóban van."
        self.server.store.apply_confirmed_batch([{"action":"add","fact":old}])
        record=next(m for m in self.server.store.memory_list() if m["fact"]==old)
        self.raw["plan"]["operations"][0].update(evidence=text,target="multiméter",value="dolgozó")
        self.raw["memory_changes"][0].update(id=record["id"],fact=new)
        result=await self.bridge.semantic_turn(text,"synthetic-session")
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual(result["effects"],[{"action":"update","before":old,"after":new}])
        self.assertEqual({m["fact"] for m in self.server.store.memory_list()},{OLD,new})
        self.assertEqual(self.server.store.pending(),[])
        self.ai.json_answer.assert_awaited_once()

    async def test_semantic_dispatch_distinguishes_three_domains(self):
        self.server.semantic_memory=True
        self.raw["memory_changes"]=[]
        for text,domain,action in (
            ("Szólj öt perc múlva!","timer","start"),
            ("Szólj öt perc múlva, hogy tegyem vissza a multimétert!","reminder","create"),
            ("Holnap délelőtt 10 órára a Nyugati pályaudvarra kell érnem, szólj, mikor induljak el!","travel","create"),
            ("Milyen emlékeztetőim vannak?","reminder","read"),
        ):
            self.raw["plan"]["operations"][0].update(domain=domain,action=action,evidence=text)
            result=await self.bridge.semantic_turn(text,"synthetic-session")
            self.assertEqual(result,{"status":"dispatch","domain":domain,"action":action,"authorization":False})
        self.assertEqual(self.ai.json_answer.await_count,4)
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    async def test_semantic_dispatch_mixed_timer_reminder_refused(self):
        self.server.semantic_memory=True
        self.raw["memory_changes"]=[]
        text="Szólj öt perc múlva, és emlékeztess holnap a találkozóra!"
        op=self.raw["plan"]["operations"][0]
        op.update(domain="timer",action="start",evidence=text)
        self.raw["plan"]["operations"].append(dict(op,domain="reminder",action="create"))
        result=await self.bridge.semantic_turn(text,"synthetic-session")
        self.assertEqual(result,{"status":"advisory","route":"mixed","authorization":False})
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_calendar_dispatch_actions_and_no_memory_writes(self):
        self.server.semantic_memory=True
        self.raw["memory_changes"]=[]
        for text,action in (
            ("Mi van holnap a naptárban?","read"),
            ("Írd be holnap 15 órára a fogorvost a naptárba!","create"),
            ("Január 6-tól tedd át a Recall teszt alkalmait 14 órára!","update"),
            ("Töröld a teljes Recall teszt sorozatot a naptárból!","delete"),
        ):
            self.raw["plan"]["operations"][0].update(domain="calendar",action=action,evidence=text)
            result=await self.bridge.semantic_turn(text,"synthetic-session")
            self.assertEqual(result,{"status":"dispatch","domain":"calendar","action":action,"authorization":False})
        self.assertEqual(self.ai.json_answer.await_count,4)
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    def prepare_memory_read(self, query, terms):
        self.server.semantic_memory=True
        self.raw["memory_changes"]=[]
        self.raw["plan"]["operations"][0].update(domain="memory",action="read",evidence=query)
        if terms is not None:
            self.raw["recall_terms"]=terms
        self.ai.search_terms=AsyncMock(return_value=["próbamérő"])
        self.ai.recall=AsyncMock(return_value={"memory_ids":[self.record["id"]],"turn_ids":[]})

    async def test_semantic_read_reuses_search_terms_no_extra_call(self):
        query="Hol van a próbamérőm?"
        self.prepare_memory_read(query,["próbamérő","műszer"])
        route=await self.bridge.semantic_turn(query,"session")
        self.assertEqual(route,{"status":"dispatch","domain":"memory","action":"read",
                                "authorization":False,"search_terms":["próbamérő","műszer"]})
        result=await self.bridge.semantic_recall(query,search_terms=route["search_terms"])
        self.assertIn("Fact: "+OLD,result["context"])
        self.ai.json_answer.assert_awaited_once()
        self.ai.search_terms.assert_not_awaited()
        self.ai.recall.assert_awaited_once()
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    async def test_bad_semantic_terms_fall_back_to_existing_search(self):
        query="Hol van a próbamérőm?"
        self.prepare_memory_read(query,[""])
        route=await self.bridge.semantic_turn(query,"session")
        self.assertIsNone(route["search_terms"])
        result=await self.bridge.semantic_recall(query,search_terms=route["search_terms"])
        self.assertIn(OLD,result["context"])
        self.ai.search_terms.assert_awaited_once_with(query)
        self.ai.recall.assert_awaited_once()

    async def test_disabled_flag_does_not_use_prepared_terms(self):
        query="Hol van a próbamérőm?"
        self.prepare_memory_read(query,None)
        self.server.semantic_memory=False
        result=await self.bridge.semantic_recall(query,search_terms=["unrelated"])
        self.assertIn(OLD,result["context"])
        self.ai.search_terms.assert_awaited_once_with(query)

    async def test_semantic_read_history_mask_keeps_only_allowed_ids(self):
        query="Hol van a próbamérőm?"
        self.prepare_memory_read(query,["próbamérő"])
        history=[{"id":1,"role":"user","text":"Korábbi kérdés"},
                 {"id":2,"role":"assistant","text":"Régi hely"}]
        self.ai.recall.return_value["obsolete_history_ids"]=[1,2,999]
        result=await self.bridge.semantic_recall(query,history,["próbamérő"])
        self.assertEqual(result["obsolete_history_ids"],[2])
        self.assertEqual(self.ai.recall.await_args.kwargs["active_history"],history)
        self.ai.search_terms.assert_not_awaited()

    async def test_semantic_read_explicit_history_not_current_fact(self):
        from datetime import datetime, timedelta, timezone
        query="Mit mondtam tegnap a próbamérőmről?"
        self.prepare_memory_read(query,["próbamérő"])
        yesterday=int((datetime.now(timezone.utc)-timedelta(days=1)).timestamp())
        old_turn=self.server.store.add_turn("A próbamérő a padláson volt.","Rendben.",created=yesterday,processed=True)
        self.ai.recall.return_value={"memory_ids":[self.record["id"]],"turn_ids":[old_turn]}
        result=await self.bridge.semantic_recall(query,search_terms=["próbamérő"])
        self.assertIn("TIME-SCOPED JOURNAL ONLY",result["context"])
        self.assertIn("A próbamérő a padláson volt.",result["context"])
        self.assertNotIn("Fact: "+OLD,result["context"])
        self.assertEqual(self.ai.recall.await_args.args[2],[])

    async def test_irrelevant_recall_terms_do_not_change_validated_memory_mutation(self):
        self.server.semantic_memory=True
        self.raw["recall_terms"]=["próbamérő"]
        result=await self.bridge.semantic_turn(TEXT,"session")
        self.assertEqual(result["status"],"confirmed")
        self.assertEqual(self.server.store.memory_list()[0]["fact"],NEW)
        self.assertNotIn("recall_terms",result)
        self.assertNotIn("search_terms",result)
        self.ai.json_answer.assert_awaited_once()

    async def test_irrelevant_recall_terms_cannot_rescue_unknown_memory_id(self):
        self.server.semantic_memory=True
        self.raw["recall_terms"]=["próbamérő"]
        self.raw["memory_changes"][0]["id"]=999999
        result=await self.bridge.semantic_turn(TEXT,"session")
        self.assertEqual(result["status"],"error")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_recall_unavailable_distinct_from_no_match(self):
        self.server.ai=None
        result=await self.bridge.semantic_recall("Hol van a próbamérőm?",search_terms=["próbamérő"])
        self.assertIs(result["ai_ready"],False)


    async def test_native_ha_dispatch_uses_one_planner_call_per_request(self):
        self.server.semantic_memory=True
        self.raw["memory_changes"]=[]
        for text,action,native in (
            ("Hány fok van a garázsban?","read",None),
            ("Kapcsold fel a dolgozó lámpáját!","control","HassTurnOn"),
            ("Kapcsold le a konyhai lámpát!","control","HassTurnOff"),
            ("Állítsd a lámpát ötven százalékra!","control","HassLightSet"),
            ("Állítsd a termosztátot 22 fokra!","control","HassClimateSetTemperature"),
            ("Engedd le félig a redőnyt!","control","HassSetPosition"),
            ("A ventilátort állítsd ötven százalékra!","control","HassFanSetSpeed"),
        ):
            self.raw["plan"]["operations"][0].update(domain="ha",action=action,evidence=text)
            expected={"status":"dispatch","domain":"ha","action":action,"authorization":False}
            if native is None:
                self.raw.pop("ha_intent",None)
            else:
                self.raw["ha_intent"]=native
                expected["native_intent"]=native
            self.assertEqual(await self.bridge.semantic_turn(text,"session"),expected)
        self.assertEqual(self.ai.json_answer.await_count,7)
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_native_hint_not_allowed_outside_standalone_control(self):
        self.server.semantic_memory=True
        self.raw["ha_intent"]="HassTurnOn"
        result=await self.bridge.semantic_turn(TEXT,"session")
        self.assertEqual(result["status"],"error")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_unknown_native_action_rejected(self):
        self.server.semantic_memory=True
        text="Kapcsold fel a lámpát!"
        self.raw["memory_changes"]=[]
        self.raw["plan"]["operations"][0].update(domain="ha",action="control",evidence=text)
        self.raw["ha_intent"]="HassStartTimer"
        result=await self.bridge.semantic_turn(text,"session")
        self.assertEqual(result["status"],"error")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_music_modes_dispatch_without_memory_mutation(self):
        self.server.semantic_memory=True
        self.raw["memory_changes"]=[]
        for text,action,mode in (
            ("Játssz le egy kis Pink Floydot!","play","artist"),
            ("Milyen Spotify lejátszási listáim vannak?","read","library"),
            ("Indítsd el a kedvenc listámat!","play","playlist"),
            ("Melyik szám szól?","read","state"),
            ("Állítsd le a zenét!","control","pause"),
            ("Folytasd a zenét!","control","resume"),
        ):
            self.raw["plan"]["operations"][0].update(domain="music",action=action,evidence=text)
            self.raw["music_mode"]=mode
            result=await self.bridge.semantic_turn(text,"session")
            self.assertEqual(result,{"status":"dispatch","domain":"music","action":action,
                                     "music_mode":mode,"authorization":False})
        self.assertEqual(self.ai.json_answer.await_count,6)
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_music_hint_not_allowed_outside_music(self):
        self.server.semantic_memory=True
        self.raw["music_mode"]="artist"
        result=await self.bridge.semantic_turn(TEXT,"session")
        self.assertEqual(result["status"],"error")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_music_wrong_mode_rejected(self):
        self.server.semantic_memory=True
        text="Milyen Spotify listáim vannak?"
        self.raw["memory_changes"]=[]
        self.raw["plan"]["operations"][0].update(domain="music",action="read",evidence=text)
        self.raw["music_mode"]="artist"
        result=await self.bridge.semantic_turn(text,"session")
        self.assertEqual(result["status"],"error")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_todo_dispatch_actions_never_change_memory(self):
        self.server.semantic_memory=True
        self.raw["memory_changes"]=[]
        for text,action in (
            ("Mi van a bevásárlólistán?","read"),
            ("Írj fel két liter tejet a bevásárlólistára!","create"),
            ("Jelöld késznek a tej beszerzését!","update"),
            ("Vedd le a tejet a bevásárlólistáról!","delete"),
        ):
            self.raw["plan"]["operations"][0].update(domain="todo",action=action,evidence=text)
            self.assertEqual(await self.bridge.semantic_turn(text,"session"),
                {"status":"dispatch","domain":"todo","action":action,"authorization":False})
        self.assertEqual(self.ai.json_answer.await_count,4)
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    async def test_todo_unsupported_clear_rejected(self):
        self.server.semantic_memory=True
        text="Ürítsd ki a bevásárlólistát!"
        self.raw["memory_changes"]=[]
        self.raw["plan"]["operations"][0].update(domain="todo",action="clear",evidence=text)
        self.assertEqual((await self.bridge.semantic_turn(text,"session"))["status"],"error")
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_general_question_dispatch_no_durable_mutation(self):
        self.server.semantic_memory=True
        text="Miért melegszik egy ellenállás, ha áram folyik rajta?"
        self.raw["memory_changes"]=[]
        self.raw["plan"]["operations"][0].update(domain="other",action="answer",evidence=text)
        result=await self.bridge.semantic_turn(text,"session")
        self.assertEqual(result,{"status":"dispatch","domain":"other","action":"answer","authorization":False})
        self.ai.json_answer.assert_awaited_once()
        self.assertEqual(self.server.store.memory_list(),[self.record])
        self.assertEqual(self.server.store.pending(),[])

    async def test_general_journal_is_processed_without_scheduling_learning(self):
        self.server.semantic_memory=True
        with patch.object(self.server,"schedule_learning") as learning:
            result=await self.bridge.log("Mi az Ohm-törvény?","U = I × R.","session",journal_only=True)
            learning.assert_not_called()
        self.assertTrue(result["ok"])
        self.assertEqual(self.server.store.pending(),[])
        row=self.server.store.recent_turns(1)[0]
        self.assertEqual(row["user_text"],"Mi az Ohm-törvény?")
        self.assertEqual(row["processed"],1)
        self.assertEqual(self.server.store.memory_list(),[self.record])

    async def test_general_journal_only_requires_enabled_pilot(self):
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.log("Teszt kérdés","Teszt válasz","session",journal_only=True)
        self.assertEqual(ctx.exception.status,503)
        self.assertEqual(self.server.store.recent_turns(1),[])

    async def test_journal_flag_rejects_nonboolean(self):
        self.server.semantic_memory=True
        with self.assertRaises(ClientResponseError) as ctx:
            await self.bridge.post("turn",{"user":"Teszt","assistant":"Teszt","journal_only":"true"})
        self.assertEqual(ctx.exception.status,400)

if __name__=="__main__":
    unittest.main()
