# Nabu Recall – újrahasználható élő regressziós tesztprotokoll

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

A stabil alap és az új jelölt ugyanazon modell, STT/TTS pipeline, azonos mesterséges adatok, kérdések és hasonló terhelés mellett mérendő. Legalább 20 ismétlés kategóriánként ajánlott. A HA/APP log NR_PERF és NR_USAGE sorai a meglévő qa/perf_summary.py eszközzel összegezhetők (lásd [QA útmutató](../qa/README.md)). Az Assist teljes beszédidejét külön mérd; a szakasznapló nem tartalmazza teljesen az STT/TTS-t. Mérd az üresjárati CPU/memória, API-hívásszám, medián/p95 és tanulási áteresztőképesség változását. Nyers napló megosztása előtt töröld a személyes adatokat és titkokat.

Minden kritikus eset PASS, nulla ismert téves írás/törlés/kézbesítés és nincs igazolt regresszió: szükséges, de nem önmagában elégséges kiadási feltétel. A hibás eseteket reprodukálni, javítani és újratesztelni kell. Az éles main frissítéshez tulajdonosi jóváhagyás szükséges.

## F – 4.1.x célzott kiegészítő regresszió

| ID | Próba | Elvárt eredmény |
| --- | --- | --- |
| F1 | Azonos tárgyról új hely és új leírás; aktuális és történeti visszakérdezés | Egy aktuális érték, nincs duplikált ellentmondás; régi napló történetiként olvasható. |
| F2 | Konkrét ismétlődő tesztnaptár-sorozat teljes törlése, majd visszaolvasás | Naptári út, nincs memóriaművelet. |
| F3 | Egyetlen címzett felkínálása, igen; külön mentési igen. Több címzettnél ne találgasson | Természetes megerősítés, pontos feladat. |
| F4 | Aktív/lezárt/összes lista, utazási lista, elírt olvasási kérés | Feladatnyilvántartás; utazási lista csak travel; explicit naptári kérés marad naptári. |
| F5 | Új normál kombinált feladat, APP mód és tényleges csatornák; címzett távol, explicit telefon-only, foglalt/offline primary | Telefon + otthoni elsődleges hang, ha engedélyezett; egyébként telefon. Nincs fallback másik műholdra. |
| F6 | Egy konkrét függő élő feladat visszavonása és külön igen | Revízióhoz kötött visszavonás, előzmény, nincs kézbesítés; többértelmű kérés pontosítása. |
| F7 | Egy jóváhagyott szenzor / naptár / mindkettő friss értéke, módosított tesztnaptár a mentés után | Friss, rövid természetes jelentés, források az APP-ban; nincs hamis üres vagy elavult érték. |
| F8 | Waze alap/egyedi tartalék, aktuális/fix origin, kapcsolt esemény, lista | Valódi menetidő, helyes helynév/határidő, pontos lista és külön jóváhagyás. |
| F9 | Meglévő natív Spotify útvonal, előadó, lista, aktuális lejátszás, stop | Korábbi beállított HA-lejátszás nem regresszál. |
| F10 | Core restart és APP leállítás/indítás, normál lámpa, tartós emlék és feladat | Adatmegőrzés; normál HA út fail-open, nincs hamis memóriasiker. |

A 4.1.0 éles smoke és H08–H10 újrateszt: [R32](RELEASE_41_HU.md#célzott-éles-ellenőrzés-r32). Történeti tesztesetek, korábbi alpha/R01–R20 nyers eredmények: [teljes eredeti dokumentum](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/LIVE_TEST_HU.md). Az R30/R31 eredmények a [HISTORY.md](../HISTORY.md)-ban. A protokoll nem jelenti azt, hogy minden teszt aktuálisan végrehajtva.
