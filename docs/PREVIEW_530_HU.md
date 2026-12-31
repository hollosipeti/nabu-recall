# Nabu Recall 5.3.0-beta.1 előzetes

Ez a korábbi előzetes csatorna útmutatója. A stabil kiadás telepítése és ellenőrzése külön szerepel. [Nabu Recall 5.3.0](STATUS_HU.md#530--stabil-kiadás)

A kiadás egy 5.3.0-beta.1 HA-integrációból és egy 5.3.0-beta.1 APP-ból áll. Az APP irányítja a keresési módot. A fejlesztési alap az 5.2.9 HA-integráció és az 5.2.3 APP.

## Telepítés

1. Készíts és ellenőrizz teljes Home Assistant-mentést a Core és a jelenlegi Nabu Recall APP bevonásával. A lentiek végrehajtása előtt legyen meg az 5.2.9 integráció telepítési forrása és az 5.2.3 APP mentése.
2. Először az APP-ot telepítsd. Új, elkülönített tesztpéldányhoz add hozzá a `https://github.com/hollosipeti/nabu-recall#preview/5.3.0-beta.1` forrást a Supervisor APP-tárban. A Supervisor a forrás URL-jében szereplő ágat is figyelembe veszi a telepítési azonosító létrehozásánál, ezért ezen az úton külön APP-példány jön létre. A meglévő adatokkal végzett helyben frissítés az eredeti Supervisor-azonosító és a meglévő adatkönyvtár megtartásával, a béta forrás ideiglenes rögzítésével történt a DEV-en. Az előzetes ágon az 5.3.0-beta.1 APP kísérleti csatornán volt elérhető. [Supervisor tárolók](https://contributors.home-assistant.io/apps/how-apps-work/)
3. Telepítsd a `v5.3.0-beta.1` integrációt HACS-ból az előzetes verzió kiválasztásával, vagy a taghez rögzített telepítővel a HA Terminalból.
4. **Indítsd újra teljesen a Home Assistant Core-t.** Ha külön APP-példányt telepítettél, annak címét és bridge tokenjét add meg a tesztintegrációban. Meglévő APP helyben frissítésekor ezek a beállítások megmaradnak.
5. Az APP konfigurációjában a `recall_search_mode: combined` bekapcsolja az új keresést. Mentsd a beállítást és indítsd újra az APP-ot. Az alapértelmezett `reference` érték az 5.2.9 keresőútját használja. Az APP és a HA Assist beállításában a javasolt modell `gpt-6-luna`. A korábban kiválasztott saját modellérték megmarad.

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/v5.3.0-beta.1/install_integration.sh -o /tmp/install_nabu.sh
sh /tmp/install_nabu.sh v5.3.0-beta.1
```

## Visszaállítás

A kereséshez állítsd az APP mezőjét `reference` értékre, majd indítsd újra az APP-ot. Az index újraépíthető memóriabeli nézet. A kapcsoló nem módosítja a tárolt emlékeket, a naplót vagy az adatbáziskulcsot.

Teljes visszaállításhoz válaszd az 5.2.9 integrációt a HACS verzióválasztójában, és állítsd vissza az eredeti 5.2.3 APP-ot a telepítés előtti APP-mentésből. A Core teljes újraindítása kötelező. A mentés visszatöltésével a mentés utáni változtatások elveszhetnek. Ha a béta közben keletkezett adatokra is szükség van, előtte készíts róluk külön mentést.

## Bizonyíték

A DEV A/B teszt 126 magyar Assist-fordulóban, szintetikus fixtúrán mérte a kombinált út válaszidejét és pontosságát. [Mérési jegyzőkönyv](../qa/ASSIST_AB_ROUTING_529_HU.md)

Az előzetes fejlesztési szakaszban az APP beta.1 mellé beta.4 integráció került. A tulajdonos a beta.3 állapotot működő DEV Assisttal kézzel végigpróbálta, 30/30 PASS eredménnyel. A beta.4 új kártyaműveleteit helyi DEV-naptárral ellenőriztük. A termelési HA-frissítés eredményét külön rögzítjük, ha megtörténik. [Részletes kiadási állapot](STATUS_HU.md#530--fejlesztési-jelölt)
