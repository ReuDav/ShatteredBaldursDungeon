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

A legnehezebb a törp város (sok könyvespolc) és a 25. szint (a főellenség és öklei, sok csapda és tárgy). Itt az átlag 55–60 FPS, a zsúfolt pillanatokban viszont 41–48 FPS-ig is visszaeshet.

## Mi lett gyorsabb

- **Sokszögek kötegelve:** a látvány sokszögeit nem Python-ciklus adja át egyenként a pygame-nek, hanem egy folyamatos sor. Pontlista már csak álló kamerához készül.
- **Vetítés:** a hátat fordító lapok az első lépésben kiesnek, a többi számítás csak a maradékon fut.
- **Hős, lények, csapdák, tárgyak, harmatcsepp:** csúcspontjaik numpy-tömbben, egy menetben készülnek. A hős hét testrésze és az összes csapda egy-egy köteg.
- **Lépéskor nincs akadás:** az alapréteg 3×3 csempés darabokban gyorsítótárazott, ezért egy lépés vagy letaposott fűcsomó csak a megváltozott darabokat számolja újra.
- **Előmelegítés:** a szint lényei, a távoli csempék és az égő könyvespolcok a betöltéskor készülnek el, nem az első megpillantáskor.
- **Nagyítás négy szálon:** a kész képet négy vízszintes sávban, egyszerre nagyítja fel, varrat nélkül. Kb. 3 ms helyett 1,6 ms.
- **Tábla csillagai:** csak a tábla által takart képrészlet áll helyre, nem az egész képernyő.

A kép a régivel összevetve öt szinten gyakorlatilag azonos.

## Amit kipróbáltam és elvetettem

- **SDL háromszögrajzolás** egy hívással: lassabb volt (6,7 ms a 4,9 helyett), és több szálon sem gyorsult.
- **Távoli csempék további egyszerűsítése** túlterheléskor: 5–10%-ot hozott, látható minőségromlás árán.

Nagyobb ugrást már csak videókártyás rajzolás vagy lefordított (C, Rust) rajzoló adna; mindkettő új függőség lenne.

## Mérés újra

```bash
python helper/benchmark_walk.py --floors 2,8,18,25 --seconds 5
```
