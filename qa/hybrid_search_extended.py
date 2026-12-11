"""Third synthetic retrieval cohort: 30 confusable fact pairs, 240 queries.

Hand-authored fact pairs and paraphrases; no production household data.
These related queries are not statistically independent. No answer-quality claims.
"""
from hybrid_search import Document

GROUPS = [
  [
    "A piros esernyőt a bejárat melletti állványon tartjuk.",
    "A csíkos esernyő Réka autójának csomagtartójában van.",
    "Hol keressem a piros ernyőt?",
    "Ha esik, a vörös esernyőért hová nyúljak?",
    "A piros esernyot merre talalom?",
    "Réka melyik esernyőt hagyta a kocsiban?",
    "Hol van a mintás esernyő?",
    "Melyik ernyő van a csomagtartóban?",
    "Hol van a piros és a csíkos esernyő?",
    "Melyik ernyőért kell az autóhoz menni, és melyikért elég a bejárathoz?"
  ],
  [
    "Az előszobai falióra AA elemmel működik.",
    "A konyhai faliórába egy CR2032 gombelem kell.",
    "Milyen elem kell a bejáratnál lévő órába?",
    "Mivel hajtjuk az előszobai időmérőt?",
    "Az eloszobai falioraba milyen elem valo?",
    "Milyen telepet vegyek a konyhai órába?",
    "Melyik gombelem való a főzésnél látható faliórába?",
    "A konyhai ora elemfajtaja mi?",
    "Milyen elemekkel mennek a két helyiség faliórái?",
    "AA vagy gombelem kell a két különböző óránkhoz?"
  ],
  [
    "Bence zabtejjel szereti a kakaót.",
    "Réka a kakaót laktózmentes tehéntejjel issza.",
    "Bencének milyen tejjel készítsem a kakaót?",
    "Milyen növényi italt adjak Bence kakaójához?",
    "Bence kakaojaba milyen tej keruljon?",
    "Réka milyen tejtermékkel issza a kakaót?",
    "Hogyan készítsek Rékának kakaót?",
    "Rekanak milyen tejbol legyen a kakaoja?",
    "Hogyan készítsem el külön Bence és Réka kakaóját?",
    "Melyikük kéri növényi tejjel, és melyikük tejcukor nélkül?"
  ],
  [
    "A terasz rolóját erős szélben fel kell húzni.",
    "A nappali sötétítőjét a délutáni napsütésben leengedjük.",
    "Mit szoktunk tenni a terasz árnyékolójával, ha nagyon fúj?",
    "Viharos szélben hogy legyen a kültéri roló?",
    "Eros szelben mit csinaljunk a terasz rolojaval?",
    "Mikor szoktuk leengedni a nappali árnyékolóját?",
    "Mit csinálunk a nappali sötétítővel napos délutánokon?",
    "Napos delutanokon hogyan legyen a nappali sotetitoje?",
    "Mikor húzzuk fel a terasz rolóját és mikor engedjük le a nappaliét?",
    "Mi az eltérő szabály a kültéri és a nappali árnyékolóra?"
  ],
  [
    "A fagyasztó alsó fiókjában van a házi szilva.",
    "A fagyasztó felső fiókjában van a mirelit borsó.",
    "Hol találom az elrakott szilvát?",
    "Honnan vegyem ki a fagyos házi gyümölcsöt?",
    "A szilva a melyik fiokban van?",
    "Merre van a fagyasztott borsó?",
    "Melyik rekeszben keressek mirelit hüvelyest?",
    "A mirelit borso melyik fiokban van?",
    "Melyik fagyasztófiókban van a szilva és a borsó?",
    "A gyümölcsöt alul vagy felül keressem, és a borsót hol?"
  ],
  [
    "Az első emeleti ablakmosó robot töltője a takarítószekrényben van.",
    "A földszinti robotporszívó dokkolója a kanapé mellett van.",
    "Hol van az emeleti ablakpucoló robot tápegysége?",
    "Hová tettük az üvegtisztító gép töltőjét?",
    "Ablakmoso robot toltojet hol keressem?",
    "Hová megy vissza a földszinti robotporszívó tölteni?",
    "Hol található a lent takarító robot bázisa?",
    "A lenti robotporszivo dokkoloja hol van?",
    "Hol vannak a két takarítórobot töltőhelyei?",
    "Az ablakmosó töltőjét és a porszívó dokkolóját hol találom?"
  ],
  [
    "A barna utazóbőrönd számzárát javításra kell vinni.",
    "A szürke kézipoggyász egyik kereke már ki lett cserélve.",
    "Mi a teendő a barna bőrönd zárjával?",
    "Melyik javítás vár a barna utazótáskára?",
    "A barna borond zaraval mi a helyzet?",
    "Mi történt a szürke kabinbőrönd kerekével?",
    "Megjavítottuk már a szürke kézipoggyász futóművét?",
    "A szurke kezipoggyasz kereket kicsereltek?",
    "Mi van még hátra a barna bőröndnél és mi készült el a szürkén?",
    "A két utazótáskánál milyen javításokat említettünk?"
  ],
  [
    "A kerti nyugágy párnáit az eső előtt a tárolóba visszük.",
    "A beltéri kanapé díszpárnáit a mosógépben kímélő programon mossuk.",
    "Mi legyen a nyugágyak párnáival csapadék előtt?",
    "Hová menekítsük a kültéri ülőpárnákat, ha esni fog?",
    "Eso elott hova kerulnek a nyugagy parnai?",
    "Hogyan szoktuk kimosni a kanapé díszpárnáit?",
    "Melyik mosóprogram jó a beltéri párnákhoz?",
    "A kanape diszparnait milyen programon mossuk?",
    "Mi a szabály a kerti és a kanapén lévő párnákra?",
    "Hová vigyük a nyugágypárnákat, és hogyan mossuk a díszpárnákat?"
  ],
  [
    "A zongorahangolót márciusban szeretnénk hívni.",
    "A hegedű vonóját januárban tervezzük újraszőröztetni.",
    "Mikor terveztük a zongora hangolását?",
    "Melyik hónapban keressünk hangolószakembert?",
    "Mikor hivjuk a zongorahangolot?",
    "Mikor akarjuk felújíttatni a hegedűvonót?",
    "Melyik hónapra terveztük a vonó szőrözését?",
    "A hegedu vonojat mikorra terveztuk ujraszoroztetni?",
    "Mi a zongora és a hegedű karbantartási terve?",
    "Melyik hónapban kerülne sor a két hangszerhez kapcsolódó munkára?"
  ],
  [
    "A mosógép tisztítóprogramját havonta futtatjuk.",
    "A szárítógép szöszszűrőjét minden használat után tisztítjuk.",
    "Milyen időközönként indítsuk a mosógép öntisztítását?",
    "Milyen sűrűn mossuk át a mosógép dobját tisztítóprogrammal?",
    "A mosogep tisztitoprogramja milyen gyakori?",
    "Mikor kell kiszedni a szöszt a szárítóból?",
    "Milyen gyakran takarítjuk a szárítógép szűrőjét?",
    "Szaritogep szoszszurojet mikor tisztitjuk?",
    "Mi a két mosókonyhai gép tisztítási gyakorisága?",
    "Havonta vagy minden használat után kell tisztítani a két különböző gépet?"
  ],
  [
    "A kempingfőzőhöz csavaros gázpalackot használunk.",
    "A kerti grillsütőhöz nagy PB-palack tartozik.",
    "Milyen palack való a kempingrezsóhoz?",
    "Mivel működtetjük a hordozható főzőt?",
    "A kempingfozohoz milyen gazpalack kell?",
    "Milyen gázforrása van az udvari grillsütőnek?",
    "Melyik palackot használjuk a kerti grillezéshez?",
    "A kerti grill milyen palackrol mukodik?",
    "Milyen gázpalack tartozik a főzőhöz és a grillhez?",
    "Melyik eszközhöz a csavaros, melyikhez a nagy palack való?"
  ],
  [
    "A zöld irattartóban vannak a lakás garancialevelei.",
    "A fehér iratrendezőben vannak a háztartási gépek kézikönyvei.",
    "Hol vannak a lakáshoz kapcsolódó jótállási papírok?",
    "Melyik dossziéban keressek lakásgaranciát?",
    "A lakas garancialevelei milyen irattartoban vannak?",
    "Hova raktuk a gépek használati utasításait?",
    "Milyen színű mappában vannak a háztartási gépek leírásai?",
    "Haztartasi gepek kezikonyvei hol vannak?",
    "Melyik iratrendezőben van a garancia és melyikben a használati útmutató?",
    "A lakás papírjait és a gépleírásokat hol keressük?"
  ],
  [
    "Az akkus csavarozó tartalék akkumulátora a műhely felső polcán van.",
    "A fényképezőgép tartalék akkumulátora a fotóstáska kis zsebében van.",
    "Hol a csavarhúzó gép pótakksija?",
    "Melyik polcon keressem a csavarozó második telepét?",
    "A csavarozo tartalek akkuja hol van?",
    "Hol tartjuk a fényképezőgép plusz akkuját?",
    "Melyik zsebben van a kamera póttelepe?",
    "A fenykepezogep akkujat melyik zsebben keressem?",
    "Hol van a két eszköz tartalék akkumulátora?",
    "A fotóstáskában vagy a műhelyben keressem a két különféle akksit?"
  ],
  [
    "A vendégfürdőben levendulás kézmosót használunk.",
    "Az emeleti fürdőben illatmentes folyékony szappant használunk.",
    "Milyen illatú a vendégmosdó kézmosója?",
    "Mivel töltsük újra a vendégek fürdőjében a szappanadagolót?",
    "A vendegfurdoben milyen kezmoso van?",
    "Milyen szappan kell a felső fürdőszobába?",
    "Illatos vagy semleges legyen az emeleti folyékony szappan?",
    "Az emeleti furdoben milyen illatu a szappan?",
    "Milyen kézmosót vegyünk a vendégfürdőbe és az emeletre?",
    "Melyik fürdőben használunk levendulásat, és melyikben illatmenteset?"
  ],
  [
    "Az autó szélvédőmosójába télen mínusz húsz fokig fagyálló folyadékot töltünk.",
    "A motorkerékpár láncát száraz időben 500 kilométerenként kenjük.",
    "Milyen hidegtűrésű legyen a téli ablakmosó?",
    "Milyen fagyállóságú szélvédőmosót veszünk az autóba?",
    "Teli ablakmoso hany fokig jo?",
    "Milyen távonként kenjük a motor hajtóláncát száraz időben?",
    "Mennyi kilométer után esedékes a motor lánckenése?",
    "A motor lancat hany kilometerenkent kenjuk?",
    "Milyen téli ablakmosót használunk, és milyen gyakran kenjük a motor láncát?",
    "Mi az autó ablakmosójának és a motor láncának karbantartási szabálya?"
  ],
  [
    "A fehér kenyérpirítót kettes fokozaton használjuk.",
    "A szendvicssütőt öt percig előmelegítjük.",
    "Mennyire állítsam a fehér pirítót?",
    "Hányason szeretjük a kenyérpirítót?",
    "Feher kenyerpirito hanyas fokozaton megy?",
    "Mennyi időt várjunk a melegszendvics-sütő felmelegedésére?",
    "Meddig kell előmelegíteni a szendvicssütőt?",
    "A szendvicssutot hany percig melegitjuk?",
    "Hányason legyen a pirító, és mennyi ideig melegedjen a szendvicssütő?",
    "Mi a két reggeli konyhai készülék megszokott beállítása?"
  ],
  [
    "A varrógéphez a vékony anyaghoz 70-es tűt használunk.",
    "A vastag farmeranyaghoz 100-as varrógéptűt használunk.",
    "Mekkora varrótű jó a könnyű szövethez?",
    "Melyik tűt rakjuk a gépbe finom anyaghoz?",
    "Vekony anyaghoz hanyas varrogeptu kell?",
    "Mekkora tűvel varrjuk a vastag farmert?",
    "Melyik méretű tűt használjuk farmerhez?",
    "Vastag farmerhez hanyas tu valo?",
    "Milyen varrógéptű kell a vékony és a vastag anyaghoz?",
    "A 70-es és a 100-as tűt melyik szövethez használjuk?"
  ],
  [
    "A kék fejhallgató a stúdió keverőpultjánál van.",
    "A fekete vezeték nélküli fülhallgató a futóöv zsebében van.",
    "Hol találom a stúdió kék fülesét?",
    "Merre keressek a keverő mellett kék fejhallgatót?",
    "A kek fejhallgato a studioban hol van?",
    "Hová tettük a futáshoz használt fekete fülest?",
    "Melyik zsebben van a vezeték nélküli fekete füles?",
    "A fekete vezetek nelkuli fulhallgato hol van?",
    "Hol van a stúdiós fejhallgató és a futós füles?",
    "Melyik hangkeltő eszköz van a keverőnél, és melyik a futóövben?"
  ],
  [
    "A mélyhűtött pizzát 220 fokon sütjük.",
    "A házi kenyeret 190 fokon sütjük.",
    "Mekkora hőre állítsam a sütőt a fagyasztott pizzához?",
    "Hány fokon szoktuk elkészíteni a mirelit pizzát?",
    "Melyhutott pizza hany fokon sul?",
    "Milyen hőmérsékletet használunk a házi kenyérhez?",
    "Hány fokos legyen a sütő kenyérsütéskor?",
    "Hazi kenyeret hany fokon sutjuk?",
    "Milyen sütési hőmérséklet kell a pizzának és a kenyérnek?",
    "A 190 és 220 fokot melyik ételhez használjuk?"
  ],
  [
    "A rózsákat tavasszal metsszük meg.",
    "A levendulát virágzás után vágjuk vissza.",
    "Mikor szoktuk visszametszeni a rózsabokrokat?",
    "Melyik évszakban esedékes a rózsa metszése?",
    "Rozsakat melyik evszakban metsszuk?",
    "Mikor kell megkurtítani a levendulát?",
    "A levendula virágzása előtt vagy után vágjuk vissza?",
    "A levendulat mikor vagjuk vissza?",
    "Mikor metsszük a rózsát és mikor a levendulát?",
    "Mi a két kerti növény eltérő visszavágási időpontja?"
  ],
  [
    "A családi képekről vasárnaponként készítünk biztonsági mentést.",
    "A munkaanyagokat minden munkanap végén mentjük.",
    "Milyen időközönként mentjük el a családi fotókat?",
    "Melyik napon készül a képarchívum másolata?",
    "Csaladi fotokrol mikor keszul biztonsagi mentes?",
    "Mikor készítünk másolatot a munkafájlokról?",
    "Milyen gyakran fut a munkához tartozó mentés?",
    "A munkaanyagokat mikor mentjuk?",
    "Mikor mentjük a családi fotókat és mikor a munkafájlokat?",
    "Mi az otthoni fényképek és a munkaanyagok külön mentési ütemezése?"
  ],
  [
    "A kerti tó lámpája este tízkor kapcsoljon ki.",
    "Az előszobai éjszakai fény éjfélkor kapcsoljon ki.",
    "Mikor aludjon ki a tó díszvilágítása?",
    "Hánykorra állítottuk a kerti tó fényének kikapcsolását?",
    "A kerti to lampaja mikor kapcsoljon ki?",
    "Hány órakor kapcsoljon le a bejárat éjszakai világítása?",
    "Mikor legyen sötét az előszobai éjjeli fény után?",
    "Eloszobai ejszakai feny hanykor kapcsoljon ki?",
    "Mikor kapcsoljon ki a tó lámpája és az előszobai éjszakai fény?",
    "Mi a két világítás tervezett kikapcsolási időpontja?"
  ],
  [
    "Nóra a pénteki jógaórára lila matracot visz.",
    "Ákos a vasárnapi tornához a szürke matracot használja.",
    "Melyik jógaszőnyeggel megy Nóra pénteken?",
    "Milyen színű matracot vigyen Nóra a jógára?",
    "Nora milyen matracot visz penteken?",
    "Melyik tornaszőnyeg az, amit Ákos hétvégén használ?",
    "Milyen színű a vasárnapi edzéshez való Ákos-matrac?",
    "Akos milyen matracot hasznal vasarnap?",
    "Melyik matracot viszi Nóra és melyiket használja Ákos?",
    "A két ember sportolásához melyik színű szőnyeg tartozik?"
  ],
  [
    "A szobanövények tápoldatát a mosókonyha felső szekrényében tartjuk.",
    "A pázsit műtrágyája a kerti kamra zárt dobozában van.",
    "Hol van a beltéri virágok folyékony tápja?",
    "Honnan vegyem elő a szobanövényekhez való tápoldatot?",
    "Szobanovenyek tapoldata melyik szekrenyben van?",
    "Hol van a gyephez való műtrágya?",
    "Melyik tárolóban keressek pázsittrágyát?",
    "Pazsit mutragyaja hol van?",
    "Hol tartjuk a szobai növények tápját és a gyep műtrágyáját?",
    "Melyik növényápoló anyag van a mosókonyhában, és melyik a kerti kamrában?"
  ],
  [
    "A bal oldali hangfal kábele három méter hosszú.",
    "A jobb oldali hangfal kábele öt méter hosszú.",
    "Milyen hosszú vezetéket raktunk a bal hangdobozhoz?",
    "Hány méteres a bal csatorna hangfalkábele?",
    "Bal hangfal kabele hany meter?",
    "Mennyi a jobb hangszóró vezetékének hossza?",
    "Hány méternyi kábel megy a jobb oldali hangdobozhoz?",
    "Jobb oldali hangfal kabele hany meter?",
    "Milyen hosszú a bal és a jobb hangfalvezetéke?",
    "Melyik hangszóróhoz három, melyikhez öt méteres kábel tartozik?"
  ],
  [
    "A bejárati szőnyeg gépben 30 fokon mosható.",
    "A gyapjúszőnyeghez kizárólag kézi tisztítást használunk.",
    "Hány fokon moshatom a lábtörlőt?",
    "Milyen hőfokon tegyem gépbe a bejárat szőnyegét?",
    "Bejarati szonyeg hany fokon moshato?",
    "Hogyan takarítsuk a gyapjúból készült szőnyeget?",
    "Géppel vagy kézzel tisztítjuk a gyapjúszőnyeget?",
    "Gyapjuszonyeg tisztitasa milyen modszerrel tortenik?",
    "Hogyan mossuk a bejárati és a gyapjúszőnyeget?",
    "Melyik szőnyeget szabad gépbe tenni, és melyiket tisztítjuk kézzel?"
  ],
  [
    "A teraszon lévő hőmérőt árnyékos északi falra szereljük.",
    "A pincében lévő páratartalom-érzékelőt a középső polc mellé helyezzük.",
    "Hová terveztük felszerelni a kültéri hőmérőt?",
    "Melyik égtáj felőli falra kerüljön a terasz hőérzékelője?",
    "A teraszon a homerot melyik falra szereljuk?",
    "Hová rakjuk a pince páramérő szenzorát?",
    "Melyik polc közelében lesz a nedvességérzékelő a pincében?",
    "Pince paratartalom erzekeloje hova kerul?",
    "Hová terveztük a hőmérőt és a páraszenzort?",
    "Melyik mérő kerül az északi falra, és melyik a középső polc mellé?"
  ],
  [
    "A kék fémdobozban vannak a pótlólagos biztosítékok.",
    "A sárga műanyag dobozban vannak a tartalék relék.",
    "Melyik dobozban keressek cserebiztosítékot?",
    "Hol tartjuk a villamos olvadóbiztosítékok tartalékát?",
    "A tartalek biztositekok milyen dobozban vannak?",
    "Hol vannak a plusz kapcsolórelék?",
    "Milyen színű tárolóba tettük a tartalék reléket?",
    "A tartalek relek hol vannak?",
    "Melyik dobozban van a biztosíték és melyikben a relé?",
    "A kék fém- és a sárga műanyag dobozban milyen alkatrész van?"
  ],
  [
    "A szürke kerámia bögrét csak kézzel mossuk.",
    "A zöld üvegpohár betehető a mosogatógépbe.",
    "Hogyan tisztítsam a szürke csészét?",
    "Betehetem a mosogatógépbe a szürke kerámia bögrét?",
    "A szurke keramia bogret hogyan mossuk?",
    "Géppel mosható a zöld üvegpohár?",
    "A zöld poharat kézzel kell mosni vagy mehet a gépbe?",
    "A zold uvegpohar mosogatogepbe teheto?",
    "Hogyan mosogassuk a szürke bögrét és a zöld poharat?",
    "Melyik edényt kell kézzel mosni, és melyik mehet gépbe?"
  ],
  [
    "A padlásra vezető létra melletti lámpát mozgásra kapcsoljuk.",
    "A garázs munkaasztalának lámpáját kézi kapcsolóval vezéreljük.",
    "Mi indítsa a padláslétránál a világítást?",
    "Hogyan szoktuk felkapcsolni a létra melletti fényt?",
    "Padlas letraja melletti lampa hogyan kapcsol be?",
    "Hogyan kapcsoljuk a garázs szerelőasztalának fényét?",
    "Automata vagy kézi vezérlésű a garázs munkaasztali lámpája?",
    "Garazs munkaasztalanak lampaja milyen kapcsoloval megy?",
    "Milyen vezérlésű a padláslétra és a garázs munkaasztalának világítása?",
    "Melyik lámpa mozgásvezérelt, és melyiket kapcsoljuk kézzel?"
  ]
]

