"""P-06: deterministic offline ranking exploration, never imported by the APP.

Synthetic, predeclared search-term lists. Real legacy Store methods via the
pinned QA fixture. Compare bounded ranking against all gold evidence, not just
the total hit count. No API, HA, credentials or production database.
"""
import json
import math
import statistics
import time

import search_effort_validation as v
import search_effort_probe as probe

BUDGETS = (4, 8, 16, 32)
SIZES = (180, 1000)


def fixture(name, query, terms, memories, journal, required=None, forbidden=()):
    gold = set(required if required is not None else
               [f"m:{i}" for i in range(1,len(memories)+1)] +
               [f"j:{i}" for i in range(1,len(journal)+1)])
    return {
        "id":name, "query":query, "terms":terms,
        "memories":tuple(memories),
        "turns":tuple((x,"Rendben.") for x in journal),
        "active_history":(),
        "gold":gold, "groups":tuple((x,) for x in sorted(gold)),
        "forbidden":set(forbidden),
    }


# New corpus, frozen before evaluating. Search terms are hand-authored,
# NOT actual outputs from the none-effort model. Broad cases deliberately
# exceed a small fixed K; compare complete evidence coverage per case.
SHELVES = tuple(f"A {color} jelölt irattartó a {i}. rekeszben van."
                for i,color in enumerate(("bordó","szürke","bézs","türkiz",
                    "ibolya","ezüst","arany","barna","fehér","fekete"),1))
ROOMS = tuple(f"A próba {room} radiátorának típusa R{i}."
              for i,room in enumerate(("háló","étkező","előszoba","műhely",
                    "nappali","kamra","pince","padlás"),1))
HISTORY = tuple(f"A kölcsönadott műszer a {i}. próbaalkalommal a {place} helyen volt."
                for i,place in enumerate(("pince","garázs","kamra","műhely",
                    "padlás","terasz","előszoba","tároló","nappali","erkély"),1))
