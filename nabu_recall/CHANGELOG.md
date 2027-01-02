## 5.3.5

- A **Mi történt?** oldal fordulónként mutatja a kérdést, a választ és a műveleti nyomvonalat. Fejlesztői módban a hibajelentés a felismert hitelesítő adatok kitakarásával tölthető le.
- Ütköző tartós emléknél az Assist pontosítást kér. A kifejezett javítás ugyanabban a fordulóban végrehajtható.
- A régi Supervisor-kulcsmező eltávolítása előnyben részesíti az alkalmazássocketet. Régebbi Supervisoroknál az APP saját tokenje marad a tartalék út.

## 5.3.5-alpha.4

- Ütköző tartós emléknél az Assist megmutatja a régi és az új értéket, majd pontosítást kér. A világos javítás ugyanabban a fordulóban végrehajtható.

## 5.3.5-alpha.3

- A régi Supervisor-kulcsmező eltávolítása a Supervisor által biztosított alkalmazássocketen fut, ha az elérhető. A régebbi Supervisorokon a meglévő APP-token használható.

## 5.3.5-alpha.2

- A Mi történt? nézet a naplóból mutatja a kérést és a választ. Együtt látszanak az azonos beszélgetés fordulói, a legutóbbi beszélgetés alapból nyitva.
- Fejlesztői módban a hibajelentés egy kattintással tartalmazza a beszélgetés szövegét és nyomvonalát. A felismerhető hitelesítő adatok kitakarva jelennek meg.

## 5.3.5-alpha.1

- A Mi történt? Web UI összekapcsolja az Assist és az APP műveleti nyomvonalát. A legutóbbi 30 kérés részletei újraindításig érhetők el.
- A megosztható hibajelentés kategóriákat, igazolt állapotokat és mért időket tartalmaz.

## 5.3.4

- Megújult Web UI. A tartós emlékek összetartozó mezői egy kártyára kerültek, a listák kereshetők.
- Fejlesztői módban a két memórianézetben kijelölhetők a törlendő sorok. A teljes tesztmemória törlése a Memóriakezelésbe került.
- A helyi ismétléskeresés és a régi, szöveges emlékek külön AI-elemzése a Memóriakezelésből érhető el.

## 5.3.3

- Az Agenda a használható HA-naptárszínt, ennek hiányában az Agenda beállított színét, végül az alapértelmezett kéket használja.
- Ha a tartós mentés ellenőrzése időtúllépéssel megszakad, az Assist közli az okot és a mentés elmaradását. A pontosítás továbbra is a ténylegesen többértelmű kérésekhez tartozik.

## 5.3.3-alpha.1

- Az Agenda megjeleníti a HA feloldható témaszíneit. Hiányzó vagy érvénytelen HA-szín esetén a Recallban megadott tartalékszínt használja.
- A tartós mentés ellenőrzésének időtúllépésekor az Assist jelzi, hogy az ellenőrzés megszakadt és a mentés elmaradt.

## 5.3.2

- Az Agenda a már elmentett munkahely-kapcsolatot összeköti a hely címtényével. Az „útja” közterületnév és a sorvégi irányítószám támogatott. A házszám és a megadott irányítószám egyezése továbbra is szükséges.
- A túl széles strukturált memóriaszerkesztési jelöltlistát az APP a mezőnevek nélkül is ellenőrzi. Az eredeti biztonsági korlát és a kétértelmű kérés pontosítása megmarad.

## 5.3.2-alpha.2

- A strukturált memóriaszerkesztés a túl széles találatlistát mezőnevek nélkül is ellenőrzi. Az eredeti biztonsági korlátok és a kétértelmű kérés pontosítása megmarad. A javítás a mentést, módosítást, törlést és megtartást végző közös APP-útvonalat érinti.

## 5.3.2-alpha.1

- Az Agenda feloldja a személy munkahelyét a már elmentett munkahely-kapcsolat és a hozzá tartozó címtény alapján. Az „útja” típusú közterületnév és a cím végén megadott irányítószám is érvényes. A geokódolás továbbra is ellenőrzi a házszámot és a megadott irányítószámot.

## 5.3.1

- A visszavont tények helyi szűrése megőrzi a független naplótalálatokat és ugyanannak az értéknek a másik tárgyhoz tartozó előfordulását. A segédtábla értékei kimaradnak az OpenAI-kérésekből. A kifejezett történeti visszakeresés megmaradt.
- A naplóban újrapróbálható vagy elvethető az átnézendő tanulás. Nagy memóriánál a teljes releváns entitások előnyt élveznek.
- A lámpavezérlés kezeli a javított magyar helyiségalakokat, a két lámpára vagy a teljes világításra szóló kéréseket és a magyarázó mellékmondatot. A bizonytalan hatókör továbbra is pontosítást igényel.
- Az üres kombinált jelöltlista nem indít választóhívást. Az APP újrahasználja az OpenAI HTTP-munkamenetét. A kiadási CI futtatja a Lovelace-tesztet és az 5.3.0 APP tiszta/WAL adatmegőrzési próbáját.

## 5.3.1-alpha.2

