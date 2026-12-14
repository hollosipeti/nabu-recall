# Nabu Recall – biztonságos teszttelepítés

**Tesztcsatorna, nem éles kiadás.** A 4.1.0 fejlesztési szakasz utolsó publikált tesztje 4.1.0-alpha.10; a main éles verzióját mindig külön ellenőrizd. A 4.1.0 kiadási csomag és visszaállítás: [RELEASE_41_HU.md](RELEASE_41_HU.md). A lentebbi verzióspecifikus szakaszok történeti információk. Az állandó HA tesztcsatorna továbbra is `https://github.com/hollosipeti/nabu-recall#alpha-3.3.0-3`. A jelölt ág nem azonos a telepített tesztcsatornával. Csak ellenőrzött CI és biztonsági mentés után frissítsük a tesztcsatornát; a két ág történetét meg kell őrizni, force push nélkül.

## 1. Mit jelent az elkülönítés?

Az APP-ok azonos slugot használnak (nabu_recall), de az eltérő Supervisor repository azonosító külön APP-ot és /data kötetet jelent. Ellenőrizd az alkalmazások információs lapján a repository és Hostname mezőket; ne a megjelenített név alapján dönts. A stabil és teszt APP külön adatbázist, kulcsot, bridge tokent és beállításokat használ. Ne másold át az éles memóriát vagy kulcsot a teszt APP-ba.

A HA-integráció domainje közös (nabu_recall). **Egy HA Core csak egy forráskódverziót tölt be**; a két APP elkülönítése nem két külön integrációverzió párhuzamos futtatása. A teljes izolációhoz külön HAOS tesztpéldány szükséges, éles eszközök és naptárak nélkül. Az alábbi egy Core-os próba átmenetileg lecseréli az integráció kódját, ezért csak karbantartási időablakban végezhető. A normál automatikák ugyanazon HA-ban tovább futnak.

## 2. Előkészületek – még ne frissíts

- Ellenőrzött, letöltött teljes HA-mentés, valamint mindkét APP adatait és konfigurációját tartalmazó mentés. A titkosított recall.sqlite3 és recall.key együtt szükséges; élő adatbázis önálló fájlmásolása nem konzisztens mentés.
- A stabil APP és a már telepített teszt APP repository/Hostname és verziója legyen azonosítva. Kapcsold ki a teszt APP automatikus frissítését a tesztcsatorna publikálása előtt. A stabil APP-ot ne frissítsd.
- Jegyezd fel a jelenlegi Assist pipeline, upstream OpenAI ügynök, Recall config entry és APP célpont beállításait (a titkokat ne küldd logban vagy GitHubra).
- A teszt APP külön tokent és jelszót kapjon. Azonos API-modell és Instructions javasolt a páros összehasonlításhoz. Csak mesterséges tesztemlékek, elkülönített tesztnaptár, teszt-helper és saját teszttelefon.
- Külön teszt OpenAI Conversation upstream és teszt Recall konfigurációs bejegyzés ajánlott. Ugyanazon upstreamhez több Recall entry esetén az LLM-eszközfeloldás nem egyértelmű; ne használj közös upstreamet. A stabil config entry-t tiltsd le, de ne töröld.

## 3. Telepítés – csak jóváhagyott jelölt publikálása után

1. A tesztcsatornán megjelenő verziót ellenőrizd. Az APP és az integráció verziójának egyeznie kell. A jelölt CI sikeressége önmagában nem éles HA-teszt.
2. A stabil APP-ot állítsd le; csak a teszt APP fusson. A stabil Recall helyett átmenetileg a natív OpenAI agent használható, amíg a teszt pipeline elkészül. Ne irányítsd a stabil Recall bejegyzést a teszt APP-ra.
3. Kizárólag a meglévő teszt APP-ot frissítsd az alkalmazások felületén. Ne adj hozzá új repository URL-t, ne telepítsd az alpha-4.0.0 ágat külön APP-ként. Ellenőrizd a teszt APP Hostname-jét és verzióját.
4. A tesztcsatorna jóváhagyott verziójának publikálása után a HA Terminalban:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/alpha-3.3.0-3/install_integration.sh -o /tmp/install_nabu_test.sh
sh /tmp/install_nabu_test.sh alpha-3.3.0-3 --test
```

A telepítő csak a custom_components/nabu_recall kódot cseréli. A régi kód mentése /config/nabu_recall_backups alatt marad. Nem állít át APP-célpontot, nem módosít config entry-t, nem indít automatikusan Core restartot. A --test tudatos opt-in, nem bizonyítja, hogy a cél valóban tesztrendszer. Hiba esetén ne indítsd újra a Core-t, olvasd el a kimenetet és ellenőrizd a korábbi kód helyét. Sikeres telepítés után `ha core restart`.

5. A teszt Recall bejegyzés URL-je a teszt APP tényleges belső Hostname:8765 címe legyen; tokenje is a teszt APP-é. A teszt pipeline válassza ezt az ügynököt. A teszt config entry külön entry_id-jéhez tartozik a proaktív tároló: /config/.storage/nabu_recall.proactive.<entry_id>. Ne másold vagy töröld kézzel.
6. Első körben a proaktív működés, kézbesítés, Waze, kezdeményezett párbeszéd és APP-szerkesztés kapcsolók maradjanak kikapcsolva. A 8765 és 8766 host portokat ne publikáld.

## 4. Kapuk a fokozatos teszteléshez

A [LIVE_TEST_HU.md](LIVE_TEST_HU.md) tesztjegyzőkönyve alapján haladj. A stabil funkciók ellenőrzése után először száraz próba; csak azután engedélyezd egyenként a kézbesítést, a Waze-t, a hangos párbeszédet és az APP-szerkesztést. A tényleges kézbesítés csak ellenőrzött tesztcímzettre. A hangos kérdés nem hitelesíti a beszélőt.

## 5. Visszaállítás

1. Kapcsold ki a proaktív kézbesítést és a proaktív működést a teszt entry-ben, ellenőrizd, hogy nincs folyamatban lévő kézbesítés; állítsd le a teszt APP-ot és tiltsd le a teszt Recall entry-t.
2. Ha 3.4.0-ra kell visszatérni, telepítsd vissza a rögzített 3.4.0 kódot a korábbi stabil mentőágról, vagy a frissítés előtt mentett integrációkönyvtárból. A teszt APP visszaállításához a teszt APP saját mentését használd, ne az éles APP-ét.

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh
sh /tmp/install_nabu.sh stable-3.4.0-before-4.0.0
ha core restart
```

