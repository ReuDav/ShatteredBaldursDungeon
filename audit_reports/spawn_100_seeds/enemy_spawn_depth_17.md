# Enemy spawn audit — Depth 17 (dwarven, standard floor)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.56 s, max 1.70 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 10 | 28 | 28.17 (min 28, max 29) | +181.7% (min +180.0%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 56.9% | 58.9% |
| Average passages per room | 1.77 | 1.96 |
| Dead-end ratio (0-1 passage) | 43.1% | 41.1% |
| Chasm tile share | 7.16% | 5.84% (SPD depth 17) |
| Chasm connected components (avg) | 29.0 | 2.87 |
| Bridge tiles (avg) | 0.0 | 2.49 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 31.07 | 41.94 | 41.95 | 1.351x (min 1.33, max 1.38) | 19.12 | 4.68 | 18.16 | 4.67 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 15.00 | 23.27 | 23.27 | 1.551x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| dwarf_warlock | 4.65 | 2.45 | 0.22 | 0.22 | 4.73% | 35.80 |
| ghoul_dwarf | 4.49 | 2.35 | 0.19 | 0.19 | 4.23% | 35.39 |
| dwarf_monk | 3.77 | 1.99 | 0.17 | 0.17 | 4.51% | 36.30 |
| elemental_chaos | 2.53 | 1.31 | 0.12 | 0.12 | 4.94% | 33.73 |
| elemental_fire | 2.49 | 1.27 | 0.10 | 0.10 | 3.82% | 33.29 |
| elemental_frost | 2.26 | 1.17 | 0.08 | 0.08 | 3.54% | 34.50 |
| elemental_shock | 2.10 | 1.08 | 0.08 | 0.08 | 3.81% | 34.50 |
| senior_monk | 0.98 | 0.52 | 0.04 | 0.04 | 4.08% | 36.37 |

- All types: kill_all kills **12.13**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **4.30%** of the 1.55x target (23.27 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 31.88 | 28.68 | 68.31 | 147.63 |
| Max distance from origin room (tiles) | 5.45 | 5.83 | 10.05 | 17.82 |
| Max room hops from origin room | 0.65 | 1.00 | 2.00 | 4 |

- Tracked enemies: **2527**
- Left origin room: **83.7%**; cross-room excursion (entered another room): **57.0%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.87 tiles (max 30.57), mean max distance from origin room 3.08 tiles (max 12.00)

![Depth 17 enemy spawn and roaming minimap](minimap_depth_17.png)

## Generator tuning deltas

- Room count: PASS — actual mean 28.17 vs minimum 28 (+181.7%); no delta needed.
- Loot: PASS — measured ratio 1.351x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.551x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 4.30% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
