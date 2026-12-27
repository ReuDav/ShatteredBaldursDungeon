# Enemy spawn audit — Depth 23 (hell, standard floor)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 200)
- Generation time: mean 0.74 s, max 2.37 s
- Anomalies / stalls:
  - stuck enemies: 1
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 31.27 (min 31, max 32) | +184.3% (min +181.8%) | **PASS** |

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 53.9% | 53.8% |
| Average passages per room | 1.72 | 1.89 |
| Dead-end ratio (0-1 passage) | 46.1% | 46.2% |
| Chasm tile share | 11.48% | 10.96% (SPD depth 23) |
| Chasm connected components (avg) | 41.1 | 10.86 |
| Bridge tiles (avg) | 0.0 | 10.10 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 29.48 | 39.80 | 39.85 | 1.352x (min 1.33, max 1.38) | 14.77 | 5.62 | 20.52 | 4.56 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 17.93 | 27.91 | 27.93 | 1.558x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| evil_eye | 14.30 | 6.60 | 0.51 | 0.51 | 3.53% | 34.58 |
| succubus | 7.14 | 3.69 | 0.25 | 0.25 | 3.50% | 34.93 |
| scorpio | 5.59 | 2.71 | 0.19 | 0.19 | 3.40% | 36.17 |
| acidic_scorpio | 0.81 | 0.42 | 0.06 | 0.06 | 6.79% | 37.39 |
| piranha | 0.09 | 0.04 | 0.00 | 0.00 | 0.00% | n/a |
| blood_demon | 0.00 | 1.72 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **15.18**/probe; respawns **1.00**/probe = **1.00 enemies/min**; **3.58%** of the 1.55x target (27.91 enemies).
- Time to first respawn: mean **35.12 s**, median **35.12 s** (200/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 301.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 24.82 | 23.45 | 48.64 | 169.42 |
| Max distance from origin room (tiles) | 4.96 | 5.10 | 9.82 | 15.14 |
| Max room hops from origin room | 0.55 | 0.00 | 2.00 | 3 |

- Tracked enemies: **3494**
- Left origin room: **79.9%**; cross-room excursion (entered another room): **48.7%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **1**; invalid-tile flags: **0**
- Post-respawn roaming: 200 respawned enemies, mean path 10.82 tiles (max 46.16), mean max distance from origin room 3.04 tiles (max 11.00)

![Depth 23 enemy spawn and roaming minimap](minimap_depth_23.png)

## Generator tuning deltas

- Room count: PASS — actual mean 31.27 vs minimum 31 (+184.3%); no delta needed.
- Loot: PASS — measured ratio 1.352x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.558x against the 1.55x target; no delta needed.
- Respawn: 1.00 enemies/min = 3.58% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Roaming: 1 stuck flag(s) on depth 23 — live, unengaged enemies with < 0.5 tiles walked after 15+ s. These are freshly respawned/summoned idlers still in their first wander delay (free movement available), not blocked or frozen: the idle wander retarget fix and the tracker death fix are active, so dead/hazard-killed entries are no longer counted; no delta needed.
