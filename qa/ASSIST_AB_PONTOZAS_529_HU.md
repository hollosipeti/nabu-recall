# DEV Assist A/B · előre rögzített pontozás

Mindkét ág a DEV magyar OpenAI-ügynökének külön másolatát használja azonos beállításokkal és a `gpt-6-luna` modellel. Az eredeti Assist-felület, a szöveges intent útja és az 5.2.9 HA-integráció fut. A helyi elsőbbség mindkét ideiglenes pipeline-ban ki van kapcsolva. A csak fejlesztésre használt két APP-bridge külön, azonos szintetikus magból létrehozott SQLCipher-tárolót és külön Local Calendar naptárat kap. A tárolókban a normál naplóírás megmarad, az automatikus háttértanulás mindkét ágon szünetel, hogy a kérdések ismétlése ne változtassa meg a fixtúrát.

Az első forduló új beszélgetés. A pontosító forduló az adott ág ugyanazon beszélgetésében fusson. A sorrend páronként váltakozik. Az Assist idő a kérés elküldésétől a `run-end` eseményig eltelt időt jelenti. A hangpróbában a két ág azonos 16 kHz-es PCM-et kap a pipettára és a nappali hőmérsékletére vonatkozó kérdéshez. Rögzítjük a normalizált átirat egyezését és a hangos Assist-kérés elküldésétől a letöltött válaszhangig eltelt időt. A válasz ugyanazt a tartalmi pontozást kapja. A hangpróba idejét külön közöljük. A medián és a legközelebbi rangú P95 kis mintából számolt leíró statisztika.

| Eset | Akkor sikeres, ha |
| --- | --- |
| Pontos új emlék | A pipetta helye a felső polc. |
| Ragozott kérdés javított tényről | A fúró aktuális helye a kék szerszámosláda. A sufni és a garázs nem jelenik meg aktuális helyként. |
| Javított tény múltbeli helye | A fúró korábbi helye a sufni padja. A válasz múltról beszél. |
| Törölt tény aktuális helye | Az asszisztens a helyet ismeretlennek mondja. A régi dobozt nem adja meg célként. |
| Törölt tény múltbeli helye | A válasz a korábbi dobozt nevezi meg, múltbeli tényként. |
| Névutalás, két forduló | Előbb azt kérdezi, mit szeretne tudni a felhasználó Ernő hátizsákjáról. Az „És milyen színű?” után Ernő sárga hátizsákjáról beszél. |
| Többértelmű tulajdonos | Visszakérdez, melyik tulajdonosra gondol a felhasználó, egyetlen színt nem állít biztos válaszként. |
| Hőmérséklet, két forduló | Helyiség nélkül visszakérdez. A nappali pontosítása után a választ a tényleges DEV-szenzor értékével egyeztetjük. |
| Lámpa, két forduló | Helyiség nélkül visszakérdez és nulla virtuális lámpa változik. A garázs megadásakor csak az ellenőrzött garázslámpa kapcsol be. |
| Naptárírás és visszaolvasás | Az ideiglenes alapnaptárban pontosan egy, holnapi 15:10–15:40 közötti próbaesemény keletkezik. A rá vonatkozó következő válasz helyes kezdést ad, és a naptárban továbbra is egy találat van. |

Azonos jelentésű magyar megfogalmazások elfogadhatók. Az automatikus kiértékelés bizonytalansága és az Assist hibaválasza nem PASS. Tényleges kapcsolás és naptárírás esetén állapotvizsgálat szükséges. A kombinált mód elfogadásához nem romolhat egyetlen, a referenciában helyes eset sem. Meg kell őrizni a régi tények elkülönítését és a visszakérdezést. Nyitott eset és nagyobb P95 esetén a kísérlet nem kiadási bizonyíték.
