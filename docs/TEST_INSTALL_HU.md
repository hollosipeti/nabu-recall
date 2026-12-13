# Nabu Recall 4.0 – biztonságos teszttelepítés

**Tesztcsatorna, nem éles kiadás.** A 4.0 fejlesztése az alpha-4.0.0 ágon történt; a main éles verzióját mindig külön ellenőrizd. Az utolsó jelölt alpha.32; a végleges csomag kiadási ellenőrzése: [RELEASE_4_HU.md](RELEASE_4_HU.md). Az állandó HA tesztcsatorna továbbra is `https://github.com/hollosipeti/nabu-recall#alpha-3.3.0-3`. A jelölt ág nem azonos a telepített tesztcsatornával. Csak ellenőrzött CI és biztonsági mentés után frissítsük a tesztcsatornát; a két ág történetét meg kell őrizni, force push nélkül.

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
4. A tesztcsatorna jóváhagyott 4.0 kiadása után a HA Terminalban:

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

### 4.1.0-alpha.1 fejlesztési jelölt (még nem telepíthető a Supervisorból)

Az állandó tesztcsatorna URL-je és slugja nem változik. A 4.1.0-alpha.1 jelenleg kizárólag dev-4.1.0-hybrid-search ágon, CI image artifact előkészítéssel; ne telepítsd az integrációt éles HA-ra. A `recall_search_mode` alapértéke legacy, shadow csak összehasonlít; aktív hibrid még nincs. Az image publikálás, anonymous pull ellenőrzés, tesztcsatorna történetmegőrző integrációja és CI gate után következhet a valódi HA frissítés. Mentés: a teszt APP adatbázisa és kulcsa együtt, plusz HA integráció beállításainak megőrzése. A main 4.0.7 változatlan.

A GHCR közzététel csak azonos commitú sikeres natív és unit CI után, kézi publish workflow-val lehetséges. A modelllicenc ellenőrzése és mindkét anonim pull PASS kötelező. Az állandó tesztágon semmilyen frissítés nem történt.

A közzététel indítása az explicit qa/FP32_PUBLISH_REQUEST.json dev commiton keresztül történik (nem létezik még). A rögzített upstream modelllicenc és a projekt licencszövege a konténerben marad, az ellenőrzés natív architektúrán történik.

A natív terjesztési kapu PASS (48878364675), az explicit 4.1.0-alpha.1 publish request elkészült. A registry és a Supervisor frissítés még nincs igazolva.

### 4.1.0-alpha.1 tesztcsatorna frissítés igazolva

A meglévő alpha-3.3.0-3 repository immár a CI-igazolt c96db83 commitot mutatja. Mindkét GHCR image letölthető. Csak a teszt APP-ot frissítsd normál Supervisor felületről, előtte ellenőrzött teszt APP backup (DB+kulcs+options) és integráció backup. Első indulás legacy. Az integráció frissítése a tesztág saját telepítőjével: `curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/alpha-3.3.0-3/install_integration.sh -o /tmp/install_nabu.sh`, majd `sh /tmp/install_nabu.sh alpha-3.3.0-3 --test`, siker esetén `ha core restart`. Az integráció egy példányban települ a Core-ra, ezért ez a stabil integráció kódját is lecseréli: csak kontrollált tesztben, visszaállítási mentéssel. Legacy smoke után recall_search_mode: shadow és teszt APP restart. Tényleges HA teszt még nincs igazolva; aktív hibrid válaszadás nem engedélyezett.

2026-12-13: alpha.3 GHCR 49001750014 PASS mindkét natív push és anonim pull; staging d79ca55531d8e987434c6705e0e6c6fd6e287018 CI 49108115653 minden job PASS, 803/803 Python, JS dátumelválasztó, mindkét Alpine és mindkét pontos Supervisor registry image három offline üzemmód (legacy/shadow/hybrid) startup/indexing PASS. Fast-forward alpha-3.3.0-3 ellenőrzött (előző 9a5e4cf, ahead 3, behind 0), aktuális tesztcsatorna d79ca55, tree e6aa08a24197262bd7f6b61be47a855a7a2d80d6. Stabil main 0392026 változatlan. Teszt APP frissíthető a meglévő f4e5f567_nabu_recall csatornán; integráció külön telepítendő --test, Core restart, frontend reload, mentés. Legacy kezdés, utána R23 páros aktív hibrid vizsgálat. Tényleges HA telepítés, mobil/tablet megjelenés, élő AI minőség és sebesség még nem igazolt. Nagy korpusz coverage ismert nyitott hiba; nem stabil kiadás. Következő: tulajdonosi R23, nem újabb előzetes fejlesztési kör.


### 2026-12-13 — alpha.4 tesztcsatorna frissítve

Runtime 7259e0aea1eee95021ccde078ac3f7a99c2b5b74: unit CI 49116249125 810/810 Python, JS, mindkét HAOS build/import PASS; natív FP32 CI 49116249118 minden job PASS, K40/K80 300/300 szintetikus jelöltlefedettség, exact reload amd64 sha256:97c5467f2b450b85655ecc42d142a105501938231854037a9e29d818acdea87d, aarch64 sha256:30badfc42e388e028f20998504c919446c5251f7b08f217f0bfb0489c27f7aed. GHCR 49118006633 mindkét publikálás és anonymous pull PASS. Staging c056a57afc556f487f086f6ea08fa507aeb43c6f, CI 49118141569: 811/811 Python, JS, mindkét Alpine és mindkét exact Supervisor registry image offline legacy/shadow/hybrid boot/indexing PASS. Állandó alpha-3.3.0-3 fast-forward (d79ca55 → c056a57, ahead 6, behind 0) és visszaolvasás igazolt: APP + integráció 4.1.0-alpha.4, tree 4f947f4eb9357a33f770969b3b51efed26036db5, slug és repo URL változatlan. Main 0392026262bbeb1b8a66e262521bc57ba2fbe93f 4.0.7 változatlan. Teszt APP + integráció frissíthető a meglévő csatornán, teszt DB+kulcs+options és integráció mentésével. Első indulás explicit legacy, ellenőrzés, majd R23 páros legacy/hybrid újramérés azonos tartós tényekkel; a régi téves A8 naplóbejegyzés megőrizhető. Az új NR_EVIDENCE logot is gyűjtsük. A tényleges HA telepítés, élő szemantikai javulás, fallback arány, sebesség és tokenhasználat nyitott; a nagy korpuszos coverage gate ismert FAIL, ezért nincs stabil kiadás. Következő: tulajdonosi R23 élő ellenőrzés, nem további előzetes refaktor.
