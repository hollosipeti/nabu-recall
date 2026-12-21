# Nabu Recall — korábbi fejlesztési történet / Previous development history

Ez **történeti archívum**, nem a jelenlegi telepítési útmutató. A korabeli állítások (például titkosítatlan SQLite) a régi kiadásokra vonatkoznak. Az aktív MAIN kiadás állapota a [README](README.md) és [státusz](docs/STATUS_HU.md) fájlban olvasható. A korábbi ágak nevei és kiadási adatai kizárólag a történeti tapasztalatokhoz tartoznak.

## 2026. december 21. – A fejlesztési ágak takarításának lezárása

A tulajdonos kérésére 133 távoli ágból 131-et töröltünk, köztük a teljes Proactive fejlesztési ágat. A GitHub visszaellenőrzése szerint két ág maradt (`main` és a meglévő APP számára szükséges `recovery-3.3.0-baseline`). A régi nyitott pull requestek száma nulla. A recovery fejét és a főág futtatókódját változatlanul hagytuk. Az aktuális telepítési és fejlesztési útmutatókból kikerültek a megszűnt ágakra mutató aktív hivatkozások. Külön archív ág vagy tag nem készült. A Git commitelőzmények törlésére nem került sor, így a főág történeti adatmegőrzési regressziótesztje továbbra is futtatható.

Új fejlesztés az APP 4.2.0 és a HA-integráció 4.2.1 főági működésének igazolásáig és a tulajdonos jóváhagyásáig szünetel. A korábban ellenőrzött 457/457 automatikus teszt és a sikeres adatmegőrzési vizsgálat technikai bizonyíték. A tényleges HA és az élő modell ellenőrzése külön feladat.

## 2026. december 20. – Sikertelen Proactive-kísérlet, alpha.1–11

A kísérletet lezártuk. Az eseményenkénti párbeszédet a főágból kihagytuk. Az alábbi hibákat a felhasználó valós beszélgetésekben tapasztalta.

| Tapasztalat | Ok és következtetés |
| --- | --- |
| A „23-án” egyszer hibát adott, máskor működött. | Az AI hol ragozott napot, hol ISO-dátumot adott. Mindkét bemenetet külön kell próbálni. |
| A „nem egész napos” sorozatkérést váltott ki. Az átállítás Google HTTP 400 hibát is adott. | A hatókört és az esemény típusát külön kell kezelni. A Google módosításakor mindkét dátummezőt törölni kell. Az eredeti HTTP-hiba pontos oka a válaszból nem bizonyítható. |
| A szokásos cím elveszett az időpont bekérésekor. A „máshol” címmé vált. | A házszám nélküli cím, az elutasítás és az ismeretlen helyszín külön esetek. A felajánlott cím csak megerősítés után használható. |
| „Nem kell hozzá helyszín” és „Még nem tudjuk, hol lesz” után ismétlődött a kérdés. Dátum nélkül órát kért. | A kötelező és a kihagyható adatok összekeveredtek. Az ismételt azonos kérdés sikertelen teszt. |
| A 14 óráról 15 órára javított eseményt 14 órára mentette. | A helyszínre váró állapot figyelmen kívül hagyta a javítást. Bizonytalan módosítás után a korábbi állapotot tilos menteni. A tesztnek a ténylegesen írt adatot is vizsgálnia kell. |
| Az alpha.11 a helyes cím végére tett pont miatt elutasította a címet. Új létrehozás indult a régi időponttal. | A szó szerinti összehasonlítás törékeny. A párbeszéd megszakadásának oka ismeretlen, az időkorlát csak feltételezés. A második írást az ellenőrzés megállította. |
| A megszakítás új hívást és kettős hibaüzenetet okozott. | A tesztben ellenőrizni kell a lezárást, az írások számát és a kimondott választ is. |
| 559 sikeres automatikus teszt mellett az élő próba megbukott. | Az előre megadott modellválasz elfedte a valódi eszközválasztást. A korábbi verziók funkcióit tévesen aktuálisnak neveztem. Az ismételt telepítések időt és tokeneket emésztettek fel. |

Új munka előtt olvasd el ezt a bejegyzést. Ellenőrizd az aktuális ág forrását, a valós bemenetet és az eszköz eredményét. Külön közöld a szimuláció, az élő modell és a telepített HA eredményét. Azonos hiba után előbb gépi reprodukció szükséges. A családdal végzett próba ne helyettesítse a fejlesztői ellenőrzést.

# Nabu Recall – változások

## 1.0.2 — 2026-11-19 (csak custom integration)
- Helyi ikon és logó a custom integration brand/ mappájában.
- Telepítő visszajelzi a bemásolt integráció pontos manifest-verzióját és az ikon jelenlétét.
- A HAOS alkalmazás és a memória/AI feldolgozás változatlan (alkalmazás v1.0.1).


## 1.0.1 — 2026-11-19
- Első hivatalos kiadás automatikus UI-verziótesztjének javítása. A memóriafeldolgozás változatlan.


## 1.0.0 — 2026-11-19 (első hivatalos kiadás)
- Új, csak olvasható „Memória és tárhely” panel: memóriák, naplóbejegyzések, titkosított adatbázis/WAL/SHM lemezmérete, szabad adatpartíció-tárhely.
- Külön, jelszóval védett Ingress Web UI. Jelszó nélkül zárolva; 8 órás, újraindításkor érvénytelenedő munkamenet; kijelentkezés.
- A jelszó a Home Assistant alkalmazás opciói között található, nem az emlékekben. Ne adj meg valódi jelszót hangparancsban.
- A memóriafeldolgozás, visszakeresés, adatbázisséma és SQLCipher titkosítás nem változott.


