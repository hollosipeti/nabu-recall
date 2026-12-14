"""P-07: independent heterogeneous and imbalanced evidence screen.

QA-only. No API, production database or runtime imports.
Compare the frozen P-06 score rule with its previously explored floor variants.
A fourth exploratory variant reserves low-frequency term matches so a second
topic with a weaker score cannot be displaced solely by a stronger first topic.
This is not a semantic confidence measure or a release gate.
"""
import json
import math
import statistics
import time

import search_rank_probe as p
import search_effort_validation as v
import search_effort_probe as probe

SIZES = (20, 180, 1000, 5000)
VARIANTS = ("legacy", "p06_floor8", "floor4", "floor0", "rare_reserve")


def case(name, query, terms, memories, journal, required=None):
    return p.fixture(name, query, terms, memories, journal, required)


# Holdout cases fixed before execution. Some evidence is intentionally weaker
# than other required evidence. Include later corrections and long user turns.
CASES = (
    case("two_unequal_subjects", "Hol van a magenta lézeres távolságmérő és a vákuumpumpa?",
         ["magenta lézeres távolságmérő","lézeres távolságmérő","magenta","távolságmérő",
          "lézer","vákuumpumpa","vákuumszivattyú"],
         ["A magenta lézeres távolságmérő a műszeres fiókban van.",
          "A vákuumszivattyú a kamrában van."],
         ["A magenta lézeres távolságmérőt a műszeres fiókba tettem.",
          "A vákuumpumpa a kamrába került."]),
    case("unequal_names", "Mit szeret inni Teszt Mónika és Teszt Nándor?",
         ["Teszt Mónika","Mónika","Mónika ital","kedvenc ital","Teszt Nándor","Nándor","inni"],
         ["Teszt Mónika kedvenc itala a bodzaszörp.",
          "Nándor szívesen iszik tejet."],
         ["Mónika bodzaszörpöt szeret inni.","Nándor tejet szeret."]),
    case("management_chain", "Hol találom most a platinaszínű mikrofonállványt?",
         ["platinaszínű mikrofonállvány","platina","mikrofonállvány","állvány"],
         [],
         ["A platinaszínű mikrofonállvány az emeleti szekrényben van.",
          "Áttettem a mikrofonállványt a pincébe.",
          "Töröld a mikrofonállvány helyéről szóló emléket!"]),
    case("split_attribute", "Milyen típusú és mekkora teljesítményű a kerti keringetőszivattyú?",
         ["kerti keringetőszivattyú","keringetőszivattyú","szivattyú","típus","teljesítmény"],
         ["A kerti keringetőszivattyú Wilo Yonos.",
          "A szivattyú névleges teljesítménye 40 W."],
         ["A kerti keringetőszivattyú típusa Wilo Yonos.","A szivattyú 40 wattos."]),
    case("long_turn", "Melyik fiókban van a Rádiusz adapter?",
         ["Rádiusz adapter","Rádiusz","adapter","fiók"],
         ["A Rádiusz adapter a harmadik fiókban van."],
         ["Ma több dolgot javítottam, összepakoltam, a Rádiusz adapter a harmadik fiókba került. "
          "Ezen kívül beszereltem egy polcot és megjavítottam az ajtó zárját. "*14]),
    case("english_stt", "Melyik helyen van a vorksop multimeter?",
         ["Workshop Multimeter","workshop","multimeter","multiméter","műhely"],
         ["A Workshop Multimeter a műszerpolcon van."],
         ["A Workshop Multimetert a műszerpolcra tettem."]),
    case("common_weak_history", "Mikor cseréltem a próbaventilátor szűrőjét?",
         ["próbaventilátor szűrő","próbaventilátor","szűrő","szűrőcsere","ventilátor"],
         ["A próbaventilátor szűrője mosható."],
         ["A ventilátor szűrőjét március 12-én cseréltem."],
         ["j:1"]),
    case("identifier", "Mi a HZ-402 jelű vezérlő azonosítója és hol van?",
         ["HZ-402","HZ 402","vezérlő","azonosító","hely"],
         ["A HZ-402 vezérlő azonosítója HX18.",
          "A HZ-402 vezérlő a szekrényben van."],
         ["A HZ-402 azonosítója HX18.","A HZ-402 a szekrénybe került."]),
    case("broad_unequal", "Milyen anyagúak a jelölt műszerburkolatok?",
         ["jelölt műszerburkolat","műszerburkolat","burkolat","anyag"],
         ["A jelölt északi műszerburkolat anyaga alumínium.",
          "A jelölt déli műszerburkolat anyaga acél.",
          "A jelölt keleti műszerburkolat műanyag.",
          "A jelölt nyugati műszerburkolat sárgaréz.",
          "Az ötödik burkolat üvegszálas.",
          "A hatodik burkolat ABS.",
          "A hetedik burkolat polikarbonát.",
          "A nyolcadik burkolat bakelit."],
         ["A jelölt északi műszerburkolat anyaga alumínium.",
          "A jelölt déli műszerburkolat anyaga acél.",
          "A jelölt keleti műszerburkolat műanyag.",
          "A jelölt nyugati műszerburkolat sárgaréz.",
          "Az ötödik burkolat üvegszálas.",
          "A hatodik burkolat ABS.",
          "A hetedik burkolat polikarbonát.",
          "A nyolcadik burkolat bakelit."]),
    case("old_new_same_object", "Mi volt a bordó tesztbicikli régi és mi az új helye?",
         ["bordó tesztbicikli","tesztbicikli","bicikli","hely"],
         ["A bordó tesztbicikli jelenleg a fedett tárolóban van."],
         ["A bordó tesztbicikli régen az erkélyen állt.",
          "A biciklit áthelyeztem a fedett tárolóba."]),
    case("synonym_weak", "Merre van a kombináltfogó és a tolómérő?",
         ["kombináltfogó","kombinált fogó","fogó","tolómérő","subler","mérő"],
         ["A kombináltfogó a fali tartóban van.","A subler a rekeszben van."],
         ["A kombináltfogót a falra akasztottam.","A subler a rekeszbe került."]),
    case("unrelated_question", "Milyen színű a Nefrit próbavezérlő?",
         ["Nefrit próbavezérlő","Nefrit","próbavezérlő","szín"],
         ["A Nefrit próbavezérlő a garázsban van."],
         ["A Nefrit próbavezérlő helye a garázs."], []),
)

