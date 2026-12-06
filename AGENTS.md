# Nabu Recall – kötelező fejlesztői útmutató (ember és AI)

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
- Titkosított SQLCipher 0.6.2, /data/recall.sqlite3, hozzá tartozó helyi kulcs. A mentéshez adatbázis és kulcs együtt szükséges; hiányzó/hibás kulcs esetén tilos az adatbázist újrainicializálni. Slug nabu_recall és meglévő adatút megőrzendő. Banki adatok és hitelesítési titkok nem kerülhetnek tartós tárba. Közös háztartási hangasszisztens, nem hitelesített személyazonosság-tár.
- Az AI jelentést értelmez, a Python ellenőrzi és hajtja végre az írást. Naptárhoz friss adat, pontos eseményazonosítás, ellenőrzött eredmény; opcionális Google API meglévő OAuth-munkamenettel. Nincs vak ismételt írás. Egyes számú lámpakérés nem indokol teljes area-vezérlést.
- Vegyes kérésekben a memória, naptár, natív HA művelet egymástól elkülönítve kezelendő. Az esemény címe ne válasszon téves műveleti útvonalat.

## Forrástérkép
- conversation.py (HA): wrapper, explicit memóriaművelet, recall, upstream, naplózás. gateway.py: APP bridge (a tényleges fájlt ellenőrizd a repóban).
- repo_instructions.py: Nabu válaszadási szabályok; llm.py: naptár LLM-eszközök; calendar_engine.py, calendar_mutation.py, google_calendar.py, calendar_guard.py: naptári végrehajtás és ellenőrzés.
- APP server.py: bridge, process_pending, recall, manage; ai.py: learn, manage, recall, search_terms, usage; store.py: SQL-tranzakciók, tárolás, keresés; encryption.py: SQLCipher; policy.py, learning_source.py, current_facts.py: tanulási és aktuális tények védelme; journal_time.py: időhatárok; maintenance.py, journal_delete.py: karbantartás és naplóvédelem; dashboard.py: UI.
- .github/workflows/tests.yml: Python 3.12, függőségek, compileall, teljes unittest, HAOS Docker build és import. A helyi parancs: PYTHONPATH=nabu_recall python -m unittest discover -s tests -v. Valódi SQLCipher szükséges. A tesztadat mesterséges, API-titok és éles adat tilos a repóban.
- APP config.yaml, run.sh, Dockerfile, requirements.txt; HA manifest.json; install_integration.sh kizárólag a HA-integrációt cseréli, mentés /config/nabu_recall_backups alatt. APP külön frissítendő. Lásd docs/SAFE_CLEANUP_HU.md.

## Átadási állapot – 2026-12-05
- Stabil main: HA 3.2.0, APP 3.0.1; 369/369 CI, run 46942807140, commit 550198d.
- alpha-3.3.0-1: HA és APP 3.3.0-alpha.1; 380/380 CI, run 47502721298, commit 080e08a. MA-05 naptárcím útvonal, MA-02 kötegenkénti forrásazonosító, MA-06 szűk aktuális tulajdonlási védelem, MA-04 SQLCipher regresszió. A modell forrásválasztásának szemantikai helyessége nem garantált; hiányzó/érvénytelen többturnusos forrás ismeretlen. Régi forrásadatok nem javítandók találgatással. A source_turn azonosítók esetleges újrahasználatát és az explicit módosítások provenienciáját külön vizsgálni kell. Az aktív Assist-kontextus és az összetett kérdések élő tesztje hátravan. A CI szimulált AI-val is dolgozik; nem élő pontosságmérés.
- Következő: biztonságos APP/HA együttes staging és visszaállítás, éles célzott regresszió; QA Runner külön fejlesztői eszközként; azonos magyar 300–500 esetes készlet és ismétlések; teljesítmény baseline, majd alpha.2; karbantartás/időbeli érvényesség alpha.3. Ne indíts nagy refaktort mért indok nélkül.
- A minőségi célértékek, mérési protokoll: docs/QUALITY_GATE_HU.md. Minden későbbi AI előbb olvassa a tényleges branch/commit állapotát és a releváns forrásokat; ez a dokumentum nem helyettesíti a kód ellenőrzését.

## Alpha.4 átadás
- Állandó HA ág: alpha-3.3.0; jelölt: candidate-3.3.0-alpha.4. A f5c8a90 commit CI-je 413/413 PASS (47527124511). A jelölt szemantikai kontextusmaszkolást és célzott történeti válasz elkülönítést tartalmaz. Élő B4, D3–D5 és vegyes kérések ellenőrzése szükséges. Egyenkénti törlés kötelező. További funkcióbővítés előtt célzott HA teszt. Nem stabil kiadás.

