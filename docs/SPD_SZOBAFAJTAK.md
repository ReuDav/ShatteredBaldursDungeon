# Az SPD 3.3.8 összes szobafajtája a szintképek alapján

**Forrás:** `Downloads/spd-3.3.8/spd_analysis_output`, 120 seed, seedenként 30 szintkép, összesen 3600 kép. Szoba 2520 képen van, összesen **43306**.

**Módszer:** minden képet csempénként dekódoltam, és minden szobát a típusa színével rajzolt kerettel azonosítottam. A szobaneveket a képekhez tartozó export adja, mert a képek jelmagyarázata csak az első néhány típust írja ki. Az 500 szobás ellenőrző mintában mindegyik keret színe a megadott típusé volt.

## Eredmény röviden

| Csoport | Fajta | Szoba összesen |
| --- | ---: | ---: |
| Általános szoba | 34 | 12508 |
| Folyosó | 7 | 16888 |
| Különleges szoba | 23 | 6572 |
| Titkos szoba | 13 | 1818 |
| Küldetésszoba | 5 | 360 |
| Goo szintjének szobái | 6 | 360 |
| **Alapfajta együtt** | **88** | 38506 |
| Bejárati és kijárati változat | 38 | 4800 |
| **Mind együtt** | **126** | **43306** |

A mi játékunkban a 88 alapfajtából **64 megvan**, **11 hasonló** formában van meg, **13 hiányzik**.

A „Szintek” oszlop azt mutatja, hogy azokon a mélységeken, ahol a fajta egyáltalán előfordul, a szintek hány százalékán volt legalább egy.

## Általános szoba (34)

Minden régiónak 5 jellemző formája van; a díszfoltos szoba a csatornában és a démoni csarnokokban is szerepel. További 10 fajta szinte bárhol előfordulhat (növényes szoba, akvárium, emelvény, kiégett, hasadék, füves temető, csíkos, dolgozószoba, gyanús láda, aknamező), ezek ritkábbak.

![Általános szoba](spd_szobafajtak/standard.png)

