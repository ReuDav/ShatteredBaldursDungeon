"""Real-display main-menu weather FPS audit, usable from source and frozen exe.

This module is invoked by ``main.py --weather-fps-audit`` inside the packaged
``ShatteredBaldursDungeon.exe`` as well as from ``helper/benchmark_mainmenu_weather.py``.
It opens the real Windows SDL video driver, runs the real main-menu
update/draw/present/flip loop at 100% precipitation, and writes a JSON report.
Audio uses the dummy driver and a deterministic 180 s music clock.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import sys
import tempfile
import time
import traceback
from pathlib import Path

EFFECT_DATETIME = {
    "snow": "2026-01-01 01:00",
    "blizzard": "2026-01-01 02:00",
}


class ClockAudio:
    """Deterministic 180 s music clock; no audio device is opened."""

    volume = 0.55
    muted = False
    sfx_volume = 0.80
    sfx_muted = False

    def __init__(self, duration: float = 180.0) -> None:
        self.track_duration = duration
        self.playback_position = 0.0
        self.track_playing = True

    def play_sfx(self, *_args, **_kwargs) -> None:
        return None

    def shutdown(self) -> None:
        return None


def pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1,
                max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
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
        "fps_avg": round(1000.0 / max(0.001, statistics.fmean(loop)), 2),
        "fps_1pct_low": round(1000.0 / max(0.001, pct(loop, 99)), 2),
        "slow_frames_over_20ms": sum(1 for v in loop if v > 20.0),
        "slow_frames_over_25ms": sum(1 for v in loop if v > 25.0),
    }


def _emit(text: str, log_path: Path | None) -> None:
    if log_path is not None:
        try:
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(text + "\n")
        except OSError:
            pass
    if sys.stdout is not None:
        try:
            print(text, flush=True)
        except Exception:
            pass


def run_benchmark(args, log_path: Path | None = None) -> int:
    # Real video driver + DPI awareness so 1080p fullscreen asks for the true
    # 1920x1080 mode despite Windows desktop scaling.
    os.environ.pop("SDL_VIDEODRIVER", None)
    os.environ["SDL_WINDOWS_DPI_AWARENESS"] = "permonitorv2"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    tmp = tempfile.TemporaryDirectory(prefix="sbd-weather-fps-")
    os.environ["DOTEYE_SETTINGS_DIR"] = str(Path(tmp.name) / "settings")
    os.environ["DOTEYE_SAVE_DIR"] = str(Path(tmp.name) / "saves")
    Path(os.environ["DOTEYE_SETTINGS_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(os.environ["DOTEYE_SAVE_DIR"]).mkdir(parents=True, exist_ok=True)

    import pygame  # noqa: E402

    from game.game import Game  # noqa: E402

    pygame.init()
    pygame.display.set_caption("SBD main-menu weather FPS benchmark")

    datetime_str = EFFECT_DATETIME[args.effect]
    game = Game(seed=2024, simulated_datetime=datetime_str,
                allow_weather_simulation=True)
    game.menu.scene = "classic"      # the scene that draws the weather sheets
    game.audio = ClockAudio(180.0)
    game.mode = "menu"
    game.level = None
    game.player = None
    game.menu.state = "root"
    game.weather_auto = True
    game.weather_precipitation = max(0, min(100, int(args.precipitation)))
    game.mouse_pos = (-100.0, -100.0)

    flags = (pygame.FULLSCREEN if args.presentation == "fullscreen"
             else pygame.RESIZABLE)
    screen = pygame.display.set_mode((args.width, args.height), flags)
    game.screen = screen
    game.fullscreen = args.presentation == "fullscreen"
    game._configure_viewport()
    actual_size = tuple(screen.get_size())
    info = pygame.display.Info()
    display_info = {
        "driver": pygame.display.get_driver(),
        "presentation": args.presentation,
        "requested_size": [args.width, args.height],
        "surface_size": list(actual_size),
        "canvas_size": list(game.canvas.get_size()),
        "desktop_sizes": [list(pair) for pair in pygame.display.get_desktop_sizes()],
        "current_mode": [info.current_w, info.current_h],
        "available_modes_count": len(pygame.display.list_modes() or []),
        "fullscreen_match": (args.presentation != "fullscreen"
                             or actual_size == (args.width, args.height)),
    }

    clock = pygame.time.Clock()

    def one_frame(limit: bool) -> dict:
        tick_start = time.perf_counter()
        if limit:
            tick_ms = clock.tick(60)
            dt = min(1.0 / 20.0, tick_ms / 1000.0)
        else:
            tick_ms = clock.tick()
            dt = 1.0 / 60.0
        t0 = time.perf_counter()
        game.fps = clock.get_fps() or 60.0
        game.mouse_pos = game._mouse_logical()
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

    for _ in range(args.warmup):
        one_frame(True)

    status = game.menu.weather_status()
    assets = game.menu.weather_assets
    scene_info = {
        "effect_requested": args.effect,
        "effect_selected": status["effect_id"],
        "simulated_datetime": datetime_str,
        "precipitation": args.precipitation,
        "active_particles": status["active_particles"],
        "light_particles": status["light_particles"],
        "alpha": round(float(game.menu.weather_state.alpha), 3),
        "density": round(float(game.menu.weather_state.density), 3),
        "menu_time": round(game.menu.time, 3),
        "torch_anchor_error_px": status["torch_anchor_error_px"],
    }
    weather_paths = {
        "manifest": str(assets.manifest_path) if assets is not None else None,
        "config": str(game.menu.weather_service.config_path),
        "fallback": bool(status.get("fallback")),
        "color_effects": len(status.get("color_effects", []) or []),
    }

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
    for sample in capped:
        if sample["loop_ms"] == 0.0:
            sample["loop_ms"] = sample["active_ms"] + sample["wake_ms"]
    capped_fps = len(capped) / wall_secs if wall_secs > 0 else 0.0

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
        "driver": "real",
        "scene": "mainmenu_weather",
        "frozen": bool(getattr(sys, "frozen", False)),
        "executable": sys.executable,
        "bundle_dir": getattr(sys, "_MEIPASS", None),
        "weather": weather_paths,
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
    frozen_tag = "EXE" if result["frozen"] else "SRC"
    _emit(
        f"BENCH {frozen_tag} {args.presentation} {args.width}x{args.height} "
        f"effect={scene_info['effect_selected']} "
        f"pawns={scene_info['active_particles']}/{scene_info['light_particles']} "
        f"display={display_info['driver']} surface={actual_size} "
        f"canvas={display_info['canvas_size']} | "
        f"capped={result['capped']['fps']:.2f} FPS "
        f"(loop mean {cs['loop_ms_mean']:.2f} ms / p95 {cs['loop_ms_p95']:.2f} / "
        f"p99 {cs['loop_ms_p99']:.2f} / max {cs['loop_ms_max']:.2f}; "
        f"1% low {cs['fps_1pct_low']:.2f} FPS; "
        f"slow>20ms {cs['slow_frames_over_20ms']}; "
        f"active mean {cs['active_ms_mean']:.2f} ms: "
        f"draw {cs['draw_ms_mean']:.2f} + present {cs['present_ms_mean']:.2f} "
        f"+ flip {cs['flip_ms_mean']:.2f}) | "
        f"uncapped={result['uncapped']['fps']:.1f} FPS "
        f"(work {us['active_ms_mean']:.2f} ms)",
        log_path,
    )
    try:
        game._teardown_after_run()
    except Exception:
        pass
    pygame.display.quit()
    pygame.quit()
    tmp.cleanup()
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--presentation", choices=("window", "fullscreen"),
                        required=True)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    parser.add_argument("--effect", choices=tuple(EFFECT_DATETIME),
                        default="blizzard")
    parser.add_argument("--precipitation", type=int, default=100)
    parser.add_argument("--warmup", type=int, default=90)
    parser.add_argument("--frames", type=int, default=300)
    parser.add_argument("--uncapped-frames", type=int, default=180)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    out_path = Path(args.out)
    log_path = out_path.with_suffix(out_path.suffix + ".log")
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("", encoding="utf-8")
        return run_benchmark(args, log_path)
    except BaseException as exc:  # diagnostic path must never hang a windowed exe
        detail = f"WEATHER BENCH ERROR: {exc}\n{traceback.format_exc()}"
        _emit(detail, log_path)
        try:
            out_path.with_suffix(out_path.suffix + ".error.log").write_text(
                detail, encoding="utf-8")
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
