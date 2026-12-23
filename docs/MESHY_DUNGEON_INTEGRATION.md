# Meshy dungeon-assetek integrációja – állapotjelentés

Dátum: 2026-12-19. Élő forrás: `C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e`
(branch `feature/spd-decor-props-and-rooms-analysis`, nincs új commit/reset/push, nincs új függőség, nincs executable build).
Meshy-forrás: `C:\Users\reuco\Documents\Meshy\Projects\project_d593c0df-c4fb-472b-abba-66902eb3dcce\dungeon-tiles-pilot\`.

A részletes gépi jegyzék (462 forrásfájl és a módosított játékfájlok SHA-256 hash-e, valamint a másolt építők
eredeti–másolat egyezése) itt van: `sbd_analysis_output/meshy_integration/manifest.json`.
Ez a jelentés **nem** állítja, hogy a 39×5×3 készlet, a folyóintegráció vagy a teljes játékba integráció elkészült.

## 1. Kiindulási ellenőrzés

- A Meshy-átadásból korábban **semmi nem volt telepítve** (nem volt `dungeon-tiles-pilot`/Meshy hivatkozás a játékban,
  tesztekben, helperben; `assets/model_overrides.json` nem létezett).
- A meglévő felhasználói override-ok, mentések és az élő forrásfa változatlanul megmaradtak.
- Régi patcheket (`bookshelf-ash.patch`, `bookshelf-render.patch`, `river-v3.patch`) **nem alkalmaztam vakon**;
  a könyvespolc-viselkedést az élő forrásra portoltam.

## 2. Átvett építők (ellenőrzött, bájtra azonos másolatok)

Minden másolat a `game/render3d/` alatt van, és SHA-256-ban azonos a Meshy-forrással:

| Játékfájl | Meshy-forrás |
|---|---|
| `meshy_sewers_tiles.py` | `sewers_tile_pilot.py` (alap padló/fal + víz + trutyi) |
| `meshy_sewers_wall.py` | `sewers_wall_water_pilot-v4.py` |
| `meshy_prison_tiles.py` | `prison/prison_tiles.py` |
| `meshy_cave_tiles.py` | `caves/cave_tiles.py` |
| `meshy_city_tiles.py` | `city/v2/city_tiles_v2.py` |
| `meshy_halls_tiles.py` | `halls/halls_tiles.py` |
| `meshy_decorated_floors.py` | `decorated-floors-v4/decorated_floors.py` |
| `meshy_stairs.py` | `regional-stairs/delivery/regional_stairs.py` |
| `meshy_doors.py` | `regional-doors/regional_doors.py` |
| `meshy_barricades.py` | `regional-barricades/regional_barricades.py` |
| `meshy_tall_vegetation.py` | `regional-tall-vegetation/regional_tall_vegetation.py` |
| `meshy_trampled.py` | `regional-trampled-vegetation/trampled_prototype.py` |
| `meshy_signs.py` | `regional-signs/regional_signs.py` |
| `meshy_ash.py` | `regional-ash-v2/regional_ash.py` |
| `bookshelf_pilot_v2.py` | `dwarven_bookshelf_pilot-v2.py` |

Új rétegek: `game/render3d/regional_assets.py` (régió-hozzárendelés, sötét csatorna-tónus, variáns/dekoráció választás,
csempe-mesh cache, fal-maszkok), `tests/test_meshy_asset_integration.py`.

## 3. Ténylegesen integrált elemek

- **Régiókulcs:** `sewers→sewers`, `prison→prison`, `caves→caves`, `dwarven→city`, `hell→halls`, `final→halls`.
- **Alap padló/fal:** 3 változat/régió minden szilárd padlócsempén (FLOOR, DOOR, STATUE, PILLAR, RUBBLE alatt is) és
  minden látható falcellán. A falnál csak a nyitott oldalak (bbox-oldalszűrés) épülnek be. Minden rendelt csempe
  legalább 50 natív Face; LOD nincs, távolságtól függetlenül ugyanaz a mesh.
- **Csatorna sötét tónusa:** `SEWERS_FLOOR_TONE=0.80`, `SEWERS_WALL_TONE=0.50`; a csatornaképen a falak/fugák sötétek.
- **Díszített padló:** csak a jelölt cellákon (oltár, szobor, kárpit: `level.altars`, `level.statues`,
  `level.carpets`) kerül be díszített padló mesh. A válogatást a renderer
  `regional_assets.decorated_floor_at(level, tx, ty)` függvénye végzi; a `select_floor` csak az 1–3 alapváltozatot
  adja vissza, díszítettséget nem hash-el. A díszített mesh a régió saját 3 változata (`meshy_decorated_floors`,
  5 régió × 3 = 15 változat); más csempén az alap padló megy.
- **Lépcsők, ajtók, barikádok:** régiós mesh minden régióban, 3 változatban, override-őrrel (lásd 5. pont).
  A régió-barikád és a régiós lépcső nem kap 50 Face alatti far LOD-ot.
- **Magas fű / letaposott fű:** a régiós magas fű mesh; a hero rálépésekor (`update_fov`) `Vegetation.trampled=True`
  lesz, a renderelő erre `meshy_trampled` mesht rajzol. A letaposatlan fű felezi a látótávolságot és rejti a hőst; a letaposott fű takarása megszűnik (`Level.tall_grass_cover`). A `trampled` bekerült a
  szint-snapshotba (3 mezős sor) és a mentésbe (18. mező).
- **Hamufoltok:** a régiós hamu (`meshy_ash`) a leégett növényzet helyén; a könyvespolc-hamu a könyvespolc-pilot
  saját hamu mesh-e.
- **Táblák:** `place_regional_signs()` vizuális táblák (max. 3/szint, falhoz forgatva, védett csempe kihagyásával).
- **Törp égő könyvespolc:** `BOOKSHELF_BURN_SECONDS=5.0`; a nagyobb animált láng után a saját falcellája
  `WALL→FLOOR` lesz, a FOV cache invalidálódik, a fal eltűnik, a cella járható és átlátszó; a szobor megmarad
  (`_ash_solid_props`); a tűzterjedés is 5 s. A snapshot 3 mezős `(burning, charred, remaining)`, a mentés
  `FLOOR_STATE` 17. mezője ezt tárolja (régi, 1–2 mezős sorok kompatibilisek). A generátor a charred polcok falát
  `_fill_prop_grid` után nyitja meg, a direkt gyújtások 5 s-ra állítva, RNG-sorrend megőrzésével.
- **Runtime frissítés:** `_sync_dynamic_cache` csak a változott csempét (és WALL↔FLOOR szomszéd falakat) építi újra,
  teljes szint-újraépítés nélkül.
- **Renderelési gyorsítás:** statikus vetítési cache álló kamera/állapot esetén; a finom részletek (FINE) külön
  cache-ben, adaptív limit szerint szűrve; animált víz/láva továbbra is minden képkockán frissülnek.

## 4. Face-számok és ellenőrzés

- Natív változatok mért Face-tartománya (minden változat ≥50): sewers 83–210, prison 103–574, caves 72–290,
  city 50–205, halls 132–497, díszített padló 110–226, lépcső 127–175, ajtó 135–190, barikád 75, magas fű 126,
  letaposott fű 60, tábla 70–75, hamu 120, könyvespolc 80–302.
- **Kiterjedés-mérés (natív vs. renderelt):**
  - Natív padló/fal: 126 kombináció (6 régió × 3 változat × 2 padlódekoráció = 36 padló; 6 × 3 × 5 falmaszk = 90 fal).
    A face-ek által ténylegesen használt csúcsok vízszintes maximuma mind a 126 esetben pontosan **0,500**
    (helyi [-0,5, 0,5] × [-0,5, 0,5], azaz 1,000 × 1,000 csempe); túlnyúlás 0, szabad csúcs sincs a határon kívül.
  - Renderelt (1, 6, 11, 16, 21, 26. szint, seed 4242, valódi `Game.draw()`): 2 860 794 floor/wall csúcs,
    **0 csúcs** esik a saját csempéjén ([tx, tx+1] × [ty, ty+1]) kívül, a maximális túlnyúlás 0,0. A szomszédos
    csempék csak a közös élen érintkeznek, nem fednek át. Függőleges kiterjedés: padló -0,025..0,0002, fal 0..1,368.
  - A korábbi teszt csak a natív mesh teljes csúcslistájának bboxát nézte, a renderelt face-eket nem; mostantól
    a teszt a face-ek által hivatkozott natív csúcsokat és a ténylegesen renderelt `StaticFace` csúcsokat is
    csempénként ellenőrzi.
- `tests/test_meshy_asset_integration.py` ellenőrzi: minden régió/változat/maszk ≥50 Face és a face-ek által
  használt natív csúcsok a csempe-határon belül (±0.5001); csatorna sötét paletta; renderelt floor/wall csempe
  ≥50 Face szintenként és renderelt csúcsaik a saját csempén belül; lépcső jelen van;
  könyvespolc 2,5 s→5,1 s átmenet, járhatóság, FOV-invalidálás, renderer csempe-csere teljes újraépítés nélkül,
  snapshot/mentés round-trip és régi formátum; letaposott fű render + snapshot + mentés; override-őr
  (fájlváltozás játék közben: zászlók, statikus geometria és modell-cache frissül; fájltörlés visszaáll);
  díszített padló csak oltár/szobor/kárpit cellán (a 16. szinten a renderelt `StaticFace`-ek színei
  egyeznek a díszített mesh-sel, a jelöletlen padlón az alap meshtel).
- Célzott pytest (7 fájl, új teszttel): **107 passed, 6768 subtests passed** (a díszített padló és az override-frissítés
  tesztjei előtt). Az új tesztfájl önmagában: **18 passed, 18 subtests passed** (79,06 s, az override-frissítés tesztjével).
- **1–26. szint szűrés** (seed 4242, valódi `Game` + `load_floor` + `draw`): mind a 26 szint hiba nélkül lefutott,
  egyetlen floor/wall csempe sem csökkent 50 Face alá (`sbd_analysis_output/meshy_integration/floor_sweep.json`).
  A 26. boss-szint külön renderelve: `screens/floor26_boss_arena.png` (és `floor26_final.png`).
- **Teljes pytest:** eredménye a jelentés végén, a futás után (lásd „Teljes tesztkészlet”).
- **Cellavarrat:** a natív és a renderelt floor/wall geometria vízszintesen pontosan a csempe-határig ér
  (túlnyúlás 0, mérve a fenti számokkal), a hat mintaszint képernyőjén (1, 6, 11, 16, 21, 26) nem látható
  szakadás; a lépcsők lelépcső-padló varrata továbbra sem bizonyított minden átmenetre.
- **Teljesítmény (seed 4242, 6 mintaszint, headless SDL, 2026-12-19):** mérő: `helper/bench_regional_tiles.py`,
  nyers eredmény: `sbd_analysis_output/meshy_integration/perf_regional_tiles.json`. Az „alap” oszlop a
  benchmarkban csak a régiós zónatáblát kapcsolja ki (`RA.ZONE_REGION = {}`), így a padló/fal a régi lapos
  csempékkel épül; a játékfájlok nem változnak. Mindkét futás külön folyamatban, hideg mesh-cache-sel indult.

  | Szint | Szintépítés alap→régiós | Teljes betöltés alap→régiós | Álló kép medián alap→régiós | Forgó kamera medián alap→régiós | Statikus face alap→régiós |
  |---|---|---|---|---|---|
  | 1 sewers | 2,3→2,5 ms | 278→1 498 ms | 15,5→34,0 ms | 20,0→74,2 ms | 9 797→91 983 |
  | 6 prison | 457→484 ms | 686→2 461 ms | 16,8→40,9 ms | 19,9→89,0 ms | 7 024→116 657 |
  | 11 caves | 738→770 ms | 920→2 124 ms | 17,7→28,5 ms | 19,7→52,9 ms | 10 296→92 143 |
  | 16 dwarven | 766→815 ms | 1 043→2 466 ms | 17,3→31,9 ms | 19,6→53,6 ms | 13 886→108 456 |
  | 21 hell | 861→847 ms | 1 075→3 606 ms | 16,6→41,2 ms | 18,6→92,6 ms | 7 498→180 255 |
  | 26 final | 75→88 ms | 244→3 443 ms | 17,3→52,6 ms | 18,1→131,9 ms | 7 234→247 611 |

  Módszer: a „szintépítés” a `Game.load_floor()` ideje (generálás + állapet + engine), a „teljes betöltés”
  ehhez hozzáadja az első `Game.draw()` statikus geometria-építését; az álló kép 20, a forgó kamera 24
  egymást követő képkocka mediánja (forgatás 0,035 rad/képkocka, minden képkockán újravetítés).
  Megállapítások:
  - a **generálás** ideje gyakorlatilag változatlan (a különbség a zajon belül van); a többletidőt a statikus
    geometria felépítése adja: a face-szám 9–34-szeres (főleg halls floor: a 26. szinten 209 704 padló-face);
  - a **szintváltás** így 0,24–1,08 s helyett 1,50–3,61 s (2,3–14-szeres), a **forgó kamera** 18–20 ms helyett
    53–132 ms/képkocka (2,7–7,3-szeres), az **álló kép** 15–18 ms helyett 28–53 ms; ez a ≥50 Face/csempe
    szabály miatt nem csökkenthető csempénkénti LOD-dal, és nincs teljesítménygarancia;
  - a profiler (21. szint, forgó képkocka) szerint a költség nagy része a statikus face-ek kivetítése
    (`Camera3D.project_face`), nem a generálás és nem a HUD.

  **Javasolt egyszerű optimalizálás (még nincs implementálva):**
  1. *Szintváltási idő:* a `Renderer3D._append_mesh` mesh-enként egyszer számolja ki a normálokat és
     középpontokat, és a kész csempe-bucketeket tartsa meg szintenként (a már járt szintek visszatéréskor ne
     épüljenek újra); ez a statikus geometria-építés ismételt munkáját szünteti meg, a generálást és a
     face-számot nem érinti.
  2. *Kamera mozgás:* a statikus kivetítési sugár (`reach`, `scenery_limit` a `Renderer3D.draw`-ben)
     csökkentése kb. 25–30%-kal; a köd már 9–35 csempe között sűrűsödik, így a távoli, alig látható régiós
     csempék kimaradnának a kivetítésből. Nem LOD-csere: minden megrajzolt csempe továbbra is ≥50 natív Face.
  Mindkettő alkalmazása előtt újramérés szükséges (a fenti táblázat a kiinduló állapot).

## 5. Megőrzés, override-ok, mentések

- `game/render3d/overrides.py`: `has_overrides()`. Ha `barricade`, `stairs_up`, `stairs_down`, `door` vagy
  `door_open` part-override létezik, ezek legacy `build_model` + `apply_overrides` útvonalon készülnek (a régi
  part-ID-k érintetlenek); override nélkül a régiós mesh megy.
- **Override-őr frissítés:** az `overrides.overrides_signature()` az override-fájl aktuális `(útvonal, mtime_ns, méret)
  ujjlenyomatát adja. A renderer minden képkockán `_refresh_overrides()`-szel hasonlítja össze; változás esetén
  törli a `models._MODEL_CACHE`-t és a `_bookshelf_visual` cache-t, majd a statikus geometriát (`_static`)
  újraépíti, így az `_asset_flags` a játék közbeni fájlmódosításra és a szintváltásra is frissül. Változatlan
  fájl esetén nincs újraépítés.
