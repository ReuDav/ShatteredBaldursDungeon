# Enemy spawn audit — Depth 25 (hell, fixed SPD reference layout)

- Generated: 2026-12-26 22:21:58
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 197)
- Generation time: mean 0.03 s, max 0.10 s
- Anomalies / stalls:
  - respawn no-spot misses: 3
- Respawn placement misses (`respawn_no_spot`): 3; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 11 | 31 | 5.00 (min 5, max 5) | -54.5% (min -54.5%) | **N/A — fixed layout invariant (boss/SPD reference/final chamber)** |

> This depth keeps its fixed hand-mirrored layout (boss arena / SPD reference / final chamber). The +175% room-count rule applies to the expandable standard floors; the fixed invariants are preserved.

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 100.0% | 53.9% |
| Average passages per room | 3.40 | 1.88 |
| Dead-end ratio (0-1 passage) | 0.0% | 46.1% |
| Chasm tile share | 0.00% | 7.85% (SPD depth 24) |
| Chasm connected components (avg) | 0.0 | 11.06 |
| Bridge tiles (avg) | 0.0 | 10.09 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x) | Actual Loot | Ratio | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 11.15 | 15.05 | 15.05 | 1.351x (min 1.30, max 1.40) | 11.07 | 1.00 | 3.98 | 0.00 | **PASS** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Initial Spawns | Ratio | Status |
|---:|---:|---:|---:|---|
| 20.00 | 31.00 | 31.00 | 1.550x | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| scorpio | 12.45 | 6.39 | 0.36 | 0.36 | 2.93% | 34.65 |
| evil_eye | 9.92 | 5.16 | 0.36 | 0.36 | 3.63% | 35.68 |
| succubus | 4.87 | 2.50 | 0.14 | 0.14 | 2.77% | 35.31 |
| acidic_scorpio | 2.30 | 1.20 | 0.09 | 0.09 | 3.70% | 36.00 |
| ripper | 1.46 | 0.74 | 0.04 | 0.04 | 2.74% | 32.64 |

- All types: kill_all kills **15.99**/probe; respawns **0.98**/probe = **0.98 enemies/min**; **3.18%** of the 1.55x target (31.00 enemies).
- Time to first respawn: mean **35.15 s**, median **40.10 s** (197/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 67.18 | 73.07 | 97.59 | 168.98 |
| Max distance from origin room (tiles) | 2.81 | 2.00 | 7.00 | 11.00 |
| Max room hops from origin room | 1.04 | 1.00 | 2.00 | 2 |

- Tracked enemies: **3297**
- Left origin room: **86.0%**; cross-room excursion (entered another room): **86.0%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 197 respawned enemies, mean path 23.44 tiles (max 53.36), mean max distance from origin room 1.86 tiles (max 8.00)

![Depth 25 enemy spawn and roaming minimap](minimap_depth_25.png)

## Generator tuning deltas

- Room count: fixed layout invariant preserved — no room-count delta.
- Loot: PASS — measured ratio 1.351x against the 1.35x target; no delta needed.
- Enemies: PASS — realized ratio 1.550x against the 1.55x target; no delta needed.
- Respawn: 0.98 enemies/min = 3.18% of the 1.55x initial target. The SPD parity rules (50 s respawn cooldown, `mobLimit()` cap 3 + depth%5 + rand(0..2), hero level < boss level + 3) limit replenishment far below the initial density; no gameplay-rule change applied. If a higher refill rate is wanted, raise the respawn cap toward the 1.55x budget or lower the cooldown.
- Respawn: 3 `_respawn_spot` misses (no out-of-FOV tile >= 12 tiles / 2 room hops away at that moment).