| Szoba | Mi ez | Mélység | Szintek | Méret (fallal) | Be-/kijárat | Ajtó | Nálunk |
| --- | --- | --- | ---: | --- | ---: | --- | --- |
| **Csatornacső**<br>`SewerPipe` (855) | Széles, kanyargó folyosó a tömör falban, összeköti az ajtókat | 1–5 | 83% | 7–18 × 7–18 | 0 / 0 | sima | ✔ van |
| **Díszfoltos szoba**<br>`RegionDecoPatch` (802) | A régió díszeiből álló foltok (hordó, kristály, csont) tagolják | 1–24 | 48% | 5–10 × 5–10 | 356 / 363 | sima | ✔ van |
| **Barlangszoba**<br>`Cave` (734) | Szabálytalan, természetes falak | 11–14 | 82% | 5–18 × 5–18 | 173 / 197 | sima | ✔ van |
| **Szakadékszoba**<br>`Chasm` (631) | Szabálytalan szakadékfoltok | 21–24 | 77% | 5–18 × 5–18 | 90 / 79 | sima | ✔ van |
| **Romok**<br>`Ruins` (593) | Falmaradványok és törmelék | 21–24 | 77% | 4–18 × 4–18 | 153 / 151 | sima | ✔ van |
| **Körkönyvtár**<br>`LibraryRing` (538) | Polcok a falak mentén és középen | 16–19 | 71% | 9–18 × 9–18 | 50 / 52 | sima | ✔ van |
| **Könyvtárcsarnok**<br>`LibraryHall` (535) | Szabadon álló könyvespolcsorok | 16–19 | 72% | 7–14 × 7–14 | 106 / 84 | sima | ✔ van |
| **Folyosócsarnok**<br>`Hallway` (524) | Kövezett út köti össze az ajtókat, középen dísszel | 16–19 | 68% | 5–10 × 5–10 | 173 / 196 | sima | ✔ van |
| **Díszsoros szoba**<br>`RegionDecoLine` (486) | Egyik fala mentén végig díszek | 6–9 | 62% | 5–10 × 5–10 | 204 / 193 | sima | ✔ van |
| **Tagolt szoba**<br>`Segmented` (446) | Véletlen falakkal több részre osztva | 6–9 | 64% | 7–18 × 7–18 | 0 / 0 | sima | ✔ van |
| **Oszlopos szoba**<br>`Pillars` (442) | 2 vagy 4 vastag oszlop | 6–9 | 62% | 7–18 × 7–18 | 90 / 95 | sima | ✔ van |
| **Vízi híd**<br>`WaterBridge` (422) | Víz vágja ketté, egycsempés híddal | 1–5 | 52% | 5–10 × 5–10 | 242 / 221 | sima | ✔ van |
| **Díszhíd**<br>`RegionDecoBridge` (382) | Díszekből álló válaszfal egyetlen átjáróval | 11–14 | 55% | 5–14 × 5–14 | 144 / 145 | sima | ✔ van |
| **Hasadékos barlang**<br>`CavesFissure` (375) | Középről kifutó hasadékok, pallókkal | 11–14 | 57% | 7–18 × 7–18 | 113 / 94 | sima | ✔ van |
| **Gyűrűszoba**<br>`Ring` (360) | Tömör magot körbefutó járat; nagy méretben a magban zárt kamra van | 1–5 | 48% | 7–17 × 7–18 | 54 / 70 | sima | ✔ van |
| **Rituális szoba**<br>`Ritual` (310) | Parázsló középpont talapzattal és szoborkörrel | 21–24 | 50% | 9–17 × 9–18 | 39 / 40 | sima | ✔ van |
| **Akvárium**<br>`Aquarium` (276) | Medence piranhákkal | 2–24 | 12% | 7–14 × 7–14 | 0 / 0 | sima | ✔ van |
| **Koponyás szoba**<br>`Skulls` (270) | Ellipszis, közepén szoborhalom | 21–24 | 47% | 10–18 × 10–18 | 0 / 0 | sima | ✔ van |
| **Füves temető**<br>`GrassyGrave` (270) | Sírok egyenletes rácsban a füvön | 2–24 | 11% | 4–10 × 4–10 | 0 / 0 | sima | ✔ van |
| **Kiégett szoba**<br>`Burned` (261) | Parázs és tűzcsapdák keveréke | 2–24 | 11% | 4–14 × 4–14 | 0 / 0 | sima | ✔ van |
| **Dolgozószoba**<br>`Study` (260) | Könyvespolcok körben, középen talapzaton tárgy | 1–24 | 10% | 7–14 × 7–14 | 0 / 0 | sima | ✔ van |
| **Szobros szoba**<br>`Statues` (258) | Kövezett tér négy sarokszoborral | 16–19 | 42% | 7–17 × 7–18 | 151 / 148 | sima | ✔ van |
| **Csíkos szoba**<br>`Striped` (251) | Magas fű és kő váltakozó csíkokban | 1–24 | 10% | 4–14 × 4–14 | 0 / 0 | sima | ✔ van |
| **Aknamező**<br>`Minefield` (245) | Rejtett robbanócsapdák parázsfoltokkal | 2–24 | 10% | 4–14 × 4–14 | 0 / 0 | sima | ✔ van |
| **Emelvényszoba**<br>`Platform` (244) | Szakadék fölötti egy vagy több emelvény | 1–24 | 10% | 6–18 × 6–17 | 0 / 0 | sima | ✔ van |
| **Szakadékhíd**<br>`ChasmBridge` (230) | Szakadék vágja ketté, egycsempés híddal | 6–9 | 39% | 5–10 × 5–10 | 130 / 143 | sima | ✔ van |
| **Hasadékszoba**<br>`Fissure` (225) | Középen szabálytalan szakadék | 1–24 | 9% | 5–17 × 5–17 | 0 / 0 | sima | ✔ van |
| **Növényes szoba**<br>`Plants` (223) | Fű, közepén 1–4 növény | 1–24 | 9% | 5–14 × 5–14 | 0 / 0 | sima | ✔ van |
| **Gyanús láda**<br>`SuspiciousChest` (214) | Középen talapzaton láda, gyakran utánzó (mimic) | 2–24 | 9% | 5–10 × 5–10 | 0 / 0 | sima | ✔ van |
| **Tagolt könyvtár**<br>`SegmentedLibrary` (211) | Könyvespolcokból álló labirintusszerű falak | 16–19 | 38% | 10–18 × 10–18 | 0 / 0 | sima | ✔ van |
| **Cellablokk**<br>`CellBlock` (182) | Középen kis cellák saját ajtóval, körülöttük folyosó | 6–9 | 34% | 10–18 × 10–18 | 56 / 49 | sima | ✔ van |
| **Kör alakú gödör**<br>`CirclePit` (175) | Ellipszis, közepén szakadék | 11–14 | 31% | 8–18 × 8–18 | 0 / 0 | sima | ✔ van |
| **Kör alakú falmag**<br>`CircleWall` (158) | Ellipszis alakú körfolyosó tömör mag körül | 11–14 | 30% | 10–18 × 10–18 | 50 / 44 | sima | ✔ van |
| **Kör alakú medence**<br>`CircleBasin` (120) | Ellipszis, közepén szakadék és keresztben futó pallók | 1–4 | 23% | 11–17 × 11–17 | 26 / 36 | sima | ✔ van |