- A könyvespolc-pilot meshre `apply_overrides` fut az eredeti part-ID-kkel.
- Régi mentések: a `FLOOR_STATE` 17. és 18. mezője új, hiányuk esetén a régi dekódolás működik; a könyvespolc
  hiányzó időmezője 5,0 s-ot kap; a könyvespolc/vetés 2 mezős snapshotja kompatibilis.
- Nincs part-ID csere migráció nélkül: a régió-lépcső/barikád override esetén fallback, nem csendes újragenerálás.

## 6. Hiányzó vagy blokkolt elemek (nem integrált)

- **Teljes 39×5×3 készlet:** hiányos. A 39-es eredeti listából számos típusnak nincs régiós assetje (pl. kút, üst,
  szobor, talapzat; a talapzat-referenciák: `references/dungeon-user/pedestal-*.png`). A készlet nem teljes.
- **Díszített falak (`decorated-walls/`):** nincs integrálva. A végső audit és a csatorna egyik felületeltérése
  nyitott; a `*-fixed` jelöltek egyenkénti ellenőrzése nem történt meg; a nagy Face-számú (548–1736/tile) változatok
  a jelenlegi teljesítmény mellett is súlyosak.
- **`floor-refactor/` és `wall-refactor/`:** részleges, Meshy validált átadás hiányában **nem alkalmazva**
  (a bennük lévő `BLOCKED-floor-candidate.patch` és audit fájlok nem lettek kicsomagolva a játékba).
