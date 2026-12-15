# Magyar szemantikai útválasztás – elkülönített QA-kísérlet

**Nem telepíthető Recall-kiadás.** A labor nem importálja a Home Assistantot vagy a Recall APP-ot, nem ír adatbázist, nem hívhat HA-eszközt. Egyetlen feladata a domain előrejelzése és mérése. A sikeres besorolás nem műveleti felhatalmazás.

## Három összehasonlítható háttérmotor

- `lexical`: scikit-learn karakteres TF-IDF, gyors viszonyítási alap.
- `aurelio`: Semantic Router v1 IndexedRouter + FastEmbed + multilingual MiniLM; első alkalommal letölti a modellt.
- `cloud`: OpenAI Responses API, szigorú JSON-séma, nincs eszközhozzáférés. Csak külön engedélyező kapcsolóval és megadott modellel, a tesztkorpuszt küldi el. Az API használata díjköteles lehet.

A két helyi háttérmotor ugyanazt a kétküszöbös bizonytalansági szabályt használja: a legjobb pontszám és az első két találat közti távolság. A küszöbök kizárólag a kalibrációs részhalmazból származnak. A mixed útvonal több egyértelmű domain külön tervezését igényli, nem feltétlenül visszakérdezést. A clarify útvonal az eldönthetetlen, kontextus nélküli kérésekhez tartozik.

## Futtatás

Python 3.12 javasolt; külön venv, lehetőleg Linux amd64. A csomagokat ne telepítsd az éles HA környezetbe. Intel macOS-en az aktuális ONNX Runtime függőségek kompatibilitását külön ellenőrizni kell; Linux amd64 virtuális gépben vagy konténerben is futtatható. A teljes modell- és csomagverziókat a tényleges összehasonlító mérés során rögzíteni kell.

```bash
python3.12 -m venv ~/venvs/nr-routing-lab
source ~/venvs/nr-routing-lab/bin/activate
python -m pip install scikit-learn 'semantic-router[fastembed]==1.4.0'
python qa/semantic_routing_lab.py --backend lexical --output /tmp/nr-lexical.json
python qa/semantic_routing_lab.py --backend aurelio --output /tmp/nr-aurelio.json
```

Opcionális, külön hozzájárulást igénylő felhős összehasonlítás, csak szintetikus tesztmondatokkal:

```bash
python -m pip install openai
# OPENAI_API_KEY legyen biztonságosan beállítva a környezetben, ne a repóban.
# A model az API-fiókban elérhető tényleges modellazonosító.
python qa/semantic_routing_lab.py --backend cloud --allow-cloud --model "$NR_TEST_MODEL" --output /tmp/nr-cloud.json
```

## Tesztadatok és első eredmény

54 tanító példa, 21 kalibrációs és 36 külön ellenőrző példa, pontos szövegegyezés szerinti átfedés nélkül. Ez kicsi fejlesztői tesztkészlet, nem reprezentatív, vakon gyűjtött végleges holdout. A mai reprodukciók és a vegyes, tagadó, idézett, valamint magyar szórendi változatok külön szerepelnek. Új, független holdout szükséges, mielőtt bármelyik megoldást termelési környezetben elfogadjuk.

2026-12-15, elkülönített fejlesztői környezetben, lexical:
- nyers top-1: 25/36;
- küszöbös döntés: 12 helyes elfogadott besorolás, 3 helyes clarify, 18 felesleges clarify, 3 hibás elfogadott besorolás;
- medián 0,399 ms, p95 0,740 ms, inicializálás 697,383 ms; nem HA-hardvermérés;
- 7 programoldali döntési ellenőrzés és Python szintaktikai ellenőrzés sikerült.

Az Aurelio és a cloud háttérmotor integrációs futása még NINCS ellenőrizve, mert a fejlesztői futtatókörnyezet nem tudta letölteni a csomagokat/modelleket és nem végzett API-hívást. Ezért a szemantikai pontosságról és sebességről nincs mérési állítás.

A következő döntéshez külön mérendő a helyi CPU/RAM-igény, a hívásszám, hideg/meleg késleltetés, a teljes 4.1.0 és korábbi stabil verzió útválasztási pontossága, valamint kontextusos és többfordulós teszt. A cél a téves alrendszerek és jogosulatlan mellékhatások kizárása; egy embedding hasonlósági pontszám önmagában soha nem jogosít írásra.

## Felhasznált meglévő megoldások

- https://github.com/aurelio-labs/semantic-router
- https://docs.aurelio.ai/docs/semantic-router/v1/user-guide/components/routers
- https://qdrant.github.io/fastembed/examples/Supported_Models/
- https://legacy-docs-oss.rasa.com/docs/rasa/fallback-handoff/
- https://pypi.org/project/semantic-router/1.4.0/
