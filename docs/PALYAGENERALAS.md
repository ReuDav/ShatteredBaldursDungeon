# Pályagenerálás

Így épül fel egy szint. A mérce 120 seed 3600 szintképe: ebből mértem ki, melyik szobafajta milyen mélyen, milyen gyakran és mekkora méretben fordul elő (részletek: [SPD_SZOBAFAJTAK.md](SPD_SZOBAFAJTAK.md)).

## Szorzók a mért alaphoz képest

| Mi | Szorzó | Hol állítható (`game/core/map_profiles.py`) |
| --- | ---: | --- |
| Szobaszám | 1,75–2× (seedtől függ, átlag 1,875×) | `ROOM_MULTIPLIER_RANGE` |
| Zsákmány | 1,25× | `LOOT_MULTIPLIER` |
| Ellenfelek száma | 1,35× | `ENEMY_MULTIPLIER` |
| Ellenfelek visszatérése | 1,5× olyan gyakran (50 helyett 33,3 másodpercenként) | `RESPAWN_MULTIPLIER` |

Az alapértékek mélységenként külön állnak a `SPD_ROOMS`, `SPD_MOBS` és `SPD_ITEMS` táblában. Korábban a szorzók a játék saját, jóval nagyobb számaira épültek, ezért zsákmányból és a mély szinteken ellenfélből is kevesebb van most, mint az előző változatban.

A térkép 72 × 54 csempés, hogy a több szoba elférjen.

## Alaprajz: így kapcsolódnak a szobák

Az alaprajzot a `game/core/spd_layout.py` készíti, ugyanazzal az elvvel, mint az SPD:

1. A bejárat, a kijárat és néhány szoba **zárt kört** alkot, néha nyolcast. A körben a szobák között összekötő elemek is lehetnek: alagút, palló, peremjáró, körfolyosó.
2. A többi szoba, a különleges termek és a bolt **ágként** csatlakozik a körhöz. A boltnak és a különleges termeknek egy bejáratuk van.
3. A szobák **faltól falig** állnak, a szomszédok közös falon osztoznak, és az ajtó ebben a közös falban van.
4. Az egymáshoz érő szobák között gyakran nyílik még egy ajtó, néhány szomszédos szoba pedig összenyílik.
5. Ha a rajz nem záródik vagy nem fér el, a generátor újat készít. 25 sikertelen rajzonként minden szoba kicsit kisebb lesz, így a zsúfolt szintek is 1–3 másodpercen belül elkészülnek.
6. A víz foltokban folyik át a szobákon, nem szobánként külön tócsákban.
7. Szakadék csak azokban a szobaformákban van, amelyekhez tartozik.

Mérve, 10–25 seeden, szintenként legfeljebb 15 mélységben:

| | Régi | Új |
| --- | ---: | ---: |
| Leghosszabb folyosó, átlag | 12–24 csempe | 8–10 csempe |
| Leghosszabb folyosó, legrosszabb eset | 45 csempe | 19 csempe |
| Ajtók száma szintenként | 1–3 | 22–40 |
| Legalább 2 átjárós szobák aránya | 48–64% | 57–65% (SPD: 52–62%) |

A generálás szintenként 0,1–0,6 másodperc. A boss-szintek a régi, kézzel rajzolt pályát használják.

## Szobaformák

A formák a `game/core/room_shapes.py` fájlban vannak. Minden szoba először formát kap (súlyozott sorsolás a régió szerint), aztán méretet a mért méretek közül, végül a festő kirajzolja a falakat, vizet, szakadékot és díszeket.

| Régió | Saját formák |
| --- | --- |
| Csatorna (1–5.) | csatornacső, gyűrűszoba, vízi híd, díszfoltos szoba, kör alakú medence |
| Börtön (6–10.) | díszsoros szoba, tagolt szoba, oszlopos szoba, szakadékhíd, cellablokk |
| Barlang (11–15.) | barlangszoba, díszhíd, hasadékos barlang, kör alakú gödör, kör alakú falmag |
| Törp város (16–20.) | folyosócsarnok, könyvtárcsarnok, körkönyvtár, szobros szoba, tagolt könyvtár |
| Démoni csarnok (21–25.) | romok, díszfoltos szoba, szakadékszoba, koponyás szoba, rituális szoba |

