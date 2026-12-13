# Nabu Recall – központi fejlesztési ütemterv

**Állapotfelvétel: 2026. december 11. | Stabil kiadás: 4.0.7 (APP + HA integration); 730/730 Python, natív amd64 és arm64 APP CI PASS; R17–R19: 20 PASS, 0 FAIL, 2 nyitott; R09 távolléti kézbesítés PASS.**
Ez a dokumentum a jelenlegi fejlesztési célok, döntések, tesztbizonyítékok és nyitott feladatok központi nyilvántartása. Nem új funkciólista vagy kiadási ígéret. A korábbi műszaki tervek történeti források; eltérés esetén az újabb igazolt kód és teszteredmény az irányadó.

## 1. Küldetés és kötelező alapelvek

A Home Assistant meglévő magyar hangasszisztensének bővítése tartós és történeti memóriával, ellenőrzött naptárműveletekkel, opcionális proaktív intelligenciával. A HA marad a vezérlés és automatizáció gazdája. A Recall gyors, egyszerű, megbízható és rugalmas legyen; ne a kivételszabályok vagy a konkrét tesztmondatok számát növeljük.

- Két komponens: HA custom integration és APP. Az eredeti OpenAI Conversation és natív Assist/Timer/eszközvezérlés megmarad. Fail-open a normál Assist útvonalon, ahol az upstream elérhető; fail-closed bizonytalan proaktív műveleteknél.
- Általános viselkedés, természetes magyar TTS, háztartási és HA-vezérlési utasítások a HA OpenAI Instructions mezőben; Nabu-specifikus memória-, naptár- és proaktív technikai szabályok a repóban. Nincs duplikált általános prompt. Angol HA entitás- és területnevek maradhatnak.
- Az AI jelentést értelmez; a program validál, végrehajt és tényleges tool-eredmény alapján igazol. Nincs kitalált aktuális tény, menetidő, mentés, naptári művelet vagy kézbesítési siker. Egyetlen lámpa kérése nem területnyi vezérlés.
- 45 napos forgó, kereshető napló és tartós emlékek. Tény, szándék, terv, történeti állítás és aktuális állapot különüljön el; a törölt vagy felülírt aktuális tény ne térjen vissza a régi naplóból.
- SQLCipher memóriaadatbázis; adatbázis és kulcs együtt mentendő; hibás kulcsnál nincs újrainicializálás. Banki adat és hitelesítési titok nem tárolható. Közös hangasszisztens nem hitelesíti a személyt. A HA-oldali proaktív tároló nem titkosított memóriavault; érzékeny szöveg ne kerüljön oda.
- Minden funkcionális változtatás verziózott, reprodukciós teszttel, changeloggal, CI-vel és rollbackkel. Korábbi működés vagy mért teljesítmény romlása nem elfogadott. Nem lazítunk tesztet a kód kedvéért. Éles adat módosítása csak engedéllyel.
- Stabil main és állandó tesztcsatorna: alpha-3.3.0-3, külön APP-adatbázis, kulcs, konfiguráció. Egy HA Core-ban egy integrációverzió. Új tesztkiadás nem igényel új APP-ot. Az éles 4.0.x célzott javítások a tulajdonos kérésére a main ágra kerültek sikeres jelölt-CI után; ez nem általános felhatalmazás minden jövőbeli éles fejlesztésre.
- Tömör magyar kommunikáció, ismétlések és szükségtelen technikai részletek nélkül; az ellenőrizhető részletek az APP-ban. Jóváhagyáskor a tényleges jelöltet kell azonosítani, nem szabad eltakarni egy eltérő találatot. Tesztkézbesítéseket lehetőség szerint 1–5 percen belül esedékesre tervezzünk.

## 2. Megvalósított képességek és bizonyítékok

Jelölés: **KÉSZ** = implementált, nem jelent minden élő esetre garanciát; **TESZTELENDŐ** = implementált, hiányos élő igazolás; **NYITOTT** = konkrét vizsgálat vagy munka; **JAVASLAT** = még nem végleges fejlesztési döntés; **NEM CÉL** = elvetett vagy kifejezetten scope-on kívüli.

