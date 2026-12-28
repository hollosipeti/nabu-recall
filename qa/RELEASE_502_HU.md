# Nabu Recall 5.0.2 – kiadási ellenőrzés

A kiadásjelölt működési alapja `fbedd52`. A ha-dev HUN Assist pipeline-ján az APP 5.0.2-alpha.3 és az Agenda-felületet megtartó 5.1.0-alpha.5 integráció futott (`c8da6b6`). A tesztcsomag Recall-működése a hibajavító ágból származott. A stabil csomag az 5.0.1 kiadási hatókörét követi. A közös fejlesztői telepítés mentése `208e913e`.

| Terület | Ellenőrzött eredmény |
| --- | --- |
| 1. Elutasított tanulási terv | A telepített APP szintetikus hibás, túl nagy és hibás burkolatú terveit elkülönített SQLCipher-adatbázison ellenőriztük. Az elutasított forrás átnézendő maradt. Egy érvényes szomszédos művelet sikerült. |
| 2. A háttértanulás nyelvi szűrése | A valódi APP-modell a teljes „Hogy tudd…” mondatot és a külön kérdést kapta. A közlésből létrejött a tény, a kérdésből adat nem jött létre. |
| 3. Nagy emléktár | 200 ténynél a tanuló modell megkapta a kijelölt tárgy mind a négy meglévő tényét. Hozzáadta a helyét. A többi entitás tényei és az eredeti négy tény változatlanok maradtak. |
| 4., 6., 7. Előző élő futás | A szín törlése után megmaradt a helyszín, a történeti szín visszakereshető maradt. Ugyanabban a párbeszédben a naptáresemény 15:00–16:00-ra került, azonos azonosítóval. Az ékezet nélküli SQLCipher-keresés megtalálta az eredeti sort. |
| 5. AI-válasz megőrzése | A Gergely-naptár kérdésre általános választ kaptunk magánnaptár-lekérdezés nélkül. A születésnapi kérdésnél a memóriakeresés alapján sakkajándékot javasolt. |
| Tartós memória | Mentés után külön beszélgetésben a memóriakeresés a kék fiókot adta vissza. |
| Naptár | Az esemény 13:00–14:00 között megjelent a szolgáltatónál. A teszt után a saját esemény törlését visszaolvasással igazoltuk. |
| Natív webkeresés | Az Assist nyomkövetése `web_search_call` műveletet rögzített. A válasz az IANA hivatalos oldalára hivatkozott. |
| HA-eszközvezérlés | A konyhai pultvilágítás felkapcsolt, a mennyezeti kontrolllámpa kikapcsolva maradt. Mindkét lámpa eredeti állapotát visszaállítottuk. |
| Frissítés 5.0.1-ről | A tényleges 5.0.1 forrásból származó normál és WAL-fixture mindegyikében 252/252 tartós sor megmaradt. Napló, archívum, kulcs, beállítások, új írás és újranyitás ellenőrizve. |

A célzott HUN futás nyolc kérése mellett a háttértanulást külön, eldobható adatbázison próbáltuk. A tulajdonos a funkcionális ellenőrzés alapján kérte a stabil kiadást, és a teljesítmény vizsgálatát külön későbbi feladatként hagyta meg. Az azonos feltételű medián-, p95-, token- és háttértanulási mérés nyitott. A törölt, eltérően megfogalmazott tények védelméhez az érintett esetekben külön modellhívás szükséges lehet.

## Éles frissítés

Frissítés előtt készíts teljes Home Assistant-mentést, amely tartalmazza a Core-konfigurációt és a meglévő Nabu Recall APP teljes adatkönyvtárát, benne az SQLCipher-adatbázissal, a kulcsokkal és a beállításokkal. Ellenőrizd a mentés olvashatóságát és a visszaállításhoz szükséges hozzáférést. Az APP és az integráció azonos 5.0.2 verzióra frissüljön. A meglévő APP-azonosítót és a recovery csatornát őrizd meg. Az éles frissítés és annak mentése külön művelet a GitHub-kiadástól.
