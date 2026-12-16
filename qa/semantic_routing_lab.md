# Magyar szemantikai útválasztás – elkülönített QA-kísérlet

**Nem telepíthető Recall-kiadás.** A labor nem importálja a Home Assistantot vagy a Recall APP-ot, nem ír adatbázist, nem hívhat HA-eszközt. Egyetlen feladata a domain előrejelzése és mérése. A sikeres besorolás nem műveleti felhatalmazás.

## Három összehasonlítható háttérmotor

- `lexical`: scikit-learn karakteres TF-IDF, gyors viszonyítási alap.
- `aurelio`: Semantic Router v1 IndexedRouter + FastEmbed + multilingual MiniLM; első alkalommal letölti a modellt.
- `cloud`: OpenAI Responses API, szigorú JSON-séma, nincs eszközhozzáférés. Csak külön engedélyező kapcsolóval és megadott modellel, a tesztkorpuszt küldi el. Az API használata díjköteles lehet.

A két helyi háttérmotor ugyanazt a kétküszöbös bizonytalansági szabályt használja: a legjobb pontszám és az első két találat közti távolság. A küszöbök kizárólag a kalibrációs részhalmazból származnak. A mixed útvonal több egyértelmű domain külön tervezését igényli, nem feltétlenül visszakérdezést. A clarify útvonal az eldönthetetlen, kontextus nélküli kérésekhez tartozik.

## Futtatás

Python 3.12 javasolt; külön venv, lehetőleg Linux amd64. A csomagokat ne telepítsd az éles HA környezetbe. Intel macOS-en az aktuális ONNX Runtime függőségek kompatibilitását külön ellenőrizni kell; Linux amd64 virtuális gépben vagy konténerben is futtatható. A teljes modell- és csomagverziókat a tényleges összehasonlító mérés során rögzíteni kell.

```bash
python3.12 -m venv ~/venvs/nr-routing-lab
source ~/venvs/nr-routing-lab/bin/activate
python -m pip install scikit-learn 'semantic-router[fastembed]==1.4.0'
python qa/semantic_routing_lab.py --backend lexical --output /tmp/nr-lexical.json
python qa/semantic_routing_lab.py --backend aurelio --output /tmp/nr-aurelio.json
```

Opcionális, külön hozzájárulást igénylő felhős összehasonlítás, csak szintetikus tesztmondatokkal:

```bash
python -m pip install openai
# OPENAI_API_KEY legyen biztonságosan beállítva a környezetben, ne a repóban.
# A model az API-fiókban elérhető tényleges modellazonosító.
python qa/semantic_routing_lab.py --backend cloud --allow-cloud --model "$NR_TEST_MODEL" --output /tmp/nr-cloud.json
```

## Tesztadatok és első eredmény

54 tanító példa, 21 kalibrációs és 36 külön ellenőrző példa, pontos szövegegyezés szerinti átfedés nélkül. Ez kicsi fejlesztői tesztkészlet, nem reprezentatív, vakon gyűjtött végleges holdout. A mai reprodukciók és a vegyes, tagadó, idézett, valamint magyar szórendi változatok külön szerepelnek. Új, független holdout szükséges, mielőtt bármelyik megoldást termelési környezetben elfogadjuk.

2026-12-15, elkülönített fejlesztői környezetben, lexical:
- nyers top-1: 25/36;
- küszöbös döntés: 12 helyes elfogadott besorolás, 3 helyes clarify, 18 felesleges clarify, 3 hibás elfogadott besorolás;
- medián 0,399 ms, p95 0,740 ms, inicializálás 697,383 ms; nem HA-hardvermérés;
- 7 programoldali döntési ellenőrzés és Python szintaktikai ellenőrzés sikerült.

Az Aurelio és a cloud háttérmotor integrációs futása még NINCS ellenőrizve, mert a fejlesztői futtatókörnyezet nem tudta letölteni a csomagokat/modelleket és nem végzett API-hívást. Ezért a szemantikai pontosságról és sebességről nincs mérési állítás.

A következő döntéshez külön mérendő a helyi CPU/RAM-igény, a hívásszám, hideg/meleg késleltetés, a teljes 4.1.0 és korábbi stabil verzió útválasztási pontossága, valamint kontextusos és többfordulós teszt. A cél a téves alrendszerek és jogosulatlan mellékhatások kizárása; egy embedding hasonlósági pontszám önmagában soha nem jogosít írásra.

## Felhasznált meglévő megoldások

- https://github.com/aurelio-labs/semantic-router
- https://docs.aurelio.ai/docs/semantic-router/v1/user-guide/components/routers
- https://qdrant.github.io/fastembed/examples/Supported_Models/
- https://legacy-docs-oss.rasa.com/docs/rasa/fallback-handoff/
- https://pypi.org/project/semantic-router/1.4.0/


## 2026-12-16 – első GitHub Actions eredmények

Forrás: https://github.com/hollosipeti/nabu-recall/actions/runs/49606481921 (commit 1da27a782a7b448bacfcce195165e829f13396cf, sikeres futás).

| Módszer | Nyers top-1 /36 | Helyes elfogadott | Helyes clarify | Téves elfogadott | Felesleges clarify | p50 / p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| TF-IDF | 25 | 12 | 3 | 3 | 18 | 0.554 / 0.731 |
| Aurelio MiniLM | 20 | 5 | 3 | 2 | 26 | 9.071 / 15.935 |

A MiniLM inicializációja 5785.982 ms, a TF-IDF inicializációja 1182.182 ms. A mérés GitHub CPU-n történt, nem HA-n. A két módszer közül egyik sem alkalmas önálló végrehajtási jogosultság meghatározására. A 36 mondatot immár megtekintettük, így további módszerválasztáshoz screening készlet, nem végleges független holdout.

A régi lokális kapuk eredményei ugyanazon 36 mondaton (helyes explicit kapu / téves explicit kapu / továbbadás az upstream agentnek):
- 3.3.0-alpha.4: 3 / 4 / 29.
- 4.0.5: 3 / 4 / 29.
- 4.1.0: 3 / 4 / 29.
- 4.1.1-alpha.2: 5 / 2 / 29.

Ez csak a lokális kapuk mérése, nem a teljes rendszer helyessége. A továbbadott esetek kimenete ismeretlen, a régebbi verziók nem rendelkeztek minden új képességgel. A mért kapuidő nem a felhasználói válaszidő. A 3.3.0-alpha.4 és alpha.2 forrásreferenciákat a futás feloldotta; a jelentésben teljes commit SHA szerepel.

### Következő kísérlet: tényleges döntési modell

`qa/semantic_decision_lab.py`: Aurelio DecisionRouter, `fastino/GLiNER2.5-multi-Decide`, 11 magyar szemantikai domain-leírással, nincs példamondat-alapú index. A kalibráció kizárólag a 21 kalibrációs mondaton történik, majd a 36 ismert screening mondaton mérünk. Nem hasonlósági modell, nem generatív LLM; a nyers pontszámokhoz nem társítunk igazolt valószínűséget. A modell mérete 287M paraméter, az aktuális RAM-igényt a GitHub runneren külön mérjük. Sem eszköz, sem adatbázis, sem fizetős API-kulcs nincs engedélyezve.

