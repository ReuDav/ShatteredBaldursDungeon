# Shattered Pixel Dungeon 3.3.8 — mini-boss/boss termek, 5–10–15–20. szinti HP-fázisok, Yog-Dzewa és hiányzó boss-termi dekorok

**Készült:** 2026-12-16  
**Forrás:** `C:\Users\reuco\Downloads\shattered-pixel-dungeon-3.3.8 másolata` (SPD 3.3.8 Java-forrás, csak olvasva)  
**Célprojekt:** Shattered Baldurs' Dungeon (`feature/spd-boss-rooms-phases-and-decors` branch)  
**Kapcsolódó dokumentumok:** `docs/SPD_DECOR_BLOKKOK_BOSS_TERMEK_ELEMZES.md` (blokkok, Terrain-flagek, szobák), `docs/SPD_DECOR_PROPS_KATALOGUS.md` (első 7 hiányzó dekor), `docs/SPD_BOSS_DECOR_PROPS_KATALOGUS.md` (jelen feladat 8 új boss-termi dekorja).

> Minden állítás a fenti SPD 3.3.8 forrásfájlokból származik (osztály- és metódusnév a szövegben). A saját játékra vonatkozó megállapítások a `game/bosses/*.py`, `game/core/dungeon_generator.py`, `game/render3d/*.py` fájlokból származnak. Semmilyen SPD-fájl nem módosult, és nem történt `git commit`.

---

## 0. Áttekintés

Az SPD 3.3.8-ban öt régió-főnök (5., 10., 15., 20., 25. szint) és egy zárószint (26. szint, Amulett) van. A „mini-boss” megnevezés alatt ebben a jelentésben a régió záró szintjeinek (boss-szintjeinek) felépítését, kötelező elemeit és díszítőit értjük; a 15. szinten a négy `Pylon` (`Property.MINIBOSS`) a főnök mellett külön miniboss-entitás.

| Szint | Szint-osztály | Főnök | HP (normál / STRONGER_BOSSES) | HP-fázisok |
| ---: | --- | --- | --- | --- |
| 5 | `SewerBossLevel` | `Goo` | 100 / 120 | 2 (50% HP) |
| 10 | `PrisonBossLevel` | `Tengu` | 200 / 250 | 2 (50% HP) + 8 HP-sávos ugrás |
| 15 | `CavesBossLevel` | `DM300` + 4 `Pylon` | 300 / 400 (pylon 50 / 80) | 2 töltés (2 pylon, STRONGER 3) |
| 20 | `CityBossLevel` | `DwarfKing` | 300 / 450 | 3 (50 HP / 100 HP, pajzs HT, 0 pajzs) |
| 25 | `HallsBossLevel` | `YogDzewa` + `YogFist`-ek | 1000 (ököl 300) | 6 (0–5: 700 / 400 / 100 HP + utolsó ököl) |
| 26 | `LastLevel` | nincs (Amulett) | — | — |

---

## 1. Mini-boss / boss termek: díszítők, kötelező elemek, felépítés

### 1.1 Közös, minden boss-szinten érvényes szabályok

1. **Lezárás (`seal()` / `unseal()`)**: minden boss-szint a `Level.seal()`-t hívja (a `locked` flag igaz lesz, a bejárat blokkolódik), majd a saját `seal()`-je felülírja a bejárat csempéjét (`SewerBossLevel`: `WATER`; `PrisonBossLevel`: `LOCKED_DOOR` a `tenguCellDoor`-on; `CavesBossLevel`: `WALL`; `CityBossLevel`: `LOCKED_DOOR` a `bottomDoor`-on; `HallsBossLevel`: `EMPTY_SP`). A `unseal()` visszaállítja a bejáratot (`ENTRANCE`), és ahol kell, a kijáratot is (`HallsBossLevel`: `EXIT`).
2. **Nincs respawner**: mindegyik boss-szint `addRespawner()`-e `null`-t ad (`SewerBossLevel`, `PrisonBossLevel`, `CavesBossLevel`, `CityBossLevel`, `HallsBossLevel`, `LastLevel`).
3. **Nincs véletlen csapda**: a `SewerBossLevel.nTraps()` 0-t ad; a `PrisonBossLevel` csapdái kizárólag a Tengu-fázisokban (`placeTrapsInTenguCell`) keletkeznek; a `CavesBossLevel` csapdái `INACTIVE_TRAP`-ként indulnak (1/8, STRONGER 1/4 eséllyel) és a `PylonEnergy`/DM-300 `Barrier` mechanikához tartoznak.
4. **Bones-loot**: minden szint `createItems()`-e a `Bones.get()` maradványokat a bejárat közelébe teszi (`Heap.Type.REMAINS`, `setHauntedIfCursed()`), soha nem a bejárat csempéjére (`while (pos == entrance())`).
5. **A főnök a lezárás pillanatában jelenik meg** (`GameScene.add(boss)`), a `notice()` adja a HP-sávot (`BossHealthBar.assignBoss(this)`), a zenét és a kiáltást.
6. **A kijárat csak a főnök halála után nyílik** (`HallsBossLevel`: `map[exit()] != Terrain.EXIT`; a többi szinten a `GameScene.bossSlain()` + `unseal()`).
7. **Zene**: `playLevelMusic()` a `locked` / `BossHealthBar.isBleeding()` állapot alapján vált (`*_BOSS`, illetve `*_BOSS_FINALE`).
8. **Láthatóság**: `PrisonBossLevel` `viewDistance = 12` (a teljes Tengu-aréna látszik); `HallsBossLevel` és `LastLevel` `viewDistance = min(4, viewDistance)`, amit a `YogDzewa.updateVisibility()` fázisonként tovább csökkent (4 → 3 → 2 → 1).

### 1.2 5. szint — `SewerBossLevel` (Goo)

**Szobák (`initRooms()`):**
- `SewerBossEntranceRoom` (min. 7×7; `EntranceRoom` leszármazott): `WALL` keret, `EMPTY` belső tér, a felső fal alatt 1 sor `WALL_DECO`, alatta 1 sor `WATER`; a bejárat (`ENTRANCE`) véletlen belső ponton; a felső/`top+1` ajtók felé `Painter.drawInside(..., Terrain.WATER)` vízcsatorna.
- `SewerBossExitRoom` (min. 8×8; `ExitRoom` leszármazott): `WALL` keret, `EMPTY` belső; középen 3×2 `WALL` + 3×1 `EMPTY_SP`, a `LOCKED_EXIT` a középső csempén; `SewerExit` (3×3 `CustomTilemap`, `sewer_boss.png`, layout `21,-1,22 / 23,23,23 / 24,24,24`) és `SewerExitOverhang` (3×2 `CustomWalls`, layout `16,17,18 / 19,-1,20`).
- 3 db `StandardRoom` (`standardRooms(true)` = 3), mind `setSizeCat(0, 0)` (kényszerű NORMAL méret).
- `GooBossRoom.randomGooRoom()` (landmark szoba a `FigureEightBuilder.setLandmarkRoom(gooRoom)`-ban).
- `RatKingRoom` (titkos szoba).

**Elrendezés:** `FigureEightBuilder().setLoopShape(2, Random.Float(0.3f, 0.8f), 0f).setPathLength(1f, {1}).setTunnelLength({1, 2}, {1})`.

**Painter:** `SewerPainter().setWater(0.50f, 5).setGrass(0.20f, 4).setTraps(0, ...)` — 50% víz (max 5), 20% fű (max 4), 0 csapda.

**Goo-szoba (`GooBossRoom`, absztrakt `StandardRoom`, `sizeCatProbs() = {0, 1, 0}`, `canMerge() = false`):** mind a négy változat közepén `setupGooNest()` teszi le a `GooNest` `CustomTilemap`-et: `nest.setRect(left + width()/2 - 2, top + height()/2 - 2, 4 + width()%2, 4 + height()%2)` → 4×4 vagy 5×5 csempe, 9 csempe-típus (4 sarok `-1`, 4 sarok melletti `0..3`, 4 oldal `4..7`, belső `8`). A Goo a szoba `center()`-én jön létre (`boss.pos = level.pointToCell(center())`).

| Változat | Falak / padló | Víz | Oszlopok |
| --- | --- | --- | --- |
| `DiamondGooRoom` | `WALL` keret, `fillDiamond(..., 1, EMPTY)`; ajtóktól befelé `EMPTY_SP` sáv | középen kereszt alakú `WATER` (2×(4+width%2) és (4+width%2)×2) | nincs; `canPlaceWater() = false` |
| `WalledGooRoom` | `WALL` keret, 1 csempe `EMPTY_SP`, 2 csempe `EMPTY`; négy sarokban L alakú `WALL` pillér | ugyanaz a kereszt alakú `WATER` | 4 sarok-L pillér (`pillarW=(width-6)/2`, `pillarH=(height-6)/2`) |
| `ThinPillarsGooRoom` | `WALL` keret, 1 csempe `WATER`; `PerimeterRoom.fillPerimiterPaths(..., EMPTY_SP)` | teljes 1 csempés vízperem | 4 keskeny `WALL` oszlop (1 csempe vastag, hossza `pillarW/pillarH = (14 ? 4 : 2) + méret%2`) |
| `ThickPillarsGooRoom` | `WALL` keret, 1 csempe `WATER`; `fillPerimiterPaths(..., EMPTY_SP)` | teljes 1 csempés vízperem | 4 vastag `WALL` blokk (`pillarW=(width-8)/2`, `pillarH=(height-8)/2`) |

**Kötelező elemek:** bejárat (`ENTRANCE`), kijárat (`LOCKED_EXIT` + `SewerExit`/`SewerExitOverhang`), `GooNest`, Goo a középponton, `RatKingRoom`, 3 normál szoba, `Bones` a bejáratnál. **Díszítők:** `WALL_DECO` a bejárat felső falán, `WATER` csatornák, `SewerPainter` víz/fű, a kijárat két oldalán `PrisonLevel.Torch` vizuál (`addVisuals()`: `map[exit()-1]` és `map[exit()+1]`, kivéve ha `WALL_DECO`).

**Lezárás:** `seal()` → `entrance()` `WATER` lesz (`GameScene.ripple`), `qualifiedForBossChallengeBadge = true`, `SEWERS_BOSS` zene; `unseal()` → `ENTRANCE` vissza.

### 1.3 10. szint — `PrisonBossLevel` (Tengu)