3. Indítsd el a stabil APP-ot; engedélyezd a régi stabil Recall entry-t, válaszd vissza az eredeti Assist pipeline-t. Ellenőrizd a Hostname/token párt, a 3.4.0 verziókat, a meglévő emlékek visszakeresését, a naptárat és a Timert.
4. Ha bármelyik éles adat vagy beállítás megváltozott, állj meg, és az ellenőrzött mentésből állítsd vissza a megfelelő komponenst. A teszt proaktív feladatokat hagyd elkülönítve, ne töröld automatikusan.

A frissítés és a rollback tényleges sikerét csak a HA rendszeren lehet igazolni. Nincs garantált párhuzamos 3.4/4.0 integráció ugyanazon Core alatt.


## 4.1.0-alpha.5 — Performance & Diagnostics (Hybrid nélkül)

Az új jelölt a stabil 4.0.8 kódjára épül, az előző 4.1.0-alpha.4 nem kerül bele. A tesztcsatorna publikálása csak sikeres jelölt- és staging CI után. Az előző teszt image GHCR-ből származott; az alpha.5 a normál HAOS Dockerfile helyi buildjét használja, FP32/ONNX és recall_search_mode opció nélkül. Az automatikus frissítést tiltsd le, előtte a teszt APP DB+kulcs+options mentése szükséges. A meglévő teszt APP-ot frissítsd; a konfigurációban az eltávolított recall_search_mode mező nem használható, ha a Supervisor emiatt hibát jelez, mentés után az elavult mezőt távolítsd el. A korábbi tesztadatbázis esetleges kísérleti cache tábláit és triggereit az alpha.5 nem törli; ne módosítsd kézzel a DB-t. A 4.0.8-alapú teljesítmény összevetését azonos korpuszon, modellbeállításon, cache állapoton kell végezni. A stabil APP marad 4.0.8; a közös HA integráció cseréje ideiglenesen érinti a Core-t. Az APP Teljesítmény menüpontja process-local, újraindításkor nullázódik, APP időket mutat, nem teljes Assist/STT/TTS időt. A kiadási jelölt CI 49124822615: 745/745 PASS; a Supervisor átállás és élő mérés még nincs igazolva.


## 4.1.0-alpha.8 — Aktuális tájékoztatás

A meglévő teszt APP és integráció frissítése szükséges; nincs új APP, adatbázis vagy beállítási séma. A proaktív működés és kézbesítés legyen engedélyezve, a kiválasztott naptár legyen a proaktív naptárlistában és exponálva az Assist számára; a szenzor is legyen exponálva. Az első próba csak tesztcímzettre, telefonos csatornán: „Emlékeztesd [címzettet] két perc múlva, és mondd el az akkor aktuális [szenzor] értékét!” vagy „Emlékeztesd [címzettet] két perc múlva a jelzést követő napi programjairól az alapértelmezett naptárból!” Ellenőrizd a forrásokat/napot a javaslatban, csak ezután hagyd jóvá. Naptárváltozás a létrehozás és kézbesítés között jelenjen meg a friss jelzésben. Az APP előzményében a tényleges kiküldött szöveg látható; nincs beszélőhitelesítés, ne használj érzékeny programcímet közös bemondáshoz. Visszaállítás előtt az új briefinges függő feladatokat vond vissza az APP-ban, állítsd le a tesztkézbesítést, és használd a frissítés előtti APP/integráció mentést. Az alpha.7 és régebbi kód nem tudja értelmezni a briefing forrásait. Az éles adatokat nem kell módosítani.
