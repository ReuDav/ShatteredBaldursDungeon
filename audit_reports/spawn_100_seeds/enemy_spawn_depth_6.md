# Enemy spawn audit — Depth 6 (prison, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.37 s, max 0.87 s
- Anomalies / stalls:
  - stuck enemies: 1
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 23.18 (min 22, max 24) | +189.8% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 47.6% | 52.3% |
| Average passages per room | 1.61 | 1.86 |
| Dead-end ratio (0-1 passage) | 52.4% | 47.7% |
| Chasm tile share | 8.16% | 7.11% (SPD depth 6) |
| Chasm connected components (avg) | 23.1 | 4.54 |
| Bridge tiles (avg) | 0.0 | 4.30 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 22.73 | 30.69 | 30.68 | 1.349x (min 1.32, max 1.38) | 12.94 | 3.85 | 15.06 | 2.68 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 8.63 | 12.50 | 13.41 | 1.554x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| skeleton | 6.41 | 3.52 | 0.64 | 0.64 | 9.91% | 35.01 |
| piranha | 2.48 | 1.24 | 0.00 | 0.00 | 0.00% | n/a |
| ghoul_warden | 2.15 | 1.17 | 0.19 | 0.19 | 8.84% | 35.12 |
| crazy_thief | 1.91 | 1.02 | 0.12 | 0.12 | 6.54% | 35.72 |
| crazy_bandit | 0.46 | 0.26 | 0.05 | 0.05 | 10.87% | 35.12 |

- All types: kill_all kills **7.21**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **8.00%** of the 1.55x target (12.50 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 31.33 | 27.10 | 94.77 | 151.03 |
| Max distance from origin room (tiles) | 4.07 | 4.12 | 10.00 | 12.74 |
| Max room hops from origin room | 0.37 | 0.00 | 1.00 | 3 |

- Tracked enemies: **1541**
- Left origin room: **65.9%**; cross-room excursion (entered another room): **34.3%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **1**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 12.87 tiles (max 69.26), mean max distance from origin room 3.10 tiles (max 11.00)

![Depth 6 enemy spawn and roaming minimap](minimap_depth_6.png)

## Generator tuning deltas

- Room count: PASS — actual mean 23.18 vs minimum 22 (+189.8%); no delta needed.
- Loot: PASS — measured ratio 1.349x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.554x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 8.00% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 1 stuck flag(s) on depth 6 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
