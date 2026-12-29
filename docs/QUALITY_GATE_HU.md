# Nabu Recall – minőségbiztosítás

Az aktuális verziók ellenőrzési állapotát a [státuszlap](STATUS_HU.md) és az [Agenda audit](AGENDA_ROUTE_AUDIT_HU.md) tartalmazza. Az 5.0.0 mérési eredményei történeti referenciaként a [kiadási lapon](RELEASE_500_HU.md) maradnak. A korábbi sikeres futások nem helyettesítik az új kiadás tényleges ellenőrzését.

## Kötelező kiadási kapu

- Nulla ismert kritikus hiba (adatvesztés, téves írás/törlés, hamis sikerjelzés, titkosítás sérülése).
- A teljes korábbi determinisztikus regressziós készlet és az új reprodukciós tesztek 100%-a sikeres; tesztek gyengítése nem elfogadható.
- SQLCipher és APP konténerellenőrzés kötelező.
- Azonos kiinduló adatokkal, modellbeállításokkal és kérdésekkel összehasonlított funkciónkénti eredmények; a korábbi kiadásnál rosszabb funkcionális eredmény NEM elfogadott; igazolt romlás esetén nincs stabil kiadás.
- A feldolgozási sebesség és teljesítmény csökkenése NEM elfogadott. Válaszidő (medián, p95), tanulási áteresztőképesség, tokenek és API-hívások mérése azonos feltételekkel; igazolt romlás esetén javítás vagy visszavonás. Mérési zajt ismétléssel különíts el.
- Igazolt CI, sikeres alkalmazható élő ellenőrzések és tulajdonosi jóváhagyás szükséges a stabil közzétételhez. Az összeállított AI-utasítások és a dinamikus eszközleírások konzisztenciája minden stabil kiadás előtt ellenőrzendő. [Prompt-audit](../NABU_RECALL_PROMPT.md#kötelező-stabil-kiadási-ellenőrzés)
- Monoton, a telepített előző éles kiadásnál nagyobb kiadási verzió. Kötelező, sikeres adatmegőrzési upgrade-teszt a tényleges korábbi APP forrásával és az új konténerrel; teljes tartós sorok, naplóablak, archívum, kulcs, beállítások, WAL és újraindítás ellenőrzése. Tulajdonosi ellenőrzés és független mentés az éles frissítés előtt. [4.1.0 → 4.2.0 kapu](UPGRADE_410_HU.md).

## Javasolt AI-minőségi célok

| Terület | Cél |
|---|---:|
| Egyértelmű kérdések, aktuális emlékek | ≥99% |
| Automatikus tanulás, történeti visszakeresés, vegyes kérések | ≥98% |
| Kétértelmű kérések biztonságos értelmezése vagy pontosítása | ≥95% |

A célok nem mért eredmények. A helyes pontosítás vagy biztonságos elutasítás siker, ha a kérés nem végrehajtható egyértelműen. Téves mellékhatás kritikus hiba. A megtanult tervek és szándékok önmagukban nem hibák. Tények, szándékok, történeti állítások és új tények elkülönítése szükséges.

## Mérési protokoll

Az önálló ha-dev futtatás és a jóváhagyások szabálya az [AGENTS.md-ben](../AGENTS.md#munkakör-és-jóváhagyás) található. A determinisztikus kiadási kör alapja a [GitHub CI](../.github/workflows/tests.yml): Python 3.12, függőségek, compileall, teljes unittest, HAOS Docker-build és import, valamint SQLCipher-adatmegőrzés. Helyben, valódi SQLCipher-környezettel: `PYTHONPATH=nabu_recall python -m unittest discover -s tests -v`. Az izolált naptári ellenőrzést a [naptári CI](../.github/workflows/post-alpha-qa.yml) futtatja.

Külön szimulált AI-val végzett programtesztek és valódi modellel végzett szemantikai tesztek. Mesterséges adatok, elszigetelt tesztnaptár és eszközök; éles háztartási adatok és mellékhatások nélkül. Rögzítendő: commit, modell, beállítások, tesztazonosító, elvárt eredmény, tényleges eredmény, hibasúly, futásszám, idő és tokenhasználat. Funkciónként azonos tesztkészlet, ismétlések, esetszám és bizonytalanság feltüntetése. Kis mintából nem igazolható 99%-os megbízhatóság. A teljes automatizált PASS önmagában nem igazolja az élő AI pontosságát.

A 300–500 magyar kérésből álló, verziózott szemantikai készlet mérési cél. A teljesítményoptimalizálást méréssel indokold.

## Magyar nyelvi minőségi kapu

A meglévő pontossági célértékek minden releváns magyar kategóriára külön érvényesek. Kötelező a természetes többfordulós beszéd, birtokos ragozás, szórend, visszautalás, tagadás, helyesbítés, időbeliség, bizonytalanság, ékezet- és STT-eltérés, az önjavító és ellipszises párbeszéd, személyek megkülönböztetése és vegyes magyar-angol entitásnév. Azonos jelentésű parafrázis ne legyen automatikusan hibás; téves aktuális állapot, személy vagy mellékhatás viszont hiba. A szintetikus feleletválasztós kontextuspróba nem bizonyítja a valós magyar STT-t vagy tanulást. A qa/hungarian_natural.json első kézzel szerkesztett 20 esete önálló, még nem élőben mért részhalmaz.

A normál élő kérés legyen önmagában érthető, természetes magyar mondat, egyértelmű tárggyal és szükség esetén naptárral, dátummal, hatókörrel. A hiányos vagy többértelmű kérést külön, név szerint jelölt párbeszéd- vagy pontosítási esetként futtasd. Ellenőrizd a kiválasztott célt és a tényleges állapotváltozást. A kulcsszóegyezés vagy a modell állítása önmagában kevés. A normalizálás őrizze meg a jelentést és a személyazonosságot. Szemantikai tanulásnál fogadd el az azonos jelentésű megfogalmazást. A determinisztikus útvonalakat és a strukturált invariánsokat pontosan ellenőrizd.

A funkcionális regresszió része az egyes tartós emlékek hangos, egyenkénti törlésének ellenőrzése. Rögzítsd a reprodukció eredményét, az érintett commitokat, a CI-bizonyítékot és a nyitott tételeket. A megtanult szándék megőrizhető, végrehajtott változásként csak igazolt művelet jelenhet meg.
