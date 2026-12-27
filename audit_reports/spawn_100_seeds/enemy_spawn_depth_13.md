# Enemy spawn audit — Depth 13 (caves, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.77 s, max 1.80 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.22 (min 31, max 32) | +183.8% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 56.8% | 54.0% |
| Average passages per room | 1.78 | 1.82 |
| Dead-end ratio (0-1 passage) | 43.2% | 46.0% |
| Chasm tile share | 10.66% | 8.29% (SPD depth 13) |
| Chasm connected components (avg) | 38.4 | 7.70 |
| Bridge tiles (avg) | 0.0 | 6.26 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 27.91 | 37.68 | 37.76 | 1.353x (min 1.32, max 1.38) | 12.10 | 5.62 | 21.60 | 4.06 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 12.00 | 18.62 | 18.62 | 1.552x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| cave_spinner | 4.58 | 2.42 | 0.21 | 0.21 | 4.59% | 36.55 |
| gnoll_shaman | 4.47 | 2.33 | 0.20 | 0.20 | 4.36% | 34.74 |
| gnoll_brute | 4.03 | 2.17 | 0.30 | 0.30 | 7.57% | 35.04 |
| bat | 2.44 | 1.26 | 0.10 | 0.10 | 4.10% | 34.63 |
| dm200 | 2.16 | 1.12 | 0.10 | 0.10 | 4.86% | 34.41 |
| armored_brute | 0.62 | 0.32 | 0.04 | 0.04 | 5.65% | 31.57 |
| dm201 | 0.32 | 0.19 | 0.05 | 0.05 | 15.62% | 36.12 |

- All types: kill_all kills **9.81**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **5.37%** of the 1.55x target (18.62 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 31.61 | 27.63 | 68.96 | 190.51 |
| Max distance from origin room (tiles) | 5.43 | 5.83 | 10.00 | 15.37 |
| Max room hops from origin room | 0.66 | 1.00 | 2.00 | 3 |

- Tracked enemies: **2062**
- Left origin room: **85.2%**; cross-room excursion (entered another room): **57.0%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 12.02 tiles (max 50.13), mean max distance from origin room 3.26 tiles (max 11.00)

![Depth 13 enemy spawn and roaming minimap](minimap_depth_13.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.22 vs minimum 31 (+183.8%); no delta needed.
- Loot: PASS — measured ratio 1.353x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.552x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 5.37% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
