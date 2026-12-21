## 5. Szintek, szobák, szakadékok és pályagenerálás RNG

### 5.1. Mélységek, zónák, főnökök

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Szintek | 1–26, 6 zóna (sewers 1–5, prison 6–10, caves 11–15, dwarven 16–20, hell 21–25, final 26) | 1–26 (Sewer 1–4, SewerBoss 5, Prison 6–9, PrisonBoss 10, Caves 11–14, CavesBoss 15, City 16–19, CityBoss 20, Halls 21–24, HallsBoss 25, LastLevel 26); branch 1: Mining 11–14, Vault 16–19 |
| Főnök-szintek | `BOSS_FLOORS = {5: goo, 10: tengu, 15: dm300, 20: dwarf_king, 26: yog_dzewa}` | `bossLevel` 5/10/15/20/25; Yog a 26. |
| Bolt | 6/11/16/21. szint | `shopOnLevel` 6/11/16 |
| Kaszt/képesség | 4 kaszt + 2 alkaszt | 6 kaszt (Warrior, Mage, Rogue, Huntress, Duelist, Cleric) + alkasztok |

{{GEN:own_zones}}

### 5.2. Termek, szobák és méretek

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| TeremSzám | `ROOM_COUNT_RANGES` + `ROOM_COUNT_FACTOR (1.25, 1.50)`; zóna `room_count` 9/10/11/11/13/5 | `initRooms`: standardRooms ×1,5 (LARGE), bolt ha `shopOnLevel`, speciális szobák +1 (LARGE), PitRoom extra, `secretsForFloor +1` SECRETS |
| Alaprajz | – | `builder()`: 50% `LoopBuilder(0..0,65, 0..0,50)` / 50% `FigureEightBuilder(0,3..0,8, 0)` |
| Lükősség / látás | – | `Level.Feeling`: NONE, CHASM, WATER, GRASS, DARK, LARGE, TRAPS, SECRETS; `viewDistance`, `computeShadow` |
| Különleges szobák | `SPECIAL_ROOM_TYPES` (18 típus) | `levels/rooms/special/` 24 fájl, `secret/` 14, `connection/` 8, `standard/` + entrance/exit, `quest/`, `sewerboss/` |
| Szobatípus-súlyok | `ROOM_COUNT_RANGES`, `ROOM_COUNT_FACTOR` | `StandardRoom.chances[1..26]` tábla, `Random.chances(chances[Dungeon.depth])` |
| Lush / nagy terem | `lush` 10% (`rng.random() < 0.10`), nagy terem 5% (`room_scale = rng.uniform(1.5, 2.0)`) | `Feeling.GRASS`, `Feeling.LARGE` |
| Gyógykút | 2% (`rng.random() >= 0.02` ág) | `WellWater` / `WaterOfHealth` a `Generator`-ben |
| Upgrade-tekercs a ládában | 8% (`rng.random() < 0.08`) | `LimitedDrops.SOU` garanciák (3/5 szint) |
| High grass hider | 20% (a README 30%-ot említ) | `Feeling.GRASS` / `HighGrass` |
| Barrikád | 0,95 (`_place_barricades`) | – |
| Blood demon | 30–45 mp | – |

A saját terem-/pályagenerálás fő belépési pontja (`game/core/dungeon_generator.py`):

{{OWN:game/core/dungeon_generator.py:generate}}
{{OWN:game/core/dungeon_generator.py:_generate_once}}
{{OWN:game/core/dungeon_generator.py:_carve_rooms}}
{{OWN:game/core/dungeon_generator.py:_place_barricades}}

Az SPD terem-inicializálás és szobatípus-súlyok (`RegularLevel.java`, `StandardRoom.java`):

{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:ROOM|room|special|secret|builder|LoopBuilder|FigureEightBuilder|Feeling}}
{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/rooms/standard/StandardRoom.java:chances|createRoom}}
{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/rooms/special/SpecialRoom.java:initForFloor|createRoom|SPECIAL}}

### 5.3. Szakadékok és esés

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Elhelyezés | `CHASM_BLOBS = {"sewers": (2,4), "prison": (1,2), "caves": (7,11), "dwarven": (2,3), "hell": (3,5), "final": (0,0)}`; blobméret `rng.randint(2, 4)`; lépésenként `rng.choice((-1,0,1))`; csak `FLOOR`/`WATER` csempe lesz `CHASM`; főnök-arénán (`boss_floor`) nincs szakadék | `Chasm` feature (177 sor); `WeakFloorRoom` → `fallIntoPit`; `PitRoom` |
| Hős esése | `CHASM` csempére lépve esés a következő szintre | `heroFall`: `InterlevelScene.Mode.FALL`; `heroLand`: `FeatherBuff`, `Cripple.DURATION`, `Bleeding.set(round(hero.HT / (6 + 6*HP/HT)))`, `hero.damage(max(HP/2, NormalIntRange(HP/2, HT/4)))` (a komment szerint 66% HP-nál 50% vérzéses halál, 25% alatt azonnali halálveszély) |
| Szörny esése | szörnyek nem lépnek szakadékra (A* tiltás), nem ugorhatnak át | `mobFall` külön eset |
| Átlós szakadék | `_direction_clear`: átlós lépés tiltva, ha bármelyik sarok `CHASM` | `PathFinder` szomszédság-szabály |

{{OWN:game/core/dungeon_generator.py:_place_chasms}}
{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/features/Chasm.java:heroFall|heroLand|mobFall|heroJump|FALL|NormalIntRange|Bleeding|Cripple}}
{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/features/Chasm.java:60:160}}

### 5.4. Egyéb véletlen környezeti elemek

| Elem | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Gyógykút | 2% | `WaterOfHealth` |
| Gombák/barlangi növények | `_place_cave_mushrooms`, shroom hider 20% | `Mushroom` / `HighGrass` |
| Törp város | `_place_dwarven_city`, `_place_dwarven_carpets` | `CityBoss` / `City` szobák |
| Torchák | `_place_torches` | `DARK` feeling, fáklya-látótávolság |
| Demon spawner | `_place_demon_spawner` | `DemonSpawner` |
| Gyémánt széf | `_carve_diamond_vault`: 50% esély (`rng.random() >= 0.5` → nincs), zóna `final` kivétel; a széf rejtett, 10% szakadású belépővel | `CrystalVault` / `SecretRoom` / `Vault` branch |
| Láda-kulcs szoba | garantált szintkulcsos láda | `LOCKED_CHEST` + `GoldenKey` |

{{OWN:game/core/dungeon_generator.py:_carve_diamond_vault}}
{{OWN:game/core/dungeon_generator.py:_place_torches}}
{{OWN:game/core/dungeon_generator.py:_place_cave_mushrooms}}
{{OWN:game/core/dungeon_generator.py:_place_demon_spawner}}
