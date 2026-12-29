# Nabu Recall Agenda és indulási emlékeztető

## 5.2.0 – naptárhoz kapcsolt Agenda

Az APP és az integráció közös verziója 5.2.0. A naptári esemény a meglévő HA-naptárban jön létre. Ha a kérésben nincs naptárnév, a Recall beállított alapértelmezett írási naptára a cél. Ha a kártyához sem választasz külön naptárat, a beállított alapértelmezett naptár jelenik meg.

A személy, helyszín és értesítés nem kötelező, és egy normál naptári mentés nem állít be önmagától útvonalat. A normál naptári mondatot követheti például a „Rendeld hozzá ezt a programot Apához!” kérés. A személy, helyszín és emlékeztető a szolgáltató eseményazonosítójához kapcsolódik. Sorozatnál a kiválasztott előforduláshoz tartozik. Az Agenda csak azonosítóval visszaellenőrizhető eseményhez rögzít hozzárendelést. Mentés után hiányzó vagy bizonytalan azonosítónál kérj friss naptárlekérdezést.

A kártya a HA naptár-entitásának színét használja, ha elérhető. Egyébként az Agenda grafikus beállításaiban választhatsz tartalékszínt. A Google módosításai és törlései a HA következő naptárszinkronja után látszanak. Küldés előtt az Agenda közvetlenül ellenőrzi a Google-eseményt. Törölt, módosult vagy elérhetetlen eseményhez a korábbi útvonal alapján nem küld értesítést. Azon szűrt Google-naptáraknál, amelyekhez ez a közvetlen ellenőrzés nem végezhető el, az értesítés elmarad.

A korábbi külön Agenda-bejegyzéseket a kártya archívuma mutatja. Egy már létező esemény kijelölésével, megerősítés után átvehetők a hozzárendelések és a küldési nyugták. A régi tárolófájl változatlanul megmarad. A leválasztott régi bejegyzésekhez nincs automatikus értesítés.

## Bekapcsolás

Nyisd meg a **Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás → Agenda** menüt. Az **Általános beállítások, naptárak és Waze** képernyőn kapcsold be az Agendát, és jelöld be a kártyán alapértelmezésben megjelenő naptárakat. A programhoz a személy és a helyszín opcionális. A **Konfigurálás → Alapértelmezett írási naptár** a Recall naptárírásának külön beállítása.

Ha egy kézzel felvett esemény a HA naptárnézetében látszik, az Agendában viszont nem jelenik meg, ellenőrizd az esemény naptárát és az Agenda naptárlistáját. A kártya saját naptárlistája felülírhatja az integráció alapértelmezett listáját. Az Assist eléréshez a nem alapértelmezett naptárt a Home Assistantban is tedd elérhetővé az Assist számára. A személyre szűrt Agenda-lekérdezés a már hozzárendelt eseményeket adja vissza.

## Személy, telefon és helyszín

A **Személyek és telefonok** alatt választhatsz már létező Home Assistant-személyt, opcionálisan helyzetkövetőt és egy vagy több regisztrált Companion telefont. A külön kiválasztott helyzetkövető elsőbbséget élvez a személy pozíciójával szemben. A **Mentett helyszínek** alatt a célpontot HA-zónából választhatod vagy címmel adhatod meg, és később módosíthatod vagy eltávolíthatod. A kapcsolódó Agenda-programok megmaradnak.

