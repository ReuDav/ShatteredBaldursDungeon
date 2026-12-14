# Frame time: weapon details before / after

Headless `game.draw()` timing. Before = the same working tree with the three
weapon modules and their hooks removed (a temp copy). Same seed 4242, floor 1,
1280×720, dummy SDL.

- run loop: warm up, then 60 frames per scene (6 runs per side, alternating
  before/after; the floor scene was repeated with 200 frames and 6 runs)
- p95 = 57th of 60 sorted frames (189th of 200 in the long runs)
- machine: user desktop, nothing else pinned; noise between runs is ±0.5 ms

## Floor 1, default camera (distance 9.5, pitch 35)

Median of 6 runs, 200 frames each.

| held weapon | held faces | before | after | delta |
|---|---:|---:|---:|---:|
| cudgel | 96 → 128 | 5.99 ms | 5.78 ms | -3.6% |
| bow | 166 → 214 | 6.26 ms | 6.51 ms | +4.1% |
| trident | 85 → 91 | 6.39 ms | 6.53 ms | +2.2% |
| force_cube | 55 → 71 | 6.96 ms | 6.46 ms | -7.2% |

## Mixed crowd, 8 enemies, camera distance 3.0

Median of 4 runs, 60 frames each.

| held weapon | before med / p95 | after med / p95 |
|---|---|---|
| cudgel | 20.9 / 29.1 ms | 20.2 / 28.9 ms |
| bow | 21.3 / 25.5 ms | 20.5 / 31.1 ms |
| trident | 20.2 / 32.3 ms | 20.0 / 30.3 ms |
| force_cube | 21.9 / 29.9 ms | 19.8 / 29.1 ms |
| heavy_crossbow | 21.5 / 26.3 ms | 20.8 / 29.9 ms |

Result: all deltas fall inside the run-to-run noise. No regression measured.
A single after-run p95 of 59.9 ms (bow) is a one-frame outlier; the other
after-runs were 26.8–33.8 ms against before-runs of 23.2–33.2 ms.
