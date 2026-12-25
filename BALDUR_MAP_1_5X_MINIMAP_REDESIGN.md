# Shattered Baldur Dungeon – 1,5× szobaszám, 1,25× loot és különleges ellenfelek + új minimap

Dátum: 2026-12-25
Python játékrepó: `C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e`
Branch: `feat/baldur-map-redesign-11k-viewer` (kiinduló commit: `e87b667`; a változtatások nincsenek commitolva)

## 1. Repó-határok és SPD-referencia

- Ebben a körben **kizárólag a Python játékrepó** változott.
- Az SPD / Java repó (`C:\Users\reuco\Downloads\spd-3.3.8`, branch `feat/baldur-map-redesign-and-floor-viewer`, HEAD `44008d9`) **nem lett módosítva és nem lett futtatva** ebben a körben; a working tree a korábbi körök változtatásait tartalmazza. A `home` repó nem lett érintve.
- Az SPD referenciamappák elérhetők és olvasásra lettek használva: `spd_analysis_output\maps`, `spd_analysis_output\batches\batch_10001_11000`, `spd_analysis_output\deep_reports`, `spd_analysis_output\room_catalog`, `depth_analysis.json`, `BALDUR_FLOOR_VIEWER_AND_MAP_REDESIGN.md`, `SEED_ANALYZER_DOCUMENTATION.md`.
- A szakadék-/víz-átültetés (célterület-alapú összefüggő szakadékfoltok, víz előtti elhelyezés, egyenes `water_bridge` nyílások, 0-1 BFS bejárhatóság, fallback spawn, 5/10/15/20/25 boss-szinteken nincs szakadék, a 12. és 22. szint régiós szakadékaránya változatlan) már a kiinduló `e87b667` commitban benne volt, ezt a kör nem írta át.
- Előző build (referencia a szorzókhoz, 10 seed × 26 szint, `e87b667`): átlagos szintek (1–4, 6–9, 11–14, 16–19, 21–25) – szobák `13,6714` (alap `9,6667`, azaz 1,4143×), loot `29,5190`, tárgy `11,5857`, láda `4,8333`, csontkupac `2,9238`, ládatartalom `15,0095`, ellenség `10,3667`, különleges ellenség `1,3381` (elit `1,2810`, ritka `0,0667`).

## 2. Érintett generátor-fájlok és konstansok

| Fájl | Változás |
|---|---|
| `game/core/map_profiles.py` | `ROOM_MULTIPLIER = 1.5`, `LOOT_MULTIPLIER = 1.25`, `SPECIAL_ENEMY_MULTIPLIER = 1.25`, `ELITE_CHANCE = 0.12`, `RARE_VARIANT_CHANCE = 0.02`, `LEGACY_ROOM_REFERENCE_FACTOR = 1.41` |
| `game/core/dungeon_generator.py` | a konstansok importja és re-exportja; `ROOM_COUNT_FACTOR = (ROOM_MULTIPLIER, ROOM_MULTIPLIER)`; `room_count_target()`; `loot_scaled_amount()`; `scaled_elite_chance()`; `scaled_rare_chance()`; `_populate`; `_place_loot`; `_floor_loot_deck`; `_place_props`; valamint a tesztek által talált robusztussági javítások (`_scatter_toward_stairs`, `_decorate_altar`, `_decorate_water_bridge`, `_relocate_sealed_objects` utáni végső loot-elválasztás) |
| `tools/compare_floor_profiles.py` | szoba/loot/különleges ellenség metrikák és arányok, `PREVIOUS_BUILD` referencia-konstansok, összesítő |

### 2.1. Konstansok és működés

