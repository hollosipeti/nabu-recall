<h1>
  <img src="Pics/icon.png" width="80" align="center" alt="Ikon">
  Nabu Recall — HAOS alkalmazás és HA integráció
</h1>

> **4.0.7 — lényegre törő utazási visszaigazolás és korszerű APP build.** Nem tartható határidő esetén a figyelmeztetés kerül előre. Alapértelmezett tartalékok és kézbesítési mód nem hangzanak el feleslegesen; explicit eltérések és a jóváhagyás megmaradnak. Többarchitektúrás HA-alapimage, elavult build.yaml nélkül.

> **4.0.6 — relatív időpontok és tömörebb utazási üzenetek.** Egyértelmű relatív időpontok helyi feloldása a kéréskor, ismert időre nem kérdezünk vissza. Rövidebb magyar Waze-javaslat, ismétlődő városnév nélkül; érkezési határidő, becslés, tartalékok és jóváhagyás megmaradnak.

> **4.0.5 — dinamikus címzettpozíció és Waze-előbecslés.** Új utazási feladatnál a konfigurált címzett ellenőrzött HA-pozíciója az alapértelmezés, explicit fix indulási hely felülbírálással. A közeli utazás előtt egy Waze-becslés jelzi a nem tartható határidőt. Elírt, egybeírt emlékeztetőparancs nem válhat téves naptári írássá.

> **4.0.4 — naptári helyszín és kapcsolt utazás.** Helyszín megadható a naptáresemény létrehozásakor, visszaellenőrzéssel. Naptár megnevezése nélkül létrehozáskor a konfigurált alapértelmezett naptárat használjuk; utazásnál az engedélyezett, Assist számára elérhető naptárakban pontos cím/nap alapján keresünk. Kétértelmű találatnál vagy hiányzó helyszínnél pontosítás; külön jóváhagyás változatlan.

> **4.0.3 — rövidebb utazási kommunikáció.** Jóváhagyáskor egy feloldott célhelynév hangzik el, lehetőség szerint magyarul; kézbesítéskor az eredeti kért helynév szerepel. A Waze, koordináták, jóváhagyási kapu és kézbesítési szabályok változatlanok.
>
> Új: idő- és állapotvezérelt emlékeztetők, Waze-alapú utazási feladatok, jelenlétfüggő telefonos/hangos kézbesítés, párbeszéd és halasztás, APP feladatkezelő, 14 napos előzmények és reszponzív Lovelace Agenda.

| Komponens | Aktuális fő kiadás |
| --- | --- |
| Nabu Recall HAOS alkalmazás (APP) | **4.0.7** |
| Nabu Recall HA-integráció | **4.0.7** |

**Magyar nyelvű, AI-alapú kettős memória és intelligens naptárkezelés a Home Assistant hangasszisztenshez.** A Nabu Recall a meglévő OpenAI Conversation ügynököt egészíti ki: megőrzi az eszközvezérlést, 45 napos kereshető beszélgetési naplót és tartós emlékeket biztosít, valamint saját naptári végrehajtómotort használ.

**A példában OpenAI GPT-6 Luna és Google Calendar integrációkat használunk.**

> **Fontos!!! A beszélgetésmemória az asszisztenst használók között közös. Ne taníts be neki fontos, érzékeny személyes információkat, például jelszavakat, hozzáférési kulcsokat, pénzügyi vagy személyazonosító adatokat. A memóriaműveletek OpenAI API-feldolgozást is igénybe vesznek. Az aszisztens alapvetően NEM tudja, hogy éppen ki beszél hozzá! Ha releváns mondjuk meg neki.**

# Telepítési és használati útmutató

## 1. Mi a Nabu Recall?

A Nabu Recall memóriával egészíti ki a Home Assistant meglévő, OpenAI-alapú beszédasszisztensét. A lámpák és más eszközök vezérlése a korábban beállított asszisztensen keresztül működik tovább. A Nabu Recall segít korábbi beszélgetésekre visszaemlékezni és fontos tényeket hosszabb időre megjegyezni.

