# Shattered Pixel Dungeon 3.3.8 — blokkok, díszítő elemek, mini-boss és főboss termek

**Készült:** 2026-12-17  
**Forrás:** `C:\Users\reuco\Downloads\shattered-pixel-dungeon-3.3.8 másolata` (SPD 3.3.8 Java-forrás, csak olvasva)  
**Célprojekt:** Shattered Baldurs' Dungeon (`feature/spd-decor-props-and-rooms-analysis` branch)  
**Jelleg:** kiegészítő elemzés az előző riportokhoz (`docs/SPD_3.3.8_TELJES_FORRASKOD_JELENTES.md`, `docs/SBD_VS_SPD_3.3.8_KULONBSEGEK_RNG_RIPORT.md`) — a blokkok, díszítőelemek és boss-termek fix megkötéseire fókuszál, majd a saját játékból hiányzó díszítőelemeket és a hozzájuk generált voxel 3D modelleket sorolja fel.

> Minden állítás a fenti SPD 3.3.8 forrásfájlokból származik (fájlnév és metódus a szövegben). A saját játékra vonatkozó megállapítások a `game/` könyvtár grepjein alapulnak. Semmilyen SPD-fájl nem módosult, és nem történt `git commit`.

---

## 1. Blokkok (`Terrain`) és fix megkötéseik

### 1.1 A `Terrain` konstansok és flagjeik (`levels/Terrain.java`)

A `Terrain.flags[256]` tömb bitjei: `PASSABLE=0x01`, `LOS_BLOCKING=0x02`, `FLAMABLE=0x04`, `SECRET=0x08`, `SOLID=0x10`, `AVOID=0x20`, `LIQUID=0x40`, `PIT=0x80`.

| ID | Konstans | Flag kombináció | Átjárható / látás / egyéb viselkedés |
| ---: | --- | --- | --- |
| 0 | `CHASM` | `AVOID \| PIT` | Nem átjárható, nem blokkolja a látást, szakadék (lehet felette lőni/látni, `PIT` flag). |
| 1 | `EMPTY` | `PASSABLE` | Üres padló. |
| 2 | `GRASS` | `PASSABLE \| FLAMABLE` | Alacsony fű, éghető. |
| 3 | `EMPTY_WELL` | `PASSABLE` | Kiürült kút talpa (PitRoom). |
| 4 | `WALL` | `LOS_BLOCKING \| SOLID` | Fal: szilárd, blokkolja a látást. |
| 5 | `DOOR` | `PASSABLE \| LOS_BLOCKING \| FLAMABLE \| SOLID` | Csukott ajtó: szilárd és blokkolja a látást, de átjárható (kinyílik), éghető. |
| 6 | `OPEN_DOOR` | `PASSABLE \| FLAMABLE` | Nyitott ajtó. |
| 7 | `ENTRANCE` | `PASSABLE` | Bejárat (felső lépcső). |
| 37 | `ENTRANCE_SP` | `flags[ENTRANCE]` | Bejárat speciális padlón. |
| 8 | `EXIT` | `PASSABLE` | Lejárat (alsó lépcső). |
| 9 | `EMBERS` | `PASSABLE` | Parázs (rítushely, égett szoba). |
| 10 | `LOCKED_DOOR` | `LOS_BLOCKING \| SOLID` | Zárt ajtó: se nem átjárható, se nem átlátható. |
| 38 | `HERO_LKD_DR` | `flags[LOCKED_DOOR]` | A hős által (csontkulccsal) kinyitott, de még zártként jelölt ajtó. |
| 31 | `CRYSTAL_DOOR` | `SOLID` | Kristályajtó: szilárd, de NEM blokkolja a látást. |
| 11 | `PEDESTAL` | `PASSABLE` | Talapzat: átjárható, tárgy/loot kerül rá. |
| 12 | `WALL_DECO` | `flags[WALL]` | Faldekoráció (pontosan úgy viselkedik, mint a `WALL`). |
| 13 | `BARRICADE` | `FLAMABLE \| SOLID \| LOS_BLOCKING` | Barikád. |
| 14 | `EMPTY_SP` | `flags[EMPTY]` | Speciális padló, átjárható. |
| 15 | `HIGH_GRASS` | `PASSABLE \| LOS_BLOCKING \| FLAMABLE` | Magas fű: átjárható, de blokkolja a látást és éghető. |
| 30 | `FURROWED_GRASS` | `flags[HIGH_GRASS]` | Letaposott magas fű (ugyanazok a flagök). |
| 16 | `SECRET_DOOR` | `flags[WALL] \| SECRET` | Titkos ajtó: falnak látszik, amíg fel nem fedezik. |
| 17 | `SECRET_TRAP` | `flags[EMPTY] \| SECRET` | Rejtett csapda: padlónak látszik. |
| 18 | `TRAP` | `AVOID` | Látható csapda: az AI kerüli. |
| 19 | `INACTIVE_TRAP` | `flags[EMPTY]` | Még nem aktív csapda (padlóként viselkedik). |
| 20 | `EMPTY_DECO` | `flags[EMPTY]` | Talajdíszítés (törmelék, gomba, csont stb.). |
| 21 | `LOCKED_EXIT` | `SOLID` | Zárt lejárat. |
| 22 | `UNLOCKED_EXIT` | `PASSABLE` | Kinyitott lejárat. |
| 24 | `WELL` | `AVOID` | Kút: az AI kerüli, a hős használhatja. |
| 27 | `BOOKSHELF` | `flags[BARRICADE]` | Könyvespolc: szilárd, blokkolja a látást, éghető. |
| 28 | `ALCHEMY` | `SOLID` | Alkimiai pot: szilárd. |
| 32 | `CUSTOM_DECO_EMPTY` | `flags[EMPTY]` | Üres padló, amelyet egyedi vizuál nem írhat felül. |
| 23 | `CUSTOM_DECO` | `SOLID` | Láthatatlan dekoráció egyedi megjelenítéssel (régi tábla-ID újrahasznosítása). |
| 25 | `STATUE` | `SOLID` | Szobor: szilárd. |
| 26 | `STATUE_SP` | `flags[STATUE]` | Szobor speciális padlón. |
| 33 | `REGION_DECO` | `flags[STATUE]` | Régióra jellemző díszítő elem: szilárd (mint a szobor). |
| 34 | `REGION_DECO_ALT` | `flags[STATUE_SP]` | Régiódekoráció alternatív változata (pl. égő talapzat, szobor-törmelék). |
| 35 | `MINE_CRYSTAL` | `SOLID` | Bányakristály (MiningLevel). |
| 36 | `MINE_BOULDER` | `SOLID` | Bányakőzet (MiningLevel). |
| 29 | `WATER` | `PASSABLE \| LIQUID` | Víz: átjárható folyadék. |

