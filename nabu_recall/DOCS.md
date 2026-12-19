# Nabu Recall 3.3.1 — kiadási jelölt

A 3.3.1 kiadási jelölt az elfogadott APP 3.3.1-alpha.2 és HA-integráció 3.3.1-alpha.6 működését tartja meg. A kiadási döntésig a telepített recovery csatornán ne változtass; nincs szükség újratelepítésre. A 3.3.0-ra vonatkozó alábbi telepítési útmutató történeti, a main parancs nem a jelenlegi recovery rendszerre vonatkozik.

A 3.3.0 kiadás az APP-ot és a HA-integrációt egyaránt érinti. A meglévő APP frissítendő, nem új APP telepítendő.

- [Teljes magyar telepítési és használati útmutató](https://github.com/hollosipeti/nabu-recall/blob/release-3.3.1/README.md)
- [OpenAI-utasítások forrástérképe](https://github.com/hollosipeti/nabu-recall/blob/release-3.3.1/NABU_RECALL_PROMPT.md)
- [Biztonsági mentés és karbantartás](https://github.com/hollosipeti/nabu-recall/blob/release-3.3.1/docs/SAFE_CLEANUP_HU.md)
- [Változásnapló](https://github.com/hollosipeti/nabu-recall/blob/release-3.3.1/nabu_recall/CHANGELOG.md)

## Képességek

- AI-alapú tartós memória és 45 napos kereshető, szó szerinti beszélgetési napló.
- Automatikus tanulás, megerősített mentés, módosítás és egyenkénti törlés. Tömeges hangos törlés tiltott.
- Aktuális és történeti adatok elkülönítése az aktív HA-beszélgetésben, célzott ideiglenes kontextusmaszkolással. Az eredeti napló megmarad.
- Jelszóval védett Web UI, karbantartási előnézet, jóváhagyott műveletek és támogatott visszavonás. Forgó napló kézi végleges törlése legfeljebb 40 kiválasztott, nem védett bejegyzésenként; nincs visszavonás. A tartós emlékhez kötött vagy feldolgozatlan sorok védettek.
- Integrált naptárlekérdezés és létrehozás, opcionális Google Calendar API-val egyedi eseménymódosítás, törlés és támogatott ismétlődő sorozatok kezelése. Nem minden RRULE vagy eseménytípus támogatott.
- Az eredeti OpenAI Conversation ügynök eszközvezérlése megmarad.

## Biztonságos frissítés (korábbi 3.3.0 main, történeti)

1. Készíts ellenőrzött HA-mentést az APP adataival és beállításaival, valamint az integráció konfigurációjával.
2. A meglévő stabil APP-ot frissítsd 3.3.0-ra. Ha nem látszik az új verzió, `ha store reload`.
3. A HA terminálban telepítsd az integrációt:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh main
ha core restart
```

4. Ellenőrizd mindkét verziót, a bridge URL/token beállításokat, a megőrzött memóriát, a naptárat és az eszközvezérlést.

A titkosított `/data/recall.sqlite3` és `/data/recall.key` együtt mentendő. Nem kell új adatbázis. A külön fejlesztői APP (`alpha-3.3.0-3` repository ág) megmaradhat; az adatai nem azonosak az éles APP adataival. Egyszerre csak a kiválasztott APP fusson, az integráció a megfelelő Hostname:8765 címre és tokenre mutasson. Fejlesztői APP esetében a saját ág telepítőjét használd, ne a main-t.

## AI és adatvédelem

A Nabu Recall memória- és naptárutasításai a repóban találhatók; az általános felhasználói Instructions mező változatlan. Az OpenAI API külön díjazású. A megosztott háztartási asszisztens nem hitelesíti a beszélőt; jelszavak, hozzáférési kulcsok, banki és érzékeny személyes adatok tárolása kerülendő. A 8765 és 8766 portokat ne publikáld a külső hálózatra.

## Tesztelt állapot

A 3.3.0 alapjául szolgáló alpha.4: 414 automatizált teszt, sikeres Docker-build/import, 29/29 tulajdonosi élő HA-teszt. A felhasználó gyorsulást észlelt; objektív páros teljesítménymérés és nagy mintás szemantikai vizsgálat még nem történt.
