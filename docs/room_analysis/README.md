# Szoba- és nyitottság-elemzés – 1000 seed × 26 mélység

Adathalmaz: `sbd_analysis_output/maps/<seed>/depth_XX.png`, 26000 kép (1000 seed × 26 mélység), 60×44 tile (12 px/tile).

## Módszer

- A tile-rácsot a 1000-seed AI audit paletta-dekódolójával (`helper/ai_audit_1000_seeds.py: read_map_image`) nyertük ki.
- Szobafelismerés: a nem-WALL (kivágott) mező 3×3-as eróziójából kapott magkomponensek; a téglalap-mag bbox ±1 tile-jából áll elő a szoba belseje. A folyosók a szobákon kívüli nyitott mező 4-szomszédos komponensei.
- Kategóriák (top-level): `open_hall` (nyílt/nagy csarnok), `standard`, `corridor`, `water`, `special` (oszlopos / berendezett / speciális: boss, vault, shop, chasm, pillared, trap, treasure, furnished, garden, final_side_chamber).
- `open_hall` küszöb: alapterület ≥ 64 tile (≥8×8), járható arány ≥ 70%, szakadék ≤ 8%, akadály (oszlop/szobor/törmelék) ≤ 10%, víz < 15%.
- `water`: víz ≥ 3 tile és ≥ 15% szobaterület. `special/chasm`: szakadék ≥ 3 tile és ≥ 12%. `special/pillared`: ≥1 PILLAR tile. `special/trap`: ≥2 csapda marker; `treasure`: ≥2 láda marker; `furnished`: ≥4 dekor marker és ≥10% sűrűség; `garden`: ≥8 fű marker és ≥25% sűrűség.
- Régiók: Sewers 1–5, Prison 6–10, Caves 11–15, City (dwarven) 16–20, Halls (hell) 21–25, Final 26. A City/Halls elnevezés a kért régióneveket követi (`dwarven`→City, `hell`→Halls).
- A megoszlásoknál a minta = szoba vagy folyosó-szegmens; a `share_of_rooms_pct` csak a szobákra, a `floor_incidence_pct` a szintet tartalmazó szintek arányára vonatkozik. Egy folyosó-szegmens a szobákon kívüli nyitott mező összefüggő komponense (elágazásnál több folyosó is összeolvadhat egy mintába).

## Fő eredmények

- Összes minta: 421413 (334994 szoba, 86419 folyosó-szegmens).

| Kategória | Darab | Minta-arány | Szoba-arány | Szint-előfordulás | Terület átlag | Medián | p90 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| open_hall (nyílt / nagy csarnok) | 4854 | 1.1% | 1.4% | 10.2% | 71.71 | 70.0 | 80.0 | 180.0 |
| standard (standard szoba) | 64287 | 15.3% | 19.2% | 91.0% | 28.68 | 25.0 | 42.0 | 72.0 |
| corridor (folyosó / járat) | 86419 | 20.5% | – | 100.0% | 56.22 | 11.0 | 212.0 | 409.0 |
| water (vizes / elárasztott szoba) | 145575 | 34.5% | 43.5% | 89.3% | 34.52 | 25.0 | 63.0 | 180.0 |
| special (oszlopos / berendezett / speciális) | 120278 | 28.5% | 35.9% | 96.2% | 49.14 | 25.0 | 56.0 | 1320.0 |

### Régiós eloszlás (kategóriák)

| Régió | Kategória | Darab | Minta % | Szoba % | Szint-előfordulás % | Átlag | Medián | p90 | Max | Multi-kijárat % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sewers | open_hall | 3278 | 4.3% | 6.2% | 46.3% | 74.86 | 72.0 | 81.0 | 180.0 | 19.4% |
| Sewers | standard | 5998 | 7.8% | 11.4% | 80.3% | 47.98 | 49.0 | 60.0 | 72.0 | 14.1% |
| Sewers | corridor | 23939 | 31.3% | – | 100.0% | 22.25 | 10.0 | 68.0 | 205.0 | 0.0% |
| Sewers | water | 35543 | 46.5% | 67.6% | 100.0% | 55.69 | 56.0 | 72.0 | 180.0 | 3.5% |
| Sewers | special | 7757 | 10.1% | 14.8% | 85.0% | 65.38 | 48.0 | 195.0 | 195.0 | 2.0% |
| Prison | open_hall | 546 | 0.8% | 1.0% | 3.0% | 67.36 | 64.0 | 81.0 | 81.0 | 6.8% |
| Prison | standard | 11780 | 17.6% | 22.1% | 96.6% | 28.84 | 30.0 | 30.0 | 50.0 | 3.3% |
| Prison | corridor | 13400 | 20.1% | – | 100.0% | 63.08 | 22.0 | 190.0 | 297.0 | 0.0% |
| Prison | water | 27325 | 40.9% | 51.2% | 82.0% | 31.59 | 30.0 | 30.0 | 81.0 | 0.3% |
| Prison | special | 13710 | 20.5% | 25.7% | 96.1% | 49.17 | 30.0 | 88.0 | 225.0 | 0.6% |
| Caves | open_hall | 158 | 0.2% | 0.2% | 1.1% | 64.0 | 64.0 | 64.0 | 64.0 | 18.4% |
| Caves | standard | 10574 | 12.1% | 14.6% | 98.7% | 26.59 | 25.0 | 25.0 | 55.0 | 4.3% |
| Caves | corridor | 15221 | 17.4% | – | 100.0% | 73.13 | 16.0 | 251.0 | 386.0 | 0.0% |
| Caves | water | 25329 | 29.0% | 35.1% | 99.9% | 26.26 | 25.0 | 25.0 | 64.0 | 0.8% |
| Caves | special | 36157 | 41.4% | 50.1% | 100.0% | 37.33 | 25.0 | 42.0 | 361.0 | 0.7% |
| City | open_hall | 450 | 0.5% | 0.7% | 1.5% | 64.0 | 64.0 | 64.0 | 64.0 | 12.9% |
| City | standard | 17227 | 20.7% | 25.1% | 98.5% | 25.98 | 25.0 | 25.0 | 50.0 | 2.8% |
| City | corridor | 14705 | 17.7% | – | 100.0% | 72.74 | 18.0 | 238.6 | 364.0 | 0.0% |
| City | water | 27812 | 33.4% | 40.6% | 82.3% | 26.48 | 25.0 | 25.0 | 64.0 | 0.5% |
| City | special | 23006 | 27.6% | 33.6% | 99.4% | 40.21 | 25.0 | 42.0 | 289.0 | 0.6% |
| Halls | open_hall | 422 | 0.4% | 0.5% | 1.1% | 64.0 | 64.0 | 64.0 | 64.0 | 17.3% |
| Halls | standard | 18708 | 19.0% | 22.4% | 98.9% | 26.05 | 25.0 | 25.0 | 49.0 | 2.6% |
| Halls | corridor | 15154 | 15.4% | – | 100.0% | 85.24 | 19.0 | 268.0 | 409.0 | 0.0% |
| Halls | water | 29566 | 30.0% | 35.5% | 100.0% | 26.42 | 25.0 | 25.0 | 64.0 | 0.7% |
| Halls | special | 34648 | 35.2% | 41.6% | 99.8% | 27.6 | 25.0 | 30.0 | 88.0 | 0.2% |
| Final (26) | corridor | 4000 | 44.4% | – | 100.0% | 1.5 | 1.5 | 2.0 | 2.0 | 0.0% |
| Final (26) | special | 5000 | 55.6% | 100.0% | 100.0% | 299.6 | 48.0 | 1320.0 | 1320.0 | 20.0% |

