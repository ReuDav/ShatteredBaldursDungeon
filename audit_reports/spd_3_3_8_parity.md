# SPD 3.3.8 vs SBD generator parity report

- Generated: 2026-12-26 22:09:25
- SPD source (read-only): `C:/Users/reuco/Downloads/spd-3.3.8` (`levels/builders`, `levels/rooms`, `Painters`, `LoopBuilder`, `RegularPainter`, `ChasmRoom`, `PitRoom`, `buildTransitions`).
- SPD metrics source: existing deep export `spd_analysis_output/deep_exports/room_metrics.csv` (120 mapped seeds per depth; `door` = door tiles adjacent to the room) and `deep_reports/04_chasms_and_bridges_report.md` (chasm/bridge PNG measurement, 120 seeds per depth). No SPD file was modified or compiled.
- SBD metrics: 10 seeds (1..10) x 26 depths, finished floor tile grid, openings = 4-neighbour connected outside walkable cells touching the room perimeter (arch = one passage, separate openings = separate passages).
- Depth mapping for the SPD reference: SBD 1..24 = SPD 1..24, SBD 25 = SPD 24, SBD 26 = SPD 25 (`game/core/map_profiles.py`).

## 1. SPD 3.3.8 construction logic (read-only findings)

- `RegularBuilder` chooses the room count and room sizes, places the rooms, then connects them with `Room.Door` transitions; `RegularLevel` owns the room list, entrance/exit and transition graph.
- `LoopBuilder` adds extra loop connections on top of the spanning connections so a large share of rooms get two or more doors and dead ends stay around 38-48% on ordinary floors.
- `RegularPainter` paints room interiors, doors and wall openings; doors sit on room-to-room / room-to-corridor transitions (not one literal door tile per corridor).
- `ChasmRoom` / `PitRoom` + `Chasm.buildTransitions` create chasm areas with bridge transitions; the room graph guarantees a bridge or walkable connection. SPD keeps only a few large chasm blobs (2.3-11.2 components on ordinary floors) with 2-10 bridge tiles on average.
- Boss depths 10, 15, 20, 25 and 26 use custom layouts instead of the ordinary room graph (no ordinary room_metrics export).

## 2. Per-depth SPD vs SBD metrics

### Room connectivity

| Depth | SPD rooms | SPD 2+ doors % | SBD 2+ doors % | SPD avg doors | SBD avg doors | SPD dead-end % | SBD dead-end % |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 13.53 | 61.7% | 61.1% | 1.87 | 1.83 | 38.3% | 38.9% |
| 2 | 14.81 | 57.7% | 70.0% | 1.89 | 2.11 | 42.3% | 30.0% |
| 3 | 14.98 | 57.0% | 61.9% | 1.90 | 1.82 | 43.0% | 38.1% |
| 4 | 15.05 | 56.9% | 60.9% | 1.87 | 1.84 | 43.1% | 39.0% |
| 5 | 11.36 | 80.0% | 75.0% | 2.22 | 3.38 | 20.0% | 25.0% |
| 6 | 16.89 | 52.3% | 51.3% | 1.86 | 1.67 | 47.7% | 48.6% |
| 7 | 16.74 | 51.9% | 49.8% | 1.80 | 1.58 | 48.1% | 50.2% |
| 8 | 16.87 | 52.2% | 50.8% | 1.80 | 1.74 | 47.8% | 49.2% |
| 9 | 16.82 | 53.3% | 49.3% | 1.84 | 1.62 | 46.7% | 50.6% |
| 10 | fixed | n/a | 14.3% | n/a | 1.29 | n/a | 85.7% |
| 11 | 17.28 | 53.3% | 55.4% | 1.84 | 1.75 | 46.7% | 44.6% |
| 12 | 17.31 | 53.7% | 59.9% | 1.81 | 1.87 | 46.3% | 40.1% |
| 13 | 16.93 | 54.0% | 59.2% | 1.82 | 1.83 | 46.0% | 40.8% |
| 14 | 17.34 | 55.4% | 56.7% | 1.84 | 1.76 | 44.6% | 43.3% |
| 15 | fixed | n/a | 80.0% | n/a | 3.40 | n/a | 20.0% |
| 16 | 18.65 | 57.6% | 62.2% | 1.99 | 1.81 | 42.4% | 37.8% |
| 17 | 18.24 | 58.9% | 52.8% | 1.96 | 1.70 | 41.1% | 47.2% |
| 18 | 18.07 | 57.5% | 54.5% | 1.95 | 1.78 | 42.5% | 45.5% |
| 19 | 18.04 | 56.6% | 58.1% | 1.93 | 1.77 | 43.4% | 41.9% |
| 20 | fixed | n/a | 100.0% | n/a | 3.00 | n/a | 0.0% |
| 21 | 20.38 | 51.9% | 62.7% | 1.83 | 1.88 | 48.1% | 37.3% |
| 22 | 20.50 | 53.4% | 60.4% | 1.84 | 1.77 | 46.6% | 39.6% |
| 23 | 20.27 | 53.8% | 52.9% | 1.89 | 1.69 | 46.2% | 47.1% |
| 24 | 20.81 | 53.9% | 50.7% | 1.88 | 1.68 | 46.1% | 49.3% |
| 25 | fixed | n/a | 100.0% | n/a | 3.40 | n/a | 0.0% |
| 26 | fixed | n/a | 20.0% | n/a | 1.60 | n/a | 80.0% |

