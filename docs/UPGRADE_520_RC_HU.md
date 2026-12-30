# Nabu Recall 5.2.0-rc.1 – telepítés és visszaállítás

**Történeti útmutató:** a kiadásjelöltet felváltotta az 5.2.0 MAIN. Az éles frissítéshez az [5.2.0 útmutatót](UPGRADE_520_HU.md) használd, ne az RC-csatornát.

A kiadásjelölt az APP és a HA-integráció közös verziója. A GitHub Release előzetes kiadásként jelenik meg. A két komponens forrása a v5.2.0-rc.1 taghez tartozik.

## Frissítés előtti mentés

1. Készíts teljes Home Assistant-mentést a Core-konfigurációval, a Nabu Recall APP-pal és adatával együtt. Ebbe tartozik a SQLCipher adatbázis, a titkosítási és kulcstárkulcs, a két komponens konfigurációja, valamint az Agenda és a Lovelace tárolói.
2. Ellenőrizd a mentés olvashatóságát és a benne szereplő komponenseket. Tölts le külön példányt és őrizd meg a mentés helyreállítási kulcsát.
3. Jegyezd fel az induló két verziót, az APP azonosítóját és a működő Assist pipeline-t. A Nabu Recall adatbázisát, kulcsait és APP-azonosítóját helyben kell megőrizni.

## A kiadásjelölt csatornái

- **HA-integráció:** a HACS verzióválasztójában az előzetes kiadások megjelenítése után válaszd a v5.2.0-rc.1 taget. A két komponens összehangolt frissítésével számolj.
- **APP:** a 5.2.0-rc.1 csomag külön GitHub kiadási ágon érhető el. A Supervisor az ágjelöléssel felvett tárolónak külön azonosítót ad, így ez a csatorna új, elkülönített HA-telepítéshez használható. A meglévő rendszer szokásos APP-frissítése a stabil tárolót követi. A meglévő APP azonosítóját megőrző, pontos Git-commitra rögzített eljárást a ha-dev rendszerben ellenőrizzük. A stabil csatornára előléptetés külön kiadási döntés. [HA APP-tárolók és azonosítók](https://contributors.home-assistant.io/apps/guides/repository/)
- Az integráció telepítése vagy frissítése után [kötelező a teljes Home Assistant Core-újraindítás](../README.md#kötelező-teljes-home-assistant-core-újraindítás). Ezután ellenőrizd mindkét verziót, az Assist-kapcsolatot, a meglevő adatokat, az Agenda-kártyát és a naptárakat. A mobilkézbesítést a családi próba során egy kijelölt készüléken ellenőrizd.

## Visszaállítás

A Home Assistant mentéskezelőjében állítsd vissza a frissítés előtti **APP-ot az adataival és a Core-konfigurációt együtt**. Ezzel az eredeti integráció, kezelőfelület és Agenda-tároló is visszakerül. Ha a teljes mentés helyett külön komponensenként állítasz vissza, először a mentett APP-ot és az eredeti adatkönyvtárát állítsd helyre, majd tedd vissza a hozzá tartozó integráció verzióját és indítsd újra a Core-t. Ellenőrizd a verziókat, a régi emlékeket, az Assist-kapcsolatot és a naptárnézetet. [HA mentés-visszaállítás](https://www.home-assistant.io/common-tasks/general/#restoring-a-backup)

Visszaállítás előtt mentsd külön a kiadásjelölt alatt keletkezett adatokat, ha szükség van rájuk. A próba alatt a Google Naptárban létrehozott vagy módosított események külső szolgáltatói adatok. A HA mentés visszatöltése ezeket nem tekeri vissza. A régi külön Agenda-tár és az új eseménykapcsolatok külön állományban maradnak.

## Családi elfogadás

A következő fejlesztési ciklusban a tényleges családi használatból indulunk ki. Hasznos visszajelzés a pontos kérés és válasz, az elvárt és tényleges esemény vagy értesítés, valamint az érintett verzió. Csak az ilyen bejelentett eseteket vizsgáljuk. Titkos adat, személyes cím és nyers családi beszélgetési napló ne kerüljön a nyilvános hibajegybe.
