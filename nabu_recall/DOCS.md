# Nabu Recall 4.1.1-alpha.3 — teszt APP

A Home Assistant meglévő OpenAI Conversation asszisztensének kettős memóriával, ellenőrzött naptárkezeléssel és opcionális proaktív feladatokkal bővített rendszere. Az APP és a HA-integráció külön telepített komponensek; mindkettő tesztverziója 4.1.1-alpha.3. A stabil main 4.1.0.

## Beállítás és frissítés

- [Részletes telepítés és integráció összes beállítása](https://github.com/hollosipeti/nabu-recall/blob/main/README.md)
- [4.1.0 frissítés, éles/teszt elkülönítés és visszaállítás](https://github.com/hollosipeti/nabu-recall/blob/main/docs/RELEASE_41_HU.md)
- [Lovelace Agenda](https://github.com/hollosipeti/nabu-recall/blob/main/docs/LOVELACE_HU.md)

Az APP konfigurációjában OpenAI Platform API-kulcs, modell, legalább 32 karakteres véletlen bridge token és Web UI jelszó szükséges. A HA-integráció ugyanazt a tokent és a tényleges belső APP Hostname:8765 címet használja. A 8765 és 8766 host portokat ne publikáld. Az eredeti OpenAI Conversation agentet tartsd meg; az Assist pipeline a Nabu Recall ügynököt válassza.

Frissítés előtt ellenőrzött HA- és APP-mentés, `/data/recall.sqlite3` és `/data/recall.key` együtt. A meglévő stabil APP frissíthető, nem kell új példány vagy memóriaadatbázis. A külön teszt APP nem azonos az éles APP-pal; ne másold át az adatokat. Egy Core egy integrációkódot tölt be.

A meglévő teszt APP frissítése után a tesztintegráció telepítése a HA Terminalból (a stabil entry letiltása és mentés után):

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/alpha-3.3.0-3/install_integration.sh -o /tmp/install_nabu_test.sh && sh /tmp/install_nabu_test.sh alpha-3.3.0-3 --test
```

Sikeres telepítés után `ha core restart`. Az APP önálló frissítése nem helyettesíti az integrációt. Ellenőrizd a két tesztverziót, a tesztmemóriát és a HA-vezérlést; az éles memóriát ne irányítsd át.

## Képességek és kezelés

- Titkosított tartós memória és 45 napos szó szerinti napló; automatikus tanulás, ellenőrzött egyedi javítás/törlés. A megosztott hangasszisztens nem hitelesíti a beszélőt.
- Jelszóval védett Web UI: emlékek, napló, karbantartási előnézet és jóváhagyás. Kézi naplótörlés legfeljebb 40 nem védett bejegyzésenként, végleges; feldolgozatlan és aktív tartós emlékhez kötött sor védett.
- Proactive Intelligence: HA-oldali feladatok, jóváhagyás, aktív/lezárt/összes nézet, 14 nap alapértelmezett előzmény; idő- és állapotvezérelt emlékeztetők, Waze, jelenlétfüggő telefon és elsődleges hang, külön interaktív nyugtázás. A száraz próba és élő kézbesítés külön engedélyezés.
- Dinamikus tájékoztatás: jóváhagyott naptár/szenzor friss értéke a jelzéskor; nincs új AI-hívás a kézbesítéshez. Függő élő feladat külön megerősítéssel visszavonható.
- Teljesítmény: APP indítása óta mért, korlátos mintákból számolt idők, hívások/tokenek, útvonalak és TXT-export. Restartkor nullázódik, nem teljes Assist válaszidő.

Az OpenAI API külön díjazású; az általános HA Instructions megmarad. Ne tárolj jelszavakat, hozzáférési kulcsokat, pénzügyi vagy érzékeny személyes adatokat. A HA proaktív feladattároló nem titkosított memóriavault.

- [Adatmentés és karbantartás](https://github.com/hollosipeti/nabu-recall/blob/main/docs/SAFE_CLEANUP_HU.md)
- [Változásnapló](https://github.com/hollosipeti/nabu-recall/blob/main/nabu_recall/CHANGELOG.md)
- [Élő tesztállapot és történet](https://github.com/hollosipeti/nabu-recall/blob/main/HISTORY.md)

A jelölt alapjának CI-je: 1097/1097 Python, JS, amd64/aarch64 build/import PASS. A kiadási CI és az élő elfogadás külön igazolandó.

Szemantikai próba: APP konfiguráció `semantic_memory: true`, majd APP restart; a teszt integráció opcióiban `semantic_memory_routing` bekapcsolása. Mindkét kapcsoló alapból kikapcsolt. A teljes próba és visszaállítás: [SEMANTIC_TRIAL_HU.md](https://github.com/hollosipeti/nabu-recall/blob/alpha-3.3.0-3/docs/SEMANTIC_TRIAL_HU.md).