- **`ROOM_MULTIPLIER = 1.5`** – `room_count_target(zone, seed, depth) = clamp(floor(zone.room_count * 1.5 + 0.5), ROOM_COUNT_RANGES[zone.key])`. A célérték seed-független és fix (half-up kerekítés). Régiós ablakok változatlanok: sewers `(8,14)`, prison `(10,18)`, caves `(11,21)`, dwarven `(14,24)`, hell `(16,27)`, final `(1,6)`. Célok: 8→12, 10→15, 11→17. A 25. szint SPD-referencia layout (5 szoba) és a boss-szintek (5, 10, 15, 20) változatlanok.
- **`LOOT_MULTIPLIER = 1.25`** – `loot_scaled_amount(base, rng, multiplier=LOOT_MULTIPLIER)`: egész rész + a tört rész valószínűségével +1 (pontos átlag ×1,25). A `_place_loot` saját determinisztikus streamet használ (`random.Random(derive_seed(seed, floor) ^ 0x10071)`), ezzel skálázza a véletlen tárgyszámot, a 2 ételt és az 1 felszerelést; a `_floor_loot_deck` ugyanezt a streamet játssza vissza. A `_place_props` láda-/csontkupac-kvóta leválasztva: `furnished = floor(0.55 * LOOT_MULTIPLIER * max(1.0, zone.room_count * LEGACY_ROOM_REFERENCE_FACTOR - 3) + 0.5)` szobát választ (rng.shuffle, első `furnished`), a láda tartalma `loot_scaled_amount(rng.randint(1, 3), rng)`, az étel-esély `min(1.0, 0.8 * LOOT_MULTIPLIER) = 1.0`. A szobaszám növekedése így nem húzza fel automatikusan a lootot.
- **`SPECIAL_ENEMY_MULTIPLIER = 1.25`** – `scaled_elite_chance() = min(1.0, 0.12 * 1.25) = 0.15`, `scaled_rare_chance() = min(1.0, 0.02 * 1.25) = 0.025`; a `_populate` mindhárom spawn-ágában ezek az esélyek használatosak. A bestiary default ritka-esély (0.02) változatlan (`test_rare_variants_stay_two_percent`). A különleges ellenség aránya elméletileg `0.15 + 0.85*0.025 = 0.17125` a régi `0.12 + 0.88*0.02 = 0.1376` helyett, azaz 1,2445×.
- **Speciális szobák:** a keret továbbra is legfeljebb 3 szoba/szint; a megnövelt szobakészletből választanak (kevés szakadékos szoba előnyben). A `_decorate_water_bridge` mostantól egybejáratos (1.5× layouton gyakori) szobáknál is épít L alakú vízösvényt a fal mentén, és a további nyílásokat a szegélyen köti be, így a víz-híd szobatípus minden futásban megjelenik. Az `_decorate_altar` a szoba belső teréről választ (nem a peremről), mert a `_secure_passages` a peremi nyílásokat védve eltávolította volna az oltárt. A `_scatter_toward_stairs` szélesebb determinisztikus fallback-sweepet kapott, és a `_normalize_ground_only_loot` után újra lefut a `_separate_loot_from_containers`, így a kvótás tárgyak és a láda/csontkupac elkülönülés minden seeden tartott.
- **Seed-determinizmus:** a szorzók fixek, a layout továbbra is seed-alapú; a `_floor_loot_deck` visszajátszás determinisztikus maradt.

## 3. Mért arányok (`tools/compare_floor_profiles.py`, generátor)

Futtatás: `python tools/compare_floor_profiles.py --seeds 10` (alapértelmezett szintlista), valamint a teljes nem-boss/nem-final szintlistával (`--floors 1,2,3,4,6,7,8,9,11,12,13,14,16,17,18,19,21,22,23,24,25`) `--seeds 10` és `--seeds 20` beállítással. A teljes ordinárium 20 szintjéből a szoba-arány 20 szintre (a 25. SPD-referencia kihagyásával), a loot és a különleges ellenség 21 szintre (a 25.-kel együtt, mert ott is van loot/ellenség) számolódik.

| Minta | Szobák / alap (`zone.room_count`) | Loot / előző build (29,5190) | Különleges ellenség / előző build (1,3381) |
|---|---:|---:|---:|
| 10 seed, teljes ordinárium | **15,26 / 9,60 = 1,590×** | **36,60 → 1,240×** | **1,710 → 1,278×** |
| 20 seed, teljes ordinárium | **15,20 / 9,60 = 1,584×** | **36,06 → 1,222×** | **1,629 → 1,217×** |
| 10 seed, minden átlagos szint (25. is, `sbd_measure_gen.py`) | 14,77 / 9,67 = 1,528× | 36,60 → 1,240× | 1,710 → 1,278× |

