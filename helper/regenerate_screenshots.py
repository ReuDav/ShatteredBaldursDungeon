"""Regenerate the README screenshots from the live UI, headless.

The three images in ``docs/`` are not hand-painted: this tool starts the real
game with the SDL dummy video driver, drives it into a fixed state and saves
the logical canvas, so the pictures follow every UI change.

Screenshots
-----------
``docs/screenshot.png``           floor 5, next to the Goo boss
``docs/screenshot_menu.png``      the class-choice screen
``docs/screenshot_inventory.png`` the equipment/backpack view with a tooltip

Usage
-----
    python helper/regenerate_screenshots.py
    python helper/regenerate_screenshots.py --seed 4242 --only inventory

The script never writes a save file.  ``--seed`` keeps the dungeon layout and
the potion colours stable between runs.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Headless must be set before pygame touches a driver.
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.game import Game  # noqa: E402

DEFAULT_SEED = 4242
SCREENSHOTS = ("game", "menu", "inventory")


def _new_game(seed: int, floor: int = 1) -> Game:
    """Start a deterministic run and silence the start-up toast."""
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    # The first-floor intro line would contradict a deeper floor in the log.
    game.log.clear()
    game.load_floor(floor, intro=True)
    game.toast_text = ""
    game.toast_timer = 0.0
    game.fps = float(60)
    game.mouse_pos = (0.0, 0.0)
    return game


def _open_floor_score(level, x: float, y: float, tiles: int = 6) -> int:
    """Count walkable tiles around a point: the camera wants open space."""
    score = 0
    cx, cy = int(x // TILE), int(y // TILE)
    for tx in range(cx - tiles, cx + tiles + 1):
        for ty in range(cy - tiles, cy + tiles + 1):
            if (tx - cx) ** 2 + (ty - cy) ** 2 <= tiles * tiles \
                    and level.is_on_floor((tx + 0.5) * TILE, (ty + 0.5) * TILE, 11):
                score += 1
    return score


def _stand_near_boss(game: Game) -> bool:
    """Put the hero a few tiles from the boss, facing the open room."""
    level, player = game.level, game.player
    boss = getattr(level, "boss", None)
    if boss is None:
        return False
    best: tuple[int, float, float] | None = None
    for tiles in (5, 6, 4, 7):
        for angle in range(0, 360, 20):
            rad = math.radians(angle)
            x = boss.x + math.cos(rad) * tiles * TILE
            y = boss.y + math.sin(rad) * tiles * TILE
            if not level.can_stand(x, y, player.radius):
                continue
            if not level.has_los((x, y), (boss.x, boss.y)):
                continue
            score = _open_floor_score(level, x, y)
            if best is None or score > best[0]:
                best = (score, x, y)
    if best is None:
        return False
    _score, player.x, player.y = best
    return True


def _refresh_view(game: Game) -> None:
    """Recompute fog of war and snap the camera after a teleport."""
    game.level.update_fov(game.player.x, game.player.y, force=True)
    game.renderer.reset_level()
    game.renderer.focus(game.player)
    game._sync_camera(0.0)


def _capture(game: Game, path: Path) -> None:
    game.draw()
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(game.canvas, str(path))
    print(f"{path.relative_to(ROOT)}: {path.stat().st_size} byte")


def draw_game(seed: int, out: Path) -> None:
    game = _new_game(seed, floor=5)
    _stand_near_boss(game)
    _refresh_view(game)
    # A tight BG-style framing: the default pull-back leaves too much fog.
    game.renderer.camera.distance = 7.5
    game.renderer.camera.target_distance = 7.5
    game._sync_camera(0.0)
    _capture(game, out / "screenshot.png")


def draw_menu(seed: int, out: Path) -> None:
    game = Game(seed=seed)
    game.mode = "menu"
    game.state = "menu"
    game.menu.state = "classes"
    game.menu.selected = "harcos"
    game.menu.time = 0.4
    game.toast_text = ""
    game.toast_timer = 0.0
    _capture(game, out / "screenshot_menu.png")


def draw_inventory(seed: int, out: Path) -> None:
    game = _new_game(seed)
    if game.player.item_count("holy_water") == 0:
        game._give_item("holy_water")
    game.toast_text = ""
    game.toast_timer = 0.0
    game.show_inventory = True
    game.paused = False
    _refresh_view(game)
    # First pass builds the hit boxes, the second one shows the hover tooltip.
    game.draw()
    row = next((item for item in game.hud.inventory_rows
                if item[1] == "consumable" and item[2].startswith("holy_water")),
               None)
    if row is None:
        row = next((item for item in game.hud.inventory_rows
                    if item[1] == "consumable"), None)
    if row is None:
        raise RuntimeError("Nincs fogyóeszköz a hátizsákban: nincs mit hoverelni.")
    game.mouse_pos = (float(row[0].centerx), float(row[0].centery))
    _capture(game, out / "screenshot_inventory.png")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="README képek újragenerálása")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED,
                        help="dungeon seed (alapértelmezés: 4242)")
    parser.add_argument("--out", default=str(ROOT / "docs"),
                        help="célmappa (alapértelmezés: docs/)")
    parser.add_argument("--only", action="append", choices=SCREENSHOTS,
                        help="csak a megadott kép(ek); többször is használható")
    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    wanted = args.only or list(SCREENSHOTS)

    builders = {"game": draw_game, "menu": draw_menu, "inventory": draw_inventory}
    for name in wanted:
        builders[name](args.seed, out)
    print(f"Kész: {len(wanted)} kép a {out} mappában.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
