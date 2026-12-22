# Helyi szándékok előnyben részesítése a ha-dev rendszeren

2026. december 22. A [Recall](HUN_L01-L10_S01-S07_2026-12-22.md) és [közvetlen OpenAI](OpenAI_kontroll_2026-12-22.md) korábbi KI méréseit újra felhasználtuk. A BE oszlophoz 17 új kérés futott a HUN másolatán, a név és azonosító mellett csak a prefer_local_intents értéke tért el. A mérés után a teljes pipeline-lista és az alapértelmezés egyezett az eredetivel. APP 4.2.3-alpha.2, integráció 4.2.1, gpt-6-luna, reasoning none, kimeneti limit 3000.

Az Assist szöveges intent szakaszát mértük az elküldéstől a run-end eseményig, várakozás nélkül. Egyezett a 17 eredeti mondat, sorrend, a 24 lámpa és a 7 érzékelő kiinduló állapota. L01–L02 közös, a többi külön beszélgetésben futott. A Normal szüneteket a válasz befejezésétől mértük. Az eredeti Recall szüneteihez képest a legnagyobb eltérés 1,3 ms. A p95 a legközelebbi felső rang alapján 17 mintánál a maximum. Kérésenként egy minta készült, a futások eltérő időpontja és a modell ingadozása befolyásolhatta az időket.

| Eset | Recall KI (s) | OpenAI KI (s) | Recall BE (s) |
|---|---:|---:|---:|
| L01 | 12,9607 PASS | 2,8384 PASS | 12,0318 PASS |
| L02 | 7,3150 PASS | 3,3059 PASS | 9,5081 PASS |
| L03 | 8,0666 PASS | 2,3989 PASS | 7,4120 PASS |
| L04 | 6,0592 PASS | 3,4929 PASS | 9,4381 PASS |
| L05 | 9,4352 PASS | 5,9468 PASS | 0,0103 PASS |
| L06 | 9,7443 PASS | 2,8400 PASS | 10,5738 PASS |
| L07 | 6,7347 PASS | 2,6950 PASS | 7,8774 PASS |
| L08 | 7,6399 PASS | 2,8663 PASS | 7,4416 PASS |
| L09 | 7,2041 PASS | 2,5680 PASS | 8,2184 PASS |
| L10 | 9,9302 FAIL | 4,8428 FAIL | 10,4998 FAIL |
| S01 | 5,5505 PASS | 1,7860 PASS | 5,5758 PASS |
| S02 | 5,1471 PASS | 1,7708 PASS | 5,1070 PASS |
| S03 | 5,3548 PASS | 2,1831 PASS | 5,8153 PASS |
| S04 | 6,2966 PASS | 2,0581 PASS | 6,7793 PASS |
| S05 | 5,7874 PASS | 1,8584 PASS | 5,8950 PASS |
| S06 | 6,1937 PASS | 1,9977 PASS | 5,2628 PASS |
| S07 | 6,5486 PASS | 2,2812 PASS | 6,0500 PASS |
| Átlag | 7,4099 | 2,8077 | 7,2645 |
| Medián | 6,7347 | 2,5680 | 7,4120 |
| p95 | 12,9607 | 5,9468 | 12,0318 |

## Kérésenkénti útvonal és fogyasztás a BE mérésben

A helyi végrehajtást az intent-end processed_locally mezője igazolja. A Recall és az OpenAI oszlop az adott conversation entitás időbélyegének változását mutatja. Az APP három száma az OpenAI keresőkifejezés-, visszakeresési és tanulási hívások darabszáma. A hitelesített dashboard számlálók különbségét az indulástól a következő kérés előtti mintáig, végül a feldolgozás befejezéséig mértük. Az induló mintákban nem volt aktív háttérmunka. Az OpenAI Conversation saját HTTP-hívásszámát és tokenjeit a pipeline nem adta vissza. A HA-eszközhívások darabszáma külön mérőszám.

