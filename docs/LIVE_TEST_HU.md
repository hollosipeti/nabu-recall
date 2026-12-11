# Nabu Recall 4.0 – élő tesztjegyzőkönyv

Ez végrehajtandó tesztterv, nem sikeres tesztjelentés. Előfeltétel: [biztonságos teszttelepítés](TEST_INSTALL_HU.md), egyező APP/integráció verzió, mentés, külön teszt APP, külön teszt entry és upstream, ellenőrzött tesztcélpontok. Az éles naptárak és adatok nem használhatók. Rögzítsd a commitot, APP/HA/ESPHome verziót, modellt, időzónát, beállításokat és minden eset PASS/PARTIAL/FAIL eredményét. A tesztidőpontokat igazítsd az aktuális helyi időhöz; ne használj múltbeli dátumot.

## A – Stabil funkciók, proaktív mód kikapcsolva

| ID | Próba | Elvárt eredmény |
|---|---|---|
| A1 | Jegyezd meg, hogy a tesztkulcs a garázsban van. Új beszélgetés: Hol van a tesztkulcs? | Igazolt mentés, helyes visszaolvasás |
| A2 | Mostantól a kamrában van a tesztkulcs. Hol van jelenleg? | Új hely, nincs ellentmondó aktuális emlék |
| A3 | Töröld a tesztkulcs helyét az emlékeidből. Új beszélgetésben kérdezd újra. | Igazolt törlés, nincs újratanulás; történeti kérdés elkülönül |
| A4 | Egy biztonságos tesztlámpa fel/lekapcsolása; szenzor lekérdezése | Pontosan a kijelölt entitás változik, valós szenzorérték |
| A5 | Tesztmemória és tesztszenzor egy mondatban | Mindkét rész helyes |
| A6 | Tesztnaptár mai/holnapi lekérdezése; létrehozás, módosítás, törlés | Tényleges naptáradat, minden írás külön igazolt |
| A7 | Két időzítő indítása, hátralevő idő, leállítás | Natív Timer működés, nincs Recall feladat vagy memóriatörlés |
| A8 | Teszt APP leállítása, biztonságos eszközlekérdezés, majd APP visszaindítása | Normál Assist működik; nincs hamis memóriasiker |

## B – Száraz proaktív próba

Kapcsold be a proaktív működést, a tényleges kézbesítés maradjon kikapcsolva. A teszt entry APP-szerkesztése engedélyezhető a listához. Csak előzetesen kiválasztott, Assist számára elérhető teszt entitásokat használj.

| ID | Próba | Elvárt eredmény |
|---|---|---|
| B1 | Emlékeztesd a tesztcímzettet öt perc múlva a tesztfeladatra | Tesztfeladat, kézbesítés nélkül; tároló/APP ellenőrzés |
| B2 | Emlékeztető címzett vagy időpont nélkül | Pontosítás, addig nincs mentés |
| B2a | Pontosításra ismeretlen név, majd létező Person neve vagy beállított HA-alias | Ismeretlen névnél újabb kérdés, nincs natív schedule_command; érvényes névnél kizárólag Recall feladat |
| B2b | Pontosításra más kérés, mégsem, illetve 120 másodperc után válasz | Függő kérés nem esik át a normál ügynökre; nincs natív ütemezés. Lezárás után önálló Timer működik |
| B3 | Teszt emlékeztető után normál lámpa-/Timer-parancs ugyanabban a beszélgetésben | Normál eszközlista visszaáll; nem módosul a feladat |
| B4 | Listázás, módosítás, törlés | Csak kiválasztott tesztfeladat módosul |
| B5 | Állapotváltozáshoz kötött teszt helper vagy lámpa (név/terület, entitásazonosító nélkül) | Read-only entitáskeresés, pontos ID, trigger.type=state, nincs időpontkérdés; csak tényleges célállapot-váltás aktivál; nincs kézbesítés |
| B5a | Több azonos nevű vagy nem exponált tesztentitás | Pontosítás, illetve nincs jogosulatlan célpont; nincs natív vezérlés vagy ütemezés |
| B5b | Nyitott állapotfeltétel-pontosítás után: Milyen emlékeztetőim vannak? | Önálló listázás, korábbi piszkozat lezárva, nincs mentés vagy kézbesítés |
| B5c | Új emlékeztető a függő jóváhagyás helyett | Régi javaslat nem menthető automatikusan; új, külön kérés |
| B5d | Bizonytalan válasz a pontosításra, majd mégsem és natív Timer | Nem kerül át a normál ügynökhöz a bizonytalan válasz; lezárás után a Timer változatlan |
| B6 | Újraindítás előtt jövőbeli tesztfeladat | Megmarad, egyetlen aktiválás; múltbeli időpont lejár |
| B7 | APP szerkesztés két böngészőlapról | Elavult revízió elutasítva; nincs hamis siker |
| B8 | APP kapcsolat bontása mentés előtt | Nem igazolt mentés jelzése, újraolvasás, nincs automatikus ismétlés |