## 2026-12-05 — Alpha.4 élő HA mérföldkő
- A ténylegesen telepített állandó fejlesztési csatorna `alpha-3.3.0-3`, Supervisor ID `f4e5f567`, slug `f4e5f567_nabu_recall`. A korábbi `alpha-3.3.0` elnevezés nem a telepített APP csatornája; jövőben ne hozzunk létre új APP-ot verziónként.
- Runtime commit `9d3a0601b03b8de7020ef6b6ecd8afb70513a070`, CI 47527616178: 414/414 PASS, Docker/import PASS.
- Felhasználói élő teszt 2026-12-05: A1–A6 és B1–B6 mind PASS (12/12). Aktív beszélgetésen belüli kulcshely-módosítás, történeti lekérdezés és aktuális visszaolvasás; egyetlen multiméter-emlék mentése, törlése, történeti visszaidézése és aktuális lekérdezése mind sikeres. Ez célzott teszt, nem általános szemantikai vagy teljesítménygarancia.
- Következő: változatlan alpha.4 mellett más emléktípusok, vegyes HA/naptár kérések és válaszidők ellenőrzése. Stabil main érintetlen. Tartós emlék törlése kizárólag egyesével.

## Alpha.4 — második élő tesztkör
- Felhasználói eredmény: C1–C4, C6, D1–D7, E1 PASS (13/13); C5, E2–E4 nem tesztelt. Összesen két körben 25/25 elvégzett teszt PASS, 4 nem tesztelt. Nincs PARTIAL vagy FAIL.
- Automatikusan tanult preferencia változása, több független emlék, egyenkénti törlés és történeti visszaidézés utáni aktuális lekérdezés, vegyes memória+szenzor lekérdezés sikeres.
- Felhasználó észlelt sebességnövekedést; összehasonlítható időmérés még nincs, ezért nem számszerűsített teljesítményjavulás.
- A működő alpha.4 runtime változatlan. A fennmaradó négy teszt és a stabil alapverzióhoz viszonyított regressziós/performance ellenőrzés szükséges a kiadási döntéshez.

## 3.4.0-alpha.1
Mérési referencia, semmilyen funkcionális optimalizálás még nincs. A stabil main 3.3.0 érintetlen. Következő: referencia élő mérés, közös HTTP session, lock, hibás rekordok, kisebb hibák, fast path, teljes regresszió. Az alpha.4 29/29 és main 23/23 élő teszt. NR_PERF/NR_USAGE csak numerikus adatok, fix címkék. A ténylegesen telepített ág alpha-3.3.0-3.

## 3.4.0-alpha.2
Csak HTTP session újrahasználat és életciklus. R01 referencia alpha.1: csonka APP/Core naplók, új beszélgetés minden kérdéshez, nincs terheléses vagy active_history mérés. Élő A/B szükséges. Stabil main változatlan.

## 3.4.0-alpha.3
Kötegenkénti lock release, FIFO várakozók, atomi tanulás változatlan. Egy kötegen belül továbbra is van várakozás; nem állítjuk, hogy teljesen megszűnt. Vegyes memória+ kérdés prompt sortörés javítása. Main 3.3.0 érintetlen. R02 élő sebességmérés nem kontrollált, a journal mérete változott; a HTTP újrahasználat megtartva.

## 3.4.0-alpha.4 (egyszerűsített jelölt)
Az első, karanténos kísérlet nem kerül a telepített ágra. Alpha.3 alap, változatlan DB-séma, hibás learn válasz felismerése, pending megtartása, sanitizált napló, későbbi meglévő retry. Tartósan hibás rekord továbbra is blokkolhat. Main érintetlen.

## 3.4.0-alpha.5
Szűk tanulási kérdésfelismerés (milyen/mik), naiv journal tesztóra explicit Budapest. A milyen kezdetű felkiáltások is kimaradnak a tartós automatikus tanulásból; journal változatlan. Calendar Engine, DB és main érintetlen. Élő regresszió szükséges.

## 3.4.0-alpha.6
Szűk, teljes mondatos helyiségvilágítás és jelen idejű hőmérséklet Fast Path. Általános helyiségnévlista (nem háztartási entity ID); minden más szemantikai útvonal. HTTP teszt nulla APP AI hívás és negatív minták. HA eszközválasztás és Calendar Engine érintetlen. Élő A/B szükséges.

## 3.4.0-alpha.7
Élő alpha.6: 29/32 PASS; C2 ismétlés sikeres, F1/F2 törölt tény visszatért, kalapács tulajdon PASS új sessionben, hely FAIL 25 perc után. A meglévő journal-jelöltekben illeszkedő visszaigazolt módosítás/törlés bizonyítéka átadva a kiválasztó kihagyása esetén is. Nem schema/tombstone, nincs plusz AI-hívás. Lexikális jelöltkorlát és modellfüggő; élő regresszió szükséges.
