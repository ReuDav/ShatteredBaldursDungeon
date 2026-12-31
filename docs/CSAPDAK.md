# Csapdák

31 csapda, régiónként saját táblával. A lefolyásuk és a számaik az eredeti SPD 3.3.8 forrásán alapulnak: `game/data/traps.py` (táblák, számok), `game/core/traps.py` (hatások).

## Szabályok

- **Nincs mentődobás.** Akit eltalál, azt a képlet szerint sebzi; a páncél a lövedékek, a robbanás és a kőomlás sebzéséből von le.
- **Átváltás:** az eredeti játék 1 köre itt 1 másodperc. A hősnek itt kb. másfélszer annyi életereje van, ezért minden sebzés **1,5×**. Így egy csapda ugyanakkora részét viszi el az életednek.
- **Eltérés:** a bénító áram az eredeti 10 és 20 kör helyett 4 és 6 másodpercig tart, a kőomlás kábítása 3 másodperc, mert valós időben a teljes hossz halálos lenne. A bénító gáz 3 másodpercre merevít meg, utána 4 másodpercig nem hat újra. A mérgező és a maró gáz kb. az eredeti felét sebzi. A gejzír nem hagy maradandó vizet.
- **Rejtett csapdák:** minden lépésnél 40–30% eséllyel veszed észre őket két csempén belül (a Zsivány hármon), vagy biztosan az **R** kereséssel. Öt csapda sosem rejtőzik.
- **Kattintásos mozgás:** a hős kikerüli az ismert csapdákat, ha van más út.
- **Gáz, tűz, áram, fagy:** valódi, csempénként terjedő mezők. A szörnyeket is érik, a zárt ajtó megállítja őket, az áram a vízben továbbfut.

## Melyik régióban mi van

A szám a súly: a 4-es négyszer olyan gyakori, mint az 1-es. Az 1. szinten csak kopott dárda csapda van.

| Csapda | Csatorna | Börtön | Barlang | Törp város | Démoni csarnok |
| --- | ---: | ---: | ---: | ---: | ---: |
| Égő csapda | – | 4 | 4 | – | – |
| Lángoló csapda | – | – | – | 4 | 4 |
| Hűtő csapda | 4 | 4 | – | – | – |
| Fagycsapda | – | – | 4 | 4 | 4 |
| Villámcsapda | 4 | 4 | – | – | – |
| Viharcsapda | – | – | 4 | 4 | 4 |
| Bénító gáz csapda | 1 | 1 | 1 | – | – |
| Mérgező gáz csapda | 4 | 4 | – | – | – |
| Maró gáz csapda | – | – | 4 | 4 | 4 |
| Nyájcsapda | 1 | 1 | – | – | – |
| Riasztócsapda | 2 | 2 | – | – | – |
| Őrcsapda | – | – | 2 | 2 | 2 |
| Idézőcsapda | 1 | 1 | 1 | 1 | 1 |
| Torzítócsapda | – | – | – | 1 | 1 |
| Lefegyverző csapda | – | – | – | 1 | 1 |
| Teleportcsapda | 1 | 1 | – | – | – |
| Elcsavaró csapda | – | – | 1 | 1 | 1 |
| Megragadó csapda | – | 2 | 2 | – | – |
| Villanócsapda | – | – | – | 2 | 2 |
| Kapu-csapda | 1 | 1 | 1 | 1 | 1 |
| Kopott dárda csapda | 4 | – | – | – | – |
| Mérgezett dárda csapda | – | 4 | 4 | – | – |
| Szétzúzó csapda | – | – | – | 4 | 4 |
| Kaszás csapda | – | – | – | – | 1 |
| Gejzír csapda | – | 1 | 1 | 1 | 1 |
| Nyálkacsapda | 2 | 2 | – | – | – |
| Akna csapda | – | – | 1 | 1 | 1 |
| Kőomlás | – | – | 2 | 2 | 2 |
| Átokcsapda | – | – | – | 1 | 1 |
| Gyengítő csapda | – | – | – | 2 | 2 |

A keret anyaga is régiónként más: mohás kő, rozsdás vas, fa és nyers kő, sárgaréz, vérvörös kő.

A **Robbanó csapda** csak aknamezőn és csapdafolyosón fordul elő.

## Mit csinálnak