**Fix koordináták (32×32):**
- `ENTRANCE_POS = 10 + 4*32`; `entranceRoom = Rect(8,2,13,8)`; `startHallway = Rect(9,7,12,24)`.
- `startCells`: `Rect(5,9,10,16)`, `Rect(11,9,16,16)`, `Rect(5,15,10,22)`, `Rect(11,15,16,22)` (4 börtöncella-blokk).
- `tenguCell = Rect(6,23,15,32)` (9×9), `tenguCellCenter = (10,27)`, `tenguCellDoor = (10,23)`.
- `startTorches` (7 db `WALL_DECO`): `(10,2)`, `(7,9)`, `(13,9)`, `(7,15)`, `(13,15)`, `(8,23)`, `(12,23)`.
- `pauseSafeArea = Rect(9,2,12,12)`; `arena = Rect(3,1,18,16)` (15×15); `endStart = (startHallway.left+2, startHallway.top+2)`, `levelExit = endStart + (11, 6)`.

**Öt állapot (`State`):** `START` → `FIGHT_START` → `FIGHT_PAUSE` → `FIGHT_ARENA` → `WON`.

**Négy térkép:**
1. `setMapStart()`: `entranceRoom`, `startHallway` (ajtó a `startHallway.left+1, top`-on), 4 `startCells` (`WALL` + 1 `EMPTY`), 4 ajtó a folyosó oldalán (`top+5`, `top+11`), `tenguCell` (`WALL` + 1 `EMPTY`), `LOCKED_DOOR` a `tenguCell.left+4, top`-on, 7 fáklya, `addCagesToCells()`, kijárat-transzíció a falakban.
2. `setMapPause()`: `setMapStart()` + `transitions.clear()`; a `tenguCell` ajtaja `DOOR`; a `startCells[1]`-ben 1×7 és 3×10 `EMPTY` nyílás; az `entranceRoom` újra `WALL`; a folyosó teteje `EMPTY` + `DOOR`; ketrecek újra.
3. `setMapArena()`: minden `WALL`, az `arena` `WALL` + `fillEllipse(..., 1, EMPTY)` (ovális aréna).
4. `setMapEnd()`: `setMapStart()` + `IronKey` heapek törlése + `ExitVisual` (14×11, `prison_exit.png`, `pos(11,10)`) és `ExitVisualWalls` (14×22) + `tenguCell` ajtó `DOOR` + `endMap` (14 oszlopos tömb) beírása az `endStart`-tól + ketrecek.

**Ketrecek (`addCagesToCells()`):** `Random.pushGenerator(Dungeon.seedCurDepth())`; 5 próba, mind `randomPrisonCellPos()` (véletlen `startCells` blokk belső pontja); ha a cella 4 szomszédja közül valamelyik `WALL`, `Painter.set(this, cell, Terrain.REGION_DECO)` → legfeljebb 5 ketrec, determinisztikus a mélység-seedtől.

**Tengu-cella csapdái (`placeTrapsInTenguCell(fill)`):** 7×7-es `Patch.generate(7, 7, fill, 0, false)`; a `PathFinder`-távolság a hőstől a Tenguig `[ceil(7*fill), ceil(4 + 4*fill)]` között kell legyen (különben újragenerál, 100 próba után `fill -= 0.01`); effektív `fill` 40%–90%, `STRONGER_BOSSES`-nél `fill = 0.675 + fill/4` (78%–90%). A kijelölt cellákra `Terrain.SECRET_TRAP` + `new TenguDartTrap().hide()` kerül, kivéve ha `StormCloud` van ott, `Regrowth > 9`, növény vagy karakter áll ott. Végül `FadingTraps` `CustomTilemap` (`fadeDelay = 2f`, `initialAlpha = 0.4`, `fadeDuration = 1f`).

**Egyéb kötelező elemek:** `IronKey(10)` véletlen börtöncellán (`createItems()`), `Bones` a bejáratnál, `clearEntities(safeArea)` a fázisváltásoknál (a `pauseSafeArea`-n kívüli tárgyak `storedItems`-be, mobok/növények törlése), `getItemsToPreserveFromSealedResurrect()` (a `BombItem`/`ShockerItem` kiszűrése).

**Lezárás / fázisváltás (`progress()`):**
- `START`: a hős a `tenguCell.top` alá lép (`occupyCell`: `cellToPoint(ch.pos).y > tenguCell.top`) → `seal()`, `tenguCellDoor` `LOCKED_DOOR`, Tengu a `tenguCellCenter`-en (vagy szabad szomszédon), `notice()`, `state = FIGHT_START`.
- `FIGHT_START`: `clearEntities(tenguCell)`, `setMapPause()`, `cleanMapState()`, Tengu eltávolítása a szintről (de a `Doom` buff megmarad), `state = FIGHT_PAUSE`.
- `FIGHT_PAUSE`: a hős a `startHallway.top+1` fölé lép (`occupyCell`) → `clearEntities(pauseSafeArea)`, `setMapArena()`, Tengu az aréna `(arena.left + width/2, arena.top+2)` pontján, `notice()`, `state = FIGHT_ARENA`.
- `FIGHT_ARENA`: `unseal()`, a hős a `tenguCell.left+4 + (tenguCell.top+2)*width` pontra kerül, Tengu a `tenguCellCenter`-re, minden nem szövetséges mob törlése, `setMapEnd()`, `tengu.die(hero)`, `clearEntities(tenguCell)`, a megőrzött tárgyak visszadobása (`BombItem`/`ShockerItem` nélkül), `state = WON`.

### 1.4 15. szint — `CavesBossLevel` (DM-300)

**Méretek és fix területek:** `WIDTH = 33`, `HEIGHT = 42`; `diggableArea = Rect(2,11,31,40)`; `mainArena = Rect(5,14,28,37)`; `gate = Rect(14,13,19,14)` (5×1); `pylonPositions = {4 + 13*33, 28 + 13*33, 4 + 37*33, 28 + 37*33}` (4 sarokpilon).

**`build()` lépései:**
1. `gate` → `CUSTOM_DECO`; `mainArena` → `fillEllipse(EMPTY)`.
2. `Patch.generate(width, height-14, 0.15f, 2, true)` → a 14. sortól az `EMPTY` cellák `WATER`-ré válnak, ahol a patch igaz; a maradék `EMPTY` `1/8` (STRONGER `1/4`) eséllyel `INACTIVE_TRAP`.
3. `buildEntrance()`: a bejárat (`16 + 25*33`) körüli 4 saroktükör (`NW/NE/SE/SW`) egy véletlen `entranceVariants` (4 db 8×8-as minta) szerint; `ENTRANCE` + `REGULAR_ENTRANCE` transzíció.
4. `buildCorners()`: a 4 sarok (`2+11*33`, `30+11*33`, `30+39*33`, `2+39*33`) egy véletlen `cornerVariants` (4 db 10×10-es minta) szerint (`W`, `EMPTY_SP`, `EMPTY`).
5. `new CavesPainter().paint(this, null)`.
6. Kijárat felőli rész: 4 sor `CHASM` a tetején, majd 1 soros sávok (21, 13, 9, 7 széles) lépcsősen; a 9. és 23. oszlop 6 hosszan `REGION_DECO_ALT`; 5×10 `EMPTY` folyosó; 3×3 `EMPTY_SP`; `STATUE` sorok az 5., 7., 9. sorban; 1×6 `EMPTY_SP`; 3×3 `EXIT` a `(15,0)`-nál, `exitCell = 16 + 2*33`.
7. `CustomTilemap`-ek: `CityEntrance` (0,0,33,11), `EntranceOverhang` (customWalls), `ArenaVisuals` (0,12,33,27).
8. **Elérhetőségi teszt**: `PathFinder.buildDistanceMap(16 + 25*33, pass)` ahol `pass` csak `EMPTY`/`EMPTY_SP`/`EMPTY_DECO`; ha bármelyik pylon nem érhető el víz/vezeték nélkül, a `build()` `false`-t ad (újragenerálás).

**`ArenaVisuals`:** a `gate` csempéi `CUSTOM_DECO`-ként 32–44-es indexeket kapnak (ép vs. törött), az `INACTIVE_TRAP` cellák 37-es „wires” csempét, a pylonok szomszédai 54+ irányindexet; a `image()` elrejti a pylonok 1 sugarú környezetét.

**Lezárás (`occupyCell`):** ha a hős 3 csempén belül kerül bármelyik `pylonPositions`-hoz, és a `gate` még szilárd (`solid[gatePos]`), `seal()`: a bejárat `WALL` lesz, a rajta lévő tárgyak/karakterek szabad szomszédra kerülnek, `DM300` `WANDERING` állapotban a `mainArena` egy szabad pontján jön létre. `invalidHeroPos()` tiltja a `diggableArea.top` fölötti és a `gate` fölötti cellákat, amíg a kapu zárva van. `unseal()`: `PylonEnergy.fullyClear()`, bejárat `ENTRANCE`, `gate` sor `EMPTY`, `ArenaVisuals.updateState()`.

**Kötelező elemek:** 4 `Pylon` (`createMobs()`), `gate`, `mainArena`, bejárat + kijárat, `Bones` a bejáratnál, `INACTIVE_TRAP`/`WATER` hálózat, `ArenaVisuals`/`CityEntrance`/`EntranceOverhang`. **Díszítők:** `CavesPainter` (barlangi faldekor, `REGION_DECO`), `STATUE` sorok a kijáratnál, `REGION_DECO_ALT` oszlopok, `CHASM` sávok, `WATER` patch-ek, `INACTIVE_TRAP` vezetékek.

### 1.5 20. szint — `CityBossLevel` (Dwarf King)

**Méretek:** `WIDTH = 15`, `HEIGHT = 48`; `entry = Rect(1,37,14,48)`, `arena = Rect(1,25,14,38)`, `end = Rect(0,0,15,22)`. `throne = arena.center()`, `pedestals[0..3] = c + (±3, ±3)`. `bottomDoor = 7 + (arena.bottom-1)*15`, `topDoor = 7 + arena.top*15`.

**`build()`:**
- **Bejárat (`entry`)**: `WALL` keret, 1 csempe `BOOKSHELF` gyűrű, 2 csempe `EMPTY`; két 1×5 `BOOKSHELF` oszlop (`left+3`, `right-4`, `top+3`-tól); 2 `REGION_DECO` (`left+5`, `left+7`, `top+1`); 3 sor `STATUE` (`c.y-2`, `c.y`, `c.y+2`, 3 széles); 1×6 `EMPTY_SP` a `c.x`-en; `DOOR` a `c.x, entry.top`-on; `ENTRANCE` a `c.x, c.y+2`-ben.
- **Trónterem (`arena`)**: `fillDiamond(..., 1, EMPTY)`; 5. gyűrű `EMPTY_SP` (szőnyeg), 6. gyűrű `CUSTOM_DECO` (trón); 4 `STATUE` (`c.x±3`, `c.x±4`, `c.y`); 4 `PEDESTAL` a `pedestals[]`-on; `LOCKED_DOOR` a `c.x, arena.top`-on.
- **Kijárat (`end`)**: `CHASM` kitöltés, 7×18 `EMPTY` folyosó (`left+4, top+5`), 7×4 `EXIT`; `exitCell = end.left+7 + (end.top+8)*15`; `ImpShopRoom` a `(end.left+3, end.top+12)`–`(end.left+11, end.top+20)` téglalapban, közepén `PEDESTAL`, tetején 2 `STATUE`; `spawnShop()` csak ha `Imp.Quest.isCompleted()`.
- 8 db 2×2 `WALL` pillér a `end` két szélén (`left+1` és `right-3`, `top+2/7/12/17`), utolsóként, dekor nélkül.
- `CustomGroundVisuals` (15×48, `city_boss.png`: padló, szőnyeg, szobrok, koponyahalok, lépcső, talapzatok) és `CustomWallVisuals` (falak, szobrok, trón).