Tíz ritkább forma bármelyik régióban előjöhet: növényes szoba, akvárium, emelvény, kiégett szoba, hasadék, füves temető, csíkos szoba, dolgozószoba, gyanús láda, aknamező. Az 1. szinten csak az öt veszélytelen fordulhat elő közülük.

A lépcsők is formázott szobákba kerülnek. A szobák közé hat összekötő forma kerülhet: alagút, palló, peremjáró, pallós járda, körfolyosó és körpalló.

A boss-szintek pályája változatlan.

## Különleges szobák

A szobák kb. 22%-a különleges. A 18 típus sorrendjét a seed keveri meg, ezért egy végigjátszásban mindegyik előkerül.

| Szoba | Mi van benne |
| --- | --- |
| Könyvtár (`library`) | falra szerelt polcok, néha egyik már ég |
| Raktár (`storage`) | ládák és egy készletláda |
| Kripta (`crypt`) | csonthalmok, falhoz láncolt csontvázak |
| Medence (`pool`) | piráják úsznak a bejárat és a láda között |
| Csapdafolyosó (`trap_run`) | látható csapdasor vagy verem a láda előtt |
| Élő szobor (`statue`) | a szobor megelevenedik, legyőzve fegyvert hagy |
| Kincses szoba (`chest_room`) | 2–3 láda |
| Kert (`garden`) | tó és magas növényzet |
| Kút (`wells`) | gyógyító vagy azonosító kút két lámpával |
| Oltár (`altar`) | emelt szentély |
| Labor (`laboratory`) | alkímiai üst, polcok, italok; régiónként egy, a 3. vagy 4. szinten |
| Éléskamra (`larder`) | 3–5 étel |
| Idézőkör (`summoning`) | idézőcsapda és koponyaoszlopok |
| Kincseshalom (`hoard`) | 2–3 gazdag láda |
| Mézesbödön (`honeypot`) | ládák és egy rejtett csapda |
| Őrszem (`sentry`) | lövő őrszem figyeli az utat a kincsig |
| Gyenge padló (`weak_floor`) | nyitott szakadék, a túloldalán láda; mindig van hozzá levitáció itala a szinten |
| Sziget (`island`) | tekercsek szakadék közepén, egyetlen palló vezet oda |

A medencéhez, a csapdafolyosóhoz és az őrszemhez segítő ital is kerül ugyanarra a szintre.

## Titkos szobák

- A 2. szinttől szintenként átlagosan 0,72 van belőlük, boss-szinten egy sem.
- Fajtái: kert, éléskamra, könyvtár, labor, arzenál, aranykészlet, idézőszoba, labirintus, kút.
- Az ajtó falnak látszik. Három módon kerülhet elő: a közelben sétálva véletlenül, az **`R`** gombbal vagy a HUD Keresés gombjával, vagy a Varázslatos térképezés tekercsétől.
- A megtalált ajtó mentés után is nyitva marad.

## Biztosítékok

- Minden zsákmány, ajtó és lépcső gyalog elérhető. Amit szakadék vagy fal zárna el, ahhoz a generátor hidat vagy átjárót nyit.
- A bolt termének pontosan egy ajtaja van, körülötte végig fal.
- A `_secure_needs` a legvégén ellenőrzi, hogy megvan-e a zárt láda kulcsa, a különleges szobák segítő itala és a labor itala. Korábban ezek ritkán szakadékba csúszhattak.
- Ugyanaz a seed és szint mindig ugyanazt a pályát adja.

Az ellenőrzés 160 szinten futott: a szobaszám 1,76–1,98×, az ellenfelek száma átlagosan 1,36×, és nem maradt elérhetetlen tárgy.

## Ami nincs meg

Küldetésszobák (kovács, imp, rituális hely, tömegsír, rothadókert), kristálykulcsos szobák, mágikus tűzfal, mérges gázos szoba, áldozati oltár jutalommal, Patkánykirály terme, titkos ládasziget, titkos méhes és titkos rúnakőszoba.

## Parázs

A parázs hét mintában készül (`scenery_tiles.ember_tile`), és mindig az adott régió saját padlóján fekszik. Szomszédos csempe sosem kap azonos mintát.

## Mentések

A régi mentések betölthetők, de a már bejárt szintek elrendezése megváltozik, mert azokat a seedből építi újra a játék.
