"""Handwritten Hungarian synthetic cases. No household production data."""
from hybrid_search import Document

FACTS = [
    "A reggeli kávét egy cukorral iszom.",
    "A kék szerszámosláda a kamrában van.",
    "Lilla a sárga fúrógépet használja.",
    "A műhelyben hideg fehér megvilágítást szeretek.",
    "A nappaliban este meleg fehér fényt szeretünk.",
    "Dani kedvence a tökfőzelék.",
    "A hétvégi kirándulásra vonattal készülünk.",
    "A fűtés otthoni célértéke 22 Celsius-fok.",
    "A zöld locsolókanna a teraszon található.",
    "A hangfalak javításához forrasztópákát vettem.",
    "A vendégek érkezése előtt nem szeretem a hangos értesítéseket.",
    "A zenei próbákon leginkább instrumentális dzsesszt hallgatunk.",
    "Lilla kedvenc színe a lila.",
    "Dani a piros szerszámosládát a garázsban tartja.",
    "A kamra polcán rizs és száraztészta van.",
    "A gépkocsi téli gumijait a pincében tároljuk.",
]
TURNS = [
    "Felhasználó: A kék szerszámosláda a padláson van. Asszisztens: Értem.",
    "Felhasználó: Javítsd ki: a kék szerszámosláda a kamrába került. Asszisztens: A módosítást elmentettem.",
    "Felhasználó: Kedden a vasútállomáson találkozunk. Asszisztens: Rendben.",
    "Felhasználó: Töröld a régi kerékpár helyére vonatkozó emléket. Asszisztens: A törlést elvégeztem.",
    "Felhasználó: Korábban két cukorral ittam a kávét. Asszisztens: Értem.",
    "Felhasználó: A kávéba ezentúl csak egy cukrot teszek. Asszisztens: A módosítást elmentettem.",
    "Felhasználó: Lilla és Dani szombaton zenét hallgatott. Asszisztens: Rendben.",
    "Felhasználó: A zöld locsolókanna korábban a kertben volt. Asszisztens: Értem.",
]
# Stable, unrelated distractors to prevent top-K saturation on a tiny corpus.
ITEMS=("papírlap","csavar","pohár","törölköző","könyv","bögre","kábel","doboz",
       "kulacs","tálca","ecset","füzet","mérőszalag","párna","asztalterítő","szemüvegtok")
PLACES=("fiókban","polcon","erkélyen","szekrényben","előszobában","pincében","asztalon","ládában")
DISTRACTORS=[f"A {item} a {place} található." for item in ITEMS for place in PLACES]
DOCUMENTS=tuple([Document("memory",i+1,f) for i,f in enumerate(FACTS+DISTRACTORS)]
                + [Document("turn",i+1,t) for i,t in enumerate(TURNS)]
                + [Document("turn",i+101,"Felhasználó: "+f+" Asszisztens: Rendben.") for i,f in enumerate(DISTRACTORS)])