## Folyosó (7)

Ezek kötik össze a szobákat. A szakadékos változatok a pallók.

![Folyosó](spd_szobafajtak/connection.png)

| Szoba | Mi ez | Mélység | Szintek | Méret (fallal) | Ajtó | Nálunk |
| --- | --- | --- | ---: | --- | --- | --- |
| **Alagút**<br>`Tunnel` (6674) | Egyszerű folyosó az ajtók között | 1–24 | 99% | 3–10 × 3–10 | sima | ✔ van |
| **Kerülőfolyosó**<br>`Perimeter` (5142) | A fal mentén kanyarodó járat | 6–19 | 100% | 3–10 × 3–10 | sima | ✔ van |
| **Peremjáró**<br>`Walkway` (1842) | Kerülőfolyosó szakadék mellett | 1–24 | 55% | 3–10 × 3–10 | sima | ✔ van |
| **Körfolyosó**<br>`RingTunnel` (1478) | Négyzetes gyűrű alakú járat | 1–24 | 55% | 5–10 × 5–10 | sima | ✔ van |
| **Körpalló**<br>`RingBridge` (779) | Gyűrű alakú palló szakadékban | 1–24 | 35% | 5–10 × 5–10 | sima | ✔ van |
| **Palló**<br>`Bridge` (556) | Keskeny út szakadék fölött | 1–24 | 43% | 3–10 × 3–10 | sima | ✔ van |
| **Labirintusfolyosó**<br>`MazeConnection` (417) | Kis labirintus, két titkos ajtó között | 2–24 | 18% | 3–10 × 3–10 | titkos | ✔ van (nem titkos ajtóval) |

## Különleges szoba (23)

Ezek ajtaja többnyire zárt, a kulcs vagy a megoldáshoz kellő ital a szinten van. Kristálykulcsos és italos fajtából szintenként legfeljebb egy-egy lehet.

![Különleges szoba](spd_szobafajtak/special.png)

