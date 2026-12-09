# Nabu Recall 4.0.0-alpha.31 — fejlesztői APP

Ez a 4.0 fejlesztői jelölt. A stabil 3.4.0 APP nem frissítendő erre. A meglévő állandó tesztcsatorna megőrzendő. A jelölt publikálása és ellenőrzött mentés után a teszt APP és a HA-integráció azonos verzióval próbálható. Egy Core alatt egyszerre csak egy integrációkód-verzió fut.

- [4.0 teszttelepítés és rollback](https://github.com/hollosipeti/nabu-recall/blob/alpha-4.0.0/docs/TEST_INSTALL_HU.md)
- [Élő tesztjegyzőkönyv](https://github.com/hollosipeti/nabu-recall/blob/alpha-4.0.0/docs/LIVE_TEST_HU.md)

## Proactive Intelligence

A HA konfigurációban külön engedélyezhető proaktív működés, kézbesítés, Waze és APP-szerkesztés. Először száraz próba. A Web UI Proactive Intelligence menüje a HA-tól kapott állapotot és az engedélyezett szerkesztési kapcsolat esetén a feladatlistát mutatja. A tartós feladatok HA-ban tárolódnak, nem az APP memóriaadatbázisában. Csak explicit, egyértelmű jóváhagyás után készül tényleges hangutasításos emlékeztető. Az élő kompatibilitás és teljesítmény még ellenőrzendő.

- [Teljes magyar telepítési és használati útmutató](https://github.com/hollosipeti/nabu-recall/blob/main/README.md)
- [OpenAI-utasítások forrástérképe](https://github.com/hollosipeti/nabu-recall/blob/main/NABU_RECALL_PROMPT.md)
- [Biztonsági mentés és karbantartás](https://github.com/hollosipeti/nabu-recall/blob/main/docs/SAFE_CLEANUP_HU.md)
- [Változásnapló](https://github.com/hollosipeti/nabu-recall/blob/main/nabu_recall/CHANGELOG.md)

## Képességek

- AI-alapú tartós memória és 45 napos kereshető, szó szerinti beszélgetési napló.
- Automatikus tanulás, megerősített mentés, módosítás és egyenkénti törlés. Tömeges hangos törlés tiltott.
- Aktuális és történeti adatok elkülönítése az aktív HA-beszélgetésben, célzott ideiglenes kontextusmaszkolással. Az eredeti napló megmarad.
- Jelszóval védett Web UI, karbantartási előnézet, jóváhagyott műveletek és támogatott visszavonás. Forgó napló kézi végleges törlése legfeljebb 40 kiválasztott, nem védett bejegyzésenként; nincs visszavonás. A tartós emlékhez kötött vagy feldolgozatlan sorok védettek.
- Integrált naptárlekérdezés és létrehozás, opcionális Google Calendar API-val egyedi eseménymódosítás, törlés és támogatott ismétlődő sorozatok kezelése. Nem minden RRULE vagy eseménytípus támogatott.
- Az eredeti OpenAI Conversation ügynök eszközvezérlése megmarad.

## Stabil 3.4.0 frissítése vagy visszaállítása (nem alpha telepítés)

1. Készíts ellenőrzött HA-mentést az APP adataival és beállításaival, valamint az integráció konfigurációjával.
2. A meglévő stabil APP-ot frissítsd 3.4.0-ra. Ha nem látszik az új verzió, `ha store reload`.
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

A 3.4.0 alapjául szolgáló alpha.7: 432/432 automatizált teszt, Docker/import PASS, 7/7 célzott élő teszt. Teljes új regresszió és kontrollált páros mérés még nyitott. Visszaállítás: stable-3.3.0-before-3.4.0 és frissítés előtti HA APP-mentés.

- [Nabu Recall Agenda Lovelace-kártya](https://github.com/hollosipeti/nabu-recall/blob/alpha-4.0.0/docs/LOVELACE_HU.md)