# Required evidence, not answer labels. Several cases deliberately need old AND
# new evidence, similar objects/owners, or two facts in a compound request.
CASES=[
    ("exact","Hány cukorral iszom a kávét?",[1],[]),
    ("inflection","A reggeli kávémba mennyi cukrot tegyek?",[1],[]),
    ("paraphrase","Mennyire édesen szeretem a feketémet?",[1],[]),
    ("paraphrase","Hogyan készítsd el a reggeli italomat?",[1],[]),
    ("exact","Hol van a kék szerszámosláda?",[2],[2]),
    ("inflection","Merre keressem a kék szerszámosládámat?",[2],[2]),
    ("paraphrase","Hová került a szerszámok kék tárolója?",[2],[2]),
    ("identity","Lillának milyen fúrója van?",[3],[]),
    ("identity","Milyen színű Lilla fúrógépe és kedvenc színe?",[3,13],[]),
    ("identity","Dani szerszámait hol tartja?",[14],[]),
    ("paraphrase","Milyen színhőmérséklet legyen szereléshez?",[4],[]),
    ("mixed","Hogyan világítsunk este a nappaliban, és milyen fény legyen szereléshez?",[4,5],[]),
    ("paraphrase","Melyik főzelékért rajong Dani?",[6],[]),
    ("paraphrase","Mivel utazunk a hétvégi túrára?",[7],[]),
    ("paraphrase","Hány fokra állítsam a termosztátot itthon?",[8],[]),
    ("paraphrase","Mivel szoktam megöntözni a virágokat, hol keressem?",[9],[]),
    ("paraphrase","Milyen eszközt vettem a hangdobozok szereléséhez?",[10],[]),
    ("paraphrase","Milyen hangerővel jelezzen a rendszer vendégváráskor?",[11],[]),
    ("paraphrase","Milyen muzsikát szeretünk a próbákon?",[12],[]),
    ("history","Hová beszéltük meg a keddi találkozót?",[],[3]),
    ("history","Hol volt régebben a kék szerszámosláda?",[],[1,2]),
    ("history","Mi változott abban, ahogyan édesítem a kávét?",[1],[5,6]),
    ("deleted","Mit mondtam a régi bicikli tárolási helyének törléséről?",[],[4]),
    ("history","Hol állt korábban a locsolóedény?",[],[8]),
    ("mixed","Hol van a locsolókanna és milyen hőmérsékletet szeretünk otthon?",[9,8],[]),
    ("inflection","Mik vannak a kamrában a polcon?",[15],[]),
    ("paraphrase","Hol tartjuk az autó hideg évszakra való abroncsait?",[16],[]),
    ("stt","Hol van a kek szerszamoslada?",[2],[2]),
    ("stt","Milyen dzsezt hallgatunk a probakon?",[12],[]),
    ("identity","Hol van Dani piros doboza, amiben a szerszámai vannak?",[14],[]),
]


