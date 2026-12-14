## 4.1.0 — Dinamikus tájékoztatás, diagnosztika és regressziós javítások

- Az alpha.5–.10 ellenőrzött fejlesztései: APP teljesítménymérés, tömör nézet és TXT export, friss naptári/szenzoros tájékoztatás idő- és állapotvezérelt emlékeztetőben, aktuális memóriaérték, célzott naptár- és emlékeztető-routing javítások.
- Új normál és tájékoztató feladatoknál telefon + otthon elsődleges hangasszisztens, explicit telefonos kérés és csendes időablak tiszteletben tartásával. Függő élő feladat külön jóváhagyással visszavonható.
- H08: a feladatkezelő helyes kombinált kézbesítési címkéje.
- H09: tömör, élő forrásérték, természetes szenzormegnevezés, hőmérséklet egy tizedesre kerekítve; nincs új AI-hívás kézbesítéskor.
- H10: indulási/utazási emlékeztetők tényleges típus szerinti listázása; korlátozott elírástűrés kizárólag olvasási listakérésben.
- A Hybrid keresési kísérlet nem része a kiadásnak. Az APP slug, titkosított adatbázis, kulcs és HA config entry változatlan. Újratelepítés és adatimport nem szükséges.
- R31 15/15, R30.05–.09 tulajdonosi visszajelzések a ROADMAP-ban; H08–H10 új módosításainak élő ellenőrzése és kontrollált teljesítménymérés még szükséges.

## 4.1.0-alpha.10 — R30 regressziós javítások

- Pontosabb aktuális memóriaérték és szemantikai felülírás.
- Naptári eseménysorozat törlésének helyes útvonala.
- Egyetlen címzett természetes igen/nem megerősítése.
- Emlékeztetők listázásának javítása.
- Alapértelmezett telefonos és elsődleges hangos jelzés otthoni jelenlét esetén.
- Aktív emlékeztető revízióhoz kötött, külön megerősített visszavonása.

## 4.1.0-alpha.9 — Dinamikus naptári emlékeztetők javítása

- Az explicit emlékeztető-létrehozás elsőbbséget kap a naptári feldolgozással szemben.
- Dinamikus naptári tájékoztatásnál a megnevezett engedélyezett naptár, ennek hiányában a konfigurált alapértelmezett; hiányzó alapértelmezett esetén pontosítás. A nem engedélyezett explicit forrás elutasítása megmarad.
- Célzott útvonal- és naptárválasztási regressziós tesztek. Élő HA-elfogadás szükséges.

## 4.1.0-alpha.8 — Contextual Intelligence: aktuális tájékoztatás

- Kifejezett, egyszeri idő- vagy állapotjelzésnél egy kiválasztott, engedélyezett naptár napi programjainak és/vagy egy kiválasztott Assist-exponált numerikus szenzor értékének friss kiolvasása a kézbesítéskor. Ma/holnap a jelzés napjához képest, vagy konkrét ISO dátum.
- Meglévő címzett, jóváhagyás, natív esemény, egyszeri kézbesítés, telefonos alapértelmezés, kifejezett közös egyirányú hangos bemondás és csendes időszak szabályai. Nincs interaktív vagy utazási briefing; a normál emlékeztető és timer útvonal változatlan.
- A naptár jogosultsága és az Assist-exposure mentéskor és kézbesítéskor ellenőrzött; jogosultságváltozás blokkolja a kézbesítést. Legfeljebb 6 cím/időpont, további események száma; nincs leírás vagy helyszín. Sikertelen olvasás nem jelent üres naptárat. Szenzornál numerikus érték és mértékegység, nincs tetszőleges attribútum.
- APP és Lovelace a forrásokat és a napot is mutatja; a meglévő kézbesítési napló az elküldött szöveget tárolja. A kiválasztott adatok közös hangos közlését külön jóvá kell hagyni.
- Nincs új háttérfigyelő, AI-hívás a kézbesítéskor, memóriaadatbázis-változás vagy rangsorolási kísérlet. Legfeljebb egy naptárlekérdezés, 5 s timeout, meglévő soros kézbesítési zárolás. Élő HA-beszéd és kézbesítési elfogadás külön szükséges.

## 4.1.0-alpha.7 — Egykattintásos teljesítményjelentés

- Az alpha.6 még nem publikált kompakt felületére jelszóval védett, csak olvasó teljes UTF-8 TXT export. Minden mérési kategória, útvonal, tokenbontás, mintaszám és hibaszám, UTC időpont és verzió egy fájlban. Nem szükséges lenyitni a részleteket.
- Kizárólag numerikus diagnosztikai adatok, nincs beszélgetéstartalom, emlék, személyazonosító vagy hitelesítési adat. Nincs új háttérfeladat, AI-hívás, DB-írás, JavaScript. Export csak felhasználói kattintásra.

## 4.1.0-alpha.6 — Kompakt teljesítményoldal

- Négy összegző érték, fő műveletek egy táblázatban; a további idők, zárolások, útvonalak, tokenbontás és mérési tudnivalók natív, alapértelmezetten zárt részletekben.
- Mobilon kétoszlopos összegzés, a táblázatok saját görgethető régióban; sem JavaScript, sem automatikus frissítés. Minden korábbi mérőszám elérhető marad; üres minta nem nulla idő.
- AI-hívások: mért API-műveletek, hibás kísérletekkel együtt; token: szolgáltató által jelentett APP token. Kihagyási arány csak APP recall útvonalakra. Nem teljes Assist idő, nem bizonyított felesleges keresés.
- A mérőmechanizmus, AI-promptok, memória- és HA-logika változatlan. R26 9/9 tulajdonosi PASS; a vizuális és erőforrás/latency élő kapu nyitott.

