# Szemantikai QA – első lépcső

A context_runner.py kizárólag mesterséges beszélgetéseket használ. Nem csatlakozik HA-hoz, nem nyit meg éles adatbázist, nem küld eszköz- vagy naptárparancsokat. Az aktuálisan checkoutolt repo utasításait importálja.

```sh
python qa/context_runner.py
```

Ez a dry-run 90 esetet és alapértelmezésben 270 tervezett modellhívást jelez. API-hívást csak explicit --execute kapcsolóval indít. A kulcsot környezeti változóban kell biztosítani (OPENAI_API_KEY), nem repóban vagy argumentumban. Példa fizetős próba:

```sh
python qa/context_runner.py --model gpt-4.1-mini --execute --limit 3 --repeats 1 --output qa-smoke.json
```

A JSON jelentés commitot, modellt, ismétlést, esetazonosítót, elvárt és kapott választ, státuszt, hívási időt és szolgáltatói tokenadatot tartalmaz. Minden eltérés vagy hiba nem nulla kilépési kódot eredményez.

## Korlátok

Ez **szintetikus feleletválasztós upstream kontextusteszt**, nem teljes rendszerregresszió. Nem teszteli a retrieval, tanulás, HA ChatLog, naptár vagy eszközvezérlés tényleges működését. Az előzményeket és a visszakeresett adatot a fixture adja. Az eredmény nem használható önmagában a 99%-os éles pontosság igazolására. A 90 eset sablonvariáció, nem 90 független szemantikai kategória.

A stabil összehasonlításhoz ugyanazt a teszteszközt és az adott verzió tényleges kontextusépítését kell használni; a mostani fixture az alpha.2 módosítási rekordját tartalmazza. A stabil fixture adapter elkészült; a teljes end-to-end harness és költségkeret még nincs kész. Ne tekintsük az API-hívási időt teljes Assist-válaszidőnek.


## Páros összehasonlítás

```sh
python qa/context_runner.py --baseline-root /path/to/stable-checkout
```

Alapértelmezésben ez is dry-run: 540 tervezett hívás. A --execute és --model kapcsolóval indítható. A stabil checkout saját repo_instructions.py modulját használja, és a fixture-ben az alpha.2 ellenőrzött műveletrekordját a korábbi HA-ban lehetséges (no response) válaszra cseréli. Ez **modellezett**, nem ténylegesen rögzített stabil ChatLog. A retrieval-context mindkét ágon azonos fixture. Az eltérő HA/OpenAI Responses API viselkedését, cache-hatást és tényleges késleltetést nem modellezi.

A report tartalmazza mindkét commitot, a corpus hash-t, az esetenkénti romlást/javulást és az értékelhetetlen hibákat. Nem helyettesíti a teljes rendszer összehasonlítását. Csak megbízható saját checkoutot adj meg, mert Python modult importál belőle.


## APP-visszakeresési mérés

```sh
python qa/retrieval_runner.py
```

Alapértelmezésben három eset, legfeljebb kilenc tervezett API-hívás, hálózati hívás nélkül. Függőségek: az APP requirements.txt csomagjai. Fizetős futtatáshoz explicit --execute --model MODEL szükséges, OPENAI_API_KEY környezeti változóval. Esetenként új ideiglenes titkosított adatbázis készül; a tényleges server.recall dolgozik, a végső válasz továbbra is szintetikus upstream próba. A tanulás, explicit írási útvonal, tényleges HA és teljes Assist válaszidő még nincs lefedve. A runner nem nyit portot és nem érint éles adatbázist.


A --mutate kapcsolóval a módosított és törölt esetekben a tényleges server.manage fut le a visszakeresés előtt. A runner ellenőrzi a visszaigazolást és a teljes aktuális adatbázisállapotot; hibás állapot nem kaphat helyes válaszért PASS minősítést. Az aktív kontextus módosítási rekordja a tényleges szerverválaszból származik. A történeti eset változatlanul előre feltöltött adatbázissal indul. Legfeljebb négy API-hívás/eset. Ez még nem teljes HA vagy automatikus tanulási teszt.


A --mutate --learn kombináció az első felhasználói állítást a tényleges process_pending tanulási workerrel dolgozza fel, ellenőrzi a tartós tényt, a source_turn azonosítót és a függő naplóbejegyzések feldolgozását. Csak ezután engedi a módosítást vagy törlést. A történeti esetben a későbbi értéket továbbra is determinisztikus adatbázismódosítás állítja be. Az exact fixture-egyezés szigorúbb, mint a szemantikai azonosság: helyes parafrázis is eltérésként jelenhet meg, ezért ez nem általános tanulási pontosságmérés. Legfeljebb öt tervezett API-hívás/eset. A runner nem használ éles memóriát.


## Kibővített kontextuskorpusz

A context_runner.py --extended kapcsolóval 330 szintetikus esetet vizsgál (90 eredeti, 90 tulajdonlás, 90 preferencia, 60 személyazonosság). Három ismétlés és két verzió esetén 1980 tervezett hívás. A default továbbra is 90 eset. A kibővített esetek csak a kontextusrunnerben használhatók, nem a retrieval_runner teljes életciklusában. A sablonvariációk nem független statisztikai minták, és az éles naptár/HA-műveleteket nem fedik le. A stabil profil az extended esetek generikus visszaigazolásait nem alakítja át; a két verzió összevetése itt az eltérő repóutasításokra korlátozódik.

## Természetes magyar kontextuspróba