Források:
- https://huggingface.co/fastino/GLiNER2.5-multi-Decide
- https://docs.aurelio.ai/docs/semantic-router/v1/user-guide/features/decision-models

A második GitHub Actions workflow fájlja `.github/workflows/semantic-decision-experiment.yml`. A futás eredményének ellenőrzéséig a modell működése, pontossága és sebessége nincs igazolva. Az éles integráció és APP változatlan. Ha a döntési modell sem hoz érdemi előnyt, nem folytatjuk korlátlanul az embedding modellek cseréjét: strukturált OpenAI-döntés, kontextusos tisztázás és programoldali alrendszerhatárok prototípusa következik.


## GLiNER screening eredmény, 2026-12-16

Forrás: https://github.com/hollosipeti/nabu-recall/actions/runs/49743376433 (sikeres mérés).

- Nyers top-1: 14/36. Küszöbbel: 3 helyes elfogadott, 3 indokolt clarify, 0 téves elfogadott, 30 felesleges clarify.
- Medián 477.639 ms, p95 511.537 ms; inicializáció 18742.9 ms, bemelegítés 578.649 ms. GitHub CPU-n, nem az éles HA szerveren.
- A három vizsgált helyi konfiguráció egyikét sem választjuk ki éles útválasztónak. Ez nem általános ítélet minden magyar modellről.
- A CPU/RAM erőforrásjelentés az artifactban található; a RAM-érték itt nem ellenőrzött.

## Strukturált AI-terv, harmadik kísérlet

`qa/structured_intent_lab.py`: eredeti magyar mondat + legfeljebb 4 korábbi felhasználói mondat -> egy Responses API kérés, szigorú JSON Schema -> plan / clarify / no_action, sorrendben felsorolt domain és művelet, nyers időmegfogalmazás, címzett, cél, érték, feltétel, szó szerinti bizonyítékrészlet. Sem HA-eszköz, sem adatbázis, sem webes kereső nem érhető el. A sémaellenőrzés és a domain/művelet-párok ellenőrzése nem bizonyít szemantikai helyességet; a kimenet nem végrehajtási engedély. A tényleges célt, azonosítókat, időpontot és jogosultságokat később meglévő domain-kezelőknek kell validálniuk.

`qa/structured_intent_hu.json`: 32 új fejlesztői teszt, műveleti címkékkel, összetett, tagadó, idézett, szórendi és kontextusos esetekkel. Nem teljes körű, vak végleges validáció. A régi 36 mondatos összehasonlításhoz továbbra is az eredeti cloud backend használható. A többfordulós jóváhagyás hitelesített, munkamenethez kötött állapota nem része ennek a prototípusnak.

`tests/test_structured_intent_lab.py`: 14 offline szerződésellenőrzés, mockolt AI-válaszokkal. Semmilyen tényleges API-pontossági vagy HA-válaszidő állítás nem vezethető le belőlük.

A felhős teszt explicit engedélyezése és egy elérhető modell azonosítója szükséges; a kulcsot az OPENAI_API_KEY környezeti változóban kell tartani, nem a repóban. Nem használunk éles memóriaadatot. A költség és késleltetés a tényleges modellválasztás függvénye. Futtatás a meglévő izolált venv-ben:

```bash
python -m pip install openai
python qa/structured_intent_lab.py --allow-cloud --model "$NR_TEST_MODEL" --output /tmp/nr-structured.json
```

A GitHub Actions offline teszt nem kér és nem használ API-kulcsot. A valós OpenAI-mérés még nincs elvégezve. A main, a termelési APP és a HA integráció változatlan. A következő éles architekturális döntéshez külön mérendő a már meglévő API-hívások kiváltásának lehetősége; az egy tervezési hívás nem jelenti automatikusan, hogy a teljes művelethez is csak egy API-hívás kell.


## Egy hívásos APP-illesztési kísérlet

A jelenlegi `nabu_recall/server.py:manage` már eleve meghívja az `AI.manage`-t; az `AI.json_answer` az APP meglévő Chat Completions JSON-object transzportja. Az új kísérlet nem ad elé külön domain API-hívást. `qa/intent_memory_bridge_lab.py` egyetlen ilyen hívásban kéri a strukturált szándékot és a konkrét memóriarekord-javaslatot, majd közvetlenül a meglévő `management.validate_batch` függvénnyel is ellenőrzi azt. A JSON-object transzport miatt itt a programoldali sémaellenőrzés szükséges, nem állítjuk, hogy a szolgáltató szigorú JSON-sémát kényszerít ki. A prototípus nem ír adatbázist, nem importálja a szervert, nem használ éles memóriát és nem tesz elérhetővé HA-eszközöket. Érvényes szintaktikai javaslatból nem következik szemantikai helyesség vagy végrehajtási engedély.

A 20 szintetikus esetben ellenőrizzük a tényleges memóriaazonosítót és a javasolt műveletet, az eltérő alrendszereket, többféle magyar szórendet, a vegyes kérést és a hiányos hivatkozást. A teljes faktum szövegegyezése szigorú mérőszám, amely a szemantikailag azonos megfogalmazást is eltérésként jelölheti; ezeket a sorokat kézzel kell ellenőrizni.

16 offline teszt a programoldali illesztéshez. A többfordulós tisztázás végrehajtási engedélye, a session-bound megerősítés és a többi domain tényleges illesztése még nem készült el.

Az opcionális valós összehasonlításhoz azonos, ténylegesen elérhető API-modellel és külön venv-ben:

```bash
python -m pip install aiohttp
python qa/intent_memory_bridge_lab.py --allow-cloud --model "$NR_TEST_MODEL" --output /tmp/nr-combined.json
```

A már meglévő `OPENAI_API_KEY` környezeti változó használható, nem kell megosztani a kulcsot a repóval vagy a beszélgetésben. A teszt API-díjat okozhat. Az offline CI nem küld adatot OpenAI-nak. Éles módosítás vagy telepítés nincs.


## Munkamenethez kötött pontosítás és egyesített API-próba

A `qa/intent_dialogue_lab.py` csak árnyéküzem: ugyanazt a tervezőt használja, de nincs HA-kapcsolat, adatbázis vagy végrehajtási jog. A függő pontosítás az eredeti felhasználói mondatokat és a legutóbbi pontosító kérdést tartalmazza; a munkamenetkulcs a beszélgetés és a felhasználó/eszköz/szatellit kombinációja. A tervezet egyszer használható, 120 s alatt lejár, nem hosszabbodik meg a válaszra várva; legfeljebb két pontosítási kör, 32 tárolt munkamenet. Másik munkamenet, megszakítás, lejárat, ütköző párhuzamos kérés vagy hibás szolgáltatói válasz nem játszhatja újra a javaslatot. A rövid nyugtázások kis, zárt listája csak a munkamenet-védelemhez tartozik, nem általános magyar szándékfelismerés. A jelenlegi laborkód nem implementálja az éles megerősítéses commitot. A 14 offline teszt sikeres: https://github.com/hollosipeti/nabu-recall/actions/runs/49752101206.

