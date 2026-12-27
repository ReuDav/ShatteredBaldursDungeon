# Enemy spawn audit — Depth 7 (prison, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.39 s, max 0.76 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 22.43 (min 22, max 23) | +180.4% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 46.5% | 51.9% |
| Average passages per room | 1.57 | 1.80 |
| Dead-end ratio (0-1 passage) | 53.5% | 48.1% |
| Chasm tile share | 10.41% | 7.90% (SPD depth 7) |
| Chasm connected components (avg) | 26.7 | 4.54 |
| Bridge tiles (avg) | 0.0 | 4.84 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 24.79 | 33.47 | 33.59 | 1.355x (min 1.32, max 1.38) | 12.25 | 4.94 | 18.28 | 3.06 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 8.00 | 12.38 | 12.38 | 1.548x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| skeleton | 6.19 | 3.34 | 0.49 | 0.49 | 8.00% | 35.07 |
| ghoul_warden | 2.10 | 1.15 | 0.17 | 0.17 | 8.33% | 35.55 |
| dm100 | 1.95 | 1.06 | 0.16 | 0.16 | 8.21% | 35.75 |
| crazy_thief | 1.66 | 0.90 | 0.14 | 0.14 | 8.73% | 34.61 |
| crazy_bandit | 0.48 | 0.24 | 0.03 | 0.03 | 5.21% | 32.14 |

- All types: kill_all kills **6.69**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **8.08%** of the 1.55x target (12.38 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 29.96 | 27.86 | 60.02 | 136.44 |
| Max distance from origin room (tiles) | 5.01 | 5.00 | 10.00 | 12.95 |
| Max room hops from origin room | 0.41 | 0.00 | 1.00 | 3 |

- Tracked enemies: **1438**
- Left origin room: **75.8%**; cross-room excursion (entered another room): **37.2%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.74 tiles (max 42.17), mean max distance from origin room 2.63 tiles (max 10.00)

![Depth 7 enemy spawn and roaming minimap](minimap_depth_7.png)

## Generator tuning deltas

- Room count: PASS — actual mean 22.43 vs minimum 22 (+180.4%); no delta needed.
- Loot: PASS — measured ratio 1.355x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.548x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 8.08% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
