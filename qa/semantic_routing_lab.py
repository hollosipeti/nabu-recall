"""Offline-by-default, read-only domain routing benchmark. No HA or APP imports."""
import argparse
import json
import math
import statistics
from pathlib import Path
from time import perf_counter

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
ROOT = Path(__file__).resolve().parent
LABELS = ("memory", "calendar", "reminder", "travel", "timer", "ha", "music", "todo", "other", "mixed", "clarify")


def load_corpus(path):
    corpus = json.loads(path.read_text(encoding="utf-8"))
    if set(corpus) != {"train", "calibration", "holdout"}:
        raise ValueError("Exactly three independent splits are required")
    seen = set()
    for split, cases in corpus.items():
        if not cases:
            raise ValueError(f"Empty split: {split}")
        for label, text in cases:
            key = " ".join(text.casefold().strip(" .!?").split())
            if label not in LABELS or not key or key in seen:
                raise ValueError(f"Invalid or duplicate example: {split}: {text}")
            seen.add(key)
    if set(label for label, _ in corpus["train"]) != set(LABELS):
        raise ValueError("Every label needs training examples")
    return corpus


def decision(scores, minimum, margin):
    """Scores are similarities, not probabilities. This never authorizes tools."""
    if (set(scores) != set(LABELS) or
            any(not math.isfinite(s) for s in scores.values())):
        return "clarify"
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    (first, best), (_, second) = ranked[:2]
    if first == "clarify" or best < minimum or best - second <= margin:
        return "clarify"
    return first


def lexical_backend(train):
    from sklearn.feature_extraction.text import TfidfVectorizer
    labels = [label for label, _ in train]
    vec = TfidfVectorizer(analyzer="char", ngram_range=(2, 5), sublinear_tf=True)
    matrix = vec.fit_transform([text for _, text in train])

    def score(text):
        similarities = (matrix @ vec.transform([text]).T).toarray().ravel()
        return {label: float(max(s for l, s in zip(labels, similarities) if l == label)) for label in LABELS}
    return score


def aurelio_backend(train, model):
    # Aurelio Semantic Router v1 API. Explicitly use a multilingual model, not the English default.
    from semantic_router import IndexedRouter, Route
    from semantic_router.encoders import FastEmbedEncoder
    routes = [Route(name=label, utterances=[text for l, text in train if l == label]) for label in LABELS]
    router = IndexedRouter(encoder=FastEmbedEncoder(name=model), routes=routes,
                           top_k=len(train), aggregation="max")

    def score(text):
        # Request every route with a nonnegative score before applying our independent abstention policy.
        choices = router(text, limit=None, threshold=0.0)
        result = dict.fromkeys(LABELS, 0.0)
        for choice in choices:
            if choice.name not in result:
                raise ValueError(f"Unexpected route: {choice.name}")
            result[choice.name] = float(choice.confidence)
        return result
    return score


CLOUD_INSTRUCTIONS = """Classify the Hungarian user's communicative intent, not the topic of a quoted sentence. Return only the specified route. memory: remembered facts, preferences, locations; calendar: calendar events; reminder: future notification with content, recipient or condition; travel: departure notification calculated from arrival deadline/route; timer: simple countdown including bare 'szólj öt perc múlva'; ha: live home state or device control; music: playback; todo: task/shopping list; other: general question or quoted/reported/negated instruction; mixed: multiple clear independent domains; clarify: ambiguous target or missing context. Do not invent missing context. Never execute anything."""


def cloud_backend(model):
    from openai import OpenAI
    client = OpenAI(timeout=30.0, max_retries=0)
    schema = {"type": "object", "properties": {"route": {"type": "string", "enum": list(LABELS)}},
              "required": ["route"], "additionalProperties": False}

    def classify(text):
        response = client.responses.create(model=model, instructions=CLOUD_INSTRUCTIONS, input=text,
            store=False, text={"format": {"type": "json_schema", "name": "intent_route", "strict": True, "schema": schema}})
        route = json.loads(response.output_text)["route"]
        return route if route in LABELS else "clarify"
    return classify


