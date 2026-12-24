# Alpha.18 R/M regresszió és promptaudit

2026. december 24. A ha-dev APP 5.0.0-alpha.18 és a HA-integráció 5.0.0-alpha.6 futásának azonosítója `RM-20261224-101304-4bf727`. Bizonyítékok a helyi `~/Development/nabu-tools/RM-20261224-101304-4bf727` könyvtárban. A futtató eredeti összesítése 1 PASS, 0 FAIL, 0 BLOCKED, 28 NOT_EVALUABLE. A kézi szemantikai felülvizsgálat mind a 28 eredményt helyesnek találta. Az eredeti gépi minősítések megmaradtak.

| Esetek | Kézi ellenőrzés |
| --- | --- |
| R01–R11 | 11/11 megfelelő. Az R05-ben a hely változott, a helytény és a szín azonosítója megmaradt. Az R09 pontosan az aktuális hely hiányát jelezte. Az R11-ben a teljes törlés után nem tért vissza tény. |
| M01–M08 | 8/8 megfelelő. Az M02 segítségkérésre visszaolvasott, írás nélkül. A szín és a márka a hely törlése után visszaolvasható maradt. |
| M09–M12 | 4/4 megfelelő. Az M09 örökölt összetett sorából csak a kamrai hely maradt önálló tényként. Az M10 és az M12 az adatbázisban is igazolt. |
| M13 | A futtató PASS eredménye. Célzott pontosítás, adatváltozás nélkül. |
| M14–M17 és M03-split | 5/5 megfelelő. A piros mérőszalag színe és a kék mindkét ténye megmaradt. Az M16 az összes kijelölt sort törölte. Az M17 után sem jelent meg tartós tény. |

Mind a 29 kérésnél egyezett az érintetlen sorok darabszáma és a teljes ellenőrzött kontrolltartalom SHA-256 lenyomata. Mind a 29 kérés feldolgozása befejeződött. Az összesített kézi eredmény 29/29 megfelelő, a külön M03-split változattal együtt.

## Promptaudit

A felülvizsgálat csak az APP és az integráció futásidejű forrását érintette. A hivatkozott, felhasználó által szerkeszthető HA OpenAI Instructions melléklet hiányzott. A felhasználói réteggel való összevetés ezért nyitott. A HA válaszadó ügynöke és az APP külön API-hívásai eltérő utasításokat kapnak. Lásd [conversation.py](../custom_components/nabu_recall/conversation.py#L263) és [ai.py](../nabu_recall/ai.py#L73).

**Igazolt megfigyelések**

- Az alpha.17 M09 auditor az érintetlen kontrollsort hiányolta a felbontásból. Az alpha.18 külön kontextusként adja át, és két explicit logikai jóváhagyást vár el. A helyi auditkövetés és az alpha.18 M09 riport találatai összhangban vannak. [legacy_conversion.py](../nabu_recall/legacy_conversion.py#L30)
- A tanulási prompt az asszisztens válaszát kontextusként említi, de a kiküldött tanulási rekord csak a felhasználói szöveget és azonosítóját tartalmazza. A SQLCipher és a naplómegőrzés leírása felesleges a tervformátumhoz. A válaszadó prompt több helyen ismétli a nyugtázási és történeti szabályokat. [ai.py](../nabu_recall/ai.py#L110) · [repo_instructions.py](../custom_components/nabu_recall/repo_instructions.py#L25)

**Forráskódból látható kockázatok**

- A ténytervező alapmódjaihoz két további módot adnak a feltételes szabályok. A tervező közös Assist-azonosítóként, az auditor tényleges beszélőként ír a `speaker_id` mezőről. Ez azonosítási vagy útvonalválasztási eltérést okozhat. [fact_memory.py](../nabu_recall/fact_memory.py#L6) · [fact_bridge.py](../nabu_recall/fact_bridge.py#L94)
- A visszakeresési utasítás történeti és vegyes kérdésnél üres tömböt kér, de a mondat nem nevezi meg a mezőt. Az aktív előzmény két külön hívásba is bekerülhet. A tanulás és az optimalizálás nyelvi utasítása magyar tárolt szöveghez irányít. [ai.py](../nabu_recall/ai.py#L293) · [ai.py](../nabu_recall/ai.py#L332)
- A naptári eszközválasztás több prompthelyen ismétlődik. A címmel adott `upcoming` átkerülhet a szó szerinti `search` útvonalra. Az R/M riport naptáras következményt nem mér. [llm.py](../custom_components/nabu_recall/llm.py#L169) · [llm.py](../custom_components/nabu_recall/llm.py#L305)
