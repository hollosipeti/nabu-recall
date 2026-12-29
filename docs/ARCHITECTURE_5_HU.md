# Nabu Recall – architektúra és forrástérkép

## Kötelező futásidejű határok

- Két külön telepített komponens működik: a HA-integráció és a SQLCipher-adatbázist kezelő APP. Az eredeti HA OpenAI Conversation és a natív HA-eszközök megmaradnak.
- Az upstream ügynök kapja először a teljes eredeti mondatot és az aktív beszélgetési kontextust. Előzetes Pythonos, kulcsszavas vagy regexes szándékfelismerés, darabolás, helyi relevanciaszűrés és külön osztályozó AI tilos. Ez a naptárra, az azonosítókra, a preferenciákra, az írásra, a megerősítésre és a vegyes kérésekre is vonatkozik. A konfigurációs, hozzáférési és adatvédelmi feltételek szövegtől függetlenek. Az útvonalteszt ellenőrzi a sorrendet és az eredeti bemenet azonosságát. A HA korlátait az érintett útmutatóban dokumentáld.
- A helyi szemantikai emlékkeresés az ügynök által választott memóriaeszköz része. A háttértanulás a választás után működik. Az Agenda háttérütemezője a szűk, olvasási APP-végponton kérhet igazolt tartós címtényt, a naptárban megadott konkrét helyszín elsőbbségével.
- A memória alapja a 45 napos verbatim, kereshető napló és a lejárat nélküli tartós tények, preferenciák és tervek. A történeti napló visszakereshető, a módosított vagy törölt tény aktuális értékét nem igazolja. Korábbi asszisztensválasz alapján törölt emlék nem tanulható újra. Új felhasználói állítás új tényt alapozhat meg. A közös hangasszisztens nem hitelesített személyazonosság-tár. Banki adat és hitelesítési titok nem kerülhet a tartós tárba.
- A modell értelmezi a jelentést, a Python ellenőrzi és hajtja végre az írást. Naptárhoz friss adat, pontos eseményazonosító és ellenőrzött eredmény szükséges. A Google-bővítés a meglévő HA OAuth-munkamenetet használja. Bizonytalan írás nem ismételhető vakon. Vegyes kérésben kezeld külön a memóriát, a naptárat és a natív HA-műveletet. Az esemény címe csak eseményadat.
- Az általános stílus, háztartási preferenciák és eszközhasználati szokások helye az upstream HA OpenAI Instructions mező. A repó kezeli a Nabu memória-, naptár- és Agenda-szabályokat, valamint a kiválasztott natív eszköz céljának futásidejű ellenőrzését. Egy háztartás adatai kizárólag tesztadatként kerülhetnek a repóba. [Utasítások felelősségi köre](../NABU_RECALL_PROMPT.md)

## Forrástérkép

| Terület | Forrás |
| --- | --- |
| HA-közvetítés, memóriaművelet, APP-kapcsolat | `custom_components/nabu_recall/conversation.py`, `memory_tool.py`, `gateway.py` |
| Válaszadási szabályok és az eszközök | `custom_components/nabu_recall/repo_instructions.py`, `llm.py`, `assist_targets.py`, `agenda/tool.py` |
| Naptárírás és visszaellenőrzés | `custom_components/nabu_recall/calendar_engine.py`, `calendar_mutation.py`, `google_calendar.py`, `calendar_guard.py` |
| APP bridge, tanulás, memória és használati statisztika | `nabu_recall/server.py`, `ai.py`, `agenda_places.py` |
| APP tranzakciók, tárolás, keresés és titkosítás | `nabu_recall/store.py`, `encryption.py` |
| Tények, tanulási források és időhatárok | `nabu_recall/policy.py`, `learning_source.py`, `current_facts.py`, `journal_time.py` |
| APP karbantartás, naplóvédelem és felület | `nabu_recall/maintenance.py`, `journal_delete.py`, `dashboard.py` |
| Csomagolás | APP: `nabu_recall/config.yaml`, `run.sh`, `Dockerfile`, `requirements.txt`. Integráció: `custom_components/nabu_recall/manifest.json`. |
| Telepítés | A [MAIN telepítő](../install_integration.sh) a main ágat fogadja el, és csak az integrációt cseréli. Mentése a `/config/nabu_recall_backups` útvonalon van. Az APP külön frissül. [Mentés és visszaállítás](SAFE_CLEANUP_HU.md) |

