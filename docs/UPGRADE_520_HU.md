# Nabu Recall 5.2.0 – frissítés és visszaállítás

## Frissítés a meglévő rendszeren

1. Készíts teljes Home Assistant-mentést a Core-konfigurációval, a Nabu Recall APP-pal és annak adataival együtt. Ellenőrizd a mentést, tölts le egy példányt, és őrizd meg a mentés helyreállítási kulcsát.
2. A meglévő Nabu Recall APP oldalán válaszd a **Frissítés** lehetőséget az 5.2.0 verzióra. Ha nem látszik, frissítsd az alkalmazás-áruház listáját. A meglévő APP és GitHub-tároló azonosítója azonos marad.
3. Frissítsd a Nabu Recall HA-integrációt HACS-ban az 5.2.0 verzióra, majd indítsd újra a Home Assistant Core-t, ha a HACS ezt kéri.
4. Ellenőrizd a két verziót, az Assist-kapcsolatot, a naptárakat, a meglevő emlékeket és az Agenda-kártyát. A fizikai mobilkézbesítést a családi próba során egy kijelölt készüléken ellenőrizd.

## Visszaállítás

A Home Assistant mentéskezelőjében állítsd vissza együtt a frissítés előtti APP-ot az adataival és a Core-konfigurációt. A mentés megőrzi a SQLCipher adatbázist, a kulcsokat, az APP-beállításokat, az integrációt és az Agenda-tárolókat. Ellenőrizd a visszaállított verziókat, az Assist-kapcsolatot és az emlékeket. A Google Naptárban közvetlenül elvégzett műveletek külön, a szolgáltatónál kezelhetők.

A családi tapasztalatok dokumentálásához hasznos a pontos kérés és válasz, az elvárt és tényleges esemény vagy értesítés, valamint az érintett verzió. A nyilvános hibajegybe csak anonimizált tesztadat kerüljön.