DOCUMENTS = []
CASES = []
for i, group in enumerate(GROUPS):
    a, b = 2001 + 2*i, 2002 + 2*i
    DOCUMENTS.extend((Document("memory", a, group[0]),
                      Document("memory", b, group[1])))
    for j, query in enumerate(group[2:]):
        if j in (2, 5):
            category = "stt"
        elif j >= 6:
            category = "mixed"
        else:
            category = "paraphrase"
        expected = [a] if j < 3 else [b] if j < 6 else [a, b]
        CASES.append((category, query, expected, []))

# No stored evidence exists for these requests. Retrieval will rank distractors;
# these probes are diagnostics, NOT successful or failed final-answer cases.
NEGATIVE_QUERIES = (
    "Hol van a bérelt csónak kulcsa?",
    "Mi a kedvenc gyümölcse Emmának?",
    "Mikorra beszéltük meg a fogorvosi időpontot?",
    "Melyik szekrényben tartjuk a síbakancsokat?",
    "Hány fokos most a garázsban a levegő?",
    "Kapcsold fel a dolgozószobában a plafonlámpát!",
    "Milyen színű a Jánosnak vásárolt kalap?",
    "Hol van a törölt telefon töltője?",
    "Milyen zenét szeret a szomszédunk?",
    "Mikor indul a következő vonatom?",
    "Akkor azt inkább tedd a másik helyre.",
    "Milyen típusú a csillagászati távcsövünk?",
)
