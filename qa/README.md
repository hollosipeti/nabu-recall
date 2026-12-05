# Szemantikai QA – első lépcső

A context_runner.py kizárólag mesterséges beszélgetéseket használ. Nem csatlakozik HA-hoz, nem nyit meg éles adatbázist, nem küld eszköz- vagy naptárparancsokat. Az aktuálisan checkoutolt repo utasításait importálja.

```sh
python qa/context_runner.py
```

Ez a dry-run 90 esetet és alapértelmezésben 270 tervezett modellhívást jelez. API-hívást csak explicit --execute kapcsolóval indít. A kulcsot környezeti változóban kell biztosítani (OPENAI_API_KEY), nem repóban vagy argumentumban. Példa fizetős próba:

```sh
python qa/context_runner.py --model gpt-4.1-mini --execute --limit 3 --repeats 1 --output qa-smoke.json
```

A JSON jelentés commitot, modellt, ismétlést, esetazonosítót, elvárt és kapott választ, státuszt, hívási időt és szolgáltatói tokenadatot tartalmaz. Minden eltérés vagy hiba nem nulla kilépési kódot eredményez.

## Korlátok

Ez **szintetikus feleletválasztós upstream kontextusteszt**, nem teljes rendszerregresszió. Nem teszteli a retrieval, tanulás, HA ChatLog, naptár vagy eszközvezérlés tényleges működését. Az előzményeket és a visszakeresett adatot a fixture adja. Az eredmény nem használható önmagában a 99%-os éles pontosság igazolására. A 90 eset sablonvariáció, nem 90 független szemantikai kategória.

A stabil összehasonlításhoz ugyanazt a teszteszközt és az adott verzió tényleges kontextusépítését kell használni; a mostani fixture az alpha.2 módosítási rekordját tartalmazza. A baseline adapter, teljes end-to-end harness és költségkeret még nincs kész. Ne tekintsük az API-hívási időt teljes Assist-válaszidőnek.
