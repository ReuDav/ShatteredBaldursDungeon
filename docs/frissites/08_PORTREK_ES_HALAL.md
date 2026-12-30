# Élő portrék és halálanimáció

## Élő portré

- Kód: `game/ui/living_portrait.py`, rajzok: `assets/portraits/elo.npz` (a négy festett portré eredeti, 110 × 148 képpontos változata, figura-, arc- és háttérmaszkkal). A főmenü továbbra is a `.jpg` képeket használja.
- Bekötés: `HUD._draw_portrait` → `LivingPortrait.surface(...)`. Ha az `elo.npz` hiányzik, a régi állókép jelenik meg.
- A `Mood` csak figyeli a hőst (élet, hatások, `last_strike_time`, `last_crit_time`, mozgás), a játékszabályokhoz nem nyúl. A két időbélyeget a `CombatEngine` írja be minden találatnál.

| Helyzet | Mi látszik |
|---|---|
| Áll és nem harcol | nézelődik: előbb a szeme mozdul, aztán a feje; pislog, lélegzik |
| Megy | az út felé néz, a feje a lépésekkel mozog |
| Harcol | összehúzott szemöldök, összeszorított fog |
| Kritikus találat | gonosz vigyor 1,5 másodpercig |
| Sebzést kap | fájdalmas arc, vörös villanás |
| 50% élet alatt | karcolások, kócos haj, kilógó tincsek |
| 25% élet alatt | véres arc, lüktető vörös háttér |
| Gyógyul | mosoly, zöld fény |
| Pozitív hatás kezdete | 1,8 másodpercig mosoly, a hatás színében fényhullám és szikrák |
| Szintlépés vagy több Erő | 3,2 másodpercig mosoly, forgó arany sugarak és szikraeső |
| Lángol | ég a haja vagy a csuklyája, kormos az arca |
| Víz eloltotta | 5 másodpercig vizes, folyik róla a víz |
| Halál | hamuvá válik, a nagy koponyája a hamura esik |

Mind a 29 állapothatásnak saját képe van: méreg (zöld fej, buborékok), maró nyálka, vérzés, kábulat, lassulás, gyökér, sántulás, vakság, fagyás (jégtömb), zavartság, pajzs, áldás, gyengülés, csatakiáltás, Kai, vadászjel, halál jele, ellenméreg, csábítás, sietés, láthatatlanság, rettegés, levitáció, elmevízió, bűbáj, növényi gyógyulás, gyökérpáncél, időbuborék. Több hatás egyszerre is látszik. Új hatásnál a `DRAWN` halmazt is bővíteni kell, erre teszt figyel.

**Sebesség:** másodpercenként 12 kép, egy új kép kb. 5–10 ms. Egészséges, hatás nélküli hősnél a kész képek újra felhasználódnak, így szinte ingyen van.

## Halálanimáció

- Kód: `game/render3d/hero_death.py`, indítás: `Game._begin_death_show`, rajzolás: `Renderer3D._append_player`.
- 0,0 mp: a fegyver, páncél, pajzs, sisak, majd a hátizsák tárgyai a környező 8 csempére repülnek. Falra és szakadékba nem eshet semmi.
- 0,5 mp: a hős felemeli a kezét, ránéz, közben elszürkül.
- 1,2 mp: elporlad a keze, aztán a másik karja, a lába, a teste és az arca.
- 3,6 mp: a koponya középre, a hamura esik, pattan egyet, és felénk fordul.
- 4,8 mp: megjelenik a „Meghaltál” képernyő. Az első kattintás vagy az `R` átugorja a jelenetet.
- A kamera közben ráközelít, új játéknál visszaáll a saját nagyításod.
- Csak látvány: a pályára nem kerül valódi zsákmány, a mentést nem érinti. Ankh esetén nem indul el.

Tesztek: `tests/test_living_portrait.py`, `tests/test_hero_death.py`.