## 4.1.0-alpha.5 — Performance & Diagnostics (új fejlesztési irány)

- A stabil 4.0.8 alapjáról, Hybrid motor, új modell vagy keresési változtatás nélkül.
- Teljesítmény menüpont a meglévő jelszóval védett APP Ingress felületen: átlag, medián, p95, maximum, műveleti darabszám, kivételek, meglévő tokenstatisztika és recall útvonalak.
- Műveletenként az utolsó 512 időminta, fix 12 műveleti címke és 7 útvonal. Összes darabszám indítás óta. Újraindításkor nullázódik. Nincs per-turn adat, szöveg, azonosító, tartós mentés, adatbázismigráció, új API-hívás, függőség, polling vagy háttérfeladat. Rendezés csak a diagnosztikai oldal megnyitásakor.
- APP-idők; nem a HA upstream, STT/TTS vagy teljes Assist idő. Átfedő időket nem összegezünk. Üres kontextus nem bizonyít felesleges keresést. Kezelt visszaesések külön számlálva.
- Kiadási kapu: azonos feltételű élő regresszió és teljesítmény-összehasonlítás, RAM/CPU és diagnosztika használhatósága. Nincs állított gyorsulás.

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

- Explicit természetes magyar emlékeztető-listakérések: aktív, lezárt, lejárt, nyugtázott és összes; naptári/időzítő/vegyes kérések útvonala nem bővül. Az aktív lista valódi és száraz tesztfeladatokat is visszaad, elkülönített státusszal. Csak olvasható, minimális adatok; beszélő nincs hitelesítve. Élő feladat hangos módosítása/törlése továbbra is tiltott.
- Emlékeztető tartalmára vonatkozó pontosabb szemantikai utasítás: a címzett neve, időzítés, létrehozási parancs és kézbesítési instrukció ne duplikálódjon. Kifejezett egyedi idézett szöveg és korábbi feladat változatlan. Élő AI-próba szükséges.
- Natív szolgáltatási hiba: szolgáltatásnév, eltelt idő és kivételosztály naplózva, nyers szöveg vagy személyes adat nélkül. Nyugtázás elfogadása/elutasítása elkülöníthető. Időzítés, kézbesítési szabály és újrapróbálkozás változatlan; az R02.8 oka nem bizonyított, a két közvetlen HA-próba PASS.
- R01 éles 10/10 PASS; R02 6/8 PASS, 2 PARTIAL. Stabil main 4.0.0 változatlan. A javító jelölt új CI-t és célzott élő próbát igényel.

## 4.0.0 — Proactive Intelligence és Lovelace Agenda

- Az alpha.32 futási logikája változatlan. Idő- és állapotvezérelt emlékeztetők, külön jóváhagyás, Waze-alapú dinamikus indulás, konfigurált címzettek, telefonos és jelenlétfüggő hangos kézbesítés, interaktív nyugtázás és halasztás.
- APP proaktív konfiguráció és feladatkezelés; aktív/előzmények nézet, 14 napos konfigurálható megőrzés, részletes szolgáltatáshívási eredmények. Reszponzív, csak olvasható, adminisztrátori Lovelace Agenda naptárakkal, címzett- és időszakszűréssel.
- Változatlan APP slug, SQLCipher-adatbázis, kulcs, 45 napos forgó napló és integrációs domain. A proaktív tároló külön, config entry szerint; a teszt és stabil APP adatai nem egyesülnek. Alapból kikapcsolt proaktív működés és kézbesítés. Mentés szükséges.
- Alpha.32 CI 48337997660 és a 4.0.0 csomag CI 48341944200 sikeres (677/677 Python teszt, JavaScript, Docker/import). A 2026.12.09-i alpha.28 élő Waze telefonos jelzés igazolt (34 perc, 11:36:07). A tulajdonos a mobilos és tabletes Lovelace-próbát visszaigazolta és jóváhagyta a főkiadást. A teljes élő regresszió, külön Waze+hang próba és páros teljesítménymérés továbbra sincs dokumentálva. Kiadási állapot és visszaállítás: docs/RELEASE_4_HU.md.

## 4.0.0-alpha.32 — Kompakt mobil/tablet Lovelace Agenda

- Sweet Home 3D és Custom Button Card dashboardhoz illeszkedő kompakt, lekerekített kártya, opcionális fekete fejlécű sötét megjelenéssel és HA-témával. Saját kártyaszélesség alapján 620 px-től mai/következő napok két oszlopban, keskenyen egy oszlop. Koppintással nyitható részletek, státuszjelzés, idők a jobb oldalon, csoportosított emlékeztetők láthatók zárt naptári részletek mellett is.
- Kezdeti elemszám 5 (1–30), további események gomb, görgethető lista max. 280 px (120–900 vagy 0), konfigurálható elrendezés és megjelenés vizuális szerkesztőben. Automatikus frissítéskor nyitott részletek és görgetés megőrzése. A színek és jelzések nem bizonyítják a kézbesítés átvételét.
- Nincs új adatforrás vagy AI/Waze-hívás; jogosultsági modell és az értesítési ütemezés változatlan. Alpha.31 CI sikeres; alpha.32 automatikus és tényleges mobil/tablet próba szükséges a főverzió előtt.

## 4.0.0-alpha.31 — Nabu Recall Agenda Lovelace-kártya