def calibrate(rows):
    # The holdout is never used to choose thresholds. Zero wrong accepted routes on calibration
    # is a conservative selection rule, not evidence that production is safe.
    candidates = [(0.0, 0.0), (float("inf"), 0.0)]
    scores, gaps = {0.0}, {0.0}
    for _, _, values, _ in rows:
        top = sorted(values.values(), reverse=True)
        scores.update((top[0], math.nextafter(top[0], math.inf)))
        gaps.add(max(0.0, top[0] - top[1]))
    candidates.extend((s, g) for s in scores for g in gaps)
    def rank(pair):
        predictions = [(gold, decision(values, *pair)) for gold, _, values, _ in rows]
        wrong = sum(p != "clarify" and p != gold for gold, p in predictions)
        right = sum(p == gold and p != "clarify" for gold, p in predictions)
        return (-wrong, right, pair[0], pair[1])
    return max(candidates, key=rank)


def measure(cases, backend):
    rows = []
    for gold, text in cases:
        t = perf_counter()
        result = backend(text)
        rows.append((gold, text, result, (perf_counter() - t) * 1000))
    return rows


def summarize(rows, thresholds=None):
    details = []
    for gold, text, result, ms in rows:
        pred = decision(result, *thresholds) if thresholds is not None else result
        details.append(dict(expected=gold, predicted=pred, text=text, latency_ms=round(ms, 3)))
    n = len(details)
    accepted = sum(x["predicted"] != "clarify" for x in details)
    wrong = sum(x["predicted"] not in ("clarify", x["expected"]) for x in details)
    correct = sum(x["predicted"] == x["expected"] for x in details)
    times = sorted(x[3] for x in rows)
    return dict(n=n, exact=correct, accepted=accepted, wrong_accepted=wrong,
                correctly_abstained=sum(x["predicted"] == x["expected"] == "clarify" for x in details),
                raw_top1=sum(max(x[2], key=x[2].get)==x[0] for x in rows) if thresholds is not None else None,
                abstained_clear=sum(x["predicted"] == "clarify" and x["expected"] != "clarify" for x in details),
                p50_ms=round(statistics.median(times), 3), p95_ms=round(times[math.ceil(0.95*n)-1], 3), details=details)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("lexical", "aurelio", "cloud"), default="lexical")
    parser.add_argument("--corpus", type=Path, default=ROOT / "semantic_routing_hu.json")
    parser.add_argument("--model", help="Embedding or cloud model identifier")
    parser.add_argument("--allow-cloud", action="store_true", help="Send benchmark text to OpenAI; never HA data")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    corpus = load_corpus(args.corpus)
    if args.backend == "cloud" and not (args.allow_cloud and args.model):
        parser.error("Cloud mode requires --allow-cloud and an explicit --model")
    t = perf_counter()
    if args.backend == "lexical":
        backend = lexical_backend(corpus["train"])
    elif args.backend == "aurelio":
        backend = aurelio_backend(corpus["train"], args.model or MODEL)
    else:
        backend = cloud_backend(args.model)
    init_ms = (perf_counter() - t) * 1000
    calibration = measure(corpus["calibration"], backend)
    thresholds = calibrate(calibration) if args.backend != "cloud" else None
    holdout = measure(corpus["holdout"], backend)
    threshold_report = None if thresholds is None else [x if math.isfinite(x) else None for x in thresholds]
    report = dict(backend=args.backend, model=args.model or (MODEL if args.backend == "aurelio" else None),
                  init_ms=round(init_ms, 3), thresholds=threshold_report,
                  calibration=summarize(calibration, thresholds), holdout=summarize(holdout, thresholds),
                  authorization=False, note="Domain classification only, not a production safety or end-to-end HA test.")
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({k: {a:b for a,b in v.items() if a != "details"} if k in ("calibration", "holdout") else v
                      for k,v in report.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