# Different backgrounds from P-05/P-06; include short facts, preferences,
# equipment, assistant readbacks, repetitive home commands and longer turns.
BACKGROUND = (
    ("A szürke mérőműszer a polcon van.","Rendben."),
    ("A ventilátor szűrője tisztításra szorul.","Később tisztítsd ki."),
    ("A burkolat karcos, de a készülék működik.","Értem."),
    ("A szivattyú a pincében működik.","Rendben."),
    ("Szeretem a gyümölcslevet.","Megjegyeztem."),
    ("Az adaptert a felső fiókba raktam.","Rendben."),
    ("Kapcsold fel a műhelyben a világítást!","Felkapcsoltam."),
    ("A kerékpár a tárolóban áll.","Rendben."),
    ("Az erősítő hangereje túl nagy.","Lejjebb vettem."),
    ("A fogó a szerszámfalon van.","Értem."),
    ("A keringetőszivattyú szűrőjét ellenőriztem.","Rendben."),
    ("A vezérlő firmware frissítését tervezem.","Értem."),
    ("A mérő típusa változatlan.","Rendben."),
    ("A hétvégi koncertet várom.","Jó szórakozást."),
    ("A mikrofonállványt összehajtottam.","Rendben."),
    ("A műszerburkolat javítása befejeződött.","Értem."),
    ("Az alumínium tokot a kamrába tettem.","Rendben."),
    ("A múlt héten sokat dolgoztam a műhelyben, megjavítottam a szekrény ajtaját, "
     "az egyik készüléket szétszedtem, a kábelt megmértem, végül visszatettem a helyére.",
     "Rendben."),
)


