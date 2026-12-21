# Shattered Baldurs' Dungeon vs. Shattered Pixel Dungeon 3.3.8 — Különbségek és RNG-összehasonlító riport

**Készült:** 2026-12-15  
**Saját játék gyökere:** `C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e`  
**SPD 3.3.8 forrásmappa:** `C:\Users\reuco\Downloads\shattered-pixel-dungeon-3.3.8 másolata`  
**Kimeneti fájl:** `C:\Users\reuco\.config\freebuff-desktop\local-projects\7153f2df-cc75-4bbe-89b0-1da40c2b825e\docs\SBD_VS_SPD_3.3.8_KULONBSEGEK_RNG_RIPORT.md`  
**Repository:** `https://github.com/ReuDav/ShatteredBaldursDungeon`  
**Jelleg:** statikus, kódszintű összehasonlító riport, kiemelt fókusszal a véletlenszerűségre (RNG)

> Ez a harmadik riport a Shattered Baldurs' Dungeon és a Shattered Pixel Dungeon 3.3.8 közötti 
> különbségeket rendszerezi. Minden állítás a két forrásfa tényleges kódjából származik 
> (`game/**`, `helper/**`, `tests/**`, illetve `core/src/main/java/**`, `SPD-classes/src/main/java/**`), 
> valamint a korábban elkészült két nagy forráskód-riportból. A fő hangsúly az RNG-n van: 
> esélyek, százalékok, súlyozások, dobások, szorzók, véletlen spawn/loot/események. 
> A forrásfájlokban semmilyen módosítás nem történt, és nem készült git commit. 
> Generátor: `helper/generate_comparison_report.py`.

## Riporttérkép és méretbeli bontás

| Szakasz | Körülbelüli tartalom (bájt) |
| --- | --- |
| Kezdet (fejléc + TOC) | 0 |
| 0. Vezetői összefoglaló | 4,949 |
| 1. RNG-architektúra: hogyan lesz véletlen a két játékban | 20,671 |
| 2. Harci és támadási RNG | 22,487 |
| 3. Loot, ládák, fejlesztés és átok RNG | 43,798 |
| 4. Ellenségek, spawn és AI RNG | 42,682 |
| 5. Szintek, szobák, szakadékok és pályagenerálás RNG | 47,483 |
| 6. XP, szintlépés, ölés-számláló és kasztok | 31,258 |
| 7. Egyéb rendszerszintű, vizuális és technológiai különbségek | 6,648 |
| 8. Generált adattáblák és forrásrészletek | 102,732 |
| Függelék A — Saját játék teljes RNG-auditja | 186,108 |
| Függelék B — SPD 3.3.8 teljes RNG-auditja (core + SPD-classes) | 395,174 |
| **Teljes tartalom (fejléc nélkül)** | **903,990** |

## Tartalomjegyzék

  - [0. Vezetői összefoglaló](#0-vezetői-összefoglaló)
    - [0.1. A két játék alapadatai](#01-a-két-játék-alapadatai)
    - [0.2. A legfontosabb RNG-különbségek egy táblában](#02-a-legfontosabb-rng-különbségek-egy-táblában)
    - [0.3. Módszer](#03-módszer)
  - [1. RNG-architektúra: hogyan lesz véletlen a két játékban](#1-rng-architektúra-hogyan-lesz-véletlen-a-két-játékban)
    - [1.1. Generátorok és seedelés](#11-generátorok-és-seedelés)
    - [1.2. Súlyozott választás és eloszlások](#12-súlyozott-választás-és-eloszlások)
    - [1.3. RNG-jellegű sorok megoszlása](#13-rng-jellegű-sorok-megoszlása)
    - [1.4. A saját játék tárgy- és RNG-konstansai nyers formában](#14-a-saját-játék-tárgy-és-rng-konstansai-nyers-formában)
    - [1.5. A ritka változat dobása](#15-a-ritka-változat-dobása)
  - [2. Harci és támadási RNG](#2-harci-és-támadási-rng)
    - [2.1. Találati dobás összehasonlítása](#21-találati-dobás-összehasonlítása)
    - [2.2. Sebzés és védelem](#22-sebzés-és-védelem)
    - [2.3. Státuszok és debuff-esélyek](#23-státuszok-és-debuff-esélyek)
  - [3. Loot, ládák, fejlesztés és átok RNG](#3-loot-ládák-fejlesztés-és-átok-rng)
    - [3.1. Szintenkénti véletlen tárgyak](#31-szintenkénti-véletlen-tárgyak)
    - [3.2. Ládák, csontkupacok, Mimic](#32-ládák-csontkupacok-mimic)
    - [3.3. Fejlesztés és átok értékei](#33-fejlesztés-és-átok-értékei)
    - [3.4. Fix és garantált dropok](#34-fix-és-garantált-dropok)
  - [4. Ellenségek, spawn és AI RNG](#4-ellenségek-spawn-és-ai-rng)
    - [4.1. Szörny-összetétel és spawn súlyok](#41-szörny-összetétel-és-spawn-súlyok)
    - [4.2. Succubus AI és RNG](#42-succubus-ai-és-rng)
    - [4.3. Pirája AI és RNG](#43-pirája-ai-és-rng)
    - [4.4. Mozgás, szakadék- és átlós blokk, távolsági követés](#44-mozgás-szakadék-és-átlós-blokk-távolsági-követés)
    - [4.5. Csapdák és környezeti esélyek](#45-csapdák-és-környezeti-esélyek)
  - [5. Szintek, szobák, szakadékok és pályagenerálás RNG](#5-szintek-szobák-szakadékok-és-pályagenerálás-rng)
    - [5.1. Mélységek, zónák, főnökök](#51-mélységek-zónák-főnökök)
    - [5.2. Termek, szobák és méretek](#52-termek-szobák-és-méretek)
    - [5.3. Szakadékok és esés](#53-szakadékok-és-esés)
    - [5.4. Egyéb véletlen környezeti elemek](#54-egyéb-véletlen-környezeti-elemek)
  - [6. XP, szintlépés, ölés-számláló és kasztok](#6-xp-szintlépés-ölés-számláló-és-kasztok)
    - [6.1. XP-táblázat és szintlépés](#61-xp-táblázat-és-szintlépés)
    - [6.2. Kasztok és alkasztok](#62-kasztok-és-alkasztok)
    - [6.3. Ölés-számláló és szintlépési effekt](#63-ölés-számláló-és-szintlépési-effekt)
  - [7. Egyéb rendszerszintű, vizuális és technológiai különbségek](#7-egyéb-rendszerszintű-vizuális-és-technológiai-különbségek)
    - [7.1. 3D modellek, animáció és vizuális effektusok](#71-3d-modellek-animáció-és-vizuális-effektusok)
    - [7.2. Szerkesztő, override, build, mentés és UI](#72-szerkesztő-override-build-mentés-és-ui)
    - [7.3. Megőrzött követelmények ellenőrzőlistája](#73-megőrzött-követelmények-ellenőrzőlistája)
    - [7.4. Amit ez a riport nem állít](#74-amit-ez-a-riport-nem-állít)
  - [8. Generált adattáblák és forrásrészletek](#8-generált-adattáblák-és-forrásrészletek)
    - [8.1. Saját játék — ellenségtábla és XP](#81-saját-játék-ellenségtábla-és-xp)
    - [8.2. Saját játék — csapdatípusok és súlyok](#82-saját-játék-csapdatípusok-és-súlyok)
    - [8.3. Saját játék — zónák](#83-saját-játék-zónák)
    - [8.4. Saját játék — kulcsfüggvények teljes forrása](#84-saját-játék-kulcsfüggvények-teljes-forrása)
    - [8.5. SPD 3.3.8 — kulcsforrások](#85-spd-338-kulcsforrások)
    - [8.6. Korábbi riportok és a különbségriport viszonya](#86-korábbi-riportok-és-a-különbségriport-viszonya)
  - [Függelék A — Saját játék teljes RNG-auditja](#függelék-a-saját-játék-teljes-rng-auditja)
  - [Függelék B — SPD 3.3.8 teljes RNG-auditja (core + SPD-classes)](#függelék-b-spd-338-teljes-rng-auditja-core-spd-classes)

---

## 0. Vezetői összefoglaló


Ez a riport a **Shattered Baldurs' Dungeon (SBD)** és a **Shattered Pixel Dungeon 3.3.8 (SPD)** közötti különbségeket írja le. A fő hangsúly a **véletlenszerűségen (RNG)** van: minden esély, százalék, súly, kockadobás, szorzó és véletlen döntés mellett ott van a másik játék megfelelője és a forráshely.

### 0.1. A két játék alapadatai


| Mutató | Shattered Baldurs' Dungeon | SPD 3.3.8 (core + SPD-classes) |
| --- | --- | --- |
| Python fájl | 144 | – |
| Python sor | 58,941 | – |
| Python bájt | 2,644,165 | – |
| Java fájl | – | 1267 |
| Java sor | – | 222,549 |
| Java bájt | – | 6,869,064 |
| RNG-jellegű sor | 1,248 | 1,898 |

A korábban elkészült riportok (ezekre a különbségvizsgálat is támaszkodik):

| Riport | Útvonal | Bájt | SHA-256 (első 32 hex) |
| --- | --- | --- | --- |
| SPD 3.3.8 teljes forráskód-riport | docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md | 30,595,729 | 3c662bca5311ce1abf37a7d4ead825a5… |
| Saját játék teljes forráskód-riport | docs/SBD_TELJES_FORRASKOD_RIPORT.md | 12,037,646 | e4abe33bd993c68de2d1714308f97b0a… |


### 0.2. A legfontosabb RNG-különbségek egy táblában


| Terület | Shattered Baldurs' Dungeon | Shattered Pixel Dungeon 3.3.8 |
| --- | --- | --- |
| RNG-motor | Python `random.Random`, szintenként külön seed (`derive_seed(seed, floor)` és XOR-elt dekorációs/módosító streamek) | `com.watabou.utils.Random` verem (push/pop), `Dungeon.seedForDepth(depth, branch)` = `Dungeon.seed + depth + 30*branch`, MX3 seed-keverés |
| Találati dobás | `d20 + támadóbónusz ≥ THAC0 − AC`; természetes 20 mindig talál, 1 mindig mellé | `Random.Float(attackSkill) >= Random.Float(defenseSkill)`; nincs fix 1/20 szabály |
| Találati plafon | Megjelenített esély 5%–95% közé vágva (`accuracy_pct()`) | Nincs 95%-os plafon; a `Char.hit()` nyílt intervallumú lebegőpontos dobást hasonlít össze (és `INFINITE_ACCURACY = 1_000_000`) |
| Kockák | Explicit `Dice(n, sides, bonus)` objektumok, kritikus = kockák duplázása (`crit_multiplier = 2`) | Nincs kockaobjektum; `Random.IntRange` / `Random.NormalIntRange` / `Random.Float` hívások adnak sebzést |
| Sebzésvédelem | Lapos `DR` levonás, utána ellenállás `min(0.95, …)` plafonnal | `drRoll()` = `NormalIntRange(0, Barkskin)`; százalékos szorzók külön buffokból |
| Mentődobás | `saving_throw`: `d20 + bónusz + stat_mód ≥ DC` (alap DC 13) | Nincs d20 mentődobás; státuszoknál `Random.Float()` esély vagy buff-specifikus ellenállás |
| Loot-generálás | Zónánkénti fix `ZONE_LOOT` és `GEAR_POOLS`, egy tárgy/zóna táblából, `rng.choice` egyenletes választás | Két kategória-pakli (deck) csökkenő súlyokkal, `Random.chances`, `floorSetTierProbs` szint szerinti eloszlás, `LimitedDrops` garanciák |
| Fejlesztés | `+0..+20` (`MAX_UPGRADE = 20`); véletlen előfejlesztés `+1` 10%, `+2` 3%, `+3` 1% (+ mélység-bónusz) | Nincs `+20` plafon; a fejlesztés többnyire `ScrollOfUpgrade`/`StoneOfEnchantment` útján történik |
| Átok | `CURSE_CHANCE = 0.07`, erősség `-1..-3` (`MAX_CURSE = 3`) | Logikai `cursed` kapcsoló (Weapon/Armor `random()` ágak: `Int(4)==0` majd `Int(5)==0`), nincs `-1..-3` érték |
| Ellenség-ritkaság | 2% ritka változat (`maybe_rare_variant`), fix 100% drop, HP-szorzó 1,8–2,3 | `swapMobAlts`: 1/50 (2%) exotikus változat (`RatSkull` szorzóval); `addRareMobs` 2,5% a 4./9./14./19. mélységen |
| Szörny-spawn | Zónánkénti súlytábla (`zone.monsters`), `randint` + 30 próba, elite 12% | `MobSpawner.standardMobRotation(depth)` fix forgatókönyv 1–26. mélységre, 30 próba, 8 tile látótávolság-tiltás |
| Csapdák | 3-tól 6-ig (max 2/terem), súlyozott, mélység szerint változó tábla (`weight * trend`) | `nTraps()` = `NormalIntRange(2, 3 + depth/5)` |
| Szakadék | Zónánkénti blob-szám: sewers 2–4, prison 1–2, caves 7–11, dwarven 2–3, hell 3–5, final 0 | `Chasm` feature; `heroFall` esés → `FALL` mód; `heroLand`: vérzés + `max(HP/2, NormalIntRange(HP/2, HT/4))` sebzés |
| Szörnyek száma | `_populate` zónatábla szerint; nincs `mobLimit` képlet | `mobLimit()` = 0 az 1. mélységen, különben `3 + depth%5 + Random.Int(3)` (LARGE ×1,33) |
| XP-tábla | 1→30. szint, `LEVEL_XP_PER_LEVEL = 5 + 5*szint`; Yog-Dzewa 0 XP, a `ENEMY_XP`-ben nincs kulcsa | `Hero.maxExp(lvl) = 5 + lvl*5`, `MAX_LEVEL = 30`; Yog-Dzewa `EXP = 50` |
| Kasztok | 4 alapkaszt + 2 alkaszt (Gladiátor, Kensai) a harcosból, Tengu-maszkkal | 6 alapkaszt (Warrior, Mage, Rogue, Huntress, Duelist, Cleric) + alkasztok |

### 0.3. Módszer


1. A saját játék Python-forrását AST-vel és sorszintű RNG-mintával dolgozza fel a generátor (`game/**`, `helper/**`, `tests/**`, `main.py`).
2. Az SPD 3.3.8 `core` és `SPD-classes` Java-forrását fájlonként, metódus- és sorszinten olvassa be.
3. A kézi fejezetekben minden állítás mellett ott van a fájl és a függvény/metódus neve; a függelékekben a teljes RNG-audit és a kulcsfontosságú kódrészletek szerepelnek.
4. A riport **statikus**: a két forrás adott állapotát hasonlítja össze. Futásidejű összehasonlító mérés nem készült.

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

```python
  80| 
  81| 
  82| def room_count_target(zone, base_seed: int, depth: int) -> int:
  83|     """Scaled room count of one floor: ``round(base * 1.25..1.50)``."""
  84|     low, high = ROOM_COUNT_FACTOR
  85|     roll = random.Random(derive_seed(base_seed, depth) ^ 0x5EED).random()
  86|     factor = low + (high - low) * roll
  87|     target = round(zone.room_count * factor)
  88|     window = ROOM_COUNT_RANGES.get(zone.key)
  89|     if window is not None:
  90|         target = max(window[0], min(window[1], target))
  91|     return target
  92| 
  93| 
  94| class DungeonGenerator:
  95|     def __init__(self, seed: int = 1234) -> None:
  96|         self.seed = seed
  97| 
  98|     def generate(self, floor: int) -> Level:
  99|         zone = zone_for(floor)
 100|         rng = random.Random(derive_seed(self.seed, floor))
 101|         # The final chamber is hand-built: a room roll must never produce a
 102|         # cramped hall with no space for Yog-Dzewa.
 103|         level: Level | None = None
 104|         if boss_for(floor) == "yog_dzewa":
 105|             level = self._generate_final(floor, zone)
 106|         if level is None:
 107|             target = room_count_target(zone, self.seed, floor)
 108|             # Room count is a hard promise: if the normal room size cannot fit
 109|             # the target, the carver packs smaller rooms (tighter margin) until
 110|             # the floor holds the whole scaled count.
 111|             for compact in (1.0, 0.85, 0.72, 0.62, 0.55, 0.48):
 112|                 candidate = self._generate_once(floor, zone, rng, compact)
 113|                 if candidate is None:
 114|                     continue
 115|                 level = candidate
 116|                 if len(candidate.rooms) >= target:
 117|                     break
 118|         if level is None:
 119|             # Extremely unlikely fallback: a single big room.
 120|             level = self._fallback(floor, zone)
 121|         self._validate_doors(level)
 122|         self._connect_orphans(level)
 123|         # Special and hidden rooms decorate the finished floor: their own seed
 124|         # stream keeps the base layout (and the merchant chamber) untouched.
 125|         decor_rng = random.Random(derive_seed(self.seed, floor) ^ 0x517EC1A1)
 126|         self._place_special_rooms(decor_rng, level, level.start_room,
 127|                                   level.stairs_room)
 128|         self._clear_torch_overlaps(level)
 129|         self._fill_prop_grid(level)
 130|         return level
```


Az SPD RNG-mag (`SPD-classes/src/main/java/com/watabou/utils/Random.java`): a `Float`, `IntRange`, `NormalIntRange`, `chances` metódusok:

`float Float()`

```java
  77| 	public static synchronized float Float() {
  78| 		return Float(true);
  79| 	}
```

`int IntRange(int min, int max)`

```java
 132| 	public static int IntRange( int min, int max ) {
 133| 		return min + Int(max - min + 1);
 134| 	}
```

`int NormalIntRange(int min, int max)`

```java
 138| 	public static int NormalIntRange( int min, int max ) {
 139| 		return min + (int)((Float() + Float()) * (max - min + 1) / 2f);
 140| 	}
```

`int chances(float[] chances)`

```java
 175| 	public static int chances( float[] chances ) {
 176| 		
 177| 		int length = chances.length;
 178| 		
 179| 		float sum = 0;
 180| 		for (int i=0; i < length; i++) {
 181| 			sum += Math.max(0, chances[i]);
 182| 		}
 183| 
 184| 		if (sum <= 0){
 185| 			return -1;
 186| 		}
 187| 		
 188| 		float value = Float( sum );
 189| 		sum = 0;
 190| 		for (int i=0; i < length; i++) {
 191| 			sum += Math.max(0, chances[i]);
 192| 			if (value < sum) {
 193| 				return i;
 194| 			}
 195| 		}
 196| 		
 197| 		return -1;
 198| 	}
```

`K chances(HashMap<K,Float> chances)`

```java
 202| 	public static <K> K chances( HashMap<K,Float> chances ) {
 203| 		
 204| 		int size = chances.size();
 205| 
 206| 		Object[] values = chances.keySet().toArray();
 207| 		float[] probs = new float[size];
 208| 		float sum = 0;
 209| 		for (int i=0; i < size; i++) {
 210| 			probs[i] = chances.get( values[i] );
 211| 			sum += probs[i];
 212| 		}
 213| 		
 214| 		if (sum <= 0) {
 215| 			return null;
 216| 		}
 217| 		
 218| 		float value = Float( sum );
 219| 		
 220| 		sum = probs[0];
 221| 		for (int i=0; i < size; i++) {
 222| 			if (value < sum) {
 223| 				return (K)values[i];
 224| 			}
 225| 			sum += probs[i + 1];
 226| 		}
 227| 		
 228| 		return null;
 229| 	}
```

`void pushGenerator()`

```java
  47| 	public static synchronized void pushGenerator(){
  48| 		generators.push( new java.util.Random() );
  49| 	}
```

`void popGenerator()`

```java
  68| 	public static synchronized void popGenerator(){
  69| 		if (generators.size() == 1){
  70| 			Game.reportException( new RuntimeException("tried to pop the last random number generator!"));
  71| 		} else {
  72| 			generators.pop();
  73| 		}
  74| 	}
```


Az SPD mélység-seedje (`Dungeon.java`):

`long seedForDepth(int depth, int branch)`

```java
 418| 	public static long seedForDepth(int depth, int branch){
 419| 		int lookAhead = depth;
 420| 		lookAhead += 30*branch; //Assumes depth is always 1-30, and branch is always 0 or higher
 421| 
 422| 		Random.pushGenerator( seed );
 423| 
 424| 			for (int i = 0; i < lookAhead; i ++) {
 425| 				Random.Long(); //we don't care about these values, just need to go through them
 426| 			}
 427| 			long result = Random.Long();
 428| 
 429| 		Random.popGenerator();
 430| 		return result;
 431| 	}
```


### 1.2. Súlyozott választás és eloszlások


| Eloszlás | SBD példa | SPD példa |
| --- | --- | --- |
| Egyenletes | `_weighted_choice(rng, zone.monsters)` súlytábla; `rng.choice(SCROLL_KEYS)` | `Random.IntRange(4, 6)` (Succubus blink), `Random.oneOf(...)` |
| Háromszög / normál | – (nincs `NormalIntRange` megfelelő) | `NormalIntRange(2, 3 + depth/5)` csapdák, `Random.NormalIntRange(25, 30)` Succubus sebzés, `NormalIntRange(0, 10)` páncél |
| Súlyozott 2–7 darabszám | `weighted_spawn_count`: 30/26/18/12/8/6% a 2/3/4/5/6/7 értékre | `Random.chances(new float[]{6, 3, 1})` → 3/4/5 tárgy 60/30/10% |
| Csökkenő pakli | nincs; minden választás azonos súllyal | `Generator` két pakli (`firstProb`, `secondProb`), a húzott kategória súlya csökken, az ARTIFACT nem áll vissza |

A saját súlyozott tárgyszám (`game/data/items.py`):

`weighted_spawn_count(rng) -> int`

```python
1169| def weighted_spawn_count(rng) -> int:
1170|     """2-7 items per floor, weighted against the larger counts.
1171| 
1172|     2 is the most likely roll, 7 the rarest: the exact opposite of a flat
1173|     distribution, so most floors are lean and the jackpot floor stands out.
1174|     """
1175|     roll = rng.random() * 100.0
1176|     cumulative = 0.0
1177|     for count, weight in ((2, 30), (3, 26), (4, 18), (5, 12), (6, 8), (7, 6)):
1178|         cumulative += weight
1179|         if roll < cumulative:
1180|             return count
1181|     return 7
```

`weighted_potion_key(rng) -> str`

```python
 901| def weighted_potion_key(rng) -> str:
 902|     """Pick one potion type; every key is possible, strength is rare."""
 903|     keys = list(POTION_KEYS)
 904|     weights = [max(1, int(POTION_SPAWN_WEIGHTS.get(key, 1))) for key in keys]
 905|     return rng.choices(keys, weights=weights, k=1)[0]
```

`weighted_trap_key(rng, floor: int) -> str`

```python
 251| def weighted_trap_key(rng, floor: int) -> str:
 252|     """Pick one trap using only the depth-gated weight table."""
 253|     table = trap_spawn_table(floor)
 254|     if not table:
 255|         return "burning"
 256|     keys = [key for key, _weight in table]
 257|     weights = [weight for _key, weight in table]
 258|     return rng.choices(keys, weights=weights, k=1)[0]
```


### 1.3. RNG-jellegű sorok megoszlása


**Saját játék — legtöbb RNG-jellegű sort tartalmazó fájlok:**

| Fájl | RNG-sor | Összes sor |
| --- | --- | --- |
| game/core/dungeon_generator.py | 387 | 3174 |
| game/core/combat_engine.py | 140 | 3130 |
| game/data/items.py | 131 | 1636 |
| game/data/bestiary.py | 76 | 466 |
| game/data/traps.py | 53 | 259 |
| game/core/dice_and_rules.py | 50 | 378 |
| game/game.py | 43 | 3299 |
| game/core/player.py | 24 | 1248 |
| helper/generate_spd_source_report.py | 23 | 1352 |
| game/bosses/yog_dzewa.py | 19 | 302 |
| helper/generate_comparison_report.py | 19 | 589 |
| tests/test_rules.py | 19 | 207 |
| tests/test_trap_system.py | 18 | 311 |
| game/core/dev_console.py | 16 | 262 |
| game/core/world.py | 15 | 928 |
| game/data/abilities.py | 15 | 191 |
| game/render3d/renderer3d.py | 15 | 3245 |
| helper/generate_own_source_report.py | 14 | 1444 |
| game/bosses/tengu.py | 13 | 182 |
| game/ui/hud.py | 13 | 2690 |
| game/bosses/dm300.py | 12 | 222 |
| game/bosses/dwarf_king.py | 10 | 147 |
| tests/test_bosses.py | 10 | 332 |
| tests/test_subclasses_mask.py | 10 | 466 |
| tests/test_update_systems.py | 10 | 378 |
| game/render3d/models.py | 6 | 4497 |
| tests/test_combat.py | 6 | 247 |
| tests/test_new_weapons.py | 6 | 573 |
| tests/test_succubus_console.py | 6 | 217 |
| game/bosses/base.py | 4 | 108 |

**SPD 3.3.8 — legtöbb RNG-jellegű sort tartalmazó fájlok:**

| Fájl | RNG-sor | Összes sor |
| --- | --- | --- |
| items/Generator.java | 75 | 980 |
| effects/Speck.java | 61 | 564 |
| ui/TitleBackground.java | 53 | 741 |
| levels/RegularLevel.java | 46 | 910 |
| items/wands/CursedWand.java | 27 | 1289 |
| actors/hero/Hero.java | 23 | 2638 |
| items/armor/Armor.java | 21 | 920 |
| items/artifacts/DriedRose.java | 20 | 1045 |
| levels/rooms/standard/entrance/EntranceRoom.java | 20 | 189 |
| levels/rooms/standard/StandardRoom.java | 20 | 195 |
| ui/changelist/v0_6_X_Changes.java | 20 | 914 |
| actors/mobs/GnollGeomancer.java | 18 | 899 |
| actors/mobs/YogDzewa.java | 18 | 691 |
| items/weapon/Weapon.java | 18 | 663 |
| Dungeon.java | 17 | 1094 |
| items/rings/RingOfWealth.java | 17 | 326 |
| actors/mobs/DM300.java | 16 | 707 |
| ui/changelist/v0_7_X_Changes.java | 16 | 929 |
| actors/mobs/DwarfKing.java | 15 | 812 |
| effects/MagicMissile.java | 15 | 692 |
| actors/hero/abilities/duelist/ElementalStrike.java | 14 | 584 |
| actors/mobs/Elemental.java | 14 | 616 |
| actors/mobs/Mob.java | 14 | 1512 |
| actors/mobs/VaultMob.java | 14 | 226 |
| actors/mobs/YogFist.java | 14 | 631 |
| items/wands/Wand.java | 14 | 883 |
| items/wands/WandOfRegrowth.java | 14 | 513 |
| levels/builders/FigureEightBuilder.java | 14 | 289 |
| levels/builders/RegularBuilder.java | 14 | 248 |
| levels/Level.java | 14 | 1658 |


A teljes, soronkénti auditokat a Függelék A (saját játék) és a Függelék B (SPD 3.3.8) tartalmazza.

### 1.4. A saját játék tárgy- és RNG-konstansai nyers formában


**Saját játék — tárgy-gazdasági és RNG-konstansok (kódból):**

| Konstans / tábla | Érték (repr) |
| --- | --- |
| MAX_UPGRADE | 20 |
| MAX_CURSE | 3 |
| CURSE_CHANCE | 0.07 |
| UPGRADE_CHANCES | ((1, 0.1), (2, 0.03), (3, 0.01)) |
| PROFICIENCY_MAX | 5 |
| PROFICIENCY_LEVEL_STEPS | (10, 15, 20, 25, 30) |
| PROFICIENCY_RANKS | ('Kezdő', 'Tanonc', 'Gyakorlott', 'Haladó', 'Mester', 'Nagymester') |
| PROFICIENCY_NAMES | {'dagger': 'Tőr', 'short_sword': 'Rövid kard', 'long_sword': 'Hosszú kard', 'two_handed_sword': 'Kétkezes kard', 'blunt': 'Hajnalcsillag / buzogány / kalapács', 'axe': 'Csatabárd / fejsze', 'polearm': 'Lándzsa / rúdfegyver', 'bow': 'Íj / számszeríj', 'thrown': 'Dobófegyver', 'whip': 'Ostor', 'other': 'Egyéb fegyver'} |
| POTION_SPAWN_WEIGHTS | {'small_heal': 8, 'heal_potion': 8, 'greater_heal': 8, 'experience': 5, 'frost': 8, 'haste': 8, 'invisibility': 8, 'levitation': 8, 'liquid_flame': 8, 'mind_vision': 8, 'paralytic_gas': 8, 'purity': 5, 'toxic_gas': 8, 'corrosive_gas': 8, 'might': 4, 'antidote': 8, 'holy_water': 8, 'ward_draught': 8, 'ring_ward': 8, 'strength_potion': 1} |
| POTION_KEYS | ('small_heal', 'heal_potion', 'greater_heal', 'experience', 'frost', 'haste', 'invisibility', 'levitation', 'liquid_flame', 'mind_vision', 'paralytic_gas', 'purity', 'toxic_gas', 'corrosive_gas', 'might', 'antidote', 'holy_water', 'ward_draught', 'ring_ward', 'strength_potion') |
| SCROLL_KEYS | ('identify', 'upgrade_scroll', 'terror', 'magic_mapping', 'remove_curse', 'recharging', 'challenge', 'teleportation', 'psionic_blast', 'lullaby', 'mirror_image', 'enchantment', 'wipe_out', 'healing_scroll') |
| FOOD_KEYS | ('ration', 'bread', 'meat', 'fruit') |
| THROWN_WEAPONS | ('dart', 'incendiary_dart', 'shuriken', 'curare_dart', 'javelin', 'tomahawk', 'boomerang', 'throwing_knife', 'throwing_stone', 'fishing_spear', 'throwing_club', 'tipped_dart', 'throwing_spear', 'kunai', 'bolas', 'heavy_boomerang', 'trident', 'throwing_hammer', 'force_cube') |
| THROWABLE_POTIONS | ('liquid_flame', 'paralytic_gas', 'toxic_gas', 'corrosive_gas') |
| ZONE_LOOT | {'sewers': ['small_heal', 'small_heal', 'heal_potion', 'heal_potion', 'antidote', 'ration', 'ration', 'bread', 'bread', 'bread', 'fruit', 'fruit', 'meat', 'dagger', 'poisoned_dagger', 'worn_shortsword', 'cudgel', 'club', 'shortsword', 'knuckleduster', 'dart', 'throwing_stone', 'cloth', 'buckler', 'small_shield'], 'prison': ['small_heal', 'heal_potion', 'heal_potion', 'antidote', 'antidote', 'healing_scroll', 'bread', 'meat', 'fruit', 'ration', 'ration', 'poisoned_dagger', 'dirk', 'quarterstaff', 'shortsword', 'rapier', 'spear', 'pickaxe', 'sickle', 'sword', 'morning_star', 'light_crossbow', 'throwing_knife', 'shuriken', 'fishing_spear', 'tipped_dart', 'leather', 'studded', 'hide', 'round_shield', 'medium_shield'], 'caves': ['small_heal', 'heal_potion', 'heal_potion', 'greater_heal', 'antidote', 'antidote', 'meat', 'meat', 'fruit', 'bread', 'ration', 'rapier', 'scimitar', 'whip', 'mace',… |
| GEAR_POOLS | {'sewers': ['worn_shortsword', 'dagger', 'poisoned_dagger', 'cudgel', 'club', 'knuckleduster', 'shortsword', 'dart', 'throwing_stone', 'cloth', 'leather', 'buckler', 'small_shield'], 'prison': ['dirk', 'quarterstaff', 'shortsword', 'spear', 'sword', 'rapier', 'morning_star', 'pickaxe', 'sickle', 'light_crossbow', 'throwing_knife', 'shuriken', 'fishing_spear', 'tipped_dart', 'leather', 'studded', 'hide', 'round_shield', 'medium_shield'], 'caves': ['sword', 'mace', 'scimitar', 'whip', 'sai', 'shortbow', 'sling', 'light_crossbow', 'javelin', 'throwing_spear', 'kunai', 'bolas', 'bow', 'chain', 'studded', 'kite', 'large_shield'], 'dwarven': ['longsword', 'battle_axe', 'flail', 'runic_blade', 'crossbow', 'heavy_crossbow', 'katana', 'broadsword', 'bastard_sword', 'longbow', 'assassins_blade', 'boomerang', 'heavy_boomerang', 'throwing_club', 'curare_dart', 'tomahawk', 'scale', 'splint', 'chain'… |
| GEAR_SYNERGIES | (GearRule(name='Pajzsfal', weapons=frozenset({'poisoned_dagger', 'rapier', 'dagger', 'longsword', 'katana', 'scimitar', 'shortsword', 'sword', 'worn_shortsword', 'dirk', 'runic_blade'}), armors=frozenset(), shields=frozenset({'small_shield', 'medium_shield', 'kite', 'buckler', 'round_shield'}), ac=-1, hit=0, damage=0), GearRule(name='Kétkezes súly', weapons=frozenset({'battle_axe', 'greatsword', 'greataxe', 'glaive', 'broadsword', 'war_hammer', 'war_scythe'}), armors=frozenset(), shields=frozenset(), ac=0, hit=0, damage=2), GearRule(name='Vadász összhang', weapons=frozenset({'composite_longbow', 'heavy_crossbow', 'shortbow', 'light_crossbow', 'sling', 'crossbow', 'longbow', 'bow'}), armors=frozenset({'studded', 'robes', 'leather', 'hide', 'cloth'}), shields=frozenset(), ac=0, hit=2, damage=0), GearRule(name='Rúnaösszhang', weapons=frozenset({'mage_staff', 'wand'}), armors=frozenset({'ro… |
| ENCHANTMENTS | {'blazing': Enchantment(key='blazing', name='Lángoló', color=(238, 126, 44), description='Találatkor lángra lobban a penge: égés 4 mp-re.', effect='burn', proc=0.25), 'venomous': Enchantment(key='venomous', name='Mérgező', color=(126, 190, 84), description='Találatkor méreg marja az ellenfelet 8 mp-en át.', effect='poison', proc=0.28), 'grim': Enchantment(key='grim', name='Kaszás', color=(198, 52, 52), description='Időnként halálos csapást mér: +60% sebzés.', effect='grim', proc=0.12), 'stunning': Enchantment(key='stunning', name='Kábító', color=(232, 208, 96), description='Találatkor 1,5 mp-re megbénítja az ellenfelet.', effect='stun', proc=0.16), 'vampiric': Enchantment(key='vampiric', name='Vérszívó', color=(174, 32, 64), description='A sebzés negyedét életerőként szívja el.', effect='vampiric', proc=0.22), 'chilling': Enchantment(key='chilling', name='Fagyasztó', color=(124, 196, 23… |
| STARTER_INVENTORY | {'small_heal': 2, 'heal_potion': 3, 'antidote': 1, 'holy_water': 1, 'ration': 2, 'bread': 1} |


### 1.5. A ritka változat dobása


A saját játékban a ritka változat esélye alapból 2%, és a dobás a közös generátor-streamet nem fogyasztja:

`maybe_rare_variant(monster: Monster, rng, chance: float=0.02) -> Monster`

```python
 367| def maybe_rare_variant(monster: Monster, rng, chance: float = 0.02) -> Monster:
 368|     """Promote ``monster`` to its family's rare variant with a small chance."""
 369|     variant = RARE_VARIANTS.get(getattr(monster, "template_key", ""))
 370|     if variant is None or rng.random() >= chance:
 371|         return monster
 372|     monster.name = variant.name
 373|     monster.color = variant.color
 374|     monster.max_hp = max(1, int(monster.max_hp * variant.hp_mult))
 375|     monster.hp = monster.max_hp
 376|     if monster.attack is not None:
 377|         monster.attack = replace(monster.attack, dice=variant.dice,
 378|                                  hit_bonus=monster.attack.hit_bonus + 1)
 379|     monster.loot = [variant.drop]
 380|     if getattr(monster, "template_key", "") == "piranha" and \
 381|             "meat" not in monster.loot:
 382|         # Every piranha, rare or not, leaves cooked meat (plus its rare drop).
 383|         monster.loot.append("meat")
 384|     monster.scale *= 1.08
 385|     monster.rare_variant = True
 386|     return monster
```


Az SPD-ben ugyanez a `MobSpawner.swapMobAlts()` (1/50 = 2%, `RatSkull.exoticChanceMultiplier()` szorzóval) és `addRareMobs()` (2,5% a 4./9./14./19. mélységen):

`void swapMobAlts(ArrayList<Class<?extends Mob>> rotation)`

```java
 244| 	private static void swapMobAlts(ArrayList<Class<?extends Mob>> rotation) {
 245| 		float altChance = 1 / 50f * RatSkull.exoticChanceMultiplier();
 246| 		for (int i = 0; i < rotation.size(); i++) {
 247| 			if (Random.Float() < altChance) {
 248| 				Class<? extends Mob> cl = rotation.get(i);
 249| 				Class<? extends Mob> alt = RARE_ALTS.get(cl);
 250| 				if (alt != null) {
 251| 					rotation.set(i, alt);
 252| 				}
 253| 			}
 254| 		}
 255| 	}
```

`void addRareMobs(int depth, ArrayList<Class<?extends Mob>> rotation)`

```java
 215| 	public static void addRareMobs( int depth, ArrayList<Class<?extends Mob>> rotation ){
 216| 
 217| 		switch (depth){
 218| 
 219| 			// Sewers
 220| 			default:
 221| 				return;
 222| 			case 4:
 223| 				if (Random.Float() < 0.025f) rotation.add(Thief.class);
 224| 				return;
 225| 
 226| 			// Prison
 227| 			case 9:
 228| 				if (Random.Float() < 0.025f) rotation.add(Bat.class);
 229| 				return;
 230| 
 231| 			// Caves
 232| 			case 14:
 233| 				if (Random.Float() < 0.025f) rotation.add(Ghoul.class);
 234| 				return;
 235| 
 236| 			// City
 237| 			case 19:
 238| 				if (Random.Float() < 0.025f) rotation.add(Succubus.class);
 239| 				return;
 240| 		}
 241| 	}
```


## 2. Harci és támadási RNG


### 2.1. Találati dobás összehasonlítása


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Képlet | `attack_roll`: `d20 + erő_mód + jártasság + fegyver_bónusz ≥ THAC0 − effektív_AC` | `Char.hit()`: `acuRoll = Random.Float(attackSkill)`, `defRoll = Random.Float(defenseSkill)`; találat, ha `acuRoll >= defRoll` |
| Természetes 20 / 1 | `nat20_auto_hit = True`, `nat1_auto_miss = True` (`DEFAULT_RULES`) | Nincs természetes 1/20 szabály |
| Plafon | `Player.accuracy_pct()` 5%–95% közé vágja a kijelzett esélyt | Nincs 95%-os plafon; `INFINITE_ACCURACY = INFINITE_EVASION = 1_000_000`, „az infinite evasion veri az infinite accuracy-t” |
| Módosítók | THAC0-ból, STR-módból, jártasságból, fegyverbónuszból | Bless ×1,25, Hex ×0,8, Daze ×0,5, `ChampionEnemy.evasionAndAccuracyFactor()`, `AscensionChallenge`, talentek, `accMulti`, `RingOfAccuracy` / `RingOfEvasion` |
| Kritikus | `crit_multiplier = 2` (kockák duplázása); Kensai jártasság kritikus esélye az ütéskörben `min(0.5, crit_chance)` | Külön kritikus-rendszer a fegyverektől/buffoktól (pl. `Weapon` / `Char.crit()`), nem a `Char.hit()` része |

A saját találati dobás (`game/core/dice_and_rules.py`):

`attack_roll(roller: DiceRoller, *, thac0: int, ac: int, str_hit_mod: int=0, prof_bonus: int=0, misc_bonus: int=0, mode: str='thac0', nat20_auto_hit: bool=True, nat1_auto_miss: bool=True) -> AttackRoll`

```python
 203| def attack_roll(
 204|     roller: DiceRoller,
 205|     *,
 206|     thac0: int,
 207|     ac: int,
 208|     str_hit_mod: int = 0,
 209|     prof_bonus: int = 0,
 210|     misc_bonus: int = 0,
 211|     mode: str = "thac0",
 212|     nat20_auto_hit: bool = True,
 213|     nat1_auto_miss: bool = True,
 214| ) -> AttackRoll:
 215|     """Roll a d20 attack.
 216| 
 217|     ``mode="thac0"``: hit when ``roll >= THAC0 - AC``.
 218|     ``mode="ascending"``: classic attack-bonus mode; AC is converted with
 219|     ``asc_ac = 20 - AC`` so the same descending AC values can be reused.
 220|     """
 221|     if mode not in ("thac0", "ascending"):
 222|         raise ValueError(f"unknown attack mode: {mode}")
 223|     natural = roller.d20()
 224|     total = natural + int(str_hit_mod) + int(prof_bonus) + int(misc_bonus)
 225|     threshold = int(thac0) - int(ac) if mode == "thac0" else 20 - int(ac)
 226|     hit = total >= threshold
 227|     crit = natural == 20
 228|     fumble = natural == 1
 229|     if crit and nat20_auto_hit:
 230|         hit = True
 231|     if fumble and nat1_auto_miss:
 232|         hit = False
 233|     return AttackRoll(
 234|         natural=natural,
 235|         total=total,
 236|         threshold=threshold,
 237|         hit=hit,
 238|         crit=crit,
 239|         fumble=fumble,
 240|         ac=int(ac),
 241|         thac0=int(thac0),
 242|         mode=mode,
 243|         parts={"STR": int(str_hit_mod), "Prof": int(prof_bonus), "Misc": int(misc_bonus)},
 244|     )
```


A jártasság és a plafon (`game/core/player.py`):

`accuracy_pct(self, target_ac: int=10) -> float`

```python
 418|     def accuracy_pct(self, target_ac: int = 10) -> float:
 419|         """Live chance to land a melee hit, capped at 95%."""
 420|         str_mod, prof, misc = self.hit_mods()
 421|         need = self.effective_thac0() - int(target_ac) - (str_mod + prof + misc)
 422|         need = max(2, min(20, need))
 423|         chance = (21 - need) / 20.0
 424|         return max(0.05, min(0.95, chance))
```

`proficiency_crit_chance(self, key: str | None=None) -> float`

```python
 409|     def proficiency_crit_chance(self, key: str | None = None) -> float:
 410|         return self.proficiency_bonus(key)["crit_pct"] / 100.0
```


Az SPD találati dobása (`Char.hit()`):

`boolean hit(Char attacker, Char defender, boolean magic)`

```java
 620| 	final public static boolean hit( Char attacker, Char defender, boolean magic ) {
 621| 		return hit(attacker, defender, magic ? 2f : 1f, magic);
 622| 	}
```


Az SPD sebzés- és pontosítás-számítása (`Hero.attackSkill`, `Hero.evasion`):

`int attackSkill(Char target)`

```java
 505| 	public int attackSkill( Char target ) {
 506| 		KindOfWeapon wep = belongings.attackingWeapon();
 507| 		
 508| 		float accuracy = 1;
 509| 		accuracy *= RingOfAccuracy.accuracyMultiplier( this );
 510| 		
 511| 		//precise assault and liquid agility
 512| 		if (!(wep instanceof MissileWeapon)) {
 513| 			if ((hasTalent(Talent.PRECISE_ASSAULT) || hasTalent(Talent.LIQUID_AGILITY))
 514| 					//does not trigger on ability attacks
 515| 					&& belongings.abilityWeapon != wep && buff(MonkEnergy.MonkAbility.UnarmedAbilityTracker.class) == null){
 516| 
 517| 				//non-duelist benefit for precise assault, can stack with liquid agility
 518| 				if (heroClass != HeroClass.DUELIST) {
 519| 					//persistent +10%/20%/30% ACC for other heroes
 520| 					accuracy *= 1f + 0.1f * pointsInTalent(Talent.PRECISE_ASSAULT);
 521| 				}
 522| 
 523| 				if (wep instanceof Flail && buff(Flail.SpinAbilityTracker.class) != null){
 524| 					//do nothing, this is not a regular attack so don't consume talent fx
 525| 				} else if (wep instanceof Crossbow && buff(Crossbow.ChargedShot.class) != null){
 526| 					//do nothing, this is not a regular attack so don't consume talent fx
 527| 				} else if (buff(Talent.PreciseAssaultTracker.class) != null) {
 528| 					// 2x/5x/inf. ACC for duelist if she just used a weapon ability
 529| 					switch (pointsInTalent(Talent.PRECISE_ASSAULT)){
 530| 						default: case 1:
 531| 							accuracy *= 2; break;
 532| 						case 2:
 533| 							accuracy *= 5; break;
 534| 						case 3:
 535| 							accuracy *= Float.POSITIVE_INFINITY; break;
 536| 					}
 537| 				} else if (buff(Talent.LiquidAgilACCTracker.class) != null){
 538| 					// 3x/inf. ACC, depending on talent level
 539| 					accuracy *= pointsInTalent(Talent.LIQUID_AGILITY) == 2 ? Float.POSITIVE_INFINITY : 3f;
 540| 					Talent.LiquidAgilACCTracker buff = buff(Talent.LiquidAgilACCTracker.class);
 541| 					buff.uses--;
 542| 				}
 543| 			}
 544| 		} else {
 545| 			if (buff(Momentum.class) != null && buff(Momentum.class).freerunning()){
 546| 				accuracy *= 1f + pointsInTalent(Talent.PROJECTILE_MOMENTUM)/2f;
 547| 			}
 548| 		}
 549| 
 550| 		if (buff(Scimitar.SwordDance.class) != null){
 551| 			accuracy *= 1.50f;
 552| 		}
 553| 		
 554| 		if (!RingOfForce.fightingUnarmed(this)) {
 555| 			return Math.max(1, Math.round(attackSkill * accuracy * wep.accuracyFactor( this, target )));
 556| 		} else {
 557| 			return Math.max(1, Math.round(attackSkill * accuracy));
 558| 		}
 559| 	}
```

`int defenseSkill(Char enemy)`

```java
 562| 	public int defenseSkill( Char enemy ) {
 563| 
 564| 		if (buff(Combo.ParryTracker.class) != null){
 565| 			if (canAttack(enemy) && !isCharmedBy(enemy)){
 566| 				Buff.affect(this, Combo.RiposteTracker.class).enemy = enemy;
 567| 			}
 568| 			return INFINITE_EVASION;
 569| 		}
 570| 
 571| 		if (buff(RoundShield.GuardTracker.class) != null){
 572| 			return INFINITE_EVASION;
 573| 		}
 574| 		
 575| 		float evasion = defenseSkill;
 576| 		
 577| 		evasion *= RingOfEvasion.evasionMultiplier( this );
 578| 
 579| 		if (buff(Talent.LiquidAgilEVATracker.class) != null){
 580| 			if (pointsInTalent(Talent.LIQUID_AGILITY) == 1){
 581| 				evasion *= 3f;
 582| 			} else if (pointsInTalent(Talent.LIQUID_AGILITY) == 2){
 583| 				return INFINITE_EVASION;
 584| 			}
 585| 		}
 586| 
 587| 		if (buff(Quarterstaff.DefensiveStance.class) != null){
 588| 			evasion *= 3;
 589| 		}
 590| 		
 591| 		if (paralysed > 0) {
 592| 			evasion /= 2;
 593| 		}
 594| 
 595| 		if (belongings.armor() != null) {
 596| 			evasion = belongings.armor().evasionFactor(this, evasion);
 597| 
 598| 			//stone specifically overrides to 0 always, guaranteed hit
 599| 			if (belongings.armor().hasGlyph(Stone.class, this) && !Stone.testingEvasion()){
 600| 				return 0;
 601| 			}
 602| 		}
 603| 
 604| 		return Math.max(1, Math.round(evasion));
 605| 	}
```


### 2.2. Sebzés és védelem


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Alapképlet | `roll_damage`: kockadobás `Dice(n, sides, bonus)` + képesség-/fegyver-bónusz; kritikusnál a kocka duplázódik | `Char.attack(enemy, dmgMulti, dmgBonus, accMulti)` és `damage()`: véletlen bázis + szorzók, majd `drRoll()` kivonás |
| Páncélvédelem | `flat_dr` lapos levonás; utána `resist` százalékos csökkentés `min(0.95, …)` plafonnal | `drRoll()` = `NormalIntRange(0, Barkskin.currentLevel(this))`; a páncélzés részben kitérés (`defenseSkill`) |
| Sebzésminimum | `max(1, …)` | `max(1, …)` a `Char.damage()`-ben |
| Felső sebzéshatár | `Kai` (10 mp aktív): felső határ = `count*sides + bonus + damage_bonus + bonus_damage + marked_bonus` | Nincs `Kai`; szorzók: Fury ×1,5, PowerOfMany ×1,25, BeamingRay ×1,3 + 0,05×talent, Weakness ×0,67, ScrollOfChallenge ×0,67, AuraOfProtection ×0,9−0,1×talent, MeditateResistance ×0,2, StoneOfAggression (boss) ×0,5, YogDzewa ×0,5, Vulnerable ×1,33 |

`roll_damage(roller: DiceRoller, dice: Dice, *, str_mod: int=0, weapon_mod: int=0, buff_mod: int=0, crit: bool=False, crit_multiplier: int=2, flat_dr: int=0, resist_pct: float=0.0, min_damage: int=1) -> DamageRoll`

```python
 275| def roll_damage(
 276|     roller: DiceRoller,
 277|     dice: Dice,
 278|     *,
 279|     str_mod: int = 0,
 280|     weapon_mod: int = 0,
 281|     buff_mod: int = 0,
 282|     crit: bool = False,
 283|     crit_multiplier: int = 2,
 284|     flat_dr: int = 0,
 285|     resist_pct: float = 0.0,
 286|     min_damage: int = 1,
 287| ) -> DamageRoll:
 288|     """Roll damage, apply critical doubling, then flat DR and percent resist."""
 289|     count = dice.count * (max(1, crit_multiplier) if crit else 1)
 290|     rolled = roller.roll(count, dice.sides, dice.bonus)
 291|     raw = rolled.total + int(str_mod) + int(weapon_mod) + int(buff_mod)
 292|     raw = max(int(min_damage), raw)
 293|     after_dr = max(0, raw - max(0, int(flat_dr)))
 294|     resist = min(0.95, max(0.0, float(resist_pct)))
 295|     final = max(0, math.floor(after_dr * (1.0 - resist)))
 296|     return DamageRoll(raw, final, rolled, int(str_mod), int(weapon_mod), int(buff_mod), int(flat_dr), resist, crit)
```

`saving_throw(roller: DiceRoller, *, dc: int, save_bonus: int=0, stat_mod: int=0) -> SaveResult`

```python
 324| def saving_throw(
 325|     roller: DiceRoller,
 326|     *,
 327|     dc: int,
 328|     save_bonus: int = 0,
 329|     stat_mod: int = 0,
 330| ) -> SaveResult:
 331|     natural = roller.d20()
 332|     total = natural + int(save_bonus) + int(stat_mod)
 333|     return SaveResult(natural, total, int(dc), total >= int(dc), int(save_bonus), int(stat_mod))
```


Az SPD `drRoll()` és `Char.attack()`:

`int drRoll()`

```java
 706| 	public int drRoll() {
 707| 		int dr = 0;
 708| 
 709| 		dr += Random.NormalIntRange( 0 , Barkskin.currentLevel(this) );
 710| 
 711| 		return dr;
 712| 	}
```

`boolean attack(Char enemy)`

```java
 364| 	final public boolean attack( Char enemy ){
 365| 		return attack(enemy, 1f, 0f, 1f);
 366| 	}
```


### 2.3. Státuszok és debuff-esélyek


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Alapmódszer | `try_status(target, key, dc=13, stat="CON")` → `saving_throw(d20 + bónusz + stat_mód ≥ 13)`; mentés esetén nincs hatás | Nincs d20 mentődobás; buffok saját `Random.Float()` eséllyel vagy ellenállással (`Char.resist`, immunitás, pl. Succubus immunis `Charm`-ra) |
| Méreg-őr | `poison` ellen +5 mentésbónusz, ha `poison_ward` | – |
| Élőholt | `undead` ellen `poison`/`bleed` nem hat | – |
| Succubus csábítás | 33% (`SUCCUBUS_CHARM_CHANCE = 0.33`), 10 mp (`SUCCUBUS_CHARM_DURATION = 10.0`), csak az adott Succubus közelharci támadását tiltja | `Random.Int(3) == 0` (33,3%), `Charm.DURATION/2 = 5 mp`, `Charm.DURATION = 10f`, `ignoreNextHit = true` |
| Succubus teleport | 10 mp-es periódus (`SUCCUBUS_BLINK_COOLDOWN = 10.0`), 3–6 csempe közötti távolságból, 24 próba, 0,9–1,8 csempe sugarú helyre | `blinkCooldown = Random.IntRange(4, 6)` (kör), `Random.element(candidates)` a jelöltek közül |
| Succubus sebzés | `Dice(2, 8, 2)` | `damageRoll` = `NormalIntRange(25, 30)`; páncél `drRoll() + NormalIntRange(0, 10)` |
| Succubus HP / XP | 66 HP, AC 3, THAC0 16, XP 12 | 80 HP, XP 12 |

A saját `try_status` és a Succubus-RNG (`game/core/combat_engine.py`):

```python
  66|     "marked": "megjelölés",
  67| }
  68| 
  69| 
  70| def save_danger(key: str | None) -> str:
  71|     return SAVE_DANGER_NAMES.get(str(key or ""), "hatás")
  72| 
  73| 
  74| # ---------------------------------------------------------------------------
  75| # Effects in flight
  76| # ---------------------------------------------------------------------------
  77| 
  78| @dataclass
  79| class Projectile:
  80|     x: float
  81|     y: float
  82|     vx: float
  83|     vy: float
  84|     team: str
  85|     source: Entity | None
  86|     dice: Dice
  87|     color: tuple[int, int, int]
  88|     damage_type: str = "physical"
  89|     status_key: str | None = None
  90|     flat_bonus: int = 0
```

`try_status(self, target: Entity, key: str, *, dc: int=13, stat: str='CON', quiet: bool=False, duration: float=0.0) -> bool`

```python
2120|     def try_status(self, target: Entity, key: str, *, dc: int = 13, stat: str = "CON",
2121|                    quiet: bool = False, duration: float = 0.0) -> bool:
2122|         if not target.alive:
2123|             return False
2124|         if key == "burn" and getattr(target, "fire_immune", False):
2125|             if not quiet:
2126|                 self.log.add(f"{target.name} tűzből született - nem ég.", "magic")
2127|             return False
2128|         if "undead" in getattr(target, "traits", set()) and key in ("poison", "bleed"):
2129|             if not quiet:
2130|                 self.log.add(f"{target.name} élőholt - a {key} nem hat rá.", "magic")
2131|             return False
2132|         bonus = 5 if key == "poison" and target.statuses.has_tag("poison_ward") else 0
2133|         save = saving_throw(self.roller, dc=dc, save_bonus=bonus,
2134|                             stat_mod=target.stat_mod(stat))
2135|         if not quiet:
2136|             self.log.add(save.describe(
2137|                 f"{target.name} mentése {save_danger(key)} ellen"), "magic")
2138|         if save.success:
2139|             return False
2140|         effect = make_effect(key, duration=duration) if duration > 0 else make_effect(key)
2141|         target.statuses.add(effect)
2142|         self.add_floating(target.x, target.y - 32, effect.name, effect.color)
2143|         return True
```

`_update_succubi(self, dt: float) -> None`

```python
2672|     def _update_succubi(self, dt: float) -> None:
2673|         """Blink to a hero 3-6 tiles away, then try to charm him.
2674| 
2675|         The blink runs on a ten second clock per succubus, and the hero only
2676|         gets away when the demoness has no line of sight.  The charm is the
2677|         point of the blink: one roll in three, ten seconds of a melee block
2678|         that is tied to that one succubus only.
2679|         """
2680|         player = self.player
2681|         for monster in list(self.level.entities):
2682|             if not monster.alive or getattr(monster, "template_key", "") != "succubus":
2683|                 continue
2684|             monster.charm_timer = max(
2685|                 0.0, float(getattr(monster, "charm_timer", 0.0)) - dt)
2686|             monster.blink_timer = max(
2687|                 0.0, float(getattr(monster, "blink_timer", 0.0)) - dt)
2688|             if not player.alive or monster.blink_timer > 0.0:
2689|                 continue
2690|             if self._refuge and not getattr(monster, "is_boss", False):
2691|                 continue
2692|             dist = monster.distance_tiles(player)
2693|             if not (3.0 <= dist <= 6.0):
2694|                 continue
2695|             if not self.level.has_los((monster.x, monster.y),
2696|                                       (player.x, player.y)):
2697|                 continue
2698|             spot = self._succubus_blink_spot(monster)
2699|             if spot is None:
2700|                 continue
2701|             monster.blink_timer = SUCCUBUS_BLINK_COOLDOWN
2702|             old = (monster.x, monster.y)
2703|             monster.x, monster.y = spot
2704|             monster.ai_dir = None
2705|             monster.ai_timer = 0.0
2706|             self.add_burst(old[0], old[1], (232, 120, 180), life=0.7, radius=1.5)
2707|             self.add_burst(monster.x, monster.y, (232, 120, 180), life=0.9,
2708|                            radius=2.0)
2709|             self.log.add(f"{monster.name} sisteregve a hős mellé teleportál.",
2710|                          "combat")
2711|             self.add_floating(monster.x, monster.y - 44, "TELEPORT",
2712|                               (236, 150, 200))
2713|             if self.rng.random() < SUCCUBUS_CHARM_CHANCE:
2714|                 self._charm_hero(monster, player)
```

`_succubus_blink_spot(self, monster: Entity) -> tuple[float, float] | None`

```python
2716|     def _succubus_blink_spot(self, monster: Entity) -> tuple[float, float] | None:
2717|         """A free walkable tile just beside the hero, or ``None``."""
2718|         player = self.player
2719|         for _ in range(24):
2720|             angle = self.rng.uniform(0.0, math.tau)
2721|             distance = self.rng.uniform(0.9, 1.8) * TILE
2722|             nx = player.x + math.cos(angle) * distance
2723|             ny = player.y + math.sin(angle) * distance
2724|             if self.level.can_stand(nx, ny, monster.radius):
2725|                 return nx, ny
2726|         return None
```


Az SPD Succubus teljes forrása:

```java
  30| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Charm;
  31| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Light;
  32| import com.shatteredpixel.shatteredpixeldungeon.effects.FloatingText;
  33| import com.shatteredpixel.shatteredpixeldungeon.effects.Speck;
  34| import com.shatteredpixel.shatteredpixeldungeon.items.Generator;
  35| import com.shatteredpixel.shatteredpixeldungeon.items.Item;
  36| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.Scroll;
  37| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfIdentify;
  38| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfTeleportation;
  39| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfUpgrade;
  40| import com.shatteredpixel.shatteredpixeldungeon.mechanics.Ballistica;
  41| import com.shatteredpixel.shatteredpixeldungeon.sprites.CharSprite;
  42| import com.shatteredpixel.shatteredpixeldungeon.sprites.SuccubusSprite;
  43| import com.watabou.noosa.audio.Sample;
  44| import com.watabou.utils.Bundle;
  45| import com.watabou.utils.PathFinder;
  46| import com.watabou.utils.Random;
  47| import com.watabou.utils.Reflection;
  48| 
  49| import java.util.ArrayList;
  50| 
  51| public class Succubus extends Mob {
  52| 
  53| 	private int blinkCooldown = 0;
  54| 	
  55| 	{
  56| 		spriteClass = SuccubusSprite.class;
  57| 		
  58| 		HP = HT = 80;
  59| 		defenseSkill = 25;
  60| 		viewDistance = Light.DISTANCE;
  61| 		
  62| 		EXP = 12;
  63| 		maxLvl = 25;
  64| 		
  65| 		loot = Generator.Category.SCROLL;
  66| 		lootChance = 0.33f;
  67| 
  68| 		properties.add(Property.DEMONIC);
  69| 	}
  70| 	
  71| 	@Override
  72| 	public int damageRoll() {
  73| 		return Random.NormalIntRange( 25, 30 );
  74| 	}
  75| 	
  76| 	@Override
  77| 	public int attackProc( Char enemy, int damage ) {
  78| 		damage = super.attackProc( enemy, damage );
  79| 		
  80| 		if (enemy.buff(Charm.class) != null ){
  81| 			int shield = (HP - HT) + (5 + damage);
  82| 			if (shield > 0){
  83| 				HP = HT;
  84| 				if (shield < 5){
  85| 					sprite.showStatusWithIcon(CharSprite.POSITIVE, Integer.toString(5-shield), FloatingText.HEALING);
  86| 				}
  87| 
  88| 				Buff.affect(this, Barrier.class).setShield(shield);
  89| 				sprite.showStatusWithIcon(CharSprite.POSITIVE, Integer.toString(shield), FloatingText.SHIELDING);
  90| 			} else {
  91| 				HP += 5 + damage;
  92| 				sprite.showStatusWithIcon(CharSprite.POSITIVE, "5", FloatingText.HEALING);
  93| 			}
  94| 			if (Dungeon.level.heroFOV[pos]) {
  95| 				Sample.INSTANCE.play( Assets.Sounds.CHARMS );
  96| 			}
  97| 		} else if (Random.Int( 3 ) == 0) {
  98| 			Charm c = Buff.affect( enemy, Charm.class, Charm.DURATION/2f );
  99| 			c.object = id();
 100| 			c.ignoreNextHit = true; //so that the -5 duration from succubus hit is ignored
 101| 			if (Dungeon.level.heroFOV[enemy.pos]) {
 102| 				enemy.sprite.centerEmitter().start(Speck.factory(Speck.HEART), 0.2f, 5);
 103| 				Sample.INSTANCE.play(Assets.Sounds.CHARMS);
 104| 			}
 105| 		}
 106| 		
 107| 		return damage;
 108| 	}
 109| 	
 110| 	@Override
 111| 	protected boolean getCloser( int target ) {
 112| 		if (fieldOfView[target] && Dungeon.level.distance( pos, target ) > 2 && blinkCooldown <= 0 && !rooted) {
 113| 			
 114| 			if (blink( target )) {
 115| 				spend(-1 / speed());
 116| 				return true;
 117| 			} else {
 118| 				return false;
 119| 			}
 120| 			
 121| 		} else {
 122| 
 123| 			blinkCooldown--;
 124| 			return super.getCloser( target );
 125| 			
 126| 		}
 127| 	}
 128| 	
 129| 	private boolean blink( int target ) {
 130| 		
 131| 		Ballistica route = new Ballistica( pos, target, Ballistica.PROJECTILE);
 132| 		int cell = route.collisionPos;
 133| 
 134| 		//can't occupy the same cell as another char, so move back one.
 135| 		if (Actor.findChar( cell ) != null && cell != this.pos)
 136| 			cell = route.path.get(route.dist-1);
 137| 
 138| 		if (Dungeon.level.avoid[ cell ] || (properties().contains(Property.LARGE) && !Dungeon.level.openSpace[cell])){
 139| 			ArrayList<Integer> candidates = new ArrayList<>();
 140| 			for (int n : PathFinder.NEIGHBOURS8) {
 141| 				cell = route.collisionPos + n;
 142| 				if (Dungeon.level.passable[cell]
 143| 						&& Actor.findChar( cell ) == null
 144| 						&& (!properties().contains(Property.LARGE) || Dungeon.level.openSpace[cell])) {
 145| 					candidates.add( cell );
 146| 				}
 147| 			}
 148| 			if (candidates.size() > 0)
 149| 				cell = Random.element(candidates);
 150| 			else {
 151| 				blinkCooldown = Random.IntRange(4, 6);
 152| 				return false;
 153| 			}
 154| 		}
 155| 		
```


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

`_place_loot(self, level: Level, rng: random.Random, zone, start_room: Room) -> None`

```python
1335|     def _place_loot(self, level: Level, rng: random.Random, zone, start_room: Room) -> None:
1336|         # The random general-loot table must not add extra potions/scrolls on
1337|         # top of the dedicated 2-7 batches below.
1338|         table = [key for key in ZONE_LOOT.get(zone.key, ZONE_LOOT["sewers"])
1339|                  if not is_potion(key) and not is_scroll(key)]
1340|         # The merchant chamber is counter space, not a treasure room: no loose
1341|         # loot, food, potion, key or strength draught may spawn inside it.
1342|         loot_rooms = [room for room in level.rooms if room is not level.shop_room]
1343|         if not loot_rooms:
1344|             loot_rooms = list(level.rooms)
1345|         # General loot is a little rarer than before (1-2 piles instead of
1346|         # 2-3); the food and antidote guarantees below keep the floor stocked.
1347|         for _ in range(rng.randint(1, 2)):
1348|             room = rng.choice(loot_rooms)
1349|             tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
1350|             ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
1351|             spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
1352|             if spot is None:
1353|                 continue
1354|             key = rng.choice(table)
1355|             level.drop_item(key, item_category(key), spot[0], spot[1])
1356|         # Guaranteed food supply: the 5-5-5 hunger clock needs a steady stream
1357|         # of meals, so every floor scatters three food items on top of the loot
1358|         # table (which also contains food) and the chests below.
1359|         for _ in range(4):
1360|             for _try in range(20):
1361|                 room = rng.choice(loot_rooms)
1362|                 tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
1363|                 ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
1364|                 spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
1365|                 if spot is not None:
1366|                     level.drop_item(rng.choice(FOOD_KEYS), "consumable",
1367|                                     spot[0], spot[1])
1368|                     break
1369|         # Strength potion: about one every five floors (5, 10, 15, 20, 25).
1370|         # It is kept out of the random potion pool below so this exact cache
1371|         # stays predictable.
1372|         if level.floor % 5 == 0:
1373|             for _try in range(20):
1374|                 room = rng.choice(loot_rooms)
1375|                 tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
1376|                 ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
1377|                 spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
1378|                 if spot is not None:
1379|                     level.drop_item("strength_potion", "consumable", spot[0], spot[1])
1380|                     break
1381| 
1382|         # 2-7 potions and 2-7 scrolls, rolled separately and weighted against
1383|         # the high end: 2 is the common floor, 7 the rare jackpot.  A wounded
1384|         # hero always has at least one healing draught in the potion batch.
1385|         potion_count = weighted_spawn_count(rng)
1386|         potions: list[str] = []
1387|         for _ in range(potion_count):
1388|             key = weighted_potion_key(rng)
1389|             if key == "strength_potion":
1390|                 # The permanent +1 STR draught belongs to the exact cache on
1391|                 # every fifth floor; a random batch must not add a second one
1392|                 # to the same floor.
1393|                 key = rng.choice(("heal_potion", "small_heal", "might",
1394|                                   "antidote"))
1395|             potions.append(key)
1396|         if potion_count:
1397|             heal_options = [key for key in ("heal_potion", "small_heal",
1398|                                             "greater_heal")]
1399|             potions[0] = rng.choice(heal_options)
1400|         for potion_key in potions:
1401|             self._scatter_consumable(level, loot_rooms, rng, potion_key)
1402| 
1403|         scroll_count = weighted_spawn_count(rng)
1404|         for _ in range(scroll_count):
1405|             scroll_key = rng.choice(SCROLL_KEYS)
1406|             self._scatter_consumable(level, loot_rooms, rng, scroll_key)
1407| 
1408|         # One class-independent weapon or armour piece per floor: any hero can
1409|         # find any gear, the class only affects how comfortably it is wielded.
1410|         # Weapons very rarely drop already upgraded (+1/+2/+3).
1411|         gear = GEAR_POOLS.get(zone.key, GEAR_POOLS["sewers"])
1412|         for _try in range(24):
1413|             room = rng.choice(loot_rooms)
1414|             tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
1415|             ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
1416|             spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 8)
1417|             if spot is not None:
1418|                 key = gear_drop(rng.choice(gear), rng, level.floor)
1419|                 level.drop_item(key, item_category(key), spot[0], spot[1])
1420|                 break
```

`roll_upgrade(rng, floor: int=1) -> int`

```python
1360| def roll_upgrade(rng, floor: int = 1) -> int:
1361|     """Roll a pre-upgrade level for a weapon drop (0 = plain)."""
1362|     depth_bonus = min(0.03, max(0, floor - 1) * 0.0012)
1363|     roll = rng.random()
1364|     if roll < UPGRADE_CHANCES[2][1] + depth_bonus * 0.4:
1365|         return 3
1366|     if roll < UPGRADE_CHANCES[2][1] + depth_bonus * 0.4 + \
1367|             UPGRADE_CHANCES[1][1] + depth_bonus:
1368|         return 2
1369|     if roll < UPGRADE_CHANCES[2][1] + depth_bonus * 0.4 + \
1370|             UPGRADE_CHANCES[1][1] + depth_bonus + UPGRADE_CHANCES[0][1]:
1371|         return 1
1372|     return 0
```

`gear_drop(key: str, rng, floor: int=1) -> str`

```python
1375| def gear_drop(key: str, rng, floor: int = 1) -> str:
1376|     """Apply the rare pre-upgrade roll and the even rarer enchantment."""
1377|     base, _existing = split_upgrade(key)
1378|     if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
1379|         return key
1380|     level = roll_upgrade(rng, floor)
1381|     rolled = maybe_enchant(upgraded_key(base, level), rng, floor)
1382|     return maybe_curse(rolled, rng, floor)
```

`maybe_enchant(key: str, rng, floor: int=1) -> str`

```python
1121| def maybe_enchant(key: str, rng, floor: int = 1) -> str:
1122|     """Rarely enchant a weapon/armour/shield: about ``1 / (level + 10)``.
1123| 
1124|     Most generated gear stays plain.  The floor number acts as the item's
1125|     level, so shallow floors are a little richer and the deep halls stingier.
1126|     """
1127|     base, _upgrade = split_upgrade(key)
1128|     if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
1129|         return key
1130|     if enchantment_of(key) is not None:
1131|         return key
1132|     floor = max(1, int(floor))
1133|     # Hard cap: a floor can never turn its whole arsenal magical, even by an
1134|     # unlucky streak.  The budget lives on the floor's RNG instance.
1135|     if getattr(rng, "_enchant_floor", None) != floor:
1136|         rng._enchant_floor = floor
1137|         rng._enchant_count = 0
1138|     if getattr(rng, "_enchant_count", 0) >= 2:
1139|         return key
1140|     chance = 1.0 / (floor + 10)
1141|     if rng.random() >= chance:
1142|         return key
1143|     rng._enchant_count = getattr(rng, "_enchant_count", 0) + 1
1144|     return with_enchantment(key, rng.choice(ENCHANT_KEYS))
```

`maybe_curse(key: str, rng, floor: int=1) -> str`

```python
1094| def maybe_curse(key: str, rng, floor: int = 1) -> str:
1095|     """Rarely mark generated gear as cursed with a 1-3 point penalty.
1096| 
1097|     At most one piece per floor is cursed (the same per-floor bookkeeping the
1098|     enchantment roll uses), so a bad streak cannot fill the whole floor with
1099|     cursed loot.  The curse level is weighted against the harshest rolls:
1100|     -1 is the common curse, -3 is rare.
1101|     """
1102|     base, _upgrade = split_upgrade(key)
1103|     if base not in WEAPONS and base not in ARMORS and base not in SHIELDS:
1104|         return key
1105|     if is_cursed(key):
1106|         return key
1107|     floor = max(1, int(floor))
1108|     if getattr(rng, "_curse_floor", None) != floor:
1109|         rng._curse_floor = floor
1110|         rng._curse_count = 0
1111|     if getattr(rng, "_curse_count", 0) >= 1:
1112|         return key
1113|     if rng.random() >= CURSE_CHANCE:
1114|         return key
1115|     rng._curse_count = 1
1116|     roll = rng.random()
1117|     level = 1 if roll < 0.60 else (2 if roll < 0.88 else 3)
1118|     return with_curse(key, level)
```

`upgraded_key(key: str, level: int) -> str`

```python
1324| def upgraded_key(key: str, level: int) -> str:
1325|     _base_key, enchant_key = split_enchant(key)
1326|     base, _existing = split_upgrade(key)
1327|     curse = curse_level(key)
1328|     level = max(0, min(MAX_UPGRADE, int(level)))
1329|     result = f"{base}+{level}" if level else base
1330|     result = with_enchantment(result, enchant_key) if enchant_key else result
1331|     return with_curse(result, curse) if curse else result
```

`split_upgrade(key: str) -> tuple[str, int]`

```python
1306| def split_upgrade(key: str) -> tuple[str, int]:
1307|     """``"sword+2"`` -> ``("sword", 2)``; plain keys map to level 0.
1308| 
1309|     Older save files wrote prefixed upgrades with a dash (``dagger-1``), so a
1310|     trailing ``-N`` is accepted as an alias and normalised to the modern form.
1311|     An enchantment suffix (``word+2~blazing``) is stripped first; use
1312|     :func:`enchantment_of` to read it.
1313|     """
1314|     text, _enchant = split_enchant(key)
1315|     for marker in ("+", "-"):
1316|         if marker not in text:
1317|             continue
1318|         base, _, tail = text.rpartition(marker)
1319|         if base and tail.isdigit():
1320|             return base, max(0, min(MAX_UPGRADE, int(tail)))
1321|     return text, 0
```


Az SPD szintgenerálás tárgyrésze (`RegularLevel.java`):

`void createItems()`

```java
 377| 	protected void createItems() {
 378| 		
 379| 		// drops 3/4/5 items 60%/30%/10% of the time
 380| 		int nItems = 3 + Random.chances(new float[]{6, 3, 1});
 381| 
 382| 		if (feeling == Feeling.LARGE){
 383| 			nItems += 2;
 384| 		}
 385| 		
 386| 		for (int i=0; i < nItems; i++) {
 387| 
 388| 			Item toDrop = Generator.random();
 389| 			if (toDrop == null) continue;
 390| 
 391| 			int cell = randomDropCell();
 392| 			if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 393| 				map[cell] = Terrain.GRASS;
 394| 				losBlocking[cell] = false;
 395| 			}
 396| 
 397| 			Heap.Type type = null;
 398| 			switch (Random.Int( 20 )) {
 399| 			case 0:
 400| 				type = Heap.Type.SKELETON;
 401| 				break;
 402| 			case 1:
 403| 			case 2:
 404| 			case 3:
 405| 			case 4:
 406| 				//base mimic chance is 1/20, regular chest is 4/20
 407| 				// so each +1x mimic spawn rate converts to a 25% chance here
 408| 				if (Random.Float() < (MimicTooth.mimicChanceMultiplier() - 1f)/4f  && findMob(cell) == null){
 409| 					mobs.add(Mimic.spawnAt(cell, toDrop));
 410| 					continue;
 411| 				}
 412| 
 413| 				type = Heap.Type.CHEST;
 414| 				break;
 415| 			case 5:
 416| 				if (Dungeon.depth > 1 && findMob(cell) == null){
 417| 					mobs.add(Mimic.spawnAt(cell, toDrop));
 418| 					continue;
 419| 				}
 420| 				type = Heap.Type.CHEST;
 421| 				break;
 422| 			default:
 423| 				type = Heap.Type.HEAP;
 424| 				break;
 425| 			}
 426| 
 427| 			if ((toDrop instanceof Artifact && Random.Int(2) == 0) ||
 428| 					(toDrop.isUpgradable() && Random.Int(4 - toDrop.level()) == 0)){
 429| 
 430| 				float mimicChance = 1/10f * MimicTooth.mimicChanceMultiplier();
 431| 				if (Dungeon.depth > 1 && Random.Float() < mimicChance && findMob(cell) == null){
 432| 					mobs.add(Mimic.spawnAt(cell, GoldenMimic.class, toDrop));
 433| 				} else {
 434| 					Heap dropped = drop(toDrop, cell);
 435| 					if (heaps.get(cell) == dropped) {
 436| 						dropped.type = Heap.Type.LOCKED_CHEST;
 437| 						addItemToSpawn(new GoldenKey(Dungeon.depth));
 438| 					}
 439| 				}
 440| 			} else {
 441| 				Heap dropped = drop( toDrop, cell );
 442| 				dropped.type = type;
 443| 				if (type == Heap.Type.SKELETON){
 444| 					dropped.setHauntedIfCursed();
 445| 				}
 446| 			}
 447| 			
 448| 		}
 449| 
 450| 		for (Item item : itemsToSpawn) {
 451| 			int cell = randomDropCell();
 452| 			if (item instanceof TrinketCatalyst){
 453| 				drop( item, cell ).type = Heap.Type.LOCKED_CHEST;
 454| 				int keyCell = randomDropCell();
 455| 				drop( new GoldenKey(Dungeon.depth), keyCell ).type = Heap.Type.HEAP;
 456| 				if (map[keyCell] == Terrain.HIGH_GRASS || map[keyCell] == Terrain.FURROWED_GRASS) {
 457| 					map[keyCell] = Terrain.GRASS;
 458| 					losBlocking[keyCell] = false;
 459| 				}
 460| 			} else {
 461| 				drop( item, cell ).type = Heap.Type.HEAP;
 462| 			}
 463| 			if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 464| 				map[cell] = Terrain.GRASS;
 465| 				losBlocking[cell] = false;
 466| 			}
 467| 		}
 468| 
 469| 		//use separate generator(s) for this to prevent held items, meta progress, and talents from affecting levelgen
 470| 		//we can use a random long for these as they will be the same longs every time
 471| 
 472| 		Random.pushGenerator( Random.Long() );
 473| 			if (Dungeon.isChallenged(Challenges.DARKNESS)){
 474| 				int cell = randomDropCell();
 475| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 476| 					map[cell] = Terrain.GRASS;
 477| 					losBlocking[cell] = false;
 478| 				}
 479| 				drop( new Torch(), cell );
 480| 				//add a second torch to help with the larger floor
 481| 				if (feeling == Feeling.LARGE){
 482| 					cell = randomDropCell();
 483| 					if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 484| 						map[cell] = Terrain.GRASS;
 485| 						losBlocking[cell] = false;
 486| 					}
 487| 					drop( new Torch(), cell );
 488| 				}
 489| 			}
 490| 		Random.popGenerator();
 491| 
 492| 		Random.pushGenerator( Random.Long() );
 493| 			ArrayList<Item> bonesItems = Bones.get();
 494| 			if (bonesItems != null) {
 495| 				int cell = randomDropCell();
 496| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 497| 					map[cell] = Terrain.GRASS;
 498| 					losBlocking[cell] = false;
 499| 				}
 500| 				for (Item i : bonesItems) {
 501| 					drop(i, cell).setHauntedIfCursed().type = Heap.Type.REMAINS;
 502| 				}
 503| 			}
 504| 		Random.popGenerator();
 505| 
 506| 		Random.pushGenerator( Random.Long() );
 507| 			DriedRose rose = Dungeon.hero.belongings.getItem( DriedRose.class );
 508| 			if (rose != null && rose.isIdentified() && !rose.cursed && Ghost.Quest.completed()){
 509| 				//aim to drop 1 petal every 2 floors
 510| 				int petalsNeeded = (int) Math.ceil((float)((Dungeon.depth / 2) - rose.droppedPetals) / 3);
 511| 
 512| 				for (int i=1; i <= petalsNeeded; i++) {
 513| 					//the player may miss a single petal and still max their rose.
 514| 					if (rose.droppedPetals < 11) {
 515| 						Item item = new DriedRose.Petal();
 516| 						int cell = randomDropCell();
 517| 						drop( item, cell ).type = Heap.Type.HEAP;
 518| 						if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 519| 							map[cell] = Terrain.GRASS;
 520| 							losBlocking[cell] = false;
 521| 						}
 522| 						rose.droppedPetals++;
 523| 					}
 524| 				}
 525| 			}
 526| 		Random.popGenerator();
 527| 
 528| 		//cached rations try to drop in a special room on floors 2/4/7, to a max of 2/3
 529| 		//we increment dropped by 2 for compatibility with old saves, when the talent dropped 4/6 items
 530| 		Random.pushGenerator( Random.Long() );
 531| 			if (Dungeon.hero.hasTalent(Talent.CACHED_RATIONS)){
 532| 				Talent.CachedRationsDropped dropped = Buff.affect(Dungeon.hero, Talent.CachedRationsDropped.class);
 533| 				int targetFloor = (int)(2 + dropped.count());
 534| 				if (dropped.count() > 4) targetFloor++;
 535| 				if (Dungeon.depth >= targetFloor && dropped.count() < 2 + 2*Dungeon.hero.pointsInTalent(Talent.CACHED_RATIONS)){
 536| 					int cell;
 537| 					int tries = 100;
 538| 					boolean valid;
 539| 					do {
 540| 						cell = randomDropCell(SpecialRoom.class);
 541| 						valid = cell != -1 && !(room(cell) instanceof SecretRoom)
 542| 								&& !(room(cell) instanceof ShopRoom)
 543| 								&& map[cell] != Terrain.EMPTY_SP
 544| 								&& map[cell] != Terrain.WATER
 545| 								&& map[cell] != Terrain.PEDESTAL;
 546| 					} while (tries-- > 0 && !valid);
 547| 					if (valid) {
 548| 						if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 549| 							map[cell] = Terrain.GRASS;
 550| 							losBlocking[cell] = false;
 551| 						}
 552| 						drop(new SupplyRation(), cell).type = Heap.Type.CHEST;
 553| 						dropped.countUp(2);
 554| 					}
 555| 				}
 556| 			}
 557| 		Random.popGenerator();
 558| 
 559| 		//guide pages
 560| 		Random.pushGenerator( Random.Long() );
 561| 			Collection<String> allPages = Document.ADVENTURERS_GUIDE.pageNames();
 562| 			ArrayList<String> missingPages = new ArrayList<>();
 563| 			for ( String page : allPages){
 564| 				if (!Document.ADVENTURERS_GUIDE.isPageFound(page)){
 565| 					missingPages.add(page);
 566| 				}
 567| 			}
 568| 
 569| 			//a total of 6 pages drop randomly, the rest are specially dropped or are given at the start
 570| 			missingPages.remove(Document.GUIDE_SEARCHING);
 571| 
 572| 			//chance to find a page is 0/25/50/75/100% for floors 1/2/3/4/5+
 573| 			float dropChance = 0.25f*(Dungeon.depth-1);
 574| 			if (!missingPages.isEmpty() && Random.Float() < dropChance){
 575| 				GuidePage p = new GuidePage();
 576| 				p.page(missingPages.get(0));
 577| 				int cell = randomDropCell();
 578| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 579| 					map[cell] = Terrain.GRASS;
 580| 					losBlocking[cell] = false;
 581| 				}
 582| 				drop( p, cell );
 583| 			}
 584| 		Random.popGenerator();
 585| 
 586| 		//lore pages
 587| 		//TODO a fair bit going on here, I might want to refactor/externalize this in the future
 588| 		Random.pushGenerator( Random.Long() );
 589| 			if (Document.ADVENTURERS_GUIDE.allPagesFound()){
 590| 
 591| 				int region = 1+(Dungeon.depth-1)/5;
 592| 
 593| 				Document regionDoc;
 594| 				switch( region ){
 595| 					default: regionDoc = null; break;
 596| 					case 1: regionDoc = Document.SEWERS_GUARD; break;
 597| 					case 2: regionDoc = Document.PRISON_WARDEN; break;
 598| 					case 3: regionDoc = Document.CAVES_EXPLORER; break;
 599| 					case 4: regionDoc = Document.CITY_WARLOCK; break;
 600| 					case 5: regionDoc = Document.HALLS_KING; break;
 601| 				}
 602| 
 603| 				if (regionDoc != null && !regionDoc.allPagesFound()) {
 604| 
 605| 					Dungeon.LimitedDrops limit = limitedDocs.get(regionDoc);
 606| 
 607| 					if (limit == null || !limit.dropped()) {
 608| 
 609| 						float totalPages = 0;
 610| 						float pagesFound = 0;
 611| 						String pageToDrop = null;
 612| 						for (String page : regionDoc.pageNames()) {
 613| 							totalPages++;
 614| 							if (!regionDoc.isPageFound(page)) {
 615| 								if (pageToDrop == null) {
 616| 									pageToDrop = page;
 617| 								}
 618| 							} else {
 619| 								pagesFound++;
 620| 							}
 621| 						}
 622| 						float percentComplete = pagesFound / totalPages;
 623| 
 624| 						// initial value is the first floor in a region
 625| 						int targetFloor = 5*(region-1) + 1;
 626| 						targetFloor += Math.round(3*percentComplete);
 627| 
 628| 						//TODO maybe drop last page in boss floor with custom logic?
 629| 						if (Dungeon.depth >= targetFloor){
 630| 							DocumentPage page = RegionLorePage.pageForDoc(regionDoc);
 631| 							page.page(pageToDrop);
 632| 							int cell = randomDropCell();
 633| 							if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 634| 								map[cell] = Terrain.GRASS;
 635| 								losBlocking[cell] = false;
 636| 							}
 637| 							drop(page, cell);
 638| 							if (limit != null) limit.drop();
 639| 						}
 640| 
 641| 					}
 642| 
 643| 				}
 644| 
 645| 			}
 646| 		Random.popGenerator();
 647| 
 648| 		//ebony mimics >:)
 649| 		Random.pushGenerator(Random.Long());
 650| 			if (Random.Float() < MimicTooth.ebonyMimicChance()){
 651| 				ArrayList<Integer> candidateCells = new ArrayList<>();
 652| 				if (Random.Int(2) == 0){
 653| 					for (Heap h : heaps.valueList()){
 654| 						if (h.type == Heap.Type.HEAP
 655| 								&& !(room(h.pos) instanceof SpecialRoom)
 656| 								&& findMob(h.pos) == null){
 657| 							candidateCells.add(h.pos);
 658| 						}
 659| 					}
 660| 				}
 661| 
 662| 				if (candidateCells.isEmpty()) {
 663| 					if (Random.Int(5) == 0 && findMob(exit()) == null) {
 664| 						candidateCells.add(exit());
 665| 					} else {
 666| 						for (int i = 0; i < length(); i++) {
 667| 							if (map[i] == Terrain.DOOR && findMob(i) == null) {
 668| 								candidateCells.add(i);
 669| 							}
 670| 						}
 671| 					}
 672| 				}
 673| 
 674| 				int pos = Random.element(candidateCells);
 675| 				mobs.add(Mimic.spawnAt(pos, EbonyMimic.class, false));
 676| 			}
 677| 		Random.popGenerator();
 678| 
 679| 		//extra spyglass loot
 680| 		Random.pushGenerator(Random.Long());
 681| 			int items = (int)(Random.Float() + CrackedSpyglass.extraLootChance());
 682| 			for (int i = 0; i < items; i++){
 683| 				int cell = randomDropCell();
 684| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 685| 					map[cell] = Terrain.GRASS;
 686| 					losBlocking[cell] = false;
 687| 				}
 688| 				drop( Generator.randomUsingDefaults(), cell).hidden = true;
 689| 			}
 690| 		Random.popGenerator();
 691| 
 692| 	}
```

`ArrayList<Room> initRooms()`

```java
 124| 	protected ArrayList<Room> initRooms() {
 125| 		ArrayList<Room> initRooms = new ArrayList<>();
 126| 		initRooms.add ( roomEntrance = EntranceRoom.createEntrance());
 127| 		initRooms.add( roomExit = ExitRoom.createExit());
 128| 
 129| 		//force max standard rooms and multiple by 1.5x for large levels
 130| 		int standards = standardRooms(feeling == Feeling.LARGE);
 131| 		if (feeling == Feeling.LARGE){
 132| 			standards = (int)Math.ceil(standards * 1.5f);
 133| 		}
 134| 		for (int i = 0; i < standards; i++) {
 135| 			StandardRoom s;
 136| 			do {
 137| 				s = StandardRoom.createRoom();
 138| 			} while (!s.setSizeCat( standards-i ));
 139| 			i += s.sizeFactor()-1;
 140| 			initRooms.add(s);
 141| 		}
 142| 		
 143| 		if (Dungeon.shopOnLevel())
 144| 			initRooms.add(new ShopRoom());
 145| 
 146| 		//force max special rooms and add one more for large levels
 147| 		int specials = specialRooms(feeling == Feeling.LARGE);
 148| 		if (feeling == Feeling.LARGE){
 149| 			specials++;
 150| 		}
 151| 		SpecialRoom.initForFloor();
 152| 		for (int i = 0; i < specials; i++) {
 153| 			SpecialRoom s = SpecialRoom.createRoom();
 154| 			if (s instanceof PitRoom) specials++;
 155| 			initRooms.add(s);
 156| 		}
 157| 		
 158| 		int secrets = SecretRoom.secretsForFloor(Dungeon.depth);
 159| 		//one additional secret for secret levels
 160| 		if (feeling == Feeling.SECRETS) secrets++;
 161| 		for (int i = 0; i < secrets; i++) {
 162| 			initRooms.add(SecretRoom.createRoom());
 163| 		}
 164| 		
 165| 		return initRooms;
 166| 	}
```

```java
  529| 	public static boolean posNeeded() {
  545| 	public static boolean souNeeded() {
  556| 	public static boolean asNeeded() {
  566| 	public static boolean enchStoneNeeded(){
  579| 	public static boolean intStoneNeeded(){
  584| 	public static boolean trinketCataNeeded(){
  589| 	public static boolean labRoomNeeded(){
```


Az SPD kategória-paklik (`items/Generator.java`, részletek):

```java
  258| 		// defaultProbs. If defaultProbs is null then a deck system isn't used.
  261| 		public float[] defaultProbs = null;
  265| 		public float[] defaultProbs2 = null;
  268| 		public float[] defaultProbsTotal = null;
  278| 		public float firstProb;
  279| 		public float secondProb;
  282| 		private Category( float firstProb, float secondProb, Class<? extends Item> superClass ) {
  283| 			this.firstProb = firstProb;
  284| 			this.secondProb = secondProb;
  342| 			POTION.defaultProbs  = new float[]{ 0, 3, 2, 1, 2, 1, 1, 1, 1, 1, 1, 1 };
  343| 			POTION.defaultProbs2 = new float[]{ 0, 3, 2, 2, 1, 2, 1, 1, 1, 1, 1, 0 };
  344| 			POTION.probs = POTION.defaultProbs.clone();
  359| 			SEED.defaultProbs = new float[]{ 0, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1 };
  360| 			SEED.probs = SEED.defaultProbs.clone();
  376| 			SCROLL.defaultProbs  = new float[]{ 0, 3, 2, 1, 2, 1, 1, 1, 1, 1, 1, 1 };
  377| 			SCROLL.defaultProbs2 = new float[]{ 0, 3, 2, 2, 1, 2, 1, 1, 1, 1, 1, 0 };
  378| 			SCROLL.probs = SCROLL.defaultProbs.clone();
  394| 			STONE.defaultProbs = new float[]{ 0, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 0 };
  395| 			STONE.probs = STONE.defaultProbs.clone();
  411| 			WAND.defaultProbs = new float[]{ 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 };
  412| 			WAND.probs = WAND.defaultProbs.clone();
  426| 			WEP_T1.defaultProbs = new float[]{ 2, 0, 2, 2, 2, 2 };
  427| 			WEP_T1.probs = WEP_T1.defaultProbs.clone();
  438| 			WEP_T2.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 0 };
  439| 			WEP_T2.probs = WEP_T2.defaultProbs.clone();
  449| 			WEP_T3.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2 };
  450| 			WEP_T3.probs = WEP_T1.defaultProbs.clone();
  461| 			WEP_T4.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 2 };
  462| 			WEP_T4.probs = WEP_T4.defaultProbs.clone();
  473| 			WEP_T5.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 2 };
  474| 			WEP_T5.probs = WEP_T5.defaultProbs.clone();
  502| 			MIS_T1.defaultProbs = new float[]{ 3, 3, 3, 0 };
  503| 			MIS_T1.probs = MIS_T1.defaultProbs.clone();
  510| 			MIS_T2.defaultProbs = new float[]{ 3, 3, 3 };
  511| 			MIS_T2.probs = MIS_T2.defaultProbs.clone();
  518| 			MIS_T3.defaultProbs = new float[]{ 3, 3, 3 };
  519| 			MIS_T3.probs = MIS_T3.defaultProbs.clone();
  526| 			MIS_T4.defaultProbs = new float[]{ 3, 3, 3 };
  527| 			MIS_T4.probs = MIS_T4.defaultProbs.clone();
  534| 			MIS_T5.defaultProbs = new float[]{ 3, 3, 3 };
  535| 			MIS_T5.probs = MIS_T5.defaultProbs.clone();
  541| 			FOOD.defaultProbs = new float[]{ 4, 1, 0 };
  542| 			FOOD.probs = FOOD.defaultProbs.clone();
  557| 			RING.defaultProbs = new float[]{ 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 };
  558| 			RING.probs = RING.defaultProbs.clone();
  575| 			ARTIFACT.defaultProbs = new float[]{ 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1 };
  576| 			ARTIFACT.probs = ARTIFACT.defaultProbs.clone();
  599| 			TRINKET.defaultProbs = new float[]{ 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 };
  600| 			TRINKET.probs = TRINKET.defaultProbs.clone();
  603| 				if (cat.defaultProbs2 != null){
  604| 					cat.defaultProbsTotal = new float[cat.defaultProbs.length];
  605| 					for (int i = 0; i < cat.defaultProbs.length; i++){
  606| 						cat.defaultProbsTotal[i] = cat.defaultProbs[i] + cat.defaultProbs2[i];
  613| 	private static final float[][] floorSetTierProbs = new float[][] {
  629| 			cat.using2ndProbs =  cat.defaultProbs2 != null && Random.Int(2) == 0;
  631| 			if (cat.defaultProbs != null) {
  640| 			categoryProbs.put( cat, usingFirstDeck ? cat.firstProb : cat.secondProb );
  641| 			defaultCatProbs.put( cat, cat.firstProb + cat.secondProb );
  646| 		if (cat.defaultProbs != null) {
  647| 			if (cat.defaultProbs2 != null){
  649| 				cat.probs = cat.using2ndProbs ? cat.defaultProbs2.clone() : cat.defaultProbs.clone();
  651| 				cat.probs = cat.defaultProbs.clone();
  665| 				if (cat.defaultProbs == null) continue;
  711| 				if (cat.defaultProbs != null && cat.seed != null){
  721| 				if (cat.defaultProbs != null) cat.probs[i]--;
  724| 				if (cat.defaultProbs != null && cat.seed != null){
  750| 		} else if (cat.defaultProbs == null || cat == Category.ARTIFACT) {
  752| 		} else if (cat.defaultProbsTotal != null){
  753| 			return ((Item) Reflection.newInstance(cat.classes[Random.chances(cat.defaultProbsTotal)])).random();
  755| 			Class<?> itemCls = cat.classes[Random.chances(cat.defaultProbs)];
  781| 		floorSet = (int)GameMath.gate(0, floorSet, floorSetTierProbs.length-1);
  783| 		Armor a = (Armor)Reflection.newInstance(Category.ARMOR.classes[Random.chances(floorSetTierProbs[floorSet])]);
  810| 		floorSet = (int)GameMath.gate(0, floorSet, floorSetTierProbs.length-1);
  814| 			w = (MeleeWeapon) randomUsingDefaults(wepTiers[Random.chances(floorSetTierProbs[floorSet])]);
  816| 			w = (MeleeWeapon) random(wepTiers[Random.chances(floorSetTierProbs[floorSet])]);
  843| 		floorSet = (int)GameMath.gate(0, floorSet, floorSetTierProbs.length-1);
  847| 			w = (MissileWeapon)randomUsingDefaults(misTiers[Random.chances(floorSetTierProbs[floorSet])]);
  849| 			w = (MissileWeapon)random(misTiers[Random.chances(floorSetTierProbs[floorSet])]);
  859| 		if (cat.defaultProbs != null && cat.seed != null){
  866| 		if (cat.defaultProbs != null && cat.seed != null){
  894| 	private static final String CATEGORY_PROBS = "_probs";
  895| 	private static final String CATEGORY_USING_PROBS2 = "_using_probs2";
  896| 	private static final String CATEGORY_SEED = "_seed";
  897| 	private static final String CATEGORY_DROPPED = "_dropped";
  910| 			if (cat.defaultProbs == null) continue;
  912| 			bundle.put(cat.name().toLowerCase() + CATEGORY_PROBS, cat.probs);
  914| 			if (cat.defaultProbs2 != null){
  915| 				bundle.put(cat.name().toLowerCase() + CATEGORY_USING_PROBS2, cat.using2ndProbs);
  919| 				bundle.put(cat.name().toLowerCase() + CATEGORY_SEED, cat.seed);
  920| 				bundle.put(cat.name().toLowerCase() + CATEGORY_DROPPED, cat.dropped);
  940| 			if (bundle.contains(cat.name().toLowerCase() + CATEGORY_PROBS)){
  941| 				float[] probs = bundle.getFloatArray(cat.name().toLowerCase() + CATEGORY_PROBS);
  942| 				if (cat.defaultProbs != null && probs.length == cat.defaultProbs.length){
  945| 				if (bundle.contains(cat.name().toLowerCase() + CATEGORY_USING_PROBS2)){
  946| 					cat.using2ndProbs = bundle.getBoolean(cat.name().toLowerCase() + CATEGORY_USING_PROBS2);
  950| 				if (bundle.contains(cat.name().toLowerCase() + CATEGORY_SEED)){
  951| 					cat.seed = bundle.getLong(cat.name().toLowerCase() + CATEGORY_SEED);
  952| 					cat.dropped = bundle.getInt(cat.name().toLowerCase() + CATEGORY_DROPPED);
  956| 				if (cat == Category.ARTIFACT && probs.length != cat.defaultProbs.length){
  962| 						if (j == tomeIDX && probs.length == cat.defaultProbs.length-2){
```


### 3.2. Ládák, csontkupacok, Mimic


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Terem állapota | 45% üres (`rng.random() < 0.45`); ezután `roll`: <0,45 láda; 0,45–0,90 kupac; 0,90–0,96 láda **és** kupac; 0,96–1,00 semmi | `Heap.Type` a `createItems` szerint; ládák a terepen / szobákban |
| Láda tartalma | 1–3 tárgy a zónatáblából (`gear_drop`), 80% étel, 8% `upgrade_scroll`; arany `randint(4,18) * max(1, floor//3)` | `Heap.Type.CHEST` / `LOCKED_CHEST` / `CRYSTAL_CHEST` / `TOMB` / `SKELETON` / `REMAINS`; a `Heap.open(Hero)` adja a tartalmat |
| Mimic | a láda generálásakor `rng.random() < 0.01` (1%), a héj előre pirosas-barna | `MimicTooth.mimicChanceMultiplier()` szorzóval; alap Mimic esély 1/20 a chest-ágban; arany Mimic `Random.Int(10)==0` × szorzó; artifact `Random.Int(2)==0` vagy upgradable `Random.Int(4-level)==0` |
| Csontkupac | arany `randint(0, 9)`; megnyitáskor 18% (`roll < 0.18`) `wraith` spawn a közelben | `Heap.Type.SKELETON` / `REMAINS`; `Bones` a szinten |

A saját láda/kupac generálás (`game/core/dungeon_generator.py` és `game/game.py`):

`_place_props(self, rng: random.Random, level: Level, zone, start_room: Room, stairs_room: Room) -> None`

```python
1442|     def _place_props(self, rng: random.Random, level: Level, zone,
1443|                      start_room: Room, stairs_room: Room) -> None:
1444|         """Place openable chests and bone piles in the explored rooms."""
1445|         table = ZONE_LOOT.get(zone.key, ZONE_LOOT["sewers"])
1446|         rooms = [room for room in level.rooms
1447|                  if room is not start_room and room is not stairs_room
1448|                  and room is not level.shop_room]
1449|         if not rooms:
1450|             rooms = [room for room in level.rooms if room is not start_room
1451|                      and room is not level.shop_room]
1452|         for room in rooms:
1453|             # A chest or a bone pile is an uncommon find: 45% of the rooms
1454|             # stay empty, the rest roll a chest, a heap, or rarely both.
1455|             if rng.random() < 0.45:
1456|                 continue
1457|             roll = rng.random()
1458|             want_chest = roll < 0.45 or 0.90 <= roll < 0.96
1459|             want_pile = 0.45 <= roll < 0.96
1460|             if want_chest:
1461|                 spot = self._prop_spot(level, room, rng, 12)
1462|                 if spot is not None:
1463|                     px, py = spot
1464|                     loot = [gear_drop(rng.choice(table), rng, level.floor)
1465|                             for _ in range(rng.randint(1, 3))]
1466|                     # Chests are the most reliable meal: nearly every one holds
1467|                     # food, so opening a chest keeps the hunger cycle going.
1468|                     if rng.random() < 0.8:
1469|                         loot.append(rng.choice(FOOD_KEYS))
1470|                     if rng.random() < 0.08:
1471|                         loot.append("upgrade_scroll")
1472|                     # The Ankh is never found as loot: the only way to own
1473|                     # one is to buy it from the merchant (floors 6/11/16/21).
1474|                     level.chests.append(Chest(x=px, y=py, loot=loot,
1475|                                               gold=rng.randint(4, 18) * max(1, level.floor // 3),
1476|                                               # 1% of chests are mimics; the flag is
1477|                                               # set now so the faint reddish-brown
1478|                                               # shell is visible before opening.
1479|                                               mimic=rng.random() < 0.01,
1480|                                               generated=True))
1481|             if want_pile:
1482|                 spot = self._prop_spot(level, room, rng, 10)
1483|                 if spot is not None:
1484|                     level.bone_piles.append(BonePile(x=spot[0], y=spot[1],
1485|                                                      gold=rng.randint(0, 9)))
```

`_prop_spot(self, level: Level, room: Room, rng: random.Random, snap: int) -> tuple[float, float] | None`

```python
1487|     def _prop_spot(self, level: Level, room: Room, rng: random.Random,
1488|                    snap: int) -> tuple[float, float] | None:
1489|         """A free tile for a chest or a heap.
1490| 
1491|         Stairs, torches, other props and the trap clusters are all avoided,
1492|         so a chest never lands on top of a mechanism or a bone heap.
1493|         """
1494|         for _try in range(24):
1495|             tx = rng.randint(room.x + 1, room.x + max(1, room.w - 2))
1496|             ty = rng.randint(room.y + 1, room.y + max(1, room.h - 2))
1497|             spot = level.snap_to_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, snap)
1498|             if spot is None or self._near_stairs(level, *spot):
1499|                 continue
1500|             if (int(spot[0] // TILE), int(spot[1] // TILE)) in level.torch_tiles:
1501|                 continue
1502|             px, py = spot
1503|             if any(abs(o.x - px) < TILE * 1.2 and abs(o.y - py) < TILE * 1.2
1504|                    for o in level.chests + level.bone_piles):
1505|                 continue
1506|             if any(abs(t.x - px) < TILE * 1.5 and abs(t.y - py) < TILE * 1.5
1507|                    for t in level.traps):
1508|                 continue
1509|             return spot
1510|         return None
```

```python
1340|         self.log.add("A láda fogai közé csattannak - MIMIC! A zsákmány a gyomrában "
1341|                      "van: öld meg, és jobbat kapsz a láda tartalmánál.", "boss")
1342|         self.notify("MIMIC! Öld meg - jobb zsákmány és fejlesztési tekercs jár érte.")
1343|         self.engine.add_floating(chest.x, chest.y - 26, "MIMIC!", (214, 96, 74))
1344| 
1345|     def _disturb_bones(self, pile) -> None:
1346|         if pile.disturbed:
1347|             return
1348|         pile.disturbed = True
1349|         if getattr(pile, "special_key", None):
1350|             self._give_item(pile.special_key)
1351|         if pile.gold:
1352|             self.player.gold += pile.gold
1353|         roll = self.engine.rng.random()
1354|         if roll < 0.18:
1355|             wraith = self.engine.spawn_near("wraith", pile.x, pile.y, 1.6)
1356|             self.log.add("A kupacból szellem támad! Harcolj vagy menekülj!", "boss")
1357|             self.engine.add_floating(pile.x, pile.y - 20, "SZELLEM!", (200, 180, 240))
1358|             if wraith is not None:
1359|                 wraith.aggro_range = 12.0
1360|         else:
1361|             self.log.add(f"A kupac átkutatva: {pile.gold} arany, por és régi emlékek.", "loot")
1362|             self.engine.add_floating(pile.x, pile.y - 20, "ÁTKUTATVA", (210, 200, 170))
1363| 
1364|     def _open_backpack(self, backpack) -> None:
1365|         """Collect the Ankh's green rucksack: every lost item comes back."""
```


### 3.3. Fejlesztés és átok értékei


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Maximum | `MAX_UPGRADE = 20` | nincs `+20` plafon; `Item.upgrade()` egyszerűen `level++` |
| Előfejlesztés esélye | `roll_upgrade`: `+1` 10%, `+2` 3%, `+3` 1%; `depth_bonus = min(0.03, (floor-1)*0.0012)` hozzáadódik (a `+2`-re 1×, a `+3`-ra 0,4×) | a fejlesztés nem véletlen drop-érték, hanem `ScrollOfUpgrade` / `StoneOfEnchantment` használat |
| Átok | `CURSE_CHANCE = 0.07` (7%) fejlesztéskor/dropkor; erősség `-1..-3` (`MAX_CURSE = 3`) | `cursed` logikai érték; `Weapon.random()` / `Armor.random()`: `Random.Int(4)==0` majd `Random.Int(5)==0` ág ad `cursed = true`-t |
| Enchant | `maybe_enchant` esély a ritkasági táblából | `Weapon.random()`: `Random.Int(3)==0` → `enchant(null)`; `Armor.random()`: `Random.Int(3)==0` → `inscribe(null)` |

```python
   1| """Weapons, armor, shields and consumables.
   2| 
   3| All numbers are data, not code, so balancing never touches the combat engine.
   4| 
   5| Item keys may carry an upgrade suffix (``"sword+2"``).  A pre-upgraded piece of
   6| loot is stored exactly like that, so the green ``+N`` tag survives on the
   7| ground, in chests, in the save file and in the inventory tooltip.
   8| """
   9| 
  10| from __future__ import annotations
  11| 
  12| from dataclasses import dataclass
  13| 
  14| from game.core.dice_and_rules import Dice
  15| 
  16| 
  17| @dataclass(frozen=True)
  18| class Weapon:
  19|     key: str
  20|     name: str
  21|     dice: Dice
  22|     windup: float
  23|     cooldown: float
  24|     reach: float                 # tiles
  25|     ranged: bool = False
  26|     projectile_speed: float = 0.0
  27|     hit_bonus: int = 0
  28|     damage_type: str = "physical"
  29|     color: tuple[int, int, int] = (220, 210, 180)
  30|     description: str = ""
  31|     # Status applied by a successful hit (poisoned blades etc.).
  32|     status_key: str | None = None
  33|     # Minimum STR to wield it comfortably.  Below it the weapon is still
  34|     # usable, but every missing point costs a heavy attack penalty (see
  35|     # ``Player.weapon_strength_penalty``).
  36|     str_req: int = 0
  37|     # Loot tier: 1 = sewers, 4 = demon halls.  The zone tables use it to keep
  38|     # a greataxe out of the first floor and a worn shortsword out of hell.
  39|     tier: int = 1
  40|     # How many landed hits a hurled weapon survives before it breaks.  0 means
  41|     # the weapon is not consumed by throwing (bows, blades, wands).
  42|     durability: int = 0
  43| 
  44| 
  45| @dataclass(frozen=True)
  46| class Armor:
  47|     key: str
  48|     name: str
  49|     slot: str                    # "armor" | "shield" | "helm"
  50|     ac_mod: int                  # negative is better (descending AC)
  51|     description: str = ""
  52|     color: tuple[int, int, int] = (130, 130, 140)
  53|     # Heavy armour needs strength: below it the missing points worsen AC.
  54|     str_req: int = 0
  55|     # Loot tier / price class (1 = cloth, 5 = epic plate).
  56|     tier: int = 1
  57| 
  58| 
  59| @dataclass(frozen=True)
  60| class Consumable:
```


### 3.4. Fix és garantált dropok


| Tárgy | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Tengu-maszk | Tengu (10. szint) halálakor fix drop | `Tengu.die()`: `Dungeon.level.drop(new TengusMask(), pos)` |
| Piranha sült hús | minden pirája `meat`-et dob (`loot = ("meat",)`), ritka változatnál a `meat` is megmarad | `Piranha`: `loot = MysteryMeat.class`, `lootChance = 1f` |
| Ankh | nem található lootként, csak kereskedőnél (6/11/16/21. szint) | a `Generator` tárgy-paklijából / boltból |
| Yog-Dzewa | 0 XP, nincs kulcsa az `ENEMY_XP`-ben | `EXP = 50`; a `YogFist` `EXP = 5` |
| Ritka változat | 2% esély, `RareVariant` fix 100% drop | exotikus változat 2% (`swapMobAlts`), „rare mob” 2,5% (`addRareMobs`) |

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

`_populate(self, level: Level, rng: random.Random, floor: int, zone, start_room: Room, stairs_room: Room, arena_room: Room) -> None`

```python
1168|     def _populate(self, level: Level, rng: random.Random, floor: int, zone,
1169|                   start_room: Room, stairs_room: Room, arena_room: Room) -> None:
1170|         boss_key = boss_for(floor)
1171|         count = 4 + floor // 2
1172|         if boss_key:
1173|             count = max(4, count // 2)
1174| 
1175|         # The up-stairs chamber is a refuge: nothing is ever spawned inside it
1176|         # and (see the engine) nothing may follow the hero into it.
1177|         spawn_rooms = [r for r in level.rooms
1178|                        if r is not start_room and r is not stairs_room
1179|                        and r is not level.shop_room]
1180|         if not spawn_rooms:
1181|             spawn_rooms = [r for r in level.rooms if r is not start_room
1182|                            and r is not level.shop_room] or level.rooms
1183| 
1184|         golems_per_room: dict[int, int] = {}
1185|         for _ in range(count):
1186|             room = rng.choice(spawn_rooms)
1187|             for _try in range(30):
1188|                 tx = rng.randint(room.x + 1, room.x + room.w - 2)
1189|                 ty = rng.randint(room.y + 1, room.y + room.h - 2)
1190|                 px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
1191|                 spot = level.snap_to_floor(px, py, 11) if level.can_stand(px, py, 11) \
1192|                     else None
1193|                 if spot is None:
1194|                     continue
1195|                 px, py = spot
1196|                 if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 <= (5 * TILE) ** 2:
1197|                     continue
1198|                 key = self._weighted_choice(rng, zone.monsters)
1199|                 if key == "golem" and golems_per_room.get(id(room), 0) >= 1:
1200|                     # At most one stone golem per room.
1201|                     continue
1202|                 monster = make_monster(key, px, py, floor, elite=rng.random() < 0.12)
1203|                 if key == "golem":
1204|                     golems_per_room[id(room)] = golems_per_room.get(id(room), 0) + 1
1205|                 # Per-monster RNG keeps the shared generation stream unchanged,
1206|                 # so seeds and layouts stay exactly as they were.
1207|                 maybe_rare_variant(monster,
1208|                                    random.Random((level.seed or 0) * 1_000_003
1209|                                                  + level.next_uid))
1210|                 monster.home = (px, py)
1211|                 monster.z = 0.0
1212|                 monster.uid = level.next_uid
1213|                 level.next_uid += 1
1214|                 level.entities.append(monster)
1215|                 break
```

`make_monster(key: str, x: float, y: float, floor: int=1, *, elite: bool=False) -> Monster`

```python
 389| def make_monster(key: str, x: float, y: float, floor: int = 1, *, elite: bool = False) -> Monster:
 390|     template = TEMPLATES[key]
 391|     # Depth and elite power scaling share one multiplier.
 392|     power = 1.0 + 0.035 * max(0, floor - 1)
 393|     if elite:
 394|         power *= 1.35
 395|     r, g, b = template.color
 396|     color = ((min(255, r + 45), min(255, g + 35), max(0, b - 15))
 397|              if elite else template.color)
 398|     style = AttackStyle(
 399|         name=template.name,
 400|         dice=template.dice,
 401|         windup=template.windup,
 402|         cooldown=template.cooldown,
 403|         reach=template.reach,
 404|         ranged=template.ranged,
 405|         projectile_speed=template.projectile_speed,
 406|         hit_bonus=1 if elite else 0,
 407|         damage_type=template.damage_type,
 408|         status_key=template.status_key,
 409|         color=template.color,
 410|     )
 411|     monster = Monster(
 412|         x, y,
 413|         name=("Elit " if elite else "") + template.name,
 414|         team="enemy",
 415|         max_hp=max(1, int(template.hp * power)),
 416|         ac=template.ac - (1 if elite else 0),
 417|         thac0=template.thac0 - (1 if elite else 0),
 418|         speed=template.speed,
 419|         radius=int(11 * template.scale) if template.scale != 1.0 else 11,
 420|         color=color,
 421|         sprite=template.sprite,
 422|         xp=int(template.xp),
 423|         level=max(1, floor // 2),
 424|         attack=style,
 425|         scale=template.scale * (1.15 if elite else 1.0),
 426|         aggro_range=template.aggro_range,
 427|         preferred_range=template.preferred_range,
 428|         ai_kind=template.ai_kind,
 429|         traits=template.traits,
 430|         revive_delay=template.revive_delay,
 431|         loot=list(template.loot) + (["heal_potion"] if elite else []),
 432|         gold=int(template.gold * 1.8) + 5 if elite else template.gold,
 433|         elite=elite,
 434|     )
 435|     monster.flat_dr = template.flat_dr
 436|     monster.resist_pct = template.resist
 437|     monster.fire_immune = bool(template.fire_immune)
 438|     monster.template_key = key
 439|     return monster
```

```python
 404|         ranged=template.ranged,
 405|         projectile_speed=template.projectile_speed,
 406|         hit_bonus=1 if elite else 0,
 407|         damage_type=template.damage_type,
 408|         status_key=template.status_key,
 409|         color=template.color,
 410|     )
 411|     monster = Monster(
 412|         x, y,
 413|         name=("Elit " if elite else "") + template.name,
 414|         team="enemy",
 415|         max_hp=max(1, int(template.hp * power)),
 416|         ac=template.ac - (1 if elite else 0),
 417|         thac0=template.thac0 - (1 if elite else 0),
 418|         speed=template.speed,
 419|         radius=int(11 * template.scale) if template.scale != 1.0 else 11,
 420|         color=color,
 421|         sprite=template.sprite,
 422|         xp=int(template.xp),
 423|         level=max(1, floor // 2),
 424|         attack=style,
 425|         scale=template.scale * (1.15 if elite else 1.0),
 426|         aggro_range=template.aggro_range,
 427|         preferred_range=template.preferred_range,
 428|         ai_kind=template.ai_kind,
 429|         traits=template.traits,
 430|         revive_delay=template.revive_delay,
 431|         loot=list(template.loot) + (["heal_potion"] if elite else []),
 432|         gold=int(template.gold * 1.8) + 5 if elite else template.gold,
 433|         elite=elite,
 434|     )
 435|     monster.flat_dr = template.flat_dr
 436|     monster.resist_pct = template.resist
 437|     monster.fire_immune = bool(template.fire_immune)
 438|     monster.template_key = key
 439|     return monster
 440| 
 441| 
 442| def make_mimic(x: float, y: float, floor: int = 1) -> Monster:
 443|     """A chest-mimic scaled to the depth of the floor it ambushes on.
 444| 
 445|     Much tougher than a normal chest reward: it hits hard, soaks a little
 446|     damage and carries real D&D stats (AC/THAC0) that grow with the floor.
 447|     """
 448|     mimic = make_monster("mimic", x, y, floor)
 449|     depth = max(1, int(floor))
 450|     mimic.max_hp = 40 + depth * 8
 451|     mimic.hp = mimic.max_hp
 452|     mimic.ac = max(1, 7 - depth // 9)
 453|     mimic.thac0 = max(6, 18 - depth // 4)
 454|     mimic.attack = replace(
 455|         mimic.attack,
 456|         dice=Dice(2, 6, 2 + depth // 5),
 457|         hit_bonus=1 + depth // 8,
 458|         cooldown=max(0.75, 1.15 - depth * 0.01),
 459|     )
 460|     mimic.flat_dr = 1 + depth // 10
 461|     mimic.gold = 8 + depth * 3
 462|     mimic.ai_kind = "melee"
 463|     mimic.aggro_range = 9.5
 464|     mimic.traits = tuple(mimic.traits) + ("mimic",)
 465|     return mimic
```


Az SPD szörnyforgatókönyv és spawn (`MobSpawner.java`, `RegularLevel.java`):

```java
   44| 				spend(Dungeon.level.respawnCooldown());
   51| 			spend(Dungeon.level.respawnCooldown());
   59| 		spend(Dungeon.level.respawnCooldown());
   63| 		ArrayList<Class<? extends Mob>> mobs = standardMobRotation( depth );
   71| 	private static ArrayList<Class<? extends Mob>> standardMobRotation( int depth ){
   75| 			case 1: default:
   80| 			case 2:
   85| 			case 3:
   92| 			case 4: case 5:
  100| 			case 6:
  105| 			case 7:
  111| 			case 8:
  118| 			case 9: case 10:
  127| 			case 11:
  133| 			case 12:
  140| 			case 13:
  148| 			case 14: case 15:
  158| 			case 16:
  164| 			case 17:
  171| 			case 18:
  179| 			case 19: case 20:
  188| 			case 21:
  193| 			case 22:
  198| 			case 23:
  204| 			case 24: case 25: case 26:
  222| 			case 4:
  227| 			case 9:
  232| 			case 14:
  237| 			case 19:
  245| 		float altChance = 1 / 50f * RatSkull.exoticChanceMultiplier();
  247| 			if (Random.Float() < altChance) {
  249| 				Class<? extends Mob> alt = RARE_ALTS.get(cl);
  257| 	public static final HashMap<Class<?extends Mob>, Class<?extends Mob>> RARE_ALTS = new HashMap<>();
  259| 		RARE_ALTS.put(Rat.class,            Albino.class);
  260| 		RARE_ALTS.put(Gnoll.class,          GnollExile.class);
  261| 		RARE_ALTS.put(Crab.class,           HermitCrab.class);
  262| 		RARE_ALTS.put(Slime.class,          CausticSlime.class);
  264| 		RARE_ALTS.put(Thief.class,          Bandit.class);
  265| 		RARE_ALTS.put(Necromancer.class,    SpectralNecromancer.class);
  267| 		RARE_ALTS.put(Brute.class,          ArmoredBrute.class);
  268| 		RARE_ALTS.put(DM200.class,          DM201.class);
  270| 		RARE_ALTS.put(Monk.class,           Senior.class);
  272| 		RARE_ALTS.put(Elemental.class,      Elemental.ChaosElemental.class);
  274| 		RARE_ALTS.put(Scorpio.class,        Acidic.class);
```

`void createMobs()`

```java
 220| 	protected void createMobs() {
 221| 		//on floor 1, 8 pre-set mobs are created so the player can get level 2.
 222| 		int mobsToSpawn = Dungeon.depth == 1 ? 8 : mobLimit();
 223| 
 224| 		ArrayList<Room> stdRooms = new ArrayList<>();
 225| 		for (Room room : rooms) {
 226| 			if (room instanceof StandardRoom) {
 227| 				for (int i = 0; i < ((StandardRoom) room).mobSpawnWeight(); i++) {
 228| 					stdRooms.add(room);
 229| 				}
 230| 			}
 231| 		}
 232| 		Random.shuffle(stdRooms);
 233| 		Iterator<Room> stdRoomIter = stdRooms.iterator();
 234| 
 235| 		//enemies cannot be within a 8-tile FOV or 8-tile open space walk from the entrance
 236| 		boolean[] entranceFOV = new boolean[length()];
 237| 		Point c = cellToPoint(entrance());
 238| 		ShadowCaster.castShadow(c.x, c.y, width(), entranceFOV, losBlocking, 8);
 239| 
 240| 		boolean[] entranceWalkable = BArray.not(solid, null);
 241| 
 242| 		//doors within the entrance room are ignored for this walk, but doors on the edge are not
 243| 		for (int y = roomEntrance.top+1; y < roomEntrance.bottom; y++){
 244| 			for (int x = roomEntrance.left+1; x < roomEntrance.right; x++){
 245| 				int cell = x + y*width();
 246| 				if (passable[cell]){
 247| 					entranceWalkable[cell] = true;
 248| 				}
 249| 			}
 250| 		}
 251| 
 252| 		PathFinder.buildDistanceMap(entrance(), entranceWalkable, 8);
 253| 
 254| 		Mob mob = null;
 255| 		while (mobsToSpawn > 0) {
 256| 			if (mob == null) mob = createMob();
 257| 			Room roomToSpawn;
 258| 			
 259| 			if (!stdRoomIter.hasNext()) {
 260| 				stdRoomIter = stdRooms.iterator();
 261| 			}
 262| 			roomToSpawn = stdRoomIter.next();
 263| 
 264| 			int tries = 30;
 265| 			do {
 266| 				mob.pos = pointToCell(roomToSpawn.random());
 267| 				tries--;
 268| 			} while (tries >= 0 && (findMob(mob.pos) != null
 269| 					|| entranceFOV[mob.pos] || PathFinder.distance[mob.pos] != Integer.MAX_VALUE
 270| 					|| !passable[mob.pos]
 271| 					|| solid[mob.pos]
 272| 					|| !roomToSpawn.canPlaceCharacter(cellToPoint(mob.pos), this)
 273| 					|| mob.pos == exit()
 274| 					|| traps.get(mob.pos) != null || plants.get(mob.pos) != null
 275| 					|| (!openSpace[mob.pos] && mob.properties().contains(Char.Property.LARGE))));
 276| 
 277| 			if (tries >= 0) {
 278| 				mobsToSpawn--;
 279| 				mobs.add(mob);
 280| 				mob = null;
 281| 
 282| 				//chance to add a second mob to this room, except on floor 1
 283| 				if (Dungeon.depth > 1 && mobsToSpawn > 0 && Random.Int(4) == 0){
 284| 					mob = createMob();
 285| 
 286| 					tries = 30;
 287| 					do {
 288| 						mob.pos = pointToCell(roomToSpawn.random());
 289| 						tries--;
 290| 					} while (tries >= 0 && (findMob(mob.pos) != null
 291| 							|| entranceFOV[mob.pos] || PathFinder.distance[mob.pos] != Integer.MAX_VALUE
 292| 							|| !passable[mob.pos]
 293| 							|| solid[mob.pos]
 294| 							|| !roomToSpawn.canPlaceCharacter(cellToPoint(mob.pos), this)
 295| 							|| mob.pos == exit()
 296| 							|| traps.get(mob.pos) != null || plants.get(mob.pos) != null
 297| 							|| (!openSpace[mob.pos] && mob.properties().contains(Char.Property.LARGE))));
 298| 
 299| 					if (tries >= 0) {
 300| 						mobsToSpawn--;
 301| 						mobs.add(mob);
 302| 						mob = null;
 303| 					}
 304| 				}
 305| 			}
 306| 		}
 307| 
 308| 		for (Mob m : mobs){
 309| 			if (map[m.pos] == Terrain.HIGH_GRASS || map[m.pos] == Terrain.FURROWED_GRASS) {
 310| 				map[m.pos] = Terrain.GRASS;
 311| 				losBlocking[m.pos] = false;
 312| 			}
 313| 
 314| 		}
 315| 
 316| 	}
```

`int mobLimit()`

```java
 206| 	public int mobLimit() {
 207| 		if (Dungeon.depth <= 1){
 208| 			if (!Statistics.amuletObtained) return 0;
 209| 			else                            return 10;
 210| 		}
 211| 
 212| 		int mobs = 3 + Dungeon.depth % 5 + Random.Int(3);
 213| 		if (feeling == Feeling.LARGE){
 214| 			mobs = (int)Math.ceil(mobs * 1.33f);
 215| 		}
 216| 		return mobs;
 217| 	}
```

`ArrayList<Class<? extends Mob>> standardMobRotation(int depth)`

```java
  71| 	private static ArrayList<Class<? extends Mob>> standardMobRotation( int depth ){
  72| 		switch(depth){
  73| 
  74| 			// Sewers
  75| 			case 1: default:
  76| 				//3x rat, 1x snake
  77| 				return new ArrayList<>(Arrays.asList(
  78| 						Rat.class, Rat.class, Rat.class,
  79| 						Snake.class));
  80| 			case 2:
  81| 				//2x rat, 1x snake, 2x gnoll
  82| 				return new ArrayList<>(Arrays.asList(Rat.class, Rat.class,
  83| 						Snake.class,
  84| 						Gnoll.class, Gnoll.class));
  85| 			case 3:
  86| 				//1x rat, 1x snake, 3x gnoll, 1x swarm, 1x crab
  87| 				return new ArrayList<>(Arrays.asList(Rat.class,
  88| 						Snake.class,
  89| 						Gnoll.class, Gnoll.class, Gnoll.class,
  90| 						Swarm.class,
  91| 						Crab.class));
  92| 			case 4: case 5:
  93| 				//1x gnoll, 1x swarm, 2x crab, 2x slime
  94| 				return new ArrayList<>(Arrays.asList(Gnoll.class,
  95| 						Swarm.class,
  96| 						Crab.class, Crab.class,
  97| 						Slime.class, Slime.class));
  98| 
  99| 			// Prison
 100| 			case 6:
 101| 				//3x skeleton, 1x thief, 1x swarm
 102| 				return new ArrayList<>(Arrays.asList(Skeleton.class, Skeleton.class, Skeleton.class,
 103| 						Thief.class,
 104| 						Swarm.class));
 105| 			case 7:
 106| 				//3x skeleton, 1x thief, 1x DM-100, 1x guard
 107| 				return new ArrayList<>(Arrays.asList(Skeleton.class, Skeleton.class, Skeleton.class,
 108| 						Thief.class,
 109| 						DM100.class,
 110| 						Guard.class));
 111| 			case 8:
 112| 				//2x skeleton, 1x thief, 2x DM-100, 2x guard, 1x necromancer
 113| 				return new ArrayList<>(Arrays.asList(Skeleton.class, Skeleton.class,
 114| 						Thief.class,
 115| 						DM100.class, DM100.class,
 116| 						Guard.class, Guard.class,
 117| 						Necromancer.class));
 118| 			case 9: case 10:
 119| 				//1x skeleton, 1x thief, 2x DM-100, 2x guard, 2x necromancer
 120| 				return new ArrayList<>(Arrays.asList(Skeleton.class,
 121| 						Thief.class,
 122| 						DM100.class, DM100.class,
 123| 						Guard.class, Guard.class,
 124| 						Necromancer.class, Necromancer.class));
 125| 
 126| 			// Caves
 127| 			case 11:
 128| 				//3x bat, 1x brute, 1x shaman
 129| 				return new ArrayList<>(Arrays.asList(
 130| 						Bat.class, Bat.class, Bat.class,
 131| 						Brute.class,
 132| 						Shaman.random()));
 133| 			case 12:
 134| 				//2x bat, 2x brute, 1x shaman, 1x spinner
 135| 				return new ArrayList<>(Arrays.asList(
 136| 						Bat.class, Bat.class,
 137| 						Brute.class, Brute.class,
 138| 						Shaman.random(),
 139| 						Spinner.class));
 140| 			case 13:
 141| 				//1x bat, 2x brute, 2x shaman, 2x spinner, 1x DM-200
 142| 				return new ArrayList<>(Arrays.asList(
 143| 						Bat.class,
 144| 						Brute.class, Brute.class,
 145| 						Shaman.random(), Shaman.random(),
 146| 						Spinner.class, Spinner.class,
 147| 						DM200.class));
 148| 			case 14: case 15:
 149| 				//1x bat, 1x brute, 2x shaman, 2x spinner, 2x DM-300
 150| 				return new ArrayList<>(Arrays.asList(
 151| 						Bat.class,
 152| 						Brute.class,
 153| 						Shaman.random(), Shaman.random(),
 154| 						Spinner.class, Spinner.class,
 155| 						DM200.class, DM200.class));
 156| 
 157| 			// City
 158| 			case 16:
 159| 				//3x ghoul, 1x elemental, 1x warlock
 160| 				return new ArrayList<>(Arrays.asList(
 161| 						Ghoul.class, Ghoul.class, Ghoul.class,
 162| 						Elemental.random(),
 163| 						Warlock.class));
 164| 			case 17:
 165| 				//1x ghoul, 2x elemental, 1x warlock, 1x monk
 166| 				return new ArrayList<>(Arrays.asList(
 167| 						Ghoul.class,
 168| 						Elemental.random(), Elemental.random(),
 169| 						Warlock.class,
 170| 						Monk.class));
 171| 			case 18:
 172| 				//1x ghoul, 1x elemental, 2x warlock, 2x monk, 1x golem
 173| 				return new ArrayList<>(Arrays.asList(
 174| 						Ghoul.class,
 175| 						Elemental.random(),
 176| 						Warlock.class, Warlock.class,
 177| 						Monk.class, Monk.class,
 178| 						Golem.class));
 179| 			case 19: case 20:
 180| 				//1x elemental, 2x warlock, 2x monk, 3x golem
 181| 				return new ArrayList<>(Arrays.asList(
 182| 						Elemental.random(),
 183| 						Warlock.class, Warlock.class,
 184| 						Monk.class, Monk.class,
 185| 						Golem.class, Golem.class, Golem.class));
 186| 
 187| 			// Halls
 188| 			case 21:
 189| 				//2x succubus, 1x evil eye
 190| 				return new ArrayList<>(Arrays.asList(
 191| 						Succubus.class, Succubus.class,
 192| 						Eye.class));
 193| 			case 22:
 194| 				//1x succubus, 1x evil eye
 195| 				return new ArrayList<>(Arrays.asList(
 196| 						Succubus.class,
 197| 						Eye.class));
 198| 			case 23:
 199| 				//1x succubus, 2x evil eye, 1x scorpio
 200| 				return new ArrayList<>(Arrays.asList(
 201| 						Succubus.class,
 202| 						Eye.class, Eye.class,
 203| 						Scorpio.class));
 204| 			case 24: case 25: case 26:
 205| 				//1x succubus, 2x evil eye, 3x scorpio
 206| 				return new ArrayList<>(Arrays.asList(
 207| 						Succubus.class,
 208| 						Eye.class, Eye.class,
 209| 						Scorpio.class, Scorpio.class, Scorpio.class));
 210| 		}
 211| 
 212| 	}
```

`ArrayList<Class<? extends Mob>> getMobRotation(int depth)`

```java
  62| 	public static ArrayList<Class<? extends Mob>> getMobRotation(int depth ){
  63| 		ArrayList<Class<? extends Mob>> mobs = standardMobRotation( depth );
  64| 		addRareMobs(depth, mobs);
  65| 		swapMobAlts(mobs);
  66| 		Random.shuffle(mobs);
  67| 		return mobs;
  68| 	}
```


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

`_aquatic_decide(self, monster: Entity, style: AttackStyle, dist: float, provoked: bool) -> None`

```python
2633|     def _aquatic_decide(self, monster: Entity, style: AttackStyle, dist: float,
2634|                         provoked: bool) -> None:
2635|         """Piranha AI: water-only pursuit, 1-tile bite, never chase onto land.
2636| 
2637|         The fish may bite a hero standing on the shore next to its water tile
2638|         (one tile reach), but its movement is restricted to water by Entity
2639|         and pathfinding.  If the hero leaves the water - even after hitting
2640|         the piranha with a ranged attack, ability or potion - it returns to
2641|         its home water tile instead of following.
2642|         """
2643|         player = self.player
2644|         monster.ai_dir = None
2645|         has_los = self.level.has_los((monster.x, monster.y),
2646|                                      (player.x, player.y))
2647|         # One-block attack reach, inclusive: bite an adjacent target only.
2648|         if monster.attack_cooldown <= 0 and dist <= style.reach + 1e-6 and has_los:
2649|             self.begin_attack(monster, player, style)
2650|             return
2651|         player_wet = self.level.is_water(player.x, player.y)
2652|         if player_wet and has_los and (provoked or dist <= monster.aggro_range):
2653|             if not provoked and self._vegetation_hides_player(monster):
2654|                 return
2655|             if not provoked and self._player_hidden_in_mushrooms() and \
2656|                     self.rng.random() < 0.20:
2657|                 return
2658|             direction = self._chase_direction(monster, player.x, player.y)
2659|             if direction is not None:
2660|                 monster.ai_dir = direction
2661|             return
2662|         # Hero is on dry land (or out of sight/range): never leave water.
2663|         home = getattr(monster, "home", None)
2664|         if home is not None and self.level.is_water(home[0], home[1]) and \
2665|                 math.hypot(home[0] - monster.x, home[1] - monster.y) > 0.65 * TILE:
2666|             direction = self._chase_direction(monster, home[0], home[1])
2667|             if direction is not None:
2668|                 monster.ai_dir = direction
2669|                 return
2670|         monster.ai_dir = None
```

`_chase_direction(self, monster: Entity, tx: float, ty: float) -> tuple[float, float] | None`

```python
2342|     def _chase_direction(self, monster: Entity, tx: float, ty: float) -> tuple[float, float] | None:
2343|         """Steer along a chasm-free A* route toward ``(tx, ty)``.
2344| 
2345|         Paths are cached per monster and only recomputed when the target moves
2346|         or the route is exhausted.  Monsters never use the chasm-jump fallback,
2347|         so they walk around holes instead of choosing a lethal shortcut.
2348|         """
2349|         now = self.time
2350|         path = getattr(monster, "ai_path", None)
2351|         goal = getattr(monster, "ai_path_goal", None)
2352|         planned = float(getattr(monster, "ai_path_time", -99.0))
2353|         stale = (path is None or goal is None or now - planned > 0.45
2354|                  or math.hypot(tx - goal[0], ty - goal[1]) > 0.75 * TILE)
2355|         if stale:
2356|             path = find_path(self.level, monster.x, monster.y, tx, ty,
2357|                              monster.radius, allow_chasm=False,
2358|                              allow_chasm_fallback=False,
2359|                              allowed=WATER_TILES if monster.is_aquatic else None)
2360|             monster.ai_path = path
2361|             monster.ai_path_goal = (tx, ty)
2362|             monster.ai_path_time = now
2363|         while path and math.hypot(path[0][0] - monster.x,
2364|                                   path[0][1] - monster.y) < max(10.0, monster.radius * 0.65):
2365|             path.pop(0)
2366|         if path:
2367|             wx, wy = path[0]
2368|             direction = self._safe_direction(monster, wx - monster.x, wy - monster.y)
2369|             if direction is not None:
2370|                 return direction
2371|         # No dry route or blocked waypoint: slide safely toward the target.
2372|         return self._safe_direction(monster, tx - monster.x, ty - monster.y)
```

`_direction_clear(self, monster: Entity, dx: float, dy: float, distance: float) -> bool`

```python
2278|     def _direction_clear(self, monster: Entity, dx: float, dy: float,
2279|                          distance: float) -> bool:
2280|         """Probe a short move for walls, chasms and diagonal chasm wedges."""
2281|         length = math.hypot(dx, dy)
2282|         if length < 1e-6:
2283|             return False
2284|         ux, uy = dx / length, dy / length
2285|         probe = max(8.0, float(distance))
2286|         checks = max(2, int(math.ceil(probe / 5.0)))
2287|         prev_tx = int(monster.x // TILE)
2288|         prev_ty = int(monster.y // TILE)
2289|         for index in range(1, checks + 1):
2290|             step = probe * index / checks
2291|             nx = monster.x + ux * step
2292|             ny = monster.y + uy * step
2293|             if not monster.can_move_to(self.level, nx, ny):
2294|                 return False
2295|             tx = int(nx // TILE)
2296|             ty = int(ny // TILE)
2297|             if tx != prev_tx and ty != prev_ty:
2298|                 # Do not cut the corner between two diagonal chasm blocks.
2299|                 if self.level.tile(tx, prev_ty) == CHASM or \
2300|                         self.level.tile(prev_tx, ty) == CHASM:
2301|                     return False
2302|                 if monster.is_aquatic and (
2303|                         self.level.tile(tx, prev_ty) != WATER or
2304|                         self.level.tile(prev_tx, ty) != WATER):
2305|                     return False
2306|             prev_tx, prev_ty = tx, ty
2307|         return True
```

`_safe_direction(self, monster: Entity, dx: float, dy: float) -> tuple[float, float] | None`

```python
2309|     def _safe_direction(self, monster: Entity, dx: float, dy: float) -> tuple[float, float] | None:
2310|         """Pick a steering vector whose first step is actually walkable.
2311| 
2312|         Ranged creatures used to back straight into a corner and grind there;
2313|         rotating the desired direction (90, then 45, then the opposite way)
2314|         lets a mage slide along a wall instead of sticking to it.  The probe
2315|         steps through chasms too, so a diagonal pair of holes cannot trap a
2316|         creature mid-slide.
2317|         """
2318|         length = math.hypot(dx, dy)
2319|         if length < 1e-6:
2320|             return None
2321|         ux, uy = dx / length, dy / length
2322|         step = max(10.0, monster.speed * TILE * 0.12)
2323|         # Sixteen headings, ordered from "straight at the target" around to
2324|         # "retreat": a ranged caster in a corner always finds a free lane
2325|         # instead of grinding against the masonry (the old six-way fan could
2326|         # leave a mage wedged in a doorway).
2327|         base = math.atan2(uy, ux)
2328|         candidates = []
2329|         for degrees in (0, 22.5, -22.5, 45, -45, 67.5, -67.5, 90, -90,
2330|                         112.5, -112.5, 135, -135, 157.5, -157.5, 180):
2331|             angle = base + math.radians(degrees)
2332|             candidates.append((math.cos(angle), math.sin(angle)))
2333|         for cx, cy in candidates:
2334|             if self._in_refuge_tile(monster.x + cx * step,
2335|                                     monster.y + cy * step):
2336|                 continue
2337|             if not self._direction_clear(monster, cx, cy, step):
2338|                 continue
2339|             return cx, cy
2340|         return None
```

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.actors.mobs;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Badges;
  25| import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
  26| import com.shatteredpixel.shatteredpixeldungeon.Statistics;
  27| import com.shatteredpixel.shatteredpixeldungeon.actors.Char;
  28| import com.shatteredpixel.shatteredpixeldungeon.actors.blobs.Electricity;
  29| import com.shatteredpixel.shatteredpixeldungeon.actors.blobs.Freezing;
  30| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.BlobImmunity;
  31| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Burning;
  32| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Levitation;
  33| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
  34| import com.shatteredpixel.shatteredpixeldungeon.effects.Speck;
  35| import com.shatteredpixel.shatteredpixeldungeon.items.food.MysteryMeat;
  36| import com.shatteredpixel.shatteredpixeldungeon.items.trinkets.RatSkull;
  37| import com.shatteredpixel.shatteredpixeldungeon.sprites.PiranhaSprite;
  38| import com.watabou.utils.BArray;
  39| import com.watabou.utils.PathFinder;
  40| import com.watabou.utils.Random;
  41| 
  42| public class Piranha extends Mob {
  43| 	
  44| 	{
  45| 		spriteClass = PiranhaSprite.class;
  46| 
  47| 		baseSpeed = 2f;
  48| 		
  49| 		EXP = 0;
  50| 		
  51| 		loot = MysteryMeat.class;
  52| 		lootChance = 1f;
  53| 		
  54| 		SLEEPING = new Sleeping();
  55| 		WANDERING = new Wandering();
  56| 		HUNTING = new Hunting();
  57| 		
  58| 		state = SLEEPING;
  59| 
  60| 	}
  61| 	
  62| 	public Piranha() {
  63| 		super();
  64| 		
  65| 		HP = HT = 10 + Dungeon.depth * 5;
  66| 		defenseSkill = 10 + Dungeon.depth * 2;
  67| 	}
  68| 	
  69| 	@Override
  70| 	protected boolean act() {
  71| 		
  72| 		if (!Dungeon.level.water[pos] || flying) {
  73| 			if (sprite != null && buff(Levitation.class) != null){
  74| 				sprite.emitter().burst(Speck.factory( Speck.JET ), 10);
  75| 			}
  76| 			dieOnLand();
  77| 			return true;
  78| 		} else {
  79| 			return super.act();
  80| 		}
  81| 	}
  82| 	
  83| 	@Override
  84| 	public int damageRoll() {
  85| 		return Random.NormalIntRange( Dungeon.depth, 4 + Dungeon.depth * 2 );
  86| 	}
  87| 	
  88| 	@Override
  89| 	public int attackSkill( Char target ) {
  90| 		return 20 + Dungeon.depth * 2;
  91| 	}
  92| 	
  93| 	@Override
  94| 	public int drRoll() {
  95| 		return super.drRoll() + Random.NormalIntRange(0, Dungeon.depth);
  96| 	}
  97| 
  98| 	@Override
  99| 	public boolean surprisedBy(Char enemy, boolean attacking) {
 100| 		if (enemy == Dungeon.hero && (!attacking || ((Hero)enemy).canSurpriseAttack())){
 101| 			if (fieldOfView == null || fieldOfView.length != Dungeon.level.length()){
 102| 				fieldOfView = new boolean[Dungeon.level.length()];
 103| 				Dungeon.level.updateFieldOfView( this, fieldOfView );
 104| 			}
 105| 			return state == SLEEPING || !fieldOfView[enemy.pos] || enemy.invisible > 0;
 106| 		}
 107| 		return super.surprisedBy(enemy, attacking);
 108| 	}
 109| 
 110| 	public void dieOnLand(){
 111| 		die( null );
 112| 	}
 113| 
 114| 	@Override
 115| 	public void die( Object cause ) {
 116| 		super.die( cause );
 117| 		
 118| 		Statistics.piranhasKilled++;
 119| 		Badges.validatePiranhasKilled();
 120| 	}
```


### 4.4. Mozgás, szakadék- és átlós blokk, távolsági követés


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Szakadékkerülés | A* `allow_chasm=False, allow_chasm_fallback=False`; a szörnyek sosem használják a szakadékugrás fallbacket | `PathFinder` / `Dungeon.findStep`; a szörnyek nem esnek le véletlenül, csak a `Chasm.mobFall` külön esetekben |
| Átlós szakadékblokk | `_direction_clear`: ha átlós lépésnél a két szomszédos sarok bármelyike `CHASM`, a lépés tilos | `PathFinder` 4/8 irányú szomszédság-szabályai |
| Újratervezés | `ai_path` gyorsítótár, 0,45 mp után vagy 0,75 tile elmozdulás után új A* | `PathFinder.buildDistanceMap` térkép alapú követés |
| Távolsági találat követése | `provoked` állapot; ha a hős elmenekül, a szörny az utolsó ismert hely felé fordul | `enemySeen` / `alerted` alapú viselkedés |
| Lövésirány | `aim_in_front`: félsík-teszt (`>= -1e-6`), senki (hős és szörny sem) nem lőhet háttal | nincs ilyen szabály a `Char`/`Mob` kódban |
| Fáklya/mező | `torch_tiles` tiltás, `_in_refuge_tile` menedék | – |

`begin_attack(self, attacker: Entity, target: Entity, style: AttackStyle) -> None`

```python
2146|     def begin_attack(self, attacker: Entity, target: Entity, style: AttackStyle) -> None:
2147|         if style.ranged:
2148|             if not self.aim_in_front(attacker, (target.x, target.y)):
2149|                 # Turn toward the target first; the next AI decision can fire.
2150|                 self._face_aim(attacker, (target.x, target.y))
2151|                 return
2152|             self._face_aim(attacker, (target.x, target.y))
2153|         attacker.pending = PendingAttack(
2154|             style=style, timer=style.windup, duration=style.windup,
2155|             target=target, aim=(target.x, target.y), kind="weapon",
2156|         )
2157|         attacker.attack_cooldown = style.cooldown
```

`aim_in_front(self, source: Entity, aim: tuple[float, float]) -> bool`

```python
2169|     def aim_in_front(self, source: Entity, aim: tuple[float, float]) -> bool:
2170|         """True when ``aim`` lies in the source's forward half-plane."""
2171|         vec = self._front_vector(source, aim)
2172|         if vec is None:
2173|             return True
2174|         ux, uy, _length = vec
2175|         fx, fy = getattr(source, "facing", (1.0, 0.0))
2176|         fl = math.hypot(fx, fy)
2177|         if fl < 1e-6:
2178|             return True
2179|         return (fx / fl) * ux + (fy / fl) * uy >= -1e-6
```


### 4.5. Csapdák és környezeti esélyek


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Csapdák száma | `2` ha 1 jelölt terem, különben `max(3, 2 + floor//6)` (3-tól 6-ig) | `nTraps()` = `NormalIntRange(2, 3 + depth/5)` |
| Elhelyezés | max 2/terem, 40 próba, 4 tile-on belül tiltva a kezdőpont, 2 tile távolság más csapdáktól | `RegularLevel` csapda-elhelyezés |
| Típus | `weighted_trap_key`: `weight * trend` (early 0,045/depth csökkenés 0,42-ig, late +0,055/depth, peak +0,025/depth 8-ig majd -0,04), `min_depth` szerint szűrve | a `Trap` típusok szint szerint (1–26 tábla) |
| Csapda kiváltása | `save_dc` elleni mentődobás (`saving_throw`) | `Trap.trigger` belső esélyek / `Char.damage` |

`_place_traps(self, level: Level, rng: random.Random, floor: int, start_room: Room) -> None`

```python
1284|     def _place_traps(self, level: Level, rng: random.Random, floor: int, start_room: Room) -> None:
1285|         # A boss arena is often the only room on the floor (DM-300's hall).
1286|         # It still gets a small trap spread instead of silently ending up with
1287|         # no mechanisms at all; ordinary floors grow from 3 towards 9 traps.
1288|         boss_floor = bool(getattr(level, "boss_floor", False))
1289|         arena = getattr(level, "stairs_room", None)
1290|         candidates = [room for room in level.rooms
1291|                       if room is not level.shop_room
1292|                       and (room is not start_room or len(level.rooms) == 1)
1293|                       and (not boss_floor or room is not arena)]
1294|         if boss_floor and not candidates:
1295|             # A boss hall is fought on ground the generator keeps clear; its
1296|             # own traps come from ``_place_boss_arena`` when the design asks
1297|             # for them (Tengu's centre zone).
1298|             return
1299|         if not candidates:
1300|             candidates = list(level.rooms)
1301|         # Traps stay rare: at most two plates per room, at least two tiles
1302|         # apart, and the whole floor grows from 3 towards 6 instead of 9.
1303|         count = 2 if len(candidates) == 1 else max(3, 2 + floor // 6)
1304| 
1305|         def traps_in(room: Room) -> int:
1306|             return sum(1 for trap in level.traps
1307|                        if room.contains(int(trap.x // TILE), int(trap.y // TILE)))
1308| 
1309|         for _ in range(count):
1310|             for _try in range(40):
1311|                 room = rng.choice(candidates)
1312|                 if traps_in(room) >= 2:
1313|                     continue
1314|                 tx = rng.randint(room.x + 1, room.x + room.w - 2)
1315|                 ty = rng.randint(room.y + 1, room.y + room.h - 2)
1316|                 if level.tile(tx, ty) not in (FLOOR, WATER):
1317|                     continue
1318|                 if (tx, ty) in level.torch_tiles:
1319|                     continue
1320|                 px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
1321|                 if (px - level.start[0]) ** 2 + (py - level.start[1]) ** 2 < (4 * TILE) ** 2:
1322|                     continue
1323|                 if any(abs(t.x - px) < TILE * 2 and abs(t.y - py) < TILE * 2
1324|                        for t in level.traps):
1325|                     continue
1326|                 # Depth-gated, weighted table: chance = weight / total weight
1327|                 # of every trap whose min_depth this floor has reached.
1328|                 key = weighted_trap_key(rng, floor)
1329|                 data = TRAP_TYPES[key]
1330|                 level.traps.append(Trap(px, py, key, data.name, data.dice,
1331|                                         data.save_dc, data.damage_type,
1332|                                         data.status_key, effect=data.effect))
1333|                 break
```

`trap_spawn_table(floor: int) -> list[tuple[str, float]]`

```python
 229| def trap_spawn_table(floor: int) -> list[tuple[str, float]]:
 230|     """Every trap available on ``floor`` with its current relative weight."""
 231|     table: list[tuple[str, float]] = []
 232|     for key in TRAP_KEYS:
 233|         weight = TRAP_TYPES[key].weight_at(floor)
 234|         if weight > 0:
 235|             table.append((key, weight))
 236|     return table
```

`weight_at(self, floor: int) -> float`

```python
  55|     def weight_at(self, floor: int) -> float:
  56|         """Relative spawn weight on ``floor`` (0 before ``min_depth``)."""
  57|         floor = max(1, int(floor))
  58|         if floor < self.min_depth:
  59|             return 0.0
  60|         depth = floor - self.min_depth
  61|         if self.trend == "early":
  62|             factor = max(0.42, 1.0 - depth * 0.045)
  63|         elif self.trend == "late":
  64|             factor = 1.0 + depth * 0.055
  65|         elif self.trend == "peak":
  66|             factor = 1.0 + min(depth, 8) * 0.025 - max(0, depth - 8) * 0.04
  67|         else:
  68|             factor = 1.0
  69|         return max(0.5, self.weight * factor)
```


Az SPD csapdaszám (`RegularLevel.java`):

`int nTraps()`

```java
 193| 	protected int nTraps() {
 194| 		return Random.NormalIntRange( 2, 3 + (Dungeon.depth/5) );
 195| 	}
```


## 5. Szintek, szobák, szakadékok és pályagenerálás RNG


### 5.1. Mélységek, zónák, főnökök


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Szintek | 1–26, 6 zóna (sewers 1–5, prison 6–10, caves 11–15, dwarven 16–20, hell 21–25, final 26) | 1–26 (Sewer 1–4, SewerBoss 5, Prison 6–9, PrisonBoss 10, Caves 11–14, CavesBoss 15, City 16–19, CityBoss 20, Halls 21–24, HallsBoss 25, LastLevel 26); branch 1: Mining 11–14, Vault 16–19 |
| Főnök-szintek | `BOSS_FLOORS = {5: goo, 10: tengu, 15: dm300, 20: dwarf_king, 26: yog_dzewa}` | `bossLevel` 5/10/15/20/25; Yog a 26. |
| Bolt | 6/11/16/21. szint | `shopOnLevel` 6/11/16 |
| Kaszt/képesség | 4 kaszt + 2 alkaszt | 6 kaszt (Warrior, Mage, Rogue, Huntress, Duelist, Cleric) + alkasztok |

| Zóna | Név | Szintek | Szobák | Szörnyek (súly) | Csapdák |
| --- | --- | --- | --- | --- | --- |
| sewers | Csatornarendszer | 1–5 | 9 | rat:4, albino_rat:2, sewer_snake:3, gnoll:3, gnoll_exile:2, crab:2, hermit_crab:1, slime:3, caustic_slime:2, swarm_of_flies:2 | burning, chilling, shocking, confusion_gas, toxic_gas, flock, alarm, worn_dart, poison_dart, ooze |
| prison | Börtön Katakombák | 6–10 | 10 | skeleton:4, crazy_thief:2, crazy_bandit:2, necromancer:2, spectral_necromancer:1, ghoul_warden:3, dm100:2 | burning, chilling, shocking, poison_dart, alarm, summoning, teleportation, gripping, explosive, geyser, weakening |
| caves | Barlangok és Bányák | 11–15 | 11 | bat:3, gnoll_brute:3, armored_brute:2, gnoll_shaman:2, cave_spinner:3, dm200:2, dm201:1 | rockfall, geyser, explosive, ooze, pitfall, flock, storm, frost, gripping, weakening |
| dwarven | Törp Metropolisz | 16–20 | 11 | ghoul_dwarf:3, dwarf_warlock:3, dwarf_monk:3, senior_monk:2, elemental_fire:2, elemental_frost:2, elemental_shock:2, elemental_chaos:2, golem:2 | explosive, shocking, rockfall, flashing, guardian, disarming, teleportation, cursing, weakening |
| hell | Démoni Csarnokok | 21–25 | 13 | succubus:3, evil_eye:3, scorpio:2, acidic_scorpio:2, ripper:3 | blazing, storm, grim, explosive, ooze, corrosive_gas, warping, gateway, summoning, cursing, disintegration |
| final | A Szem Trónterme | 26–26 | 5 | demon:2 | grim, blazing, storm, distortion, gateway |

`BOSS_FLOORS = {5: 'goo', 10: 'tengu', 15: 'dm300', 20: 'dwarf_king', 26: 'yog_dzewa'}`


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

`generate(self, floor: int) -> Level`

```python
  98|     def generate(self, floor: int) -> Level:
  99|         zone = zone_for(floor)
 100|         rng = random.Random(derive_seed(self.seed, floor))
 101|         # The final chamber is hand-built: a room roll must never produce a
 102|         # cramped hall with no space for Yog-Dzewa.
 103|         level: Level | None = None
 104|         if boss_for(floor) == "yog_dzewa":
 105|             level = self._generate_final(floor, zone)
 106|         if level is None:
 107|             target = room_count_target(zone, self.seed, floor)
 108|             # Room count is a hard promise: if the normal room size cannot fit
 109|             # the target, the carver packs smaller rooms (tighter margin) until
 110|             # the floor holds the whole scaled count.
 111|             for compact in (1.0, 0.85, 0.72, 0.62, 0.55, 0.48):
 112|                 candidate = self._generate_once(floor, zone, rng, compact)
 113|                 if candidate is None:
 114|                     continue
 115|                 level = candidate
 116|                 if len(candidate.rooms) >= target:
 117|                     break
 118|         if level is None:
 119|             # Extremely unlikely fallback: a single big room.
 120|             level = self._fallback(floor, zone)
 121|         self._validate_doors(level)
 122|         self._connect_orphans(level)
 123|         # Special and hidden rooms decorate the finished floor: their own seed
 124|         # stream keeps the base layout (and the merchant chamber) untouched.
 125|         decor_rng = random.Random(derive_seed(self.seed, floor) ^ 0x517EC1A1)
 126|         self._place_special_rooms(decor_rng, level, level.start_room,
 127|                                   level.stairs_room)
 128|         self._clear_torch_overlaps(level)
 129|         self._fill_prop_grid(level)
 130|         return level
```

`_generate_once(self, floor: int, zone, rng: random.Random, compact: float=1.0) -> Level | None`

```python
 216|     def _generate_once(self, floor: int, zone, rng: random.Random,
 217|                        compact: float = 1.0) -> Level | None:
 218|         tiles = [[WALL for _ in range(WIDTH)] for _ in range(HEIGHT)]
 219|         # Special floor modifiers, rolled once per floor on their own stream so
 220|         # the base layout of a seed never shifts because of them:
 221|         #   * 10% lush: far more water, algae, vines and waterfalls
 222|         #   * 5% oversized: rooms 1.5-2x larger
 223|         # The healing well (2%) is rolled separately in ``_place_well``.
 224|         mod_rng = random.Random(derive_seed(self.seed, floor) ^ 0x9E3779B9)
 225|         lush = mod_rng.random() < 0.10
 226|         room_scale = mod_rng.uniform(1.5, 2.0) if mod_rng.random() < 0.05 else 1.0
 227|         prison = zone.key == "prison"
 228|         boss_key = boss_for(floor)
 229|         # Boss-free floors carry the scaled room count (1.25-1.50x the zone
 230|         # base); a boss floor trades rooms for one big, colonnaded arena.
 231|         target_rooms = round(zone.room_count * 0.75) if boss_key else \
 232|             room_count_target(zone, self.seed, floor)
 233|         rooms = self._carve_rooms(rng, tiles, target_rooms, room_scale, prison,
 234|                                   boss=boss_key is not None, compact=compact)
 235|         if len(rooms) < 4:
 236|             return None
 237| 
 238|         start_room = rooms[0]
 239|         arena_room = max(rooms, key=lambda r: abs(r.center[0] - start_room.center[0]) +
 240|                                                   abs(r.center[1] - start_room.center[1]))
 241|         stairs_room = arena_room if boss_key else rooms[-1]
 242|         if stairs_room is start_room:
 243|             stairs_room = rooms[-1]
 244|         if boss_key:
 245|             # Widen the boss room into a proper arena before anything else is
 246|             # placed: open ground, room for pillars and a real fight instead
 247|             # of a crowded normal chamber.
 248|             self._expand_arena(tiles, rooms, stairs_room)
 249|             # A boss hall has a hard minimum size: expand it further (only
 250|             # masonry becomes floor) so two staircases and the boss always fit.
 251|             min_w, min_h = BOSS_ARENA_MIN.get(boss_key, (15, 11))
 252|             self._enforce_room_min(tiles, stairs_room, min_w, min_h,
 253|                                    avoid=start_room)
 254| 
 255|         # corridors connect each room to the previous one
 256|         for index in range(1, len(rooms)):
 257|             self._carve_corridor(rng, tiles, rooms[index - 1].center, rooms[index].center)
 258|         # extra loop corridor for less linear maps (the prison keeps its open
 259|         # halls instead: fewer, wider corridors and fewer pinch points)
 260|         if len(rooms) > 5 and not prison:
 261|             self._carve_corridor(rng, tiles, rooms[1].center, rooms[-2].center)
 262| 
 263|         # One leaf per doorway: a wide passage never gets a door, and two
 264|         # leaves never stand side by side.
 265|         self._place_doors(rng, tiles, rooms)
 266|         self._place_pillars(rng, tiles, rooms, start_room, stairs_room)
 267|         if boss_key:
 268|             self._place_arena_cover(rng, tiles, stairs_room)
 269|         self._place_water(rng, tiles, rooms, zone, start_room, stairs_room, lush)
 270|         if zone.has_lava:
 271|             self._place_lava(rng, tiles, rooms, start_room, stairs_room)
 272|         # A boss arena is fought on solid ground: no chasm is carved on a
 273|         # mini-boss floor at all, so the hero can never be dropped into the
 274|         # void by a slam while the fight is still on.
 275|         if not boss_key:
 276|             self._place_chasms(rng, tiles, rooms, zone, start_room, stairs_room)
 277| 
 278|         up_x, up_y = start_room.center
 279|         up_stairs = ((up_x + 0.5) * TILE, (up_y + 0.5) * TILE)
 280|         # Spawn beside the up-stairs so the two markers never overlap.
 281|         start = up_stairs
 282|         for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1)):
 283|             cx, cy = (up_x + ox + 0.5) * TILE, (up_y + oy + 0.5) * TILE
 284|             if 0 <= up_y + oy < len(tiles) and 0 <= up_x + ox < len(tiles[0]) \
 285|                     and tiles[up_y + oy][up_x + ox] == FLOOR:
 286|                 start = (cx, cy)
 287|                 break
 288|         stairs = ((stairs_room.center[0] + 0.5) * TILE, (stairs_room.center[1] + 0.5) * TILE)
 289|         level = Level(floor, zone, tiles, rooms, start, stairs, self.seed * 1000 + floor)
 290|         level.stairs_up = up_stairs
 291|         level.stairs_room = stairs_room
 292|         level.start_room = start_room
 293|         level.lush = lush
 294|         level.room_scale = room_scale
 295|         level.small_torches = prison
 296|         level.boss_floor = boss_key is not None
 297|         # The merchant chamber is carved before monsters and props exist, so it
 298|         # is always an empty, reachable room glued to the up-stairs chamber.
 299|         if level.floor in (6, 11, 16, 21):
 300|             self._carve_shop_room(rng, level)
 301| 
 302|         if not self._connected(level, level.start, level.stairs):
 303|             return None
 304| 
 305|         self._place_torches(rng, level, rooms)
 306|         self._populate(level, rng, floor, zone, start_room, stairs_room, arena_room)
 307|         self._place_traps(level, rng, floor, start_room)
 308|         if boss_key:
 309|             self._place_boss_arena(rng, level, boss_key, stairs_room)
 310|             # The boss comes last: the arena's rubble, pylons and lava are all
 311|             # placed first, so the spawn search can pick a truly free patch.
 312|             self._place_boss(level, boss_key, stairs_room, floor)
 313|         self._place_loot(level, rng, zone, start_room)
 314|         self._place_props(rng, level, zone, start_room, stairs_room)
 315|         self._place_barricades(rng, level, start_room, stairs_room)
 316|         self._place_cave_mushrooms(rng, level, start_room, stairs_room)
 317|         # Dwarven city dressing (carpets, statues, broken walls, library) and
 318|         # the tall vegetation used by the stealth rule.
 319|         self._place_dwarven_city(rng, level, start_room, stairs_room)
 320|         self._place_vegetation(rng, level, start_room, stairs_room)
 321|         if not self._connected(level, level.start, level.stairs):
 322|             # A statue must never be the reason the stairs become unreachable:
 323|             # the city keeps its dressing, the route keeps its guarantee.
 324|             for tx, ty in level.statues:
 325|                 level.tiles[ty][tx] = FLOOR
 326|             level.statues.clear()
 327|         self._place_vault(rng, level, start_room, stairs_room)
 328|         self._place_well(rng, level, start_room, stairs_room)
 329|         self._place_hanging_skeletons(rng, level)
 330|         self._carve_diamond_vault(rng, level)
 331|         self._place_shop(rng, level, zone, start_room, level.shop_room)
 332|         self._seal_shop_entrance(level)
 333|         self._place_demon_spawner(rng, level, zone)
 334|         # Doorways come from several systems (corridor pinches, the merchant
 335|         # room, the diamond vault).  Any leaf that ended up without masonry
 336|         # jambs becomes an open archway, so no door ever stands free in the
 337|         # open with a frame that looks turned 90 degrees.
 338|         self._reframe_doors(level)
 339|         level.update_fov(level.start[0], level.start[1], radius=10, force=True)
 340|         return level
```

`_carve_rooms(self, rng: random.Random, tiles, target: int, scale: float=1.0, open_halls: bool=False, boss: bool=False, compact: float=1.0) -> list[Room]`

```python
 343|     def _carve_rooms(self, rng: random.Random, tiles, target: int,
 344|                      scale: float = 1.0, open_halls: bool = False,
 345|                      boss: bool = False, compact: float = 1.0) -> list[Room]:
 346|         """Carve ``target`` rooms; ``compact`` shrinks them to fit the count."""
 347|         rooms: list[Room] = []
 348|         attempts = target * 40
 349|         while attempts > 0 and len(rooms) < target:
 350|             attempts -= 1
 351|             if boss:
 352|                 # Wide, airy halls: the arena is one of these.
 353|                 w = int(rng.randint(11, 16) * scale)
 354|                 h = int(rng.randint(9, 13) * scale)
 355|             else:
 356|                 w = int(rng.randint(6, 11) * scale)
 357|                 h = int(rng.randint(5, 9) * scale)
 358|             if open_halls:
 359|                 # Prison halls are wider and less cramped than sewer tunnels.
 360|                 w = max(w, 8)
 361|                 h = max(h, 7)
 362|             if not boss:
 363|                 # Packed floors keep every room at the 6x5 working minimum:
 364|                 # water, lava, traps and props all need the inner ring.
 365|                 w = max(6, int(round(w * compact)))
 366|                 h = max(5, int(round(h * compact)))
 367|             w = max(4, min(w, WIDTH - 6))
 368|             h = max(4, min(h, HEIGHT - 6))
 369|             x = rng.randint(2, WIDTH - w - 3)
 370|             y = rng.randint(2, HEIGHT - h - 3)
 371|             candidate = Room(x, y, w, h)
 372|             margin = 2 if compact >= 0.99 else 1
 373|             if any(self._overlaps(candidate, other, margin=margin) for other in rooms):
 374|                 continue
 375|             for ty in range(y, y + h):
 376|                 for tx in range(x, x + w):
 377|                     tiles[ty][tx] = FLOOR
 378|             rooms.append(candidate)
 379|         return rooms
```

`_place_barricades(self, rng: random.Random, level: Level, start_room: Room, stairs_room: Room) -> None`

```python
1522|     def _place_barricades(self, rng: random.Random, level: Level,
1523|                           start_room: Room, stairs_room: Room) -> None:
1524|         """Three-tile-wide openings get columns / plank barricades.
1525| 
1526|         Wide room mouths are not fitted with a door: a pair of props closes the
1527|         edges visually while the middle tile stays walkable, so a barricade is
1528|         scenery and never a wall.
1529|         """
1530|         for room in level.rooms:
1531|             if room in (start_room, stairs_room, level.shop_room) or room.w < 7 or room.h < 6:
1532|                 continue
1533|             if rng.random() > 0.45:
1534|                 continue
1535|             side = rng.choice(("top", "bottom", "left", "right"))
1536|             if side in ("top", "bottom"):
1537|                 ty = room.y if side == "top" else room.y + room.h - 1
1538|                 tx0 = rng.randint(room.x + 1, max(room.x + 1, room.x + room.w - 4))
1539|                 tiles = [(tx0 + i, ty) for i in range(3)]
1540|             else:
1541|                 tx = room.x if side == "left" else room.x + room.w - 1
1542|                 ty0 = rng.randint(room.y + 1, max(room.y + 1, room.y + room.h - 4))
1543|                 tiles = [(tx, ty0 + i) for i in range(3)]
1544|             if any(level.tile(tx, ty) != FLOOR for tx, ty in tiles):
1545|                 continue
1546|             if any((tx, ty) in level.torch_tiles for tx, ty in tiles):
1547|                 continue
1548|             if any(self._near_stairs(level, (tx + 0.5) * TILE,
1549|                                      (ty + 0.5) * TILE) for tx, ty in tiles):
1550|                 continue
1551|             for tx, ty in (tiles[0], tiles[-1]):
1552|                 kind = "barricade" if rng.random() < 0.65 else "stone_column"
1553|                 level.barricades.append((tx, ty, kind,
1554|                                          rng.uniform(0.85, 1.1)))
```


Az SPD terem-inicializálás és szobatípus-súlyok (`RegularLevel.java`, `StandardRoom.java`):

```java
   58| import com.shatteredpixel.shatteredpixeldungeon.levels.builders.Builder;
   59| import com.shatteredpixel.shatteredpixeldungeon.levels.builders.FigureEightBuilder;
   60| import com.shatteredpixel.shatteredpixeldungeon.levels.builders.LoopBuilder;
   62| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.Room;
   63| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.secret.SecretRoom;
   64| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.special.MagicalFireRoom;
   65| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.special.PitRoom;
   66| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.special.SacrificeRoom;
   67| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.special.ShopRoom;
   68| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.special.SpecialRoom;
   69| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.special.StatueRoom;
   70| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.standard.StandardRoom;
   71| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.standard.entrance.EntranceRoom;
   72| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.standard.exit.ExitRoom;
   97| 	protected ArrayList<Room> rooms;
   99| 	protected Builder builder;
  101| 	protected Room roomEntrance;
  102| 	protected Room roomExit;
  107| 		builder = builder();
  117| 			rooms = builder.build((ArrayList<Room>)initRooms.clone());
  118| 		} while (rooms == null);
  120| 		return painter().paint(this, rooms);
  126| 		initRooms.add ( roomEntrance = EntranceRoom.createEntrance());
  127| 		initRooms.add( roomExit = ExitRoom.createExit());
  129| 		//force max standard rooms and multiple by 1.5x for large levels
  130| 		int standards = standardRooms(feeling == Feeling.LARGE);
  131| 		if (feeling == Feeling.LARGE){
  146| 		//force max special rooms and add one more for large levels
  147| 		int specials = specialRooms(feeling == Feeling.LARGE);
  148| 		if (feeling == Feeling.LARGE){
  149| 			specials++;
  152| 		for (int i = 0; i < specials; i++) {
  154| 			if (s instanceof PitRoom) specials++;
  158| 		int secrets = SecretRoom.secretsForFloor(Dungeon.depth);
  159| 		//one additional secret for secret levels
  160| 		if (feeling == Feeling.SECRETS) secrets++;
  161| 		for (int i = 0; i < secrets; i++) {
  172| 	protected int specialRooms(boolean forceMax){
  176| 	protected Builder builder(){
  178| 			return new LoopBuilder()
  183| 			return new FigureEightBuilder()
  213| 		if (feeling == Feeling.LARGE){
  225| 		for (Room room : rooms) {
  226| 			if (room instanceof StandardRoom) {
  227| 				for (int i = 0; i < ((StandardRoom) room).mobSpawnWeight(); i++) {
  228| 					stdRooms.add(room);
  242| 		//doors within the entrance room are ignored for this walk, but doors on the edge are not
  243| 		for (int y = roomEntrance.top+1; y < roomEntrance.bottom; y++){
  244| 			for (int x = roomEntrance.left+1; x < roomEntrance.right; x++){
  257| 			Room roomToSpawn;
  262| 			roomToSpawn = stdRoomIter.next();
  266| 				mob.pos = pointToCell(roomToSpawn.random());
  272| 					|| !roomToSpawn.canPlaceCharacter(cellToPoint(mob.pos), this)
  282| 				//chance to add a second mob to this room, except on floor 1
  288| 						mob.pos = pointToCell(roomToSpawn.random());
  294| 							|| !roomToSpawn.canPlaceCharacter(cellToPoint(mob.pos), this)
  329| 			Room room = randomRoom( StandardRoom.class );
  330| 			if (room == null || room == roomEntrance) {
  334| 			cell = pointToCell(room.random(1));
  340| 					&& room.canPlaceCharacter(cellToPoint(cell), this)
  360| 			Room room = Random.element( rooms );
  361| 			if (room == null) {
  365| 			ArrayList<Point> points = room.charPlaceablePoints(this);
  382| 		if (feeling == Feeling.LARGE){
  481| 				if (feeling == Feeling.LARGE){
  528| 		//cached rations try to drop in a special room on floors 2/4/7, to a max of 2/3
  541| 						valid = cell != -1 && !(room(cell) instanceof SecretRoom)
  542| 								&& !(room(cell) instanceof ShopRoom)
  569| 			//a total of 6 pages drop randomly, the rest are specially dropped or are given at the start
  655| 								&& !(room(h.pos) instanceof SpecialRoom)
  703| 	public ArrayList<Room> rooms() {
  704| 		return new ArrayList<>(rooms);
  708| 		Random.shuffle( rooms );
  709| 		return room( type );
  712| 	public Room room (Class<?extends Room> type){
  713| 		for (Room r : rooms) {
  722| 	public Room room( int pos ) {
  723| 		for (Room room : rooms) {
  724| 			if (room.inside( cellToPoint(pos) )) {
  725| 				return room;
  736| 	protected int randomDropCell( Class<?extends Room> roomType ) {
  739| 			Room room = randomRoom( roomType );
  740| 			if (room == null){
  743| 			if (room != roomEntrance) {
  744| 				int pos = pointToCell(room.random());
  748| 						&& room.canPlaceItem(cellToPoint(pos), this)
  771| 			for (Room room : rooms) {
  772| 				if (room instanceof PitRoom) {
  774| 					for (Point p : room.getPoints()){
  794| 		//A room is considered not explored if:
  803| 				missedRooms.add(room(h.pos));
  807| 						missedRooms.add(room(h.pos));
  818| 					missedRooms.add(room(MagicalFireRoom.class));
  820| 					missedRooms.add(room(SacrificeRoom.class));
  829| 					missedRooms.add(room(StatueRoom.class)); //use room the statue came from
  831| 					missedRooms.add(room(m.pos));
  839| 				//we use adjacent cells to find the room this is connected to
  840| 				// we ignore connection rooms and prefer rooms already missed
  841| 				// note that if the tile borders two non-connection rooms, it only counts one
  844| 					if (room(i+j) != null){
  846| 							candidate = room(i+j);
  857| 		//There are unused crystal keys for this room (only one crystal key room can be on each floor)
  861| 				for (Room r : rooms()){
  871| 		//score is reduced by 50%/30%/20% for each room missed
  872| 		// at 3 rooms missed this gives a score of 0 for the floor.
  874| 		// where a single missed room gave a score of 0.
  890| 		bundle.put( "rooms", rooms );
  898| 		rooms = new ArrayList<>( (Collection<Room>) ((Collection<?>) bundle.getCollection( "rooms" )) );
  899| 		for (Room r : rooms) {
  902| 				roomEntrance = r;
  904| 				roomExit = r;
```

```java
   82| 		int ordinal = Random.chances(probs);
  169| 	private static float[][] chances = new float[27][];
  171| 		chances[1] =  new float[]{16,8,8,4,4,   0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  1,0,1,0,1,0,1,1,0,0};
  172| 		chances[2] =  new float[]{16,8,8,4,4,   0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  173| 		chances[4] =  chances[3] = chances[2];
  174| 		chances[5] =  new float[]{16,8,8,4,0,   0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  0,0,0,0,0,0,0,0,0,0};
  176| 		chances[6] =  new float[]{0,0,0,0,0, 10,10,10,5,5, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  177| 		chances[10] = chances[9] = chances[8] = chances[7] = chances[6];
  179| 		chances[11] = new float[]{0,0,0,0,0, 0,0,0,0,0, 16,8,8,4,4,   0,0,0,0,0, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  180| 		chances[15] = chances[14] = chances[13] = chances[12] = chances[11];
  182| 		chances[16] = new float[]{0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 10,10,10,5,5, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  183| 		chances[20] = chances[19] = chances[18] = chances[17] = chances[16];
  185| 		chances[21] = new float[]{0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 10,10,10,5,5,  1,1,1,1,1,1,1,1,1,1};
  186| 		chances[26] = chances[25] = chances[24] = chances[23] = chances[22] = chances[21];
  190| 	public static StandardRoom createRoom(){
  191| 		return Reflection.newInstance(rooms.get(Random.chances(chances[Dungeon.depth])));
```

```java
   83| 	private static final ArrayList<Class<? extends SpecialRoom>> EQUIP_SPECIALS = new ArrayList<>( Arrays.asList(
   90| 	private static final ArrayList<Class<? extends SpecialRoom>> CONSUMABLE_SPECIALS = new ArrayList<>( Arrays.asList(
   97| 	public static final ArrayList<Class<? extends SpecialRoom>> CRYSTAL_KEY_SPECIALS = new ArrayList<>( Arrays.asList(
  114| 		ArrayList<Class<?extends Room>> runEquipSpecials = (ArrayList<Class<?extends Room>>)EQUIP_SPECIALS.clone();
  115| 		ArrayList<Class<?extends Room>> runConsSpecials = (ArrayList<Class<?extends Room>>)CONSUMABLE_SPECIALS.clone();
  131| 	public static void initForFloor(){
  143| 		if (CRYSTAL_KEY_SPECIALS.contains(type)){
  144| 			floorSpecials.removeAll(CRYSTAL_KEY_SPECIALS);
  158| 	public static SpecialRoom createRoom(){
```


### 5.3. Szakadékok és esés


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Elhelyezés | `CHASM_BLOBS = {"sewers": (2,4), "prison": (1,2), "caves": (7,11), "dwarven": (2,3), "hell": (3,5), "final": (0,0)}`; blobméret `rng.randint(2, 4)`; lépésenként `rng.choice((-1,0,1))`; csak `FLOOR`/`WATER` csempe lesz `CHASM`; főnök-arénán (`boss_floor`) nincs szakadék | `Chasm` feature (177 sor); `WeakFloorRoom` → `fallIntoPit`; `PitRoom` |
| Hős esése | `CHASM` csempére lépve esés a következő szintre | `heroFall`: `InterlevelScene.Mode.FALL`; `heroLand`: `FeatherBuff`, `Cripple.DURATION`, `Bleeding.set(round(hero.HT / (6 + 6*HP/HT)))`, `hero.damage(max(HP/2, NormalIntRange(HP/2, HT/4)))` (a komment szerint 66% HP-nál 50% vérzéses halál, 25% alatt azonnali halálveszély) |
| Szörny esése | szörnyek nem lépnek szakadékra (A* tiltás), nem ugorhatnak át | `mobFall` külön eset |
| Átlós szakadék | `_direction_clear`: átlós lépés tiltva, ha bármelyik sarok `CHASM` | `PathFinder` szomszédság-szabály |

`_place_chasms(self, rng: random.Random, tiles, rooms: list[Room], zone, start_room: Room, stairs_room: Room) -> None`

```python
 908|     def _place_chasms(self, rng: random.Random, tiles, rooms: list[Room], zone,
 909|                       start_room: Room, stairs_room: Room) -> None:
 910|         low, high = self.CHASM_BLOBS.get(zone.key, (1, 2))
 911|         if high <= 0:
 912|             return
 913|         candidates = [room for room in rooms
 914|                       if room is not start_room and room is not stairs_room]
 915|         if not candidates:
 916|             return
 917|         count = rng.randint(low, high)
 918|         for _ in range(count):
 919|             room = rng.choice(candidates)
 920|             if room.w < 5 or room.h < 5:
 921|                 continue
 922|             cx = rng.randint(room.x + 2, room.x + room.w - 3)
 923|             cy = rng.randint(room.y + 2, room.y + room.h - 3)
 924|             size = rng.randint(2, 4)
 925|             for _step in range(size):
 926|                 if tiles[cy][cx] in (FLOOR, WATER):
 927|                     tiles[cy][cx] = CHASM
 928|                 cx = max(room.x + 1, min(room.x + room.w - 2, cx + rng.choice((-1, 0, 1))))
 929|                 cy = max(room.y + 1, min(room.y + room.h - 2, cy + rng.choice((-1, 0, 1))))
```

```java
   27| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Bleeding;
   29| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Cripple;
   57| 	public static void heroJump( final Hero hero ) {
   99| 	public static void heroFall( int pos ) {
  103| 		Sample.INSTANCE.play( Assets.Sounds.FALLING );
  109| 			InterlevelScene.mode = InterlevelScene.Mode.FALL;
  131| 	public static void heroLand() {
  146| 		Buff.prolong( hero, Cripple.class, Cripple.DURATION );
  150| 		Buff.affect( hero, Bleeding.class).set( Math.round(hero.HT / (6f + (6f*(hero.HP/(float)hero.HT)))), Chasm.class);
  151| 		hero.damage( Math.max( hero.HP / 2, Random.NormalIntRange( hero.HP / 2, hero.HT / 4 )), new Chasm() );
  154| 	public static void mobFall( Mob mob ) {
  171| 			heroLand();
```

```java
  60| 			@Override
  61| 			public void call() {
  62| 				GameScene.show(
  63| 						new WndOptions( new Image(Dungeon.level.tilesTex(), 176, 16, 16, 16),
  64| 								Messages.get(Chasm.class, "chasm"),
  65| 								Messages.get(Chasm.class, "jump"),
  66| 								Messages.get(Chasm.class, "yes"),
  67| 								Messages.get(Chasm.class, "no") ) {
  68| 
  69| 							private float elapsed = 0f;
  70| 
  71| 							@Override
  72| 							public synchronized void update() {
  73| 								super.update();
  74| 								elapsed += Game.elapsed;
  75| 							}
  76| 
  77| 							@Override
  78| 							public void hide() {
  79| 								if (elapsed > 0.2f){
  80| 									super.hide();
  81| 								}
  82| 							}
  83| 
  84| 							@Override
  85| 							protected void onSelect( int index ) {
  86| 								if (index == 0 && elapsed > 0.2f) {
  87| 									if (Dungeon.hero.pos == heroPos) {
  88| 										jumpConfirmed = true;
  89| 										hero.resume();
  90| 									}
  91| 								}
  92| 							}
  93| 						}
  94| 				);
  95| 			}
  96| 		});
  97| 	}
  98| 	
  99| 	public static void heroFall( int pos ) {
 100| 		
 101| 		jumpConfirmed = false;
 102| 				
 103| 		Sample.INSTANCE.play( Assets.Sounds.FALLING );
 104| 
 105| 		Level.beforeTransition();
 106| 
 107| 		if (Dungeon.hero.isAlive()) {
 108| 			Dungeon.hero.interrupt();
 109| 			InterlevelScene.mode = InterlevelScene.Mode.FALL;
 110| 			if (Dungeon.level instanceof RegularLevel &&
 111| 						((RegularLevel)Dungeon.level).room( pos ) instanceof WeakFloorRoom){
 112| 				InterlevelScene.fallIntoPit = true;
 113| 				Notes.remove(Notes.Landmark.DISTANT_WELL);
 114| 			} else {
 115| 				InterlevelScene.fallIntoPit = false;
 116| 			}
 117| 			Game.switchScene( InterlevelScene.class );
 118| 		} else {
 119| 			Dungeon.hero.sprite.visible = false;
 120| 		}
 121| 	}
 122| 
 123| 	@Override
 124| 	public void onDeath() {
 125| 		Badges.validateDeathFromFalling();
 126| 
 127| 		Dungeon.fail( Chasm.class );
 128| 		GLog.n( Messages.get(Chasm.class, "ondeath") );
 129| 	}
 130| 
 131| 	public static void heroLand() {
 132| 		
 133| 		Hero hero = Dungeon.hero;
 134| 		
 135| 		ElixirOfFeatherFall.FeatherBuff b = hero.buff(ElixirOfFeatherFall.FeatherBuff.class);
 136| 		
 137| 		if (b != null){
 138| 			hero.sprite.emitter().burst( Speck.factory( Speck.JET ), 20);
 139| 			b.processFall();
 140| 			return;
 141| 		}
 142| 		
 143| 		PixelScene.shake( 4, 1f );
 144| 
 145| 		Dungeon.level.occupyCell(hero );
 146| 		Buff.prolong( hero, Cripple.class, Cripple.DURATION );
 147| 
 148| 		//The lower the hero's HP, the more bleed and the less upfront damage.
 149| 		//Hero has a 50% chance to bleed out at 66% HP, and begins to risk instant-death at 25%
 150| 		Buff.affect( hero, Bleeding.class).set( Math.round(hero.HT / (6f + (6f*(hero.HP/(float)hero.HT)))), Chasm.class);
 151| 		hero.damage( Math.max( hero.HP / 2, Random.NormalIntRange( hero.HP / 2, hero.HT / 4 )), new Chasm() );
 152| 	}
 153| 
 154| 	public static void mobFall( Mob mob ) {
 155| 		if (mob.isAlive()) {
 156| 			Buff.prolong(mob, Trap.HazardAssistTracker.class, Trap.HazardAssistTracker.DURATION);
 157| 			mob.die( Chasm.class );
 158| 		}
 159| 		
 160| 		if (mob.sprite != null) ((MobSprite)mob.sprite).fall();
```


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

`_carve_diamond_vault(self, rng: random.Random, level: Level) -> None`

```python
 950|     def _carve_diamond_vault(self, rng: random.Random, level: Level) -> None:
 951|         """A diamond-locked treasure room, rarer than the floor-key chest.
 952| 
 953|         The vault is a real room with a normal (unlocked) door, so the hero who
 954|         falls into it can always walk out.  The diamond chest waits inside; the
 955|         diamond key is hidden in a bone heap in a *different* room, far from
 956|         both this chest and the floor-key chest.  The combo is rolled at half
 957|         the frequency of the guaranteed floor-key chest.
 958|         """
 959|         if level.zone.key == "final":
 960|             return
 961|         if rng.random() >= 0.5:
 962|             return
 963|         start = level.start_room
 964|         anchor = start.center
 965|         mid_x, mid_y = anchor
 966|         # The vault is a sealed chamber one tile away from the up-stairs room:
 967|         # the single masonry gap between the two becomes its only door.  That
 968|         # door has walls on both perpendicular sides, so it is a real hinged
 969|         # doorway and never a plank floating in a wide carved arch.  Because
 970|         # the corridor is not carved, the room cannot be entered from outside;
 971|         # a 10% chasm fall is the only way in, and the door is the way out.
 972|         options = []
 973|         leaky_options = []
 974|         for w, h in ((7, 6), (6, 6), (6, 5), (5, 5)):
 975|             y = min(max(mid_y - h // 2, 2), HEIGHT - h - 3)
 976|             x = min(max(mid_x - w // 2, 2), WIDTH - w - 3)
 977|             sides = (
 978|                 (Room(start.x + start.w + 1, y, w, h),
 979|                  (start.x + start.w, min(max(mid_y, y), y + h - 1))),
 980|                 (Room(start.x - 1 - w, y, w, h),
 981|                  (start.x - 1, min(max(mid_y, y), y + h - 1))),
 982|                 (Room(x, start.y + start.h + 1, w, h),
 983|                  (min(max(mid_x, x), x + w - 1), start.y + start.h)),
 984|                 (Room(x, start.y - 1 - h, w, h),
 985|                  (min(max(mid_x, x), x + w - 1), start.y - 1)),
 986|             )
 987|             for candidate, door in sides:
 988|                 if candidate.x < 2 or candidate.y < 2 or \
 989|                         candidate.x + candidate.w > WIDTH - 2 or \
 990|                         candidate.y + candidate.h > HEIGHT - 2:
 991|                     continue
 992|                 if any(self._overlaps(candidate, other, margin=0)
 993|                        for other in level.rooms):
 994|                     continue
 995|                 # The whole seam between the vault and the up-stairs room must
 996|                 # still be masonry, otherwise a corridor has already opened the
 997|                 # chamber and the "sealed vault" would leak.  Only then is the
 998|                 # one gap tile converted into its hinged door.
 999|                 if candidate.x >= start.x + start.w:
1000|                     seam = [(candidate.x - 1, y) for y in range(
1001|                         max(candidate.y, start.y),
1002|                         min(candidate.y + candidate.h, start.y + start.h))]
1003|                 elif candidate.x + candidate.w <= start.x:
1004|                     seam = [(candidate.x + candidate.w, y) for y in range(
1005|                         max(candidate.y, start.y),
1006|                         min(candidate.y + candidate.h, start.y + start.h))]
1007|                 elif candidate.y >= start.y + start.h:
1008|                     seam = [(x, candidate.y - 1) for x in range(
1009|                         max(candidate.x, start.x),
1010|                         min(candidate.x + candidate.w, start.x + start.w))]
1011|                 elif candidate.y + candidate.h <= start.y:
1012|                     seam = [(x, candidate.y + candidate.h) for x in range(
1013|                         max(candidate.x, start.x),
1014|                         min(candidate.x + candidate.w, start.x + start.w))]
1015|                 else:
1016|                     continue
1017|                 leaks = sum(1 for tx, ty in seam
1018|                             if level.tile(tx, ty) != WALL)
1019|                 if leaks:
1020|                     leaky_options.append((leaks, w * h, candidate, door, seam))
1021|                     continue
1022|                 options.append((w * h, candidate, door))
1023|         if not options and leaky_options:
1024|             # No pristine seam: pick the seam with the fewest corridor leaks
1025|             # and brick those few tiles up.  The vault stays sealed and its
1026|             # door is genuine; the generator retries if that cut a route.
1027|             leaky_options.sort(key=lambda entry: (entry[0], -entry[1]))
1028|             _leaks, _area, room, door_spot, seam = leaky_options[0]
1029|             for tx, ty in seam:
1030|                 level.tiles[ty][tx] = WALL
1031|         elif not options:
1032|             room = self._free_room_spot(level.rooms, 6, 5, anchor)
1033|             if room is None:
1034|                 return
1035|             door_spot = None
1036|         else:
1037|             options.sort(key=lambda entry: -entry[0])
1038|             _area, room, door_spot = options[0]
1039|         for ty in range(room.y, room.y + room.h):
1040|             for tx in range(room.x, room.x + room.w):
1041|                 level.tiles[ty][tx] = FLOOR
1042|         level.rooms.append(room)
1043|         level.diamond_room = room
1044|         if door_spot is not None:
1045|             door_spot = self._gap_door(level, start, room, door_spot)
1046|             level.tiles[door_spot[1]][door_spot[0]] = DOOR
1047|         else:
1048|             # Lone pocket: cut a straight one-tile exit tunnel until it meets
1049|             # existing floor, with the vault's own door at the mouth.  That
1050|             # guarantees a fallen hero can always walk out (never a trap) and
1051|             # only ever adds floor, so the stairs stay reachable.
1052|             door_spot = self._vault_exit(level, room)
1053|             if door_spot is not None:
1054|                 level.tiles[door_spot[1]][door_spot[0]] = DOOR
1055| 
1056|         chest_spot = self._free_spot(level, room, 12, rng)
1057|         if chest_spot is None:
1058|             chest_spot = ((room.x + 1.5) * TILE, (room.y + 1.5) * TILE)
1059|         # Richer than the floor-key chest: two Scrolls of Upgrade, a Potion of
1060|         # Strength, premium healing and a deep-tier gear piece.
1061|         table = GEAR_POOLS.get(level.zone.key, GEAR_POOLS["sewers"])
1062|         loot = ["greater_heal", "greater_heal", "upgrade_scroll",
1063|                 "upgrade_scroll", "strength_potion",
1064|                 gear_drop(rng.choice(table), rng, level.floor)]
1065|         chest = Chest(x=chest_spot[0], y=chest_spot[1], loot=loot,
1066|                       gold=max(80, rng.randint(55, 95) * max(1, level.floor // 3)),
1067|                       locked=False, diamond_locked=True, generated=True)
1068|         level.chests.append(chest)
1069|         level.diamond_chest_index = len(level.chests) - 1
1070| 
1071|         # The diamond key is deliberately *not* in the vault: it waits in a
1072|         # bone heap in another room, as far from this chest and from the
1073|         # floor-key chest as the layout allows.
1074|         # Anchor on the *locked* floor-key chest, not merely the first chest in
1075|         # the list (random unlocked chests are placed earlier).
1076|         floor_chest = next((c for c in level.chests
1077|                             if c is not chest and getattr(c, "locked", False)),
1078|                            None)
1079|         anchors = [(chest.x / TILE, chest.y / TILE)]
1080|         if floor_chest is not None:
1081|             anchors.append((floor_chest.x / TILE, floor_chest.y / TILE))
1082|         candidates = [candidate for candidate in level.rooms
1083|                       if candidate is not room and candidate is not level.start_room
1084|                       and candidate is not level.shop_room]
1085|         if not candidates:
1086|             candidates = [candidate for candidate in level.rooms if candidate is not room]
1087|         pile_spot = None
1088|         if candidates:
1089|             def separation(candidate: Room) -> float:
1090|                 cx, cy = candidate.center
1091|                 return min(math.hypot(cx - ax, cy - ay) for ax, ay in anchors)
1092|             key_room = max(candidates, key=separation)
1093|             pile_spot = self._free_spot(level, key_room, 10, rng)
1094|             if pile_spot is None:
1095|                 pile_spot = ((key_room.center[0] + 0.5) * TILE,
1096|                              (key_room.center[1] + 0.5) * TILE)
1097|         if pile_spot is None:
1098|             pile_spot = level.nearest_walkable(
1099|                 level.start[0], level.start[1], rng=rng)
1100|         level.bone_piles.append(BonePile(x=pile_spot[0], y=pile_spot[1],
1101|                                           gold=rng.randint(10, 24),
1102|                                           special_key="diamond_key"))
1103|         for tx, ty in ((room.x, room.y + 1), (room.x + room.w - 1, room.y + room.h - 2)):
1104|             level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
1105|             level.torch_tiles.add((tx, ty))
```

`_place_torches(rng: random.Random, level: Level, rooms: list[Room]) -> None`

```python
1132|     def _place_torches(rng: random.Random, level: Level, rooms: list[Room]) -> None:
1133|         prison = getattr(level.zone, "key", "") == "prison"
1134|         for room in rooms:
1135|             for _ in range(rng.randint(1, 2) if prison else rng.randint(1, 3)):
1136|                 side = rng.choice(("top", "bottom", "left", "right"))
1137|                 if side == "top":
1138|                     tx, ty = rng.randint(room.x, room.x + room.w - 1), room.y
1139|                 elif side == "bottom":
1140|                     tx, ty = rng.randint(room.x, room.x + room.w - 1), room.y + room.h - 1
1141|                 elif side == "left":
1142|                     tx, ty = room.x, rng.randint(room.y, room.y + room.h - 1)
1143|                 else:
1144|                     tx, ty = room.x + room.w - 1, rng.randint(room.y, room.y + room.h - 1)
1145|                 if level.tile(tx, ty) == FLOOR and not DungeonGenerator._near_stairs(
1146|                         level, (tx + 0.5) * TILE, (ty + 0.5) * TILE) \
1147|                         and not DungeonGenerator._decorated_tile(level, tx, ty):
1148|                     level.torches.append(((tx + 0.5) * TILE, (ty + 0.5) * TILE))
1149|                     level.torch_tiles.add((tx, ty))
```

`_place_cave_mushrooms(self, rng: random.Random, level: Level, start_room: Room, stairs_room: Room) -> None`

```python
1556|     def _place_cave_mushrooms(self, rng: random.Random, level: Level,
1557|                               start_room: Room, stairs_room: Room) -> None:
1558|         """Cave corners grow 3-10 mushrooms per block, never in a diagonal line.
1559| 
1560|         The block count is kept on the level: standing on a dense (8+) cluster
1561|         gives the hero a 20% chance to stay unnoticed by a monster.
1562|         """
1563|         if level.zone.key != "caves":
1564|             return
1565|         for room in level.rooms:
1566|             if room in (start_room, stairs_room, level.shop_room) or room.w < 5 or room.h < 5:
1567|                 continue
1568|             corners = [
1569|                 (room.x + 1, room.y + 1),
1570|                 (room.x + room.w - 2, room.y + 1),
1571|                 (room.x + 1, room.y + room.h - 2),
1572|                 (room.x + room.w - 2, room.y + room.h - 2),
1573|             ]
1574|             rng.shuffle(corners)
1575|             for tx, ty in corners[:rng.randint(2, 3)]:
1576|                 if level.tile(tx, ty) != FLOOR:
1577|                     continue
1578|                 if (tx, ty) in {(bx, by) for bx, by, _count in level.mushroom_blocks}:
1579|                     continue
1580|                 if (tx, ty) in level.torch_tiles:
1581|                     continue
1582|                 if self._near_stairs(level, (tx + 0.5) * TILE, (ty + 0.5) * TILE):
1583|                     continue
1584|                 level.mushroom_blocks.append((tx, ty, rng.randint(3, 10)))
```

`_place_demon_spawner(self, rng: random.Random, level: Level, zone) -> None`

```python
1110|     def _place_demon_spawner(self, rng: random.Random, level: Level, zone) -> None:
1111|         """Hell floors: one chamber with a red portal that keeps birthing
1112|         blood demons (one every 30-45 s, up to a sane cap)."""
1113|         if zone.key != "hell":
1114|             return
1115|         rooms = [room for room in level.rooms
1116|                  if room is not level.start_room and room is not level.stairs_room
1117|                  and room is not level.shop_room]
1118|         if not rooms:
1119|             rooms = [room for room in level.rooms if room is not level.start_room
1120|                      and room is not level.shop_room]
1121|         if not rooms:
1122|             return
1123|         room = max(rooms, key=lambda r: r.w * r.h)
1124|         spot = self._free_spot(level, room, 14, rng)
1125|         if spot is None:
1126|             spot = ((room.center[0] + 0.5) * TILE, (room.center[1] + 0.5) * TILE)
1127|         level.demon_spawn_room = room
1128|         level.demon_portal = spot
1129|         level.demon_spawn_timer = 12.0
```


## 6. XP, szintlépés, ölés-számláló és kasztok


### 6.1. XP-táblázat és szintlépés


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Maximum szint | `MAX_LEVEL = 30` | `Hero.MAX_LEVEL = 30` |
| Következő szint XP-igénye | `LEVEL_XP_PER_LEVEL = tuple(5 + level*5 for level in range(1, 30))`, azaz 10, 15, …, 155; kumulált `LEVEL_XP` tábla | `Hero.maxExp(lvl) = 5 + lvl * 5` |
| Ellenség XP | fix `ENEMY_XP` tábla, szorzó nélkül (pl. rat 1, gnoll 2, crab 3, piranha 3, skeleton 5, dm200 8, bat 9, succubus 12, scorpio 14, mimic 5) | `Mob.EXP` konstans (pl. Succubus 12, Tengu 20, Yog-Dzewa 50, YogFist 5, Piranha 0) |
| Yog-Dzewa | **0 XP**, nincs kulcsa az `ENEMY_XP`-ben | `EXP = 50` |
| Ölés-számláló | minden legyőzött ellenségnél `total_kills += 1` (`kills` property) | nincs ilyen számláló |
| Szintlépés-effekt | 5 ágú sárga csillag, 2 mp (`game/core/combat_engine.py` 233. sor körül) | ⟨SPD-nek nincs ilyen effektje⟩ |
| Kensai bónusz-pont | `2` pont a maszktól + `1` pont a 10/15/20/25/30. szinten (`PROFICIENCY_LEVEL_STEPS`), azonnali felugró ablakkal, kötelező elköltéssel | – (nincs Kensai alkaszt; SPD-ben „Kensai” csak Duelist altípusként létezik, más mechanikával) |

A saját szintlépés és az ölés-számláló (`game/core/player.py`, `game/core/combat_engine.py`):

```python
   28|     PROFICIENCY_LEVEL_STEPS,
  111|         self.total_kills = 0
 1150|     def gain_xp(self, amount: int, roller: DiceRoller, log=None) -> bool:
 1167|             if self.is_kensai and self.level in PROFICIENCY_LEVEL_STEPS:
```

```python
  233|         # Level-up stars: a big yellow five-pointed star that rises from the
  235|         self.level_up_fx: list[dict] = []
  264|     def kills(self) -> int:
  266|         return int(getattr(self.player, "total_kills", 0))
  269|     def kills(self, value: int) -> None:
  270|         self.player.total_kills = int(value)
  322|         self._update_level_up_fx(dt)
  341|         walkable surface and cancels a windup that started out of bounds.
  390|     def start_ankh_rain(self, x: float, y: float, duration: float = 3.0) -> None:
  415|     def _update_level_up_fx(self, dt: float) -> None:
  416|         for effect in list(self.level_up_fx):
  419|                 self.level_up_fx.remove(effect)
  421|     def spawn_level_up_star(self, entity=None) -> dict:
  422|         """Start the level-up star at the hero's centre (visual only)."""
  426|         self.level_up_fx.append(effect)
  427|         if len(self.level_up_fx) > 6:
  428|             del self.level_up_fx[:-6]
  432|         """Give the hero XP and play the star when a new level is reached."""
  435|             self.spawn_level_up_star(self.player)
  496|         # A fresh weapon starts with its full hit budget; the same exact item
  842|         starts the windup.  The actual effect resolves in ``_resolve_ability``.
 1812|             # Blindness never stacks: a second hit does not restart the timer.
 2751|         only starts a new one after its previous skeleton has died.  While the
 3071|             rooms = [room for room in level.rooms if room is not level.start_room]
```


```java
  199| 	public static final int MAX_LEVEL = 30;
  233| 	public int exp = 0;
  296| 	private static final String EXPERIENCE	= "exp";
  315| 		bundle.put( EXPERIENCE, exp );
  326| 		exp = bundle.getInt( EXPERIENCE );
  348| 		info.exp = bundle.getInt( EXPERIENCE );
 1967| 	public void earnExp( int exp, Class source ) {
 1969| 		//xp granted by ascension challenge is only for on-exp gain effects
 1971| 			this.exp += exp;
 1973| 		float percent = exp/(float)maxExp();
 2015| 		while (this.exp >= maxExp()) {
 2016| 			this.exp -= maxExp();
 2023| 			if (lvl < MAX_LEVEL) {
 2037| 				this.exp = 0;
 2067| 	public int maxExp() {
 2068| 		return maxExp( lvl );
 2071| 	public static int maxExp( int lvl ){
```


### 6.2. Kasztok és alkasztok


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Alapkasztok | 4: harcos, koborlo, varazslo, zsivany (`HERO_CLASSES`, `CLASS_ORDER`, `DEFAULT_CLASS = "harcos"`) | 6: Warrior, Mage, Rogue, Huntress, Duelist, Cleric (`HeroClass`) |
| Alkasztok | 2, csak a harcosból: `gladiator`, `kensai` (`SUBCLASSES`, `parent = "harcos"`) | `HeroSubClass`: Gladiator, Berserker, Kensai, Freerunner, Assassin, Sniper, Warden, Warlock, Battlemage, Champion, Monk, Priest stb. |
| Alkaszt-választás | Tengu-maszk (10. szint, fix drop); végleges választás; füst-effekt; azonnali frissítés inventory-ban, bal oldali kiírásban és mentésben | `TengusMask.choose(HeroSubClass way)` → `Talent.initSubclassTalents(curUser)`, `GLog.p(Messages.get(this, "used"))` |
| Gladiátor kombó | `COMBO_STEP = 3`, `COMBO_TIMEOUT = 7.5` mp, 7 kombó (cleave, clobber, slam, parry, shockwave, crush, execution), `1..7` gombok, `..X` számláló, 3 sikeres ütésenként új kombó | nincs 7,5 mp-es kombórendszer |
| Kensai | páncél/sisak tiltva (`AC = 0`), piros `X` és figyelmeztetés, 2 pont a maszktól + 1 pont a 10/15/20/25/30. szinten, `Kezdő`..`Nagymester` rangok, kötelező azonnali elköltés | `Kensai` alkaszt más mechanikával (fegyver-tulajdonságok, talentek) |
| Kai képesség | `10 mp` aktív, `75 mp` CD, `windup = 0.10`, vörös `KAI!!!` felirat, vörös fegyverizzás, fegyver felső sebzéshatára | nincs `Kai` képesség |
| Képességek | `ABILITIES` 13 képesség; `CLASS_ABILITIES` kasztonként | kaszt-specifikus talentek és tárgyak |

A saját kaszt- és alkaszt-definíciók (`game/data/classes.py`, `game/data/items.py`, `game/core/player.py`):

```python
    1| """Playable hero classes.
    3| All class numbers live here as data so the main menu, the save file and the
    4| player object stay in sync.  The class only changes the starting character:
    5| the AD&D style rules (THAC0, AC, saves, criticals) remain shared.
    6| """
    8| from __future__ import annotations
   10| from dataclasses import dataclass, field
   13| @dataclass(frozen=True)
   14| class HeroClass:
   15|     key: str
   16|     name: str
   17|     title: str
   18|     description: str
   19|     stats: dict[str, int]
   20|     max_hp: int
   21|     thac0: int
   22|     weapon: str
   23|     armor: str
   24|     shield: str | None
   25|     weapons: tuple[str, ...]
   26|     abilities: tuple[str, ...] = ()
   27|     inventory: dict[str, int] = field(default_factory=dict)
   28|     helm: str | None = None
   29|     color: tuple[int, int, int] = (198, 176, 140)
   30|     accent: tuple[int, int, int] = (122, 92, 52)
   31|     portrait: tuple[int, int, int] = (54, 44, 34)
   32|     # A Tengu-maszkból lett alkaszt (Gladiátor / Kensai) a Harcos modelljét,
   33|     # portréját és hangját használja, de saját nevet és képességeket kap.
   34|     parent: str | None = None
   37| HERO_CLASSES: dict[str, HeroClass] = {
   38|     "harcos": HeroClass(
   39|         key="harcos",
   40|         name="Harcos",
   41|         title="A Pajzs Fala",
   42|         description=(
   43|             "Erős, páncélozott közelharcos. Sok életerő, jó THAC0 és sorozatos "
   44|             "kardcsapások. Kezdő felszerelés: ősi kard, láncing, szarvas sisak "
   45|             "és sárkánypajzs."
   46|         ),
   47|         stats={"STR": 17, "DEX": 13, "CON": 16, "INT": 9, "WIS": 10, "CHA": 10},
   48|         max_hp=48,
   49|         thac0=19,
   50|         weapon="sword",
   51|         armor="chain",
   52|         shield="buckler",
   53|         helm="horned_helmet",
   54|         weapons=("sword", "dagger"),
   55|         abilities=("power_strike", "shield_bash", "battle_cry"),
   56|         inventory={"heal_potion": 3, "holy_water": 1},
   57|         color=(205, 186, 148),
   58|         accent=(142, 54, 40),
   59|         portrait=(48, 40, 34),
   60|     ),
   61|     "koborlo": HeroClass(
   62|         key="koborlo",
   63|         name="Kóborló",
   64|         title="A Vadon Vándora",
   65|         description=(
   66|             "Fürge, kitartó felfedező. Kiegyensúlyozott statisztikák, gyors tőr "
   67|             "és jó mentődobások. Kezdő felszerelés: mérgezett tőr, bőrvért, kis pajzs."
   68|         ),
   69|         stats={"STR": 14, "DEX": 17, "CON": 14, "INT": 10, "WIS": 13, "CHA": 11},
   70|         max_hp=38,
   71|         thac0=19,
   72|         weapon="poisoned_dagger",
   73|         armor="leather",
   74|         shield="buckler",
   75|         weapons=("poisoned_dagger", "bow", "dagger"),
   76|         abilities=("aimed_shot", "snare_trap", "hunters_mark"),
   77|         inventory={"heal_potion": 3, "antidote": 2, "holy_water": 1},
   78|         color=(158, 178, 132),
   79|         accent=(74, 96, 58),
   80|         portrait=(38, 44, 32),
   81|     ),
   82|     "varazslo": HeroClass(
   83|         key="varazslo",
   84|         name="Varázsló",
   85|         title="A Szem Tanítványa",
   86|         description=(
   87|             "Törékeny, de halálos távoli mágus. Kevés HP, gyenge THAC0, viszont a "
   88|             "szikra-pálca távolról sebez. Kezdő felszerelés: pálca, vándorköpeny."
   89|         ),
   90|         stats={"STR": 9, "DEX": 14, "CON": 12, "INT": 17, "WIS": 13, "CHA": 11},
   91|         max_hp=26,
   92|         thac0=20,
   93|         weapon="wand",
   94|         armor="robes",
   95|         shield=None,
   96|         weapons=("wand", "dagger"),
   97|         abilities=("arcane_missile", "frost_nova", "chain_lightning"),
   98|         inventory={"heal_potion": 2, "greater_heal": 1, "ward_draught": 1},
   99|         color=(168, 146, 206),
  100|         accent=(96, 68, 156),
  101|         portrait=(40, 34, 54),
  102|     ),
  103|     "zsivany": HeroClass(
  104|         key="zsivany",
  105|         name="Zsivány",
  106|         title="Az Árnyak Pengéje",
  107|         description=(
  108|             "Villámgyors, ravasz és törékeny. Kiváló ÜGY, gyors támadások, sok "
  109|             "használati tárgy. Kezdő felszerelés: mérgezett tőr és bőrvért."
  110|         ),
  111|         stats={"STR": 11, "DEX": 18, "CON": 12, "INT": 12, "WIS": 10, "CHA": 14},
  112|         max_hp=32,
  113|         thac0=20,
  114|         weapon="poisoned_dagger",
  115|         armor="leather",
  116|         shield=None,
  117|         weapons=("poisoned_dagger", "dagger"),
  118|         abilities=("backstab", "smoke_bomb", "shadow_step"),
  119|         inventory={"heal_potion": 2, "antidote": 2, "holy_water": 1},
  120|         color=(158, 148, 126),
  121|         accent=(84, 76, 54),
  122|         portrait=(36, 34, 30),
  123|     ),
  124| }
  126| DEFAULT_CLASS = "harcos"
  127| CLASS_ORDER = ("harcos", "koborlo", "varazslo", "zsivany")
  130| # A Tengu maszkjával választható Harcos-alkasztok.  A kasztválasztó menüben
  131| # nem jelennek meg: az alaprendszer pontosan 4 kasztot tart.
  132| SUBCLASSES: dict[str, HeroClass] = {
  133|     "gladiator": HeroClass(
  134|         key="gladiator",
  135|         name="Gladiátor",
  136|         title="Az Aréna Bajnoka",
  137|         description=(
  138|             "A Harcos arénákban edzett útja. Minden találat kombót épít; "
  139|             "3 ütésenként új kombó nyílik (1-7), és 7,5 mp alatt kell újabb "
  140|             "találat, különben a kombó elvész."
  141|         ),
  142|         stats={"STR": 17, "DEX": 13, "CON": 16, "INT": 9, "WIS": 10, "CHA": 10},
  143|         max_hp=48,
  144|         thac0=19,
  145|         weapon="sword",
  146|         armor="chain",
  147|         shield="buckler",
  148|         helm="horned_helmet",
  149|         weapons=("sword", "dagger"),
  150|         abilities=("power_strike", "shield_bash", "battle_cry"),
  151|         inventory={"heal_potion": 3, "holy_water": 1},
  152|         color=(205, 186, 148),
  153|         accent=(142, 54, 40),
  154|         portrait=(48, 40, 34),
  155|         parent="harcos",
  156|     ),
  157|     "kensai": HeroClass(
  158|         key="kensai",
  159|         name="Kensai",
  160|         title="A Penge Mestere",
  161|         description=(
  162|             "A Harcos penge útja. Nem viselhet páncélt és sisakot (AC 0), "
  163|             "helyette fegyver-járatosságot gyűjt, és a Kai képességgel "
  164|             "vörösen izzó, legnagyobb sebzésű csapásokat mér."
  165|         ),
  166|         stats={"STR": 17, "DEX": 13, "CON": 16, "INT": 9, "WIS": 10, "CHA": 10},
  167|         max_hp=48,
  168|         thac0=19,
  169|         weapon="sword",
  170|         armor="",
  171|         shield="buckler",
  172|         helm=None,
  173|         weapons=("sword", "dagger"),
  174|         abilities=("kai", "shield_bash", "battle_cry"),
  175|         inventory={"heal_potion": 3, "holy_water": 1},
  176|         color=(205, 186, 148),
  177|         accent=(126, 42, 42),
  178|         portrait=(48, 36, 34),
  179|         parent="harcos",
  180|     ),
  181| }
  183| SUBCLASS_KEYS = tuple(SUBCLASSES)
  186| def hero_class(key: str | None) -> HeroClass:
  187|     """Return a class by key (base class or subclass), else the fighter."""
  188|     if key and key in HERO_CLASSES:
  189|         return HERO_CLASSES[key]
  190|     if key and key in SUBCLASSES:
  191|         return SUBCLASSES[key]
  192|     return HERO_CLASSES[DEFAULT_CLASS]
  195| def is_subclass(key: str | None) -> bool:
  196|     return bool(key) and key in SUBCLASSES
  199| def base_class_key(key: str | None) -> str:
  200|     """The base class a subclass came from (or the key itself)."""
  201|     entry = SUBCLASSES.get(key or "")
  202|     if entry is not None:
  203|         return entry.parent or DEFAULT_CLASS
  204|     return key if key in HERO_CLASSES else DEFAULT_CLASS
```

```python
 540| 
 541| 
 542| # ---------------------------------------------------------------------------
 543| # Weapon proficiency categories (Kensai).  Every weapon in ``WEAPONS`` belongs
 544| # to exactly one category; the category groups weapons the way Baldur's Gate
 545| # groups proficiency slots, and an unmapped key lands in "other".
 546| # ---------------------------------------------------------------------------
 547| PROFICIENCY_MAX = 5
 548| PROFICIENCY_CATEGORIES: tuple[tuple[str, str], ...] = (
 549|     ("dagger", "Tőr"),
 550|     ("short_sword", "Rövid kard"),
 551|     ("long_sword", "Hosszú kard"),
 552|     ("two_handed_sword", "Kétkezes kard"),
 553|     ("blunt", "Hajnalcsillag / buzogány / kalapács"),
 554|     ("axe", "Csatabárd / fejsze"),
 555|     ("polearm", "Lándzsa / rúdfegyver"),
 556|     ("bow", "Íj / számszeríj"),
 557|     ("thrown", "Dobófegyver"),
 558|     ("whip", "Ostor"),
 559|     ("other", "Egyéb fegyver"),
 560| )
 561| PROFICIENCY_NAMES: dict[str, str] = dict(PROFICIENCY_CATEGORIES)
 562| # Rank names shown instead of bonus percentages (index = invested points).
 563| PROFICIENCY_RANKS: tuple[str, ...] = (
 564|     "Kezdő", "Tanonc", "Gyakorlott", "Haladó", "Mester", "Nagymester",
 565| )
 566| # Character levels that grant one extra proficiency point (after the mask).
 567| PROFICIENCY_LEVEL_STEPS: tuple[int, ...] = (10, 15, 20, 25, 30)
 568| 
 569| 
 570| def proficiency_rank(level: int) -> str:
 571|     """Hungarian rank name for 0..5 invested proficiency points."""
 572|     index = max(0, min(PROFICIENCY_MAX, int(level)))
 573|     return PROFICIENCY_RANKS[index]
 574| 
 575| _PROFICIENCY_MEMBERS: dict[str, tuple[str, ...]] = {
```

```python
   1| """Gladiator combo system (Tengu-mask Harcos path).
   2| 
   3| The Gladiator builds a combo counter with every landed melee hit.  Each
   4| successful hit refreshes a 7.5 second window; if the window runs out the
   5| counter drops to zero.  Every third stack opens the next combo, and using a
   6| combo resets the counter.  Combos are bound to the 1-7 shortcut keys/slots.
   7| """
   8| 
   9| from __future__ import annotations
  10| 
  11| import math
  12| 
  13| from game.config import TILE
  14| from game.core.status import make_effect
  15| 
  16| COMBO_STEP = 3
  17| COMBO_TIMEOUT = 7.5
  18| 
  19| # (key, name, description, color) - index 0 is the "1" shortcut.
  20| COMBO_DEFS: tuple[tuple[str, str, str, tuple[int, int, int]], ...] = (
  21|     ("cleave", "Hasítás", "Minden közeli ellenfélre csap (2 csempe).", (226, 170, 90)),
  22|     ("clobber", "Súlyos ütés", "+4 sebzés és 1,2 mp kábítás.", (224, 132, 84)),
  23|     ("slam", "Földre sújtás", "+6 sebzés és 2 mp kábítás.", (210, 110, 70)),
  24|     ("parry", "Hárítás", "-3 AC 6 mp-re, és +2 sebzésű vágás.", (120, 190, 226)),
  25|     ("shockwave", "Lökéshullám", "3 csempén belül mindenkit sebez és lassít.", (160, 150, 236)),
  26|     ("crush", "Zúzás", "Garantált kritikus csapás, +4 sebzés.", (232, 92, 76)),
  27|     ("execution", "Kivégzés", "Garantált kritikus, +12 sebzés.", (244, 64, 64)),
  28| )
  29| 
  30| COMBO_COUNT = len(COMBO_DEFS)
  31| 
  32| 
  33| def unlocked_combos(stacks: int) -> int:
  34|     """How many combos are open at this combo counter value (0-7)."""
  35|     return max(0, min(COMBO_COUNT, int(stacks) // COMBO_STEP))
  36| 
  37| 
  38| def combo_ready(player, index: int) -> bool:
  39|     if player is None or not getattr(player, "is_gladiator", False):
  40|         return False
  41|     return 0 <= index < unlocked_combos(int(getattr(player, "combo_stacks", 0)))
  42| 
  43| 
  44| def _enemies_within(engine, player, radius_tiles: float):
  45|     found = []
  46|     for entity in engine.all_entities():
  47|         if not getattr(entity, "alive", False) or entity.team == player.team:
  48|             continue
  49|         distance = math.hypot(entity.x - player.x, entity.y - player.y)
  50|         if distance <= radius_tiles * TILE + entity.radius:
  51|             found.append((distance, entity))
  52|     found.sort(key=lambda pair: pair[0])
  53|     return [entity for _distance, entity in found]
  54| 
  55| 
  56| def perform_combo(engine, index: int) -> bool:
  57|     """Execute combo ``index`` (0-6).  Returns True when it landed."""
  58|     player = engine.player
  59|     if player is None or not player.alive or player.pending is not None:
  60|         return False
  61|     if player.statuses.stunned or not getattr(player, "is_gladiator", False):
  62|         return False
  63|     if not (0 <= index < COMBO_COUNT):
  64|         return False
  65|     unlocked = unlocked_combos(player.combo_stacks)
  66|     if index >= unlocked:
  67|         need = COMBO_STEP * (index + 1)
  68|         engine.log.add(
  69|             f"{COMBO_DEFS[index][1]}: még {need - player.combo_stacks} találat "
  70|             f"kell a megnyitásához (..{player.combo_stacks}).", "combat")
  71|         return False
  72| 
  73|     key, name, _description, color = COMBO_DEFS[index]
  74|     style = player.attack_style()
  75|     targets = _enemies_within(engine, player, max(2.0, style.reach))
  76|     if not targets:
  77|         engine.log.add(f"{name}: nincs ellenfél a közelben.", "combat")
  78|         return False
  79| 
  80|     if key == "cleave":
  81|         hit = 0
  82|         for enemy in _enemies_within(engine, player, 2.0):
  83|             engine._melee_attack(player, enemy, style, label=name)
  84|             hit += 1
  85|         engine.log.add(f"{name}: {hit} ellenfélre csapva.", "combat")
  86|     elif key == "clobber":
  87|         target = targets[0]
  88|         engine._melee_attack(player, target, style, label=name, bonus_damage=4)
  89|         if target.alive:
  90|             engine.try_status(target, "stun", dc=14, stat="CON", duration=1.2)
```


A Kensai és Kai részletei (`game/core/player.py`, `game/data/abilities.py`, `game/core/combat_engine.py`):

`ac_eff(self) -> int`

```python
 361|     def ac_eff(self) -> int:
 362|         # A Kensai wears no armour and no helmet: AC is always exactly 0.
 363|         if self.is_kensai:
 364|             return 0
 365|         parts = self.ac_parts()
 366|         return effective_ac(
 367|             parts["base"],
 368|             parts["armor"] + parts["helm"] + parts["shield"]
 369|             + parts["misc"] + parts["gear"] + parts.get("proficiency", 0),
 370|             -parts["dex"],
 371|             parts["status"],
 372|         )
```

`proficiency_bonus(self, key: str | None=None) -> dict[str, int]`

```python
 396|     def proficiency_bonus(self, key: str | None = None) -> dict[str, int]:
 397|         return proficiency_bonuses(self.proficiency_level(key))
```

```python
    3| Every hero class has its own three abilities with their own names, cooldowns,
   35|     cooldown: float
   43|     status_duration: float = 1.2
   61|                      "kritikus. 6 mp cooldown."),
   62|         cooldown=6.0, windup=0.38, dice=(2, 8, 0), reach=2.0,
   69|                      "12 mp cooldown."),
   70|         cooldown=12.0, windup=0.30, dice=(1, 6, 2), reach=1.9,
   72|         status_duration=1.2, duration=6.0, ac_bonus=2,
   77|         description="Csatakiáltás: +2 támadás és sebzés, -1 AC 12 mp-re. 18 mp cooldown.",
   78|         cooldown=18.0, windup=0.25, status_key="battle_cry",
   79|         status_duration=12.0, ac_bonus=1, color=(232, 186, 104),
   81|     "kai": Ability(
   82|         key="kai", name="Kai", icon="kai", kind="buff",
   84|                      "a fegyvered sebzésének felső határát adja le. 75 mp cooldown."),
   85|         cooldown=75.0, windup=0.10, status_key="kai",
   86|         status_duration=10.0, color=(222, 44, 44),
   92|                      "10 csempe. 5 mp cooldown."),
   93|         cooldown=5.0, windup=0.35, dice=(2, 6, 2), reach=10.0,
  100|                      "2,5 mp gyökér a körben. 10 mp cooldown."),
  101|         cooldown=10.0, windup=0.25, dice=(1, 4, 0), reach=9.0, radius=1.6,
  102|         duration=1.0, status_key="root", status_duration=2.5,
  108|                      "eltalálni) és minden találat +4 sebzést kap. 14 mp cooldown."),
  109|         cooldown=14.0, windup=0.30, reach=10.0, status_key="marked",
  110|         status_duration=15.0, color=(238, 158, 84),
  116|                      "11 csempe, soha nem téveszt. 3,5 mp cooldown."),
  117|         cooldown=3.5, windup=0.40, dice=(2, 6, 2), reach=11.0,
  124|                      "és 1,2 mp gyökér. 9 mp cooldown."),
  125|         cooldown=9.0, windup=0.45, dice=(2, 6, 2), radius=3.4,
  126|         scale="INT", scale_mult=1, status_key="slow", status_duration=4.0,
  133|                      "sikerével fél sebzés. 11 mp cooldown."),
  134|         cooldown=11.0, windup=0.50, dice=(2, 6, 2), reach=9.5, radius=5.0,
  142|                      "7 mp cooldown."),
  143|         cooldown=7.0, windup=0.20, dice=(3, 6, 0), reach=1.7,
  145|         status_key="bleed", status_duration=4.0, color=(206, 176, 150),
  150|                      "támadás), a zsivány 5 mp-re -2 AC. 14 mp cooldown."),
  151|         cooldown=14.0, windup=0.20, radius=3.2, status_key="blind",
  152|         status_duration=5.0, duration=5.0, ac_bonus=2, color=(150, 150, 158),
  156|         description="Árnyéklépés: legfeljebb 6 csempét lép át a kijelölt irányba. 9 mp cooldown.",
  157|         cooldown=9.0, windup=0.12, reach=6.0, color=(132, 108, 168),
  168|     "kensai": ("kai", "shield_bash", "battle_cry"),
```

```python
 1338|             if getattr(ability, "status_key", None) == "kai":
 1339|                 # Kensai Kai: red "KAI!!!" shout, burning weapon, max damage.
 1340|                 self.log.add(f"KAI!!! A fegyvered vörösen izzik "
 1342|                 self.add_floating(attacker.x, attacker.y - 34, "KAI!!!",
 1583|         kai_active = bool(getattr(attacker, "is_player", False)
 1584|                           and not style.ranged and attacker.statuses.has("kai"))
 1585|         if kai_active:
 1594|             self.log.add(f"KAI: {final} sebzés (felső határ) -", "damage")
```


Az SPD Tengu-maszk és kasztrendszer:

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.items;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Assets;
  25| import com.shatteredpixel.shatteredpixeldungeon.Badges;
  26| import com.shatteredpixel.shatteredpixeldungeon.actors.Actor;
  27| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Buff;
  28| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Preparation;
  29| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
  30| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.HeroSubClass;
  31| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Talent;
  32| import com.shatteredpixel.shatteredpixeldungeon.effects.Speck;
  33| import com.shatteredpixel.shatteredpixeldungeon.journal.Catalog;
  34| import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
  35| import com.shatteredpixel.shatteredpixeldungeon.scenes.GameScene;
  36| import com.shatteredpixel.shatteredpixeldungeon.sprites.ItemSpriteSheet;
  37| import com.shatteredpixel.shatteredpixeldungeon.utils.GLog;
  38| import com.shatteredpixel.shatteredpixeldungeon.windows.WndChooseSubclass;
  39| import com.watabou.noosa.audio.Sample;
  40| import com.watabou.noosa.particles.Emitter;
  41| 
  42| import java.util.ArrayList;
  43| 
  44| public class TengusMask extends Item {
  45| 	
  46| 	private static final String AC_WEAR	= "WEAR";
  47| 	
  48| 	{
  49| 		stackable = false;
  50| 		image = ItemSpriteSheet.MASK;
  51| 
  52| 		defaultAction = AC_WEAR;
  53| 
  54| 		unique = true;
  55| 	}
  56| 	
  57| 	@Override
  58| 	public ArrayList<String> actions( Hero hero ) {
  59| 		ArrayList<String> actions = super.actions( hero );
  60| 		actions.add( AC_WEAR );
  61| 		return actions;
  62| 	}
  63| 	
  64| 	@Override
  65| 	public void execute( Hero hero, String action ) {
  66| 
  67| 		super.execute( hero, action );
  68| 
  69| 		if (action.equals( AC_WEAR )) {
  70| 			
  71| 			curUser = hero;
  72| 
  73| 			GameScene.show( new WndChooseSubclass( this, hero ) );
  74| 			
  75| 		}
  76| 	}
  77| 	
  78| 	@Override
  79| 	public boolean doPickUp(Hero hero, int pos) {
  80| 		Badges.validateMastery();
  81| 		return super.doPickUp( hero, pos );
  82| 	}
  83| 	
  84| 	@Override
  85| 	public boolean isUpgradable() {
  86| 		return false;
  87| 	}
  88| 	
  89| 	@Override
  90| 	public boolean isIdentified() {
  91| 		return true;
  92| 	}
  93| 	
  94| 	public void choose( HeroSubClass way ) {
  95| 		
  96| 		detach( curUser.belongings.backpack );
  97| 		Catalog.countUse( getClass() );
  98| 		
  99| 		curUser.spend( Actor.TICK );
 100| 		curUser.busy();
 101| 		
 102| 		curUser.subClass = way;
 103| 		Talent.initSubclassTalents(curUser);
 104| 
 105| 		if (way == HeroSubClass.ASSASSIN && curUser.invisible > 0){
 106| 			Buff.affect(curUser, Preparation.class);
 107| 		}
 108| 		
 109| 		curUser.sprite.operate( curUser.pos );
 110| 		Sample.INSTANCE.play( Assets.Sounds.MASTERY );
 111| 		
 112| 		Emitter e = curUser.sprite.centerEmitter();
 113| 		e.pos(e.x-2, e.y-6, 4, 4);
 114| 		e.start(Speck.factory(Speck.MASK), 0.05f, 20);
 115| 		GLog.p( Messages.get(this, "used"));
 116| 		
 117| 	}
 118| }
 119| 
```

```java
   75| import com.shatteredpixel.shatteredpixeldungeon.items.weapon.melee.MagesStaff;
   85| public enum HeroClass {
  121| 				initWarrior( hero );
  125| 				initMage( hero );
  129| 				initRogue( hero );
  133| 				initHuntress( hero );
  137| 				initDuelist( hero );
  141| 				initCleric( hero );
  174| 	private static void initWarrior( Hero hero ) {
  190| 	private static void initMage( Hero hero ) {
  191| 		MagesStaff staff;
  193| 		staff = new MagesStaff(new WandOfMagicMissile());
  204| 	private static void initRogue( Hero hero ) {
  221| 	private static void initHuntress( Hero hero ) {
  233| 	private static void initDuelist( Hero hero ) {
  239| 		spikes.quantity(2).identify().collect(); //set quantity is 3, but Duelist starts with 2
  248| 	private static void initCleric( Hero hero ) {
```


### 6.3. Ölés-számláló és szintlépési effekt


| Elem | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Ölés-számláló | `total_kills`, minden ellenségnél +1 (`kills` property, `combat_engine.py`) | nincs |
| Szintlépési csillag | 5 ágú sárga csillag, 2 mp | nincs |

```python
 228|         self.heal_beams: list[dict] = []
 229|         self.bone_rituals: list[dict] = []
 230|         # Curse smoke: black puffs drawn into the hero, white puffs rising
 231|         # after the curse is broken.  Purely visual, ticked with the engine.
 232|         self.curse_fx: list[dict] = []
 233|         # Level-up stars: a big yellow five-pointed star that rises from the
 234|         # hero's centre, spins slowly and fades out over two seconds.
 235|         self.level_up_fx: list[dict] = []
 236|         # Expanding dust rings for earthquake attacks (pure visual).
 237|         self.quakes: list[dict] = []
 238|         # Thrown harmful draughts leave a lingering patch on the floor: a
 239|         # pool of fire, a stunning gas or a toxic cloud, each of them hurting
 240|         # every creature (the hero included) standing inside it.
 241|         self.ground_effects: list[dict] = []
 242|         # Golden rain around an Ankh revival (pure visual).
 243|         self.ankh_rain_timer = 0.0
 244|         self.ankh_rain_pos = (0.0, 0.0)
 245|         # Cached once per tick: the up-stairs room is a safe pocket where
 246|         # ordinary monsters neither enter nor attack (boss floors excepted).
 247|         self._refuge = False
 248|         self.rules = {
 249|             "attack_mode": "thac0",
 250|             "crit_multiplier": 2,
 251|             "nat20_auto_hit": True,
 252|             "nat1_auto_miss": True,
 253|         }
 254|         self.player_dead = False
 255|         self.victory = False
 256|         self.damage_dealt = 0
 257|         self.damage_taken = 0
 258|         self.seed = seed
 259|         # Put the player on the floor list so generic queries see it.
 260|         if player not in level.entities:
 261|             level.entities.append(player)
 262| 
 263|     @property
 264|     def kills(self) -> int:
 265|         """Enemies defeated in the run; stored on the hero so it persists."""
 266|         return int(getattr(self.player, "total_kills", 0))
 267| 
 268|     @kills.setter
 269|     def kills(self, value: int) -> None:
 270|         self.player.total_kills = int(value)
```


## 7. Egyéb rendszerszintű, vizuális és technológiai különbségek


### 7.1. 3D modellek, animáció és vizuális effektusok


| Elem | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Megjelenítés | Pygame + saját 3D renderelő (`game/render3d/`), geometriai modellek | 2D pixel-art sprite-ok és rétegek (libGDX) |
| BG1 Horned Helmet | ≥ 200 lap, kisebb szarvak, látható arc (`horned_helmet_model.py`) | nincs 3D modell; `HornedHelmet` 2D sprite |
| Tengu-maszk | ≥ 150 lap, nem pajzsszerű, jól látható fekete `T` vonal/kivágás; nem jelenik meg a hősön; a hátizsákból használható | `TengusMask` tárgy, `WndChooseSubclass` ablak, `doThrow`/füst |
| Yog-Dzewa | `YOG_MODEL_SCALE = 0.65`, `YOG_HITBOX_RADIUS = 26` illesztett hitbox | `YogDzewa` sprite, `HP = HT = 1000`, `EXP = 50` |
| Fegyverek | dőlésszög (`weapon pitch`), kétkezes fogás és nagyobb méret (`_TWO_HANDED`, `_TWO_HANDED_GRIP`) | 2D fegyver-sprite, nincs kétkezes 3D fogás |
| Szintlépés-effekt | 5 ágú sárga csillag, 2 mp | nincs |
| Füst-effekt | Tengu-maszk használatakor füst, azonnali eltűnés | `TengusMask` `doThrow` / `Speck` effekt |
| Trapek, szörnyek | 3D modellek (`trap_models.py`, `models.py` 206 KB, `_BUILDERS`) | 2D sprite-ok |
| Model-editor | `helper/model_editor.py` → `ShatteredModelEditor.exe`; valós idejű override (`game/render3d/overrides.py`) | nincs ilyen eszköz |
| Preview | `game/render3d/preview.py` | – |

A modell- és renderelési RNG-mentes, ezért itt csak a különbségeket rögzítjük. A méretek a generátor futásakor a fájlméretből ellenőrizhetők (`game/render3d/models.py`, `horned_helmet_model.py`, `succubus_model.py`, `trap_models.py`).

### 7.2. Szerkesztő, override, build, mentés és UI


| Szempont | SBD | SPD 3.3.8 |
| --- | --- | --- |
| Szerkesztő | `ShatteredModelEditor.exe` (PyInstaller), 6 exe a gyökérben (`helper/build_exe.py` `BUILD_TARGETS`), `--build --target all` | nincs |
| Override | `game/render3d/overrides.py`, a szerkesztő által mentett felülírások valós időben alkalmazva | nincs |
| Mentés | titkosított 3 slot (`slotN.sav`), `game/core/save_txt.py`, `SaveError` / `SaveIntegrityError`; `FLOOR_STATE`, `WEAPON_UPGRADES`, `ACTIVE_EFFECTS`; Kensai kényszerítés betöltéskor | `Bundle` alapú mentés (JSON-szerű), `Dungeon` / `Hero` / `Level` szerializáció; `GamesInProgress` |
| UI | Pygame HUD (`game/ui/hud.py`), a bal oldali kiírás azonnal frissül (alkaszt, Kensai pont, kombó) | libGDX `Window` / `Scene` UI (`WndChooseSubclass`, `WndInfoChar` stb.) |
| Beállítások | `DOTEYE_SETTINGS_DIR`, `DOTEYE_SAVE_DIR` (`game/paths.py`) | `SPD-classes` `Preferences` |
| Fájlméret-ellenőrzés | saját forrás 143 Python + 13 szöveges + 246 projektfájl (a 2. riport szerint) | 1887 fájl, 1289 Java, 207 properties (az 1. riport szerint) |
| Korábbi riportok | `docs/SBD_TELJES_FORRASKOD_RIPORT.md` ≥ 10 MB | `docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md` ≥ 20 MB |

### 7.3. Megőrzött követelmények ellenőrzőlistája


Az alábbi korlátok a projektben változatlanul érvényben vannak; a riport nem módosított semmilyen játéklogikát.

| # | Követelmény | Hol teljesül (fájl / szimbólum) | Állapot |
| --- | --- | --- | --- |
| 1 | Pontosan 4 kaszt | `game/data/classes.py` `HERO_CLASSES`, `CLASS_ORDER` | teljesül |
| 2 | Fegyver-/páncélfejlesztés +20-ig | `game/data/items.py` `MAX_UPGRADE = 20` | teljesül |
| 3 | Drop/átokértékek +1..+3 vagy -1..-3 | `UPGRADE_CHANCES`, `MAX_CURSE = 3`, `CURSE_CHANCE = 0.07` | teljesül |
| 4 | Succubus: 3–6 blokk, 10 mp teleport, 33% csábítás 10 mp, csak az adott Succubus közelharci támadása tiltva | `game/core/combat_engine.py` `_update_succubi`, `_succubus_blink_spot`, `SUCCUBUS_*` konstansok | teljesül |
| 5 | Succubus megjelenés: nincs szárny/farok, kék haj, két fehér szem, szürkésebb bőr, fekete ruha, nagy mellek, karok nem mennek a mellek közé | `game/render3d/succubus_model.py` | teljesül |
| 6 | Lövésirány-szabály (senki ne lőjön háttal) | `game/core/combat_engine.py` `aim_in_front`, `begin_attack` | teljesül |
| 7 | AI szakadék-/átlós szakadékblokk és távolsági találatra követés | `_direction_clear`, `_chase_direction`, `_safe_direction` | teljesül |
| 8 | Yog-Dzewa 0.65 skála + illesztett hitbox | `game/config.py` `YOG_MODEL_SCALE = 0.65`, `YOG_HITBOX_RADIUS = 26`; `game/bosses/yog_dzewa.py` | teljesül |
| 9 | Tengu-maszk: ≥ 150 lap, nem pajzs, fekete T, fix drop Tengu halálakor, nem látszik a hősön, hátizsákból használható, végleges Gladiátor/Kensai, füst, azonnali frissítés inventory/bal oldali kiírás/mentés | `game/render3d/models.py` (`_BUILDERS`), `game/bosses/tengu.py`, `game/core/player.py`, `game/core/save_txt.py`, `game/ui/hud.py` | teljesül |
| 10 | Gladiátor: 7,5 mp, `1..7`, `..X`, 3 ütésenkénti kombó | `game/core/gladiator.py` `COMBO_STEP = 3`, `COMBO_TIMEOUT = 7.5`, `COMBO_DEFS` (7) | teljesül |
| 11 | Kensai: AC = 0, piros X, figyelmeztetés, 2 pont maszktól + 1 pont 10/15/20/25/30. szinten, azonnali felugró ablak, kötelező elköltés, rangnevek `Kezdő`..`Nagymester` | `game/core/player.py` `ac_eff`, `PROFICIENCY_LEVEL_STEPS`, `PROFICIENCY_RANKS`; `game/ui/hud.py` `kensai_slots` | teljesül |
| 12 | Kai: 10 mp aktív, 75 mp CD, ikon, `KAI!!!`, vörös izzás, felső sebzéshatár | `game/data/abilities.py` `ABILITIES["kai"]`, `game/core/combat_engine.py` | teljesül |
| 13 | XP-tábla 1→30, ellenség XP, Yog-Dzewa 0 XP | `game/core/dice_and_rules.py` `MAX_LEVEL = 30`, `LEVEL_XP`; `game/data/bestiary.py` `ENEMY_XP` | teljesül |
| 14 | Ölés-számláló +1 minden ellenségnél | `game/core/player.py` `total_kills` | teljesül |
| 15 | Szintlépési 5 ágú sárga csillag (2 mp) | `game/core/combat_engine.py` 233. sor körül | teljesül |
| 16 | BG1 Horned Helmet: ≥ 200 lap, kisebb szarvak, látható arc | `game/render3d/horned_helmet_model.py` | teljesül |
| 17 | Fegyver-dőlésszög, kétkezes fogás/méret | `game/render3d/` (`_TWO_HANDED`, `_TWO_HANDED_GRIP`) | teljesül |
| 18 | Pirája: csak vízen, 1 blokk, nincs szárazra követés, sült hús drop | `game/core/combat_engine.py` `_aquatic_decide`; `game/data/bestiary.py` `piranha` | teljesül |
| 19 | Korábbi SPD-riport ≥ 20 MB | `docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md` | teljesül |
| 20 | Saját riport ≥ 10 MB | `docs/SBD_TELJES_FORRASKOD_RIPORT.md` | teljesül |
| 21 | Szerkesztő/override kompatibilitás | `game/render3d/overrides.py`, `helper/model_editor.py` | teljesül |

### 7.4. Amit ez a riport nem állít


- Nem állítja, hogy a felsorolás matematikailag teljes minden apró kódeltérésre; a rendszerszintű és RNG-szintű különbségek teljes körűek a két forrásfa alapján.
- Nem tartalmaz futásidejű mérést, csak statikus kódelemzést és a korábbi riportok adatait.
- A játékok nem módosultak, és nem készült git commit.

## 8. Generált adattáblák és forrásrészletek


### 8.1. Saját játék — ellenségtábla és XP


| Kulcs | key | name | sprite | hp | ac | thac0 | speed | dice | windup | cooldown | reach | xp | color | damage_type | ranged | projectile_speed | status_key | traits | ai_kind | aggro_range | preferred_range | revive_delay | loot | gold | flat_dr | resist | fire_immune | scale |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rat | rat | Csatorna-patkány | rat | 12 | 9 | 20 | 3.3 | 1d4 | 0.2 | 1.0 | 1.1 | 1 | (120, 100, 80) | physical | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 0.8 |
| slime | slime | Nyálkafolt | slime | 20 | 9 | 20 | 1.5 | 1d6 | 0.45 | 1.5 | 1.2 | 3 | (110, 160, 80) | acid | False | 0.0 | corrosion | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| goblin | goblin | Goblin portyázó | goblin | 18 | 8 | 19 | 2.9 | 1d6+1 | 0.3 | 1.1 | 1.3 | 2 | (140, 150, 90) | physical | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| crawler | crawler | Kígyóféreg | crawler | 22 | 7 | 19 | 2.2 | 1d6 | 0.35 | 1.3 | 1.4 | 3 | (160, 140, 110) | physical | False | 0.0 | poison | ('beast',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| gnoll | gnoll | Gnoll portyázó | gnoll | 26 | 8 | 19 | 2.8 | 1d6+2 | 0.3 | 1.1 | 1.4 | 2 | (152, 124, 84) | physical | False | 0.0 | None | ('beast', 'gnoll') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.02 |
| crab | crab | Óriás rák | crab | 24 | 4 | 20 | 1.9 | 1d6+1 | 0.4 | 1.4 | 1.2 | 3 | (176, 88, 64) | physical | False | 0.0 | None | ('beast', 'shell') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 2 | 0.0 | False | 1.0 |
| ripper | ripper | Hasító démon | ripper | 62 | 8 | 19 | 3.3 | 2d6+2 | 0.25 | 0.9 | 1.2 | 9 | (156, 72, 140) | physical | False | 0.0 | None | ('demon',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | True | 0.95 |
| piranha | piranha | Vérszomjas pirája | piranha | 18 | 9 | 20 | 3.1 | 1d4+1 | 0.18 | 0.8 | 1.0 | 3 | (104, 150, 176) | physical | False | 0.0 | bleed | ('beast', 'aquatic') | melee | 7.0 | 1.2 | 0.0 | ('meat',) | 0 | 0 | 0.0 | False | 0.85 |
| skeleton | skeleton | Csontváz őrjárőr | skeleton | 28 | 7 | 19 | 2.4 | 1d8+1 | 0.35 | 1.2 | 1.4 | 5 | (200, 195, 175) | physical | False | 0.0 | None | ('undead', 'skeleton') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| ghoul_warden | ghoul_warden | Ghoul börtönőr | ghoul | 32 | 6 | 18 | 2.7 | 1d6+2 | 0.25 | 1.0 | 1.3 | 5 | (140, 170, 120) | physical | False | 0.0 | bleed | ('undead', 'ghoul', 'revive') | melee | 7.0 | 1.2 | 8.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| cultist | cultist | Vérkultista | cultist | 22 | 9 | 20 | 2.2 | 1d8+1 | 0.5 | 1.8 | 7.0 | 6 | (170, 70, 90) | fire | True | 360.0 | None | () | ranged | 7.0 | 4.5 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| zombie | zombie | Rothadó fogoly | zombie | 40 | 8 | 20 | 1.3 | 1d8 | 0.5 | 1.5 | 1.3 | 5 | (110, 130, 90) | physical | False | 0.0 | None | ('undead',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| necromancer | necromancer | Nekromanta | necromancer | 36 | 7 | 18 | 1.9 | 2d6 | 0.7 | 2.0 | 7.0 | 6 | (124, 96, 168) | necrotic | True | 320.0 | None | () | ranged | 7.0 | 5.5 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| scorpio | scorpio | Óriás skorpió | scorpio | 52 | 5 | 18 | 3.0 | 1d8+3 | 0.25 | 1.0 | 1.4 | 14 | (160, 116, 62) | physical | False | 0.0 | poison | ('beast', 'shell') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| bat | bat | Barlangi denevér | bat | 16 | 9 | 20 | 4.0 | 1d4+1 | 0.15 | 0.8 | 1.0 | 9 | (120, 100, 140) | physical | False | 0.0 | None | ('beast', 'flying') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| golem | golem | Szikla-gólem | golem | 60 | 4 | 17 | 1.8 | 2d6 | 0.55 | 1.6 | 1.6 | 12 | (140, 130, 115) | physical | False | 0.0 | None | ('construct',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 2 | 0.0 | False | 1.0 |
| spider | spider | Kristálypók | spider | 26 | 7 | 18 | 3.0 | 1d6+1 | 0.25 | 1.0 | 1.4 | 9 | (110, 140, 160) | physical | False | 0.0 | poison | ('beast',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| wraith | wraith | Bányaszellem | wraith | 30 | 6 | 18 | 2.0 | 2d6 | 0.6 | 2.0 | 7.0 | 11 | (120, 170, 200) | necrotic | True | 300.0 | None | ('undead',) | ranged | 7.0 | 5.0 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| evil_eye | evil_eye | Gonosz szem | evil_eye | 46 | 6 | 17 | 2.1 | 2d10 | 0.65 | 1.9 | 7.5 | 13 | (150, 118, 186) | necrotic | True | 330.0 | None | ('aberration',) | ranged | 7.0 | 5.5 | 0.0 | () | 0 | 0 | 0.0 | False | 1.1 |
| dwarf_guard | dwarf_guard | Törp őr | dwarf | 52 | 4 | 16 | 2.6 | 1d10+2 | 0.35 | 1.2 | 1.4 | 11 | (180, 140, 90) | physical | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 1 | 0.0 | False | 1.0 |
| ghoul_dwarf | ghoul_dwarf | Ghoul törp | ghoul_dwarf | 44 | 5 | 16 | 2.8 | 1d8+2 | 0.25 | 1.0 | 1.3 | 11 | (120, 160, 116) | physical | False | 0.0 | bleed | ('undead', 'ghoul', 'revive') | melee | 7.0 | 1.2 | 9.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| dwarf_evoker | dwarf_evoker | Törp idéző | evoker | 38 | 7 | 18 | 2.0 | 2d6+1 | 0.6 | 2.1 | 8.0 | 12 | (170, 130, 190) | fire | True | 380.0 | None | () | ranged | 7.0 | 5.5 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| elemental_fire | elemental_fire | Tűzelementál | elemental_fire | 42 | 6 | 17 | 2.4 | 1d8+2 | 0.3 | 1.1 | 1.4 | 10 | (222, 108, 44) | fire | False | 0.0 | burn | ('elemental',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | True | 1.0 |
| elemental_frost | elemental_frost | Fagyelementál | elemental_frost | 44 | 5 | 17 | 2.2 | 1d8+2 | 0.32 | 1.15 | 1.4 | 10 | (128, 190, 220) | physical | False | 0.0 | slow | ('elemental',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| elemental_shock | elemental_shock | Szikelementál | elemental_shock | 40 | 5 | 17 | 2.8 | 1d8+1 | 0.26 | 1.0 | 1.4 | 10 | (226, 214, 120) | physical | False | 0.0 | stun | ('elemental',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| elemental_chaos | elemental_chaos | Káoszelementál | elemental_chaos | 46 | 4 | 17 | 2.5 | 2d6+1 | 0.35 | 1.2 | 1.4 | 10 | (172, 96, 196) | necrotic | False | 0.0 | confusion | ('elemental',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| demon | demon | Démon harcos | demon | 66 | 3 | 15 | 2.9 | 2d6+2 | 0.3 | 1.1 | 1.4 | 12 | (190, 70, 60) | fire | False | 0.0 | None | ('demon',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | True | 1.0 |
| hellhound | hellhound | Pokolkutya | hellhound | 50 | 5 | 16 | 3.6 | 1d10+1 | 0.25 | 1.0 | 1.3 | 12 | (200, 100, 50) | fire | False | 0.0 | burn | ('beast', 'demon') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | True | 1.0 |
| abyss_mage | abyss_mage | Mélységi mágus | abyss_mage | 44 | 6 | 16 | 2.1 | 2d8 | 0.7 | 2.2 | 8.5 | 12 | (160, 90, 200) | fire | True | 340.0 | None | ('demon',) | ranged | 7.0 | 5.5 | 0.0 | () | 0 | 0 | 0.0 | True | 1.0 |
| succubus | succubus | Succubus | succubus | 66 | 3 | 16 | 3.1 | 2d8+2 | 0.28 | 1.05 | 1.45 | 12 | (202, 86, 132) | physical | False | 0.0 | None | ('demon',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | True | 1.05 |
| blood_demon | blood_demon | Vörös démoni harcos | blood_demon | 74 | 3 | 15 | 3.0 | 2d6+3 | 0.28 | 1.05 | 1.45 | 12 | (206, 48, 44) | fire | False | 0.0 | None | ('demon', 'spawned') | melee | 8.5 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | True | 1.0 |
| dm100 | dm100 | DM-100 | dm100 | 46 | 5 | 18 | 2.0 | 1d8+1 | 0.5 | 1.5 | 1.5 | 6 | (150, 148, 140) | physical | False | 0.0 | None | ('construct',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 3 | 0.0 | False | 0.78 |
| dm200 | dm200 | DM-200 | dm200 | 62 | 4 | 17 | 2.1 | 2d6+1 | 0.45 | 1.4 | 1.5 | 8 | (158, 154, 146) | physical | False | 0.0 | None | ('construct',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 3 | 0.0 | False | 0.86 |
| dm201 | dm201 | DM-201 | dm201 | 70 | 3 | 17 | 2.2 | 2d6+2 | 0.45 | 1.35 | 1.5 | 10 | (176, 162, 138) | physical | False | 0.0 | None | ('construct',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 4 | 0.0 | False | 0.95 |
| yog_spawn | yog_spawn | Szem-sarj | spawn | 24 | 7 | 18 | 3.0 | 1d8+1 | 0.25 | 1.0 | 1.2 | 12 | (170, 100, 190) | necrotic | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| demon_guard | demon_guard | Trónőr démon | demon | 80 | 2 | 14 | 3.0 | 2d6+3 | 0.3 | 1.0 | 1.5 | 12 | (200, 80, 60) | fire | False | 0.0 | None | ('demon',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | True | 1.0 |
| royal_ghoul | royal_ghoul | Királyi ghoul | ghoul_dwarf | 50 | 4 | 15 | 3.0 | 1d10+2 | 0.25 | 1.0 | 1.3 | 11 | (140, 180, 120) | physical | False | 0.0 | bleed | ('undead', 'ghoul', 'revive') | melee | 7.0 | 1.2 | 7.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| bone_skeleton | bone_skeleton | Idézett csontváz | skeleton | 28 | 8 | 19 | 2.4 | 1d8+1 | 0.35 | 1.2 | 1.4 | 5 | (156, 156, 168) | physical | False | 0.0 | None | ('undead', 'skeleton', 'summoned') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| albino_rat | albino_rat | Albínó patkány | rat | 14 | 9 | 20 | 3.6 | 1d4+1 | 0.18 | 0.9 | 1.1 | 1 | (234, 230, 222) | physical | False | 0.0 | None | ('beast',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 0.82 |
| sewer_snake | sewer_snake | Csatorna-kígyó | crawler | 20 | 8 | 19 | 2.3 | 1d6 | 0.32 | 1.2 | 1.35 | 3 | (122, 162, 116) | physical | False | 0.0 | poison | ('beast',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| gnoll_exile | gnoll_exile | Gnoll száműzött | goblin | 16 | 8 | 20 | 2.8 | 1d4+1 | 0.3 | 1.1 | 1.3 | 2 | (146, 138, 104) | physical | False | 0.0 | None | ('beast', 'gnoll') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| hermit_crab | hermit_crab | Remeterák | crab | 30 | 3 | 20 | 1.7 | 1d6+1 | 0.4 | 1.4 | 1.2 | 3 | (150, 118, 92) | physical | False | 0.0 | None | ('beast', 'shell') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 3 | 0.0 | False | 1.0 |
| caustic_slime | caustic_slime | Maró nyálka | slime | 24 | 9 | 19 | 1.5 | 1d6+1 | 0.45 | 1.5 | 1.25 | 3 | (128, 180, 72) | acid | False | 0.0 | corrosion | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| swarm_of_flies | swarm_of_flies | Legyek raja | bat | 12 | 9 | 20 | 4.2 | 1d4 | 0.14 | 0.7 | 0.95 | 4 | (96, 92, 70) | physical | False | 0.0 | bleed | ('beast', 'flying') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 0.55 |
| crazy_thief | crazy_thief | Őrült tolvaj | goblin | 24 | 8 | 19 | 3.4 | 1d6+1 | 0.22 | 0.95 | 1.2 | 5 | (150, 150, 130) | physical | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| crazy_bandit | crazy_bandit | Őrült bandita | goblin | 30 | 7 | 19 | 2.9 | 1d8+1 | 0.28 | 1.1 | 1.3 | 5 | (168, 116, 88) | physical | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.05 |
| spectral_necromancer | spectral_necromancer | Kísértő nekromanta | necromancer | 40 | 6 | 18 | 2.1 | 2d6+1 | 0.65 | 1.9 | 7.2 | 6 | (152, 196, 226) | necrotic | True | 330.0 | None | ('undead',) | ranged | 7.0 | 5.5 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| gnoll_brute | gnoll_brute | Gnoll vadállat | gnoll | 40 | 7 | 18 | 2.7 | 1d10+1 | 0.3 | 1.15 | 1.4 | 8 | (158, 118, 76) | physical | False | 0.0 | None | ('beast', 'gnoll') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.14 |
| armored_brute | armored_brute | Páncélozott vadállat | gnoll | 52 | 5 | 18 | 2.4 | 1d10+2 | 0.32 | 1.2 | 1.45 | 8 | (140, 128, 112) | physical | False | 0.0 | None | ('beast', 'gnoll') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 3 | 0.0 | False | 1.18 |
| gnoll_shaman | gnoll_shaman | Gnoll sámán | cultist | 30 | 8 | 19 | 2.1 | 2d6 | 0.6 | 2.0 | 7.0 | 6 | (168, 132, 92) | fire | True | 340.0 | None | ('gnoll',) | ranged | 7.0 | 5.0 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| cave_spinner | cave_spinner | Barlangi szövő | spider | 34 | 6 | 18 | 3.1 | 1d6+2 | 0.24 | 1.0 | 1.4 | 9 | (152, 128, 96) | physical | False | 0.0 | poison | ('beast',) | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| dwarf_warlock | dwarf_warlock | Törp varázsló | evoker | 34 | 7 | 18 | 2.1 | 2d6+1 | 0.6 | 2.0 | 8.0 | 12 | (150, 150, 200) | fire | True | 380.0 | None | () | ranged | 7.0 | 5.5 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| dwarf_monk | dwarf_monk | Törp szerzetes | dwarf | 50 | 5 | 16 | 3.5 | 1d8+2 | 0.2 | 0.9 | 1.35 | 11 | (196, 168, 120) | physical | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 1 | 0.0 | False | 1.0 |
| senior_monk | senior_monk | Idős szerzetes | dwarf | 60 | 4 | 16 | 3.7 | 1d10+2 | 0.18 | 0.85 | 1.35 | 11 | (182, 148, 96) | physical | False | 0.0 | None | () | melee | 7.0 | 1.2 | 0.0 | () | 0 | 2 | 0.0 | False | 1.0 |
| acidic_scorpio | acidic_scorpio | Savas skorpió | scorpio | 62 | 4 | 17 | 3.1 | 2d6+2 | 0.24 | 1.0 | 1.4 | 14 | (150, 176, 84) | acid | False | 0.0 | corrosion | ('beast', 'shell') | melee | 7.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |
| mimic | mimic | Mimic | mimic | 38 | 7 | 18 | 2.3 | 1d8+2 | 0.32 | 1.15 | 1.4 | 5 | (118, 84, 70) | physical | False | 0.0 | None | ('construct', 'mimic') | melee | 8.0 | 1.2 | 0.0 | () | 0 | 0 | 0.0 | False | 1.0 |

**Ellenség XP (`ENEMY_XP`) — nincs szorzó, fix érték; a Yog-Dzewa nem szerepel a táblában (0 XP):**

| Ellenség | XP |
| --- | --- |
| rat | 1 |
| albino_rat | 1 |
| gnoll | 2 |
| gnoll_exile | 2 |
| goblin | 2 |
| crab | 3 |
| hermit_crab | 3 |
| slime | 3 |
| caustic_slime | 3 |
| crawler | 3 |
| sewer_snake | 3 |
| piranha | 3 |
| swarm_of_flies | 4 |
| skeleton | 5 |
| bone_skeleton | 5 |
| ghoul_warden | 5 |
| zombie | 5 |
| crazy_thief | 5 |
| crazy_bandit | 5 |
| dm100 | 6 |
| cultist | 6 |
| necromancer | 6 |
| gnoll_shaman | 6 |
| spectral_necromancer | 6 |
| dm200 | 8 |
| gnoll_brute | 8 |
| armored_brute | 8 |
| ripper | 9 |
| spider | 9 |
| cave_spinner | 9 |
| bat | 9 |
| dm201 | 10 |
| elemental_fire | 10 |
| elemental_frost | 10 |
| elemental_shock | 10 |
| elemental_chaos | 10 |
| dwarf_guard | 11 |
| ghoul_dwarf | 11 |
| royal_ghoul | 11 |
| dwarf_monk | 11 |
| senior_monk | 11 |
| wraith | 11 |
| dwarf_warlock | 12 |
| dwarf_evoker | 12 |
| golem | 12 |
| succubus | 12 |
| demon | 12 |
| hellhound | 12 |
| abyss_mage | 12 |
| blood_demon | 12 |
| demon_guard | 12 |
| yog_spawn | 12 |
| evil_eye | 13 |
| scorpio | 14 |
| acidic_scorpio | 14 |
| mimic | 5 |

**Ritka változatok (`RARE_VARIANTS`, alap esély 2% = `maybe_rare_variant(chance=0.02)`):**

| Alap | Név | Szín | HP-szorzó | Kocka | Fix drop |
| --- | --- | --- | --- | --- | --- |
| rat | Vérszemű patkánypatriárka | (196, 66, 74) | 2.4 | 1d6+2 | heal_potion |
| goblin | Goblin vészhozó | (188, 168, 74) | 2.2 | 1d8+2 | upgrade_scroll |
| gnoll | Gnoll kopóvezér | (188, 144, 92) | 2.2 | 2d6+1 | haste |
| crab | Páncélozott rákmatriarcha | (198, 96, 62) | 2.3 | 1d10+2 | greater_heal |
| piranha | Vérszomjas fogkirály | (118, 172, 200) | 2.2 | 1d8+2 | purity |
| skeleton | Csontkapitány | (222, 214, 190) | 2.0 | 1d10+3 | ward_draught |
| ghoul_warden | Börtönök falója | (152, 190, 124) | 2.0 | 2d6+2 | recharging |
| cultist | Vérfőpap | (198, 62, 84) | 2.0 | 2d6+2 | terror |
| bat | Vérszívó denevérherceg | (150, 116, 176) | 2.2 | 1d6+2 | mind_vision |
| golem | Ércszívű gólem | (168, 150, 118) | 1.8 | 2d8+1 | strength_potion |
| spider | Kristálypók anyakirálynő | (132, 168, 194) | 2.2 | 1d8+2 | antidote |
| dwarf_guard | Kőpajzsú törp kapitány | (198, 158, 96) | 2.0 | 2d6+2 | upgrade_scroll |
| ghoul_dwarf | Törp ghoul söpredék | (140, 180, 128) | 2.0 | 1d10+3 | heal_potion |
| demon | Lángkoronás démonúr | (210, 82, 62) | 2.0 | 2d8+3 | liquid_flame |
| hellhound | Pokolkutya falkavezér | (214, 112, 54) | 2.0 | 1d12+2 | frost |


### 8.2. Saját játék — csapdatípusok és súlyok


| Kulcs | Név | Kocka | DC | Sebzéstípus | Státusz | min_depth | Súly | Trend | Hatás |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| burning | Égő csapda | 1d6 | 12 | fire | burn | 1 | 16.0 | early | fire_small |
| blazing | Lángoló csapda | 2d6 | 14 | fire | burn | 6 | 9.0 | late | fire_big |
| chilling | Hűtő csapda | 1d8 | 13 | cold | slow | 1 | 12.0 | flat | chill |
| frost | Fagycsapda | 2d6 | 14 | cold | root | 6 | 9.0 | late | freeze |
| shocking | Villámcsapda | 2d6 | 13 | lightning | stun | 1 | 12.0 | flat | shock |
| storm | Viharcsapda | 2d8 | 15 | lightning | stun | 11 | 5.0 | late | storm |
| confusion_gas | Bódító gáz csapda | 1d4 | 13 | poison | None | 1 | 11.0 | flat | confusion |
| toxic_gas | Mérgező gáz csapda | 1d6 | 14 | poison | poison | 1 | 11.0 | flat | toxic_cloud |
| corrosive_gas | Maró gáz csapda | 1d8 | 15 | acid | corrosion | 11 | 8.0 | late | acid_cloud |
| flock | Nyájcsapda | 1d4 | 12 | physical | None | 1 | 7.0 | flat | flock |
| alarm | Riasztócsapda | 1d4 | 11 | physical | None | 1 | 7.0 | flat | alarm |
| guardian | Őrcsapda | 1d6 | 13 | physical | None | 11 | 4.0 | late | guardian |
| summoning | Idézőcsapda | 1d4 | 13 | necrotic | None | 6 | 7.0 | flat | summon |
| distortion | Torzítócsapda | 1d6 | 13 | force | stun | 16 | 3.0 | late | distort |
| disarming | Lefegyverző csapda | 1d4 | 12 | physical | None | 11 | 6.0 | flat | disarm |
| teleportation | Teleportcsapda | 1d4 | 12 | force | None | 6 | 7.0 | flat | teleport |
| warping | Elcsavaró csapda | 2d6 | 14 | force | confusion | 16 | 5.0 | late | warp |
| gripping | Megragadó csapda | 1d4 | 13 | physical | root | 6 | 11.0 | flat | grip |
| flashing | Villanócsapda | 1d4 | 14 | radiant | blind | 11 | 5.0 | flat | flash |
| gateway | Kapu-csapda | 1d4 | 14 | force | None | 21 | 3.0 | late | gateway |
| worn_dart | Kopott dárda csapda | 1d4 | 11 | physical | None | 1 | 15.0 | early | dart |
| poison_dart | Mérgezett dárda csapda | 1d6 | 13 | poison | poison | 1 | 11.0 | flat | poison_dart |
| disintegration | Szétzúzó csapda | 3d6 | 16 | force | None | 16 | 7.0 | late | disintegrate |
| grim | Kaszás csapda | 2d8 | 16 | necrotic | None | 16 | 4.0 | late | grim |
| explosive | Robbanó csapda | 3d6 | 14 | fire | burn | 6 | 8.0 | flat | explosive |
| geyser | Gejzír csapda | 2d6 | 13 | bludgeoning | None | 6 | 7.0 | flat | geyser |
| ooze | Nyálkacsapda | 1d6 | 13 | acid | corrosion | 1 | 11.0 | flat | ooze |
| pitfall | Akna csapda | 2d6 | 14 | bludgeoning | cripple | 11 | 6.0 | flat | pitfall |
| rockfall | Kőomlás | 3d6 | 14 | physical | stun | 11 | 11.0 | late | rockfall |
| cursing | Átokcsapda | 1d6 | 15 | necrotic | weaken | 11 | 4.0 | flat | curse |
| weakening | Gyengítő csapda | 1d6 | 13 | necrotic | weaken | 6 | 8.0 | flat | weaken |


### 8.3. Saját játék — zónák


| Zóna | Név | Szintek | Szobák | Szörnyek (súly) | Csapdák |
| --- | --- | --- | --- | --- | --- |
| sewers | Csatornarendszer | 1–5 | 9 | rat:4, albino_rat:2, sewer_snake:3, gnoll:3, gnoll_exile:2, crab:2, hermit_crab:1, slime:3, caustic_slime:2, swarm_of_flies:2 | burning, chilling, shocking, confusion_gas, toxic_gas, flock, alarm, worn_dart, poison_dart, ooze |
| prison | Börtön Katakombák | 6–10 | 10 | skeleton:4, crazy_thief:2, crazy_bandit:2, necromancer:2, spectral_necromancer:1, ghoul_warden:3, dm100:2 | burning, chilling, shocking, poison_dart, alarm, summoning, teleportation, gripping, explosive, geyser, weakening |
| caves | Barlangok és Bányák | 11–15 | 11 | bat:3, gnoll_brute:3, armored_brute:2, gnoll_shaman:2, cave_spinner:3, dm200:2, dm201:1 | rockfall, geyser, explosive, ooze, pitfall, flock, storm, frost, gripping, weakening |
| dwarven | Törp Metropolisz | 16–20 | 11 | ghoul_dwarf:3, dwarf_warlock:3, dwarf_monk:3, senior_monk:2, elemental_fire:2, elemental_frost:2, elemental_shock:2, elemental_chaos:2, golem:2 | explosive, shocking, rockfall, flashing, guardian, disarming, teleportation, cursing, weakening |
| hell | Démoni Csarnokok | 21–25 | 13 | succubus:3, evil_eye:3, scorpio:2, acidic_scorpio:2, ripper:3 | blazing, storm, grim, explosive, ooze, corrosive_gas, warping, gateway, summoning, cursing, disintegration |
| final | A Szem Trónterme | 26–26 | 5 | demon:2 | grim, blazing, storm, distortion, gateway |

`BOSS_FLOORS = {5: 'goo', 10: 'tengu', 15: 'dm300', 20: 'dwarf_king', 26: 'yog_dzewa'}`


### 8.4. Saját játék — kulcsfüggvények teljes forrása


Támadás, sebzés, mentődobás (`game/core/dice_and_rules.py`):

```python
   1| """Dice and AD&D 2e inspired combat math.
   2| 
   3| Everything in this module is pure Python: no pygame, no wall clock, no global
   4| random state.  All randomness flows through :class:`DiceRoller`, which is
   5| seedable, so every rule here is deterministic and unit-testable.
   6| 
   7| Implemented formulas (also documented in README):
   8| 
   9| * ability modifier   ``mod(S) = floor((S - 10) / 2)``
  10| * armor class        ``AC_eff = AC_base + armor_mod - DEX_bonus + misc``
  11| * THAC0 hit roll     ``roll = d20 + STR_hit + PROF + MISC``
  12|                      hit if ``roll >= THAC0 - AC_eff``  (nat 20 hit, nat 1 miss)
  13| * ascending mode     hit if ``roll >= 20 - AC_eff`` (equivalent threshold,
  14|                      exposed as a rules toggle)
  15| * damage             ``max(1, dice + STR_dmg + weapon + buff)``, doubled dice on crit
  16| * mitigation         ``max(0, floor((raw - flat_dr) * (1 - resist)))``
  17| * saving throw       success if ``d20 + save_bonus + stat_mod >= DC``
  18| """
  19| 
  20| from __future__ import annotations
  21| 
  22| import math
  23| import random
  24| import re
  25| from dataclasses import dataclass, field
  26| 
  27| # ---------------------------------------------------------------------------
  28| # Dice notation
  29| # ---------------------------------------------------------------------------
  30| 
  31| _DICE_RE = re.compile(r"^\s*(\d*)\s*[dD]\s*(\d+)\s*(?:([+-])\s*(\d+))?\s*$")
  32| ALLOWED_SIDES = frozenset({4, 6, 8, 10, 12, 20, 100})
  33| MAX_DICE = 40
  34| 
  35| 
  36| @dataclass(frozen=True)
  37| class Dice:
  38|     """A parsed ``NdM + K`` dice expression."""
  39| 
  40|     count: int
  41|     sides: int
  42|     bonus: int = 0
  43| 
  44|     def __post_init__(self) -> None:
  45|         if self.count < 1 or self.count > MAX_DICE:
  46|             raise ValueError(f"dice count out of range: {self.count}")
  47|         if self.sides not in ALLOWED_SIDES:
  48|             raise ValueError(f"unsupported die size: d{self.sides}")
  49| 
  50|     def __str__(self) -> str:
  51|         text = f"{self.count}d{self.sides}"
  52|         if self.bonus > 0:
  53|             text += f"+{self.bonus}"
  54|         elif self.bonus < 0:
  55|             text += f"{self.bonus}"
  56|         return text
  57| 
  58|     def with_count(self, count: int) -> "Dice":
  59|         return Dice(count, self.sides, self.bonus)
  60| 
  61| 
  62| def parse_dice(text: str) -> Dice:
  63|     """Parse ``"2d6+3"`` / ``"d20"`` / ``"1d8 - 1"`` into :class:`Dice`."""
  64|     match = _DICE_RE.match(text or "")
  65|     if not match:
  66|         raise ValueError(f"invalid dice notation: {text!r}")
  67|     count = int(match.group(1) or 1)
  68|     sides = int(match.group(2))
  69|     bonus = 0
  70|     if match.group(3):
  71|         bonus = int(match.group(4)) * (1 if match.group(3) == "+" else -1)
  72|     return Dice(count, sides, bonus)
  73| 
  74| 
  75| @dataclass
  76| class Roll:
  77|     """The concrete result of rolling a :class:`Dice` expression."""
  78| 
  79|     dice: list[int]
  80|     sides: int
  81|     bonus: int = 0
  82|     label: str = ""
  83| 
  84|     @property
  85|     def total(self) -> int:
  86|         return sum(self.dice) + self.bonus
  87| 
  88|     def detail(self) -> str:
  89|         faces = ", ".join(str(v) for v in self.dice)
  90|         mod = f"{self.bonus:+d}" if self.bonus else ""
  91|         return f"{len(self.dice)}d{self.sides}[{faces}]{mod}"
  92| 
  93| 
  94| class DiceRoller:
  95|     """Seedable RNG wrapper.  One instance per run keeps rolls reproducible."""
  96| 
  97|     def __init__(self, seed: int | None = None) -> None:
  98|         self.seed = seed
  99|         self._rng = random.Random(seed)
 100|         self.history: list[Roll] = []
 101|         self.roll_count = 0
 102| 
 103|     def die(self, sides: int) -> int:
 104|         if sides < 2:
 105|             raise ValueError("a die needs at least two sides")
 106|         self.roll_count += 1
 107|         return self._rng.randint(1, sides)
 108| 
 109|     def d20(self) -> int:
 110|         return self.die(20)
 111| 
 112|     def roll(self, count: int, sides: int, bonus: int = 0, label: str = "") -> Roll:
 113|         faces = [self.die(sides) for _ in range(count)]
 114|         result = Roll(faces, sides, bonus, label)
 115|         self.history.append(result)
 116|         if len(self.history) > 400:
 117|             del self.history[:200]
 118|         return result
 119| 
 120|     def roll_dice(self, dice: Dice, label: str = "") -> Roll:
 121|         return self.roll(dice.count, dice.sides, dice.bonus, label)
 122| 
 123|     def roll_notation(self, notation: str, label: str = "") -> Roll:
 124|         return self.roll_dice(parse_dice(notation), label)
 125| 
 126|     def chance(self, probability: float) -> bool:
 127|         return self._rng.random() < probability
 128| 
 129| 
 130| # ---------------------------------------------------------------------------
 131| # Ability scores
 132| # ---------------------------------------------------------------------------
 133| 
 134| STAT_KEYS = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
 135| STAT_NAMES = {
 136|     "STR": "Erő",
 137|     "DEX": "Ügyesség",
 138|     "CON": "Állóképesség",
 139|     "INT": "Intelligencia",
 140|     "WIS": "Bölcsesség",
 141|     "CHA": "Karizma",
 142| }
 143| DEFAULT_STATS = {key: 10 for key in STAT_KEYS}
 144| 
 145| 
 146| def ability_mod(score: int) -> int:
 147|     """``floor((S - 10) / 2)``.  16 -> +3, 14 -> +2, 10 -> 0, 8 -> -1."""
 148|     return (int(score) - 10) // 2
 149| 
 150| 
 151| def stat_mod(stats: dict[str, int], key: str) -> int:
 152|     return ability_mod(stats.get(key, 10))
 153| 
 154| 
 155| # ---------------------------------------------------------------------------
 156| # Armor class
 157| # ---------------------------------------------------------------------------
 158| 
 159| BASE_AC = 10
 160| 
 161| 
 162| def effective_ac(base: int = BASE_AC, armor_mod: int = 0, dex_bonus: int = 0, misc: int = 0) -> int:
 163|     """AD&D style descending AC: lower is better.  DEX and shields subtract."""
 164|     return int(base) + int(armor_mod) - int(dex_bonus) + int(misc)
 165| 
 166| 
 167| def dex_ac_bonus(dex: int) -> int:
 168|     """Positive DEX modifier lowers (improves) AC."""
 169|     return ability_mod(dex)
 170| 
 171| 
 172| # ---------------------------------------------------------------------------
 173| # Attack rolls
 174| # ---------------------------------------------------------------------------
 175| 
 176| @dataclass
 177| class AttackRoll:
 178|     natural: int
 179|     total: int
 180|     threshold: int
 181|     hit: bool
 182|     crit: bool
 183|     fumble: bool
 184|     ac: int
 185|     thac0: int
 186|     mode: str
 187|     parts: dict[str, int]
 188| 
 189|     def describe(self, attacker: str = "", target: str = "") -> str:
 190|         """Plain combat line, without die notation or target numbers."""
 191|         who = f"{attacker} -> {target}: " if attacker or target else ""
 192|         if self.crit:
 193|             verdict = "KRITIKUS TALÁLAT"
 194|         elif self.fumble:
 195|             verdict = "KRITIKUS MELLÉ"
 196|         elif self.hit:
 197|             verdict = "TALÁLAT"
 198|         else:
 199|             verdict = "MELLÉ"
 200|         return f"{who}{verdict}"
```


Szintlépés, jártasság, AC (`game/core/player.py`):

`accuracy_pct(self, target_ac: int=10) -> float`

```python
 418|     def accuracy_pct(self, target_ac: int = 10) -> float:
 419|         """Live chance to land a melee hit, capped at 95%."""
 420|         str_mod, prof, misc = self.hit_mods()
 421|         need = self.effective_thac0() - int(target_ac) - (str_mod + prof + misc)
 422|         need = max(2, min(20, need))
 423|         chance = (21 - need) / 20.0
 424|         return max(0.05, min(0.95, chance))
```

`proficiency_crit_chance(self, key: str | None=None) -> float`

```python
 409|     def proficiency_crit_chance(self, key: str | None = None) -> float:
 410|         return self.proficiency_bonus(key)["crit_pct"] / 100.0
```

`register_combo_hit(self) -> None`

```python
 443|     def register_combo_hit(self) -> None:
 444|         """A landed melee hit: grow the combo and refresh its 7.5 s window."""
 445|         if not self.is_gladiator:
 446|             return
 447|         self.combo_stacks = min(99, int(self.combo_stacks) + 1)
 448|         self.combo_timer = COMBO_TIMEOUT
```

`unlocked_combos(stacks: int) -> int`

```python
  33| def unlocked_combos(stacks: int) -> int:
  34|     """How many combos are open at this combo counter value (0-7)."""
  35|     return max(0, min(COMBO_COUNT, int(stacks) // COMBO_STEP))
```

`perform_combo(engine, index: int) -> bool`

```python
  56| def perform_combo(engine, index: int) -> bool:
  57|     """Execute combo ``index`` (0-6).  Returns True when it landed."""
  58|     player = engine.player
  59|     if player is None or not player.alive or player.pending is not None:
  60|         return False
  61|     if player.statuses.stunned or not getattr(player, "is_gladiator", False):
  62|         return False
  63|     if not (0 <= index < COMBO_COUNT):
  64|         return False
  65|     unlocked = unlocked_combos(player.combo_stacks)
  66|     if index >= unlocked:
  67|         need = COMBO_STEP * (index + 1)
  68|         engine.log.add(
  69|             f"{COMBO_DEFS[index][1]}: még {need - player.combo_stacks} találat "
  70|             f"kell a megnyitásához (..{player.combo_stacks}).", "combat")
  71|         return False
  72| 
  73|     key, name, _description, color = COMBO_DEFS[index]
  74|     style = player.attack_style()
  75|     targets = _enemies_within(engine, player, max(2.0, style.reach))
  76|     if not targets:
  77|         engine.log.add(f"{name}: nincs ellenfél a közelben.", "combat")
  78|         return False
  79| 
  80|     if key == "cleave":
  81|         hit = 0
  82|         for enemy in _enemies_within(engine, player, 2.0):
  83|             engine._melee_attack(player, enemy, style, label=name)
  84|             hit += 1
  85|         engine.log.add(f"{name}: {hit} ellenfélre csapva.", "combat")
  86|     elif key == "clobber":
  87|         target = targets[0]
  88|         engine._melee_attack(player, target, style, label=name, bonus_damage=4)
  89|         if target.alive:
  90|             engine.try_status(target, "stun", dc=14, stat="CON", duration=1.2)
  91|     elif key == "slam":
  92|         target = targets[0]
  93|         engine._melee_attack(player, target, style, label=name, bonus_damage=6)
  94|         if target.alive:
  95|             engine.try_status(target, "stun", dc=14, stat="CON", duration=2.0)
  96|     elif key == "parry":
  97|         player.statuses.add(make_effect("shield", duration=6.0, ac_bonus=3))
  98|         engine._melee_attack(player, targets[0], style, label=name, bonus_damage=2)
  99|         engine.add_floating(player.x, player.y - 34, "HÁRÍTÁS", color)
 100|     elif key == "shockwave":
 101|         hit = 0
 102|         for enemy in _enemies_within(engine, player, 3.0):
 103|             engine._melee_attack(player, enemy, style, label=name, bonus_damage=2)
 104|             if enemy.alive:
 105|                 engine.try_status(enemy, "slow", dc=14, stat="CON", duration=2.0)
 106|             hit += 1
 107|         engine.add_burst(player.x, player.y, color, life=0.8, radius=2.4)
 108|         engine.log.add(f"{name}: {hit} ellenfél hullámzik.", "combat")
 109|     elif key == "crush":
 110|         engine._melee_attack(player, targets[0], style, label=name,
 111|                              bonus_damage=4, force_crit=True)
 112|     elif key == "execution":
 113|         target = targets[0]
 114|         engine._melee_attack(player, target, style, label=name,
 115|                              bonus_damage=12, force_crit=True)
 116|         if target.alive and target.hp <= target.max_hp * 0.25:
 117|             engine.apply_damage(target, target.hp + 999, style.damage_type, player)
 118|             engine.add_floating(target.x, target.y - 36, "KIVÉGEZVE", color)
 119| 
 120|     player.reset_combo()
 121|     player.attack_cooldown = max(player.attack_cooldown, 0.45)
 122|     engine.log.add(f"{name}! A kombószámláló nullázódott (..0).", "combat")
 123|     engine.add_floating(player.x, player.y - 36, f"{name.upper()}!", color)
 124|     return True
```


Kombórendszer (`game/core/gladiator.py`):

```python
   1| """Gladiator combo system (Tengu-mask Harcos path).
   2| 
   3| The Gladiator builds a combo counter with every landed melee hit.  Each
   4| successful hit refreshes a 7.5 second window; if the window runs out the
   5| counter drops to zero.  Every third stack opens the next combo, and using a
   6| combo resets the counter.  Combos are bound to the 1-7 shortcut keys/slots.
   7| """
   8| 
   9| from __future__ import annotations
  10| 
  11| import math
  12| 
  13| from game.config import TILE
  14| from game.core.status import make_effect
  15| 
  16| COMBO_STEP = 3
  17| COMBO_TIMEOUT = 7.5
  18| 
  19| # (key, name, description, color) - index 0 is the "1" shortcut.
  20| COMBO_DEFS: tuple[tuple[str, str, str, tuple[int, int, int]], ...] = (
  21|     ("cleave", "Hasítás", "Minden közeli ellenfélre csap (2 csempe).", (226, 170, 90)),
  22|     ("clobber", "Súlyos ütés", "+4 sebzés és 1,2 mp kábítás.", (224, 132, 84)),
  23|     ("slam", "Földre sújtás", "+6 sebzés és 2 mp kábítás.", (210, 110, 70)),
  24|     ("parry", "Hárítás", "-3 AC 6 mp-re, és +2 sebzésű vágás.", (120, 190, 226)),
  25|     ("shockwave", "Lökéshullám", "3 csempén belül mindenkit sebez és lassít.", (160, 150, 236)),
  26|     ("crush", "Zúzás", "Garantált kritikus csapás, +4 sebzés.", (232, 92, 76)),
  27|     ("execution", "Kivégzés", "Garantált kritikus, +12 sebzés.", (244, 64, 64)),
  28| )
  29| 
  30| COMBO_COUNT = len(COMBO_DEFS)
  31| 
  32| 
  33| def unlocked_combos(stacks: int) -> int:
  34|     """How many combos are open at this combo counter value (0-7)."""
  35|     return max(0, min(COMBO_COUNT, int(stacks) // COMBO_STEP))
  36| 
  37| 
  38| def combo_ready(player, index: int) -> bool:
  39|     if player is None or not getattr(player, "is_gladiator", False):
  40|         return False
  41|     return 0 <= index < unlocked_combos(int(getattr(player, "combo_stacks", 0)))
  42| 
  43| 
  44| def _enemies_within(engine, player, radius_tiles: float):
  45|     found = []
  46|     for entity in engine.all_entities():
  47|         if not getattr(entity, "alive", False) or entity.team == player.team:
  48|             continue
  49|         distance = math.hypot(entity.x - player.x, entity.y - player.y)
  50|         if distance <= radius_tiles * TILE + entity.radius:
  51|             found.append((distance, entity))
  52|     found.sort(key=lambda pair: pair[0])
  53|     return [entity for _distance, entity in found]
  54| 
  55| 
  56| def perform_combo(engine, index: int) -> bool:
  57|     """Execute combo ``index`` (0-6).  Returns True when it landed."""
  58|     player = engine.player
  59|     if player is None or not player.alive or player.pending is not None:
  60|         return False
  61|     if player.statuses.stunned or not getattr(player, "is_gladiator", False):
  62|         return False
  63|     if not (0 <= index < COMBO_COUNT):
  64|         return False
  65|     unlocked = unlocked_combos(player.combo_stacks)
  66|     if index >= unlocked:
  67|         need = COMBO_STEP * (index + 1)
  68|         engine.log.add(
  69|             f"{COMBO_DEFS[index][1]}: még {need - player.combo_stacks} találat "
  70|             f"kell a megnyitásához (..{player.combo_stacks}).", "combat")
  71|         return False
  72| 
  73|     key, name, _description, color = COMBO_DEFS[index]
  74|     style = player.attack_style()
  75|     targets = _enemies_within(engine, player, max(2.0, style.reach))
  76|     if not targets:
  77|         engine.log.add(f"{name}: nincs ellenfél a közelben.", "combat")
  78|         return False
  79| 
  80|     if key == "cleave":
  81|         hit = 0
  82|         for enemy in _enemies_within(engine, player, 2.0):
  83|             engine._melee_attack(player, enemy, style, label=name)
  84|             hit += 1
  85|         engine.log.add(f"{name}: {hit} ellenfélre csapva.", "combat")
  86|     elif key == "clobber":
  87|         target = targets[0]
  88|         engine._melee_attack(player, target, style, label=name, bonus_damage=4)
  89|         if target.alive:
  90|             engine.try_status(target, "stun", dc=14, stat="CON", duration=1.2)
  91|     elif key == "slam":
  92|         target = targets[0]
  93|         engine._melee_attack(player, target, style, label=name, bonus_damage=6)
  94|         if target.alive:
  95|             engine.try_status(target, "stun", dc=14, stat="CON", duration=2.0)
  96|     elif key == "parry":
  97|         player.statuses.add(make_effect("shield", duration=6.0, ac_bonus=3))
  98|         engine._melee_attack(player, targets[0], style, label=name, bonus_damage=2)
  99|         engine.add_floating(player.x, player.y - 34, "HÁRÍTÁS", color)
 100|     elif key == "shockwave":
 101|         hit = 0
 102|         for enemy in _enemies_within(engine, player, 3.0):
 103|             engine._melee_attack(player, enemy, style, label=name, bonus_damage=2)
 104|             if enemy.alive:
 105|                 engine.try_status(enemy, "slow", dc=14, stat="CON", duration=2.0)
 106|             hit += 1
 107|         engine.add_burst(player.x, player.y, color, life=0.8, radius=2.4)
 108|         engine.log.add(f"{name}: {hit} ellenfél hullámzik.", "combat")
 109|     elif key == "crush":
 110|         engine._melee_attack(player, targets[0], style, label=name,
 111|                              bonus_damage=4, force_crit=True)
 112|     elif key == "execution":
 113|         target = targets[0]
 114|         engine._melee_attack(player, target, style, label=name,
 115|                              bonus_damage=12, force_crit=True)
 116|         if target.alive and target.hp <= target.max_hp * 0.25:
 117|             engine.apply_damage(target, target.hp + 999, style.damage_type, player)
 118|             engine.add_floating(target.x, target.y - 36, "KIVÉGEZVE", color)
 119| 
 120|     player.reset_combo()
```


### 8.5. SPD 3.3.8 — kulcsforrások


`MobSpawner.java` (teljes szörnyforgatókönyv):

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.actors.mobs;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
  25| import com.shatteredpixel.shatteredpixeldungeon.actors.Actor;
  26| import com.shatteredpixel.shatteredpixeldungeon.items.trinkets.RatSkull;
  27| import com.watabou.utils.Random;
  28| 
  29| import java.util.ArrayList;
  30| import java.util.Arrays;
  31| import java.util.HashMap;
  32| 
  33| public class MobSpawner extends Actor {
  34| 	{
  35| 		actPriority = BUFF_PRIO; //as if it were a buff.
  36| 	}
  37| 
  38| 	@Override
  39| 	protected boolean act() {
  40| 
  41| 		if (Dungeon.level.mobCount() < Dungeon.level.mobLimit()) {
  42| 
  43| 			if (Dungeon.level.spawnMob(12)){
  44| 				spend(Dungeon.level.respawnCooldown());
  45| 			} else {
  46| 				//try again in 1 turn
  47| 				spend(TICK);
  48| 			}
  49| 
  50| 		} else {
  51| 			spend(Dungeon.level.respawnCooldown());
  52| 		}
  53| 
  54| 		return true;
  55| 	}
  56| 
  57| 	public void resetCooldown(){
  58| 		spend(-cooldown());
  59| 		spend(Dungeon.level.respawnCooldown());
  60| 	}
  61| 
  62| 	public static ArrayList<Class<? extends Mob>> getMobRotation(int depth ){
  63| 		ArrayList<Class<? extends Mob>> mobs = standardMobRotation( depth );
  64| 		addRareMobs(depth, mobs);
  65| 		swapMobAlts(mobs);
  66| 		Random.shuffle(mobs);
  67| 		return mobs;
  68| 	}
  69| 
  70| 	//returns a rotation of standard mobs, unshuffled.
  71| 	private static ArrayList<Class<? extends Mob>> standardMobRotation( int depth ){
  72| 		switch(depth){
  73| 
  74| 			// Sewers
  75| 			case 1: default:
  76| 				//3x rat, 1x snake
  77| 				return new ArrayList<>(Arrays.asList(
  78| 						Rat.class, Rat.class, Rat.class,
  79| 						Snake.class));
  80| 			case 2:
  81| 				//2x rat, 1x snake, 2x gnoll
  82| 				return new ArrayList<>(Arrays.asList(Rat.class, Rat.class,
  83| 						Snake.class,
  84| 						Gnoll.class, Gnoll.class));
  85| 			case 3:
  86| 				//1x rat, 1x snake, 3x gnoll, 1x swarm, 1x crab
  87| 				return new ArrayList<>(Arrays.asList(Rat.class,
  88| 						Snake.class,
  89| 						Gnoll.class, Gnoll.class, Gnoll.class,
  90| 						Swarm.class,
  91| 						Crab.class));
  92| 			case 4: case 5:
  93| 				//1x gnoll, 1x swarm, 2x crab, 2x slime
  94| 				return new ArrayList<>(Arrays.asList(Gnoll.class,
  95| 						Swarm.class,
  96| 						Crab.class, Crab.class,
  97| 						Slime.class, Slime.class));
  98| 
  99| 			// Prison
 100| 			case 6:
 101| 				//3x skeleton, 1x thief, 1x swarm
 102| 				return new ArrayList<>(Arrays.asList(Skeleton.class, Skeleton.class, Skeleton.class,
 103| 						Thief.class,
 104| 						Swarm.class));
 105| 			case 7:
 106| 				//3x skeleton, 1x thief, 1x DM-100, 1x guard
 107| 				return new ArrayList<>(Arrays.asList(Skeleton.class, Skeleton.class, Skeleton.class,
 108| 						Thief.class,
 109| 						DM100.class,
 110| 						Guard.class));
 111| 			case 8:
 112| 				//2x skeleton, 1x thief, 2x DM-100, 2x guard, 1x necromancer
 113| 				return new ArrayList<>(Arrays.asList(Skeleton.class, Skeleton.class,
 114| 						Thief.class,
 115| 						DM100.class, DM100.class,
 116| 						Guard.class, Guard.class,
 117| 						Necromancer.class));
 118| 			case 9: case 10:
 119| 				//1x skeleton, 1x thief, 2x DM-100, 2x guard, 2x necromancer
 120| 				return new ArrayList<>(Arrays.asList(Skeleton.class,
 121| 						Thief.class,
 122| 						DM100.class, DM100.class,
 123| 						Guard.class, Guard.class,
 124| 						Necromancer.class, Necromancer.class));
 125| 
 126| 			// Caves
 127| 			case 11:
 128| 				//3x bat, 1x brute, 1x shaman
 129| 				return new ArrayList<>(Arrays.asList(
 130| 						Bat.class, Bat.class, Bat.class,
 131| 						Brute.class,
 132| 						Shaman.random()));
 133| 			case 12:
 134| 				//2x bat, 2x brute, 1x shaman, 1x spinner
 135| 				return new ArrayList<>(Arrays.asList(
 136| 						Bat.class, Bat.class,
 137| 						Brute.class, Brute.class,
 138| 						Shaman.random(),
 139| 						Spinner.class));
 140| 			case 13:
 141| 				//1x bat, 2x brute, 2x shaman, 2x spinner, 1x DM-200
 142| 				return new ArrayList<>(Arrays.asList(
 143| 						Bat.class,
 144| 						Brute.class, Brute.class,
 145| 						Shaman.random(), Shaman.random(),
 146| 						Spinner.class, Spinner.class,
 147| 						DM200.class));
 148| 			case 14: case 15:
 149| 				//1x bat, 1x brute, 2x shaman, 2x spinner, 2x DM-300
 150| 				return new ArrayList<>(Arrays.asList(
 151| 						Bat.class,
 152| 						Brute.class,
 153| 						Shaman.random(), Shaman.random(),
 154| 						Spinner.class, Spinner.class,
 155| 						DM200.class, DM200.class));
 156| 
 157| 			// City
 158| 			case 16:
 159| 				//3x ghoul, 1x elemental, 1x warlock
 160| 				return new ArrayList<>(Arrays.asList(
 161| 						Ghoul.class, Ghoul.class, Ghoul.class,
 162| 						Elemental.random(),
 163| 						Warlock.class));
 164| 			case 17:
 165| 				//1x ghoul, 2x elemental, 1x warlock, 1x monk
 166| 				return new ArrayList<>(Arrays.asList(
 167| 						Ghoul.class,
 168| 						Elemental.random(), Elemental.random(),
 169| 						Warlock.class,
 170| 						Monk.class));
 171| 			case 18:
 172| 				//1x ghoul, 1x elemental, 2x warlock, 2x monk, 1x golem
 173| 				return new ArrayList<>(Arrays.asList(
 174| 						Ghoul.class,
 175| 						Elemental.random(),
 176| 						Warlock.class, Warlock.class,
 177| 						Monk.class, Monk.class,
 178| 						Golem.class));
 179| 			case 19: case 20:
 180| 				//1x elemental, 2x warlock, 2x monk, 3x golem
 181| 				return new ArrayList<>(Arrays.asList(
 182| 						Elemental.random(),
 183| 						Warlock.class, Warlock.class,
 184| 						Monk.class, Monk.class,
 185| 						Golem.class, Golem.class, Golem.class));
 186| 
 187| 			// Halls
 188| 			case 21:
 189| 				//2x succubus, 1x evil eye
 190| 				return new ArrayList<>(Arrays.asList(
 191| 						Succubus.class, Succubus.class,
 192| 						Eye.class));
 193| 			case 22:
 194| 				//1x succubus, 1x evil eye
 195| 				return new ArrayList<>(Arrays.asList(
 196| 						Succubus.class,
 197| 						Eye.class));
 198| 			case 23:
 199| 				//1x succubus, 2x evil eye, 1x scorpio
 200| 				return new ArrayList<>(Arrays.asList(
```


`Generator.java` (kategória-paklik és súlyok):

```java
  258| 		// defaultProbs. If defaultProbs is null then a deck system isn't used.
  260| 		public float[] probs;
  261| 		public float[] defaultProbs = null;
  265| 		public float[] defaultProbs2 = null;
  268| 		public float[] defaultProbsTotal = null;
  278| 		public float firstProb;
  279| 		public float secondProb;
  282| 		private Category( float firstProb, float secondProb, Class<? extends Item> superClass ) {
  283| 			this.firstProb = firstProb;
  284| 			this.secondProb = secondProb;
  292| 		static {
  324| 		static {
  325| 			GOLD.classes = new Class<?>[]{
  327| 			GOLD.probs = new float[]{ 1 };
  329| 			POTION.classes = new Class<?>[]{
  342| 			POTION.defaultProbs  = new float[]{ 0, 3, 2, 1, 2, 1, 1, 1, 1, 1, 1, 1 };
  343| 			POTION.defaultProbs2 = new float[]{ 0, 3, 2, 2, 1, 2, 1, 1, 1, 1, 1, 0 };
  344| 			POTION.probs = POTION.defaultProbs.clone();
  346| 			SEED.classes = new Class<?>[]{
  359| 			SEED.defaultProbs = new float[]{ 0, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1 };
  360| 			SEED.probs = SEED.defaultProbs.clone();
  362| 			SCROLL.classes = new Class<?>[]{
  376| 			SCROLL.defaultProbs  = new float[]{ 0, 3, 2, 1, 2, 1, 1, 1, 1, 1, 1, 1 };
  377| 			SCROLL.defaultProbs2 = new float[]{ 0, 3, 2, 2, 1, 2, 1, 1, 1, 1, 1, 0 };
  378| 			SCROLL.probs = SCROLL.defaultProbs.clone();
  380| 			STONE.classes = new Class<?>[]{
  394| 			STONE.defaultProbs = new float[]{ 0, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 0 };
  395| 			STONE.probs = STONE.defaultProbs.clone();
  397| 			WAND.classes = new Class<?>[]{
  411| 			WAND.defaultProbs = new float[]{ 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 };
  412| 			WAND.probs = WAND.defaultProbs.clone();
  415| 			WEAPON.classes = new Class<?>[]{};
  416| 			WEAPON.probs = new float[]{};
  418| 			WEP_T1.classes = new Class<?>[]{
  426| 			WEP_T1.defaultProbs = new float[]{ 2, 0, 2, 2, 2, 2 };
  427| 			WEP_T1.probs = WEP_T1.defaultProbs.clone();
  429| 			WEP_T2.classes = new Class<?>[]{
  438| 			WEP_T2.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 0 };
  439| 			WEP_T2.probs = WEP_T2.defaultProbs.clone();
  441| 			WEP_T3.classes = new Class<?>[]{
  449| 			WEP_T3.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2 };
  450| 			WEP_T3.probs = WEP_T1.defaultProbs.clone();
  452| 			WEP_T4.classes = new Class<?>[]{
  461| 			WEP_T4.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 2 };
  462| 			WEP_T4.probs = WEP_T4.defaultProbs.clone();
  464| 			WEP_T5.classes = new Class<?>[]{
  473| 			WEP_T5.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 2 };
  474| 			WEP_T5.probs = WEP_T5.defaultProbs.clone();
  477| 			ARMOR.classes = new Class<?>[]{
  490| 			ARMOR.probs = new float[]{ 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0 };
  493| 			MISSILE.classes = new Class<?>[]{};
  494| 			MISSILE.probs = new float[]{};
  496| 			MIS_T1.classes = new Class<?>[]{
  502| 			MIS_T1.defaultProbs = new float[]{ 3, 3, 3, 0 };
  503| 			MIS_T1.probs = MIS_T1.defaultProbs.clone();
  505| 			MIS_T2.classes = new Class<?>[]{
  510| 			MIS_T2.defaultProbs = new float[]{ 3, 3, 3 };
  511| 			MIS_T2.probs = MIS_T2.defaultProbs.clone();
  513| 			MIS_T3.classes = new Class<?>[]{
  518| 			MIS_T3.defaultProbs = new float[]{ 3, 3, 3 };
  519| 			MIS_T3.probs = MIS_T3.defaultProbs.clone();
  521| 			MIS_T4.classes = new Class<?>[]{
  526| 			MIS_T4.defaultProbs = new float[]{ 3, 3, 3 };
  527| 			MIS_T4.probs = MIS_T4.defaultProbs.clone();
  529| 			MIS_T5.classes = new Class<?>[]{
  534| 			MIS_T5.defaultProbs = new float[]{ 3, 3, 3 };
  535| 			MIS_T5.probs = MIS_T5.defaultProbs.clone();
  537| 			FOOD.classes = new Class<?>[]{
  541| 			FOOD.defaultProbs = new float[]{ 4, 1, 0 };
  542| 			FOOD.probs = FOOD.defaultProbs.clone();
  544| 			RING.classes = new Class<?>[]{
  557| 			RING.defaultProbs = new float[]{ 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 };
  558| 			RING.probs = RING.defaultProbs.clone();
  560| 			ARTIFACT.classes = new Class<?>[]{
  575| 			ARTIFACT.defaultProbs = new float[]{ 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1 };
  576| 			ARTIFACT.probs = ARTIFACT.defaultProbs.clone();
  580| 			TRINKET.classes = new Class<?>[]{
  599| 			TRINKET.defaultProbs = new float[]{ 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 };
  600| 			TRINKET.probs = TRINKET.defaultProbs.clone();
  603| 				if (cat.defaultProbs2 != null){
  604| 					cat.defaultProbsTotal = new float[cat.defaultProbs.length];
  605| 					for (int i = 0; i < cat.defaultProbs.length; i++){
  606| 						cat.defaultProbsTotal[i] = cat.defaultProbs[i] + cat.defaultProbs2[i];
  613| 	private static final float[][] floorSetTierProbs = new float[][] {
  629| 			cat.using2ndProbs =  cat.defaultProbs2 != null && Random.Int(2) == 0;
  631| 			if (cat.defaultProbs != null) {
  640| 			categoryProbs.put( cat, usingFirstDeck ? cat.firstProb : cat.secondProb );
  641| 			defaultCatProbs.put( cat, cat.firstProb + cat.secondProb );
  646| 		if (cat.defaultProbs != null) {
  647| 			if (cat.defaultProbs2 != null){
  649| 				cat.probs = cat.using2ndProbs ? cat.defaultProbs2.clone() : cat.defaultProbs.clone();
  651| 				cat.probs = cat.defaultProbs.clone();
  665| 				if (cat.defaultProbs == null) continue;
  711| 				if (cat.defaultProbs != null && cat.seed != null){
  721| 				if (cat.defaultProbs != null) cat.probs[i]--;
  724| 				if (cat.defaultProbs != null && cat.seed != null){
  750| 		} else if (cat.defaultProbs == null || cat == Category.ARTIFACT) {
  752| 		} else if (cat.defaultProbsTotal != null){
  753| 			return ((Item) Reflection.newInstance(cat.classes[Random.chances(cat.defaultProbsTotal)])).random();
  755| 			Class<?> itemCls = cat.classes[Random.chances(cat.defaultProbs)];
  781| 		floorSet = (int)GameMath.gate(0, floorSet, floorSetTierProbs.length-1);
  783| 		Armor a = (Armor)Reflection.newInstance(Category.ARMOR.classes[Random.chances(floorSetTierProbs[floorSet])]);
  810| 		floorSet = (int)GameMath.gate(0, floorSet, floorSetTierProbs.length-1);
  814| 			w = (MeleeWeapon) randomUsingDefaults(wepTiers[Random.chances(floorSetTierProbs[floorSet])]);
  816| 			w = (MeleeWeapon) random(wepTiers[Random.chances(floorSetTierProbs[floorSet])]);
  843| 		floorSet = (int)GameMath.gate(0, floorSet, floorSetTierProbs.length-1);
  847| 			w = (MissileWeapon)randomUsingDefaults(misTiers[Random.chances(floorSetTierProbs[floorSet])]);
  849| 			w = (MissileWeapon)random(misTiers[Random.chances(floorSetTierProbs[floorSet])]);
  859| 		if (cat.defaultProbs != null && cat.seed != null){
  866| 		if (cat.defaultProbs != null && cat.seed != null){
  894| 	private static final String CATEGORY_PROBS = "_probs";
  895| 	private static final String CATEGORY_USING_PROBS2 = "_using_probs2";
  896| 	private static final String CATEGORY_SEED = "_seed";
  897| 	private static final String CATEGORY_DROPPED = "_dropped";
  903| 		float[] storeProbs = new float[genProbs.length];
  910| 			if (cat.defaultProbs == null) continue;
  912| 			bundle.put(cat.name().toLowerCase() + CATEGORY_PROBS, cat.probs);
  914| 			if (cat.defaultProbs2 != null){
  915| 				bundle.put(cat.name().toLowerCase() + CATEGORY_USING_PROBS2, cat.using2ndProbs);
  919| 				bundle.put(cat.name().toLowerCase() + CATEGORY_SEED, cat.seed);
  920| 				bundle.put(cat.name().toLowerCase() + CATEGORY_DROPPED, cat.dropped);
  931| 			float[] probs = bundle.getFloatArray(GENERAL_PROBS);
  940| 			if (bundle.contains(cat.name().toLowerCase() + CATEGORY_PROBS)){
  941| 				float[] probs = bundle.getFloatArray(cat.name().toLowerCase() + CATEGORY_PROBS);
  942| 				if (cat.defaultProbs != null && probs.length == cat.defaultProbs.length){
  945| 				if (bundle.contains(cat.name().toLowerCase() + CATEGORY_USING_PROBS2)){
  946| 					cat.using2ndProbs = bundle.getBoolean(cat.name().toLowerCase() + CATEGORY_USING_PROBS2);
  950| 				if (bundle.contains(cat.name().toLowerCase() + CATEGORY_SEED)){
  951| 					cat.seed = bundle.getLong(cat.name().toLowerCase() + CATEGORY_SEED);
  952| 					cat.dropped = bundle.getInt(cat.name().toLowerCase() + CATEGORY_DROPPED);
  956| 				if (cat == Category.ARTIFACT && probs.length != cat.defaultProbs.length){
  962| 						if (j == tomeIDX && probs.length == cat.defaultProbs.length-2){
```


`StandardRoom.java` (szobatípus-súlyok):

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.levels.rooms.standard;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
  25| import com.shatteredpixel.shatteredpixeldungeon.levels.Level;
  26| import com.shatteredpixel.shatteredpixeldungeon.levels.Terrain;
  27| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.Room;
  28| import com.watabou.utils.Point;
  29| import com.watabou.utils.Random;
  30| import com.watabou.utils.Reflection;
  31| 
  32| import java.util.ArrayList;
  33| 
  34| public abstract class StandardRoom extends Room {
  35| 	
  36| 	public enum SizeCategory {
  37| 		
  38| 		NORMAL(4, 10, 1),
  39| 		LARGE(10, 14, 2),
  40| 		GIANT(14, 18, 3);
  41| 		
  42| 		public final int minDim, maxDim;
  43| 		public final int roomValue;
  44| 		
  45| 		SizeCategory(int min, int max, int val){
  46| 			minDim = min;
  47| 			maxDim = max;
  48| 			roomValue = val;
  49| 		}
  50| 		
  51| 	}
  52| 	
  53| 	public SizeCategory sizeCat;
  54| 	{ setSizeCat(); }
  55| 	
  56| 	//Note that if a room wishes to allow itself to be forced to a certain size category,
  57| 	//but would (effectively) never roll that size category, consider using Float.MIN_VALUE
  58| 	public float[] sizeCatProbs(){
  59| 		//always normal by default
  60| 		return new float[]{1, 0, 0};
  61| 	}
  62| 	
  63| 	public boolean setSizeCat(){
  64| 		return setSizeCat(0, SizeCategory.values().length-1);
  65| 	}
  66| 	
  67| 	//assumes room value is always ordinal+1
  68| 	public boolean setSizeCat( int maxRoomValue ){
  69| 		return setSizeCat(0, maxRoomValue-1);
  70| 	}
  71| 	
  72| 	//returns false if size cannot be set
  73| 	public boolean setSizeCat( int minOrdinal, int maxOrdinal ) {
  74| 		float[] probs = sizeCatProbs();
  75| 		SizeCategory[] categories = SizeCategory.values();
  76| 		
  77| 		if (probs.length != categories.length) return false;
  78| 		
  79| 		for (int i = 0; i < minOrdinal; i++)                    probs[i] = 0;
  80| 		for (int i = maxOrdinal+1; i < categories.length; i++)  probs[i] = 0;
  81| 		
  82| 		int ordinal = Random.chances(probs);
  83| 		
  84| 		if (ordinal != -1){
  85| 			sizeCat = categories[ordinal];
  86| 			return true;
  87| 		} else {
  88| 			return false;
  89| 		}
  90| 	}
  91| 	
  92| 	@Override
  93| 	public int minWidth() { return sizeCat.minDim; }
  94| 	public int maxWidth() { return sizeCat.maxDim; }
  95| 	
  96| 	@Override
  97| 	public int minHeight() { return sizeCat.minDim; }
  98| 	public int maxHeight() { return sizeCat.maxDim; }
  99| 
 100| 	//larger standard rooms generally count as multiple rooms for various counting/weighting purposes
 101| 	//but there can be exceptions
 102| 	public int sizeFactor(){
 103| 		return sizeCat.roomValue;
 104| 	}
 105| 
 106| 	public int mobSpawnWeight(){
 107| 		if (isEntrance()){
 108| 			return 1; //entrance rooms don't have higher mob spawns even if they're larger
 109| 		}
 110| 		return sizeFactor();
 111| 	}
 112| 
 113| 	public int connectionWeight(){
 114| 		return sizeFactor() * sizeFactor();
 115| 	}
 116| 
 117| 	@Override
 118| 	public boolean canMerge(Level l, Room other, Point p, int mergeTerrain) {
 119| 		int cell = l.pointToCell(pointInside(p, 1));
 120| 		return (Terrain.flags[l.map[cell]] & Terrain.SOLID) == 0;
```


`Dungeon.java` (limited dropok, bolt, főnök):

```java
  104| 	public static enum LimitedDrops {
  158| 			for (LimitedDrops lim : values()){
  164| 			for (LimitedDrops lim : values()){
  170| 			for (LimitedDrops lim : values()){
  272| 		LimitedDrops.reset();
  400| 		if (branch == 0) Statistics.qualifiedForNoKilling = !bossLevel();
  415| 		return seedForDepth(depth, branch);
  418| 	public static long seedForDepth(int depth, int branch){
  433| 	public static boolean shopOnLevel() {
  437| 	public static boolean bossLevel() {
  438| 		return bossLevel( depth );
  441| 	public static boolean bossLevel( int depth ) {
  447| 	public static int scalingDepth(){
  529| 	public static boolean posNeeded() {
  531| 		int posLeftThisSet = 2 - (LimitedDrops.STRENGTH_POTIONS.count - (depth / 5) * 2);
  545| 	public static boolean souNeeded() {
  548| 		souLeftThisSet = 3 - (LimitedDrops.UPGRADE_SCROLLS.count - (depth / 5) * 3);
  556| 	public static boolean asNeeded() {
  558| 		int asLeftThisSet = 1 - (LimitedDrops.ARCANE_STYLI.count - (depth / 5));
  566| 	public static boolean enchStoneNeeded(){
  568| 		if (!LimitedDrops.ENCH_STONE.dropped()){
  579| 	public static boolean intStoneNeeded(){
  581| 		return depth < 5 && !LimitedDrops.INT_STONE.dropped() && Random.Int(4-depth) == 0;
  584| 	public static boolean trinketCataNeeded(){
  586| 		return depth < 5 && !LimitedDrops.TRINKET_CATA.dropped() && Random.Int(4-depth) == 0;
  589| 	public static boolean labRoomNeeded(){
  592| 		if (region > LimitedDrops.LAB_ROOM.count){
  651| 			LimitedDrops.store( limDrops );
  756| 			LimitedDrops.restore( bundle.getBundle(LIMDROPS) );
  891| 		if (branch == 0 && level instanceof RegularLevel && !Dungeon.bossLevel()){
```


`RegularLevel.java` (initRooms, createItems, createMobs, mobLimit, nTraps):

`ArrayList<Room> initRooms()`

```java
 124| 	protected ArrayList<Room> initRooms() {
 125| 		ArrayList<Room> initRooms = new ArrayList<>();
 126| 		initRooms.add ( roomEntrance = EntranceRoom.createEntrance());
 127| 		initRooms.add( roomExit = ExitRoom.createExit());
 128| 
 129| 		//force max standard rooms and multiple by 1.5x for large levels
 130| 		int standards = standardRooms(feeling == Feeling.LARGE);
 131| 		if (feeling == Feeling.LARGE){
 132| 			standards = (int)Math.ceil(standards * 1.5f);
 133| 		}
 134| 		for (int i = 0; i < standards; i++) {
 135| 			StandardRoom s;
 136| 			do {
 137| 				s = StandardRoom.createRoom();
 138| 			} while (!s.setSizeCat( standards-i ));
 139| 			i += s.sizeFactor()-1;
 140| 			initRooms.add(s);
 141| 		}
 142| 		
 143| 		if (Dungeon.shopOnLevel())
 144| 			initRooms.add(new ShopRoom());
 145| 
 146| 		//force max special rooms and add one more for large levels
 147| 		int specials = specialRooms(feeling == Feeling.LARGE);
 148| 		if (feeling == Feeling.LARGE){
 149| 			specials++;
 150| 		}
 151| 		SpecialRoom.initForFloor();
 152| 		for (int i = 0; i < specials; i++) {
 153| 			SpecialRoom s = SpecialRoom.createRoom();
 154| 			if (s instanceof PitRoom) specials++;
 155| 			initRooms.add(s);
 156| 		}
 157| 		
 158| 		int secrets = SecretRoom.secretsForFloor(Dungeon.depth);
 159| 		//one additional secret for secret levels
 160| 		if (feeling == Feeling.SECRETS) secrets++;
 161| 		for (int i = 0; i < secrets; i++) {
 162| 			initRooms.add(SecretRoom.createRoom());
 163| 		}
 164| 		
 165| 		return initRooms;
 166| 	}
```

`void createItems()`

```java
 377| 	protected void createItems() {
 378| 		
 379| 		// drops 3/4/5 items 60%/30%/10% of the time
 380| 		int nItems = 3 + Random.chances(new float[]{6, 3, 1});
 381| 
 382| 		if (feeling == Feeling.LARGE){
 383| 			nItems += 2;
 384| 		}
 385| 		
 386| 		for (int i=0; i < nItems; i++) {
 387| 
 388| 			Item toDrop = Generator.random();
 389| 			if (toDrop == null) continue;
 390| 
 391| 			int cell = randomDropCell();
 392| 			if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 393| 				map[cell] = Terrain.GRASS;
 394| 				losBlocking[cell] = false;
 395| 			}
 396| 
 397| 			Heap.Type type = null;
 398| 			switch (Random.Int( 20 )) {
 399| 			case 0:
 400| 				type = Heap.Type.SKELETON;
 401| 				break;
 402| 			case 1:
 403| 			case 2:
 404| 			case 3:
 405| 			case 4:
 406| 				//base mimic chance is 1/20, regular chest is 4/20
 407| 				// so each +1x mimic spawn rate converts to a 25% chance here
 408| 				if (Random.Float() < (MimicTooth.mimicChanceMultiplier() - 1f)/4f  && findMob(cell) == null){
 409| 					mobs.add(Mimic.spawnAt(cell, toDrop));
 410| 					continue;
 411| 				}
 412| 
 413| 				type = Heap.Type.CHEST;
 414| 				break;
 415| 			case 5:
 416| 				if (Dungeon.depth > 1 && findMob(cell) == null){
 417| 					mobs.add(Mimic.spawnAt(cell, toDrop));
 418| 					continue;
 419| 				}
 420| 				type = Heap.Type.CHEST;
 421| 				break;
 422| 			default:
 423| 				type = Heap.Type.HEAP;
 424| 				break;
 425| 			}
 426| 
 427| 			if ((toDrop instanceof Artifact && Random.Int(2) == 0) ||
 428| 					(toDrop.isUpgradable() && Random.Int(4 - toDrop.level()) == 0)){
 429| 
 430| 				float mimicChance = 1/10f * MimicTooth.mimicChanceMultiplier();
 431| 				if (Dungeon.depth > 1 && Random.Float() < mimicChance && findMob(cell) == null){
 432| 					mobs.add(Mimic.spawnAt(cell, GoldenMimic.class, toDrop));
 433| 				} else {
 434| 					Heap dropped = drop(toDrop, cell);
 435| 					if (heaps.get(cell) == dropped) {
 436| 						dropped.type = Heap.Type.LOCKED_CHEST;
 437| 						addItemToSpawn(new GoldenKey(Dungeon.depth));
 438| 					}
 439| 				}
 440| 			} else {
 441| 				Heap dropped = drop( toDrop, cell );
 442| 				dropped.type = type;
 443| 				if (type == Heap.Type.SKELETON){
 444| 					dropped.setHauntedIfCursed();
 445| 				}
 446| 			}
 447| 			
 448| 		}
 449| 
 450| 		for (Item item : itemsToSpawn) {
 451| 			int cell = randomDropCell();
 452| 			if (item instanceof TrinketCatalyst){
 453| 				drop( item, cell ).type = Heap.Type.LOCKED_CHEST;
 454| 				int keyCell = randomDropCell();
 455| 				drop( new GoldenKey(Dungeon.depth), keyCell ).type = Heap.Type.HEAP;
 456| 				if (map[keyCell] == Terrain.HIGH_GRASS || map[keyCell] == Terrain.FURROWED_GRASS) {
 457| 					map[keyCell] = Terrain.GRASS;
 458| 					losBlocking[keyCell] = false;
 459| 				}
 460| 			} else {
 461| 				drop( item, cell ).type = Heap.Type.HEAP;
 462| 			}
 463| 			if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 464| 				map[cell] = Terrain.GRASS;
 465| 				losBlocking[cell] = false;
 466| 			}
 467| 		}
 468| 
 469| 		//use separate generator(s) for this to prevent held items, meta progress, and talents from affecting levelgen
 470| 		//we can use a random long for these as they will be the same longs every time
 471| 
 472| 		Random.pushGenerator( Random.Long() );
 473| 			if (Dungeon.isChallenged(Challenges.DARKNESS)){
 474| 				int cell = randomDropCell();
 475| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 476| 					map[cell] = Terrain.GRASS;
 477| 					losBlocking[cell] = false;
 478| 				}
 479| 				drop( new Torch(), cell );
 480| 				//add a second torch to help with the larger floor
 481| 				if (feeling == Feeling.LARGE){
 482| 					cell = randomDropCell();
 483| 					if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 484| 						map[cell] = Terrain.GRASS;
 485| 						losBlocking[cell] = false;
 486| 					}
 487| 					drop( new Torch(), cell );
 488| 				}
 489| 			}
 490| 		Random.popGenerator();
 491| 
 492| 		Random.pushGenerator( Random.Long() );
 493| 			ArrayList<Item> bonesItems = Bones.get();
 494| 			if (bonesItems != null) {
 495| 				int cell = randomDropCell();
 496| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 497| 					map[cell] = Terrain.GRASS;
 498| 					losBlocking[cell] = false;
 499| 				}
 500| 				for (Item i : bonesItems) {
 501| 					drop(i, cell).setHauntedIfCursed().type = Heap.Type.REMAINS;
 502| 				}
 503| 			}
 504| 		Random.popGenerator();
 505| 
 506| 		Random.pushGenerator( Random.Long() );
 507| 			DriedRose rose = Dungeon.hero.belongings.getItem( DriedRose.class );
 508| 			if (rose != null && rose.isIdentified() && !rose.cursed && Ghost.Quest.completed()){
 509| 				//aim to drop 1 petal every 2 floors
 510| 				int petalsNeeded = (int) Math.ceil((float)((Dungeon.depth / 2) - rose.droppedPetals) / 3);
 511| 
 512| 				for (int i=1; i <= petalsNeeded; i++) {
 513| 					//the player may miss a single petal and still max their rose.
 514| 					if (rose.droppedPetals < 11) {
 515| 						Item item = new DriedRose.Petal();
 516| 						int cell = randomDropCell();
 517| 						drop( item, cell ).type = Heap.Type.HEAP;
 518| 						if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 519| 							map[cell] = Terrain.GRASS;
 520| 							losBlocking[cell] = false;
 521| 						}
 522| 						rose.droppedPetals++;
 523| 					}
 524| 				}
 525| 			}
 526| 		Random.popGenerator();
 527| 
 528| 		//cached rations try to drop in a special room on floors 2/4/7, to a max of 2/3
 529| 		//we increment dropped by 2 for compatibility with old saves, when the talent dropped 4/6 items
 530| 		Random.pushGenerator( Random.Long() );
 531| 			if (Dungeon.hero.hasTalent(Talent.CACHED_RATIONS)){
 532| 				Talent.CachedRationsDropped dropped = Buff.affect(Dungeon.hero, Talent.CachedRationsDropped.class);
 533| 				int targetFloor = (int)(2 + dropped.count());
 534| 				if (dropped.count() > 4) targetFloor++;
 535| 				if (Dungeon.depth >= targetFloor && dropped.count() < 2 + 2*Dungeon.hero.pointsInTalent(Talent.CACHED_RATIONS)){
 536| 					int cell;
 537| 					int tries = 100;
 538| 					boolean valid;
 539| 					do {
 540| 						cell = randomDropCell(SpecialRoom.class);
 541| 						valid = cell != -1 && !(room(cell) instanceof SecretRoom)
 542| 								&& !(room(cell) instanceof ShopRoom)
 543| 								&& map[cell] != Terrain.EMPTY_SP
 544| 								&& map[cell] != Terrain.WATER
 545| 								&& map[cell] != Terrain.PEDESTAL;
 546| 					} while (tries-- > 0 && !valid);
 547| 					if (valid) {
 548| 						if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 549| 							map[cell] = Terrain.GRASS;
 550| 							losBlocking[cell] = false;
 551| 						}
 552| 						drop(new SupplyRation(), cell).type = Heap.Type.CHEST;
 553| 						dropped.countUp(2);
 554| 					}
 555| 				}
 556| 			}
 557| 		Random.popGenerator();
 558| 
 559| 		//guide pages
 560| 		Random.pushGenerator( Random.Long() );
 561| 			Collection<String> allPages = Document.ADVENTURERS_GUIDE.pageNames();
 562| 			ArrayList<String> missingPages = new ArrayList<>();
 563| 			for ( String page : allPages){
 564| 				if (!Document.ADVENTURERS_GUIDE.isPageFound(page)){
 565| 					missingPages.add(page);
 566| 				}
 567| 			}
 568| 
 569| 			//a total of 6 pages drop randomly, the rest are specially dropped or are given at the start
 570| 			missingPages.remove(Document.GUIDE_SEARCHING);
 571| 
 572| 			//chance to find a page is 0/25/50/75/100% for floors 1/2/3/4/5+
 573| 			float dropChance = 0.25f*(Dungeon.depth-1);
 574| 			if (!missingPages.isEmpty() && Random.Float() < dropChance){
 575| 				GuidePage p = new GuidePage();
 576| 				p.page(missingPages.get(0));
 577| 				int cell = randomDropCell();
 578| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 579| 					map[cell] = Terrain.GRASS;
 580| 					losBlocking[cell] = false;
 581| 				}
 582| 				drop( p, cell );
 583| 			}
 584| 		Random.popGenerator();
 585| 
 586| 		//lore pages
 587| 		//TODO a fair bit going on here, I might want to refactor/externalize this in the future
 588| 		Random.pushGenerator( Random.Long() );
 589| 			if (Document.ADVENTURERS_GUIDE.allPagesFound()){
 590| 
 591| 				int region = 1+(Dungeon.depth-1)/5;
 592| 
 593| 				Document regionDoc;
 594| 				switch( region ){
 595| 					default: regionDoc = null; break;
 596| 					case 1: regionDoc = Document.SEWERS_GUARD; break;
 597| 					case 2: regionDoc = Document.PRISON_WARDEN; break;
 598| 					case 3: regionDoc = Document.CAVES_EXPLORER; break;
 599| 					case 4: regionDoc = Document.CITY_WARLOCK; break;
 600| 					case 5: regionDoc = Document.HALLS_KING; break;
 601| 				}
 602| 
 603| 				if (regionDoc != null && !regionDoc.allPagesFound()) {
 604| 
 605| 					Dungeon.LimitedDrops limit = limitedDocs.get(regionDoc);
 606| 
 607| 					if (limit == null || !limit.dropped()) {
 608| 
 609| 						float totalPages = 0;
 610| 						float pagesFound = 0;
 611| 						String pageToDrop = null;
 612| 						for (String page : regionDoc.pageNames()) {
 613| 							totalPages++;
 614| 							if (!regionDoc.isPageFound(page)) {
 615| 								if (pageToDrop == null) {
 616| 									pageToDrop = page;
 617| 								}
 618| 							} else {
 619| 								pagesFound++;
 620| 							}
 621| 						}
 622| 						float percentComplete = pagesFound / totalPages;
 623| 
 624| 						// initial value is the first floor in a region
 625| 						int targetFloor = 5*(region-1) + 1;
 626| 						targetFloor += Math.round(3*percentComplete);
 627| 
 628| 						//TODO maybe drop last page in boss floor with custom logic?
 629| 						if (Dungeon.depth >= targetFloor){
 630| 							DocumentPage page = RegionLorePage.pageForDoc(regionDoc);
 631| 							page.page(pageToDrop);
 632| 							int cell = randomDropCell();
 633| 							if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 634| 								map[cell] = Terrain.GRASS;
 635| 								losBlocking[cell] = false;
 636| 							}
 637| 							drop(page, cell);
 638| 							if (limit != null) limit.drop();
 639| 						}
 640| 
 641| 					}
 642| 
 643| 				}
 644| 
 645| 			}
 646| 		Random.popGenerator();
 647| 
 648| 		//ebony mimics >:)
 649| 		Random.pushGenerator(Random.Long());
 650| 			if (Random.Float() < MimicTooth.ebonyMimicChance()){
 651| 				ArrayList<Integer> candidateCells = new ArrayList<>();
 652| 				if (Random.Int(2) == 0){
 653| 					for (Heap h : heaps.valueList()){
 654| 						if (h.type == Heap.Type.HEAP
 655| 								&& !(room(h.pos) instanceof SpecialRoom)
 656| 								&& findMob(h.pos) == null){
 657| 							candidateCells.add(h.pos);
 658| 						}
 659| 					}
 660| 				}
 661| 
 662| 				if (candidateCells.isEmpty()) {
 663| 					if (Random.Int(5) == 0 && findMob(exit()) == null) {
 664| 						candidateCells.add(exit());
 665| 					} else {
 666| 						for (int i = 0; i < length(); i++) {
 667| 							if (map[i] == Terrain.DOOR && findMob(i) == null) {
 668| 								candidateCells.add(i);
 669| 							}
 670| 						}
 671| 					}
 672| 				}
 673| 
 674| 				int pos = Random.element(candidateCells);
 675| 				mobs.add(Mimic.spawnAt(pos, EbonyMimic.class, false));
 676| 			}
 677| 		Random.popGenerator();
 678| 
 679| 		//extra spyglass loot
 680| 		Random.pushGenerator(Random.Long());
 681| 			int items = (int)(Random.Float() + CrackedSpyglass.extraLootChance());
 682| 			for (int i = 0; i < items; i++){
 683| 				int cell = randomDropCell();
 684| 				if (map[cell] == Terrain.HIGH_GRASS || map[cell] == Terrain.FURROWED_GRASS) {
 685| 					map[cell] = Terrain.GRASS;
 686| 					losBlocking[cell] = false;
 687| 				}
 688| 				drop( Generator.randomUsingDefaults(), cell).hidden = true;
 689| 			}
 690| 		Random.popGenerator();
 691| 
 692| 	}
```

`void createMobs()`

```java
 220| 	protected void createMobs() {
 221| 		//on floor 1, 8 pre-set mobs are created so the player can get level 2.
 222| 		int mobsToSpawn = Dungeon.depth == 1 ? 8 : mobLimit();
 223| 
 224| 		ArrayList<Room> stdRooms = new ArrayList<>();
 225| 		for (Room room : rooms) {
 226| 			if (room instanceof StandardRoom) {
 227| 				for (int i = 0; i < ((StandardRoom) room).mobSpawnWeight(); i++) {
 228| 					stdRooms.add(room);
 229| 				}
 230| 			}
 231| 		}
 232| 		Random.shuffle(stdRooms);
 233| 		Iterator<Room> stdRoomIter = stdRooms.iterator();
 234| 
 235| 		//enemies cannot be within a 8-tile FOV or 8-tile open space walk from the entrance
 236| 		boolean[] entranceFOV = new boolean[length()];
 237| 		Point c = cellToPoint(entrance());
 238| 		ShadowCaster.castShadow(c.x, c.y, width(), entranceFOV, losBlocking, 8);
 239| 
 240| 		boolean[] entranceWalkable = BArray.not(solid, null);
 241| 
 242| 		//doors within the entrance room are ignored for this walk, but doors on the edge are not
 243| 		for (int y = roomEntrance.top+1; y < roomEntrance.bottom; y++){
 244| 			for (int x = roomEntrance.left+1; x < roomEntrance.right; x++){
 245| 				int cell = x + y*width();
 246| 				if (passable[cell]){
 247| 					entranceWalkable[cell] = true;
 248| 				}
 249| 			}
 250| 		}
 251| 
 252| 		PathFinder.buildDistanceMap(entrance(), entranceWalkable, 8);
 253| 
 254| 		Mob mob = null;
 255| 		while (mobsToSpawn > 0) {
 256| 			if (mob == null) mob = createMob();
 257| 			Room roomToSpawn;
 258| 			
 259| 			if (!stdRoomIter.hasNext()) {
 260| 				stdRoomIter = stdRooms.iterator();
 261| 			}
 262| 			roomToSpawn = stdRoomIter.next();
 263| 
 264| 			int tries = 30;
 265| 			do {
 266| 				mob.pos = pointToCell(roomToSpawn.random());
 267| 				tries--;
 268| 			} while (tries >= 0 && (findMob(mob.pos) != null
 269| 					|| entranceFOV[mob.pos] || PathFinder.distance[mob.pos] != Integer.MAX_VALUE
 270| 					|| !passable[mob.pos]
 271| 					|| solid[mob.pos]
 272| 					|| !roomToSpawn.canPlaceCharacter(cellToPoint(mob.pos), this)
 273| 					|| mob.pos == exit()
 274| 					|| traps.get(mob.pos) != null || plants.get(mob.pos) != null
 275| 					|| (!openSpace[mob.pos] && mob.properties().contains(Char.Property.LARGE))));
 276| 
 277| 			if (tries >= 0) {
 278| 				mobsToSpawn--;
 279| 				mobs.add(mob);
 280| 				mob = null;
 281| 
 282| 				//chance to add a second mob to this room, except on floor 1
 283| 				if (Dungeon.depth > 1 && mobsToSpawn > 0 && Random.Int(4) == 0){
 284| 					mob = createMob();
 285| 
 286| 					tries = 30;
 287| 					do {
 288| 						mob.pos = pointToCell(roomToSpawn.random());
 289| 						tries--;
 290| 					} while (tries >= 0 && (findMob(mob.pos) != null
 291| 							|| entranceFOV[mob.pos] || PathFinder.distance[mob.pos] != Integer.MAX_VALUE
 292| 							|| !passable[mob.pos]
 293| 							|| solid[mob.pos]
 294| 							|| !roomToSpawn.canPlaceCharacter(cellToPoint(mob.pos), this)
 295| 							|| mob.pos == exit()
 296| 							|| traps.get(mob.pos) != null || plants.get(mob.pos) != null
 297| 							|| (!openSpace[mob.pos] && mob.properties().contains(Char.Property.LARGE))));
 298| 
 299| 					if (tries >= 0) {
 300| 						mobsToSpawn--;
 301| 						mobs.add(mob);
 302| 						mob = null;
 303| 					}
 304| 				}
 305| 			}
 306| 		}
 307| 
 308| 		for (Mob m : mobs){
 309| 			if (map[m.pos] == Terrain.HIGH_GRASS || map[m.pos] == Terrain.FURROWED_GRASS) {
 310| 				map[m.pos] = Terrain.GRASS;
 311| 				losBlocking[m.pos] = false;
 312| 			}
 313| 
 314| 		}
 315| 
 316| 	}
```

`int mobLimit()`

```java
 206| 	public int mobLimit() {
 207| 		if (Dungeon.depth <= 1){
 208| 			if (!Statistics.amuletObtained) return 0;
 209| 			else                            return 10;
 210| 		}
 211| 
 212| 		int mobs = 3 + Dungeon.depth % 5 + Random.Int(3);
 213| 		if (feeling == Feeling.LARGE){
 214| 			mobs = (int)Math.ceil(mobs * 1.33f);
 215| 		}
 216| 		return mobs;
 217| 	}
```

`int nTraps()`

```java
 193| 	protected int nTraps() {
 194| 		return Random.NormalIntRange( 2, 3 + (Dungeon.depth/5) );
 195| 	}
```


`Chasm.java` (szakadék-esés):

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.levels.features;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Assets;
  25| import com.shatteredpixel.shatteredpixeldungeon.Badges;
  26| import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
  27| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Bleeding;
  28| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Buff;
  29| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Cripple;
  30| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
  31| import com.shatteredpixel.shatteredpixeldungeon.actors.mobs.Mob;
  32| import com.shatteredpixel.shatteredpixeldungeon.effects.Speck;
  33| import com.shatteredpixel.shatteredpixeldungeon.items.potions.elixirs.ElixirOfFeatherFall;
  34| import com.shatteredpixel.shatteredpixeldungeon.journal.Notes;
  35| import com.shatteredpixel.shatteredpixeldungeon.levels.Level;
  36| import com.shatteredpixel.shatteredpixeldungeon.levels.RegularLevel;
  37| import com.shatteredpixel.shatteredpixeldungeon.levels.rooms.special.WeakFloorRoom;
  38| import com.shatteredpixel.shatteredpixeldungeon.levels.traps.Trap;
  39| import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
  40| import com.shatteredpixel.shatteredpixeldungeon.scenes.GameScene;
  41| import com.shatteredpixel.shatteredpixeldungeon.scenes.InterlevelScene;
  42| import com.shatteredpixel.shatteredpixeldungeon.scenes.PixelScene;
  43| import com.shatteredpixel.shatteredpixeldungeon.sprites.MobSprite;
  44| import com.shatteredpixel.shatteredpixeldungeon.utils.GLog;
  45| import com.shatteredpixel.shatteredpixeldungeon.windows.WndOptions;
  46| import com.watabou.noosa.Game;
  47| import com.watabou.noosa.Image;
  48| import com.watabou.noosa.audio.Sample;
  49| import com.watabou.utils.Callback;
  50| import com.watabou.utils.Random;
  51| 
  52| public class Chasm implements Hero.Doom {
  53| 
  54| 	public static boolean jumpConfirmed = false;
  55| 	private static int heroPos;
  56| 	
  57| 	public static void heroJump( final Hero hero ) {
  58| 		heroPos = hero.pos;
  59| 		Game.runOnRenderThread(new Callback() {
  60| 			@Override
  61| 			public void call() {
  62| 				GameScene.show(
  63| 						new WndOptions( new Image(Dungeon.level.tilesTex(), 176, 16, 16, 16),
  64| 								Messages.get(Chasm.class, "chasm"),
  65| 								Messages.get(Chasm.class, "jump"),
  66| 								Messages.get(Chasm.class, "yes"),
  67| 								Messages.get(Chasm.class, "no") ) {
  68| 
  69| 							private float elapsed = 0f;
  70| 
  71| 							@Override
  72| 							public synchronized void update() {
  73| 								super.update();
  74| 								elapsed += Game.elapsed;
  75| 							}
  76| 
  77| 							@Override
  78| 							public void hide() {
  79| 								if (elapsed > 0.2f){
  80| 									super.hide();
  81| 								}
  82| 							}
  83| 
  84| 							@Override
  85| 							protected void onSelect( int index ) {
  86| 								if (index == 0 && elapsed > 0.2f) {
  87| 									if (Dungeon.hero.pos == heroPos) {
  88| 										jumpConfirmed = true;
  89| 										hero.resume();
  90| 									}
  91| 								}
  92| 							}
  93| 						}
  94| 				);
  95| 			}
  96| 		});
  97| 	}
  98| 	
  99| 	public static void heroFall( int pos ) {
 100| 		
 101| 		jumpConfirmed = false;
 102| 				
 103| 		Sample.INSTANCE.play( Assets.Sounds.FALLING );
 104| 
 105| 		Level.beforeTransition();
 106| 
 107| 		if (Dungeon.hero.isAlive()) {
 108| 			Dungeon.hero.interrupt();
 109| 			InterlevelScene.mode = InterlevelScene.Mode.FALL;
 110| 			if (Dungeon.level instanceof RegularLevel &&
 111| 						((RegularLevel)Dungeon.level).room( pos ) instanceof WeakFloorRoom){
 112| 				InterlevelScene.fallIntoPit = true;
 113| 				Notes.remove(Notes.Landmark.DISTANT_WELL);
 114| 			} else {
 115| 				InterlevelScene.fallIntoPit = false;
 116| 			}
 117| 			Game.switchScene( InterlevelScene.class );
 118| 		} else {
 119| 			Dungeon.hero.sprite.visible = false;
 120| 		}
 121| 	}
 122| 
 123| 	@Override
 124| 	public void onDeath() {
 125| 		Badges.validateDeathFromFalling();
 126| 
 127| 		Dungeon.fail( Chasm.class );
 128| 		GLog.n( Messages.get(Chasm.class, "ondeath") );
 129| 	}
 130| 
 131| 	public static void heroLand() {
 132| 		
 133| 		Hero hero = Dungeon.hero;
 134| 		
 135| 		ElixirOfFeatherFall.FeatherBuff b = hero.buff(ElixirOfFeatherFall.FeatherBuff.class);
 136| 		
 137| 		if (b != null){
 138| 			hero.sprite.emitter().burst( Speck.factory( Speck.JET ), 20);
 139| 			b.processFall();
 140| 			return;
 141| 		}
 142| 		
 143| 		PixelScene.shake( 4, 1f );
 144| 
 145| 		Dungeon.level.occupyCell(hero );
 146| 		Buff.prolong( hero, Cripple.class, Cripple.DURATION );
 147| 
 148| 		//The lower the hero's HP, the more bleed and the less upfront damage.
 149| 		//Hero has a 50% chance to bleed out at 66% HP, and begins to risk instant-death at 25%
 150| 		Buff.affect( hero, Bleeding.class).set( Math.round(hero.HT / (6f + (6f*(hero.HP/(float)hero.HT)))), Chasm.class);
 151| 		hero.damage( Math.max( hero.HP / 2, Random.NormalIntRange( hero.HP / 2, hero.HT / 4 )), new Chasm() );
 152| 	}
 153| 
 154| 	public static void mobFall( Mob mob ) {
 155| 		if (mob.isAlive()) {
 156| 			Buff.prolong(mob, Trap.HazardAssistTracker.class, Trap.HazardAssistTracker.DURATION);
 157| 			mob.die( Chasm.class );
 158| 		}
 159| 		
 160| 		if (mob.sprite != null) ((MobSprite)mob.sprite).fall();
 161| 	}
 162| 	
 163| 	public static class Falling extends Buff {
 164| 		
 165| 		{
 166| 			actPriority = VFX_PRIO;
 167| 		}
 168| 		
 169| 		@Override
 170| 		public boolean act() {
 171| 			heroLand();
 172| 			detach();
 173| 			return true;
 174| 		}
 175| 	}
 176| 
 177| }
```


`TengusMask.java` (alkasztválasztás):

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.items;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Assets;
  25| import com.shatteredpixel.shatteredpixeldungeon.Badges;
  26| import com.shatteredpixel.shatteredpixeldungeon.actors.Actor;
  27| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Buff;
  28| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Preparation;
  29| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
  30| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.HeroSubClass;
  31| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Talent;
  32| import com.shatteredpixel.shatteredpixeldungeon.effects.Speck;
  33| import com.shatteredpixel.shatteredpixeldungeon.journal.Catalog;
  34| import com.shatteredpixel.shatteredpixeldungeon.messages.Messages;
  35| import com.shatteredpixel.shatteredpixeldungeon.scenes.GameScene;
  36| import com.shatteredpixel.shatteredpixeldungeon.sprites.ItemSpriteSheet;
  37| import com.shatteredpixel.shatteredpixeldungeon.utils.GLog;
  38| import com.shatteredpixel.shatteredpixeldungeon.windows.WndChooseSubclass;
  39| import com.watabou.noosa.audio.Sample;
  40| import com.watabou.noosa.particles.Emitter;
  41| 
  42| import java.util.ArrayList;
  43| 
  44| public class TengusMask extends Item {
  45| 	
  46| 	private static final String AC_WEAR	= "WEAR";
  47| 	
  48| 	{
  49| 		stackable = false;
  50| 		image = ItemSpriteSheet.MASK;
  51| 
  52| 		defaultAction = AC_WEAR;
  53| 
  54| 		unique = true;
  55| 	}
  56| 	
  57| 	@Override
  58| 	public ArrayList<String> actions( Hero hero ) {
  59| 		ArrayList<String> actions = super.actions( hero );
  60| 		actions.add( AC_WEAR );
  61| 		return actions;
  62| 	}
  63| 	
  64| 	@Override
  65| 	public void execute( Hero hero, String action ) {
  66| 
  67| 		super.execute( hero, action );
  68| 
  69| 		if (action.equals( AC_WEAR )) {
  70| 			
  71| 			curUser = hero;
  72| 
  73| 			GameScene.show( new WndChooseSubclass( this, hero ) );
  74| 			
  75| 		}
  76| 	}
  77| 	
  78| 	@Override
  79| 	public boolean doPickUp(Hero hero, int pos) {
  80| 		Badges.validateMastery();
  81| 		return super.doPickUp( hero, pos );
  82| 	}
  83| 	
  84| 	@Override
  85| 	public boolean isUpgradable() {
  86| 		return false;
  87| 	}
  88| 	
  89| 	@Override
  90| 	public boolean isIdentified() {
  91| 		return true;
  92| 	}
  93| 	
  94| 	public void choose( HeroSubClass way ) {
  95| 		
  96| 		detach( curUser.belongings.backpack );
  97| 		Catalog.countUse( getClass() );
  98| 		
  99| 		curUser.spend( Actor.TICK );
 100| 		curUser.busy();
 101| 		
 102| 		curUser.subClass = way;
 103| 		Talent.initSubclassTalents(curUser);
 104| 
 105| 		if (way == HeroSubClass.ASSASSIN && curUser.invisible > 0){
 106| 			Buff.affect(curUser, Preparation.class);
 107| 		}
 108| 		
 109| 		curUser.sprite.operate( curUser.pos );
 110| 		Sample.INSTANCE.play( Assets.Sounds.MASTERY );
 111| 		
 112| 		Emitter e = curUser.sprite.centerEmitter();
 113| 		e.pos(e.x-2, e.y-6, 4, 4);
 114| 		e.start(Speck.factory(Speck.MASK), 0.05f, 20);
 115| 		GLog.p( Messages.get(this, "used"));
 116| 		
 117| 	}
 118| }
 119| 
```


`Succubus.java` (teljes):

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.actors.mobs;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Assets;
  25| import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
  26| import com.shatteredpixel.shatteredpixeldungeon.actors.Actor;
  27| import com.shatteredpixel.shatteredpixeldungeon.actors.Char;
  28| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Barrier;
  29| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Buff;
  30| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Charm;
  31| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Light;
  32| import com.shatteredpixel.shatteredpixeldungeon.effects.FloatingText;
  33| import com.shatteredpixel.shatteredpixeldungeon.effects.Speck;
  34| import com.shatteredpixel.shatteredpixeldungeon.items.Generator;
  35| import com.shatteredpixel.shatteredpixeldungeon.items.Item;
  36| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.Scroll;
  37| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfIdentify;
  38| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfTeleportation;
  39| import com.shatteredpixel.shatteredpixeldungeon.items.scrolls.ScrollOfUpgrade;
  40| import com.shatteredpixel.shatteredpixeldungeon.mechanics.Ballistica;
  41| import com.shatteredpixel.shatteredpixeldungeon.sprites.CharSprite;
  42| import com.shatteredpixel.shatteredpixeldungeon.sprites.SuccubusSprite;
  43| import com.watabou.noosa.audio.Sample;
  44| import com.watabou.utils.Bundle;
  45| import com.watabou.utils.PathFinder;
  46| import com.watabou.utils.Random;
  47| import com.watabou.utils.Reflection;
  48| 
  49| import java.util.ArrayList;
  50| 
  51| public class Succubus extends Mob {
  52| 
  53| 	private int blinkCooldown = 0;
  54| 	
  55| 	{
  56| 		spriteClass = SuccubusSprite.class;
  57| 		
  58| 		HP = HT = 80;
  59| 		defenseSkill = 25;
  60| 		viewDistance = Light.DISTANCE;
  61| 		
  62| 		EXP = 12;
  63| 		maxLvl = 25;
  64| 		
  65| 		loot = Generator.Category.SCROLL;
  66| 		lootChance = 0.33f;
  67| 
  68| 		properties.add(Property.DEMONIC);
  69| 	}
  70| 	
  71| 	@Override
  72| 	public int damageRoll() {
  73| 		return Random.NormalIntRange( 25, 30 );
  74| 	}
  75| 	
  76| 	@Override
  77| 	public int attackProc( Char enemy, int damage ) {
  78| 		damage = super.attackProc( enemy, damage );
  79| 		
  80| 		if (enemy.buff(Charm.class) != null ){
  81| 			int shield = (HP - HT) + (5 + damage);
  82| 			if (shield > 0){
  83| 				HP = HT;
  84| 				if (shield < 5){
  85| 					sprite.showStatusWithIcon(CharSprite.POSITIVE, Integer.toString(5-shield), FloatingText.HEALING);
  86| 				}
  87| 
  88| 				Buff.affect(this, Barrier.class).setShield(shield);
  89| 				sprite.showStatusWithIcon(CharSprite.POSITIVE, Integer.toString(shield), FloatingText.SHIELDING);
  90| 			} else {
  91| 				HP += 5 + damage;
  92| 				sprite.showStatusWithIcon(CharSprite.POSITIVE, "5", FloatingText.HEALING);
  93| 			}
  94| 			if (Dungeon.level.heroFOV[pos]) {
  95| 				Sample.INSTANCE.play( Assets.Sounds.CHARMS );
  96| 			}
  97| 		} else if (Random.Int( 3 ) == 0) {
  98| 			Charm c = Buff.affect( enemy, Charm.class, Charm.DURATION/2f );
  99| 			c.object = id();
 100| 			c.ignoreNextHit = true; //so that the -5 duration from succubus hit is ignored
 101| 			if (Dungeon.level.heroFOV[enemy.pos]) {
 102| 				enemy.sprite.centerEmitter().start(Speck.factory(Speck.HEART), 0.2f, 5);
 103| 				Sample.INSTANCE.play(Assets.Sounds.CHARMS);
 104| 			}
 105| 		}
 106| 		
 107| 		return damage;
 108| 	}
 109| 	
 110| 	@Override
 111| 	protected boolean getCloser( int target ) {
 112| 		if (fieldOfView[target] && Dungeon.level.distance( pos, target ) > 2 && blinkCooldown <= 0 && !rooted) {
 113| 			
 114| 			if (blink( target )) {
 115| 				spend(-1 / speed());
 116| 				return true;
 117| 			} else {
 118| 				return false;
 119| 			}
 120| 			
 121| 		} else {
 122| 
 123| 			blinkCooldown--;
 124| 			return super.getCloser( target );
 125| 			
 126| 		}
 127| 	}
 128| 	
 129| 	private boolean blink( int target ) {
 130| 		
 131| 		Ballistica route = new Ballistica( pos, target, Ballistica.PROJECTILE);
 132| 		int cell = route.collisionPos;
 133| 
 134| 		//can't occupy the same cell as another char, so move back one.
 135| 		if (Actor.findChar( cell ) != null && cell != this.pos)
 136| 			cell = route.path.get(route.dist-1);
 137| 
 138| 		if (Dungeon.level.avoid[ cell ] || (properties().contains(Property.LARGE) && !Dungeon.level.openSpace[cell])){
 139| 			ArrayList<Integer> candidates = new ArrayList<>();
 140| 			for (int n : PathFinder.NEIGHBOURS8) {
 141| 				cell = route.collisionPos + n;
 142| 				if (Dungeon.level.passable[cell]
 143| 						&& Actor.findChar( cell ) == null
 144| 						&& (!properties().contains(Property.LARGE) || Dungeon.level.openSpace[cell])) {
 145| 					candidates.add( cell );
 146| 				}
 147| 			}
 148| 			if (candidates.size() > 0)
 149| 				cell = Random.element(candidates);
 150| 			else {
 151| 				blinkCooldown = Random.IntRange(4, 6);
 152| 				return false;
 153| 			}
 154| 		}
 155| 		
```


`Piranha.java` (teljes):

```java
   1| /*
   2|  * Pixel Dungeon
   3|  * Copyright (C) 2012-2015 Oleg Dolya
   4|  *
   5|  * Shattered Pixel Dungeon
   6|  * Copyright (C) 2014-2026 Evan Debenham
   7|  *
   8|  * This program is free software: you can redistribute it and/or modify
   9|  * it under the terms of the GNU General Public License as published by
  10|  * the Free Software Foundation, either version 3 of the License, or
  11|  * (at your option) any later version.
  12|  *
  13|  * This program is distributed in the hope that it will be useful,
  14|  * but WITHOUT ANY WARRANTY; without even the implied warranty of
  15|  * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  16|  * GNU General Public License for more details.
  17|  *
  18|  * You should have received a copy of the GNU General Public License
  19|  * along with this program.  If not, see <http://www.gnu.org/licenses/>
  20|  */
  21| 
  22| package com.shatteredpixel.shatteredpixeldungeon.actors.mobs;
  23| 
  24| import com.shatteredpixel.shatteredpixeldungeon.Badges;
  25| import com.shatteredpixel.shatteredpixeldungeon.Dungeon;
  26| import com.shatteredpixel.shatteredpixeldungeon.Statistics;
  27| import com.shatteredpixel.shatteredpixeldungeon.actors.Char;
  28| import com.shatteredpixel.shatteredpixeldungeon.actors.blobs.Electricity;
  29| import com.shatteredpixel.shatteredpixeldungeon.actors.blobs.Freezing;
  30| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.BlobImmunity;
  31| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Burning;
  32| import com.shatteredpixel.shatteredpixeldungeon.actors.buffs.Levitation;
  33| import com.shatteredpixel.shatteredpixeldungeon.actors.hero.Hero;
  34| import com.shatteredpixel.shatteredpixeldungeon.effects.Speck;
  35| import com.shatteredpixel.shatteredpixeldungeon.items.food.MysteryMeat;
  36| import com.shatteredpixel.shatteredpixeldungeon.items.trinkets.RatSkull;
  37| import com.shatteredpixel.shatteredpixeldungeon.sprites.PiranhaSprite;
  38| import com.watabou.utils.BArray;
  39| import com.watabou.utils.PathFinder;
  40| import com.watabou.utils.Random;
  41| 
  42| public class Piranha extends Mob {
  43| 	
  44| 	{
  45| 		spriteClass = PiranhaSprite.class;
  46| 
  47| 		baseSpeed = 2f;
  48| 		
  49| 		EXP = 0;
  50| 		
  51| 		loot = MysteryMeat.class;
  52| 		lootChance = 1f;
  53| 		
  54| 		SLEEPING = new Sleeping();
  55| 		WANDERING = new Wandering();
  56| 		HUNTING = new Hunting();
  57| 		
  58| 		state = SLEEPING;
  59| 
  60| 	}
  61| 	
  62| 	public Piranha() {
  63| 		super();
  64| 		
  65| 		HP = HT = 10 + Dungeon.depth * 5;
  66| 		defenseSkill = 10 + Dungeon.depth * 2;
  67| 	}
  68| 	
  69| 	@Override
  70| 	protected boolean act() {
  71| 		
  72| 		if (!Dungeon.level.water[pos] || flying) {
  73| 			if (sprite != null && buff(Levitation.class) != null){
  74| 				sprite.emitter().burst(Speck.factory( Speck.JET ), 10);
  75| 			}
  76| 			dieOnLand();
  77| 			return true;
  78| 		} else {
  79| 			return super.act();
  80| 		}
  81| 	}
  82| 	
  83| 	@Override
  84| 	public int damageRoll() {
  85| 		return Random.NormalIntRange( Dungeon.depth, 4 + Dungeon.depth * 2 );
  86| 	}
  87| 	
  88| 	@Override
  89| 	public int attackSkill( Char target ) {
  90| 		return 20 + Dungeon.depth * 2;
  91| 	}
  92| 	
  93| 	@Override
  94| 	public int drRoll() {
  95| 		return super.drRoll() + Random.NormalIntRange(0, Dungeon.depth);
  96| 	}
  97| 
  98| 	@Override
  99| 	public boolean surprisedBy(Char enemy, boolean attacking) {
 100| 		if (enemy == Dungeon.hero && (!attacking || ((Hero)enemy).canSurpriseAttack())){
 101| 			if (fieldOfView == null || fieldOfView.length != Dungeon.level.length()){
 102| 				fieldOfView = new boolean[Dungeon.level.length()];
 103| 				Dungeon.level.updateFieldOfView( this, fieldOfView );
 104| 			}
 105| 			return state == SLEEPING || !fieldOfView[enemy.pos] || enemy.invisible > 0;
 106| 		}
 107| 		return super.surprisedBy(enemy, attacking);
 108| 	}
 109| 
 110| 	public void dieOnLand(){
 111| 		die( null );
 112| 	}
 113| 
 114| 	@Override
 115| 	public void die( Object cause ) {
 116| 		super.die( cause );
 117| 		
 118| 		Statistics.piranhasKilled++;
 119| 		Badges.validatePiranhasKilled();
 120| 	}
```


`YogDzewa.java` és `Tengu.java` kulcskonstansai:

```java
   72| 		HP = HT = 1000;
   74| 		EXP = 50;
  226| 							ch.damage(Random.NormalIntRange(30, 50), new Eye.DeathGaze());
  228| 							ch.damage(Random.NormalIntRange(20, 30), new Eye.DeathGaze());
  232| 							CellEmitter.center(pos).burst(PurpleParticle.BURST, Random.IntRange(1, 2));
  248| 				int beams = 1 + (HT - HP)/400;
  345| 		//extra fast abilities and summons at the final 100 HP
  391| 		int preHP = HP;
  397| 			HP = Math.max(HP, HT - 300 * phase);
  399| 			HP = Math.max(HP, 100);
  401| 		int dmgTaken = preHP - HP;
  408| 		if (phase < 4 && HP <= HT - 300*phase){
  643| 			HP = HT = 20;
  647| 			EXP = 5;
  648| 			maxLvl = -2;
  660| 		public int damageRoll() {
  661| 			return Random.NormalIntRange( 15, 25 );
  666| 			return super.drRoll() + Random.NormalIntRange(0, 4);
  674| 			maxLvl = -2;
  680| 			maxLvl = -2;
  686| 			maxLvl = -2;
```

```java
   55| import com.shatteredpixel.shatteredpixeldungeon.items.TengusMask;
   90| 		HP = HT = Dungeon.isChallenged(Challenges.STRONGER_BOSSES) ? 250 : 200;
   91| 		EXP = 20;
  139| 		int hpBracket = HT / 8;
  141| 		int curbracket = HP / hpBracket;
  143| 		int beforeHitHP = HP;
  147| 		if (HP <= (curbracket-1)*hpBracket){
  148| 			HP = (curbracket-1)*hpBracket + 1;
  151| 		int newBracket =  HP / hpBracket;
  152| 		dmg = beforeHitHP - HP;
  156| 			if (Dungeon.isChallenged(Challenges.STRONGER_BOSSES))   lock.addTime(2*dmg/3f);
  161| 		if (HP == 0 && state == PrisonBossLevel.State.FIGHT_ARENA) {
  180| 		if (state == PrisonBossLevel.State.FIGHT_START && HP <= HT/2){
  181| 			HP = (HT/2);
  215| 			Dungeon.level.drop( new TengusMask(), pos ).sprite.drop();
  256| 			if (level.state() == PrisonBossLevel.State.FIGHT_START) {
  278| 				float fill = 0.9f - 0.5f*((HP-(HT/2f))/(HT/2f));
  335| 			if (HP <= HT/2) BossHealthBar.bleed(true);
  336| 			if (HP == HT) {
  381| 		if (HP <= HT/2) BossHealthBar.bleed(true);
  452| 		if (HP > HT/2) return false;
  460| 			if (targetAbilityUses() - abilitiesUsed >= 4 && !Dungeon.isChallenged(Challenges.STRONGER_BOSSES)){
  502| 			} else if (Dungeon.isChallenged(Challenges.STRONGER_BOSSES)) {
  534| 				if (abilityUsed && abilityToUse != FIRE_ABILITY && Dungeon.isChallenged(Challenges.STRONGER_BOSSES)){
  542| 		if (Dungeon.isChallenged(Challenges.STRONGER_BOSSES)){
  711| 				dropsDownHeap = true;
  993| 					Sample.INSTANCE.play( Assets.Sounds.LIGHTNING );
 1004| 					Sample.INSTANCE.play( Assets.Sounds.LIGHTNING );
 1085| 				if (shocked) Sample.INSTANCE.play( Assets.Sounds.LIGHTNING );
 1105| 				dropsDownHeap = true;
```


### 8.6. Korábbi riportok és a különbségriport viszonya


| Riport | Fájl | Tartalom |
| --- | --- | --- |
| 1. SPD 3.3.8 teljes forráskód-riport | `docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md` | 1887 fájl, 1289 Java fájl és 207 properties teljes bemutatása, nyelvi függelék |
| 2. SBD teljes forráskód-riport | `docs/SBD_TELJES_FORRASKOD_RIPORT.md` | 143 Python + 13 szöveges fájl, RNG-audit, numerikus token-tár |
| 3. Különbségriport (ez a fájl) | `docs/SBD_VS_SPD_3.3.8_KULONBSEGEK_RNG_RIPORT.md` | Rendszerszintű és RNG-különbségek, oldalankénti értékek, teljes RNG-audit függelékek |

## Függelék A — Saját játék teljes RNG-auditja

Minden fájl minden olyan sora, amely véletlenhívásra, esélyre, súlyra, kockadobásra, kritikusra, dropra vagy spawnra utal. A találatokat `>>` jelöli; 2 sor előzetes és 2 sor utólagos kontextus látszik.

#### RNG-audit: `game/bosses/__init__.py` (1 találat)

```python
--- 4–8. sor ---
    4    
    5    
    6 >> def spawn_boss(key: str, x: float, y: float, floor: int):
    7        from game.bosses.dm300 import DM300
    8        from game.bosses.dwarf_king import DwarfKing
```

#### RNG-audit: `game/bosses/base.py` (4 találat)

```python
--- 3–7. sor ---
    3    from __future__ import annotations
    4    
    5 >> from game.core.dice_and_rules import Dice
    6    from game.core.entities import AttackStyle, Monster
    7    
--- 22–26. sor ---
   22            ac: int,
   23            thac0: int,
   24 >>         dice: Dice | None,
   25            reach: float = 1.8,
   26            windup: float = 0.45,
--- 37–44. sor ---
   37        ) -> None:
   38            style = None
   39 >>         if dice is not None:
   40                style = AttackStyle(
   41                    name=f"{name} csapása",
   42 >>                 dice=dice,
   43                    windup=windup,
   44                    cooldown=cooldown,
```

#### RNG-audit: `game/bosses/dm300.py` (12 találat)

```python
--- 18–22. sor ---
   18    
   19    from game.bosses.base import Boss
   20 >> from game.core.dice_and_rules import Dice
   21    from game.core.entities import AttackStyle, Monster
   22    
--- 70–74. sor ---
   70                ac=0,
   71                thac0=13,
   72 >>             dice=Dice(2, 8, 3),
   73                reach=2.1,
   74                windup=0.55,
--- 114–122. sor ---
  114                px = center_x + math.cos(angle) * radius
  115                py = center_y + math.sin(angle) * radius
  116 >>             px, py = engine.level.nearest_walkable(px, py, rng=engine.rng)
  117                crystal = Crystal(px, py, index, engine.level.floor)
  118                crystal.uid = engine.level.next_uid
  119                engine.level.next_uid += 1
  120 >>             engine.spawn_entity(crystal)
  121                self.crystals.append(crystal)
  122            self._sync_crystals(engine, announce=False)
--- 148–153. sor ---
  148            points: list[tuple[float, float]] = []
  149            for index in range(count):
  150 >>             angle = math.tau * index / count + engine.rng.uniform(-0.25, 0.25)
  151 >>             distance = engine.rng.uniform(0.35, 1.0) * spread
  152                px = player.x + math.cos(angle) * distance
  153                py = player.y + math.sin(angle) * distance
--- 157–170. sor ---
  157            points.append((player.x, player.y))
  158            for px, py in points:
  159 >>             engine.spawn_circle(
  160 >>                 px, py, 1.15, engine.rng.uniform(1.05, 1.35),
  161 >>                 Dice(2, 6, 2), self,
  162                    label="DM-300 omlása", color=(212, 176, 96),
  163                    damage_type="physical",
  164                    status_key="stun" if stun_allowed else None,
  165 >>                 status_duration=engine.rng.uniform(2.0, 5.0),
  166                    status_guaranteed=True, save_dc=13, save_stat="DEX",
  167                )
  168 >>             engine.spawn_quake(px, py, radius=1.3, life=0.55)
  169            if stun_allowed:
  170                self.stun_lockout = 6.0
--- 211–215. sor ---
  211            if self.slam_timer <= 0:
  212                interval = max(1.9, 3.5 - 0.32 * self.broken_count)
  213 >>             self.slam_timer = interval * engine.rng.uniform(0.90, 1.15)
  214                self._slam(engine)
  215    
```

#### RNG-audit: `game/bosses/dwarf_king.py` (10 találat)

```python
--- 13–17. sor ---
   13    
   14    from game.bosses.base import Boss
   15 >> from game.core.dice_and_rules import Dice
   16    
   17    
--- 30–34. sor ---
   30                ac=-2,
   31                thac0=12,
   32 >>             dice=Dice(2, 8, 4),
   33                reach=1.9,
   34                windup=0.4,
--- 60–64. sor ---
   60                               "kardjai megmozdulnak.", "boss")
   61                for _ in range(2):
   62 >>                 engine.spawn_near("royal_ghoul", self.x, self.y, 3.5)
   63                self.speed = 2.7
   64            elif phase == 3:
--- 67–71. sor ---
   67                               "boss")
   68                for _ in range(3):
   69 >>                 engine.spawn_near("royal_ghoul", self.x, self.y, 4.0)
   70                self.speed = 3.0
   71                if self.attack is not None:
--- 75–82. sor ---
   75                               "a király minden erejét beveti!", "boss")
   76                for _ in range(4):
   77 >>                 engine.spawn_near("royal_ghoul", self.x, self.y, 4.5)
   78                self.speed = 3.35
   79                if self.attack is not None:
   80 >>                 self.attack = dataclasses.replace(self.attack, dice=Dice(2, 10, 5),
   81                                                      cooldown=0.9, windup=0.32)
   82    
--- 97–101. sor ---
   97                self.summon_timer = max(4.0, 8.0 - self.phase)
   98                if len(self._ghouls(engine)) < limit:
   99 >>                 engine.spawn_near("royal_ghoul", self.x, self.y, 4.0)
  100                    engine.log.add("A Törp Király egy újabb ghoul törpöt idéz!", "boss")
  101    
--- 132–136. sor ---
  132            spot = engine.level.snap_to_floor(target_x, target_y, self.radius)
  133            if spot is not None:
  134 >>             engine.spawn_circle(self.x, self.y, 1.4, 0.25, Dice(1, 4), self,
  135                                    label="A Törp Király kirobbanása",
  136                                    color=(210, 170, 90), save_dc=None)
--- 138–143. sor ---
  138                engine.add_floating(self.x, self.y - 30, "KIRÁLYI ROHAM",
  139                                    (236, 196, 110))
  140 >>         engine.spawn_circle(
  141 >>             self.x, self.y, 2.2, 1.0, Dice(2, 8, 3), self,
  142                label="A Törp Király földrengése", color=(200, 156, 82),
  143                damage_type="physical", status_key="stun", save_dc=15, save_stat="DEX",
```

#### RNG-audit: `game/bosses/goo.py` (4 találat)

```python
--- 13–17. sor ---
   13    
   14    from game.bosses.base import Boss
   15 >> from game.core.dice_and_rules import Dice
   16    
   17    
--- 33–37. sor ---
   33                ac=4,
   34                thac0=15,
   35 >>             dice=Dice(2, 6, 2),
   36                reach=1.9,
   37                windup=0.5,
--- 87–93. sor ---
   87            self.pump_charge = 0.0
   88            self.pump_point = (target.x, target.y)
   89 >>         self.pump_circle = engine.spawn_circle(
   90                target.x, target.y, radius_tiles=self.PUMP_RADIUS_TILES,
   91 >>             delay=self.PUMP_CHARGE_SEC, dice=Dice(3, 8, 3), source=self,
   92                label="Goo robbanó csapása", color=(46, 42, 52),
   93                damage_type="acid", status_key="corrosion",
```

#### RNG-audit: `game/bosses/tengu.py` (13 találat)

```python
--- 12–16. sor ---
   12    from game.bosses.base import Boss
   13    from game.config import TILE
   14 >> from game.core.dice_and_rules import Dice
   15    from game.core.entities import AttackStyle
   16    from game.core.world import Trap
--- 32–36. sor ---
   32                ac=3,
   33                thac0=15,
   34 >>             dice=Dice(1, 6, 2),
   35                reach=8.5,
   36                windup=0.7,
--- 44–48. sor ---
   44            )
   45            self.attack = AttackStyle(
   46 >>             "Súlyozott suriken", Dice(1, 6, 2), 0.7, 1.7, 8.5,
   47                ranged=True, projectile_speed=430.0, color=(200, 200, 230),
   48            )
--- 97–101. sor ---
   97                self.phase_two_done = True
   98                for _ in range(2):
   99 >>                 engine.spawn_near("skeleton", self.x, self.y, 3.0)
  100                engine.log.add("Tengu két csontvázat idéz a füstből.", "boss")
  101                self._activate_traps(engine)
--- 105–109. sor ---
  105                self.teleport_timer = 6.0 if self.phase == 1 else 4.5
  106                old_x, old_y = self.x, self.y
  107 >>             engine.spawn_circle(old_x, old_y, 1.2, 0.25, Dice(1, 4), self,
  108                                    label="Tengu füstjele", color=(120, 120, 140),
  109                                    save_dc=None)
--- 122–127. sor ---
  122                    ox = math.cos(offset_angle) * 55
  123                    oy = math.sin(offset_angle) * 55
  124 >>                 engine.spawn_circle(
  125 >>                     player.x + ox, player.y + oy, 1.6, 1.3, Dice(2, 6, 2), self,
  126                        label="Tengu füstbombája", color=(150, 130, 170),
  127                        damage_type="fire", save_dc=14, save_stat="DEX",
--- 140–148. sor ---
  140            los = getattr(level, "has_los", None)
  141            can_stand = getattr(level, "can_stand", None)
  142 >>         rng = getattr(engine, "rng", None)
  143 >>         if callable(los) and callable(can_stand) and rng is not None:
  144                for _ in range(14):
  145 >>                 angle = rng.uniform(0, math.tau)
  146 >>                 distance = rng.uniform(4.0, 9.0) * 32
  147                    nx = player.x + math.cos(angle) * distance
  148                    ny = player.y + math.sin(angle) * distance
--- 163–167. sor ---
  163            else:
  164                spot = level.snap_to_floor(self.x, self.y, 8) or (cx, cy)
  165 >>         level.drop_item("tengu_mask", "consumable", spot[0], spot[1])
  166            engine.log.add("Tengu maszkja a földre hullik - vedd fel és használd "
  167                           "a hátizsákból.", "boss")
--- 177–181. sor ---
  177                ty = player.y + math.sin(angle) * 2.4 * 32
  178                engine.level.traps.append(
  179 >>                 Trap(tx, ty, "spike", "Tengu tőrcsapdája", Dice(2, 6), 14, "physical")
  180                )
  181            engine.log.add("Tengu csapdákat aktivál a talajon - figyelj a lábad alá!", "boss")
```

#### RNG-audit: `game/bosses/yog_dzewa.py` (19 találat)

```python
--- 13–17. sor ---
   13    from game.bosses.base import Boss
   14    from game.config import YOG_HITBOX_RADIUS, YOG_MODEL_SCALE
   15 >> from game.core.dice_and_rules import Dice
   16    from game.core.entities import AttackStyle, Monster
   17    
--- 25–29. sor ---
   25        radius = 15
   26        color = (170, 120, 190)
   27 >>     dice = Dice(2, 8, 3)
   28        damage_type = "physical"
   29        status_key = None
--- 36–40. sor ---
   36            style = AttackStyle(
   37                name=f"{self.display_name} csapása",
   38 >>             dice=self.dice,
   39                windup=0.35,
   40                cooldown=1.2,
--- 91–95. sor ---
   91        speed = 1.8
   92        color = (150, 120, 80)
   93 >>     dice = Dice(2, 8, 4)
   94        attack_range = 1.9
   95    
--- 99–104. sor ---
   99        def pattern(self, engine) -> None:
  100            player = engine.player
  101 >>         engine.spawn_circle(
  102 >>             player.x, player.y, 2.0, 1.2, Dice(2, 8, 3), self,
  103                label="Föld Ökle: földrengés", color=(170, 130, 80),
  104                damage_type="physical", status_key="root",
--- 115–119. sor ---
  115        speed = 2.6
  116        color = (220, 110, 50)
  117 >>     dice = Dice(2, 6, 3)
  118        damage_type = "fire"
  119        status_key = "burn"
--- 139–143. sor ---
  139        speed = 2.8
  140        color = (130, 90, 190)
  141 >>     dice = Dice(2, 6, 2)
  142        damage_type = "necrotic"
  143        status_key = "blind"
--- 152–157. sor ---
  152        def pattern(self, engine) -> None:
  153            player = engine.player
  154 >>         engine.spawn_circle(
  155 >>             player.x, player.y, 2.6, 1.1, Dice(2, 6, 2), self,
  156                label="Sötétség Ökle: árnyékrobbanás", color=(140, 90, 200),
  157                damage_type="necrotic", status_key="blind", save_dc=15, save_stat="WIS",
--- 167–171. sor ---
  167        speed = 2.4
  168        color = (180, 70, 90)
  169 >>     dice = Dice(2, 6, 4)
  170        status_key = "weaken"
  171    
--- 174–178. sor ---
  174    
  175        def pattern(self, engine) -> None:
  176 >>         engine.spawn_near("yog_spawn", self.x, self.y, 2.5)
  177            if self.hp < self.max_hp:
  178                healed = min(10, self.max_hp - self.hp)
--- 203–207. sor ---
  203                ac=2,
  204                thac0=12,
  205 >>             dice=None,
  206                speed=0.0,
  207                radius=YOG_HITBOX_RADIUS,
--- 228–239. sor ---
  228            return 0.15 if self.shielded else 1.0
  229    
  230 >>     def spawn_fist(self, engine, kind: str) -> YogFist:
  231            cls = FIST_CLASSES[kind]
  232            angle = (len(self.fists) + 1) * (math.tau / 5) + 0.4
  233            fx = self.x + math.cos(angle) * 6.0 * 32
  234            fy = self.y + math.sin(angle) * 6.0 * 32
  235 >>         fx, fy = engine.level.nearest_walkable(fx, fy, rng=engine.rng)
  236            fist = cls(fx, fy, engine.level.floor, owner=self)
  237 >>         engine.spawn_entity(fist)
  238            self.fists.append(fist)
  239            engine.log.add(f"Yog-Dzewa kinyújtja a {fist.display_name}-t! Amíg él, a szem csak 15% sebzést kap.", "boss")
--- 245–249. sor ---
  245                if ratio <= threshold and kind not in self.spawned:
  246                    self.spawned.add(kind)
  247 >>                 self.spawn_fist(engine, kind)
  248    
  249        def update_boss(self, dt: float, engine) -> None:
--- 279–284. sor ---
  279                for index in range(beams):
  280                    offset = (index - (beams - 1) / 2) * 0.42
  281 >>                 engine.spawn_beam(
  282 >>                     self, base_angle + offset, 60 * 32, 2.1, Dice(4, 10, 2),
  283                        label="Yog-Dzewa lézersugara", color=(230, 80, 220), width=24,
  284                        damage_type="necrotic", save_dc=16, save_stat="DEX",
```

#### RNG-audit: `game/config.py` (1 találat)

```python
--- 26–30. sor ---
   26    DEFAULT_RULES = {
   27        "attack_mode": "thac0",   # "thac0" (AD&D 2e, lower AC is better) or "ascending"
   28 >>     "crit_multiplier": 2,     # critical hits roll the damage dice twice
   29        "nat20_auto_hit": True,
   30        "nat1_auto_miss": True,
```

#### RNG-audit: `game/core/combat_engine.py` (140 találat)

```python
--- 17–26. sor ---
   17    
   18    import math
   19 >> import random
   20    from dataclasses import dataclass, field, replace
   21    
   22    from game.config import TILE
   23    from game.core.dice_and_rules import (
   24 >>     Dice,
   25        DiceRoller,
   26        attack_roll,
--- 53–57. sor ---
   53    
   54    # Succubus: a demoness who blinks next to a hero she sees 3-6 tiles away, and
   55 >> # who has one chance in three to charm him while doing it.
   56    SUCCUBUS_BLINK_COOLDOWN = 10.0
   57    SUCCUBUS_CHARM_CHANCE = 0.33
--- 84–88. sor ---
   84        team: str
   85        source: Entity | None
   86 >>     dice: Dice
   87        color: tuple[int, int, int]
   88        damage_type: str = "physical"
--- 111–115. sor ---
  111        radius: float
  112        delay: float
  113 >>     dice: Dice
  114        source: Entity | None
  115        color: tuple[int, int, int]
--- 140–144. sor ---
  140        width: float
  141        delay: float
  142 >>     dice: Dice
  143        source: Entity | None
  144        color: tuple[int, int, int]
--- 216–220. sor ---
  216            self.log = log
  217            self.roller = DiceRoller(seed)
  218 >>         self.rng = random.Random(seed)
  219            self.time = 0.0
  220            self.projectiles: list[Projectile] = []
--- 248–252. sor ---
  248            self.rules = {
  249                "attack_mode": "thac0",
  250 >>             "crit_multiplier": 2,
  251                "nat20_auto_hit": True,
  252                "nat1_auto_miss": True,
--- 356–361. sor ---
  356    
  357        def _crit_multiplier(self, attacker: Entity) -> int:
  358 >>         base = int(self.rules.get("crit_multiplier", 2))
  359 >>         scaler = getattr(attacker, "crit_multiplier", None)
  360            if callable(scaler):
  361                return int(scaler(base))
--- 379–383. sor ---
  379                    self.quakes.remove(quake)
  380    
  381 >>     def spawn_quake(self, x: float, y: float, radius: float = 2.4,
  382                        life: float = 0.7, color: tuple[int, int, int] = (206, 170, 96)) -> None:
  383            """A short dust ring for a ground slam (no gameplay effect)."""
--- 398–402. sor ---
  398                    self.heal_bursts.remove(burst)
  399    
  400 >>     def spawn_heal_effect(self, entity, amount: float = 1.0) -> HealBurst:
  401            """Show the red '+' healing motes around ``entity``."""
  402            burst = HealBurst(entity.x, entity.y, strength=max(0.6, min(3.0, amount / 8.0)))
--- 419–423. sor ---
  419                    self.level_up_fx.remove(effect)
  420    
  421 >>     def spawn_level_up_star(self, entity=None) -> dict:
  422            """Start the level-up star at the hero's centre (visual only)."""
  423            target = entity if entity is not None else self.player
--- 433–440. sor ---
  433            leveled = self.player.gain_xp(amount, self.roller, self.log)
  434            if leveled:
  435 >>             self.spawn_level_up_star(self.player)
  436            return leveled
  437    
  438 >>     def spawn_curse_smoke(self, entity, mode: str = "in",
  439                              life: float = 1.8) -> dict:
  440            """Black smoke sinking into the hero, or white smoke leaving it."""
--- 499–503. sor ---
  499            style = AttackStyle(
  500                name=item_name(key),
  501 >>             dice=player.upgraded_dice(key),
  502                windup=0.0,
  503                cooldown=0.45,
--- 549–553. sor ---
  549                self.log.add(f"{name}: {remaining} találat van még benne.", "system")
  550            spot = self.level.snap_to_floor(x, y, 8) or (x, y)
  551 >>         self.level.drop_item(key, "weapon", spot[0], spot[1], dropped=True)
  552            self.add_floating(spot[0], spot[1] - 22, "FÖLDÖN", (204, 194, 166))
  553            self.log.add(f"{name} a földre hullott (F: felvétel).", "loot")
--- 715–719. sor ---
  715                if entity.is_player:
  716                    for healed in entity.tick_heal_queue(dt):
  717 >>                     self.spawn_heal_effect(entity, healed)
  718                        self.add_floating(entity.x, entity.y - 22, f"+{healed}",
  719                                          (238, 118, 118))
--- 777–781. sor ---
  777            if not player.alive:
  778                return
  779 >>         spot = self.level.nearest_walkable(player.x, player.y, rng=self.rng)
  780            player.x, player.y = spot
  781            player.z = 0.0
--- 838–842. sor ---
  838            """Start the hero's class ability identified by ``key``.
  839    
  840 >>         The ability data (dice, cooldown, scaling, status) comes from
  841            :mod:`game.data.abilities`; this method only validates the command and
  842            starts the windup.  The actual effect resolves in ``_resolve_ability``.
--- 866–870. sor ---
  866                return False
  867            style = AttackStyle(
  868 >>             ability.name, Dice(*ability.dice), ability.windup, ability.cooldown,
  869                reach=ability.reach,
  870                ranged=ability.kind in ("projectile", "trap"),
--- 1021–1028. sor ---
 1021                    self.log.add(f"{item.name}: a fájdalom enyhül ({', '.join(eased)}).",
 1022                                 "magic")
 1023 >>             self.spawn_heal_effect(player, total)
 1024            elif item.kind == "heal":
 1025 >>             # Scrolls and other dice-based cures keep their own roll.
 1026 >>             rolled = self.roller.roll_dice(item.dice)
 1027                healed = player.heal(rolled.total)
 1028                player.statuses.remove("bleed")
--- 1030–1041. sor ---
 1030                             f"({player.hp}/{player.max_hp}).", "magic")
 1031                self.add_floating(player.x, player.y - 26, f"+{healed}", (110, 220, 120))
 1032 >>             self.spawn_heal_effect(player, rolled.total)
 1033            if item.kind == "food":
 1034 >>             rolled = self.roller.roll_dice(item.dice)
 1035                healed = player.heal(rolled.total)
 1036                self.log.add(f"{item.name}: {rolled.detail()} = {healed} HP gyógyulás "
 1037                             f"({player.hp}/{player.max_hp}).", "magic")
 1038                self.add_floating(player.x, player.y - 26, f"+{healed}", (110, 220, 120))
 1039 >>             self.spawn_heal_effect(player, rolled.total)
 1040                satiety = {"meat": 120.0, "fruit": 60.0,
 1041                           "bread": 30.0, "ration": 300.0}.get(key, 30.0)
--- 1058–1062. sor ---
 1058                self.add_floating(player.x, player.y - 26, "MÉREGTELEN", (120, 210, 120))
 1059            elif item.kind == "holy":
 1060 >>             rolled = self.roller.roll_dice(item.dice)
 1061                self.log.add(f"{item.name}: szent fény ({rolled.detail()}).", "magic")
 1062                for entity in self.all_entities():
--- 1188–1192. sor ---
 1188                    if result is not None:
 1189                        lifted.append(item_name(result[0]))
 1190 >>             self.spawn_curse_smoke(player, "out")
 1191                self.log.add(f"{item.name}: minden átok lefoszlott "
 1192                             f"({', '.join(lifted) or ', '.join(removed) or 'nem volt aktív átok'}).",
--- 1207–1212. sor ---
 1207                spot = None
 1208                for _ in range(240):
 1209 >>                 tx = self.rng.randint(2, len(self.level.tiles[0]) - 3)
 1210 >>                 ty = self.rng.randint(2, len(self.level.tiles) - 3)
 1211                    px, py = (tx + 0.5) * TILE, (ty + 0.5) * TILE
 1212                    if self.level.can_stand(px, py, player.radius):
--- 1313–1322. sor ---
 1313            """Resolve one class ability after its windup finished."""
 1314            mod = max(0, attacker.stat_mod(ability.scale)) * max(1, ability.scale_mult)
 1315 >>         dice = Dice(*ability.dice)
 1316            kind = ability.kind
 1317            if kind == "strike":
 1318 >>             self._ability_strike(attacker, pending, ability, dice, mod)
 1319            elif kind == "projectile":
 1320 >>             self.fire_projectile(attacker, pending.style, pending.aim, dice=dice,
 1321                                     damage_type=ability.damage_type,
 1322                                     status_key=ability.status_key, color=ability.color,
--- 1325–1333. sor ---
 1325                             "magic")
 1326            elif kind == "nova":
 1327 >>             self._ability_nova(attacker, ability, dice, mod)
 1328            elif kind == "chain":
 1329 >>             self._ability_chain(attacker, pending, ability, dice, mod)
 1330            elif kind == "trap":
 1331 >>             self._ability_trap(attacker, pending, ability, dice)
 1332            elif kind == "mark":
 1333                self._ability_mark(attacker, pending, ability)
--- 1354–1358. sor ---
 1354                self._ability_dash(attacker, pending, ability)
 1355    
 1356 >>     def _ability_strike(self, attacker, pending, ability, dice, mod) -> None:
 1357            target = pending.target
 1358            aim = pending.aim or (attacker.x, attacker.y)
--- 1368–1372. sor ---
 1368                return
 1369            self._melee_attack(attacker, target, pending.style, label=ability.name,
 1370 >>                            bonus_damage=mod, force_crit=ability.crit,
 1371                               status_key=ability.status_key,
 1372                               status_duration=ability.status_duration, status_dc=14)
--- 1378–1382. sor ---
 1378                self.add_floating(attacker.x, attacker.y - 30, "PAJZS", (120, 200, 230))
 1379    
 1380 >>     def _ability_nova(self, attacker, ability, dice, mod) -> None:
 1381            radius = ability.radius * TILE
 1382            hits = 0
--- 1387–1391. sor ---
 1387                    continue
 1388                hits += 1
 1389 >>             self._ability_damage(attacker, enemy, dice, mod, ability)
 1390                if ability.status_key and enemy.alive:
 1391                    self.try_status(enemy, ability.status_key, dc=14, stat="CON",
--- 1400–1404. sor ---
 1400            self.add_floating(attacker.x, attacker.y - 34, ability.name.upper(), ability.color)
 1401    
 1402 >>     def _ability_chain(self, attacker, pending, ability, dice, mod) -> None:
 1403            aim = pending.aim or (attacker.x, attacker.y)
 1404            candidates = [e for e in self.all_entities()
--- 1413–1417. sor ---
 1413                if not self.level.has_los((attacker.x, attacker.y), (target.x, target.y)):
 1414                    continue
 1415 >>             self._ability_damage(attacker, target, dice, mod, ability, save_dc=14)
 1416                hits += 1
 1417            if hits:
--- 1420–1429. sor ---
 1420                self.log.add(f"{ability.name}: nincs célpont a hatótávon.", "magic")
 1421    
 1422 >>     def _ability_trap(self, attacker, pending, ability, dice) -> None:
 1423            spot = self.level.snap_to_floor(pending.aim[0], pending.aim[1], 8)
 1424            if spot is None:
 1425                spot = (attacker.x, attacker.y)
 1426 >>         self.spawn_circle(spot[0], spot[1], radius_tiles=ability.radius,
 1427 >>                           delay=ability.duration or 1.0, dice=dice, source=attacker,
 1428                              label=ability.name, color=ability.color,
 1429                              damage_type=ability.damage_type,
--- 1498–1505. sor ---
 1498            self.add_floating(attacker.x, attacker.y - 30, "ÁRNYÉK", ability.color)
 1499    
 1500 >>     def _ability_damage(self, attacker, target, dice, mod, ability, *,
 1501                            save_dc: int | None = None, save_stat: str = "DEX") -> int:
 1502            bonus = mod + (4 if target.statuses.has("marked") else 0)
 1503 >>         damage = roll_damage(self.roller, dice, buff_mod=bonus,
 1504                                 flat_dr=target.flat_dr, resist_pct=target.resist_pct)
 1505            amount = damage.final
--- 1568–1590. sor ---
 1568                return
 1569    
 1570 >>         # Kensai proficiency: the extra critical chance turns a hit critical.
 1571            if getattr(attacker, "is_player", False):
 1572 >>             crit_chance = 0.0
 1573                chance_fn = getattr(attacker, "proficiency_crit_chance", None)
 1574                if callable(chance_fn):
 1575 >>                 crit_chance = float(chance_fn())
 1576 >>             if not result.crit and crit_chance > 0.0 and \
 1577 >>                     self.roller.chance(min(0.5, crit_chance)):
 1578 >>                 result.crit = True
 1579                    self.add_floating(target.x, target.y - 44, "KRITIKUS", (240, 196, 110))
 1580    
 1581            marked_bonus = 4 if target.statuses.has("marked") else 0
 1582 >>         crit = result.crit or force_crit
 1583            kai_active = bool(getattr(attacker, "is_player", False)
 1584                              and not style.ranged and attacker.statuses.has("kai"))
 1585            if kai_active:
 1586                # Kai: every landed blow deals the upper limit of the upgraded
 1587 >>             # weapon's damage band (e.g. dagger +3 -> its highest roll).
 1588 >>             high = (style.dice.count * style.dice.sides + style.dice.bonus
 1589                        + attacker.damage_bonus() + bonus_damage + marked_bonus)
 1590                raw = max(1, int(high))
--- 1594–1598. sor ---
 1594                self.log.add(f"KAI: {final} sebzés (felső határ) -", "damage")
 1595                self.apply_damage(target, final, style.damage_type, attacker,
 1596 >>                               crit=False, show=True)
 1597                self.add_floating(target.x, target.y - 26, f"-{final}", (244, 70, 60))
 1598                final_damage = final
... további találatok elhagyva ebben a fájlban ...
```

#### RNG-audit: `game/core/dev_console.py` (16 találat)

```python
--- 59–67. sor ---
   59    def item_choices(player=None) -> list[str]:
   60        """Keys and names together, for the completion list."""
   61 >>     choices = item_keys()
   62        for name in item_names(player):
   63 >>         if name not in choices:
   64 >>             choices.append(name)
   65 >>     return choices
   66    
   67    
--- 148–170. sor ---
  148        def complete(self, player=None) -> None:
  149            """Tab: fill in the first match, or the common start of all matches."""
  150 >>         choices = self.suggestions(player)
  151 >>         if not choices:
  152                return
  153            head, sep, word = self.buffer.rpartition(" ")
  154            prefix = head + sep
  155            lowered = word.lower()
  156 >>         if len(choices) == 1:
  157 >>             choice = choices[0]
  158            else:
  159 >>             choice = choices[0]
  160 >>             for other in choices[1:]:
  161                    cut = 0
  162 >>                 while (cut < len(choice) and cut < len(other)
  163 >>                        and choice[cut].lower() == other[cut].lower()):
  164                        cut += 1
  165 >>                 choice = choice[:cut]
  166 >>         if choice.lower() == lowered:
  167 >>             choice = choices[0]
  168 >>         self.buffer = prefix + choice
  169    
  170        # --- commands --------------------------------------------------------
```

#### RNG-audit: `game/core/dice_and_rules.py` (50 találat)

```python
--- 1–6. sor ---
    1 >> """Dice and AD&D 2e inspired combat math.
    2    
    3    Everything in this module is pure Python: no pygame, no wall clock, no global
    4 >> random state.  All randomness flows through :class:`DiceRoller`, which is
    5    seedable, so every rule here is deterministic and unit-testable.
    6    
--- 9–19. sor ---
    9    * ability modifier   ``mod(S) = floor((S - 10) / 2)``
   10    * armor class        ``AC_eff = AC_base + armor_mod - DEX_bonus + misc``
   11 >> * THAC0 hit roll     ``roll = d20 + STR_hit + PROF + MISC``
   12 >>                      hit if ``roll >= THAC0 - AC_eff``  (nat 20 hit, nat 1 miss)
   13 >> * ascending mode     hit if ``roll >= 20 - AC_eff`` (equivalent threshold,
   14                         exposed as a rules toggle)
   15 >> * damage             ``max(1, dice + STR_dmg + weapon + buff)``, doubled dice on crit
   16    * mitigation         ``max(0, floor((raw - flat_dr) * (1 - resist)))``
   17 >> * saving throw       success if ``d20 + save_bonus + stat_mod >= DC``
   18    """
   19    
--- 21–30. sor ---
   21    
   22    import math
   23 >> import random
   24    import re
   25    from dataclasses import dataclass, field
   26    
   27    # ---------------------------------------------------------------------------
   28 >> # Dice notation
   29    # ---------------------------------------------------------------------------
   30    
--- 35–40. sor ---
   35    
   36    @dataclass(frozen=True)
   37 >> class Dice:
   38 >>     """A parsed ``NdM + K`` dice expression."""
   39    
   40        count: int
--- 44–48. sor ---
   44        def __post_init__(self) -> None:
   45            if self.count < 1 or self.count > MAX_DICE:
   46 >>             raise ValueError(f"dice count out of range: {self.count}")
   47            if self.sides not in ALLOWED_SIDES:
   48                raise ValueError(f"unsupported die size: d{self.sides}")
--- 56–68. sor ---
   56            return text
   57    
   58 >>     def with_count(self, count: int) -> "Dice":
   59 >>         return Dice(count, self.sides, self.bonus)
   60    
   61    
   62 >> def parse_dice(text: str) -> Dice:
   63 >>     """Parse ``"2d6+3"`` / ``"d20"`` / ``"1d8 - 1"`` into :class:`Dice`."""
   64        match = _DICE_RE.match(text or "")
   65        if not match:
   66 >>         raise ValueError(f"invalid dice notation: {text!r}")
   67        count = int(match.group(1) or 1)
   68        sides = int(match.group(2))
--- 70–81. sor ---
   70        if match.group(3):
   71            bonus = int(match.group(4)) * (1 if match.group(3) == "+" else -1)
   72 >>     return Dice(count, sides, bonus)
   73    
   74    
   75    @dataclass
   76    class Roll:
   77 >>     """The concrete result of rolling a :class:`Dice` expression."""
   78    
   79 >>     dice: list[int]
   80        sides: int
   81        bonus: int = 0
--- 84–101. sor ---
   84        @property
   85        def total(self) -> int:
   86 >>         return sum(self.dice) + self.bonus
   87    
   88        def detail(self) -> str:
   89 >>         faces = ", ".join(str(v) for v in self.dice)
   90            mod = f"{self.bonus:+d}" if self.bonus else ""
   91 >>         return f"{len(self.dice)}d{self.sides}[{faces}]{mod}"
   92    
   93    
   94    class DiceRoller:
   95 >>     """Seedable RNG wrapper.  One instance per run keeps rolls reproducible."""
   96    
   97        def __init__(self, seed: int | None = None) -> None:
   98            self.seed = seed
   99 >>         self._rng = random.Random(seed)
  100            self.history: list[Roll] = []
  101            self.roll_count = 0
--- 105–114. sor ---
  105                raise ValueError("a die needs at least two sides")
  106            self.roll_count += 1
  107 >>         return self._rng.randint(1, sides)
  108    
  109 >>     def d20(self) -> int:
  110            return self.die(20)
  111    
  112 >>     def roll(self, count: int, sides: int, bonus: int = 0, label: str = "") -> Roll:
  113            faces = [self.die(sides) for _ in range(count)]
  114            result = Roll(faces, sides, bonus, label)
--- 118–129. sor ---
  118            return result
  119    
  120 >>     def roll_dice(self, dice: Dice, label: str = "") -> Roll:
  121 >>         return self.roll(dice.count, dice.sides, dice.bonus, label)
  122    
  123        def roll_notation(self, notation: str, label: str = "") -> Roll:
  124            return self.roll_dice(parse_dice(notation), label)
  125    
  126 >>     def chance(self, probability: float) -> bool:
  127 >>         return self._rng.random() < probability
  128    
  129    
--- 180–184. sor ---
  180        threshold: int
  181        hit: bool
  182 >>     crit: bool
  183        fumble: bool
  184        ac: int
--- 190–194. sor ---
  190            """Plain combat line, without die notation or target numbers."""
  191            who = f"{attacker} -> {target}: " if attacker or target else ""
  192 >>         if self.crit:
  193                verdict = "KRITIKUS TALÁLAT"
  194            elif self.fumble:
--- 213–219. sor ---
  213        nat1_auto_miss: bool = True,
  214    ) -> AttackRoll:
  215 >>     """Roll a d20 attack.
  216    
  217 >>     ``mode="thac0"``: hit when ``roll >= THAC0 - AC``.
  218        ``mode="ascending"``: classic attack-bonus mode; AC is converted with
  219        ``asc_ac = 20 - AC`` so the same descending AC values can be reused.
--- 221–231. sor ---
  221        if mode not in ("thac0", "ascending"):
  222            raise ValueError(f"unknown attack mode: {mode}")
  223 >>     natural = roller.d20()
  224        total = natural + int(str_hit_mod) + int(prof_bonus) + int(misc_bonus)
  225        threshold = int(thac0) - int(ac) if mode == "thac0" else 20 - int(ac)
  226        hit = total >= threshold
  227 >>     crit = natural == 20
  228        fumble = natural == 1
  229 >>     if crit and nat20_auto_hit:
  230            hit = True
  231        if fumble and nat1_auto_miss:
--- 236–240. sor ---
  236            threshold=threshold,
  237            hit=hit,
  238 >>         crit=crit,
  239            fumble=fumble,
  240            ac=int(ac),
--- 253–257. sor ---
  253        raw: int
  254        final: int
  255 >>     dice: Roll
  256        str_mod: int
  257        weapon_mod: int
--- 259–263. sor ---
  259        flat_dr: int
  260        resist_pct: float
  261 >>     crit: bool
  262    
  263        def describe(self) -> str:
--- 268–272. sor ---
  268                if blocked:
  269                    text += f" ({blocked} felfogva)"
  270 >>         if self.crit:
  271                text += " - KRITIKUS"
  272            return text
--- 275–285. sor ---
  275    def roll_damage(
  276        roller: DiceRoller,
  277 >>     dice: Dice,
  278        *,
  279        str_mod: int = 0,
  280        weapon_mod: int = 0,
  281        buff_mod: int = 0,
  282 >>     crit: bool = False,
  283 >>     crit_multiplier: int = 2,
  284        flat_dr: int = 0,
  285        resist_pct: float = 0.0,
--- 287–292. sor ---
  287    ) -> DamageRoll:
  288        """Roll damage, apply critical doubling, then flat DR and percent resist."""
  289 >>     count = dice.count * (max(1, crit_multiplier) if crit else 1)
  290 >>     rolled = roller.roll(count, dice.sides, dice.bonus)
  291        raw = rolled.total + int(str_mod) + int(weapon_mod) + int(buff_mod)
  292        raw = max(int(min_damage), raw)
--- 294–298. sor ---
  294        resist = min(0.95, max(0.0, float(resist_pct)))
  295        final = max(0, math.floor(after_dr * (1.0 - resist)))
  296 >>     return DamageRoll(raw, final, rolled, int(str_mod), int(weapon_mod), int(buff_mod), int(flat_dr), resist, crit)
  297    
  298    
--- 329–333. sor ---
  329        stat_mod: int = 0,
  330    ) -> SaveResult:
  331 >>     natural = roller.d20()
  332        total = natural + int(save_bonus) + int(stat_mod)
  333        return SaveResult(natural, total, int(dc), total >= int(dc), int(save_bonus), int(stat_mod))
```

#### RNG-audit: `game/core/dungeon_generator.py` (387 találat)

```python
--- 10–17. sor ---
   10    import heapq
   11    import math
   12 >> import random
   13    from collections import deque
   14    
   15 >> from game.bosses import spawn_boss
   16    from game.config import TILE
   17    from game.core.world import (
--- 65–69. sor ---
   65    
   66    def derive_seed(base_seed: int, depth: int) -> int:
   67 >>     """One stable 64-bit RNG seed for each (run seed, depth) pair.
   68    
   69        The mix spreads nearby runs apart, so seed 4242 and seed 4243 never share
--- 83–88. sor ---
   83        """Scaled room count of one floor: ``round(base * 1.25..1.50)``."""
   84        low, high = ROOM_COUNT_FACTOR
   85 >>     roll = random.Random(derive_seed(base_seed, depth) ^ 0x5EED).random()
   86 >>     factor = low + (high - low) * roll
   87        target = round(zone.room_count * factor)
   88        window = ROOM_COUNT_RANGES.get(zone.key)
--- 98–103. sor ---
   98        def generate(self, floor: int) -> Level:
   99            zone = zone_for(floor)
  100 >>         rng = random.Random(derive_seed(self.seed, floor))
  101 >>         # The final chamber is hand-built: a room roll must never produce a
  102            # cramped hall with no space for Yog-Dzewa.
  103            level: Level | None = None
--- 110–114. sor ---
  110                # the floor holds the whole scaled count.
  111                for compact in (1.0, 0.85, 0.72, 0.62, 0.55, 0.48):
  112 >>                 candidate = self._generate_once(floor, zone, rng, compact)
  113                    if candidate is None:
  114                        continue
--- 123–127. sor ---
  123            # Special and hidden rooms decorate the finished floor: their own seed
  124            # stream keeps the base layout (and the merchant chamber) untouched.
  125 >>         decor_rng = random.Random(derive_seed(self.seed, floor) ^ 0x517EC1A1)
  126            self._place_special_rooms(decor_rng, level, level.start_room,
  127                                      level.stairs_room)
--- 214–218. sor ---
  214    
  215        # ------------------------------------------------------------------
  216 >>     def _generate_once(self, floor: int, zone, rng: random.Random,
  217                           compact: float = 1.0) -> Level | None:
  218            tiles = [[WALL for _ in range(WIDTH)] for _ in range(HEIGHT)]
--- 222–228. sor ---
  222            #   * 5% oversized: rooms 1.5-2x larger
  223            # The healing well (2%) is rolled separately in ``_place_well``.
  224 >>         mod_rng = random.Random(derive_seed(self.seed, floor) ^ 0x9E3779B9)
  225 >>         lush = mod_rng.random() < 0.10
  226 >>         room_scale = mod_rng.uniform(1.5, 2.0) if mod_rng.random() < 0.05 else 1.0
  227            prison = zone.key == "prison"
  228            boss_key = boss_for(floor)
--- 231–235. sor ---
  231            target_rooms = round(zone.room_count * 0.75) if boss_key else \
  232                room_count_target(zone, self.seed, floor)
  233 >>         rooms = self._carve_rooms(rng, tiles, target_rooms, room_scale, prison,
  234                                      boss=boss_key is not None, compact=compact)
  235            if len(rooms) < 4:
--- 255–278. sor ---
  255            # corridors connect each room to the previous one
  256            for index in range(1, len(rooms)):
  257 >>             self._carve_corridor(rng, tiles, rooms[index - 1].center, rooms[index].center)
  258            # extra loop corridor for less linear maps (the prison keeps its open
  259            # halls instead: fewer, wider corridors and fewer pinch points)
  260            if len(rooms) > 5 and not prison:
  261 >>             self._carve_corridor(rng, tiles, rooms[1].center, rooms[-2].center)
  262    
  263            # One leaf per doorway: a wide passage never gets a door, and two
  264            # leaves never stand side by side.
  265 >>         self._place_doors(rng, tiles, rooms)
  266 >>         self._place_pillars(rng, tiles, rooms, start_room, stairs_room)
  267            if boss_key:
  268 >>             self._place_arena_cover(rng, tiles, stairs_room)
  269 >>         self._place_water(rng, tiles, rooms, zone, start_room, stairs_room, lush)
  270            if zone.has_lava:
  271 >>             self._place_lava(rng, tiles, rooms, start_room, stairs_room)
  272            # A boss arena is fought on solid ground: no chasm is carved on a
  273            # mini-boss floor at all, so the hero can never be dropped into the
  274            # void by a slam while the fight is still on.
  275            if not boss_key:
  276 >>             self._place_chasms(rng, tiles, rooms, zone, start_room, stairs_room)
  277    
  278            up_x, up_y = start_room.center
--- 298–322. sor ---
  298            # is always an empty, reachable room glued to the up-stairs chamber.
  299            if level.floor in (6, 11, 16, 21):
  300 >>             self._carve_shop_room(rng, level)
  301    
  302            if not self._connected(level, level.start, level.stairs):
  303                return None
  304    
  305 >>         self._place_torches(rng, level, rooms)
  306 >>         self._populate(level, rng, floor, zone, start_room, stairs_room, arena_room)
  307 >>         self._place_traps(level, rng, floor, start_room)
  308            if boss_key:
  309 >>             self._place_boss_arena(rng, level, boss_key, stairs_room)
  310                # The boss comes last: the arena's rubble, pylons and lava are all
  311                # placed first, so the spawn search can pick a truly free patch.
  312                self._place_boss(level, boss_key, stairs_room, floor)
  313 >>         self._place_loot(level, rng, zone, start_room)
  314 >>         self._place_props(rng, level, zone, start_room, stairs_room)
  315 >>         self._place_barricades(rng, level, start_room, stairs_room)
  316 >>         self._place_cave_mushrooms(rng, level, start_room, stairs_room)
  317            # Dwarven city dressing (carpets, statues, broken walls, library) and
  318            # the tall vegetation used by the stealth rule.
  319 >>         self._place_dwarven_city(rng, level, start_room, stairs_room)
  320 >>         self._place_vegetation(rng, level, start_room, stairs_room)
  321            if not self._connected(level, level.start, level.stairs):
  322                # A statue must never be the reason the stairs become unreachable:
--- 325–335. sor ---
  325                    level.tiles[ty][tx] = FLOOR
  326                level.statues.clear()
  327 >>         self._place_vault(rng, level, start_room, stairs_room)
  328 >>         self._place_well(rng, level, start_room, stairs_room)
  329 >>         self._place_hanging_skeletons(rng, level)
  330 >>         self._carve_diamond_vault(rng, level)
  331 >>         self._place_shop(rng, level, zone, start_room, level.shop_room)
  332            self._seal_shop_entrance(level)
  333 >>         self._place_demon_spawner(rng, level, zone)
  334            # Doorways come from several systems (corridor pinches, the merchant
  335            # room, the diamond vault).  Any leaf that ended up without masonry
--- 341–345. sor ---
  341    
  342        # ------------------------------------------------------------------
  343 >>     def _carve_rooms(self, rng: random.Random, tiles, target: int,
  344                         scale: float = 1.0, open_halls: bool = False,
  345                         boss: bool = False, compact: float = 1.0) -> list[Room]:
--- 351–359. sor ---
  351                if boss:
  352                    # Wide, airy halls: the arena is one of these.
  353 >>                 w = int(rng.randint(11, 16) * scale)
  354 >>                 h = int(rng.randint(9, 13) * scale)
  355                else:
  356 >>                 w = int(rng.randint(6, 11) * scale)
  357 >>                 h = int(rng.randint(5, 9) * scale)
  358                if open_halls:
  359                    # Prison halls are wider and less cramped than sewer tunnels.
--- 367–372. sor ---
  367                w = max(4, min(w, WIDTH - 6))
  368                h = max(4, min(h, HEIGHT - 6))
  369 >>             x = rng.randint(2, WIDTH - w - 3)
  370 >>             y = rng.randint(2, HEIGHT - h - 3)
  371                candidate = Room(x, y, w, h)
  372                margin = 2 if compact >= 0.99 else 1
--- 384–390. sor ---
  384                        a.y + a.h + margin <= b.y or b.y + b.h + margin <= a.y)
  385    
  386 >>     def _carve_corridor(self, rng: random.Random, tiles, a: tuple[int, int], b: tuple[int, int]) -> None:
  387            (x1, y1), (x2, y2) = a, b
  388 >>         if rng.random() < 0.5:
  389                self._hline(tiles, x1, x2, y1)
  390                self._vline(tiles, y1, y2, x2)
--- 407–411. sor ---
  407                        tiles[y][x + ox] = FLOOR
  408    
  409 >>     def _place_doors(self, rng: random.Random, tiles, rooms: list[Room]) -> None:
  410            """At most one or two doorways, only at one-tile corridor pinches.
  411    
--- 444–449. sor ---
  444                    candidates.append((tx, ty, fill))
  445    
  446 >>         rng.shuffle(candidates)
  447 >>         wanted = rng.choice((1, 2))
  448            placed: list[tuple[int, int]] = []
  449            for tx, ty, (fx, fy) in candidates:
--- 608–612. sor ---
  608    
  609        @staticmethod
  610 >>     def _place_pillars(rng: random.Random, tiles, rooms, start_room, stairs_room) -> None:
  611            for room in rooms:
  612                if room is start_room or room is stairs_room:
--- 620–630. sor ---
  620                    (room.x + room.w - 3, room.y + room.h - 3),
  621                ]
  622 >>             rng.shuffle(candidates)
  623 >>             for tx, ty in candidates[:rng.randint(1, 2)]:
  624                    if tiles[ty][tx] == FLOOR:
  625                        tiles[ty][tx] = PILLAR
  626    
  627        @staticmethod
  628 >>     def _place_water(rng, tiles, rooms, zone, start_room, stairs_room,
  629                         lush: bool = False) -> None:
  630            if not zone.has_water and not lush:
--- 632–647. sor ---
  632            pools = 0
  633            max_pools = 8 if lush else 3
  634 >>         chance = 0.95 if lush else 0.45
  635            for room in rooms:
  636                if room in (start_room, stairs_room) or room.w < 7 or room.h < 5:
  637                    continue
  638 >>             if rng.random() > chance:
  639                    continue
  640 >>             cx = rng.randint(room.x + 2, room.x + room.w - 3)
  641 >>             cy = rng.randint(room.y + 1, room.y + room.h - 2)
  642 >>             for _ in range(rng.randint(14 if lush else 10, 40 if lush else 26)):
  643                    tiles[cy][cx] = WATER
  644 >>                 cx = max(room.x + 1, min(room.x + room.w - 2, cx + rng.choice((-1, 0, 1))))
  645 >>                 cy = max(room.y + 1, min(room.y + room.h - 2, cy + rng.choice((-1, 0, 1))))
  646                pools += 1
  647                if pools >= max_pools:
--- 653–664. sor ---
  653                    if room is start_room or room.w < 6 or room.h < 5:
  654                        continue
  655 >>                 cx = rng.randint(room.x + 2, room.x + room.w - 3)
  656 >>                 cy = rng.randint(room.y + 2, room.y + room.h - 3)
  657 >>                 for _ in range(rng.randint(20, 44)):
  658                        tiles[cy][cx] = WATER
  659                        cx = max(room.x + 1, min(room.x + room.w - 2,
  660 >>                                             cx + rng.choice((-1, 0, 1))))
  661                        cy = max(room.y + 1, min(room.y + room.h - 2,
  662 >>                                             cy + rng.choice((-1, 0, 1))))
  663            # The Goo arena always has water for its regeneration mechanic.
  664            if zone.key == "sewers" and stairs_room.w >= 8:
--- 666–682. sor ---
  666                for _ in range(30):
  667                    tiles[cy][cx] = WATER
  668 >>                 cx = max(stairs_room.x + 1, min(stairs_room.x + stairs_room.w - 2, cx + rng.choice((-1, 0, 1))))
  669 >>                 cy = max(stairs_room.y + 1, min(stairs_room.y + stairs_room.h - 2, cy + rng.choice((-1, 0, 1))))
  670    
  671        @staticmethod
  672 >>     def _place_lava(rng, tiles, rooms, start_room, stairs_room) -> None:
  673            for room in rooms:
  674 >>             if room in (start_room, stairs_room) or rng.random() > 0.4:
  675                    continue
  676 >>             cx, cy = rng.randint(room.x + 2, room.x + room.w - 3), rng.randint(room.y + 2, room.y + room.h - 3)
  677 >>             for _ in range(rng.randint(6, 16)):
  678                    tiles[cy][cx] = LAVA
  679 >>                 cx = max(room.x + 1, min(room.x + room.w - 2, cx + rng.choice((-1, 0, 1))))
  680 >>                 cy = max(room.y + 1, min(room.y + room.h - 2, cy + rng.choice((-1, 0, 1))))
  681    
  682        # ------------------------------------------------------------------
--- 729–733. sor ---
  729    
  730        @staticmethod
  731 >>     def _place_arena_cover(rng: random.Random, tiles, arena: Room) -> None:
  732            """Pillars as tactical cover, kept off the centre spawn and the walls."""
  733            if arena.w < 10 or arena.h < 9:
--- 794–801. sor ---
  794    
  795        @staticmethod
  796 >>     def _paint_blob(rng: random.Random, level: Level, room: Room, tile: int,
  797                        start: tuple[int, int], steps: int,
  798                        keep_clear_dx: int = 0) -> None:
  799 >>         """Random-walk a tile blob inside ``room``.
  800    
  801            Tiles too close to the room centre (``keep_clear_dx``) are skipped, so
--- 808–816. sor ---
  808                    level.tiles[py][px] = tile
  809                px = max(room.x + 1, min(room.x + room.w - 2,
  810 >>                                     px + rng.choice((-1, 0, 1))))
  811                py = max(room.y + 1, min(room.y + room.h - 2,
  812 >>                                     py + rng.choice((-1, 0, 1))))
  813    
  814 >>     def _place_boss_arena(self, rng: random.Random, level: Level, boss_key: str,
  815                              arena: Room) -> None:
  816            """Seed-driven dressing for each boss hall.
--- 826–839. sor ---
  826            if boss_key == "goo":
  827                # Irregular water patches for the regeneration / ooze-wash rule.
  828 >>             for _ in range(rng.randint(3, 5)):
  829                    self._paint_blob(
  830 >>                     rng, level, arena, WATER,
  831 >>                     (rng.randint(arena.x + 2, arena.x + arena.w - 3),
  832 >>                      rng.randint(arena.y + 2, arena.y + arena.h - 3)),
  833 >>                     rng.randint(14, 32))
  834                # Uneven grass clumps: cover and the sewers' overgrown mood.
  835 >>             for _ in range(rng.randint(50, 80)):
  836 >>                 tx = rng.randint(arena.x + 1, arena.x + arena.w - 2)
  837 >>                 ty = rng.randint(arena.y + 1, arena.y + arena.h - 2)
  838                    if level.tile(tx, ty) != FLOOR:
  839                        continue
... további találatok elhagyva ebben a fájlban ...
```

#### RNG-audit: `game/core/entities.py` (3 találat)

```python
--- 7–11. sor ---
    7    
    8    from game.config import TILE
    9 >> from game.core.dice_and_rules import DEFAULT_STATS, Dice, ability_mod, effective_ac
   10    from game.core.status import StatusSet
   11    
--- 14–18. sor ---
   14    class AttackStyle:
   15        name: str
   16 >>     dice: Dice
   17        windup: float
   18        cooldown: float
--- 159–163. sor ---
  159    
  160        def hit_mods(self) -> tuple[int, int, int]:
  161 >>         """(STR/attack, proficiency, misc) for the THAC0 roll."""
  162            return 0, 0, self.statuses.hit_bonus
  163    
```

#### RNG-audit: `game/core/keybinds.py` (1 találat)

```python
--- 19–23. sor ---
   19        ("interact", "Interakció / felvétel", pygame.K_e),
   20        ("pickup_dropped", "Eldobott tárgy felvétele", pygame.K_f),
   21 >>     ("drop_item", "Tárgy eldobása (hátizsák)", pygame.K_g),
   22        ("throw_item", "Ártalmas ital eldobása", pygame.K_t),
   23        ("attack", "Alap támadás", pygame.K_1),
```

#### RNG-audit: `game/core/player.py` (24 találat)

```python
--- 3–11. sor ---
    3    from __future__ import annotations
    4    
    5 >> import random
    6    
    7    from game.core.dice_and_rules import (
    8        BASE_AC,
    9 >>     Dice,
   10        DiceRoller,
   11        ability_mod,
--- 129–134. sor ---
  129            self.starving_timer = 0.0
  130            self.regen_timer = 0.0
  131 >>         self.regen_interval = random.uniform(*self.SATIATED_REGEN)
  132 >>         self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
  133            self.misc_ac = 0
  134            # Sprint stamina and the floor keys collected from locked chests.
--- 176–180. sor ---
  176            # Armour upgrades use the same suffix scheme (``plate+1``).
  177            self.armor_upgrades: dict[str, int] = {}
  178 >>         # Every class owns a distinct kit (names, dice, cooldowns, scaling).
  179            self.abilities = {ability.key: ability for ability in abilities_for_class(chosen.key)}
  180            # Super ability panel order (inventory bottom bar) and the six quick
--- 354–359. sor ---
  354            self.starving_timer = 0.0
  355            self.regen_timer = 0.0
  356 >>         self.regen_interval = random.uniform(*self.SATIATED_REGEN)
  357 >>         self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
  358            return removed
  359    
--- 401–405. sor ---
  401    
  402        def proficiency_hit_bonus(self, key: str | None = None) -> int:
  403 >>         """Accuracy converted to d20 bonus (+5% = +1, Grandmaster +10%)."""
  404            return self.proficiency_bonus(key)["thac0"]
  405    
--- 408–412. sor ---
  408    
  409        def proficiency_crit_chance(self, key: str | None = None) -> float:
  410 >>         return self.proficiency_bonus(key)["crit_pct"] / 100.0
  411    
  412        def proficiency_defense(self, key: str | None = None) -> int:
--- 417–426. sor ---
  417    
  418        def accuracy_pct(self, target_ac: int = 10) -> float:
  419 >>         """Live chance to land a melee hit, capped at 95%."""
  420            str_mod, prof, misc = self.hit_mods()
  421            need = self.effective_thac0() - int(target_ac) - (str_mod + prof + misc)
  422            need = max(2, min(20, need))
  423 >>         chance = (21 - need) / 20.0
  424 >>         return max(0.05, min(0.95, chance))
  425    
  426        def spend_proficiency_point(self, category: str) -> int:
--- 468–472. sor ---
  468            return AttackStyle(
  469                name=name,
  470 >>             dice=self.upgraded_dice(),
  471                windup=weapon.windup,
  472                cooldown=weapon.cooldown,
--- 497–503. sor ---
  497            curse = self.weapon_curse(key)
  498            if not bonus and not curse:
  499 >>             return weapon.dice
  500 >>         return Dice(weapon.dice.count, weapon.dice.sides,
  501 >>                     weapon.dice.bonus + bonus - curse)
  502    
  503        def upgrade_weapon(self, key: str) -> int:
--- 688–692. sor ---
  688                    + self.gear_bonus_total("damage") + tempered)
  689    
  690 >>     def crit_multiplier(self, base: int = 2) -> int:
  691            """Critical hits scale with raw strength (STR 18 -> x3)."""
  692            return max(1, int(base) + max(0, ability_mod(self.stats["STR"])) // 4)
--- 718–722. sor ---
  718            if base in ARMORS or base in SHIELDS:
  719                # Armour only ever lands in the backpack: equipping is an explicit
  720 >>             # player choice, so a drop never replaces the worn kit.
  721                if upgrade:
  722                    self.armor_upgrades[key] = upgrade
--- 794–798. sor ---
  794                    self.starving_timer -= self.starving_interval
  795                    damage += self.STARVING_DAMAGE
  796 >>                 self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
  797                return damage
  798            self.starving_timer = 0.0
--- 806–810. sor ---
  806                        if self.hp > before:
  807                            self.regen_heal_events.append(self.hp - before)
  808 >>                 self.regen_interval = random.uniform(*window)
  809            return 0
  810    
--- 812–816. sor ---
  812            """Eat: subtract ``satiety`` seconds from the hunger clock.
  813    
  814 >>         Meals stack instead of resetting: ten loaves (10 x 30 s) roll the
  815            clock back the full five minutes, meat is worth 120 s and berries
  816            60 s.  The clock can never drop below 0, which is exactly the 5:00
--- 821–826. sor ---
  821            self.starving_timer = 0.0
  822            self.regen_timer = 0.0
  823 >>         self.regen_interval = random.uniform(*self.SATIATED_REGEN)
  824 >>         self.starving_interval = random.uniform(*self.STARVING_DAMAGE_INTERVAL)
  825    
  826        def consume(self, key: str) -> bool:
--- 1154–1158. sor ---
 1154            while self.level < new_level:
 1155                self.level += 1
 1156 >>             hp_gain = max(1, roller.roll(1, 10).total + self.stat_mod("CON"))
 1157                self.max_hp += hp_gain
 1158                self.hp += hp_gain
```

#### RNG-audit: `game/core/world.py` (15 találat)

```python
--- 11–15. sor ---
   11    
   12    from game.config import TILE
   13 >> from game.core.dice_and_rules import Dice
   14    from game.core.entities import Entity, Monster
   15    from game.data.bestiary import make_monster
--- 55–59. sor ---
   55        key: str
   56        name: str
   57 >>     dice: Dice
   58        save_dc: int
   59        damage_type: str = "physical"
--- 62–66. sor ---
   62        revealed: bool = False
   63        # Trap behaviour key: fire_small, freeze, alarm, curse, ...  ``damage``
   64 >>     # alone leaves the plain dice/damage trap.
   65        effect: str = "damage"
   66        # Free-form extra payload (reserved for future trap variants).
--- 155–159. sor ---
  155        # and the creature stands in its place.
  156        consumed: bool = False
  157 >>     # True for chests placed by the dungeon generator: their mimic chance was
  158        # already rolled once at generation time, so opening them never rolls again
  159        # (the overall rate stays exactly 1%).
--- 181–185. sor ---
  181        """The Ankh's green rucksack: the rest of the hero's loot, left behind.
  182    
  183 >>     Dropped on a random walkable tile of the floor when the Ankh revives the
  184        hero.  Walking up to it (or pressing E) empties it into the backpack; the
  185        bag itself stays on the floor as an opened green sack.
--- 217–221. sor ---
  217        """A waist/character-high grass block.
  218    
  219 >>     Standing in it gives the hero a 30% chance to stay unnoticed (a separate
  220        rule from the caves' dense mushroom clusters).  Fire burns it down slowly
  221        and leaves a charred patch behind.
--- 275–279. sor ---
  275            self.backpacks: list[Backpack] = []
  276            # Cave mushroom clusters: (tile_x, tile_y, mushroom_count).  Standing on
  277 >>         # a dense cluster (8+) gives a 20% chance that a monster fails to spot
  278            # the hero, which makes the caves' corners worth using.
  279            self.mushroom_blocks: list[tuple[int, int, int]] = []
--- 317–321. sor ---
  317            # The diamond vault: a closed side chamber holding a bone heap with the
  318            # diamond key and a diamond-locked chest.  Falling into a chasm has a
  319 >>         # 10% chance to drop the hero straight into it.
  320            self.diamond_room: Room | None = None
  321            self.diamond_chest_index: int | None = None
--- 681–685. sor ---
  681                bx, by = shelf.world
  682                touch(bx, by)
  683 >>             if engine.rng.random() < 0.30:
  684                    for veg in self.vegetation:
  685                        if veg.burning > 0 or veg.charred:
--- 739–743. sor ---
  739            return corpse
  740    
  741 >>     def drop_item(self, key: str, category: str, x: float, y: float,
  742                      dropped: bool = False) -> GroundItem:
  743            item = GroundItem(x=x, y=y, key=key, category=category, dropped=dropped)
--- 745–757. sor ---
  745            return item
  746    
  747 >>     def nearest_walkable(self, px: float, py: float, attempts: int = 200, rng=None) -> tuple[float, float]:
  748 >>         import random
  749    
  750 >>         rnd = rng or random.Random(self.seed)
  751            if self.can_stand(px, py, 11):
  752                return px, py
  753            for _ in range(attempts):
  754 >>             x = rnd.uniform(TILE, (self.w - 1) * TILE)
  755 >>             y = rnd.uniform(TILE, (self.h - 1) * TILE)
  756                if self.can_stand(x, y, 11):
  757                    return x, y
```

#### RNG-audit: `game/data/abilities.py` (15 találat)

```python
--- 2–6. sor ---
    2    
    3    Every hero class has its own three abilities with their own names, cooldowns,
    4 >> dice, stat scaling and combat effects.  The combat engine only reads the data
    5    here (``Ability.kind`` decides the resolution), so adding a class ability never
    6    touches the input, HUD or save code.
--- 8–12. sor ---
    8    Kinds
    9    -----
   10 >> ``strike``      melee strike, stat-scaled damage (optionally guaranteed crit)
   11    ``projectile``  ranged projectile, stat-scaled damage
   12    ``nova``        area burst around the caster
--- 35–39. sor ---
   35        cooldown: float
   36        windup: float = 0.3
   37 >>     dice: tuple[int, int, int] = (1, 4, 0)
   38        reach: float = 1.9
   39        radius: float = 2.4
--- 47–51. sor ---
   47        ac_bonus: int = 0
   48        hit_bonus: int = 0
   49 >>     crit: bool = False
   50        projectile_speed: float = 560.0
   51        damage_type: str = "physical"
--- 60–65. sor ---
   60            description=("Nagy, erőtől függő csapás, +2 találat, és minden találat "
   61                         "kritikus. 6 mp cooldown."),
   62 >>         cooldown=6.0, windup=0.38, dice=(2, 8, 0), reach=2.0,
   63 >>         scale="STR", scale_mult=2, hit_bonus=2, crit=True,
   64            color=(234, 198, 118),
   65        ),
--- 68–72. sor ---
   68            description=("Pajzzsal előrelökés: 1,2 mp kábítás, és 6 mp-re -2 AC. "
   69                         "12 mp cooldown."),
   70 >>         cooldown=12.0, windup=0.30, dice=(1, 6, 2), reach=1.9,
   71            scale="STR", scale_mult=1, hit_bonus=3, status_key="stun",
   72            status_duration=1.2, duration=6.0, ac_bonus=2,
--- 91–95. sor ---
   91            description=("Pontos távoli lövés (ügyességtől függő sebzés), +3 találat, "
   92                         "10 csempe. 5 mp cooldown."),
   93 >>         cooldown=5.0, windup=0.35, dice=(2, 6, 2), reach=10.0,
   94            scale="DEX", scale_mult=1, hit_bonus=3, projectile_speed=760.0,
   95            damage_type="physical", color=(176, 210, 138),
--- 99–103. sor ---
   99            description=("Csapdát raksz a kijelölt pontra: 1 mp után sebzés és "
  100                         "2,5 mp gyökér a körben. 10 mp cooldown."),
  101 >>         cooldown=10.0, windup=0.25, dice=(1, 4, 0), reach=9.0, radius=1.6,
  102            duration=1.0, status_key="root", status_duration=2.5,
  103            damage_type="physical", color=(176, 138, 78),
--- 115–119. sor ---
  115            description=("Mágikus lövedék (intelligenciától függő sebzés), +3 találat, "
  116                         "11 csempe, soha nem téveszt. 3,5 mp cooldown."),
  117 >>         cooldown=3.5, windup=0.40, dice=(2, 6, 2), reach=11.0,
  118            scale="INT", scale_mult=2, hit_bonus=3, projectile_speed=540.0,
  119            damage_type="arcane", color=(178, 138, 238),
--- 123–127. sor ---
  123            description=("Jeges robbanás a varázsló körül: hideg sebzés, 4 mp lassulás "
  124                         "és 1,2 mp gyökér. 9 mp cooldown."),
  125 >>         cooldown=9.0, windup=0.45, dice=(2, 6, 2), radius=3.4,
  126            scale="INT", scale_mult=1, status_key="slow", status_duration=4.0,
  127            secondary_status="root", secondary_duration=1.2,
--- 132–136. sor ---
  132            description=("Villám 3 közeli ellenfél között; az ügyesség-mentődobás "
  133                         "sikerével fél sebzés. 11 mp cooldown."),
  134 >>         cooldown=11.0, windup=0.50, dice=(2, 6, 2), reach=9.5, radius=5.0,
  135            scale="INT", scale_mult=1, max_targets=3,
  136            damage_type="lightning", color=(146, 188, 250),
--- 141–146. sor ---
  141            description=("Orvtámadás: +4 találat, garantált kritikus és 4 mp vérzés. "
  142                         "7 mp cooldown."),
  143 >>         cooldown=7.0, windup=0.20, dice=(3, 6, 0), reach=1.7,
  144 >>         scale="DEX", scale_mult=1, hit_bonus=4, crit=True,
  145            status_key="bleed", status_duration=4.0, color=(206, 176, 150),
  146        ),
--- 172–176. sor ---
  172    def ability_damage_range(ability: Ability, stats: dict[str, int]) -> tuple[int, int]:
  173        """The actual damage band of an ability for the hero's current stats."""
  174 >>     count, sides, bonus = ability.dice
  175        extra = ability_mod(int(stats.get(ability.scale, 10))) * ability.scale_mult
  176        low = max(1, count + bonus + extra)
```

#### RNG-audit: `game/data/bestiary.py` (76 találat)

```python
--- 9–13. sor ---
    9    from dataclasses import dataclass, replace
   10    
   11 >> from game.core.dice_and_rules import Dice
   12    from game.core.entities import AttackStyle, Monster
   13    
--- 22–26. sor ---
   22        thac0: int
   23        speed: float
   24 >>     dice: Dice
   25        windup: float
   26        cooldown: float
--- 49–137. sor ---
   49    TEMPLATES: dict[str, MonsterTemplate] = {
   50        # --- sewers -----------------------------------------------------------
   51 >>     "rat": MonsterTemplate("rat", "Csatorna-patkány", "rat", 12, 9, 20, 3.3, Dice(1, 4), 0.2, 1.0, 1.1,
   52                               10, (120, 100, 80), scale=0.8),
   53 >>     "slime": MonsterTemplate("slime", "Nyálkafolt", "slime", 20, 9, 20, 1.5, Dice(1, 6), 0.45, 1.5, 1.2,
   54                                 16, (110, 160, 80), damage_type="acid", status_key="corrosion"),
   55 >>     "goblin": MonsterTemplate("goblin", "Goblin portyázó", "goblin", 18, 8, 19, 2.9, Dice(1, 6, 1), 0.3, 1.1, 1.3,
   56                                  18, (140, 150, 90)),
   57 >>     "crawler": MonsterTemplate("crawler", "Kígyóféreg", "crawler", 22, 7, 19, 2.2, Dice(1, 6), 0.35, 1.3, 1.4,
   58                                   24, (160, 140, 110), status_key="poison", traits=("beast",)),
   59 >>     "gnoll": MonsterTemplate("gnoll", "Gnoll portyázó", "gnoll", 26, 8, 19, 2.8, Dice(1, 6, 2), 0.3, 1.1, 1.4,
   60                                 20, (152, 124, 84), traits=("beast", "gnoll"), scale=1.02),
   61 >>     "crab": MonsterTemplate("crab", "Óriás rák", "crab", 24, 4, 20, 1.9, Dice(1, 6, 1), 0.4, 1.4, 1.2,
   62                                16, (176, 88, 64), flat_dr=2, traits=("beast", "shell")),
   63        # A fast demon of the halls: low armour, but enough bite to punish a
   64        # hero who lets it close in.
   65 >>     "ripper": MonsterTemplate("ripper", "Hasító démon", "ripper", 62, 8, 19, 3.3, Dice(2, 6, 2), 0.25, 0.9, 1.2,
   66                                  44, (156, 72, 140), traits=("demon",), fire_immune=True, scale=0.95),
   67 >>     "piranha": MonsterTemplate("piranha", "Vérszomjas pirája", "piranha", 18, 9, 20, 3.1, Dice(1, 4, 1), 0.18, 0.8, 1.0,
   68                                   14, (104, 150, 176), status_key="bleed",
   69                                   traits=("beast", "aquatic"), loot=("meat",), scale=0.85),
   70        # --- prison -----------------------------------------------------------
   71 >>     "skeleton": MonsterTemplate("skeleton", "Csontváz őrjárőr", "skeleton", 28, 7, 19, 2.4, Dice(1, 8, 1), 0.35, 1.2, 1.4,
   72                                    28, (200, 195, 175), traits=("undead", "skeleton")),
   73 >>     "ghoul_warden": MonsterTemplate("ghoul_warden", "Ghoul börtönőr", "ghoul", 32, 6, 18, 2.7, Dice(1, 6, 2), 0.25, 1.0, 1.3,
   74                                        36, (140, 170, 120), status_key="bleed",
   75                                        traits=("undead", "ghoul", "revive"), revive_delay=8.0),
   76 >>     "cultist": MonsterTemplate("cultist", "Vérkultista", "cultist", 22, 9, 20, 2.2, Dice(1, 8, 1), 0.5, 1.8, 7.0,
   77                                   34, (170, 70, 90), damage_type="fire", ranged=True, projectile_speed=360.0,
   78                                   ai_kind="ranged", preferred_range=4.5),
   79 >>     "zombie": MonsterTemplate("zombie", "Rothadó fogoly", "zombie", 40, 8, 20, 1.3, Dice(1, 8), 0.5, 1.5, 1.3,
   80                                  26, (110, 130, 90), traits=("undead",)),
   81 >>     "necromancer": MonsterTemplate("necromancer", "Nekromanta", "necromancer", 36, 7, 18, 1.9, Dice(2, 6),
   82                                       0.7, 2.0, 7.0, 52, (124, 96, 168),
   83                                       damage_type="necrotic", ranged=True, projectile_speed=320.0,
   84                                       ai_kind="ranged", preferred_range=5.5),
   85 >>     "scorpio": MonsterTemplate("scorpio", "Óriás skorpió", "scorpio", 52, 5, 18, 3.0, Dice(1, 8, 3), 0.25, 1.0, 1.4,
   86                                   48, (160, 116, 62), status_key="poison", traits=("beast", "shell")),
   87        # --- caves ------------------------------------------------------------
   88 >>     "bat": MonsterTemplate("bat", "Barlangi denevér", "bat", 16, 9, 20, 4.0, Dice(1, 4, 1), 0.15, 0.8, 1.0,
   89                               22, (120, 100, 140), traits=("beast", "flying")),
   90 >>     "golem": MonsterTemplate("golem", "Szikla-gólem", "golem", 60, 4, 17, 1.8, Dice(2, 6), 0.55, 1.6, 1.6,
   91                                 55, (140, 130, 115), flat_dr=2, traits=("construct",)),
   92 >>     "spider": MonsterTemplate("spider", "Kristálypók", "spider", 26, 7, 18, 3.0, Dice(1, 6, 1), 0.25, 1.0, 1.4,
   93                                  42, (110, 140, 160), status_key="poison", traits=("beast",)),
   94 >>     "wraith": MonsterTemplate("wraith", "Bányaszellem", "wraith", 30, 6, 18, 2.0, Dice(2, 6), 0.6, 2.0, 7.0,
   95                                  58, (120, 170, 200), damage_type="necrotic", ranged=True, projectile_speed=300.0,
   96                                  ai_kind="ranged", preferred_range=5.0, traits=("undead",)),
   97 >>     "evil_eye": MonsterTemplate("evil_eye", "Gonosz szem", "evil_eye", 46, 6, 17, 2.1, Dice(2, 10), 0.65, 1.9, 7.5,
   98                                    56, (150, 118, 186), damage_type="necrotic", ranged=True,
   99                                    projectile_speed=330.0, ai_kind="ranged", preferred_range=5.5,
  100                                    traits=("aberration",), scale=1.1),
  101        # --- dwarven ----------------------------------------------------------
  102 >>     "dwarf_guard": MonsterTemplate("dwarf_guard", "Törp őr", "dwarf", 52, 4, 16, 2.6, Dice(1, 10, 2), 0.35, 1.2, 1.4,
  103                                       65, (180, 140, 90), flat_dr=1),
  104 >>     "ghoul_dwarf": MonsterTemplate("ghoul_dwarf", "Ghoul törp", "ghoul_dwarf", 44, 5, 16, 2.8, Dice(1, 8, 2), 0.25, 1.0, 1.3,
  105                                       70, (120, 160, 116), status_key="bleed",
  106                                       traits=("undead", "ghoul", "revive"), revive_delay=9.0),
  107 >>     "dwarf_evoker": MonsterTemplate("dwarf_evoker", "Törp idéző", "evoker", 38, 7, 18, 2.0, Dice(2, 6, 1), 0.6, 2.1, 8.0,
  108                                        75, (170, 130, 190), damage_type="fire", ranged=True, projectile_speed=380.0,
  109                                        ai_kind="ranged", preferred_range=5.5),
  110        # The four elementals of the dwarven city: same body, different element.
  111        "elemental_fire": MonsterTemplate("elemental_fire", "Tűzelementál", "elemental_fire",
  112 >>                                       42, 6, 17, 2.4, Dice(1, 8, 2), 0.3, 1.1, 1.4,
  113                                          62, (222, 108, 44), damage_type="fire",
  114                                          status_key="burn", traits=("elemental",),
  115                                          fire_immune=True),
  116        "elemental_frost": MonsterTemplate("elemental_frost", "Fagyelementál", "elemental_frost",
  117 >>                                        44, 5, 17, 2.2, Dice(1, 8, 2), 0.32, 1.15, 1.4,
  118                                           64, (128, 190, 220), status_key="slow",
  119                                           traits=("elemental",)),
  120        "elemental_shock": MonsterTemplate("elemental_shock", "Szikelementál", "elemental_shock",
  121 >>                                        40, 5, 17, 2.8, Dice(1, 8, 1), 0.26, 1.0, 1.4,
  122                                           64, (226, 214, 120), status_key="stun",
  123                                           traits=("elemental",)),
  124        "elemental_chaos": MonsterTemplate("elemental_chaos", "Káoszelementál", "elemental_chaos",
  125 >>                                        46, 4, 17, 2.5, Dice(2, 6, 1), 0.35, 1.2, 1.4,
  126                                           70, (172, 96, 196), damage_type="necrotic",
  127                                           status_key="confusion", traits=("elemental",)),
  128        # --- hell -------------------------------------------------------------
  129 >>     "demon": MonsterTemplate("demon", "Démon harcos", "demon", 66, 3, 15, 2.9, Dice(2, 6, 2), 0.3, 1.1, 1.4,
  130                                 90, (190, 70, 60), damage_type="fire", traits=("demon",),
  131                                 fire_immune=True),
  132 >>     "hellhound": MonsterTemplate("hellhound", "Pokolkutya", "hellhound", 50, 5, 16, 3.6, Dice(1, 10, 1), 0.25, 1.0, 1.3,
  133                                     80, (200, 100, 50), damage_type="fire", status_key="burn",
  134                                     traits=("beast", "demon"), fire_immune=True),
  135 >>     "abyss_mage": MonsterTemplate("abyss_mage", "Mélységi mágus", "abyss_mage", 44, 6, 16, 2.1, Dice(2, 8), 0.7, 2.2, 8.5,
  136                                      90, (160, 90, 200), damage_type="fire", ranged=True, projectile_speed=340.0,
  137                                      ai_kind="ranged", preferred_range=5.5, traits=("demon",),
--- 139–146. sor ---
  139        # The red warrior of the halls: born from the spawner room's portal, a
  140        # brighter, more muscular demon than the rank-and-file.
  141 >>     "succubus": MonsterTemplate("succubus", "Succubus", "succubus", 66, 3, 16, 3.1, Dice(2, 8, 2), 0.28, 1.05, 1.45,
  142                                    86, (202, 86, 132), traits=("demon",), fire_immune=True, scale=1.05),
  143        "blood_demon": MonsterTemplate("blood_demon", "Vörös démoni harcos", "blood_demon",
  144 >>                                    74, 3, 15, 3.0, Dice(2, 6, 3), 0.28, 1.05, 1.45,
  145                                       110, (206, 48, 44), damage_type="fire",
  146                                       traits=("demon", "spawned"), fire_immune=True,
--- 148–173. sor ---
  148        # The three machines of the prison, the caves and the halls have their own
  149        # models, so they stay full templates instead of family variants.
  150 >>     "dm100": MonsterTemplate("dm100", "DM-100", "dm100", 46, 5, 18, 2.0, Dice(1, 8, 1),
  151                                 0.5, 1.5, 1.5, 40, (150, 148, 140), flat_dr=3,
  152                                 traits=("construct",), scale=0.78),
  153 >>     "dm200": MonsterTemplate("dm200", "DM-200", "dm200", 62, 4, 17, 2.1, Dice(2, 6, 1),
  154                                 0.45, 1.4, 1.5, 66, (158, 154, 146), flat_dr=3,
  155                                 traits=("construct",), scale=0.86),
  156 >>     "dm201": MonsterTemplate("dm201", "DM-201", "dm201", 70, 3, 17, 2.2, Dice(2, 6, 2),
  157                                 0.45, 1.35, 1.5, 76, (176, 162, 138), flat_dr=4,
  158                                 traits=("construct",), scale=0.95),
  159        # --- final ------------------------------------------------------------
  160 >>     "yog_spawn": MonsterTemplate("yog_spawn", "Szem-sarj", "spawn", 24, 7, 18, 3.0, Dice(1, 8, 1), 0.25, 1.0, 1.2,
  161                                     20, (170, 100, 190), damage_type="necrotic"),
  162 >>     "demon_guard": MonsterTemplate("demon_guard", "Trónőr démon", "demon", 80, 2, 14, 3.0, Dice(2, 6, 3), 0.3, 1.0, 1.5,
  163                                       100, (200, 80, 60), damage_type="fire",
  164                                       traits=("demon",), fire_immune=True),
  165        # --- dwarf king summons ----------------------------------------------
  166 >>     "royal_ghoul": MonsterTemplate("royal_ghoul", "Királyi ghoul", "ghoul_dwarf", 50, 4, 15, 3.0, Dice(1, 10, 2), 0.25, 1.0, 1.3,
  167                                       60, (140, 180, 120), status_key="bleed",
  168                                       traits=("undead", "ghoul", "revive"), revive_delay=7.0),
  169        # The necromancer's summoned servant: a grey copy of the skeleton guard.
  170        "bone_skeleton": MonsterTemplate("bone_skeleton", "Idézett csontváz", "skeleton",
  171 >>                                      28, 8, 19, 2.4, Dice(1, 8, 1), 0.35, 1.2, 1.4,
  172                                         10, (156, 156, 168),
  173                                         traits=("undead", "skeleton", "summoned")),
--- 186–190. sor ---
  186    _add_family_variants({
  187        "albino_rat": ("rat", dict(
  188 >>         name="Albínó patkány", hp=14, speed=3.6, dice=Dice(1, 4, 1),
  189            windup=0.18, cooldown=0.9, xp=12, color=(234, 230, 222),
  190            traits=("beast",), scale=0.82)),
--- 193–197. sor ---
  193            cooldown=1.2, reach=1.35, xp=20, color=(122, 162, 116))),
  194        "gnoll_exile": ("goblin", dict(
  195 >>         name="Gnoll száműzött", hp=16, thac0=20, speed=2.8, dice=Dice(1, 4, 1),
  196            xp=15, color=(146, 138, 104), traits=("beast", "gnoll"))),
  197        "hermit_crab": ("crab", dict(
--- 199–206. sor ---
  199            flat_dr=3)),
  200        "caustic_slime": ("slime", dict(
  201 >>         name="Maró nyálka", hp=24, thac0=19, dice=Dice(1, 6, 1), reach=1.25,
  202            xp=20, color=(128, 180, 72))),
  203        "swarm_of_flies": ("bat", dict(
  204 >>         name="Legyek raja", hp=12, speed=4.2, dice=Dice(1, 4), windup=0.14,
  205            cooldown=0.7, reach=0.95, xp=12, color=(96, 92, 70), status_key="bleed",
  206            scale=0.55)),
--- 209–232. sor ---
  209            reach=1.2, xp=28, color=(150, 150, 130))),
  210        "crazy_bandit": ("goblin", dict(
  211 >>         name="Őrült bandita", hp=30, ac=7, dice=Dice(1, 8, 1), windup=0.28,
  212            xp=34, color=(168, 116, 88), scale=1.05)),
  213        "spectral_necromancer": ("necromancer", dict(
  214 >>         name="Kísértő nekromanta", hp=40, ac=6, speed=2.1, dice=Dice(2, 6, 1),
  215            windup=0.65, cooldown=1.9, reach=7.2, xp=62, color=(152, 196, 226),
  216            projectile_speed=330.0, traits=("undead",))),
  217        "gnoll_brute": ("gnoll", dict(
  218            name="Gnoll vadállat", hp=40, ac=7, thac0=18, speed=2.7,
  219 >>         dice=Dice(1, 10, 1), cooldown=1.15, xp=48, color=(158, 118, 76),
  220            scale=1.14)),
  221        "armored_brute": ("gnoll", dict(
  222            name="Páncélozott vadállat", hp=52, ac=5, thac0=18, speed=2.4,
  223 >>         dice=Dice(1, 10, 2), windup=0.32, cooldown=1.2, reach=1.45, xp=58,
  224            color=(140, 128, 112), flat_dr=3, scale=1.18)),
  225        "gnoll_shaman": ("cultist", dict(
  226 >>         name="Gnoll sámán", hp=30, ac=8, thac0=19, speed=2.1, dice=Dice(2, 6),
  227            windup=0.6, cooldown=2.0, xp=52, color=(168, 132, 92),
  228            projectile_speed=340.0, traits=("gnoll",), preferred_range=5.0)),
  229        "cave_spinner": ("spider", dict(
  230 >>         name="Barlangi szövő", hp=34, ac=6, speed=3.1, dice=Dice(1, 6, 2),
  231            windup=0.24, xp=50, color=(152, 128, 96))),
  232        "dwarf_warlock": ("dwarf_evoker", dict(
--- 234–238. sor ---
  234            color=(150, 150, 200))),
  235        "dwarf_monk": ("dwarf_guard", dict(
  236 >>         name="Törp szerzetes", hp=50, ac=5, speed=3.5, dice=Dice(1, 8, 2),
  237            windup=0.2, cooldown=0.9, reach=1.35, xp=70, color=(196, 168, 120))),
  238        "senior_monk": ("dwarf_guard", dict(
--- 241–245. sor ---
  241        "acidic_scorpio": ("scorpio", dict(
  242            name="Savas skorpió", hp=62, ac=4, thac0=17, speed=3.1,
  243 >>         dice=Dice(2, 6, 2), windup=0.24, xp=70, color=(150, 176, 84),
  244            damage_type="acid", status_key="corrosion")),
  245    })
--- 249–253. sor ---
  249    # reddish-brown tint, so an attentive player can spot it before opening.
  250    TEMPLATES["mimic"] = MonsterTemplate(
  251 >>     "mimic", "Mimic", "mimic", 38, 7, 18, 2.3, Dice(1, 8, 2), 0.32, 1.15, 1.4,
  252        45, (118, 84, 70), traits=("construct", "mimic"), aggro_range=8.0,
  253    )
--- 325–372. sor ---
  325        color: tuple[int, int, int]
  326        hp_mult: float
  327 >>     dice: Dice
  328        drop: str
  329    
  330    
  331 >> # One rare variant per common family.  The chance is very low (2%); the drop
  332    # is fixed at 100% so meeting one always pays for the fight.
  333    RARE_VARIANTS: dict[str, RareVariant] = {
  334        "rat": RareVariant("Vérszemű patkánypatriárka", (196, 66, 74), 2.4,
  335 >>                        Dice(1, 6, 2), "heal_potion"),
  336        "goblin": RareVariant("Goblin vészhozó", (188, 168, 74), 2.2,
  337 >>                           Dice(1, 8, 2), "upgrade_scroll"),
  338        "gnoll": RareVariant("Gnoll kopóvezér", (188, 144, 92), 2.2,
  339 >>                          Dice(2, 6, 1), "haste"),
  340        "crab": RareVariant("Páncélozott rákmatriarcha", (198, 96, 62), 2.3,
  341 >>                         Dice(1, 10, 2), "greater_heal"),
  342        "piranha": RareVariant("Vérszomjas fogkirály", (118, 172, 200), 2.2,
  343 >>                            Dice(1, 8, 2), "purity"),
  344        "skeleton": RareVariant("Csontkapitány", (222, 214, 190), 2.0,
  345 >>                             Dice(1, 10, 3), "ward_draught"),
  346        "ghoul_warden": RareVariant("Börtönök falója", (152, 190, 124), 2.0,
  347 >>                                 Dice(2, 6, 2), "recharging"),
  348        "cultist": RareVariant("Vérfőpap", (198, 62, 84), 2.0,
  349 >>                            Dice(2, 6, 2), "terror"),
  350        "bat": RareVariant("Vérszívó denevérherceg", (150, 116, 176), 2.2,
  351 >>                        Dice(1, 6, 2), "mind_vision"),
  352        "golem": RareVariant("Ércszívű gólem", (168, 150, 118), 1.8,
  353 >>                          Dice(2, 8, 1), "strength_potion"),
  354        "spider": RareVariant("Kristálypók anyakirálynő", (132, 168, 194), 2.2,
  355 >>                           Dice(1, 8, 2), "antidote"),
  356        "dwarf_guard": RareVariant("Kőpajzsú törp kapitány", (198, 158, 96), 2.0,
  357 >>                                Dice(2, 6, 2), "upgrade_scroll"),
  358        "ghoul_dwarf": RareVariant("Törp ghoul söpredék", (140, 180, 128), 2.0,
  359 >>                                Dice(1, 10, 3), "heal_potion"),
  360        "demon": RareVariant("Lángkoronás démonúr", (210, 82, 62), 2.0,
  361 >>                          Dice(2, 8, 3), "liquid_flame"),
  362        "hellhound": RareVariant("Pokolkutya falkavezér", (214, 112, 54), 2.0,
  363 >>                              Dice(1, 12, 2), "frost"),
  364    }
  365    
  366    
  367 >> def maybe_rare_variant(monster: Monster, rng, chance: float = 0.02) -> Monster:
  368 >>     """Promote ``monster`` to its family's rare variant with a small chance."""
  369        variant = RARE_VARIANTS.get(getattr(monster, "template_key", ""))
  370 >>     if variant is None or rng.random() >= chance:
  371            return monster
  372        monster.name = variant.name
--- 375–379. sor ---
  375        monster.hp = monster.max_hp
  376        if monster.attack is not None:
  377 >>         monster.attack = replace(monster.attack, dice=variant.dice,
  378                                     hit_bonus=monster.attack.hit_bonus + 1)
  379        monster.loot = [variant.drop]
--- 398–402. sor ---
  398        style = AttackStyle(
  399            name=template.name,
  400 >>         dice=template.dice,
  401            windup=template.windup,
  402            cooldown=template.cooldown,
... további találatok elhagyva ebben a fájlban ...
```

#### RNG-audit: `game/data/items.py` (131 találat)

```python
--- 12–16. sor ---
   12    from dataclasses import dataclass
   13    
   14 >> from game.core.dice_and_rules import Dice
   15    
   16    
--- 19–23. sor ---
   19        key: str
   20        name: str
   21 >>     dice: Dice
   22        windup: float
   23        cooldown: float
--- 62–66. sor ---
   62        name: str
   63        kind: str                    # heal | antidote | holy | ward | potion/scroll effects
   64 >>     dice: Dice | None
   65        description: str
   66        color: tuple[int, int, int] = (200, 80, 80)
--- 81–85. sor ---
   81        description: str
   82        effect: str
   83 >>     proc: float = 0.0            # chance per landed hit; 0 for passive effects
   84    
   85    
--- 90–103. sor ---
   90        # --- tier 1: sewers ---------------------------------------------------
   91        "worn_shortsword": Weapon(
   92 >>         "worn_shortsword", "Kopott rövidkard", Dice(1, 6), windup=0.26, cooldown=0.85,
   93            reach=1.7, color=(176, 172, 158), tier=1,
   94            description="Kicsorbált, de gyors penge. Sebzés: 1–6.",
   95        ),
   96        "dagger": Weapon(
   97 >>         "dagger", "Tőr", Dice(1, 4, 1), windup=0.16, cooldown=0.55, reach=1.4,
   98            hit_bonus=2, tier=1, description="Gyors, rövid pengéjű támadás. Sebzés: 2–5.",
   99        ),
  100        "poisoned_dagger": Weapon(
  101 >>         "poisoned_dagger", "Mérgezett tőr", Dice(1, 4, 2), windup=0.16, cooldown=0.55,
  102            reach=1.4, hit_bonus=2, damage_type="poison", status_key="poison",
  103            color=(150, 196, 118), tier=1,
--- 106–140. sor ---
  106        ),
  107        "rapier": Weapon(
  108 >>         "rapier", "Tőrkard", Dice(1, 6, 1), windup=0.18, cooldown=0.70, reach=1.9,
  109            hit_bonus=2, str_req=10, color=(204, 208, 216), tier=1,
  110            description="Karcsú, fürge szúrófegyver. Sebzés: 2–7, +2 találat, gyors cooldown.",
  111        ),
  112        "cudgel": Weapon(
  113 >>         "cudgel", "Bunkó", Dice(1, 6, 2), windup=0.38, cooldown=1.10, reach=1.6,
  114            hit_bonus=0, str_req=9, color=(138, 104, 62), tier=1,
  115            description="Vaskos fatuskó. Sebzés: 3–8, lassú, de megbízható.",
  116        ),
  117        "club": Weapon(
  118 >>         "club", "Dorong", Dice(1, 6, 1), windup=0.36, cooldown=1.05, reach=1.7,
  119            hit_bonus=0, str_req=9, color=(146, 112, 68), tier=1,
  120            description="Egyszerű zúzófa, vasalt véggel. Sebzés: 2–7, olcsó és strapabíró.",
  121        ),
  122        "mage_staff": Weapon(
  123 >>         "mage_staff", "Máguspálca", Dice(1, 6, 2), windup=0.34, cooldown=0.95,
  124            reach=2.0, hit_bonus=1, damage_type="fire", color=(168, 132, 210), tier=1,
  125            description="Csillagvégű pálca – sebzés: 3–8 tűz, 2,0 csempe hatótáv.",
  126        ),
  127        "shortsword": Weapon(
  128 >>         "shortsword", "Rövidkard", Dice(1, 8), windup=0.26, cooldown=0.82, reach=1.8,
  129            hit_bonus=1, color=(196, 200, 210), tier=1,
  130            description="Kiegyensúlyozott kard rövid pengével. Sebzés: 1–8, +1 találat.",
  131        ),
  132        "hand_axe": Weapon(
  133 >>         "hand_axe", "Kézicsatak", Dice(1, 8, 1), windup=0.34, cooldown=1.00, reach=1.6,
  134            hit_bonus=0, str_req=10, color=(172, 168, 156), tier=1,
  135            description="Egykezes csatabárd. Sebzés: 2–9, széles csapás.",
  136        ),
  137        "spear": Weapon(
  138 >>         "spear", "Lándzsa", Dice(1, 10, 1), windup=0.32, cooldown=0.90, reach=2.55,
  139            hit_bonus=1, str_req=11, color=(188, 172, 138), tier=2,
  140            description="Hosszú nyelű szúrófegyver. Sebzés: 2–11, 2,55 csempe hatótáv. "
--- 142–146. sor ---
  142        ),
  143        "knuckleduster": Weapon(
  144 >>         "knuckleduster", "Vasököl", Dice(1, 4, 1), windup=0.12, cooldown=0.42,
  145            reach=1.15, hit_bonus=2, color=(158, 156, 152), tier=1,
  146            description="Vasba öntött boxer – sebzés: 2–5, villámgyors, +2 találat. "
--- 149–168. sor ---
  149        # --- tier 2: prison ---------------------------------------------------
  150        "dirk": Weapon(
  151 >>         "dirk", "Tőrkés", Dice(1, 6, 2), windup=0.17, cooldown=0.52, reach=1.45,
  152            hit_bonus=3, color=(178, 182, 190), tier=2,
  153            description="Hosszú, keskeny tőr – sebzés: 3–8, +3 találat, villámgyors.",
  154        ),
  155        "quarterstaff": Weapon(
  156 >>         "quarterstaff", "Hosszúbot", Dice(1, 8, 1), windup=0.24, cooldown=0.78,
  157            reach=2.35, hit_bonus=1, color=(140, 106, 64), tier=2,
  158            description="Kétkezes hosszúbot – sebzés: 2–9, nagy hatótáv, gyors forgatás.",
  159        ),
  160        "sword": Weapon(
  161 >>         "sword", "Kard", Dice(1, 8, 1), windup=0.30, cooldown=0.95, reach=1.85,
  162            hit_bonus=1, color=(210, 205, 185), tier=3,
  163            description="Kiegyensúlyozott kard. Sebzés: 2–9, 1,85 csempényi hatótáv.",
  164        ),
  165        "bastard_sword": Weapon(
  166 >>         "bastard_sword", "Fattyúkard", Dice(1, 10, 1), windup=0.34, cooldown=0.95,
  167            reach=2.0, hit_bonus=1, str_req=12, color=(204, 206, 214), tier=3,
  168            description="Hosszú markolatú, robusztus penge – sebzés: 2–11, egy vagy két "
--- 170–184. sor ---
  170        ),
  171        "mace": Weapon(
  172 >>         "mace", "Buzogány", Dice(2, 4, 1), windup=0.40, cooldown=1.20, reach=1.85,
  173            hit_bonus=0, str_req=11, color=(158, 158, 166), tier=3,
  174            description="Lassú, de nagyot üt. Sebzés: 3–9.",
  175        ),
  176        "morning_star": Weapon(
  177 >>         "morning_star", "Hajnalcsillag", Dice(2, 4, 2), windup=0.44, cooldown=1.22,
  178            reach=1.9, hit_bonus=0, str_req=12, color=(164, 162, 168), tier=3,
  179            description="Tüskés vaskosár a nyélen – sebzés: 4–10, nehéz, de mélyre hatol.",
  180        ),
  181        "pickaxe": Weapon(
  182 >>         "pickaxe", "Csákány", Dice(1, 6, 3), windup=0.38, cooldown=1.02, reach=1.7,
  183            hit_bonus=0, str_req=11, color=(142, 126, 96), tier=2,
  184            description="Bányászcsákány – sebzés: 4–9, páncélt repeszt, és a kőfalat is "
--- 186–210. sor ---
  186        ),
  187        "scimitar": Weapon(
  188 >>         "scimitar", "Szablya", Dice(1, 8, 2), windup=0.26, cooldown=0.84, reach=1.9,
  189            hit_bonus=1, str_req=11, color=(214, 208, 186), tier=2,
  190            description="Ívelt pengéjű szablya – sebzés: 3–10, gyors suhintás.",
  191        ),
  192        "sickle": Weapon(
  193 >>         "sickle", "Sarló", Dice(1, 6, 2), windup=0.22, cooldown=0.74, reach=1.6,
  194            str_req=9, color=(172, 174, 180), tier=2,
  195            description="Rövid nyelű sarló – sebzés: 3–8, gyors, íves vágás.",
  196        ),
  197        "sai": Weapon(
  198 >>         "sai", "Sai", Dice(1, 4, 2), windup=0.14, cooldown=0.50, reach=1.4,
  199            hit_bonus=3, str_req=10, color=(190, 194, 202), tier=3,
  200            description="Kétágú villa – sebzés: 3–6, +3 találat, villámgyors, kitűnő hárításhoz.",
  201        ),
  202        "whip": Weapon(
  203 >>         "whip", "Ostor", Dice(1, 6, 2), windup=0.22, cooldown=0.72, reach=2.9,
  204            hit_bonus=1, color=(148, 100, 66), tier=2,
  205            description="Bőrostor – sebzés: 3–8, 2,9 csempe hatótáv - távolról csap.",
  206        ),
  207        "longsword": Weapon(
  208 >>         "longsword", "Hosszúkard", Dice(2, 4, 1), windup=0.34, cooldown=0.95, reach=2.0,
  209            hit_bonus=1, str_req=13, color=(206, 208, 218), tier=4,
  210            description="Nemesi pengéje. Sebzés: 3–9, 2,0 csempe hatótáv. "
--- 213–237. sor ---
  213        # --- tier 3: caves / dwarven -----------------------------------------
  214        "battle_axe": Weapon(
  215 >>         "battle_axe", "Csatabárd", Dice(1, 10, 2), windup=0.42, cooldown=1.12, reach=1.85,
  216            hit_bonus=0, str_req=13, color=(184, 180, 168), tier=4,
  217            description="Nehéz csatabárd – sebzés: 3–12, mély sebek.",
  218        ),
  219        "flail": Weapon(
  220 >>         "flail", "Láncos buzogány", Dice(2, 6, 1), windup=0.46, cooldown=1.24, reach=2.1,
  221            hit_bonus=-1, str_req=14, color=(150, 146, 138), tier=3,
  222            description="Láncon forgó golyó – sebzés: 3–13, de -1 találat (nehéz irányítani).",
  223        ),
  224        "runic_blade": Weapon(
  225 >>         "runic_blade", "Rúnapenge", Dice(1, 10, 2), windup=0.30, cooldown=0.92, reach=2.0,
  226            hit_bonus=1, str_req=12, damage_type="fire", color=(150, 196, 236), tier=3,
  227            description="Rúnákkal ékelt penge – sebzés: 3–12 tűz, +1 találat.",
  228        ),
  229        "assassins_blade": Weapon(
  230 >>         "assassins_blade", "Orgyilkos penge", Dice(1, 8, 2), windup=0.18, cooldown=0.64,
  231            reach=1.55, hit_bonus=4, str_req=11, color=(84, 78, 104), tier=4,
  232            description="Hullámos, sötét penge – sebzés: 3–10, +4 találat, orvul üt a legjobban.",
  233        ),
  234        "crossbow": Weapon(
  235 >>         "crossbow", "Számszeríj", Dice(1, 12, 1), windup=0.55, cooldown=1.60, reach=10.0,
  236            ranged=True, projectile_speed=720.0, hit_bonus=2, str_req=12,
  237            color=(166, 128, 74), tier=3,
--- 239–243. sor ---
  239        ),
  240        "light_crossbow": Weapon(
  241 >>         "light_crossbow", "Kis számszeríj", Dice(1, 10, 2), windup=0.38, cooldown=1.50,
  242            reach=8.5, ranged=True, projectile_speed=700.0, hit_bonus=1, str_req=9,
  243            color=(178, 146, 92), tier=2,
--- 246–250. sor ---
  246        ),
  247        "heavy_crossbow": Weapon(
  248 >>         "heavy_crossbow", "Nagy számszeríj", Dice(2, 8, 4), windup=0.60, cooldown=2.75,
  249            reach=11.0, ranged=True, projectile_speed=760.0, hit_bonus=1, str_req=13,
  250            color=(138, 108, 66), tier=4,
--- 253–262. sor ---
  253        ),
  254        "katana": Weapon(
  255 >>         "katana", "Katana", Dice(2, 6, 1), windup=0.22, cooldown=0.68, reach=2.0,
  256            hit_bonus=2, str_req=13, color=(214, 220, 228), tier=3,
  257            description="Ívelt, éles penge – sebzés: 3–13, villámgyors vágások.",
  258        ),
  259        "broadsword": Weapon(
  260 >>         "broadsword", "Pallos", Dice(2, 6, 1), windup=0.44, cooldown=1.18, reach=2.0,
  261            hit_bonus=0, str_req=15, color=(198, 196, 204), tier=3,
  262            description="Széles, nehéz pallos. Sebzés: 3–13, lassú, de nagyot sebez. "
--- 265–289. sor ---
  265        # --- tier 4: demon halls / throne ------------------------------------
  266        "greatsword": Weapon(
  267 >>         "greatsword", "Nagykard", Dice(2, 8, 2), windup=0.50, cooldown=1.28, reach=2.3,
  268            hit_bonus=0, str_req=16, color=(202, 206, 218), tier=4,
  269            description="Kétkezes nagykard – sebzés: 4–18, hatalmas csapások.",
  270        ),
  271        "war_hammer": Weapon(
  272 >>         "war_hammer", "Hadikalapács", Dice(2, 8, 1), windup=0.54, cooldown=1.36, reach=1.9,
  273            hit_bonus=-1, str_req=16, color=(148, 148, 156), tier=5,
  274            description="Páncéltörő hadikalapács – sebzés: 3–17, -1 találat, de brutális sebzés.",
  275        ),
  276        "glaive": Weapon(
  277 >>         "glaive", "Alabárd", Dice(2, 6, 2), windup=0.40, cooldown=1.10, reach=3.0,
  278            hit_bonus=1, str_req=14, color=(190, 194, 204), tier=5,
  279            description="Rúdra szerelt alárdpenge – sebzés: 4–14, 3,0 csempe hatótáv.",
  280        ),
  281        "greataxe": Weapon(
  282 >>         "greataxe", "Nagy csatabárd", Dice(3, 6, 1), windup=0.58, cooldown=1.42, reach=2.0,
  283            hit_bonus=-1, str_req=17, color=(178, 174, 162), tier=4,
  284            description="Kétkezes óriásbárd – sebzés: 4–19, -1 találat, de lesújtó.",
  285        ),
  286        "stone_gauntlet": Weapon(
  287 >>         "stone_gauntlet", "Kőkesztyű", Dice(1, 6, 2), windup=0.14, cooldown=0.46,
  288            reach=1.2, hit_bonus=2, str_req=12, color=(150, 148, 142), tier=5,
  289            description="Kőlemezes kesztyű – sebzés: 3–8, villámgyors, +2 találat. "
--- 291–295. sor ---
  291        ),
  292        "war_scythe": Weapon(
  293 >>         "war_scythe", "Háborús kasza", Dice(2, 8, 1), windup=0.48, cooldown=1.22, reach=2.9,
  294            hit_bonus=0, str_req=15, damage_type="necrotic",
  295            color=(146, 138, 150), tier=4,
--- 298–307. sor ---
  298        # --- thrown / ranged weapons -----------------------------------------
  299        "dart": Weapon(
  300 >>         "dart", "Dárda", Dice(1, 4, 1), windup=0.18, cooldown=0.55,         reach=6.5, ranged=True, projectile_speed=660.0, hit_bonus=2, color=(186, 178, 150),
  301            tier=1, durability=6,
  302            description="Könnyű dobódárda – sebzés: 2–5, gyors, 6,5 csempe, 6 találatig bírja.",
  303        ),
  304        "incendiary_dart": Weapon(
  305 >>         "incendiary_dart", "Gyújtódárda", Dice(1, 4, 2), windup=0.22, cooldown=0.85,
  306            reach=7.0, ranged=True, projectile_speed=600.0, hit_bonus=1,
  307            damage_type="fire", status_key="burn", color=(238, 132, 62), tier=2,
--- 310–314. sor ---
  310        ),
  311        "shuriken": Weapon(
  312 >>         "shuriken", "Shuriken", Dice(1, 4, 2), windup=0.12, cooldown=0.48,
  313            reach=7.5, ranged=True, projectile_speed=760.0, hit_bonus=3,
  314            color=(198, 204, 212), tier=2, durability=5,
--- 316–320. sor ---
  316        ),
  317        "curare_dart": Weapon(
  318 >>         "curare_dart", "Curare dárda", Dice(1, 4, 1), windup=0.20, cooldown=0.70,
  319            reach=7.0, ranged=True, projectile_speed=610.0, hit_bonus=2,
  320            damage_type="poison", status_key="poison", color=(132, 190, 110), tier=2,
--- 323–327. sor ---
  323        ),
  324        "javelin": Weapon(
  325 >>         "javelin", "Hajítólándzsa", Dice(1, 8, 1), windup=0.30, cooldown=0.90,
  326            reach=8.0, ranged=True, projectile_speed=640.0, hit_bonus=1, str_req=11,
  327            color=(176, 156, 118), tier=4, durability=3,
--- 329–333. sor ---
  329        ),
  330        "tomahawk": Weapon(
  331 >>         "tomahawk", "Hajítóbalta", Dice(1, 6, 2), windup=0.26, cooldown=0.78,
  332            reach=7.5, ranged=True, projectile_speed=680.0, hit_bonus=1,
  333            color=(168, 142, 106), tier=4, durability=3,
--- 335–339. sor ---
  335        ),
  336        "boomerang": Weapon(
  337 >>         "boomerang", "Bumeráng", Dice(1, 6, 1), windup=0.24, cooldown=0.72,
  338            reach=7.0, ranged=True, projectile_speed=560.0, hit_bonus=2,
  339            color=(150, 116, 72), tier=3, durability=4,
... további találatok elhagyva ebben a fájlban ...
```

#### RNG-audit: `game/data/traps.py` (53 találat)

```python
--- 7–18. sor ---
    7    
    8    * ``min_depth``  - first dungeon floor it may spawn on,
    9 >> * ``weight``     - its relative spawn weight on an eligible floor,
   10 >> * ``trend``      - how that weight shifts as the dungeon gets deeper,
   11    * ``frame``      - the forged iron/stone frame colour,
   12    * ``palette``    - the emblem's exact colours (hex values from the wiki table).
   13    
   14 >> The spawn chance on a floor is ``weight_at(floor) / sum(weight_at(floor))``
   15    over every trap whose ``min_depth`` has been reached.  No trap is hard-wired
   16 >> to a single zone: the depth gate and the weight curve make the early floors
   17    lean and the deep halls deadly.
   18    """
--- 22–26. sor ---
   22    from dataclasses import dataclass
   23    
   24 >> from game.core.dice_and_rules import Dice
   25    
   26    Color = tuple[int, int, int]
--- 36–40. sor ---
   36        key: str
   37        name: str
   38 >>     dice: Dice
   39        save_dc: int
   40        damage_type: str
--- 42–46. sor ---
   42        effect: str
   43        min_depth: int
   44 >>     weight: float
   45        trend: str
   46        frame: Color
--- 54–58. sor ---
   54    
   55        def weight_at(self, floor: int) -> float:
   56 >>         """Relative spawn weight on ``floor`` (0 before ``min_depth``)."""
   57            floor = max(1, int(floor))
   58            if floor < self.min_depth:
--- 67–71. sor ---
   67            else:
   68                factor = 1.0
   69 >>         return max(0.5, self.weight * factor)
   70    
   71    
--- 85–96. sor ---
   85    
   86    def _trap(
   87 >>     key: str, name: str, dice: Dice, dc: int, damage_type: str,
   88 >>     status_key: str | None, effect: str, min_depth: int, weight: float,
   89        trend: str, frame: str, palette: tuple[str, ...], description: str,
   90    ) -> TrapType:
   91        return TrapType(
   92 >>         key=key, name=name, dice=dice, save_dc=dc,
   93            damage_type=damage_type, status_key=status_key, effect=effect,
   94 >>         min_depth=min_depth, weight=weight, trend=trend,
   95            frame=_hex(frame), palette=tuple(_hex(value) for value in palette),
   96            description=description,
--- 100–204. sor ---
  100    _TRAPS: tuple[TrapType, ...] = (
  101        # --- elemental --------------------------------------------------------
  102 >>     _trap("burning", "Égő csapda", Dice(1, 6), 12, "fire", "burn", "fire_small",
  103              1, 16.0, "early", "#2E2A29", ("#FF6A00", "#D92B1E"),
  104              "Sötétkő és vas keret, belső lángnyelv: a rács alatt parázs izzik."),
  105 >>     _trap("blazing", "Lángoló csapda", Dice(2, 6), 14, "fire", "burn", "fire_big",
  106              6, 9.0, "late", "#231F20", ("#FFC83D", "#FF5E00", "#C81D11"),
  107              "Többrétegű lángmotívum arany, narancs és vörös maggal; a tűz hosszan tombol."),
  108 >>     _trap("chilling", "Hűtő csapda", Dice(1, 8), 13, "cold", "slow", "chill",
  109              1, 12.0, "flat", "#36454F", ("#8CE8FF", "#38BDF8"),
  110              "Hűvös kő-acél keret, fagykristály-motívum: jeges pára csap fel."),
  111 >>     _trap("frost", "Fagycsapda", Dice(2, 6), 14, "cold", "root", "freeze",
  112              6, 9.0, "late", "#243447", ("#1D8FE1", "#EAF8FF"),
  113              "Sűrű jégkristályok mély jégkékkel és hófehér tüskékkel; a padlóhoz fagyaszt."),
  114 >>     _trap("shocking", "Villámcsapda", Dice(2, 6), 13, "lightning", "stun", "shock",
  115              1, 12.0, "flat", "#3B4252", ("#38B6FF", "#FFE600"),
  116              "Réz-acél keret, cikkcakkos villám-motívum elektromos kékkel és sárga szikrával."),
  117 >>     _trap("storm", "Viharcsapda", Dice(2, 8), 15, "lightning", "stun", "storm",
  118              11, 5.0, "late", "#1F2937", ("#2563EB", "#22D3EE", "#FEF08A"),
  119              "Nehézfém foglalat, összetett vihar-motívum; a villám körös-körül csap le."),
  120        # --- gas --------------------------------------------------------------
  121 >>     _trap("confusion_gas", "Bódító gáz csapda", Dice(1, 4), 13, "poison", None,
  122              "confusion", 1, 11.0, "flat", "#2D2638", ("#9B5DE5", "#E056FD"),
  123              "Örvényes lila-mályva szimbólum; illatos gáz keveri össze az irányokat."),
  124 >>     _trap("toxic_gas", "Mérgező gáz csapda", Dice(1, 6), 14, "poison", "poison",
  125              "toxic_cloud", 1, 11.0, "flat", "#263028", ("#39B54A", "#7ED957"),
  126              "Gáz- és szellőzőmotívum mérgező zölddel; a felhő marja a tüdőt."),
  127 >>     _trap("corrosive_gas", "Maró gáz csapda", Dice(1, 8), 15, "acid", "corrosion",
  128              "acid_cloud", 11, 8.0, "late", "#2B3022", ("#A3E635", "#84CC16", "#FACC15"),
  129              "Maratott sav-motívum sárgászöld és limonádézöld színekkel; a pára mar."),
  130        # --- alarm / summoning ------------------------------------------------
  131 >>     _trap("flock", "Nyájcsapda", Dice(1, 4), 12, "physical", None, "flock",
  132              1, 7.0, "flat", "#4A443F", ("#F3EFE6", "#C4B59B", "#E6D7C3"),
  133              "Kő-fém keret, gyapjú- és bárány-motívum; denevérek röppennek elő."),
  134 >>     _trap("alarm", "Riasztócsapda", Dice(1, 4), 11, "physical", None, "alarm",
  135              1, 7.0, "flat", "#3D2B24", ("#E11D48", "#F97316", "#C26D3A"),
  136              "Vas-réz keret, harang-motívum; a kondulás minden szörnyet a nyomodba állít."),
  137 >>     _trap("guardian", "Őrcsapda", Dice(1, 6), 13, "physical", None, "guardian",
  138              11, 4.0, "late", "#27272A", ("#BE185D", "#EAB308", "#3F3F46"),
  139              "Őrszem- és pajzsmotívum bíborral, arannyal; kőőr lép elő a padlóból."),
  140 >>     _trap("summoning", "Idézőcsapda", Dice(1, 4), 13, "necrotic", None, "summon",
  141              6, 7.0, "flat", "#231F36", ("#6D28D9", "#4338CA"),
  142              "Idézőkör mélylilával és indigóval; a vésett körből lények lépnek ki."),
  143 >>     _trap("distortion", "Torzítócsapda", Dice(1, 6), 13, "force", "stun", "distort",
  144              16, 3.0, "late", "#252338", ("#A855F7", "#06B6D4", "#1E3A8A"),
  145              "Aszimmetrikus fémkeret, megtört rúna; a tér összecsavarodik körülötted."),
  146        # --- teleportation ----------------------------------------------------
  147 >>     _trap("disarming", "Lefegyverző csapda", Dice(1, 4), 12, "physical", None,
  148              "disarm", 11, 6.0, "flat", "#374151", ("#CBD5E1", "#64748B"),
  149              "Acélszürke keret, fegyvertörő-béklyó; mágneses hurok rántja ki a fegyvert."),
  150 >>     _trap("teleportation", "Teleportcsapda", Dice(1, 4), 12, "force", None,
  151              "teleport", 6, 7.0, "flat", "#252942", ("#3B82F6", "#8B5CF6"),
  152              "Koncentrikus térkapu-gyűrűk; rúna villan, és máshol tűnsz fel."),
  153 >>     _trap("warping", "Elcsavaró csapda", Dice(2, 6), 14, "force", "confusion",
  154              "warp", 16, 5.0, "late", "#1E243B", ("#1D4ED8", "#9333EA", "#60A5FA"),
  155              "Kettős térörvény mélykékkel és lilával; messzire sodródsz."),
  156        # --- permanent / mechanical ------------------------------------------
  157 >>     _trap("gripping", "Megragadó csapda", Dice(1, 4), 13, "physical", "root",
  158              "grip", 6, 11.0, "flat", "#2B2625", ("#7C2D12", "#3F3F46", "#991B1B"),
  159              "Befelé hajló satukarmok rozsdabarnával; vaskarmok záródnak a bokád köré."),
  160 >>     _trap("flashing", "Villanócsapda", Dice(1, 4), 14, "radiant", "blind",
  161              "flash", 11, 5.0, "flat", "#3B3B38", ("#FFFFFF", "#FDE047", "#BAE6FD"),
  162              "Fénylencse és villanó-csillag; vakító fény villan a szemedbe."),
  163 >>     _trap("gateway", "Kapu-csapda", Dice(1, 4), 14, "force", None, "gateway",
  164              21, 3.0, "late", "#292536", ("#FACC15", "#7E22CE", "#1F1B2E"),
  165              "Sötétkő és aranyozott perem, átjáróív; a szint másik felén tűnsz fel."),
  166        # --- aimed / projectile / lethal -------------------------------------
  167 >>     _trap("worn_dart", "Kopott dárda csapda", Dice(1, 4), 11, "physical", None,
  168              "dart", 1, 15.0, "early", "#4B3F35", ("#9CA3AF", "#78553A", "#6B7280"),
  169              "Kopott fa-vas keret, egyszerű nyílhegy; rozsdás dárda suhan ki a falból."),
  170 >>     _trap("poison_dart", "Mérgezett dárda csapda", Dice(1, 6), 13, "poison",
  171              "poison", "poison_dart", 1, 11.0, "flat", "#2B302C",
  172              ("#94A3B8", "#22C55E"),
  173              "Hegyes dárdahegy acélszürkével és méregzöld heggyel."),
  174 >>     _trap("disintegration", "Szétzúzó csapda", Dice(3, 6), 16, "force", None,
  175              "disintegrate", 16, 7.0, "late", "#2A1E2E",
  176              ("#DB2777", "#F472B6", "#581C87"),
  177              "Fókuszált sugár-motívum bíborral és rózsaszínnel; a test anyaga szétesik."),
  178 >>     _trap("grim", "Kaszás csapda", Dice(2, 8), 16, "necrotic", None, "grim",
  179              16, 4.0, "late", "#141416", ("#991B1B", "#E5E7EB", "#09090B"),
  180              "Koponya- és halálmotívum csontfehérrel, sötétvörössel; a kasza elvágja az életet."),
  181        # --- other ------------------------------------------------------------
  182 >>     _trap("explosive", "Robbanó csapda", Dice(3, 6), 14, "fire", "burn",
  183              "explosive", 6, 8.0, "flat", "#272424",
  184              ("#DC2626", "#F97316", "#374151"),
  185              "Robbanó- és szilánkmotívum puskapor-vörössel; a robbanás szétveti a termet."),
  186 >>     _trap("geyser", "Gejzír csapda", Dice(2, 6), 13, "bludgeoning", None,
  187              "geyser", 6, 7.0, "flat", "#2B3A42",
  188              ("#14B8A6", "#0284C7", "#F0FDFA"),
  189              "Vízsugár- és hullámmotívum türkizzel; a kőcsőből vízoszlop csap fel."),
  190 >>     _trap("ooze", "Nyálkacsapda", Dice(1, 6), 13, "acid", "corrosion", "ooze",
  191              1, 11.0, "flat", "#262B20", ("#166534", "#4D3B24", "#65A30D"),
  192              "Sűrű nyálkacsepp-motívum sötétzölddel és olívazölddel; ragad és mar."),
  193 >>     _trap("pitfall", "Akna csapda", Dice(2, 6), 14, "bludgeoning", "cripple",
  194              "pitfall", 11, 6.0, "flat", "#3F3A36", ("#070709", "#272421"),
  195              "Letört szélű aknakeret mélység-fekete belsővel; a padló beszakad alattad."),
  196 >>     _trap("rockfall", "Kőomlás", Dice(3, 6), 14, "physical", "stun", "rockfall",
  197              11, 11.0, "late", "#3E3C3A", ("#78716C", "#57534E", "#6E5D4F"),
  198              "Repedt kőkeret, leomló szikladarabok; a mennyezet a fejedre szakad."),
  199 >>     _trap("cursing", "Átokcsapda", Dice(1, 6), 15, "necrotic", "weaken",
  200              "curse", 11, 4.0, "flat", "#2E1624", ("#9D174D", "#7E22CE", "#18181B"),
  201              "Átok-rúna és tövismotívum sötétbíborral; a felszerelésedre átok száll."),
  202 >>     _trap("weakening", "Gyengítő csapda", Dice(1, 6), 13, "necrotic", "weaken",
  203              "weaken", 6, 8.0, "flat", "#3B3942", ("#9CA3AF", "#C4B5FD"),
  204              "Megtört, lefelé mutató motívum; szürke pára szívja ki az erőt."),
--- 228–242. sor ---
  228    
  229    def trap_spawn_table(floor: int) -> list[tuple[str, float]]:
  230 >>     """Every trap available on ``floor`` with its current relative weight."""
  231        table: list[tuple[str, float]] = []
  232        for key in TRAP_KEYS:
  233 >>         weight = TRAP_TYPES[key].weight_at(floor)
  234 >>         if weight > 0:
  235 >>             table.append((key, weight))
  236        return table
  237    
  238    
  239    def trap_total_weight(floor: int) -> float:
  240 >>     return sum(weight for _key, weight in trap_spawn_table(floor))
  241    
  242    
--- 249–259. sor ---
  249    
  250    
  251 >> def weighted_trap_key(rng, floor: int) -> str:
  252 >>     """Pick one trap using only the depth-gated weight table."""
  253        table = trap_spawn_table(floor)
  254        if not table:
  255            return "burning"
  256        keys = [key for key, _weight in table]
  257 >>     weights = [weight for _key, weight in table]
  258 >>     return rng.choices(keys, weights=weights, k=1)[0]
  259    
```

#### RNG-audit: `game/game.py` (43 találat)

```python
--- 4–8. sor ---
    4    
    5    import math
    6 >> import random
    7    import time
    8    
--- 16–20. sor ---
   16    from game.core.combat_log import CombatLog
   17    from game.core.dev_console import DevConsole
   18 >> from game.core.dice_and_rules import Dice
   19    from game.core.dungeon_generator import DungeonGenerator
   20    from game.core.gladiator import COMBO_DEFS, combo_ready, perform_combo
--- 98–102. sor ---
   98            self.cli_seed = seed
   99            self.seed = seed if seed is not None else (
  100 >>             int(self.last_seed) if self.last_seed else random.randint(1000, 999999))
  101            self.fps = float(FPS)
  102            self.running = False
--- 189–193. sor ---
  189                    self.cli_seed = None
  190                else:
  191 >>                 seed = random.randint(1000, 999999)
  192            self.seed = seed
  193            self.mode = "playing"
--- 692–696. sor ---
  692                self.show_help = False
  693                return
  694 >>         if self.show_inventory and self._bound("drop_item", key):
  695                self._drop_hovered_item()
  696                return
--- 930–939. sor ---
  930                return
  931            if self.save_slot_menu is not None:
  932 >>             choice = self.hud.save_slot_at(pos)
  933 >>             if choice:
  934 >>                 if choice[0] == "slot":
  935 >>                     self._save_slot_choose(choice[1])
  936                    else:
  937 >>                     self._save_slot_action(choice[1])
  938                return
  939            if self.quit_confirm:
--- 1249–1257. sor ---
 1249                self.log.add("A szintkulcs kattan a zárban, a láda kinyílik.", "loot")
 1250            # 1% of every chest is a mimic.  The generator already flags those, so
 1251 >>         # the faint reddish-brown lid is visible before it is touched; the roll
 1252 >>         # below keeps dynamically created chests at the same 1% chance.
 1253            if getattr(chest, "mimic", False) or (
 1254                    not getattr(chest, "generated", False)
 1255 >>                 and self.engine.rng.random() < 0.01):
 1256                self._spawn_mimic(chest)
 1257                return
--- 1330–1334. sor ---
 1330            mimic.facing = (dx / length, dy / length)
 1331            pool = GEAR_POOLS.get(self.level.zone.key, GEAR_POOLS["sewers"])
 1332 >>         extra = gear_drop(pool[self.floor % len(pool)], self.engine.rng, self.floor)
 1333            mimic.mimic_loot = list(chest.loot) + [extra, "greater_heal", "antidote"]
 1334            mimic.gold = max(20, int(chest.gold) * 2 + self.floor * 4)
--- 1351–1357. sor ---
 1351            if pile.gold:
 1352                self.player.gold += pile.gold
 1353 >>         roll = self.engine.rng.random()
 1354 >>         if roll < 0.18:
 1355 >>             wraith = self.engine.spawn_near("wraith", pile.x, pile.y, 1.6)
 1356                self.log.add("A kupacból szellem támad! Harcolj vagy menekülj!", "boss")
 1357                self.engine.add_floating(pile.x, pile.y - 20, "SZELLEM!", (200, 180, 240))
--- 1482–1486. sor ---
 1482            if not player.remove_item(key):
 1483                return False
 1484 >>         self.level.drop_item(key, item_category(key), spot[0], spot[1],
 1485                                 dropped=True)
 1486            self.log.add(f"Eldobva a földre: {item_display_name(key, self.player)} "
--- 1526–1530. sor ---
 1526            self.notify(f"Gyógyító kút: teljes gyógyulás{detail}")
 1527            self.engine.add_floating(well[0], well[1] - 26, "MAX HP", (236, 96, 96))
 1528 >>         self.engine.spawn_heal_effect(self.player, 30)
 1529    
 1530        # ------------------------------------------------------------------
--- 1718–1722. sor ---
 1718            # Hunger regeneration draws the same red '+' motes as a potion.
 1719            for healed in player.regen_heal_events:
 1720 >>             self.engine.spawn_heal_effect(player, healed)
 1721            player.regen_heal_events.clear()
 1722            if player.hunger_state != previous:
--- 1802–1806. sor ---
 1802                         "(33%) szabadíthat meg tőle.", "magic")
 1803            self.notify(f"ÁTKOZOTT {kind}: {name} - {flavour}")
 1804 >>         self.engine.spawn_curse_smoke(self.player, "in", life=1.8)
 1805            self.engine.add_floating(self.player.x, self.player.y - 38,
 1806                                     f"ÁTKOZOTT {kind}", (214, 62, 62))
--- 1998–2006. sor ---
 1998            deepest = self.floor >= 26
 1999            target_floor = min(26, self.floor + 1)
 2000 >>         diamond = (not deepest) and self.engine.rng.random() < 0.10
 2001    
 2002            if deepest:
 2003                # No floor below the throne: the pit spits the hero back out.
 2004 >>             spot = level.nearest_walkable(old_x, old_y, rng=self.engine.rng)
 2005                player.x, player.y = spot
 2006                player.z = 0.0
--- 2018–2022. sor ---
 2018                        spot = level.nearest_walkable((cx + 0.5) * TILE,
 2019                                                      (cy + 0.5) * TILE,
 2020 >>                                                   rng=self.engine.rng)
 2021                    player.x, player.y = spot
 2022                    self.log.add("A zuhanás egy gyémántkamrában ér véget: a sarokban "
--- 2024–2028. sor ---
 2024                    self.notify("Gyémántkamra - a csonthalomban kulcs lapul.")
 2025                else:
 2026 >>                 spot = level.nearest_walkable(old_x, old_y, rng=self.engine.rng)
 2027                    player.x, player.y = spot
 2028                    self.log.add(f"A szakadék a(z) {target_floor}. szintre vetett.",
--- 2037–2042. sor ---
 2037            max_hp = max(1, int(player.max_hp))
 2038            count = max(1, int(round(max_hp * 0.40 / 3.5)))
 2039 >>         dice = Dice(min(24, count), 6)
 2040 >>         rolled = self.engine.roller.roll_dice(dice)
 2041            low, high = max(1, max_hp // 3), max(1, max_hp // 2)
 2042            damage = max(low, min(high, rolled.total))
--- 2046–2053. sor ---
 2046                         f"({player.hp}/{player.max_hp} HP).", "damage")
 2047            if player.alive and not player.godmode:
 2048 >>             bleed_time = self.engine.rng.uniform(5.0, 10.0)
 2049                player.statuses.add(make_effect("bleed", duration=bleed_time))
 2050                player.statuses.add(make_effect("cripple",
 2051 >>                                             duration=self.engine.rng.uniform(8.0, 14.0)))
 2052                self.log.add(f"A zuhanás vérzést ({bleed_time:.0f} mp) és sántulást okoz. "
 2053                             "Egy gyógyital elállítja a vérzést.", "damage")
--- 2084–2088. sor ---
 2084            """Burn the Ankh: revive with two items, a green bag holds the rest.
 2085    
 2086 >>         35-50% HP, 3-5 seconds of invulnerability, a random legal tile on the
 2087            same floor, the explored map wiped (everything must be found again)
 2088            and the rest of the loot left in a green backpack somewhere on the
--- 2140–2147. sor ---
 2140            player.alive = True
 2141            player.death_handled = False
 2142 >>         player.hp = max(1, min(max_hp, int(round(max_hp * self.engine.rng.uniform(
 2143                0.35, 0.50)))))
 2144            player.statuses.clear_all()
 2145 >>         player.invulnerable_timer = self.engine.rng.uniform(3.0, 5.0)
 2146            player.pending = None
 2147            player.moving = False
--- 2149–2157. sor ---
 2149            self.engine.player_dead = False
 2150    
 2151 >>         # Random legal landing spot on this floor.
 2152            spot = level.nearest_walkable(
 2153 >>             self.engine.rng.uniform(TILE, (level.w - 1) * TILE),
 2154 >>             self.engine.rng.uniform(TILE, (level.h - 1) * TILE),
 2155 >>             rng=self.engine.rng,
 2156            )
 2157            player.x, player.y = spot
--- 2163–2168. sor ---
 2163            if lost:
 2164                for _try in range(80):
 2165 >>                 bx = self.engine.rng.uniform(TILE, (level.w - 1) * TILE)
 2166 >>                 by = self.engine.rng.uniform(TILE, (level.h - 1) * TILE)
 2167                    candidate = level.snap_to_floor(bx, by, 9)
 2168                    if candidate is None:
--- 2177–2181. sor ---
 2177                if bp_spot is None:
 2178                    bp_spot = level.nearest_walkable(player.x, player.y,
 2179 >>                                                  rng=self.engine.rng)
 2180                level.backpacks.append(Backpack(x=bp_spot[0], y=bp_spot[1],
 2181                                                items=lost))
--- 2475–2479. sor ---
 2475            self._cursed_announced.discard(key)
 2476            name = item_name(new_key)
 2477 >>         self.engine.spawn_curse_smoke(self.player, "out", life=1.8)
 2478            self.log.add(f"Átoktörés: {name} átka lefoszlott - a -{curse} átok "
 2479                         f"+{level} fejlesztéssé fordult. Fehér, fényes füst szállt "
--- 2657–2663. sor ---
 2657                       else self.player.armor_upgrade(key))
 2658            if is_cursed(key):
 2659 >>             # The Upgrade scroll has a 33% chance to shatter the curse; on a
 2660                # success the penalty itself becomes the positive upgrade.
 2661 >>             if self.engine.rng.random() < 0.33:
 2662                    if not self.player.consume("upgrade_scroll"):
 2663                        self._close_upgrade_menu()
--- 2669–2673. sor ---
 2669                        new_key, curse, level = result
 2670                        self._cursed_announced.discard(key)
 2671 >>                     self.engine.spawn_curse_smoke(self.player, "out", life=1.8)
 2672                        self.log.add(f"Fejlesztési tekercs: az átok engedett! "
 2673                                     f"{item_name(new_key)} - a -{curse} átok "
```

#### RNG-audit: `game/render3d/mechanical_boss_model.py` (2 találat)

```python
--- 90–95. sor ---
   90                # Interior barycentric triangle, offset toward the outside.
   91                tri = []
   92 >>             for weights in ((0.62, 0.22, 0.16), (0.23, 0.61, 0.16), (0.23, 0.22, 0.55)):
   93 >>                 p = [weights[0] * a[j] + weights[1] * b[j] + weights[2] * c[j] for j in range(3)]
   94                    radial_x = (b[0] + c[0]) * 0.5 / radius
   95                    radial_y = (b[1] + c[1]) * 0.5 / radius
```

#### RNG-audit: `game/render3d/models.py` (6 találat)

```python
--- 1412–1422. sor ---
 1412        roll_length = 0.34
 1413        # ``cylinder`` grows along +z, and ``rotated_y`` turns that +z into +x,
 1414 >>     # so the roll must start at -length/2 or it would hang off to one side
 1415        # of the sheet instead of spanning its whole width.
 1416 >>     roll = cylinder(roll_radius, roll_length, roller, segments=12,
 1417                        z0=-roll_length / 2.0).rotated_y(math.pi / 2)
 1418        for z in (0.045, 0.400):
 1419 >>         mesh.add(roll, offset=(0.0, 0.0, z))
 1420 >>     # Brass end caps, aligned with the roll ends (one capped outward each way).
 1421        for sign in (-1, 1):
 1422            cap = cylinder(roll_radius + 0.003, 0.026, brass, segments=12,
--- 4073–4077. sor ---
 4073    
 4074    # ---------------------------------------------------------------------------
 4075 >> # Model-choice rule
 4076    # ---------------------------------------------------------------------------
 4077    # Melee weapons keep hand geometry: a dagger, a sword, an axe and a staff are
--- 4247–4251. sor ---
 4247    
 4248    # One-handed weapons use the long-standing rig scale.  Two-handed weapons are
 4249 >> # built larger and a little thicker so their weight reads beside a one-handed
 4250    # blade of the same family.
 4251    _ONE_HANDED_HELD_SCALE = 0.62
```

#### RNG-audit: `game/render3d/renderer3d.py` (15 találat)

```python
--- 135–141. sor ---
  135    
  136    
  137 >> def _held_basis(arm_pitch: float, tilt_x: float, tilt_y: float, roll: float = 0.0):
  138 >>     """Rotation of a one-handed weapon: arm swing, carry tilt and swing roll."""
  139 >>     basis = _mat_mul(_rot_z(roll), _rot_x(arm_pitch))
  140        basis = _mat_mul(basis, _rot_y(tilt_y))
  141        return _mat_mul(basis, _rot_x(tilt_x))
--- 176–180. sor ---
  176    
  177    def _arm_ik(shoulder, target, arm_len: float = ARM_LENGTH):
  178 >>     """Pitch, roll and length scale that put a straight arm's palm on target."""
  179        dx = target[0] - shoulder[0]
  180        dy = target[1] - shoulder[1]
--- 185–190. sor ---
  185        across = math.hypot(dx, dy)
  186        pitch = math.atan2(across, -dz)
  187 >>     roll = math.atan2(-dx, dy) if across > 1e-9 else 0.0
  188 >>     return pitch, roll, dist / arm_len
  189    
  190    
--- 283–287. sor ---
  283    
  284        Returns the right-arm pitch plus the held weapon's own extra pitch, forward
  285 >>     push and roll.  The wind-up fills the first 35-40% of the swing; the rest
  286        is the strike.  Blades sweep, axes chop from overhead, blunt weapons drive
  287        down and forward, polearms thrust, whips flick across.
--- 290–294. sor ---
  290        raise_t = (math.sin(min(1.0, t / 0.4) * math.pi / 2.0) if t < 0.4 else 1.0)
  291        strike_t = 0.0 if t < 0.35 else math.sin((t - 0.35) / 0.65 * math.pi)
  292 >>     pose = {"arm": 0.0, "weapon_pitch": 0.0, "forward": 0.0, "roll": 0.0}
  293        if category == "axe":
  294            pose["arm"] = -2.05 * raise_t + 1.55 * strike_t
--- 304–308. sor ---
  304        elif category == "whip":
  305            pose["arm"] = -0.85 * raise_t + 0.75 * strike_t
  306 >>         pose["roll"] = 0.65 * strike_t - 0.45 * raise_t
  307        elif category == "ranged":
  308            pose["arm"] = -0.55 * raise_t
--- 314–318. sor ---
  314            pose["arm"] = -1.15 * raise_t + 0.95 * strike_t
  315            pose["weapon_pitch"] = 0.20 * raise_t - 0.30 * strike_t
  316 >>         pose["roll"] = 0.35 * strike_t
  317        return pose
  318    
--- 1924–1928. sor ---
 1924    
 1925            def emit(mesh: Mesh, offset, pitch: float = 0.0,
 1926 >>                  extra=(0.0, 0.0, 0.0), roll: float = 0.0,
 1927                     coat: tuple[int, int, int] | None = None,
 1928                     basis=None, stretch: float = 1.0) -> None:
--- 1930–1934. sor ---
 1930                if basis is None:
 1931                    cp, sp = math.cos(pitch), math.sin(pitch)
 1932 >>                 cr, sr = math.cos(roll), math.sin(roll)
 1933                    r00, r01, r02 = cr, -sr * cp, sr * sp
 1934                    r10, r11, r12 = sr, cr * cp, -cr * sp
--- 2028–2032. sor ---
 2028                if two_hand_data is not None:
 2029                    ik = two_hand_data[2] if name == "arm_l" else two_hand_data[3]
 2030 >>                 emit(mesh, offset, ik[0], roll=ik[1],
 2031                         coat=shield_coat if name == "arm_l" else None,
 2032                         stretch=ik[2])
--- 2056–2060. sor ---
 2056                        basis = _held_basis(
 2057                            pitch + swing["weapon_pitch"], tilt_x, tilt_y,
 2058 >>                         swing["roll"])
 2059                        emit(weapon, hand,
 2060                             extra=(0.0, -swing["forward"], 0.0),
--- 2679–2683. sor ---
 2679                    # Charging laser: a wide, pulsing danger lane plus dotted
 2680                    # markers along the whole line, so stepping out of it (or
 2681 >>                 # ducking behind a pillar) is a readable, dodgeable choice.
 2682                    pulse = 0.55 + 0.45 * math.sin(self.time * 14.0)
 2683                    lane = tuple(int(c * (0.30 + 0.30 * pulse)) for c in beam.color)
```

#### RNG-audit: `game/render3d/thrown_detail.py` (1 találat)

```python
--- 113–117. sor ---
  113            else:
  114                if i in chips:
  115 >>                 # Stronger alternation makes the tiny bolas weights and club
  116                    # head read as facets even in the small inventory view.
  117                    factor = (0.72 if i % 4 == 0 else 1.24) if key in ('bolas','throwing_club') else (0.82 if i%8==0 else 1.12)
```

#### RNG-audit: `game/ui/hud.py` (13 találat)

```python
--- 524–533. sor ---
  524            # IntelliSense: the matches for the current word, under the input.
  525            try:
  526 >>             choices = console.suggestions(getattr(game, "player", None))
  527            except Exception:
  528 >>             choices = []
  529 >>         if choices:
  530 >>             text = "  ".join(choices[:12])
  531 >>             if len(choices) > 12:
  532                    text += "  …"
  533                surface.blit(small.render(text, True, T.TEAL), (14, rect.bottom - 22))
--- 1105–1109. sor ---
 1105            equipment = [
 1106                ("Fegyver", item_display_name(player.weapon_key, player),
 1107 >>              f"{damage_range_text(player.weapon.dice, equipped_upgrade, player.gear_bonus_total('damage'), player.weapon_curse())} · "
 1108                 f"{player.weapon.windup:.2f}s windup · támadás "
 1109                 f"{player.weapon.hit_bonus + equipped_upgrade - player.weapon_curse() + player.weapon_strength_penalty():+d}",
--- 1427–1433. sor ---
 1427    
 1428        @staticmethod
 1429 >>     def _dice_text(dice, upgrade: int = 0) -> str:
 1430 >>         bonus = dice.bonus + upgrade
 1431 >>         return f"{dice.count}d{dice.sides}{bonus:+d}"
 1432    
 1433        # ------------------------------------------------------------------
--- 1720–1724. sor ---
 1720                                   + description)
 1721                owned = player.item_count(key)
 1722 >>             stat_line = (f"{damage_range_text(entry.dice, upgrade, curse=curse)} · "
 1723                             f"támadás +{entry.hit_bonus + upgrade - curse} · "
 1724                             f"hatótáv {max(1.0, entry.reach - min(0.2, 0.1 * curse)):.1f}")
--- 1889–1893. sor ---
 1889                    if kind == "weapon":
 1890                        weapon = WEAPONS[base]
 1891 >>                     detail = (f"{damage_range_text(weapon.dice, level, curse=curse)} · "
 1892                                  f"támadás +{weapon.hit_bonus + level - curse}")
 1893                    else:
--- 1964–1968. sor ---
 1964                if kind == "weapon":
 1965                    entry = WEAPONS[base]
 1966 >>                 detail = (f"{damage_range_text(entry.dice, upgrade, curse=curse)} · "
 1967                              f"támadás +{entry.hit_bonus + upgrade - curse}")
 1968                else:
--- 2599–2603. sor ---
 2599                f"telegraphs {len(engine.circles)}/{len(engine.beams)}",
 2600                f"hazards {len(level.hazards)}  corpses {len(level.corpses)}  traps {len(level.traps)}",
 2601 >>             f"rules: {engine.rules['attack_mode']}  crit x{engine.rules['crit_multiplier']}  "
 2602                f"AC {game.player.ac_eff}  THAC0 {game.player.thac0}",
 2603                f"kills {engine.kills}  dealt {engine.damage_dealt}  taken {engine.damage_taken}",
```

#### RNG-audit: `game/ui/main_menu.py` (1 találat)

```python
--- 1–5. sor ---
    1    """Shattered Baldurs' Dungeon start menu.
    2    
    3 >> Screens: main, class choice, three save slots, and rebindable settings.
    4    The main screen stays deliberately sparse: title, four buttons, nothing else.
    5    """
```

#### RNG-audit: `game/ui/theme.py` (1 találat)

```python
--- 96–100. sor ---
   96    
   97    # The command tab asks for a real monospace face.  Consolas is the first
   98 >> # choice (it ships with Windows); the list also covers Linux and macOS.
   99    MONO_CANDIDATES = ("consolas", "cascadiamono", "couriernew", "courier",
  100                       "dejavusansmono", "liberationmono", "menlo")
```

#### RNG-audit: `helper/build_exe.py` (1 találat)

```python
--- 344–348. sor ---
  344        parser.add_argument("--name", default=None)
  345        parser.add_argument("--target",
  346 >>                         choices=("game", "floor", "item", "entity", "icon",
  347                                     "editor", "all"),
  348                            default="game", help="which executable to build")
```

#### RNG-audit: `helper/entity_viewer.py` (2 találat)

```python
--- 69–73. sor ---
   69    def _build_catalog() -> list[tuple[str, list[dict]]]:
   70        """Return ``(category, entries)`` covering bosses, monsters and the NPC."""
   71 >>     from game.bosses import spawn_boss
   72        from game.bosses.dm300 import Crystal
   73        from game.bosses.yog_dzewa import FIST_CLASSES
--- 77–81. sor ---
   77        for key, floor in (("goo", 5), ("tengu", 10), ("dm300", 15),
   78                           ("dwarf_king", 20), ("yog_dzewa", 26)):
   79 >>         boss = spawn_boss(key, 0.0, 0.0, floor)
   80            bosses.append(_entry(
   81                key, boss.name, boss.sprite, boss.color, boss.radius,
```

#### RNG-audit: `helper/generate_comparison_report.py` (19 találat)

```python
--- 3–7. sor ---
    3    """
    4    Shattered Baldurs' Dungeon vs Shattered Pixel Dungeon 3.3.8 - kulonbseg-riport
    5 >> (fokuszban az RNG / veletlenszeruseg).
    6    
    7    Beolvassa a sajat projekt Python forrasat es az SPD 3.3.8 Java forrasat,
--- 245–249. sor ---
  245                ["Java sor", "–", f"{sum(j.n_lines for j in spd_java):,}"],
  246                ["Java bájt", "–", f"{sum(j.n_bytes for j in spd_java):,}"],
  247 >>             ["RNG-jellegű sor", f"{sum(len(m.rng_lines) for m in own_mods):,}", f"{sum(len(j.rng_lines) for j in spd_java):,}"],
  248            ]
  249            r.table(["Mutató", "Shattered Baldurs' Dungeon", "SPD 3.3.8 (core + SPD-classes)"], rows)
--- 263–283. sor ---
  263        def ph_rng_top(self):
  264            r = self.rep
  265 >>         r.ln("**Saját játék — legtöbb RNG-jellegű sort tartalmazó fájlok:**")
  266            r.ln()
  267            rows = []
  268            for m in sorted(self.own_py.values(), key=lambda m: -len(m.rng_lines))[:30]:
  269                rows.append([m.rel, str(len(m.rng_lines)), str(m.n_lines)])
  270 >>         r.table(["Fájl", "RNG-sor", "Összes sor"], rows)
  271 >>         r.ln("**SPD 3.3.8 — legtöbb RNG-jellegű sort tartalmazó fájlok:**")
  272            r.ln()
  273            rows = []
  274            for j in sorted(self.spd_java.values(), key=lambda j: -len(j.rng_lines))[:30]:
  275                rows.append([short_rel(j.rel), str(len(j.rng_lines)), str(j.n_lines)])
  276 >>         r.table(["Fájl", "RNG-sor", "Összes sor"], rows)
  277    
  278        def ph_own_rules(self):
  279            r = self.rep
  280            dr = self._own_data("items")
  281 >>         r.ln("**Saját játék — tárgy-gazdasági és RNG-konstansok (kódból):**")
  282            r.ln()
  283            items = [
--- 319–326. sor ---
  319                firstv = next(iter(rv.values()))
  320                fields = [f.name for f in dataclasses.fields(firstv)]
  321 >>             r.ln("**Ritka változatok (`RARE_VARIANTS`, alap esély 2% = `maybe_rare_variant(chance=0.02)`):**")
  322                r.ln()
  323                r.table(["Alap", "Név", "Szín", "HP-szorzó", "Kocka", "Fix drop"],
  324 >>                     [[k, v.name, str(v.color), str(v.hp_mult), str(v.dice), v.drop] for k, v in rv.items()])
  325    
  326        def ph_own_zones(self):
--- 340–346. sor ---
  340            rows = []
  341            for k, t in tr.TRAP_TYPES.items():
  342 >>             rows.append([k, getattr(t, "name", ""), getattr(t, "dice", ""), getattr(t, "save_dc", ""),
  343                             getattr(t, "damage_type", ""), getattr(t, "status_key", ""),
  344 >>                          getattr(t, "min_depth", ""), getattr(t, "weight", ""), getattr(t, "trend", ""),
  345                             getattr(t, "effect", "")])
  346            r.table(["Kulcs", "Név", "Kocka", "DC", "Sebzéstípus", "Státusz", "min_depth", "Súly", "Trend", "Hatás"], rows)
--- 350–354. sor ---
  350            files = [
  351                ("core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/MobSpawner.java", "SPD szörnyforgatókönyv"),
  352 >>             ("SPD-classes/src/main/java/com/watabou/utils/Random.java", "SPD RNG-mag"),
  353                ("core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Succubus.java", "SPD Succubus"),
  354                ("core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/actors/mobs/Piranha.java", "SPD Piranha"),
--- 358–362. sor ---
  358            r.table(["Fájl", "Szerep"], [[a, b] for a, b in files])
  359    
  360 >>     # -- RNG audit appendices ------------------------------------------------
  361        def write_rng_audit(self, title: str, entries, is_spd: bool):
  362            r = self.rep
--- 375–379. sor ---
  375                total_hits += len(hit_lines)
  376                shown_rel = short_rel(rel) if is_spd else rel
  377 >>             r.ln(f"#### RNG-audit: `{shown_rel}` ({len(hit_lines)} találat)")
  378                r.ln()
  379                intervals: list[tuple[int, int]] = []
--- 424–432. sor ---
  424            if n == "own_rng_audit":
  425                entries = {rel: (m.raw, [no for no, _ in m.rng_lines]) for rel, m in self.own_py.items()}
  426 >>             self.write_rng_audit("Függelék A — Saját játék teljes RNG-auditja", entries, False)
  427                return ""
  428            if n == "spd_rng_audit":
  429                entries = {rel: (j.raw, [no for no, _ in j.rng_lines]) for rel, j in self.spd_java.items()}
  430 >>             self.write_rng_audit("Függelék B — SPD 3.3.8 teljes RNG-auditja (core + SPD-classes)", entries, True)
  431                return ""
  432            return f"<!-- ismeretlen placeholder: {n} -->"
--- 515–519. sor ---
  515                    hf.write(s + "\n")
  516    
  517 >>             hw("# Shattered Baldurs' Dungeon vs. Shattered Pixel Dungeon 3.3.8 — Különbségek és RNG-összehasonlító riport")
  518                hw()
  519                hw("**Készült:** 2026-12-15  ")
--- 522–531. sor ---
  522                hw(f"**Kimeneti fájl:** `{self.out}`  ")
  523                hw("**Repository:** `https://github.com/ReuDav/ShatteredBaldursDungeon`  ")
  524 >>             hw("**Jelleg:** statikus, kódszintű összehasonlító riport, kiemelt fókusszal a véletlenszerűségre (RNG)")
  525                hw()
  526                hw("> Ez a harmadik riport a Shattered Baldurs' Dungeon és a Shattered Pixel Dungeon 3.3.8 közötti ")
  527                hw("> különbségeket rendszerezi. Minden állítás a két forrásfa tényleges kódjából származik ")
  528                hw("> (`game/**`, `helper/**`, `tests/**`, illetve `core/src/main/java/**`, `SPD-classes/src/main/java/**`), ")
  529 >>             hw("> valamint a korábban elkészült két nagy forráskód-riportból. A fő hangsúly az RNG-n van: ")
  530                hw("> esélyek, százalékok, súlyozások, dobások, szorzók, véletlen spawn/loot/események. ")
  531                hw("> A forrásfájlokban semmilyen módosítás nem történt, és nem készült git commit. ")
```

#### RNG-audit: `helper/generate_own_source_report.py` (14 találat)

```python
--- 58–62. sor ---
   58    
   59    RNG_RE = re.compile(
   60 >>     r"\brandom\b|\bRandom\b|randint|randrange|\buniform\b|\bchoice\b|\bchoices\b|"
   61        r"\bshuffle\b|\bchance\b|\bCHANCE\b|\bprob\b|\bprobs\b|\bprobability\b|"
   62        r"\bweight\b|\bweights\b|\bWEIGHTS\b|\broll\b|\bROLL\b|\brng\b|\bRNG\b|"
--- 646–650. sor ---
  646                    trunc(m.doc.split("\n")[0], 110) if m.doc else "–",
  647                ])
  648 >>         r.table(["Csoport", "Fájl", "Sor", "Bájt", "Osztály", "Függvény", "RNG-sor", "Számos sor", "Modul-docstring"], rows)
  649    
  650        def ph_zone_table(self):
--- 818–827. sor ---
  818            mods = list(self.py_mods.values())
  819            total = sum(len(m.rng_lines) for m in mods)
  820 >>         r.ln(f"Összes RNG-jellegű sor a Python-forrásban: **{total:,}** ({len(mods)} fájl).")
  821            r.ln()
  822            rows = []
  823            for m in sorted(mods, key=lambda m: -len(m.rng_lines))[:70]:
  824                rows.append([m.rel, str(len(m.rng_lines)), str(m.n_lines), f"{m.rel.count('/')}"])
  825 >>         r.table(["Fájl", "RNG-sor", "Összes sor", "Mélység"], rows)
  826    
  827        def ph_function_index(self, groups=("game", "helper")):
--- 1006–1010. sor ---
 1006            r.ln(f"- **SHA-256:** `{m.sha}`")
 1007            r.ln(f"- **Csoport:** `{self.group_of(m.rel)}`")
 1008 >>         r.ln(f"- **Osztályok:** {len(m.classes)}; **függvények/metódusok:** {len(m.functions)}; **konstansok:** {len(m.constants)}; **RNG-sorok:** {len(m.rng_lines)}; **számos sorok:** {len(m.num_lines)}")
 1009            if m.parse_error:
 1010                r.ln(f"- **AST-hiba:** `{m.parse_error}`")
--- 1048–1052. sor ---
 1048    
 1049            if m.rng_lines:
 1050 >>             r.ln("**RNG-jellegű sorok ebben a fájlban**")
 1051                r.ln()
 1052                r.fence("\n".join(f"{no:5d}| {line.rstrip()}" for no, line in m.rng_lines), "python")
--- 1084–1088. sor ---
 1084            r.ln("Ez a kötet a projekt **minden Python-fájlját** (game/, helper/, tests/, main.py) külön alfejezetben "
 1085                 "dokumentálja: AST-alapú szerkezet (osztályok, mezők, függvények szignatúrákkal, docstringek, hívott "
 1086 >>              "nevek), modulszintű konstansok, RNG-sorok, valamint a **teljes, sorszámozott forráskód**. "
 1087                 "Utána következnek a szöveges konfigurációs/dokumentációs/adatfájlok teljes tartalommal.")
 1088            r.ln()
--- 1122–1129. sor ---
 1122        def write_appendix_rng(self):
 1123            r = self.rep
 1124 >>         r.mark("IV/A függelék: RNG-audit")
 1125 >>         r.heading(2, "IV/A függelék — Teljes RNG-audit (minden véletlenhívás, esély és súly)")
 1126 >>         r.ln("Minden Python-fájl minden olyan sora, amely véletlenhívásra (`random`, `rng`, `randint`, `uniform`, "
 1127 >>              "`choice`, `shuffle`, `chance`, `roll`, `dice`, `crit`, `drop`, `spawn`, `weight`/`WEIGHTS` stb.) utal. "
 1128                 "A találatokat `>>` jelöli, a környezet 2 sor előtte és 2 sor utána. A szakaszok fájlonként következnek.")
 1129            r.ln()
--- 1136–1140. sor ---
 1136                total_files += 1
 1137                total_hits += len(m.rng_lines)
 1138 >>             r.ln(f"#### RNG-audit: `{rel}` ({len(m.rng_lines)} találat)")
 1139                r.ln()
 1140                raw = m.raw
--- 1158–1162. sor ---
 1158                        out.append(f"{no:5d} {marker} {raw[no - 1].rstrip()}")
 1159                r.fence("\n".join(out), "python")
 1160 >>         r.ln(f"**RNG-audit összesítés:** {total_files} fájl, {total_hits:,} találat.")
 1161            r.ln()
 1162    
--- 1386–1390. sor ---
 1386                hw("> szöveges konfigurációit, dokumentációját és adatfájljait dolgozza fel. Minden állítás a fájlokból, ")
 1387                hw("> az AST-elemzésből és az adatmodulokból származik. A III. kötet minden Python-fájl teljes, sorszámozott ")
 1388 >>             hw("> forrását és AST-szerkezetét tartalmazza; a IV. függelékek az RNG-hívásokat, a numerikus paramétereket, ")
 1389                hw("> a fájl-hash-eket és a hívásgráfot gyűjtik össze. A generátor: `helper/generate_own_source_report.py`. ")
 1390                hw("> A projekt forrásfájljaiban semmilyen módosítás nem történt, és nem készült git commit.")
```

#### RNG-audit: `helper/generate_spd_source_report.py` (23 találat)

```python
--- 40–44. sor ---
   40    
   41    RNG_RE = re.compile(
   42 >>     r"Random\.|Math\.random|\bchance\b|\bChance\b|\bchances\b|\bprobability\b|"
   43        r"\bprobabilities\b|\bprob\b|\bprobs\b|\bprobabilistic\b|\bweights?\b|"
   44        r"\bWeighted\b|\bweighted\b|\bspawnWeight\b|\bmobSpawnWeight\b|\brobabilistic\b"
--- 53–58. sor ---
   53        ),
   54        "rooms": re.compile(
   55 >>         r"minWidth|maxWidth|minHeight|maxHeight|sizeFactor|setSizeCat|Random\.|"
   56 >>         r"chance|prob\b|probs\b|chances\b|spawn\w*|place\w*|\.set\(|paint\(|"
   57            r"createItems|createMobs|createEntrance|createExit|secret|connect\w*|"
   58            r"minConnections|maxConnections|maxPrefabSize|SIZE|WIDTH|HEIGHT|"
--- 60–64. sor ---
   60        ),
   61        "levels": re.compile(
   62 >>         r"WIDTH|HEIGHT|width|height|Random\.|chance|prob|spawn|trap|seed|feeling|"
   63            r"Feeling|createMobs|createItems|mobLimit|respawn|transition|painter|builder|"
   64            r"new .*Room|roomEntrance|roomExit|shopOnLevel|bossLevel|depth"
--- 66–75. sor ---
   66        "items": re.compile(
   67            r"\btier\b|\bmin\b|\bmax\b|\bDLY\b|\bAC\b|\bSTR\b|\bbase\b|damage|upgrade|"
   68 >>         r"charges|uses|duration|\blevel\b|\bspan\b|price|value|weight|Random\.|"
   69 >>         r"chance|prob|curse|cursed|quantity|effect|TXT_"
   70        ),
   71        "hero": re.compile(
   72            r"attackSkill|defenseSkill|damageRoll|\bHT\b|\bHP\b|Talent|subClass|"
   73 >>         r"HeroClass|HeroSubClass|ability|Ability|level|lvl|exp\b|XP\b|Random\."
   74        ),
   75    }
--- 176–180. sor ---
  176    
  177    # ---------------------------------------------------------------------------
  178 >> # Java light-weight structural parser
  179    # ---------------------------------------------------------------------------
  180    
--- 728–734. sor ---
  728            if name == "rng_top_files":
  729                return self.ph_rng_top_files()
  730 >>         if name == "spawn_rotation":
  731                rel = CORE_PKG_PREFIX + "actors/mobs/MobSpawner.java"
  732 >>             self.grep_lines(rel, r"case |return new ArrayList|RARE_ALTS|altChance|Random\.Float|add\(|random\(\)", "MobSpawner teljes spawn-forgatókönyv")
  733                return ""
  734            if name == "generator_core":
--- 740–744. sor ---
  740                self.quote_lines(rel, end, min(len(lines), end + 10), "floorSetTierProbs tier-esély tábla")
  741                self.quote_method(rel, "fullReset", 0, "Deck-rendszer inicializálás")
  742 >>             self.quote_method(rel, "random", 0, "Fő tárgygenerálás")
  743                self.quote_method(rel, "randomUsingDefaults", 0, "Alapértelmezett súlyokkal generálás")
  744                self.quote_method(rel, "randomArmor", 1, "Páncél generálás (floorSet)")
--- 802–806. sor ---
  802            ranked = sorted(self.java_files, key=lambda j: -len(j.rng_lines))
  803            total = sum(len(j.rng_lines) for j in self.java_files)
  804 >>         r.ln(f"Összes RNG-jellegű sor a Java-forrásban: **{total:,}**.")
  805            r.ln()
  806            rows = []
--- 808–812. sor ---
  808                rows.append([j.rel[len(CORE_PKG_PREFIX):] if j.rel.startswith(CORE_PKG_PREFIX) else j.rel,
  809                             str(len(j.rng_lines)), str(j.n_lines)])
  810 >>         r.table(["Fájl", "RNG-sor", "Összes sor"], rows)
  811            return ""
  812    
--- 821–825. sor ---
  821            r.ln(f"Buff- és állapotosztályok (`actors/buffs/`): **{len(files)}** fájl.")
  822            r.ln()
  823 >>         r.table(["Fájl", "Osztály", "Ős", "Sorok", "RNG-sor"], rows)
  824    
  825        def ph_chasm_refs(self):
--- 867–871. sor ---
  867                f"- **Deklarált típusok:** {types_txt}",
  868                f"- **Importok:** {len(jf.imports)}",
  869 >>             f"- **RNG-jellegű sorok:** {len(jf.rng_lines)}",
  870                f"- **Mezők/konstansok:** {len(jf.fields)}",
  871                f"- **Metódusok/konstruktorok:** {len(jf.methods)}",
--- 912–916. sor ---
  912    
  913            if jf.rng_lines:
  914 >>             r.ln("**RNG-jellegű sorok ebben a fájlban**")
  915                r.ln()
  916                r.fence("\n".join(f"{no:5d}| {line.rstrip()}" for no, line in jf.rng_lines), "java")
--- 928–932. sor ---
  928                 "Minden fájlnál megtalálható: alapmetaadatok (méret, sor, SHA-256, csomag), a deklarált típusok, "
  929                 "az enum-konstansok, a mezők/konstansok táblázata, a metódusok és konstruktorok listája "
  930 >>              "(sorintervallummal), az RNG-jellegű sorok, valamint a **teljes, sorszámozott forráskód**. "
  931                 "A fájlok csomag/csoport szerint rendezve következnek.")
  932            r.ln()
--- 963–971. sor ---
  963        def write_appendix_rng(self):
  964            r = self.rep
  965 >>         r.mark("IV/A függelék: RNG-audit")
  966 >>         r.heading(2, "IV/A függelék — Teljes RNG-audit (minden véletlenhívás és esély-kifejezés)")
  967            r.ln("A lista minden Java-fájlt bejár, és minden olyan sort kiír 2 sor előzetes és 2 sor utólagos "
  968 >>              "kontextussal, amely `Random.*` hívást, esélyre/valószínűségre/súlyra utaló azonosítót "
  969 >>              "(`chance`, `prob`, `weight`, `spawnWeight` stb.) tartalmaz. A találatokat `>>` jelöli. "
  970                 "A sorok száma a fájl elején látható.")
  971            r.ln()
--- 978–982. sor ---
  978                total_hits += len(jf.rng_lines)
  979                rel = jf.rel
  980 >>             r.ln(f"#### RNG-audit: `{rel}` ({len(jf.rng_lines)} találat)")
  981                r.ln()
  982                raw = jf.raw
--- 1000–1004. sor ---
 1000                        out.append(f"{no:5d} {marker} {raw[no - 1].rstrip()}")
 1001                r.fence("\n".join(out), "java")
 1002 >>         r.ln(f"**RNG-audit összesítés:** {total_files} fájl, {total_hits:,} találat.")
 1003            r.ln()
 1004    
```

#### RNG-audit: `helper/item_viewer.py` (1 találat)

```python
--- 137–141. sor ---
  137                 "desc": (f"{TRAP_TYPES[key].description} Kezdő szint: "
  138                          f"{TRAP_TYPES[key].min_depth}. Súly: "
  139 >>                       f"{TRAP_TYPES[key].weight:g}.")}
  140                for key in TRAP_TYPES
  141            ]),
```

#### RNG-audit: `helper/regenerate_screenshots.py` (2 találat)

```python
--- 8–12. sor ---
    8    -----------
    9    ``docs/screenshot.png``           floor 5, next to the Goo boss
   10 >> ``docs/screenshot_menu.png``      the class-choice screen
   11    ``docs/screenshot_inventory.png`` the equipment/backpack view with a tooltip
   12    
--- 164–168. sor ---
  164        parser.add_argument("--out", default=str(ROOT / "docs"),
  165                            help="célmappa (alapértelmezés: docs/)")
  166 >>     parser.add_argument("--only", action="append", choices=SCREENSHOTS,
  167                            help="csak a megadott kép(ek); többször is használható")
  168        args = parser.parse_args(argv)
```

#### RNG-audit: `helper/seed_map_viewer.py` (4 találat)

```python
--- 24–28. sor ---
   24        G                    floor chooser (26 mini maps)
   25        C                    centre on the up-stairs
   26 >>     R                    random seed and regenerate
   27        TAB                  edit the seed, Enter to apply
   28        F12                  screenshot into helper/screenshots/
--- 35–39. sor ---
   35    import math
   36    import os
   37 >> import random
   38    import sys
   39    from collections import deque
--- 370–374. sor ---
  370                    self.seed_text = str(self.seed)
  371                elif event.key == pygame.K_r:
  372 >>                 self.seed = random.randint(1, 999_999)
  373                    self.regenerate()
  374                    self.status = f"Új seed: {self.seed}"
--- 615–619. sor ---
  615                "Space: szimuláció szünet",
  616                "F/B: szintváltás · G: galéria",
  617 >>             "TAB: seed · R: random seed",
  618                "C: középre · F12: kép · Esc: kilépés",
  619            )
```

#### RNG-audit: `helper/shield_depth_capture.py` (2 találat)

```python
--- 153–157. sor ---
  153        # Toward the camera side of the hero, on open floor: the shield lies in
  154        # front of the hero's feet instead of behind the stairs.
  155 >>     item = game.level.drop_item("round_shield", "armor",
  156                                    player.x + TILE * 0.2, player.y + TILE * 1.5)
  157        _place_camera(game, WORLD_YAW_DEG)
--- 160–164. sor ---
  160            "world_ground": {
  161                "shield_key": "round_shield",
  162 >>             "drop_offset_tiles": [0.2, 1.5],
  163                "distance": round(game.renderer.camera.distance, 4),
  164                "pitch_deg": round(game.renderer.camera.pitch_deg, 3),
```

#### RNG-audit: `helper/subclass_capture.py` (3 találat)

```python
--- 71–75. sor ---
   71        camera.set_pitch(30.0)
   72        camera.yaw = math.radians(0.0)
   73 >>     game.level.drop_item("tengu_mask", "consumable",
   74                             game.player.x + 1.2 * TILE, game.player.y + 0.2 * TILE)
   75        game._sync_camera(0.0)
--- 90–94. sor ---
   90        assert spot is not None, "no floor tile near the hero for the mask close-up"
   91        mx, my = (spot[0] + 0.5) * TILE, (spot[1] + 0.5) * TILE
   92 >>     game.level.drop_item("tengu_mask", "consumable", mx, my)
   93        game.level.update_fov(player.x, player.y, force=True)
   94        camera = game.renderer.camera
--- 108–112. sor ---
  108        _capture(game, output / "mask_closeup_angle.png")
  109    
  110 >>     # 2) Mask choice popup over the backpack.
  111        game = _new_game()
  112        game.player.add_item("tengu_mask", 1)
```

#### RNG-audit: `helper/weapon_tilt_capture.py` (2 találat)

```python
--- 28–32. sor ---
   28    import pygame  # noqa: E402
   29    
   30 >> from game.core.dice_and_rules import Dice  # noqa: E402
   31    from game.core.entities import AttackStyle, PendingAttack  # noqa: E402
   32    from game.core.status import make_effect  # noqa: E402
--- 79–83. sor ---
   79    
   80    def _set_attack(game: Game, progress: float) -> None:
   81 >>     style = AttackStyle("weapon", Dice(1, 6, 0), 0.2, 0.5, 1.0)
   82        game.player.pending = PendingAttack(
   83            style=style, timer=(1.0 - progress), duration=1.0)
```

#### RNG-audit: `tests/test_balance_update.py` (4 találat)

```python
--- 9–13. sor ---
    9    import math
   10    import os
   11 >> import random
   12    import unittest
   13    
--- 106–110. sor ---
  106            # Enemy XP is fixed; depth scales the mimic's body, not its reward.
  107            self.assertEqual(deep.xp, shallow.xp)
  108 >>         self.assertGreater(deep.attack.dice.bonus, shallow.attack.dice.bonus)
  109            self.assertLessEqual(deep.ac, shallow.ac + 1)
  110    
--- 153–160. sor ---
  153    
  154        def test_pre_upgrades_are_rare_but_present(self):
  155 >>         rng = random.Random(2024)
  156            counts = {0: 0, 1: 0, 2: 0, 3: 0}
  157            for _ in range(6000):
  158 >>             counts[split_upgrade(gear_drop("sword", rng, 10))[1]] += 1
  159            self.assertGreater(counts[1], 200)
  160            self.assertGreater(counts[2], 50)
```

#### RNG-audit: `tests/test_bosses.py` (10 találat)

```python
--- 1–5. sor ---
    1    """Boss state machine tests using a lightweight fake engine."""
    2    
    3 >> import random
    4    import unittest
    5    from types import SimpleNamespace
--- 26–30. sor ---
   26            return self.water
   27    
   28 >>     def nearest_walkable(self, x, y, attempts=200, rng=None):
   29            return (x, y)
   30    
--- 38–42. sor ---
   38            self.player = Entity(300, 300, name="Hős", team="player", max_hp=80)
   39            self.level = FakeLevel(5)
   40 >>         self.rng = random.Random(9)
   41            self.circles = []
   42            self.beams = []
--- 46–50. sor ---
   46            self.bursts = []
   47    
   48 >>     def spawn_quake(self, x, y, radius=2.4, life=0.7, color=(206, 170, 96)):
   49            self.quakes.append((x, y, radius, life))
   50    
--- 55–60. sor ---
   55            self.floaters.append((x, y, text, color))
   56    
   57 >>     def spawn_circle(self, x, y, radius_tiles, delay, dice, source, **kwargs):
   58 >>         circle = SimpleNamespace(x=x, y=y, radius=radius_tiles, delay=delay, dice=dice,
   59                                     source=source, label=kwargs.get("label", ""),
   60                                     status_key=kwargs.get("status_key"),
--- 65–79. sor ---
   65            return circle
   66    
   67 >>     def spawn_beam(self, source, angle, length, delay, dice, **kwargs):
   68            beam = SimpleNamespace(source=source, angle=angle, length=length, delay=delay,
   69 >>                                dice=dice, label=kwargs.get("label", ""), end=(source.x, source.y))
   70            self.beams.append(beam)
   71            return beam
   72    
   73 >>     def spawn_entity(self, entity):
   74            self.level.entities.append(entity)
   75            return entity
   76    
   77 >>     def spawn_near(self, key, x, y, radius_tiles=2.0, elite=False):
   78            monster = make_monster(key, x + radius_tiles * 4, y + radius_tiles * 4,
   79                                   self.level.floor)
```

#### RNG-audit: `tests/test_chasm_diamond_healing.py` (2 találat)

```python
--- 148–152. sor ---
  148            game = Game(seed=6)
  149            game.start_new_game("harcos", seed=6)
  150 >>         game.engine.rng.random = lambda: 0.5      # 90% branch
  151            game.player.max_hp = 90
  152            game.player.hp = 90
--- 171–175. sor ---
  171            game = Game(seed=seed)
  172            game.start_new_game("harcos", seed=seed)
  173 >>         game.engine.rng.random = lambda: 0.01     # 10% branch
  174            self.assertTrue(game._jump_into_chasm())
  175            self.assertEqual(game.floor, 2)
```

#### RNG-audit: `tests/test_combat.py` (6 találat)

```python
--- 6–10. sor ---
    6    from game.core.combat_engine import CombatEngine
    7    from game.core.combat_log import CombatLog
    8 >> from game.core.dice_and_rules import Dice
    9    from game.core.entities import Monster
   10    from game.core.player import Player
--- 106–110. sor ---
  106            level.set_tile(12, 10, PILLAR)
  107            engine.fire_projectile(player, player.attack_style(),
  108 >>                                (target.x, target.y), dice=Dice(1, 6, 5))
  109            for _ in range(60):
  110                engine.update(0.02)
--- 116–120. sor ---
  116            level, player, engine = fresh_engine()
  117            source = dummy(engine, player.x + 300, player.y + 300)
  118 >>         engine.spawn_circle(player.x, player.y, 2.0, 0.4, Dice(2, 6, 2), source,
  119                                label="Tesztkör", save_dc=None)
  120            hp_before = player.hp
--- 126–130. sor ---
  126            level, player, engine = fresh_engine(seed=3)
  127            source = dummy(engine, player.x + 300, player.y + 300)
  128 >>         engine.spawn_circle(player.x, player.y, 2.0, 0.2, Dice(2, 6, 2), source,
  129                                label="Mentéses kör", save_dc=14, save_stat="DEX")
  130            for _ in range(20):
--- 136–140. sor ---
  136            level, player, engine = fresh_engine()
  137            level.set_tile(10, 10, PILLAR)
  138 >>         beam = engine.spawn_beam(player, 0.0, 20 * TILE, 0.0, Dice(1, 6),
  139                                     label="Tesztlézer", save_dc=None)
  140            self.assertLess(beam.end[0], 10 * TILE + TILE)
--- 147–151. sor ---
  147        def test_trap_triggers_once(self):
  148            level, player, engine = fresh_engine()
  149 >>         trap = Trap(player.x, player.y, "spike", "Spike csapda", Dice(2, 6), 13)
  150            hp_before = player.hp
  151            engine.trigger_trap(trap)
```

#### RNG-audit: `tests/test_dungeon_spec.py` (1 találat)

```python
--- 1–5. sor ---
    1    """Generator spec checks: scaled rooms, torch exclusivity, doors, shop, bosses.
    2    
    3 >> The checks run over ten seeds and all 26 floors, so a single bad layout roll
    4    cannot slip through.  They cover the numbers the design fixes: room counts,
    5    door width, torch occupancy, one-door shops, boss halls and the final floor.
```

#### RNG-audit: `tests/test_final_polish.py` (3 találat)

```python
--- 21–25. sor ---
   21    
   22    from game.config import TILE  # noqa: E402
   23 >> from game.core.dice_and_rules import Dice  # noqa: E402
   24    from game.core.save_txt import save_game  # noqa: E402
   25    from game.core.world import Chest  # noqa: E402
--- 36–41. sor ---
   36    class TestReadableNumbers(unittest.TestCase):
   37        def test_damage_band_is_written_as_a_range(self):
   38 >>         self.assertEqual(damage_range_text(Dice(1, 8, 1)), "Sebzés: 2–9")
   39 >>         self.assertEqual(damage_range_text(Dice(2, 6, 0), upgrade=2), "Sebzés: 4–14")
   40    
   41        def test_protection_text_matches_the_ac_value(self):
```

#### RNG-audit: `tests/test_final_round.py` (2 találat)

```python
--- 13–17. sor ---
   13    from game.core.combat_engine import CombatEngine  # noqa: E402
   14    from game.core.combat_log import CombatLog  # noqa: E402
   15 >> from game.core.dice_and_rules import Dice  # noqa: E402
   16    from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
   17    from game.core.player import Player  # noqa: E402
--- 186–190. sor ---
  186        def test_guaranteed_stun_circle_stuns_for_two_to_five_seconds(self):
  187            level, player, engine = self._engine()
  188 >>         engine.spawn_circle(player.x, player.y, 1.0, 0.01, Dice(1, 4), None,
  189                label="teszt", status_key="stun", status_duration=4.0,
  190                status_guaranteed=True)
```

#### RNG-audit: `tests/test_goo_visuals.py` (1 találat)

```python
--- 99–103. sor ---
   99            self.assertAlmostEqual(circle.radius, 2.0)
  100            self.assertAlmostEqual(circle.delay, Goo.PUMP_CHARGE_SEC)
  101 >>         self.assertGreater(circle.dice.sides, 6)
  102            self.assertTrue(any("felfújja" in entry.text for entry in engine.log.entries))
  103            before = goo.pump_charge
```

#### RNG-audit: `tests/test_necro_and_elementals.py` (4 találat)

```python
--- 54–58. sor ---
   54            necro = make_monster("necromancer", spot[0], spot[1], 7)
   55            level.entities = [player, necro]
   56 >>         skeleton = engine.spawn_monster("bone_skeleton", spot[0] + TILE, spot[1])
   57            necro.summoned_skeleton = skeleton
   58            skeleton.hp = 1
--- 127–138. sor ---
  127    class TestRareVariantsAndBottle(unittest.TestCase):
  128        def test_a_rare_variant_always_carries_its_fixed_drop(self):
  129 >>         import random
  130            from game.data.bestiary import RARE_VARIANTS, maybe_rare_variant
  131 >>         rng = random.Random(3)
  132            found = None
  133            for _ in range(600):
  134                monster = make_monster("rat", 0.0, 0.0, 4)
  135                before = monster.max_hp
  136 >>             maybe_rare_variant(monster, rng)
  137                if getattr(monster, "rare_variant", False):
  138                    found = monster
```

#### RNG-audit: `tests/test_new_weapons.py` (6 találat)

```python
--- 8–12. sor ---
    8    * the four new melee weapons are never treated as throwing weapons,
    9    * every sprite taken from the wiki has a weapon key and a real 3D mesh,
   10 >> * the choice between a sprite relief and a hand-built model is pinned to the
   11      documented list, so a key cannot move group without anyone noticing.
   12    """
--- 302–306. sor ---
  302    
  303    class TestModelChoiceRule(unittest.TestCase):
  304 >>     """Pin the model-choice rule so it cannot drift silently.
  305    
  306        Every weapon is hand-built geometry now, thrown weapons included: a spear
--- 510–515. sor ---
  510            self.assertAlmostEqual(light.cooldown, 1.5)
  511            self.assertAlmostEqual(heavy.cooldown, 2.75)
  512 >>         light_max = light.dice.count * light.dice.sides + light.dice.bonus
  513 >>         heavy_max = heavy.dice.count * heavy.dice.sides + heavy.dice.bonus
  514            self.assertLess(light_max, heavy_max)
  515    
--- 552–556. sor ---
  552                    self.assertEqual(projectile.ammo_key, "item_dart")
  553                    self.assertIsNone(projectile.model_key)
  554 >>                 self.assertEqual(projectile.dice, WEAPONS[key].dice)
  555    
  556        def test_the_sling_fires_a_small_white_stone(self):
--- 558–562. sor ---
  558            self.assertEqual(stone.ammo_key, "item_sling_stone")
  559            self.assertIsNone(stone.model_key)
  560 >>         self.assertEqual(stone.dice, WEAPONS["sling"].dice)
  561            # The stone mesh is bright and neutral overall, not a grey rock:
  562            # shaded faces still pull the average well above mid grey.
```

#### RNG-audit: `tests/test_piranha_water.py` (2 találat)

```python
--- 159–167. sor ---
  159        def test_rare_piranha_also_drops_meat(self):
  160            from game.data.bestiary import RARE_VARIANTS
  161 >>         import random
  162            fish = make_monster("piranha", 0, 0, 1)
  163            for _ in range(500):
  164                fish = make_monster("piranha", 0, 0, 1)
  165 >>             maybe_rare_variant(fish, random.Random(_), chance=1.0)
  166                if fish.rare_variant:
  167                    break
```

#### RNG-audit: `tests/test_render3d.py` (1 találat)

```python
--- 98–102. sor ---
   98                                    "ranged", "thrown")}
   99            signatures = {(round(p["arm"], 3), round(p["forward"], 3),
  100 >>                        round(p["roll"], 3)) for p in poses.values()}
  101            self.assertEqual(len(signatures), len(poses))
  102            # A thrust pushes the weapon forward; an axe raises it overhead first.
```

#### RNG-audit: `tests/test_rules.py` (19 találat)

```python
--- 4–8. sor ---
    4    
    5    from game.core.dice_and_rules import (
    6 >>     Dice,
    7        DiceRoller,
    8        Roll,
--- 19–23. sor ---
   19    
   20    class ScriptedRoller(DiceRoller):
   21 >>     """Deterministic roller: fixed d20 queue and fixed damage faces."""
   22    
   23        def __init__(self, d20_values=()):
--- 25–33. sor ---
   25            self.d20_values = list(d20_values)
   26    
   27 >>     def d20(self):
   28            self.roll_count += 1
   29            return self.d20_values.pop(0) if self.d20_values else 10
   30    
   31 >>     def roll(self, count, sides, bonus=0, label=""):
   32            faces = [4 + index for index in range(count)]
   33            self.roll_count += count
--- 39–45. sor ---
   39    class TestDiceNotation(unittest.TestCase):
   40        def test_parse(self):
   41 >>         self.assertEqual(parse_dice("2d6+3"), Dice(2, 6, 3))
   42 >>         self.assertEqual(parse_dice("d20"), Dice(1, 20, 0))
   43 >>         self.assertEqual(parse_dice("1d8 - 1"), Dice(1, 8, -1))
   44            self.assertEqual(parse_dice("3D4").bonus, 0)
   45    
--- 52–57. sor ---
   52            a = DiceRoller(seed=11)
   53            b = DiceRoller(seed=11)
   54 >>         rolls_a = [a.roll(2, 6, 1).total for _ in range(20)]
   55 >>         rolls_b = [b.roll(2, 6, 1).total for _ in range(20)]
   56            self.assertEqual(rolls_a, rolls_b)
   57            self.assertTrue(all(3 <= value <= 13 for value in rolls_a))
--- 80–84. sor ---
   80            self.assertTrue(hit.hit)
   81            self.assertEqual(hit.threshold, 16)
   82 >>         self.assertFalse(hit.crit)
   83    
   84            roller = ScriptedRoller([11])
--- 89–95. sor ---
   89        def test_natural_twenty_and_one(self):
   90            roller = ScriptedRoller([20])
   91 >>         crit = attack_roll(roller, thac0=19, ac=-10, str_hit_mod=0, prof_bonus=0)
   92 >>         self.assertTrue(crit.hit)
   93 >>         self.assertTrue(crit.crit)
   94    
   95            roller = ScriptedRoller([1])
--- 111–115. sor ---
  111            line = result.describe("Hős", "Goblin")
  112            self.assertIn("TALÁLAT", line)
  113 >>         self.assertNotIn("d20", line)
  114            self.assertNotIn("THAC0", line)
  115            self.assertNotIn("AC", line)
--- 119–123. sor ---
  119        def test_plain_damage(self):
  120            roller = ScriptedRoller()
  121 >>         damage = roll_damage(roller, Dice(2, 6, 1), str_mod=2, weapon_mod=1)
  122            # 4 + 5 + 1 + 2 + 1 = 13
  123            self.assertEqual(damage.raw, 13)
--- 126–136. sor ---
  126        def test_critical_doubles_dice(self):
  127            roller = ScriptedRoller()
  128 >>         damage = roll_damage(roller, Dice(2, 6, 1), str_mod=2, crit=True)
  129 >>         self.assertEqual(len(damage.dice.dice), 4)
  130            self.assertEqual(damage.raw, 4 + 5 + 6 + 7 + 1 + 2)
  131    
  132        def test_dr_and_resistance(self):
  133            roller = ScriptedRoller()
  134 >>         damage = roll_damage(roller, Dice(2, 6, 1), str_mod=2, weapon_mod=1,
  135                                 flat_dr=2, resist_pct=0.25)
  136            self.assertEqual(damage.raw, 13)
--- 139–143. sor ---
  139        def test_minimum_damage_before_mitigation(self):
  140            roller = ScriptedRoller()
  141 >>         damage = roll_damage(roller, Dice(1, 4), str_mod=-5)
  142            self.assertEqual(damage.raw, 1)
  143            self.assertEqual(damage.final, 1)
```

#### RNG-audit: `tests/test_seed_dwarven_garden.py` (4 találat)

```python
--- 4–8. sor ---
    4    
    5    import math
    6 >> import random
    7    import unittest
    8    
--- 78–82. sor ---
   78        def __init__(self, entities):
   79            self.entities = entities
   80 >>         self.rng = random.Random(7)
   81            self.damaged = []
   82            self.statuses = []
--- 141–147. sor ---
  141            monster.x = 12.5 * 32
  142            monster.y = 9.5 * 32
  143 >>         engine.rng.random = lambda: 0.10
  144            self.assertTrue(engine._vegetation_hides_player(monster))
  145 >>         engine.rng.random = lambda: 0.90
  146            self.assertFalse(engine._vegetation_hides_player(monster))
  147    
```

#### RNG-audit: `tests/test_shield_rules.py` (3 találat)

```python
--- 23–27. sor ---
   23    
   24    def swing_style() -> AttackStyle:
   25 >>     return AttackStyle("Teszt csapás", WEAPONS["sword"].dice, 0.0, 0.0, 1.8)
   26    
   27    
--- 31–35. sor ---
   31    
   32        def _swing_until(self, engine, attacker, player, text):
   33 >>         """Swing until the wanted floating text appears (a miss is random)."""
   34            for _ in range(80):
   35                engine._melee_attack(attacker, player, swing_style())
--- 42–46. sor ---
   42            player.shield_key = "buckler"
   43            player.inventory.setdefault("buckler", 1)
   44 >>         # Very hard to hit: almost every roll misses, the nat-20 retry covers
   45            # the rare automatic hit.
   46            player.ac = -40
```

#### RNG-audit: `tests/test_subclasses_mask.py` (10 találat)

```python
--- 195–199. sor ---
  195            self.assertTrue(player.become_subclass("gladiator"))
  196            target = dummy(engine, player.x + TILE, player.y, hp=5000)
  197 >>         engine.roller.d20 = lambda: 20
  198            style = player.attack_style()
  199            self.assertEqual(unlocked_combos(0), 0)
--- 227–231. sor ---
  227            player.become_subclass("gladiator")
  228            target = dummy(engine, player.x + TILE, player.y, hp=5000)
  229 >>         engine.roller.d20 = lambda: 20
  230            player.combo_stacks = 6
  231            player.combo_timer = COMBO_TIMEOUT
--- 250–254. sor ---
  250            player = game.player
  251            target = dummy(game.engine, player.x + TILE, player.y, hp=5000)
  252 >>         game.engine.roller.d20 = lambda: 20
  253            player.combo_stacks = 3
  254            player.combo_timer = 7.5
--- 292–303. sor ---
  292            self.assertTrue(player.equip("dagger+3"))
  293            target = dummy(engine, player.x + TILE, player.y, hp=5000)
  294 >>         engine.roller.d20 = lambda: 20
  295            player.statuses.add(make_effect("kai", duration=10.0))
  296            style = player.attack_style()
  297            engine._melee_attack(player, target, style)
  298 >>         expected = (style.dice.count * style.dice.sides + style.dice.bonus
  299                        + player.damage_bonus())
  300            self.assertEqual(5000 - target.hp, expected)
  301 >>         # Sanity: the dagger +3 band's upper limit is used, not a random roll.
  302            self.assertGreaterEqual(expected, 8)
  303    
--- 306–315. sor ---
  306            player.become_subclass("kensai")
  307            target = dummy(engine, player.x + TILE, player.y, hp=5000)
  308 >>         engine.roller.d20 = lambda: 20
  309 >>         # Always roll the minimum (all ones on the damage die).
  310 >>         engine.roller.roll = lambda count, sides, bonus=0: type(
  311                "Roll", (), {"total": count + bonus})()
  312            style = player.attack_style()
  313 >>         highest = (style.dice.count * style.dice.sides + style.dice.bonus
  314                       + player.damage_bonus())
  315            player.statuses.add(make_effect("kai", duration=10.0))
```

#### RNG-audit: `tests/test_succubus_console.py` (6 találat)

```python
--- 1–5. sor ---
    1    """Succubus blink/charm rules and the developer command tab."""
    2    
    3 >> import random
    4    import unittest
    5    from unittest import mock
--- 32–39. sor ---
   32    
   33    
   34 >> class CharmRandom(random.Random):
   35 >>     """Every charm roll lands; other calls still use the real generator."""
   36    
   37 >>     def random(self):
   38            return 0.0
   39    
--- 68–72. sor ---
   68        def test_the_blink_has_one_charm_in_three_and_blocks_only_that_melee(self):
   69            level, player, engine = fresh_engine()
   70 >>         engine.rng = CharmRandom(11)
   71            demoness = make_monster("succubus", player.x + 4 * TILE, player.y, 1)
   72            level.entities.append(demoness)
--- 98–102. sor ---
   98    class FakeResult:
   99        hit = False
  100 >>     crit = False
  101    
  102        def describe(self, attacker, target):
```

#### RNG-audit: `tests/test_trap_system.py` (18 találat)

```python
--- 3–7. sor ---
    3    The spawn table is the contract between the data module, the dungeon
    4    generator and the renderer: every floor must distribute exactly 100% of its
    5 >> chance over traps whose ``min_depth`` has been reached, and no generated trap
    6    may violate that gate.  The three visual states are tested through the real
    7    world update loop, not only through the ``Trap.state`` property.
--- 12–16. sor ---
   12    import math
   13    import os
   14 >> import random
   15    import unittest
   16    
--- 65–69. sor ---
   65    def make_trap(key: str, x: float = 0.0, y: float = 0.0) -> Trap:
   66        data = TRAP_TYPES[key]
   67 >>     return Trap(x, y, data.key, data.name, data.dice, data.save_dc,
   68                    data.damage_type, data.status_key, effect=data.effect)
   69    
--- 82–86. sor ---
   82                data = TRAP_TYPES[key]
   83                self.assertEqual(data.min_depth, expected_depth, key)
   84 >>             self.assertGreater(data.weight, 0.0, key)
   85                self.assertIn(data.trend, {"early", "late", "flat", "peak"}, key)
   86                self.assertTrue(data.name, key)
--- 164–168. sor ---
  164                self.assertGreater(total, 0.0, floor)
  165                self.assertAlmostEqual(
  166 >>                 math.fsum(weight for _key, weight in table), total,
  167                    places=10, msg=f"{floor}. szint",
  168                )
--- 171–181. sor ---
  171                    1.0, places=12, msg=f"{floor}. szint",
  172                )
  173 >>             for key, weight in table:
  174                    data = TRAP_TYPES[key]
  175                    self.assertGreaterEqual(floor, data.min_depth, key)
  176 >>                 self.assertGreater(weight, 0.0, key)
  177 >>                 self.assertAlmostEqual(weight, data.weight_at(floor), places=12)
  178                    self.assertAlmostEqual(
  179 >>                     trap_spawn_chance(floor, key), weight / total, places=12,
  180                    )
  181    
--- 187–192. sor ---
  187                    self.assertEqual(trap_spawn_chance(floor, key), 0.0, (key, floor))
  188                    self.assertNotIn(key, {name for name, _ in trap_spawn_table(floor)})
  189 >>             # At the starting floor the full base weight is active.
  190 >>             self.assertAlmostEqual(data.weight_at(data.min_depth), data.weight,
  191                                       places=12, msg=key)
  192                self.assertGreater(trap_spawn_chance(data.min_depth, key), 0.0, key)
--- 196–216. sor ---
  196                data = TRAP_TYPES[key]
  197                floors = range(data.min_depth, 27)
  198 >>             weights = [data.weight_at(floor) for floor in floors]
  199                if data.trend == "early":
  200 >>                 for before, after in zip(weights, weights[1:]):
  201                        self.assertGreaterEqual(before, after, key)
  202                elif data.trend == "late":
  203 >>                 for before, after in zip(weights, weights[1:]):
  204                        self.assertLessEqual(before, after, key)
  205                elif data.trend == "flat":
  206 >>                 for weight in weights:
  207 >>                     self.assertAlmostEqual(weight, data.weight, places=12, msg=key)
  208    
  209        def test_weighted_pick_only_returns_available_traps(self):
  210            for floor in (1, 2, 6, 11, 16, 21, 26):
  211                available = {key for key, _weight in trap_spawn_table(floor)}
  212 >>             rng = random.Random(9000 + floor)
  213                for _ in range(400):
  214 >>                 self.assertIn(weighted_trap_key(rng, floor), available, floor)
  215    
  216        def test_all_31_traps_are_available_from_floor_21(self):
```

#### RNG-audit: `tests/test_update_systems.py` (10 találat)

```python
--- 15–37. sor ---
   15    
   16    class FakeRng:
   17 >>     """Deterministic stand-in for ``random.Random`` used by the generator."""
   18    
   19 >>     def __init__(self, roll: float = 0.0) -> None:
   20 >>         self.roll = float(roll)
   21            self.calls = 0
   22    
   23 >>     def random(self) -> float:
   24 >>         return self.roll
   25    
   26 >>     def randint(self, a: int, b: int) -> int:
   27            self.calls += 1
   28            span = max(1, b - a + 1)
   29            return a + (self.calls * 7) % span
   30    
   31 >>     def choice(self, seq):
   32            self.calls += 1
   33            return seq[self.calls % len(seq)]
   34    
   35 >>     def shuffle(self, seq) -> None:
   36            return None
   37    
--- 260–264. sor ---
  260            chest = Chest(x=game.player.x + TILE, y=game.player.y, loot=["bread"], gold=5)
  261            level.chests.append(chest)
  262 >>         game.engine.rng = FakeRng(0.0)
  263            game._open_chest(chest)
  264            self.assertTrue(chest.opened)
--- 279–283. sor ---
  279            chest = Chest(x=game.player.x + TILE, y=game.player.y, loot=["bread"], gold=1)
  280            level.chests.append(chest)
  281 >>         game.engine.rng = FakeRng(0.5)      # 50%: no mimic, normal reward
  282            game._open_chest(chest)
  283            self.assertFalse(any(getattr(entity, "template_key", "") == "mimic"
```

#### RNG-audit: `tests/test_weapon_grip_tilt.py` (3 találat)

```python
--- 33–41. sor ---
   33    
   34    
   35 >> def _arm_hand(shoulder, pitch, roll, stretch):
   36        y0 = ARM_LENGTH * stretch * math.sin(pitch)
   37        z0 = -ARM_LENGTH * stretch * math.cos(pitch)
   38 >>     return (shoulder[0] - y0 * math.sin(roll),
   39 >>             shoulder[1] + y0 * math.cos(roll),
   40                shoulder[2] + z0)
   41    
```

#### RNG-audit: `tests/test_xp_kills_star.py` (2 találat)

```python
--- 3–7. sor ---
    3    from __future__ import annotations
    4    
    5 >> import random
    6    import tempfile
    7    import unittest
--- 112–116. sor ---
  112                                 ENEMY_XP[key], key)
  113                rare = maybe_rare_variant(make_monster(key, 0, 0, 1),
  114 >>                                      random.Random(1), chance=1.0)
  115                self.assertEqual(rare.xp, ENEMY_XP[key], key)
  116            self.assertEqual(make_mimic(0, 0, 1).xp, ENEMY_XP["mimic"])
```

#### RNG-audit: `tests/test_zone_monsters.py` (1 találat)

```python
--- 52–56. sor ---
   52                    self.assertEqual(len(rolled), len(set(rolled)), "duplicate entry")
   53                    self.assertEqual(set(rolled), WIKI_POOLS[zone.key])
   54 >>                 self.assertTrue(all(weight > 0 for _key, weight in zone.monsters))
   55                    self.assertTrue(set(rolled) <= set(TEMPLATES),
   56                                    f"missing: {sorted(set(rolled) - set(TEMPLATES))}")
```

**Összesítés:** 61 fájl, 1,248 találat.


## Függelék B — SPD 3.3.8 teljes RNG-auditja (core + SPD-classes)

Minden fájl minden olyan sora, amely véletlenhívásra, esélyre, súlyra, kockadobásra, kritikusra, dropra vagy spawnra utal. A találatokat `>>` jelöli; 2 sor előzetes és 2 sor utólagos kontextus látszik.

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/noosa/Camera.java` (2 találat)

```java
--- 216–221. sor ---
  216    		if ((shakeTime -= Game.elapsed) > 0) {
  217    			float damping = shakeTime / shakeDuration;
  218 >> 			shakeX = Random.Float( -shakeMagX, +shakeMagX ) * damping;
  219 >> 			shakeY = Random.Float( -shakeMagY, +shakeMagY ) * damping;
  220    		} else {
  221    			shakeX = 0;
```

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/noosa/Group.java` (1 találat)

```java
--- 276–280. sor ---
  276    	public synchronized Gizmo random() {
  277    		if (length > 0) {
  278 >> 			return members.get( Random.Int(length) );
  279    		} else {
  280    			return null;
```

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/noosa/audio/Music.java` (6 találat)

```java
--- 79–85. sor ---
   79    	}
   80    
   81 >> 	public synchronized void playTracks( String[] tracks, float[] chances, boolean shuffle){
   82    
   83 >> 		if (tracks == null || tracks.length == 0 || tracks.length != chances.length){
   84    			stop();
   85    			return;
--- 102–106. sor ---
  102    				for (int j = 0; j < tracks.length; j++){
  103    					int i = (j+ofs)%tracks.length;
  104 >> 					if (!tracks[i].equals(trackList[j]) || chances[i] != trackChances[j]){
  105    						sameList = false;
  106    						break;
--- 120–128. sor ---
  120    		lastPlayed = null;
  121    		trackList = tracks;
  122 >> 		trackChances = chances;
  123    		trackQueue.clear();
  124    
  125    		for (int i = 0; i < trackList.length; i++){
  126 >> 			if (Random.Float() < trackChances[i]){
  127    				trackQueue.add(trackList[i]);
  128    			}
--- 197–201. sor ---
  197    		if (trackQueue.isEmpty()) {
  198    			for (int i = 0; i < trackList.length; i++) {
  199 >> 				if (Random.Float() < trackChances[i]) {
  200    					trackQueue.add(trackList[i]);
  201    				}
```

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/noosa/particles/BitmaskEmitter.java` (2 találat)

```java
--- 54–59. sor ---
   54    		float x, y;
   55    		do {
   56 >> 			x = Random.Float( frame.width() ) * mapW;
   57 >> 			y = Random.Float( frame.height() ) * mapH;
   58    		} while ((map.bitmap.getPixel( (int)(x + ofsX), (int)(y + ofsY) ) & 0x000000FF) == 0);
   59    
```

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/noosa/particles/Emitter.java` (7 találat)

```java
--- 90–94. sor ---
   90    	public void start( Factory factory, float interval, int quantity ) {
   91    		//by default the delay is random, up to the interval
   92 >> 		startDelayed( factory, interval, quantity, Random.Float(interval));
   93    	}
   94    
--- 152–157. sor ---
  152    				this,
  153    				index,
  154 >> 				x + Random.Float( width ),
  155 >> 				y + Random.Float( height ) );
  156    		} else {
  157    			if (fillTarget) {
--- 159–170. sor ---
  159    						this,
  160    						index,
  161 >> 						target.x + Random.Float( target.width ),
  162 >> 						target.y + Random.Float( target.height ) );
  163    			} else {
  164    				factory.emit(
  165    						this,
  166    						index,
  167 >> 						target.x + x + Random.Float( width ),
  168 >> 						target.y + y + Random.Float( height ) );
  169    			}
  170    		}
```

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/utils/ColorMath.java` (1 találat)

```java
--- 60–64. sor ---
   60    
   61    	public static int random( int a, int b ) {
   62 >> 		return interpolate( a, b, Random.Float() );
   63    	}
   64    
```

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/utils/Random.java` (14 találat)

```java
--- 171–183. sor ---
  171    	}
  172    
  173 >> 	//returns an index from chances, the probability of each index is the weight values in changes
  174    	//negative values are treated as 0
  175 >> 	public static int chances( float[] chances ) {
  176    
  177 >> 		int length = chances.length;
  178    
  179    		float sum = 0;
  180    		for (int i=0; i < length; i++) {
  181 >> 			sum += Math.max(0, chances[i]);
  182    		}
  183    
--- 189–193. sor ---
  189    		sum = 0;
  190    		for (int i=0; i < length; i++) {
  191 >> 			sum += Math.max(0, chances[i]);
  192    			if (value < sum) {
  193    				return i;
--- 199–213. sor ---
  199    
  200    	@SuppressWarnings("unchecked")
  201 >> 	//returns a key element from chances, the probability of each key is the weight value it maps to
  202 >> 	public static <K> K chances( HashMap<K,Float> chances ) {
  203    
  204 >> 		int size = chances.size();
  205    
  206 >> 		Object[] values = chances.keySet().toArray();
  207 >> 		float[] probs = new float[size];
  208    		float sum = 0;
  209    		for (int i=0; i < size; i++) {
  210 >> 			probs[i] = chances.get( values[i] );
  211 >> 			sum += probs[i];
  212    		}
  213    
--- 218–227. sor ---
  218    		float value = Float( sum );
  219    
  220 >> 		sum = probs[0];
  221    		for (int i=0; i < size; i++) {
  222    			if (value < sum) {
  223    				return (K)values[i];
  224    			}
  225 >> 			sum += probs[i + 1];
  226    		}
  227    
```

#### RNG-audit: `SPD-classes/src/main/java/com/watabou/utils/Rect.java` (2 találat)

```java
--- 137–142. sor ---
  137    	public Point center() {
  138    		return new Point(
  139 >> 				(left + right) / 2 + (((right - left) % 2) == 0 ? Random.Int( 2 ) : 0),
  140 >> 				(top + bottom) / 2 + (((bottom - top) % 2) == 0 ? Random.Int( 2 ) : 0) );
  141    	}
  142    
```

#### RNG-audit: `Bones.java` (6 találat)

```java
--- 93–98. sor ---
   93    		}
   94    
   95 >> 		if (Random.Int(3) != 0) {
   96 >> 			switch (Random.Int(7)) {
   97    				case 0:
   98    					item = hero.belongings.weapon;
--- 135–143. sor ---
  135    			}
  136    
  137 >> 			//if there are few items, there is an increasingly high chance of leaving nothing
  138 >> 			if (Random.Int(3) < items.size()) {
  139 >> 				item = Random.element(items);
  140    				if (item.stackable){
  141 >> 					item.quantity(Random.NormalIntRange(1, (item.quantity() + 1) / 2));
  142    					if (item.quantity() > 3){
  143    						item.quantity(3);
```

#### RNG-audit: `Dungeon.java` (17 találat)

```java
--- 241–245. sor ---
  241    
  242    		//offset seed slightly to avoid output patterns
  243 >> 		Random.pushGenerator( seed+1 );
  244    
  245    			Scroll.initLabels();
--- 252–256. sor ---
  252    			Generator.fullReset();
  253    
  254 >> 		Random.resetGenerators();
  255    
  256    		Statistics.reset();
--- 420–431. sor ---
  420    		lookAhead += 30*branch; //Assumes depth is always 1-30, and branch is always 0 or higher
  421    
  422 >> 		Random.pushGenerator( seed );
  423    
  424    			for (int i = 0; i < lookAhead; i ++) {
  425 >> 				Random.Long(); //we don't care about these values, just need to go through them
  426    			}
  427 >> 			long result = Random.Long();
  428    
  429 >> 		Random.popGenerator();
  430    		return result;
  431    	}
--- 534–540. sor ---
  534    		int floorThisSet = (depth % 5);
  535    
  536 >> 		//pos drops every two floors, (numbers 1-2, and 3-4) with a 50% chance for the earlier one each time.
  537    		int targetPOSLeft = 2 - floorThisSet/2;
  538 >> 		if (floorThisSet % 2 == 1 && Random.Int(2) == 0) targetPOSLeft --;
  539    
  540    		if (targetPOSLeft < posLeftThisSet) return true;
--- 550–555. sor ---
  550    
  551    		int floorThisSet = (depth % 5);
  552 >> 		//chance is floors left / scrolls left
  553 >> 		return Random.Int(5 - floorThisSet) < souLeftThisSet;
  554    	}
  555    
--- 560–565. sor ---
  560    
  561    		int floorThisSet = (depth % 5);
  562 >> 		//chance is floors left / scrolls left
  563 >> 		return Random.Int(5 - floorThisSet) < asLeftThisSet;
  564    	}
  565    
--- 571–575. sor ---
  571    				int floorsVisited = depth - 5;
  572    				if (floorsVisited > 4) floorsVisited--; //skip floor 10
  573 >> 				return Random.Int(9-floorsVisited) == 0; //1/8 chance each floor
  574    			}
  575    		}
--- 579–596. sor ---
  579    	public static boolean intStoneNeeded(){
  580    		//one stone on floors 1-3
  581 >> 		return depth < 5 && !LimitedDrops.INT_STONE.dropped() && Random.Int(4-depth) == 0;
  582    	}
  583    
  584    	public static boolean trinketCataNeeded(){
  585    		//one trinket catalyst on floors 1-3
  586 >> 		return depth < 5 && !LimitedDrops.TRINKET_CATA.dropped() && Random.Int(4-depth) == 0;
  587    	}
  588    
  589    	public static boolean labRoomNeeded(){
  590 >> 		//one laboratory each floor set, in floor 3 or 4, 1/2 chance each floor
  591    		int region = 1+depth/5;
  592    		if (region > LimitedDrops.LAB_ROOM.count){
  593    			int floorThisRegion = depth%5;
  594 >> 			if (floorThisRegion >= 4 || (floorThisRegion == 3 && Random.Int(2) == 0)){
  595    				return true;
  596    			}
```

#### RNG-audit: `QuickSlot.java` (1 találat)

```java
--- 116–120. sor ---
  116    			}
  117    		}
  118 >> 		return Random.element(result);
  119    	}
  120    
```

#### RNG-audit: `actors/Char.java` (13 találat)

```java
--- 220–224. sor ---
  220    			}
  221    			if (!candidates.isEmpty()){
  222 >> 				Dungeon.level.drop( heap.pickUp(), Random.element(candidates) ).sprite.drop( pos );
  223    			}
  224    		}
--- 377–381. sor ---
  377    				enemy.sprite.showStatus( CharSprite.POSITIVE, Messages.get(this, "invulnerable") );
  378    
  379 >> 				Sample.INSTANCE.play(Assets.Sounds.HIT_PARRY, 1f, Random.Float(0.96f, 1.05f));
  380    			}
  381    
--- 506–511. sor ---
  506    			}
  507    			if (visibleFight) {
  508 >> 				if (effectiveDamage > 0 || !enemy.blockSound(Random.Float(0.96f, 1.05f))) {
  509 >> 					hitSound(Random.Float(0.87f, 1.15f));
  510    				}
  511    			}
--- 594–598. sor ---
  594    					//dooking is a playful sound Ferrets can make, like low pitched chirping
  595    					// I doubt this will translate, so it's only in English
  596 >> 					if (hitMissIcon == FloatingText.MISS_TUFT && Messages.lang() == Languages.ENGLISH && Random.Int(10) == 0) {
  597    						enemy.sprite.showStatusWithIcon(CharSprite.NEUTRAL, "dooked", hitMissIcon);
  598    					} else {
--- 649–653. sor ---
  649    		}
  650    
  651 >> 		float acuRoll = Random.Float( acuStat );
  652    		if (attacker.buff(Bless.class) != null) acuRoll *= 1.25f;
  653    		if (attacker.buff(  Hex.class) != null) acuRoll *= 0.8f;
--- 665–669. sor ---
  665    		acuRoll *= accMulti;
  666    
  667 >> 		float defRoll = Random.Float( defStat );
  668    		if (defender.buff(Bless.class) != null) defRoll *= 1.25f;
  669    		if (defender.buff(  Hex.class) != null) defRoll *= 0.8f;
--- 707–711. sor ---
  707    		int dr = 0;
  708    
  709 >> 		dr += Random.NormalIntRange( 0 , Barkskin.currentLevel(this) );
  710    
  711    		return dr;
--- 736–740. sor ---
  736    		if (shield != null && shield.object == enemy.id()){
  737    			int min = 1 + Dungeon.hero.pointsInTalent(Talent.SHIELD_OF_LIGHT);
  738 >> 			damage -= Random.NormalIntRange(min, 2*min);
  739    			damage = Math.max(damage, 0);
  740    		} else if (this == Dungeon.hero
--- 743–747. sor ---
  743    				&& TargetHealthIndicator.instance.target() == enemy){
  744    			//33/50%
  745 >> 			if (Random.Int(6) < 1+Dungeon.hero.pointsInTalent(Talent.SHIELD_OF_LIGHT)){
  746    				damage -= 1;
  747    			}
--- 926–930. sor ---
  926    			dmg -= AntiMagic.drRoll(this, glyphLevel(AntiMagic.class));
  927    			if (buff(ArcaneArmor.class) != null) {
  928 >> 				dmg -= Random.NormalIntRange(0, buff(ArcaneArmor.class).level());
  929    			}
  930    			if (dmg < 0) dmg = 0;
--- 956–960. sor ---
  956    			finalChance *= (float)Math.pow( ((HT - HP) / (float)HT), 2);
  957    
  958 >> 			if (Random.Float() < finalChance) {
  959    				int extraDmg = Math.round(HP*resist(Grim.class));
  960    				dmg += extraDmg;
--- 1253–1257. sor ---
 1253    		if (travelling && Dungeon.level.adjacent( step, pos ) && buff( Vertigo.class ) != null) {
 1254    			sprite.interruptMotion();
 1255 >> 			int newPos = pos + PathFinder.NEIGHBOURS8[Random.Int( 8 )];
 1256    			if (!(Dungeon.level.passable[newPos] || Dungeon.level.avoid[newPos])
 1257    					|| (properties().contains(Property.LARGE) && !Dungeon.level.openSpace[newPos])
```

#### RNG-audit: `actors/blobs/Electricity.java` (2 találat)

```java
--- 41–45. sor ---
   41    
   42    	{
   43 >> 		//acts after mobs, to give them a chance to resist paralysis
   44    		actPriority = MOB_PRIO - 1;
   45    	}
--- 75–79. sor ---
   75    						}
   76    						if (cur[cell] % 2 == 1) {
   77 >> 							ch.damage(Math.round(Random.Float(2 + Dungeon.scalingDepth() / 5f)), this);
   78    							if (!ch.isAlive() && ch == Dungeon.hero){
   79    								Dungeon.fail( this );
```

#### RNG-audit: `actors/blobs/ParalyticGas.java` (1 találat)

```java
--- 34–38. sor ---
   34    
   35    	{
   36 >> 		//acts after mobs, to give them a chance to resist paralysis
   37    		actPriority = MOB_PRIO - 1;
   38    	}
```

#### RNG-audit: `actors/blobs/SacrificialFire.java` (1 találat)

```java
--- 173–177. sor ---
  173    					exp = 1 + ((Mob)ch).EXP;
  174    				}
  175 >> 				exp *= Random.IntRange( 2, 3 );
  176    			} else if (ch instanceof Hero) {
  177    				exp = 1_000_000; //always enough to activate the reward, if you can somehow get it
```

#### RNG-audit: `actors/blobs/WellWater.java` (1 találat)

```java
--- 86–90. sor ---
   86    				int newPlace;
   87    				do {
   88 >> 					newPlace = pos + PathFinder.NEIGHBOURS8[Random.Int( 8 )];
   89    				} while (!Dungeon.level.passable[newPlace] && !Dungeon.level.avoid[newPlace]);
   90    				Dungeon.level.drop( heap.pickUp(), newPlace ).sprite.drop( pos );
```

#### RNG-audit: `actors/buffs/Berserk.java` (3 találat)

```java
--- 105–109. sor ---
  105    				//lose 2.5% of shielding per turn, but no less than 1
  106    				float dmg = (float)Math.ceil(target.shielding() * 0.025f) * HoldFast.buffDecayFactor(target);
  107 >> 				if (Random.Float() < dmg % 1){
  108    					dmg++;
  109    				}
--- 166–171. sor ---
  166    	}
  167    
  168 >> 	public float enchantFactor(float chance){
  169 >> 		return chance + ((Math.min(1f, power) * 0.15f) * ((Hero) target).pointsInTalent(Talent.ENRAGED_CATALYST));
  170    	}
  171    
```

#### RNG-audit: `actors/buffs/Bleeding.java` (1 találat)

```java
--- 98–102. sor ---
   98    		if (target.isAlive()) {
   99    
  100 >> 			level = Random.NormalFloat(level / 2f, level);
  101    			int dmg = Math.round(level);
  102    
```

#### RNG-audit: `actors/buffs/Burning.java` (5 találat)

```java
--- 97–101. sor ---
   97    
   98    			acted = true;
   99 >> 			int damage = Random.NormalIntRange( 1, 3 + Dungeon.scalingDepth()/4 );
  100    			Buff.detach( target, Chill.class);
  101    
--- 109–114. sor ---
  109    				burnIncrement++;
  110    
  111 >> 				//at 4+ turns, there is a (turns-3)/3 chance an item burns
  112 >> 				if (Random.Int(3) < (burnIncrement - 3)){
  113    					burnIncrement = 0;
  114    
--- 124–128. sor ---
  124    
  125    					if (!burnable.isEmpty()){
  126 >> 						Item toBurn = Random.element(burnable).detach(hero.belongings.backpack);
  127    						GLog.w( Messages.capitalize(Messages.get(this, "burnsup", toBurn.title())) );
  128    						if (toBurn instanceof MysteryMeat || toBurn instanceof FrozenCarpaccio){
--- 186–190. sor ---
  186    				int shieldCap = Math.round(shieldChance*4f);
  187    				int shieldGain = (int)shieldChance;
  188 >> 				if (Random.Float() < shieldChance%1) shieldGain++;
  189    				if (shieldCap > 0 && shieldGain > 0){
  190    					Barrier barrier = Buff.affect(ch, Barrier.class);
```

#### RNG-audit: `actors/buffs/ChampionEnemy.java` (2 találat)

```java
--- 96–102. sor ---
   96    
   97    		//we roll for a champion enemy even if we aren't spawning one to ensure that
   98 >> 		//mobsToChampion does not affect levelgen RNG (number of calls to Random.Int() is constant)
   99    		Class<?extends ChampionEnemy> buffCls;
  100 >> 		switch (Random.Int(6)){
  101    			case 0: default:    buffCls = Blazing.class;      break;
  102    			case 1:             buffCls = Projecting.class;   break;
```

#### RNG-audit: `actors/buffs/FireImbue.java` (1 találat)

```java
--- 84–88. sor ---
   84    
   85    	public void proc(Char enemy){
   86 >> 		if (Random.Int(2) == 0)
   87    			Buff.affect( enemy, Burning.class ).reignite( enemy );
   88    
```

#### RNG-audit: `actors/buffs/Frost.java` (1 találat)

```java
--- 71–75. sor ---
   71    
   72    				if (!freezable.isEmpty()){
   73 >> 					Item toFreeze = Random.element(freezable).detach( hero.belongings.backpack );
   74    					GLog.w( Messages.capitalize(Messages.get(this, "freezes", toFreeze.title())) );
   75    					if (toFreeze instanceof Potion){
```

#### RNG-audit: `actors/buffs/GravityChaosTracker.java` (4 találat)

```java
--- 62–66. sor ---
   62    
   63    	//lasts an average of 100 turns, with high variance
   64 >> 	public int left = Random.NormalIntRange(30, 70);
   65    
   66    	public boolean positiveOnly;
--- 105–109. sor ---
  105    					detach();
  106    				} else {
  107 >> 					spend(Random.IntRange(1, 3));
  108    				}
  109    				return true;
--- 113–117. sor ---
  113    		}
  114    
  115 >> 		idx = Random.Int(PathFinder.NEIGHBOURS8.length);
  116    		for (Char ch : Actor.chars()){
  117    			if (Char.hasProp(ch, Char.Property.IMMOVABLE) ||
--- 141–145. sor ---
  141    				detach();
  142    			} else {
  143 >> 				spend(Random.IntRange(1, 3));
  144    			}
  145    		}
```

#### RNG-audit: `actors/buffs/HeroDisguise.java` (1 találat)

```java
--- 59–63. sor ---
   59    			if (cls == null) {
   60    				do {
   61 >> 					cls = Random.oneOf(HeroClass.values());
   62    				} while (cls == ((Hero) target).heroClass);
   63    			}
```

#### RNG-audit: `actors/buffs/HoldFast.java` (1 találat)

```java
--- 52–56. sor ---
   52    	public int armorBonus(){
   53    		if (pos == target.pos && target instanceof Hero){
   54 >> 			return Random.NormalIntRange(((Hero) target).pointsInTalent(Talent.HOLD_FAST), 2*((Hero) target).pointsInTalent(Talent.HOLD_FAST));
   55    		} else {
   56    			detach();
```

#### RNG-audit: `actors/buffs/Ooze.java` (1 találat)

```java
--- 99–103. sor ---
   99    			} else if (Dungeon.scalingDepth() == 5){
  100    				target.damage(1, this); //1 dmg per turn vs Goo
  101 >> 			} else if (Random.Int(2) == 0) {
  102    				target.damage(1, this); //0.5 dmg per turn in sewers
  103    			}
```

#### RNG-audit: `actors/buffs/Paralysis.java` (1 találat)

```java
--- 56–60. sor ---
   56    		}
   57    		resist.damage += damage;
   58 >> 		if (Random.NormalIntRange(0, resist.damage) >= Random.NormalIntRange(0, target.HP)){
   59    			if (Dungeon.level.heroFOV[target.pos]) {
   60    				target.sprite.showStatus(CharSprite.NEUTRAL, Messages.get(this, "out"));
```

#### RNG-audit: `actors/hero/Belongings.java` (1 találat)

```java
--- 400–404. sor ---
  400    		if (owner.buff(LostInventory.class) != null) return null;
  401    
  402 >> 		return Random.element( backpack.items );
  403    	}
  404    
```

#### RNG-audit: `actors/hero/Hero.java` (23 találat)

```java
--- 619–623. sor ---
  619    			buff(RoundShield.GuardTracker.class).hasBlocked = true;
  620    			BuffIndicator.refreshHero();
  621 >> 			Sample.INSTANCE.play(Assets.Sounds.HIT_PARRY, 1, Random.Float(0.96f, 1.05f));
  622    			return Messages.get(RoundShield.GuardTracker.class, "guarded");
  623    		}
--- 626–630. sor ---
  626    			buff(MonkEnergy.MonkAbility.Focus.FocusBuff.class).detach();
  627    			if (sprite != null && sprite.visible) {
  628 >> 				Sample.INSTANCE.play(Assets.Sounds.HIT_PARRY, 1, Random.Float(0.96f, 1.05f));
  629    			}
  630    			return Messages.get(Monk.class, "parried");
--- 639–643. sor ---
  639    
  640    		if (belongings.armor() != null) {
  641 >> 			int armDr = Random.NormalIntRange( belongings.armor().DRMin(), belongings.armor().DRMax());
  642    			if (STR() < belongings.armor().STRReq()){
  643    				armDr -= 2*(belongings.armor().STRReq() - STR());
--- 646–650. sor ---
  646    		}
  647    		if (belongings.weapon() != null && !RingOfForce.fightingUnarmed(this))  {
  648 >> 			int wepDr = Random.NormalIntRange( 0 , belongings.weapon().defenseFactor( this ) );
  649    			if (STR() < ((Weapon)belongings.weapon()).STRReq()){
  650    				wepDr -= 2*(((Weapon)belongings.weapon()).STRReq() - STR());
--- 698–705. sor ---
  698    	//damage rolls that come from the hero can have their RNG influenced by clover
  699    	public static int heroDamageIntRange(int min, int max ){
  700 >> 		if (Random.Float() < ThirteenLeafClover.alterHeroDamageChance()){
  701    			return ThirteenLeafClover.alterDamageRoll(min, max);
  702    		} else {
  703 >> 			return Random.NormalIntRange(min, max);
  704    		}
  705    	}
--- 2240–2244. sor ---
 2240    			}
 2241    
 2242 >> 			Item item = Random.element( items );
 2243    			Dungeon.level.drop( item, cell ).sprite.drop( pos );
 2244    			items.remove( item );
--- 2291–2307. sor ---
 2291    		if (!flying && travelling) {
 2292    			if (Dungeon.level.water[pos]) {
 2293 >> 				Sample.INSTANCE.play( Assets.Sounds.WATER, 1, Random.Float( 0.8f, 1.25f ) );
 2294    			} else if (Dungeon.level.map[pos] == Terrain.EMPTY_SP) {
 2295 >> 				Sample.INSTANCE.play( Assets.Sounds.STURDY, 1, Random.Float( 0.96f, 1.05f ) );
 2296    			} else if (Dungeon.level.map[pos] == Terrain.GRASS
 2297    					|| Dungeon.level.map[pos] == Terrain.EMBERS
 2298    					|| Dungeon.level.map[pos] == Terrain.FURROWED_GRASS){
 2299    				if (step == pos && wasHighGrass) {
 2300 >> 					Sample.INSTANCE.play(Assets.Sounds.TRAMPLE, 1, Random.Float( 0.96f, 1.05f ) );
 2301    				} else {
 2302 >> 					Sample.INSTANCE.play( Assets.Sounds.GRASS, 1, Random.Float( 0.96f, 1.05f ) );
 2303    				}
 2304    			} else {
 2305 >> 				Sample.INSTANCE.play( Assets.Sounds.STEP, 1, Random.Float( 0.96f, 1.05f ) );
 2306    			}
 2307    		}
--- 2356–2360. sor ---
 2356    			SkeletonKey.KeyReplacementTracker keyUseTrack = buff(SkeletonKey.KeyReplacementTracker.class);
 2357    
 2358 >> 			if (skele != null && skele.isCursed() && Random.Int(6) != 0){
 2359    				GLog.n(Messages.get(this, "key_distracted"));
 2360    				spendAndNext(2*Key.TIME_TO_UNLOCK);
--- 2406–2410. sor ---
 2406    			if (skele != null && skele.isCursed()
 2407    					&& (heap.type == Type.LOCKED_CHEST || heap.type == Type.CRYSTAL_CHEST)
 2408 >> 					&& Random.Int(6) != 0){
 2409    				GLog.n(Messages.get(this, "key_distracted"));
 2410    				spend(2*Key.TIME_TO_UNLOCK);
--- 2503–2539. sor ---
 2503    
 2504    						Trap trap = Dungeon.level.traps.get( curr );
 2505 >> 						float chance;
 2506    
 2507    						//searches aided by foresight always succeed, even if trap isn't searchable
 2508    						if (foresight){
 2509 >> 							chance = 1f;
 2510    
 2511    						//otherwise if the trap isn't searchable, searching always fails
 2512    						} else if (trap != null && !trap.canBeSearched){
 2513 >> 							chance = 0f;
 2514    
 2515    						//intentional searches always succeed against regular traps and doors
 2516    						} else if (intentional){
 2517 >> 							chance = 1f;
 2518    
 2519    						//unintentional searches always fail with a cursed talisman
 2520    						} else if (cursed) {
 2521 >> 							chance = 0f;
 2522    
 2523    						//unintentional trap detection scales from 40% at floor 0 to 30% at floor 25
 2524    						} else if (Dungeon.level.map[curr] == Terrain.SECRET_TRAP) {
 2525 >> 							chance = 0.4f - (Dungeon.depth / 250f);
 2526    
 2527    						//unintentional door detection scales from 20% at floor 0 to 0% at floor 20
 2528    						} else {
 2529 >> 							chance = 0.2f - (Dungeon.depth / 100f);
 2530    						}
 2531    
 2532    						//don't want to let the player search though hidden doors in tutorial
 2533    						if (SPDSettings.intro()){
 2534 >> 							chance = 0;
 2535    						}
 2536    
 2537 >> 						if (Random.Float() < chance) {
 2538    
 2539    							int oldValue = Dungeon.level.map[curr];
```

#### RNG-audit: `actors/hero/Talent.java` (8 találat)

```java
--- 718–722. sor ---
  718    				grassCells.add(cell+i);
  719    			}
  720 >> 			Random.shuffle(grassCells);
  721    			for (int grassCell : grassCells){
  722    				Char ch = Actor.findChar(grassCell);
--- 772–776. sor ---
  772    			} else {
  773    				// 10/15%
  774 >> 				if (Random.Int(20) < 1 + hero.pointsInTalent(RECALL_INSCRIPTION)){
  775    					Reflection.newInstance(cls).collect();
  776    					GLog.p(Messages.get(Talent.class, RECALL_INSCRIPTION.name() + ".refunded"));
--- 791–795. sor ---
  791    				}
  792    				// 10/15%
  793 >> 				if (Random.Int(20) < 1 + hero.pointsInTalent(RECALL_INSCRIPTION)){
  794    					Reflection.newInstance(cls).collect();
  795    					GLog.p(Messages.get(Talent.class, RECALL_INSCRIPTION.name() + ".refunded"));
--- 812–816. sor ---
  812    		if (Dungeon.hero.heroClass != HeroClass.CLERIC
  813    				&& Dungeon.hero.hasTalent(Talent.CLEANSE)
  814 >> 				&& Random.Int(10) < Dungeon.hero.pointsInTalent(Talent.CLEANSE)){
  815    			boolean removed = false;
  816    			for (Buff b : Dungeon.hero.buffs()) {
--- 873–877. sor ---
  873    		if (hero.hasTalent(Talent.LINGERING_MAGIC)
  874    				&& hero.buff(LingeringMagicTracker.class) != null){
  875 >> 			dmg += Random.IntRange(hero.pointsInTalent(Talent.LINGERING_MAGIC) , 2);
  876    			hero.buff(LingeringMagicTracker.class).detach();
  877    		}
--- 880–884. sor ---
  880    				&& enemy instanceof Mob && ((Mob) enemy).surprisedBy(hero)
  881    				&& enemy.buff(SuckerPunchTracker.class) == null){
  882 >> 			dmg += Random.IntRange(hero.pointsInTalent(Talent.SUCKER_PUNCH) , 2);
  883    			Buff.affect(enemy, SuckerPunchTracker.class);
  884    		}
--- 895–899. sor ---
  895    
  896    		if (hero.buff(Talent.SpiritBladesTracker.class) != null
  897 >> 				&& Random.Int(10) < 3*hero.pointsInTalent(Talent.SPIRIT_BLADES)){
  898    			SpiritBow bow = hero.belongings.getItem(SpiritBow.class);
  899    			if (bow != null) dmg = bow.proc( hero, enemy, dmg );
--- 905–909. sor ---
  905    					&& !(hero.belongings.attackingWeapon() instanceof MissileWeapon)){
  906    				hero.buff(PatientStrikeTracker.class).detach();
  907 >> 				dmg += Random.IntRange(hero.pointsInTalent(Talent.PATIENT_STRIKE), 2);
  908    			}
  909    		}
```

#### RNG-audit: `actors/hero/abilities/Ratmogrify.java` (1 találat)

```java
--- 104–108. sor ---
  104    
  105    				while (ratsToSpawn > 0 && spawnPoints.size() > 0) {
  106 >> 					int index = Random.index( spawnPoints );
  107    
  108    					Rat rat = new Rat();
```

#### RNG-audit: `actors/hero/abilities/cleric/PowerOfMany.java` (4 találat)

```java
--- 258–262. sor ---
  258    		public LightAlly(){
  259    			super();
  260 >> 			cls = HeroClass.values()[Random.Int(5)];
  261    		}
  262    
--- 306–315. sor ---
  306    		@Override
  307    		public int damageRoll() {
  308 >> 			return Random.NormalIntRange(5, 30); //+0 greatsword
  309    		}
  310    
  311    		@Override
  312    		public int drRoll() {
  313 >> 			return super.drRoll() + Random.NormalIntRange(1, 5); //+0 plate
  314    		}
  315    
--- 358–362. sor ---
  358    			super();
  359    
  360 >> 			setup(HeroClass.values()[Random.Int(5)]);
  361    		}
  362    
```

#### RNG-audit: `actors/hero/abilities/duelist/ElementalStrike.java` (14 találat)

```java
--- 317–321. sor ---
  317    		} else if (ench instanceof Blooming){
  318    			ArrayList<Integer> cells = new ArrayList<>(cone.cells);
  319 >> 			Random.shuffle(cells);
  320    			int grassToPlace = Math.round(8*powerMulti);
  321    
--- 423–427. sor ---
  423    			for (Char ch : affected){
  424    				if (ch.alignment == Char.Alignment.ENEMY
  425 >> 						&& Random.Float() < 0.125f*powerMulti
  426    						&& ch.buff(ElementalStrikeLuckyTracker.class) == null) {
  427    					Dungeon.level.drop(Lucky.genLoot(), ch.pos).sprite.drop();
--- 459–464. sor ---
  459    						&& ch.isAlive()) {
  460    					float hpMissing = 1f - (ch.HP / (float)ch.HT);
  461 >> 					float chance = 0.05f + 0.2f*hpMissing; //5-25%
  462 >> 					if (Random.Float() < chance*powerMulti){
  463    						Corruption.corruptionHeal(ch);
  464    						AllyBuff.affectAndLoot((Mob) ch, hero, Corruption.class);
--- 472–477. sor ---
  472    				if (ch != primaryTarget) {
  473    					float hpMissing = 1f - (ch.HP / (float)ch.HT);
  474 >> 					float chance = 0.06f + 0.24f*hpMissing; //6-30%
  475 >> 					if (Random.Float() < chance*powerMulti){
  476    						ch.damage( ch.HP, Grim.class );
  477    						ch.sprite.emitter().burst( ShadowParticle.UP, 5 );
--- 483–487. sor ---
  483    		} else if (ench instanceof Annoying){
  484    			for (Char ch : affected){
  485 >> 				if (Random.Float() < 0.2f*powerMulti){
  486    					//TODO totally should add a bit of dialogue here
  487    					Buff.affect(ch, Amok.class, 6f);
--- 492–496. sor ---
  492    		} else if (ench instanceof Displacing){
  493    			for (Char ch : affected){
  494 >> 				if (Random.Float() < 0.5f*powerMulti){
  495    					int oldpos = ch.pos;
  496    					if (ScrollOfTeleportation.teleportChar(ch)){
--- 509–513. sor ---
  509    		} else if (ench instanceof Dazzling){
  510    			for (Char ch : affected){
  511 >> 				if (Random.Float() < 0.5f*powerMulti){
  512    					Buff.affect(ch, Blindness.class, 6f);
  513    				}
--- 516–521. sor ---
  516    		//*** Explosive ***
  517    		} else if (ench instanceof Explosive){
  518 >> 			if (Random.Float() < 0.5f*powerMulti){
  519 >> 				Char exploding = Random.element(affected);
  520    				if (exploding != null) new Bomb.ConjuredBomb().explode(exploding.pos);
  521    			}
--- 530–534. sor ---
  530    		} else if (ench instanceof Wayward){
  531    			for (Char ch : affected){
  532 >> 				if (Random.Float() < 0.5f*powerMulti){
  533    					Buff.affect(ch, Hex.class, 6f);
  534    				}
--- 538–542. sor ---
  538    		} else if (ench instanceof Polarized){
  539    			for (Char ch : affected){
  540 >> 				if (Random.Float() < 0.5f*powerMulti){
  541    					ch.damage(Hero.heroDamageIntRange(24, 36), ElementalStrike.this);
  542    				}
--- 546–550. sor ---
  546    		} else if (ench instanceof Friendly){
  547    			for (Char ch : affected){
  548 >> 				if (Random.Float() < 0.5f*powerMulti){
  549    					Buff.affect(ch, Charm.class, 6f).object = hero.id();
  550    				}
```

#### RNG-audit: `actors/hero/abilities/huntress/SpiritHawk.java` (2 találat)

```java
--- 106–110. sor ---
  106    
  107    				ally = new HawkAlly();
  108 >> 				ally.pos = Random.element(spawnPoints);
  109    				GameScene.add(ally);
  110    
--- 183–187. sor ---
  183    		@Override
  184    		public int damageRoll() {
  185 >> 			return Random.NormalIntRange(5, 10);
  186    		}
  187    
```

#### RNG-audit: `actors/hero/abilities/mage/ElementalBlast.java` (1 találat)

```java
--- 257–261. sor ---
  257    								//TODO: spend 3 charges worth of regrowth energy from staff?
  258    								int t = Dungeon.level.map[cell];
  259 >> 								if (Random.Float() < 0.33f*effectMulti) {
  260    									if ((t == Terrain.EMPTY || t == Terrain.EMPTY_DECO || t == Terrain.EMBERS
  261    											|| t == Terrain.GRASS || t == Terrain.FURROWED_GRASS)
```

#### RNG-audit: `actors/hero/abilities/mage/WarpBeacon.java` (1 találat)

```java
--- 144–148. sor ---
  144    										}
  145    									}
  146 >> 									Random.shuffle(candidates);
  147    
  148    									if (!candidates.isEmpty()){
```

#### RNG-audit: `actors/hero/abilities/mage/WildMagic.java` (7 találat)

```java
--- 70–74. sor ---
   70    
   71    		ArrayList<Wand> wands = hero.belongings.getAllItems(Wand.class);
   72 >> 		Random.shuffle(wands);
   73    
   74    		float chargeUsePerShot = 0.5f * (float)Math.pow(0.67f, hero.pointsInTalent(Talent.CONSERVED_MAGIC));
--- 93–107. sor ---
   93    				}
   94    				if (totalCharge < 3*chargeUsePerShot
   95 >> 					|| Random.Int(4) >= Dungeon.hero.pointsInTalent(Talent.FIRE_EVERYTHING)){
   96    					thirds.remove(w);
   97    				}
   98    			}
   99    
  100 >> 			Random.shuffle(seconds);
  101    			while (!seconds.isEmpty() && wands.size() < maxWands){
  102    				wands.add(seconds.remove(0));
  103    			}
  104    
  105 >> 			Random.shuffle(thirds);
  106    			while (!thirds.isEmpty() && wands.size() < maxWands){
  107    				wands.add(thirds.remove(0));
--- 116–120. sor ---
  116    		hero.busy();
  117    
  118 >> 		Random.shuffle(wands);
  119    
  120    		Buff.affect(hero, WildMagicTracker.class, 0f);
--- 145–149. sor ---
  145    					public void call() {
  146    						cur.onZap(aim);
  147 >> 						boolean alsoCursedZap = Random.Float() < WondrousResin.extraCurseEffectChance();
  148    						if (Game.timeTotal - startTime < 0.33f) {
  149    							hero.sprite.parent.add(new Delayer(0.33f - (Game.timeTotal - startTime)) {
--- 245–249. sor ---
  245    			Item.updateQuickslot();
  246    			Invisibility.dispel();
  247 >> 			if (Random.Int(4) >= hero.pointsInTalent(Talent.CONSERVED_MAGIC)) {
  248    				hero.spendAndNext(Actor.TICK);
  249    			} else {
```

#### RNG-audit: `actors/hero/abilities/rogue/ShadowClone.java` (5 találat)

```java
--- 108–112. sor ---
  108    
  109    				ally = new ShadowAlly(hero.lvl);
  110 >> 				ally.pos = Random.element(spawnPoints);
  111    				GameScene.add(ally);
  112    
--- 205–209. sor ---
  205    		@Override
  206    		public int damageRoll() {
  207 >> 			int damage = Random.NormalIntRange(10, 20);
  208    			int heroDamage = Dungeon.hero.damageRoll();
  209    			heroDamage /= Dungeon.hero.attackDelay(); //normalize hero damage based on atk speed
--- 218–222. sor ---
  218    		public int attackProc( Char enemy, int damage ) {
  219    			damage = super.attackProc( enemy, damage );
  220 >> 			if (Random.Int(4) < Dungeon.hero.pointsInTalent(Talent.SHADOW_BLADE)
  221    					&& Dungeon.hero.belongings.weapon() != null){
  222    				return Dungeon.hero.belongings.weapon().proc( this, enemy, damage );
--- 239–243. sor ---
  239    		@Override
  240    		public int glyphLevel(Class<? extends Armor.Glyph> cls) {
  241 >> 			if (Dungeon.hero != null && Random.Int(4) < Dungeon.hero.pointsInTalent(Talent.CLONED_ARMOR)){
  242    				return Math.max(super.glyphLevel(cls), Dungeon.hero.glyphLevel(cls));
  243    			} else {
--- 249–253. sor ---
  249    		public int defenseProc(Char enemy, int damage) {
  250    			damage = super.defenseProc(enemy, damage);
  251 >> 			if (Random.Int(4) < Dungeon.hero.pointsInTalent(Talent.CLONED_ARMOR)
  252    					&& Dungeon.hero.belongings.armor() != null){
  253    				return Dungeon.hero.belongings.armor().proc( enemy, this, damage );
```

#### RNG-audit: `actors/hero/abilities/rogue/SmokeBomb.java` (1 találat)

```java
--- 182–186. sor ---
  182    			int dr = super.drRoll();
  183    
  184 >> 			dr += Random.NormalIntRange(Dungeon.hero.pointsInTalent(Talent.BODY_REPLACEMENT),
  185    					3*Dungeon.hero.pointsInTalent(Talent.BODY_REPLACEMENT));
  186    
```

#### RNG-audit: `actors/hero/abilities/warrior/HeroicLeap.java` (1 találat)

```java
--- 109–113. sor ---
  109    								int strength = 1+hero.pointsInTalent(Talent.IMPACT_WAVE);
  110    								WandOfBlastWave.throwChar(mob, trajectory, strength, true, true, HeroicLeap.this);
  111 >> 								if (Random.Int(4) < hero.pointsInTalent(Talent.IMPACT_WAVE)){
  112    									Buff.prolong(mob, Vulnerable.class, 5f);
  113    								}
```

#### RNG-audit: `actors/hero/abilities/warrior/Shockwave.java` (2 találat)

```java
--- 123–127. sor ---
  123    								}
  124    
  125 >> 								if (Random.Int(10) < 3*hero.pointsInTalent(Talent.STRIKING_WAVE)){
  126    									boolean wasEnemy = ch.alignment == Char.Alignment.ENEMY
  127    											|| (ch instanceof Mimic && ch.alignment == Char.Alignment.NEUTRAL);
--- 135–139. sor ---
  135    								}
  136    								if (ch.isAlive()){
  137 >> 									if (Random.Int(4) < hero.pointsInTalent(Talent.SHOCK_FORCE)){
  138    										Buff.affect(ch, Paralysis.class, 5f);
  139    									} else {
```

#### RNG-audit: `actors/hero/spells/GuidingLight.java` (1 találat)

```java
--- 85–89. sor ---
   85    				if (ch != null) {
   86    					ch.damage(Hero.heroDamageIntRange(2, 8), GuidingLight.this);
   87 >> 					Sample.INSTANCE.play(Assets.Sounds.HIT_MAGIC, 1, Random.Float(0.87f, 1.15f));
   88    					ch.sprite.burst(0xFFFFFF44, 3);
   89    					if (ch.isAlive()){
```

#### RNG-audit: `actors/hero/spells/HallowedGround.java` (2 találat)

```java
--- 176–180. sor ---
  176    
  177    			// on avg, hallowed ground produces 9/17/25 tiles of grass, 100/67/50% of total tiles
  178 >> 			int chance = 10 + 10*Dungeon.hero.pointsInTalent(Talent.HALLOWED_GROUND);
  179    
  180    			for (int i = area.left-1; i <= area.right; i++) {
--- 191–195. sor ---
  191    						int c = Dungeon.level.map[cell];
  192    						if (c == Terrain.GRASS && Dungeon.level.plants.get(c) == null) {
  193 >> 							if (Random.Int(chance) == 0) {
  194    								if (!Regeneration.regenOn()
  195    										|| (Dungeon.hero.buff(HallowedFurrowTracker.class) != null && Dungeon.hero.buff(HallowedFurrowTracker.class).count() > 100)){
```

#### RNG-audit: `actors/hero/spells/HolyLance.java` (2 találat)

```java
--- 122–127. sor ---
  122    									}
  123    									enemy.damage(Hero.heroDamageIntRange(min, max), HolyLance.this);
  124 >> 									Sample.INSTANCE.play( Assets.Sounds.HIT_MAGIC, 1, Random.Float(0.8f, 1f) );
  125 >> 									Sample.INSTANCE.play( Assets.Sounds.HIT_STAB, 1, Random.Float(0.8f, 1f) );
  126    
  127    									if (enemy.isActive()){
```

#### RNG-audit: `actors/hero/spells/MindForm.java` (1 találat)

```java
--- 142–146. sor ---
  142    						public void call() {
  143    							wand.onZap(shot);
  144 >> 							if (Random.Float() < WondrousResin.extraCurseEffectChance()){
  145    								WondrousResin.forcePositive = true;
  146    								CursedWand.cursedZap(wand,
```

#### RNG-audit: `actors/hero/spells/SpiritForm.java` (2 találat)

```java
--- 207–211. sor ---
  207    			}
  208    			if (!spawnPoints.isEmpty()) {
  209 >> 				Wraith w = Wraith.spawnAt(Random.element(spawnPoints), Wraith.class);
  210    
  211    				w.HP = w.HT = 20 + 8*artifactLevel();
--- 231–235. sor ---
  231    
  232    		} else if (effect instanceof SandalsOfNature){
  233 >> 			((SandalsOfNature) effect).curSeedEffect = Random.oneOf(
  234    					Blindweed.Seed.class, Fadeleaf.Seed.class, Firebloom.Seed.class,
  235    					Icecap.Seed.class, Sorrowmoss.Seed.class, Stormvine.Seed.class
```

#### RNG-audit: `actors/hero/spells/Stasis.java` (2 találat)

```java
--- 159–165. sor ---
  159    			}
  160    			if (spawnPoints.isEmpty()){
  161 >> 				spawnPoints.add(target.pos + PathFinder.NEIGHBOURS8[Random.Int(8)]);
  162    			}
  163 >> 			stasisAlly.pos = Random.element(spawnPoints);
  164    			GameScene.add(stasisAlly);
  165    
```

#### RNG-audit: `actors/mobs/Albino.java` (2 találat)

```java
--- 44–49. sor ---
   44    	public int attackProc( Char enemy, int damage ) {
   45    		damage = super.attackProc( enemy, damage );
   46 >> 		if (damage > 0 && Random.Int( 2 ) == 0) {
   47 >> 			Buff.affect( enemy, Bleeding.class ).set( Random.NormalFloat(2, 3) );
   48    		}
   49    
```

#### RNG-audit: `actors/mobs/ArmoredBrute.java` (1 találat)

```java
--- 63–67. sor ---
   63    	@Override
   64    	public Item createLoot() {
   65 >> 		if (Random.Int( 4 ) == 0) {
   66    			return new PlateArmor().random();
   67    		}
```

#### RNG-audit: `actors/mobs/ArmoredStatue.java` (1 találat)

```java
--- 72–76. sor ---
   72    	@Override
   73    	public int drRoll() {
   74 >> 		return super.drRoll() + Random.NormalIntRange( armor.DRMin(), armor.DRMax());
   75    	}
   76    
```

#### RNG-audit: `actors/mobs/Bandit.java` (1 találat)

```java
--- 48–52. sor ---
   48    
   49    			Buff.prolong( hero, Blindness.class, Blindness.DURATION/2f );
   50 >> 			Buff.affect( hero, Poison.class ).set(Random.IntRange(5, 6) );
   51    			Buff.prolong( hero, Cripple.class, Cripple.DURATION/2f );
   52    			Dungeon.observe();
```

#### RNG-audit: `actors/mobs/Bat.java` (2 találat)

```java
--- 51–55. sor ---
   51    	@Override
   52    	public int damageRoll() {
   53 >> 		return Random.NormalIntRange( 5, 18 );
   54    	}
   55    
--- 61–65. sor ---
   61    	@Override
   62    	public int drRoll() {
   63 >> 		return super.drRoll() + Random.NormalIntRange(0, 4);
   64    	}
   65    
```

#### RNG-audit: `actors/mobs/Bee.java` (1 találat)

```java
--- 117–121. sor ---
  117    	@Override
  118    	public int damageRoll() {
  119 >> 		return Random.NormalIntRange( HT / 10, HT / 4 );
  120    	}
  121    
```

#### RNG-audit: `actors/mobs/Brute.java` (3 találat)

```java
--- 58–63. sor ---
   58    	public int damageRoll() {
   59    		return buff(BruteRage.class) != null ?
   60 >> 				Random.NormalIntRange( 15, 40 ) :
   61 >> 				Random.NormalIntRange( 5, 25 );
   62    	}
   63    
--- 69–73. sor ---
   69    	@Override
   70    	public int drRoll() {
   71 >> 		return super.drRoll() + Random.NormalIntRange(0, 8);
   72    	}
   73    
```

#### RNG-audit: `actors/mobs/CausticSlime.java` (2 találat)

```java
--- 41–45. sor ---
   41    	@Override
   42    	public int attackProc( Char enemy, int damage ) {
   43 >> 		if (Random.Int( 2 ) == 0) {
   44    			Buff.affect( enemy, Ooze.class ).set( Ooze.DURATION );
   45    			enemy.sprite.burst( 0x000000, 5 );
--- 57–61. sor ---
   57    		int ofs;
   58    		do {
   59 >> 			ofs = PathFinder.NEIGHBOURS8[Random.Int(8)];
   60    		} while (Dungeon.level.solid[pos + ofs] && !Dungeon.level.passable[pos + ofs]);
   61    		Dungeon.level.drop( new GooBlob(), pos + ofs ).sprite.drop( pos );
```

#### RNG-audit: `actors/mobs/Crab.java` (2 találat)

```java
--- 45–49. sor ---
   45    	@Override
   46    	public int damageRoll() {
   47 >> 		return Random.NormalIntRange( 1, 7 );
   48    	}
   49    
--- 55–59. sor ---
   55    	@Override
   56    	public int drRoll() {
   57 >> 		return super.drRoll() + Random.NormalIntRange(0, 4);
   58    	}
   59    }
```

#### RNG-audit: `actors/mobs/CrystalGuardian.java` (3 találat)

```java
--- 91–95. sor ---
   91    	@Override
   92    	public int damageRoll() {
   93 >> 		return Random.NormalIntRange( 10, 16 );
   94    	}
   95    
--- 113–117. sor ---
  113    	@Override
  114    	public int drRoll() {
  115 >> 		return super.drRoll() + Random.NormalIntRange(0, 10);
  116    	}
  117    
--- 183–187. sor ---
  183    	public CrystalGuardian(){
  184    		super();
  185 >> 		switch (Random.Int(3)){
  186    			case 0: default:
  187    				spriteClass = CrystalGuardianSprite.Blue.class;
```

#### RNG-audit: `actors/mobs/CrystalMimic.java` (1 találat)

```java
--- 138–142. sor ---
  138    
  139    			if (!candidates.isEmpty()){
  140 >> 				ScrollOfTeleportation.appear(enemy, Random.element(candidates));
  141    			}
  142    
```

#### RNG-audit: `actors/mobs/CrystalSpire.java` (4 találat)

```java
--- 125–129. sor ---
  125    
  126    				if (ch != null && !(ch instanceof CrystalWisp || ch instanceof CrystalSpire)){
  127 >> 					int dmg = Random.NormalIntRange(6, 15);
  128    
  129    					//guardians are hit harder by the attack
--- 185–189. sor ---
  185    			if (abilityCooldown <= 0){
  186    
  187 >> 				if (Random.Int(2) == 0) {
  188    					diamondAOEAttack();
  189    				} else {
--- 333–337. sor ---
  333    
  334    					if (isAlive()) {
  335 >> 						Sample.INSTANCE.play(Assets.Sounds.SHATTER, 1f, Random.Float(1.15f, 1.25f));
  336    						((CrystalSpireSprite) sprite).updateIdle();
  337    					} else {
--- 454–458. sor ---
  454    	public CrystalSpire(){
  455    		super();
  456 >> 		switch (Random.Int(3)){
  457    			case 0: default:
  458    				spriteClass = CrystalSpireSprite.Blue.class;
```

#### RNG-audit: `actors/mobs/CrystalWisp.java` (4 találat)

```java
--- 53–57. sor ---
   53    	public CrystalWisp(){
   54    		super();
   55 >> 		switch (Random.Int(3)){
   56    			case 0: default:
   57    				spriteClass = CrystalWispSprite.Blue.class;
--- 76–80. sor ---
   76    	@Override
   77    	public int damageRoll() {
   78 >> 		return Random.NormalIntRange( 5, 10 );
   79    	}
   80    
--- 86–90. sor ---
   86    	@Override
   87    	public int drRoll() {
   88 >> 		return super.drRoll() + Random.NormalIntRange(0, 5);
   89    	}
   90    
--- 130–134. sor ---
  130    		if (hit( this, enemy, true )) {
  131    
  132 >> 			int dmg = Random.NormalIntRange( 5, 10 );
  133    			enemy.damage( dmg, new LightBeam() );
  134    
```

#### RNG-audit: `actors/mobs/DM100.java` (3 találat)

```java
--- 60–64. sor ---
   60    	@Override
   61    	public int damageRoll() {
   62 >> 		return Random.NormalIntRange( 2, 8 );
   63    	}
   64    
--- 70–74. sor ---
   70    	@Override
   71    	public int drRoll() {
   72 >> 		return super.drRoll() + Random.NormalIntRange(0, 4);
   73    	}
   74    
--- 96–100. sor ---
   96    			Invisibility.dispel(this);
   97    			if (hit( this, enemy, true )) {
   98 >> 				int dmg = Random.NormalIntRange(3, 10);
   99    				dmg = Math.round(dmg * AscensionChallenge.statModifier(this));
  100    				enemy.damage( dmg, new LightningBolt() );
```

#### RNG-audit: `actors/mobs/DM200.java` (6 találat)

```java
--- 47–51. sor ---
   47    		maxLvl = 17;
   48    
   49 >> 		loot = Random.oneOf(Generator.Category.WEAPON, Generator.Category.ARMOR);
   50    		lootChance = 0.2f; //initially, see lootChance()
   51    
--- 58–62. sor ---
   58    	@Override
   59    	public int damageRoll() {
   60 >> 		return Random.NormalIntRange( 10, 25 );
   61    	}
   62    
--- 68–72. sor ---
   68    	@Override
   69    	public int drRoll() {
   70 >> 		return super.drRoll() + Random.NormalIntRange(0, 8);
   71    	}
   72    
--- 74–78. sor ---
   74    	public float lootChance(){
   75    		//each drop makes future drops 1/3 as likely
   76 >> 		// so loot chance looks like: 1/5, 1/15, 1/45, 1/135, etc.
   77    		return super.lootChance() * (float)Math.pow(1/3f, Dungeon.LimitedDrops.DM200_EQUIP.count);
   78    	}
--- 80–84. sor ---
   80    	public Item createLoot() {
   81    		Dungeon.LimitedDrops.DM200_EQUIP.count++;
   82 >> 		//uses probability tables for dwarf city
   83    		if (loot == Generator.Category.WEAPON){
   84    			return Generator.randomWeapon(4, true);
--- 155–159. sor ---
  155    				int oldPos = pos;
  156    
  157 >> 				if (distance(enemy) >= 1 && Random.Int(100/distance(enemy)) == 0 && canVent(target)){
  158    					if (sprite != null && (sprite.visible || enemy.sprite.visible)) {
  159    						sprite.zap( enemy.pos );
```

#### RNG-audit: `actors/mobs/DM201.java` (2 találat)

```java
--- 47–51. sor ---
   47    	@Override
   48    	public int damageRoll() {
   49 >> 		return Random.NormalIntRange( 15, 25 );
   50    	}
   51    
--- 104–108. sor ---
  104    		int ofs;
  105    		do {
  106 >> 			ofs = PathFinder.NEIGHBOURS8[Random.Int(8)];
  107    		} while (Dungeon.level.solid[pos + ofs] && !Dungeon.level.passable[pos + ofs]);
  108    		Dungeon.level.drop( new MetalShard(), pos + ofs ).sprite.drop( pos );
```

#### RNG-audit: `actors/mobs/DM300.java` (16 találat)

```java
--- 93–97. sor ---
   93    	@Override
   94    	public int damageRoll() {
   95 >> 		return Random.NormalIntRange( 15, 25 );
   96    	}
   97    
--- 103–107. sor ---
  103    	@Override
  104    	public int drRoll() {
  105 >> 		return super.drRoll() + Random.NormalIntRange(0, 10);
  106    	}
  107    
--- 114–118. sor ---
  114    
  115    	private int turnsSinceLastAbility = -1;
  116 >> 	private int abilityCooldown = Random.NormalIntRange(MIN_COOLDOWN, MAX_COOLDOWN);
  117    
  118    	private int lastAbility = 0;
--- 241–251. sor ---
  241    						if (lastAbility == NONE) {
  242    							//50/50 either ability
  243 >> 							lastAbility = Random.Int(2) == 0 ? GAS : ROCKS;
  244    						} else if (lastAbility == GAS) {
  245    							//more likely to use rocks
  246 >> 							lastAbility = Random.Int(4) == 0 ? GAS : ROCKS;
  247    						} else {
  248    							//more likely to use gas
  249 >> 							lastAbility = Random.Int(4) != 0 ? GAS : ROCKS;
  250    						}
  251    
--- 260–264. sor ---
  260    
  261    						turnsSinceLastAbility = 0;
  262 >> 						abilityCooldown = Random.NormalIntRange(MIN_COOLDOWN, MAX_COOLDOWN);
  263    
  264    						if (lastAbility == GAS) {
--- 439–446. sor ---
  439    		int safeCell;
  440    		do {
  441 >> 			safeCell = rockCenter + PathFinder.NEIGHBOURS8[Random.Int(8)];
  442    		} while (safeCell == pos
  443 >> 				|| (Dungeon.level.solid[safeCell] && Random.Int(2) == 0)
  444 >> 				|| (Blob.volumeAt(safeCell, CavesBossLevel.PylonEnergy.class) > 0 && Random.Int(2) == 0));
  445    
  446    		ArrayList<Integer> rockCells = new ArrayList<>();
--- 456–460. sor ---
  456    				}
  457    				//add rock cell to pos, if it is not solid, and isn't the safecell
  458 >> 				if (!Dungeon.level.solid[pos] && pos != safeCell && Random.Int(Dungeon.level.distance(rockCenter, pos)) == 0) {
  459    					rockCells.add(pos);
  460    				}
--- 577–586. sor ---
  577    		Dungeon.level.unseal();
  578    
  579 >> 		//60% chance of 2 shards, 30% chance of 3, 10% chance for 4. Average of 2.5
  580 >> 		int shards = Random.chances(new float[]{0, 0, 6, 3, 1});
  581    		for (int i = 0; i < shards; i++){
  582    			int ofs;
  583    			do {
  584 >> 				ofs = PathFinder.NEIGHBOURS8[Random.Int(8)];
  585    			} while (!Dungeon.level.passable[pos + ofs]);
  586    			Dungeon.level.drop( new MetalShard(), pos + ofs ).sprite.drop( pos );
--- 690–696. sor ---
  690    			if (!(ch instanceof DM300 || ch instanceof Pylon)){
  691    				if (Dungeon.isChallenged(Challenges.STRONGER_BOSSES)) {
  692 >> 					ch.damage(Random.NormalIntRange(10, 20), this);
  693    				} else {
  694 >> 					ch.damage(Random.NormalIntRange(6, 12), this);
  695    				}
  696    				if (ch.isAlive()) {
```

#### RNG-audit: `actors/mobs/DemonSpawner.java` (2 találat)

```java
--- 63–67. sor ---
   63    	@Override
   64    	public int drRoll() {
   65 >> 		return super.drRoll() + Random.NormalIntRange(0, 12);
   66    	}
   67    
--- 110–114. sor ---
  110    				RipperDemon spawn = new RipperDemon();
  111    
  112 >> 				spawn.pos = Random.element( candidates );
  113    				spawn.state = spawn.HUNTING;
  114    
```

#### RNG-audit: `actors/mobs/DwarfKing.java` (15 találat)

```java
--- 93–97. sor ---
   93    	@Override
   94    	public int damageRoll() {
   95 >> 		return Random.NormalIntRange( 15, 25 );
   96    	}
   97    
--- 103–107. sor ---
  103    	@Override
  104    	public int drRoll() {
  105 >> 		return super.drRoll() + Random.NormalIntRange(0, 10);
  106    	}
  107    
--- 161–165. sor ---
  161    			if (summonCooldown <= 0 && summonSubject(Dungeon.isChallenged(Challenges.STRONGER_BOSSES) ? 2 : 3)){
  162    				summonsMade++;
  163 >> 				summonCooldown += Random.NormalIntRange(MIN_COOLDOWN, MAX_COOLDOWN);
  164    			} else if (summonCooldown > 0){
  165    				summonCooldown--;
--- 175–194. sor ---
  175    				if (lastAbility == NONE) {
  176    					//50/50 either ability
  177 >> 					lastAbility = Random.Int(2) == 0 ? LINK : TELE;
  178    				} else if (lastAbility == LINK) {
  179    					//more likely to use tele
  180 >> 					lastAbility = Random.Int(8) == 0 ? LINK : TELE;
  181    				} else {
  182    					//more likely to use link
  183 >> 					lastAbility = Random.Int(8) != 0 ? LINK : TELE;
  184    				}
  185    
  186    				if (lastAbility == LINK && lifeLinkSubject()){
  187 >> 					abilityCooldown += Random.NormalIntRange(MIN_COOLDOWN, MAX_COOLDOWN);
  188    					spend(TICK);
  189    					return true;
  190    				} else if (teleportSubject()) {
  191    					lastAbility = TELE;
  192 >> 					abilityCooldown += Random.NormalIntRange(MIN_COOLDOWN, MAX_COOLDOWN);
  193    					spend(TICK);
  194    					return true;
--- 271–275. sor ---
  271    					}
  272    					if (summonsMade == 7) {
  273 >> 						summonSubject(3, Random.Int(2) == 0 ? DKMonk.class : DKWarlock.class);
  274    					} else {
  275    						summonSubject(3, DKGhoul.class);
--- 309–313. sor ---
  309    					return summonSubject(delay, DKGolem.class);
  310    				} else {
  311 >> 					return summonSubject(delay, Random.Int(2) == 0 ? DKMonk.class : DKWarlock.class);
  312    				}
  313    			} else {
--- 318–322. sor ---
  318    			//every 4th summon is always a monk or warlock, otherwise ghoul
  319    			if (summonsMade % 4 == 3) {
  320 >> 				return summonSubject(delay, Random.Int(2) == 0 ? DKMonk.class : DKWarlock.class);
  321    			} else {
  322    				return summonSubject(delay, DKGhoul.class);
--- 363–367. sor ---
  363    			Buff.append(furthest, LifeLink.class, 100f).object = id();
  364    			Buff.append(this, LifeLink.class, 100f).object = furthest.id();
  365 >> 			yell(Messages.get(this, "lifelink_" + Random.IntRange(1, 2)));
  366    			sprite.parent.add(new Beam.HealthRay(sprite.destinationCenter(), furthest.sprite.destinationCenter()));
  367    			Sample.INSTANCE.play( Assets.Sounds.RAY );
--- 424–428. sor ---
  424    
  425    			if (bestPos != enemy.pos) ScrollOfTeleportation.appear(furthest, bestPos);
  426 >> 			yell(Messages.get(this, "teleport_" + Random.IntRange(1, 2)));
  427    			return true;
  428    		}
--- 685–689. sor ---
  685    					}
  686    					if (!candidates.isEmpty()){
  687 >> 						pos = Random.element(candidates);
  688    					}
  689    				}
--- 706–710. sor ---
  706    				} else {
  707    					Char ch = Actor.findChar(pos);
  708 >> 					ch.damage(Random.NormalIntRange(20, 40), this);
  709    					if (((DwarfKing)target).phase == 2){
  710    						if (Dungeon.isChallenged(Challenges.STRONGER_BOSSES)){
```

#### RNG-audit: `actors/mobs/Elemental.java` (14 találat)

```java
--- 82–89. sor ---
   82    	public int damageRoll() {
   83    		if (!summonedALly) {
   84 >> 			return Random.NormalIntRange(20, 25);
   85    		} else {
   86    			int regionScale = Math.max(2, (1 + Dungeon.scalingDepth()/5));
   87 >> 			return Random.NormalIntRange(5*regionScale, 5 + 5*regionScale);
   88    		}
   89    	}
--- 109–116. sor ---
  109    	@Override
  110    	public int drRoll() {
  111 >> 		return super.drRoll() + Random.NormalIntRange(0, 5);
  112    	}
  113    
  114 >> 	protected int rangedCooldown = Random.NormalIntRange( 3, 5 );
  115    
  116    	@Override
--- 179–183. sor ---
  179    		}
  180    
  181 >> 		rangedCooldown = Random.NormalIntRange( 3, 5 );
  182    	}
  183    
--- 190–194. sor ---
  190    	public boolean add( Buff buff ) {
  191    		if (harmfulBuffs.contains( buff.getClass() )) {
  192 >> 			damage( Random.NormalIntRange( HT/2, HT * 3/5 ), buff );
  193    			return false;
  194    		} else {
--- 240–244. sor ---
  240    		@Override
  241    		protected void meleeProc( Char enemy, int damage ) {
  242 >> 			if (Random.Int( 2 ) == 0 && !Dungeon.level.water[enemy.pos]) {
  243    				Buff.affect( enemy, Burning.class ).reignite( enemy );
  244    				if (enemy.sprite.visible) Splash.at( enemy.sprite.center(), sprite.blood(), 5);
--- 319–323. sor ---
  319    
  320    				if (!candidates.isEmpty()){
  321 >> 					targetingPos = Random.element(candidates);
  322    
  323    					for (int i : PathFinder.NEIGHBOURS9){
--- 379–383. sor ---
  379    
  380    			targetingPos = -1;
  381 >> 			rangedCooldown = Random.NormalIntRange( 3, 5 );
  382    		}
  383    
--- 394–398. sor ---
  394    		public int damageRoll() {
  395    			if (!summonedALly) {
  396 >> 				return Random.NormalIntRange(10, 12);
  397    			} else {
  398    				return super.damageRoll();
--- 490–494. sor ---
  490    		@Override
  491    		protected void meleeProc( Char enemy, int damage ) {
  492 >> 			if (Random.Int( 3 ) == 0 || Dungeon.level.water[enemy.pos]) {
  493    				Freezing.freeze( enemy.pos );
  494    				if (enemy.sprite.visible) Splash.at( enemy.sprite.center(), sprite.blood(), 5);
--- 578–582. sor ---
  578    			rangedProc( enemy );
  579    
  580 >> 			rangedCooldown = Random.NormalIntRange( 3, 5 );
  581    		}
  582    
--- 600–608. sor ---
  600    	public static Class<? extends Elemental> random(){
  601    		float altChance = 1/50f * RatSkull.exoticChanceMultiplier();
  602 >> 		if (Random.Float() < altChance){
  603    			return ChaosElemental.class;
  604    		}
  605    
  606 >> 		float roll = Random.Float();
  607    		if (roll < 0.4f){
  608    			return FireElemental.class;
```

#### RNG-audit: `actors/mobs/Eye.java` (7 találat)

```java
--- 71–75. sor ---
   71    	@Override
   72    	public int damageRoll() {
   73 >> 		return Random.NormalIntRange(20, 30);
   74    	}
   75    
--- 81–85. sor ---
   81    	@Override
   82    	public int drRoll() {
   83 >> 		return super.drRoll() + Random.NormalIntRange(0, 10);
   84    	}
   85    
--- 171–175. sor ---
  171    
  172    		beamCharged = false;
  173 >> 		beamCooldown = Random.IntRange(4, 6);
  174    
  175    		boolean terrainAffected = false;
--- 192–196. sor ---
  192    
  193    			if (hit( this, ch, true )) {
  194 >> 				int dmg = Random.NormalIntRange( 30, 50 );
  195    				dmg = Math.round(dmg * AscensionChallenge.statModifier(this));
  196    
--- 209–213. sor ---
  209    				if (Dungeon.level.heroFOV[pos]) {
  210    					ch.sprite.flash();
  211 >> 					CellEmitter.center( pos ).burst( PurpleParticle.BURST, Random.IntRange( 1, 2 ) );
  212    				}
  213    
--- 234–243. sor ---
  234    	public Item createLoot() {
  235    		Item loot;
  236 >> 		switch(Random.Int(4)){
  237    			case 0: case 1: default:
  238    				loot = new Dewdrop();
  239    				int ofs;
  240    				do {
  241 >> 					ofs = PathFinder.NEIGHBOURS8[Random.Int(8)];
  242    				} while (Dungeon.level.solid[pos + ofs] && !Dungeon.level.passable[pos + ofs]);
  243    				if (Dungeon.level.heaps.get(pos+ofs) == null) {
```

#### RNG-audit: `actors/mobs/FetidRat.java` (2 találat)

```java
--- 59–63. sor ---
   59    	@Override
   60    	public int drRoll() {
   61 >> 		return super.drRoll() + Random.NormalIntRange(0, 2);
   62    	}
   63    
--- 65–69. sor ---
   65    	public int attackProc( Char enemy, int damage ) {
   66    		damage = super.attackProc( enemy, damage );
   67 >> 		if (Random.Int(3) == 0) {
   68    			Buff.affect(enemy, Ooze.class).set( Ooze.DURATION );
   69    			//score loss is on-hit instead of on-attack because it's tied to ooze
```

#### RNG-audit: `actors/mobs/FungalSentry.java` (1 találat)

```java
--- 69–73. sor ---
   69    	@Override
   70    	public int damageRoll() {
   71 >> 		return Random.NormalIntRange(5, 10);
   72    	}
   73    
```

#### RNG-audit: `actors/mobs/Ghoul.java` (4 találat)

```java
--- 64–68. sor ---
   64    	@Override
   65    	public int damageRoll() {
   66 >> 		return Random.NormalIntRange( 16, 22 );
   67    	}
   68    
--- 74–78. sor ---
   74    	@Override
   75    	public int drRoll() {
   76 >> 		return super.drRoll() + Random.NormalIntRange(0, 4);
   77    	}
   78    
--- 126–130. sor ---
  126    				}
  127    
  128 >> 				child.pos = Random.element( candidates );
  129    
  130    				GameScene.add( child );
--- 278–282. sor ---
  278    					}
  279    					if (candidates.size() > 0) {
  280 >> 						int newPos = Random.element( candidates );
  281    						Actor.add( new Pushing( ghoul, ghoul.pos, newPos ) );
  282    						ghoul.pos = newPos;
```

#### RNG-audit: `actors/mobs/Gnoll.java` (2 találat)

```java
--- 44–48. sor ---
   44    	@Override
   45    	public int damageRoll() {
   46 >> 		return Random.NormalIntRange( 1, 6 );
   47    	}
   48    
--- 54–58. sor ---
   54    	@Override
   55    	public int drRoll() {
   56 >> 		return super.drRoll() + Random.NormalIntRange(0, 2);
   57    	}
   58    }
```

#### RNG-audit: `actors/mobs/GnollExile.java` (4 találat)

```java
--- 58–62. sor ---
   58    	@Override
   59    	public int damageRoll() {
   60 >> 		return Random.NormalIntRange( 1, 10 );
   61    	}
   62    
--- 68–72. sor ---
   68    	@Override
   69    	public int drRoll() {
   70 >> 		return super.drRoll() + Random.NormalIntRange(0, 1);
   71    	}
   72    
--- 105–114. sor ---
  105    		items.add(Generator.randomUsingDefaults());
  106    		items.add(Generator.randomUsingDefaults());
  107 >> 		if (Random.Int(2) == 0) items.add(Generator.randomUsingDefaults());
  108    
  109    		for (Item item : items){
  110    			int ofs;
  111    			do {
  112 >> 				ofs = PathFinder.NEIGHBOURS9[Random.Int(9)];
  113    			} while (Dungeon.level.solid[pos + ofs] && !Dungeon.level.passable[pos + ofs]);
  114    			Dungeon.level.drop( item, pos + ofs ).sprite.drop( pos );
```

#### RNG-audit: `actors/mobs/GnollGeomancer.java` (18 találat)

```java
--- 87–91. sor ---
   87    	}
   88    
   89 >> 	private int abilityCooldown = Random.NormalIntRange(3, 5);
   90    	private boolean lastAbilityWasRockfall;
   91    
--- 149–153. sor ---
  149    	@Override
  150    	public int damageRoll() {
  151 >> 		return Random.NormalIntRange( 3, 6 );
  152    	}
  153    
--- 159–163. sor ---
  159    	@Override
  160    	public int drRoll() {
  161 >> 		return super.drRoll() + Random.NormalIntRange(0, 6);
  162    	}
  163    
--- 255–259. sor ---
  255    					}
  256    
  257 >> 					Sample.INSTANCE.play(Assets.Sounds.MINE, 1f, Random.Float(0.85f, 1.15f));
  258    					Invisibility.dispel(Dungeon.hero);
  259    					Dungeon.hero.spendAndNext(p.delayFactor(GnollGeomancer.this));
--- 382–386. sor ---
  382    			}
  383    			if (!candidates.isEmpty()) {
  384 >> 				dashPos = Random.element(candidates);
  385    			}
  386    		}
--- 406–410. sor ---
  406    				Dungeon.level.map[i] = Terrain.EMPTY_DECO;
  407    			} else if (Dungeon.level.solid[i]){
  408 >> 				if (Random.Int(3) == 0){
  409    					Dungeon.level.map[i] = Terrain.MINE_BOULDER;
  410    				} else {
--- 469–473. sor ---
  469    
  470    					if (!candidates.isEmpty()){
  471 >> 						int newSapperPos = Random.element(candidates);
  472    						ScrollOfTeleportation.appear(closest, newSapperPos);
  473    						closest.spawnPos = newSapperPos;
--- 475–479. sor ---
  475    
  476    						if (guard instanceof GnollGuard && !candidates.isEmpty()){
  477 >> 							ScrollOfTeleportation.appear((GnollGuard)guard, Random.element(candidates));
  478    						}
  479    
--- 596–600. sor ---
  596    
  597    					Ballistica aim = GnollGeomancer.prepRockThrowAttack(enemy, GnollGeomancer.this);
  598 >> 					if (aim != null && (targetNextToBarricade || lastAbilityWasRockfall || Random.Int(2) == 0)) {
  599    
  600    						lastAbilityWasRockfall = false;
--- 617–621. sor ---
  617    
  618    						Dungeon.hero.interrupt();
  619 >> 						abilityCooldown = Random.NormalIntRange(3, 5);
  620    						spend(GameMath.gate(TICK, (int)Math.ceil(enemy.cooldown()), 3*TICK));
  621    						return true;
--- 624–628. sor ---
  624    						Dungeon.hero.interrupt();
  625    						spend(GameMath.gate(TICK, (int)Math.ceil(enemy.cooldown()), 3*TICK));
  626 >> 						abilityCooldown = Random.NormalIntRange(3, 5);
  627    						return true;
  628    					}
--- 712–716. sor ---
  712    
  713    						if (ch != null && !(ch instanceof GnollGeomancer)){
  714 >> 							ch.damage(Random.NormalIntRange(6, 12), new GnollGeomancer.Boulder());
  715    
  716    							if (ch == Dungeon.hero){
--- 758–765. sor ---
  758    		int safeCell;
  759    		do {
  760 >> 			safeCell = rockCenter + PathFinder.NEIGHBOURS8[Random.Int(8)];
  761    		} while (safeCell == source.pos
  762 >> 				|| (Dungeon.level.solid[safeCell] && Random.Int(5) != 0)
  763 >> 				|| (Dungeon.level.traps.containsKey(safeCell) && Random.Int(5) != 0));
  764    
  765    		ArrayList<Integer> rockCells = new ArrayList<>();
--- 792–796. sor ---
  792    						&& !(Actor.findChar(pos) instanceof GnollGeomancer)
  793    						&& !(source instanceof GnollGeomancer && Actor.findChar(pos) instanceof GnollSapper)
  794 >> 						&& Random.Int(1+Dungeon.level.distance(rockCenter, pos)/2) == 0) {
  795    					rockCells.add(pos);
  796    				}
--- 819–823. sor ---
  819    		@Override
  820    		public void affectChar(Char ch) {
  821 >> 			ch.damage(Random.NormalIntRange(6, 12), this);
  822    			if (ch == Dungeon.hero){
  823    				Statistics.questScores[2] -= 100;
--- 835–839. sor ---
  835    			if (Dungeon.level.map[cell] != Terrain.EMPTY_SP
  836    					&& !Dungeon.level.adjacent(cell, Dungeon.level.entrance())
  837 >> 					&& Random.Int(3) == 0) {
  838    				Level.set(cell, Terrain.MINE_BOULDER);
  839    				GameScene.updateMap(cell);
```

#### RNG-audit: `actors/mobs/GnollGuard.java` (3 találat)

```java
--- 83–89. sor ---
   83    	public int damageRoll() {
   84    		if (enemy != null && !Dungeon.level.adjacent(pos, enemy.pos)){
   85 >> 			return Random.NormalIntRange( 16, 22 );
   86    		} else {
   87 >> 			return Random.NormalIntRange( 6, 12 );
   88    		}
   89    	}
--- 105–109. sor ---
  105    	@Override
  106    	public int drRoll() {
  107 >> 		return super.drRoll() + Random.NormalIntRange(0, 6);
  108    	}
  109    
```

#### RNG-audit: `actors/mobs/GnollSapper.java` (6 találat)

```java
--- 58–62. sor ---
   58    	private int partnerID = -1;
   59    
   60 >> 	private int abilityCooldown = Random.NormalIntRange(4, 6);
   61    	private boolean lastAbilityWasRockfall = false;
   62    
--- 97–101. sor ---
   97    	@Override
   98    	public int damageRoll() {
   99 >> 		return Random.NormalIntRange( 1, 6 );
  100    	}
  101    
--- 113–117. sor ---
  113    	@Override
  114    	public int drRoll() {
  115 >> 		return super.drRoll() + Random.NormalIntRange(0, 6);
  116    	}
  117    
--- 191–195. sor ---
  191    					// unless nothing to throw, then always rockfall
  192    					Ballistica aim = GnollGeomancer.prepRockThrowAttack(enemy, GnollSapper.this);
  193 >> 					if (aim != null && (targetNextToBarricade || lastAbilityWasRockfall || Random.Int(2) == 0)) {
  194    
  195    						lastAbilityWasRockfall = false;
--- 203–207. sor ---
  203    
  204    						Dungeon.hero.interrupt();
  205 >> 						abilityCooldown = Random.NormalIntRange(4, 6);
  206    						spend(GameMath.gate(TICK, (int)Math.ceil(enemy.cooldown()), 3*TICK));
  207    						return true;
--- 210–214. sor ---
  210    						Dungeon.hero.interrupt();
  211    						spend(GameMath.gate(TICK, (int)Math.ceil(enemy.cooldown()), 3*TICK));
  212 >> 						abilityCooldown = Random.NormalIntRange(4, 6);
  213    						return true;
  214    					}
```

#### RNG-audit: `actors/mobs/GnollTrickster.java` (1 találat)

```java
--- 85–89. sor ---
   85    		//The gnoll's attacks get more severe the more the player lets it hit them
   86    		combo++;
   87 >> 		int effect = Random.Int(4)+combo;
   88    
   89    		if (effect > 2) {
```

#### RNG-audit: `actors/mobs/GoldenMimic.java` (2 találat)

```java
--- 90–94. sor ---
   90    	protected void generatePrize( boolean useDecks ) {
   91    		super.generatePrize( useDecks );
   92 >> 		//all existing prize items are guaranteed uncursed, and have a 50% chance to be +1 if they were +0
   93    		for (Item i : items){
   94    			if (i instanceof EquipableItem || i instanceof Wand){
--- 101–105. sor ---
  101    					((Armor) i).inscribe(null);
  102    				}
  103 >> 				if (!(i instanceof Artifact) && i.level() == 0 && Random.Int(2) == 0){
  104    					i.upgrade();
  105    				}
```

#### RNG-audit: `actors/mobs/Golem.java` (6 találat)

```java
--- 49–53. sor ---
   49    		maxLvl = 22;
   50    
   51 >> 		loot = Random.oneOf(Generator.Category.WEAPON, Generator.Category.ARMOR);
   52    		lootChance = 0.2f; //initially, see lootChance()
   53    
--- 61–65. sor ---
   61    	@Override
   62    	public int damageRoll() {
   63 >> 		return Random.NormalIntRange( 25, 30 );
   64    	}
   65    
--- 71–75. sor ---
   71    	@Override
   72    	public int drRoll() {
   73 >> 		return super.drRoll() + Random.NormalIntRange(0, 12);
   74    	}
   75    
--- 77–81. sor ---
   77    	public float lootChance() {
   78    		//each drop makes future drops 1/3 as likely
   79 >> 		// so loot chance looks like: 1/5, 1/15, 1/45, 1/135, etc.
   80    		return super.lootChance() * (float)Math.pow(1/3f, Dungeon.LimitedDrops.GOLEM_EQUIP.count);
   81    	}
--- 89–93. sor ---
   89    	public Item createLoot() {
   90    		Dungeon.LimitedDrops.GOLEM_EQUIP.count++;
   91 >> 		//uses probability tables for demon halls
   92    		if (loot == Generator.Category.WEAPON){
   93    			return Generator.randomWeapon(5, true);
--- 223–227. sor ---
  223    				int oldPos = pos;
  224    
  225 >> 				if (distance(enemy) >= 1 && Random.Int(100/distance(enemy)) == 0
  226    						&& !Char.hasProp(enemy, Property.IMMOVABLE) && canTele(target)){
  227    					if (sprite != null && (sprite.visible || enemy.sprite.visible)) {
```

#### RNG-audit: `actors/mobs/Goo.java` (8 találat)

```java
--- 75–81. sor ---
   75    				Statistics.bossScores[0] -= 100;
   76    			}
   77 >> 			return Random.NormalIntRange( min*3, max*3 );
   78    		} else {
   79 >> 			return Random.NormalIntRange( min, max );
   80    		}
   81    	}
--- 96–100. sor ---
   96    	@Override
   97    	public int drRoll() {
   98 >> 		return super.drRoll() + Random.NormalIntRange(0, 2);
   99    	}
  100    
--- 155–159. sor ---
  155    	public int attackProc( Char enemy, int damage ) {
  156    		damage = super.attackProc( enemy, damage );
  157 >> 		if (Random.Int( 3 ) == 0) {
  158    			Buff.affect( enemy, Ooze.class ).set( Ooze.DURATION );
  159    			enemy.sprite.burst( 0x000000, 5 );
--- 185–189. sor ---
  185    
  186    			return true;
  187 >> 		} else if (pumpedUp >= 2 || Random.Int( (HP*2 <= HT) ? 2 : 5 ) > 0) {
  188    
  189    			boolean visible = Dungeon.level.heroFOV[pos];
--- 290–299. sor ---
  290    		Dungeon.level.drop( new WornKey( Dungeon.depth ), pos ).sprite.drop();
  291    
  292 >> 		//60% chance of 2 blobs, 30% chance of 3, 10% chance for 4. Average of 2.5
  293 >> 		int blobs = Random.chances(new float[]{0, 0, 6, 3, 1});
  294    		for (int i = 0; i < blobs; i++){
  295    			int ofs;
  296    			do {
  297 >> 				ofs = PathFinder.NEIGHBOURS8[Random.Int(8)];
  298    			} while (!Dungeon.level.passable[pos + ofs]);
  299    			Dungeon.level.drop( new GooBlob(), pos + ofs ).sprite.drop( pos );
```

#### RNG-audit: `actors/mobs/GreatCrab.java` (2 találat)

```java
--- 85–89. sor ---
   85    			GLog.n( Messages.get(this, "noticed") );
   86    			sprite.showStatus( CharSprite.NEUTRAL, Messages.get(this, "def_verb") );
   87 >> 			Sample.INSTANCE.play( Assets.Sounds.HIT_PARRY, 1, Random.Float(0.96f, 1.05f));
   88    			Statistics.questScores[0] -= 50;
   89    		} else {
--- 101–105. sor ---
  101    				&& enemy.invisible == 0){
  102    			if (sprite != null && sprite.visible) {
  103 >> 				Sample.INSTANCE.play(Assets.Sounds.HIT_PARRY, 1, Random.Float(0.96f, 1.05f));
  104    				GLog.n( Messages.get(this, "noticed") );
  105    			}
```

#### RNG-audit: `actors/mobs/Guard.java` (3 találat)

```java
--- 65–69. sor ---
   65    	@Override
   66    	public int damageRoll() {
   67 >> 		return Random.NormalIntRange(4, 12);
   68    	}
   69    
--- 142–146. sor ---
  142    	@Override
  143    	public int drRoll() {
  144 >> 		return super.drRoll() + Random.NormalIntRange(0, 7);
  145    	}
  146    
--- 148–152. sor ---
  148    	public float lootChance() {
  149    		//each drop makes future drops 1/3 as likely
  150 >> 		// so loot chance looks like: 1/5, 1/15, 1/45, 1/135, etc.
  151    		return super.lootChance() * (float)Math.pow(1/3f, Dungeon.LimitedDrops.GUARD_ARM.count);
  152    	}
```

#### RNG-audit: `actors/mobs/Mimic.java` (4 találat)

```java
--- 230–236. sor ---
  230    	public int damageRoll() {
  231    		if (alignment == Alignment.NEUTRAL){
  232 >> 			return Random.NormalIntRange( 2 + 2*level, 2 + 2*level);
  233    		} else {
  234 >> 			return Random.NormalIntRange( 1 + level, 2 + 2*level);
  235    		}
  236    	}
--- 238–242. sor ---
  238    	@Override
  239    	public int drRoll() {
  240 >> 		return super.drRoll() + Random.NormalIntRange(0, 1 + level/2);
  241    	}
  242    
--- 333–337. sor ---
  333    		Item reward = null;
  334    		do {
  335 >> 			switch (Random.Int(5)) {
  336    				case 0:
  337    					reward = new Gold().random();
```

#### RNG-audit: `actors/mobs/Mob.java` (14 találat)

```java
--- 877–882. sor ---
  877    
  878    		if (cause == Chasm.class){
  879 >> 			//50% chance to round up, 50% to round down
  880 >> 			if (EXP % 2 == 1) EXP += Random.Int(2);
  881    			EXP /= 2;
  882    		}
--- 892–896. sor ---
  892    			if (cause == Dungeon.hero || cause instanceof Weapon || cause instanceof Weapon.Enchantment){
  893    				if (Dungeon.hero.hasTalent(Talent.LETHAL_MOMENTUM)
  894 >> 						&& Random.Float() < 0.34f + 0.33f* Dungeon.hero.pointsInTalent(Talent.LETHAL_MOMENTUM)){
  895    					Buff.affect(Dungeon.hero, Talent.LethalMomentumTracker.class, 0f);
  896    				}
--- 915–919. sor ---
  915    		if (!(this instanceof Wraith)
  916    				&& soulMarked
  917 >> 				&& Random.Float() < (0.4f*Dungeon.hero.pointsInTalent(Talent.NECROMANCERS_MINIONS)/3f)){
  918    			Wraith w = Wraith.spawnAt(pos, Wraith.class);
  919    			if (w != null) {
--- 953–957. sor ---
  953    		MasterThievesArmband.StolenTracker stolen = buff(MasterThievesArmband.StolenTracker.class);
  954    		if (stolen == null || !stolen.itemWasStolen()) {
  955 >> 			if (Random.Float() < lootChance()) {
  956    				Item loot = createLoot();
  957    				if (loot != null) {
--- 981–985. sor ---
  981    		//soul eater talent
  982    		if (buff(SoulMark.class) != null &&
  983 >> 				Random.Int(10) < Dungeon.hero.pointsInTalent(Talent.SOUL_EATER)){
  984    			Talent.onFoodEaten(Dungeon.hero, 0, null);
  985    		}
--- 1000–1008. sor ---
 1000    
 1001    			if (ExoticPotion.regToExo.containsKey(loot)){
 1002 >> 				if (Random.Float() < ExoticCrystals.consumableExoticChance()){
 1003    					return Generator.random(ExoticPotion.regToExo.get(loot));
 1004    				}
 1005    			} else if (ExoticScroll.regToExo.containsKey(loot)){
 1006 >> 				if (Random.Float() < ExoticCrystals.consumableExoticChance()){
 1007    					return Generator.random(ExoticScroll.regToExo.get(loot));
 1008    				}
--- 1116–1120. sor ---
 1116    				}
 1117    
 1118 >> 				if (closestHostile != null && Random.Float() < detectionChance(closestHostile)) {
 1119    					awaken(enemyInFOV);
 1120    					if (state == SLEEPING){
--- 1132–1136. sor ---
 1132    		}
 1133    
 1134 >> 		//chance is 1 in (distance + stealth)
 1135    		protected float detectionChance( Char enemy ){
 1136    			return 1 / (distance( enemy ) + enemy.stealth());
--- 1168–1172. sor ---
 1168    		@Override
 1169    		public boolean act( boolean enemyInFOV, boolean justAlerted ) {
 1170 >> 			if (enemyInFOV && (justAlerted || Random.Float() < detectionChance(enemy))) {
 1171    
 1172    				return noticeEnemy();
--- 1179–1183. sor ---
 1179    		}
 1180    
 1181 >> 		//chance is 1 in (distance/2 + stealth)
 1182    		protected float detectionChance( Char enemy ){
 1183    			return 1 / (distance( enemy ) / 2f + enemy.stealth());
--- 1341–1345. sor ---
 1341    		}
 1342    
 1343 >> 		//same detection chance as wandering
 1344    
 1345    	}
--- 1353–1357. sor ---
 1353    			enemySeen = enemyInFOV;
 1354    			//triggers escape logic when 0-dist rolls a 6 or greater.
 1355 >> 			if (enemy == null || !enemyInFOV && 1 + Random.Int(Dungeon.level.distance(pos, target)) >= 6){
 1356    				escaped();
 1357    				if (state != FLEEING){
```

#### RNG-audit: `actors/mobs/MobSpawner.java` (7 találat)

```java
--- 64–68. sor ---
   64    		addRareMobs(depth, mobs);
   65    		swapMobAlts(mobs);
   66 >> 		Random.shuffle(mobs);
   67    		return mobs;
   68    	}
--- 212–216. sor ---
  212    	}
  213    
  214 >> 	//has a chance to add a rarely spawned mobs to the rotation
  215    	public static void addRareMobs( int depth, ArrayList<Class<?extends Mob>> rotation ){
  216    
--- 221–240. sor ---
  221    				return;
  222    			case 4:
  223 >> 				if (Random.Float() < 0.025f) rotation.add(Thief.class);
  224    				return;
  225    
  226    			// Prison
  227    			case 9:
  228 >> 				if (Random.Float() < 0.025f) rotation.add(Bat.class);
  229    				return;
  230    
  231    			// Caves
  232    			case 14:
  233 >> 				if (Random.Float() < 0.025f) rotation.add(Ghoul.class);
  234    				return;
  235    
  236    			// City
  237    			case 19:
  238 >> 				if (Random.Float() < 0.025f) rotation.add(Succubus.class);
  239    				return;
  240    		}
--- 245–249. sor ---
  245    		float altChance = 1 / 50f * RatSkull.exoticChanceMultiplier();
  246    		for (int i = 0; i < rotation.size(); i++) {
  247 >> 			if (Random.Float() < altChance) {
  248    				Class<? extends Mob> cl = rotation.get(i);
  249    				Class<? extends Mob> alt = RARE_ALTS.get(cl);
```

#### RNG-audit: `actors/mobs/Monk.java` (4 találat)

```java
--- 54–58. sor ---
   54    	@Override
   55    	public int damageRoll() {
   56 >> 		return Random.NormalIntRange( 12, 25 );
   57    	}
   58    
--- 69–73. sor ---
   69    	@Override
   70    	public int drRoll() {
   71 >> 		return super.drRoll() + Random.NormalIntRange(0, 2);
   72    	}
   73    
--- 120–126. sor ---
  120    			f.detach();
  121    			if (sprite != null && sprite.visible) {
  122 >> 				Sample.INSTANCE.play(Assets.Sounds.HIT_PARRY, 1, Random.Float(0.96f, 1.05f));
  123    			}
  124 >> 			focusCooldown = Random.NormalFloat( 6, 7 );
  125    			return Messages.get(this, "parried");
  126    		}
```

#### RNG-audit: `actors/mobs/Necromancer.java` (2 találat)

```java
--- 96–100. sor ---
   96    	@Override
   97    	public int drRoll() {
   98 >> 		return super.drRoll() + Random.NormalIntRange(0, 5);
   99    	}
  100    
--- 229–233. sor ---
  229    				Char blocker = Actor.findChar(summoningPos);
  230    				if (blocker != null && blocker.alignment != alignment){
  231 >> 					blocker.damage( Random.NormalIntRange(2, 10), new SummoningBlockDamage() );
  232    					if (blocker == Dungeon.hero && !blocker.isAlive()){
  233    						Badges.validateDeathFromEnemyMagic();
```

#### RNG-audit: `actors/mobs/PhantomPiranha.java` (3 találat)

```java
--- 68–72. sor ---
   68    					}
   69    					if (!candidates.isEmpty()) {
   70 >> 						ScrollOfTeleportation.appear(this, Random.element(candidates));
   71    						aggro(dmgSource);
   72    					} else {
--- 112–119. sor ---
  112    		if (!outFOVCandidates.isEmpty()){
  113    			if (Dungeon.level.heroFOV[pos]) GLog.i(Messages.get(this, "teleport_away"));
  114 >> 			ScrollOfTeleportation.appear(this, Random.element(outFOVCandidates));
  115    			return true;
  116    		} else if (!inFOVCandidates.isEmpty()){
  117 >> 			ScrollOfTeleportation.appear(this, Random.element(inFOVCandidates));
  118    			return true;
  119    		}
```

#### RNG-audit: `actors/mobs/Piranha.java` (3 találat)

```java
--- 83–87. sor ---
   83    	@Override
   84    	public int damageRoll() {
   85 >> 		return Random.NormalIntRange( Dungeon.depth, 4 + Dungeon.depth * 2 );
   86    	}
   87    
--- 93–97. sor ---
   93    	@Override
   94    	public int drRoll() {
   95 >> 		return super.drRoll() + Random.NormalIntRange(0, Dungeon.depth);
   96    	}
   97    
--- 206–210. sor ---
  206    	public static Piranha random(){
  207    		float altChance = 1/50f * RatSkull.exoticChanceMultiplier();
  208 >> 		if (Random.Float() < altChance){
  209    			return new PhantomPiranha();
  210    		} else {
```

#### RNG-audit: `actors/mobs/Pylon.java` (2 találat)

```java
--- 67–71. sor ---
   67    	}
   68    
   69 >> 	private int targetNeighbor = Random.Int(8);
   70    
   71    	@Override
--- 136–140. sor ---
  136    		if (ch != null && !(ch instanceof DM300)){
  137    			ch.sprite.flash();
  138 >> 			ch.damage(Random.NormalIntRange(10, 20), new Electricity());
  139    
  140    			if (ch == Dungeon.hero) {
```

#### RNG-audit: `actors/mobs/Rat.java` (2 találat)

```java
--- 54–58. sor ---
   54    	@Override
   55    	public int damageRoll() {
   56 >> 		return Random.NormalIntRange( 1, 4 );
   57    	}
   58    
--- 64–68. sor ---
   64    	@Override
   65    	public int drRoll() {
   66 >> 		return super.drRoll() + Random.NormalIntRange(0, 1);
   67    	}
   68    
```

#### RNG-audit: `actors/mobs/RipperDemon.java` (3 találat)

```java
--- 70–74. sor ---
   70    	@Override
   71    	public int damageRoll() {
   72 >> 		return Random.NormalIntRange( 15, 25 );
   73    	}
   74    
--- 85–89. sor ---
   85    	@Override
   86    	public int drRoll() {
   87 >> 		return super.drRoll() + Random.NormalIntRange(0, 4);
   88    	}
   89    
--- 142–146. sor ---
  142    			if (leapPos != -1){
  143    
  144 >> 				leapCooldown = Random.NormalIntRange(2, 4);
  145    
  146    				if (rooted){
```

#### RNG-audit: `actors/mobs/RotHeart.java` (1 találat)

```java
--- 131–135. sor ---
  131    	@Override
  132    	public int drRoll() {
  133 >> 		return super.drRoll() + Random.NormalIntRange(0, 5);
  134    	}
  135    
```

#### RNG-audit: `actors/mobs/RotLasher.java` (2 találat)

```java
--- 106–110. sor ---
  106    	@Override
  107    	public int damageRoll() {
  108 >> 		return Random.NormalIntRange(10, 20);
  109    	}
  110    
--- 116–120. sor ---
  116    	@Override
  117    	public int drRoll() {
  118 >> 		return super.drRoll() + Random.NormalIntRange(0, 8);
  119    	}
  120    
```

#### RNG-audit: `actors/mobs/Scorpio.java` (4 találat)

```java
--- 57–61. sor ---
   57    	@Override
   58    	public int damageRoll() {
   59 >> 		return Random.NormalIntRange( 30, 40 );
   60    	}
   61    
--- 67–71. sor ---
   67    	@Override
   68    	public int drRoll() {
   69 >> 		return super.drRoll() + Random.NormalIntRange(0, 16);
   70    	}
   71    
--- 79–83. sor ---
   79    	public int attackProc( Char enemy, int damage ) {
   80    		damage = super.attackProc( enemy, damage );
   81 >> 		if (Random.Int( 2 ) == 0) {
   82    			Buff.prolong( enemy, Cripple.class, Cripple.DURATION );
   83    		}
--- 109–113. sor ---
  109    		Class<?extends Potion> loot;
  110    		do{
  111 >> 			loot = (Class<? extends Potion>) Random.oneOf(Generator.Category.POTION.classes);
  112    		} while (loot == PotionOfHealing.class || loot == PotionOfStrength.class);
  113    
```

#### RNG-audit: `actors/mobs/Senior.java` (1 találat)

```java
--- 45–49. sor ---
   45    	@Override
   46    	public int damageRoll() {
   47 >> 		return Random.NormalIntRange( 16, 25 );
   48    	}
   49    
```

#### RNG-audit: `actors/mobs/Shaman.java` (6 találat)

```java
--- 57–61. sor ---
   57    	@Override
   58    	public int damageRoll() {
   59 >> 		return Random.NormalIntRange( 5, 10 );
   60    	}
   61    
--- 67–71. sor ---
   67    	@Override
   68    	public int drRoll() {
   69 >> 		return super.drRoll() + Random.NormalIntRange(0, 6);
   70    	}
   71    
--- 79–83. sor ---
   79    	public float lootChance() {
   80    		//each drop makes future drops 1/3 as likely
   81 >> 		// so loot chance looks like: 1/33, 1/100, 1/300, 1/900, etc.
   82    		return super.lootChance() * (float)Math.pow(1/3f, Dungeon.LimitedDrops.SHAMAN_WAND.count);
   83    	}
--- 118–127. sor ---
  118    		if (hit( this, enemy, true )) {
  119    
  120 >> 			if (Random.Int( 2 ) == 0) {
  121    				debuff( enemy );
  122    				if (enemy == Dungeon.hero) Sample.INSTANCE.play( Assets.Sounds.DEBUFF );
  123    			}
  124    
  125 >> 			int dmg = Random.NormalIntRange( 6, 15 );
  126    			dmg = Math.round(dmg * AscensionChallenge.statModifier(this));
  127    			enemy.damage( dmg, new EarthenBolt() );
--- 183–187. sor ---
  183    
  184    	public static Class<? extends Shaman> random(){
  185 >> 		float roll = Random.Float();
  186    		if (roll < 0.4f){
  187    			return RedShaman.class;
```

#### RNG-audit: `actors/mobs/Skeleton.java` (7 találat)

```java
--- 65–69. sor ---
   65    	@Override
   66    	public int damageRoll() {
   67 >> 		return Random.NormalIntRange( 2, 10 );
   68    	}
   69    
--- 79–83. sor ---
   79    			Char ch = findChar( pos + PathFinder.NEIGHBOURS8[i] );
   80    			if (ch != null && ch.isAlive()) {
   81 >> 				int damage = Math.round(Random.NormalIntRange(6, 12));
   82    				damage = Math.round( damage * AscensionChallenge.statModifier(this));
   83    
--- 103–108. sor ---
  103    					if (shield != null && shield.object == id()) {
  104    						int min = 1 + Dungeon.hero.pointsInTalent(Talent.SHIELD_OF_LIGHT);
  105 >> 						damage -= Random.NormalIntRange(min, 2 * min);
  106 >> 						damage -= Random.NormalIntRange(min, 2 * min); //apply twice
  107    						damage = Math.max(damage, 0);
  108    					} else if (ch == Dungeon.hero
--- 111–115. sor ---
  111    							&& TargetHealthIndicator.instance.target() == this) {
  112    						//33/50%
  113 >> 						if (Random.Int(6) < 1 + Dungeon.hero.pointsInTalent(Talent.SHIELD_OF_LIGHT)) {
  114    							damage -= 2; //doubled
  115    						}
--- 144–148. sor ---
  144    	public float lootChance() {
  145    		//each drop makes future drops 1/3 as likely
  146 >> 		// so loot chance looks like: 1/6, 1/18, 1/54, 1/162, etc.
  147    		return super.lootChance() * (float)Math.pow(1/3f, Dungeon.LimitedDrops.SKELE_WEP.count);
  148    	}
--- 161–165. sor ---
  161    	@Override
  162    	public int drRoll() {
  163 >> 		return super.drRoll() + Random.NormalIntRange(0, 5);
  164    	}
  165    
```

#### RNG-audit: `actors/mobs/Slime.java` (2 találat)

```java
--- 47–51. sor ---
   47    	@Override
   48    	public int damageRoll() {
   49 >> 		return Random.NormalIntRange( 2, 5 );
   50    	}
   51    
--- 70–74. sor ---
   70    	public float lootChance(){
   71    		//each drop makes future drops 1/4 as likely
   72 >> 		// so loot chance looks like: 1/5, 1/20, 1/80, 1/320, etc.
   73    		return super.lootChance() * (float)Math.pow(1/4f, Dungeon.LimitedDrops.SLIME_WEP.count);
   74    	}
```

#### RNG-audit: `actors/mobs/Snake.java` (1 találat)

```java
--- 48–52. sor ---
   48    	@Override
   49    	public int damageRoll() {
   50 >> 		return Random.NormalIntRange( 1, 4 );
   51    	}
   52    
```

#### RNG-audit: `actors/mobs/SpectralNecromancer.java` (2 találat)

```java
--- 65–69. sor ---
   65    		int ofs;
   66    		do {
   67 >> 			ofs = PathFinder.NEIGHBOURS8[Random.Int(8)];
   68    		} while (Dungeon.level.solid[pos + ofs] && !Dungeon.level.passable[pos + ofs]);
   69    		Dungeon.level.drop( new ScrollOfRemoveCurse(), pos + ofs ).sprite.drop( pos );
--- 132–136. sor ---
  132    				Char blocker = Actor.findChar(summoningPos);
  133    				if (blocker.alignment != alignment){
  134 >> 					blocker.damage( Random.NormalIntRange(2, 10), new SummoningBlockDamage() );
  135    					if (blocker == Dungeon.hero && !blocker.isAlive()){
  136    						Badges.validateDeathFromEnemyMagic();
```

#### RNG-audit: `actors/mobs/Spinner.java` (4 találat)

```java
--- 59–63. sor ---
   59    	@Override
   60    	public int damageRoll() {
   61 >> 		return Random.NormalIntRange(10, 20);
   62    	}
   63    
--- 69–73. sor ---
   69    	@Override
   70    	public int drRoll() {
   71 >> 		return super.drRoll() + Random.NormalIntRange(0, 6);
   72    	}
   73    
--- 120–125. sor ---
  120    	public int attackProc(Char enemy, int damage) {
  121    		damage = super.attackProc( enemy, damage );
  122 >> 		if (Random.Int(2) == 0) {
  123 >> 			int duration = Random.IntRange(7, 8);
  124    			//we only use half the ascension modifier here as total poison dmg doesn't scale linearly
  125    			duration = Math.round(duration * (AscensionChallenge.statModifier(this)/2f + 0.5f));
```

#### RNG-audit: `actors/mobs/Statue.java` (2 találat)

```java
--- 111–115. sor ---
  111    	@Override
  112    	public int drRoll() {
  113 >> 		return super.drRoll() + Random.NormalIntRange(0, Dungeon.depth + weapon.defenseFactor(this));
  114    	}
  115    
--- 204–208. sor ---
  204    		float altChance = 1/10f * RatSkull.exoticChanceMultiplier();
  205    		if (altChance > 0.1f) altChance = (altChance+0.1f)/2f; //rat skull is 1/2 as effective here
  206 >> 		if (Random.Float() < altChance){
  207    			statue = new ArmoredStatue();
  208    		} else {
```

#### RNG-audit: `actors/mobs/Succubus.java` (7 találat)

```java
--- 71–75. sor ---
   71    	@Override
   72    	public int damageRoll() {
   73 >> 		return Random.NormalIntRange( 25, 30 );
   74    	}
   75    
--- 95–99. sor ---
   95    				Sample.INSTANCE.play( Assets.Sounds.CHARMS );
   96    			}
   97 >> 		} else if (Random.Int( 3 ) == 0) {
   98    			Charm c = Buff.affect( enemy, Charm.class, Charm.DURATION/2f );
   99    			c.object = id();
--- 147–153. sor ---
  147    			}
  148    			if (candidates.size() > 0)
  149 >> 				cell = Random.element(candidates);
  150    			else {
  151 >> 				blinkCooldown = Random.IntRange(4, 6);
  152    				return false;
  153    			}
--- 156–160. sor ---
  156    		ScrollOfTeleportation.appear( this, cell );
  157    
  158 >> 		blinkCooldown = Random.IntRange(4, 6);
  159    		return true;
  160    	}
--- 167–171. sor ---
  167    	@Override
  168    	public int drRoll() {
  169 >> 		return super.drRoll() + Random.NormalIntRange(0, 10);
  170    	}
  171    
--- 174–178. sor ---
  174    		Class<?extends Scroll> loot;
  175    		do{
  176 >> 			loot = (Class<? extends Scroll>) Random.oneOf(Generator.Category.SCROLL.classes);
  177    		} while (loot == ScrollOfIdentify.class || loot == ScrollOfUpgrade.class);
  178    
```

#### RNG-audit: `actors/mobs/Swarm.java` (2 találat)

```java
--- 82–86. sor ---
   82    	@Override
   83    	public int damageRoll() {
   84 >> 		return Random.NormalIntRange( 1, 4 );
   85    	}
   86    
--- 104–108. sor ---
  104    
  105    				Swarm clone = split();
  106 >> 				clone.pos = Random.element( candidates );
  107    				clone.state = clone.HUNTING;
  108    				GameScene.add( clone, SPLIT_DELAY ); //we add before assigning HP due to ascension
```

#### RNG-audit: `actors/mobs/Tengu.java` (11 találat)

```java
--- 101–105. sor ---
  101    	@Override
  102    	public int damageRoll() {
  103 >> 		return Random.NormalIntRange( 6, 12 );
  104    	}
  105    
--- 115–119. sor ---
  115    	@Override
  116    	public int drRoll() {
  117 >> 		return super.drRoll() + Random.NormalIntRange(0, 5);
  118    	}
  119    
--- 240–244. sor ---
  240    	private void jump() {
  241    
  242 >> 		//in case tengu hasn't had a chance to act yet
  243    		if (fieldOfView == null || fieldOfView.length != Dungeon.level.length()){
  244    			fieldOfView = new boolean[Dungeon.level.length()];
--- 284–288. sor ---
  284    				int tries = 100;
  285    				do {
  286 >> 					newPos = Random.Int(level.length());
  287    					tries--;
  288    				} while (  tries > 0 &&
--- 469–473. sor ---
  469    			} else {
  470    				//standard delay before ability use, 1-4 turns
  471 >> 				if (abilityCooldown == -1) abilityCooldown = Random.IntRange(1, 4);
  472    			}
  473    
--- 501–513. sor ---
  501    				abilityToUse = SHOCKER_ABILITY;
  502    			} else if (Dungeon.isChallenged(Challenges.STRONGER_BOSSES)) {
  503 >> 				abilityToUse = Random.Int(2)*2; //0 or 2, can't roll fire ability with challenge
  504    			} else {
  505 >> 				abilityToUse = Random.Int(3);
  506    			}
  507    
  508    			//all abilities always target the hero, even if something else is taking Tengu's normal attacks
  509    
  510 >> 			//If we roll the same ability as last time, 9/10 chance to reroll
  511 >> 			if (abilityToUse != lastAbility || Random.Int(10) == 0){
  512    				switch (abilityToUse){
  513    					case BOMB_ABILITY : default:
--- 633–637. sor ---
  633    						Char ch = Actor.findChar(cell);
  634    						if (ch != null && !(ch instanceof Tengu)) {
  635 >> 							int dmg = Random.NormalIntRange(5 + Dungeon.scalingDepth(), 10 + Dungeon.scalingDepth() * 2);
  636    							dmg -= ch.drRoll();
  637    
--- 982–986. sor ---
  982    
  983    			if (shockingOrdinals == null){
  984 >> 				shockingOrdinals = Random.Int(2) == 1;
  985    
  986    				spreadblob();
```

#### RNG-audit: `actors/mobs/Thief.java` (4 találat)

```java
--- 50–54. sor ---
   50    		maxLvl = 11;
   51    
   52 >> 		loot = Random.oneOf(Generator.Category.RING, Generator.Category.ARTIFACT);
   53    		lootChance = 0.03f; //initially, see lootChance()
   54    
--- 81–85. sor ---
   81    	@Override
   82    	public int damageRoll() {
   83 >> 		return Random.NormalIntRange( 1, 10 );
   84    	}
   85    
--- 92–96. sor ---
   92    	public float lootChance() {
   93    		//each drop makes future drops 1/3 as likely
   94 >> 		// so loot chance looks like: 1/33, 1/100, 1/300, 1/900, etc.
   95    		return super.lootChance() * (float)Math.pow(1/3f, Dungeon.LimitedDrops.THEIF_MISC.count);
   96    	}
--- 120–124. sor ---
  120    	@Override
  121    	public int drRoll() {
  122 >> 		return super.drRoll() + Random.NormalIntRange(0, 3);
  123    	}
  124    
```

#### RNG-audit: `actors/mobs/TormentedSpirit.java` (4 találat)

```java
--- 45–49. sor ---
   45    	@Override
   46    	public int damageRoll() {
   47 >> 		return Random.NormalIntRange( 1 + Math.round(1.5f*level)/2, 2 + Math.round(1.5f*level) );
   48    	}
   49    
--- 58–64. sor ---
   58    		yell(Messages.get(this, "thank_you"));
   59    
   60 >> 		//50/50 between weapon or armor, always uncursed & enchanted, 50% chance to be +1 if level 0
   61    		Item prize;
   62 >> 		if (Random.Int(2) == 0){
   63    			prize = Generator.randomWeapon(true);
   64    			((Weapon)prize).enchant();
--- 70–74. sor ---
   70    		prize.cursedKnown = true;
   71    
   72 >> 		if (prize.level() == 0 && Random.Int(2) == 0){
   73    			prize.upgrade();
   74    		}
```

#### RNG-audit: `actors/mobs/VaultMob.java` (14 találat)

```java
--- 85–89. sor ---
   85    	}
   86    
   87 >> 	//detection chance is lower on the first turn of investigating
   88    	private int investigatingTurns;
   89    
--- 102–112. sor ---
  102    		@Override
  103    		//TODO balance this
  104 >> 		//chance is 1 in (distance/2 + stealth) as base, but reduced if enemy was only just seen
  105    		protected float detectionChance( Char enemy ){
  106 >> 			float chance = 1 / (distance( enemy ) / 2f + enemy.stealth());
  107 >> 			if (investigatingTurns == 1 && chance <= 1){
  108 >> 				chance -= 0.33f;
  109    			}
  110 >> 			return chance;
  111    		}
  112    	}
--- 137–147. sor ---
  137    			} else if (Math.abs(enemyDir - movementDir) < 90f){
  138    				return 1 / (distance( enemy ) + enemy.stealth());
  139 >> 			//otherwise uses very low chance detection (1/8 at 2 tiles, 0% at 3+)
  140    			} else {
  141 >> 				float chance = 1 / (float)Math.pow((distance( enemy ) + enemy.stealth()), 3);
  142 >> 				if (chance < 0.1f){
  143    					return 0;
  144    				} else {
  145 >> 					return chance;
  146    				}
  147    			}
--- 210–222. sor ---
  210    		}
  211    
  212 >> 		//chance is 1 in (distance + stealth)^2
  213    		//set to 0 if below 10% (usually happens at 4+ distance)
  214    		@Override
  215    		protected float detectionChance( Char enemy ){
  216 >> 			float chance = 1 / (float)Math.pow((distance( enemy ) + enemy.stealth()), 2);
  217 >> 			if (chance < 0.1f){
  218    				return 0;
  219    			} else {
  220 >> 				return chance;
  221    			}
  222    		}
```

#### RNG-audit: `actors/mobs/VaultRat.java` (1 találat)

```java
--- 50–54. sor ---
   50    	@Override
   51    	public int drRoll() {
   52 >> 		return super.drRoll() + Random.NormalIntRange(0, 1);
   53    	}
   54    
```

#### RNG-audit: `actors/mobs/Warlock.java` (6 találat)

```java
--- 64–68. sor ---
   64    	@Override
   65    	public int damageRoll() {
   66 >> 		return Random.NormalIntRange( 12, 18 );
   67    	}
   68    
--- 74–78. sor ---
   74    	@Override
   75    	public int drRoll() {
   76 >> 		return super.drRoll() + Random.NormalIntRange(0, 8);
   77    	}
   78    
--- 112–121. sor ---
  112    		if (hit( this, enemy, true )) {
  113    			//TODO would be nice for this to work on ghost/statues too
  114 >> 			if (enemy == Dungeon.hero && Random.Int( 2 ) == 0) {
  115    				Buff.prolong( enemy, Degrade.class, Degrade.DURATION );
  116    				Sample.INSTANCE.play( Assets.Sounds.DEGRADE );
  117    			}
  118    
  119 >> 			int dmg = Random.NormalIntRange( 12, 18 );
  120    			dmg = Math.round(dmg * AscensionChallenge.statModifier(this));
  121    
--- 152–157. sor ---
  152    	public Item createLoot(){
  153    
  154 >> 		// 1/6 chance for healing, scaling to 0 over 8 drops
  155 >> 		if (Random.Int(3) == 0 && Random.Int(8) > Dungeon.LimitedDrops.WARLOCK_HP.count ){
  156    			Dungeon.LimitedDrops.WARLOCK_HP.count++;
  157    			return new PotionOfHealing();
```

#### RNG-audit: `actors/mobs/Wraith.java` (4 találat)

```java
--- 75–79. sor ---
   75    	@Override
   76    	public int damageRoll() {
   77 >> 		return Random.NormalIntRange( 1 + level/2, 2 + level );
   78    	}
   79    
--- 131–135. sor ---
  131    
  132    			if (allowAdjacent && !candidates.isEmpty()){
  133 >> 				pos = Random.element(candidates);
  134    			} else {
  135    				pos = -1;
--- 141–148. sor ---
  141    
  142    			Wraith w;
  143 >> 			//if no wraith type is specified, 1/100 chance for exotic, otherwise normal
  144    			if (wraithClass == null){
  145    				float altChance = 1/100f * RatSkull.exoticChanceMultiplier();
  146 >> 				if (Random.Float() < altChance){
  147    					w = new TormentedSpirit();
  148    				} else {
```

#### RNG-audit: `actors/mobs/YogDzewa.java` (18 találat)

```java
--- 109–119. sor ---
  109    	{
  110    		//offset seed slightly to avoid output patterns
  111 >> 		Random.pushGenerator(Dungeon.seedCurDepth()+1);
  112 >> 			fistSummons.add(Random.Int(2) == 0 ? YogFist.BurningFist.class : YogFist.SoiledFist.class);
  113 >> 			fistSummons.add(Random.Int(2) == 0 ? YogFist.RottingFist.class : YogFist.RustedFist.class);
  114 >> 			fistSummons.add(Random.Int(2) == 0 ? YogFist.BrightFist.class : YogFist.DarkFist.class);
  115 >> 			Random.shuffle(fistSummons);
  116    			//randomly place challenge summons so that two fists of a pair can never spawn together
  117 >> 			if (Random.Int(2) == 0){
  118    				challengeSummons.add(getPairedFist(fistSummons.get(1)));
  119    				challengeSummons.add(getPairedFist(fistSummons.get(2)));
--- 124–128. sor ---
  124    				challengeSummons.add(getPairedFist(fistSummons.get(1)));
  125    			}
  126 >> 		Random.popGenerator();
  127    	}
  128    
--- 148–152. sor ---
  148    			}
  149    		}
  150 >> 		Random.shuffle(regularSummons);
  151    	}
  152    
--- 224–234. sor ---
  224    					if (hit( this, ch, true )) {
  225    						if (Dungeon.isChallenged(Challenges.STRONGER_BOSSES)) {
  226 >> 							ch.damage(Random.NormalIntRange(30, 50), new Eye.DeathGaze());
  227    						} else {
  228 >> 							ch.damage(Random.NormalIntRange(20, 30), new Eye.DeathGaze());
  229    						}
  230    						if (Dungeon.level.heroFOV[pos]) {
  231    							ch.sprite.flash();
  232 >> 							CellEmitter.center(pos).burst(PurpleParticle.BURST, Random.IntRange(1, 2));
  233    						}
  234    						if (!ch.isAlive() && ch == Dungeon.hero) {
--- 253–257. sor ---
  253    					if (i != 0){
  254    						do {
  255 >> 							targetPos = Dungeon.hero.pos + PathFinder.NEIGHBOURS8[Random.Int(8)];
  256    						} while (Dungeon.level.trueDistance(pos, Dungeon.hero.pos)
  257    								> Dungeon.level.trueDistance(pos, targetPos));
--- 285–289. sor ---
  285    				Dungeon.hero.interrupt();
  286    
  287 >> 				abilityCooldown += Random.NormalFloat(MIN_ABILITY_CD, MAX_ABILITY_CD);
  288    				abilityCooldown -= (phase - 1);
  289    
--- 328–332. sor ---
  328    					Dungeon.level.occupyCell(summon);
  329    
  330 >> 					summonCooldown += Random.NormalFloat(MIN_SUMMON_CD, MAX_SUMMON_CD);
  331    					summonCooldown -= (phase - 1);
  332    					if (findFist() != null){
--- 565–570. sor ---
  565    			if (phase == 0) {
  566    				phase = 1;
  567 >> 				summonCooldown = Random.NormalFloat(MIN_SUMMON_CD, MAX_SUMMON_CD);
  568 >> 				abilityCooldown = Random.NormalFloat(MIN_ABILITY_CD, MAX_ABILITY_CD);
  569    			}
  570    		}
--- 659–668. sor ---
  659    		@Override
  660    		public int damageRoll() {
  661 >> 			return Random.NormalIntRange( 15, 25 );
  662    		}
  663    
  664    		@Override
  665    		public int drRoll() {
  666 >> 			return super.drRoll() + Random.NormalIntRange(0, 4);
  667    		}
  668    
```

#### RNG-audit: `actors/mobs/YogFist.java` (14 találat)

```java
--- 85–89. sor ---
   85    
   86    	protected void incrementRangedCooldown(){
   87 >> 		rangedCooldown += Random.NormalFloat(8, 12);
   88    	}
   89    
--- 183–192. sor ---
  183    	@Override
  184    	public int damageRoll() {
  185 >> 		return Random.NormalIntRange( 18, 36 );
  186    	}
  187    
  188    	@Override
  189    	public int drRoll() {
  190 >> 		return super.drRoll() + Random.NormalIntRange(0, 15);
  191    	}
  192    
--- 234–241. sor ---
  234    
  235    			//1.67 evaporated tiles on average
  236 >> 			int evaporatedTiles = Random.chances(new float[]{0, 1, 2});
  237    
  238    			for (int i = 0; i < evaporatedTiles; i++) {
  239 >> 				int cell = pos + PathFinder.NEIGHBOURS8[Random.Int(8)];
  240    				if (Dungeon.level.map[cell] == Terrain.WATER){
  241    					Level.set( cell, Terrain.EMPTY);
--- 299–306. sor ---
  299    
  300    			//1.33 grass tiles on average
  301 >> 			int furrowedTiles = Random.chances(new float[]{0, 2, 1});
  302    
  303    			for (int i = 0; i < furrowedTiles; i++) {
  304 >> 				int cell = pos + PathFinder.NEIGHBOURS9[Random.Int(9)];
  305    				if (Dungeon.level.map[cell] == Terrain.GRASS) {
  306    					Level.set(cell, Terrain.FURROWED_GRASS);
--- 360–364. sor ---
  360    				int cell = enemy.pos + i;
  361    				if (canSpreadGrass(cell)){
  362 >> 					if (Random.Int(5) == 0){
  363    						Level.set(cell, Terrain.FURROWED_GRASS);
  364    						GameScene.updateMap( cell );
--- 435–439. sor ---
  435    			damage = super.attackProc( enemy, damage );
  436    
  437 >> 			if (Random.Int( 2 ) == 0) {
  438    				Buff.affect( enemy, Ooze.class ).set( Ooze.DURATION );
  439    				enemy.sprite.burst( 0xFF000000, 5 );
--- 460–464. sor ---
  460    		@Override
  461    		public int damageRoll() {
  462 >> 			return Random.NormalIntRange( 22, 44 );
  463    		}
  464    
--- 510–514. sor ---
  510    			if (hit( this, enemy, true )) {
  511    
  512 >> 				enemy.damage( Random.NormalIntRange(10, 20), new LightBeam() );
  513    				Buff.prolong( enemy, Blindness.class, Blindness.DURATION/2f );
  514    
--- 535–539. sor ---
  535    				int i;
  536    				do {
  537 >> 					i = Random.Int(Dungeon.level.length());
  538    				} while (Dungeon.level.heroFOV[i]
  539    						|| Dungeon.level.solid[i]
--- 576–580. sor ---
  576    			if (hit( this, enemy, true )) {
  577    
  578 >> 				enemy.damage( Random.NormalIntRange(10, 20), new DarkBolt() );
  579    
  580    				Light l = enemy.buff(Light.class);
--- 608–612. sor ---
  608    				int i;
  609    				do {
  610 >> 					i = Random.Int(Dungeon.level.length());
  611    				} while (Dungeon.level.heroFOV[i]
  612    						|| Dungeon.level.solid[i]
```

#### RNG-audit: `actors/mobs/npcs/Blacksmith.java` (5 találat)

```java
--- 353–357. sor ---
  353    
  354    		public static ArrayList<Room> spawn( ArrayList<Room> rooms ) {
  355 >> 			if (!spawned && Dungeon.depth > 11 && Random.Int( 15 - Dungeon.depth ) == 0) {
  356    
  357    				rooms.add(new BlacksmithRoom());
--- 359–363. sor ---
  359    
  360    				//Currently cannot roll the fungi quest, as it is not fully implemented
  361 >> 				type = Random.IntRange(1, 2);
  362    
  363    				given = false;
--- 386–390. sor ---
  386    			//30%:+0, 45%:+1, 20%:+2, 5%:+3
  387    			int rewardLevel;
  388 >> 			float itemLevelRoll = Random.Float();
  389    			if (itemLevelRoll < 0.3f){
  390    				rewardLevel = 0;
--- 407–416. sor ---
  407    			}
  408    
  409 >> 			// 30% base chance to be enchanted, stored separately so status isn't revealed early
  410    			//we generate first so that the outcome doesn't affect the number of RNG rolls
  411    			smithEnchant = Weapon.Enchantment.random();
  412    			smithGlyph = Armor.Glyph.random();
  413    
  414 >> 			float enchantRoll = Random.Float();
  415    			if (enchantRoll > 0.3f * ParchmentScrap.enchantChanceMultiplier()){
  416    				smithEnchant = null;
```

#### RNG-audit: `actors/mobs/npcs/Ghost.java` (6 találat)

```java
--- 302–306. sor ---
  302    
  303    		public static void spawn( SewerLevel level, Room room ) {
  304 >> 			if (!spawned && Dungeon.depth > 1 && Random.Int( 5 - Dungeon.depth ) == 0) {
  305    
  306    				Ghost ghost = new Ghost();
--- 320–324. sor ---
  320    
  321    				//50%:tier2, 30%:tier3, 15%:tier4, 5%:tier5
  322 >> 				switch (Random.chances(new float[]{0, 0, 10, 6, 3, 1})){
  323    					default:
  324    					case 2: armor = new LeatherArmor(); break;
--- 328–332. sor ---
  328    				}
  329    				//50%:tier2, 30%:tier3, 15%:tier4, 5%:tier5
  330 >> 				int wepTier = Random.chances(new float[]{0, 0, 10, 6, 3, 1});
  331    				weapon = (Weapon) Generator.random(Generator.wepTiers[wepTier - 1]);
  332    
--- 337–341. sor ---
  337    
  338    				//50%:+0, 30%:+1, 15%:+2, 5%:+3
  339 >> 				float itemLevelRoll = Random.Float();
  340    				int itemLevel;
  341    				if (itemLevelRoll < 0.5f){
--- 351–360. sor ---
  351    				armor.upgrade(itemLevel);
  352    
  353 >> 				// 20% base chance to be enchanted, stored separately so status isn't revealed early
  354    				//we generate first so that the outcome doesn't affect the number of RNG rolls
  355    				enchant = Weapon.Enchantment.random();
  356    				glyph = Armor.Glyph.random();
  357    
  358 >> 				float enchantRoll = Random.Float();
  359    				if (enchantRoll > 0.2f * ParchmentScrap.enchantChanceMultiplier()){
  360    					enchant = null;
```

#### RNG-audit: `actors/mobs/npcs/Imp.java` (2 találat)

```java
--- 211–215. sor ---
  211    
  212    		public static ArrayList<Room> spawn( ArrayList<Room> rooms ) {
  213 >> 			if (!spawned && Dungeon.depth > 16 && Random.Int( 20 - Dungeon.depth ) == 0) {
  214    
  215    				rooms.add(new AmbitiousImpRoom());
--- 222–226. sor ---
  222    						break;
  223    					case 18:
  224 >> 						alternative = Random.Int(2) == 0;
  225    						break;
  226    					case 19:
```

#### RNG-audit: `actors/mobs/npcs/MirrorImage.java` (1 találat)

```java
--- 157–161. sor ---
  157    		int dr = super.drRoll();
  158    		if (hero != null && hero.belongings.weapon() != null){
  159 >> 			return dr + Random.NormalIntRange(0, hero.belongings.weapon().defenseFactor(this)/2);
  160    		} else {
  161    			return dr;
```

#### RNG-audit: `actors/mobs/npcs/PrismaticImage.java` (2 találat)

```java
--- 152–158. sor ---
  152    	public int damageRoll() {
  153    		if (hero != null) {
  154 >> 			return Random.NormalIntRange( 2 + hero.lvl/4, 4 + hero.lvl/2 );
  155    		} else {
  156 >> 			return Random.NormalIntRange( 2, 4 );
  157    		}
  158    	}
```

#### RNG-audit: `actors/mobs/npcs/Sheep.java` (3 találat)

```java
--- 58–62. sor ---
   58    	public void initialize(float lifespan){
   59    		this.lifespan = lifespan;
   60 >> 		spend( lifespan + Random.Float(-2, 2) );
   61    	}
   62    
--- 79–86. sor ---
   79    	public boolean interact(Char c) {
   80    		Bestiary.setSeen(getClass());
   81 >> 		sprite.showStatus( CharSprite.NEUTRAL, Messages.get(this, Random.element( LINE_KEYS )) );
   82    		if (c == Dungeon.hero) {
   83    			Dungeon.hero.spendAndNext(1f);
   84 >> 			Sample.INSTANCE.play(Assets.Sounds.SHEEP, 1, Random.Float(0.91f, 1.1f));
   85    			//sheep summoned by woolly bomb can be dispelled by interacting
   86    			if (lifespan >= 20){
```

#### RNG-audit: `actors/mobs/npcs/VaultLaser.java` (2 találat)

```java
--- 175–180. sor ---
  175    		//3.3.X saves
  176    		} else {
  177 >> 			afterShotCooldown = Random.IntRange(3, 7);
  178 >> 			curCooldown = Random.IntRange(1, afterShotCooldown);
  179    		}
  180    	}
```

#### RNG-audit: `actors/mobs/npcs/Wandmaker.java` (2 találat)

```java
--- 353–360. sor ---
  353    		public static ArrayList<Room> spawnRoom( ArrayList<Room> rooms) {
  354    			questRoomSpawned = false;
  355 >> 			if (!spawned && (type != 0 || (Dungeon.depth > 6 && Random.Int( 10 - Dungeon.depth ) == 0))) {
  356    
  357    				// decide between 1,2, or 3 for quest type.
  358 >> 				if (type == 0) type = Random.Int(3)+1;
  359    
  360    				switch (type){
```

#### RNG-audit: `effects/BlobEmitter.java` (2 találat)

```java
--- 63–68. sor ---
   63    						&& (Dungeon.level.heroFOV[cell] || blob.alwaysVisible)
   64    						&& map[cell] > 0) {
   65 >> 					float x = (i + Random.Float(bound.left, bound.right)) * size;
   66 >> 					float y = (j + Random.Float(bound.top, bound.bottom)) * size;
   67    					factory.emit(this, index, x, y);
   68    				}
```

#### RNG-audit: `effects/Degradation.java` (1 találat)

```java
--- 131–135. sor ---
  131    			float y1 = y0 + my * SIZE;
  132    
  133 >> 			PointF p = new PointF().polar( Random.Float( 2 * PointF.PI ), 8 );
  134    			x0 += p.x;
  135    			y0 += p.y;
```

#### RNG-audit: `effects/EmoIcon.java` (4 találat)

```java
--- 87–91. sor ---
   87    			timeScale = 0.5f;
   88    
   89 >> 			scale.set( Random.Float( 1, maxSize ) );
   90    
   91    			x = owner.x + owner.width - width / 2;
--- 111–115. sor ---
  111    			timeScale = 2;
  112    
  113 >> 			scale.set( Random.Float( 1, maxSize ) );
  114    
  115    			x = owner.x + owner.width - width / 2;
--- 135–139. sor ---
  135    			timeScale = 1.5f;
  136    
  137 >> 			scale.set( Random.Float( 1, maxSize ) );
  138    
  139    			x = owner.x + owner.width - width / 2;
--- 158–162. sor ---
  158    			timeScale = 1;
  159    
  160 >> 			scale.set( Random.Float( 1, maxSize ) );
  161    
  162    			x = owner.x + owner.width - width / 2;
```

#### RNG-audit: `effects/Identification.java` (1 találat)

```java
--- 79–83. sor ---
   79    			float y1 = y0 + my * SIZE;
   80    
   81 >> 			PointF p = new PointF().polar( Random.Float( 2 * PointF.PI ), 8 );
   82    			x0 += p.x;
   83    			y0 += p.y;
```

#### RNG-audit: `effects/Lightning.java` (2 találat)

```java
--- 148–153. sor ---
  148    		@Override
  149    		public void update() {
  150 >> 			float x2 = (start.x + end.x) / 2 + Random.Float( -4, +4 );
  151 >> 			float y2 = (start.y + end.y) / 2 + Random.Float( -4, +4 );
  152    
  153    			float dx = x2 - start.x;
```

#### RNG-audit: `effects/MagicMissile.java` (15 találat)

```java
--- 335–339. sor ---
  335    			lifespan = 0.5f;
  336    
  337 >> 			speed.set( Random.Float( -10, +10 ), Random.Float( -10, +10 ) );
  338    		}
  339    
--- 353–357. sor ---
  353    			left = lifespan;
  354    
  355 >> 			speed.polar( Random.Float( PointF.PI2 ), Random.Float( 16, 32 ) );
  356    			this.x = x - speed.x * lifespan;
  357    			this.y = y - speed.y * lifespan;
--- 406–416. sor ---
  406    			size = 4;
  407    
  408 >> 			if (Random.Int(10) == 0){
  409 >> 				color(ColorMath.random(0xFFF266, 0x80771A));
  410    			} else {
  411 >> 				color(ColorMath.random(0x805500, 0x332500));
  412    			}
  413    
  414 >> 			speed.set( Random.Float( -10, +10 ), Random.Float( -10, +10 ) );
  415    		}
  416    
--- 418–422. sor ---
  418    			reset(x, y);
  419    
  420 >> 			speed.polar( Random.Float( PointF.PI2 ), Random.Float( 40, 60 ) );
  421    		}
  422    
--- 424–428. sor ---
  424    			reset(x, y);
  425    
  426 >> 			speed.polar( Random.Float( PointF.PI2 ), Random.Float( 24, 32 ) );
  427    
  428    			this.x = x - speed.x * lifespan;
--- 439–443. sor ---
  439    			public void emit( Emitter emitter, int index, float x, float y ) {
  440    				((ShamanParticle)emitter.recycle( ShamanParticle.class ))
  441 >> 						.reset( x, y, ColorMath.random(0xFF4D4D, 0x801A1A) );
  442    			}
  443    		};
--- 447–451. sor ---
  447    			public void emit( Emitter emitter, int index, float x, float y ) {
  448    				((ShamanParticle)emitter.recycle( ShamanParticle.class ))
  449 >> 						.reset( x, y, ColorMath.random(0x6699FF, 0x1A3C80) );
  450    			}
  451    		};
--- 455–459. sor ---
  455    			public void emit( Emitter emitter, int index, float x, float y ) {
  456    				((ShamanParticle)emitter.recycle( ShamanParticle.class ))
  457 >> 						.reset( x, y, ColorMath.random(0xBB33FF, 0x5E1A80) );
  458    			}
  459    		};
--- 475–481. sor ---
  475    
  476    			this.endColor = endColor;
  477 >> 			startColor = ColorMath.random(0x805500, 0x332500);
  478    
  479 >> 			speed.set( Random.Float( -10, +10 ), Random.Float( -10, +10 ) );
  480    		}
  481    
--- 597–601. sor ---
  597    
  598    			acc.set( 0 );
  599 >> 			speed.set( Random.Float( -20, +20 ), Random.Float( -20, +20 ) );
  600    		}
  601    
--- 679–683. sor ---
  679    			reset(x, y);
  680    
  681 >> 			speed.set( Random.Float( -8, +8 ), Random.Float( -32, -48 ) );
  682    		}
  683    
```

#### RNG-audit: `effects/Speck.java` (61 találat)

```java
--- 169–192. sor ---
  169    
  170    		case STAR:
  171 >> 			speed.polar( Random.Float( 2 * 3.1415926f ), Random.Float( 128 ) );
  172    			acc.set( 0, 128 );
  173 >> 			angle = Random.Float( 360 );
  174 >> 			angularSpeed = Random.Float( -360, +360 );
  175    			lifespan = 1f;
  176    			break;
  177    
  178    		case FORGE:
  179 >> 			speed.polar( Random.Float( -3.1415926f ), Random.Float( 64 ) );
  180    			acc.set( 0, 128 );
  181 >> 			angle = Random.Float( 360 );
  182 >> 			angularSpeed = Random.Float( -360, +360 );
  183    			lifespan = 0.51f;
  184    			break;
  185    
  186    		case EVOKE:
  187 >> 			speed.polar( Random.Float( -3.1415926f ), 50 );
  188    			acc.set( 0, 50 );
  189 >> 			angle = Random.Float( 360 );
  190 >> 			angularSpeed = Random.Float( -180, +180 );
  191    			lifespan = 1f;
  192    			break;
--- 201–205. sor ---
  201    
  202    		case CROWN:
  203 >> 			acc.set( index % 2 == 0 ? Random.Float( -512, -256 ) : Random.Float( +256, +512 ), 0 );
  204    			angularSpeed = acc.x < 0 ? -180 : +180;
  205    			//acc.set( -speed.x, 0 );
--- 209–213. sor ---
  209    		case RED_LIGHT:
  210    			tint(0xFFCC0000);
  211 >> 			angle = Random.Float( 360 );
  212    			angularSpeed = 90;
  213    			lifespan = 1f;
--- 215–219. sor ---
  215    
  216    		case LIGHT:
  217 >> 			angle = Random.Float( 360 );
  218    			angularSpeed = 90;
  219    			lifespan = 1f;
--- 222–226. sor ---
  222    		case YELLOW_LIGHT:
  223    			tint(0xFFDDDD00);
  224 >> 			angle = Random.Float( 360 );
  225    			angularSpeed = 90;
  226    			lifespan = 1f;
--- 229–233. sor ---
  229    		case BLUE_LIGHT:
  230    			tint(0xFF00CCFF);
  231 >> 			angle = Random.Float( 360 );
  232    			angularSpeed = 90;
  233    			lifespan = 1f;
--- 235–239. sor ---
  235    
  236    		case DISCOVER:
  237 >> 			angle = Random.Float( 360 );
  238    			angularSpeed = 90;
  239    			lifespan = 0.5f;
--- 262–268. sor ---
  262    		case BONE:
  263    			lifespan = 0.2f;
  264 >> 			speed.polar( Random.Float( 2 * 3.1415926f ), 24 / lifespan );
  265    			acc.set( 0, 128 );
  266 >> 			angle = Random.Float( 360 );
  267    			angularSpeed = 360;
  268    			break;
--- 272–276. sor ---
  272    			speed.set( 0, -100 );
  273    			acc.set( 0, -2 * speed.y / lifespan );
  274 >> 			angle = Random.Float( 360 );
  275    			angularSpeed = 360;
  276    			break;
--- 279–290. sor ---
  279    			lifespan = 0.5f;
  280    			speed.set( 0, -50 );
  281 >> 			angle = Random.Float( 360 );
  282 >> 			angularSpeed = Random.Float( -360, +360 );
  283    			break;
  284    
  285    		case ROCK:
  286 >> 			angle = Random.Float( 360 );
  287 >> 			angularSpeed = Random.Float( -360, +360 );
  288 >> 			scale.set( Random.Float( 1, 2 ) );
  289    			speed.set( 0, 64 );
  290    			lifespan = 0.2f;
--- 293–297. sor ---
  293    
  294    		case NOTE:
  295 >> 			angularSpeed = Random.Float( -30, +30 );
  296    			speed.polar( (angularSpeed - 90) * PointF.G2R, 30 );
  297    			lifespan = 1f;
--- 299–310. sor ---
  299    
  300    		case CHANGE:
  301 >> 			angle = Random.Float( 360 );
  302 >> 			speed.polar( (angle - 90) * PointF.G2R, Random.Float( 4, 12 ) );
  303    			lifespan = 1.5f;
  304    			break;
  305    
  306    		case HEART:
  307 >> 			speed.set( Random.IntRange( -10, +10 ), -40 );
  308 >> 			angularSpeed = Random.Float( -45, +45 );
  309    			lifespan = 1f;
  310    			break;
--- 312–323. sor ---
  312    		case BUBBLE:
  313    			speed.set( 0, -15 );
  314 >> 			scale.set( PixelScene.align(Random.Float( 0.8f, 1 )) );
  315 >> 			lifespan = Random.Float( 0.8f, 1.5f );
  316    			break;
  317    
  318    		case STEAM:
  319 >> 			speed.y = -Random.Float( 10, 15 );
  320 >> 			angularSpeed = Random.Float( +180 );
  321 >> 			angle = Random.Float( 360 );
  322    			lifespan = 1f;
  323    			break;
--- 326–331. sor ---
  326    			speed.y = +32;
  327    			acc.y = -64;
  328 >> 			angularSpeed = Random.Float( 180, 360 );
  329 >> 			angle = Random.Float( 360 );
  330    			lifespan = 0.5f;
  331    			break;
--- 334–339. sor ---
  334    			hardlight( 0x50FF60 );
  335    			angularSpeed = 30;
  336 >> 			angle = Random.Float( 360 );
  337 >> 			lifespan = Random.Float( 1f, 3f );
  338    			break;
  339    
--- 341–346. sor ---
  341    			hardlight( 0xAAAAAA );
  342    			angularSpeed = 30;
  343 >> 			angle = Random.Float( 360 );
  344 >> 			lifespan = Random.Float( 1f, 3f );
  345    			break;
  346    
--- 348–353. sor ---
  348    			hardlight( 0xFFFF66 );
  349    			angularSpeed = -30;
  350 >> 			angle = Random.Float( 360 );
  351 >> 			lifespan = Random.Float( 1f, 3f );
  352    			break;
  353    
--- 355–388. sor ---
  355    			hardlight( 0x003300 );
  356    			angularSpeed = -30;
  357 >> 			angle = Random.Float( 360 );
  358 >> 			lifespan = Random.Float( 1f, 3f );
  359    			break;
  360    
  361    		case CONFUSION:
  362 >> 			hardlight( Random.Int( 0x1000000 ) | 0x000080 );
  363 >> 			angularSpeed = Random.Float( -20, +20 );
  364 >> 			angle = Random.Float( 360 );
  365 >> 			lifespan = Random.Float( 1f, 3f );
  366    			break;
  367    
  368    		case STORM:
  369    			hardlight( 0x8AD8D8 );
  370 >> 			angularSpeed = Random.Float( -20, +20 );
  371 >> 			angle = Random.Float( 360 );
  372 >> 			lifespan = Random.Float( 1f, 3f );
  373    			break;
  374    
  375    		case INFERNO:
  376    			hardlight( 0xEE7722 );
  377 >> 			angularSpeed = Random.Float( 200, 300 ) * (Random.Int(2) == 0 ? -1 : 1);
  378 >> 			angle = Random.Float( 360 );
  379 >> 			lifespan = Random.Float( 1f, 3f );
  380    			break;
  381    
  382    		case BLIZZARD:
  383    			hardlight( 0xFFFFFF );
  384 >> 			angularSpeed = Random.Float( 200, 300 ) * (Random.Int(2) == 0 ? -1 : 1);
  385 >> 			angle = Random.Float( 360 );
  386 >> 			lifespan = Random.Float( 1f, 3f );
  387    			break;
  388    
--- 390–406. sor ---
  390    			hardlight( 0x000000 );
  391    			angularSpeed = 30;
  392 >> 			angle = Random.Float( 360 );
  393 >> 			lifespan = Random.Float( 1f, 1.5f );
  394    			break;
  395    
  396    		case DUST:
  397    			hardlight( 0xFFFF66 );
  398 >> 			angle = Random.Float( 360 );
  399 >> 			speed.polar( Random.Float( 2 * 3.1415926f ), Random.Float( 16, 48 ) );
  400    			lifespan = 0.5f;
  401    			break;
  402    
  403    		case COIN:
  404 >> 			speed.polar( -PointF.PI * Random.Float( 0.3f, 0.7f ), Random.Float( 48, 96 ) );
  405    			acc.y = 256;
  406    			lifespan = -speed.y / acc.y * 2;
```

#### RNG-audit: `effects/Splash.java` (2 találat)

```java
--- 129–134. sor ---
  129    			PixelParticle p = (PixelParticle)emitter.recycle( PixelParticle.Shrinking.class );
  130    
  131 >> 			p.reset( x, y, color, 4, Random.Float( 0.5f, 1.0f ) );
  132 >> 			p.speed.polar( Random.Float( dir - cone / 2, dir + cone / 2 ), Random.Float( 40, 80 ) );
  133    			p.acc.set( 0, +100 );
  134    		}
```

#### RNG-audit: `effects/particles/BlastParticle.java` (2 találat)

```java
--- 53–60. sor ---
   53    		this.y = y;
   54    
   55 >> 		left = lifespan = Random.Float();
   56    
   57    		size = 8;
   58 >> 		speed.polar( -Random.Float( 3.1415926f ), Random.Float( 32, 64 ) );
   59    	}
   60    
```

#### RNG-audit: `effects/particles/BloodParticle.java` (1 találat)

```java
--- 75–79. sor ---
   75    		this.y = y;
   76    
   77 >> 		speed.polar( Random.Float(PointF.PI2), Random.Float( 16, 32 ) );
   78    		size = 5;
   79    
```

#### RNG-audit: `effects/particles/ChallengeParticle.java` (1 találat)

```java
--- 56–60. sor ---
   56    		size = 8;
   57    
   58 >> 		speed.set( Random.Float( -8, +8 ), Random.Float( -16, -32 ) );
   59    	}
   60    
```

#### RNG-audit: `effects/particles/CorrosionParticle.java` (2 találat)

```java
--- 67–71. sor ---
   67    		left = lifespan;
   68    
   69 >> 		speed.polar( -Random.Float( 3.1415926f ), Random.Float( 6 ) );
   70    	}
   71    
--- 78–82. sor ---
   78    		left = lifespan;
   79    
   80 >> 		speed.polar( Random.Float( 3.1415926f ), Random.Float( 10, 20 ) );
   81    	}
   82    
```

#### RNG-audit: `effects/particles/EarthParticle.java` (3 találat)

```java
--- 54–59. sor ---
   54    		super();
   55    
   56 >> 		color( ColorMath.random( 0x444444, 0x777766 ) );
   57 >> 		angle = Random.Float( -30, 30 );
   58    	}
   59    
--- 87–91. sor ---
   87    		acc.y = 30;
   88    		speed.y = -5;
   89 >> 		angularSpeed = Random.Float(-90, 90);
   90    	}
   91    
```

#### RNG-audit: `effects/particles/EnergyParticle.java` (2 találat)

```java
--- 47–51. sor ---
   47    		color( 0xFFFFAA );
   48    
   49 >> 		speed.polar( Random.Float( PointF.PI2 ), Random.Float( 24, 32 ) );
   50    	}
   51    
--- 65–69. sor ---
   65    		float p = left / lifespan;
   66    		am = p < 0.5f ? p * p * 4 : (1 - p) * 2;
   67 >> 		size( Random.Float( 5 * left / lifespan ) );
   68    	}
   69    }
```

#### RNG-audit: `effects/particles/FlowParticle.java` (1 találat)

```java
--- 44–48. sor ---
   44    		lifespan = 0.6f;
   45    		acc.set( 0, 32 );
   46 >> 		angularSpeed = Random.Float( -360, +360 );
   47    	}
   48    
```

#### RNG-audit: `effects/particles/LeafParticle.java` (4 találat)

```java
--- 39–43. sor ---
   39    		public void emit( Emitter emitter, int index, float x, float y ) {
   40    			LeafParticle p = ((LeafParticle)emitter.recycle( LeafParticle.class ));
   41 >> 			p.color( ColorMath.random( 0x004400, 0x88CC44 ) );
   42    			p.reset( x, y );
   43    		}
--- 48–52. sor ---
   48    		public void emit( Emitter emitter, int index, float x, float y ) {
   49    			LeafParticle p = ((LeafParticle)emitter.recycle( LeafParticle.class ));
   50 >> 			p.color( ColorMath.random( Dungeon.level.color1, Dungeon.level.color2 ) );
   51    			p.reset( x, y );
   52    		}
--- 66–73. sor ---
   66    		this.y = y;
   67    
   68 >> 		speed.set( Random.Float( -8, +8 ), -20 );
   69    
   70    		left = lifespan;
   71 >> 		size = Random.Float( 2, 3 );
   72    	}
   73    }
```

#### RNG-audit: `effects/particles/PitfallParticle.java` (1 találat)

```java
--- 46–50. sor ---
   46    
   47    		color( 0x000000 );
   48 >> 		angle = Random.Float( -30, 30 );
   49    
   50    	}
```

#### RNG-audit: `effects/particles/PoisonParticle.java` (2 találat)

```java
--- 68–72. sor ---
   68    		left = lifespan;
   69    
   70 >> 		speed.polar( -Random.Float( 3.1415926f ), Random.Float( 6 ) );
   71    	}
   72    
--- 79–83. sor ---
   79    		left = lifespan;
   80    
   81 >> 		speed.polar( Random.Float( 3.1415926f ), Random.Float( 10, 20 ) );
   82    	}
   83    
```

#### RNG-audit: `effects/particles/PurpleParticle.java` (2 találat)

```java
--- 61–65. sor ---
   61    		this.y = y;
   62    
   63 >> 		speed.set( Random.Float( -5, +5 ), Random.Float( -5, +5 ) );
   64    
   65    		left = lifespan;
--- 72–76. sor ---
   72    		this.y = y;
   73    
   74 >> 		speed.polar( Random.Float( PointF.PI2 ), Random.Float( 16, 32 ) );
   75    
   76    		left = lifespan;
```

#### RNG-audit: `effects/particles/RainbowParticle.java` (3 találat)

```java
--- 43–47. sor ---
   43    	public RainbowParticle() {
   44    		super();
   45 >> 		color( Random.Int( 0x1000000 ) );
   46    		lifespan = 0.5f;
   47    	}
--- 54–58. sor ---
   54    		this.y = y;
   55    
   56 >> 		speed.set( Random.Float(-5, +5), Random.Float( -5, +5 ) );
   57    
   58    		left = lifespan;
--- 65–69. sor ---
   65    		this.y = y;
   66    
   67 >> 		speed.polar( Random.Float( PointF.PI2 ), Random.Float( 16, 32 ) );
   68    
   69    		left = lifespan;
```

#### RNG-audit: `effects/particles/ShadowParticle.java` (3 találat)

```java
--- 58–62. sor ---
   58    		this.y = y;
   59    
   60 >> 		speed.set( Random.Float( -5, +5 ), Random.Float( -5, +5 ) );
   61    
   62    		size = 6;
--- 70–74. sor ---
   70    		left = lifespan = 0.5f;
   71    
   72 >> 		speed.polar( Random.Float( PointF.PI2 ), Random.Float( 16, 32 ) );
   73    		this.x = x - speed.x * lifespan;
   74    		this.y = y - speed.y * lifespan;
--- 78–82. sor ---
   78    		revive();
   79    
   80 >> 		speed.set( Random.Float( -8, +8 ), Random.Float( -32, -48 ) );
   81    		this.x = x;
   82    		this.y = y;
```

#### RNG-audit: `effects/particles/ShaftParticle.java` (1 találat)

```java
--- 55–59. sor ---
   55    		this.y = y;
   56    
   57 >> 		offs = -Random.Float( lifespan );
   58    		left = lifespan - offs;
   59    	}
```

#### RNG-audit: `effects/particles/SmokeParticle.java` (4 találat)

```java
--- 58–63. sor ---
   58    		this.y = y;
   59    
   60 >> 		left = lifespan = Random.Float( 0.6f, 1f );
   61 >> 		speed.set( Random.Float( -4, +4 ), Random.Float( -8, +8 ) );
   62    	}
   63    
--- 70–75. sor ---
   70    		acc.set( -40, 40 );
   71    
   72 >> 		left = lifespan = Random.Float( 0.6f, 1f );
   73 >> 		speed.polar( Random.Float(PointF.PI*1.7f, PointF.PI*1.8f), Random.Float( 30, 60 ));
   74    	}
   75    
```

#### RNG-audit: `effects/particles/SnowParticle.java` (1 találat)

```java
--- 38–42. sor ---
   38    	public SnowParticle() {
   39    		super();
   40 >> 		speed.set( 0, Random.Float( 5, 8 ) );
   41    		lifespan = 1.2f;
   42    	}
```

#### RNG-audit: `effects/particles/SparkParticle.java` (5 találat)

```java
--- 68–74. sor ---
   68    		size = 5;
   69    
   70 >> 		left = lifespan = Random.Float( 0.5f, 1.0f );
   71    
   72 >> 		speed.polar( -Random.Float( 3.1415926f ), Random.Float( 20, 40 ) );
   73    	}
   74    
--- 76–80. sor ---
   76    		reset(x, y);
   77    
   78 >> 		left = lifespan = Random.Float( 0.25f, 0.5f );
   79    
   80    		acc.set( 0, 0 );
--- 85–89. sor ---
   85    		reset(x, y);
   86    
   87 >> 		left = lifespan = Random.Float( 0.2f, 0.35f );
   88    
   89    		acc.set(0);
--- 104–108. sor ---
  104    	public void update() {
  105    		super.update();
  106 >> 		size( Random.Float( size * left / lifespan ) );
  107    	}
  108    }
```

#### RNG-audit: `effects/particles/SpectralWallParticle.java` (5 találat)

```java
--- 39–46. sor ---
   39    			switch (type){
   40    				case 1:
   41 >> 					if (Random.Int(2) != 0) return;
   42    					break;
   43    				case 2:
   44 >> 					if (Random.Int(3) != 0) return;
   45    					break;
   46    				case 3:
--- 49–53. sor ---
   49    					break;
   50    				case 5:
   51 >> 					if (Random.Int(4) != 0) return;
   52    					break;
   53    			}
--- 89–93. sor ---
   89    				this.y = Math.round(y/4)*4 - 6;
   90    				this.x += Math.round(this.y % 8)/4f - 1;
   91 >> 				color(ColorMath.random(0xD4D4D4, 0xABABAB));
   92    				break;
   93    			case 2:
--- 95–99. sor ---
   95    				this.y = Math.round(y/6)*6 - 6;
   96    				this.x += Math.round(this.y % 8)/4f - 1;
   97 >> 				color(ColorMath.random(0xc4be9c, 0x9c927d));
   98    				break;
   99    			case 3:
```

#### RNG-audit: `effects/particles/WebParticle.java` (1 találat)

```java
--- 52–56. sor ---
   52    
   53    		left = lifespan;
   54 >> 		angle = Random.Float( 360 );
   55    	}
   56    
```

#### RNG-audit: `effects/particles/WindParticle.java` (4 találat)

```java
--- 39–43. sor ---
   39    	};
   40    
   41 >> 	private static float angle = Random.Float( PointF.PI2 );
   42    	private static PointF speed = new PointF().polar( angle, 5 );
   43    
--- 46–51. sor ---
   46    		super();
   47    
   48 >> 		lifespan = Random.Float( 1, 2 );
   49 >> 		scale.set( size = Random.Float( 3 ) );
   50    	}
   51    
--- 61–65. sor ---
   61    		this.y = y - super.speed.y * lifespan / 2;
   62    
   63 >> 		angle += Random.Float( -0.1f, +0.1f );
   64    		speed = new PointF().polar( angle, 5 );
   65    
```

#### RNG-audit: `effects/particles/WoolParticle.java` (3 találat)

```java
--- 40–44. sor ---
   40    		super();
   41    
   42 >> 		color( ColorMath.random( 0x999999, 0xEEEEE0 ) );
   43    
   44    		acc.set( 0, -40 );
--- 51–58. sor ---
   51    		this.y = y;
   52    
   53 >> 		left = lifespan = Random.Float( 0.6f, 1f );
   54    		size = 5;
   55    
   56 >> 		speed.set( Random.Float( -10, +10 ), Random.Float( -10, +10 ) );
   57    	}
   58    }
```

#### RNG-audit: `items/Generator.java` (75 találat)

```java
--- 254–262. sor ---
  254    		public Class<?>[] classes;
  255    
  256 >> 		//some item types use a deck-based system, where the probs decrement as items are picked
  257    		// until they are all 0, and then they reset. Those generator classes should define
  258    		// defaultProbs. If defaultProbs is null then a deck system isn't used.
  259    		//Artifacts in particular don't reset, no duplicates!
  260 >> 		public float[] probs;
  261    		public float[] defaultProbs = null;
  262    
--- 273–277. sor ---
  273    		public int dropped = 0;
  274    
  275 >> 		//game has two decks of 35 items for overall category probs
  276    		//one deck has a ring and extra armor, the other has an artifact and extra thrown weapon
  277    		//Note that pure random drops only happen as part of levelgen atm, so no seed is needed here
--- 325–329. sor ---
  325    			GOLD.classes = new Class<?>[]{
  326    					Gold.class };
  327 >> 			GOLD.probs = new float[]{ 1 };
  328    
  329    			POTION.classes = new Class<?>[]{
--- 342–346. sor ---
  342    			POTION.defaultProbs  = new float[]{ 0, 3, 2, 1, 2, 1, 1, 1, 1, 1, 1, 1 };
  343    			POTION.defaultProbs2 = new float[]{ 0, 3, 2, 2, 1, 2, 1, 1, 1, 1, 1, 0 };
  344 >> 			POTION.probs = POTION.defaultProbs.clone();
  345    
  346    			SEED.classes = new Class<?>[]{
--- 358–362. sor ---
  358    					Starflower.Seed.class};
  359    			SEED.defaultProbs = new float[]{ 0, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 1 };
  360 >> 			SEED.probs = SEED.defaultProbs.clone();
  361    
  362    			SCROLL.classes = new Class<?>[]{
--- 376–380. sor ---
  376    			SCROLL.defaultProbs  = new float[]{ 0, 3, 2, 1, 2, 1, 1, 1, 1, 1, 1, 1 };
  377    			SCROLL.defaultProbs2 = new float[]{ 0, 3, 2, 2, 1, 2, 1, 1, 1, 1, 1, 0 };
  378 >> 			SCROLL.probs = SCROLL.defaultProbs.clone();
  379    
  380    			STONE.classes = new Class<?>[]{
--- 393–397. sor ---
  393    			};
  394    			STONE.defaultProbs = new float[]{ 0, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 0 };
  395 >> 			STONE.probs = STONE.defaultProbs.clone();
  396    
  397    			WAND.classes = new Class<?>[]{
--- 410–418. sor ---
  410    					WandOfRegrowth.class };
  411    			WAND.defaultProbs = new float[]{ 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 };
  412 >> 			WAND.probs = WAND.defaultProbs.clone();
  413    
  414    			//see generator.randomWeapon
  415    			WEAPON.classes = new Class<?>[]{};
  416 >> 			WEAPON.probs = new float[]{};
  417    
  418    			WEP_T1.classes = new Class<?>[]{
--- 425–429. sor ---
  425    			};
  426    			WEP_T1.defaultProbs = new float[]{ 2, 0, 2, 2, 2, 2 };
  427 >> 			WEP_T1.probs = WEP_T1.defaultProbs.clone();
  428    
  429    			WEP_T2.classes = new Class<?>[]{
--- 437–441. sor ---
  437    			};
  438    			WEP_T2.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 0 };
  439 >> 			WEP_T2.probs = WEP_T2.defaultProbs.clone();
  440    
  441    			WEP_T3.classes = new Class<?>[]{
--- 448–452. sor ---
  448    			};
  449    			WEP_T3.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2 };
  450 >> 			WEP_T3.probs = WEP_T1.defaultProbs.clone();
  451    
  452    			WEP_T4.classes = new Class<?>[]{
--- 460–464. sor ---
  460    			};
  461    			WEP_T4.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 2 };
  462 >> 			WEP_T4.probs = WEP_T4.defaultProbs.clone();
  463    
  464    			WEP_T5.classes = new Class<?>[]{
--- 472–476. sor ---
  472    			};
  473    			WEP_T5.defaultProbs = new float[]{ 2, 2, 2, 2, 2, 2, 2 };
  474 >> 			WEP_T5.probs = WEP_T5.defaultProbs.clone();
  475    
  476    			//see Generator.randomArmor
--- 488–496. sor ---
  488    					ClericArmor.class
  489    			};
  490 >> 			ARMOR.probs = new float[]{ 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0 };
  491    
  492    			//see Generator.randomMissile
  493    			MISSILE.classes = new Class<?>[]{};
  494 >> 			MISSILE.probs = new float[]{};
  495    
  496    			MIS_T1.classes = new Class<?>[]{
--- 501–505. sor ---
  501    			};
  502    			MIS_T1.defaultProbs = new float[]{ 3, 3, 3, 0 };
  503 >> 			MIS_T1.probs = MIS_T1.defaultProbs.clone();
  504    
  505    			MIS_T2.classes = new Class<?>[]{
--- 509–513. sor ---
  509    			};
  510    			MIS_T2.defaultProbs = new float[]{ 3, 3, 3 };
  511 >> 			MIS_T2.probs = MIS_T2.defaultProbs.clone();
  512    
  513    			MIS_T3.classes = new Class<?>[]{
--- 517–521. sor ---
  517    			};
  518    			MIS_T3.defaultProbs = new float[]{ 3, 3, 3 };
  519 >> 			MIS_T3.probs = MIS_T3.defaultProbs.clone();
  520    
  521    			MIS_T4.classes = new Class<?>[]{
--- 525–529. sor ---
  525    			};
  526    			MIS_T4.defaultProbs = new float[]{ 3, 3, 3 };
  527 >> 			MIS_T4.probs = MIS_T4.defaultProbs.clone();
  528    
  529    			MIS_T5.classes = new Class<?>[]{
--- 533–537. sor ---
  533    			};
  534    			MIS_T5.defaultProbs = new float[]{ 3, 3, 3 };
  535 >> 			MIS_T5.probs = MIS_T5.defaultProbs.clone();
  536    
  537    			FOOD.classes = new Class<?>[]{
--- 540–544. sor ---
  540    					MysteryMeat.class };
  541    			FOOD.defaultProbs = new float[]{ 4, 1, 0 };
  542 >> 			FOOD.probs = FOOD.defaultProbs.clone();
  543    
  544    			RING.classes = new Class<?>[]{
--- 556–560. sor ---
  556    					RingOfWealth.class};
  557    			RING.defaultProbs = new float[]{ 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3, 3 };
  558 >> 			RING.probs = RING.defaultProbs.clone();
  559    
  560    			ARTIFACT.classes = new Class<?>[]{
--- 574–578. sor ---
  574    			};
  575    			ARTIFACT.defaultProbs = new float[]{ 1, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1 };
  576 >> 			ARTIFACT.probs = ARTIFACT.defaultProbs.clone();
  577    
  578    			//Trinkets are unique like artifacts, but unlike them you can only have one at once
--- 598–602. sor ---
  598    			};
  599    			TRINKET.defaultProbs = new float[]{ 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 };
  600 >> 			TRINKET.probs = TRINKET.defaultProbs.clone();
  601    
  602    			for (Category cat : Category.values()){
--- 624–634. sor ---
  624    
  625    	public static void fullReset() {
  626 >> 		usingFirstDeck = Random.Int(2) == 0;
  627    		generalReset();
  628    		for (Category cat : Category.values()) {
  629 >> 			cat.using2ndProbs =  cat.defaultProbs2 != null && Random.Int(2) == 0;
  630    			reset(cat);
  631    			if (cat.defaultProbs != null) {
  632 >> 				cat.seed = Random.Long();
  633    				cat.dropped = 0;
  634    			}
--- 647–658. sor ---
  647    			if (cat.defaultProbs2 != null){
  648    				cat.using2ndProbs = !cat.using2ndProbs;
  649 >> 				cat.probs = cat.using2ndProbs ? cat.defaultProbs2.clone() : cat.defaultProbs.clone();
  650    			} else {
  651 >> 				cat.probs = cat.defaultProbs.clone();
  652    			}
  653    		}
  654    	}
  655    
  656 >> 	//reverts changes to drop chances generates by this item
  657    	//equivalent of shuffling the card back into the deck, does not preserve order!
  658    	public static void undoDrop(Item item){
--- 666–670. sor ---
  666    				for (int i = 0; i < cat.classes.length; i++){
  667    					if (cls == cat.classes[i]){
  668 >> 						cat.probs[i]++;
  669    					}
  670    				}
--- 674–682. sor ---
  674    
  675    	public static Item random() {
  676 >> 		Category cat = Random.chances( categoryProbs );
  677    		if (cat == null){
  678    			usingFirstDeck = !usingFirstDeck;
  679    			generalReset();
  680 >> 			cat = Random.chances( categoryProbs );
  681    		}
  682    		categoryProbs.put( cat, categoryProbs.get( cat ) - 1);
--- 693–697. sor ---
  693    
  694    	public static Item randomUsingDefaults(){
  695 >> 		return randomUsingDefaults(Random.chances( defaultCatProbs ));
  696    	}
  697    
--- 710–736. sor ---
  710    			default:
  711    				if (cat.defaultProbs != null && cat.seed != null){
  712 >> 					Random.pushGenerator(cat.seed);
  713 >> 					for (int i = 0; i < cat.dropped; i++) Random.Long();
  714    				}
  715    
  716 >> 				int i = Random.chances(cat.probs);
  717    				if (i == -1) {
  718    					reset(cat);
  719 >> 					i = Random.chances(cat.probs);
  720    				}
  721 >> 				if (cat.defaultProbs != null) cat.probs[i]--;
  722    				Class<?> itemCls = cat.classes[i];
  723    
  724    				if (cat.defaultProbs != null && cat.seed != null){
  725 >> 					Random.popGenerator();
  726    					cat.dropped++;
  727    				}
  728    
  729    				if (ExoticPotion.regToExo.containsKey(itemCls)){
  730 >> 					if (Random.Float() < ExoticCrystals.consumableExoticChance()){
  731    						itemCls = ExoticPotion.regToExo.get(itemCls);
  732    					}
  733    				} else if (ExoticScroll.regToExo.containsKey(itemCls)){
  734 >> 					if (Random.Float() < ExoticCrystals.consumableExoticChance()){
  735    						itemCls = ExoticScroll.regToExo.get(itemCls);
  736    					}
--- 741–745. sor ---
  741    	}
  742    
  743 >> 	//overrides any deck systems and always uses default probs
  744    	// except for artifacts, which must always use a deck
  745    	public static Item randomUsingDefaults( Category cat ){
--- 751–764. sor ---
  751    			return random(cat);
  752    		} else if (cat.defaultProbsTotal != null){
  753 >> 			return ((Item) Reflection.newInstance(cat.classes[Random.chances(cat.defaultProbsTotal)])).random();
  754    		} else {
  755 >> 			Class<?> itemCls = cat.classes[Random.chances(cat.defaultProbs)];
  756    
  757    			if (ExoticPotion.regToExo.containsKey(itemCls)){
  758 >> 				if (Random.Float() < ExoticCrystals.consumableExoticChance()){
  759    					itemCls = ExoticPotion.regToExo.get(itemCls);
  760    				}
  761    			} else if (ExoticScroll.regToExo.containsKey(itemCls)){
  762 >> 				if (Random.Float() < ExoticCrystals.consumableExoticChance()){
  763    					itemCls = ExoticScroll.regToExo.get(itemCls);
  764    				}
--- 781–785. sor ---
  781    		floorSet = (int)GameMath.gate(0, floorSet, floorSetTierProbs.length-1);
  782    
  783 >> 		Armor a = (Armor)Reflection.newInstance(Category.ARMOR.classes[Random.chances(floorSetTierProbs[floorSet])]);
  784    		a.random();
  785    		return a;
--- 812–818. sor ---
  812    		MeleeWeapon w;
  813    		if (useDefaults){
  814 >> 			w = (MeleeWeapon) randomUsingDefaults(wepTiers[Random.chances(floorSetTierProbs[floorSet])]);
  815    		} else {
  816 >> 			w = (MeleeWeapon) random(wepTiers[Random.chances(floorSetTierProbs[floorSet])]);
  817    		}
  818    		return w;
--- 845–851. sor ---
  845    		MissileWeapon w;
  846    		if (useDefaults){
  847 >> 			w = (MissileWeapon)randomUsingDefaults(misTiers[Random.chances(floorSetTierProbs[floorSet])]);
  848    		} else {
  849 >> 			w = (MissileWeapon)random(misTiers[Random.chances(floorSetTierProbs[floorSet])]);
  850    		}
  851    		return w;
... további találatok elhagyva ebben a fájlban ...
```

#### RNG-audit: `items/Gold.java` (2 találat)

```java
--- 71–75. sor ---
   71    		hero.spendAndNext( pickupDelay() );
   72    
   73 >> 		Sample.INSTANCE.play( Assets.Sounds.GOLD, 1, 1, Random.Float( 0.9f, 1.1f ) );
   74    		updateQuickslot();
   75    
--- 89–93. sor ---
   89    	@Override
   90    	public Item random() {
   91 >> 		quantity = Random.IntRange( 30 + Dungeon.depth * 10, 60 + Dungeon.depth * 20 );
   92    		return this;
   93    	}
```

#### RNG-audit: `items/Honeypot.java` (1 találat)

```java
--- 113–117. sor ---
  113    			}
  114    
  115 >> 			newPos = candidates.size() > 0 ? Random.element( candidates ) : -1;
  116    		}
  117    
```

#### RNG-audit: `items/ItemStatusHandler.java` (2 találat)

```java
--- 54–58. sor ---
   54    			Class<? extends T> item = items[i];
   55    
   56 >> 			int index = Random.Int( labelsLeft.size() );
   57    
   58    			itemLabels.put( item, labelsLeft.get( index ) );
--- 140–144. sor ---
  140    			String itemName = item.getSimpleName();
  141    
  142 >> 			int index = Random.Int( labelsLeft.size() );
  143    
  144    			itemLabels.put( item, labelsLeft.get( index ) );
```

#### RNG-audit: `items/KindOfWeapon.java` (3 találat)

```java
--- 114–121. sor ---
  114    		}
  115    
  116 >> 		// 15/25% chance
  117    		if (hero.heroClass != HeroClass.CLERIC && hero.hasTalent(Talent.HOLY_INTUITION)
  118    				&& cursed && !cursedKnown
  119 >> 				&& Random.Int(20) < 1 + 2*hero.pointsInTalent(Talent.HOLY_INTUITION)){
  120    			cursedKnown = true;
  121    			GLog.p(Messages.get(this, "curse_detected"));
--- 247–251. sor ---
  247    			return Hero.heroDamageIntRange(min(), max());
  248    		} else {
  249 >> 			return Random.NormalIntRange(min(), max());
  250    		}
  251    	}
```

#### RNG-audit: `items/KindofMisc.java` (2 találat)

```java
--- 135–142. sor ---
  135    		} else {
  136    
  137 >> 			// 15/25% chance
  138    			if (hero.heroClass != HeroClass.CLERIC && hero.hasTalent(Talent.HOLY_INTUITION)
  139    					&& cursed && !cursedKnown
  140 >> 					&& Random.Int(20) < 1 + 2*hero.pointsInTalent(Talent.HOLY_INTUITION)){
  141    				cursedKnown = true;
  142    				GLog.p(Messages.get(this, "curse_detected"));
```

#### RNG-audit: `items/armor/Armor.java` (21 találat)

```java
--- 232–239. sor ---
  232    	public boolean doEquip( Hero hero ) {
  233    
  234 >> 		// 15/25% chance
  235    		if (hero.heroClass != HeroClass.CLERIC && hero.hasTalent(Talent.HOLY_INTUITION)
  236    				&& cursed && !cursedKnown
  237 >> 				&& Random.Int(20) < 1 + 2*hero.pointsInTalent(Talent.HOLY_INTUITION)){
  238    			cursedKnown = true;
  239    			GLog.p(Messages.get(this, "curse_detected"));
--- 463–480. sor ---
  463    			}
  464    		} else if (glyph != null) {
  465 >> 			//chance to lose harden buff is 10/20/40/80/100% when upgrading from +6/7/8/9/10
  466    			if (glyphHardened) {
  467 >> 				if (level() >= 6 && Random.Float(10) < Math.pow(2, level()-6)){
  468    					glyphHardened = false;
  469    				}
  470    
  471 >> 			//chance to remove curse is a static 33%
  472    			} else if (hasCurseGlyph()){
  473 >> 				if (Random.Int(3) == 0) inscribe(null);
  474    
  475 >> 			//otherwise chance to lose glyph is 10/20/40/80/100% when upgrading from +4/5/6/7/8
  476    			} else {
  477    
  478 >> 				//the chance from +4/5, and then +6 can be set to 0% with metamorphed runic transference
  479    				int lossChanceStart = 4;
  480    				if (Dungeon.hero != null && Dungeon.hero.heroClass != HeroClass.WARRIOR && Dungeon.hero.hasTalent(Talent.RUNIC_TRANSFERENCE)){
--- 482–486. sor ---
  482    				}
  483    
  484 >> 				if (level() >= lossChanceStart && Random.Float(10) < Math.pow(2, level()-4)) {
  485    					inscribe(null);
  486    				}
--- 657–663. sor ---
  657    		//+2: 5%  (1/20)
  658    		int n = 0;
  659 >> 		if (Random.Int(4) == 0) {
  660    			n++;
  661 >> 			if (Random.Int(5) == 0) {
  662    				n++;
  663    			}
--- 667–675. sor ---
  667    		//we use a separate RNG here so that variance due to things like parchment scrap
  668    		//does not affect levelgen
  669 >> 		Random.pushGenerator(Random.Long());
  670    
  671 >> 			//30% chance to be cursed
  672 >> 			//15% chance to be inscribed
  673 >> 			float effectRoll = Random.Float();
  674    			if (effectRoll < 0.3f * ParchmentScrap.curseChanceMultiplier()) {
  675    				inscribe(Glyph.randomCurse());
--- 679–683. sor ---
  679    			}
  680    
  681 >> 		Random.popGenerator();
  682    
  683    		return this;
--- 862–866. sor ---
  862    		@SuppressWarnings("unchecked")
  863    		public static Glyph random( Class<? extends Glyph> ... toIgnore ) {
  864 >> 			switch(Random.chances(typeChances)){
  865    				case 0: default:
  866    					return randomCommon( toIgnore );
--- 879–883. sor ---
  879    				return random();
  880    			} else {
  881 >> 				return (Glyph) Reflection.newInstance(Random.element(glyphs));
  882    			}
  883    		}
--- 890–894. sor ---
  890    				return random();
  891    			} else {
  892 >> 				return (Glyph) Reflection.newInstance(Random.element(glyphs));
  893    			}
  894    		}
--- 901–905. sor ---
  901    				return random();
  902    			} else {
  903 >> 				return (Glyph) Reflection.newInstance(Random.element(glyphs));
  904    			}
  905    		}
--- 912–916. sor ---
  912    				return random();
  913    			} else {
  914 >> 				return (Glyph) Reflection.newInstance(Random.element(glyphs));
  915    			}
  916    		}
```

#### RNG-audit: `items/armor/curses/AntiEntropy.java` (1 találat)

```java
--- 43–47. sor ---
   43    
   44    		float procChance = 1/8f * procChanceMultiplier(defender);
   45 >> 		if ( Random.Float() < procChance ) {
   46    
   47    			for (int i : PathFinder.NEIGHBOURS8){
```

#### RNG-audit: `items/armor/curses/Corrosion.java` (1 találat)

```java
--- 40–44. sor ---
   40    
   41    		float procChance = 1/10f * procChanceMultiplier(defender);
   42 >> 		if ( Random.Float() < procChance ) {
   43    			int pos = defender.pos;
   44    			for (int i : PathFinder.NEIGHBOURS9){
```

#### RNG-audit: `items/armor/curses/Displacement.java` (1 találat)

```java
--- 36–40. sor ---
   36    
   37    		float procChance = 1/20f * procChanceMultiplier(defender);
   38 >> 		if ( Random.Float() < procChance ) {
   39    			ScrollOfTeleportation.teleportChar(defender);
   40    			return 0;
```

#### RNG-audit: `items/armor/curses/Metabolism.java` (1 találat)

```java
--- 42–46. sor ---
   42    
   43    		float procChance = 1/6f * procChanceMultiplier(defender);
   44 >> 		if ( Random.Float() < procChance && defender instanceof Hero) {
   45    
   46    			//assumes using up 10% of starving, and healing of 1 hp per 10 turns;
```

#### RNG-audit: `items/armor/curses/Multiplicity.java` (3 találat)

```java
--- 55–59. sor ---
   55    
   56    		float procChance = 1/20f * procChanceMultiplier(defender);
   57 >> 		if ( Random.Float() < procChance ) {
   58    			ArrayList<Integer> spawnPoints = new ArrayList<>();
   59    
--- 68–72. sor ---
   68    
   69    				Mob m = null;
   70 >> 				if (Random.Int(2) == 0 && defender instanceof Hero){
   71    					m = new MirrorImage();
   72    					((MirrorImage)m).duplicate( (Hero)defender );
--- 124–128. sor ---
  124    
  125    					if (!spawnPoints.isEmpty()) {
  126 >> 						m.pos = Random.element(spawnPoints);
  127    						GameScene.add(m);
  128    						ScrollOfTeleportation.appear(m, m.pos);
```

#### RNG-audit: `items/armor/curses/Overgrowth.java` (1 találat)

```java
--- 41–45. sor ---
   41    
   42    		float procChance = 1/20f * procChanceMultiplier(defender);
   43 >> 		if ( Random.Float() < procChance ) {
   44    
   45    			Plant p = ((Plant.Seed) Generator.randomUsingDefaults(Generator.Category.SEED)).couch(defender.pos, null);
```

#### RNG-audit: `items/armor/curses/Stench.java` (1 találat)

```java
--- 38–42. sor ---
   38    
   39    		float procChance = 1/8f * procChanceMultiplier(defender);
   40 >> 		if ( Random.Float() < procChance ) {
   41    
   42    			GameScene.add( Blob.seed( defender.pos, 250, ToxicGas.class ) );
```

#### RNG-audit: `items/armor/glyphs/Affection.java` (1 találat)

```java
--- 45–49. sor ---
   45    		// lvl 2 ~ 23%
   46    		float procChance = (level+3f)/(level+20f) * procChanceMultiplier(defender);
   47 >> 		if (Random.Float() < procChance) {
   48    
   49    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/armor/glyphs/AntiMagic.java` (1 találat)

```java
--- 144–148. sor ---
  144    			return 0;
  145    		} else {
  146 >> 			return Random.NormalIntRange(
  147    					Math.round(level * genericProcChanceMultiplier(owner)),
  148    					Math.round((3 + (level * 1.5f)) * genericProcChanceMultiplier(owner)));
```

#### RNG-audit: `items/armor/glyphs/Entanglement.java` (1 találat)

```java
--- 45–49. sor ---
   45    		float procChance = 1/4f * procChanceMultiplier(defender);
   46    
   47 >> 		if (Random.Float() < procChance) {
   48    
   49    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/armor/glyphs/Flow.java` (1 találat)

```java
--- 44–48. sor ---
   44    		} else {
   45    			if (owner.sprite != null){
   46 >> 				int particles = 2 + (int) Random.Float(1+level/2f);
   47    				owner.sprite.emitter().startDelayed(Speck.factory(Speck.BLUE_LIGHT), 0.02f, particles, 0.05f);
   48    			}
```

#### RNG-audit: `items/armor/glyphs/Potential.java` (1 találat)

```java
--- 44–48. sor ---
   44    		// lvl 2 - 37.5%
   45    		float procChance = (level+1f)/(level+6f) * procChanceMultiplier(defender);
   46 >> 		if (Random.Float() < procChance && defender instanceof Hero) {
   47    
   48    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/armor/glyphs/Repulsion.java` (1 találat)

```java
--- 43–47. sor ---
   43    		// lvl 2 - 43%
   44    		float procChance = (level+1f)/(level+5f) * procChanceMultiplier(defender);
   45 >> 		if (Dungeon.level.adjacent(attacker.pos, defender.pos) && Random.Float() < procChance){
   46    
   47    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/armor/glyphs/Stone.java` (1 találat)

```java
--- 90–94. sor ---
   90    		}
   91    
   92 >> 		//75% of dodge chance is applied as damage reduction
   93    		// we clamp in case accuracy or evasion were negative
   94    		hitChance = GameMath.gate(0.25f, (1f + 3f*hitChance)/4f, 1f);
```

#### RNG-audit: `items/armor/glyphs/Swiftness.java` (1 találat)

```java
--- 59–63. sor ---
   59    		} else {
   60    			if (owner.sprite != null){
   61 >> 				int particles = 1 + (int)Random.Float(1+level/5f);
   62    				owner.sprite.emitter().startDelayed(Speck.factory(Speck.YELLOW_LIGHT), 0.02f, particles, 0.05f);
   63    			}
```

#### RNG-audit: `items/armor/glyphs/Thorns.java` (1 találat)

```java
--- 42–46. sor ---
   42    		// lvl 2 - 28.5%
   43    		float procChance = (level+2f)/(level+12f) * procChanceMultiplier(defender);
   44 >> 		if ( attacker.alignment != defender.alignment && Random.Float() < procChance ) {
   45    
   46    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/artifacts/Artifact.java` (4 találat)

```java
--- 165–170. sor ---
  165    				&& Dungeon.hero.heroClass != HeroClass.CLERIC
  166    				&& Dungeon.hero.hasTalent(Talent.SUNRAY)){
  167 >> 			// 15/25% chance
  168 >> 			if (Random.Int(20) < 1 + 2*Dungeon.hero.pointsInTalent(Talent.SUNRAY)){
  169    				Buff.prolong(target, Blindness.class, 4f);
  170    			}
--- 219–224. sor ---
  219    		//always +0
  220    
  221 >> 		//30% chance to be cursed
  222 >> 		if (Random.Float() < 0.3f) {
  223    			cursed = true;
  224    		}
```

#### RNG-audit: `items/artifacts/CapeOfThorns.java` (1 találat)

```java
--- 102–106. sor ---
  102    
  103    			if (cooldown != 0){
  104 >> 				int deflected = Random.NormalIntRange(0, damage);
  105    				damage -= deflected;
  106    
```

#### RNG-audit: `items/artifacts/ChaliceOfBlood.java` (2 találat)

```java
--- 124–128. sor ---
  124    
  125    	private void prick(Hero hero){
  126 >> 		int damage = Random.NormalIntRange(minPrickDmg(), maxPrickDmg());
  127    
  128    		//need to process on-hit effects manually
--- 198–202. sor ---
  198    		float heal = 5f/healDelay;
  199    		//effectively 0.5/1/1.5/2/2.5 HP per turn at +0/+6/+8/+9/+10
  200 >> 		if (Random.Float() < heal%1){
  201    			heal++;
  202    		}
```

#### RNG-audit: `items/artifacts/DriedRose.java` (20 találat)

```java
--- 169–173. sor ---
  169    					ghost = new GhostHero( this );
  170    					ghostID = ghost.id();
  171 >> 					ghost.pos = Random.element(spawnPoints);
  172    
  173    					GameScene.add(ghost, 1f);
--- 445–449. sor ---
  445    					}
  446    				}
  447 >> 			} else if (cursed && Random.Int(100) == 0) {
  448    
  449    				ArrayList<Integer> spawnPoints = new ArrayList<>();
--- 457–461. sor ---
  457    
  458    				if (spawnPoints.size() > 0) {
  459 >> 					Wraith.spawnAt(Random.element(spawnPoints), Wraith.class);
  460    					Sample.INSTANCE.play(Assets.Sounds.CURSED);
  461    				}
--- 566–570. sor ---
  566    		@Override
  567    		public void defendPos(int cell) {
  568 >> 			yell(Messages.get(this, "directed_position_" + Random.IntRange(1, 5)));
  569    			super.defendPos(cell);
  570    		}
--- 572–576. sor ---
  572    		@Override
  573    		public void followHero() {
  574 >> 			yell(Messages.get(this, "directed_follow_" + Random.IntRange(1, 5)));
  575    			super.followHero();
  576    		}
--- 578–582. sor ---
  578    		@Override
  579    		public void targetChar(Char ch) {
  580 >> 			yell(Messages.get(this, "directed_attack_" + Random.IntRange(1, 5)));
  581    			super.targetChar(ch);
  582    		}
--- 657–661. sor ---
  657    				dmg += weapon().damageRoll(this);
  658    			} else {
  659 >> 				dmg += Random.NormalIntRange(0, 5);
  660    			}
  661    
--- 723–730. sor ---
  723    			int dr = super.drRoll();
  724    			if (armor() != null){
  725 >> 				dr += Random.NormalIntRange( armor().DRMin(), armor().DRMax());
  726    			}
  727    			if (weapon() != null){
  728 >> 				dr += Random.NormalIntRange( 0, weapon().defenseFactor( this ));
  729    			}
  730    			return dr;
--- 778–782. sor ---
  778    		public void sayAppeared(){
  779    			if (Dungeon.hero.buff(AscensionChallenge.class) != null){
  780 >> 				yell( Messages.get( this, "dialogue_ascension_" + Random.IntRange(1, 6) ));
  781    
  782    			} else {
--- 785–789. sor ---
  785    
  786    				//only some lines are said on the first floor of a depth
  787 >> 				int variant = Dungeon.depth % 5 == 1 ? Random.IntRange(1, 3) : Random.IntRange(1, 6);
  788    
  789    				switch (depth) {
--- 816–832. sor ---
  816    			switch(depth){
  817    				case 0:
  818 >> 					yell( Messages.get( this, "seen_goo_" + Random.IntRange(1, 3) ));
  819    					break;
  820    				case 1:
  821 >> 					yell( Messages.get( this, "seen_tengu_" + Random.IntRange(1, 3) ));
  822    					break;
  823    				case 2:
  824 >> 					yell( Messages.get( this, "seen_dm300_" + Random.IntRange(1, 3) ));
  825    					break;
  826    				case 3:
  827 >> 					yell( Messages.get( this, "seen_king_" + Random.IntRange(1, 3) ));
  828    					break;
  829    				case 4: default:
  830 >> 					yell( Messages.get( this, "seen_yog_" + Random.IntRange(1, 3) ));
  831    					break;
  832    			}
--- 836–842. sor ---
  836    		public void sayDefeated(){
  837    			if (BossHealthBar.isAssigned()){
  838 >> 				yell( Messages.get( this, "defeated_by_boss_" + Random.IntRange(1, 3) ));
  839    			} else {
  840 >> 				yell( Messages.get( this, "defeated_by_enemy_" + Random.IntRange(1, 3) ));
  841    			}
  842    			Sample.INSTANCE.play( Assets.Sounds.GHOST );
--- 844–848. sor ---
  844    
  845    		public void sayHeroKilled(){
  846 >> 			yell( Messages.get( this, "player_killed_" + Random.IntRange(1, 3) ));
  847    			GLog.newLine();
  848    			Sample.INSTANCE.play( Assets.Sounds.GHOST );
--- 850–854. sor ---
  850    
  851    		public void sayAnhk(){
  852 >> 			yell( Messages.get( this, "blessed_ankh_" + Random.IntRange(1, 3) ));
  853    			Sample.INSTANCE.play( Assets.Sounds.GHOST );
  854    		}
```

#### RNG-audit: `items/artifacts/EtherealChains.java` (1 találat)

```java
--- 326–330. sor ---
  326    				chargeGain *= RingOfEnergy.artifactChargeMultiplier(target);
  327    				partialCharge += chargeGain;
  328 >> 			} else if (cursed && Random.Int(100) == 0){
  329    				Buff.prolong( target, Cripple.class, 10f);
  330    			}
```

#### RNG-audit: `items/artifacts/MasterThievesArmband.java` (3 találat)

```java
--- 158–162. sor ---
  158    							if (lootChance == 0){
  159    								GLog.w(Messages.get(MasterThievesArmband.class, "no_steal"));
  160 >> 							} else if (Random.Float() <= lootChance){
  161    								Item loot = ((Mob) ch).createLoot();
  162    								if (Challenges.isItemBlocked(loot)){
--- 263–267. sor ---
  263    		@Override
  264    		public boolean act() {
  265 >> 			if (cursed && Dungeon.gold > 0 && Random.Int(5) == 0){
  266    				Dungeon.gold--;
  267    				updateQuickslot();
--- 299–303. sor ---
  299    			int chargesUsed = chargesToUse(item);
  300    			float stealChance = stealChance(item);
  301 >> 			if (Random.Float() > stealChance){
  302    				return false;
  303    			} else {
```

#### RNG-audit: `items/artifacts/SandalsOfNature.java` (1 találat)

```java
--- 352–356. sor ---
  352    					plant.activate(Actor.findChar(cell));
  353    					Sample.INSTANCE.play(Assets.Sounds.PLANT);
  354 >> 					Sample.INSTANCE.playDelayed(Assets.Sounds.TRAMPLE, 0.25f, 1, Random.Float( 0.96f, 1.05f ) );
  355    
  356    					if (Actor.findChar(cell) != null){
```

#### RNG-audit: `items/artifacts/SkeletonKey.java` (1 találat)

```java
--- 270–274. sor ---
  270    										Heap heap = Dungeon.level.heaps.get(target);
  271    										while (!heap.isEmpty()) {
  272 >> 											Dungeon.level.drop(heap.pickUp(), Random.element(candidates)).sprite.drop(target);
  273    										}
  274    									}
```

#### RNG-audit: `items/artifacts/TimekeepersHourglass.java` (1 találat)

```java
--- 271–275. sor ---
  271    					}
  272    				}
  273 >> 			} else if (cursed && Random.Int(10) == 0)
  274    				((Hero) target).spend( TICK );
  275    
```

#### RNG-audit: `items/artifacts/UnstableSpellbook.java` (5 találat)

```java
--- 92–103. sor ---
   92    
   93    		Class<?>[] scrollClasses = Generator.Category.SCROLL.classes;
   94 >> 		float[] probs = Generator.Category.SCROLL.defaultProbsTotal.clone(); //array of primitives, clone gives deep copy.
   95 >> 		int i = Random.chances(probs);
   96    
   97    		while (i != -1){
   98    			scrolls.add(scrollClasses[i]);
   99 >> 			probs[i] = 0;
  100    
  101 >> 			i = Random.chances(probs);
  102    		}
  103    		scrolls.remove(ScrollOfTransmutation.class);
--- 148–152. sor ---
  148    				||((scroll instanceof ScrollOfIdentify ||
  149    				scroll instanceof ScrollOfRemoveCurse ||
  150 >> 				scroll instanceof ScrollOfMagicMapping) && Random.Int(2) == 0)
  151    				//cannot roll transmutation
  152    				|| (scroll instanceof ScrollOfTransmutation));
```

#### RNG-audit: `items/bombs/ArcaneBomb.java` (1 találat)

```java
--- 84–88. sor ---
   84    		for (Char ch : affected){
   85    			//pierces armor, and damage in 5x5 instead of 3x3
   86 >> 			int damage = Math.round(Random.NormalIntRange( 4 + Dungeon.scalingDepth(), 12 + 3*Dungeon.scalingDepth() ));
   87    			ch.damage(damage, this);
   88    			if (ch == Dungeon.hero && !ch.isAlive()){
```

#### RNG-audit: `items/bombs/Bomb.java` (2 találat)

```java
--- 194–198. sor ---
  194    				}
  195    
  196 >> 				int dmg = Random.NormalIntRange(4 + Dungeon.scalingDepth(), 12 + 3*Dungeon.scalingDepth());
  197    				dmg -= ch.drRoll();
  198    
--- 228–232. sor ---
  228    	@Override
  229    	public Item random() {
  230 >> 		switch(Random.Int( 4 )){
  231    			case 0:
  232    				return new DoubleBomb();
```

#### RNG-audit: `items/bombs/FlashBangBomb.java` (1 találat)

```java
--- 71–75. sor ---
   71    		for (Char ch : affected){
   72    			//25% bonus damage and 10 turns of stun
   73 >> 			int damage = Math.round(Random.NormalIntRange(4 + Dungeon.scalingDepth(), 12 + 3*Dungeon.scalingDepth()) / 4f);
   74    			ch.damage(damage, new Electricity());
   75    			if (ch.isAlive()) Buff.prolong(ch, Paralysis.class, Paralysis.DURATION);
```

#### RNG-audit: `items/bombs/HolyBomb.java` (1 találat)

```java
--- 74–78. sor ---
   74    
   75    				//bomb deals an additional 50% damage to unholy enemies
   76 >> 				int damage = Math.round(Random.NormalIntRange( Dungeon.scalingDepth()+4, 12 + 3*Dungeon.scalingDepth() ) * 0.5f);
   77    				ch.damage(damage, new HolyDamage());
   78    			}
```

#### RNG-audit: `items/bombs/RegrowthBomb.java` (4 találat)

```java
--- 88–95. sor ---
   88    		}
   89    
   90 >> 		int plants = Random.chances(new float[]{0, 0, 2, 1});
   91    
   92    		for (int i = 0; i < plants; i++) {
   93 >> 			Integer plantPos = Random.element(plantCandidates);
   94    			if (plantPos != null) {
   95    				Dungeon.level.plant((Plant.Seed) Generator.randomUsingDefaults(Generator.Category.SEED), plantPos);
--- 98–105. sor ---
   98    		}
   99    
  100 >> 		Integer plantPos = Random.element(plantCandidates);
  101    		if (plantPos != null){
  102    			Plant.Seed plant;
  103 >> 			switch (Random.chances(new float[]{0, 6, 3, 1})){
  104    				case 1: default:
  105    					plant = new WandOfRegrowth.Dewcatcher.Seed();
```

#### RNG-audit: `items/bombs/ShrapnelBomb.java` (1 találat)

```java
--- 74–78. sor ---
   74    		for (Char ch : affected){
   75    			//regular bomb damage over an FOV up to 8-range
   76 >> 			int damage = Random.NormalIntRange( 4 + Dungeon.scalingDepth(), 12 + 3*Dungeon.scalingDepth() );
   77    			damage -= ch.drRoll();
   78    			ch.damage(damage, this);
```

#### RNG-audit: `items/food/FrozenCarpaccio.java` (1 találat)

```java
--- 53–57. sor ---
   53    
   54    	public static void effect(Hero hero){
   55 >> 		switch (Random.Int( 5 )) {
   56    			case 0:
   57    				GLog.i( Messages.get(FrozenCarpaccio.class, "invis") );
```

#### RNG-audit: `items/food/MysteryMeat.java` (1 találat)

```java
--- 53–57. sor ---
   53    
   54    	public static void effect(Hero hero){
   55 >> 		switch (Random.Int( 5 )) {
   56    			case 0:
   57    				GLog.w( Messages.get(MysteryMeat.class, "hot") );
```

#### RNG-audit: `items/potions/Potion.java` (7 találat)

```java
--- 139–143. sor ---
  139    	//affects how strongly on-potion talents trigger from this potion
  140    	protected float talentFactor = 1;
  141 >> 	//the chance (0-1) of whether on-potion talents trigger from this potion
  142    	protected float talentChance = 1;
  143    
--- 299–303. sor ---
  299    		if (!anonymous) {
  300    			Catalog.countUse(getClass());
  301 >> 			if (Random.Float() < talentChance) {
  302    				Talent.onPotionUsed(curUser, curUser.pos, talentFactor);
  303    			}
--- 321–325. sor ---
  321    			if (!anonymous) {
  322    				Catalog.countUse(getClass());
  323 >> 				if (Random.Float() < talentChance) {
  324    					Talent.onPotionUsed(curUser, cell, talentFactor);
  325    				}
--- 521–531. sor ---
  521    			Potion result;
  522    
  523 >> 			if ( (seeds.size() == 2 && Random.Int(4) == 0)
  524 >> 					|| (seeds.size() == 3 && Random.Int(2) == 0)) {
  525    
  526    				result = (Potion) Generator.randomUsingDefaults( Generator.Category.POTION );
  527    
  528    			} else {
  529 >> 				result = Reflection.newInstance(types.get(Random.element(ingredients).getClass()));
  530    
  531    			}
--- 536–540. sor ---
  536    
  537    			while (result instanceof PotionOfHealing
  538 >> 					&& Random.Int(10) < Dungeon.LimitedDrops.COOKING_HP.count) {
  539    
  540    				result = (Potion) Generator.randomUsingDefaults(Generator.Category.POTION);
```

#### RNG-audit: `items/potions/brews/UnstableBrew.java` (4 találat)

```java
--- 87–95. sor ---
   87    		}
   88    
   89 >> 		Potion p = Reflection.newInstance(Random.chances(potionChances));
   90    
   91    		//reroll the potion if it wasn't a good potion to drink
   92    		while (mustThrowPots.contains(p.getClass())){
   93 >> 			p = Reflection.newInstance(Random.chances(potionChances));
   94    		}
   95    
--- 104–112. sor ---
  104    	@Override
  105    	public void shatter(int cell) {
  106 >> 		Potion p = Reflection.newInstance(Random.chances(potionChances));
  107    
  108    		//reroll the potion if it wasn't a good potion to throw
  109    		while (!mustThrowPots.contains(p.getClass()) && !canThrowPots.contains(p.getClass())){
  110 >> 			p = Reflection.newInstance(Random.chances(potionChances));
  111    		}
  112    
```

#### RNG-audit: `items/potions/elixirs/ElixirOfAquaticRejuvenation.java` (1 találat)

```java
--- 80–84. sor ---
   80    				float healAmt = GameMath.gate( 1, target.HT/50f, left );
   81    				healAmt = Math.min(healAmt, target.HT - target.HP);
   82 >> 				if (Random.Float() < (healAmt % 1)){
   83    					healAmt = (float)Math.ceil(healAmt);
   84    				} else {
```

#### RNG-audit: `items/potions/exotic/PotionOfDivineInspiration.java` (1 találat)

```java
--- 138–142. sor ---
  138    					if (!anonymous) {
  139    						Catalog.countUse(PotionOfDivineInspiration.class);
  140 >> 						if (Random.Float() < talentChance) {
  141    							Talent.onPotionUsed(curUser, curUser.pos, talentFactor);
  142    						}
```

#### RNG-audit: `items/potions/exotic/PotionOfDragonsBreath.java` (1 találat)

```java
--- 203–207. sor ---
  203    										if (!anonymous) {
  204    											Catalog.countUse(PotionOfDragonsBreath.class);
  205 >> 											if (Random.Float() < talentChance) {
  206    												Talent.onPotionUsed(curUser, curUser.pos, talentFactor);
  207    											}
```

#### RNG-audit: `items/potions/exotic/PotionOfMastery.java` (1 találat)

```java
--- 125–129. sor ---
  125    				if (!anonymous) {
  126    					Catalog.countUse(PotionOfMastery.class);
  127 >> 					if (Random.Float() < talentChance) {
  128    						Talent.onPotionUsed(curUser, curUser.pos, talentFactor);
  129    					}
```

#### RNG-audit: `items/quest/CeremonialCandle.java` (1 találat)

```java
--- 179–183. sor ---
  179    				}
  180    				if (candidates.size() > 0) {
  181 >> 					elemental.pos = Random.element( candidates );
  182    				} else {
  183    					elemental.pos = ritualPos;
```

#### RNG-audit: `items/quest/CorpseDust.java` (2 találat)

```java
--- 116–120. sor ---
  116    			//note that logic for summoning wraiths kind of has an odd, undocumented balance history:
  117    			//v0.3.1-v0.6.5: wraith every 1/4/9/16/25/25... turns, basically guaranteed
  118 >> 			//v0.7.0-v2.1.4: bugged, same rate as above but high (often >50%) chance that spawning fails. failed spawning resets delay!
  119    			//v2.2.0+: fixed bug, increased summon delay cap to counteract a bit, wraiths also now have to spawn at a slight distance
  120    			int powerNeeded = Math.min(49, wraiths*wraiths);
--- 133–137. sor ---
  133    				}
  134    				if (!candidates.isEmpty()){
  135 >> 					Wraith.spawnAt(Random.element(candidates), DustWraith.class);
  136    					Sample.INSTANCE.play(Assets.Sounds.CURSED);
  137    					spawnPower -= powerNeeded;
```

#### RNG-audit: `items/remains/BowFragment.java` (1 találat)

```java
--- 49–53. sor ---
   49    			grassCells.add(hero.pos+i);
   50    		}
   51 >> 		Random.shuffle(grassCells);
   52    		for (int grassCell : grassCells){
   53    			if (Dungeon.level.map[grassCell] == Terrain.EMPTY ||
```

#### RNG-audit: `items/rings/Ring.java` (5 találat)

```java
--- 229–233. sor ---
  229    		super.upgrade();
  230    
  231 >> 		if (Random.Int(3) == 0) {
  232    			cursed = false;
  233    		}
--- 262–268. sor ---
  262    		//+2: 6.67%  (1/15)
  263    		int n = 0;
  264 >> 		if (Random.Int(3) == 0) {
  265    			n++;
  266 >> 			if (Random.Int(5) == 0){
  267    				n++;
  268    			}
--- 270–275. sor ---
  270    		level(n);
  271    
  272 >> 		//30% chance to be cursed
  273 >> 		if (Random.Float() < 0.3f) {
  274    			cursed = true;
  275    		}
```

#### RNG-audit: `items/rings/RingOfWealth.java` (17 találat)

```java
--- 117–121. sor ---
  117    		if (triesToDrop == null){
  118    			triesToDrop = Buff.affect(target, TriesToDropTracker.class);
  119 >> 			triesToDrop.countUp( Random.NormalIntRange(0, 20) );
  120    		}
  121    
--- 123–127. sor ---
  123    		if (dropsToEquip == null){
  124    			dropsToEquip = Buff.affect(target, DropsToEquipTracker.class);
  125 >> 			dropsToEquip.countUp( Random.NormalIntRange(5, 10) );
  126    		}
  127    
--- 150–154. sor ---
  150    				} while (Challenges.isItemBlocked(i));
  151    				drops.add(i);
  152 >> 				dropsToEquip.countUp(Random.NormalIntRange(5, 10));
  153    			} else {
  154    				Item i;
--- 159–163. sor ---
  159    				dropsToEquip.countDown(1);
  160    			}
  161 >> 			triesToDrop.countUp( Random.NormalIntRange(0, 20) );
  162    		}
  163    
--- 192–205. sor ---
  192    
  193    	public static Item genConsumableDrop(int level) {
  194 >> 		float roll = Random.Float();
  195 >> 		//60% chance - 4% per level. Starting from +15: 0%
  196    		if (roll < (0.6f - 0.04f * level)) {
  197    			latestDropTier = 1;
  198    			return genLowValueConsumable();
  199 >> 		//30% chance + 2% per level. Starting from +15: 60%-2%*(lvl-15)
  200    		} else if (roll < (0.9f - 0.02f * level)) {
  201    			latestDropTier = 2;
  202    			return genMidValueConsumable();
  203 >> 		//10% chance + 2% per level. Starting from +15: 40%+2%*(lvl-15)
  204    		} else {
  205    			latestDropTier = 3;
--- 209–213. sor ---
  209    
  210    	private static Item genLowValueConsumable(){
  211 >> 		switch (Random.Int(4)){
  212    			case 0: default:
  213    				Item i = new Gold().random();
--- 223–227. sor ---
  223    
  224    	private static Item genMidValueConsumable(){
  225 >> 		switch (Random.Int(6)){
  226    			case 0: default:
  227    				Item i = genLowValueConsumable();
--- 242–246. sor ---
  242    				}
  243    			case 3:
  244 >> 				return Random.Int(2) == 0 ? new UnstableBrew() : new UnstableSpell();
  245    			case 4:
  246    				return new Bomb();
--- 251–255. sor ---
  251    
  252    	private static Item genHighValueConsumable(){
  253 >> 		switch (Random.Int(4)){
  254    			case 0: default:
  255    				Item i = genMidValueConsumable();
--- 262–268. sor ---
  262    				return new StoneOfEnchantment();
  263    			case 2:
  264 >> 				return Random.Float() < ExoticCrystals.consumableExoticChance() ? new PotionOfDivineInspiration() : new PotionOfExperience();
  265    			case 3:
  266 >> 				return Random.Float() < ExoticCrystals.consumableExoticChance() ? new ScrollOfMetamorphosis() : new ScrollOfTransmutation();
  267    		}
  268    	}
--- 272–279. sor ---
  272    		//each upgrade increases depth used for calculating drops by 1
  273    		int floorset = (Dungeon.depth + level)/5;
  274 >> 		switch (Random.Int(5)){
  275    			default: case 0: case 1:
  276    				Weapon w = Generator.randomWeapon(floorset, true);
  277 >> 				if (!w.hasGoodEnchant() && Random.Int(10) < level)      w.enchant();
  278    				else if (w.hasCurseEnchant())                           w.enchant(null);
  279    				result = w;
--- 281–285. sor ---
  281    			case 2:
  282    				Armor a = Generator.randomArmor(floorset);
  283 >> 				if (!a.hasGoodGlyph() && Random.Int(10) < level)        a.inscribe();
  284    				else if (a.hasCurseGlyph())                             a.inscribe(null);
  285    				result = a;
```

#### RNG-audit: `items/scrolls/Scroll.java` (2 találat)

```java
--- 94–98. sor ---
   94    	//affects how strongly on-scroll talents trigger from this scroll
   95    	public float talentFactor = 1;
   96 >> 	//the chance (0-1) of whether on-scroll talents trigger from this potion
   97    	public float talentChance = 1;
   98    
--- 203–207. sor ---
  203    			Catalog.countUse(getClass());
  204    		}
  205 >> 		if (Random.Float() < talentChance) {
  206    			Talent.onScrollUsed(curUser, curUser.pos, talentFactor, getClass());
  207    		}
```

#### RNG-audit: `items/scrolls/ScrollOfMirrorImage.java` (1 találat)

```java
--- 78–82. sor ---
   78    		int spawned = 0;
   79    		while (nImages > 0 && respawnPoints.size() > 0) {
   80 >> 			int index = Random.index( respawnPoints );
   81    
   82    			MirrorImage mob = new MirrorImage();
```

#### RNG-audit: `items/scrolls/ScrollOfTeleportation.java` (4 találat)

```java
--- 175–179. sor ---
  175    			return teleportChar( hero );
  176    		} else {
  177 >> 			int pos = Random.element(candidates);
  178    			boolean secretDoor = false;
  179    			int doorPos = -1;
--- 249–257. sor ---
  249    
  250    		if (!notSeenValid.isEmpty()){
  251 >> 			pos = Random.element(notSeenValid);
  252    		} else if (!notVisibleValid.isEmpty()){
  253 >> 			pos = Random.element(notVisibleValid);
  254    		} else if (!visibleValid.isEmpty()){
  255 >> 			pos = Random.element(visibleValid);
  256    		} else {
  257    			GLog.w( Messages.get(ScrollOfTeleportation.class, "no_tele") );
```

#### RNG-audit: `items/scrolls/exotic/ScrollOfDivination.java` (12 találat)

```java
--- 68–85. sor ---
   68    
   69    		float[] baseProbs = new float[]{3, 3, 3};
   70 >> 		float[] probs = baseProbs.clone();
   71    
   72    		while (left > 0 && total > 0) {
   73 >> 			switch (Random.chances(probs)) {
   74    				default:
   75 >> 					probs = baseProbs.clone();
   76    					continue;
   77    				case 0:
   78    					if (potions.isEmpty()) {
   79 >> 						probs[0] = 0;
   80    						continue;
   81    					}
   82 >> 					probs[0]--;
   83 >> 					Potion p = Reflection.newInstance(Random.element(potions));
   84    					p.identify();
   85    					IDed.add(p);
--- 88–96. sor ---
   88    				case 1:
   89    					if (scrolls.isEmpty()) {
   90 >> 						probs[1] = 0;
   91    						continue;
   92    					}
   93 >> 					probs[1]--;
   94 >> 					Scroll s = Reflection.newInstance(Random.element(scrolls));
   95    					s.identify();
   96    					IDed.add(s);
--- 99–107. sor ---
   99    				case 2:
  100    					if (rings.isEmpty()) {
  101 >> 						probs[2] = 0;
  102    						continue;
  103    					}
  104 >> 					probs[2]--;
  105 >> 					Ring r = Reflection.newInstance(Random.element(rings));
  106    					r.setKnown();
  107    					IDed.add(r);
```

#### RNG-audit: `items/scrolls/exotic/ScrollOfMetamorphosis.java` (1 találat)

```java
--- 229–233. sor ---
  229    				}
  230    				if (!replacingIsInSet && !clsTalentsAtTier.isEmpty()) {
  231 >> 					options.put(Random.element(clsTalentsAtTier), Dungeon.hero.pointsInTalent(replacing));
  232    				}
  233    			}
```

#### RNG-audit: `items/spells/Alchemize.java` (1 találat)

```java
--- 298–302. sor ---
  298    			}
  299    			Catalog.countUse(getClass());
  300 >> 			if (curItem instanceof Alchemize && Random.Float() < ((Alchemize)curItem).talentChance){
  301    				Talent.onScrollUsed(curUser, curUser.pos, ((Alchemize) curItem).talentFactor, curItem.getClass());
  302    			}
```

#### RNG-audit: `items/spells/BeaconOfReturning.java` (2 találat)

```java
--- 169–173. sor ---
  169    					}
  170    				}
  171 >> 				Random.shuffle(candidates);
  172    
  173    				if (!candidates.isEmpty()){
--- 218–222. sor ---
  218    		detach(hero.belongings.backpack);
  219    		Catalog.countUse(getClass());
  220 >> 		if (Random.Float() < talentChance){
  221    			Talent.onScrollUsed(curUser, curUser.pos, talentFactor, getClass());
  222    		}
```

#### RNG-audit: `items/spells/InventorySpell.java` (1 találat)

```java
--- 98–102. sor ---
   98    
   99    					Catalog.countUse(curItem.getClass());
  100 >> 					if (Random.Float() < ((Spell) curItem).talentChance) {
  101    						Talent.onScrollUsed(curUser, curUser.pos, ((Spell) curItem).talentFactor, curItem.getClass());
  102    					}
```

#### RNG-audit: `items/spells/MagicalInfusion.java` (1 találat)

```java
--- 84–88. sor ---
   84    
   85    		Catalog.countUse(curItem.getClass());
   86 >> 		if (Random.Float() < ((Spell) curItem).talentChance) {
   87    			Talent.onScrollUsed(curUser, curUser.pos, ((Spell) curItem).talentFactor, getClass());
   88    		}
```

#### RNG-audit: `items/spells/Spell.java` (1 találat)

```java
--- 37–41. sor ---
   37    	//affects how strongly on-scroll talents trigger from this scroll
   38    	protected float talentFactor = 1;
   39 >> 	//the chance (0-1) of whether on-scroll talents trigger from this potion
   40    	protected float talentChance = 1;
   41    
```

#### RNG-audit: `items/spells/SummonElemental.java` (3 találat)

```java
--- 104–108. sor ---
  104    			for (Char ch : Actor.chars()){
  105    				if (ch instanceof Elemental && ch.buff(InvisAlly.class) != null){
  106 >> 					ScrollOfTeleportation.appear( ch, Random.element(spawnPoints) );
  107    					((Elemental) ch).state = ((Elemental) ch).HUNTING;
  108    					curUser.spendAndNext(Actor.TICK);
--- 116–120. sor ---
  116    			elemental.setSummonedALly();
  117    			elemental.HP = elemental.HT;
  118 >> 			ScrollOfTeleportation.appear( elemental, Random.element(spawnPoints) );
  119    			Invisibility.dispel(curUser);
  120    			curUser.sprite.operate(curUser.pos);
--- 123–127. sor ---
  123    			detach(Dungeon.hero.belongings.backpack);
  124    			Catalog.countUse(getClass());
  125 >> 			if (Random.Float() < talentChance){
  126    				Talent.onScrollUsed(curUser, curUser.pos, talentFactor, getClass());
  127    			}
```

#### RNG-audit: `items/spells/TargetedSpell.java` (1 találat)

```java
--- 64–68. sor ---
   64    		curUser.spendAndNext( timeToCast() );
   65    		Catalog.countUse(getClass());
   66 >> 		if (Random.Float() < talentChance){
   67    			Talent.onScrollUsed(curUser, curUser.pos, talentFactor, getClass());
   68    		}
```

#### RNG-audit: `items/spells/UnstableSpell.java` (3 találat)

```java
--- 96–109. sor ---
   96    		updateQuickslot();
   97    
   98 >> 		Scroll s = Reflection.newInstance(Random.chances(scrollChances));
   99    
  100    		//reroll the scroll until it is relevant for the situation (whether there are visible enemies)
  101    		if (hero.visibleEnemies() == 0){
  102    			while (!nonCombatScrolls.contains(s.getClass())){
  103 >> 				s = Reflection.newInstance(Random.chances(scrollChances));
  104    			}
  105    		} else {
  106    			while (!combatScrolls.contains(s.getClass())){
  107 >> 				s = Reflection.newInstance(Random.chances(scrollChances));
  108    			}
  109    		}
```

#### RNG-audit: `items/trinkets/ChaoticCenser.java` (9 találat)

```java
--- 99–106. sor ---
   99    
  100    			if (avgTurns == -1){
  101 >> 				spend(Random.NormalIntRange(1, 5));
  102    				return true;
  103    			} else if (left > avgTurns*1.2f){
  104 >> 				left = Random.IntRange((int) (avgTurns*0.833f), (int) (avgTurns*1.2f));
  105    			}
  106    
--- 118–122. sor ---
  118    							Sample.INSTANCE.play(Assets.Sounds.GAS, 0.5f);
  119    							Dungeon.hero.interrupt();
  120 >> 							left += Random.IntRange((int) (avgTurns * 0.9f), (int) (avgTurns * 1.1f));
  121    						}
  122    					}
--- 126–130. sor ---
  126    
  127    			//buff ticks an average of every 3 turns
  128 >> 			int delay = Random.NormalIntRange(1, 3);
  129    			spend(delay);
  130    			left = (int)Math.max(left-delay, -avgTurns/3f);
--- 159–175. sor ---
  159    		Class<?extends Blob> gasToSpawn;
  160    		float gasQuantity;
  161 >> 		switch (Random.chances(GAS_CAT_CHANCES[level])){
  162    			case 0: default:
  163    				do {
  164 >> 					gasToSpawn = Random.element(COMMON_GASSES.keySet());
  165    				} while (!Regeneration.regenOn() && gasToSpawn == Regrowth.class);
  166    				gasQuantity = COMMON_GASSES.get(gasToSpawn);
  167    				break;
  168    			case 1:
  169 >> 				gasToSpawn = Random.element(UNCOMMON_GASSES.keySet());
  170    				gasQuantity = UNCOMMON_GASSES.get(gasToSpawn);
  171    				break;
  172    			case 2:
  173 >> 				gasToSpawn = Random.element(RARE_GASSES.keySet());
  174    				gasQuantity = RARE_GASSES.get(gasToSpawn);
  175    				break;
--- 218–222. sor ---
  218    
  219    		if (!candidateCells.isEmpty()) {
  220 >> 			Integer targetCell = Random.chances(candidateCells);
  221    			if (targetCell != null) {
  222    				Buff.affect(Dungeon.hero, GasSpewer.class, Dungeon.hero.cooldown()).set(targetCell, gasToSpawn, (int)gasQuantity);
```

#### RNG-audit: `items/trinkets/MossyClump.java` (3 találat)

```java
--- 75–79. sor ---
   75    		}
   76    		if (clump.levelFeels.isEmpty()){
   77 >> 			Random.pushGenerator(Dungeon.seed+1);
   78    				clump.levelFeels.add(true);
   79    				clump.levelFeels.add(true);
--- 83–90. sor ---
   83    				clump.levelFeels.add(false);
   84    				for (int i = 0; i <= clump.shuffles; i++) {
   85 >> 					Random.shuffle(clump.levelFeels);
   86    				}
   87    				clump.shuffles++;
   88 >> 			Random.popGenerator();
   89    		}
   90    
```

#### RNG-audit: `items/trinkets/ThirteenLeafClover.java` (1 találat)

```java
--- 62–66. sor ---
   62    
   63    	public static int alterDamageRoll(int min, int max){
   64 >> 		if (Random.Float() < MAX_CHANCE){
   65    			return max;
   66    		} else {
```

#### RNG-audit: `items/trinkets/TrapMechanism.java` (3 találat)

```java
--- 87–91. sor ---
   87    		}
   88    		if (mech.levelFeels.isEmpty()){
   89 >> 			Random.pushGenerator(Dungeon.seed+1);
   90    				mech.levelFeels.add(true);
   91    				mech.levelFeels.add(true);
--- 95–102. sor ---
   95    				mech.levelFeels.add(false);
   96    				for (int i = 0; i <= mech.shuffles; i++) {
   97 >> 					Random.shuffle(mech.levelFeels);
   98    				}
   99    				mech.shuffles++;
  100 >> 			Random.popGenerator();
  101    		}
  102    
```

#### RNG-audit: `items/wands/CursedWand.java` (27 találat)

```java
--- 121–125. sor ---
  121    	public static void cursedZap(final Item origin, final Char user, final Ballistica bolt, final Callback afterZap){
  122    
  123 >> 		boolean positiveOnly = user == Dungeon.hero && Random.Float() < WondrousResin.positiveCurseEffectChance();
  124    		CursedEffect effect = randomValidEffect(origin, user, bolt, positiveOnly);
  125    
--- 160–168. sor ---
  160    	}
  161    
  162 >> 	// common/uncommon/rare/v.rare have a 60/30/9/1% chance respectively
  163    	private static float[] EFFECT_CAT_CHANCES = new float[]{60, 30, 9, 1};
  164    
  165    	public static CursedEffect randomEffect(){
  166 >> 		switch (Random.chances(EFFECT_CAT_CHANCES)){
  167    			case 0: default:
  168    				return randomCommonEffect();
--- 177–181. sor ---
  177    
  178    	public static CursedEffect randomValidEffect(Item origin, Char user, Ballistica bolt, boolean positiveOnly){
  179 >> 		switch (Random.chances(EFFECT_CAT_CHANCES)){
  180    			case 0: default:
  181    				return randomValidCommonEffect(origin, user, bolt, positiveOnly);
--- 206–210. sor ---
  206    
  207    	public static CursedEffect randomCommonEffect(){
  208 >> 		return Random.element(COMMON_EFFECTS);
  209    	}
  210    
--- 212–216. sor ---
  212    		CursedEffect effect;
  213    		do {
  214 >> 			effect = Random.element(COMMON_EFFECTS);
  215    		} while (!effect.valid(origin, user, bolt, positiveOnly));
  216    		return effect;
--- 222–226. sor ---
  222    			Char target = Actor.findChar(bolt.collisionPos);
  223    			//doesn't affect caster if positive only
  224 >> 			if (Random.Int(2) == 0) {
  225    				if (target != null) Buff.affect(target, Burning.class).reignite(target);
  226    				if (!positiveOnly) Buff.affect(user, Frost.class, Frost.DURATION);
--- 262–266. sor ---
  262    			Char target = Actor.findChar( bolt.collisionPos );
  263    			//can only teleport target if positive only
  264 >> 			if (target != null && !Char.hasProp(target, Char.Property.IMMOVABLE) && (positiveOnly || Random.Int(2) == 0)){
  265    				ScrollOfTeleportation.teleportChar(target);
  266    				tryForWandProc(target, origin);
--- 285–289. sor ---
  285    				Dungeon.level.pressCell(bolt.collisionPos);
  286    			}
  287 >> 			switch (Random.Int(3)) {
  288    				case 0: default:
  289    					GameScene.add( Blob.seed( bolt.collisionPos, 800, ConfusionGas.class ) );
--- 306–310. sor ---
  306    				Dungeon.level.pressCell(bolt.collisionPos);
  307    			}
  308 >> 			switch (Random.Int(3)) {
  309    				case 0: default:
  310    					new BurningTrap().set(bolt.collisionPos).activate();
--- 425–429. sor ---
  425    
  426    	public static CursedEffect randomUncommonEffect(){
  427 >> 		return Random.element(UNCOMMON_EFFECTS);
  428    	}
  429    
--- 431–435. sor ---
  431    		CursedEffect effect;
  432    		do {
  433 >> 			effect = Random.element(UNCOMMON_EFFECTS);
  434    		} while (!effect.valid(origin, user, bolt, positiveOnly));
  435    		return effect;
--- 479–483. sor ---
  479    
  480    				//can only harm target if positive only
  481 >> 				if (positiveOnly || Random.Int(2) == 0){
  482    					toHeal = user;
  483    					toDamage = target;
--- 576–580. sor ---
  576    				if (ch.alignment != Char.Alignment.ALLY || !positiveOnly){
  577    					//shocking dart damage and a little stun
  578 >> 					ch.damage(Random.NormalIntRange(5 + Dungeon.scalingDepth() / 4, 10 + Dungeon.scalingDepth() / 4), new Electricity());
  579    					if (ch.isAlive()) {
  580    						Buff.affect(ch, Paralysis.class, Paralysis.DURATION / 2f);
--- 676–680. sor ---
  676    
  677    	public static CursedEffect randomRareEffect(){
  678 >> 		return Random.element(RARE_EFFECTS);
  679    	}
  680    
--- 682–686. sor ---
  682    		CursedEffect effect;
  683    		do {
  684 >> 			effect = Random.element(RARE_EFFECTS);
  685    		} while (!effect.valid(origin, user, bolt, positiveOnly));
  686    		return effect;
--- 755–759. sor ---
  755    			if (!positiveOnly && Dungeon.depth > 1 && Dungeon.interfloorTeleportAllowed() && user == Dungeon.hero) {
  756    
  757 >> 				//starting from 10 floors up (or floor 1), each floor has 1 more weight
  758    				float[] depths = new float[Dungeon.depth-1];
  759    				int start = Math.max(1, Dungeon.depth-10);
--- 761–765. sor ---
  761    					depths[i-1] = i-start+1;
  762    				}
  763 >> 				int depth = 1+Random.chances(depths);
  764    
  765    				Level.beforeTransition();
--- 816–820. sor ---
  816    						Burning burning = Buff.affect(ch, Burning.class);
  817    						burning.reignite(ch);
  818 >> 						int dmg = Random.NormalIntRange(5 + Dungeon.scalingDepth(), 10 + Dungeon.scalingDepth()*2);
  819    						ch.damage(dmg, burning);
  820    					}
--- 896–901. sor ---
  896    				} else {
  897    
  898 >> 					int dmg = Random.NormalIntRange(5 + Dungeon.scalingDepth(), 10 + Dungeon.scalingDepth()*2);
  899 >> 					switch (Random.Int(5)){
  900    						case 0: default:
  901    							Burning burning = Buff.affect(ch, Burning.class);
--- 1012–1016. sor ---
 1012    
 1013    	public static CursedEffect randomVeryRareEffect(){
 1014 >> 		return Random.element(VERY_RARE_EFFECTS);
 1015    	}
 1016    
--- 1018–1022. sor ---
 1018    		CursedEffect effect;
 1019    		do {
 1020 >> 			effect = Random.element(VERY_RARE_EFFECTS);
 1021    		} while (!effect.valid(origin, user, bolt, positiveOnly));
 1022    		return effect;
--- 1038–1042. sor ---
 1038    				do {
 1039    					GameScene.add(Blob.seed(Dungeon.level.randomDestination(null), 10, Fire.class));
 1040 >> 				} while (Random.Int(5) != 0);
 1041    			}
 1042    			return true;
--- 1058–1062. sor ---
 1058    				}
 1059    				if (!candidates.isEmpty()){
 1060 >> 					spawnCell = Random.element(candidates);
 1061    				} else {
 1062    					return false;
--- 1079–1083. sor ---
 1079    				Item reward;
 1080    				do {
 1081 >> 					reward = Generator.randomUsingDefaults(Random.oneOf(Generator.Category.WEAPON, Generator.Category.ARMOR,
 1082    							Generator.Category.RING, Generator.Category.WAND));
 1083    				} while (reward.level() < 1);
--- 1167–1171. sor ---
 1167    			Item result;
 1168    			do {
 1169 >> 				result = Generator.randomUsingDefaults(Random.oneOf(Generator.Category.WEAPON, Generator.Category.ARMOR,
 1170    						Generator.Category.RING, Generator.Category.ARTIFACT));
 1171    			} while (result.cursed);
```

#### RNG-audit: `items/wands/Wand.java` (14 találat)

```java
--- 140–144. sor ---
  140    	public abstract void onHit( MagesStaff staff, Char attacker, Char defender, int damage);
  141    
  142 >> 	//not affected by enchantment proc chance changers
  143    	public static float procChanceMultiplier( Char attacker ){
  144    		if (attacker.buff(Talent.EmpoweredStrikeTracker.class) != null){
--- 216–221. sor ---
  216    		if (target != Dungeon.hero &&
  217    				Dungeon.hero.subClass == HeroSubClass.WARLOCK &&
  218 >> 				//standard 1 - 0.92^x chance, plus 7%. Starts at 15%
  219 >> 				Random.Float() > (Math.pow(0.92f, (wandLevel*chargesUsed)+1) - 0.07f)){
  220    			SoulMark.prolong(target, SoulMark.class, SoulMark.DURATION + wandLevel);
  221    		}
--- 237–242. sor ---
  237    				&& Dungeon.hero.heroClass != HeroClass.CLERIC
  238    				&& Dungeon.hero.hasTalent(Talent.SUNRAY)){
  239 >> 			// 15/25% chance
  240 >> 			if (Random.Int(20) < 1 + 2*Dungeon.hero.pointsInTalent(Talent.SUNRAY)){
  241    				Buff.prolong(target, Blindness.class, 4f);
  242    			}
--- 360–364. sor ---
  360    		super.upgrade();
  361    
  362 >> 		if (Random.Int(3) == 0) {
  363    			cursed = false;
  364    		}
--- 408–412. sor ---
  408    			if (charger.target.buff(WildMagic.WildMagicTracker.class) != null){
  409    				int bonus = 4 + ((Hero)charger.target).pointsInTalent(Talent.WILD_POWER);
  410 >> 				if (Random.Int(2) == 0) bonus++;
  411    				bonus /= 2; // +2/+2.5/+3/+3.5/+4 at 0/1/2/3/4 talent points
  412    
--- 450–454. sor ---
  450    		particle.color(0xFFFFFF); particle.am = 0.3f;
  451    		particle.setLifespan( 1f);
  452 >> 		particle.speed.polar( Random.Float(PointF.PI2), 2f );
  453    		particle.setSize( 1f, 2f );
  454    		particle.radiateXY(0.5f);
--- 525–529. sor ---
  525    		if (Dungeon.hero.heroClass != HeroClass.CLERIC
  526    				&& Dungeon.hero.hasTalent(Talent.CLEANSE)
  527 >> 				&& Random.Int(10) < Dungeon.hero.pointsInTalent(Talent.CLEANSE)){
  528    			boolean removed = false;
  529    			for (Buff b : Dungeon.hero.buffs()) {
--- 549–555. sor ---
  549    		//+2: 6.67%  (1/15)
  550    		int n = 0;
  551 >> 		if (Random.Int(3) == 0) {
  552    			n++;
  553 >> 			if (Random.Int(5) == 0){
  554    				n++;
  555    			}
--- 558–563. sor ---
  558    		curCharges += n;
  559    
  560 >> 		//30% chance to be cursed
  561 >> 		if (Random.Float() < 0.3f) {
  562    			cursed = true;
  563    		}
--- 767–771. sor ---
  767    							public void call() {
  768    								curWand.onZap(shot);
  769 >> 								if (Random.Float() < WondrousResin.extraCurseEffectChance()){
  770    									WondrousResin.forcePositive = true;
  771    									CursedWand.cursedZap(curWand,
```

#### RNG-audit: `items/wands/WandOfBlastWave.java` (2 találat)

```java
--- 167–171. sor ---
  167    				ch.pos = newPos;
  168    				if (finalCollided && ch.isActive()) {
  169 >> 					ch.damage(Random.NormalIntRange(finalDist, 2*finalDist), new Knockback());
  170    					if (ch.isActive()) {
  171    						Paralysis.prolong(ch, Paralysis.class, 1 + finalDist/2f);
--- 230–234. sor ---
  230    		particle.color( 0x664422 ); particle.am = 0.6f;
  231    		particle.setLifespan(3f);
  232 >> 		particle.speed.polar(Random.Float(PointF.PI2), 0.3f);
  233    		particle.setSize( 1f, 2f);
  234    		particle.radiateXY(2.5f);
```

#### RNG-audit: `items/wands/WandOfCorrosion.java` (2 találat)

```java
--- 98–102. sor ---
   98    		// lvl 2 - 60%
   99    		float procChance = (level+1f)/(level+3f) * procChanceMultiplier(attacker);
  100 >> 		if (Random.Float() < procChance) {
  101    
  102    			float powerMulti = Math.max(1f, procChance);
--- 110–114. sor ---
  110    	@Override
  111    	public void staffFx(MagesStaff.StaffParticle particle) {
  112 >> 		particle.color( ColorMath.random( 0xAAAAAA, 0xFF8800) );
  113    		particle.am = 0.6f;
  114    		particle.setLifespan( 1f );
```

#### RNG-audit: `items/wands/WandOfCorruption.java` (6 találat)

```java
--- 83–87. sor ---
   83    	}
   84    
   85 >> 	//Note that some debuffs here have a 0% chance to be applied.
   86    	// This is because the wand of corruption considers them to be a certain level of harmful
   87    	// for the purposes of reducing resistance, but does not actually apply them itself
--- 178–182. sor ---
  178    			} else {
  179    				float debuffChance = corruptingPower / enemyResist;
  180 >> 				if (Random.Float() < debuffChance){
  181    					debuffEnemy( enemy, MAJOR_DEBUFFS);
  182    				} else {
--- 186–190. sor ---
  186    
  187    			wandProc(ch, chargesPerCast());
  188 >> 			Sample.INSTANCE.play( Assets.Sounds.HIT_MAGIC, 1, 0.8f * Random.Float(0.87f, 1.15f) );
  189    
  190    		} else {
--- 208–213. sor ---
  208    		}
  209    
  210 >> 		//all buffs with a > 0 chance are flavor buffs
  211 >> 		Class<?extends FlavourBuff> debuffCls = (Class<? extends FlavourBuff>) Random.chances(debuffs);
  212    
  213    		if (debuffCls != null){
--- 244–248. sor ---
  244    		// lvl 2 - 37.5%
  245    		float procChance = (level+1f)/(level+6f) * procChanceMultiplier(attacker);
  246 >> 		if (Random.Float() < procChance) {
  247    
  248    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/wands/WandOfDisintegration.java` (2 találat)

```java
--- 114–118. sor ---
  114    			}
  115    
  116 >> 			CellEmitter.center( c ).burst( PurpleParticle.BURST, Random.IntRange( 1, 2 ) );
  117    		}
  118    
--- 125–129. sor ---
  125    			wandProc(ch, chargesPerCast());
  126    			ch.damage( damageRoll(lvl), this );
  127 >> 			ch.sprite.centerEmitter().burst( PurpleParticle.BURST, Random.IntRange( 1, 2 ) );
  128    			ch.sprite.flash();
  129    		}
```

#### RNG-audit: `items/wands/WandOfFireblast.java` (4 találat)

```java
--- 157–165. sor ---
  157    	public void onHit(MagesStaff staff, Char attacker, Char defender, int damage) {
  158    
  159 >> 		//proc chance is initially 0..
  160    		float procChance = 0;
  161    		for (int i : PathFinder.NEIGHBOURS9) {
  162    
  163 >> 			//+25% proc chance per burning char within 3x3 of target
  164    			// this includes the attacker and defender
  165    			if (Actor.findChar(defender.pos + i) != null
--- 167–171. sor ---
  167    				procChance += 0.25f;
  168    
  169 >> 			//otherwise +5% proc chance per burning tile within 3x3 of target
  170    			} else if (Fire.volumeAt(defender.pos+i, Fire.class) > 0){
  171    				procChance += 0.05f;
--- 177–181. sor ---
  177    		procChance *= Wand.procChanceMultiplier(attacker);
  178    
  179 >> 		if (Random.Float() < procChance){
  180    
  181    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/wands/WandOfFrost.java` (4 találat)

```java
--- 97–101. sor ---
   97    			wandProc(ch, chargesPerCast());
   98    			ch.damage(damage, this);
   99 >> 			Sample.INSTANCE.play( Assets.Sounds.HIT_MAGIC, 1, 1.1f * Random.Float(0.87f, 1.15f) );
  100    
  101    			if (ch.isAlive()){
--- 135–139. sor ---
  135    			procChance *= procChanceMultiplier(attacker);
  136    
  137 >> 			if (Random.Float() < procChance) {
  138    
  139    				float powerMulti = Math.max(1f, procChance);
--- 159–167. sor ---
  159    		particle.am = 0.6f;
  160    		particle.setLifespan(2f);
  161 >> 		float angle = Random.Float(PointF.PI2);
  162    		particle.speed.polar( angle, 2f);
  163    		particle.acc.set( 0f, 1f);
  164    		particle.setSize( 0f, 1.5f);
  165 >> 		particle.radiateXY(Random.Float(1f));
  166    	}
  167    
```

#### RNG-audit: `items/wands/WandOfLightning.java` (3 találat)

```java
--- 110–114. sor ---
  110    		// lvl 2 - 50%
  111    		float procChance = (buffedLvl()+1f)/(buffedLvl()+4f) * procChanceMultiplier(attacker);
  112 >> 		if (Random.Float() < procChance) {
  113    
  114    			float powerMulti = Math.min(1f, procChance);
--- 204–212. sor ---
  204    		particle.setLifespan(0.6f);
  205    		particle.acc.set(0, +10);
  206 >> 		particle.speed.polar(-Random.Float(3.1415926f), 6f);
  207    		particle.setSize(0f, 1.5f);
  208    		particle.sizeJitter = 1f;
  209    		particle.shuffleXY(1f);
  210 >> 		float dst = Random.Float(1f);
  211    		particle.x -= dst;
  212    		particle.y += dst;
```

#### RNG-audit: `items/wands/WandOfLivingEarth.java` (10 találat)

```java
--- 108–112. sor ---
  108    			guardian.setInfo(curUser, buffedLvl(), armorToAdd);
  109    			wandProc(guardian, chargesPerCast());
  110 >> 			Sample.INSTANCE.play( Assets.Sounds.HIT_MAGIC, 1, 0.9f * Random.Float(0.87f, 1.15f) );
  111    
  112    		//shooting the guardian at a location
--- 164–168. sor ---
  164    			guardian.sprite.centerEmitter().burst(MagicMissile.EarthParticle.ATTRACT, 8 + buffedLvl()/2);
  165    			buff.detach();
  166 >> 			Sample.INSTANCE.play( Assets.Sounds.HIT_MAGIC, 1, 0.9f * Random.Float(0.87f, 1.15f) );
  167    
  168    		//shooting at a location/enemy with no guardian being shot
--- 175–179. sor ---
  175    				wandProc(ch, chargesPerCast());
  176    				ch.damage(damage, this);
  177 >> 				Sample.INSTANCE.play( Assets.Sounds.HIT_MAGIC, 1, 0.8f * Random.Float(0.87f, 1.15f) );
  178    
  179    				if (guardian == null) {
--- 245–252. sor ---
  245    	@Override
  246    	public void staffFx(MagesStaff.StaffParticle particle) {
  247 >> 		if (Random.Int(10) == 0){
  248 >> 			particle.color(ColorMath.random(0xFFF568, 0x80791A));
  249    		} else {
  250 >> 			particle.color(ColorMath.random(0x805500, 0x332500));
  251    		}
  252    		particle.am = 1f;
--- 254–258. sor ---
  254    		particle.setSize( 1f, 2f);
  255    		particle.shuffleXY(0.5f);
  256 >> 		float dst = Random.Float(11f);
  257    		particle.x -= dst;
  258    		particle.y += dst;
--- 411–415. sor ---
  411    		@Override
  412    		public int damageRoll() {
  413 >> 			return Random.NormalIntRange(2, 4 + Dungeon.scalingDepth()/2);
  414    		}
  415    
--- 418–424. sor ---
  418    			int dr = super.drRoll();
  419    			if (Dungeon.isChallenged(Challenges.NO_ARMOR)){
  420 >> 				return dr + Random.NormalIntRange(wandLevel, 2 + wandLevel);
  421    			} else {
  422 >> 				return dr + Random.NormalIntRange(wandLevel, 3 + 3 * wandLevel);
  423    			}
  424    		}
```

#### RNG-audit: `items/wands/WandOfMagicMissile.java` (1 találat)

```java
--- 61–65. sor ---
   61    			wandProc(ch, chargesPerCast());
   62    			ch.damage(damageRoll(), this);
   63 >> 			Sample.INSTANCE.play( Assets.Sounds.HIT_MAGIC, 1, Random.Float(0.87f, 1.15f) );
   64    
   65    			ch.sprite.burst(0xFFFFFFFF, buffedLvl() / 2 + 2);
```

#### RNG-audit: `items/wands/WandOfPrismaticLight.java` (5 találat)

```java
--- 88–93. sor ---
   88    		int dmg = damageRoll();
   89    
   90 >> 		//three in (5+lvl) chance of failing
   91 >> 		if (Random.Int(5+buffedLvl()) >= 3) {
   92    			Buff.prolong(ch, Blindness.class, 2f + (buffedLvl() * 0.333f));
   93    			ch.sprite.emitter().burst(Speck.factory(Speck.LIGHT), 6 );
--- 131–135. sor ---
  131    			}
  132    
  133 >> 			CellEmitter.center(c).burst( RainbowParticle.BURST, Random.IntRange( 1, 2 ) );
  134    		}
  135    		if (noticed)
--- 169–176. sor ---
  169    	@Override
  170    	public void staffFx(MagesStaff.StaffParticle particle) {
  171 >> 		particle.color( Random.Int( 0x1000000 ) );
  172    		particle.am = 0.5f;
  173    		particle.setLifespan(1f);
  174 >> 		particle.speed.polar(Random.Float(PointF.PI2), 2f);
  175    		particle.setSize( 1f, 2f);
  176    		particle.radiateXY( 0.5f);
```

#### RNG-audit: `items/wands/WandOfRegrowth.java` (14 találat)

```java
--- 124–128. sor ---
  124    		}
  125    
  126 >> 		Random.shuffle(cells);
  127    
  128    		if (chargesPerCast() >= 3){
--- 149–153. sor ---
  149    		for (int cell : bolt.path){
  150    			if (grassToPlace > 0 && cells.contains(cell)){
  151 >> 				if (Random.Float() > furrowedChance) {
  152    					Level.set(cell, Terrain.HIGH_GRASS);
  153    				} else {
--- 162–173. sor ---
  162    		}
  163    
  164 >> 		if (!cells.isEmpty() && Random.Float() > furrowedChance &&
  165 >> 				(Random.Int(6) < chrgUsed)){ // 16%/33%/50% chance to spawn a seed pod or dewcatcher
  166    			int cell = cells.remove(0);
  167 >> 			Dungeon.level.plant( Random.Int(2) == 0 ? new Seedpod.Seed() : new Dewcatcher.Seed(), cell);
  168    		}
  169    
  170 >> 		if (!cells.isEmpty() && Random.Float() > furrowedChance &&
  171 >> 				(Random.Int(3) < chrgUsed)){ // 33%/66%/100% chance to spawn a plant
  172    			int cell = cells.remove(0);
  173    			Dungeon.level.plant((Plant.Seed) Generator.randomUsingDefaults(Generator.Category.SEED), cell);
--- 179–183. sor ---
  179    			if (Dungeon.level.map[cell] == Terrain.HIGH_GRASS) continue;
  180    
  181 >> 			if (Random.Float() > furrowedChance) {
  182    				Level.set(cell, Terrain.HIGH_GRASS);
  183    			} else {
--- 311–320. sor ---
  311    	@Override
  312    	public void staffFx(MagesStaff.StaffParticle particle) {
  313 >> 		particle.color( ColorMath.random(0x004400, 0x88CC44) );
  314    		particle.am = 1f;
  315    		particle.setLifespan(1f);
  316    		particle.setSize( 1f, 1.5f);
  317    		particle.shuffleXY(0.5f);
  318 >> 		float dst = Random.Float(11f);
  319    		particle.x -= dst;
  320    		particle.y += dst;
--- 347–351. sor ---
  347    		public void activate( Char ch ) {
  348    
  349 >> 			int nDrops = Random.NormalIntRange(3, 6);
  350    
  351    			ArrayList<Integer> candidates = new ArrayList<>();
--- 359–363. sor ---
  359    
  360    			for (int i = 0; i < nDrops && !candidates.isEmpty(); i++){
  361 >> 				Integer c = Random.element(candidates);
  362    				if (Dungeon.level.heaps.get(c) == null) {
  363    					Dungeon.level.drop(new Dewdrop(), c).sprite.drop(pos);
--- 387–391. sor ---
  387    		public void activate( Char ch ) {
  388    
  389 >> 			int nSeeds = Random.NormalIntRange(2, 4);
  390    
  391    			ArrayList<Integer> candidates = new ArrayList<>();
--- 399–403. sor ---
  399    
  400    			for (int i = 0; i < nSeeds && !candidates.isEmpty(); i++){
  401 >> 				Integer c = Random.element(candidates);
  402    				Dungeon.level.drop(Generator.randomUsingDefaults(Generator.Category.SEED), c).sprite.drop(pos);
  403    				candidates.remove(c);
```

#### RNG-audit: `items/wands/WandOfTransfusion.java` (1 találat)

```java
--- 184–188. sor ---
  184    		particle.am = 0.6f;
  185    		particle.setLifespan(1f);
  186 >> 		particle.speed.polar( Random.Float(PointF.PI2), 2f );
  187    		particle.setSize( 1f, 2f);
  188    		particle.radiateXY(0.5f);
```

#### RNG-audit: `items/wands/WandOfWarding.java` (4 találat)

```java
--- 186–190. sor ---
  186    		// lvl 2 - 43%
  187    		float procChance = (level+1f)/(level+5f) * procChanceMultiplier(attacker);
  188 >> 		if (Random.Float() < procChance) {
  189    
  190    			float powerMulti = Math.max(1f, procChance);
--- 204–208. sor ---
  204    		particle.am = 0.3f;
  205    		particle.setLifespan(3f);
  206 >> 		particle.speed.polar(Random.Float(PointF.PI2), 0.3f);
  207    		particle.setSize( 1f, 2f);
  208    		particle.radiateXY(2.5f);
--- 312–316. sor ---
  312    					break;
  313    				case 3:
  314 >> 					heal = Math.round(Random.IntRange(1, 2) * healFactor);
  315    					break;
  316    				case 4:
--- 346–350. sor ---
  346    			int dr = super.drRoll();
  347    			if (tier > 3){
  348 >> 				return dr + Math.round(Random.NormalIntRange(0, 3 + Dungeon.scalingDepth()/2) / (7f - tier));
  349    			} else {
  350    				return dr;
```

#### RNG-audit: `items/weapon/SpiritBow.java` (3 találat)

```java
--- 112–117. sor ---
  112    				protected boolean act() {
  113    
  114 >> 					if (Random.Int(12) < ((Hero)attacker).pointsInTalent(Talent.NATURES_WRATH)){
  115 >> 						Plant plant = (Plant) Reflection.newInstance(Random.element(harmfulPlants));
  116    						plant.pos = defender.pos;
  117    						plant.activate( defender.isAlive() ? defender : null );
--- 384–388. sor ---
  384    		@Override
  385    		public void throwSound() {
  386 >> 			Sample.INSTANCE.play( Assets.Sounds.ATK_SPIRITBOW, 1, Random.Float(0.87f, 1.15f) );
  387    		}
  388    
```

#### RNG-audit: `items/weapon/Weapon.java` (18 találat)

```java
--- 384–399. sor ---
  384    			}
  385    		} else if (enchantment != null) {
  386 >> 			//chance to lose harden buff is 10/20/40/80/100% when upgrading from +6/7/8/9/10
  387    			if (enchantHardened){
  388 >> 				if (level() >= 6 && Random.Float(10) < Math.pow(2, level()-6)){
  389    					enchantHardened = false;
  390    				}
  391    
  392 >> 			//chance to remove curse is a static 33%
  393    			} else if (hasCurseEnchant()) {
  394 >> 				if (Random.Int(3) == 0) enchant(null);
  395    
  396 >> 			//otherwise chance to lose enchant is 10/20/40/80/100% when upgrading from +4/5/6/7/8
  397 >> 			} else if (level() >= 4 && Random.Float(10) < Math.pow(2, level()-4)){
  398    				enchant(null);
  399    			}
--- 422–428. sor ---
  422    		//+2: 5%  (1/20)
  423    		int n = 0;
  424 >> 		if (Random.Int(4) == 0) {
  425    			n++;
  426 >> 			if (Random.Int(5) == 0) {
  427    				n++;
  428    			}
--- 432–440. sor ---
  432    		//we use a separate RNG here so that variance due to things like parchment scrap
  433    		//does not affect levelgen
  434 >> 		Random.pushGenerator(Random.Long());
  435    
  436 >> 			//30% chance to be cursed
  437 >> 			//10% chance to be enchanted
  438 >> 			float effectRoll = Random.Float();
  439    			if (effectRoll < 0.3f * ParchmentScrap.curseChanceMultiplier()) {
  440    				enchant(Enchantment.randomCurse());
--- 444–448. sor ---
  444    			}
  445    
  446 >> 		Random.popGenerator();
  447    
  448    		return this;
--- 605–609. sor ---
  605    		@SuppressWarnings("unchecked")
  606    		public static Enchantment random( Class<? extends Enchantment> ... toIgnore ) {
  607 >> 			switch(Random.chances(typeChances)){
  608    				case 0: default:
  609    					return randomCommon( toIgnore );
--- 622–626. sor ---
  622    				return random();
  623    			} else {
  624 >> 				return (Enchantment) Reflection.newInstance(Random.element(enchants));
  625    			}
  626    		}
--- 633–637. sor ---
  633    				return random();
  634    			} else {
  635 >> 				return (Enchantment) Reflection.newInstance(Random.element(enchants));
  636    			}
  637    		}
--- 644–648. sor ---
  644    				return random();
  645    			} else {
  646 >> 				return (Enchantment) Reflection.newInstance(Random.element(enchants));
  647    			}
  648    		}
--- 655–659. sor ---
  655    				return random();
  656    			} else {
  657 >> 				return (Enchantment) Reflection.newInstance(Random.element(enchants));
  658    			}
  659    		}
```

#### RNG-audit: `items/weapon/curses/Annoying.java` (4 találat)

```java
--- 43–47. sor ---
   43    
   44    		float procChance = 1/20f * procChanceMultiplier(attacker);
   45 >> 		if (Random.Float() < procChance) {
   46    			for (Mob mob : Dungeon.level.mobs.toArray(new Mob[0])) {
   47    				mob.beckon(attacker.pos);
--- 51–58. sor ---
   51    			Invisibility.dispel();
   52    			//~1/100 for each rare line, ~1/10 for each common line
   53 >> 			if (Random.Int(33) != 0) {
   54 >> 				GLog.n(Messages.get(this, "msg_" + Random.IntRange(1, 10)));
   55    			} else {
   56 >> 				GLog.n(Messages.get(this, "msg_" + Random.IntRange(11, 13)));
   57    			}
   58    		}
```

#### RNG-audit: `items/weapon/curses/Dazzling.java` (1 találat)

```java
--- 42–46. sor ---
   42    
   43    		float procChance = 1/10f * procChanceMultiplier(attacker);
   44 >> 		if (Random.Float() < procChance) {
   45    			for (Char ch : Actor.chars()){
   46    				if (ch.fieldOfView != null && ch.fieldOfView[defender.pos]){
```

#### RNG-audit: `items/weapon/curses/Displacing.java` (1 találat)

```java
--- 40–44. sor ---
   40    
   41    		float procChance = 1/12f * procChanceMultiplier(attacker);
   42 >> 		if (Random.Float() < procChance && !defender.properties().contains(Char.Property.IMMOVABLE)){
   43    
   44    			int oldpos = defender.pos;
```

#### RNG-audit: `items/weapon/curses/Explosive.java` (1 találat)

```java
--- 54–58. sor ---
   54    
   55    		//average value of 5, or 20 hits to an explosion
   56 >> 		int durToReduce = Math.round(Random.IntRange(0, 10) * procChanceMultiplier(attacker));
   57    		int currentDurability = durability;
   58    		durability -= durToReduce;
```

#### RNG-audit: `items/weapon/curses/Friendly.java` (1 találat)

```java
--- 42–46. sor ---
   42    
   43    		float procChance = 1/10f * procChanceMultiplier(attacker);
   44 >> 		if (Random.Float() < procChance) {
   45    
   46    			Buff.affect( attacker, Charm.class, Charm.DURATION ).object = defender.id();
```

#### RNG-audit: `items/weapon/curses/Polarized.java` (1 találat)

```java
--- 35–39. sor ---
   35    
   36    		float procChance = 1/2f * procChanceMultiplier(attacker);
   37 >> 		if (Random.Float() < procChance) {
   38    			return Math.round(1.5f*damage);
   39    		} else {
```

#### RNG-audit: `items/weapon/curses/Sacrificial.java` (2 találat)

```java
--- 37–44. sor ---
   37    
   38    		float procChance = 1/10f * procChanceMultiplier(attacker);
   39 >> 		if (Random.Float() < procChance) {
   40    			float missingPercent = attacker.HP/(float)attacker.HT;
   41    			float bleedAmt = (float)(Math.pow(missingPercent, 2) * attacker.HT)/8f;
   42 >> 			if (Random.Float() < bleedAmt) {
   43    				Buff.affect(attacker, Bleeding.class).set(Math.max(1, bleedAmt), getClass());
   44    			}
```

#### RNG-audit: `items/weapon/curses/Wayward.java` (1 találat)

```java
--- 41–45. sor ---
   41    		if (attacker.buff(WaywardBuff.class) != null){
   42    			Buff.detach(attacker, WaywardBuff.class);
   43 >> 		} else if (Random.Float() < procChance){
   44    			Buff.prolong(attacker, WaywardBuff.class, WaywardBuff.DURATION);
   45    		}
```

#### RNG-audit: `items/weapon/enchantments/Blazing.java` (2 találat)

```java
--- 44–48. sor ---
   44    		// lvl 2 - 60%
   45    		float procChance = (level+1f)/(level+3f) * procChanceMultiplier(attacker);
   46 >> 		if (Random.Float() < procChance) {
   47    
   48    			float powerMulti = Math.max(1f, procChance);
--- 54–58. sor ---
   54    
   55    			if (powerMulti > 0){
   56 >> 				int burnDamage = Random.NormalIntRange( 1, 3 + Dungeon.scalingDepth()/4 );
   57    				burnDamage = Math.round(burnDamage * 0.67f * powerMulti);
   58    				if (burnDamage > 0) {
```

#### RNG-audit: `items/weapon/enchantments/Blocking.java` (1 találat)

```java
--- 51–55. sor ---
   51    		// lvl 2 ~ 14%
   52    		float procChance = (level+4f)/(level+40f) * procChanceMultiplier(attacker);
   53 >> 		if (Random.Float() < procChance){
   54    			float powerMulti = Math.max(1f, procChance);
   55    
```

#### RNG-audit: `items/weapon/enchantments/Blooming.java` (3 találat)

```java
--- 49–58. sor ---
   49    		// lvl 2 - 60%
   50    		float procChance = (level+1f)/(level+3f) * procChanceMultiplier(attacker);
   51 >> 		if (Random.Float() < procChance) {
   52    
   53    			float powerMulti = Math.max(1f, procChance);
   54    
   55    			float plants = (1f + 0.1f*level) * powerMulti;
   56 >> 			if (Random.Float() < plants%1){
   57    				plants = (float)Math.ceil(plants);
   58    			} else {
--- 73–77. sor ---
   73    				}
   74    			}
   75 >> 			Random.shuffle( positions );
   76    
   77    			//The attacker's position is always lowest priority
```

#### RNG-audit: `items/weapon/enchantments/Chilling.java` (1 találat)

```java
--- 43–47. sor ---
   43    		// lvl 2 - 50%
   44    		float procChance = (level+1f)/(level+4f) * procChanceMultiplier(attacker);
   45 >> 		if (Random.Float() < procChance) {
   46    
   47    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/weapon/enchantments/Corrupting.java` (1 találat)

```java
--- 47–51. sor ---
   47    		float procChance = (level+5f)/(level+25f) * procChanceMultiplier(attacker);
   48    		if (damage >= defender.HP
   49 >> 				&& Random.Float() < procChance
   50    				&& !defender.isImmune(Corruption.class)
   51    				&& defender.buff(Corruption.class) == null
```

#### RNG-audit: `items/weapon/enchantments/Elastic.java` (1 találat)

```java
--- 43–47. sor ---
   43    		// lvl 2 - 43%
   44    		float procChance = (level+1f)/(level+5f) * procChanceMultiplier(attacker);
   45 >> 		if (Random.Float() < procChance) {
   46    
   47    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/weapon/enchantments/Lucky.java` (1 találat)

```java
--- 44–48. sor ---
   44    		// lvl 2 ~ 14%
   45    		float procChance = (level+4f)/(level+40f) * procChanceMultiplier(attacker);
   46 >> 		if (Random.Float() < procChance){
   47    
   48    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/weapon/enchantments/Shocking.java` (2 találat)

```java
--- 45–51. sor ---
   45    		int level = Math.max( 0, weapon.buffedLvl() );
   46    
   47 >> 		// flat 33% proc chance, effect scales with level via damage dealt
   48    		float procChance = (1/3f) * procChanceMultiplier(attacker);
   49 >> 		if (Random.Float() < procChance) {
   50    
   51    			float powerMulti = Math.max(1f, procChance);
```

#### RNG-audit: `items/weapon/enchantments/Unstable.java` (1 találat)

```java
--- 56–60. sor ---
   56    		}
   57    
   58 >> 		damage = Reflection.newInstance(Random.oneOf(randomEnchants)).proc( weapon, attacker, defender, damage );
   59    
   60    		return damage + conservedDamage;
```

#### RNG-audit: `items/weapon/enchantments/Vampiric.java` (2 találat)

```java
--- 38–42. sor ---
   38    	public int proc( Weapon weapon, Char attacker, Char defender, int damage ) {
   39    
   40 >> 		//chance to heal scales from 5%-30% based on missing HP
   41    		float missingPercent = (attacker.HT - attacker.HP) / (float)attacker.HT;
   42    		float healChance = 0.05f + .25f*missingPercent;
--- 44–48. sor ---
   44    		healChance *= procChanceMultiplier(attacker);
   45    
   46 >> 		if (Random.Float() < healChance
   47    				&& attacker.alignment != defender.alignment
   48    				&& (defender.alignment != Char.Alignment.NEUTRAL || defender instanceof Mimic)){
```

#### RNG-audit: `items/weapon/melee/MagesStaff.java` (3 találat)

```java
--- 545–550. sor ---
  545    
  546    		public void shuffleXY(float amt){
  547 >> 			x += Random.Float(-amt, amt);
  548 >> 			y += Random.Float(-amt, amt);
  549    		}
  550    
--- 558–562. sor ---
  558    		public void update() {
  559    			super.update();
  560 >> 			size(minSize + (left / lifespan)*(maxSize-minSize) + Random.Float(sizeJitter));
  561    		}
  562    	}
```

#### RNG-audit: `items/weapon/missiles/MissileWeapon.java` (9 találat)

```java
--- 194–198. sor ---
  194    			projecting += 4;
  195    		}
  196 >> 		if ((!(this instanceof SpiritBow.SpiritArrow) && Random.Int(3) < user.pointsInTalent(Talent.SHARED_ENCHANTMENT))){
  197    			SpiritBow bow = Dungeon.hero.belongings.getItem(SpiritBow.class);
  198    			if (bow != null && bow.hasEnchant(Projecting.class, user)) {
--- 295–299. sor ---
  295    	@Override
  296    	public int proc(Char attacker, Char defender, int damage) {
  297 >> 		if (attacker == Dungeon.hero && Random.Int(3) < Dungeon.hero.pointsInTalent(Talent.SHARED_ENCHANTMENT)){
  298    			SpiritBow bow = Dungeon.hero.belongings.getItem(SpiritBow.class);
  299    			if (bow != null && bow.enchantment != null && Dungeon.hero.buff(MagicImmune.class) == null) {
--- 361–367. sor ---
  361    		//+2: 5%  (1/20)
  362    		int n = 0;
  363 >> 		if (Random.Int(4) == 0) {
  364    			n++;
  365 >> 			if (Random.Int(5) == 0) {
  366    				n++;
  367    			}
--- 371–379. sor ---
  371    		//we use a separate RNG here so that variance due to things like parchment scrap
  372    		//does not affect levelgen
  373 >> 		Random.pushGenerator(Random.Long());
  374    
  375 >> 			//30% chance to be cursed
  376 >> 			//10% chance to be enchanted
  377 >> 			float effectRoll = Random.Float();
  378    			if (effectRoll < 0.3f * ParchmentScrap.curseChanceMultiplier()) {
  379    				enchant(Enchantment.randomCurse());
--- 383–387. sor ---
  383    			}
  384    
  385 >> 		Random.popGenerator();
  386    
  387    		return this;
```

#### RNG-audit: `items/weapon/missiles/Tomahawk.java` (1 találat)

```java
--- 77–81. sor ---
   77    		//increasing to 40% results in: 2.4-6.4, plus 0.4-1.2 per level
   78    		//maybe standardize that to 3-6 plus 0.5-1 per level
   79 >> 		Buff.affect( defender, Bleeding.class ).set( augment.damageFactor(Random.NormalFloat(minBleed(), maxBleed())) );
   80    		return super.proc( attacker, defender, damage );
   81    	}
```

#### RNG-audit: `items/weapon/missiles/darts/Dart.java` (1 találat)

```java
--- 223–227. sor ---
  223    		updateCrossbow();
  224    		if (bow != null) {
  225 >> 			Sample.INSTANCE.play(Assets.Sounds.ATK_CROSSBOW, 1, Random.Float(0.87f, 1.15f));
  226    		} else {
  227    			super.throwSound();
```

#### RNG-audit: `items/weapon/missiles/darts/HolyDart.java` (1 találat)

```java
--- 64–68. sor ---
   64    			defender.sprite.emitter().start( ShadowParticle.UP, 0.05f, 10+buffedLvl() );
   65    			Sample.INSTANCE.play(Assets.Sounds.BURNING);
   66 >> 			defender.damage(Random.NormalIntRange(10 + Dungeon.scalingDepth()/3, 20 + Dungeon.scalingDepth()/3), this);
   67    		//also do not bless enemies if processing charged shot
   68    		} else if (!processingChargedShot){
```

#### RNG-audit: `items/weapon/missiles/darts/ShockingDart.java` (1 találat)

```java
--- 46–50. sor ---
   46    		//when processing charged shot, only shock enemies
   47    		if (!processingChargedShot || attacker.alignment != defender.alignment) {
   48 >> 			defender.damage(Random.NormalIntRange(5 + Dungeon.scalingDepth() / 4, 10 + Dungeon.scalingDepth() / 4), new Electricity());
   49    
   50    			CharSprite s = defender.sprite;
```

#### RNG-audit: `levels/CavesBossLevel.java` (12 találat)

```java
--- 129–133. sor ---
  129    				if (patch[i - 14*width()]){
  130    					map[i] = Terrain.WATER;
  131 >> 				} else if (Random.Int(Dungeon.isChallenged(Challenges.STRONGER_BOSSES) ? 4 : 8) == 0){
  132    					map[i] = Terrain.INACTIVE_TRAP;
  133    				}
--- 217–221. sor ---
  217    	@Override
  218    	protected void createItems() {
  219 >> 		Random.pushGenerator(Random.Long());
  220    			ArrayList<Item> bonesItems = Bones.get();
  221    			if (bonesItems != null) {
--- 228–232. sor ---
  228    				}
  229    			}
  230 >> 		Random.popGenerator();
  231    	}
  232    
--- 246–250. sor ---
  246    			return -1;
  247    		} else {
  248 >> 			return Random.element(candidates);
  249    		}
  250    	}
--- 303–307. sor ---
  303    			int n;
  304    			do {
  305 >> 				n = entrance + PathFinder.NEIGHBOURS8[Random.Int(8)];
  306    			} while (!Dungeon.level.passable[n]);
  307    			Heap dropped = Dungeon.level.drop(heap.pickUp(), n);
--- 313–317. sor ---
  313    			int n;
  314    			do {
  315 >> 				n = entrance + PathFinder.NEIGHBOURS8[Random.Int( 8 )];
  316    			} while (!Dungeon.level.passable[n]);
  317    			ch.pos = n;
--- 329–333. sor ---
  329    		boss.state = boss.WANDERING;
  330    		do {
  331 >> 			boss.pos = pointToCell(Random.element(mainArena.getPoints()));
  332    		} while (!openSpace[boss.pos] || map[boss.pos] == Terrain.EMPTY_SP || Actor.findChar(boss.pos) != null);
  333    		GameScene.add( boss );
--- 394–398. sor ---
  394    			}
  395    			pylons.remove(closest);
  396 >> 			Random.element(pylons).activate();
  397    		}
  398    
--- 546–550. sor ---
  546    		int SW = entrance - 7 + 7*width();
  547    
  548 >> 		short[] entranceTiles = Random.oneOf(entranceVariants);
  549    		for (int i = 0; i < entranceTiles.length; i++){
  550    			if (i % 8 == 0 && i != 0){
--- 628–632. sor ---
  628    		int SW = 2 + 39*width();
  629    
  630 >> 		short[] cornerTiles = Random.oneOf(cornerVariants);
  631    		for(int i = 0; i < cornerTiles.length; i++){
  632    			if (i % 10 == 0 && i != 0){
--- 867–871. sor ---
  867    
  868    							Sample.INSTANCE.play( Assets.Sounds.LIGHTNING );
  869 >> 							ch.damage( Random.NormalIntRange(6, 12), new Electricity());
  870    							ch.sprite.flash();
  871    
--- 915–919. sor ---
  915    				dist = GameMath.gate(0, dist-40, 320);
  916    				//more sparks closer up
  917 >> 				if (Random.Float(360) > dist) {
  918    
  919    					SparkParticle s = ((SparkParticle) emitter.recycle(SparkParticle.class));
```

#### RNG-audit: `levels/CavesLevel.java` (8 találat)

```java
--- 96–100. sor ---
   96    		if (forceMax) return 7;
   97    		//6 to 7, average 6.333
   98 >> 		return 6+Random.chances(new float[]{2, 1});
   99    	}
  100    
--- 103–107. sor ---
  103    		if (forceMax) return 3;
  104    		//2 to 3, average 2.2
  105 >> 		return 2+Random.chances(new float[]{4, 1});
  106    	}
  107    
--- 267–271. sor ---
  267    			this.includeOverhang = includeOverhang;
  268    
  269 >> 			delay = Random.Float( 2 );
  270    		}
  271    
--- 285–289. sor ---
  285    					}
  286    
  287 >> 					delay = Random.Float();
  288    
  289    					PointF p = DungeonTilemap.tileToWorld( pos );
--- 293–302. sor ---
  293    						p.y -= DungeonTilemap.SIZE/2f;
  294    						((Sparkle)recycle( Sparkle.class )).reset(
  295 >> 								p.x + Random.Float( DungeonTilemap.SIZE ),
  296 >> 								p.y + Random.Float( DungeonTilemap.SIZE*1.5f ) );
  297    					} else {
  298    						((Sparkle)recycle( Sparkle.class )).reset(
  299 >> 								p.x + Random.Float( DungeonTilemap.SIZE ),
  300 >> 								p.y + Random.Float( DungeonTilemap.SIZE ) );
  301    					}
  302    				}
```

#### RNG-audit: `levels/CityBossLevel.java` (4 találat)

```java
--- 243–247. sor ---
  243    			return -1;
  244    		} else {
  245 >> 			return Random.element(positions);
  246    		}
  247    	}
--- 264–268. sor ---
  264    	@Override
  265    	protected void createItems() {
  266 >> 		Random.pushGenerator(Random.Long());
  267    			ArrayList<Item> bonesItems = Bones.get();
  268    			if (bonesItems != null) {
--- 275–279. sor ---
  275    				}
  276    			}
  277 >> 		Random.popGenerator();
  278    	}
  279    
--- 293–297. sor ---
  293    			return -1;
  294    		} else {
  295 >> 			return Random.element(candidates);
  296    		}
  297    	}
```

#### RNG-audit: `levels/CityLevel.java` (3 találat)

```java
--- 100–104. sor ---
  100    		if (forceMax) return 8;
  101    		//6 to 8, average 7
  102 >> 		return 6+Random.chances(new float[]{1, 3, 1});
  103    	}
  104    
--- 107–111. sor ---
  107    		if (forceMax) return 3;
  108    		//2 to 3, average 2.33
  109 >> 		return 2 + Random.chances(new float[]{2, 1});
  110    	}
  111    
--- 359–363. sor ---
  359    
  360    			color( 0x000000 );
  361 >> 			speed.set( Random.Float( -2, 4 ), -Random.Float( 3, 6 ) );
  362    		}
  363    
```

#### RNG-audit: `levels/DeadEndLevel.java` (2 találat)

```java
--- 106–110. sor ---
  106    	@Override
  107    	protected void createItems() {
  108 >> 		Random.pushGenerator(Random.Long());
  109    			ArrayList<Item> bonesItems = Bones.get();
  110    			if (bonesItems != null) {
--- 113–117. sor ---
  113    				}
  114    			}
  115 >> 		Random.popGenerator();
  116    	}
  117    
```

#### RNG-audit: `levels/HallsBossLevel.java` (13 találat)

```java
--- 114–125. sor ---
  114    
  115    			if (i == 0 || i == 4){
  116 >> 				top = Random.IntRange(ROOM_TOP-1, ROOM_TOP+3);
  117 >> 				bottom = Random.IntRange(ROOM_BOTTOM+2, ROOM_BOTTOM+6);
  118    			} else if (i == 1 || i == 3){
  119 >> 				top = Random.IntRange(ROOM_TOP-5, ROOM_TOP-1);
  120 >> 				bottom = Random.IntRange(ROOM_BOTTOM+6, ROOM_BOTTOM+10);
  121    			} else {
  122 >> 				top = Random.IntRange(ROOM_TOP-6, ROOM_TOP-3);
  123 >> 				bottom = Random.IntRange(ROOM_BOTTOM+8, ROOM_BOTTOM+12);
  124    			}
  125    
--- 139–143. sor ---
  139    		for (int i = 0; i < length(); i++) {
  140    			if (map[i] == Terrain.EMPTY && patch[i]) {
  141 >> 				map[i] = distance(i, bossPos)+Random.Int(5) >= 10 ? Terrain.REGION_DECO : Terrain.STATUE;
  142    			}
  143    		}
--- 155–159. sor ---
  155    
  156    		for (int i = 0; i < length(); i++) {
  157 >> 			if (map[i] == Terrain.EMPTY && Random.Int(4) == 0) {
  158    				map[i] = Terrain.EMPTY_DECO;
  159    			}
--- 183–187. sor ---
  183    
  184    		for (int i = 0; i < length(); i++) {
  185 >> 			if (map[i] == Terrain.REGION_DECO && Random.Int(2) == 0) {
  186    				map[i] = Terrain.REGION_DECO_ALT;
  187    			}
--- 207–211. sor ---
  207    	@Override
  208    	protected void createItems() {
  209 >> 		Random.pushGenerator(Random.Long());
  210    			ArrayList<Item> bonesItems = Bones.get();
  211    			if (bonesItems != null) {
--- 218–222. sor ---
  218    				}
  219    			}
  220 >> 		Random.popGenerator();
  221    	}
  222    
--- 236–240. sor ---
  236    			return -1;
  237    		} else {
  238 >> 			return Random.element(candidates);
  239    		}
  240    	}
--- 274–278. sor ---
  274    			Char ch = Actor.findChar(boss.pos);
  275    			if (!candidates.isEmpty()){
  276 >> 				ch.pos = Random.element(candidates);
  277    			} else {
  278    				ch.pos = boss.pos+2*width;
```

#### RNG-audit: `levels/HallsLevel.java` (6 találat)

```java
--- 98–102. sor ---
   98    		if (forceMax) return 9;
   99    		//8 to 9, average 8.33
  100 >> 		return 8+Random.chances(new float[]{2, 1});
  101    	}
  102    
--- 105–109. sor ---
  105    		if (forceMax) return 3;
  106    		//2 to 3, average 2.5
  107 >> 		return 2 + Random.chances(new float[]{1, 1});
  108    	}
  109    
--- 213–217. sor ---
  213    			this.pos = pos;
  214    
  215 >> 			delay = Random.Float( 2 );
  216    		}
  217    
--- 230–239. sor ---
  230    				if ((delay -= Game.elapsed) <= 0) {
  231    
  232 >> 					delay = Random.Float( 2 );
  233    
  234    					PointF p = DungeonTilemap.tileToWorld( pos );
  235    					((FireParticle)recycle( FireParticle.class )).reset(
  236 >> 						p.x + Random.Float( DungeonTilemap.SIZE ),
  237 >> 						p.y + Random.Float( DungeonTilemap.SIZE ) );
  238    				}
  239    			}
```

#### RNG-audit: `levels/LastLevel.java` (2 találat)

```java
--- 126–130. sor ---
  126    
  127    		for (int i=0; i < length(); i++) {
  128 >> 			if (map[i] == Terrain.EMPTY && Random.Int( 5 ) == 0) {
  129    				map[i] = Terrain.EMPTY_DECO;
  130    			}
--- 185–189. sor ---
  185    			return -1;
  186    		} else {
  187 >> 			return Random.element(candidates);
  188    		}
  189    	}
```

#### RNG-audit: `levels/LastShopLevel.java` (3 találat)

```java
--- 119–123. sor ---
  119    	@Override
  120    	protected void createItems() {
  121 >> 		Random.pushGenerator(Random.Long());
  122    			ArrayList<Item> bonesItems = Bones.get();
  123    			if (bonesItems != null) {
--- 130–134. sor ---
  130    				}
  131    			}
  132 >> 		Random.popGenerator();
  133    	}
  134    
--- 148–152. sor ---
  148    			return -1;
  149    		} else {
  150 >> 			return Random.element(candidates);
  151    		}
  152    	}
```

#### RNG-audit: `levels/Level.java` (14 találat)

```java
--- 215–219. sor ---
  215    	public void create() {
  216    
  217 >> 		Random.pushGenerator( Dungeon.seedCurDepth() );
  218    
  219    		//TODO maybe just make this part of RegularLevel?
--- 254–260. sor ---
  254    
  255    			if (Dungeon.depth > 1) {
  256 >> 				//50% chance of getting a level feeling
  257 >> 				//~7.15% chance for each feeling
  258 >> 				switch (Random.Int( 14 )) {
  259    					case 0:
  260    						feeling = Feeling.CHASM;
--- 281–288. sor ---
  281    						break;
  282    					default:
  283 >> 						//if-else statements are fine here as only one chance can be above 0 at a time
  284 >> 						if (Random.Float() < MossyClump.overrideNormalLevelChance()){
  285    							feeling = MossyClump.getNextFeeling();
  286 >> 						} else if (Random.Float() < TrapMechanism.overrideNormalLevelChance()) {
  287    							feeling = TrapMechanism.getNextFeeling();
  288    						} else {
--- 314–318. sor ---
  314    		createItems();
  315    
  316 >> 		Random.popGenerator();
  317    	}
  318    
--- 773–777. sor ---
  773    			}
  774    
  775 >> 			cell = Random.Int( length() );
  776    
  777    		} while ((Dungeon.level == this && heroFOV[cell])
--- 785–789. sor ---
  785    		int cell;
  786    		do {
  787 >> 			cell = Random.Int( length() );
  788    		} while (!passable[cell]
  789    				|| (Char.hasProp(ch, Char.Property.LARGE) && !openSpace[cell]));
--- 812–816. sor ---
  812    			}
  813    
  814 >> 			Item item = Random.element(itemsToSpawn);
  815    			itemsToSpawn.remove(item);
  816    			return item;
--- 1004–1008. sor ---
 1004    			int n;
 1005    			do {
 1006 >> 				n = cell + PathFinder.NEIGHBOURS8[Random.Int( 8 )];
 1007    			} while (!passable[n] && !avoid[n]);
 1008    			return drop( item, n );
--- 1261–1269. sor ---
 1261    		if (plant != null) {
 1262    			if (bubble != null){
 1263 >> 				Sample.INSTANCE.play(Assets.Sounds.TRAMPLE, 1, Random.Float( 0.96f, 1.05f ) );
 1264    				bubble.setDelayedPress(cell);
 1265    
 1266    			} else if (timeFreeze != null){
 1267 >> 				Sample.INSTANCE.play(Assets.Sounds.TRAMPLE, 1, Random.Float( 0.96f, 1.05f ) );
 1268    				timeFreeze.setDelayedPress(cell);
 1269    
```

#### RNG-audit: `levels/MiningLevel.java` (4 találat)

```java
--- 106–110. sor ---
  106    		}
  107    
  108 >> 		rooms = Random.NormalIntRange(6, 8);
  109    		for (int i = 0; i < rooms; i++){
  110    			s = new MineSmallRoom();
--- 145–149. sor ---
  145    	protected Painter painter() {
  146    		return new MiningLevelPainter()
  147 >> 				.setGold(Random.NormalIntRange(45, 47))
  148    				.setWater(Blacksmith.Quest.Type() == Blacksmith.Quest.FUNGI ? 0.1f : 0.35f, 6)
  149    				.setGrass(Blacksmith.Quest.Type() == Blacksmith.Quest.FUNGI ? 0.65f : 0.10f, 3);
--- 178–182. sor ---
  178    	@Override
  179    	protected void createItems() {
  180 >> 		Random.pushGenerator(Random.Long());
  181    			ArrayList<Item> bonesItems = Bones.get();
  182    			if (bonesItems != null) {
--- 190–194. sor ---
  190    				}
  191    			}
  192 >> 		Random.popGenerator();
  193    
  194    		int cell = randomDropCell();
```

#### RNG-audit: `levels/Patch.java` (2 találat)

```java
--- 54–58. sor ---
   54    
   55    		for (int i=0; i < length; i++) {
   56 >> 			off[i] = Random.Float() < fill;
   57    			if (off[i]) fillDiff++;
   58    		}
--- 127–131. sor ---
  127    				// try length/10 times to find a cell we can grow from, and not start a new patch/hole
  128    				do {
  129 >> 					cell = Random.Int(1, w - 1) + Random.Int(1, h - 1) * w;
  130    					tries++;
  131    				} while (off[cell] != growing && tries * 10 < length);
```

#### RNG-audit: `levels/PrisonBossLevel.java` (11 találat)

```java
--- 382–386. sor ---
  382    	//randomly places up to 5 cages on tiles that are aside walls (but not torches or doors!)
  383    	public void addCagesToCells(){
  384 >> 		Random.pushGenerator(Dungeon.seedCurDepth());
  385    			for (int i = 0; i < 5; i++){
  386    				int cell = randomPrisonCellPos();
--- 396–400. sor ---
  396    			}
  397    
  398 >> 		Random.popGenerator();
  399    	}
  400    
--- 422–426. sor ---
  422    
  423    					if (!candidates.isEmpty()){
  424 >> 						tenguPos = Random.element(candidates);
  425    					//if there are no adjacent cells, wait and do nothing
  426    					} else {
--- 597–601. sor ---
  597    	@Override
  598    	protected void createItems() {
  599 >> 		Random.pushGenerator(Random.Long());
  600    			ArrayList<Item> bonesItems = Bones.get();
  601    			if (bonesItems != null) {
--- 608–612. sor ---
  608    				}
  609    			}
  610 >> 		Random.popGenerator();
  611    
  612    		int pos;
--- 633–645. sor ---
  633    
  634    	private int randomPrisonCellPos(){
  635 >> 		Rect room = startCells[Random.Int(startCells.length)];
  636    
  637 >> 		return Random.IntRange(room.left+1, room.right-2)
  638 >> 				+ width()*Random.IntRange(room.top+1, room.bottom-2);
  639    	}
  640    
  641    	public int randomTenguCellPos(){
  642 >> 		return Random.IntRange(tenguCell.left+1, tenguCell.right-2)
  643 >> 				+ width()*Random.IntRange(tenguCell.top+1, tenguCell.bottom-2);
  644    	}
  645    
--- 735–739. sor ---
  735    			return -1;
  736    		} else {
  737 >> 			return Random.element(candidates);
  738    		}
  739    	}
```

#### RNG-audit: `levels/PrisonLevel.java` (2 találat)

```java
--- 96–100. sor ---
   96    		if (forceMax) return 6;
   97    		//5 to 6, average 5.5
   98 >> 		return 5+Random.chances(new float[]{1, 1});
   99    	}
  100    
--- 103–107. sor ---
  103    		if (forceMax) return 3;
  104    		//1 to 3, average 2.0
  105 >> 		return 1+Random.chances(new float[]{1, 3, 1});
  106    	}
  107    
```

#### RNG-audit: `levels/RegularLevel.java` (46 találat)

```java
--- 108–112. sor ---
  108    
  109    		ArrayList<Room> initRooms = initRooms();
  110 >> 		Random.shuffle(initRooms);
  111    
  112    		do {
--- 175–187. sor ---
  175    
  176    	protected Builder builder(){
  177 >> 		if (Random.Int(2) == 0){
  178    			return new LoopBuilder()
  179    					.setLoopShape( 2 ,
  180 >> 							Random.Float(0f, 0.65f),
  181 >> 							Random.Float(0f, 0.50f));
  182    		} else {
  183    			return new FigureEightBuilder()
  184    					.setLoopShape( 2 ,
  185 >> 							Random.Float(0.3f, 0.8f),
  186    							0f);
  187    		}
--- 192–196. sor ---
  192    
  193    	protected int nTraps() {
  194 >> 		return Random.NormalIntRange( 2, 3 + (Dungeon.depth/5) );
  195    	}
  196    
--- 210–214. sor ---
  210    		}
  211    
  212 >> 		int mobs = 3 + Dungeon.depth % 5 + Random.Int(3);
  213    		if (feeling == Feeling.LARGE){
  214    			mobs = (int)Math.ceil(mobs * 1.33f);
--- 225–234. sor ---
  225    		for (Room room : rooms) {
  226    			if (room instanceof StandardRoom) {
  227 >> 				for (int i = 0; i < ((StandardRoom) room).mobSpawnWeight(); i++) {
  228    					stdRooms.add(room);
  229    				}
  230    			}
  231    		}
  232 >> 		Random.shuffle(stdRooms);
  233    		Iterator<Room> stdRoomIter = stdRooms.iterator();
  234    
--- 280–285. sor ---
  280    				mob = null;
  281    
  282 >> 				//chance to add a second mob to this room, except on floor 1
  283 >> 				if (Dungeon.depth > 1 && mobsToSpawn > 0 && Random.Int(4) == 0){
  284    					mob = createMob();
  285    
--- 358–362. sor ---
  358    			}
  359    
  360 >> 			Room room = Random.element( rooms );
  361    			if (room == null) {
  362    				continue;
--- 365–369. sor ---
  365    			ArrayList<Point> points = room.charPlaceablePoints(this);
  366    			if (!points.isEmpty()){
  367 >> 				cell = pointToCell(Random.element(points));
  368    				if (passable[cell] && (!Char.hasProp(ch, Char.Property.LARGE) || openSpace[cell])) {
  369    					return cell;
--- 378–382. sor ---
  378    
  379    		// drops 3/4/5 items 60%/30%/10% of the time
  380 >> 		int nItems = 3 + Random.chances(new float[]{6, 3, 1});
  381    
  382    		if (feeling == Feeling.LARGE){
--- 396–400. sor ---
  396    
  397    			Heap.Type type = null;
  398 >> 			switch (Random.Int( 20 )) {
  399    			case 0:
  400    				type = Heap.Type.SKELETON;
--- 404–410. sor ---
  404    			case 3:
  405    			case 4:
  406 >> 				//base mimic chance is 1/20, regular chest is 4/20
  407 >> 				// so each +1x mimic spawn rate converts to a 25% chance here
  408 >> 				if (Random.Float() < (MimicTooth.mimicChanceMultiplier() - 1f)/4f  && findMob(cell) == null){
  409    					mobs.add(Mimic.spawnAt(cell, toDrop));
  410    					continue;
--- 425–433. sor ---
  425    			}
  426    
  427 >> 			if ((toDrop instanceof Artifact && Random.Int(2) == 0) ||
  428 >> 					(toDrop.isUpgradable() && Random.Int(4 - toDrop.level()) == 0)){
  429    
  430    				float mimicChance = 1/10f * MimicTooth.mimicChanceMultiplier();
  431 >> 				if (Dungeon.depth > 1 && Random.Float() < mimicChance && findMob(cell) == null){
  432    					mobs.add(Mimic.spawnAt(cell, GoldenMimic.class, toDrop));
  433    				} else {
--- 470–474. sor ---
  470    		//we can use a random long for these as they will be the same longs every time
  471    
  472 >> 		Random.pushGenerator( Random.Long() );
  473    			if (Dungeon.isChallenged(Challenges.DARKNESS)){
  474    				int cell = randomDropCell();
--- 488–494. sor ---
  488    				}
  489    			}
  490 >> 		Random.popGenerator();
  491    
  492 >> 		Random.pushGenerator( Random.Long() );
  493    			ArrayList<Item> bonesItems = Bones.get();
  494    			if (bonesItems != null) {
--- 502–508. sor ---
  502    				}
  503    			}
  504 >> 		Random.popGenerator();
  505    
  506 >> 		Random.pushGenerator( Random.Long() );
  507    			DriedRose rose = Dungeon.hero.belongings.getItem( DriedRose.class );
  508    			if (rose != null && rose.isIdentified() && !rose.cursed && Ghost.Quest.completed()){
--- 524–532. sor ---
  524    				}
  525    			}
  526 >> 		Random.popGenerator();
  527    
  528    		//cached rations try to drop in a special room on floors 2/4/7, to a max of 2/3
  529    		//we increment dropped by 2 for compatibility with old saves, when the talent dropped 4/6 items
  530 >> 		Random.pushGenerator( Random.Long() );
  531    			if (Dungeon.hero.hasTalent(Talent.CACHED_RATIONS)){
  532    				Talent.CachedRationsDropped dropped = Buff.affect(Dungeon.hero, Talent.CachedRationsDropped.class);
--- 555–562. sor ---
  555    				}
  556    			}
  557 >> 		Random.popGenerator();
  558    
  559    		//guide pages
  560 >> 		Random.pushGenerator( Random.Long() );
  561    			Collection<String> allPages = Document.ADVENTURERS_GUIDE.pageNames();
  562    			ArrayList<String> missingPages = new ArrayList<>();
--- 570–576. sor ---
  570    			missingPages.remove(Document.GUIDE_SEARCHING);
  571    
  572 >> 			//chance to find a page is 0/25/50/75/100% for floors 1/2/3/4/5+
  573    			float dropChance = 0.25f*(Dungeon.depth-1);
  574 >> 			if (!missingPages.isEmpty() && Random.Float() < dropChance){
  575    				GuidePage p = new GuidePage();
  576    				p.page(missingPages.get(0));
--- 582–590. sor ---
  582    				drop( p, cell );
  583    			}
  584 >> 		Random.popGenerator();
  585    
  586    		//lore pages
  587    		//TODO a fair bit going on here, I might want to refactor/externalize this in the future
  588 >> 		Random.pushGenerator( Random.Long() );
  589    			if (Document.ADVENTURERS_GUIDE.allPagesFound()){
  590    
--- 644–654. sor ---
  644    
  645    			}
  646 >> 		Random.popGenerator();
  647    
  648    		//ebony mimics >:)
  649 >> 		Random.pushGenerator(Random.Long());
  650 >> 			if (Random.Float() < MimicTooth.ebonyMimicChance()){
  651    				ArrayList<Integer> candidateCells = new ArrayList<>();
  652 >> 				if (Random.Int(2) == 0){
  653    					for (Heap h : heaps.valueList()){
  654    						if (h.type == Heap.Type.HEAP
--- 661–665. sor ---
  661    
  662    				if (candidateCells.isEmpty()) {
  663 >> 					if (Random.Int(5) == 0 && findMob(exit()) == null) {
  664    						candidateCells.add(exit());
  665    					} else {
--- 672–683. sor ---
  672    				}
  673    
  674 >> 				int pos = Random.element(candidateCells);
  675    				mobs.add(Mimic.spawnAt(pos, EbonyMimic.class, false));
  676    			}
  677 >> 		Random.popGenerator();
  678    
  679    		//extra spyglass loot
  680 >> 		Random.pushGenerator(Random.Long());
  681 >> 			int items = (int)(Random.Float() + CrackedSpyglass.extraLootChance());
  682    			for (int i = 0; i < items; i++){
  683    				int cell = randomDropCell();
--- 688–692. sor ---
  688    				drop( Generator.randomUsingDefaults(), cell).hidden = true;
  689    			}
  690 >> 		Random.popGenerator();
  691    
  692    	}
--- 706–710. sor ---
  706    
  707    	protected Room randomRoom( Class<?extends Room> type ) {
  708 >> 		Random.shuffle( rooms );
  709    		return room( type );
  710    	}
--- 781–785. sor ---
  781    
  782    					if (!candidates.isEmpty()){
  783 >> 						return Random.element(candidates);
  784    					}
  785    				}
```

#### RNG-audit: `levels/SewerBossLevel.java` (5 találat)

```java
--- 108–117. sor ---
  108    		if (forceMax) return 3;
  109    		//2 to 3, average 2.5
  110 >> 		return 2+Random.chances(new float[]{1, 1});
  111    	}
  112    
  113    	protected Builder builder(){
  114    		return new FigureEightBuilder()
  115 >> 				.setLoopShape( 2 , Random.Float(0.3f, 0.8f), 0f)
  116    				.setPathLength(1f, new float[]{1})
  117    				.setTunnelLength(new float[]{1, 2}, new float[]{1});
--- 140–144. sor ---
  140    	@Override
  141    	protected void createItems() {
  142 >> 		Random.pushGenerator(Random.Long());
  143    			ArrayList<Item> bonesItems = Bones.get();
  144    			if (bonesItems != null) {
--- 151–155. sor ---
  151    				}
  152    			}
  153 >> 		Random.popGenerator();
  154    	}
  155    
--- 170–174. sor ---
  170    			return -1;
  171    		} else {
  172 >> 			return Random.element(candidates);
  173    		}
  174    	}
```

#### RNG-audit: `levels/SewerLevel.java` (5 találat)

```java
--- 89–93. sor ---
   89    		if (forceMax) return 6;
   90    		//4 to 6, average 5
   91 >> 		return 4+Random.chances(new float[]{1, 3, 1});
   92    	}
   93    
--- 96–100. sor ---
   96    		if (forceMax) return 2;
   97    		//1 to 2, average 1.8
   98 >> 		return 1+Random.chances(new float[]{1, 4});
   99    	}
  100    
--- 279–283. sor ---
  279    					if (ripple != null) {
  280    						ripple.y -= DungeonTilemap.SIZE / 2;
  281 >> 						rippleDelay = Random.Float(0.4f, 0.6f);
  282    					}
  283    				}
--- 294–298. sor ---
  294    			am = 0.5f;
  295    
  296 >> 			color( ColorMath.random( 0xb6ccc2, 0x3b6653 ) );
  297    			size( 2 );
  298    		}
--- 304–308. sor ---
  304    			this.y = y;
  305    
  306 >> 			speed.set( Random.Float( -2, +2 ), 0 );
  307    
  308    			left = lifespan = 0.4f;
```

#### RNG-audit: `levels/VaultLevel.java` (1 találat)

```java
--- 69–73. sor ---
   69    
   70    		for (int i = 0; i < 10; i++){
   71 >> 			Item item = Generator.randomUsingDefaults(Random.oneOf(
   72    					Generator.Category.WEP_T2, Generator.Category.WEP_T2,
   73    					Generator.Category.ARMOR, Generator.Category.ARMOR,
```

#### RNG-audit: `levels/builders/BranchesBuilder.java` (9 találat)

```java
--- 48–56. sor ---
   48    
   49    		if (shop != null){
   50 >> 			placeRoom(branchable, entrance, shop, Random.Float(360f));
   51    		}
   52    
   53    		//we place up to 2 or 3 main path rooms first so that levelgen has a starting point for branches
   54 >> 		int mainBranchRooms = Math.max(Random.Int(2, 3), mainPathRooms.size());
   55    		float[] pathTunnels = pathTunnelChances.clone();
   56    		for (int i = 1; i < mainBranchRooms; i++){
--- 58–65. sor ---
   58    			Room r = mainPathRooms.get(0);
   59    
   60 >> 			int tunnels = Random.chances(pathTunnels);
   61    			if (tunnels == -1){
   62    				pathTunnels = pathTunnelChances.clone();
   63 >> 				tunnels = Random.chances(pathTunnels);
   64    			}
   65    			pathTunnels[tunnels]--;
--- 69–73. sor ---
   69    				float result;
   70    				do {
   71 >> 					result = placeRoom(rooms, prev, t, Random.Float(360f));
   72    				} while (result == -1);
   73    				branchable.add(t);
--- 78–82. sor ---
   78    			float result;
   79    			do {
   80 >> 				result = placeRoom(rooms, prev, r, Random.Float(360f));
   81    			} while (result == -1);
   82    			branchable.add(r);
--- 98–102. sor ---
   98    			for (Room n : r.neigbours){
   99    				if (!n.connected.containsKey(r)
  100 >> 						&& Random.Float() < extraConnectionChance){
  101    					r.connect(n);
  102    				}
--- 114–120. sor ---
  114    		if (toCenter < 0) toCenter += 360f;
  115    
  116 >> 		float currAngle = Random.Float(360f);
  117    		for( int i = 0; i < 4; i ++){
  118 >> 			float newAngle = Random.Float(360f);
  119    			if (Math.abs(toCenter - newAngle) < Math.abs(toCenter - currAngle)){
  120    				currAngle = newAngle;
```

#### RNG-audit: `levels/builders/Builder.java` (1 találat)

```java
--- 123–127. sor ---
  123    
  124    				//reduce by as little as possible to resolve the collision
  125 >> 				if (wDiff < hDiff || wDiff == hDiff && Random.Int(2) == 0){
  126    					if (closestRoom.left >= start.x && closestRoom.left < space.right) space.right = closestRoom.left;
  127    					if (closestRoom.right <= start.x && closestRoom.right > space.left) space.left = closestRoom.right;
```

#### RNG-audit: `levels/builders/FigureEightBuilder.java` (14 találat)

```java
--- 97–104. sor ---
   97    		multiConnections.remove(landmarkRoom);
   98    
   99 >> 		float startAngle = Random.Float(0, 360);
  100    
  101    		int roomsOnFirstLoop = mainPathRooms.size()/2;
  102 >> 		if (mainPathRooms.size() % 2 == 1) roomsOnFirstLoop += Random.Int(2);
  103    
  104    		ArrayList<Room> roomsToLoop = (ArrayList<Room>) mainPathRooms.clone();
--- 117–124. sor ---
  117    			firstLoop.add(r);
  118    
  119 >> 			int tunnels = Random.chances(pathTunnels);
  120    			if (tunnels == -1){
  121    				pathTunnels = pathTunnelChances.clone();
  122 >> 				tunnels = Random.chances(pathTunnels);
  123    			}
  124    			pathTunnels[tunnels]--;
--- 137–144. sor ---
  137    			secondLoop.add(r);
  138    
  139 >> 			int tunnels = Random.chances(pathTunnels);
  140    			if (tunnels == -1){
  141    				pathTunnels = pathTunnelChances.clone();
  142 >> 				tunnels = Random.chances(pathTunnels);
  143    			}
  144    			pathTunnels[tunnels]--;
--- 162–171. sor ---
  162    					rooms.add(prev);
  163    			} else {
  164 >> 				//FIXME this is lazy, there are ways to do this without relying on chance
  165    				return null;
  166    			}
  167    		}
  168    
  169 >> 		//FIXME this is still fairly chance reliant
  170    		// should just write a general function for stitching two rooms together in builder
  171    		while (!prev.connect(landmarkRoom)){
--- 190–199. sor ---
  190    					rooms.add(prev);
  191    			} else {
  192 >> 				//FIXME this is lazy, there are ways to do this without relying on chance
  193    				return null;
  194    			}
  195    		}
  196    
  197 >> 		//FIXME this is still fairly chance reliant
  198    		// should just write a general function for stitching two rooms together in builder
  199    		while (!prev.connect(landmarkRoom)){
--- 212–216. sor ---
  212    			int tries = 10;
  213    			do {
  214 >> 				angle = placeRoom(rooms, entrance, shop, Random.Float(360f));
  215    				tries--;
  216    			} while (angle == -1 && tries >= 0);
--- 251–255. sor ---
  251    			for (Room n : r.neigbours){
  252    				if (!n.connected.containsKey(r)
  253 >> 						&& Random.Float() < extraConnectionChance){
  254    					r.connect(n);
  255    				}
--- 275–281. sor ---
  275    			if (toCenter < 0) toCenter += 360f;
  276    
  277 >> 			float currAngle = Random.Float(360f);
  278    			for( int i = 0; i < 4; i ++){
  279 >> 				float newAngle = Random.Float(360f);
  280    				if (Math.abs(toCenter - newAngle) < Math.abs(toCenter - currAngle)){
  281    					currAngle = newAngle;
```

#### RNG-audit: `levels/builders/GridBuilder.java` (9 találat)

```java
--- 40–44. sor ---
   40    	public static int ROOM_SIZE = 11;
   41    
   42 >> 	//each adjacency is processed twice, so this gives a ~50% chance to connect two adjacent rooms
   43    	protected float extraConnectionChance = 0.30f;
   44    
--- 98–102. sor ---
   98    
   99    		PointF aimCenter = new PointF();
  100 >> 		aimCenter.polar(Random.Float(PointF.PI2), Random.Float(2, 4));
  101    
  102    		//use a sparse array to track room positions, with a mapping of x + 1000*y = cell
--- 143–147. sor ---
  143    				}
  144    				int[] keys = gridCells.keyArray();
  145 >> 				int nIdx = keys[Random.Int(keys.length)];
  146    				Room n =  gridCells.get(nIdx, null);
  147    				int rIdx = nIdx;
--- 150–156. sor ---
  150    				float dist = (float) Math.sqrt(Math.pow(xDiff, 2) + Math.pow(yDiff, 2));
  151    				//farther out from the center = more likely to pull to center
  152 >> 				// 67-100% chance to pull to center at 0-4 tiles of distance
  153    				//also always go toward center on first room placement
  154 >> 				if (Random.Float(12) < 8+dist || (placed.size() == 1)){
  155    					if (Math.abs(xDiff) >= Math.abs(yDiff)){
  156    						if (xDiff > 0){
--- 171–175. sor ---
  171    					}
  172    				} else {
  173 >> 					switch (Random.Int(4)) {
  174    						case 0:
  175    							rIdx += 1;
--- 205–210. sor ---
  205    							//randomly place the room within available space.
  206    							// We could do more with this probably, e.g. preferred DIR
  207 >> 							x = space.left + Random.Int(excessWidth+1);
  208 >> 							y = space.top + Random.Int(excessHeight+1);
  209    							rIdx = getIdx(x, y);
  210    						}
--- 233–237. sor ---
  233    			for (Room n : r.neigbours){
  234    				if (!n.connected.containsKey(r)
  235 >> 						&& Random.Float() < extraConnectionChance){
  236    					r.connect(n);
  237    				}
```

#### RNG-audit: `levels/builders/LineBuilder.java` (6 találat)

```java
--- 40–44. sor ---
   40    		}
   41    
   42 >> 		float direction = Random.Float(0, 360);
   43    		ArrayList<Room> branchable = new ArrayList<>();
   44    
--- 59–66. sor ---
   59    			Room r = mainPathRooms.get(i);
   60    
   61 >> 			int tunnels = Random.chances(pathTunnels);
   62    			if (tunnels == -1){
   63    				pathTunnels = pathTunnelChances.clone();
   64 >> 				tunnels = Random.chances(pathTunnels);
   65    			}
   66    			pathTunnels[tunnels]--;
--- 68–72. sor ---
   68    			for (int j = 0; j < tunnels; j++){
   69    				ConnectionRoom t = ConnectionRoom.createRoom();
   70 >> 				placeRoom(rooms, prev, t, direction + Random.Float(-pathVariance, pathVariance));
   71    				branchable.add(t);
   72    				rooms.add(t);
--- 74–78. sor ---
   74    			}
   75    
   76 >> 			placeRoom(rooms, prev, r, direction + Random.Float(-pathVariance, pathVariance));
   77    			branchable.add(r);
   78    			prev = r;
--- 92–96. sor ---
   92    			for (Room n : r.neigbours){
   93    				if (!n.connected.containsKey(r)
   94 >> 						&& Random.Float() < extraConnectionChance){
   95    					r.connect(n);
   96    				}
```

#### RNG-audit: `levels/builders/LoopBuilder.java` (9 találat)

```java
--- 82–86. sor ---
   82    		entrance.setPos(0, 0);
   83    
   84 >> 		float startAngle = Random.Float(0, 360);
   85    
   86    		mainPathRooms.add(0, entrance);
--- 92–99. sor ---
   92    			loop.add(r);
   93    
   94 >> 			int tunnels = Random.chances(pathTunnels);
   95    			if (tunnels == -1){
   96    				pathTunnels = pathTunnelChances.clone();
   97 >> 				tunnels = Random.chances(pathTunnels);
   98    			}
   99    			pathTunnels[tunnels]--;
--- 114–123. sor ---
  114    					rooms.add(prev);
  115    			} else {
  116 >> 				//FIXME this is lazy, there are ways to do this without relying on chance
  117    				return null;
  118    			}
  119    		}
  120    
  121 >> 		//FIXME this is still fairly chance reliant
  122    		// should just write a general function for stitching two rooms together in builder
  123    		while (!prev.connect(entrance)){
--- 136–140. sor ---
  136    			int tries = 10;
  137    			do {
  138 >> 				angle = placeRoom(loop, entrance, shop, Random.Float(360f));
  139    				tries--;
  140    			} while (angle == -1 && tries >= 0);
--- 165–169. sor ---
  165    			for (Room n : r.neigbours){
  166    				if (!n.connected.containsKey(r)
  167 >> 						&& Random.Float() < extraConnectionChance){
  168    					r.connect(n);
  169    				}
--- 183–189. sor ---
  183    			if (toCenter < 0) toCenter += 360f;
  184    
  185 >> 			float currAngle = Random.Float(360f);
  186    			for( int i = 0; i < 4; i ++){
  187 >> 				float newAngle = Random.Float(360f);
  188    				if (Math.abs(toCenter - newAngle) < Math.abs(toCenter - currAngle)){
  189    					currAngle = newAngle;
```

#### RNG-audit: `levels/builders/RegularBuilder.java` (14 találat)

```java
--- 49–53. sor ---
   49    	//path length is the percentage of pathable rooms that are on the main path
   50    	protected float pathLength = 0.25f;
   51 >> 	//The chance weights for extra rooms to be added to the path
   52    	protected float[] pathLenJitterChances = new float[]{0, 0, 0, 1};
   53    	//default is 25% of multi connection rooms, plus 3
--- 68–76. sor ---
   68    	}
   69    
   70 >> 	//each adjacency is processed twice, so this gives a ~50% chance to connect two adjacent rooms
   71    	protected float extraConnectionChance = 0.30f;
   72    
   73 >> 	public RegularBuilder setExtraConnectionChance( float chance ){
   74 >> 		extraConnectionChance = chance;
   75    		return this;
   76    	}
--- 110–121. sor ---
  110    		}
  111    
  112 >> 		//this weights larger rooms to be much more likely to appear in the main loop, by placing them earlier in the multiconnections list
  113    		weightRooms(multiConnections);
  114 >> 		Random.shuffle(multiConnections);
  115    		multiConnections = new ArrayList<>(new LinkedHashSet<>(multiConnections));
  116    		//shuffle one more time to ensure that the actual ordering of the path doesn't put big rooms early
  117 >> 		Random.shuffle(multiConnections);
  118    
  119 >> 		int roomsOnMainPath = (int)(multiConnections.size()*pathLength) + Random.chances(pathLenJitterChances);
  120    
  121    		while (roomsOnMainPath > 0 && !multiConnections.isEmpty()){
--- 164–174. sor ---
  164    
  165    			do {
  166 >> 				curr = Random.element(branchable);
  167    			} while( r instanceof SecretRoom && curr instanceof ConnectionRoom);
  168    
  169 >> 			int connectingRooms = Random.chances(connectionChances);
  170    			if (connectingRooms == -1){
  171    				connectionChances = connChances.clone();
  172 >> 				connectingRooms = Random.chances(connectionChances);
  173    			}
  174    			connectionChances[connectingRooms]--;
--- 223–229. sor ---
  223    
  224    			for (int j = 0; j <connectingRoomsThisBranch.size(); j++){
  225 >> 				if (Random.Int(3) <= 1) branchable.add(connectingRoomsThisBranch.get(j));
  226    			}
  227 >> 			if (r.maxConnections(Room.ALL) > 1 && Random.Int(3) == 0) {
  228    				if (r instanceof StandardRoom){
  229    					for (int j = 0; j < ((StandardRoom) r).connectionWeight(); j++){
--- 242–246. sor ---
  242    
  243    	protected float randomBranchAngle( Room r ){
  244 >> 		return Random.Float(360f);
  245    	}
  246    
```

#### RNG-audit: `levels/features/Chasm.java` (2 találat)

```java
--- 147–153. sor ---
  147    
  148    		//The lower the hero's HP, the more bleed and the less upfront damage.
  149 >> 		//Hero has a 50% chance to bleed out at 66% HP, and begins to risk instant-death at 25%
  150    		Buff.affect( hero, Bleeding.class).set( Math.round(hero.HT / (6f + (6f*(hero.HP/(float)hero.HT)))), Chasm.class);
  151 >> 		hero.damage( Math.max( hero.HP / 2, Random.NormalIntRange( hero.HP / 2, hero.HT / 4 )), new Chasm() );
  152    	}
  153    
```

#### RNG-audit: `levels/features/HighGrass.java` (7 találat)

```java
--- 101–107. sor ---
  101    						//If we're behind: 1/10, if we're on page: 1/30, if we're ahead: 1/90
  102    						boolean droppingBerry = false;
  103 >> 						if (Dungeon.depth > targetFloor) droppingBerry = Random.Int(10) == 0;
  104 >> 						else if (Dungeon.depth == targetFloor) droppingBerry = Random.Int(30) == 0;
  105 >> 						else if (Dungeon.depth < targetFloor) droppingBerry = Random.Int(90) == 0;
  106    
  107    						if (droppingBerry) {
--- 117–121. sor ---
  117    			if (Dungeon.level instanceof MiningLevel
  118    					&& Blacksmith.Quest.Type() == Blacksmith.Quest.FUNGI
  119 >> 					&& Random.Int(3) != 0){
  120    				naturalismLevel = -1;
  121    			}
--- 133–138. sor ---
  133    				lootChance *= PetrifiedSeed.grassLootMultiplier();
  134    
  135 >> 				if (Random.Float() < lootChance) {
  136 >> 					if (Random.Float() < PetrifiedSeed.stoneInsteadOfSeedChance()) {
  137    						level.drop(Generator.randomUsingDefaults(Generator.Category.STONE), pos).sprite.drop();
  138    					} else {
--- 149–153. sor ---
  149    				}
  150    
  151 >> 				if (Random.Float() < lootChance) {
  152    					level.drop(new Dewdrop(), pos).sprite.drop();
  153    				}
```

#### RNG-audit: `levels/features/LevelTransition.java` (2 találat)

```java
--- 116–121. sor ---
  116    	public Point center() {
  117    		return new Point(
  118 >> 				(left + right) / 2 + (((right - left) % 2) == 1 ? Random.Int( 2 ) : 0),
  119 >> 				(top + bottom) / 2 + (((bottom - top) % 2) == 1 ? Random.Int( 2 ) : 0) );
  120    	}
  121    
```

#### RNG-audit: `levels/features/Maze.java` (6 találat)

```java
--- 82–87. sor ---
   82    			//find a random wall point
   83    			do {
   84 >> 				x = Random.Int(maze.length);
   85 >> 				y = Random.Int(maze[0].length);
   86    			} while (!maze[x][y]);
   87    
--- 99–103. sor ---
   99    					maze[x][y] = FILLED;
  100    					moves++;
  101 >> 				} while (Random.Int(moves) == 0 && checkValidMove(maze, x, y, mov));
  102    
  103    			}
--- 111–115. sor ---
  111    
  112    		//attempts to move up
  113 >> 		if (Random.Int(4) == 0 && //1 in 4 chance
  114    				checkValidMove(maze, x, y, new int[]{0, -1})){
  115    			return new int[]{0, -1};
--- 117–121. sor ---
  117    
  118    		//attempts to move right
  119 >> 		if (Random.Int(3) == 0 && //1 in 3 chance
  120    				checkValidMove(maze, x, y, new int[]{1, 0})){
  121    			return new int[]{1, 0};
--- 123–127. sor ---
  123    
  124    		//attempts to move down
  125 >> 		if (Random.Int(2) == 0 && //1 in 2 chance
  126    				checkValidMove(maze, x, y, new int[]{0, 1})){
  127    			return new int[]{0, 1};
```

#### RNG-audit: `levels/painters/CavesPainter.java` (8 találat)

```java
--- 43–47. sor ---
   43    			for (Room n : r.neigbours) {
   44    				if (!r.connected.containsKey( n )) {
   45 >> 					mergeRooms(level, r, n, null, Random.Int(3) == 0 ? Terrain.REGION_DECO : Terrain.CHASM);
   46    				}
   47    			}
--- 59–65. sor ---
   59    			int s = room.square();
   60    
   61 >> 			//for each corner, we have a chance to fill based on room size
   62    			//but not if filling that corner replaces solid terrain, blocks a connection, or places a visible trap next to a wall
   63 >> 			if (Random.Int( s ) > 8) {
   64    				int corner = (room.left + 1) + (room.top + 1) * w;
   65    				if ((Terrain.flags[map[corner]] & Terrain.SOLID) == 0
--- 72–76. sor ---
   72    			}
   73    
   74 >> 			if (Random.Int( s ) > 8) {
   75    				int corner = (room.right - 1) + (room.top + 1) * w;
   76    				if ((Terrain.flags[map[corner]] & Terrain.SOLID) == 0
--- 83–87. sor ---
   83    			}
   84    
   85 >> 			if (Random.Int( s ) > 8) {
   86    				int corner = (room.left + 1) + (room.bottom - 1) * w;
   87    				if ((Terrain.flags[map[corner]] & Terrain.SOLID) == 0
--- 94–98. sor ---
   94    			}
   95    
   96 >> 			if (Random.Int( s ) > 8) {
   97    				int corner = (room.right - 1) + (room.bottom - 1) * w;
   98    				if ((Terrain.flags[map[corner]] & Terrain.SOLID) == 0
--- 122–126. sor ---
  122    					n++;
  123    				}
  124 >> 				if (Random.Int( 6 ) <= n) {
  125    					map[i] = Terrain.EMPTY_DECO;
  126    				}
--- 140–144. sor ---
  140    			if (map[i] == Terrain.WALL &&
  141    					DungeonTileSheet.floorTile(map[i + w])
  142 >> 					&& Random.Int( 4 ) == 0) {
  143    				map[i] = Terrain.WALL_DECO;
  144    			}
```

#### RNG-audit: `levels/painters/CityPainter.java` (2 találat)

```java
--- 42–51. sor ---
   42    		for (int i=0; i < l - w; i++) {
   43    
   44 >> 			if (map[i] == Terrain.EMPTY && Random.Int( 10 ) == 0) {
   45    				map[i] = Terrain.EMPTY_DECO;
   46    
   47    			} else if (map[i] == Terrain.WALL
   48    					&& !DungeonTileSheet.wallStitcheable(map[i + w])
   49 >> 					&& Random.Int( 21 - Dungeon.depth ) == 0) {
   50    				map[i] = Terrain.WALL_DECO;
   51    			}
```

#### RNG-audit: `levels/painters/HallsPainter.java` (4 találat)

```java
--- 49–53. sor ---
   49    				}
   50    
   51 >> 				if (Random.Int( 80 ) < count) {
   52    					map[i] = Terrain.EMPTY_DECO;
   53    				}
--- 56–64. sor ---
   56    			if (map[i] == Terrain.WALL &&
   57    					map[i-1] != Terrain.WALL_DECO && map[i-w] != Terrain.WALL_DECO &&
   58 >> 					Random.Int( 20 ) == 0) {
   59    
   60    				map[i] = Terrain.WALL_DECO;
   61    
   62 >> 			} else if (map[i] == Terrain.REGION_DECO && Random.Int(2) == 0){
   63    				map[i] = Terrain.REGION_DECO_ALT;
   64    			}
--- 68–72. sor ---
   68    			for (Room n : r.neigbours) {
   69    				if (!r.connected.containsKey( n )) {
   70 >> 					mergeRooms(level, r, n, null, Random.Int(3) == 0 ? Terrain.REGION_DECO : Terrain.CHASM);
   71    				}
   72    			}
```

#### RNG-audit: `levels/painters/MiningLevelPainter.java` (6 találat)

```java
--- 67–71. sor ---
   67    		int[] map = level.map;
   68    		do {
   69 >> 			Random.shuffle(rooms);
   70    			for (Room r : rooms) {
   71    
--- 88–92. sor ---
   88    
   89    				if (goldToAdd > 0 && !goldPosCandidates.isEmpty()){
   90 >> 					int pos = Random.element(goldPosCandidates);
   91    
   92    					map[pos] = Terrain.WALL_DECO;
--- 94–104. sor ---
   94    
   95    					if (goldToAdd > 0){
   96 >> 						int i = PathFinder.NEIGHBOURS4[Random.Int(4)];
   97    						if (level.insideMap(pos+i) && map[pos+i] == Terrain.WALL){
   98    							map[pos+i] = Terrain.WALL_DECO;
   99    							goldToAdd--;
  100    						}
  101 >> 						if (Random.Int(2) == 0){
  102 >> 							i = PathFinder.NEIGHBOURS4[Random.Int(4)];
  103    							if (level.insideMap(pos+i) && map[pos+i] == Terrain.WALL){
  104    								map[pos+i] = Terrain.WALL_DECO;
--- 134–138. sor ---
  134    				} else {
  135    					//some of these are randomly hidden, using the same rules as regular levels
  136 >> 					if (Random.Float() < hiddenDoorChance) {
  137    						d.type = Room.Door.Type.HIDDEN;
  138    						Graph.buildDistanceMap(rooms, r);
```

#### RNG-audit: `levels/painters/PrisonPainter.java` (7 találat)

```java
--- 58–62. sor ---
   58    				}
   59    
   60 >> 				if (Random.Float() < c) {
   61    					map[i] = Terrain.EMPTY_DECO;
   62    				}
--- 68–76. sor ---
   68    				continue;
   69    			}
   70 >> 			int chance = 15; //1/15 by default, some rooms can be more common though
   71    			if (r instanceof FissureRoom){
   72 >> 				chance = 3;
   73    			} else if (r instanceof ChasmBridgeRoom){
   74 >> 				chance = 5;
   75    			}
   76    
--- 80–84. sor ---
   80    				for (int x = r.left+1; x < r.right; x++){
   81    					if (level.map[cell] == Terrain.CHASM && level.map[cell-level.width()] == Terrain.CHASM){
   82 >> 						if (Random.Int(chance) == 0){
   83    							level.map[cell] = Terrain.REGION_DECO_ALT;
   84    						}
--- 92–96. sor ---
   92    			if (map[i] == Terrain.WALL &&
   93    					(map[i + w] == Terrain.EMPTY || map[i + w] == Terrain.EMPTY_SP) &&
   94 >> 					Random.Int( 6 ) == 0) {
   95    
   96    				map[i] = Terrain.WALL_DECO;
--- 102–106. sor ---
  102    					map[i - w] == Terrain.WALL &&
  103    					(map[i + w] == Terrain.EMPTY || map[i + w] == Terrain.EMPTY_SP) &&
  104 >> 					Random.Int( 3 ) == 0) {
  105    
  106    				map[i] = Terrain.WALL_DECO;
```

#### RNG-audit: `levels/painters/RegularPainter.java` (12 találat)

```java
--- 70–77. sor ---
   70    	private float[] trapChances;
   71    
   72 >> 	public RegularPainter setTraps(int num, Class<?>[] classes, float[] chances){
   73    		nTraps = num;
   74    		trapClasses = (Class<? extends Trap>[]) classes;
   75 >> 		trapChances = chances;
   76    		return this;
   77    	}
--- 120–124. sor ---
  120    		}
  121    
  122 >> 		Random.shuffle(rooms);
  123    
  124    		for (Room r : rooms.toArray(new Room[0])) {
--- 135–139. sor ---
  135    		//use a separate RNG here so that extra painting variance doesn't affect the rest of levelgen
  136    		//e.g. this minimizes mossy clump's effect on levelgen
  137 >> 		Random.pushGenerator(Random.Long());
  138    
  139    			if (waterFill > 0f) {
--- 151–155. sor ---
  151    			decorate( level, rooms );
  152    
  153 >> 		Random.popGenerator();
  154    
  155    		return true;
--- 176–180. sor ---
  176    					continue;
  177    				}
  178 >> 				door = new Room.Door(Random.element(doorSpots));
  179    
  180    				r.connected.put( n, door );
--- 188–192. sor ---
  188    		float hiddenDoorChance = 0;
  189    		if (Dungeon.depth > 1){
  190 >> 			//chance for a hidden door scales from 2/20 on floor 2 to 20/20 on floor 20
  191    			hiddenDoorChance = Math.min(1f, Dungeon.depth / 20f);
  192    		}
--- 215–219. sor ---
  215    
  216    				if (d.type == Room.Door.Type.REGULAR){
  217 >> 					if (Random.Float() < hiddenDoorChance) {
  218    						d.type = Room.Door.Type.HIDDEN;
  219    						//all standard rooms must have an unbroken path to all other standard rooms
--- 418–422. sor ---
  418    				}
  419    			}
  420 >> 			l.map[i] = (Random.Float() < count / 12f) ? Terrain.HIGH_GRASS : Terrain.GRASS;
  421    		}
  422    	}
--- 469–479. sor ---
  469    		for (int i = 0; i < (l.feeling == Level.Feeling.TRAPS ? 5*nTraps : nTraps); i++) {
  470    
  471 >> 			Trap trap = Reflection.newInstance(trapClasses[Random.chances( trapChances )]);
  472    
  473    			Integer trapPos;
  474    			if (trap.avoidsHallways && !validNonHallways.isEmpty()){
  475 >> 				trapPos = Random.element(validNonHallways);
  476    			} else {
  477 >> 				trapPos = Random.element(validCells);
  478    			}
  479    			//removes the integer object, not at the index
```

#### RNG-audit: `levels/painters/SewerPainter.java` (3 találat)

```java
--- 41–45. sor ---
   41    			if (map[i] == Terrain.WALL &&
   42    					map[i + w] == Terrain.WATER &&
   43 >> 					Random.Int( 4 ) == 0) {
   44    
   45    				map[i] = Terrain.WALL_DECO;
--- 51–55. sor ---
   51    					map[i - w] == Terrain.WALL &&
   52    					map[i + w] == Terrain.WATER &&
   53 >> 					Random.Int( 2 ) == 0) {
   54    
   55    				map[i] = Terrain.WALL_DECO;
--- 66–70. sor ---
   66    								(map[i - w] == Terrain.WALL ? 1 : 0);
   67    
   68 >> 				if (Random.Int( 16 ) < count * count) {
   69    					map[i] = Terrain.EMPTY_DECO;
   70    				}
```

#### RNG-audit: `levels/rooms/Room.java` (6 találat)

```java
--- 112–117. sor ---
  112    		} else {
  113    			//subtract one because rooms are inclusive to their right and bottom sides
  114 >> 			resize(Random.NormalIntRange(minW, maxW) - 1,
  115 >> 					Random.NormalIntRange(minH, maxH) - 1);
  116    			return true;
  117    		}
--- 148–153. sor ---
  148    
  149    	public Point random( int m ) {
  150 >> 		return new Point( Random.IntRange( left + m, right - m ),
  151 >> 				Random.IntRange( top + m, bottom - m ));
  152    	}
  153    
--- 159–164. sor ---
  159    	public Point center() {
  160    		return new Point(
  161 >> 				(left + right) / 2 + (((right - left) % 2) == 1 ? Random.Int( 2 ) : 0),
  162 >> 				(top + bottom) / 2 + (((bottom - top) % 2) == 1 ? Random.Int( 2 ) : 0) );
  163    	}
  164    
```

#### RNG-audit: `levels/rooms/connection/ConnectionRoom.java` (14 találat)

```java
--- 58–84. sor ---
   58    	}
   59    
   60 >> 	private static float[][] chances = new float[27][];
   61    	static {
   62 >> 		chances[1] =  new float[]{20, 1,    0, 2,       2, 1};
   63 >> 		chances[4] =  chances[3] = chances[2] = chances[1];
   64 >> 		chances[5] =  new float[]{20, 0,    0, 0,       0, 0};
   65    
   66 >> 		chances[6] =  new float[]{0, 0,     22, 3,      0, 0};
   67 >> 		chances[10] = chances[9] = chances[8] = chances[7] = chances[6];
   68    
   69 >> 		chances[11] = new float[]{12, 0,    0, 5,       5, 3};
   70 >> 		chances[15] = chances[14] = chances[13] = chances[12] = chances[11];
   71    
   72 >> 		chances[16] = new float[]{0, 0,     18, 3,      3, 1};
   73 >> 		chances[20] = chances[19] = chances[18] = chances[17] = chances[16];
   74    
   75 >> 		chances[21] = chances[5];
   76    
   77 >> 		chances[22] = new float[]{15, 4,    0, 2,       3, 2};
   78 >> 		chances[26] = chances[25] = chances[24] = chances[23] = chances[22];
   79    	}
   80    
   81    	public static ConnectionRoom createRoom(){
   82 >> 		return Reflection.newInstance(rooms.get(Random.chances(chances[Dungeon.depth])));
   83    	}
   84    }
```

#### RNG-audit: `levels/rooms/connection/TunnelRoom.java` (3 találat)

```java
--- 82–86. sor ---
   82    		if (width() >= 7 && height() >= 7 && connected.size() >= 4 && c.square() == 0){
   83    			int cell = level.pointToCell(new Point(c.left, c.top));
   84 >> 			int ofs = 2*Random.Int(4);
   85    
   86    			//check that it doesn't create and extra tile of tunnel before doing so
--- 114–119. sor ---
  114    
  115    		Point c = new Point((int)doorCenter.x / connected.size(), (int)doorCenter.y / connected.size());
  116 >> 		if (Random.Float() < doorCenter.x % 1) c.x++;
  117 >> 		if (Random.Float() < doorCenter.y % 1) c.y++;
  118    		c.x = (int)GameMath.gate(left+1, c.x, right-1);
  119    		c.y = (int)GameMath.gate(top+1, c.y, bottom-1);
```

#### RNG-audit: `levels/rooms/quest/AmbitiousImpRoom.java` (2 találat)

```java
--- 72–79. sor ---
   72    		//TODO we have imp in front for now, do we want to put him in the back?
   73    		if (entrance.x == left || entrance.x == right){
   74 >> 			npc.pos += Random.IntRange(-1, 1)*level.width();
   75    			npc.pos += entrance.x == left ? -2 : 2;
   76    		} else if (entrance.y == top || entrance.y == bottom){
   77 >> 			npc.pos += Random.IntRange(-1, 1);
   78    			npc.pos += level.width() * (entrance.y == top ? -2 : 2);
   79    		}
```

#### RNG-audit: `levels/rooms/quest/BlacksmithRoom.java` (1 találat)

```java
--- 69–73. sor ---
   69    			} while (level.map[pos] != Terrain.EMPTY_SP);
   70    			level.drop(
   71 >> 				Generator.random( Random.oneOf(
   72    					Generator.Category.ARMOR,
   73    					Generator.Category.WEAPON,
```

#### RNG-audit: `levels/rooms/quest/MassGraveRoom.java` (5 találat)

```java
--- 66–70. sor ---
   66    
   67    		//50% 1 skeleton, 50% 2 skeletons
   68 >> 		for (int i = 0; i <= Random.Int(2); i++){
   69    			Skeleton skele = new Skeleton();
   70    
--- 82–89. sor ---
   82    		items.add(new Gold(1));
   83    		items.add(new Gold(1));
   84 >> 		if (Random.Float() <= 0.3f) items.add(new Gold());
   85 >> 		if (Random.Float() <= 0.3f) items.add(new Gold());
   86 >> 		if (Random.Float() <= 0.6f) items.add(Generator.random());
   87 >> 		if (Random.Float() <= 0.3f) items.add(Generator.randomArmor());
   88    
   89    		for (Item item : items){
```

#### RNG-audit: `levels/rooms/quest/MineEntrance.java` (3 találat)

```java
--- 111–118. sor ---
  111    		} else if (Blacksmith.Quest.Type() == Blacksmith.Quest.GNOLL) {
  112    
  113 >> 			//connections to non-secret rooms have a 9/10 chance to become empty, otherwise wall
  114    			for (Room n : connected.keySet()){
  115    				if (!(n instanceof SecretRoom) && connected.get(n).type == Door.Type.REGULAR){
  116 >> 					if (Random.Int(10) == 0){
  117    						connected.get(n).set(Door.Type.EMPTY);
  118    					} else {
--- 138–142. sor ---
  138    					}
  139    					dist = GameMath.gate(1f, dist-0.5f, 5f);
  140 >> 					float val = Random.Float((float) Math.pow(dist, 2));
  141    					if (val <= 0.75f || dist <= 1) {
  142    						Painter.set(level, cell, Terrain.MINE_BOULDER);
```

#### RNG-audit: `levels/rooms/quest/MineGiantRoom.java` (4 találat)

```java
--- 53–57. sor ---
   53    
   54    	@Override
   55 >> 	public int mobSpawnWeight() {
   56    		//This room contains the boss
   57    		// so don't amp up regular enemy spawns too
--- 82–89. sor ---
   82    			Painter.fillEllipse(level, this, 3, Terrain.EMPTY);
   83    
   84 >> 			//connections to non-secret rooms have a 9/10 chance to become empty, otherwise wall
   85    			for (Room n : connected.keySet()){
   86    				if (!(n instanceof SecretRoom) && connected.get(n).type == Door.Type.REGULAR){
   87 >> 					if (Random.Int(10) == 0){
   88    						connected.get(n).set(Door.Type.EMPTY);
   89    					} else {
--- 109–113. sor ---
  109    					}
  110    					dist = GameMath.gate(1f, dist-0.5f, 3.1f);
  111 >> 					float val = Random.Float((float) Math.pow(dist, 2));
  112    					if (val <= 0.75f || dist <= 1) {
  113    						Painter.set(level, cell, Terrain.MINE_BOULDER);
```

#### RNG-audit: `levels/rooms/quest/MineLargeRoom.java` (7 találat)

```java
--- 64–68. sor ---
   64    
   65    	@Override
   66 >> 	public int mobSpawnWeight() {
   67    		//These rooms always spawn their own enemies
   68    		// so don't amp up regular enemy spawns too
--- 107–114. sor ---
  107    			Painter.fillEllipse(level, this, 3, Terrain.EMPTY);
  108    
  109 >> 			//connections to non-secret rooms have a 9/10 chance to become empty, otherwise wall
  110    			for (Room n : connected.keySet()){
  111    				if (!(n instanceof SecretRoom) && connected.get(n).type == Door.Type.REGULAR){
  112 >> 					if (Random.Int(10) == 0){
  113    						connected.get(n).set(Door.Type.EMPTY);
  114    					} else {
--- 134–138. sor ---
  134    			int guardPos;
  135    			do {
  136 >> 				guardPos = sapperPos+PathFinder.NEIGHBOURS8[Random.Int(8)];
  137    			} while (level.map[guardPos] != Terrain.EMPTY);
  138    			GnollGuard g = new GnollGuard();
--- 141–147. sor ---
  141    			s.linkPartner(g);
  142    
  143 >> 			int barricades = Random.Int(2) == 0 ? 2 : 1;
  144    			for (int i = 0; i < barricades; i ++){
  145 >> 				int barricadePos = sapperPos+PathFinder.NEIGHBOURS8[Random.Int(8)];
  146    				if (level.map[barricadePos] == Terrain.EMPTY && barricadePos != guardPos){
  147    					Painter.set(level, barricadePos, Terrain.BARRICADE);
--- 173–177. sor ---
  173    					}
  174    					dist = GameMath.gate(1f, dist-0.5f, 4f);
  175 >> 					float val = Random.Float((float) Math.pow(dist, 2));
  176    					if (val <= 0.75f || dist <= 1) {
  177    						Painter.set(level, cell, Terrain.MINE_BOULDER);
```

#### RNG-audit: `levels/rooms/quest/MineSecretRoom.java` (2 találat)

```java
--- 49–53. sor ---
   49    		} else if (Blacksmith.Quest.Type() == Blacksmith.Quest.GNOLL) {
   50    			Painter.fill( level, this, 1, Terrain.EMPTY_SP );
   51 >> 			level.drop(new DarkGold().quantity(Random.NormalIntRange(4, 5)), level.pointToCell(center())).type = Heap.Type.CHEST;
   52    			return;
   53    		} else if (Blacksmith.Quest.Type() == Blacksmith.Quest.FUNGI) {
--- 60–64. sor ---
   60    		}
   61    
   62 >> 		int goldAmount = Random.NormalIntRange(4, 5);
   63    
   64    		for (int i = 0; i < goldAmount; i++){
```

#### RNG-audit: `levels/rooms/quest/MineSmallRoom.java` (3 találat)

```java
--- 66–73. sor ---
   66    		} else if (Blacksmith.Quest.Type() == Blacksmith.Quest.GNOLL) {
   67    
   68 >> 			//connections to non-secret rooms have a 9/10 chance to become empty, otherwise wall
   69    			for (Room n : connected.keySet()){
   70    				if (!(n instanceof SecretRoom) && connected.get(n).type == Door.Type.REGULAR){
   71 >> 					if (Random.Int(10) == 0){
   72    						connected.get(n).set(Door.Type.EMPTY);
   73    					} else {
--- 93–97. sor ---
   93    					}
   94    					dist = GameMath.gate(1f, dist, 5f);
   95 >> 					float val = Random.Float((float) Math.pow(dist, 2));
   96    					if (val <= 0.75f || dist <= 1) {
   97    						Painter.set(level, cell, Terrain.MINE_BOULDER);
```

#### RNG-audit: `levels/rooms/quest/RotGardenRoom.java` (2 találat)

```java
--- 95–99. sor ---
   95    				}
   96    			}
   97 >> 			Random.shuffle(candidates);
   98    			int closestPos = 7;
   99    			while (candidates.size() > 5) {
--- 108–112. sor ---
  108    		//retry if there are no distanc candidates, or more than ~half the room is closed off
  109    		} while (candidates.isEmpty() || openCells < 35);
  110 >> 		int heartPos = Random.element(candidates);
  111    		placePlant(level, heartPos, new RotHeart());
  112    
```

#### RNG-audit: `levels/rooms/quest/vault/VaultCircleRoom.java` (1 találat)

```java
--- 55–59. sor ---
   55    		int w = level.width();
   56    
   57 >> 		switch (Random.Int(4)){
   58    			case 0:
   59    				sentry.scanWidth = 90f;
```

#### RNG-audit: `levels/rooms/quest/vault/VaultLasersRoom.java` (6 találat)

```java
--- 52–56. sor ---
   52    					&& level.map[x + (bottom-1)*level.width()] == Terrain.WALL){
   53    				VaultLaser laser = new VaultLaser();
   54 >> 				if (Random.Int(2) == 0){
   55    					int cell = x + level.width()*(top+1);
   56    					Painter.set(level, cell, Terrain.PEDESTAL);
--- 63–68. sor ---
   63    					laser.pos = cell;
   64    				}
   65 >> 				laser.afterShotCooldown = Random.IntRange(3, 7);
   66 >> 				laser.curCooldown = Random.IntRange(1, laser.afterShotCooldown);
   67    				level.mobs.add(laser);
   68    			}
--- 73–77. sor ---
   73    					&& level.map[right-1 + (y)*level.width()] == Terrain.WALL){
   74    				VaultLaser laser = new VaultLaser();
   75 >> 				if (Random.Int(2) == 0){
   76    					int cell = left+1 + level.width()*y;
   77    					Painter.set(level, cell, Terrain.PEDESTAL);
--- 84–89. sor ---
   84    					laser.pos = cell;
   85    				}
   86 >> 				laser.afterShotCooldown = Random.IntRange(3, 7);
   87 >> 				laser.curCooldown = Random.IntRange(1, laser.afterShotCooldown);
   88    				level.mobs.add(laser);
   89    			}
```

#### RNG-audit: `levels/rooms/quest/vault/VaultLongRoom.java` (1 találat)

```java
--- 35–39. sor ---
   35    public class VaultLongRoom extends StandardRoom {
   36    
   37 >> 	private boolean wide = Random.Int(2) == 0;
   38    
   39    	@Override
```

#### RNG-audit: `levels/rooms/quest/vault/VaultRingRoom.java` (2 találat)

```java
--- 54–58. sor ---
   54    		} while (level.solid[rat.pos]);
   55    
   56 >> 		if (Random.Int(2) == 0) {
   57    			rat.wanderPositions = new int[]{
   58    					level.pointToCell(new Point(left+2, top+2)),
--- 69–73. sor ---
   69    			};
   70    		}
   71 >> 		rat.wanderPosIdx = Random.Int(4);
   72    		rat.state = rat.WANDERING;
   73    		level.mobs.add(rat);
```

#### RNG-audit: `levels/rooms/quest/vault/VaultRingsRoom.java` (1 találat)

```java
--- 70–74. sor ---
   70    				level.pointToCell(new Point(left+9, top+9))
   71    		};
   72 >> 		Random.shuffle(rat.wanderPositions);
   73    
   74    	}
```

#### RNG-audit: `levels/rooms/quest/vault/VaultSimpleEnemyTreasureRoom.java` (1 találat)

```java
--- 51–55. sor ---
   51    		int ratPos = 0;
   52    		int treasurePos = 0;
   53 >> 		switch (Random.Int(4)){
   54    			case 0:
   55    				Painter.fill(level, left+2, top+2, 6, 6, Terrain.WALL );
```

#### RNG-audit: `levels/rooms/quest/vault/treasure/VaultFlamePathRoom.java` (6 találat)

```java
--- 108–112. sor ---
  108    
  109    		Painter.fill(level, treasure.left, treasure.top, treasure.width()+1, treasure.height()+1, Terrain.EMPTY_SP);
  110 >> 		int treasurePos = level.pointToCell(Random.element(treasure.getPoints()));
  111    		Item treasureItem = Generator.randomUsingDefaults(Generator.Category.WEP_T3);
  112    		if (treasureItem.cursed){
--- 123–127. sor ---
  123    		if (treasureItem != null){
  124    			do {
  125 >> 				treasurePos = level.pointToCell(Random.element(treasure.getPoints()));
  126    			} while (level.heaps.get(treasurePos) != null);
  127    			level.drop(treasureItem, treasurePos);
--- 143–147. sor ---
  143    			for (int y = space.top; y <= space.bottom; y++){
  144    				do {
  145 >> 					ofs = Random.Int(5);
  146    				} while (priorOffsets.contains(ofs));
  147    				delay = 0;
--- 155–159. sor ---
  155    			for (int y = space.top; y <= space.bottom; y++){
  156    				do {
  157 >> 					ofs = Random.Int(5);
  158    				} while (priorOffsets.contains(ofs));
  159    				delay = 0;
--- 167–171. sor ---
  167    			for (int x = space.left; x <= space.right; x++){
  168    				do {
  169 >> 					ofs = Random.Int(5);
  170    				} while (priorOffsets.contains(ofs));
  171    				delay = 0;
--- 179–183. sor ---
  179    			for (int x = space.left; x <= space.right; x++){
  180    				do {
  181 >> 					ofs = Random.Int(5);
  182    				} while (priorOffsets.contains(ofs));
  183    				delay = 0;
```

#### RNG-audit: `levels/rooms/quest/vault/treasure/VaultLaserTreasureRoom.java` (2 találat)

```java
--- 144–148. sor ---
  144    
  145    		Painter.fill(level, itemPlace.left, itemPlace.top, itemPlace.width()+1, itemPlace.height()+1, Terrain.EMPTY_SP);
  146 >> 		int treasurePos = level.pointToCell(Random.element(itemPlace.getPoints()));
  147    		Item treasureItem = Generator.randomUsingDefaults(Generator.Category.WEP_T3);
  148    		if (treasureItem.cursed){
--- 159–163. sor ---
  159    		if (treasureItem != null){
  160    			do {
  161 >> 				treasurePos = level.pointToCell(Random.element(itemPlace.getPoints()));
  162    			} while (level.heaps.get(treasurePos) != null);
  163    			level.drop(treasureItem, treasurePos);
```

#### RNG-audit: `levels/rooms/secret/RatKingRoom.java` (1 találat)

```java
--- 80–84. sor ---
   80    		}
   81    
   82 >> 		Item prize = new Gold( Random.IntRange( 10, 25 ) );
   83    
   84    		level.drop( prize, pos ).type = Heap.Type.CHEST;
```

#### RNG-audit: `levels/rooms/secret/SecretGardenRoom.java` (1 találat)

```java
--- 53–57. sor ---
   53    		level.plant(new WandOfRegrowth.Dewcatcher.Seed(), plantPos( level ));
   54    
   55 >> 		if (Random.Int(2) == 0){
   56    			level.plant(new WandOfRegrowth.Seedpod.Seed(), plantPos( level ));
   57    		} else {
```

#### RNG-audit: `levels/rooms/secret/SecretHoardRoom.java` (2 találat)

```java
--- 44–48. sor ---
   44    
   45    		Class<? extends Trap> trapClass;
   46 >> 		if (Random.Int(2) == 0){
   47    			trapClass = RockfallTrap.class;
   48    		} else if (Dungeon.depth >= 10){
--- 68–72. sor ---
   68    
   69    		for (Point p : getPoints()){
   70 >> 			if (Random.Int(2) == 0 && level.map[level.pointToCell(p)] == Terrain.EMPTY){
   71    				level.setTrap(Reflection.newInstance(trapClass).reveal(), level.pointToCell(p));
   72    				Painter.set(level, p, Terrain.TRAP);
```

#### RNG-audit: `levels/rooms/secret/SecretLaboratoryRoom.java` (7 találat)

```java
--- 81–93. sor ---
   81    			pos = level.pointToCell(random());
   82    		} while (level.map[pos] != Terrain.EMPTY_SP || level.heaps.get( pos ) != null);
   83 >> 		level.drop( new EnergyCrystal().quantity(Random.IntRange(3, 5)), pos );
   84    
   85    		do {
   86    			pos = level.pointToCell(random());
   87    		} while (level.map[pos] != Terrain.EMPTY_SP || level.heaps.get( pos ) != null);
   88 >> 		level.drop( new EnergyCrystal().quantity(Random.IntRange(3, 5)), pos );
   89    
   90 >> 		int n = Random.IntRange( 2, 3 );
   91 >> 		HashMap<Class<? extends Potion>, Float> chances = new HashMap<>(potionChances);
   92    		for (int i=0; i < n; i++) {
   93    			do {
--- 95–103. sor ---
   95    			} while (level.map[pos] != Terrain.EMPTY_SP || level.heaps.get( pos ) != null);
   96    
   97 >> 			Class<?extends Potion> potionCls = Random.chances(chances);
   98 >> 			chances.put(potionCls, 0f);
   99    
  100    			if (ExoticPotion.regToExo.containsKey(potionCls)){
  101 >> 				if (Random.Float() < ExoticCrystals.consumableExoticChance()){
  102    					potionCls = ExoticPotion.regToExo.get(potionCls);
  103    				}
```

#### RNG-audit: `levels/rooms/secret/SecretLibraryRoom.java` (5 találat)

```java
--- 86–91. sor ---
   86    		entrance.set( Door.Type.HIDDEN );
   87    
   88 >> 		int n = Random.IntRange( 2, 3 );
   89 >> 		HashMap<Class<? extends Scroll>, Float> chances = new HashMap<>(scrollChances);
   90    		for (int i=0; i < n; i++) {
   91    			int pos;
--- 94–102. sor ---
   94    			} while (level.map[pos] != Terrain.EMPTY_SP || level.heaps.get( pos ) != null);
   95    
   96 >> 			Class<?extends Scroll> scrollCls = Random.chances(chances);
   97 >> 			chances.put(scrollCls, 0f);
   98    
   99    			if (ExoticScroll.regToExo.containsKey(scrollCls)){
  100 >> 				if (Random.Float() < ExoticCrystals.consumableExoticChance()){
  101    					scrollCls = ExoticScroll.regToExo.get(scrollCls);
  102    				}
```

#### RNG-audit: `levels/rooms/secret/SecretMazeRoom.java` (5 találat)

```java
--- 97–103. sor ---
   97    
   98    		Item prize;
   99 >> 		//1 floor set higher in probability, never cursed
  100 >> 		//1 floor set higher in probability, never cursed
  101 >> 		if (Random.Int(2) == 0) {
  102    			prize = Generator.randomWeapon((Dungeon.depth / 5) + 1, true);
  103    			if (((Weapon)prize).hasCurseEnchant()){
--- 113–118. sor ---
  113    		prize.cursedKnown = true;
  114    
  115 >> 		//33% chance for an extra update.
  116 >> 		if (Random.Int(3) == 0){
  117    			prize.upgrade();
  118    		}
```

#### RNG-audit: `levels/rooms/secret/SecretRoom.java` (6 találat)

```java
--- 44–48. sor ---
   44    
   45    	//this is the number of secret rooms per region (whole value),
   46 >> 	// plus the chance for an extra secret room (fractional value)
   47    	private static float[] baseRegionSecrets = new float[]{2f, 2.25f, 2.5f, 2.75f, 3.0f};
   48    	private static int[] regionSecretsThisRun = new int[5];
--- 54–58. sor ---
   54    		for (int i = 0; i < regionSecretsThisRun.length; i++){
   55    			regionSecretsThisRun[i] = (int)regionChances[i];
   56 >> 			if (Random.Float() < regionChances[i] % 1f){
   57    				regionSecretsThisRun[i]++;
   58    			}
--- 60–64. sor ---
   60    
   61    		runSecrets = new ArrayList<>(ALL_SECRETS);
   62 >> 		Random.shuffle(runSecrets);
   63    
   64    	}
--- 77–81. sor ---
   77    		} else {
   78    			secrets = regionSecretsThisRun[region] / (float)floorsLeft;
   79 >> 			if (Random.Float() < secrets % 1f){
   80    				secrets = (float)Math.ceil(secrets);
   81    			} else {
--- 90–95. sor ---
   90    	public static SecretRoom createRoom(){
   91    
   92 >> 		//60% chance for front of queue, 30% chance for next, 10% for one after that
   93 >> 		int index = Random.chances(new float[]{6, 3, 1});
   94    		while (index >= runSecrets.size()) index--;
   95    
```

#### RNG-audit: `levels/rooms/secret/SecretWellRoom.java` (1 találat)

```java
--- 63–67. sor ---
   63    
   64    		@SuppressWarnings("unchecked")
   65 >> 		Class<? extends WellWater> waterClass = (Class<? extends WellWater>) Random.element( WATERS );
   66    
   67    		WellWater.seed(well.x + level.width() * well.y, 1, waterClass, level);
```

#### RNG-audit: `levels/rooms/sewerboss/GooBossRoom.java` (1 találat)

```java
--- 45–49. sor ---
   45    
   46    	public static GooBossRoom randomGooRoom(){
   47 >> 		switch (Random.Int(4)){
   48    			case 0: default:
   49    				return new DiamondGooRoom();
```

#### RNG-audit: `levels/rooms/special/ArmoryRoom.java` (6 találat)

```java
--- 44–54. sor ---
   44    		Point statue = null;
   45    		if (entrance.x == left) {
   46 >> 			statue = new Point( right-1, Random.Int( 2 ) == 0 ? top+1 : bottom-1 );
   47    		} else if (entrance.x == right) {
   48 >> 			statue = new Point( left+1, Random.Int( 2 ) == 0 ? top+1 : bottom-1 );
   49    		} else if (entrance.y == top) {
   50 >> 			statue = new Point( Random.Int( 2 ) == 0 ? left+1 : right-1, bottom-1 );
   51    		} else if (entrance.y == bottom) {
   52 >> 			statue = new Point( Random.Int( 2 ) == 0 ? left+1 : right-1, top+1 );
   53    		}
   54    		if (statue != null) {
--- 56–60. sor ---
   56    		}
   57    
   58 >> 		int n = Random.IntRange( 2, 3 );
   59    		prizeCats = new float[]{1,1,1,1};
   60    		for (int i=0; i < n; i++) {
--- 82–86. sor ---
   82    	private static float[] prizeCats;
   83    	private static Item prize( Level level ) {
   84 >> 		int index = Random.chances(prizeCats);
   85    		prizeCats[index] = 0;
   86    		switch (index){
```

#### RNG-audit: `levels/rooms/special/CrystalChoiceRoom.java` (4 találat)

```java
--- 97–101. sor ---
   97    		Painter.fill(level, room2, Terrain.EMPTY_SP);
   98    
   99 >> 		if (Random.Int(2) == 0){
  100    			Room tmp = room1;
  101    			room1 = room2;
--- 103–109. sor ---
  103    		}
  104    
  105 >> 		int n = Random.NormalIntRange(3, 4);
  106    		for (int i = 0; i < n; i++){
  107 >> 			Item reward = Generator.random(Random.oneOf(
  108    					Generator.Category.POTION,
  109    					Generator.Category.SCROLL
--- 120–124. sor ---
  120    		}
  121    
  122 >> 		Item hidden = Generator.random(Random.oneOf(
  123    				Generator.Category.WAND,
  124    				Generator.Category.RING,
```

#### RNG-audit: `levels/rooms/special/CrystalPathRoom.java` (5 találat)

```java
--- 169–178. sor ---
  169    		ArrayList<Item> duplicates = new ArrayList<>();
  170    
  171 >> 		if (Random.Int(2) == 0){
  172    			addRewardItem(Generator.Category.POTION, potions, duplicates);
  173 >> 			scrolls.add(Random.Float() < ExoticCrystals.consumableExoticChance()
  174    					? new ScrollOfMetamorphosis() : new ScrollOfTransmutation());
  175    		} else {
  176 >> 			potions.add(Random.Float() < ExoticCrystals.consumableExoticChance()
  177    					? new PotionOfDivineInspiration() : new PotionOfExperience());
  178    			addRewardItem(Generator.Category.SCROLL, scrolls, duplicates);
--- 183–187. sor ---
  183    		addRewardItem(Generator.Category.SCROLL, scrolls, duplicates);
  184    
  185 >> 		//need to undo the changes to spawn chances that the duplicates created
  186    		for (Item i : duplicates){
  187    			if (i instanceof ExoticPotion){
--- 233–237. sor ---
  233    
  234    		//least valuable items go into rooms 2&3, then rooms 0&1, and finally 4&5
  235 >> 		int shuffle = Random.Int(2);
  236    		level.drop(potions.remove(0), level.pointToCell(rooms[shuffle == 1 ? 2 : 3].center()));
  237    		level.drop(scrolls.remove(0), level.pointToCell(rooms[shuffle == 1 ? 3 : 2].center()));
```

#### RNG-audit: `levels/rooms/special/CrystalVaultRoom.java` (3 találat)

```java
--- 58–62. sor ---
   58    
   59    		int c = level.pointToCell(center());
   60 >> 		Random.shuffle(prizeClasses);
   61    
   62    		Item i1, i2;
--- 67–71. sor ---
   67    		int doorPos = level.pointToCell(entrance());
   68    		do {
   69 >> 			int neighbourIdx = Random.Int(PathFinder.CIRCLE8.length);
   70    			i1Pos = c + PathFinder.CIRCLE8[neighbourIdx];
   71    			i2Pos = c + PathFinder.CIRCLE8[(neighbourIdx+4)%8];
--- 76–80. sor ---
   76    		if (altChance > 0.1f) altChance = (altChance+0.1f)/2f; //rat skull is 1/2 as effective here
   77    		altChance *= MimicTooth.mimicChanceMultiplier(); //mimic tooth has full effectiveness
   78 >> 		if (Random.Float() < altChance){
   79    			level.mobs.add(Mimic.spawnAt(i2Pos, CrystalMimic.class, i2));
   80    		} else {
```

#### RNG-audit: `levels/rooms/special/GardenRoom.java` (2 találat)

```java
--- 43–52. sor ---
   43    		level.addItemToSpawn( new IronKey( Dungeon.depth ) );
   44    
   45 >> 		int bushes = Random.Int(3);
   46    		if (bushes == 0) {
   47    			level.plant(new Sungrass.Seed(), plantPos( level ));
   48    		} else if (bushes == 1) {
   49    			level.plant(new BlandfruitBush.Seed(), plantPos( level ));
   50 >> 		} else if (Random.Int(5) == 0) {
   51    			level.plant(new Sungrass.Seed(), plantPos( level ));
   52    			level.plant(new BlandfruitBush.Seed(), plantPos( level ));
```

#### RNG-audit: `levels/rooms/special/LaboratoryRoom.java` (6 találat)

```java
--- 53–63. sor ---
   53    		Point pot = null;
   54    		if (entrance.x == left) {
   55 >> 			pot = new Point( right-1, Random.Int( 2 ) == 0 ? top + 1 : bottom - 1 );
   56    		} else if (entrance.x == right) {
   57 >> 			pot = new Point( left+1, Random.Int( 2 ) == 0 ? top + 1 : bottom - 1 );
   58    		} else if (entrance.y == top) {
   59 >> 			pot = new Point( Random.Int( 2 ) == 0 ? left + 1 : right - 1, bottom-1 );
   60    		} else if (entrance.y == bottom) {
   61 >> 			pot = new Point( Random.Int( 2 ) == 0 ? left + 1 : right - 1, top+1 );
   62    		}
   63    		Painter.set( level, pot, Terrain.ALCHEMY );
--- 74–78. sor ---
   74    		level.drop( new EnergyCrystal().quantity(5), pos );
   75    
   76 >> 		int n = Random.NormalIntRange( 1, 2 );
   77    		for (int i=0; i < n; i++) {
   78    			do {
--- 129–133. sor ---
  129    			prize = level.findPrizeItem( PotionOfStrength.class );
  130    			if (prize == null) {
  131 >> 				prize = Generator.random(Random.oneOf(Generator.Category.POTION, Generator.Category.STONE));
  132    			}
  133    		}
```

#### RNG-audit: `levels/rooms/special/LibraryRoom.java` (2 találat)

```java
--- 47–51. sor ---
   47    		Painter.drawInside(level, this, entrance, 1, Terrain.EMPTY_SP );
   48    
   49 >> 		int n = Random.NormalIntRange( 1, 3 );
   50    		for (int i=0; i < n; i++) {
   51    			int pos;
--- 55–59. sor ---
   55    			Item item;
   56    			if (i == 0)
   57 >> 				item = Random.Int(2) == 0 ? new ScrollOfIdentify() : new ScrollOfRemoveCurse();
   58    			else
   59    				item = prize( level );
```

#### RNG-audit: `levels/rooms/special/MagicWellRoom.java` (1 találat)

```java
--- 52–56. sor ---
   52    			overrideWater != null ?
   53    			overrideWater :
   54 >> 			(Class<? extends WellWater>)Random.element( WATERS );
   55    
   56    
```

#### RNG-audit: `levels/rooms/special/MagicalFireRoom.java` (4 találat)

```java
--- 94–100. sor ---
   94    		Painter.fill(level, behindFire, Terrain.EMPTY_SP);
   95    
   96 >> 		boolean honeyPot = Random.Int( 2 ) == 0;
   97    
   98 >> 		int n = Random.IntRange( 3, 4 );
   99    
  100    		for (int i=0; i < n; i++) {
--- 116–120. sor ---
  116    	private static Item prize( Level level ) {
  117    
  118 >> 		if (Random.Int(3) != 0){
  119    			Item prize = level.findPrizeItem();
  120    			if (prize != null)
--- 122–126. sor ---
  122    		}
  123    
  124 >> 		return Generator.random( Random.oneOf(
  125    				Generator.Category.POTION,
  126    				Generator.Category.SCROLL,
```

#### RNG-audit: `levels/rooms/special/PitRoom.java` (8 találat)

```java
--- 54–64. sor ---
   54    		Point well = null;
   55    		if (entrance.x == left) {
   56 >> 			well = new Point( right-1, Random.Int( 2 ) == 0 ? top + 1 : bottom - 1 );
   57    		} else if (entrance.x == right) {
   58 >> 			well = new Point( left+1, Random.Int( 2 ) == 0 ? top + 1 : bottom - 1 );
   59    		} else if (entrance.y == top) {
   60 >> 			well = new Point( Random.Int( 2 ) == 0 ? left + 1 : right - 1, bottom-1 );
   61    		} else if (entrance.y == bottom) {
   62 >> 			well = new Point( Random.Int( 2 ) == 0 ? left + 1 : right - 1, top+1 );
   63    		}
   64    		Painter.set( level, well, Terrain.EMPTY_WELL );
--- 68–72. sor ---
   68    		Item mainLoot = null;
   69    		do {
   70 >> 			switch (Random.Int(3)){
   71    				case 0:
   72    					mainLoot = Generator.random(Generator.Category.RING);
--- 76–80. sor ---
   76    					break;
   77    				case 2:
   78 >> 					mainLoot = Generator.random(Random.oneOf(
   79    							Generator.Category.WEAPON,
   80    							Generator.Category.WEAPON,
--- 87–91. sor ---
   87    		level.drop(mainLoot, remains).setHauntedIfCursed().type = Heap.Type.SKELETON;
   88    
   89 >> 		int n = Random.IntRange( 1, 2 );
   90    		for (int i=0; i < n; i++) {
   91    			level.drop( prize( level ), remains ).setHauntedIfCursed();
--- 96–100. sor ---
   96    
   97    	private static Item prize( Level level ) {
   98 >> 		return Generator.random( Random.oneOf(
   99    			Generator.Category.POTION,
  100    			Generator.Category.SCROLL,
```

#### RNG-audit: `levels/rooms/special/PoolRoom.java` (6 találat)

```java
--- 104–109. sor ---
  104    		Item prize;
  105    
  106 >> 		//33% chance for prize item
  107 >> 		if (Random.Int(3) == 0){
  108    			prize = level.findPrizeItem();
  109    			if (prize != null)
--- 111–116. sor ---
  111    		}
  112    
  113 >> 		//1 floor set higher in probability, never cursed
  114 >> 		switch (Random.Int(5)){
  115    			case 0: case 1: default:
  116    				prize = Generator.randomWeapon((Dungeon.depth / 5) + 1);
--- 135–140. sor ---
  135    		prize.cursedKnown = true;
  136    
  137 >> 		//33% chance for an extra update.
  138 >> 		if (Random.Int(3) == 0){
  139    			prize.upgrade();
  140    		}
```

#### RNG-audit: `levels/rooms/special/RunestoneRoom.java` (1 találat)

```java
--- 52–56. sor ---
   52    		Painter.fill( level, this, 2, Terrain.EMPTY );
   53    
   54 >> 		int n = Random.NormalIntRange(2, 3);
   55    		int dropPos;
   56    		for (int i = 0; i < n; i++) {
```

#### RNG-audit: `levels/rooms/special/SacrificeRoom.java` (2 találat)

```java
--- 50–54. sor ---
   50    		Door door = entrance();
   51    		if (door.x == left || door.x == right) {
   52 >> 			if (door.y == c.y) c.y += Random.Int(2) == 0 ? -1 : +1;
   53    			Point p = Painter.drawInside( level, this, door, Math.abs( door.x - c.x ) - 2, Terrain.EMPTY_SP );
   54    			for (; p.y != c.y; p.y += p.y < c.y ? +1 : -1) {
--- 56–60. sor ---
   56    			}
   57    		} else {
   58 >> 			if (door.x == c.x) c.x += Random.Int(2) == 0 ? -1 : +1;
   59    			Point p = Painter.drawInside( level, this, door, Math.abs( door.y - c.y ) - 2, Terrain.EMPTY_SP );
   60    			for (; p.x != c.x; p.x += p.x < c.x ? +1 : -1) {
```

#### RNG-audit: `levels/rooms/special/SentryRoom.java` (7 találat)

```java
--- 176–181. sor ---
  176    		Item prize;
  177    
  178 >> 		//50% chance for prize item
  179 >> 		if (Random.Int(2) == 0){
  180    			prize = level.findPrizeItem();
  181    			if (prize != null)
--- 183–188. sor ---
  183    		}
  184    
  185 >> 		//1 floor set higher in probability, never cursed
  186 >> 		switch (Random.Int(5)){
  187    			case 0: case 1: default:
  188    				prize = Generator.randomWeapon((Dungeon.depth / 5) + 1);
--- 207–212. sor ---
  207    		prize.cursedKnown = true;
  208    
  209 >> 		//33% chance for an extra update.
  210 >> 		if (Random.Int(3) == 0){
  211    			prize.upgrade();
  212    		}
--- 298–302. sor ---
  298    		public void onZapComplete(){
  299    			if (hit(this, Dungeon.hero, true)) {
  300 >> 				Dungeon.hero.damage(Random.NormalIntRange(2 + Dungeon.depth / 2, 4 + Dungeon.depth), new Eye.DeathGaze());
  301    				if (!Dungeon.hero.isAlive()) {
  302    					Badges.validateDeathFromEnemyMagic();
```

#### RNG-audit: `levels/rooms/special/ShopRoom.java` (7 találat)

```java
--- 268–272. sor ---
  268    		itemsToSpawn.add( TippedDart.randomTipped(2) );
  269    
  270 >> 		itemsToSpawn.add( new Alchemize().quantity(Random.IntRange(2, 3)));
  271    
  272    		Bag bag = ChooseBag(Dungeon.hero.belongings);
--- 284–288. sor ---
  284    
  285    		for (int i=0; i < 2; i++)
  286 >> 			itemsToSpawn.add( Random.Int(2) == 0 ?
  287    					Generator.randomUsingDefaults( Generator.Category.POTION ) :
  288    					Generator.randomUsingDefaults( Generator.Category.SCROLL ) );
--- 292–296. sor ---
  292    		itemsToSpawn.add( new SmallRation() );
  293    
  294 >> 		switch (Random.Int(4)){
  295    			case 0:
  296    				itemsToSpawn.add( new Bomb() );
--- 331–335. sor ---
  331    
  332    		Item rare;
  333 >> 		switch (Random.Int(10)){
  334    			case 0:
  335    				rare = Generator.random( Generator.Category.WAND );
--- 352–358. sor ---
  352    		//use a new generator here to prevent items in shop stock affecting levelgen RNG (e.g. sandbags)
  353    		//we can use a random long for the seed as it will be the same long every time
  354 >> 		Random.pushGenerator(Random.Long());
  355 >> 			Random.shuffle(itemsToSpawn);
  356 >> 		Random.popGenerator();
  357    
  358    		return itemsToSpawn;
```

#### RNG-audit: `levels/rooms/special/SpecialRoom.java` (4 találat)

```java
--- 115–120. sor ---
  115    		ArrayList<Class<?extends Room>> runConsSpecials = (ArrayList<Class<?extends Room>>)CONSUMABLE_SPECIALS.clone();
  116    
  117 >> 		Random.shuffle(runEquipSpecials);
  118 >> 		Random.shuffle(runConsSpecials);
  119    
  120    		// TODO currently always a consumable special first as there's 1 more of them, adjust as needed if adding more
--- 174–179. sor ---
  174    			}
  175    
  176 >> 			//60% chance for front of queue, 30% chance for next, 10% for one after that
  177 >> 			int index = Random.chances(new float[]{6, 3, 1});
  178    			while (index >= floorSpecials.size()) index--;
  179    
```

#### RNG-audit: `levels/rooms/special/StorageRoom.java` (4 találat)

```java
--- 38–44. sor ---
   38    		Painter.fill( level, this, 1, Terrain.EMPTY_SP );
   39    
   40 >> 		boolean honeyPot = Random.Int( 2 ) == 0;
   41    
   42 >> 		int n = Random.IntRange( 3, 4 );
   43    		for (int i=0; i < n; i++) {
   44    			int pos;
--- 60–64. sor ---
   60    	private static Item prize( Level level ) {
   61    
   62 >> 		if (Random.Int(3) != 0){
   63    			Item prize = level.findPrizeItem();
   64    			if (prize != null)
--- 66–70. sor ---
   66    		}
   67    
   68 >> 		return Generator.random( Random.oneOf(
   69    			Generator.Category.POTION,
   70    			Generator.Category.SCROLL,
```

#### RNG-audit: `levels/rooms/special/ToxicGasRoom.java` (1 találat)

```java
--- 74–78. sor ---
   74    
   75    		//skeleton with 2x gold, somewhat far from entry
   76 >> 		//then 2 chests with regular gold (no mimics, chance for trinket catalyst)
   77    		//we generate excess positions to ensure skull is far from entrance
   78    		ArrayList<Integer> goldPositions = new ArrayList<>();
```

#### RNG-audit: `levels/rooms/special/TrapsRoom.java` (9 találat)

```java
--- 62–71. sor ---
   62    
   63    		Class<? extends Trap> trapClass;
   64 >> 		switch (Random.Int(4)){
   65    			case 0:
   66    				trapClass = null;
   67    				break;
   68    			default:
   69 >> 				trapClass = Random.oneOf(levelTraps[Dungeon.depth/5]);
   70    				break;
   71    		}
--- 110–114. sor ---
  110    
  111    		int pos = x + y * level.width();
  112 >> 		if (Random.Int( 3 ) == 0) {
  113    			if (lastRow == Terrain.CHASM) {
  114    				Painter.set( level, pos, Terrain.EMPTY );
--- 127–132. sor ---
  127    		Item prize;
  128    
  129 >> 		//67% chance for prize item
  130 >> 		if (Random.Int(3) != 0){
  131    			prize = level.findPrizeItem();
  132    			if (prize != null)
--- 134–139. sor ---
  134    		}
  135    
  136 >> 		//1 floor set higher in probability, never cursed
  137 >> 		if (Random.Int(2) == 0) {
  138    			prize = Generator.randomWeapon((Dungeon.depth / 5) + 1);
  139    			if (((Weapon)prize).hasCurseEnchant()){
--- 149–154. sor ---
  149    		prize.cursedKnown = true;
  150    
  151 >> 		//33% chance for an extra update.
  152 >> 		if (Random.Int(3) == 0){
  153    			prize.upgrade();
  154    		}
```

#### RNG-audit: `levels/rooms/special/TreasuryRoom.java` (4 találat)

```java
--- 44–50. sor ---
   44    		Painter.set( level, center(), Terrain.STATUE );
   45    
   46 >> 		Heap.Type heapType = Random.Int( 2 ) == 0 ? Heap.Type.CHEST : Heap.Type.HEAP;
   47    
   48 >> 		int n = Random.IntRange( 2, 3 );
   49    		float mimicChance = 1/5f * MimicTooth.mimicChanceMultiplier();
   50    		for (int i=0; i < n; i++) {
--- 56–60. sor ---
   56    				pos = level.pointToCell(random());
   57    			} while (level.map[pos] != Terrain.EMPTY || level.heaps.get( pos ) != null || level.findMob(pos) != null);
   58 >> 			if (heapType == Heap.Type.CHEST && Dungeon.depth > 1 && Random.Float() < mimicChance){
   59    				level.mobs.add(Mimic.spawnAt(pos, item));
   60    			} else {
--- 69–73. sor ---
   69    					pos = level.pointToCell(random());
   70    				} while (level.map[pos] != Terrain.EMPTY);
   71 >> 				level.drop( new Gold( Random.IntRange( 5, 12 ) ), pos );
   72    			}
   73    		}
```

#### RNG-audit: `levels/rooms/special/WeakFloorRoom.java` (8 találat)

```java
--- 49–70. sor ---
   49    		if (door.x == left) {
   50    			for (int i=top + 1; i < bottom; i++) {
   51 >> 				Painter.drawInside( level, this, new Point( left, i ), Random.IntRange( 1, width() - 4 ), Terrain.EMPTY_SP );
   52    			}
   53 >> 			well = new Point( right-1, Random.Int( 2 ) == 0 ? top + 2 : bottom - 1 );
   54    		} else if (door.x == right) {
   55    			for (int i=top + 1; i < bottom; i++) {
   56 >> 				Painter.drawInside( level, this, new Point( right, i ), Random.IntRange( 1, width() - 4 ), Terrain.EMPTY_SP );
   57    			}
   58 >> 			well = new Point( left+1, Random.Int( 2 ) == 0 ? top + 2 : bottom - 1 );
   59    		} else if (door.y == top) {
   60    			for (int i=left + 1; i < right; i++) {
   61 >> 				Painter.drawInside( level, this, new Point( i, top ), Random.IntRange( 1, height() - 4 ), Terrain.EMPTY_SP );
   62    			}
   63 >> 			well = new Point( Random.Int( 2 ) == 0 ? left + 1 : right - 1, bottom-1 );
   64    		} else if (door.y == bottom) {
   65    			for (int i=left + 1; i < right; i++) {
   66 >> 				Painter.drawInside( level, this, new Point( i, bottom ), Random.IntRange( 1, height() - 4 ), Terrain.EMPTY_SP );
   67    			}
   68 >> 			well = new Point( Random.Int( 2 ) == 0 ? left + 1 : right - 1, top+2 );
   69    		}
   70    
```

#### RNG-audit: `levels/rooms/standard/BurnedRoom.java` (1 találat)

```java
--- 84–88. sor ---
   84    				int cell = i * level.width() + j;
   85    				int t;
   86 >> 				switch (Random.Int( 5 )) {
   87    					case 0: default:
   88    						t = Terrain.EMPTY;
```

#### RNG-audit: `levels/rooms/standard/CavesFissureRoom.java` (6 találat)

```java
--- 105–109. sor ---
  105    				do {
  106    					valid = true;
  107 >> 					float lineAngle = Random.Float(0, 360);
  108    					for (float doorAngle : doorAngles) {
  109    						float angleDiff = Math.abs(lineAngle - doorAngle);
--- 199–203. sor ---
  199    			//draw bridges for the chasms
  200    			if (lineAngles.size() == 2) {
  201 >> 				buildBridge(level, Random.element(lineAngles), center, 1);
  202    			} else {
  203    				for (float angle : lineAngles) {
--- 250–255. sor ---
  250    		if (Math.abs(dY) >= Math.abs(dX)){
  251    			int Y;
  252 >> 			if (dY > 0) Y = Random.IntRange((int)center.y+centerMargin, bottom-edgemargin);
  253 >> 			else        Y = Random.IntRange(top+edgemargin, (int)center.y-centerMargin);
  254    
  255    			boolean foundChasm = false;
--- 279–284. sor ---
  279    		} else {
  280    			int X;
  281 >> 			if (dX > 0) X = Random.IntRange((int)center.x+centerMargin, right-edgemargin);
  282 >> 			else        X = Random.IntRange(left+edgemargin, (int)center.x-centerMargin);
  283    
  284    			boolean foundChasm = false;
```

#### RNG-audit: `levels/rooms/standard/CellBlockRoom.java` (3 találat)

```java
--- 56–60. sor ---
   56    		int Hspacing = (cols * h + (cols+1)) == internal.height() ? 1 : 2;
   57    
   58 >> 		Boolean topBottomDoors = rows > cols || (rows == cols && Random.Int(2) == 0);
   59    
   60    		if (rows == 1 || cols == 1){
--- 79–83. sor ---
   79    				int top = internal.top + 1 + (y * (h + Hspacing));
   80    
   81 >> 				if (Random.Int(w*h) == 0 && (!guaranteeOpenRoom || openRooms > 1)){
   82    					Painter.fill(level, left, top, w, h, Terrain.REGION_DECO);
   83    					openRooms--;
--- 87–91. sor ---
   87    
   88    				if (topBottomDoors == null) {
   89 >> 					switch (Random.Int(4)){
   90    						case 0: Painter.set(level, internal.left, internal.top + internal.height()/2, Terrain.DOOR); break;
   91    						case 1: Painter.set(level, internal.left + internal.width()/2, internal.top, Terrain.DOOR); break;
```

#### RNG-audit: `levels/rooms/standard/CirclePitRoom.java` (5 találat)

```java
--- 62–75. sor ---
   62    		Painter.fillEllipse( level, this, 3 , Terrain.CHASM );
   63    
   64 >> 		//50/100% chance based on size
   65 >> 		if (sizeCat != SizeCategory.NORMAL && Random.Int(4-sizeFactor()) == 0) {
   66    			while (true){
   67    				//draw line from center (plus or minus one in each DIR) to side
   68    				Point center = center();
   69 >> 				center.x += Random.IntRange(-1, 1);
   70 >> 				center.y += Random.IntRange(-1, 1);
   71    
   72    				Point edge = new Point(center);
   73 >> 				switch (Random.Int(4)){
   74    					case 0:
   75    						edge.x = left;
```

#### RNG-audit: `levels/rooms/standard/FissureRoom.java` (3 találat)

```java
--- 62–68. sor ---
   62    			int smallestDim = Math.min(width(), height());
   63    			int floorW = (int)Math.sqrt(smallestDim);
   64 >> 			//chance for a tile at the edge of the floor to remain a floor tile
   65    			float edgeFloorChance = (float)Math.sqrt(smallestDim) % 1;
   66 >> 			//the wider the floor the more edge chances tend toward 50%
   67    			edgeFloorChance = (edgeFloorChance + (floorW-1)*0.5f) / (float)floorW;
   68    
--- 72–76. sor ---
   72    					int h = Math.min( j - left, right - j );
   73    					if (Math.min( v, h ) > floorW
   74 >> 							|| (Math.min( v, h ) == floorW && Random.Float() > edgeFloorChance)) {
   75    						Painter.set( level, j, i, Terrain.CHASM );
   76    					}
```

#### RNG-audit: `levels/rooms/standard/GrassyGraveRoom.java` (4 találat)

```java
--- 58–68. sor ---
   58    		int nGraves = Math.max( w, h ) / 2;
   59    
   60 >> 		int index = Random.Int( nGraves );
   61    
   62 >> 		int shift = Random.Int( 2 );
   63    		for (int i=0; i < nGraves; i++) {
   64    			int pos = w > h ?
   65 >> 					left + 1 + shift + i * 2 + (top + 2 + Random.Int( h-2 )) * level.width() :
   66 >> 					(left + 2 + Random.Int( w-2 )) + (top + 1 + shift + i * 2) * level.width();
   67    			level.drop( i == index ? Generator.random() : new Gold().random(), pos ).type = Heap.Type.TOMB;
   68    		}
```

#### RNG-audit: `levels/rooms/standard/HallwayRoom.java` (3 találat)

```java
--- 104–108. sor ---
  104    
  105    		Painter.fill( level, c.left, c.top, 3, 3, Terrain.EMPTY_SP );
  106 >> 		if (Random.Int(2) == 0) {
  107    			Painter.fill(level, c.left + 1, c.top + 1, 1, 1, Terrain.STATUE_SP);
  108    		} else {
--- 136–141. sor ---
  136    
  137    		Point c = new Point((int)doorCenter.x / connected.size(), (int)doorCenter.y / connected.size());
  138 >> 		if (Random.Float() < doorCenter.x % 1) c.x++;
  139 >> 		if (Random.Float() < doorCenter.y % 1) c.y++;
  140    		c.x = (int) GameMath.gate(left+2, c.x, right-2);
  141    		c.y = (int)GameMath.gate(top+2, c.y, bottom-2);
```

#### RNG-audit: `levels/rooms/standard/ImpShopRoom.java` (1 találat)

```java
--- 122–126. sor ---
  122    			int pos = level.pointToCell(new Point(left+2, bottom+2));
  123    			for (Item i :existing){
  124 >> 				level.drop(i, pos + Random.Int(5));
  125    			}
  126    		}
```

#### RNG-audit: `levels/rooms/standard/LibraryHallRoom.java` (1 találat)

```java
--- 80–84. sor ---
   80    
   81    		boolean layingOutLeftToRight = topBottomBooks > leftRightBooks
   82 >> 				|| (topBottomBooks == leftRightBooks && Random.Int(2) == 0);
   83    
   84    		int majorDim = layingOutLeftToRight ? height() : width();
```

#### RNG-audit: `levels/rooms/standard/MinefieldRoom.java` (1 találat)

```java
--- 77–81. sor ---
   77    			//randomly places some embers around the mines
   78    			for (int j = 0; j < 8; j ++){
   79 >> 				int c = PathFinder.NEIGHBOURS8[Random.Int(8)];
   80    				if (level.traps.get(pos+c) == null && level.map[pos+c] == Terrain.EMPTY){
   81    					Painter.set(level, pos+c, Terrain.EMBERS);
```

#### RNG-audit: `levels/rooms/standard/PillarsRoom.java` (5 találat)

```java
--- 56–60. sor ---
   56    
   57    		//2 pillars
   58 >> 		if (minDim == 7 || (sizeCat == SizeCategory.NORMAL && Random.Int(2) == 0)){
   59    
   60    			int pillarInset = minDim >= 11 ? 2 : 1;
--- 62–71. sor ---
   62    
   63    			int pillarX, pillarY;
   64 >> 			if (Random.Int(2) == 0) {
   65 >> 				pillarX = Random.IntRange(left + 1 + pillarInset, right - pillarSize - pillarInset);
   66    				pillarY = top + 1 + pillarInset;
   67    			} else {
   68    				pillarX = left + 1 + pillarInset;
   69 >> 				pillarY = Random.IntRange(top + 1 + pillarInset, bottom - pillarSize - pillarInset);
   70    			}
   71    
--- 88–92. sor ---
   88    			float minSpaces = Math.min(xSpaces, ySpaces);
   89    
   90 >> 			float percentSkew = Math.round(Random.Float() * minSpaces) / minSpaces;
   91    
   92    			//top-left, skews right
```

#### RNG-audit: `levels/rooms/standard/PlantsRoom.java` (1 találat)

```java
--- 86–90. sor ---
   86    			//place 2 plants otherwise
   87    			//left/right
   88 >> 			} else if (width() > height() || (width() == height() && Random.Int(2) == 0)){
   89    				Painter.drawLine(level, new Point(center.x, top+2), new Point(center.x, bottom-2), Terrain.HIGH_GRASS);
   90    				level.plant( randomSeed(), level.pointToCell(new Point(center.x-1, center.y)));
```

#### RNG-audit: `levels/rooms/standard/PlatformRoom.java` (7 találat)

```java
--- 83–98. sor ---
   83    		int curArea = (curPlatform.width()+1) * (curPlatform.height()+1);
   84    
   85 >> 		//chance to split scales between 0% and 100% between areas of 25 and 36
   86 >> 		if (Random.Float() < (curArea-25)/11f){
   87    			if (curPlatform.width() > curPlatform.height() ||
   88 >> 					(curPlatform.width() == curPlatform.height() && Random.Int(2) == 0)){
   89    
   90    				//split the platform
   91 >> 				int splitX = Random.IntRange( curPlatform.left+2, curPlatform.right-2);
   92    				splitPlatforms( new Rect( curPlatform.left, curPlatform.top, splitX-1, curPlatform.bottom) , allPlatforms);
   93    				splitPlatforms( new Rect( splitX+1, curPlatform.top, curPlatform.right, curPlatform.bottom) , allPlatforms);
   94    
   95    				//add a bridge between
   96 >> 				int bridgeY = Random.NormalIntRange(curPlatform.top, curPlatform.bottom);
   97    				allPlatforms.add( new Rect( splitX - 1, bridgeY, splitX + 1, bridgeY));
   98    
--- 100–109. sor ---
  100    
  101    				//split the platform
  102 >> 				int splitY = Random.IntRange( curPlatform.top+2, curPlatform.bottom-2);
  103    				splitPlatforms( new Rect( curPlatform.left, curPlatform.top, curPlatform.right, splitY-1) , allPlatforms);
  104    				splitPlatforms( new Rect( curPlatform.left, splitY+1, curPlatform.right, curPlatform.bottom) , allPlatforms);
  105    
  106    				//add a bridge between
  107 >> 				int bridgeX = Random.NormalIntRange(curPlatform.left, curPlatform.right);
  108    				allPlatforms.add( new Rect( bridgeX, splitY-1, bridgeX, splitY+1));
  109    
```

#### RNG-audit: `levels/rooms/standard/RingRoom.java` (3 találat)

```java
--- 60–64. sor ---
   60    
   61    			//prefer to make the door further away if possible
   62 >> 			if (Random.Int(2) == 0) {
   63    				if (center.x < (left+right)/2f){
   64    					xDir = 1;
--- 66–70. sor ---
   66    					xDir = -1;
   67    				} else {
   68 >> 					xDir = Random.Int(2) == 0 ? 1 : -1;
   69    				}
   70    			} else {
--- 74–78. sor ---
   74    					yDir = -1;
   75    				} else {
   76 >> 					yDir = Random.Int(2) == 0 ? 1 : -1;
   77    				}
   78    			}
```

#### RNG-audit: `levels/rooms/standard/RitualRoom.java` (2 találat)

```java
--- 104–111. sor ---
  104    
  105    	protected void placeloot(Level level, Point p){
  106 >> 		Item prize = Random.Int(2) == 0 ? level.findPrizeItem() : null;
  107    
  108    		if (prize == null){
  109 >> 			prize = Generator.random( Random.oneOf(Generator.Category.POTION, Generator.Category.SCROLL));
  110    		}
  111    
```

#### RNG-audit: `levels/rooms/standard/RuinsRoom.java` (1 találat)

```java
--- 87–91. sor ---
   87    						if (patch[xyToPatchCoords(j, i-1)]) adjacent++;
   88    						if (patch[xyToPatchCoords(j, i+1)]) adjacent++;
   89 >> 						wall = Random.Int(2) < adjacent;
   90    					} else {
   91    						wall = true;
```

#### RNG-audit: `levels/rooms/standard/SegmentedLibraryRoom.java` (5 találat)

```java
--- 61–68. sor ---
   61    
   62    		//splitting top/bottom
   63 >> 		if (area.width() > area.height() || (area.width() == area.height() && Random.Int(2) == 0)){
   64    
   65    			do{
   66 >> 				int splitX = Random.IntRange(area.left+2, area.right-2);
   67    
   68    				if (level.map[splitX + level.width()*(area.top-1)] == Terrain.BOOKSHELF
--- 72–76. sor ---
   72    					Painter.drawLine(level, new Point(splitX, area.top), new Point(splitX, area.bottom), Terrain.BOOKSHELF);
   73    
   74 >> 					int spaceTop = Random.IntRange(area.top, area.bottom-1);
   75    					Painter.set(level, splitX, spaceTop, Terrain.EMPTY_SP);
   76    					//Painter.set(level, splitX, spaceTop+1, Terrain.EMPTY);
--- 86–90. sor ---
   86    
   87    			do{
   88 >> 				int splitY = Random.IntRange(area.top+2, area.bottom-2);
   89    
   90    				if (level.map[area.left-1 + level.width()*splitY] == Terrain.BOOKSHELF
--- 94–98. sor ---
   94    					Painter.drawLine(level, new Point(area.left, splitY), new Point(area.right, splitY), Terrain.BOOKSHELF);
   95    
   96 >> 					int spaceLeft = Random.IntRange(area.left, area.right-1);
   97    					Painter.set(level, spaceLeft, splitY, Terrain.EMPTY_SP);
   98    					//Painter.set(level, spaceLeft+1, splitY, Terrain.EMPTY);
```

#### RNG-audit: `levels/rooms/standard/SegmentedRoom.java` (5 találat)

```java
--- 69–76. sor ---
   69    
   70    		//splitting top/bottom
   71 >> 		if (area.width() > area.height() || (area.width() == area.height() && Random.Int(2) == 0)){
   72    
   73    			do{
   74 >> 				int splitX = Random.IntRange(area.left+2, area.right-2);
   75    
   76    				if (level.map[splitX + level.width()*(area.top-1)] == Terrain.WALL
--- 80–84. sor ---
   80    					Painter.drawLine(level, new Point(splitX, area.top), new Point(splitX, area.bottom), Terrain.WALL);
   81    
   82 >> 					int spaceTop = Random.IntRange(area.top, area.bottom-1);
   83    					Painter.set(level, splitX, spaceTop, Terrain.EMPTY);
   84    					Painter.set(level, splitX, spaceTop+1, Terrain.EMPTY);
--- 94–98. sor ---
   94    
   95    			do{
   96 >> 				int splitY = Random.IntRange(area.top+2, area.bottom-2);
   97    
   98    				if (level.map[area.left-1 + level.width()*splitY] == Terrain.WALL
--- 102–106. sor ---
  102    					Painter.drawLine(level, new Point(area.left, splitY), new Point(area.right, splitY), Terrain.WALL);
  103    
  104 >> 					int spaceLeft = Random.IntRange(area.left, area.right-1);
  105    					Painter.set(level, spaceLeft, splitY, Terrain.EMPTY);
  106    					Painter.set(level, spaceLeft+1, splitY, Terrain.EMPTY);
```

#### RNG-audit: `levels/rooms/standard/SewerPipeRoom.java` (7 találat)

```java
--- 122–131. sor ---
  122    				do {
  123    					valid = true;
  124 >> 					if (Random.Int(2) == 0){
  125 >> 						p.x = Random.Int(2) == 0 ? left : right;
  126 >> 						p.y = Random.IntRange(top+2, bottom-2);
  127    					} else {
  128 >> 						p.x = Random.IntRange(left+2, right-2);
  129 >> 						p.y = Random.Int(2) == 0 ? top : bottom;
  130    					}
  131    
--- 228–233. sor ---
  228    
  229    		Point c = new Point((int)doorCenter.x / connected.size(), (int)doorCenter.y / connected.size());
  230 >> 		if (Random.Float() < doorCenter.x % 1) c.x++;
  231 >> 		if (Random.Float() < doorCenter.y % 1) c.y++;
  232    		c.x = (int) GameMath.gate(left+2, c.x, right-2);
  233    		c.y = (int)GameMath.gate(top+2, c.y, bottom-2);
```

#### RNG-audit: `levels/rooms/standard/StandardBridgeRoom.java` (5 találat)

```java
--- 83–87. sor ---
   83    		doorsXY += (width() - height())/2;
   84    
   85 >> 		if (doorsXY > 0 || (doorsXY == 0 && Random.Int(2) == 0)){
   86    
   87    			ArrayList<Point> spacePoints = new ArrayList<>();
--- 113–117. sor ---
  113    
  114    			while (spaceEnd - spaceStart > maxBridgeWidth(width())+1){
  115 >> 				if (Random.Int(2) == 0){
  116    					spaceStart++;
  117    				} else {
--- 122–126. sor ---
  122    			spaceRect = new Rect(spaceStart+1, top+1, spaceEnd, bottom);
  123    
  124 >> 			int bridgeY = Random.NormalIntRange(spaceRect.top+1, spaceRect.bottom-2);
  125    			bridgeRect = new Rect(spaceRect.left, bridgeY, spaceRect.right, bridgeY+1);
  126    
--- 155–159. sor ---
  155    
  156    			while (spaceEnd - spaceStart > maxBridgeWidth(height())+1){
  157 >> 				if (Random.Int(2) == 0){
  158    					spaceStart++;
  159    				} else {
--- 164–168. sor ---
  164    			spaceRect = new Rect(left+1, spaceStart+1, right, spaceEnd);
  165    
  166 >> 			int bridgeX = Random.NormalIntRange(spaceRect.left+1, spaceRect.right-2);
  167    			bridgeRect = new Rect(bridgeX, spaceRect.top, bridgeX+1, spaceRect.bottom);
  168    
```

#### RNG-audit: `levels/rooms/standard/StandardRoom.java` (20 találat)

```java
--- 72–84. sor ---
   72    	//returns false if size cannot be set
   73    	public boolean setSizeCat( int minOrdinal, int maxOrdinal ) {
   74 >> 		float[] probs = sizeCatProbs();
   75    		SizeCategory[] categories = SizeCategory.values();
   76    
   77 >> 		if (probs.length != categories.length) return false;
   78    
   79 >> 		for (int i = 0; i < minOrdinal; i++)                    probs[i] = 0;
   80 >> 		for (int i = maxOrdinal+1; i < categories.length; i++)  probs[i] = 0;
   81    
   82 >> 		int ordinal = Random.chances(probs);
   83    
   84    		if (ordinal != -1){
--- 104–108. sor ---
  104    	}
  105    
  106 >> 	public int mobSpawnWeight(){
  107    		if (isEntrance()){
  108    			return 1; //entrance rooms don't have higher mob spawns even if they're larger
--- 167–193. sor ---
  167    	}
  168    
  169 >> 	private static float[][] chances = new float[27][];
  170    	static {
  171 >> 		chances[1] =  new float[]{16,8,8,4,4,   0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  1,0,1,0,1,0,1,1,0,0};
  172 >> 		chances[2] =  new float[]{16,8,8,4,4,   0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  173 >> 		chances[4] =  chances[3] = chances[2];
  174 >> 		chances[5] =  new float[]{16,8,8,4,0,   0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  0,0,0,0,0,0,0,0,0,0};
  175    
  176 >> 		chances[6] =  new float[]{0,0,0,0,0, 10,10,10,5,5, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  177 >> 		chances[10] = chances[9] = chances[8] = chances[7] = chances[6];
  178    
  179 >> 		chances[11] = new float[]{0,0,0,0,0, 0,0,0,0,0, 16,8,8,4,4,   0,0,0,0,0, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  180 >> 		chances[15] = chances[14] = chances[13] = chances[12] = chances[11];
  181    
  182 >> 		chances[16] = new float[]{0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 10,10,10,5,5, 0,0,0,0,0,  1,1,1,1,1,1,1,1,1,1};
  183 >> 		chances[20] = chances[19] = chances[18] = chances[17] = chances[16];
  184    
  185 >> 		chances[21] = new float[]{0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 0,0,0,0,0, 10,10,10,5,5,  1,1,1,1,1,1,1,1,1,1};
  186 >> 		chances[26] = chances[25] = chances[24] = chances[23] = chances[22] = chances[21];
  187    	}
  188    
  189    
  190    	public static StandardRoom createRoom(){
  191 >> 		return Reflection.newInstance(rooms.get(Random.chances(chances[Dungeon.depth])));
  192    	}
  193    
```

#### RNG-audit: `levels/rooms/standard/StatueLineRoom.java` (2 találat)

```java
--- 70–74. sor ---
   70    
   71    		//if there are no walls with no doors, prefer fewer doors (corner doors count for half)
   72 >> 		int chosenSide = Random.chances(sidePreferences);
   73    		while (chosenSide == -1) {
   74    			sidePreferences[N]++;
--- 76–80. sor ---
   76    			sidePreferences[S]++;
   77    			sidePreferences[W]++;
   78 >> 			chosenSide = Random.chances(sidePreferences);
   79    		}
   80    
```

#### RNG-audit: `levels/rooms/standard/StatuesRoom.java` (2 találat)

```java
--- 78–86. sor ---
   78    				if (w >= 5 && h >= 5){
   79    					int cx = left + w/2;
   80 >> 					if (w % 2 == 0 && Random.Int(2) == 0){
   81    						cx--;
   82    					}
   83    					int cy = top + h/2;
   84 >> 					if (h % 2 == 0 && Random.Int(2) == 0){
   85    						cy--;
   86    					}
```

#### RNG-audit: `levels/rooms/standard/StripedRoom.java` (1 találat)

```java
--- 55–59. sor ---
   55    		if (sizeCat == SizeCategory.NORMAL) {
   56    			Painter.fill(level, this, 1, Terrain.EMPTY_SP);
   57 >> 			if (width() > height() || (width() == height() && Random.Int(2) == 0)) {
   58    				for (int i = left + 2; i < right; i += 2) {
   59    					Painter.fill(level, i, top + 1, 1, height() - 2, Terrain.HIGH_GRASS);
```

#### RNG-audit: `levels/rooms/standard/StudyRoom.java` (2 találat)

```java
--- 79–88. sor ---
   79    		Painter.set( level, center, Terrain.PEDESTAL );
   80    
   81 >> 		Item prize = (Random.Int(2) == 0) ? level.findPrizeItem() : null;
   82    
   83    		if (prize != null) {
   84    			level.drop(prize, (center.x + center.y * level.width()));
   85    		} else {
   86 >> 			level.drop(Generator.random( Random.oneOf(
   87    					Generator.Category.POTION,
   88    					Generator.Category.SCROLL)), (center.x + center.y * level.width()));
```

#### RNG-audit: `levels/rooms/standard/SuspiciousChestRoom.java` (1 találat)

```java
--- 64–68. sor ---
   64    
   65    		float mimicChance = 1/3f * MimicTooth.mimicChanceMultiplier();
   66 >> 		if (Random.Float() < mimicChance) {
   67    			level.mobs.add(Mimic.spawnAt(center, i));
   68    		} else {
```

#### RNG-audit: `levels/rooms/standard/entrance/EntranceRoom.java` (20 találat)

```java
--- 102–106. sor ---
  102    	public static void placeEarlyGuidePages(Level level, Room r){
  103    		//use a separate generator here so meta progression doesn't affect levelgen
  104 >> 		Random.pushGenerator();
  105    
  106    		//places the first guidebook page on floor 1
--- 110–115. sor ---
  110    			do {
  111    				//can't be on bottom row of tiles
  112 >> 				pos = level.pointToCell(new Point( Random.IntRange( r.left + 1, r.right - 1 ),
  113 >> 						Random.IntRange( r.top + 1, r.bottom - 2 )));
  114    			} while (pos == level.entrance() || level.map[pos] == Terrain.REGION_DECO);
  115    			level.drop( new Guidebook(), pos );
--- 122–127. sor ---
  122    			do {
  123    				//can't be on bottom row of tiles
  124 >> 				pos = level.pointToCell(new Point( Random.IntRange( r.left + 1, r.right - 1 ),
  125 >> 						Random.IntRange( r.top + 1, r.bottom - 2 )));
  126    			} while (pos == level.entrance() || level.map[pos] == Terrain.REGION_DECO);
  127    			GuidePage p = new GuidePage();
--- 130–134. sor ---
  130    		}
  131    
  132 >> 		Random.popGenerator();
  133    	}
  134    
--- 161–187. sor ---
  161    	}
  162    
  163 >> 	private static float[][] chances = new float[27][];
  164    	static {
  165    		//first 2 floors only use simpler entrance rooms
  166 >> 		chances[1] =  new float[]{4,3,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0};
  167 >> 		chances[2] =  chances[1];
  168 >> 		chances[3] =  new float[]{4,3,2,1, 0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0};
  169 >> 		chances[5] =  chances[4] = chances[3];
  170    
  171 >> 		chances[6] = new float[]{0,0,0,0,  4,3,2,1, 0,0,0,0, 0,0,0,0, 0,0,0,0};
  172 >> 		chances[10] = chances[9] = chances[8] = chances[7] = chances[6];
  173    
  174 >> 		chances[11] = new float[]{0,0,0,0, 0,0,0,0, 4,3,2,1, 0,0,0,0, 0,0,0,0};
  175 >> 		chances[15] = chances[14] = chances[13] = chances[12] = chances[11];
  176    
  177 >> 		chances[16] = new float[]{0,0,0,0, 0,0,0,0, 0,0,0,0, 4,3,2,1, 0,0,0,0};
  178 >> 		chances[20] = chances[19] = chances[18] = chances[17] = chances[16];
  179    
  180 >> 		chances[21] = new float[]{0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0, 4,3,2,1};
  181 >> 		chances[26] = chances[25] = chances[24] = chances[23] = chances[22] = chances[21];
  182    	}
  183    
  184    	public static StandardRoom createEntrance(){
  185 >> 		return Reflection.newInstance(rooms.get(Random.chances(chances[Dungeon.depth])));
  186    	}
  187    
```

#### RNG-audit: `levels/rooms/standard/entrance/LibraryRingEntranceRoom.java` (3 találat)

```java
--- 63–70. sor ---
   63    
   64    		int dirX = 0, dirY = 0;
   65 >> 		if (Random.Int(2) == 0){
   66 >> 			dirX = Random.Int(2) == 0 ? +1 : -1;
   67    		} else {
   68 >> 			dirY = Random.Int(2) == 0 ? +1 : -1;
   69    		}
   70    
```

#### RNG-audit: `levels/rooms/standard/exit/CircleWallEntranceRoom.java` (3 találat)

```java
--- 69–76. sor ---
   69    
   70    		int xDir = 0, yDir = 0;
   71 >> 		if (Random.Int(2) == 0) {
   72 >> 			xDir = Random.Int(2) == 0 ? 1 : -1;
   73    		} else {
   74 >> 			yDir = Random.Int(2) == 0 ? 1 : -1;
   75    		}
   76    
```

#### RNG-audit: `levels/rooms/standard/exit/CircleWallExitRoom.java` (3 találat)

```java
--- 69–76. sor ---
   69    
   70    		int xDir = 0, yDir = 0;
   71 >> 		if (Random.Int(2) == 0) {
   72 >> 			xDir = Random.Int(2) == 0 ? 1 : -1;
   73    		} else {
   74 >> 			yDir = Random.Int(2) == 0 ? 1 : -1;
   75    		}
   76    
```

#### RNG-audit: `levels/rooms/standard/exit/ExitRoom.java` (13 találat)

```java
--- 99–124. sor ---
   99    	}
  100    
  101 >> 	private static float[][] chances = new float[27][];
  102    	static {
  103    		//floor 1 only uses simpler exit rooms
  104 >> 		chances[1] =  new float[]{4,3,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0};
  105 >> 		chances[2] =  new float[]{4,3,2,1, 0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0};
  106 >> 		chances[5] =  chances[4] = chances[3] = chances[2];
  107    
  108 >> 		chances[6] = new float[]{0,0,0,0,  4,3,2,1, 0,0,0,0, 0,0,0,0, 0,0,0,0};
  109 >> 		chances[10] = chances[9] = chances[8] = chances[7] = chances[6];
  110    
  111 >> 		chances[11] = new float[]{0,0,0,0, 0,0,0,0, 4,3,2,1, 0,0,0,0, 0,0,0,0};
  112 >> 		chances[15] = chances[14] = chances[13] = chances[12] = chances[11];
  113    
  114 >> 		chances[16] = new float[]{0,0,0,0, 0,0,0,0, 0,0,0,0, 4,3,2,1, 0,0,0,0};
  115 >> 		chances[20] = chances[19] = chances[18] = chances[17] = chances[16];
  116    
  117 >> 		chances[21] = new float[]{0,0,0,0, 0,0,0,0, 0,0,0,0, 0,0,0,0, 4,3,2,1};
  118 >> 		chances[26] = chances[25] = chances[24] = chances[23] = chances[22] = chances[21];
  119    	}
  120    
  121    	public static StandardRoom createExit(){
  122 >> 		return Reflection.newInstance(rooms.get(Random.chances(chances[Dungeon.depth])));
  123    	}
  124    }
```

#### RNG-audit: `levels/rooms/standard/exit/LibraryRingExitRoom.java` (3 találat)

```java
--- 63–70. sor ---
   63    
   64    		int dirX = 0, dirY = 0;
   65 >> 		if (Random.Int(2) == 0){
   66 >> 			dirX = Random.Int(2) == 0 ? +1 : -1;
   67    		} else {
   68 >> 			dirY = Random.Int(2) == 0 ? +1 : -1;
   69    		}
   70    
```

#### RNG-audit: `levels/traps/DisintegrationTrap.java` (1 találat)

```java
--- 89–93. sor ---
   89    				Sample.INSTANCE.play( Assets.Sounds.RAY );
   90    			}
   91 >> 			target.damage( Random.NormalIntRange(30, 50) + scalingDepth(), this );
   92    			if (target == Dungeon.hero){
   93    				Hero hero = (Hero)target;
```

#### RNG-audit: `levels/traps/DistortionTrap.java` (8 találat)

```java
--- 64–70. sor ---
   64    
   65    		int nMobs = 3;
   66 >> 		if (Random.Int( 2 ) == 0) {
   67    			nMobs++;
   68 >> 			if (Random.Int( 2 ) == 0) {
   69    				nMobs++;
   70    			}
--- 83–87. sor ---
   83    
   84    		while (nMobs > 0 && candidates.size() > 0) {
   85 >> 			int index = Random.index( candidates );
   86    
   87    			respawnPoints.add( candidates.remove( index ) );
--- 97–101. sor ---
   97    			switch (summoned){
   98    				case 1:
   99 >> 					if (Dungeon.depth != 5 && Random.Int(100) == 0){
  100    						mob = new RatKing();
  101    						break;
--- 104–113. sor ---
  104    					int floor;
  105    					do {
  106 >> 						floor = Random.Int(25);
  107    					} while( Dungeon.bossLevel(floor));
  108    					mob = Reflection.newInstance(MobSpawner.getMobRotation(floor).get(0));
  109    					break;
  110    				case 2:
  111 >> 					switch (Random.Int(4)){
  112    						case 0: default:
  113    							Wraith.spawnAt(point);
--- 128–132. sor ---
  128    					break;
  129    				case 4:
  130 >> 					mob = Reflection.newInstance(Random.element(MobSpawner.RARE_ALTS.values()));
  131    					break;
  132    			}
--- 145–149. sor ---
  145    		}
  146    
  147 >> 		//important to process the visuals and pressing of cells last, so spawned mobs have a chance to occupy cells first
  148    		Trap t;
  149    		for (Mob mob : mobs){
```

#### RNG-audit: `levels/traps/GatewayTrap.java` (1 találat)

```java
--- 93–97. sor ---
   93    				}
   94    			}
   95 >> 			Random.shuffle(telePositions);
   96    
   97    			if (Dungeon.level.passable[telePos]
```

#### RNG-audit: `levels/traps/GeyserTrap.java` (5 találat)

```java
--- 60–64. sor ---
   60    		PathFinder.buildDistanceMap( pos, BArray.not( Dungeon.level.solid, null ), 2 );
   61    		for (int i = 0; i < PathFinder.distance.length; i++) {
   62 >> 			if (PathFinder.distance[i] == 2 && Random.Int(3) > 0){
   63    				Dungeon.level.setCellToWater(true, i);
   64    				if (fire != null){
--- 83–87. sor ---
   83    				//does the equivalent of a bomb's damage against fiery enemies.
   84    				if (Char.hasProp(ch, Char.Property.FIERY)){
   85 >> 					int dmg = Random.NormalIntRange(5 + scalingDepth(), 10 + scalingDepth()*2);
   86    					dmg *= 0.67f;
   87    					if (!ch.isImmune(GeyserTrap.class)){
--- 123–136. sor ---
  123    				}
  124    				if (!candidates.isEmpty()){
  125 >> 					targetpos = Random.element(candidates);
  126    				}
  127    			} else {
  128    				//random direction if it isn't the hero
  129 >> 				targetpos = pos + PathFinder.NEIGHBOURS8[Random.Int(8)];
  130    			}
  131    
  132    			//does the equivalent of a bomb's damage against fiery enemies.
  133    			if (Char.hasProp(ch, Char.Property.FIERY)){
  134 >> 				int dmg = Random.NormalIntRange(5 + scalingDepth(), 10 + scalingDepth()*2);
  135    				if (!ch.isImmune(GeyserTrap.class)){
  136    					ch.damage(dmg, this);
```

#### RNG-audit: `levels/traps/GnollRockfallTrap.java` (2 találat)

```java
--- 88–92. sor ---
   88    
   89    				//deals notably less damage than a regular rockfall trap, but ignores armor
   90 >> 				int damage = Random.NormalIntRange(6, 12);
   91    				ch.damage( Math.max(damage, 0) , this);
   92    
--- 103–107. sor ---
  103    					&& Dungeon.level.traps.get(cell) == null
  104    					&& Dungeon.level.plants.get(cell) == null
  105 >> 					&& Random.Int(2) == 0){
  106    				Level.set( cell, Terrain.MINE_BOULDER );
  107    				GameScene.updateMap(cell);
```

#### RNG-audit: `levels/traps/PoisonDartTrap.java` (3 találat)

```java
--- 112–116. sor ---
  112    									@Override
  113    									public void call() {
  114 >> 										int dmg = Random.NormalIntRange(4, 8) - finalTarget.drRoll();
  115    										finalTarget.damage(dmg, PoisonDartTrap.this);
  116    										if (finalTarget == Dungeon.hero){
--- 127–131. sor ---
  127    										}
  128    										Buff.affect( finalTarget, Poison.class ).set( poisonAmount() );
  129 >> 										Sample.INSTANCE.play(Assets.Sounds.HIT, 1, 1, Random.Float(0.8f, 1.25f));
  130    										finalTarget.sprite.bloodBurstA(finalTarget.sprite.center(), dmg);
  131    										finalTarget.sprite.flash();
--- 135–139. sor ---
  135    						return false;
  136    					} else {
  137 >> 						finalTarget.damage(Random.NormalIntRange(4, 8) - finalTarget.drRoll(), PoisonDartTrap.this);
  138    						Buff.affect( finalTarget, Poison.class ).set( poisonAmount() );
  139    						return true;
```

#### RNG-audit: `levels/traps/RockfallTrap.java` (1 találat)

```java
--- 100–104. sor ---
  100    					Buff.prolong(ch, Trap.HazardAssistTracker.class, HazardAssistTracker.DURATION);
  101    				}
  102 >> 				int damage = Random.NormalIntRange(5+scalingDepth(), 10+scalingDepth()*2);
  103    				damage -= ch.drRoll();
  104    				ch.damage( Math.max(damage, 0) , this);
```

#### RNG-audit: `levels/traps/SummoningTrap.java` (4 találat)

```java
--- 47–53. sor ---
   47    
   48    		int nMobs = 1;
   49 >> 		if (Random.Int( 2 ) == 0) {
   50    			nMobs++;
   51 >> 			if (Random.Int( 2 ) == 0) {
   52    				nMobs++;
   53    			}
--- 66–70. sor ---
   66    
   67    		while (nMobs > 0 && candidates.size() > 0) {
   68 >> 			int index = Random.index( candidates );
   69    
   70    			respawnPoints.add( candidates.remove( index ) );
--- 89–93. sor ---
   89    		}
   90    
   91 >> 		//important to process the visuals and pressing of cells last, so spawned mobs have a chance to occupy cells first
   92    		Trap t;
   93    		for (Mob mob : mobs){
```

#### RNG-audit: `levels/traps/WornDartTrap.java` (3 találat)

```java
--- 98–102. sor ---
   98    									@Override
   99    									public void call() {
  100 >> 										int dmg = Random.NormalIntRange(4, 8) - finalTarget.drRoll();
  101    										finalTarget.damage(dmg, WornDartTrap.this);
  102    										if (finalTarget == Dungeon.hero && !finalTarget.isAlive()){
--- 105–109. sor ---
  105    											if (reclaimed) Badges.validateDeathFromFriendlyMagic();
  106    										}
  107 >> 										Sample.INSTANCE.play(Assets.Sounds.HIT, 1, 1, Random.Float(0.8f, 1.25f));
  108    										finalTarget.sprite.bloodBurstA(finalTarget.sprite.center(), dmg);
  109    										finalTarget.sprite.flash();
--- 113–117. sor ---
  113    						return false;
  114    					} else {
  115 >> 						finalTarget.damage(Random.NormalIntRange(4, 8) - finalTarget.drRoll(), WornDartTrap.this);
  116    						return true;
  117    					}
```

#### RNG-audit: `plants/Plant.java` (1 találat)

```java
--- 96–100. sor ---
   96    		}
   97    
   98 >> 		if (Random.Float() < seedChance){
   99    			if (seedClass != null && seedClass != Rotberry.Seed.class) {
  100    				Dungeon.level.drop(Reflection.newInstance(seedClass), pos).sprite.drop();
```

#### RNG-audit: `scenes/AmuletScene.java` (1 találat)

```java
--- 172–176. sor ---
  172    
  173    		if ((timer -= Game.elapsed) < 0) {
  174 >> 			timer = Random.Float( 0.5f, 5f );
  175    
  176    			Speck star = (Speck)recycle( Speck.class );
```

#### RNG-audit: `scenes/GameScene.java` (4 találat)

```java
--- 638–648. sor ---
  638    				}
  639    
  640 >> 				//75%/100% chance, use level's seed so that we get the same result for the same level
  641    				//offset seed slightly to avoid output patterns
  642 >> 				Random.pushGenerator(Dungeon.seedCurDepth()+1);
  643 >> 					if (reqSecrets <= 0 && Random.Int(4) < 2+Dungeon.hero.pointsInTalent(Talent.ROGUES_FORESIGHT)){
  644    						GLog.p(Messages.get(this, "secret_hint"));
  645    					}
  646 >> 				Random.popGenerator();
  647    			}
  648    
```

#### RNG-audit: `scenes/HeroSelectScene.java` (3 találat)

```java
--- 838–842. sor ---
  838    							HeroClass randomCls;
  839    							do {
  840 >> 								randomCls = Random.oneOf(HeroClass.values());
  841    							} while (!randomCls.isUnlocked());
  842    							setSelectedHero(randomCls);
--- 925–929. sor ---
  925    								chalMasks.add((int)Math.pow(2, i));
  926    							}
  927 >> 							Random.shuffle(chalMasks);
  928    							int mask = 0;
  929    							for (int i = 0; i < chals; i++){
--- 938–942. sor ---
  938    							HeroClass randomCls;
  939    							do {
  940 >> 								randomCls = Random.oneOf(HeroClass.values());
  941    							} while (!randomCls.isUnlocked());
  942    							setSelectedHero(randomCls);
```

#### RNG-audit: `scenes/InterlevelScene.java` (9 találat)

```java
--- 175–183. sor ---
  175    
  176    		//for portrait users, each run the splashes change what details they focus on
  177 >> 		Random.pushGenerator(seed+lastRegion);
  178    			switch (lastRegion){
  179    				case 1:
  180    					loadingAsset = Assets.Splashes.SEWERS;
  181 >> 					switch (Random.Int(2)){
  182    						case 0: loadingCenter = 180; break; //focus on rats and left side
  183    						case 1: loadingCenter = 485; break; //focus on center pipe and door
--- 186–190. sor ---
  186    				case 2:
  187    					loadingAsset = Assets.Splashes.PRISON;
  188 >> 					switch (Random.Int(3)){
  189    						case 0: loadingCenter = 190; break; //focus on left skeleton
  190    						case 1: loadingCenter = 402; break; //focus on center arch
--- 193–197. sor ---
  193    				case 3:
  194    					loadingAsset = Assets.Splashes.CAVES;
  195 >> 					switch (Random.Int(3)){
  196    						case 0: loadingCenter = 340; break; //focus on center gnoll groups
  197    						case 1: loadingCenter = 625; break; //focus on right gnoll
--- 200–204. sor ---
  200    				case 4:
  201    					loadingAsset = Assets.Splashes.CITY;
  202 >> 					switch (Random.Int(3)){
  203    						case 0: loadingCenter = 275; break; //focus on left bookcases
  204    						case 1: loadingCenter = 485; break; //focus on center pathway
--- 207–211. sor ---
  207    				case 5: default:
  208    					loadingAsset = Assets.Splashes.HALLS;
  209 >> 					switch (Random.Int(3)){
  210    						case 0: loadingCenter = 145; break; //focus on left arches
  211    						case 1: loadingCenter = 400; break; //focus on ripper demon
--- 213–217. sor ---
  213    					break;
  214    			}
  215 >> 		Random.popGenerator();
  216    
  217    		if (DeviceCompat.isDebug()){
--- 599–604. sor ---
  599    					// we don't use the generator stack as levelgen may be occurring
  600    					// and we don't want to accidentally use a seeded generator
  601 >> 					(w + insets.left - loadingText.width() - 4) + 4*(Random.Float(false)-0.5f),
  602 >> 					(h + insets.top - loadingText.height() - 6) + 4*(Random.Float(false)-0.5f)
  603    			);
  604    			align(loadingText);
```

#### RNG-audit: `scenes/SurfaceScene.java` (11 találat)

```java
--- 126–133. sor ---
  126    		if (!dayTime) {
  127    			for (int i=0; i < NSTARS; i++) {
  128 >> 				float size = Random.Float();
  129    				ColorBlock star = new ColorBlock( size, size, 0xFFFFFFFF );
  130 >> 				star.x = Random.Float( SKY_WIDTH ) - size / 2;
  131 >> 				star.y = Random.Float( SKY_HEIGHT ) - size / 2;
  132    				star.am = size * (1 - star.y / SKY_HEIGHT);
  133    				window.add( star );
--- 137–141. sor ---
  137    		float range = SKY_HEIGHT * 2 / 3;
  138    		for (int i=0; i < NCLOUDS; i++) {
  139 >> 			Cloud cloud = new Cloud( (NCLOUDS - 1 - i) * (range / NCLOUDS) + Random.Float( range / NCLOUDS ), dayTime );
  140    			window.add( cloud );
  141    		}
--- 161–165. sor ---
  161    				Pet pet = new Pet();
  162    				pet.rm = pet.gm = pet.bm = 1.2f;
  163 >> 				pet.x = Random.Int(SKY_WIDTH)-10;
  164    				pet.y = SKY_HEIGHT - pet.height;
  165    				window.add(pet);
--- 279–283. sor ---
  279    			while (ratJumpTimer <= 0f) {
  280    				ratJumpTimer += 0.02f;
  281 >> 				Random.element(rats).jump();
  282    			}
  283    		}
--- 369–373. sor ---
  369    			int index;
  370    			do {
  371 >> 				index = Random.Int( 3 );
  372    			} while (index == lastIndex);
  373    
--- 389–393. sor ---
  389    
  390    			scale.set( 1 - y / SKY_HEIGHT );
  391 >> 			x = Random.Float( SKY_WIDTH + width() ) - width();
  392    			speed.x = scale.x * (dayTime ? +8 : -8);
  393    
--- 444–448. sor ---
  444    		private float ty;
  445    
  446 >> 		private double a = Random.Float( 5 );
  447    		private double angle;
  448    
--- 453–457. sor ---
  453    			super( Assets.Interfaces.SURFACE );
  454    
  455 >> 			frame( 88 + Random.Int( 4 ) * WIDTH, 60, WIDTH, HEIGHT );
  456    
  457    			this.tx = tx;
--- 464–468. sor ---
  464    		public void update() {
  465    			super.update();
  466 >> 			a += Random.Float( Game.elapsed * 5 );
  467    			angle = (2 + Math.cos( a )) * (forward ? +0.2 : -0.2);
  468    
```

#### RNG-audit: `sprites/CharSprite.java` (1 találat)

```java
--- 150–154. sor ---
  150    
  151    		place( ch.pos );
  152 >> 		turnTo( ch.pos, Random.Int( Dungeon.level.length() ) );
  153    		renderShadow = true;
  154    
```

#### RNG-audit: `sprites/GooSprite.java` (1 találat)

```java
--- 196–200. sor ---
  196    
  197    			size = 4;
  198 >> 			speed.polar( -Random.Float( PointF.PI ), Random.Float( 32, 48 ) );
  199    		}
  200    
```

#### RNG-audit: `sprites/ItemSprite.java` (6 találat)

```java
--- 179–183. sor ---
  179    		if (heap != null && heap.seen && heap.peek() instanceof Gold) {
  180    			CellEmitter.center( heap.pos ).burst( Speck.factory( Speck.COIN ), 5 );
  181 >> 			Sample.INSTANCE.play( Assets.Sounds.GOLD, 1, 1, Random.Float( 0.9f, 1.1f ) );
  182    		}
  183    	}
--- 347–361. sor ---
  347    
  348    					if (Dungeon.level.water[heap.pos]) {
  349 >> 						Sample.INSTANCE.play( Assets.Sounds.WATER, 0.8f, Random.Float( 1f, 1.45f ) );
  350    					} else if (Dungeon.level.map[heap.pos] == Terrain.EMPTY_SP) {
  351 >> 						Sample.INSTANCE.play( Assets.Sounds.STURDY, 0.8f, Random.Float( 1.16f, 1.25f ) );
  352    					} else if (Dungeon.level.map[heap.pos] == Terrain.GRASS
  353    							|| Dungeon.level.map[heap.pos] == Terrain.EMBERS
  354    							|| Dungeon.level.map[heap.pos] == Terrain.FURROWED_GRASS){
  355 >> 						Sample.INSTANCE.play( Assets.Sounds.GRASS, 0.8f, Random.Float( 1.16f, 1.25f ) );
  356    					} else if (Dungeon.level.map[heap.pos] == Terrain.HIGH_GRASS) {
  357 >> 						Sample.INSTANCE.play( Assets.Sounds.STEP, 0.8f, Random.Float( 1.16f, 1.25f ) );
  358    					} else {
  359 >> 						Sample.INSTANCE.play( Assets.Sounds.STEP, 0.8f, Random.Float( 1.16f, 1.25f ));
  360    					}
  361    				}
```

#### RNG-audit: `sprites/MobSprite.java` (1 találat)

```java
--- 59–63. sor ---
   59    
   60    		origin.set( width / 2, height - DungeonTilemap.SIZE / 2 );
   61 >> 		angularSpeed = Random.Int( 2 ) == 0 ? -720 : 720;
   62    		am = 1;
   63    
```

#### RNG-audit: `sprites/MonkSprite.java` (1 találat)

```java
--- 58–62. sor ---
   58    	public void attack( int cell ) {
   59    		super.attack( cell );
   60 >> 		if (Random.Float() < 0.5f) {
   61    			play( kick );
   62    		}
```

#### RNG-audit: `sprites/RipperSprite.java` (1 találat)

```java
--- 33–37. sor ---
   33    	private Animation leap;
   34    
   35 >> 	private boolean alt = Random.Int(2) == 0;
   36    
   37    	public RipperSprite() {
```

#### RNG-audit: `sprites/SeniorSprite.java` (1 találat)

```java
--- 58–62. sor ---
   58    	public void attack( int cell ) {
   59    		super.attack( cell );
   60 >> 		if (Random.Float() < 0.3f) {
   61    			play( kick );
   62    		}
```

#### RNG-audit: `sprites/SheepSprite.java` (1 találat)

```java
--- 45–49. sor ---
   45    
   46    		play( idle );
   47 >> 		curFrame = Random.Int( curAnim.frames.length );
   48    	}
   49    }
```

#### RNG-audit: `tiles/DungeonTileSheet.java` (3 találat)

```java
--- 473–484. sor ---
  473    
  474    	public static void setupVariance(int size, long seed){
  475 >> 		Random.pushGenerator( seed );
  476    
  477    			tileVariance = new byte[size];
  478    			for (int i = 0; i < tileVariance.length; i++) {
  479 >> 				tileVariance[i] = (byte) Random.Int(100);
  480    			}
  481    
  482 >> 		Random.popGenerator();
  483    	}
  484    
```

#### RNG-audit: `ui/AttackIndicator.java` (1 találat)

```java
--- 128–132. sor ---
  128    			} else {
  129    				active = true;
  130 >> 				lastTarget = Random.element( candidates );
  131    				updateImage();
  132    				flash();
```

#### RNG-audit: `ui/BadgesGrid.java` (1 találat)

```java
--- 132–136. sor ---
  132    			super.update();
  133    
  134 >> 			if (unlocked && Random.Float() < Game.elapsed * 0.1) {
  135    				BadgeBanner.highlight( icon, badge.image );
  136    			}
```

#### RNG-audit: `ui/TalentsPane.java` (1 találat)

```java
--- 203–207. sor ---
  203    									if (index == 0 || index == 1){
  204    										while (Dungeon.hero.talentPointsAvailable(tier) > 0){
  205 >> 											TalentButton button = Random.element(buttons);
  206    											if (Dungeon.hero.pointsInTalent(button.talent) < button.talent.maxPoints()){
  207    												button.upgradeTalent();
```

#### RNG-audit: `ui/TitleBackground.java` (53 találat)

```java
--- 287–294. sor ---
  287    	public RectF getArchFrame(){
  288    
  289 >> 		int tile = Random.chances(arch_chances);
  290    		if (tile == -1){
  291    			arch_chances = INIT_ARCH_CHANCES.clone();
  292 >> 			tile = Random.chances(arch_chances);
  293    		}
  294    		arch_chances[tile]--;
--- 323–327. sor ---
  323    		//if we aren't low enough, add more arch layers
  324    		while (bottom < height){
  325 >> 			float left = -5 + (-33.334f * Random.Int(1, 9) * scale);
  326    			while (left < width){
  327    				Image arch = new Image(Assets.Splashes.Title.ARCHS);
--- 346–353. sor ---
  346    	public RectF getClusterFrame(){
  347    
  348 >> 		int tile = Random.chances(cluster_chances);
  349    		if (tile == -1){
  350    			cluster_chances = INIT_CLUSTER_CHANCES.clone();
  351 >> 			tile = Random.chances(cluster_chances);
  352    		}
  353    		cluster_chances[tile]--;
--- 375–383. sor ---
  375    				float flex = 0;
  376    				do {
  377 >> 					cluster.x = Random.Float(-cluster.width()/3f, width - 2*cluster.width()/3f);
  378    					flex += 1;
  379    				} while (Math.abs(cluster.x - lastX) < density*(cluster.width()/2f - flex));
  380 >> 				cluster.y = bottom - cluster.height() + Random.Float(cluster.height()/2f, cluster.height())/density;
  381 >> 				cluster.angle = Random.Float(-20, 20);
  382    				bottom = cluster.y + cluster.height();
  383    				lastX = cluster.x;
--- 395–403. sor ---
  395    			float flex = 0;
  396    			do {
  397 >> 				cluster.x = Random.Float(-cluster.width()/3f, width - 2*cluster.width()/3f);
  398    				flex += 1;
  399    			} while (Math.abs(cluster.x - lastX) < density*(cluster.width()/2f - flex));
  400 >> 			cluster.y = bottom - cluster.height() + Random.Float(cluster.height()/2f, cluster.height())/density;
  401 >> 			cluster.angle = Random.Float(-20, 20);
  402    
  403    			cluster.brightness(0.5f);
--- 430–438. sor ---
  430    				float flex = 0;
  431    				do {
  432 >> 					cluster.x = Random.Float(-cluster.width()/3f, width - 2*cluster.width()/3f);
  433    					flex += 1;
  434    				} while (Math.abs(cluster.x - lastX) < density*(cluster.width()/2f - flex));
  435 >> 				cluster.y = bottom - cluster.height() + Random.Float(cluster.height()/2f, cluster.height())/density;
  436 >> 				cluster.angle = Random.Float(-20, 20);
  437    				bottom = cluster.y + cluster.height();
  438    				lastX = cluster.x;
--- 450–458. sor ---
  450    			float flex = 0;
  451    			do {
  452 >> 				cluster.x = Random.Float(-cluster.width()/3f, width - 2*cluster.width()/3f);
  453    				flex += 1;
  454    			} while (Math.abs(cluster.x - lastX) < density*(cluster.width()/2f - flex));
  455 >> 			cluster.y = bottom - cluster.height() + Random.Float(cluster.height()/2f, cluster.height())/density;
  456 >> 			cluster.angle = Random.Float(-20, 20);
  457    
  458    			cluster.brightness(0.75f);
--- 477–484. sor ---
  477    		int tile = -1;
  478    		do {
  479 >> 			tile = Random.chances(mid_chances);
  480    			if (tile == -1) {
  481    				mid_chances = INIT_MID_CHANCES.clone();
  482 >> 				tile = Random.chances(mid_chances);
  483    			}
  484    		} while (lastMids.contains(tile));
--- 510–521. sor ---
  510    			for (Image mid : toMove){
  511    				mid.frame(getMidFrame());
  512 >> 				mid.scale.set(scale * Random.Float(0.75f, 1.25f));
  513    				float flex = 0;
  514    				do {
  515 >> 					mid.x = Random.Float(-mid.width()/3f, width - 2*mid.width()/3f);
  516    					flex += 1;
  517    				} while (Math.abs(mid.x - lastX) < density*(mid.width()*0.75f - flex));
  518 >> 				mid.y = bottom - mid.height() + Random.Float(mid.height()*0.75f, mid.height())/density;
  519 >> 				mid.angle = Random.Float(-20, 20);
  520    				bottom = mid.y + mid.height();
  521    				lastX = mid.x;
--- 529–542. sor ---
  529    			Image mid = new Image(Assets.Splashes.Title.MID_MIXED);
  530    			mid.frame(getMidFrame());
  531 >> 			mid.scale.set(scale * Random.Float(0.75f, 1.25f));
  532    			mid.brightness(0.9f);
  533    
  534    			float flex = 0;
  535    			do {
  536 >> 				mid.x = Random.Float(-mid.width()/3f, width - 2*mid.width()/3f);
  537    				flex += 1;
  538    			} while (Math.abs(mid.x - lastX) < density*(mid.width()*0.75f - flex));
  539 >> 			mid.y = bottom - mid.height() + Random.Float(mid.height()/2f, mid.height())/density;
  540 >> 			mid.angle = Random.Float(-20, 20);
  541    
  542    			mids1.add(mid);
--- 565–576. sor ---
  565    			for (Image mid : toMove){
  566    				mid.frame(getMidFrame());
  567 >> 				mid.scale.set(scale * Random.Float(1.25f, 1.75f));
  568    				float flex = 0;
  569    				do {
  570 >> 					mid.x = Random.Float(-mid.width()/3f, width - 2*mid.width()/3f);
  571    					flex += 1;
  572    				} while (Math.abs(mid.x - lastX) < density*(mid.width()*0.75f - flex));
  573 >> 				mid.y = bottom - mid.height() + Random.Float(mid.height()/2f, mid.height())/density;
  574 >> 				mid.angle = Random.Float(-20, 20);
  575    				bottom = mid.y + mid.height();
  576    				lastX = mid.x;
--- 584–596. sor ---
  584    			Image mid = new Image(Assets.Splashes.Title.MID_MIXED);
  585    			mid.frame(getMidFrame());
  586 >> 			mid.scale.set(scale * Random.Float(1.25f, 1.75f));
  587    
  588    			float flex = 0;
  589    			do {
  590 >> 				mid.x = Random.Float(-mid.width()/3f, width - 2*mid.width()/3f);
  591    				flex += 1;
  592    			} while (Math.abs(mid.x - lastX) < density*(mid.width()*0.75f - flex));
  593 >> 			mid.y = bottom - mid.height() + Random.Float(mid.height()/2f, mid.height())/density;
  594 >> 			mid.angle = Random.Float(-20, 20);
  595    
  596    			mids2.add(mid);
--- 613–620. sor ---
  613    		int tile = -1;
  614    		do {
  615 >> 			tile = Random.chances(small_chances);
  616    			if (tile == -1) {
  617    				small_chances = INIT_SMALL_CHANCES.clone();
  618 >> 				tile = Random.chances(small_chances);
  619    			}
  620    		} while (lastSmalls.contains(tile));
--- 646–657. sor ---
  646    			for (Image small : toMove) {
  647    				small.frame(getSmallFrame());
  648 >> 				small.scale.set(scale * Random.Float(0.75f, 1.25f));
  649    				float flex = 0;
  650    				do {
  651 >> 					small.x = Random.Float(small.width() / 3f, width - 4 * small.width() / 3f);
  652    					flex += 1;
  653    				} while (Math.abs(small.x - lastX) < density * (small.width() - flex));
  654 >> 				small.y = bottom - small.height()/2f + Random.Float(small.height() / 2f, small.height()) / density;
  655 >> 				small.angle = Random.Float(-20, 20);
  656    				bottom = small.y + small.height();
  657    				lastX = small.x;
--- 665–678. sor ---
  665    			Image small = new Image(Assets.Splashes.Title.FRONT_SMALL);
  666    			small.frame(getSmallFrame());
  667 >> 			small.scale.set(scale * Random.Float(0.75f, 1.25f));
  668    			small.brightness(0.8f);
  669    
  670    			float flex = 0;
  671    			do {
  672 >> 				small.x = Random.Float(small.width() / 3f, width - 4 * small.width() / 3f);
  673    				flex += 1;
  674    			} while (Math.abs(small.x - lastX) < density * (small.width() - flex));
  675 >> 			small.y = bottom - small.height()/2f + Random.Float(small.height() / 2f, small.height()) / density;
  676 >> 			small.angle = Random.Float(-20, 20);
  677    
  678    			smallFars.add(small);
--- 701–712. sor ---
  701    			for (Image small : toMove){
  702    				small.frame(getSmallFrame());
  703 >> 				small.scale.set(scale * Random.Float(2f, 2.5f));
  704    				float flex = 0;
  705    				do {
  706 >> 					small.x = Random.Float(-small.width()/3f, width - 2*small.width()/3f);
  707    					flex += 1;
  708    				} while (Math.abs(small.x - lastX) < density*(small.width() - flex));
  709 >> 				small.y = bottom - small.height() + Random.Float(small.height()/2f, small.height())/density;
  710 >> 				small.angle = Random.Float(-20, 20);
  711    				bottom = small.y + small.height();
  712    				lastX = small.x;
--- 720–732. sor ---
  720    			Image small = new Image(Assets.Splashes.Title.FRONT_SMALL);
  721    			small.frame(getSmallFrame());
  722 >> 			small.scale.set(scale * Random.Float(2f, 2.5f));
  723    
  724    			float flex = 0;
  725    			do {
  726 >> 				small.x = Random.Float(-small.width()/3f, width - 2*small.width()/3f);
  727    				flex += 1;
  728    			} while (Math.abs(small.x - lastX) < density*(small.width() - flex));
  729 >> 			small.y = bottom - small.height() + Random.Float(small.height()/2f, small.height())/density;
  730 >> 			small.angle = Random.Float(-20, 20);
  731    
  732    			smallCloses.add(small);
```

#### RNG-audit: `ui/changelist/v0_1_X_Changes.java` (1 találat)

```java
--- 60–64. sor ---
   60    
   61    		changes.addButton( new ChangeButton(new Blandfruit(),
   62 >> 				"Players who chance upon gardens or who get lucky while trampling grass may come across a new plant: the _Blandfruit._\n\n" +
   63    				"As the name implies, the fruit from this plant is pretty unexceptional, and will barely do anything for you on its own. Perhaps there is some way to prepare the fruit with another ingredient..."));
   64    
```

#### RNG-audit: `ui/changelist/v0_2_X_Changes.java` (1 találat)

```java
--- 80–84. sor ---
   80    
   81    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.BANDOLIER, null), "New Content",
   82 >> 				"_-_ The huntress has been buffed: starts with Potion of Mind Vision identified, now benefits from strength on melee attacks, and has a chance to reclaim a single used ranged weapon from each defeated enemy.\n\n" +
   83    				"_-_ A new container: The Potion Bandolier! Potions can now shatter from frost, but the bandolier can protect them.\n\n" +
   84    				"_-_ Shops now stock a much greater variety of items, some item prices have been rebalanced.\n\n" +
```

#### RNG-audit: `ui/changelist/v0_4_X_Changes.java` (1 találat)

```java
--- 107–111. sor ---
  107    				"_-_ Runic blade damage reduced\n" +
  108    				"_-_ Grim enchant now procs more often\n" +
  109 >> 				"_-_ Glyph of stone adds more weight\n" +
  110    				"_-_ Glyph of potential procs less often\n" +
  111    				"_-_ Wand of Fireblast less dangerous to caster\n" +
```

#### RNG-audit: `ui/changelist/v0_6_X_Changes.java` (20 találat)

```java
--- 170–181. sor ---
  170    				"The Lucky enchant is a nice overall DPS increase, but comes at the cost of consistency. The problem is that with a bit of bad luck it's possible to do 0x damage many times in a row.\n\n" +
  171    				"Lucky has been adjusted to reign in the extremes of bad luck, and to give a little more strategy to using it.\n\n" +
  172 >> 				"_-_ Base chance to deal 2x damage reduced to 50% from 60%\n" +
  173    				"_-_ Each time 0x damage is dealt, the next hit will be much more likely to deal 2x damage"));
  174    
  175    		changes.addButton( new ChangeButton(new Image(Assets.Sprites.MAGE, 0, 90, 12, 15), "Warlock",
  176 >> 				"Soul mark chance changed. Now has a 10% chance to activate per wand level, stacking multiplicatively, with a base of 10% at +0.\n" +
  177    				"e.g. +0 is 10%, +1 is 19%, +2 is 27%, etc.\n\n" +
  178 >> 				"Previous soul mark chance was 9% at base plus 6% per level, stacking linearly.\n\n" +
  179 >> 				"This substantially increases soul mark chance at wand levels +1 to +5"));
  180    
  181    		changes.addButton( new ChangeButton( new Image(Assets.Sprites.HUNTRESS, 0, 15, 12, 15), "Huntress",
--- 194–198. sor ---
  194    				"_-_ Bone explosion damage up to 6-12 from 2-10\n" +
  195    				"_-_ Armor is now 2x effective against bone explosion, up from 0.5x\n\n" +
  196 >> 				"_-_ Loot drop chance reduced to 1/8, from 1/5"));
  197    
  198    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.KIT, null), "Rogue Garb and Huntress Cloak",
--- 318–324. sor ---
  318    				"Paralysis is an extremely powerful debuff, and its ability to completely immobilize the player or an enemy while they are killed needs to be adjusted.\n" +
  319    				"\n" +
  320 >> 				"Chance to resist paralysis is now based on all recent damage taken while paralyzed, instead of each specific instance of damage separately.\n" +
  321    				"\n" +
  322 >> 				"This means that after taking around half current HP in damage, breaking from paralysis becomes very likely, and immediately re-applying paralysis will not reset this resist chance."));
  323    
  324    		changes.addButton( new ChangeButton(new Image(Assets.Environment.TILES_SEWERS, 176, 16, 16, 16), "Chasm changes",
--- 341–345. sor ---
  341    				"Heal potion drops have had their RNG bounded in shattered for a long time, but this bound was always fairly lax. This meant that people who wanted to slowly farm for potions could still amass large numbers of them. I have decided to reign this in more harshly.\n" +
  342    				"\n" +
  343 >> 				"_-_ Health potion drops now lower in probability more quickly after potions have already been dropped from a given enemy type\n" +
  344    				"\n" +
  345    				"This change should not seriously affect the average player, but does make hoarding health potions much less feasible."));
--- 375–379. sor ---
  375    		changes.addButton( new ChangeButton( new Image(Assets.Sprites.HUNTRESS, 0, 15, 12, 15), "Huntress",
  376    				"Huntress adjusted due to ranged weapon changes (note that this is not a full class rework):\n\n" +
  377 >> 				"_-_ Huntress no longer has a chance to reclaim a single ranged weapon.\n\n" +
  378    				"_-_ Missile weapons now have 50% greater durability when used by the huntress.\n\n" +
  379    				"_-_ Boomerang dmg increased to 1-6 from 1-5\n" +
--- 391–395. sor ---
  391    				"Ring of Sharpshooting overhauled\n\n" +
  392    				"_-_ No longer grants bonus accuracy\n\n" +
  393 >> 				"_-_ Now increases ranged weapon durability, instead of giving a chance to not consume them\n\n" +
  394    				"_-_ Now increases ranged weapon damage, scaling based on the weapon's initial damage."));
  395    
--- 417–421. sor ---
  417    				"_-_ Performance improvements to the fog of war & mind vision.\n\n" +
  418    				"_-_ Improved the consistency of how ranged traps pick targets.\n\n" +
  419 >> 				"_-_ Weapons and armor can now be found upgraded and cursed. Overall curse chance unchanged.\n\n" +
  420    				"_-_ Each shop now always stocks 2 random tipped darts\n\n" +
  421    				"_-_ Starting weapons can no longer appear in hero's remains\n\n" +
--- 447–451. sor ---
  447    				"Thanks to the increased flexibility of the improved resistance system, buffing the ring of elements is now possible!\n\n" +
  448    				"_-_ Now reduces the duration and damage of harmful effects significantly more at higher levels.\n\n" +
  449 >> 				"_-_ Rather than granting a chance to resist elemental/magic damage, ring now grants a set percentage resistance to these effects, which increases each level.\n\n" +
  450    				"_-_ Ring now applies to more elemental/magical effects than before."));
  451    
--- 453–459. sor ---
  453    				"The warlock is underperforming relative to the battlemage at the moment, and so he is getting an adjustment to his ability.\n\n" +
  454    				"This should hopefully both increase his power, and further encourage investing upgrades in wands.\n\n" +
  455 >> 				"_-_ Reduced the base soul mark chance by 40%\n" +
  456 >> 				"_-_ Increased soul mark chance scaling by 100%\n\n" +
  457 >> 				"Soul mark chance reaches pre-adjustment levels at a +2 wand, and grows from there."));
  458    
  459    		changes.addButton( new ChangeButton( new ItemSprite(ItemSpriteSheet.WAND_MAGIC_MISSILE, null), "Minor Wand buffs",
--- 528–532. sor ---
  528    				"_-_ Gains hunger 20% more slowly\n" +
  529    				"_-_ Identifies rings by wearing them\n" +
  530 >> 				"_-_ Has an increased chance to detect secrets\n\n" +
  531    				"These abilities have been _added:_\n" +
  532    				"_-_ Searches in a wider radius than other heroes\n" +
--- 739–748. sor ---
  739    				"_-_ Curses no longer affect ring upgrades, it is now impossible to find negatively upgraded rings.\n\n" +
  740    				"_-_ Cursed rings are now always harmful regardless of their level, until the curse is cleansed.\n\n" +
  741 >> 				"_-_ Scrolls of upgrade have a chance to remove curses on a ring, scrolls of remove curse will always remove the curse."));
  742    
  743    		changes.addButton( new ChangeButton( new ItemSprite(ItemSpriteSheet.RING_AMETHYST, null), new RingOfWealth().trueName(),
  744    				"The ring of wealth is getting a change in emphasis, moving away from affecting items generally, and instead affecting item drops more strongly.\n\n" +
  745    				"_-_ No longer grants any benefit to item spawns when levels are generated.\n\n" +
  746 >> 				"_-_ Now has a chance to generate extra loot when defeating enemies.\n\n" +
  747    				"I'm planning to make further tweaks to this item in future updates."));
  748    
--- 896–902. sor ---
  896    				"Lucky enchant rebalanced:\n" +
  897    				"_-_ now deals 2x/0x damage, instead of min/max\n" +
  898 >> 				"_-_ base chance to deal 2x increased by ~10%\n\n" +
  899    				"Glyph of Viscosity rebalanced:\n" +
  900 >> 				"_-_ proc chance reduced by ~25% \n" +
  901    				"_-_ damage over time reverted from 15% to 10%\n\n" +
  902    				"_-_ Glyph of Entanglement root time reduced by 40%\n\n" +
```

#### RNG-audit: `ui/changelist/v0_7_X_Changes.java` (16 találat)

```java
--- 110–114. sor ---
  110    		changes.addButton( new ChangeButton(new Image(Assets.Sprites.RAT, 0, 15, 16, 15), "Enemy Changes",
  111    				"_-_ Significantly improved the consistency of enemy spawns (large numbers of the same enemy and large enemy groups should be less common)\n\n" +
  112 >> 				"_-_ Adjusted enemy spawn chances on floors 1-10 to make room for new enemies\n\n" +
  113    				"_-_ Skeletons no longer rarely appear on floor 4\n\n" +
  114    				"_-_ Guards no longer drop healing potions, they are now dropped by necromancers\n" +
--- 161–166. sor ---
  161    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.LONGSWORD, new ItemSprite.Glowing( 0x440066 )), "Glyph/Enchant Buffs",
  162    				"I'm giving some significant buffs to underperforming rare enchants/glyphs:\n\n" +
  163 >> 				"_-_ Proc chance for corruption enchant increased by ~25% at all levels\n\n" +
  164 >> 				"_-_ Proc chance for glyph of affection increased by ~50% at +0, scaling to ~10% at +10"));
  165    
  166    		changes = new ChangeInfo(Messages.get(ChangesScene.class, "nerfs"), false, null);
--- 175–179. sor ---
  175    
  176    		changes.addButton( new ChangeButton(new WandOfCorruption(),
  177 >> 				"Corruption is performing extremely well when invested in, so I'm buffing its base power but reducing its upgraded power. I'm also putting more emphasis on debuffs helping corruption chances:\n\n" +
  178    				"_-_ Corruption resistance reduction from minor debuffs up to 25% from 20%\n" +
  179    				"_-_ Corruption resistance reduction from major debuffs up to 50% from 33%\n" +
--- 279–285. sor ---
  279    				"_-_ Blazing Enchantment bonus damage increased to 2/3 of burning damage, from 1-3.\n" +
  280    				"_-_ Shocking Enchantment damage increased to 40% from 33%.\n" +
  281 >> 				"_-_ Blooming Enchantment chance for a second tile of grass increased to 10% per level, from 5%.\n" +
  282 >> 				"_-_ Lucky Enchantment proc chance scaling with levels increased by ~2x.\n" +
  283 >> 				"_-_ Corrupting Enchantment base proc chance increased to 15% from 10%, scaling reduced to compensate.\n\n" +
  284    				"_-_ Glyph of Flow now grants a flat 2x speed boost in water, up from 1.5x + 0.1x per level."));
  285    
--- 335–339. sor ---
  335    				"_-_ Lucky and blooming are now uncommon enchants, instead of rare and common.\n\n" +
  336    				"_-_ Kinetic is a new common enchantment! This enchantment preserves excess damage when an enemy is killed and applies it to your next hit.\n\n" +
  337 >> 				"_-_ Corrupting is a new rare enchantment! When killing an enemy, there is a chance you will corrupt it instead."));
  338    
  339    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.KUNAI, null), "New Thrown Weapons",
--- 410–417. sor ---
  410    
  411    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.ARMOR_SCALE, new ItemSprite.Glowing( 0x663300 )), "Enchant/Glyph Buffs",
  412 >> 				"_-_ Vampiric now has a chance to heal for large amounts, instead of always healing for small amounts.\n\n" +
  413    				"_-_ Entanglement no longer roots, now only applies herbal armor buff. Amount of herbal armor granted reduced to compensate.\n\n" +
  414    				"_-_ Affection charm duration up to 8-12 from 4-12. This means an affection proc now guarantees a free hit.\n\n" +
  415 >> 				"_-_ Potential no longer grants small amounts of partial charge on every hit, now has a chance to grant one full charge instead. Overall amount of charge given increased by ~20%."));
  416    
  417    		changes = new ChangeInfo(Messages.get(ChangesScene.class, "nerfs"), false, null);
--- 479–484. sor ---
  479    
  480    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.MAGIC_INFUSE, null), "Enchantment Adjustments",
  481 >> 				"_-_ Significantly adjusted when enchants/glyphs are lost when items are upgraded. Items are now always safe up to +4, then have a growing chance until +8 where enchantment loss is guaranteed.\n\n" +
  482 >> 				"_-_ Upgrades now have a set 33% chance to cleanse curses, instead of a chance which scales with level.\n\n" +
  483    				"Magical Infusion spell adjusted:\n" +
  484    				"_-_ Recipe changed to: upgrade + catalyst + 4 energy.\n" +
--- 568–573. sor ---
  568    				"_-_ Special item drops now happen ~50% more often\n" +
  569    				"_-_ The ring of wealth now awards a greater variety of items from special drops\n" +
  570 >> 				"_-_ special wealth drops have a 1/10 chance to award a high value item\n" +
  571 >> 				"_-_ Wraiths and minion enemies no longer have a chance to generate wealth items"));
  572    
  573    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.SPEAR, new ItemSprite.Glowing(0x00FFFF)), "Buffed Enchants",
--- 685–689. sor ---
  685    		changes.addButton( new ChangeButton( new Image(Assets.Sprites.ROGUE, 0, 15, 12, 15), "Hero Buffs",
  686    				"_-_ Rogue's cloak of shadows base charge speed increased by ~11%, scaling reduced to compensate.\n\n" +
  687 >> 				"_-_ Warlock's soul mark base chance increased to 15% from 10%, scaling reduced to compensate.\n\n" +
  688    				"_-_ Warlock's soul mark hunger restoration increased by 100%, health restoration increased by 33%."));
  689    
--- 804–808. sor ---
  804    				"_-_ Potion and scroll drops are now slightly more varied.\n" +
  805    				"_-_ Reduced the droprate of bombs.\n\n" +
  806 >> 				"_-_ Adjusted enchant/glyph probabilities slightly. rare ones should be slightly more common.\n\n" +
  807    				"_-_ There is now a guaranteed alchemy room every chapter."));
  808    
```

#### RNG-audit: `ui/changelist/v0_8_X_Changes.java` (5 találat)

```java
--- 203–207. sor ---
  203    		changes.addButton(new ChangeButton(new ItemSprite(ItemSpriteSheet.RING_AMETHYST), Messages.get(RingOfWealth.class, "name"),
  204    				"The _Ring of Wealth_ is doing better after its buff/rework in v0.8.1, but it's still the weakest ring when upgraded. I'm making some more tweaks to improve its upgrade scaling, and put more emphasis on its new rare drops:\n\n" +
  205 >> 				"_-_ Regular drop chance boost down to 20% from 25%\n" +
  206    				"_-_ Now gives a rare drop every 0-25 kills, down from 0-30\n" +
  207    				"_-_ Rare drops are now an equip every 4-8 times, down from 5-10\n" +
--- 246–251. sor ---
  246    				"The _Wand of Regrowth_ is currently doing well when heavily upgraded, and EXTREMELY well when lightly upgraded. To address this, I'm pulling some power out of its basic plant and grass generation, and putting a bit more into the golden lotus:\n\n" +
  247    				"_-_ Grass per zap down to 3.67+lvl/3 from 3.5+lvl/2\n" +
  248 >> 				"_-_ Plant spawn chance down to 100%/67%/33% from 200%/100%/50%\n" +
  249 >> 				"_-_ Seedpod/dewcatcher chance down to 50%/33%/16% from 100%/50%/0%\n" +
  250    				"_-_ Lotus lifespan adjusted to 25+3*lvl, from 4*lvl \n25 -> 40 at +5, 75 -> 70 at +15)\n" +
  251    				"_-_ Lotus plant longevity buff adjusted to 40% + 4%/lvl from 25% + 5%/lvl\n(50% -> 60% at +5, still 100% at +15)"));
--- 314–318. sor ---
  314    				"_-_ Added a new unique plant that is only summoned when spending 3 charges of regrowth.\n\n" +
  315    				"_Starflower_ is no longer a special regrowth plant, so it's getting a few changes:\n" +
  316 >> 				"_-_ Starflower no longer has a 1/5 chance to drop its own seed.\n" +
  317    				"_-_ Starflower is now 2.5x as rare as other seeds, down from 10x."));
  318    
--- 387–391. sor ---
  387    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.RING_AMETHYST), "Ring of Wealth and Lucky Enchant",
  388    				"The _Ring of Wealth_ has been substantially buffed to make it more worth investing upgrades in:\n" +
  389 >> 				"_-_ Regular drop chance boost up to 25% from 20%.\n" +
  390    				"_-_ Special ring of wealth drops now increase in value, not frequency, as the ring levels.\n" +
  391    				"_-_ Removed guaranteed +0 weapons/armor from special ring of wealth drops.\n" +
```

#### RNG-audit: `ui/changelist/v0_9_X_Changes.java` (7 találat)

```java
--- 99–103. sor ---
   99    				"I'm also fixing a couple levelgen oddities while I'm here:\n\n" +
  100    				"_-_ Entrance and Exit rooms now cannot directly connect to each other.\n" +
  101 >> 				"_-_ Reduced chance for 3+ enemies to appear near each other on floor 1.\n" +
  102    				"_-_ Increased the minimum size of pit rooms, to prevent wraith fights in 3x3 spaces." ));
  103    
--- 202–206. sor ---
  202    				"_- Empowering Scrolls_ no longer has a timer.\n" +
  203    				"_- Empowered Strike_ damage bonus up to 25/50/75% from 20/40/60%.\n" +
  204 >> 				"_- Necromancer's Minions_ proc chance up to 13/27/40% from 10/20/30%.\n\n" +
  205    				"_- Light Cloak_ charge speed up to 13/27/40% from 10/20/30%.\n" +
  206    				"_- Enhanced Lethality_ boosted at high levels of preparation.\n\n" +
--- 218–222. sor ---
  218    				"_- Ally Warp_ range down to 2/4/6 from 3/6/9.\n" +
  219    				"_- Soul Siphon_ effectiveness down to 13/27/40% from 15/30/45%.\n\n" +
  220 >> 				"_- Bounty Hunter_ gold increased by 50%, but it now has a 25% chance to activate per level of preparation.\n\n" +
  221    				"_- Rejuvenating Steps_ now starts producing furrowed grass after not gaining exp for a while.\n" +
  222    				"_- Barkskin_ redesigned. Now grants 50/100/150% of your level in barkskin, which fades every turn." ));
--- 346–350. sor ---
  346    				"I've made another round of tweaks to the Hostile Champions challenge to make it more consistent and a bit harder overall:\n\n" +
  347    				"_-_ Champion spawn rate up to 1/8 from 1/10.\n" +
  348 >> 				"_-_ Rather than having a 1/8 chance per enemy, the game now guarantees that every 8th enemy is a champion. This should make champion spawn rates much more consistent.\n" +
  349    				"_-_ Removed champion enemy caps, no longer needed now that spawning is more consistent."));
  350    
--- 494–498. sor ---
  494    				"_- Staff of Transfusion_ on-hit now triggers when enemy is charmed\n" +
  495    				"_- Staff of Transfusion_ on-hit now grants a shield in addition to a free shot on allies\n\n" +
  496 >> 				"_- Staff of Frost_ on-hit now has a chance to trigger at lower amounts of chill, still guaranteed at 10+ turns.\n\n" +
  497    				"_- Staff of Living Earth_ on-hit now grants 33% of damage as armor, up from 25%.\n\n" +
  498    				"_- Staff of Regrowth_ on-hit now triggers if the hero or enemy are standing in grass.\n" +
--- 586–591. sor ---
  586    				"_-_ Items gained from secret mazes are now known to be uncursed.",
  587    
  588 >> 				"I'm making some adjustments to sewers loot to give players a bit more control of what gear they get, and to reduce the chance of spawning high tier gear that the player may never get to use:\n" +
  589 >> 				"_-_ Chance for regular gear drops in the sewers to be T4/T5 reduced by 50%.\n" +
  590    				"_-_ Players can now see what type of weapon/armor the sad ghost has before selecting it.\n\n" +
  591    				"_-_ Statues are now killed if a disarming trap triggers under them.\n" +
```

#### RNG-audit: `ui/changelist/v1_X_Changes.java` (8 találat)

```java
--- 114–121. sor ---
  114    				"_- Empowered Strike_ now gives a little less direct staff damage, but also boosts the staff's on-hit effect. This should make it more interesting while still encouraging staff melee play.\n" +
  115    				"_- Excess Charge_ now triggers when the Mage's staff is zapped at full charge, instead of on-hit, but the barrier effect is a bit stronger. This should encourage a mix of staff melee and zapping, instead of just pure melee at full charge.\n\n" +
  116 >> 				"_- Bounty Hunter_ now increases enemy drop chance, instead of providing gold. This should make it more varied and interesting. The bonus also gets notably higher at high preparation charge, instead of scaling linearly."));
  117    
  118    		changes.addButton(new ChangeButton( new ItemSprite(ItemSpriteSheet.LONGSWORD, new ItemSprite.Glowing(0x0000FF)), "Blocking Enchant Redesign",
  119 >> 				"Blocking has been slightly redesigned to provide a more visible benefit. Instead of always granting a little armor, the enchantment now has a chance to grant a larger shield.\n\n" +
  120    				"I don't expect that this will make the enchantment significantly stronger or weaker, but it should feel more impactful."));
  121    
--- 416–421. sor ---
  416    				"_- Endure_ damage bonus increased to 1/2 of damage taken from 1/3\n\n" +
  417    				"_- Wild Magic_ base wand boost and max boost increased by 1\n" +
  418 >> 				"_- Fire Everything_ now has a 25% chance per point to let a wand be usable 3 times\n" +
  419 >> 				"_- Conserved Magic_ no longer lets a wand be usable 3 times, now grants a chance for wild magic to take 0 turns instead\n\n" +
  420    				"_- Elemental power_ boost per point up to 25%, from 20%\n" +
  421    				"_- Reactive Barrier_ shielding per point up to 2.5, from 2, and max targets now increases by 1 per point.\n\n" +
--- 429–433. sor ---
  429    		changes.addButton( new ChangeButton(new TalentIcon(Talent.WAND_PRESERVATION), Talent.WAND_PRESERVATION.title(),
  430    				"Only one isolated talent change in this update:\n\n" +
  431 >> 				"_- Wand Preservation_ chance to preserve at +1 reverted to 67% from 50%, still grants 1 arcane resin if it fails to preserve"));
  432    
  433    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.CRYSTAL_KEY), "Crystal Path Rooms",
--- 621–625. sor ---
  621    				"I'm handing out a few buffs to help better balance the Mage's T2 talents and the Rogue's class-based T3 talents. I'm also making one bugfix that counts as a buff:\n\n" +
  622    				"_- Energizing Upgrade_ charge boost up to 4/6, from 3/5\n" +
  623 >> 				"_- Wand Preservation_ chance at +1 reduced to 50%, but now grants 1 arcane resin if it fails to preserve\n" +
  624    				"_- Wand Preservation_ max uses up to 5 from 3\n" +
  625    				"_- Empowering Scrolls_ now grants +3 on the next 1/2/3 wand zaps\n\n" +
--- 882–886. sor ---
  882    
  883    		changes.addButton(new ChangeButton(new ItemSprite(ItemSpriteSheet.ANKH), "new ankh mechanics",
  884 >> 				"_Regular Ankhs_ have been totally redesigned, and now give the player a chance to save all of their equipment! Be careful though, you'll have to fight your way back to your lost gear.\n\n" +
  885    				"_Blessed Ankhs_ have received comparatively minor changes. In addition to the resurrection effect, these ankhs now also give the player 3 turns of invulnerability. This should help give players a moment to heal up after being revived."));
  886    
--- 961–965. sor ---
  961    				"_- Shock Force_ now actually adds 20% damage per level as stated. Previously it only added 15%.\n\n" +
  962    				"_- Wild Magic_ now boosts wand levels, instead of overriding them.\n" +
  963 >> 				"_- Conserved Magic_ now has a chance to give each wand a 3rd shot.\n" +
  964    				"_- Conserved Magic_ charge cost reduction down to 33/55/70/80% from 44/69/82/90%.\n\n" +
  965    				"_- Elemental Blast_ base damage increased to 15-25 from 10-20.\n" +
```

#### RNG-audit: `ui/changelist/v2_X_Changes.java` (5 találat)

```java
--- 130–134. sor ---
  130    				"_-_ The potion bandolier can now store the waterskin, and the scroll holder can now store arcane styli\n" +
  131    				"_-_ Converting a potion or scroll into alchemical energy now also identifies it\n" +
  132 >> 				"_-_ Reduced the chance for multiple equipment drops from slimes, skeletons, guards, DM-200s, and golems\n" +
  133    				"_-_ Increased the base drop rate of equipment from DM-200s and golems to compensate\n" +
  134    				"_-_ Stones of Intuition now always get 2 uses each, even if the first guess is incorrect\n" +
--- 306–310. sor ---
  306    		changes.addButton( new ChangeButton(new ItemSprite(ItemSpriteSheet.UNSTABLE_SPELL), "Other Buffs",
  307    				"_- Wand Preservation_ talent now always succeeds, no longer grants arcane resin on failure, and is limited to 1 use at +1, and 1 use per level at +2. \n" +
  308 >> 				"_- Rogue's foresight_ talent trigger chance increased to 75% at +1 and 100% at +2, up from 60% and 90%.\n" +
  309    				"_- Hold Fast_ talent now grants 1-2 armor per level, up from 0-2.\n" +
  310    				"\n" +
--- 628–632. sor ---
  628    				"_-_ Improved the sprites for Armored Brutes and DM-201s\n" +
  629    				"_-_ The troll blacksmith no longer works on cursed items\n" +
  630 >> 				"_-_ Reduced the chance for sleeping enemies to clump together in caves quest levels\n" +
  631    				"_-_ Random scroll and potion drops are now more consistent throughout a run\n" +
  632    				"\n" +
--- 638–642. sor ---
  638    
  639    				"_Items:_\n" +
  640 >> 				"_-_ Added a warning when trying to steal from shops with less than 100% success chance\n" +
  641    				"_-_ Curse infusion now preserves an existing curse on items that don't have the curse infusion bonus yet\n" +
  642    				"_-_ long pressing on the ghost equip window now shows the stats of equipped items\n" +
--- 755–759. sor ---
  755    				"No nerfs this time, and just a couple targeted buffs to hero abilities/talents.\n" +
  756    				"\n" +
  757 >> 				"_- Rogue's Foresight_ talent trigger chance increased to 60% at +1 and 90% at +2, up from 50% at +1 and 75% at +2.\n" +
  758    				"\n" +
  759    				"_- Elemental Strike_ ability base range increased to 4 from 3."));
```

#### RNG-audit: `ui/changelist/v3_X_Changes.java` (9 találat)

```java
--- 201–205. sor ---
  201    
  202    		changes.addButton(new ChangeButton(Icons.get(Icons.PREFS), Messages.get(ChangesScene.class, "misc"),
  203 >> 				"**- Shocking Enchantment** now has a flat 1/3 chance to trigger (instead of (lvl+1)/(lvl+4)), but damage ratio increased to 50% from 40%. Previously shocking effectively scaled based on weapon level twice, which made it disproportionally powerful at high levels and/or with arcana ring.\n\n" +
  204    				"**- Glyph of Swiftness** now requires a distance of 2 tiles from an enemy, up from 1. This effectively reverts its power to what is was prior to v3.3's change to speed boost logic.\n\n" +
  205    				"**-** The game scene now attempts to persist more windows over scene reset. This should sharply reduce cases where things like rotating your device cause scrolls to be lost. Note that items can still be lost if the game is terminated while item selection windows are open.\n\n" +
--- 269–273. sor ---
  269    				"The Chalice of Blood has received significant changes to how its upgrade mechanics work. Previously the player was given no direct info about the damage it would deal when upgraded, which led to most people just looking the numbers up on the internet.\n" +
  270    				"\n" +
  271 >> 				"The player is now told the damage the chalice will deal, but the chalice deals a range of ~83% to ~117% of its current static damage. The player is told the exact % chance this damage has of killing them before damage-reducing effects are considered.\n" +
  272    				"\n" +
  273    				"Additionally, damage from the chalice is now reduced by ALL damage-reducing effects, instead of just ones that apply to physical damage."));
--- 397–401. sor ---
  397    				"**-** Sets can spawn with natural upgrades, enchants, or curses.\n" +
  398    				"**-** Liquid Metal functionality has been significantly changed to work with these new set mechanics.\n" +
  399 >> 				"**-** A few special rooms now have a chance to spawn higher value thrown weapon sets.\n" +
  400    				"\n" +
  401    				"Note that darts are not affected by these changes, they effectively all belong to the same set and still cannot be upgraded."));
--- 413–417. sor ---
  413    				"**Pretty much every effect that changes accuracy or evasion now has an icon that shows up when that effect is the reason an attack hit or missed!**\n" +
  414    				"\n" +
  415 >> 				"This is an extension of the green bow icon that was used to make the Ferret Tuft's evasion boost more visible in v3.1. It should make it much easier to tell how much of a difference various buffs/debuffs are making to hit chance.\n" +
  416    				"\n" +
  417    				"There are 12 different hit icons and 11 miss icons in total."));
--- 462–466. sor ---
  462    				"**-** Rats that are made friendly by the 19th armor ability no longer attack enemies\n" +
  463    				"**-** Wands now only need to be known uncursed to be used in making resin\n" +
  464 >> 				"**-** Made tweaks to tunnel and maze rooms to reduce the chance of them generating certain shapes\n" +
  465    				"**-** Made piranha description text more helpful\n" +
  466    				"**-** Updated code libraries on iOS (Android and Desktop lib updates will come in a patch later)\n" +
--- 559–564. sor ---
  559    				"Some Battlemage staff on-hit effects have been changed to be more interesting and more powerful. Most notably this removes three effects that were previously just copies of enchantments:\n" +
  560    				"\n" +
  561 >> 				"**- Staff of Fireblast** effect reworked, now has a chance to explode away flames, dealing damage to enemies.\n" +
  562 >> 				"**- Staff of Lightning** effect reworked, now has a chance to charge the Mage, granting lightning immunity and extra arcing reach.\n" +
  563    				"**- Staff of Blast Wave** effect reworked, now consumes paralysis to deal big bonus damage.\n" +
  564    				"**- Staff of Warding** mildly changed, now heals level 2 and 3 wards in addition to sentries.\n" +
--- 673–677. sor ---
  673    				"**Gnoll Exiles** are exceptionally strong, but also wary of combat. They won't attack unprovoked, so you can just let them pass, but maybe you'll be interested in the loot they carry...\n" +
  674    				"\n" +
  675 >> 				"**Hermit Crabs** are sturdy but slow crabs that use a broken barrel for extra support. They're a bit tough to fight, but much easier to run away from, and have a good chance to drop some armor for you."));
  676    
  677    		changes = new ChangeInfo(Messages.get(ChangesScene.class, "changes"), false, null);
--- 990–994. sor ---
  990    				"\n" +
  991    				"**- Chaotic Censer** now only spawns gasses when enemies are present, and gives a warning one moment before the gas is spewed.\n" +
  992 >> 				"**- 13 Leaf Clover** slightly redesigned, now has a 15% chance to set damage to max and 10% chance to set damage to min per level. This results in ~10% more average damage at +3.\n" +
  993    				"**- Mimic Tooth** ebony mimics now have normal mimic stats, down from +25%, but still deal full damage on surprise attack.\n" +
  994    				"**- Trap Mechanism** now also makes 10% of a level's traps spawn visible per level.\n" +
```

#### RNG-audit: `utils/DungeonSeed.java` (1 találat)

```java
--- 43–47. sor ---
   43    		String seedText;
   44    		do {
   45 >> 			seed = Random.Long(TOTAL_SEEDS);
   46    			seedText = convertToCode(seed);
   47    		} while (seedText.contains("A") || seedText.contains("E") || seedText.contains("I") || seedText.contains("O") || seedText.contains("U"));
```

#### RNG-audit: `windows/WndChooseAbility.java` (1 találat)

```java
--- 71–75. sor ---
   71    						if (index == 0){
   72    							WndChooseAbility.this.hide();
   73 >> 							ArmorAbility abil = Random.oneOf(hero.heroClass.armorAbilities());
   74    							crown.upgradeArmor(hero, armor, abil);
   75    							GameScene.show(new WndInfoArmorAbility(hero.heroClass, abil));
```

#### RNG-audit: `windows/WndChooseSubclass.java` (1 találat)

```java
--- 69–73. sor ---
   69    						if (index == 0){
   70    							WndChooseSubclass.this.hide();
   71 >> 							HeroSubClass cls = Random.oneOf(hero.heroClass.subClasses());
   72    							tome.choose(cls);
   73    							GameScene.show(new WndInfoSubclass(hero.heroClass, cls));
```

#### RNG-audit: `windows/WndSettings.java` (2 találat)

```java
--- 926–933. sor ---
  926    				protected void onChange() {
  927    					SPDSettings.SFXVol(getSelectedValue());
  928 >> 					if (Random.Int(100) == 0){
  929    						Sample.INSTANCE.play(Assets.Sounds.MIMIC);
  930    					} else {
  931 >> 						Sample.INSTANCE.play(Random.oneOf(Assets.Sounds.GOLD,
  932    								Assets.Sounds.HIT,
  933    								Assets.Sounds.ITEM,
```

#### RNG-audit: `windows/WndTradeItem.java` (3 találat)

```java
--- 161–170. sor ---
  161    		final MasterThievesArmband.Thievery thievery = Dungeon.hero.buff(MasterThievesArmband.Thievery.class);
  162    		if (thievery != null && !thievery.isCursed() && thievery.chargesToUse(item) > 0) {
  163 >> 			final float chance = thievery.stealChance(item);
  164    			final int chargesToUse = thievery.chargesToUse(item);
  165 >> 			RedButton btnSteal = new RedButton(Messages.get(this, "steal", Math.min(100, (int) (chance * 100)), chargesToUse), 6) {
  166    				@Override
  167    				protected void onClick() {
  168 >> 					if (chance >= 1){
  169    						thievery.steal(item);
  170    						Hero hero = Dungeon.hero;
```

#### RNG-audit: `windows/WndUpgrade.java` (3 találat)

```java
--- 248–259. sor ---
  248    		}
  249    
  250 >> 		//weight (i.e. strength requirement)
  251    		if (toUpgrade instanceof Weapon){
  252 >> 			bottom = fillFields(Messages.get(this, "weight"),
  253    					Integer.toString((((Weapon) toUpgrade).STRReq(levelFrom))),
  254    					Integer.toString((((Weapon) toUpgrade).STRReq(levelTo))),
  255    					bottom);
  256    		} else if (toUpgrade instanceof Armor) {
  257 >> 			bottom = fillFields(Messages.get(this, "weight"),
  258    					Integer.toString((((Armor) toUpgrade).STRReq(levelFrom))),
  259    					Integer.toString((((Armor) toUpgrade).STRReq(levelTo))),
```

**Összesítés:** 423 fájl, 1,898 találat.


