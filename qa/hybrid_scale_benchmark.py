"""Dev-only FP32/SQLCipher load test; synthetic sources, no API requests."""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path
import resource
import statistics
import tempfile
import time

from embedding_cache import EmbeddingCache
from encoder_arbiter import EncoderArbiter
from hybrid_fixture import DOCUMENTS, CASES
from hybrid_retrieval import Retrieval
from hybrid_search import Document
from hybrid_search_vectorized import VectorizedHybridIndex
from hybrid_search_onnx import local_onnx_encoder
from store import Store

MODEL = "multilingual-e5-small:fd1525a9fd15316a2d503bf26ab031a61d056e98:onnx-fp32:pool-v1:passage-v1"

ITEMS = ("mérőműszer","varrókészlet","kerti olló","biciklipumpa","festőhenger",
         "fúrószár","hálózati kábel","hőmérő","kempingszék","virágcserép",
         "szerszámtáska","teafilter","kulcstartó","porszívócső","cipőkefe",
         "hangszórókábel","elemlámpa","fakanál","konyhai mérleg","hosszabbító")
PLACES = ("kamra","pince","garázs","műhely","előszoba","padlás","mosókonyha",
          "vendégszoba","dolgozószoba","kert","terasz","konyha","hálószoba",
          "nappali","tároló","erkély")
COLORS = ("piros","kék","zöld","barna","szürke","fehér","fekete","sárga")
PEOPLE = ("Bálint","Júlia","Tamás","Orsolya","Gergő","Dóra","András","Kata")

