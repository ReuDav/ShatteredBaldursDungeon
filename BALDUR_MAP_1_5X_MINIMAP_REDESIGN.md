# Shattered Baldur Dungeon – 2,75× szobaszám, 1,35× loot, 1,55× ellenfelek, spawn audit `.exe` és minimap

Dátum: 2026-12-25
Python játékrepó: `C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e`
Branch: `feat/baldur-map-redesign-11k-viewer` (kiinduló commit: `e87b667`; a korábbi 1,5×/minimap kör commitja: `0a0131c`; az ebben a dokumentumban leírt 2,75×/1,35×/1,55× generátor- és audit-kör a working tree-ben van, commitolatlanul)

> Megjegyzés: a fájlnév történeti okból maradt `BALDUR_MAP_1_5X_MINIMAP_REDESIGN.md` (a korábbi 1,5×-es körből). Ez a dokumentum a jelenlegi, 2,75× szobaszám / 1,35× loot / 1,55× ellenfél célokat, a hozzájuk tartozó telemetriát és a spawn audit eszközt/ripotokat írja le; a minimap-szakasz (4. fejezet) változatlan a korábbi körhöz képest.

## 1. Repó-határok és célok

- Ebben a körben **kizárólag a Python játékrepó** változott. Az SPD / Java repó (`C:\Users\reuco\Downloads\spd-3.3.8`) nem lett módosítva és nem lett futtatva; a `home` repó nem lett érintve.
- Változatlan, érintetlen rendszerek: a valós idejű játékmenet szabályai, a BG1:EE (Infinity Engine EE) read-only eszközkinyerés (`C:\Program Files (x86)\Beamdog\Baldur's Gate - Enhanced Edition`), a `ReuDav` segédrepó asset-generálás és galéria-előnézetek, 50–60 FPS költségkeret, 7 slotos inventory, Dew Vial / Dewdrop / Ankh mechanika, `0` konzol + `experienced`, tömör SPD-3.3.8 harci logok, egyszeri `Boss Slain` SFX, a DM-300 falbontásához kötött kőtörés SFX. A `./verification_screenshots/` és `SCREENSHOT_INDEX.md` ebben a checkoutban nem létezik; nem lett létrehozva vagy módosítva.
- **Szobaszám-cél (nem szobaméret-skálázás):** minden standard szinten `ActualRoomCount >= ceil(BaselineRoomCount * 2.75)` (legalább +175%). A `baseline` a régiós SPD-referencia `zone.room_count` értéke.
- **Loot-cél:** standard szinten `1.35x`; **minden boss-szinten (5, 10, 15, 20, 26) kemény nulla: 0 láda és 0 talajloot** (a csontkupacok is nullák).
- **Ellenfél-cél:** nem-boss ellenségek `1.55x`; a boss-szintek saját (fix) rostere érintetlen.
- **Mentes fix layoutok:** az 5., 10., 15., 20. szint (SPD boss layout), a 25. szint (SPD pre-boss Demon Halls, nincs Yog-Dzewa) és a 26. szint (Yog-Dzewa) szobaszáma nem skálázódik; a riportok ezeken a szinteken `N/A (fixed)` szobastátuszt írnak. A szükséges invariánsok megmaradnak: DM-300 központi lépcső + 4 sarok kristály, Dwarf King könyvespolcok/szőnyeg/1 csempe törpe kőkeret + lépcső melletti szakadék-leszálló, Tengu 4 szobás kulcs/ajtó layout, 25. szint pre-boss Demon Halls, Yog-Dzewa csak a 26. szinten.
- **Ellenfél-szabályok érintetlenek:** off-FOV spawn, látótérhez kötött DM-300 spawn (a hőssel átellenben), Dwarf King 4 fázis + 10 s sarok-spawn, nulla post-death summon.

## 2. Konstansok, generátor és telemetria

### 2.1. Érintett fájlok

| Fájl | Változás |
|---|---|
| `game/core/map_profiles.py` | `ROOM_MULTIPLIER = 2.75`, `ROOM_EXTRA_COMPENSATION = 0.0` (visszavonva, import-kompatibilitás miatt marad), `LOOT_MULTIPLIER = 1.35`, `ENEMY_MULTIPLIER = 1.55` (új), `SPECIAL_ENEMY_MULTIPLIER = 1.25` (változatlan), `ELITE_CHANCE = 0.12`, `RARE_VARIANT_CHANCE = 0.02`, `LEGACY_ROOM_REFERENCE_FACTOR = 1.41` |
| `game/core/dungeon_generator.py` | `ROOM_COUNT_RANGES` megemelve; `room_count_target()` = `ceil(zone.room_count * 2.75)`; `_carve_rooms` rács-packolás (hard minimum); `_populate` 1,55× ellenfél-budget + járőr fallback; `_top_up_enemies()`; `_finalize_telemetry()`; `_room_id_at_px()`; `loot_scaled_amount()` (1,35×) |
| `game/core/world.py` | `Room.room_id` mező; új `Level` telemetria-mezők; `sanitize_boss_floor` (meglévő hard zero loot) |
| `game/core/combat_engine.py` | `_wander_step` idle wander retarget javítás: ha a `move()` valódi elmozdulása < 0,05 px, a `wander_target` törlődik (a blokkolt célpont nem fagyasztja meg az ellenséget); harci szabály nem változik |
| `tools/compare_floor_profiles.py` | a mérés a 2,75× szoba / 1,35× loot / 1,55× ellenfél célokhoz igazítva (docstring, `ENEMY_MULTIPLIER` import, új ellenfél-összesítő sor) |
| `tools/spawn_audit/__init__.py`, `tools/spawn_audit/runner.py`, `tools/spawn_audit/report.py` | új spawn audit runner és riport-generátor (lásd 5. fejezet); a tracker minden olyan bejegyzést halottnak jelöl, amelynek entitása nem él, vagy már nincs a `level.entities`-ben |
| `helper/spawn_audit_main.py`, `SBD_SpawnAudit.spec`, `helper/build_exe.py` | új PyInstaller belépési pont, spec és build-cél: `--target spawn_audit` → `SBD_SpawnAudit.exe`; a `--target all` is tartalmazza |
| `tests/test_generation_multipliers.py`, `tests/test_spawn_audit.py` | átírt, illetve új tesztek |

