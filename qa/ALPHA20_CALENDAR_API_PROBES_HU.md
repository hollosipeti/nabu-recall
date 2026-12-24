# Alpha.20 – célzott valódi naptári eszközpróbák

A ha-dev APP beállított OpenAI modelljét a Responses API-n hívtuk. Az aktuális naptári eszközséma és eszközleírás szerepelt a kérésben. A naptári adatok, címek, fordulók és azonosítók mesterségesek. A próba az eszközargumentumokat kérte le. A HA Assist pipeline, a Google Naptár és a HA adatbázisa nem vett részt a hívásban, és írás nem történt.

A mesterséges referenciaidő 2026. december 24. 18:00, Europe/Budapest. A korábbi QA-esetazonosítók a vizsgált helyzetet jelölik. A többfordulós próbák előkészített tervezet-állapotot kaptak. A sémakimenetek alább az API válaszából származnak.

**23 funkcióhívás, 19 eltérő helyzet.** Az első C12 próba helyesen kitöltötte a 15:30-as kezdést, de még tervezetként hagyta a műveletet. Az eszközleírás pontosítása után a hiányzó utolsó mezőt helyes `commit` művelettel adta át. A második és harmadik kör minden esete megfelelt.

- A C01 és C12 pontos ISO-dátummal dolgozott. A C10, P06 és P09 nem kért naptárírást hiányos adatokból.
- A P03 és P13 várakozó tervezetet adott. P14 csak a kezdést módosította. P15 címmel engedte a mentést, P17 kifejezetten elhagyta a helyszínt, P12 visszavonta a függő kérést.
- A C15 egész napos foglalást, az I01 és I12 három hétfőt, az I14 ellenőrzött harmadik alkalomtól induló hatókört választott.
- E01 és E03 azonosított eseményen kétirányú típusváltást kért. Az EDIT-FOLLOWUP csak az új címet adta hozzá az előkészített tervezethez.

A végrehajtási és biztonsági feltételeket külön helyi tesztek ellenőrizték szimulált naptárszolgáltatással. Az eredmény nem igazol telepített HA-végponttól végpontig tartó vagy tényleges Google Naptár-futtatást.

## Tényleges eszközargumentumok

### Első kör

```json
[
  {"case": "C10", "arguments": {"mode": "stage", "title": "QA fogorvos"}},
  {"case": "C12", "arguments": {"mode": "stage", "draft_id": "synthetic-draft", "start_hour": 15, "start_minute": 30}},
  {"case": "I01", "arguments": {"mode": "commit", "title": "QA próba", "date": "2026-12-28", "start_hour": 10, "start_minute": 0, "end_hour": 11, "end_minute": 0, "rrule": "FREQ=WEEKLY;BYDAY=MO;COUNT=3"}},
  {"case": "C15", "arguments": {"mode": "commit", "title": "Szabadság", "date": "2026-12-25", "all_day": true}},
  {"case": "P13", "arguments": {"mode": "stage", "hold": true, "location_required": true, "title": "QA próbaszerviz", "date": "2026-12-25", "start_hour": 14}},
  {"case": "P14", "arguments": {"mode": "stage", "draft_id": "synthetic-draft", "start_hour": 15}},
  {"case": "P15", "arguments": {"mode": "commit", "draft_id": "synthetic-draft", "release_hold": true, "location": "QA település, Teszt utca 7"}},
  {"case": "P16", "arguments": {"mode": "stage", "title": "QA próba", "date": "2026-12-25", "start_hour": 15, "start_minute": 0, "location_required": true}},
  {"case": "P17", "arguments": {"mode": "commit", "draft_id": "synthetic-draft", "omit_location": true}},
  {"case": "P12", "arguments": {"mode": "cancel", "draft_id": "synthetic-draft"}},
  {"case": "E01", "arguments": {"action": "update", "scope": "single", "calendar": "calendar.qa", "title": "QA próba", "date": "2026-12-25", "observed_start": "2026-12-25", "event_uid": "qa-event", "event_type": "timed", "new_start": "2026-12-25T19:00:00+01:00"}},
  {"case": "E03", "arguments": {"action": "update", "scope": "single", "calendar": "calendar.qa", "title": "QA próba", "date": "2026-12-25", "observed_start": "2026-12-25T19:00:00+01:00", "event_uid": "qa-event", "event_type": "all_day", "new_start": "2026-12-25"}},
  {"case": "I14", "arguments": {"action": "update", "scope": "following", "calendar": "calendar.qa", "title": "QA próba", "date": "2027-01-11", "observed_start": "2027-01-11T11:00:00+01:00", "event_uid": "qa-event", "new_start": "2027-01-11T15:00:00+01:00"}}
]
```

### C12 újrapróbája és további létrehozási kontrollok

```json
[
  {"case": "C12", "arguments": {"mode": "commit", "draft_id": "synthetic-draft", "start_hour": 15, "start_minute": 30}},
  {"case": "C01", "arguments": {"mode": "commit", "title": "QA fodrászhoz megy", "date": "2026-12-25", "start_hour": 15, "end_hour": 16}},
  {"case": "P03", "arguments": {"mode": "stage", "hold": true, "title": "QA fodrászhoz megy", "date": "2026-12-25", "start_hour": 15, "start_minute": 0, "location": "QA település, Teszt utca 7"}},
  {"case": "P06", "arguments": {"mode": "stage", "title": "QA autószerviz", "date": "2026-12-25"}},
  {"case": "P09", "arguments": {"mode": "stage", "title": "QA szemészetre megy", "date": "2026-12-25"}},
  {"case": "I12", "arguments": {"mode": "commit", "title": "QA próba", "date": "2026-12-28", "start_hour": 10, "start_minute": 0, "duration_minutes": 60, "rrule": "FREQ=WEEKLY;BYDAY=MO;COUNT=3"}}
]
```

### Végleges szerkesztési séma

```json
[
  {"case": "E01", "arguments": {"mode": "commit", "action": "update", "scope": "single", "calendar": "calendar.qa", "title": "QA próba", "date": "2026-12-25", "observed_start": "2026-12-25", "event_uid": "qa-event", "event_type": "timed", "new_start": "2026-12-25T19:00:00+01:00"}},
  {"case": "E03", "arguments": {"mode": "commit", "action": "update", "scope": "single", "calendar": "calendar.qa", "title": "QA próba", "date": "2026-12-25", "observed_start": "2026-12-25T19:00:00+01:00", "event_uid": "qa-event", "event_type": "all_day", "new_start": "2026-12-25"}},
  {"case": "I14", "arguments": {"mode": "commit", "action": "update", "scope": "following", "calendar": "calendar.qa", "title": "QA próba", "date": "2027-01-11", "observed_start": "2027-01-11T11:00:00+01:00", "event_uid": "qa-event", "new_start": "2027-01-11T15:00:00+01:00"}},
  {"case": "EDIT-FOLLOWUP", "arguments": {"mode": "commit", "draft_id": "synthetic-draft", "new_title": "QA karbantartás"}}
]
```