Az alábbi szöveges folyamatábra a fő kérésútvonalait szemlélteti:

```mermaid
flowchart TD
    A[HA Assist - felhasználói kérés] --> B[Nabu Recall HA-integráció]

    B --> C{Kérés típusa}
    C -->|Explicit memóriaművelet| D[Memória mentése, módosítása, törlése]
    C -->|Egyértelmű napirendi kérdés| E[Közvetlen naptárlekérdezés]
    C -->|Egyéb kérés| F[Memóriavisszakeresés]

    D <--> M[APP: 45 napos napló és tartós memória]
    F <--> M

    F --> G{Közvetlen memóriaválasz lehetséges?}
    G -->|Igen| H[Fast Path]
    G -->|Nem| I[OpenAI Conversation]

    I --> J[Általános válaszadás]
    I --> K[HA-eszközvezérlés]
    I --> L[Calendar Engine - HA vagy Google API]

    D --> R[Magyar válasz]
    E --> R
    H --> R
    J --> R
    K --> R
    L --> R

    R -.-> N[Naplózás és háttértanulás]
    N --> M
```

A Nabu Recall a kérés jellegétől függően választja ki a megfelelő feldolgozási útvonalat. Bizonyos egyértelmű memória- és naptári kérdésekre közvetlenül is válaszolhat, csökkentve ezzel a válaszidőt és az AI-hívások számát. Az általános válaszadás és az eszközvezérlés továbbra is a meglévő OpenAI Conversation ügynökön keresztül történik.

Két külön telepítendő része van:

1. **Nabu Recall alkalmazás:** tárolja a beszélgetéseket és a tartós emlékeket, valamint megnyitja a Web UI kezelőfelületet.
2. **Nabu Recall-integráció:** összekapcsolja a Nabu Recall memóriáját a már működő OpenAI Conversation beszélgetési ügynökkel.

Az alkalmazás és az integráció frissítése külön történik; a 4.0.7 kiadásban mindkettő verziója 4.0.7.

## 2. Amire szükség lesz

- Home Assistant OS vagy olyan Home Assistant-telepítés, amely támogatja az alkalmazásokat.
- Már beállított, működő **OpenAI Conversation** beszélgetési ügynök a Home Assistantban. OpenAI Platform API-kulcs. (A ChatGPT-előfizetés nem helyettesíti az API-használat külön díjazását.)
- A Home Assistant helyes időzónája.
- Opcionálisan Google Calendar integráció

## 3. Telepítés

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
| `openai_model` | Alapérték a csomagban: `gpt-4.1-mini`; a meglévő beállítás megmarad |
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
3. Töltsd ki (A) a meglévő ügynök, (B) belső URL és (C) token mezőjét. (D) **Opcionálisan válassz egy naptár-entitást** (pl. `calendar.esemenyek`). Ha üresen hagyod, az Assist számára engedélyezett naptárak olvashatók:

![default](Pics/integration.png)

### A, Beszélgetési ügynök:

Válaszd ki azt az **OpenAI Conversation** ügynököt, amellyel eddig is vezérelted a Home Assistantot. Például egy „HUN” nevű, már működő OpenAI Conversation ügynököt. Az ügynök a Home Assistantban **beszélgetési entitásként** (`conversation.…`) szerepel. A Nabu Recall ezt fogja használni a válaszadáshoz és az eszközvezérléshez, tehát **ne töröld vagy cseréld le ezt a meglévő ügynököt**.

### B, URL Cím:

Nyisd meg egy másik lapon: **Beállítások → Alkalmazások → Nabu Recall → Információ**. Itt keresd a **Hostname** értékét: ez az alkalmazás *belső hálózati neve*, nem a Home Assistant általános hostneve vagy IP-címe.

![default](Pics/hostname.png)

