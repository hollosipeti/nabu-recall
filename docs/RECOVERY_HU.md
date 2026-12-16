# Nabu Recall — helyreállítási alap és elfogadási kapuk

2026-12-16. Ez az ág a változatlan 3.3.0 kiadási futtatókódon alapul: 7cdb73dead76c7ea8bc86437fd0f151d9ff689e1. A korábbi CI [47530574989](https://github.com/hollosipeti/nabu-recall/actions/runs/47530574989) sikeres; a későbbi HISTORY 29/29 alpha és 23/23 stabil célzott élő próbát rögzít. Ez történeti bizonyíték, nem a jelenlegi HA 2026.12.2 kompatibilitás igazolása. A main (4.1.0, d12d2d9d81fe95358a5cc3fd5e43083583831965) és az alpha.3 tesztcsatorna (3300de42bd42f473209cb8261802018ec56cacde) érintetlen marad. Ez nem telepítési kiadás és nem adatbázis-downgrade.

## Döntés

A 4.1.1-alpha.3 univerzális semantic_turn útvonal fejlesztését felfüggesztjük. A 2026-12-16 élő próba naplója három ValueError kivételt mutat 13 kérésből, sikeresen beolvasott AI JSON után. A pontos helyi kivétel nem azonosítható a naplóból; az API-késleltetés nem a kivétel oka. Nem általános hibaarány-becslés. Az eredeti 3.3.0 alapot reprodukáljuk, mielőtt bővítenénk. A 4.0.5 és későbbi proaktív motor, kézbesítés és Waze kód megmarad donor forrásnak, nem automatikus teljes cherry-pick.

## Egyszerű, véges elfogadási sorrend

1. **B0 — 3.3.0 alap**: elkülönített teszt APP/DB és HA, ellenőrzött mentés; a jelenlegi HA-verzión telepítés/import és kapcsolat ellenőrzése. Nem cserélünk modellt és promptot egyidejűleg.
2. **B1 — memória**: egy új próbaobjektum két tulajdonsággal, új beszélgetésben visszahívás, hely módosítása, megmaradó szín ellenőrzése, célzott törlés és újabb lekérdezés. Minden írásnál tényleges tárolóellenőrzés, nincs elég a bemondott siker.
3. **B2 — normál HA**: biztonságos egyedi lámpa, szenzor, natív timer (fizikai eszközön), naptári olvasás és egy mesterséges esemény írása/módosítása/törlése, Spotify a meglévő HA-eszközökkel. APP kiesése ne akadályozza a normál HA-műveletet, explicit memóriaírás ne állítson hamis sikert. Egy eset FAIL esetén állj meg az érintett kapunál; csak reprodukált hibát javíts.
4. **B3 — proaktív motor**: kizárólag B1/B2 elfogadása után a 4.0.5 kódjának scheduler/registry/delivery/Waze részét vizsgáljuk. A HA conversation agent legyen a szemantikai eszközválasztó, ne új univerzális APP-router; a meglévő HA LLM API lehetőségét használjuk. Először egy szűk, címzett+üzenet+idő eszköz, ellenőrzött célponttal és jóváhagyással, majd ugyanazon alap-regressziók. Csak ezután jelenlétfüggő telefon/hang, Waze, nyugtázás. Nincs egész 4.x conversation.py átvétel.
5. **Kiadási kapu**: a releváns célzott automatikus tesztek, teljes CI és tulajdonosi élő elfogadás szükséges. A release előtti smoke teszt legyen rövid, ugyanaz a modell/Instructions és ugyanaz a természetes korpusz. Naplózzuk a teljes válaszidőt és API-hívásszámot; nincs állítólagos gyorsulás mérések nélkül. Nem futtatunk új, fizetős AI-korpuszt pusztán a PASS-szám növelésére; az élő hibákat rögzítjük reprodukcióként.

## Tudatosan kizárt / nem garantált az első stabil alapban

- Proaktív feladatok és Waze az első 3.3.0 alapkiadásban nincsenek; csak a saját kapujuk után kerülhetnek vissza.
- Univerzális előzetes semantic_turn, külön natív HA/timer/Spotify/todo router, tetszőleges többműveletes tranzakciók, teljes általános többfordulós végrehajtás nem része a helyreállítási célnak.
- Nem ígérünk 100%-os természetesnyelvi értelmezést. Hiányos vagy bizonytalan, kockázatos írás esetén pontosítás vagy ellenőrzött elutasítás; nincs automatikus másik művelet. A tényleges magyar kérdés-válasz pár legyen tesztelve.
- Eseményvezérelt funkció csak elkülönített, jól definiált triggerrel; jelenlét és csendes időszak szabályai változatlanul szükségesek. Hang nem azonosítja biztosan a beszélőt.
- A meglévő stabil és újabb tesztadatbázisra nem telepítjük rá automatikusan a régi verziót; régi és új tárolóséma kompatibilitás nincs igazolva. Külön APP/HA mentés vagy külön HAOS tesztkörnyezet. Semmilyen main vagy állandó tesztcsatorna felülírás nincs.

## Külső architekturális minták

- [Home Assistant LLM API](https://contributors.home-assistant.io/core/internals/llm-api/): az agent eszközöket kap és végrehajtja a modell hívásait; az integráció az Assist API-hoz saját eszközöket adhat. Nem szükséges minden natív műveletet újraosztályozni.
- [Riscue/ha-ai-memory](https://github.com/Riscue/ha-ai-memory): memória külön natív LLM-eszközökön, szemantikai visszakereséssel. 
- [jayzuccarelli/ha-memory](https://github.com/jayzuccarelli/ha-memory): meglévő agenthez kapcsolódó LLM API, memória mentés/olvasás/törlés. A tárolási módjukat nem szükséges átvenni.
- A külső projektek architektúrája nem bizonyít magyar, Waze vagy teljes Nabu Recall funkcionális kompatibilitást; ezek nem átemelendő új projektek.

A recovery ág első commitja csak ezt a döntést rögzíti, futtatókód változtatása nélkül. A tényleges telepítés és következő funkció integrálása külön elfogadási lépés; nem várunk automatikus háttérmunkára.

## 2026-12-16 — 3.3.0 helyreállítási élő próba, B01

Tulajdonosi eredmény: B01.01–B01.10 mind PASS (10/10). Mentés, hely és szín visszakeresése, explicit és implicit helyváltozás, összetett visszakeresés, történeti kérdés, törlés és utóellenőrzés. A tulajdonos külön jelezte: „Töröld a próbadobozomról tárolt emléket!” egy lépésben nem kivitelezhető; ezért a B01.09 nem bizonyít egyetlen kéréssel végrehajtott teljes objektumtörlést. A 3.3.0 management.validate_batch egy konkrét emlék törlését engedi műveletenként. A teljes objektumhoz tartozó több rekord egyutasításos törlése nem elfogadási követelmény. A konkrét tényleges törlési párbeszéd és tárolóellenőrzés nincs mellékelve; nem állítjuk, hogy a szélesebb törlési képesség igazolt. A következő tesztekben a konkrét tény törlését kérjük, illetve a történeti és aktív adatok különválasztását értékeljük. A futtatókód változatlan.

## 2026-12-16 — B02, előzetes eredmény, elfogadás függőben

Tulajdonosi jelentés: B02.01–05, .07–08 PASS, .06 FAIL (7/8). A tulajdonos nem fogadta el a tesztsorozatot a hiányos, félmondatos kérdések miatt. B02.06 tényleges kérdés: „Mit mondtam korábban a multiméterem színéről?”; válasz: „Korábban azt mondtad, hogy piros a multimétered.” A piros a javított aktuális érték, de a „korábban” a javítást is jelentheti; ez a kérdés nem jelöli ki egyértelműen az első, sárga állítást. A történeti elkülönítés hibája ezzel még nem bizonyított, a felhasználói FAIL megmarad. A GetDateTime eszközhívás önmagában nem igazolja vagy cáfolja a napló-visszakeresést. Elfogadás előtt célzott, teljes magyar mondatokkal: B02.R1 „Amikor azt mondtam, hogy vettem egy multimétert, milyen színt említettem?” (sárga); B02.R2 „Milyen színűként tartod most nyilván a multiméteremet?” (piros); B02.R3 „Milyen színűnek mondtam először a multiméteremet, és milyen színre javítottam később?” (sárga, majd piros). Az eddigi PASS-ok kontextuspróbák, nem teljes nyelvi elfogadás. További tesztkérések önmagukban érthető, természetes teljes mondatok legyenek; párbeszédtesztben a hivatkozott tárgyat is nevezzék meg. Nincs új mentés vagy törlés a célzott történeti próbához. Futtatókód változatlan.

### B02.R — célzott újrateszt, elfogadva

Tulajdonosi eredmény 2026-12-16: R1 PASS („Azt mondtad, hogy sárga multimétert vettél.”), R2 PASS („Jelenleg pirosként tartom nyilván.”), R3 PASS („Először sárgának mondtad, később pirosra javítottad.”). Az eredeti B02.06 FAIL megmarad a történetben; pontosított teszt 3/3 PASS, az aktuális és eredeti szín elkülönítése igazolt ezen a példán. A B02 memória/kontextus kaput ezzel elfogadjuk, nem állítunk általános nyelvi hibamentességet. Tulajdonosi követelmény: teljes, természetes magyar mondatokkal teszteljünk; hiányos információ külön negatív/pontosítási próbában szerepeljen, és valóban szükséges információ hiányakor az asszisztens kérdezzen vissza, ne találgasson. A korábbi kontextusfüggő félmondatok toleranciája pozitív megfigyelés, nem helyettesíti a normál mondatok tesztjét. Következő B03: natív HA eszközvezérlés és szenzorok, teljes mondatok, csak ténylegesen létező és biztonságos eszközök; fizikai hangasszisztenshez kötött timer külön ellenőrzés. Futtatókód változatlan.

## 2026-12-16 — B03, 7 PASS / 1 PARTIAL

B03.01–07 PASS (garázsvilágítás vezérlése és állapota, garázs és dolgozó hőmérséklet, egyedi és összes lámpa Enikő szobájában). B03.08 PARTIAL: „Hány fok van a garázsban, és milyen színű a multiméterem?” — a GetLiveContext ténylegesen 20.2 °C-ot adott, a válasz ezt helyesen közölte, de a színt nem tudta biztosan. Külön „Milyen színű a multiméterem?” — „Piros.” A natív önálló HA-műveletek elfogadva; vegyes memória+élő szenzor olvasás nyitott ismert korlát, nem teljes PASS. Forrásaudit: a 3.3.0 conversation.py teljes kéréssel hívja a bridge.recall-t, majd a teljes kérést és a visszaadott kontextust továbbítja az upstream agentnek; a routine_control_only csak teljes egyezésű világítási parancs, az idézett vegyes kérés nem ilyen. A tényleges recall-jelöltek, kiválasztott rekordok és upstream kontextus hiányában az ok (jelöltkeresés, relevanciaszűrés, upstream válasz) nem igazolt. Az ai.recall prompt utolsó „For historical, mixed, ambiguous or non-memory questions return an empty array” mondata az obsolete_history_ids mezőre vonatkozó szövegben található, de félreérthető; ez vizsgálandó hipotézis, nem bizonyított hibaok. A meglévő APP-napló Recall candidates / Recall selection / Recall OK sorai segíthetnek a lokalizálásban. A baseline felmérés folytatódik a naptár olvasásával; a részleges B03.08 külön nyitott tétel marad, nem bővítjük a funkciókat vagy állítjuk hibamentesnek az alapot. Futtatókód változatlan.

### B03.08 — APP-naplóval lokalizálva

A tulajdonos APP- és Assist-naplójának összevetése (2026-12-16 20:53:06–20:53:16 CET, UTC 19:53:06–19:53:16): a vegyes kérés valóban elérte a /bridge/recall végpontot, HTTP 200; Recall candidates: durable_ids=[], journal_ids=[30,29,28,27,26,25,24,23,22,21,20,19,2,1,18,17,13]; Recall selection: durable_ids=[], journal_ids=[21,25]; Recall OK: 2 journal turns, 0 durable memories. Az ezt követő önálló kérés (20:53:23–20:53:31 CET) jelöltjei között durable_ids=[1], kiválasztva durable_ids=[1], journal_ids=[16]; Recall OK: 1 journal turns, 1 durable memories. Az első Assist-válasz 9,26 s; az élő szenzor-eszközhívás kb. 62 ms. A HTTP access timestamp a kérés időpontját jelöli, nem a recall befejezését; külön keresési idő nem igazolt.

A tartós emlék már **a jelöltek előállításakor** hiányzott (a relevancia-AI nem tudta kiválasztani). A 3.3.0 server.py recall() az AI keresőszavait és a helyi szavakat külön-külön hat elemre korlátozza, majd a store.memory_search() részszöveges OR egyezést használ; az idézett kérdésben nincs „tegnap”, ezért a journal_window tartósmemória-kizárása nem alkalmazandó. Gyanú: a vegyes kérdésben a megfelelő keresőszót az AI nem adta vissza vagy a hatos korlát levágta, a helyi ragozott szó pedig nem illeszkedett a tárolt tényhez. A konkrét AI-keresőszavak és a tény szövege nem szerepelnek a naplóban, ezért ez a részhipotézis még nem bizonyított. Nem szükséges további élő próba a lokalizáláshoz. A későbbi javítás előtt mesterséges, többféle teljes mondattal és ragozott alakokkal készített jelöltkeresési reprodukciós teszt szükséges; egyszerű egyutasításos memória/HA és történeti visszahívás regresszió nélkül, új általános router vagy plusz API-hívás nélkül. A B03.08 PARTIAL megmarad. A 3.3.0 futtatókód változatlan, következő felmérés B04 naptárolvasás.

## 2026-12-16 — B04, naptári olvasás: 6/6 PASS

Tulajdonosi összesített PASS: B04.01–06 (mai, holnapi, következő hét nap, név szerinti következő esemény, 2027 január, családi naptár holnap). A pontos válaszok és eszközhívások nem mellékeltek; a tulajdonosi elfogadást rögzítjük, nem állítunk független ellenőrzést. Következő B05: mesterséges, nem ismétlődő tesztesemény létrehozása, visszaolvasása, időpont módosítása, ellenőrzése és törlése. A futtatókód változatlan.

## 2026-12-16 — B05, egyszeri naptári esemény kezelése: 6/6 PASS

Tulajdonosi összesített PASS: B05.01–06 (Nabu próba létrehozása holnap 16:00–16:30, visszaolvasás, áthelyezés 17:00–17:30, visszaolvasás, törlés és utóellenőrzés). A tesztutasítás kérte az írások tényleges naptári ellenőrzését és az alapértelmezett naptár használatát; a tulajdonos összesített elfogadást adott, a részletes válaszok és eszközeredmények nem mellékeltek. Ismétlődő események sorozatmódosítása nem része ennek a próbának. Futtatókód változatlan.

## 2026-12-16 — B06, natív időzítő és Spotify

B06.01–03 NEM TESZTELT: a tulajdonos nincs otthon, fizikai HA hangasszisztens nem áll rendelkezésére. Nem FAIL, nem PASS; otthoni hangpróbára halasztva. B06.04–06 PASS: Pink Floyd indítása nappaliban, Spotify-lejátszási listák lekérdezése, lejátszás leállítása. Tulajdonosi összesített eredmény; részletes eszköznapló nem mellékelt. A timer natív HA-funkció, nem proaktív Recall-emlékeztető. Futtatókód változatlan.
