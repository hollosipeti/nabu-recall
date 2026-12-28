"""Offline semantic proposals, real bridge handler and encrypted transactions."""
import asyncio
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from ai import AI
from store import Store

_IMPORT = tempfile.TemporaryDirectory()
with patch.dict(os.environ, DB_PATH=str(Path(_IMPORT.name)/"import.db")):
    import server

CASES = json.loads((Path(__file__).parents[1]/"qa/validated_requests.json").read_text())
M = {c["scenario"]: c["turns"][0]["request"] for c in CASES["cases"] if "scenario" in c}
BASE = "A csavarhúzóm "
COLOR = BASE + "piros."
BRAND = BASE + "Bosch márkájú."
PLACE = BASE + "a garázsban van."
FULL = BASE + "piros, Bosch márkájú, és a garázsban van."
KEEP = BASE + "piros, Bosch márkájú."
OTHER = {10: "A csavarhúzókészletem kék.", 11: "Anna csavarhúzója zöld."}


def audited_answers(side_effect):
    """Use historical fixtures as an oracle for the verdict, never as a second plan."""
    proposal, evidence = side_effect
    proposal = dict(proposal)
    if proposal.get("scope") == "retain":
        changed = {op["id"] for op in proposal["operations"]}
        proposal["operations"] = proposal["operations"] + [
            {"id": mid, "action": "keep"} for mid in proposal.get("object_ids", []) if mid not in changed]

    async def respond(prompt, payload, **_):
        if "proposal" not in payload:
            return proposal
        from scope import remove_fragments
        plan = payload["proposal"]
        operations = plan["operations"]
        rows = [op for op in operations if op["action"] != "keep"]
        expected = {row["id"]: row for row in evidence.get("rows", evidence.get("evidence", []))}
        if set(expected) != {row["id"] for row in rows}:
            return {"approved": False}
        if plan["scope"] == "single" and evidence.get("attributes") != 1:
            return {"approved": False, "clarification": "Melyik adatot felejtsem el?"}
        if plan["scope"] in ("all", "row", "retain") and evidence.get("object_ids"):
            if set(evidence["object_ids"]) != {row["id"] for row in operations}:
                return {"approved": False}
        if plan["scope"] == "fields" and any(row["action"] == "delete" for row in rows):
            if not all(row["id"] in evidence.get("row_delete_ids", []) for row in rows if row["action"] == "delete"):
                return {"approved": False}
        for row in rows:
            expected_row = expected[row["id"]]
            if "after" in expected_row and expected_row["after"] != row["after"]:
                return {"approved": False}
            if "remove" in expected_row and row["after"] != remove_fragments(row["before"], expected_row["remove"]):
                return {"approved": False}
        return {"approved": True, "anchors": [expected[row["id"]]["anchor"] for row in rows]}

    return AsyncMock(side_effect=respond)