**Hívó talapzatok (`getSummoningPos()`):** véletlen `pedestals[]` index, amelyhez még nincs `DwarfKing.Summoning` buff; ha mind foglalt, `-1`.

**Lezárás:** `occupyCell`: ha a `bottomDoor` nem `LOCKED_DOOR`, a `topDoor` `LOCKED_DOOR`, és a hős a `bottomDoor` fölé lép (`ch.pos < bottomDoor`), `seal()`: `DwarfKing` `WANDERING` állapotban az `arena.center()`-en, `bottomDoor` `LOCKED_DOOR`, `CITY_BOSS` zene. `unseal()`: `bottomDoor` és `topDoor` `DOOR`, `spawnShop()` ha az Imp-küldetés kész. `invalidHeroPos()`: a `topDoor` fölötti cellák tiltottak, amíg zárt.

**Kötelező elemek:** `throne`, 4 `PEDESTAL`, `LOCKED_DOOR`-ok, `ENTRANCE`, `EXIT`, `ImpShopRoom`, `BOOKSHELF` gyűrű, `STATUE` sorok, `Bones`. **Díszítők:** szőnyeg (`EMPTY_SP` + `CustomGroundVisuals`), `REGION_DECO`, `CHASM`, `STATUE`/koponyahalok, `CityPainter` (`EMPTY_DECO` 1/10, `WALL_DECO` 1/(21-depth)).

### 1.6 25. szint — `HallsBossLevel` (Yog-Dzewa)

**Méretek:** `WIDTH = 32`, `HEIGHT = 32`; `ROOM_LEFT = 12`, `ROOM_RIGHT = 20`, `ROOM_TOP = 8`, `ROOM_BOTTOM = 16` (9×9 központi terem).

**`build()`:**
1. 5 függőleges `EMPTY` sáv (`4 + i*5`, 5 széles), véletlen `top`/`bottom` értékekkel; a középső sáv alján `REGULAR_ENTRANCE` (`6 + 2*5 + (bottom-1)*32`).
2. `exitCell = 16 + 9*32`, `bossPos = exitCell + 3*32`.
3. `Patch.generate(32, 32, 0.20f, 0, true)` → ahol `EMPTY` és patch: `distance(i, bossPos) + Random.Int(5) >= 10` esetén `REGION_DECO`, különben `STATUE`.
4. `map[entrance()] = ENTRANCE`; a középső terem körül 11×11 `EMPTY` (`ROOM_LEFT-1, ROOM_TOP-1`).
5. `Patch.generate(32, 32, 0.30f, 3, true)` → `EMPTY`/`STATUE`/`REGION_DECO` cellák `WATER`-ré válnak.
6. `EMPTY` → `EMPTY_DECO` 1/4 eséllyel.
7. 9×9 `EMPTY_SP` (`ROOM_LEFT, ROOM_TOP`); felső 2 sor `WALL_DECO`; két alsó 2×2 sarok `WALL_DECO`; belső 3×4 `EMPTY` (`ROOM_LEFT+3, ROOM_TOP+2`).
8. `CenterPieceVisuals` (9×8, `halls_special.png`, `pos(ROOM_LEFT, ROOM_TOP+1)`) és `CenterPieceWalls` (9×9, `pos(ROOM_LEFT, ROOM_TOP)`).
9. `REGION_DECO` → `REGION_DECO_ALT` 1/2 eséllyel.
10. Útvonal-teszt: `PathFinder.getStep(entrance(), exit(), passable) != -1`.

**Lezárás (`occupyCell`):** ha a bejárat még `ENTRANCE`, a kijárat nem `EXIT`, és a hős legalább 2 csempére van a bejárattól → `seal()`: bejárat `EMPTY_SP` (láng-effekt), `YogDzewa` a `exit() + 3*32` ponton (ha foglalt, szomszédra tolva). `unseal()`: bejárat `ENTRANCE`, kijárat `EXIT`, `CenterPieceVisuals/Walls.updateState()`, `THEME_FINALE` zene. `activateTransition()`: ha a hősnél `Amulet` van és nincs `AscensionChallenge`, felugrik az „ascent” kérdés.

**Kötelező elemek:** 9×9 `EMPTY_SP` terem, `CenterPieceVisuals/Walls`, `exit()` (3×3 `EXIT`), `ENTRANCE`, `WATER`/`REGION_DECO`/`STATUE`/`EMPTY_DECO` rétegek, `Bones`. **Díszítők:** `STATUE` és `REGION_DECO`/`REGION_DECO_ALT` patch-ek, `WALL_DECO` sarkok, `WATER`, `EMPTY_DECO`, `CenterPiece` (a szem szentélye).

### 1.7 26. szint — `LastLevel` (Amulett)

16×64, `ROOM_TOP = 10`, `AMULET_POS = 12*16 + 8`. `build()`: minden `CHASM`, alsó sor `WALL`, 3 széles `EMPTY` folyosó (`MID-1, 10`-től), alsó 5/7 széles `EMPTY` lépcső, bejárat 2 sor `WALL` + `ENTRANCE` (2 csempe), `EMPTY` 8 sor, `EMPTY_DECO` 1/5, 5×7 és 7×5 `EMPTY` terem, `CustomFloor` (7×54, `halls_special.png`, `CANDLES` 7×7 minta az `AMULET_POS - 3 - 3*16` körül), `CenterPieceVisuals` (16×10) és `CenterPieceWalls` (16×9). `createItems()`: `Amulet` az `AMULET_POS`-on. `viewDistance = 4`.

### 1.8 Kötelező elemek összefoglaló táblázat

| Elem | 5. Sewer | 10. Prison | 15. Caves | 20. City | 25. Halls | 26. Last |
| --- | --- | --- | --- | --- | --- | --- |
| Bejárat (`ENTRANCE` + transzíció) | ✔ | ✔ (fix) | ✔ (4 minta) | ✔ | ✔ | ✔ |
| Kijárat (`EXIT`/`LOCKED_EXIT` + transzíció) | ✔ | ✔ (`endMap`) | ✔ | ✔ | ✔ (csak halál után) | — |
| Lezárás (`seal`/`unseal`) | ✔ (`WATER`) | ✔ (`LOCKED_DOOR`) | ✔ (`WALL`) | ✔ (`LOCKED_DOOR`) | ✔ (`EMPTY_SP`) | — |
| Főnök-spawn pont | szoba közepe | `tenguCellCenter` | `mainArena` véletlen | `arena.center()` | `exit()+3*32` | — |
| Aréna / fő terület | `GooBossRoom` (4 változat) | `tenguCell` 9×9 → `arena` 15×15 | `mainArena` 24×24 ellipszis | `arena` 13×13 gyémánt | 9×9 `EMPTY_SP` | 5×7 / 7×5 |
| Miniboss / segítő entitás | — | — | 4 `Pylon` | 4 `PEDESTAL` (idézés) | `YogFist`-ek | — |
| Loot / kulcs | `WornKey` + `GooBlob` | `IronKey(10)` + `TengusMask` | `MetalShard` | `KingsCrown` | `Amulet` (26.) | `Amulet` |
| `Bones` a bejáratnál | ✔ | ✔ | ✔ | ✔ | ✔ | — |
| Respawner | nincs | nincs | nincs | nincs | nincs | nincs |
| Véletlen csapda | 0 | csak Tengu-fázis | `INACTIVE_TRAP` 1/8 | 0 | 0 | 0 |

---

## 2. Az 5., 10., 15. és 20. szint bossainak működése, támadásai és HP-fázisai

### 2.1 5. szint — `Goo` (`actors/mobs/Goo.java`)

**Alapstatok:** `HP = HT = 100` (`STRONGER_BOSSES`: 120); `EXP = 10`; `defenseSkill = 8`; `drRoll = super + NormalIntRange(0, 2)`; `Property.BOSS`, `DEMONIC`, `ACIDIC`.

**Támadások / képességek:**
- **Közelharci csapás (`damageRoll`, `attackSkill`, `doAttack`)**: `damageRoll = NormalIntRange(1, max)`, ahol `max = (HP*2 <= HT) ? 12 : 8`; `attackSkill = 10`, fél HP alatt `15`. `attackProc`: 1/3 eséllyel `Ooze` (`Ooze.DURATION`).
- **Felfúvódás / feltöltött csapás (`pumpedUp`)**: `doAttack()`:
  - ha `pumpedUp == 1`: `pumpedUp++` (2), `spend(attackDelay())`, nincs támadás;
  - ha `pumpedUp >= 2` vagy `Random.Int((HP*2 <= HT) ? 2 : 5) > 0`: végrehajtja a támadást (`pumpAttack()` ha `pumpedUp >= 2`); a `damageRoll()` ilyenkor `pumpedUp`-ot 0-ra állítja és `Random.NormalIntRange(min*3, max*3)`-t ad (3× sebzés), az `attackSkill` pedig `×2` (20, fél HP alatt 30);
  - különben: `pumpedUp++` (1), `spend(attackDelay())`, „!!!” figyelmeztetés + `GLog.n(pumpup)`; `STRONGER_BOSSES`-nél `pumpedUp += 2` és `spend(GameMath.gate(attackDelay(), ceil(enemy.cooldown()), 3*attackDelay()))`.
  - `canAttack()` `pumpedUp > 0` esetén: `distance(enemy.pos, pos) <= 2` ÉS mindkét irányú `Ballistica(STOP_TARGET | STOP_SOLID | IGNORE_SOFT_SOLID).collisionPos == cél` (2 csempés, falat nem üt át).
  - `getCloser()` / `getFurther()` / `act()` (ha `state != HUNTING`) nullázza a `pumpedUp`-ot.
