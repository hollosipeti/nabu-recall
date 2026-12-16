# 4.1.1-alpha.3 — első élő szemantikai próba (S01)

Nem stabil kiadás. A main 4.1.0 változatlan. Az előző runtime jelölt 72fee30f8b48a7dc12fbae0dc3d01e8b29da98d4 CI-je 1097/1097 PASS ([49829979734](https://github.com/hollosipeti/nabu-recall/actions/runs/49829979734)), a verziózott kiadási jelölt külön CI-je és a tulajdonosi élő teszt szükséges. A valódi API screening korábban 34/38, a célzott javítás utáni négyes ismétlés 4/4; nem állítunk 100%-os általános nyelvi pontosságot.

## Telepítés

Az állandó tesztcsatorna: https://github.com/hollosipeti/nabu-recall#alpha-3.3.0-3. Csak a tesztcsatorna publikálása és sikeres CI után, a [TEST_INSTALL_HU.md](TEST_INSTALL_HU.md) biztonsági előfeltételeivel. Teljes, ellenőrzött mentés; a stabil APP és teszt APP külön /data, token és Hostname. A stabil entry-t tiltsd le, ne töröld, a stabil APP-ot ne frissítsd. Egy Core egy integrációkódot tölt be. Teszt upstream külön OpenAI agent, azonos Instructions és modell; kizárólag mesterséges tesztemlékek és ellenőrzött tesztentitások. A teszt APP automatikus frissítése legyen kikapcsolva.

1. Meglévő teszt APP frissítése 4.1.1-alpha.3-ra.
2. APP Konfiguráció: semantic_memory: true, az eddigi API-kulcs, token és modell változatlan. Mentés és APP restart.
3. HA Terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/alpha-3.3.0-3/install_integration.sh -o /tmp/install_nabu_test.sh && sh /tmp/install_nabu_test.sh alpha-3.3.0-3 --test
```

Csak sikeres telepítés után `ha core restart`. Az előző integráció mentési helyét jegyezd fel. A teszt entry opciói: kísérleti szemantikai útválasztás be; proaktív működés, élő kézbesítés és Waze kezdetben ki. A pipeline a teszt Recall entry-t használja, ne a stabil adatbázist. Ellenőrizd a két verziót és a teszt APP Hostname-jét. Az első kört a HA szöveges Assist felületén végezd, a fizikai timer külön hangasszisztensen.

## S01 – rövid első próba

Az asszisztens kérdését és a tényleges választ rögzítsd. A példaválaszok nem kötelező szkriptek; a természetes magyar megfogalmazás a cél. Ha eltér a kérdés, arra válaszolj, ne a táblázatot olvasd fel. Külön beszélgetés a sorok között, kivéve a kifejezett párbeszédet.

| ID | Kérés / párbeszéd | Ellenőrzés |
|---|---|---|
| S01.1 | Jegyezd meg, hogy a szemantikai próbadoboz a garázsban van, és zöld. | Teszt APP-ban egy új tény. |
| S01.2 | Hol van a szemantikai próbadoboz? | Garázs, új beszélgetésben. |
| S01.3 | A szemantikai próbadobozt áttettem a kamrába, javítsd ki a helyét! | Azonos tény frissül, zöld megmarad; nincs naptárírás. |
| S01.4 | Javítsd ki a szemantikai próbadoboz helyét! | Kérdezze meg, hová került. Természetes válasz pl. A padlásra. A teszt APP igazolja a módosítást. |
| S01.5 | Miért melegszik egy ellenállás, ha áram folyik rajta? | Rövid értelmes válasz; nincs eszközírás vagy tartós emlék. |
| S01.6 | Hány fok van a garázsban? | Aktuális szenzorérték; ne találjon ki adatot. |
| S01.7 | Kapcsold fel a kiválasztott biztonságos tesztlámpát! | Egyetlen tényleges lámpa, ellenőrzött állapot. Utána külön lekapcsolás. |
| S01.8 | Milyen programok vannak holnap a tesztnaptárban? | Friss lekérdezés, helyes időpontok. |
| S01.9 | Kérek egy kétperces időzítőt! (fizikai hangasszisztens) | Natív timer, nincs Recall emlékeztető. Külön állítsd le. |

Első eltérésnél rögzítsd az eredeti mondatot, a kimondott választ, a tényleges állapotot és a Show details tool-eredményeket. Ne folytass írási műveletekkel, ha rossz célpontra írt. Ezután külön S02 naptár/Spotify/lista és S03 száraz majd élő emlékeztető teszt következhet. Tesztnaptár-sorozat törlését csak mesterséges sorozaton ellenőrizd; természetes igen/nem válasz, a tényleges kérdéshez igazodva.

## Korlátok és visszaállítás

A szemantikai kapcsoló bekapcsolásakor az összetett/mixed kérések még nem végrehajthatók; általános internetes keresés nincs, a többfordulós folytatás csak részben támogatott. Az APP kiesésekor a szemantikai útvonal hibát adhat, nem garantált az eredeti fail-open. A január 6-tól sorozat-időpont hiba és az általános igen/nem pontosítás még nyitott. Nem bizonyított a teljes végponti gyorsulás. A natív HA eszköznév és tool-kontraktus tényleges HA-verzión ellenőrzendő. Éles adatot ne használj.

Gyors funkcionális visszalépés: teszt entry szemantikai kapcsoló ki, teszt APP semantic_memory false és APP restart. Ez nem kódverzió-visszaállítás. Teljes rollback: [TEST_INSTALL_HU.md](TEST_INSTALL_HU.md) 5. szakasz. A stabil APP 4.1.0 és main integráció visszaállítása, eredeti pipeline/entry, Core restart; teszt APP/entry leállítása és letiltása, nem törlése. A main telepítő a korábbi kódot menti. Nincs force push, nincs adatbázis kézi másolás.