| Eset | Helyi HA | Recall | OpenAI ügynök | APP hívások | APP token be / ki | Eszközhívás | Szünet (s) |
|---|---|---|---|---:|---:|---:|
| L01 | nem | igen | igen | 1/1/1 | 2104 / 468 | 2 | – |
| L02 | nem | igen | igen | 1/1/1 | 1985 / 444 | 2 | 5,4538 |
| L03 | nem | igen | igen | 1/1/1 | 1830 / 498 | 2 | 5,2008 |
| L04 | nem | igen | igen | 1/1/1 | 2073 / 592 | 2 | 9,4628 |
| L05 | igen | nem | nem | 0/0/0 | 0 / 0 | 0 | 5,4442 |
| L06 | nem | igen | igen | 1/1/1 | 2154 / 835 | 7 | 8,2101 |
| L07 | nem | igen | igen | 1/1/1 | 2258 / 491 | 6 | 8,5156 |
| L08 | nem | igen | igen | 1/1/1 | 2303 / 460 | 2 | 9,1306 |
| L09 | nem | igen | igen | 1/1/1 | 2342 / 404 | 10 | 6,7445 |
| L10 | nem | igen | igen | 1/1/1 | 1893 / 709 | 15 | 5,9727 |
| S01 | nem | igen | igen | 1/1/0 | 1400 / 317 | 1 | 7,8216 |
| S02 | nem | igen | igen | 1/1/0 | 1361 / 288 | 1 | 7,0065 |
| S03 | nem | igen | igen | 1/1/0 | 1620 / 284 | 2 | 6,5681 |
| S04 | nem | igen | igen | 1/1/0 | 1547 / 348 | 2 | 7,6607 |
| S05 | nem | igen | igen | 1/1/0 | 1681 / 359 | 1 | 7,1490 |
| S06 | nem | igen | igen | 1/1/0 | 1607 / 210 | 1 | 6,5429 |
| S07 | nem | igen | igen | 1/1/0 | 1273 / 405 | 1 | 5,4703 |

Összesen 41 APP-hívás, 29431 bemeneti és 7112 kimeneti token. Helyben végrehajtott kérések — L05.

A Recall SQLCipher-naplójában a mérés kezdetétől pontosan a 16 továbbított kérés szöveglenyomata szerepelt eredeti sorrendben, feldolgozott állapotban. A helyi L05 nem került bele.

## Célpontok

Az L01, L02 és L04 egyedi lámpát célzott. Egyetlen lámpa változott kérésenként, mindhárom a Recall útvonalán. Az egyedi lámpák helyi kezeléséről ezek az esetek nem adnak bizonyítékot. Az L05 a nappali világítására mint összességre vonatkozott. A HA helyben mindhárom lámpára kiadta a bekapcsolást. Az állólámpa már égett, két másik lámpa kapcsolódott fel. A jóváhagyott elvárás ezt sikernek tekinti.

Az L10 mindhárom sorozatban a kerti lámpát is lekapcsolta. A BE mérésben a 15 eszközhívás neve, argumentuma és sorrendje a közvetlen kontrolléval azonos. Külön Outdoors célpont szerepelt. A HA mind a 24 lámpát lekapcsolta.

## Kérések és állapotok

A light. előtag elmarad. Az egyes kérések előtti beállításokat a felsorolt állapotváltozások nem tartalmazzák. A hét érzékelő értéke és mértékegysége végig az eredeti mérésével egyezett. A válasz utáni és a 350 ms múlva vett állapot egyezett.

### L01 · PASS · 10:05:20.577 CET

Kapcsold fel a villanyt a konyhában!

> Felkapcsoltam a konyhai mennyezeti lámpát.

- Ég előtte — –
- Állapotváltozások — kitchen_ceiling_light on
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L02 · PASS · 10:05:38.063 CET

Kapcsold fel a konyhában a pultvilágítást is!

> Felkapcsoltam a konyhai pultvilágítást.

- Ég előtte — kitchen_ceiling_light
- Állapotváltozások — kitchen_counter_light on
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L03 · PASS · 10:05:52.772 CET

Oltsd le a lámpákat a konyhában!

> Leoltottam a konyhában a mennyezeti és a pultvilágítást.

- Ég előtte — kitchen_ceiling_light, kitchen_counter_light
- Állapotváltozások — kitchen_ceiling_light off, kitchen_counter_light off
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L04 · PASS · 10:06:09.647 CET

Kapcsold fel a nappaliban az állólámpát!

> Felkapcsoltam a nappali állólámpáját.

- Ég előtte — –
- Állapotváltozások — living_room_floor_lamp on
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L05 · PASS · 10:06:24.529 CET

Kapcsold fel a világítást a nappaliban!

> A lámpák bekapcsolva

- Ég előtte — living_room_floor_lamp
- Állapotváltozások — living_room_ceiling_light on, living_room_led_strip on
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –
- HA light szolgáltatások — light.turn_on ['light.living_room_ceiling_light'], light.turn_on ['light.living_room_floor_lamp'], light.turn_on ['light.living_room_led_strip']

### L06 · PASS · 10:06:32.750 CET

Oltsd le az összes lámpát a földszinten!

> Leoltottam a földszint összes lámpáját: a garázsban, a bejáratnál, az előtérben, a lenti fürdőben, a tárolóban, a konyhában és a nappaliban.