| ID | Terület | Állapot / megjegyzés |
|---|---|---|
| MEM-01 | Kettős memória, automatikus tanulás, recall, explicit javítás/törlés, aktuális tények védelme, zajszűrés | KÉSZ; 3.x és R01 célzott regressziók igazolják |
| MEM-02 | SQLCipher, jelszóval védett APP UI, memória- és tárhelykezelés, 45 napos karbantartás, kiválasztott naplótörlés | KÉSZ; mentés-visszaállítás külön élő ellenőrzés |
| MEM-03 | Közös HTTP session, Fast Path, kötegenkénti zárolás, hibás tanulási válasz újrapróbálása | KÉSZ a 3.4.0-ban; objektív páros teljesítménymérés hiányzik |
| CAL-01 | Saját Calendar Engine: friss lekérdezés, létrehozás, módosítás, törlés, visszaellenőrzés, opcionális Google Calendar API meglévő OAuth alapján | KÉSZ; sorozatkezelés biztonsági korlátokkal; egyedi kivételek/following tesztje megőrzendő |
| HA-01 | Natív vezérlés, időzítő, vegyes memória/HA/naptár kérések, HA prompt elkülönítése | KÉSZ; R01 PASS |
| PRO-01 | Explicit idő- és állapotvezérelt emlékeztető, HA natív feliratkozások, külön per-entry feladattároló | KÉSZ; nem általános eseményfigyelő |
| PRO-02 | Konfigurálható Person–Notify célpontok, rendezett hangvégpontok, elsődleges műhold, egyedi engedélyek, dry-run, külön megerősítés | KÉSZ; nincs új személyprofil-adatbázis |
| PRO-03 | Telefon, otthoni jelenlét szerinti hang, 08:00–22:00 konfigurálható időablak, foglaltság- és képességellenőrzés | KÉSZ; határhelyzetek TESZTELENDŐ |
| PRO-04 | Natív ask_question, feladathoz kötött nyugtázás és halasztás (1–120 perc, maximum 3; utazás nem halasztható) | Nyugtázás és halasztás R05 7/7 PASS; timeout/ismeretlen válasz és korlátok külön ellenőrizendők |
| PRO-05 | Waze dinamikus útvonal, helyfeloldás forrással/koordinátával, érkezési határidő, készülődés és tartalék | KÉSZ; normál érkezési ragozás javítva 4.0.2 |
| PRO-06 | Explicit naptári eseményhez kapcsolt utazás; eseményváltozásnál újraellenőrzés, eltérésnél needs_review | TESZTELENDŐ élőben; nem automatikus összes naptár pásztázása |
| PRO-07 | Telefon + elsődleges otthoni hang együtt; explicit telefon-only felülbírál; sikertelen/uncertain hívás nem automatikusan ismételt | R03 kombinált próba PASS; R08 explicit telefon-only 5/5 PASS; R10 otthoni kombinált kézbesítés 8/8 PASS; R13 offline elsődleges végpont 5/5 PASS; R14 foglalt végpont 6/6 PASS; távolléti kézbesítés R19 PASS | 
| PRO-08 | APP konfiguráció és feladatkezelés, aktív/lezárt/összes lista, kézbesítési napló, 14 nap alapértelmezett history retention | KÉSZ; retention 0/7/14/30/45/90 nap, 0 kikapcsolt törlés; aktív feladat nem törlődik; 500 rekord limit |
| PRO-09 | Admin-only, read-only reszponzív Lovelace Agenda: naptár + emlékeztetők, szűrés, külön mai/jövőbeli elemek | Mobil/tablet korábbi tulajdonosi PASS; 4.0.3 R04 alapfolyamat 6/6 PASS; összetett nézetek és határesetek külön ellenőrizendők |
| PRO-10 | 4.0.3 rövid jóváhagyás, magyar helyfeloldási instrukció, eredeti helynév a kézbesítésben, technikai metaadatok megőrzése | CI PASS; tulajdonosi pozitív visszajelzés, teljes szöveg/trace külön nincs rögzítve |

A Waze automatizált ellenőrzése az érkezés előtti hatórás ablakban indul; ez helyi utakra tervezett policy, nem hosszú utak garanciája. A szolgáltatás elfogadása (submitted) nem emberi átvétel; acknowledged tényleges válasz vagy adminisztrátori nyugtázás. Megszakított hívás bizonytalan, nem játszandó újra. Nincs exactly-once külső szolgáltatási garancia.

## 3. Éles és automatizált tesztállapot