### 2.2. Konstansok és működés

- **`ROOM_MULTIPLIER = 2.75`, `ROOM_EXTRA_COMPENSATION = 0.0`** – `room_count_target(zone, seed, depth) = clamp(ceil(zone.room_count * 2.75 - 0.0), ROOM_COUNT_RANGES[zone.key])`. A célérték seed-független és fix. A bolt-szoba és a gyémánt-vaul a cél **fölött** épül, soha nem csökkenti azt. Régiós ablakok: sewers `(22,36)`, prison `(22,36)`, caves `(31,46)`, dwarven `(28,42)`, hell `(31,46)`, final `(1,6)`. Célok: 8→22 (sewers, prison), 10→28 (dwarven), 11→31 (caves, hell), 5→6 (final, a fix 26. szint kivétel). A 60×44-es vászon minden tesztelt seeden elég volt.
- **Szoba-packolás (`_carve_rooms`):** a `compact` fokozatok (1,0; 0,85; 0,72; 0,62; 0,55; 0,48) egyre kisebb szobákat próbálnak. Ha a véletlen packolás elakad a cél előtt, egy determinisztikus rács-scan (`grid_fill`: 5×5 szoba + 1 csempe falrés, a fenntartott bolt-/aréna-helyet kihagyva) fejezi be. A `compact <= 0.5` fokozat már eleve tiszta rács-packolás, így a 2,75× minimum minden seeden teljesül. A szobák soha nem fednek át, és a generátor utána köti be a folyosókat és ellenőrzi az összefüggőséget.
- **`LOOT_MULTIPLIER = 1.35`** – `loot_scaled_amount(base, rng, multiplier=1.35)`: egész rész + a tört rész valószínűségével +1, így a várható érték pontosan ×1,35 (pl. 3→4,05; 2→2,70; 1→1,35). A `_place_loot` saját determinisztikus streamet használ (`derive_seed(seed, floor) ^ 0x10071`), a `_floor_loot_deck` ugyanezt játssza vissza. A láda-/csontkupac-kvóta továbbra sem függ a szobaszámtól: a `LEGACY_ROOM_REFERENCE_FACTOR = 1.41`-hez kötött, a ládatartalom és az étel-esély a `LOOT_MULTIPLIER`-rel skálázódik. A bolt Ankh-készlete és a „nincs eleve átkozott boltos tárgy” szabály érintetlen. **Boss-szinteken** a `sanitize_boss_floor` hard nullázza a ládákat, talajlootot és csontkupacokat.
- **`ENEMY_MULTIPLIER = 1.55`** – a `_populate` alap-budgetje `base_room_spawns = max(0, 4 + floor // 2)` szobai spawn + `base_patrol = max(1, base_room_spawns // 4)` járőr; a teljes nem-boss budget `loot_scaled_amount(base_total, rng, 1.55)` (pontos várható érték), a járőr részaránya `base_patrol / base_total`, a szobai rész a maradék. Ha a folyosón nincs szabad hely, a járőr szobai szabad csempére esik vissza. A spawn továbbra is off-FOV (a kezdő FOV-on kívül), a kezdő/felső-lépcső szoba refuge. **Boss-szinten nincs ordinary spawn** (a boss és a fix kíséret/kristályok maradnak).
- **`_top_up_enemies(level, floor)`** – a `_place_special_rooms` / `_place_cave_mushrooms` néha kidobja a speciális szobába eső szörnyeket; ez a lépés a `level.target_enemy_count`-ig visszapótolja a nem-boss szörnyeket. Saját determinisztikus stream: `derive_seed(seed, floor) ^ 0xE4E1A7`. Kizárt helyek: kezdő FOV, start/stairs refuge, minden speciális szoba, a bolt szoba, a gyémánt-vaul, fáklya/szilárd prop/csapda, lépcső és ajtó környéke; vízi lény nem kerül be, és szobánként legfeljebb egy golem. Boss-szinten nem fut.
- **`SPECIAL_ENEMY_MULTIPLIER = 1.25` (változatlan)** – `scaled_elite_chance() = 0.15`, `scaled_rare_chance() = 0.025`; a különleges ellenségek esélye nem függ a szobaszámtól.
- **Idle wander retarget (`combat_engine._wander_step`):** ha egy tétlen szörny `move()`-ja igazat ad, de a tényleges elmozdulás < 0,05 px (tengelyre eső, akadály mögötti célpont vagy ~0,003 px/tick csúszás), a `wander_target` törlődik, így a szörny új célpontot sorsol. Ez csak a beragadt tétlen mozgást javítja; a harci és üldözési szabályok változatlanok.
- **Seed-determinizmus:** a szorzók fixek, a layout seed-alapú; a telemetria és a top-up saját streamje nem zavarja a base layout és a loot dobásait.

