"""Second-stage read-only decision-model screening; not a production router."""
import argparse
import json
import math
from pathlib import Path
from time import perf_counter

from semantic_routing_lab import LABELS, load_corpus, measure, calibrate, summarize

MODEL = "fastino/GLiNER2.5-multi-Decide"
# Domain definitions, not individual utterance patterns. No examples from holdout.
DESCRIPTIONS = {
    "memory": "Tartósan megjegyzett személyes tény, preferencia vagy tárgy helye: mentés, javítás, törlés, visszakeresés. Nem élő szenzor vagy naptáresemény.",
    "calendar": "Naptári bejegyzés, időpont, eseménysorozat lekérdezése, létrehozása, átütemezése, törlése. Nem személyes értesítés.",
    "reminder": "Jövőbeli értesítés meghatározott tartalommal, címzettel, idővel vagy állapotfeltétellel; emlékeztetők listája és kezelése. Nem egyszerű visszaszámlálás vagy kiszámított indulás.",
    "travel": "Érkezési határidő vagy forgalom alapján kiszámítandó indulás és indulási értesítés. Nem általános útvonaltervezési kérdés.",
    "timer": "Egyszerű visszaszámlálás indítása, állapota vagy módosítása, illetve puszta időtartam utáni jelzés tartalom és címzett nélkül.",
    "ha": "Okosotthon eszközének azonnali vezérlése vagy aktuális állapotának lekérdezése. Nem egy tárgy megjegyzett tárolási helye.",
    "music": "Zene vagy előadó lejátszása, lejátszási lista, számváltás, lejátszás állapota és vezérlése.",
    "todo": "Bevásárlólista vagy feladatlista elemeinek olvasása, hozzáadása, törlése vagy teljesítése.",
    "other": "Általános információs kérdés, idézett vagy elbeszélt parancs, tiltás vagy nem végrehajtandó kijelentés.",
    "mixed": "Több egyértelmű, önálló kérés különböző feladatkörökben, nem csupán egy művelet tárgyában említett másik feladatkör.",
    "clarify": "Nem egyértelmű művelet vagy hivatkozás, hiányzó előzmény, önmagában értelmezhetetlen jóváhagyás. Visszakérdezést igényel.",
}

def make_backend(model, device):
    from semantic_router import DecisionRouter, Route
    from semantic_router.decision_models import GLiNER2DecisionModel
    router = DecisionRouter(
        model=GLiNER2DecisionModel(name=model, device=device),
        routes=[Route(name=label, description=DESCRIPTIONS[label]) for label in LABELS],
        instructions="Mi a magyar felhasználó tényleges kérése? A fő szándékot válaszd, ne az idézett szavak témáját. Hiányzó kontextust ne találj ki.",
    )
    def score(text):
        choices = router(text, limit=None, threshold=0.0)
        scores = dict.fromkeys(LABELS, 0.0)
        seen = set()
        for choice in choices:
            if choice.name not in scores or choice.name in seen:
                raise ValueError(f"Unexpected decision: {choice.name}")
            value = float(choice.confidence)
            if not math.isfinite(value):
                raise ValueError("Non-finite decision score")
            seen.add(choice.name)
            scores[choice.name] = value
        if not seen:
            return dict.fromkeys(LABELS, 0.0)
        return scores
    return score

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    corpus = load_corpus(Path(__file__).with_name("semantic_routing_hu.json"))
    start = perf_counter()
    score = make_backend(args.model, args.device)
    init_ms = (perf_counter()-start)*1000
    start = perf_counter()
    score("Ez egy bemelegítő teszt, nem végrehajtandó kérés.")
    warmup_ms = (perf_counter()-start)*1000
    calibration = measure(corpus["calibration"], score)
    thresholds = calibrate(calibration)
    screening = measure(corpus["holdout"], score)
    result = dict(backend="decision", model=args.model, device=args.device,
        init_ms=round(init_ms,3), warmup_ms=round(warmup_ms,3),
        thresholds=[v if math.isfinite(v) else None for v in thresholds],
        calibration=summarize(calibration,thresholds),
        screening=summarize(screening,thresholds), authorization=False,
        note="Previously inspected screening set; independent unseen validation is required.")
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({k:{a:b for a,b in v.items() if a!="details"} if k in ("calibration","screening") else v for k,v in result.items()},ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()
