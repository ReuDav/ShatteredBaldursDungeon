## 4. Ellenségek, spawn és AI RNG

### 4.1. Szörny-összetétel és spawn súlyok

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Összetétel | zónánkénti súlytábla: `_weighted_choice(rng, zone.monsters)` (lásd a táblázatot a 8.1. szakaszban) | `MobSpawner.standardMobRotation(depth)`: fix forgatókönyv 1–26. mélységre (pl. 1: 3 rat + 1 snake; 5: 1 gnoll, 1 swarm, 2 crab, 2 slime; 10: 1 skeleton, 1 thief, 2 DM100, 2 guard, 2 necro; 15: 1 bat, 1 brute, 2 shaman, 2 spinner, 2 DM200; 20: 1 elemental, 2 warlock, 2 monk, 3 golem; 25: 1 succubus, 2 eye, 3 scorpio), majd `getMobRotation` megkeveri |
| Darabszám | `_populate`: zóna szerinti; a `golem`-ből teremként legfeljebb 1 | `mobLimit()`: 1. mélység 0 (Amulet után 10), különben `3 + depth%5 + Random.Int(3)`; LARGE ×1,33; az 1. mélységen 8 előre beállított szörny; a második szörny esélye 1/4, ha depth > 1 |
| Spawn-próba | 30 próba, 5 tile-on belül tiltva a kezdőpont körül, 11 tile snap | `createMobs`: 30 próba, 8 tile-os FOV-tiltás a bejárattól |
| Elite | 12% (`elite=rng.random() < 0.12`), erő ×1,35, szín-eltolás | `ChampionEnemy` rendszer (a `Char.hit()` is használja az `evasionAndAccuracyFactor()`-t) |
| Exotikus/ritka | 2% ritka változat (`maybe_rare_variant`) | 2% exotikus (`swapMobAlts`, `altChance = 1/50f * RatSkull.exoticChanceMultiplier()`), 2,5% rare mob a 4./9./14./19. mélységen (`addRareMobs`) |
| Erő-skálázás | `make_monster`: `power = 1.0 + 0.035 * max(0, floor-1)` (elite ×1,35) | szörny-szint / mélység szerinti `scalingDepth()`, `ChampionEnemy`, `AscensionChallenge` |

A saját szörny-populálás és skálázás (`game/core/dungeon_generator.py`, `game/data/bestiary.py`):

{{OWN:game/core/dungeon_generator.py:_populate}}
{{OWN:game/data/bestiary.py:make_monster}}
{{LINES:game/data/bestiary.py:404:465}}

Az SPD szörnyforgatókönyv és spawn (`MobSpawner.java`, `RegularLevel.java`):

{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java:standardMobRotation|case \d+:|altChance|RARE_ALTS|respawnCooldown}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:createMobs}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:mobLimit}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java:standardMobRotation}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java:getMobRotation}}

### 4.2. Succubus AI és RNG

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Teleport-távolság | 3,0–6,0 csempe között, látótávolsággal | `blinkCooldown = Random.IntRange(4, 6)`, `Random.element(candidates)` |
| Teleport-periódus | 10 mp (`SUCCUBUS_BLINK_COOLDOWN = 10.0`), 24 próbás helykeresés 0,9–1,8 csempe sugarú gyűrűben | 4–6 kör várakozás után teleport |
| Csábítás esélye | 33% (`SUCCUBUS_CHARM_CHANCE = 0.33`) | `Random.Int(3) == 0` → 33,3% |
| Csábítás időtartama | 10 mp (`SUCCUBUS_CHARM_DURATION = 10.0`) | `Charm.DURATION/2f = 5 mp` (`Charm.DURATION = 10f`) |
| Csábítás hatása | csak az adott Succubus közelharci támadása nem éri a hőst | a megbűvölt célpont a Succubus mellett marad (`ignoreNextHit = true` az ütés utáni -5 mp levonás ellen) |
| Sebzés | `Dice(2, 8, 2)` | `NormalIntRange(25, 30)` |
| HP / XP | 66 HP / 12 XP | 80 HP / 12 XP |
| Drop | – (a template loot üres) | `Random.oneOf(Generator.Category.SCROLL.classes)` |
| Immunitás | – | immunis a `Charm`-ra |