- **Szobák:** a célzott `room_count_target` pontosan 1,5× alap (8→12, 10→15, 11→17); a tényleges generált szobaszám 1,58–1,59×, mert a célon felül a további plusz helyiségek (50% eséllyel gyémánt-vaul, illetve a 6., 11., 16., 21. szinten a bolt-szoba) is bekerülnek a `level.rooms`-ba. Az előző buildhez képest a szobaszám 13,67 → 15,26 (1,116×). A boss-szintek (5, 10, 15, 20) és a 25. SPD-referencia (5 szoba) változatlanok; a 26. szint fix 5 szoba.
- **Loot:** 29,52 → 36,60 (10 seed), illetve 36,06 (20 seed), azaz 1,22–1,24×, a kért „legfeljebb ~1,25×” korláton belül. Összetevők (10 seed): tárgy 11,59 → 12,96 (1,12×), láda 4,83 → 5,68 (1,17×), csontkupac 2,92 → 3,64 (1,24×), ládatartalom 15,01 → 20,00 (1,33×). Az új szobák nem hoznak automatikus extra lootot: a láda-/csontkupac-kvóta a régi szobaszám-referenciához (`LEGACY_ROOM_REFERENCE_FACTOR = 1.41`) van kötve, a tárgyak és a ládatartalom pedig fix `LOOT_MULTIPLIER = 1.25` szorzóval skálázódnak.
- **Különleges ellenségek:** elit vagy ritka változat, 1,34 → 1,71 (10 seed, 1,278×) / 1,63 (20 seed, 1,217×); az elméleti esélyarány 1,2445× (0,17125 / 0,1376), a mintafluktuáció ±5%. Az alap ellenségszám nem skálázódott (10,37 → 10,50 / 10,60).

### 3.1. Szintenkénti bontás (10 seed átlag, teljes ordinárium)