## Történeti 5.0.0-alpha.2 integráció – az ügynök választ eszközt

**Történeti architektúra-leírás.** Az alábbi korai alfa-korlátok nem mind érvényesek az 5.2.0-ra. A jelenlegi, opcionálisan bekapcsolható webkeresés, Agenda és telepítés leírását a [README](../README.md), az [Agenda útmutató](AGENDA_PHASE1_HU.md) és a [státuszlap](STATUS_HU.md) tartalmazza.

Az APP verziója 5.0.0-alpha.1 maradt. Ez a szakasz felülírja az alábbi alpha.1 leírás előzetes útválasztási kivételeit és az azonos verzió előfeltételét.

A Recall minden engedélyezett fordulóban egyszer hívja a beállított OpenAI Conversation ügynököt az érintetlen szöveggel, beszélgetésazonosítóval, aktív HA-beszélgetéssel, nyelvvel, eszköz- és felhasználói kontextussal. Nincs külön osztályozó modell. Az ügynök a saját modelljét eszközhasználatkor többször is meghívhatja. Az eredeti előzményt a Recall a választás előtt nem szűri. A kereséshez rögzített korlátozott szöveges másolat kizárólag a kiválasztott memóriaeszköz segédadata.

| Az ügynök választása | Végrehajtás |
|---|---|
| Nincs eszköz vagy natív HA | Nincs előzetes APP-keresés, a naplózás és az esetleges tanulás a válasz után indul. |
| nabu_recall__memory_lookup | A teljes kéréshez kötött olvasás, azonosító vagy preferencia pontos visszaolvasása csak eredmény birtokában. |
| nabu_recall__memory_manage | Az eredeti kérés változatlanul jut a védett APP-kezelőbe. A régi APP a kiválasztás után még vizsgálja a műveletet, ezért érvényes idegen nyelvű vagy szokatlan megfogalmazást is elutasíthat. Nincs másik útvonalra küldés. |
| Naptári eszközök | A napirend is a közös ügynökön át érkezik. A frissesség ellenőrzése csak a válasz után történik. |
| nabu_recall__series_reply | Csak a következő fordulóban, a tényleges emberi válasz, azonos beszélgetés, kezdeményező, eszköz, lejárat és szerveroldali cél ellenőrzésével. |

Az új íróeszközök paraméter nélküliek. A modell nem helyettesítheti saját szöveggel az eredeti kérést. Azonos művelet ismétlése egy fordulóban az első eredményt adja, ütköző második TurnAction elutasítandó. A modell nem kapja meg az írás belső változáslistáját. A válasz hitelesítéséig a szöveges közvetítés vár, ami növelheti az első hallható válaszig eltelt időt. Az eszközhívás elmaradása, az összetett kérés hiányos végrehajtása és a modell téves sikerközlése élő tesztet igényel.

## A HA határai

- A prefer_local_intents bekapcsolásakor az Assist a Recall meghívása előtt helyben lezárhatja a kérést. Ezt az integráció nem tudja visszamenőleg továbbítani. A követelmény teljesítéséhez a pipeline-ban ezt ki kell kapcsolni és a Recall ügynököt kell kijelölni.
- A HA a kiválasztott OpenAI Conversation albejegyzéshez rendeli a szolgáltatói webkeresést. Az Assist eszközlista ezt nem kapcsolja ki. Nem igazolható privát beállítás esetén szövegtől függetlenül megállunk. Kizárólag Assist API, kifejezetten kikapcsolt webkeresés és egyértelmű Recall-hozzárendelés szükséges.
- A HA eszközlistát újrahasználhatja. Az eszköz ezért végrehajtáskor kér hozzáférést a pillanatnyi fordulóhoz. Az aktív kontextus átörökítését és a tényleges eszközválasztást élő HA-ban még igazolni kell. Az ügynök saját kontextusablakát az integráció nem szabályozza.

