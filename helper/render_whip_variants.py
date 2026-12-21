"""Render the three whip variants side by side for comparison.

Outputs:
  * ``docs/whip_variants/comparison_sheet.png`` - rows A/B/C, columns:
    inventory icon, ground model, then the held whip during idle, windup,
    strike, snap and recovery.
  * ``docs/whip_variants/<variant>_<pose>.png`` - full 1280x720 screenshots.

Run:  python helper/render_whip_variants.py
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

from game import whip_settings  # noqa: E402
from game.data.items import WEAPONS, item_display_color, item_visual  # noqa: E402
from game.game import Game  # noqa: E402
from game.render3d.preview import draw_item_preview  # noqa: E402

OUT = ROOT / "docs" / "whip_variants"
POSES = (
    ("idle", None),
    ("windup", 0.16),
    ("strike", 0.50),
    ("snap", 0.68),
    ("recovery", 0.90),
)
SEED = 4242


def _preview_tile(sprite: str, color, size: int = 210, ground: bool = False):
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    surface.fill((26, 22, 19, 255))
    pygame.draw.rect(surface, (76, 62, 44), surface.get_rect(), 2)
    draw_item_preview(surface, pygame.Rect(10, 10, size - 20, size - 20),
                      sprite, color, 0.55, relative=ground)
    return surface


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    game = Game(seed=SEED)
    game.start_new_game("harcos", seed=SEED)
    game.load_floor(1)
    player = game.player
    player.weapon_key = "whip"
    player.add_item("whip", 1)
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
    camera.distance = 4.6
    camera.target_distance = 4.6
    camera.pitch_deg = 30.0
    game.renderer.focus(player)

    cell_w, cell_h = 230, 250
    sheet = pygame.Surface((cell_w * (2 + len(POSES)), cell_h * 4 + 26))
    sheet.fill((30, 25, 21))
    font = pygame.font.Font(None, 26)
    small = pygame.font.Font(None, 22)
    title = font.render("Ostor variánsok: A / B / C", True, (232, 214, 170))
    sheet.blit(title, (14, 4))

    color = WEAPONS["whip"].color
    for row, variant in enumerate(whip_settings.VARIANTS):
        whip_settings.set_whip_variant(variant)
        sprite = item_visual("whip")
        icon = _preview_tile(sprite, color)
        ground = _preview_tile(sprite, color, ground=True)
        y = 26 + row * cell_h
        label = font.render(
            f"{variant} - {whip_settings.VARIANT_NAMES[variant]}", True,
            (244, 224, 170))
        sheet.blit(label, (14, y + 4))
        sheet.blit(icon, (10, y + 30))
        sheet.blit(small.render("Ikon", True, (210, 190, 150)),
                   (10 + 74, y + 222))
        sheet.blit(ground, (10 + cell_w, y + 30))
        sheet.blit(small.render("Földi modell (LOD0)", True, (210, 190, 150)),
                   (10 + cell_w + 30, y + 222))

        for col, (pose_name, progress) in enumerate(POSES):
            player.pending = (None if progress is None
                              else types.SimpleNamespace(progress=progress))
            game.draw()
            shot = OUT / f"{variant}_{pose_name}.png"
            pygame.image.save(game.canvas, str(shot))
            # Crop a close view around the hero for the overview sheet.
            hero = camera.project((player.x / 32.0, player.y / 32.0, 0.78))
            cx = int(hero[0]) if hero is not None else 450
            cy = int(hero[1]) if hero is not None else 250
            crop = pygame.Rect(cx - 110, cy - 135, 220, 240)
            crop.clamp_ip(game.canvas.get_rect())
            piece = game.canvas.subsurface(crop).copy()
            x = 10 + (2 + col) * cell_w
            sheet.blit(piece, (x, y + 30))
            sheet.blit(small.render(pose_name, True, (210, 190, 150)),
                       (x + 74, y + 222))
        player.pending = None

    whip_settings.reset_whip_variant()
    sheet_path = OUT / "comparison_sheet.png"
    pygame.image.save(sheet, str(sheet_path))
    print(f"comparison sheet: {sheet_path}")
    print(f"screenshots: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