### Régiós nyitottsági és fal-metrikák (szintenkénti átlag)

| Régió | Szintek | Szobák/szint | Szoba átlag | Medián | p90 | Max | Nem-boss medián | Nem-boss p90 | Nyitott mező (nem-WALL) % | Járható/fal arány | Belső elválasztó fal sűrűség % | Belső fal arány % | Folyosó / nyitott % | Oszlop/szint | Több-kijáratos szoba % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sewers | 5000 | 10.52 | 57.43 | 56.0 | 72.0 | 195.0 | 56.0 | 72.0 | 27.0% | 0.37 | 16.0% | 71.0% | 16.0% | 6.29 | 5.0% |
| Prison | 5000 | 10.67 | 35.87 | 30.0 | 42.0 | 225.0 | 30.0 | 30.0 | 21.0% | 0.26 | 15.0% | 77.0% | 31.0% | 1.93 | 1.0% |
| Caves | 5000 | 14.44 | 31.93 | 25.0 | 30.0 | 361.0 | 25.0 | 25.0 | 26.0% | 0.33 | 18.0% | 72.0% | 33.0% | 1.77 | 1.0% |
| City | 5000 | 13.70 | 31.21 | 25.0 | 30.0 | 289.0 | 25.0 | 25.0 | 24.0% | 0.31 | 17.0% | 74.0% | 34.0% | 3.41 | 1.0% |
| Halls | 5000 | 16.67 | 27.02 | 25.0 | 25.0 | 88.0 | 25.0 | 25.0 | 27.0% | 0.36 | 20.0% | 71.0% | 37.0% | 0.18 | 1.0% |
| Final (26) | 1000 | 5.00 | 299.6 | 48.0 | 1320.0 | 1320.0 | 0.0 | 0.0 | 57.0% | 1.32 | 8.0% | 38.0% | 0.0% | 0.00 | 20.0% |

### Régiós altípusok (fő kategórián belül)