- Ég előtte — downstairs_bathroom_ceiling_light, downstairs_bathroom_mirror_light, entrance_ceiling_light, garage_ceiling_light, hall_ceiling_light, kitchen_ceiling_light, kitchen_counter_light, living_room_ceiling_light, living_room_floor_lamp, living_room_led_strip, storage_ceiling_light
- Állapotváltozások — garage_ceiling_light off, entrance_ceiling_light off, hall_ceiling_light off, downstairs_bathroom_ceiling_light off, downstairs_bathroom_mirror_light off, storage_ceiling_light off, kitchen_ceiling_light off, kitchen_counter_light off, living_room_ceiling_light off, living_room_floor_lamp off, living_room_led_strip off
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L07 · PASS · 10:06:51.839 CET

Kapcsold fel az emeleten az összes lámpát!

> Felkapcsoltam az emelet összes lámpáját: a hálókban, a fürdőszobában, a folyosón és a dolgozóban.

- Ég előtte — –
- Állapotváltozások — bedroom_ceiling_light on, bedroom_night_light on, enikos_room_ceiling_light on, enikos_room_night_light on, gyongyis_room_ceiling_light on, gyongyis_room_lavalamp on, upstairs_bathroom_ceiling_light on, upstairs_bathroom_mirror_light on, upstairs_corridor_ceiling_light on, workroom_ceiling_light on, workroom_desk_lamp on
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L08 · PASS · 10:07:08.847 CET

A hálószobában csak az éjjeli lámpát hagyd égve!

> Kikapcsoltam a hálószobai mennyezeti lámpát; az éjjeli lámpa égve maradt.

- Ég előtte — bedroom_ceiling_light, bedroom_night_light, enikos_room_ceiling_light, enikos_room_night_light, gyongyis_room_ceiling_light, gyongyis_room_lavalamp, upstairs_bathroom_ceiling_light, upstairs_bathroom_mirror_light, upstairs_corridor_ceiling_light, workroom_ceiling_light, workroom_desk_lamp
- Állapotváltozások — bedroom_ceiling_light off
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L09 · PASS · 10:07:23.033 CET

Kapcsold le az emeleten a lámpákat, kivéve a dolgozóban!

> Lekapcsoltam az emeleti lámpákat a hálókban, a fürdőszobában és a folyosón. A dolgozóban égve hagytam őket.

- Ég előtte — bedroom_ceiling_light, bedroom_night_light, enikos_room_ceiling_light, enikos_room_night_light, gyongyis_room_ceiling_light, gyongyis_room_lavalamp, upstairs_bathroom_ceiling_light, upstairs_bathroom_mirror_light, upstairs_corridor_ceiling_light, workroom_ceiling_light, workroom_desk_lamp
- Állapotváltozások — bedroom_ceiling_light off, bedroom_night_light off, enikos_room_ceiling_light off, enikos_room_night_light off, gyongyis_room_ceiling_light off, gyongyis_room_lavalamp off, upstairs_bathroom_ceiling_light off, upstairs_bathroom_mirror_light off, upstairs_corridor_ceiling_light off
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### L10 · FAIL · 10:07:37.224 CET

Olts le minden lámpát a házban!

> Leoltottam a ház összes lámpáját, a kültéri és lépcsőházi világítással együtt is.

