## 3. Loot, ládák, fejlesztés és átok RNG

### 3.1. Szintenkénti véletlen tárgyak

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Általános tárgyak | 1–2 találom (`rng.randint(1, 2)`), a zóna `ZONE_LOOT`-jából, kivéve potion/scroll; `rng.choice` egyenletes | `createItems()`: `nItems = 3 + Random.chances({6,3,1})` → 3/4/5 tárgy 60/30/10%, LARGE esetén +2; `Random.Int(20)` dönt a típusról |
| Potion/scroll | 2–7 potion és 2–7 scroll külön-külön (`weighted_spawn_count`: 2/3/4/5/6/7 = 30/26/18/12/8/6%); az első potion mindig gyógyító; a `strength_potion` a véletlen poolból kimarad, csak az 5. szintenkénti fix adag jöhet | `Generator` POTION és SCROLL pakli; `defaultProbs` és `defaultProbs2` súlytáblák (12 elem), húzás után a súly csökken |
| Étel | 4 fix étel (`rng.choice(FOOD_KEYS)`) + a láda 80% eséllyel ételt is ad | `Generator.Category.FOOD` (weights 4/1/0…) és `DriedRose` / `CachedRations` speciális források |
| Erő-potion | `level.floor % 5 == 0` esetén pontosan 1 `strength_potion` | `StoneOfStrength` a kategória-pakliban (nem fix szintenkénti adag) |
| Felszerelés | szintenként 1 fegyver/páncél a zóna `GEAR_POOLS`-ából, `gear_drop` (előfejlesztés + enchant + átok) | `Generator` WEP/ARM paklik, `floorSetTierProbs` = `{0,75,20,4,1}`, `{0,25,50,20,5}`, `{0,0,40,50,10}`, `{0,0,20,40,40}`, `{0,0,0,20,80}` |
| Korlátozott dropok | nincs `LimitedDrops` megfelelő | `posNeeded` 2/5 szint, `souNeeded` 3/5, `asNeeded` 1/5, `enchStoneNeeded` 1/8, `intStoneNeeded`/`trinketCataNeeded` `Random.Int(4-depth)==0`, `labRoomNeeded` a 3./4. mélységen 50% |

A saját tárgyhelyezés (`game/core/dungeon_generator.py`):

{{OWN:game/core/dungeon_generator.py:_place_loot}}
{{OWN:game/data/items.py:roll_upgrade}}
{{OWN:game/data/items.py:gear_drop}}
{{OWN:game/data/items.py:maybe_enchant}}
{{OWN:game/data/items.py:maybe_curse}}
{{OWN:game/data/items.py:upgraded_key}}
{{OWN:game/data/items.py:split_upgrade}}

Az SPD szintgenerálás tárgyrésze (`RegularLevel.java`):

{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:createItems}}
{{SPD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:initRooms}}
{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/Dungeon.java:posNeeded|souNeeded|asNeeded|enchStoneNeeded|intStoneNeeded|trinketCataNeeded|labRoomNeeded}}

Az SPD kategória-paklik (`items/Generator.java`, részletek):

{{SPDGREP:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/items/Generator.java:defaultProbs|firstProb|secondProb|floorSetTierProbs|CATEGORY}}

### 3.2. Ládák, csontkupacok, Mimic

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Terem állapota | 45% üres (`rng.random() < 0.45`); ezután `roll`: <0,45 láda; 0,45–0,90 kupac; 0,90–0,96 láda **és** kupac; 0,96–1,00 semmi | `Heap.Type` a `createItems` szerint; ládák a terepen / szobákban |
| Láda tartalma | 1–3 tárgy a zónatáblából (`gear_drop`), 80% étel, 8% `upgrade_scroll`; arany `randint(4,18) * max(1, floor//3)` | `Heap.Type.CHEST` / `LOCKED_CHEST` / `CRYSTAL_CHEST` / `TOMB` / `SKELETON` / `REMAINS`; a `Heap.open(Hero)` adja a tartalmat |
| Mimic | a láda generálásakor `rng.random() < 0.01` (1%), a héj előre pirosas-barna | `MimicTooth.mimicChanceMultiplier()` szorzóval; alap Mimic esély 1/20 a chest-ágban; arany Mimic `Random.Int(10)==0` × szorzó; artifact `Random.Int(2)==0` vagy upgradable `Random.Int(4-level)==0` |
| Csontkupac | arany `randint(0, 9)`; megnyitáskor 18% (`roll < 0.18`) `wraith` spawn a közelben | `Heap.Type.SKELETON` / `REMAINS`; `Bones` a szinten |

A saját láda/kupac generálás (`game/core/dungeon_generator.py` és `game/game.py`):

{{OWN:game/core/dungeon_generator.py:_place_props}}
{{OWN:game/core/dungeon_generator.py:_prop_spot}}
{{LINES:game/game.py:1340:1365}}

### 3.3. Fejlesztés és átok értékei

| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Maximum | `MAX_UPGRADE = 20` | nincs `+20` plafon; `Item.upgrade()` egyszerűen `level++` |
| Előfejlesztés esélye | `roll_upgrade`: `+1` 10%, `+2` 3%, `+3` 1%; `depth_bonus = min(0.03, (floor-1)*0.0012)` hozzáadódik (a `+2`-re 1×, a `+3`-ra 0,4×) | a fejlesztés nem véletlen drop-érték, hanem `ScrollOfUpgrade` / `StoneOfEnchantment` használat |
| Átok | `CURSE_CHANCE = 0.07` (7%) fejlesztéskor/dropkor; erősség `-1..-3` (`MAX_CURSE = 3`) | `cursed` logikai érték; `Weapon.random()` / `Armor.random()`: `Random.Int(4)==0` majd `Random.Int(5)==0` ág ad `cursed = true`-t |
| Enchant | `maybe_enchant` esély a ritkasági táblából | `Weapon.random()`: `Random.Int(3)==0` → `enchant(null)`; `Armor.random()`: `Random.Int(3)==0` → `inscribe(null)` |

{{LINES:game/data/items.py:1:60}}

### 3.4. Fix és garantált dropok

| Tárgy | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Tengu-maszk | Tengu (10. szint) halálakor fix drop | `Tengu.die()`: `Dungeon.level.drop(new TengusMask(), pos)` |
| Piranha sült hús | minden pirája `meat`-et dob (`loot = ("meat",)`), ritka változatnál a `meat` is megmarad | `Piranha`: `loot = MysteryMeat.class`, `lootChance = 1f` |
| Ankh | nem található lootként, csak kereskedőnél (6/11/16/21. szint) | a `Generator` tárgy-paklijából / boltból |
| Yog-Dzewa | 0 XP, nincs kulcsa az `ENEMY_XP`-ben | `EXP = 50`; a `YogFist` `EXP = 5` |
| Ritka változat | 2% esély, `RareVariant` fix 100% drop | exotikus változat 2% (`swapMobAlts`), „rare mob” 2,5% (`addRareMobs`) |
