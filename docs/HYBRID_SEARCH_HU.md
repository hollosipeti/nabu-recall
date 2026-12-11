# 4.1.0 — hibrid keresés, izolált fejlesztési kísérlet

Ág: dev-4.1.0-hybrid-search. Stabil APP és integráció: 4.0.7, változatlan. Az első kísérlet nem telepíthető új HA-verzió: a futási útvonal még nem változik. A stabil main és az állandó HA tesztcsatorna érintetlen.

## Miért így?

A P01-ben a keresőkifejezés-generálás mediánja 2,24 s; ez a mért APP recall idő legnagyobb része. Magyar nyelvi szabadság nem áldozható fel. A jelölt ékezet-toleráns token- és karaktertrigram-keresést, valamint többnyelvű E5 embeddinget kombinál rangalapú RRF-fúzióval. A dokumentumvektorok a benchmark elején előállnak, RAM-ban maradnak; kérésenként egy query embedding. A jelölt kizárólag bizonyítékjelölteket rangsorol, nem határoz meg aktuális tényeket és nem válaszol. A score és margin nem kalibrált bizonyosság.

## Próbafuttatás

A helyi fejlesztői gép külön Python 3.12 virtuális környezetében, a repón kívül. A HAOS APP-ra nem kerül PyTorch, modell vagy új függőség. A modelldownload külön, kifejezett művelet; először a CPU-s intfloat/multilingual-e5-small modellt próbálnánk. A model card: https://huggingface.co/intfloat/multilingual-e5-small (query:/passage: előtag mindegyik nyelven).

```sh
python qa/hybrid_search_runner.py
python -m pip install sentence-transformers
# A modellt előzetesen töltsd le a helyi gépre.
python qa/hybrid_search_runner.py --execute --model-path /abszolut/helyi/e5-small --repeats 3 --output /tmp/recall-hybrid.json
```

A dry-run nem tölti be a modellt és nem hív API-t. A runner előre letöltött helyi modellt igényel, offline módban, trust_remote_code=False. Modellbetöltés és indexépítés külön a meleg lekérdezési időtől. A fixture teljesen mesterséges: 30 különböző magyar kérés, emlék és napló, megtévesztő hasonló rekordok, ragozás, szinonimák, tulajdonos, több tény, régi érték és javítás/törlés. A rangsorolás determinisztikus tesztjeiben helyettesítő vektorok vannak; ezek nem bizonyítanak valódi szemantikai minőséget.

Külön opcionális, fizetős legacy összevetés a jelenlegi APP keresőkifejezés-AI-jával és tényleges Store keresésével; csak a beépített mesterséges korpusz, ideiglenes SQLCipher adatbázis, nem éles adat. Egy ismétlés 30 API-hívás, három 90. A modell egyezzen a P01 APP modelljével.

```sh
python -m pip install -r nabu_recall/requirements.txt
# OPENAI_API_KEY helyben, ne írd be a repóba vagy a parancsba.
python qa/hybrid_search_runner.py --execute --model-path /abszolut/helyi/e5-small --compare-legacy --memory-model gpt-4.1-mini --repeats 1 --output /tmp/recall-hybrid-ab.json
```

## Elfogadási kapu

Az egyenlő K-s lexikális, embedding, hibrid és legacy találati lefedettséget mérjük, valamint a jelenlegi teljes (160 durable / 57 journal) jelöltlista lefedettségét külön. Egy szükséges bizonyíték hiánya nem PASS. Nincs nyelvi PASS állítás valódi modellteszt nélkül. A jelenlegi legacy AI-relevanciaszűrő, aktív history mask, deletion/ownership/current-facts szabályok és upstream válaszadás a következő integrált A/B lépcsőben változatlanok maradnak. A mostani runner kizárólag jelölt-visszakeresést mér, nem a végső válaszokat vagy a teljes HA-latenciát.

Következő: a valódi modell és a legacy mérés után a korpusz bővítése legalább 300–500 természetes magyar kérésre, negatív és többfordulós esetekkel. Csak mért előny, semmilyen funkcionális regresszió, azonos ellenőrző relevanciaszűrő és páros medián/p95 mérések után kísérleti APP-integráció. Bizonytalan/hiányos/hibás index esetén a meglévő AI-keresés visszaállítása; az alacsony score önmagában nem megbízható határ, kalibrálni kell. Az éles index tartósítása csak titkosított SQLCipher tárolóban, verziózott modellel, tartalom-azonosítóval és módosítás/törlés/purge/restore szinkronizálásával; a mostani kísérlet szándékosan nem ír ilyen indexet és nem használ éles emlékeket.

