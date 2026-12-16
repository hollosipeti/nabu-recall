# Nabu Recall – biztonságos teszttelepítés

**Tesztcsatorna, nem éles kiadás.** A mostani tesztjelölt 4.1.1-alpha.3, a 4.1.0 stabil főág változatlan; a main éles verzióját mindig külön ellenőrizd. A 4.1.0 kiadási csomag és visszaállítás: [RELEASE_41_HU.md](RELEASE_41_HU.md). Az állandó HA tesztcsatorna továbbra is `https://github.com/hollosipeti/nabu-recall#alpha-3.3.0-3`. A jelölt ág nem azonos a telepített tesztcsatornával. Csak ellenőrzött CI és biztonsági mentés után frissítsük a tesztcsatornát; a két ág történetét meg kell őrizni, force push nélkül.

A szemantikai alpha.3 saját kapcsolói és első rövid próbasorozata: [SEMANTIC_TRIAL_HU.md](SEMANTIC_TRIAL_HU.md).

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

1. A tesztcsatornán megjelenő 4.1.1-alpha.3 verziót ellenőrizd. Az APP és az integráció verziójának egyeznie kell. A jelölt CI sikeressége önmagában nem éles HA-teszt.
2. A stabil APP-ot állítsd le; csak a teszt APP fusson. A stabil Recall helyett átmenetileg a natív OpenAI agent használható, amíg a teszt pipeline elkészül. Ne irányítsd a stabil Recall bejegyzést a teszt APP-ra.
3. Kizárólag a meglévő teszt APP-ot frissítsd az alkalmazások felületén. Ne adj hozzá új repository URL-t, ne telepíts külön APP-ot minden új jelölt ágról. Ellenőrizd a teszt APP Hostname-jét és verzióját.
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
2. A meglévő stabil APP és integráció azonos, tényleges main verzióját használd. A stabil visszaállítási útmutató: [RELEASE_41_HU.md](RELEASE_41_HU.md). Régebbi verzióra visszatéréskor a nem kompatibilis függő briefing/kombinált feladatokat előbb vond vissza. A teszt APP helyreállításához kizárólag saját mentését használd.
3. Indítsd el a stabil APP-ot, engedélyezd az eredeti stabil Recall entry-t, telepítsd a megfelelő main vagy rögzített rollback integrációt és indítsd újra a Core-t. Válaszd vissza az eredeti Assist pipeline-t. Ellenőrizd a Hostname/token párt, a verziókat, a meglévő emlékek visszakeresését, a naptárat és a Timert.
4. Ha bármelyik éles adat vagy beállítás megváltozott, állj meg, és az ellenőrzött mentésből állítsd vissza a megfelelő komponenst. A teszt proaktív feladatokat hagyd elkülönítve, ne töröld automatikusan.

A frissítés és a rollback tényleges sikerét csak a HA rendszeren lehet igazolni. Nincs garantált párhuzamos 3.4/4.0 integráció ugyanazon Core alatt.

A régi 4.0/alpha.5/alpha.8 specifikus telepítési feljegyzések: [teljes eredeti dokumentum](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/TEST_INSTALL_HU.md).
