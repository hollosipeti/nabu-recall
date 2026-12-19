<h1>
  <img src="Pics/icon.png" width="80" align="center" alt="Ikon">
  Nabu Recall — HAOS alkalmazás és HA integráció
</h1>

| Komponens | Kiadási jelölt |
| --- | --- |
| Nabu Recall HAOS alkalmazás (APP) | **3.3.1** |
| Nabu Recall HA-integráció | **3.3.1** |

**Magyar nyelvű, AI-alapú kettős memória és intelligens naptárkezelés a Home Assistant Assist hangasszisztenshez.** A Nabu Recall a meglévő OpenAI Conversation ügynököt egészíti ki: megőrzi az eszközvezérlést, 45 napos kereshető beszélgetési naplót és tartós emlékeket biztosít, valamint saját naptári végrehajtómotort használ.

## 3.3.1 — kiadási jelölt, elfogadott helyreállítási alap

A kiadási jelölt a tulajdonos által élőben elfogadott APP 3.3.1-alpha.2 / HA-integráció 3.3.1-alpha.6 futtatási kódját tartalmazza változatlanul, mindkét komponens 3.3.1 verziójelölésével. 32/32 szöveges, 4/4 garázs- és 6/6 fizikai hangpróba PASS. A jelen kiadási ág nem az éles frissítési csatorna; a CI és a kiadási döntés előtt ne telepítsd. A már működő alfa páros használható újratelepítés nélkül. Az alpha.1 élő tesztje elfogadva; az alpha.2 sorozatalkalom-javítása élő PASS. Az alpha.3 a teljes sorozat törlésének természetes „Igen!” / „Nem!” megerősítését kezeli azonos beszélgetésben, két percen belül. Az alpha.4 ismeretlen vagy kétértelmű válasznál visszakérdez: „Igen, vagy nem?”; a határidő nem hosszabbodik meg. Az alpha.5 megakadályozza, hogy a gyors eseménykereső az időpontot vagy a naptárra vonatkozó nyelvi elemeket a cím részeként kezelje; az összetett kérdés a meglévő szemantikai útvonalon fut. Az alpha.6 a háttérben ellenőrzött sorozattörlési megerősítő kérdést közvetlenül közli, nem függ annak modell általi szó szerinti visszaadásától; a teljes sorozat törlésének első eszközhívása csak előkészítés. A konkrét sorozat, jogosultság és ETag ellenőrzése megmarad. A [helyreállítási napló](docs/RECOVERY_HU.md) tartalmazza a teszteket és nyitott tételeket. Nem a 4.x main vagy régi tesztág folytatása. A telepített recovery-3.3.0-baseline és a main ág a kiadási előkészítés során változatlan marad. A 3.3.1-re áttérés később külön jóváhagyással, a meglévő APP megőrzésével történhet.

## Újdonságok a 3.3.0 fő kiadásban

- **Konzisztensebb aktív beszélgetési memória:** az igazoltan módosított vagy törölt értékek célzott kontextusmaszkolása, a történeti és aktuális tények elkülönítése. Nem törli a teljes HA-beszélgetést vagy a forgó naplót.
- **Szemantikai kontextusvizsgálat:** a már meglévő AI-visszakeresési hívás legfeljebb 12 rövid korábbi szöveges üzenetet is vizsgálhat; a modell maszkolási javaslatait az integráció ellenőrzi. Nem szükséges külön AI-hívás; a tokenigény változhat.
- **Tanulási és visszakeresési javítások:** pontosabb forrásazonosítás, aktuális tulajdonlási kérdések védelme, ténylegesen megerősített közvetlen válaszok rögzítése a HA-beszélgetésben.
- **Naptár:** relatív dátumparaméterek javítása, naptár/memória útvonalak pontosítása; a 3.2.0 naptári funkciói megmaradtak.
- **Kompatibilitás:** változatlan APP slug, SQLCipher-adatbázis, kulcs, 45 napos forgó napló és HA-integrációs domain. A 3.3.0 kiadás mindkét komponenst érintette.
- **Ellenőrzés:** a kiadás alapjául szolgáló alpha.4 CI-je 414/414 PASS, Docker-build és import PASS; a tulajdonos két élő HA tesztkörében 29/29 PASS. Észlelt gyorsulás, de azonos feltételű páros késleltetés- és tokenmérés még nincs. Az eredmény nem általános 100%-os AI-pontossági garancia.

