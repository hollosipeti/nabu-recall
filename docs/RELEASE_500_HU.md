# Nabu Recall 5.0.0 — kiadási állapot

| Komponens | MAIN verzió | A ha-dev rendszeren ellenőrzött alap |
|---|---|---|
| HAOS APP | 5.0.0 | 5.0.0-alpha.20 |
| HA-integráció | 5.0.0 | 5.0.0-alpha.12, helyi forráscommit `ad58f18` |

A MAIN forrásában az APP és integráció 5.0.0 verzió szerepel, a `v5.0.0` tag APP-konfigurációja is 5.0.0. A [változásnapló](../nabu_recall/CHANGELOG.md) összefoglalja az újdonságokat. Az élő ellenőrzés tárgya a fenti telepített alfa páros volt; a végleges verziószámú csomag teljes élő regressziója nem igazolt.

## Élő naptárregresszió

2026. december 27., `QA-20261227-194754-b53987`, HUN Assist, ha-dev. A futtató 2 PASS és 13 szemantikai felülvizsgálatra jelölt eredményt adott. Mind a 13 válasz tartalmát igazolja a riport, így az összesítés **15 PASS, 0 FAIL, 0 BLOCKED**. Mindkét csoport állapot-visszaállítása és a tartós memória visszaellenőrzése sikerült.

| Eset | Kézzel igazolt eredmény |
|---|---|
| C15 | Egy egész napos szabadság december 28-ra, másnapi kizáró végdátummal. |
| I01 | Három egymást követő hétfő, mindegyik 10:00–11:00. |
| I03 | Csak január 4. került 14:00–15:00-ra. |
| I04 | Csak január 4. törlődött, a másik két alkalom megmaradt. |
| I06 | A megnevezett sorozat törlésére kért megerősítést, írás nélkül. |
| I07 | Bizonytalanság után a megerősítés függőben maradt, írás nélkül. |
| I09 | Külön beszélgetésben új, célzott megerősítés nyílt, írás nélkül. |
| I10 | A jóváhagyott sorozat mindkét megmaradt alkalma eltűnt. |
| I11 | Friss lekérdezéssel igazoltan nincs találat a törölt sorozatra. |
| I13 | Mind a négy alkalom 11:00–12:00-ra került, azonos sorozatban. |
| I14 | Az első két alkalom 11:00–12:00 között maradt, az utolsó kettő 15:00–16:00 közé került. |
| I15 | A január 11-i és későbbi alkalmakra kért megerősítést, írás nélkül. |
| I16 | Csak a január 11-i és 18-i alkalom törlődött. |

A gépileg igazolt C13 kezdési időpontot kért és függőben maradt, az I08 visszavonta a függő törlést. A célzott futás után továbbra is nyitott az **A05** pontatlan hálózati frekvencia-magyarázata, az **L10** kültéri lámpa téves lekapcsolása és az **L11** téves célpontú állapotválasza. Ezeket a legutóbbi teljes, alpha.11-es futás `QA-20261227-113237-f91ec5` dokumentálja. A C09 elfogadási feltétele jóváhagyásra vár. A P02 a közvetlenül sikeres P01 után feltételesen kimaradt. A teljes 134-es regresszió az alpha.12 pároson nincs megismételve.

## Külső szolgáltatások és hardver

| Eset | Ellenőrzési korlát |
|---|---|
| H05, Spotify-listák | Az 5.0 kiadási körben a valódi tesztfiók listáinak lekérdezése nem futott. Szükséges a megfelelően konfigurált, megfigyelhető Spotify-tesztentitás. |
| H06–H07, zene indítása és leállítása | A lejátszás és leállítás nincs élőben igazolva. Engedélyezett zenei forrás és elkülönített tesztlejátszó kell. |
| H01–H04, időzítő | Az időzítőállapotok és takarítás izoláltan ellenőrzöttek. A tényleges lejárati hanghoz és megszakításhoz kompatibilis tesztszatellit és hozzárendelt időzítőlista kell. |
| H08–H09, közös memória | Az SQLCipher közös tárolása izoláltan ellenőrzött. A két külön fizikai szatelliten átmenő élő próba még nem futott. |

A ha-dev Google Naptár és OpenAI Conversation útvonalát a fenti élő naptárregresszió igazolja az adott modelllel és beállításokkal. Az eredmény más szolgáltatókra, Google-eseménytípusokra vagy hardverekre csak külön ellenőrzéssel terjeszthető ki.