- **Vízben regenerálódás (`act()`)**: ha `!flying && level.water[pos] && HP < HT`: `HP += healInc` (kezdetben 1), `LockedFloor.removeTime(healInc)` (STRONGER) vagy `healInc*1.5f`; `STRONGER_BOSSES`-nél `healInc` 3-ig nő; ha `HP*2 > HT`, `BossHealthBar.bleed(false)`, `HP = min(HP, HT)`. Szárazon `healInc = 1`.
- **Lezárás**: `act()`-ban ha `state != SLEEPING`, `Dungeon.level.seal()`; `damage()` első találatkor `BossHealthBar.assignBoss(this)` + `seal()`.

**HP-fázisok:**
| Fázis | HP-küszöb | Viselkedés |
| --- | --- | --- |
| 1. | `HP*2 > HT` (50% felett) | `damageRoll` 1–8, `attackSkill` 10, `defenseSkill` ×1, pump esély `Random.Int(5) > 0` (80% azonnali támadás, 20% pump), `healInc = 1`. |
| 2. | `HP*2 <= HT` (50% vagy alatta) | `damage()` átlépéskor: `BossHealthBar.bleed(true)`, „enraged” státusz, `GooSprite.spray(true)`, `yell(gluuurp)`; `damageRoll` 1–12, `attackSkill` 15, `defenseSkill` ×1.5, pump esély `Random.Int(2) > 0` (50%), `STRONGER` alatt `healInc` 1→2→3. |

**Halál (`die()`)**: `unseal()`, `GameScene.bossSlain()`, `WornKey(Dungeon.depth)` a helyére, `GooBlob` 60% / 30% / 10% eséllyel 2 / 3 / 4 darab (szabad szomszédokra), `bossScores[0] += 1000`.

**Saját játék (`game/bosses/goo.py`) összevetés:** SBD `Goo` 100 HP, 2 fázis 50%-nál (sebesség 2.2, `pump_interval` 5.5 → 4.2 s), 1.6 s-os telegrafált 2 csempés `pump` kör (3d8+3 acid + corrosion, kilépéssel vagy rálátás-megszakítással törölhető), vízben 1.25 s-onként +2 HP regeneráció. Az SPD 3× sebzéses pump-ja és a `STRONGER` `healInc` növekedése nálunk nincs (nincs STRONGER kihívás); a `pumpedUp` 2 lépéses töltése helyett nálunk fix 1.6 s-os töltés van.

### 2.2 10. szint — `Tengu` (`actors/mobs/Tengu.java`, `levels/PrisonBossLevel.java`)

**Alapstatok:** `HP = HT = 200` (STRONGER 250); `EXP = 20`; `defenseSkill = 15`; `damageRoll = NormalIntRange(6, 12)`; `attackSkill = 10` szomszédos, `20` távoli célpont ellen; `drRoll = super + NormalIntRange(0, 5)`; `viewDistance = 12`; immunis: `Roots`, `Blindness`, `Dread`, `Terror`; `add(Buff)` csak akkor engedi, ha a Tengu a szinten van (vagy `Doom` / betöltés).

**HP-sávok és ugrások (`damage()`):**
- `hpBracket = HT / 8` (200 → 25; 250 → 31 egész osztás); `curbracket = HP / hpBracket`.
- Egy találat nem ugorhat át több sávot: ha `HP <= (curbracket-1)*hpBracket`, akkor `HP = (curbracket-1)*hpBracket + 1`.
- `LockedFloor.addTime(dmg)` (STRONGER: `2*dmg/3f`).
- **1. fázis vége**: ha `state == FIGHT_START && HP <= HT/2` → `HP = HT/2`, `yell(interesting)`, `progress()` (→ `FIGHT_PAUSE` → `FIGHT_ARENA`), `BossHealthBar.bleed(true)`.
- **Ugrás**: ha `newBracket != curbracket` → `Actor.add(...)` `VFX_PRIO`-val, a teljes támadás után `jump()`.
- **2. fázis vége**: ha `HP == 0 && state == FIGHT_ARENA` → `progress()` (→ `WON`).

**`jump()`:**
- 1. fázis (`FIGHT_START`): `cleanTenguCell()`, `randomTenguCellPos()` (a 9×9 `tenguCell` belső pontja), legfeljebb 100 próba, amíg `trueDistance(newPos, enemy.pos) > 3.5` és `trueDistance(newPos, hero.pos) > 3.5` és nincs karakter ott; majd `placeTrapsInTenguCell(fill)` ahol `fill = 0.9f - 0.5f*((HP - HT/2f)/(HT/2f))` → 0.4 (teljes HP) és 0.9 (50% HP) között.
- 2. fázis (`FIGHT_ARENA`): véletlen cella az egész szinten, 100 próbával, amíg `solid`, vagy `distance(newPos, enemy.pos)` / `distance(newPos, hero.pos)` / `distance(newPos, pos)` 5 és 7 között van, nincs karakter és nincs heap; `arenaJumps++` (max 4).

**Képességek (`canUseAbility()`, `useAbility()`, `targetAbilityUses()`):**
- Csak `HP <= HT/2` esetén (2. fázis).
- `targetAbilityUses() = 1 + 2*arenaJumps + max(0, arenaJumps - 2)` → 1, 3, 5, 8, 11 használat (0–4 ugrás után).
- `abilityCooldown` kezdetben 2; minden körben `--`; ha `target - used >= 4 && !STRONGER` → `cooldown = 0`; különben ha `>= 3` → `cooldown = 1` (ha `-1` vagy `> 1`); különben ha `-1` → `Random.IntRange(1, 4)`.
- Sorrend: `abilitiesUsed == 0` → `BOMB_ABILITY`; `== 1` → `SHOCKER_ABILITY`; `STRONGER` → `Random.Int(2)*2` (0 vagy 2, soha nem FIRE); különben `Random.Int(3)`. Ha ugyanaz jönne ki, mint `lastAbility`, 9/10 eséllyel újradob. Ha az első bombát nem tudja eldobni → `FIRE`; ha a második shockert nem → `FIRE`; `STRONGER`-nél minden nem-FIRE használat után még egy `throwFire`.
- Idő: `STRONGER`: ha `target - used >= 4` → 0, különben `TICK`; normál: ha `>= 4` → `TICK`, különben `2*TICK`.

**Támadások:**
- **Bomba (`BombAbility`, `throwBomb`)**: a cél (hős) 8 szomszédja közül a legközelebbi szabad, bomba nélküli cella; `BombItem` (nem felvehető); `timer = 3` → „3...”, „2...”, „1...”, majd 0-nál `PathFinder.buildDistanceMap(bombPos, ..., 2)` (2 sugarú robbanás): `dmg = NormalIntRange(5 + scalingDepth, 10 + scalingDepth*2) - drRoll`; `Bomb.class` sebzés; a `BombItem`-ek eltávolítása a heapből.
- **Tűz (`FireAbility`, `throwFire`)**: `Ballistica(WONT_STOP)` irányából a 8 főirány egyike; `FireAbility` minden körben a `curCells` mindhárom irányába (bal, egyenes, jobb a `CIRCLE8`-ban) terjeszt `FireBlob`-t (2 seed), ha nem szilárd; a `FireBlob.evolve()` `off = gate(0, cur-1, 1)`, amikor `cur > 0 && off == 0`: `Burning.reignite` (kivéve Tengu és tűz-immunis), heap égés, növény elhervad, `flamable` cella `destroy()`.
- **Sokkoló (`ShockerAbility`, `throwShocker`)**: a cél 8 szomszédja közül olyan cella, amely a dobótól legalább 2 távolságra van és nem szomszédos másik shockerrel; `ShockerAbility` váltakozva ordinális (`shockingOrdinals = true`: két átlós villám) és ortogonális (két egyenes villám) irányban `ShockerBlob`-ot seedel (középen 1, a 4 váltakozó szomszédon 2); `ShockerBlob.evolve()`: `dmg = 2 + scalingDepth`, `Electricity`.

**Halál (`die()`)**: ha `hero.subClass == NONE` → `TengusMask` a helyére; `GameScene.bossSlain()`; `LloydsBeacon.upgrade()`; `bossScores[1] += 2000`. (A tényleges `die()` a `FIGHT_ARENA` végén, a `progress()`-ben fut le.)

**Saját játék (`game/bosses/tengu.py`) összevetés:** SBD `Tengu` 200 HP, 2 fázis 50%-nál; 1. fázis: suriken (1d6+2, ranged 8.5), teleport 6 s-onként, bomba 7 s-onként (2 db 1.6 sugarú, 1.3 s telegráf, 2d6+2 fire); 2. fázis: 2 csontváz idézése, 3 `Tengu tőrcsapdája` (`spike`, 2d6), teleport 4.5 s, bomba 5 s (3 db). Az SPD `FireAbility` (terjedő tűz), `ShockerAbility` (villámblob) és a 8 HP-sávos ugrás + `FadeTraps` nálunk nincs; a `TengusMask` fix drop és a `subClass == NONE` feltétel helyett nálunk mindig maszkot dob (a Gladiátor/Kensai választás a maszk használatakor történik).

### 2.3 15. szint — `DM300` (`actors/mobs/DM300.java`, `Pylon.java`, `levels/CavesBossLevel.java`)

**Alapstatok:** `HP = HT = 300` (STRONGER 400); `EXP = 30`; `defenseSkill = 15`; `damageRoll = NormalIntRange(15, 25)`; `attackSkill = 20`; `drRoll = super + NormalIntRange(0, 10)`; `Property.BOSS`, `INORGANIC`, `LARGE`; immunis: `Sleep`; rezisztens: `Terror`, `Charm`, `Vertigo`, `Cripple`, `Chill`, `Frost`, `Roots`, `Slow`.

**Állapotok:** `pylonsActivated`, `supercharged`, `chargeAnnounced`; `MIN_COOLDOWN = 5`, `MAX_COOLDOWN = 9` (STRONGER 7); `abilityCooldown = NormalIntRange(5, 9)`; `lastAbility` ∈ `{NONE, GAS, ROCKS}`.

