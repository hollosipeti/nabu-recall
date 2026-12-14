# Nabu Recall 4.0.0 — történeti kiadási ellenőrzés és frissítés

> A jelenlegi 4.1.0 frissítési és visszaállítási útmutató: [RELEASE_41_HU.md](RELEASE_41_HU.md). Ez az oldal a 4.0.0 történeti dokumentációja.

A `release-4.0.0` ág a végleges kiadás rögzített csomagja; a stabil telepítési csatorna a `main`. A tulajdonos a mobilos és tabletes Lovelace-működést visszaigazolta, és a főkiadást jóváhagyta a még nyitott mérési korlátok ismeretében. Az alpha.32 futási logikája változatlan; verzió, csomagstátusz, telepítő és dokumentáció aktualizálva.

## Bizonyítékok és nyitott kapuk

| Ellenőrzés | Állapot |
|---|---|
| Alpha.32 determinisztikus CI, JavaScript, Docker/import | PASS — [48337997660](https://github.com/hollosipeti/nabu-recall/actions/runs/48337997660) |
| Alpha.28 Waze telefonos kézbesítés | PASS — 2026.12.09. 11:36:07, 34 perc, 11:46 indulás, 12:30 érkezési határidő |
| 4.0.0 csomag CI | PASS — [48341944200](https://github.com/hollosipeti/nabu-recall/actions/runs/48341944200), 677/677 Python teszt, JavaScript, Docker/import |
| Alpha.32 Lovelace mobil/tablet | Tulajdonosi visszaigazolás: működik mindkét eszközön (részletes tesztjegyzőkönyv nélkül) |
| Alpha.32 teljes élő HA regresszió, Waze + hang | Nem dokumentált |
| Azonos feltételű páros teljesítménymérés | Nem dokumentált |

A [LIVE_TEST_HU.md](LIVE_TEST_HU.md) A–E és alpha.29–32 szakaszai alapján ellenőrizd a kritikus eseteket. Ne tekintsd az offline CI-t élő HA-tesztnek. Az adminisztrátori Lovelace-hozzáférés szándékos; a hangos nyugtázás nem személyazonosítás.

## Stabil frissítés — main 4.0.0

1. Készíts ellenőrzött teljes HA-mentést az éles APP adataival és beállításaival együtt. A recall.sqlite3 és recall.key együtt szükséges. Jegyezd fel az éles config entry, pipeline, upstream és APP Hostname kapcsolatát; titkokat ne küldj a repóba.
2. Kapcsold ki a teszt proaktív kézbesítést, várd meg a folyamatban lévő kézbesítések végét; tiltsd le a teszt entry-t és állítsd le a teszt APP-ot. Ne töröld a tesztadatokat. Ne irányítsd az éles bejegyzést a teszt APP-ra.
3. Ellenőrizd, hogy a stabil repository (main) APP-ja ténylegesen 4.0.0 verziót kínál. A meglévő stabil APP-ot frissítsd, ne telepíts új példányt.
4. Integráció a HA Terminalból:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh main
```

Siker esetén `ha core restart`. Az integráció telepítője a kódot cseréli, nem a memóriaadatbázist vagy a config entry-t.
5. Ellenőrizd az APP és az integráció 4.0.0 verzióját, az eredeti éles memóriát, naptárat, Timert és eszközvezérlést. A proaktív beállításokat az éles entry-ben külön állítsd be; a teszt emlékeztetők nem kerülnek automatikusan át. Először száraz próba, majd külön ellenőrzött kézbesítési engedély.
6. A Lovelace erőforrás: `/nabu_recall/agenda-card.js?v=4.0.0`. Ha már létezik, az URL-t cseréld, ne add hozzá újra. Több engedélyezett Recall példány esetén ellenőrizd a kártya entry_id-ját. [Kártya útmutató](LOVELACE_HU.md).

## Visszaállítás 3.4.0-ra

Kapcsold ki a proaktív kézbesítést, állítsd le a 4.0 APP-ot, és az éles APP-ot a frissítés előtti mentésből állítsd vissza. A kód rögzített mentőága: `stable-3.4.0-before-4.0.0`. Az integrációt az újabb telepítővel erről az ágról telepítheted, vagy a /config/nabu_recall_backups mentéséből állíthatod vissza.

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/release-4.0.0/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh stable-3.4.0-before-4.0.0
```

Siker esetén `ha core restart`. Az éles 3.4.0 APP-ot indítsd, ellenőrizd a konfigurációt, pipeline-t és az eredeti emlékeket. A Lovelace Agenda kártyát vedd ki vagy rejtsd el, amíg a 4.0 integráció nem fut. A proaktív tárolót ne töröld manuálisan. A mentés és helyreállítás sikerét csak a valódi HA rendszerben lehet igazolni.

## 4.0.1 — javító frissítés a meglévő éles rendszeren

A 4.0.1 az R02 listázási hibák javítása és a hangos nyugtázás diagnosztikája. Az alpha.1 CI 48356120117 sikeres. A tulajdonos kifejezetten az éles rendszeren kérte a további próbát; ez nem jelenti, hogy a nyugtázási hiba megoldott. Készíts mentést, frissítsd a meglévő stabil APP-ot 4.0.1-re, majd a fent megadott main telepítővel a HA-integrációt. A teszt APP-ot nem kell bekapcsolni vagy átállítani. Ellenőrizd a meglévő emlékeket, az aktív/lezárt/összes emlékeztető listát az APP-pal összevetve, és hozz létre új interaktív emlékeztetőt. A HA-naplóban `Nabu Recall delivery service failed/interrupted`, `delivery result unknown` és `supported reply` sorok adnak diagnosztikát. A sikeres nyugtázás az APP-ban acknowledged státuszt igényel. A részletes élő eredmény még nyitott.

Visszaállítás a közvetlen előző 4.0.0-ra: kapcsold ki a kézbesítést, várd meg a folyamatban lévő hívásokat, állítsd le az APP-ot, szükség esetén állítsd vissza a frissítés előtti APP-mentést, majd:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh stable-4.0.0-before-4.0.1
```

Siker esetén `ha core restart`. A mentés és helyreállítás sikerét a tényleges HA rendszeren ellenőrizd. Az éles konfigurációt és emlékeztető-tárolót ne töröld.

## 4.0.2 — R03.1 javítás

A meglévő éles APP és integráció helyben frissíthető a main telepítővel, előzetes mentés után. Az adattárolás és konfiguráció változatlan. A 4.0.1 célzott R02 eredménye 5/5 PASS. A természetes érkezési kérés javítását az R03.1 újratesztelésével ellenőrizd. Visszaállításkor használd a `stable-4.0.1-before-4.0.2` ágat az integráció telepítőjével és a frissítés előtti APP-mentést. A 4.0.2 nem módosítja a Lovelace JavaScriptet.

## 4.0.3 — kommunikációs javítás

A meglévő éles APP és integráció helyben frissíthető a main telepítővel, előzetes mentés után. Adattárolás és konfiguráció változatlan. 4.0.2 R03: 5 PASS, 1 PARTIAL (angol helynév). A 4.0.3 a tényleges jelölt egyszeri, tömör jóváhagyását és az eredeti célhely kézbesítését célozza; az AI nyelvi választása még ellenőrizendő. Mentőág stable-4.0.2-before-4.0.3; APP-mentés. Lovelace JavaScript változatlan.

## 4.0.4 — R07 helyszín és naptárfeloldás

Frissítés a meglévő stabil APP és integráció helyben frissítésével, előzetes HA/APP-mentés után. Nincs adatbázis- vagy proaktív tárolómigráció. A Lovelace erőforrás változatlan kódú. Visszaállítás: stable-4.0.3-before-4.0.4, előzetes APP-mentés. R07 célzott élő újrateszt: docs/LIVE_TEST_HU.md. A konfigurált alapértelmezett naptár legyen a proaktív engedélyezett és Assist-exposed naptárak között, ha annak eseményeihez indulási emlékeztetőt kérsz.

## 4.0.5 — R09 dinamikus címzettpozíció

A futási változás a HA-integrációban van; az APP verziót szinkronizáljuk, nincs adatbázis- vagy tárolómigráció. A jelölt ág release-4.0.5, előző mentőág stable-4.0.4-before-4.0.5. Régi fix feladatokat nem módosítunk automatikusan. Éles R09 újrateszt szükséges, költség/latency mérés nyitott; új Waze-előbecslés csak a hat órán belüli élő utazási kéréshez. A helyadat és küszöb értelmezése a changelogban.

## 4.0.6 — relatív idő és utazási kommunikáció

Futási változás a HA-integrációban, APP verzió szinkronizálva. Mentőág stable-4.0.5-before-4.0.6, jelölt release-4.0.6. Nincs tárolómigráció vagy új kötelező AI-hívás; szűk parser csak a ténylegesen egyértelmű relatív időt oldja fel. Külön jóváhagyás és kézbesítés változatlan. Éles R17 szükséges.

## 4.0.7 — rövid bemondás és APP build

Warning-first javaslat és kézbesítés, alapértelmezett műszaki beállítások elhagyása, explicit eltérések és külön jóváhagyás változatlanok. APP build.yaml törlés, hivatalos multi-arch HA base:3.22. CI mindkét platformon, éles frissítés és R17 nyitott. Mentőág stable-4.0.6-before-4.0.7; jelölt release-4.0.7. DB/slug/függőségi specifikáció változatlan.


## 4.0.8 — kiadási jelölt, 2026-12-13

A release-4.0.8 ág a main 4.0.7 alapjára épül, Hybrid kód nélkül. Az integráció jelölt ágáról csak explicit --test kapcsolóval telepíthető, a main kiadása még nem engedélyezett. A teszt APP és az éles APP adatbázisát ne keverd; mindkettőről külön mentés DB+kulcs+options, valamint HA integrációs mentés. A 4.1.0-alpha.4 teszt APP magasabb verziója miatt egyszerű Supervisor update nem alkalmas a 4.0.8 visszafelé telepítésére. A páros tesztet izolált környezetben vagy jóváhagyott biztonságos tesztcsatorna-csomaggal kell elvégezni, a stabil adatok érintése nélkül. A main kiadás előtt azonos korpusz, modell és beállítások, pozitív/negatív memória, történet, törlés/módosítás, vegyes/live, Agenda mobil/tablet, hívásszám, token, medián/p95 és teljes regresszió ellenőrzése. A korábbi alpha.4 CI nem igazolja ezt a jelöltet. Rollback: stable-4.0.7-before-4.0.8 és a teljes mentés.


2026-12-13: 4.0.8 runtime jelölt fc6d38682a8c22b13ed113ee5f93504a242b7dfd, [CI 49122044867](https://github.com/hollosipeti/nabu-recall/actions/runs/49122044867) teljes PASS, 738/738 Python, Lovelace JS és mindkét natív HAOS Docker build/import/architektúra. A két reprodukciós hiba javítva determinisztikus tesztekkel, nem élő AI-igazolás. Az összehasonlítás 17 fájlt érint, nincs Hybrid runtime, FP32 modell, új függőség, config/DB migráció. Mentőág stable-4.0.7-before-4.0.8 ellenőrizve a 0392026262bbeb1b8a66e262521bc57ba2fbe93f 4.0.7 main commitra. Main és állandó tesztcsatorna c056a57 változatlan. Az élő szemantikai és teljesítménykapu nyitott: a selector plusz rövid utasítása változtathat a tokenhasználaton és latencián, az opcionális jelzés nem független tényellenőrzés. A 4.0.8 stabil kiadás még nem engedélyezett. Következő: a 4.0.7/4.0.8 azonos tesztadatú kontrollált vizsgálata, nem további Hybrid refaktor.


### 2026-12-13 — 4.0.8 stabil kiadási döntés

A tulajdonos kifejezetten kérte a főverzió kiadását az élő teszt előtt, a nyitott szemantikai és teljesítménykapu ismeretében. A runtime jelölt fc6d38682a8c22b13ed113ee5f93504a242b7dfd CI 49122044867: 738/738 Python, JavaScript és mindkét HAOS natív build/import PASS. A kiadási döntés kivétel az előzetes élő kapu alól, nem PASS minősítés; a stabil 4.0.7 visszaállítási ág megőrzött. Az APP és integráció 4.0.8, nincs Hybrid motor, új függőség vagy DB-migráció. A 4.1.0-alpha.4 állandó tesztcsatorna és a külön Hybrid fejlesztési ág érintetlen. Frissítés előtt ellenőrzött éles HA/APP-mentés, teszt kézbesítés letiltása, teszt entry és APP leállítása; meglévő main APP frissítése és main integráció telepítése. Éles R25: meglévő emlékek, ismeretlen tulajdonság, korábbi válaszok történeti visszakeresése, módosítás/törlés, vegyes/live, Calendar/Spotify/Timer/proaktív és Agenda felület célzott ellenőrzése. Azonos körülményű sebességmérés és tokenhasználat továbbra is nyitott; igazolt romláskor visszaállítás vagy célzott javítás. Nem állítunk garantált gyorsulást vagy hallucinációmentességet.
