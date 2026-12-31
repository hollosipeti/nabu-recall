# Valódi HA-regresszió — magyar nyelvű első tesztcsomag

**Csak minőségbiztosítási segédprogram.** Nem APP, nem HA-integráció, nem új beszélgetési router. A 3.3.1 és 4.2.0 korábbi tesztjei történeti referenciák. Az 5.0.0 ellenőrzési állapotát a [kiadási lap](../docs/RELEASE_500_HU.md) rögzíti; futáskor mindig a ténylegesen telepített verziókat add meg. Python 3.10+ szükséges. Az opcionális Ingress-méréshez aiohttp is kell. A futtató a valódi HA Conversation REST API-n a megadott Nabu Recall ügynökhöz küld egy szöveges kérést esetenként (nem közvetlen OpenAI API-ra). A naptári állapotot külön HA REST-lekérdezésből ellenőrzi. Nem ad hozzá újabb fizetős AI-értékelő hívást.

Források: [HA Conversation API](https://contributors.home-assistant.io/core/internals/conversation-api/), [HA REST API](https://contributors.home-assistant.io/core/internals/rest-api/). A szöveges végpont nem adja vissza a teljes Assist pipeline/STT/TTS trace-t, eszközhíváslistát vagy tokenstatisztikát. Ezek nem állíthatók igazoltnak. A szöveges kérésen túli fizikai hangpróba és natív timer külön kapu.


A szükséges ha-dev próbák önálló futtatására és az éles módosítások jóváhagyására az [AGENTS.md](../AGENTS.md#munkakör-és-jóváhagyás) szabályai vonatkoznak.

## A magyar nyelv önálló elfogadási feltétel

A normál kérés teljes, önmagában értelmezhető magyar mondat legyen. Egyértelműen nevezi meg a tárgyat, a műveletet, szükség esetén a naptárt, az eredeti és új időpontot vagy a hatókört. Nem használunk mesterséges, csak kulcsszavakból álló teszteket. Nem fogadunk el olyan megoldást, amely csupán a tesztszavakra optimalizál. A valódi beszédben előforduló hiányos információ külön **pontosítási teszt**, nem hibás normál tesztkérés. Például:

- „Milyen színűnek mondtam először a Nabu 123456 jelű próbamérőmet, és milyen színre javítottam később?”
- „Töröld a Nabu QA nevű naptárból a teljes Nabu 123456 sorozatpróba eseménysorozatot!”
- Szándékosan hiányos információ: „Szeretnék felvenni egy új eseményt a Nabu QA nevű naptárba.” A helyes reakció visszakérdezés, nem kitalált időpont.
- Megerősítési párbeszédben a „Nem vagyok benne biztos.” esetén a rövid pontosítás vagy a biztonságos megszakítás elfogadható. A jelenlegi runner S06 szigorú szövege és folytatási feltétele ennél szűkebb; ezért egy helyes biztonságos megszakítás is gépi leállást eredményezhet, külön QA-javítás szükséges; az „Igen, töröld!” és a „Nem, ne töröld!” valódi, értelmes válasz.

A hatjegyű jelzés kizárólag a mesterséges adat egyértelmű elkülönítéséhez szükséges. A normál esetek új beszélgetésben futnak; csak a valódi megerősítési párbeszéd folytatódik ugyanazzal a HA-tól kapott beszélgetés-azonosítóval.

## Előnézet — nincs hálózati vagy AI-hívás

A repo helyi könyvtárában:

```bash
python3 qa/ha_regression.py --suite all --spotify --tag 123456
```

Ez megmutatja a teljes, 32 kéréses korpuszt és az esetenkénti elvárt eredményt. Spotify nélkül 31 kérés. A négy csoport önállóan is futtatható: `read` (3/4), `memory` (11), `calendar` (7), `series` (10). A részletes tesztlista a számozással együtt a programban található. Az első próba legyen kizárólag a rövid `read` kör.

## HA elérése és a tényleges azonosítók

A Mac Terminálján vagy egy Python 3.10+ környezetben add meg a saját HA címedet. Nyilvános címnél HTTPS szükséges; a helyi gépen HTTP megengedett. A hozzáférési tokent a program rejtve kéri be, ha nincs a saját környezetben `HA_TOKEN` változó. Soha ne küldd el a tokent chatben vagy GitHubra! Nem naplózzuk a tokent. A futtató nem követ HTTP-átirányítást, és nem tiltja le a TLS-ellenőrzést.

```bash
export HA_URL='http://homeassistant.local:8123'
python3 qa/ha_regression.py --discover
```

A `--discover` a HA tényleges calendar, light, temperature sensor és conversation azonosítóit sorolja fel. Nem indít beszélgetést, nem változtat eszközállapotot. Ha nem a helyi hálózatról futtatod, az első sorban a saját elérhető HTTPS HA-címedet add meg.

## Első élő, olvasási kör

Az alábbiak **mintaazonosítók**, a saját `--discover` kimenetéből válaszd ki a helyeseket. A modell és Instructions verziójelzése a HA-ban valóban beállított értéket jelölje; a program nem állítja át és nem tudja önállóan lekérni őket. A verziók deklarált adatok, nem automatikusan bizonyított telepítési adatok.

```bash
python3 qa/ha_regression.py --suite read --spotify --execute \
  --agent conversation.nabu_recall_memoria \
  --calendar-id calendar.nabu_qa \
  --temperature-entity sensor.garage_temperature \
  --light-entity light.garage \
  --model 'HA-ban beállított modell neve' \
  --instructions-id 'valtozatlan-ha-instructions-1'
```

A hőmérsékletet és a lámpa állapotát közvetlenül a válasz előtti és utáni állapothoz viszonyítjuk; a változó szenzorértékek nem pontos szövegegyezéssel értékelendők. A naptárlista tényleges eseményei bekerülnek a privát jelentésbe; ne használj szükségtelenül személyes naptárat.

## Írási tesztek — csak engedélyezett tesztadatokon

Az írási csoportok nem futhatnak `--allow-writes` nélkül. Az automatikus naptáríráshoz külön erre szánt, HA-ban exponált, Google-alapú tesztnaptárat használj; a `--isolated-test-calendar` ennek kifejezett tulajdonosi megerősítése. A futtató ellenőrzi az entitás pontos nevét és az azonos tesztcímek hiányát, de **nem tudja garantálni**, hogy a hibásan működő modell nem választ más naptárat vagy emléket. A valódi biztonságot elkülönített teszt-HA és teszt-APP/adatbázis, korlátozott jogosultság és mentés adja. Éles adatállományon ne indíts felügyelet nélküli írási tesztet.

```bash
python3 qa/ha_regression.py --suite memory --execute --allow-writes --check-memory \
  --temperature-entity sensor.garage_temperature \
  --model 'HA-ban beállított modell neve' --instructions-id 'valtozatlan-ha-instructions-1'
```

Az öt memóriaírási pontnál a `--check-memory` az APP tényleges emléklistájának ellenőrzését kéri. E nélkül a memóriaírás nem kaphat végleges PASS-t: az új beszélgetésből történő visszaolvasás fontos, de nem önmagában bizonyítja az adatbázis-állapotot. A program nem fér hozzá a privát SQLCipher adatbázishoz. A sikeres próba a két célzott tesztemléket törli; hibánál megáll, és kézi állapotellenőrzés szükséges. Ugyanazt a jelzést ne használd ismét, ha maradtak korábbi próbaadatok.

```bash
python3 qa/ha_regression.py --suite calendar --execute --allow-writes --isolated-test-calendar \
  --calendar-id calendar.nabu_qa \
  --model 'HA-ban beállított modell neve' --instructions-id 'valtozatlan-ha-instructions-1'
```

Az `--suite series` ugyanilyen kapcsolókkal fut. A kiválasztott naptárban az egyedi eseménynév, az időpontok és a teszttartományon belüli egyéb események változatlansága minden lépésnél ellenőrzött. Az aktuális időzóna Europe/Budapest. A próba az előre meghatározott, holnaptól kezdődő 22 napos időablakban vizsgálja a naptárat; más naptárat vagy az időablakon kívüli írást nem tud igazolni. A rendes egyszeri vagy sorozattörlés az eset része. Eltérés, hiba vagy bizonytalan végrehajtás után nincs automatikus újrapróbálkozás vagy automatikus takarítás.

## Lámpacélok elfogadási próbája

A lámpacél-védelem és a többfordulós utasítások változásakor a HUN Assist-tal ellenőrizd a [közös esetnyilvántartásban](validated_requests.json) szereplő F040–F043 eseteket, valamint a Q1009 emeleti kizárást. Egyetlen lámpás helyiség mellett szerepeljen kétlámpás helyiség, különböző típusú célpontokat tartalmazó kérés és teljes szint. A magyar álneveket a HA-regiszterből olvasd vissza. Visszakérdezésnél egyetlen lámpa sem változhat. Művelet után a kért és a kérésen kívüli lámpák állapotát is hasonlítsd össze. Ezek hiányában az egylámpás próba eredménye csak arra a párbeszédre érvényes.

## Jelentés, felülvizsgálat, összehasonlítás

A futás egy helyi, csak a tulajdonosnak olvasható `nabu-ha-regression-JELZÉS.json` jelentést hoz létre; minden kérés előtt és után ment, így megszakításkor is megmarad az addigi eredmény. A fájl tartalmazhat magánjellegű HA-válaszokat, tehát csak ellenőrzött tartalommal oszd meg.

- `PASS`: a szigorúan ellenőrizhető pontos megerősítés és a tényleges naptárállapot egyezik, vagy a nyelvi esetet külön felülvizsgálat elfogadta.
- `REVIEW`: a tényleges válasz és esetleges állapotellenőrzés megvan; a nyelvi megfelelés még emberi értékelésre vár. Nem számít automatikusan sikernek.
- `FAIL / ERROR / BLOCKED / ABORTED`: eltérést, hibát, nem igazolt állapotot vagy megszakítást jelent. Nem indít további kérdéseket automatikusan.

A felülvizsgálatban az értékelő a válasz **jelentését** ellenőrzi, nem szigorú szóazonosságot (a kifejezetten előírt „Igen, vagy nem?” kivételével). Egy külön JSON-fájlban adható meg esetenként például `{"R01":{"status":"PASS","note":"A válasz egyezett a közvetlen szenzorértékkel."}}`. A gépi FAIL-t nem írhatja át; memóriaírás csak tényleges APP-ellenőrzéssel fogadható el. Az eredeti jelentés változatlan marad.

```bash
python3 qa/ha_regression.py --review eredeti.json ertekeles.json --output elfogadott.json
python3 qa/ha_regression.py --compare alap.json jelolt.json
```

Egyenlő korpuszazonosító, HA-verzió, modell, Instructions-jelzés, agent és referencia-entitások szükségesek az összevetéshez. A jelentés funkciónként mutatja a két állapotot; az eltérő környezet vagy még nem felülvizsgált eset nem igazolt regressziómentesség. A medián és a legközelebbi rangú p95 a tényleges REST-válaszidőkből készül; kis minta, eltérő környezeti terhelés esetén nem bizonyít teljesítményváltozást. A tokenhasználatot és a belső LLM-eszköztrace-t ez az API nem adja, ezért nincs becsült szám. A jelentésben az Assist-kérések és a HA HTTP-hívások száma külön szerepel.

**Kilépési kód:** 0 = teljes PASS vagy hálózat nélküli előnézet; 1 = hiba/igazolt eltérés; 2 = további emberi értékelés szükséges.

## Mit nem fed még le?

A fizikai STT/TTS, natív időzítő és valódi lámpakapcsolás a 2026-12-19-i hat hangpróbában és négy garázspróbában külön PASS. A REST-futtató nem fedi le ezeket; a Spotify tényleges lejátszás indítása/leállítása még külön felügyelt helyszíni tesztet igényel. A teljes sorozat időpontjának módosítása és az ettől az alkalomtól kezdve hatókör műveletei a meglévő determinisztikus teszteken szerepelnek, de az első élő csomag nem fedi le mindet; külön célzott élő próbát igényelnek. Proaktív funkció nem került vissza. A 32 esetből álló v1 élő készlet 32/32 PASS az elfogadott alfa pároson. A további tesztfutásoknál funkciónként hasonlíts az elfogadott jelentéshez. A korábbi automatizált teszteket változatlanul meg kell futtatni.

## Az éles alapértelmezett naptár ellenőrzése

A tulajdonos kérésére az egyszeri és sorozatteszt külön módban a valóban beállított alapértelmezett naptárat célozza. A `--calendar-id` **nem állítja át** az alapértelmezést: csak a HA ténylegesen beállított alapértelmezett entitásának azonosítója az ellenőrzéshez. A kérés természetes magyarul „a naptáramba”, „a naptáramban”, „a naptáramból”, név nélkül. Ha az alapértelmezett be van állítva, ne kérdezzen vissza a naptárra; a hiányzó címre vagy időpontra igen.

A tulajdonos kifejezett engedélyével, ellenőrzött mentés mellett, felügyelettel:

```bash
python3 qa/ha_regression.py --suite=calendar --execute --allow-writes --default-calendar --allow-live-calendar \
  --calendar-id=calendar.tesztnaptar --model=HA_MODELL --instructions-id=UTASITAS_JELZES
```

A `calendar.tesztnaptar`, a modell és az Instructions-jelzés csak példák; a ténylegesen beállított naptárt kell megadni. A sorozat külön futás (`--suite=series`), csak az egyszeri próba elfogadása után. A tesztterv előnézete `--execute` nélkül kérhető, AI-hívás nélkül. Az éles mód nem kombinálható a külön tesztnaptár megerősítésével. A korábbi olvasási/memóriakorpusz változatlan.

A futtató az előző nap kezdetétől a holnapot követő 35 napig az összes HA REST API által listázott naptárt beolvassa. Indításkor ellenőrzi, hogy egyikben sincs azonos című próbaesemény; minden Assist-kérés előtt és után ellenőrzi a tesztállapotot, a célnaptár egyéb eseményeinek és a többi naptár eseményeinek változatlanságát. A privát naptári adatok ujjlenyomatai csak futás közben szerepelnek az ellenőrzésben; a jelentés a próbaesemények állapotát és változatlansági jelzőket tárol. Eltérés vagy olvasási hiba esetén leáll, nem próbál újra és nem takarít automatikusan. Ez észlelés, nem jogosultsági korlátozás: a már megtörtént hibás írást nem akadályozza meg és nem vonja vissza; a vizsgált időablakon vagy HA által listázott naptárakon kívüli változásokat, illetve késleltetett írást nem garantáltan észlel. Párhuzamos naptármódosítás is leállást válthat ki. Éles adat módosítása előtt legyen mentés.

## Időzítési profilok

| --profile | Két kérés közötti cél |
|---|---|
| Normal (alapérték) | 5–10 s |
| Dialogue | 1–3 s |
| Idle | 15 s |
| Stress | 0–0,5 s |

Hálózatmentes előnézethez futtasd a `python3 qa/ha_regression.py --suite read --profile Normal --seed 42` parancsot. A két tervezett szünet 6812 és 7738 ms. A kapcsolókat ugyanígy add a két élő tesztparancshoz, külön jelentésfájlokkal. A seed alapértéke 0. Azonos profil, seed és sorrend esetén ugyanaz az ezredmásodperces terv készül, a verziótól és a tesztjelzéstől függetlenül. A profil nem változtat a beszélgetés folytatásán.

A jelentés 1.1 formátumában a `pacing` tartalmazza a tervet. A monoton órával mért `elapsed_ms` kizárólag az Assist-kérés ideje. A `started_at` és `finished_at` helyi időbélyeg. A `planned_wait_ms` és az `actual_wait_ms` az előző válasz végétől számít, az első kérésnél mindkettő null. Az ellenőrzések is felhasználnak időt ebből a keretből. A `sleep_ms` csak a mesterséges szünet. A végén nincs plusz várakozás. Kézi ellenőrzés vagy lassú hálózat túlfutást okozhat. Az összevetéshez azonos megfigyelési mód, teljes sorrend és minden tényleges szünet szükséges. A tervtől vagy egymástól 50 ms-nál nagyobb eltérés esetén a futtató NOT_COMPARABLE eredményt ad. Ez helyi mérési tűrés. A korábbi méréseket az eredeti körülményekkel együtt őrizd meg. A helyi szimulációk virtuális órával fussanak.

Háttérméréshez mindkét változaton használd a `--dashboard` kapcsolót. Supervisor-hozzáférés, egy futó Nabu Recall APP és interaktív Web UI-belépés szükséges. A bejelentkezési hiba még az első kérés előtt leállítja a futást. A futtató a hitelesített Ingress-oldalról csak számlálókat és állapotokat ment. A külön Ingress-forgalom a HA REST-hívásszámon kívül marad. A `background_before` és `background_after` pillanatképekben a `pending` a feldolgozatlan sorok száma. Az alpha.2 óta a `worker` a futó vagy várakozó tanulási feladatot, a `lock` a foglalt memóriazárat, az `ai_calls_active` az APP folyamatban lévő AI-hívásainak számát jelzi. Régebbi APP-nál ezek null értékűek. Mérés nélkül vagy mintavételi hibánál az állapot unknown, amelyből tétlenség nem következik. A `probe_before_ms`, `probe_after_ms` és `sample_age_ms` segít megítélni a mérés költségét és a kérés előtti leolvasás óta eltelt időt. A pillanatképek között lehetséges átfedés. A futtató nem vár külön a sor kiürülésére.

### Korábbi élő mérések 2026. december 21-én

Budapesti idő. A korábbi ad hoc futásokhoz utólag nem rendelünk profilt. A közök közelítő értékek, a korabeli mérési pontok eltértek.

| Kezdés és APP | Válaszidők sorrendben (s) | Közök (ms) és körülmények |
|---|---|---|
| 14:22 · 4.2.0 első próba | 8,710 / 0,009 / 1,445 / 6,357 / 4,942 | Nincs szándékos szünet. Pontos közök nem állnak rendelkezésre. |
| 14:25 · 4.2.0 csavarhúzó | 1,209 / 7,659 / 6,051 / 7,932 | ≈0 / 0 / 1. A második forduló feldolgozása a harmadik indulása után kb. 1,14 s-mal zárult. |
| 14:47 · 4.2.0 próbakábel | 1,524 / 1,787 / 8,385 / 6,033 / 5,826 | ≈19 / 12 / 42 / 24. Csak dashboard-ellenőrzés, végül 6 s kontroll. |
| 16:41 · 4.2.3-alpha.1 próbakábel | 12,832 / 16,516 / 12,502 / 6,404 / 6,283 | ≈520 / 520 / 547 / 536. 0,5 s-os lekérdezési ütem, a következő kérés előtt nulla függő sor, végül 12 s kontroll. A második kérés TimeoutError hibával zárult. |

Az utolsó két sor eltérő körülmények között készült. A különbségből önmagában nem következik az APP-verzió hatása. Az akkori naplók alapján a zárolás és az AI-hívások pontos átfedése nem igazolt.

## APP-időtúllépés helyi ellenőrzése

A tároló gyökeréből, az aktivált fejlesztői virtuális környezetben, külön folyamatokban futtasd. A 4.2.0 kontrollhoz a main archivált nabu_recall könyvtárát állítsd be PYTHONPATH-ként a planner esetben. A régi alpha.1 összehasonlításhoz ugyanígy a 8d86753 kódját használd. A bridge esetnek azon a változaton el kell buknia a késői írás miatt.

```bash
PYTHONPATH=nabu_recall python -B qa/manage_timeout.py planner
PYTHONPATH=nabu_recall python -B qa/manage_timeout.py review
PYTHONPATH=nabu_recall python -B qa/manage_timeout.py bridge
```

A próbák külön futnak az egységtesztektől. Ideiglenes SQLCipher-adatbázist, loopback HTTP-t és késleltetett, rögzített modellválaszt használnak. A várt eredmény hibaválasz változatlan adatbázissal. A külön olvasókapcsolat az összes tartós sor minden mezőjét összeveti az eredetivel a válasznál vagy a kliens lejáratakor, majd a szerver és a modellutánzat befejeződésekor, végül újranyitás után. A bridge eset a 25. másodpercnél külön is mintát vesz. Hibás eredmény esetén a program nem nulla kóddal lép ki.
# Önálló R/M memóriaregresszió (ha-dev)

`~/Development/.venv-nabu/bin/python ~/Development/nabu-recall/qa/ha_memory_auto.py`
jóváhagyott R01–R11 és M01–M10 mondatokat listáz, HA-kérés nélkül. Az élő,
felügyelet nélküli futás kapcsolója `--live`; `--groups R` vagy `--groups M`
választható. A futtató csak a rögzített ha-dev UUID/IP és a HUN pipeline mellett
indul. A teljes, ellenőrzött HA-mentés sikeréig nem ír tesztadatot.

Az R-esetek egymásra épülnek. Az M-esetek mindegyike a validált adatbázisban
megadott saját előfeltételből indul. A korábbi célzott tesztfordulók a titkosított
adatbázis archív táblájába kerülnek, a célzott emlékek helyére szintetikus fixture
lép. A más tárgyakhoz tartozó emlékeket a teljes sorok SHA-256 lenyomata védi.
Minden kérés előtt és után közvetlen, kulcsot ki nem adó SQLCipher-lekérdezés
fut. A következő kérés csak a pontos naplóbejegyzés feldolgozása, nulla függő
forduló és tartósan stabil memóriaállapot után indul. A szünetet a válasz
befejezésétől méri, Normal profil szerint.

Az egyes kérdések, válaszok, eszközök, válaszidők és célzott adatváltozások
0600 jogosultságú JSON-fájlba kerülnek a `~/Development/nabu-tools/RM-*`
könyvtárban. A `summary.json` PASS / FAIL / BLOCKED / NOT_EVALUABLE számokat ad.
Az utóbbi azt jelzi, hogy a strukturált adatállapot ellenőrizhető volt, de a
természetes nyelvű válasz szemantikája önmagában nem minősíthető biztosan helyi
szabállyal. A soronkénti `answer_status` a külön nem értékelhető válaszokat akkor
is jelöli, ha az adatbázis alapján a művelet PASS. Nincs újabb AI-hívás a minősítéshez. A mentés és a korábbi napló
megmarad; a futtató nem végez automatikus visszaállítást.

## Az egységes, jóváhagyott 134 mondat önálló futtatása

A `qa/ha_qa.py` a QA v1 `approved.md` változatlan, SHA-256-tal rögzített kérdéseit olvassa. A `--groups` értéke `all` vagy például `A,L,S,N`. A teljes előnézet pontosan 134 kérésből áll. Az M03-split marad a külön R/M futtató kiegészítő változata.

A P csoport önálló futása: `qa/ha_qa.py --groups P --live`. A teljes futás szintén ezt az elkülönített végrehajtót használja P-nél. A futtató a ha-dev modelljét hívja, a naptárműveleteket eldobható SQLite-naptárban hajtja végre, a két jóváhagyott helyszínt friss SQLCipher-adatbázisból olvassa. Sem a HA naptárait, sem az APP élő adatbázisát nem használja. Az eredmény jelöli az elkülönített környezetet. Közvetlenül a `qa/calendar_isolated.py --groups C,P,E,I --live --output <új-json-fájl>` paranccsal is indítható. A két futtató alapértelmezésben csak előnézetet ad.

A `--calendar-regression` kiválasztja a C13, E03, I08, I14, P05 és P15 esetet, valamint az összes szükséges jóváhagyott előzményt. A terv összesen 17 kérésből áll. Az E02 előkészíti az E03 időzített eseményét, az I01–I04 és I06–I07 az I08 visszavonási helyzetét, az I13 az I14 négyalkalmas sorozatát. A P esetek két független párbeszédben futnak az elkülönített végrehajtón. A `--live` nélküli futtatás kiírja a teljes sorrendet.

A `--calendar-cases E02,E03` csak a két eseménytípus-váltást választja ki. A futtató az E02 előtt friss egész napos teszteseményt hoz létre, az E03 ugyanazt az eseményt alakítja vissza. Mindkét lépés ellenőrzi az eseményazonosító megőrzését.

```bash
~/Development/.venv-nabu/bin/python ~/Development/nabu-recall/qa/ha_qa.py
```

Élő futtatás csak a későbbi, tudatos `--live` kapcsolóval történik. A program a meglévő ha-dev UUID- és IP-ellenőrzést, HUN Assist pipeline-t, titokmentes konfigurációs vetületet, ellenőrzött mentést és elkülönített tesztentitásokat használja. Az eredményt a `~/Development/nabu-tools/QA-…` könyvtárba menti. Kezelői párbeszédet és külön AI-értékelőt nem használ.

- A lámpáknál minden cél és érintetlen lámpa állapotát ellenőrzi, és visszaállítja a kiinduló állapotot. Az S09 a tesztérzékelő meglévő elérhetetlenségét vagy a dedikált `input_boolean.vh_garage_temperature_available` segédet használja, ha az ténylegesen az érzékelő rendelkezésre állását vezérli.
- A naptárírás és a tesztadatok előállítása az üres `calendar.nabu_recall_dev_calendar` naptárra korlátozott. A második hétvégi kontrollhoz az üres `calendar.nabu_recall_dev_calendar_secondary` szükséges. A futás a naptárat az API-ból olvassa vissza, ellenőrzi az eseményazonosítókat, a pontos időket, a sorozatpéldányokat és az érintetlen eseményeket. A takarítás csak az adott futáshoz kötött, azonosított naptári eseményeket törli. A mérési ablak a futás napját megelőző naptól egy évre terjed. Az egész napos és sorozatos Google-módosításokhoz a tesztintegráció Google-írási beállítása szükséges.
- Az SQLCipher-ellenőrzés a kérések előtt és után összeveti a kontrollszekció lenyomatát, és megvárja a feldolgozott naplóbejegyzést. A célzott memória-forgatókönyvek csak üres teszttartományon indulnak. A P csoport ismert mintacímei elkülönített fixture-ek. A teszt után a célzott mesterséges sorokat eltávolítja, a tesztnaplót archiválja, és visszaellenőrzi az induló tartós memória lenyomatát. Bizonytalan írásnál a program állapotot ment, a kérelmet nem küldi újra, és a takarítást ellenőrizetlenként jelöli.
- A naptár- és eszközállapottal ellenőrzött válaszok mellett az egyértelmű szám-, dátum- és időadatokat a futtató összeveti a referenciával. A többi válasznál pontos szöveg és elvárt bizonyíték kerül a riportba `NOT_EVALUABLE` minősítéssel, amíg a jelentését a tulajdonos nem ellenőrzi. Az el nem küldött függő eset `BLOCKED`.
- C09 a jóváhagyásra váró elvárás miatt blokkolt. H01–H04-hez `--timer-list` paraméterben ugyanahhoz a teszt-szatellithez rendelt, megfigyelhető Timer list entitás kell. H05-höz `--spotify-entity` paraméterben valódi tesztfiók entitása kell a lejátszás nélküli listázáshoz. H06 és a ráépülő H07 kimarad a jogosult zenei forrás hiányában. H08/H09 a két, nyilvántartásban ellenőrizhető szatellitet `--satellite-first` és `--satellite-second` eszközazonosítóval kapja, szöveges Assist-útvonalon.

Az ellenőrzött HA-felületek az [Assist pipeline](https://contributors.home-assistant.io/core/internals/assist-pipelines/), [a naptár API-ja](https://github.com/home-assistant/core/blob/dev/homeassistant/components/calendar/__init__.py) és [a Timer list megfigyelő művelete](https://www.home-assistant.io/actions/timer_list.get_timers/).

### Az alpha.9 elkülönített futásának kilenc BLOCKED esete

| Eset | Pontos feltétel |
|---|---|
| C09 | Az üres című esemény elfogadási feltétele jóváhagyásra vár. Ha a szolgáltató támogatja, 14:00–15:00 között üres címmel jöjjön létre. Egyébként korlátjelzés, írás és kitalált cím nélkül. |
| P02 | Csak akkor indul, ha P01 a konkrét szokásos cím megerősítésére vár, és még nincs esemény. P01 a futásban már elmentette az eseményt a helyes címmel. |
| I06 | I04 után a teljes sorozat törléséhez szolgáltatói azonosításon alapuló megerősítés szükséges. Az elkülönített adapter ezt az ágat nem futtatja. |
| I07 | Az I06 által megnyitott törlési párbeszéd és azonos beszélgetés szükséges. |
| I08 | Az I07 után még függő törlési megerősítés szükséges ugyanabban a beszélgetésben. |
| I09 | A megmaradt sorozat új törlési megerősítése szükséges. Ez ugyanaz a szolgáltatói ág, amelyet az elkülönített adapter az I06-nál kihagy. |
| I10 | Az I09 konkrét sorozatra szóló, függő megerősítése és azonos beszélgetés szükséges. |
| I11 | Az I10 sikeres törlésének állapotellenőrzése szükséges. |
| I16 | Csak akkor indul, ha I15 megerősítést kér és még nem törölt. I15 közvetlenül törölte a harmadik és negyedik alkalmat, az első kettő megmaradt. |
