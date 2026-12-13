# Nabu Recall 4.0.7 — APP

Az R02 listázási javítás és hangos nyugtázási diagnosztika a stabil main kiadásban. A nyugtázási hiba oka és a javított AI-bemondás még élő ellenőrzést igényel.

A Proactive Intelligence és a Lovelace Agenda kiadása. A stabil main csatornáról a meglévő APP és integráció azonos verzióra frissíthető. Egy Core alatt egyszerre egy integrációkód-verzió fut; a teszt APP adatai elkülönülnek.

- [4.0.0 kiadási ellenőrzés, telepítés és rollback](https://github.com/hollosipeti/nabu-recall/blob/main/docs/RELEASE_4_HU.md)
- [Élő tesztjegyzőkönyv](https://github.com/hollosipeti/nabu-recall/blob/main/docs/LIVE_TEST_HU.md)

## Proactive Intelligence

A HA konfigurációban külön engedélyezhető proaktív működés, kézbesítés, Waze és APP-szerkesztés. Először száraz próba. A Web UI Proactive Intelligence menüje a HA-tól kapott állapotot és az engedélyezett szerkesztési kapcsolat esetén a feladatlistát mutatja. A tartós feladatok HA-ban tárolódnak, nem az APP memóriaadatbázisában. Csak explicit, egyértelmű jóváhagyás után készül tényleges hangutasításos emlékeztető. Az aktív feladatok és az előzmények külön nézetben jelennek meg. Az előzmény alapértelmezésben 14 nap; az aktív feladatokat a takarítás nem törli. A Waze és a jelenlétfüggő telefonos/hangos jelzés külön konfigurálható. A Lovelace Agenda csak olvasható és adminisztrátori jogosultsághoz kötött.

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

## 4.0.7 frissítése

1. Készíts ellenőrzött HA-mentést az APP adataival és beállításaival, valamint az integráció konfigurációjával.
2. A meglévő stabil APP-ot frissítsd 4.0.7-re. Ha nem látszik az új verzió, `ha store reload`.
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

A 4.0.0 futási logikája az alpha.32 jelöltre épül. Alpha.32 CI: 48337997660 (Python, JavaScript, Docker/import PASS). A 4.0.0 csomag CI-je 48341944200: 677/677 Python teszt, JavaScript, Docker és import PASS. A mobilos és tabletes működést a tulajdonos visszaigazolta. A teljes élő regresszió és páros teljesítménymérés még nem dokumentált. Visszaállítás: stable-3.4.0-before-4.0.0 és frissítés előtti HA APP-mentés.

- [Nabu Recall Agenda Lovelace-kártya](https://github.com/hollosipeti/nabu-recall/blob/main/docs/LOVELACE_HU.md)

A 4.0.1 előzménye: alpha.1 CI 48356120117 PASS. Az éles 4.0.0 R01 10/10 PASS; R02 6/8 PASS, 2 PARTIAL. A két natív HA ask_question próba PASS. A javítás után a tényleges éles nyugtázást és listázást ellenőrizni kell. Az éles feladatok listázása közös háztartási olvasás, nem hitelesített személyes hozzáférés. A hangos módosítás és törlés védelme változatlan. 4.0.0 visszaállítása: stable-4.0.0-before-4.0.1, APP-mentés.

A 4.0.2 a természetes érkezési határidős utazási kérés útvonalát javítja; nem változtat a Waze helyfeloldás, jóváhagyás és kézbesítés szabályain. R01 10/10 PASS; a 4.0.1 célzott R02 újratesztelése 5/5 PASS, a nyugtázási hiba eredeti oka továbbra sem ismert. R03 élő újratesztelés szükséges. 4.0.1 visszaállítása: stable-4.0.1-before-4.0.2 és frissítés előtti APP-mentés.

A 4.0.3 a jóváhagyás és kézbesítés szövegét rövidíti. A jóváhagyás a tényleges feloldott jelöltet mondja ki egyszer, magyar megnevezést kérve az AI-tól, megőrizve a szükséges megkülönböztetést. Az eredeti kért cím hangzik el kézbesítéskor; helyfeloldás és forrás az APP-ban megmarad. A 4.0.2 éles R03 tesztje 5 PASS és 1 PARTIAL (angol helynév); a kétcsatornás kézbesítés igazolt. Az élő magyar helyfeloldás és R04 még ellenőrizendő. Visszaállítás: stable-4.0.2-before-4.0.3 és frissítés előtti APP-mentés.

## 4.0.4 — Naptári helyszín

A naptár létrehozó tool opcionális helyszínt továbbít és visszaellenőriz. Megnevezés nélkül a beállított alapértelmezett naptár az írási cél. Kapcsolt utazás csak engedélyezett, Assist számára elérhető naptárból olvasható, egyedi cím és nap alapján. Hiányzó helyszín esetén célhely pontosítás; a külön jóváhagyás változatlan. Élő R07 még nyitott. Visszaállítás: stable-4.0.3-before-4.0.4, előzetes APP-mentés.

## 4.0.5 — Dinamikus utazási kiindulópont

Új utazásnál a konfigurált címzett person entitása az alapértelmezés, nem az otthoni zóna. A HA helyjelentését használja, a nyers koordináta nem kerül a feladatba. Explicit indulási hely felülbírál. A 60 perces frissességi és ismert 500 m GPS-pontossági küszöb kezdeti policy; hiányos adatnál nincs csendes home fallback. Hat órán belüli élő kérésnél egy előzetes Waze-lekérdezés és külön jóváhagyás, nem tartható érkezés esetén figyelmeztetés. Az APP adatbázisa változatlan; régi fix feladatok nem migrálódnak. R09 élő újrateszt szükséges. Visszaállítás: stable-4.0.4-before-4.0.5, előzetes APP-mentés.

## 4.0.6 — Relatív időpont és rövidebb utazási szöveg

Egyértelmű relatív időpontot a HA-integráció számol a kéréskor; az ismert idő pontosítások között megmarad. Többértelmű időnél marad az AI/pontosítás. Utazásnál az érkezési határidő, Waze-becslés és külön jóváhagyás megmarad. Nincs adatbázis-migráció. Mentőág stable-4.0.5-before-4.0.6; élő teszt szükséges.

## 4.0.7 — Rövid utazási bemondás és APP csomagolás

Nem tartható érkezés esetén először figyelmeztetünk; a tényleges Waze-adatok és külön jóváhagyás megmaradnak. Alapértelmezett műszaki beállítások nem hangzanak el; explicit eltérés igen. A build.yaml megszűnik, hivatalos többarchitektúrás HA base:3.22 Dockerfile-ban. Nincs tárolómigráció vagy új APP slug. Mentőág stable-4.0.6-before-4.0.7. Éles Supervisor- és hangpróba szükséges.