- **Folyó v3 (`river-integration/v3/`):** nem alkalmazva, késznek nem jelentve. A külön, feltételes
  fallbackes integrációs terv: `docs/MESHY_RIVER_INTEGRATION_PLAN.md`. Ismert nyitott pontok:
  a v3 tesztjegyzése szerinti baseline hibák (seed 7/21 lépcső elérhetetlen; seed 987654/10 `arena_room` metaadat
  hiánya a v3 privát alapján – az élő forráson a 987654/10 szinten `arena_room` jelen van, de a v3 patch az élő
  forráson nincs validálva), harc közben az oldalsó csatorna minden szereplő számára tiltott, a nyílás módosíthatja
  a lövedékutat/látóvonalat, a régi mentések geometriai kompatibilitása nyitott.
- **Trutyi (sewers sludge pilot):** nincs bekötve, a painter-occlusion nyitott; a jelenlegi lapos trutyi-render marad.
- **Víz/láva felület:** a jelenlegi lapos, animált víz/láva render marad (a folyó v3 és a csatorna-víz pilot nincs
  kész állapotban); a fenti ≥50 Face garancia az integrált szilárd csempékre és tárgyakra vonatkozik.
- **Inda:** csak koncepciókép (`indas-dungeon-koncepcio-v2.png`), nincs 3D modell.
- **Magas fű / letaposott fű:** a régiós referenciapontosság (eredeti képek) nem igazolt; a letaposott fű helyzete
  is közelítő. A voxel/próba méretbeli kicsisége miatt a képernyőn a foltok aprók lehetnek.
