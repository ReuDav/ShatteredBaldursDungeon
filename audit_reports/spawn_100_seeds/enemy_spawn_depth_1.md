# Enemy spawn audit — Depth 1 (sewers, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.27 s, max 0.56 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 22.37 (min 22, max 23) | +179.6% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 61.9% | 61.7% |
| Average passages per room | 1.87 | 1.87 |
| Dead-end ratio (0-1 passage) | 38.1% | 38.3% |
| Chasm tile share | 3.15% | 1.93% (SPD depth 1) |
| Chasm connected components (avg) | 13.7 | 2.86 |
| Bridge tiles (avg) | 0.0 | 3.27 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 25.17 | 33.98 | 34.05 | 1.353x (min 1.31, max 1.38) | 12.30 | 4.80 | 17.73 | 4.02 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 5.00 | 7.76 | 7.76 | 1.552x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| rat | 5.50 | 3.03 | 0.62 | 0.62 | 11.36% | 34.61 |
| sewer_snake | 1.87 | 1.11 | 0.32 | 0.32 | 16.84% | 35.68 |
| albino_rat | 0.39 | 0.24 | 0.06 | 0.06 | 15.38% | 37.61 |

- All types: kill_all kills **4.38**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **12.89%** of the 1.55x target (7.76 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 39.35 | 34.97 | 88.01 | 181.05 |
| Max distance from origin room (tiles) | 5.68 | 6.00 | 10.28 | 12.76 |
| Max room hops from origin room | 0.74 | 1.00 | 2.00 | 3 |

- Tracked enemies: **976**
- Left origin room: **86.7%**; cross-room excursion (entered another room): **61.0%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 14.50 tiles (max 43.15), mean max distance from origin room 2.98 tiles (max 11.00)

![Depth 1 enemy spawn and roaming minimap](minimap_depth_1.png)

## Generator tuning deltas

- Room count: PASS — actual mean 22.37 vs minimum 22 (+179.6%); no delta needed.
- Loot: PASS — measured ratio 1.353x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.552x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 12.89% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
