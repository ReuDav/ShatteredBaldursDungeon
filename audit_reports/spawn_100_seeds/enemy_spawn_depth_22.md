# Enemy spawn audit — Depth 22 (hell, standard floor)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.71 s, max 2.45 s
- Anomalies / stalls:
  - stuck enemies: 1
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.21 (min 31, max 32) | +183.7% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 54.4% | 53.4% |
| Average passages per room | 1.72 | 1.84 |
| Dead-end ratio (0-1 passage) | 45.6% | 46.6% |
| Chasm tile share | 9.90% | 11.18% (SPD depth 22) |
| Chasm connected components (avg) | 39.4 | 11.21 |
| Bridge tiles (avg) | 0.0 | 10.12 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 30.73 | 41.49 | 41.48 | 1.350x (min 1.33, max 1.38) | 11.63 | 7.75 | 25.37 | 4.48 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 17.90 | 27.89 | 27.90 | 1.559x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| succubus | 14.08 | 7.26 | 0.48 | 0.48 | 3.44% | 34.77 |
| evil_eye | 13.77 | 6.53 | 0.52 | 0.52 | 3.74% | 35.46 |
| piranha | 0.05 | 0.03 | 0.00 | 0.00 | 0.00% | n/a |
| blood_demon | 0.00 | 1.64 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **15.46**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **3.59%** of the 1.55x target (27.89 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 301.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 25.91 | 24.46 | 51.75 | 150.07 |
| Max distance from origin room (tiles) | 5.17 | 5.39 | 10.00 | 15.57 |
| Max room hops from origin room | 0.57 | 1.00 | 2.00 | 4 |

- Tracked enemies: **3491**
- Left origin room: **81.2%**; cross-room excursion (entered another room): **50.5%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **1**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.83 tiles (max 78.96), mean max distance from origin room 3.38 tiles (max 11.00)

![Depth 22 enemy spawn and roaming minimap](minimap_depth_22.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.21 vs minimum 31 (+183.7%); no delta needed.
- Loot: PASS — measured ratio 1.350x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.559x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 3.59% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 1 stuck flag(s) on depth 22 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
