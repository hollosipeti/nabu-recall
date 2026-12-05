# Nabu Recall – minőségbiztosítás

## Kötelező kiadási kapu

- Nulla ismert kritikus hiba (adatvesztés, téves írás/törlés, hamis sikerjelzés, titkosítás sérülése).
- A teljes korábbi determinisztikus regressziós készlet és az új reprodukciós tesztek 100%-a sikeres; tesztek gyengítése nem elfogadható.
- SQLCipher és APP konténerellenőrzés kötelező.
- Azonos kiinduló adatokkal, modellbeállításokkal és kérdésekkel összehasonlított funkciónkénti eredmények; igazolt romlás esetén nincs stabil kiadás.
- Válaszidő (medián, p95), tokenek és API-hívások mérése; indokolatlan romlás nem elfogadható.
- Stabil main ág védelme, változtatások külön fejlesztési ágon, verziózva.

## Javasolt AI-minőségi célok

| Terület | Cél |
|---|---:|
| Egyértelmű kérdések, aktuális emlékek | ≥99% |
| Automatikus tanulás, történeti visszakeresés, vegyes kérések | ≥98% |
| Kétértelmű kérések biztonságos értelmezése vagy pontosítása | ≥95% |

A célok nem mért eredmények. A helyes pontosítás vagy biztonságos elutasítás siker, ha a kérés nem végrehajtható egyértelműen. Téves mellékhatás kritikus hiba. A megtanult tervek és szándékok önmagukban nem hibák. Tények, szándékok, történeti állítások és új tények elkülönítése szükséges.

## Mérési protokoll

Külön szimulált AI-val végzett programtesztek és valódi modellel végzett szemantikai tesztek. Mesterséges adatok, elszigetelt tesztnaptár és eszközök; éles háztartási adatok és mellékhatások nélkül. Rögzítendő: commit, modell, beállítások, tesztazonosító, elvárt eredmény, tényleges eredmény, hibasúly, futásszám, idő és tokenhasználat. Funkciónként azonos tesztkészlet, ismétlések, esetszám és bizonytalanság feltüntetése. Kis mintából nem igazolható 99%-os megbízhatóság. A meglévő 380 sikeres automatizált teszt nem egyenértékű 100%-os élő AI-pontossággal.

Első cél: alpha.1 éles célzott regresszió; utána verziózott 300–500 magyar kérésből álló szemantikai készlet fokozatos kiépítése. A teljesítményoptimalizálás csak mérés alapján következik.