A `HOSTNAME` szót cseréld ki **pontosan** a Nabu Recall alkalmazásnál kijelzett Hostname értékre. Például ha a Hostname `abc123-nabu-recall`, akkor a cím `http://abc123-nabu-recall:8765`. **Ez csak szemléltető példa, nem a te rendszered valós címe.**

### C, Token:

Másold be a Nabu Recall alkalmazás **Konfiguráció** lapján, a **3.1. pontban** beállított `bridge_token` értékét.

### D, Alapértelmezett naptár (opcionális)

Válaszd ki az új események alapértelmezett naptárát. Az Assist számára engedélyezett további naptárak automatikusan lekérdezhetők; kifejezetten megnevezett írható naptárba is lehet eseményt létrehozni.

### Ez után a naptárak kezeléséhez engedélyezned kell a naptárak módosítását:

![default](Pics/enablecal1.png)
![default](Pics/enablecal2.png)

4. Fejezd be az integráció hozzáadását.
5. Nyisd meg a **Beállítások → Hangasszisztensek** (Settings → Voice assistants) oldalt. Kattints arra a hangasszisztensre, amelyet ténylegesen használsz (például az alapértelmezett Assist asszisztensre).

![default](Pics/voicea.png)

6. A **Conversation agent** (Beszélgetési ügynök) legördülő mezőben a **Nabu Recall – memória** lehetőséget válaszd ki az eddig használt OpenAI Conversation helyett. Ez elengedhetetlen: amíg a Conversation agent mezőben a régi OpenAI Conversation ügynök szerepel, az Assist megkerüli a Nabu Recall memóriáját. A régi OpenAI Conversation ügynököt **nem szabad törölni**: az integráció azt használja a háttérben a válaszadáshoz és az eszközvezérléshez.

![default](Pics/convagent.png)

**Ellenőrzés:** mondd az Assistnak, hogy „Jegyezd meg, hogy a próbadoboz a polcon van”, majd új beszélgetésben kérdezd meg: „Hol van a próbadoboz?” A mentést a Nabu Recall Web UI-n is ellenőrizheted.

### 3.4 Első próba

- „Jegyezd meg, hogy a tesztállatom neve Maszat.”
- Új beszélgetésben: „Hogy hívják a tesztállatomat?”
- Ellenőrizd a Web UI **Tartós emlékek** és **45 napos napló** nézeteit.
- Próbálj ki egy megszokott lámpavezérlési parancsot is.
- Beszélj átgondoltan, érthetően.

### 3.5 Proactive Intelligence (opcionális)

Az integráció konfigurációjában engedélyezd a proaktív működést; alapból kikapcsolt. Rendelj a címzettekhez ellenőrzött Person és Notify entitásokat, válaszd ki a hangasszisztenseket (elsődleges eszköz), a naptárakat és az időablakot. Először száraz próba; a tényleges kézbesítés csak külön engedélyezés után. Utazási emlékeztetőkhöz Waze Travel Time szükséges; a telefon mellé az otthoni elsődleges bemondás külön kapcsolható. Alapértelmezett hangablak 08:00–22:00; 10 perc készülődés, 15 perc érkezési tartalék, konfigurálható. A hangos párbeszédhez kompatibilis műhold szükséges. A hangos nyugtázás nem hitelesíti a személyt.

Az APP Proactive Intelligence felületén az aktív és lezárt feladatok külön nézetben kezelhetők; az előzmények alapból 14 napig maradnak meg a lezárástól. A tényleges szolgáltatáshívás eredménye nem igazolja az emberi átvételt. A tárolási korlát 500 feladat. A tároló HA-oldali, nem a titkosított memóriaadatbázis; ne helyezz bele érzékeny adatot. A csak olvasható [Lovelace Agenda](docs/LOVELACE_HU.md) adminisztrátori hozzáférést igényel.

## 4. Frissítés

A 4.0.0 → 4.0.1 javítás a meglévő éles APP és integráció helyben frissítésével telepíthető, mentés után. A proaktív tároló, az éles emlékek és a config entry változatlan. Nem szükséges teszt APP-ra váltani. Az előző 4.0.0 kód mentőága: `stable-4.0.0-before-4.0.1`; [visszaállítás és célzott próba](docs/RELEASE_4_HU.md).