- Saját, csak olvasható Lovelace-kártya, natív HA hitelesített WebSocket lekérdezéssel. Csak admin felhasználó olvashatja az emlékeztetőket; külön config entry kiválasztása szükséges több engedélyezett példánynál. Nincs új adatbázis, nyilvános feladatvégpont, külső JS-függőség vagy AI-hívás.
- Kiválasztható naptárak, címzettek, időtartomány (1/7/14/30 nap), lezárt emlékeztetők és állapotvezérelt feladatok. Naptár és emlékeztető közös időrendben; csak egyértelmű, explicit naptári hivatkozás és egyező kezdőidő esetén csoportosít. Azonos időpontú független események külön maradnak. A Waze-érkezési határidő és tárolt terv elkülönül, nincs új útvonal-lekérdezés.
- A JS erőforrás egyszeri felvétele szükséges; vizuális konfigurációs szerkesztő, HA téma, automatikus frissítés és kézi újraolvasás. Hibás vagy nem elérhető forrás láthatóan jelzett, nem jelenik meg üres sikeres listaként.
- Alpha.30 CI sikeres; alpha.31 CI és élő Lovelace/HA ellenőrzés szükséges. A stabil main kiadást nem előzi meg automatikus éles publikálás.

## 4.0.0-alpha.30 — Aktív emlékeztetők és automatikus előzménykarbantartás

- Alapérték 14 nap a lezárástól; 7/14/30/45/90 nap vagy automatikus törlés nélkül (0), HA és APP beállításokban. Takarítás a proaktív működés indulásakor, beállításváltozáskor és naponta, az 500-as határ elérésekor létrehozás előtt is. Ugyanazon tárolózár védi a kézbesítést és a takarítást; csak lezárt feladat törölhető, a dátum nélküli vagy hibás dátumú előzmény megmarad. Száraz futás aktiválódott eredménye előzmény, nem élő kézbesítés. A lezárás későbbi nyugtázása újrakezdi a megőrzési időt. A 500-as összkorlát megmarad; friss előzményt vagy aktív feladatot nem törlünk helynyeréshez.
- Alapértelmezett aktív nézet és külön előzmények, korábbi összes nézet és lapozás megmarad. Lezárási idő és tárolt Waze-menetidő megjelenítése. Új kézbesítéseknél az eredeti HA szolgáltatásnak átadott szöveg, csatorna, entitás, időpont és beküldési eredmény kerül az előzménybe; az átadás nem igazolja az emberi átvételt. A régi üzenetekhez nem találunk ki utólag naplót. A részletes eredmény az aktuális kézbesítés lezárásakor mentődik; megszakított folyamatnál vagy korábbi halasztási körnél nem garantált. Külön tűzjelzési logika és Waze ütemezés változatlan.
- Alpha.29 fejlesztői CI sikeres; alpha.30 automatikus teszt és élő HA-próba szükséges.

## 4.0.0-alpha.29 — Telefonos és jelenlétfüggő utazási jelzés

- Alpha.28 élő teszt (2026.12.09.): 12:30-as érkezés, 34 perc Waze, 10+10 perc tartalék, 11:46-os indulás, telefonos kézbesítés 11:36:07. A Waze-számítás és ütemezés változatlan.
- Új, alapból kikapcsolt utazási bemondási kapcsoló a HA és APP beállításaiban. Új, külön mód nélkül kért utazási emlékeztető megerősítésében telefon és elsődleges hangasszisztens szerepel, ha engedélyezve van. A meglévő telefonos feladatok és az explicit csak telefonos kérések privátak maradnak. Utazási egyirányú voice feladatnál telefon is küldendő, és csak az elsődleges eszköz mondhat be, ha a címzett home, a hangablak engedélyezett és az eszköz idle/announce-képes; nincs második eszközre átváltás. A párbeszéd és egyéb feladatok útvonala változatlan.
- A telefon és a hangos beküldés egymástól elkülönített, bizonytalan műveletet nem ismétlünk. A telefon sikeres beküldését a hanghiba nem vonja vissza. A természetesebb utazási üzenet a strukturált útvonaltervből készül; a korábbi vagy egyedi szöveg megmarad kiegészítésként.
- Alpha.29 CI és élő teszt szükséges; a tűzjelzési külön automatizmushoz nem nyúl.

## 4.0.0-alpha.28 — Dinamikus utazási helyfeloldás és pontosítás

- Alpha.27 élő teszt: az interaktív hangos kérdés, nyugtázás és halasztás működik. Utazási kérésnél az AI összekeverte az érkezési és jelzési időpontot, ismételten kérdezett célállomást. Az utazási prompt és eszközséma az érkezési határidőt, alapértelmezett tartalékokat és Waze-számítást elkülöníti; az első pontosítás nem írható felül, a korábbi kérdés és válasz megmarad.
- Élő natív HA Waze próba: a szöveges célállomás hibát adott, ugyanaz a cél koordinátákkal négy érvényes útvonalat eredményezett (leggyorsabb 33,2667 perc). Új hangutasításos utazási feladatnál létező HA-zóna, explicit koordináta vagy az adott körben befejezett webes helykeresésből származó koordinátajavaslat szükséges. A keresésből származó helyhez eredeti megnevezés, feloldott helynév és forrás URL tartozik, az éles feladat helyét külön jóvá kell hagyni. A HA a keresés befejezését igazolja, nem a találat tartalmát; ez nem független geokódolási igazolás. Nincs új külső geokódoló API.
- A mentett koordinátákat használja a Waze útvonal-újraszámítás; a cím, esemény eredeti helyszíne és forrás megmarad. Koordináták tartomány- és formátumellenőrzése, hibás vagy kitalált közvetlen koordináta elutasítása. A webes keresés helyazonosításra való, nem menetidőforrás. Korábbi/admin útvonalak adatstruktúrája továbbra is olvasható; nincs automatikus migráció vagy háttérben geokódolás. Az APP feladatlista mutatja a feloldott helyet és koordinátákat.
- Alpha.27 CI: 646/646, Docker/import sikeres. Alpha.28 élő helyfeloldási, Waze ütemezési és kézbesítési tesztje még szükséges.

