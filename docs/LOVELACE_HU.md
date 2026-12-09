# Nabu Recall Agenda Card

## Telepítés

Az APP és integráció azonos alpha.31 verziójának telepítése és a Core újraindítása után, adminisztrátorként:

1. Home Assistant → Beállítások → Vezérlőpultok → jobb felső menü → Erőforrások (Resources). Ha nem látható, engedélyezd a speciális módot a profilban.
2. Új erőforrás: `/nabu_recall/agenda-card.js?v=4.0.0-alpha.31`, típus: JavaScript module.
3. Frissítsd a böngészőoldalt; a kártyaválasztóban keresd a Nabu Recall Agenda kártyát, vagy kézi YAML-kártyaként add hozzá.

```yaml
type: custom:nabu-recall-agenda
title: Családi programok
days: 7
calendars:
  - calendar.csalad
  - calendar.esemenyek
recipients: []
show_history: false
show_state: true
group_linked: true
```

A `recipients: []` minden címzettet jelent; különben person entitásazonosítók listája. A naptárak listája üresen csak emlékeztetőt mutat. A vizuális szerkesztőben is választhatók. Ha több proaktív Recall bejegyzés van, add meg a kártyán jelzett `entry_id` értéket (a vizuális szerkesztőben is megadható). A kártya nem módosít naptárat, nem indít értesítést és nem kér Waze-becslést. Naptár-adat csak a HA saját naptár API-jából származik.

A kártya emlékeztető-lekérdezése adminisztrátoroknak engedélyezett; a nem adminisztrátori családi dashboardhoz külön, ellenőrzött jogosultsági megoldás szükséges. Ne adj emiatt adminjogot más felhasználóknak. A statikus JS fájl nem tartalmaz családi adatokat. A dashboard elrejtése önmagában nem jogosultságkezelés.

A kártya 30 másodpercenként frissíti a feladatokat, a naptárakat legfeljebb 5 percenként (kézi frissítés azonnal). A szerver időzónáját használja. Az egész napos események nem kapnak kitalált időpontot. A naptárhoz kötött utazás az érkezési idő szerint kerül a listába; csak tárolt tervnél van indulási idő és menetidő. A lezárt feladatok a kiválasztott megjelenítési időszakban opcionálisan látszanak, a teljes előzmény továbbra is az APP-ban van.

## Élő teszt

- Egy időpontra emlékeztető és független naptáresemény: két külön sor.
- Egy konkrét naptáreseményhez kötött utazás: egy csoport, pontos kezdőidő esetén.
- Szűrés, egész napos esemény, állapotvezérelt emlékeztető, lezárt feladat, hibás naptár, nem admin hozzáférés, több Recall példány.
- Asztali és mobil megjelenés, sötét és világos téma, erőforrás gyorsítótár, automatikus frissítés, kártya elhagyása.
- Sem emlék, sem naptár, sem értesítési ütemezés nem módosul a kártya használatától.