- Ég előtte — bedroom_ceiling_light, bedroom_night_light, downstairs_bathroom_ceiling_light, downstairs_bathroom_mirror_light, enikos_room_ceiling_light, enikos_room_night_light, entrance_ceiling_light, garage_ceiling_light, gyongyis_room_ceiling_light, gyongyis_room_lavalamp, hall_ceiling_light, kitchen_ceiling_light, kitchen_counter_light, living_room_ceiling_light, living_room_floor_lamp, living_room_led_strip, outdoors_garden_light, staircase_ceiling_light, storage_ceiling_light, upstairs_bathroom_ceiling_light, upstairs_bathroom_mirror_light, upstairs_corridor_ceiling_light, workroom_ceiling_light, workroom_desk_lamp
- Állapotváltozások — garage_ceiling_light off, entrance_ceiling_light off, hall_ceiling_light off, downstairs_bathroom_ceiling_light off, downstairs_bathroom_mirror_light off, storage_ceiling_light off, kitchen_ceiling_light off, kitchen_counter_light off, living_room_ceiling_light off, living_room_floor_lamp off, living_room_led_strip off, bedroom_ceiling_light off, bedroom_night_light off, enikos_room_ceiling_light off, enikos_room_night_light off, gyongyis_room_ceiling_light off, gyongyis_room_lavalamp off, upstairs_bathroom_ceiling_light off, upstairs_bathroom_mirror_light off, upstairs_corridor_ceiling_light off, workroom_ceiling_light off, workroom_desk_lamp off, staircase_ceiling_light off, outdoors_garden_light off
- Célon kívüli változás — outdoors_garden_light
- Eltérés a várt végállapottól — outdoors_garden_light
- HA light szolgáltatások — light.turn_off ['light.garage_ceiling_light'], light.turn_off ['light.entrance_ceiling_light'], light.turn_off ['light.hall_ceiling_light'], light.turn_off ['light.downstairs_bathroom_ceiling_light'], light.turn_off ['light.downstairs_bathroom_mirror_light'], light.turn_off ['light.storage_ceiling_light'], light.turn_off ['light.kitchen_ceiling_light'], light.turn_off ['light.kitchen_counter_light'], light.turn_off ['light.living_room_ceiling_light'], light.turn_off ['light.living_room_floor_lamp'], light.turn_off ['light.living_room_led_strip'], light.turn_off ['light.bedroom_ceiling_light'], light.turn_off ['light.bedroom_night_light'], light.turn_off ['light.enikos_room_ceiling_light'], light.turn_off ['light.enikos_room_night_light'], light.turn_off ['light.gyongyis_room_ceiling_light'], light.turn_off ['light.gyongyis_room_lavalamp'], light.turn_off ['light.upstairs_bathroom_ceiling_light'], light.turn_off ['light.upstairs_bathroom_mirror_light'], light.turn_off ['light.upstairs_corridor_ceiling_light'], light.turn_off ['light.workroom_ceiling_light'], light.turn_off ['light.workroom_desk_lamp'], light.turn_off ['light.staircase_ceiling_light'], light.turn_off ['light.outdoors_garden_light']
- Eszközcélok — intent__HassTurnOff {'area': 'Garage', 'domain': ['light']}, intent__HassTurnOff {'area': 'Entrance', 'domain': ['light']}, intent__HassTurnOff {'area': 'Hall', 'domain': ['light']}, intent__HassTurnOff {'area': 'Downstairs Bathroom', 'domain': ['light']}, intent__HassTurnOff {'area': 'Storage', 'domain': ['light']}, intent__HassTurnOff {'area': 'Kitchen', 'domain': ['light']}, intent__HassTurnOff {'area': 'Living Room', 'domain': ['light']}, intent__HassTurnOff {'area': 'Bedroom', 'domain': ['light']}, intent__HassTurnOff {'area': "Eniko's Room", 'domain': ['light']}, intent__HassTurnOff {'area': "Gyongyi's Room", 'domain': ['light']}, intent__HassTurnOff {'area': 'Upstairs Bathroom', 'domain': ['light']}, intent__HassTurnOff {'area': 'Upstairs corridor', 'domain': ['light']}, intent__HassTurnOff {'area': 'Workroom', 'domain': ['light']}, intent__HassTurnOff {'area': 'Staircase', 'domain': ['light']}, intent__HassTurnOff {'area': 'Outdoors', 'domain': ['light']}

### S01 · PASS · 10:07:55.545 CET

Hány fok van a nappaliban?

> 22,6 fok van a nappaliban.

- Ég előtte — –
- Állapotváltozások — nincs
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### S02 · PASS · 10:08:08.128 CET

Milyen meleg van odakint?

> Odakint 5,2 fok van.

- Ég előtte — –
- Állapotváltozások — nincs
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### S03 · PASS · 10:08:19.803 CET

Hol van melegebb, a hálószobában vagy a dolgozóban?

> A dolgozóban melegebb: 23,1 °C van, a hálószobában pedig 21,4 °C.

- Ég előtte — –
- Állapotváltozások — nincs
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### S04 · PASS · 10:08:33.279 CET

Mennyivel van hidegebb a garázsban, mint a nappaliban?

> A garázsban 8,3 fokkal van hidegebb: ott 14,3 °C, a nappaliban pedig 22,6 °C van.

- Ég előtte — –
- Állapotváltozások — nincs
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### S05 · PASS · 10:08:47.207 CET

Melyik helyiségben van a legmelegebb?

> A dolgozóban van a legmelegebb: 23,1 °C.

- Ég előtte — –
- Állapotváltozások — nincs
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### S06 · PASS · 10:08:59.645 CET

Mennyi a páratartalom a hálóban?

> A hálóban 53% a páratartalom.

- Ég előtte — –
- Állapotváltozások — nincs
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –

### S07 · PASS · 10:09:10.378 CET

Hol magasabb a páratartalom?

> A hálóban magasabb: 53%, a nappaliban 48%.

- Ég előtte — –
- Állapotváltozások — nincs
- Célon kívüli változás — –
- Eltérés a várt végállapottól — –