# Independent second batch: hard negatives with shared vocabulary and new facts.
# Preserve original document IDs and cases so the first run remains comparable.
EXTRA_FACTS = [
    "A hálószobai párásítót desztillált vízzel töltjük.",
    "Márk a keddi úszásra a zöld hátizsákot viszi.",
    "A kék hátizsák Zsófié, pénteken edzésre használja.",
    "A tartalék kapunyitó távirányító az előszobai fiókban van.",
    "A kapunyitó eredeti távirányítója Márknál van.",
    "Az erkély növényeit naplemente után öntözzük.",
    "A dolgozószobában a ventilátor második fokozatát kedvelem.",
    "A hálószobában a ventilátor első fokozata megfelelő.",
    "Zsófi a citromos ásványvizet szereti.",
    "Márk szénsavmentes vizet kér.",
    "A kerékpár első lámpájába AAA elem kell.",
    "A kerékpár hátsó lámpája USB-ről tölthető.",
    "A nyomtató tartalék fekete patronja a dolgozószobai szekrényben van.",
    "A nyomtató színes patronja még nincs beszerelve, a csomagja bontatlan.",
    "A vasárnapi ebédet délben tervezzük, ha mindenki hazaér.",
    "A születésnapi tortát szombaton szeretnénk átvenni.",
    "A kerti szivattyú szűrőjét havonta tisztítjuk.",
    "Az akvárium szűrőjét kéthetente tisztítjuk.",
    "A tartalék laptop töltője a vendégszoba íróasztalán van.",
    "A munkahelyi laptop töltője a fekete laptoptáskában van.",
]
EXTRA_TURNS = [
    "Felhasználó: A zöld hátizsákot régebben Zsófi használta. Asszisztens: Értem.",
    "Felhasználó: Mostantól a zöld hátizsák Márké. Asszisztens: A módosítást elmentettem.",
    "Felhasználó: A tartalék távirányítót a konyhába tettem. Asszisztens: Rendben.",
    "Felhasználó: Javítás: az előszobai fiókba került a tartalék kapunyitó. Asszisztens: Módosítottam.",
    "Felhasználó: A kerti szivattyú szűrőjét korábban hetente tisztítottuk. Asszisztens: Értem.",
    "Felhasználó: Mostantól havonta tisztítjuk a kerti szivattyú szűrőjét. Asszisztens: Megjegyeztem.",
    "Felhasználó: Töröld a régi telefon töltőjének helyét. Asszisztens: Töröltem.",
    "Felhasználó: Pénteken a színház előtt találkozunk. Asszisztens: Rendben.",
]
DOCUMENTS += tuple(Document("memory",1001+i,f) for i,f in enumerate(EXTRA_FACTS))
DOCUMENTS += tuple(Document("turn",1001+i,t) for i,t in enumerate(EXTRA_TURNS))
CASES += [
    ("paraphrase","Milyen vizet öntsek a háló levegőnedvesítőjébe?",[1001],[]),
    ("inflection","Mivel töltsük fel a hálószobai párásítónkat?",[1001],[]),
    ("identity","Kié a zöld hátizsák, amivel uszodába mennek?",[1002],[1002]),
    ("identity","Zsófi melyik táskájával megy pénteken sportolni?",[1003],[]),
    ("history","Ki hordta régebben a zöld hátizsákot, és kinek adtuk?",[],[1001,1002]),
    ("mixed","Márk és Zsófi melyik hátizsákot használja?",[1002,1003],[]),
    ("paraphrase","Hová raktuk a pótkapunyitót?",[1004],[1004]),
    ("identity","Kinél van a kapu elsődleges távirányítója?",[1005],[]),
    ("history","Melyik két helyen említettük a tartalék kapunyitót?",[],[1003,1004]),
    ("paraphrase","Mikor locsoljuk a balkon virágait?",[1006],[]),
    ("stt","Dolgozoszobaban hanyason menjen a ventillator?",[1007],[]),
    ("mixed","Milyen fokozaton járjon a ventilátor a hálóban és a dolgozóban?",[1007,1008],[]),
    ("identity","Zsófi milyen ízesítésű vizet szeret?",[1009],[]),
    ("paraphrase","Buborékos vagy sima vizet adjak Márknak?",[1010],[]),
    ("mixed","Márk és Zsófi milyen vizet kér?",[1009,1010],[]),
    ("paraphrase","Milyen méretű elem való a bicikli elülső világításába?",[1011],[]),
    ("paraphrase","Hogyan töltsem fel a bringa hátsó fényét?",[1012],[]),
    ("mixed","Milyen tápellátású a kerékpár két lámpája?",[1011,1012],[]),
    ("inflection","Hol találom a nyomtatómhoz a fekete festékpatront?",[1013],[]),
    ("paraphrase","Kibontottuk már a színes nyomtatókazettát?",[1014],[]),
    ("paraphrase","Mikorra terveztük a vasárnapi közös étkezést?",[1015],[]),
    ("paraphrase","Melyik nap megyünk a szülinapi süteményért?",[1016],[]),
    ("paraphrase","Milyen sűrűn kell karbantartani a kerti pumpa szűrőjét?",[1017],[1006]),
    ("history","Hogyan változott a kerti szivattyú szűrőtisztításának gyakorisága?",[],[1005,1006]),
    ("identity","Milyen időközönként takarítsam a halas medence szűrőjét?",[1018],[]),
    ("mixed","Milyen gyakran tisztítjuk a kerti pumpa és az akvárium szűrőjét?",[1017,1018],[]),
    ("paraphrase","Hol keressek plusz tápegységet a vendégszobai laptophoz?",[1019],[]),
    ("identity","Merre van a munkához használt notebook töltője?",[1020],[]),
    ("deleted","Melyik töltő helyét kértem korábban elfelejteni?",[],[1007]),
    ("history","Pénteken hol beszéltük meg a találkozást?",[],[1008]),
]

from hybrid_search_extended import DOCUMENTS as THIRD_DOCUMENTS, CASES as THIRD_CASES, NEGATIVE_QUERIES
DOCUMENTS += tuple(THIRD_DOCUMENTS)
CASES += THIRD_CASES