class Scope(unittest.IsolatedAsyncioTestCase):
    async def test_delete_repairs_form_then_audits_and_commits(self):
        self.seed(FULL)
        malformed = {"scope": "fields", "operations": [
            {"id": 1, "action": "update", "remove": ["not in source"]}]}
        repaired = {"scope": "fields", "operations": [
            {"id": 1, "action": "update", "after": KEEP}]}
        self.model.json_answer = AsyncMock(side_effect=[
            malformed, repaired, {"approved": True, "anchors": [2]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm helyét!",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(self.model.json_answer.await_count, 3)
        self.assertEqual(self.model.json_answer.await_args_list[1].args[1]["repair"]["code"],
                         "fragment_removal_invalid")
        self.assertEqual(self.model.json_answer.await_args.args[1]["proposal"]["operations"][0]["after"], KEEP)
        self.check({1: KEEP})

    async def test_delete_semantic_repair_preserves_color_and_is_audited_again(self):
        red = "A piros mérőszalagom a kamra felső polcán van."
        blue = "A kék mérőszalagom a garázs alsó polcán van."
        self.seed(red, blue)
        first = {"scope": "fields", "operations": [{"id": 1, "action": "delete"}]}
        repaired = {"scope": "fields", "operations": [
            {"id": 1, "action": "update", "remove": [" a kamra felső polcán van"],
             "after": "A mérőszalagom piros."}]}
        self.model.json_answer = AsyncMock(side_effect=[
            first, {"approved": False, "reason": {"code": "lost_surviving_fact"}},
            repaired, {"approved": True, "anchors": [3]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a piros mérőszalag helyét!",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(self.model.json_answer.await_count, 4)
        self.assertEqual(self.model.json_answer.await_args_list[1].args[1]["proposal"]["operations"][0]["after"], None)
        self.assertEqual(self.model.json_answer.await_args.args[1]["proposal"]["operations"][0]["after"],
                         "A mérőszalagom piros.")
        self.check({1: "A mérőszalagom piros.", 2: blue})

    async def test_delete_repair_ambiguity_scope_and_attempt_limits(self):
        self.seed(FULL, COLOR)
        plan = {"scope": "fields", "operations": [{"id": 1, "action": "update", "after": KEEP}]}
        wrong_scope = dict(plan, scope="all")
        wrong_id = dict(plan, operations=[{"id": 2, "action": "delete"}])
        rejected = {"approved": False, "reason": {"code": "invalid_sentence"}}
        ambiguous = {"approved": False, "reason": {"code": "ambiguous"},
                     "clarification": "Melyikre gondolsz?"}
        for index, (responses, reason) in enumerate((
            ([plan, ambiguous], "semantic_review_rejected"),
            ([plan, {"approved": False, "reason": {"code": "unauthorized"}}], "semantic_review_rejected"),
            ([plan, rejected, wrong_scope], "repair_scope_changed"),
            ([plan, rejected, wrong_id], "repair_scope_changed"),
            ([plan, rejected, plan, rejected], "semantic_review_rejected"),
            ([plan, rejected, plan, {"approved": True, "anchors": [999]}], "review_anchor_source"),
        )):
            self.model.json_answer = AsyncMock(side_effect=responses)
            request = AsyncMock()
            request.json.return_value = {"utterance": f"Felejtsd el a csavarhúzó helyét! ({index})",
                                         "intent": {"action": "delete"}}
            result = json.loads((await server.manage(request)).text)
            self.assertEqual(result["reason"], reason)
            self.assertEqual(self.model.json_answer.await_count, len(responses))
            if index == 0:
                self.assertEqual(result["message"], "Melyikre gondolsz?")
            self.check({1: FULL, 2: COLOR})

    async def test_delete_repair_cannot_extend_request_deadline(self):
        self.seed(FULL)
        first = {"scope": "fields", "operations": [
            {"id": 1, "action": "update", "remove": ["not in source"]}]}

        async def answer(prompt, payload, **_):
            if "repair" not in payload:
                return first
            await asyncio.Event().wait()

        self.model.json_answer = AsyncMock(side_effect=answer)
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm helyét!",
                                     "intent": {"action": "delete"}}
        with patch.object(server, "MANAGE_BUDGET", .05):
            result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "error")
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.check({1: FULL})

    async def test_delete_row_scope_requires_user_to_name_the_numeric_id(self):
        red = "A piros mérőszalagom a kamra felső polcán van."
        self.seed(red)
        self.model.json_answer = AsyncMock(return_value={
            "scope": "row", "operations": [{"id": 1, "action": "delete", "after": None}]})
        request = AsyncMock()
        request.json.return_value = {"utterance": "A piros mérőszalagra gondolok.",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["reason"], "row_requires_explicit_id")
        self.assertEqual(self.model.json_answer.await_count, 1)
        self.check({1: red})

    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"scope.sqlite3"
        self.model = AI("offline")
        self.model.json_answer = AsyncMock(side_effect=AssertionError("unexpected call"))
        self.enterContext(patch.multiple(server, store=Store(self.path), ai=self.model,
                                         lock=asyncio.Lock()))
        self.addCleanup(lambda: server.store.db.close())
        self.assertTrue(server.store.db.execute("PRAGMA cipher_version").fetchone()[0])

    def seed(self, *facts):
        with server.store.db:
            server.store.db.executemany("INSERT INTO memories(id,created,updated,fact) VALUES(?,1,1,?)",
                                        {**dict(enumerate(facts, 1)), **OTHER}.items())

    def check(self, rows):
        self.assertEqual({m["id"]: m["fact"] for m in server.store.memory_list()}, {**rows, **OTHER})

    async def ask(self, case, changes, mode="fields", *, expected=None, count=3,
                  target="csavarhúzó", anchor="csavarhúzóm", row_delete_ids=None):
        ops = [dict(action="delete", id=i) if v is None else dict(action="update", id=i, fact=v)
               for i, v in changes.items()]
        removed = count if mode in ("all", "single") else (2 if case in ("M05", "M08") else 1)
        ids = [r["id"] for r in server.store.memory_list() if r["id"] not in OTHER]
        plan = dict(object_ids=ids, scope=mode, target=target, operations=ops, removed=removed)
        review = dict(scope=mode, target=target, attributes=count, removed=removed, object_ids=ids,
                      rows=[dict(id=i, anchor=anchor, after=v) for i, v in
                            (changes if expected is None else expected).items()])
        if row_delete_ids is not None:
            plan["row_delete_ids"] = row_delete_ids
            review["row_delete_ids"] = row_delete_ids
        self.model.json_answer = audited_answers([plan, review])
        request = AsyncMock()
        request.json.return_value = {"utterance": M.get(case, case)}
        result = json.loads((await server.manage(request)).text)
        self.assertLessEqual(self.model.json_answer.await_count, 2)
        return result

    async def test_partial_restart(self):
        self.seed(FULL)
        result = await self.ask("M02", {1: KEEP})
        self.assertEqual(result["status"], "confirmed")
        self.check({1: KEEP})
        server.store.db.close()
        server.store = Store(self.path)
        self.check({1: KEEP})

    async def test_cable(self):
        self.seed("A Recall próbakábelem sárga, és a garázs alsó polcán van.")
        change = {1: "A Recall próbakábelem sárga."}
        await self.ask("Felejtsd el, hogy hol van a próbakábelem!", change,
                       count=2, target="próbakábelem", anchor="próbakábelem")
        self.check(change)

    async def test_semantic_object_names_do_not_require_shared_word_prefix(self):
        self.seed("A zöld fúrógépemet a garázsban tartom.")
        before = server.store.memory_list()
        self.model.json_answer = audited_answers(side_effect=[
            {"scope":"fields", "target":"fúrógépem", "object_ids":[1], "removed":1,
             "operations":[{"action":"update", "id":1, "fact":"A zöld fúrógépemet."}]},
            {"scope":"fields", "target":"a szerszámom", "object_ids":[1],
             "attributes":2, "removed":1,
             "rows":[{"id":1, "anchor":"fúrógépemet", "after":"A zöld fúrógépemet."}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance":"Felejtsd el, hol tartom a fúrógépemet!"}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({1:"A zöld fúrógépemet."})
        self.assertEqual(next(row["id"] for row in before if "fúrógép" in row["fact"]),
                         next(row["id"] for row in server.store.memory_list()
                              if "fúrógép" in row["fact"]))

    async def test_r07_exact_fragment_plan_preserves_other_attributes(self):
        self.seed("A zöld fúrógépemet a garázsban tartom.")
        self.model.json_answer = audited_answers(side_effect=[
            {"scope": "fields", "object_ids": [1], "removed": 1,
             "operations": [{"id": 1, "action": "update", "remove": [" a garázsban tartom"]}]},
            {"scope": "fields", "object_ids": [1], "attributes": 2, "removed": 1,
             "rows": [{"id": 1, "anchor": "fúrógépemet",
                       "remove": [" a garázsban tartom"]}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el, hol tartom a fúrógépemet!"}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({1: "A zöld fúrógépemet."})

    async def test_fragment_plan_accepts_only_matching_redundant_fact(self):
        original = "A zöld fúrógépemet a garázsban tartom."
        kept = "A zöld fúrógépemet."
        for redundant_fact, confirmed in ((kept, True), ("A piros fúrógépemet.", False)):
            with self.subTest(confirmed=confirmed):
                server.store.db.execute("DELETE FROM memories")
                self.seed(original)
                self.model.json_answer = audited_answers(side_effect=[
                    {"scope": "fields", "operations": [{"id": 1, "action": "update",
                     "remove": [" a garázsban tartom"], "fact": redundant_fact}]},
                    {"scope": "fields", "rows": [{"id": 1, "anchor": "fúrógépemet",
                     "remove": [" a garázsban tartom"]}]}])
                request = AsyncMock()
                request.json.return_value = {"utterance": ("Felejtsd el a fúrógépem helyét!" if confirmed
                    else "Kérlek, felejtsd el a fúrógépem helyét!"),
                                             "intent": {"action": "delete"}}
                result = json.loads((await server.manage(request)).text)
                self.assertEqual(result["status"], "confirmed" if confirmed else "not_found")
                self.check({1: kept if confirmed else original})

    async def test_fragment_review_disagreement_is_rejected(self):
        self.seed("A zöld fúrógépemet a garázsban tartom.")
        self.model.json_answer = audited_answers(side_effect=[
            {"scope": "fields", "object_ids": [1], "removed": 1,
             "operations": [{"id": 1, "action": "update", "remove": [" a garázsban tartom"]}]},
            {"scope": "fields", "object_ids": [1], "attributes": 2, "removed": 1,
             "rows": [{"id": 1, "anchor": "fúrógépemet", "remove": [" zöld"]}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el, hol tartom a fúrógépemet!"}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "not_found")
        self.assertEqual(result["reason"], "semantic_review_rejected")
        self.check({1: "A zöld fúrógépemet a garázsban tartom."})

    async def test_same_remaining_content_accepts_different_source_fragments(self):
        self.seed("A zöld fúrógépemet a garázsban tartom.")
        self.model.json_answer = audited_answers(side_effect=[
            {"scope":"fields","object_ids":[1],"removed":1,
             "operations":[{"id":1,"action":"update","remove":[" a garázsban tartom"]}]},
            {"scope":"fields","object_ids":[1],"attributes":2,"removed":1,
             "rows":[{"id":1,"anchor":"fúrógépemet",
                      "remove":[" a garázsban"," tartom"]}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance":"Felejtsd el a helyét!", "intent":{"action":"delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({1:"A zöld fúrógépemet."})

    async def test_full_object_deletion_uses_agreed_ids_not_attribute_count(self):
        self.seed(COLOR, BRAND)
        self.model.json_answer = audited_answers(side_effect=[
            {"scope":"all","object_ids":[1,2],"removed":99,
             "operations":[{"id":1,"action":"delete"},{"id":2,"action":"delete"}]},
            {"scope":"all","object_ids":[2,1],"attributes":1,"removed":0,
             "rows":[{"id":1,"anchor":"csavarhúzóm","after":None},
                     {"id":2,"anchor":"csavarhúzóm","after":None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance":"Felejts el mindent a csavarhúzómról!",
                                     "intent":{"action":"delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({})

    async def test_missing_scope_single_id_confirmed_by_review(self):
        self.seed(COLOR)
        self.model.json_answer = audited_answers(side_effect=[
            {"operations": [{"id": 1, "action": "delete"}]},
            {"scope": "all", "object_ids": [1],
             "rows": [{"id": 1, "anchor": "csavarhúzóm", "after": None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Töröld az 1-es emléket!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({})

    async def test_missing_scope_cannot_delete_foreign_row(self):
        self.seed(COLOR)
        self.model.json_answer = audited_answers(side_effect=[
            {"operations": [{"id": 1, "action": "delete"}, {"id": 10, "action": "delete"}]},
            {"scope": "all", "object_ids": [1],
             "rows": [{"id": 1, "anchor": "csavarhúzóm", "after": None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Töröld az 1-es emléket!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "not_found")
        self.check({1: COLOR})

    async def test_explicit_id_deletes_only_that_row(self):
        self.seed(COLOR, BRAND)
        self.model.json_answer = audited_answers(side_effect=[
            {"operations": [{"id": 1, "action": "delete"}]},
            {"scope": "row", "object_ids": [1],
             "rows": [{"id": 1, "anchor": "csavarhúzóm", "after": None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Töröld az 1-es emléket!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({2: BRAND})

    async def test_missing_scope_partial_keeps_independent_fact(self):
        self.seed(FULL)
        self.model.json_answer = audited_answers(side_effect=[
            {"object_ids": [1], "operations": [
                {"id": 1, "action": "update", "remove": [", Bosch márkájú", ", és a garázsban van"]}]},
            {"scope": "fields", "object_ids": [1], "attributes": 3, "removed": 2,
             "rows": [{"id": 1, "anchor": "csavarhúzóm",
                       "remove": [", Bosch márkájú", ", és a garázsban van"]}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a márkáját és a helyét!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({1: COLOR})

    async def test_partial_composite_ignores_attribute_counts_and_object_lists(self):
        self.seed(FULL)
        self.model.json_answer = audited_answers(side_effect=[
            {"scope": "fields", "removed": 2,
             "operations": [{"id": 1, "action": "update", "remove": [", és a garázsban van"]}]},
            {"scope": "fields", "attributes": 7, "removed": 1,
             "rows": [{"id": 1, "anchor": "csavarhúzóm", "remove": [", és a garázsban van"]}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm helyét!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({1: KEEP})

    async def test_partial_separate_rows_checks_changed_ids(self):
        self.seed(COLOR, BRAND, PLACE)
        self.model.json_answer = audited_answers(side_effect=[
            {"scope": "fields", "removed": 3,
             "row_delete_ids": [2, 3],
             "operations": [{"id": 2, "action": "delete"}, {"id": 3, "action": "delete"}]},
            {"scope": "fields", "attributes": 9, "removed": 2,
             "row_delete_ids": [2, 3],
             "rows": [{"id": 2, "anchor": "csavarhúzóm", "after": None},
                      {"id": 3, "anchor": "csavarhúzóm", "after": None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm márkáját és helyét!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({1: COLOR})

    async def test_partial_rejects_unknown_changed_id_without_object_lists(self):
        self.seed(FULL)
        self.model.json_answer = audited_answers(side_effect=[
            {"scope": "fields", "operations": [{"id": 999, "action": "delete"}]},
            {"scope": "fields", "rows": [{"id": 999, "anchor": "csavarhúzóm", "after": None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm helyét!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "not_found")
        self.check({1: FULL})

    async def test_partial_uses_changed_ids_when_optional_object_lists_are_bad(self):
        self.seed(FULL)
        self.model.json_answer = audited_answers(side_effect=[
            {"scope": "fields", "object_ids": [999],
             "operations": [{"id": 1, "action": "update", "remove": [", és a garázsban van"]}]},
            {"scope": "fields", "object_ids": [],
             "rows": [{"id": 1, "anchor": "csavarhúzóm", "remove": [", és a garázsban van"]}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm helyét!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.check({1: KEEP})

    async def test_partial_rejects_changed_id_disagreement(self):
        self.seed(COLOR, BRAND)
        self.model.json_answer = audited_answers(side_effect=[
            {"scope": "fields", "operations": [{"id": 1, "action": "delete"}]},
            {"scope": "fields", "rows": [{"id": 2, "anchor": "csavarhúzóm", "after": None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm színét!", "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "not_found")
        self.assertEqual(result["reason"], "semantic_review_rejected")
        self.check({1: COLOR, 2: BRAND})

    async def test_full_object_deletion_rejects_foreign_id_disagreement(self):
        self.seed(COLOR, BRAND)
        self.model.json_answer = audited_answers(side_effect=[
            {"scope":"all","object_ids":[1,2],
             "operations":[{"id":1,"action":"delete"},{"id":2,"action":"delete"}]},
            {"scope":"all","object_ids":[1,10],
             "rows":[{"id":1,"anchor":"csavarhúzóm","after":None},
                     {"id":10,"anchor":"csavarhúzókészletem","after":None}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance":"Felejts el mindent a csavarhúzómról!",
                                     "intent":{"action":"delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "not_found")
        self.assertEqual(result["reason"], "semantic_review_rejected")
        self.check({1:COLOR, 2:BRAND})

    async def test_both_interpreters_receive_same_current_dialogue(self):
        self.seed("A zöld fúrógépemet a garázsban tartom.")
        server.store.add_turn("Felejtsd el a fúrógépem egyik adatát!",
                              "Melyik adatot felejtsem el?", "same-conversation")
        self.model.json_answer = audited_answers(side_effect=[
            {"scope":"fields","object_ids":[1],"removed":1,
             "operations":[{"id":1,"action":"update","remove":[" a garázsban tartom"]}]},
            {"scope":"fields","object_ids":[1],"attributes":2,"removed":1,
             "rows":[{"id":1,"anchor":"fúrógépemet","remove":[" a garázsban tartom"]}]}])
        request = AsyncMock()
        request.json.return_value = {"utterance":"Csak a helyét.", "conversation_id":"same-conversation",
                                     "intent":{"action":"delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        first = self.model.json_answer.await_args_list[0].args[1]["conversation_context"]
        second = self.model.json_answer.await_args_list[1].args[1]["conversation_context"]
        self.assertEqual(first, second)
        self.assertEqual(first[0]["assistant"], "Melyik adatot felejtsem el?")
        self.check({1:"A zöld fúrógépemet."})

    async def test_multiple_attributes(self):
        self.seed(FULL)
        await self.ask("M05", {1: PLACE})
        self.check({1: PLACE})

    async def test_separate_rows(self):
        self.seed(COLOR, BRAND, PLACE)
        await self.ask("M05", {1: None, 2: None}, row_delete_ids=[1, 2])
        self.check({3: PLACE})

    async def test_mixed(self):
        self.seed(BASE+"piros, és a garázsban van.", BRAND)
        await self.ask("M05", {1: PLACE, 2: None}, row_delete_ids=[2])
        self.check({1: PLACE})

    async def test_all_one_object(self):
        self.seed(COLOR, BRAND, PLACE)
        await self.ask("M07", {1: None, 2: None, 3: None}, "all")
        self.check({})

    async def test_only(self):
        self.seed(KEEP, PLACE)
        await self.ask("M08", {1: COLOR, 2: None}, "retain")
        self.check({1: COLOR})

    async def test_retain_existing_location_reviewed_without_a_save(self):
        self.seed(COLOR, BRAND, PLACE)
        proposal = {"scope": "retain", "object_ids": [1, 2, 3], "removed": 2,
                    "operations": [{"id": i, "action": "delete"} for i in (1, 2)]}
        evidence = {"scope": "retain", "object_ids": [1, 2, 3], "removed": 2,
                    "attributes": 3, "rows": [{"id": i, "anchor": "csavarhúzóm", "after": None}
                                              for i in (1, 2)]}
        self.model.json_answer = audited_answers([proposal, evidence])
        request = AsyncMock()
        request.json.return_value = {"utterance": "A csavarhúzómról csak azt jegyezd meg, hogy hol van!",
                                     "intent": {"action": "retain"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.assertEqual([row["id"] for row in self.model.json_answer.await_args.args[1]["proposal"]["operations"] if row["action"] != "keep"], [op["id"] for op in proposal["operations"]])
        self.check({3: PLACE})

    async def test_semantic_review_vetoes_structurally_valid_retention(self):
        self.seed(COLOR, BRAND, PLACE)
        proposal = {"scope": "retain", "operations": [
            {"id": 1, "action": "delete"}, {"id": 3, "action": "delete"}, {"id": 2, "action": "keep"}]}
        self.model.json_answer = AsyncMock(side_effect=[proposal, {"approved": False}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "A csavarhúzómról csak azt jegyezd meg, hogy hol van!",
                                     "intent": {"action": "retain"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["reason"], "semantic_review_rejected")
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.check({1: COLOR, 2: BRAND, 3: PLACE})

    async def test_review_evidence_commits_only_first_plan(self):
        self.seed(FULL, COLOR)
        proposal = {"scope": "fields", "row_delete_ids": [2], "operations": [
            {"id": 1, "action": "update", "remove": ["piros, "]},
            {"id": 2, "action": "delete"}]}
        review = {"approved": True, "anchors": [2, "csavarhúzóm"]}
        self.model.json_answer = AsyncMock(side_effect=[proposal, review])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm színét!",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(self.model.json_answer.await_count, 2)
        after = FULL.replace("piros, ", "")
        self.assertEqual(self.model.json_answer.await_args.args[1]["proposal"], {
            "scope": "fields", "additional_request": False, "operations": [
                {"id": 1, "action": "update", "before": FULL, "after": after},
                {"id": 2, "action": "delete", "before": COLOR, "after": None},
            ]})
        self.check({1: after})

    async def run_reviewed_delete(self, proposal, evidence, utterance):
        self.model.json_answer = AsyncMock(side_effect=[proposal, dict(evidence, approved=True)])
        request = AsyncMock()
        request.json.return_value = {"utterance": utterance, "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertIn(self.model.json_answer.await_count, (1, 2))
        return result

    async def test_m09_fragment_with_harmless_aliases(self):
        original = BASE + "Bosch gyártmányú, piros, és a kamrában van."
        after = BASE + "a kamrában van."
        self.seed(original)
        evidence = {"anchors": ["csavarhúzóm"]}
        op = {"id": 1, "action": "update", "anchor": "csavarhúzóm",
              "remove": ["Bosch gyártmányú, piros, és "], "after": after}
        result = await self.run_reviewed_delete(
            {"scope": "fields", "operations": [op]}, evidence,
            "Felejtsd el a csavarhúzóm színét és márkáját!")
        self.assertEqual(result["status"], "confirmed")
        self.check({1: after})

    async def test_m12_full_delete_accepts_only_empty_redundant_fields(self):
        self.seed(PLACE)
        review = {"anchors": ["csavarhúzóm"]}
        op = {"id": 1, "action": "delete", "fact": None, "after": None, "remove": []}
        for extra, status in (({"remove": [" a garázsban"]}, "not_found"), ({}, "confirmed")):
            result = await self.run_reviewed_delete(
                {"scope": "all", "object_ids": [1], "operations": [dict(op, **extra)]},
                review, f"Felejts el mindent a csavarhúzómról! {bool(extra)}")
            self.assertEqual(result["status"], status)
            self.check({1: PLACE} if extra else {})

    async def test_partial_removes_factless_row_and_repairs_surviving_sentence(self):
        self.seed("A zöld fúrógépemet a garázsban tartom.", "A fúrógépem a kamrában van.")
        changed = {"id": 1, "action": "update", "remove": [" a garázsban tartom"],
                   "fact": "A fúrógépem zöld."}
        proposal = {"scope": "fields", "row_delete_ids": [2],
                    "operations": [changed, {"id": 2, "action": "delete"}]}
        review = {"anchors": [3, 2]}
        for fact, attested, status in (("A fúrógépem kék.", [1], "not_found"),
                                      ("A fúrógépem zöld.", [], "not_found"),
                                      ("A fúrógépem zöld.", [1], "confirmed")):
            modified = dict(proposal, operations=[dict(changed, fact=fact), proposal["operations"][1]])
            result = await self.run_reviewed_delete(modified, review if attested else {"anchors": []},
                                                    f"Felejtsd el a fúrógépem helyét! {fact} {attested}")
            self.assertEqual(result["status"], status)
            self.check({1: fact} if status == "confirmed" else
                       {1: "A zöld fúrógépemet a garázsban tartom.", 2: "A fúrógépem a kamrában van."})

    async def test_partial_audit_rejects_bare_label_as_remaining_fact(self):
        self.seed(PLACE)
        proposal = {"scope": "fields", "operations": [
            {"id": 1, "action": "update", "remove": [" a garázsban van"]}]}
        self.model.json_answer = AsyncMock(side_effect=[proposal, {"approved": False}])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el a csavarhúzóm helyét!",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["reason"], "semantic_review_rejected")
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.check({1: PLACE})

    async def test_review_evidence_for_full_object_checks_all_rows(self):
        self.seed(COLOR, BRAND)
        proposal = {"scope": "all", "object_ids": [1, 2], "operations": [
            {"id": 1, "action": "delete"}, {"id": 2, "action": "delete"}]}
        review = {"approved": True, "anchors": [2, 2]}
        self.model.json_answer = AsyncMock(side_effect=[proposal, review])
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejts el mindent a csavarhúzómról!",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "confirmed")
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.check({})

    async def test_retain_requires_a_surviving_fact_and_audit(self):
        self.seed(COLOR, BRAND, PLACE)
        proposal = {"scope": "retain", "operations": [
            {"id": 1, "action": "delete"}, {"id": 2, "action": "delete"}]}
        complete = dict(proposal, operations=proposal["operations"] + [{"id": 3, "action": "keep"}])
        review = {"approved": True, "anchors": [2, 2]}
        self.model.json_answer = AsyncMock(side_effect=[proposal, complete, review])
        for utterance, expected in (("Tartsd meg csak a csavarhúzóm helyét!", "not_found"),
                                    ("A csavarhúzómról csak azt jegyezd meg, hogy hol van!", "confirmed")):
            request = AsyncMock()
            request.json.return_value = {"utterance": utterance, "intent": {"action": "retain"}}
            result = json.loads((await server.manage(request)).text)
            self.assertEqual(result["status"], expected)
            if expected == "not_found":
                self.assertEqual(result["reason"], "retain_would_remove_all")
                self.check({1: COLOR, 2: BRAND, 3: PLACE})
        self.assertEqual(self.model.json_answer.await_count, 3)
        self.check({3: PLACE})

    async def test_canonical_rejects_bad_ids_new_values_and_bad_provenance(self):
        self.seed(FULL)
        for index, (mid, fact, anchors, reason, calls) in enumerate((
            (999, KEEP, [2], "operation_id_invalid", 1),
            (1, BASE + "lila.", [2], "invalid_remainder", 1),
            (1, KEEP, [], "review_provenance_shape", 2),
            (1, KEEP, ["not-in-source"], "review_anchor_source", 2),
        )):
            with self.subTest(reason=reason):
                proposal = {"scope": "fields", "operations": [
                    {"id": mid, "action": "update", "after": fact}]}
                self.model.json_answer = AsyncMock(side_effect=[proposal, {"approved": True, "anchors": anchors}])
                request = AsyncMock()
                request.json.return_value = {"utterance": f"Felejtsd el a csavarhúzóm helyét! ({index})",
                                             "intent": {"action": "delete"}}
                result = json.loads((await server.manage(request)).text)
                self.assertEqual(result["reason"], reason)
                self.assertEqual(self.model.json_answer.await_count, calls)
                self.check({1: FULL})

    async def test_singular_ambiguous(self):
        self.seed(FULL)
        result = await self.ask("M06", {1: None}, "single")
        self.check({1: FULL})
        self.assertIn("?", result["message"])

    async def test_wrong_full(self):
        self.seed(FULL)
        await self.ask("M02", {1: None}, expected={1: KEEP})
        self.check({1: FULL})

    async def test_wrong_attribute(self):
        self.seed(FULL)
        await self.ask("M09", {1: PLACE}, expected={1: KEEP})
        self.check({1: FULL})

    async def test_invented(self):
        self.seed(FULL)
        await self.ask("M02", {1: BASE+"lila."})
        self.check({1: FULL})

    async def test_wrong_ids(self):
        self.seed(FULL)
        for key in (999, 10, 11, True):
            with self.subTest(key=key):
                server.store.db.execute("DELETE FROM memories")
                self.seed(FULL)
                await self.ask("M02", {key: None})
                self.check({1: FULL})

    async def test_rollback(self):
        self.seed(COLOR, BRAND, PLACE)
        server.store.db.execute("""CREATE TRIGGER stop BEFORE DELETE ON memories WHEN OLD.id=2
            BEGIN SELECT RAISE(ABORT,'interrupt'); END""")
        result = await self.ask("M05", {1: None, 2: None}, row_delete_ids=[1, 2])
        self.assertEqual(result["status"], "error")
        self.check({1: COLOR, 2: BRAND, 3: PLACE})

    async def test_pending_replay(self):
        self.seed(FULL)
        old = server.store.add_turn(FULL, "Rendben.")
        await self.ask("M09", {1: KEEP})
        server.store.db.close()
        server.store = Store(self.path)
        self.model.learn = AsyncMock(return_value=[dict(action="add", fact=PLACE, source_turn=old)])
        await server.process_pending()
        self.assertEqual(server.store.recent_turns()[0]["user_text"], FULL)
        self.check({1: KEEP})

    async def test_unscoped_delete_is_never_an_authorization(self):
        self.seed(FULL)
        self.model.json_answer = AsyncMock(return_value={"operations": [{"action": "delete", "id": 1}]})
        request = AsyncMock()
        request.json.return_value = {"utterance": M["M02"]}
        response = json.loads((await server.manage(request)).text)
        self.assertNotIn("?", response["message"])
        self.assertEqual(self.model.json_answer.await_count, 2)
        self.check({1: FULL})

    async def test_zero_operation_delete_does_not_invent_clarification(self):
        self.seed(FULL)
        self.model.json_answer = AsyncMock(return_value={})
        request = AsyncMock()
        request.json.return_value = {"utterance": "Segíts megtalálni a csavarhúzómat!",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["reason"], "model_no_operations")
        self.assertNotIn("?", result["message"])
        self.check({1: FULL})

    async def test_explicit_ai_clarification_is_returned_without_write(self):
        self.seed(FULL)
        self.model.json_answer = AsyncMock(return_value={
            "clarification": "Melyik emlékre gondolsz?"})
        request = AsyncMock()
        request.json.return_value = {"utterance": "Felejtsd el az egyik adatot!",
                                     "intent": {"action": "delete"}}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["message"], "Melyik emlékre gondolsz?")
        self.assertEqual(self.model.json_answer.await_count, 1)
        self.check({1: FULL})

    async def test_developer_reset_cancels_waiting_learning(self):
        self.seed(FULL)
        server.store.add_turn("A tesztfúróm piros.", "Rendben.")
        started = asyncio.Event()
        async def late_learning(*_):
            started.set()
            await asyncio.Event().wait()
            return [{"action": "add", "fact": "Late fact."}]
        self.model.learn = AsyncMock(side_effect=late_learning)
        with patch.object(server, "learning_lock", asyncio.Lock()):
            task = asyncio.create_task(server.process_pending())
            with patch.object(server, "_learning_task", task):
                await asyncio.wait_for(started.wait(), 1)
                calls_before = self.model.learn.await_count
                counts = await server.clear_test_memory()
        self.assertTrue(task.cancelled())
        self.assertEqual(self.model.learn.await_count, calls_before)
        self.assertEqual(counts["memories"], 3)
        self.assertEqual(server.store.memory_list(), [])
        self.assertEqual(server.store.pending(), [])

    async def test_two_updates(self):
        self.seed(BASE+"piros, és a garázsban van.", BASE+"Bosch márkájú, és könnyű.")
        changes = {1: PLACE, 2: BASE+"könnyű."}
        await self.ask("M05", changes, count=4)
        self.check(changes)

    async def test_no_whole_row_when_an_attribute_must_survive(self):
        self.seed(FULL)
        await self.ask("M02", {1: None})
        self.check({1: FULL})

    async def test_no_partial_object_wipe(self):
        self.seed(COLOR, BRAND, PLACE)
        await self.ask("M07", {1: None, 2: None}, "all")
        self.check({1: COLOR, 2: BRAND, 3: PLACE})

    async def test_explicit_restatement(self):
        self.seed(FULL)
        await self.ask("M02", {1: KEEP})
        self.check({1: KEEP})
        turn = server.store.add_turn(PLACE, "Rendben.")
        self.model.learn = AsyncMock(return_value=[dict(action="add", fact=PLACE, source_turn=turn)])
        await server.process_pending()
        self.assertIn(PLACE, [m["fact"] for m in server.store.memory_list()])

    async def test_recall_and_history(self):
        self.seed(FULL)
        old = server.store.add_turn(M["M01"], "Rendben.")
        await self.ask("M02", {1: KEEP})
        for case in ("M03", "M04", "M10", "history"):
            self.model.json_answer = AsyncMock(side_effect=[
                {"terms": ["csavarhúzó"], "historical": case == "history"},
                {"turn_ids": [old], "memory_ids": [1]}])
            request = AsyncMock()
            request.json.return_value = {"query": M.get(case, "Mit mondtam eredetileg?")}
            context = json.loads((await server.recall(request)).text)["context"]
            self.assertIn(KEEP, context)
            self.assertEqual("garázsban" in context, case == "history")

    async def test_save_three_attributes_one_call(self):
        self.seed()
        self.model.json_answer = AsyncMock(return_value={"operations": [dict(action="add", fact=FULL)]})
        request = AsyncMock()
        request.json.return_value = {"utterance": M["M01"]}
        await server.manage(request)
        self.assertEqual(self.model.json_answer.await_count, 1)
        self.check({12: FULL})

    async def test_unrelated_pending_assertion_survives(self):
        self.seed(FULL)
        server.store.add_turn(FULL, "Ok")
        new = server.store.add_turn("A sálam lila.", "Ok")
        await self.ask("M02", {1: KEEP})
        self.model.learn = AsyncMock(return_value=[dict(action="add", fact="A sálam lila.", source_turn=new)])
        await server.process_pending()
        self.assertEqual([r["id"] for r in self.model.learn.await_args.args[0]], [new])
        self.assertIn("A sálam lila.", [m["fact"] for m in server.store.memory_list()])

    async def test_owner_disagreement(self):
        self.seed(FULL)
        await self.ask("M02", {11: None}, expected={1: KEEP})
        self.check({1: FULL})

    async def test_stale_plan_rollback(self):
        self.seed(COLOR, BRAND)
        with self.assertRaises(ValueError):
            server.store.apply_confirmed_batch([
                dict(action="delete", id=1, before=COLOR, anchor="csavarhúzóm"),
                dict(action="delete", id=2, before=PLACE, anchor="csavarhúzóm")])
        self.check({1: COLOR, 2: BRAND})

    async def test_unique_conflict_rolls_back_history(self):
        self.seed(COLOR, FULL, KEEP)
        old = server.store.add_turn(FULL, "Ok")
        result = await self.ask("M05", {1: None, 2: KEEP}, count=4, row_delete_ids=[1])
        self.assertEqual(result["status"], "error")
        self.check({1: COLOR, 2: FULL, 3: KEEP})
        self.assertEqual([t["id"] for t in server.store.current_turns(server.store.pending())], [old])

    async def test_more_than_eight_rows(self):
        self.seed(*(BASE+f"adata {i}." for i in range(9)))
        await self.ask("M07", dict.fromkeys(range(1, 10)), "all", count=9)
        self.check({})

    async def test_truncated_candidates_no_writes(self):
        self.seed()
        server.store.apply([dict(action="add", fact=BASE+f"adata {i}.") for i in range(130)])
        before = server.store.memory_list()
        result = await self.ask("M07", dict.fromkeys(range(12, 142)), "all", count=130)
        self.assertIn("?", result["message"])
        self.assertEqual(before, server.store.memory_list())

    async def test_unrelated_compound_not_suppressed(self):
        self.seed(FULL)
        server.store.add_turn(OTHER[10], "Rendben")
        await self.ask("M02", {1: KEEP})
        self.assertEqual(len(server.store.current_turns(server.store.pending())), 1)

    async def test_valid_single(self):
        self.seed(COLOR)
        result = await self.ask("M06", {1: None}, "single", count=1)
        self.assertEqual(result["status"], "confirmed")
        self.check({})

    async def test_disagreeing_object_set(self):
        self.seed(COLOR, BRAND)
        self.model.json_answer = audited_answers(side_effect=[
            dict(scope="all", removed=2, target="csavarhúzómról", object_ids=[1, 2, 11],
                 operations=[dict(action="delete", id=i) for i in [1, 2, 11]]),
            dict(scope="all", removed=2, attributes=2, target="csavarhúzómról", object_ids=[1, 2],
                 rows=[dict(id=i, anchor="csavarhúzóm", after=None) for i in [1, 2]])])
        request = AsyncMock()
        request.json.return_value = {"utterance": M["M07"]}
        result = json.loads((await server.manage(request)).text)
        self.assertEqual(result["status"], "not_found")
        self.check({1: COLOR, 2: BRAND})
        self.assertEqual([row["id"] for row in self.model.json_answer.await_args.args[1]["proposal"]["operations"]], [1, 2, 11])

    async def test_unreviewed_retain_cannot_shorten_row(self):
        self.seed(FULL)
        self.model.json_answer = AsyncMock(return_value={
            "operations": [dict(action="update", id=1, fact=COLOR)]})
        request = AsyncMock()
        request.json.return_value = {"utterance": M["M08"]}
        result = json.loads((await server.manage(request)).text)
        self.assertIn("?", result["message"])
        self.check({1: FULL})

    async def test_pending_explicit_deletion_not_replayed(self):
        self.seed(FULL)
        request = AsyncMock()
        request.json.return_value = {"user": M["M02"], "assistant": "Nem sikerült.",
                                     "memory_action": "rejected"}
        self.assertEqual((await server.log_turn(request)).status, 200)
        self.model.learn = AsyncMock(return_value=[dict(action="delete", id=1)])
        await server.process_pending()
        self.check({1: FULL})
        self.model.learn.assert_not_awaited()

    async def test_deadline_while_waiting_does_not_start_ai(self):
        request = AsyncMock()
        request.json.return_value = {"utterance": M["M01"]}
        async with server.lock:
            with patch.object(server, "MANAGE_BUDGET", .01, create=True):
                result = await asyncio.wait_for(server.manage(request), .3)
        self.assertEqual(json.loads(result.text)["status"], "error")
        self.model.json_answer.assert_not_awaited()

    async def test_deadline_rollback_includes_history(self):
        self.seed(FULL)
        old = server.store.add_turn(FULL, "Ok")
        def expired():
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            server.store.apply_confirmed_batch(
                [dict(action="update", id=1, before=FULL, anchor="csavarhúzóm", fact=KEEP)],
                before_commit=expired)
        self.check({1: FULL})
        self.assertEqual([r["id"] for r in server.store.current_turns(server.store.pending())], [old])

    async def test_cancel_resistant_model_cannot_write_after_deadline(self):
        async def late(*args):
            try:
                await asyncio.sleep(.05)
            except asyncio.CancelledError:
                pass
            return [dict(action="add", fact=FULL)]
        self.model.manage = late
        request = AsyncMock()
        request.json.return_value = {"utterance": M["M01"]}
        with patch.object(server, "MANAGE_BUDGET", .01, create=True):
            result = await server.manage(request)
        self.assertEqual(json.loads(result.text)["status"], "error")
        self.assertFalse(server.store.memory_list())

    async def test_learning_cannot_reintroduce_concurrently_deleted_detail(self):
        self.seed(FULL)
        server.store.add_turn(FULL, "Ok")
        started, release = asyncio.Event(), asyncio.Event()
        async def slow(*args):
            started.set()
            await release.wait()
            return [dict(action="add", fact=FULL)]
        self.model.learn = AsyncMock(side_effect=slow)
        worker = asyncio.create_task(server.process_pending())
        try:
            await asyncio.wait_for(started.wait(), 1)
            result = await asyncio.wait_for(self.ask("M02", {1: KEEP}), .5)
            self.assertEqual(result["status"], "confirmed")
        finally:
            release.set()
            await worker
        self.check({1: KEEP})
        self.assertFalse(server.store.pending())
        self.model.learn.assert_awaited_once()

    async def test_planner_instructions_are_operation_specific(self):
        self.model.json_answer = AsyncMock(return_value={})
        for case, kind in [("M01", "add"), ("M02", "delete"), ("M04", "update")]:
            await self.model.manage(M[case], kind, [])
            prompt = self.model.json_answer.await_args.args[0]
            self.assertLess(len(prompt), 2200)
            if kind == "add":
                self.assertIn("retain", prompt)
            if kind == "delete":
                self.assertNotIn("action add", prompt)
            else:
                self.assertNotIn("single =", prompt)

    async def test_unrelated_append_does_not_repeat_extraction(self):
        server.store.add_turn(FULL, "Ok")
        async def append_during_first_call(*args):
            if self.model.learn.await_count == 1:
                server.store.add_turn("A sálam lila.", "Ok")
            return []
        self.model.learn = AsyncMock(side_effect=append_during_first_call)
        await server.process_pending()
        self.assertEqual([[r["user_text"] for r in call.args[0]]
                          for call in self.model.learn.await_args_list], [[FULL], ["A sálam lila."]])

    async def test_disconnected_client_cannot_commit(self):
        from unittest.mock import Mock
        request = Mock(spec=server.web.Request)
        request.json = AsyncMock(return_value={"utterance": M["M01"]})
        request.transport.is_closing.return_value = False
        async def disconnected(*args):
            request.transport.is_closing.return_value = True
            return [dict(action="add", fact=FULL)]
        self.model.manage = disconnected
        result = await server.manage(request)
        self.assertEqual(json.loads(result.text)["status"], "error")
        self.assertFalse(server.store.memory_list())

    async def test_stale_learning_is_bounded_and_stays_pending(self):
        old = server.store.add_turn(FULL, "Ok")
        async def conflict(*args):
            n = self.model.learn.await_count
            if n > 2:
                raise AssertionError("unbounded replanning")
            server.store.apply([dict(action="add", fact=f"Független adat {n}.")])
            return [dict(action="add", fact=FULL)]
        self.model.learn = AsyncMock(side_effect=conflict)
        await server.process_pending()
        self.assertEqual(self.model.learn.await_count, 2)
        self.assertEqual([r["id"] for r in server.store.pending()], [old])
        self.assertNotIn(FULL, [r["fact"] for r in server.store.memory_list()])

    async def test_edit_rejected_if_target_changed_during_inference(self):
        self.seed(BASE + "kék.")
        async def concurrent(*args):
            server.store.apply([dict(action="update", id=1, fact=COLOR)])
            return [dict(action="update", id=1, fact=FULL)]
        self.model.manage = concurrent
        request = AsyncMock()
        request.json.return_value = {"utterance": M["M01"]}
        result = await server.manage(request)
        self.assertEqual(json.loads(result.text)["status"], "error")
        self.check({1: COLOR})
