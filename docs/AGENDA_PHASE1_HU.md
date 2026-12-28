# Nabu Recall Agenda és indulási emlékeztető

## Bekapcsolás

Nyisd meg a **Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás → Agenda** menüt. Az **Általános beállítások, naptárak és Waze** képernyőn kapcsold be az Agendát, és jelöld be a kártyán alapértelmezésben megjelenő naptárakat. A programhoz a személy és a helyszín opcionális. A **Konfigurálás → Alapértelmezett írási naptár** a Recall naptárírásának külön beállítása.

## Személy, telefon és helyszín

A **Személyek és telefonok** alatt választhatsz már létező Home Assistant-személyt, opcionálisan helyzetkövetőt és egy vagy több regisztrált Companion telefont. A külön kiválasztott helyzetkövető elsőbbséget élvez a személy pozíciójával szemben. A **Mentett helyszínek** alatt a célpontot HA-zónából választhatod vagy címmel adhatod meg, és később módosíthatod vagy eltávolíthatod. A kapcsolódó Agenda-programok megmaradnak.

A **Próbaértesítés küldése** menüpontban válaszd ki a telefont. A Home Assistant sikerjelzése a küldési művelet elfogadását jelenti. A tényleges beérkezést a készüléken ellenőrizd. [Home Assistant Companion értesítések](https://companion.home-assistant.io/docs/notifications/notifications-basic/)

## Indulási emlékeztetők

Az általános beállításokban válaszd a **Waze** menetidő-szolgáltatót és a megfelelő régiót. A mobilküldéshez külön engedélyezd az automatikus értesítéseket. Olyan időzített Agenda-programhoz kérj emlékeztetőt, amelyhez van friss helyadatot szolgáltató személy, Waze-cél és elérhető mobilcímzett. Az Assist-használat ugyanitt kapcsolható be, aktív adminisztrátori fiókhoz kötve. A Waze a személy aktuális koordinátáját és a célpontot kapja meg. [HA Waze Travel Time](https://www.home-assistant.io/integrations/waze_travel_time/)

Az Agenda saját programokhoz küld emlékeztetőt. A natív naptárak eseményeit megjeleníti a kártyán. A küldési foglalás újraindítás vagy elveszett válasz esetén is megakadályozza a bizonytalan küldés automatikus megismétlését.

## Lovelace kártya

A böngésző frissítése után az **Irányítópult szerkesztése → Kártya hozzáadása** menüben keresd a **Nabu Recall Agenda** kártyát. A grafikus szerkesztőben megadható a cím, a napok száma, a lista maximális magassága, valamint hogy a kártya az integráció vagy egy saját naptárlista beállításait kövesse. A 0 px magasságkorlát nélküli listát jelent. A JavaScript-et a Home Assistant frontendje tölti be az integrációból.

## Frissítés 5.1.0-ról

A Core az integráció telepítése utáni első induláskor egyszer átveszi az érvényes Agenda YAML-beállításokat. A korábbi fájl és az Agenda-tároló megmarad. Az import után az integráció grafikus beállításai használatosak. A szokásos Agenda-módosítások mentéskor alkalmazódnak, külön Core-újraindítás nélkül. Frissítés előtt készíts teljes mentést a [frissítési útmutató](../README.md#4-frissítés-és-visszaállítás) szerint.
