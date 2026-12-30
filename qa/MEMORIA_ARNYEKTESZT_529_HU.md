# Memóriakeresés árnyéktesztje · 5.2.9

A viszonyítási pont az 5.2.9-es HA-integrációhoz tartozó 5.2.3-as APP meglévő `/bridge/recall` kezelője. A kísérlet a ha-dev APP-konténerben, külön Python-folyamatban, ideiglenes titkosított SQLCipher-adatbázissal fut. Minden modellhívás `gpt-6-luna` modellt használ. A futó Assist útvonala és az eredeti adatbázis érintetlen marad.

## Módszer

A szintetikus tároló 100 aktuális tényt tartalmaz, köztük 90 zavaró találatot. A naplóban szerepel egy javított tény korábbi állapota. A 22 rögzített kérésben van magyar ragozás, elírás, szóhatáros félrehallás, szinonima, többfordulós utalás, javított tény utáni aktuális és múltbeli kérdés, többértelmű tulajdonos, több adatot kérő mondat és tényleges találathiány. A várt találatok a futtatóban vannak. A modell nem kapja meg őket. A változatok sorrendje kérésenként rotálódik. Az ismert, javított adatnál az idejétmúlt előzmény maszkolását is pontozzuk. A többértelmű kérdésnél a visszakérdezéshez szükséges lehetséges találatok megőrzését vizsgáljuk. Ezzel az APP bizonyítékkiválasztását mérjük. A HA végső beszélt válasza külön elfogadási kapu.

| Útvonal | Vizsgált megoldás |
| --- | --- |
| Referencia | Az eredeti APP keresőkifejezés-tervezése és szemantikus találatválogatása, a meglévő korai visszatérésekkel. |
| Közvetlen | Explicit személy, tárgy és tulajdonság pontos egyezése egy kísérleti strukturált indexben. Az index kézzel annotált szintetikus séma. |
| Hibrid | A modell által készített keresési kifejezéseket helyi tokenek, szótövek és közelítő egyezések váltják ki. A meglévő APP-válogató és a kontextusépítő marad. |
| Összevont | Helyi találati lista után egyetlen modellhívás közösen választ aktuális vagy korábbi bizonyítékot és jelöli a maszkolandó előzményt. |
| Pontos kapu, egyébként referencia | A közvetlen út csak egyező strukturált kulcsnál futna. A többi eset a referencia útján maradna. Az érték a páros próbákból összeszámított változat, külön beépített átjáró nélkül. |

Az időmérés a memóriakeresés műveleti ideje, ezredmásodpercben. A P95 a legközelebbi rang módszerével számolt leíró érték. A pontosság soronként a teljes találati halmaz és az előzménymaszkolás egyezése. A keresési fázis és az APP modellhívásai kerültek mérésre.

## Első DEV-futás

| Útvonal | Medián | P95 | Pontos eset | Modellhívás összesen |
| --- | ---: | ---: | ---: | ---: |
| 5.2.9 referencia | 3726 ms | 5569 ms | 18/22 | 42 |
| Közvetlen strukturált | 0,17 ms | 0,87 ms | 7/7 lefedett, 15 tartózkodás | 0 |
| Hibrid | 1223 ms | 2594 ms | 17/22 | 21 |
| Összevont | 1536 ms | 2151 ms | 20/22 | 22 |
| Pontos kapu, egyébként referencia | 3583 ms | 4398 ms | 20/22 | 30 |

A hibrid egy korábbi állapotra vonatkozó, a referenciában helyes esethez többlet-naplósort adott. Az összevont út mediánja 59%, a leíró P95 61% körüli javulást mutatott. A javított tény többfordulós kérdéséhez azonban a régi állapotot is visszaadta bizonyítékként, holott az idejétmúlt előzményt helyesen maszkolta. A pontos strukturált út minden lefedett esetben eltalálta a tényt. A páros adatokból képzett kapu a hívások 29%-át váltotta ki, a medián körülbelül 4%-kal javult. A strukturált index a szintetikus fixtúrára készült, a valós emlékek indexelése és javításkori konzisztenciája külön igazolandó.

Az első szigorú pontozás minden többlet-naplósort hibának vett. A rögzített javítást megerősítő naplósort azonban külön kell választani a régi állapottól. Az érintett öt esetet ezért pontosított bizonyítékbesorolással ismételtük. Az első futás időadatai megmaradtak, a felülvizsgálati minta eredményét külön közöljük.

## Célzott ismétlés és döntés

| Útvonal az öt felülvizsgált esetben | Medián | P95 (5 mintán a maximum) | Pontos eset | Modellhívás |
| --- | ---: | ---: | ---: | ---: |
| 5.2.9 referencia | 4084 ms | 4566 ms | 5/5 | 10 |
| Hibrid | 2231 ms | 2648 ms | 5/5 | 5 |
| Összevont | 2086 ms | 2250 ms | 4/5 | 5 |
| Pontos kapu, egyébként referencia | 3967 ms | 4566 ms | 5/5 | 6 |

A közvetlen index az öt esetből kettőt fedett le, mindkettőt helyesen, modellhívás nélkül. Az összevont út ugyanazt a hibát megismételte az „És hol van most?” kérdésnél. Az aktuális tény mellett a régi naplóállapotot is kiválasztotta. A referencia az ismétlésben csak az aktuális tényt adta, és mindkét változat helyes előzményazonosítót maszkolt. A hibrid helyesen kezelte az öt ismételt esetet, miközben az első futás történeti eltérése továbbra is nyitott. A kisebb ismételt minta időadatai leíró értékek.

Élesítésre egyik változat sem alkalmas a jelenlegi bizonyíték alapján. A szűk strukturált kapu marad a legkisebb kockázatú következő árnyékjelölt. Ehhez a kulcsot a tényleges tartós adatokból kell felépíteni, javítás és törlés után ellenőrizni az index egyezését, majd futtatni a teljes jóváhagyott memória-korpuszt és a végső Assist-válasz ellenőrzését. Az összevont út csak akkor léphet tovább, ha az aktuális és múltbeli bizonyíték elkülönítése a javított tények többfordulós eseteiben is igazolt.

A meglévő memóriaregresszió 27 tesztje sikeres. A [mérőprogram](recall_shadow_benchmark.py) alapértelmezésben hálózat nélküli ellenőrzést végez. Az élő módot csak az ellenőrzött DEV APP-konténerben, az ott telepített APP forrásával futtasd (`PYTHONPATH=/app /venv/bin/python -u - --live-dev`). Egy részhalmaz neveit a `--cases` kapcsoló fogadja.

A [kérésenkénti mérési adatok](recall_shadow_529_metrics.tsv) csak szintetikus esetazonosítókat és mérési mezőket tartalmaznak.