## CI bizonyíték

Első kísérleti commit 85cd89d37f77810b884a9b893be1980dd46af206: [CI 48796299445](https://github.com/hollosipeti/nabu-recall/actions/runs/48796299445), 739/739 Python (9 új determinisztikus teszt), Lovelace JS és natív amd64/aarch64 APP build/import PASS. Ez nem igazolja az embedding nyelvi minőségét.

A külön `Hybrid retrieval benchmark (dev only)` workflow a fejlesztési ágon, a GitHub CPU-runnerén futtatja a valódi E5 modellt a beépített mesterséges korpuszon. Rögzített modellrevízió: fd1525a9fd15316a2d503bf26ab031a61d056e98; csak safetensors súlyok és szükséges konfiguráció/tokenizer. Nincs API-kulcs vagy fizetős legacy hívás. A modellletöltés elkülönített, az inference offline; modellbetöltés, indexépítés és meleg query-idők külön jelennek meg. A CI hardvere nem a tulajdonos HA szervere. Az artifact csak szintetikus eredményeket tartalmaz. A mért minőséget az eredmény megérkezése előtt nem minősítjük PASS-nak.



## Valódi E5 első mérés — 2026-12-11

[CI 48796755500](https://github.com/hollosipeti/nabu-recall/actions/runs/48796755500), commit b68d9439b350667a1a0a4470bd5cb76d23b17de4. 280 dokumentum, 30 különböző kérdés, 3 ismétlés, K=20 dokumentumtípusonként. Teljes bizonyítéklefedettség: lexikális 84/90, szemantikai 90/90, hibrid 90/90. A lexikális hiányok a paraphrase kategóriában jelentkeztek (30/36). Meleg hibrid medián 16,465 ms, p95 17,868 ms; indexépítés 1334,788 ms; modellbetöltés 3630,959 ms. CPU GitHub runner, két OMP/MKL szál. A P01 keresőkifejezés-generálás mediánjához viszonyított arány ~136, de eltérő környezet és műveleti kör: nem páros gyorsulás, nem végponti eredmény. A 90 mérés csak 30 független kérdést jelent. Nincs fizetős legacy A/B, HA hardvermérés vagy végső válaszminőségi igazolás.

Második kísérlet: 20 új tartós tény, 8 új történeti rekord, 30 új kérdés, összesen 308 dokumentum és 60 kérdés. Az új tények szándékosan hasonló tárgyakat, eltérő tulajdonost, helyet, aktuális és múltbeli értékeket tartalmaznak. Ez továbbra is szintetikus jelölt-visszakeresés, nem végleges minőségi kapu. A régi 30 eset és azonosítók megmaradnak. A teljes 300–500 kérdéses vizsgálat, negatív/no-evidence esetek, többfordulós és legacy A/B még nyitott. Futási kód és kiadási verzió változatlan.


## Erőforrás-kísérlet: E5 ONNX INT8

A dev-only CI azonos rögzített E5 súlyokból exportál FP32 ONNX modellt (attention-mask átlagpooling, L2 normalizálás), majd a konstans súlyú MatMul műveleteket dinamikusan INT8-ra kvantálja. Külön virtuális környezetben, PyTorch és transformers nélkül fut a tokenizers + ONNX Runtime CPU inference. A két backend azonos fixture-t és jelöltlimitet használ. Mérjük a modellfájl méretét, modellbetöltést, indexépítést, meleg medián/p95 query latency-t és az önálló benchmark-processz peak RSS értékét (nem HA APP többlet-RAM). Egyetlen korábban teljes bizonyítéklefedettségű eset romlása a kvantálási kísérletben FAIL. Az eredmény még nyitott; nem tekintjük bizonyítottnak az export kompatibilitását vagy a sebesség/RAM előnyt. Az amd64 CI eredmény nem ARM64 vagy tényleges HA hardvermérés. A futási APP csomaghoz semmi nem került.

## Második valódi E5 mérés — 2026-12-11

[CI 48801360437](https://github.com/hollosipeti/nabu-recall/actions/runs/48801360437), commit f9a65c5b3e8f1a373763f284c59a3b799dd45e6a. 308 dokumentum, 60 különböző kérdés, 3 ismétlés, K=20/kind. Lexikális 171/180, szemantikai 177/180, hibrid 180/180 teljes bizonyítéklefedettség. A szemantikai hiányok a paraphrase kategóriában jelentkeztek (66/69); a hibrid mindet lefedte. Meleg medián 36,608 ms, p95 39,806 ms; indexépítés 1682,632 ms, modellbetöltés 5385,159 ms. Eltérő CI futás a korábbi 30 kérdéses méréshez képest, a sebességkülönbség oka nem izolált. Normál CI 48801360341 PASS (tesztek és mindkét natív APP build). ONNX kísérlet commit 961c7b18e8bce0a9b5ac511a3202c05c88114b03, workflow 48801792834 eredménye nyitott. A szintetikus retrieval eredmény nem bizonyít végső válaszpontosságot, legacy A/B előnyt vagy a tényleges HA hardver késleltetését.

## ONNX INT8 első igazolt mérés — 2026-12-11

[CI 48801792834](https://github.com/hollosipeti/nabu-recall/actions/runs/48801792834), 60 kérdés × 3, 308 dokumentum, K=20/kind. Mindkét modell hibrid teljes bizonyítéklefedettsége 180/180, nulla páros regresszió. PyTorch / INT8: medián 19,797 / 10,154 ms, p95 21,003 / 10,829 ms, modellbetöltés 4218,463 / 1173,346 ms, indexépítés 1138,016 / 472,800 ms, process peak RSS 1243729920 / 1163210752 bájt. FP32 ONNX 470223895 bájt, MatMul INT8 406694811 bájt. A külön torch-mentes venv ellenőrzése PASS. A RAM-csökkenés csak 6,5%, ezért új dev-only kísérlet: a nagy szókészlet-tábla soronként szimmetrikus INT8 súly + FP32 skála formában, a Gather után csak a kért sorok dekvantálódnak. Az ONNX checker és azonos korpuszon PyTorch/MatMul INT8/kompakt páros teszt kötelező. Az új kísérlet eredménye nyitott; az 1 GiB feletti csúcs RAM még nem tekinthető elfogadhatónak a tulajdonos HA hardverére mérés nélkül. Futási kód változatlan.

## Kompakt ONNX eredmény és harmadik tesztkorpusz — 2026-12-11

[CI 48802982645](https://github.com/hollosipeti/nabu-recall/actions/runs/48802982645): azonos 60 kérdés × 3, 308 dokumentum, K=20/kind; mindhárom modell 180/180 hibrid teljes bizonyítéklefedettség, nulla páros regresszió. PyTorch / MatMul INT8 / kompakt INT8: medián 31,243 / 15,451 / 15,314 ms; p95 34,290 / 17,149 / 18,281 ms; indexépítés 2404,643 / 1312,758 / 1305,290 ms; betöltés 5461,855 / 1449,128 / 912,757 ms; peak RSS 1233584128 / 1163026432 / 600850432 bájt. A 250037×384 szóembedding-tábla 384056832 bájtról 97014356 bájtra csökkent, a kompakt teljes ONNX 119652554 bájt (az előző 406694811 bájt). A kompakt p95 1,132 ms-mal rosszabb az INT8-nál; nem minősítjük minden teljesítménymutatóban jobbnak. Normál CI 48802982562 PASS. A tulajdonos 8 GB-os HA gépén pillanatnyi 1971,8 MiB RAM, 6% CPU látszott; prioritás a minőség, további kvantálás nem cél. Ez nem terheléses vagy tényleges APP mérés.

Harmadik korpusz: további 30 kézzel írt összetéveszthető tény-pár (60 dokumentum), 240 eltérő megfogalmazás, összesen 300 pozitív kérdés, 368 dokumentum, 12 külön negatív/élő/follow-up diagnosztikai próba. Az utóbbiak nem kerülnek a pozitív lefedettség számlálójába (a nem létező bizonyíték üres halmaza nem igazol helyes elutasítást). K=5/10/20 lefedettség, korpusz SHA256 és páros modellösszehasonlítás. A 300 kérdés megfogalmazásai ténycsoportokon belül korreláltak, nem 300 független témát jelentenek. Valódi többfordulós és végső válaszminőségi teszt, nagy index terhelés, legacy A/B még nyitott. Futási kód és verzió változatlan.

## A 300 kérdéses minőségi kapu — 2026-12-11

[CI 48805120118](https://github.com/hollosipeti/nabu-recall/actions/runs/48805120118) FAIL, normál CI 48805120192 PASS. 368 dokumentum, 300 kérdés × 3, K=20/kind. PyTorch: lexikális 852/900, szemantikai 891/900, hibrid 894/900 (hiányos 3 és 16); INT8 hibrid 891/900, regresszió 100 és 244, javulás 16. PyTorch/INT8 medián 26,809/12,775 ms, p95 28,896/13,841 ms. A 244-es kérdés önmagában nem azonosítja a két személyt: többfordulós kontextus hiánya, nem tiszta modellhiba, de az eredeti elvárás változatlan. A kompakt modell korai kapu miatt nem futott. A negatív próbák magas (akár 0,87) hasonlósági score-jai nem igazolják a találat relevanciáját: nem használunk fix score küszöböt önmagában.

Következő izolált kísérlet: K=20 megtartása változatlan minőségi kapuként; külön K=40 és K=80 RRF rangsorolás, hiányzó bizonyítékazonosítók, tényleges jelöltszám és önálló késleltetés. Nem lazítjuk a K=20 regressziós feltételt; a nagyobb listát az eredeti legacy jelöltlimitek és AI tokenköltség fényében kell később értékelni. A workflow mindhárom modellt megméri, majd minden páros kaput lefuttat, és bármelyik hibája esetén FAIL marad; nem nyeli el a hibát. Semmilyen runtime módosítás, éles adat vagy fizetős API-hívás nincs.

## Pontosság-első modellválasztás — 2026-12-11

[CI 48805967690](https://github.com/hollosipeti/nabu-recall/actions/runs/48805967690) minőségi kapu FAIL, mindhárom benchmark lefutott; normál CI 48805967695 PASS. Ugyanazon 300 pozitív kérdés × 3, 368 dokumentum, rögzített fixture SHA256 55744e90f97126ec4b498b622d20fe6bb6b412b9ae911cd071e57d1209f4af90. Teljes bizonyítéklefedettség K20/K40/K80: PyTorch 894/900, 900/900, 900/900; MatMul INT8 891/900, 897/900, 900/900; kompakt INT8 891/900, 897/900, 900/900. K40 hibák: MatMul 100, kompakt 244; K20 eltérő hibák megmaradtak. K40 medián 26,318/12,252/12,235 ms, peak RSS 1296150528/1165983744/603688960 bájt. A tulajdonos kifejezetten a pontosságot választja a memóriaigény és gyorsaság előtt. **Elsődleges fejlesztési jelölt a teljes pontosságú multilingual-e5-small, K40** (40/kind, nem új kiadási döntés). K80 az összes modellnél teljes lefedettséget adott ezen a korpuszon, de több jelöltet küld a selector felé; nincs bizonyított végponti előnye. Következő: a már exportált, nem kvantált FP32 ONNX backend ugyanazon benchmarkon, PyTorch nélküli venvben. Csak mért egyenértékűség esetén váltható a futtatómotor; numerikus bitazonosságot nem feltételezünk. K20 kapu változatlan, K40 és K80 regresszió is hibát jelez. Legacy A/B, többfordulós és végső válaszminőség, nagy index/HA hardver, tartós titkosított index és runtime integráció nyitott. A 300 kérdés korrelált szintetikus minta, nem általános 100% pontosság. Nincs éles változás.

## Titkosított embeddingtár prototípus — 2026-12-11

A teljes pontosságú FP32 ONNX mérés futása közben elkészült az elkülönített, modellfüggetlen `qa/embedding_cache.py` prototípus. Az eredeti Store kulcsolt SQLCipher kapcsolatában tárolja a normalizált float32 vektorokat, modellazonosítóval, dimenzióval és a forrástartalom hashével. Forrásmódosítás/törlés/azonosító-újrahasználat/napló-purge esetén SQL trigger érvénytelenít, későn visszaérkező indexelésnél compare-and-swap újraellenőrzés. A 45 napnál régebbi napló olvasáskor is kizárt. A teljes index snapshot vagy hiányjelzés, nem hallgatólagos részleges recall. A nyolc új teszt valódi SQLCipher ideiglenes adatbázist használ. **Nincs APP import, nincs éles séma- vagy verzióváltozás.** A cache sérült sorának automatikus újraépítése, több modellre váltás policy, nagy korpusz olvasási költsége, háttérütemező, snapshot utáni forrásvalidáció és teljes legacy/final-answer A/B még nyitott. A modellkey pontos összeállítása az elfogadott modell és előfeldolgozás alapján történhet. Az új tesztek CI-eredménye még nyitott.

## FP32 ONNX kiválasztása és háttérindexelő prototípus — 2026-12-11

[CI 48814934915](https://github.com/hollosipeti/nabu-recall/actions/runs/48814934915) minden backend lefutott; összesített kapu FAIL a kvantált modellek miatt. FP32 ONNX vs PyTorch: nulla páros regresszió K20/K40/K80; K40 mindkét modell 900/900, medián 36,910 → 18,559 ms, p95 38,771 → 20,290 ms, peak RSS 1300844544 → 1229475840 bájt. A kiválasztott fejlesztési jelölt **nem kvantált multilingual-e5-small FP32 ONNX, K40**, rögzített revízió változatlan. Ez retrieval minőség, nem végső válaszpontosság. Az INT8 jelöltek nem kerülnek a tervezett runtime-ba. [CI 48815622650](https://github.com/hollosipeti/nabu-recall/actions/runs/48815622650) 750/750 Python, benne mind a nyolc SQLCipher cache teszt, mindkét HAOS build PASS.

Új izolált `qa/embedding_worker.py`: egyetlen korlátozott batch, alapértelmezés 8 rekord; encoder asyncio.to_thread alatt, DB kizárólag az owning event loop-on, rövid tranzakciók, forrás CAS, yield rekordok között, idle polling, hiba utáni backoff, graceful stop és párhuzamos run kizárása. Hat új determinisztikus SQLCipher/async teszt, CI még nyitott. Nem indítja el az APP és nem használ éles adatot. A foreground inference és háttérindexelés erőforrás-arbitrázsa, hosszú inference/stop, sérült cache célzott helyreállítása, teljes snapshot költsége, nagy index és valódi HA hardver mérése, legacy A/B még nyitott. Nem állítjuk, hogy a CPU terhelés vagy az APP latenciája változatlan. Futási verzió változatlan.

## Közös encoder és indexjavítás — 2026-12-11

[CI 48817788871](https://github.com/hollosipeti/nabu-recall/actions/runs/48817788871): 756/756 Python, mind a 6 új worker teszt, amd64/aarch64 APP build PASS. Új dev-only encoder arbiter: egy aktív natív inference, előtér várakozó elsőbbség, korlátos előtérsor, opcionális admission timeout, megszakítás után is aktív natív inference megtartása a befejezésig. Már futó háttérbatch nem preemptálható; foreground timeout esetén a későbbi runtime legacy fallbacket használhat. A worker opcionálisan közös arbitert használ. Célzott keyset cache-audit törli a hibás/lejárt/rossz modellű származtatott vektorokat, az eredeti tényeket nem; idle worker újraindexeli a hiányt. Hét új determinisztikus teszt; CI nyitott. A foreground tényleges retrieval, snapshot utáni forrásvalidáció, teljes snapshot költsége, nagy index/valódi HA terhelés, legacy A/B még nyitott. Nem változik a futási APP, sem az éles DB.

## Egyesített visszakeresési prototípus — 2026-12-11

[CI 48821743867](https://github.com/hollosipeti/nabu-recall/actions/runs/48821743867) 763/763 Python, prioritás és cache repair új tesztjei, mindkét APP build PASS. Új qa/hybrid_retrieval.py: teljes titkosított snapshot, query embedding a közös foreground arbiteren, K40 RRF előre tárolt vektorokból, CPU rangsorolás külön szálon, teljes forráskészlet újraellenőrzése, legutóbbi 12 naplórekord megtartása a hibrid shortlist mellett, egyetlen legacy callback policy/hiányos index/időtúllépés/hiba/forrásváltozás esetén. Alapértelmezett kísérleti timeout 250 ms, nem kalibrált HA határ. Hat új SQLCipher/async integrációs teszt mesterséges encoderrel; CI nyitott. A teljes snapshot olvasása szinkron, az index feature előállítása kérésenként újra történik: skálázási mérés és cache-elés szükséges. A timeout nem preemptál natív inference-t vagy CPU rangsorolást. A későbbi runtime az AI selector await után is újra validálja a kiválasztott forrásokat, és megőrzi a meglévő időablak/current-facts/ownership/aktív history szabályokat. Legacy callback még nem tényleges APP AI-hívás; shadow/final-answer A/B, HA terhelés és modellcsomagolás nyitott. Nincs futási APP változás.

## RAM-index újrahasználat — 2026-12-11

[CI 48822526417](https://github.com/hollosipeti/nabu-recall/actions/runs/48822526417): 769/769 Python, az egyesített retrieval hat új tesztje és mindkét APP build PASS. Új dev-only optimalizálás: tranzakciós revision számláló triggerrel a memories/turns/embedding táblák minden INSERT/UPDATE/DELETE műveletére, metadata változás és másik kapcsolat írása is érvénytelenít; a journal retention lejárati ideje külön ellenőrzött. Egy kész RAM-index újrahasználata változatlan revision mellett, egyszerre egy felépítés, aszinkron CPU feature build, az index és források újbóli ellenőrzése a ranking után. Nem olvassa és normalizálja újra az összes vektort meleg kérésnél. 5 új regressziós teszt, CI nyitott. A teljes cold snapshot szinkron, az indexépítő thread nem megszakítható; timeout után egy későbbi build ismételhet munkát. A cache worker gyakori írásai újrafelépítést okozhatnak. Nagy korpusz tényleges latency/RSS és végső selector utáni source recheck nyitott. APP futási kód érintetlen.

## FP32 / SQLCipher nagy korpuszos terhelés — 2026-12-11

[CI 48823367234](https://github.com/hollosipeti/nabu-recall/actions/runs/48823367234): 774/774 Python, öt RAM-index teszt, mindkét APP build PASS. [CI 48822526586](https://github.com/hollosipeti/nabu-recall/actions/runs/48822526586): ismételt FP32/PyTorch páros nulla regresszió, K40 900/900, FP32 medián 19,539 ms, p95 21,854 ms. Összesített kvantált kapu továbbra FAIL. Új külön dev workflow: qa/hybrid_scale_benchmark.py, 1000/5000/10000 egymásba ágyazott mesterséges dokumentum, 300 eredeti kérdés mindhárom méreten, valós FP32 és valódi ideiglenes SQLCipher. Hideg/meleg index, backfill, peak RSS (folyamat maximum), 250 ms warm deadline első 30 eseten, 2/4 párhuzamos kérés, metadata és tartalmi módosítás, reindex, event loop lag, hiányzó esetek. A 10s mérési timeout csak kísérleti; a fallback stub nem valódi legacy és nem számít pozitív találatnak. A generált distractorok korreláltak és mesterségesek, nem reprezentatív háztartás. A modell betöltése és backfill külön mérve, nem végponti Assist idő. A workflow mindhárom méretet megméri, majd a hiányos coverage/hibás invariáns esetén FAIL. 3 új determinisztikus teszt; CI nyitott. Éles runtime nincs módosítva.

## Első skálázási mérés és vektorizált keresés — 2026-12-11

[CI 48824253973](https://github.com/hollosipeti/nabu-recall/actions/runs/48824253973) mindhárom méret lefutott, coverage kapu FAIL. 1000/5000/10000 dokumentum, 300 kérdés/méret: K40 299/295/292, hibák [97] / [92,97,115,116,188] / [16,92,97,115,116,139,188,220]. Meleg medián 42,123/175,780/348,982 ms; p95 46,354/204,101/400,355 ms; cold 248,357/1182,387/2333,697 ms; peak RSS 1238069248/1238069248/1393389568 bájt. 250 ms warm próba fallback 0/0/30 a 30-ból; 4 párhuzamos kérés p95 163,177/709,157/1405,032 ms. Minden mutation/restore/metadata/index count check PASS. Loop lag maximum 72,338/464,797/903,496 ms (backfill és cold is benne). Normál CI 48824253803 777/777 PASS.

Következő kísérlet: qa/hybrid_search_vectorized.py float64 mátrixszorzás és pontos egész sparse inverted postings; RRF változatlan, határ és lexikális shortlist dense értékei referencia fsum-mal újramérve. A modell továbbra FP32, nincs új kvantálás. K40 minden kérdésnél páros eredeti/optimalizált jelöltlista, regresszió és sorrendeltérés mérés; külön K80/K160 coverage, latency; K40 kapu nem lazul. Két determinisztikus differenciális unit teszt; numpy csak fejlesztői CI és benchmark környezetben, APP csomag változatlan. Még nincs mért gyorsulás; cold SQLCipher snapshot és rebuild késleltetés továbbra nyitott. A nagyobb shortlist AI selector tokenköltségét és valódi válaszminőségét még nem mértük. A mesterséges korpusz nem reprezentatív háztartás, modellminőség nem azonos a végső válaszpontossággal.