def build(c,size,now):
    store=probe.SyntheticStore()
    store.db.executemany("INSERT INTO memories VALUES(?,?,?,?,NULL)",
        [(i,now-7200,now-7200,fact) for i,fact in enumerate(c["memories"],1)])
    store.db.executemany("INSERT INTO turns VALUES(?,?,?,?)",
        [(i,now-7200+i,user,answer) for i,(user,answer) in enumerate(c["turns"],1)])
    # Stable IDs and timestamps; varied text and repeated plausible statements.
    rows=[(100+i,now-3600+i//2,*BACKGROUND[i%len(BACKGROUND)]) for i in range(size)]
    store.db.executemany("INSERT INTO memories VALUES(?,?,?,?,NULL)",
        [(i,ts,ts,text) for i,ts,text,_ in rows])
    store.db.executemany("INSERT INTO turns VALUES(?,?,?,?)",rows)
    return store


def rank(rows,terms,text_fn,limit,recent=0,minimum=8,reserve=False):
    """Same P-06 relative score; optional rare-term reservation is exploratory."""
    terms=list(dict.fromkeys(probe._search_fold(t) for t in terms if isinstance(t,str) and t))
    texts=[probe._search_fold(text_fn(r)) for r in rows]
    matches=[[i for i,t in enumerate(texts) if term and term in t] for term in terms]
    scores=[0.0]*len(rows)
    mandatory=set()
    for hit in matches:
        if not hit:
            continue
        weight=math.log1p((len(rows)-len(hit)+0.5)/(len(hit)+0.5))
        for i in hit:
            scores[i]+=weight
        if reserve and len(hit)<=4:
            mandatory.update(hit)
    newest=sorted(range(len(rows)),key=lambda i:rows[i]["id"],reverse=True)[:recent]
    reserved=set(newest)
    order=sorted((i for i,s in enumerate(scores) if s>0 and i not in reserved),
                 key=lambda i:(-scores[i],-rows[i]["id"]))
    if not order:
        return [rows[i] for i in newest]
    keep=max(minimum,sum(scores[i]>=scores[order[0]]*0.5 for i in order))
    selected=set(order[:keep])
    if reserve:
        selected.update(mandatory-reserved)
        # Rare reservations first if the existing ceiling is reached.
        order=sorted(selected,key=lambda i:(i not in mandatory,-scores[i],-rows[i]["id"]))[:limit]
    else:
        order=order[:min(keep,limit)]
    return [rows[i] for i in [*newest,*order]]


def byte_count(m,j):
    # Same field subsets as AI.recall. Byte size is NOT billed tokens.
    payload={"memories":[{k:r[k] for k in ("id","fact","updated")} for r in m],
             "turns":[{k:r[k] for k in ("id","created","user_text","assistant_text")} for r in j]}
    return len(json.dumps(payload,ensure_ascii=False).encode("utf-8"))


def analyze(c,size):
    store=build(c,size,int(time.time()))
    try:
        lm,lj,_=v.shortlist(store,c,c["terms"],False)
        baseline=p.ids(lm,lj)
        all_m,all_j=p.get_rows(store)
        norm=p.normalized_terms(c["query"],c["terms"])
        data={}
        def record(name,m,j,ms=None):
            found=p.ids(m,j)
            data[name]={"missing":sorted(c["gold"]-found),
                        "loss":sorted((c["gold"]&baseline)-found),
                        "candidates":len(found),"bytes":byte_count(m,j),"ms":ms}
        record("legacy",lm,lj)
        for name,minimum,reserve in (("p06_floor8",8,False),("floor4",4,False),
                                     ("floor0",0,False),("rare_reserve",0,True)):
            start=time.perf_counter()
            m=rank(all_m,norm,lambda r:r["fact"],160,minimum=minimum,reserve=reserve)
            j=rank(all_j,norm,lambda r:r["user_text"]+" "+r["assistant_text"],45,
                   recent=12,minimum=minimum,reserve=reserve)
            record(name,m,j,round((time.perf_counter()-start)*1000,3))
        return {"case":c["id"],"size":size,"variants":data}
    finally:
        store.db.close()


def run():
    rows=[analyze(c,size) for size in SIZES for c in CASES]
    summary={}
    for size in SIZES:
        group=[r for r in rows if r["size"]==size]
        summary[str(size)]={}
        for name in VARIANTS:
            data=[r["variants"][name] for r in group]
            summary[str(size)][name]={
                "complete_cases":sum(not r["missing"] for r in data),
                "cases":len(group),
                "missing_gold":sum(len(r["missing"]) for r in data),
                "baseline_loss":sum(len(r["loss"]) for r in data),
                "candidate_mean":round(statistics.mean(r["candidates"] for r in data),2),
                "payload_bytes":sum(r["bytes"] for r in data),
                "rank_median_ms":round(statistics.median(r["ms"] for r in data),3)
                    if data[0]["ms"] is not None else None,
            }
    return {"scope":"synthetic fixed terms; rank CPU only; bytes not tokens; no final answer",
            "summary":summary,"rows":rows}


if __name__=="__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