- **Ajtók:** a lakat látvány, de kulcskezelés nincs implementálva; a keret túllóg a csempén, a nyitott szárny a
  szomszédba nyúlik; kétszárnyú változat nincs; a régiós ajtók nem követnek automatikusan minden levél-override-ot
  (override esetén teljes legacy fallback).
- **Lépcsők:** a régi part-ID-k jelentése megváltozott, migráció nincs; a lelépcső képen a padló renderelésből
  kivágott, a varrat/átmenet nem bizonyított minden esetben.
- **Fegyverek / succubus:** a korábbi átadás állapotát ebben a körben nem módosítottam és nem ellenőriztem újra.
- **Teljes játékos végigjátszás / 1–25. szint kézi teszt:** nem történt; a headless szint-szűrés és a célzott
  automatizált tesztek futottak.

## 7. Bizonyítékok (a tényleges, módosított játékból)

Minden kép seed 4242, headless SDL, a módosított `Game.draw()` kimenete:

- `sbd_analysis_output/meshy_integration/screens/floor01_sewers.png`
- `.../floor06_prison.png`, `floor11_caves.png`, `floor16_dwarven.png`, `floor21_hell.png`, `floor26_final.png`
- `.../floor26_boss_arena.png` (26. boss-szint)
- `.../shelf_t0_burning.png`, `shelf_t2.5_burning.png`, `shelf_t5.1_ash.png` (nagyobb láng → nyitott, hamus falcella)
- `.../veg_normal.png`, `veg_trampled.png` (letaposott fű)
- `sbd_analysis_output/meshy_integration/render_check.json`, `floor_sweep.json`, `manifest.json`,
  `perf_regional_tiles.json` (teljesítménymérés, alap vs. régiós); mérő: `helper/bench_regional_tiles.py`

## 8. Teljes tesztkészlet

`python -m pytest -q`: **696 passed, 13516 subtests passed** (366,73 s, exit 0).
Napló: `sbd_analysis_output/meshy_integration/full_pytest.log`.

## 9. Optimalizációs kör (2026-12-19, a Meshy-integráció megtartásával)

Mérő: `helper/bench_perf.py` (teljes játék-frame: update + draw + present + flip, seed 4242, 26. szint, a
legnézetesebb alapnézet; álló és forgó kamera). Nyers napló: `sbd_analysis_output/meshy_integration/perf_optimization.json`,
minden rekordban `schema_version: 1`. A gép más folyamatai miatt a mért idő szór, ezért a mérő több körből a
leggyorsabb kört jelenti; a CPU-idő felbontása Windowson durva, ezért csak tájékoztató. GPU-frame,
VRAM, shaderek, GPU-instancing: **N/A** (pygame szoftver polygon-renderelő).

A táblázat kizárólag a naplóban szereplő rekordokat tartalmazza. A köztes optimalizációs lépések (4–8. iteráció)
mérései nem kerültek a naplóba, ezért számként itt nem szerepelnek; a leírásuk a változtatások között van.

| Rekord (`label`) | Álló átlag FPS | Álló 1% low | Álló mean / p99 ms | Forgó átlag FPS | Forgó mean ms | Polygon/kép (forgó) | Allokáció/kép (forgó) |
|---|---|---|---|---|---|---|---|
| Kiinduló (`baseline`) | 37,1 | 6,7 | 31,1 / 63,0 | 16,8 | 67,7 | n/m | 39 426 blokk / 1 833 KiB |
| 1. GC hangolás (`iter1_gc`) | 29,6* | 12,7 | 37,2* / 74,4 | 16,3 | 63,7 | 11 042 | 39 426 blokk / 1 833 KiB |
| Végső, 1. kör (`final`) | 51,1 | 40,2 | 19,8 / 24,2 | 21,2 | 47,5 | 8 984 | 19 774 blokk / 1 025 KiB |
| 2. kör: bg-cache + merge + játékos rig (`final2`) | 69,6 | 53,3 | 14,6 / 18,0 | 19,6 | 51,2 | 8 984 | 19 540 blokk / 1 010 KiB |
| Takarítás utáni záró futás 1 (`final3_cleanup`) | 66,0 | 47,8 | 15,3 / 19,4 | 18,8 | 53,8 | 8 984 | 19 542 blokk / 1 010 KiB |
| Takarítás utáni záró futás 2 (`final4_cleanup`) | 66,0 | 50,5 | 15,3 / 19,3 | 17,9 | 56,1 | 8 984 | 19 542 blokk / 1 010 KiB |
| Csendes gépi záró futás 1 (`final5_quiet`) | 74,0 | 54,3 | 13,7 / 17,3 | 20,5 | 49,1 | 8 984 | 19 541 blokk / 1 010 KiB |
| Csendes gépi záró futás 2 (`final6_quiet`) | **76,1** | **56,4** | **13,3 / 16,5** | **20,6** | **48,7** | 8 984 | 19 541 blokk / 1 010 KiB |

\* A csillaggal jelölt sorban a gép más terhelése éppen rontott. A GC-gyűjtés álló képen: `baseline` 242/22/1,
`iter1_gc` 0/0/0, a későbbi rekordokban 0/0/0 (gen0/1/2). A `final5_quiet` és `final6_quiet` ugyanazt a
kódot méri, csendes gépen, közvetlenül egymás után (mindkettő után 0 `sbd_perf_*` temp mappa maradt).

A napló normalizálása a `schema_version: 1` sémára: a régi `baseline` és `iter1_gc` rekordokban a `cpu` blokk
minden kulcsa és a `rounds` értéke `null` (azokban a futásokban nem mérték); a `baseline` polygon-számlálója
hibásan 0 volt, ezért `null` (n/m). A `final`/`final2` `draw_calls` mezői a v1 nevekre lettek képezve (`scene_polygons` → `polygons`,
`window_lines` → `lines` stb.), és minden rekordból kikerült a mindig üres `heap_traced_mb`.

Pixel-azonosság (külön ellenőrzés, nem a napló része): a bg-cache bekapcsolva és kikapcsolva 60 képkockán
(26/21/16/11. szint, forgatás, elmozdulás) a renderer kimenet SHA-256 hash-e egyezett (`3400b7e4…`).

