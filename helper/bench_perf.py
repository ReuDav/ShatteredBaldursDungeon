"""Headless full-frame performance benchmark for the software renderer.

Measures the real game frame (update + draw + present + flip) on the hardest
sample floor (default: floor 26, seed 4242) in two scenes:
  * idle:   the hero stands still, camera fixed,
  * rotate: the camera orbits every frame (worst case: no projection cache).

Run:  python helper/bench_perf.py --label baseline
      python helper/bench_perf.py --label iter1 --note "GC freeze"
Appends one JSON record (with history in perf_optimization.json).
The GPU-only metrics of a hardware renderer (GPU frame time, VRAM, shaders,
GPU instancing) are recorded as null / N/A: this project draws with pygame's
software polygon rasterizer.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sbd_analysis_output" / "meshy_integration" / "perf_optimization.json"
# Every saved record carries this number; bump it when the record shape changes.
SCHEMA_VERSION = 1


def _prepare_env() -> str:
    """Point saves/settings at a fresh temp folder and return its path."""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    tmp = tempfile.mkdtemp(prefix="sbd_perf_")
    os.environ["APPDATA"] = tmp
    os.environ["DOTEYE_SAVE_DIR"] = tmp
    os.environ["DOTEYE_SETTINGS_DIR"] = tmp
    return tmp


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * pct))))
    return ordered[index]


def _fps_stats(frame_ms: list[float]) -> dict:
    if not frame_ms:
        return {}
    fps = [1000.0 / max(0.001, ms) for ms in frame_ms]
    ordered = sorted(frame_ms)
    worst = max(1, int(len(ordered) * 0.001 + 0.999))
    worst1 = max(1, int(len(ordered) * 0.01 + 0.999))
    # 1% low / 0.1% low = mean FPS of the slowest frames.
    low1 = statistics.mean(1000.0 / ms for ms in ordered[-worst1:])
    low01 = statistics.mean(1000.0 / ms for ms in ordered[-worst:])
    return {
        "frames": len(frame_ms),
        "fps_avg": round(statistics.mean(fps), 2),
        "fps_1pct_low": round(low1, 2),
        "fps_0p1pct_low": round(low01, 2),
        "frame_ms_mean": round(statistics.mean(frame_ms), 2),
        "frame_ms_median": round(statistics.median(frame_ms), 2),
        "frame_ms_p95": round(_percentile(frame_ms, 0.95), 2),
        "frame_ms_p99": round(_percentile(frame_ms, 0.99), 2),
        "frame_ms_max": round(max(frame_ms), 2),
    }


def _rss_mb() -> float | None:
    try:
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]

        info = PMC()
        info.cb = ctypes.sizeof(PMC)
        fn = ctypes.windll.psapi.GetProcessMemoryInfo
        fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        fn.restype = wintypes.BOOL
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        if fn(handle, ctypes.byref(info), info.cb):
            return round(info.WorkingSetSize / (1024.0 * 1024.0), 1)
    except Exception:
        return None
    return None


def _setup_game(seed: int, floor: int):
    import pygame
    from game.game import Game

    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    game.load_floor(floor)
    game.mode = "playing"
    game.state = "playing"
    game.level.update_fov(game.player.x, game.player.y, force=True)
    game.renderer.camera.snap_to(game.player.x / 32.0, game.player.y / 32.0)
    # Burn in static geometry build and the first draw.
    game.update(1.0 / 60.0)
    game.draw()
    game.present()
    pygame.display.flip()
    return game


def _measure_scene(game, frames: int, rotate_step: float, dt: float,
                   rounds: int = 3) -> dict:
    import pygame
    # The machine may run other work in bursts, so the scene runs in several
    # rounds and the quietest round (lowest mean frame time) is reported.
    best = None
    for _round in range(rounds):
        comps = {"update": [], "draw": [], "present": [], "flip": []}
        frame_ms = []
        cpu_ms = []
        gc_before = gc.get_stats()
        for _ in range(3):
            if rotate_step:
                game.renderer.camera.rotate(rotate_step)
            game.update(dt)
            game.draw()
            game.present()
            pygame.display.flip()
        for _ in range(frames):
            if rotate_step:
                game.renderer.camera.rotate(rotate_step)
            t0 = time.perf_counter()
            c0 = time.process_time()
            game.update(dt)
            t1 = time.perf_counter()
            game.draw()
            t2 = time.perf_counter()
            game.present()
            t3 = time.perf_counter()
            pygame.display.flip()
            t4 = time.perf_counter()
            c1 = time.process_time()
            comps["update"].append((t1 - t0) * 1000.0)
            comps["draw"].append((t2 - t1) * 1000.0)
            comps["present"].append((t3 - t2) * 1000.0)
            comps["flip"].append((t4 - t3) * 1000.0)
            frame_ms.append((t4 - t0) * 1000.0)
            cpu_ms.append((c1 - c0) * 1000.0)
        if best is None or statistics.mean(frame_ms) < statistics.mean(best[0]):
            best = (frame_ms, cpu_ms, comps, gc.get_stats(), gc_before)
    frame_ms, cpu_ms, comps, gc_after, gc_before = best
    stats = _fps_stats(frame_ms)
    stats["rounds"] = rounds
    stats["cpu"] = _fps_stats(cpu_ms)
    stats["components_ms_mean"] = {
        name: round(statistics.mean(vals), 2) for name, vals in comps.items()
    }
    stats["components_ms_p99"] = {
        name: round(_percentile(vals, 0.99), 2) for name, vals in comps.items()
    }
    stats["gc_collections"] = {
        f"gen{i}": gc_after[i]["collections"] - gc_before[i]["collections"]
        for i in range(len(gc_after))
    }
    return stats


def _count_draw_calls(game, dt: float, rotate_step: float) -> dict:
    """Count one frame's pygame draw calls (not timed)."""
    import pygame

    counts = {"polygons": 0, "polygon_vertices": 0, "lines": 0,
              "circles": 0, "rects": 0}
    orig_poly = pygame.draw.polygon
    orig_line = pygame.draw.line
    orig_circle = pygame.draw.circle
    orig_rect = pygame.draw.rect

    def poly(surface, color, points, *args, **kw):
        counts["polygons"] += 1
        counts["polygon_vertices"] += len(points)
        return orig_poly(surface, color, points, *args, **kw)

    def line(*a, **kw):
        counts["lines"] += 1
        return orig_line(*a, **kw)

    def circle(*a, **kw):
        counts["circles"] += 1
        return orig_circle(*a, **kw)

    def rect(*a, **kw):
        counts["rects"] += 1
        return orig_rect(*a, **kw)

    if rotate_step:
        game.renderer.camera.rotate(rotate_step)
    pygame.draw.polygon = poly
    pygame.draw.line = line
    pygame.draw.circle = circle
    pygame.draw.rect = rect
    try:
        game.update(dt)
        game.draw()
        game.present()
        pygame.display.flip()
    finally:
        pygame.draw.polygon = orig_poly
        pygame.draw.line = orig_line
        pygame.draw.circle = orig_circle
        pygame.draw.rect = orig_rect
    polygons = counts["polygons"]
    vertices = counts["polygon_vertices"]
    return {
        "polygons": polygons,
        "polygon_vertices": vertices,
        "triangles_approx": vertices - 2 * polygons,
        "lines": counts["lines"],
        "circles": counts["circles"],
        "rects": counts["rects"],
    }


