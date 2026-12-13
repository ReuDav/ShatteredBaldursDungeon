"""Shattered Baldurs' Dungeon - native desktop entry point.

Usage
-----
    python main.py                 # normal game window
    python main.py --seed 4242     # reproducible dungeon layout
    python main.py --smoke-test    # headless render/logic smoke test
"""

from __future__ import annotations

import argparse
import os
import sys


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Shattered Baldurs' Dungeon")
    parser.add_argument("--seed", type=int, default=None, help="deterministic dungeon seed")
    parser.add_argument("--smoke-test", action="store_true",
                        help="render 90 frames with a dummy video driver and exit")
    parser.add_argument("--headless", action="store_true",
                        help="force SDL dummy video driver")
    parser.add_argument("--build-exe", action="store_true",
                        help="build the native executable into the project root")
    parser.add_argument("--seed-viewer", "--floor-viewer", dest="seed_viewer",
                        action="store_true",
                        help="open the 26-floor 3D seed viewer helper")
    parser.add_argument("--item-viewer", action="store_true",
                        help="open the standalone every-item 3D viewer")
    parser.add_argument("--icon-viewer", action="store_true",
                        help="open the shortcut-icon viewer")
    parser.add_argument("--build-viewers", action="store_true",
                        help="build the floor and item viewer executables too")
    return parser.parse_args(argv)


def main(argv=None) -> int:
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
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    if args.smoke_test or args.headless:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    try:
        import pygame  # noqa: F401
    except ImportError:
        print("A pygame hiányzik. Telepítsd: python -m pip install -r requirements.txt")
        return 1

    from game.game import Game

    try:
        game = Game(seed=args.seed)
    except Exception as exc:  # pragma: no cover - helpful on misconfigured systems
        print(f"Nem sikerult elinditani a jatekot: {exc}")
        return 1

    if args.smoke_test:
        game.start_new_game("harcos", seed=args.seed)
        game.run(max_frames=90)
        print(f"Smoke test OK - floor={game.floor}, zone={game.level.zone.name}, "
              f"entities={len(game.level.entities)}, seed={game.seed}")
        return 0

    game.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