## 0.3.6 — 2026-11-19
- A naptárba mentési, naptáresemény-létrehozási és naptárból törlési kérések átmennek az eredeti Home Assistant ügynökhöz, nem kapnak téves memória-mentési visszajelzést.
- Kifejezett naptár-preferencia megjegyzése továbbra is memória utasítás.
- A 45 napos napló háttértanulása nem tekintheti a naptáresemény-létrehozást tartós ténynek.
- A webes állapotlap verziója a futó kiszolgáló verzióját követi.
- Adatbázis-séma és titkosítás változatlan.


## 0.3.5 — 2026-11-19
- Beszélgetőügynök személyes és hétköznapi családi adatokat általánosan kezelő utasítása, TAJ-specifikus szűkítés helyett.
- A beszélgetés, memóriafeldolgozás, tároló, titkosítás és hálózati API logikája változatlan.


## 0.3.4 – 2026-11-19
- HAMIS TAJ-kezelési elutasítás elleni explicit HUN agent útmutatás, célzott visszakeresési viselkedés.
- Elírt/hibásan felismert TAJ kérdések kontextusfüggő értelmezése, számok kitalálása nélkül.
- Háttér AI prompt helyes SQLCipher leírása; a puszta bemondás nem automatikus tartós mentési engedély.
- Sem adatbázis-, sem memória-API módosítás nincs.


## 0.3.3 — 2026-11-19
- SQLCipher migráció: fájlkezelési figyelmeztetés javítása.
- WAL és sérült régi adatbázis regresszióteszt.


## 0.3.2 — 2026-11-19
- SQLCipher AES-256 titkosítás a teljes SQLite fájlon.
- Automatikusan generált független kulcs /data/recall.key, 0600 jogosultsággal.
- Ellenőrzött régi DB migráció; fail-closed hiányzó kulcs esetén.
- Memória- és AI-logika változatlan.


## 0.3.1 – 2026-11-19
- HTTP integration test isolated DB_PATH fix.


## 0.3.0 – 2026-11-19
- Offline HTTP bridge integrációs tesztek mock AI-val, biztonsági és adatbázis-hibaforgatókönyvekkel.
- A felhasználói adatokat és OpenAI-kulcsot nem használó tesztfuttatás.


## 0.2.9 — 2026-11-19
- Kontextusteszt Python-literál javítása.
- Közvetlen előzményre korlátozott elliptikus parancsok.


## 0.2.8 – 2026-11-19
- A „Mentsd el!” kifejezés megkapja a friss, azonos beszélgetésből származó előző mondatot, ha egyértelmű.
- Korlátozás: maximum 5 perc; másik beszélgetés és asszisztensszöveg nem forrás.
- „ki kell javítani” parancsalak felismerése; részletesebb kontextus-regressziótesztek.


## 0.2.7 — 2026-11-19
- Szerveroldali teljes törlés elleni védelem: a „minden” szóalak felismerése.
- Automatikus teszthiba javítása.


## 0.2.6 — 2026-11-19
- Magyar mentés/javítás/törlés parancsalakok bővítése, szabályos reguláris kifejezésekkel.
- Javító AI részletesebb személy–tárgy kapcsolatmegőrzési utasítása.
- Kevesebb téves „nem tudom menteni” válasz a parancsoknál.


## 0.2.5 — 2026-11-19
- Memóriaparancsok reguláris kifejezésének javítása (escape-hiba).
- Természetes válasz a háttérben tanult kijelentésekre, hamis tárolási tiltás nélkül.


## 0.2.4 — 2026-11-19
- Egyedi kifejezett mentés, javítás és törlés szinkron API-val és megerősített SQLite-visszajelzéssel.
- Az explicit műveleteket a háttérfeldolgozó nem hajtja végre másodszor.
- Teljes memóriatörlés továbbra sincs engedélyezve.


## 0.2.3 — 2026-11-19
- Szerveroldali védelem a tömeges hangos memóriatörlés ellen.
- Egy feldolgozási adagban maximum egy konkrét, kifejezetten kért azonosító szerinti törlés engedélyezett.
- A 45 napos napló lejárata továbbra is automatikus.


## 0.2.2 — 2026-11-19
- A felhasználó kifejezett kérésére megengedett telefonszám, TAJ és személyi igazolványszám tartós tárolása.
- Bankszámla, bankkártya, kripto és hitelesítési titkok továbbra is kizárva a tartós memóriából.
- Az adatok változatlanul 45 napos szó szerinti, titkosítatlan naplóba is bekerülhetnek.


## 0.2.1 — 2026-11-19
- Megszüntettük a személyes adatok általános elutasítását a beszélgetőügynök utasításában.
- Telefonszám mentése kifejezett felhasználói kérésre az AI döntése alapján megengedett.
- TAJ- és egészségügyi azonosítók automatikus tartós megőrzése továbbra sem engedélyezett titkosítás nélkül.
- A 45 napos nyers napló továbbra is szó szerinti, így érzékeny adatot is tartalmazhat.

## 0.2.0
- Állapotlap, napló- és tartós memórialista, telepítés, ikon.