## Megmaradt 3.2.0 naptári képességek

- **Google Calendar bővítés (opcionális):** egyedi események áthelyezése, átnevezése és törlése, ismétlődő események létrehozása, egy alkalom, teljes sorozat vagy adott alkalomtól kezdődő sorozatrész kezelése.
- **Calendar Engine:** közös végrehajtómotor a naptári olvasáshoz, létrehozáshoz és módosításhoz. Az AI értelmezi a természetes nyelvi kérést; a Python-réteg azonosítja az eseményt, ellenőrzi a paramétereket, jogosultságokat és végrehajtja a műveletet.
- **Több naptár:** közös lekérdezés és egyértelmű eseménynél automatikus naptárválasztás. Bizonytalan vagy hiányos keresésnél nem történik automatikus módosítás.
- **Friss naptári adatok:** egyértelmű magyar napirendi kérdéseknél közvetlen, AI nélküli lekérdezés, összetett kéréseknél a meglévő OpenAI ügynök eszközei.
- **Írási biztonság:** friss azonosítás, naptárankénti zárolás, egy kéréshez egy logikai írási művelet, ETag-alapú Google módosítások, bizonytalan létrehozás és sorozatkettéválasztás után célzott visszaolvasás. Nincs vak automatikus újraírás; részleges tranzakció továbbra is lehetséges, amelyet a rendszer jelez.

## Dokumentáció

- **[Kötelező AI-fejlesztői útmutató](AGENTS.md)** és **[minőségbiztosítási kapu](docs/QUALITY_GATE_HU.md)**.
- **Állandó fejlesztési csatorna: `alpha-3.3.0-3`** (megőrzött tesztverzió: 3.3.0-alpha.4). Repository: `https://github.com/hollosipeti/nabu-recall#alpha-3.3.0-3`. Külön Supervisor APP, külön /data, SQLCipher-kulcs és tesztemlékek. A meglévő fejlesztői APP-ot ne töröld, ne telepítsd újra és ne adj hozzá új repositoryt verziónként. Az ág neve állandó, a szoftververzió változik. A korábbi `alpha-3.3.0` ág nem a telepített tesztcsatorna. Egyszerre csak a kiválasztott APP fusson, az integráció bridge URL/token értéke az adott APP-ra mutasson. Éles adatbázist ne másolj a teszt APP-ba.

- **[Az összes aktív OpenAI-utasítás pontos helye](NABU_RECALL_PROMPT.md)** — forrásfájlok, telepítési útvonalak, felhasználói HA-utasításokkal való összevetés.
- **[Változásnapló](nabu_recall/CHANGELOG.md)** és [fejlesztési történet](HISTORY.md).

> **Fontos!!! A beszélgetésmemória az asszisztenst használók között közös. Ne taníts be neki fontos, érzékeny személyes információkat, például jelszavakat, hozzáférési kulcsokat, pénzügyi vagy személyazonosító adatokat. A memóriaműveletek OpenAI API-feldolgozást is igénybe vesznek.**

# Telepítési és használati útmutató

## 1. Mi a Nabu Recall?

A Nabu Recall memóriával egészíti ki a Home Assistant meglévő, OpenAI-alapú beszédasszisztensét. A lámpák és más eszközök vezérlése a korábban beállított asszisztensen keresztül működik tovább. A Nabu Recall segít korábbi beszélgetésekre visszaemlékezni és fontos tényeket hosszabb időre megjegyezni.

Az alábbi szöveges folyamatábra a 3.3.0 fő kérésútvonalait szemlélteti:

```mermaid
flowchart TD
    A[HA Assist - magyar kérés] --> B[Nabu Recall HA-integráció]
    B --> C{Egyértelmű napirendi kérdés?}
    C -->|Igen| D[Friss közvetlen naptárlekérdezés]
    C -->|Nem| E[Memóriavisszakeresés és OpenAI Conversation]
    E <--> F[APP: 45 napos napló és tartós memória]
    E --> G[HA eszközvezérlés]
    E --> H[Calendar Engine]
    H --> I[HA naptár vagy opcionális Google API]
    D --> J[Magyar válasz]
    G --> J
    I --> J
```

A memóriafeldolgozás és naplózás külön háttérfolyamatként is működhet; az ábra a fő kérés-válasz útvonalakat mutatja.

Két külön telepítendő része van:

