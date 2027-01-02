# Nabu Recall – kiadási állapot

A főági stabil verziópár **APP 5.3.5 és HA-integráció 5.3.7**. Az APP az alkalmazásboltból frissíthető. Ha a HA-integrációt is frissíted, utána [teljes Home Assistant Core-újraindítás kötelező](../README.md#kötelező-teljes-home-assistant-core-újraindítás).

- [Korábbi verziózott HACS-kiadás](https://github.com/hollosipeti/nabu-recall/releases/tag/v5.3.3) · [Frissítés és visszaállítás](../README.md#4-frissítés-és-visszaállítás)
- A tulajdonos külön recovery APP-csatornája a `recovery-3.3.0-baseline`, a rögzített verzió 3.3.1. [Recovery repository](https://github.com/hollosipeti/nabu-recall#recovery-3.3.0-baseline) · [Helyreállítási dokumentáció](RECOVERY_HU.md)

## 5.3.7 – Naptáresemények kezelése normál fiókkal

A kártyáról a naptár Home Assistant-beli olvasási és vezérlési jogosultságával rendelkező felhasználó is létrehozhat vagy törölhet eseményt, ha a naptár támogatja a műveletet.

## 5.3.6 – Agenda-kártya

A bejelentkezett felhasználók a Home Assistantban számukra olvasható naptárak eseményeit egy oszlopban látják. Az Agenda-kártyán a szerkesztési műveletek adminisztrátoriak. A frissítéshez teljes HA Core-újraindítás szükséges.

## 5.3.5 – főági stabil kiadás

A főági APP és HA-integráció a nyomvonalat, a szöveges DEV-hibajelentést, a Supervisor-socketes kulcsmigrációt és az ütköző emlékek pontosítását tartalmazza. A fejlesztői bizonyítékok az alábbi szakaszokban szerepelnek. [Kiadási megjegyzések](../nabu_recall/CHANGELOG.md#535)

## 5.3.5-alpha.4 – ütköző tartós emlékek

A DEV APP és HA-integráció futó buildje `a027f9c`. Bizonytalan értékcsere esetén az Assist a meglévő és a javasolt értékkel kérdez vissza. A megerősítésig a tárolt adat megmarad. Egyértelmű javítás a szokásos tervezés és független ellenőrzés után külön forduló nélkül menthető. A nyomvonal jelzi, ha az írás megerősítésre vár.

Elkülönített DEV-memóriával, valódi magyar GPT-6-Luna Assisttal hat forduló sikerült. A három ütköző kérés nem változtatta meg a címet. A jóváhagyás után az új cím lett aktuális, elutasításnál ez megmaradt, az egyértelmű javítás pedig elsőre átírta. A munkahely neve és a tények száma végig változatlan volt. Az ütköző kérés egy APP-modellhívással, a jóváhagyott vagy egyértelmű javítás a meglévő két hívással futott. Az elutasításnál a modell üres tervet adott, az APP nem írt. Az élő fordulók 3,19–5,23 mp alatt értek véget. Külön teljesítmény-A/B ehhez a változáshoz nem készült.

Átment 772 Python-teszt, 106 naptárteszt és 36 Lovelace-ellenőrzés. A főág és az éles HA érintetlen.

## 5.3.5-alpha.3 – Supervisor-socket és kulcsmigráció

A DEV-en az APP `1c20d17` buildje és az 5.3.5-alpha.1 integráció fut. A 2026.12.4 Supervisor által adott alkalmazássocket elsőbbséget kap a régi kulcsmező eltávolításakor. A socket hiányában a régebbi Supervisorok saját APP-tokenje használható. Felkínált, de hibás socketnél az APP megőrzi a kulcsot, és elutasítja a nem igazolható migrációt. [Supervisor 2026.11.1](https://github.com/home-assistant/supervisor/releases/tag/2026.11.1)

A korábbi `/addons/ae268072_nabu_recall/info` figyelmeztetés a Core tokenjéhez tartozott. A DEV-en átvizsgált Recall-integrációban és YAML-fájlokban nincs közvetlen Core-tokenes hívás. A korábbi hívó folyamat nincs azonosítva. A `3737f3b` DEV QA-segéd a teljes APP-info helyett a dedikált Ingress-parancsokat használja. A DEV Supervisor naplójában a próba előtt és után egyaránt egy egyező Core-figyelmeztetés és nulla Recall APP-figyelmeztetés volt. [A Core-token kivezetése](https://www.home-assistant.io/more-info/supervisor-token)

A futó DEV APP valódi socketjén az önazonosítás token nélkül HTTP 200-at adott. A migrációs kód szintetikus kulcsot zárt ideiglenes titkosított tárolóba, a valódi Supervisorhoz token nélkül küldte vissza a változatlan opciókat, majd igazolta az opciók és a helyi konfiguráció egyezését. Az ismétlés nem indított migrációt. Régi mező tényleges eltávolítását valós Unix socketes, szimulált Supervisorral igazolta a teszt. A külön Supervisor-teszt-APP-ok nem szolgáltattak pozitív bizonyítékot, az ideiglenes példányokat és image-eket eltávolítottuk.

770 Python-teszt sikeres. A későbbi QA-segéd módosításával az érintett 25 teszt és a valós DEV Ingress-próba is átment. A kontrollált APP-próbában változatonként két 300-as sorozat futott. A medián tartománya 11,38–11,46 ms-ról 11,15–11,38 ms-ra, a P95 14,67–16,05 ms-ról 14,21–14,33 ms-ra változott, az AI- és HTTP-hívásszám azonos. A 8–8 szöveges DEV Assist-próbában mindkét változat helyes válaszokat adott. A jelöltben egy aritmetikai forduló plusz eszközhívást kapott. Az élő minta mediánja 2,15-ről 1,85 mp-re, a P95 6,33-ról 6,95 mp-re változott. A főág és az éles HA érintetlen.

## 5.3.5-alpha.2 – beszélgetés és nyomvonal egy helyen

A DEV-en az APP 5.3.5-alpha.2 `dbeae3d` buildje és az 5.3.5-alpha.1 integráció fut. A **Rendszer → Mi történt?** oldalon a legutóbbi beszélgetés nyitva jelenik meg, és a kérés, válasz és műveleti nyomvonal fordulónként egymás alatt olvasható. A szöveg a meglévő aktív naplóból származik. Fejlesztői módban ugyanaz a beszélgetés egy kattintással letölthető, a felismerhető hitelesítő adatok kitakarásával.

A DEV kétfordulós lámpapróbáján az első kérésre pontosítás érkezett és egyetlen lámpa sem kapcsolt. A válasz után kizárólag a virtuális garázslámpa kapcsolt. Mindkét forduló eredeti szövege és a hozzá tartozó nyomvonal az oldalon, majd egyetlen letöltésben is látszott. Átment 767 Python-teszt, köztük a másik beszélgetéstől elválasztott export, a titokkitakarás, a naplótörlés és az azonosító újrahasználatának ellenőrzése. A párosított helyi HTTP-próbákban az AI- és HTTP-hívások száma az előző buildhez képest azonos maradt, a válaszidők tartományai átfedtek.

## 5.3.5-alpha.1 – Mi történt? (fejlesztői ág)

Az Assist egy véletlen műveleti azonosítóval társítja az APP keresési és írási lépéseit a saját eszközeredményeihez. A telepített APP **Rendszer → Mi történt?** oldala legfeljebb 30 kérés részleteit tartja a memóriában. A megosztható jelentésben kategóriák, állapotok és időmérések vannak. A kérésszöveg, válasz, valódi beszélgetésazonosító, személy- és eszközazonosító nem kerül a jelentésbe.

A nyomvonal az Assist értelmezésétől a naplózásig követi az elérhető műveleti eredményeket. A beszédfelismerés, a hangos lejátszás, a későbbi Agenda-ütemezőfutás és a fizikai kézbesítés külön folyamat. Ha az APP nem kapja meg az Assist befejezését, a már beérkezett APP-lépések külön látszanak.

A DEV-en az APP és a HA-integráció egyaránt 5.3.5-alpha.1, a futó build commitja `b854396`. A 766 Python-teszt, 106 naptárteszt és 36 Lovelace-ellenőrzés átment. A végső build négy magyar Assist-kérése és a kétfordulós virtuális lámpapróba sikeres. Az első fordulóban nulla kapcsolás történt, a pontosítás után csak a célzott lámpa kapcsolt. A nyomvonal mindkét fordulót megkülönböztette. A letöltött jelentésekben a tesztkérések szövege és a jelszó nem jelent meg. Elkülönített DEV APP-adatbázissal, valódi magyar GPT-6-Luna Assist mellett a kényszerített `scope_review`-időtúllépés a pontos hangválaszt és az írás elmaradását adta, nulla új emlékkel és nulla függő tanulási tétellel.

A `d0c1a1e` DEV-build és az 5.3.4 APP / 5.3.3 integráció összevetése négy szöveges HUN Assist-kérés négy ismétlését mérte. Teljes Assist-medián: 2320,0 → 1936,2 ms, P95: 7820,4 → 7203,3 ms. Mindkét mintában 12 eszközhívás történt. Három eset mindkét verzióban 4/4 sikeres. A szenzorkérésnél a referencia eszköznevére építő kezdeti pontozást a tényleges szenzorértékhez viszonyított külön kalibráció váltotta fel. A referencia és a jelölt egyaránt 4/4 helyes szenzorértéket adott. A kis, szöveges minta a mért esetekre vonatkozik. A végső build a referencia-visszaesés címkézését pontosította, amit külön automatizált próba ellenőrzött.

Párosított helyi HTTP-mérésben buildenként két 300-as, bemelegített sorozat futott szimulált AI-val. Sorozatonként 330 modellhívás és 660 HTTP-hívás történt, a 30 bemelegítő körrel együtt. A nyomvonal medián többlete a két összevetésben 0,087–0,567 ms volt. A mért Assist-mintában nem jelent meg végponttól végpontig tartó lassulás. Sem főági összevonás, sem közzététel nem történt.

## 5.3.4 – APP Web UI

A `ui/app-memory-management` ág `e21fa5a` változatát 762 Python-teszt, két böngészős elrendezési próba és a DEV-en futó APP három Web UI-oldalának ellenőrzése igazolta. Az APP frissítése a Web UI-t érinti. A HA-integráció 5.3.3.

## 5.3.3 – stabil javítókiadás

Az APP és a HA-integráció egyaránt 5.3.3. A két javítás DEV-ellenőrzésének bizonyítékai alább szerepelnek.

### 5.3.3-alpha.1 – előzetes DEV-próba

A `fix/agenda-colors-memory-feedback` ág `4035f96` commitjából készült APP és integráció a DEV-en fut. Az Agenda a használható HA-színt, ennek hiányában az Agenda beállított színét, végül az alapértelmezett kéket használja. A tartós mentés külön magyar üzenetben jelzi, ha az ellenőrzés időtúllépése miatt elmaradt a mentés.

Átment 759 Python-teszt, 106 naptárteszt és 36 Lovelace-ellenőrzés. A DEV-ről letöltött verziózott kártyával Chromeban hét szintetikus színpróba is átment. A magyar GPT-6-Luna DEV Assist a kényszerített `scope_review`-időtúllépésre a pontos üzenetet adta, és nem keletkezett új emlék vagy függő tanulási tétel. [F056 és F057](../qa/validated_requests.json)

## 5.3.2 – stabil javítókiadás

A stabil csomag a DEV-en ellenőrzött munkahely-címfeloldási és memóriaszerkesztési javításokat tartalmazza.

### A memóriaszerkesztési jelöltlista javítása

Az APP DEV-commitja `c76245a`, a DEV-integráció 5.3.2-alpha.1. A gyakori strukturált mezőnév által túltöltött jelöltlistát az APP újból ellenőrzi a tények mezőnevei nélkül. Az eredeti név, tulajdonos, érték és a régi szöveges sorok kereshetők maradnak. A kisebb listának a teljes kérésben megnevezett entitáshoz kell tartoznia. Valóban túl széles hatókörnél vagy a teljes entitás ténykorlátjának túllépésekor pontosítást kér.

Az F055 eredeti módosítási és törlési kérésében 147-ről 26-ra, illetve 1-re csökkent a jelöltlista, az első helyezett ugyanaz a tény maradt. A DEV-en a kombinált út 6/6, a referenciaút ellenőrzött kezdőállapotból 5/5 fordulóban sikeres. A módosított érték, a törlés és a többértelmű kérés utáni változatlan adatbázis igazolt. Az első referencia-mentés modell-audit elutasítását külön rögzítettük. 756 Python-, 106 naptár- és 29 Lovelace-ellenőrzés átment. [F055](../qa/validated_requests.json)

### Munkahelyi cél feloldása

A `fix/agenda-workplace-memory` ág DEV-csomagja `566b0ee`. A memóriában már szereplő, ugyanahhoz a helyhez tartozó személykapcsolat és címtény elegendő a „Munkahely” Agenda-célhoz. A címellenőrzés felismeri az „útja” közterületnevet és a sorvégi irányítószámot, a házszám és a megadott irányítószám egyezése továbbra is szükséges.

Két magyar GPT-6-Luna Assist-mondat mentését és a szöveges Assisttal felvett helyi próbaesemény visszaolvasását igazoltuk a DEV-en. A tényleges APP-végponttal és a DEV Core-ba telepített Agenda-kóddal, szimulált geokódoló és Waze-válasszal igazoltuk az indulási becslést. Átment 752 Python-teszt, 106 naptárteszt és 29 Lovelace-ellenőrzés. [F054 próba](../qa/validated_requests.json)

### Rövid teljes DEV-próba

Az 5.3.2-alpha.1 szöveges GPT-6-Luna Assist közös, ötfordulós memóriamintáján mind a referencia-, mind a kombinált út sikeres volt. A további 11 kombinált fordulóból nyolc sikerült. A hőmérséklet- és lámpapontosítás, a naptár írása és visszaolvasása, az általános kérdés és az új emlék mentése átment. A módosítás és a törlés a jelöltlista kapuján elakadt, a köztes visszakeresés ezért a változatlan régi értéket adta. Az F055 reprodukcióban a „helyét” töve mindkét műveletre 147 jelöltet okozott, pedig a kért tény első volt. A 120-as határ az APP-modellhívás és az írás előtt megállította a műveletet. [F055](../qa/validated_requests.json)

Az Agenda verziózott kártyáján egy helyi esemény létrehozása, visszaolvasása és törlése sikerült. A Photon a Nyugati pályaudvart feloldotta. Mesterséges indulóponttal a valódi DEV Waze-művelet négy útvonalat adott, a legrövidebb 9,8 perc volt. A 752 Python-teszt, 106 naptárteszt és 29 Lovelace-ellenőrzés átment. A mobil- és Assist-értesítési hívásokat, valamint az ismétlésvédelmet determinisztikus próbák ellenőrizték. A fizikai kézbesítés és a hallható bemondás nyitott.

## 5.3.1 – stabil javítókiadás

Fejlesztési ág: `fix/530-validated-review`. Az ellenőrzés az APP 5.3.1-alpha.1 és a HA-integráció 5.3.1-alpha.1 csomagjain indult. Az APP 5.3.1-alpha.2 a visszavont érték szűrését a tárgyhoz is köti. A fejlesztői csomagokat a repó commitjára rögzítve telepítettük a ha-dev rendszerre.

- F047–F048. A visszavont tények szűrése lokális, a kapcsolódó régi naplójelöltek kizárásával. A visszavont értékeket tartalmazó helyi segédtábla a visszavonástól számítva legfeljebb 45 napig szükséges a szűréshez. A segédtábla értékei kimaradnak az OpenAI-kérésekből. A kifejezett történeti kérdéshez kiválasztott 45 napos napló továbbra is az OpenAI-feldolgozás része lehet.
- F049–F050. Az átnézendő naplósor tanulása újrapróbálható vagy elvethető. Mindkét művelet megőrzi a naplót. Az újrapróbálás az APP OpenAI-feldolgozását indítja. Nagy memóriánál a teljes releváns entitások férnek be először. Ha a teljes releváns kör továbbra sem fér bele, a módosítás pontosítást igényel.
- F051–F053. Pontosabb lámpahatókör-ellenőrzés, üres kombinált jelöltlistánál kihagyott választóhívás és újrahasznált APP HTTP-munkamenet.

**A fejlesztői próbák csomagjai:** a ha-dev APP 5.3.1-alpha.2 és integráció 5.3.1-alpha.1 (`0379538`). Az integráció élő próbái az azonos integrációs tartalmú `6813792` csomagon futottak. A telepítés előtt a Core- és APP-mentés ellenőrzése sikerült, a visszaállítási tervet szárazon próbáltuk. A teljes helyi kiadási ellenőrzésben 750 Python-teszt, 106 naptárteszt és 29 Lovelace-ellenőrzés sikerült. A 4.1.0, 5.2.0, 5.2.3 és 5.3.0 tényleges APP-kódjával előállított nyolc tiszta és WAL SQLCipher-minta az új konténerben egyenként 252/252 tartós sort megőrzött. A napló, archívum, kulcs, beállítások, újraolvasás és írás is ellenőrzött.

Élő DEV-en a GPT-6-Lunával 10 állapot-visszaolvasásos magyar Assist-forduló és 4 célzott lámpaismétlés sikeres. A verziózott Agenda-kártya elérhető, a beállított naptárak olvashatók. Egy helyi esemény létrehozása, visszaolvasása és törlése sikerült. APP-oldalon valódi modellhívással ellenőriztük a 71 visszavonási nyom melletti naplókeresést, a történeti visszakeresést, az azonos értékű másik tárgy naplótalálatát és a módosítást 168 szintetikus tény között.

Az azonos rövid modellkérésből álló 5+5 próbán az APP HTTP-mediánja 1183 ms-ról 807 ms-ra csökkent. Öt kérés egyetlen új kapcsolattal és négy újrahasználattal futott le. Ez kis minta, teljes Assist-szintű gyorsulást ebből nem állapítunk meg. [Hibák és tételes bizonyítékok](../qa/validated_requests.json)

## 5.3.0 – stabil kiadás

A Tartós emlékek nézet pontos `#azonosító` szerinti törlése a kijelzett sorra vonatkozik. A DEV élő próbájában a #81 törlésekor a #82 és minden további tesztsor megmaradt. Az Agenda olvasása folytatódik, ha egy naptár írási képessége nem kérdezhető le. A kártya lekérdezési hibánál megjeleníti az elérhető hibakódot. A DEV-reprodukció bizonyította ezt a hibaokot. Az eredetileg jelzett éles hibához nem állt rendelkezésre a WebSocket-hibakód. [F045 és F046](../qa/validated_requests.json)

- A 126 fordulós, GPT-6-Lunával végzett DEV A/B mintán a teljes Assist-válaszidő mediánja 4,83-ról 1,17 másodpercre, a P95 7,28-ról 5,78 másodpercre csökkent. A referencia 51/63, a kombinált út 63/63 helyes fordulót adott ezen a mintán. Az APP-ban a `combined` keresés választható, az alapértelmezett `reference` a korábbi keresőút. [A/B-jegyzőkönyv](../qa/ASSIST_AB_ROUTING_529_HU.md)
- A tulajdonos élő, kézi DEV Assist-próbájának eredménye 30/30 PASS a beta.3 állapotban. A közben jelentett vegyes lámpacél, helyiségen belüli pontosítás, emeleti hatókör és „mindet” folytatás külön állapotellenőrzéssel újra lefutott. [Reprodukciók és eredmények](../qa/validated_requests.json)
- A beta.4 Agenda-kártyán létrehozható időzített és egész napos esemény, és megerősítés után törölhető az egyszeri esemény. A fejlesztési páron 740 Python-teszt, 106 naptárteszt és 26 Lovelace-ellenőrzés sikerült. A DEV helyi naptárában igazoltuk a létrehozást, a duplikált mentés megállítását, az elavult kijelölés elutasítását és a törlést. A kártyáról indított Google-írásra és -törlésre ez a DEV-próba nem terjedt ki. [Agenda-kártya használata](AGENDA_PHASE1_HU.md#esemény-létrehozása-és-törlése-a-kártyán)
- A stabil csomag CI-ja az előző 5.2.3 APP tényleges forrásával is ellenőrzi a tiszta és WAL-os SQLCipher-frissítést. Az eredeti előzetes kiadás és annak külön tesztcsatornája történeti referenciaként elérhető. [Előzetes](PREVIEW_530_HU.md)

## 5.2.9 – rögzített stabil fejlesztési alap

A fejlesztési összehasonlítási és visszaállítási pont a `v5.2.9` tag, a kiadási commit `6a7ad09b7253c62e5b76513795b9e799090483e8`. A kiadás az 5.2.3-as APP-csomagot változatlanul használja. [Kiadás](https://github.com/hollosipeti/nabu-recall/releases/tag/v5.2.9)

- A főági CI és a külön naptárregresszió sikeres volt. Lefutott 731 Python-teszt, 106 naptárteszt és 20 Lovelace-ellenőrzés. A 4.1.0, 5.2.0 és 5.2.3 APP-kódból készített tiszta és WAL SQLCipher-minták mindegyikében 252/252 tartós sor megmaradt. [Főági CI](https://github.com/hollosipeti/nabu-recall/actions/runs/52781126787) · [Naptárregresszió](https://github.com/hollosipeti/nabu-recall/actions/runs/52780876092)
- A ha-dev műveleti próbán az előértesítés után is frissült a menetidő és az indulási becslés. Az értesítési hívások nem ismétlődtek. Valódi Photon-hívás feloldotta a megadott, házszám nélküli példacímet. Az 5.2.9 fizikai kézbesítése és hallható bemondása nem ellenőrzött. [Telefonos próbaértesítés](AGENDA_PHASE1_HU.md#telefonos-próbaértesítés)

## 5.2.8 – állítható indulás előtti értesítés

- Az előértesítés globálisan 0–60 perc, alapértéke 10. A telefonos és Assist-üzenet megnevezi a címzettet és a programot. Az indulási becslés és a küldési nyugták megmaradnak.
- A beállítási űrlap hivatkozásáról elérhető adminisztrátori művelet a kiválasztott személy telefonjára vagy kézzel megadott Companion-célra küld próbaértesítést. A mezőértékek mentése nem indít próbaértesítést. [Kiadási ellenőrzések](https://github.com/hollosipeti/nabu-recall/pull/28/checks)

## 5.2.7 – egyszerűsített integrációs beállítások

Az 5.2.7 éles tulajdonosi tesztjén a beállítások, az Agenda, a naptárközi áthelyezés, a lámpa- és hőmérséklet-pontosítás, az indulási idő és az automatikus értesítések PASS eredményt kaptak.

- Az egyetlen görgethető magyar beállítási felületen natív listában szerkeszthetők a személyek, a mentett helyszínek és a naptárszínek. A próbaértesítés külön adminisztrátori művelet. A kártya naptárlistája üres választásnál örökli az integráció beállításait. A korábbi explicit üres felülírás megmarad.
- Az elfogadott ha-dev böngészős próbán a verziózott kártya automatikusan betöltődött. A szintetikus helyszín hozzáadása, szerkesztése, törlése és az űrlap mentése sikeres volt. A meglévő személyek, mentett helyszínek, naptárbeállítások és Agenda-tárolók megmaradtak. A külön próbaértesítési művelet hibás célpontot elutasító ágát ellenőriztük. A fizikai kézbesítés és a hallható bemondás nem ellenőrzött.
- A tulajdonos jóváhagyta az 5.2.7 stabil kiadást az 5.2.3-as APP mellé. [DEV-eredmények és kiadási CI](https://github.com/hollosipeti/nabu-recall/pull/27/checks)

## 5.2.6 – az 5.2.5 éles regressziói

**Éles elfogadás:** a tulajdonos az 5.2.6-os integráción, teljes Home Assistant Core-újraindítás után az F031 lámpapontosításra és az F036 naptárközi áthelyezésre is PASS eredményt jelentett. Mindkét hiba lezárva. Az 5.2.7-alpha.1 párhuzamos F031-javítása lekerült a kiadási tervről. [QA-nyilvántartás](../qa/validated_requests.json)

- **F031, helyiségpontosítás.** A DEV a Downstairs Bathroom nevet, a Földszinti fürdőszoba és Lenti fürdőszoba álneveket, valamint a Main Light elnevezést használta. Az eredeti kérés kapcsolás nélkül pontosítást kért. Az „A lenti fürdőre”, „A lenti fürdőben” és „A lenti fürdőszobában” külön-külön csak a cél lámpáját kapcsolta. A közvetlen fürdőszobai kérés és a garázs pontosítása is sikeres. A több lámpás konyhában eszközre kérdezett vissza kapcsolás nélkül.
- **F036, naptárközi áthelyezés.** Ha a natív lekérdezés UID nélküli eseményt ad, a backend a friss, egyértelmű találatból rögzíti a forrásnaptárt, a címet és az időhatárokat. A forrás friss visszaolvasásából használja a valódi Google UID-t. A natív Google-áthelyezés és az adatmegőrzési ellenőrzés megmaradt. A DEV HUN Assist két ideiglenes Google-tesztnaptárral mindkét irányban sikeresen futott. A szimulált naptárszolgáltatás-válasz kihagyta az UID-t, a modell nem küldött azonosítót, és irányonként egy valódi Google-áthelyezés történt. A Google-visszaolvasás és az elkülönített Agenda-tároló igazolta a mezőket, a személyt, a nyugtát és a duplikációmentességet.

A kétfordulós DEV hőmérséklet-próba és a ténylegesen összeállított utasítások ellenőrzése sikeres a meglévő `gpt-6-luna` modellel. A friss lekérdezés utáni tervezetfolytatás egyetlen próbát enged kizárólag azonos tervezetazonosítóval. A célzott futáson 69 integrált teszt, 106 naptárregresszió és 20 Lovelace-ellenőrzés sikeres. A negatív esetek között elutasított keresési kétértelműség, megváltozott időhatár, címként megadott UID és ismételt írás szerepel. A tulajdonos elfogadta a DEV eredményeket, és sikeres távoli CI esetére jóváhagyta a stabil közzétételt.

## 5.2.5 – az 5.2.4 éles regressziói

| Eset | DEV eredmény | Bizonyíték |
| --- | --- | --- |
| F031, lámpapontosítás | PASS | A szöveges HUN Assist három külön beszélgetésben kapcsolás nélkül kérdezett vissza. Egyetlen kijelölt fürdőszobai lámpával csak az kapcsolt. A több lámpás konyhában és nappaliban a helyiség után az eszközre kérdezett rá. A garázs és a fürdő három lámpája kapcsolt fel, majd a „Kapcsold le mindet!” csak ezt a három lámpát kapcsolta le. |
| F035, betűjeles cím | PASS, szolgáltatói próba | A Photon a pontos utcát és más utcák házszámait adta, pontos cím nélkül. Az Esri ArcGIS az eredeti címhez pontos címpontra adott találatot. Ugyanaz a válasz mind a négy írásváltozatra egyezik, a 8 és a 8/B nem egyezik. Szintetikus indulópontból valódi DEV Waze-művelet számolt 13 percet. Az ArcGIS külön kapcsolható be. |
| F036, naptárak közötti áthelyezés | PASS | Az eredeti két kérés a DEV HUN Assistban futott. Két ideiglenes, írható Google-naptárral irányonként egy lekérdezés és egy szerkesztési hívás történt. Google-visszaolvasás és az elkülönített Agenda-tároló újraolvasása igazolta a megőrzött adatokat, személyt és nyugtát, valamint hogy a másik naptár üres. A tesztnaptárakat töröltük. |
| F038, kétfordulós hőmérséklet | PASS | A DEV rövid visszakérdezést adott, majd a nappali 22,6 °C-os tesztértékét mondta. |
| Agenda személyfelirata | PASS, kártyateszt | Az automatikusan felismert név megjelenik az automatikus opcióban, amely kiválasztva marad. A kézi felülírás mentése változatlanul elérhető. |

A korábbi DEV lámpateszt csak az egyértelmű helyiséget ellenőrizte. Az éles kérésnél nem volt eszközhelyiség, a találatok több lámpát adtak, és a modell más helyiségbeli lámpát választott. A javítás ellenőrzi a kért helyiség tényleges lámpacéljait. A naptári hiba akkor fordult elő, amikor a modell a lekérdezés után megadta a forrásnaptárt, de az eseményazonosítót kihagyta. A javítás ilyenkor egyetlen friss, egyező találatból pótolja az azonosítót, és csak a tényleges írás foglalja le az írási keretet.

Az eredeti szokásos helyszínes mondat a DEV HUN Assistban szintetikus tartósmemória-adattal egyszer mentett az üres, ideiglenes Google-alapnaptárba (3,18 s). Az Agenda a személyt automatikusan hozzárendelte, egyszer kérte le a tartós címtényt, és az ellenőrzött címponthoz valódi Waze-hívással 13 percet számolt. Az első próba az előkészített tartósmemória-adat nélkül nem mentett eseményt.

Helyi kiadási ellenőrzés **721 Python-teszt, 106 naptárteszt, 20 Lovelace-ellenőrzés**. Összeállított DEV-utasítások **PASS**. Egy rendszerszakasz, elérhető Agenda, alapértelmezett írási naptár, ellenőrzött eseményazonosítás és natív lámpacél-védelem. A saját naptárolvasó mellett a natív duplikált olvasóeszköz nincs kitéve. A stabil kiadáshoz távoli CI és tulajdonosi jóváhagyás szükséges.

## 5.2.4 – javítások és a DEV elfogadási próbái

- Az 5.2.3 tulajdonosi próbáján az automatikus mobilértesítés **PASS**. A hallható automatikus Assist-bemondás továbbra sem igazolt.
- Az F031 és az F034–F039 esetek a közös QA-nyilvántartásban szerepelnek. Az F039-nél a korábbi helyiségkontekstus hibája gyanú, a pontos előfeltétel és tényleges hatókör továbbra is nyitott. [Validált kérések](../qa/validated_requests.json)
- A betűjeles házszám helyi hibája reprodukálható volt. Nyilvános 8/A próbacímmel, szintetikus indulási helyről egy Photon- és egy valódi DEV Waze-hívás **7 percet** adott. Az éles magáncímet nem továbbítottuk.
- A naptárközi áthelyezés a natív Google-műveletet használja azonos fiókban elérhető két írható naptár között. A kód a forrást és a célt is visszaolvassa. Az Agenda a célhoz tartozó hozzárendelést és nyugtát a Google-írás előtt megőrzi, bizonytalan eredményre újabb írás nem indul. Ismétlődő, speciális vagy naptárszolgáltatók közötti áthelyezés a jelenlegi kiadásjelöltben nem áll rendelkezésre. [Google Calendar Events.move](https://developers.google.com/workspace/calendar/api/v3/reference/events/move)
- A DEV prompt-audit az összeállított rendszerutasítás és az eszközök szűkített összegzésével ellenőrizte a közvetlen Agenda-útvonalat, az alapértelmezett írási naptárt és az eltávolított, minden olvasást a naptáreszközhöz irányító szabályt. A kiadási ellenőrzés bizalmas szöveget nem ment. [Utasítások és kiadási kapu](../NABU_RECALL_PROMPT.md)
- A véglegesített verziószámú jelöltön 718 Python-teszt és 106 naptárteszt sikeres. A változatlan Agenda-kártyán korábban 19 Lovelace-ellenőrzés, az 5.2.3-as APP-on Docker-build, Docker-import és négy SQLCipher-adatmegőrzési próba sikeres.
- A DEV valódi Google-próbája két ideiglenes írható tesztnaptárat használt. A natív áthelyezés megváltoztatta a külön emlékeztetőket és a kiterjesztett mezőket. A javítás ellenőrzött céloldali frissítéssel megőrizte ezeket, az Agenda-hozzárendelést és nyugtát. A forrásból eltűnt az esemény. A tesztnaptárakat a próba után töröltük.
- A meglévő DEV Assist-modell azonosítója `gpt-6-luna`. A modellvégpont elfogadta ezt az azonosítót. A külön kipróbált, kötőjel nélküli alak HTTP 404 `model_not_found` hibát adott az eszközhívások előtt.
- A helyes modellel a cél nélküli lámpakérés kapcsolás nélkül visszakérdezett (2,49 s), a pontosítás csak a lenti fürdő virtuális lámpáját kapcsolta (2,49 s). A hőmérsékletkérés visszakérdezett (1,13 s), a pontosításra a nappali 22,6 °C-os tesztértéke érkezett (0,98 s). A HUN Assist szöveges bemenetén futottak a próbák. A modellazonosító és az éles rendszer változatlan maradt.
- Az F037 eredeti kérésével a HUN Assist egyetlen Agenda-hívásból pontosan a szintetikus eseményhez előkészített indulási időt adta vissza (1,38 s). A próba a hangasszisztens szöveges bemenetén futott, már meglévő 24 perces becsléssel.


## 5.2.3 – a közzétett stabil verzió kiadás előtti mérései

- APP és HA-integráció egyaránt 5.2.3. A kézi eseményhez egyértelmű, aktuális tartós címtény használható. A kifejezett cím elsőbbségét, a régi napló kizárását, a személyhez kötést, a többes találatot és a törlés utáni állapotot teszt ellenőrzi.
- Az izolált APP tényleges HTTP-próbája igazolta a hitelesítést és a pontos címtény visszaadását. Az új útvonalpróbán a helyi APP szintetikus címtényét egy Photon-lekérdezés oldotta fel, a DEV Waze egy hívással **8 percet** számolt. Az indulási hely szintetikus volt.
- A valódi DEV Chrome-felületen hat magyar szakasz egyetlen görgethető űrlapon jelent meg. Helyben elérhető a HA-személymező. A frontend betöltötte az `agenda-card-5.2.3.js` modult, és regisztrálta az Agenda-kártyát. A próba után az 5.2.1-es DEV-integráció és az Agenda-tároló visszaállt.
- Helyi kiadási ellenőrzés: **709 Python-teszt, 106 naptárteszt, 19 Lovelace-ellenőrzés** sikeres. A Docker-build és import sikeres. A 4.1.0 és az előző 5.2.0 APP pontos kódjából készített négy SQLCipher-próba egyenként 252/252 tartós sort, valamint a naplót, az archívumot, a kulcsot és az opciókat is megőrizte.
- Az automatikus értesítési HA-művelethívások és az ismétlésvédelem igazoltak. A fizikai telefonos kézbesítés és a hallható bemondás még nem ellenőrzött.

## 2026. december 29. – az 5.2.2 tulajdonosi mérése és DEV-reprodukciója

A tulajdonos éles próbáján a Google-mentés és a HA-szinkron, az automatikus személyfelismerés és a duplikált személyek összevonása sikerült. Az eseményenkénti jelölőnégyzet böngészőfrissítés után eltűnt. A változatlan munkahelyi helyadatot az integráció túl réginek minősítette. A puszta „haza” kérésnél a naptáríró elhagyta a helyszínt. A HÉV-állomás, a Nyugati pályaudvar és a megadott magáncím útvonaltervezése sikertelen volt. A natív Waze személy és otthon zóna között négy útvonalat adott, a leggyorsabb 24,8 perc volt 12,971 km-en.

A `fc1240c` DEV-próbáján ugyanabból a szintetikus, nyolcórás helyzetből a natív Waze az otthon zónához négy útvonalat adott. Az állomásnevek, a Nyugati tér és egy nyilvános, rövidített utcacím közvetlenül szövegként hibát adtak. A javítóág adaptere a DEV Waze-műveletén az otthonhoz 34, a szentendrei HÉV-állomáshoz 27, a Nyugati pályaudvarhoz és a Nyugati térhez 12 percet számolt.

A nyilvános budapesti próbacím irányítószám nélkül több találatot adott, ezért az adapter pontosítást jelzett és nem hívta a Waze-t. Irányítószámmal a rövidített és a kiírt utcanév egyaránt 9 percet adott. A kiírt változat a gyorsítótárazott koordinátát használta. Hét célzott helyi teszt igazolta többek közt az elhagyott otthon helyszín pótlását, a kifejezett cím megőrzését és az értesítési műveletek ismétlésvédelmét. A lakcímet nem továbbítottuk.

A DEV teljes telepítési próba továbbra is a futó Supervisor Core-frissítés miatt függő. A szolgáltatáspróba a javítóág adapterével és valódi DEV Waze-művelettel futott, szintetikus pozícióból. A fizikai kézbesítés és a hallható bemondás nem ellenőrzött.

## 5.2.3-alpha.1 – Agenda-címfeloldás és beállítások

A DEV Home Assistantban APP 5.2.0 mellett futott a fejlesztői integráció. A helyzetadat szintetikus volt, a Home Assistant helyi naptárát, a Photon-címfeloldást és a Waze útvonaltervezését valódi műveletekkel ellenőriztük.

| Esemény a DEV-naptárban | Felvétel | Személy és helyszín az Agendában | Waze-menetidő |
| --- | --- | --- | ---: |
| Érjen haza 11 órára | Assist | igen | 34 perc |
| Szentendrei HÉV-állomás | Assist | igen | 27 perc |
| Budapesti Nyugati pályaudvar | Assist | igen | 12 perc |
| Budapest, Szent György tér 2. | Natív naptár | igen | 11 perc |

A három hangkérés egy-egy naptáríró eszközhívással teljesült. Külön szolgáltatáspróbán a Nyugati tér is feloldódott, és a második szentendrei útvonal már a gyorsítótárazott koordinátát használta. A nyolcórás szintetikus indulási helyet a Waze elfogadta. Az éles magáncím helyett budapesti nyilvános intézményi címmel próbáltuk az utcacímet.

A konfiguráció migrációja csak a helyadatkor mezőt távolítja el. Személyazonosítók, esemény-hozzárendelések és küldési nyugták maradnak. A globális küldési kapcsoló és a kettős otthoni művelet továbbra is az ütemező része. A fizikai telefonos kézbesítés és a hallható bemondás ezen a verzión nem ellenőrzött.

Helyi kiadási ellenőrzés: 705 Python-teszt, 106 naptárteszt, 19 Lovelace-ellenőrzés, HAOS Docker-build és import, valamint mindkét 252 soros SQLCipher-migráció sikeres. A rögzített idejű ütemezőpróbán otthon egy mobil- és egy Assist-hívás történt, távollétben egy mobilhívás, az újabb futásban nulla hívás.

A DEV-en az első próba igazolta az egyoldalas, hat szakaszos natív űrlapot. A végleges, párbeszéd nélküli mezők és a verziózott kártyamodul külön DEV-próbáját a Supervisor futó Core-frissítése blokkolta. A DEV 5.2.1-es integrációja és Agenda-tárolója visszaállt. A stabil 5.2.3 kiadási kapuja nyitott.

A kézzel felvett esemény a HA-adatokat és a mentett Agenda-helyszíneket használja. A kizárólag tartós emlékben tárolt hely az Assist memóriaeszközével kereshető vissza. A memória ilyen használata kézi naptárbejegyzés háttérfeldolgozásakor még nyitott kiadási feltétel.

## 5.2.0 – ellenőrzött és nyitott tételek

- A ha-dev naptári életcikluspróbáján egyetlen esemény jött létre, átütemezésekor a kapcsolat megmaradt, törléskor eltűnt. Közvetlen Google-módosítás és -törlés HA-naptárfrissítés után igazolt.
- A szimulált automatikus értesítés a módosított esemény idején a kijelölt tesztcímzettnek egyszer ment ki. Párhuzamos futás, újraindítás és törlés után nem ismétlődött. Ez nem fizikai kézbesítési bizonyíték.
- Az alpha.5 célzott próbái igazolták a kéretlen útvonalírás és a fölösleges szóbeli visszaigazolás javítását. A kifejezett útvonalkérés és a célpont követő módosítása működött. [Részletes audit](AGENDA_ROUTE_AUDIT_HU.md).
- A tulajdonos élő tesztjén a kézi próbaértesítés minden telefonra megérkezett, és a kézzel felvett 08:15-ös esemény helyszínnel együtt megjelent. Az indulási becslés `needs_origin` állapotot adott. Az automatikus időzítés és a hangos bemondás fizikai próbája függő.
- Nyitott vizsgálat: a korábban jelentett beltéri lámpák csoportos kikapcsolása és a történeti memória relatív időviszonyainak értelmezése; ezek javítása nem része az Agenda-kiadásnak.
- A kiadási commit meglévő GitHub Actions futása sikeres: [CI](https://github.com/hollosipeti/nabu-recall/actions/runs/52339058851). Ez nem jelent 100%-os élő AI-pontosságot.

## 2026. december 29. – célzott ha-dev elfogadási próbák

- **F031 PASS, APP és integráció 5.2.0.** Az OpenAI Instructions mező ideiglenes kiegészítésével az első forduló visszakérdezett kapcsolás nélkül. A pontosítás után, ugyanabban a beszélgetésben csak a lenti fürdő mennyezeti lámpája kapcsolt fel. A próba előtti állapot visszaállítása ellenőrizve. [F031](../qa/validated_requests.json)
- **Agenda-becslés FAIL, APP 5.2.0 és integráció 5.2.1-alpha.1.** A szintetikus telefonhelyzetet és az Agenda-személyt sikerült beállítani. A natív helyi naptárból pontosan egy, helyszínnel létrehozott próbaesemény volt visszaolvasható. Ugyanez az esemény 12 másodpercnyi ismételt Agenda-lekérdezésben sem jelent meg, ezért a hozzárendelésig és a menetidőig a próba nem jutott el.
- **Fizikai mobilküldés és bemondás BLOCKED.** A ha-dev rendszerben nincs regisztrált mobilcímzett vagy Assist hangasszisztens. A stabil tesztintegrációt és az Agenda-tárolót visszaállítottuk. A stabil kiadás elfogadási kapuja függő.

### Agenda naptárlista és időablak – célzott ha-dev visszamérés

A 2026. december 30-i 08:15–08:45-ös eseményt a natív szerkesztési útvonalon a `calendar.nabu_recall_dev_calendar_secondary` helyi naptárba vettük fel. Az alapértelmezett Agenda `list` csak a `calendar.nabu_recall_dev_calendar` naptárt kérdezte le, így az esemény már a naptárkiválasztásnál kiesett. A másodlagos naptár megadásával az egész napos lekérdezési ablakban egy találat volt. A kijelölt tesztszemélyre szűrve az esemény a hozzárendelés előtt kiesett, a hozzárendelés után megjelent.

| Azonos naptár és esemény | Natív `calendar.get_events` | Agenda a javítás előtt | Agenda 5.2.1-alpha.2 |
| --- | ---: | ---: | ---: |
| 08:13–08:55, Europe/Budapest | 1 | 1 | 1 |
| 07:13–07:55, UTC, ugyanazok az időpontok | 1 | 0 | 1 |

A javítás a naptárszolgáltatónak a HA helyi időzónájában adja át a lekérdezési határokat. Az alpha.2 próbáján ugyanazt a szolgáltatói és Agenda-azonosítót ellenőriztük a kijelzett eseménynél és a mentett személy-hozzárendelésnél. Az élő Waze az elkülönített teszttelefon szimulált, friss helyadatából **6 perc** menetidőt és **08:09** indulást számolt. Az értesítés ezen a próbán kívül esett. [A natív HA naptárlekérdezés időzóna-kezelése](https://github.com/home-assistant/core/blob/dev/homeassistant/components/calendar/__init__.py)

### 5.2.1 – automatikus értesítési hívások és kiadás-előkészítés

Az 5.2.1-alpha.2 ütemezőjének rögzített idejű tesztje az éles integrációban használt esemény- és értesítési útvonalakon rögzítette a HA-művelethívásokat. A teszt Waze-válasza 6 perc menetidőt adott a 08:15-ös eseményhez.

| Tesztidő és jelenlét | Új mobilhívás | Új Assist-bemondási hívás |
| --- | ---: | ---: |
| 08:09 előtt, otthon vagy távol | 0 | 0 |
| 08:09-kor, otthon | 1 | 1 |
| 08:09-kor, távol | 1 | 0 |
| 08:10-kor, azonos esemény, mindkét esetben | 0 | 0 |

A hívásszintű kapu PASS. A fizikai mobilkézbesítés és a hallható bemondás **nem ellenőrzött**. A helyi fejlesztőágon az 5.2.1-es HA-integráció kiadási verziója előkészítve, a verziópár APP 5.2.0 és HA-integráció 5.2.1. A közzététel a kiadási CI-re és a tulajdonosi jóváhagyásra vár.

A kiadás-előkészítés célzott eredménye 23 Python-teszt és 19 Lovelace-ellenőrzés PASS. Az F031 mindkét fordulója PASS a ha-dev HUN Assistban, a tesztelt HA OpenAI Instructions kiegészítéssel. [F031 bizonyíték](../qa/validated_requests.json)

A meglévő CI ellenőrzőlépéseinek helyi futása PASS. A Python 3.12 csomag- és szintaxisellenőrzése, valamint mind a 702 unit teszt sikerült. A valódi HAOS APP Docker-buildje és a csomagolt szerver importja sikerült. Az archivált 4.1.0-ból előállított tiszta és WAL SQLCipher-fixture egyenként 252/252 tartós sort őrzött meg, az írási és újraindítási ellenőrzéssel együtt. A Python 3.13 naptár-workflow 106 tesztje is sikerült.

### 5.2.2-alpha.1 – automatikus indulás, fejlesztői ellenőrzés

Az F032 éles nyomában az esemény és a személy–helyszín-hozzárendelés sikeres. A mentéskor a korábbi becslés kiürült, ezért a közvetlen választ `not_scheduled` állapot jelölte. Az eseményszintű `remind: false` a későbbi automatikus küldést is kizárta. A nyom a következő ütemezőfutásról nem tartalmaz eredményt. [F032](../qa/validated_requests.json)

Helyben 100 célzott Python-regresszió, 106 naptárteszt és 19 Lovelace-ellenőrzés sikerült. A ha-dev próbán az 5.2.2-alpha.1 integráció egy natív, cím alapján személyhez rendelt eseményhez 6 perc Waze-menetidőt számolt a szimulált aktív telefonpozícióból. A próba az Agenda automatikus ütemezőjén futott, kikapcsolt küldéssel. A rögzített idejű tesztben az eseményszintű jelölés nélküli értesítési HA-művelethívások és az ismétlésvédelem sikeresek. Ebben a körben az eredeti 09:20-as kérés jelöltön való megismétlése, a fizikai kézbesítés és a hallható bemondás még nem volt ellenőrizve.

Az 5.2.2-alpha.1 DEV-próbára alkalmas. A stabil kiadási kapu nyitott. [Migrációk és kiadási feltételek](AGENDA_522_MIGRATION_HU.md)

### 5.2.1 és 5.2.2-alpha.1 – páros ha-dev ellenőrzés

Mindkét verziót ugyanazon a ha-dev HUN Assist folyamaton, azonos OpenAI-beállításokkal, az 5.2.0-s APP-pal és ugyanazzal a kezdetben üres helyi tesztnaptárral vizsgáltuk. A két kérés szövege és sorrendje azonos volt. A teszt első lépése jövőbeli, 09:20-as hazaérkezési esemény létrehozása volt, szintetikus címmel és helyadattal. A második lépés ugyanennek az eseménynek a visszakeresése volt. A kérések közötti tervezett szünet 7 másodperc volt. A válaszidő az Assist-kérés indításától a válasz végéig tart, az Agenda háttérbecslését külön figyeltük.

| Ellenőrzés | HA-integráció 5.2.1 | HA-integráció 5.2.2-alpha.1 |
| --- | --- | --- |
| 09:20-as esemény mentése | PASS · 6,366 s · 3 HA OpenAI-hívás | PASS · 6,295 s · 4 HA OpenAI-hívás |
| Esemény visszakeresése | FAIL · 2,895 s · 2 HA OpenAI-hívás | PASS · 3,205 s · 3 HA OpenAI-hívás |
| Pontosság a két kérésen | 1/2 | 2/2 |
| Medián és rang szerinti p95 | 4,630 s és 6,366 s | 4,750 s és 6,295 s |
| HA OpenAI-kérések és sikeres APP API-válaszok | 5 és 2 | 7 és 2 |
| A 09:20-as esemény Agenda-eredménye | Nincs személy és indulási terv | Feloldott személy, Waze: 6 perc, indulási idő kiszámolva |

A személyfeloldást, a Waze-becslést és az indulási tervet az Agenda háttérfutásából olvastuk vissza. A jelöltön a régi duplikált személyazonosító, az eseményazonosító és a küldési nyugta megmaradt az újraolvasáskor, miközben a személylista egyetlen bejegyzést mutatott. A rögzített idővel futtatott tesztben az indulás előtt nulla értesítési hívás volt, esedékességkor otthon egy mobil- és egy Assist-hívás indult, távollétben egy mobilhívás indult. A következő ütemezőfutás nulla új hívást adott. A fizikai kézbesítés és a hallható bemondás **nem ellenőrzött**. A teszteseményeket töröltük, a DEV stabil integrációját és Agenda-tárolóját visszaállítottuk.

A meglévő kiadási CI lépései helyben sikerültek. 705 Python-teszt, 106 külön naptárteszt, 19 Lovelace-ellenőrzés, HAOS Docker-build, konténeres import és a két SQLCipher-adatmegőrzési ellenőrzés futott le. Mindkét történeti fixture-ben 252/252 tartós sor megmaradt.

A mentési fordulóban mindkét verzió két naptári mentőeszköz-hívást végzett. A jelölt ezután használta az Agenda-eszközt is. A többlet OpenAI-kérés ehhez az Agenda-eszközlépéshez tartozott. A mentés után a személy feloldódott, és a Waze-becslés háttérben elkészült. A mérésből nem állapítható meg, hogy az Agenda-eszköz pontosan mely mezőket állította be.

A visszakeresési fordulóban a jelölt két naptári lekérdezést végzett, a stabil verzió egyet. A jelölt helyes választ adott, a stabil válasz nem azonosította az eseményt. A mérés az eszközneveket rögzítette, a két lekérdezés paramétereit és köztes eredményét nem. A második lekérdezés feleslegessége nem igazolható. A két többlethívás miatt a futásidejű viselkedésen nem változtattunk.

A helyi kiadási jelölt az **5.2.2-es HA-integráció az 5.2.0-s APP mellé**. A kiadási CI lépései azonos futásidejű kódon sikerültek. Az automatikus értesítési műveletek igazoltak. A fizikai telefonos kézbesítés és a hallható bemondás még nem ellenőrzött. A közzététel tulajdonosi jóváhagyásra vár.

## Történeti referencia: APP és HA-integráció 5.0.0

A kiadás alapja az APP alpha.20 és integráció alpha.12. A célzott élő naptárregresszió 15/15 PASS; a teljes 134-es futás az előző integrációs alfán készült. A memória, történeti elkülönítés és naptárkezelés új architektúráját a [README](../README.md) és [változásnapló](../nabu_recall/CHANGELOG.md) ismerteti. [Az 5.0.0 korabeli elfogadási állapota és nyitott esetei](RELEASE_500_HU.md).

---

## Történeti referencia: 4.2.0 APP / 4.2.1 integráció

Az alábbi korábbi állapot és teszteredmények történeti feljegyzések, nem az 5.0.0 telepítési vagy elfogadási utasításai.

2026. december 20. A [kudarcelemzés](../HISTORY.md) a lezárt Proactive-kísérlet tapasztalatait rögzíti. A főág nem tartalmazza a kiegészítőt, az indulásfigyelést, a Waze-alapú értesítéseket vagy a helyszínpontosító párbeszédet.

A 4.2.1 integráció létrehozáskor a hónap nélküli ragozott napot a mai vagy következő érvényes ilyen napra oldja fel. Az „egész napos” önmagában nem jelöl sorozatot. Google szerkesztésnél egy név szerint megadott, egyszeri, egynapos esemény ugyanazon a napon félórás időpontra állítható, ha a kérésben a „nem egész napos” és az egyértelmű számmal megadott kezdés is szerepel. Példa „A holnapi Kontroll eseményt tedd át 19 órára, nem egész napos!” A módosítás az eredeti eseményt érinti. A tesztben a Google válaszait szimuláltuk. Az új integráció éles működése még nincs igazolva.

2026. december 21. Az ágak takarítása lezárult. A GitHubon csak a `main` és a meglévő recovery APP-hoz szükséges `recovery-3.3.0-baseline` maradt. A 131 eltávolított ág helyett a [HISTORY.md](../HISTORY.md) őrzi a fejlesztési tapasztalatokat.

## 2026. december 21. – MAIN élő elfogadás: nem teljesült

A tulajdonos minden elvégzett, külön nem jelzett esetet sikeresnek jelölt. A [HISTORY.md](../HISTORY.md) rögzíti az E01 egész napos átalakítás, E08 téves törlési útvonal, S01 sorozatlétrehozás, T01 részleges emléktörlés, valamint a T02/T03 hangválasz és illetéktelen webes forrásválasztás hibáját. A S02–S13 sorozatpróbák blokkoltak; a T04 tömeges törlési tesztmondat hibás, T05 előfeltétele így nem igazolt. Az élő főág **nem 100%-os**, új funkciófejlesztés nem indul. A korábbi automatizált PASS és a korábbi verziók élő elfogadása nem igazolja ezt a futást.

## Korábbi 4.2.0 alapállapot

A 4.2.0 a változatlan 3.3.1 futási logika tulajdonos által jóváhagyott MAIN kiadása. A 4.1.0-ra a kisebb 3.3.1 verzió nem telepíthető szabályos APP-frissítésként. A külön [adatmegőrzési kapu](UPGRADE_410_HU.md) sikeres (CI 50502168412 és 50502321694, két adatbázisban 252/252 tartós sor); az éles telepítés utáni saját adatok ellenőrzése még szükséges. A recovery 3.3.1 változatlan.

A 3.3.1 a tulajdonos által jóváhagyott 3.3.1-alpha.2 APP és 3.3.1-alpha.6 HA-integráció futtatási logikája. Nem a 4.x sorozat további változata: tudatos helyreállítás az ellenőrzött 3.3.x működésre.

## Mi van ténylegesen ellenőrizve?

| Kör | Elfogadott esetek |
| --- | ---: |
| M01–M11 tartós memória (öt független APP-állapotellenőrzéssel) | 11/11 |
| C01–C07 egyszeri események az alapértelmezett naptárban | 7/7 |
| S01–S10 heti eseménysorozat és biztonságos törlési párbeszéd | 10/10 |
| R01–R04 HA-állapot, naptár, Spotify-listák | 4/4 |
| Garázs tényleges vezérlése és vegyes érzékelőlekérdezés | 4/4 |
| Földszinti és emeleti fizikai hangasszisztens, időzítő, közös memória, pontosítás és megszakítás | 6/6 |
| Összes élő eset | **42/42** |

A tesztelt HA 2026.12.2, HA válaszadó modell deklaráltan GPT-6-60-Luna, azonos HA Instructions-jelzés. A szemantikai REST QA emberi felülvizsgálattal, a fizikai próba tulajdonosi jóváhagyással véglegesült. Az egyszeri és sorozatteszt öt naptár állapotát ellenőrizte a 2026-12-18–2027-01-24 tartományban; a jelen kör mesterséges eseményei eltűntek, az egyéb események nem változtak a vizsgált tartományban. Ez nem igazolja a teljes naptáradatbázis minden eseményének változatlanságát.

A verzióegységesítés után a [453/453 automatizált teszt, HAOS Docker build és APP import](https://github.com/hollosipeti/nabu-recall/actions/runs/50494554953) is sikeres. A kiadási jelölt commitja `a755ae0c02e67ec19116dd31339595a3eb01a576`. A teljes futtatási forrás előzményei és a jóváhagyások: [helyreállítási napló](RECOVERY_HU.md).

## Nyitott tételek és korlátok

**Nem része a 3.3.1-nek:** proaktív emlékeztető/adatkezelés, Waze-alapú indulási és felkészülési emlékeztető, címzett/jelenlét/hangos vagy telefonos kézbesítés, csendes időszakos szabályok és emeletválasztás a proaktív kézbesítéshez, halasztás/nyugtázás és Agenda UI/Lovelace. Az egyszerű natív HA-időzítő nem ezeket a szolgáltatásokat jelenti. A 4.x funkciók visszaépítéséhez külön fejlesztés szükséges. A 4.x main nem törlődött: [archív ág](https://github.com/hollosipeti/nabu-recall/tree/archive-main-4.1.0-before-3.3.1) (`d12d2d9d81fe95358a5cc3fd5e43083583831965`). A régi kód nem kerül automatikusan bele az új alapba. A 4.1.1 alpha külön változatai az eredeti ágakon maradnak.

**Van implementáció, de nem teljes az élő bizonyíték:** teljes sorozat módosítása, kivételeket tartalmazó sorozat és adott időponttól kezdve végzett műveletek (a motor korlátozza az összetett eseteket); további egész napos, többnapos és szokatlan ismétlődési szabályok; háttértanulás és karbantartás összes kombinációja; Spotify lejátszás indítás/leállítás a HA külső konfigurációján keresztül. Nem nevezünk egy teszteletlen esetet biztosan hibásnak vagy sikeresnek.

**Ismert észrevételek:** M01 új mentésnél „módosítottam” hangzott el, de a tényleges mentés helyes. S06 érthető bizonytalanságnál a biztonságos megszakítás is elfogadható, egyébként „Igen, vagy nem?” pontosítás. A jelenlegi QA-futtató szigorú S06-elvárása később külön QA-tételként korrigálandó; a futtatási kódot e dokumentálás nem módosítja. A korábbi alpha.5 próbasorozat két megmaradt alkalma külön kézi ellenőrzést igényelhet, a 3.3.1 teszt nem távolította el. Nem törlünk automatikusan régi próbaadatot.

## Teljesítmény-referencia

| Funkció | Korábbi átlag | 3.3.1 elfogadott alfa átlag | Medián (új) | p95 (új) |
| --- | ---: | ---: | ---: | ---: |
| Memória (11) | 6,02 s (alpha.4) | 4,77 s | 5,05 s | 10,93 s |
| Egyedi naptár (7) | 8,61 s (alpha.5) | 8,05 s | 8,45 s | 10,20 s |
| Sorozat (10) | nem összevethető teljes kör | 6,42 s | 7,76 s | 12,99 s |
| Olvasás/Spotify (4) | 8,28 s (alpha.4) | 6,70 s | 6,82 s | 7,26 s |

32 REST: átlag 6,24 s; medián 6,93 s; a teljes kérés-válasz ideje 199,69 s összesítve. STT/TTS, emberi ellenőrzés és külön referencia-lekérdezés nincs benne. A három összehasonlítható csoport átlaga javult, az egyedi naptár mediánja 7,8%-kal nőtt, a memória kis mintás p95-je 0,7%-kal nőtt. Verziónként egy futásból nem bizonyítható tartós teljesítményváltozás; háttértanulási áteresztőképesség, tokenadat, fizikai hangidő és ismételt teljesítménymérés még hiányzik. A 2026-12-19-i tulajdonosi döntés a funkcionálisan elfogadott 3.3.1 main használati alapra vonatkozik. A jövőbeli kiadások kötelező teljesítmény- és regressziós kapuja változatlan.

## A 4.2.1 korabeli továbblépési feltételei (történeti)

1. A main APP 4.2.0 és a HA-integráció 4.2.1 tényleges működésének igazolása, beleértve a memóriát, a naptár olvasását, létrehozását és módosítását, valamint a normál HA-vezérlést.
2. A 457/457 automatikus teszt, a 50681962553 sikeres CI és a két mesterséges adatbázison igazolt 252/252 tartós sor a 4.2.1 technikai ellenőrzésének eredménye. Az élő modell és a telepített HA ellenőrzése továbbra is nyitott.
3. Az alapfunkciók elfogadásáig nincs új funkciófejlesztés. Valós hiba esetén előbb reprodukció, utána célzott javítás és teljes regressziós ellenőrzés szükséges. A lezárt kísérletek tapasztalatait a [HISTORY.md](../HISTORY.md) őrzi. [Minőségi kapu](QUALITY_GATE_HU.md).
