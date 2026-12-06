# Nabu Recall 3.4.0 — Home Assistant alkalmazás

A 3.4.0 kiadás az APP-ot és a HA-integrációt egyaránt érinti. A meglévő APP frissítendő, nem új APP telepítendő.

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

## Biztonságos frissítés

1. Készíts ellenőrzött HA-mentést az APP adataival és beállításaival, valamint az integráció konfigurációjával.
2. A meglévő stabil APP-ot frissítsd 3.4.0-ra. Ha nem látszik az új verzió, `ha store reload`.
3. A HA terminálban telepítsd az integrációt:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh main
ha core restart
```

4. Ellenőrizd mindkét verziót, a bridge URL/token beállításokat, a megőrzött memóriát, a naptárat és az eszközvezérlést.

## Hol találhatók az emlékek?

A `/data/recall.sqlite3` a SQLCipher AES-256 titkosított adatbázis, a `/data/recall.key` a hozzá tartozó kulcs. Az útvonalak a Nabu Recall APP Docker-konténerén belül értendők: a `/data` az adott APP Supervisor által kezelt, perzisztens adattárolója, nem a HA `/config` könyvtára és nem másik APP `/data` könyvtára. A szokásos File Editor, Studio Code Server és Samba-megosztások nem biztosítanak közvetlen hozzáférést ehhez a privát tárolóhoz. Az éles és a fejlesztői APP külön adatbázist és kulcsot használ. Normál APP-frissítéskor és újraindításkor az adatok megmaradnak; eltávolításkor elveszhetnek.

A két fájl együtt szükséges a visszaállításhoz. Nem kell kézzel megkeresni vagy másolni őket: a Home Assistant Biztonsági mentések felületén válaszd ki a Nabu Recall APP-ot és adatait. A futó adatbázis egyszerű másolata a WAL miatt nem megbízható mentés. A mentést védd, mert a kulcsot és érzékeny APP-beállításokat is tartalmazhatja. Részletek: [biztonsági mentés és karbantartás](https://github.com/hollosipeti/nabu-recall/blob/main/docs/SAFE_CLEANUP_HU.md).

Nem kell új adatbázis. A külön fejlesztői APP (`alpha-3.3.0-3` repository ág) megmaradhat; az adatai nem azonosak az éles APP adataival. Egyszerre csak a kiválasztott APP fusson, az integráció a megfelelő Hostname:8765 címre és tokenre mutasson. Fejlesztői APP esetében a saját ág telepítőjét használd, ne a main-t.

## AI és adatvédelem

A Nabu Recall memória- és naptárutasításai a repóban találhatók; az általános felhasználói Instructions mező változatlan. Az OpenAI API külön díjazású. A megosztott háztartási asszisztens nem hitelesíti a beszélőt; jelszavak, hozzáférési kulcsok, banki és érzékeny személyes adatok tárolása kerülendő. A 8765 és 8766 portokat ne publikáld a külső hálózatra.

## Tesztelt állapot

A 3.4.0 alapjául szolgáló alpha.7: 432/432 automatizált teszt, Docker/import PASS, 7/7 célzott élő teszt. Teljes új regresszió és kontrollált páros mérés még nyitott. Visszaállítás: stable-3.3.0-before-3.4.0 és frissítés előtti HA APP-mentés.
