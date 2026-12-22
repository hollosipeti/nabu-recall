# A 4.x feldolgozás felülvizsgálata

A hivatkozások a bdf53c0 állapotra érvényesek (APP 4.2.3-alpha.2, integráció 4.2.1). H a custom_components/nabu_recall, P a nabu_recall könyvtár. A jelölések műveletre vonatkoznak. A megtartandó helyi feladatot, B a modellre bízható jelentésértelmezést, C a kivezetendő szabályt, D a kötelező védelmet jelöli. A táblázat célállapotot is tartalmaz. A kész változásokat az [első mérföldkő](ARCHITECTURE_5_HU.md) különíti el.

## Egy forduló útja

Az Assist először maga is kezelhet helyi szándékot. Ilyenkor a Recall sem a szöveget, sem az eszközeredményt nem feltétlenül látja. A kiválasztott ügynök és a tényleges végrehajtó csak a pipeline eseményeivel, az eszköznaplóval és az állapotváltozással együtt igazolható.

| Hely | Döntés és következmény |
|---|---|
| H/__init__.py 5–10, H/conversation.py 207–265 | A teljes szöveg és beszélgetés továbbítása, D felhasználó, készülék, forduló elkülönítése, végül visszaállítás, önhívás tiltása. |
| H/conversation.py 266–293, H/calendar_mutation.py 14–65, H/calendar_engine.py 84–98 | D azonos beszélgetés, kezdeményező, eszköz, lejárat, egyszer használható szülőazonosító és újraellenőrzés. B igen, elutasítás, javítás, megszakítás. C ékezet- és írásjel-normalizálás utáni zárt válaszlista, ismeretlen válasznál ismétlődő kérdés (F010). |
| H/conversation.py 182–204, 296–303, P/management.py 5–58 | B ragozott igék, dátum és naptár elsőbbsége, törlés vagy javítás megelőzi a mentést. C duplikált felismerés, maradék szóhossz mint tárgybizonyíték. D korlátlan törlés tiltása és mérethatár. Az eltérő útválasztók elnyelhetnek vegyes kérést. |
| H/conversation.py 305–343 | C írásjel vagy kötőszó utáni kérdőszónál vágás. A naplóban az eredeti marad, a kezelő mást kap. A külön folytatás csak siker után jut tovább, elveszítheti a közös naptárvédelmet. B önálló további kérés felismerése. |
| H/gateway.py 10–36, P/server.py 55–135 | D hitelesítés, kapcsolat és határidő. A 25 s kezelési, 20 s keresési, 5 s naplózási klienskorlát. D 24 s belső határ, zár után újraellenőrzés. Saját UUID hiányában 60 s azonos szöveg és beszélgetés alapján, ami szándékos ismétlést is összevonhat. |
| P/server.py 135–161, P/management.py 95–137 | A jelöltek szűkítése, 40 fölött friss és keresett sorok. D hiányos halmazból nincs hatókörös törlés. B előzmény szükségessége. C rövidség szerinti ismétlés és időablak mint jelentés. A 30 friss forduló, 300 s és 2000 karakter elveszíthet hivatkozást, nincs tartós függő pontosítás. |
| P/ai.py 35–94, 143–190, P/server.py 161–226 | A mérés, JSON-terv. B akció, cél, tulajdonság és megtartás. D külön ellenőrző modell a törlési tervtől független bemenettel, hibánál nincs írás. C eltérő hibák azonos általános kérdéssé alakítása. |
| P/management.py 60–92, P/scope.py 14–130 | D engedélyezett művelet, létező és egyedi ID, célhalmaz, két döntés egyezése, új tény tiltása. C kötelező szövegrész, tiltott igék, azonos szótő és változatlan szósorrend mint szemantikai bizonyíték. Csak ellenőrzött tényazonosítós különbségképzés után váltható ki. |
| P/store.py 39–63, 100–115, 348–439 | D tranzakció, verzió, nyugta, visszagörgetés, régi forrás történetivé tétele. B kapcsolódó forrás felismerése. C szótőből eredet következtetése kihagyhat névmást vagy kizárhat idegen sort. A visszajátszott nyugta nem garantálja az eredeti válasz kézbesítését. |
| P/server.py 30–53, 65–76, 233–319, 430–465 | A napló, külön tanulási zár, 12-es köteg, karbantartás. D állapotváltozáskor újratervezés, explicit írások kizárása. C 160 karakteres részletek összefűzése és 1000-es vágás kereséskor elveszítheti a tagadást. |
| P/learning_source.py 9–73, P/shopping_filter.py 1–43, P/policy.py 5–39, P/ai.py 95–141, P/store.py 293–330 | B kérdés, saját tény, vásárlás, preferencia, eszközmondat. C nyelvi listák és redundáns feltételes törlési ág. D csak felhasználói forrás, tanulásból nincs törlés, tény és feldolgozási jel együtt. Erősítendő a forrás és a cél összerendelése. |
| H/conversation.py 344–357, H/calendar_agenda.py 25–241 | A egyértelmű teljes napirend, időhatár, formázás. B idézőjeles cím, ragok, relatív nap, hónap és napszak értelmezése. C részleges találatból teljes kérés elnyelése kerülendő. |
| H/conversation.py 358–388, H/exact_recall.py 24–129, H/current_preference_reply.py 23–49 | A egyetlen igazolt érték pontos visszaolvasása. B névváltozatok, birtokos és tárgy felismerése. C kötőszavas mezőhatár általánosítása. D többértelmű azonosítót tilos találgatni. |
| H/conversation.py 64–164, 389–451, H/repo_instructions.py 1–45 | A legfeljebb 12 szövegrész, egyenként 500 karakter, eszközadat és belső gondolat nélkül. D elavult tények maszkolása és visszaállítás. C nyers emlék rendszerutasításba emelése. B múlt és jelen nyelvi elkülönítése. A szűkítés kihagyhat régi javítást. |
| P/server.py 322–421, P/ai.py 215–248 | C kötelező kétlépcsős keresés és utólagos vezérlésvétó. A pontos helyi preferencia. B legfeljebb tíz keresőfogalom és relevancia. D 4000 karakteres határ, kiválasztott ID ellenőrzése. Hat forduló, nyolc tény, a 10000 karakteres vágás csonkíthat. |
| P/store.py 116–246, P/current_facts.py 23–73, P/journal_time.py 14–30, P/structured_context.py 17–86 | A 45 nap, rangsor, dátumhatár, teljes táblából rövid lista. B név, birtokos, történeti idő, névváltozat. C stoplista és ragozás csak keresési segédlet lehet. D aktív és történeti forrás szétválasztása. |
| H/llm.py 1–214, H/calendar_guard.py 9–end | A Assist eszközséma és ügynökválasztás. C memória naptárhoz kötése kerülendő. B regexes frissességi elvárás. D friss válasz, írási hiba és párhuzamos naptáreszköz ideiglenes szűrése, visszaállítása. |
| H/calendar_engine.py 16–84, 110–301, H/calendar_logic.py 18–end, H/calendar_ranges.py 8–54 | D kitettség, jogosultság, alapnaptár, időzóna, érvényes időablak. A lekérdezés és végrehajtás. B relatív idő, ékezet, cím és ismétlődés. C cím szerinti azonosság önmagában kevés. |
| H/calendar_mutation.py 70–334, H/google_calendar.py 14–585 | D egy írás, zár, esemény-ID, ETag, sorozat és előfordulás, eredmény újraolvasása. B óra, időtartam, egész nap, dátumtól érvényes hatókör. C cím eltávolítása utáni szövegvétó csak strukturált ellenőrzéssel váltható ki. |
| P/encryption.py 20–140, P/ai.py 192–214 | D SQLCipher, meglévő kulcs és fájl, hibánál megállás. A külön karbantartási út, hangutasításból nem elérhető. |

