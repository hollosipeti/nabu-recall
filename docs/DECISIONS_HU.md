# Fejlesztési döntések

A 2026. december 22-i döntések helyi, 5.0.0-alpha.1 hatókörűek. Az elfogadás itt implementációs döntés. Telepítési és kiadási engedély külön szükséges.

| ID | Állapot | Indok, következmény és ellenőrzés |
|---|---|---|
| D01 | elfogadva | Hibrid Assist-eszköz. A natív fordulóhoz nincs kötelező keresés. A modell kihagyhatja a szükséges hívást. Élő pontosság mérendő. |
| D02 | elutasítva | Új előzetes modellbesorolás. Soros költség és új hibapont, lásd a recovery tapasztalatát. |
| D03 | elutasítva | Szóegyezés hiánya mint vétó. A két mesterséges háztartás közvetett kérdésére nincs szó szerinti találat. Az egyértelmű helyi preferencia megmarad. |
| D04 | elfogadva | A modell kizárólag az aktuális fordulót olvashatja vissza keresési bemenetként. A teljes előzmény adatbázisából az APP válogat. Ismételt hívásnál közös eredmény, következő fordulóban új kötés. |
| D05 | elutasítva | Pusztán prompttal tiltott webkeresés. A szolgáltatói eszköz a HA-listán kívül van. |
| D06 | elfogadva | Csak igazoltan web nélküli Assist upstream. Ez konfigurációs előfeltétel és korlátozza az eddigi ügynök használhatóságát. |
| D07 | elutasítva | Nyugta nélkül háttérbe tett naplóírás. Leálláskor adatvesztést kockáztat. A tanulás marad aszinkron. |
| D08 | elfogadva | M02 teljes szöveg és opcionális külön feladat ugyanazon írástervező válaszában. Nincs új osztályozó hívás. |
| D09 | halasztva | Hatókör és naptári nyelvi ellenőrzések kiváltása. Előfeltétel a stabil tényazonosító, forrás és a kétoldali regresszió. |

Új bejegyzéshez folyamatos ID, dátum, állapot, döntéshozó, verzió, alternatíva, indok, kockázat, mérési bizonyíték és visszavonási feltétel szükséges. A korábbi sort megőrizzük, felülíráskor az új sor hivatkozik az előző ID-ra. Az élő jóváhagyás forrása csak tulajdonosi döntés lehet. A mérési kapuk az [architektúraleírásban](ARCHITECTURE_5_HU.md) szerepelnek.

## 2026. december 22. – D10, tulajdonosi követelmény, elfogadva

Az 5.0.0-alpha.2 integrációban D01, D03 és D08 pontosítása érvényes. Minden szemantikai útvonalat az eredeti OpenAI Conversation ügynök választ. Az előzetes determinisztikus kivételek és az önálló napirend rövid útja megszűntek. A helyi találat kizárólag eszközön belül használható. A megoldás többletköltsége a korábban közvetlenül kiszolgált kérdések modellköre. A teljes bemenetet, a művelet sorrendjét és az eszköz nélküli esetet a test_response_extraction és test_calendar_routing ellenőrzi. Eltérés esetén a mérés megállítandó, új előzetes nyelvi szabály nem vezethető be.
