### 2.5 Ellenségek (`Mobs` / minibossok / bossok) és spawn feltételeik

#### 2.5.1 A szörny-osztályhierarchia és alapstatisztikák

Minden ellenség a `actors/mobs/Mob.java` (`Mob extends Char`) osztályból származik. A `Char` biztosítja az életerőt (`HP`, `HT`), a támadási és védelmi készséget (`attackSkill`, `defenseSkill`), a sebzésdobást (`damageRoll`), a páncél-redukciót (`drRoll`), a találati dobást (`hit`), valamint a sebzés- és halálkezelést. A `Mob` adja a szörnyek mozgását, érzékelését, állapotait (`state`), az XP-t (`XP`), a védekezést és a `loot()`-ot.

A `Char.hit()` (találati esély) és a `Char.attack()` (sebzéskiosztás) a 2.7 fejezetben teljes szöveggel szerepel. A lényeg:

- Találat: `acuRoll = Random.Float(attackSkill) * módosítók` és `defRoll = Random.Float(defenseSkill) * módosítók`; akkor talál, ha `acuRoll >= defRoll`. Az `INFINITE_ACCURACY` és `INFINITE_EVASION` (1 000 000) a láthatatlan támadást, illetve a Monk `Focus` buffot kezeli; a végtelen kitérés legyőzi a végtelen pontosságot.
- Sebzés: `damageRoll()` (vagy `Preparation` buff) × szorzók + bónuszok, majd `defenseProc` → `drRoll()` levonás → `Vulnerable` ×1.33 → `attackProc`, végül `enemy.damage(effectiveDamage, this)`.

#### 2.5.2 Spawn-forgatókönyv mélységenként (`MobSpawner`)

A `MobSpawner.getMobRotation(depth)` a `standardMobRotation(depth)` által adott listát ritka szörnyekkel (`addRareMobs`) és ritka változatokkal (`swapMobAlts`) egészíti ki, majd megkeveri (`Random.shuffle`). A `MobSpawner` actor a `Dungeon.level.mobCount() < mobLimit()` esetén `Dungeon.level.spawnMob(12)` próbál, és a `respawnCooldown()`-ot tölti; sikertelenség esetén 1 kör múlva próbál újra.

A forrás szerinti forgatókönyv (a `standardMobRotation` minden `case` ága, a ritka szörnyek és a ritka változatok táblája):

{{GEN:spawn_rotation}}

A nehezen hozzáférhető, ritka szörnyek (`addRareMobs`) esélye **2,5%** (`Random.Float() < 0.025f`) a 4., 9., 14. és 19. mélységen (Thief, Bat, Ghoul, Succubus). A ritka változatok (`swapMobAlts`) esélye `1/50 * RatSkull.exoticChanceMultiplier()`.

#### 2.5.3 A szinten lévő szörnyek elhelyezése (`RegularLevel.createMobs`)

- A `mobLimit()`: 1. mélységen 0 (Amulett után 10); egyébként `3 + depth % 5 + Random.Int(3)`, LARGE feeling esetén ×1.33 felfelé kerekítve.
- Az 1. mélységen 8 szörny jelenik meg előre (`mobsToSpawn = 8`).
- A szörnyek csak standard szobákba kerülnek, a `StandardRoom.mobSpawnWeight()` súly szerint; a bejárati 8-as látómezőn és 8-as sétálási távolságon belül nem lehet szörny.
- 1. mélység felett 25% esély (`Random.Int(4) == 0`) van egy második szörnyre ugyanabban a szobában.
- A `createMobs()` legfeljebb 30 próbálkozást tesz szörnyenként; a fű (`HIGH_GRASS`, `FURROWED_GRASS`) a szörny helyén sima fűvé alakul.
- A `randomRespawnCell()` és `randomDestination()` a standard szobákból választ újraéledési helyet (legfeljebb 30 próbálkozás).

A `createMobs()` forrása:

{{METHOD:core/src/main/java/com/shatteredpixel/shatteredpixeldungeon/levels/RegularLevel.java:createMobs}}

#### 2.5.4 A szörnyek megidézésének dinamikája

- Új szörnyek a `MobSpawner` actoron keresztül jelennek meg, amíg a szint szörny-száma a `mobLimit()` alatt van.
- A spawn a szint `respawnCooldown()`-jának megfelelő időközönként történik; a `MobSpawner.resetCooldown()` nullázza a várakozást (pl. új szintre lépéskor).
- A `Mob.spawningWeight()` adja meg, hogy egy szörny hány szörnyegységet ér a spawn-számításnál (alapértelmezés 1), így a csoportos szörnyek (pl. Slime, Swarm) kevesebbet számíthatnak.
- A kivételes szörnyek (`ChampionEnemy` buffok) a nehezített körülmények között kapnak buffokat.

A `Mob.java` kiemelt sorai (HT, XP, sebzés, állapotok, ellenállások, spawn-súly):

{{GEN:mob_facts}}

#### 2.5.5 Teljes szörnykatalógus

Az összes `actors/mobs/` alatti osztály (az NPC-k a `actors/mobs/npcs/` alkönyvtárban vannak):

{{GEN:mob_catalog}}

A főnökök és minibossok a forrásban:

- **Goo** (`Goo.java`) — 5. mélység, `SewerBossLevel`; a `sewerboss/` szobák (DiamondGooRoom, ThickPillarsGooRoom, ThinPillarsGooRoom, WalledGooRoom) adják az arénát.
- **Tengu** (`Tengu.java`) — 10. mélység, `PrisonBossLevel`. Fix dropja a Tengu-maszk (`items/TengusMask.java`).
- **DM-300** (`DM300.java`) — 15. mélység, `CavesBossLevel`.
- **Dwarf King** (`DwarfKing.java`) — 20. mélység, `CityBossLevel`.
- **Yog-Dzewa** (`YogDzewa.java`) és a `YogFist.java` — 25. mélység, `HallsBossLevel`.
- **Minibossok / különleges szörnyek:** `ArmoredStatue`, `Statue`, `CrystalGuardian`, `Mimic` és változatai (`CrystalMimic`, `GoldenMimic`, `EbonyMimic`), `FetidRat`, `GreatCrab`, `SpectralNecromancer`, `GnollGeomancer`, `GnollGuard`, `GnollSapper`, `GnollTrickster`, `FungalCore`, `FungalSentry`, `FungalSpinner`, `RotHeart`, `RotLasher`, `Pylon`, `DemonSpawner`, `VaultMob`, `VaultRat`, `VaultSentry`, `VaultLaser`, `TormentedSpirit`, `RipperDemon`, `Succubus`, `PhantomPiranha`, `Piranha`.
- **NPC-k:** `Blacksmith`, `Ghost`, `Imp`, `RatKing`, `Sheep`, `Shopkeeper`, `Wandmaker`, `ImpShopkeeper`, `MirrorImage`, `PrismaticImage`.

#### 2.5.6 XP és szintlépés (SPD-referencia)

- A szörnyek `XP` mezője (és a `Mob.exp` számítás) adja a hős tapasztalatát; a `Mob.java` 860. sora körül `exp = Math.round(10 * spawningWeight())` szerepel.
- A hős szintlépési küszöbei (`Hero.MAX_LEVEL`, `Talent` pontok) a `actors/hero/Hero.java`-ben vannak. A Shattered Baldurs' Dungeon saját XP-táblázata (1 -> 30. szint, Yog-Dzewa 0 XP) a 2.8 fejezetben szerepel.

A `Hero.java` kiemelt sorai:

{{GEN:hero_facts}}
