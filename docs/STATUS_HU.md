# Nabu Recall – kiadási állapot

Az aktuális MAIN az **5.2.0 APP és 5.2.0 HA-integráció**. Az Agenda opcionális, és az integráció beállításaiban konfigurálható. A valódi Waze-lekérdezés sikerült szimulált helyadatokkal, a fizikai mobilkézbesítést az üzemeltető ellenőrzi. A memóriakereső időnként kimarad, amikor a modell a megjegyzett tárgyat HA-eszközként kezeli. A hiba az 5.0.2 és az Agenda kiadásjelöltjén egyaránt előfordult. Fő rendszeren ellenőrzött teljes mentés után frissítsd az APP-ot és az integrációt. A recovery csatornát őrizd meg. [Történeti 5.1.0 élő kiadási bizonyíték](../qa/AGENDA_510_LIVE_HU.md) · [Agenda beállítása](AGENDA_PHASE1_HU.md)

Az 5.2.0 az elfogadott Agenda-kiadásjelölt működését tartalmazza. A következő fejlesztési ciklus alapja a családi használat visszajelzése. [Agenda audit](AGENDA_ROUTE_AUDIT_HU.md) · [Frissítés és visszaállítás](UPGRADE_520_HU.md)

## 5.2.0 – ellenőrzött és nyitott tételek