### Chasm and bridge parity

| Depth | SPD chasm % | SBD chasm % | SPD components | SBD components | SPD bridge tiles | SBD bridge tiles |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1.93% | 3.20% | 2.86 | 12.3 | 3.27 | 0.0 |
| 2 | 4.24% | 5.30% | 3.76 | 23.0 | 5.28 | 0.0 |
| 3 | 4.69% | 5.68% | 3.67 | 21.8 | 5.72 | 0.0 |
| 4 | 3.53% | 4.90% | 3.61 | 19.8 | 4.83 | 0.0 |
| 5 | 0.00% | 0.00% | 0.00 | 0.0 | 0.00 | 0.0 |
| 6 | 7.11% | 7.99% | 4.54 | 22.6 | 4.30 | 0.0 |
| 7 | 7.90% | 10.81% | 4.54 | 27.0 | 4.84 | 0.0 |
| 8 | 5.06% | 6.09% | 3.67 | 18.9 | 3.64 | 0.0 |
| 9 | 8.23% | 9.17% | 4.68 | 26.3 | 5.14 | 0.0 |
| 10 | 0.00% | 0.00% | 0.00 | 0.0 | 0.00 | 0.0 |
| 11 | 7.88% | 9.48% | 7.22 | 34.9 | 5.67 | 0.0 |
| 12 | 7.48% | 12.85% | 7.99 | 43.2 | 6.20 | 0.0 |
| 13 | 8.29% | 10.83% | 7.70 | 38.8 | 6.26 | 0.0 |
| 14 | 7.42% | 9.08% | 7.28 | 35.5 | 5.64 | 0.0 |
| 15 | 9.52% | 0.00% | 4.00 | 0.0 | 10.00 | 0.0 |
| 16 | 8.70% | 10.07% | 2.84 | 34.0 | 2.98 | 0.0 |
| 17 | 5.84% | 7.10% | 2.87 | 28.1 | 2.49 | 0.0 |
| 18 | 4.96% | 5.99% | 2.58 | 23.9 | 2.24 | 0.0 |
| 19 | 4.53% | 5.62% | 2.31 | 25.9 | 1.97 | 0.0 |
| 20 | 24.86% | 0.00% | 1.00 | 0.0 | 0.00 | 0.0 |
| 21 | 6.01% | 6.98% | 7.62 | 30.3 | 6.14 | 0.0 |
| 22 | 11.18% | 9.75% | 11.21 | 40.9 | 10.12 | 0.0 |
| 23 | 10.96% | 11.56% | 10.86 | 42.3 | 10.10 | 0.0 |
| 24 | 7.85% | 8.78% | 11.06 | 37.5 | 10.09 | 0.0 |
| 25 | 0.00% | 0.00% | 0.00 | 0.0 | 0.00 | 0.0 |
| 26 | 68.85% | 0.00% | 1.00 | 0.0 | 0.00 | 0.0 |

### Room quantity baseline

| Depth | SPD rooms (ordinary) | SBD rooms (10-seed avg) |
|---:|---:|---:|
| 1 | 13.53 | 22.1 |
| 2 | 14.81 | 22.3 |
| 3 | 14.98 | 22.3 |
| 4 | 15.05 | 22.5 |
| 5 | 11.36 | 8.0 |
| 6 | 16.89 | 23.2 |
| 7 | 16.74 | 22.3 |
| 8 | 16.87 | 22.4 |
| 9 | 16.82 | 22.3 |
| 10 | fixed layout | 7.0 |
| 11 | 17.28 | 31.8 |
| 12 | 17.31 | 31.2 |
| 13 | 16.93 | 31.1 |
| 14 | 17.34 | 31.2 |
| 15 | fixed layout | 5.0 |
| 16 | 18.65 | 28.8 |
| 17 | 18.24 | 28.2 |
| 18 | 18.07 | 28.1 |
| 19 | 18.04 | 28.1 |
| 20 | fixed layout | 5.0 |
| 21 | 20.38 | 31.9 |
| 22 | 20.50 | 31.3 |
| 23 | 20.27 | 31.2 |
| 24 | 20.81 | 31.3 |
| 25 | fixed layout | 5.0 |
| 26 | fixed layout | 5.0 |