- A visszavont érték szűrése a keresett tárgyat is figyelembe veszi. Másik tárgy azonos értéke továbbra is visszakereshető. A HA-integráció verziója 5.3.1-alpha.1.

## 5.3.1-alpha.1

- A visszavont tények helyi szűrése megőrzi a független naplótalálatokat. A visszavonási tábla szövege nem kerül az OpenAI-kérésekbe. A kifejezett történeti keresés és a 45 napos napló megmaradt.
- A naplóban újrapróbálható vagy elvethető az átnézendő tanulás. A nagy memóriánál a teljes releváns entitások előnyt élveznek a kiegészítő friss jelöltekkel szemben.
- Az üres kombinált jelöltlista nem indít választóhívást. Az APP újrahasználja az OpenAI HTTP-munkamenetét.

## 5.3.0

- Stabil HA-integráció és APP. A Tartós emlékek nézetből megadott pontos `#azonosító` a kijelzett sort törli, a meglévő törlési nyugtával. Szomszédos emlékek megmaradnak.
- Az Agenda megőrzi az olvasható listát akkor is, ha egy naptár írási képessége nem kérdezhető le. A kártyáról időzített és egész napos esemény hozható létre, és megerősítés után egyszeri esemény törölhető.
- A `combined` keresés választható. Az alapértelmezett `reference` a korábbi keresőutat használja. Az alapmodell `gpt-6-luna`; a már megadott modellbeállítás frissítéskor megmarad.
- A magyar lámpapontosítás megőrzi az ellenőrzött helyiséget és a felajánlott lámpákat. A több célpontot érintő és az emeleti, kizárásos kérések célvédelme is bővült.
- Először az APP-ot frissítsd, majd a HA-integrációt. Az integráció frissítése után teljes HA Core-újraindítás szükséges.

**APP 5.3.0-beta.2 DEV-javítás.** A Tartós emlékek nézet pontos `#azonosító` szerinti törlése az ottani sorra vonatkozik. A strukturált emlék törlése a meglévő tranzakcióval és törlési nyugtával történik. A HA-integráció változatlanul 5.3.0-beta.4.

## 5.3.0-beta.5

- Az Agenda megjeleníti az olvasható eseményeket akkor is, ha valamelyik naptár írási képessége nem kérdezhető le. Frissítési hibánál a kártya kiírja az elérhető hibakódot.

## 5.3.0-beta.4

- Az Agenda-kártyán létrehozható és megerősítés után törölhető az egyszeri naptáresemény. Az APP verziója 5.3.0-beta.1.

## 5.3.0-beta.3

- A lámpákra visszakérdező párbeszédben a „mindet” pontosítás a felajánlott lámpákra vonatkozik. Az APP verziója 5.3.0-beta.1.

## 5.3.0-beta.2

- HA-integrációs javítás a több célpontot megnevező lámpakérésekhez, a helyiségen belüli pontosításhoz és a névvel megadott emeletekhez. Az APP verziója 5.3.0-beta.1.

## 5.3.0-beta.1

- Előzetes HA-integráció és APP a kombinált, strukturált memóriakereséshez.
- Az APP `recall_search_mode` beállítása `reference` módban a korábbi keresést használja. A `combined` mód külön választható.
- A tartós adat és a kulcs a meglévő helyen marad, az index memóriában épül fel.
- Új telepítés alapértelmezett memória-modellje a `gpt-6-luna`. A korábban kiválasztott modellbeállítás megmarad.

## 5.2.9 — az Agenda menetidő-frissítése és az irányítószám felismerése

- HA-integráció 5.2.9, APP 5.2.3.
- Az Agenda az előértesítés után is frissíti a becsült menetidőt és az indulási időt. A küldési nyugta megakadályozza az ismétlést.
- A címfeloldó a külön megadott magyar irányítószámot az irányítószámmezővel ellenőrzi. A házszám pontos ellenőrzése megmarad.

## 5.2.8 — indulás előtti értesítés

- HA-integráció 5.2.8, APP 5.2.3 változatlan.
- Globális előértesítési idő 0–60 perc, alapérték 10; a számított indulási idő és küldési nyugták változatlanok. Személyre szabott mobil és Assist üzenet.
- A beállításokból közvetlen hivatkozás a HA műveletekhez; próbaértesítés személy alapján vagy a korábbi kézi telefoncéllal, mentés nélkül.
- HACS-os vagy kézi integrációfrissítés után kötelező a teljes Home Assistant Core-újraindítás.

## 5.2.7 — egyszerűsített integrációs beállítások

- HA-integráció 5.2.7, APP 5.2.3 változatlan.
- Natív hozzáadás, szerkesztés és törlés a személyek, helyszínek és naptárszínek listájában; egyetlen görgethető űrlap.
- A próbaértesítés külön adminisztrátori művelet; mentéskor nem küld üzenetet. A külső szolgáltatások engedélyei megmaradnak.
- Kártyánkénti naptárválasztás: új üres lista örökli az integráció beállításait. Korábbi explicit üres felülírás megmarad.
- A ha-dev böngészős teszt igazolta a beállítások mentését, az Agenda-kártya betöltését és a meglévő beállítások és adatok megőrzését. A fizikai telefonos kézbesítés és a hallható bemondás nem ellenőrzött.
- HACS-os vagy kézi integrációfrissítés után kötelező a teljes Home Assistant Core-újraindítás (`ha core restart`).

