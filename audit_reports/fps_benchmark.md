# SBD fullscreen FPS benchmark

> **2026-12-27 update (Dojo 6. lépés):** The table below is historical helper
> data from 2026-12-26 (with the old 4-rack Dojo). The current real exe
> 1920x1080 Dojo measurement is in the section at the end of this file and in
> `audit_reports/fps_benchmark/exe_1920x1080_dojo*.json`. The earlier helper
> 59.72 FPS figure was not a real window measurement; the fixed helper
> (`helper/benchmark_fps.py`, real 1920x1080 window) now matches the real exe
> (about 59.95-60.00 FPS). The real exe before the presentation optimization
> measured 39-43 FPS, and after it measures 59.96-59.99 FPS capped.
>
> Floor 25 was re-measured with the fixed helper in a real 1920x1080 window
> (`real_1920x1080_floor25.json`): **8.69 FPS** capped, 50-60 target **FAIL**.
> Details are in the Floor 25 section at the end of this file.

Date: 2026-12-26 (historical table). Machine: Windows, AMD Radeon (TM) Graphics, physical display
1920x1080 (Windows scaling 125%). Python 3.13.14, pygame 2.6.1, SDL 2.28.4.

Tool (historical 2026-12-26 runs): `helper/benchmark_fps.py` with
`clock.tick(60)` → handle events → update → draw → present → display flip.
The warmup is 60 frames. The capped pass is 180 frames (the game's real 60 FPS
limit). The uncapped pass is 90 frames with no 60 FPS sleep, to show raw
headroom. Raw results are in `audit_reports/fps_benchmark/*.json`.
The fixed 2026-12-27 helper uses `FramePacer(60)` and sets the real display mode
after Game creation; see the current sections at the end of this file.

## Results

| Display | Scene | Capped FPS | Frame time mean / p95 / max | Draw ms | Update ms | Present ms | Uncapped FPS | 50–60 target |
|---|---|---:|---|---:|---:|---:|---:|---|
| 1920x1080 true fullscreen | Floor 25 dense (5 rooms, 31 enemies, 21 in the camera room) | **9.83** | 101.7 / 116.8 / 125.6 ms | 95.9 | 0.98 | 3.90 | 9.64 | **FAIL** |
| 1920x1080 true fullscreen | Dojo (3 dummies, 4 racks, demo hits) | **24.03** | 41.6 / 44.1 / 46.5 ms | 36.5 | 0.21 | 3.97 | 23.56 | **FAIL** |
| 3840x2160 surface (not true fullscreen*) | Floor 25 dense (same seed/scene) | **8.47** | 118.0 / 170.7 / 197.2 ms | 116.4 | 1.07 | 0.38 | 10.03 | **FAIL** |
| 3840x2160 surface (not true fullscreen*) | Dojo (same scene) | **29.20** | 34.2 / 37.2 / 53.9 ms | 33.6 | 0.15 | 0.24 | 28.82 | **FAIL** |

- All measured frames were over 20 ms (180/180 slow frames in each capped run).
- `draw()` is the bottleneck: 87–99% of active frame time. `present()` and
  `display.flip()` are small by comparison.
- Floor 25 setup: seed 4242, Harcos, God Mode, hero moved into the large hall
  next to the 21-enemy group. Enemies engage during warmup; matching the
  written dense-floor gameplay case.

## 4K limitation

The physical display and its driver list have no 3840x2160 mode (maximum mode
is 1920x1080). The 4K runs therefore use the real Windows SDL driver with an
exact 3840x2160 window surface (larger than the desktop, so it is **not true
4K fullscreen**). They include the game's 1280x720→3840x2160 `present()` scale
and blit cost, but they exclude real 4K monitor scan-out. The low FPS is
caused by `draw()` and does not depend on the output resolution.

## Conclusion

