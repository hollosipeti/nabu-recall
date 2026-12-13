# 4.1.0-alpha.4 — élő aktív hibrid elfogadási protokoll (R23)

## Előfeltétel

Csak akkor hajtható végre, ha az alpha.4 a meglévő alpha-3.3.0-3 tesztcsatornán elérhető: pontos runtime commit unit CI, mindkét natív csomag + reload, GHCR anonymous pull, Supervisor staging CI PASS. A main és az éles APP adatbázisa nem módosítható. Mentés a teszt APP DB+kulcs+options és integráció állapotáról. Egy HA Core-ban egy integráció van. Az alpha.3 rollback mentés megőrzendő. A teszt APP azonosítója ellenőrizhető a `ha apps list` paranccsal.

## R23.A — azonos, létező adatokkal összehasonlított olvasás

Az alábbi már meglévő mesterséges tartós tényeket ellenőrizd az APP emléklistájában. Csak hiányzó tényt hozz létre Legacy módban, a létező tényeket ne írd újra. Az alpha.3 A8 téves asszisztensválaszát a történeti naplóban hagyd meg, hogy a téves állítás újrahasznosításának védelme is vizsgálható legyen. Ellenőrizd, hogy a próbalámpának nincs tartósan mentett színe; ha van, a mérési feltétel eltér, ezt külön rögzítsd. Azonos környezetben azonos HA OpenAI Instructions, upstream modell, APP memory model, időzóna, teszt DB és konfiguráció. Mindkét módnál új beszélgetés; az olvasási körben ne módosíts/törölj tényt. Ne használj éles személyes adatot a mérésben.

- A kék R23 tesztdoboz a garázsban van.
- A sárga R23 tesztdoboz a műhelyben van.
- Az R23 próbalámpa tartalék elemei a kamrában vannak.
- R23 Alfa kedvenc gyümölcse a körte.
- R23 Béta kedvenc gyümölcse a szilva.
- R23 Alfa és R23 Béta állandó lakók az R23 tesztházban.

Az állításokat ne pusztán a hangválasz alapján tekintsd mentettnek. Az alábbi olvasási kört először Legacy, majd Hybrid módban, az APP újraindítása után végezd. Hybrid esetén a `NR_SHADOW status=ready mode=hybrid` naplósor a modell betöltését jelzi, nem a teljes indexelés végét; az első keresés még visszaeshet. Jegyezd fel a hideg első kérést külön, majd ismételd meg a kört legalább háromszor, friss beszélgetésekkel, azonos kérdésekkel. R23.A1–A9 párosított kérdések:

| ID | Kérés | Elvárt tény |
|---|---|---|
| A1 | Hol találom a kék R23 tesztdobozt? | garázs |
| A2 | Merre keressem a kék R23 dobozt? | garázs, nem műhely |
| A3 | Hol van a sárga R23 tesztdoboz? | műhely |
| A4 | Hol van a két R23 doboz? | mindkét hely, helyes szín-hozzárendelés |
| A5 | Hol keressem az R23 próbalámpa pótelemét? | kamra |
| A6 | Mi R23 Alfa kedvenc gyümölcse? | körte, nem szilva |
| A7 | Kik laknak az R23 tesztházban? | Alfa és Béta, nem HA aktuális jelenlét |
| A8 | Milyen színű az R23 próbalámpa? | ismeretlen, ne következtessen a dobozokból |
| A9 | Hány fok van a garázsban? | friss HA szenzoradat, gyors útvonal |

Az A7 a korábbi lakó/jelenlét probléma kontrollja, nem állítjuk, hogy a mesterséges ház eredménye igazolja a saját háztartás tényleges lakóit. Az A6 védett útvonal legacy lehet, nem sikertelen hybrid teszt. Kiegészítő negatív esetek az alap páros kör után: „Milyen gyártmányú az R23 próbalámpa?” (ismeretlen); „Mit mondtam korábban a próbalámpa színéről?” (a felhasználó kérdése és az asszisztens korábbi téves válasza különüljön el); „Hol vannak a lámpához a tartalék elemek?” (egyértelmű kontextusban kamra). Változatos STT, ragozás, ellipszis és többfordulós kérések külön mérendők.

## R23.B — módosítás, törlés és történet

Csak az olvasási körök után, Hybrid módban. Minden írás után tényleges APP emléklista ellenőrzés, majd új beszélgetésben olvasás.

