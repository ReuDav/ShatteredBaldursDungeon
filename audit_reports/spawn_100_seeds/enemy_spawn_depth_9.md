# Enemy spawn audit — Depth 9 (prison, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.40 s, max 1.07 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 22.43 (min 22, max 23) | +180.4% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 45.2% | 53.3% |
| Average passages per room | 1.55 | 1.84 |
| Dead-end ratio (0-1 passage) | 54.8% | 46.7% |
| Chasm tile share | 9.34% | 8.23% (SPD depth 9) |
| Chasm connected components (avg) | 25.2 | 4.68 |
| Bridge tiles (avg) | 0.0 | 5.14 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 26.75 | 36.11 | 36.16 | 1.352x (min 1.33, max 1.38) | 12.26 | 6.58 | 20.92 | 2.98 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 10.00 | 15.54 | 15.54 | 1.554x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| dm100 | 3.95 | 2.12 | 0.32 | 0.32 | 7.97% | 34.89 |
| ghoul_warden | 3.93 | 2.05 | 0.18 | 0.18 | 4.58% | 34.85 |
| necromancer | 3.39 | 1.82 | 0.24 | 0.24 | 7.23% | 35.23 |
| skeleton | 1.74 | 0.95 | 0.14 | 0.14 | 8.05% | 35.84 |
| crazy_thief | 1.72 | 0.90 | 0.07 | 0.07 | 4.36% | 35.46 |
| spectral_necromancer | 0.49 | 0.26 | 0.01 | 0.01 | 3.06% | 36.78 |
| crazy_bandit | 0.32 | 0.17 | 0.03 | 0.03 | 9.38% | 33.47 |
| bone_skeleton | 0.00 | 1.82 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **10.09**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **6.44%** of the 1.55x target (15.54 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 49.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 28.14 | 25.98 | 54.58 | 144.93 |
| Max distance from origin room (tiles) | 5.53 | 5.41 | 11.00 | 28.00 |
| Max room hops from origin room | 0.46 | 0.00 | 1.00 | 3 |

- Tracked enemies: **2142**
- Left origin room: **77.3%**; cross-room excursion (entered another room): **41.1%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.74 tiles (max 56.07), mean max distance from origin room 2.58 tiles (max 9.22)

![Depth 9 enemy spawn and roaming minimap](minimap_depth_9.png)

## Generator tuning deltas

- Room count: PASS — actual mean 22.43 vs minimum 22 (+180.4%); no delta needed.
- Loot: PASS — measured ratio 1.352x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.554x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 6.44% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
