# Shattered Pixel Dungeon 3.3.8 — boss-termi és csatorna-díszítőelemek voxel 3D modelljei

**Generátor:** `game/render3d/boss_decor_props.py`  
**Előnézet:** `docs/boss_decor_props_preview.png`  
**Elemek:** 9 díszítőelem × 3 variáns = 27 modell  
**Face-korlát:** minden boss-termi példány >= 200 face, a csatorna-hordó >= 250 face (legkisebb: 224, legnagyobb: 559)

## Összesítő táblázat

| Elem | Variáns | Kulcs | Face | Vertex | SPD-forrás | Leírás |
| --- | --- | --- | ---: | ---: | --- | --- |
| Goo-fészek | v1 | `boss_decor_goo_nest_v1` | 393 | 364 | GooBossRoom.GooNest (CustomTilemap, sewer_boss.png), setupGooNest() | Alacsony nyálkadomb hat bugyborékoló gömbbel, kőperemmel és csontokkal. |
| Goo-fészek | v2 | `boss_decor_goo_nest_v2` | 392 | 382 | GooBossRoom.GooNest (CustomTilemap, sewer_boss.png), setupGooNest() | Kráterszerű fészek nyálkatóval, tíz kőből álló peremmel és négy petével. |
| Goo-fészek | v3 | `boss_decor_goo_nest_v3` | 335 | 301 | GooBossRoom.GooNest (CustomTilemap, sewer_boss.png), setupGooNest() | Magas nyálkadomb központi oszloppal, három csáppal és koponyával. |
| csatorna-boss kijárat | v1 | `boss_decor_sewer_exit_v1` | 240 | 310 | SewerBossExitRoom.SewerExit (3x3) + SewerExitOverhang (3x2), LOCKED_EXIT | Kerek vaskarikás fedél keresztráccsal, nyolc rivettel és állvánnyal. |
| csatorna-boss kijárat | v2 | `boss_decor_sewer_exit_v2` | 269 | 345 | SewerBossExitRoom.SewerExit (3x3) + SewerExitOverhang (3x2), LOCKED_EXIT | Négyzetes rácsfedél zárókerékkel, rivetekkel és kifolyó csővel. |
| csatorna-boss kijárat | v3 | `boss_decor_sewer_exit_v3` | 258 | 345 | SewerBossExitRoom.SewerExit (3x3) + SewerExitOverhang (3x2), LOCKED_EXIT | Boltíves csatornakijárat ráccsal és szelepkerékkel. |
| börtön-boss kijárat | v1 | `boss_decor_prison_exit_gate_v1` | 316 | 378 | PrisonBossLevel.ExitVisual + ExitVisualWalls (prison_exit.png), setMapEnd() | Vaskapus kőpillérekkel, hét hegyes rácsrúddal, zárlemezzel és lánccal. |
| börtön-boss kijárat | v2 | `boss_decor_prison_exit_gate_v2` | 332 | 366 | PrisonBossLevel.ExitVisual + ExitVisualWalls (prison_exit.png), setMapEnd() | Kétszárnyú nehéz kapu vasabroncsokkal, szegélyszögekkel és koponyával. |
| börtön-boss kijárat | v3 | `boss_decor_prison_exit_gate_v3` | 276 | 368 | PrisonBossLevel.ExitVisual + ExitVisualWalls (prison_exit.png), setMapEnd() | Sérült kapu elgörbült rácsrudakkal, omladékkal, lánccal és koponyával. |
| barlangi boss-kapu | v1 | `boss_decor_cave_gate_v1` | 243 | 319 | CavesBossLevel.gate Rect(14,13,19,14), ArenaVisuals gate tiles 32-44 | Ép törpe fémkapu-lemez tíz rivettel, fogaskerékkel és rúnazárral. |
| barlangi boss-kapu | v2 | `boss_decor_cave_gate_v2` | 329 | 428 | CavesBossLevel.gate Rect(14,13,19,14), ArenaVisuals gate tiles 32-44 | Repedt törpe kapu két fogaskerékkel, csővezetékkel és karral. |
| barlangi boss-kapu | v3 | `boss_decor_cave_gate_v3` | 224 | 305 | CavesBossLevel.gate Rect(14,13,19,14), ArenaVisuals gate tiles 32-44 | Letört kapudarab szakadt lemezzel, kiálló vasakkal, omladékkal és fogaskerékkel. |
| pilon-vezeték csomópont | v1 | `boss_decor_pylon_conduit_v1` | 265 | 272 | CavesBossLevel.ArenaVisuals (wires tile 37), PylonEnergy, DM300.move() | Padlóba süllyesztett tekercs-nódus négy kábellel és szigetelőkkel. |
| pilon-vezeték csomópont | v2 | `boss_decor_pylon_conduit_v2` | 282 | 315 | CavesBossLevel.ArenaVisuals (wires tile 37), PylonEnergy, DM300.move() | Elosztódoboz három kábellel, műszerrel, karral és szellőzőkkel. |
| pilon-vezeték csomópont | v3 | `boss_decor_pylon_conduit_v3` | 292 | 305 | CavesBossLevel.ArenaVisuals (wires tile 37), PylonEnergy, DM300.move() | Repedt padlónódus kristálymaggal, négy vezetékkel és bilincsekkel. |
| idézõ talapzat | v1 | `boss_decor_summoning_pedestal_v1` | 325 | 315 | CityBossLevel.pedestals, getSummoningPos(), CustomGroundVisuals (13*8+4) | Kétlépcsős kőtalapzat rúnagyűrűvel, gömbmaggal és négy gyertyával. |
| idézõ talapzat | v2 | `boss_decor_summoning_pedestal_v2` | 385 | 539 | CityBossLevel.pedestals, getSummoningPos(), CustomGroundVisuals (13*8+4) | Törpe faragású talapzat négy koponyával, láncokkal és rúnakoronggal. |
| idézõ talapzat | v3 | `boss_decor_summoning_pedestal_v3` | 295 | 280 | CityBossLevel.pedestals, getSummoningPos(), CustomGroundVisuals (13*8+4) | Obeliszk-talapzat rúnaplakettekkel, csúcsdísszel és négy gyertyával. |
| Yog-Dzewa-szentély | v1 | `boss_decor_yog_shrine_v1` | 447 | 376 | HallsBossLevel.CenterPieceVisuals + CenterPieceWalls (halls_special.png) | Húsos oltárdomb négy csáppal, központi szemmel, bordákkal és gyertyákkal. |
| Yog-Dzewa-szentély | v2 | `boss_decor_yog_shrine_v2` | 521 | 576 | HallsBossLevel.CenterPieceVisuals + CenterPieceWalls (halls_special.png) | Kőszentély csáposzlopokkal, rúnagyűrűvel, szemmel és láncokkal. |
| Yog-Dzewa-szentély | v3 | `boss_decor_yog_shrine_v3` | 452 | 362 | HallsBossLevel.CenterPieceVisuals + CenterPieceWalls (halls_special.png) | Élő hústömeg öt csáppal, fogakkal teli szájjal és szemmel. |
| amulett-gyertyakör | v1 | `boss_decor_candle_cluster_v1` | 444 | 372 | LastLevel.CustomFloor CANDLES, AMULET_POS = 12*WIDTH + MID | Hét különböző magasságú gyertya viasztalpon, viaszcseppekkel. |
| amulett-gyertyakör | v2 | `boss_decor_candle_cluster_v2` | 432 | 395 | LastLevel.CustomFloor CANDLES, AMULET_POS = 12*WIDTH + MID | Háromágú gyertyatartó öt gyertyával, viaszcseppekkel és talpgyűrűvel. |
| amulett-gyertyakör | v3 | `boss_decor_candle_cluster_v3` | 414 | 391 | LastLevel.CustomFloor CANDLES, AMULET_POS = 12*WIDTH + MID | Rituális gyertyakör kőlapon rúnagyűrűvel, koponyával és viasztócsával. |
| csatorna-hordó | v1 | `boss_decor_sewer_barrel_v1` | 438 | 536 | SewerLevel regionális díszlet: levels.sewerlevel.region_deco_name = Storage barrel | Álló raktárhordó dongákkal, három vaspánttal, rivetekkel és csappal. |
| csatorna-hordó | v2 | `boss_decor_sewer_barrel_v2` | 559 | 687 | SewerLevel regionális díszlet: levels.sewerlevel.region_deco_name = Storage barrel | Nyitott hordó félrebillent fedéllel, vaspántokkal, kötéltekerccsel és csappal. |
| csatorna-hordó | v3 | `boss_decor_sewer_barrel_v3` | 397 | 495 | SewerLevel regionális díszlet: levels.sewerlevel.region_deco_name = Storage barrel | Törött, megdőlt hordó kifolyt tócsával, szétszórt dongákkal és pánttal. |

