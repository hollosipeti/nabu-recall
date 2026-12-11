# Nabu Recall – minőségbiztosítás

## Kötelező kiadási kapu

- Nulla ismert kritikus hiba (adatvesztés, téves írás/törlés, hamis sikerjelzés, titkosítás sérülése).
- A teljes korábbi determinisztikus regressziós készlet és az új reprodukciós tesztek 100%-a sikeres; tesztek gyengítése nem elfogadható.
- SQLCipher és APP konténerellenőrzés kötelező.
- Azonos kiinduló adatokkal, modellbeállításokkal és kérdésekkel összehasonlított funkciónkénti eredmények; a korábbi kiadásnál rosszabb funkcionális eredmény NEM elfogadott; igazolt romlás esetén nincs stabil kiadás.
- A feldolgozási sebesség és teljesítmény csökkenése NEM elfogadott. Válaszidő (medián, p95), tanulási áteresztőképesség, tokenek és API-hívások mérése azonos feltételekkel; igazolt romlás esetén javítás vagy visszavonás. Mérési zajt ismétléssel különíts el.
- Stabil main ág védelme, változtatások külön fejlesztési ágon, verziózva.

## Javasolt AI-minőségi célok

| Terület | Cél |
|---|---:|
| Egyértelmű kérdések, aktuális emlékek | ≥99% |
| Automatikus tanulás, történeti visszakeresés, vegyes kérések | ≥98% |
| Kétértelmű kérések biztonságos értelmezése vagy pontosítása | ≥95% |

A célok nem mért eredmények. A helyes pontosítás vagy biztonságos elutasítás siker, ha a kérés nem végrehajtható egyértelműen. Téves mellékhatás kritikus hiba. A megtanult tervek és szándékok önmagukban nem hibák. Tények, szándékok, történeti állítások és új tények elkülönítése szükséges.

## Mérési protokoll

Külön szimulált AI-val végzett programtesztek és valódi modellel végzett szemantikai tesztek. Mesterséges adatok, elszigetelt tesztnaptár és eszközök; éles háztartási adatok és mellékhatások nélkül. Rögzítendő: commit, modell, beállítások, tesztazonosító, elvárt eredmény, tényleges eredmény, hibasúly, futásszám, idő és tokenhasználat. Funkciónként azonos tesztkészlet, ismétlések, esetszám és bizonytalanság feltüntetése. Kis mintából nem igazolható 99%-os megbízhatóság. A meglévő 380 sikeres automatizált teszt nem egyenértékű 100%-os élő AI-pontossággal.

Első cél: alpha.1 éles célzott regresszió; utána verziózott 300–500 magyar kérésből álló szemantikai készlet fokozatos kiépítése. A teljesítményoptimalizálás csak mérés alapján következik.

## Magyar nyelvi minőségi kapu

A meglévő pontossági célértékek minden releváns magyar kategóriára külön érvényesek. Kötelező a természetes többfordulós beszéd, birtokos ragozás, szórend, visszautalás, tagadás, helyesbítés, időbeliség, bizonytalanság, STT-eltérés, személyek megkülönböztetése és vegyes magyar-angol entitásnév. Azonos jelentésű parafrázis ne legyen automatikusan hibás; téves aktuális állapot, személy vagy mellékhatás viszont hiba. A szintetikus feleletválasztós kontextuspróba nem bizonyítja a valós magyar STT-t vagy tanulást. A qa/hungarian_natural.json első kézzel szerkesztett 20 esete önálló, még nem élőben mért részhalmaz.

## 3.3.0 kiadási bizonyítékok

Alpha.4: 414/414 determinisztikus teszt, Docker-build/import PASS, tulajdonosi élő HA-teszt 29/29 PASS. Észlelt sebességnövekedés, de nincs azonos feltételű páros teljesítménymérés vagy teljes 300–500 esetes élő szemantikai mérés. A tulajdonos a főkiadást kérte; ez nem jelenti e nyitott mérési célok teljesítését. A további kiadásokra a minőségi kapu változatlan.

## 3.4.0 — 2026-12-06 (fő kiadás)

