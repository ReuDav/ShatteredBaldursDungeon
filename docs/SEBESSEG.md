# Sebesség

A cél: séta közben se essen a játék 50–60 FPS alá. 60 FPS-hez egy kép legfeljebb 16,7 ms lehet, 50-hez 20 ms.

## Mérés

A hős 5 másodpercig szobáról szobára sétál, a kamera végig mozog, az ellenfelek élnek. Minden képnél a teljes munka számít: játéklogika, 3D, kezelőfelület és nagyítás 1280×720-ról 1920×1080-ra. Gép: AMD Ryzen 7 5825U (laptop), 11-es seed. A mérés képernyő nélküli módban futott, ezért a kijelző frissítésének ideje nincs benne.

| Szint | Középérték előtte | Középérték most | FPS most | Lassú képek (p95) előtte | Lassú képek (p95) most | p99 most |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2. | 16,5 ms | 12,1 ms | 83 | 35,4 ms | 17,1 ms | 18,7 ms |
| 5. | 13,1 ms | 8,7 ms | 115 | 17,1 ms | 10,8 ms | 11,5 ms |
| 8. | 13,6 ms | 11,9 ms | 84 | 17,1 ms | 14,3 ms | 15,5 ms |
| 13. | 16,2 ms | 14,5 ms | 69 | 22,4 ms | 19,4 ms | 21,1 ms |
| 16. | 17,9 ms | 15,1 ms | 66 | 48,0 ms | 20,9 ms | 21,8 ms |
| 18. | 19,1 ms | 16,9 ms | 59 | 43,9 ms | 22,0 ms | 23,7 ms |
| 23. | 14,2 ms | 13,1 ms | 76 | 20,2 ms | 16,9 ms | 19,6 ms |
| 25. | 19,5 ms | 18,0 ms | 56 | 25,1 ms | 24,4 ms | 30,4 ms |

A „p95” azt jelenti, hogy a képek 95%-a ennél gyorsabb. A játék 60 FPS-nél nem megy feljebb, a táblázat a szabadon futó értéket mutatja.

A legnehezebb a törp város (sok könyvespolc) és a 25. szint (sok csapda, lény, tárgy és fény; Yog-Dzewa a 26. szinten van). Itt az átlag 55–60 FPS, a zsúfolt pillanatokban viszont 41–48 FPS-ig is visszaeshet.

## Mind a 26 szint

Egyenként mérve, szintenként 4 másodperc séta, 2026-12-28-i állapot (új csapdák, ládák, páncélos gnoll).

| Szint | Középérték | FPS | Lassú képek (p95) | p99 |
| ---: | ---: | ---: | ---: | ---: |
| 1. | 13,3 ms | 75 | 16,6 ms | 19,3 ms |
| 2. | 14,1 ms | 71 | 20,1 ms | 22,6 ms |
| 3. | 11,3 ms | 88 | 15,3 ms | 18,6 ms |
| 4. | 13,4 ms | 75 | 16,8 ms | 19,6 ms |
| 5. | 9,5 ms | 105 | 11,6 ms | 13,8 ms |
| 6. | 13,5 ms | 74 | 17,0 ms | 18,8 ms |
| 7. | 11,4 ms | 88 | 15,3 ms | 19,5 ms |
| 8. | 11,6 ms | 86 | 14,2 ms | 16,3 ms |
| 9. | 12,1 ms | 83 | 16,4 ms | 17,6 ms |
| 10. | 9,4 ms | 106 | 13,2 ms | 15,7 ms |
| 11. | 11,9 ms | 84 | 16,1 ms | 19,5 ms |
| 12. | 11,7 ms | 85 | 16,2 ms | 18,5 ms |
| 13. | 14,5 ms | 69 | 20,1 ms | 22,4 ms |
| 14. | 12,3 ms | 81 | 16,2 ms | 18,7 ms |
| 15. | 10,8 ms | 93 | 14,7 ms | 17,4 ms |
| 16. | 15,3 ms | 65 | 21,8 ms | 27,2 ms |
| 17. | 13,6 ms | 74 | 19,9 ms | 26,1 ms |
| 18. | 17,2 ms | 58 | 24,1 ms | 26,3 ms |
| 19. | 18,9 ms | 53 | 25,9 ms | 32,0 ms |
| 20. | 14,4 ms | 69 | 18,4 ms | 22,9 ms |
| 21. | 12,9 ms | 78 | 18,4 ms | 20,3 ms |
| 22. | 10,5 ms | 95 | 14,1 ms | 17,4 ms |
| 23. | 13,1 ms | 76 | 17,3 ms | 19,7 ms |
| 24. | 14,4 ms | 69 | 17,7 ms | 20,6 ms |
| 25. | 19,1 ms | 52 | 26,3 ms | 28,9 ms |
| 26. | 12,0 ms | 83 | 19,2 ms | 24,8 ms |

A leglassabb a 25. szint 52 FPS-sel. A zsúfolt pillanatokat a p95 oszlop mutatja: 20 ms alatt 50 FPS felett marad a játék.

## Mi lett gyorsabb