Az APP és a HA-integráció egymástól függetlenül frissíthető. Nem kell mindkettőt újratelepíteni, ha csak az egyik változott.

1. Ha az **APP** kapott új verziót, frissítsd a meglévő alkalmazást az alkalmazásboltból.
2. Ha a **HA-integráció** kapott új, a GitHub `main` ágán ténylegesen elérhető verziót, futtasd újra a 3.2. pont telepítőparancsát, majd indítsd újra a HA Core-t.
3. Ellenőrizd a két verziószámot, a memóriaadatokat, az eszközvezérlést és (ha be van állítva) a naptárt.

A frissítéshez nem szükséges új adatbázist létrehozni vagy a meglévő memóriát törölni. 3.4.0 → 4.0.0 előtt készíts ellenőrzött teljes HA- és APP-mentést; az eredeti stabil APP-ot és config entry-t használd. A teszt APP memóriája és proaktív feladatai külön maradnak; nincs automatikus átvitel. Lásd a [kiadási és visszaállítási útmutatót](docs/RELEASE_4_HU.md). 

## 5. Adatok, memória és titkosítás

- **Beszélgetésmemória:** a korábbi beszélgetések szövege **45 napig** marad meg; a lejárt bejegyzések automatikusan törlődnek.
- **Tartós memória:** a fontosnak kiválasztott tények nem járnak le automatikusan. Egyenként módosíthatók vagy törölhetők.
- **Közös használat:** a memória az asszisztenst használó családtagok között közös; a rendszer nem azonosítja biztosan, ki beszél hozzá.
- **Titkosítás:** a memóriaadatbázis SQLCipherrel titkosított.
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

## 8. Hogyan használd a memóriát?

Alapvető, hogy érthetően, egyértelmű utasításokkal beszéljünk az asszisztensel. 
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

## 8.1 Forgó memória – kiválasztott beszélgetések végleges törlése

**Web UI → Memóriakezelés → Forgó memória – kiválasztás és végleges törlés** lapon a korábbi párbeszédek kézzel kiválaszthatók és végleg törölhetők.

- Keresés a kérdések és válaszok szövegében, dátumszűrés a Home Assistant magyar időzónájában, 40 soros lapozás.
- Minden párbeszéd mellett pipa; az aktuális oldalon a törölhető sorok külön gombbal kijelölhetők. **Semmi nincs előre kijelölve, és nincs automatikus tesztadat-felismerés vagy -törlés.**
- A feldolgozatlan sorok és az aktív tartós emlékek által védett sorok nem törölhetők. Vegyes, védett tételt tartalmazó kijelölés teljes egészében elutasításra kerül.
- Az előnézet megmutatja a kiválasztott sorok pontos tartalmát; külön megerősítés és jelölőnégyzet szükséges. Egyszerre legfeljebb 40 párbeszéd végleg törölhető.
- **Nem archiválás, nincs alkalmazáson belüli visszaállítás.** A kijelölt bejegyzések az aktív titkosított adatbázisból törlődnek. A SQLite WAL-t a rendszer ellenőrzőpontozza; régebbi HA biztonsági mentésekben ettől még megmaradhatnak a korábbi adatok.

## 9. AI-utasítások

A Nabu Recall a memória és a naptár működéséhez szükséges AI-utasításokat automatikusan kezeli. Ezeket nem kell kézzel bemásolni vagy módosítani a Home Assistantban.

Az asszisztens általános viselkedését, nyelvét, beszédstílusát, valamint az otthon vezérlésével kapcsolatos egyedi szabályokat továbbra is a Home Assistant **OpenAI Conversation → Instructions** mezőjében állíthatod be.

A Nabu Recall a meglévő felhasználói utasításokat nem törli és nem írja felül. A memória- és naptárkezelés saját utasításait nem szükséges itt megismételni.