CASES = (
    fixture("rare_phrase", "Merre van a borostyán nyelű csípőfogó?",
            ["borostyán nyelű csípőfogó","csípőfogó","fogó","nyél"],
            ["A borostyán nyelű csípőfogó a fiókban van.",
             "A kék nyelű csípőfogó a pincében van."],
            ["A borostyán nyelű csípőfogót a fiókba tettem."],
            ["m:1","j:1"],["m:2"]),
    fixture("common_term_rag", "Miből készült a lépcsőházunk korlátja?",
            ["lépcsőház korlát","korlát","lépcsőházunk","anyag"],
            ["A lépcsőház korlátja kovácsoltvas."],
            ["A lépcsőház korlátját kovácsoltvasból készítették."]),
    fixture("synonym", "Hol van a krova készlet?",
            ["krova","dugókulcs készlet","racsnis kulcs","készlet"],
            ["A dugókulcs-készlet a polcon van."],
            ["A dugókulcs-készletet a polcra tettem."]),
    fixture("accent", "Hol van a kek merotavcso?",
            ["kek merotavcso","kék mérőtávcső","mérőtávcső","távcső"],
            ["A kék mérőtávcső a műhelyben van."],
            ["A kék mérőtávcsövet a műhelybe tettem."]),
    fixture("two_attributes", "A sárgaréz csatlakozó milyen méretű és hol van?",
            ["sárgaréz csatlakozó","csatlakozó","méret","hely"],
            ["A sárgaréz csatlakozó 12 mm átmérőjű.",
             "A sárgaréz csatlakozó a bal fiókban van."],
            ["A sárgaréz csatlakozó átmérője 12 mm.",
             "A sárgaréz csatlakozót a bal fiókba tettem."]),
    fixture("broad_objects", "Sorold fel az összes jelölt irattartó helyét!",
            ["jelölt irattartó","irattartó","rekesz"],
            SHELVES,SHELVES),
    fixture("broad_rooms", "Milyen típusú a próba radiátor az egyes helyiségekben?",
            ["próba radiátor","radiátor","típus","radiátorának"],
            ROOMS,ROOMS),
    fixture("history_all", "Mit mondtam korábban a kölcsönadott műszer helyeiről?",
            ["kölcsönadott műszer","műszer","próbaalkalom","hely"],
            [],HISTORY),
    fixture("corrected", "Hol van most az ónszínű próbavéső?",
            ["ónszínű próbavéső","próbavéső","véső"],
            ["Az ónszínű próbavéső a fali tartóban van."],
            ["Az ónszínű próbavéső a pincében van.",
             "Javítsd az ónszínű próbavéső helyét: a fali tartóban van."],
            ["m:1","j:1","j:2"]),
    fixture("deleted", "Hol van most a mogyorószínű próbacsipesz?",
            ["mogyorószínű próbacsipesz","próbacsipesz","csipesz"],
            [],["A mogyorószínű próbacsipesz a pincében van.",
                "Töröld a mogyorószínű próbacsipesz helyéről tárolt emléket!"]),
    fixture("names", "Próba Ábel és Próba Abigél melyik hangszeren játszanak?",
            ["Próba Ábel","Próba Abigél","hangszer","játszik"],
            ["Próba Ábel oboán játszik.","Próba Abigél fuvolán játszik.",
             "Próba Áron csellón játszik."],
            ["Próba Ábel oboázik.","Próba Abigél fuvolázik."],
            ["m:1","m:2","j:1","j:2"],["m:3"]),
    fixture("english", "Melyik dobozban van a Hall Relay Board?",
            ["Hall Relay Board","relay board","relé","doboz"],
            ["A Hall Relay Board a barna dobozban van.",
             "A Hall Relay Switch a sárga dobozban van."],
            ["A Hall Relay Boardot a barna dobozba tettem."],
            ["m:1","j:1"],["m:2"]),
    fixture("unknown", "Milyen színű a Kvarc próbaszenzor?",
            ["Kvarc próbaszenzor","próbaszenzor","szín"],
            ["A Kvarc próbaszenzor a tárolóban van.",
             "Az Opál próbaszenzor kék."],
            ["A Kvarc próbaszenzor a tárolóban van."],[]),
    fixture("mixed", "Merre van a kobaltszínű mérőműszer, és hány fok van a műhelyben?",
            ["kobaltszínű mérőműszer","mérőműszer","műhely","hőmérséklet"],
            ["A kobaltszínű mérőműszer a szekrényben van."],
            ["A kobaltszínű mérőműszert a szekrénybe tettem."]),
    fixture("rare_vs_common", "Hol a szigetelt árammérő tokja?",
            ["szigetelt árammérő","árammérő tok","tok","árammérő"],
            ["A szigetelt árammérő tokja a szerszámfalon van."],
            ["A szigetelt árammérő tokját a szerszámfalra akasztottam."]),
)


def normalized_terms(query, terms):
    words = probe.SyntheticStore.memory_query_terms(" ".join(terms))
    local = probe.SyntheticStore.memory_query_terms(query)
    return list(dict.fromkeys(probe._search_fold(t.strip(' "\u201c\u201d\u201e*?'))
                    for t in [*terms,*words,*local] if isinstance(t,str) and t.strip()
                    and len(t.strip())<=80))


