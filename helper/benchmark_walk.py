"""Frame times while the hero walks from room to room.

    python helper/benchmark_walk.py --floors 2,8,18,25 --seconds 5

The window stays hidden by default; ``--window`` shows it on the real screen,
``--plain`` measures without a screen driver (no graphics card).
Every frame counts in full: game logic, 3D, interface and the final scaling.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def walk(floor: int, seed: int, seconds: float, size: tuple[int, int], shown: bool = False) -> dict:
    import pygame

    from game.config import TILE
    from game.core.world import FLOOR
    from game.game import Game

    if not shown and os.environ.get("SDL_VIDEODRIVER") != "dummy":
        # The card needs a real screen driver; the window itself stays hidden.
        real = pygame.display.set_mode
        pygame.display.set_mode = lambda area=(0, 0), flags=0, *rest, **more: real(area or size, pygame.HIDDEN)
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    game.audio.muted = True
    game.load_floor(floor, intro=False)
    game.cutscene = None
    game.screen = pygame.display.set_mode(size, 0 if shown else pygame.HIDDEN)
    game.go_live()
    hero, rng = game.player, random.Random(3)
    hero.max_hp = hero.hp = 10 ** 7
    dt = 1 / 60
    for _ in range(90):             # the savings settle in the first second
        started = time.perf_counter()
        game.popup = game.transition = None
        game.update(dt)
        game.draw()
        game.show_frame()
        game.renderer.load.note((time.perf_counter() - started) * 1000.0)
    spent = []
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        if not game.path:
            room = rng.choice(game.level.rooms)
            free = [(x, y) for x in range(room.x, room.x + room.w)
                    for y in range(room.y, room.y + room.h)
                    if game.level.tile(x, y) == FLOOR
                    and not game.level.is_solid_tile(x, y)]
            if free:
                x, y = rng.choice(free)
                game._set_path(((x + 0.5) * TILE, (y + 0.5) * TILE))
        game.popup = game.transition = None
        game.shop_open = game.paused = False
        hero.statuses.clear_all()
        if game.floor != floor:
            game.load_floor(floor, intro=False)
        pygame.event.pump()
        started = time.perf_counter()
        game.update(dt)
        game.draw()
        game.show_frame()
        spent.append((time.perf_counter() - started) * 1000.0)
        game.renderer.load.note(spent[-1])
    spent.sort()

    def share(part: float) -> float:
        return round(spent[min(len(spent) - 1, int(len(spent) * part))], 1)

    return {"floor": floor, "frames": len(spent),
            "mean_ms": round(statistics.fmean(spent), 1), "p50_ms": share(0.5),
            "p95_ms": share(0.95), "p99_ms": share(0.99), "max_ms": round(spent[-1], 1),
            "card": getattr(game.renderer.gpu, "name", ""), "saving": game.renderer.load.level,
            "median_fps": round(1000.0 / max(0.1, share(0.5)))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--floors", default="2,8,13,18,23")
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--plain", action="store_true", help="no screen driver, processor only")
    parser.add_argument("--window", action="store_true", help="measure on the real screen")
    args = parser.parse_args()
    if args.plain:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    # The player's own saves and settings stay untouched.
    folder = tempfile.mkdtemp(prefix="sbd_walk_")
    os.environ["DOTEYE_SAVE_DIR"] = os.environ["DOTEYE_SETTINGS_DIR"] = folder
    for floor in (int(part) for part in args.floors.split(",")):
        print(json.dumps(walk(floor, args.seed, args.seconds, (args.width, args.height), args.window)),
              flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