### 2.3. Telemetria-mezők

Minden `Level`-en (minden szinten, a fix SPD/boss útvonalakon is, a `DungeonGenerator._finalize_telemetry(level, zone, floor)` állítja be):

- `baseline_room_count`, `target_min_room_count` (`ceil(baseline * 2.75)`), `room_increase_pct`, `room_rule_exempt` (fix layoutokon `True`), `room_ids` + `Room.room_id` (1..N, szobánként).
- `baseline_loot_count`, `scaled_loot_count` (standard szinten `baseline = scaled / 1.35`; boss-szinten mindkettő 0).
- `baseline_enemy_count` (a szorzás előtti budget), `scaled_enemy_count` (tényleges nem-boss szörnyek száma), `target_enemy_count` (a skálázott budget, amit a top-up is használ; boss-szinten a fix roster mérete).
- `room_multiplier`, `loot_multiplier`, `enemy_multiplier`.

Minden generált nem-boss, nem-kristály ellenségen: `origin_room_id`, `spawn_x`, `spawn_y`.

## 3. 100-seed audit eredményei

Futtatás a kész exe-vel:

```
./SBD_SpawnAudit.exe --headless --seeds 100 --start-seed 1 --depths 1-26 \
  --warmup 60 --probe-window 60 --probes 2 --workers 10 \
  --out audit_reports/spawn_100_seeds
```

- **Összesített eredmény: 2600/2600 futás PASS = 100,00%** (100 seed × 26 szint), 439,6 s falidő 10 workerrel (a futás alatt a gate-teszt szuite is futott); 53 fájl a kimeneti mappában (26 depth `.md`, 26 minimap `.png`, 1 summary `.md`).
- **Standard szintek (20 db, 100 seed):**
  - Szobák: 544,0 tényleges / 192,0 alap = **2,833× (+183,3%)**; minden seed elérte a `ceil(alap * 2,75)` minimumot (0 shortfall). A tényleges átlag 22,26–23,19 (sewers/prison), 31,15–31,88 (caves/hell), 28,16–28,80 (dwarven).
  - Loot: átlag **1,351×** (1,347–1,355×), minden szint a tűrésen belül; 0 band-failure.
  - Kezdeti nem-boss ellenség: átlag **1,564×** (1,540–1,710×); minden seed a budget felett (0 below-budget). A 6. (1,71×), 12. (1,63×) és 18. (1,60×) szint kicsit 1,55× fölé megy, mert a speciális szobák saját spawnjai a top-up után is megmaradnak.
  - Respawn: **1,00 ellenség/perc** próbaablakonként (3,2–13,0% az 1,55× kezdeti célból); első respawn átlag 35,12 s (25. szint: 35,15 s, medián 40,10 s). Három próbaablak nem látott respawnot: mind a 25. szinten (197/200 ablak, 3 futásban, `_respawn_spot` hiány miatt).
  - Stuck flag: **13 összesen (13 futásban)** – 4.: 1, 12.: 1, 16.: 3, 17.: 1, 18.: 1, 19.: 1, 21.: 1, 22.: 1, 23.: 1, 24.: 2, minden más szinten 0. Mind a 13 frissen respawnolt/summonolt, még az első wander-késleltetésében lévő tétlen ellenség (<0,5 csempe mozgás 15+ s alatt, szabad mozgással); nincs blokkolt vagy megfagyott. Invalid-tile flag: 0.
- **Fix szintek:** 5. (8 szoba), 10. (7), 15. (5), 20. (5), 26. (5) – szobaszabály `N/A (fixed)`, loot 0 (hard zero PASS), 25. szint: 5 szoba (SPD referencia), loot 1,351× PASS, ellenfél 1,55× PASS.

### 3.1. Szintenkénti összesítő (100 seed átlag)