Végrehajtott, megtartott változtatások:
- `game/game.py`: `gc.set_threshold(100_000, 30, 30)` a `Game.__init__`-ben és egyszeri `gc.collect()` + `gc.freeze()`
  (`_freeze_gc_once`) az első `load_floor` végén; a GC-gyűjtések megmaradó része eltűnt, a `baseline` 149,5 ms-os
  csúcsa is.
- `game/render3d/renderer3d.py`:
  - a statikus geometria csempénként megosztott csúcs-táblát kap (`_pack_static`): minden egyedi csúcsot egyszer vetít
    ki a teljes csempe; a kivetítés a kamerabázissal a `draw`-ba beágyazva fut;
  - a floor csempe oldalsó/meredek lapjai (|nz| < 0,55) egyoldalasak lettek a rajzolási úton (`_static` érintetlen) →
    a face-szám a napló szerint 11 042-ről 8 984-ra csökkent (forgó kamera); külön pixel-összehasonlítás igazolta,
    hogy a kép csak a floor oldalsó lapjainál tér el kissé;
  - a statikus árnyalás fény-jelzésre (`light_sig`: 0,1-re kvantált fények + egész csempére kvantált kamera) és
    csempénkénti frissítési csoportra vált (1/3 képkockánként): álló kameránál gyakorlatilag nincs újraárnyalás,
    a 10 Hz-es árnyalási csúcs eltűnt; a `_shade` négyzetes távolság-elszűrést és beágyazott ködkeverést használ;
  - a nem animált statikus lapok listája a vetítési cache-hez egyszer rendezve, a kis dinamikus listával
    összefésülve kerül kirajzolásra (pixel-azonos a régi rendezéssel: rendezési hash egyezés);
  - a játékos-modell vertex-tuplete csak a backface-teszt után készül, a `freeze` állapot képkockánként egyszer;
  - takarítás: a „fennmaradó csempe elrejtése fal mögött” ötletet elvetettem (a falak téglaközein átlátszik a padló);
    a koplanáris face-összevonás korábban már bizonyítottan 0 nyereség.
- `game/render3d/preview.py`: a HUD forgó tárgy-előnézete 64 szögelállásra kvantálva, méret/szín/szög szerint cache-elt
  (`lru_cache`, 256 elem), így a 3D ikon nem épül fel újra minden képkockán.
- 2. kör (`game/render3d/renderer3d.py`):
  - távoli statikus előtér kép-cache (`_bg_surface`): ha a kamera és a fény-jelzés áll, minden dinamikus face-nél
    távolabb lévő statikus face (26. szinten 4 068 db a 8 947-ből) egyszer egy háttér-surface-re kerül, és képkockánként
    egyetlen blit váltja ki a ~4 000 polygon hívást; érvénytelenítés: újravetítés, árnyalás-frissítés,
    átmérő-növekedés, méret/háttérszín változás; forgó kameránál nem épül (nincs nyereség, csak többletköltség);
  - a statikus lista és a dinamikus face-ek összefésülése minden dinamikus darabszámnál fut (a korábbi < 64 korlát
    miatt a valós 493 dinamikus face-es nézet a lassabb teljes újra-rendezés útvonalán ment);
  - a játékos rig (`_append_player` -> `emit`) csúcsonként megosztott vetítést és beágyazott kamerabázist kapott
    (a megosztott csúcsot csak egyszer vetíti, a vertex-tuple helyett pont-tábla).
  - takarítás: holt ág törlése a `has_clear` kezelésből, a hat bg-cache mező összevonása `_bg_cache` tuplébe,
    egyesített merge-ciklus, `_SHADE_GROUPS` alapú `_proj_dirty`, cache-találatnál nincs modellépítés a preview-ban,
    egyszeri `gc.collect()` + `gc.freeze()`; a mérő `draw_calls` mezői egységesek (blits és holt mezők nélkül).

Teszt: `tests/test_render3d.py`, `test_meshy_asset_integration.py`, `test_enchant_visuals.py`, `test_new_systems.py`,
`test_final_polish.py`, `test_game.py` → **108 passed, 81 subtests passed**.

Nyitott teljesítménypont: a folyamatosan forgatott kamera (minden képkockán újravetítés) a naplózott futásokban
17,9–21,2 FPS (47,5–56,1 ms) maradt; ilyenkor a bg-cache nem használható, és a ~9 000 polygon + a Python-kivetítés
a költség. Az álló kép legjobb naplózott rekordja a `final6_quiet` (76,1 FPS átlag, 56,4 FPS 1% low, 13,3 ms
mean, p99 16,5 ms); ebben a csendes gépen mért futásban a cél (55–60 FPS 1% low) teljesült. A közvetlenül előtte
futó `final5_quiet` 74,0 FPS átlagot és 54,3 FPS 1% low-t adott, a terhelt gépen futó `final3_cleanup`/`final4_cleanup`
pedig 66,0 FPS átlagot és 47,8–50,5 FPS 1% low-t. A maradék álló képkocka-költség a statikus és dinamikus
polygonokból, a játékos rigből és a HUD-ból jön.
Nem módosítottam: pályagenerálás, HUD-minimap logika, `_static` face-készlet, Meshy mesh-ek, mentések, override-ok.

## 10. Optimalizációs kör 2 (2026-12-20): látható Base/Detail fal- és padló-LOD

Cél: 60 FPS cap mellett stabil 50–60 FPS, 1% low >= 45–50 FPS, 0.1% low >= 35–40 FPS a legnehezebb
referencianézeten (26. szint, seed 4242), az új Meshy fal- és padlómodellek megtartásával. A `_static` face-készlet,
a Meshy mesh-ek és a `RA.floor_mesh`/`RA.wall_mesh` építők változatlanok; a LOD a renderelési úton, a natív face-ekből
készül. GPU-frame, VRAM, shaderek, textúrák, GPU-instancing, shadow map: **N/A** (pygame szoftver polygon-renderelő,
lapos színes polygonok, nincs textúra/shader/árnyéktérkép; a memória a processz RSS-e).

Mérő: `helper/bench_perf.py`, ugyanaz a 26. szint / seed 4242, álló és forgó kamera; nyers napló:
`sbd_analysis_output/meshy_integration/perf_optimization.json` (`schema_version: 1`, minden rekord kulcshalmaza azonos).
A táblázat csak a naplózott rekordokat hozza; a köztes körök saját, azonos felépítésű mérőszkripttel készültek
(nem naplózottak), ezért külön, dőlt betűs táblázatban szerepelnek.