def ranked(rows, terms, text_fn, limit, recent=0, adaptive=False):
    """Experimental all-corpus IDF scoring. Retain the recent safety window.

    Fixed budgets deliberately test failure modes; adaptive keeps ties and
    all scores within half the best score, within existing safety limits.
    Score is a lexical heuristic; not semantic confidence.
    """
    terms=list(dict.fromkeys(probe._search_fold(t) for t in terms if isinstance(t,str) and t))
    texts=[probe._search_fold(text_fn(r)) for r in rows]
    matches=[[i for i,t in enumerate(texts) if term and term in t] for term in terms]
    scores=[0.0]*len(rows)
    for term, hit in zip(terms,matches):
        if not hit:
            continue
        weight=math.log1p((len(rows)-len(hit)+0.5)/(len(hit)+0.5))
        for i in hit:
            scores[i]+=weight
    newest=sorted(range(len(rows)),key=lambda i:rows[i]["id"],reverse=True)[:recent]
    reserved=set(newest)
    order=sorted((i for i,s in enumerate(scores) if s>0 and i not in reserved),
                 key=lambda i:(-scores[i],-rows[i]["id"]))
    if adaptive and order:
        floor=scores[order[0]]*0.5
        keep=max(8,sum(scores[i]>=floor for i in order))
        order=order[:min(keep,limit)]
    else:
        order=order[:limit]
    return [rows[i] for i in [*newest,*order]]


def get_rows(store):
    memories=[dict(r) for r in store.db.execute("SELECT * FROM memories")]
    cutoff=int(time.time())-probe.RETENTION_DAYS*86400
    turns=[dict(r) for r in store.db.execute("SELECT * FROM turns WHERE created>=?",(cutoff,))]
    return memories,turns


def ids(memories,turns):
    return {f"m:{r['id']}" for r in memories}|{f"j:{r['id']}" for r in turns}


def analyze_case(c,size):
    store=v.build_store(c,size,int(time.time()))
    try:
        # Same exact terms for legacy, word-only and ranking. Independent
        # of live model output, deliberately measuring only candidate logic.
        terms=c["terms"]
        lm,lj,_=v.shortlist(store,c,terms,False)
        wm,wj,_=v.shortlist(store,c,terms,True)
        baseline=ids(lm,lj)
        all_m,all_j=get_rows(store)
        norm=normalized_terms(c["query"],terms)
        result={}
        for name,found,elapsed in (("legacy",baseline,None),("words",ids(wm,wj),None)):
            result[name]={"candidates":len(found),"missing":sorted(c["gold"]-found),
                          "baseline_lost":sorted((c["gold"]&baseline)-found)}
        for name,budget,adaptive in [(str(k),k,False) for k in BUDGETS]+[("adaptive",160,True)]:
            start=time.perf_counter()
            m=ranked(all_m,norm,lambda r:r["fact"],budget,adaptive=adaptive)
            j=ranked(all_j,norm,lambda r:r["user_text"]+" "+r["assistant_text"],
                     min(budget,45),recent=12,adaptive=adaptive)
            elapsed=(time.perf_counter()-start)*1000
            found=ids(m,j)
            result[name]={"candidates":len(found),"missing":sorted(c["gold"]-found),
                          "baseline_lost":sorted((c["gold"]&baseline)-found),
                          "ms":round(elapsed,3)}
        return {"case":c["id"],"size":size,"gold":len(c["gold"]),"variants":result}
    finally:
        store.db.close()


def run():
    rows=[analyze_case(c,s) for s in SIZES for c in CASES]
    summary={}
    for s in SIZES:
        group=[r for r in rows if r["size"]==s]
        summary[str(s)]={}
        for name in group[0]["variants"]:
            data=[r["variants"][name] for r in group]
            summary[str(s)][name]={
                "complete_cases":sum(not r["missing"] for r in data),
                "cases":len(group),
                "missing_gold":sum(len(r["missing"]) for r in data),
                "baseline_loss":sum(len(r["baseline_lost"]) for r in data),
                "candidate_mean":round(statistics.mean(r["candidates"] for r in data),2),
                "candidate_max":max(r["candidates"] for r in data),
                "rank_median_ms":round(statistics.median(r["ms"] for r in data),3)
                    if "ms" in data[0] else None,
            }
    return {"scope":"synthetic fixed terms; local shortlist only; no release approval",
            "summary":summary,"rows":rows}


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
