# Nabu Recall – kötelező fejlesztői útmutató (ember és AI)

## Aktuális fejlesztési állapot

A [ROADMAP.md](ROADMAP.md) a központi aktuális fejlesztési ütemterv és nyitott feladatlista. Új fejlesztési munkamenet elején olvasd el a ROADMAP.md-t és ellenőrizd az aktuális main állapotot. Az alábbi dátumozott átadások történeti rekordok, nem mind aktuális státuszok. Frissítsd a ROADMAP.md-t igazolt előrelépéskor; a nem ellenőrzött eset ne legyen PASS. A 2026-12-10-i konszolidáció csak dokumentáció, a futási verzió 4.0.3.

## Nem alku tárgya
1. A korábbi kiadásokhoz képest rosszabb funkcionális eredmény NEM elfogadott. Egy javítás nem ronthat más funkciót, még akkor sem, ha az összesített pontosság javul. Funkciónként, azonos feltételekkel hasonlíts össze.
2. Feldolgozási sebesség és teljesítmény csökkenése NEM elfogadott. Mérd a medián és p95 végponti késleltetést, a háttértanulás áteresztőképességét, az API-hívásszámot és tokenhasználatot. Mérési zajt ismétléssel különíts el. Igazolt romlás esetén javíts vagy vond vissza a módosítást; ne engedj stabil kiadást.
3. Nulla ismert kritikus hiba, nulla igazolt regresszió, minden determinisztikus teszt PASS. Új hibához előbb reprodukciós teszt; tilos a tesztet a hibás kódhoz gyengíteni. A 100%-os automatizált teszt nem jelent 100%-os élő AI-pontosságot.
4. Csak indokolt, ellenőrzött, mérhetően hasznos változtatást végezz. Gyors, megbízható, rugalmas, egyszerű megoldások; kerülendő a szabályhalmozás, a konkrét tesztszavakra optimalizálás és az indokolatlan új architektúra.
5. A stabil main ág védett fejlesztési alap. Külön ág, minden funkcionális változtatás verziózva; érintett APP és integráció verziója, changelog, telepítő és verziótesztek konzisztensen aktualizálandók. Stabil kiadás csak tulajdonosi jóváhagyással, igazolt tesztekkel. A korábbi állapot és visszaállítás megőrzendő.
6. Ne állj meg szükségtelen részjóváhagyásokért egy már egyeztetett fejlesztés során. A ténylegesen végrehajtott munkát, commitokat, CI-naplót és nyitott hibákat dokumentáld; függő tesztet ne nevezd PASS-nak. Éles adatot és eszközt engedély nélkül ne módosíts.
7. Természetes magyar nyelvű, tömör hangválasz; sikert csak ellenőrzött végrehajtás után jelezz. A tervek és szándékok hasznos tartós emlékek lehetnek, nem tekintendők önmagukban hibának. A tervezett változás nem azonos a végrehajtott változással.

8. A magyar nyelv önálló minőségi kapu. Természetes, ragozott, ellipszises, szabad szórendű és önjavító többfordulós beszéd, ékezet- és STT-eltérések, magyar-angol HA nevek kötelező tesztterületek. A nyelvi normalizálás nem változtathatja meg a jelentést vagy a személyazonosságot. Ne követelj pontos szövegegyezést általános szemantikai tanulásnál; a determinisztikus szűk útvonalak és strukturált invariánsok maradjanak egzaktak.

9. Állandó HA tesztcsatorna: alpha-3.3.0-3, repository URL https://github.com/hollosipeti/nabu-recall#alpha-3.3.0-3. A stabil main és a teszt APP adatbázisa, kulcsa, beállításai külön maradnak. A teszt APP slug és repository URL soha ne változzon a verzióemeléseknél; HA felületéről frissíthető maradjon. A fejlesztés történhet ideiglenes jelölt ágon, de a HA tesztcsatornára csak igazolt CI után kerüljön fast-forward frissítés; régi ágak és commitok megőrzendők. Új jelölt ne igényeljen új APP telepítést. Az integrációt külön kell frissíteni. Éles main csak jóváhagyás után.

