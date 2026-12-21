# Nabu Recall 4.2.3-alpha.2 (helyi fejlesztői változat)

A Home Assistant Assist kiegészítése tartós memóriával, 45 napos naplóval és intelligens naptárkezeléssel. Két komponensből áll: ez a HAOS APP tárolja és dolgozza fel az emlékeket; a külön Nabu Recall HA-integráció köti össze az APP-ot a meglévő OpenAI Conversation ügynökkel.

Az APP a 4.2.1-es integrációval tesztelendő. A pontosan megjelölt objektum adatai több sorból is eltávolíthatók. Két külön modellértékelés eltérésekor pontosítás szükséges. A napló továbbra is kereshető.

## Mire használható?
- Tartós emlék mentése, visszakeresése, javítása, célzott részleges és többsoros törlése; 45 napos kereshető napló.
- Jelszóval védett Web UI a memória és a napló megtekintéséhez, külön jóváhagyott karbantartási műveletekkel.
- Naptári lekérdezés, egyedi eseményműveletek és opcionálisan Google heti sorozatok kezelése. Nem minden sorozatmódosítás vagy különleges Google-esemény igazolt.
- A HA meglévő eszközvezérlése, natív időzítője és konfigurált Spotify-listázása továbbra is használható.

**Nem része ennek a kiadásnak:** proaktív emlékeztető, Waze indulási feladat, telefonos/hangos kézbesítés, halasztás/nyugtázás, proaktív Agenda/Lovelace. Ezek a 4.x fejlesztési ágban maradtak.

## Beállítás

Az APP konfigurációjában: `openai_api_key`, `openai_model` (alapérték `gpt-4.1-mini`), legalább 32 karakteres `bridge_token`, `dashboard_password`. A belső APP-cím a Home Assistant által kijelzett Hostname és 8765 port. A két portot ne tedd ki külső hálózatra. Az OPEN WEB UI gombbal ellenőrizd az APP-ot (10 percig érvényes bejelentkezés).

## Frissítés és mentés

A meglévő APP-ot frissítsd, ne telepítsd újra. Ha a jelenlegi APP a `recovery-3.3.0-baseline` repository-csatornához tartozik, azt őrizd meg; a 3.3.1 ugyanott elérhető. Az elfogadott alfa páros újratelepítés nélkül is használható.

A teljes HA-mentésben őrizd meg a titkosított `/data/recall.sqlite3` adatbázist, a hozzá tartozó `/data/recall.key` fájlt és a konfigurációt. A 4.1.0 → 4.2.0 normál verziófrissítés adatmegőrzési tesztje sikeres két mesterséges SQLCipher-adatbázison (252/252 tartós sor mindkettőben). Az éles frissítés ellenőrzött APP- és Core-mentést, utána a tényleges emlékek ellenőrzését igényli. A 4.1.0-ról ne válts 3.3.1-re eltávolítással. A proaktív feladatok nem futnak a 4.2.0-ban.

Az integráció külön frissítendő HA Terminalból a [README pontos utasításai](https://github.com/hollosipeti/nabu-recall#32-ha-integráció) szerint, majd HA Core restart szükséges. A telepítő a memóriaadatokat nem módosítja. Másik APP-ra vagy adatbázisra ne válts pusztán a verziószám miatt.

## További információ
- [Teljes magyar telepítési és használati útmutató](https://github.com/hollosipeti/nabu-recall/blob/main/README.md)
- [Aktuális státusz és korlátok](https://github.com/hollosipeti/nabu-recall/blob/main/docs/STATUS_HU.md)
- [Biztonsági mentés és karbantartás](https://github.com/hollosipeti/nabu-recall/blob/main/docs/SAFE_CLEANUP_HU.md)
- [OpenAI-utasítások helye](https://github.com/hollosipeti/nabu-recall/blob/main/NABU_RECALL_PROMPT.md)
- [Változásnapló](https://github.com/hollosipeti/nabu-recall/blob/main/nabu_recall/CHANGELOG.md)

Az emlékezet a háztartásban közös, nincs hiteles beszélőazonosítás; ne tárolj jelszót, hozzáférési kulcsot, banki vagy érzékeny személyazonosító adatot. Az OpenAI API külön díjazású.

### Helyi alpha.2 diagnosztika

Az APP naplójában az AI start és AI end sorokat folyamaton belül az id köti össze. A unix_ms az időpont, az elapsed_ms monoton órával mért időtartam. A napló a művelettípust, aktív hívásszámot és eredményt vagy kivételtípust rögzíti. A mérés az APP kliensére terjed ki. A hitelesített Web UI összesítője a háttérfeladat, a memóriazár és az aktív AI-hívások állapotát is elérhetővé teszi a QA-futtatónak.

A memóriakezelés 24 másodperces APP-határideje a kérés beolvasását, a zárvárakozást és a két modellfázist együtt korlátozza. A tervező 16 és az ellenőrző 7 másodperces kerete nem nőtt. Az APP a tranzakció végén is ellenőrzi a határidőt és az észlelt kapcsolatbontást. Elveszett válasznál az állapotot ellenőrizni kell az ismétlés előtt. A véglegesítés és a válasz kézbesítése között még megszakadhat a kapcsolat.

A háttértanuló az időközben megváltozott adatok alapján legfeljebb egyszer tervez újra kötegenként. Második ütközéskor a feldolgozás függőben marad. A karbantartási előnézetet ütközéskor újra kell kérni.

A /bridge/manage kéréshez küldhető egyedi UUIDv4 az operation_id mezőben. A kliens az első küldés előtt rögzítse, és ugyanahhoz a művelethez tartsa meg. Megerősített írás azonos azonosítóval és azonos szöveggel, beszélgetésben újraindítás után sem fut újra. Az APP az előző visszaigazolást adja vissza replayed jelzéssel és üres effects listával. Eltérő kérés ugyanazzal az azonosítóval hibát ad. A 4.2.1 kliens nem küld azonosítót, ezért az APP generál egyet, és az azonos szöveget ugyanazon beszélgetésben 60 másodpercig szűri. Ez szándékos ismétlést is kiszűrhet. Bizonytalan kimenetelnél ellenőrizd a tényleges állapotot.