A technikai részletek az [AI-utasítások dokumentációjában](NABU_RECALL_PROMPT.md) találhatók.

## 10. Intelligens naptárkezelés

### Beállítás

- Nyisd meg: Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás / Beállítások → **Naptár (opcionális)**. Válassz egy naptár-entitást (pl. `calendar.esemenyek`). Ha üresen hagyod, az Assist számára engedélyezett naptárak olvashatók.
- A meglévő OpenAI Conversation ügynöknél legyen engedélyezve a Home Assistant **Assist (eszközvezérlés)** LLM API.
- Az alapértelmezett naptárt a Recall akkor is kezeli, ha nincs külön Assist számára kitett entitásként megjelölve. A további naptárakat az Assist-kitettséggel engedélyezheted. A Recall a saját naptáreszközei mellett szűri az ütköző natív naptáreszközöket.

### Működés és példák

| Mit szeretnél? | Példamondat |
| --- | --- |
| Mai programok | „Mi van mára a naptáramban?” |
| Következő esemény | „Mi lesz a következő programom?” |
| Konkrét nap vagy hétvége | „Van valami programom a hétvégén?” |
| Időzített esemény | „Írd be a naptáramba, hogy holnap háromtól négyig megbeszélésem lesz.” |
| Jövő hét | „Milyen programjaim lesznek jövő héten?” |
| Tetszőleges időszak | „Van valami programom a következő két hétben?” |
| Teljes hónap | „Milyen elfoglaltságaim lesznek decemberben?” |
| Két megadott dátum között | „Mi van a naptáramban november 28. és december 8. között?” |
| Név szerinti keresés | „Mikor megyek fogorvoshoz, és meddig tart?” |
| Egész napos esemény | „December 6-án egész nap szabadságon leszek. Írd be a naptáramba!” |
| Többnapos esemény | „December 11-től 14-ig szabadságon leszek. Írd be a naptáramba!” |
| Éjfélen átnyúló esemény | „December 9-én este tizenegytől másnap hajnali egyig karbantartás lesz. Írd be a naptáramba!” |

A jövő hét hétfőtől vasárnapig tart; a következő két hét a mai naptól számított 14 naptári nap. A két konkrét dátum között kért lekérdezésnél mindkét határnap beleszámít. A név szerinti keresés alapértelmezésben 365 napra előre keres a naptári események címében; megadható szűkebb időszak is.

Ha egy időzített eseményhez nincs befejezés vagy időtartam megadva, az alapértelmezés 30 perc. Ha hiányzik a szükséges dátum vagy időpont, illetve ellentmondás van a kérésben, az asszisztensnek pontosítást kell kérnie. Fontos eseménynél mindig ellenőrizd a tényleges naptárbejegyzést.

Egyértelmű időszakos napirendi kérdéseknél közvetlenül, AI nélkül kérdezi le a naptárat.

### Google Calendar – kibővített kezelés

A Home Assistant meglévő Google Calendar integrációjának OAuth-munkamenetét használja.

**Engedélyezés:** Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás / Beállítások → **Google Naptár-módosítás engedélyezése**. Működő, írható Google-naptár szükséges. Szűrt vagy csak olvasható naptár, nem támogatott HA-belső API vagy hiányzó jogosultság esetén a bővítés nem alkalmazható. Nem kell külön API-kulcsot vagy új OAuth-tokent megadni a Recallnak.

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
| Teljes sorozat törlése | Töröld a teljes próba sorozatot! | Külön megerősítés szükséges |

A dátumos példák szemléltető jellegűek; mindig a tényleges esemény dátumát add meg. A rendszer az esemény nevét és eredeti dátumát használja azonosításra, szükség esetén az eredeti kezdőidőt is. A módosítás alapértelmezésben megtartja az esemény időtartamát. Utasításkor legyünk egyértelműek!

**Sorozat kettéválasztása:** a korábbi alkalmak megmaradnak, az új kezdőponttól új sorozat jön létre, a régi sorozat lezárul. Ha a kiválasztott alkalom már az eredeti első alkalom, a rendszer közvetlenül a kiválasztott sorozatot módosítja. Teljes törléskor a megerősítés megmarad.

