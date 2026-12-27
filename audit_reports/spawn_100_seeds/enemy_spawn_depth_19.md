# Enemy spawn audit — Depth 19 (dwarven, standard floor)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.62 s, max 1.54 s
- Anomalies / stalls:
  - stuck enemies: 1
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 10 | 28 | 28.22 (min 28, max 29) | +182.2% (min +180.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 55.9% | 56.6% |
| Average passages per room | 1.76 | 1.93 |
| Dead-end ratio (0-1 passage) | 44.1% | 43.4% |
| Chasm tile share | 5.91% | 4.53% (SPD depth 19) |
| Chasm connected components (avg) | 23.9 | 2.31 |
| Bridge tiles (avg) | 0.0 | 1.97 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 27.77 | 37.49 | 37.49 | 1.351x (min 1.33, max 1.38) | 13.17 | 5.39 | 20.30 | 4.02 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 15.83 | 24.82 | 24.83 | 1.569x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| golem | 7.64 | 3.98 | 0.38 | 0.38 | 4.97% | 34.34 |
| dwarf_warlock | 7.14 | 3.67 | 0.21 | 0.21 | 2.94% | 35.12 |
| dwarf_monk | 5.46 | 2.88 | 0.26 | 0.26 | 4.76% | 35.89 |
| senior_monk | 1.38 | 0.71 | 0.03 | 0.03 | 2.17% | 38.44 |
| elemental_fire | 0.97 | 0.49 | 0.02 | 0.02 | 2.06% | 35.12 |
| elemental_chaos | 0.83 | 0.43 | 0.04 | 0.04 | 4.82% | 35.12 |
| elemental_shock | 0.73 | 0.38 | 0.02 | 0.02 | 2.74% | 37.61 |
| elemental_frost | 0.60 | 0.32 | 0.04 | 0.04 | 6.67% | 33.88 |
| piranha | 0.08 | 0.04 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **12.91**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **4.03%** of the 1.55x target (24.82 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 29.61 | 26.37 | 56.15 | 186.93 |
| Max distance from origin room (tiles) | 5.23 | 5.10 | 10.00 | 14.32 |
| Max room hops from origin room | 0.59 | 1.00 | 1.00 | 3 |

- Tracked enemies: **2683**
- Left origin room: **82.8%**; cross-room excursion (entered another room): **53.4%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **1**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.97 tiles (max 42.47), mean max distance from origin room 3.04 tiles (max 10.00)

![Depth 19 enemy spawn and roaming minimap](minimap_depth_19.png)

## Generator tuning deltas

- Room count: PASS — actual mean 28.22 vs minimum 28 (+182.2%); no delta needed.
- Loot: PASS — measured ratio 1.351x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.569x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 4.03% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 1 stuck flag(s) on depth 19 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