### 1.2 Fix szabályok a kódban

- **Felfedezés (`Terrain.discover`)**: `SECRET_DOOR → DOOR`, `SECRET_TRAP → TRAP`, minden más változatlan. Ezért a titkos ajtó a felfedezés pillanatában válik nyitható ajtóvá, a rejtett csapda pedig látható csapdává.
- **Saját `flags` minden típushoz**: a `static` blokk mind a 39 használt ID-t kitölti; ismeretlen ID flagje 0 (nem átjárható, nem szilárd, nem blokkolja a látást).
- **Saját megjelenítés felülírás-védelme**: a `CUSTOM_DECO_EMPTY` kizárólag üres padló, amelyre egyedi vizuál nem kerülhet; a `CUSTOM_DECO` szilárd és láthatatlan, kizárólag `CustomTilemap`-mel látható.
- **Függőleges stitchelés (`DungeonTileSheet`)**: a `tiles_*.png` lapok külön „flat” és „raised” díszítőmezőt tartalmaznak (`FLAT_OTHER`, `RAISED_OTHER`), a `REGION_DECO_ALT` a legtöbb régióban `FLOOR_SP`-nek felel meg, a Demon Halls-ban stitchelhető.
- **Víz és fű**: a `RegularPainter`/régió-painterek a `setWater(fill, max)` és `setGrass(fill, max)` paraméterekkel töltik fel a `WATER`, illetve `GRASS`/`HIGH_GRASS` csempéket; a fű a `HIGH_GRASS` flagjei miatt blokkolja a látást.
- **Csapda-spawn tiltás a lépcsőkre és a folyosókra**: a painterek a `traps` listát a lépcső/bejárat/kijárat celláin kihagyják, és a `setTraps(n, classes, chances)` csak passzolható, nem foglalt cellákat választ.
- **Ajtók**: `DOOR` csak falak között állhat (a `RegularPainter`/room `paint()` a `door.set(Door.Type.*)` hívással jelöl ki típust: `REGULAR`, `UNLOCKED`, `LOCKED`, `CRYSTAL`, `HIDDEN`, `BARRICADE`); a `Room.Door` pozíciója mindig a szoba szélén van.
- **Szobán belüli falak**: a `STATUE`, `REGION_DECO`, `REGION_DECO_ALT`, `PILLAR` mind `SOLID`, a `WALL_DECO`/`WALL` `LOS_BLOCKING`, a `CRYSTAL_DOOR` és `STATUE` NEM blokkolja a látást.
- **Szint-széleken**: `EMPTY_DECO` és `WALL_DECO` csak a `WALL` típusú cellákból lesznek; soha nem kerülnek átjárható padló helyére.

---

## 2. Díszítő elemek

### 2.1 Terrain szintű díszítőelemek