## Történeti 5.0.0-alpha.1 – igény szerinti memória

Kizárólag helyi fejlesztés az architecture-5.0 ágon. A [felülvizsgálat](ARCHITECTURE_REVIEW_HU.md) a kiinduló állapotot, a [döntésnapló](DECISIONS_HU.md) az alternatívákat rögzíti.

## Megvalósított út

1. A HA saját helyi feldolgozása változatlan. A Recallhoz érkező fordulóban a függő naptármegerősítés, explicit írás, önálló napirend és pontos strukturált visszaolvasás megőrzi elsőbbségét. Az írástervező a teljes mondatot kapja. Sikeres művelet mellett a logikai additional_request jel önálló további feladatot jelezhet. A közös ügynök ekkor az eredeti szöveget és a végrehajtás tényét kapja. A két rész nem alkot közös tranzakciót.
2. A conversation.py a normál szöveget az eredeti HA-kontextussal továbbítja. A memória nincs a rendszerutasításban. A repo_instructions.py közvetett személyes utalásnál, folytatásnál és vegyes személyes kérésnél is eszközhasználatot kér. A natív HA-vezérlés saját eszközei maradnak érvényben.
3. A llm.py csak az aktív Recall-fordulóhoz, az egyetlen egyező integrációhoz és a kijelölt Assist ügynökhöz adja a nabu_recall__memory_lookup eszközt. Naptár nélkül is elérhető. A modell nem adhat meg kérdést, személyt vagy azonosítót. A memory_tool.py az aktuális ContextVar alapján újraellenőrzi a hozzáférést. A HA által megőrzött eszközpéldány nem tartalmaz előző kérdést. Párhuzamos ismétlések ugyanazt a találatot vagy hibát kapják. Fordulón kívül nincs olvasás.
4. A gateway.py az eredeti kérdést és a szöveges előzmény kivonatát küldi az APP-nak. Az on_demand út kihagyja az élő vezérlés és napirend régi nyelvi vétóját. Egyértelmű helyi preferencia esetén nincs keresési modellkör. Egyébként keresőfogalmak, SQLCipher-jelöltek, relevanciaválasztás következik. Mindkét modell megkapja a rendelkezésre álló aktív előzményt. Az eszközeredmény nem megbízható adat. Az eredeti HA-előzményt a maszkolás után helyreállítjuk.
5. A natív eszközeredményekkel igazolt, memóriaolvasás nélküli forduló naplósora rögtön feldolgozott. Az APP ugyanabban az INSERT-ben rögzíti a jelzőt és a szöveget. A többi jogosult fordulót a háttérmunkás dolgozza fel. A HA bevárja a naplónyugtát, így a már elfogadott sor újraindításkor megmarad. Azonos fordulón belül a válasz után írunk, párhuzamos kérések között a beérkezési sorrend érvényes. Kieséskor nincs HA-oldali tartós küldési sor, a napló elveszhet és a válasz akár a naplózási időkorlátig késhet.

## Határok és mérés

A webkeresés szolgáltatói képesség, a HA eszközlista szűrése önmagában kevés. A továbbítás feltétele az azonosítható OpenAI Conversation albejegyzés, kizárólag Assist API és tiltott webkeresés. Hiányzó web_search mezőnél a továbbítás tiltott. Telepítési próba előtt ellenőrizendő a tényleges alapérték, az egyedi ügynök-hozzárendelés és az eszközlista. A korábbi ha-dev audit bekapcsolt webkeresést jelzett. Ilyen beállítással a normál továbbítást a védelem leállítja. Külön, egyező modellű, reasoningű és utasítású, web nélküli ügynök javasolt. A közvetlen OpenAI út és a HA konfigurációja érintetlen. Az eszköz nem biztosít beszélőazonosítást vagy internetfüggetlen modellfuttatást.

