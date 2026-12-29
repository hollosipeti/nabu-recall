# Nabu Recall – kötelező fejlesztői szabályok

## Munkakör és jóváhagyás

- **A tulajdonosnak a ChatGPT és a Codex fejlesztői idő-, token- és keretköltsége jelent problémát. A HA OpenAI API-fogyasztása külön tétel.** Az utóbbit emiatt ne korlátozd, és a szükséges DEV-próbákat végezd el.
- Csak az aktuális feladathoz szükséges fájlrészleteket olvasd. Kerüld a teljes repo-, konfiguráció- és naplóolvasást, a párhuzamos ügynököket, az indokolatlan refaktort és az ismétlődő tesztköröket. Érintett reprodukcióval kezdj, igazolt kockázat vagy kiadási kapu szerint bővíts. A determinisztikus teszteket lehetőleg szkripttel vagy CI-ben futtasd, és az összegzést, illetve a releváns hibákat olvasd. Dokumentációs feladatnál a szöveget, a linkeket és a diffet ellenőrizd.
- Ha-dev rendszeren önállóan végezd a szükséges élő AI-próbákat, telepítéseket, hibajavításokat és célzott regressziót. A feladat hatókörén túli, tartósan költséges vizsgálatot egyeztesd. Éles módosításhoz és stabil közzétételhez tulajdonosi jóváhagyás kell.
- A védett, elfogadott `main` legyen a fejlesztési alap. Dolgozz külön ágon, elkülönített DEV-példányon. Új funkcióhoz a főág élő elfogadása és tulajdonosi jóváhagyás kell. Funkcionális változáskor hangold össze az érintett komponensek verzióját, changelogját, telepítőjét és verziótesztjét. Őrizd meg a visszaállítási alapot és a recovery csatornát. A lezárt tesztágakat töröld, a fejlesztési kudarcokat a HISTORY.md-ben rögzítsd.

## QA és kiadás

- A [validált kérések](qa/VALIDATED_REQUESTS_HU.md) szerint a tulajdonos által jelentett hibát javítás előtt rögzítsd az eredeti kéréssel és az előfeltételekkel. Őrizd meg a régi megfigyeléseket és teszteket. Csak a tulajdonos jóváhagyásával bővítsd az elfogadott alap kérdéssort.
- A [minőségi kapu](docs/QUALITY_GATE_HU.md) kötelező. Reprodukció és gyökérok után javíts, a tesztet ne gyengítsd. Stabil kiadáshoz sikeres CI és teljes determinisztikus regresszió kell, ismert kritikus hiba és igazolt funkcionális vagy teljesítményromlás nélkül. Hasonlítsd össze funkciónként az azonos feltételű eredményeket. Jegyezd fel a commitot, a CI-t, a bizonyíték típusát és a nyitott eseteket. PASS csak lefutott, ellenőrzött próbához adható.
- A természetes magyar többfordulós működés külön kapu. Bizonytalan célra kérdezz vissza. A tömör magyar hangválasz igazolt műveletet igazolhat vissza. Egyes számú lámpakérés nem engedélyez teljes helyiségkapcsolást.

## Futásidejű határok és adatvédelem

- Az eredeti HA OpenAI Conversation kapja először a teljes, változatlan kérést és aktív kontextust. Ő választ eszközt. Tilos az előzetes szándékosztályozás, szövegszűrés, darabolás, külön osztályozó AI és a háttértanulással történő útválasztás. A Python a kiválasztott eszközt ellenőrzi és hajtja végre. Az architektúra, a memóriaolvasás és az utasítások határai kötelezők. [Architektúra](docs/ARCHITECTURE_5_HU.md) · [AI-utasítások](NABU_RECALL_PROMPT.md)
- Háztartásspecifikus személyt, helyiséget vagy entitást kizárólag tesztadatban használj. A tényleges célhoz konfigurációt, jogosultsággal szűrt HA-adatot és a kérés kontextusát használd.
- Titok, teljes konfiguráció és nyers éles napló nem kerülhet a repóba, eszközkimenetbe, jelentésbe, naplóba vagy kivételbe. Csak engedélyezett mezőket olvass és közölj. A tesztadat legyen mesterséges vagy megfelelően anonimizált. A mentés és a hibakimenet szabályait is tartsd be. [Mentés és kimenetvédelem](docs/SAFE_CLEANUP_HU.md)
- Őrizd meg a telepítési azonosságot, az adatbázist, a kulcsot és a beállításokat. Hiányzó vagy hibás kulcsnál tilos az újrainicializálás. Kiadáskor kötelező a monoton verzió és a tényleges előző stabil APP-kóddal készített SQLCipher-adatok ellenőrzése az új konténerben. Éles frissítéshez ellenőrzött APP- és Core-mentés kell. [Adatmegőrzés és visszaállítás](docs/SAFE_CLEANUP_HU.md)

## Hivatkozások feladat szerint

- Verziók, csatornák, elfogadás és nyitott tételek: [STATUS_HU.md](docs/STATUS_HU.md).
- Forrástérkép: [architektúra](docs/ARCHITECTURE_5_HU.md#forrástérkép). Élő mérés és időzítés: [HA-regresszió](qa/HA_REGRESSION_HU.md).
- Korábbi kiadások és fejlesztési kudarcok: [HISTORY.md](HISTORY.md). Csak a feladathoz releváns részt olvasd.