| Elem | Terrain / vizuál | Hol jelenik meg | Fix megkötés |
| --- | --- | --- | --- |
| Fali dísz / fáklya | `WALL_DECO` | minden régió painterje; boss-termek falai | Csak `WALL`-ból lesz; ugyanúgy szilárd és látást blokkol, mint a fal. |
| Talajdísz | `EMPTY_DECO` | régió-painterek; `DemonSpawnerRoom` | Csak `EMPTY` padlóból lesz; átjárható marad. |
| Szobor | `STATUE`, `STATUE_SP` | `StatuesRoom`, `StatueLineRoom`, `CryptRoom`, `ArmoryRoom`, `RitualRoom`, `SkullsRoom`, `SacrificeRoom`, `SentryRoom`, boss-termek | `SOLID` (nem lehet rálépni); a `STATUE_SP` speciális padlón áll. |
| Régiódekor | `REGION_DECO` | `RegionDecoPatchRoom`, `RegionDecoLineRoom`, `RuinsRoom`, `RitualRoom`, `LibraryHallRoom`, `CellBlockRoom`, `HallsPainter` | `SOLID`; a `REGION_DECO_ALT` a Demon Halls-ban stitchelhető. |
| Régiódekor-alt | `REGION_DECO_ALT` | `StatuesRoom` (égő talapzat), `RegionDecoBridgeRoom`, `CirclePitRoom`, `RingRoom`, `HallwayRoom`, `PrisonBossLevel` (ketrecek), `HallsPainter` | `SOLID`; a HallsPainter a `REGION_DECO` felét átírja `REGION_DECO_ALT`-ra. |
| Könyvespolc | `BOOKSHELF` | `StudyRoom`, `LibraryHallRoom`, `LibraryRingRoom`, `SegmentedLibraryRoom`, `LibraryRoom`, `CityBossLevel` bejárata | `flags[BARRICADE]`: szilárd, látást blokkoló, éghető. |
| Alkimiai pot | `ALCHEMY` | `LaboratoryRoom` (speciális szoba) | `SOLID`. |
| Kút | `WELL` / `EMPTY_WELL` | `MagicWellRoom`, `PitRoom` (`EMPTY_WELL`), `WeakFloorRoom` (`HiddenWell` custom tilemap) | `AVOID`: az AI kerüli. |
| Talapzat | `PEDESTAL` | `StudyRoom`, `SuspiciousChestRoom`, `CrystalVaultRoom`, `CrystalPathRoom`, `PoolRoom`, `SacrificeRoom`, `SentryRoom`, `RitualRoom`, `ImpShopRoom`, `CityBossLevel` (4 db) | `PASSABLE`; a ráhelyezett tárgy/loot a játékmenet része. |
| Parázs | `EMBERS` | `RitualRoom` (3×3), `BurnedRoom`, `SacrificeRoom`, `MinefieldRoom`, `CityBossLevel` | `PASSABLE`. |
| Magas fű / letaposott fű | `HIGH_GRASS`, `FURROWED_GRASS` | `PlantsRoom`, `StripedRoom`, `GardenRoom`, `ShopRoom`, `SewerLevel`, `CavesLevel`, `HallsLevel` | `PASSABLE \| LOS_BLOCKING \| FLAMABLE`. |
| Szakadék | `CHASM` | `ChasmRoom`, `FissureRoom`, `CavesFissureRoom`, `PlatformRoom`, `ChasmBridgeRoom`, `CirclePitRoom`, `CircleBasinRoom`, `RunestoneRoom`, `SacrificeRoom`, boss-termek | `AVOID \| PIT`. |
| Víz | `WATER` | `AquariumRoom`, `PoolRoom`, `SewerPipeRoom`, `WaterBridgeRoom`, `CircleBasinRoom`, `MagicalFireRoom`, boss-termek | `PASSABLE \| LIQUID`; a vízi lények (piranhák) csak erre léphetnek. |
| Barikád | `BARRICADE` | `SewerBossLevel`/`PrisonBossLevel`/`CavesBossLevel`/`CityBossLevel`/`HallsBossLevel` lezárásai | `FLAMABLE \| SOLID \| LOS_BLOCKING`. |
| Kristályajtó | `CRYSTAL_DOOR` | `CrystalChoiceRoom` (8 db), `CrystalPathRoom` (24 db) | `SOLID`, de nem blokkolja a látást. |
| Bánya-kristály / kőzet | `MINE_CRYSTAL`, `MINE_BOULDER` | `MiningLevel`, `MineGiantRoom`/`Mine*Room` | `SOLID`. |
| Egyedi dekoráció | `CUSTOM_DECO`, `CUSTOM_DECO_EMPTY` | lásd a 2.3 `CustomTilemap` táblát | `SOLID`, illetve átjárható üres padló. |

### 2.2 Régió-painterek díszítési szabályai (`levels/painters/*.java`)

| Painter | Szabály (pontos esélyek) |
| --- | --- |
| `SewerPainter` | Felső fal `WALL` + alatta `WATER` → `WALL_DECO` 1/4; belső `WALL`, fölötte `WALL`, alatta `WATER` → `WALL_DECO` 1/2; `EMPTY`, amelynek `count` szomszédja fal → `EMPTY_DECO`, ha `Random.Int(16) < count*count` (max. 16/16 = 1). |
| `PrisonPainter` | `EMPTY` → `EMPTY_DECO`, ha `Random.Float() < c`; `c = 0.05` + 0.2 minden olyan sarokért, ahol két arra merőleges fal találkozik (max. 0.85). `CHASM` két egymás fölötti `CHASM` mellett → `REGION_DECO_ALT` 1/15 (FissureRoom 1/3, ChasmBridgeRoom 1/5). Fal: felső fal `EMPTY`/`EMPTY_SP` fölött → `WALL_DECO` 1/6; belső fal fal alatt és `EMPTY` fölött → 1/3. |
| `CavesPainter` | Nem összekötött szomszédos szobák határán: 1/3 eséllyel `REGION_DECO`, különben `CHASM`. Standard szoba (>4×4): `Random.Int(square) > 8` esetén sarok → `WALL` (ha nem szilárd és nem ajtó), illetve `REGION_DECO`. Fal `floorTile` fölött → `WALL_DECO` 1/4. |
| `CityPainter` | `EMPTY` → `EMPTY_DECO` 1/10; `WALL`, amely alatt nem stitch-elhető fal van → `WALL_DECO` 1/(21 − depth) (a mélységgel nő az esély). |
| `HallsPainter` | `EMPTY` → `EMPTY_DECO`, ha `Random.Int(80) <` passzolható 8-szomszédok száma; `WALL` (nem `WALL_DECO` szomszédságában) → `WALL_DECO` 1/20; `REGION_DECO` → `REGION_DECO_ALT` 1/2; nem összekötött szobák határán 1/3 `REGION_DECO`, különben `CHASM`. |
| `RegularPainter` | `setWater(fill, max)`, `setGrass(fill, max)`, `setTraps(n, classes, chances)` paraméterek; a szoba `paint()`-jei előbb lefutnak, a painter utólag díszít. |
| `MiningLevelPainter` | A bánya-szintek (`MiningLevel`) saját painterje: a `MINE_CRYSTAL`/`MINE_BOULDER` és a termes fű/oszlopok elhelyezése. |