Az APP kiesésekor a megfelelően beállított upstream továbbra is használhat HA-eszközöket. A személyes olvasás hibát ad. A védett írás nem kerül át a modellhez végrehajtásra. A pontos azonosító és a szűk preferenciakérdés továbbra is előzetes olvasást indíthat. A méretkorlátok, az explicit parancsok és naptári ütközések régi osztályozása fennmaradt. A helyi nap határait az APP folyamat időzónája adja, ezt a HA időzónájával egyeztetni kell.

A helyi szókeresés két elkülönített mesterséges háztartásban üres volt ugyanarra a közvetett kérdésre. A tényleges kulcsszóval mindkettőben volt találat. A szimulált jelentésalapú keresés háztartásonként két hívással találta meg a megfelelő, eltérő tényt. A negatív szókeresés így nem biztonságos kizárási feltétel. Minden forduló előzetes adatbázis-olvasása többletköltséget és adatfeltárást okozna.

A magyar referencia 17 kérés, 44 APP-hívás, 31 608 token. A helyi tesztben a natív lámpa és érzékelő együttesen nulla APP-modellhívást okozott háttérfeldolgozás után is. A HA modell költsége külön tétel. A modell fölöslegesen kérhet vagy elmulaszthat olvasást. Hiányzó eszköznaplónál maradhat tanulási költség, kihagyott vegyes olvasásnál elmaradhat egy személyes tény tanulása. A már elküldött előzményt utólagos maszkolás nem vonja vissza. A gyorsulás, a történeti tények kezelése és a natív eszköznevek élő ellenőrzést igényelnek.

## Elfogadási kapuk

1. Az első helyi kapu a teljes tesztkészlet, nulla fölösleges előkeresés a szimulált natív úton, egy keresés ismételt eszközhívásnál, teljes M02, négy timeout és nyolc adatmegőrzési próba. Eredmények a HISTORY.md-ben.
2. Külön engedéllyel ha-dev mérés. Mentés és visszaállítási ellenőrzés, majd mindkét komponens egyező verzióval. A korábbi magyar és angol sorok azonos lámpaállásokkal, Normal szünetekkel és beszélgetési kapcsolatokkal. Mérendő az ügynök, eszköz és cél, állapotkülönbség, tanulás kiürülése, hívásszám, token, medián és p95. Azonos webbeállítású kontroll szükséges. Feltétel a nulla fölösleges natív keresés, helyes személyes válasz, nulla jogosulatlan cél és webhívás. Javasolt, még nem jóváhagyott új párbeszéd „Mit vigyek a szokásos kirándulásomra?” majd „És ha esik?”.
3. Egységes szemantikai terv a meglévő eszközhívásban. Mezői a művelet, cél-ID, várt verzió, forrásforduló, megtartandó és törlendő tényazonosítók, külön részfeladatok és bizonytalanság. A HA adja a műveletazonosítót és a jogosultságot. A Python csak ismert, engedélyezett, változatlan célra számít különbséget. Összetett szabad szövegnél bizonytalan bontás esetén nincs írás. Feltétel az M01–M10 és a kábelteszt egy- és többsoros változatban, külön tulajdonossal, elveszett válasszal és újraindítással.
4. Beszélgetéshez kötött függő terv lejárattal. Megszakítás törli a tervet, javítás új ellenőrzést igényel, hiányzó adatnál csak arról kérdezünk. A naptári ETag, sorozat, időzóna és natív HA-jogosultság marad. A régi regex csak a megfelelő negatív és pozitív regressziók után törölhető. Kiadás külön döntés.