## Elemek részletesen

### Goo-fészek (`goo_nest`)

- **Hol van az SPD 3.3.8-ban:** 5. szint - SewerBossLevel, GooBossRoom (GooNest 4x4/5x5)
- **SPD-forrás:** GooBossRoom.GooNest (CustomTilemap, sewer_boss.png), setupGooNest()
- **Variánsok:** `boss_decor_goo_nest_v1` = 393 face, `boss_decor_goo_nest_v2` = 392 face, `boss_decor_goo_nest_v3` = 335 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_goo_nest_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### csatorna-boss kijárat (`sewer_exit`)

- **Hol van az SPD 3.3.8-ban:** 5. szint - SewerBossLevel, SewerBossExitRoom
- **SPD-forrás:** SewerBossExitRoom.SewerExit (3x3) + SewerExitOverhang (3x2), LOCKED_EXIT
- **Variánsok:** `boss_decor_sewer_exit_v1` = 240 face, `boss_decor_sewer_exit_v2` = 269 face, `boss_decor_sewer_exit_v3` = 258 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_sewer_exit_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### börtön-boss kijárat (`prison_exit_gate`)

- **Hol van az SPD 3.3.8-ban:** 10. szint - PrisonBossLevel (ExitVisual 14x11)
- **SPD-forrás:** PrisonBossLevel.ExitVisual + ExitVisualWalls (prison_exit.png), setMapEnd()
- **Variánsok:** `boss_decor_prison_exit_gate_v1` = 316 face, `boss_decor_prison_exit_gate_v2` = 332 face, `boss_decor_prison_exit_gate_v3` = 276 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_prison_exit_gate_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### barlangi boss-kapu (`cave_gate`)