- A ha-dev naptári életcikluspróbáján egyetlen esemény jött létre, átütemezésekor a kapcsolat megmaradt, törléskor eltűnt. Közvetlen Google-módosítás és -törlés HA-naptárfrissítés után igazolt.
- A szimulált automatikus értesítés a módosított esemény idején a kijelölt tesztcímzettnek egyszer ment ki. Párhuzamos futás, újraindítás és törlés után nem ismétlődött. Ez nem fizikai kézbesítési bizonyíték.
- Az alpha.5 célzott próbái igazolták a kéretlen útvonalírás és a fölösleges szóbeli visszaigazolás javítását. A kifejezett útvonalkérés és a célpont követő módosítása működött. [Részletes audit](AGENDA_ROUTE_AUDIT_HU.md).
- A főkiadást a tulajdonos telepítette az éles rendszeren; visszajelzése szerint a próbaüzenet működik. Az automatikus indulási értesítés és a változatos családi párbeszéd még terepellenőrzés alatt áll.
- Nyitott vizsgálat: a korábban jelentett beltéri lámpák csoportos kikapcsolása és a történeti memória relatív időviszonyainak értelmezése; ezek javítása nem része az Agenda-kiadásnak.
- A kiadási commit meglévő GitHub Actions futása sikeres: [CI](https://github.com/hollosipeti/nabu-recall/actions/runs/52339058851). Ez nem jelent 100%-os élő AI-pontosságot.

## Történeti referencia: APP és HA-integráció 5.0.0

A kiadás alapja az APP alpha.20 és integráció alpha.12. A célzott élő naptárregresszió 15/15 PASS; a teljes 134-es futás az előző integrációs alfán készült. A memória, történeti elkülönítés és naptárkezelés új architektúráját a [README](../README.md) és [változásnapló](../nabu_recall/CHANGELOG.md) ismerteti. [Az 5.0.0 korabeli elfogadási állapota és nyitott esetei](RELEASE_500_HU.md).

---

## Történeti referencia: 4.2.0 APP / 4.2.1 integráció

Az alábbi korábbi állapot és teszteredmények történeti feljegyzések, nem az 5.0.0 telepítési vagy elfogadási utasításai.

2026. december 20. A [kudarcelemzés](../HISTORY.md) a lezárt Proactive-kísérlet tapasztalatait rögzíti. A főág nem tartalmazza a kiegészítőt, az indulásfigyelést, a Waze-alapú értesítéseket vagy a helyszínpontosító párbeszédet.

A 4.2.1 integráció létrehozáskor a hónap nélküli ragozott napot a mai vagy következő érvényes ilyen napra oldja fel. Az „egész napos” önmagában nem jelöl sorozatot. Google szerkesztésnél egy név szerint megadott, egyszeri, egynapos esemény ugyanazon a napon félórás időpontra állítható, ha a kérésben a „nem egész napos” és az egyértelmű számmal megadott kezdés is szerepel. Példa „A holnapi Kontroll eseményt tedd át 19 órára, nem egész napos!” A módosítás az eredeti eseményt érinti. A tesztben a Google válaszait szimuláltuk. Az új integráció éles működése még nincs igazolva.

2026. december 21. Az ágak takarítása lezárult. A GitHubon csak a `main` és a meglévő recovery APP-hoz szükséges `recovery-3.3.0-baseline` maradt. A 131 eltávolított ág helyett a [HISTORY.md](../HISTORY.md) őrzi a fejlesztési tapasztalatokat.

## 2026. december 21. – MAIN élő elfogadás: nem teljesült

A tulajdonos minden elvégzett, külön nem jelzett esetet sikeresnek jelölt. A [HISTORY.md](../HISTORY.md) rögzíti az E01 egész napos átalakítás, E08 téves törlési útvonal, S01 sorozatlétrehozás, T01 részleges emléktörlés, valamint a T02/T03 hangválasz és illetéktelen webes forrásválasztás hibáját. A S02–S13 sorozatpróbák blokkoltak; a T04 tömeges törlési tesztmondat hibás, T05 előfeltétele így nem igazolt. Az élő főág **nem 100%-os**, új funkciófejlesztés nem indul. A korábbi automatizált PASS és a korábbi verziók élő elfogadása nem igazolja ezt a futást.

## Korábbi 4.2.0 alapállapot

A 4.2.0 a változatlan 3.3.1 futási logika tulajdonos által jóváhagyott MAIN kiadása. A 4.1.0-ra a kisebb 3.3.1 verzió nem telepíthető szabályos APP-frissítésként. A külön [adatmegőrzési kapu](UPGRADE_410_HU.md) sikeres (CI 50502168412 és 50502321694, két adatbázisban 252/252 tartós sor); az éles telepítés utáni saját adatok ellenőrzése még szükséges. A recovery 3.3.1 változatlan.

A 3.3.1 a tulajdonos által jóváhagyott 3.3.1-alpha.2 APP és 3.3.1-alpha.6 HA-integráció futtatási logikája. Nem a 4.x sorozat további változata: tudatos helyreállítás az ellenőrzött 3.3.x működésre.

## Mi van ténylegesen ellenőrizve?

| Kör | Elfogadott esetek |
| --- | ---: |
| M01–M11 tartós memória (öt független APP-állapotellenőrzéssel) | 11/11 |
| C01–C07 egyszeri események az alapértelmezett naptárban | 7/7 |
| S01–S10 heti eseménysorozat és biztonságos törlési párbeszéd | 10/10 |
| R01–R04 HA-állapot, naptár, Spotify-listák | 4/4 |
| Garázs tényleges vezérlése és vegyes érzékelőlekérdezés | 4/4 |
| Földszinti és emeleti fizikai hangasszisztens, időzítő, közös memória, pontosítás és megszakítás | 6/6 |
| Összes élő eset | **42/42** |

A tesztelt HA 2026.12.2, HA válaszadó modell deklaráltan GPT-6-60-Luna, azonos HA Instructions-jelzés. A szemantikai REST QA emberi felülvizsgálattal, a fizikai próba tulajdonosi jóváhagyással véglegesült. Az egyszeri és sorozatteszt öt naptár állapotát ellenőrizte a 2026-12-18–2027-01-24 tartományban; a jelen kör mesterséges eseményei eltűntek, az egyéb események nem változtak a vizsgált tartományban. Ez nem igazolja a teljes naptáradatbázis minden eseményének változatlanságát.

A verzióegységesítés után a [453/453 automatizált teszt, HAOS Docker build és APP import](https://github.com/hollosipeti/nabu-recall/actions/runs/50494554953) is sikeres. A kiadási jelölt commitja `a755ae0c02e67ec19116dd31339595a3eb01a576`. A teljes futtatási forrás előzményei és a jóváhagyások: [helyreállítási napló](RECOVERY_HU.md).

## Nyitott tételek és korlátok

**Nem része a 3.3.1-nek:** proaktív emlékeztető/adatkezelés, Waze-alapú indulási és felkészülési emlékeztető, címzett/jelenlét/hangos vagy telefonos kézbesítés, csendes időszakos szabályok és emeletválasztás a proaktív kézbesítéshez, halasztás/nyugtázás és Agenda UI/Lovelace. Az egyszerű natív HA-időzítő nem ezeket a szolgáltatásokat jelenti. A 4.x funkciók visszaépítéséhez külön fejlesztés szükséges. A 4.x main nem törlődött: [archív ág](https://github.com/hollosipeti/nabu-recall/tree/archive-main-4.1.0-before-3.3.1) (`d12d2d9d81fe95358a5cc3fd5e43083583831965`). A régi kód nem kerül automatikusan bele az új alapba. A 4.1.1 alpha külön változatai az eredeti ágakon maradnak.

**Van implementáció, de nem teljes az élő bizonyíték:** teljes sorozat módosítása, kivételeket tartalmazó sorozat és adott időponttól kezdve végzett műveletek (a motor korlátozza az összetett eseteket); további egész napos, többnapos és szokatlan ismétlődési szabályok; háttértanulás és karbantartás összes kombinációja; Spotify lejátszás indítás/leállítás a HA külső konfigurációján keresztül. Nem nevezünk egy teszteletlen esetet biztosan hibásnak vagy sikeresnek.

**Ismert észrevételek:** M01 új mentésnél „módosítottam” hangzott el, de a tényleges mentés helyes. S06 érthető bizonytalanságnál a biztonságos megszakítás is elfogadható, egyébként „Igen, vagy nem?” pontosítás. A jelenlegi QA-futtató szigorú S06-elvárása később külön QA-tételként korrigálandó; a futtatási kódot e dokumentálás nem módosítja. A korábbi alpha.5 próbasorozat két megmaradt alkalma külön kézi ellenőrzést igényelhet, a 3.3.1 teszt nem távolította el. Nem törlünk automatikusan régi próbaadatot.

## Teljesítmény-referencia

| Funkció | Korábbi átlag | 3.3.1 elfogadott alfa átlag | Medián (új) | p95 (új) |
| --- | ---: | ---: | ---: | ---: |
| Memória (11) | 6,02 s (alpha.4) | 4,77 s | 5,05 s | 10,93 s |
| Egyedi naptár (7) | 8,61 s (alpha.5) | 8,05 s | 8,45 s | 10,20 s |
| Sorozat (10) | nem összevethető teljes kör | 6,42 s | 7,76 s | 12,99 s |
| Olvasás/Spotify (4) | 8,28 s (alpha.4) | 6,70 s | 6,82 s | 7,26 s |

32 REST: átlag 6,24 s; medián 6,93 s; a teljes kérés-válasz ideje 199,69 s összesítve. STT/TTS, emberi ellenőrzés és külön referencia-lekérdezés nincs benne. A három összehasonlítható csoport átlaga javult, az egyedi naptár mediánja 7,8%-kal nőtt, a memória kis mintás p95-je 0,7%-kal nőtt. Verziónként egy futásból nem bizonyítható tartós teljesítményváltozás; háttértanulási áteresztőképesség, tokenadat, fizikai hangidő és ismételt teljesítménymérés még hiányzik. A 2026-12-19-i tulajdonosi döntés a funkcionálisan elfogadott 3.3.1 main használati alapra vonatkozik. A jövőbeli kiadások kötelező teljesítmény- és regressziós kapuja változatlan.

## A 4.2.1 korabeli továbblépési feltételei (történeti)

1. A main APP 4.2.0 és a HA-integráció 4.2.1 tényleges működésének igazolása, beleértve a memóriát, a naptár olvasását, létrehozását és módosítását, valamint a normál HA-vezérlést.
2. A 457/457 automatikus teszt, a 50681962553 sikeres CI és a két mesterséges adatbázison igazolt 252/252 tartós sor a 4.2.1 technikai ellenőrzésének eredménye. Az élő modell és a telepített HA ellenőrzése továbbra is nyitott.
3. Az alapfunkciók elfogadásáig nincs új funkciófejlesztés. Valós hiba esetén előbb reprodukció, utána célzott javítás és teljes regressziós ellenőrzés szükséges. A lezárt kísérletek tapasztalatait a [HISTORY.md](../HISTORY.md) őrzi. [Minőségi kapu](QUALITY_GATE_HU.md).
