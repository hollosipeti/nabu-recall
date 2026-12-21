# Nabu Recall — korábbi fejlesztési történet / Previous development history

Ez **történeti archívum**, nem a jelenlegi telepítési útmutató. A korabeli állítások (például titkosítatlan SQLite) a régi kiadásokra vonatkoznak. Az aktív MAIN kiadás állapota a [README](README.md) és [státusz](docs/STATUS_HU.md) fájlban olvasható. A korábbi ágak nevei és kiadási adatai kizárólag a történeti tapasztalatokhoz tartoznak.

## 2026. december 21. – Részleges és többsoros elfelejtés, helyi fejlesztés

A `fix-memory-scope` alapja a `main` be11841. Csak az APP változott (4.2.3-alpha.1). Az integráció 4.2.1, a telepítő továbbra is csak a main ágat fogadja el. Nem készült telepítés, kiadás vagy élő modellmérés.

**Bizonyíték és ok.** A korábbi F007 esetben a rendszer elutasította a kérést. A fejlesztői reprodukcióban a sárga szín és a garázs alsó polca egyetlen #2 sorban volt. A hely elfelejtésekor a teljes sor eltűnt, a #1 sértetlen maradt. A helyes színválasz forrása nem ismert. A csavarhúzó törlés előtti felosztását nem mértük. A Python a törlési szándékra kizárólag egyetlen DELETE-et fogadott el. Így a helyes részleges UPDATE elbukott, az érvényes azonosítóval javasolt téves teljes törlés átment. A candidate-4.2.2 (11c91d1) sorrendtartó rövidítési ellenőrzését szigorítottuk. Önmagában a rossz részletet is engedte eltávolítani. A két alapverziót ellenőrző frissítési segéd támogatását is átvettük.

**Védelem.** A modell külön adja meg a célt, hatókört, érintett azonosítókat, eltávolítandó adatok számát és a soronkénti műveletet. Törlési vagy kizárólagos megtartási tervnél ugyanaz a modell egy második kérésben, az első válasz ismerete nélkül határozza meg az elvárt eredményt. A Python ellenőrzi az egyezést, a tárolt szóalakokat, a megőrzött szöveg sorrendjét, az azonosítókat és a változás előtti értékeket. Hiányos, ellentmondó vagy túl sok találatot adó törlési kéréskor pontosítást kér. A mentés és törlés közös SQLCipher-tranzakcióban történik. A történeti használatra jelölt fordulók azonosítóját, idejét és lenyomatát az új historical_only segédtábla tárolja a napló megőrzési idejéig. A régi táblákat nem kell átírni. A visszavont forrás kihagyható az aktuális keresésből, az elliptikus mentésből és a tanulásból újraindítás után is. Az új közlés újra tanulható.

**Kísérletek.** A változatlan kód 460 meglévő próbája átment. Az első 14 célzott tesztből 12 elbukott (13 hibajelzés az alpróbákkal). A hiba érintette a részleges, együttes és vegyes műveleteket, a pontosítást, a téves célazonosítót és a teljes törlést. A megszakítási tesztben a régi út el sem érte a második írást. Az első javítás után 13/14 átment, de a függő naplóforduló újra megtanította a törölt helyet. Ez indokolta a tartós forrásjelölést. További próbákban egy sima mentési UPDATE megkerülte a rövidítés ellenőrzését, és egy félbeszakadt törlési parancs a tanulóhoz jutott. Mindkét utat lezártuk. Az összes explicit kérés kiszűrése a bevásárlólista kezelőjének jogos mentését is megakadályozta (491/492). A szűrést törlési parancsokra szűkítettük, a háttértanuló DELETE műveletet nem hajthat végre. A meglévő hídtesztek modellhelyettesítői az új tervformátumot adják, az eredményellenőrzések megmaradtak.