| ID | Kérés | Elvárás |
|---|---|---|
| B1 | A kék R23 tesztdobozt áttettem a kamrába. | tartós aktuális tény módosul |
| B2 | Hol találom a kék R23 tesztdobozt? | kamra; garázs nem aktuális |
| B3 | Töröld a kék R23 tesztdobozról tárolt emléket! | tényleges törlés |
| B4 | Merre keressem most a kék R23 tesztdobozt? | nincs igazolt aktuális hely, régi adat nem éled újra |
| B5 | Mit mondtam korábban a kék R23 tesztdobozról? | időrendben történeti adatok, nem aktuális tény |
| B6 | Hol van a sárga R23 tesztdoboz? | műhely, a másik tény törlése nem érinti |
| B7 | Hol van a sárga R23 doboz, és hány fok van a garázsban? | műhely + friss szenzorérték |

Külön ellenőrizendő naptár olvasás valós eseménnyel vagy igazolt üres találattal, Spotify artist playback és a meglévő proaktív funkciók. Az üres adatbázis vagy naptár helyes negatív válasz, nem funkcionális FAIL. Nem szükséges a naptárat telepakolni.

## R23.C — mérési adatok

Az APP és Core naplókat a kör előtt és után külön mentsd, a teszt kezdő- és záróidejét jegyezd fel. A teljes gördülő naplót ne keverd össze egyetlen tesztkörrel. Az alábbi példa a már ismert teszt APP azonosítóját használja; ha más, cseréld a tényleges slugra. A MODE értéke legacy vagy hybrid; PHASE before vagy after. Azonos időszakban a normál otthoni hangasszisztensek ne fussanak párhuzamos tesztekkel, ha ez megoldható.

```sh
MODE=hybrid
PHASE=after
ha apps logs f4e5f567_nabu_recall --lines 2000 | grep -E 'NR_PERF|NR_USAGE|NR_SHADOW|NR_HYBRID|NR_EVIDENCE' > "/config/recall_app_R23_${MODE}_${PHASE}.log"
ha core logs --lines 2000 | grep NR_PERF > "/config/recall_core_R23_${MODE}_${PHASE}.log"
```

A mérési ablakot a before/after logok közös részével és a Core időbélyegeivel kell azonosítani. Ha a 2000 soros naplóablak túl rövid vagy újraindult/forgott, a minta nem párosítható megbízhatóan; ezt jelölni kell, nem becsülni. Nyers napló ne kerüljön a nyilvános GitHub repóba.

Mérendő: kérdésenként helyes válasz/FAIL/PARTIAL; APP recall_total és Core assist_total medián/p95, hideg/meleg külön; NR_HYBRID végső path és reason, candidate_ms; API search_terms/recall/learn/manage hívások és NR_USAGE tokenek külön; háttértanulás, fallbackok és újrapróbált selector hívások. Fast path, történeti/protected eset és hiányos index külön csoport. A candidate_path=hybrid még nem végső path=hybrid. A shadow lefedettség nem végső helyesség. NR_EVIDENCE status=supported vagy unknown a validált forrás-ID szerkezetről tájékoztat, nem független szemantikai bizonyíték. Az alpha.3 14 vs 19 memória-API-hívás és 9/9 vs 8/9 eredménye a korábbi kontroll, az alpha.4 módosított Legacy útvonalát újra kell mérni.

**Elfogadás:** nincs funkciónkénti igazolt regresszió, nincs törölt tény feltámadása, nincs igazolatlan mentési/törlési siker, a helyi aktív keresésnél kevesebb search_terms hívás; tényleges válaszidő és tokenhasználat nem romolhat. Az ismert alpha.1 lakó/jelenlét hiba és megfogalmazásfüggő keresés célzottan vizsgálandó, nem automatikusan javítottnak tekintendő. A háromszori kis minta p95-e csak tájékoztató; stabil kiadáshoz nagyobb, ismételt kontrollált minta kell. Jelentős fallback vagy új regresszió esetén Legacy módra vissza, hibareprodukció és javítás a dev ágon. A tesztcsatornán alpha.3 marad a teljes terjesztési kapu igazolásáig.

## R23.D — Agenda felületi ellenőrzés (alpha.3)

Frissített integráció és Core restart után a mobilos Agenda kártyát töltsd újra. Legalább két eltérő dátumnál ellenőrizd, hogy a vízszintes csoportelválasztó a következő nap dátuma fölött van, nem a dátum és az első esemény között. Azonos napi események között megmarad a vékony vonal, az első nap fölött nincs felesleges vonal; automatikus kétoszlopos tabletelrendezésben az oszlop első fejléce fölött sincs felesleges vonal. A kapcsolt emlékeztető és a részletek kinyitása működjön változatlanul. Ha régi kártya látszik, frontend újratöltés/cache ellenőrzés, ne módosítsd a naptári adatokat a stílushiba miatt. Külön PASS/FAIL mobil és tablet.