### 2.3 Szobák és `CustomTilemap`-ek (kivonat a teljes felsorolásból)

- **Standard szobák díszítéssel**: `RitualRoom` (8 `STATUE`, `REGION_DECO` patch, 3×3 `EMBERS`, középen `PEDESTAL`), `SkullsRoom` (ellipszis `STATUE` gyűrű és `WALL` gyűrű), `StatuesRoom` (`STATUE_SP` a blokkok sarkain, `REGION_DECO_ALT` égő talapzat a blokk közepén, ha ≥5×5), `StatueLineRoom` (szobrok egy fal mentén), `StudyRoom` (`BOOKSHELF` gyűrű + `PEDESTAL`), `LibraryHallRoom` (8 `BOOKSHELF` + 5 `REGION_DECO`), `LibraryRingRoom` (2 `BOOKSHELF`), `SegmentedLibraryRoom` (7 `BOOKSHELF`), `RegionDecoPatchRoom`, `RegionDecoLineRoom`, `RegionDecoBridgeRoom`, `RuinsRoom` (`WALL`/`REGION_DECO` törmelékpatch), `SewerPipeRoom` (`WATER` csatorna-hálózat), `CircleBasinRoom` (`WALL_DECO`, `CHASM`, `WATER`), `CirclePitRoom`, `HallwayRoom` (`STATUE_SP`, `REGION_DECO_ALT`), `RingRoom`, `CellBlockRoom` (12 `DOOR`, `REGION_DECO`), `PlantsRoom` (5 `HIGH_GRASS`, 3 `GRASS`), `StripedRoom`, `MinefieldRoom`, `BurnedRoom`, `AquariumRoom`, `ChasmRoom`, `FissureRoom`, `CavesFissureRoom` (17 `CHASM`), `PlatformRoom`, `ChasmBridgeRoom`.
- **Speciális szobák**: `LaboratoryRoom` (`ALCHEMY`), `LibraryRoom` (`BOOKSHELF`), `MagicWellRoom` (`WELL`), `PitRoom` (`EMPTY_WELL`), `PoolRoom` (`WATER`, `PEDESTAL`), `SacrificeRoom` (4 `STATUE`, `CHASM`, `EMBERS`, `PEDESTAL`), `SentryRoom` (4 `STATUE_SP`, 4 `STATUE`, 2 `PEDESTAL`), `CryptRoom` (8 `STATUE`), `ArmoryRoom` (`STATUE`), `StatueRoom`, `CrystalChoiceRoom` (8 `CRYSTAL_DOOR`), `CrystalPathRoom` (24 `CRYSTAL_DOOR`, 2 `PEDESTAL`), `CrystalVaultRoom` (2 `PEDESTAL`), `DemonSpawnerRoom` (`EMPTY_DECO`), `GardenRoom`, `ToxicGasRoom`, `TrapsRoom`, `TreasuryRoom`, `StorageRoom`, `WeakFloorRoom` (`HiddenWell`), `ShopRoom`, `MagicalFireRoom`, `RunestoneRoom`, `MagicalFireRoom`.
- **Titkos szobák (12+1)**: `RatKingRoom`, `SecretArtilleryRoom`, `SecretChestChasmRoom`, `SecretGardenRoom`, `SecretHoardRoom`, `SecretHoneypotRoom`, `SecretLaboratoryRoom`, `SecretLarderRoom`, `SecretLibraryRoom`, `SecretMazeRoom`, `SecretRunestoneRoom`, `SecretSummoningRoom`, `SecretWellRoom` (a `SecretRoom` az ősosztály).
- **Küldetés-szobák**: `AmbitiousImpRoom` (`EntranceBarrier`), `BlacksmithRoom`, `MassGraveRoom` (`Bones`), `MineEntrance` (`QuestExit`), `MineGiantRoom`, `MineLargeRoom`, `MineSecretRoom`, `MineSmallRoom`, `RitualSiteRoom` (`RitualMarker`), `RotGardenRoom`, `vault`.
- **Összekötő szobák**: `BridgeRoom`, `ConnectionRoom`, `MazeConnectionRoom`, `PerimeterRoom`, `RingBridgeRoom`, `RingTunnelRoom`, `TunnelRoom`, `WalkwayRoom`.
- **`CustomTilemap` leszármazottak (23 db)**: `CityEntrance`, `EntranceOverhang`, `ArenaVisuals` (`CavesBossLevel`), `CustomGroundVisuals`, `CustomWallVisuals` (`CityBossLevel`), `CenterPieceVisuals`, `CenterPieceWalls` (`HallsBossLevel`, `LastLevel`), `CustomFloor` (`LastLevel`, `DemonSpawnerRoom`), `BorderTopDarken`, `BorderWallsDarken` (`MiningLevel`), `FadingTraps`, `ExitVisual`, `ExitVisualWalls` (`PrisonBossLevel`), `QuestEntrance` (`AmbitiousImpRoom`, `BlacksmithRoom`), `EntranceBarrier`, `Bones` (`MassGraveRoom`), `QuestExit` (`MineEntrance`), `RitualMarker` (`RitualSiteRoom`), `GooNest` (`GooBossRoom`), `SewerExit`, `SewerExitOverhang` (`SewerBossExitRoom`), `HiddenWell` (`WeakFloorRoom`).