**Korlátok és biztonság:** nem minden RRULE, kivételt tartalmazó sorozat, meghívottas esemény vagy speciális Google-eseménytípus kezelhető automatikusan. Szerkezeti átütemezésnél a kivételes alkalmak megőrzése érdekében a rendszer visszautasíthatja a kérést. Kettéválasztáskor több API-művelet szükséges. Bizonytalan eredménynél a Recall ellenőrzi a tényleges állapotot, és ha nem tudja igazolni, részleges vagy bizonytalan műveletet jelez. Ilyenkor ellenőrizd a Google Naptárat, és ne ismételd meg vakon a parancsot. Utasításkor legyünk egyértelműek!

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
| „Add a tejet a bevásárlólistához.” | A bevásárlólista frissítése, nem új tartós emlék |
| „Kapcsold le a nappali lámpáját.” | A már működő OpenAI Conversation ügynök intézi |
| „Írd be a naptárba, holnap kilencre, hogy próba esemény.” | Az integráció naptáreszköze létrehozza az eseményt, ha a naptár be van állítva |

## 12. Gyors hibakeresés

| Probléma | Mit ellenőrizz? |
| --- | --- |
| Az integráció nem csatlakozik | Az alkalmazás fut-e? Helyes-e a **Hostname + :8765** cím és a `bridge_token`? |
| A Web UI nem enged be | A Nabu Recall alkalmazás **Konfiguráció** lapján megadott `dashboard_password` jelszót használod-e? |
| Az asszisztens nem emlékszik | A Web UI-n megjelent-e a tartós emlék? Van-e OpenAI API-hiba az alkalmazás naplójában? |
| Az eszközvezérlés nem működik | Az integrációnál a megfelelő, korábban működő OpenAI Conversation ügynök van-e kiválasztva? |
| Naptári esemény nem jön létre | Van-e kiválasztott naptár, engedélyezett-e az Assist LLM API, és megadtad-e a szükséges dátumot (időzített eseménynél kezdési időt is)? A naptár támogatja-e az eseménylétrehozást? |
| A Google Naptár eseménye nem helyezhető át | Ellenőrizd a Google-bővítés kapcsolóját, a naptár írhatóságát, a HA-integráció verzióját és a pipeline-naplót. |
| A kibővített naptárfunkciók nem működnek | Ellenőrizd, hogy a HA-integráció 4.0.7 és a megfelelő Nabu Recall beszélgetőügynök aktív. Az APP önálló frissítése nem helyettesíti az integráció telepítését. |
| Részleges naptári művelet | Ellenőrizd a tényleges naptárállapotot; ne ismételd meg automatikusan az írást. |
| Másik helyiség szenzorértékét kapod | Ellenőrizd a HA területneveket, aliasokat és az OpenAI Instructions eszközazonosítási szabályait. |




## A 3.4.0 kiadás örökölt funkciói

- Közös HTTP-kapcsolat, kötegenkénti zárolás, hibás tanulási válasz újrapróbálása, Fast Path és visszaigazolt történeti memóriaműveletek figyelembevétele.
- Alpha.7: 432/432 CI, Docker/import PASS, 7/7 célzott élő teszt. Teljes új regresszió és kontrollált páros mérés még nyitott.

## A 3.3.0 kiadás örökölt funkciói

