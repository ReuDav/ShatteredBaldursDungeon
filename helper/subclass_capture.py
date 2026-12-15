"""Capture check screenshots for the Tengu mask, Gladiator and Kensai.

Usage:
    python helper/subclass_capture.py

Headless (SDL dummy): starts in-memory runs only, never writes a save file.
Output goes to ``docs/subclass_check``.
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

from game.config import TILE  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.core.world import FLOOR  # noqa: E402
from game.game import Game  # noqa: E402

SEED = 4242


def _new_game() -> Game:
    game = Game(seed=SEED)
    game.start_new_game("harcos", seed=SEED)
    game.log.clear()
    game.toast_text = ""
    game.toast_timer = 0.0
    game.fps = 60.0
    game.mouse_pos = (-100.0, -100.0)
    game.player.facing = (0.0, 1.0)
    game.player.moving = False
    game.level.update_fov(game.player.x, game.player.y, force=True)
    game.renderer.reset_level()
    game.renderer.focus(game.player)
    game._sync_camera(0.0)
    return game


def _capture(game: Game, path: Path) -> None:
    game.draw()
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(game.canvas, str(path))
    print(f"{path.relative_to(ROOT)}: {path.stat().st_size} byte")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "docs" / "subclass_check"))
    args = parser.parse_args(argv)
    output = Path(args.out).resolve()

    # 1) Tengu mask on the floor in front of the hero.
    game = _new_game()
    camera = game.renderer.camera
    camera.distance = 3.0
    camera.target_distance = 3.0
    camera.set_pitch(30.0)
    camera.yaw = math.radians(0.0)
    game.level.drop_item("tengu_mask", "consumable",
                         game.player.x + 1.2 * TILE, game.player.y + 0.2 * TILE)
    game._sync_camera(0.0)
    _capture(game, output / "mask_on_floor.png")

    # 1b) Close-up views of the dropped mask (>= 150 faces, black T slit).
    game = _new_game()
    player = game.player
    ptx, pty = int(player.x // TILE), int(player.y // TILE)
    spot = None
    for dx in (2, 3, 1):
        for dy in (0, -1, 1, -2, 2):
            if game.level.tile(ptx + dx, pty + dy) == FLOOR:
                spot = (ptx + dx, pty + dy)
                break
        if spot:
            break
    assert spot is not None, "no floor tile near the hero for the mask close-up"
    mx, my = (spot[0] + 0.5) * TILE, (spot[1] + 0.5) * TILE
    game.level.drop_item("tengu_mask", "consumable", mx, my)
    game.level.update_fov(player.x, player.y, force=True)
    camera = game.renderer.camera
    camera.mode = "free"
    camera.snap_to(mx / TILE, my / TILE)
    camera.distance = 0.95
    camera.target_distance = 0.95
    camera.set_pitch(12.0)
    camera.yaw = math.radians(0.0)
    game._sync_camera(0.0)
    _capture(game, output / "mask_closeup_front.png")
    camera.set_pitch(22.0)
    camera.yaw = math.radians(35.0)
    camera.distance = 1.05
    camera.target_distance = 1.05
    game._sync_camera(0.0)
    _capture(game, output / "mask_closeup_angle.png")

    # 2) Mask choice popup over the backpack.
    game = _new_game()
    game.player.add_item("tengu_mask", 1)
    game.show_inventory = True
    game._use_item("tengu_mask")
    _capture(game, output / "mask_choice_popup.png")
    game.close_popup()

    # 3) Mask row in the backpack with the tooltip.
    game.show_inventory = True
    game.hud.inventory_page = 0
    # Draw once to learn the row rectangles, then hover the mask row.
    game.draw()
    for rect, kind, key, _label in game.hud.inventory_rows:
        if key == "tengu_mask":
            game.mouse_pos = rect.center
            break
    _capture(game, output / "mask_in_backpack.png")

    # 4) Gladiator combo bar (..6, 6 stacks -> combos 1-2 open).
    game = _new_game()
    game.player.add_item("tengu_mask", 1)
    game._use_item("tengu_mask")
    game._popup_choice("gladiator")
    game.show_inventory = False
    game.player.combo_stacks = 6
    game.player.combo_timer = 5.2
    game.renderer.focus(game.player)
    game._sync_camera(0.0)
    _capture(game, output / "gladiator_combo_bar.png")

    # 5) Kensai proficiency popup with every rank name and yellow dots.
    game = _new_game()
    game.player.add_item("tengu_mask", 1)
    game._use_item("tengu_mask")
    game._popup_choice("kensai")
    game.player.weapon_proficiency = {
        "dagger": 1,           # Tanonc
        "short_sword": 2,      # Gyakorlott
        "long_sword": 3,       # Haladó
        "two_handed_sword": 4, # Mester
        "blunt": 5,            # Nagymester
    }
    game.player.proficiency_points = 1
    _capture(game, output / "kensai_proficiency.png")
    game.player.proficiency_points = 0
    game.proficiency_menu = False
    game.paused = False
    game.player.proficiency_pending = False

    # 6) Kensai backpack: red X on armour/helmet slots and Kai on the bar.
    game.mouse_pos = (-100.0, -100.0)
    game.show_inventory = True
    _capture(game, output / "kensai_inventory.png")
    game.show_inventory = False
    game.mouse_pos = (-100.0, -100.0)
    game.toast_text = ""
    game.toast_timer = 0.0

    # 7) Kai activation: red KAI!!! shout and the burning weapon.
    cam = game.renderer.camera
    cam.distance = 3.1
    cam.target_distance = 3.1
    cam.set_pitch(18.0)
    cam.yaw = math.radians(25.0)
    game._sync_camera(0.0)
    game.player.cooldowns.pop("kai", None)
    game.engine.begin_ability("kai")
    for _ in range(5):
        game.engine.update(0.05)
    game.engine.add_floating(game.player.x, game.player.y - 34, "KAI!!!",
                             (226, 38, 38))
    game.player.statuses.add(make_effect("kai", duration=10.0))
    _capture(game, output / "kensai_kai.png")

    # 8) Yog-Dzewa at its 0.65 model scale on the final arena floor.
    game = _new_game()
    game.load_floor(26, intro=True)
    game.log.clear()
    game.toast_text = ""
    game.toast_timer = 0.0
    yog = next((e for e in game.level.entities
                if getattr(e, "sprite", "") == "yog"), None)
    assert yog is not None, "Yog-Dzewa is missing from floor 26"
    # Stand the hero close to the boss so the arena lights come on, but keep
    # the free camera centred on Yog-Dzewa itself.
    game.player.x = yog.x + 2.4 * TILE
    game.player.y = yog.y + 1.2 * TILE
    game.level.update_fov(game.player.x, game.player.y, force=True)
    cam = game.renderer.camera
    cam.mode = "free"
    cam.snap_to(yog.x / TILE, yog.y / TILE)
    cam.distance = 3.2
    cam.target_distance = 3.2
    cam.set_pitch(28.0)
    cam.yaw = math.radians(-16.0)
    game._sync_camera(0.0)
    _capture(game, output / "yog_dzewa_065.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