| Szoba | Mi ez | Mélység | Szintek | Méret (fallal) | Ajtó | Nálunk |
| --- | --- | --- | ---: | --- | --- | --- |
| **Labor**<br>`Laboratory` (600) | Alkímiai üst, energia és italok | 3–24 | 50% | 5–10 × 5–10 | zárt | ✔ van |
| **Démonidéző**<br>`DemonSpawner` (480) | Démonidéző lény, minden démoni szinten | 21–24 | 100% | 5–10 × 5–10 | sima | ✔ van |
| **Bolt**<br>`Shop` (360) | Boltos és áruk körben | 6–16 | 100% | 8–10 × 8–10 | sima | ✔ van |
| **Könyvtár**<br>`Library` (273) | Egy polcsor, 1–3 tekercs | 1–24 | 11% | 5–10 × 5–10 | zárt | ✔ van |
| **Kripta**<br>`Crypt` (271) | Sír, benne páncél, gyakran átkozott | 1–24 | 11% | 5–10 × 5–10 | zárt | ✔ van (csonthalmok) |
| **Rúnakőszoba**<br>`Runestone` (268) | Szakadék közti sziget 2–3 rúnakővel | 1–24 | 11% | 6–10 × 6–10 | zárt | ≈ sziget tekercsekkel |
| **Kincstár**<br>`Treasury` (265) | Arany ládákban vagy kupacokban, utánzóval | 1–24 | 11% | 5–10 × 5–10 | zárt | ✔ van (ládaszoba) |
| **Élő szobor**<br>`Statue` (264) | Megelevenedő szobor, legyőzve a fegyvere a tiéd | 1–24 | 11% | 5–10 × 5–10 | zárt | ✔ van |
| **Fegyverraktár**<br>`Armory` (264) | 2–3 fegyver, páncél vagy bomba, sarokban szobor | 1–24 | 11% | 5–10 × 5–10 | zárt | ≈ raktár, ládaszoba |
| **Áldozati oltár**<br>`Sacrifice` (262) | Lángoló talapzat szakadék felett; ölésért jutalom | 1–24 | 11% | 7–10 × 7–10 | sima | ≈ oltár, csak dísz |
| **Kert**<br>`Garden` (262) | Magas fű, néha napfű | 1–24 | 11% | 5–10 × 5–10 | zárt | ✔ van |
| **Kristályösvény**<br>`CrystalPath` (258) | Hat kamra kristályajtókkal, bájitalok és tekercsek | 1–24 | 11% | 7–10 × 7–10 | sima | ✖ nincs |
| **Varázskút**<br>`MagicWell` (257) | Gyógyító vagy azonosító kút | 1–24 | 11% | 5–10 × 5–10 | zárt | ✔ van (csak gyógyító) |
| **Kristálykincstár**<br>`CrystalVault` (253) | Két kristályláda, csak az egyik nyitható | 1–24 | 11% | 7–7 × 7–7 | zárt | ≈ gyémántkamra |
| **Raktár**<br>`Storage` (253) | 3–4 tárgy torlasz mögött, tűz kell hozzá | 1–24 | 11% | 5–10 × 5–10 | torlasz | ✔ van (torlaszajtó nélkül) |
| **Verem**<br>`Pit` (249) | Ide zuhansz a gyenge padlóról; csontváz és szellem | 2–24 | 14% | 6–9 × 6–9 | kristály | ≈ gyémántkamra zuhanáskor |
| **Mágikus tűzfal**<br>`MagicalFire` (249) | Örökké égő tűzfal mögött kincs; fagyital oltja el | 1–24 | 10% | 7–10 × 7–10 | sima | ✖ nincs |
| **Kristályválasztás**<br>`CrystalChoice` (249) | Két kamra, egy kristálykulcs: látható készlet vagy rejtett láda | 1–24 | 10% | 7–10 × 7–10 | zárt | ✖ nincs |
| **Gyenge padló**<br>`WeakFloor` (249) | Beszakadó padló, a verembe zuhansz | 1–23 | 14% | 5–10 × 5–10 | sima | ✔ van |
| **Csapdafolyosó**<br>`Traps` (248) | Végig csapda vagy szakadék, a végén láda; levitáció itala | 1–24 | 10% | 6–8 × 6–8 | sima | ✔ van |
| **Őrszemszoba**<br>`Sentry` (248) | Lövő őrszem figyeli az utat a kincsig | 1–24 | 10% | 7–10 × 7–10 | sima | ✔ van |
| **Mérges gázos szoba**<br>`ToxicGas` (247) | Gázzal telt szoba ládákkal; tisztaság itala véd | 1–24 | 10% | 7–10 × 7–10 | sima | ✖ nincs |
| **Piranhamedence**<br>`Pool` (243) | Víz piranhákkal, túloldalt láda; láthatatlanság italával | 1–24 | 10% | 6–10 × 6–10 | sima | ✔ van |

