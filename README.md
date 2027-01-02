<h1>
  <img src="Pics/icon.png" width="72" align="center" alt="Nabu Recall ikon">
  Nabu Recall – memória a Home Assistant hangasszisztenséhez
</h1>

**Kiadási verziópár: APP 5.3.5 + HA-integráció 5.3.7.** AI-alapú tartós emlékezet, 45 napos beszélgetési napló, naptárkezelés és opcionális Agenda a Home Assistant Assist számára. A Nabu Recall a meglévő OpenAI Conversation ügynököt egészíti ki.

Az Agenda a meglévő naptáreseményekhez rendeli a személyt, helyszínt és az opcionális indulási emlékeztetőt. [5.2.2 migráció és visszaállítás](docs/AGENDA_522_MIGRATION_HU.md)

## Mi változott a 4.x óta?

| Terület | Újdonság |
| --- | --- |
| Eszközválasztás | Az OpenAI Conversation választ natív HA-, memória-, naptár- vagy Agenda-eszközt a teljes kérés alapján. A Python ellenőrzi és hajtja végre a műveletet. |
| Tartós memória | Önálló objektum- és tényazonosítók, célzott frissítés, részleges és teljes objektumtörlés. A többi tény megmarad. |
| Régi emlékek | Az összetett szöveges sorok megmaradnak; szükség esetén auditált felbontás és módosítás egy tranzakcióban. |
| Történeti napló | Az aktuális és korábbi tények elkülönítése, a törölt értékek visszatanulásának akadályozása. |
| Naptár | Függő tervezetek, pontosítás, korrekció, visszavonás, ismert helyszínek használata, kétirányú egész napos/időzített átalakítás. |
| Google Naptár | Egy alkalom, teljes sorozat vagy adott alkalomtól kezdődő módosítás és törlés, célzott törlési megerősítés. |
| Adatvédelem | Titkosított helyi API-kulcstár, auditált memóriaműveletek, tranzakciók és ismétlésvédelem. |
| Agenda | Opcionális, állítható magasságú Lovelace-kártya, személyhez rendelhető programok és időzített indulási emlékeztető Waze-menetidővel. |

Az Agenda a meglévő HA-naptáreseményekhez ad opcionális indulási emlékeztetőt. A naptári esemény csak egyszer, a megadott vagy az alapértelmezett naptárban jön létre; az Agenda nem vezet második eseménypéldányt. A személy és a helyszín nem kötelező. Az **Eszközök és szolgáltatások → Nabu Recall → Konfigurálás** menüben választhatók a naptárak, személyek, telefonok, mentett helyszínek és Waze-beállítások. A kártyát az irányítópult grafikus kártyaválasztójában keresd **Nabu Recall Agenda** néven. [Agenda beállítása](docs/AGENDA_PHASE1_HU.md).