1. **Nabu Recall alkalmazás:** tárolja a beszélgetéseket és a tartós emlékeket, valamint megnyitja a Web UI kezelőfelületet.
2. **Nabu Recall-integráció:** összekapcsolja a Nabu Recall memóriáját a már működő OpenAI Conversation beszélgetési ügynökkel.

Az alkalmazás és az integráció frissítése külön történik; a 3.3.1 kiadási jelöltben mindkettő verziója 3.3.1.

## 2. Amire szükség lesz

- Home Assistant OS vagy olyan Home Assistant-telepítés, amely támogatja az alkalmazásokat.
- Már beállított, működő **OpenAI Conversation** beszélgetési ügynök a Home Assistantban. OpenAI Platform API-kulcs. (A ChatGPT-előfizetés nem helyettesíti az API-használat külön díjazását.)
- A Home Assistant helyes időzónája (Magyarországon: **Europe/Budapest**).
- Opcionálisan Google Calendar integráció

## 3. Telepítés

**Az alábbi main- és régi tesztág-parancsok történeti telepítési útmutatók, nem a 3.3.1 kiadási jelölt telepítési utasításai.**

### 3.1 A Nabu Recall alkalmazás telepítése

![default](Pics/setupapps.png) ![default](Pics/installapp.png)

1. Nyisd meg: **Settings > Apps > Install app > ⋮ > Repositories.**
2. Add hozzá ezt az adattárat: `https://github.com/hollosipeti/nabu-recall`.
3. Telepítsd a **Nabu Recall** alkalmazást.

![default](Pics/app.png)

4. Nyisd meg az alkalmazás **Konfiguráció** lapját, és töltsd ki a mezőket:

| Beállítás | Mit adj meg? |
| --- | --- |
| `openai_api_key` | OpenAI Platform API-kulcs |
| `openai_model` | Alapérték: `gpt-4.1-mini`; módosítása nem szükséges |
| `bridge_token` | Legalább 32 karakteres véletlen belső token; generálás **terminálban:** `openssl rand -hex 32` |
| `dashboard_password` | Jelszó a **Web UI diagnosztika megnyitásához** |

5. Mentsd a beállításokat, majd indítsd el az alkalmazást.
6. Az **OPEN WEB UI** gombbal megnyithatod a felületet. Itt a `dashboard_password` mezőben megadott jelszót kell használni.

![default](Pics/webui.png)

**Fontos:** a `bridge_token` értékét őrizd meg, mert a következő lépésben, az integráció hozzáadásakor **ugyanezt** kell beírni. Szükség esetén a Nabu Recall alkalmazás **Konfiguráció** lapján találod; a jelszómező miatt az érték rejtve is lehet.

A 8765/TCP és 8766/TCP hálózati portok host-hozzárendelését hagyd üresen; ne állíts be routeres porttovábbítást.

### 3.2 A Nabu Recall-integráció telepítése

Ez **nem ugyanaz**, mint az előző lépésben telepített alkalmazás: az integrációt a Home Assistant fájljai közé kell telepíteni.

A Home Assistant **Terminal** felületén futtasd ezt az **egyetlen parancssort** (előtte a telepítő tartalmát a GitHubon ellenőrizheted):

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh main
```

A parancs kizárólag a HA-integrációt telepíti vagy cseréli le, nem az APP-ot és nem annak adatait.

Ezután **indítsd újra a Home Assistant Core-t** (a terminálból: `ha core restart`).

### 3.3 Az integráció beállítása

1. Nyisd meg: **Settings > Devices & services > Add integration**.
2. Keresd meg és válaszd ki a **Nabu Recall** integrációt.
3. Töltsd ki a meglévő ügynök, belső URL és token mezőjét. **Opcionálisan válassz egy naptár-entitást** (pl. `calendar.esemenyek`). Ha üresen hagyod, az Assist számára engedélyezett naptárak olvashatók:

![default](Pics/integration.png)

### Beszélgetési ügynök:

Válaszd ki azt az **OpenAI Conversation** ügynököt, amellyel eddig is vezérelted a Home Assistantot. Például egy „HUN” nevű, már működő OpenAI Conversation ügynököt. Az ügynök a Home Assistantban **beszélgetési entitásként** (`conversation.…`) szerepel. A Nabu Recall ezt fogja használni a válaszadáshoz és az eszközvezérléshez, tehát **ne töröld vagy cseréld le ezt a meglévő ügynököt**.

### URL Cím:

Nyisd meg egy másik lapon: **Beállítások → Alkalmazások → Nabu Recall → Információ**. Itt keresd a **Hostname** értékét: ez az alkalmazás *belső hálózati neve*, nem a Home Assistant általános hostneve vagy IP-címe.

![default](Pics/hostname.png)

Az integráció `url` mezőjébe ezt írd:

```text
http://HOSTNAME:8765
```

A `HOSTNAME` szót cseréld ki **pontosan** a Nabu Recall alkalmazásnál kijelzett Hostname értékre. Például ha a Hostname `abc123-nabu-recall`, akkor a cím `http://abc123-nabu-recall:8765`. **Ez csak szemléltető példa, nem a te rendszered valós címe.**

