# Nabu Recall APP 5.3.4

A Home Assistant Assist kiegészítése tartós memóriával, 45 napos naplóval és intelligens naptárkezeléssel. Két komponensből áll: ez a HAOS APP tárolja és dolgozza fel az emlékeket; a külön Nabu Recall HA-integráció köti össze az APP-ot a meglévő OpenAI Conversation ügynökkel.

A stabil verziópár APP 5.3.4 és HA-integráció 5.3.3. Az Agenda az integráció opcionális funkciója; nem az APP-ban hoz létre egy második eseményt. A Tartós emlékek nézet `#azonosítójával` pontosan egy kijelzett sor törölhető. A pontosan megjelölt objektum adatai több sorból is eltávolíthatók. Bizonytalan törlési tervnél pontosítás szükséges. A napló továbbra is kereshető. [Aktuális elfogadási állapot](https://github.com/hollosipeti/nabu-recall/blob/main/docs/STATUS_HU.md)

## Mire használható?
- Tartós emlék mentése, visszakeresése, javítása, célzott részleges és többsoros törlése; 45 napos kereshető napló.
- Jelszóval védett Web UI a memória és a napló megtekintéséhez, külön jóváhagyott karbantartási műveletekkel.
- Naptári lekérdezés, egyedi eseményműveletek és opcionálisan Google heti sorozatok kezelése. Nem minden sorozatmódosítás vagy különleges Google-esemény igazolt.
- A HA meglévő eszközvezérlése, natív időzítője és konfigurált Spotify-listázása továbbra is használható.

- Opcionális Agenda a meglévő HA-naptárakhoz: személy- és helyszín-hozzárendelés, grafikus Lovelace-kártya, Waze-alapú indulási emlékeztető és Companion mobilértesítés. [Agenda beállítása](https://github.com/hollosipeti/nabu-recall/blob/main/docs/AGENDA_PHASE1_HU.md).

Az Agenda asszisztenses használatát és az automatikus mobilértesítést külön kell engedélyezni. A kézi próbaüzenet a mobilos csatornát ellenőrzi. [A telefonos próbaértesítés lépései](https://github.com/hollosipeti/nabu-recall/blob/main/docs/AGENDA_PHASE1_HU.md#telefonos-próbaértesítés)

## Beállítás

Az APP Supervisor konfigurációjában: `openai_model` (példa: `gpt-6-luna`), legalább 32 karakteres `bridge_token`, `dashboard_password`. Az OpenAI API-kulcsot a jelszóval védett APP Web UI **Rendszer → API-kulcs** menüpontjában add meg vagy cseréld; a felület csak a beállítottságot mutatja, az értéket soha. Régi telepítésnél az APP induláskor titkosított helyi tárba migrálja a kulcsot, majd a Supervisor saját API-ján törli a régi options mezőt. Az 5.3.5 fejlesztői APP az alkalmazássocketet részesíti előnyben. Régi Supervisoron, amely nem ad alkalmazássocketet, az APP saját tokenjét használja. Ha ezt nem tudja igazolni, az indulás leáll. A belső APP-cím a Home Assistant által kijelzett Hostname és 8765 port. A két portot ne tedd ki külső hálózatra.

A `developer_mode` alapértelmezésben kikapcsolt. Bekapcsolva a **Tartós emlékek** és a **45 napos napló** listájában törlésre jelölhetők az egyes sorok. A törlést az előnézetben kell jóváhagyni. A védett naplósorok kimaradnak. A **Memóriakezelés** alatt külön megerősítéssel törölhető a teljes tesztmemória: tartós tények, aktív és archivált napló, függő tanulás, műveleti nyugták és visszavonási előzmények. A művelet nem indít AI-hívást; a konfigurációt és kulcsokat megőrzi. Csak elkülönített fejlesztői rendszerben használd, ellenőrzött mentés után.

## Frissítés és mentés

A migráció előtti mentésekben a régi Supervisor options mező még tartalmazhatja a korábbi kulcsot; a mentések önmaguktól nem tisztulnak meg.

A meglévő APP-ot frissítsd, ne telepítsd újra. Ha a jelenlegi APP a `recovery-3.3.0-baseline` repository-csatornához tartozik, azt őrizd meg; a 3.3.1 ugyanott elérhető. Az APP 5.3.4 az 5.3.3 HA-integrációval használható. Ha régebbi integrációról is frissítesz, először az APP-ot frissítsd. Az integráció frissítése után indítsd újra teljesen a Home Assistant Core-t.

A teljes HA-mentésben őrizd meg a titkosított `/data/recall.sqlite3` adatbázist, a hozzá tartozó `/data/recall.key` fájlt, a `/data/key_vault/openai.sqlite3` titkosított kulcstárat és a külön, 0600 jogosultságú `/data/key_vault/openai.key` titkosítókulcsot. A kulcstár és a kulcs együtt állítható vissza; bármelyik hiányánál az APP nem hozhat létre üres helyettesítőt. A teljes APP-mentés birtokosa mindkettőhöz hozzáférhet, ezért a mentés is titkos adatként kezelendő. A 4.1.0 → 4.2.0 normál verziófrissítés adatmegőrzési tesztje sikeres két mesterséges SQLCipher-adatbázison (252/252 tartós sor mindkettőben). Az éles frissítés ellenőrzött APP- és Core-mentést, utána a tényleges emlékek ellenőrzését igényli. A 4.1.0-ról ne válts 3.3.1-re eltávolítással. A korábbi próba történeti referencia, nem az 5.2.0 teljes éles migrációs bizonyítéka. Az Agenda beállításait és tárolóit a Core-mentésben is őrizd meg.

Az integráció külön frissítendő HACS-ból vagy kézzel. Az integráció minden telepítése és frissítése után [kötelező a teljes Home Assistant Core-újraindítás](https://github.com/hollosipeti/nabu-recall/blob/main/README.md#kötelező-teljes-home-assistant-core-újraindítás). A telepítő a memóriaadatokat nem módosítja. Másik APP-ra vagy adatbázisra ne válts pusztán a verziószám miatt.

## További információ
- [Teljes magyar telepítési és használati útmutató](https://github.com/hollosipeti/nabu-recall/blob/main/README.md)
- [Aktuális státusz és korlátok](https://github.com/hollosipeti/nabu-recall/blob/main/docs/STATUS_HU.md)
- [Biztonsági mentés és karbantartás](https://github.com/hollosipeti/nabu-recall/blob/main/docs/SAFE_CLEANUP_HU.md)
- [OpenAI-utasítások helye](https://github.com/hollosipeti/nabu-recall/blob/main/NABU_RECALL_PROMPT.md)
- [Változásnapló](https://github.com/hollosipeti/nabu-recall/blob/main/nabu_recall/CHANGELOG.md)

Az emlékezet a háztartásban közös, nincs hiteles beszélőazonosítás; ne tárolj jelszót, hozzáférési kulcsot, banki vagy érzékeny személyazonosító adatot. Az OpenAI API külön díjazású.

### Diagnosztika és ismétlésvédelem

Az APP naplójában az AI start és AI end sorokat folyamaton belül az id köti össze. A unix_ms az időpont, az elapsed_ms monoton órával mért időtartam. A napló a művelettípust, aktív hívásszámot és eredményt vagy kivételtípust rögzíti. A mérés az APP kliensére terjed ki. A hitelesített Web UI összesítője a háttérfeladat, a memóriazár és az aktív AI-hívások állapotát is elérhetővé teszi a QA-futtatónak.

A memóriakezelés 24 másodperces APP-határideje a kérés beolvasását, a zárvárakozást és a két modellfázist együtt korlátozza. A tervező 16 és az ellenőrző 7 másodperces kerete nem nőtt. Az APP a tranzakció végén is ellenőrzi a határidőt és az észlelt kapcsolatbontást. Elveszett válasznál az állapotot ellenőrizni kell az ismétlés előtt. A véglegesítés és a válasz kézbesítése között még megszakadhat a kapcsolat.

A háttértanuló az időközben megváltozott adatok alapján legfeljebb egyszer tervez újra kötegenként. Második ütközéskor a feldolgozás függőben marad. A karbantartási előnézetet ütközéskor újra kell kérni.

A /bridge/manage kéréshez küldhető egyedi UUIDv4 az operation_id mezőben. A kliens az első küldés előtt rögzítse, és ugyanahhoz a művelethez tartsa meg. Megerősített írás azonos azonosítóval és azonos szöveggel, beszélgetésben újraindítás után sem fut újra. Az APP az előző visszaigazolást adja vissza replayed jelzéssel és üres effects listával. Eltérő kérés ugyanazzal az azonosítóval hibát ad. A korábbi 4.2.1 kliens nem küldött azonosítót, ezért az APP generál egyet, és az azonos szöveget ugyanazon beszélgetésben 60 másodpercig szűri. Ez szándékos ismétlést is kiszűrhet. Bizonytalan kimenetelnél ellenőrizd a tényleges állapotot.

Az APP keresési módja a `recall_search_mode` mezőben választható. A `reference` az alapértelmezett, a `combined` a kombinált keresés. A módosítás az APP újraindítása után lép életbe.

## A törölt tények és az átnézendő tanulás kezelése

A tartós emlék törlése és az eredeti beszélgetés megőrzése külön művelet. A titkosított helyi visszavonási nyom a törléstől vagy a javítástól számított 45 nap után esedékes takarításkor tűnik el. Az APP ezt helyben használja, és a visszavonási tábla régi értékeit nem küldi az OpenAI-nak. Az eredeti napló továbbra is 45 napig kereshető. Kifejezett történeti kérdésre az eredeti beszélgetés részlete OpenAI-feldolgozásra kerülhet.

A **45 napos napló** felületén az átnézendő sorhoz válaszd az **Újrapróbálás** vagy a **Tanulás elvetése** műveletet. Az újrapróbálás visszateszi a sort az APP tanulási sorába. Az elvetés lezárja a sor tanulását. A napló szövegét mindkét művelet megőrzi.