Az 5.3.0-ban a kártyáról időzített vagy egész napos eseményt hozhatsz létre, és megerősítés után törölhetsz egy egyszeri eseményt. [Kártyaműveletek](docs/AGENDA_PHASE1_HU.md#esemény-létrehozása-és-törlése-a-kártyán)

Telefonos próbaüzenethez adminisztrátorként indítsd az **Agenda próbaértesítés** műveletet, és válassz egy Agendában beállított személyt vagy add meg a telefon értesítési célját. [A telefonos próbaértesítés lépései](docs/AGENDA_PHASE1_HU.md#telefonos-próbaértesítés)

## 1. Hogyan működik?

- **APP (HAOS alkalmazás):** titkosított helyi adatbázis, 45 napos forgó napló, tartós emlékek kiválasztása, keresése és kezelése, Web UI.
- **HA-integráció:** a Nabu Recall beszélgetőügynök összekapcsolja a memóriát és a naptári eszközöket a már meglévő OpenAI Conversation ügynökkel. Natív HA-eszközvezérlés továbbra is az eredeti ügynökön keresztül történik.
- A tartós tények nem járnak le a 45 napos naplóval együtt. A módosított vagy törölt értéket a történeti napló még tartalmazhatja, de nem szabad aktuális tényként kezelni. Az APP a visszavonási segédtáblát helyben használja. Az eredeti naplórészlet kifejezett történeti kérdésre az OpenAI-feldolgozás része lehet. [Törölt tények és az átnézendő tanulás](nabu_recall/DOCS.md#a-törölt-tények-és-az-átnézendő-tanulás-kezelése)

## 2. Amire szükséged lesz

- Home Assistant OS (vagy HA-alkalmazásokat támogató telepítés). A HACS manifest minimuma 2026.11.0, nem minden HA-verzió és hardver volt élőben tesztelve.
- Működő OpenAI Conversation beszélgetőügynök, engedélyezett Assist LLM API-val, OpenAI Platform API-kulccsal.
- A HA helyes időzónája (magyarországi használatnál Europe/Budapest).
- Opcionálisan írható, konfigurált HA-naptár. Az ismétlődő események kibővített kezeléséhez a Google Calendar integráció és a Recall Google-bővítése szükséges.

Az APP saját modellbeállítása például `gpt-6-luna`; a HA OpenAI Conversation válaszadó modelljét a felhasználó a HA-ban választja ki. A Nabu Recall meglévő OpenAI Instructions mezőjét nem írjuk át. A ChatGPT-előfizetés nem helyettesíti az API-használat díjazását.

## 3. Telepítés

**A főági stabil verziópár az 5.3.5 APP és az 5.3.7 HA-integráció.** Az APP az alkalmazásboltból frissíthető. Az integráció kézi telepítése a [3.2. pontban](#32-ha-integráció) szerepel.

**Ha a Nabu Recall már fut:** ne töröld a meglévő APP-ot, ne telepítsd új instance-ként és ne adj hozzá másik repositoryt csak a verziószám miatt. A [frissítési útmutató](#4-frissítés-és-visszaállítás) szerint járj el.

### 3.1 HAOS alkalmazás

![Alkalmazásbolt](Pics/setupapps.png) ![Telepítés](Pics/installapp.png)

Új HAOS-példányhoz add hozzá a `https://github.com/hollosipeti/nabu-recall` tárolót az alkalmazásboltban, majd telepítsd az 5.3.5 APP-ot. Meglévő APP esetén a jelenlegi azonosító és adatkönyvtár megtartásával, az alkalmazásboltban frissíts.

![Alkalmazás konfigurációja (korábbi képernyőkép)](Pics/app.png)

*Az 5.0.0-ban a kulcsot már nem a Supervisor konfigurációjában kell megadni.*

4. Az alkalmazás **Konfiguráció** lapján add meg:

| Mező | Beállítás |
| --- | --- |
| `openai_model` | Példa: `gpt-6-luna`; a bevált modellbeállítást ne állítsd át indokolatlanul |
| `bridge_token` | Legalább 32 karakteres véletlen belső kapcsolati token; generálható: `openssl rand -hex 32` |
| `dashboard_password` | Jelszó az APP Web UI-jához |
| `recall_search_mode` | `reference` a korábbi kereséshez, `combined` a kombinált út bekapcsolásához. Mentés után indítsd újra az APP-ot. |
| `developer_mode` | Alapérték: `false`. Bekapcsolva elérhető a kijelölt sorok törlése mindkét memórianézetben és a teljes tesztmemória törlése a Memóriakezelésben. |

5. Mentsd a konfigurációt, indítsd el az APP-ot. Az **OPEN WEB UI** gombbal nyisd meg a jelszóval védett dashboardot. A **Rendszer → API-kulcs** menüpontban add meg az APP OpenAI Platform API-kulcsát; a titkosított helyi kulcstárból a felület nem jeleníti meg újra az értéket. Frissítéskor ellenőrizd a korábbi kulcs migrációját.
6. A 8765 és 8766 portokat ne tedd ki a külső hálózatra. A belső HA-kapcsolat elegendő.

A **Tartós emlékek** fül egy kártyán mutatja az összetartozó mezőket. A **45 napos napló** felületén az **Átnézendő** szűrővel láthatod a tanuláshoz ellenőrzendő sorokat. A **Memóriakezelés → Ismétlések keresése** helyben fut. A régi, szöveges emlékekhez külön AI-elemzés indítható.

### 3.2 HA-integráció

Az 5.3.7 integráció kézi telepítéséhez használd a főági telepítőt a Home Assistant Terminalban. A [verziózott HACS-kiadás](https://github.com/hollosipeti/nabu-recall/releases/tag/v5.3.3) a v5.3.3 integrációt tartalmazza.

```sh
curl -fsSL https://raw.githubusercontent.com/hollosipeti/nabu-recall/main/install_integration.sh -o /tmp/install_nabu.sh
sh /tmp/install_nabu.sh main
```

A kézi telepítő a korábbi integráció mappáját a `/config/nabu_recall_backups` alatt tárolja.

#### Kötelező teljes Home Assistant Core-újraindítás

A Nabu Recall HA-integráció minden telepítése, frissítése és visszaállítása után kötelező a **teljes Home Assistant Core-újraindítás**. Ez a HACS-os és a kézi eljárásra is vonatkozik. A Home Assistant Terminal felületén futtasd:

```sh
ha core restart
```

Az integráció újratöltése, az APP újraindítása és a böngésző frissítése önmagában nem tölti be az új integrációs kódot a Core-ba. Várd meg, amíg a Home Assistant ismét elérhető, majd ellenőrizd az integráció verzióját és folytasd az Assist beállításával vagy próbájával.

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

### Opcionális webkeresés (5.0.1)

A webkeresésről az üzemeltető dönt. A **Beállítások → Eszközök és szolgáltatások → OpenAI Conversation** alatt a Recallhoz kiválasztott beszélgetőügynök beállításaiban kapcsold be vagy ki a **Web search** opciót. Az engedélyezett HA-vezérlés maradjon kizárólag **Assist**. A pipeline-on továbbra is a **Nabu Recall – memória** legyen kiválasztva.

Bekapcsolva az OpenAI ugyanazon beszélgetésben használja a szolgáltatói webkeresést, amelyben a Recall-eszközöket is eléri. A webes hívás kontextusa nincs technikailag elkülönítve a beszélgetés privát tartalmától. Ha ez az adatvédelmi feltétel számodra nem elfogadható, hagyd kikapcsolva. A Recall mindkét állásban működik.

## 4. Frissítés és visszaállítás

**Ne töröld a meglévő APP-ot, ne telepítsd új példányként és ne válts repositoryt a frissítéshez.** A régi recovery csatorna (`recovery-3.3.0-baseline`, 3.3.1) külön telepítés; a két adatbázis nem egyesül automatikusan.

| APP | HA-integráció | Mire számíthatsz |
| --- | --- | --- |
| 5.3.5 | 5.3.7 | Agenda-események létrehozása és törlése normál fiókkal, a naptárjogosultság alapján. |
| 5.3.5 | 5.3.5 | Korábbi stabil verziópár. Műveleti nyomvonal, visszakérdezés ütköző emléknél és Supervisor-socketes kulcsmigráció. |
| 5.3.4 | 5.3.3 | Megújult APP Web UI, csoportosított emlékekkel és fejlesztői takarítással. |
| 5.3.3 | 5.3.3 | Korábbi stabil verziópár. Agenda-naptárszínek és pontos visszajelzés a mentés ellenőrzésének időtúllépésekor. |
| 5.3.2 | 5.3.2 | Korábbi stabil verziópár. Mentett munkahely feloldása és pontosabb memóriaszerkesztési jelöltlista. |
| 5.3.1 | 5.3.1 | Korábbi stabil verziópár. Naplókeresés, átnézendő tanulás, lámpapontosítás és APP-kapcsolat újrahasználata. |
| 5.3.0 | 5.3.0 | Korábbi stabil verziópár. Azonosítós memóriatörlés, kombinált keresés és naptárműveletek az Agenda-kártyán. |
| 5.2.3 | 5.2.9 | Korábbi stabil verziópár. |
| 5.2.3 | 5.2.3 | Teljes Agenda-frissítés, tartós címtényből is feloldható kézi esemény. |
| 5.2.3 | 5.2.2 | Átmeneti állapot az APP frissítése után. A meglévő Assist- és naptári műveletek a korábbi útvonalakon működnek. |
| 5.2.0 | 5.2.3 | A HA és a mentett Agenda-helyek továbbra is használhatók. A tartós címtényhez frissítsd az APP-ot is. |

1. Az éles frissítés előtt készíts teljes, visszaállítható Home Assistant-mentést a Core-konfigurációval, valamint az APP adatbázisával, titkosítási és kulcstárkulcsaival és beállításaival együtt. Ellenőrizd a mentés olvashatóságát és a visszaállításhoz szükséges hozzáférést. [Mentés és visszaállítás](docs/SAFE_CLEANUP_HU.md).
2. Frissítsd az APP-ot **5.3.5-re** az alkalmazásboltban. Ellenőrizd a ténylegesen futó APP-verziót a dashboardon.
3. Frissítsd a **HA-integrációt 5.3.7-ra** a [3.2. pont főági telepítőjével](#32-ha-integráció). A működés ellenőrzése előtt végezd el a [kötelező teljes Home Assistant Core-újraindítást](#kötelező-teljes-home-assistant-core-újraindítás).
4. Ellenőrizd az **5.3.5-ös APP** és az **5.3.7-os HA-integráció** verzióját, a kulcstár állapotát, a megmaradt tartós emlékeket és naplót, az Assist-kapcsolatot, a naptárt és az eszközvezérlést. Ha használod az Agenda mobilértesítését, ellenőrizd a tényleges beérkezést egy kijelölt telefonon.

Az adatmegőrzési kapu a 4.1.0, az 5.2.0, az 5.2.3, az 5.3.0, az 5.3.1, az 5.3.2, az 5.3.3 és az előző stabil 5.3.4 APP-kóddal létrehozott SQLCipher-mintákat használja, tiszta és WAL-os állapotban is. A régi API-kulcsot az APP a titkosított kulcstárba migrálja, és ellenőrzi a régi Supervisor mező eltávolítását. A korábbi mentések még tartalmazhatják a régi kulcsot.

**Visszaállítás:** az egymáshoz tartozó APP-adatokat, kulcsokat és Core-integrációt az ellenőrzött korábbi mentésből állítsd vissza. A telepítő a korábbi integráció mappáját külön is megőrzi. A visszaállított integráció ellenőrzése előtt várd meg a [teljes Core-újraindítást](#kötelező-teljes-home-assistant-core-újraindítás). Az időközben újonnan mentett emlékek elveszhetnek; a külső naptárban már végrehajtott írást a kód visszaállítása nem vonja vissza. A [4.1.0 → 4.2.0 adatmegőrzési kapu](docs/UPGRADE_410_HU.md) történeti referencia.

## 5. Memória és Web UI

A Nabu Recall APP **OPEN WEB UI** gombjával, a `dashboard_password` megadásával érhetők el a tartós emlékek, a 45 napos napló, a diagnosztika és a memóriakezelési műveletek. A munkamenet 10 percig érvényes a bejelentkezéstől.

A **Rendszer → Mi történt?** oldalon a legutóbbi beszélgetés kérdése, válasza és műveleti nyomvonala együtt látható. A **Hibajelentés letöltése** fejlesztői módban tartalmazza a beszélgetés szövegét is, a felismerhető hitelesítő adatok kitakarásával.

![Memória Web UI](Pics/webui2.png)

| Kérés | Várt működés |
| --- | --- |
| „Jegyezd meg, hogy a tartalék elemek a kamra felső polcán vannak!” | Tartós mentés |
| „Hol tartom a tartalék elemeket?” | Aktuális tény visszakeresése |
| „Javítsd ki a tartalék elemekről tárolt emléket, mert most a garázsban vannak!” | Célzott módosítás |
| „Töröld azt a tárolt emléket, amely a tartalék elemek helyéről szól!” | Egyetlen azonosított tartós emlék törlése |
| „Jegyezd meg, hogy a próbakábelem sárga, és a garázsban van!” | Szín és hely külön tényként |
| „Felejtsd el, hogy hol van a próbakábelem!” | Csak a hely törlése, a szín megmarad |
| „Hol tartottam korábban a tartalék elemeket?” | Történeti visszakeresés, ha a napló megőrizte |
| „Hány fok van most a garázsban, és hol tartom a tartalék elemeket?” | Friss szenzoradat és tartós emlék egy válaszban |

Ha egy új mentési kérés ütközik egy meglévő ténnyel és a csere bizonytalan, az Assist visszakérdez. A kifejezett javítás külön forduló nélkül menthető. A valódi mentést a Web UI-n ellenőrizheted. Nem minden beszélgetésből lesz tartós emlék; az automatikus tanulás háttérben történhet. A hangos törlés célzott tulajdonságra, emlékazonosítóra vagy egy azonosított tárgy összes tartós tényére vonatkozhat. Bizonytalan tárgynál vagy hatókörnél pontosítás szükséges. A történeti napló törlése külön művelet, nem azonos a tartós tény törlésével.

A Web UI-ban külön jóváhagyással karbantartási javaslatokat, naplóarchiválást és kiválasztott forgómemória-bejegyzések végleges törlését is kezelheted. A végleges naplótörlés nem visszavonható az APP-on belül; a védett (feldolgozatlan vagy aktív emlékhez hivatkozott) sorok nem törölhetők. A támogatott karbantartási műveletek visszavonási feltételei eltérnek. [Karbantartási útmutató](docs/SAFE_CLEANUP_HU.md).

Fejlesztői módban elérhető a teljes tesztmemória végleges ürítése. Csak elkülönített tesztrendszerben, ellenőrzött mentés után használd.

Az adatbázis és kulcsa: `/data/recall.sqlite3`, `/data/recall.key` az APP konténerben. SQLCipher-titkosítás; az adatbázis és kulcs együtt szükséges a mentéshez. Az API-kulcstár külön fájljai is szükségesek: `/data/key_vault/openai.sqlite3` és `/data/key_vault/openai.key`. A teljes mentés érzékeny adat. A memória a családtagok között közös, nincs megbízható beszélőazonosítás. Ne tárolj jelszót, hozzáférési kulcsot, banki vagy érzékeny személyazonosító adatot. Az AI-feldolgozás OpenAI API-hívásokat használ.

## 6. Naptár – beállítás és használat

Az integráció **Konfigurálás / Beállítások** felületén válassz alapértelmezett írható naptárat. Ha be van állítva, új eseménynél nem szükséges minden alkalommal a naptár nevét megadni. A többi Assist számára kitett naptár lekérdezhető, és megfelelő jogosultsággal, név szerint célozható. Ha hiányzik a szükséges információ, az asszisztensnek pontosítania kell.

| Természetes magyar kérés | Művelet |
| --- | --- |
| „Milyen eseményeim lesznek a naptáramban holnap?” | Friss lekérdezés |
| „Írd be a naptáramba holnap délután négytől fél ötig a műszaki megbeszélést!” | Egyszeri létrehozás |
| „Tedd át a holnapi műszaki megbeszélést délután öt órára a naptáramban!” | Átütemezés, időtartam megtartása |
| „Mikor kezdődik és mikor ér véget holnap a műszaki megbeszélésem?” | Esemény időpontja |
| „Töröld a naptáramból a holnapi műszaki megbeszélést!” | Célzott törlés |

Időszakos lekérdezések (nap, hét, hétvége, hónap, dátumtartomány) és egész napos események is szerepelnek a rendelkezésre álló kódban; nem minden eseménytípus és kombináció ellenőrzött. A cím szerinti dátum nélküli keresés alapértelmezett jövőbeli ablaka 365 nap; a megadott dátumot nem szabad ennek részeként elnyelni. Időzített eseménynél, ha csak a kezdés ismert, az alapértelmezett időtartam 30 perc. Fontos bejegyzéseknél mindig nézd meg a tényleges naptárállapotot.

### Google Calendar – ismétlődő események (opcionális)

A HA natív naptártámogatása providerenként eltér. A Google-bővítés a működő HA Google Calendar integráció OAuth-munkamenetét használja, külön Nabu Recall OAuth-beállítás nélkül. Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás → **Kísérleti Google Naptár-módosítás engedélyezése**. Csak megfelelő jogosultságú írható Google-naptárral használható. A kapcsoló neve a felületen továbbra is „Kísérleti”.

| Élőben elfogadott művelet | Példa |
| --- | --- |
| Heti sorozat létrehozása | „Hozz létre a naptáramban egy műszaki próba nevű eseménysorozatot! Az első alkalom holnap délelőtt tíztől tizenegyig legyen, majd hetente ismétlődjön, összesen három alkalommal!” |
| Sorozat lekérdezése | „Melyik napokon lesznek a műszaki próba eseménysorozat alkalmai a naptáramban?” |
| Egy alkalom törlése | „Töröld a naptáramból a műszaki próba eseménysorozat december 27-i alkalmát, de a többi alkalmat hagyd meg!” (a dátumot igazítsd a tényleges eseményhez) |
| Teljes sorozat törlése | „Töröld a naptáramból a teljes műszaki próba eseménysorozatot!” |

A teljes sorozatot a rendszer csak a konkrét sorozatra előkészített megerősítés után törli. Ugyanabban a beszélgetésben két percen belül válaszolj **„Igen!”** vagy **„Nem!”**. A bizonytalan vagy nem érthető válasznál visszakérdezés történhet; biztonságos megszakítás is elfogadható. Nem kell hosszú, szóról szóra ismételt formulát mondani.

**Korlát:** az egy alkalomra, teljes sorozatra és adott alkalomtól kezdődő átütemezés/törlés célzott esetei élőben igazoltak; nem minden kombináció ellenőrzött. Nem minden ismétlődési szabály, kivételt tartalmazó sorozat, meghívottas vagy speciális Google-esemény támogatott. A sorozat kettéválasztása több API-hívást igényel, nem egyetlen atomi művelet. Ha a válasz bizonytalan vagy részleges műveletet jelez, ellenőrizd a naptárt, ne ismételd meg vakon az írást.

A HA Fejlesztői eszközök → Sablonok felületén az adott naptár natív képességei például `{{ state_attr('calendar.esemenyek', 'supported_features') }}` segítségével ellenőrizhetők (1 = létrehozás, 2 = törlés, 4 = módosítás; a bitértékek összeadódnak). A Google-bővítés ettől külön ellenőrzi a jogosultságot és az esemény alkalmasságát.

## 7. Natív HA-funkciók és OpenAI-utasítások

Az eszközvezérléshez az eredeti OpenAI Conversation ügynök megfelelő eszközei, területei, aliasai és Assist-kitettsége szükséges. Például „Kapcsold fel a lámpát a garázsban!”, „Nyitva van most a garázsajtó?”, „Állíts be egy húsz másodperces időzítőt!”. A natív időzítő nem proaktív emlékeztető. A Spotify-listázás és lejátszás a felhasználó meglévő HA-integrációjára épül, nem a Nabu Recall önálló zenei szolgáltatása.

A saját általános stílus-, magyar nyelvi és HA-eszközvezérlési utasításaid a HA OpenAI Conversation **Instructions** mezőjében maradjanak. A Nabu-specifikus memória- és naptárszabályokat a repó automatikusan betölti; ne másold őket a HA mezőjébe. [Pontosan melyik utasítás hol található?](NABU_RECALL_PROMPT.md)

## 8. Hibakeresés

| Probléma | Mit ellenőrizz? |
| --- | --- |
| Az integráció nem csatlakozik | Fut-e az APP, helyes-e a belső Hostname + :8765 és az azonos bridge token? |
| Az asszisztens nem emlékszik | Ellenőrizd a Recall ügynököt és az APP Web UI-ján az emléket. Ha az emlék megtalálható, nézd meg az Assist nyomkövetésében, meghívta-e a modell a memóriakeresőt. |
| A Web UI nem enged be | Az APP konfigurációs `dashboard_password` mezőjét használod-e? A munkamenet nem járt-e le? |
| Nem működik a naptárírás | Alapértelmezett írható naptár, Assist API, provider képességei, Google-bővítés a sorozatokhoz. |
| Nem működik a Waze-emlékeztető vagy az Agenda | Ellenőrizd az Agenda engedélyezését, az időzített programhoz rendelt személy utolsó érvényes HA-helyadatát, a konfigurált úti célt és a Companion mobilcímet. [Agenda ellenőrzése](docs/AGENDA_PHASE1_HU.md). |
| Nem található vagy nem igazolt eseménymódosítás | A tényleges naptárállapotot ellenőrizd; ne adj ki azonnal ismételt írást. |
| A régi integrációverzió látszik, vagy frissítés után korábbi Assist-hiba jelentkezik | Ellenőrizd, hogy befejeződött-e a [teljes Core-újraindítás](#kötelező-teljes-home-assistant-core-újraindítás), majd ellenőrizd az integráció és az APP verzióját külön. |
| Hangon más eszközt ért meg | Ellenőrizd a Trace-ben a felismert szöveget, a HA terület/alias neveket és a HA Instructions eszközazonosítási szabályait. |

## 9. Ellenőrzések és fejlesztés

Az 5.2.9-hez tartozó fejlesztési alapot, a sikeres DEV- és kiadási ellenőrzéseket a kiadási állapot rögzíti. [Kiadási állapot](docs/STATUS_HU.md) · [Korábbi Agenda audit](docs/AGENDA_ROUTE_AUDIT_HU.md)

Történeti referencia: az 5.1.0 élő elfogadása Agenda-, naptár-, memória-, web- és világítási eseteket vizsgált. A két valódi Waze-próba szimulált kiindulási helyekkel sikerült. A fizikai mobilkézbesítést az éles üzemeltető ellenőrzi. A memóriakeresés ismert eszközválasztási kockázatát és a hat azonos kontrollkérés eredményét az [élő tesztjelentés](qa/AGENDA_510_LIVE_HU.md) rögzíti.

- [Aktuális státusz és ismert korlátok](docs/STATUS_HU.md)
- [Helyreállítási napló](docs/RECOVERY_HU.md)
- [Élő magyar regresszió](qa/HA_REGRESSION_HU.md) és [további QA-eszközök](qa/README.md)
- [Minőségbiztosítási kapu](docs/QUALITY_GATE_HU.md), [fejlesztői szabályok](AGENTS.md)
- [Változásnapló](nabu_recall/CHANGELOG.md), [korábbi fejlesztéstörténet](HISTORY.md)

A main a stabil használati alap. A fejlesztés külön ágon történik; sem a tárolt adatok, sem az APP azonosítója nem változhat indokolatlanul. Az aktuális verziókat, a tulajdonosi elfogadást és a nyitott hibákat a [státuszlap](docs/STATUS_HU.md) rögzíti. A kötelező munkarendet az [AGENTS.md](AGENTS.md) tartalmazza. A [HISTORY.md](HISTORY.md) tartalmazza a lezárt kísérletek tanulságait.

Licenc: [MIT](LICENSE).