| Régió | Altípus | Darab | Minta % | Szint-előfordulás % | Átlag | Medián | p90 | Max |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sewers | flooded | 35543 | 46.5% | 100.0% | 55.69 | 56.0 | 72.0 | 180.0 |
| Sewers | corridor | 11390 | 14.9% | 100.0% | 10.4 | 3.0 | 27.0 | 142.0 |
| Sewers | corridor_door | 6549 | 8.6% | 86.6% | 36.72 | 18.0 | 105.0 | 205.0 |
| Sewers | corridor_water | 6000 | 7.8% | 76.3% | 28.95 | 21.0 | 66.0 | 113.0 |
| Sewers | plain | 5998 | 7.8% | 80.3% | 47.98 | 49.0 | 60.0 | 72.0 |
| Sewers | vault | 2502 | 3.3% | 50.0% | 36.89 | 42.0 | 42.0 | 42.0 |
| Sewers | open_hall_pillared | 1659 | 2.2% | 26.4% | 74.88 | 72.0 | 81.0 | 180.0 |
| Sewers | pillared | 1214 | 1.6% | 21.1% | 62.33 | 63.0 | 72.0 | 108.0 |
| Sewers | chasm | 1093 | 1.4% | 19.2% | 52.43 | 49.0 | 63.0 | 80.0 |
| Sewers | boss_goo | 1000 | 1.3% | 20.0% | 195.0 | 195.0 | 195.0 | 195.0 |
| Sewers | open_hall | 983 | 1.3% | 19.3% | 73.58 | 72.0 | 80.0 | 140.0 |
| Sewers | furnished | 950 | 1.2% | 18.0% | 43.55 | 48.0 | 56.0 | 60.0 |
| Sewers | open_hall_multi_exit | 636 | 0.8% | 12.3% | 76.77 | 72.0 | 96.0 | 168.0 |
| Sewers | trap | 404 | 0.5% | 7.8% | 44.91 | 48.0 | 56.0 | 60.0 |
| Sewers | garden | 318 | 0.4% | 6.3% | 49.08 | 49.0 | 60.0 | 63.0 |
| Sewers | treasure | 276 | 0.4% | 5.4% | 42.71 | 48.0 | 60.0 | 63.0 |
| Prison | flooded | 27325 | 40.9% | 82.0% | 31.59 | 30.0 | 30.0 | 81.0 |
| Prison | plain | 11780 | 17.6% | 96.6% | 28.84 | 30.0 | 30.0 | 50.0 |
| Prison | corridor_door | 8391 | 12.6% | 100.0% | 86.78 | 73.0 | 206.0 | 297.0 |
| Prison | corridor | 5009 | 7.5% | 100.0% | 23.37 | 10.0 | 65.0 | 250.0 |
| Prison | chasm | 4261 | 6.4% | 52.6% | 30.32 | 30.0 | 30.0 | 81.0 |
| Prison | vault | 2191 | 3.3% | 43.8% | 36.82 | 42.0 | 42.0 | 42.0 |
| Prison | garden | 2056 | 3.1% | 33.6% | 30.06 | 30.0 | 30.0 | 49.0 |
| Prison | furnished | 1710 | 2.6% | 30.2% | 28.62 | 30.0 | 30.0 | 49.0 |
| Prison | trap | 1036 | 1.6% | 19.3% | 28.94 | 30.0 | 30.0 | 49.0 |
| Prison | boss_tengu | 1000 | 1.5% | 20.0% | 225.0 | 225.0 | 225.0 | 225.0 |
| Prison | shop | 1000 | 1.5% | 20.0% | 85.1 | 88.0 | 88.0 | 88.0 |
| Prison | treasure | 441 | 0.7% | 8.8% | 28.32 | 30.0 | 30.0 | 49.0 |
| Prison | open_hall | 268 | 0.4% | 3.0% | 67.36 | 64.0 | 81.0 | 81.0 |
| Prison | open_hall_pillared | 241 | 0.4% | 2.3% | 67.17 | 64.0 | 81.0 | 81.0 |
| Prison | open_hall_multi_exit | 37 | 0.1% | 0.7% | 68.59 | 64.0 | 81.0 | 81.0 |
| Prison | pillared | 15 | 0.0% | 0.3% | 66.27 | 64.0 | 74.2 | 81.0 |
| Caves | chasm | 28252 | 32.3% | 80.0% | 25.97 | 25.0 | 25.0 | 64.0 |
| Caves | flooded | 25329 | 29.0% | 99.9% | 26.26 | 25.0 | 25.0 | 64.0 |
| Caves | plain | 10574 | 12.1% | 98.7% | 26.59 | 25.0 | 25.0 | 55.0 |
| Caves | corridor_door | 8245 | 9.4% | 100.0% | 115.75 | 89.0 | 274.0 | 386.0 |
| Caves | corridor | 6976 | 8.0% | 100.0% | 22.76 | 7.0 | 65.0 | 347.0 |
| Caves | vault | 2259 | 2.6% | 45.2% | 34.39 | 30.0 | 42.0 | 42.0 |
| Caves | furnished | 1636 | 1.9% | 28.9% | 25.79 | 25.0 | 25.0 | 49.0 |
| Caves | boss_dm300 | 1000 | 1.1% | 20.0% | 361.0 | 361.0 | 361.0 | 361.0 |
| Caves | shop | 1000 | 1.1% | 20.0% | 82.58 | 88.0 | 88.0 | 88.0 |
| Caves | trap | 760 | 0.9% | 15.0% | 25.17 | 25.0 | 25.0 | 49.0 |
| Caves | garden | 633 | 0.7% | 12.1% | 25.42 | 25.0 | 25.0 | 49.0 |
| Caves | treasure | 578 | 0.7% | 11.4% | 25.54 | 25.0 | 25.0 | 49.0 |
| Caves | open_hall | 92 | 0.1% | 1.1% | 64.0 | 64.0 | 64.0 | 64.0 |
| Caves | pillared | 39 | 0.0% | 0.6% | 64.0 | 64.0 | 64.0 | 64.0 |
| Caves | open_hall_pillared | 37 | 0.0% | 0.6% | 64.0 | 64.0 | 64.0 | 64.0 |
| Caves | open_hall_multi_exit | 29 | 0.0% | 0.5% | 64.0 | 64.0 | 64.0 | 64.0 |
| City | flooded | 27812 | 33.4% | 82.3% | 26.48 | 25.0 | 25.0 | 64.0 |
| City | plain | 17227 | 20.7% | 98.5% | 25.98 | 25.0 | 25.0 | 50.0 |
| City | chasm | 12147 | 14.6% | 76.0% | 25.1 | 25.0 | 25.0 | 64.0 |
| City | corridor_door | 8302 | 10.0% | 100.0% | 111.03 | 93.0 | 260.0 | 364.0 |
| City | corridor | 6403 | 7.7% | 100.0% | 23.09 | 8.0 | 64.0 | 310.0 |
| City | vault | 2265 | 2.7% | 45.3% | 34.82 | 30.0 | 42.0 | 42.0 |
| City | garden | 2142 | 2.6% | 35.5% | 25.2 | 25.0 | 25.0 | 49.0 |
| City | furnished | 2140 | 2.6% | 35.0% | 25.73 | 25.0 | 25.0 | 49.0 |
| City | trap | 1415 | 1.7% | 26.3% | 25.33 | 25.0 | 25.0 | 49.0 |
| City | boss_dwarf_king | 1000 | 1.2% | 20.0% | 289.0 | 289.0 | 289.0 | 289.0 |
| City | shop | 1000 | 1.2% | 20.0% | 84.1 | 88.0 | 88.0 | 88.0 |
| City | treasure | 887 | 1.1% | 16.1% | 25.49 | 25.0 | 25.0 | 49.0 |
| City | open_hall_pillared | 265 | 0.3% | 1.5% | 64.0 | 64.0 | 64.0 | 64.0 |
| City | open_hall | 127 | 0.1% | 1.5% | 64.0 | 64.0 | 64.0 | 64.0 |
| City | open_hall_multi_exit | 58 | 0.1% | 0.8% | 64.0 | 64.0 | 64.0 | 64.0 |
| City | pillared | 10 | 0.0% | 0.2% | 64.0 | 64.0 | 64.0 | 64.0 |
| Halls | flooded | 29566 | 30.0% | 100.0% | 26.42 | 25.0 | 25.0 | 64.0 |
| Halls | chasm | 24113 | 24.5% | 97.2% | 25.18 | 25.0 | 25.0 | 64.0 |
| Halls | plain | 18708 | 19.0% | 98.9% | 26.05 | 25.0 | 25.0 | 49.0 |
| Halls | corridor_door | 8135 | 8.3% | 100.0% | 135.6 | 136.0 | 289.0 | 409.0 |
| Halls | corridor | 7019 | 7.1% | 100.0% | 26.88 | 9.0 | 76.0 | 338.0 |
| Halls | furnished | 2308 | 2.3% | 37.5% | 27.26 | 25.0 | 36.0 | 49.0 |
| Halls | vault | 2271 | 2.3% | 45.4% | 33.51 | 30.0 | 42.0 | 42.0 |
| Halls | garden | 1827 | 1.9% | 31.9% | 25.34 | 25.0 | 25.0 | 49.0 |
| Halls | trap | 1613 | 1.6% | 27.3% | 26.03 | 25.0 | 25.0 | 49.0 |
| Halls | treasure | 1495 | 1.5% | 27.6% | 25.8 | 25.0 | 25.0 | 49.0 |
| Halls | shop | 1000 | 1.0% | 20.0% | 81.92 | 88.0 | 88.0 | 88.0 |
| Halls | open_hall_pillared | 248 | 0.2% | 1.0% | 64.0 | 64.0 | 64.0 | 64.0 |
| Halls | open_hall | 101 | 0.1% | 1.0% | 64.0 | 64.0 | 64.0 | 64.0 |
| Halls | open_hall_multi_exit | 73 | 0.1% | 0.8% | 64.0 | 64.0 | 64.0 | 64.0 |
| Halls | pillared | 21 | 0.0% | 0.3% | 64.0 | 64.0 | 64.0 | 64.0 |
| Final (26) | final_side_chamber | 4000 | 44.4% | 100.0% | 44.5 | 41.5 | 60.0 | 60.0 |
| Final (26) | corridor | 3000 | 33.3% | 100.0% | 1.67 | 2.0 | 2.0 | 2.0 |
| Final (26) | boss_final_yog | 1000 | 11.1% | 100.0% | 1320.0 | 1320.0 | 1320.0 | 1320.0 |
| Final (26) | corridor_door | 1000 | 11.1% | 100.0% | 1.0 | 1.0 | 1.0 | 1.0 |

### Mélységenkénti kategória-eloszlás (darab / minta %)

