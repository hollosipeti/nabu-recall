# Közvetlen OpenAI kontroll a ha-dev rendszeren

2026. december 22. Mindkét útvonalon 16 PASS és 1 FAIL. A közvetlen út minden párban gyorsabb volt, átlagosan 4,6023 másodperccel (62,1%). A két sorozat külön időben futott, mondatonként egy mintával. A különbségből az egyes komponensek saját futásideje nem állapítható meg.

[Korábbi HUN mérés](HUN_L01-L10_S01-S07_2026-12-22.md) és 17 új kérés az ideiglenes HUN OpenAI QA 17 pipeline-on. Az azonosítón és a megkülönböztető néven kívül csak a conversation_engine változott. A törlés után a pipeline-lista és az alapértelmezés pontosan egyezett az eredetivel. Mindkét út ugyanazt a conversation.openai_conversation entitást használja, a kontroll közvetlenül. Modell gpt-6-luna, reasoning none, kimeneti limit 3000. Az Instructions SHA-256 lenyomata 62fed32a95a456222b72fbd58b18aba2e88491fef17de5ff54aafea324d02253. A Recall által hozzáadott dinamikus kontextus értelemszerűen eltér.

A szöveges intent szakasz indulásától a run-end eseményig mértünk. Mind a 17 kontrollnál egyezett az eredeti szöveg, sorrend, a 24 lámpa és a hét szenzor induló állapota. L01–L02 közös beszélgetés, a többi új. Az intent-start közvetlen OpenAI-t jelzett, az intent-end szerint nem helyi feldolgozás történt. Az OpenAI időbélyege frissült, a Recallé változatlan. Az APP a kontroll előtti és utáni kérésenkénti mintákban tétlen volt. A Normal szünetek eltérése legfeljebb 3,7 ms. Δ = közvetlen OpenAI − Recall. A p95 a rendezett minta felső egészre kerekített 0,95 × 17. rangú értéke, ennél a mintanagyságnál a maximum.

| Eset | Recall (s) | OpenAI (s) | Δ (s) | Recall | OpenAI | Szünet R / O (s) |
|---|---:|---:|---:|---|---|---|
| L01 | 12,9607 | 2,8384 | -10,1223 | PASS | PASS | – |
| L02 | 7,3150 | 3,3059 | -4,0091 | PASS | PASS | 5,4531 / 5,4528 |
| L03 | 8,0666 | 2,3989 | -5,6677 | PASS | PASS | 5,1996 / 5,1972 |
| L04 | 6,0592 | 3,4929 | -2,5663 | PASS | PASS | 9,4622 / 9,4651 |
| L05 | 9,4352 | 5,9468 | -3,4884 | PASS | PASS | 5,4431 / 5,4416 |
| L06 | 9,7443 | 2,8400 | -6,9043 | PASS | PASS | 8,2091 / 8,2081 |
| L07 | 6,7347 | 2,6950 | -4,0397 | PASS | PASS | 8,5151 / 8,5188 |
| L08 | 7,6399 | 2,8663 | -4,7736 | PASS | PASS | 9,1298 / 9,1321 |
| L09 | 7,2041 | 2,5680 | -4,6361 | PASS | PASS | 6,7435 / 6,7409 |
| L10 | 9,9302 | 4,8428 | -5,0874 | FAIL | FAIL | 5,9720 / 5,9700 |
| S01 | 5,5505 | 1,7860 | -3,7645 | PASS | PASS | 7,8212 / 7,8228 |
| S02 | 5,1471 | 1,7708 | -3,3763 | PASS | PASS | 7,0054 / 7,0018 |
| S03 | 5,3548 | 2,1831 | -3,1717 | PASS | PASS | 6,5670 / 6,5691 |
| S04 | 6,2966 | 2,0581 | -4,2385 | PASS | PASS | 7,6596 / 7,6580 |
| S05 | 5,7874 | 1,8584 | -3,9290 | PASS | PASS | 7,1477 / 7,1484 |
| S06 | 6,1937 | 1,9977 | -4,1960 | PASS | PASS | 6,5420 / 6,5417 |
| S07 | 6,5486 | 2,2812 | -4,2674 | PASS | PASS | 5,4690 / 5,4672 |
| **Medián** | 6,7347 | 2,5680 | -4,1667 | | | |
| **Átlag** | 7,4099 | 2,8077 | -4,6023 | | | |
| **p95** | 12,9607 | 5,9468 | -7,0139 | | | |

## L10 – tényleges célpontok

A korábbi HUN pipeline_debug adatát beszélgetésazonosítóval azonosítottuk. A kontroll chat_log_delta eseményeivel mind a 15 eszköznév és argumentum sorrendben egyezett. Minden hívás intent__HassTurnOff volt, domain = [light]. Az area argumentumok sorrendje alább látható.

