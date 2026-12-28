# Nabu Recall – kötelező fejlesztői útmutató (ember és AI)

## Fejlesztői AI-költség – tulajdonosi prioritás

**A költségprobléma a ChatGPT és a Codexbe integrált GPT fejlesztői használatának idő-, token- és keretfogyasztása, NEM a Nabu Recall Home Assistant/OpenAI API-hívásainak díja.** A két költséget ne keverd össze; a HA-ban futó asszisztens működését ne korlátozd emiatt.

- A feladatot a lehető legkisebb elegendő munkakörben, kevés eszközhívással, célzott fájlolvasással és rövid válaszokkal végezd el. Kerüld a teljes repo-, napló- és kontextus-újraolvasást, az indokolatlan újratervezést, párhuzamos ügynököket és ismétlődő teszt–javítás köröket.
- Ne futtass teljes regressziót a Codexen keresztül külön jóváhagyás nélkül; adj egy közvetlenül futtatható terminálparancsot vagy használd a már meglévő CI-eredményeket. A célzott tesztkimenetből csak az összegzést és a releváns hibákat olvasd be.
- Egy konkrét hibán dolgozz, a működő részekhez ne nyúlj. Dokumentációs feladatnál csak dokumentációt ellenőrizz és módosíts.
- Ha a célzott munka elfogadható eredményt adott, fejezd be; ne indíts újabb ellenőrzési vagy optimalizálási kört pusztán elővigyázatosságból. A nagyobb vizsgálatot, újabb teljes tesztkört vagy tartósan költséges fejlesztési folyamatot előbb egyeztesd a tulajdonossal.
- A HA-ban végzett célzott élő próbák és a normál használat külön költségkategória. A fejlesztői költségcsökkentés nem indok a valós HA-próbák automatikus kihagyására vagy a termék pontosságának csökkentésére; a tesztelés egyéb jogosultsági és biztonsági szabályai változatlanok.


## Munkakezdés
Fejlesztési munkamenet elején ismerd meg a HISTORY.md 2026. december 20-i kudarcelemzését és a docs/STATUS_HU.md aktuális állapotát; már beolvasott, változatlan anyagot ne olvass újra. Kizárólag dokumentációs munkánál csak az érintett dokumentumokat vizsgáld. A 2026. december 20-i Proactive-kísérlet történeti, lezárt fejlesztés. Az új, naptárhoz kapcsolt Agenda az 5.2.0 MAIN része. A fejlesztési alap kizárólag a `main`. Az aktuális főág telepítője kizárólag a main ágat fogadja el. Az üzemelő `recovery-3.3.0-baseline` APP-csatorna a kivétel, érintetlenül megőrzendő. Új funkció csak a jelenlegi főág élő elfogadási kapuja és tulajdonosi jóváhagyás után indítható.

## Kötelező validált kérésadatbázis

Funkcionális hibajavítás vagy fejlesztés kezdetén vizsgáld meg a [qa/validated_requests.json](qa/validated_requests.json) kérésadatbázis releváns eseteit és a [gondozási szabályokat](qa/VALIDATED_REQUESTS_HU.md); nem kell minden feladathoz a teljes adatbázist ismételten beolvasni. A természetes alap kérdéssort a tulajdonos állítja össze és hagyja jóvá. **Minden, a tulajdonos által jelzett hibára futott kérés eredeti megfogalmazását és releváns előfeltételét külön kérés nélkül, a javítás előtt rögzítsd a közös adatbázisba.** A meglévő esethez új megfigyelést adj, ne töröld és ne írd át a korábbi hibát. A javított esetek később kötelező regressziós esetek. Az ellenőrzött verziót, a PASS/FAIL-t és a bizonyíték típusát (élő tulajdonosi / helyi reprodukció) külön rögzítsd; a nem futott eset nem PASS. A hibás tesztmondat kizárt teszt, nem igazolt termékhiba. Jóváhagyás nélkül ne bővítsd az elfogadott alap kérdéssort. Éles beszélgetéseket ne gyűjts automatikusan, csak a tulajdonos által jelentett, tesztelésre alkalmas tartalmat használd; személyes adatot anonimizálj, titkot vagy nyers éles naplót ne commitolj. A nyilvántartás QA-adat, nem futásidejű prompt vagy szótár.