| Mélység | Régió | Szobák | Nyitott csarnok | Standard | Folyosó | Vizes | Speciális | Nyitott mező % | Belső fal sűrűség % | Folyosó/nyitott % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Sewers | 11500 | 828 / 4.9% | 1295 / 7.6% | 5450 / 32.1% | 7890 / 46.5% | 1487 / 8.8% | 30.0% | 17.0% | 14.0% |
| 2 | Sewers | 11471 | 821 / 4.9% | 1262 / 7.5% | 5295 / 31.6% | 7924 / 47.3% | 1464 / 8.7% | 29.0% | 17.0% | 14.0% |
| 3 | Sewers | 11484 | 785 / 4.7% | 1272 / 7.5% | 5389 / 31.9% | 8021 / 47.5% | 1406 / 8.3% | 30.0% | 17.0% | 14.0% |
| 4 | Sewers | 11503 | 844 / 5.0% | 1307 / 7.8% | 5244 / 31.3% | 7879 / 47.0% | 1473 / 8.8% | 30.0% | 17.0% | 14.0% |
| 5 | Sewers | 6618 | 0 / 0.0% | 862 / 9.4% | 2561 / 27.9% | 3829 / 41.7% | 1927 / 21.0% | 17.0% | 10.0% | 21.0% |
| 6 | Prison | 12211 | 182 / 1.2% | 1944 / 12.5% | 3395 / 21.8% | 6895 / 44.2% | 3190 / 20.4% | 24.0% | 17.0% | 30.0% |
| 7 | Prison | 11504 | 132 / 0.9% | 1962 / 14.1% | 2455 / 17.6% | 6507 / 46.6% | 2903 / 20.8% | 21.0% | 16.0% | 34.0% |
| 8 | Prison | 11449 | 131 / 0.9% | 2084 / 15.0% | 2422 / 17.5% | 6571 / 47.4% | 2663 / 19.2% | 21.0% | 16.0% | 35.0% |
| 9 | Prison | 11523 | 101 / 0.7% | 1957 / 13.9% | 2558 / 18.2% | 6979 / 49.6% | 2486 / 17.6% | 21.0% | 16.0% | 34.0% |
| 10 | Prison | 6674 | 0 / 0.0% | 3833 / 41.5% | 2570 / 27.8% | 373 / 4.0% | 2468 / 26.7% | 18.0% | 10.0% | 19.0% |
| 11 | Caves | 16380 | 52 / 0.3% | 2006 / 10.0% | 3710 / 18.5% | 5515 / 27.4% | 8807 / 43.8% | 28.0% | 20.0% | 34.0% |
| 12 | Caves | 15606 | 40 / 0.2% | 1994 / 10.9% | 2683 / 14.7% | 5662 / 31.0% | 7910 / 43.2% | 25.0% | 19.0% | 38.0% |
| 13 | Caves | 15652 | 44 / 0.2% | 2166 / 11.8% | 2747 / 14.9% | 4839 / 26.3% | 8603 / 46.8% | 25.0% | 19.0% | 38.0% |
| 14 | Caves | 15571 | 22 / 0.1% | 1995 / 10.9% | 2667 / 14.6% | 4733 / 25.9% | 8821 / 48.4% | 25.0% | 19.0% | 38.0% |
| 15 | Caves | 9009 | 0 / 0.0% | 2413 / 19.4% | 3414 / 27.5% | 4580 / 36.9% | 2016 / 16.2% | 26.0% | 13.0% | 16.0% |
| 16 | City | 15424 | 131 / 0.7% | 3227 / 17.0% | 3591 / 18.9% | 6932 / 36.5% | 5134 / 27.0% | 27.0% | 19.0% | 34.0% |
| 17 | City | 14738 | 67 / 0.4% | 2878 / 16.5% | 2692 / 15.4% | 6669 / 38.3% | 5124 / 29.4% | 24.0% | 18.0% | 38.0% |
| 18 | City | 14711 | 149 / 0.9% | 2658 / 15.3% | 2625 / 15.1% | 6980 / 40.3% | 4924 / 28.4% | 24.0% | 18.0% | 38.0% |
| 19 | City | 14693 | 103 / 0.6% | 2926 / 16.9% | 2594 / 15.0% | 6580 / 38.1% | 5084 / 29.4% | 24.0% | 18.0% | 38.0% |
| 20 | City | 8929 | 0 / 0.0% | 5538 / 45.6% | 3203 / 26.4% | 651 / 5.4% | 2740 / 22.6% | 23.0% | 13.0% | 19.0% |
| 21 | Halls | 17253 | 101 / 0.5% | 4042 / 19.1% | 3933 / 18.6% | 5647 / 26.6% | 7463 / 35.2% | 29.0% | 20.0% | 34.0% |
| 22 | Halls | 16536 | 103 / 0.5% | 3618 / 18.6% | 2921 / 15.0% | 6254 / 32.1% | 6561 / 33.7% | 26.0% | 19.0% | 37.0% |
| 23 | Halls | 16529 | 74 / 0.4% | 4023 / 20.8% | 2840 / 14.7% | 5735 / 29.6% | 6697 / 34.6% | 26.0% | 20.0% | 37.0% |
| 24 | Halls | 16511 | 72 / 0.4% | 3559 / 18.4% | 2793 / 14.5% | 5696 / 29.5% | 7184 / 37.2% | 26.0% | 19.0% | 38.0% |
| 25 | Halls | 16515 | 72 / 0.4% | 3466 / 18.1% | 2667 / 13.9% | 6234 / 32.5% | 6743 / 35.1% | 26.0% | 20.0% | 38.0% |
| 26 | Final (26) | 5000 | 0 / 0.0% | 0 / 0.0% | 4000 / 44.4% | 0 / 0.0% | 5000 / 55.6% | 57.0% | 8.0% | 0.0% |

### Mélységenkénti szoba-alapterület és nyitottság

| Mélység | Régió | Szobák/szint | Szoba átlag | Medián | p90 | Max | Nem-boss max | ≥48 tile szoba % | ≥64 tile szoba % | ≥80 tile szoba % | Nem-WALL % | Járható/fal | Elválasztó fal % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Sewers | 11.50 | 58.45 | 56.0 | 72.0 | 154.0 | 77.5 | 85.7% | 30.1% | 9.4% | 30.0% | 0.41 | 17.0% |
| 2 | Sewers | 11.47 | 57.98 | 56.0 | 72.0 | 180.0 | 76.6 | 85.4% | 28.2% | 8.0% | 29.0% | 0.41 | 17.0% |
| 3 | Sewers | 11.48 | 58.26 | 56.0 | 72.0 | 180.0 | 77.2 | 85.4% | 29.4% | 8.9% | 30.0% | 0.41 | 17.0% |
| 4 | Sewers | 11.50 | 58.17 | 56.0 | 72.0 | 154.0 | 77.2 | 85.5% | 29.1% | 8.8% | 30.0% | 0.41 | 17.0% |
| 5 | Sewers | 6.62 | 52.02 | 25.0 | 195.0 | 195.0 | 33.0 | 15.2% | 15.1% | 15.1% | 17.0% | 0.20 | 10.0% |
| 6 | Prison | 12.21 | 36.42 | 30.0 | 64.0 | 88.0 | 85.2 | 13.3% | 11.7% | 8.3% | 24.0% | 0.31 | 17.0% |
| 7 | Prison | 11.50 | 31.74 | 30.0 | 30.0 | 81.0 | 35.0 | 4.2% | 3.6% | 0.5% | 21.0% | 0.26 | 16.0% |
| 8 | Prison | 11.45 | 31.65 | 30.0 | 30.0 | 81.0 | 34.6 | 4.3% | 3.2% | 0.5% | 21.0% | 0.26 | 16.0% |
| 9 | Prison | 11.52 | 31.67 | 30.0 | 30.0 | 81.0 | 34.7 | 4.6% | 2.7% | 0.6% | 21.0% | 0.26 | 16.0% |
| 10 | Prison | 6.67 | 56.44 | 25.0 | 225.0 | 225.0 | 33.7 | 15.3% | 15.0% | 15.0% | 18.0% | 0.21 | 10.0% |
| 11 | Caves | 16.38 | 29.78 | 25.0 | 36.0 | 88.0 | 82.6 | 9.4% | 6.2% | 4.8% | 28.0% | 0.37 | 20.0% |
| 12 | Caves | 15.61 | 26.57 | 25.0 | 25.0 | 64.0 | 30.9 | 3.7% | 1.4% | 0.0% | 25.0% | 0.32 | 19.0% |
| 13 | Caves | 15.65 | 26.69 | 25.0 | 25.0 | 64.0 | 30.9 | 4.4% | 1.4% | 0.0% | 25.0% | 0.32 | 19.0% |
| 14 | Caves | 15.57 | 26.3 | 25.0 | 25.0 | 64.0 | 30.6 | 3.0% | 0.8% | 0.0% | 25.0% | 0.31 | 19.0% |
| 15 | Caves | 9.01 | 64.01 | 25.0 | 361.0 | 361.0 | 37.7 | 11.4% | 11.1% | 11.1% | 26.0% | 0.34 | 13.0% |
| 16 | City | 15.42 | 30.12 | 25.0 | 49.0 | 88.0 | 84.1 | 10.0% | 7.5% | 5.5% | 27.0% | 0.35 | 19.0% |
| 17 | City | 14.74 | 26.32 | 25.0 | 25.0 | 64.0 | 30.9 | 3.3% | 1.1% | 0.0% | 24.0% | 0.30 | 18.0% |
| 18 | City | 14.71 | 26.79 | 25.0 | 25.0 | 64.0 | 31.4 | 4.5% | 2.4% | 0.0% | 24.0% | 0.31 | 18.0% |
| 19 | City | 14.69 | 26.57 | 25.0 | 25.0 | 64.0 | 30.7 | 3.8% | 1.7% | 0.0% | 24.0% | 0.30 | 18.0% |
| 20 | City | 8.93 | 56.11 | 25.0 | 289.0 | 289.0 | 36.5 | 11.4% | 11.2% | 11.2% | 23.0% | 0.30 | 13.0% |
| 21 | Halls | 17.25 | 29.52 | 25.0 | 36.0 | 88.0 | 81.9 | 8.9% | 5.6% | 4.4% | 29.0% | 0.39 | 20.0% |
| 22 | Halls | 16.54 | 26.58 | 25.0 | 25.0 | 64.0 | 30.9 | 3.8% | 1.2% | 0.0% | 26.0% | 0.35 | 19.0% |
| 23 | Halls | 16.53 | 26.5 | 25.0 | 25.0 | 64.0 | 30.5 | 3.6% | 0.9% | 0.0% | 26.0% | 0.35 | 20.0% |
| 24 | Halls | 16.51 | 26.25 | 25.0 | 25.0 | 64.0 | 30.3 | 3.0% | 0.8% | 0.0% | 26.0% | 0.34 | 19.0% |
| 25 | Halls | 16.52 | 26.12 | 25.0 | 25.0 | 64.0 | 30.2 | 2.1% | 0.9% | 0.0% | 26.0% | 0.34 | 20.0% |
| 26 | Final (26) | 5.00 | 299.6 | 48.0 | 1320.0 | 1320.0 | 0.0 | 60.0% | 20.0% | 20.0% | 57.0% | 1.32 | 8.0% |

