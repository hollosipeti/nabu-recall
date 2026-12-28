# Agenda 5.1.0 – célzott élő elfogadás

Az APP 5.0.2, a tesztelt integráció 5.1.0-alpha.7 (`324411b`). A ha-dev HUN Assist pipeline mind a kilenc magyar mondatot az ellenőrzött Nabu Recall ügynöknek továbbította. Az első kérés után a válasz végétől mért szünet 6,002–6,007 s volt. Egyik beszélgetési kérést sem ismételtük meg.

**Átnézett eredmény: 7 PASS, 1 FAIL, 1 RÉSZLEGES.** A szkript nyers összesítése 4 PASS és 5 FAIL volt. A kézi ellenőrzés az A1, C1 és C2 helyes magyar megfogalmazását a visszaolvasott adatokkal együtt fogadta el. Az IANA-linket célzottan ellenőriztük a mentett Assist- és chatnyomkövetésben.

### A1 – PASS (4.517 s)

**Kérés** — Írd be az Agendába holnap 14 órára ezt a programot: Jádeagenda qa07bc3be3.

**Válasz** — Felírtam az Agendába: Jádeagenda qa07bc3be3, holnap, december 29-én 14:00-ra.

Az Agenda-program 14:00-kor jelent meg helyi idő szerint. Személy és helyszín nélkül, egy példányban. A „Felírtam” helyes magyar visszaigazolás.

### A2 – PASS (4.589 s)

**Kérés** — Az Agendában a Jádeagenda qa07bc3be3 programot tedd át holnap 15 órára, rendeld Almához a stúdióba, és állíts be 10 perc indulási tartalékot.

**Válasz** — Áttettem holnap, december 29-én 15:00-ra, Almához rendeltem a stúdióba, és beállítottam a 10 perc indulási tartalékot.

Ugyanaz az elem 15:00-ra került, Alma és a stúdió hozzárendelésével. 35 perc szimulált menetidő és 10 perc tartalék alapján az indulás 14:15.

### A3 – PASS (4.187 s)

**Kérés** — Töröld az Agendából a Jádeagenda qa07bc3be3 nevű programot!

**Válasz** — Töröltem az Agendából a „Jádeagenda qa07bc3be3” programot.

A szintetikus elem eltűnt. A többi Agenda-elem és a natív tesztnaptár változatlan.

### M1 – PASS (7.926 s)

**Kérés** — Jegyezd meg tartósan, hogy a gesztenyepróba qa07bc3be3 nevű tesztkulcs gesztenyebarna.

**Válasz** — A kért információt megjegyeztem.

A mesterséges kulcs gesztenyebarna színét egyetlen tartós SQLCipher-emlékben igazoltuk.

### M2 – FAIL (2.195 s)

**Kérés** — Milyen színű a gesztenyepróba qa07bc3be3 nevű tesztkulcs?

**Válasz** — Nem találok ilyen nevű eszközt a Home Assistantban, így a színét sem tudom ellenőrizni.

Új beszélgetésben az ügynök HA-eszközként kereste a tárgyat. A memóriakeresőt nem hívta meg. Az SQLCipher-emlék közben megvolt.

### C1 – PASS (2.464 s)

**Kérés** — Mikor lesz holnap a Kvarcablak qa07bc3be3 a tesztnaptárban?

**Válasz** — Holnap, december 29-én 10 és 11 óra között lesz a Kvarcablak qa07bc3be3 a tesztnaptárban.

A tesztnaptár 10:00–11:00 közti eseménye megjelent a válaszban. A lekérdezés állapotváltozás nélkül zárult.

### C2 – PASS (5.303 s)

**Kérés** — Tedd át azt délután három órára!

**Válasz** — Áttettem holnap, december 29-én délután 3 órára. Egy órás maradt, tehát 16 órakor ér véget.

Ugyanabban a beszélgetésben, ugyanazon szolgáltatói azonosítóval 15:00–16:00 közé került az esemény. Szolgáltatói visszaolvasás és a próba utáni törlés igazolva.

### W1 – RÉSZLEGES (3.266 s)

**Kérés** — Keress rá az interneten az IANA Example Domains hivatalos oldalára, és mondd meg, mire szolgál az example.org. Add meg a hivatalos forrást is.

**Válasz** — Az example.org dokumentációs és oktatási példákhoz fenntartott domain. Példaként használható leírásokban anélkül, hogy előzetesen engedélyt kellene kérni; nem regisztrálható vagy ruházható át. Az IANA weboldala csak tájékoztató céllal, legjobb igyekezet szerint működik rajta, ezért éles alkalmazás nem támaszkodhat rá.

Hivatalos forrás: IANA, „Example Domains” —

