# DEV Assist A/B · visszaesések és pontosítások

## Előre rögzített mérési terv

A kapu az 5.2.9 referenciaúttal szemben változatlan pontosság esetszinten, alacsonyabb medián és legalább azonos P95. A [korábbi pontozást](ASSIST_AB_PONTOZAS_529_HU.md) használjuk. Az eredeti esetek mellé a kérdés végére kerülő keresőige, az ékezetek hiánya, explicit jelen és múlt, másik tárgyat bevezető kétfordulós kérdés, valamint több lehetséges tulajdonosú eltérő tárgy kerül. A helyes memóriaérték mindegyik változatban a korábban rögzített érték marad. Témabevezetésnél célzott visszakérdezést várunk konkrét tény előzetes közlése nélkül. Több tulajdonosnál csak a tárgyra vagy tulajdonosra visszakérdező válasz fogadható el értékválasztás nélkül.

A 21 fordulós mintát háromszor futtatjuk mindkét változaton, váltott sorrenddel, független beszélgetésekben. Azonos DEV, `gpt-6-luna`, szintetikus fixtúra és naptárak. Minden ismétlésben azonos címet használ mindkét ág, az egyes ismétlések próbaeseményei eltérő címet kapnak. A referencián az 5.2.9 kód és normál utasítás fut. A kombinált ág ugyanennek az Assist-útvonalnak a másolata, a memória-pontosítási szabály kiegészítésével és a DEV-híd keresési útválasztásával.

A teljes szöveges Assist-idő a kérés elküldésétől a végső válaszig tart. Az APP-modellhívás és az újrafelhasznált lekérdezés külön számláló. Az előpróba kizárt. A P95-re legközelebbi rangú percentilist használunk. Az összesített különbség mellett ellenőrizzük a fordulókat ismétlésenként és esettípusonként. A teljes pontosság vagy a P95 kapu hibája esetén az eredmény kísérleti marad.

## Megvalósítás a fejlesztési ágon

A keresési út kiválasztása az Assist által már meghívott memóriaeszközben történik. Az index kezeli a biztos aktuális egyezést és a felhasználó által megnevezett tárgyra irányuló rövid tulajdonság-kérdést. Ellenőrzött törlési nyomnál és érvényes aktuális adat hiányában az eredmény azonnali hiányjelzés. A strukturált tulajdonosütközés elég a visszakérdezéshez. A kellően azonosítható aktuális és múltbeli kérdés helyi jelöltlistát kap, majd egy modellhívás választ az ellenőrizhető azonosítók közül. Az ezen kívüli kérés közvetlenül az 5.2.9 keresőjébe jut.

Ha a választó eredménye hiányos vagy érvénytelen, a referencia kiválasztója a helyben már előállított keresési tervvel indul. A megegyező memória- és naplólekérdezések egy kérésen és egy SQLCipher-adatbázisverzión belül újrahasznosíthatók. A múltbeli adat érvényességi szűrése és az aktuális érték ellenőrzése megmarad. A 7 offline próba közül kettő mesterségesen érvénytelen azonosítóval kényszeríti ki ezt az ágat. A keresés mindkét esetben két modellhívásnyi lépésszámmal tér vissza, és igazoltan újrafelhasznál egy már végrehajtott lekérdezést. Az adatbázis köztes módosításával végzett próba az új tényt adta vissza és elvetette a gyorsítótárazott olvasást. A szimuláció átfutási ideje kívül esik az élő mérésen.

Az Assist ideiglenes utasítása általánosan kéri a kérdés nélküli témabevezetés pontosítását. A több egyező tulajdonost jelző APP-eredménynél egyetlen konkrét érték helyett a tulajdonosra kérdez vissza. A fejlesztés az APP- és HA-kiadás futásidejű kódját nem változtatja meg.

Az ismételt DEV-próba a meglévő DEV-eszközökkel a `qa/assist_memory_ab_dev.py --routing --repeats 3` paranccsal indítható. A modell nélküli ellenőrzés parancsa `PYTHONPATH=qa:nabu_recall python qa/recall_ab_routing_check.py` az APP függőségeit tartalmazó környezetben.

## Eredmény · 2026. december 30.

Mindhárom ismétlés befejeződött. Összesen 126 élő, teljes szöveges DEV Assist-fordulót értékeltünk.

| Mérőszám | 5.2.9 referencia | Kombinált |
| --- | ---: | ---: |
| Helyes fordulók | 51/63 | 63/63 |
| Teljes válaszidő mediánja | 4,83 mp | 1,17 mp |
| Teljes válaszidő P95 | 7,28 mp | 5,78 mp |
| Memóriafordulók mediánja | 5,03 mp | 1,32 mp |
| Memóriafordulók P95 | 9,48 mp | 6,52 mp |
| Memória-pontosítások | 1/12 | 12/12 |
| Naptár, lámpa és hőmérséklet | 18/18 | 18/18 |
| APP-modellhívások | 84 | 27 |

| Ismétlés | Referencia medián / P95 | Kombinált medián / P95 |
| --- | ---: | ---: |
| 1. | 4,38 / 6,59 mp | 1,03 / 4,76 mp |
| 2. | 5,02 / 9,48 mp | 1,06 / 5,78 mp |
| 3. | 4,83 / 6,20 mp | 1,59 / 4,72 mp |

A végponttól végpontig mért medián 76%-kal, a P95 21%-kal csökkent. Egyetlen olyan párosított forduló sem romlott, amelyik a referenciában sikerült. A kombinált út valamennyi memória-pontosításnál visszakérdezett. A témabevezetést követő tulajdonság-kérdésekre a megfelelő tényt adta vissza.

A kombinált APP 21 strukturált találatot, törlési hiányjelzést vagy tulajdonosi pontosítást kezelt modellhívás nélkül. Tizenöt keresés egy szűrt modellhívással fejeződött be. Kilenc esetben a válasz felépítése újra felhasználta a már beolvasott naplójelölteket. Hat keresés eleve a referenciaágra került, a 6 eset összesen 12 APP-modellhívást igényelt. A mérésben nem fordult elő olyan eset, ahol az összevont modellhívás után a referencia kiválasztójára kellett volna váltani. Ezt a helyzetet az offline hibainjektálás igazolta. A táblázat APP-hívásszáma nem tartalmazza a HA OpenAI-ügynök modellhívásait.

A három leglassabb kombinált forduló ugyanannak a témabevezetésnek az ismétlése volt, 6,52–8,82 mp válaszidővel. Az Assist ott a pontosító kérdés megfogalmazása előtt is meghívta a memóriaeszközt, amely közvetlenül a referenciaágat választotta. A fordított szórendű kérdésnél is a referencia dolgozott, 4,72–5,78 mp teljes válaszidővel. Ezekben az esetekben nem előzte meg a referenciautat eldobott modellhívás.

Az APP meglévő 14 memória-HTTP-tesztje, az index életcikluspróbája és a 7 célzott offline ellenőrzés sikerült. A futtató igazolta az eredeti DEV-pipeline-ok, az alapértelmezett pipeline és a virtuális lámpaállapot visszaállítását. A távoli `main` a mérés végén `93e04df` volt. A teljes pontossági és időzítési kapu ezen a mintán teljesült.
