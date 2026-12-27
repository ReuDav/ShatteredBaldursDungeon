# SBD enemy spawn audit — 100-seed, all-depth summary

- Generated: 2026-12-26 22:21:58
- Seeds: **100** (1..100); depths: **26**; runs: **2600**
- Overall 100-seed pass/fail rate: **2600/2600 = 100.00% pass**
- Wall-clock runtime: 369.7 s
- Rules: rooms `>= ceil(baseline * 2.75)` (+175%); loot `1.35x` (0 on boss floors); non-boss enemies `1.55x`; `kill_all` every 60 s simulated, Godmode + infinite Mind Vision.

## Per-depth matrix

| Depth | Zone | Baseline Rooms | Min Target | Actual Rooms | % Increase | 2+ Doors % | Avg Doors | Dead-end % | Chasm % | Chasm comps | Room | Loot Ratio | Loot | Enemy Ratio | Enemy | Respawns/min | % of 1.55x | Cross-room % | Stuck | Invalid | Pass rate | Report |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| 1 | sewers | 8 | 22 | 22.37 | +179.6% | 61.9% | 1.87 | 38.1% | 3.15% | 13.7 | PASS | 1.353x | PASS | 1.55x | PASS | 1.00 | 12.9% | 61.0% | 0 | 0 | 100% | [enemy_spawn_depth_1.md](enemy_spawn_depth_1.md) |
| 2 | sewers | 8 | 22 | 22.31 | +178.9% | 64.7% | 2.05 | 35.3% | 5.35% | 21.6 | PASS | 1.354x | PASS | 1.55x | PASS | 1.00 | 10.8% | 55.4% | 0 | 0 | 100% | [enemy_spawn_depth_2.md](enemy_spawn_depth_2.md) |
| 3 | sewers | 8 | 22 | 22.29 | +178.6% | 62.8% | 1.86 | 37.2% | 5.66% | 21.8 | PASS | 1.354x | PASS | 1.56x | PASS | 1.00 | 10.7% | 58.2% | 0 | 0 | 100% | [enemy_spawn_depth_3.md](enemy_spawn_depth_3.md) |
| 4 | sewers | 8 | 22 | 22.33 | +179.1% | 61.5% | 1.85 | 38.5% | 4.86% | 20.2 | PASS | 1.347x | PASS | 1.58x | PASS | 1.00 | 9.2% | 51.2% | 1 | 0 | 100% | [enemy_spawn_depth_4.md](enemy_spawn_depth_4.md) |
| 5 | sewers | 8 | 22 | 8.00 | +0.0% | 75.0% | 3.38 | 25.0% | 0.00% | 0.0 | N/A (fixed) | 0.000x | PASS (0) | n/a | N/A (boss) | 0.00 | 0.0% | 0.0% | 0 | 0 | 100% | [enemy_spawn_depth_5.md](enemy_spawn_depth_5.md) |
| 6 | prison | 8 | 22 | 23.18 | +189.8% | 47.6% | 1.61 | 52.4% | 8.16% | 23.1 | PASS | 1.349x | PASS | 1.55x | PASS | 1.00 | 8.0% | 34.3% | 1 | 0 | 100% | [enemy_spawn_depth_6.md](enemy_spawn_depth_6.md) |
| 7 | prison | 8 | 22 | 22.43 | +180.4% | 46.5% | 1.57 | 53.5% | 10.41% | 26.7 | PASS | 1.355x | PASS | 1.55x | PASS | 1.00 | 8.1% | 37.2% | 0 | 0 | 100% | [enemy_spawn_depth_7.md](enemy_spawn_depth_7.md) |
| 8 | prison | 8 | 22 | 22.43 | +180.4% | 48.5% | 1.71 | 51.5% | 5.94% | 19.9 | PASS | 1.352x | PASS | 1.55x | PASS | 1.00 | 6.5% | 40.8% | 1 | 0 | 100% | [enemy_spawn_depth_8.md](enemy_spawn_depth_8.md) |
| 9 | prison | 8 | 22 | 22.43 | +180.4% | 45.2% | 1.55 | 54.8% | 9.34% | 25.2 | PASS | 1.352x | PASS | 1.55x | PASS | 1.00 | 6.4% | 41.1% | 0 | 0 | 100% | [enemy_spawn_depth_9.md](enemy_spawn_depth_9.md) |
| 10 | prison | 8 | 22 | 7.00 | -12.5% | 14.3% | 1.29 | 85.7% | 0.00% | 0.0 | N/A (fixed) | 0.000x | PASS (0) | n/a | N/A (boss) | 0.00 | 0.0% | 0.0% | 0 | 0 | 100% | [enemy_spawn_depth_10.md](enemy_spawn_depth_10.md) |
| 11 | caves | 11 | 31 | 31.77 | +188.8% | 56.5% | 1.77 | 43.5% | 9.30% | 35.8 | PASS | 1.350x | PASS | 1.54x | PASS | 1.00 | 5.9% | 61.6% | 2 | 0 | 100% | [enemy_spawn_depth_11.md](enemy_spawn_depth_11.md) |
| 12 | caves | 11 | 31 | 31.18 | +183.5% | 57.8% | 1.79 | 42.2% | 13.44% | 40.7 | PASS | 1.349x | PASS | 1.55x | PASS | 1.00 | 5.4% | 53.3% | 2 | 0 | 100% | [enemy_spawn_depth_12.md](enemy_spawn_depth_12.md) |
| 13 | caves | 11 | 31 | 31.22 | +183.8% | 56.8% | 1.78 | 43.2% | 10.66% | 38.4 | PASS | 1.353x | PASS | 1.55x | PASS | 1.00 | 5.4% | 57.0% | 0 | 0 | 100% | [enemy_spawn_depth_13.md](enemy_spawn_depth_13.md) |
| 14 | caves | 11 | 31 | 31.17 | +183.4% | 56.6% | 1.77 | 43.4% | 9.04% | 33.3 | PASS | 1.351x | PASS | 1.53x | PASS | 1.00 | 5.0% | 58.9% | 0 | 0 | 100% | [enemy_spawn_depth_14.md](enemy_spawn_depth_14.md) |
| 15 | caves | 11 | 31 | 5.00 | -54.5% | 80.0% | 3.40 | 20.0% | 0.00% | 0.0 | N/A (fixed) | 0.000x | PASS (0) | n/a | N/A (boss) | 0.00 | 0.0% | 0.0% | 0 | 0 | 100% | [enemy_spawn_depth_15.md](enemy_spawn_depth_15.md) |
| 16 | dwarven | 10 | 28 | 28.89 | +188.9% | 57.2% | 1.78 | 42.8% | 9.74% | 34.1 | PASS | 1.353x | PASS | 1.56x | PASS | 1.00 | 4.3% | 58.8% | 1 | 0 | 100% | [enemy_spawn_depth_16.md](enemy_spawn_depth_16.md) |
| 17 | dwarven | 10 | 28 | 28.17 | +181.7% | 56.9% | 1.77 | 43.1% | 7.16% | 29.0 | PASS | 1.351x | PASS | 1.55x | PASS | 1.00 | 4.3% | 57.0% | 0 | 0 | 100% | [enemy_spawn_depth_17.md](enemy_spawn_depth_17.md) |
| 18 | dwarven | 10 | 28 | 28.15 | +181.5% | 56.5% | 1.79 | 43.6% | 6.05% | 24.7 | PASS | 1.350x | PASS | 1.56x | PASS | 1.00 | 4.0% | 52.8% | 0 | 0 | 100% | [enemy_spawn_depth_18.md](enemy_spawn_depth_18.md) |
| 19 | dwarven | 10 | 28 | 28.22 | +182.2% | 55.9% | 1.76 | 44.1% | 5.91% | 23.9 | PASS | 1.351x | PASS | 1.57x | PASS | 1.00 | 4.0% | 53.4% | 1 | 0 | 100% | [enemy_spawn_depth_19.md](enemy_spawn_depth_19.md) |
| 20 | dwarven | 10 | 28 | 5.00 | -50.0% | 100.0% | 3.00 | 0.0% | 0.00% | 0.0 | N/A (fixed) | 0.000x | PASS (0) | n/a | N/A (boss) | 0.00 | 0.0% | 97.3% | 0 | 0 | 100% | [enemy_spawn_depth_20.md](enemy_spawn_depth_20.md) |
| 21 | hell | 11 | 31 | 31.82 | +189.3% | 56.9% | 1.81 | 43.1% | 6.94% | 29.4 | PASS | 1.351x | PASS | 1.55x | PASS | 1.00 | 3.8% | 52.8% | 0 | 0 | 100% | [enemy_spawn_depth_21.md](enemy_spawn_depth_21.md) |
| 22 | hell | 11 | 31 | 31.21 | +183.7% | 54.4% | 1.72 | 45.6% | 9.90% | 39.4 | PASS | 1.350x | PASS | 1.56x | PASS | 1.00 | 3.6% | 50.5% | 1 | 0 | 100% | [enemy_spawn_depth_22.md](enemy_spawn_depth_22.md) |
| 23 | hell | 11 | 31 | 31.27 | +184.3% | 53.9% | 1.72 | 46.1% | 11.48% | 41.1 | PASS | 1.352x | PASS | 1.56x | PASS | 1.00 | 3.6% | 48.7% | 1 | 0 | 100% | [enemy_spawn_depth_23.md](enemy_spawn_depth_23.md) |
| 24 | hell | 11 | 31 | 31.25 | +184.1% | 53.2% | 1.70 | 46.8% | 8.78% | 36.9 | PASS | 1.348x | PASS | 1.55x | PASS | 1.00 | 3.2% | 50.7% | 0 | 0 | 100% | [enemy_spawn_depth_24.md](enemy_spawn_depth_24.md) |
| 25 | hell | 11 | 31 | 5.00 | -54.5% | 100.0% | 3.40 | 0.0% | 0.00% | 0.0 | N/A (fixed) | 1.351x | PASS | 1.55x | PASS | 0.98 | 3.2% | 86.0% | 0 | 0 | 100% | [enemy_spawn_depth_25.md](enemy_spawn_depth_25.md) |
| 26 | final | 5 | 6 | 5.00 | +0.0% | 20.0% | 1.60 | 80.0% | 0.00% | 0.0 | N/A (fixed) | 0.000x | PASS (0) | n/a | N/A (boss) | 0.00 | 0.0% | 1.0% | 0 | 0 | 100% | [enemy_spawn_depth_26.md](enemy_spawn_depth_26.md) |

