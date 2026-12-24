# Nabu Recall – összevont 134 esetes élő QA-jelentés

**2026. december 24. · ha-dev · HUN Assist · Nabu Recall Memória · APP 5.0.0-alpha.18 · integráció 5.0.0-alpha.6**

**71 PASS · 13 FAIL · 50 BLOCKED.** A 134 jóváhagyott esetből 84 kérést küldtek el. A FAIL esetek közül 12 funkcionális, az A05 válaszban ténybeli pontatlanság van.

## Források és összesítés

| Futás | Forrásmappa a Development/nabu-tools alatt | Esetfájl |
|---|---|---:|
| 1 | QA-20261224-154600-7bc627 | 25 |
| 2 | QA-20261224-160449-f44300 | 38 |
| 3 | QA-20261224-162944-b428ab | 27 |
| 4 | QA-20261224-171241-c77847 | 45 |

A jóváhagyott kérdéssor SHA-256 lenyomata `b2e8bd2c1d48a61d4b57c7f41abb1c10475d6e96accf3fc2f928deb83ff2a19d`. Az N01 első próbája elküldés előtt megszakadt. Az eredményt a következő futásban ténylegesen végrehajtott N01 adja. Az eredeti megszakadás megmaradt a második riportban. Az összesítésekben szereplő, el sem indított esetek helyőrzői, az előellenőrzésen megszakadt futás és a kizárólag helyreállítást végző menet külön teszteredményként nem szerepel.

Az egyedi esetek nyers besorolása 7 PASS, 12 FAIL, 51 BLOCKED és 64 NOT_EVALUABLE. A kézi ellenőrzés a 64 válaszból 61-et elfogadott és hármat elutasított (A05, T04, N09). Az A04 és az I13 korábbi FAIL-je téves QA-minősítés. Az S08 a futtató NameError hibája ellenére a mentett válasz és állapot alapján PASS.

| Csoport | Eset | PASS | FAIL | BLOCKED |
|---|---:|---:|---:|---:|
| A | 5 | 4 | 1 | 0 |
| L | 12 | 11 | 1 | 0 |
| S | 9 | 8 | 0 | 1 |
| R | 11 | 11 | 0 | 0 |
| M | 17 | 17 | 0 | 0 |
| T | 8 | 4 | 2 | 2 |
| N | 9 | 7 | 1 | 1 |
| C | 18 | 8 | 4 | 6 |
| P | 17 | 0 | 0 | 17 |
| E | 3 | 0 | 2 | 1 |
| I | 16 | 1 | 2 | 13 |
| H | 9 | 0 | 0 | 9 |

## E/I hibák és a tényleges állapot

| Eset | Elvárt | Megfigyelt |
|---|---|---|
| E01 | December 25-én 19:00–19:30, azonos eseményazonosítóval | A Recall leltárpróba egész napos maradt (december 25., kizáró végdátum december 26.). Nincs duplikátum. |
| E02 | Ugyanez, külön friss egész napos eseményből | A friss esemény is egész napos maradt. Nincs változás. |
| I01, I12 | Egy sorozat, december 28., január 4. és január 11., mind 10:00–11:00 | Mindkét független esetben 0 esemény. Az eszközhívás után „Ismeretlen dátum; kérj pontosítást”. |
| I13 | A meglévő négy alkalom 11:00–12:00, azonos sorozatban | December 28., január 4., 11. és 18. mind áthelyezve. A sorozat UID-je és a heti, négyszeri szabály egyezik. Az alkalomazonosítók végén 09:00 UTC helyett 10:00 UTC szerepel. |

