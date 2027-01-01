"""Interactive sign data: regional tips, titles and popup UI styles.

Five regions, fifteen beginner tips each (75 unique tips).  The popup palette
mirrors the regional sign meshes in ``game.render3d.meshy_signs`` so the panel
wears the same wood, stone and inlay colours as the board it belongs to.
"""

from __future__ import annotations

REGION_ORDER: tuple[str, ...] = ("sewers", "prison", "caves", "city", "halls")

#: Regions of the popup and their display titles (Hungarian).
REGION_TITLES: dict[str, str] = {
    "sewers": "Csatornarendszer",
    "prison": "Börtön Katakombák",
    "caves": "Barlangok és Bányák",
    "city": "Törp Metropolisz",
    "halls": "Démoni Csarnokok",
}

TIP_COUNT = 15

#: Fifteen tips per region, selected in order on repeated visits.
SIGN_TIPS: dict[str, tuple[str, ...]] = {
    "sewers": (
        "A trutyifolt nem lassít, viszont elrejti a hőst a távoli szörnyek szeme elől.",
        "A csatorna vize lemossa a maró nyálkát, ezért a nyálkás ellenfelek ellen hasznos a víz.",
        "A csatorna-patkány gyors és kicsi; rajban támad, ezért ne hagyd, hogy körülvegyenek.",
        "Az óriás rák páncélja elnyeli a kisebb ütéseket; nagyobb sebzésű fegyverrel támadj rá.",
        "A csatorna-kígyó mérgez, ezért tarts magadnál ellenmérget.",
        "A csapdák csak működésbe lépéskor lepleződnek le; a gyanús padlócsempét kerüld el.",
        "A szűk folyosón egy csapda könnyen sarokba szorít; tágas helyen könnyebb kikerülni.",
        "A vízben csak a vérszomjas pirája érzi otthon magát; a partról támadj rá.",
        "A legyek raja gyors, de törékeny: néhány jó csapás elég ellene.",
        "Az aranykulcs egy lezárt ládát nyit; a kulcs ugyanazon a szinten, máshol lapul.",
        "Ha gyógyító kutat találsz, használd ki: teljesen meggyógyít, és elmulasztja a bajokat.",
        "Az éhség 5-5-5 perc alatt romlik; egyél időben, mielőtt éhező állapotba kerülsz.",
        "Az ismeretlen italt előbb biztonságos helyen próbáld ki, mert nem tudod, mi történik tőle.",
        "A ládára vagy a csontkupacra kattintva a hős odasétál, és magától kinyitja.",
        "Az 5. szint lejáratát Goo őrzi; a víz lemossa a maró nyálkáját, ezért harcolj víz közelében.",
    ),
    "prison": (
        "A csontvázak és a ghoulok élőhalottak: a méreg és a vérzés nem hat rájuk.",
        "A ghoul egyszer felkel a teteméből; a Ctrl gombbal megsemmisítheted a tetemet, mielőtt visszatér.",
        "A nekromanta csontvázat idéz és gyógyítja; előbb a nekromantát vedd célba.",
        "A nekromanta idézése előtt fénylő csontszikrák jelzik a helyet; onnan lépj el.",
        "Az őrült bandita keményen üt; pajzzsal és páncéllal tovább bírod.",
        "A robbanó csapda nagyot sebez, és égési sebet hagy; készülj gyógymódra.",
        "A mérgező dárda csapda mérgez; az ellenméreg gyorsan enyhíti a tüneteket.",
        "A riasztócsapda összehívja a szörnyeket; ha megszólal, készülj azonnali harcra.",
        "A csapóajtó a szint másik felére repít; a térképen keresd, hol tűntél fel.",
        "A 6. szinten boltos árul; nála aranyért felszerelést és élelmet vehetsz.",
        "Az idezőcsapda ellenséget hoz létre a közeledben; a vésett kört kerüld el.",
        "A DM-100 régi gépezet, vastag páncéllal; erős fegyver vagy varázslat kell ellene.",
        "A hűtő csapda lassít; lassulva ne állj oda közelharcra.",
        "A megragadó csapda a földhöz rögzít; utána azonnal szabadulj ki, mielőtt körbeérnek.",
        "A csontvázak lassúak, de kitartóak; hátrálással nyerj időt a gyógyulásra.",
    ),
    "caves": (
        "A barlangi denevér gyors, de törékeny; egy-két találat elég neki.",
        "A gnoll vadállat erős ütéseket mér; pajzzsal csökkentsd a sebzést.",
        "A páncélos gnoll vadállat vastag páncélja elnyeli a kisebb sebzést; nagyobb erővel törj át rajta.",
        "A gnoll sámán távolról lő; keress fedezetet, vagy rohanj rá gyorsan.",
        "A barlangi szövő mérgez; ellenmérget vigyél magaddal.",
        "A kőomlás csapda kábulást okoz és sebez; a repedt mennyezet alatt ne állj meg.",
        "A gejzír csapda vízoszlopot lövell fel; a víz közelében lépj óvatosan.",
        "Az akna csapda a padló beszakadásával sebez; kerüld a gyanús, sötét foltokat.",
        "A jégcsapda a padlóhoz fagyaszt; utána nem tudsz mozogni, amíg fel nem olvadsz.",
        "A barlangokban a sűrű gombacsoport elrejt: a nyolc vagy több gombát tartó folton a szörnyek nehezebben vesznek észre.",
        "A kristálypók mérgez, a szövő pedig gyors; tarts távolságot tőlük, ha tudsz.",
        "A DM-200 és a DM-201 nehéz páncélzatú gépek; erős fegyverrel és varázslattal törj át a páncéljukon.",
        "A viharcsapda villámokkal sújt, és kábulást okoz; a gyűrűjéből gyorsan lépj ki.",
        "A gyengítő csapda ideiglenesen gyengévé tesz; amíg tart, ne kezdj új harcot.",
        "A szikla és a fal megállítja a távoli lövéseket; mögéjük lépve nyerj időt.",
    ),
    "city": (
        "A ghoul törp egyszer felkel; a Ctrl gombbal semmisítsd meg a tetemét, mielőtt visszatér.",
        "A törp varázsló távolról tüzel; a fal mögött megszakítod a rálátását.",
        "A törp szerzetes gyorsan közelít és erősen üt; a pajzs és a páncél életben tart.",
        "Az idősebb szerzetes még gyorsabb; ne hagyd, hogy sarokba szorítson.",
        "A tűzelementál nem ég el: a tűz nem sebez rajta, ezért más fegyvert válassz ellene.",
        "A fagyelementál lassít, a szikelementál kábít, a káoszelementál összezavar; mindegyik más veszély.",
        "Az elemek legyőzésekor néha elemitalt ejtenek; érdemes felvenni és eltenni.",
        "A szikla-gólem páncélja vastag; erős csapásokkal és varázslattal lehet csak feltörni.",
        "A villanócsapda megvakít, és a látótered szűk lesz; sötét helyen várj, amíg elmúlik.",
        "A lefegyverző csapda kicsavarja a fegyvert a kezedből; utána vedd fel a földről.",
        "Az őrcsapda kőőrt hív elő a padlóból; számíts rá, hogy a csata hosszú lesz.",
        "Az átokcsapda átkot varázsol a felszerelésedre; az átokeltávolító tekercs megszünteti.",
        "A könyvespolcok lángra kaphatnak, és a tűz továbbterjed; a tüzet ne nézd tétlenül.",
        "A törp szobrok nem engednek át, de a tekintetet nem állítják meg; mögöttük nem vagy biztonságban.",
        "A 16. szinten boltos árul; itt aranyért erős fegyvert és páncélt vehetsz.",
    ),
    "halls": (
        "A démonok a tűzből születtek: a tűz nem sebez rajtuk, ezért más támadást használj.",
        "A hasító démon gyors és erősen üt; ne hagyd, hogy a hátad mögé kerüljön.",
        "A succubus elcsábít: tíz másodpercig nem tudod közelharcban megütni; addig lépj el, vagy lőj rá.",
        "A succubus hirtelen a hős mellé teleportál; elit társa ostorral két csempéről is elér.",
        "A gonosz szem sugara előrejelzett vonalban csap le; a fal vagy oszlop mögé lépve kerüld el.",
        "Az óriás skorpió mérgez, a savas skorpió maró sebet ejt; mindkettő ellen védekezz.",
        "A maró gáz csapda savas sebet ejt; azonnal lépj ki a felhőből.",
        "A kaszás csapda akár egyetlen csapással is megölhet; ne lépj rá gyanús padlóra.",
        "A szétzúzó csapda hatalmas sebzést okoz; a legjobb védelem, ha elkerülöd.",
        "A lángoló csapda hosszan ég, és nagyot sebez; a lángokból azonnal lépj ki.",
        "Az elcsavaró csapda elrepít és összezavar; utána tájékozódj a térképen.",
        "A kapu-csapda a szint másik pontjára visz; figyelj, hova tűnsz el.",
        "Az idézőcsapda és a kapu-csapda egyszerre több ellenséget is a nyomodba hozhat.",
        "A gyógyító ital és az Ankh a legjobb barátod itt; az Ankh halálkor két tárggyal éleszt fel.",
        "A 21. szinten boltos árul; a démoni csarnokok előtt vásárolj elegendő élelmet és italt.",
    ),
}