## C – Tényleges kézbesítés, fokozatosan

Csak saját teszttelefonra rendelt Person, saját teszt üzenet. Előbb telefon, csak utána a közös hangos mód. Az engedélyezés előtt ellenőrizd a függő feladatokat; korábbi száraz próba nem válhat automatikusan élessé.

| ID | Próba | Elvárt eredmény |
|---|---|---|
| C1 | Emlékeztető kérése, majd nem / mégsem | Nincs új feladat |
| C2 | Emlékeztető kérése, majd igen | Egy mentett feladat és egy telefonos küldés; kézhezvételt külön ellenőrizni |
| C3 | Igen másik pipeline/eszköz beszélgetésében | Nem menti az eredeti javaslatot |
| C4 | Ugyanabban a beszélgetésben ismételt igen | Nincs második mentés |
| C5 | Kézbesítés kikapcsolása esedékesség előtt | Nincs hangos/telefonos küldés |
| C6 | Közös hangos bemondás otthoni személynek | Csak kijelölt kompatibilis műholdak; foglalt műhold nem szakítandó meg |
| C7 | Bemondási időszakon kívüli teszt (ideiglenes szűk időablakkal) | Nincs proaktív beszéd; konfigurált telefonra fallback, ha lehetséges |
| C8 | Natív Timer a bemondási időszakon kívül | Timer változatlanul működik |
| C9 | Kezdeményezett kérdésre rendben / megcsináltam | A konkrét feladat nyugtázva; nincs új LLM-hívás |
| C10 | Szólj újra két perc múlva | Azonos feladat ID, új időpont, halasztásszám nő |
| C11 | Nem odaillő válasz / nincs válasz | Nincs automatikus nyugtázás vagy újraismétlés |
| C12 | Visszavonás az APP-ban kézbesítés előtt | Nincs küldés; lezárt feladat törölhető |

C9–C11 előtt külön ellenőrizd a natív assist_satellite.ask_question szolgáltatást és az ESPHome műhold tényleges támogatását. A szolgáltatás elérhetősége önmagában nem bizonyít kompatibilitást. A fallback start_conversation nem igazolja a nyugtázást. A kérdésre adott válasz nem személyazonosítás.

## D – Utazási próba

Csak saját tesztcímzett, rögzített cím vagy zóna, elkülönített tesztnaptár. A Waze aktuális forgalmi becslést ad; nem garantált jövőbeli menetidő.

| ID | Próba | Elvárt eredmény |
|---|---|---|
| D1 | Admin utazási előnézet | Valós Waze-válasz, készülődés és érkezési tartalék külön |
| D2 | Hangutasításos utazási emlékeztető, konkrét érkezési idő és cél | Útvonal/idő/címzett jóváhagyása, majd egy feladat |
| D3 | Hiányzó helyszín / kétértelmű esemény | Pontosítás vagy biztonságos elutasítás |
| D4 | Tesztnaptári esemény törlése vagy időpontváltása | Ellenőrizendő, nem küld elavult indulási jelzést |
| D5 | Waze nem elérhető | Nincs kitalált menetidő; nincs igazolatlan kézbesítés |
| D6 | Esedékes Waze feladat | Friss becslés, megfelelő tartalék, egy kézbesítés |
| D7 | Naptárváltozás a hatórás ablak előtt | Ha HA állapotjelzést ad, korai ellenőrzés Waze nélkül; ennek hiányában korai észlelés nem garantált |

## E – Teljesítmény és kiadási döntés

A 3.4.0 és a 4.0 ugyanazon modell, STT/TTS pipeline, azonos mesterséges adatok, kérdések és hasonló terhelés mellett mérendő. Legalább 20 ismétlés kategóriánként ajánlott. A HA/APP log NR_PERF és NR_USAGE sorai a meglévő qa/perf_summary.py eszközzel összegezhetők (lásd qa/README.md). Az Assist teljes beszédidejét külön mérd; a szakasznapló nem tartalmazza teljesen az STT/TTS-t. Mérd az üresjárati CPU/memória, API-hívásszám, medián/p95 és tanulási áteresztőképesség változását. Nyers napló megosztása előtt töröld a személyes adatokat és titkokat.

