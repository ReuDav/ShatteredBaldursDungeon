"""Whip-specific frame benchmark (before legacy rigid mesh vs. refactored).

Runs the same floor (floor 26, seed 4242) with the hero holding the whip in
two scenes:
  * idle:   standing still, whip waving in its idle pose,
  * attack: a full strike cycle driven each frame (windup -> strike -> recovery).

``--mode legacy`` swaps the articulated chain for the old single static whip
mesh in the hand, giving a fair "before" frame to compare with the new chain.

Run:  python helper/bench_whip.py --mode legacy --label whip_before
      python helper/bench_whip.py --mode after  --label whip_after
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
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "whip_variants" / "whip_perf.json"


def _prepare_env() -> str:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    tmp = tempfile.mkdtemp(prefix="sbd_whip_")
    os.environ["APPDATA"] = tmp
    os.environ["DOTEYE_SAVE_DIR"] = tmp
    os.environ["DOTEYE_SETTINGS_DIR"] = tmp
    return tmp


def _percentile(values, pct):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * pct))))
    return ordered[index]


def _fps_stats(frame_ms):
    fps = [1000.0 / max(0.001, ms) for ms in frame_ms]
    ordered = sorted(frame_ms)
    worst1 = max(1, int(len(ordered) * 0.01 + 0.999))
    low1 = statistics.mean(1000.0 / ms for ms in ordered[-worst1:])
    return {
        "frames": len(frame_ms),
        "fps_avg": round(statistics.mean(fps), 2),
        "fps_1pct_low": round(low1, 2),
        "frame_ms_mean": round(statistics.mean(frame_ms), 2),
        "frame_ms_median": round(statistics.median(frame_ms), 2),
        "frame_ms_p95": round(_percentile(frame_ms, 0.95), 2),
        "frame_ms_p99": round(_percentile(frame_ms, 0.99), 2),
        "frame_ms_max": round(max(frame_ms), 2),
    }


def _legacy_install():
    """Make get_chain return one old-style rigid whip mesh, no segments."""
    from game import whip_settings
    from game.data.items import WEAPONS
    from game.render3d import models, whip as whip_fx

    color = tuple(WEAPONS["whip"].color)
    old_mesh = models._build_item_whip(color).scaled(0.62).translated(
        (0.0, 0.0, -0.10 * 0.62))

    class LegacyChain:
        variant = "A"
        lod = 0
        handle = old_mesh
        segments = ()
        lengths = ()

    LegacyChain.color = color

    def fake_get_chain(variant=None, lod=0, color=None):
        return LegacyChain()

    whip_fx.get_chain = fake_get_chain
    whip_settings.set_whip_variant("A")


def _setup_game(seed, floor, variant):
    import pygame
    from game import whip_settings
    from game.game import Game

    whip_settings.set_whip_variant(variant)
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    game.load_floor(floor)
    game.mode = "playing"
    game.state = "playing"
    player = game.player
    player.weapon_key = "whip"
    player.add_item("whip", 1)
    player.facing = (0.0, 1.0)
    player.moving = False
    game.show_inventory = False
    game.shop_open = False
    game.mouse_pos = (0, 0)
    game.toast_text = ""
    game.toast_timer = 0.0
    game.level.update_fov(player.x, player.y, force=True)
    game.renderer.camera.snap_to(player.x / 32.0, player.y / 32.0)
    game.update(1.0 / 60.0)
    game.draw()
    game.present()
    pygame.display.flip()
    return game


def _measure(game, frames, attack, rounds=3):
    import pygame
    dt = 1.0 / 60.0
    best = None
    for _round in range(rounds):
        comps = {"update": [], "draw": [], "present": [], "flip": []}
        frame_ms = []
        player = game.player
        for _ in range(3):
            game.update(dt)
            if attack:
                player.pending = types.SimpleNamespace(progress=0.0)
            game.draw()
            game.present()
            pygame.display.flip()
            player.pending = None
        for i in range(frames):
            player.pending = None
            t0 = time.perf_counter()
            game.update(dt)
            if attack:
                player.pending = types.SimpleNamespace(
                    progress=((i + 3) % frames) / max(1, frames - 1))
            t1 = time.perf_counter()
            game.draw()
            t2 = time.perf_counter()
            game.present()
            t3 = time.perf_counter()
            pygame.display.flip()
            t4 = time.perf_counter()
            player.pending = None
            comps["update"].append((t1 - t0) * 1000.0)
            comps["draw"].append((t2 - t1) * 1000.0)
            comps["present"].append((t3 - t2) * 1000.0)
            comps["flip"].append((t4 - t3) * 1000.0)
            frame_ms.append((t4 - t0) * 1000.0)
        if best is None or statistics.mean(frame_ms) < statistics.mean(best[0]):
            best = (frame_ms, comps)
    frame_ms, comps = best
    stats = _fps_stats(frame_ms)
    stats["rounds"] = rounds
    stats["components_ms_mean"] = {
        name: round(statistics.mean(vals), 2) for name, vals in comps.items()
    }
    return stats


def _count_draw_calls(game, attack):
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

    game.update(1.0 / 60.0)
    game.player.pending = (types.SimpleNamespace(progress=0.68)
                           if attack else None)
    pygame.draw.polygon = poly
    pygame.draw.line = line
    pygame.draw.circle = circle
    pygame.draw.rect = rect
    try:
        game.draw()
        game.present()
        pygame.display.flip()
    finally:
        game.player.pending = None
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


def _alloc_stats(game, attack):
    import pygame
    dt = 1.0 / 60.0
    gc.collect()
    tracemalloc.start(1)
    snap1 = tracemalloc.take_snapshot()
    tracemalloc.reset_peak()
    frames = 8
    player = game.player
    for i in range(frames):
        player.pending = None
        game.update(dt)
        if attack:
            player.pending = types.SimpleNamespace(progress=i / max(1, frames - 1))
        game.draw()
        game.present()
        pygame.display.flip()
        player.pending = None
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
        if args.mode == "legacy":
            _legacy_install()
        game = _setup_game(args.seed, args.floor, args.variant)
        idle = _measure(game, args.frames, False)
        attack = _measure(game, args.frames, True, rounds=2)
        return {
            "mode": args.mode,
            "variant": args.variant,
            "floor": args.floor,
            "seed": args.seed,
            "idle": idle,
            "attack": attack,
            "draw_calls": {
                "idle": _count_draw_calls(game, False),
                "attack": _count_draw_calls(game, True),
            },
            "allocations": {
                "idle": _alloc_stats(game, False),
                "attack": _alloc_stats(game, True),
            },
        }
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _summarize(rec: dict) -> str:
    mode = rec["mode"]
    variant = rec["variant"]
    lines = [f"[{mode} / variant {variant}] floor {rec['floor']} seed {rec['seed']}"]
    for scene in ("idle", "attack"):
        s = rec[scene]
        lines.append(
            f"  {scene:6s}: avg {s['fps_avg']:.1f} FPS | 1% low {s['fps_1pct_low']:.1f} | "
            f"mean {s['frame_ms_mean']:.1f} ms | p99 {s['frame_ms_p99']:.1f} ms | "
            f"components {s['components_ms_mean']}"
        )
    c = rec["draw_calls"]["attack"]
    lines.append(
        f"  draw calls (attack): polygons {c['polygons']}, verts {c['polygon_vertices']}, "
        f"lines {c['lines']}, circles {c['circles']}, rects {c['rects']}"
    )
    a = rec["allocations"]["attack"]
    lines.append(
        f"  allocations/frame (attack): {a['alloc_blocks_per_frame']:.0f} blocks, "
        f"{a['alloc_bytes_per_frame'] / 1024:.1f} KiB | idle: "
        f"{rec['allocations']['idle']['alloc_blocks_per_frame']:.0f} blocks, "
        f"{rec['allocations']['idle']['alloc_bytes_per_frame'] / 1024:.1f} KiB"
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--mode", choices=("legacy", "after"), default="after")
    parser.add_argument("--variant", default="A", choices=("A", "B", "C"))
    parser.add_argument("--label", default="")
    parser.add_argument("--floor", type=int, default=26)
    parser.add_argument("--seed", type=int, default=4242)
    parser.add_argument("--frames", type=int, default=45)
    parser.add_argument("--no-save", action="store_true")
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(_run_worker(args)))
        return
    proc = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--worker",
         "--mode", args.mode, "--variant", args.variant,
         "--floor", str(args.floor), "--seed", str(args.seed),
         "--frames", str(args.frames)],
        cwd=str(ROOT), capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise SystemExit(proc.returncode)
    rec = json.loads(proc.stdout)
    rec["label"] = args.label or f"{args.mode}_{args.variant}"
    rec["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")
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