## Titkos szoba (13)

Mindegyiket titkos ajtó rejti. Régiónként 2–3 van belőlük, az 1. szinten egy sem.

![Titkos szoba](spd_szobafajtak/secret.png)

| Szoba | Mi ez | Mélység | Szintek | Méret (fallal) | Ajtó | Nálunk |
| --- | --- | --- | ---: | --- | --- | --- |
| **Titkos ládasziget**<br>`SecretChestChasm` (147) | Négy zárt láda szakadék felett, két levitáció kell | 2–24 | 6% | 8–9 × 8–9 | titkos | ✖ nincs |
| **Titkos kert**<br>`SecretGarden` (147) | Csillagvirág, magtok, harmatfogó | 2–24 | 6% | 5–10 × 5–10 | titkos | ✔ van |
| **Titkos éléskamra**<br>`SecretLarder` (147) | Étel egy kis medence körül | 2–24 | 6% | 6–10 × 6–10 | titkos | ✔ van |
| **Titkos méhes**<br>`SecretHoneypot` (147) | Törött mézesbödön, méh, bomba | 2–24 | 6% | 5–10 × 5–10 | titkos | ✖ nincs |
| **Titkos rúnakőszoba**<br>`SecretRunestone` (146) | Polcfal mögött bűvölőkő, tűz kell hozzá | 2–24 | 6% | 5–10 × 5–10 | titkos | ✖ nincs |
| **Titkos labirintus**<br>`SecretMaze` (143) | Nagy labirintus, a végén ládában jó felszerelés | 2–24 | 6% | 14–18 × 14–18 | titkos | ✔ van |
| **Titkos idézőszoba**<br>`SecretSummoning` (143) | Csupa idézőcsapda, közepén csontváz zsákmánnyal | 2–24 | 6% | 5–8 × 5–8 | titkos | ✔ van |
| **Titkos aranykészlet**<br>`SecretHoard` (138) | Sok arany csapdák között | 2–24 | 6% | 5–10 × 5–10 | titkos | ✔ van |
| **Titkos kút**<br>`SecretWell` (138) | Varázskút egy zsákutca végén | 2–24 | 6% | 5–10 × 5–10 | titkos | ✔ van |
| **Titkos könyvtár**<br>`SecretLibrary` (135) | 2–3 tekercs vastag polcok közt | 2–24 | 6% | 7–10 × 7–10 | titkos | ✔ van |
| **Titkos labor**<br>`SecretLaboratory` (134) | Üst, energia, 2–3 ital | 2–24 | 6% | 5–10 × 5–10 | titkos | ✔ van |
| **Titkos arzenál**<br>`SecretArtillery` (133) | Bomba és dobófegyverek | 2–24 | 6% | 5–10 × 5–10 | titkos | ✔ van |
| **Patkánykirály terme**<br>`RatKing` (120) | Ládák és a Patkánykirály, csak az 5. szinten | 5 | 100% | 5–7 × 5–7 | titkos | ✖ nincs |

## Küldetésszoba (5)

A 7–9. szinten a három börtönküldetés közül mindig egy jelenik meg.

![Küldetésszoba](spd_szobafajtak/quest_boss.png)

| Szoba | Mi ez | Mélység | Szintek | Méret (fallal) | Ajtó | Nálunk |
| --- | --- | --- | ---: | --- | --- | --- |
| **Kovács**<br>`Blacksmith` (120) | A kovács műhelye csapdákkal, bányabejárattal | 12–14 | 33% | 6–10 × 6–10 | sima | ✖ nincs |
| **Törekvő imp**<br>`AmbitiousImp` (120) | Az imp küldetése, trezorbejárattal | 17–19 | 33% | 9–9 × 9–9 | sima | ✖ nincs |
| **Rituális hely**<br>`RitualSite` (41) | Gyertyás küldetés (Friss elementál) | 7–9 | 11% | 9–10 × 9–10 | sima | ✖ nincs |
| **Tömegsír**<br>`MassGrave` (40) | Holttestpor küldetés, sok csontváz | 7–9 | 11% | 7–10 × 7–10 | torlasz | ✖ nincs |
| **Rothadókert**<br>`RotGarden` (39) | Mállóbogyó küldetés, indákkal | 7–9 | 11% | 10–10 × 10–10 | zárt | ✖ nincs |

