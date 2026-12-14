# Nabu Recall – aktuális fejlesztési ütemterv

**2026. december 14. | Main: 4.1.0 (APP + integráció).** Kiadási CI: [49307441443](https://github.com/hollosipeti/nabu-recall/actions/runs/49307441443), 779/779 Python, Lovelace JavaScript, natív amd64 és arm64 APP build/import PASS. Éles 4.1.0 R32 még nincs igazolva. Az állandó tesztcsatorna alpha-3.3.0-3, utolsó publikált jelölt 4.1.0-alpha.10.

## Aktív fejlesztési szakasz — STABILIZÁLÁS / MAGYAR NYELV

A tulajdonos 2026. december 14-i döntése: **nincs új funkció, amíg a meglévő rendszer stabil, hibamentes és gördülékeny magyar működése nincs megfelelően igazolva.** A távlati F-01–F-06 ötletek felfüggesztve, nem törölve. A prioritás a valódi magyar mondatokkal végzett átfogó regresszió, helyes szándékfelismerés, hiányos és hibás kérések kezelése, többfordulós párbeszéd, a tényleges műveletek ellenőrzése és a meglévő sebesség megőrzése.

### H11 — nyitott, reprodukált útvonalhiba

2026-12-14 16:10 helyi idő, 4.1.0, élő HA Assist trace: „Szólj apának 5 perc múlva, hogy kezdjen el dolgozni.” A Nabu Recall wrapper helyett az upstream `intent__schedule_command` tool 5 perces natív ütemezést hozott létre (success); a tulajdonos szerint a kérés végrehajtódott, de nem lett Recall feladatbejegyzés és nem volt Recall jóváhagyás. A `proactive_intent.py` jelenlegi szólj-útvonala nem ismeri fel ezt a relatív időalakot. Nem STT- vagy konfigurációs hiba. Nem elég egy új kulcsszó vagy egyetlen mondat javítása: a felelősségi határ és a természetes magyar változatok együttes vizsgálata szükséges.

Elvárt: személynek szóló jövőbeli jelzés a Recall registry-be kerül, jóváhagyással, címzett- és kézbesítési policy-val. Natív időzített lámpavezérlés és timer változatlan. Hiányos/hibás kérésnél nincs automatikus natív schedule fallback; pontosítás vagy biztonságos elutasítás. A H11 kódjavítás és a reprodukciós, negatív, többfordulós tesztek még nyitottak.

### H11 — 2026-12-14 első stabilizálási kör, fejlesztési ág

- Fejlesztési ág: `dev-4.1.1-hu-stability`, 4.1.0 main változatlan. Kiadás és tesztcsatorna-publikálás még nincs.
- Kézzel szerkesztett 79 magyar útvonalteszt: eredeti állapot 45 PASS / 34 FAIL ([CI #1475](https://github.com/hollosipeti/nabu-recall/actions/runs/49331953537)); első javítás 79/79 PASS ([CI #1476](https://github.com/hollosipeti/nabu-recall/actions/runs/49332231775)). Második 54, előre rögzített, új mondat 37 PASS / 17 FAIL ([CI #1477](https://github.com/hollosipeti/nabu-recall/actions/runs/49332657588)); javítás után 133/133 útvonaleset PASS ([CI #1478](https://github.com/hollosipeti/nabu-recall/actions/runs/49332849792)).
- A wrapper izolált reminder útvonalát és a relatív időt is célzottan vizsgáltuk, beleértve a timer-, utazási, azonnali információkérési, jelentésbeli és negatív/decimális időhatárokat. Reprodukció: 12 további subtest FAIL ([CI #1479](https://github.com/hollosipeti/nabu-recall/actions/runs/49333236127)). Futási commit `5cf511f6c800755a803c0698eb78740ef9f13e94`, [CI #1480](https://github.com/hollosipeti/nabu-recall/actions/runs/49333340973): 787/787 Python, 133/133 útvonaleset, JS és mindkét HAOS build/import PASS. A két új korpusz: qa/hungarian_reminder_routing.json, qa/hungarian_reminder_holdout.json. Meglévő 779 teszt megmaradt.
- A helyi, korlátozott magyar nyelvtani útvonal a fő kérés és időfeltétel szerkezetét vizsgálja; nem teljes magyar szemantikai osztályozó. A két korpusz a további fejlesztés során regressziós készlet, nem független végső holdout. Nem új funkció, nincs új AI-hívás. A teljesítménybeli változás még nincs mérve.
- **H11 nem zárható le élőként.** A hiányos/hibás kérés megfelelő modellezett és tényleges tool-paraméteres kezelése, valódi modell, éles HA/Assist és kézbesítés, valamint az összes többi funkció magyar nyelvi regressziója nyitott. Negatív/törtszám részleges helyi időfeloldása már tiltott, ez nem bizonyít teljes hibás dátumkezelést. Tovább vizsgálandó a természetes, összetett vagy kétértelmű kérés, idézett szöveg és a fix időpont kontra explicit Waze szándék, mielőtt kiadási jelölt készül. A fejlesztési ágon a verzió nem publikált runtime kiadás; a következő telepíthető jelölt külön verzióemelést kap.

### H11 — második stabilizálási kör: hiányos és érvénytelen feladatkérések

- [CI #1482](https://github.com/hollosipeti/nabu-recall/actions/runs/49335493150): az új eszközszintű reprodukciók 2 FAIL + 2 ERROR; hiányzó trigger/üzenet kezelése, már feloldott címzett elvesztése. A meglévő érvénytelen ISO-időpont és feloldott címzett cseréjének tiltása PASS.
- [CI #1483](https://github.com/hollosipeti/nabu-recall/actions/runs/49335759989): 792/792 PASS. A hiányos create a meglévő pontosítási folyamatban kérdez vissza; érvényes trigger/címzett megőrzése; explicit clarify esetén ismert konfigurált címzett megőrzése. Hiányos és ellentmondásos paramétereket nem szabad összemosni. A névfeloldás konfigurált HA személyhez kötött, nem beszélőazonosítás és nem teljes szemantikai bizonyíték.
- [CI #1484](https://github.com/hollosipeti/nabu-recall/actions/runs/49336049519): lehetetlen nyers dátumból a modell érvényes, de helyettesítő javaslatot készíthetett. A reprodukció első változatában a megmaradt proposal a későbbi subtesteket is befolyásolta. Tesztizoláció javítva, új [CI #1485](https://github.com/hollosipeti/nabu-recall/actions/runs/49336364800): 9 önálló ERROR, mindegyiknél elmaradt a szükséges pontosítás.
- [CI #1486](https://github.com/hollosipeti/nabu-recall/actions/runs/49336498692): 795/795 PASS. Szűk determinisztikus guard a tényleges ütemezési részben előforduló lehetetlen explicit hónap/nap, óra:perc, nem pozitív relatív időtartam esetére; nem hallgatólagos javítás, hanem magyar pontosítás. A wrapper csak az aktuális időfeltételt vagy annak javító válaszát adja a guardnak, a korábbi elutasított dátum nem ragad be. A relatív válasz trigger-pontosítás esetén is a beérkezés idejéhez kötődik.
- [CI #1487](https://github.com/hollosipeti/nabu-recall/actions/runs/49336868497): új, természetes ellenpéldákon 4 FAIL: dátum/-i jelző, időjelölés/-s, 1,0 pozitív és -1,5 negatív időtartam elkülönítése. [CI #1488](https://github.com/hollosipeti/nabu-recall/actions/runs/49336963920): 796/796 PASS a javítás után.
- [CI #1489](https://github.com/hollosipeti/nabu-recall/actions/runs/49337244428), runtime/test commit `73a09150353e9d5c818088a137ea4c06c6ab290e`: **797/797 Python PASS, 133/133 korábbi magyar route subcase PASS, JavaScript és amd64/aarch64 build/import PASS**. A tényleges _process_reminder és ReminderTool szimulált HA-környezetben, két többfordulós esetben: hiányzó trigger vagy február 30., majd „Öt perc múlva”; a címzett megmarad, az időpont a válasz fogadásához kötött, a modell másik ISO-időpontja nem írhatja felül, külön jóváhagyásig nincs registry create, commit után egyetlen írás. A korábbi tesztek megmaradtak.
- **Korlátok:** ez determinisztikus és stubolt modellhívásos vizsgálat, nem valódi OpenAI/HA/STT/TTS vagy eszközkézbesítési mérés. A guard a biztosan felismerhető szerkezetekre korlátozott, nem általános nyelvi dátumparser. További független esetek szükségesek: összetett/kétértelmű/alternatív időpontok, szövegbe ágyazott utazási érkezési dátum, helyesbítés a már előkészített jóváhagyásnál, általános nyelvi jelentés és címzettföldelés. A mostani javítás nem bizonyít teljes magyar szemantikai hibamentességet. Teljesítménymérés és élő modell/HA elfogadás továbbra is nyitott. Main 4.1.0 és HA tesztcsatorna nem módosult; nincs új funkció, nincs kiadási jelölt.
- Következő stabilizálási vizsgálat: többfordulós javítás/tagadás/megszakítás és a valódi modellteszt előfeltételei, majd naptár, memória és natív műveletek elkülönítése természetes, független mondatokkal.

### H11 — harmadik stabilizálási kör: magyar jóváhagyás, visszavonás, helyesbítés

- [CI #1491](https://github.com/hollosipeti/nabu-recall/actions/runs/49338455512): 800 Python teszt, 33 sikertelen ellenőrzés (32 külön magyar válaszhelyzet és egy összesített mock-ellenőrzés). A korábbi szűk igen/nem készlet elutasította a természetes igenlést és nem ismerte fel a megszakítást; az értelmezetlen helyesbítés után a régi javaslat jóváhagyható maradt.
- A meglévő jóváhagyás kizárólag teljes, feltétel nélküli magyar választ fogad el; a kérdő vagy feltételes igen nem mentés. A megszakítás a függő kérést zárja le, nem töröl már tárolt feladatot; a visszavonási javaslat elutasítása nem állítja, hogy a meglévő feladat törlődött. Egyértelmű bizonytalanságnál a változatlan javaslat maradhat; az egyéb nem feloldható vagy vegyes válasz érvényteleníti, a session marker megakadályozza, hogy a következő puszta igen a natív ütemezőhöz kerüljön. Hiányzó idő/üzenet/entitás kérdésére adott puszta igen nem adat, a pontosító kérdés megmarad.
- Az egyértelmű relatív időpont-helyesbítés csak jóváhagyásra váró normál time feladatnál használja a meglévő relatív időfeloldót és a prepare validációt; a korábbi címzett, üzenet, trigger egyéb mezői és csatorna megmaradnak. Új javaslat és külön megerősítés szükséges. A tiltakozást, kétértelmű időt, más típusú feladatot vagy megváltozott config revíziót nem alakítjuk automatikusan át. Nincs új AI-hívás, nincs új feladattípus.
- [CI #1492](https://github.com/hollosipeti/nabu-recall/actions/runs/49338932240), futási és tesztcommit `a20197f11db6a0fcfc19972af20c72b7ba1eeeea`: teljes Python/JS és amd64/aarch64 build/import PASS. A teszt a valódi is_confirmation, Drafts, prepare/commit és a wrapper forrásából izolált vezérlés alapján vizsgálja a természetes válaszokat, a helyesbített időt, a megőrzött adatokat, a régi proposal tiltását és az egyszeri végrehajtást.
- **Korlátok:** ez determinisztikus, stubolt HA/LLM ellenőrzés; nem élő magyar beszédfelismerési vagy modellteszt. A relatív helyesbítés határolt, nem általános módosítási mechanizmus: pl. „inkább holnap”, címzett-, csatorna- vagy üzenetcsere esetén a régi proposal nem menthető, de a módosított kérés megismétlésére még szükség van. A teljes természetes nyelvi párbeszéd, az abszolút/alternatív/ellentmondásos időpont, a naptár–memória–natív útvonalak és az élő HA/model/latency teszt továbbra is nyitott. Main 4.1.0 változatlan, nincs telepíthető új jelölt.

### Negyedik stabilizálási kör — memória, naptár, proaktív feladat és natív HA elhatárolása

- `qa/hungarian_domain_routing.json`: 71 kézzel megfogalmazott magyar eset, ebből 11 add, 7 update, 7 delete, 14 calendar, 8 reminder, 21 normal, 3 blocked. A két korábbi reminder corpus 133 esetével együtt 204 korpuszbejegyzés. A [CI #1494](https://github.com/hollosipeti/nabu-recall/actions/runs/49340357645) az eredeti kódon 27 subtest FAIL-t talált. Egy subtest első hibás állítása megszakítja az adott esetet, ezért 27 nem az összes lehetséges eltérés száma.
- Az idézetben/függő beszédben előforduló műveleti ige, a tagadás és a puszta kérdés nem jogosít szinkron memóriaműveletre. A mentés elsődleges igéje nem változhat törléssé az elmentendő szövegben található ige miatt. A megnevezett emlékeztetőről szóló emlék nem azonos a függő feladattal. A naptári esemény idézett címe nem változtatja meg a művelet célját. Natív timer, fényerő, hangerő és célhőmérséklet kifejezett vezérlése nem memória-módosítás. A korábbi tömeges törlés tiltása megmaradt.
- A két külön települő komponensben a `calendar_action` és `memory_command_kind` azonos döntési logikáját AST-paritás teszt őrzi. A szinkron HA és APP döntés egyezését a magyar korpusz is vizsgálja; nem új intelligencia vagy külső függőség, nincs új AI-hívás.
- [CI #1495](https://github.com/hollosipeti/nabu-recall/actions/runs/49340783832): a javítás után 1 nyelvi FAIL (fényerejét birtokos ragozás) és 50 NameError az AST-izolált régi wrapper fixture hiányzó segédfüggvénye miatt. A nyelvi határ javítva, a tesztfixture a tényleges új függvényt futtatja, nem mockkal helyettesíti. [CI #1496](https://github.com/hollosipeti/nabu-recall/actions/runs/49341117644): 808/808 Python PASS, 71/71 új és 133/133 korábbi korpuszeset PASS, JS + két HAOS build/import PASS.
- [CI #1497](https://github.com/hollosipeti/nabu-recall/actions/runs/49341468838), futási/tesztcommit `6d0a64452c0a5da7e2db97bbfd777cfcdb29fe74`: **812/812 Python PASS, 204/204 magyar korpuszeset PASS, JS + amd64/aarch64 build/import PASS.** Négy új wrapper/végpont teszt a tényleges HA async_process és APP manage függvénnyel, szimulált HA, store és AI környezetben: tiltott esetben nincs bridge.manage, illetve közvetlen APP-hívásnál nincs modellezés, keresés vagy írás; mentési kérésre visszaadott törlési műveletet a valódi validate_batch elutasítja; jogosított egyedi törlésnél egyetlen ellenőrzött írás. A korábbi 779 teszt megmaradt.
- **Korlátok:** ez a szinkron műveletválasztás és a modellezett végpont ellenőrzése, nem élő OpenAI, HA-szolgáltatás, automatikus tanulás vagy teljes magyar jelentésértés bizonyítéka. A lokális nyelvtani határ nem általános szemantikai osztályozó, az ismeretlen, összetett és fordított szórendű esetekhez további független teszt kell; a normál útvonal nem bizonyítja önmagában a natív végrehajtást. Nyitott: tagadott/idézett kérések automatikus tanulásának ellenőrzése, naptár dátum- és műveleti validációja, teljes emlékmódosítás és aktuális/történeti visszakeresés, többfordulós helyesbítés, majd valódi modellel izolált és élő HA teszt, összehasonlított teljesítmény. Main és HA tesztcsatorna változatlan. Új funkció nincs.

### Stabilizálási sorrend

1. H11 reprodukció, teljes routing-audit és széles magyar nyelvi korpusz első, természetes mondatokból álló szelete; meglévő útvonalak és negatív példák.
2. Fokozatosan az összes meglévő terület: memória, naptár, proaktív feladat, Waze, dinamikus briefing, HA/Timer/Spotify együttműködés. Hiányos, hibás, félbehagyott és helyesbítő kérés külön vizsgálandó.
3. Determinisztikus tesztek és független, valódi modellel futtatott izolált párbeszédek; tool/route/paraméter/állapot és mellékhatás ellenőrzése. Korábbi Q-01 cél: 300–500 természetes magyar eset, nem mesterséges sablonokból felfújt darabszám. A nem futtatott élő próba nem PASS.
4. Teljes regresszió, páros teljesítményellenőrzés, összevont célzott HA-próba; stabil kiadás és funkcióstop feloldása csak tulajdonosi jóváhagyással.

## Küldetés és mérhető cél

A meglévő magyar HA Assist kiegészítése gyors, megbízható és természetes nyelvű kettős memóriával, ellenőrzött naptárműveletekkel és opcionális eseményvezérelt proaktivitással. A HA marad a vezérlés gazdája. Az AI értelmez, a Python ellenőriz és végrehajt. Csak mért haszonnal járó fejlesztés; funkcionális regresszió, igazolt lassulás és kritikus hiba nem elfogadott. A szabályok részletesen: [AGENTS.md](AGENTS.md), [minőségi kapu](docs/QUALITY_GATE_HU.md).

## Jelenlegi működés

| Terület | Állapot |
| --- | --- |
| MEM-01–03 | 45 napos napló, tartós memória, titkosítás, javítás/törlés, kontextusvédelem, Fast Path, közös HTTP kapcsolat, karbantartás. R31 H01/H02 PASS. |
| CAL-01, HA-01 | Calendar Engine, több naptár, opcionális Google Calendar sorozatkezelés; natív eszközvezérlés, timer, vegyes kérések és külső Spotify útvonal megmaradnak. |
| PRO-01–05 | Explicit idő-/állapotvezérelt feladat, Person–Notify célpontok, elsődleges műhold, jóváhagyás, nyugtázás és halasztás; Waze, fix vagy aktuális indulási hely. |
| PRO-06–10 | Kapcsolt naptári utazás, jelenlét- és időablakfüggő kézbesítés, APP konfiguráció/feladatkezelés/előzmény, Lovelace Agenda, tömör magyar szöveg. |
| P-01–03 | APP diagnosztikai időadat, hívásszám, token, útvonal, kompakt UI és TXT export. Process-local, restartkor nullázódik; nem teljes Assist-latency. |
| F-01/F-06 első szelet | Friss naptári és/vagy numerikus szenzoros briefing, csak explicit idő-/állapottrigger, jóváhagyott forrás, nincs új AI-hívás kézbesítéskor. |

A használati útmutató a [README](README.md), a kiadási bizonyíték és áttérés a [4.1.0 útmutató](docs/RELEASE_41_HU.md). A történeti eredmények és sikertelen kísérletek: [HISTORY](HISTORY.md), [archívum](docs/ARCHIVE.md).

## Elsőbbségi feladatok — nincs automatikus új fejlesztési kör

| ID | Nyitott feladat / elfogadási feltétel |
| --- | --- |
| R32 / H08–H10 | Éles main 4.1.0: kombinált APP címke, természetes friss briefing, utazási lista és elírástűrés. Automatikus PASS, élő visszajelzés nincs. Meglévő éles emlék, normál HA/Timer/Calendar/Spotify smoke test. |
| S-01 / S-02 | Ritka magyar Waze helynév/egyedi szöveg; Agenda mai/jövő, szűrők, független és kapcsolt elemek, hibák, jogosultság és mobil/tablet határesetek. Alapfolyamatok korábban PASS. |
| S-03 | Retention tényleges automatikus törlése, 0 napos beállítás, régi lezárt rekordok, hibás dátum, aktív feladat védelme; ne módosíts éles órát/DB-t. |
| S-04 | Hangos halasztás, timeout/ismeretlen válasz, 1–120 perc és max. 3 halasztás, utazás nem halasztható. R05 és R30 nyugtázás PASS, ritka ágak külön teszt. |
| S-05 | R30.09 Core restart + APP-kiesés/fail-open 10/10 PASS; félbeszakadt kézbesítés, lejárt feladat, DB+kulcs mentésből helyreállítás külön próba. |
| S-06 / S-07 | Kapcsolt esemény törlés/változás, needs_review és elmaradt elavult küldés, GPS-frissesség/pontosság/koordináta, hosszabb út. Távol lévő címzett, foglalt/offline elsődleges és explicit telefon-only korábbi PASS. R17.6 másfél órás feladat végső kézbesítése nem igazolt. |
| S-08 | Valódi 22:00–08:00 határ (07:59/08:00/21:59/22:00), DST, natív Assist/Timer és független natív tűzjelzés biztonságos szimulációja. R15 ideiglenesen tiltott időablak PASS, éjszakai R30 elhalasztva. |
| S-09 / S-10 | Revízió-, scope-, engedély- és konfigurációvédelem megőrzése; régi source_turn proveniencia kérdés csak reprodukció esetén. |
| S-11 | Valódi használatból származó hibák célzott javítása, nem újabb nagy refaktor. |

## Minőség és teljesítmény — Q-01–Q-05

- Q-01: 300–500 verziózott természetes magyar kérés; többfordulós, ragozott, szabad szórendű, ellipszises, tagadott, helyesbítő, időbeli, ékezet/STT és magyar–angol aliasos változatok. A QA harness 90 sablonvariációja és a 20 kézi példa nem teljes élő mérés.
- Q-02: izolált end-to-end harness tanulásra, visszakeresésre, módosításra, naptárra, HA-útvonalra; mesterséges adatok, explicit fizetős opt-in, költségkeret.
- Q-03: azonos korpusz/modellek/beállítások, ismétlések, medián/p95 végponti válaszidő, tanulási áteresztőképesség, tokenek/API-hívások/költség, CPU/RAM. Legalább 20 ismétlés kategóriánként ajánlott. APP és teljes Assist/STT/TTS elkülönítve. 4.0.8 vs 4.1.0 teljes páros kapu nincs dokumentálva.
- Q-04: célérték, nem mért eredmény: egyértelmű kérdés/aktuális tény ≥99%, tanulás/történet/vegyes ≥98%, kétértelmű helyes értelmezés vagy pontosítás ≥95%. Nulla kritikus hiba és igazolt regresszió; teljes determinisztikus CI PASS.
- Q-05: meglévő diagnosztika továbbhasználata, élő export/NR_PERF/NR_USAGE egyeztetése, upstream token és teljes Assist idő, hosszabb távú aggregálás csak igazolt igényre. Nincs félrevezető kapacitásszázalék.

A meglévő `qa/` és `tests/` továbbépítendő. P01 mérése szerint az APP recall aggregált idejének 67,69%-a search_terms, 31,52%-a selector; nem bizonyít teljes HA bottlenecket. P-04–P-07 eredményei a HISTORY-ban. **Hybrid kereső, szótokenizálással bővített shortlist és adaptív pruning nem jóváhagyott runtime.** Új gyorsítás csak előre rögzített, független minőség-, token- és latency-kapuval, nem vak küszöbhangolással.

## Későbbi lehetőségek — felfüggesztve a stabilizálás végéig, nem elfogadott kiadási ígéret

| ID | Cél és határ |
| --- | --- |
| F-01 | További konkrét esemény–memória–naptár–élő kontextus esetek, helyi relevanciaszűrés és szükség esetén strukturált AI-javaslat, determinisztikus policy. Első briefing kész; általános autonóm döntési réteg nincs. |
| F-02 | Emelet/helyszín alapú hangvégpont-választás csak megbízható kontextusból. Otthoni telefonjelenlét nem bizonyít emeletet. Primary-only szabály megőrzendő. |
| F-03 | Kiválasztott naptári eseményhez előkészület, utazás, releváns emlék. Ne duplikálja a natív reggeli naptári jelentést; automatikus felismerés scope-ja nincs jóváhagyva. |
| F-04 | Kifejezett korábbi teendőből releváns visszakérdezés; nincs önkényes emlékeztető-létrehozás emlékből. |
| F-05 | Általános HA registry-alapú eszközazonosítás csak mért előnnyel; a proaktív célzott, read-only felderítés már kész. Személyre szabott zenei preferenciák explicit emlékből, bizonytalan beszélőazonosság nem jelenlétből. |
| F-06 | Szűk allowlist, debounce/cooldown/TTL, minimális kontextus, költségkeret. Korábbi javasolt, nem mért cél: helyi szűrés p95 ≤100 ms, determinisztikus eseménynél 0 AI, normálnál legfeljebb 1 AI, 100 duplikált eseményből 1 logikai feladat. |

Nyitott tervezési döntések: engedélyezett eseményforrások, kontextus/AI budget, emelet, éjszakai feladat reggeli aktualitása, hosszú utak/Waze kvóta, registry átnevezés, GUI utazásmódosítás és élő hangos szerkesztés. Függő élő feladat külön jóváhagyott visszavonása már kész; más jogot nem szélesítünk hallgatólagosan. Helyi/FTS5 keresési minták és prompt-injection audit vizsgálati irányok, nem vállalt funkciók. H-01–H-07 korábbi architekturális ötletek megfeleltetése: [HISTORY.md](HISTORY.md).

**Nem cél:** autonóm háztartási rutintanulás, harmadik memória, automatikus személyprofil, scene-tanulás, böngészőautomatizálás, többügynökös futtatókörnyezet, automatikus scriptgenerálás, saját cron, minden esemény továbbítása, folyamatos AI-polling vagy felügyelet nélküli eszközvezérlés. A HA natív automatizáció és tűzjelzés független marad.

A teljes korábbi roadmap: [teljes eredeti dokumentum](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/ROADMAP.md). Új fejlesztési beszélgetés elején: AGENTS + ROADMAP + érintett forrás + aktuális main. Lezárt munka a HISTORY-ba, bizonyítékkal.