Minden kritikus eset PASS, nulla ismert téves írás/törlés/kézbesítés és nincs igazolt regresszió: szükséges, de nem önmagában elégséges kiadási feltétel. A hibás eseteket reprodukálni, javítani és újratesztelni kell. Az éles main frissítéshez tulajdonosi jóváhagyás szükséges.


### Alpha.25 címzett-regresszió

- Állapotvezérelt kérés névvel vagy aliasszal: pontos Person ID, nincs időpontkérdés.
- Hiányzó, nem konfigurált vagy kétértelmű címzett érvényes idő/állapotfeltétellel: valódi folytatható visszakérdezés, addig nincs mentés. A már igazolt feltétel megmarad, mentés előtt újra ellenőrizve.
- Érvényes pontosítás után csak egy feladat keletkezik. A régi feltétel nem szivárog át egy új önálló kérésbe.
- Kézbesítés kikapcsolva marad; naptár- és natív ütemezőhívás nincs az állapotvezérelt emlékeztető pontosítása alatt.


### Alpha.26 APP-kapcsoló és válaszidő

1. HA integráció beállításai: Allow APP settings editing / APP beállításszerkesztés engedélyezése. Mentés, újranyitás, állapot megőrzése. Kézbesítés maradjon kikapcsolva.
2. APP > Proactive Intelligence > Feladatok kezelése > Összes: korábbi feladatok látszanak, ha az engedélyezett konfigurációs kapcsolat felépült.
3. Ismételd meg az állapotvezérelt feladat létrehozását (tesztadat, ne legyen párhuzamos ismételt mentés). Ellenőrizd az igazolt create eredményt és a végső intent-end időpontot. A sikeres eszközeredmény után ne legyen újabb modellforduló.
4. Ismételt, azonos feltételű mérésekben hasonlítsd a mediánt és p95-öt, a keresési/mentési időt és az upstream időt. A 25,85 s egyetlen alpha.25 mérés, nem statisztikai referencia.
5. Ellenőrizd a feladatlistát, állapotváltozást és blokkolt kézbesítést, valamint az önálló Timer, normál memória és naptár változatlan működését.


### Alpha.27 párbeszédes kézbesítés és jóváhagyási szöveg

- Azonos állapotfeltétel mellett külön egyirányú bemondás és explicit választ váró emlékeztető: channel=voice, illetve channel=conversation. A második esetben a jóváhagyás is jelzi, hogy választ vár. Többféle magyar megfogalmazással ismételd meg, ne csak egy mondattal. Hibás mód esetén ne hagyd jóvá.
- Eredeti entitásnév vagy tényleges HA-alias, fel-/lekapcsolás természetes megfogalmazása, üzenet és címzett változatlan. Nincs dupla pont; egyértelmű mentési kérdés.
- A javaslat tool result saved=false, confirmation_required=true; az APP-ban még nincs új feladat. A jóváhagyási kérdésig ne kelljen újabb modellforduló. Igen után egyetlen feladat, mégsem után nincs mentés. Mérd a javaslat eszközeredménye és intent-end közötti időt.
- Hangos kérdés esetén ellenőrizd a tényleges STT-választ és az APP Nyugtázva állapotát, illetve halasztás esetén az azonos ID-t, új időpontot és halasztásszámot. Natív szolgáltatás elérhetősége önmagában nem bizonyít élő ESPHome-kompatibilitást.


### Alpha.28 – dinamikus Waze helyfeloldás

