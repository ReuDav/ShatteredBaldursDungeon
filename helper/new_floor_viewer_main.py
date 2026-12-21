"""Frozen entry point for the interactive NewFloorViewer."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    ROOT = Path(sys.executable).resolve().parent
else:
    ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="NewFloorViewer")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--depth", type=int, default=1,
                        help="starting floor (1..26)")
    parser.add_argument("--smoke-test", action="store_true",
                        help="run 90 frames headless and exit")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.smoke_test:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    try:
        from game.game import Game
    except ImportError as exc:
        if sys.stdout is not None:
            print(f"Import error: {exc}")
        return 1
    game = Game(seed=args.seed)
    game.start_floor_viewer(depth=args.depth, seed=args.seed)
    if args.smoke_test:
        game.run(max_frames=90)
        if sys.stdout is not None:
            print(
                f"NewFloorViewer smoke OK - floor={game.floor}, "
                f"zone={game.level.zone.name}, hp={game.player.hp}/{game.player.max_hp}, "
                f"stamina={game.player.stamina:.0f}/{game.player.max_stamina}, "
                f"godmode={game.godmode}, viewer={game.floor_viewer}, seed={game.seed}"
            )
        return 0
    game.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
