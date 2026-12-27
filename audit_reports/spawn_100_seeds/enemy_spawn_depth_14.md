# Enemy spawn audit — Depth 14 (caves, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.73 s, max 1.75 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.17 (min 31, max 32) | +183.4% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 56.6% | 55.4% |
| Average passages per room | 1.77 | 1.84 |
| Dead-end ratio (0-1 passage) | 43.4% | 44.6% |
| Chasm tile share | 9.04% | 7.42% (SPD depth 14) |
| Chasm connected components (avg) | 33.3 | 7.28 |
| Bridge tiles (avg) | 0.0 | 5.64 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 31.58 | 42.63 | 42.66 | 1.351x (min 1.33, max 1.38) | 12.11 | 7.32 | 24.26 | 6.29 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 13.15 | 20.15 | 20.15 | 1.532x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| gnoll_shaman | 5.36 | 2.81 | 0.26 | 0.26 | 4.85% | 35.12 |
| cave_spinner | 4.79 | 2.53 | 0.24 | 0.24 | 5.01% | 35.75 |
| dm200 | 4.56 | 2.37 | 0.18 | 0.18 | 3.95% | 35.12 |
| bat | 2.48 | 1.29 | 0.12 | 0.12 | 5.04% | 34.53 |
| gnoll_brute | 1.85 | 0.97 | 0.12 | 0.12 | 6.76% | 34.13 |
| dm201 | 0.83 | 0.44 | 0.04 | 0.04 | 5.42% | 35.68 |
| armored_brute | 0.28 | 0.15 | 0.03 | 0.03 | 8.93% | 36.12 |

- All types: kill_all kills **10.57**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **4.96%** of the 1.55x target (20.15 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 31.38 | 27.53 | 64.65 | 169.69 |
| Max distance from origin room (tiles) | 5.45 | 5.83 | 10.05 | 16.00 |
| Max room hops from origin room | 0.70 | 1.00 | 2.00 | 3 |

- Tracked enemies: **2215**
- Left origin room: **86.5%**; cross-room excursion (entered another room): **58.9%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.68 tiles (max 38.39), mean max distance from origin room 3.26 tiles (max 12.00)

![Depth 14 enemy spawn and roaming minimap](minimap_depth_14.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.17 vs minimum 31 (+183.4%); no delta needed.
- Loot: PASS — measured ratio 1.351x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.532x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 4.96% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