A --natural-hu külön 20 kézzel szerkesztett többfordulós esetet futtat, nem a sablonkorpusz újabb változatát. Alapértelmezésben dry-run; három ismétlés és két verzió esetén 120 tervezett hívás. A fixture a visszakeresett állapotot előre rögzíti, ezért nem teszteli a tényleges tanulást, STT-t vagy HA-eszközfeloldást. A kétértelmű kérdésben a teljes helylista vagy pontosítás a helyes válasz. A feleletválasztós pontszám nem természetes hangválasz-minőség.

## Szakaszonkénti teljesítmény (3.4.0-alpha.1)

```sh
python qa/perf_summary.py app.log core.log > baseline.json
python qa/perf_summary.py new-app.log new-core.log --baseline baseline.json > candidate.json
```

Csak a mérési időablak naplóját add meg, ne duplikáld az APP és Core sorokat. A HA loggerben a custom_components.nabu_recall INFO szint szükséges. A riport nem tartalmaz kérdésszöveget. Azonos modell, tesztadat és kérdéssorrend, legalább 20 ismétlés kategóriánként ajánlott. A p95 nearest-rank; a különböző státuszok nem keverednek. Az API stage count a mért kísérleteket, NR_USAGE a szolgáltatói válaszokat jelzi, nem az upstream HA modell tokenjeit. A returned státusz nem szemantikai PASS. A mérés STT/TTS nélkül történik; nincs időadatokból automatikus funkcionális minősítés. A mérési naplók nyers fájljai egyéb HA adatokat is tartalmazhatnak; megosztás előtt szűrd NR_PERF/NR_USAGE sorokra.


## Search effort A/B – HA újraindítása nélkül

`python3 qa/search_effort_probe.py` csak dry-run. `python3 qa/search_effort_probe.py --execute --model gpt-6-luna` 18 mesterséges kérdés, 2 ismétlés, 72 fizetős search_terms hívás. A modell egyezzen az APP openai_model értékével, nem az upstream HA ügynökével. A kulcsot az OPENAI_API_KEY környezetből vagy rejtett terminálbevitelből kapja. Csak az OpenAI HTTPS végpontjához csatlakozik, nem olvas HA/APP adatot, stdlib, nincs telepítés vagy restart. Azonos alpha.7 prompt, az egyetlen kísérleti eltérés reasoning_effort=none a defaulttal szemben; sorrend váltakozik. Régi (nem recent 12) szintetikus napló, tartós tények, ragozás, szinonima, személy, vegyes és módosítás/törlés. Az eredeti Store jelöltkeresési metódusok AST-egyezését teszt ellenőrzi. Az eredmény recall_search_effort.json; csak mesterséges kérdésekhez generált kifejezések és mérések, nincs kulcs. Bármely HTTP/parse hiba leállítja a futást, nincs retry. A shortlist-vizsgálat nem selector vagy végső válasz teszt; ellipszis és ismeretlen eset nem garantálható. PASS kizárólag első screening, nem kiadási engedély: páronként nincs elveszett korábban megtalált szükséges bizonyíték, gyorsabb medián, nem rosszabb p95 és token, nincs hiba vagy usage-hiány; az abszolút lefedettséget külön kell vizsgálni. Ha a modell nem támogatja a none értéket, nincs automatikus fallback.


## P-05 független keresési + selector ellenőrzés

Az előző P-04 probe mellé töltsd le a search_effort_validation.py fájlt ugyanarról a commitról, és futtasd `python3 search_effort_validation.py` (dry-run), majd `python3 search_effort_validation.py --execute --model gpt-6-luna`. 15 új eset × 2 ismétlés × 2 útvonal × 2 API-művelet = legfeljebb 120 fizetős hívás. Azonos keresőkifejezés-generáló prompt és változatlan eredeti AI.recall metódus (AST-egyezés teszt); a jelölt egyetlen változása a search_terms reasoning_effort=none és az előző offline replayben használt, már meglévő memory_query_terms alkalmazása a generált kifejezések összefűzésére. A két szófeldolgozást azonos kifejezésekkel is offline összehasonlítjuk. 180 zaj- és átfedő háttérrekord táblánként, külön 1000-es stressz korpusz ugyanazon generált kifejezésekkel, plusz fizetős hívás nélkül. Régi és friss előzmények, rokon tárgyak/személyek, magyar ragozás, szórend, szinonima, ékezet, explicit ismeretlen, javítás/törlés, vegyes és kontextusos kérdés. Szigorú fixture csoport/tiltott ID/unknown/mask ellenőrzés; nem teljes válaszértékelés. Az eredmény recall_search_validation.json. A mért retrieval_ms a search API + használt SQL shortlist + selector API összege, nem valódi HA Assist idő. Tényleges Store metódusok plain in-memory SQLite fixture-ben, nem SQLCipher/production server handler; a fast path, post-selection korrekció, HA upstream, STT/TTS nincs tesztelve. Az első API-hiba megszakítja a futást; nincs automatikus ismétlés vagy fallback. A 7/9 s APP határidő túllépése utólagos kapu, a QA socket timeout 15 s. Bármely páros szükséges bizonyítékvesztés, stresszvesztés, jelölt selector/coverage FAIL, rosszabb medián/p95 vagy teljes token, hiányos usage vagy időtúllépés blokkolja a screening PASS-t. A PASS sem jelent telepítési engedélyt. Nincs éles adat, restart vagy API-kulcs a riportban.