A `qa/run_intent_experiment.py` egyetlen futtatással végzi a 20 önálló és 8 többfordulós (összesen 20 párbeszédfordulós) szintetikus tesztesetet. Legfeljebb 40 API-próbálkozás, a helyi rövid válaszok és megszakítások nem igényelnek AI-t. Két szolgáltatói hibánál leáll, részleges riportot ment. A teljes faktum-szövegegyezés szigorú ellenőrzés, ezért a REVIEW sorokat emberileg ellenőrizni kell. Az API-kulcs környezeti változóból vagy rejtett terminálbevitellel érkezik; nem kerül a riportba. Az API-modell az APP ténylegesen használt, API-ban elérhető modellazonosítója, nem feltétlenül a HA conversation agent megnevezése.

```bash
python -m pip install aiohttp
python qa/run_intent_experiment.py --allow-cloud
```

Alapértelmezett riport: `~/nabu-recall-intent-results.json`. Meglévő fájlt nem ír felül; másik név a `--output` kapcsolóval adható. A költséges API-futtatás még nem történt meg. Az offline CI nem kap kulcsot, a szintetikus adatokon kívül nincs éles adatküldés. Az APP/HA éles kódját nem módosítottuk. A következő döntési pont a valós magyar felismerési pontosság, a javaslatok kézi ellenőrzése és késleltetés mérése; a mostani sikeres mock tesztek csak a programoldali szerződést igazolják.


## Első valós API-próba, 2026-12-16

Felhasználó által futtatott szintetikus mérés, `gpt-6-luna`: 20 önálló kérésből 19 pontos egyezés, 20 párbeszédfordulóból 20 PASS, együtt 39/40. 31 API-kísérlet, 0 szolgáltatói hiba, 41782 bemeneti és 5604 kimeneti token. Az érvényes önálló kérések mediánja 1948.807 ms. Kilenc párbeszédforduló lokális, API-hívás nélkül. Ezek nem HA-végrehajtási tesztek, a vizsgált összeállítás kis fejlesztői készlet, a helyi modellek tesztkészlete eltér. A sikeres B01/B02/B10/B11/B12 a korábbi kritikus szándékfelismerési eseteket is lefedi. A B16 vegyes memória+HA lekérdezésnél ValueError jelent meg; a régi riport nem tartalmazza a konkrét okot. Nem állapítható meg, hogy a modell vagy a validator hibázott. A javaslatot elutasította, nem történt művelet. A sikeres státuszok nem jelentik, hogy minden műveleti paraméter vagy a teljes éles végrehajtási lánc ellenőrzött.

Új `--case` kapcsoló és engedélyezett, rögzített validációs hibaüzenetek. Az ellenőrzéseket nem lazítottuk. B16 célzott megismétlése:

```bash
python qa/run_intent_experiment.py --allow-cloud --model gpt-6-luna --case B16 --output ~/nabu-recall-B16-results.json
```

Egyetlen új API-kísérlet. Ha reprodukálódik, a `validation_reason` megmutatja az ismert helyi elutasítási okot. Ha sikerül, az eredeti elutasítás oka továbbra is ismeretlen, és további változatokkal vizsgálandó. Az éles integráció nem változott.


## B16 ismétlés és tényleges APP-integráció első lépcsője

B16 célzott ismétlése `gpt-6-luna`: PASS, 2934.305 ms, egy API-kísérlet, 1359 bemeneti és 341 kimeneti token. Mindkét művelet helyes (memory/update ID 8, ha/read dolgozó hőmérséklete). Az eredeti ValueError nem reprodukálódott, oka ismeretlen. Első mérés 39/40, ismétlés 1/1; nem állítunk garantált 100%-os pontosságot.

A `dev-semantic-integration` ág a kísérleti ágból készült. A mért prompt és validátor közös `nabu_recall/intent_plan.py` modulba került, a korábbi QA szkriptek ezt importálják; a Dockerfile csomagolja. A meglévő APP JSON-transport külön intent_plan teljesítmény- és tokenstatisztikát gyűjt. Az új autentikált POST /bridge/intent_preview kizárólag explicit hívásra, a meglévő memóriakeresésből összegyűjtött legfeljebb 160 jelölttel ad vissza validált, nem végrehajtható javaslatot. A lock csak a jelöltgyűjtés alatt él. A HA Bridge.intent_preview metódus a tényleges HTTP-útvonalat hívja. A ConversationEntity még nem hívja ezt; nincs automatikus többlet API-hívás, nincs változás a meglévő végrehajtásban. A preview nem commit API, nem helyettesíti a domain-specifikus jogosultságellenőrzést. A tényleges használat adatküldéssel és API-díjjal járhat, ezért egyelőre nem aktiváltuk a normál forgalomban.

A tests/test_intent_preview_http.py az éles handler regisztrációját, a bridge HTTP-kapcsolatot, tokenellenőrzést, ideiglenes titkosított adatbázist, jelöltkeresést, egy mockolt AI-hívást, valamint az írásmentességet vizsgálja. A dashboard és periodikus tanuló worker nincs elindítva. Nincs VM-követelmény: a meglévő GitHub CI futtatja a teszteket és csomagolási ellenőrzéseket. A valódi HA ConversationEntity végrehajtás, a munkamenet integráció és a commit határok további fejlesztési lépések. A main és az élő rendszer érintetlen.


## Explicit memóriaművelet: tényleges végrehajtási útvonal

Az első integrációs CI 917 tesztből 3 failure és 10 error eredményt jelzett: a közös modulban az operációs FIELDS tuple és a változtatások FIELDS set azonos névre került. Javítva a külön CHANGE_FIELDS konstanssal. Nem lazítottuk a validációt.

Az APP új, opcionális `semantic_memory: false` beállítása alapértelmezésben kikapcsolt. Bekapcsolva kizárólag a meglévő /bridge/manage által már elfogadott explicit memóriaparancsok esetében cseréli le az AI.manage hívást egy plan_memory_edit hívásra. A jelenlegi regex előkapu, a teljes törlés tiltása, a kontextuskeresés, a lock, a validate_batch, az atomi adatbázismódosítás és az igazolt válasz változatlan. Az új parser a régi műveletkategóriával ellentétes vagy vegyes javaslatot elutasítja, hiba esetén nem próbálkozik a régi parserrel. Nem engedélyezi más domain végrehajtását. A memória-specifikus prompt kiegészül a régi korlátozásokkal, ezért ezt a szűkített változatot külön valós API-mérés is igazolni fogja. Az APP/HA beszélgetési útválasztás és a többfordulós éles pontosítás még nincs kiváltva; a B01/B02 jellegű tény-előre mondatok teljes lánca még nem javított. A tesztág nincs kiadva, a main változatlan. 7 új HTTP-s tranzakciós/regressziós ellenőrzés.