## Architektúra és határok
- HA-integráció: custom_components/nabu_recall; APP: nabu_recall. Két külön telepített komponens. Az eredeti HA OpenAI Conversation upstream ügynök és natív eszközvezérlés megmarad.
- Általános viselkedés, stílus, háztartási és eszközvezérlési utasítások kizárólag a HA OpenAI Instructions mezőben; ne duplikáld a kódban. Nabu-specifikus memória- és naptárszabályok a repóban; lásd NABU_RECALL_PROMPT.md.
- Kettős memória: 45 napos verbatim, kereshető forgó napló és lejárat nélküli tartós tények, preferenciák, tervek. A történeti napló nem igazol aktuális törölt/módosított tényt. Törölt tartós emlék nem tanulható újra korábbi asszisztensválaszból; új felhasználói állítás viszont új tényt alapozhat meg. A napló történeti visszakeresése maradjon használható.
- Titkosított SQLCipher 0.6.2, `/data/recall.sqlite3`, hozzá tartozó `/data/recall.key` helyi kulcs. Mindkét útvonal az APP saját Docker-konténerében értendő, a Supervisor perzisztens APP-adattárolóján, nem a HA `/config` alatt. A mentéshez adatbázis és kulcs együtt szükséges; használj támogatott HA APP-mentést, ne másolj futó WAL-adatbázist kézzel. A mentés és a kulcs bizalmas; az éles és teszt APP adatait ne keverd össze; hiányzó/hibás kulcs esetén tilos az adatbázist újrainicializálni. Slug nabu_recall és meglévő adatút megőrzendő. Banki adatok és hitelesítési titkok nem kerülhetnek tartós tárba. Közös háztartási hangasszisztens, nem hitelesített személyazonosság-tár.
- Az AI jelentést értelmez, a Python ellenőrzi és hajtja végre az írást. Naptárhoz friss adat, pontos eseményazonosítás, ellenőrzött eredmény; opcionális Google API meglévő OAuth-munkamenettel. Nincs vak ismételt írás. Egyes számú lámpakérés nem indokol teljes area-vezérlést.
- Vegyes kérésekben a memória, naptár, natív HA művelet egymástól elkülönítve kezelendő. Az esemény címe ne válasszon téves műveleti útvonalat.

## Forrástérkép
- conversation.py (HA): wrapper, explicit memóriaművelet, recall, upstream, naplózás. gateway.py: APP bridge (a tényleges fájlt ellenőrizd a repóban).
- repo_instructions.py: Nabu válaszadási szabályok; llm.py: naptár LLM-eszközök; calendar_engine.py, calendar_mutation.py, google_calendar.py, calendar_guard.py: naptári végrehajtás és ellenőrzés.
- APP server.py: bridge, process_pending, recall, manage; ai.py: learn, manage, recall, search_terms, usage; store.py: SQL-tranzakciók, tárolás, keresés; encryption.py: SQLCipher; policy.py, learning_source.py, current_facts.py: tanulási és aktuális tények védelme; journal_time.py: időhatárok; maintenance.py, journal_delete.py: karbantartás és naplóvédelem; dashboard.py: UI.
- .github/workflows/tests.yml: Python 3.12, függőségek, compileall, teljes unittest, HAOS Docker build és import. A helyi parancs: PYTHONPATH=nabu_recall python -m unittest discover -s tests -v. Valódi SQLCipher szükséges. A tesztadat mesterséges, API-titok és éles adat tilos a repóban.
- APP config.yaml, run.sh, Dockerfile, requirements.txt; HA manifest.json; install_integration.sh kizárólag a HA-integrációt cseréli, mentés /config/nabu_recall_backups alatt. APP külön frissítendő. Lásd docs/SAFE_CLEANUP_HU.md.

## Aktuális átadás — 2026-12-05

- Fő kiadás: 3.3.0 APP + integráció, a tesztelt alpha.4 logikája változatlan.
- Tesztcsatorna: alpha-3.3.0-3, Supervisor ID f4e5f567; a fejlesztői APP és adatai megőrzendők. Az alpha-3.3.0 ág nem a telepített csatorna.
- Alpha.4 runtime commit 9d3a0601b03b8de7020ef6b6ecd8afb70513a070; CI 47527616178: 414/414, Docker/import PASS. Tulajdonosi élő teszt A1–B6 és C1–E4: 29/29 PASS (a négy jelöletlen esetet a tulajdonos külön megerősítette). Észlelt gyorsulás. Objektív páros teljesítménymérés és nagy mintás AI-mérés még nyitott; a 3.3.0 kiadást a tulajdonos ennek ismeretében kérte. A minőségi kapu elvei változatlanok.
- Korábbi stabil mentőág: stable-3.2.0-before-3.3.0, commit 550198d80bbafe58c4d8f5a53b263ba1b9cc1cdf; APP 3.0.1, integráció 3.2.0. Az APP visszaállítása HA-mentést igényelhet.
- További fejlesztés kizárólag indokolt mérési vagy reprodukciós eredményből; egyenkénti hangos tartósemlék-törlés kötelező. További nyitott vizsgálat: a source_turn azonosítók esetleges újrahasználata és explicit módosítások provenienciája, élő szemantikai és teljesítményteszt. Ne indíts nagy refaktort mért indok nélkül.

