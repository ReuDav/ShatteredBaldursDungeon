# Enemy spawn audit — Depth 10 (prison, boss floor)

- Generated: 2026-12-26 22:21:57
- Room rule: 2.75x baseline (`ceil(baseline * 2.75)`, +175%)
- Loot rule: 1.35x baseline on standard floors; 0 chests / 0 ground loot on boss floors
- Enemy rule: 1.55x baseline non-boss spawns
- Floor 10 hard assertion: Tengu's death must drop exactly one walkable `tengu_mask` (`Tengu maszkja`) ground item; all other boss-floor loot stays at zero
- Probe: `kill_all` every 60 s of simulated real-time (window 60 s, 2 probe window(s) per seed)

## Seed coverage

- Seeds: **100** distinct seed(s) in this matrix (full matrix: 100 distinct seeds per depth)
- Pass / fail: **100 pass / 0 fail**
- Probe windows executed: 200 (respawn seen in 0)
- Generation time: mean 0.01 s, max 0.01 s
- Anomalies / stalls: none
- Respawn placement misses (`respawn_no_spot`): 0; spawn small-floor skips: 0

## Room quantity

| Baseline Rooms | Min Target (+175% / >=2.75x) | Actual Rooms | Actual % Increase | Status |
|---:|---:|---:|---:|---|
| 8 | 22 | 7.00 (min 7, max 7) | -12.5% (min -12.5%) | **N/A — fixed layout invariant (boss/SPD reference/final chamber)** |

> This depth keeps its fixed hand-mirrored layout (boss arena / SPD reference / final chamber). The +175% room-count rule applies to the expandable standard floors; the fixed invariants are preserved.

## Room connectivity and chasm parity

| Metric | SBD measured | SPD 3.3.8 reference |
|---|---:|---:|
| Rooms with 2+ passages (share) | 14.3% | n/a (fixed layout) |
| Average passages per room | 1.29 | n/a |
| Dead-end ratio (0-1 passage) | 85.7% | n/a |
| Chasm tile share | 0.00% | 0.00% (SPD depth 10) |
| Chasm connected components (avg) | 0.0 | 0.00 |
| Bridge tiles (avg) | 0.0 | 0.00 |

> SBD uses open arches and jumpable chasms instead of SPD bridge rooms; bridge tiles are therefore 0 by design. Chasm components count 4-neighbour CHASM tile blobs on the finished floor.

## Loot verification

| Baseline Loot | Target (1.35x / 0 on boss floor) | Actual Loot | Ground items | Chests | Chest loot entries | Bone piles | Status |
|---:|---:|---:|---:|---:|---:|---:|---|
| 0.00 | 0 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | **PASS (hard zero: 0 chests, 0 ground loot)** |

## Enemy verification

| Baseline Enemies | Target (1.55x) | Actual Non-boss Spawns | Boss present | Crystals | Status |
|---:|---:|---:|---:|---:|---|
| 0.00 | N/A (boss floor) | 0.00 | 100/100 | 0.00 | **PASS — boss floor roster (no ordinary 1.55x spawn sweep)** |

### Floor 10 Tengu's Mask hard assertion

| Check | Seeds passed | Observed tile(s) | Status |
|---|---:|---|---|
| Tengu's death drops exactly one walkable `tengu_mask` (`Tengu maszkja`) ground item; 0 other loot/chests | 100/100 | (10, 27) | **PASS** |

## Per-enemy-type initial spawns, kill_all kills and respawns

| Enemy type | Initial spawns (mean/seed) | kill_all kills (mean/probe) | Post-60s respawns (mean/probe) | Respawn rate (enemies/min) | % of type's 1.55x target | Time to first respawn (s) |
|---|---:|---:|---:|---:|---:|---:|
| — (no ordinary enemies on this floor) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00% | n/a |

- All types: kill_all kills **0.00**/probe; respawns **0.00**/probe = **0.00 enemies/min**; **0.00%** of the 1.55x target (0.00 enemies).
- Time to first respawn: n/a (no respawn observed) (0/200 probe windows saw a respawn).
- Extra (non-respawn) spawns after kill_all (summons/minions): 0.

## Roaming metrics

| Metric | Mean | Median | p95 | Max |
|---|---:|---:|---:|---:|
| Path length (tiles) | 0.00 | 0.00 | 0.00 | 0.00 |
| Max distance from origin room (tiles) | 0.00 | 0.00 | 0.00 | 0.00 |
| Max room hops from origin room | 0.00 | 0.00 | 0.00 | 0 |

- Tracked enemies: **0**
- Left origin room: **0.0%**; cross-room excursion (entered another room): **0.0%**
- Stuck enemies (live, unengaged, >= 15 s old, < 0.5 tiles walked; fresh spawns still in their first wander delay, not blocked or frozen): **0**; invalid-tile flags: **0**
- Post-respawn roaming: 0 respawned enemies, mean path 0.00 tiles (max 0.00), mean max distance from origin room 0.00 tiles (max 0.00)

![Depth 10 enemy spawn and roaming minimap](minimap_depth_10.png)

## Generator tuning deltas

- Room count: fixed layout invariant preserved — no room-count delta.
- Loot: boss floor hard override holds (0 chests, 0 ground loot, 0 bone piles); no delta needed.
- Enemies: boss floor keeps boss + fixed roster only (DM-300 crystals, floor 26 demon guards); no ordinary-spawn delta.
- Floor 10 Tengu's Mask: PASS — 100/100 seeds dropped exactly one walkable `tengu_mask` on Tengu's death; no delta needed.