## Jellemző seed-példák

| Típus | Régió | Seed | Mélység | Fontos metrika | Érték | Megjegyzés |
|---|---|---:|---|---|---:|---|
| tightest_floor | Sewers | 469 | depth_05 | open_ratio_pct | 13.1061 | rooms=6, corridor=7.5% open, open_ratio=13.1%, max_nonboss=25, multi_exit=0%; cats=[open_hall:0, standard:0, corridor:4, water:4, special:2] |
| most_open_floor | Sewers | 638 | depth_02 | open_ratio_pct | 49.1667 | rooms=11, corridor=5.2% open, open_ratio=49.2%, max_nonboss=168, multi_exit=9%; cats=[open_hall:4, standard:0, corridor:8, water:6, special:1] |
| largest_regular_room_floor | Sewers | 116 | depth_02 | open_ratio_pct | 45.9848 | rooms=11, corridor=1.6% open, open_ratio=46.0%, max_nonboss=180, multi_exit=18%; cats=[open_hall:5, standard:0, corridor:10, water:5, special:1] |
| most_multi_exit_floor | Sewers | 35 | depth_04 | open_ratio_pct | 38.0682 | rooms=10, corridor=3.4% open, open_ratio=38.1%, max_nonboss=126, multi_exit=40%; cats=[open_hall:4, standard:0, corridor:9, water:6, special:0] |
| typical_floor | Sewers | 188 | depth_04 | open_ratio_pct | 26.8939 | rooms=10, corridor=16.8% open, open_ratio=26.9%, max_nonboss=72, multi_exit=0%; cats=[open_hall:1, standard:1, corridor:2, water:5, special:3] |
| tightest_floor | Prison | 428 | depth_10 | open_ratio_pct | 13.9773 | rooms=6, corridor=5.1% open, open_ratio=14.0%, max_nonboss=25, multi_exit=17%; cats=[open_hall:0, standard:4, corridor:4, water:0, special:2] |
| most_open_floor | Prison | 444 | depth_06 | open_ratio_pct | 43.6742 | rooms=13, corridor=12.5% open, open_ratio=43.7%, max_nonboss=88, multi_exit=0%; cats=[open_hall:3, standard:0, corridor:6, water:8, special:2] |
| largest_regular_room_floor | Prison | 1 | depth_06 | open_ratio_pct | 23.9394 | rooms=12, corridor=33.9% open, open_ratio=23.9%, max_nonboss=88, multi_exit=0%; cats=[open_hall:0, standard:2, corridor:2, water:7, special:3] |
| most_multi_exit_floor | Prison | 63 | depth_10 | open_ratio_pct | 15.6439 | rooms=7, corridor=3.6% open, open_ratio=15.6%, max_nonboss=48, multi_exit=29%; cats=[open_hall:0, standard:2, corridor:6, water:4, special:1] |
| typical_floor | Prison | 6 | depth_08 | open_ratio_pct | 20.9091 | rooms=13, corridor=27.2% open, open_ratio=20.9%, max_nonboss=42, multi_exit=0%; cats=[open_hall:0, standard:2, corridor:4, water:10, special:1] |
| tightest_floor | Caves | 168 | depth_13 | open_ratio_pct | 18.75 | rooms=14, corridor=29.3% open, open_ratio=18.8%, max_nonboss=25, multi_exit=0%; cats=[open_hall:0, standard:3, corridor:5, water:4, special:7] |
| most_open_floor | Caves | 338 | depth_11 | open_ratio_pct | 47.4242 | rooms=18, corridor=8.8% open, open_ratio=47.4%, max_nonboss=88, multi_exit=17%; cats=[open_hall:3, standard:0, corridor:13, water:8, special:7] |
| largest_regular_room_floor | Caves | 1 | depth_11 | open_ratio_pct | 28.8258 | rooms=16, corridor=39.2% open, open_ratio=28.8%, max_nonboss=88, multi_exit=0%; cats=[open_hall:0, standard:2, corridor:2, water:6, special:8] |
| most_multi_exit_floor | Caves | 104 | depth_11 | open_ratio_pct | 41.4015 | rooms=16, corridor=4.1% open, open_ratio=41.4%, max_nonboss=88, multi_exit=31%; cats=[open_hall:4, standard:0, corridor:15, water:5, special:7] |
| typical_floor | Caves | 30 | depth_11 | open_ratio_pct | 25.9091 | rooms=16, corridor=32.3% open, open_ratio=25.9%, max_nonboss=88, multi_exit=0%; cats=[open_hall:0, standard:2, corridor:5, water:6, special:8] |
| tightest_floor | City | 829 | depth_17 | open_ratio_pct | 18.1439 | rooms=14, corridor=26.9% open, open_ratio=18.1%, max_nonboss=25, multi_exit=7%; cats=[open_hall:0, standard:2, corridor:6, water:5, special:7] |
| most_open_floor | City | 117 | depth_17 | open_ratio_pct | 43.447 | rooms=16, corridor=13.7% open, open_ratio=43.4%, max_nonboss=64, multi_exit=6%; cats=[open_hall:7, standard:0, corridor:6, water:8, special:1] |
| largest_regular_room_floor | City | 2 | depth_16 | open_ratio_pct | 26.4015 | rooms=15, corridor=37.2% open, open_ratio=26.4%, max_nonboss=88, multi_exit=0%; cats=[open_hall:0, standard:4, corridor:5, water:9, special:2] |
| most_multi_exit_floor | City | 346 | depth_20 | open_ratio_pct | 24.0152 | rooms=10, corridor=15.0% open, open_ratio=24.0%, max_nonboss=45, multi_exit=30%; cats=[open_hall:0, standard:8, corridor:8, water:0, special:2] |
| typical_floor | City | 55 | depth_20 | open_ratio_pct | 24.3182 | rooms=10, corridor=16.8% open, open_ratio=24.3%, max_nonboss=45, multi_exit=0%; cats=[open_hall:0, standard:5, corridor:4, water:0, special:5] |
| tightest_floor | Halls | 107 | depth_24 | open_ratio_pct | 19.6212 | rooms=16, corridor=22.8% open, open_ratio=19.6%, max_nonboss=25, multi_exit=0%; cats=[open_hall:0, standard:4, corridor:5, water:4, special:8] |
| most_open_floor | Halls | 664 | depth_21 | open_ratio_pct | 47.197 | rooms=18, corridor=10.4% open, open_ratio=47.2%, max_nonboss=64, multi_exit=17%; cats=[open_hall:11, standard:0, corridor:10, water:5, special:2] |
| largest_regular_room_floor | Halls | 1 | depth_21 | open_ratio_pct | 26.4773 | rooms=17, corridor=30.2% open, open_ratio=26.5%, max_nonboss=88, multi_exit=0%; cats=[open_hall:0, standard:8, corridor:6, water:5, special:4] |
| most_multi_exit_floor | Halls | 954 | depth_24 | open_ratio_pct | 41.6288 | rooms=16, corridor=6.8% open, open_ratio=41.6%, max_nonboss=64, multi_exit=31%; cats=[open_hall:11, standard:0, corridor:15, water:5, special:0] |
| typical_floor | Halls | 9 | depth_21 | open_ratio_pct | 26.8561 | rooms=17, corridor=31.2% open, open_ratio=26.9%, max_nonboss=88, multi_exit=6%; cats=[open_hall:0, standard:3, corridor:4, water:6, special:8] |
| tightest_floor | Final (26) | 1 | depth_26 | open_ratio_pct | 56.9697 | rooms=5, corridor=0.4% open, open_ratio=57.0%, max_nonboss=0, multi_exit=20%; cats=[open_hall:0, standard:0, corridor:4, water:0, special:5] |
| most_open_floor | Final (26) | 1 | depth_26 | open_ratio_pct | 56.9697 | rooms=5, corridor=0.4% open, open_ratio=57.0%, max_nonboss=0, multi_exit=20%; cats=[open_hall:0, standard:0, corridor:4, water:0, special:5] |
| typical_floor | Final (26) | 1 | depth_26 | open_ratio_pct | 56.9697 | rooms=5, corridor=0.4% open, open_ratio=57.0%, max_nonboss=0, multi_exit=20%; cats=[open_hall:0, standard:0, corridor:4, water:0, special:5] |
| largest_regular_room | Sewers | 116 | depth_02 | area_tiles | 180.0 | subtype=open_hall_pillared, exits=2, walkable=99%, water=13%, chasm=1% |
| largest_regular_room | Sewers | 676 | depth_03 | area_tiles | 180.0 | subtype=flooded, exits=1, walkable=98%, water=21%, chasm=1% |
| largest_regular_room | Sewers | 532 | depth_03 | area_tiles | 169.0 | subtype=open_hall_pillared, exits=2, walkable=93%, water=15%, chasm=6% |
| largest_regular_room | Sewers | 364 | depth_02 | area_tiles | 168.0 | subtype=open_hall_pillared, exits=1, walkable=97%, water=8%, chasm=2% |
| largest_regular_room | Sewers | 638 | depth_02 | area_tiles | 168.0 | subtype=open_hall_multi_exit, exits=3, walkable=100%, water=0%, chasm=0% |
| largest_regular_room | Sewers | 205 | depth_01 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=3, walkable=97%, water=10%, chasm=2% |
| largest_regular_room | Sewers | 277 | depth_01 | area_tiles | 154.0 | subtype=open_hall_pillared, exits=2, walkable=95%, water=0%, chasm=5% |
| largest_regular_room | Sewers | 354 | depth_01 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=4, walkable=100%, water=0%, chasm=0% |
| largest_regular_room | Sewers | 380 | depth_03 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=5, walkable=100%, water=0%, chasm=0% |
| largest_regular_room | Sewers | 461 | depth_03 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=3, walkable=100%, water=0%, chasm=0% |
| largest_open_hall | Sewers | 116 | depth_02 | area_tiles | 180.0 | subtype=open_hall_pillared, exits=2, walkable=99% |
| largest_open_hall | Sewers | 532 | depth_03 | area_tiles | 169.0 | subtype=open_hall_pillared, exits=2, walkable=93% |
| largest_open_hall | Sewers | 364 | depth_02 | area_tiles | 168.0 | subtype=open_hall_pillared, exits=1, walkable=97% |
| largest_open_hall | Sewers | 638 | depth_02 | area_tiles | 168.0 | subtype=open_hall_multi_exit, exits=3, walkable=100% |
| largest_open_hall | Sewers | 205 | depth_01 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=3, walkable=97% |
| largest_open_hall | Sewers | 277 | depth_01 | area_tiles | 154.0 | subtype=open_hall_pillared, exits=2, walkable=95% |
| largest_open_hall | Sewers | 354 | depth_01 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=4, walkable=100% |
| largest_open_hall | Sewers | 380 | depth_03 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=5, walkable=100% |
| largest_open_hall | Sewers | 461 | depth_03 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=3, walkable=100% |
| largest_open_hall | Sewers | 690 | depth_01 | area_tiles | 154.0 | subtype=open_hall_multi_exit, exits=3, walkable=97% |
| most_exits_room | Halls | 735 | depth_25 | exits | 8.0 | subtype=plain, area=32 |
| most_exits_room | Prison | 313 | depth_07 | exits | 8.0 | subtype=plain, area=30 |
| most_exits_room | Caves | 996 | depth_13 | exits | 7.0 | subtype=plain, area=55 |
| most_exits_room | Caves | 576 | depth_13 | exits | 7.0 | subtype=plain, area=40 |
| most_exits_room | City | 189 | depth_17 | exits | 7.0 | subtype=plain, area=36 |
| most_exits_room | City | 475 | depth_19 | exits | 7.0 | subtype=plain, area=36 |
| most_exits_room | Halls | 500 | depth_24 | exits | 7.0 | subtype=plain, area=36 |
| most_exits_room | City | 149 | depth_17 | exits | 7.0 | subtype=plain, area=32 |
| most_exits_room | City | 184 | depth_16 | exits | 7.0 | subtype=plain, area=32 |
| most_exits_room | City | 504 | depth_16 | exits | 7.0 | subtype=plain, area=32 |
| smallest_regular_room | Sewers | 41 | depth_05 | area_tiles | 25.0 | subtype=flooded, exits=2 |
| smallest_regular_room | Prison | 41 | depth_10 | area_tiles | 25.0 | subtype=plain, exits=1 |
| smallest_regular_room | Caves | 41 | depth_11 | area_tiles | 25.0 | subtype=chasm, exits=2 |
| smallest_regular_room | Caves | 41 | depth_12 | area_tiles | 25.0 | subtype=chasm, exits=1 |
| smallest_regular_room | Caves | 41 | depth_13 | area_tiles | 25.0 | subtype=chasm, exits=2 |

