# Nabu Recall Agenda és indulási emlékeztető

## Az Agenda megtekintése

Az 5.3.6-os integrációtól a bejelentkezett felhasználók a Home Assistantban számukra olvasható naptárak eseményeit minden képernyőszélességen egy oszlopban látják. Az 5.3.7-es integrációtól az esemény létrehozásához és törléséhez a naptár Home Assistant-beli olvasási és vezérlési jogosultsága kell. Az Agenda személy-hozzárendeléseinek szerkesztése adminisztrátori művelet.

## Esemény létrehozása és törlése a kártyán

Az 5.3.0 integráció **Új esemény** gombja a kártyán megjelenő, írásra alkalmas naptárakat kínálja fel. Ha a beállított alapértelmezett naptár is köztük van, előre ki van választva. Add meg a címet és a kezdést, illetve szükség esetén a befejezést és a helyszínt. Időzített eseménynél a befejezés alapértelmezésben 30 perccel későbbi. Egész napos eseménynél a megadott utolsó nap is hozzátartozik az eseményhez. A dátum és az óra a Home Assistant időzónájában értendő.

Az egyszeri esemény részleteiben az **Esemény törlése** gomb megerősítést kér, és kiírja a címet, a kezdést és a naptárt. A kártya időközben változott eseménynél újraolvasást kér. Az ismétlődő eseményeknél és a törlést nem támogató naptáraknál a gomb rejtve marad. A keresés és mentés ugyanazokat az ellenőrzéseket használja, mint a naptárműveletek. A kártya frissítése után teljes HA Core-újraindítás tölti be az új kártyafájlt.

Ha egy szolgáltatónál az írási képesség nem érhető el, a kártya az olvasható eseményeket továbbra is megjeleníti. Lekérdezési hibánál a rövid üzenet mellett a rendelkezésre álló WebSocket-hibakód is látszik.

## 5.2.0 – naptárhoz kapcsolt Agenda

Az APP és az integráció közös verziója 5.2.0. A naptári esemény a meglévő HA-naptárban jön létre. Ha a kérésben nincs naptárnév, a Recall beállított alapértelmezett írási naptára a cél. Ha a kártyához sem választasz külön naptárat, a beállított alapértelmezett naptár jelenik meg.

A személy, helyszín és értesítés nem kötelező, és egy normál naptári mentés nem állít be önmagától útvonalat. A normál naptári mondatot követheti például a „Rendeld hozzá ezt a programot Apához!” kérés. A személy, helyszín és emlékeztető a szolgáltató eseményazonosítójához kapcsolódik. Sorozatnál a kiválasztott előforduláshoz tartozik. Az Agenda csak azonosítóval visszaellenőrizhető eseményhez rögzít hozzárendelést. Mentés után hiányzó vagy bizonytalan azonosítónál kérj friss naptárlekérdezést.

A kártya a HA naptár-entitásának színét használja, ha elérhető. Egyébként az Agenda grafikus beállításaiban választhatsz tartalékszínt. Az 5.3.3 fejlesztői változatában a kártya feloldja a HA-témaszínt, és hiányzó vagy érvénytelen színérték esetén automatikusan a megadott Agenda-tartalékszínt használja. A Google módosításai és törlései a HA következő naptárszinkronja után látszanak. Küldés előtt az Agenda közvetlenül ellenőrzi a Google-eseményt. Törölt, módosult vagy elérhetetlen eseményhez a korábbi útvonal alapján nem küld értesítést. Azon szűrt Google-naptáraknál, amelyekhez ez a közvetlen ellenőrzés nem végezhető el, az értesítés elmarad.

A korábbi külön Agenda-bejegyzéseket a kártya archívuma mutatja. Egy már létező esemény kijelölésével, megerősítés után átvehetők a hozzárendelések és a küldési nyugták. A régi tárolófájl változatlanul megmarad. A leválasztott régi bejegyzésekhez nincs automatikus értesítés.

## Bekapcsolás

