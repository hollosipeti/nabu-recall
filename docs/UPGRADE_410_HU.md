# 4.1.0 → 4.2.0 — történeti adatmegőrzési kiadási kapu

> Ez a dokumentum a 4.2.0 korábbi ellenőrzéseit őrzi. Az aktuális 5.0.0 frissítési útmutató a [README-ban](../README.md#4-frissítés-és-visszaállítás) található.

**Állapot: tulajdonos által jóváhagyott 4.2.0 MAIN kiadás, sikeres automatizált adatmegőrzési kapuval.** A 4.2.0 a már elfogadott 3.3.1 futtatási logikája, nem a proaktív 4.1.0 kód folytatása. A kisebb 3.3.1 verzió a 4.1.0-ra nem szabályos HAOS APP-frissítés; emiatt tilos az eltávolítás/újratelepítés. A recovery 3.3.1 csatorna külön megőrzött, nem változik. A konkrét éles adatbázis ellenőrzése frissítés után szükséges.

## Automatizált kiadási ellenőrzés

A CI a korábbi main pontos commitját (`d12d2d9d81fe95358a5cc3fd5e43083583831965`) külön könyvtárban ellenőrzi ki. A `qa/verify_upgrade_410.py` annak valódi Store, maintenance és SQLCipher kódjával állít elő mesterséges, titkosított adatbázisokat, majd a 4.2.0 tényleges, összeépített APP-konténerével nyitja meg azokat a hálózat kikapcsolása mellett.

- Azonos repository, APP slug, indítóprogram, beállítási séma és titkosítási kód.
- 252 tartós emlék, teljes soradatok és azonosítók, időbélyegek, forráshivatkozások, 200-on túli lapozás.
- Aktív, archivált, lejárt és feldolgozásra váró napló; karbantartási előzmény.
- Titkosítási kulcs és APP options fájl hash-e változatlan.
- Leállított/szabályosan lezárt, valamint még nem checkpointolt, WAL-os adatbázispélda.
- Meglévő emlék keresése, 45 napos naplóretenció (a lejárt naplósortól származó tartós emlék is megmarad), új emlék írása, újranyitás, SQLCipher integrity_check.
- Teljes korábbi unit regresszió, Docker build és import.

Minden teszt mesterséges, privát emlékek és titkos kulcsok nem kerülnek a repóba vagy a CI-naplóba. A kapu sikeresen futott a jelölt CI-jében; az eredmények alább dokumentáltak. A szimulált konténerpróba nem bizonyítja előre a Supervisor konkrét példányának sikeres frissítését vagy a felhasználó egyedi adatbázisának sértetlenségét.

## Éles frissítési folyamat

1. A 4.1.0 Web UI-ban ellenőrizd a tartós emlékeket, dokumentáld csak a darabszámot és néhány saját ismert emléket (ne küldj titkos adatot). A két APP külön adatbázissal rendelkezik: a main és a recovery nem felcserélhető.
2. Készíts és tölts le független HA-mentést a main APP-ról és a Core-ról, a hozzá tartozó konfigurációval. Az APP ID/hostname, URL, modell, bridge token és kulcs maradjon meg. A mentésben legyen meg az adatbázis és a kulcs. A mentést ne töltsd fel nyilvános helyre.
3. A sikeres CI és tulajdonosi jóváhagyás után frissítsd az eredeti main APP-ot a HA felületén (Update, mentés az előző verzióról bekapcsolva). Az APP-ot ne töröld és ne válts recovery APP-ra. A HA integrációt külön frissítsd a jóváhagyott kiadás telepítőjével; a meglévő adatbejegyzést ne töröld. Ha korábban a recovery APP hostnevét állítottad be, ellenőrizd, hogy a tényleges main APP-hoz kapcsolódsz.
4. Ellenőrizd az APP verziót, Web UI/összes emlék darabszámát és ismert régi emlékeket. Csak az adatmegőrzés igazolása után fussanak új írási tesztek, természetes magyar kérdésekkel, elkülönített tesztadatokkal. A korábbi elfogadási készlet és teljesítménykapu érvényes.
5. Hiba esetén állítsd le az APP-ot; ne inicializálj üres adatbázist, ne távolítsd el az APP-ot. Őrizd meg az új állapotról is a mentést; a régi ellenőrzött APP/konfiguráció mentés célzott visszaállítása külön egyeztetendő. Ne állítsd vissza vakon az egész HA-t.

A proaktív emlékeztetők, Waze, kézbesítés és Agenda nem aktívak a 4.2.0-ban. A külön Core-ban tárolt proaktív állapot nem része a fenti APP adatbázistesztnek; azt nem alakítjuk át vagy töröljük, működését nem állítjuk helyre. A 45 napos napló- és hét napos memória-karbantartási előzményretenció természetes lejárata nem adatvesztési regresszió. A tartós tényeknek nincs lejáratuk.

## 2026-12-19 — a jelölt CI-eredménye

Futtatókód és adatmegőrzési teszt: `007372f92f03a62566839bb82197882bc707821c`, [CI 50502168412](https://github.com/hollosipeti/nabu-recall/actions/runs/50502168412). A GitHub Actions job és minden lépése SUCCESS, a naplóban 453/453 korábbi unit teszt, `ADDON_IMPORT_OK`, `LEGACY_410_SEED_OK` és kétszer `UPGRADE_410_OK` szerepel. Mindkét független mesterséges SQLCipher példányban 252/252 tartós sor azonos maradt, beleértve a régi metaadatokat, aktív és archivált naplót, függő feldolgozást, karbantartási előzményt, eredeti kulcsot és options fájlt. A leállított és WAL-os példányban az új emlék és a restart is sikeres. A 45 napnál régebbi próbanapló a szabály szerint lejárt, a hozzá kötődő tartós tény nem veszett el. A jelölt APP/HA futási kódja a 3.3.1-é, csak a csomagverzió változott.

A valódi HA Supervisor-frissítés, a tulajdonos mentett régi emlékeinek felületén történő ellenőrzése és a jelölt élő végponti mérés **még nem történt meg**. A jelölt tesztelésekor a main és a recovery használati csatorna nem mozdult. A dokumentált sikeres CI után a tulajdonos jóváhagyta a 4.2.0 MAIN kiadását; a recovery változatlan. A frissítés előtt továbbra is kötelező a független APP- és Core-mentés.