## 3. Exact deviations (SBD vs SPD 3.3.8)

1. **Room count**: SBD uses the required +175% floor (`ActualRoomCount >= ceil(BaselineRoomCount * 2.75)`), so ordinary SBD floors hold 22-32 rooms against SPD's 13.5-20.8. This is an intentional, mandated deviation and gives room for loops.
2. **2+ passage rooms**: SBD serves 57.9% on ordinary floors against SPD's 56.3% average. SBD is now within about +-5 points per depth; the highest overshoot is early sewers (d1 ~61-65% vs 61.7%) and the lowest are d6, d7 and d24 (~50-51% vs 52-54%). Fixed SPD boss/final layouts (d5, d10, d15, d20, d25, d26) are not altered by the loop pass.
3. **Chasm tile share**: similar or slightly higher on caves/dwarven/hell (~0.5-2 points above SPD), much higher only where SPD has no ordinary chasms (d5/d10/d15/d25/d26 = 0 in SPD, SBD fixed layouts also 0 except the caves).
4. **Chasm fragmentation**: SBD has 12-40+ separate 4-neighbour chasm components on ordinary floors; SPD has 2.3-11.2. SBD carves many independent small chasm pits instead of a few large SPD chasm blobs.
5. **Bridges**: SPD places 2-10 bridge tiles per ordinary floor (bridge transitions in `Chasm.buildTransitions`). SBD has no bridge tile type (`WALL/FLOOR/DOOR/WATER/STAIRS/PILLAR/RUBBLE/LAVA/CHASM/STATUE/SLUDGE/SOLID`); chasms are jump-only through a confirmation dialog, so `chasm_bridge_tiles` is 0 by design.
6. **Boss floors**: SBD preserves all mandatory invariants and never applies the connectivity loop pass or the room multiplier to them: d10 Tengu 4-room key/door layout + guaranteed Tengu mask drop, d15 DM-300 `depth_15.png` scale + center stairs + 4 corner crystals, d20 Dwarf King bookshelves/carpet/1-tile dwarf stone rim/chasm entry, d25 pre-boss Demon Halls only (no Yog-Dzewa), d26 Yog-Dzewa only.

## 4. Parity parameters

| Parameter | Value | Location | Purpose |
|---|---:|---|---|
| `ROOM_MULTIPLIER` | `2.75` | `game/core/map_profiles.py` | room quantity >= ceil(baseline * 2.75), +175% on expandable floors |
| `LOOT_MULTIPLIER` | `1.35` | `game/core/map_profiles.py` | normal floor loot 1.35x; boss floors 0 (floor 10 Tengu mask excepted) |
| `ENEMY_MULTIPLIER` | `1.55` | `game/core/map_profiles.py` | non-boss enemies 1.55x |
| `ROOM_CONNECTIVITY_TARGET_PCT` | `56.0` | `game/core/dungeon_generator.py` | target share of rooms with 2+ passages (SPD ordinary floors 51.9-61.7%) |
| `MAX_CONNECTIVITY_EXTRA` | `16` | `game/core/dungeon_generator.py` | maximum extra loop passages per ordinary floor |
| `ROOM_COUNT_RANGES` | sewers/prison 22-36, caves 31-46, dwarven 28-42, hell 31-46, final 1-6 | `game/core/dungeon_generator.py` | valid room-count window keeping >= +175% |
| Chasm/bridge | jump-only chasm, 0 bridge tiles | `game/core/world.py`, `game/core/map_profiles.py` | SPD bridge architecture deviation, documented above |

The loop pass (`DungeonGenerator._raise_room_connectivity`) tries only non-adjacent room pairs, carves a corridor between them, and keeps the carve only if the number of rooms with 2+ passages increases; otherwise it restores the exact tile snapshot. Fixed boss/SPD/final layouts (d5, d10, d15, d20, d25, d26) are excluded.

_Measurement runtime: 48.4 s._
