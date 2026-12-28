# Agenda – útvonalkérés kiadási ellenőrzése

**Döntés:** az útvonalírás védelme igazolt a ha-dev rendszerben. Az éles telepítés teljes elfogadását a kéretlen szóbeli megjegyzés miatt még nem javasoljuk.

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
