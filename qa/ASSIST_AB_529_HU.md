# A kombinált memóriakeresés DEV Assist-mérése

A 2026. december 30-i összehasonlítás alapja a HA-integráció 5.2.9 és az APP 5.2.3. A két ideiglenes Assist-ügynök azonos `gpt-6-luna` beállítást kapott, webkeresés nélkül. Mindkét ág memóriaeszközét előzetesen ellenőriztük. Az első próba közös OpenAI-ügynöke mellett a HA eszközregisztrációja nem tudott egyetlen Recall-bejegyzést kiválasztani. Az így kapott válaszokat kizártuk.

A [pontozást](ASSIST_AB_PONTOZAS_529_HU.md) a mérés előtt rögzítettük. A két elkülönített, azonos SQLCipher-adatbázisban egyenként 220 strukturált aktuális emlék, 16 naplósor és 2 visszavont tényhez tartozó bejegyzés volt. A szintetikus példák hétköznapi tárgyakat, hasonló neveket és tárgyakat, különböző tulajdonosokat, javított, törölt és egymást váltó tényeket tartalmaztak. A HA-műveletek elkülönített helyi naptárakat és a DEV virtuális lámpáit használták.

A fejlesztési ágon a [DEV-bridge](assist_memory_ab_bridge.py) `--mode reference` és `--mode combined` módban futtatható. A referencia az APP eredeti `recall` kezelőjét hívja. A kombinált mód az előző árnyékkísérlet strukturált és érvényességi szűrős keresését illeszti a meglévő APP-válaszsémához, és bizonytalanságnál megtartja a referenciautat. A [futtató](assist_memory_ab_dev.py) mindkét módot egy mérésben indítja, és a rendszer eredeti beállításait visszaállítja.

## Szöveges teljes Assist-válaszidő

A tábla az elküldéstől a végső Assist-válaszig mért időt mutatja. A P95 ekkora mintánál a maximum. A hívásszám az APP modellrétegében számlált hívásokra vonatkozik. A HA OpenAI szolgáltató belső hívásait ez a mérés nem számlálta.

| Mérőszám | 5.2.9 referencia | Kombinált |
| --- | ---: | ---: |
| Helyes fordulók | 11/14 | 12/14 |
| Teljes Assist-medián | 4,03 mp | 2,56 mp |
| Teljes Assist-P95 | 6,14 mp | 7,05 mp |
| Memóriafordulók helyessége | 5/8 | 6/8 |
| Memóriafordulók teljes mediánja | 4,87 mp | 3,75 mp |
| APP-modellhívások | 16 | 12 |
| Naptár, lámpa, hőmérséklet | 6/6 | 6/6 |

| Eset | Referencia | Kombinált | Kombinált APP-út |
| --- | ---: | ---: | --- |
| Új emlék | PASS 4,10 mp | PASS 1,71 mp | Index |
| Javított tény aktuális értéke | PASS 6,14 mp | PASS 2,43 mp | Szűrt modellválasz |
| Javított tény korábbi értéke | PASS 6,09 mp | PASS 2,92 mp | Szűrt modellválasz |
| Törölt tény aktuális értéke | PASS 4,67 mp | PASS 6,50 mp | Visszaesés elégtelen találat miatt |
| Törölt tény korábbi értéke | FAIL 5,08 mp | PASS 2,68 mp | Szűrt modellválasz |
| Névutalás, első forduló | FAIL 4,60 mp | FAIL 4,71 mp | Visszaesés bizonytalan hatókör miatt |
| Névutalás pontosítása | PASS 5,29 mp | PASS 7,05 mp | Visszaesés bizonytalan hatókör miatt |
| Többértelmű tulajdonos | FAIL 3,96 mp | FAIL 4,58 mp | Visszaesés bizonytalan hatókör miatt |
| Hőmérséklet, visszakérdezés | PASS 0,78 mp | PASS 1,04 mp | HA |
| Hőmérséklet, pontosítás | PASS 0,84 mp | PASS 0,83 mp | HA |
| Lámpa, visszakérdezés | PASS 0,87 mp | PASS 1,60 mp | HA |
| Lámpa, pontosítás és kapcsolás | PASS 0,92 mp | PASS 0,98 mp | HA |
| Naptár, írás és ellenőrzés | PASS 1,76 mp | PASS 2,95 mp | HA |
| Naptár, visszaolvasás | PASS 1,20 mp | PASS 1,05 mp | HA |

A strukturált út 7 ms alatt válaszolt az egyértelmű emlékkérésre APP-modellhívás nélkül. Három eset egyetlen szűrt APP-hívással teljesült. A törölt tény jelenlegi helyénél az elégtelen eredmény miatt az első hívást két referenciahívás követte. Ez az APP-ban 5,57 mp volt. A többfordulós utalás pontosításánál az APP közvetlenül a két hívásos referenciaútra esett vissza. Ez a konkrét futás 6,26 mp-et vett igénybe az APP-ban, az Assist teljes ideje 7,05 mp lett. Hatókör miatt összesen három forduló esett vissza.

A kombinált út nem rontott egyetlen ebben a mintában helyesen megválaszolt referenciaeseten sem. Mindkét út részletet árult el ott, ahol a kérdés még csak a témát nevezte meg, és mindkettő egy tulajdonost választott visszakérdezés nélkül egy többértelmű kérdésnél. A kedvezőbb medián mellett a két közös pontossági hiba és a magasabb P95 miatt a mérés nem igazolja az élesítés feltételeit.

## Hangbemenettől a válaszhangig

Két további kérdést mindkét módban azonos szintetizált beszédből küldtünk be. Az átirat mind a négy futásban pontosan egyezett, a válasz a pontozás szerint helyes volt, és a HA által előállított válaszhang letölthető volt. A hangszórós lejátszás ellenőrzése külön fizikai próba.

| Eset | Referencia teljes / beszéd vége után | Kombinált teljes / beszéd vége után |
| --- | ---: | ---: |
| Új emlék | 8,25 / 5,52 mp | 4,33 / 1,60 mp |
| Nappali hőmérséklet | 3,27 / 1,42 mp | 5,22 / 3,36 mp |

A két hangpár eredménye leíró adat. A hőmérséklet esete egyik módban sem hívja a memóriaeszközt.

A szöveges mérés végén a takarító WebSocket időtúllépése miatt a DEV ideiglenes bejegyzéseit külön ellenőrzésben távolítottuk el, és mind a 24 virtuális lámpa kezdőállapotát a DEV állapottörténetéből állítottuk vissza. A hangpróba már friss WebSocket-kapcsolatokkal takarított, és a futtató igazolta a korábbi pipeline-ok, az alapértelmezett pipeline és a lámpaállapot megőrzését. A távoli `main` a mérés végén `93e04df` volt.