## Nem alku tárgya
1. A korábbi kiadásokhoz képest rosszabb funkcionális eredmény NEM elfogadott. Egy javítás nem ronthat más funkciót, még akkor sem, ha az összesített pontosság javul. Funkciónként, azonos feltételekkel hasonlíts össze.
2. Feldolgozási sebesség és teljesítmény csökkenése NEM elfogadott. Mérd a medián és p95 végponti késleltetést, a háttértanulás áteresztőképességét, az API-hívásszámot és tokenhasználatot. Mérési zajt ismétléssel különíts el. Igazolt romlás esetén javíts vagy vond vissza a módosítást; ne engedj stabil kiadást.
3. Nulla ismert kritikus hiba, nulla igazolt regresszió, minden determinisztikus teszt PASS. Új hibához előbb reprodukciós teszt; tilos a tesztet a hibás kódhoz gyengíteni. A 100%-os automatizált teszt nem jelent 100%-os élő AI-pontosságot.
4. Csak indokolt, ellenőrzött, mérhetően hasznos változtatást végezz. Gyors, megbízható, rugalmas, egyszerű megoldások; kerülendő a szabályhalmozás, a konkrét tesztszavakra optimalizálás és az indokolatlan új architektúra.
5. A stabil main ág védett fejlesztési alap. Külön ág, minden funkcionális változtatás verziózva; érintett APP és integráció verziója, changelog, telepítő és verziótesztek konzisztensen aktualizálandók. Stabil kiadás csak tulajdonosi jóváhagyással, igazolt tesztekkel. A korábbi állapot és visszaállítás megőrzendő.
6. Ne állj meg szükségtelen részjóváhagyásokért egy már egyeztetett fejlesztés során. A ténylegesen végrehajtott munkát, commitokat, CI-naplót és nyitott hibákat dokumentáld; függő tesztet ne nevezd PASS-nak. Éles adatot és eszközt engedély nélkül ne módosíts.
7. Természetes magyar nyelvű, tömör hangválasz; sikert csak ellenőrzött végrehajtás után jelezz. A tervek és szándékok hasznos tartós emlékek lehetnek, nem tekintendők önmagukban hibának. A tervezett változás nem azonos a végrehajtott változással.

8. A magyar nyelv önálló minőségi kapu. Természetes, ragozott, ellipszises, szabad szórendű és önjavító többfordulós beszéd, ékezet- és STT-eltérések, magyar-angol HA nevek kötelező tesztterületek. **A normál élő tesztkérések önmagukban érthető, teljes, természetes magyar mondatok legyenek, egyértelmű tárggyal és szükség esetén naptárral, dátummal, hatókörrel.** A hiányos, ellipszises vagy többértelmű információ külön, név szerint jelölt párbeszéd-/pontosítási tesztként szerepeljen: az asszisztens kérdezzen vissza, ha a szükséges információ nem azonosítható. A szemantikai minőséget nem igazolja önmagában a kulcsszóegyezés vagy a modell sikert állító szövege. A nyelvi normalizálás nem változtathatja meg a jelentést vagy a személyazonosságot. Ne követelj pontos szövegegyezést általános szemantikai tanulásnál; a determinisztikus szűk útvonalak és strukturált invariánsok maradjanak egzaktak.

9. A main aktuális használati alap az APP 5.2.0 és a HA-integráció 5.2.0 (`v5.2.0`). A tényleges elfogadási állapotot a [státuszlap](docs/STATUS_HU.md) és az [Agenda audit](docs/AGENDA_ROUTE_AUDIT_HU.md) rögzíti. A következő fejlesztési ciklus alapja a család tényleges használatából jelzett, reprodukálható hiba; új funkciófejlesztés külön tulajdonosi jóváhagyásig szünetel. A tulajdonos telepített recovery APP-csatornája: `recovery-3.3.0-baseline`, repository URL https://github.com/hollosipeti/nabu-recall#recovery-3.3.0-baseline, verzió 3.3.1. Ez megőrzendő. A meglévő APP slug, URL, adatbázis, kulcs és beállítások nem változhatnak. Új fejlesztéshez csak az elfogadott főágból induló, átmeneti tesztág és elkülönített teszt-APP használható. A lezárt tesztágakat törölni kell, a kudarcokat a HISTORY.md-ben rögzíteni. Éles main csak igazolt CI és tulajdonosi jóváhagyás után.

