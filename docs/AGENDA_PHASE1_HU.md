# Nabu Recall Agenda · első szakasz

Fejlesztési ág `feature/agenda-phase1`, alap `v5.0.1`. A ha-dev integrációjelöltje **5.1.0-alpha.4**, az APP **5.0.1** marad. A Lovelace megjelenés a `d79ca55` kompakt, reszponzív, napokra osztott kártyáját követi.

Az Agenda külön tárolóban kezeli a saját eseményeit és a személy-hozzárendeléseket. A kártyán a kiválasztott natív naptárak eseményei is megjelennek olvasási módban. A naptári események és az Agenda-bejegyzések külön rekordok. Az indulási időt a megadott kezdésből, menetidőből és tartalékból számítja. Az egész napos eseményhez nincs indulási idő. Ismeretlen kiindulás vagy útvonal esetén a bejegyzés menthető, becslés nélkül.

## Beállítás a ha-dev rendszerhez

A fejlesztési integráció telepítése után a [mesterséges fixture](../qa/fixtures/agenda_ha_dev.yaml) másolható a ha-dev `/config/agenda_ha_dev.yaml` fájljába. A `configuration.yaml` fájlban az adott fájlt egyszer add hozzá. Ha már van `nabu_recall` bejegyzés, abba emeld be az `agenda` blokkot.

```yaml
nabu_recall: !include agenda_ha_dev.yaml
```

- A `people` kulcsai stabil Agenda-azonosítók. A `name` megjelenítési név, a `person_entity` opcionális HA `person.*` hivatkozás. Személy kijelölése nélküli esemény is létrehozható.
- A `notification_targets` opcionális lista. A `notify.*` azonosítók a konfigurációban rögzíthetők, a fejlesztési változat nem hívja őket.
- A `locations` útvonalazonosítókat és megjelenítési neveket tárol. Szabad szöveges helyszínt hozzá lehet adni a bejegyzéshez. A becsléshez konfigurált cél- és kiindulási azonosító kell. A kiindulás explicit is megadható, személy nélkül.
- A `positions` a szimulált `person.*` azonosítót rendeli helyhez, a `travel_times` irányított útvonalakat ad meg. A mintában szereplő person- és notify-azonosító fiktív. A szimulátor nem olvas GPS-t és nem igényel valódi értesítési entitást. A konfiguráció módosítása Core-újraindításkor lép életbe.
- Az `allow_assist` alapból ki van kapcsolva. Ha engedélyezett, az eredeti OpenAI Conversation ügynök a teljes kérésből választhatja az Agenda-eszközt. Az Agenda csak hitelesített HA-adminisztrátor Assist-fordulójában ad adatot vagy hajt végre írást. Az azonosíthatatlan hangszatellit nem írhat. A hozzáférés HA-fiókhoz kötött. A HA `person.*` hivatkozás nem belépési jogosultság és nem beszélőazonosítás.

A Lovelace erőforrás URL-je `/nabu_recall/agenda-card.js?v=5.1.0-alpha.4`, típusa **JavaScript module**. Kézi kártya:

```yaml
type: custom:nabu-recall-agenda
title: Nabu Recall Agenda
days: 7
calendars: []
max_height: 360
```

A Lovelace kártyaszerkesztőben a **Lista maximális magassága (px)** mezőben állítható be a lista korlátja. Alapértéke 360 px, a 0 érték korlát nélküli. A beállítás kártyánként érvényes.

A `calendars` listába az adott tesztotthon ténylegesen létező és hozzáférhető `calendar.*` azonosítói írhatók. A kártya adatai, az adminisztrátori WebSocket-műveletek és a statikus erőforrás külön útvonalon érhetők el. A kártya a HA időzónáját használja.

## Strukturált próba

Az adminisztrátori HA WebSocket `nabu_recall/agenda` végpontja paraméter nélkül kártyanézetet ad. Az opcionális `operation` objektumban `catalog`, `list`, `create`, `assign` és `unassign` művelet adható meg. Példa egy szimulált, tárolt elemre:

```json
{
  "id": 10,
  "type": "nabu_recall/agenda",
  "operation": {
    "action": "create",
    "title": "Mesterséges fejlesztői próba",
    "starts_at": "2027-01-03T14:00:00+01:00",
    "person_id": "qa_a",
    "destination_id": "studio",
    "buffer_minutes": 10
  }
}
```

A várható indulás **13:15** budapesti idő szerint. Személy, helyszín és célazonosító nélkül is tárolható az esemény. Az `assign` művelethez a válasz tényleges `item.id` értéke és egy konfigurált `person_id` kell, az `unassign` művelethez az `item_id`. Az APP SQLCipher adatbázisa nem része az Agenda tárolásának. Az Agenda a HA privát jogosultságú `.storage/nabu_recall_agenda.json` fájljában marad meg, amelyet az adminisztrátori HA-mentés érzékeny adatként kezeljen. Az 5.0.1 normál beszélgetési naplózása tovább működik.

Ebben a szakaszban a becslés a kártyán vagy eszközválaszban jelenik meg. Értesítéshez, helyfigyeléshez és indulási ütemezéshez nincs futó háttérfolyamat. Az APP és a normál naptári események külön kezelhetők.

[Home Assistant WebSocket dokumentáció](https://contributors.home-assistant.io/frontend/extending/websocket-api/)