### Token:

Másold be a Nabu Recall alkalmazás **Konfiguráció** lapján, a **3.1. pontban** beállított `bridge_token` értékét.

### Alapértelmezett naptár (opcionális)

Válaszd ki az új események alapértelmezett naptárát. Az Assist számára engedélyezett további naptárak automatikusan lekérdezhetők; kifejezetten megnevezett írható naptárba is lehet eseményt létrehozni.

4. Fejezd be az integráció hozzáadását.
5. Nyisd meg a **Beállítások → Hangasszisztensek** (Settings → Voice assistants) oldalt. Kattints arra a hangasszisztensre, amelyet ténylegesen használsz (például az alapértelmezett Assist asszisztensre).
6. A **Conversation agent** (Beszélgetési ügynök) legördülő mezőben a **Nabu Recall – memória** lehetőséget válaszd ki az eddig használt OpenAI Conversation helyett. Ez elengedhetetlen: amíg a Conversation agent mezőben a régi OpenAI Conversation ügynök szerepel, az Assist megkerüli a Nabu Recall memóriáját. A régi OpenAI Conversation ügynököt **nem szabad törölni**: az integráció azt használja a háttérben a válaszadáshoz és az eszközvezérléshez.

**Ellenőrzés:** mondd az Assistnak, hogy „Jegyezd meg, hogy a próbadoboz a polcon van”, majd új beszélgetésben kérdezd meg: „Hol van a próbadoboz?” A mentést a Nabu Recall Web UI-n is ellenőrizheted.

### 3.4 Első próba

- „Jegyezd meg, hogy a tesztállatom neve Maszat.”
- Új beszélgetésben: „Hogy hívják a tesztállatomat?”
- Ellenőrizd a Web UI **Tartós emlékek** és **45 napos napló** nézeteit.
- Próbálj ki egy megszokott lámpavezérlési parancsot is.

## 4. Frissítés

A 3.3.1 véglegesítéséig a már telepített, elfogadott recovery ág maradjon a helyén; az alábbi main-utasításokat ne alkalmazd erre a rendszerre.

Az APP és a HA-integráció egymástól függetlenül frissíthető. Nem kell mindkettőt újratelepíteni, ha csak az egyik változott.

1. Ha az **APP** kapott új verziót, frissítsd a meglévő alkalmazást az alkalmazásboltból.
2. Ha a **HA-integráció** kapott új, a GitHub `main` ágán ténylegesen elérhető verziót, futtasd újra a 3.2. pont telepítőparancsát, majd indítsd újra a HA Core-t.
3. Ellenőrizd a két verziószámot, a memóriaadatokat, az eszközvezérlést és (ha be van állítva) a naptárt.

A frissítéshez nem szükséges új adatbázist létrehozni vagy a meglévő memóriát törölni. A 3.3.1 kiadási jelöltet ne telepítsd a jelenlegi működő alfa helyett a kiadási döntés előtt. Előtte ellenőrzött HA-mentés szükséges, az APP adatbázisával, kulcsával és konfigurációjával együtt.

**Áttérés a fejlesztői APP-ról az élesre:** állítsd le a fejlesztői APP-ot, frissítsd a meglévő stabil APP-ot, indítsd el, telepítsd a main integrációt és állítsd vissza a stabil APP saját Hostname és bridge token beállításait (az integráció konfigurációjában). Core újraindítása után ellenőrizd az éles emlékeket. A teszt APP-ot és adatait hagyd meg. Ha a frissítés nem jelenik meg, futtasd: `ha store reload`, majd `ha apps list`.