---

## 3. Mini-boss és főboss termek felépítése és fix megkötései

Az SPD 3.3.8-ban öt régió-főnök (boss) van; a „mini-boss” megnevezés alatt itt a régió záró szobáit és a hozzájuk tartozó kötelező építési szabályokat értjük.

### 3.1 5. szint — `SewerBossLevel` (Goo), `SewerLevel` leszármazott

- **Szobák (`initRooms`)**: `SewerBossEntranceRoom`, `SewerBossExitRoom`, 3 darab `StandardRoom` (kényszerűen `NORMAL` méret: `setSizeCat(0, 0)`), `GooBossRoom.randomGooRoom()` (landmark szoba), valamint `RatKingRoom`.
- **Elrendezés**: `FigureEightBuilder`, `setLoopShape(2, Random.Float(0.3f, 0.8f), 0f)`, `setPathLength(1f, {1})`, `setTunnelLength({1, 2}, {1})`.
- **Painter**: `SewerPainter().setWater(0.50f, 5).setGrass(0.20f, 4)`; `nTraps() = 0` — a boss-szinten nincs csapda.
- **Loot**: `createItems()` csak a `Bones.get()` maradványokat helyezi el a bejárat szobájában (`Heap.Type.REMAINS`, `setHauntedIfCursed`).
- **Lezárás**: `seal()` → a bejárat `WATER` lesz (a hős a vízben marad, `GameScene.ripple`), és `qualifiedForBossChallengeBadge = true`; `unseal()` → a bejárat vissza `ENTRANCE`. Zeneként `SEWERS_BOSS` szól, amíg a szint zárt; ha a Goo meghal, a rendes csatorna-zenék jönnek.
- **Fáklyák**: a kijárat két oldalán külön `PrisonLevel.Torch` vizuál, kivéve ha ott `WALL_DECO` van.
- **Goo-szoba (`GooBossRoom`)**: absztrakt `StandardRoom` leszármazott; a közepén egy `GooNest` `CustomTilemap` (textúra: `Assets.Environment.SEWER_BOSS`), mérete `4 + width()%2` × `4 + height()%2` (4×4 vagy 5×5), 9 csempe-típusból (4 sarok, 4 oldal, belső). Változatai: `DiamondGooRoom`, `ThickPillarsGooRoom`, `ThinPillarsGooRoom`, `WalledGooRoom` (`canMerge` szabályozza az összeolvasztást).

### 3.2 10. szint — `PrisonBossLevel` (Tengu)

- **Fix koordináták**: `ENTRANCE_POS = 10 + 4*32`; `entranceRoom = Rect(8,2,13,8)`; `startHallway = Rect(9,7,12,24)`; `startCells` = `Rect(5,9,10,16)`, `Rect(11,9,16,16)` és további cellák; `tenguCell = Rect(6,23,15,32)`; `tenguCellCenter = (10,27)`; `tenguCellDoor = (10,23)`; öt fix fáklya (`startTorches`).
- **Három térkép-állapot**: `setMapStart()`, `setMapPause()` (`pauseSafeArea = Rect(9,2,12,12)`, ide kerülnek át a tárgyak/csapatok a fázisváltáskor), `setMapArena()` (`arena = Rect(3,1,18,16)`), `setMapEnd()` (`endStart`, `levelExit = endStart + (11, 6)`, fix `endMap` tömb).
- **Ketrecek**: `addCagesToCells()` legfeljebb 5 véletlen börtön-cellát jelöl ki (`randomPrisonCellPos()` a `startCells` valamelyikéből), amely szomszédos `WALL`-lal; ezek `REGION_DECO`-vá válnak. A generátor `Dungeon.seedCurDepth()`-ből dolgozik, tehát a ketrecek pozíciója a mélység-seedtől determinisztikus.
- **Tengu-cella csapdái**: `placeTrapsInTenguCell(fill)` 7×7-es `Patch.generate(7, 7, fill, 0, false)`-t készít; a ciklus addig generál újra, míg a hős és Tengu közötti `PathFinder`-távolság a `[ceil(7*fill), ceil(4 + 4*fill)]` intervallumba nem esik; az effektív `fill` 40%–90%, `STRONGER_BOSSES` kihívásnál `fill = 0.675 + fill/4` (78%–90%). Kihagyja a `StormCloud` és `Regrowth` (≤9 pro) blobokat, a meglévő növényeket és a karakterek celláit.
- **Loot**: `Bones` maradványok + egy `IronKey(10)` véletlen börtön-cellán.
- **Lezárás**: `progress()` fázisai kezelik a ketrecek kiürítését, a `clearEntities(tenguCell)`-t és a szoba bezárását; `getItemsToPreserveFromSealedResurrect()` a `StoredItems`-et megőrzi, de eltávolítja a `Tengu.BombAbility.BombItem` és `Tengu.ShockerAbility.ShockerItem` tárgyakat.
- **Vizuálok**: `FadingTraps`, `ExitVisual`, `ExitVisualWalls` `CustomTilemap`-ek.