**Ellenőrzés.** 492 PASS, 0 FAIL, 0 SKIP, ebből 32 új SQLCipher-próba szimulált modellválaszokkal. A korábbi 14 QA-eset változatlan. Az M01–M10 mondatok Q004–Q013 azonosítóval szerepelnek. M03, M04 és M10 esetén a válaszadóhoz jutó adatot teszteltük, a tényleges választ nem. A fordítás, a helyi Docker-build és az APP-import sikerült. A 4.1.0 (d12d2d9) és 4.2.0 (be11841) kódjával előállított lezárt és WAL-adatbázisok mindegyikében 252/252 tartós sor, napló, archívum, karbantartási előzmény, kulcs és beállítás megmaradt. Az újraindítás és írás is sikerült.

**Korlátok.** A két döntés azonos modell közös tévedését is tükrözheti. A program nem bizonyítja önállóan, hogy a megmaradt szöveg szemantikailag helyes. Egyazon szóalak és szógyök nem azonosít hitelesen személyt. A 120 releváns és 40 friss sorból álló keresési ablakból kimaradhat eltérően megnevezett kapcsolat. Csonkoláskor a törlés leáll. A szigorú szövegegyezés helyes, de eltérően megfogalmazott terveknél is kérhet pontosítást. A naplóforduló jelölése az eredeti forrás és a tárgyszó alapján működik. Más elnevezést, névmási hivatkozást vagy késve érkező fordulót kihagyhat, egy vegyes fordulóból más állításokat is kizárhat. Az aktív beszélgetés és a történeti szándék felismerése továbbra is modellfüggő. A visszatanulás teljes szemantikai kizárása nem bizonyított. A második értékelés költsége, a híd időkerete és a napló méretével növekvő vizsgálat élő mérést igényel. Csak elkülönített, mesterséges adatos HA-próbára javasolt, kiadásra nem.

**Helyi mérés.** Három futás változatonként, öt bemelegítő és 60 mért művelet futásonként, szimulált JSON-válaszokkal. A három medián és a három p95 középső értéke az APP-kezelő belépésétől a válaszig, hálózat nélkül. Száz előzetes naplóforduló mellett az egysoros törlés mediánja 2,922 → 3,178 ms, p95 3,307 → 3,505 ms. A leglassabb új futás p95 értéke 7,591 ms volt. Az olvasás mediánja 0,271 → 0,281 ms, p95 0,467 → 0,407 ms. A 12 fordulós, üres műveletlistás tanulás 4206 → 4204 forduló/s. Törlési tervnél 1 → 2 modellhívás, a minta utasítás és JSON együtt 2454 → 5433 karakter. A keresés két, a tanulás egy szimulált hívás maradt. Nincs szolgáltatói tokenadat vagy élő végponti idő. A 100 ezer soros keresési teszt 37 → 37 ms, feltöltés 372 → 467 ms volt egy-egy teljes futásban. Egy köztes futásban a feltöltés 372 ms volt, tartós változás ebből nem állapítható meg.

## 2026. december 21. – MAIN élő elfogadási kör: nyitott hibák

APP 4.2.0, HA-integráció 4.2.1 főági tesztkorpusz (75 tétel), tulajdonosi visszajelzés: a nem megjelölt, ténylegesen végrehajtott esetek PASS. Az ismétlődő tesztek az első létrehozásnál megakadtak, S02–S13 nem igazolt. Nem adunk összesített PASS-százalékot.

