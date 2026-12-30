# Nabu Recall és HA válaszidő · ha-dev · 2026. december 30.

Alapverzió: `v5.2.9`, integráció `6a7ad09`, APP 5.2.3. A Recall útvonala és az APP egyaránt `gpt-6-luna` modellt használt. A natív OpenAI-kontroll ugyanazt a beszélgetőügynököt hívta közvetlenül. Az ügynökön a webkeresés engedélyezve volt, a következtetési fokozat `none`, a szövegrészletesség `low`, a szolgáltatási szint `auto`. A vizsgálat nem vezetett be új futásidejű viselkedést.

## Szöveges kérés és HA-eszköz

Az Assist WebSocket-kérés elküldésétől a `run-end` eseményig eltelt időt mértük. Friss beszélgetésekben, váltott sorrendben futottak az azonos vagy közvetlenül megfelelő magyar és angol mondatok. A három érték próbánként ezredmásodpercben szerepel. Ekkora mintából stabil p95 és általános nyelvi hatás nem állapítható meg.

| Kérés | Útvonal | Minták, ms | Medián, ms | Helyes |
| --- | --- | ---: | ---: | ---: |
| 17 + 25 | Recall HU | 1174, 1113, 976 | 1113 | 3/3 |
| 17 + 25 | Recall EN | 966, 1089, 859 | 966 | 3/3 |
| 17 + 25 | Recall HU, helyi elsőbbséggel | 1586, 983, 821 | 983 | 3/3 |
| 17 + 25 | Natív OpenAI HU | 1840, 1170, 921 | 1170 | 3/3 |
| Nappali hőmérséklete | Recall HU | 1882, 2541, 2113 | 2113 | 3/3 |
| Nappali hőmérséklete | Recall EN | 1899, 1979, 2570 | 1979 | 3/3 |
| Nappali hőmérséklete | Recall HU, helyi elsőbbséggel | 1858, 1993, 2012 | 1993 | 3/3 |
| Nappali hőmérséklete | Natív OpenAI HU | 2106, 1997, 1921 | 1997 | 3/3 |

A nappali hőmérsékletét a valódi DEV szenzorértékhez ellenőriztük. Mindegyik hőmérsékletkérés egy élő kontextuseszközt hívott. A két táblázatbeli kérés egyikét sem dolgozta fel a helyi illesztő. A magyar és angol minták mért tartománya átfed. A nyelvváltás hasznát ez a minta nem igazolja.

A közvetlen HA API és az egyetlen szenzor olvasása egyaránt 1 ms körüli volt öt-öt ismétlésben a helyi hálózatról. Ez az ellenőrzött két API-útvonalat jellemzi. A Recall végső szöveges eseménye és a futás vége közti idő 24 mérésen 4–15 ms, mediánja 9 ms. Ez az események között mért teljes maradékidő, benne a naplózással és a futás lezárásával. A számok memóriaírási garancia feladását nem indokolják.

A „Hány fok van?” → „A nappaliban.” párbeszéd mindkét magyar Recall-konfigurációban megfelelően pontosított. A helyi elsőbbség nélkül 1797 és 1688 ms, azzal 1861 és 1937 ms volt a két forduló. Mindkét eset a felhőútvonalon futott.

## Helyi lámpavezérlés

A próba csak ellenőrzött virtuális lámpákat ért el. Az első három kérés mindkét módban ugyanaz a „Kapcsold fel a lámpát a garázsban!” mondat volt. A táblázat a válaszidőt, a megváltozott lámpák számát és a tényleges eredményt mutatja.

| Kérés | Recall, helyi elsőbbség nélkül | Recall, helyi elsőbbséggel |
| --- | --- | --- |
| Egy lámpa a garázsban, három ismétlés | 3584, 3557, 2941 ms · 1 lámpa minden alkalommal · 3/3 helyes | 9, 4, 4 ms · 1 lámpa minden alkalommal · 3/3 helyes, helyi |
| „Kapcsold fel a lámpát!” | 3326 ms · 0 lámpa · visszakérdezett | 2972 ms · 0 lámpa · visszakérdezett, felhő |
| „A garázsban.” ugyanabban a beszélgetésben | 1699 ms · 1 lámpa · helyes | 1888 ms · 1 lámpa · helyes, felhő |
| Egyes számú lámpakérés a két lámpás lenti fürdőben | 3446 ms · 0 lámpa · visszakérdezett | 14 ms · 2 lámpa · hibás, helyi |
| „Kapcsold fel a mennyezeti lámpát a lenti fürdőben!” | 3435 ms · 0 lámpa · a kért lámpa nem kapcsolt | 7355 ms · 0 lámpa · a kért lámpa nem kapcsolt, felhő |
| Kifejezetten minden lámpa a lenti fürdőben | 3003 ms · 2 lámpa · helyes | 7 ms · 2 lámpa · helyes, helyi |

