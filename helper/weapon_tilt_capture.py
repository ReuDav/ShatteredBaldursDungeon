"""Capture check screenshots for weapon tilt, grip and two-handed poses.

Usage:
    python helper/weapon_tilt_capture.py
    python helper/weapon_tilt_capture.py --out docs/weapon_tilt_check

The script runs a fresh in-memory game (no save file is written) with SDL's
dummy driver and writes contact sheets plus two normal-view game frames into
``docs/weapon_tilt_check``.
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

from game.core.dice_and_rules import Dice  # noqa: E402
from game.core.entities import AttackStyle, PendingAttack  # noqa: E402
from game.core.status import make_effect  # noqa: E402
from game.game import Game  # noqa: E402

SEED = 4242
CELL_W, CELL_H = 240, 205
CROP_W, CROP_H = 420, 380
YAWS = (0.0, 45.0, 315.0, 180.0)
ATTACK_STEPS = (0.08, 0.28, 0.42, 0.70, 0.94)
_LABEL_FONT = None


def _font():
    global _LABEL_FONT
    if _LABEL_FONT is None:
        _LABEL_FONT = pygame.font.Font(None, 22)
    return _LABEL_FONT


def _new_game(weapon_key: str, distance: float = 2.6,
              pitch: float = 28.0) -> Game:
    game = Game(seed=SEED)
    game.start_new_game("harcos", seed=SEED)
    game.log.clear()
    game.toast_text = ""
    game.toast_timer = 0.0
    game.fps = 60.0
    game.mouse_pos = (-100.0, -100.0)
    game.player.weapon_key = weapon_key
    game.player.facing = (0.0, 1.0)
    game.player.moving = False
    game.player.pending = None
    game.level.update_fov(game.player.x, game.player.y, force=True)
    game.renderer.reset_level()
    game.renderer.focus(game.player)
    camera = game.renderer.camera
    camera.distance = distance
    camera.target_distance = distance
    camera.set_pitch(pitch)
    camera.yaw = math.radians(0.0)
    game._sync_camera(0.0)
    return game


def _place_yaw(game: Game, yaw_deg: float) -> None:
    game.renderer.camera.yaw = math.radians(yaw_deg)
    game._sync_camera(0.0)


def _set_attack(game: Game, progress: float) -> None:
    style = AttackStyle("weapon", Dice(1, 6, 0), 0.2, 0.5, 1.0)
    game.player.pending = PendingAttack(
        style=style, timer=(1.0 - progress), duration=1.0)


def _snapshot(game: Game) -> pygame.Surface:
    game.draw()
    return game.canvas.copy()


def _cell(game: Game, surface: pygame.Surface, label: str = "") -> pygame.Surface:
    cell = pygame.Surface((CELL_W, CELL_H))
    cell.fill((18, 18, 22))
    player = game.player
    point = game.renderer.camera.project(
        (player.x / 32.0, player.y / 32.0, 0.55))
    cx = int(point[0]) if point is not None else surface.get_width() // 2
    cy = int(point[1]) if point is not None else surface.get_height() // 2
    left = max(0, min(surface.get_width() - CROP_W, cx - CROP_W // 2))
    top = max(0, min(surface.get_height() - CROP_H, cy - CROP_H // 2))
    crop = surface.subsurface(
        pygame.Rect(left, top, CROP_W, CROP_H)).copy()
    crop = pygame.transform.smoothscale(crop, (CELL_W, CELL_H - 22))
    cell.blit(crop, (0, 0))
    if label:
        text = _font().render(label, True, (236, 228, 208))
        cell.blit(text, (6, CELL_H - 20))
    return cell


def _save_sheet(path: Path, rows: list[list[pygame.Surface]]) -> None:
    width = max(len(row) for row in rows) * CELL_W
    sheet = pygame.Surface((width, len(rows) * CELL_H))
    sheet.fill((12, 12, 14))
    for row_index, row in enumerate(rows):
        for col_index, cell in enumerate(row):
            sheet.blit(cell, (col_index * CELL_W, row_index * CELL_H))
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(sheet, str(path))
    print(f"{path.relative_to(ROOT)}: {sheet.get_size()}, {path.stat().st_size} byte")


def _yaw_sheet(path: Path, weapons: list[str]) -> None:
    rows = []
    for weapon in weapons:
        game = _new_game(weapon)
        cells = []
        for yaw in YAWS:
            _place_yaw(game, yaw)
            cells.append(_cell(game, _snapshot(game),
                               f"{weapon}  yaw {int(yaw)}"))
        rows.append(cells)
    _save_sheet(path, rows)


def _attack_sheet(path: Path, weapons: list[str]) -> None:
    rows = []
    for weapon in weapons:
        game = _new_game(weapon, distance=2.5, pitch=26.0)
        _place_yaw(game, 20.0)
        cells = []
        for step in ATTACK_STEPS:
            _set_attack(game, step)
            cells.append(_cell(game, _snapshot(game), f"{weapon}  t={step:.2f}"))
        rows.append(cells)
    _save_sheet(path, rows)


def _size_compare(path: Path) -> None:
    one_hand = ["sword", "longsword", "hand_axe", "mace", "spear"]
    two_hand = ["greatsword", "broadsword", "battle_axe", "greataxe", "glaive"]
    rows = []
    for group in (one_hand, two_hand):
        cells = []
        for weapon in group:
            game = _new_game(weapon, distance=2.4, pitch=25.0)
            _place_yaw(game, 20.0)
            cells.append(_cell(game, _snapshot(game), weapon))
        rows.append(cells)
    _save_sheet(path, rows)


def _kai_sheet(path: Path) -> None:
    cells = []
    for weapon in ("sword", "greatsword"):
        for kai in (False, True):
            game = _new_game(weapon, distance=2.4, pitch=25.0)
            _place_yaw(game, 20.0)
            if kai:
                game.player.statuses.add(make_effect("kai", duration=10.0))
            cells.append(_cell(game, _snapshot(game),
                               f"{weapon}  {'Kai' if kai else 'idle'}"))
    _save_sheet(path, [cells])


def _in_game_frame(path: Path, weapon: str) -> None:
    game = _new_game(weapon, distance=8.5, pitch=34.0)
    _place_yaw(game, 20.0)
    surface = _snapshot(game)
    path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(surface, str(path))
    print(f"{path.relative_to(ROOT)}: {surface.get_size()}, {path.stat().st_size} byte")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(ROOT / "docs" / "weapon_tilt_check"))
    args = parser.parse_args(argv)
    output = Path(args.out).resolve()

    _yaw_sheet(output / "one_handed_tilt_idle.png",
               ["dagger", "sword", "hand_axe", "mace", "spear", "bow", "crossbow"])
    _attack_sheet(output / "one_handed_tilt_attack.png",
                  ["sword", "hand_axe", "mace", "spear", "bow"])
    _yaw_sheet(output / "two_handed_idle_yaws.png",
               ["greatsword", "broadsword", "battle_axe", "greataxe",
                "war_hammer", "glaive", "war_scythe", "quarterstaff"])
    _attack_sheet(output / "two_handed_attack.png",
                  ["greatsword", "greataxe", "war_hammer", "glaive"])
    _size_compare(output / "weapon_size_compare.png")
    _kai_sheet(output / "kai_glow_tilt.png")
    _in_game_frame(output / "in_game_sword.png", "sword")
    _in_game_frame(output / "in_game_greatsword.png", "greatsword")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