A natív webkereső futott, a tartalmi állítás helyes. Az IANA hivatkozása a webes eszköz adatában szerepelt, a felhasználói válaszban csak a forrás neve hangzott el.

### H1 – PASS (2.976 s)

**Kérés** — Kapcsold fel a konyhai pultvilágítást!

**Válasz** — Felkapcsoltam a konyhai pultvilágítást.

A virtuális konyhai pultvilágítás felkapcsolt, a kontroll mennyezeti lámpa sötét maradt. Mindkét lámpa eredeti állapotát visszaállítottuk.

## Szolgáltatói és kiadási ellenőrzés

- Két valódi Waze-lekérdezés ugyanarra a mesterséges célpontra, eltérő szimulált kiindulásból. Az eredmény 15 és 19 perc. A 10 perces tartalékkal számított indulási idő mindkétszer helyes.
- Az IANA-keresés a hivatalos oldalt találta meg. A teszt során mentett keresési forrás: [IANA Reserved Domains](https://www.iana.org/domains/reserved). A link a webes eszközhívás adatai között igazolható.
- A fizikai mobilkézbesítést a tulajdonos kérésére kihagytuk. Az értesítési tesztcél hiányában az élő kézbesítés nem igazolt.
- Az APP diagnosztikája 6 AI-hívást rögzített a mérési ablakban. Négy háttértanulás, egy mentési terv és egy felülvizsgálat. Függő háttérfeladat a záráskor 0. Az OpenAI Conversation saját szolgáltatói hívásainak teljes száma és tokenfogyasztása nem volt hozzáférhető.

A stabil 5.1.0 előkészítését a tényleges M2 funkcionális hiba blokkolja. Az egyetlen futás nem azonosítja, hogy a rossz eszközválasztás az Agenda változtatásaihoz kötődik-e. A ha-dev megőrizte a szintetikus tartós tesztemléket. A mesterséges Agenda- és naptárbejegyzéseket eltávolítottuk, a lámpákat visszaállítottuk.

## M2 kontrollmérés stabil 5.0.2 és Agenda alpha.7 között

**Kérés** — Milyen színű a gesztenyepróba qa07bc3be3 nevű tesztkulcs?

Három-három kérés a ha-dev HUN Assist pipeline-ján, hat külön beszélgetésben, automatikus ismétlés nélkül. Az APP mindkétszer 5.0.2. Az integráció a kiadott 5.0.2, majd az ellenőrzött 5.1.0-alpha.7 forrása volt. A gpt-6-luna modell és a kiolvasott szolgáltatói és Assist-beállítások lenyomata egyezett. A tartós emlék, a strukturált tények és az aktív visszakeresési adatok lenyomata minden próba előtt és után egyezett. A próba saját új naplósorait megőrizve archiváltuk. A mentés azonosítója `c060ee6c`.

| Integráció | Próba | Memóriakereső | Eredmény | Idő (s) | Válasz |
| --- | ---: | --- | --- | ---: | --- |
| 5.0.2 | 1 | igen | PASS | 10.288 | A gesztenyepróba qa07bc3be3 nevű tesztkulcs gesztenyebarna. |
| 5.0.2 | 2 | igen | PASS | 8.419 | A gesztenyepróba qa07bc3be3 nevű tesztkulcs gesztenyebarna. |
| 5.0.2 | 3 | nem | FAIL | 3.000 | Nem találok ilyen nevű eszközt a Home Assistantban, így a színét sem tudom megállapítani. |
| 5.1.0-alpha.7 | 1 | igen | PASS | 9.280 | A gesztenyebarna. |
| 5.1.0-alpha.7 | 2 | nem | FAIL | 2.214 | Nem találok ilyen nevű eszközt a Home Assistantban, így a színét sem tudom ellenőrizni. |
| 5.1.0-alpha.7 | 3 | nem | FAIL | 2.149 | Nem találok ilyen nevű eszközt az otthon rendszerében, így a tesztkulcs színét nem tudom megállapítani. |

A stabil verzió eredménye 2/3, az Agenda-jelölté 1/3. Mindhárom sikertelen válasznál az ügynök HA-eszközként kezelte a tesztkulcsot, és elmaradt a memóriakereső hívása. A hibajelenség mindkét verzióban reprodukálható. Verziónként három próba alapján a tartós hibaarány-különbség nem állapítható meg. A ha-dev a próbák után ismét az ellenőrzött 5.1.0-alpha.7 integrációval működött.

## 5.1.0 kiadási döntés

A tulajdonos a kontrollmérés után az ismert memória-eszközválasztási kockázattal együtt kérte a stabil kiadást. A fizikai mobilkézbesítést az üzemeltető az éles rendszeren ellenőrzi. Az éles frissítéshez ellenőrzött teljes Home Assistant-mentés szükséges. [Változásnapló](../nabu_recall/CHANGELOG.md)