Az 5.2.1-alpha.1-ben a kézzel felvett naptáreseményt az Agenda kártyán nyisd le, válaszd ki a személyt, majd mentsd a hozzárendelést. A katalógusban szereplő személy csak a hozzárendelés után lesz az esemény alapértelmezett kiindulási forrása. Ha külön telefonos helyzetkövetőt választottál, az Agenda annak friss koordinátáit használja. Egyébként a Home Assistant személy aktív helyzetforrását követi. [Home Assistant személyek és helyzetkövetők](https://www.home-assistant.io/integrations/person/)

Az **5.2.2 tesztverzióban** a HA-személy adja a nevet és az aktív helyzetforrást. Az Agenda az aktív Companion helyzetkövető eszközéhez tartozó egyetlen elérhető mobilértesítési entitást automatikusan választja. Ha nincs egyértelmű egyezés, az értesítési cél a **Személyek és telefonok** menüben választható ki. A kártyán az **Automatikus felismerés** a cím elején keres egy egyértelmű személynevet, például „Apa fodrász”. A kézi személy-hozzárendelés elsőbbséget élvez. [Migráció és kiadási feltételek](AGENDA_522_MIGRATION_HU.md)

A **Próbaértesítés küldése** menüpontban válaszd ki a telefont. A Home Assistant sikerjelzése a küldési művelet elfogadását jelenti. A tényleges beérkezést a készüléken ellenőrizd. [Home Assistant Companion értesítések](https://companion.home-assistant.io/docs/notifications/notifications-basic/)

## Indulási emlékeztetők

Az általános beállításokban válaszd a **Waze** menetidő-szolgáltatót és a megfelelő régiót. A mobilküldéshez külön engedélyezd az automatikus értesítéseket. Olyan időzített Agenda-programhoz kérj emlékeztetőt, amelyhez van friss helyadatot szolgáltató személy, Waze-cél és elérhető mobilcímzett. Az Assist-használat ugyanitt kapcsolható be, aktív adminisztrátori fiókhoz kötve. A Waze a személy aktuális koordinátáját és a célpontot kapja meg. [HA Waze Travel Time](https://www.home-assistant.io/integrations/waze_travel_time/)

Az Agenda a natív naptár eseményeihez rögzíti az emlékeztetőt. A küldési foglalás újraindítás vagy elveszett válasz esetén is megakadályozza a bizonytalan küldés automatikus megismétlését.

Az 5.2.1-alpha.1-ben a kézzel felvett eseményhez a kártyán kapcsold be az **Indulási emlékeztető** beállítást. Az Agenda percenként ellenőrzi a következő két nap eseményeit és az esedékességkor friss menetidővel számol. A választható **Alapértelmezett hangasszisztens** az otthon lévő címzettnél a mobilértesítés mellett mondja be a figyelmeztetést. Az Agenda a kijelölt HA-személy `home` állapotát figyeli, ennek hiányában a hozzárendelt helyzetkövetőét. [Assist hangos bemondás](https://www.home-assistant.io/actions/assist_satellite.announce/)

Az **5.2.2 tesztverzióban** a következő két nap megfelelő naptáreseményeihez a becslés automatikusan készül. A globális kapcsoló a kézbesítést vezérli. A kártya a megoldható hiányt vagy szolgáltatáshibát jelzi, például az elavult helyadatot vagy a hiányzó úti célt.

**Használati példa:** „Írd be holnap 14 órára a műszaki megbeszélést!” → „Rendeld hozzá ezt a programot Apához!” → szükség esetén külön kérésben add meg a célpontot és kérj indulási emlékeztetőt. A már létrejött eseményhez kerülnek a kiegészítések; nem kell újra beírni a programot. Az egyszerű próbaüzenet csak a kézbesítési cél ellenőrzésére szolgál; a Waze-alapú automatikus időzítést külön kell ellenőrizni.

## Lovelace kártya

A böngésző frissítése után az **Irányítópult szerkesztése → Kártya hozzáadása** menüben keresd a **Nabu Recall Agenda** kártyát. A grafikus szerkesztőben megadható a cím, a napok száma, a lista maximális magassága, valamint hogy a kártya az integráció vagy egy saját naptárlista beállításait kövesse. A 0 px magasságkorlát nélküli listát jelent. A JavaScript-et a Home Assistant frontendje tölti be az integrációból.

## Frissítés 5.1.0-ról

A Core az integráció telepítése utáni első induláskor egyszer átveszi az érvényes Agenda YAML-beállításokat. A korábbi fájl és az Agenda-tároló megmarad. Az import után az integráció grafikus beállításai használatosak. A szokásos Agenda-módosítások mentéskor alkalmazódnak, külön Core-újraindítás nélkül. Frissítés előtt készíts teljes mentést a [frissítési útmutató](../README.md#4-frissítés-és-visszaállítás) szerint.
