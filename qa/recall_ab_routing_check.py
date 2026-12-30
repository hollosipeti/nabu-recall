"""Offline DEV routing regression using synthetic SQLCipher and a fake selector."""
import asyncio
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from ai import AI
import assist_memory_ab_bridge as bridge

async def run(app, path):
    endpoint = next(route.handler for route in app.router.routes()
                    if route.resource.canonical == "/bridge/recall")

    async def lookup(query, history=()):
        async def data():
            return {"query":query,"active_history":list(history),"on_demand":True}
        response = await endpoint(SimpleNamespace(json=data))
        metric = json.loads((path/"samples.jsonl").read_text().splitlines()[-1])
        return json.loads(response.text), metric

    selected, metric = await lookup("Hol találom Márta ütvefúróját?")
    assert metric["route"] == "fallback_invalid_ids", metric
    assert metric["reused_plan"] and metric["reused_reads"] == 1, metric
    assert metric["model_calls"] == 2, metric
    assert "kék szerszámosládában" in selected["context"] and "sufni" not in selected["context"]

    miss, metric = await lookup("Hol van Dóra lakatja jelenleg?")
    assert metric["route"] == "retired" and metric["model_calls"] == 0, metric
    assert "NO CURRENT FACT" in miss["context"] and "doboz" not in miss["context"]

    past, metric = await lookup("Hol volt régen Dóra lakatja?")
    assert metric["route"] == "fallback_invalid_ids" and metric["reused_plan"], metric
    assert metric["model_calls"] == 2 and metric["reused_reads"] >= 1, metric
    assert "EXPLICIT PAST-STATE" in past["context"] and "dobozban" in past["context"]

    ambiguity, metric = await lookup("Milyen színű a hátizsák?")
    assert metric["route"] == "clarify" and metric["model_calls"] == 0, metric
    assert ambiguity["context"] == "RECALL SUBJECT AMBIGUOUS."

    followup, metric = await lookup("És milyen színű?", (
        {"role":"user","id":0,"text":"Ernő hátizsákjáról kérdeznék."},
        {"role":"assistant","id":1,"text":"Mit szeretnél tudni róla?"},
    ))
    assert metric["route"] == "index_followup" and metric["model_calls"] == 0, metric
    assert "sárga" in followup["context"] and "bordó" not in followup["context"]

    unresolved, metric = await lookup("Melyik emlegetett tárgyra gondolt az előző beszélgetés?")
    assert metric["route"] == "reference" and not metric["reused_plan"], metric
    assert unresolved["context"] is not None

    changed, metric = await lookup("Hol találom Márta ütvefúróját pontosan?")
    assert metric["route"] == "fallback_changed", metric
    assert metric["reused_plan"] and metric["reused_reads"] == 0, metric
    assert metric["model_calls"] == 2, metric
    assert "próbaszekrényben" in changed["context"] and "kék szerszámosládában" not in changed["context"]


async def fake_provider(self, instruction, payload, **_kwargs):
    if instruction.startswith("Select evidence IDs, do not answer."):
        if payload["query"].endswith("pontosan?"):
            import server
            before = next(row["fact"] for row in payload["memories"] if row["fact"].startswith("Márta: ütvefúró"))
            bridge.shadow.update_projection(server.store, before, "a próbaszekrényben")
        return {"memory_ids":[-1],"turn_ids":[-1],"uncertain":False}
    if instruction.startswith("Plan keyword"):
        return {"terms":["tárgy"],"historical":True}
    memories=payload.get("memories", [])
    turns=payload.get("turns", [])
    return {
        "memory_ids":[row["id"] for row in memories if row["fact"].startswith("Márta: ütvefúró")],
        "turn_ids":[row["id"] for row in turns if "Dóra lakatja" in row["user_text"]],
    }

def main():
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"routed"
        os.environ["NABU_AB_TOKEN"]="offline-only"
        with patch.object(sys, "argv", ["bridge","--mode","combined","--routing","--directory",str(path)]), \
             patch.object(bridge.benchmark,"read_configured_key",return_value="offline-only"), \
             patch.object(AI,"json_answer",fake_provider), \
             patch.object(bridge.web,"run_app",side_effect=lambda app, **_: asyncio.run(run(app,path))):
            bridge.main()
    print("7 offline route/validity checks PASS")


if __name__ == "__main__":
    main()