- Az alpha.7 futási logikája változatlan. Közös HTTP session, kötegenkénti zárolás, hibás tanulási válasz újrapróbálása, Fast Path, visszaigazolt történeti memóriaműveletek figyelembevétele.
- Változatlan APP slug, adatbázisséma, titkosítás, Calendar Engine és integrációs domain. Frissítés előtt HA-mentés szükséges.
- Alpha.7 CI 432/432, Docker/import PASS (47632942535), célzott élő teszt 7/7 PASS. Alpha.6 teljes teszt 29/32 PASS. Teljes alpha.7 regresszió és kontrollált páros mérés még nyitott; tulajdonosi jóváhagyással kiadott változat.
- Visszaállítás: stable-3.3.0-before-3.4.0 és frissítés előtti HA APP-mentés. A fejlesztői csatorna alpha-3.3.0-3 változatlan.


## 4.0.0 kiadási ellenőrzés

Az alpha.32 CI (48337997660) sikeres. Az élő Waze telefonos próba az alpha.28-on igazolt, nem a teljes 4.0 regresszió. A 4.0.0 csomag CI 48341944200 sikeres, 677/677 Python teszt, JavaScript és Docker/import PASS. A tulajdonos visszaigazolta a mobilos és tabletes Lovelace-működést és jóváhagyta a főkiadást. A teljes élő regresszió és páros teljesítménymérés továbbra sincs dokumentálva. A végleges kiadási csomag és a még ellenőrizendő pontok: [RELEASE_4_HU.md](RELEASE_4_HU.md). A korábbi minőségi kapuk változatlanok.

## 4.0.1 javító kiadás

Az éles R01 10/10 PASS, R02 6/8 PASS, 2 PARTIAL. A 4.0.1-alpha.1 CI 48356120117 PASS. A tulajdonos az éles rendszeren történő további tesztet kérte. A listázás és bemondás célzott élő ellenőrzése, valamint a hangos nyugtázás hibadiagnosztikája még nyitott. Nem igazolt teljes élő regresszió vagy páros teljesítményjavulás.

## 4.0.2

4.0.1 célzott R02 újrateszt 5/5 PASS. R03.1 természetes érkezési kérés felismerési hibájának célzott javítása; teljes élő R03/R04 és páros teljesítménymérés még nincs igazolva. Ne jelöld ezeket PASS-nak.

## 4.0.3

R03 éles 4.0.2: 5/6 PASS, a nyelvi megjelenítés PARTIAL. Kétcsatornás kézbesítés igazolt az adott próbában. 4.0.3 célzott kommunikációs regresszió részletes igazolása nyitott. R04 tulajdonosi élő teszt 6/6 PASS: aktív lista, Agenda, kézbesítés, lezárt lista, Agenda frissítés, megőrzési beállítás. A tényleges 14 napos törlés, további Agenda-határesetek és teljes élő regresszió nincs igazolva.

R05 tulajdonosi élő teszt: 7/7 PASS, teljes normál hangos halasztási és nyugtázási ciklus. R04+R05 13/13 PASS változatlan 4.0.3 futási kód mellett. Timeout, ismeretlen válasz, halasztási korlátok, restart és teljes regresszió külön ellenőrizendők.

R06 tulajdonosi élő teszt: 8/8 PASS, függő emlékeztető és tartós emlék megmarad Core restart után, eredeti időpont és egyszeri időben történő kézbesítés megőrzött. R04–R06 21/21 PASS változatlan 4.0.3 futási kód mellett. APP-kiesés, in-flight megszakítás, lejárat, mentésből visszaállítás és a teljes regresszió külön nyitott.

## 4.0.4 — R07 javítás

4.0.3 R04–R06 21/21 PASS. R07 kezdeti próba blokkolt: helyszín nélküli létrehozás és kapcsolt naptárfeloldás. A javítás célzott naptári és proaktív regressziós eseteket ad; az új éles R07, tényleges HA szolgáltatás/provider kompatibilitás és kontrollált páros mérés még nincs igazolva.

4.0.4 kiadási CI 48750767931 (commit fbc4939c8ac60b93c3cf2e7f76678b28ecb7604a): 703/703 Python, JS, HAOS Docker és ADDON_IMPORT_OK, sikeres. Stabil main közzétéve. Élő R07 még nem igazolt.

2026-12-11: R07 4.0.4 élő javítási újrateszt tulajdonosi PASS. A teljes naptári utazási határeset-készlet és tételes kézbesítési igazolás továbbra sem lezárt.

R08 4.0.4 tulajdonosi élő teszt: 5/5 PASS, explicit telefon-only felülbírálja a kombinált alapbeállítást. S-07 távollét és foglalt/offline végpont továbbra is nyitott. R04–R06 és R08 összesen 26/26 tételes PASS két futási verzión; R07 külön tulajdonosi PASS, tételes jegyzőkönyv nélkül.