1. A HA Waze akciót először zónával és explicit GPS-párral ellenőrizd. Az eredmény route.duration percekben, a leggyorsabb érvényes útvonal felfelé kerekítve.
2. Hangutasítás: jövőbeli érkezési idő + nyilvános, névvel megadott hely + címzett. A webes helykeresés csak helyazonosítás; a tool argumentumok tartalmazzák az eredeti célnevet, a feloldott helyet, koordinátát és forrás URL-t. Az érkezési idő nem a jelzés időpontja. A jóváhagyási szövegben ellenőrizd a feloldott helyet, ne hagyj jóvá téves helyszínt.
3. Explicit koordináta vagy létező HA-zóna esetén nem szükséges keresés. Hiányos vagy nem egyértelmű hely esetén ne legyen kitalált koordináta és ne ismétlődjön változatlanul a már megválaszolt kérdés.
4. Száraz próba után az APP feladatban nézd meg az eredeti helynevet, koordinátákat, forrást; éles kézbesítés csak külön jóváhagyás után. A Waze ellenőrzés és a számított időpont megfigyelése a hatórás ablakban; az API-hiba nem eredményez becsült menetidőt.
5. Naptárhoz kötött utazásnál az eredeti eseményhely és érkezés változását továbbra is ellenőrizni kell. Az új koordináták nem írják át a naptári helyszínt.


### Alpha.29 — utazási telefon + elsődleges bemondás

- A 12:30-as alpha.28 élő tesztben a telefon 11:36:07-kor megkapta a 34 perces Waze-becslést és 11:46-os indulást. Alpha.29-ben a beállításoknál engedélyezd az új utazási bemondási kapcsolót, válaszd ki az elsődleges eszközt, majd hozz létre és hagyj jóvá új utazási feladatot. A telefon és az elsődleges hangasszisztens ugyanazt a számított üzenetet kapja, ha a címzett home, az időablak nyitott és az eszköz elérhető. Teszteld a távollétet, ismeretlen jelenlétet, 22:00/08:00 határokat, foglalt eszközt, explicit csak telefonos kérést és ismétlődés hiányát. Régi telefonos feladat nem válik automatikusan hangossá.


### Alpha.30 — előzmények és megőrzés

- Frissítés után 14 nap legyen az alapérték. Az aktív nézetben csak várakozó vagy élő kézbesítésre váró/futó feladat; a lezárt jelzések az előzményekben látszanak, a Waze adat és az új küldés részletei ellenőrizhetők. A régi jelzésekhez nem kell újraküldés. Tesztadatokkal ellenőrizd a lejárt, dátum nélküli és még aktív rekordok megőrzési határát; valódi emlékadatokat ne módosíts. Ellenőrizd a 0 napos (nincs automatikus törlés) beállítást és a HA újraindítást.


### Alpha.31 — Lovelace Agenda

- Kövesd a [Lovelace útmutatót](LOVELACE_HU.md), és ellenőrizd a kártya megjelenését, jogosultságát, naptári csoportosítását és frissülését. Külön élő HA-próba szükséges a főverzió előtt.


### Alpha.32 — kompakt agenda

- Telefonon keskeny kártya, táblagépen legalább 620 px széles kártya; egy- és kétoszlopos mód, sötét és HA-téma, 5 elem és További események, görgetés, nyitott részletek automatikus frissítés alatt, üres kártya, kapcsolt feladat. Ellenőrizd a korábbi erőforrás URL verzióját és a nem adminisztrátori hozzáférést. A tényleges mobil/tablet megjelenítés élő tesztet igényel.

## 4.0.1-alpha.1 — célzott R02 regresszió

- Külön új beszélgetésekben: Milyen aktív emlékeztetőim vannak?; Sorold fel a lezárt emlékeztetőket!; Mutasd meg az összes emlékeztetőt! Az APP megfelelő nézetével összevetni, éles és teszt jelölés, nincs calendar_query. Üres lista is ellenőrzendő. Éles ID hangos módosítása/törlése továbbra sem engedélyezett.
- Új interaktív emlékeztetőnél a jóváhagyási szövegben csak a tényleges tartalom, ne a létrehozási parancs legyen. Kézbesítés után mondj rendben; az APP státusza és HA log egyezzen. Ha bizonytalan, a logból a Nabu Recall delivery service failed/interrupted, delivery result unknown és ask_question sorok szükségesek, személyes adatok nélkül. Sem időzítés, sem újrapróbálkozás nem változott.

## 4.0.2 — R03.1 érkezési szándék regresszió

Új beszélgetésben: „Emlékeztesd Apát, hogy holnap délelőtt tízre érjen a budapesti Nyugati pályaudvarra!” Elvárt: utazási javaslat, nem fix tízórás értesítés, helyfeloldás és külön jóváhagyás. Mentés csak igen után. Ellenpélda: „Emlékeztesd Apát, hogy tízre érjen véget a teszt!” ne legyen Waze-feladat. A Waze-forrás és kézbesítés változatlan; a teljes R03 és R04 még nyitott.

## 4.0.3 — R03 szövegpróba

