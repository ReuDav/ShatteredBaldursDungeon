# Enemy spawn audit — Depth 18 (dwarven, standard floor)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.53 s, max 1.72 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 10 | 28 | 28.15 (min 28, max 29) | +181.5% (min +180.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 56.5% | 57.5% |
| Average passages per room | 1.79 | 1.95 |
| Dead-end ratio (0-1 passage) | 43.6% | 42.5% |
| Chasm tile share | 6.05% | 4.96% (SPD depth 18) |
| Chasm connected components (avg) | 24.7 | 2.58 |
| Bridge tiles (avg) | 0.0 | 2.24 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 35.56 | 48.01 | 47.99 | 1.350x (min 1.33, max 1.37) | 13.34 | 9.28 | 30.82 | 3.83 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 16.36 | 24.88 | 25.55 | 1.562x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| dwarf_warlock | 6.50 | 3.40 | 0.30 | 0.30 | 4.69% | 35.21 |
| dwarf_monk | 5.20 | 2.71 | 0.23 | 0.23 | 4.33% | 34.79 |
| ghoul_dwarf | 3.73 | 1.92 | 0.13 | 0.13 | 3.49% | 33.98 |
| golem | 2.98 | 1.52 | 0.11 | 0.11 | 3.69% | 33.32 |
| piranha | 2.35 | 1.18 | 0.00 | 0.00 | 0.00% | n/a |
| senior_monk | 1.41 | 0.74 | 0.05 | 0.05 | 3.55% | 37.11 |
| elemental_shock | 0.98 | 0.51 | 0.03 | 0.03 | 3.06% | 35.12 |
| elemental_frost | 0.90 | 0.48 | 0.06 | 0.06 | 6.11% | 35.58 |
| elemental_chaos | 0.78 | 0.44 | 0.07 | 0.07 | 8.33% | 37.80 |
| elemental_fire | 0.72 | 0.39 | 0.03 | 0.03 | 4.17% | 38.44 |

- All types: kill_all kills **13.28**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **4.02%** of the 1.55x target (24.88 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 31.16 | 27.61 | 81.24 | 178.37 |
| Max distance from origin room (tiles) | 4.87 | 5.00 | 10.00 | 14.04 |
| Max room hops from origin room | 0.61 | 1.00 | 2.00 | 4 |

- Tracked enemies: **2755**
- Left origin room: **78.0%**; cross-room excursion (entered another room): **52.8%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.88 tiles (max 50.14), mean max distance from origin room 2.72 tiles (max 9.85)

![Depth 18 enemy spawn and roaming minimap](minimap_depth_18.png)

## Generator tuning deltas

- Room count: PASS — actual mean 28.15 vs minimum 28 (+181.5%); no delta needed.
- Loot: PASS — measured ratio 1.350x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.562x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 4.02% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