## 4.0.0-alpha.27 — Interaktív kézbesítési mód és természetes jóváhagyás

- Alpha.26 élő teszt: az állapotvezérelt hangos kézbesítés sikeres, de a „várj választ” kérést az AI egyszerű voice módnak értelmezte. A proaktív eszközleírás és prompt pontosan elkülöníti a telefonos, egyirányú hangos és választ váró párbeszédes módokat. Az explicit interakció elsőbbséget élvez az általános hangos megfogalmazással szemben; nincs automatikus csendes visszaminősítés, új AI-hívás vagy kulcsszavas kényszerítés. A szemantikai javulás élő tesztet igényel.
- Az ellenőrzött javaslatból készített természetes magyar visszaigazolás: lámpa fel-/lekapcsolása, kapcsoló be-/kikapcsolása, bináris érzékelő aktív/inaktív állapota. A kérésben szereplő, az adott entitáshoz ténylegesen beállított HA-alias használható; különben a valós név marad. Ismeretlen állapotérték változatlan. Az üzenet, időpont, címzett, utazási paraméterek és kézbesítési mód megmaradnak, nincs hozzáadott dupla mondatzáró jel.
- A teljes natív eszközstream befejezése után az igazolt, még nem mentett jóváhagyási javaslat determinisztikus szövege lezárhatja a fölösleges AI-iterációt. A külön, munkamenethez kötött felhasználói jóváhagyás, lejárat, konfigurációellenőrzés és egyszeri mentés változatlan. Hibás vagy nem teljes eszközeredménynél nincs gyors lezárás.
- Alpha.26 CI: 635/635, Docker/import sikeres. Élő sikeres száraz mentés: 5,81 s, mentés utáni visszaigazolás 4 ms. Alpha.27 CI, interaktív módválasztás és tényleges nyugtázás/halasztás élő tesztje külön szükséges.

## 4.0.0-alpha.26 — APP feladatkezelő kapcsoló és gyors visszaigazolás

- Az APP beállításszerkesztés kapcsolója megjelenik a HA opciós űrlapon; a közös kapcsolólista a megjelenítés és mentés forrása. Korábbi űrlapból hiányzó APP-kapcsoló esetén megőrizzük a meglévő állapotot. Új telepítésnél kikapcsolt, explicit engedélyezés szükséges. A többi kapcsoló mentési viselkedése és a kézbesítési védelem változatlan. Az angol Google Calendar kapcsoló fordítása javítva.
- Alpha.25 élő állapotvezérelt mentés: 25,85 s teljes intent-idő; két helyi eszközhívás összesen kb. 53 ms, mentés utáni upstream feldolgozás kb. 7,86 s. A HA 2026.12.1 natív stream-végpontján, kizárólag igazolt tesztfeladat-létrehozás, -módosítás vagy -törlés után közvetlen, naplózott visszaigazolással lezárható az upstream eszköziteráció. Minden valódi eszközeredmény megmarad. Nincs megszakított írás, hamis eszközeredmény vagy második mentés.
- Listázás, keresés, hibák, pontosítás, jóváhagyás, illetve a normál memória/naptár/Timer útvonal változatlan; ismeretlen HA stream-felületnél a korábbi működés marad. Nem változik az adatbázis vagy az eseményfigyelés.
- Alpha.25 teljes CI: 621/621, Docker/import sikeres. Alpha.26 CI és élő páros válaszidőmérés szükséges.

## 4.0.0-alpha.25 — Egységes címzettfeloldás

- Alpha.24 élő tesztben a helyes állapotfeltétel mellett az AI a címzett nevét adta át Person ID helyett. A meglévő pontos név/alias feloldó a feladatkezelő bemenetén is használható, idő-, állapot- és utazásvezérelt létrehozásnál.
- Hiányzó, nem konfigurált vagy kétértelmű címzettnél érvényes idő/állapotfeltétel esetén folytatható visszakérdezés, nincs mentés. A már igazolt idő/állapotfeltétel a meglévő rövid életű piszkozatban megmarad, mentés előtt ismét ellenőrzendő. Utazási címzett pontosítása a naptár/útvonal lekérdezése előtt történik.
- A piszkozat nem örökíthető át új önálló kérésbe, és a pontosított címzett vagy igazolt feltétel nem cserélhető le önkényesen. Éles kézbesítéshez továbbra is külön jóváhagyás szükséges.
- Általános sikertelen, lezárt műveletnél a teljes kérés megismétlését kérjük, nem kötött párbeszéd nélküli pontosítást. Nincs új adatbázis, háttérfolyamat, eszközvezérlési jogosultság vagy API-hívás a normál útvonalon.
- Alpha.24 CI: 607/607, Docker/import sikeres. Alpha.25 teljes CI és élő teszt külön ellenőrzendő.

## 4.0.0-alpha.24 — Eseményvezérelt emlékeztetők és párbeszédváltás

- Alpha.23 élő hangteszt: az állapotfeltétel ismételt időpontkérdést váltott ki, majd az önálló listázást a nyitott létrehozási piszkozat elnyelte. Az új, egyértelmű Recall-emlékeztető művelet a régi piszkozatot lezárja, a korábbi címzettet és jóváhagyást nem örökli.
- Csak létrehozási/módosítási körben elérhető, célzott, kizárólag olvasási entitáskereső a HA natív Assist-katalógusával (alias, terület, domain, pontos ID). Hívásonként legfeljebb 20 találat, körönként 4 keresés. A kiváltó entitást frissen ellenőrizzük; nem kell időpontot megadni állapotváltozáshoz.
- A proaktív eszközkészletben nincs natív ütemezés, naptármódosítás vagy eszközvezérlés. A bizonytalan vagy más jellegű válaszokat továbbra sem engedjük automatikusan a normál ügynökhöz; „mégsem” lezárja a piszkozatot.
- A Hermes forrásában ellenőrzött szűrt keresési és párbeszéd-megszakítási elvek alkalmazása, új futtatókörnyezet és új adatbázis nélkül. A normál memória/naptár/Timer útvonal nem változik. Nincs új háttérfigyelés.
- Alpha.23 CI: 591/591 teszt, Docker/import sikeres. Alpha.24 teljes CI és élő teszt külön ellenőrzendő.