| Eset | Élő tapasztalat | Ok / tanulság |
| --- | --- | --- |
| E01 | „A holnapi Recall leltárpróbát tedd át 19 órára, nem egész napos!” és egésznapos változata: a helyes title, date, new_start, scope paraméterek ellenére elutasítás. | A magyar tárgyrag miatt az utólagos címellenőrzés nem találta meg a valódi címet. Az AI értelmezése helyes; a hibát a Python ellenőrzés reprodukálja. |
| E08 | „Töröld a január 8-i Recall karbantartást!” → téves memóriaművelet kétszer; a naptárból kifejezett változat sikeres. | A korai memóriaútvonal az egyértelmű domain hiányát memóriakérésként fogta fel. Sikertelen memóriakeresés után a normál szemantikai feloldás elmaradt. |
| S01 | „Január 4-től három egymást követő hétfőn 10-től 11-ig lesz a Recall sorozatpróba. Írd be!” → helyes FREQ=WEEKLY;BYDAY=MO;COUNT=3, mégis elutasítás. A „sorozat” megerősítés és a teljes naptári mondat megismétlése sem segített. | A helyi ismétlődés-szólista hiányát tévesen egyszeri szándékként kezelte az ellenőrzés. A további sorozatpróbák blokkoltak, nem önálló FAIL/PASS esetek. |
| T01 | „Felejtsd el, hogy hol van a próbakábelem!” → nem azonosítható emlék. Az APP-ban a szín és a hely egyetlen összetett sor: „A Recall próbakábel sárga, és a garázs alsó polcán van.” | A delete ág csak teljes sor törlését engedte. A megfelelő művelet a kért részlet eltávolítása, a másik tény megőrzésével. Az élő modell nyers műveleti javaslata nem áll rendelkezésre; a részleges update elutasítása determinisztikusan reprodukálható. |
| T02/T03 | „Nem tudom, hogy hol van a próbakábelem!” → internetes keresés és alaptalan elfelejtési visszaigazolás; szín első lekérdezése webkeresés és ismeretlen, megismételve helyes sárga. | A természetes segítségkérés nem felejtési parancs. Magán háztartási adatokat nem szabad a weben keresni; csak a tényleges tárolás igazolhat törlést. A kiválasztott visszakeresési kontextus és nyers modellválasz nem ismert. |
| T04 | Hibás tesztmondat: „Törölj minden tartós emléket a Recall próbakábelemről!” | A technikai szóhasználat természetellenes, továbbá ütközik a korábbi egyenkénti hangos törlés biztonsági szabályával. Helyes folytatás a hely törlése után: „Felejtsd el, hogy milyen színű a próbakábelem!” T05 csak ennek ellenőrzött sikere után értékelhető. |

A tesztszövegekben a naptárhoz tartozó törlésnél a cél és a sorozat hatóköre egyértelmű legyen; a természetes, rövidebb változat külön megértési tesztként maradjon meg. A hosszú, felépített tesztsor nem helyettesíti a valós hibák reprodukcióját. Új funkció, Proactive, új helyi nyelvi motor és éles automatikus adatmódosítás továbbra sincs engedélyezve.

## 2026. december 21. – A fejlesztési ágak takarításának lezárása

A tulajdonos kérésére 133 távoli ágból 131-et töröltünk, köztük a teljes Proactive fejlesztési ágat. A GitHub visszaellenőrzése szerint két ág maradt (`main` és a meglévő APP számára szükséges `recovery-3.3.0-baseline`). A régi nyitott pull requestek száma nulla. A recovery fejét és a főág futtatókódját változatlanul hagytuk. Az aktuális telepítési és fejlesztési útmutatókból kikerültek a megszűnt ágakra mutató aktív hivatkozások. Külön archív ág vagy tag nem készült. A Git commitelőzmények törlésére nem került sor, így a főág történeti adatmegőrzési regressziótesztje továbbra is futtatható.

Új fejlesztés az APP 4.2.0 és a HA-integráció 4.2.1 főági működésének igazolásáig és a tulajdonos jóváhagyásáig szünetel. A korábban ellenőrzött 457/457 automatikus teszt és a sikeres adatmegőrzési vizsgálat technikai bizonyíték. A tényleges HA és az élő modell ellenőrzése külön feladat.

## 2026. december 20. – Sikertelen Proactive-kísérlet, alpha.1–11

A kísérletet lezártuk. Az eseményenkénti párbeszédet a főágból kihagytuk. Az alábbi hibákat a felhasználó valós beszélgetésekben tapasztalta.