10. Kötelező adatmegőrzési és monoton verziókapu: a telepített main és recovery APP-ot soha ne kelljen törölni alacsonyabb verzió miatt. Az előző éles main tényleges archivált kódjával előállított SQLCipher adatbázison teljes sor-, kulcs-, napló-, beállítás- és újraindítás-ellenőrzés szükséges az új APP konténerben. Éles adat csak tulajdonosi ellenőrzéssel; frissítés előtt visszaállítható APP- és Core-mentés, azonos repository/slug/hostname, változatlan kulcs. Tilos az éles APP törlése vagy telepítése másik csatornán migrációként. A 4.2.0 adatmegőrzési kapuja sikeres, a tulajdonos a MAIN kiadást jóváhagyta; a recovery csatorna külön változatlan. Az aktuális frissítéshez lásd [5.2.0 frissítés és visszaállítás](docs/UPGRADE_520_HU.md); a korábbi adatmegőrzési kapu történeti leírása: docs/UPGRADE_410_HU.md.

## Architektúra és határok
- Fejlesztői segédprogram API-kulcsot, tokent, jelszót vagy teljes konfigurációt soha nem jeleníthet meg eszközkimenetben, naplóban, jelentésben vagy kivételüzenetben. Csak előre engedélyezett konfigurációs mezőket olvass és adj vissza. A távoli hibaüzenetet ne továbbítsd nyersen; engedélyezett hibakódot vagy általános hibatípust használj. A VM-konzol pufferét és a teljes API-választ kivételbe illeszteni tilos. A mentésfájlok jogosultsága legfeljebb 0600; ellenőrzéskor csak lenyomatot vagy szűkített állapotot közölj. A kimeneti határt szintetikus titokkal teszteld.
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

## Történeti átadás — 2026-12-19

A következő bejegyzések korabeli állapotjelentések. A bennük szereplő lezárt ágak nevei és verziói nem aktuális telepítési vagy fejlesztési célok.

- Történeti MAIN (4.2.0 APP + integráció): a 3.3.1 (bizonyított alpha.2 APP / alpha.6 integráció) működési logikája változatlan. A recovery 3.3.1 és a régi 4.1.0 main archívuma (archive-main-4.1.0-before-3.3.1) megőrizve. A 4.1.0 → 4.2.0 SQLCipher adatmegőrzési kapu CI 50502168412 és 50502321694 PASS, 252/252 tartós sor mindkét mesterséges példányban változatlan. Az éles frissítés utáni adatellenőrzés függő.
- 32/32 REST, 4/4 garázs és 6/6 hangpróba PASS; 453/453 CI (50494554953), Docker/import PASS. Teljesítménymérés korlátai, nyitott esetek, proaktív hatókör: docs/STATUS_HU.md. A jelenlegi kiadás tulajdonosi jóváhagyása nem enyhíti a következő fejlesztések minőségi kapuját.
- További fejlesztés külön ágon. Proaktív emlékeztető, Waze és Agenda nem része a 4.2.0-nak.

## Történeti átadás — 2026-12-05

- Fő kiadás: 3.3.0 APP + integráció, a tesztelt alpha.4 logikája változatlan.
- Tesztcsatorna: alpha-3.3.0-3, Supervisor ID f4e5f567; a fejlesztői APP és adatai megőrzendők. Az alpha-3.3.0 ág nem a telepített csatorna.
- Alpha.4 runtime commit 9d3a0601b03b8de7020ef6b6ecd8afb70513a070; CI 47527616178: 414/414, Docker/import PASS. Tulajdonosi élő teszt A1–B6 és C1–E4: 29/29 PASS (a négy jelöletlen esetet a tulajdonos külön megerősítette). Észlelt gyorsulás. Objektív páros teljesítménymérés és nagy mintás AI-mérés még nyitott; a 3.3.0 kiadást a tulajdonos ennek ismeretében kérte. A minőségi kapu elvei változatlanok.
- Korábbi stabil mentőág: stable-3.2.0-before-3.3.0, commit 550198d80bbafe58c4d8f5a53b263ba1b9cc1cdf; APP 3.0.1, integráció 3.2.0. Az APP visszaállítása HA-mentést igényelhet.
- További fejlesztés kizárólag indokolt mérési vagy reprodukciós eredményből; egyenkénti hangos tartósemlék-törlés kötelező. További nyitott vizsgálat: a source_turn azonosítók esetleges újrahasználata és explicit módosítások provenienciája, élő szemantikai és teljesítményteszt. Ne indíts nagy refaktort mért indok nélkül.