A fejlesztői APP frissítése a HA alkalmazásbolt frissítésével, majd a meglévő APP Update gombjával történik. A fejlesztői integráció frissítése külön:

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/alpha-3.3.0-3/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh alpha-3.3.0-3
ha core restart
```


### Visszaállítás

A telepítő a lecserélt integráció könyvtárát a `/config/nabu_recall_backups` alatt megőrzi. A korábbi stabil 3.2.0 integrációhoz az alábbi paranccsal térhetsz vissza (a hozzá tartozó APP 3.0.1, amelynek visszaállításához a frissítés előtti HA-mentés szükséges):

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh stable-3.2.0-before-3.3.0
```

Utána HA Core újraindítása. A telepítő nem változtatja meg a memóriaadatbázist, az APP konfigurációját vagy az OpenAI Instructions mezőt. Az integráció visszaállítása nem vonja vissza a már végrehajtott naptári módosításokat.

## 5. Adatok, memória és titkosítás

- **Beszélgetésmemória:** a korábbi beszélgetések szövege **45 napig** marad meg; a lejárt bejegyzések automatikusan törlődnek.
- **Tartós memória:** a fontosnak kiválasztott tények nem járnak le automatikusan. Egyenként módosíthatók vagy törölhetők.
- **Közös használat:** a memória az asszisztenst használó családtagok között közös; a rendszer nem azonosítja biztosan, ki beszél hozzá.
- **Titkosítás:** a memóriaadatbázis SQLCipherrel titkosított.
- **Biztonsági mentés:** a titkosított adatbázist és a hozzá tartozó kulcsot együtt kell menteni. [Biztonsági mentési útmutató](docs/SAFE_CLEANUP_HU.md).
- **Figyelmeztetés:** ne taníts be az asszisztensnek fontos, érzékeny személyes információkat (például jelszavakat, hozzáférési kulcsokat, pénzügyi vagy személyazonosító adatokat). A memória közös, a feldolgozás pedig OpenAI API-hívásokat is használ.

## 6. Web UI — a memória megtekintése és kezelése

A Nabu Recall alkalmazásnál válaszd az **OPEN WEB UI** gombot. A `dashboard_password` jelszóval léphetsz be. A webes munkamenet a belépéstől számított **10 percig** érvényes.

![default](Pics/webui2.png)

A felületen megtekintheted a tartós emlékeket, a 45 napos naplót és a rendszer állapotát. A **Memóriakezelés** oldalon:

- Ellenőrizheted a hasonló vagy ismétlődő emlékeket.
- AI-javaslatokat kérhetsz lehetséges összevonásokra.
- A javaslatokat külön kiválasztás és végső jóváhagyás után alkalmazhatod.
- A támogatott karbantartási módosításokat a rendelkezésre álló visszavonási időn belül visszaállíthatod.

Az AI-javaslat nem garantáltan helyes. Jóváhagyás előtt különösen a neveket, tulajdonviszonyokat és időpontokat ellenőrizd.

## 7. OpenAI-használat és költségek

A Nabu Recall saját OpenAI API-hívásokat használ a fontos emlékek kiválasztásához és visszakereséséhez. Ezekért az OpenAI Platform használati díjat számíthat fel. A már működő OpenAI Conversation ügynök API-használata ettől külön történik.

A modell alapbeállítása `gpt-4.1-mini`. Ezt csak akkor változtasd meg, ha tudod, hogy a választott modell kompatibilis a memóriakezeléssel.

## 8. Hogyan használd a memóriát?

Nem minden beszélgetésből lesz tartós emlék: az AI a később is hasznos információkat választja ki. Az automatikus háttérfeldolgozás nem feltétlenül azonnali. Ha fontos egy adat, kérd kifejezetten a megjegyzését.

Személyhez kötött információknál érdemes megnevezni, hogy kiről van szó. A változást is fogalmazd meg egyértelműen: „Vettem még egy biciklit” nem ugyanaz, mint „Lecseréltem a biciklimet”. A példamondatokat nem kell szó szerint használni.

| Mit szeretnél? | Példamondat |
| --- | --- |
| Fontos tény mentése | „Jegyezd meg, hogy a tartalék elemek a kamra felső polcán vannak.” |
| Korábbi tény visszakérdezése | „Hol vannak a tartalék elemek?” |
| Egy emlék javítása | „Javítsd: a tartalék elemek mostantól a garázsban vannak.” |
| Egy konkrét emlék törlése | „Töröld azt az emléket, hogy a tartalék elemek a garázsban vannak.” |
| Korábbi beszélgetés felidézése | „Mit beszéltünk korábban a szerszámokról?” |