| Tapasztalat | Ok és következtetés |
| --- | --- |
| A „23-án” egyszer hibát adott, máskor működött. | Az AI hol ragozott napot, hol ISO-dátumot adott. Mindkét bemenetet külön kell próbálni. |
| A „nem egész napos” sorozatkérést váltott ki. Az átállítás Google HTTP 400 hibát is adott. | A hatókört és az esemény típusát külön kell kezelni. A Google módosításakor mindkét dátummezőt törölni kell. Az eredeti HTTP-hiba pontos oka a válaszból nem bizonyítható. |
| A szokásos cím elveszett az időpont bekérésekor. A „máshol” címmé vált. | A házszám nélküli cím, az elutasítás és az ismeretlen helyszín külön esetek. A felajánlott cím csak megerősítés után használható. |
| „Nem kell hozzá helyszín” és „Még nem tudjuk, hol lesz” után ismétlődött a kérdés. Dátum nélkül órát kért. | A kötelező és a kihagyható adatok összekeveredtek. Az ismételt azonos kérdés sikertelen teszt. |
| A 14 óráról 15 órára javított eseményt 14 órára mentette. | A helyszínre váró állapot figyelmen kívül hagyta a javítást. Bizonytalan módosítás után a korábbi állapotot tilos menteni. A tesztnek a ténylegesen írt adatot is vizsgálnia kell. |
| Az alpha.11 a helyes cím végére tett pont miatt elutasította a címet. Új létrehozás indult a régi időponttal. | A szó szerinti összehasonlítás törékeny. A párbeszéd megszakadásának oka ismeretlen, az időkorlát csak feltételezés. A második írást az ellenőrzés megállította. |
| A megszakítás új hívást és kettős hibaüzenetet okozott. | A tesztben ellenőrizni kell a lezárást, az írások számát és a kimondott választ is. |
| 559 sikeres automatikus teszt mellett az élő próba megbukott. | Az előre megadott modellválasz elfedte a valódi eszközválasztást. A korábbi verziók funkcióit tévesen aktuálisnak neveztem. Az ismételt telepítések időt és tokeneket emésztettek fel. |

Új munka előtt olvasd el ezt a bejegyzést. Ellenőrizd az aktuális ág forrását, a valós bemenetet és az eszköz eredményét. Külön közöld a szimuláció, az élő modell és a telepített HA eredményét. Azonos hiba után előbb gépi reprodukció szükséges. A családdal végzett próba ne helyettesítse a fejlesztői ellenőrzést.

# Nabu Recall – változások

## 1.0.2 — 2026-11-19 (csak custom integration)
- Helyi ikon és logó a custom integration brand/ mappájában.
- Telepítő visszajelzi a bemásolt integráció pontos manifest-verzióját és az ikon jelenlétét.
- A HAOS alkalmazás és a memória/AI feldolgozás változatlan (alkalmazás v1.0.1).


## 1.0.1 — 2026-11-19
- Első hivatalos kiadás automatikus UI-verziótesztjének javítása. A memóriafeldolgozás változatlan.


## 1.0.0 — 2026-11-19 (első hivatalos kiadás)
- Új, csak olvasható „Memória és tárhely” panel: memóriák, naplóbejegyzések, titkosított adatbázis/WAL/SHM lemezmérete, szabad adatpartíció-tárhely.
- Külön, jelszóval védett Ingress Web UI. Jelszó nélkül zárolva; 8 órás, újraindításkor érvénytelenedő munkamenet; kijelentkezés.
- A jelszó a Home Assistant alkalmazás opciói között található, nem az emlékekben. Ne adj meg valódi jelszót hangparancsban.
- A memóriafeldolgozás, visszakeresés, adatbázisséma és SQLCipher titkosítás nem változott.


## 0.3.6 — 2026-11-19
- A naptárba mentési, naptáresemény-létrehozási és naptárból törlési kérések átmennek az eredeti Home Assistant ügynökhöz, nem kapnak téves memória-mentési visszajelzést.
- Kifejezett naptár-preferencia megjegyzése továbbra is memória utasítás.
- A 45 napos napló háttértanulása nem tekintheti a naptáresemény-létrehozást tartós ténynek.
- A webes állapotlap verziója a futó kiszolgáló verzióját követi.
- Adatbázis-séma és titkosítás változatlan.


## 0.3.5 — 2026-11-19
- Beszélgetőügynök személyes és hétköznapi családi adatokat általánosan kezelő utasítása, TAJ-specifikus szűkítés helyett.
- A beszélgetés, memóriafeldolgozás, tároló, titkosítás és hálózati API logikája változatlan.