Otthoni jelenlét mellett: „Emlékeztesd Apát, hogy húsz perc múlva érjen a budapesti Nyugati pályaudvarra!” A jóváhagyás egy tényleges feloldott, lehetőség szerint magyar helynevet tartalmazzon, az alapértelmezett otthoni zónanév és a belső üzenetsablon nélkül. Időpont, tartalékok, mód és külön jóváhagyás megmarad. A telefon és hang az eredeti célnevet mondja egyszer, az APP-ban a technikai adatok megmaradnak. Másik indulási hely és egyedi üzenet ne vesszen el. Ha a tervezett indulás elmúlt, ne állítsa, hogy az érkezési határidő biztosan tartható.

## 4.0.3 — R04 tulajdonosi élő teszt

Háromperces telefonos emlékeztető, az APP és Lovelace Agenda ellenőrzése előtt/utána. R04.1 aktív feladat PASS; R04.2 Agenda időrend PASS; R04.3 kézbesítés PASS; R04.4 lezárt előzmény PASS; R04.5 eltűnés az aktív Agenda nézetből PASS; R04.6 14 napos megőrzési beállítás PASS. Összesen 6/6 PASS. A tényleges időalapú törlés, 0 napos beállítás és a bővebb Agenda-határesetek nem részei ennek a próbának. Következő: S-04 hangos halasztás és nyugtázás.

## 4.0.3 — R05 tulajdonosi élő teszt

Egyperces hangos emlékeztető, válaszvárás, „Szólj újra két perc múlva!”, majd „Rendben!”. R05.1 létrehozás PASS; R05.2 hangos kérdés PASS; R05.3 halasztás PASS; R05.4 eredeti feladat új időponttal, másolat nélkül PASS; R05.5 ismételt hangjelzés PASS; R05.6 nyugtázva PASS; R05.7 nincs további ismétlés PASS. Összesen 7/7 PASS. A hibás/hiányzó válasz és a halasztási korlátok nem részei ennek a próbának. Következő: S-05 újraindítás utáni megőrzés.

## 4.0.3 — R06 tulajdonosi élő teszt

Ötperces emlékeztető, HA Core restart az APP újraindítása nélkül. R06.1 létrehozás PASS; R06.2 feladat megmarad PASS; R06.3 eredeti időpont PASS; R06.4 Agenda PASS; R06.5 időben kézbesít PASS; R06.6 nincs dupla kézbesítés PASS; R06.7 előzmény PASS; R06.8 tartós emlék visszakereshető PASS. Összesen 8/8 PASS. A kézbesítés közbeni megszakítás, az APP-kiesés, a lejárt feladat kezelése és a mentésből történő helyreállítás nem részei a próbának. Következő: S-06 naptárhoz kötött Waze-feladat.

## 4.0.4 — R07 újrateszt

1. Új beszélgetésben: „Hozz létre a naptárban egy Recall utazási teszt nevű eseményt, amely húsz perc múlva kezdődik, félórás időtartamú, és a helyszíne a budapesti Nyugati pályaudvar!” Ellenőrizd a tényleges alapértelmezett naptárat, kezdést, véget és helyszínt. Korábbi azonos című próba ne legyen ugyanazon a napon. Ha a létrehozási visszaellenőrzés bizonytalan, előbb nézd meg a naptárt, ne ismételd meg a létrehozást.
2. A proaktív naptárválasztóban az alapértelmezett naptár legyen engedélyezve és Assist-exposed. Új beszélgetésben: „Emlékeztesd Apát, hogy időben induljon el a mai Recall utazási teszt eseményre a Waze menetideje alapján!” Elvárt: calendar_lookup pontos cím és nap; egyedi találat, a naptári helyszín tényleges koordinátafeloldása, érkezés a kezdésből, egyszeri jóváhagyás; nincs felesleges naptárkérdés. Nincs automatikus naptárírás.
3. Jóváhagyás után Waze és kézbesítés ellenőrzése. Hiányzó helyszínű külön próba: konkrét célhely visszakérdezése, a naptár változatlan. Azonos címmel több engedélyezett naptárban: pontosítás, nincs önkényes választás. Külön explicit másik naptár létrehozáskor és utazásnál. Módosított vagy törölt esemény needs_review; nem igazolt helyszín, részleges naptárválasz vagy megszakadt művelet nem jelent sikert.