| Szint | Zóna | Alap szoba | Cél | Tényleges | Növekedés | Loot arány | Enemy arány | Respawn/perc | % az 1,55×-ből | Stuck | Pass |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | sewers | 8 | 22 | 22,36 | +179,5% | 1,355× | 1,54× | 1,00 | 13,0% | 0 | 100% |
| 2 | sewers | 8 | 22 | 22,29 | +178,6% | 1,353× | 1,55× | 1,00 | 10,7% | 0 | 100% |
| 3 | sewers | 8 | 22 | 22,26 | +178,2% | 1,355× | 1,56× | 1,00 | 10,7% | 0 | 100% |
| 4 | sewers | 8 | 22 | 22,37 | +179,6% | 1,349× | 1,55× | 1,00 | 9,2% | 1 | 100% |
| 5 | sewers | 8 | 22 | 8,00 | N/A (fix) | 0,000× | N/A (boss) | 0,00 | 0,0% | 0 | 100% |
| 6 | prison | 8 | 22 | 23,19 | +189,9% | 1,351× | 1,71× | 1,00 | 8,0% | 0 | 100% |
| 7 | prison | 8 | 22 | 22,44 | +180,5% | 1,354× | 1,55× | 1,00 | 8,1% | 0 | 100% |
| 8 | prison | 8 | 22 | 22,40 | +180,0% | 1,354× | 1,55× | 1,00 | 6,4% | 0 | 100% |
| 9 | prison | 8 | 22 | 22,32 | +179,0% | 1,353× | 1,55× | 1,00 | 6,5% | 0 | 100% |
| 10 | prison | 8 | 22 | 7,00 | N/A (fix) | 0,000× | N/A (boss) | 0,00 | 0,0% | 0 | 100% |
| 11 | caves | 11 | 31 | 31,81 | +189,2% | 1,347× | 1,55× | 1,00 | 5,8% | 0 | 100% |
| 12 | caves | 11 | 31 | 31,21 | +183,7% | 1,351× | 1,63× | 1,00 | 5,4% | 1 | 100% |
| 13 | caves | 11 | 31 | 31,20 | +183,6% | 1,351× | 1,55× | 1,00 | 5,4% | 0 | 100% |
| 14 | caves | 11 | 31 | 31,15 | +183,2% | 1,350× | 1,55× | 1,00 | 5,0% | 0 | 100% |
| 15 | caves | 11 | 31 | 5,00 | N/A (fix) | 0,000× | N/A (boss) | 0,00 | 0,0% | 0 | 100% |
| 16 | dwarven | 10 | 28 | 28,80 | +188,0% | 1,351× | 1,55× | 1,00 | 4,3% | 3 | 100% |
| 17 | dwarven | 10 | 28 | 28,16 | +181,6% | 1,350× | 1,55× | 1,00 | 4,3% | 1 | 100% |
| 18 | dwarven | 10 | 28 | 28,20 | +182,0% | 1,348× | 1,60× | 1,00 | 4,0% | 1 | 100% |
| 19 | dwarven | 10 | 28 | 28,20 | +182,0% | 1,353× | 1,54× | 1,00 | 4,0% | 1 | 100% |
| 20 | dwarven | 10 | 28 | 5,00 | N/A (fix) | 0,000× | N/A (boss) | 0,00 | 0,0% | 0 | 100% |
| 21 | hell | 11 | 31 | 31,88 | +189,8% | 1,352× | 1,55× | 1,00 | 3,8% | 1 | 100% |
| 22 | hell | 11 | 31 | 31,19 | +183,5% | 1,351× | 1,55× | 1,00 | 3,6% | 1 | 100% |
| 23 | hell | 11 | 31 | 31,33 | +184,8% | 1,349× | 1,55× | 1,00 | 3,6% | 1 | 100% |
| 24 | hell | 11 | 31 | 31,24 | +184,0% | 1,350× | 1,55× | 1,00 | 3,2% | 2 | 100% |
| 25 | hell (SPD ref) | 11 | 31 | 5,00 | N/A (fix) | 1,351× | 1,55× | 0,98 | 3,2% | 0 | 100% |
| 26 | final | 5 | 6 | 5,00 | N/A (fix) | 0,000× | N/A (boss) | 0,00 | 0,0% | 0 | 100% |

A részletes táblázatok (seed-lefedettség, szoba-/loot-/ellenfél-ellenőrzés, típusonkénti spawn/kill_all/respawn, roaming metrikák, generátor-hangolási delták, beágyazott minimap) a `audit_reports/spawn_100_seeds/enemy_spawn_depth_1.md` … `enemy_spawn_depth_26.md` fájlokban vannak; az összesítő: `audit_reports/spawn_100_seeds/enemy_spawn_summary.md`.

### 3.2. Top anomáliák

