# Enemy spawn audit — Depth 3 (sewers, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.29 s, max 0.76 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 22.29 (min 22, max 23) | +178.6% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 62.8% | 57.0% |
| Average passages per room | 1.86 | 1.90 |
| Dead-end ratio (0-1 passage) | 37.2% | 43.0% |
| Chasm tile share | 5.66% | 4.69% (SPD depth 3) |
| Chasm connected components (avg) | 21.8 | 3.67 |
| Bridge tiles (avg) | 0.0 | 5.72 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 25.06 | 33.83 | 33.91 | 1.354x (min 1.32, max 1.38) | 11.50 | 6.35 | 19.62 | 2.79 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 6.00 | 9.34 | 9.34 | 1.557x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| gnoll | 3.16 | 1.75 | 0.32 | 0.32 | 10.13% | 35.44 |
| sewer_snake | 1.77 | 0.95 | 0.13 | 0.13 | 7.34% | 35.51 |
| swarm_of_flies | 1.35 | 0.74 | 0.14 | 0.14 | 10.74% | 35.30 |
| rat | 1.12 | 0.62 | 0.15 | 0.15 | 13.84% | 34.32 |
| crab | 1.11 | 0.64 | 0.15 | 0.15 | 13.96% | 35.29 |
| gnoll_exile | 0.53 | 0.29 | 0.06 | 0.06 | 11.32% | 34.30 |
| albino_rat | 0.16 | 0.09 | 0.01 | 0.01 | 6.25% | 40.10 |
| hermit_crab | 0.14 | 0.07 | 0.03 | 0.03 | 17.86% | 32.14 |

- All types: kill_all kills **5.17**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **10.71%** of the 1.55x target (9.34 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 34.86 | 31.02 | 66.74 | 183.77 |
| Max distance from origin room (tiles) | 5.14 | 5.00 | 10.21 | 14.10 |
| Max room hops from origin room | 0.68 | 1.00 | 2.00 | 3 |

- Tracked enemies: **1134**
- Left origin room: **85.2%**; cross-room excursion (entered another room): **58.2%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 13.16 tiles (max 57.77), mean max distance from origin room 2.94 tiles (max 11.00)

![Depth 3 enemy spawn and roaming minimap](minimap_depth_3.png)

## Generator tuning deltas

- Room count: PASS — actual mean 22.29 vs minimum 22 (+178.6%); no delta needed.
- Loot: PASS — measured ratio 1.354x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.557x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 10.71% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
