# Agenda – útvonalkérés kiadási ellenőrzése

**Legfrissebb eredmény:** a kéretlen útvonalírás és a szóbeli megjegyzés javítása igazolt a ha-dev rendszerben. Az 5.1.2-alpha.5 ugyanabból az ellenőrzött mentési bizonylatból állítja elő a naptári visszaigazolást. Az alábbi korábbi mérés az alpha.3 állapotot dokumentálja.

## Bizonyíték az eredeti hibáról

A HUN pipeline a teljes eredeti magyar mondatot továbbította. Az OpenAI először létrehozta a 14:00–14:30 közötti eseményt. A naptári eszköz `verified_write=true` eredményt adott, helyszín és útvonal nélkül. A modell ezután katalógust kért. Az eszköz visszaadta a konfigurált helyek között a Próbabázist és a Próbamúzeumot. A következő `attach` hívásban szerepelt az `origin_id=origin_a` és a `destination_id=museum`. A sikeres eszközválasz és a tartós Agenda-sor mindkettőt igazolta. A modell nem számolt menetidőt, és `remind=false` maradt.

A HA-nyom rögzítette a mondatot, a kiválasztott eszközöket, az argumentumaikat és a modellnek visszaadott eredményeket. A teljes nyers OpenAI HTTP-kérés nem állt rendelkezésre. A vizsgált upstream Instructions nem tartalmazta az Agenda nevét, a teszthelyeket vagy útvonal-szabályt. A tesztútvonal nevei az eszköz katalógusából kerültek a válaszba.

## Javítás mérése

Az **alpha.2** promptpontosítása önmagában nem működött. Az **alpha.3** már ellenőrzi, hogy az AI útvonalírást alátámasztó idézete a jelenlegi kérésben az esemény címén kívül szerepel-e. A szándék megítélése továbbra is az AI feladata.

| Próba a ha-dev rendszerben | Adatállapot | Magyar válasz |
| --- | --- | --- |
| Eredeti naptári mentés | Egy esemény. A címként idézett útvonalat a `route_request_unverified` elutasította. Nem íródott indulási vagy célpont. | Részleges. Helyesen jelezte a mentést, de kéretlenül megemlítette az elmaradt útvonalat. |
| Alma hozzáadása ugyanabban a beszélgetésben | Az eseményazonosító és a darabszám változatlan, kizárólag Alma kapcsolódott hozzá. | Helyes. |
| Kezdés lekérdezése | Nincs írás. | Helyesen közölte a 14:00–14:30-as időpontot. |
| Kifejezett útvonalkérés | Az eredeti eseményhez a kért indulási- és célpont mentődött, az értesítés kikapcsolva maradt. | Helyes. |

Két valódi Waze-lekérdezés szimulált indulási pontokkal 16 és 20 perces menetidőt adott. 110 helyi teszt sikeres. A két ha-dev élő kör összesen nyolc Assist-kérést használt. A mesterséges naptári eseményeket eltávolítottuk.

**Ellenőrzött ha-dev állapot:** APP 5.1.1, integráció 5.1.2-alpha.3, `0c2c888` forrásazonosság, `b6ffe93b` mentés. A működő naptármotor, a TTS és automatizációs konfiguráció, valamint az éles rendszer változatlan maradt.


## Alpha.4 és alpha.5 célzott elfogadás

Az alpha.4 tesztben a kifejezett útvonalkérés létrehozta az útvonalat Próbabázistól Próbamúzeumig. Ugyanabban a beszélgetésben az „Inkább a stúdió legyen a cél” kérés csak a célpontot cserélte le. Az indulási pont és az eseményazonosító változatlan volt, egy esemény maradt a naptárban, emlékeztető nélkül. A modell a kéretlenül megkísérelt műveletet még a semleges eszközválasz után is megemlítette.

Az alpha.5 a címre alapozott, kéretlen Agenda-kísérletnél az adott forduló egyetlen igazolt naptári mentéséből készíti a felhasználói választ. A sikeres Agenda-módosítást, a helyi eszközhívást vagy külön naptárlekérdezést is tartalmazó forduló a normál válaszúton marad. A javítás a modell válaszszövegét nem vizsgálja és nem csonkítja.

A megismételt eredeti mentési kérésre a tényleges válasz „Beírtam a naptárba: »Agenda útvonalpróba 1729960«, 2027. 01. 06. 14:00–14:30.” lett. Egy esemény keletkezett, útvonal és más Agenda-adat nélkül, majd a futtató törölte. Az alpha.5 végleges forrása d6ad1ee, az ellenőrzött ha-dev mentés a8df13a4. Tíz célzott helyi teszt sikerült. Összesen négy célzott élő kérés futott, teljes regresszió nélkül.