**Képességek (`act()`):**
- Ha `paralysed > 0`: csak `super.act()`.
- **Nem `supercharged`**:
  - `turnsSinceLastAbility++` (ha `>= 0`); `canReach` vizsgálat (`adjacent` vagy `Dungeon.findStep(..., openSpace, fieldOfView, true) != -1`).
  - Ha `state != HUNTING` és a hős nem láthatatlan és `canReach` → `beckon(hero.pos)`.
  - Ha `state == HUNTING`:
    - **Nem érhető el a cél** (`!canReach`): ha `turnsSinceLastAbility >= MIN_COOLDOWN` → `ConeAOE(Ballistica(pos, enemy.pos, WONT_STOP), ∞, 30°, STOP_SOLID)`; ha a cél a kúpban van és nem `INORGANIC` → `GAS`; különben ha `enemy.paralysed <= 0` → `ROCKS` (nem stunlockol).
    - **Elérhető és látja** (`fieldOfView[enemy.pos]`): ha `turnsSinceLastAbility > abilityCooldown` → képességválasztás: `NONE` → 50/50 `GAS`/`ROCKS`; `GAS` után `Random.Int(4) == 0 ? GAS : ROCKS` (25% gáz); `ROCKS` után `Random.Int(4) != 0 ? GAS : ROCKS` (75% gáz); `INORGANIC` cél → mindig `ROCKS`. Ha szomszédos, `spend(TICK)`; `turnsSinceLastAbility = 0`; `abilityCooldown = NormalIntRange(5, 9)`.
  - **Gáz (`ventGas`)**: `Ballistica(pos, target.pos, STOP_TARGET)`; `gasMulti = STRONGER ? 2 : 1`; késleltetve `target.cooldown()`-ra: `ToxicGas` 100×`gasMulti` a `collisionPos`-on, 20×`gasMulti` a `subPath(0, dist)` minden celláján; ha `gasVented < 250*gasMulti`, akkor `ceil((250*gasMulti - gasVented)/8)` minden 8 szomszédra.
  - **Kőomlás (`dropRocks`)**: ha szomszédos → `WandOfBlastWave.throwChar(target, trajectory, 2, ...)` (2 csempe lökés), `rockCenter = path[min(dist, 2)]`; ha `fieldOfView[target.pos] && distance == 2` → 1 csempe lökés, `rockCenter = path[min(dist, 1)]`; különben `rockCenter = target.pos`. `safeCell` véletlen szomszéd (nem `pos`, nem szilárd 1/2, nem `PylonEnergy` 1/2). 7×7-es terület a `rockCenter` körül: minden nem szilárd, nem `safeCell` cella, ahol `Random.Int(distance(rockCenter, pos)) == 0` → `rockCells`; `TargetedCell(0xFF0000)`; `FallingRockBuff` `GameMath.gate(TICK, ceil(target.cooldown()), 3*TICK)` késleltetéssel. `FallingRockBuff.affectChar`: `Random.NormalIntRange(6, 12)` (STRONGER 10–20), `Paralysis` 3 (STRONGER 5); DM300 és Pylon immunis.
- **`supercharged`**: `chargeAnnounced` → `yell(supercharged)`; ha a hős nem láthatatlan → `beckon`, `state = HUNTING`, `enemy = hero`; `speed() = super.speed() * 2`.
- **`move()`**: `INACTIVE_TRAP` cellára lépve (ha nem `flying`, `state == HUNTING`, és nincs `PylonEnergy` ott): `Barrier.setShield(30 + (HT - HP)/10)` (pl. 300 HP-nál 30–60 pajzs), `SparkParticle.STATIC`, `LIGHTNING` hang; `travelling` esetén `PixelScene.shake(supercharged ? 3 : 1, 0.25f)`.
- **`getCloser()`**: ha `super.getCloser()` nem sikerült, `supercharged && HUNTING && !rooted && !adjacent`: a 8 szomszédből a legjobb pozíció felé tör; a 9 szomszéd `WALL`/`WALL_DECO` celláit `EMPTY_DECO`-ra töri (kivéve a `gate` környékét és a `diggableArea`-n kívülieket), `WallOfLight.LightWall` törlés, `spend(3)` (STRONGER 2), `PixelScene.shake(5, 1f)`.

**HP-fázisok (`damage()`, `supercharge()`, `loseSupercharge()`):**
- `threshold = HT/3 * (2 - pylonsActivated)` (normál) vagy `HT/4 * (3 - pylonsActivated)` (STRONGER).
- Ha `HP <= threshold && threshold > 0` → `HP = threshold`, `supercharge()`: `supercharged = true`, `activatePylon()`, `pylonsActivated++`, `spend(3)` (STRONGER 2), `yell(charging)`, „invulnerable” státusz, `chargeAnnounced = false`.
- `isInvulnerable()`: `supercharged` (első hívásnál `charging_hint` log).
- `totalPylonsToActivate() = 2` (STRONGER 3).
- `activatePylon()`: a még `NEUTRAL` pylonok közül a hőshöz legközelebbit kihagyja, a többiből véletlent aktivál (`alignment = ENEMY`, `state = HUNTING`); `PylonEnergy` seed 1 minden `INACTIVE_TRAP`/`WATER`/`CUSTOM_DECO` cellára a `mainArena.top-1` sortól.
- `Pylon` (`Property.MINIBOSS`, `BOSS_MINION`, `INORGANIC`, `ELECTRIC`, `IMMOVABLE`, `STATIC`): `HP = 50` (STRONGER 80); inaktívan sebezhetetlen és buff-immunis; aktívan minden körben `shockCells` (2 cella; STRONGER 3) körül villámot szór, `dmg = NormalIntRange(10, 20)` `Electricity`; `targetNeighbor` körbe forog; sebzéskor `dmg >= 15` esetén `dmg = 14 + (int)(sqrt(8*(dmg - 14) + 1) - 1)/2` (15→15, 17→16, 20→17, 24→18, 29→19, 36→20); `die()` → `eliminatePylon()`.
- `eliminatePylon()`: `loseSupercharge()`; ha a maradék pylon > 2 (STRONGER 1) → `PylonEnergy.fullyClear()`.
- `loseSupercharge()`: `supercharged = false`; `turnsSinceLastAbility = min(turnsSinceLastAbility, MIN_COOLDOWN - 3)`; ha `pylonsActivated < total` → `yell(charge_lost)`; különben `yell(pylons_destroyed)`, `BossHealthBar.bleed(true)`, `CAVES_BOSS_FINALE` zene.
- `isAlive()`: `super.isAlive() || pylonsActivated < totalPylonsToActivate()`.
- `PylonEnergy` blob: minden cellán `off = cur`, a vízre azonnal terjed (`off[cell]++`), minden nem `DM300`, nem `flying` karakterre `Random.NormalIntRange(6, 12)` `Electricity` (a hős `bossScores[2] -= 200`); `DM300` immunis.

| Fázis | HP-küszöb (300 HP) | HP-küszöb (400 HP, STRONGER) | Viselkedés |
| --- | --- | --- | --- |
| 1. | `HP > 200` | `HP > 300` | Normál harc, 0 aktív pylon, gáz/kő váltakozva, `Barrier` gyűjtés `INACTIVE_TRAP`-on. |
| 2. | `HP <= 200` → `HP = 200` | `HP <= 300` → `HP = 300` | 1. `supercharge()`: 1. pylon aktív, DM-300 sebezhetetlen, 2× sebesség, falakat tör, `PylonEnergy` a padlón; a pylon kiiktatása → `loseSupercharge()`. |
| 3. | `HP <= 100` → `HP = 100` | `HP <= 200` → `HP = 200` | 2. `supercharge()`: 2. pylon aktív (STRONGER: 2. a 3-ból); a pylon kiiktatása → `loseSupercharge()` → `pylonsActivated == total` → `bleed(true)`, `CAVES_BOSS_FINALE`, sebezhető. |
| 4. | `HP <= 0` | `HP <= 100` → `HP = 100` (3. pylon) | STRONGER: 3. `supercharge()` a 3. pylonnal; annak kiiktatása után sebezhető. `die()`: `MetalShard` 60/30/10% (2/3/4), `LloydsBeacon.upgrade()`, `bossScores[2] += 3000`. |

**Saját játék (`game/bosses/dm300.py`) összevetés:** SBD `DM300` 450 HP, 4 `Crystal` (70 HP, csak az aktív sebezhető, a többi és a mag 0 sebzést kap), 4 fázis a kristályok törésével (1→4), `slam` 4–7 kis kör (1.15 sugár, 2d6+2, 2–5 s stun 6 s lockouttal), `sees_player` kapu. Az SPD `supercharge` (2× sebesség, falrombolás, `Barrier`, `PylonEnergy`, pylon-villámok) nálunk kristályokra és omlásokra van leképezve; a `Pylon` mint önálló miniboss-entitás nálunk nincs (a `pylon` csak dekor-modell a `level.pylons` listán).

### 2.4 20. szint — `DwarfKing` (`actors/mobs/DwarfKing.java`, `levels/CityBossLevel.java`)

**Alapstatok:** `HP = HT = 300` (STRONGER 450); `EXP = 40`; `defenseSkill = 22`; `damageRoll = NormalIntRange(15, 25)`; `attackSkill = 26`; `drRoll = super + NormalIntRange(0, 10)`; `Property.BOSS`, `UNDEAD`.

**Állapotok:** `phase` 1–3; `summonsMade`; `summonCooldown`, `abilityCooldown`; `MIN_COOLDOWN = 10` (STRONGER 8), `MAX_COOLDOWN = 14` (STRONGER 10); `lastAbility` ∈ `{NONE, LINK, TELE}`.

**1. fázis (`act()`):**
- Ha `pos == CityBossLevel.throne` → `throwItems()`.
- `summonCooldown <= 0 && summonSubject(STRONGER ? 2 : 3)` → `summonsMade++`, `summonCooldown += NormalIntRange(MIN, MAX)`; különben `summonCooldown--`.
- Ha `paralysed > 0` → `spend(TICK)`.
- `abilityCooldown <= 0`: `NONE` → 50/50 `LINK`/`TELE`; `LINK` után `Random.Int(8) == 0 ? LINK : TELE` (12,5% LINK); `TELE` után `Random.Int(8) != 0 ? LINK : TELE` (87,5% LINK).
  - **`LINK` (`lifeLinkSubject()`)**: a `getSubjects()` (élő `Ghoul`/`Monk`/`Warlock`/`Golem` szövetségesek) közül a hozzá legtávolabbi, még nem linkelt alany; `LifeLink` 100f mindkét irányban (`object = id()`), `HealthRay`, `yell(lifelink_1/2)`.
  - **`TELE` (`teleportSubject()`)**: a legtávolabbi alanyt az `enemy` mellé teleportálja (`ScrollOfTeleportation.appear`), a királyt pedig az `enemy`-vel ellentétes oldalra (vagy a legtávolabbi szabad szomszédra) tolja (`Pushing`); `yell(teleport_1/2)`.
  - Siker esetén `abilityCooldown += NormalIntRange(MIN, MAX)`, `spend(TICK)`.

