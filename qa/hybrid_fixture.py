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
