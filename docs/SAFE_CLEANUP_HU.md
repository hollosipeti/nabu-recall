# Nabu Recall — biztonsági mentés és naplókarbantartás

**Állapot:** az 5.0.0 alkalmazás biztonsági mentési és karbantartási útmutatója, a korábban bevezetett forgómemória-törlés szabályaival. A HA-integráció külön naptárjavítása nem változtatja meg a mentési és karbantartási eljárást. A diagnosztikai nézetek csak olvasnak; a külön Kézi karbantartás oldalon titkosított naplóarchiválás, visszaállítás és ellenőrzött memóriaösszevonás lehetséges. A visszaállításhoz a korábban elkészített, ellenőrzött HA-mentéseket használd.

## Adatmegőrzési kapu

A meglévő APP repositoryja, slugja (`nabu_recall`), hostname-je, beállításai, adatútja és kulcsa együtt marad. A titkosított SQLCipher 0.6.2 adatbázis a `/data/recall.sqlite3` fájlban van, a hozzá tartozó helyi kulccsal. Az adatbázist és a kulcsot együtt mentsd. Hiányzó vagy hibás kulcs esetén tilos az adatbázist újrainicializálni. Éles adat csak tulajdonosi ellenőrzéssel használható.

Frissítés előtt ellenőrizd a visszaállítható APP- és Core-mentést. Az aktuális MAIN és a külön recovery csatorna monoton verziója őrizze meg a meglévő telepítések frissíthetőségét. A migráció miatt az éles APP törlése vagy másik csatornán újratelepítése tilos. A kötelező, előző kiadáson alapuló SQLCipher-próbát az új konténerben ellenőrizd. [Kiadási kapu](QUALITY_GATE_HU.md#kötelező-kiadási-kapu)

## Fejlesztői kimenetek védelme

Segédprogramból API-kulcs, token, jelszó, teljes konfiguráció, teljes API-válasz vagy VM-konzolpuffer nem kerülhet kimenetbe, naplóba, jelentésbe vagy kivételüzenetbe. Csak előre engedélyezett konfigurációs mezőket olvass és adj vissza. A távoli hibaüzenetet engedélyezett hibakóddal vagy általános hibatípussal helyettesítsd. A mentésfájlok jogosultsága legfeljebb 0600. Ellenőrzéskor csak lenyomatot vagy szűkített állapotot közölj, a kimeneti határt szintetikus titokkal teszteld.

## Forgó memória kézzel kijelölt, VÉGLEGES törlése

A Web UI **Memóriakezelés → Forgó memória – végleges törlés** oldalán külön művelet jelent meg. Ez eltér az alább dokumentált, visszaállítható hiányosnapló-archiválástól: **a kijelölt beszélgetéseket ténylegesen törli a titkosított adatbázisból, nem archiválja, és nem ad hozzá visszavonási lehetőséget**.

Kereshetsz, dátum szerint szűrhetsz, 40 soros oldalakon pipálhatsz, majd teljes előnézetből kétlépcsős jóváhagyással törölhetsz. Az aktív tartós emlék forrásaként hivatkozott, illetve feldolgozatlan sorok védettek. Törlés előtt a rendszer újraellenőrzi minden kijelölt sor épségét és hivatkozását; eltérésnél az egész művelet meghiúsul. A felhasználói adatok nem kerülnek automatikusan kiválasztásra.

Törlés előtt készíts ellenőrzött, konzisztens HA-mentést. A biztonsági mentésekben megmaradhat a korábbi szöveg, ezek életciklusát a Nabu Recall nem kezeli. A törlés SQLite `secure_delete` és WAL-truncate műveletet használ, de **a teljes fájlrendszeres adattörlés garanciáját ez önmagában nem jelenti**. Visszaállítás csak külső, a törlés előtti adatmentésből lehetséges.

## Miért kell külön mentés?

A `/data/recall.sqlite3` SQLCipherrel titkosított adatbázis. A hozzá tartozó
`/data/recall.key` fájl nélkül a másolat nem olvasható. Az API-kulcstárat (`/data/key_vault/openai.sqlite3`) és a hozzá tartozó `/data/key_vault/openai.key` fájlt is együtt kell menteni. A mentés érzékeny adat; régi mentés a migráció előtti Supervisor API-kulcsot is tartalmazhatja. Az aktív SQLite WAL
(`recall.sqlite3-wal`, `recall.sqlite3-shm`) miatt **élő fájlrendszerből a
`recall.sqlite3` egyszerű kimásolása nem konzisztens biztonsági mentés**.

A tartós emlékek `memories.source_turn` mezője hivatkozhat a napló
`turns.id` mezőjére. A 45 napos automatikus lejárat is megszüntethet
ilyen hivatkozásokat, miközben maga az emlék megmarad.

## Biztonságos mentési ellenőrzőlista (kézi)

1. Home Assistant **Beállítások → Rendszer → Biztonsági mentések** felületén
   készíts új, a **Nabu Recall alkalmazást és adatait** is tartalmazó mentést.
   A felület és a mentési opciók HA-verziótól függően eltérhetnek.
2. Ellenőrizd, hogy a mentés elkészült és a fájl elérhető. Ha lehet, őrizd
   meg egy második, helyben biztonságosan tárolt példányban is.
3. Biztosítsd, hogy a mentésben a titkosított `recall.sqlite3` **és**
   a `recall.key` is benne van, továbbá az API-kulcstár és a hozzá tartozó kulcs; a konzisztenciát a támogatott
   HA alkalmazásmentés kezelje. Ne hagyatkozz kizárólag a fájlméretre.
4. Egy elkülönített Home Assistant tesztkörnyezetben végezz visszaállítási
   próbát. Ellenőrizd a napló és az emlékek darabszámát, néhány
   naplóbejegyzést, a titkosított adatbázis olvashatóságát.
   **A mentés létezése önmagában nem bizonyítja a visszaállíthatóságot.**
5. Jegyezd fel az ellenőrzés dátumát, az alkalmazás és az integráció
   verzióját, valamint az alábbi, érzékeny tartalmat nem tartalmazó számokat:
   összes napló, hiányos napló, hivatkozott hiányos napló, tartós emlék.
6. A mentés és a visszaállítási próba megerősítése nélkül **ne kezdj
   tisztítást**, ne ürítsd a táblákat, ne telepítsd újra az alkalmazást.

**Ne töltsd fel** a mentést, a `recall.key` fájlt vagy személyes
beszélgetésrészleteket nyilvános GitHub-repóba vagy hibajegybe.

## Visszaállítás — hiba esetén

A MAIN 5.0.0 frissítéshez ne távolítsd el az APP-ot és ne válts csatornát. A korábbi [4.1.0 → 4.2.0 adatmegőrzési kapu](UPGRADE_410_HU.md) történeti referencia. A proaktív funkciók nem működnek ebben a kiadásban; az ehhez tartozó Core-adatokat is mentsd. A régi main archívuma nem telepítési utasítás.

- Előbb állítsd le a hibás folyamatot; ne futtass további naplótisztítást.
- A Home Assistant támogatott biztonsági mentés-visszaállító felületén
  állítsd vissza a korábban ellenőrzött Nabu Recall alkalmazásadatokat.
- Az adatbázis **és a hozzá tartozó eredeti kulcs** ugyanabból a
  mentési pillanatképből származzon.
- Ellenőrizd a memóriák és a napló sorainak darabszámát.
- A visszaállítás a mentés pillanatára visz vissza: a később írt naplók
  és emlékek elveszhetnek. Ne hajtsd végre ezt ellenőrizetlenül az éles
  rendszerben.

## Teljes tesztmemória ürítése (csak fejlesztői rendszer)

A kikapcsolt alapértékű `developer_mode` engedélyezése után a jelszóval védett dashboardon a tesztmemória végleges ürítése elérhető. Eltávolítja a tartós tényeket és a visszatanulás APP-beli forrásait, a konfigurációt és kulcsokat megőrzi. Éles rendszerben ne használd; előzetesen ellenőrzött mentés szükséges.

## Előnézet értelmezése

A Naplóellenőrzés három, egymást kizáró csoportot mutat:
- **Feldolgozatlan:** üres asszisztensválasz és `processed=0`. Védett.
- **Hivatkozott:** üres válasz, `processed=1`, és legalább egy
  `memories.source_turn` hivatkozik a naplóazonosítóra. Védett.
- **Nem hivatkozott:** üres válasz, `processed=1`, nem szerepel a
  jelenlegi memóriák közvetlen `source_turn` hivatkozásai között.
  Ez **nem jelenti**, hogy a napló biztosan érdektelen:
  az AI-visszakeresés továbbra is használhatja.

A **Naplóellenőrzés** jelentés kizárólag SELECT lekérdezéseket használ. A **Kézi karbantartás** oldalon viszont külön, tudatos kattintással a jelölt naplók archívumba helyezhetők; visszaállításuk lehetséges. Az archívum a 45 napos megőrzési szabály alá esik. A tartós emlékek összevonása AI-javaslat után egyenként jóváhagyandó.

## Karbantartási műveletek biztonsági feltételei

Karbantartás vagy új karbantartási funkció bevezetése előtt ellenőrizd, hogy:
- a mentés és a próba-visszaállítás dokumentáltan sikeres,
- a változtatandó napló-ID-k és a védett források külön láthatók,
- a jelöltek újraellenőrzése a végrehajtás pillanatában megtörténik,
- a végrehajtást külön, tudatos felhasználói megerősítés engedélyezi,
- a tartós emlékek megőrzése és a visszavonás tesztelve van.

**A normál 45 napos lejáraton kívül az alkalmazás nem futtat automatikus naplótisztítást vagy memória-összevonást.** A külön jóváhagyású műveletek visszavonási lehetősége a megőrzési határidőn és adatbázis-ütközésellenőrzésen belül él.

## Tesztterv

Az éles állapot érintetlenül hagyásával végzett HAOS ellenőrzéshez a
[fő telepítési útmutató](../README.md) frissítési szakaszát használd,
majd ellenőrizd a titkosított adatbázis és kulcs megőrzését, a napló és
a tartós emlékek számát, valamint az Assist működését.

Az `tests/test_audit_fixture.py` ellenőrzése valódi titkosított SQLCipher
próbaadatbázist használ: bizonyítja, hogy a lekérdezés nem módosítja a
`turns`, `memories` táblákat vagy a kulcsot. **Ez nem helyettesíti az
éles rendszer mentés-visszaállítási tesztjét.**