A „Jegyezd meg”, „Javítsd” és „Töröld” típusú műveletek sikerét csak a tényleges mentés vagy módosítás visszaigazolása után tekintsd biztosnak. A hangos tartósemlék-törlés kizárólag egyesével, egyértelműen azonosított emlékre engedélyezett. A tömeges törlés tiltott. A törölt tartós emlék történeti naplóbejegyzése megmaradhat a 45 napos megőrzési időn belül.

A bevásárlólistához hozzáadott vagy onnan törölt tételek nem válnak automatikusan tartós emlékké; a valódi vásárlási szokásokat viszont megjegyezheti.

## 8.1 Forgó memória – kiválasztott beszélgetések végleges törlése (2.0.1)

A 2.0.1-es alkalmazástól a **Web UI → Memóriakezelés → Forgó memória – kiválasztás és végleges törlés** lapon a korábbi párbeszédek kézzel kiválaszthatók és végleg törölhetők.

- Keresés a kérdések és válaszok szövegében, dátumszűrés a Home Assistant magyar időzónájában, 40 soros lapozás.
- Minden párbeszéd mellett pipa; az aktuális oldalon a törölhető sorok külön gombbal kijelölhetők. **Semmi nincs előre kijelölve, és nincs automatikus tesztadat-felismerés vagy -törlés.**
- A feldolgozatlan sorok és az aktív tartós emlékek `source_turn` hivatkozásai által védett sorok nem törölhetők. Vegyes, védett tételt tartalmazó kijelölés teljes egészében elutasításra kerül.
- Az előnézet megmutatja a kiválasztott sorok pontos tartalmát; külön megerősítés és jelölőnégyzet szükséges. Egyszerre legfeljebb 40 párbeszéd végleg törölhető.
- **Nem archiválás, nincs alkalmazáson belüli visszaállítás.** A kijelölt bejegyzések az aktív titkosított adatbázisból törlődnek. A SQLite WAL-t a rendszer ellenőrzőpontozza; régebbi HA biztonsági mentésekben ettől még megmaradhatnak a korábbi adatok.

## 9. AI-utasítások és felelősségi körök

A Nabu Recall saját, memóriával kapcsolatos válaszadási utasításait az integráció `custom_components/nabu_recall/repo_instructions.py` fájlja tartalmazza, és automatikusan továbbítja a meglévő OpenAI Conversation ügynöknek. **A Home Assistantban nem kell kézzel másolni vagy szerkeszteni a Nabu Recall promptját.**

A naptáreszközök külön utasításai a `custom_components/nabu_recall/llm.py`, a memóriafeldolgozásé a `nabu_recall/ai.py` részei, szintén a GitHubon verziózva. Az [utasítások forrástérképe](NABU_RECALL_PROMPT.md) az összes aktív fájlt és a telepítési helyüket mutatja.

Az általános viselkedés, magyar beszédstílus, TTS-formátum, otthoni preferenciák és HA-eszközazonosítás szabályait az eredeti **OpenAI Conversation → Instructions** mezőben kezeld. A Nabu Recall azt nem törli vagy írja át. A memória- és naptárspecifikus szabályokat ne duplikáld ott. Nem létező helyiséget az AI ne helyettesítsen másik helyiséggel; csak valós neveket, aliasokat és egyértelmű fordításokat fogadjon el.

## 10. Intelligens naptárkezelés

### Beállítás

- Nyisd meg: Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás / Beállítások → **Naptár (opcionális)**. Válassz egy naptár-entitást (pl. `calendar.esemenyek`). Ha üresen hagyod, az Assist számára engedélyezett naptárak olvashatók.
- A meglévő OpenAI Conversation ügynöknél legyen engedélyezve a Home Assistant **Assist (eszközvezérlés)** LLM API.
- Az alapértelmezett naptárt a Recall akkor is kezeli, ha nincs külön Assist számára kitett entitásként megjelölve. A további naptárakat az Assist-kitettséggel engedélyezheted. A Recall a saját naptáreszközei mellett szűri az ütköző natív naptáreszközöket.

### Működés és példák