#: Popup UI style per region.  The base colours match the sign meshes.
SIGN_STYLES: dict[str, dict[str, object]] = {
    "sewers": {
        "panel": (106, 75, 42), "frame": (64, 47, 31), "post": (75, 54, 36),
        "mark": (58, 40, 28), "stud": (160, 134, 87),
        "title": (240, 216, 164), "text": (246, 238, 220),
        "accent": (222, 190, 124), "hint": (206, 188, 156), "inlay": "grooves",
    },
    "prison": {
        "panel": (137, 120, 83), "frame": (77, 70, 58), "post": (93, 81, 61),
        "mark": (74, 66, 54), "stud": (172, 159, 125),
        "title": (242, 230, 196), "text": (250, 244, 228),
        "accent": (232, 214, 168), "hint": (214, 202, 172), "inlay": "grooves",
    },
    "caves": {
        "panel": (113, 108, 96), "frame": (70, 67, 60), "post": (78, 75, 67),
        "mark": (63, 59, 53), "stud": (150, 143, 128),
        "title": (234, 228, 212), "text": (246, 242, 232),
        "accent": (220, 210, 188), "hint": (202, 196, 182), "inlay": "grooves",
    },
    "city": {
        "panel": (153, 125, 83), "frame": (88, 72, 51), "post": (103, 80, 54),
        "mark": (88, 70, 50), "stud": (189, 160, 105),
        "title": (250, 224, 158), "text": (252, 244, 224),
        "accent": (240, 196, 112), "hint": (218, 198, 160), "inlay": "grooves",
    },
    "halls": {
        "panel": (69, 62, 64), "frame": (42, 37, 40), "post": (48, 42, 44),
        "mark": (40, 197, 50), "stud": (105, 96, 92),
        "title": (216, 242, 206), "text": (242, 244, 236),
        "accent": (124, 228, 132), "hint": (196, 204, 196), "inlay": "bars",
    },
}


def tips_for(region: str) -> tuple[str, ...]:
    return SIGN_TIPS.get(region, SIGN_TIPS["sewers"])


def style_for(region: str) -> dict[str, object]:
    return SIGN_STYLES.get(region, SIGN_STYLES["sewers"])
