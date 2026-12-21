## 8. Generált adattáblák és forrásrészletek

### 8.1. Saját játék — ellenségtábla és XP

{{GEN:own_bestiary_table}}

### 8.2. Saját játék — csapdatípusok és súlyok

{{GEN:own_traps}}

### 8.3. Saját játék — zónák

{{GEN:own_zones}}

### 8.4. Saját játék — kulcsfüggvények teljes forrása

Támadás, sebzés, mentődobás (`game/core/dice_and_rules.py`):

{{LINES:game/core/dice_and_rules.py:1:200}}

Szintlépés, jártasság, AC (`game/core/player.py`):

{{OWN:game/core/player.py:accuracy_pct}}
{{OWN:game/core/player.py:proficiency_crit_chance}}
{{OWN:game/core/player.py:register_combo_hit}}
{{OWN:game/core/gladiator.py:unlocked_combos}}
{{OWN:game/core/gladiator.py:perform_combo}}

Kombórendszer (`game/core/gladiator.py`):

{{LINES:game/core/gladiator.py:1:120}}

### 8.5. SPD 3.3.8 — kulcsforrások

`MobSpawner.java` (teljes szörnyforgatókönyv):

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java:1:200}}

`Generator.java` (kategória-paklik és súlyok):

{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/Generator.java:float\[\]|CATEGORY|static \{|new float|classes =|defaultProbs|probs2|firstProb|secondProb|floorSetTierProbs}}

`StandardRoom.java` (szobatípus-súlyok):

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/rooms/standard/StandardRoom.java:1:120}}

`Dungeon.java` (limited dropok, bolt, főnök):

{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:bossLevel|shopOnLevel|posNeeded|souNeeded|asNeeded|enchStoneNeeded|intStoneNeeded|trinketCataNeeded|labRoomNeeded|seedForDepth|scalingDepth|LimitedDrops}}

`RegularLevel.java` (initRooms, createItems, createMobs, mobLimit, nTraps):

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:initRooms}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:createItems}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:createMobs}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:mobLimit}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:nTraps}}

`Chasm.java` (szakadék-esés):

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/features/Chasm.java:1:177}}

`TengusMask.java` (alkasztválasztás):

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/TengusMask.java:1:130}}

`Succubus.java` (teljes):

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Succubus.java:1:155}}

`Piranha.java` (teljes):

{{SPDLINES:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Piranha.java:1:120}}

`YogDzewa.java` és `Tengu.java` kulcskonstansai:

{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/YogDzewa.java:HP|HT|EXP|maxLvl|damageRoll|NormalIntRange|IntRange}}
{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Tengu.java:HP|HT|EXP|TengusMask|drop|STRONGER_BOSSES}}

### 8.6. Korábbi riportok és a különbségriport viszonya

| Riport | Fájl | Tartalom |
| --- | --- | --- |
| 1. SPD 3.3.8 teljes forráskód-riport | `docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md` | 1887 fájl, 1289 Java fájl és 207 properties teljes bemutatása, nyelvi függelék |
| 2. SBD teljes forráskód-riport | `docs/SBD_TELJES_FORRASKOD_RIPORT.md` | 143 Python + 13 szöveges fájl, RNG-audit, numerikus token-tár |
| 3. Különbségriport (ez a fájl) | `docs/SBD_VS_SPD_3.3.8_KULONBSEGEK_RNG_RIPORT.md` | Rendszerszintű és RNG-különbségek, oldalankénti értékek, teljes RNG-audit függelékek |

{{GEN:own_rng_audit}}

{{GEN:spd_rng_audit}}
