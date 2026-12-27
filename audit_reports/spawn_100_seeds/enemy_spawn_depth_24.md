# Enemy spawn audit — Depth 24 (hell, standard floor)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.76 s, max 2.17 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.25 (min 31, max 32) | +184.1% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 53.2% | 53.9% |
| Average passages per room | 1.70 | 1.88 |
| Dead-end ratio (0-1 passage) | 46.8% | 46.1% |
| Chasm tile share | 8.78% | 7.85% (SPD depth 24) |
| Chasm connected components (avg) | 36.9 | 11.06 |
| Bridge tiles (avg) | 0.0 | 10.09 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 36.00 | 48.60 | 48.53 | 1.348x (min 1.33, max 1.37) | 13.44 | 8.35 | 29.73 | 5.36 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 20.00 | 31.00 | 31.00 | 1.550x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| scorpio | 12.45 | 5.97 | 0.45 | 0.45 | 3.61% | 35.24 |
| evil_eye | 9.76 | 4.63 | 0.32 | 0.32 | 3.28% | 35.12 |
| succubus | 5.06 | 2.60 | 0.14 | 0.14 | 2.67% | 35.31 |
| acidic_scorpio | 1.98 | 0.95 | 0.06 | 0.06 | 2.78% | 33.77 |
| ripper | 1.62 | 0.83 | 0.04 | 0.04 | 2.47% | 35.12 |
| piranha | 0.13 | 0.07 | 0.00 | 0.00 | 0.00% | n/a |
| blood_demon | 0.00 | 1.62 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **16.66**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **3.23%** of the 1.55x target (31.00 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 303.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 27.55 | 25.85 | 54.54 | 158.89 |
| Max distance from origin room (tiles) | 5.38 | 5.83 | 10.16 | 15.00 |
| Max room hops from origin room | 0.56 | 1.00 | 1.00 | 3 |

- Tracked enemies: **3803**
- Left origin room: **80.8%**; cross-room excursion (entered another room): **50.7%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 12.03 tiles (max 46.17), mean max distance from origin room 3.18 tiles (max 10.00)

![Depth 24 enemy spawn and roaming minimap](minimap_depth_24.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.25 vs minimum 31 (+184.1%); no delta needed.
- Loot: PASS — measured ratio 1.348x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.550x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 3.23% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
