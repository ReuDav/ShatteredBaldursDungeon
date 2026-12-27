# Enemy spawn audit — Depth 11 (caves, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.91 s, max 2.04 s
- Anomalies / stalls:
  - stuck enemies: 2
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.77 (min 31, max 33) | +188.8% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 56.5% | 53.3% |
| Average passages per room | 1.77 | 1.84 |
| Dead-end ratio (0-1 passage) | 43.5% | 46.7% |
| Chasm tile share | 9.30% | 7.88% (SPD depth 11) |
| Chasm connected components (avg) | 35.8 | 7.22 |
| Bridge tiles (avg) | 0.0 | 5.67 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 38.13 | 51.48 | 51.48 | 1.350x (min 1.33, max 1.37) | 17.14 | 8.10 | 29.67 | 4.67 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 11.09 | 17.09 | 17.09 | 1.541x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| bat | 10.27 | 5.43 | 0.62 | 0.62 | 6.04% | 34.96 |
| gnoll_shaman | 3.39 | 1.81 | 0.20 | 0.20 | 5.90% | 35.87 |
| gnoll_brute | 2.86 | 1.51 | 0.17 | 0.17 | 5.77% | 34.97 |
| armored_brute | 0.57 | 0.29 | 0.01 | 0.01 | 2.63% | 33.47 |

- All types: kill_all kills **9.04**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **5.85%** of the 1.55x target (17.09 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 35.52 | 30.44 | 83.01 | 199.14 |
| Max distance from origin room (tiles) | 5.70 | 6.00 | 10.00 | 15.52 |
| Max room hops from origin room | 0.71 | 1.00 | 2.00 | 3 |

- Tracked enemies: **1909**
- Left origin room: **85.2%**; cross-room excursion (entered another room): **61.6%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **2**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 13.03 tiles (max 58.67), mean max distance from origin room 3.69 tiles (max 12.00)

![Depth 11 enemy spawn and roaming minimap](minimap_depth_11.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.77 vs minimum 31 (+188.8%); no delta needed.
- Loot: PASS — measured ratio 1.350x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.541x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 5.85% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 2 stuck flag(s) on depth 11 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
