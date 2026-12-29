# Nabu Recall — OpenAI-utasítások pontos helye

A Nabu Recall **saját** AI-utasításait kizárólag a repó szállítja. A Home Assistant felületén nem szükséges és nem javasolt a memória- vagy naptárszabályokat bemásolni. Az alábbi fájlok a **ténylegesen futó** implementációk, nem másolandó promptminták.

| Felelősség | Aktív forrás a repóban | Telepítés utáni hely |
| --- | --- | --- |
| Válaszadó AI Nabu-szabályai | [`custom_components/nabu_recall/repo_instructions.py`](custom_components/nabu_recall/repo_instructions.py) — `NABU_RULES` | `/config/custom_components/nabu_recall/repo_instructions.py` |
| Ugyanezek hozzáfűzése és HA-ügynök hívása | [`custom_components/nabu_recall/conversation.py`](custom_components/nabu_recall/conversation.py) — `compose_instructions`, `async_process` | `/config/custom_components/nabu_recall/conversation.py` |
| Naptár LLM-eszközök promptja, paraméterei és használata | [`custom_components/nabu_recall/llm.py`](custom_components/nabu_recall/llm.py) — `QueryCalendarTool`, `CreateCalendarTool`, `EditCalendarTool`, `async_get_tools` | `/config/custom_components/nabu_recall/llm.py` |
| Opcionális Agenda-eszköz leírása és paraméterei | [`custom_components/nabu_recall/agenda/tool.py`](custom_components/nabu_recall/agenda/tool.py) — `AgendaTool` | `/config/custom_components/nabu_recall/agenda/tool.py` |
| Automatikus memóriafeldolgozó OpenAI-rendszerutasítás | [`nabu_recall/ai.py`](nabu_recall/ai.py) — `AI.learn` | A HAOS Nabu Recall alkalmazáskonténerében: `/app/ai.py` |
| Explicit emlékmentés/-javítás/-törlés OpenAI-utasítás | [`nabu_recall/ai.py`](nabu_recall/ai.py) — `AI.manage` | `/app/ai.py` |
| Memóriavisszakeresés, keresőkifejezések, optimalizálási javaslatok OpenAI-utasításai | [`nabu_recall/ai.py`](nabu_recall/ai.py) — `AI.recall`, `AI.search_terms`, `AI.optimize_memories` | `/app/ai.py` |

**A HA-integráció és az APP aktív forrásai.** A tényalapú memóriatervező és auditor a [`fact_memory.py`](nabu_recall/fact_memory.py), az örökölt összetett emlék átalakításának szabályai a [`legacy_conversion.py`](nabu_recall/legacy_conversion.py) fájlban találhatók. A naptári eszközleírásokat a `llm.py`, a végrehajtást a `calendar_engine.py`, `calendar_mutation.py` és `google_calendar.py` tartalmazza. A Python-fájlokban található szövegek az aktív rendszerutasítások.

## Mit szerkeszthet a felhasználó?

Az eredeti **Home Assistant → OpenAI Conversation → Instructions** mező **megmarad és szabadon szerkeszthető**. Ide tartozhatnak a felhasználó saját stílus-, személyiség-, beszéd-, otthon- és eszközvezérlési szokásai.

A natív kapcsolási eszköz célját az integráció az eszköz kiválasztása után ellenőrzi. Az ellenőrzés az aktuális kérésben megnevezett célra vagy a tényleges Assist-eszköz helyiségére támaszkodik. Ha hiányzik a cél, a beszélgetés a pontosítással folytatódik. A saját stílusbeállításokhoz használható az upstream Instructions mező.

A Nabu Recall saját memória- és naptárutasításait **ne duplikáld ebben a mezőben**. Ezeket automatikusan betölti az integráció: a `repo_instructions.py` a válaszadó beszélgetéshez, az `llm.py` a HA Assist naptáreszközeihez, az `ai.py` a külön memóriafeldolgozó OpenAI API-hívásaihoz tartozik.