## Élő HA-mérések időzítése

Az előző Assist-válasz befejezésétől a következő kérés indításáig mért szünet Normal esetén alapértelmezetten 5–10 s, Dialogue esetén 1–3 s, Idle esetén 15 s, Stress esetén 0–0,5 s. A várakozás, ellenőrzés és jelentésmentés ideje a válaszidőn kívül marad. Rögzítsd a tervezett és tényleges szüneteket, a mesterséges várakozást és a háttérállapotot minden kérés előtt és után. Ismeretlen állapotból nem következik tétlenség.

Verziópáronként azonos profil, seed, esetsorrend és megfigyelési mód kötelező. Ellenőrizd a tényleges időket is. A korábbi méréseket eredeti körülményeikkel őrizd meg. A helyi szimulációk virtuális órával fussanak. Részletek a [QA-útmutatóban](qa/HA_REGRESSION_HU.md#időzítési-profilok).

## Háztartástól független működés

A Nabu Recallnak bármely háztartásban működnie kell. Tilos konkrét személyeket, helyiségeket vagy entitásazonosítókat a működési kódba vagy a futásidejű utasításokba beégetni. A célpontokat az adott rendszer konfigurációjából, a jogosultságokkal szűrt HA-nyilvántartásokból és az aktuális kérés kontextusából határozd meg. A tesztotthon konkrét adatai kizárólag tesztadatként használhatók.

## 5.0 – kötelező szemantikai határ (2026. december 22.)

A Recallhoz érkező teljes eredeti mondatot és az aktív beszélgetési kontextust az eredeti OpenAI Conversation ügynök kapja meg elsőként. Egyedül ez az ügynök választ a strukturált eszközök közül. Külön osztályozó AI-hívás tilos.

Az ügynök előtt tilos Pythonban szándékot vagy memóriaigényt felismerni, kulcsszóval vagy regexszel útvonalat választani, a mondatot darabolni vagy rövidíteni, illetve helyi relevancia alapján bármit kizárni. Ez a naptárra, pontos azonosítókra, preferenciákra, írásra, megerősítésre és vegyes kérésekre is vonatkozik. A konfigurációs, hozzáférési és adatvédelmi feltételek szövegtől függetlenek.

A Python a kiválasztott eszközt ellenőrzi és hajtja végre. Helyi emlékkeresés csak az ügynök által kezdeményezett memóriaeszközben megengedett. A háttértanulás nem lehet előzetes útválasztó. A HA korlátait dokumentálni kell. Az útvonalteszt bizonyítsa a műveletek sorrendjét és az eredeti bemenet azonosságát.

## Hatékony, önálló fejlesztés

- Kommunikálj röviden, és takarékoskodj a kontextussal; a megállapításokhoz szükséges fájlrészleteket olvasd célzottan, ne egész konfigurációkat vagy naplókat.
- Automatizált helyi teszteket önállóan futtass: előbb a hibát reprodukáló és érintett komponens tesztjeit, majd csak konkrét kockázat vagy kiadási kapu esetén bővítsd a futtatást. Teljes regressziós futtatást a Codexben csak külön tulajdonosi jóváhagyással kezdeményezz; a determinisztikus teljes regresszió külön terminálból vagy CI-ben is futtatható. Élő, fizetős AI-kérést csak külön jóváhagyással indíts. Kizárólag dokumentációs változtatásnál a szöveg, hivatkozások és a diff ellenőrzése elegendő; ne indíts felesleges program- vagy AI-teszteket.
- A korábbi hibákat és azok tesztjeit őrizd meg. Javítás előtt azonosítsd a gyökérokot; ugyanazt a hibát új nyelvi kivétellel, elnémított diagnosztikával vagy gyengített teszttel ne hozd vissza.
- Titkot és teljes konfigurációt sem normál, sem hibakimenetben ne jeleníts meg. A tesztadat mesterséges legyen, a kimenetet szűkítsd előre engedélyezett mezőkre.