| Bizonyíték | Eredmény |
|---|---|
| 3.3.0 alpha.4 és stabil célzott élő próbák | 29/29 és 23/23 PASS; nem független statisztikai minta |
| 3.4.0 alpha.7 | 432/432 CI; célzott élő 7/7 PASS; teljes regresszió és kontrollált mérés nyitott |
| 4.0.0 | 677/677 Python; JS, Docker/import PASS; mobil/tablet jóváhagyás |
| R01 – alapfunkciók | 10/10 PASS |
| R02 – proaktivitás (4.0.0) | 6/8 PASS, 2 PARTIAL |
| R02 célzott újrateszt (4.0.1) | 5/5 PASS; listázás, természetes szöveg, nyugtázás; korábbi intermittáló ask_question hiba gyökéroka nem bizonyított |
| R03 (4.0.2) | 5/6 PASS, 1 PARTIAL (angol helynév); telefon, hang, napló és duplikációmentesség igazolt az adott próbán |
| 4.0.3 | 689/689 Python; JS, HAOS Docker és szerverimport PASS; CI 48585050446; main funkcionális alapcommit 8bea95b0646cb771f52028e1380dd75ddf5f00d5 |
| R04 (4.0.3) | 6/6 PASS: aktív feladat, Agenda időrend, kézbesítés, lezárt előzmény, Agenda frissítés, 14 napos megőrzési beállítás. Tényleges automatikus törlés nem igazolt |
| R05 (4.0.3) | 7/7 PASS: létrehozás, hangos kérdés, halasztás, azonos feladat, ismételt jelzés, nyugtázás, további ismétlés nélkül |
| R06 (4.0.3) | 8/8 PASS: Core restart előtt létrehozott feladat megmarad, időpont változatlan, Agenda helyreáll, időben egyszer kézbesít, előzmény és tartós emlék elérhető |
| R07 (4.0.3) | Blokkolt: naptár létrehozó helyszínmező hiánya és kapcsolt naptárfeloldás. Élő újrateszt szükséges |
| R07 újrateszt (4.0.4) | Tulajdonosi PASS, majd sikeres visszajelzés a javított naptári utazási folyamatra (2026-12-11). Nincs tételes R07.1–R07.8 jegyzőkönyv; a kézbesítési részletek, eseményváltozás és egyéb határesetek külön igazolandók |
| R08 (4.0.4) | 5/5 PASS: explicit telefon-only kérés felülbírálja a kombinált alapértelmezést, jóváhagyás, telefonos kézbesítés, nincs hang, előzmény csak telefon |
| R09 (4.0.4) | Blokkolt/FAIL a kiindulópont és a hibás parancsútvonal tekintetében: egybeírt emlékeztetőparancs téves naptári írást okozott; szabályos kérésnél a voice utazás alapértelmezett origin=zone.home, nem a távol lévő címzett helyzete. A kézbesítési résztesztek nem értékelhetők még |
| 4.0.4 | 703/703 Python; JS, HAOS Docker és szerverimport PASS; CI 48750767931; kiadási kód fbc4939c8ac60b93c3cf2e7f76678b28ecb7604a |
| 4.0.5 | 713/713 Python; JS, HAOS Docker és ADDON_IMPORT_OK PASS; CI 48755900904; kiadási kód bddd179e6edac01cc7ac86a1dc4c423fb17ab215; élő R09 javaslati szakasz sikeres, kézbesítés nyitott |
| R09 újrateszt (4.0.5) | Javaslati szakasz tulajdonosi PASS: egybeírt parancs, dinamikus origin közlése, Waze 157 perc, 11:06 kért és 13:23 legkorábbi érkezés, külön jóváhagyás. A tulajdonos nem hagyta jóvá; kézbesítés nem tesztelt. Tényleges origin service trace és naptári readback külön ellenőrizendő |
| R10 (4.0.5) | 8/8 PASS tulajdonosi élő teszt: címzett, otthoni Waze-menetidő, irreális határidő, jóváhagyás, telefon, elsődleges hang, nincs duplikáció, APP előzmény |
| R11 (4.0.5) | R11 javaslati szakasz sikeres a bemásolt válasz alapján: explicit fix origin, Waze 119 perc, irreális határidő és külön jóváhagyás. Tényleges origin service trace nem igazolt; célhelynév stilisztikai ismétlése nyitott. Mentés/kézbesítés nem cél, elutasítás visszajelzése még nincs. |
| R12 (4.0.5) | Éles GPS-határesetek elhalasztva; automatizált tesztek sikeresek, valós családtag helyzetét nem módosítjuk |
| R13 (4.0.5) | 5/5 tulajdonosi PASS: mentés, telefonos kézbesítés, offline elsődleges végpont mellett nincs másodlagos bemondás, nincs ismétlés, nincs hamis hangos kézbesítési siker. Foglalt végpont és távollét külön nyitott. |
| R14 (4.0.5) | 6/6 tulajdonosi PASS: sikeres mentés és telefon, foglalt elsődleges végpont bemondását nem szakítja meg, nincs másodlagos fallback, nincs későbbi ismétlés, helyes előzmény. Távolléti kézbesítés külön nyitott. |
| R15 (4.0.5) | 7/7 tulajdonosi PASS: ideiglenesen tiltott hangos időszakban mentés, telefon, nincs bemondás egyik asszisztensen sem; normál Assist és natív időzítő működik, APP előzmény helyes. Valódi éjszakai határidők, DST és független natív tűzjelzés külön nyitott. |
| R16 (4.0.5) | Blokkolt a javaslati szakaszban: egyértelmű „öt perc múlva” kérésre az upstream operation=clarify, missing=time hívást adott, a ReminderTool ezt ellenőrzés nélkül elfogadta. Helyi idő szerepel a tool promptban; GetDateTime nem része az izolált eszközkörnek. Nem történt mentés; stale konfiguráció jóváhagyása nem tesztelt. |
| R16 újrateszt (4.0.5) | 6/6 tulajdonosi PASS: javaslat, konfigurációmentés, stale jóváhagyás elutasítása, nincs új feladat vagy kézbesítés, eredeti konfiguráció visszaállítható. A korábbi intermittáló relatív időfeloldási hiba továbbra is nyitott. |
| 4.0.6 | 725/725 Python; JS, HAOS Docker és ADDON_IMPORT_OK PASS; CI 48765067757; kiadási kód d0535c3050f30b61a3a921c1f90e57cbaf89ac66; R17 éles újrateszt nyitott |
| R17 kommunikáció (4.0.6) | PARTIAL: tulajdonosi visszajelzés szerint túl hosszú utazási javaslat; nem tartható határidő figyelmeztetése túl későn hangzik el. APP 4.0.6 frissítése Supervisor-log szerint sikeres, build.yaml deprecation warning. Relatív idő teljes R17 eredmény nincs |
| 4.0.7 | 730/730 Python, JS, natív amd64 és arm64 HAOS Docker build, architektúra és ADDON_IMPORT_OK PASS; CI 48772254925; kiadási kód 250f3b649d06b8c4439a592ba42177bb86d3885c; rövid warning-first javaslat és kézbesítés, build.yaml eltávolítva. R17 eredmény lásd következő sor; éles Supervisor próba PASS |
| R17 (4.0.7) | 8/9 tervezett pontból 8 PASS, 0 FAIL, R17.6 másfél óra nem tesztelt. APP frissítés és build.yaml warning megszűnése, emlékek/feladatok megmaradása, öt perc/negyedóra/fél óra, warning-first rövid utazási javaslat, explicit origin, másnapi út: tulajdonosi PASS. Kézbesítési szöveg és teljesítmény külön nyitott. |
| R18 (4.0.7) | 6/6 tulajdonosi PASS: tömör jóváhagyási javaslat, telefonos értesítés, konyhai hangasszisztens, nem tartható határidő figyelmeztetése a kézbesítés elején, természetes rövid szöveg, helyes előzmény és nincs duplikáció. R17.6 jóváhagyott másfél órás feladat kézbesítése függőben; R09 távolléti kézbesítés és páros teljesítménymérés nyitott. |
| R19 (4.0.7) | 6 PASS, 0 FAIL, 1 nem tesztelt (R19.2). Tulajdonosi PASS: címzett, jóváhagyás/mentés, telefonos kézbesítés távol levő címzettnek, egyik otthoni hangasszisztens sem szól, helyes telefonos előzmény, nincs duplikáció. R09 távolléti kézbesítés lezárható; GPS origin és Waze-menetidő ellenőrzése külön nyitott. R17.6 kézbesítése továbbra is függőben. |
| R20 (4.0.7) | R19.2: két Assist trace (4,565 és 5,712 s), a címzett implicit origin, Waze 168/169 perc; HA call_service esemény tényleges távoli koordináta átadását mutatja, nincs home fallback. A konkrét person entitással való koordináta-egyezést a tulajdonos külön nem igazolta; nyers GPS-adat nem kerül dokumentációba. R20 első kérés régi, még exponált naptárscriptet választott (helyszín hiányzott); tulajdonos eltávolította a scriptet. Későbbi screenshot: kapcsolt indulási feladat Ellenőrizendő, lezárva, miután az esemény korábbra került. Módosítás felismerése PASS, a naptári helyszín readback és elmaradt kézbesítés külön nincs igazolva; törölt esemény tesztje nyitott. |

