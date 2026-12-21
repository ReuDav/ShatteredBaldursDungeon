"""Debug/verification view: every weapon's held idle and attack poses.

For every weapon in the database the hero is rendered headless in five poses:
idle, windup, strike/snap, follow-through and recovery.  The crops are packed
into ``docs/weapon_pose/sheet_1.png`` ... ``sheet_4.png`` with a text report
``docs/weapon_pose/grip_report.txt`` containing each weapon's grip anchor,
axis, tilt and recovery time.

Run:  python helper/render_weapon_pose_sheet.py
"""

from __future__ import annotations

import os
import sys
import types
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from game.data.items import WEAPONS  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d import weapon_pose as wp  # noqa: E402
from game.render3d.models import build_weapon_in_hand  # noqa: E402

OUT = ROOT / "docs" / "weapon_pose"
PHASES = (
    ("idle", None),
    ("windup", 0.22),
    ("strike", 0.54),
    ("follow", 0.63),
    ("recovery", 0.90),
)
PER_SHEET = 16
CROP_W, CROP_H = 210, 150
CELL_W, CELL_H = 210, 160


def _crop_around_hero(game) -> pygame.Surface:
    camera = game.renderer.camera
    player = game.player
    hero = camera.project((player.x / 32.0, player.y / 32.0, 0.82))
    cx = int(hero[0]) if hero is not None else 450
    cy = int(hero[1]) if hero is not None else 250
    rect = pygame.Rect(cx - CROP_W // 2, cy - CROP_H // 2 - 12, CROP_W, CROP_H)
    rect.clamp_ip(game.canvas.get_rect())
    return game.canvas.subsurface(rect).copy()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    game = Game(seed=4242)
    game.start_new_game("harcos", seed=4242)
    game.load_floor(1)
    player = game.player
    player.facing = (0.0, 1.0)
    player.moving = False
    game.show_inventory = False
    game.shop_open = False
    game.mouse_pos = (0, 0)
    game.toast_text = ""
    game.toast_timer = 0.0
    if game.level is not None:
        game.level.update_fov(player.x, player.y, force=True)
    camera = game.renderer.camera
    camera.distance = camera.target_distance = 4.2
    camera.pitch_deg = 30.0
    game.renderer.focus(player)

    font = pygame.font.Font(None, 18)
    small = pygame.font.Font(None, 16)
    report: list[str] = []
    keys = list(WEAPONS)
    pages = [keys[i:i + PER_SHEET] for i in range(0, len(keys), PER_SHEET)]

    for page_index, page_keys in enumerate(pages, start=1):
        sheet = pygame.Surface((CELL_W * (1 + len(PHASES)), CELL_H * len(page_keys) + 28))
        sheet.fill((28, 24, 20))
        sheet.blit(font.render(
            f"Fegyver kézpozíciók és támadási fázisok ({page_index}/{len(pages)})",
            True, (232, 214, 170)), (10, 5))
        for col, (name, _p) in enumerate(PHASES):
            x = CELL_W + col * CELL_W
            sheet.blit(small.render(name, True, (210, 190, 150)), (x + 4, 12))
        for row, key in enumerate(page_keys):
            spec = wp.grip_spec(key)
            mesh = build_weapon_in_hand(key, WEAPONS[key].color)
            zs = [v[2] for v in mesh.vertices]
            report.append(
                f"{key:20s} family={spec['family']:15s} anchor={spec['anchor']} "
                f"axis={spec['axis']} tilt=({spec['tilt'][0]:.2f},{spec['tilt'][1]:.2f}) "
                f"two_hand={int(spec['two_handed'])} recovery={spec['recovery_s']:.2f}s "
                f"held_z=({min(zs):.3f},{max(zs):.3f})")
            player.weapon_key = key
            player.pending = None
            game.renderer._swing_track = None
            y = 28 + row * CELL_H
            sheet.blit(font.render(key, True, (244, 224, 170)), (6, y + 4))
            sheet.blit(small.render(spec["family"], True, (200, 180, 140)),
                       (6, y + 22))
            for col, (_name, progress) in enumerate(PHASES):
                player.pending = (None if progress is None
                                  else types.SimpleNamespace(progress=progress))
                game.renderer._swing_track = None
                game.draw()
                piece = _crop_around_hero(game)
                sheet.blit(piece, (CELL_W + col * CELL_W, y + 2))
                label = _name if progress is None else f"{_name} {progress:.2f}"
                sheet.blit(small.render(label, True, (180, 165, 135)),
                           (CELL_W + col * CELL_W + 4, y + 2))
            player.pending = None
        path = OUT / f"sheet_{page_index}.png"
        pygame.image.save(sheet, str(path))
        print("sheet:", path)
    (OUT / "grip_report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("report:", OUT / "grip_report.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