## Goo szintjének szobái (6)

Az 5. szinten Goo arénája négy forma egyike, a bejárat és a kijárat állandó.

| Szoba | Mi ez | Mélység | Szintek | Méret (fallal) | Ajtó | Nálunk |
| --- | --- | --- | ---: | --- | --- | --- |
| **Goo bejárata**<br>`SewerBossEntrance` (120) | Bejárat az 5. szintre | 5 | 100% | 7–10 × 7–10 | sima | ≈ saját Goo-pálya |
| **Goo kijárata**<br>`SewerBossExit` (120) | Lezárt kijárat | 5 | 100% | 8–10 × 8–10 | sima | ≈ saját Goo-pálya |
| **Goo: falas aréna**<br>`WalledGoo` (35) | Falakkal kerített belső tér | 5 | 29% | 10–14 × 10–14 | sima | ≈ saját Goo-pálya |
| **Goo: gyémánt aréna**<br>`DiamondGoo` (32) | Rombusz alakú aréna | 5 | 27% | 10–14 × 10–14 | sima | ≈ saját Goo-pálya |
| **Goo: vastag oszlopok**<br>`ThickPillarsGoo` (29) | Négy nagy falblokk | 5 | 24% | 10–14 × 10–14 | sima | ≈ saját Goo-pálya |
| **Goo: vékony oszlopok**<br>`ThinPillarsGoo` (24) | Négy keskeny fal | 5 | 20% | 10–14 × 10–14 | sima | ≈ saját Goo-pálya |

## Bejárati és kijárati változatok

19 általános formának van bejárati és kijárati változata is, lépcsővel. Darabszámuk az általános szobák „Be-/kijárat” oszlopában áll.

![Be- és kijáratok](spd_szobafajtak/entrance_exit.png)

## Régiónként a leggyakoribb általános szobák

| Régió | Szoba szintenként | Leggyakoribb formák |
| --- | ---: | --- |
| Csatorna (1–5) | 13,9 | Vízi híd 27%, Csatornacső 26%, Díszfoltos szoba 15%, Gyűrűszoba 15%, Kör alakú medence 6% |
| Börtön (6–9) | 16,8 | Díszsoros szoba 28%, Oszlopos szoba 20%, Szakadékhíd 16%, Tagolt szoba 14%, Cellablokk 9% |
| Barlang (11–14) | 17,2 | Barlangszoba 34%, Díszhíd 21%, Hasadékos barlang 18%, Kör alakú falmag 8%, Kör alakú gödör 5% |
| Törpváros (16–19) | 18,2 | Folyosócsarnok 25%, Könyvtárcsarnok 20%, Körkönyvtár 18%, Szobros szoba 15%, Tagolt könyvtár 6% |
| Démoni csarnokok (21–24) | 20,5 | Díszfoltos szoba 26%, Romok 22%, Szakadékszoba 20%, Rituális szoba 10%, Koponyás szoba 7% |

## Ami a képeken nem szerepel

- **Kész pályák szobák nélkül:** a 10., 15., 20., 25. és 26. szint. Ezek rögzített arénák, a képen nincs szobakeret.
- **27–30. szint:** üres zsákutca, 49 csempe.
- **Kovács bányája:** 5 szobaosztály (bejárat, kicsi, nagy, óriás, titkos). Külön mellékpályán van.
- **Trezor:** 19 szobaosztály az imp küldetésében, szintén mellékpálya.
- **Imp boltja:** csak a törp király legyőzése után jelenik meg a 20. szinten.
- **Szobrok sora** (`StatueLineRoom`): megvan a forrásban, de a játék csak a belőle származtatott díszsoros szobát használja.