- **Sokszögek kötegelve:** a látvány sokszögeit nem Python-ciklus adja át egyenként a pygame-nek, hanem egy folyamatos sor. Pontlista már csak álló kamerához készül. A látható lények is egyetlen menetben készülnek.
- **Vetítés:** a hátat fordító lapok az első lépésben kiesnek, a többi számítás csak a maradékon fut.
- **Hős, lények, csapdák, tárgyak, harmatcsepp:** csúcspontjaik numpy-tömbben, egy menetben készülnek. A hős hét testrésze és az összes csapda egy-egy köteg.
- **Lépéskor nincs akadás:** az alapréteg 3×3 csempés darabokban gyorsítótárazott, ezért egy lépés vagy letaposott fűcsomó csak a megváltozott darabokat számolja újra.
- **Előmelegítés:** a szint lényei, a régió később megjelenő szörnyei, a távoli csempék és az égő könyvespolcok a betöltéskor készülnek el, nem az első megpillantáskor.
- **Nagyítás négy szálon:** a kész képet négy vízszintes sávban, egyszerre nagyítja fel, varrat nélkül. Kb. 3 ms helyett 1,6 ms.
- **Tábla csillagai:** csak a tábla által takart képrészlet áll helyre, nem az egész képernyő.

A kép a régivel összevetve öt szinten gyakorlatilag azonos.

## 1.6.0: a 25. szint

Séta közben a 25. szinten kb. 1600–1950 mozgó sokszög készült képenként, a 18. szinten csak 270. Kb. 950 közülük semmit sem adott a képhez.

- `_hidden_backs` megjelöli a modell azon részeit, amelyek zártak, vagy csak alul nyitottak, és minden lapjuk kifelé néz. Ezeknek a hátoldala kimarad. A csapdák gyűrűi és tócsái egyetlen vékony lapból állnak, sokszor lefelé fordítva, ezért **a hátoldalukat nem szabad általánosan eldobni**: eltűnnének.
- `SPECK`: az `_add_solid` kihagyja azt a lapot, amelynek a szélessége és magassága együtt legfeljebb 2 képpont. A vetítés után, a megvilágítás előtt dől el.
- Az `_add_solid` laponként is megkaphatja, hogy mi van látótérben (`visible`), így a látható és a homályos dolgok egy hívásban készülnek.

| Felváltva mérve, terhelt gépen | 1.5.0 | Most |
| --- | ---: | ---: |
| 25. szint, álló kamera, középérték | 27,3 ms | 22,7 ms |
| 25. szint, álló kamera, p95 | 37,2 ms | 29,9 ms |
| 25. szint, séta, középérték | kb. 39 ms | kb. 35 ms |

Ezek nem vethetők össze a fenti táblázatokkal, mert a gép közben más programokat is futtatott. A 2., 18. és 26. szinten a különbség a mérési szóráson belül maradt.

## 1.10.0: videókártyás festés és terhelésfigyelő

Felváltva mérve ugyanazon a gépen, séta közben, 1920×1080-ra nagyítva, rejtett ablakban (2026-12-31).

| Szint | FPS (középérték) 1.9.0 | most | Lassú képek (p95) 1.9.0 | most |
| ---: | ---: | ---: | ---: | ---: |
| 2. | 52 | 69 | 39 | 52 |
| 8. | 53 | 68 | 43 | 50 |
| 13. | 57 | 66 | 44 | 48 |
| 16. | 54 | 62 | 43 | 48 |
| 18. | 54 | 71 | 39 | 47 |
| 19. | 58 | 69 | 32 | 42 |
| 21. | 43 | 55 | 35 | 40 |
| 26. | 59 | 65 | 43 | 45 |

A 25. szint most 53 FPS, a lassú képek 41 FPS-esek; a korábbi mérésben a középérték 40 volt.

- `gpu_painter.py`: a sorba rendezett lapokat a pygame-mel együtt szállított SDL egyetlen hívással a videókártyára küldi, majd visszaolvassa a kész képet. Csak a futó játék kapcsolja be (`Game.go_live`). Hiba esetén, vagy ha a processzor gyorsabb, a régi festő dolgozik tovább.
- `load_guard.py`: ha egy kép munkája tartósan 14,5 ms fölött van, lépésenként elhagyja a távoli morzsákat, a sötét emlékek apró lapjait és a távoli csempék faragását; 10,5 ms alatt visszaadja.
- A lények, a hős és a kellékek lapjai végig numpy-tömbök maradnak, nem lesz belőlük Python-lista.
- Terheléskor a nagyítás más szálon fut, amíg a következő kép készül. Ez egy képkockányi (16 ms) késést ad.
- Égő könyvtárban képenként legfeljebb három polc lángja épül újra.

A belső felbontás csökkentése nem segít: a költség a lapok számával nő, nem a képpontokéval.

## Amit kipróbáltam és elvetettem

- **SDL háromszögrajzolás** egy hívással: lassabb volt (6,7 ms a 4,9 helyett), és több szálon sem gyorsult.
- **Távoli csempék további egyszerűsítése** túlterheléskor: 5–10%-ot hozott, látható minőségromlás árán.

Nagyobb ugrást már csak videókártyás rajzolás vagy lefordított (C, Rust) rajzoló adna; mindkettő új függőség lenne.

## Mérés újra

```bash
python helper/benchmark_walk.py --floors 2,8,18,25 --seconds 5
```