- **Hol van az SPD 3.3.8-ban:** 15. szint - CavesBossLevel.gate (5x1 CUSTOM_DECO)
- **SPD-forrás:** CavesBossLevel.gate Rect(14,13,19,14), ArenaVisuals gate tiles 32-44
- **Variánsok:** `boss_decor_cave_gate_v1` = 243 face, `boss_decor_cave_gate_v2` = 329 face, `boss_decor_cave_gate_v3` = 224 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_cave_gate_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### pilon-vezeték csomópont (`pylon_conduit`)

- **Hol van az SPD 3.3.8-ban:** 15. szint - CavesBossLevel (INACTIVE_TRAP / PylonEnergy)
- **SPD-forrás:** CavesBossLevel.ArenaVisuals (wires tile 37), PylonEnergy, DM300.move()
- **Variánsok:** `boss_decor_pylon_conduit_v1` = 265 face, `boss_decor_pylon_conduit_v2` = 282 face, `boss_decor_pylon_conduit_v3` = 292 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_pylon_conduit_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### idézõ talapzat (`summoning_pedestal`)

- **Hol van az SPD 3.3.8-ban:** 20. szint - CityBossLevel.pedestals[4] (PEDESTAL)
- **SPD-forrás:** CityBossLevel.pedestals, getSummoningPos(), CustomGroundVisuals (13*8+4)
- **Variánsok:** `boss_decor_summoning_pedestal_v1` = 325 face, `boss_decor_summoning_pedestal_v2` = 385 face, `boss_decor_summoning_pedestal_v3` = 295 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_summoning_pedestal_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### Yog-Dzewa-szentély (`yog_shrine`)

- **Hol van az SPD 3.3.8-ban:** 25. szint - HallsBossLevel (CenterPieceVisuals 9x8)
- **SPD-forrás:** HallsBossLevel.CenterPieceVisuals + CenterPieceWalls (halls_special.png)
- **Variánsok:** `boss_decor_yog_shrine_v1` = 447 face, `boss_decor_yog_shrine_v2` = 521 face, `boss_decor_yog_shrine_v3` = 452 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_yog_shrine_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### amulett-gyertyakör (`candle_cluster`)

- **Hol van az SPD 3.3.8-ban:** 26. szint - LastLevel (CustomFloor, CANDLES 7x7)
- **SPD-forrás:** LastLevel.CustomFloor CANDLES, AMULET_POS = 12*WIDTH + MID
- **Variánsok:** `boss_decor_candle_cluster_v1` = 444 face, `boss_decor_candle_cluster_v2` = 432 face, `boss_decor_candle_cluster_v3` = 414 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_candle_cluster_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### csatorna-hordó (`sewer_barrel`)

- **Hol van az SPD 3.3.8-ban:** Csatorna (sewers) - regionális díszlet (SPD Storage barrel)
- **SPD-forrás:** SewerLevel regionális díszlet: levels.sewerlevel.region_deco_name = Storage barrel
- **Variánsok:** `boss_decor_sewer_barrel_v1` = 438 face, `boss_decor_sewer_barrel_v2` = 559 face, `boss_decor_sewer_barrel_v3` = 397 face
- **Integráció:** `from game.render3d.boss_decor_props import build_boss_decor_prop; mesh = build_boss_decor_prop("boss_decor_sewer_barrel_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