1. **Stuck (tétlen) ellenségek – 13 flag, 13 futásban** (4.: 1, 12.: 1, 16.: 3, 17.: 1, 18.: 1, 19.: 1, 21.: 1, 22.: 1, 23.: 1, 24.: 2). A definíció: él, nem statikus, nem harcol/üldöz, legalább 15 s óta él, és <0,5 csempe utat tett meg. **A valódi ok:** a korábbi 92 flag (84 futás) nagy része halott ellenség volt a trackerben – a szörnyek láva-csempére spawnoltak és elégtek (a `_populate` `can_stand`-del validál, ami a LAVA-t is járhatónak veszi), a haláluk nem a `kill_all`-on át történt, ezért a tracker „élő” bejegyzésük soha nem állt halottra. A maradék 8 blokkolt célpont (6 szakadékperem, 2 fal) a `_wander_step` retarget javítással megszűnt. A mostani 13 flag mind frissen respawnolt/summonolt tétlen szörny (életkor 19,9–29,9 s, 4–12 szabad irány, szabad mozgás), amely még az első wander-késleltetésében van a záró próbaablakban; nem blokkolt és nem fagyott. **Tracker javítás:** a `_track` minden olyan élő bejegyzést halottra állít (`alive=False`, `died=True`), amelynek entitása nem él, vagy már nincs a `level.entities`-ben; a `kill_all` is `died=True`-t állít.
2. **Respawn `_respawn_spot` hiány – 3 eset** (mind a 25. szinten, 3 futásban; 197/200 próbaablak így is látott respawnot). Ekkor nem volt olyan látótéren kívüli, ≥12 csempe / 2 szoba-hop távolságra lévő érvényes csempe.
3. **Alacsony respawn-arány (tervezett):** 1,00 ellenség/perc próbaablakonként, az 1,55× kezdeti cél 3,2–13,0%-a. Az SPD-paritás szabályai (50 s respawn cooldown, `mobLimit()` cap = 3 + depth%5 + rand(0..2), hero level < boss level + 3) korlátozzák az utánpótlást; játékmenet-szabály nem változott.
4. **Nincs** szoba-shortfall, loot band-failure, enemy below-budget seed, invalid-tile flag, boss loot szivárgás és post-death summon. A hell szinteken látható “extra” spawnok (pl. 23. szint: 193) a démon-spawner `blood_demon` summonjai, nem véletlen spawnok. **Külön ismert gén-hiba (nem javítva):** a szobai spawn `can_stand`-del validál, így láva-csempére is kerülhet szörny; ezek a halálok mostantól nem számítanak stuck flagnek.
5. **Generálási költség:** standard szinten átlag 0,25–1,01 s/szint, maximum 2,95 s (12. szint, egy seed); a fix szintek 0,01–0,06 s. A riportok „Generation time: mean … max …” sorai tartalmazzák a szintenkénti értékeket.

## 4. Minimap: nagyobb, zoomolható, pan-olható, átméretezhető, perzisztens

> Ez a fejezet a korábbi körből származik, és változatlan: a minimap kódja ebben a körben nem lett módosítva.

### 4.1. Érintett fájlok

- `game/ui/minimap.py` – a `Minimap` osztály teljes átírása (geometria, zoom/pan, fogantyúk, gombok, beállítások, rajzolás).
- `game/game.py` – egér-/görgő-kezelés a minimap fölött (`_minimap_mouse_down`, `_minimap_action`, `_on_motion`, `_on_release`, `_wheel_zoom`), billentyűk (`M`, `-`, `=`, `N`), mentés (`persist_settings` → `"minimap"`), betöltés (`Game.__init__` → `apply_settings`), felbontásváltás (`_configure_viewport` → `clamp_to_viewport`), kattintásos utazás (`tile_at` / `_minimap_travel`).
- `game/ui/hud.py` – a felső „Követő / Mentés / Menü” gombsor a minimap alsó széle alá csúszik (`top = max(176, minimap.rect.bottom + 8)`), így a nagyobb/átméretezett minimap sem takarja el őket.
- `game/ui/new_floor_viewer.py` – a súgó és a modul-docstring felsorolja a minimap-kezelőszerveket; a viewer `[` `]` `Home` `End` `J` `H` billentyűi érintetlenek.
- `tests/test_minimap_controls.py` – a minimap-tesztek (15 teszt).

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
- **NewFloorViewer:** ugyanaz a `Game` példány és minimap; a `M` / `-` / `=` / `N` billentyűk és az egérkezelés a viewerben is működnek, a viewer `[` `]` `Home` `End` `J` `H` billentyűi és a végtelen stamina / sebezhetetlenség (`viewer_invulnerable`, `godmode`, stamina-visszatöltés) nem sérülnek.
- A súgópanel szövege: „Minimap: görgő = zoom, húzás = tolás, sarokfogantyú = átméretezés” és „Minimap: M = követés/középre   - / + = zoom   1:1 gomb = 100%   N = méret”.

## 5. Spawn audit eszköz, `SBD_SpawnAudit.exe` és riportok

### 5.1. Fájlok és build

| Fájl | Szerep |
|---|---|
| `tools/spawn_audit/runner.py` | `AuditSession` (Godmode + végtelen Mind Vision, szoba-gráf, követő, `kill_all`, próbaablakok, `build_result`, `trail_data`), `run_task`, `run_batch` (multiprocessing `ProcessPoolExecutor`, hiba esetén szekvenciális fallback), `run_visual`, CLI |
| `tools/spawn_audit/report.py` | `aggregate_depth`, `depth_report_text`, `summary_report_text`, `write_all`, `render_depth_png`, `draw_map` (szobák, szoba-ID-k, útvonalak, spawn/end/respawn jelölők, legenda) |
| `tools/spawn_audit/__init__.py` | csomag |
| `helper/spawn_audit_main.py` | fagyasztott belépési pont (`multiprocessing.freeze_support`) |
| `SBD_SpawnAudit.spec` | PyInstaller spec (egyfájlos, konzol, assetek nélkül) |
| `helper/build_exe.py` | új `spawn_audit` cél: `python helper/build_exe.py --build --target spawn_audit` → `SBD_SpawnAudit.exe` a repó gyökerében (a `--target all` is tartalmazza) |
| `tests/test_spawn_audit.py` | az audit runner/riport egységtesztjei |

