"""Opt-in local E5 retrieval experiment; fixed synthetic fixtures only.

No HA, production DB, external embedding service or automatic model download.
The optional legacy comparison uses the current APP OpenAI search and Store
only on the synthetic corpus and requires --compare-legacy explicitly.
"""
import argparse
import asyncio
import json
import hashlib
import math
import os
from pathlib import Path
import statistics
import sys
import tempfile
from time import perf_counter

from hybrid_search import HybridIndex
from hybrid_fixture import DOCUMENTS, CASES, NEGATIVE_QUERIES

ROOT=Path(__file__).resolve().parents[1]


def stats(values):
    if not values:
        return None
    values=sorted(values)
    return {"count":len(values),"median_ms":round(statistics.median(values),3),
            "p95_ms":round(values[math.ceil(.95*len(values))-1],3)}


def coverage(ranked, expected):
    return None if not expected else len(set(ranked)&set(expected))/len(set(expected))


def complete(rank, mem, turns):
    return set(mem)<=set(rank["memory"]) and set(turns)<=set(rank["turn"])


def local_encoder(path):
    # Pre-downloaded model on disk; never auto-fetch a model or execute repo code.
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["TRANSFORMERS_OFFLINE"]="1"
    from sentence_transformers import SentenceTransformer
    model=SentenceTransformer(str(path),device="cpu",local_files_only=True,trust_remote_code=False)
    return lambda batch: model.encode(batch,normalize_embeddings=True,show_progress_bar=False)


async def compare_legacy(rows, repeats, limit, model):
    sys.path.insert(0,str(ROOT/"nabu_recall"))
    from ai import AI
    from store import Store
    from time import time
    key=os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("Missing OPENAI_API_KEY for explicit legacy comparison")
    ai=AI(key,model)
    with tempfile.TemporaryDirectory(prefix="recall-hybrid-synthetic-") as tmp:
        store=Store(Path(tmp)/"synthetic.sqlite3")
        try:
            # Map actual SQL IDs to fixture IDs. Old rows remain older than
            # distractors; all rows are within the 45-day journal window.
            maps={"memory":{},"turn":{}}
            for d in DOCUMENTS:
                if d.kind=="memory":
                    store.apply([{"action":"add","fact":d.text}])
                    actual=store.db.execute("SELECT id FROM memories WHERE fact=?",(d.text,)).fetchone()[0]
                else:
                    actual=store.add_turn(d.text,"","qa-synthetic",created=int(time()))
                maps[d.kind][actual]=d.id
            for row,case in zip(rows,[case for case in CASES for _ in range(repeats)]):
                _,query,mem,turns=case
                start=perf_counter()
                terms=await ai.search_terms(query)
                memories=store.memory_search(terms[:6]+store.memory_query_terms(query)[:6],limit=160)
                journal=store.candidates(terms)
                rank={"memory":[maps["memory"][m["id"]] for m in memories][:limit],
                      "turn":[maps["turn"][t["id"]] for t in journal][:limit]}
                row["legacy"]={"milliseconds":(perf_counter()-start)*1000,
                               "complete":complete(rank,mem,turns),
                               "memory_coverage":coverage(rank["memory"],mem),
                               "turn_coverage":coverage(rank["turn"],turns)}
                # Full current production candidate caps reported separately
                # from equal-K comparison. This is retrieval, not final answer.
                row["legacy_full_complete"]=complete(
                    {"memory":[maps["memory"][m["id"]] for m in memories],
                     "turn":[maps["turn"][t["id"]] for t in journal]},mem,turns)
            return ai.usage
        finally:
            await ai.close()
            store.db.close()


def candidate_diagnostics(rank, mem, turns):
    """Report exact missing fixture IDs, including partial compound requests."""
    return {"complete": complete(rank, mem, turns),
            "missing_memory": sorted(set(mem) - set(rank["memory"])),
            "missing_turn": sorted(set(turns) - set(rank["turn"])),
            "candidate_count": sum(len(ids) for ids in rank.values())}