**Idézés (`summonSubject`, `Summoning` buff):**
- `summonSubject(delay)`: STRONGER: minden 3. idézés (`summonsMade % 3 == 2`) `DKMonk` vagy `DKWarlock`, minden 9. (`% 9 == 8`) `DKGolem`, egyébként `DKGhoul`; normál: minden 4. (`% 4 == 3`) `DKMonk`/`DKWarlock`, egyébként `DKGhoul`.
- `summonSubject(delay, type)`: `pos = CityBossLevel.getSummoningPos()` (véletlen szabad `PEDESTAL`); ha `-1`, `false`.
- `Summoning.act()`: `delay--`; 0-nál részecske + hang; ha a `pos` foglalt, szabad szomszédra kerül; `Sheep` azon a helyen meghal; ha szabad: `Reflection.newInstance(summon)`, `maxLvl = -2`, `GameScene.add`, `occupyCell`, `HUNTING`; ha `phase == 2` → `KingDamager` buff. Ha mégsem szabad: a rajta lévő karakter `Random.NormalIntRange(20, 40)` sebzést kap, és `phase == 2` esetén a király `HT/12` (STRONGER `HT/18`) sebzést kap `KingDamager`-rel.

**2. fázis (`phase == 2`, `IMMOVABLE`, `DKBarrior` pajzs = `HT`):**
- **STRONGER**: `summonsMade < 6` → 2× `DKGhoul` (`spend(3*TICK)`), `summonsMade += 2`; `shielding() <= 300 && summonsMade < 12` → 2× `DKGhoul` + (`summonsMade == 6` ? `DKMonk` : `DKWarlock`), `summonsMade += 3`; `shielding() <= 150 && summonsMade < 18` → ha `summonsMade == 12`: `DKWarlock`, `DKMonk`, 2× `DKGhoul` (`summonsMade += 4`), különben 2× `DKGolem` (`summonsMade += 2`).
- **Normál**: `summonsMade < 4` → `DKGhoul` (`spend(3*TICK)`); `shielding() <= 200 && summonsMade < 8` → `DKGhoul` (a 7.-nél `DKMonk` vagy `DKWarlock`); `shielding() <= 100 && summonsMade < 12` → `DKWarlock`, `DKMonk`, 2× `DKGhoul` (`summonsMade = 12`).
- `DKBarrior.act()`: `incShield()` minden körben (a pajzs nő).
- `KingDamager.detach()`: a király `HT/12` (STRONGER `HT/18`) sebzést kap.

**3. fázis (`phase == 3`, `IMMOVABLE` levéve):**
- `buffs(Summoning).size() < 4` → `summonSubject(STRONGER ? 2 : 3)` (folyamatos idézés, max. 4 úton lévő idézés).
- `damage()`: `phase == 3 && !(src instanceof Viscosity.DeferedDamage)` → a sebzés `Viscosity.DeferedDamage`-ba kerül (halasztott sebzés, `extend(dmg)`), `sprite.showStatus(deferred)`; a tényleges HP-csökkenés csak a halasztott sebzés lejáratakor történik.
- `preHP > 20 && HP < 20 && isAlive()` → `yell(losing)`.

**HP-fázisok (`damage()`):**
| Fázis | HP-küszöb | Átmenet | Viselkedés |
| --- | --- | --- | --- |
| 1. | `HP > 50` (STRONGER `> 100`) | `HP <= 50` (STRONGER 100) → `HP = 50` (100) | `ScrollOfTeleportation.appear(this, throne)`, `IMMOVABLE`, `phase = 2`, `summonsMade = 0`, `DKBarrior.setShield(HT)`, `Summoning`-ök leválasztása, alanyok `die(null)`, `LifeLink`-ek leválasztása. `damage()` 1. fázisban: `abilityCooldown -= dmgTaken/8f`, `summonCooldown -= dmgTaken/8f` (a sebzés gyorsítja az idézést és a képességeket). |
| 2. | `shielding() > 0` (pajzs = `HT`, azaz 300 / 450) | `shielding() == 0` → `phase = 3` | Sebezhetetlen (`isInvulnerable`: `phase == 2`, kivéve `KingDamager`); idézési hullámok a pajzs 200/100 (STRONGER 300/150) értékeinél; a pajzs minden körben nő. |
| 3. | `HP <= 50` (STRONGER 100) | `HP <= 0` → `die()` | `IMMOVABLE` levéve, `summonsMade = 1` (a 3. idézés monk/warlock), `yell(enraged)`, `BossHealthBar.bleed(true)`, `CITY_BOSS_FINALE`; minden sebzés `Viscosity.DeferedDamage`-ba halasztva; folyamatos idézés (max. 4); 20 HP alatt `yell(losing)`. |

**Egyéb szabályok:** `isAlive() = super.isAlive() || phase != 3`; `isImmune(Doom)` `phase > 1`-ben; `damage()` `bossScores`/badge szempontból: ha a forrás `Dungeon.hero` és nem puszta kéz (`RingOfForce.fightingUnarmed`), vagy `Wand` (kivéve `WandOfLightning`), vagy `ClericSpell` → `qualifiedForBossChallengeBadge = false`. `die()`: `GameScene.bossSlain()`, a trónon lévő heap tárgyai a trón alá kerülnek, `KingsCrown` a trón alá (vagy a helyére), alanyok `die(null)`, `unseal()`, `Degrade` leválasztása a hősről, `LloydsBeacon.upgrade()`, `bossScores[3] += 4000`.

**Saját játék (`game/bosses/dwarf_king.py`) összevetés:** SBD `DwarfKing` 400 HP, 4 fázis (75% / 50% / 25%): 2. fázis 2 `royal_ghoul`, 3. fázis 3 ghoul + `royal_charge` + `necrotic` aura, 4. fázis 4 ghoul + erősebb csapás (2d10+5, 0.9 s), folyamatos ghoul-idézés (limit `4 + phase`). Az SPD `LifeLink`/`teleportSubject` képességek, a pajzsos 2. fázis (`DKBarrior`), a `Viscosity` halasztott sebzés és a `KingDamager` nálunk nincsenek; a `throne` és a 4 `PEDESTAL` dekor szinten megvan, de a talapzatokról történő idézés nálunk a király körüli `spawn_near`.

---

## 3. Yog-Dzewa (`actors/mobs/YogDzewa.java`, `YogFist.java`, `levels/HallsBossLevel.java`)

### 3.1 Alapstatok és felépítés

- `YogDzewa`: `HP = HT = 1000`; `EXP = 50`; `attackSkill = INFINITE_ACCURACY`; `state = HUNTING` (csak hogy a szövetségesek támadhassák); `viewDistance = 12`; `Property.BOSS`, `IMMOVABLE`, `DEMONIC`, `STATIC`; `phase = 0`.
- `abilityCooldown` és `summonCooldown`: `Random.NormalFloat(10, 15)` (a `notice()` állítja be, amikor a `phase` 0 → 1 lesz).
- `fistSummons` (3 ököl, `Random.pushGenerator(Dungeon.seedCurDepth() + 1)`): `BurningFist` vagy `SoiledFist`; `RottingFist` vagy `RustedFist`; `BrightFist` vagy `DarkFist`; majd `Random.shuffle`. `challengeSummons` (STRONGER): a párok másik tagjai (`getPairedFist`), úgy elrendezve, hogy két páros ököl soha ne jöjjön egyszerre.
- `regularSummons`: normál 4 elem (`i >= Statistics.spawnersAlive` → `Larva`, különben `YogRipper`); STRONGER 6 elem (`i >= 4` → `YogRipper`; `i >= spawnersAlive` → `Larva`; különben `i % 2 == 0 ? YogEye : YogScorpio`); `Random.shuffle`.
- `notice()`: `BossHealthBar.assignBoss(this)`, `yell(notice)`, `HALLS_BOSS` zene; ha `phase == 0` → `phase = 1`, cooldownok beállítása.
- `isInvulnerable()`: `phase == 0 || findFist() != null` (amíg bármelyik `YogFist` él, a szem sebezhetetlen).
- `isAlive()`: `super.isAlive() || phase != 5`.
- `updateVisibility(level)`: `viewDistance = 4`; ha `phase > 1 && isAlive()` → `max(4 - (phase - 1), 1)`; `DARKNESS` kihívásnál `min(viewDistance, 2)`; `Light` buff nélkül a hős `viewDistance`-e is ez.

### 3.2 Támadások (`act()`)

- **0. fázis**: ha a hős `viewDistance >= distance(pos, hero.pos)` → `Dungeon.observe()`; ha `heroFOV[pos]` → `notice()`; `spend(TICK)`.
- **Lézer (`targetedCells`)**: ha nem üres és a hős nem `rooted`: minden célcellára `Ballistica(pos, i, WONT_STOP)`, `Beam.DeathRay`, a `path` minden celláján: a nem azonos oldalú karakterek (és `Bee`) `affected`-be; `flamable` cellák `destroy()`; `Invisibility.dispel(this)`; `hit(this, ch, true)` esetén `Random.NormalIntRange(20, 30)` (STRONGER 30–50) `Eye.DeathGaze` sebzés; a hős `bossScores[4] -= 500`; halál esetén `Dungeon.fail(this)`; `targetedCells.clear()`.
- **Lézer célzás (`abilityCooldown <= 0`)**: `beams = 1 + (HT - HP)/400` → 1 (HP 1000–601), 2 (600–201), 3 (200–0). Az első sugár a hős pozíciójára, a többi a hős 8 szomszédjából olyan cellára, amely nem közelebb a Yoghoz, mint a hős. Ha az összes sugár együtt a hős minden járható szomszédját (9 cella) lefedné, az utolsó sugarat eltávolítja. `TargetedCell(0xFF0000)`; `spend(GameMath.gate(TICK, ceil(hero.cooldown()), 3*TICK))`; `hero.interrupt()`; `abilityCooldown += NormalFloat(10, 15) - (phase - 1)`.
- **Idézés (`summonCooldown <= 0`)**: `regularSummons.remove(0)` → `Reflection.newInstance` → vissza a lista végére; `spawnPos` = a Yog 8 szomszédja közül a szabad, a hőstől legtávolabbi (ha nincs, `Sheep`-et öl meg érte); `GameScene.add`, `Pushing`, `beckon(hero.pos)`, `occupyCell`; `summonCooldown += NormalFloat(10, 15) - (phase - 1)`; ha `findFist() != null` → még `+ MIN_SUMMON_CD - (phase - 1)`.
- **Cooldownok**: `summonCooldown--`, `abilityCooldown--`; **5. fázisban**: `abilityCooldown = min(abilityCooldown, 2)`, `summonCooldown = min(summonCooldown, 3)`.

### 3.3 HP-fázisok (`damage()`, `processFistDeath()`)