## Diagnózis: miért nincsenek nagy, nyílt szobák?

A teljes mintában 4854 nyílt/nagy csarnok van (1.15% a nem-folyosó minták között: 1.45%), miközben a szobák túlnyomó része standard 5×5-ös kamra vagy folyosó.

### 1. Túl szűk `room_w` / `room_h` alapértékek és régiós override-ok

- `game/core/map_profiles.py`: a `DepthProfile` alapértéke `room_w=(5,5)`, `room_h=(5,5)`. A `_REGION_TUNING`-ban **csak a `sewers`** ír felül (`room_w=(7,10)`, `room_h=(6,8)`); a `prison`, `caves`, `dwarven`, `hell` mind az 5×5-ös alapértéket kapja.
- `game/core/dungeon_generator.py` `_carve_rooms`: `w = int(rng.randint(w_low, w_high) * scale)`, majd `w = max(5, int(round(w * compact)))`, `h` ugyanígy. A `prison` kap egy `open_halls=True` ágat (`w=max(w,6)`, `h=max(w,5)`), így ott 6×5 lesz; a `caves`/`dwarven`/`hell` 5×5 marad. Ez pontosan az a régióspecifikus felülírás, ami a nagy szobák esélyét lenullázza a seweren kívül.
- A `BOSS_ARENA_MIN` csak a 4 mini-boss szintre (5/10/15/20) és a kézzel épített 26. szintre (`_generate_final`) ad nagy csarnokot; a normál szinteken a `_place_special_rooms` csak *díszít* egy meglévő szobát, nem nagyítja azt. A bolt 9×7, a diamond vault max. 7×6, a sima vault a legtávolabbi szoba egy ládával.
- A `room_scale` (5% eséllyel 1,5–2,0×) az egyetlen nagy-szoba forrás; de a `compact` kényszerített kicsinyítés és a `max(5, ...)` miatt a többi szint 5×5-ös szobákból áll.