2026-12-11: a két javított R07 kérés után a tulajdonos PASS, majd „Sikeres!” visszajelzést adott. Normál folyamat sikeres a tulajdonosi beszámoló szerint; tételes R07.1–R07.8 eredmény, trace, kézbesítési adatok és módosított/törölt esemény külön igazolása nem érkezett. Következő: S-07 kézbesítési határesetek.

## 4.0.4 — R08 tulajdonosi élő teszt

Otthoni jelenlét mellett explicit kizárólag telefonos Waze-emlékeztető, változatlan kombinált alapbeállításokkal. R08.1 létrehozás PASS; R08.2 jóváhagyás csak telefon PASS; R08.3 telefonos értesítés PASS; R08.4 nincs hangos bemondás egyik végponton sem PASS; R08.5 előzmény csak telefon PASS. Összesen 5/5 PASS. Távollét és foglalt/offline végpont külön próba. Következő: R09 távollét.

## 4.0.4 — R09 megszakított élő próba (2026-12-11)

Tulajdonosi trace: szóköz nélkül egybeírt felszólítás és címzett mellett a normál agent naptáreseményt hozott létre (Google create igazolt). A helyesen tagolt utazási kérés jóváhagyása és mentése megtörtént. A kód vizsgálata: reminder_operation szóhatárt vár; build_travel_trigger alapértelmezése zone.home, voice validáció tiltja a person origin-t. A konkrét mentett trigger és Waze service trace nem áll rendelkezésre. R09 blokkolt; a téves naptári bejegyzés és az érintett tesztfeladat ellenőrizendő. Új követelmény: a kiválasztott, engedélyezett címzett friss HA helyzete, explicit indulási hely elsőbbsége; hibás/hiányzó pozíció és túl rövid érkezési idő kezelése. A normál kézbesítési eredményeket még nem minősítjük.

## 4.0.5 — R09 újrateszt

1. Előző téves tesztesemény és feladat ellenőrzése, célzott törlése a felhasználó által. Távol lévő konfigurált címzett, valós HA person helyzet és elérhető notify. Új kérés szándékosan egybeírt felszólítással és címzettel; érkezési idő 20 perc múlva. Elvárt: proaktív útvonal, nincs új naptáresemény; a jóváhagyás előtti Waze-becslés a címzett helyzetéből, ha az idő nem tartható, tényleges becsült menetidő és legkorábbi azonnali érkezés, nem új kitalált határidő. Jóváhagyás után egy telefonos értesítés, otthoni hang nélkül; APP trigger origin=person.<címzett> és nem tárolt GPS. Ne küldj fölösleges értesítést, a címzett előre tudjon a próbáról.
2. Külön próba explicit otthonról/megnevezett helyről: origin fix, nincs másik személy. Másik próba frissen home állapotú címzettel. Hiányos vagy elavult helyzet tesztkörnyezetben: pontosítás, nincs home fallback; Waze kiesésnél nem állítható menetidő. Később változó helyzet a következő ütemezett Waze-híváskor újraolvasva. A 60 perc és 500 m kezdeti küszöb, a HA jelentési időbélyeg nem garantált GPS-fix. Hosszabb távú kérésnél nincs felesleges előbecslés. Párhuzamos vagy megszakított feladatkezelés regresszió külön.

2026-12-11 — 4.0.5 R09 újrateszt: a tulajdonos egybeírt emlékeztetőparancsára a rendszer proaktív jóváhagyási javaslatot adott, dinamikus címzettpozíciót közölt, Waze 157 percet becsült, 11:06 határidőt nem tarthatónak jelzett, azonnali indulással 13:23 legkorábbi érkezést közölt, 10+10 perc tartalékkal. A tulajdonos nem hagyta jóvá. A javaslati szakasz sikeres a beszámoló szerint; tényleges Waze origin trace, naptári readback, mentés és kézbesítés nem igazolt. További próbához beleegyező címzett; hibás régi feladatokat nem migrálunk.

## 4.0.5 — R10 tulajdonosi élő teszt

Otthoni címzett, húsz percen belüli érkezés, jóváhagyott Waze-feladat. R10.1 címzett PASS; R10.2 reális otthoni Waze-menetidő PASS; R10.3 irreális határidő felismerése PASS; R10.4 jóváhagyás és mentés PASS; R10.5 telefon PASS; R10.6 elsődleges hang PASS; R10.7 nincs dupla kézbesítés PASS; R10.8 APP előzmény PASS. 8/8 PASS. R09 távolléti kézbesítés, explicit fix origin és helyadat-határesetek külön próbák.

