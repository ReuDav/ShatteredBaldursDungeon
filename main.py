"""Shattered Baldurs' Dungeon - native desktop entry point.

Usage
-----
    python main.py                 # start menu: the game and every tool
    python main.py --play          # straight into the game
    python main.py --tool items    # one tool (names: game/ui/launcher.py)
    python main.py --launch items  # the same, then back to the menu
    python main.py --seed 4242     # reproducible dungeon layout
    python main.py --smoke-test    # headless render/logic smoke test
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import sys


def run_tool(key: str, argv: list[str]) -> int:
    """One entry of the start menu; ``argv`` goes to the tool itself.

    The imports are spelled out so that PyInstaller bundles every tool.
    """
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    if key in ("floor", "weapon-fit"):
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    if key == "dojo":
        from tools.dojo.runner import main as tool
    elif key == "new-floor":
        from helper.new_floor_viewer_main import main as tool
    elif key == "floor":
        from helper.seed_map_viewer import main as tool
    elif key == "items":
        from helper.item_viewer import main as tool
    elif key == "entities":
        from helper.entity_viewer import main as tool
    elif key == "icons":
        from helper.icon_viewer import main as tool
    elif key == "editor":
        from helper.model_editor import main as editor_main

        def tool(_argv):
            return editor_main()
    elif key == "weapon-fit":
        from helper.weapon_fit_harness import main as tool
        argv = argv or ["--gui"]
    elif key == "spawn-audit":
        from tools.spawn_audit.runner import main as tool
        argv = argv or ["--visual"]
    else:
        print(f"Ismeretlen eszköz: {key}")
        return 2
    return int(tool(argv) or 0)


def write_error_log() -> None:
    """Keep the traceback: the windowed program has no console to print to."""
    import traceback
    from game import __version__
    from game.ui.launcher import error_log
    try:
        error_log().write_text(
            f"v{__version__} {sys.platform}\n{traceback.format_exc()}",
            encoding="utf-8")
    except OSError:
        pass


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Shattered Baldurs' Dungeon")
    parser.add_argument("--seed", type=int, default=None, help="deterministic dungeon seed")
    parser.add_argument("--play", action="store_true",
                        help="skip the start menu and open the game")
    parser.add_argument("--fullscreen", action="store_true",
                        help="start in borderless fullscreen mode (F11 toggles)")
    parser.add_argument("--smoke-test", action="store_true",
                        help="render 90 frames with a dummy video driver and exit")
    parser.add_argument("--headless", action="store_true",
                        help="force SDL dummy video driver")
    parser.add_argument("--build-exe", action="store_true",
                        help="build the native executable into the project root")
    parser.add_argument("--seed-viewer", "--floor-viewer", dest="seed_viewer",
                        action="store_true",
                        help="open the 26-floor 3D seed viewer helper")
    parser.add_argument("--new-floor-viewer", action="store_true",
                        help="interactive NewFloorViewer: controllable hero, "
                             "all floors, endless stamina, invulnerability")
    parser.add_argument("--dojo", action="store_true",
                        help="training hall: dummies, free shop, damage board")
    parser.add_argument("--depth", type=int, default=1,
                        help="starting floor for --new-floor-viewer (1..26)")
    parser.add_argument("--item-viewer", action="store_true",
                        help="open the standalone every-item 3D viewer")
    parser.add_argument("--icon-viewer", action="store_true",
                        help="open the shortcut-icon viewer")
    parser.add_argument("--build-viewers", action="store_true",
                        help="build all targets (target all), including "
                             "ShatteredNewFloorViewer (new_floor)")
    parser.add_argument("--weapon-fit", action="store_true",
                        help="open the standalone weapon-fit harness "
                             "(hilt annotation + self-harm cut detector)")
    parser.add_argument("--sim-datetime", default=None,
                        help="audit/verification only: simulate local date/time "
                             "for main-menu weather, e.g. '2026-01-15 02:00'; "
                             "ignored in live play unless this flag is given")
    parser.add_argument("--weather-fps-audit", action="store_true",
                        help="audit/verification only: run the real-display "
                             "main-menu weather FPS benchmark and write JSON")
    parser.add_argument("--bench-presentation", choices=("window", "fullscreen"),
                        default="window")
    parser.add_argument("--bench-width", type=int, default=1920)
    parser.add_argument("--bench-height", type=int, default=1080)
    parser.add_argument("--bench-effect", choices=("snow", "blizzard"),
                        default="blizzard")
    parser.add_argument("--bench-precipitation", type=int, default=100)
    parser.add_argument("--bench-warmup", type=int, default=90)
    parser.add_argument("--bench-frames", type=int, default=300)
    parser.add_argument("--bench-uncapped-frames", type=int, default=180)
    parser.add_argument("--bench-out", default=None)
    return parser.parse_args(argv)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--tool"]:
        try:
            return run_tool(argv[1] if len(argv) > 1 else "", argv[2:])
        except Exception as exc:
            write_error_log()
            print(f"Nem sikerult elinditani az eszkozt: {exc}")
            return 1
    if len(argv) == 2 and argv[0] == "--trial-start":
        # A freshly downloaded version, started once before it is installed.
        from game import updater
        return updater.trial(argv[1])
    # ``--launch NAME``: the menu, as if that tool had just been picked.
    picked = argv[1] if argv[:1] == ["--launch"] and len(argv) == 2 else None
    if argv and picked is None:
        return run_main(argv)
    # Without arguments: the start menu, again after a game that failed.
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    try:
        from game.ui import launcher
    except ImportError as exc:
        print(f"Hiányzó csomag ({exc}). "
              "Telepítsd: python -m pip install -r requirements.txt")
        return 1
    message = launcher.run_tool(picked) if picked in launcher.TOOLS else ""
    while launcher.run(message) == launcher.GAME:
        try:
            code = run_main(["--play"])
        except Exception:
            write_error_log()
            code = 1
        if code == 0:
            return 0
        message = f"A játék hibával leállt. Részletek: {launcher.error_log()}"
    return 0


def run_main(argv: list[str]) -> int:
    args = parse_args(argv)
    if args.build_exe:
        from helper.build_exe import main as build_main
        return build_main(["--build", "--target", "game"])
    if args.build_viewers:
        from helper.build_exe import main as build_main
        return build_main(["--build", "--target", "all"])
    if args.item_viewer:
        from helper.item_viewer import main as item_main
        return item_main([])
    if args.icon_viewer:
        from helper.icon_viewer import main as icon_main
        return icon_main([])
    if args.seed_viewer:
        from helper.seed_map_viewer import main as viewer_main
        viewer_args = ["--seed", str(args.seed)] if args.seed is not None else []
        return viewer_main(viewer_args)
    if args.dojo:
        from tools.dojo.runner import main as dojo_main
        return dojo_main(["--smoke-test"] if args.smoke_test else [])
    if args.weapon_fit:
        from helper.weapon_fit_harness import main as fit_main
        return fit_main(["--gui"])
    if args.weather_fps_audit:
        if not args.bench_out:
            print("A --weather-fps-audit módhoz --bench-out kell.")
            return 2
        from helper.weather_fps_bench import main as bench_main
        return bench_main([
            "--presentation", args.bench_presentation,
            "--width", str(args.bench_width),
            "--height", str(args.bench_height),
            "--effect", args.bench_effect,
            "--precipitation", str(args.bench_precipitation),
            "--warmup", str(args.bench_warmup),
            "--frames", str(args.bench_frames),
            "--uncapped-frames", str(args.bench_uncapped_frames),
            "--out", args.bench_out,
        ])
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    if args.smoke_test or args.headless:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    try:
        import pygame  # noqa: F401
    except ImportError:
        print("A pygame hiányzik. Telepítsd: python -m pip install -r requirements.txt")
        return 1

    from game import hang_log
    from game.game import Game

    try:
        game = Game(seed=args.seed, fullscreen=args.fullscreen,
                    simulated_datetime=args.sim_datetime,
                    allow_weather_simulation=bool(args.sim_datetime))
    except Exception as exc:  # pragma: no cover - helpful on misconfigured systems
        write_error_log()
        print(f"Nem sikerult elinditani a jatekot: {exc}")
        return 1

    if args.new_floor_viewer:
        game.start_floor_viewer(depth=args.depth, seed=args.seed)
        if args.smoke_test:
            game.run(max_frames=90)
            print(f"NewFloorViewer smoke OK - floor={game.floor}, "
                  f"zone={game.level.zone.name}, hp={game.player.hp}/{game.player.max_hp}, "
                  f"stamina={game.player.stamina:.0f}/{game.player.max_stamina}, "
                  f"godmode={game.godmode}, viewer={game.floor_viewer}, seed={game.seed}")
            return 0
        game.run()
        return 0

    if args.smoke_test:
        # Render one main-menu frame so the smoke test also proves that the
        # bundled fonts and the weather config resolve in frozen mode.
        try:
            game.menu.time = 1.0
            game.menu.update(1.0 / 60.0)
            game.draw()
            print(f"Menu scene OK - {game.menu.backdrop.label()}, "
                  f"holiday={game.menu.backdrop.holiday}, "
                  f"config={game.menu.weather_service.config_path}")
        except Exception as exc:  # pragma: no cover - diagnostic only
            print(f"Menu scene ERROR - {exc}")
        game.start_new_game("harcos", seed=args.seed)
        game.run(max_frames=90)
        print(f"Smoke test OK - floor={game.floor}, zone={game.level.zone.name}, "
              f"entities={len(game.level.entities)}, seed={game.seed}")
        return 0

    hang_log.start()
    try:
        game.run()
    finally:
        hang_log.stop()
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main())