- `damage()`: `preHP = HP`; `super.damage`; ha `phase == 0 || findFist() != null` → `return`.
- HP-padló: `phase < 4` → `HP = max(HP, HT - 300*phase)`; `phase == 4` → `HP = max(HP, 100)`.
- `dmgTaken = preHP - HP`; ha `> 0`: `abilityCooldown -= dmgTaken/10f`, `summonCooldown -= dmgTaken/10f`.
- Ha `phase < 4 && HP <= HT - 300*phase`: `phase++`; `updateVisibility`; `GLog.n(darkness)`; „invulnerable” státusz; `addFist(fistSummons.remove(0))` (+ STRONGER: `challengeSummons.remove(0)`); `exit()-1`, `exit()`, `exit()+1` `ShadowParticle.UP`; `abilityCooldown = max(abilityCooldown, 5)`, `summonCooldown = max(summonCooldown, 5)`.
- `LockedFloor.addTime(dmgTaken/2f)` (STRONGER `dmgTaken/3f`).
- `processFistDeath()`: ha `phase == 4 && findFist() == null` → `yell(hope)`, `summonCooldown = -15` (azonnali minion-roham), `phase = 5`, `BossHealthBar.bleed(true)`, `HALLS_BOSS_FINALE` zene.
- `addFist(fist)`: `fist.pos = exit()`; majd `targetPos = exit() + width`: normál esetben `targetPos` ha szabad/`Sheep`, különben `targetPos-1`, `targetPos+1`, `targetPos`; STRONGER esetén mindig `targetPos-1` / `targetPos+1` / `targetPos` sorrendben; `Sheep` halál; `GameScene.add(fist, 4)`, `Pushing`, `occupyCell`.

| Fázis | HP-tartomány | Ököl | Láthatóság (`viewDistance`) | Megjegyzés |
| --- | --- | --- | --- | --- |
| 0. | 1000 | — | 12 (szint) | Alvó; `notice()` a hős 4 csempén belül → 1. fázis. |
| 1. | 1000–700 | 1. ököl (`Burning`/`Soiled`/`Rotting`/`Rusted`/`Bright`/`Dark` közül az első) | 4 | A szem sebezhetetlen, amíg az ököl él; a sebzés a 700-as padlóig megy. |
| 2. | 700–400 | 2. ököl | 3 | `HT - 300*2 = 400`. |
| 3. | 400–100 | 3. ököl | 2 | `HT - 300*3 = 100`. |
| 4. | 100 | 4. ököl | 1 | HP-padló 100; az utolsó ököl haláláig. |
| 5. | 100–0 | nincs (az utolsó ököl halála után) | 1 | `summonCooldown = -15` (minion-roham), `abilityCooldown <= 2`, `summonCooldown <= 3`, `HALLS_BOSS_FINALE`; a szem most sebezhető. |

**Halál (`die()`)**: a `Larva`/`YogRipper`/`YogEye`/`YogScorpio` minionok `die(cause)`; `updateVisibility`; `GameScene.bossSlain()`; STRONGER && `Statistics.spawnersAlive == 4` → `validateBossChallengeCompleted()`; `bossScores[4] += 5000 + 1250*Statistics.spawnersAlive`; `Badges.validateTakingTheMick(cause)`; `unseal()`; `super.die(cause)`.

### 3.4 A `YogFist`-ek (`YogFist.java`)

**Közös:** `HP = HT = 300`; `defenseSkill = 20`; `attackSkill = 36`; `damageRoll = NormalIntRange(18, 36)`; `drRoll = super + NormalIntRange(0, 15)`; `EXP = 25`; `maxLvl = -2`; `Property.BOSS`, `DEMONIC`; immunis `Sleep`; `rangedCooldown` 8–12 (`incrementRangedCooldown()`), `canRangedInMelee = true`; `isNearYog()`: `distance(pos, exit() + 3*width) <= 4` → sebezhetetlen (`invuln_warn`); `doAttack()`: szomszédos és (`!canRangedInMelee || rangedCooldown > 0`) → közelharci, különben `zap()` (távoli); `damage()`: `LockedFloor.addTime(dmgTaken/2f)` (STRONGER `/4f`); `die()` → `YogDzewa.processFistDeath()`.

| Ököl | Különleges szabályok |
| --- | --- |
| `BurningFist` | `FIERY`; minden körben a saját és 1.67 (átlag) szomszédos `WATER` cellát `EMPTY`-vé párologtatja; 9 szomszédjára `Fire` 4 térfogatig; `zap()`: ha a cél vizen áll → `EMPTY`, különben `Burning.reignite`; 9 szomszédra `Fire` 4-ig; immunis `Frost`; rezisztens `StormCloud`, `GeyserTrap`. |
| `SoiledFist` | minden körben 1.33 (átlag) `GRASS` → `FURROWED_GRASS`, 9 szomszédjára `GRASS` (ha `canSpreadGrass`: távolabb mint 4 a Yogtól, nem szilárd, nem `FURROWED_GRASS`/`HIGH_GRASS`); `damage()`: `grassCells` (9 szomszéd `FURROWED_GRASS`/`HIGH_GRASS`) → `dmg = round(dmg * (6 - grassCells)/6)`; `Burning` sebzésre immunis; `zap()`: `hit` → `Roots` 3f, 9 szomszédra `GRASS` (1/5 `FURROWED_GRASS`). |
| `RottingFist` | `ACIDIC`; minden körben `ToxicGas` seed 0; vízben `HP += HT/50` (6 HP); `damage()`: ha nem `Bleeding` és nincs `Sickle.HarvestBleedTracker`: `dmg = round(dmg * resist(src))`, `Bleeding.set(dmg*0.6f)` (a sebzés 60%-a vérzésként); `zap()`: `ToxicGas` 100 a célra; `attackProc`: 1/2 `Ooze`; immunis `ToxicGas`. |
| `RustedFist` | `LARGE`, `INORGANIC`; `damageRoll = NormalIntRange(22, 44)`; `damage()`: `Viscosity.DeferedDamage` (halasztott sebzés); `zap()`: `Cripple` 4f. |
| `BrightFist` | `ELECTRIC`; `canRangedInMelee = false`; `incrementRangedCooldown()` üres (nincs távoli cooldown); `zap()`: `hit` → `Random.NormalIntRange(10, 20)` `LightBeam` + `Blindness` `DURATION/2`; `damage()`: `HT/2` átlépésekor `HP = HT/2`, `Blindness` `DURATION*1.5` a hősre, teleport a `heroFOV`-on kívüli, szabad, az `exit()`-ból elérhető cellára, `state = WANDERING`; halálkor `Blindness` `DURATION*3`. |
| `DarkFist` | `canRangedInMelee = false`; `incrementRangedCooldown()` üres; `zap()`: `hit` → `Random.NormalIntRange(10, 20)` `DarkBolt` + `Light.weaken(50)`; `damage()`: `HT/2` átlépésekor `HP = HT/2`, `Light` leválasztása, teleport; halálkor `Light` leválasztása. |

### 3.5 Illeszkedés a Shattered Baldurs' Dungeon megőrzendő Yog-Dzewa szabályaihoz

A saját játék (`game/bosses/yog_dzewa.py`, `game/config.py`) megőrzendő szabályai: `YOG_MODEL_SCALE = 0.65`, `YOG_HITBOX_RADIUS` (illesztett hitbox), `xp = 0`, `final_boss = True`, `max_hp = 1100`, `THRESHOLDS = ((0.75, "earth"), (0.50, "fire"), (0.25, "dark"), (0.15, "hunger"))`, `damage_multiplier() = 0.15` amíg bármely ököl él, a 4 ököl (`FistOfEarth` 240 HP, `FistOfFire` 190 HP, `FistOfDarkness` 200 HP, `FistOfHunger` 260 HP), a lézer 1–3 sugár (`beams = 1 + min(3, phase_index // 2)`), a `TÖLTÉS` telegraph 2.1 s, a `sees_player` (csak látott célra tölt), a `facing` a cél felé fordul (nincs hátrafelé lövés).

| Szempont | SPD 3.3.8 | SBD (megőrzendő) |
| --- | --- | --- |
| HP | 1000 | 1100 |
| Fázisok | 700 / 400 / 100 HP + utolsó ököl halála (0–5) | 75% / 50% / 25% / 15% (1–5) |
| Öklök | 6 fajta (3 pár), fázisonként 1 (+ STRONGER 1 pár) | 4 fajta (Föld, Tűz, Sötétség, Éhség), küszöbönként 1 |
| Sebezhetetlenség | `phase == 0` vagy bármely ököl él | 15% sebzés, amíg bármely ököl él |
| Lézer | 1–3 sugár (`1 + (HT-HP)/400`), 20–30 (STRONGER 30–50) | 1–3 sugár, 4d10+2, 2.1 s telegraph, `necrotic` |
| Minionok | `Larva`, `YogRipper`, `YogEye`, `YogScorpio` (spawnerektől függően) | `yog_spawn` (Éhség Ökle) |
| Láthatóság | 4 → 3 → 2 → 1 | nincs fázisonkénti csökkentés |
| Modell / hitbox / XP | `YogSprite`, `IMMOVABLE` | `scale = 0.65`, `YOG_HITBOX_RADIUS`, `xp = 0` |

---

## 4. Hiányzó boss-termi és csatorna-díszítőelemek (9 elem × 3 variáns = 27 modell)

### 4.1 Mi van meg a saját játékban, és mi hiányzik

A `game/render3d/models.py` és a `game/render3d/decor_props.py` alapján a boss-termekhez már van: `pylon`, `throne`, `skull_pillar`, `pedestal`, `crystal`, `barricade`, `stone_column`, `dwarf_statue`, `bookshelf`/`bookshelf_burning`, `bone_pile`, `hanging_skeleton`, `torch`/`torch_small`, `well`, `carpet` (lapos quad), `dais` (renderer lépcső), `altar` (`pedestal`), valamint a korábbi 7 dekor (`alchemy_pot`, `sewer_pipe`, `stalagmite`, `mine_boulder`, `hanging_cage`, `flaming_brazier`, `ritual_banner`). A `trap_models.py` tartalmazza a `worn_dart`/`poison_dart` csapdákat is.

Az SPD 3.3.8 boss-szintjeihez képest **hiányzó** boss-termi elemek (a `game/core/dungeon_generator.py` `_place_boss_arena()` és a renderer `_append_arena_decor()` alapján):