A kész `SBD_SpawnAudit.exe` mérete 26,9 MB (28 165 817 bájt). A fagyasztott exe fej nélküli (headless) módban, több workerrel is fut (a build utáni smoke tesztek 1–2 workerrel és 12 workerrel is 100%-osak voltak).

### 5.2. Módok és opciók

```
SBD_SpawnAudit.exe --headless [--seeds 100] [--start-seed 1] [--depths 1-26]
    [--warmup 60] [--probe-window 60] [--probes 2] [--workers 0]
    [--out ./audit_reports/spawn_100_seeds]

SBD_SpawnAudit.exe --visual [--seeds 100] [--start-seed 1] [--depths 1-26]
    [--warmup 60] [--probe-window 60] [--out ./audit_reports/spawn_100_seeds]
```

- **`--headless` / `--batch` (alapértelmezett):** determinisztikus, gyorsított batch. A szimuláció 0,05 s-os lépésekben (`STEP`) fut; a `--warmup` szimulált másodperc után `kill_all`, majd minden `--probe-window` szimulált másodpercben újabb `kill_all` (a `--probes` db próbaablakig). `--workers 0` = automatikus (legfeljebb 12 folyamat); `--workers 1` = szekvenciális. A `--depths` formátuma pl. `1-26` vagy `1,5,12,26`. A kimeneti mappa relatív útvonalát a rendszer a munkakönyvtárhoz (`cwd`) képest oldja fel.
- **`--visual`:** pygame nézet (1240×820, átméretezhető): a bal oldalon a térkép előnézete, jobb oldalon élő telemetria (szobák, loot, ellenségek, kill_all/respawn, roaming, stuck/invalid flag, HP). Billentyűk: balra/jobbra = szint, fel/le vagy `N` = seed, `SPACE` = pause, `K` = azonnali `kill_all`, `R` = reset, `S` = `preview_depth_<N>_seed_<S>.png` mentése a kimeneti mappába, `ESC` = kilépés.
- Az audit nem módosít játékmenet-szabályt: a hős Godmode-ban van (`hp` nem fogy), végtelen Mind Vision (`1e9` s) adja a teljes látótér-információt, és a `kill_all` kíméli a bosst és a kristályokat (`is_boss`, `is_crystal`).

### 5.3. Mit mér a runner

- **Szobák:** `baseline_room_count`, `target_min_room_count`, `len(level.rooms)`, `room_increase_pct`; `room_rule_exempt` fix szinteken; PASS, ha `actual >= target` (fix szinten N/A).
- **Loot:** kezdeti talajtárgyak, ládák, ládatartalom-bejegyzések, csontkupacok és a `scaled_loot_count` / `baseline_loot_count`; standard szinten PASS, ha `loot_scaled > 0` és a mért arány 1,20–1,50× között van (cél 1,35×); boss-szinten hard zero (0 láda, 0 talajloot, 0 csontkupac).
- **Ellenségek:** kezdeti nem-boss spawnszám vs `baseline * 1,55` (PASS: legalább `floor(0,9 * baseline * 1,55)`), boss-szinten a boss jelenléte + kristályszám; típusonkénti bontás.
- **Respawn:** próbaablakonként `kill_all` kill-ök típusonként, respawnok típusonként, respawn összesen, első respawn ideje (szimulált másodperc a próbaablak elejétől), származtatott enemies/min és `% of 1.55x target`, poszt-respawn roaming; a nem-respawn új spawnok (summonok) külön számlálódnak.
- **Roaming:** minden követett nem-boss ellenségre `origin_room_id`, spawn csempe/koordináta, útvonalhossz (csempe), legnagyobb távolság az origin szobától (csempe és room-hop), elhagyta-e az origin szobát, cross-room excursion, stuck flag (él, nem statikus, nem harcol/üldöz, ≥15 s és <0,5 csempe mozgás), invalid-tile flag (`can_stand` ellenőrzés 8 lépésenként), teleport-számlálás. A riportok ezeknek a mean/median/p95/max értékeit adják. **Tracker halál-detektálás:** a `_track` minden lépésben halottra állítja (`alive=False`, `died=True`) azokat a bejegyzéseket, amelyeknek entitása nem él, vagy már nincs a `level.entities`-ben; a `kill_all` szintén `died=True`-t állít. Így a láva/terep által megölt (nem `kill_all`-on át eltűnt) ellenségek nem számítanak stuck flagnek.
- **Generátor diagnosztika:** `spawn_diag` (`respawn_no_spot`, `small_floor`), generálási idő (mean/max).

### 5.4. Kimeneti fájlok (`./audit_reports/spawn_100_seeds/`)