A natív gyors út a garázsban 3557 ms-ról 4 ms-ra vitte le a mediánt. Az egyes számú kérésnél a helyi út két lámpát kapcsolt, ezért a helyi elsőbbség általános bekapcsolása megbukott az elfogadási kapun. A mennyezeti lámpára adott külön mondat mindkét konfigurációban sikertelen volt az adott DEV-fixture-rel. Ezt külön reprodukcióként kell vizsgálni, az összes többi próba eredményétől függetlenül. A Recall eredeti beállításaihoz nem nyúltunk. Az ideiglenes pipeline-okat töröltük, a DEV-lámpák állapotát és kitettségét visszaállítottuk. [A HA helyi mondatillesztése és az AI útvonala](https://contributors.home-assistant.io/architecture/platform/voice/)

## Memóriakeresés

A nem létező szintetikus tárgyra irányuló két külön kérésben a Recall nem talált megerősített adatot. A két valódi APP-hívás egymás után futott mindkét kérésben. A minta a hiányzó tényre vonatkozó kérés útvonalát jellemzi.

| Próba | Teljes Assist, ms | APP keresőkifejezés-tervezés, ms | APP találatválogatás, ms | Két APP-hívás együtt, ms |
| --- | ---: | ---: | ---: | ---: |
| 1 | 6112 | 2826 | 1436 | 4262 |
| 2 | 9162 | 4703 | 2166 | 6869 |

A többi időből nem becsültük meg az OpenAI pontos kérésszámát vagy az első token idejét. A következő fejlesztési célpont a keresőkifejezés-tervezés. A készülékvezérlés, az értesítés, a naptár és a normál memóriaút futásidejű viselkedése érintetlen marad, amíg az árnyékpróba pontossága nincs igazolva. A következő kísérletben az alternatív találatkeresőt árnyékmódban érdemes futtatni, az aktuális válasz változtatása nélkül. Az elfogadási kapu az R/M korpusz tényeinek és előzményeinek megőrzése, különösen a birtokosok, régi vagy javított tények, névmásos folytatások és valódi hiányok esetén. Csak az összevetés után érdemes megvizsgálni, kiváltható-e bármelyik soros AI-művelet. A rövidítéshez és a stabil promptprefixhez a valós bemeneti, gyorsítótárazott és kimeneti tokenszámot is rögzíteni kell. [OpenAI késleltetési útmutató](https://developers.openai.com/api/docs/guides/latency-optimization) · [OpenAI prompt-gyorsítótárazás](https://developers.openai.com/api/docs/guides/prompt-caching)

## Beszédfelismerés és beszédszintézis

Három rögzített, szintetikus magyar mondatból a DEV konfigurált beszédszintetizátora állított elő hangot. Az STT ugyanazt a hangot kapta valós idejű, 16 kHz-es mono PCM-ként. Mindhárom szöveg egyezett az eredetivel kis- és nagybetűk, valamint központozás egységesítése után. A próba nem tartalmaz fizikai mikrofont, ébresztőszót, zajt vagy lejátszást.

| Minta | Első hang letöltése, ms | Ismételt hang letöltése, ms | Bemeneti hang hossza, ms | STT az utolsó hangcsomagtól, ms |
| --- | ---: | ---: | ---: | ---: |
| 1 | 997 | 3 | 2664 | 550 |
| 2 | 1491 | 3 | 3552 | 553 |
| 3 | 980 | 3 | 3864 | 480 |

Az új hangfájlhoz a DEV-en körülbelül 1–1,5 s kellett. Ezzel szemben a `tts-end` esemény már 4–5 ms-nál érkezett. A beszédszintézist ezért a használható hangig célszerű mérni. Biztonságosan ismétlődő, azonos szövegeknél a HA meglévő gyorsítótára segít. Eltérő vagy ellenőrzésre váró válaszra a gyorsítótár nem ad automatikus gyorsulást. [HA Assist pipeline és események](https://contributors.home-assistant.io/core/internals/assist-pipelines/)

## HTTPS-kapcsolat

A DEV APP konténerből hitelesítés nélküli OpenAI HTTPS-kéréseket hasonlítottunk össze váltott sorrendben. Minden próba a várt 401-et adta. Ez szállítási kontroll, amely nem végez modellfuttatást.

- Új kapcsolat, 8/8 nyitás: 204,7; 310,4; 206,8; 205,4; 209,2; 298,3; 314,1; 149,0 ms. Medián 208,0 ms.
- Újrafelhasznált kapcsolat, 8/8 újrafelhasználás: 203,9; 204,8; 198,3; 204,4; 247,3; 182,4; 291,3; 221,9 ms. Medián 204,6 ms.

A próba igazolta az újrafelhasználást, de a 3,4 ms-os mediánkülönbség a minták szórásán belül maradt. Ez alapján a kapcsolatkezelés átírása alacsonyabb prioritású a memória két soros modellhívásánál.