### 3.3 15. szint — `CavesBossLevel` (DM-300)

- **Méret**: `WIDTH = 33`, `HEIGHT = 42`; `diggableArea = Rect(2,11,31,40)`; `mainArena = Rect(5,14,28,37)`; `gate = Rect(14,13,19,14)`; `pylonPositions = {4 + 13*WIDTH, 28 + 13*WIDTH, 4 + 37*WIDTH, 28 + 37*WIDTH}` (4 oszlop).
- **Felépítés (`build`)**: `gate` → `CUSTOM_DECO`; `mainArena` → `fillEllipse(EMPTY)`; `Patch.generate(width, height-14, 0.15f, 2, true)` → a `patch` mezők `WATER`-ré válnak; a maradék `EMPTY` `1/8` eséllyel `INACTIVE_TRAP` (vs. `STRONGER_BOSSES`: `1/4`); `new CavesPainter().paint(this, null)`.
- **Kijárat felőli rész**: 4 sor `CHASM` a tetején, majd 1 soros sávok (21, 13, 9, 7 széles) lépcsősen; a 9. és 23. oszlop 6 hosszan `REGION_DECO_ALT`; 5×10-es `EMPTY` folyosó; 3×3 `EMPTY_SP`; `STATUE` sorok az 5., 7., 9. sorban; 1×6 `EMPTY_SP`; a kijárat `EXIT` 3×3 a `(15, 0)` sarokban, `exitCell = 16 + 2*width()`.
- **Lezárás**: `occupyCell` — ha a hős 3 csempén belül kerül bármelyik pylonhoz, és a `gate` még szilárd, `seal()`; ekkor a bejárat `WALL` lesz. `invalidHeroPos` tiltja a gate fölötti és az aréna fölötti cellákat, amíg a gate zárva van.
- **Vizuálok**: `CityEntrance`, `EntranceOverhang`, `ArenaVisuals` `CustomTilemap`-ek.

### 3.4 20. szint — `CityBossLevel` (Törp Király / Dwarf King)

- **Méret**: `WIDTH = 15`, `HEIGHT = 48`; négy fix talapzat (`pedestals[0..3]` = a terem közepének `(±3, ±3)` pontjai).
- **Bejárat**: 1 csempe `WALL`, beljebb `BOOKSHELF` gyűrű, `EMPTY` belső tér, két 1×5 `BOOKSHELF` oszlop, két `REGION_DECO`, három `STATUE` sor, 1×6 `EMPTY_SP`, `DOOR` a tetején, `ENTRANCE` a `c.y+2`-ben.
- **Trónterem (`arena`)**: `fillDiamond(EMPTY)`, 5. gyűrű `EMPTY_SP`, 6. gyűrű `CUSTOM_DECO`; négy `STATUE` a `c.x±3` és `c.x±4` helyeken; a 4 `PEDESTAL` a sarokpontokon; `LOCKED_DOOR` az aréna tetején.
- **Kijárat és bolt**: a kijárat-környéki terület `CHASM`, benne 7×18 `EMPTY` folyosó, 7×4 `EXIT`, `exitCell = end.left+7 + (end.top+8)*width()`; `ImpShopRoom` a `(end.left+3, end.top+12)` – `(end.left+11, end.top+20)` téglalapban, közepén `PEDESTAL`-lal, két `STATUE`-val a tetején; `spawnShop()` feltételes (ha az Imp küldetés kész és a bolt még nem jelent meg).
- **Hívó talapzatok**: `getSummoningPos()` véletlenszerűen választ olyan talapzatot, amelyhez még nincs úton lévő `DwarfKing.Summoning`; ha mind foglalt, `-1`-et ad.
- **Lezárás**: `seal()`/`unseal()` a `topDoor` `LOCKED_DOOR` állapotával; a `DwarfKing` a `bossPos`-on jön létre; a kijárat fölötti mozgást `occupyCell` korlátozza.
- **Vizuálok**: `CustomGroundVisuals`, `CustomWallVisuals` `CustomTilemap`-ek (a trónterem padló-, szőnyeg-, szobor- és koponyahalma-rétegei).

### 3.5 25. szint — `HallsBossLevel` (Yog-Dzewa)