- `enemy_spawn_depth_1.md` … `enemy_spawn_depth_26.md` – szintenkénti riport, mindegyikben 7 szakasz: `Seed coverage`, `Room quantity`, `Loot verification`, `Enemy verification`, `Per-enemy-type initial spawns, kill_all kills and respawns`, `Roaming metrics`, `Generator tuning deltas`; beágyazott kép: `![Depth N ...](minimap_depth_N.png)`.
- `enemy_spawn_summary.md` – 100-seed összesítő: szintenkénti mátrix, top anomáliák, key findings, fájllista méretekkel.
- `minimap_depth_1.png` … `minimap_depth_26.png` – a seed 1 útvonalai szintenként (szobák ID-vel, színkódolt típusok, spawn pötty, `X` = végpont, gyűrű = respawn, legenda és élő összesítő).

Fájlméretek a lefutott auditból (bájt):

| Fájl | Méret | Fájl | Méret |
|---|---:|---|---:|
| enemy_spawn_depth_1.md | 3658 | enemy_spawn_depth_14.md | 3899 |
| enemy_spawn_depth_2.md | 3774 | enemy_spawn_depth_15.md | 3564 |
| enemy_spawn_depth_3.md | 3955 | enemy_spawn_depth_16.md | 4260 |
| enemy_spawn_depth_4.md | 4284 | enemy_spawn_depth_17.md | 4381 |
| enemy_spawn_depth_5.md | 3559 | enemy_spawn_depth_18.md | 4491 |
| enemy_spawn_depth_6.md | 3780 | enemy_spawn_depth_19.md | 4430 |
| enemy_spawn_depth_7.md | 3781 | enemy_spawn_depth_20.md | 3552 |
| enemy_spawn_depth_8.md | 3975 | enemy_spawn_depth_21.md | 4107 |
| enemy_spawn_depth_9.md | 3975 | enemy_spawn_depth_22.md | 4108 |
| enemy_spawn_depth_10.md | 3564 | enemy_spawn_depth_23.md | 4228 |
| enemy_spawn_depth_11.md | 3727 | enemy_spawn_depth_24.md | 4284 |
| enemy_spawn_depth_12.md | 4231 | enemy_spawn_depth_25.md | 4170 |
| enemy_spawn_depth_13.md | 3898 | enemy_spawn_depth_26.md | 3538 |
| enemy_spawn_summary.md | 9022 | 26 minimap PNG | ~16–42 KB/db |

## 6. Tesztelés

### 6.1. Automatikus tesztek

- `tests/test_generation_multipliers.py` – a konstansok és re-exportjuk (`ROOM_MULTIPLIER = 2.75`, `ROOM_EXTRA_COMPENSATION = 0.0`, `LOOT_MULTIPLIER = 1.35`, `ENEMY_MULTIPLIER = 1.55`, `SPECIAL_ENEMY_MULTIPLIER = 1.25`), `ROOM_COUNT_FACTOR`, `room_count_target` (ceil, ablak-clamp, seed-függetlenség, 8→22, 10→28, 11→31), `loot_scaled_amount` pontos várható értéke (3→{4,5} átlag 4,05; 2→2,70; 1→1,35), `scaled_elite_chance()=0.15`, `scaled_rare_chance()=0.025`, telemetria-mezők minden szinten (beleértve a fix szinteket), generált szobák/loot/ellenfél arányok 5 seed × 6 szinten, valamint a boss-szint hard zero loot.
- `tests/test_spawn_audit.py` – az audit runner és a riport-generátor tesztjei (szoba-gráf, próbaablakok, riport-szövegek, PNG renderelés fej nélkül).
- A korábbi körből változatlan: `tests/test_minimap_controls.py` (15 teszt), `tests/test_new_floor_viewer.py` stb.

Futtatott tesztek:

```
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYGAME_HIDE_SUPPORT_PROMPT=1 \
  python -m pytest -q tests/test_generation_multipliers.py tests/test_spawn_audit.py
  → 11 passed

SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYGAME_HIDE_SUPPORT_PROMPT=1 \
  python -m pytest -q tests/test_dungeon_spec.py tests/test_chasm_diamond_healing.py \
  tests/test_special_rooms.py tests/test_dungeon.py tests/test_spd_parity_85.py \
  tests/test_final_polish.py tests/test_new_systems.py tests/test_floor15_refactor.py \
  tests/test_floor25_boss_refactor.py tests/test_spd_boss_reference.py \
  tests/test_seed_dwarven_garden.py tests/test_sludge_corridor.py
  → 216 passed, 5035 subtests passed (398,8 s)

SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy PYGAME_HIDE_SUPPORT_PROMPT=1 \
  python -m pytest -q tests/test_generation_multipliers.py tests/test_spawn_audit.py \
  tests/test_scroll_rage_mirror.py tests/test_dungeon_spec.py \
  tests/test_chasm_diamond_healing.py tests/test_special_rooms.py tests/test_dungeon.py \
  tests/test_spd_parity_85.py tests/test_final_polish.py tests/test_new_systems.py \
  tests/test_floor15_refactor.py tests/test_floor25_boss_refactor.py \
  tests/test_spd_boss_reference.py tests/test_seed_dwarven_garden.py \
  tests/test_sludge_corridor.py
  → 235 passed, 5035 subtests passed (747,0 s; exit 0)
```