## 4.0.0-alpha.23 — Proaktív pontosítás elkülönítése

- Élő alpha.22 tesztben a fel nem ismert címzettválasz a natív HA schedule_command útvonalra kerülhetett. A függő pontosítás és jóváhagyás minden válasza a Recall határán belül marad; lejárt, eltérő munkamenetű vagy kikapcsolt kérés nem folytatható a normál ügynökkel.
- Konfigurált, létező Person megjelenített neve és explicit HA-aliasai használhatók, magyar toldalékokkal. Ismeretlen vagy kétértelmű név esetén választható címzettek, nincs automatikus személyazonosítás. Igazolt címzett megőrzése további pontosításkor.
- A természetes pontosítás nem igényli a „pontosítás” előtagot. A tényleges párbeszédválasz és a munkamenet megőrzése; külön jóváhagyás továbbra is szükséges élő kézbesítéshez. Függő párbeszédet „mégsem” zárja le; önálló natív Timer és eszközvezérlés változatlan.
- Alpha.22 jelölt CI: 576/576, Docker/import sikeres. Alpha.23 CI és élő megismétlés szükséges. Nincs éles kiadás, nincs adattárváltozás.

## 4.0.0-alpha.22 — Elkülönített teszttelepítés

- Kifejezett --test kapcsoló a 4.0 alpha integráció telepítéséhez; előkészített fájlcsere, telepítési zárolás, sikertelen csere esetén visszaállítási kísérlet.
- A meglévő állandó teszt APP csatorna megőrzése; külön adatbázis, kulcs, token és teszt konfiguráció. Egy HA Core alatt csak egy integrációkód-verzió.
- Magyar teszttelepítési, rollback és élő regressziós jegyzőkönyv. Az APP súgója jelzi a fejlesztői státuszt.
- Alpha.21 teljes CI sikeres. Alpha.22 CI és élő teszt külön ellenőrzendő; nincs éles telepítés.

## 4.0.0-alpha.21 — Stabilizálás II.

- AI-eszközlista újraépítése az izolált emlékeztető körök határán, párhuzamos vagy lejárt eszközhívások kizárása. Tesztfeladat módosítása és törlése pontos revízió alapján.
- Csak függő utazási feladathoz kapcsolt naptárak változásjelzéseinek figyelése; korai ellenőrzés Waze-lekérdezés nélkül, ismételt naptárellenőrzés kézbesítés előtt.
- Tíz másodperces APP WebSocket kapcsolatfelépítési időkorlát. Új funkció vagy adattár nincs.
- Alpha.20 teljes CI: 559 teszt, Docker-build, import sikeres. Alpha.21 végleges CI és élő HA teszt külön ellenőrzendő.

## 4.0.0-alpha.20 — Stabilizálás I.

- Proaktív feladatok szigorú, atomi fájlmentése, lemezhiba továbbadása. A meglévő tárolási hely és v1 fájlformátum változatlan. Sérült vagy újabb formátumú fájl nem írható felül.
- A proaktív komponensek inicializálási és leállítási hibáinak elszigetelése a normál beszélgetéstől; sikeres mentés utáni frissítési hiba nem minősül sikertelen mentésnek.
- Kézbesítési versenyhelyzetek, leállítás, megszakadt kézbesítés és elavult Waze-becslés kezelése. Bizonytalan kézbesítés nem ismétlődik automatikusan.
- Natív Timer parancsok kizárása a memóriamódosításból és közvetlen memóriavisszakeresésből.
- Valódi fájlrendszeres, szimulált HA-végrehajtási és regressziós tesztek. Alpha.19 teljes CI sikeres; alpha.20 végleges CI és élő HA-ellenőrzés külön szükséges.

## 4.0.0-alpha.19 — APP feladatkezelő

- Élő, lapozható HA-feladatlista, állapotszűrés, címzett, értesítési mód, időpont és halasztások megjelenítése.
- Várakozó feladat üzenetének szerkesztése, időzített feladat átütemezése helyi dátum/idő választóval. Óraátállítási kétértelmű időpont nem menthető.
- Visszavonás, kézi nyugtázás és lezárt feladat végleges törlése megerősítéssel, feladatrevízió-ellenőrzéssel. Folyamatban lévő kézbesítés nem módosítható.
- A meglévő APP konfigurációs kapcsolatot használja, nincs második adattár. Új feladat létrehozása és utazási útvonal módosítása még nem az APP-ban történik.
- Alpha.18 teljes CI sikeres (48010078565). Alpha.19 végleges CI és élő HA/Ingress ellenőrzése külön szükséges.

## 4.0.0-alpha.18 — Nyugtázás és halasztás

- Kezdeményezett emlékeztetőknél natív assist_satellite.ask_question válaszkezelés; a válasz a konkrét kézbesítéshez tartozik, nincs új AI-hívás.
- Tartós nyugtázás és ugyanazon feladat átütemezése 1–120 perccel, legfeljebb háromszor. Az utazási feladatoknál egyelőre csak nyugtázás.
- Az APP állapotnézete kezeli a nyugtázott feladatokat. A Timer és az általános Assist útvonal változatlan.
- Alpha.17 teljes CI sikeres (47919392158). Alpha.18 célzott tesztek hozzáadva; végleges CI és élő HA/ESPHome teszt külön ellenőrzendő.

