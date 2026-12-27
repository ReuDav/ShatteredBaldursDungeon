# Enemy spawn audit — Depth 16 (dwarven, standard floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.75 s, max 2.35 s
- Anomalies / stalls:
  - stuck enemies: 1
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 10 | 28 | 28.89 (min 28, max 30) | +188.9% (min +180.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 57.2% | 57.6% |
| Average passages per room | 1.78 | 1.99 |
| Dead-end ratio (0-1 passage) | 42.8% | 42.4% |
| Chasm tile share | 9.74% | 8.70% (SPD depth 16) |
| Chasm connected components (avg) | 34.1 | 2.84 |
| Bridge tiles (avg) | 0.0 | 2.98 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 23.98 | 32.37 | 32.43 | 1.353x (min 1.32, max 1.38) | 11.14 | 4.76 | 17.91 | 3.38 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 15.00 | 23.33 | 23.33 | 1.555x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| ghoul_dwarf | 14.32 | 7.42 | 0.49 | 0.49 | 3.46% | 35.38 |
| dwarf_warlock | 4.54 | 2.38 | 0.24 | 0.24 | 5.40% | 34.41 |
| elemental_shock | 1.29 | 0.67 | 0.06 | 0.06 | 4.65% | 33.47 |
| elemental_fire | 1.12 | 0.61 | 0.09 | 0.09 | 7.59% | 36.00 |
| elemental_frost | 1.08 | 0.58 | 0.04 | 0.04 | 4.17% | 38.99 |
| elemental_chaos | 0.98 | 0.52 | 0.07 | 0.07 | 7.14% | 33.70 |
| dwarf_monk | 0.00 | 0.01 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **12.18**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **4.29%** of the 1.55x target (23.33 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 30.93 | 28.06 | 68.64 | 155.51 |
| Max distance from origin room (tiles) | 5.39 | 5.39 | 10.12 | 18.00 |
| Max room hops from origin room | 0.67 | 1.00 | 2.00 | 4 |

- Tracked enemies: **2535**
- Left origin room: **83.3%**; cross-room excursion (entered another room): **58.8%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **1**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 12.16 tiles (max 74.77), mean max distance from origin room 2.97 tiles (max 12.00)

![Depth 16 enemy spawn and roaming minimap](minimap_depth_16.png)

## Generator tuning deltas

- Room count: PASS — actual mean 28.89 vs minimum 28 (+188.9%); no delta needed.
- Loot: PASS — measured ratio 1.353x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.555x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 4.29% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 1 stuck flag(s) on depth 16 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