| Mit szeretnél? | Példamondat | HA-integráció |
| --- | --- | --- |
| Mai programok | „Mi van mára a naptáramban?” | 2.0.0-tól |
| Következő esemény | „Mi lesz a következő programom?” | 2.0.0-tól |
| Konkrét nap vagy hétvége | „Van valami programom a hétvégén?” | 2.0.0-tól |
| Időzített esemény | „Írd be a naptáramba, hogy holnap háromtól négyig megbeszélésem lesz.” | 2.0.0-tól |
| Jövő hét | „Milyen programjaim lesznek jövő héten?” | 2.0.2 |
| Tetszőleges időszak | „Van valami programom a következő két hétben?” | 2.0.2 |
| Teljes hónap | „Milyen elfoglaltságaim lesznek decemberben?” | 2.0.2 |
| Két megadott dátum között | „Mi van a naptáramban november 28. és december 8. között?” | 2.0.2 |
| Név szerinti keresés | „Mikor megyek fogorvoshoz, és meddig tart?” | 2.0.2 |
| Egész napos esemény | „December 6-án egész nap szabadságon leszek. Írd be a naptáramba!” | 2.0.2 |
| Többnapos esemény | „December 11-től 14-ig szabadságon leszek. Írd be a naptáramba!” | 2.0.2 |
| Éjfélen átnyúló esemény | „December 9-én este tizenegytől másnap hajnali egyig karbantartás lesz. Írd be a naptáramba!” | 2.0.2 |

A jövő hét hétfőtől vasárnapig tart; a következő két hét a mai naptól számított 14 naptári nap. A két konkrét dátum között kért lekérdezésnél mindkét határnap beleszámít. A név szerinti keresés alapértelmezésben 365 napra előre keres a naptári események címében; megadható szűkebb időszak is.

Ha egy időzített eseményhez nincs befejezés vagy időtartam megadva, az alapértelmezés 30 perc. Ha hiányzik a szükséges dátum vagy időpont, illetve ellentmondás van a kérésben, az asszisztensnek pontosítást kell kérnie. Fontos eseménynél mindig ellenőrizd a tényleges naptárbejegyzést.

A 3.0.0 egyértelmű időszakos napirendi kérdéseknél közvetlenül, AI nélkül kérdezi le a naptárat. A Nabu Recall az alapértelmezett és az Assist számára engedélyezett naptárakat kezeli.

### Google Calendar – kibővített kezelés

A natív HA naptáreszközök a provider által támogatott műveleteket használják. A 3.2.0 külön, alapértelmezésben kikapcsolt Google API-bővítése a Home Assistant meglévő Google Calendar integrációjának OAuth-munkamenetét használja.

**Engedélyezés:** Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás / Beállítások → **Kísérleti Google Naptár-módosítás engedélyezése**. A felirat a beállítófelületen továbbra is ezt a nevet viseli. Működő, írható Google-naptár szükséges. Szűrt vagy csak olvasható naptár, nem támogatott HA-belső API vagy hiányzó jogosultság esetén a bővítés nem alkalmazható. Nem kell külön API-kulcsot vagy új OAuth-tokent megadni a Recallnak.

| Művelet | Természetes magyar hangutasítás | Feltétel |
| --- | --- | --- |
| Lekérdezés | Mi van a naptárban a következő két hétben? | Elérhető naptár |
| Új esemény | Írd be holnap 14 órára, hogy próba, egyórás időtartammal! | Írható naptár |
| Áthelyezés | Tedd át a holnapi próba eseményt 15 órára! | Natív módosítási képesség vagy Google-bővítés |
| Átnevezés | Nevezd át a holnapi próba eseményt megbeszélésre! | Ugyanaz |
| Törlés | Töröld a holnapi megbeszélés eseményt! | Törölhető naptár |
| Ismétlődés | Minden kedden 16 órakor legyen próba, összesen hat alkalommal! | Google-bővítés |
| Egy alkalom módosítása | Tedd át a december 15-i próba eseményt 17 órára! | Google-bővítés ismétlődő eseménynél |
| Teljes sorozat átnevezése | Nevezd át a teljes próba sorozatot műszaki ellenőrzésre! | Egyértelmű azonosítás, Google-bővítés |
| Ettől az alkalomtól | December 22-től kezdve tedd át a próba sorozat alkalmait 17 órára! | Google-bővítés, támogatott ismétlődési szabály |
| Jövőbeli alkalmak törlése | Január 5-től kezdve töröld a próba sorozat alkalmait! | Google-bővítés |
| Teljes sorozat törlése | Töröld a teljes próba sorozatot! | A megnevezett sorozatra „Igen!” / „Nem!” ugyanabban a beszélgetésben |