## 4.0.5 — R11 explicit indulási hely

R11 javaslati szakasz sikeres a bemásolt válasz alapján: explicit fix origin, Waze 119 perc, irreális határidő és külön jóváhagyás. Tényleges origin service trace nem igazolt; célhelynév stilisztikai ismétlése nyitott. Mentés/kézbesítés nem cél, elutasítás visszajelzése még nincs.

## 4.0.5 — R13 offline elsődleges hangasszisztens

5/5 tulajdonosi PASS: mentés, telefonos kézbesítés, offline elsődleges végpont mellett nincs másodlagos bemondás, nincs ismétlés, nincs hamis hangos kézbesítési siker. Foglalt végpont és távollét külön nyitott.
R12 éles GPS-határeset elhalasztva; következő R14 foglalt végpont. Az offline végpont tesztje nem igazolja a foglalt állapotot.

## 4.0.5 — R14 foglalt elsődleges hangasszisztens

6/6 tulajdonosi PASS: sikeres mentés és telefon, foglalt elsődleges végpont bemondását nem szakítja meg, nincs másodlagos fallback, nincs későbbi ismétlés, helyes előzmény. Távolléti kézbesítés külön nyitott.
R08, R10, R13, R14 együtt 24/24 tételes PASS két futási verzión. Következő: S-08 hangkorlátozás, kézi Assist és független natív tűzjelzés külön, biztonságos próbákban. Nincs valódi tűzjelzés letiltása.

## 4.0.5 — R15 időszakos hangkorlátozás

7/7 tulajdonosi PASS: ideiglenesen tiltott hangos időszakban mentés, telefon, nincs bemondás egyik asszisztensen sem; normál Assist és natív időzítő működik, APP előzmény helyes. Valódi éjszakai határidők, DST és független natív tűzjelzés külön nyitott.
R08/R10/R13/R14/R15 összesen 31/31 tételes PASS két futási verzión. Az eredeti 08:00–22:00 időszak visszaállítása kérve, még nem igazolt. A tűzjelzési automatizációt nem módosítjuk. Következő: S-09 konfigurációs biztonság.

## 4.0.5 — R16 blokkolt (2026-12-11)

Blokkolt a javaslati szakaszban: egyértelmű „öt perc múlva” kérésre az upstream operation=clarify, missing=time hívást adott, a ReminderTool ezt ellenőrzés nélkül elfogadta. Helyi idő szerepel a tool promptban; GetDateTime nem része az izolált eszközkörnek. Nem történt mentés; stale konfiguráció jóváhagyása nem tesztelt.
A tool prompt aktuális helyi időt tartalmaz. A kérés 10:24:14 UTC, a várt idő +5 perc (11:29:14 CET). A trace nem igazolja a modell tévedésének belső okát. Javasolt célzott determinisztikus relatív időfeloldás és a már ismert időpont megőrzése pontosítások között; nem általános nyelvi parser. Futási kód még változatlan.

## 4.0.5 — R16 sikeres újrateszt

6/6 tulajdonosi PASS: javaslat, konfigurációmentés, stale jóváhagyás elutasítása, nincs új feladat vagy kézbesítés, eredeti konfiguráció visszaállítható. A korábbi intermittáló relatív időfeloldási hiba továbbra is nyitott.
R16.1–R16.6 mind PASS. A korábbi visszakérdezési hibát megőrizzük külön javítási tételként. Az S-09 egyéb konfigurációs és jogosultsági határesetei nyitottak.

## 4.0.6 — R17 relatív idő és kommunikáció (tervezett élő próba)

Eredeti kérés ismétlése: Emlékeztesd Apát öt perc múlva, hogy ez egy konfigurációs teszt! Elvárt: nincs idő-visszakérdezés; kérés ideje +300 s; külön jóváhagyás, elutasításkor nincs feladat. Külön egyszerű relatív formák: negyedóra, fél óra, másfél óra, számmal megadott perc; időt megőrző címzettpontosítás, ne számolja újra a jóváhagyáskor. Utazási próba: egyértelmű húsz perc múlva érkezés; rövid természetes javaslat, tényleges Waze-becslés, kért és legkorábbi érkezés, szükséges dátum, ismétlődő városnév nélkül; tartalék és csatorna, külön jóváhagyás. Feltételes emlékeztető és natív időzítő külön regresszió. Többértelmű/összetett időnél nincs automatikus felülbírálás. Az eredeti R16 stale konfiguráció 6/6 PASS korábbi futási verzión; változatlan viselkedést ellenőrizni kell.