Az éles tesztek forrása a tulajdonosi visszajelzés és megadott napló; nincs közvetlen hozzáférés a futó HA-hoz. Az automatizált tesztek nem egyenértékűek a teljes élő szemantikai, hardveres vagy hosszú távú igazolással.

## 4. Elsőbbségi feladatlista – 4.0.x lezárás

| ID | Feladat | Elfogadási feltétel |
|---|---|---|
| S-01 | 4.0.3 szövegteszt | Egy magyar célhely, rövid jóváhagyás, helyes idő és tartalék, telefon/hang szöveg. Idegen/ambivalens helynévnél pontosítás; forrás és koordináta megmarad. Pozitív visszajelzés már van; részletes bizonyíték még nincs |
| S-02 | R04 Lovelace | R04 alapfolyamat PASS (aktív feladat időrendje és eltűnése lezárás után). Ma/jövő, szűrők, egyidejű független és explicit kapcsolt elemek, hibajelzés külön ellenőrizendők |
| S-03 | R04 history retention | 14 napos beállítás R04 PASS; tényleges törlés és 0 napos beállítás élő igazolása nyitott. Aktív rekordok megmaradnak; csak megfelelően lezárt régi rekord törlődik; hibás dátum ne okozzon törlést. Szintetikus öregített fixture vagy időbeli megfigyelés, nem éles óra/DB kézi módosítás |
| S-04 | Hangos halasztás és válaszok | R05 7/7 PASS: 1 perc után hangos kérdés, 2 perc halasztás, ugyanaz a feladat, egyszeri ismétlés és nyugtázás. Timeout/ismeretlen válasz, halasztási korlátok és timer-regresszió külön ellenőrizendők; korábbi intermittáló hibát naplózni, ha újra előfordul |
| S-05 | Újraindítás/kiesés/rollback | R06 8/8 PASS: függő feladat, időpont, Agenda, egyszeri időben történő kézbesítés, előzmény és tartós emlék Core restart után. APP-kiesés, félbeszakadt kézbesítés, lejárt feladat, upstream fail-open és DB+kulcs mentésből helyreállítás külön ellenőrizendő |
| S-06 | Naptárhoz kötött Waze és dinamikus változás | R07 kezdeti próba blokkolt: helyszín mező hiányzott a létrehozásból, külön naptárválasztás és hiányzó helyszín kezelése. 4.0.4 célzott javítás élő újratesztje tulajdonosi PASS. Kézbesítési részletek és változáskezelés külön ellenőrizendő. Egyedi timed event, időpont/hely ellenőrzése, Waze, módosított/törölt esemény needs_review; naptár nem módosul |
| S-07 | Címzett távol, foglalt/offline végpont, explicit phone-only | R08 explicit telefon-only 5/5 PASS; R10 otthoni kombinált Waze 8/8 PASS; R13 offline végpont 5/5 PASS; R14 foglalt végpont 6/6 PASS. R19 távolléti kézbesítés PASS; további tiltott helyzetek külön vizsgálandók. | 
| S-08 | Éjszakai policy és független tűzjelzés | R15 tiltott időszak 7/7 PASS; 07:59/08:00/21:59/22:00, éjfél/DST; normál hang tiltott, kézi Assist működik; natív tűzjelzés függetlensége biztonságos szimulációval. Valódi tűzjelzést nem tiltunk le |
| S-09 | Konfiguráció és biztonság | R16 stale jóváhagyás 6/6 PASS; megszakított vagy stale mentés ne írjon felül; rossz célpont elutasítás; dry-run nincs kézbesítés; engedélyezett entitáskör és jogosultság; személyazonosság nem állítható hang alapján |
| S-10 | Régi nyitott memóriaproveniencia | source_turn esetleges újrahasználatának és explicit módosítások eredetének ellenőrzése; csak reprodukált probléma esetén javítás |
| S-11 | Éles használat közbeni stabilizálás | Új hibát reprodukció, célzott minimális javítás és teljes CI alapján kezelni; nem újabb nagy refaktor |

S-01–S-09 elsődleges lezárási lista; S-10–S-11 meglévő minőségi feladat. A korábban egyeztetett 25 elfogadási eset részletes alapját a december 8-i műszaki terv tartalmazza; az itt összevont feladatok nem törlik a korábbi T01–T25 követelményeket.

## 5. Minőségi és teljesítményadósság (3.x óta)

**NYITOTT**, nem újraindítandó nulláról. A meglévő QA harness és tesztek továbbépítendők: qa/context_runner.py, qa/retrieval_runner.py, qa/perf_summary.py, qa/hungarian_natural.json. A szintetikus kontextuspróba 90 sablonvariációja, illetve a 20 kézi magyar példa nem teljes élő mérés.

