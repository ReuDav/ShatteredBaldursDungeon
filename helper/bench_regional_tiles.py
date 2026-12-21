"""Headless benchmark: regional tiles versus the legacy flat tiles.

Measures, for the six sample zones (floors 1, 6, 11, 16, 21, 26):
  * level load time (generate + apply + engine),
  * first draw time (static geometry build + first projection),
  * idle frame time and rotating-camera frame time (median ms),
  * static floor/wall face count.

Run:  python helper/bench_regional_tiles.py --compare --seed 4242
Writes sbd_analysis_output/meshy_integration/perf_regional_tiles.json.
The "baseline" mode clears the regional zone map so floor/wall/props use the
legacy builders; nothing in the game files changes.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOORS = (1, 6, 11, 16, 21, 26)
OUT = ROOT / "sbd_analysis_output" / "meshy_integration" / "perf_regional_tiles.json"


def _prepare_env() -> None:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    tmp = tempfile.mkdtemp(prefix="sbd_bench_")
    os.environ["APPDATA"] = tmp
    os.environ["DOTEYE_SAVE_DIR"] = tmp
    os.environ["DOTEYE_SETTINGS_DIR"] = tmp


def _run(mode: str, seed: int, floors: tuple[int, ...]) -> dict:
    _prepare_env()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    from collections import Counter
    from game.game import Game
    from game.render3d import regional_assets as RA

    if mode == "baseline":
        RA.ZONE_REGION = {}

    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    rows = []
    for floor in floors:
        t0 = time.perf_counter()
        game.load_floor(floor)
        load_ms = (time.perf_counter() - t0) * 1000.0
        level = game.level
        level.update_fov(game.player.x, game.player.y, force=True)
        game.renderer.camera.snap_to(game.player.x / 32.0,
                                     game.player.y / 32.0)
        t0 = time.perf_counter()
        game.draw()
        first_draw_ms = (time.perf_counter() - t0) * 1000.0
        kinds = Counter(f.kind for f in game.renderer._static)
        # Idle frames (no camera or state change).
        for _ in range(2):
            game.draw()
        idle = []
        for _ in range(20):
            t0 = time.perf_counter()
            game.draw()
            idle.append((time.perf_counter() - t0) * 1000.0)
        # Rotating camera: every frame invalidates the static projection cache.
        rot = []
        for _ in range(24):
            game.renderer.camera.rotate(0.035)
            t0 = time.perf_counter()
            game.draw()
            rot.append((time.perf_counter() - t0) * 1000.0)
        rows.append({
            "floor": floor,
            "zone": level.zone.key,
            "load_ms": round(load_ms, 2),
            "first_draw_ms": round(first_draw_ms, 2),
            "total_load_ms": round(load_ms + first_draw_ms, 2),
            "idle_median_ms": round(statistics.median(idle), 2),
            "rotate_median_ms": round(statistics.median(rot), 2),
            "static_faces": len(game.renderer._static),
            "floor_faces": kinds.get("floor", 0),
            "wall_faces": kinds.get("wall", 0),
        })
    return {"mode": mode, "seed": seed, "floors": rows}


def _compare(seed: int) -> dict:
    results = {}
    for mode in ("baseline", "regional"):
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()),
             "--mode", mode, "--seed", str(seed)],
            cwd=str(ROOT), capture_output=True, text=True, check=False,
        )
        if proc.returncode != 0:
            sys.stderr.write(proc.stderr)
            raise SystemExit(proc.returncode)
        results[mode] = json.loads(proc.stdout)
    summary = {}
    for base, new in zip(results["baseline"]["floors"],
                          results["regional"]["floors"]):
        summary[base["floor"]] = {
            "zone": base["zone"],
            "load_baseline_ms": base["load_ms"],
            "load_regional_ms": new["load_ms"],
            "total_load_baseline_ms": base["total_load_ms"],
            "total_load_regional_ms": new["total_load_ms"],
            "idle_baseline_ms": base["idle_median_ms"],
            "idle_regional_ms": new["idle_median_ms"],
            "rotate_baseline_ms": base["rotate_median_ms"],
            "rotate_regional_ms": new["rotate_median_ms"],
            "static_faces_baseline": base["static_faces"],
            "static_faces_regional": new["static_faces"],
        }
    return {"seed": seed, "runs": results, "summary": summary}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("regional", "baseline"))
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--seed", type=int, default=4242)
    args = parser.parse_args()
    if args.compare:
        data = _compare(args.seed)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(data, indent=1), encoding="utf-8")
        print(json.dumps(data["summary"], indent=1))
    elif args.mode:
        print(json.dumps(_run(args.mode, args.seed, FLOORS)))
    else:
        parser.error("use --compare or --mode")


if __name__ == "__main__":
    main()