## Top generator anomalies

- **stuck enemies** — 11 occurrence(s)
- **respawn no-spot misses** — 3 occurrence(s)

## Key findings

- Room shortfalls (standard floors, seeds below target): **0**
- Room connectivity (standard floors): **57.7%** of rooms have 2+ passages (SPD 3.3.8 reference 51.9-61.7%); chasm tile share **7.68%**, **27.6** connected components (SPD 2.3-11.2 components; SBD chasms are more fragmented, no bridge tiles).
- Loot band failures (standard floors): **0**
- Floor 10 Tengu's Mask hard assertion: **100/100 seeds PASS** (walkable ground drop, 0 other boss-floor loot)
- Enemy below-budget seeds (standard floors): **0**
- Stuck enemies: **11** (live, unengaged idlers < 0.5 tiles walked after 15+ s; fresh spawns still in their wander delay, not blocked); invalid-tile flags: **0**
- Probe windows without a respawn (non-boss floors): **3** (SPD 50 s cooldown + mobLimit cap; boss floors never respawn).

## Report files

| File | Size (bytes) |
|---|---:|
| [enemy_spawn_depth_1.md](enemy_spawn_depth_1.md) | 4245 |
| [minimap_depth_1.png](minimap_depth_1.png) | 29168 |
| [enemy_spawn_depth_2.md](enemy_spawn_depth_2.md) | 4363 |
| [minimap_depth_2.png](minimap_depth_2.png) | 28975 |
| [enemy_spawn_depth_3.md](enemy_spawn_depth_3.md) | 4544 |
| [minimap_depth_3.png](minimap_depth_3.png) | 32541 |
| [enemy_spawn_depth_4.md](enemy_spawn_depth_4.md) | 4872 |
| [minimap_depth_4.png](minimap_depth_4.png) | 32292 |
| [enemy_spawn_depth_5.md](enemy_spawn_depth_5.md) | 4145 |
| [minimap_depth_5.png](minimap_depth_5.png) | 17254 |
| [enemy_spawn_depth_6.md](enemy_spawn_depth_6.md) | 4755 |
| [minimap_depth_6.png](minimap_depth_6.png) | 33233 |
| [enemy_spawn_depth_7.md](enemy_spawn_depth_7.md) | 4369 |
| [minimap_depth_7.png](minimap_depth_7.png) | 33956 |
| [enemy_spawn_depth_8.md](enemy_spawn_depth_8.md) | 4949 |
| [minimap_depth_8.png](minimap_depth_8.png) | 37594 |
| [enemy_spawn_depth_9.md](enemy_spawn_depth_9.md) | 4562 |
| [minimap_depth_9.png](minimap_depth_9.png) | 35734 |
| [enemy_spawn_depth_10.md](enemy_spawn_depth_10.md) | 4706 |
| [minimap_depth_10.png](minimap_depth_10.png) | 16695 |
| [enemy_spawn_depth_11.md](enemy_spawn_depth_11.md) | 4702 |
| [minimap_depth_11.png](minimap_depth_11.png) | 34737 |
| [enemy_spawn_depth_12.md](enemy_spawn_depth_12.md) | 4820 |
| [minimap_depth_12.png](minimap_depth_12.png) | 37984 |
| [enemy_spawn_depth_13.md](enemy_spawn_depth_13.md) | 4488 |
| [minimap_depth_13.png](minimap_depth_13.png) | 39467 |
| [enemy_spawn_depth_14.md](enemy_spawn_depth_14.md) | 4487 |
| [minimap_depth_14.png](minimap_depth_14.png) | 38172 |
| [enemy_spawn_depth_15.md](enemy_spawn_depth_15.md) | 4162 |
| [minimap_depth_15.png](minimap_depth_15.png) | 17431 |
| [enemy_spawn_depth_16.md](enemy_spawn_depth_16.md) | 4907 |
| [minimap_depth_16.png](minimap_depth_16.png) | 37194 |
| [enemy_spawn_depth_17.md](enemy_spawn_depth_17.md) | 4582 |
| [minimap_depth_17.png](minimap_depth_17.png) | 39925 |
| [enemy_spawn_depth_18.md](enemy_spawn_depth_18.md) | 4691 |
| [minimap_depth_18.png](minimap_depth_18.png) | 40486 |
| [enemy_spawn_depth_19.md](enemy_spawn_depth_19.md) | 5018 |
| [minimap_depth_19.png](minimap_depth_19.png) | 38390 |
| [enemy_spawn_depth_20.md](enemy_spawn_depth_20.md) | 4150 |
| [minimap_depth_20.png](minimap_depth_20.png) | 21395 |
| [enemy_spawn_depth_21.md](enemy_spawn_depth_21.md) | 4359 |
| [minimap_depth_21.png](minimap_depth_21.png) | 39877 |
| [enemy_spawn_depth_22.md](enemy_spawn_depth_22.md) | 4699 |
| [minimap_depth_22.png](minimap_depth_22.png) | 38160 |
| [enemy_spawn_depth_23.md](enemy_spawn_depth_23.md) | 4819 |
| [minimap_depth_23.png](minimap_depth_23.png) | 39405 |
| [enemy_spawn_depth_24.md](enemy_spawn_depth_24.md) | 4487 |
| [minimap_depth_24.png](minimap_depth_24.png) | 41975 |
| [enemy_spawn_depth_25.md](enemy_spawn_depth_25.md) | 4759 |
| [minimap_depth_25.png](minimap_depth_25.png) | 32214 |
| [enemy_spawn_depth_26.md](enemy_spawn_depth_26.md) | 4135 |
| [minimap_depth_26.png](minimap_depth_26.png) | 23802 |