## Beszélgetési szintű, izolált memóriaútválasztás

A korábbi 924 tesztes CI két hibája az AST-vel kiemelt régi manage teszt környezetében hiányzó `semantic_memory=False` változó miatt jelentkezett. Az új valódi HTTP-s manage tesztek sikeresek voltak. A régi tesztkörnyezetet az alapértelmezett kapcsolóval egészítettük ki, a viselkedési elvárásokat nem módosítottuk. Javított CI: https://github.com/hollosipeti/nabu-recall/actions/runs/49771879649.

Új, **kizárólag fejlesztői, memória-only** beszélgetési út: HA options `semantic_memory_routing=false` (alapértelmezés), APP `semantic_memory=false` (alapértelmezés). A két kapcsoló együttes engedélyezésekor, meglévő proaktív pontosítási marker hiányában az eredeti felhasználói mondat a legacy route előtti /bridge/semantic_turn végpontra jut. A szerver helyben választ jelölteket, egyetlen AI-hívással tervez, a közös validátorral ellenőriz, és a meglévő tranzakciós batch kezelővel ír. A régi teljes törlési tilalom megmarad, törléshez továbbra is egyértelmű explicit törlési előkapu kell. A javaslatot nem fogadjuk el a klienstől. Vegyes és nem-memóriaírási tervek nem hajthatók végre ebben a pilotban, nincs unrestricted upstream fallback; a felhasználó egyértelmű elutasítást kap. A még aktív régi proaktív párbeszéd kezelése változatlan. Az APP-ból érkező pontosítás jelenleg csak egyszeri kérdés, a valódi session-bound folytatási mechanizmus még nincs bekötve. A megerősített művelet naplóbejegyzése atomi processed=1 jelöléssel jön létre, így a normál learner nem játssza újra. A memória tranzakció és napló két külön művelet; naplóhibánál nincs újraírás. Mindkét eredeti tény-előre hiba szintetikus rekordokkal, valódi HTTP-végponttal és mockolt AI-val ellenőrzött tesztet kapott. 10 új HTTP-teszt és 5 HA belépési útvonalteszt; utóbbiak az aktuális függvénykódot mock környezetben futtatják, nem valós HA Core-t. A pilot nem alkalmas a teljes háztartási használatra, ezért nincs kiadás vagy telepítési kérés. A további feladat a többi domain kötött dispatchere, a kontextusfolytatás és a teljes feldolgozási idő mérése. A main változatlan.


## Szemantikai időzítő- és proaktív útválasztás

A korábbi memória-pilot teljes CI-je sikeres (49772526776). A /bridge/semantic_turn most egyetlen validált, nem memóriaírási műveletnél szűk dispatch-leírót adhat: timer read/start/pause/resume/update/cancel, reminder read/create/update/delete, travel create. A vegyes kérések és a még be nem kötött domainek advisory státuszúak, részleges írás nem történik. A HA oldalon az explicit engedélyező kapcsoló mögött a native timer az aktuális műveletnek megfelelő HA intentet kapja, frissen felépített tool-készlettel; nincs naptár, késleltetett eszközparancs, általános tool-fallback. Csak az aktuális forduló megfelelő sikeres tool-eredménye igazolhatja a műveletet. A cancel-all nem része a szemantikai pilotnak. A proaktív műveletek a meglévő handlerhez kerülnek, a travel besorolás a pontosítási draftban megmarad, és a régi címzett/trigger/jóváhagyási szabályok nem változnak. A köztes commit CI-je azért hibázott, mert a Drafts.put új paraméterét a következő commit adta hozzá; a teljes módosítás CI-je 950 teszttel, amd64/aarch64 képekkel sikeres: https://github.com/hollosipeti/nabu-recall/actions/runs/49773311654. Az egycélpontú timer cancel szigorítása külön új tesztet kapott. A HA Core és a fizikai szatellit működése, a konkrét upstream tool-paraméterek pontossága, a tényleges API-latency, a generikus szemantikai pontosítás, a naptár/HA/music/todo és mixed útvonalak még nem igazoltak. A timer és reminder dispatch jelenleg új upstream AI-feldolgozást is igényelhet; ez még nem teljes latency-optimalizálás. A main változatlan, nincs telepítési kérés, mindkét kísérleti kapcsoló alapból kikapcsolt.


## Szemantikai naptárútválasztás

A /bridge/semantic_turn egyetlen validált calendar read/create/update/delete művelethez is szűk dispatch-leírót ad. A HA oldalon az eredeti magyar mondat a már működő naptármotorhoz kerül. A direct_agenda útvonal a támogatott olvasási formák esetében elkerüli a második AI-feldolgozást. Egyéb esetekben az upstream agent csak a kiválasztott naptári eszközkészletet kapja frissen felépítve. Olvasás: kizárólag QueryCalendarTool; létrehozás: query+create; módosítás/törlés: query+edit, az edit műveleti paraméterét az eredeti turn állapotban rögzített semantic_calendar_action szerint a backend ensure_calendar_write_allowed is ellenőrzi. Az eredeti naptár-, eseményazonosító-, idő-, jogosultság- és sorozatvalidáció megmarad. Egyazon fordulóban csak egy igazolt logikai írás fogadható el, a régi előírás szerint is. A friss eszközeredmény hiányában vagy hibája esetén az upstream sikert állító szöveg helyett ellenőrzött hibaüzenetet adunk, nincs automatikus ismétlés. Külön session ellenőrzés és tool-scope visszaállítás.

A naptári teljes sorozat törlését nem tévesztjük össze a memória tömeges törlésével: a meglévő explicit naptári célra vonatkozó szabály szerint a kérés eljuthat a naptárkezelőhöz, de a memóriatörlés bulk tiltása megmarad. A naptári sorozattörlés korábbi teljes megerősítő mondatot és ETag-egyezést igénylő védelme változatlan. A rövid természetes megerősítés, a január 6-tól jellegű idővalidáció korábban észlelt hibájának teljes reprodukciója és javítása még nem igazolt. Ezekhez külön párbeszéd- és naptármotor-tesztek szükségesek. A vegyes és a még be nem kötött domainek továbbra sem hajthatók végre ebben a pilotban. A normál működés kikapcsolt alapbeállítások esetén nem változik. Új HTTP dispatch-, HA dispatch-, tool-scope-, action guard- és fresh-result tesztek; nem valódi HA Core vagy Google Calendar műveletek. Az éles rendszer és main változatlan.


## Szemantikai memória-visszakeresés