### 2. Agresszív szobaszám és `compact` zsugorítás

- `ROOM_COUNT_FACTOR = (1.25, 1.50)` a `zone.room_count` fölé: sewers 8→10–12, prison 8→10–12, caves 11→14–17, dwarven 10→13,5 a `ROOM_COUNT_RANGES` alsó korlátja (14) miatt 14–15, hell 11→13,5–16,5 a (16,27) ablak miatt 16–17. Vagyis a szobaszám a szintek nagy részén a tartomány alsó/felső szélére tapad.
- A `generate()` ciklusa: `for compact in (1.0, 0.85, 0.72, 0.62, 0.55, 0.48)` – amíg a `len(rooms) >= target` nem teljesül, addig kisebb szobákkal próbálkozik, a `margin` 2-ről 1-re csökken, a `max(5, round(w*compact))` pedig 5×5-re vágja a szobákat. A szobaszám ígéret (hard promise) felülírja a szobaméretet.
- A 60×44-es rácson 13–17 szoba + a hozzájuk tartozó folyosók és 1 tile-os falgyűrűk miatt kevés a hely nagyobb téglalapoknak; a `_carve_rooms` margin 2 csak `compact >= 0.99` esetén érvényes.

### 3. Folyosó-arány, elágazás és több-kijáratos terek

- A `CORRIDOR_SHORTEN_DIVISOR = 3` és a `_shorten_corridor` három tile széles vestibulumai növelik ugyan a nyitott területet, de a folyosók száma nem csökken: a nem-sewer régiók lineáris `rooms[index-1] -> rooms[index]` láncot kapnak, csak `extra_loops` darab (prison 0, dwarven 1, caves/hell 2) hurokkal. A prison ráadásul ki is van zárva a hurokból (`if len(rooms) > 5 and not prison`). A sewer `nearest_links=True` + `extra_loops=4` miatt jóval több az elágazás és a több-kijáratos szoba.
- A `_place_doors` legfeljebb 1–2 ajtót tesz le szintenként, de ez nem szűkíti a tereket (a szobák nyitott ívvel csatlakoznak); az igazi ok a kevés kapcsolat és a kicsi szobák, nem az ajtók.

### 4. Oszlopok, dekoráció, belső falak

- A `_place_pillars` csak `room.w >= 8 and room.h >= 7` esetén tesz le 1–2 oszlopot a sarkok közelébe, a start/stairs szobákat kihagyva. Mivel a nem-sewer szobák 5×5-ösek (vagy 6×5), ott gyakorlatilag **nincs oszlop**; az oszlopok tehát nem fojtják el a nyílt tereket – épp ellenkezőleg, a kis szobák miatt alig jelennek meg. A belső elválasztó falak a sűrű szobapakkból és folyosóhálóból jönnek, nem a szobán belüli oszlopokból.
- A `_place_special_rooms` legfeljebb 3 szobát díszít, és a `free.sort(key=open floor)` miatt a legnyíltabb szobákat választja; ezeket dekorálja, de nem alakítja nagyobbá. A `_repair_room_rings` a szobánkénti zárt falgyűrűt tartja, ami megakadályozza a szoba és a folyosó összenyitását (nincs összenőtt nagyobb nyitott tér).
- A vizes/chasm szobák aránya régióspecifikus: a `_place_water` és a `_place_chasms` a profilok szerint pont a szoba belsejét tölti fel, így egy nagyobb szoba is könnyen víz/chasm kategóriába esik, nem nyílt csarnok lesz.

### 5. Regionális különbségek (mért adatok)

| Régió | Nyitott csarnok a szobák közt | Nem-boss szoba medián | Nem-WALL mért % | SPD referencia nem-WALL % | Belső elválasztó fal % | Folyosó/nyitott % | Több-kijáratos szoba % |
|---|---:|---:|---:|---:|---:|---:|---:|
| Sewers | 6.2% | 56.0 | 27.0% | 28.0% | 16.0% | 16.0% | 5.0% |
| Prison | 1.0% | 30.0 | 21.0% | 30.2% | 15.0% | 31.0% | 1.0% |
| Caves | 0.2% | 25.0 | 26.0% | 35.7% | 18.0% | 33.0% | 1.0% |
| City | 0.7% | 25.0 | 24.0% | 43.4% | 17.0% | 34.0% | 1.0% |
| Halls | 0.5% | 25.0 | 27.0% | 35.7% | 20.0% | 37.0% | 1.0% |
| Final (26) | 0.0% | 0.0 | 57.0% | 40.1% | 8.0% | 0.0% | 20.0% |