R09 4.0.4 blokkolt: szóhatár miatt téves naptári írás, valamint home origin alapértelmezés a távol lévő címzett dinamikus helyzete helyett. Kód alapján reprodukálható routing/tervezési hiányosság; konkrét Waze hívás nem igazolt. Javítási terv és célzott regresszió szükséges; programkód még változatlan.

## 4.0.5 — R09 javítási jelölt

A 4.0.4 R09 routing- és dinamikus origin-hibájára regressziós esetek készültek. Címzetthez kötött origin, újraolvasott pozíció, hibás/stale GPS, explicit fix override, téves naptári írás tiltása, Waze-előbecslés és irreális érkezés. A hat órán belüli út előzetes Waze-hívása szándékos funkcionális többlet; páros végponti latency mérés és tényleges HA GPS/voice ellenőrzés még nyitott.

4.0.5 kiadási CI 48755900904, commit bddd179e6edac01cc7ac86a1dc4c423fb17ab215: 713/713 Python, JS, HAOS Docker és ADDON_IMPORT_OK, sikeres. Main közzétéve. Élő R09, tényleges GPS-frissesség és páros válaszidőmérés nyitott.

4.0.5 R09 javaslati szakasz: tulajdonosi sikeres visszajelzés, helyes routing, dinamikus kiindulópont közlése, 157 perc Waze-becslés és irreális határidő figyelmeztetés, külön jóváhagyás. Nem történt jóváhagyás; mentés és kézbesítés nem tesztelt. Tényleges Waze-hívás origin és naptári readback külön igazolandó. Nem teljes R09 PASS.

4.0.5 R10 tulajdonosi élő teszt: 8/8 PASS, otthoni dinamikus origin, Waze-előbecslés, irreális határidő, mentés, telefon és elsődleges hang, duplikációmentesség, előzmény. Nem teljes regresszió; R09 távolléti kézbesítés, fix origin és GPS-határesetek nyitottak.

4.0.5 — R11 javaslati szakasz sikeres a bemásolt válasz alapján: explicit fix origin, Waze 119 perc, irreális határidő és külön jóváhagyás. Tényleges origin service trace nem igazolt; célhelynév stilisztikai ismétlése nyitott. Mentés/kézbesítés nem cél, elutasítás visszajelzése még nincs.

4.0.5 R13: 5/5 tulajdonosi PASS: mentés, telefonos kézbesítés, offline elsődleges végpont mellett nincs másodlagos bemondás, nincs ismétlés, nincs hamis hangos kézbesítési siker. Foglalt végpont és távollét külön nyitott. R12 éles próba halasztva. Nincs futási kódváltozás.

4.0.5 R14: 6/6 tulajdonosi PASS: sikeres mentés és telefon, foglalt elsődleges végpont bemondását nem szakítja meg, nincs másodlagos fallback, nincs későbbi ismétlés, helyes előzmény. Távolléti kézbesítés külön nyitott. R08/R10/R13/R14 összesen 24/24 tételes PASS, nem teljes S-07 lezárás. Nincs futási kódváltozás.

4.0.5 R15: 7/7 tulajdonosi PASS: ideiglenesen tiltott hangos időszakban mentés, telefon, nincs bemondás egyik asszisztensen sem; normál Assist és natív időzítő működik, APP előzmény helyes. Valódi éjszakai határidők, DST és független natív tűzjelzés külön nyitott. R08/R10/R13/R14/R15 összesen 31/31 tételes PASS; nem teljes S-07/S-08 lezárás. Nincs futási kódváltozás.

4.0.5 R16 blokkolt: Blokkolt a javaslati szakaszban: egyértelmű „öt perc múlva” kérésre az upstream operation=clarify, missing=time hívást adott, a ReminderTool ezt ellenőrzés nélkül elfogadta. Helyi idő szerepel a tool promptban; GetDateTime nem része az izolált eszközkörnek. Nem történt mentés; stale konfiguráció jóváhagyása nem tesztelt. Javítási terv egyeztetendő; a meglévő R15 7/7 PASS változatlan.