| Szint | Szobák | Alap | Szoba/alap | Loot | Tárgy | Láda | Csont | Ellenség | Különleges | Elit | Ritka |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 12,6 | 8 | 1,57× | 33,4 | 12,3 | 4,9 | 3,0 | 3,6 | 0,5 | 0,5 | 0,00 |
| 2 | 12,4 | 8 | 1,55× | 31,2 | 12,9 | 4,3 | 3,5 | 4,6 | 1,0 | 0,9 | 0,10 |
| 3 | 12,4 | 8 | 1,55× | 33,6 | 10,5 | 6,3 | 2,4 | 3,9 | 0,7 | 0,7 | 0,00 |
| 4 | 12,7 | 8 | 1,59× | 37,0 | 18,0 | 4,2 | 2,9 | 4,8 | 1,2 | 1,1 | 0,10 |
| 6 | 13,3 | 8 | 1,66× | 29,3 | 13,0 | 3,3 | 2,9 | 9,1 | 1,2 | 1,1 | 0,20 |
| 7 | 12,7 | 8 | 1,59× | 35,4 | 12,0 | 5,6 | 2,1 | 6,0 | 1,7 | 1,6 | 0,10 |
| 8 | 12,7 | 8 | 1,59× | 32,9 | 11,7 | 4,9 | 4,7 | 7,5 | 1,8 | 1,7 | 0,10 |
| 9 | 12,7 | 8 | 1,59× | 35,9 | 11,7 | 6,6 | 2,1 | 7,2 | 1,1 | 1,1 | 0,00 |
| 11 | 18,2 | 11 | 1,65× | 49,0 | 17,5 | 6,9 | 4,6 | 9,2 | 1,5 | 1,3 | 0,20 |
| 12 | 17,5 | 11 | 1,59× | 37,8 | 12,1 | 6,3 | 5,0 | 12,9 | 1,7 | 1,6 | 0,10 |
| 13 | 17,3 | 11 | 1,57× | 35,4 | 11,5 | 5,4 | 3,8 | 10,3 | 1,6 | 1,5 | 0,10 |
| 14 | 17,3 | 11 | 1,57× | 43,0 | 11,7 | 7,5 | 6,0 | 10,4 | 1,0 | 1,0 | 0,00 |
| 16 | 16,0 | 10 | 1,60× | 27,3 | 11,1 | 3,8 | 3,3 | 12,1 | 0,9 | 0,9 | 0,00 |
| 17 | 15,7 | 10 | 1,57× | 42,8 | 18,4 | 5,2 | 4,5 | 12,4 | 2,0 | 1,9 | 0,10 |
| 18 | 15,4 | 10 | 1,54× | 47,3 | 12,4 | 9,6 | 3,5 | 15,4 | 2,4 | 2,3 | 0,10 |
| 19 | 15,4 | 10 | 1,54× | 34,3 | 12,6 | 5,0 | 3,8 | 13,0 | 2,9 | 2,8 | 0,10 |
| 21 | 18,1 | 11 | 1,65× | 36,9 | 12,5 | 6,2 | 4,9 | 15,3 | 3,0 | 3,0 | 0,00 |
| 22 | 17,7 | 11 | 1,61× | 38,1 | 11,7 | 7,0 | 4,6 | 14,7 | 1,3 | 1,3 | 0,00 |
| 23 | 17,5 | 11 | 1,59× | 39,9 | 14,0 | 5,7 | 4,4 | 15,2 | 2,5 | 2,5 | 0,00 |
| 24 | 17,6 | 11 | 1,60× | 53,3 | 13,9 | 9,5 | 4,4 | 16,9 | 3,0 | 3,0 | 0,00 |
| 25 | 5,0 | 11 | 0,45× | 14,7 | 10,7 | 1,0 | 0,0 | 16,0 | 2,9 | 2,9 | 0,00 |

Boss-szintek: 5. (8 szoba, 0 loot, 0 különleges), 10. (7, 0, 0), 15. (5, 0, 0), 20. (5, 0, 0); 26. szint: 5 szoba, 0 loot, 5 ellenség. Szakadékarányok: a 4–11. fejezeti átültetés változatlan; a `test_region_chasm_density` (12. és 22. szint régiós identitása) és a boss-szint szakadékmentességi tesztjei zöldek.

## 4. Minimap: nagyobb, zoomolható, pan-olható, átméretezhető, perzisztens

### 4.1. Érintett fájlok

- `game/ui/minimap.py` – a `Minimap` osztály teljes átírása (geometria, zoom/pan, fogantyúk, gombok, beállítások, rajzolás).
- `game/game.py` – egér-/görgő-kezelés a minimap fölött (`_minimap_mouse_down`, `_minimap_action`, `_on_motion`, `_on_release`, `_wheel_zoom`), billentyűk (`M`, `-`, `=`, `N`), mentés (`persist_settings` → `"minimap"`), betöltés (`Game.__init__` → `apply_settings`), felbontásváltás (`_configure_viewport` → `clamp_to_viewport`), kattintásos utazás (`tile_at` / `_minimap_travel`).
- `game/ui/hud.py` – a felső „Követő / Mentés / Menü” gombsor a minimap alsó széle alá csúszik (`top = max(176, minimap.rect.bottom + 8)`), így a nagyobb/átméretezett minimap sem takarja el őket.
- `game/ui/new_floor_viewer.py` – a súgó és a modul-docstring felsorolja a minimap-kezelőszerveket; a viewer `[` `]` `Home` `End` `J` `H` billentyűi érintetlenek.
- `tests/test_minimap_controls.py` – új tesztek (lásd 5. fejezet).

### 4.2. Méretek, zoom, pan, átméretezés

