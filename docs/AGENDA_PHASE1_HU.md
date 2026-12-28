# Nabu Recall Agenda · 5.1.0 fejlesztési ág

A `feature/agenda-phase1` ág tartalmazza a stabil 5.0.2 javításait. A fejlesztési integráció verziója **5.1.0-alpha.7**. Az APP 5.0.2 forrása megegyezik a stabil taggel.

Az Agenda használatához adj `agenda` blokkot a meglévő `nabu_recall` konfigurációhoz. Személy és helyszín nélkül is létrehozható program. A Lovelace a megadott natív naptárakat olvassa. Az Agenda saját programjait a HA privát tárolója kezeli, és egy Agenda-művelet sem hoz létre vagy módosít natív naptáreseményt. A meglévő naptárak, automatizációk és TTS továbbra is a HA saját szolgáltatásait használják. A fejlesztési változatban a személyre szabott indulási emlékeztető kifejezetten Agenda-programhoz kérhető.

## Lovelace

Vedd fel JavaScript-modul erőforrásként a `/nabu_recall/agenda-card.js?v=5.1.0-alpha.7` címet. Példa kézi kártyára:

```yaml
type: custom:nabu-recall-agenda
title: Nabu Recall Agenda
days: 7
calendars: []
max_height: 360
```

A **Lista maximális magassága (px)** a vizuális szerkesztőben kártyánként állítható. Az alapérték 360 px, a megengedett tartomány 0–1200, a 0 magasságkorlát nélküli. A kártya a HA időzónáját használja. A `calendars` listába létező és hozzáférhető `calendar.*` azonosítók kerüljenek. A natív eseményeket a kártya olvasási módban mutatja. Azonos szolgáltatói eseményazonosító és időpont esetén a több naptárból látható esemény csak egyszer jelenik meg.

## Waze és mobilértesítések

A Waze Travel Time és a Companion app céljai a Home Assistantban konfigurálhatók. A beállított Waze-úti célhoz címet vagy koordinátát adj meg. A szabad szöveges Agenda-helyszín megjelenítésre szolgál. Az úti célok és személyek strukturált azonosítóit az Assist az Agenda-katalógusból választja ki. A nyelvi szándékot a meglévő OpenAI Conversation ügynök értelmezi.

```yaml
nabu_recall:
  agenda:
    allow_assist: true
    notifications: false
    people:
      teszt_szemely:
        name: Teszt személy
        person_entity: person.teszt_szemely
        notification_targets:
          - notify.mobile_app_teszttelefon
    locations:
      teszt_cel:
        name: Teszt cél
        waze_destination: "48.5,19.5"
    waze:
      region: eu
      position_max_age_minutes: 60
```

A minta fiktív. Mobilküldéshez állítsd a `notifications` kapcsolót `true` értékre, és kérj indulási emlékeztetőt az adott programhoz. Ehhez időzített kezdés, egy konfigurált személy, friss HA `person.*` pozíció, beállított Waze-úti cél és elérhető mobilcél szükséges. A Waze az aktuális koordinátát és a beállított célpontot kapja meg. Csak ennek tudatában használj valós helyadatot. A helyadatot az Agenda nem teszi az AI-válasz vagy a napló részévé. [HA Waze művelet](https://www.home-assistant.io/actions/waze_travel_time.get_travel_times/)

A rendszer a gyorsabb érvényes útvonal menetidejét felfelé kerekíti, hozzáadja a felhasználó által megadott tartalékot, és levonja az esemény kezdéséből. Az ütemező percenként ellenőrzi a közelgő, emlékeztetőre kijelölt programokat, és küldés előtt érvényes útvonalat használ. Hiányzó személy, úticél, pozíció vagy szolgáltatás esetén menthető a program, a küldés elmarad. A Companion alkalmazás mobilcélja adható meg `notify.*` azonosítóként. [HA értesítések](https://www.home-assistant.io/integrations/notify/)

A küldési foglalás a szolgáltatáshívás előtt tartósan mentődik. Ha a válasz elveszik vagy a HA küldés közben újraindul, a rendszer nem küldi újra ugyanazt az Agenda-programot ugyanarra a célra. Ez egy bizonytalan kézbesítés elmaradását is jelentheti. A már elküldött emlékeztető átszerkesztett program esetén sem ismétlődik ugyanarra a célra. Azonos program törlése és újbóli felvétele ellen két napig véd a korábbi küldési nyugta. A mentés és törlés közben elkészült régi útvonalbecslés érvényét veszti.

## HA-fejlesztői próba

Használd a [mesterséges fixture-t](../qa/fixtures/agenda_ha_dev.yaml). A `simulation` és a Waze mód kizárja egymást. Szimulációban a pozíció és menetidő előre rögzített, és az Agenda nem használ mobilküldést. Az Assist eszköz csak a beállított ügynök hitelesített, aktív HA-adminisztrátori fordulójában használható. A `person.*` hivatkozás nem azonosít hangszóró előtt álló személyt és nem ad jogosultságot.

A `nabu_recall/agenda` adminisztrátori WebSocket-parancs `operation` objektuma támogatja a `catalog`, `list`, `create`, `update`, `delete`, `assign` és `unassign` műveleteket. Létrehozáshoz elég a cím és az ISO dátum vagy időzónaeltolással megadott kezdés. Az opcionális `remind: true` a program indulási emlékeztetőjét jelöli ki. Módosítás és törlés az Agenda-azonosító alapján történik. Az ismételt, azonos létrehozás ugyanazt az azonosítót adja vissza. A HA `.storage/nabu_recall_agenda.json` fájlja a mentésben érzékeny adatként kezelendő.

## Elfogadási állapot

A helyi regresszióban 685 Python-teszt és 12 Lovelace-ellenőrzés sikerült. A Waze-, pozíció- és mobiladatok mesterségesek. A próbák lefedik a Waze elérhetetlenségét, a régi vagy időközben változó pozíciót, a hiányzó adatokat, az eseményszerkesztést és -törlést, a küldési válasz elvesztését és az újraindítás utáni ismétlésvédelmet.

A ha-dev rendszerben a valódi Waze két szimulált kiindulásból helyes menetidőt adott. A kilenc magyar Assist-kérés eredménye 7 PASS, 1 FAIL és 1 RÉSZLEGES. A memória-visszaidézés hibája miatt a stabil kiadás előkészítése függőben maradt. A fizikai mobilkézbesítés próbáját a tulajdonos kérésére kihagytuk. [Részletes élő jelentés](../qa/AGENDA_510_LIVE_HU.md)
