# Enemy spawn audit — Depth 12 (caves, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 1.06 s, max 2.76 s
- Anomalies / stalls:
  - stuck enemies: 2
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.18 (min 31, max 32) | +183.5% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 57.8% | 53.7% |
| Average passages per room | 1.79 | 1.81 |
| Dead-end ratio (0-1 passage) | 42.2% | 46.3% |
| Chasm tile share | 13.44% | 7.48% (SPD depth 12) |
| Chasm connected components (avg) | 40.7 | 7.99 |
| Bridge tiles (avg) | 0.0 | 6.20 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 29.51 | 39.84 | 39.82 | 1.349x (min 1.32, max 1.38) | 12.28 | 7.13 | 23.45 | 4.09 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 12.84 | 18.59 | 19.86 | 1.547x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| bat | 6.31 | 3.29 | 0.26 | 0.26 | 4.04% | 35.22 |
| gnoll_brute | 4.47 | 2.39 | 0.32 | 0.32 | 7.05% | 35.05 |
| gnoll_shaman | 2.99 | 1.59 | 0.22 | 0.22 | 7.36% | 34.45 |
| cave_spinner | 2.90 | 1.53 | 0.17 | 0.17 | 5.69% | 34.97 |
| piranha | 2.47 | 1.24 | 0.00 | 0.00 | 0.00% | n/a |
| armored_brute | 0.72 | 0.40 | 0.04 | 0.04 | 6.25% | 38.99 |

- All types: kill_all kills **10.43**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **5.38%** of the 1.55x target (18.59 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 31.66 | 27.34 | 91.97 | 206.36 |
| Max distance from origin room (tiles) | 4.78 | 5.00 | 10.00 | 16.00 |
| Max room hops from origin room | 0.62 | 1.00 | 2.00 | 4 |

- Tracked enemies: **2186**
- Left origin room: **74.3%**; cross-room excursion (entered another room): **53.3%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **2**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 12.28 tiles (max 48.13), mean max distance from origin room 3.29 tiles (max 12.00)

![Depth 12 enemy spawn and roaming minimap](minimap_depth_12.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.18 vs minimum 31 (+183.5%); no delta needed.
- Loot: PASS — measured ratio 1.349x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.547x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 5.38% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 2 stuck flag(s) on depth 12 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
