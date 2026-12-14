# Nabu Recall — fejlesztési történet, döntések és tanulságok

Ez a projekt történeti emlékezete, nem telepítési útmutató és nem az aktuális feladatlista. A jelenlegi célok: [ROADMAP.md](ROADMAP.md). A teljes, változatlan eredeti feljegyzések és a régi fejlesztési ágak: [archívum](docs/ARCHIVE.md). A 2026. december 14-i konszolidáció a korábbi teljes dokumentumokat rögzített Git-commitban őrzi, nem törli a történelmet.

## Mérföldkövek

| Időszak / kiadás | Eredmény és döntés |
| --- | --- |
| 0.2–1.x (2026-11-19-től) | 45 napos napló, tartós memória, explicit egyedi mentés/javítás/törlés, többfordulós kontextus, SQLCipher, helyi kulcs, biztonságos migráció, HTTP bridge, jelszavas Ingress UI. Később audit, memóriaminőség, zajszűrés, karbantartás és skálázási teszt. |
| 2.0.0–2.0.6 | Közös APP/integráció főverzió; saját memória- és naptárpromptok a repóban, általános Instructions a HA-ban. Aktuális tény elsőbbsége, kézi naplótörlés védelme, adat- és konfigurációmegőrzés. A régi naptárszkriptek és promptmásolatok kivezetve. |
| 3.0–3.2 | Közös Calendar Engine, több naptár, friss lekérdezés, Google API opcionális kibővítés, módosítás/törlés/sorozatok, visszaellenőrzés, ETag és bizonytalan műveletek kezelése. |
| 3.3.0 (12-05) | Aktuális/történeti kontextus elkülönítése, forrásproveniencia, kontextusmaszk, közvetlen recall válaszok. 414/414 CI, 29/29 alpha + 23/23 stabil célzott élő PASS. |
| 3.4.0 (12-06) | Közös HTTP session, kötegenkénti zárolás, hibás tanulási válasz újrapróbálása, Fast Path, aktuális műveleti bizonyíték. Alpha.7 CI 432/432, élő 7/7; korábbi alpha.6 29/32. A teljes kontrollált páros mérés nyitott. |
| 4.0.0 (12-09) | Explicit proaktív feladatnyilvántartás, Person–Notify, HA natív esemény, Waze, hangablak, interaktív nyugtázás/halasztás, APP beállítás és feladatkezelés, retention és Lovelace Agenda. Alpha.32 után 677/677 Python és két platform CI, mobil/tablet tulajdonosi PASS. |
| 4.0.1–4.0.3 | Aktív/lezárt emlékeztetők listázása, ask_question diagnosztika, természetes érkezési kérés, rövidebb magyar Waze jóváhagyás és közlés. Az eredeti intermittáló ask_question hiba gyökéroka nem bizonyított. |
| 4.0.4–4.0.7 | Naptári helyszín, kapcsolt utazás, explicit vagy aktuális címzettpozíció, nincs téves home fallback, relatív időfeloldás, warning-first szöveg, többarchitektúrás HA base image. 4.0.7 CI 730/730. |
| 4.0.8 (12-13) | Explicit unknown kontextus védelme, Agenda és telepítő javítás. Hybrid nélkül, 738/738 CI, tulajdonosi kiadási döntés a nyitott páros/élő kapu ismeretében. |
| 4.1.0-alpha.5–.7 | Performance & Diagnostics: korlátos RAM minták, APP idők, útvonalak/tokenek, kompakt oldal, egykattintásos TXT export. Alpha.5 745/745, alpha.7 748/748 CI. |
| 4.1.0-alpha.8–.10 (12-14) | Explicit friss naptári/szenzor briefing, alapértelmezett naptár, R30 H01–H07: memóriaütközés, routing, természetes igen, feladatlista, kettős kézbesítés, revíziós élő visszavonás. Alpha.10 tesztcsatorna commit 3f68634, CI 49292045475 PASS. |
| 4.1.0 (12-14) | H08–H10 javítás, teljes README/config dokumentáció, 779/779 Python + JS + amd64/aarch64 CI [49307441443](https://github.com/hollosipeti/nabu-recall/actions/runs/49307441443). Main stabil, rollback stable-4.0.8-before-4.1.0. Kiadási commit cf44412155f112812bceb4451b638d5c7bffff1b. Éles R32 még nyitott. |

## Élő tesztek és hibák — miért fejlesztettünk?

| Tesztsor | Rögzített eredmény / tanulság |
| --- | --- |
| R01–R02 | R01 10/10 PASS; R02 6/8 PASS, 2 PARTIAL; listázás és hangos párbeszéd problémái. 4.0.1 célzott újrateszt 5/5 PASS. |
| R03–R06 | R03 5/6, 1 PARTIAL (helynév/ismétlés), két csatorna működött. R04–R06 6/6 + 7/7 + 8/8 PASS: Agenda, nyugtázás/halasztás, újraindítás és megőrzés. |
| R07–R12 | Helyszínmező hiánya és hibás naptárfeloldás; javított folyamat tulajdonosi PASS, minden ritka eset nem igazolt. R08 5/5 explicit phone-only. R09 téves origin/naptárírás; R10 8/8, irreális határidő és kettős kézbesítés. R11 fix origin javaslat PASS; R12 GPS határeset elhalasztva. |
| R13–R20 | R13 5/5 offline, R14 6/6 foglalt elsődleges, R15 7/7 tiltott időszak, R16 6/6 stale config; R17 8 PASS, 1 kézbesítés függőben; R18 6/6; R19 6 PASS, 1 kezdetben nem tesztelt; R20 kapcsolt eseményváltozás felismerése, törlés/egyéb határeset nyitott. |
| R21, R23–R26 | Naptári briefing téves natív útvonal javítva; Hybrid R23/R24 nem teljesítette a kaput (lent). R26 alpha.5 9/9 funkcionális PASS, diagnosztika megjelenítés hosszú, ezért kompakt nézet és export. |
| R30 / R31 | A nagy regresszióban memóriaütközés, naptári törlés, címzett, lista, kézbesítés és visszavonás hibái (H01–H07). R31 tulajdonosi 15/15 PASS. R30.05 nappali/távolléti csatornák 5/5, R30.06 funkcionális 4/4, R30.07 4/5, R30.08 Spotify 5/5, R30.09 restart/fail-open 10/10 PASS. Éjszakai próba külön nyitott. |
| R32 | A kiadás előtti automatikus ellenőrzés sikeres, a H08–H10 utolsó kódváltozásainak éles ellenőrzése nem dokumentált. |

Az élő eredmények tulajdonosi visszajelzések és átadott naplók; nem független statisztikai mérések és nem bizonyítanak minden ritka határesetet. Részletes trace-, verzió-, commit- és CI-hivatkozások az eredeti [roadmapban](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/ROADMAP.md), [élő jegyzőkönyvben](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/LIVE_TEST_HU.md), [minőségi kapu történetében](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/QUALITY_GATE_HU.md) és [fejlesztői átadásokban](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/AGENTS.md).

### R30 hibajegyek H01–H10

| ID | Hiba | Döntés / eredmény |
| --- | --- | --- |
| H01–H02 | Új ellentmondó tartós emlék duplikálódott, régi hely elsőbbséget kapott. | Szemantikai azonosság és aktuális változó tulajdonság felülírása, időrendi értékelés; R31 PASS. |
| H03 | Naptári eseménysorozat törlését teljes memóriatörlésnek tekintette. | Útvonal és birtokos alak javítása; memória tömeges törlésének tiltása megmarad; R31 PASS. |
| H04 | Egyetlen címzett felkínálásánál az „igen” ismételt kérdést okozott. | Igen/nem megerősítés természetes kérdéssel; több címzettnél nincs találgatás; R31 PASS. |
| H05 | Emlékeztetők listája téves naptári hívásokra futott. | Olvasási feladatútvonal; R31 PASS. |
| H06 | Normál/dinamikus emlékeztetők alapból csak telefonra mentek. | Telefon + otthon elsődleges műhold, csendes időablak, explicit phone-only; R31/R30.05 PASS az ellenőrzött esetekre. |
| H07 | Függő élő feladat nem volt hanggal visszavonható. | Egyértelmű feladat, külön jóváhagyás, task/config revízió; R31 PASS. |
| H08 | APP kombinált módnál csak hangos bemondást jelzett. | Admin vetület és UI címke javítva. |
| H09 | Dinamikus jelentés gépies, ismétlődő, túl sok tizedesjegy. | Rövid friss jelentés, természetes megnevezés, hőmérséklet egy tizedes; nincs új delivery AI-hívás. |
| H10 | Indulási emlékeztetők és elírt lista naptári útra kerültek. | Utazási típus szerinti olvasási szűrés, korlátozott edit distance; első teszt FAIL az elírásra, javított CI PASS. |

H08–H10 automatikus teszt PASS, R32 éles nyitott. A memóriai javítások nem általános tévedhetetlenségi garanciák.

## Kudarcok, mért kísérletek és elvetett irányok

A cél nem önmagában több funkció, hanem jobb válaszidő és pontosság. Az alábbi negatív eredmények éppen olyan fontosak, mint a sikerek.

### Hybrid keresés (4.1.0-alpha.1–.4)
A 4.0.7-alapú kísérlet a keresési/selector útvonal javítását célozta. R23 és R24 mind a hét fizetős Hybrid kérésnél Legacy fallback, R24 mind 7 uncertain_selection; 14 helyett 21 memória-API-hívás. Egy negatív unknown próba helyes, de nem igazolt általános minőség- vagy sebességjavulás. **FAIL, nem került main-be.** A célzott 4.0.8 unknown-védelem külön, egyszerűsített változtatás. A teljes kísérleti ág: [dev-4.1.0-hybrid-search](https://github.com/hollosipeti/nabu-recall/tree/7a2a067d61f423d10a2e9bca82f80f9fb29f573e).

### Performance & Diagnostics (P01, P-01–P-03)
P01 4.0.7: 61 recall_total; search_terms medián 2241,327 ms, p95 3870,440 ms; selector medián 1038,290 ms, p95 1509,002 ms; recall_total medián 3212,810 ms, p95 4736,607 ms. Összegzett APP idő 67,69% keresőkifejezés, 31,52% selector. Hat Core Assist minta medián 5925,228 ms. Nem páros mérés, nincs teljes STT/TTS, nincs kérésenkénti korreláció. R26: 7 recall, 4 search_terms és 4 selector; 7525 recall token, plusz 958 learn token. P-01–03 sikeres process-local diagnosztika és kompakt export, nem runtime gyorsítás.

### Keresőkifejezés és rangsorolás (P-04–P-07)
A részletes eredeti mérések, fixture-ek, regressziók és tesztkód: [kísérleti ROADMAP](https://github.com/hollosipeti/nabu-recall/blob/271e797c6607431960906c97bcf5a92da9d41414/ROADMAP.md). Külön QA ág, a kísérletek nem módosították a main futási kódját.

| Kísérlet | Mért eredmény | Döntés |
| --- | --- | --- |
| P-04 | 72/72 válasz, 18 eset × 2 ismétlés × default/none. Search medián 2355,584→1516,055 ms (−35,64%), token −39,90%; két páros evidence regresszió. | FAIL_OR_INCOMPLETE; puszta effort-csökkentés nem kiadható. Utólagos szótokenizálási replay nem független validáció. |
| P-05 | 120 API-válasz, 30 pár: retrieval medián −26,71%, p95 −21,85%, selector PASS 27/30→30/30, de token +39,64%, stressz két evidence loss. | FAIL_OR_INCOMPLETE; token/megőrzési kapu nem teljesült. |
| P-06 | 15 offline eset két méreten: adaptív shortlist 15/15, kisebb jelöltmennyiség nagyobb korpuszon; top-4 és top-8 veszít tényeket. Utólagos replay ígéretes, kisebb korpusznál a payload nőhet. | Csak hipotézis, nem élő selector/HA bizonyíték. |
| P-07 | 12 független eset × 4 korpuszméret, P06 floor8 18 baseline-hoz képest elveszett szükséges rekord összesen; minden pruning variáns FAIL. | Elvetve, nincs újabb top-K/threshold tuning és fizetős selector-teszt a már offline megbukott jelöltre. |

A keresőkifejezés-előállítás azonosított költsége továbbra is fejlesztési lehetőség, de csak a meglévő Store/selector védelmével és független új A/B kapuval. Nem általános gyorsulási vagy pontossági ígéret.

## Hermes Agentból megvizsgált irányok

H-01 eseményvezérelt proaktivitás: explicit HA feladat és első kontextuális briefing megvalósítva. H-02 célzott natív HA entitásfelderítés: megvalósítva (read-only, maximum 20 találat, 4 keresés/kör, újraellenőrzött exposure). H-03 megszakítható pontosítás, H-04 izolált feladateszközök: megvalósítva. H-05 általános eszközazonosítás, H-06 általános esemény–memória–naptár–élő kontextus, H-07 helyi/FTS5 minták és prompt-injection audit: csak vizsgálandó, egyeztetendő irányok.

A több eltérő napirendű családtag miatt automatikusan tanult személyprofil/rutin és scene-tanulás nem cél. Böngészőautomatizálás, multi-agent runtime, automatikus scriptgenerálás, új scheduler, folyamatos AI-polling és minden esemény/naptár figyelése elvetve. A HA natív vezérlés, automatizáció, Timer és tűzjelzés megmarad. A jövőbeli konkrét use case-ek és 4.2 verziószám nem jóváhagyott ígéret.

## Megőrzött források

- [Korai 0.2–1.x történet](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/HISTORY.md)
- [Teljes verziónkénti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md)
- [Eredeti proaktív műszaki terv és alpha döntések](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/proactive-design.md)
- [Régi teljes fejlesztési ütemterv](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/ROADMAP.md)
- [Összes archív forrás és ág](docs/ARCHIVE.md)

Új lezárt munkánál itt legyen a dátum, verzió, commit, mérés/teszt, döntés és tanulság. A nyitott cél csak a ROADMAP-ban marad.
