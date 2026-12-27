# Enemy spawn audit — Depth 2 (sewers, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.28 s, max 0.90 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 22.31 (min 22, max 23) | +178.9% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 64.7% | 57.7% |
| Average passages per room | 2.05 | 1.89 |
| Dead-end ratio (0-1 passage) | 35.3% | 42.3% |
| Chasm tile share | 5.35% | 4.24% (SPD depth 2) |
| Chasm connected components (avg) | 21.6 | 3.76 |
| Bridge tiles (avg) | 0.0 | 5.28 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 25.47 | 34.38 | 34.48 | 1.354x (min 1.32, max 1.38) | 13.30 | 5.13 | 17.40 | 3.78 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 6.00 | 9.29 | 9.29 | 1.548x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| rat | 3.58 | 1.98 | 0.39 | 0.39 | 10.89% | 34.87 |
| gnoll | 2.87 | 1.58 | 0.29 | 0.29 | 10.28% | 35.04 |
| sewer_snake | 1.90 | 1.07 | 0.22 | 0.22 | 11.58% | 35.80 |
| gnoll_exile | 0.49 | 0.27 | 0.04 | 0.04 | 9.18% | 35.68 |
| albino_rat | 0.45 | 0.24 | 0.05 | 0.05 | 11.11% | 34.13 |

- All types: kill_all kills **5.14**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **10.76%** of the 1.55x target (9.29 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 35.94 | 31.83 | 79.22 | 179.95 |
| Max distance from origin room (tiles) | 5.09 | 5.00 | 10.00 | 14.16 |
| Max room hops from origin room | 0.64 | 1.00 | 1.00 | 3 |

- Tracked enemies: **1129**
- Left origin room: **84.8%**; cross-room excursion (entered another room): **55.4%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 14.65 tiles (max 36.21), mean max distance from origin room 2.89 tiles (max 11.00)

![Depth 2 enemy spawn and roaming minimap](minimap_depth_2.png)

## Generator tuning deltas

- Room count: PASS — actual mean 22.31 vs minimum 22 (+178.9%); no delta needed.
- Loot: PASS — measured ratio 1.354x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.548x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 10.76% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