- Q-01: 300–500 verziózott természetes magyar kérés fokozatos kiépítése, többfordulós kérdés, ragozás, szórend, visszautalás, tagadás, helyesbítés, ékezet/STT, vegyes magyar–angol nevek, időbeliség, bizonytalanság, vegyes műveletek.
- Q-02: tényleges end-to-end harness tanulásra, recallra, módosításra, naptárra, HA-útvonalra; mesterséges adatok, izolált környezet, API-költségkeret és explicit fizetős futtatás. A naptári sorozatok és törlés-visszaellenőrzés regressziója maradjon.
- Q-03: azonos adatok/modellek/beállítások mellett páros mérés, ismétlésekkel: medián/p95 végponti válaszidő, háttértanulás áteresztőképessége, tokenek, API-hívások és költség. Helyi és provider késleltetés elkülönítése. Észlelt gyorsulás nem objektív bizonyíték.
- Q-04: dokumentált javasolt szemantikai célok: egyértelmű kérdés/aktuális tény ≥99%; automatikus tanulás/történet/vegyes kérés ≥98%; kétértelmű értelmezés vagy helyes pontosítás ≥95%. Ezek célok, nem mért eredmények. Nulla kritikus hiba és igazolt regresszió, minden determinisztikus teszt PASS.
- Q-05: memória/tárhely és AI-használat mérhető diagnosztikája. Korábbi javaslat: darabszám/trend, DB méret és szabad hely, API-hívás/token/költség, pending/processed; a meglévő UI tényleges lefedettségét külön ellenőrizni. Nem használunk félrevezető fix kapacitásszázalékot per-request limit alapján.

## 6. Fejlett intelligencia és architekturális fejlesztések

A Nabu Recall saját architektúrájának továbbfejlesztése: célzott eszközfelderítés, megbízható párbeszédkezelés és eseményvezérelt kontextusértelmezés, a meglévő Home Assistant infrastruktúrára építve.

| ID | Irány | Állapot |
|---|---|---|
| H-01 | Eseményvezérelt proaktív intelligencia | Elfogadott irány; explicit feladatok és determinisztikus végrehajtás elkészült |
| H-02 | Célzott terület/domain/név/alias entitásfelderítés | Alpha.24 óta megvalósítva HA natív Assist-katalógussal; read-only, legfeljebb 20 találat és 4 keresés/kör; friss exposure/entitásellenőrzés |
| H-03 | Megszakítható pontosítás, új kérés nem örökli a régi piszkozatot | Alpha.24/25 óta megvalósítva; feladathoz kötött session, validált feltétel megőrzése és külön jóváhagyás |
| H-04 | Elkülönített feladatspecifikus tool scope | Megvalósítva; nincs általános eszközvezérlés a reminder toolkészletben |
| H-05 | Általános intelligens eszközazonosítás | Elfogadott érdeklődési irány, opcionális későbbi bővítés; nem végleges scope |
| H-06 | Esemény–memória–naptár–aktuális kontextus összekapcsolása | Elfogadott proaktív irány, általános döntési réteg még nyitott; konkrét esetek egyeztetendők |
| H-07 | Helyi/FTS5 keresési minták, memória prompt-injection védelem | Korábban tanulmányozásra javasolt; nem elfogadott új fejlesztési kötelezettség. Meglévő védelem/keresés auditja csak mért indokkal |