A Sewers nyitott mező aránya a referencia (SPD-ből mért) szinthez közeli, mert ott a `room_w=(7,10)`, `room_h=(6,8)` override tényleg nagyobb szobákat ad; a Prison/Caves/City/Halls régiókban a mért nem-WALL arány jellemzően 7–13 százalékponttal elmarad a `map_profiles.MEASURED` referenciától, és a belső elválasztó falak sűrűsége magas. A nyitottsági deficit tehát nem egyetlen küszöbérték, hanem a szűk `room_w/h` alap + a magas szobaszám + a kötelező falgyűrűk együttese.
A Sewers kivételével minden régió 5×5-ös (Prison 6×5) standard szobákból áll; a nagy nyitott terek szinte kizárólag a boss szintek arénái (5/10/15/20) és a 26. szint Nagy Csarnoka (44×30), valamint a ritka `room_scale` (5%) és a sewer nagyobb szobái. A `Final (26)` a maga 44×30-as főtermével külön kategória, ez nem ismételhető normál szinteken.

## Konkrét paraméter- és súlyjavaslatok

Az alábbi javaslatok adat- és generálás-időbeli változtatások, amelyek nem nyúlnak a renderer/FOV/chunkolás per-frame útjaihoz.

### A. Régiós szobaméretek és nagy-szoba esély

| Régió | Jelenlegi `room_w/h` | Javaslat `room_w/h` | Nagy-szoba súly |
|---|---|---|---|
| Sewers | (7,10)/(6,8) | (7,10)/(6,8) – marad | `room_scale` 5%→10% |
| Prison | alap (5,5)/(5,5) + `w>=6` | (6,9)/(5,7) | `room_scale` 5%→12% |
| Caves | alap (5,5)/(5,5) | (6,9)/(6,8) | `room_scale` 5%→12% |
| City (dwarven) | alap (5,5)/(5,5) | (6,9)/(6,8) | `room_scale` 5%→12% |
| Halls (hell) | alap (5,5)/(5,5) | (6,9)/(6,8) | `room_scale` 5%→12% |
| Final | kézi 26. szint | marad | – |

A `DepthProfile` alapértékét érdemes emelni `room_w=(6,8)`, `room_h=(5,7)`-re, majd a `_REGION_TUNING`-ban a fentiek szerint felülírni; a `_carve_rooms`-ban a `prison` `open_halls` ága helyett profilvezérelt legyen a minimum (pl. `min_room_w`, `min_room_h` mező).

### B. Szobaszám és `compact`

- `ROOM_COUNT_FACTOR`: (1.25, 1.50) → (1.05, 1.25) a normál szinteken; a `ROOM_COUNT_RANGES` ablakokat a tényleges célokhoz igazítani (sewers 8–12, prison 8–12, caves 11–15, dwarven 11–14, hell 11–15; a boss szinteken a 0.75-es szorzó marad). Kevesebb szoba → nagyobb átlagos terület és kevesebb kényszerű `compact` zsugorítás.
- A `compact` lépcsőből a 0.48 és 0.55 kivehető, vagy a minimum szobaméret `max(6, ...)` legyen (a 6×6 még mindig biztosít belső ringet víznek/csapdának); a hard promise helyett a `room_count_target` felső korlátja legyen a tényleges felső korlát.

### C. Nagy, nyílt „feature room” generálása (a legnagyobb hatás)

- Vezess be szintenként 1–2 „feature room” sorsolást (pl. `large_room_chance=0.20` a profilban), amely a `_carve_rooms` után, a folyosók előtt egy meglévő szobát a meglévő `_enforce_room_min`-hez hasonló, csak üres masonry-t felfaló növesztéssel 9–11 × 8–10-re nagyít. Ez a boss aréna logikáját használja újra, de normál szinten, és a folyosók már az új téglalaphoz csatlakoznak.
- A növesztett szobákhoz `open_hall` altípus jelölés (pl. `Room.is_large` flag) használható a FOV/kamera/chunkolás számára anélkül, hogy a láthatósági sugár vagy a chunk-méret változna.
- A `room_scale` 5% → 10–12% emelése önmagában is több 1,5–2,0× nagyobb szintet ad, de a feature room célzottabb és kiszámíthatóbb; a kettő együtt is a ritka, „különleges” nagy terem élményét adja.

### D. Összekötés és több-kijáratos terek

- `extra_loops`: prison 0→2, dwarven 1→2, caves 2→3, hell 2→3; a `_generate_once`-ban a `not prison` feltétel kivétele, hogy a prison is kapjon hurkokat. A sewer `nearest_links=True` jó példa: ezt a nagy-szoba régiókra is érdemes bevezetni.
- A `_place_doors` 1–2 ajtós korlátját nem kell emelni: a nyitott ívek miatt nem ez a szűk keresztmetszet; a hurkok növelése önmagában több szoba-kijáratot és valódi elágazást ad.

### E. Oszlopok, víz, chasm

- A `_place_pillars` `w>=8, h>=7` küszöbét érdemes megtartani, de az új nagy szobákban maximum 2–4 sarokoszlopot engedni (oszlopsűrűség ≤ 5%), hogy ne váljanak labirintussá.
- A víz/chasm arányt ne a szoba méretéhez kösd: a `_place_water` és a `_place_chasms` `size` paraméterei jelenleg fix random-walk lépésszámok, ezért egy 9×8-as szobában arányaiban kevesebb a víz/chasm, mint 5×5-ben – ez kedvez az `open_hall` kategóriának. A `water_chance`/chasm blobs régiós értékei maradhatnak, csak a `special_budget` (max 3) ne nőjön.

### F. Teljesítmény- és FOV-biztonság

- Minden javaslat generálás-időbeli adat/konstans változás; a szoba+ FOV láthatóság (`level.update_fov`), a chunkolt renderelés és a per-frame allokációk érintetlenek maradnak.
- A `_enforce_room_min` csak generáláskor fut (60×44 rács, szintek max. 2 nagy szobája), nem kerül a frame-loopba; a meglévő `_repair_room_rings` és `_connected` ellenőrzések változatlanul működnek.
- A nagyobb szobák nem növelik a csempeszámot (2640 fix), sőt a kevesebb belső fal és folyosó csökkenti a fal-raycast terhelést; a chunkolás és a FOV sugár (10) változatlan.

### G. Ellenőrző lépések bevezetés után

- Futtasd újra ezt a scriptet (`python helper/analyze_room_dataset.py --workers 12`) és hasonlítsd össze a `open_hall` arányt, a nem-boss mediánt, a belső fal sűrűségét és a folyosó/nyitott arányt a jelenlegi riporthoz.
- A `room_count` és `compact` változtatás után ellenőrizd, hogy minden szint eléri-e a kívánt szobaszámot és a `_connected` tesztek zöldek maradnak.

## Fájlok

- `docs/room_analysis/report.json`
- `docs/room_analysis/categories_by_region.csv`
- `docs/room_analysis/categories_by_depth.csv`
- `docs/room_analysis/subtypes_by_region.csv`
- `docs/room_analysis/room_area_distribution.csv`
- `docs/room_analysis/floor_metrics_by_region.csv`
- `docs/room_analysis/floor_metrics_by_depth.csv`
- `docs/room_analysis/seed_examples.csv`