def run(args,encode):
    started=perf_counter()
    index=HybridIndex(DOCUMENTS,encode)
    build_ms=(perf_counter()-started)*1000
    # Separate warm-up from measured online query latency.
    index.rank("Bemelegítés: hol található a mérőszalag?",limit=args.limit)
    rows=[]
    for n,(category,query,mem,turns) in enumerate(CASES,1):
        for repeat in range(args.repeats):
            start=perf_counter()
            result=index.rank(query,limit=args.limit)
            row={"case":n,"category":category,"repeat":repeat+1,"milliseconds":(perf_counter()-start)*1000}
            for method in ("lexical","semantic","hybrid"):
                rank={kind:result[kind][method] for kind in ("memory","turn")}
                row[method]={"complete":complete(rank,mem,turns),
                             "complete_at_5":complete({k:v[:5] for k,v in rank.items()},mem,turns),
                             "complete_at_10":complete({k:v[:10] for k,v in rank.items()},mem,turns),
                             "memory_coverage":coverage(rank["memory"],mem),
                             "turn_coverage":coverage(rank["turn"],turns)}
            row["diagnostics"]={kind:{"score":result[kind]["best_semantic_score"],
                                      "margin":result[kind]["semantic_margin"]} for kind in ("memory","turn")}
            # Keep the original measured K and its timing untouched. Wider
            # rankings are separate experiments, not changes to the quality gate.
            row["hybrid"].update(candidate_diagnostics(
                {kind: result[kind]["hybrid"] for kind in ("memory","turn")},mem,turns))
            row["wide"] = {}
            for k in (40,80):
                wide_start = perf_counter()
                wide = index.rank(query, limit=k)
                info = candidate_diagnostics(
                    {kind: wide[kind]["hybrid"] for kind in ("memory","turn")},mem,turns)
                info["milliseconds"] = (perf_counter()-wide_start)*1000
                row["wide"][str(k)] = info
            rows.append(row)
    report={"scope":"synthetic candidate retrieval only; not final answer correctness",
            "model_path":Path(args.model_path).name,"documents":len(DOCUMENTS),"cases":len(CASES),
            "limit_per_kind":args.limit,"index_build_ms":build_ms,
            "query_latency":stats([r["milliseconds"] for r in rows]),"rows":rows}
    # No-evidence probes cannot pass the positive evidence inclusion metric.
    # Record scores separately for future calibration; not a confidence gate.
    report["negative_probes"] = []
    for n, query in enumerate(NEGATIVE_QUERIES, 1):
        result = index.rank(query, limit=args.limit)
        report["negative_probes"].append({"case": n, "diagnostics": {
            kind: {"score": result[kind]["best_semantic_score"],
                   "margin": result[kind]["semantic_margin"]}
            for kind in ("memory", "turn")}})
    report["fixture_sha256"] = hashlib.sha256(json.dumps(
        {"documents": [(d.kind,d.id,d.text) for d in DOCUMENTS],
         "cases": CASES, "negative": NEGATIVE_QUERIES},
        ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    report["complete_evidence_at_k"] = {
        str(k): {method: sum(row[method]["complete_at_"+str(k)] for row in rows)
                 for method in ("lexical","semantic","hybrid")}
        for k in (5,10) if k <= args.limit}
    report["wide_hybrid"] = {
        str(k): {"complete": sum(row["wide"][str(k)]["complete"] for row in rows),
                 "missing_cases": sorted({row["case"] for row in rows if not row["wide"][str(k)]["complete"]}),
                 "latency": stats([row["wide"][str(k)]["milliseconds"] for row in rows]),
                 "mean_candidate_count": round(statistics.mean(
                     row["wide"][str(k)]["candidate_count"] for row in rows),2)}
        for k in (40,80)}
    report["missing_cases"] = sorted({row["case"] for row in rows if not row["hybrid"]["complete"]})
    if args.compare_legacy:
        report["legacy_usage"]=asyncio.run(compare_legacy(rows,args.repeats,args.limit,args.memory_model))
        report["legacy_query_latency"]=stats([r["legacy"]["milliseconds"] for r in rows])
    methods=["lexical","semantic","hybrid"]+(["legacy"] if args.compare_legacy else [])
    report["complete_evidence"]={m:sum(r[m]["complete"] for r in rows) for m in methods}
    report["by_category"]={c:{m:sum(r[m]["complete"] for r in rows if r["category"]==c)
                              for m in methods} | {"count":sum(r["category"]==c for r in rows)}
                           for c in sorted({r["category"] for r in rows})}
    if args.compare_legacy:
        report["hybrid_missed_legacy_cases"]=sorted({r["case"] for r in rows if r["legacy_full_complete"] and not r["hybrid"]["complete"]})
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute",action="store_true")
    parser.add_argument("--model-path",help="Local directory with a pre-downloaded multilingual E5 model")
    parser.add_argument("--backend",choices=("torch","onnx-fp32","onnx-int8","onnx-compact"),default="torch")
    parser.add_argument("--limit",type=int,default=20)
    parser.add_argument("--repeats",type=int,default=3)
    parser.add_argument("--compare-legacy",action="store_true",help="Paid OpenAI search on fixed synthetic corpus only")
    parser.add_argument("--memory-model",default="gpt-4.1-mini")
    parser.add_argument("--output",default="qa-hybrid-results.json")
    args=parser.parse_args()
    if not 1<=args.limit<=160 or not 1<=args.repeats<=20:
        parser.error("Invalid limit or repeats")
    if not args.execute:
        print(json.dumps({"mode":"dry-run","cases":len(CASES),"documents":len(DOCUMENTS),
                          "planned_query_embeddings":1+3*len(CASES)*args.repeats+len(NEGATIVE_QUERIES),
                          "planned_legacy_calls":len(CASES)*args.repeats if args.compare_legacy else 0}))
        return 0
    if not args.model_path or not Path(args.model_path).is_dir():
        parser.error("--execute requires a pre-downloaded local model directory")
    if args.compare_legacy and not os.environ.get("OPENAI_API_KEY"):
        parser.error("--compare-legacy requires OPENAI_API_KEY")
    started=perf_counter()
    if args.backend in ("onnx-fp32","onnx-int8","onnx-compact"):
        from hybrid_search_onnx import local_onnx_encoder
        encode=local_onnx_encoder(Path(args.model_path), backend=args.backend)
    else:
        encode=local_encoder(Path(args.model_path))
    model_load_ms=(perf_counter()-started)*1000
    report=run(args,encode)
    report["model_load_ms"]=model_load_ms
    report["backend"]=args.backend
    try:
        import resource
        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["peak_rss_bytes"]=rss if sys.platform=="darwin" else rss*1024
    except ImportError:
        report["peak_rss_bytes"]=None
    Path(args.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="rows"},ensure_ascii=False,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
