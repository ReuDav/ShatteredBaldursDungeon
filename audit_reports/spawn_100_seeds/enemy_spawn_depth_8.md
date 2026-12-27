# Enemy spawn audit — Depth 8 (prison, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.33 s, max 0.61 s
- Anomalies / stalls:
  - stuck enemies: 1
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 22.43 (min 22, max 23) | +180.4% (min +175.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 48.5% | 52.2% |
| Average passages per room | 1.71 | 1.80 |
| Dead-end ratio (0-1 passage) | 51.5% | 47.8% |
| Chasm tile share | 5.94% | 5.06% (SPD depth 8) |
| Chasm connected components (avg) | 19.9 | 3.67 |
| Bridge tiles (avg) | 0.0 | 3.64 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 25.78 | 34.80 | 34.84 | 1.352x (min 1.32, max 1.38) | 12.38 | 5.01 | 17.37 | 5.09 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 10.00 | 15.49 | 15.49 | 1.549x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| ghoul_warden | 3.97 | 2.11 | 0.27 | 0.27 | 6.68% | 34.84 |
| skeleton | 3.92 | 2.05 | 0.20 | 0.20 | 5.23% | 34.52 |
| dm100 | 3.64 | 1.97 | 0.25 | 0.25 | 6.87% | 35.92 |
| necromancer | 1.75 | 0.93 | 0.10 | 0.10 | 6.00% | 34.89 |
| crazy_thief | 1.60 | 0.86 | 0.12 | 0.12 | 7.81% | 35.32 |
| crazy_bandit | 0.33 | 0.18 | 0.02 | 0.02 | 6.06% | 37.61 |
| spectral_necromancer | 0.28 | 0.15 | 0.03 | 0.03 | 10.71% | 33.47 |
| bone_skeleton | 0.00 | 0.93 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **9.17**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **6.46%** of the 1.55x target (15.49 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 21.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 29.08 | 26.85 | 54.94 | 172.59 |
| Max distance from origin room (tiles) | 5.47 | 5.66 | 10.91 | 21.00 |
| Max room hops from origin room | 0.44 | 0.00 | 1.00 | 3 |

- Tracked enemies: **1945**
- Left origin room: **80.2%**; cross-room excursion (entered another room): **40.8%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **1**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.79 tiles (max 62.59), mean max distance from origin room 2.68 tiles (max 11.00)

![Depth 8 enemy spawn and roaming minimap](minimap_depth_8.png)

## Generator tuning deltas

- Room count: PASS — actual mean 22.43 vs minimum 22 (+180.4%); no delta needed.
- Loot: PASS — measured ratio 1.352x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.549x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 6.46% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 1 stuck flag(s) on depth 8 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