A naptárútvonal utolsó CI-je sikeres (49774749929). A standalone memory/read művelet a semantic_turn válaszában opcionális, legfeljebb 6 ellenőrzött keresőkifejezést is visszaad. A keresőkifejezéseket ugyanaz a tervezői API-hívás állítja elő; a külön keresőkifejezés-generáló API-hívás így kihagyható. Az érvénytelen vagy hiányzó hintnél megmarad a régi search_terms útvonal, nincs újrapróbált írás. A recall endpoint csak engedélyezett APP-kapcsoló esetén használja a validált hintet. A meglévő teljes memóriaállományban keresés, napló-időablak, aktuális preferencia/ownership, AI evidence selection, elavult assistant history mask és az exact readback megmarad. A HA szemantikai memóriaolvasás a meglévő recall eredményt használja, és a válasz előállításához kizárja az összes élő toolt, így nincs naptár-, web-, eszköz- vagy zenevezérlési művelet. API-hiba különbözik a találat hiányától; nincs automatikus másik domain fallback.

A normál AI-keresési lánc régen search_terms + recall, most planner (benne search_terms) + recall; a külön tervező bevezetése mellett nem adunk hozzá harmadik APP AI-hívást. Ez nem igazol abszolút gyorsulást a korábbi stabil rendszerhez képest. Egyértelmű helyi preferencia és pontos strukturált válasz továbbra is rövidítheti a láncot, de a pilot első tervezői hívása ilyen esetben többlet lehet. Az új prompt valós API-val még nem validált, a fallback és a hívásszám mockolt providerrel, valódi HTTP és adatbázis mellett ellenőrzött. Az általános kontextusfüggő pontosítás, a vegyes kérések és a nem memória jellegű útvonalak további feladatok. Az új metrikák közé bekerült az intent_plan, semantic_turn_total és intent_preview_total. A semantic_search_terms kiegészítő számláló (nem önálló lezáró recall útvonal), a dashboard/export skip arány nevezője ezért nem tartalmazza. A main és az éles rendszer érintetlen.


## Szemantikai natív HA-eszközkezelés

Az előző memória-visszakeresési integráció utolsó teljes CI-je sikeres (49783132083). A standalone ha/read és ha/control kérés külön dispatch útvonalat kapott. Egyetlen ha/control művelethez a tervező ugyanabban az API-hívásban választhat ha_intent értéket a korlátozott natív műveletlistából: HassTurnOn, HassTurnOff, HassLightSet, HassClimateSetTemperature, HassSetPosition, HassFanSetSpeed. Más domain/művelet esetében a natív hint elutasított; hiányzó control hint esetében nincs végrehajtás. A HA oldali allowlist egyezését teszt ellenőrzi. Az eredeti magyar mondat és a HA user/device/satellite context változatlanul továbbadódik a meglévő Assist agentnek. A natív Assist entity matching és exposure szabályok megmaradnak, nincs közvetlen service-hívás vagy jogosultság-kiterjesztés. Az olvasás csak GetLiveContext/HassGetState/HassClimateGetTemperature eszközöket kap; a vezérlés ezek mellett pontosan a kiválasztott natív műveletet. A generikus on/off wrapper csak explicit támogatott eszközdomaint enged, a hívás megkezdése után ugyanazon fordulóban nincs újabb vezérlési kísérlet, API-újraépítés vagy timeout esetén sem. Friss action_done és nem üres success, részleges hiba nélkül szükséges a megerősítéshez. A natív eszközazonosítás és az egyes/többes számú világítási célpont szabálya továbbra is az Assist és az eredeti utasítások feladata; a fizikai végállapot és a tényleges entitáskiválasztás nem igazolt a mock CI-ben. A prompt kiegészítése sem önálló jogosultság- vagy célpontbizonyíték. A natív vezérlés itt két modellfeldolgozást igényelhet (tervező + meglévő upstream). A jelenlegi pilot nem enged tetszőleges script/service, zene, lista vagy vegyes útvonalat. A kapcsolók alapértelmezésben kikapcsoltak; main és éles rendszer érintetlen. Natív referenciák: https://contributors.home-assistant.io/core/internals/built-in-intents/ és https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/llm.py . A valódi HA-verzióval, szatellittel és a kibővített prompt valós API-jával külön ellenőrzés szükséges.


## Spotify és natív médialejátszás szemantikai útválasztása

Az előző natív HA fejlesztés teljes CI-je sikeres (49784991126). A standalone music művelethez a tervező ellenőrzött music_mode mezőt ad: read/library,state; play/artist,track,album,playlist; control/pause,resume,next,previous,volume,volume_relative,mute,unmute. A szerver nem hajt végre zeneműveletet, a HA az eredeti utterance és context továbbadásával választ a létező, Assist számára engedélyezett eszközökből. Az APP és HA mode allowlist egyezését teszt ellenőrzi. Nem telepítünk Music Assistantot, nem módosítjuk a SpotifyPlus, Spotify Connect, LinkPlay konfigurációt vagy a már működő script YAML-t; a meglévő HA instrukcióban konfigurált alapértelmezett provider és player megmarad.

Az artist kizárólag script__spotify_artist_playback, a saját listák olvasása kizárólag script__spotify_library. Saját playlist indítása: library + media_player__play_media; track/album: media_player__search_media + media_player__play_media. Csak az aktuális sikeres keresésből származó Spotify URI, media_content_type és ugyanazon player target használható; saját listáknál az aktuális könyvtárból kapott URI és playlist típus. A konkrét player nevének megadása kötelező a native media eszközöknél. A library script csak egyszer, a keresés legfeljebb háromszor, a végrehajtási kísérlet csak egyszer hívható; timeoutnál sincs automatikus ismétlés. A pause/resume és hangerő stb. kiválasztott natív media intentet használja, nincs Bluetooth/source switching, tetszőleges script vagy más domain. Friss, megfelelő tool-eredmény hiányában nincs sikerállítás. Az artist script fix célpontú: eltérő célpontnál pontosítás szükséges; ezt jelenleg a tervező és upstream instrukció támogatja, nem determinisztikus célellenőrzés. A tesztelt valódi HA forrásban a native media toolok neve és search/play séma: https://github.com/home-assistant/core/blob/dev/homeassistant/components/media_player/llm.py . A korábban látott Spotify Library és artist script válaszformátumát mockoljuk. A tényleges HA-ban elérhető toolok, az alapértelmezett lejátszó helyes feloldása, a script eredményformátuma és fizikai lejátszás ellenőrzése hátravan. A stop szándék a pause funkcióhoz kapcsolható, önálló natív stop nincs ebben az allowlistben. A kétlépcsős AI-végrehajtás teljesítménye még nem mért. Kísérleti kapcsolók továbbra is kikapcsolva; main és éles rendszer érintetlen.


## Szemantikai feladat- és bevásárlólisták