| Elem | Érték / viselkedés |
|---|---|
| Alapméret | `DEFAULT_WIDTH = 320`, `DEFAULT_HEIGHT = 220` (a régi 224×156 helyett) |
| Min/max méret | `MIN_WIDTH = 200`, `MIN_HEIGHT = 140`, `MAX_WIDTH = 640`, `MAX_HEIGHT = 460`; a nézetablakhoz is clampelődik (`view_width - 32`, `view_height - 28`) |
| Méretpresetek | `SIZE_PRESETS = ((220,160), (320,220), (420,290), (520,360))` – a `Mér` gomb / `N` billentyű lépteti, a nézetbe nem férő preseteket kihagyja |
| Zoom | `MIN_ZOOM = 1.0` (100% = a teljes szint befér), `MAX_ZOOM = 4.0`, lépés `ZOOM_STEP = 1.25`; gombok `−` / `+`, `1:1` reset, billentyűk `-` / `=` (és `+`), görgő a minimap fölött |
| Pan | bal/közép/jobb egérgombos húzás a térképen; húzás közben `follow = False`; a nézet a térkép szélein belül marad (`_clamp_pan`) |
| Follow-lock | `follow = True` alapból: a nézet középpontja a hős csempéje; `Köv` gomb vagy `M` billentyű vált és középre állítja a hőst |
| Átméretezés | bal alsó sarok (`corner`), bal szél (`left`), alsó szél (`bottom`) fogantyú; húzás közben azonnal clampel `MIN`/`MAX` és nézetablak közé; a sarokban átlós vonalak jelzik |
| Zoom horgony | nagyításkor a görgő alatti csempe a helyén marad, ha a follow ki van kapcsolva |
| Kirajzolt tartalom | felfedezett csempék (fal, padló, ajtó nyitva/zárva, víz, láva, iszap, szakadék, oszlop, szobor, törmelék), ládák, csontkupacok, tárgyak, oltárok, kút, boss, ellenségek (látótérben, illetve Mind Vision esetén mindenhol cián színnel), kristályok, lépcsők (le arany / fel cián, csak felfedezve), kattintásjelölő, hős; fejlécben „N. szint” és „le / fel”, láblécben gombok és zoom% |

### 4.3. Mentett beállítás-kulcsok

A `settings.json` `"minimap"` objektuma (a meglévő `game.paths.load_settings` / `save_settings` rendszeren át, `Game.persist_settings()` írja):

```json
"minimap": {
  "width": 320,
  "height": 220,
  "zoom": 1.0,
  "pan_x": 28.5,
  "pan_y": 29.5,
  "follow": true
}
```

- `width`, `height` – a panel mérete pixelben (clamp: `MIN_WIDTH..max_width`, `MIN_HEIGHT..max_height`).
- `zoom` – 1.0..4.0.
- `pan_x`, `pan_y` – a nézetközéppont csempe-koordinátái (tört érték); betöltéskor ±10000 közé clampelődik, majd az első rajzoláskor a térkép/nézetablak határai közé.
- `follow` – logikai; ha `true`, a pan a hős csempéjére állítódik.
- Hibás/tűnt típusú értékek (szöveg, `None`, hiányzó kulcs) alapértékre esnek vissza. Betöltés (`apply_settings`) és minden felbontásváltás (`clamp_to_viewport`) clampel, így a minimap nem kerülhet a képernyőn kívülre.

### 4.4. Integráció

- **Normál játék:** a `game.py` a `playing` módban a minimap fölötti minden egérgombot, görgőt és húzást a minimapnak ad át; a rövid bal klikk továbbra is csak felfedezett, járható csempére állít útvonalat (`_minimap_travel`, nincs teleport). A kamera zoomja a minimapon kívül változatlanul működik.
- **NewFloorViewer:** ugyanaz a `Game` példány és minimap; a `M` / `-` / `=` / `N` billentyűk és az egérkezelés a viewerben is működnek, a viewer `[` `]` `Home` `End` `J` `H` billentyűi és a végtelen stamina / sebezhetetlenség (`viewer_invulnerable`, `godmode`, stamina-visszatöltés) nem sérülnek – a `tests/test_new_floor_viewer.py` és az új integrációs teszt is ezt ellenőrzi.
- A súgópanel szövege: „Minimap: görgő = zoom, húzás = tolás, sarokfogantyú = átméretezés” és „Minimap: M = követés/középre   - / + = zoom   1:1 gomb = 100%   N = méret”.

