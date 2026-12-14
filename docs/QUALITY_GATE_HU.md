# Nabu Recall – minőségbiztosítás

## Kötelező kiadási kapu

- Nulla ismert kritikus hiba (adatvesztés, téves írás/törlés, hamis sikerjelzés, titkosítás sérülése).
- A teljes korábbi determinisztikus regressziós készlet és az új reprodukciós tesztek 100%-a sikeres; tesztek gyengítése nem elfogadható.
- SQLCipher és APP konténerellenőrzés kötelező.
- Azonos kiinduló adatokkal, modellbeállításokkal és kérdésekkel összehasonlított funkciónkénti eredmények; a korábbi kiadásnál rosszabb funkcionális eredmény NEM elfogadott; igazolt romlás esetén nincs stabil kiadás.
- A feldolgozási sebesség és teljesítmény csökkenése NEM elfogadott. Válaszidő (medián, p95), tanulási áteresztőképesség, tokenek és API-hívások mérése azonos feltételekkel; igazolt romlás esetén javítás vagy visszavonás. Mérési zajt ismétléssel különíts el.
- Stabil main ág védelme, változtatások külön fejlesztési ágon, verziózva.

## Javasolt AI-minőségi célok

| Terület | Cél |
|---|---:|
| Egyértelmű kérdések, aktuális emlékek | ≥99% |
| Automatikus tanulás, történeti visszakeresés, vegyes kérések | ≥98% |
| Kétértelmű kérések biztonságos értelmezése vagy pontosítása | ≥95% |

A célok nem mért eredmények. A helyes pontosítás vagy biztonságos elutasítás siker, ha a kérés nem végrehajtható egyértelműen. Téves mellékhatás kritikus hiba. A megtanult tervek és szándékok önmagukban nem hibák. Tények, szándékok, történeti állítások és új tények elkülönítése szükséges.

## Mérési protokoll

Külön szimulált AI-val végzett programtesztek és valódi modellel végzett szemantikai tesztek. Mesterséges adatok, elszigetelt tesztnaptár és eszközök; éles háztartási adatok és mellékhatások nélkül. Rögzítendő: commit, modell, beállítások, tesztazonosító, elvárt eredmény, tényleges eredmény, hibasúly, futásszám, idő és tokenhasználat. Funkciónként azonos tesztkészlet, ismétlések, esetszám és bizonytalanság feltüntetése. Kis mintából nem igazolható 99%-os megbízhatóság. A sikeres automatizált teszt nem egyenértékű 100%-os élő AI-pontossággal.

Cél: célzott éles regresszió és verziózott 300–500 magyar kérésből álló szemantikai készlet fokozatos kiépítése. A teljesítményoptimalizálás csak mérés alapján következik.

## Magyar nyelvi minőségi kapu

A meglévő pontossági célértékek minden releváns magyar kategóriára külön érvényesek. Kötelező a természetes többfordulós beszéd, birtokos ragozás, szórend, visszautalás, tagadás, helyesbítés, időbeliség, bizonytalanság, STT-eltérés, személyek megkülönböztetése és vegyes magyar-angol entitásnév. Azonos jelentésű parafrázis ne legyen automatikusan hibás; téves aktuális állapot, személy vagy mellékhatás viszont hiba. A szintetikus feleletválasztós kontextuspróba nem bizonyítja a valós magyar STT-t vagy tanulást. A qa/hungarian_natural.json első kézzel szerkesztett 20 esete önálló, még nem élőben mért részhalmaz.

## Aktuális kiadási bizonyíték és kivételek

4.1.0: 779/779 Python, JavaScript és natív amd64/aarch64 APP build/import PASS ([CI #1465](https://github.com/hollosipeti/nabu-recall/actions/runs/49307441443)). A tulajdonos kérte a főkiadást az alpha.10 élő regresszió után; H08–H10 új kódjának éles igazolása, valódi éjszakai próba és teljes kontrollált teljesítménymérés még nyitott. Ez nem PASS minősítés a nyitott kapukra, és nem automatikus felmentés jövőbeli kiadásra.

Az aktuális esetek a [tesztprotokollban](LIVE_TEST_HU.md), eredmények és kudarcok a [HISTORY.md](../HISTORY.md)-ban, nyitott célok a [ROADMAP.md](../ROADMAP.md)-ban. Korábbi részletes kiadási kapuk: [teljes eredeti dokumentum](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/QUALITY_GATE_HU.md).