**No. The 50–60 FPS target does not hold for the dense late floor.** The fixed
helper real 1920x1080 window measurement gives **8.69 FPS** (active 115.04 ms,
draw 109.45 ms, present 3.63 ms). The historical 2026-12-26 helper runs above
gave about 10 FPS at 1920x1080 fullscreen and about 24 FPS for the old 4-rack
Dojo. The 4K surface runs are similar (about 8–10 FPS floor, 29 FPS Dojo). The
renderer is software-rasterised on the CPU, and `draw()` alone costs 109–116 ms
per frame on Floor 25.

## Dojo 6. lépés – valódi exe és script mérés (2026-12-27)

Tools: `SBD_Dojo.exe --benchmark` and fixed `helper/benchmark_fps.py` (both real
1920x1080 window, `--presentation window`, 180 capped + 90 uncapped frames,
`FramePacer` 60 Hz). The helper now sets the display mode after Game creation,
so `present()` scales onto the real window surface. Raw files:
`audit_reports/fps_benchmark/exe_1920x1080_dojo*.json` and
`real_1920x1080_dojo_shop*.json`.

| Scene (0 racks, 63 free shop wares) | Exe capped | Exe active mean / p95 / max | Exe present | Script capped | Script active | Script present | Uncapped (exe / script) |
|---|---:|---|---:|---:|---:|---:|---:|
| 1920x1080, shop closed | **59.96** | 12.73 / 14.81 / 15.93 ms | 4.61 ms | 59.95 | 12.72 ms | 3.81 ms | 78.0 / 77.9 |
| 1920x1080, shop open | **59.97** | 12.54 / 14.99 / 17.27 ms | 4.26 ms | 59.94 | 12.99 ms | 3.96 ms | 77.3 / 76.7 |
| 1920x1080, shop open + moving hover | **59.99** | 12.95 / 14.83 / 20.34 ms | 3.92 ms | 60.00 | 13.32 ms | 5.44 ms | 76.5 / 74.7 |

- The real exe meets the 50-60 FPS target at 1920x1080 after caching the static
  Dojo props, writing `smoothscale` directly to the display surface and using
  the precise `FramePacer` (the old `clock.tick(60)` wait could overshoot).
- The fixed helper measures the same real present cost (3.8-5.4 ms) and the
  same FPS range as the exe; script vs exe differences are run-to-run noise.
- The earlier helper 59.72 FPS result was not a real window measurement. The
  real exe before these changes measured 39.29 / 42.78 / 40.62 FPS (closed /
  open / moving hover).

## Floor 25 – valódi 1920×1080 ablak, javított helper (2026-12-27)

Tool: fixed `helper/benchmark_fps.py --mode real --width 1920 --height 1080
--scene floor25 --presentation window --seed 4242` (real 1920x1080 window,
180 capped + 90 uncapped frames, `FramePacer` 60 Hz). Raw file:
`audit_reports/fps_benchmark/real_1920x1080_floor25.json`.

| Display / scene | Capped FPS | Active mean / p95 / max | Loop p95 | Slow loop >20 ms | Draw / update / present / flip | Uncapped FPS | 50–60 target |
|---|---:|---|---:|---:|---|---:|---|
| 1920x1080 window, Floor 25 dense (5 rooms, 31 enemies, 21 in camera room) | **8.69** | 115.04 / 138.98 / 159.85 ms | 139.01 ms | 180/180 | 109.45 / 1.09 / 3.63 / 0.84 ms | 8.63 (work 115.91 ms) | **FAIL** |

- Display: `windows`, `presentation=window`, real surface `[1920, 1080]`,
desktop `[1920, 1080]`; seed 4242, hell zone, Harcos, player tile `[15.5, 14.8]`.
- All 180 capped and 90 uncapped frames were over 20 ms and over 25 ms.
- `draw()` is the bottleneck: 109.45 ms mean, 95.1% of active time. The real
  display-surface smoothscale `present()` is 3.63 ms (not 0.24 ms).
- Floor 25 still misses the 50-60 FPS target by a wide margin. The fixed helper
  confirms the historical ~10 FPS result for the dense late floor.