## 5.2.6 — magyar helyiségpontosítás és Google-eseményazonosítás

- HA-integráció 5.2.6, APP 5.2.3.
- Az egyértelmű rövidített és ragozott magyar helyiségnevek is igazolják a lámpakapcsolás célját.
- UID nélküli naptártalálatból az áthelyezés a beszélgetés friss lekérdezése és az eredeti Google-esemény alapján állapítja meg az azonosítót.
- A DEV Assist próbái a magyar helyiségpontosítást és az UID nélküli, kétirányú Google-áthelyezést igazolták. A fizikai automatikus értesítést és a hallható automatikus bemondást ezen a verzión nem mértük újra.

## 5.2.5 — az 5.2.4 éles regresszióinak javítása

- HA-integráció 5.2.5, APP 5.2.3.
- A lámpavezérlés megkülönbözteti a helyiség és az eszköz pontosítását.
- A naptárközi áthelyezés a friss naptártalálatból pótolhatja a hiányzó eseményazonosítót.
- Az alapból kikapcsolt ArcGIS a magyar Agenda-beállításokból engedélyezhető. Magyar utcacímet csak sikertelen, pontatlan vagy többértelmű Photon-találatnál kap. Az Agenda kijelzi az automatikusan felismert személyt.

## 5.2.4 — az 5.2.3 éles regresszióinak javítása

- HA-integráció 5.2.4, APP 5.2.3.
- Naptáríráskor a beállított alapértelmezett naptár az elsődleges. A natív Google-áthelyezés ellenőrzött, nem ismétlődő eseményhez érhető el két írható, azonos fiókban lévő Google-naptár között.
- Az áthelyezés megőrzi az egyedi Google-emlékeztetőket, a kiterjesztett mezőket, az Agenda-hozzárendeléseket és a küldési nyugtákat.
- A betűjeles házszám az ellenőrzött cím része. A hangos indulási lekérdezés közvetlenül az Agendát használja.
- A natív kapcsolási eszköz célját az aktuális kérés vagy a tényleges eszközhelyiség igazolja. A kiadási kapu része az összeállított prompt és az eszközleírások egyeztetése.
- Az indulási időt a DEV Assist szöveges bemenetén, a naptárközi áthelyezést valódi Google-tesztnaptárakkal ellenőriztük. A fizikai kézbesítés és a hallható automatikus bemondás ezen a kiadásjelölten nem volt újramérve.

## 5.2.3 — Agenda-címfeloldás és egységes magyar beállítások

- Kiadási verziópár: APP 5.2.3 és HA-integráció 5.2.3.
- Az Agenda a szöveges célt ellenőrzött koordinátára oldja fel a választott Photon-végponton. A naptári helyszín olvasható marad. A kártya külön jelzi a bizonytalan címet, a szolgáltatáshibát és a hiányzó útvonalat.
- Helyszín nélküli kézi eseményhez az APP egyértelmű tartós címténye is használható. A naptárban megadott konkrét helyszín elsőbbséget élvez. Az APP olvasási művelete AI-hívás nélkül fut.
- Megszűnt a helyadatkor-korlát. A meglévő esemény-hozzárendelések, küldési nyugták és APP-adatok megmaradnak a frissítéskor.
- A magyar beállítások egyetlen űrlapon szerkeszthetők. Az Agenda-kártyát a frontend verziózott címen tölti be.
- Az automatikus mobil- és Assist-művelethívásokat, valamint az ismétlésvédelmet rögzített idővel igazoltuk. A fizikai telefonos kézbesítés és a hallható bemondás még nem ellenőrzött. [Agenda használata](../docs/AGENDA_PHASE1_HU.md)

### 5.2.3-alpha.1 — Agenda-címfeloldás és egységes beállítások

