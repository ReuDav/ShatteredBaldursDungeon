# Enemy spawn audit — Depth 4 (sewers, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.29 s, max 0.86 s
- Anomalies / stalls:
  - stuck enemies: 1
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 22.33 (min 22, max 23) | +179.1% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 61.5% | 56.9% |
| Average passages per room | 1.85 | 1.87 |
| Dead-end ratio (0-1 passage) | 38.5% | 43.1% |
| Chasm tile share | 4.86% | 3.53% (SPD depth 4) |
| Chasm connected components (avg) | 20.2 | 3.61 |
| Bridge tiles (avg) | 0.0 | 4.83 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 26.28 | 35.48 | 35.40 | 1.347x (min 1.32, max 1.38) | 17.87 | 3.85 | 14.42 | 3.11 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 6.91 | 10.91 | 10.91 | 1.579x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| crab | 3.17 | 1.71 | 0.23 | 0.23 | 7.26% | 35.34 |
| slime | 3.14 | 1.69 | 0.29 | 0.29 | 9.24% | 34.27 |
| swarm_of_flies | 1.68 | 0.93 | 0.15 | 0.15 | 8.93% | 35.79 |
| gnoll | 1.60 | 0.90 | 0.18 | 0.18 | 11.56% | 35.53 |
| hermit_crab | 0.58 | 0.31 | 0.04 | 0.04 | 7.76% | 34.57 |
| caustic_slime | 0.44 | 0.25 | 0.06 | 0.06 | 13.64% | 35.12 |
| gnoll_exile | 0.30 | 0.17 | 0.04 | 0.04 | 13.33% | 36.37 |

- All types: kill_all kills **5.96**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **9.17%** of the 1.55x target (10.91 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 29.05 | 25.38 | 56.42 | 146.93 |
| Max distance from origin room (tiles) | 4.74 | 5.00 | 10.00 | 14.28 |
| Max room hops from origin room | 0.60 | 1.00 | 1.00 | 4 |

- Tracked enemies: **1291**
- Left origin room: **83.1%**; cross-room excursion (entered another room): **51.2%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **1**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.79 tiles (max 39.73), mean max distance from origin room 2.33 tiles (max 11.40)

![Depth 4 enemy spawn and roaming minimap](minimap_depth_4.png)

## Generator tuning deltas

- Room count: PASS — actual mean 22.33 vs minimum 22 (+179.1%); no delta needed.
- Loot: PASS — measured ratio 1.347x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.579x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 9.17% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 1 stuck flag(s) on depth 4 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