## 5. Tesztelés

### 5.1. Automatikus tesztek

Új tesztek:

- `tests/test_generation_multipliers.py` (6 teszt): a három névvel ellátott konstans és re-exportjuk; `ROOM_COUNT_FACTOR` alias; `room_count_target` fix half-up kerekítés és ablak-clamp, seed-függetlenség, konkrét célok (8→12, 10→15, 11→17); `loot_scaled_amount` pontos várható értéke (3→3,75; 2→2,5; 1→1,25); `scaled_elite_chance()=0.15`, `scaled_rare_chance()=0.025`, függetlenség a `ROOM_MULTIPLIER`-től; `_floor_loot_deck` és a generált szintek determinizmusa; generált szobák (1,42–1,68×) és különleges ellenség arány (~0,171) ellenőrzése 5 seed × 6 szinten.
- `tests/test_minimap_controls.py` (15 teszt): nagyobb alapméret, beállítás-körjárat és clampelés (óriás/kistestű/hibás értékek, kis nézetablak), zoom határok és reset, görgő csak a panel fölött, pan + follow kikapcsolás és visszaközpontosítás, pan clamp a térkép szélein, sarokfogantyús átméretezés és clamp, gombok (zoom, 1:1, follow, méret), `tile_at` geometria, preset-léptetés kis nézetablakban, `Game`-szintű perzisztencia és újraindítás utáni betöltés (`DOTEYE_SETTINGS_DIR` temp mappával), felbontásváltás clampelése, `NewFloorViewer`-integráció (görgő, átméretezés, reset, follow, végtelen stamina és sebezhetetlenség megmarad).

Futtatott releváns tesztcsomag (egyben):

```
python -m pytest -q tests/test_dungeon_spec.py tests/test_spd_parity_85.py \
  tests/test_special_rooms.py tests/test_final_polish.py tests/test_dungeon.py \
  tests/test_new_systems.py tests/test_new_floor_viewer.py tests/test_balance_update.py \
  tests/test_levitation_mind_vision.py tests/test_generation_multipliers.py \
  tests/test_minimap_controls.py
```

Eredmény: **192 passed, 2730 subtests passed** (456,71 s).

A szorzók/helyreállító javítások közben felmerült és javított regressziók:

1. `test_exact_quota_per_region_and_floor_plan` (seed 991, 21. szint): a sűrűbb 1.5× layouton a `_scatter_toward_stairs` nem talált helyet az `upgrade_scroll`/`strength_potion` számára → szélesebb determinisztikus fallback-sweep (összes szoba, majd az egész elérhető padló, a lépcsőhöz legközelebb először).
2. `test_no_loose_loot_on_or_beside_chests_and_bone_piles` (seed 4242, 19. szint): a `_relocate_sealed_objects` áthelyezett egy csontkupacot a `floor_key` mellé → a `_normalize_ground_only_loot` után újra lefut a `_separate_loot_from_containers`.
3. `test_each_type_decorates_its_room` (seed 4242, 23. szint, `altar`): a `_secure_passages` a szoba pereméről eltávolította az oltárt → a `_decorate_altar` belső csempét választ (a (49,37) oltár megmarad).
4. `test_every_type_appears_over_a_run`: a `water_bridge` dekorátor csak olyan szobát fogadott el, amelynek vízszintes és függőleges nyílása is van; az 1.5× layouton sok a egybejáratos szoba → egybejáratos L-vízösvény és a további nyílások szegély menti bekötése. A seed 4242 futásban a `water_bridge` a 7. és 13. szinten jelenik meg, mind a 19 típus látható.

Az első (javítás előtti) teljes releváns futás 4 hibát talált (fent); a javítások után a fenti teljes csomag 192/192 teszttel és 2730 altszttesztel zöld.