## 2026-12-06 — 3.3.0 éles regressziós ellenőrzés
- A tulajdonos visszajelzése alapján a főkiadás telepítése és az új HA OpenAI-modell beállítása után A1–A3, B1–B6, C1–C6, D1–D4, E1–E4: 23/23 PASS, nincs PARTIAL vagy FAIL. Meglévő éles memória, automatikus tanulás és aktív kontextus, garázsvilágítás és szenzorállapot, vegyes memória/HA és memória/naptár olvasás, egyedi törlés és történeti visszakeresés sikeres.
- Összesített tulajdonosi élő teszt: alpha.4 29/29 + 3.3.0 23/23 = 52/52. Ezek célzott esetek, nem független statisztikai minták. A 3.3.0 kiadási CI 414/414, Docker/import PASS (47530457432). Objektív páros sebességmérés és nagy mintás szemantikai vizsgálat továbbra sem történt.
- Nincs új reprodukált hiba; futási kód és verzió változatlan. Az állandó fejlesztési APP csatorna alpha-3.3.0-3 megőrzendő.

## 3.4.0 — 2026-12-06 (fő kiadás)

- Az alpha.7 futási logikája változatlan. Közös HTTP session, kötegenkénti zárolás, hibás tanulási válasz újrapróbálása, Fast Path, visszaigazolt történeti memóriaműveletek figyelembevétele.
- Változatlan APP slug, adatbázisséma, titkosítás, Calendar Engine és integrációs domain. Frissítés előtt HA-mentés szükséges.
- Alpha.7 CI 432/432, Docker/import PASS (47632942535), célzott élő teszt 7/7 PASS. Alpha.6 teljes teszt 29/32 PASS. Teljes alpha.7 regresszió és kontrollált páros mérés még nyitott; tulajdonosi jóváhagyással kiadott változat.
- Visszaállítás: stable-3.3.0-before-3.4.0 és frissítés előtti HA APP-mentés. A fejlesztői csatorna alpha-3.3.0-3 változatlan.


## 4.0.0 kiadási előkészítés — 2026-12-09

- Utolsó funkcionális jelölt: 4.0.0-alpha.32, commit b94afe9efe67a7dec1bbf95ecf31c0a308a1fd03; CI 48337997660 PASS. Állandó tesztcsatorna megőrzendő.
- Végleges csomag: release-4.0.0, CI 48341944200 PASS (677/677 Python teszt, JavaScript, Docker/import). A tulajdonos a Lovelace mobil/tablet működését visszaigazolta és a main főkiadást jóváhagyta. A teljes élő regresszió, külön Waze+hang próba és páros teljesítménymérés nincs dokumentálva; ne jelöld ezeket PASS-nak. Visszaállítás: stable-3.4.0-before-4.0.0; lásd docs/RELEASE_4_HU.md.

## 4.0.1 — R02 javító kiadás

R01 éles 10/10 PASS, R02 6/8 PASS, 2 PARTIAL. Az aktív emlékeztető kifejezés nem jutott proaktív ágra, és a list eszköz az éles feladatokat kizárta. A hangos kérdés két közvetlen HA-hívással sikeres, a Recall-kivétel oka ismeretlen. Az alpha.1 CI 48356120117 PASS; a tulajdonos kérésére az éles main frissítése után célzott újratesztelés. Ne jelöld a nyugtázást vagy a szemantikai AI-bemondást PASS-nak élő bizonyíték nélkül. Mentőág: stable-4.0.0-before-4.0.1. Az állandó tesztcsatorna nem módosul.

## 4.0.2 — R03.1

4.0.1 célzott élő R02 újrateszt 5/5 PASS, nyugtázási hiba oka nem bizonyított. R03.1 elutasítás: a természetes „érjen a pályaudvarra” kérés travel_request hamis eredményt adott, bár az AI helyes utazási mezőket adott. A javítás célhelyet jelző kifejezéshez köti az új érkezési alakokat; a tool guard, helykeresés és jóváhagyás nem lazul. Élő R03/R04 nyitott. Mentőág stable-4.0.1-before-4.0.2.

## 4.0.3 — utazási kommunikáció

R03 éles 4.0.2: 5 PASS, 1 PARTIAL, a feloldott angol helynév megismétlése miatt. A kétcsatornás kézbesítés sikeres. A jóváhagyás egyetlen tényleges feloldott jelöltet mond ki; ne takard el az eltérő jelöltet az eredeti névvel. Az AI-tól magyar, tömör, de pontos helynevet kérünk. Kézbesítés az eredeti kért célhelynévvel; koordináták, forrás, tároló, Waze és jóváhagyás változatlan. Nyelvi élő próba és R04 nyitott.

## 4.0.4 — R07 helyszín és naptárfeloldás

