# Agenda 5.2.2 – migráció és kiadási feltételek

## Személybeállítások

A HA-személyentitás az elsődleges. A korábbi Agenda-rekordazonosítók a tárolóban megmaradnak. Ha két rekord ugyanahhoz a HA-személyhez tartozik, az integráció az első tárolt rekordot jeleníti meg, a többi azonosítót pedig ugyanarra a személyre oldja fel. A meglévő eseményhivatkozások, régi névváltozatok és kézi értesítési célok megmaradnak. A duplikált rekordokban külön mentett értesítési célokat az integráció egyesíti. A kézi célok később egyetlen helyen szerkeszthetők.

Az új bejegyzéshez HA-személyt kell választani. A régi, csak helyzetkövetőhöz kötött rekord tovább működhet, és a **Személyek és telefonok** alatt HA-személyhez kapcsolható. A Companion-cél automatikus felismerése az aktív mobilos helyzetkövetőhöz tartozó egyetlen elérhető értesítési entitást használja. A többértelmű vagy régi műveletként regisztrált cél kézzel adható meg.

## Események és küldési nyugták

A korábbi eseményenkénti `remind` mező a visszaállíthatóság miatt olvasható marad. A hozzárendelt vagy egyértelmű címkezdő személynévvel azonosítható natív eseményeket az Agenda a kijelölt naptárakban, illetve a meglévő összekapcsolt naptárakban automatikusan ellenőrzi. Az időzített eseményhez, személyhez és úti célhoz becslés készül. A globális kapcsoló engedélyezi a küldést, ezért egy korábban külön be nem jelölt esemény is küldhet értesítést. Az esedékességkor az Agenda újraellenőrzi a menetidőt és a naptári előfordulást.

Az esemény- és nyugtaazonosítók változatlan formátumúak. A korábbi küldési nyugta továbbra is megakadályozza az azonos célra történő ismétlést. A cím alapján feloldott személy a naptári esemény olvasásakor áll elő. A feloldás nem írja át sem a naptári címet, sem a tárolt Agenda-hozzárendelést.

## Beállítások és visszaállítás

A mentett úti célok szerkesztési helye a **Mentett helyszínek** menü. Az általános menü naptár-, menetidő- és küldési beállításokat tartalmaz. Az APP 5.2.0 és az SQLCipher-tároló változatlan. Az integráció frissítése előtt készíts visszaállítható Core- és APP-mentést. Az 5.2.1 visszaállításakor a korábbi eseményenkénti jelölés működése tér vissza. Ha a két verzió között kézi telefon-hozzárendeléseket szerkesztettél, az eredeti beállítások visszaállításához használd a frissítés előtti Core-mentést.

## Kiadási kapu

- Determinisztikus tesztekkel ellenőrizd az 5.2.1-es duplikált rekordok, hivatkozások és nyugták megtartását, az egyértelmű és többértelmű címkezdő személyneveket, valamint a kézi felülírást.
- A DEV-en ellenőrizd a korábbi Agenda-, naptár- és Assist-viselkedést, a friss és elavult helyadatot, a kézi és hangutasítással létrehozott események automatikus becslését, valamint a globális kapcsolót és az egyszeri küldést. A HA-művelethívás és a fizikai kézbesítés külön eredmény.
- A stabil kiadáshoz szükséges a teljes kiadási CI, a korábbi verzióval azonos feltételeken mért funkcionális és teljesítmény-összehasonlítás, valamint a tulajdonosi jóváhagyás. Éles adat csak külön ellenőrzéssel használható.
