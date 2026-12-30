# Strukturált memóriaindex és érvényességi szűrés · DEV árnyékpróba

Alap: az 5.2.9 integrációhoz tartozó 5.2.3 APP. A referencia az APP eredeti memóriakeresője. A kísérlet külön folyamatban, szintetikus SQLCipher-tárolón futott, `gpt-6-luna` modellel. Az éles kérés útja, a futásidejű integráció és a főág nem változott.

## Index és tárolóéletciklus

Az index a meglévő `entity`, `fact`, `fact_projection` és `memories` táblákat olvassa. Csak az egyező, nem átlátszatlan vetületet indexeli. A kulcs az egyértelmű tulajdonos, tárgy és a támogatott tulajdonság. Több egyezés, ütköző örökölt sor vagy nyitott tranzakció esetén nincs közvetlen találat. Az index a kapcsolat saját írásait és a másik kapcsolat által végzett írást is figyeli, majd újraépül.

A ha-dev tényleges memóriatárának mintavétele csak darabszámot adott ki. A mintavételkor 0 tartós sor és 0 indexelhető vetület volt. A lefedettség nem mérhető valós, nem üres állományon. Az életcikluspróba elkülönített tárolón a meglévő FactBridge felvételi, módosítási és törlési útját futtatta. Ellenőrizte a kényszerített visszagörgetést, a másik kapcsolatból érkező örökölt írást, a névütközést, a törlés utáni találathiányt és az adatbázis újranyitását.

## Érvényességi korlát

A jelenre vonatkozó egyértelmű kérdésben az összevont modell kizárólag tartós, aktuális tényazonosítót választhat. A napló aktuális bizonyítékként nem kerül a promptba. A biztosan visszavont, teljes korábbi asszisztensállítás kikerül a modellnek küldött előzményekből, és a maszkolás rögzül. A történeti út csak naplóbizonyítékot adhat. Érvénytelen azonosító, időközben változott állapot vagy bizonytalan hatókör esetén az 5.2.9 keresője fut. Az egyértelműen aktuális kérésre visszakapott tartós tényeket az árnyékpróba ismét a jelenlegi tárolóhoz ellenőrzi. Az el nem dönthető hatókörnél a referencia saját viselkedése marad az összehasonlítás alapja.

A determinisztikus próbák hibás, régi naplóazonosítókat adtak vissza mesterséges modellválaszként. Az aktuális kérésnél egy sem jutott át. Ugyanez a régi naplóbejegyzés történeti kérdésre megmaradt. Az időközben törölt kiválasztott sor az aszinkron modellvárakozás után sem került aktuális találatként a kimenetbe.

## Mérés

A célzott készlet 15 eset. A korábbi referencia négy hibásként értékelt kérdése mellett ragozás, elírás, szóhatáros félrehallás, többfordulós utalás, új strukturált tény, módosítás, törlés, törölt állapot történeti visszakérdezése és többértelmű tulajdonos szerepel. A pontosság feltétele a teljes bizonyítékhalmaz és az előzménymaszkolás egyezése. Az idők az APP memóriakeresését mérik, a P95 a legközelebbi mért rang értéke. A kombinált mód párosított becslés. Pontos indexkulcsnál a közvetlen út idejét használja, más esetben megőrzi az ellenőrzött keresés és esetleges visszaesés tényleges idejét.

Az első pilotban a modell nem mindig egész azonosítókat adott vissza az objektumkulcsos bemenetből. A szigorú ellenőrzés ezt helyesen elutasította, de a visszaesés miatt az ellenőrzött út mediánja 5867, P95-e 9319 ms volt 44 modellhívással. A referencia ugyanezen a 15 eseten 4054 ms mediánt, 6226 ms P95-öt és 30 hívást mért. A második futásban az azonosítók explicit numerikus mezőként szerepeltek, és az egyértelműen többértelmű kérések a referencia útján maradtak.

| Második futás, 15 eset | Medián | P95 | Pontos eset | Modellhívás |
| --- | ---: | ---: | ---: | ---: |
| 5.2.9 referencia | 4338 ms | 6940 ms | 12/15 | 30 |
| Összevont, érvényességi szűréssel | 1334 ms | 6773 ms | 13/15 | 25 |
| Strukturált index + ellenőrzött összevont út + referencia | 1334 ms | 6773 ms | 13/15 | 23 |

A kombináció a páros mintában minden, az 5.2.9 által helyesen megoldott esetet megőrzött. Az index két esetet talált meg önállóan, hét esetben az ellenőrzött összevont út adott találatot, hat esetnél lefutott az eredeti kereső. A kombináció mediánja 69%-kal, P95-e körülbelül 2%-kal lett kisebb. A P95 értéke ennél a mintanagyságnál a leglassabb mért eset.

**A korábban hibás négy referenciaeset** (pontos fúrókérés, ragozott fúrókérés, ékezet- vagy helyesíráshibás fúrókérés, valamint a javítás utáni „És hol van most?”) ebben a futásban 4/4 helyes volt. A referencia soronként az aktuális tartós tényt és az azzal azonos javítást megerősítő naplómondatot adta vissza. A pontosított pontozás ezeket azonos bizonyítéknak veszi. Az ellenőrzött összevont út mind a négy esetben csak az aktuális tartós tényt adta, és a többfordulós esetben maszkolta a felülírt választ.

A törölt tárgy mostani helyére egyik változat sem adott vissza törölt tényt. A törölt hely múltbeli lekérdezése és az azonos tulajdonosú, azonos nevű két tény teljes visszaadása a második futásban továbbra is hiányzott. Ezért a történeti eseten külön vizsgáltuk, hogy a forrás időpontja és a visszavonási állapota segíti-e a modellt.

## Történeti utánmérés és döntés

| Útvonal · három történeti és törlési eset | Medián | P95 (maximum) | Pontos eset | Modellhívás |
| --- | ---: | ---: | ---: | ---: |
| 5.2.9 referencia | 4843 ms | 5674 ms | 2/3 | 6 |
| Érvényességi szűréssel, napló-időponttal és visszavonási jelzéssel | 1220 ms | 5887 ms | 3/3 | 5 |

A modell a törölt tény helyét múltbeli bizonyítékként visszaadta. Az aktuális kérdésnél a visszavont helyet továbbra is kizárta. A három eseten a medián javult, a leglassabb kérés viszont 212 ms-mal hosszabb lett. A kísérlet kis, célzott minta, és az APP bizonyítékválasztásáig tart.

A következő árnyékjelölt a pontos strukturált találat és az érvényességi szűrő kombinációja. Élesítéshez a nem üres valós állományon mért lefedettség, az ütköző kulcsok kezelése, a teljes jóváhagyott memória-korpusz és a végső Assist-válasz regressziója is szükséges. A bizonytalan hatókör továbbra is az 5.2.9-es referencia útján marad. Ilyenkor a próba az eredeti kereső viselkedését hordozza, ezért a felülírt tények kizárására az elkülönített árnyékág bizonyítékai csak a vizsgált, felismerhető hatókörben érvényesek.

A [kérésenkénti eredmények](recall_shadow_validity_529_metrics.tsv) csak szintetikus azonosítókat tartalmaznak. A [mérőprogram](recall_shadow_validity.py) alapértelmezésben hálózat nélküli, a korábbi `recall_shadow_benchmark.py` mellett fut. A meglévő 119 regressziós teszt sikeres.