- **Méret**: `WIDTH = 32`, `HEIGHT = 32`; középső terem: `ROOM_LEFT = 12`, `ROOM_RIGHT = 20`, `ROOM_TOP = 8`, `ROOM_BOTTOM = 16` (9×9).
- **Felépítés**: függőleges `EMPTY` sávok 5 oszloponként; `Patch` alapú kitöltés: `distance(i, bossPos) + Random.Int(5) >= 10` esetén `REGION_DECO`, különben `STATUE`; `entrance = ENTRANCE`; a középső terem körül 11×11 `EMPTY`, majd `WATER` a patch mezőkön; `EMPTY` → `EMPTY_DECO` 1/4; 9×9 `EMPTY_SP`; a felső 2 sor és két alsó 2×2 sarok `WALL_DECO`; a belső 3×4 `EMPTY`; `REGION_DECO` → `REGION_DECO_ALT` 1/2.
- **Lezárás**: `seal()` a bejáratot `EMPTY_SP`-re váltja és Yog-Dzewát a `bossPos`-ra állítja; a szint zárt állapotában `YogDzewa.updateVisibility` frissíti a láthatóságot; `unseal()` visszaállítja az `ENTRANCE`-t és az `EXIT`-et.
- **Vizuálok**: `CenterPieceVisuals`, `CenterPieceWalls` `CustomTilemap`-ek; a kijárat csak akkor nyílik, ha a Yog-Dzewa meghal (`map[exit()] != EXIT || Statistics.amuletObtained`).

### 3.6 Kapcsolódó különszintek

| Szint | Osztály | Fix szabály |
| --- | --- | --- |
| 26. / Amulet | `LastLevel` | `CustomFloor`, `CenterPieceVisuals`, `CenterPieceWalls`; `CHASM`/`WATER`/`REGION_DECO`/`STATUE` rétegek; az amulett megszerzése után a `LastShopLevel` nyílik. |
| Utolsó bolt | `LastShopLevel` | `REGION_DECO`, `SECRET_DOOR`, `DOOR`, `WATER`, `STATUE`, `EMPTY_DECO`, `WALL_DECO`; `ImpShopRoom`-szerű elrendezés. |
| Bánya | `MiningLevel` | `MINE_CRYSTAL`, `MINE_BOULDER`, `HIGH_GRASS`, `FURROWED_GRASS`, `GRASS`, `BARRICADE`; `BorderTopDarken`, `BorderWallsDarken` vizuálok. |
| Kincstár | `VaultLevel` | `INACTIVE_TRAP`, `GRASS`, `HIGH_GRASS`, `FURROWED_GRASS`; nincs sima mob-spawn. |
| Zsákutca | `DeadEndLevel` | `EMPTY`, `WATER`, `ENTRANCE`; visszavezető zsákutca. |

### 3.7 Közös, mindig érvényes boss-termi megkötések

1. **Bejárat/kijárat**: minden boss-szinten külön `LevelTransition` (`REGULAR_ENTRANCE` / `REGULAR_EXIT`), a `seal()`/`unseal()` ezeket írja át.
2. **Nincs respawner**: a boss-szintek `addRespawner()`-e `null`-t ad vissza.
3. **Nincs véletlen csapda a boss-szinten** (kivéve a `PrisonBossLevel` Tengu-cellájának fázis-csapdáit és a `CavesBossLevel` inaktív csapdáit, amelyek `INACTIVE_TRAP`-ként indulnak).
4. **Bones-loot mindig a bejárat közelében** (`Heap.Type.REMAINS`, `haunted` csak átkozott tárgynál), és soha nem a bejárat celláján.
5. **A boss csak a lezárás után jelenik meg / válik aktívvá**, a lezárás pillanatában a bejárat, illetve a szoba `CUSTOM_DECO`/`EMPTY_SP`/`WALL` jelölést kap.
6. **A kijárat csak a boss halála után nyílik** (a `HallsBossLevel`-ben explicit `map[exit()] != Terrain.EXIT` ellenőrzés).
7. **Loot a szobák saját `paint()`-jéből**: a `PEDESTAL` mindig átjárható, a ráhelyezett tárgy interakciója a `paint()`-ben történik; a boss-termek nem használnak véletlen `REGION_DECO`-t a talapzatok helyén.
8. **Zene**: a `playLevelMusic()` a `locked` állapot alapján vált boss-zenére.
9. **Kamerakorlát / láthatóság**: `PrisonBossLevel` beállítja a kamerát, hogy a teljes Tengu-aréna látszódjon; a `HallsBossLevel` a központi szobához igazítja a láthatóságot.

---

## 4. Saját játékunkból hiányzó díszítőelemek

A `Shattered Baldurs' Dungeon` jelenlegi (branch-váltás előtti) 3D modelljei és díszítései: `dwarf_statue` (szobor), `bookshelf` és `bookshelf_burning`, `bone_pile`, `hanging_skeleton`, `skull_pillar`, `pedestal`, `throne`, `well`, `crystal`, `barricade`, `stone_column`, `pillar`, `torch`/`torch_small`, `carpet` (lapos quad), `ember`/`rubble` (finom részlet), `mushroom_blocks`/növények, `pylon`.

Az SPD 3.3.8 díszítőelemeihez képest **hiányzó** elemek (a `game/render3d/`, `game/core/` és `game/data/` grepjei szerint):

