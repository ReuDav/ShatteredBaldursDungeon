"""Capture in-game Horned Helmet checks on the Warrior from several angles.

Usage:
    python helper/horned_helmet_capture.py
    python helper/horned_helmet_capture.py --out docs/horned_helmet_check

The script starts a fresh in-memory run (no save file is written) and saves
the logical game canvas from front, three-quarter, side and back views, plus
the inventory sheet with the helmet equipped.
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

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game.game import Game  # noqa: E402
from game.render3d.helmet_models import horned_helmet as build_horned_helmet  # noqa: E402

SEED = 4242
FLOOR = 1
DISTANCE = 2.35
PITCH_DEG = 10.0
VIEWS = (
    ("front.png", 0.0),
    ("three_quarter.png", 35.0),
    ("side.png", 90.0),
    ("back.png", 180.0),
)


def _new_game() -> Game:
    game = Game(seed=SEED)
    game.start_new_game("harcos", seed=SEED)
    game.log.clear()
    game.load_floor(FLOOR, intro=True)
    game.toast_text = ""
    game.toast_timer = 0.0
    game.fps = 60.0
    game.mouse_pos = (0.0, 0.0)
    game.player.facing = (0.0, 1.0)
    game.player.moving = False
    game.level.update_fov(game.player.x, game.player.y, force=True)
    game.renderer.reset_level()
    game.renderer.focus(game.player)
    return game


def _place_camera(game: Game, yaw_deg: float) -> None:
    camera = game.renderer.camera
    camera.distance = DISTANCE
    camera.target_distance = DISTANCE
    camera.set_pitch(PITCH_DEG)
    camera.yaw = math.radians(yaw_deg)
    game._sync_camera(0.0)


def _capture(game: Game, path: Path) -> None:
    game.draw()
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(game.canvas, str(path))
    print(f"{path.relative_to(ROOT)}: {path.stat().st_size} byte")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "docs" / "horned_helmet_check"))
    args = parser.parse_args(argv)
    output = Path(args.out).resolve()

    mesh = build_horned_helmet()
    print(f"Horned Helmet: {len(mesh.faces)} faces, {len(mesh.parts)} parts")
    game = _new_game()
    assert game.player.helm_key == "horned_helmet"

    for name, yaw_deg in VIEWS:
        _place_camera(game, yaw_deg)
        _capture(game, output / name)

    _place_camera(game, 0.0)
    game.show_inventory = True
    _capture(game, output / "inventory.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
