## 4.1.1-alpha.3 — szemantikai élő tesztjelölt

- Külön kapcsolható APP és HA szemantikai útválasztás, műveletspecifikus eszközhozzáféréssel.
- Memória, naptár, natív időzítő, emlékeztető, Waze, HA, Spotify, listák és általános kérdések kísérleti útvonalai.
- Munkamenethez kötött memória-pontosítás és naptári rövid jóváhagyás, természetesebb címzettkérdés és nyugtázás.
- Korlát: vegyes műveletek, általános többfordulós folytatás és teljes nyelvi audit még nem kész; élő HA-ellenőrzés szükséges. A stabil main 4.1.0 változatlan.

## 4.1.1-alpha.2 — R33 élő regresszió, natív időzítő

- Az „A próbamérőm helyét javítsd ki, most a kamrában van!” természetes tárgy-elöl szórend mindkét komponensben közvetlen memóriamódosításként kezelhető.
- Az önálló, relatív idejű, címzett és üzenet nélküli jelzés („Szólj öt perc múlva”) és a kifejezett egyszerű visszaszámlálás a natív HA Timer útvonalhoz tartozik, nem Recall feladat. A késleltetett eszközvezérlés és a tartalmi/személyhez kötött emlékeztető külön marad.
- Az önálló Timer útvonal nem végez memória-visszakeresést; a HA Assist turnben csak natív timer intent eszközök érhetők el. Nem használható helyettesítő schedule_command, és korábbi vagy nem igazolt timer-eredményből nem adunk sikeres visszajelzést.
- Böngészős Assist nem támogatja a hangasszisztens timer indítását; [HA dokumentáció](https://www.home-assistant.io/voice_control/builtin_sentences/). A tényleges ESPHome hangasszisztenses teszt még szükséges. A szabály csak felismert önálló timer-kérésre vonatkozik; vegyes mondatok megtartják a normál HA útvonalat.
- R33 élő memóriahelyesbítés FAIL; időzítő 6–8 FAIL szöveges felületen, többi felhasználó által PASS-nak jelzett. Main 4.1.0 és adatstruktúra változatlan. Az eredeti tesztcsatorna helyben frissíthető.

## 4.1.1-alpha.1 — Magyar nyelvi stabilizálás, első élő tesztjelölt

- A tizennégy stabilizálási kör javításai, új felhasználói funkció nélkül. Emlékeztető, natív HA/timer, memória, naptár, jóváhagyási és tanulási útvonalak; magyar időpontok, időtartamok, ismétlések és többfordulós párbeszéd ellenőrzése; tárolási és kézbesítési versenyhelyzetek javítása.
- A jelölt alapja: 851/851 Python, 496/496 fejlesztési korpusz, JS és mindkét HAOS architektúra sikeres ([CI #1542](https://github.com/hollosipeti/nabu-recall/actions/runs/49547826141)). A korábbi rögzített helyi összehasonlítás 61/115 → 114/115, nulla mért romlás; nem élő AI-mérés és nem a mostani teljes commitpár mérése.
- Nem stabil kiadás. A „Mégsem?” ritka határeset nyitott; szemantikai, tényleges HA és teljesítmény-elfogadás szükséges. A meglévő APP slug, adatbázis, kulcs, tárolóformátum és tesztcsatorna változatlan. Nincs új adatbázismigráció.
- Telepítés kizárólag a meglévő teszt APP-ra, azonos verziójú integrációval, saját tesztadatokkal, mentés után. [Teszttelepítés](../docs/TEST_INSTALL_HU.md). Stabil main 4.1.0 változatlan.

## 4.1.0 — Dinamikus tájékoztatás, diagnosztika és regressziós javítások

- Az alpha.5–.10 ellenőrzött fejlesztései: APP teljesítménymérés, tömör nézet és TXT export, friss naptári/szenzoros tájékoztatás idő- és állapotvezérelt emlékeztetőben, aktuális memóriaérték, célzott naptár- és emlékeztető-routing javítások.
- Új normál és tájékoztató feladatoknál telefon + otthon elsődleges hangasszisztens, explicit telefonos kérés és csendes időablak tiszteletben tartásával. Függő élő feladat külön jóváhagyással visszavonható.
- H08: a feladatkezelő helyes kombinált kézbesítési címkéje.
- H09: tömör, élő forrásérték, természetes szenzormegnevezés, hőmérséklet egy tizedesre kerekítve; nincs új AI-hívás kézbesítéskor.
- H10: indulási/utazási emlékeztetők tényleges típus szerinti listázása; korlátozott elírástűrés kizárólag olvasási listakérésben.
- A Hybrid keresési kísérlet nem része a kiadásnak. Az APP slug, titkosított adatbázis, kulcs és HA config entry változatlan. Újratelepítés és adatimport nem szükséges.
- R31 15/15, R30.05–.09 tulajdonosi visszajelzések a ROADMAP-ban; H08–H10 új módosításainak élő ellenőrzése és kontrollált teljesítménymérés még szükséges.

## 4.1.0-alpha.10 — R30 regressziós javítások

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.1.0-alpha.9 — Dinamikus naptári emlékeztetők javítása

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.1.0-alpha.8 — Contextual Intelligence: aktuális tájékoztatás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.1.0-alpha.7 — Egykattintásos teljesítményjelentés

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.1.0-alpha.6 — Kompakt teljesítményoldal

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.1.0-alpha.5 — Performance & Diagnostics (új fejlesztési irány)

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.8 — Megbízhatóság és Agenda felület

- A 4.0.7 keresési architektúrája, adatbázisa, csomagja és normál pozitív találati útvonala megmarad. Egy opcionális unknown_current_fact jelzés az eddigi selector hívásban; csak explicit igaz, üres ID-listák és nem védett aktuális kérés mellett adunk hiányzó bizonyíték kontextust. Ellentmondó vagy hiányzó mező esetén a meglévő útvonal marad. A megerősített módosítások, aktuális preferenciák, tulajdonlás, azonosítók és történeti visszakeresés védelme megmarad.
- A kapcsolódó, de más tulajdonság és a korábbi asszisztens-találgatás nem bizonyíték. Nincs új kötelező API-hívás, helyi modell, Hybrid motor vagy adatbázismigráció. A szemantikai jelzés nem független tényellenőrzés; élő regresszió és teljesítmény-mérés kiadási feltétel.
- Agenda: napcsoport-elválasztó a dátum fölött, az első esemény előtt nincs kettős elválasztó; a napon belüli vonalak változatlanok. CSS contract teszt, vizuális ellenőrzés szükséges.
- Telepítő: 4.x alpha manifest és a 4.0.8 kiadási jelölt explicit --test védelme. Mentés és rollback: stable-4.0.7-before-4.0.8.
- Tulajdonosi stabil kiadási jóváhagyás az élő ellenőrzés előtt; CI 738/738 PASS, élő pontosság/latency nyitott. A 4.1.0-alpha.4 tesztcsatorna változatlan.

## 4.0.7 — Rövid, figyelmeztetés-központú utazási kommunikáció és APP build

- Nem tartható érkezésnél a figyelmeztetés a javaslat és a kézbesítés elején hangzik el. A kért idő, legkorábbi érkezés, tényleges Waze-menetidő, konkrét cél és explicit indulási hely megmarad. Közeli útnál van becslés; későbbi útnál nem állítunk nem ellenőrzött menetidőt vagy garantált érkezést.
- Alapértelmezett készülődési és érkezési tartalék, GPS-mód, kézbesítési csatorna nem része a normál bemondásnak. Explicit csatorna, per-trip tartalék (nulla is), naptári esemény, egyedi üzenet, eltérő dátum és konkrét kiindulópont továbbra is szerepelnek. Külön jóváhagyás és feladatadatok változatlanok.
- APP: elavult build.yaml eltávolítása, közvetlen ghcr.io/home-assistant/base:3.22 FROM. A korábbi Alpine 3.21 már nem támogatott HA alap; 3.22 a legközelebbi támogatott verzió. CI külön natív amd64 és arm64 buildet, architektúra-ellenőrzést és szerverimportot végez. APP slug, adatok és függőségi specifikáció változatlanok.
- Mentőág stable-4.0.6-before-4.0.7. Élő Supervisor-frissítés, R17 relatív idő és rövid utazási szöveg, tényleges válaszidőmérés szükséges.

## 4.0.6 — Relatív időfeloldás és utazási szöveg

- R16 intermittáló hiba: egyértelmű relatív idő (pl. öt perc múlva, negyedóra, fél óra, másfél óra) helyi UTC időszámítással, a kéréshez kötve. A már feloldott időpont pontosításokon át megmarad. Szűk nyelvtani határok: többértelmű, összetett, feltételes, idézett vagy üzenettartalomban álló időt nem írunk felül automatikusan. Utazásnál csak egyértelmű érkezési határidő, nem indulási idő.
- A téves time/arrival_at pontosítás nem generál felhasználói időpont-kérdést. Egyszerű, függetlenül azonosított címzettű kérésnél a meglévő üzenettel azonos tool hívásban készülhet javaslat; egyébként a tool az ismert időponttal kér helyes mezőket. Nincs új kötelező modellhívás vagy külső időszolgáltatás; összetett esetben korrekciós modellforduló lehetséges. Külön jóváhagyás, konfigurációs revízió, engedélyezett címzett és csatornák változatlanok.
- Rövidebb Waze-javaslat: azonos kezdő városnév megismétlésének eltávolítása a felolvasott, két részből álló címkéből; más jelölt vagy eltérő cím nem rejtőzik el. Napi dátum csak ha szükséges, menetidő, kért érkezés, nem tartható határidő, legkorábbi érkezés, tartalék és csatorna megmarad. Éjfél átlépésekor dátum is elhangzik. Eredeti strukturált adatok és egyedi üzenet megmaradnak. Kézbesítési szöveg rövidebb figyelmeztetése.
- APP adatbázis, slug, titkosítás, Lovelace JavaScript, Waze ütemezés és GPS-policy változatlan. Mentőág: stable-4.0.5-before-4.0.6. Éles időfeloldási és kommunikációs újrateszt, páros latency mérés szükséges.

## 4.0.5 — Dinamikus címzettpozíció és Waze-előbecslés

- R09 reprodukció: egybeírt emlékeztető-felszólítás elvesztette a proaktív routingot; független naptárírási guard és a hiányzó szóköz célzott normalizálása. Nem általános helyesírás-javító.
- Új utazási feladat alapértelmezett origin a kiválasztott konfigurált person entitás; explicit fix indulási hely megtartható. Másik személy vagy tetszőleges device_tracker nem választható. A koordinátát a HA helyben olvassa ki minden új Waze-hívásnál; nem kerül a promptba, a feladatba vagy a Recall naplóba. Korábbi feladatok explicit originje változatlan.
- Érvényes koordináta és legfeljebb 60 perces HA jelentési időbélyeg szükséges; ha ismert, a GPS-pontosság legfeljebb 500 méter. Ezek konzervatív kezdeti küszöbök, nem garantált új GPS-fix. Frissen igazolt home állapot koordináta nélkül a konfigurált home zónából oldható fel; távol/unknown esetén nincs home fallback. Közeli kérésnél hiányzó helyadat esetén pontosítás, Waze-kiesésnél nincs mentés. A későbbi ütemezett ellenőrzések újraolvassák az aktuális pozíciót és hibánál nem becsülnek találomra.
- A következő hat órán belüli élő utazási javaslat egyszeri, legfeljebb 20 s Waze-előbecslést kér; nem módosítja a megadott érkezési határidőt, tényleges becsléssel figyelmeztet, ha az azonnali indulás sem elég. Készülődési és érkezési tartalék megmarad, mentéshez külön igen szükséges. Távoli utaknál a szokásos későbbi számítás; nincs új folyamatos polling. A kézbesítés friss becslésből számol.
- R09 éles újrateszt, helyadatforrás-kompatibilitás és páros válaszidőmérés szükséges. APP adatbázis, slug, titkosítás, Lovelace JavaScript, csatornapolicy változatlan. Mentőág: stable-4.0.4-before-4.0.5.

## 4.0.4 — Naptári helyszín és kapcsolt Waze-emlékeztető

- R07 élő próba: a naptáresemény létrehozó tool nem támogatott helyszínt; a kapcsolt utazás feleslegesen konkrét naptárat kért. Az előző teljes kérés újraírása nem oldotta meg. A pontos okot a konkrét tool trace nélkül nem állítjuk minden egyes sikertelen körre.
- Helyszín mező a natív egyszeri, ismétlődő és opt-in Google létrehozási útvonalakon. Natív helyszínes létrehozás után egy olvasási visszaellenőrzés, Google POST/azonos ID readback a helyszínt is ellenőrzi. Bizonytalan írás nincs automatikusan ismételve. A helyszín nélküli kérések útvonala változatlan.
- Alapértelmezett naptár létrehozáskor; másik naptár csak a jelenlegi kérésben megnevezve. Pontos cím/nap szerinti read-only naptári keresés a kapcsolt utazás toolban, egy lekérdezés az engedélyezett és Assist-exposed naptárakra, alapértelmezett előre sorolva, explicit cél szűkít. Duplikáció vagy hiányzó adat esetén nem mentünk találomra; a kiválasztott esemény újraellenőrzése és külön jóváhagyás megmarad. Helyszín hiányában az úti cél pontosítható. Új, explicit naptári létrehozás lezárhat egy korábbi emlékeztető-pontosítást; más műveleti kör és függő jóváhagyás védelme változatlan.
- R04–R06 4.0.3 éles 21/21 PASS. Új R07 és teljes regresszió külön igazolandó. Mentőág: stable-4.0.3-before-4.0.4. Tároló, titkosítás, APP slug, kézbesítési logika és Lovelace JavaScript változatlan.

## 4.0.3 — Rövidebb, magyar utazási kommunikáció

- Jóváhagyáskor egy tényleges feloldott helynév (AI-tól kért tömör magyar megnevezés, szükséges pontosítással), nincs eredeti+feloldott név ismétlés. Alapértelmezett zone.home nem kerül felolvasásra; más indulási hely, időpont, tartalékok, naptári kapcsolat, egyedi üzenet és kézbesítési mód megmarad. A belső alapüzenet nem hangzik el.
- A telefonos és hangos kézbesítés az eredeti kért célnevet használja; a feloldott név, koordináták, forrás, Waze, jóváhagyási kapu és kézbesítési mechanizmus változatlan. Az AI magyar helynév-választása élő próbát igényel, nem garantált fordítás.
- A 4.0.2 éles R03 5/6 PASS, egy PARTIAL az angol helynév miatt. A kétcsatornás jelzés és duplikációmentesség a próbában igazolt. Célzott szövegteszt és R04 nyitott. Visszaállítás: stable-4.0.2-before-4.0.3.

## 4.0.2 — Természetes érkezési kérés

- Az „érjen a pályaudvarra”, „érjek Budapestre”, „érkezzen a munkahelyére” típusú explicit érkezési kérés felismerése célhelyet jelző kifejezéssel. A kétértelmű „érjen rá”, „érjen véget”, „érjen hozzá” nem elegendő utazási szándékhoz; az AI önmagában nem választhat utazási feladatot.
- A helyfeloldás, koordináta- és forrásellenőrzés, Waze, jóváhagyás, kézbesítés és adattárolás változatlan. R03.1 élő hiba reprodukálva a napló és a forrás alapján; célzott regressziós tesztek hozzáadva. Az új élő próbát még el kell végezni.
- A 4.0.1 célzott R02 próba 5/5 PASS, az eredeti nyugtázási hiba oka ismeretlen. Közvetlen főági karbantartás, az állandó tesztcsatorna változatlan. Visszaállítás: stable-4.0.1-before-4.0.2.

## 4.0.1 — R02 javító kiadás

- A 4.0.1-alpha.1 futási logikája változatlan; verzió, csomagstátusz, dokumentáció és rollback aktualizálva. Az alpha.1 CI 48356120117 PASS.
- Az explicit aktív/lezárt/összes emlékeztető listázás a megfelelő proaktív eszközt használja, éles feladatokat is olvas; az éles hangos írás/törlés továbbra sem engedélyezett. A közös hangasszisztens nem hitelesíti a személyt.
- Pontosított szemantikai bemondási utasítás és biztonságos szolgáltatás-/kivétel-diagnosztika. A hangos nyugtázási hiba még nem reprodukált és nem igazoltan javított. A két közvetlen natív HA próba PASS.
- A tulajdonos kérésére az éles rendszerben folytatódik a célzott teszt, nem szükséges teszt APP-ra váltás. A tárolási séma, emlékeztető-ütemezés és kézbesítési időkorlátok változatlanok. Mentés és rollback: stable-4.0.0-before-4.0.1.

## 4.0.1-alpha.1 — R02 listázás és hangos nyugtázás diagnosztika

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0 — Proactive Intelligence és Lovelace Agenda

- Az alpha.32 futási logikája változatlan. Idő- és állapotvezérelt emlékeztetők, külön jóváhagyás, Waze-alapú dinamikus indulás, konfigurált címzettek, telefonos és jelenlétfüggő hangos kézbesítés, interaktív nyugtázás és halasztás.
- APP proaktív konfiguráció és feladatkezelés; aktív/előzmények nézet, 14 napos konfigurálható megőrzés, részletes szolgáltatáshívási eredmények. Reszponzív, csak olvasható, adminisztrátori Lovelace Agenda naptárakkal, címzett- és időszakszűréssel.
- Változatlan APP slug, SQLCipher-adatbázis, kulcs, 45 napos forgó napló és integrációs domain. A proaktív tároló külön, config entry szerint; a teszt és stabil APP adatai nem egyesülnek. Alapból kikapcsolt proaktív működés és kézbesítés. Mentés szükséges.
- Alpha.32 CI 48337997660 és a 4.0.0 csomag CI 48341944200 sikeres (677/677 Python teszt, JavaScript, Docker/import). A 2026.12.09-i alpha.28 élő Waze telefonos jelzés igazolt (34 perc, 11:36:07). A tulajdonos a mobilos és tabletes Lovelace-próbát visszaigazolta és jóváhagyta a főkiadást. A teljes élő regresszió, külön Waze+hang próba és páros teljesítménymérés továbbra sincs dokumentálva. Kiadási állapot és visszaállítás: docs/RELEASE_4_HU.md.

## 4.0.0-alpha.32 — Kompakt mobil/tablet Lovelace Agenda

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.31 — Nabu Recall Agenda Lovelace-kártya

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.30 — Aktív emlékeztetők és automatikus előzménykarbantartás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.29 — Telefonos és jelenlétfüggő utazási jelzés

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.28 — Dinamikus utazási helyfeloldás és pontosítás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.27 — Interaktív kézbesítési mód és természetes jóváhagyás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.26 — APP feladatkezelő kapcsoló és gyors visszaigazolás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.25 — Egységes címzettfeloldás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.24 — Eseményvezérelt emlékeztetők és párbeszédváltás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.23 — Proaktív pontosítás elkülönítése

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.22 — Elkülönített teszttelepítés

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.21 — Stabilizálás II.

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.20 — Stabilizálás I.

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.19 — APP feladatkezelő

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.18 — Nyugtázás és halasztás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.17 — Hangutasításos utazási feladatok

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.16 — Jóváhagyott hangutasításos emlékeztető

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.15 — Központi APP beállításszerkesztő

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 4.0.0-alpha.14 — Proactive Intelligence állapotoldal

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.4.0 — 2026-12-06 (fő kiadás)

- Az alpha.7 futási logikája változatlan. Közös HTTP session, kötegenkénti zárolás, hibás tanulási válasz újrapróbálása, Fast Path, visszaigazolt történeti memóriaműveletek figyelembevétele.
- Változatlan APP slug, adatbázisséma, titkosítás, Calendar Engine és integrációs domain. Frissítés előtt HA-mentés szükséges.
- Alpha.7 CI 432/432, Docker/import PASS (47632942535), célzott élő teszt 7/7 PASS. Alpha.6 teljes teszt 29/32 PASS. Teljes alpha.7 regresszió és kontrollált páros mérés még nyitott; tulajdonosi jóváhagyással kiadott változat.
- Visszaállítás: stable-3.3.0-before-3.4.0 és frissítés előtti HA APP-mentés. A fejlesztői csatorna alpha-3.3.0-3 változatlan.

## 3.4.0-alpha.7 — visszakeresési műveleti bizonyíték

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.4.0-alpha.6 — szűk élő HA Fast Path

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.4.0-alpha.5 — magyar kérdőszavak és időablak

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.4.0-alpha.4 — egyszerűsített tanulási hibakezelés

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.4.0-alpha.3 — kötegenkénti zárolás

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.4.0-alpha.2 — közös HTTP kapcsolat

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.4.0-alpha.1 — mérési referencia

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.3.0 — 2026-12-05 (fő kiadás, APP és HA-integráció)

- A tesztelt alpha.4 futási logikája változatlan, mindkét komponens 3.3.0; stabil APP stage, eredeti repository-identitás.
- Aktív HA-kontextus célzott ideiglenes maszkolása igazolt elavult értékekhez; szemantikai javaslatok a meglévő retrieval-hívásból, rövid aktív előzményekkel. Történeti válaszok elkülönítése aktuális tulajdonlási kérdéseknél.
- Tanulási forrásazonosítás, aktuális tulajdonlási védelem, naptár/memória útvonal és relatív dátumjavítás. A 3.2.0 naptárfunkciói megmaradnak.
- Egyenkénti hangos tartósemlék-törlés, változatlan titkosított adatbázis, kulcs, slug és integrációs domain. Külön teszt APP megőrizhető.
- Alpha.4: 414/414 automatizált teszt, Docker/import PASS; 29/29 tulajdonosi élő HA-teszt, észlelt gyorsulás. Objektív páros teljesítmény- és nagy mintás szemantikai mérés nincs; tulajdonosi jóváhagyással kiadott változat.
- README, APP DOCS, prompttérkép, QA és fejlesztői átadás aktualizálva.

## 3.3.0-alpha.4 — 2026-12-05 (kísérleti jelölt)

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.3.0-alpha.3 — 2026-12-05 (HA tesztjelölt)

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.3.0-alpha.2 — 2026-12-05 (fejlesztői kiadás)

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.3.0-alpha.1 — 2026-12-05 (HA-integráció és APP)

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.2.0 — 2026-12-02 (hivatalos HA-integráció; APP 3.0.1)

- A 3.0.0 ALFA óta végzett fejlesztések összefoglaló fő kiadása, az élesben ellenőrzött alpha.2 futási kódjával.
- Közös CalendarEngine, friss közvetlen napirendi lekérdezések, automatikus naptárválasztás, opcionális Google API és ismétlődő sorozatok kezelése.
- Írási zárolás, hatókör- és jogosultságellenőrzés, sorozattörlési megerősítés, ETag és bizonytalan sorozatkettéválasztás utáni visszaolvasás.
- Az APP 3.0.1, adatbázis, kettős memória és HA OpenAI Instructions változatlan. A dokumentáció aktualizálva.
- Éles alpha.2 ellenőrzés: 8/8 célzott sorozatkezelési teszt; az általános 41-es tesztsorozatból a felhasználó egy téves AI-területazonosítást jelzett. A teljes SQLCipher-regresszió külön ellenőrzendő. Nem minden Google-eseménytípus és RRULE támogatott.

## 3.2.0-alpha.2 — kísérleti HA-integráció

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.2.0-alpha.1 — kísérleti HA-integráció

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.1.0-beta.9 — HA-integráció

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.1.0-beta.8 — HA-integráció

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.1.0-beta.7 — HA-integráció

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.1.0-beta.6 — HA-integráció

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.1.0-beta.5 — HA-integráció, fejlesztési ág

A részletes fejlesztési változások, mérési eredmények és korlátok: [eredeti változásnapló](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/nabu_recall/CHANGELOG.md). Az aktuális stabil funkciókat a főkiadás jegyzetei írják le.

## 3.0.1

Közvetlen, friss lekérdezés többhetes időszakokra és további természetes napirendi kérdésekre. Egyértelmű heti STT-hibák kezelése kizárólag naptári összefüggésben. Pontosabb saját naptáreszköz-utasítások, beszélgetésre korlátozott natív naptáreszköz-szűrés és friss lekérdezés ellenőrzése egyértelmű naptárkérdéseknél. A naptári írás, törlés és a memóriatárolás változatlan. Éles ellenőrzés szükséges.

## 3.0.0

Rövidebb, elkülönített naptárutasítások és teljes megjelenítési időtartam. Natív naptárképességek szerinti egyedi eseménymódosítás és törlés, friss azonosító-feloldással. Közvetlen, friss, AI nélküli naptárolvasás egyértelmű időszakos napirendi kérdésekhez. Fejlesztési ág, éles ellenőrzés szükséges.

## 2.0.6

Szemantikus naptárjelöltek, alapértelmezett naptár nélküli olvasás, szűk élő napirend gyorsút és munkamenetenkénti APP tokenstatisztika. A memória teljes visszakeresési útja bizonytalan kérdéseknél megmarad. Egyértelmű világítási parancsok kihagyása, kis emléktárnál egyetlen tanulási hívás, szűk helyi preferencia-gyorsút és tömörített AI-adatmezők.

## 2.0.5 — HA-integráció (APP változatlanul 2.0.4)

Több naptár automatikus felismerése, közös időrendi lekérdezése és célzott írása. A meglévő alapértelmezett naptár és időkezelés megmarad.

## 2.0.4 — célzott hibajavítás

Befoglaló naptári zárónap, összetett kérdések köztes szövegének szűrése, hiányzó új érték bekérése és kontextusfüggő mentés javítása. Éles ellenőrzés szükséges.

## 2.0.3 — fejlesztési tesztverzió

Memóriamentés és módosítás, többes mentés tranzakcióban, ismételt mentés, kontextus, összetett kérdések és naptári határnapok javítása. Éles HA-ellenőrzés szükséges.

# Nabu Recall — kiadási napló

## 2.0.2 — 2026-11-25 (HA-integráció; APP 2.0.1)

Éles használatban ellenőrzött naptárjavítás: jövő hét, tetszőleges dátumtartomány, havi lekérdezés, név szerinti eseménykeresés, egész napos, többnapos és éjfélen átnyúló események, magyar dátumok és percpontosságú időkezelés. A 35 magyar nyelvű éles teszt és a 4 végső rendszerellenőrzés a felhasználói visszajelzés szerint sikeres. Az APP 2.0.1 és a forgó memória törlése változatlan; a naptári módosítás és törlés továbbra sem támogatott. A GitHub `main` ága a tesztelt integrációfájlokat tartalmazza.

## 2.0.1 — 2026-11-24 (HAOS alkalmazás; HA-integráció továbbra is 2.0.0)

- **Kézi, visszavonhatatlan beszélgetéstörlés:** Web UI → Memóriakezelés → Forgó memória – végleges törlés. Pipa minden teljes kérdés–válasz párhoz, keresés, magyar időzónás dátumszűrés, lapozás, az aktuális oldalon törölhető sorok kézi kijelölése.
- A kijelölés után a teljes szövegű előnézet külön megerősítést és jelölőnégyzetet igényel, majd a törlés egyetlen SQLCipher-tranzakcióban történik. Egy művelet legfeljebb 40 sort töröl, 10 perc után lejár.
- A feldolgozatlan vagy bármely aktív tartós emlékhez `source_turn` kapcsolattal kötött naplósorok védettek. Az adatbázis minden sort újraellenőriz, így változás vagy védett rekord esetén semmit nem töröl.
- **Nem archiválás:** a törölt sor nem kerül a `journal_archive` táblába, nem állítható vissza a Nabu Recall UI-ján. SQLite `secure_delete` és WAL-checkpoint alkalmazva. Korábbi rendszermentés külön tartalmazhatja az adatokat.
- A meglévő 45 napos lejárat, automatikus tanulás, tartós emlékek, memóriaoptimalizálás és annak visszavonása, naptár, HA eszközvezérlés, a 2.0.0 HA-integráció és az AI-utasítások változatlanok.
- Új adatbázis-/UI-regressziók: jogosultság, CSRF, XSS, kézi megerősítés, törlési versenyhelyzet, véglegesség, referencia-védelem és 426 soros lapozás.


## 2.0.0 — 2026-11-24 (HAOS alkalmazás és HA-integráció)

**Főverzió, meglévő telepítésre frissíthető.** Az alkalmazás és az integráció ugyanazt a 2.0.0 verziót kapta.

- **Megőrzött működés:** azonos `nabu_recall` alkalmazás és HA-integráció; ugyanaz a SQLCipher titkosított `/data/recall.sqlite3` és `/data/recall.key`, adatbázis-migráció nélkül. A 45 napos forgó napló és a tartós emlékek nem törlődnek vagy konvertálódnak.
- **Aktív AI-utasítások kizárólag a repóból:** `custom_components/nabu_recall/repo_instructions.py` (beszélgető AI), `custom_components/nabu_recall/llm.py` (naptáreszközök), `nabu_recall/ai.py` (memóriatanulás, keresés, explicit memória-módosítások). A felhasználói HA OpenAI Conversation Instructions szöveget a telepítő nem módosítja. Pontos lista: [`NABU_RECALL_PROMPT.md`](../NABU_RECALL_PROMPT.md).
- **Aktuális emlékek:** a tartós memóriában megerősített aktuális preferencia elsőbbséget élvez a régi beszélgetési állítással szemben; a korábbi naplórészletek időbélyeggel továbbra is visszakereshetők.
- **Kezelés:** explicit emlékmentés, módosítás, célzott törlés, Web UI diagnosztika/karbantartás megmaradt. A memóriafeldolgozó kiszűri az információhiányos és puszta kérdésből született hamis tényeket.
- **Naptár:** a kiválasztott naptár friss lekérdezése, konkrét nap és hétvége kezelése, eseménylétrehozás változatlan. Nem támogatott: naptáresemény törlése vagy módosítása.
- **HA eszközvezérlés:** továbbra is a meglévő upstream OpenAI Conversation-ön és Assist LLM API-n keresztül; a felhasználó saját stílus- és eszközutasításai megmaradnak.
- **Takarítás:** a két régi naptár-YAML és hozzájuk tartozó szkripttesztek, korábbi fejlesztési állapotú dokumentumok, valamint a másolható, elavult HA promptminta eltávolítva. A Git-előzmény megőrzi őket.
- **Telepítő:** kizárólag a `main` kiadási ágat és az ellenőrzött `stable-2026-11-24-before-v2` visszaállítási ágat fogadja.
- **Tesztkapu:** teljes Python/HTTP/HA-wrapper regresszió, shell-szintaxis, a tényleges Docker-image és szerverimport ellenőrzése; a HAOS éles Assist-viselkedését telepítés után külön kell ellenőrizni.

A kiadás előtti pontos állapot: `stable-2026-11-24-before-v2`. A Git történetében megmaradnak a régi részletes kiadási jegyzetek és az eltávolított fájlok.

## Korábbi kiadások

Az 1.1.9 / 1.0.11 és korábbi verziók részletes dokumentációja a Git korábbi commitjaiban, valamint a [fejlesztési történetben](../HISTORY.md) található. A stabil kiadások részletes jegyzetei megmaradnak; az alpha/beta részletek a változatlan, commitra rögzített archívumban érhetők el.