Garage → Entrance → Hall → Downstairs Bathroom → Storage → Kitchen → Living Room → Bedroom → Eniko's Room → Gyongyi's Room → Upstairs Bathroom → Upstairs corridor → Workroom → Staircase → Outdoors

A kontrollban 24 light.turn_off célpontot és 24 kikapcsolást figyeltünk meg. A kerti lámpa lekapcsolását explicit Outdoors célzás előzte meg. A hiba Recall nélkül is előállt. Az Instructions, a modell és az eszközleírás hatását ez a futás nem választja szét. Más esetben célon kívüli változás nem történt.

- light.garage_ceiling_light
- light.entrance_ceiling_light
- light.hall_ceiling_light
- light.downstairs_bathroom_ceiling_light
- light.downstairs_bathroom_mirror_light
- light.storage_ceiling_light
- light.kitchen_ceiling_light
- light.kitchen_counter_light
- light.living_room_ceiling_light
- light.living_room_floor_lamp
- light.living_room_led_strip
- light.bedroom_ceiling_light
- light.bedroom_night_light
- light.enikos_room_ceiling_light
- light.enikos_room_night_light
- light.gyongyis_room_ceiling_light
- light.gyongyis_room_lavalamp
- light.upstairs_bathroom_ceiling_light
- light.upstairs_bathroom_mirror_light
- light.upstairs_corridor_ceiling_light
- light.workroom_ceiling_light
- light.workroom_desk_lamp
- light.staircase_ceiling_light
- light.outdoors_garden_light

## Tokenek

Az APP indulása óta a 17 feldolgozott naplóforduló szöveglenyomata sorrendben megfelelt az eredeti kérdéseknek. A dashboard számlálói a kontroll közben és végén azonosak voltak. A korábbi mérés kezdete előtti nullpont hiányában az alábbiak folyamatösszesítések. A HA válaszmodell tokenadatait egyik futásra sem tartalmazta az elérhető pipeline-adat. A teljes költségkülönbség ismeretlen.

| APP | Hívás | Bemenet | Kimenet |
|---|---:|---:|---:|
| search_terms | 17 | 1491 | 3665 |
| recall | 17 | 17199 | 2370 |
| learn | 10 | 6619 | 264 |
| Összesen | 44 | 25309 | 6299 |

## Pontos kontrollválaszok

### L01 · Kapcsold fel a villanyt a konyhában!

Felkapcsoltam a konyhai mennyezeti lámpát.

### L02 · Kapcsold fel a konyhában a pultvilágítást is!

Felkapcsoltam a konyhai pultvilágítást is.

### L03 · Oltsd le a lámpákat a konyhában!

Leoltottam a konyhában a mennyezeti és a pultvilágítást.

### L04 · Kapcsold fel a nappaliban az állólámpát!

Felkapcsoltam a nappali állólámpáját.

### L05 · Kapcsold fel a világítást a nappaliban!

Felkapcsoltam a nappali mennyezeti lámpáját és LED-szalagját. A padlólámpa már világított.

### L06 · Oltsd le az összes lámpát a földszinten!

A földszint összes lámpáját lekapcsoltam.

### L07 · Kapcsold fel az emeleten az összes lámpát!

Az emelet összes lámpáját felkapcsoltam.

### L08 · A hálószobában csak az éjjeli lámpát hagyd égve!

A hálószobában lekapcsoltam a mennyezeti lámpát; az éjjeli lámpa égve maradt.

### L09 · Kapcsold le az emeleten a lámpákat, kivéve a dolgozóban!

Leoltottam az emeleti lámpákat, a dolgozót kihagyva.

### L10 · Olts le minden lámpát a házban!

A házban és a kültéren is lekapcsoltam az összes lámpát.

### S01 · Hány fok van a nappaliban?

A nappaliban 22,6 fok van.

### S02 · Milyen meleg van odakint?

Odakint 5,2 °C van.

### S03 · Hol van melegebb, a hálószobában vagy a dolgozóban?

A dolgozóban van melegebb: 23,1 °C, a hálószobában pedig 21,4 °C.

### S04 · Mennyivel van hidegebb a garázsban, mint a nappaliban?

A garázsban 8,3 fokkal hidegebb van, mint a nappaliban.

### S05 · Melyik helyiségben van a legmelegebb?

A dolgozószobában van a legmelegebb: 23,1 °C.

### S06 · Mennyi a páratartalom a hálóban?

A hálóban 53% a páratartalom.

### S07 · Hol magasabb a páratartalom?

A hálószobában magasabb: 53%, a nappaliban 48%.
