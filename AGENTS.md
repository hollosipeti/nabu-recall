# Nabu Recall – kötelező fejlesztői útmutató (ember és AI)

## Aktuális fejlesztési állapot

A [ROADMAP.md](ROADMAP.md) a központi aktuális fejlesztési ütemterv és nyitott feladatlista. Új fejlesztési munkamenet elején olvasd el a ROADMAP.md-t és ellenőrizd az aktuális main állapotot. Frissítsd a ROADMAP.md-t igazolt előrelépéskor; a nem ellenőrzött eset ne legyen PASS. A 4.1.0 aktuális kiadási összefoglalója és nyitott kapui: [docs/RELEASE_41_HU.md](docs/RELEASE_41_HU.md). A korábbi átadások, döntések és kudarcok: [HISTORY.md](HISTORY.md), [archívum](docs/ARCHIVE.md).

## Elsődleges fejlesztési mandátum — 2026-12-14

**Funkcióstop. A legfontosabb cél a stabil, hibamentes, gördülékeny magyar nyelvű működés.** A meglévő funkciók megbízhatóságát kell javítani, nem új képességet hozzáadni. Új funkció, autonóm intelligencia vagy új memóriafunkció fejlesztése szünetel, amíg a stabilizálási elfogadási kapuk teljesülését a tulajdonos nem igazolja. A korábbi távlati ötletek megmaradnak a ROADMAP-ban, de nem aktív fejlesztési feladatok.

- Jelentés alapján azonosítsd a kérést, ne konkrét tesztmondatokra szabott kulcsszavak alapján. Természetes magyar, teljesen értelmes mondatokkal, eltérő szórenddel, ragozással, szinonimákkal és többfordulós párbeszédekkel tesztelj. Azonos jelentéshez azonos végrehajtási út tartozzon.
- Egyértelmű kérés: helyes művelet a megfelelő rendszeren, felesleges visszakérdezés nélkül; hiányos vagy kétértelmű kérés: célzott, rövid magyar pontosítás; hibás vagy ellentmondásos kérés: hiba felismerése, érdemi pontosítás vagy elutasítás. Nincs találgatás, hamis siker, téves mellékhatás.
- Személynek szóló jövőbeli emlékeztető, jelzés vagy tájékoztatás a Nabu Recall proaktív registry felelőssége; a natív HA schedule_command csak az időzített eszközművelethez marad, a natív timer külön. A Recallra tartozó feladat nem kerülhet át némán a natív ütemezőbe, naptárba vagy memóriába. A meglévő jóváhagyási és kézbesítési policy nem lazítható.
- Minden javítás előtt reprodukciós eset, utána több független magyar megfogalmazás, közeli negatív példa, többfordulós pontosítás, hibás és hiányos kérés. A teszt ellenőrizze a tényleges tool/route, paraméter, tárolt állapot és mellékhatás eredményét, ne pusztán a válasz szövegét. Ne tesztelj mesterséges, értelmetlen mondatokat a nyelvi változatosság látszatáért.
- A fejlesztő feladata a lehető legtöbb automatizálható próba futtatása: teljes CI, nyelvi korpusz, valódi modellel izolált ellenőrzés, amennyiben a hozzáférés és költségengedély adott. A tulajdonost ne terheld ismétlődő tesztelésekkel vagy indokolatlan újraindításokkal. Az élő HA-próbákat összevont, célzott elfogadási körre tartogasd.
- A nulla ismert hiba és igazolt regresszió, az összes determinisztikus teszt sikere és a független nyelvi/élő ellenőrzés a cél. A 100%-os véges teszteredmény nem garantál minden lehetséges jövőbeli magyar megfogalmazást. Sem mock, sem offline CI nem nevezhető valódi AI/HA élő tesztnek.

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

## Dokumentáció rendje
- README: telepítés, aktuális működés és konfiguráció. ROADMAP: csak ténylegesen nyitott célok, döntési határok és aktuális státusz. HISTORY: lezárt mérföldkövek, hibák, elvetett kísérletek, eredmények és tanulságok.
- CHANGELOG: verziók, kiadási változások. A részletes történeti forrásokat commitra mutató archív linkkel őrizzük, nem másoljuk több aktív dokumentumba.
- Proaktív modulok: proactive_intent.py / proactive_llm.py (routing, izolált eszközkészlet), proactive_confirmation.py / proactive_draft.py (jóváhagyás, revízió), proactive_store.py / proactive_events.py (HA tároló és események), proactive_delivery.py / proactive_context.py (kézbesítés és friss briefing), proactive_travel*.py (Waze). Ne hozz létre párhuzamos ütemezőt.
- A tesztkód és a reprodukciós esetek nem szemét: megőrzendők. Dokumentációs konszolidáció önmagában nem futási verzióemelés. A régi ág csak akkor vonható ki, ha teljes commitja tartós referencián elérhető, nyitott PR és telepítési/visszaállítási függőség nincs. Force push és Git-történet átírása tilos.

A korábbi részletes átadások: [teljes eredeti dokumentum](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/AGENTS.md).