def corpus(size):
    if not len(DOCUMENTS) <= size <= 10000:
        raise ValueError("Invalid scale corpus size")
    docs = list(DOCUMENTS)
    # Nested deterministic corpus; different natural subjects/actions, not
    # repeated vector copies. Explicitly artificial distractors, not real data.
    for i in range(size-len(docs)):
        item = ITEMS[i % len(ITEMS)]
        place = PLACES[(i//len(ITEMS)) % len(PLACES)]
        color = COLORS[(i//(len(ITEMS)*len(PLACES))) % len(COLORS)]
        person = PEOPLE[(i//(len(ITEMS)*len(PLACES)*len(COLORS))) % len(PEOPLE)]
        number = 1+i//2
        if i%2==0:
            text = f"{person} {color} {item} eszköze a {place} {number}. jelű rekeszében van."
            docs.append(Document("memory",10000+i,text))
        else:
            text = (f"Felhasználó: {person} a {place} {number}. jelű rekeszében "
                    f"ellenőrizte a {color} {item} állapotát. Asszisztens: Rendben.")
            docs.append(Document("turn",10000+i,text))
    return docs

def stats(values):
    ordered = sorted(values)
    if not ordered:
        return None
    return {"count":len(ordered),"median_ms":round(statistics.median(ordered),3),
            "p95_ms":round(ordered[max(0,(95*len(ordered)+99)//100-1)],3),
            "max_ms":round(ordered[-1],3)}

def elapsed(start):
    return (time.perf_counter()-start)*1000

def insert(store, docs, now):
    with store.db:
        for doc in docs:
            if doc.kind=="memory":
                store.db.execute("INSERT INTO memories(id,created,updated,fact) VALUES(?,?,?,?)",
                                 (doc.id,now,now,doc.text))
            else:
                user,assistant = doc.text.removeprefix("Felhasználó: ").split(" Asszisztens: ",1)
                store.db.execute("INSERT INTO turns(id,created,user_text,assistant_text,processed) VALUES(?,?,?,?,1)",
                                 (doc.id,now,user,assistant))

def includes(result, memories, turns):
    # A fallback is not a successful hybrid retrieval, even if a test stub
    # happens to contain matching evidence.
    return (result.path=="hybrid" and set(memories).issubset(r["id"] for r in result.memories)
            and set(turns).issubset(r["id"] for r in result.turns))

async def populate(cache, arbiter):
    count=0
    start=time.perf_counter()
    while True:
        batch=cache.pending(limit=32)
        if not batch:
            break
        vectors=await arbiter.infer(["passage: "+s.text for s in batch])
        if len(vectors)!=len(batch):
            raise RuntimeError("Incomplete scale batch")
        for snap,vector in zip(batch,vectors):
            if not cache.put(snap,vector):
                raise RuntimeError("Unexpected synthetic source change")
            count+=1
        await asyncio.sleep(0)
    return {"indexed":count,"milliseconds":round(elapsed(start),3)}

async def run(model_path, sizes):
    start=time.perf_counter()
    encode=local_onnx_encoder(model_path,backend="onnx-fp32")
    load_ms=elapsed(start)
    arbiter=EncoderArbiter(encode,max_foreground=4)
    legacy_calls=[]
    async def legacy(query):
        legacy_calls.append(1)
        return [],[]
    reports=[]
    heartbeat=[]
    stop=asyncio.Event()
    async def pulse():
        while not stop.is_set():
            start=time.perf_counter()
            await asyncio.sleep(.01)
            heartbeat.append(max(0,elapsed(start)-10))
    ticker=asyncio.create_task(pulse())
    try:
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/"scale.sqlite3")
            try:
                cache=EmbeddingCache(store,MODEL,384)
                previous=0
                for size in sizes:
                    heartbeat.clear()
                    docs=corpus(size)
                    insert(store,docs[previous:],int(time.time()))
                    indexing=await populate(cache,arbiter)
                    previous=size
                    retrieval=Retrieval(cache,arbiter,legacy,timeout=10,index_factory=VectorizedHybridIndex)
                    reference=Retrieval(cache,arbiter,legacy,timeout=10)
                    query=CASES[0][1]
                    # Cold index includes actual SQLCipher snapshot and feature
                    # preparation. Separate model loading and embedding backfill.
                    start=time.perf_counter()
                    cold=await retrieval.retrieve(query,eligible=True)
                    cold_ms=elapsed(start)
                    if cold.path!="hybrid":
                        raise RuntimeError("Cold retrieval failed: "+cold.reason)
                    times=[]
                    reference_times=[]
                    rank_drift=[]
                    regressions=[]
                    reference_missing=[]
                    missing=[]
                    paths=Counter()
                    for i,(_,query,mem,turns) in enumerate(CASES,1):
                        start=time.perf_counter()
                        result=await retrieval.retrieve(query,eligible=True)
                        times.append(elapsed(start))
                        paths[result.path+":"+result.reason]+=1
                        start=time.perf_counter()
                        original_result=await reference.retrieve(query,eligible=True)
                        reference_times.append(elapsed(start))
                        original_ok=includes(original_result,mem,turns)
                        candidate_ok=includes(result,mem,turns)
                        if not original_ok:
                            reference_missing.append(i)
                        if original_ok and not candidate_ok:
                            regressions.append(i)
                        if (original_result.path!=result.path or
                            [r["id"] for r in original_result.memories]!=[r["id"] for r in result.memories] or
                            [r["id"] for r in original_result.turns]!=[r["id"] for r in result.turns]):
                            rank_drift.append(i)
                        if not candidate_ok:
                            missing.append(i)
                    wider={}
                    for k in (80,160):
                        retrieval.limit=k
                        wide_times=[]
                        wide_missing=[]
                        for i,(_,query,mem,turns) in enumerate(CASES,1):
                            start=time.perf_counter()
                            result=await retrieval.retrieve(query,eligible=True)
                            wide_times.append(elapsed(start))
                            if not includes(result,mem,turns):
                                wide_missing.append(i)
                        wider[str(k)]={"complete":len(CASES)-len(wide_missing),
                                       "missing_cases":wide_missing,"warm":stats(wide_times)}
                    retrieval.limit=40
                    # Compare the real 250ms experimental budget on a warm index.
                    retrieval.timeout=.25
                    deadline_paths=Counter()
                    deadline_times=[]
                    for _,query,mem,turns in CASES[:30]:
                        start=time.perf_counter()
                        result=await retrieval.retrieve(query,eligible=True)
                        deadline_times.append(elapsed(start))
                        deadline_paths[result.path+":"+result.reason]+=1
                    retrieval.timeout=10
                    parallel=[]
                    for width in (2,4):
                        async def one(case):
                            _,query,mem,turns=case
                            start=time.perf_counter()
                            result=await retrieval.retrieve(query,eligible=True)
                            return elapsed(start),includes(result,mem,turns),result.path
                        values=await asyncio.gather(*(one(c) for c in CASES[:width]))
                        parallel.append({"width":width,"latency":stats([v[0] for v in values]),
                                         "complete":sum(v[1] for v in values),
                                         "paths":dict(Counter(v[2] for v in values))})
                    # Metadata-only mutation invalidates warm index but needs no
                    # embedding; a content change must use fallback until reindexed.
                    with store.db:
                        store.db.execute("UPDATE memories SET updated=updated+1 WHERE id=1")
                    start=time.perf_counter()
                    metadata=await retrieval.retrieve(CASES[0][1],eligible=True)
                    metadata_ms=elapsed(start)
                    original=store.db.execute("SELECT fact FROM memories WHERE id=1").fetchone()[0]
                    with store.db:
                        store.db.execute("UPDATE memories SET fact=? WHERE id=1",
                                         ("Szintetikus ideiglenes módosítás.",))
                    changed=await retrieval.retrieve(CASES[0][1],eligible=True)
                    with store.db:
                        store.db.execute("UPDATE memories SET fact=? WHERE id=1",(original,))
                    repair=await populate(cache,arbiter)
                    restored=await retrieval.retrieve(CASES[0][1],eligible=True)
                    checks={"metadata_rebuild":metadata.path=="hybrid",
                            "mutation_fallback":changed.path=="legacy" and changed.reason=="index_unavailable",
                            "restored_evidence":includes(restored,CASES[0][2],CASES[0][3]),
                            "indexed_expected":indexing["indexed"]==size-(sizes[sizes.index(size)-1] if sizes.index(size)>0 else 0)}
                    report={"documents":size,"cases":len(CASES),"indexing":indexing,
                            "cold_ms":round(cold_ms,3),"warm":stats(times),
                            "complete":len(CASES)-len(missing),"missing_cases":missing,
                            "reference":{"warm":stats(reference_times),"missing_cases":reference_missing},
                            "rank_drift":rank_drift,"regressions":regressions,"wider":wider,
                            "paths":dict(paths),"deadline_250ms":{"paths":dict(deadline_paths),"latency":stats(deadline_times)},
                            "parallel":parallel,"metadata_rebuild_ms":round(metadata_ms,3),
                            "repair":repair,"checks":checks,"event_loop_lag":stats(heartbeat),
                            "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
                    reports.append(report)
                    print("SCALE_RESULT",json.dumps(report,ensure_ascii=False),flush=True)
            finally:
                store.db.close()
    finally:
        stop.set()
        await ticker
        await arbiter.close()
    return {"scope":"synthetic FP32 candidate retrieval, no paid API or final answer evaluation",
            "model_load_ms":round(load_ms,3),"reports":reports,"legacy_stub_calls":len(legacy_calls)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-path",required=True)
    parser.add_argument("--sizes",type=int,nargs="+",default=[1000,5000,10000])
    parser.add_argument("--output",default="hybrid-scale.json")
    args=parser.parse_args()
    if args.sizes!=sorted(set(args.sizes)) or any(not len(DOCUMENTS)<=n<=10000 for n in args.sizes):
        parser.error("Sizes must be increasing and between fixture size and 10000")
    report=asyncio.run(run(args.model_path,args.sizes))
    Path(args.output).write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    # Keep the original quality gate visible: no silent widening or discarded cases.
    return int(any(r["missing_cases"] or r["rank_drift"] or r["regressions"] or not all(r["checks"].values())
                   or any(p["complete"]!=p["width"] for p in r["parallel"])
                   for r in report["reports"]))

if __name__=="__main__":
    raise SystemExit(main())