- **Konzisztensebb aktív beszélgetési memória:** az igazoltan módosított vagy törölt értékek célzott kontextusmaszkolása, a történeti és aktuális tények elkülönítése. Nem törli a teljes HA-beszélgetést vagy a forgó naplót.
- **Szemantikai kontextusvizsgálat:** a már meglévő AI-visszakeresési hívás legfeljebb 12 rövid korábbi szöveges üzenetet is vizsgálhat; a modell maszkolási javaslatait az integráció ellenőrzi. Nem szükséges külön AI-hívás; a tokenigény változhat.
- **Tanulási és visszakeresési javítások:** pontosabb forrásazonosítás, aktuális tulajdonlási kérdések védelme, ténylegesen megerősített közvetlen válaszok rögzítése a HA-beszélgetésben.
- **Naptár:** relatív dátumparaméterek javítása, naptár/memória útvonalak pontosítása; a 3.2.0 naptári funkciói megmaradtak.
- **Kompatibilitás:** változatlan APP slug, SQLCipher-adatbázis, kulcs, 45 napos forgó napló és HA-integrációs domain. A jelenlegi kiadásban mindkét komponens 4.0.7.
- **Ellenőrzés:** a kiadás alapjául szolgáló alpha.4 CI-je 414/414 PASS, Docker-build és import PASS; a tulajdonos két élő HA tesztkörében 29/29 PASS. Észlelt gyorsulás, de azonos feltételű páros késleltetés- és tokenmérés még nincs. Az eredmény nem általános 100%-os AI-pontossági garancia.

## Bővitett 3.2.0 naptári képességek

- **Google Calendar bővítés (opcionális):** egyedi események áthelyezése, átnevezése és törlése, ismétlődő események létrehozása, egy alkalom, teljes sorozat vagy adott alkalomtól kezdődő sorozatrész kezelése.
- **Calendar Engine:** közös végrehajtómotor a naptári olvasáshoz, létrehozáshoz és módosításhoz. Az AI értelmezi a természetes nyelvi kérést; a Python-réteg azonosítja az eseményt, ellenőrzi a paramétereket, jogosultságokat és végrehajtja a műveletet.
- **Több naptár:** közös lekérdezés és egyértelmű eseménynél automatikus naptárválasztás. Bizonytalan vagy hiányos keresésnél nem történik automatikus módosítás.
- **Friss naptári adatok:** egyértelmű magyar napirendi kérdéseknél közvetlen, AI nélküli lekérdezés, összetett kéréseknél a meglévő OpenAI ügynök eszközei.
- **Írási biztonság:** friss azonosítás, naptárankénti zárolás, egy kéréshez egy logikai írási művelet, ETag-alapú Google módosítások, bizonytalan létrehozás és sorozatkettéválasztás után célzott visszaolvasás. Nincs vak automatikus újraírás; részleges tranzakció továbbra is lehetséges, amelyet a rendszer jelez.

## Dokumentáció

- [Aktuális fejlesztési ütemterv, döntések és nyitott tesztek](ROADMAP.md)

- **[Kötelező AI-fejlesztői útmutató](AGENTS.md)** és **[minőségbiztosítási kapu](docs/QUALITY_GATE_HU.md)**.
- **Állandó fejlesztési csatorna: `alpha-3.3.0-3`** (utolsó publikált tesztverzió: 4.0.0-alpha.32). Repository: `https://github.com/hollosipeti/nabu-recall#alpha-3.3.0-3`. Külön Supervisor APP, külön /data, SQLCipher-kulcs és tesztemlékek. A meglévő fejlesztői APP-ot ne töröld, ne telepítsd újra és ne adj hozzá új repositoryt verziónként. Az ág neve állandó, a szoftververzió változik. A korábbi `alpha-3.3.0` ág nem a telepített tesztcsatorna. Egyszerre csak a kiválasztott APP fusson, az integráció bridge URL/token értéke az adott APP-ra mutasson. Éles adatbázist ne másolj a teszt APP-ba.

- **[Az összes aktív OpenAI-utasítás pontos helye](NABU_RECALL_PROMPT.md)** — forrásfájlok, telepítési útvonalak, felhasználói HA-utasításokkal való összevetés.
- **[Változásnapló](nabu_recall/CHANGELOG.md)** és [fejlesztési történet](HISTORY.md).

Licenc: MIT.


### Nabu Recall Agenda

A saját Lovelace-kártya telepítése és beállítása: [LOVELACE_HU.md](docs/LOVELACE_HU.md).