A Nabu Recall HA-integrációban nyisd meg a **Beállítások → Eszközök és szolgáltatások → Nabu Recall → Konfigurálás** űrlapot. Az alapértelmezett írási naptár, a kártyán megjelenített naptárak és az összes Agenda-beállítás ezen az egy görgethető felületen található.

Ha egy kézzel felvett esemény a HA naptárnézetében látszik, az Agendában viszont nem jelenik meg, ellenőrizd az esemény naptárát és az Agenda naptárlistáját. A kártya saját naptárlistája felülírhatja az integráció alapértelmezett listáját. Az Assist eléréshez a nem alapértelmezett naptárt a Home Assistantban is tedd elérhetővé az Assist számára. A személyre szűrt Agenda-lekérdezés a már hozzárendelt eseményeket adja vissza.

## Személy, telefon és helyszín

A **Személyek és telefonok** szakaszban a meglévő HA-személyeket használhatod. A lista hozzáadás gombjával választhatsz új személyt. A telefonos felülírást ugyanannak a bejegyzésnek a szerkesztésekor adhatod meg. Egyértelmű egyezésnél az Agenda az aktív helyzetforráshoz tartozó Companion-telefont választja. Az esemény címének elején álló személynevet automatikusan felismeri. A kártyán kiválasztott személy elsőbbséget élvez. [Home Assistant személyek és helyzetkövetők](https://www.home-assistant.io/integrations/person/)

A **Mentett helyszínek** szakaszban névhez rendelhetsz címet, koordinátát vagy meglévő HA-zónát. A „haza” az otthon koordinátáira mutat. A „munkahely” és a „szokásos helyszín” egyértelmű egyezéshez mentett helyet vagy HA-zónát igényel. Hangkérésnél az Assist ellenőrzött tartós emlék alapján is tisztázhatja a helyet. Helyszín nélküli kézi bejegyzésnél az Agenda a címben szereplő személynév után álló helynevet pontos egyezéssel keresi az APP aktuális, tartós címadataiban. Például az „Apa Fogorvos” eseményhez a „Fogorvos címe: 1000 Mintaváros, Kert utca 15.” alakú tartós emlék használható. A személyhez tartozó „Munkahely” és „Szokásos helyszín” egyezéshez a címnek az adott személyhez kell tartoznia. Több egyezésnél a kártya pontosítást kér. A kifejezetten megadott naptári helyszín elsőbbséget élvez.

## Telefonos próbaértesítés

1. Adminisztrátorként nyisd meg a **Fejlesztői eszközök → Műveletek** oldalt. A Nabu Recall integráció beállítási űrlapjának tetején a **Próbaértesítés küldése – Műveletek** hivatkozás is ide vezet.
2. Válaszd az **Agenda próbaértesítés** (`nabu_recall.agenda_test_notification`) műveletet.
3. A **Személy** mezőben válassz egy Agendában beállított HA-személyt. Az Agenda a hozzá beállított vagy az automatikusan felismert Companion-célt használja. Ha közvetlenül egy telefont akarsz tesztelni, a **Személy** mezőt hagyd üresen, és az **Értesítendő telefon** mezőbe írd a telefon `notify.*` azonosítóját. Egyszerre egyféle célt adj meg.
4. Futtasd a műveletet, majd a telefonon ellenőrizd a „Nabu Recall Agenda próbaértesítés” üzenet beérkezését.

A kézi telefoncél példája a Műveletek YAML-nézetében. A példaazonosítót cseréld a saját Companion-célodra.

```yaml
action: nabu_recall.agenda_test_notification
data:
  target: notify.mobile_app_pelda_telefon
```

A próbaértesítés a mobilos csatornát ellenőrzi. Az automatikus időzítést és az Assist-bemondást külön kell próbálni. A beállítások mentésekor próbaértesítés nem indul. [Home Assistant Companion értesítések](https://companion.home-assistant.io/docs/notifications/notifications-basic/)

## Indulási emlékeztetők

Az **Adatvédelem és haladó beállítások** szakaszban válaszd a **Waze** menetidő-szolgáltatót és a megfelelő régiót. Az Agenda a következő két nap megfelelő eseményeihez automatikusan számol, a legutóbbi érvényes helyadatból. Hiányzó vagy érvénytelen helyzetnél a kártya megjelöli az okot. [HA Waze Travel Time](https://www.home-assistant.io/integrations/waze_travel_time/)

Szöveges cél esetén az Agenda a beállított Photon-végpontnak küldi a célhelyszín megnevezését. A Waze az indulási és célkoordinátát kapja meg. A naptári helyszín olvasható marad. A nyilvános Photon végpont helyett saját HTTPS-végpontot is megadhatsz. Üres mezővel a külső címfeloldás kikapcsolható. A kártya külön jelzi a bizonytalan vagy feloldhatatlan helyet, a szolgáltatáshibát és a hiányzó útvonalat. [Photon](https://github.com/komoot/photon) A címfeloldó a cél szövegét kapja meg. A személy neve, a kiindulási koordináta és a többi emlékadat a címfeloldóhoz nem kerül. A Waze az útvonalhoz a két koordinátát kapja meg. A Photon eredményét az Agenda helyben gyorsítótárazza. Külső címfeloldás nélkül a HA-zónák és a beállított koordináták továbbra is használhatók.

Az **Adatvédelem és haladó beállítások** szakaszban kapcsolható be az **Esri ArcGIS tartalék címfeloldás magyar utcacímhez**. Az ArcGIS akkor fut, ha a Photon nem ad elfogadható, egyértelmű találatot vagy a Photon-lekérdezés sikertelen. Ekkor ugyanaz a célcím az Esri szolgáltatásához is eljut. Az Agenda csak pontos címponthoz tartozó település-, utca- és házszámegyezést fogad el, a betűjelet is beleértve. Az ArcGIS koordinátáját az Agenda az aktuális útvonalhoz használja. A kapcsoló alapból ki van kapcsolva, és üres Photon-végponttal külső címfeloldás továbbra sem történik. [ArcGIS címtalálatok](https://developers.arcgis.com/rest/geocode/response-types/)


A globális kapcsoló szabályozza az automatikus értesítést. Az **Indulás előtti értesítés (perc)** 0 és 60 perc közötti érték. Az alapérték 10 perc, a 0 perces beállítás az indulás időpontjában küld értesítést. Az előértesítés elküldése után is frissül a menetidő és az indulási becslés. Az **Alapértelmezett hangasszisztens** az otthon lévő címzettnél a mobilértesítés mellett mondja be a figyelmeztetést. Az Agenda a küldési nyugtával védi az eseményt az ismétléstől. [Assist hangos bemondás](https://www.home-assistant.io/actions/assist_satellite.announce/)

## Lovelace kártya

A böngésző frissítése után az **Irányítópult szerkesztése → Kártya hozzáadása** menüben keresd a **Nabu Recall Agenda** kártyát. A grafikus szerkesztőben megadható a cím, a napok száma, a lista maximális magassága, valamint hogy a kártya az integráció vagy egy saját naptárlista beállításait kövesse. A 0 px magasságkorlát nélküli listát jelent. A Home Assistant frontendje az integrációhoz tartozó verziózott JavaScript-URL-t automatikusan tölti be. A már megnyitott irányítópult az oldal újratöltésekor vált az új kódra.

## Frissítés 5.1.0-ról

A Core az integráció telepítése utáni első induláskor egyszer átveszi az érvényes Agenda YAML-beállításokat. A korábbi fájl és az Agenda-tároló megmarad. Az import után az integráció grafikus beállításai használatosak. A szokásos Agenda-módosítások mentéskor alkalmazódnak, külön Core-újraindítás nélkül. Frissítés előtt készíts teljes mentést a [frissítési útmutató](../README.md#4-frissítés-és-visszaállítás) szerint.