| Rekord (`label`) | Álló átlag FPS | Álló 1% low | Álló mean / p99 ms | Forgó átlag FPS | Forgó 1% low | Forgó 0.1% low | Forgó mean / p99 ms | Polygon/kép | Allokáció/kép | RSS |
|---|---|---|---|---|---|---|---|---|---|---|
| Kiinduló (`final6_quiet`, 9. fejezet) | 76,1 | 56,4 | 13,3 / 16,5 | 20,6 | 17,7 | 17,7 | 48,7 / 51,3 | 8 984 | 19 541 blokk / 1 010 KiB | 493 MB |
| Base/Detail LOD + laza vetítés + tartalom-alapú árnyalás-cache (`opt2_final`) | 134,3 | 110,0 | 7,5 / 9,0 | 73,5\* | 63,7 | 63,7 | 13,7 / 15,7 | 2 265 | 4 726 blokk / 241 KiB | 501 MB |
| Átnézés utáni takarítás + far-proxy érvénytelenítés javítása (`opt2_review`) | **152,9** | **106,0** | **6,6 / 8,6** | **79,9\*** | **63,9** | **63,9** | **12,6 / 15,6** | **2 265** | **4 726 blokk / 241 KiB** | 501 MB |

\* A 60 FPS cap mellett a kijelzett átlag 60 FPS; a mért (cap nélküli) átlag 79,9 FPS (`opt2_review`) / 73,5 FPS (`opt2_final`), a leglassabb képkocka
15,6 ms (63,9 FPS), tehát a cap alatt is marad tartalék. A `opt2_review` GC-gyűjtése: álló 0/0/0, forgó 0/0/0 (gen0/1/2).
A forgó polygon-szám 8 984 -> 2 265, a csúcspontszám 8 352, az allokáció 19 541 -> 4 726 blokk/kép
(1 010 -> 241 KiB/kép). A temp mappa minden futás után törlődött (0 `sbd_perf_*`).

| Kör | Fő változtatás | Forgó átlag (cap nélkül) / mean | Polygon/kép | Státusz |
|---|---|---|---|---|
| `iter_01` | csempe-LOD: Base/Detail szétválasztás; padló 2×2 cella, fal 2×2 cella/oldal + tető (a natív face-ekből) | 56,0 FPS / 17,8 ms | 2 183 | kept (alap) |
| `iter_02` | fal-proxy finomítása 8×3 színrácsra oldalanként (a borda/recess/panel ritmus megőrzése) | 49,7 FPS / 20,1 ms | 2 592 | kept |
| `iter_03` | laza, csempénkénti csúcs-kivetítés (csak a cullingot átment face-ek csúcsai) | 59,4–60,2 FPS / 16,6–16,9 ms | 2 576 | kept |
| `iter_04` | azonos színű wall-proxy cellák vízszintes összevonása | 59,5 FPS / 16,8 ms | 2 576 | reverted (0 összevonás, 0 nyereség) |
| `iter_05` | fal-proxy 8×2 sor (kevesebb face) | 60,8 FPS / 16,5 ms | 2 457 | reverted (durvább látvány, a 8×3 a nyertes) |
| `iter_06` | fal-proxy 4×2 oszlop | 54,1 FPS / 18,5 ms* | 2 307 | reverted (blokkos falak, látványromlás) |
| `iter_07` | `light_sig`-ből a kamera-orbit pozíció kivétele, árnyalás-frissítés csak fény/láthatóság változásra; 8×3 fal | 64,8–74,5 FPS / 13,4–15,4 ms | 2 561 | kept |
| `iter_08` | végső, csendes gépen (`opt2_final` naplózott rekord) | 70,9 FPS / 14,3 ms | 2 265 | kept |
| `iter_09` | láthatóság tartalom-alapú érvénytelenítés (`frozenset` a `visible`/`explored` halmazból) + köd képkockánként a cache-elt lit színből; az új nézetbe belépő, még árnyalatlan face-ek azonnal árnyalást kapnak | 73,5 FPS / 13,7 ms | 2 265 | kept (naplózott `opt2_final`) |
| `iter_10` | átnézés: statikus köd a közös `_apply_fog`-gal, `light_sig` csak a fényekből, far-proxy frissítése dinamikus csempénél, ritka legacy csempe nem proxyzódik | 79,9 FPS / 12,6 ms | 2 265 | kept (naplózott `opt2_review`) |

\* A `iter_06` mérését a gép más terhelése éppen rontotta; a látvány miatt így is visszavonva.

Láthatósági és részletességi küszöbök:
- csempénkénti frustum-teszt (`in_view((tx+0.5, ty+0.5, 0.7), 1.8)`), `explored`/`visible` köd-teszt; a falcsempék csak a
  nyitott szomszéd felé eső oldalakat kapják (`RA.wall_mesh` maszk), a padló oldalsó lapjai már a 9. fejezetben kikerültek,
  a zárt mesh-ek hátoldali lapjait a backface-teszt dobja el;
- `detail_r = max(1,2; 3,4 - 5,0 * zoom_ratio)` csempe a kamera fókuszától; alapnagyításnál (távolság 9,5, `zoom_ratio` 0,37)
  ez 1,55 csempe: a hős körüli 3×3 csempe (9 csempe, 1 124 face) kapja a teljes natív geometriát, a többi 67 csempe
  (927 face) a Base/Detail proxyt; közelre nagyítva (zoom 0) 3,4 csempéig nő, távolra (zoom 1) 1,2 csempére csökken;
- Base/Detail proxy a natív face-ekből: padló = 2×2 sík cella terület-súlyozott színnel (a 4 nagy kőlap tónusa),
  fal = oldalanként 8×3 cella (nyolc keskeny oszlop megőrzi a borda/recess/panel ritmust, három sor az alap/panelek/felső
  sáv tónusát) + tető-fedél; minden más face (ajtó, inda, prop, dekor) változatlanul teljes marad a proxyn is;
- a proxyt csak a `_static_grid_far` tartalmazza; a teljes felbontású `_static_grid` és a tesztek által ellenőrzött
  `_static` (csempénként >= 50 face, csempe-határon belüli csúcsok) érintetlen.