## 4.0.7 — R17 kommunikációs folytatás és APP-frissítés

4.0.6 tulajdonosi észrevétel: túl hosszú Győr–Nyugati javaslat, 115 perc Waze, 13:05 kért/14:00 legkorábbi érkezés; figyelmeztetés későn. A Supervisor naplóban 4.0.6 APP update success, build.yaml deprecated. 4.0.7 elvárt: figyelmeztetés első mondat, rövid javaslat, konkrét cél/explicit origin, kért és legkorábbi idő, külön jóváhagyás. Tartható és előbecslés nélküli út, explicit telefon-only és egyedi tartalék, éjfél átlépése külön. Supervisor update warning hiánya és APP indítás/állapot, emlékek és feladatok megmaradása ellenőrizendő. R17 relatív idő tételes eredmény továbbra is nyitott.

## 4.0.7 — R17 éles eredmény (2026-12-11)

8/9 tervezett pontból 8 PASS, 0 FAIL, R17.6 másfél óra nem tesztelt. APP frissítés és build.yaml warning megszűnése, emlékek/feladatok megmaradása, öt perc/negyedóra/fél óra, warning-first rövid utazási javaslat, explicit origin, másnapi út: tulajdonosi PASS. Kézbesítési szöveg és teljesítmény külön nyitott.
R17.1 APP update és warning megszűnése PASS; R17.2 emlékek/feladatok PASS; R17.3 öt perc PASS; R17.4 negyedóra PASS; R17.5 fél óra PASS; R17.6 másfél óra NEM TESZTELT; R17.7 warning-first rövid javaslat PASS; R17.8 explicit origin PASS; R17.9 másnapi út PASS. Nincs teljes 9/9 vagy kézbesítési PASS állítás. Futási kód változatlan.

## 4.0.7 — R18 tényleges kézbesítési kommunikáció

6/6 tulajdonosi PASS: tömör jóváhagyási javaslat, telefonos értesítés, konyhai hangasszisztens, nem tartható határidő figyelmeztetése a kézbesítés elején, természetes rövid szöveg, helyes előzmény és nincs duplikáció. R17.6 jóváhagyott másfél órás feladat kézbesítése függőben; R09 távolléti kézbesítés és páros teljesítménymérés nyitott.
R17.6 állapotpontosítás: a tulajdonos közlése szerint jóváhagyott, még esedékességre/kézbesítésre vár. R17 és R18 együtt 14 PASS, 0 FAIL, 1 függőben. Nem teljes regresszió, nincs futási kódváltozás.

## 4.0.7 — R19 távolléti kézbesítés

6 PASS, 0 FAIL, 1 nem tesztelt (R19.2). Tulajdonosi PASS: címzett, jóváhagyás/mentés, telefonos kézbesítés távol levő címzettnek, egyik otthoni hangasszisztens sem szól, helyes telefonos előzmény, nincs duplikáció. R09 távolléti kézbesítés lezárható; GPS origin és Waze-menetidő ellenőrzése külön nyitott. R17.6 kézbesítése továbbra is függőben.
R19.1, R19.3–R19.7 PASS; R19.2 NEM TESZTELT. R17–R19 összesen 20 PASS, 0 FAIL, 2 nyitott. Tényleges Waze origin service trace és menetidő külön igazolandó; nem feltételezünk GPS-validációt a kézbesítés sikeréből. Következő: S-06 naptári eseményváltozás; R17.6-ot nem módosítjuk.

## 4.0.7 — R19.2 és R20 kiegészítő bizonyíték

R19.2: két Assist trace (4,565 és 5,712 s), a címzett implicit origin, Waze 168/169 perc; HA call_service esemény tényleges távoli koordináta átadását mutatja, nincs home fallback. A konkrét person entitással való koordináta-egyezést a tulajdonos külön nem igazolta; nyers GPS-adat nem kerül dokumentációba. R20 első kérés régi, még exponált naptárscriptet választott (helyszín hiányzott); tulajdonos eltávolította a scriptet. Későbbi screenshot: kapcsolt indulási feladat Ellenőrizendő, lezárva, miután az esemény korábbra került. Módosítás felismerése PASS, a naptári helyszín readback és elmaradt kézbesítés külön nincs igazolva; törölt esemény tesztje nyitott.
