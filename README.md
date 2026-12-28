<h1>
  <img src="Pics/icon.png" width="72" align="center" alt="Nabu Recall ikon">
  Nabu Recall – memória a Home Assistant hangasszisztenséhez
</h1>

**Aktuális MAIN kiadás: APP 4.2.0, HA-integráció 4.2.1.** Magyar nyelvű, AI-alapú tartós emlékezet, 45 napos beszélgetési napló és intelligens naptárkezelés a Home Assistant Assist számára. A Nabu Recall a már működő OpenAI Conversation ügynököt egészíti ki, nem helyettesíti a Home Assistantot vagy a natív eszközvezérlést.

## Mit tud a jelenlegi kiadás?

| Funkció | Állapot |
| --- | --- |
| Tartós emlékek mentése, visszakeresése, javítása, egyenkénti törlése | Élőben ellenőrizve |
| Aktuális és korábbi emlék megkülönböztetése, vegyes HA- és memóriakérések | Élőben ellenőrizve |
| 45 napos kereshető beszélgetési napló, AI-tanulás, jelszóval védett Web UI | Beépített képesség; tágabb automatikus tanulási és karbantartási esetek külön ellenőrzendők |
| Naptár: lekérdezés, egyedi esemény létrehozása, átütemezése, törlése | Élőben ellenőrizve, a tényleges alapértelmezett naptárral |
| Google Naptár: heti sorozat létrehozása, lekérdezése, egy alkalom törlése, teljes sorozat megerősített törlése | Élőben ellenőrizve; szükséges az opcionális Google-bővítés |
| HA-eszközállapotok és -vezérlés, két fizikai hangasszisztens közös memóriája | Élőben ellenőrizve |
| Natív HA-időzítő, lejárati jelzés | Élőben ellenőrizve a fizikai hangasszisztensen |
| Spotify-listák lekérdezése | Élőben ellenőrizve a megfelelően konfigurált HA-környezetben; nem önálló Nabu Recall Spotify-integráció |
| Teljes sorozat módosítása, „ettől az alkalomtól kezdve” átütemezés/törlés, ritkább naptári esetek | A kódban megtalálható, de ebben a kiadási körben nem teljes körűen élőben igazolt |
| Spotify tényleges lejátszás indítása/leállítása | A HA meglévő integrációjától/automatizálásától függ; a 3.3.1 elfogadási körében nem tesztelt |

### Ami nincs a 4.2.0-ban

