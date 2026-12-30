# Nabu Recall 5.2.0 – frissítés és visszaállítás

## Frissítés a meglévő rendszeren

1. Készíts teljes Home Assistant-mentést a Core-konfigurációval, a Nabu Recall APP-pal és annak adataival együtt. Ellenőrizd a mentést, tölts le egy példányt, és őrizd meg a mentés helyreállítási kulcsát.
2. A meglévő Nabu Recall APP oldalán válaszd a **Frissítés** lehetőséget az 5.2.0 verzióra. Ha nem látszik, frissítsd az alkalmazás-áruház listáját. A meglévő APP és GitHub-tároló azonosítója azonos marad.
3. Frissítsd a Nabu Recall HA-integrációt HACS-ban az 5.2.0 verzióra, vagy ha kézi telepítést használsz, a [README kézi telepítőjével](../README.md#32-ha-integráció). Mindkét eljárás után [kötelező a teljes Home Assistant Core-újraindítás](../README.md#kötelező-teljes-home-assistant-core-újraindítás).
4. Ellenőrizd a két verziót, az Assist-kapcsolatot, a naptárakat, a meglevő emlékeket és az Agenda-kártyát. A fizikai mobilkézbesítést a családi próba során egy kijelölt készüléken ellenőrizd.

## Visszaállítás

A Home Assistant mentéskezelőjében állítsd vissza együtt a frissítés előtti APP-ot az adataival és a Core-konfigurációt. Az ezeket tartalmazó teljes mentés visszaállítja a SQLCipher adatbázist, a kulcsokat, az APP-beállításokat, az integrációt és az Agenda-tárolókat. Visszaállítás előtt mentsd külön a frissítés óta keletkezett adatokat, ha szükséged van rájuk. Ellenőrizd a visszaállított verziókat, az Assist-kapcsolatot és az emlékeket. A Google Naptár külső eseményeit a HA-mentés visszaállítása nem tekeri vissza, függetlenül attól, hogy közvetlenül a Google felületén vagy a Recallon keresztül módosultak. Ezeket külön ellenőrizd a szolgáltatónál.

A családi tapasztalatok dokumentálásához hasznos a pontos kérés és válasz, az elvárt és tényleges esemény vagy értesítés, valamint az érintett verzió. A nyilvános hibajegybe csak anonimizált tesztadat kerüljön.