## 4.0.0-alpha.17 — Hangutasításos utazási feladatok

- Jóváhagyható utazási feladat rögzített címmel vagy HA-zónával, érkezési idővel vagy pontos, engedélyezett naptári eseménnyel. A Waze menetidő az induláshoz közel frissül, nem a modell találja ki.
- Közös vagy eseményenként megadott időtartalék; mentés előtt naptári és konfigurációs újraellenőrzés.
- A régi személyprofil-változó javítása a tényleges útvonal-kiértékelésben. Natív Timer parancsok kizárása a proaktív útvonalból.
- A hangutasításos GPS-indulás, nyugtázás, halasztás és az élő HA/ESPHome ellenőrzés még nincs kész. Alpha.16 teljes CI sikeres; alpha.17 első teljes CI sikeres (47919127521), a végleges commit CI-je külön ellenőrzendő.

## 4.0.0-alpha.16 — Jóváhagyott hangutasításos emlékeztető

- Időpont- és állapotváltozás-alapú tényleges emlékeztetők létrehozása külön, determinisztikus jóváhagyással, ha a kézbesítés engedélyezett.
- Rövid életű, egyszer használható, beszélgetéshez kötött javaslat; a mentés előtt újraellenőrzött HA-konfiguráció és célpont. Az igen válaszhoz nincs új AI-hívás.
- Alapértelmezett telefonos értesítés; hangos bemondás vagy kezdeményezett párbeszéd explicit kérésre és megerősítéssel. A meglévő éles feladatok hangos szerkesztése, utazási hangutasítás, nyugtázás és halasztás még nincs implementálva.
- Alpha.15 teljes CI: 502 unit teszt, Docker-build és konténerimport sikeres (47916715823). Alpha.16 végső CI és élő HA-tesztek ellenőrzendők.

## 4.0.0-alpha.15 — Központi APP beállításszerkesztő

- A HA-ban külön engedélyezhető, a HA által kezdeményezett WebSocket-kapcsolat a meglévő hitelesített Recall bridge-en. Csak a proaktív beállítások olvasása és módosítása; nincs általános HA service-hozzáférés.
- Jelszó- és CSRF-védett szerkesztő, élő HA-entitásválasztás, beállításrevízió-ellenőrzés, explicit mentés. Megváltozott értesítési útvonal csak kikapcsolt kézbesítéssel menthető.
- Külön HA-konfigurációs adatbázis nem létesül. A HA options flow is ellenőrzi a közben módosult beállításokat.
- A kikapcsolt proaktív mód nem lép be az emlékeztető útvonalba. A korábbi regressziós tesztkörnyezet és a 4.0 verzióellenőrzések hozzáigazítása.
- Az első 11 új beállítási teszt eredménye igazolt a GitHub Actions 47915976246 futásában. A teljes végleges alpha.15 CI és élő HA/Ingress teszt eredménye külön ellenőrzendő. Éles telepítésre még nem kész.

## 4.0.0-alpha.14 — Proactive Intelligence állapotoldal

- Új, jelszóval védett, csak olvasható APP Web UI menüpont.
- Hitelesített HA-pillanatkép a beállításokról, az értesítési célpontokról és az összesített feladatállapotokról. Nincs feladatszöveg, GPS-koordináta, jelszó vagy API-kulcs a pillanatképben.
- Memóriában tárolt, időbélyeggel jelölt nézet; öt perc után elavultsági figyelmeztetés. Az APP újraindítása után HA-frissítés szükséges.
- Izolált validációs/megjelenítési teszt: 10/10 PASS; a tesztelt fájlok Git blob azonosítói egyeznek. Élő HA–APP, Ingress, Docker és teljes regressziós teszt még szükséges.
- Kizárólag fejlesztői ág, éles frissítésre nem kész. A meglévő APP slug miatt külön tesztkörnyezet és mentés szükséges.

## 3.4.0 — 2026-12-06 (fő kiadás)

- Az alpha.7 futási logikája változatlan. Közös HTTP session, kötegenkénti zárolás, hibás tanulási válasz újrapróbálása, Fast Path, visszaigazolt történeti memóriaműveletek figyelembevétele.
- Változatlan APP slug, adatbázisséma, titkosítás, Calendar Engine és integrációs domain. Frissítés előtt HA-mentés szükséges.
- Alpha.7 CI 432/432, Docker/import PASS (47632942535), célzott élő teszt 7/7 PASS. Alpha.6 teljes teszt 29/32 PASS. Teljes alpha.7 regresszió és kontrollált páros mérés még nyitott; tulajdonosi jóváhagyással kiadott változat.
- Visszaállítás: stable-3.3.0-before-3.4.0 és frissítés előtti HA APP-mentés. A fejlesztői csatorna alpha-3.3.0-3 változatlan.

## 3.4.0-alpha.7 — visszakeresési műveleti bizonyíték

- A meglévő naplójelöltekből a keresőkifejezésre illeszkedő, visszaigazolt törlési/módosítási beszélgetések külön kontextusban megmaradnak akkor is, ha a szemantikai kiválasztó kihagyja őket.
- A meglévő AI-visszakeresési prompt és a repo memóriaszabály a későbbi műveletek elsőbbségét tisztázza. Nincs új API-hívás, adatbázisséma, kérdésfelismerő regex vagy Calendar Engine változás.
- Korlát: lexikális illesztés és meglévő jelöltlista, nem teljes körű szemantikai törlési garancia; a végső modell értelmezése szükséges. A naplóban nem szereplő vagy eltávolított művelet nem rekonstruálható.

## 3.4.0-alpha.6 — szűk élő HA Fast Path