| # | Hiányzó elem | SPD-forrás | Miért hiányzik nálunk |
| ---: | --- | --- | --- |
| 1 | **Goo-fészek** | `GooBossRoom.GooNest` (4×4/5×5 `CustomTilemap`, `sewer_boss.png`) | A Goo-arenában csak víz és fű van; nincs fészek-modell. |
| 2 | **Csatorna-boss kijárat** | `SewerBossExitRoom.SewerExit` (3×3) + `SewerExitOverhang` (3×2) | Csak általános `stairs_down` van; nincs fedél/állvány. |
| 3 | **Börtön-boss kijárat** | `PrisonBossLevel.ExitVisual` (14×11) + `ExitVisualWalls` (14×22) | Csak általános lépcső; nincs vaskapus/arch. |
| 4 | **Barlangi boss-kapu** | `CavesBossLevel.gate` (5×1 `CUSTOM_DECO`, `ArenaVisuals` 32–44) | A DM-300 arénában nincs kapu-modell (a `gate` csak logikai). |
| 5 | **Pilon-vezeték csomópont** | `CavesBossLevel.ArenaVisuals` (wires 37), `PylonEnergy`, `INACTIVE_TRAP` | A `pylon` modell megvan, de a padlóvezeték/konduit nincs. |
| 6 | **Idéző talapzat** | `CityBossLevel.pedestals[4]` (`PEDESTAL`), `CustomGroundVisuals` 13*8+4 | Csak általános `pedestal` van; a 4 törpe idéző talapzat nem. |
| 7 | **Yog-Dzewa-szentély** | `HallsBossLevel.CenterPieceVisuals` (9×8) + `CenterPieceWalls` (9×9) | A szem modellje megvan, de a központi szentély/oltár nem. |
| 8 | **Amulett-gyertyakör** | `LastLevel.CustomFloor` `CANDLES` 7×7 | A 26. szint gyertyái nincsenek meg modellként. |

### 4.2 A 27 legenerált modell

- **Modul:** `game/render3d/boss_decor_props.py`
- **Katalógus-generátor:** `helper/boss_decor_props_catalog.py`
- **Előnézeti lap:** `docs/boss_decor_props_preview.png` (9 sor × 3 oszlop)
- **Elemenkénti képek:** `docs/boss_decor_props_preview/<elem>.png` (9 db, 1260×553)
- **Részletes katalógus:** `docs/SPD_BOSS_DECOR_PROPS_KATALOGUS.md`
- **API:** `build_boss_decor_prop("<kulcs>")` → `Mesh`, `has_boss_decor_prop()`, `face_count()`, `catalog()`, `BOSS_DECOR_PROP_GROUPS`, `BOSS_DECOR_PROP_INFO`, `min_faces_for()`; a kulcsok `boss_decor_<elem>_v1..v3` formájúak.
- **Face-korlát:** minden boss-termi példány ≥ 200 face, a csatorna-hordó ≥ 250 face (legkisebb 224, legnagyobb 559; a 27 példány összesen 9 555 face).

**Régiódekorok a játékban (2026-12-17):** a `decor_props.py` 7 eleméből a kiválasztott variánsok a `decor_placement.py` `REGION_DECOR_KEYS` tábláján keresztül kerülnek a pályákra: `decor_alchemy_pot_v1` (laboratórium szoba, max 2), `decor_sewer_pipe_v2` (csatorna, max 2), `decor_stalagmite_v2` (barlang, max 3), `decor_mine_boulder_v1` (barlang, max 2), `decor_hanging_cage_v1` (börtön, max 2), `decor_flaming_brazier_v2` (törp város / démoni csarnok / 26. szint, max 2), `decor_ritual_banner_v3` (törp város / démoni csarnok, max 2).
- **9. elem (utólag, felhasználói kérésre):** csatorna-hordó (`sewer_barrel`, SPD `SewerLevel` „Storage barrel” regionális díszlet), 3 variáns, mind ≥ 250 face.

| Elem | v1 | v2 | v3 |
| --- | --- | --- | --- |
| Goo-fészek | `boss_decor_goo_nest_v1` — 393 face | `boss_decor_goo_nest_v2` — 392 face | `boss_decor_goo_nest_v3` — 335 face |
| Csatorna-boss kijárat | `boss_decor_sewer_exit_v1` — 240 face | `boss_decor_sewer_exit_v2` — 269 face | `boss_decor_sewer_exit_v3` — 258 face (a kék víztócsa eltávolítva) |
| Börtön-boss kijárat | `boss_decor_prison_exit_gate_v1` — 316 face | `boss_decor_prison_exit_gate_v2` — 332 face | `boss_decor_prison_exit_gate_v3` — 276 face |
| Barlangi boss-kapu | `boss_decor_cave_gate_v1` — 243 face | `boss_decor_cave_gate_v2` — 329 face | `boss_decor_cave_gate_v3` — 224 face |
| Pilon-vezeték csomópont | `boss_decor_pylon_conduit_v1` — 265 face | `boss_decor_pylon_conduit_v2` — 282 face | `boss_decor_pylon_conduit_v3` — 292 face |
| Idéző talapzat | `boss_decor_summoning_pedestal_v1` — 325 face | `boss_decor_summoning_pedestal_v2` — 385 face | `boss_decor_summoning_pedestal_v3` — 295 face |
| Yog-Dzewa-szentély | `boss_decor_yog_shrine_v1` — 447 face | `boss_decor_yog_shrine_v2` — 521 face | `boss_decor_yog_shrine_v3` — 452 face |
| Amulett-gyertyakör | `boss_decor_candle_cluster_v1` — 444 face | `boss_decor_candle_cluster_v2` — 432 face | `boss_decor_candle_cluster_v3` — 414 face |
| Csatorna-hordó | `boss_decor_sewer_barrel_v1` — 438 face | `boss_decor_sewer_barrel_v2` — 559 face | `boss_decor_sewer_barrel_v3` — 397 face |

A részletes leírás, SPD-forrás és face-érték kulcsonként: `docs/SPD_BOSS_DECOR_PROPS_KATALOGUS.md`.

### 4.3 Kiválasztott variánsok és integráció a játékba

A felhasználó a 8. elem (barlangi boss-kapu) kivételével mindegyiknél kiválasztotta a véglegest; ezek a `decor_placement.py` `BOSS_ROOM_DECOR_KEYS` tábláján és a `place_boss_room_decor()` függvényen keresztül már a játékban vannak (a renderer `_append_arena_decor()` metódusa közvetlenül hívja).

| Elem | Kiválasztott kulcs | Hol jelenik meg a játékban |
| --- | --- | --- |
| Goo-fészek | `boss_decor_goo_nest_v2` | 5. szint, az aréna északi része (arena.y+2 környéke, szabad FLOOR csempe) |
| Csatorna-boss kijárat | `boss_decor_sewer_exit_v3` (kék kör nélkül) | 5. szint, a levezető lépcső melletti szabad FLOOR csempe (a kijárat szélén) |
| Börtön-boss kijárat | `boss_decor_prison_exit_gate_v1` | 10. szint, a levezető lépcső melletti szabad FLOOR csempe (a kijárat szélén) |
| Barlangi boss-kapu | — (nincs kiválasztva, nincs bekötve) | — |
| Pilon-vezeték csomópont | `boss_decor_pylon_conduit_v1` | 15. szint, minden `level.pylons` elem mellett, a pilon és az aréna közepe közötti FLOOR csempén (4 db) |
| Idéző talapzat | `boss_decor_summoning_pedestal_v2` | 20. szint, 4 db a trón körül (cx±4, cy±4) |
| Yog-Dzewa-szentély | `boss_decor_yog_shrine_v2` | 26. szint, az aréna északi része (arena.y+2), koponyaoszloptól és szomszédaitól kihagyva |
| Amulett-gyertyakör | `boss_decor_candle_cluster_v2` | 26. szint, 4 db a lépcső körül (cx±2, cy és cx, cy±2) |
| Csatorna-hordó | `boss_decor_sewer_barrel_v1` **és** `boss_decor_sewer_barrel_v3` (váltakozva) | csatorna-szintek (1–5. szint), szintenként legfeljebb 4 db, fal melletti szabad padlón (ajtó, lépcső, lépcsővel szomszédos csempe, csapda, láda, fáklya kihagyva) |

A boss-termi dekorációk csak statikus `StaticFace`-eket adnak (nem blokkolják a járást, nem módosítanak csempét, nem nyúlnak a csapdákhoz/loot-hoz). A régiódekorok és a csatorna-hordók ezzel szemben szilárd padlódekorok: a `solid_props` listába kerülnek, blokkolják a mozgást és a látást, ezért a hordók a lépcsővel szomszédos csempéket is kihagyják, a trón csempéje pedig loot-elhelyezésnél is foglaltnak számít. Minden elhelyezés csak szabad `FLOOR` csempére kerül, kihagyva a lépcsőket, a trónt, az ajtóval szomszédos csempéket és minden más elfoglalt csempét. Az elhelyezés logikája 2026-12-17-én átkerült a `game/render3d/decor_placement.py` modulba (a renderer közvetlenül hívja a `place_*` függvényeket), és bekerült a 7 régiódekor is (lásd lent). A takarítás utáni szabályokat a `docs/SPD_FEGYVER_ATKATEGORIZALAS_ES_DEKOR_ATHELYEZES.md` 5. szakasza részletezi.

---

## 5. Ellenőrzés

- **Branch:** `feature/spd-boss-rooms-phases-and-decors` (a `feature/spd-decor-props-and-rooms-analysis` branchről váltva; a korábbi módosítások a munkakönyvtárban maradtak).
- **`git commit`:** nem futott; minden új fájl a munkakönyvtárban van.
- **Meglévő jóváhagyott 3D modellfájlok:** `game/render3d/models.py` (pre-existing `M` státusz, a feladat során nem módosult), `game/render3d/decor_props.py`, `trap_models.py`, `creature_models.py` érintetlenek. A kiválasztott dekorok a `game/render3d/decor_placement.py` modulban vannak (`BOSS_ROOM_DECOR_KEYS`, `place_boss_room_decor()`); a `renderer3d.py` `_append_arena_decor()` metódusa közvetlenül hívja a `place_boss_room_decor()`, `place_sewer_barrels()` és `place_region_decors()` függvényeket.
- **Face-ellenőrzés:** `python helper/boss_decor_props_catalog.py` → `models=27 min_faces=224 min_barrel=397 under_limit=[]`.
- **Előnézet:** a `docs/boss_decor_props_preview.png` és a 9 elemenkénti kép kirajzolódik (a képek átnézve, a `sewer_exit_v3` már kék víztócsa nélkül, a 3 hordó elkülönülő).
- **Renderer-ellenőrzés:** seed 42 és 4242, 5/10/15/20/26. szint `_build_static()` → minden szinten megjelennek a kiválasztott dekorok a megfelelő darabszámban (goo_nest 392 + sewer_exit 258; prison_exit_gate 316; pylon_conduit 4×265; summoning_pedestal 4×385; yog_shrine 521 + candle_cluster 4×432 face).
- **Csatorna-hordók:** seed 1, 42, 4242, 777, 1–5. szint `_build_static()` → szintenként 4 hordó, minden szinten v1 és v3 is (váltakozva); a 6. (börtön) szinten 0 db.