Az előző Spotify CI sikeres (49787591683). A standalone todo/read,create,update,delete útvonal az eredeti HA listakezelést használja. Az update ebben a pilotban kizárólag teljesítettnek jelölés, a create egy tétel hozzáadása, delete egy tétel eltávolítása. A todo__get_items natív olvasóeszköz mellé csak az aktuális művelethez tartozó HassListAddItem, HassListCompleteItem vagy HassListRemoveItem kerülhet. A completion/delete előtt friss, status=all lekérdezés szükséges ugyanazon a néven kiválasztott listáról; a wrapper ellenőrzi a találat egyediségét és a natív UID-t használja. A hibás új lekérdezés érvényteleníti a korábbi snapshotot, az írási kísérlet után nincs automatikus ismétlés. Egyetlen listaelem-művelet, nincs tömeges törlés, átnevezés, újranyitás vagy egyéb service fallback. Az azonos címkék közötti választásnál a modell által már kiválasztott UID eredeti felhasználói szándékhoz kötése nem determinisztikus; a pontosítási szabály és a tényleges HA matching további valós ellenőrzést igényel. A mennyiség megőrzése upstream instrukció és a változatlan tool-argumentum tesztje; nem valós nyelvi bizonyíték. A natív tool szerződés ellenőrzéséhez https://github.com/home-assistant/core/blob/dev/homeassistant/components/todo/llm.py és intent.py szolgált. 1029/1029 automatikus teszt, a két APP-architektúra ellenőrzése sikeres: https://github.com/hollosipeti/nabu-recall/actions/runs/49788299841.

## Kibővített production planner valódi API-szűrés

A qa/run_semantic_pilot.py a jelenlegi APP intent_plan.plan_request függvényét hívja memory_pilot=True módban, a tényleges AI transporttal. 20 régi összehasonlító eset + 18 új szintetikus fejlesztői screening eset, legfeljebb 38 fizetett API-kísérlet, két provider/transport-hibánál megszakítás. Nincs HA vagy DB, nincs végrehajtás, a report authorization=False. A kontextusos B19 eset közvetlenül a plannernek adja a szintetikus előzményt, nem igazolja az éles session folytatását. A grading külön jelöli a döntést, az akciók sorrendjét, a HA/music hintet, a memory read keresőkifejezés meglétét, a memória action/ID egyezését és a szó szerinti memória-proposal egyezést; az exact eltérés nem automatikusan szemantikai hiba, és az ID-egyezés nem igazolja a teljes új tény helyességét. B16 és P16 csak tervezési szinten tesztelhetők; a mixed és other végrehajtás még nem aktív. A report a planner forrásfájl SHA256 értékét és a mért időt/tokenhasználatot is tartalmazza. A program szintetikus adatokkal fut, a kulcsot rejtve kéri vagy a környezetből olvassa, nem tárolja. A dry-run nem igényel kulcsot és nem hív providert. Futtatás a dev-semantic-integration ágon, külön környezetben:

```bash
python qa/run_semantic_pilot.py --allow-cloud --model gpt-6-luna --output ~/nabu-recall-pilot-results.json
```

A valós API-mérés még nem futott le. A main, az éles APP és integráció változatlan.


## Kibővített valós API-mérés és válaszséma-korrekció

A felhasználó által 2026-12-16-án futtatott gpt-6-luna report: 38/38 végrehajtott tervezési eset, 34/38 exact és plan PASS, 38 API-kísérlet, 0 provider error, 72 466 input és 7 139 output token, report szerinti valid tervek mediánja 1861.542 ms, maximum 3895.277 ms. B-készlet 18/20, P-készlet 16/18. B18 no_action a várt clarify helyett, nincs művelet vagy memory proposal (az éles tömeges törlési előkapu külön tilt); B20 Evidence not present in current utterance; P06 Unexpected recall terms for non-read plan; P09 Unexpected combined response. A három elutasított nyers válasz nem szerepel a reportban, ezért a konkrét hibás mezők/idézet nem rekonstruálhatók. B01/B02/B16 sikeres, a mixed végrehajtás ettől még nem aktív. Az APP/HA végrehajtást nem mérte ez a teszt.

A korábbi kétkulcsos envelope + feltételes kivételek prompt helyett a memory_pilot egyetlen teljes PILOT_SCHEMA-t és öt felső szintű kulcsot ír elő: plan, memory_changes, recall_terms, ha_intent, music_mode. Inaktív hint null; a parser kompatibilitási okból elfogadja a korábbi elhagyást is, nem null kereszt-domain hintet továbbra is elutasít. A lokális validátor, memória-ID és pontos evidence ellenőrzés változatlan. Egy műveletnél teljes eredeti current_utterance idézés, több műveletnél pontos részlet; a tömeges memóriatörléshez explicit clarify utasítás (grading változatlan). A provider továbbra is JSON-object módban fut; nem állítjuk, hogy a szolgáltató strict schema enforcementet végez. Nyolc új szintetikus schema regressziós teszt, egy többes case selection teszt. A célzott API-futtatás B01, B03, B16, B18, B20, P04, P06, P09 eseteket vizsgál (8 hívás maximum), a korábbi report nem módosul. Nincs éles telepítés; a valós ismétlés szükséges a javítás igazolásához.


## Célzott valós API-ismétlés és passzív keresési hint kezelése

A második gpt-6-luna report: 7/8 exact és plan PASS, 8 API-kísérlet, 0 provider error, 18 678 input, 1864 output token. B18/B20/P06/P09 mind PASS, B03/B16/P04 kontrollok PASS; B01 elutasítva Unexpected recall terms for non-read plan okkal (5529.405 ms). A valid tervek mediánja 1944.968 ms, maximuma 4507.508 ms; az eredeti max_ms csak a validált tervekre vonatkozik. A B01 visszautasított nyers terve nem szerepel a reportban. Ez az ismétlés nem új teljes 38-es mérés, ezért nem számolunk belőle új teljes pontosságot.

A visszatérő felesleges recall_terms az olvasási kereséshez tartozó passzív opcionális metaadat, nem végrehajtható művelet. A teljes plan és memory_changes validálása után csak standalone memory/read művelethez vetítjük ki az ellenőrzött keresőkifejezéseket. Más érvényes tervnél eldobás és discarded_hints=["recall_terms"] diagnosztikai jelzés, a szöveg maga nem kerül dispatcherbe vagy végrehajtó promptba. A rossz memória-ID, pontatlan evidence, ismeretlen top-level kulcs, és nem oda tartozó aktív ha_intent/music_mode továbbra is elutasítás. A korábbi reject elvárásokat explicit az új passzív-hint szerződésre módosítottuk, hozzáadva a hibás memória-ID, evidence és aktív routing-hint negatív kontrollokat. Nincs új prompt, regex, vagy extra AI-hívás.

