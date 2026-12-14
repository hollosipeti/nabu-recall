# Nabu Recall — Proactive Intelligence, aktuális műszaki áttekintés

**4.1.0.** A történeti alpha tervek nem a jelenlegi futási viselkedést írják le. Az eredeti teljes fejlesztési napló és források: [teljes eredeti dokumentum](https://github.com/hollosipeti/nabu-recall/blob/71276528439953de1a7a4af55ab832a4e8e22b24/docs/proactive-design.md). Beállítások: [README](../README.md#35-proactive-intelligence--részletes-integrációs-beállítás), [ROADMAP](../ROADMAP.md).

## Architektúra

- A HA natív idő-/állapot-eseményei és meglévő szolgáltatásai az alap. Nincs saját cron, állandó AI-polling, általános eseményfigyelés vagy autonóm eszközvezérlés.
- A proaktív registry HA config entry-nként elkülönített, nem az APP SQLCipher memóriaadatbázisa. Egyértelmű trigger, címzett, nem érzékeny szöveg, állapot és azonosító; aktív rekordok megőrzése, lezárt előzmény alapból 14 nap, 0 kikapcsolt törlés, max. 500 rekord.
- A kérés elkülönített LLM tool scope-ba kerül, explicit forrás- és címzettfeloldás, rövid életű piszkozat, külön igen/nem és aktuális config/task revízió. Dry-run nem változhat csendben élő feladattá. Függő élő feladat visszavonható külön jóváhagyással, élő szerkesztés admin-only.
- Állapotváltásnál read-only natív HA katalógus és exponált entity; ismert relatív idő célzott helyi feloldása. Az új kérés nem örökli a régi függő piszkozatot.
- A normál Assist, timer, naptár és memória elkülönül. Kézbesítési hiba vagy bizonytalan szolgáltatáshívás esetén nincs vak ismétlés. A sikeres submitted nem emberi átvétel, az acknowledged külön válasz vagy admin nyugtázás.

## Kézbesítés

Konfigurált személy és saját Notify entitás, kiválasztott műholdak és elsődleges végpont. Új normál/briefing feladat alapmódja telefon + otthon az elsődleges műhold, ha a jelenlét, a 08:00–22:00 konfigurálható hangablak és az eszköz állapota megengedi. Nincs másodlagos fallback. Utazási alapmód külön kapcsoló; explicit phone-only és külön egyirányú/interactive hangkérés megőrzendő. A hangos nyugtázás nem személyazonosítás. Interaktív halasztás 1–120 perc, maximum 3 alkalom, Waze nem halasztható. A natív tűzjelzés független.

## Waze és dinamikus briefing

Waze a kért érkezési határidőből, készülődési és érkezési tartalékból, ellenőrzött címzettpozícióból vagy explicit fix originből számol. Frissesség 60 perc, ismert GPS pontosság max. 500 m, ellenőrzési ablak 6 óra; ez nem hosszú utak garanciája. Hiányos helyzetnél nincs automatikus home fallback. Kapcsolt esemény csak engedélyezett, exponált naptárból, pontos cím/nap alapján, változásnál újraellenőrzés/needs_review.

A briefing egyszeri time/state triggerhez kötött egy engedélyezett naptár és/vagy egy exponált numerikus szenzor. Jóváhagyáskor forrást tárolunk, kézbesítéskor olvasunk, exposure/config újraellenőrzéssel. Egy naptárhívás, 5 s timeout, max. 6 cím/időpont, további programok száma. Nincs leírás/helyszín/tetszőleges szenzorattribútum, nincs új AI-hívás. Nincs interactive/travel briefing. A relative today/tomorrow a jelzés napjához képest értendő.

## Források és határok

- `custom_components/nabu_recall/proactive_intent.py`, `proactive_llm.py`, `proactive_confirmation.py`, `proactive_draft.py`: routing, javaslat, jóváhagyás.
- `proactive_store.py`, `proactive_events.py`, `proactive_storage.py`, `proactive_delivery.py`, `proactive_context.py`, `proactive_travel*.py`: nyilvántartás, ütemezés, friss adatok és küldés.
- `proactive_config.py`, `proactive_config_channel.py`, `proactive_snapshot.py`, `nabu_recall/proactive*_ui.py`: konfiguráció és admin felület. Lovelace Agenda csak olvasható/admin-only.
- [Tesztprotokoll](LIVE_TEST_HU.md), [minőségi kapu](QUALITY_GATE_HU.md). A teljesítmény és élő határesetek nem tekinthetők pusztán a tervezésből igazoltnak.