A dátumos példák szemléltető jellegűek; mindig a tényleges esemény dátumát add meg. A rendszer az esemény nevét és eredeti dátumát használja azonosításra, szükség esetén az eredeti kezdőidőt is. A módosítás alapértelmezésben megtartja az esemény időtartamát.

**Sorozat kettéválasztása:** a korábbi alkalmak megmaradnak, az új kezdőponttól új sorozat jön létre, a régi sorozat lezárul. Ha a kiválasztott alkalom már az eredeti első alkalom, a rendszer közvetlenül a kiválasztott sorozatot módosítja. Teljes törléskor a megerősítés megmarad.

**Korlátok és biztonság:** nem minden RRULE, kivételt tartalmazó sorozat, meghívottas esemény vagy speciális Google-eseménytípus kezelhető automatikusan. Szerkezeti átütemezésnél a kivételes alkalmak megőrzése érdekében a rendszer visszautasíthatja a kérést. Kettéválasztáskor több API-művelet szükséges: ez nem atomi Google-tranzakció. Bizonytalan eredménynél a Recall ellenőrzi a tényleges állapotot, és ha nem tudja igazolni, részleges vagy bizonytalan műveletet jelez. Ilyenkor ellenőrizd a Google Naptárat, és ne ismételd meg vakon a parancsot.

#### A natív naptár képességeinek ellenőrzése

A Home Assistant Fejlesztői eszközök → Sablonok felületén:

```jinja
{{ state_attr('calendar.esemenyek', 'supported_features') }}
```

A natív képességjelzők: 1 = létrehozás, 2 = törlés, 4 = módosítás. A 3-as érték nem támogat natív módosítást; a 7-es mindhárom műveletet támogatja. Az opcionális Recall Google-bővítés ettől külön ellenőrzi a Google-naptár tényleges alkalmasságát.

## 11. Gyakorlati példák

| Kérés | Elvárt viselkedés |
| --- | --- |
| „Jegyezd meg, hogy a próbadobozban három kék ceruza van.” | Mentés és megerősítés |
| „Hány ceruza van a próbadobozban?” | A mentett információ alapján válaszol |
| „Javítsd: most négy piros ceruza van benne.” | A korábbi tény célzott módosítása |
| „Tedd a tejet a bevásárlólistára.” | A bevásárlólista frissítése, nem új tartós emlék |
| „Kapcsold le a nappali lámpáját.” | A már működő OpenAI Conversation ügynök intézi |
| „Írd be holnap kilencre, hogy próba esemény.” | Az integráció naptáreszköze létrehozza az eseményt, ha a naptár be van állítva |

## 12. Gyors hibakeresés

| Probléma | Mit ellenőrizz? |
| --- | --- |
| Az integráció nem csatlakozik | Az alkalmazás fut-e? Helyes-e a **Hostname + :8765** cím és a `bridge_token`? |
| A Web UI nem enged be | A Nabu Recall alkalmazás **Konfiguráció** lapján megadott `dashboard_password` jelszót használod-e? |
| Az asszisztens nem emlékszik | A Web UI-n megjelent-e a tartós emlék? Van-e OpenAI API-hiba az alkalmazás naplójában? |
| Az eszközvezérlés nem működik | Az integrációnál a megfelelő, korábban működő OpenAI Conversation ügynök van-e kiválasztva? |
| Naptári esemény nem jön létre | Van-e kiválasztott naptár, engedélyezett-e az Assist LLM API, és megadtad-e a szükséges dátumot (időzített eseménynél kezdési időt is)? A naptár támogatja-e az eseménylétrehozást? |
| A Google Naptár eseménye nem helyezhető át | Ellenőrizd a Google-bővítés kapcsolóját, a naptár írhatóságát, a HA-integráció verzióját és a pipeline-naplót. |
| A kibővített naptárfunkciók nem működnek | Ellenőrizd, hogy a HA-integráció 3.3.0 és a megfelelő Nabu Recall beszélgetőügynök aktív. Az APP önálló frissítése nem helyettesíti az integráció telepítését. |
| Részleges naptári művelet | Ellenőrizd a tényleges naptárállapotot; ne ismételd meg automatikusan az írást. |
| Másik helyiség szenzorértékét kapod | Ellenőrizd a HA területneveket, aliasokat és az OpenAI Instructions eszközazonosítási szabályait. |

További részletek: [Változásnapló](nabu_recall/CHANGELOG.md).

Licenc: MIT.