| # | Hiányzó díszítőelem | SPD-régió / szobatípus | Szerep az SPD-ben | Miért hiányzik nálunk |
| ---: | --- | --- | --- | --- |
| 1 | **Alkimiai katlan** (`ALCHEMY`) | `LaboratoryRoom`, rejtett labor (bármely régió) | Alkimiai főzés interakció helye, `FLAT_ALCHEMY_POT` vizuál | Nincs `alchemy` modell, sem `ALCHEMY` csempe a generátorban |
| 2 | **Csatornacső / zsomboly-szűrő** (`REGION_DECO`) | `SewerLevel`, `SewerPipeRoom` | Csatorna-vízcsatorna, fal/talp dekoráció | Nincs `pipe` modell; a víz csak sima `WATER` csempe |
| 3 | **Barlangi cseppkő** (`REGION_DECO`) | `CavesLevel`, `CavesFissureRoom` | Barlang szikla-díszítés | Csak általános `crystal` és `stalactite` finom részlet van, önálló cseppkő nincs |
| 4 | **Bányakőzet ércerekkel** (`MINE_BOULDER`) | `MiningLevel`, `Mine*Room` | Bánya-kőzet, kristály-ércek | Nincs `boulder`/`ore` modell (csak `ore` finom részlet) |
| 5 | **Lógó ketrec** (`REGION_DECO`) | `PrisonBossLevel`, `Prison` | Tengu-cellák ketrecei (max. 5) | Csak `hanging_skeleton` van, ketrec nincs |
| 6 | **Tüzes braziér / lángmedence** (`REGION_DECO_ALT`, `EMBERS`) | `StatuesRoom`, `RitualRoom`, `HallsBossLevel` | Égő talapzat, rituális parázs | A `pedestal` létezik, de lángoló/parázs medence nincs |
| 7 | **Fali zászló / rítusjelvény** (`WALL_DECO`, `RitualMarker`) | `CityLevel`, `HallsLevel`, `RitualSiteRoom` | Faldekoráció, rituális jelölő | Nincs `banner`/`ritual marker` modell |

> Megjegyzés: az SPD `EMPTY_DECO`/`WALL_DECO` végtelen vizuálvariánsa (törmelék, gombák, csontok, repedések) a mi játékunkban részben a `rubble`/`ember` finom részletekkel és a `vegetation`/`mushroom_blocks` elemekkel lefedett; a fenti 7 elem az, amelyhez semmilyen 3D modell nem tartozik.

---

## 5. Generált voxel 3D díszítőelemek (7 elem × 3 variáns = 21 modell)

- **Új modul:** `game/render3d/decor_props.py` (új fájl; meglévő 3D modellfájl nem módosult)
- **Katalógus-generátor:** `helper/decor_props_catalog.py`
- **Előnézeti lap:** `docs/decor_props_preview.png`
- **Részletes katalógus:** `docs/SPD_DECOR_PROPS_KATALOGUS.md`
- **API:** `build_decor_prop("<kulcs>")` → `Mesh` (a `models.py`-szal azonos `geometry.Mesh`), `catalog()`, `DECOR_PROP_GROUPS`, `DECOR_PROP_INFO`; a kulcsok `decor_<elem>_v1..v3` formájúak.
- **Face-korlát:** mind a 21 példány ≥ 200 face (a legkisebb 224, a legnagyobb 401; összesen 6 379 face).

| Elem | v1 | v2 | v3 |
| --- | --- | --- | --- |
| Alkimiai katlan | `decor_alchemy_pot_v1` — 370 face | `decor_alchemy_pot_v2` — 401 face | `decor_alchemy_pot_v3` — 383 face |
| Csatornacső | `decor_sewer_pipe_v1` — 311 face | `decor_sewer_pipe_v2` — 272 face | `decor_sewer_pipe_v3` — 269 face |
| Barlangi cseppkő | `decor_stalagmite_v1` — 239 face | `decor_stalagmite_v2` — 308 face | `decor_stalagmite_v3` — 314 face |
| Bányakőzet ércerekkel | `decor_mine_boulder_v1` — 274 face | `decor_mine_boulder_v2` — 266 face | `decor_mine_boulder_v3` — 287 face |
| Lógó ketrec | `decor_hanging_cage_v1` — 300 face | `decor_hanging_cage_v2` — 224 face | `decor_hanging_cage_v3` — 325 face |
| Tüzes braziér | `decor_flaming_brazier_v1` — 319 face | `decor_flaming_brazier_v2` — 297 face | `decor_flaming_brazier_v3` — 356 face |
| Fali zászló / rítusjelvény | `decor_ritual_banner_v1` — 278 face | `decor_ritual_banner_v2` — 258 face | `decor_ritual_banner_v3` — 328 face |

Bővebb leírás, SPD-forrás és face-érték kulcsonként: `docs/SPD_DECOR_PROPS_KATALOGUS.md`.

---

## 6. Ellenőrzés

- **Branch:** `feature/spd-decor-props-and-rooms-analysis` (a `feature/spd-rng-worldgen-85-parity` branchről váltva, a korábbi módosítások munka-könyvtárban megmaradtak).
- **`git commit`:** nem futott; minden új fájl a munkakönyvtárban van (`git status`: `?? game/render3d/decor_props.py`, `?? helper/decor_props_catalog.py`, `?? docs/SPD_DECOR_BLOKKOK_BOSS_TERMEK_ELEMZES.md`, `?? docs/SPD_DECOR_PROPS_KATALOGUS.md`, `?? docs/decor_props_preview.png`).
- **Meglévő 3D modellfájlok:** `game/render3d/models.py`, `renderer3d.py`, `trap_models.py`, `creature_models.py` — érintetlenek (módosítási idejük a branch-váltás előtti; a `models.py` pre-existing `M` státusza változatlan).
- **Face-ellenőrzés:** `python helper/decor_props_catalog.py` → `models=21 min_faces=224 under_limit=[]`.
- **Előnézet:** a `docs/decor_props_preview.png` képen mind a 21 modell kirajzolódik (7 sor × 3 oszlop).
