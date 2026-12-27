"""Fullscreen frame-rate benchmark for SBD (real or dummy SDL driver).

Mirrors the normal Game.run loop timing (FramePacer(60), update, draw,
present, display.flip). Runs one scene in one process so the SDL video driver
environment is clean. The display mode is set AFTER the Game object is created,
so the measured present() scales the canvas onto the real window surface (not
a stale, detached surface). Results go to JSON; aggregate with helper scripts or
read the printed line.

Examples:
  python helper/benchmark_fps.py --mode real  --width 1920 --height 1080 \
      --scene floor25 --out /tmp/fps_1080_floor25.json
  python helper/benchmark_fps.py --mode dummy --width 3840 --height 2160 \
      --scene dojo --out /tmp/fps_4k_dojo.json
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def pct(values, p):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return ordered[index]


def summarize(samples: list[dict]) -> dict:
    active = [s["active_ms"] for s in samples]
    loop = [s["loop_ms"] for s in samples]
    return {
        "frames": len(samples),
        "active_ms_mean": round(statistics.fmean(active), 3),
        "active_ms_median": round(statistics.median(active), 3),
        "active_ms_p95": round(pct(active, 95), 3),
        "active_ms_p99": round(pct(active, 99), 3),
        "active_ms_max": round(max(active), 3),
        "update_ms_mean": round(statistics.fmean(s["update_ms"] for s in samples), 3),
        "draw_ms_mean": round(statistics.fmean(s["draw_ms"] for s in samples), 3),
        "present_ms_mean": round(statistics.fmean(s["present_ms"] for s in samples), 3),
        "flip_ms_mean": round(statistics.fmean(s["flip_ms"] for s in samples), 3),
        "loop_ms_mean": round(statistics.fmean(loop), 3),
        "loop_ms_p95": round(pct(loop, 95), 3),
        "loop_ms_p99": round(pct(loop, 99), 3),
        "loop_ms_max": round(max(loop), 3),
        "slow_frames_over_20ms": sum(1 for v in loop if v > 20.0),
        "slow_frames_over_25ms": sum(1 for v in loop if v > 25.0),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("real", "dummy"), required=True)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    parser.add_argument("--scene", choices=("floor25", "dojo"), required=True)
    parser.add_argument("--presentation", choices=("fullscreen", "window"),
                        default="fullscreen",
                        help="window = real exact-size window (can exceed the "
                             "desktop; not true fullscreen)")
    parser.add_argument("--shop-open", action="store_true",
                        help="Dojo scene only: open the free weapon shop "
                             "panel before measuring")
    parser.add_argument("--shop-hover-move", action="store_true",
                        help="Dojo shop benchmark: move the pointer across "
                             "cells every frame (hover/tooltip refresh path)")
    parser.add_argument("--seed", type=int, default=4242)
    parser.add_argument("--warmup", type=int, default=60)
    parser.add_argument("--frames", type=int, default=180)
    parser.add_argument("--uncapped-frames", type=int, default=90)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    # Driver environment must be fixed before pygame starts.
    if args.mode == "dummy":
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    else:
        os.environ.pop("SDL_VIDEODRIVER", None)
        # The desktop uses 125% Windows scaling: mark the process DPI aware
        # so SDL asks for the true 1920x1080 fullscreen mode.
        os.environ["SDL_WINDOWS_DPI_AWARENESS"] = "permonitorv2"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    os.environ.setdefault("DOTEYE_SETTINGS_DIR",
                          str(Path(os.environ.get("TEMP", "/tmp"))
                              / "sbd_bench_settings"))
    os.environ.setdefault("DOTEYE_SAVE_DIR",
                          str(Path(os.environ.get("TEMP", "/tmp"))
                              / "sbd_bench_saves"))

    import pygame  # noqa: E402

    pygame.init()
    flags = pygame.FULLSCREEN if args.presentation == "fullscreen" else 0

    scene_info = {}
    if args.scene == "floor25":
        from game.game import Game
        from game.config import TILE
        game = Game(seed=args.seed)
        screen = pygame.display.set_mode((args.width, args.height), flags)
        game.screen = screen
        game.fullscreen = args.presentation == "fullscreen"
        game._configure_viewport()
        game.start_new_game("harcos", seed=args.seed)
        game.load_floor(25)
        game.engine.update(0.05)
        level = game.level
        player = game.player
        player.godmode = True
        player.invulnerable_timer = 1e9
        enemies = [e for e in level.entities if getattr(e, "team", "") == "enemy"]

        def room_enemies(room):
            return [e for e in enemies
                    if room.x <= e.x // TILE < room.x + room.w
                    and room.y <= e.y // TILE < room.y + room.h]

        room = max(level.rooms, key=lambda r: (len(room_enemies(r)), r.w * r.h))
        inside = room_enemies(room)
        if inside:
            cx = sum(e.x for e in inside) / len(inside)
            cy = sum(e.y for e in inside) / len(inside)
        else:
            cx, cy = ((room.x + room.w / 2) * TILE,
                      (room.y + room.h / 2) * TILE)
        spot = None
        for radius in range(0, 10):
            for oy in range(-radius, radius + 1):
                for ox in range(-radius, radius + 1):
                    px = cx + ox * TILE
                    py = cy + oy * TILE
                    if level.can_stand(px, py, 11):
                        spot = (px, py)
                        break
                if spot:
                    break
            if spot:
                break
        if spot is not None:
            player.x, player.y = spot
        level.update_fov(player.x, player.y, force=True)
        game.renderer.static_light_anchor = (player.x / TILE, player.y / TILE)
        game.renderer._visibility_diag_key = None
        game.renderer.camera.snap_to(player.x / TILE, player.y / TILE)
        scene_info = {
            "floor": 25,
            "zone": level.zone.key,
            "seed": args.seed,
            "rooms": len(level.rooms),
            "enemies_total": len(enemies),
            "enemies_in_camera_room": len(inside),
            "player_tile": [round(player.x / TILE, 1), round(player.y / TILE, 1)],
            "hero_class": player.hero_class,
        }
    else:
        from tools.dojo.runner import DojoGame
        game = DojoGame(seed=2026)
        screen = pygame.display.set_mode((args.width, args.height), flags)
        game.screen = screen
        game.fullscreen = args.presentation == "fullscreen"
        game._configure_viewport()
        game.start_dojo("harcos")
        game.demo_hits()
        shop_open = bool(args.shop_open)
        shop_cells = []
        if shop_open:
            game.open_dojo_shop()
            shop_cells = list(game.dojo_shop_cells.values())
            if shop_cells:
                game.mouse_pos = game._ui_mouse(shop_cells[0].center)
            game.draw()
        scene_info = {
            "scene": "dojo",
            "dummies": len(game.dojo_dummies),
            "racks": sum(1 for t in game.refresh_loot_targets()
                         if t.kind.startswith("rack")),
            "shopkeeper": (game.dojo_shopkeeper.name
                           if game.dojo_shopkeeper is not None else None),
            "shop_offers": len(game.dojo_shop_catalog),
            "shop_weapons_bought": 0,
            "shop_open": shop_open,
            "shop_hover_move": bool(args.shop_hover_move),
            "loot_targets": len(game.refresh_loot_targets()),
            "chasm_tiles": sum(1 for row in game.level.tiles
                               for tile in row if tile == 8),
            "hero_class": game.player.hero_class,
        }
        shop_hover_index = 0

        def shop_pointer() -> None:
            nonlocal shop_hover_index
            if not shop_open or not shop_cells:
                return
            if args.shop_hover_move:
                shop_hover_index = (shop_hover_index + 1) % len(shop_cells)
            game.mouse_pos = game._ui_mouse(
                shop_cells[shop_hover_index].center)
    game.running = True
    actual_size = tuple(screen.get_size())
    pygame.display.set_caption("SBD FPS benchmark")
    driver = pygame.display.get_driver()
    info = pygame.display.Info()
    display_info = {
        "driver": driver,
        "presentation": args.presentation,
        "requested_size": [args.width, args.height],
        "surface_size": list(actual_size),
        "desktop_sizes": [list(pair) for pair in pygame.display.get_desktop_sizes()],
        "available_modes_count": len(pygame.display.list_modes() or []),
        "current_mode": [info.current_w, info.current_h],
    }

    from game.game import FramePacer
    clock = pygame.time.Clock()
    pacer = FramePacer(60)

    def one_frame(limit: bool):
        tick_start = time.perf_counter()
        if limit:
            tick_ms = pacer.wait()
            dt = min(1.0 / 20.0, tick_ms / 1000.0)
            fps_now = (min(60.0, 1000.0 / tick_ms)
                       if tick_ms > 0.001 else 60.0)
        else:
            tick_ms = clock.tick()
            dt = 1.0 / 60.0
            fps_now = clock.get_fps() or 60.0
        t0 = time.perf_counter()
        game.fps = fps_now
        game.mouse_pos = game._mouse_logical()
        if args.scene == "dojo":
            shop_pointer()
        game.handle_events()
        t1 = time.perf_counter()
        game.update(dt)
        t2 = time.perf_counter()
        game.draw()
        t3 = time.perf_counter()
        game.present()
        t4 = time.perf_counter()
        pygame.display.flip()
        t5 = time.perf_counter()
        return {
            "tick_ms": round(tick_ms, 3),
            "wake_ms": round((t0 - tick_start) * 1000.0, 3),
            "event_ms": round((t1 - t0) * 1000.0, 3),
            "update_ms": round((t2 - t1) * 1000.0, 3),
            "draw_ms": round((t3 - t2) * 1000.0, 3),
            "present_ms": round((t4 - t3) * 1000.0, 3),
            "flip_ms": round((t5 - t4) * 1000.0, 3),
            "active_ms": round((t5 - t0) * 1000.0, 3),
            "frame_end": t5,
            "loop_ms": 0.0,
        }

    # Warm up: JIT-less Python caches, renderer caches, enemy aggro and camera.
    for _ in range(args.warmup):
        one_frame(True)

    # Capped pass: exactly the game's real loop policy (FramePacer(60)).
    capped = []
    wall_start = time.perf_counter()
    prev_end = None
    for _ in range(args.frames):
        sample = one_frame(True)
        if prev_end is not None:
            sample["loop_ms"] = round((sample["frame_end"] - prev_end) * 1000.0, 3)
        prev_end = sample["frame_end"]
        capped.append(sample)
    wall_secs = time.perf_counter() - wall_start
    # First sample has no previous end inside the measured window; drop it
    # from loop_ms stats only (it is still a rendered measured frame).
    for sample in capped:
        if sample["loop_ms"] == 0.0:
            sample["loop_ms"] = sample["active_ms"]
    capped_fps = len(capped) / wall_secs if wall_secs > 0 else 0.0

    # Uncapped pass: same work with no 60 FPS sleep, to show raw headroom.
    uncapped = []
    u_start = time.perf_counter()
    u_prev = None
    for _ in range(args.uncapped_frames):
        sample = one_frame(False)
        if u_prev is not None:
            sample["loop_ms"] = round((sample["frame_end"] - u_prev) * 1000.0, 3)
        u_prev = sample["frame_end"]
        uncapped.append(sample)
    u_wall = time.perf_counter() - u_start
    for sample in uncapped:
        if sample["loop_ms"] == 0.0:
            sample["loop_ms"] = sample["active_ms"]
    uncapped_fps = len(uncapped) / u_wall if u_wall > 0 else 0.0

    result = {
        "mode": args.mode,
        "scene": args.scene,
        "display": display_info,
        "scene_info": scene_info,
        "python": platform.python_version(),
        "pygame": pygame.version.ver,
        "capped": {
            "wall_seconds": round(wall_secs, 4),
            "fps": round(capped_fps, 2),
            "stats": summarize(capped),
        },
        "uncapped": {
            "wall_seconds": round(u_wall, 4),
            "fps": round(uncapped_fps, 2),
            "stats": summarize(uncapped),
        },
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    cs = result["capped"]["stats"]
    us = result["uncapped"]["stats"]
    print(f"BENCH {args.mode} {args.width}x{args.height} {args.scene}: "
          f"display={display_info['driver']} surface={actual_size} | "
          f"capped={result['capped']['fps']:.2f} FPS "
          f"(active {cs['active_ms_mean']:.2f} ms mean / {cs['active_ms_p95']:.2f} p95 / "
          f"{cs['active_ms_max']:.2f} max; loop p95 {cs['loop_ms_p95']:.2f} ms; "
          f"slow>20ms {cs['slow_frames_over_20ms']}) | "
          f"uncapped={result['uncapped']['fps']:.1f} FPS "
          f"(work {us['active_ms_mean']:.2f} ms)", flush=True)
    try:
        game._teardown_after_run()
    except Exception:
        pass
    pygame.display.quit()
    pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
