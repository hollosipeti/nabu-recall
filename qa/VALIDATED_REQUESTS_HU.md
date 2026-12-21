# Validált magyar kérések és visszatérő hibák

**Egyetlen nyilvántartás:** [validated_requests.json](validated_requests.json). Ez a fejlesztési tesztadatbázis, nem a HA éles tartós memóriája, nem prompt, nem kulcsszólista és nem futásidejű nyelvértelmezési szabály.

## Kérések felvétele

- A tulajdonos állítja össze és hagyja jóvá az alap, hétköznapi magyar kéréssort. Amíg ez nem érkezik meg, nem találunk ki helyette jóváhagyott mondatokat. Jóváhagyott kérés: `Q001`, `Q002` stb., `wording_status: owner_approved`. Ha már létező hibaesetet hagy jóvá, ugyanaz az F-azonosító marad, csak a megfogalmazás státusza változik.
- **Minden tulajdonos által jelzett sikertelen kérés** azonnal bekerül az adatbázisba, még a javítás előtt, `F001`, `F002` stb. azonosítóval. Az eredeti mondatot nem javítjuk át a kód kedvéért. Az azonos mondat és azonos előfeltétel ismételt hibájához új megfigyelést fűzünk, nem veszítjük el a történetét.
- A fejlesztő által reprodukált további hiba is bekerül, a bizonyíték típusával megjelölve. A tulajdonosi jóváhagyás nélküli mondat nem lesz automatikusan az alap kérdéssor része.
- A hibásan megtervezett tesztet külön `X001` stb. azonosítóval, `invalid_test` státusszal tartjuk nyilván, nem termékhibaként. Javított mondat csak külön tulajdonosi jóváhagyással válik alaptesztté.
- Nincs éles hangnapló-exportálás vagy automatikus HA-gyűjtés. A tulajdonos jelzi a hibákat; a fejlesztés során külön felszólítás nélkül felvesszük a jelentett kérést. Csak mesterséges, anonimizált teszttartalom kerülhet GitHubra; szükséges anonimizálást jelölni kell, valós személyes címet, azonosítót, titkot és nyers éles beszélgetési naplót nem commitolunk.

## Adatmodell

| Mező | Jelentés |
| --- | --- |
| `id` | Stabil azonosító; nem változik javításkor. Q: jóváhagyott alap; F: hiba-regresszió; X: kizárt teszt. |
| `wording_status` | `owner_approved`, `reported`, `invalid_test`. A megfogalmazás elfogadása **nem** PASS. |
| `kind` | `normal`: önmagában teljes kérés; `dialogue`: szükséges előzmény vagy visszakérdezés; `safety`: tiltás vagy biztonsági eset. |
| `setup` | A teszthez szükséges induló állapot, időzóna/dátum, vagy párbeszéd-kontextus. |
| `turns` | Sorrendben az eredeti kérés és az elvárt eredmény; több forduló is leírható. |
| `observations` | Dátum, bizonyíték típusa, APP/integráció verzió, forduló, eredmény, próbálkozásszám és rövid tényszerű megfigyelés. Üres lista: még nincs mérés. |

`owner_live_report` = a tulajdonos tényleges HA-tesztje; `local_reproduction` = helyi programteszt (lehet szimulált modell/eszköz). A kettő nem cserélhető fel. PASS csak a megfelelő előfeltétel és tényleges elvárt eredmény ellenőrzésével; egy puszta visszaigazolás nem bizonyít írást. Egy megismételt siker nem törli az előző hibát, és az automatizált PASS nem igazolja az élő javulást.

## Javítási és kiadási rend

1. Rögzítjük a hibát a közös adatbázisba, az eredeti kérés megtartásával. Ha a pontos előfeltétel vagy eredmény nem ismert, ezt jelöljük, nem találjuk ki.
2. Reprodukáljuk az azonosítójához kapcsolódó hibát. A normál megfogalmazást nem kényszerítjük másik mondatra azért, hogy PASS legyen.
3. Javítjuk a működést; előbb az adott eset, aztán a teljes korábbi regresszió fut. A nyelvi adatbázis nem etetendő be a futó asszisztens promptjába.
4. Új megfigyelést fűzünk hozzá az ellenőrzött verzióval és a tényleges eredménnyel. A hibaeset **javítás után is megmarad**; a következő kiadások kötelező regressziós körébe tartozik, ha alkalmazható. A blokkolt, nem futtatott eset nem PASS.
5. A registry szerkezeti érvényességét a `tests/test_validated_requests.py` ellenőrzi. Ez nem hajt végre HA-parancsokat, nem mér AI-t, és nem tesz automatikusan éles elfogadási állítást.

A korábbi szintetikus és REST QA-eszközök továbbra is külön léteznek. Ez a természetes, közösen gondozott kérésadatbázis nem helyettesíti a determinisztikus teszteket vagy a tulajdonosi élő ellenőrzést.
