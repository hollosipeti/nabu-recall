# Nabu Recall – minőségbiztosítási eszközök

Az aktuális kiadási állapotot a [státuszlap](../docs/STATUS_HU.md) és az [Agenda audit](../docs/AGENDA_ROUTE_AUDIT_HU.md), az 5.0.0 történeti állapotát a [kiadási lap](../docs/RELEASE_500_HU.md), a 134 kéréses élő QA és az R/M memóriafuttató használatát a [HA-regresszió útmutató](HA_REGRESSION_HU.md) ismerteti. A korábbi tesztek történeti referenciák. A ha-dev próbák és a jóváhagyások szabályai az [AGENTS.md-ben](../AGENTS.md#munkakör-és-jóváhagyás) találhatók.

**A közösen gondozott magyar kérésadatbázis:** [validált kérések és hibaesetek](VALIDATED_REQUESTS_HU.md) ([JSON](validated_requests.json)). A tulajdonos jelzett hibáit ebben rögzítjük a javítás előtt.

A context_runner.py kizárólag mesterséges beszélgetéseket használ. Nem csatlakozik HA-hoz, nem nyit meg éles adatbázist, nem küld eszköz- vagy naptárparancsokat. Az aktuálisan checkoutolt repo utasításait importálja.

```sh
python qa/context_runner.py
```

Ez a dry-run 90 esetet és alapértelmezésben 270 tervezett modellhívást jelez. API-hívást csak explicit --execute kapcsolóval indít. A kulcsot környezeti változóban kell biztosítani (OPENAI_API_KEY), nem repóban vagy argumentumban. Példa fizetős próba:

```sh
python qa/context_runner.py --model gpt-6-luna --execute --limit 3 --repeats 1 --output qa-smoke.json
```

A JSON jelentés commitot, modellt, ismétlést, esetazonosítót, elvárt és kapott választ, státuszt, hívási időt és szolgáltatói tokenadatot tartalmaz. Minden eltérés vagy hiba nem nulla kilépési kódot eredményez.

## Korlátok

Ez **szintetikus feleletválasztós upstream kontextusteszt**, nem teljes rendszerregresszió. Nem teszteli a retrieval, tanulás, HA ChatLog, naptár vagy eszközvezérlés tényleges működését. Az előzményeket és a visszakeresett adatot a fixture adja. Az eredmény nem használható önmagában a 99%-os éles pontosság igazolására. A 90 eset sablonvariáció, nem 90 független szemantikai kategória.

A stabil összehasonlításhoz ugyanazt a teszteszközt és az adott verzió tényleges kontextusépítését kell használni; a mostani fixture az alpha.2 módosítási rekordját tartalmazza. A stabil fixture adapter elkészült; a teljes end-to-end harness és költségkeret még nincs kész. Ne tekintsük az API-hívási időt teljes Assist-válaszidőnek.


## Páros összehasonlítás

```sh
python qa/context_runner.py --baseline-root /path/to/stable-checkout
```

Alapértelmezésben ez is dry-run: 540 tervezett hívás. A --execute és --model kapcsolóval indítható. A stabil checkout saját repo_instructions.py modulját használja, és a fixture-ben az alpha.2 ellenőrzött műveletrekordját a korábbi HA-ban lehetséges (no response) válaszra cseréli. Ez **modellezett**, nem ténylegesen rögzített stabil ChatLog. A retrieval-context mindkét ágon azonos fixture. Az eltérő HA/OpenAI Responses API viselkedését, cache-hatást és tényleges késleltetést nem modellezi.

A report tartalmazza mindkét commitot, a corpus hash-t, az esetenkénti romlást/javulást és az értékelhetetlen hibákat. Nem helyettesíti a teljes rendszer összehasonlítását. Csak megbízható saját checkoutot adj meg, mert Python modult importál belőle.


## APP-visszakeresési mérés

```sh
python qa/retrieval_runner.py
```

Alapértelmezésben három eset, legfeljebb kilenc tervezett API-hívás, hálózati hívás nélkül. Függőségek: az APP requirements.txt csomagjai. Fizetős futtatáshoz explicit --execute --model MODEL szükséges, OPENAI_API_KEY környezeti változóval. Esetenként új ideiglenes titkosított adatbázis készül; a tényleges server.recall dolgozik, a végső válasz továbbra is szintetikus upstream próba. A tanulás, explicit írási útvonal, tényleges HA és teljes Assist válaszidő még nincs lefedve. A runner nem nyit portot és nem érint éles adatbázist.


A --mutate kapcsolóval a módosított és törölt esetekben a tényleges server.manage fut le a visszakeresés előtt. A runner ellenőrzi a visszaigazolást és a teljes aktuális adatbázisállapotot; hibás állapot nem kaphat helyes válaszért PASS minősítést. Az aktív kontextus módosítási rekordja a tényleges szerverválaszból származik. A történeti eset változatlanul előre feltöltött adatbázissal indul. Legfeljebb négy API-hívás/eset. Ez még nem teljes HA vagy automatikus tanulási teszt.


A --mutate --learn kombináció az első felhasználói állítást a tényleges process_pending tanulási workerrel dolgozza fel, ellenőrzi a tartós tényt, a source_turn azonosítót és a függő naplóbejegyzések feldolgozását. Csak ezután engedi a módosítást vagy törlést. A történeti esetben a későbbi értéket továbbra is determinisztikus adatbázismódosítás állítja be. Az exact fixture-egyezés szigorúbb, mint a szemantikai azonosság: helyes parafrázis is eltérésként jelenhet meg, ezért ez nem általános tanulási pontosságmérés. Legfeljebb öt tervezett API-hívás/eset. A runner nem használ éles memóriát.


## Kibővített kontextuskorpusz

A context_runner.py --extended kapcsolóval 330 szintetikus esetet vizsgál (90 eredeti, 90 tulajdonlás, 90 preferencia, 60 személyazonosság). Három ismétlés és két verzió esetén 1980 tervezett hívás. A default továbbra is 90 eset. A kibővített esetek csak a kontextusrunnerben használhatók, nem a retrieval_runner teljes életciklusában. A sablonvariációk nem független statisztikai minták, és az éles naptár/HA-műveleteket nem fedik le. A stabil profil az extended esetek generikus visszaigazolásait nem alakítja át; a két verzió összevetése itt az eltérő repóutasításokra korlátozódik.

## Természetes magyar kontextuspróba

A --natural-hu külön 20 kézzel szerkesztett többfordulós esetet futtat, nem a sablonkorpusz újabb változatát. Alapértelmezésben dry-run; három ismétlés és két verzió esetén 120 tervezett hívás. A fixture a visszakeresett állapotot előre rögzíti, ezért nem teszteli a tényleges tanulást, STT-t vagy HA-eszközfeloldást. A kétértelmű kérdésben a teljes helylista vagy pontosítás a helyes válasz. A feleletválasztós pontszám nem természetes hangválasz-minőség.

## 3.3.0 történeti állapot

A runner szintetikus profiljai nem modellezik az alpha.4 teljes HA ChatLog maszkolási útvonalát. A tényleges runtime tesztjei külön a tests/ könyvtárban vannak. Alpha.4 CI 414/414, tulajdonosi HA teszt 29/29; nagy mintás élő mérés és páros teljesítménymérés még nincs. A runner nem használható ezek igazolásaként.

## Élő HA-regresszió, teljes magyar mondatokkal

A korábbi 4.2.0 változatlan 3.3.1 történeti élő alapja 32/32 REST, 4/4 garázs, 6/6 fizikai hang; a szintetikus runnerek ettől eltérő célúak. A 453/453 kiadási CI eredményt és a 6,24 s REST-átlagot lásd [aktuális státusz](../docs/STATUS_HU.md).

A [HA-regresszió első tesztcsomagja](HA_REGRESSION_HU.md) a tényleges Nabu Recall beszélgető ügynökön fut, külön naptári állapotellenőrzéssel és emberi szemantikai felülvizsgálattal. A szintetikus context/retrieval runnerek nem helyettesítik ezt. Alapértelmezésben nincs hálózati hívás; a `python3 qa/ha_regression.py --suite all --spotify` megmutatja a tesztkorpuszt. Valódi írás csak kifejezett engedéllyel és izolált tesztadatokkal.