- Közönséges helyiségnévvel megadott, önálló világításkapcsolás és jelen idejű hőmérsékletkérdés kihagyja az APP memória-AI hívásait. Az eredeti HA kérés és élő eszközvezérlés változatlan.
- Zárt, általános helyiségnévlista; egyedi nevek, birtokos, vegyes, történeti és ütemezett kérések változatlan szemantikai útvonalon. Nincs új prompt, adatbázis vagy Calendar Engine változás.
- Élő szemantikai és teljesítményteszt szükséges; a szabály nem igazolja az entitás létezését.

## 3.4.0-alpha.5 — magyar kérdőszavak és időablak

- A milyen/mik kezdetű, írásjel nélküli kérdéseket az automatikus tanulás előszűrője is felismeri. A naplózás megmarad; a kérdés-válasz útvonal nem változik. A milyen kezdetű felkiáltásokat is konzervatívan kihagyja.
- A journal_window naiv tesztóráját budapesti helyi időként kezeli; explicit UTC és 23/25 órás DST tesztek. A futó rendszer alapértelmezett időablaka nem változik.

## 3.4.0-alpha.4 — egyszerűsített tanulási hibakezelés

- Hibás JSON vagy hiányzó/hibás operations lista esetén a tanulás sikertelennek számít, a függő rekordok megmaradnak a következő próbára. Érvényes üres lista továbbra is sikeres.
- Nincs új adatbázisoszlop, automatikus rekordelkülönítés vagy további AI-hívás. Tartósan hibás válasz továbbra is feltarthatja a tanulási sort; tényleges előfordulás alapján vizsgálandó.

## 3.4.0-alpha.3 — kötegenkénti zárolás

- A háttértanulás a teljes sor helyett egy legfeljebb 12 rekordos köteg alatt tartja a közös lockot. A kötegen belüli AI-hívások és az atomi írás változatlanok; a várakozó memóriaparancsok és karbantartás két köteg között sorra kerülhetnek.
- Javítva a literális backslash-n a vegyes memóriaparancs utáni promptban.
- Nem vezetünk be párhuzamos, elavult snapshotból író tanulást. Egy köteg hálózati ideje továbbra is blokkolhatja a memóriaparancsot.

## 3.4.0-alpha.2 — közös HTTP kapcsolat

- APP: újrahasznált aiohttp ClientSession, kérésenként változatlan total timeout, cookie-k tárolása nélkül. Leállításkor a tanuló feladat megszakítása és session lezárása. A promptok és a memóriadöntések változatlanok.
- R01 részleges referencia után: élő összehasonlítás szükséges; gyorsulás még nem igazolt.

## 3.4.0-alpha.1 — mérési referencia

- Kizárólag monotón időmérés és számszerű API usage naplózás; változatlan prompt, HTTP session, timeout, lock és adatbázis.
- NR_PERF és NR_USAGE címkék; nincs kérdésszöveg, azonosító vagy kulcs a mérési sorokban.

## 3.3.0 — 2026-12-05 (fő kiadás, APP és HA-integráció)

- A tesztelt alpha.4 futási logikája változatlan, mindkét komponens 3.3.0; stabil APP stage, eredeti repository-identitás.
- Aktív HA-kontextus célzott ideiglenes maszkolása igazolt elavult értékekhez; szemantikai javaslatok a meglévő retrieval-hívásból, rövid aktív előzményekkel. Történeti válaszok elkülönítése aktuális tulajdonlási kérdéseknél.
- Tanulási forrásazonosítás, aktuális tulajdonlási védelem, naptár/memória útvonal és relatív dátumjavítás. A 3.2.0 naptárfunkciói megmaradnak.
- Egyenkénti hangos tartósemlék-törlés, változatlan titkosított adatbázis, kulcs, slug és integrációs domain. Külön teszt APP megőrizhető.
- Alpha.4: 414/414 automatizált teszt, Docker/import PASS; 29/29 tulajdonosi élő HA-teszt, észlelt gyorsulás. Objektív páros teljesítmény- és nagy mintás szemantikai mérés nincs; tulajdonosi jóváhagyással kiadott változat.
- README, APP DOCS, prompttérkép, QA és fejlesztői átadás aktualizálva.

## 3.3.0-alpha.4 — 2026-12-05 (kísérleti jelölt)

- Szemantikai maszkolási javaslatok a meglévő visszakeresési hívásban, maximum 12 rövid aktív üzenet; ellenőrzött indexek és eredeti ChatLog visszaállítása. Történeti válaszok elkülönítésének szűk kísérlete. Élő HA mérés még szükséges.
- Ellenőrzött régi értékek célzott, ideiglenes maszkolása az aktív HA kontextusban, kizárólag aktuális tényekre szűkített visszakeresésnél. Eredeti napló, eszközhívások és aktuális kérés megőrzése.
- Szűk kísérlet: parafrázisok, általános helylekérdezések és új beszélgetésben előhívott történeti tények még nem garantáltan kezeltek. Élő szemantikai mérés szükséges.

## 3.3.0-alpha.3 — 2026-12-05 (HA tesztjelölt)

- A közvetlen memóriaválasz csak a tényleges visszaigazolást teszi a HA ChatLog-ba; a bridge nyers módosítási rekordja nem kerül automatikusan a HA feliratkozókhoz.
- A tartós tények visszakeresése, a korábbi napló és az ellenőrzött memóriaműveletek változatlanok. A kontextus szemantikai hatása élő HA tesztet igényel.
- Magyar nyelvi minőségi kapu és külön természetes párbeszédkorpusz. A korábbi naptárjavítások megmaradnak.
- Adatbázisséma változatlan; külön teszt APP. Nem stabil kiadás.

