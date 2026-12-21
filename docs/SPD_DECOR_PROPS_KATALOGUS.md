# Shattered Pixel Dungeon 3.3.8 — hiányzó díszítőelemek voxel 3D modelljei

**Generátor:** `game/render3d/decor_props.py` (új fájl; meglévő 3D modellfájl nem módosult)  
**Előnézet:** `docs/decor_props_preview.png`  
**Elemek:** 7 hiányzó díszítőelem × 3 variáns = 21 modell  
**Face-korlát:** minden példány >= 200 face (legkisebb: 222, legnagyobb: 479)

## Összesítő táblázat

| Elem | Variáns | Kulcs | Face | Vertex | SPD-forrás | Leírás |
| --- | --- | --- | ---: | ---: | --- | --- |
| alkímiai katlan | v1 | `decor_alchemy_pot_v1` | 370 | 394 | Terrain.ALCHEMY (28), FLAT_ALCHEMY_POT, LaboratoryRoom.paint() | Vastag falú vaskatlan kőgyűrűn, zöld főzettel és öt buborékkal. |
| alkímiai katlan | v2 | `decor_alchemy_pot_v2` | 401 | 400 | Terrain.ALCHEMY (28), FLAT_ALCHEMY_POT, LaboratoryRoom.paint() | Fapados rézlepárló hattyúnyakkal, lombikokkal és szelepkerékkel. |
| alkímiai katlan | v3 | `decor_alchemy_pot_v3` | 383 | 413 | Terrain.ALCHEMY (28), FLAT_ALCHEMY_POT, LaboratoryRoom.paint() | Rúnás kőtalapzat sarokoszlopokkal, merőkanállal és izzó rúnákkal. |
| csatornacső | v1 | `decor_sewer_pipe_v1` | 313 | 393 | Terrain.REGION_DECO, SewerPipeRoom, SewerPainter.decorate() | Falból oldalra kiálló cső kifolyó vízsugárral, tócsával és mohával. |
| csatornacső | v2 | `decor_sewer_pipe_v2` | 371 | 499 | Terrain.REGION_DECO, SewerPipeRoom, SewerPainter.decorate() | Falból kiálló cső szelepkerékkel, kőmedencébe folyó vízzel. |
| csatornacső | v3 | `decor_sewer_pipe_v3` | 479 | 672 | Terrain.REGION_DECO, SewerPipeRoom, SewerPainter.decorate() | Két falból kiálló cső kővályúba folyó vízzel, mohával. |
| barlangi cseppkő | v1 | `decor_stalagmite_v1` | 239 | 203 | Terrain.REGION_DECO, CavesFissureRoom, CavesPainter.decorate() | Fő cseppkő három szinten két kísérővel, kőtörmelékkel. |
| barlangi cseppkő | v2 | `decor_stalagmite_v2` | 309 | 261 | Terrain.REGION_DECO, CavesFissureRoom, CavesPainter.decorate() | Hét talpig érő cseppkő a tövükbe ágyazott kristályokkal. |
| barlangi cseppkő | v3 | `decor_stalagmite_v3` | 314 | 288 | Terrain.REGION_DECO, CavesFissureRoom, CavesPainter.decorate() | Lapos kőtalpon álló hat cseppkőből álló csoport. |
| bányakőzet (érces szikla) | v1 | `decor_mine_boulder_v1` | 230 | 232 | Terrain.MINE_BOULDER (36), Terrain.MINE_CRYSTAL (35), MiningLevelPainter | Aranyérces nagykőzet hét különböző aranyércdarabbal. |
| bányakőzet (érces szikla) | v2 | `decor_mine_boulder_v2` | 222 | 230 | Terrain.MINE_BOULDER (36), Terrain.MINE_CRYSTAL (35), MiningLevelPainter | Kristálykibúvásos kőzet kristályokkal és hat aranyércdarabbal. |
| bányakőzet (érces szikla) | v3 | `decor_mine_boulder_v3` | 271 | 278 | Terrain.MINE_BOULDER (36), Terrain.MINE_CRYSTAL (35), MiningLevelPainter | Hasított kőzet ezüst- és hét aranyércdarabbal. |
| lógó ketrec | v1 | `decor_hanging_cage_v1` | 346 | 492 | PrisonBossLevel.addCagesToCells() -> Terrain.REGION_DECO (max. 5 db) | Mennyezeti lemezen lógó ketrec láncon, csontvázzal. |
| lógó ketrec | v2 | `decor_hanging_cage_v2` | 267 | 394 | PrisonBossLevel.addCagesToCells() -> Terrain.REGION_DECO (max. 5 db) | Üres ketrec láncon, lakattal és belül dőlt rúddal. |
| lógó ketrec | v3 | `decor_hanging_cage_v3` | 364 | 544 | PrisonBossLevel.addCagesToCells() -> Terrain.REGION_DECO (max. 5 db) | Széles ketrec láncon, belső függőlánccal és koponyával. |
| tüzes braziér / lángmedence | v1 | `decor_flaming_brazier_v1` | 319 | 287 | Terrain.REGION_DECO_ALT (33/34), Terrain.EMBERS (9), Terrain.PEDESTAL | Háromlábú lángmedence izzó parázson, négy lángnyelvvel. |
| tüzes braziér / lángmedence | v2 | `decor_flaming_brazier_v2` | 297 | 361 | Terrain.REGION_DECO_ALT (33/34), Terrain.EMBERS (9), Terrain.PEDESTAL | Kőtalapzatos tüzes medence négy sarokoszloppal és láncokkal. |
| tüzes braziér / lángmedence | v3 | `decor_flaming_brazier_v3` | 356 | 353 | Terrain.REGION_DECO_ALT (33/34), Terrain.EMBERS (9), Terrain.PEDESTAL | Magas templomi lángállvány széles tállal és öt lángnyelvvel. |
| fali zászló / rítusjelvény | v1 | `decor_ritual_banner_v1` | 278 | 357 | Terrain.WALL_DECO (12), RitualSiteRoom (RitualMarker custom tilemap) | Vörös-arany díszzászló rúdon, bojtokkal és kör jelvénnyel. |
| fali zászló / rítusjelvény | v2 | `decor_ritual_banner_v2` | 258 | 344 | Terrain.WALL_DECO (12), RitualSiteRoom (RitualMarker custom tilemap) | Szakadt, rúnás zászló konzolokkal, foszlányokkal és arany rúnával. |
| fali zászló / rítusjelvény | v3 | `decor_ritual_banner_v3` | 328 | 421 | Terrain.WALL_DECO (12), RitualSiteRoom (RitualMarker custom tilemap) | Hosszú, koponyás hadizászló keresztbe tett csontokkal, V-kivágással. |

