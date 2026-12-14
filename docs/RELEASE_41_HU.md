# Nabu Recall 4.1.0 — stabil frissítés és visszaállítás

A kiadás a 4.0.8 stabil alapra épülő, elfogadott 4.1.0-alpha.5–.10 fejlesztéseket és az R30 utolsó három javítását (H08–H10) tartalmazza. A Hybrid kísérlet nem része a kiadásnak. Az APP és az integráció azonos 4.1.0 verziója a cél; a stabil csatorna a main. A tesztcsatorna változatlan alpha-3.3.0-3.

## Bizonyítékok

- Alpha.10: fejlesztői CI [49291814676](https://github.com/hollosipeti/nabu-recall/actions/runs/49291814676) és staging CI [49292045475](https://github.com/hollosipeti/nabu-recall/actions/runs/49292045475) success, runtime commit 3f68634d2d6697b3d316fe484bd8d1881082c005.
- Tulajdonosi R31 15/15 PASS (H01–H07); R30.05 5/5 PASS a nappali és távolléti csatornákra, R30.06 4/4 PASS funkcionálisan, R30.07 4/5 PASS, R30.08 5/5 PASS, R30.09 10/10 PASS. A R30.07.4 útvonalhibája, a H08 felületi és H09 szövegfinomítás külön javítva a kiadásjelöltben; az új kód élő ellenőrzése még nem történt meg.
- A valódi éjszakai kézbesítés és a teljes 4.0.8 vs 4.1.0 páros végponti sebesség/tokenmérés nyitott. A diagnosztikai modul nem bizonyít gyorsulást. A tulajdonos 2026-12-14-én kérte a főágra integrálást. A CI és a kis élő próbasor nem általános AI-megbízhatósági garancia.

## Frissítés — a meglévő éles rendszer megőrzésével

1. Készíts és ellenőrizz teljes HA-mentést a stabil APP adataival és opcióival. A titkosított /data/recall.sqlite3 és /data/recall.key együtt mentendő; ne másold kézzel futó adatbázis fájlját.
2. Ha teszt APP fut, kapcsold ki a teszt entry kézbesítését, ellenőrizd a függő és folyamatban lévő feladatokat; tiltsd le a teszt entry-t, állítsd le a teszt APP-ot. Ne töröld a tesztadatokat. Az eredeti éles upstream/URL/token/pipeline beállításokat őrizd meg. Egy Core egy integrációkódot tölt be.
3. A meglévő stabil repository (main) Nabu Recall APP-ján ellenőrizd a kínált 4.1.0 verziót; frissítsd és indítsd el az APP-ot. A slug és adatkönyvtár változatlan.
4. A HA Terminalból:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh main
ha core restart
```

A második parancsot csak a sikeres telepítés után futtasd. A telepítő az integráció kódját menti/cseréli a /config/nabu_recall_backups mentőkönyvtár használatával. Nem módosítja az APP-adatokat vagy a HA config entry-t.
5. Engedélyezd az eredeti éles Recall entry-t, válaszd vissza az éles Assist pipeline-t. Ellenőrizd az APP és HA-integráció verzióját, az eredeti memória visszakeresését, Calendar/Timer/eszközvezérlést. A proaktív beállításokat és címzetteket a README 3.5 pontja alapján ellenőrizd; a teszt feladatai nem kerülnek automatikusan át.
6. Az Agenda erőforrás URL-jét cseréld a meglévő erőforrásnál erre: /nabu_recall/agenda-card.js?v=4.1.0. Ne duplikáld az erőforrást. [Lovelace útmutató](LOVELACE_HU.md).

## Célzott éles ellenőrzés (R32)

| Azonosító | Ellenőrzés |
|---|---|
| R32.1 | Az APP és integráció 4.1.0; a meglévő éles emlék megmaradt. |
| R32.2 | Új kombinált időzített emlékeztető: APP-ban „Telefon + otthon elsődleges bemondás”; a tényleges csatornákat a kézbesítési részletek igazolják. |
| R32.3 | Numerikus szenzor aktuális jelentése; tömör magyar megnevezés, hőmérséklet egy tizedesre kerekítve, nincs felesleges felszólítás. Naptár és kombinált jelentés is friss. |
| R32.4 | Aktív indulási emlékeztetők listája csak utazásokat tartalmaz. Az általános listában az összes megfelelő feladat szerepel. A kis elírásos lista nem válik naptárlekérdezéssé. |
| R32.5 | Normál HA eszközvezérlés, natív timer, naptár és Spotify működik. |

Ne jelöld ezeket PASS-nak az éles tulajdonosi visszajelzés előtt. A frissítésből származó meglévő feladatok csatornája nem migrálódik automatikusan.

## Visszaállítás 4.0.8-ra

Kapcsold ki a kézbesítést és vond vissza az új dinamikus vagy kombinált függő feladatokat: a korábbi integráció az új mezőket nem ismeri. Állítsd le az APP-ot, és az eredeti stabil APP-ot a frissítés előtti mentésből állítsd vissza, ha szükséges. A kód mentőága: stable-4.0.8-before-4.1.0 (005caa9eb7290f986eef4a6776aa7337153d1787).

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh stable-4.0.8-before-4.1.0
```

Siker esetén Core restart, majd az éles APP, entry és pipeline ellenőrzése. A teszt APP-ot és a tesztemlékeket ne töröld.