**Határ:** a Home Assistant eredeti OpenAI Conversation rendszere a saját általános promptját továbbra is hozzáadja. A Nabu Recall ezt nem írja át vagy törli: csak a saját szabályai vannak a GitHubban. A modellhez az utasítások együttesen jutnak el, ezért a két forrás között lehet logikai ellentmondás, ha a felhasználó maga olyan szabályt ad meg.

## Mi történik egy kérdésnél?

1. Az integráció a Nabu-szabályokkal kiegészítve átadja a felhasználó kérését a meglévő OpenAI Conversation ügynöknek. Az ügynök választ natív HA-, memória-, naptár- vagy engedélyezett Agenda-eszközt; nincs kötelező előzetes memóriaosztályozás minden HA-kérésnél.
2. Memóriakereséskor a tartós aktuális tények és a 45 napos történeti napló eltérő szerepet töltenek be. Az aktív beszélgetés elavult állításait az integráció szükség esetén célzottan kezeli.
3. Íráskor az APP tervezője strukturált műveletet készít, az auditor ellenőrzi a szándékot és a megőrzendő adatokat, a Python ellenőrzi és tranzakcióban hajtja végre a tervet. A háttértanulás külön feldolgozás.
4. A naptári eszközök a szükséges adatok hiányában függő tervezetet kezelnek. A Python a friss naptárállapot alapján ellenőrzi a célpontot és a műveletet; a Google-bővítés opcionális. A natív HA-eszközvezérlést az upstream ügynök eszközei végzik.

Az APP külön API-hívásai a repó saját utasításait kapják. A HA OpenAI Instructions mező közvetlenül a válaszadó ügynöknél érvényesül. Az Agenda külön eszközként választható, ha az Agenda-konfiguráció engedélyezi az Assist-hozzáférést. Az Agenda meglévő naptáreseményhez kapcsolja a személyt, helyszíneket és értesítést. Az útvonalírás alapja az esemény címén kívüli, az aktuális kérésből idézett részlet; a jelentést az AI értelmezi, a Python ellenőrzi a műveletet. Az indulási időt és az értesítést a strukturált Agenda-adatok alapján a Home Assistant kezeli. [Agenda audit](docs/AGENDA_ROUTE_AUDIT_HU.md).

## Kötelező stabil kiadási ellenőrzés

DEV-en hasonlítsd össze a ténylegesen összeállított rendszerutasítást és eszközleírásokat. Ellenőrizd az upstream HA Instructions, a repós szabályok és a dinamikus eszközök hatáskörét. A naplóban csak az ellenőrzések kimenetele, az eszköznevek és az összesített mérések szerepeljenek.

- A személyes tényt a memóriaeszköz adja. Az APP külön memóriapromptjai a mentést, keresést és auditot irányítják.
- Az aktuális naptáreseményhez és azonosítóhoz a naptár eszköze kell. Az indulási időhöz az Agenda legyen az első és egyetlen szükséges forrás, ha a találat egyértelmű.
- Naptárírásnál az alapértelmezett naptár legyen a cél. Másik naptárhoz kifejezett utasítás kell.
- A HA pontosítási próbái igazolják a művelethívások és az állapotváltozások eredményét mindkét fordulóban. A régi, kézzel bemásolt promptblokkokat keresd ütközésként.

## Biztonságos ellenőrzés

Ha össze szeretnéd vetni a saját utasításaiddal, nyisd meg először a fenti **`NABU_RULES`** fájlt, utána a **`llm.py`** és **`ai.py`** vonatkozó részeit. A régi kézi `CALENDAR EVENT CREATION`, `CALENDAR EVENT QUERY` és `NABU RECALL MEMORY` blokkokat távolítsd el a HA OpenAI Instructions mezőjéből, amennyiben korábban bemásoltad őket. Az egyedi felhasználói beállításaid maradjanak meg.

Frissítéskor a GitHub-fájlok automatikusan az új integrációba/alkalmazásba kerülnek; a HA saját Instructions mezőjét a telepítő **nem módosítja**.

A korábbi kézzel másolandó promptminták és a két régi naptár-YAML a 2.0.0 főverzió aktív fájljai közül eltávolításra kerültek; szükség esetén a Git-előzményekből még visszakereshetők.