def _alloc_stats(game, dt: float, rotate_step: float) -> dict:
    import pygame
    gc.collect()
    tracemalloc.start(1)
    snap1 = tracemalloc.take_snapshot()
    tracemalloc.reset_peak()
    frames = 4
    for _ in range(frames):
        if rotate_step:
            game.renderer.camera.rotate(rotate_step)
        game.update(dt)
        game.draw()
        game.present()
        pygame.display.flip()
    _current, peak = tracemalloc.get_traced_memory()
    snap2 = tracemalloc.take_snapshot()
    tracemalloc.stop()
    diff = snap2.compare_to(snap1, "lineno")
    allocated = sum(max(0, stat.size_diff) for stat in diff)
    blocks = sum(max(0, stat.count_diff) for stat in diff)
    return {
        "alloc_bytes_per_frame": round(allocated / frames, 0),
        "alloc_blocks_per_frame": round(blocks / frames, 0),
        "traced_peak_mb": round(peak / (1024.0 * 1024.0), 2),
    }


def _run_worker(args) -> dict:
    tmp = _prepare_env()
    try:
        os.chdir(ROOT)
        sys.path.insert(0, str(ROOT))
        import pygame

        gc.collect()
        game = _setup_game(args.seed, args.floor)
        dt = 1.0 / 60.0
        rss_start = _rss_mb()
        idle = _measure_scene(game, args.frames, 0.0, dt, rounds=3)
        idle["rss_mb_after"] = _rss_mb()
        rotate = _measure_scene(game, max(20, args.frames // 2), 0.035, dt, rounds=2)
        rotate["rss_mb_after"] = _rss_mb()
        calls_rotate = _count_draw_calls(game, dt, 0.035)
        calls_idle = _count_draw_calls(game, dt, 0.0)
        allocs_rotate = _alloc_stats(game, dt, 0.035)
        allocs_idle = _alloc_stats(game, dt, 0.0)
        level = game.level
        r = game.renderer
        return {
            "schema_version": SCHEMA_VERSION,
            "floor": args.floor,
            "seed": args.seed,
            "zone": level.zone.key,
            "static_faces": len(r._static),
            "level_size": [level.w, level.h],
            "rss_mb_start": rss_start,
            "idle": idle,
            "rotate": rotate,
            "draw_calls": {"idle": calls_idle, "rotate": calls_rotate},
            "allocations": {"idle": allocs_idle, "rotate": allocs_rotate},
            "gpu_frame_ms": None,
            "vram_mb": None,
            "shader_time_ms": None,
            "gpu_instancing": None,
            "notes": "GPU-only metrics are N/A: pygame software polygon renderer.",
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _summarize(rec: dict) -> str:
    lines = []
    for scene in ("idle", "rotate"):
        s = rec[scene]
        lines.append(
            f"  {scene:6s}: avg {s['fps_avg']:.1f} FPS | 1% low {s['fps_1pct_low']:.1f} | "
            f"0.1% low {s['fps_0p1pct_low']:.1f} | mean {s['frame_ms_mean']:.1f} ms | "
            f"p99 {s['frame_ms_p99']:.1f} ms | max {s['frame_ms_max']:.1f} ms"
        )
        c = s["cpu"]
        lines.append(
            f"          CPU time: mean {c['frame_ms_mean']:.1f} ms (median "
            f"{c['frame_ms_median']:.1f}) | p99 {c['frame_ms_p99']:.1f} ms | "
            f"max {c['frame_ms_max']:.1f} ms | {1000.0 / max(0.01, c['frame_ms_mean']):.1f} FPS eq"
        )
        lines.append(f"          components {s['components_ms_mean']} gc {s['gc_collections']}")
    c = rec["draw_calls"]["rotate"]
    lines.append(
        f"  draw calls (rotate): polygons {c['polygons']}, verts {c['polygon_vertices']}, "
        f"lines {c['lines']}, circles {c['circles']}, rects {c['rects']}"
    )
    a = rec["allocations"]["rotate"]
    lines.append(f"  allocations/frame (rotate): {a['alloc_blocks_per_frame']:.0f} blocks, "
                 f"{a['alloc_bytes_per_frame']/1024:.1f} KiB; RSS {rec['rotate']['rss_mb_after']} MB")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--label", default="")
    parser.add_argument("--note", default="")
    parser.add_argument("--floor", type=int, default=26)
    parser.add_argument("--seed", type=int, default=4242)
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(_run_worker(args)))
        return
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--worker",
         "--floor", str(args.floor), "--seed", str(args.seed),
         "--frames", str(args.frames)],
        cwd=str(ROOT), capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise SystemExit(proc.returncode)
    rec = json.loads(proc.stdout)
    rec["label"] = args.label
    rec["note"] = args.note
    rec["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{args.label}] floor {rec['floor']} seed {rec['seed']} zone {rec['zone']} "
          f"static faces {rec['static_faces']}")
    print(_summarize(rec))
    if not args.no_save:
        data = {"records": []}
        if OUT.exists():
            try:
                data = json.loads(OUT.read_text(encoding="utf-8"))
            except Exception:
                data = {"records": []}
        data.setdefault("records", []).append(rec)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