Megtartott egyéb változtatások (`game/render3d/renderer3d.py`):
- a statikus csempe-vetítés laza: egyedi csúcsonként egyszer vetít, de csak ha egy cullingot átment face kéri
  (a hátoldali faloldalak és a távolság-miatt kieső face-ek csúcsai nem vetülnek ki);
- a `light_sig` nem tartalmazza többé a kamera orbit-pozícióját (célpont és távolság igen), és vetítési cache-miss
  esetén csak láthatóság-változásra állítja vissza a `_proj_dirty` csoportokat: tiszta yaw-forgatásnál a statikus
  fény- és láthatósági szín (`lit color`, slot[4]) érvényes marad, nincs képkockánkénti teljes újraárnyalás;
- a láthatósági érvénytelenítés tartalom-alapú: a vetítési kulcs és az árnyalás-cache is a `level.visible` és
  `level.explored` `frozenset` pillanatképét hasonlítja (nem az `id`-t és a hosszt), így az azonos hosszú, helyben
  módosított vagy újrahasznosított id-jű halmaz is érvénytelenít;
- a köd már nem fagy be forgatás közben: a `_shade_lit` csak fényt/láthatóságot számol, a mélységfüggő ködöt
  (`_apply_fog` képlettel azonos beágyazott számítás) minden face-nél képkockánként, a cache-elt lit színből
  alkalmazzuk, ha a nézetmélysége megváltozott; álló kameránál a mélység nem változik, a hurok kimarad;
  új nézetnél (forgatás) minden elavult lit szín azonnal frissül, álló kameránál a fényfrissítés marad a 3 csoportos;
- a natív Meshy asset-építők, a `_static` geometria, a HUD/minimap logika, a mentések és az override-ok változatlanok.

Ellenőrzés (nem a napló része):
- láthatósági tartalom-teszt: a `level.visible` halmazban ugyanazzal az id-vel és hosszal (77) kicseréltünk egy
  látható csempét egy feltárt, nem látható csempére (23,1) -> (0,0); a renderelés 2 691 pixelen változott, max 170
  csatorna-eltéréssel, tehát az érvénytelenítés tartalomra is működik;
- köd-teszt: 24 szögállásban (teljes körbeforgatás), 9,5 / 2,5 / 18,0 csempe kameratávolságnál összehasonlítottuk a
  képkockánkénti ködöt a kényszerített, teljes újraárnyalással számolt referenciával. A javítás előtt a befagyó köd
  látható eltérést adott (9,5-nél worst mean 1,061, max 94 csatorna, 16 921 pixel >10; 2,5-nél mean 4,645, 100 174
  pixel >10), a javítás után minden szögnél és távolságnál a képpont-eltérés 0 (0 px >0).

Teszt: `tests/test_render3d.py` 17 passed, 63 subtests; `test_render3d.py` + `test_meshy_asset_integration.py` +
`test_enchant_visuals.py` 41 passed, 81 subtests. Módosított fájlok: `game/render3d/renderer3d.py`,
`docs/MESHY_DUNGEON_INTEGRATION.md`, `sbd_analysis_output/meshy_integration/perf_optimization.json` (`helper/bench_perf.py` változatlan).

## 11. Optimalizációs kör 3 (2026-12-20): láthatósági maszk + teljes részletesség

Cél: az aktuális szobában (és az ajtón át közvetlenül látható szomszédos szobákban) a hős FOV/LOS maszkján belüli
MINDEN csempe teljes részletességgel (Base + Detail modellekkel), távolsági LOD-vágás nélkül jelenjen meg, miközben
a 26. szint / seed 4242 kezdőszobájának forgó nézete is 50–60 FPS között marad. GPU-frame, VRAM, shader-idő,
GPU-instancing és shadow map továbbra is **N/A**: pygame szoftver polygon-renderelő, lapos színű polygonokkal,
textúra és shader nélkül (a `perf_optimization.json` ezeket `null`-ként naplózza).

Láthatóság és részletesség:
- a `level.visible` változatlan FOV/LOS maszk (10-es sugár, 2 vak folt, `_los_tiles`, nyitott ajtón átlátás);
  a `level.update_fov`, a `level.explored`, a játékmenet és a HUD/minimap logika érintetlen;
- a renderelés kizárólag a `visible` halmazból dolgozik: az `explored`, de nem látható cellák és a nem látható szobák
  kimaradnak; a zárt belső faloldalakat a meglévő hátoldali (normál-dot) culling dobja el; a csukott/nyitott ajtó
  lapjait az `opened_doors` szerint válogatja, a rejtett boss-lépcső továbbra is kimarad;
- a látható csempék a teljes `_static_grid` face-készletükkel kerülnek be (nincs `detail_r`, `scenery_limit`,
  `detail_limit` vágás); a spektátor mód megtartja a régi LOD utat (`_static_grid_far`), a nem-spektátor fallback
  (numpy nélküli) út is visible-only és teljes részletű;
- az új Meshy fal- és padlómodellek, a `_static` geometria és az építők változatlanok; a lombkorona/falproxyzás nem
  került vissza a játékos nézetbe.

Renderelési útvonal (`game/render3d/renderer3d.py`):
- csempénkénti NumPy gyorsítótár (`_np_tile_entry`), majd a látható csempék egyetlen, a maximális csúcsszámra
  (26. szinten 8) tömött indexmátrixba rendezése (`_np_prepare_view`: kezdőszobában 12 360 face, 15 187 csúcs);
- vektorizált vetítés, near-sík és hátoldali culling, fény/árnyalás, köd, víz/láva/vízesés/kút pulzálás és
  mélységrendezés (`_np_project`, `_np_compute_colors`); a fény-cache (`_np_lit`) csak fényjelzés-változásra épül újra;
- a vetítés a teljes kamera/láthatóság/ajtó kulcsra cache-elt; álló kamerán a dinamikus face-eknél mélyebb statikus
  előtag egyetlen blittelt háttérképbe kerül (`_bg_surface`); forgatásnál a statikus és dinamikus lista összefésülve
  rajzolódik;