## 3.3.0-alpha.2 — 2026-12-05 (fejlesztői kiadás)

- Egyértelmű angol relatív naptárnapok normalizálása.
- Közvetlen válaszok rögzítése a HA aktív ChatLog objektumában.
- Ellenőrzött módosítási és törlési hatások átadása az aktív kontextusnak.
- Adatbázisséma változatlan; szemantikai és teljesítményellenőrzés még szükséges. Nem stabil kiadás.

## 3.3.0-alpha.1 — 2026-12-05 (HA-integráció és APP)

- Naptár és memória útvonalválasztás javítása (MA-05).
- Tanulási kötegenként ellenőrzött, emlékenkénti forrásazonosító (MA-02).
- Egyértelmű aktuális tulajdonlási kérdések elkülönítése a naplótól (MA-06).
- Adatbázisséma, titkosítás és 45 napos napló változatlan.
- Kísérleti kiadás, éles ellenőrzés szükséges.

## 3.2.0 — 2026-12-02 (hivatalos HA-integráció; APP 3.0.1)

- A 3.0.0 ALFA óta végzett fejlesztések összefoglaló fő kiadása, az élesben ellenőrzött alpha.2 futási kódjával.
- Közös CalendarEngine, friss közvetlen napirendi lekérdezések, automatikus naptárválasztás, opcionális Google API és ismétlődő sorozatok kezelése.
- Írási zárolás, hatókör- és jogosultságellenőrzés, sorozattörlési megerősítés, ETag és bizonytalan sorozatkettéválasztás utáni visszaolvasás.
- Az APP 3.0.1, adatbázis, kettős memória és HA OpenAI Instructions változatlan. A dokumentáció aktualizálva.
- Éles alpha.2 ellenőrzés: 8/8 célzott sorozatkezelési teszt; az általános 41-es tesztsorozatból a felhasználó egy téves AI-területazonosítást jelzett. A teljes SQLCipher-regresszió külön ellenőrzendő. Nem minden Google-eseménytípus és RRULE támogatott.

## 3.2.0-alpha.2 — kísérleti HA-integráció

- Az első eredeti alkalomtól a kiválasztott sorozat közvetlen módosítása; teljes törlésnél a megerősítés megmarad.
- Sorozatkettéválasztás: szemantikus RRULE-ellenőrzés, bizonytalan POST/PATCH után pontos ID szerinti GET, szükség esetén a véges régi sorozat alkalmainak ellenőrzése.
- Nincs automatikus ismételt írás vagy bizonytalan visszagörgetés. HTTP-státusz naplózása azonosítók és személyes adatok nélkül.
- Az APP és a memória változatlan.

## 3.2.0-alpha.1 — kísérleti HA-integráció

- Közös CalendarEngine, változatlan eszköznevek és memória.
- Egyértelmű esemény esetén automatikus naptárválasztás.
- Opt-in Google egyedi eseménylétrehozás: egy POST, bizonytalan eredménynél pontos ID szerinti GET.
- Ismétlődő létrehozás és natív HA műveletek korábbi útvonala megmarad.

## 3.1.0-beta.9 — HA-integráció

- Havi és név szerinti naptárlekérdezések bővített magyar nyelvi felismerése.
- Naptár/memória útvonal javítása a HA-integrációban; a szerver változatlan.
- A beta.8 írási védelme változatlan.

## 3.1.0-beta.8 — HA-integráció

- Egy kéréshez egy művelettípus; a hibás paraméterek korrigálhatók, más műveletre váltás nem engedélyezett.
- Hatókör-eltérés és hiányzó sorozattörlési megerősítés után további írás tiltott ugyanabban a kérésben.
- Az írási foglalás továbbra is közvetlenül a tényleges módosítás előtt történik.

## 3.1.0-beta.7 — HA-integráció

- Egyértelmű helyi időpontok normalizálása az esemény módosításakor; óraátállítási bizonytalanság elutasítása.
- Írási foglalás a tényleges szolgáltatás/provider művelet előtt; hibás előkészítés javítható, bizonytalan írás nem ismételhető.
- Sikeres korrigált írás után a korábbi hiba nem írja felül a választ.

## 3.1.0-beta.6 — HA-integráció

- Telepítő engedélyezett beta ágai és verzióellenőrző tesztek frissítve.
- A naptári period sémaparaméter opcionális, egyértelmű hiányzó érték normalizálása az eszközben. Két további eszközszintű regressziós teszt.
- APP és AI-utasítások tulajdonjoga változatlan.

## 3.1.0-beta.5 — HA-integráció, fejlesztési ág

- A hiányzó naptári `period` paraméter egyértelmű dátum, teljes tartomány vagy cím alapján normalizálható.
- Konkrét nap és önálló név szerinti eseménykeresés közvetlen, friss lekérdezéssel; nevesített kéthónapos keresés támogatása.
- Dátummal azonosított naptári eseményművelet elkülönítése a memóriaműveletektől, bővített frissesség-ellenőrzés.
- Öt új offline regressziós teszt; futtatási eredmény még nem igazolt.
- APP, adatbázis, Google Calendar írási mechanizmus és HA OpenAI Instructions változatlan. A naptári és Nabu-specifikus AI-utasítások továbbra is a repóban vannak.
- Éles HA-ellenőrzés szükséges. Visszaállítási alap: `beta-3.1.0-4-baseline`.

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

Az 1.1.9 / 1.0.11 és korábbi verziók részletes dokumentációja a Git korábbi commitjaiban, valamint a [fejlesztési történetben](../HISTORY.md) található. Ez az aktív fájl kizárólag az aktuális főverzió kiadási megjegyzéseit tartalmazza, hogy ne legyenek megtévesztő „jelenlegi” verzióhivatkozások.