A szintetikus QA runner hibánál kizárólag engedélyezett mezőneveket, művelettípusokat, számlálókat és evidence-egyezési booleanokat tartalmazó response_shape diagnosztikát ad, nyers model output és érzékeny szöveg nélkül. A valid terv időmérése mellett az összes API-kísérlet mediánját és maximumát is közli; a grading változatlan. A discarded_hint_cases listában jelzi az eldobott hinttel elfogadott eseteket. Következő célzott valós teszt: B01, B03, B16, P06. A main és az élő rendszer változatlan; a korábbi teljes 38-as eredmény továbbra is 34/38, nem utólagos 38/38.


## Passzív hint-korrekció: célzott valós API-igazolás

A harmadik, négyes gpt-6-luna futás: 4/4 plan és exact PASS, 4 API-kísérlet, 0 provider error, 9344 input és 1166 output token. B01 2816.870 ms, B03 2094.087 ms, B16 3705.099 ms, P06 2046.085 ms; összes kísérlet mediánja 2455.479 ms, maximuma 3705.099 ms. A report planner_sha256 értéke 65a660e3cccdf57b0aa818b5897bd86fa46c0827afc5166824b01d3af1f6d8bc. B01 ismét felesleges recall_terms mezőt kapott, de a teljes terv és a konkrét memóriajavaslat validálása után a passzív hint eldobásra került (discarded_hint_cases=["B01"]). A megfelelő ID=7, update és a pontos új tény, a meglévő színinformációval együtt, egyezett. B03-nál a valóban szükséges keresőkifejezések megmaradtak, B16 két külön művelete és memóriajavaslata, P06 library módja is egyezett. A javítás tehát a valós provider válaszán is igazolt, nem csak mock teszten. Az eredeti teljes screening eredménye változatlanul 34/38; a célzott ismétlések nem bizonyítanak általános 100%-os megbízhatóságot. Az AI-tervezési stabilizáció ezen mérföldkövét lezárjuk, további terminálos ismétlés most nem szükséges. A legutóbbi teljes CI sikeres: https://github.com/hollosipeti/nabu-recall/actions/runs/49794068907. Következő: általános kérdések elkülönített végrehajtása, majd többfordulós pontosítás, összetett kérések és a teljes útvonal sebességének vizsgálata. A B16 és a többi mixed kérés éles végrehajtása még nincs bekötve. Main és éles rendszer érintetlen.


## Általános kérdések szemantikai útválasztása

Az egyetlen other/answer művelet a semantic_turn válaszában dispatch leírót kap. A HA a meglévő upstream conversation agentet használja az eredeti utterance és user/device/satellite context átadásával, a meglévő semantic_memory_read_scope segítségével üres natív Assist tool-készlettel. Nem kér külön memory recall-t és nem küld új retrieved memory contextet a válaszadó modellnek. A régi beszélgetési előzmény továbbra is rendelkezésre áll, de nem használható aktuális élő adat igazolására vagy korábbi művelet ismétlésére. A jelenlegi pilot általános kérdéseinél nincs élő webes keresés; friss, ellenőrzött adat hiányában az upstream instrukció szerint ezt közölni kell. Az upstream provider saját natív tooljai és a válasz tényszerűsége a valós HA/AI ellenőrzés része marad. Friss tool_call/tool_result, session eltérés, üres válasz vagy timeout esetén nincs igazolt válasz, nincs unrestricted fallback.

A sikeres válasz megmarad a 45 napos naplóban, a /bridge/turn opcionális journal_only=true paraméterrel, amely a szemantikai APP-kapcsoló mellett atomikusan processed=True állapotú naplóbejegyzést hoz létre, és nem ütemez automatikus tanulást. A normál log API alapértelmezett viselkedése változatlan. Az általános kérdés nem jogosít fel tartós tény létrehozására. Az előzetes tervező továbbra is használja a meglévő korlátozott memóriajelölt-listát (a jelöltátadás minimalizálása későbbi optimalizálás). 2 HA dispatch-, 4 valódi HTTP és 9 izolált conversation/naplóteszt. Az önálló általános kérdések bekerültek a pilotba; mixed végrehajtás, többfordulós általános pontosítás, valós teljes válaszidő és fizikai HA-teszt hátravan. A két kísérleti kapcsoló alapból kikapcsolt, main és az élő rendszer változatlan. Nem szükséges új terminálos API-futtatás ehhez a változtatáshoz: a P16 tervezési besorolása már PASS volt a korábbi valós screeningben, a mostani változás a végrehajtási réteg.


## Többfordulós szemantikai memória-pontosítás

Az általános kérdések teljes CI-je sikeres (49795761646). A semantic_dialogue.py az APP-ban szerveroldali, rövid életű pontosítási állapotot kezel, a korábbi QA párbeszédlab és a meglévő proaktív session_key mintája alapján. A bridge a conversation ID mellett az autentikált HA integrációtól kapott user/device/satellite scope-ot és explicit continuation flaget használja. Ez munkamenet-elkülönítés, nem hangalapú személyazonosítás. Nincs kliens által beküldött terv vagy előzmény, nincs elmentett végrehajtható proposal. A draft egyszer használható, abszolút 120 másodperces, legfeljebb két pontosító kérdés, 32 tárolt draft és 32 folyamatban lévő scope; az indokolatlan igen/nem és halasztó rövid válaszok helyi védelme a QA policyból származik, nem új domain regex-lista. Igen önmagában nem szolgáltat hiányzó tényt. A HA a continue_conversation=True jelzést adja, a marker eltérő scope-nál nem folytatható. A későn megérkező provider-válasz, lejárat, provider-hiba és a draft újrajátszása nem vezethet a korábbi terv végrehajtásához. Ugyanabban a scope-ban párhuzamos feldolgozás busy válaszú. Új, continuation=False kérés nem örökli a régi draftot.

A folytatás mindig friss memóriakeresést és egy új plan_request hívást végez, az eredeti felhasználói mondatokkal és az utolsó asszisztensi pontosító kérdéssel. A meglevő programoldali memória-validátor és tranzakció marad. A jelen szakasz csak egyetlen remember/update memóriaműveletet enged a folytatásból. Törlés, másik domain vagy mixed terv esetén a draft lezárul, a teljes kérést újra kell mondani; a HA oldalon is külön blokkoljuk az esetleges continuation dispatch választ. A nem szemantikai régi proaktív párbeszéd prioritását nem írjuk felül. A pontosítási kérdések és a sikeres memória-válaszok processed=True naplóbejegyzések, nem indítanak új automatikus tanulást. A kétlépcsős pontosítás még nem teljes többfordulós általános referensfeloldás: a naptári rövid megerősítés és a többi domain következő fejlesztési feladat. A terv szemantikai helyessége továbbra is a modell és az eredeti kérés értelmezésének függvénye; a mock tesztek nem bizonyítanak minden természetes nyelvi válaszra helyes felismerést.