- a Python indexátalakítások csökkentése: a `view` előre tárolja az `I_list`/`L_list` indexlistákat, a near-teszt
  4 oszlopos kibontással + a 8-csúcsú lapok külön farokkezelésével fut, a face-mélység `einsum`, az opcionálisan
  nyitott ajtók face-maszkja cache-elt; a statikus színek csomagolt `0xRRGGBB` intként mennek a polygon rajzolóba
  (kevesebb allokáció és gyorsabb `pygame.draw.polygon`);
- a hős rig világ-geometriája mesh-enként cache-elt, a póz/eltolás 3 tizedesre kvantálva (a kézben tartott fegyver
  eltolása nem hoz létre új cache-bejegyzést minden képkockán); a cache mérete korlátozott, így nem okoz GC-csúcsot;
- `game/render3d/overrides.py`: az `overrides_path()` feloldott gyökerei modulszinten cache-eltek (nincs
  képkockánkénti `Path.resolve()`); az override-változás észlelése és a cache-ürítés változatlan;
- a `helper/bench_perf.py` és a naplóséma változatlan (`schema_version: 1`, minden rekord kulcshalmaza azonos).

Mérés (`helper/bench_perf.py`, 26. szint, seed 4242, kezdőszoba; nyers napló:
`sbd_analysis_output/meshy_integration/perf_optimization.json`). A fő táblázat csak naplózott rekordokat hoz:

| Rekord (`label`) | Álló átlag / 1% / 0.1% FPS | Álló mean / CPU ms | Forgó átlag / 1% / 0.1% FPS | Forgó mean / CPU ms | Polygon / csúcs (forgó) | Frame-alloc (forgó) | RSS |
|---|---|---|---|---|---|---|---|
| Kiinduló LOD (`room_vis_before`) | 116,96 / 98,21 / 98,21 | 8,60 / 8,33 | 60,09 / 53,08 / 53,08 | 16,71 / 16,67 | 2 265 / 8 352 | 4 726 blokk / 247 KiB | 495,2 → 500,7 MB |
| Visible-only teljes részlet (`room_vis_full_detail`) | **98,63 / 82,36 / 82,36** | **10,18 / 10,42** | **54,99 / 50,98 / 50,98** | **18,21 / 17,71** | **8 984 / 33 297** | **22 515 blokk / 865 KiB** | 512,2 → 520,5 MB |

Kiegészítő naplózott adatok: a forgó nézet CPU-ekvivalens átlaga 59,7 FPS, a leglassabb képkocka 19,61 ms
(`p99` 19,61 ms); álló nézet p99 11,82 ms, max 12,14 ms. Frame-alloc: álló 1 256 blokk / 59,4 KiB (előtte
750 blokk / 45,5 KiB), forgó 22 515 blokk / 865,7 KiB (előtte 4 726 blokk / 246,5 KiB). Draw callok: forgó
8 984 polygon, 33 297 polygon-csúcs (`triangles_approx` 15 329), 8 vonal, 10 kör, 134 rect; álló 8 596 polygon,
31 913 csúcs, 14 721 közelítő háromszög. GC: álló és forgó 0/0/0 (gen0/1/2). GPU-frame, VRAM, shader-idő,
GPU-instancing: `null` = N/A (szoftver renderelő). A teljes részletesség a naplózott forgó polígonszámot
2 265-ről 8 984-re emelte (a kezdőszobában 77 látható csempe, 12 360 statikus face), az átlagos forgó FPS így is
54,99 (1% low 50,98), ami a kért 50–60 FPS sávban van.

Köztes, nem naplózott mérések (külön, dőlt táblázat; azonos mérőeszköz, `--no-save`):

| Kör | Változtatás | Álló átlag FPS | Forgó átlag FPS | Forgó 1% low | Megjegyzés |
|---|---|---|---|---|---|
| `proto_1` | első NumPy vektorizált statikus út | 57,9 | 45,4 | — | ajtók és 8-csúcsú lapok még külön úton |
| `proto_2` | ajtók/8-csúcsúak az egységes NumPy batchben | 92,2 | 48,2 | 44,7 | háttér-cache 4 068 face-szel |
| `iter_1` | `io4` indexátadás + override-útvonal cache + első hős-rig cache | 97,5 | 50,7 | 32,7 | a korlátlan hős-cache GC-csúcsot okozott → javítva |
| `iter_2` | előre tárolt `I_list`/`L_list` + korlátos, rész-enkénti hős-cache | 91,0 | 51,7 | 45,1 | a cache kulcsa még a változó kéz-eltolást tartalmazta → javítva |
| `iter_3` | hős-cache mesh-id szerint, kvantált póz/eltolás | 96,9 | 51,0 | 48,0 | 24 526 blokk/kép allokáció |
| `iter_4` | csomagolt RGB int statikus színek | 96,7 | 53,0 | 48,3 | 22 515 blokk/kép |
| `iter_5` | 4 oszlopos near-teszt + hosszú farok, `einsum` mélység, ajtó-maszk cache | 97,6 | 55,7 | 49,6 | max 20,2 ms; `iter_5b` ismétlés: 54,9 FPS / 51,7 1% low |

Ellenőrzés:
- `pytest tests/test_render3d.py tests/test_meshy_asset_integration.py tests/test_enchant_visuals.py -q`:
  41 passed, 81 subtests;
- `python main.py --smoke-test --seed 4242`: `Smoke test OK - floor=1, zone=Csatornarendszer, entities=5, seed=4242`;
- pixel-összehasonlítás a NumPy útvonal és a kényszerített fallback (`renderer3d.np = None`) között a 26. szint
  kezdőszobájában: 0 eltérő pixel a 921 600-ból (max csatornaeltérés 0); nyitott (30,5) ajtóval, a szomszédos
  szobára átlátva (119 látható csempe, 437 ajtó-face maszkban): szintén 0 eltérő pixel;
- a `room_vis_full_detail` mérésben a statikus face-ek száma 247 611 (a teljes épület), a látható nézet 12 360 face-t
  tartalmaz; a fallback és a spektátor út változatlanul működik.

Módosított fájlok: `game/render3d/renderer3d.py`, `game/render3d/overrides.py`,
`docs/MESHY_DUNGEON_INTEGRATION.md`, `sbd_analysis_output/meshy_integration/perf_optimization.json`
(`helper/bench_perf.py` és a tesztek változatlanok).