### 4.3. Pirája AI és RNG

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Mozgás | csak `WATER` csempén; `is_aquatic` és `allowed=WATER_TILES` A* | csak vízen vagy repülve mozog; `PathFinder.buildDistanceMap(enemy.pos, Dungeon.level.water, viewDistance)` |
| Harapás | 1 blokk (`dist <= style.reach + 1e-6`, `reach = 1.0`) | `attackRange = 1` |
| Szárazra követés | nincs: ha a hős nem vízen van, a hal visszatér a `home` vízi csempéjére | `flee()` / `findStep` csak vízi csempékre |
| HP | 18 HP, AC 9, THAC0 20, `Dice(1,4,1)` | `10 + Dungeon.depth*5` |
| XP | 3 (`ENEMY_XP["piranha"] = 3`) | `EXP = 0` |
| Drop | mindig `meat` (sült hús); ritka változatnál + `purity` | `loot = MysteryMeat.class`, `lootChance = 1f` |
| Spawn | a zóna szörny-súlytáblájából (sewers) | szintgenerálás vízi szörnyeként |

{{OWN:game/core/combat_engine.py:_aquatic_decide}}
{{OWN:game/core/combat_engine.py:_chase_direction}}
{{OWN:game/core/combat_engine.py:_direction_clear}}
{{OWN:game/core/combat_engine.py:_safe_direction}}
{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Piranha.java:1:120}}

### 4.4. Mozgás, szakadék- és átlós blokk, távolsági követés

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Szakadékkerülés | A* `allow_chasm=False, allow_chasm_fallback=False`; a szörnyek sosem használják a szakadékugrás fallbacket | `PathFinder` / `Dungeon.findStep`; a szörnyek nem esnek le véletlenül, csak a `Chasm.mobFall` külön esetekben |
| Átlós szakadékblokk | `_direction_clear`: ha átlós lépésnél a két szomszédos sarok bármelyike `CHASM`, a lépés tilos | `PathFinder` 4/8 irányú szomszédság-szabályai |
| Újratervezés | `ai_path` gyorsítótár, 0,45 mp után vagy 0,75 tile elmozdulás után új A* | `PathFinder.buildDistanceMap` térkép alapú követés |
| Távolsági találat követése | `provoked` állapot; ha a hős elmenekül, a szörny az utolsó ismert hely felé fordul | `enemySeen` / `alerted` alapú viselkedés |
| Lövésirány | `aim_in_front`: félsík-teszt (`>= -1e-6`), senki (hős és szörny sem) nem lőhet háttal | nincs ilyen szabály a `Char`/`Mob` kódban |
| Fáklya/mező | `torch_tiles` tiltás, `_in_refuge_tile` menedék | – |

{{OWN:game/core/combat_engine.py:begin_attack}}
{{OWN:game/core/combat_engine.py:aim_in_front}}

### 4.5. Csapdák és környezeti esélyek

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Csapdák száma | `2` ha 1 jelölt terem, különben `max(3, 2 + floor//6)` (3-tól 6-ig) | `nTraps()` = `NormalIntRange(2, 3 + depth/5)` |
| Elhelyezés | max 2/terem, 40 próba, 4 tile-on belül tiltva a kezdőpont, 2 tile távolság más csapdáktól | `RegularLevel` csapda-elhelyezés |
| Típus | `weighted_trap_key`: `weight * trend` (early 0,045/depth csökkenés 0,42-ig, late +0,055/depth, peak +0,025/depth 8-ig majd -0,04), `min_depth` szerint szűrve | a `Trap` típusok szint szerint (1–26 tábla) |
| Csapda kiváltása | `save_dc` elleni mentődobás (`saving_throw`) | `Trap.trigger` belső esélyek / `Char.damage` |

{{OWN:game/core/dungeon_generator.py:_place_traps}}
{{OWN:game/data/traps.py:trap_spawn_table}}
{{OWN:game/data/traps.py:TrapType.weight_at}}

Az SPD csapdaszám (`RegularLevel.java`):

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:nTraps}}