- Fejlesztői verziópár: HA-integráció 5.2.3-alpha.1 és APP 5.2.0.
- A Waze ellenőrzött célkoordinátát kap. Az Agenda az otthont a HA-ból, az egyéb célokat mentett helyből, HA-zónából vagy Photon-címfeloldással azonosítja. A naptári helyszín olvasható marad. A kártya külön jelzi a címfeloldási és az útvonalhibákat.
- A Waze az utolsó érvényes HA-pozíciót használja. A helyadatkor mező automatikusan kikerül a mentett beállításból. Az esemény-hozzárendelések és a küldési nyugták a meglévő Agenda-tárolóban maradnak.
- A magyar beállítások egyetlen űrlapon szerkeszthetők. Az Agenda-kártya a frissítéshez verziózott JavaScript-URL-t kapott.
- Az automatikus mobil- és Assist-művelethívásokat, valamint az ismétlésvédelmet rögzített idővel igazoltuk. A fizikai telefonos kézbesítés és a hallható bemondás még nem ellenőrzött. [DEV-eredmények és kiadási feltételek](../docs/STATUS_HU.md#523-alpha1--agenda-címfeloldás-és-beállítások)

## 5.2.2 — Automatikus Agenda-indulás a HA-integrációban

- Kiadási verziópár: HA-integráció 5.2.2 és APP 5.2.0.
- A HA-személy adja a nevet és az aktív helyzetforrást. Az egyértelmű Companion-értesítési cél automatikusan választható, és kézzel is felülírható. A duplikált személyrekordok egy választásként jelennek meg, az eseményhivatkozások és a küldési nyugták megmaradnak.
- A személy, célhelyszín és időpont alapján automatikus indulási becslés készül. A globális kapcsoló szabályozza a küldést. Az Agenda az egyértelmű címkezdő személynevet is felismeri, és külön jelzi a becslés hiányzó előfeltételét.
- Az automatikus értesítési műveletek igazoltak. A fizikai telefonos kézbesítés és a hallható bemondás még nem ellenőrzött.
- Kiadási ellenőrzések: 705 Python-teszt, 106 naptárteszt, 19 Lovelace-ellenőrzés, HAOS Docker-build és import, valamint két SQLCipher-adatmegőrzési próba. [Páros DEV-mérés](../docs/STATUS_HU.md#521-és-522-alpha1--páros-ha-dev-ellenőrzés) · [Migráció és visszaállítás](../docs/AGENDA_522_MIGRATION_HU.md)

### 5.2.2-alpha.1 — Automatikus Agenda-indulás

- A név és az aktív helyzetforrás a HA-személytől érkezik. Az ismétlődő Agenda-személyek egy választásként jelennek meg, a korábbi hivatkozások továbbra is feloldhatók.
- A kézi és az Assistból létrehozott eseményeknél az Agenda automatikusan számol, ha rendelkezésre áll a személy, az úti cél és az időpont. A küldést a globális kapcsoló szabályozza. Az egyértelmű címkezdő személynév segíti a hozzárendelést.
- Külön állapotot kapott az elavult helyadat, a hiányzó személy vagy cél, a hiányzó Waze-szolgáltatás és a folyamatban lévő becslés.

## 5.2.1 — Agenda-javítások a HA-integrációban

- A kézzel felvett eseményhez az Agenda kártyán rendelhető személy és indulási emlékeztető. Az Agenda a HA helyi időzónájában kérdezi le a naptárakat, és a hozzárendelt telefon vagy a személy aktív helyzetforrásának friss adataiból számol indulást.
- A személyek és a telefonok az Agenda **Személyek és telefonok** menüjében állíthatók be. Az automatikus mobilértesítést otthon választható Assist-bemondás egészíti ki.
- Rögzített idővel ellenőriztük az indulás előtti csendet, az otthoni és távolléti HA-művelethívásokat, valamint az ismétlésvédelmet. A fizikai kézbesítés és a hallható bemondás nem ellenőrzött.
- Kiadás előtti eredmények: 23 célzott Python-teszt és 19 Lovelace-ellenőrzés PASS. Az F031 mindkét fordulója PASS a ha-dev rendszerben a HA OpenAI Instructions kiegészítésével. [A tesztelt utasítás](../NABU_RECALL_PROMPT.md#mit-szerkeszthet-a-felhasználó) · [Kiadási bizonyíték](../docs/STATUS_HU.md#521--automatikus-értesítési-hívások-és-kiadás-előkészítés)
- Kiadási verziópár: APP 5.2.0 és HA-integráció 5.2.1.

### 5.2.1-alpha.2 — HA-integrációs tesztverzió

- Az Agenda a lekérdezési ablak határait a Home Assistant helyi időzónájában adja át a naptáraknak, így a szűk UTC-időablakból sem esik ki a helyi naptáresemény.

### 5.2.1-alpha.1 — HA-integrációs tesztverzió

- A kézzel felvett eseményhez az Agenda kártyán rendelhető személy és indulási emlékeztető. A becslés a hozzárendelt telefon vagy a HA-személy aktív helyzetforrásának friss adatait használja.
- A személyek és telefonok egy menüben állíthatók be. Az automatikus mobilértesítést otthon választható Assist-bemondás egészíti ki.

## 5.2.0 — Agenda a meglévő naptárakban

- Az APP és a HA-integráció közös stabil kiadása. A kipróbált 5.2.0-rc.1 működését tartalmazza. Az Agenda a meglévő HA-naptárak eseményeihez kapcsolja az opcionális személyt, helyszínt és indulási emlékeztetőt. Új eseménynél a megadott vagy az alapértelmezett naptárt használja.
- A hozzárendelés stabil esemény- és előfordulás-azonosítóhoz kötött. A Google módosításai és törlései a HA szinkronja után jelennek meg. A rendszer Google-eseménynél a küldés előtt a szolgáltatónál is ellenőrzi az állapotot.
- Egységesebb grafikus beállítófelület, HA-naptárszínek és grafikus tartalékszínek. A régi Agenda-bejegyzések visszaállítható archívumban maradnak, kézi jóváhagyással meglévő eseményhez kapcsolhatók.
- A magyar követő utasítás támogatja a már mentett eseményhez rendelést és az útvonal céljának korrekcióját. A cím szövege nem szolgálhat útvonalírás alapjául. A kéretlen kísérletnél az igazolt naptári mentés adataiból készül a visszaigazolás.
- A fizikai mobilkézbesítést és a családi használat változatos párbeszédeit a tereppróba ellenőrzi. A visszajelzések a következő fejlesztési ciklus alapjai. Frissítés előtt teljes, ellenőrzött Home Assistant-mentés szükséges.

## 5.1.1 — Grafikus Agenda-beállítások

- Az Agenda a Nabu Recall integráció beállításaiból kapcsolható be. A személy, a helyzetkövető, az értesítési cél és a naptár meglévő Home Assistant-bejegyzésből választható ki.
- A helyszínlista szerkeszthető, a Waze és a mobilértesítések külön állíthatók. Kiválasztott telefonra egy próbaüzenet küldhető.
- A Lovelace Agenda-kártyát a Home Assistant automatikusan tölti be. A cím, az időszak, a magasság és a naptárak a kártyaszerkesztőből állíthatók.
- A korábbi YAML-beállítások egyszeri átvétele megőrzi a személy- és helyszínazonosítókat, a meglévő Agenda-programokat és a kézbesítési nyugtákat. A grafikus módosítások azonnal életbe lépnek.
- A memória-, a naptár- és a webkeresési motor az 5.1.0 viselkedését őrzi. Továbbra is előfordulhat, hogy a modell megjegyzett tárgyat HA-eszközként kezel.

## 5.1.0 — Nabu Recall Agenda

- Opcionális Agenda állítható magasságú Lovelace-kártyával, amely a kiválasztott natív naptárakat olvasási módban jeleníti meg. Az Agenda-program személy és helyszín nélkül is menthető.
- Az időzített Agenda-programhoz kérhető Waze-alapú indulási becslés és személyhez rendelt Companion mobilértesítés. A küldés külön engedélyezendő. A tartós küldési foglalás megakadályozza, hogy ugyanarra a célra automatikusan megismétlődjön egy bizonytalan kézbesítés.
- A memóriakezelés az 5.0.2 viselkedését őrzi. Ismert kockázat, hogy a modell egy elmentett tárgy tulajdonságát időnként HA-eszközállapotként értelmezi, így a tartós emlék megléte ellenére kihagyhatja a memóriakeresést. Azonos kontrollkérésnél az 5.0.2 2/3, az 5.1.0-alpha.7 1/3 alkalommal adott helyes választ. A hiba mindkét verzióban előfordult.
- A valódi Waze-menetidőt két szimulált kiindulási pontból igazoltuk. A fizikai mobilkézbesítést az üzemeltető az éles rendszeren ellenőrzi. Az egyik élő webes próbában a hivatalos link csak a keresőeszköz adatai között szerepelt.
- Éles frissítés előtt készíts teljes, visszaállítható Home Assistant-mentést a Core-konfigurációval, a meglévő APP adatbázisával, kulcsaival és beállításaival együtt. Ellenőrizd a mentést, majd frissítsd mindkét komponenst az 5.1.0-ra.

## 5.0.2

- Az elutasított tanulási tervek átnézendők maradnak. Nagy emléktárban a tanulás először a releváns entitások összetartozó tényeit kapja meg.
- A tanulás értelmezését és az általános kérdések megválaszolását az AI végzi. Az ellenőrzött eszközműveletek és írások védelme megmarad.
- A törölt értékek visszatanulás elleni védelmet kapnak, a történeti keresés és az érintetlen tények megmaradnak.
- Javult a többfordulós naptári pontosítás és a naplókeresés ékezetkezelése.

## 5.0.2-alpha.3 — történeti védelem és naptári pontosítás

- A törölt vagy felülírt emlék régi forrása alapján a tanulás külön ellenőrzést kap. Azonos régi tényt a Python is letilt, a történeti visszakeresés megmarad.
- Rövid naptári pontosítás felhasználhatja ugyanannak a beszélgetésnek a friss, egyértelmű naptártalálatát. Írás előtt a szolgáltatói azonosító és jogosultság továbbra is ellenőrzött.
- A naplókeresés ékezet- és kisbetűfüggetlen.

## 5.0.2-alpha.2 — tanulási és válaszadási hibajavítás

- A háttértanulás a teljes szöveg jelentését az AI-ra bízza. Az elutasított műveletek és a történetivé jelölt források továbbra is ki vannak zárva.
- A magyar szövegminták nem írják felül a válaszadó szövegét. A strukturált eszközeredmények alapján érvényesített naptár- és memóriaírási védelem megmaradt.

## 5.0.2-alpha.1 — háttértanulási hibajavítás

- Az elutasított vagy levágott tanulási terv forrása átnézendőként látszik a naplóban. A független érvényes sorok feldolgozása folytatódik.
- A háttértanulás a 160 tényes kereten belül a releváns entitások teljes tényeit részesíti előnyben. Kimaradó releváns csoport esetén a rendszer jelzi a korlátot és az átnézendő sorokat.

## 5.0.1

- A Home Assistant beépített OpenAI-webkeresése és a Nabu Recall ugyanazon az Assist pipeline-on használható.
- A webkeresést az OpenAI Conversation ügynök beállításaiban a felhasználó engedélyezheti. Bekapcsolva a webkeresés a beszélgetés közös kontextusában fut.
- Megmaradt a kizárólagos Assist-jogosultság ellenőrzése és a memória- és naptári műveletek védelme.

## 5.0.1-alpha.2 — ha-dev fejlesztési változat

- Visszaállt a HA OpenAI Conversation beépített webkeresésének használata. A felhasználó által bekapcsolt webkeresés mellett is működik a Recall. Az Assist jogosultságellenőrzése megmaradt.

## 5.0.1-alpha.1 — ha-dev fejlesztési változat

- Az Assist ügynök külön Recall-eszközzel kereshet a nyilvános weben. A keresés önálló OpenAI Responses kérés, amely csak az aktuális mondat nyilvános keresőrészletét kapja meg. A HA OpenAI ügynök beépített webkeresését továbbra is ki kell kapcsolni.

## 5.0.0 — MAIN

- Az OpenAI Conversation ügynök a teljes kérésből választ Recall- vagy natív Assist-eszközt. A Recall ellenőrzi és hajtja végre a strukturált műveletet.
- SQLCipherben tárolt, önálló azonosítójú tartós tények, auditált részleges törlés és igény szerinti átalakítás a régi összetett emlékekből. A 45 napos napló történeti keresése megmarad.
- Titkosított APP-kulcstár és titokmentes diagnosztika. A memóriaírásokhoz tranzakció, határidő és ismétlésvédelem tartozik.
- A naptári tervezet megőrzi a pontosítás és korrekció adatait. Az időzítés egyetlen strukturált mezővel választható ki. A Google eseménytípus-váltás mindkét időhatárt együtt módosítja, az eredeti eseményazonosítóval.
- Az ismétlődő esemény törlésének megerősítése a tényleges célponthoz és hatókörhöz kötött. A beszélgetés támogatja a jóváhagyást, a visszavonást és a bizonytalanságot.
- Az élő ellenőrzés állapotát, a nyitott hibákat és a külső szolgáltatások ellenőrzését a [kiadási lap](../docs/RELEASE_500_HU.md) rögzíti.

## 5.0.0-alpha.20 — helyi kiadásjelölt

- Az integráció megőrzi a függő naptártervezetet a pontosítás és a korrekció alatt, a lemondás eldobja. A naptári eszközök strukturált dátumot, hatókört és helyszínt kezelnek. Az azonosított egynapos esemény típusa mindkét irányban, helyben módosítható.

## 5.0.0-alpha.19 — helyi kiadásjelölt

- A történeti lekérdezés elkülöníti a korábbi állapotot az aktuális tényektől. A törölt forrásnapló védelme forráshivatkozás hiányában azonos normalizálást használ a jelölthöz és a naplóhoz.

## 5.0.0-alpha.18 — helyi fejlesztés, nem telepítve

- Az örökölt átalakítás auditja külön ellenőrzi a teljes felbontást és a kért módosítást. Az érintetlen emlékek csak összehasonlítási háttérként szerepelnek. Végrehajtáshoz mindkét jóváhagyás szükséges.

## 5.0.0-alpha.17 — helyi fejlesztés, nem telepítve

- Részleges szerkesztéskor az auditált örökölt összetett emlék önálló tényekké alakulhat. Az átalakítás, a kért módosítás és a történeti forrásjelölés egy tranzakcióban véglegesül.

## 5.0.0-alpha.16 — helyi fejlesztés, nem telepítve

- A háttértanulás a tényt és a szöveges nézetet együtt frissíti. A meglévő tény és objektum azonosítója megmarad.
- A visszakeresés külön jelzi a keresett tulajdonság hiányát, ha az objektumhoz más tartós tény tartozik.

## 5.0.0-alpha.15 — helyi fejlesztés, nem telepítve

- Az explicit memóriaeszköz az önálló, azonosított tényeket az auditált prototípus műveleteivel kezeli.
- A meglévő szöveges sorok eredeti formában maradnak olvashatóak. A ténynézet és a kompatibilis memóriasorok egy tranzakcióban frissülnek.

## 5.0.0-alpha.14 — helyi fejlesztés, nem telepítve

- Javítható memóriatervhez legfeljebb egy új tervezés engedélyezett, azonos sorokkal és hatókörrel.
- A javított tervet a Python és az auditor teljesen újraellenőrzi. Az audit strukturált elutasítási okot közöl.
- Az explicit sortörléshez a felhasználói kérésben ténylegesen szereplő számszerű sorazonosító kell.

## 5.0.0-alpha.13 — helyi fejlesztés, nem telepítve

- Egyetlen kanonikus törlési terv kerül a szemantikai audithoz és a végrehajtáshoz. A felülvizsgálat jóváhagyást és forrásjelölést ad.
- A megtartott sor ugyanabban a tervben szerepel. A törlés és a nyelvtani rendezés a megmaradó tények szemantikai ellenőrzéséhez kötött.

## 5.0.0-alpha.12 — helyi fejlesztés, nem telepítve

- A törlési validátor az ellenőrzött mezőaliasokat és az üres redundáns törlési mezőket egységesíti.
- Részleges törlésnél a jóváhagyott, önálló tény nélküli sorok törlődnek. Nyelvtani rendezéshez külön auditjóváhagyás és a megmaradó szóanyag ellenőrzése szükséges.

## 5.0.0-alpha.11 — helyi fejlesztés, nem telepítve

- A szemantikai audit műveletenként azonosítót és forráshorgonyt igazol. A Python az eredeti tervet ellenőrzi és hajtja végre.
- A retain művelet a ténylegesen megmaradó és az auditor által jóváhagyott sorokat egyezteti a tulajdonságok megszámolása helyett.

## 5.0.0-alpha.10 — helyi fejlesztés, nem telepítve

- A második AI az első terv szemantikai helyességét és hatókörét ellenőrzi. Az elutasított terv nem írhat az adatbázisba.
- Az alpha.6 integráció külön retain műveletet kínál a már tárolt tulajdonságok kizárólagos megtartásához.
- A fejlesztői memóriaürítés az Ingress alatt a dashboardra irányít vissza, sikerüzenettel.

## 5.0.0-alpha.9 — helyi fejlesztés, nem telepítve

- A részleges törlési terv fölösleges `fact` mezője kizárólag a számított maradékkal egyezve fogadható el.
- Művelet nélküli törlés nem vált ki kitalált visszakérdezést; valódi bizonytalanságnál az AI ugyanabban a hívásban kérdezhet.
- Az alpha.5 HA-integráció eszközleírása megkülönbözteti a keresési segítséget a törléstől.
- Alapból kikapcsolt fejlesztői dashboard művelet egy tranzakcióban törli a tesztmemóriát és a visszatanulási forrásokat.

## 5.0.0-alpha.8 — helyi fejlesztés, nem telepítve

- Részleges törlésnél a két terv módosított sorazonosítóit és a megmaradó tartalmat ellenőrzi a számlálások és a külön objektumlista helyett.
- Részleges hatókörű teljes sortörléshez két, azonos sorazonosítós AI-megerősítés kell.

## 5.0.0-alpha.7 — helyi fejlesztés, nem telepítve

- A törlési terv hiányzó hatókörét a független AI-felülvizsgálat tisztázhatja; a célazonosítók, a megmaradó tartalom és a tranzakció ellenőrzése kötelező.
- Kifejezett emlékazonosító esetén egyetlen sor teljes törlése külön hatókört kapott.

## 5.0.0-alpha.6 — helyi fejlesztés, nem telepítve

- A törlési terv mindkét AI-fázisa ugyanazt a friss párbeszédkörnyezetet kapja.
- Egyértelmű teljes tárgytörlésnél a két tervben egyező adatbázis-azonosítók számítanak, nem a tulajdonságszám.
- Részleges törlésnél az ellenőrzés a két terv által meghagyott tartalmat veti össze; az idegen sorok és tranzakciók védelme megmarad.

## 5.0.0-alpha.5 — helyi fejlesztés, nem telepítve

- Titkosított SQLCipher kulcstár az APP API-kulcsához, külön 0600-as kulcsfájllal; Supervisor options migráció és vissza nem olvasható Web UI mező.
- Műveleti diagnosztika típusokkal, elutasítási kóddal és szakaszonkénti időkkel, tartalmi adatok nélkül.
- Részleges törlésnél az AI által kétszer, egymástól függetlenül kijelölt pontos forrásrészletek eltávolítása; a Python állítja elő a maradékot.

## 5.0.0-alpha.4 — helyi fejlesztés

A memóriaeszköz csak a műveletfajtát adja át; az APP az eredeti teljes kérésből készíttet tervet és független felülvizsgálatot. A természetes nyelvű célpontok szó szerinti összevetése és a négyszeres szótöredék-egyezés megszűnt. A strukturált hatókör, az objektumhoz rendelt sorazonosítók, a módosítások pontos egyezése, az eltávolítási korlát, az SQLCipher-tranzakció és az ismétlésvédelem megmaradt. Élő telepítés és AI-próba függőben van.

## 5.0.0-alpha.3 — helyi fejlesztés

Strukturált memóriaeszköz, ellenőrzött műveletfajta, elutasított írás tanulásának kizárása. A modellből származó tervet a Python továbbra is ellenőrzi.

## 5.0.0-alpha.1 — helyi fejlesztés

Igény szerinti memóriaeszköz, eredeti mondat, atomi naplózás. Az integráció azonos verziója és webkeresés nélküli Assist ügynök szükséges.

## 4.2.3-alpha.2 — 2026-12-21 (helyi fejlesztés, fix-memory-scope)

- Hitelesített háttérállapot és az APP AI-hívásainak külön időmérése. A modell és a törlési védelem változatlan.
- A 25 másodperces HA-kereten belül az APP 24 másodperces határidőt alkalmaz. Lejárt vagy megszakadt kérésnél a mentés előtt ellenőriz, és hiba esetén visszagörget.
- Művelethez igazított tervezőutasítások. A háttértanulás és a karbantartási előnézet AI-várakozása elengedi a memóriazárat. Elavult eredmény nem alkalmazható.

## 4.2.3-alpha.1 — 2026-12-21 (helyi fejlesztés, fix-memory-scope)

- Az APP ellenőrzi a részleges és objektumra korlátozott törlések hatókörét. A jóváhagyott műveleteket együtt hajtja végre.
- A visszavont tényhez kapcsolt régi naplófordulókat külön jelöli történeti használatra. A meglévő sorokat, beállításokat és kulcsot megőrzi. Az élő modell ellenőrzése függőben van.

- A memóriaművelet és az ismétlést megakadályozó nyugta egy tranzakcióban kerül a titkosított adatbázisba.

## 4.2.0 — 2026-12-19 (MAIN kiadás)

- A jóváhagyott 3.3.1 működési alap változatlan; verziószám nagyobb a korábbi 4.1.0 main-nél, így a kiadás normál APP-frissítésként telepíthető, eltávolítás nélkül.
- Kötelező 4.1.0 → 4.2.0 adatmegőrzési kiadási kapu a tényleges archív kód és új konténer között: teljes tartós memória, napló, archívum, karbantartási előzmény, titkosítási kulcs, APP-beállítások, WAL és újraindítás ellenőrzése.
- A proaktív emlékeztető, Waze és Agenda továbbra sem része a 3.3.1 alapnak. Az APP és HA-integráció külön frissítendő. Adatmegőrzési kapu: PASS (252/252 tartós sor mindkét tesztadatbázisban), 453/453 korábbi teszt, Docker/import PASS. Tulajdonosi jóváhagyás a MAIN-re; a recovery ág 3.3.1 marad. Éles frissítés előtt külön APP- és Core-mentés, utána tényleges emlékellenőrzés szükséges.

## 3.3.1 — 2026-12-19 (fő kiadás)

- Az élőben elfogadott APP 3.3.1-alpha.2 és HA-integráció 3.3.1-alpha.6 futtatási logikája változatlan; verziójelölés és kiadási dokumentáció egységesítve.
- 32/32 szemantikai REST QA, 4/4 garázsvezérlési és 6/6 fizikai hangasszisztens-próba PASS.
- Egyedi/ismétlődő naptár, természetes törlési megerősítés, tartós memória és HA-vezérlés ellenőrizve. Proaktív emlékeztető és Waze nem részei ennek a helyreállítási kiadásnak.
- A tulajdonos jóváhagyásával ez kerül a main és a megtartott recovery használati csatornára. A 4.1.0 main külön archív ágon megmarad. A 453/453 automatizált teszt, Docker-build és import PASS. A teljes ismételt teljesítmény-, token- és háttértanulásmérés továbbra is nyitott. A már telepített alfa páros használatához nincs szükség újratelepítésre.

## 3.3.1-alpha.2 — 2026-12-16 (helyreállítási APP és HA-integráció)

- A03.05: a ragos „alkalmát/alkalmait/alkalmat/alkalmakat” naptári objektum a naptári útra kerül. A korábbi R30-javításból az eseménysorozatát/eseménysorozatait alakok célzott visszaemelése.
- A HA- és APP-oldali naptár/memória célpont-ellenőrzés egyezik; explicit emlékparancsok elsőbbsége változatlan. Felismerhető naptármódosítás/törlés nem kerül a tartósmemória-műveletbe vagy háttértanulásba; a napló megmarad.
- Az alpha.1 szótövezős keresése, a naptár végrehajtómotorja, a DB és a natív HA útvonalak változatlanok. Nem kerül át proaktív router vagy 4.x logika.
- APP és integráció 3.3.1-alpha.2; a recovery telepítő igazolt, név szerint engedélyezett ágakat fogad. A naptári törlés tényleges élő újratesztje még szükséges.

## 3.3.1-alpha.1 — 2026-12-16 (helyreállítási APP tesztjelölt)

- A változatlan 3.3.0 helyreállítási alapból indul. Az APP a tartós emlékek visszakeresésénél a már rendelkezésre álló AI és helyi keresőkifejezéseket nem vágja le hat-hat elemre.
- A Snowball magyar szótövező csak a jelöltkeresést egészíti ki; az emlékek szövege, a jelentés szerinti AI-kiválasztás és a név-/azonosság-ellenőrzés változatlan.
- Nincs új AI-hívási lépés vagy új útvonal, nincs tárolóséma-változás. A kiszolgáló csak legfeljebb 34 keresőalternatívát és a korábbi, legfeljebb 160 tartós jelöltet kezeli; az illesztéshez egy sor normalizált alakját helyben gyorsítótárazza.
- A HA-integráció futtatókódja és verziója 3.3.0 marad. A naptár, natív HA, Spotify, explicit memóriaműveletek és forgó napló útvonala nincs módosítva. Kizárólag helyreállítási tesztjelölt, nem stabil kiadás; 4.x ágak érintetlenek.
- A B03.08 problémát két determinisztikus HTTP-teszt (négy mesterséges kérdés) reprodukálja és ellenőrzi. Az eredeti élő eset újratesztje még szükséges.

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