### 5.2. Headless smoke és vizuális ellenőrzés

A `NewFloorViewer`-t dummy SDL videó- és audiómeghajtóval futtattam (`SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy`, ideiglenes `DOTEYE_SETTINGS_DIR`), `Game(seed=4242)` + `start_floor_viewer` példánnyal; a képeket `game.draw(); game.present(); pygame.image.save(game.screen, ...)` készítettem és meg is néztem:

- Alapállapot: 1., 5., 12., 20., 25., 26. szint betöltve, kirajzolva, a minimap 320×220 méretben a jobb felső sarokban (`rect = [944, 12, 320, 220]`), a „Követő / Mentés / Menü” sor alatta, átfedés nélkül. A viewer minden szinten sebezhetetlen maradt, a stamina 50/50.
- 12. szint, tényleges minimap-kezelés a játék kezelőin keresztül: görgő kétszer → zoom 1,5625; bal húzás → pan (35,36; 23,1), follow kikapcsolva; sarokfogantyú húzás → méret 320×220 → 390×270; `Köv` gomb → follow vissza (középen a hős); 10× görgő le → zoom 1,0; `+` gomb → 1,25; majd mentett állapot: `width 420, height 290, zoom 1,953, pan_x 28,5, pan_y 29,5, follow true`. A képernyőn a nagyobb (420×290) minimap, a hozzá igazodó gombsor és a 195%-os zoom is látható.
- Újraindítás: új `Game(seed=4242)` + `start_floor_viewer(depth=12)` → a betöltött minimap-beállítások pontosan megegyeznek a mentettel (`matches_saved = true`), a kirajzolt kép a 420×290-es, 195%-os, hőst követő minimapot mutatja; a viewer sebezhetetlenség megmaradt.
- Normál játék (`start_new_game`, nem viewer, friss beállításmappa): 320×220-as alap minimap, a gombsor alatta, nincs átfedés.
- A `H` súgó a viewerben mutatja az új minimap-sorokat. A `le / fel` és a `Köv` / `Mér` feliratokat ASCII-re cseréltem, mert a korábbi szimbólumok (▼/▲/◎/⤢) a játék betűkészletével nem jelentek meg megfelelően.

Megjegyzés: a vizuális ellenőrzés dummy SDL-lel, a játék saját rajzoló útján (`draw` + `present`) készült; élő ablakban nem lett végigjátszva. A temp screenshotok a `%TEMP%\sbd_visual\` mappában készültek és a munka végén törlésre kerültek.

### 5.3. Reprodukálás

```
python tools/compare_floor_profiles.py --seeds 10
python tools/compare_floor_profiles.py --seeds 10 --floors 1,2,3,4,6,7,8,9,11,12,13,14,16,17,18,19,21,22,23,24,25
python tools/compare_floor_profiles.py --seeds 20 --floors 1,2,3,4,6,7,8,9,11,12,13,14,16,17,18,19,21,22,23,24,25
python -m pytest -q tests/test_new_floor_viewer.py tests/test_generation_multipliers.py tests/test_minimap_controls.py
```

### 5.4. Ismert korlátok / eltérések

- A generált szobák mért aránya 1,58–1,59× az alaphoz képest (nem pont 1,50×), mert a célzott `room_count_target` (1,5×) fölött a plusz gyémánt-vaul (50%) és a bolt-szoba (6., 11., 16., 21. szint) is bekerül a szobák közé. A célképlet és a clamp változatlanul 1,5×-es; ha a plusz helyiségek beszámítása nem kívánt, a `room_count_target` elé külön kompenzáció kellene.
- A 20 seedes minta loot-aránya 1,222× (10 seeden 1,240×), a különleges ellenségeké 1,217× (10 seeden 1,278×); ezek a véges minta ingadozása mellett a beépített 1,25× szorzók körül vannak (elméleti érték: loot 1,25×, különleges 1,245×).
- A 25. szint (SPD referencia, 5 szoba) és a boss-szintek szándékosan nem kaptak 1,5× szobaszámot.