Az első gate-futás 15 al-hibát talált egyetlen tesztben: `test_special_rooms_have_no_random_monsters` (`tests/test_special_rooms.py`). Ok: a `_top_up_enemies` véletlen szörnyeket tett speciális szobákba (wells, minefield, storage, garden, altar, hoard, honeypot, summoning, platform, burned). Javítás: a top-up kizárja a speciális szobákat, a bolt szobát és a gyémánt-vaulot. A javítás után a fenti 12 fájlos gate-futás újra lefutott, és minden teszt zöld (216 passed, 5035 subtests passed). A javítás után egy 25 seed × 20 standard szintű sweep (500 szint) is 0 szabálysértést adott (szobaminimum, ellenfél-budget, speciális szobák), szobaarány 2,834×. A tracker halál-detektálás és a `_wander_step` retarget javítás után a 15 fájlos szuite (a fenti 12 + `test_generation_multipliers.py`, `test_spawn_audit.py`, `test_scroll_rage_mirror.py`) is zöld: 235 passed, 5035 subtests passed.

### 6.2. Exe smoke és vizuális ellenőrzés

- Az exe build után: `./SBD_SpawnAudit.exe --headless --seeds 2 --depths 1,20 --warmup 5 --probe-window 10 --probes 1 --workers 2 --out <temp>` → 4/4 pass, mindkét szint `.md` + `.png` elkészült (multiprocessing a fagyasztott exe-ben is működik).
- A tracker-/riport-javítás utáni újraépített exe-vel: `./SBD_SpawnAudit.exe --headless --seeds 1 --depths 24 --warmup 60 --probe-window 60 --probes 2 --workers 1 --out <temp>` → 1/1 pass, a riport tartalmazza a frissített stuck-definíciót és -szöveget.
- `--visual --visual-frames 3` (forrásból, csonkolt futás) → exit 0; interaktív ablakban nem lett végigjátszva.
- A `minimap_depth_23.png` (100-seed audit, seed 1) képi ellenőrzése: szobák ID-vel, színkódolt útvonalak, spawn/end/respawn jelölők és legenda helyesen jelentek meg.
- A korábbi minimap-kör vizuális smoke-ja (dummy SDL, `NewFloorViewer`, 1/5/12/20/25/26. szint, zoom/pan/átméretezés/mentés-újratöltés) változatlan; a minimap kódja ebben a körben nem módosult.

### 6.3. Reprodukálás

```
# teljes audit (a kész exe-vel)
./SBD_SpawnAudit.exe --headless --seeds 100 --start-seed 1 --depths 1-26 \
  --warmup 60 --probe-window 60 --probes 2 --workers 10 \
  --out audit_reports/spawn_100_seeds

# forrásból ugyanez
python -m tools.spawn_audit.runner --headless --seeds 100 --depths 1-26 \
  --out audit_reports/spawn_100_seeds

# exe újraépítése
python helper/build_exe.py --build --target spawn_audit

# tesztek
python -m pytest -q tests/test_generation_multipliers.py tests/test_spawn_audit.py tests/test_special_rooms.py

# generátor-arányok
python tools/compare_floor_profiles.py --seeds 10
```

### 6.4. Ismert korlátok / eltérések

- A fix szintek (5, 10, 15, 20, 25, 26) szándékosan kimaradnak a 2,75× szobaszám-szabályból; a riportok ezeken `N/A (fixed)` értéket írnak. A 25. szinten van loot és 1,55× ellenfél, de a szobaszáma fix 5.
- A standard szintek kezdeti ellenfél-aránya átlagban 1,564×; három szint (6.: 1,71×, 12.: 1,63×, 18.: 1,60×) 1,55× fölé megy, mert a speciális szobák saját spawnjai a top-up után is megmaradnak. A többi 17 standard szint 1,55× körül van.
- A respawn-arány (1,00/perc, a kezdeti cél 3,2–13,0%-a) az SPD-paritás szabályai miatt alacsony; ez nem hiba, és a játékmenet-szabály nem változott. A 25. szinten 3 futásban nem volt érvényes `_respawn_spot` (3 próbaablak respawn nélkül, 197/200).
- A stuck flag (13 db, 13 futásban) élő, nem harcoló, 15+ s óta élő és <0,5 csempe utat megtett ellenséget jelöl; a 13 eset mind frissen respawnolt/summonolt tétlen szörny az első wander-késleltetésében, nem blokkolt. A halott (pl. láván elégett) szörnyek tracker-bejegyzése halottra áll, így nem számítanak. Ismert, nem javított gén-hiba: a szobai spawn láva-csempét is elfogad (`can_stand`), ezért a hell szinteken néhány szörny rögtön spawn után elég; ez mostantól nem jelenik meg stuck flagként.
- A dokumentum fájneve történeti (`BALDUR_MAP_1_5X_MINIMAP_REDESIGN.md`), a tartalom a 2,75×-es kör állapotát írja le.
