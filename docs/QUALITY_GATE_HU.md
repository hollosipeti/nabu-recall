# Nabu Recall – minőségbiztosítás

Az 5.2.0 aktuális ellenőrzési állapotát a [státuszlap](STATUS_HU.md) és az [Agenda audit](AGENDA_ROUTE_AUDIT_HU.md) tartalmazza. Az 5.0.0 mérési eredményei történeti referenciaként a [kiadási lapon](RELEASE_500_HU.md) maradnak. A korábbi sikeres futások nem helyettesítik az új kiadás tényleges ellenőrzését.

## Kötelező kiadási kapu

- Nulla ismert kritikus hiba (adatvesztés, téves írás/törlés, hamis sikerjelzés, titkosítás sérülése).
- A teljes korábbi determinisztikus regressziós készlet és az új reprodukciós tesztek 100%-a sikeres; tesztek gyengítése nem elfogadható.
- SQLCipher és APP konténerellenőrzés kötelező.
- Azonos kiinduló adatokkal, modellbeállításokkal és kérdésekkel összehasonlított funkciónkénti eredmények; a korábbi kiadásnál rosszabb funkcionális eredmény NEM elfogadott; igazolt romlás esetén nincs stabil kiadás.
- A feldolgozási sebesség és teljesítmény csökkenése NEM elfogadott. Válaszidő (medián, p95), tanulási áteresztőképesség, tokenek és API-hívások mérése azonos feltételekkel; igazolt romlás esetén javítás vagy visszavonás. Mérési zajt ismétléssel különíts el.
- Stabil main ág védelme, változtatások külön fejlesztési ágon, verziózva.
- Monoton, a telepített előző éles kiadásnál nagyobb kiadási verzió. Kötelező, sikeres adatmegőrzési upgrade-teszt a tényleges korábbi APP forrásával és az új konténerrel; teljes tartós sorok, naplóablak, archívum, kulcs, beállítások, WAL és újraindítás ellenőrzése. Tulajdonosi ellenőrzés és független mentés az éles frissítés előtt. [4.1.0 → 4.2.0 kapu](UPGRADE_410_HU.md).

## Javasolt AI-minőségi célok

| Terület | Cél |
|---|---:|
| Egyértelmű kérdések, aktuális emlékek | ≥99% |
| Automatikus tanulás, történeti visszakeresés, vegyes kérések | ≥98% |
| Kétértelmű kérések biztonságos értelmezése vagy pontosítása | ≥95% |

A célok nem mért eredmények. A helyes pontosítás vagy biztonságos elutasítás siker, ha a kérés nem végrehajtható egyértelműen. Téves mellékhatás kritikus hiba. A megtanult tervek és szándékok önmagukban nem hibák. Tények, szándékok, történeti állítások és új tények elkülönítése szükséges.

## Mérési protokoll

A napi hibajavításnál először csak az érintett, reprodukciós és helyi determinisztikus teszteket futtasd. A teljes regressziós kiadási kapu külön terminálból vagy CI-ben is teljesíthető, nem szükséges hozzá Codex. Élő fizetős AI-próbát, különösen teljes élő tesztkört, csak tulajdonosi jóváhagyással indíts. Dokumentációs változtatásnál elegendő a szöveg, hivatkozások és a diff ellenőrzése.

Külön szimulált AI-val végzett programtesztek és valódi modellel végzett szemantikai tesztek. Mesterséges adatok, elszigetelt tesztnaptár és eszközök; éles háztartási adatok és mellékhatások nélkül. Rögzítendő: commit, modell, beállítások, tesztazonosító, elvárt eredmény, tényleges eredmény, hibasúly, futásszám, idő és tokenhasználat. Funkciónként azonos tesztkészlet, ismétlések, esetszám és bizonytalanság feltüntetése. Kis mintából nem igazolható 99%-os megbízhatóság. A meglévő 380 sikeres automatizált teszt nem egyenértékű 100%-os élő AI-pontossággal.

Első cél: alpha.1 éles célzott regresszió; utána verziózott 300–500 magyar kérésből álló szemantikai készlet fokozatos kiépítése. A teljesítményoptimalizálás csak mérés alapján következik.

## Magyar nyelvi minőségi kapu

A meglévő pontossági célértékek minden releváns magyar kategóriára külön érvényesek. Kötelező a természetes többfordulós beszéd, birtokos ragozás, szórend, visszautalás, tagadás, helyesbítés, időbeliség, bizonytalanság, STT-eltérés, személyek megkülönböztetése és vegyes magyar-angol entitásnév. Azonos jelentésű parafrázis ne legyen automatikusan hibás; téves aktuális állapot, személy vagy mellékhatás viszont hiba. A szintetikus feleletválasztós kontextuspróba nem bizonyítja a valós magyar STT-t vagy tanulást. A qa/hungarian_natural.json első kézzel szerkesztett 20 esete önálló, még nem élőben mért részhalmaz.

## 3.3.0 kiadási bizonyítékok

Alpha.4: 414/414 determinisztikus teszt, Docker-build/import PASS, tulajdonosi élő HA-teszt 29/29 PASS. Észlelt sebességnövekedés, de nincs azonos feltételű páros teljesítménymérés vagy teljes 300–500 esetes élő szemantikai mérés. A tulajdonos a főkiadást kérte; ez nem jelenti e nyitott mérési célok teljesítését. A további kiadásokra a minőségi kapu változatlan.


## 3.3.1 kiadási bizonyítékok

A felhasználó által elfogadott alpha.2 APP / alpha.6 HA-integráció: 32/32 szemantikai REST, 4/4 kézi HA-próba és 6/6 fizikai hangpróba, összesen 42/42. Verzióegységesítés után 453/453 programteszt, HAOS Docker build/import PASS ([CI 50494554953](https://github.com/hollosipeti/nabu-recall/actions/runs/50494554953)). A main kiadását a tulajdonos e konkrétan dokumentált állapot ismeretében kérte. A három páros REST-tesztcsoport átlagideje csökkent, de a naptár mediánja és memória kis mintás p95-je kissé nőtt; ismételt mérés, tokenstatisztika és háttértanulási áteresztőképesség még nyitott. Nincs bizonyított tartós lassulás, de ennek hiányát sem igazolja egy-egy mérés. A jelen jóváhagyás kizárólag erre a változatlan futási logikájú helyreállítási kiadásra vonatkozik, nem írja felül a jövőbeli teljesítménykaput. [Aktuális részletes állapot](STATUS_HU.md).