A 4.0.3 R04–R06 élő 21/21 PASS. R07: a létrehozó tool helyszín mezője hiányzott, a kapcsolt utazás konkrét naptárazonosítót követelt és a hiányzó helyszín nem jutott célzott pontosításig. Helyszín továbbítása és ellenőrzése, célzott read-only naptári keresés, változatlan engedélykör és jóváhagyás. Éles R07 újrateszt és szemantikai/latency regresszió nyitott. Ne jelöld PASS-nak. Az éles 4.0.3 mentőága: stable-4.0.3-before-4.0.4.

4.0.4 kiadási CI 48750767931, 703/703 Python, JS, Docker/import PASS; main kiadási commit fbc4939c8ac60b93c3cf2e7f76678b28ecb7604a. Következő: R07 újrateszt az éles rendszeren; ne feltételezd a helyszín vagy az automatikus naptárválasztás élő sikerét előzetesen.

## 4.0.5 — R09 helyzet és routing

A szóköz nélküli emlékeztetőparancs célzott normalizálása mellett a naptárlétrehozás guardja is vizsgálja az eredeti utterance-t. Új utazás: alapértelmezett origin a konfigurált címzett, explicit fix origin megőrzése; HA lokális koordinátafeloldás, frissesség 60 perc, ismert pontosság 500 m, frissen igazolt home esetén konfigurált zóna; más személy tilos, nincs away home fallback. Hat órán belül egy foreground Waze-előbecslés a jóváhagyás előtt, irreális idő esetén figyelmeztetés, külön igen, később újraolvasott helyzet. Régi feladatokat nem migrálunk. Mérendő az új Waze-hívás latenciája; nem állítunk változatlan válaszidőt vagy garantált GPS-frissességet. Élő R09 és határesetek még nyitottak. Mentőág stable-4.0.4-before-4.0.5.

4.0.5 kiadási CI 48755900904, 713/713 Python, JS, Docker/import PASS; main kiadási commit bddd179e6edac01cc7ac86a1dc4c423fb17ab215. R09 élő újrateszt előtt a korábbi hibás feladat és tesztesemény célzott ellenőrzése/törlése. A tényleges Waze-pozíció és kézbesítés nem tekinthető igazoltnak.

## 4.0.6 — Relatív idő és kommunikáció

R16 első próba intermittáló hibája: idő ismert, upstream clarify missing=time. R16 konfigurációs újrateszt 6/6 PASS, ez nem igazolta az időfeloldást. A célzott helyi relatív időfeloldás nem általános természetesnyelvi parser: egyértelmű kérés és érkezési szemantika, UTC elapsed duration, a kérés idejéhez kötve, rövid életű draftban megőrizve. Téves időpontosításnál azonos tool hívásban javaslat csak függetlenül igazolt címzett és teljes egyszerű üzenet mellett, egyébként ismert időt tartalmazó tool korrekció. Külön jóváhagyás és stale revízió védelem változatlan. Rövid magyar utazási szöveg, tényleges jelölt és egyedi tartalom megőrzése. Éles próba és páros latency mérés még nyitott. Mentőág stable-4.0.5-before-4.0.6.

4.0.6 kiadási CI 48765067757, 725/725 Python, JS, Docker/import PASS; main kiadási commit d0535c3050f30b61a3a921c1f90e57cbaf89ac66. R17 éles próba nyitott. A szűk parser nem jelent általános relatív időpont pontosságot; az első CI tesztbefoglaló importhibája javítva és újrafuttatva. A 4.0.5 mentőág megmaradt.

## 4.0.7 — Utazási kommunikáció és Dockerfile

A tulajdonos 4.0.6-os bemondását túl hosszúnak találta. Nem tartható érkezés figyelmeztetése elöl; alapértelmezett tartalékok, GPS és kézbesítési részletek nem ismétlődnek. Explicit fix origin, időpontok, eltérő csatorna/tartalék, naptári esemény és egyedi tartalom megmarad. Nincs új AI-hívás, jóváhagyás változatlan. Supervisor 4.0.6 sikeres APP frissítése build.yaml deprecation warninggal. Dockerfile hivatalos multi-arch HA base:3.22 (3.21 támogatás megszűnt), mindkét deklarált architektúra CI; mentőág stable-4.0.6-before-4.0.7. R17 és éles Supervisor ellenőrzés nyitott.

4.0.7 kiadási CI 48772254925, 730/730 Python, JS és mindkét natív APP Docker build/import/architektúra PASS; main kiadási commit 250f3b649d06b8c4439a592ba42177bb86d3885c. Első CI egy elavult szöveges tesztelvárás miatt hibázott; igazítva, újrafuttatva. 4.0.6 mentőág megmaradt. Élő R17 és Supervisor ellenőrzés, páros latency mérés nyitott.
