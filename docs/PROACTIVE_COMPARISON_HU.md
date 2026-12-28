# Proactive és Agenda – tanulságok és következő lépés (2026-12-28)

**Kiindulás:** stabil MAIN 5.2.0, APP és HA-integráció. A tulajdonos visszajelzése alapján az Agenda hasznos, a próbaértesítés mind a négy családtag telefonjára beérkezett. Ez a fizikai próbaértesítést igazolja, nem az automatikus Waze-időzítést vagy a hangos emlékeztetést.

## Régi és új megoldás

| Régi hiba / tapasztalat | Mi változott az 5.2.0-ban? | Mi maradt nyitva? |
| --- | --- | --- |
| A „23-án” hol működött, hol nem; a „nem egész napos” sorozatkérést indított. | A teljes mondatot és kontextust az eredeti OpenAI Conversation kapja, a strukturált naptári műveletet a Python ellenőrzi. Az időpont és az esemény hatóköre külön adat. | A magyar dátum- és sorozatkombinációk nem mind igazoltak. |
| A helyszín/pontosítás blokkolta a mentést; az elutasított cím is beíródott. A 14-ről 15 órára javítást elveszítette. | A személy, helyszín és emlékeztető opcionális, a natív naptár önállóan működik. Utólag a meglévő eseményhez lehet rendelni őket. | Az összes régi többfordulós helyszínpélda ismételt élő ellenőrzése nincs igazolva. |
| A külön Agenda-nyilvántartás 5.1.1-ben nem találta a natív naptárba mentett eseményt. | Egyetlen eseményforrás: a tényleges HA-naptár. Az Agenda csak azonosítóhoz kötött kiegészítő adat; átütemezést, törlést és ismétlődési előfordulást külön kezel. | Eltérő naptárszolgáltatók és sorozat-kivételek. |
| Az esemény címe téves útvonalírást váltott ki még az új Agenda első változatában is. | A kifejezett útvonalkérés forrását a Python ellenőrzi, és az igazolt naptári mentésből ad visszaigazolást a kéretlen kísérlet esetén; nincs külön osztályozó AI. | A modell eszközválasztása továbbra sem tévedhetetlen. |
| 559 automatikus teszt átment, de a valódi beszélgetés elbukott. | Az élő modell választását, a tényleges adatállapotot, írások számát, magyar választ és szimulált/éles kézbesítést külön kell igazolni. | A családi használat nem helyettesíti a fejlesztői ellenőrzést. |

## Milyen emlékeztető van már?

- A naptári programhoz kapcsolt, személyre és célpontra szabott Waze-indulási emlékeztető létezik. Két valódi Waze-lekérdezés szimulált kiindulási pontokkal, valamint a szimulált értesítés egyszeri küldése, újraindítás- és törlésvédelme igazolt a korábbi 5.2.0 elfogadásban.
- A telefonos próbaüzenet mind a négy készüléken megérkezett (tulajdonosi visszajelzés). A tényleges automatikus indulási értesítés teljes láncát még élesben kell igazolni.
- A naptártól független, időponthoz kötött emlékeztető, felkészülési emlékeztető, hangos célzott kézbesítés, halasztás/nyugtázás nem tekinthető igazolt 5.2.0 funkciónak. A natív HA-időzítő ettől külön szolgáltatás.

## Javasolt sorrend (nem implementációs engedély)

1. Először a meglévő Agenda automatikus indulási útvonalának tényleges ellenőrzése egy kontrollált programmal: helyadat, Waze, címzett, időzítés, egyszeri kézbesítés; módosítás/törlés után ne menjen ki elavult értesítés.
2. Csak ezután, külön tulajdonosi jóváhagyással, a naptártól független emlékeztetők: explicit kérés, konkrét címzett és időpont, módosítás/törlés, tartós ütemezés. Az AI értelmezzen, a determinisztikus végrehajtó ellenőrizzen és ütemezzen; ne legyen új előzetes szándékosztályozás.
3. Később opcionális jelenlétalapú hangos kézbesítés, csendes időszak, halasztás és nyugtázás. Nincs szokástanulás, a naptár és a normál Assist útvonala nem változik. A telefonos és hangos csatorna kézbesítését külön igazoljuk.

A mostani siker kulcsa nem egy erősebb prompt, hanem a szűk, ellenőrizhető felelősségi körök: naptár = esemény, Agenda = opcionális hozzárendelés, ütemező = értesítés. Új funkció nem kerülhet a stabil főágba igazolt teszt és tulajdonosi elfogadás nélkül.

**Források:** [HISTORY.md](../HISTORY.md) (2026. december 20-i kudarcelemzés és 5.1.2 alfák), [aktuális státusz](STATUS_HU.md), [Agenda audit](AGENDA_ROUTE_AUDIT_HU.md), [Agenda útmutató](AGENDA_PHASE1_HU.md).