## 0.3.4 – 2026-11-19
- HAMIS TAJ-kezelési elutasítás elleni explicit HUN agent útmutatás, célzott visszakeresési viselkedés.
- Elírt/hibásan felismert TAJ kérdések kontextusfüggő értelmezése, számok kitalálása nélkül.
- Háttér AI prompt helyes SQLCipher leírása; a puszta bemondás nem automatikus tartós mentési engedély.
- Sem adatbázis-, sem memória-API módosítás nincs.


## 0.3.3 — 2026-11-19
- SQLCipher migráció: fájlkezelési figyelmeztetés javítása.
- WAL és sérült régi adatbázis regresszióteszt.


## 0.3.2 — 2026-11-19
- SQLCipher AES-256 titkosítás a teljes SQLite fájlon.
- Automatikusan generált független kulcs /data/recall.key, 0600 jogosultsággal.
- Ellenőrzött régi DB migráció; fail-closed hiányzó kulcs esetén.
- Memória- és AI-logika változatlan.


## 0.3.1 – 2026-11-19
- HTTP integration test isolated DB_PATH fix.


## 0.3.0 – 2026-11-19
- Offline HTTP bridge integrációs tesztek mock AI-val, biztonsági és adatbázis-hibaforgatókönyvekkel.
- A felhasználói adatokat és OpenAI-kulcsot nem használó tesztfuttatás.


## 0.2.9 — 2026-11-19
- Kontextusteszt Python-literál javítása.
- Közvetlen előzményre korlátozott elliptikus parancsok.


## 0.2.8 – 2026-11-19
- A „Mentsd el!” kifejezés megkapja a friss, azonos beszélgetésből származó előző mondatot, ha egyértelmű.
- Korlátozás: maximum 5 perc; másik beszélgetés és asszisztensszöveg nem forrás.
- „ki kell javítani” parancsalak felismerése; részletesebb kontextus-regressziótesztek.


## 0.2.7 — 2026-11-19
- Szerveroldali teljes törlés elleni védelem: a „minden” szóalak felismerése.
- Automatikus teszthiba javítása.


## 0.2.6 — 2026-11-19
- Magyar mentés/javítás/törlés parancsalakok bővítése, szabályos reguláris kifejezésekkel.
- Javító AI részletesebb személy–tárgy kapcsolatmegőrzési utasítása.
- Kevesebb téves „nem tudom menteni” válasz a parancsoknál.


## 0.2.5 — 2026-11-19
- Memóriaparancsok reguláris kifejezésének javítása (escape-hiba).
- Természetes válasz a háttérben tanult kijelentésekre, hamis tárolási tiltás nélkül.


## 0.2.4 — 2026-11-19
- Egyedi kifejezett mentés, javítás és törlés szinkron API-val és megerősített SQLite-visszajelzéssel.
- Az explicit műveleteket a háttérfeldolgozó nem hajtja végre másodszor.
- Teljes memóriatörlés továbbra sincs engedélyezve.


## 0.2.3 — 2026-11-19
- Szerveroldali védelem a tömeges hangos memóriatörlés ellen.
- Egy feldolgozási adagban maximum egy konkrét, kifejezetten kért azonosító szerinti törlés engedélyezett.
- A 45 napos napló lejárata továbbra is automatikus.


## 0.2.2 — 2026-11-19
- A felhasználó kifejezett kérésére megengedett telefonszám, TAJ és személyi igazolványszám tartós tárolása.
- Bankszámla, bankkártya, kripto és hitelesítési titkok továbbra is kizárva a tartós memóriából.
- Az adatok változatlanul 45 napos szó szerinti, titkosítatlan naplóba is bekerülhetnek.


## 0.2.1 — 2026-11-19
- Megszüntettük a személyes adatok általános elutasítását a beszélgetőügynök utasításában.
- Telefonszám mentése kifejezett felhasználói kérésre az AI döntése alapján megengedett.
- TAJ- és egészségügyi azonosítók automatikus tartós megőrzése továbbra sem engedélyezett titkosítás nélkül.
- A 45 napos nyers napló továbbra is szó szerinti, így érzékeny adatot is tartalmazhat.

## 0.2.0
- Állapotlap, napló- és tartós memórialista, telepítés, ikon.