A HA marker és az APP/HTTP/DB tesztek új ellenőrzései: friss memóriaadat megőrzése, scope eltérése, lejárat, késői provider-válasz, párhuzamos hívás, ismétlés, visszavonás, megerősítés, új kérés, törlési tilalom, körszám-limit, napló. A köztes 1078 tesztes futás (49813379549) egyetlen tesztbeállítás-hibája az invalid scope ellenőrzésnél kikapcsolt semantic_memory flag miatt adott 503 volt a várt 400 helyett; javítva, a termelési ellenőrzési sorrend nem változott. A main és az élő rendszer változatlan. Az új production continuation promptot még nem ellenőriztük élő API-val.


## Rövid naptári sorozattörlési megerősítés

A korábbi memória-pontosítás utolsó teljes CI-je sikeres (49813782864). A szemantikai naptári delete útvonalon a teljes sorozat törlésének első fordulója a meglévő CalendarEngine és Google provider ellenőrzéseit használja. Az egyértelműen feloldott HA naptár, eredeti dátum és cím, explicit series scope, eredeti felhasználói szöveg és Assist assistant kontextus mellé a Google szülő ID és ETag kerül. A tényleges tool-elutasítás után jelenik meg a pontos címet és naptárnevet tartalmazó jóváhagyási kérdés. Az állapot a HA chat sessionhöz, user/device/satellite scope-hoz, integration entryhez és upstream agenthez kötött, egyszer felhasználható, 120 s alatt lejár. A rövid „Megerősítem!” vagy „Igen!” már elegendő ehhez az egy konkrét kérdéshez. A rövid válaszok felismerése csak az aktív megerősítésnél fut, nem új domain router. A visszavonás lezárja, a bizonytalanság megtartja az eredeti határidőt, az összetett vagy megváltoztatott kérés teljes új mondatot igényel. Lejárt vagy más munkamenet nem hívhatja a motort. A folytatás nem tesz új AI-kérést: a már validált edit paramétereket használja, a jelenlegi HA konfiguráció és jogosultságok ellenőrzésével, az eredeti teljes kérés backend-validációjával, friss eseményfeloldással, pontos parent/ETag-egyezéssel, és a meglévő Google If-Match védelemmel. Nincs automatikus ismétlés vagy másik műveletre váltás; a fogyasztott draft visszajátszása külön elutasított. A legacy teljes megerősítő mondat útvonala változatlan. Az új mechanizmus csak explicit teljes sorozattörlésre vonatkozik; a following scope első alkalomnál teljes sorozattá váló esete új egyértelmű kérést igényel. Az általános többdomaines pontosítás és a január 6-tól jellegű idővalidáció külön feladat. Szimulált motorral és a tényleges védelmi függvénnyel futó új tesztek, nem valódi Google törlés. A HAOS/Assist fizikai működést nem igazolja. Main és éles rendszer érintetlen.

A felhasználó nyelvi pontosítása (2026-12-16): a „Biztosan töröljem ...?” kérdésre természetes válasz a „Biztos”, „Biztosan”, „Igen”, „Persze”. A naptári rövid jóváhagyási policy ezeket és egyértelmű rövid változataikat elfogadja; a kérdőjel, tagadás, feltételes vagy más műveletet tartalmazó válasz nem jóváhagyás. Csak az aktív, azonosított sorozattörlési draft kontextusában érvényes; az eredeti célpont, ETag, lejárat, session és egyszeri végrehajtás ellenőrzése változatlan. Az új regressziós teszt a tényleges válaszfelismerést kapcsolja a szimulált végrehajtási útvonalhoz. Nincs új AI-hívás.


## Magyar párbeszéd-minőségi audit (2026-12-16)

A felhasználó észrevétele alapján nem elegendő a kód által elfogadott szólistákra épített PASS: a ténylegesen kimondott kérdéshez természetesen illeszkedő válaszokat kell tesztelni. Első célzott forrásaudit, nem teljes repository-audit:
- `conversation.py` / `tests/test_proactive_dialogue.py`: a setup tényleges draft-kérdése "Kit emlékeztessek?", de a test_single_recipient_yes az "igen" választ egy címzett esetén elfogadandónak deklarálja. A kérdés-válasz pár nyelvileg hibás; egyetlen címzettnél a kérdésnek konkrét személyre vonatkozó igen/nem kérdésnek kell lennie (és a tényleges felajánlott személyhez kell kötni).
- `nabu_recall/server.py` semantic_turn a reply_kind approval esetén mindig újramondja az aktív draft kérdését; nincs kérdéstípus-különbség. Ez helyes "Hová került?" esetén, de hibás "A garázsra gondolsz?" esetén. A régi QA-lab test_yes_no_clarification_still_no_authorization ("A naptári találkozóra gondolsz?" -> "Igen!") ezzel szemben elfogad egy advisory tervet. A QA lab és a production continuation policy eltér; a korábbi lab PASS nem bizonyít éles párbeszédet.
- `proactive_confirmation.py`, `calendar_mutation.py`, `semantic_dialogue.py`: különálló igenlő / bizonytalan / visszavonó policyk, eltérő szókinccsel. Pl. "Persze, hogy igen" a naptári javítás után elfogadott, reminder mentésnél nem; "Nem biztos" nincs az is_undecided listában, ezért naptári draftot lezár. `proactive_draft.py` normalize_reply eltávolít kérdőjeleket, és a régi is_cancel/is_undecided nem vizsgálja őket önállóan.
- `proactive_delivery.py` "Nyugtázáshoz mondd, hogy rendben." vezényszó, nem kérdés. `proactive_reply.py` ACK zárt készlet; `tests/test_proactive_delivery.py` test_exact_reply_parser explicit elutasítja az "Igen" választ. Nyugtázás nem egyenlő elvégzéssel; a kérdés típusát a kívánt művelethez kell igazítani. A snooze WORDS készletből hiányzik több természetes szám (pl. tizenkettő, tizenhét).
- `qa/intent_dialogue_hu.json` 8 párbeszéd / 20 user forduló, rögzített user reply, de az előző generált kérdés minőségét nem értékeli; `qa/run_intent_experiment.py` státusz/route/actions/ids/authorization alapján pontoz. A mock HTTP és HA tesztek főként szerződést, állapotot, izolációt és műveleti eredményt vizsgálnak, nem a kérdés-válasz nyelvi illeszkedést. Szándékosan rossz válaszok negatív kontrollként maradjanak, pozitív természetes párnak ne számítsanak.

Javasolt következő mérföldkő: a pontosítások strukturált kérdéstípusának és ténylegesen felkínált opciójának rögzítése, természetes magyar teljes párbeszéd-corpus (pozitív, negatív, módosító, bizonytalan, témaváltó válasz), közös rövid válaszértelmezés a megfelelő kérdés kontextusában, bizonytalan esetben szemantikai értelmezés csak javaslatként. Minden műveleti scope/ETag/ID/jogosultság/lejárat ellenőrzés maradjon. A nyelvi audit során nem módosítottuk a végrehajtási policykat, nem írjuk át az eddigi eredményeket. A fő fejlesztés további bővítése előtt ezt a hiányosságot célszerű rendezni.
