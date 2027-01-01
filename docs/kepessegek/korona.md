# A Törp Király koronája

A Törp Király a 20. szinten, a halálakor ejti el. Hátizsákból használható, a választás **végleges**, a korona elporlad. A Tengu maszkjával választott alkaszt megmarad.

## Hősi páncél

- A **viselt** páncél alakul át. Megmarad a védelme, a fejlesztése, a bűvölete és az átka is, és nem számít, hogy fejlesztett volt-e.
- A képesség csak akkor működik, ha a hősi páncél rajtad van. A Kensai nem hord páncélt, neki mellénye lesz, és nincs ilyen feltétele.
- Ha másik páncélt veszel fel, a játék megkérdezi, átviszed-e rá a varázst. A régi páncél ekkor elvész.
- A boltos nem veszi meg.

## Kinézet

A négy kaszt páncélja az eredeti játék hősi páncéljait követi, a nyolc alkaszt ezek változatát kapja. Ha a korona után választasz alkasztot, a páncél vele változik.

| Kaszt | Alap | Alkasztok |
| --- | --- | --- |
| Harcos | kék acél, arany vállak | **Gladiátor:** aranyozott mellvért, egy nagy vállvas, bajnoki öv · **Kensai:** ujjatlan piros mellény a csupasz mellkasán, ezüst vállvasak, izmos karok, fekete alkarvédő, sötét nadrág, visszahajtott szárú bakancs |
| Varázsló | hosszú vörös köntös, kék drágakő | **Nekromanta:** sírlila köntös bordákkal és csontvállakkal · **Warlock:** feketevörös köntös izzó rúnákkal, szarvas gallérral |
| Zsivány | szürke zubbony, bíbor kendő | **Bérgyilkos:** fekete-lila, keresztszíjon tőrökkel · **Szabadfutó:** világos pólyák, zöld öv, lobogó sál |
| Kóborló | kékeszöld csuklyás köpeny | **Vadőr:** levelekkel benőtt zöld köpeny, agancsos vállak · **Mesterlövész:** félköpeny, aranykapcsos bőrvért, nyílvesszők az övön |

## Képességek

Mindegyik várakozása 45 másodperc.

| Kaszt | Képesség | Hatás |
| --- | --- | --- |
| Harcos | **Királyi ugrás** | 6 mezőt ugrik; 2,5 mezős körben 3d8 + ERŐ sebzés és 2 mp kábítás. |
| Harcos | **Lökéshullám** | 5 mezős kúpban 4d8 + ERŐ sebzés és 4 mp sántulás. |
| Harcos | **Kitartás** | 4 mp-ig 75%-kal kevesebbet sebződik; aztán 3 ütésben visszaadja a felfogott sebzés felét. |
| Varázsló | **Elemi robbanás** | 4,5 mezős körben 6d6 + INT sebzés, a legjobb pálcája elemével; pálca nélkül tűz. |
| Varázsló | **Vad mágia** | Négy lövés a saját pálcáiból a célra, töltet nélkül. |
| Varázsló | **Térugró jelző** | Jelzőt tesz le. Újra megnyomva visszaugrik hozzá, ha ugyanazon a szinten van. |
| Zsivány | **Füstugrás** | 6 mezőt ugrik; a régi helyén 3 mezőn belül mindenki 5 mp-re megvakul. |
| Zsivány | **Halálítélet** | 8 mp-ig +50% sebzés gyűlik a célpontra, és a végén egyszerre sújt le rá. |
| Zsivány | **Árnymás** | Árnyéka 12 mp-ig vele harcol, a sebzése felével. |
| Kóborló | **Szellempengék** | Három célpontra lő, mindegyikre a fegyvere teljes sebzésével. |
| Kóborló | **A természet ereje** | 10 mp-ig másfélszer gyorsabban mozog és támad. |
| Kóborló | **Szellemsólyom** | 20 mp-ig támad, és 8 mezős körben felfedi a pályát. |

Alapjuk az eredeti játék páncélképességei. Ott a páncél töltődik, itt várakozási idő van.

## Fájlok

| Fájl | Mi van benne |
| --- | --- |
| `game/data/crown.py` | a képességek adatai és szövegei |
| `game/core/crown_powers.py` | a szabályok és a 12 hatás |
| `game/render3d/hero_suits.py` | a korona és a tizenkét hősi ruha modellje |
| `tests/test_kings_crown.py` | tesztek |