## Mérések értelmezése

Az M01 után az 1-es narancssárga teszttárgy és a 3-as piros, márkás, helyet is tartalmazó tárgy együtt létezett. A 2-es kábel külön kontroll. M05–M09 előtt visszaállított kiindulás volt. A [QA-adatbázis](../qa/validated_requests.json) eredeti 3 PASS, 4 FAIL, 3 BLOCKED besorolását megőrizzük. A tervezett értékelés külön vizsgálja a tárgy és a tulajdonság bizonytalanságát.

* M02 „Felejtsd el, hol tartom a csavarhúzómat!” A kezelő csak a „Felejtsd el” részt kapta. Nincs módosítás. Az új út a teljes mondatot adja át. Azonosított célon csak a hely törölhető.
* M05 „Felejtsd el a csavarhúzóm színét és márkáját!” Teljes bemenet, egy módosítási javaslat és ellenőrzés után elutasítás, változatlan adat. A pontos elutasító feltétel ismeretlen. Helyben a nyelvtanilag hibás „A csavarhúzóm a garázsban tartom.” átment, a helyes tárgyrag elbukott. A jövőben két tény kivonása után az eredeti hely marad. A márka erős céljelzés, bizonytalanságnál a tárgyra kell kérdezni.
* M07 „Felejts el mindent a csavarhúzómról!” Teljes bemenet, egy modellhívás, nincs végrehajtható terv vagy írás. A nyers modellválasz ismeretlen. A teljes hatókör világos, a két tárgy miatt jogos lehet a célpontosítás. Csak az azonosított objektum minden sora törölhető.
* M08 „A csavarhúzómról csak azt jegyezd meg, hogy piros!” Teljes bemenet, mentési út, nem történt írás. Szimulációban a rövidítő sima módosítás elbukott, kettős ellenőrzésű megtartási terv sikerült. A piros segíthet azonosítani, de javítást is jelenthet. Egyértelmű célon kizárólag a kért tény maradjon.

