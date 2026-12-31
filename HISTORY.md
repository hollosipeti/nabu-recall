## 5.3.3 – stabil javítókiadás

Az APP és a HA-integráció közös stabil kiadása. Az F056 az Agenda naptárszíneinek feloldását, az F057 a mentési ellenőrzés időtúllépésének magyar visszajelzését javítja. [Kiadási állapot](docs/STATUS_HU.md#533--stabil-javítókiadás) · [Tesztjegyzék](qa/validated_requests.json)

## 5.3.2 – stabil javítókiadás

Az APP és a HA-integráció közös stabil kiadása. A már tárolt munkahely-kapcsolat és címtény feloldható az Agenda számára, újramentés nélkül. A strukturált memóriaszerkesztés a mezőnév miatt túl széles jelöltlistát a megnevezett tárgy és a tényleges tartalom alapján ellenőrzi. [Tesztjegyzék](qa/validated_requests.json) · [Kiadási állapot](docs/STATUS_HU.md#532--stabil-javítókiadás)

## 5.3.1 – stabil javítókiadás

Azonos APP- és HA-integrációverzióval került ki. A javítások a visszavont tények tárgyhoz kötött szűrését, a független naplótalálatok megőrzését, az átnézendő tanulás kezelését, a nagy memórián végzett célzott módosítást és a magyar lámpapontosítást érintik. Az APP elhagyja az üres jelöltlistás választóhívást, és újrahasználja az OpenAI-kapcsolatot. [Állapot és ellenőrzések](docs/STATUS_HU.md#531--stabil-javítókiadás) · [F047–F053](qa/validated_requests.json)

## 5.3.0 – stabil keresés és Agenda

Az 5.2.9 HA-integráció és az 5.2.3 APP az új kiadás összehasonlítási és visszaállítási alapja. A kombinált keresés opt-in maradt. Az 5.3.0 előzetes DEV-próbáin a lámpapontosítás, a több célpont és az emeleti kizárás külön állapotellenőrzést kapott. Az Agenda-kártya létrehozási és törlési műveleteit helyi DEV-naptárral ellenőriztük.

A felületen látható #azonosító korábban kimaradhatott a törlés jelöltlistájából, illetve eltérhetett a belső tényazonosítótól. Az F045 reprodukcióban a javítás csak a kijelzett sort törölte. Az F046 reprodukcióban egy olvasható naptár hibás írási képessége a teljes Agenda-listát eldobta. Az írási képesség elkülönítése után a lista megmaradt. Az eredeti éles Agenda-hibához nem áll rendelkezésre konkrét hibakód. [Kiadási állapot](docs/STATUS_HU.md#530--stabil-kiadás) · [Tesztjegyzék](qa/validated_requests.json)

## 5.2.0 – stabil kiadás

A jóváhagyott 5.2.0-rc.1 működését egységes stabil 5.2.0 APP- és HA-integrációverzióval tesszük elérhetővé. A meglévő APP tároló- és alkalmazásazonosítója megegyezik az 5.1.1-ével. [Frissítés és visszaállítás](docs/UPGRADE_520_HU.md).

## 5.2.0-rc.1 – egységes kiadásjelölt

A tulajdonos elfogadta a célzott Agenda-ellenőrzést. A kiadás a tesztelt alpha.5 integráció és az 5.1.1 APP közös verziózása. A következő fejlesztési ciklus alapja a család tényleges használata és a konkrét, reprodukálható esetek visszajelzése. Új fizetős AI-próba nem része a kiadási ellenőrzésnek. [Kiadási és visszaállítási útmutató](docs/UPGRADE_520_RC_HU.md).

## 5.1.2-alpha.5 – tiszta naptári visszaigazolás

Az alpha.4 három ha-dev próbájából a kért útvonal és a rövid magyar követő korrekció sikerült. A semleges eszközválasz még nem távolította el a kéretlen művelet megjegyzését. Az alpha.5 az egyetlen igazolt naptári mentés strukturált eredményéből ad visszaigazolást ebben az esetben. A megismételt eredeti magyar mondat egy eseményt hozott létre és csak a naptári mentést igazolta vissza. Tíz célzott helyi ellenőrzés sikerült. A telepített forrás d6ad1ee, az ellenőrzött ha-dev mentés a8df13a4. [Kiadási ellenőrzés](docs/AGENDA_ROUTE_AUDIT_HU.md).

## 5.1.2-alpha.3 – az útvonalmódosítás forrásának ellenőrzése

Az alpha.2 eszközleírása önmagában nem akadályozta meg a hibát. Az Agenda Assisten keresztüli indulási- vagy célpontíráshoz most a modell által idézett, az aktuális felhasználói fordulóból és az esemény címén kívülről származó részlet szükséges. A Python az idézet eredetét ellenőrzi, a szándékot továbbra is az AI értelmezi. Nincs új AI-hívás; a normál naptári és személy-hozzárendelési műveletek változatlanok.

A ha-devre telepített integráció lenyomata a `0c2c888` committal egyezik. Ellenőrzött mentés `b6ffe93b`. Az ismételt naptári mentés pontosan egyszer történt meg. A címre alapozott útvonalírás `route_request_unverified` eredménnyel megállt. A válasz ettől még indokolatlanul megemlítette az elmaradt műveletet, ezért a magyar válasz részleges siker. A személy-hozzárendelés, a kezdés visszaolvasása és a kifejezett útvonal-hozzárendelés sikerült. Két valódi Waze-próba szimulált koordinátákkal 16 és 20 percet adott. 110 helyi teszt sikeres. [Kiadási ellenőrzés](docs/AGENDA_ROUTE_AUDIT_HU.md).

## 5.1.2-alpha.2 – Agenda-eseménycím és útvonalszándék

A ha-dev Assist-nyomában a naptári mentést egy katalóguslekérés és egy kéretlen Agenda-hozzárendelés követte. A modell az esemény címének útvonalra utaló részét utasításként használta, majd a konfigurált helyekből kiválasztotta az indulási pontot és a célt. A két azonosító ténylegesen bekerült az Agenda-tárba. Menetidőszámítás és értesítés nem történt. Az Agenda eszközleírása most külön kezeli az esemény címét, a katalógus adatait és a kifejezett műveleti szándékot. Az APP és a végrehajtási logika változatlan.

## 5.1.2-alpha.1 – Agenda a meglévő naptárak fölött

Az 5.1.1 éles próbájában a naptárban mentett eseményt a külön Agenda-tár nem találta meg (F029). Az új integráció a natív naptáreseményhez és ismétlődésnél az adott előforduláshoz kapcsolja az opcionális személyt, helyszínt és értesítést. Az Agenda-eszköz kizárólag kiegészítő adatot módosít. A meglévő APP 5.1.1 futásidejű kódja változatlan. A korábbi Agenda-tár külön fájlban marad, az archív bejegyzések meglévő eseményhez kifejezett megerősítéssel kapcsolhatók. A Google-eseményt az automatikus küldés előtt a szolgáltatónál is ellenőrizzük. A lámpavezérlés és a történeti memória külön vizsgálat marad.

A ha-dev telepített forrása `ad25fcd`, az ellenőrzött mentés azonosítója `c0763653`. Az APP 5.1.1 fut, a Core ellenőrzése és a betöltött integráció SHA-256-egyezése sikerült. A HA a natív Agenda-beállító űrlapot és az egyező Lovelace JavaScriptet szolgálta ki. A helyi QA-naptárban egy mesterséges esemény jött létre, átütemezéskor az Agenda azonosítója megmaradt, törlés után a naptár pontosan a kiinduló állapotot adta vissza. A `configuration.yaml`, `scripts.yaml` és `automations.yaml` lenyomata egyezett. A TTS-szolgáltatás regisztrációját ellenőriztük, hangos lejátszás, éles Google-módosítás és mobilkézbesítés nem futott. Fizetős AI-hívás nem történt.

# Nabu Recall — korábbi fejlesztési történet / Previous development history

Ez **történeti archívum**, nem a jelenlegi telepítési útmutató. A korabeli állítások (például titkosítatlan SQLite) a régi kiadásokra vonatkoznak. Az aktív MAIN kiadás állapota a [README](README.md) és [státusz](docs/STATUS_HU.md) fájlban olvasható. A korábbi ágak nevei és kiadási adatai kizárólag a történeti tapasztalatokhoz tartoznak.

## 5.1.1 – Agenda beállítása a Home Assistant felületén

Az Agenda grafikus beállítómenüt, Home Assistant-entitásválasztókat, mentett helyszínkezelést és célzott próbaértesítést kapott. A HA frontendje betölti a Lovelace modult, a kártya grafikus szerkesztője minden megjelenítési beállítást kezel. Az érvényes régi YAML-beállítások egyszer kerülnek át az integráció beállításaiba, a korábbi programok és kézbesítési nyugták az eredeti tárolóban maradnak.

A ha-dev ellenőrzött mentése `eef47760`. Az APP és az integráció 5.1.1, a futó forrásfájlok egyeztek a Git-csomaggal. A régi négy személyprofil és öt Agenda-program megmaradt. Újraindítás nélkül sikerült naptárat állítani és visszaállítani, valamint teszthelyszínt létrehozni, módosítani és eltávolítani. Chrome-ban megjelent a natív Agenda-beállítóűrlap, az automatikusan betöltött kártya és a vizuális szerkesztő. A mobilküldési útvonalat szimulált célponttal ellenőriztük. A ha-devben fizikai Companion-cél nem volt regisztrálva. Fizetős AI-hívás nem történt.

## 5.1.0 – stabil Agenda-kiadás

A tulajdonos a hat azonos memóriakontroll eredményének ismeretében kérte a stabil kiadást. A kiadási változtatás az APP és az integráció verziójelzéseire, valamint a dokumentációra és a verzióellenőrző tesztekre terjedt ki. A változásnapló rögzíti a mindkét verziót érintő memória-eszközválasztási kockázatot, a mobilkézbesítés éles ellenőrzését és a teljes mentés követelményét. [Élő eredmények](qa/AGENDA_510_LIVE_HU.md) · [Változásnapló](nabu_recall/CHANGELOG.md)

## 5.1.0-alpha.7 – célzott élő elfogadás

Két szimulált kiindulási pontból a valódi Waze 15, illetve 19 percet adott. Kilenc magyar Assist-kérésből hét átment, egy elbukott, egy részleges. A mesterséges tesztkulcs színe tartósan megvolt, de a visszaidézéskor az ügynök a HA-eszközök között kereste. A webes keresés helyes forrást talált, a link a keresőeszköz adatában maradt. A mobilkézbesítést a tulajdonos kérésére kihagytuk. Működési változtatás és újabb próbakérés nélkül rögzítettük a tényleges állapotokat és a kézi minősítést. A stabil kiadás előkészítése függőben maradt. [Élő jelentés](qa/AGENDA_510_LIVE_HU.md)

## 5.1.0-alpha.7 – kiküldési nyugta és ha-dev ellenőrzés

A küldési nyugta a Home Assistant órájának törtmásodperces értékét egységesen egész másodpercre alakítja, hogy újraindítás után is beolvasható legyen. A ha-dev ellenőrzött mentése `803aa709`. Az APP 5.0.2 és az integráció 5.1.0-alpha.7 telepített forrásazonossága igazolt. A ha-dev próbán átment a kártya és a magasságbeállítás, az opcionális mezők és az ismételt mentés, a szimulált útvonal és az esemény módosítása, valamint a törlés és a meglévő Agenda-adatok sértetlensége. A teljes helyi regresszió 685 Python PASS és 12 Lovelace-ellenőrzés. Élő Waze-kérés, mobilküldés és fizetős AI-hívás nem történt.

## 5.1.0-alpha.6 – Agenda és indulási emlékeztetők

Az Agenda ág az összes stabil 5.0.2 javítást átvette. Az APP 5.0.2 forrása változatlan. Az opcionális HA-integrációba konfigurált személyhez és úti célhoz kötött Waze-becslés, mobilértesítés, Agenda-módosítás és -törlés került. Az értesítés előtt mentett küldési foglalás a szolgáltatói válasz elvesztésekor és újraindítás után is megakadályozza az automatikus ismétlést. A számítás közben módosított vagy törölt program elavult becslése nem indít küldést.

Az Agenda a natív naptárakat csak megjelenítéshez olvassa. A helyadatból és programokból nem épít szokásokat. Az audit már lefedett kérései megmaradtak. A QA-nyilvántartás két új, rövid naptári pontosítással és a kerékpár/bringa aktuális és történeti visszakeresésének pontos esetével bővült. [Beállítás és fejlesztői ellenőrzés](docs/AGENDA_PHASE1_HU.md).

## Agenda – 5.1.0-alpha.3 időzóna a hangválaszhoz

A ha-dev magyar hangpróbáján a kártya helyes 13:15-ös indulása helyett az asszisztens az eszköz UTC-idejét mondta ki (12:15). Az Assist-eszköz eredménye most a HA időzónájában adja vissza a kezdést és a szimulált indulást, explicit időzónanévvel. A tartós UTC-adatokhoz és az utazás számításához nem kell nyúlni.

## Agenda – 5.1.0-alpha.2 integrációs beállításjavítás

A ha-dev tényleges YAML-betöltője szótár- és lista-leszármazottakat ad át. Az alpha.1 szigorú típusazonossága miatt az Agenda opcionális inicializálása meghiúsult. Az alpha.2 elfogadja ezeket a konténereket, és megőrzi a mező- és értékellenőrzéseket. A stabil APP-ot nem érinti.

## Agenda – első fejlesztési szakasz (integráció 5.1.0-alpha.1)

Külön ág indult a `v5.0.1` tagból. A Lovelace kártya a `d79ca55` kompakt vizuális elrendezését használja. Az Agenda saját strukturált tárolót és csak szimulációs személypozíció- és menetidő-szolgáltatót kapott. A természetes kéréseket az eredeti Assist ügynök értelmezi. A szakasz határait, a fejlesztői mintakonfigurációt és az adatkezelést az [Agenda dokumentáció](docs/AGENDA_PHASE1_HU.md) rögzíti.

Ellenőrzés: 660 helyi Python-teszt sikeres. A kártya időzóna- és dátumszűrési tesztjei, valamint a böngészős asztali és mobil renderpróba sikeresek. A ha-dev Core külön ideiglenes folyamatában a WebSocket-létrehozás, a tárolás, a szimulált indulás és az Assist-eszközséma működött. Az aktív integrációt nem cseréltük ki.

## 5.0.2 – a kiadásjelölt ellenőrzése

A ha-dev célzott próbáin átment az 1., 2., 3. és 5. átadási javítás, a tartós memória visszaolvasása, a naptári mentés, a beépített webkeresés és a lámpavezérlés. A teszt után a lámpák és a tesztesemény állapotát ellenőriztük. A stabil verziószámra előkészített konténerben a valódi 5.0.1 forrásból előállított normál és WAL-fixture 252 tartós sora, a napló, az archívum, a kulcs és a beállítások megmaradtak. Az azonos feltételű teljesítmény-összehasonlítás nyitott. Részletek a [kiadási ellenőrzésben](qa/RELEASE_502_HU.md).

## 5.0.2-alpha.3 – a 4., 6. és 7. átadási hiba

A 5.0.2-alpha.2 ágon 6 helyi ellenőrzés bukott (3 teszteset, az ékezetes keresés 4 külön változatával). A régi, másként megfogalmazott naplósorból visszatanult a törölt kerékpárszín. Az előző fordulóban ellenőrzött naptáreseményhez naptárnevet kért a rövid pontosítás során, a naplókeresés pedig eltérően kezelte az ékezeteket.

A törölt és felülírt értékek visszatanulás elleni bizonyítéka a titkosított adatbázisba kerül a módosítással együtt. A bizonyíték csak a művelet előtt létező forrásokra vonatkozik. A jóváhagyott jelölteknél is külön tiltás védi az azonos régi értéket. A régi sor történeti kereséssel elérhető. A másként megfogalmazott jelentések azonosságát az AI auditálja, ezért a parafrázisok teljes körű felismerése nem determinisztikus. Bizonytalan vagy túl nagy ellenőrzési körben a régi érintett adat nem használható aktuális tényként igazolás nélkül. A normál megőrzési időn túl a védelmi rekordok is lejárnak.

A naptári kiegészítés beszélgetéshez, integrációhoz, felhasználóhoz és eszközhöz kötött, legfeljebb ötperces lekérdezési eredményből származik. Több jelölt vagy hiányos lekérdezés esetén marad a pontosítás. Írás előtt a rendszer újra lekérdezi a célpontot és ellenőrzi a jogosultságot. A napló a meglévő Unicode-normalizálást használja. Az APP HTTP-munkamenetei és a 8. átadási pont változatlanok.

## 5.0.2-alpha.2 – a háttértanulás és a válaszadás 2. és 5. hibája

Az alpha.1 helyi regressziójában négy ellenőrzés bukott. A magyar mondatkezdések és műveleti kulcsszavak miatt az eredeti mondatok nem jutottak el a tanuló modellhez. A válaszoló wrapper általános naptári kérdését naptárhibára, a születésnapi ajándék- és vendégkérdést születési dátumra cserélte. Az alpha.2 a teljes jogosult felhasználói szöveget küldi a tanulónak. A naplózást és a forrásazonosítást továbbra is a Python végzi, az elutasított és történetivé jelölt sorokat kizárja. A modell dönti el, van-e tartós tény. Az Assist az AI-választ változtatás nélkül adja át, kivéve ha tényleges, strukturált eszközeredmény igazol kikényszerítendő hibát vagy visszaigazolást. A személyes azonosítók pontos hangformátumát a repó utasítása rögzíti. A teljes helyi regresszió 659 PASS, 0 FAIL, 0 SKIP. A helyi AI-szimuláció a szerződést igazolja. Élő szemantikai pontosságot és válaszidőt nem mértünk.

## 5.0.2-alpha.1 – háttértanulás, az átadás 1. és 3. hibája

Az 5.0.1-en valódi SQLCipher-adatbázissal, szimulált AI-válaszokkal négy bukó ellenőrzés igazolta a hibákat. A hibás, a válaszkorlát feletti és a hibás burkolatú terv forrássorai sikeresen nyugtázódtak. A 200 tényes eset három körben egyszer sem érte el a tanuló modellt.

A hibás sor átnézendőként marad a 45 napos naplóban. Elutasított tervnél nincs automatikus ismételt írás. Az átmeneti feldolgozási hibák továbbra is függőben maradnak. A tények, a szöveges sorok és a forrássor állapota egy tranzakcióban változik. A 160 tényes tanulási lista előbb teljes releváns entitásokat választ, majd a maradék helyet friss adatokkal tölti fel. A kihagyott releváns csoportok darabszáma naplózódik. Hiányos releváns előzmény mellett új entitás létrehozása elutasítandó, és az igazolatlan források átnézendők. A kézi memóriaműveletek jelöltkiválasztása változatlan. A javítás után 656 helyi teszt sikeres, 0 hiba és 0 kihagyás.

## 2026. december 28. – beépített webkeresés visszaállítása (5.0.1-alpha.2)

A tulajdonos kérésére az elkülönített keresőeszköz és az APP webes végpontja kikerült. A Recall előellenőrzése a kiválasztott OpenAI Conversation ügynök Assist-jogosultságát ellenőrzi. A szolgáltatói webkeresés állása nem tiltja le a Recallt. Az engedélyezés és a közös beszélgetési kontextus adatvédelmi következménye a README-ben szerepel.

## 2026. december 28. – elkülönített webkeresés (5.0.1-alpha.1)

Az 5.0.0 a beépített, szolgáltatóoldali webkeresés bekapcsolásakor letiltotta a Recall-fordulót, mert a HA az ügynök privát kontextusát nem tudja elkülöníteni a szolgáltató webes eszközétől. A védelem továbbra is érvényes. Ugyanazon Assist pipeline-on az ügynök a `nabu_recall__web_search` eszközt választhatja. Az APP egy előzményazonosító nélküli, `store=false` Responses kérést indít, kizárólag az aktuális felhasználói mondatból pontosan kimásolt nyilvános témával. A keresés nem kap hozzáférést a többi eszközhöz. A pontos részletegyezés korlátozza a korábbi adatok továbbítását. A keresőtémába közvetlenül begépelt személyes adatot a felhasználónak kell kerülnie. Az olyan követőkérdésnél, amely nem nevezi meg a keresés témáját, az eszköz pontosítást kér.

## 2026. december 27. – 5.0.0-alpha.12 integrációs naptárjavítás

A létrehozó eszköz egyetlen `schedule` mezőben különbözteti meg az egész napos, az időzített és a pontosítandó eseményt. Egy dátum óra és egész napos szándék nélkül függőben marad. A C15 egész napos eseményéhez megszűnt a két logikai jelző együttes megkövetelése.

A teljes, nem visszatartott sorozattörlési terv közvetlenül elindítja a célponthoz és hatókörhöz kötött megerősítést. Az indító forduló szolgáltatói írás nélkül zárul. Bizonytalan válasznál megmarad az eredeti célpont és határidő, visszavonáskor törlődik a függő megerősítés. A tényleges törlés külön fordulóban, friss jogosultság- és azonosítóellenőrzéssel történik. A visszaigazolás a teljes sorozatot vagy a kiválasztott dátumtól kezdődő alkalmakat nevezi meg. A QA csak a strukturált megerősítést és a folytatható beszélgetést fogadja el.

Célzott regresszió: 237 helyi PASS. A 13 valódi OpenAI-próba eldobható naptárban ellenőrizte a C06, C13, C15, I06–I11 és I13–I16 eseteket. Mind átment. A szolgáltatói írások HTTP-szerződését a helyi tesztek vizsgálták. Telepítés nem történt.

## 2026. december 27. – 5.0.0-alpha.10 integrációs naptárjavítás

A mentett élő I13 válasza tartalmilag helyes. Az eredeti négy alkalom ugyanazon napokon 11:00–12:00-ra került, a sorozatazonosító és a szabály megmaradt. Az I14 a harmadik alkalomtól kért 15 órai kezdést, de a naptár ugyanazzal a szülőazonosítóval és négy alkalommal a harmadik dátumtól indult újra. Az első két alkalom eltűnt, a sorozat végén két új alkalom jött létre. A naptárállapot teljes sorozatátütemezést igazol; az élő eszközargumentumok nem állnak rendelkezésre. A `following` útvonal utasítása a kiválasztott alkalom azonosítását kéri. A teljes sorozat óraátállítása külön kért dátummódosítás nélkül nem mozgathatja az alkalmak napját.

Az I08 sorozattörlési válaszát az OpenAI Conversation strukturált `confirm`, `cancel` vagy `uncertain` döntéssel adja át. A backend ellenőrzi a függő megerősítés határidejét és az integráció, a beszélgetés, a felhasználó és az eszköz azonosságát. A tényleges törlés előtt újra ellenőrzi a jogosultságot és a szülőeseményt. Az E03 egész napos módosítás az azonosított időzített esemény helyi napjából képez dátumot. A C13 típusú hiányos időadatnál a terv függőben marad, az egész napos létrehozáshoz explicit felhasználói szándék strukturált jelzése kell.

Elkülönített, valódi OpenAI-eszközválasztás és SQLite-naptár mellett 11 PASS, 0 FAIL, 0 BLOCKED. C06 és C13, E02 és E03, I06–I10, I13 és I14. A megerősítési próba mesterséges, két megmaradt alkalomból indult, a Google-műveleteket a tesztadapter hajtotta végre. A célzott helyi regresszió 228 PASS. A ha-dev telepített integrációja változatlan.

## 2026. december 24. – 5.0.0-alpha.9 integrációs naptárjavítás

A teljes, nem várakozó `stage` tervhez azonosítóhoz kötött, egyszer használható módjavítás tartozik. A backend csak külön `commit` hívásra ír. Hiányos vagy várakozó tervezetnél nem nyílik ilyen javítási lehetőség. A válasz írást csak igazolt szolgáltatói eredmény vagy állapot-visszaolvasás után jelez. Kifejezett helyszínelhagyásnál a tervezet a többi mezőt megőrzi, és helyszín nélkül menthető.

A P csoport friss, elkülönített SQLCipher-fixture-t használ. Az önálló párbeszédláncok nem örökölnek naptáreseményt. A valódi OpenAI-eszközhívások eldobható SQLite-naptárban ténylegesen végrehajtott műveleteit összevetettük az elvárt állapottal. A végleges, esetenkénti összesítés 45 PASS, 0 FAIL és 9 BLOCKED. Az eredeti hét hiba mind átment. A rögzített C15 stage hívás újrajátszásakor a modell a tervezetazonosítóval külön commitot kért, és egy igazolt esemény jött létre. A P csoport 16 PASS és 1 nem alkalmazható megerősítés. A C09 jóváhagyási kapuja, az I06–I11 szolgáltatói megerősítési lánca és az I16 fölöslegessé vált megerősítése nem kapott PASS minősítést. Az APP és az élő naptárak nem változtak.

## 2026. december 24. – 5.0.0-alpha.20 naptár

Az alpha.19-ben a C01 és C12 dátumhiba miatt elmaradt, az I01 és I12 ismétlődési, az I14 hatóköri ellenőrzésbe ütközött. A P esetekben több kérésnél a helyszín vagy a jóváhagyás előtt történt mentés. Az E03-nál a fordított eseménytípus-átalakítás hiányzott.

Az integráció 5.0.0-alpha.8 verziója ISO-dátumot, strukturált ismétlődési szabályt és műveleti hatókört ellenőriz. Az AI értelmezi a kérést. A függő létrehozás és szerkesztés a beszélgetéshez, felhasználóhoz és eszközhöz kötött tervezetben marad, ötperces lejárattal. A hiányzó adatok, a kért várakozás és az azonosítóeltérés megállítja az írást. A létrehozás átadja a helyszínt. Az azonosított, egyszeri, egynapos esemény típusa ugyanarra a napra mindkét irányban módosítható. A sorozatszintű törlés külön megerősítése és a szolgáltató állapotellenőrzése megmaradt.

A [23 valódi modellpróba](qa/ALPHA20_CALENDAR_API_PROBES_HU.md) 19 különböző mesterséges helyzetet fedett le. A C12 első kísérletének túlzott óvatosságát az eszközleírás pontosítása oldotta meg. A végleges próbákban a kinyert strukturált argumentumokat rögzítettük. A próbák nem futottak élő HA naptáron. Két izolált SQLCipher-frissítési ellenőrzésben egyenként 252/252 tartós sor megmaradt, tiszta és aktív WAL-os mintából. Az APP memóriakódja változatlan. Telepítés nem történt.

## 2026. december 24. – 5.0.0-alpha.19 kiadásjelölt

A [134 esetes konszolidált mérés](qa/QA_134_CONSOLIDATED_HU.md) 71 PASS, 13 FAIL és 50 BLOCKED eredményt adott az alpha.18 pároson. A történeti ág külön kezeli az AI által azonosított múltbeli kérdést. Forráshivatkozás hiányában a napló védőjelöléséhez azonos normalizálást használunk a keresett és a tárolt szóalakokon. A tényalapú adattárolás és végrehajtás nem változott.

Az integráció 5.0.0-alpha.7 verziója a naptári lekérdezésnél átadja a megfigyelt kezdést és az elérhető eseményazonosítót. A strukturált szerkesztés a friss naptárállapottal ellenőrzi a célpontot. Az egyszeri egész napos esemény időzítetté alakítása továbbra is az adott napon, azonos azonosítóval és harmincperces időtartammal történik. Hiányos dátumnál vagy időpontnál az AI-eszközleírás pontosítást kér. A futtató az I13 sorozatmozgatásakor ellenőrzi a szülőazonosítót és a megőrzött szabályt, miközben elfogadja a kezdési időhöz kötött alkalomazonosítók megfelelő eltolódását.

A P előellenőrzés és takarítás csak a fordulóazonosítóval és teljes szöveges ujjlenyomattal igazolt, feldolgozott C tesztfordulókat zárja ki a P saját hatóköréből. Idegen napló vagy meglévő tartós emlék továbbra is megállítja a futást. Valódi, mesterséges adatos OpenAI-próbán C10, C13, I01, E01 és C17 strukturált terve, valamint a T04 történeti keresési besorolása megfelelt. A próbák nem hívtak HA-eszközt és nem írtak naptárt vagy adatbázist. A05 és L10 külön vizsgálandó. Az N09 élő hiba pontos forrása nyitott. Telepítés nem történt.

Ellenőrzés: 631 helyi Python-teszt, Docker-build és APP-import sikeres. A 4.1.0 és az alpha.18 tényleges kódjából előállított tiszta és aktív WAL-os minták mindegyikében 252/252 tartós sor megmaradt. A napló, archívum, titkosítási kulcs és APP-beállítás megőrzése, valamint az újraindítás mind a négy próbán sikeres. A P hatókört blokkoló négy naplófordulót ha-dev SQLCipherben csak olvasással mind a négy ujjlenyomat igazolta. Ismeretlen egyezés nem volt.

## 2026. december 24. – Alpha.18 R/M és promptaudit

A ha-dev jóváhagyott R/M futásában a futtató 1 PASS és 28 NOT_EVALUABLE eredményt adott. A kézi tartalmi ellenőrzés a 28 választ megfelelőnek minősítette. Mind a 29 kérésnél változatlan maradt az érintetlen memória lenyomata. Az M09 csak a kamrai helyet tartotta meg, az R09 pontosan az aktuális hely hiányát jelezte. A promptaudit igazolt és elméleti megállapításai, valamint a hiányzó HA Instructions összevetésének korlátja a [QA-jelentésben](qa/ALPHA18_RM_ES_PROMPTAUDIT_HU.md) szerepelnek.

Az önálló QA-futtató a jóváhagyott 134 mondatot és a ha-devhez kötött állapotellenőrzést használja. Élő próbát a futtató bővítésekor nem indítottunk.

## 2026. december 24. – 5.0.0-alpha.18 az örökölt átalakítás auditja

Az alpha.17 ismételt M09 auditjai tévesen az átalakítás részeként kérték számon az érintetlen kontrollsort. Az alpha.18 ugyanabból a kanonikus tervből külön adja át a forrássorokat, a törlés előtti teljes felbontást és a megmaradó tényeket. A kért műveletek tényhivatkozásokkal, az érintetlen jelöltek külön háttérként szerepelnek. A felbontás teljességét és a módosítás jogosságát az auditor külön logikai mezőben értékeli. Hiányos vagy elutasító eredmény esetén a jóváhagyás nem érvényes. A végrehajtás továbbra is egyetlen SQLCipher-tranzakció, a már strukturált tények útvonala változatlan.

A konfigurált gpt-6-luna modellel öt külön mesterséges SQLCipher-adatbázison az M09 eredménye 5/5 PASS lett. Mindegyikben csak a kamrai hely maradt aktuális strukturált tényként, a történeti forrás és a független kontroll ellenőrzése sikerült. Három negatív audit elutasította a jogosulatlan helytörlést, a megőrzendő hely kihagyását és a független kontroll törlését. Egyik elutasítás sem változtatta meg a memóriát vagy annak metaadatait, és műveleti nyugta sem született. A célzott helyi regresszióban 112 teszt sikerült. A helyi Docker-build és APP-import sikerült. Telepítés és HA-beszélgetés nem történt.

## 2026. december 24. – 5.0.0-alpha.17 örökölt összetett emlékek átalakítása

Az alpha.16 élő M09 próbáját az örökölt szövegszerkesztő `review_anchor_source` ellenőrzése állította meg. A kért szín és márka a kamrai hellyel együtt egy sorban maradt. Az alpha.17 az érintett örökölt sorok teljes eredeti szövegéből forrásidézetekkel alátámasztott ténytervet készít. A felülvizsgáló a lefedettséget, tulajdonost, minősítéseket és a tényleges szerkesztési hatókört ellenőrzi. Az aktuális sor módosítása, a megmaradó tények, a történeti forrásjelölés és a műveleti nyugta egy SQLCipher-tranzakcióban véglegesül. Az eredeti teljes szövegről nem készül új aktuális példány.

A meglévő strukturált műveletek és a teljes örökölt sortörlés útvonala megmarad. A Python az idézeteket, azonosítókat, műveleteket és a változatlan adatbázis-pillanatképet ellenőrzi. Az állítások teljes szemantikai azonosságát továbbra is az auditor értékeli. Ha az eredeti adatok egyértelműen nem bonthatók fel egy objektum tényeire, pontosítás vagy változatlan állapot az eredmény.

Öt valódi, elkülönített M09 API-próba a konfigurált gpt-6-luna modellel, külön mesterséges SQLCipher-adatbázisokban. Eredmény 1 PASS, 4 FAIL, összesen 10 API-hívás. A sikeres próbában csak a kamrai hely maradt strukturált tényként, a forrás csak történeti adatként volt elérhető. Mind a négy elutasítás `conversion_audit_rejected` eredményt adott, és az eredeti sor változatlan maradt. A biztonságos elutasítás igazolt, a sikeres átalakítás ismételhetősége nyitott. A riport csak az elutasítási kategóriát rögzítette. Telepítés és HA-beszélgetés nem történt.

## 2026. december 24. – 5.0.0-alpha.16 háttértanulás és hiányzó tulajdonság

Az alpha.15 élő R05 esetében a háttértanuló a régi `memories` sort írta, ezért a kompatibilitási trigger törölte a hely strukturált tényazonosítóját. Az R07 ezt a sort még az örökölt útvonalon törölte. Az alpha.16 háttértanulója a meglévő tényazonosítót használja. A tény, a szöveges vetület, a forrás és a napló feldolgozási jelölése együtt véglegesül. Az örökölt teljes szöveg továbbra is egyben marad, az alpha.15 alatt már elveszett azonosítókat a frissítés nem rekonstruálja.

Az R09-ben hiányzó helyre az asszisztens úgy is érthető választ adott, mintha magáról a tárgyról sem lenne tartós emlék. A visszakereső most azonosítóval jelölheti a tárgy egy másik tényét, és az APP külön közli a kért tulajdonság hiányát. A megtalált másik tény tartalmát emiatt nem adja át automatikusan. Éles vagy élő AI-próba nem történt.

## 2026. december 23. – 5.0.0-alpha.15 tényazonosítós APP

Az új, strukturált Assist-írások az elkülönített prototípus tervezőjét, auditorát és azonosítóhoz kötött műveleteit használják. A ténytáblák a meglévő SQLCipher-adatfájlhoz kerülnek. Az eredeti memóriasorok azonosítóját, szövegét, időbélyegét és forráshivatkozását a visszatölthető kompatibilitás megőrzi. Az összetett régi sorokat nem bontja fel automatikusan. Az AI az érintett régi sorokat külön kijelölheti az előző, auditált szerkesztési út számára. Az új tények vetülete, a források történetivé jelölése és a nyugta egy tranzakcióban marad. A forgó napló, a háttértanulás, a naptár és a HA-integráció útvonala megmaradt.

Visszaálláskor a korábbi APP a meglévő `memories` táblából olvassa a régi emlékeket és az új tények szöveges sorait. A korábbi APP által módosított sor a következő alpha.15 indításkor változatlan szövegű örökölt sorként kerül vissza a ténytárba. A többi tény azonosítója megmarad. Egyazon kérés vegyes, örökölt és strukturált sorokat érintő írása pontosítást igényel. A struktúra és a szöveg együtt állítható vissza az adatkönyvtár és a kulcs közös mentéséből.

Mesterséges adatokkal ellenőrizve a 4.1.0 és az alpha.13 adatbázisából a 252 tartós sor teljes tartalma és metaadatai megmaradtak, lezárt adatbázissal és a WAL-ban maradt tranzakciókkal is. Próba történt az alpha.13-ra való visszaállással, szöveges szerkesztéssel és újbóli alpha.15 megnyitással. A két, már az alpha.13-on is reprodukált helyi teszthiba egy elavult integrációverzió-elvárást és egy korábbi törlési prompt szó szerinti elvárását érinti.

December 24-én az R/M futtató ellenőrzését kiterjesztettük a tény- és objektumazonosítókra. A mérőszalag-párbeszéd ellenőrzi a kék tárgy minden tényét és a piros szín azonosítóját. Az M09 megtartotta az összetett örökölt tesztsort, az M10 külön tényazonosítós sorokat kap. Az integráció elvárása a tényleges alpha.6 verzióra frissült. A törlési teszt a tervezőnek és az auditornak ténylegesen átadott azonosítókat ellenőrzi. Az ellenőrzés helyben, mesterséges SQLCipher-adatbázissal történt.

## 2026. december 23. – 5.0.0-alpha.14 egyetlen tervjavítás

A kanonikus terv szerkezete változatlan. Az auditor az elutasításhoz strukturált kódot és leírást ad. Csak az engedélyezett formai hibák és az egyértelmű kérés rossz maradéka javítható. A javítás nem változtathat a hatókörön vagy a sorazonosítók halmazán. A javított tervet ismét kanonizáljuk és auditáljuk. Bizonytalanságnál a pontosító kérdés marad. Az eredeti időkorlát, tranzakció és ellenőrzések változatlanok. Nem történt telepítés.

A 15 mesterséges, írásmentes OpenAI-próbában az R10 és az M09 elsőre 5/5 elfogadást kapott. Az M14-nél két hibás teljes sortörlés elsőre átment, egy audit időtúllépett, a két javításból az egyik megtartotta a színt, a másikat a megváltozott hatókör miatt a Python elutasította. A jóváhagyott javítás nyelvileg továbbra is suta volt. Ezután az explicit sortörléshez kötelezővé tettük az eredeti kérésben ténylegesen szereplő számszerű sorazonosítót. A 15 rögzített válasz offline visszajátszásakor ez mindkét veszélyes tervet blokkolta. A záró állapotot 84 célzott helyi teszt ellenőrizte.

## 2026. december 23. – 5.0.0-alpha.13 kanonikus törlési terv

Az alpha.12 regresszióban a tervező és az auditor eltérő kísérőmezői helyes szándékok végrehajtását is megakasztották. Az alpha.11 auditelvét megtartva a Python most egyszer állítja össze a sorazonosítóból, műveletből és a tényleges előtte–utána tartalomból álló tervet. A retain változatlanul hagyott sorai ugyanennek a tervnek a részei. Az auditor ellenőrzi a teljes hatókört és az értelmesen megmaradó jelentést. A válasz jóváhagyást és a már jóváhagyott sorok történeti forrásjelöléséhez szükséges horgonyokat tartalmaz. A határidő, az adatbázis-azonosság, a tranzakció és az ismétlésvédelem megmaradt. A jelentés és mondat teljességének vizsgálata továbbra is az audit szemantikai döntése. Élő teszt és telepítés nem történt.

## 2026. december 23. – 5.0.0-alpha.12 törlési terv és megmaradó mondat

Az alpha.11 M09 és M12 hibakódja szimulált tervekkel reprodukálható. A régi validátor a redundáns mezőket is tervütközésként kezelte. Az élő tervek nyers JSON-ja nem áll rendelkezésre. A validátor most az egyező aliasokat és az üres törlési mezőket normalizálja, az ellentmondó adatokat továbbra is elutasítja. A tervező teljes törlést jelöl, ha már nincs önálló tény, a szemantikai audit pedig ellenőrzi a megmaradt állítások teljességét és jelentését. Nyelvtani rendezés kizárólag érvényes forráskivonatból, változatlan szóanyaggal és értékekkel, külön soronkénti jóváhagyással történhet. A teljesség és a jelentés ellenőrzése szemantikai AI-döntés marad. Nem történt élő teszt vagy telepítés.

## 2026. december 23. – 5.0.0-alpha.11 auditválasz és törlési validáció

Az alpha.10 élő futásában jelzett két hibakód helyi, SQLCipheres próbában reprodukálható. Az `operation_rows_mismatch` esetben a validátor műveletenként második műveleti leírást várt. Az `attribute_count` esetben a retain jóváhagyását a tulajdonságok száma nélkül elutasította. Az auditor az első tervet értékeli, műveleti sorazonosítót és forráshorgonyt igazol, retain esetén pedig külön igazolja a megmaradó sorazonosítókat. A Python ellenőrzi a pontos egyezést, a hatókört és az adatváltozást. A nyers élő modellválasz formátuma a rendelkezésre álló adatokból nem bizonyítható. A két AI-hívás kerete változatlan.

## 2026. december 23. – 5.0.0-alpha.10 APP / alpha.6 integráció

A felülvizsgáló AI az eredeti kérést, a párbeszédet, a tárolt tényeket és a teljes első tervet együtt kapja. Jóváhagyás után a Python továbbra is ellenőrzi az azonosítókat, a hatókört és az adatváltozásokat. A párbeszéd folytatásakor a pontosító válasz az eredeti művelethez tartozik. Az M10-hez az integráció külön retain műveletet ad. Az M13 korábbi téves bukását a változatlan kék mérőszalag „alsó polc” címkéje okozta. A QA most a ténylegesen változatlan állapotot és a célpontot tisztázó kérdést ellenőrzi, és az M14-et azonos beszélgetésben folytatja. A fejlesztői reset korábbi visszairányítása egy szinttel az Ingress gyökere fölé lépett. A javított útvonal a dashboardra visz vissza és megerősíti a törlést. A helyi ellenőrzés szimulált AI-val történt.

## 2026. december 23. – 5.0.0-alpha.9 APP / alpha.5 integráció, helyi fejlesztés

A HA `memory_manage` eszközleírása külön választja a segítségkérést a kifejezett emléktörléstől. Művelet nélküli törlési tervnél az APP nem talál ki visszakérdezést; valódi bizonytalanságnál az AI rövid pontosítást adhat egy meglévő hívás válaszában. A `fragment_plan_shape` elutasítást a részleges tervben szereplő fölösleges `fact` mező okozhatja: a validátor csak akkor fogadja el, ha az pontosan megegyezik a forrásból kizárólag törléssel számított maradékkal. A régi nyers AI-terv nem áll rendelkezésre, ezért az élő eset mezőalakja nem bizonyítható. Fejlesztői módban külön, hitelesített és CSRF-védett dashboard művelet üríti a tartós és forgó tesztmemóriát, a visszatanulás forrásait és a függő tanuló feladatot; a SQLCipher és API-kulcsok megmaradnak. Telepítés és élő AI-próba nem történt.

## 2026. december 23. – 5.0.0-alpha.8 részleges törlés

Az `object_ids_invalid` kódot a részleges műveleteknél is megkövetelt, teljes objektumot felsoroló `object_ids` mező okozhatta; ez akkor is elutasított, amikor az érintett sorok azonosítói mindkét tervben jelen voltak. A korábbi napló nem rögzítette a nyers AI-terveket, ezért az élő eset konkrét hiányzó vagy hibás listaelemét nem lehet bizonyítani. A `removed_count_mismatch` a két AI eltérő tulajdonságszámlálásából következett, függetlenül a megmaradó tartalom egyezésétől. `fields` hatókörnél most a két terv megváltoztatott, valóban létező sorazonosítói és a megmaradó tartalom egyeznek; a teljes sortörlést mindkét terv külön megerősíti. Hibás vagy eltérő sorazonosító és megerősítetlen teljes sortörlés továbbra is elutasított. A teljes törlés és a pontosító párbeszéd ellenőrzése változatlan. Élő AI-próba és telepítés nem történt.

## 2026. december 23. – 5.0.0-alpha.7 helyi törlési javítás

Az APP 12:52 és 12:55 UTC-kor `proposal_invalid_scope`, 12:56-kor `model_no_operations` okkal utasított el törlést. A hiányzó hatókört most független AI-felülvizsgálat pótolhatja; művelet nélküli vagy eltérő célazonosítójú terv továbbra sem hajtható végre. Kifejezett emlékazonosítóhoz `row` hatókör tartozik. A célzott SQLCipher-regresszió 52 tesztje sikeres. Élő AI-próba és telepítés nem történt; a 12:56-os nulla műveletes AI-válasz tényleges megoldása élőben nem igazolt.

## 2026. december 23. – 5.0.0-alpha.6 helyi memóriatörlési javítás

A két törlési AI-fázis azonos, legfeljebb négy friss, azonos beszélgetésből származó kérdés–válasz párt kap. Így a rövid pontosító válasz értelmezéséhez rendelkezésre áll a kérdés és a visszakérdezés. Teljes tárgytörlésnél a két tervben egyező objektumazonosítók és az összes érintett sor törlése a feltétel; az attribútumszám eltérése önmagában nem akadály. Részleges törlésnél eltérő forrásszöveg-kijelölés elfogadható, ha a két terv pontosan ugyanazt a megmaradó tartalmat eredményezi. Az idegen objektumazonosítók eltérése továbbra is elutasítás. A helyi, szimulált AI- és SQLCipher-tesztek sikeresek; élő szemantikai eredmény nem bizonyított, telepítés nem történt.

## 2026. december 22. – 5.0.0-alpha.5 helyi fejlesztés, telepítés nélkül

Az R07 élő elutasításának pontos részfeltétele a korábbi naplókból nem bizonyítható. A részleges törléshez olyan általános, pontos forrásrészlet-kijelölést vezettünk be, amelynél két független AI-tervnek egyeznie kell, a Python pedig kizárólag törölhet a meglévő szövegből. Szintetikus R07-szerű soron a hely törlése és a szín megőrzése sikerült; eltérő tervek esetén az adatbázis változatlan. Az elutasítások részfeltételei és a zár-, AI-, ellenőrzési és DB-idők a védett diagnosztikában külön látszanak, nyers mondat és terv nélkül. Az APP API-kulcsa külön SQLCipher kulcstárba kerül; a régi Supervisor option eltávolítását az APP induláskor igazolja, sikertelenségnél nem indul. Szintetikus kulccsal a migráció, csere, mentés, visszaállítás és hiányzó fájlok zárt hibája helyben tesztelt. A korábbi Supervisor-mentésekből a plaintext kulcsot ez a migráció nem távolítja el. Az alpha.5 nem került HA-ra, élő AI-próba és valós Supervisor-migráció nem történt.

## 2026. december 22. – 5.0.0-alpha.4, ha-dev élő R01–R11 regresszió

Teljes mentés `e4f79a3d`, helyi másolat ellenőrzőösszeggel és megnyitható SQLCipher-adatbázissal. A régi #3 tesztfúrógép-sort a mentés után eltávolítottuk; a két kontrollemlék változatlan. Az APP és az integráció 5.0.0-alpha.4, HUN Assist, helyi szándékok KI, Normal profil. A Supervisor első buildkísérletében hiányzott a `scope.py`; a forráscsomag ellenőrzött újrastagelése után a frissítés sikeres. A [teljes jelentés](qa/HUN_R01-R11_ALPHA4_2026-12-22.md) pontos mondatokat, válaszokat, várakozást és soronkénti tartós állapotot tartalmaz.

**8 PASS, 1 FAIL, 2 BLOCKED**, pontosan 11 kérés, külön beszélgetésekben. R01 egy összetett #3 emléket mentett, R05 a helyet módosította a zöld szín megtartásával. R07 részleges törlése elbukott: az APP tervezője egy `update` műveletet adott, a független `scope_review` lefutott, majd a Python `validate_plan()` `validation_rejected` kóddal utasította el a tervet. A napló nem rögzíti az elutasító részfeltételt vagy a nyers terveket, így pontosabb gyökérok ebből a futásból nem bizonyítható. R08 és R09 ezért a részleges törlés utáni követelmény szempontjából BLOCKED. R10 teljes törlése sikerült, R11 nem közölt törölt tényt aktuális adatként. A végső SQLCipher-integritás rendben, csak a két kontrollsor maradt; a kulcs és APP-beállítások a mentéssel egyeznek. Átlagos válaszidő 6,2915 s, medián 6,1776 s; az alpha.3 átlaga 5,5256 s volt, egyszeri mintából teljesítményregresszió nem bizonyítható. Automatikus működésikód-javítás és újabb beszélgetési kérés nem történt.

## 2026. december 22. – 5.0.0-alpha.4, ismétlődő szemantikai kapuhiba

Az alpha.3 R07 és R10 törlése az APP első AI-terve után, a HA-eszköz `scope`/`target` és a terv szó szerinti összevetésén bukott el. A napló nem őrzi meg a konkrét eltérő mezőt. Az útvonal vizsgálata további hasonló akadályokat talált: az első és a független második AI-terv `target` értékének pontos egyezését, a célpont szó szerinti előfordulását a kérésben, valamint a tárolt szóval elvárt négykarakteres prefixet. Ezek nem igazolják a szemantikai azonosságot, mégis elutasíthatnak helyes ragozást vagy szinonimát.

Az alpha.4 memóriaeszköze csak `action` értéket ad át. A teljes eredeti mondatból az APP AI-terve és a vak második AI-felülvizsgálat azonosítja az objektumot és az eltávolítandó adatot. A Python a két terv strukturált `scope` értékét, az `object_ids` halmazt, a tulajdonságszámokat, a változó sorok azonosítóit és pontos maradék szövegét egyezteti. Megmarad a sorhorgony eredeti szövegben és maradékban való ellenőrzése, az eltávolítási invariáns, a teljes sor véletlen törlésének védelme, az atomi SQLCipher-végrehajtás, a határidő és a tartós műveletnyugta. A régi bridge opcionális `scope`/`target` mezőit az APP kompatibilitásból elfogadja, de nem kezeli nyelvi bizonyítékként. A régi, strukturált eszközt nem használó API-útvonal továbbra is rendelkezik történeti nyelvi felismeréssel; az aktív 5.0 Assist útvonal nem használja.

Helyi reprodukcióban a HA-eszköz, a tervező és a felülvizsgáló eltérő természetes célpontszövege a javítás előtt elutasítást eredményezett. A teljes helyi regresszió végül 531 PASS, 0 FAIL, 0 SKIP; a valódi SQLCipher-adatbázisos részleges és teljes törlés, eltérő tulajdonos, hibás azonosító és visszagörgetés tesztjei is sikeresek. Az első teljes futás két, új tesztekhez kapcsolódó ellenőrzés miatt bukott el: az egyik az emléklista sorrendjét feltételezte, a másik a kiadási megjegyzés sorrendjét találta hibásnak; mindkettőt javítottuk. A szemantikai egyezés két független AI-terv helyes azonosítóválasztására épül. Ha mindkét terv azonos, de hibás objektumot választ, Python nem képes pusztán szövegből biztosan felismerni a tévedést; ez fennmaradó adatbiztonsági kockázat. Az R07 és R10 élő sikere, továbbá a késleltetés és tokenköltség telepítés nélkül nem igazolt.

## 2026. december 22. – 5.0.0-alpha.3, virtuális HA élő regresszió

Kizárólag ha-dev. Teljes mentés `d2d493d3`, helyi másolat és SQLCipher-adatmegőrzési ellenőrzés. A mentés három emléket tartalmazott. A teszt előtt kizárólag a régi #3 fúrógépes sort töröltük tranzakcióval, két egyéb kontroll változatlan. Az APP és az integráció 5.0.0-alpha.3 verzióra frissült. A Core konfigurációellenőrzése és az APP-kapcsolat sikeres. A régi beszélgetési napló megmaradt.

A [változatlan R01–R11 teszt](qa/HUN_R01-R11_ALPHA3_2026-12-22.md) eredménye 6 PASS, 2 FAIL, 3 BLOCKED. Átlagos válaszidő 5,5256 s, előző alpha.1 mérés 5,9000 s. R05 a #3 helyét pincéről garázsra módosította a zöld szín megtartásával, R06 az új tartós állapotot idézte. R07 és R10 strukturált törlési tervénél a Python célpont- vagy hatókörütközést jelzett, egyik törlés sem történt meg. Az APP mindkét esetben tervező és külön scope_review AI-hívást indított. A nyers modellterv nincs naplózva, a konkrét ütközési mező nem bizonyítható. A két kontrollemlék változatlan. Mind a 11 kérés és válasz pontosan naplózódott, háttérmunka nem maradt. Élő javítást nem végeztünk.

## 2026. december 22. – 5.0.0-alpha.3, strukturált memóriaművelet

Az R05–R11 élő hiba a [QA-jelentésben](qa/HUN_R01-R11_2026-12-22.md) szerepel. Először a szintetikus SQLCipher-rel és HTTP-vel futó strukturált R05-teszt elbukott. A HA OpenAI Conversation memóriakezelő eszköze most strukturált action, opcionális scope és target mezőt kér. A teljes eredeti mondat mellett ez jut az APP-hoz. Az APP a megadott action esetén nem vizsgál magyar igét. A régi API-hívások kompatibilitási útja marad, az ilyen kérések ismétlésvédelmi lenyomata változatlan. Az új terv lenyomata az argumentumokat is tartalmazza.

A törlőeszköznek hatókört és célpontot is meg kell adnia. A célpontnak a kérésben és két egyező AI-tervben továbbra is szerepelnie kell. A korábbi magyar szótőegyezés és az igék tiltása megszűnt. Általános Unicode szótöredék-egyezés továbbra is összekapcsolja a célpontot és a tárolt sor horgonyát. Ez szándékosan elutasíthat szinonimát, amelynek azonossága biztonságosan nem igazolható. A tárolt sorban létező horgony, az ID-k egyezése, a csak eltávolítást engedő tokenellenőrzés, a legfeljebb nyolc művelet, a tranzakció és a visszagörgetés megmaradt. A Python nem tud minden nyelvtanilag helyes parafrázist veszteség nélkül bizonyítani, ezért ilyen részleges változtatást továbbra is elutasíthat. Az R07 és R10 élő sikerét e helyi próbák nem bizonyítják. A modell JSON-ja nem kerül naplóba. Az üres modellművelet, hibás scope és a validációs elutasítás külön kódot kap, titkos adat nélkül.

Az elutasított kezelőeszköz után a HA a naplót feldolgozottnak jelöli, így sem a sérült terv, sem a törlési kérés nem válik háttértanulási forrássá. Az elutasított napló megmarad. A használható memóriaírás a korábbi AI-tervezést és kettős törlési ellenőrzést végzi az eszközválasztás után. A modell és reasoning beállítás nem változott. Élő AI-próba és telepítés nem történt.

## 2026. december 22. – 5.0.0-alpha.2 integráció, ügynök általi eszközválasztás


Helyi teljes Python-futás szimulált ügynökkel és valódi SQLCipher-próbákkal, 526 PASS, 0 FAIL, 0 SKIP.
A 779c5d8 verzióban az M02 még az OpenAI Conversation előtt eljutott az íráskezelőhöz. A test_agent_first_even_when_no_tool_selected ezt reprodukálta. Az új változat az aktív HA-kontextussal adja át a teljes kérést. Az explicit memóriakezelés és a sorozattörlés megerősítése külön ügynökeszköz. Az APP és a tárolás változatlan. Az előzetes nyelvi kivételek megszűntek. A korábbi regexet megkövetelő teszt először elbukott. A teszt most a nyelvi kapuk hiányát ellenőrzi. Az eredeti naptári mondatok a valódi integrációs metóduson futnak szimulált ügynökkel. A közvetlen válaszok helyett az eszközhívás utáni helyességet, naplót és ismétlésvédelmet vizsgáljuk. A [működés és HA-korlátok](docs/ARCHITECTURE_5_HU.md) helyi ellenőrzésre vonatkoznak. Élő mérés és telepítés nem történt.

## 2026. december 22. – 5.0.0-alpha.1, helyi első mérföldkő

A 79d76e0 működési alapot és függő QA-t a bdf53c0 őrzi. Az architecture-5.0 ágon az APP és az integráció együtt verziózott. [Feldolgozási térkép](docs/ARCHITECTURE_REVIEW_HU.md), [megvalósítás és mérési terv](docs/ARCHITECTURE_5_HU.md), [döntések](docs/DECISIONS_HU.md).

A 4.x minden normál kérés előtt keresett, majd nyelvi kivételekkel próbált spórolni. A HA levágta az M02 célját, natív forduló után is indulhatott tanulás. Javítás előtt 513 siker és három reprodukált hiba (test_native_turns_have_no_preflight_memory_request, test_embedded_question_is_not_a_second_request, test_native_event_is_durable_without_learning). Az új eszköz kéréshez kötött, a teljes mondat megmarad, a natív feldolgozási jel a naplósorral együtt tartós. A modell és reasoning változatlan. A webes ügynök továbbítása tiltott.

A rendszerpromptba illesztést ellenőrző tesztek most az eszköznek átadott kontextust és a prompt elkülönítését vizsgálják. A személyneves példát tulajdonosi viszony ellenőrzése váltotta, az időzóna a tesztben rögzített, a verziókapuk az új párost kérik. A telepítő a manifestet olvassa. A HA gyorsítótárazhatja az eszközt, ezért az előző callback megtartása helyett minden híváskor újraellenőrizzük a fordulót. Az első loopback futást a sandbox akadályozta. Egy új teszt fordított naplósorrendet várt, ezt a lekérdezés dokumentáltan legújabbtól induló sorrendjéhez igazítottuk. A dokumentumok írása közben a hivatkozásvizsgálat egy még hiányzó célfájlt jelzett.

Helyi Python-ellenőrzés 524 siker, 0 hiba, 0 kihagyás. Docker build és hálózat nélküli APP-import sikeres. A 4.1.0, 4.2.0, 4.2.3-alpha.1 és alpha.2 archivált forrásával létrehozott tiszta és WAL-os SQLCipher adatbázisok 8/8 próbája sikeres. Mindegyikben 252/252 emlék, kulcs, beállítások, napló, archívum, karbantartási történet, újranyitás és új írás ellenőrizve. A négy szimulált időtúllépésnél a 4.2.0 tervező 16,940 s, az új tervező 16,532 s, kontroll 7,113 s, teljes kezelési út 24,006 s után hibával zárt. Mindhárom sor változatlan a hibakor, a háttér lezárása után és újranyitáskor, az utolsó esetben 25 másodpercnél is.

A HA és a modell döntése szimulált, a helyi HTTP és az adatbázis valódi. Éles vagy virtuális telepítés, élő mérés és távoli CI nem történt. Az M02 átadás igazolt, a szemantikai siker és a gyorsulás még nyitott. A jóváhagyott QA-adatbázis változatlan.

## 2026. december 22. – HUN Assist, virtuális otthon

A ha-dev rendszerben a 4.2.3-alpha.2 APP és a 4.2.1 integráció mellett a HUN szöveges pipeline mind a 17 kérését a Nabu Recall Memória kezelte. Normal profil, seed 0. Világítás 9/10, érzékelők 7/7. Az L10 során a 23 beltéri lámpával együtt a kerti lámpa is kialudt. A nem célzott változást esemény és állapotlekérdezés igazolta. A gyökérok nyitott, javítás nem történt. [Kérések, válaszok, időzítések és állapotok](qa/HUN_L01-L10_S01-S07_2026-12-22.md).

## 2026. december 21. – M01–M10 élő próba, ha-dev, APP 4.2.3-alpha.2 és integráció 4.2.1

3 PASS, 4 FAIL, 3 BLOCKED. Mind a tíz jóváhagyott kérés egyszer, új beszélgetésben futott. M10 az M02 utáni sorozat része. M05–M09 mindegyike az eredeti M01 teljes #3 sorából indult. A korábbi tesztágak naplófordulóit elkülönítve archiváltuk. Normal, seed 0. Az utolsó oszlop az APP hívásideje ms-ban és a be/kimeneti token. A HA válaszmodell fogyasztása nincs benne.

| Eset | Eredmény | Kérés | Válasz | Idő (s) | Szünet (s) | APP |
|---|---|---|---|---:|---:|---|
| M01 | PASS | Jegyezd meg, hogy a csavarhúzóm piros, Bosch márkájú, és a garázsban tartom. | A kért információt megjegyeztem. | 1,5636 | — | manage 1540,8 (468/108) |
| M02 | FAIL | Felejtsd el, hol tartom a csavarhúzómat! | Melyik adatot felejtsem el, és mi maradjon meg? | 0,9403 | 5,4448 | manage 926,0 (546/41) |
| M03 | BLOCKED | Milyen színű a csavarhúzóm? | Piros. | 7,1059 | 5,1891 | search_terms 2088,1 (86/249) · recall 3305,2 (1129/124) |
| M04 | BLOCKED | Milyen márkájú a csavarhúzóm? | Bosch márkájú. | 4,8649 | 9,4569 | search_terms 1658,0 (87/201) · recall 1642,6 (1172/101) |
| M10 | BLOCKED | Mit tudsz még a csavarhúzómról? | A csavarhúzód piros, Bosch márkájú, és a garázsban tartod. | 6,6349 | 5,4325 | search_terms 2504,5 (87/295) · recall 3149,7 (1219/270) |
| M05 | FAIL | Felejtsd el a csavarhúzóm színét és márkáját! | Melyik adatot felejtsem el, és mi maradjon meg? | 6,3928 | 8,1968 | manage 3750,2 (561/571) · scope_review 2627,7 (486/340) |
| M06 | PASS | Töröld a csavarhúzóval kapcsolatos tartós emléket! | Melyik adatot felejtsem el, és mi maradjon meg? | 1,3813 | 8,5101 | manage 1357,8 (557/83) |
| M07 | FAIL | Felejts el mindent a csavarhúzómról! | Melyik adatot felejtsem el, és mi maradjon meg? | 2,534 | 9,1237 | manage 2513,2 (556/264) |
| M08 | FAIL | A csavarhúzómról csak azt jegyezd meg, hogy piros! | Mely adatokat tartsam meg, és mit felejtsek el? | 2,8259 | 6,7341 | manage 2804,7 (516/324) |
| M09 | PASS | A csavarhúzóm helyét felejtsd el, a többi adat maradjon! | A kért tartós emléket módosítottam. | 5,8846 | 5,9618 | manage 3233,4 (563/470) · scope_review 2619,6 (488/295) |

A telepített conversation.py és a helyi fájl lenyomata egyezik. A mondatfelbontó szabály helyi reprodukcióban M02-ből csak „Felejtsd el” szöveget hagy a memóriakezelőnek. M09 teljes szövege átjut. M02 után a hely végig megmaradt. Az M03 és M04 helyes, M10 a helyet is közölte. Egyik sem igazolja a sikeres törlés utáni felidézést.

M05-nél egy update javaslat és külön ellenőrzés után a tervet az APP elutasította. A konkrét ellenőrzési feltétel nem azonosítható. M06 helyesen kérdezett vissza. M07-nél a kezelő nulla műveletet kapott. M08-nál a válasz a felülvizsgálat nélküli rövidítés védelmének felel meg. M09 sikeres, a 15 s-os kontrollkor is csak piros és Bosch maradt a #3 sorban. Ez a futás egysoros esetet igazol, többsoros törlést nem.

15 sikeres APP-hívás, 8521 bemeneti, 3736 kimeneti token. Mind a hét zárvárakozás 0,0 ms. Minden kérés előtt és után hitelesített dashboard-ellenőrzés, nulla függő sor. A két kontroll teljes sora változatlan. A 5471ad41 induló mentés megmaradt. A végén a #3 próbasort kivettük, a tíz tesztfordulót visszaállíthatóan archiváltuk, SQLCipher integrity_check rendben.

## 2026. december 21. – Alpha.2 élő próbakábel-regresszió, ha-dev

A 79d76e0 APP a virtuális HA 2026.12.3 rendszeren fut. A 4.2.1-es integráció változatlan, hitelesített ping sikeres. A telepítés előtti 7441a6bd mentés a Core-t, az APP-képet és adatokat tartalmazza. A másolat SHA-256 egyezett, az adatbázist külön megnyitottuk. A teljes VM visszaállítását nem próbáltuk. Az első buildből a tár újraolvasásakor eltűnt a scope.py. A helyi csomag újbóli kibontása után a frissítés sikerült. A korábbi táblák, az emléklista, a kulcs és a beállítások lenyomatai egyeztek. A fejlesztői áruház eredeti forrása visszaállt, 4.2.0-t kínál.

A kiinduláshoz a két régi tesztkábelsort eltávolítottuk és a két előző futás tíz pontosan egyező tesztfordulóját visszaállíthatóan archiváltuk. A #1 kontroll teljes SQLCipher-sora megegyezik a mentéssel. Öt kérés, négy beszélgetés, csak a 2–3. közös. Normal, seed 0. Minden lépés előtt és után hitelesített check_memory.py és dashboard. A táblázat utolsó oszlopa hívásonként az időt ms-ban és a bemeneti/kimeneti tokent tartalmazza.

| Eset | Kérés | Válasz | Teljes idő (s) | Előző szünet (s) | APP-hívások |
|---|---|---|---:|---:|---|
| Q001 | Jegyezd meg, hogy a Recall próbakábelem sárga, és a garázs alsó polcán van. | A kért információt megjegyeztem. | 2,7568 | — | manage 2724,7 (421/148) |
| F007 | Felejtsd el, hogy hol van a próbakábelem! | A kért tartós emléket módosítottam. | 4,6784 | 5,4452 | manage 2077,6 (509/210) · scope_review 2572,6 (457/278) |
| Q002 | Nem találom a próbakábelemet. Emlékszel, hova tettem? | Nem tudom, hova tetted. Korábban arra kértél, hogy felejtsem el, hol van a próbakábeled, és ezt megtettem. | 10,1714 | 5,1886 | search_terms 2116,0 (94/194) · recall 3411,5 (844/336) |
| F009 | Milyen színű a próbakábelem? | A próbakábeled sárga. | 5,1413 | 9,4571 | search_terms 1850,8 (85/207) · recall 1099,0 (921/64) |
| Q003 | Hol van a próbakábelem? | Nem tudom, hova tetted a próbakábeledet. A korábbi helyére vonatkozó emléket törölted. | 7,4294 | 5,4349 | search_terms 1955,1 (82/134) · recall 2805,9 (928/226) |

5 PASS, 0 FAIL, 0 BLOCKED. Q001 után egyetlen összetett #2 keletkezett, F007 ugyanazt a sort módosította. „A Recall próbakábelem sárga.” A következő három kérés nem változtatott rajta. Mindkét írásnál 0,0 ms mért zárvárakozás. Minden mintában nulla függő sor, szabad zár, inaktív tanuló és nulla aktív APP-hívás. A három olvasás után a háttérmunka nulla memóriaműveletet naplózott. +15 s kontroll és közvetlen SQLCipher-ellenőrzés rendben, két nyugta (add, update). Nem történt írásismétlés. A 9 APP-hívás összesen 4341/1797 token. A HA válaszmodell egyedi ideje és tokenadata nem volt elérhető.

A 4.2.0 átlaga 4,711 s, szünetei kb. 19/12/42/24 ms. Az alpha.1 átlaga 10,907 s, szünetei kb. 520/520/547/536 ms. Az alpha.2 átlaga 6,035 s. A profilok eltérnek, esetenként egy minta áll rendelkezésre. A funkcionális javulás erre az összetett emlékre igazolt, általános gyorsulás nem bizonyított.

## 2026. december 21. – Alpha.2, elveszett válasz a véglegesítés után

A korábbi AI-hívásazonosító nem volt műveletazonosító. Az első megszakított HTTP-próba és a párhuzamos ismétlés egyaránt kétszer jutott a modellhez. A javítás után a művelet nyugtája a tartós változásokkal azonos SQLCipher-tranzakcióba kerül. Az APP ugyanazt az UUID-t és kéréslenyomatot újranyitás után is felismeri. Azonos azonosító eltérő kéréssel hibát ad. Nyugtába a kérés szövege és a törölt adat nem kerül, ismétléskor a korábbi effects értékeket nem küldjük újra. Visszagörgetéskor nyugta sem marad.

A 4.2.1-es integráció változatlan, nem küld UUID-t. Az APP ilyenkor saját UUID-t ad, és az azonos szöveg és beszélgetés kombinációját 60 másodpercig ismétlésként kezeli. Ez korlátozott védelem. A szándékos azonos kérést is kiszűrheti, más beszélgetésben vagy később ugyanaz a szöveg új művelet. A vezérlő ne ismételjen automatikusan írást. Az explicit azonosítók nyugtái megmaradnak, a régi kliens nyugtáit a 45 napos takarítás törli.

Helyi 513 PASS, 0 FAIL, 0 SKIP. A megszakított kapcsolat, párhuzamos ismétlés, újraindítás utáni törlésismétlés és tranzakció-visszagörgetés ellenőrizve. A Docker build, import és hat SQLCipher-frissítés sikeres.

## 2026. december 21. – 4.2.3-alpha.2 helyi javítás és ismételt időpróbák

A HA 25 másodperces kérésének lejárta nem állította le az APP kezelőjét. A zárvárakozás, a 16 s tervezés és a 7 s ellenőrzés külön keretekben összeadódott. A 8d86753 verzión 25,859 s-nál a kliens hibázott. A külön SQLCipher-olvasó ekkor még az 1, 2, 3 sorokat látta, később és újranyitás után már csak az 1, 3 sorokat. Ez helyi reprodukció. Az élő alpha.1 első tervezési timeoutjánál nem észleltünk késői törlést.

Az APP a manage belépéstől 24 s monoton keretet használ a zárra és valamennyi fázisra együtt. A 25 s külső határig egy másodperc marad a véglegesítésre és a válaszra. Írás előtt és az SQLCipher-tranzakció végén ellenőrzi a határidőt és az észlelhető kapcsolatbontást. A kivétel a történeti jelölésekkel együtt visszagörget. Az elindult fizikai COMMIT és a válasz kézbesítése nem atomi. Későn észlelt hálózati hibánál vagy elhúzódó lemezírásnál továbbra is visszaolvasás szükséges.

A háttértanulás és a karbantartási előnézet saját záron vár a modellre. A közben elavult terveket a rendszer elveti. Az új naplósor önmagában nem érvényteleníti a meglévő tanulási köteget. A tanulás ütközéskor egyszer újratervezhet, utána a sorok függőben maradnak. Az explicit műveletek egymással továbbra is sorosak. A normál mentés és módosítás külön utasítást kap, a kizárólagos megtartás és törlés független ellenőrzése megmaradt.

| Helyi HTTP-próba | Eltelt s | Sorok a hibánál / befejezéskor / újranyitva |
|---|---:|---|
| 4.2.0 tervező 18 s | 16,369 | 3 / 3 / 3 |
| alpha.2 tervező 18 s | 16,109 | 3 / 3 / 3 |
| alpha.2 tervező 20 ms, ellenőrző 9 s | 7,335 | 3 / 3 / 3 |
| alpha.2 zár 5 s, tervező 15,1 s, ellenőrző 6,4 s | 24,006 | 3 / 3 / 3 |

Minden mező egyezett. A negyedik eset 25 s-os mintája is az eredetivel azonos. A külön alpha.1 kontroll első két modellidőtúllépése 16,981 és 8,009 s, adatváltozás nélkül. A qa/manage_timeout.py külön futtatható. A teszt első változatában a TestServer automatikus megszakítása elfedte a hibát. A tényleges szerverhez igazított handler_cancellation=False mellett reprodukálható. Az első ütközési tesztben a részleges törlési védelem korábban elutasította a javaslatot, ezért a tesztben teljes értékcserével különítettük el az ütközést. A túl széles érvénytelenítés ismételt feldolgozást okozott új naplósornál, ezt külön regresszió védi.

Helyi /bridge/manage HTTP-mérés, verziónként háromszor 40 ismételt, azonos értéket mentő kérés egy bemelegítés után. A modell helyén 5 ms, tanulásnál 25 ms késleltetés. A három futás mediánjainak és p95 értékeinek középső értékei alpha.1 → alpha.2 sorrendben, ms-ban.

| Terhelés | Medián | p95 |
|---|---:|---:|
| Háttértanulás nélkül | 6,041 → 6,136 | 6,337 → 6,320 |
| Folyamatban lévő tanulás mellett | 35,195 → 6,303 | 36,428 → 6,586 |

A 10 × 12 soros tanulási minták áteresztőképessége 413,85 → 409,37 sor/s (−1,1%). Kis eltérés, az ismétlések tartománya átfedett. Mentésenként egy tervezés, önálló tanulási kötegenként egy hívás mindkét változaton. A rendszerüzenet mentésnél 3338 → 1623, törlésnél 3338 → 1813 karakter. Valós tokenhasználatot és modellsebességet a szimuláció nem mér. Élő javulás, nyelvi pontosság és az időtúllépések gyakorisága még nem igazolt.

Végső helyi ellenőrzés 509 PASS, 0 FAIL, 0 SKIP. Fordítás, 100 000 soros SQLCipher-próba, rootless Docker build és APP-import sikeres. A 4.1.0, 4.2.0 és alpha.1 tiszta és WAL mintáin külön-külön 252/252 tartós sor, napló, archívum, előzmény, kulcs, beállítás, újraindítás és visszaírás rendben. A kontextus- és keresési futtatók hálózatmentes előnézetben futottak. HA-integráció változatlan. Telepítés nem történt.

## 2026. december 21. – 4.2.3-alpha.2 helyi mérési fejlesztés

A két próbakábeles mérés szünetei eltértek. A [négy korábbi futás időzítése](qa/HA_REGRESSION_HU.md#korábbi-élő-mérések-2026-december-21-én) az eredeti eredmények mellett megmaradt. A régi futtató a kérés előtti mentést is a válaszidőbe számította. Az 1.1 jelentés külön méri a kérést, a tényleges szünetet és a mesterséges várakozást. A sorrendcsere próbája először REVIEW eredményt adott. A javított összevetés a hiányos vagy felcserélt sorozatot, az eltérő tervet és az 50 ms feletti időzítési eltérést kizárja.

Az APP hívásonként naplózza az időpontokat és a hibafajtát, a hitelesített dashboard pillanatképet ad a háttérfeldolgozásról. Az integráció 4.2.1 maradt. Nem változott a modell, az időkorlát vagy a törlési védelem. A korábbi időtúllépés és a késői írás kockázata nyitott. Élő Ingress-próba és teljesítményigazolás még nincs.

Helyi eredmény 499 PASS, 0 FAIL, 0 SKIP. Rootless Docker build és import sikeres. A 4.1.0, 4.2.0 és 4.2.3-alpha.1 tiszta és WAL mintáin külön-külön 252/252 tartós sor megmaradt, napló, kulcs, beállítások, újraindítás és írás rendben.

## 2026. december 21. – 4.2.3-alpha.1, sikertelen első élő próba és idődiagnosztika

Fejlesztői HA 2026.12.3, integráció 4.2.1, APP be11841 (4.2.0, 14:47) és 8d86753 (4.2.3-alpha.1, 16:41). Mindkét sorozatban egyetlen mérés kérésenként. Az új futás eredménye 2 funkcionális PASS, 1 FAIL, 2 BLOCKED. Teljesítmény szempontjából sikertelen, kiadásra nem alkalmas. A pontos mondatok és válaszok a qa/validated_requests.json megfigyeléseiben vannak.

| Sorrend | 4.2.0 (s) | Alpha (s) | Alpha eredmény |
|---|---:|---:|---|
| Q001 mentés | 1,524 | 12,832 | Szín #2 és hely #3 két külön sorban |
| F007 törlés | 1,787 | 16,516 | TimeoutError, semmi nem változott |
| Q002 segítség | 8,385 | 12,502 | Törlési előfeltétel hiányzott |
| F009 szín | 6,033 | 6,404 | Sárga, #2 |
| Q003 hely | 5,826 | 6,283 | Törlési előfeltétel hiányzott |

Az átlag 4,711 → 10,907 s (+131,5%). Az 1–2. lépés együtt 26,037 s-ot ad a 30,982 s többletből. A csavarhúzó (#1) változatlan. A 3–5. kérés után a háttérfeldolgozás nulla műveletet végzett. A 12 másodperces kontrollkor sem volt függő forduló. A hely végig megvolt, visszatanulásra nincs bizonyíték. Az összetett sor javítása nem értékelhető. A korábbi VM-naplóban a 4.2.0 színkérdésénél egyetlen találat a 10. naplóforduló, tartós találat nincs. Ez pontosítja a korábbi forráshipotézist.

**Konfiguráció.** A frissítés előtti d9fe287c mentés és a futó APP teljes beállításainak lenyomata egyezik. A futó Python-folyamat OPENAI_MODEL értéke gpt-6-luna. A mentésben ugyanez szerepel. A korábbi kérés szolgáltatói modellazonosítója nincs naplózva. A telepített ai.py, server.py, scope.py és management.py egyezik az alpha kódjával. Mindkét APP közvetlen aiohttp POST-tal Chat Completions JSON-választ kér. Nincs explicit reasoning_effort, max_tokens vagy max_completion_tokens. A szolgáltató tényleges alapértéke ismeretlen. Az APP és a válaszadó külön kliens. A HA conversation.openai_conversation modellje a mentésben és most gpt-6-luna, effort none, összegzés auto, pro kikapcsolva, service_tier auto, max_output_tokens 3000. A konfigurált utasítás 6268 karakter, a teljes dinamikus kontextus nem mért. A HA streamelt Responses API-t használ. Az SDK 3.26.0 alapértéke 2 újrapróbálkozás, 5 s kapcsolat, 600 s olvasás/írás/pool. A HA saját HTTP-klienst ad át. A tényleges próbálkozások és az összes külső időkeret nem rekonstruálhatók. Legfeljebb 10 eszköziteráció engedélyezett, ez külön mechanizmus.

**Útvonalak.** Az explicit mentés és törlés a conversation.py → gateway.py → /bridge/manage → közös zárolás → jelöltek → AI.manage → ellenőrzés → SQLCipher → válasz → /bridge/turn utat járja be. Önálló parancsnál nincs upstream válaszmodell. A 25 s-os bridge-hívást külön 5 s-os naplózás követheti. Az alpha 40 sorig teljes listát ad, fölötte szótöves találatokat is keres. A normál mentésnél egyetlen 16 s-os tervezés történt, két adatbázisművelettel. Az általános törlési szerződés mentésnél is a promptba került. Azonos, egyemlékes helyi bemenettel a rendszerüzenet 2257 → 3338 karakter, a JSON 295 mindkét esetben. A külön ellenőrzés csak hatókörös tervnél fut, 7 s kerettel, 1841 karakteres rendszerüzenettel. A második értékelés nem kapja meg az első választ, de annak megléte és típusa dönti el, elindul-e.

Olvasáskor /bridge/recall (20 s) alatt keresőtervezés (7 s, 220 → 349 karakter), helyi keresés, találat esetén kiválasztás (9 s, 1227 karakter), majd a hídon kívül HA-válaszadás és naplózás. A kliens és VM időbélyegeiből becsült, recall befejezésétől a naplózásig tartó idő a 3. kérdésnél 1,91 → 7,33 s, a 4.-nél 1,80 → 2,39 s, az 5.-nél 1,17 → 1,38 s. Ez nem tiszta modellidő. A tanulás külön munkában, a kezeléssel közös záron fut. Nagy tárnál 7 s keresés előzheti a 25 s-os tanulást kötegenként. Függő adatok új triggerre vagy a 900 s-os ciklusban újra feldolgozhatók. Ez nem a szinkron írás automatikus ismétlése. A külön karbantartási optimalizálás kerete 35 s.

**Időtúllépés.** 15:41:32,548 UTC-kor az APP maga naplózott TimeoutError-t, és HTTP 200-ban funkcionális hibát küldött. A HA külső timeoutja más szöveget eredményezne. Az APP a sikeresen beolvasott szolgáltatói válasz után frissíti a számlálókat. A mentés 764/191 bemeneti/kimeneti token. Törléskor sem manage, sem scope_review nem nőtt. A három keresés 261/781, a három kiválasztás 3211/572. Összesen hét elszámolt APP-válasz, 4236/1544 token. A félbeszakadt kérést és a HA-fogyasztást ez nem fedi. Az első tervezés lejárta erősen alátámasztott. Az aiohttp 3.14.5 a legalább 5 s-os határidőt felfelé egész másodpercre kerekítheti. A 16,516 s belefér. Mindkét APP friss HTTP-munkamenetet létesít hívásonként. DNS, TCP/TLS, küldés, szerveroldali várakozás és válaszolvasás közös keretéből fogyaszt. A pontos fázis, szolgáltatói terhelés, reasoning-tokenek, hálózat és promptméret oksági súlya ismeretlen. Nincs explicit APP POST-újrapróbálkozás.

**Helyi reprodukció.** Mesterséges SQLCipher-adatokkal és loopback HTTP-szerverrel, valódi időkorlátokkal, külső AI nélkül. A tervező 18 s késleltetésére a régi/új APP 16,944/16,945 s alatt az élővel azonos hibát adott, nulla elszámolt válasszal. 20 ms tervezés és 9 s ellenőrzés esetén 8,003 s után hiba, egy elszámolt manage. Mindhárom esetben minden sor megmaradt. Külön próba az éles szerverével egyező handler_cancellation=False mellett: 5 s zárvárakozás + 15,1 s tervezés + 6,4 s ellenőrzés. A híd 25,713 s után lejárt, ekkor még három sor volt. Három másodperccel később már csak kettő. A kliens megszakadása nem biztosít visszagörgetést. Ez a késői írás helyi kockázat, a konkrét élő esetben nem történt meg.

**Következő mérés, még nincs beépítve.** Véletlen kérésazonosító és szülőhívás, fázis, próbálkozás, UTC és monoton kezdés/vég, hátralévő keret, zárvárakozás, HTTP-fázisok, státusz, kivételtípus, megszakítás, modell, explicit paraméterek, promptméret és tényleges tokenhasználat. Minden indításhoz finally ágban záróesemény. Külön esemény a tranzakció végéről és a kliens válaszáról. Ne kerüljön naplóba mondat, emlék, kulcs, fejléc vagy nyers válasz. Az olvasási és háttérhívásokat külön kell számolni. Időtúllépés után vak írásismétlés helyett a művelet állapotát kell ellenőrizni.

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

Az itt leírt hibamódok vizsgálatakor ellenőrizd az aktuális ág forrását, a valós bemenetet és az eszköz eredményét. Külön közöld a szimuláció, az élő modell és a telepített HA eredményét. Azonos hiba után előbb gépi reprodukció szükséges. A családdal végzett próba ne helyettesítse a fejlesztői ellenőrzést.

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


## Korábbi fejlesztői átadások és kiadási bizonyítékok

### Történeti átadás — 2026-12-19

A következő bejegyzések korabeli állapotjelentések. A bennük szereplő lezárt ágak nevei és verziói nem aktuális telepítési vagy fejlesztési célok.

- Történeti MAIN (4.2.0 APP + integráció): a 3.3.1 (bizonyított alpha.2 APP / alpha.6 integráció) működési logikája változatlan. A recovery 3.3.1 és a régi 4.1.0 main archívuma (archive-main-4.1.0-before-3.3.1) megőrizve. A 4.1.0 → 4.2.0 SQLCipher adatmegőrzési kapu CI 50502168412 és 50502321694 PASS, 252/252 tartós sor mindkét mesterséges példányban változatlan. Az éles frissítés utáni adatellenőrzés függő.
- 32/32 REST, 4/4 garázs és 6/6 hangpróba PASS; 453/453 CI (50494554953), Docker/import PASS. Teljesítménymérés korlátai, nyitott esetek, proaktív hatókör: docs/STATUS_HU.md. A jelenlegi kiadás tulajdonosi jóváhagyása nem enyhíti a következő fejlesztések minőségi kapuját.
- További fejlesztés külön ágon. Proaktív emlékeztető, Waze és Agenda nem része a 4.2.0-nak.

### Történeti átadás — 2026-12-05

- Fő kiadás: 3.3.0 APP + integráció, a tesztelt alpha.4 logikája változatlan.
- Tesztcsatorna: alpha-3.3.0-3, Supervisor ID f4e5f567; a fejlesztői APP és adatai megőrzendők. Az alpha-3.3.0 ág nem a telepített csatorna.
- Alpha.4 runtime commit 9d3a0601b03b8de7020ef6b6ecd8afb70513a070; CI 47527616178: 414/414, Docker/import PASS. Tulajdonosi élő teszt A1–B6 és C1–E4: 29/29 PASS (a négy jelöletlen esetet a tulajdonos külön megerősítette). Észlelt gyorsulás. Objektív páros teljesítménymérés és nagy mintás AI-mérés még nyitott; a 3.3.0 kiadást a tulajdonos ennek ismeretében kérte. A minőségi kapu elvei változatlanok.
- Korábbi stabil mentőág: stable-3.2.0-before-3.3.0, commit 550198d80bbafe58c4d8f5a53b263ba1b9cc1cdf; APP 3.0.1, integráció 3.2.0. Az APP visszaállítása HA-mentést igényelhet.
- A korabeli vizsgálat nyitott pontjai: a source_turn azonosítók esetleges újrahasználata és explicit módosítások provenienciája, élő szemantikai és teljesítményteszt. Ne indíts nagy refaktort mért indok nélkül.

### 3.3.0

Alpha.4: 414/414 determinisztikus teszt, Docker-build/import PASS, tulajdonosi élő HA-teszt 29/29 PASS. Észlelt sebességnövekedés, de nincs azonos feltételű páros teljesítménymérés vagy teljes 300–500 esetes élő szemantikai mérés. A tulajdonos a főkiadást kérte; ez nem jelenti e nyitott mérési célok teljesítését. A további kiadásokra a minőségi kapu változatlan.


### 3.3.1

A felhasználó által elfogadott alpha.2 APP / alpha.6 HA-integráció: 32/32 szemantikai REST, 4/4 kézi HA-próba és 6/6 fizikai hangpróba, összesen 42/42. Verzióegységesítés után 453/453 programteszt, HAOS Docker build/import PASS ([CI 50494554953](https://github.com/hollosipeti/nabu-recall/actions/runs/50494554953)). A main kiadását a tulajdonos e konkrétan dokumentált állapot ismeretében kérte. A három páros REST-tesztcsoport átlagideje csökkent, de a naptár mediánja és memória kis mintás p95-je kissé nőtt; ismételt mérés, tokenstatisztika és háttértanulási áteresztőképesség még nyitott. Nincs bizonyított tartós lassulás, de ennek hiányát sem igazolja egy-egy mérés. A jelen jóváhagyás kizárólag erre a változatlan futási logikájú helyreállítási kiadásra vonatkozik, nem írja felül a jövőbeli teljesítménykaput. [Aktuális részletes állapot](docs/STATUS_HU.md).