## Elemek részletesen

### alkímiai katlan (`alchemy_pot`)

- **Hol van az SPD 3.3.8-ban:** LaboratoryRoom / rejtett labor (minden régió)
- **SPD-forrás:** Terrain.ALCHEMY (28), FLAT_ALCHEMY_POT, LaboratoryRoom.paint()
- **Variánsok:** `decor_alchemy_pot_v1` = 370 face, `decor_alchemy_pot_v2` = 401 face, `decor_alchemy_pot_v3` = 383 face
- **Integráció:** `from game.render3d.decor_props import build_decor_prop; mesh = build_decor_prop("decor_alchemy_pot_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### csatornacső (`sewer_pipe`)

- **Hol van az SPD 3.3.8-ban:** SewerLevel / SewerPipeRoom (csatorna)
- **SPD-forrás:** Terrain.REGION_DECO, SewerPipeRoom, SewerPainter.decorate()
- **Variánsok:** `decor_sewer_pipe_v1` = 313 face, `decor_sewer_pipe_v2` = 371 face, `decor_sewer_pipe_v3` = 479 face
- **Integráció:** `from game.render3d.decor_props import build_decor_prop; mesh = build_decor_prop("decor_sewer_pipe_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### barlangi cseppkő (`stalagmite`)

- **Hol van az SPD 3.3.8-ban:** CavesLevel / CavesFissureRoom (barlang)
- **SPD-forrás:** Terrain.REGION_DECO, CavesFissureRoom, CavesPainter.decorate()
- **Variánsok:** `decor_stalagmite_v1` = 239 face, `decor_stalagmite_v2` = 309 face, `decor_stalagmite_v3` = 314 face
- **Integráció:** `from game.render3d.decor_props import build_decor_prop; mesh = build_decor_prop("decor_stalagmite_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### bányakőzet (érces szikla) (`mine_boulder`)

- **Hol van az SPD 3.3.8-ban:** MiningLevel / Caves (bánya, kovács-küldetés)
- **SPD-forrás:** Terrain.MINE_BOULDER (36), Terrain.MINE_CRYSTAL (35), MiningLevelPainter
- **Variánsok:** `decor_mine_boulder_v1` = 230 face, `decor_mine_boulder_v2` = 222 face, `decor_mine_boulder_v3` = 271 face
- **Integráció:** `from game.render3d.decor_props import build_decor_prop; mesh = build_decor_prop("decor_mine_boulder_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### lógó ketrec (`hanging_cage`)

- **Hol van az SPD 3.3.8-ban:** PrisonBossLevel / Prison (börtön, Tengu-cellák)
- **SPD-forrás:** PrisonBossLevel.addCagesToCells() -> Terrain.REGION_DECO (max. 5 db)
- **Variánsok:** `decor_hanging_cage_v1` = 346 face, `decor_hanging_cage_v2` = 267 face, `decor_hanging_cage_v3` = 364 face
- **Integráció:** `from game.render3d.decor_props import build_decor_prop; mesh = build_decor_prop("decor_hanging_cage_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### tüzes braziér / lángmedence (`flaming_brazier`)

- **Hol van az SPD 3.3.8-ban:** StatuesRoom, RitualRoom, HallsBossLevel
- **SPD-forrás:** Terrain.REGION_DECO_ALT (33/34), Terrain.EMBERS (9), Terrain.PEDESTAL
- **Variánsok:** `decor_flaming_brazier_v1` = 319 face, `decor_flaming_brazier_v2` = 297 face, `decor_flaming_brazier_v3` = 356 face
- **Integráció:** `from game.render3d.decor_props import build_decor_prop; mesh = build_decor_prop("decor_flaming_brazier_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

### fali zászló / rítusjelvény (`ritual_banner`)

- **Hol van az SPD 3.3.8-ban:** CityLevel, HallsLevel, RitualSiteRoom
- **SPD-forrás:** Terrain.WALL_DECO (12), RitualSiteRoom (RitualMarker custom tilemap)
- **Variánsok:** `decor_ritual_banner_v1` = 278 face, `decor_ritual_banner_v2` = 258 face, `decor_ritual_banner_v3` = 328 face
- **Integráció:** `from game.render3d.decor_props import build_decor_prop; mesh = build_decor_prop("decor_ritual_banner_v1")` (a renderer `_append_mesh` hívásához ugyanaz a `Mesh`-formátum, mint a `models.py` modelljeinél)