4.0.5 R16 újrateszt: 6/6 tulajdonosi PASS: javaslat, konfigurációmentés, stale jóváhagyás elutasítása, nincs új feladat vagy kézbesítés, eredeti konfiguráció visszaállítható. A korábbi intermittáló relatív időfeloldási hiba továbbra is nyitott. Nincs futási kódváltozás; R16 teljesítése nem igazolja a relatív időfeloldás javítását.

## 4.0.6 — relatív idő és Waze-kommunikáció jelölt

A R16 intermittáló time-clarify reprodukciójára célzott regressziós eset; UTC időszámítás DST átlépéskor, magyar szavak és számok, többértelmű határesetek, modellidő felülbírálásának megakadályozása, arrival_at és at elkülönítése, draft megőrzése, kommunikációs címke- és dátumteszt. Éles R17 és páros válaszidő/token mérés nyitott. Nem módosítjuk a kézbesítési policy-t vagy az APP tárolást.

4.0.6 kiadási CI 48765067757, commit d0535c3050f30b61a3a921c1f90e57cbaf89ac66: 725/725 Python, JS, HAOS Docker és ADDON_IMPORT_OK PASS. Az első jelölt CI-ben egy AST tesztbefoglalóból hiányzó import miatt egy hiba volt; javítva, teljes CI újrafuttatva. Main közzétéve. R17 élő próba, természetes nyelvi határesetek és páros válaszidőmérés nyitott.

## 4.0.7 jelölt

Tartalmi regressziók: warning-first, alapértelmezett technikai részletek kihagyása, explicit eltérések és tényleges route-adatok megőrzése, közeli és távoli út, másnapi érkezés, külön jóváhagyás. Dockerfile multi-arch base:3.22, build.yaml nincs; CI natív amd64/aarch64 build, szerverimport és architektúra ellenőrzés. Élő R17, Supervisor update és páros latency mérés nyitott. Forrás: https://github.com/home-assistant/docker-base (támogatott Alpine verziók, többarchitektúrás image-ek).

4.0.7 kiadási CI 48772254925, commit 250f3b649d06b8c4439a592ba42177bb86d3885c: 730/730 Python, Lovelace JS PASS; amd64 job 149939109075 és aarch64 job 149939108763: natív build, ADDON_IMPORT_OK és architektúra-ellenőrzés PASS. Első CI 48772014637 egy szöveges teszt régi legkorábban elvárásán bukott; az új legkorábbi érkezés szöveghez igazítva, warning-first állítás hozzáadva, teljes újrafuttatás sikeres. Main közzétéve; éles Supervisor upgrade, R17, meglévő éles DB megnyitása és páros latency mérés nyitott.

4.0.7 R17 tulajdonosi élő eredmény: 8/9 tervezett pontból 8 PASS, 0 FAIL, R17.6 másfél óra nem tesztelt. APP frissítés és build.yaml warning megszűnése, emlékek/feladatok megmaradása, öt perc/negyedóra/fél óra, warning-first rövid utazási javaslat, explicit origin, másnapi út: tulajdonosi PASS. Kézbesítési szöveg és teljesítmény külön nyitott. Az automatizált CI 730/730 változatlan; R17.6 automatizált eset nem helyettesíti az élő próbát. Nem igazolja a teljes páros latency/token mérést vagy a távoli kézbesítést.

4.0.7 R18: 6/6 tulajdonosi PASS: tömör jóváhagyási javaslat, telefonos értesítés, konyhai hangasszisztens, nem tartható határidő figyelmeztetése a kézbesítés elején, természetes rövid szöveg, helyes előzmény és nincs duplikáció. R17.6 jóváhagyott másfél órás feladat kézbesítése függőben; R09 távolléti kézbesítés és páros teljesítménymérés nyitott. R17–R18 együtt 14 PASS, 1 függőben, 0 FAIL. Nincs futási kódváltozás.

4.0.7 R19: 6 PASS, 0 FAIL, 1 nem tesztelt (R19.2). Tulajdonosi PASS: címzett, jóváhagyás/mentés, telefonos kézbesítés távol levő címzettnek, egyik otthoni hangasszisztens sem szól, helyes telefonos előzmény, nincs duplikáció. R09 távolléti kézbesítés lezárható; GPS origin és Waze-menetidő ellenőrzése külön nyitott. R17.6 kézbesítése továbbra is függőben. R17–R19: 20 PASS, 2 nyitott, 0 FAIL. Nincs futási kódváltozás; CI 730/730 a kiadási kódra. A távolléti kézbesítés nem igazolja az origin pontosságát.