| Csapda | Hatás | Sebzés a 3. / 13. / 23. szinten |
| --- | --- | --- |
| **Égő csapda** | Lángba borítja a szomszédos csempéket. A víz eloltja a tüzet. | 2–4 / 2–9 / 2–12 |
| **Lángoló csapda** | Két csempén belül mindent elborít a tűz, és hosszan ég. | 2–4 / 2–9 / 2–12 |
| **Hűtő csapda** | Dermesztő pára lepi el a szomszédos csempéket. Lassít, és aki benne marad, megfagy. | – |
| **Fagycsapda** | Két csempén belül fagyos köd terjed. Lassít, majd jégbe zár. | – |
| **Villámcsapda** | Szikrázó mező a szomszédos csempéken: megbénít és sebez. A vízben továbbterjed. | 0–4 / 0–7 / 0–10 |
| **Viharcsapda** | Villámló mező két csempén belül: hosszan bénít és sebez. | 0–4 / 0–7 / 0–10 |
| **Bénító gáz csapda** | Bénító gáz tölti meg a termet. Aki belélegzi, három másodpercig mozdulni sem tud; utána jut egy kis ideje kijutni. | – |
| **Mérgező gáz csapda** | Terjedő mérges gáz: másodpercenként sebez mindenkit, aki benne áll. | 1 / 3 / 4 |
| **Maró gáz csapda** | Maró gáz: minél tovább maradsz benne, annál nagyobbat sebez. | 1–2 / 3–6 / 5–10 |
| **Nyájcsapda** | Bárányok teremnek körülötted. Nem bántanak, de hat másodpercig elállják az utat. | – |
| **Riasztócsapda** | A harangszó a szint minden szörnyét rád uszítja. | – |
| **Őrcsapda** | Riadót fúj, és kőőrök indulnak érted. Mélyebben több. | – |
| **Idézőcsapda** | Egy–három szörnyet idéz melléd a környékről. | – |
| **Torzítócsapda** | Három–öt lényt ránt ide, bármelyik mélységből. | – |
| **Lefegyverző csapda** | A kezedben lévő fegyvert a szint egy távoli pontjára repíti. | – |
| **Teleportcsapda** | Mindenkit a szint egy véletlen pontjára dob, aki a közelében áll. | – |
| **Elcsavaró csapda** | Messzire dob, és elfeledteti a bejárt térképet. | – |
| **Megragadó csapda** | Vaskarmok: vérzés és sántulás. Újra meg újra bezárul. (Újra élesedik.) | 4 / 12 / 20 |
| **Villanócsapda** | Pengék és vakító fény: vérzés, vakság, sántulás. Többször is működik. (Újra élesedik.) | 8 / 15 / 22 |
| **Kapu-csapda** | Állandó átjáró: mindig ugyanarra a helyre visz. (Újra élesedik.) | – |
| **Kopott dárda csapda** | Rozsdás dárdát lő a legközelebbi célpontba. Mindig jól látszik. | 6–12 / 6–12 / 6–12 |
| **Mérgezett dárda csapda** | Mérgezett dárdát lő: a sebzés után hosszan mérgez. Mindig jól látszik. | 6–12 / 6–12 / 6–12 |
| **Szétzúzó csapda** | Pusztító sugár a legközelebbi célpontra. Mindig jól látszik. | 50–80 / 64–94 / 80–110 |
| **Kaszás csapda** | Halálos árnyék: szörnyet egy csapással megöl, a hős életének akár 90%-át elviszi. Mindig jól látszik. | – |
| **Robbanó csapda** | Bombaként robban, és felgyújtja a környéket. | 10–32 / 26–76 / 40–122 |
| **Gejzír csapda** | Vízsugár lök el két csempényire. A tüzet eloltja, a tüzes lényeket megsebzi. | 12–24 / 27–54 / 42–84 |
| **Nyálkacsapda** | Maró nyálka fröccsen a szomszédos csempékre. Vízben lemosható. | 1–2 / 4 / 8 |
| **Akna csapda** | Egy másodperc múlva beszakad alattad a padló. Ha gyors vagy, kiugorhatsz a széléről. | – |
| **Kőomlás** | Az egész terem mennyezete leszakad: sebez és elkábít. Mindig jól látszik. | 12–24 / 27–54 / 42–84 |
| **Átokcsapda** | Megátkozza a fegyveredet vagy a páncélodat. | – |
| **Gyengítő csapda** | Egy percre kiszívja az erődet. | – |

A gázoknál, a tűznél, az áramnál és a nyálkánál a szám másodpercenként értendő (az áram minden második másodpercben sebez). A gejzír csak a tüzes lényeket sebzi.
