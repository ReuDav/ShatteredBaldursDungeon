# Enemy spawn audit — Depth 21 (hell, standard floor)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.69 s, max 1.84 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.82 (min 31, max 33) | +189.3% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 56.9% | 51.9% |
| Average passages per room | 1.81 | 1.83 |
| Dead-end ratio (0-1 passage) | 43.1% | 48.1% |
| Chasm tile share | 6.94% | 6.01% (SPD depth 21) |
| Chasm connected components (avg) | 29.4 | 7.62 |
| Bridge tiles (avg) | 0.0 | 6.14 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 29.01 | 39.16 | 39.16 | 1.351x (min 1.33, max 1.38) | 12.89 | 6.26 | 20.87 | 5.40 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 17.04 | 26.37 | 26.43 | 1.551x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| succubus | 17.15 | 8.90 | 0.66 | 0.66 | 3.85% | 35.05 |
| evil_eye | 9.17 | 4.46 | 0.34 | 0.34 | 3.71% | 35.27 |
| piranha | 0.11 | 0.06 | 0.00 | 0.00 | 0.00% | n/a |
| bat | 0.00 | 0.01 | 0.00 | 0.00 | 0.00% | n/a |
| blood_demon | 0.00 | 1.61 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **15.04**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **3.79%** of the 1.55x target (26.37 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 296.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 28.51 | 26.31 | 56.52 | 161.59 |
| Max distance from origin room (tiles) | 5.35 | 5.83 | 10.00 | 14.45 |
| Max room hops from origin room | 0.60 | 1.00 | 2.00 | 3 |

- Tracked enemies: **3342**
- Left origin room: **83.7%**; cross-room excursion (entered another room): **52.8%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 11.84 tiles (max 44.95), mean max distance from origin room 3.12 tiles (max 13.00)

![Depth 21 enemy spawn and roaming minimap](minimap_depth_21.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.82 vs minimum 31 (+189.3%); no delta needed.
- Loot: PASS — measured ratio 1.351x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.551x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 3.79% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