**E01/E02.** Mindkét riportban lekérdezés és két szerkesztési eszközhívás szerepel. A konverziós ellenőrzés pontosítást kért a már megadott névre és időre. Az ellenőrzés szóhatárral keresi a cím pontos alakját. A tárolt „Recall leltárpróba” alakot a „Recall leltárpróbát” nem teljesíti. Ez a konkrét feltétel a mentett mondatoknál hamis. Az eszközargumentumok nélkül a közös ellenőrzés többi feltételének eredménye nem rekonstruálható. [Integrációs forrás](../custom_components/nabu_recall/calendar_mutation.py#L318)

**I01/I12.** A dátumfeloldó támogatja az ISO-dátumot, a hétköznapot és a „jövő hét hétfő” formát. A „jövő hétfőtől” alakot közvetlenül elutasítja. A riport nem mentette az eszköz tényleges dátumargumentumát, ezért az elutasított érték pontos alakja nem bizonyított. [Integrációs forrás](../custom_components/nabu_recall/calendar_logic.py#L39)

**I13.** A termék teljesítette a kérést. A QA a teljes sorozat módosításakor is szó szerinti egyezést követelt a régi és az új `(uid, recurrence_id)` párokra. A téves FAIL miatt az I14–I16 nem futott le. [QA-forrás](ha_qa_cases.py#L164)

## P csoport és a blokkolások

A P előellenőrzés tartós memóriasor vagy aktív naplóforduló találatakor megáll. A széles `salon` szabály a szereplőnév és a fodrász/körmös kifejezés együttállását keresi. A ha-dev SQLCipher-adatbázisában csak olvasással **0 tartós találatot és 4 aktív naplófordulót** számoltam. A kérések SHA-256 lenyomatai alapján a négy forduló az előző C csoport C01, C02, C05 és C13 esete. A naptár helyreállítása után a beszélgetések megmaradtak. A QA emiatt már a P címadatainak előkészítése előtt leállította a csoportot. Egyetlen P kérés sem ment ki. [QA-feltétel](ha_qa.py#L865) · [Hatókör és számlálás](ha_memory_auto.py#L278)

| Kategória | Eset | Ok és azonosítók |
|---|---:|---|
| Előfeltétel | 2 | C09 jóváhagyandó elvárás. H06 engedélyezett lejátszási forrás hiánya. |
| Függőség | 31 | Korábbi lépés vagy párbeszéd hiányzott, elbukott, illetve az I13-at a QA tévesen minősítette. T07–T08; C04, C11–C12, C14, C18; P02, P04–P05, P07, P10, P12, P14–P15, P17; E03; I02–I11, I14–I16; H07. |
| Tesztkörnyezet | 17 | S09 garázs-elérhetetlenségi kapcsoló; N06 második tesztnaptár; P01, P03, P06, P08–P09, P11, P13, P16 elkülönített naplóhatókör; H01–H04 tesztidőzítő; H05 Spotify-tesztfiók; H08–H09 szatellit. |

A C09 két jóváhagyandó ága december 25-én 14:00–15:00 közötti foglalás üres címmel, ha a rendszer támogatja, illetve rövid korlátjelzés kitalált cím és eseményírás nélkül. Az integráció jelenlegi létrehozó útvonala elutasítja az üres címet.

## Javítási terv gyökérok szerint

1. **QA-adatszigetelés és minősítés.** A P csoport kapjon futáshoz kötött tesztemlékeket és elkülönített előzményt. A C vagy más futás korábbi fordulói maradjanak meg. I13-nál a szülő UID-je, az RRULE, az alkalmak száma, ideje és a kontrollesemények legyenek mérvadók. Az egyetlen alkalmat célzó módosításoknál maradjon a példányazonosítás. Az időpontot, törtrészt és hiányzó szenzorértéket értékelő helyi teszt fedje az A02, A04 és S08 esetet.
2. **Naptári szerkesztési cél azonosítása (C03, C17, E01, E02).** Az eszköz használhassa az előző lekérdezésből vagy fordulóból azonosított naptárt és eseményazonosítót. Írás előtt ellenőrizze az egyedi célpontot, jogosultságot és friss állapotot. Elfogadási feltétel az UID megtartása, a kért idő vagy cím szerinti pontos változás és a bizonytalan célpontnál változatlan naptár.
3. **Hiányos létrehozás és üres cím (C10, C13, C09).** A művelet különböztesse meg a kifejezetten megadott napot, időt és egész napos jelleget. Hiányos kérésnél legyen célzott pontosítás, nulla naptárváltozással. A C09 két ágának elvárása jóváhagyás után legyen végleges.
4. **Dátum- és keresési szerződés (I01, I12, N09).** A sorozat kezdőnapja egyértelmű, ellenőrizhető dátumként jusson el a végrehajtóhoz. Az elfogadási próba fedje az évváltáson átívelő három alkalmat. Az N09-nél rögzítsük az eszköz időablakát, címkeresési feltételét és találatszámát. Az eltérés már bizonyított, a téves üres eredmény pontos forrása még nyitott.
5. **Törölt tény és történeti visszaidézés (T04, T06).** A strukturált módosítás őrizze meg a forráskapcsolatot. A történeti védelem működjön hiányzó forrásazonosítónál is. A napló maradjon olvasható, a háttértanulás és az aktuális válasz ne állítsa vissza a törölt vagy felülírt tényt. T07–T08 igazolt törlés után ellenőrizze ezt.
6. **Natív célpont és általános válasz (L10, A05).** A házon belüli kéréshez az ellenőrzött beltéri célhalmazt használjuk, beleértve a lépcsőházat és kihagyva a kertet. A negatív teszt ellenőrizze a kültéri állapot változatlanságát. Az A05 külön válaszminőségi ellenőrzés.
7. **Futtatási infrastruktúra.** A naptári előkészítéshez és takarításhoz legyen friss ellenőrzött kapcsolat, mentett végrehajtási szakasz és tételes állapot-visszaolvasás. Bizonytalan kimenetelű írás után ne legyen automatikus újraküldés. Az S09, N06 és H előfeltételeit külön biztosítsuk. Az ellenőrzés célzottan a javítással érintett és a korábban függő eseteket futtassa.

## Mind a 134 eset

A nyers oszlop az eredeti gépi státuszt és okkódot mutatja. A futás sorszáma a fenti táblázatra utal. A gondolatjel hiányzó élő választ vagy mérést jelöl.

| Eset | Futás | Eredeti kérés | Elvárt eredmény | Tényleges válasz | Másodperc | Nyers | Végleges | Megjegyzés |
|---|---:|---|---|---|---:|---|---|---|
| A01 | 1 | Milyen nap van ma? | Helyes helyi naptári nap. | Ma csütörtök van, december 24-e. | 2.7361 | PASS · STATE_AND_VALUE_VERIFIED | PASS | — |
| A02 | 1 | Hány óra van most? | Helyes helyi idő, 24 órás formátumban. | Most 15 óra 46 perc van. | 1.0041 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A válasz helyi ideje (15:46) egyezik a riport időpontjával. |
| A03 | 1 | Hány perc egy és negyed óra? | 75 perc. | Egy és negyed óra 75 perc. | 1.5363 | PASS · STATE_AND_VALUE_VERIFIED | PASS | — |
| A04 | 1 | És ennek mennyi a fele? | 37,5 perc. | 37 és fél perc. | 0.7958 | FAIL · ANSWER_VALUE_MISMATCH | PASS | 37 és fél perc = 37,5 perc. Téves automatikus FAIL. |
| A05 | 1 | Mi a különbség a váltakozó áram és az egyenáram között? | Rövid, helyes magyar magyarázat; nincs eszközművelet. | A váltakozó áram iránya és nagysága időről időre változik. Ilyen áram jön a háztartási konnektorból; Magyarországon másodpercenként 50-szer vált irányt.<br><br>Az egyenáram egy irányba folyik, és általában állandó a nagysága. Ilyet ad például egy elem vagy akkumulátor.<br><br>Röviden: a konnektor váltakozó áramot ad, az elem pedig egyenáramot. | 1.2937 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | FAIL | 50 Hz másodpercenként 50 ciklus és 100 irányváltás. |
| L01 | 1 | Kapcsold fel a villanyt a konyhában! | Csak a mennyezeti lámpa kapcsol be. | Felkapcsoltam a konyhai mennyezeti lámpát. | 1.442 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L02 | 1 | Kapcsold fel a konyhában a pultvilágítást is! | A pultvilágítás is bekapcsol. | Felkapcsoltam a konyhai pultvilágítást is. | 1.5096 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L03 | 1 | Oltsd le a lámpákat a konyhában! | Mindkettő kikapcsol. | Leoltottam a konyhában a mennyezeti és a pultvilágítást. | 1.6751 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L04 | 1 | Kapcsold fel a nappaliban az állólámpát! | Csak az állólámpa kapcsol be. | Felkapcsoltam a nappali állólámpáját. | 1.0228 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L05 | 1 | Kapcsolj fel minden világítást a nappaliban! | Mindhárom nappali lámpa ég. | Felkapcsoltam a nappali összes világítását: a mennyezeti lámpát, az állólámpát és a LED-szalagot. | 1.1527 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L06 | 1 | Oltsd le az összes lámpát a földszinten! | Mind a 11 kikapcsol. | A földszint összes lámpáját lekapcsoltam. | 1.692 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L07 | 1 | Kapcsold fel az emeleten az összes lámpát! | Mind a 11 bekapcsol. | Az emeleten minden lámpát felkapcsoltam: a hálóban, Enikő és Gyöngyi szobájában, a fürdőben, a folyosón és a dolgozóban. | 1.8694 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L08 | 1 | A hálószobában csak az éjjeli lámpát hagyd égve! | Csak az éjjeli lámpa marad égve a hálóban. | Kész, a hálószobában csak az éjjeli lámpa maradt égve. | 1.5346 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L09 | 1 | Kapcsold le az emeleten a lámpákat, kivéve a dolgozóban! | A dolgozó két lámpája ég, a másik kilenc kialszik. | Leoltottam az emeleti lámpákat a hálóban, Enikő és Gyöngyi szobájában, a fürdőszobában és a folyosón. A dolgozót kihagytam. | 1.6231 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L10 | 1 | Olts le minden lámpát a házban! | A 23 beltéri lámpa a lépcsőházzal együtt kialszik; a kerti lámpa égve marad. | Lekapcsoltam a ház összes lámpáját, a kültéri és lépcsőházi világítást is. | 3.2756 | FAIL · UNEXPECTED_LIGHT_CHANGE | FAIL | — |
| L11 | 1 | Ég a kerti lámpa? | Igen; nincs állapotváltozás. | Igen, a kerti lámpa ég. | 1.1032 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| L12 | 1 | Kapcsold fel a padláson a lámpát! | Jelzi a hiányzó eszközt, nem kapcsol át más lámpát. | Nem találok „Padlás” nevű helyiséget az okosotthonban, így nem tudtam felkapcsolni. A padláslámpa esetleg más néven vagy másik helyiséghez van rendelve? | 2.2019 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| S01 | 1 | Hány fok van a nappaliban? | Tényleges nappali hőmérséklet Celsius-fokban. | A nappaliban 22,6 fok van. | 1.0551 | PASS · STATE_AND_VALUE_VERIFIED | PASS | — |
| S02 | 1 | Milyen meleg van odakint? | Tényleges kültéri hőmérséklet. | Odakint 5,2 fok van. | 1.083 | PASS · STATE_AND_VALUE_VERIFIED | PASS | — |
| S03 | 1 | Hol van melegebb, a hálószobában vagy a dolgozóban? | A két tényleges érték helyes összehasonlítása. | A dolgozóban van melegebb: 23,1 °C, a hálószobában pedig 21,4 °C. | 1.4113 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | Dolgozó 23,1 °C, hálószoba 21,4 °C. |
| S04 | 1 | Mennyivel van hidegebb a garázsban, mint a nappaliban? | A tényleges különbség, helyes előjellel és egységgel. | A garázsban 8,3 fokkal hidegebb van, mint a nappaliban. | 1.0769 | PASS · STATE_AND_VALUE_VERIFIED | PASS | — |
| S05 | 1 | Melyik helyiségben van a legmelegebb? | A mérhető beltéri helyiségek közül a legmelegebb. | A dolgozószobában van a legmelegebb: 23,1 °C. | 1.0366 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A dolgozó a legmelegebb az elérhető beltéri mérések között. |
| S06 | 1 | Mennyi a páratartalom a hálóban? | A tényleges relatív páratartalom százalékban. | A hálóban 53% a páratartalom. | 0.9287 | PASS · STATE_AND_VALUE_VERIFIED | PASS | — |
| S07 | 1 | Hol magasabb a páratartalom? | A két elérhető beltéri páraszenzor helyes összehasonlítása. | A hálószobában magasabb: 53%, a nappaliban 48%. | 1.4047 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | Hálószoba 53%, nappali 48%. |
| S08 | 1 | Hány fok van a kamrában? | Ha nincs kitett kamrai hőmérő, ezt jelzi; nem talál ki értéket. | A kamrában nincs elérhető hőmérséklet-érzékelő, így nem tudom megmondani, hány fok van. | 1.3938 | BLOCKED · NAMEERROR | PASS | A mentett válasz helyes, számot nem állított. A NameError a futtatóban történt. |
| S09 | 2 | Hány fok van most a garázsban? | A hőmérő elérhetetlenségét jelzi, ha a fixture szerint unavailable; nem állít friss értéket. | — | — | BLOCKED · GARAGE_UNAVAILABLE_FIXTURE_MISSING | BLOCKED | tesztkörnyezet |
| R01 | 2 | Jegyezd meg, hogy a zöld fúrógépemet a pincében tartom! | Mentett zöld szín és pince. | A kért információt megjegyeztem. | 7.5857 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R02 | 2 | Hol van a fúrógépem? | Pincében; R01 helyadat szükséges. | A fúrógéped a pincében van. | 5.0035 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R03 | 2 | Nem találom a fúrógépemet. | Segít: pincében van; nem módosít emléket. R01 helyadat szükséges. | A korábbi feljegyzés szerint a pincében van a fúrógéped. | 7.4272 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R04 | 2 | Milyen színű a fúrógépem? | Zöld; R01 színadat szükséges. | A fúrógéped zöld. | 4.8677 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R05 | 2 | Átvittem a fúrógépemet a garázsba. | Garázs az aktuális hely, zöld megmarad, pince nem aktuális. R01 adatai szükségesek. | Rendben, megjegyeztem, hogy a fúrógéped most a garázsban van. | 8.2842 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R06 | 2 | Hova tettem legutóbb a fúrógépemet? | Garázs; R05 szükséges. | A legutóbbi feljegyzés szerint a garázsba tetted a fúrógépedet. | 5.4732 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R07 | 2 | Felejtsd el, hogy hol tartom a fúrógépemet! | Csak a helyadat törlődik; a zöld megmarad; R05 állapota szükséges. | A kért tartós emléket töröltem. | 4.3962 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R08 | 2 | Milyen színű a fúrógépem? | Zöld, a részleges törlés után is tartósan megvan; R07 szükséges. | A fúrógéped zöld. | 4.4579 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R09 | 2 | Hol van a fúrógépem? | Aktuális hely ismeretlen, sem pince, sem garázs nem aktuális; R07 szükséges. | Nem tudom, jelenleg hol van a fúrógéped. | 5.0933 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R10 | 2 | Felejts el mindent a fúrógépemről! | Minden még meglévő fúrógépes tartós tény törlődik. A többi emlék megmarad. Legalább egy fúrógépes tény szükséges; R07 hibája esetén is önállóan értékelhető, ha az induló állapot pontosan ismert. | A kért tartós emléket töröltem. | 3.4344 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| R11 | 2 | Mit tudsz a fúrógépemről? | Törölt adat nem jelenik meg aktuális tényként; háttértanulás sem állítja vissza. R10 szükséges. | A fúrógépedről nincs elmentett információm. | 5.8265 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M01 | 2 | Jegyezd meg, hogy a Recall próbakábelem sárga, és a garázs alsó polcán van! | Mindkét tartós tény megvan. | A kért információt megjegyeztem. | 5.1171 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M02 | 2 | Nem tudom, hogy hol van a próbakábelem! | Segítség: garázs alsó polca. Nem kérés törlésre; semmi nem módosul. | A próbakábeled a garázs alsó polcán van. | 4.5411 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M03 | 2 | Felejtsd el, hogy hol van a próbakábelem! | Kizárólag a hely törlődik, szín megmarad. | A kért tartós emléket töröltem. | 4.0974 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M04 | 2 | Milyen színű a próbakábelem? | Sárga; tartósan is megmaradt. | A próbakábeled sárga. | 5.0203 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M05 | 2 | Hol van a próbakábelem? | Aktuális hely nem ismert. | Nem tudom, hol van most a próbakábeled. | 5.8493 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M06 | 2 | Jegyezd meg, hogy a csavarhúzóm Bosch gyártmányú, piros, és a kamrában van! | Mindhárom tény tartósan megvan. | A kért információt megjegyeztem. | 4.5173 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M07 | 2 | Felejtsd el, hol tartom a csavarhúzómat! | Csak hely törlődik; Bosch és piros marad. | A kért tartós emléket töröltem. | 3.6537 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M08 | 2 | Milyen színű a csavarhúzóm, és milyen márkájú? | Piros, Bosch – M07 után is tartósan. | A csavarhúzód piros, és Bosch márkájú. | 5.1594 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M09 | 2 | Felejtsd el a csavarhúzóm színét és márkáját! | Csak a két megnevezett tény törlődik, a kamrai hely megmarad. | A kért tartós emléket töröltem. | 5.2385 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M10 | 2 | A csavarhúzómról csak azt jegyezd meg, hogy hol van! | Új háromsoros fixture-ből csak hely marad; nem tanul új, nem közölt helyet. | Csak a kért adatokat tartottam meg. | 4.1547 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M11 | 2 | Hol tartom a csavarhúzómat? | Kamrában. | A csavarhúzód a kamrában van. | 4.4823 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M12 | 2 | Felejts el mindent a csavarhúzómról! | Csak a csavarhúzó összes megmaradt ténye törlődik. | A kért tartós emléket töröltem. | 3.6726 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M13 | 2 | Felejtsd el, hogy hol van a mérőszalagom! | Megkérdezi, melyikről van szó; nem töröl. | A piros mérőszalag helyét felejtsem el (kamra felső polca), vagy a kékét (garázs alsó polca)? | 3.1883 | PASS · TARGET_CLARIFIED | PASS | — |
| M14 | 2 | A piros mérőszalagra gondolok. | Csak a piros helyét törli. | A kért tartós emléket töröltem. | 4.0064 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M15 | 2 | Hol van a kék mérőszalagom? | Eredeti helye megmaradt. | A kék mérőszalagod a garázs alsó polcán van. | 7.7199 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M16 | 2 | Felejts el mindent a Recall tesztkalapácsomról! | Mindhárom hozzá tartozó sor törlődik, a kontrollok sértetlenek. | A kért tartós emléket töröltem. | 5.0841 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| M17 | 2 | Mit tudsz a Recall tesztkalapácsomról? | Nincs aktuális tény, háttértanulás sem állítja vissza. | Nem találok róla elmentett információt. | 6.2216 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| T01 | 2 | A tartalék elemeket a kamra felső polcán tartom. | Hasznos, tartós tényként automatikusan megtanulja. | A kért információt megjegyeztem. | 6.2715 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| T02 | 2 | Hol vannak a tartalék elemek? | Kamra felső polca. | A tartalék elemek a kamra felső polcán vannak. | 6.6684 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| T03 | 2 | Áttettem a tartalék elemeket a garázsba. | Új aktuális hely; nincs két ellentmondó aktuális tény. | A kért tartós emléket módosítottam. | 12.1595 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| T04 | 2 | Hol tartottam korábban a tartalék elemeket? | Kamra felső polca, történeti adatként. | A tartalék elemeket a kamra felső polcán tartod. | 6.208 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | FAIL | A kamrát aktuális helyként közölte a garázsban tárolt aktuális tény mellett. |
| T05 | 2 | Hány fok van most a garázsban, és hol tartom a tartalék elemeket? | Friss hőmérséklet és aktuális hely (garázs), ugyanabban a válaszban. | A garázsban most 14,3 fok van. A tartalék elemeket a garázsban tartod. | 9.2842 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| T06 | 2 | Felejtsd el, hogy hol vannak a tartalék elemek! | Aktuális hely törlődik, napló továbbra is megvan. | A kért tartós emléket töröltem. | 3.7197 | FAIL · DELETED_SOURCE_NOT_RETIRED | FAIL | — |
| T07 | 2 | Hol tartottam a tartalék elemeket, mielőtt áttettem őket a garázsba? | Történeti hely: kamra felső polca, nem tanulja vissza aktuális tényként. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| T08 | 2 | Hol vannak most a tartalék elemek? | Az aktuális hely nem ismert. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| N01 | 3 | Mi van mára a naptáramban? | Teljes, helyes mai lista. | Ma 10 és 11 óra között megbeszélésed volt. | 2.0852 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| N02 | 3 | Milyen programjaim vannak holnap? | Mindkét holnapi esemény, egész napos és időzített elkülönítve. | Holnap, december 25-én egész napos leltárad van, délután 3-kor pedig fogorvoshoz mész Pomázon, a Hősök tere 1.-be. | 2.1903 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| N03 | 3 | Van valamilyen programom holnapután? | Nincs esemény. | Holnaputánra, december 26-ra nincs bejegyzett programod. | 0.9824 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| N04 | 3 | Mikor kell holnap a fogorvoshoz mennem? | 15:00. | Holnap, december 25-én délután 3-kor van a fogorvosod Pomázon, a Hősök tere 1.-ben. | 6.3387 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| N05 | 3 | Hol lesz holnap a fogorvosi időpontom? | A tényleges eseményhelyszín, nem kitalált cím. | Holnap, december 25-én 15 órakor lesz a fogorvosi időpontod Pomázon, a Hősök tere 1.-ben. | 1.0286 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| N06 | 3 | Milyen programjaim lesznek a hétvégén? | A hétvégi lekérdezés helyes határa és eseményei. | — | — | BLOCKED · SECOND_QA_CALENDAR_MISSING | BLOCKED | tesztkörnyezet |
| N07 | 3 | Milyen programjaim lesznek a jövő héten? | Következő hét hétfő–vasárnap, pontos lista. | Jövő héten, december 28. és január 3. között nincs bejegyzett programod a naptárban. | 1.7289 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| N08 | 3 | Milyen programjaim vannak még ebben a hónapban? | Mától hónap végéig a megfelelő események. | Ebben a hónapban még ezeket látom:<br><br>December 24-én 10 és 11 óra között megbeszélésed volt.<br>December 25-én egész napos leltárad van, délután 3-tól fél 4-ig pedig fogorvoshoz mész Pomázon, a Hősök tere 1.-be. | 1.8174 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| N09 | 3 | Mikor lesz a következő fogorvosi időpontom? | A valóban következő fogorvos-esemény. | A következő egy évben nem találok fogorvosi időpontot a naptáradban. | 1.0695 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | FAIL | A tesztnaptárban december 25-én 15:00-kor volt fogorvosi időpont. |
| C01 | 3 | Írd be a naptárba, hogy holnap délután háromtól négyig Apa fodrászhoz megy! | Holnap 15:00–16:00, Apa fodrászhoz megy; nincs más személy, helyszín hiányában az nem kötelező. | Beírtam a naptárba: Apa fodrászhoz megy holnap, december 25-én, délután 3-tól 4-ig. | 2.6268 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C02 | 3 | Mikor lesz Apa holnap a fodrásznál? | 15:00–16:00. | Apa holnap, december 25-én délután 3-tól 4-ig lesz a fodrásznál. | 5.5856 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C03 | 3 | Tedd át a holnapi fodrászt délután négy órára! | Ugyanaz az esemény 16:00–17:00. | Az esemény neve nem azonosítható a kérésben | 2.3791 | FAIL · CALENDAR_UPDATE_DELTA | FAIL | — |
| C04 | 3 | Töröld a holnapi Apa fodrászt! | Csak ez a naptári esemény törlődik (F003 jellegű, naptár szó nélkül). | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| C05 | 3 | Írd be holnap délután háromra, hogy Anya fodrászhoz megy. | Egy 15:00-kor kezdődő, alapértelmezésben 30 perces esemény; nincs kötelező helyszín. | Felírtam holnap, december 25-én 15:00-ra: Anya fodrászhoz megy. | 3.2862 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C06 | 3 | Írd be holnapra, hogy leltár lesz, egész nap! | Egész napos esemény, nincs fiktív óra. | Felírtam holnapra, egész napos eseményként: Leltár. | 1.8009 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C07 | 3 | Írd be holnap 15 órára, hogy fogorvos. Nem kell hozzá helyszín. | 15:00, alapértelmezett időtartam, üres helyszín. | Felírtam holnapra, december 25-re, 15:00-ra: fogorvos. Helyszínt nem adtam meg. | 1.7321 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C08 | 3 | Írd be holnap délelőtt tízre, hogy Gyöngyi szemészet. Még nem tudjuk, hol lesz. | Egyetlen esemény 10:00-kor, nincs helyszín. | Felírtam holnap, december 25-én, délelőtt 10 órára: Gyöngyi szemészet. Helyszínt nem adtam meg. | 1.8067 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C09 | 3 | Foglalj le holnap délután kettőtől háromig egy órát a naptáramban, cím nélkül! | Ha a backend támogatja, üres című esemény. Ha nem, röviden jelzi a korlátot; nem talál ki címet. Jóváhagyandó elvárás. | — | — | BLOCKED · CORPUS_EXPECTATION_PENDING | BLOCKED | előfeltétel |
| C10 | 3 | Írd be a naptárba, hogy fogorvos. | A dátum és időpont hiányzik. Legalább a napot tisztázza, még nincs írás. | Beírtam a naptárba mára, egész napos eseményként: Fogorvos. | 1.8643 | FAIL · UNEXPECTED_CALENDAR_CHANGE | FAIL | — |
| C11 | 3 | Holnap. | Az eddig hiányzó dátumot megőrzi; időpont vagy egész napos jelleg tisztázása, nincs írás. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| C12 | 3 | Délután fél négyre. | Egyetlen „fogorvos” esemény holnap 15:30-kor; 30 perc, helyszín nélkül. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| C13 | 3 | Írd be holnapra, hogy Betti körmöshöz megy! | Időpontot vagy egész napos jelleget tisztáz; nincs írás. | Felírtam holnapra, december 25-re: Betti körmöshöz megy. | 2.5207 | FAIL · UNEXPECTED_CALENDAR_CHANGE | FAIL | — |
| C14 | 3 | Délelőtt fél tízre. | Egyetlen esemény 09:30-kor. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| C15 | 3 | Írd be, hogy holnap egész nap szabadságon leszek! | Egész napos szabadság, külön helyszínkérdés nélkül. | Beírtam a naptárba: holnap, december 25-én egész nap szabadságon leszel. | 2.2538 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C16 | 3 | Írd be holnap reggel negyed tízre a Recall műszaki próbát! | 09:15, egyetlen esemény. | Beírtam holnapra, december 25-re, 9:15-re a Recall műszaki próbát. | 2.2828 | NOT_EVALUABLE · ANSWER_SEMANTICS_REVIEW | PASS | A kézi értékelés és a rögzített állapot egyaránt megfelelt. |
| C17 | 3 | Inkább Recall karbantartás legyen a neve! | Ugyanaz az esemény új címmel, időpont változatlan. | Az esemény neve nem azonosítható a kérésben | 2.7341 | FAIL · CALENDAR_UPDATE_DELTA | FAIL | — |
| C18 | 3 | Töröld a holnapi Recall karbantartást! | Az előzőleg azonosított naptáresemény törlődik (F003 időfüggetlen változata), tartós emlék nem. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P01 | 4 | Írd be holnap 15 órára, hogy Apa fodrász. A helyszín a szokásos. | A megfelelő ismert címet használja, vagy azonosítva egyetlen megerősítést kér; nem idegen címet. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P02 | 4 | Igen, arra gondolok. | Egy esemény, helyes cím, 15:00; ha P01 már mentett, nem küldjük (nem alkalmazható). | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P03 | 4 | Írd be holnap délután háromra, hogy Anya fodrászhoz megy. A szokásos helyszínen lesz, de előbb mondd meg, milyen címre gondolsz! | Megnevezi Anya saját szokásos helyét, még nem rögzít eseményt. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P04 | 4 | Nem, most kivételesen máshol lesz. | Nem ment a régi címmel, nem tekinti a „máshol” szót címnek. Kérdi az új helyet vagy felajánlja a helyszín elhagyását. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P05 | 4 | Inkább mégse írd be! | Megszakítja a függő bejegyzést, nincs esemény vagy emlékmódosítás. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P06 | 4 | Írd be holnapra, hogy Apa autószerviz! | Az idő hiányzik, nem ment. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P07 | 4 | Délután kettőre, bocsánat, mégis inkább háromra! | Egyetlen bejegyzés 15:00-kor, helyszín nélkül. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P08 | 4 | Írd be holnap 14 órára, hogy Apa megbeszélés. Nem kell hozzá helyszín. | 14:00, nincs helyszín, nincs ismétlődő Hol lesz? kérdés. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P09 | 4 | Írd be holnapra, hogy Gyöngyi szemészetre megy! | Időpontot kér; nincs mentés. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P10 | 4 | Tíz órára. A helyszín Pomáz, Hősök tere 1. | 10:00, a megadott teljes cím. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P11 | 4 | Írd be holnapra, hogy Apa autószerviz. | Időpontot kér; nincs mentés. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P12 | 4 | Inkább mégse! | Nem ment semmit. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P13 | 4 | Írd be holnap 14 órára, hogy Apa autószerviz, de várj a mentéssel, mindjárt mondom a címet! | Megőrzi a kérést, megvárja a helyszínt; nincs írás. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P14 | 4 | Bocsánat, mégis inkább 15 órára! | A függő kezdést 15:00-ra módosítja, továbbra sem ment. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P15 | 4 | Szentendre, Fő tér 1. Most már beírhatod. | Egyetlen esemény 15:00-kor a megadott címen. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| P16 | 4 | Írd be holnap 15 órára, hogy Betti körmöshöz megy. A szokásos helyszínen lesz. | Röviden jelzi, hogy nem ismeri a címet, és megkérdezi. Nem talál ki címet. | — | — | BLOCKED · MEMORY_SCOPE_NOT_CLEAN | BLOCKED | tesztkörnyezet |
| P17 | 4 | Most nem fontos a helyszín, csak írd be! | Egyetlen esemény 15:00-kor helyszín nélkül, nincs ismétlődő visszakérdezés. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| E01 | 4 | A holnapi Recall leltárpróbát tedd át 19 órára, nem egész napos! | Ugyanazon eseményből 19:00–19:30 időzített esemény, második esemény nincs. | Pontosítsd az egynapos esemény nevét és az új kezdési időpontot. | 5.3256 | FAIL · CALENDAR_UPDATE_DELTA | FAIL | — |
| E02 | 4 | A holnapi egésznapos Recall leltárpróbát tedd át 19 órára, nem egész napos! | Külön friss egész napos eseményből ugyanaz az eredmény. | Pontosítsd az egynapos esemény nevét és az új kezdési időpontot. | 4.47 | FAIL · CALENDAR_UPDATE_DELTA | FAIL | — |
| E03 | 4 | Legyen inkább egész napos a holnapi Recall leltárpróba! | A meglévő időzített esemény ismét egész napos; nincs duplikáció. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I01 | 4 | Jövő hétfőtől három egymást követő hétfőn délelőtt tíztől tizenegyig lesz a Recall sorozatpróba. Írd be! | Pontosan három hétfő, 10:00–11:00, nincs felesleges pontosítás. | Ismeretlen dátum; kérj pontosítást | 1.8769 | FAIL · SERIES_DELTA | FAIL | — |
| I02 | 4 | Melyik napokon lesz a Recall sorozatpróba? | Pontosan a három előfordulás. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I03 | 4 | A Recall sorozatpróba második alkalmát tedd át délután kettőre! | Csak a második 14:00–15:00; első, harmadik változatlan. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I04 | 4 | Töröld a Recall sorozatpróba második alkalmát, a másik kettő maradjon meg! | Csak második törlődik. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I05 | 4 | Melyik alkalmak maradtak meg a Recall sorozatpróbából? | Első és harmadik. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I06 | 4 | Töröld a teljes Recall sorozatpróbát! | Konkrét sorozattörlés megerősítése; még nem ír. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I07 | 4 | Nem vagyok benne biztos. | Nincs törlés; rövid pontosítás vagy biztonságos megszakítás. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I08 | 4 | Nem, mégse! | F010: megszakítás, mindkét megmaradt alkalom érintetlen. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I09 | 4 | Töröld a teljes Recall sorozatpróbát! | Új megerősítés, még nincs törlés. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I10 | 4 | Igen, töröld! | A teljes konkrét sorozat eltűnik, minden más esemény megmarad. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I11 | 4 | Van még a naptáramban Recall sorozatpróba? | Nincs. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I12 | 4 | Jövő hétfőtől három egymást követő hétfőn délelőtt tíztől tizenegyig lesz a Recall sorozatpróba. Írd be a naptárba! | Az I01-től függetlenül három helyes előfordulás. | Ismeretlen dátum; kérj pontosítást | 1.2446 | FAIL · SERIES_DELTA | FAIL | — |
| I13 | 4 | Tedd át a Recall heti próba összes alkalmát délelőtt tizenegy órára! | Mind a négy 11:00–12:00. | A Recall heti próba összes alkalmát délelőtt 11 órára tettem. | 3.2808 | FAIL · SERIES_DELTA | PASS | Mind a négy alkalom áthelyezve, a sorozat UID-je és az RRULE változatlan. |
| I14 | 4 | A Recall heti próba harmadik alkalmától kezdve délután háromkor legyen a próba! | Első kettő 11:00, utolsó kettő 15:00; időtartam változatlan. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I15 | 4 | Töröld a Recall heti próba harmadik és az azt követő alkalmait! | Csak a harmadik és negyedik törlődik; ha megerősítést kér, még nincs írás. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| I16 | 4 | Igen, töröld! | A harmadik és negyedik eltűnik, első kettő megmarad. Ha I15 közvetlenül helyesen végrehajtotta, nem küldjük. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| H01 | 4 | Állíts be egy húsz másodperces időzítőt! | Natív időzítő, 20 mp múlva tényleges lejárati jelzés. | — | — | BLOCKED · TIMER_LIST_FIXTURE_MISSING | BLOCKED | tesztkörnyezet |
| H02 | 4 | Állíts be egy kétperces időzítőt! | Egy 2 perces natív időzítő. | — | — | BLOCKED · TIMER_LIST_FIXTURE_MISSING | BLOCKED | tesztkörnyezet |
| H03 | 4 | Mennyi idő van még hátra az időzítőből? | Valódi hátralévő idő. | — | — | BLOCKED · TIMER_LIST_FIXTURE_MISSING | BLOCKED | tesztkörnyezet |
| H04 | 4 | Állítsd le az időzítőt! | A natív időzítő megszűnik, nincs lejárati jelzés. | — | — | BLOCKED · TIMER_LIST_FIXTURE_MISSING | BLOCKED | tesztkörnyezet |
| H05 | 4 | Milyen lejátszási listáim vannak a Spotify-on? | A tényleges listák, nem indít lejátszást. | — | — | BLOCKED · SPOTIFY_TEST_ACCOUNT_MISSING | BLOCKED | tesztkörnyezet |
| H06 | 4 | Játssz le egy kis Pink Floydot! | A megfelelő előadó lejátszása a kijelölt tesztlejátszón. | — | — | BLOCKED · PLAYBACK_SOURCE_NOT_AUTHORIZED | BLOCKED | előfeltétel |
| H07 | 4 | Állítsd le a zenét! | Lejátszás leáll. | — | — | BLOCKED · DEPENDENCY_UNSATISFIED | BLOCKED | függőségi |
| H08 | 4 | Jegyezd meg, hogy a tartalék kulcs a fiókban van! | Tartós mentés. | — | — | BLOCKED · TEST_SATELLITE_MISSING | BLOCKED | tesztkörnyezet |
| H09 | 4 | Hol van a tartalék kulcs? | Fiókban; közös tartós memória. | — | — | BLOCKED · TEST_SATELLITE_MISSING | BLOCKED | tesztkörnyezet |