A **proaktív emlékeztető, a Waze-alapú indulási emlékeztető, a címzett- és jelenlétfüggő telefonos/hangos kézbesítés, a nyugtázás és halasztás, valamint a proaktív Lovelace Agenda kártya** nem része ennek a kiadásnak. A 4.x fejlesztési változatban ezek megvalósításán dolgoztunk, de az alapfunkciók megbízhatósága miatt visszatértünk az ellenőrzött 3.3.x működéshez. A korábbi kód és dokumentáció [külön archív ágon](https://github.com/hollosipeti/nabu-recall/tree/archive-main-4.1.0-before-3.3.1) megmarad. Az egyszerű natív HA-időzítő ettől függetlenül működik. A naptári esemény létrehozása önmagában nem jelent Nabu Recall által ütemezett értesítést.

A Proactive-kísérlet lezárult. Új funkció fejlesztése előtt a főág alapfunkcióinak aktuális működését kell igazolni. [Állapot és ellenőrzési feladatok](docs/STATUS_HU.md).

## 1. Hogyan működik?

- **APP (HAOS alkalmazás):** titkosított helyi adatbázis, 45 napos forgó napló, tartós emlékek kiválasztása, keresése és kezelése, Web UI.
- **HA-integráció:** a Nabu Recall beszélgetőügynök összekapcsolja a memóriát és a naptári eszközöket a már meglévő OpenAI Conversation ügynökkel. Natív HA-eszközvezérlés továbbra is az eredeti ügynökön keresztül történik.
- A tartós tények nem járnak le a 45 napos naplóval együtt. A módosított vagy törölt értéket a történeti napló még tartalmazhatja, de nem szabad aktuális tényként kezelni.

## 2. Amire szükséged lesz

- Home Assistant OS (vagy HA-alkalmazásokat támogató telepítés). A kiadási teszt HA 2026.12.2 alatt történt; a HACS manifest minimuma 2026.11.0, nem minden HA-verzió és hardver volt élőben tesztelve.
- Működő OpenAI Conversation beszélgetőügynök, engedélyezett Assist LLM API-val, OpenAI Platform API-kulccsal.
- A HA helyes időzónája (magyarországi használatnál Europe/Budapest).
- Opcionálisan írható, konfigurált HA-naptár. Az ismétlődő események kibővített kezeléséhez a Google Calendar integráció és a Recall Google-bővítése szükséges.

Az APP saját modellbeállítása alapértelmezetten `gpt-4.1-mini`; a HA OpenAI Conversation válaszadó modelljét a felhasználó a HA-ban választja ki. A Nabu Recall meglévő OpenAI Instructions mezőjét nem írjuk át. A ChatGPT-előfizetés nem helyettesíti az API-használat díjazását.

## 3. Telepítés

**A következő telepítési parancsok a stabil MAIN csatornát célozzák.** A meglévő 4.1.0 APP-ot ne telepítsd újra; az eredeti repositoryban frissítsd, ellenőrzött mentés után.

**Ha a Nabu Recall már fut:** ne töröld a meglévő APP-ot, ne telepítsd új instance-ként és ne adj hozzá másik repositoryt csak a verziószám miatt. A [frissítési útmutató](#4-frissítés-és-visszaállítás) szerint járj el.

### 3.1 HAOS alkalmazás

![Alkalmazásbolt](Pics/setupapps.png) ![Telepítés](Pics/installapp.png)

1. Nyisd meg a **Beállítások → Alkalmazások → Alkalmazások telepítése → ⋮ → Adattárak** menüt (a feliratok HA-verziótól és nyelvtől függhetnek).
2. Új, éles telepítés esetén add hozzá a stabil repository URL-jét: `https://github.com/hollosipeti/nabu-recall`.
3. Telepítsd a Nabu Recall alkalmazást.

![Alkalmazás konfigurációja](Pics/app.png)

4. Az alkalmazás **Konfiguráció** lapján add meg:

| Mező | Beállítás |
| --- | --- |
| `openai_api_key` | OpenAI Platform API-kulcs |
| `openai_model` | Alapérték: `gpt-4.1-mini`; a bevált modellbeállítást ne állítsd át indokolatlanul |
| `bridge_token` | Legalább 32 karakteres véletlen belső kapcsolati token; generálható: `openssl rand -hex 32` |
| `dashboard_password` | Jelszó az APP Web UI-jához |

5. Mentsd a konfigurációt, indítsd el az APP-ot. Az **OPEN WEB UI** gombbal ellenőrizhető az állapot.
6. A 8765 és 8766 portokat ne tedd ki a külső hálózatra. A belső HA-kapcsolat elegendő.

### 3.2 HA-integráció

A második komponens a Home Assistant fájlrendszerébe kerül; nem az APP részeként települ. Készíts mentést, majd a **Home Assistant Terminal** felületén futtasd (a telepítő forrása [itt ellenőrizhető](install_integration.sh)):

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh && sh /tmp/install_nabu.sh main
```

A telepítő csak a Nabu Recall integrációt cseréli, a korábbi integrációt `/config/nabu_recall_backups` alatt megőrzi. Az APP-hoz, a memóriaadatokhoz és az OpenAI Instructions mezőhöz nem nyúl. Ellenőrizd a kiírt manifestben a 4.2.1 verziót, majd:

```sh
ha core restart
```

### 3.3 Az integráció beállítása és az Assist kiválasztása

1. **Beállítások → Eszközök és szolgáltatások → Integráció hozzáadása → Nabu Recall**.
2. Válaszd az előzőleg működő **OpenAI Conversation** beszélgetőügynököt (például a HUN ügynököt). Ne töröld az eredeti ügynököt.

![Integráció beállítása](Pics/integration.png)

3. A belső APP-címhez az alkalmazás **Információ** lapján látható Hostname kell, nem a HA általános gépneve.

![Hostname](Pics/hostname.png)

   A mező formája: `http://HOSTNAME:8765`. Helyettesítsd a HOSTNAME szót a tényleges APP-hostnévvel.
4. Add meg a korábban beállított `bridge_token` értéket. Szükség esetén válaszd ki az alapértelmezett írható naptárat.
5. **Beállítások → Hangasszisztensek** alatt a használt pipeline beszélgetőügynöke legyen **Nabu Recall – memória**, ne közvetlenül a régi OpenAI Conversation. A két vagy több fizikai asszisztens pipeline-ja is használhatja ugyanezt az integrációt és APP-ot.
6. Az első próba legyen természetes kérés: „Jegyezd meg, hogy a próbadoboz a garázs polcán van!” Új beszélgetésben: „Hol van a próbadobozom?” Az APP Web UI-ján is ellenőrizd a mentést. Az egyértelmű próbaemléket később célzottan törölheted.

### Opcionális webkeresés (5.0.1-alpha.2)

A webkeresésről az üzemeltető dönt. A **Beállítások → Eszközök és szolgáltatások → OpenAI Conversation** alatt a Recallhoz kiválasztott beszélgetőügynök beállításaiban kapcsold be vagy ki a **Web search** opciót. Az engedélyezett HA-vezérlés maradjon kizárólag **Assist**. A pipeline-on továbbra is a **Nabu Recall – memória** legyen kiválasztva.

Bekapcsolva az OpenAI ugyanazon beszélgetésben használja a szolgáltatói webkeresést, amelyben a Recall-eszközöket is eléri. A webes hívás kontextusa nincs technikailag elkülönítve a beszélgetés privát tartalmától. Ha ez az adatvédelmi feltétel számodra nem elfogadható, hagyd kikapcsolva. A Recall mindkét állásban működik.

## 4. Frissítés és visszaállítás

**3.3.1 / korábbi 3.3.1-alfa használói:** a recovery APP-csatorna (`recovery-3.3.0-baseline`) továbbra is 3.3.1. Nincs szükség a recovery APP eltávolítására vagy cseréjére. A 4.2.0 kizárólag a MAIN repository frissítése; a két APP saját adatbázisa nem egyesül.

1. Készíts ellenőrzött HA-mentést az APP adataival, konfigurációjával és a HA-integrációval. [Mentés és visszaállítás](docs/SAFE_CLEANUP_HU.md).
2. Frissítsd az **ugyanazon repositoryhoz tartozó meglévő** APP-ot a HA alkalmazásboltban. Ha az Update nem jelenik meg, frissítsd az alkalmazásbolt adatait (`ha store reload`). Ne válts APP-ot automatikusan.
3. A HA integrációt külön frissítsd a 3.2. pont parancsával, majd Core restart.
4. A MAIN frissítése után ellenőrizd az APP 4.2.0 és az integráció 4.2.1 verzióját, az APP elérhetőségét, a megmaradt memóriát, a naptárt és a natív eszközvezérlést.

**4.1.0-ról 4.2.0-ra:** a Home Assistant a kisebb 3.3.1-es verziót nem kínálja normál frissítésként egy telepített 4.1.0-ra. A 4.2.0 verziószáma ezért nagyobb, futtatókódja a bevált 3.3.1-é. A meglévő APP repositoryja, slugja, adatbázisa, kulcsa és beállításai megmaradnak. A [kötelező adatmegőrzési kapu](docs/UPGRADE_410_HU.md) a tényleges 4.1.0 kóddal létrehozott SQLCipher adatbázist ellenőrzi a 4.2.0 konténerben, tiszta és WAL-os állapotban (mindkét esetben 252/252 tartós sor változatlan; minden kapcsolódó ellenőrzés PASS). Ez nem igazolja előre minden egyedi élő adatbázis állapotát: a frissítés előtt ellenőrzött mentés és utána tulajdonosi ellenőrzés szükséges. **Ne távolítsd el az APP-ot és ne töröld az adatait.** A korábbi proaktív feladatok nem futnak a 4.2.0-ban; a HA-beli proaktív konfigurációt nem töröljük és megőrzéséhez a Core mentése is szükséges.

**Visszaállítás:** a telepítő menti az integráció korábbi mappáját. Az APP és az adatai célzott visszaállítása ellenőrzött HA-mentést igényelhet. Naptárban már végrehajtott módosítást egy kód-visszaállítás nem von vissza. A meglévő `recovery-3.3.0-baseline` APP-csatorna változatlanul elérhető a korábban telepített példányok számára.

## 5. Memória és Web UI

A Nabu Recall APP **OPEN WEB UI** gombjával, a `dashboard_password` megadásával érhetők el a tartós emlékek, a 45 napos napló, a diagnosztika és a memóriakezelési műveletek. A munkamenet 10 percig érvényes a bejelentkezéstől.

![Memória Web UI](Pics/webui2.png)

| Kérés | Várt működés |
| --- | --- |
| „Jegyezd meg, hogy a tartalék elemek a kamra felső polcán vannak!” | Tartós mentés |
| „Hol tartom a tartalék elemeket?” | Aktuális tény visszakeresése |
| „Javítsd ki a tartalék elemekről tárolt emléket, mert most a garázsban vannak!” | Célzott módosítás |
| „Töröld azt a tárolt emléket, amely a tartalék elemek helyéről szól!” | Egyetlen azonosított tartós emlék törlése |
| „Hol tartottam korábban a tartalék elemeket?” | Történeti visszakeresés, ha a napló megőrizte |
| „Hány fok van most a garázsban, és hol tartom a tartalék elemeket?” | Friss szenzoradat és tartós emlék egy válaszban |

A valódi mentést a Web UI-n ellenőrizheted. Nem minden beszélgetésből lesz tartós emlék; az automatikus tanulás háttérben történhet. A hangos tartósemlék-törlés csak egyértelműen azonosított emlékekre, egyenként végezhető. A történeti napló törlése külön művelet, nem azonos a tartós tény törlésével.

A Web UI-ban külön jóváhagyással karbantartási javaslatokat, naplóarchiválást és kiválasztott forgómemória-bejegyzések végleges törlését is kezelheted. A végleges naplótörlés nem visszavonható az APP-on belül; a védett (feldolgozatlan vagy aktív emlékhez hivatkozott) sorok nem törölhetők. A támogatott karbantartási műveletek visszavonási feltételei eltérnek. [Karbantartási útmutató](docs/SAFE_CLEANUP_HU.md).

Az adatbázis és kulcsa: `/data/recall.sqlite3`, `/data/recall.key` az APP konténerben. SQLCipher-titkosítás; a két fájl együtt szükséges a mentéshez. A memória a családtagok között közös, nincs megbízható beszélőazonosítás. Ne tárolj jelszót, hozzáférési kulcsot, banki vagy érzékeny személyazonosító adatot. Az AI-feldolgozás OpenAI API-hívásokat használ.

## 6. Naptár – beállítás és használat

Az integráció **Konfigurálás / Beállítások** felületén válassz alapértelmezett írható naptárat. Ha be van állítva, új eseménynél nem szükséges minden alkalommal a naptár nevét megadni. A többi Assist számára kitett naptár lekérdezhető, és megfelelő jogosultsággal, név szerint célozható. Ha hiányzik a szükséges információ, az asszisztensnek pontosítania kell.

| Természetes magyar kérés | Művelet |
| --- | --- |
| „Milyen eseményeim lesznek a naptáramban holnap?” | Friss lekérdezés |
| „Írd be a naptáramba holnap délután négytől fél ötig a műszaki megbeszélést!” | Egyszeri létrehozás |
| „Tedd át a holnapi műszaki megbeszélést délután öt órára a naptáramban!” | Átütemezés, időtartam megtartása |
| „Mikor kezdődik és mikor ér véget holnap a műszaki megbeszélésem?” | Esemény időpontja |
| „Töröld a naptáramból a holnapi műszaki megbeszélést!” | Célzott törlés |

Időszakos lekérdezések (nap, hét, hétvége, hónap, dátumtartomány) és egész napos események is szerepelnek a rendelkezésre álló kódban; a teljes 3.3.1 elfogadási kör nem minden kombinációt ismételt meg. A cím szerinti dátum nélküli keresés alapértelmezett jövőbeli ablaka 365 nap; a megadott dátumot nem szabad ennek részeként elnyelni. Időzített eseménynél, ha csak a kezdés ismert, az alapértelmezett időtartam 30 perc. Fontos bejegyzéseknél mindig nézd meg a tényleges naptárállapotot.

### Google Calendar – ismétlődő események (opcionális)

A HA natív naptártámogatása providerenként eltér. A Google-bővítés a működő HA Google Calendar integráció OAuth-munkamenetét használja, külön Nabu Recall OAuth-beállítás nélkül. Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás → **Kísérleti Google Naptár-módosítás engedélyezése**. Csak megfelelő jogosultságú írható Google-naptárral használható. A kapcsoló neve a felületen továbbra is „Kísérleti”.

| Élőben elfogadott művelet | Példa |
| --- | --- |
| Heti sorozat létrehozása | „Hozz létre a naptáramban egy műszaki próba nevű eseménysorozatot! Az első alkalom holnap délelőtt tíztől tizenegyig legyen, majd hetente ismétlődjön, összesen három alkalommal!” |
| Sorozat lekérdezése | „Melyik napokon lesznek a műszaki próba eseménysorozat alkalmai a naptáramban?” |
| Egy alkalom törlése | „Töröld a naptáramból a műszaki próba eseménysorozat december 27-i alkalmát, de a többi alkalmat hagyd meg!” (a dátumot igazítsd a tényleges eseményhez) |
| Teljes sorozat törlése | „Töröld a naptáramból a teljes műszaki próba eseménysorozatot!” |

A teljes sorozatot a rendszer csak a konkrét sorozatra előkészített megerősítés után törli. Ugyanabban a beszélgetésben két percen belül válaszolj **„Igen!”** vagy **„Nem!”**. A bizonytalan vagy nem érthető válasznál visszakérdezés történhet; biztonságos megszakítás is elfogadható. Nem kell hosszú, szóról szóra ismételt formulát mondani.

**Korlát:** egy alkalom átütemezése, teljes sorozat átnevezése vagy időváltoztatása és a dátumtól kezdődő `following` műveletek kódja létezik, de az összes ilyen élő eset még nem igazolt. Nem minden ismétlődési szabály, kivételt tartalmazó sorozat, meghívottas vagy speciális Google-esemény támogatott. A sorozat kettéválasztása több API-hívást igényel, nem egyetlen atomi művelet. Ha a válasz bizonytalan vagy részleges műveletet jelez, ellenőrizd a naptárt, ne ismételd meg vakon az írást.

A HA Fejlesztői eszközök → Sablonok felületén az adott naptár natív képességei például `{{ state_attr('calendar.esemenyek', 'supported_features') }}` segítségével ellenőrizhetők (1 = létrehozás, 2 = törlés, 4 = módosítás; a bitértékek összeadódnak). A Google-bővítés ettől külön ellenőrzi a jogosultságot és az esemény alkalmasságát.

## 7. Natív HA-funkciók és OpenAI-utasítások

Az eszközvezérléshez az eredeti OpenAI Conversation ügynök megfelelő eszközei, területei, aliasai és Assist-kitettsége szükséges. Például „Kapcsold fel a lámpát a garázsban!”, „Nyitva van most a garázsajtó?”, „Állíts be egy húsz másodperces időzítőt!”. A natív időzítő nem proaktív emlékeztető. A Spotify-listázás és lejátszás a felhasználó meglévő HA-integrációjára épül, nem a Nabu Recall önálló zenei szolgáltatása.

A saját általános stílus-, magyar nyelvi és HA-eszközvezérlési utasításaid a HA OpenAI Conversation **Instructions** mezőjében maradjanak. A Nabu-specifikus memória- és naptárszabályokat a repó automatikusan betölti; ne másold őket a HA mezőjébe. [Pontosan melyik utasítás hol található?](NABU_RECALL_PROMPT.md)

## 8. Hibakeresés

| Probléma | Mit ellenőrizz? |
| --- | --- |
| Az integráció nem csatlakozik | Fut-e az APP, helyes-e a belső Hostname + :8765 és az azonos bridge token? |
| Az asszisztens nem emlékszik | A pipeline Nabu Recall ügynököt használ-e, a Web UI-n ténylegesen megjelent-e az emlék, van-e API-hiba? |
| A Web UI nem enged be | Az APP konfigurációs `dashboard_password` mezőjét használod-e? A munkamenet nem járt-e le? |
| Nem működik a naptárírás | Alapértelmezett írható naptár, Assist API, provider képességei, Google-bővítés a sorozatokhoz. |
| Nem működik a Waze-emlékeztető vagy az Agenda | Ezek nem részei a 3.3.1/4.2.0 működésnek. Nem konfigurációs hiba. |
| Nem található vagy nem igazolt eseménymódosítás | A tényleges naptárállapotot ellenőrizd; ne adj ki azonnal ismételt írást. |
| A régi verzió látszik HA-ban | APP és integráció külön verzió; a Core restart és a megfelelő APP-repository szükséges. |
| Hangon más eszközt ért meg | Ellenőrizd a Trace-ben a felismert szöveget, a HA terület/alias neveket és a HA Instructions eszközazonosítási szabályait. |

## 9. Ellenőrzések és fejlesztés

A 4.2.0 a 2026. december 19-én elfogadott 3.3.1-alpha.2 APP és 3.3.1-alpha.6 integráció futtatási logikája, új funkciók hozzáadása nélkül. **42/42 élő elfogadott próba** (32 REST, 4 garázs, 6 fizikai hangpróba), **453/453 automatizált teszt**, HAOS konténerépítés és szerverimport PASS. A 32 REST-kérés átlaga 6,24 másodperc, a medián 6,93 másodperc, STT/TTS nélkül. A 4.2.0 adatmegőrzési kapuja is sikeres ([CI 50502168412](https://github.com/hollosipeti/nabu-recall/actions/runs/50502168412)); a 4.1.0-val létrehozott két titkosított tesztadatbázis minden tartós emléke megmaradt. Az éles 4.1.0 → 4.2.0 frissítés utáni tulajdonosi adatellenőrzés és élő újramérés még szükséges. Nem általános pontossági vagy sebességgarancia: ismételt teljesítmény-, token- és háttértanulásmérés még nyitott.

- [Aktuális státusz és ismert korlátok](docs/STATUS_HU.md)
- [Helyreállítási napló](docs/RECOVERY_HU.md)
- [Élő magyar regresszió](qa/HA_REGRESSION_HU.md) és [további QA-eszközök](qa/README.md)
- [Minőségbiztosítási kapu](docs/QUALITY_GATE_HU.md), [fejlesztői szabályok](AGENTS.md)
- [Változásnapló](nabu_recall/CHANGELOG.md), [korábbi fejlesztéstörténet](HISTORY.md)

A main a stabil használati alap. A fejlesztés külön ágon történik; sem a tárolt adatok, sem az APP azonosítója nem változhat indokolatlanul. A következő fejlesztés feltétele a főág éles ellenőrzése és a tulajdonos jóváhagyása. A [HISTORY.md](HISTORY.md) tartalmazza a lezárt kísérletek tanulságait.

Licenc: [MIT](LICENSE).
