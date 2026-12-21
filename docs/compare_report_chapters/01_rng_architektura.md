## 1. RNG-architektúra: hogyan lesz véletlen a két játékban

### 1.1. Generátorok és seedelés

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Generátor | Python `random.Random` (Mersenne Twister) | `com.watabou.utils.Random`, saját `java.util.Random` verem |
| Seed | `DungeonGenerator.seed`; szintenként `derive_seed(self.seed, floor)` | `Dungeon.seed`, `Dungeon.seedForDepth(depth, branch) = seed + depth + 30*branch` |
| Leválasztott streamek | dekoráció: `derive_seed(seed, floor) ^ 0x517EC1A1`; módosítók: `^ 0x9E3779B9`; ritka változat: `(level.seed*1_000_003 + next_uid)` seedelt külön `random.Random` | `pushGenerator()` / `popGenerator()` verem; `Dungeon.seed` + „look ahead” 30 mélység branch-enként |
| Visszajátszhatóság | `derive_seed` és XOR-elt alstreamek miatt a szint elrendezése nem függ a ritka változat dobásától | ugyanígy külön RNG-verem a generáláshoz és a játékmenethez; `GamesInProgress` / mentés rögzíti a seedet |
| Alap-eloszlások | `randint` egyenletes; `rng.choice` egyenletes; `rng.choices(weights=...)` súlyozott; `uniform`; d20 | `Int`, `IntRange`, `NormalIntRange`, `InvNormalIntRange`, `Float`, `NormalFloat`, `Long`, `chances`, `oneOf`, `element`, `shuffle`, `index` |

A saját játék seedelése (`game/core/dungeon_generator.py`):

{{LINES:game/core/dungeon_generator.py:80:130}}

Az SPD RNG-mag (`SPD-classes/src/main/java/com/watabou/utils/Random.java`): a `Float`, `IntRange`, `NormalIntRange`, `chances` metódusok:

{{SPD:SPD-classes/src/main/java/com/watabou/utils/Random.java:Float}}
{{SPD:SPD-classes/src/main/java/com/watabou/utils/Random.java:IntRange}}
{{SPD:SPD-classes/src/main/java/com/watabou/utils/Random.java:NormalIntRange}}
{{SPD:SPD-classes/src/main/java/com/watabou/utils/Random.java:chances}}
{{SPD:SPD-classes/src/main/java/com/watabou/utils/Random.java:chances:1}}
{{SPD:SPD-classes/src/main/java/com/watabou/utils/Random.java:pushGenerator}}
{{SPD:SPD-classes/src/main/java/com/watabou/utils/Random.java:popGenerator}}

Az SPD mélység-seedje (`Dungeon.java`):

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:seedForDepth}}

### 1.2. Súlyozott választás és eloszlások

| Eloszlás | SBD példa | SPD példa |
| --- | --- | --- |
| Egyenletes | `_weighted_choice(rng, zone.monsters)` súlytábla; `rng.choice(SCROLL_KEYS)` | `Random.IntRange(4, 6)` (Succubus blink), `Random.oneOf(...)` |
| Háromszög / normál | – (nincs `NormalIntRange` megfelelő) | `NormalIntRange(2, 3 + depth/5)` csapdák, `Random.NormalIntRange(25, 30)` Succubus sebzés, `NormalIntRange(0, 10)` páncél |
| Súlyozott 2–7 darabszám | `weighted_spawn_count`: 30/26/18/12/8/6% a 2/3/4/5/6/7 értékre | `Random.chances(new float[]{6, 3, 1})` → 3/4/5 tárgy 60/30/10% |
| Csökkenő pakli | nincs; minden választás azonos súllyal | `Generator` két pakli (`firstProb`, `secondProb`), a húzott kategória súlya csökken, az ARTIFACT nem áll vissza |

A saját súlyozott tárgyszám (`game/data/items.py`):

{{OWN:game/data/items.py:weighted_spawn_count}}
{{OWN:game/data/items.py:weighted_potion_key}}
{{OWN:game/data/traps.py:weighted_trap_key}}

### 1.3. RNG-jellegű sorok megoszlása

{{GEN:rng_top}}

A teljes, soronkénti auditokat a Függelék A (saját játék) és a Függelék B (SPD 3.3.8) tartalmazza.

### 1.4. A saját játék tárgy- és RNG-konstansai nyers formában

{{GEN:own_rules}}

### 1.5. A ritka változat dobása

A saját játékban a ritka változat esélye alapból 2%, és a dobás a közös generátor-streamet nem fogyasztja:

{{OWN:game/data/bestiary.py:maybe_rare_variant}}

Az SPD-ben ugyanez a `MobSpawner.swapMobAlts()` (1/50 = 2%, `RatSkull.exoticChanceMultiplier()` szorzóval) és `addRareMobs()` (2,5% a 4./9./14./19. mélységen):

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java:swapMobAlts}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java:addRareMobs}}