A műszaki előzmények és külső források az [Alpha.24 fejlesztési feljegyzésben](docs/proactive-design.md#alpha24--bounded-native-entity-discovery-and-fresh-reminder-requests) találhatók. A natív HA megoldás marad, nincs további agent-futtatókörnyezet vagy párhuzamos adatbázis. A ténylegesen felhasznált külső kód szerzői és licencjelöléseit meg kell őrizni. Eljárásmemória, automatikusan tanult személyprofilok/rutinok és jelenetek nem relevánsak a különböző napirendű háztartás számára. Böngészőautomatizálás, többügynökös architektúra, automatikus scriptgenerálás, külön cron, általános eseménytovábbítás, folyamatos AI-polling, harmadik szemantikus memória és felügyelet nélküli AI-eszközvezérlés **NEM CÉL**.

## 7. Következő nagy fejlesztési szakasz – egyeztetendő

A 4.1 (Contextual Intelligence) és 4.2 (Intelligent Assistant) csak javasolt munkanevek, nem elfogadott kiadási számok. Előbb a 4.0.x lezárása és a napi használat tapasztalatai.

| ID | Cél | Megvalósítási határ / döntés |
|---|---|---|
| F-01 | Kontextusérzékeny proaktív intelligencia | Engedélyezett HA esemény → helyi relevanciaszűrés → minimális friss kontextus/memória/naptár → szükség esetén AI strukturált javaslat → determinisztikus policy → értesítés vagy kérdés. Konkrét első use case-eket tulajdonossal egyeztetni. Nincs minden entitás/naptár figyelése, autonóm vezérlés vagy kötelező AI-hívás |
| F-02 | Intelligens hangvégpont-választás | Kifejezett emelet vagy megbízható eseményhelyszín, HA area/floor registry, elsődleges végpont. Otthoni telefonjelenlét nem bizonyít emeletet. Fallback és többes bemondás külön policy; Waze primary-only szabály megőrzendő, amíg más nincs jóváhagyva |
| F-03 | Intelligens naptárkapcsolat | Csak kiválasztott eseményhez kapcsolt előkészület, utazás, releváns emlék. Ne duplikálja a meglévő reggeli naptári jelentést. Automatikus felismerés scope/engedély egyeztetendő |
| F-04 | Emlékalapú utánkövetés | Korábbi kifejezett teendőből releváns visszakérdezés; nincs önkényes emlékeztető-létrehozás emlékből. Javaslatként őrzendő, nem elfogadott teljes funkció |
| F-05 | Általános intelligens eszközazonosítás | Célzott, HA registry-alapú eszközkontextus és magyar/angol aliasok a normál Assist útvonalon; csak mért pontossági/latency előny, változatlan vezérlési határok |
| F-06 | Biztonság és mérhető policy | Szűk esemény-allowlist, debounce/cooldown/TTL, kontextus minimális, hibás AI válasz nincs végrehajtás, költségkeret, diagnosztika. A korábbi 100 ms p95 helyi szűrés, 0 AI determinisztikus eseménynél, legfeljebb 1 AI normál eseménynél és 100 duplikált eseményből 1 logikai feladat javasolt cél, nem mért állapot |

Nyitott tervezési döntések: engedélyezett eseményforrások, kontextus/AI budget, emelet meghatározás, éjjel keletkező feladat reggeli aktualitása (jelenlegi telefonos fallback policy ne változzon hallgatólagosan), hosszú utazások és megosztott Waze kvóta, registry átnevezés és bővített diagnosztika, GUI részletes utazásmódosítás, hangos éles módosítás/törlés (jelenleg admin kezelés és csak olvasó listázás; jogosultságot nem szélesítünk automatikusan). A tűzjelzés natív HA-ban és fizikai riasztón marad függetlenül a Recalltól; nem F-01 AI kivétel. Pontos riasztási konfiguráció és teszt a telepítésben ellenőrizendő.

## 8. Fejlesztés folytatása és nyilvántartás

**Következő konkrét feladat: P01 alapján 4.1.0 keresési útvonal célzott A/B vizsgálata; nyitott stabilizálási pontok megőrzése.** P01 kiindulási diagnosztika (2026-12-11, 4.0.7): tulajdonosi recall_app_P01.log, recall_core_P01.log; teljes APP export 61 recall_total, 59 search_terms és 59 recall API, 41 learn API; search_terms medián 2241,327 ms, p95 3870,440 ms; recall selector medián 1038,290 ms, p95 1509,002 ms; recall_total medián 3212,810 ms, p95 4736,607 ms, max 5433,788 ms. Összegzett APP recall idő 67,69% search_terms, 31,52% selector, 0,79% maradék (aggregált, nem korrelált CPU-profil). Learning lock wait medián 0,009 ms, max 0,073 ms (292 minta); háttértanulás külön vizsgálandó. Core 14:36–14:37 6 mérés: assist_total 4445,585 / 9102,752 / 6221,026 / 2444,553 / 7412,743 / 5629,431 ms; medián 5925,228, átlag 5876,015, max 9102,752 ms. Bridge recall 4,368 / 5375,291 / 3220,770 / 4,841 / 2783,205 / 2459,543 ms, összegzett részarány 39,28%; upstream átlag 3563,580 ms. APP utolsó hat recall_total sorrendje és értékei összhangban a Core hat méréssel; APP időbélyeg és turn ID nincs. Kérésenkénti szöveges megfeleltetés, STT/TTS, upstream token és páros jelöltmérés hiányzik; nyolc kért parancs teljes igazolása nem állítható. Következő: keresőkifejezés-előállítás kiváltásának célzott, szintetikus A/B vizsgálata, szemantikai recall és vegyes kérések védelmével; csak mérhető előny és regressziós teszt után változtatás. Futási kód változatlan.  4.1.0 előkészítés: 4.0.7 statikus teljesítményvizsgálat (conversation.py, gateway.py, server.py, ai.py, store.py, learning_source.py, repo_instructions.py, qa/perf_summary.py). Általános recall: soros search_terms → helyi SQL keresés → AI recall selector → HA upstream; gyors utak már léteznek (közvetlen napirend, szűk világítás/hőmérséklet, timer, egyértelmű preferencia). Szűk fast path jelenleg APP HTTP-hívást igényel, Spotify általános kérés nem külön fast path. Első lépés baseline öt kategórián (világítás, szenzor, emlék, naptár, zene), NR_PERF/NR_USAGE + Assist trace; 20 ismétlés kategóriánként ajánlott végső paired gate, azonos modell/adat. Keresési AI kiváltása csak minőségteszttel; nincs vak cache, nincs fix regex-szótár bővítés mérés nélkül. Háttértanulás lock és SQL Unicode LIKE költsége külön mérendő; statikus audit nem bizonyít bottlenecket. Upstream tokenusage nem szerepel az APP mérőszámaiban. Nincs futási kódváltozás. R17.6 kézbesítés függőben; R19.2 koordináta-egyezés külön igazolása, R20 törlési ág és kézbesítés ellenőrzése nyitott. R19 távolléti kézbesítés sikeres, 6 PASS, 1 nem tesztelt. R18 6/6 PASS. R17 éles eredmény 8 PASS, 0 FAIL, 1 függőben (jóváhagyott, kézbesítésre vár). Supervisor frissítés, build.yaml warning megszűnése és korábbi adatok elérhetősége tulajdonosi PASS. 4.0.7 CI 730/730 és mindkét natív platform PASS; main közzétéve. 4.0.6 R17 kommunikáció PARTIAL; rövid, figyelmeztetés-központú szöveg és build.yaml kivezetése jóváhagyva. Éles frissítés és teljes relatív időteszt nyitott. 4.0.6 kiadási CI 725/725 PASS, main közzétéve. R16 konfiguráció 6/6 PASS; intermittáló időfeloldási hibára célzott javítás kiadva: egyértelmű relatív idő helyi UTC feloldása, megőrzés a pontosítások között, ismert időre nincs visszakérdezés. Utazásnál érkezési határidő és rövidebb kommunikáció, ismétlődő városnév eltávolítása. Összetett kérés AI/pontosítás; külön jóváhagyás változatlan. Éles igazolás és páros latency mérés nyitott. S-08 független natív tűzjelzés csak külön biztonságos próbában. R15 7/7 PASS; tényleges határidők és DST nyitott. R14 6/6 PASS; R09 távolléti kézbesítés továbbra is nyitott. R13 5/5 PASS; R12 éles próba halasztva. R11 javaslati próba sikeres; R09 távolléti kézbesítés nyitott. R10 otthoni útvonal és kézbesítés 8/8 PASS. A 4.0.5 javaslati szakasz sikeres, tényleges Waze origin és naptári írás hiánya külön trace/readback ellenőrzéssel igazolandó. Kiadott kód: routing és naptárírás védelem; dinamikus címzett origin, ellenőrzött HA helyjelentés (60 perc, ismert GPS-pontosság legfeljebb 500 m), explicit fix origin, frissen igazolt home zóna, nincs távoli home fallback. Hat órán belül egyszeri előzetes Waze-becslés, irreális érkezés figyelmeztetése, külön jóváhagyás. Küszöbök kezdeti policy; tényleges HA és latency igazolás nyitott. R08 5/5 PASS. R07 javított normál folyamat tulajdonosi PASS; S-06 eseményváltozás és részletes határesetek nyitottak. R04 6/6, R05 7/7, R06 8/8 PASS (21/21); S-02–S-05 további határesetei, tényleges retention törlés és S-01 részletes szövegigazolás nyitottak. Új nagy funkció előtt lezárási döntés. Q- és S-10 feladatok megőrzendők; nem kerülnek törlésre azért, mert másik verziószakasz indul. F-01–F-06 csak egyeztetés és célzott tervezés után indul.

A GitHub ROADMAP.md a központi verziózott állapot; a ChatGPT fejlesztési munkaterület ennek ember számára olvasható tükre. A beszélgetések megőrzendők, de nem egyetlen hosszú chatre vagy automatikus emlékezetre támaszkodunk. Új beszélgetés elején ROADMAP.md + AGENTS.md + érintett forrás + aktuális main ellenőrzése. Befejezett feladatnál dátum, verzió, commit, teszt és bizonyíték; részleges eset PARTIAL, nem PASS. A roadmap aktualizálása a fejlesztési ciklus része, nem automatikus háttérfolyamat. Dokumentációs konszolidáció önmagában nem új futási kiadás; 4.0.3 verzió marad.

## 9. Ellenőrizhető források

- [GitHub README](https://github.com/hollosipeti/nabu-recall/blob/main/README.md)
- [Fejlesztői szabályok és történeti átadások – AGENTS.md](https://github.com/hollosipeti/nabu-recall/blob/main/AGENTS.md)
- [Proactive Intelligence történeti terv és műszaki források](https://github.com/hollosipeti/nabu-recall/blob/main/docs/proactive-design.md)
- [Minőségi kapu](https://github.com/hollosipeti/nabu-recall/blob/main/docs/QUALITY_GATE_HU.md)
- [Élő tesztprotokoll](https://github.com/hollosipeti/nabu-recall/blob/main/docs/LIVE_TEST_HU.md)
- [Kiadási és visszaállítási útmutató](https://github.com/hollosipeti/nabu-recall/blob/main/docs/RELEASE_4_HU.md)
- [Változásnapló](https://github.com/hollosipeti/nabu-recall/blob/main/nabu_recall/CHANGELOG.md)
- [4.0.3 sikeres CI](https://github.com/hollosipeti/nabu-recall/actions/runs/48585050446)

A konszolidáció a korábbi beszélgetések elérhető kivonatai, 2026. december 8-i 4.0 műszaki terv, tulajdonosi éles eredmények, AGENTS, kiadási és QA dokumentáció alapján készült. Nem állít teljes, szó szerinti auditot minden régi beszélgetésre. A jövőbeli konkrét feature-ök és verziószámok nincsenek hallgatólagosan jóváhagyva.


## 2026-12-13 — 4.0.8 célzott stabil kiadási jelölt

A 4.1.0-alpha.3/.4 Hybrid pilot teljesítmény-elfogadása FAIL: R23 és R24 mind a hét fizetős Hybrid kérésnél Legacy fallback, R24 mind 7 uncertain_selection, 14 helyett 21 memória-API-hívás. Az új szemantikai prompt egyetlen R24 negatív próba során helyes unknown jelzést adott, de nem bizonyított általános minőség- vagy sebességjavulás. A Hybrid ág megőrzendő, nem kerül main-be. A tulajdonos a 4.0.7 alapú 4.0.8 célzott stabil kiadási jelöltet jóváhagyta, stabil publikálás csak igazolt kapuk után. Reprodukció c0bc75c345e44ddc9e743e996a61e4ebbb085a61, CI 49121772594: 733 teszt, két várt FAIL az explicit unknown kontextus hiánya miatt. Ez a strukturális reprodukció mesterséges selector, nem élő AI-hallucináció reprodukciója. Egyszerűsített opcionális boolean, nem teljes alpha.4 szemantikai szerződés, nem új API-hívás. Agenda CSS és installer védelem átvéve; adatbázis, normál HA útvonalak és háttértanulás változatlan. A valódi 4.0.7 vs 4.0.8 páros mérés, negatív és pozitív élő válaszok, vegyes/live, törlés/módosítás, történeti kérdés, mobil/tablet ellenőrzés nyitott. A jelenlegi állandó tesztcsatorna 4.1.0-alpha.4 magasabb verziójú, ezért nem kényszerítünk visszafelé Supervisor frissítést. Elkülönített 4.0.8 teszt vagy biztonságos mentéses visszaállítás szükséges; main 4.0.7 marad.


2026-12-13: 4.0.8 runtime jelölt fc6d38682a8c22b13ed113ee5f93504a242b7dfd, [CI 49122044867](https://github.com/hollosipeti/nabu-recall/actions/runs/49122044867) teljes PASS, 738/738 Python, Lovelace JS és mindkét natív HAOS Docker build/import/architektúra. A két reprodukciós hiba javítva determinisztikus tesztekkel, nem élő AI-igazolás. Az összehasonlítás 17 fájlt érint, nincs Hybrid runtime, FP32 modell, új függőség, config/DB migráció. Mentőág stable-4.0.7-before-4.0.8 ellenőrizve a 0392026262bbeb1b8a66e262521bc57ba2fbe93f 4.0.7 main commitra. Main és állandó tesztcsatorna c056a57 változatlan. Az élő szemantikai és teljesítménykapu nyitott: a selector plusz rövid utasítása változtathat a tokenhasználaton és latencián, az opcionális jelzés nem független tényellenőrzés. A 4.0.8 stabil kiadás még nem engedélyezett. Következő: a 4.0.7/4.0.8 azonos tesztadatú kontrollált vizsgálata, nem további Hybrid refaktor.


### 2026-12-13 — 4.0.8 stabil kiadási döntés

A tulajdonos kifejezetten kérte a főverzió kiadását az élő teszt előtt, a nyitott szemantikai és teljesítménykapu ismeretében. A runtime jelölt fc6d38682a8c22b13ed113ee5f93504a242b7dfd CI 49122044867: 738/738 Python, JavaScript és mindkét HAOS natív build/import PASS. A kiadási döntés kivétel az előzetes élő kapu alól, nem PASS minősítés; a stabil 4.0.7 visszaállítási ág megőrzött. Az APP és integráció 4.0.8, nincs Hybrid motor, új függőség vagy DB-migráció. A 4.1.0-alpha.4 állandó tesztcsatorna és a külön Hybrid fejlesztési ág érintetlen. Frissítés előtt ellenőrzött éles HA/APP-mentés, teszt kézbesítés letiltása, teszt entry és APP leállítása; meglévő main APP frissítése és main integráció telepítése. Éles R25: meglévő emlékek, ismeretlen tulajdonság, korábbi válaszok történeti visszakeresése, módosítás/törlés, vegyes/live, Calendar/Spotify/Timer/proaktív és Agenda felület célzott ellenőrzése. Azonos körülményű sebességmérés és tokenhasználat továbbra is nyitott; igazolt romláskor visszaállítás vagy célzott javítás. Nem állítunk garantált gyorsulást vagy hallucinációmentességet.


## 2026-12-13 — Performance & Diagnostics, 4.1.0 új irány

Tulajdonosi követelmények megerősítve: csak mérhető haszon; sem funkcionális regresszió, sem igazolt lassulás, sem felesleges bonyolultság elfogadható. A Hybrid kísérlet megőrzött külön ágon, sikertelen, nem továbbfejlesztendő jelen körben. A 4.0.8 main az alap. Helyi automatizációkat nem helyettesítünk AI-val; általános automatikus háztartási szokástanulás elvetve. Személyre szabott zenei preferenciák (explicit tartós emlékek, meglévő Spotify útvonal; bizonytalan beszélőazonosság nem jelenlétből következtetendő) későbbi egyeztetett funkció. Proaktív helyzetértékelés csak olyan konkrét esetekre, amelyeket a meglévő HA automatizációk nem oldanak meg. Intelligens feladatirányítás egyelőre mérés, nem új modell vagy prompt-rewrite.

P-01: meglévő APP NR_PERF mérési pontok és NR_USAGE számlálók felhasználása. Korlátos RAM minták, műveletenként 512, 12 fix stage, 7 fix recall útvonal; nincs új modellhívás, I/O, poll, task, függőség vagy DB-séma. UI olvasáskori számítás, meglévő ingress/jelszó. Minden számláló process-local, reset restartkor. A 24h/7d/30d tartós aggregálás és Core Assist teljes idő az első inkrementumban NINCS, további mérhető igény esetén vizsgálandó. Az üres kontextus nem szükségtelenségi osztályozás. Diagnosztika önmagában nem gyorsítás. Élő A/B, RAM, CPU és mobil UI kapu nyitott. Külön dev-4.1.0-diagnostics ág, 4.1.0-alpha.5, a korábbi alpha.4 tesztcsatorna magasabb verzióra frissíthető csak ellenőrzött csomag után, a régi történet megőrzésével; main érintetlen.


2026-12-13 P-01 APP-only runtime: 2c1da01a589f809e522e4bb228d7d974e6ee9d12, CI 49124744899 egy új teszt hibás kategória-elvárása miatt FAIL (harmadik tényleges HTTP művelet recall, nem maintenance), mindkét image PASS. Tesztkorrekció 33962bc866338fdc30a3dd22b67f5003d0a6bf67, [CI 49124822615](https://github.com/hollosipeti/nabu-recall/actions/runs/49124822615) 745/745 Python, JS, amd64/aarch64 build/import PASS; runtime változatlan. Mikrobenchmark 5×100000 record medián 0,288 µs/hívás, 6144 maximális mintaszám (korábbi futás 0,154 µs). Ez CI host lokális művelet, nem end-to-end HA latency vagy RAM-igazolás. Első élő kapu: diagnosztikai menüpont, valós útvonalak és hívásszámok egyezése NR_PERF/NR_USAGE naplóval, RAM/CPU és 4.0.8 regresszió. Main nem módosul.