A korábbi közvetlen APP-tesztek megkerülték a HA darabolását. A tests/test_memory_scope.py 18–25 és 81–105 más nyelvtani szerkezetet használt. M03, M04 és M10 nem igazolja a törlést, ha M02 elmaradt. Az M06 pontosítása indokolt lehet. A működő M09 ellenpélda az általános törlési hibára.

## Alternatívák

| Szempont | 4.x | Minden döntés egy AI-nál | Optimalizált hibrid |
|---|---|---|---|
| Magyar rugalmasság | ragozásérzékeny | jó, változó | teljes kérés és kontextus |
| Pontosság | szűk esetben stabil | téves cél lehetséges | ellenőrzött terv, kihagyható eszköz |
| Adatbiztonság | erős írásvédelem | széles hozzáférés veszélye | minimális képesség, tranzakció |
| Idő | soros előkeresés | eszközkörök változók | igény szerinti többlet |
| Token | előzetes két prompt | nagy teljes kontextus | séma ára és kiválasztott tények |
| Gondozás | ismételt regexek | promptfüggés | közös szerződés és tesztek |
| HA | natív delegálás | könnyen duplázott vezérlés | meglévő Assist és naptáreszközök |

A december 20-i kudarcelemzés és a recovery három hibája 13 szemantikai próbából az újabb kötelező osztályozó ellen szól. Az F003 naptárütközés, F004–F006 sorozathibák, F007 adatvesztés és F008–F009 adatvédelmi hibák miatt a végrehajtási védelmek külön maradnak.

A [magyar Recall](../qa/HUN_L01-L10_S01-S07_2026-12-22.md), [OpenAI](../qa/OpenAI_kontroll_2026-12-22.md) és [helyi kontroll](../qa/HUN_helyi_kontroll_2026-12-22.md) átlaga 7,410 / 2,808 / 7,265 s. Az L10 kültéri hibája mindháromban jelentkezett. Az [angol kontroll](../qa/EN01-EN08_2026-12-22.md) 6/8, 6/8 és 5/8 eredménye mellett a helyi felismerés sem garantál helyes hatókört. Ezekből az új verzió sebessége és pontossága nem számítható ki.
