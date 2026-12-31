"""Generate the hand-drawn sepia ink illustrations for the examiner.

Every base item key gets one PNG in ``assets/ui/item_illustrations/``.  Each
picture is a Baldur's Gate style pen-and-ink sketch: silhouettes, crease lines
and cross-hatching in dark sepia on a transparent sheet, so only the ink is
stored and the crumpled parchment of the examiner shows through.

The sketch is derived from the real in-game 3D item model (the same mesh and
tint as the inventory icons), so every drawing matches the item the player
actually carries.  The script also renders a labelled contact sheet to
``docs/item_illustrations_sheet.png``.

Run:  python helper/generate_item_illustrations.py
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

from game.data.items import (  # noqa: E402
    ARMORS, CONSUMABLES, KEYS, SHIELDS, WEAPONS, is_helm, item_display_color,
    item_visual,
)
from game.data.jewelry import JEWELRY  # noqa: E402
from game.data.plants import is_seed, plant_of  # noqa: E402
from game.render3d.models import build_model  # noqa: E402
from game.render3d.preview import _render_item_preview, face_pose  # noqa: E402
from game.ui.item_illustrations import illustration_dir  # noqa: E402

W, H = 420, 480
SUPERSAMPLE = 2
INK = (52, 34, 18)

#: Per-kind model pose.  Weapons read best upright from the front (angle 0),
#: worn gear is shown face-on (half turn), and small props get a light
#: three-quarter turn so their depth is visible.
POSE_BY_KIND = {
    "weapon": 0.0,
    "armor": face_pose("", 0.12),
    "helm": -0.3,
    "shield": face_pose("", 0.12),
    "consumable": 0.35,
    "key": 0.35,
}
#: Flat items whose face tells everything: turned almost to the viewer.
POSE_BY_KEY = dict.fromkeys(("amulet", *JEWELRY), -0.45)
POSE_BY_KEY.update((key, face_pose(key, 0.12)) for key in SHIELDS)


def _blur(array: np.ndarray) -> np.ndarray:
    """3 x 3 box blur for a 2D float array (edge padded)."""
    p = np.pad(array, 1, mode="edge")
    return (p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:]
            + p[1:-1, :-2] + p[1:-1, 1:-1] + p[1:-1, 2:]
            + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]) / 9.0


def _gradient(array: np.ndarray) -> np.ndarray:
    """Sobel-style gradient magnitude of a 2D float array."""
    gx = np.zeros_like(array)
    gy = np.zeros_like(array)
    gx[:, 1:-1] = array[:, 2:] - array[:, :-2]
    gy[1:-1, :] = array[2:, :] - array[:-2, :]
    return np.hypot(gx, gy)


def _render_shaded(key: str, kind: str) -> pygame.Surface:
    """Render the real 3D item model at supersampled size on transparency."""
    size = (W * SUPERSAMPLE, H * SUPERSAMPLE)
    surface = pygame.Surface(size, pygame.SRCALPHA)
    # A seed is pictured as the plant it grows into: that is what tells it apart.
    sprite = f"plant_{plant_of(key)}" if is_seed(key) else item_visual(key)
    mesh = build_model(sprite, tuple(item_display_color(key, None)))
    if mesh.vertices and mesh.faces:
        _render_item_preview(surface, pygame.Rect(0, 0, *size), mesh,
                             POSE_BY_KEY.get(key, POSE_BY_KIND.get(kind, 0.35)),
                             False, None)
    return surface


def sketch_from_shaded(shaded: pygame.Surface) -> pygame.Surface:
    """Turn a shaded model render into a sepia ink-and-hatch drawing."""
    width, height = shaded.get_size()
    rgb = pygame.surfarray.array3d(shaded).astype(np.float32) / 255.0
    alpha = pygame.surfarray.array_alpha(shaded).astype(np.float32) / 255.0
    # surfarray is indexed (x, y); work in (y, x) for readability.
    rgb = np.transpose(rgb, (1, 0, 2))
    alpha = np.transpose(alpha, (1, 0))
    # Drop the preview's soft drop-shadow (very low alpha): the sketch sits
    # directly on the examiner parchment and carries no shadow of its own.
    alpha = np.where(alpha < 0.40, 0.0, alpha)
    opaque = np.clip(alpha, 0.0, 1.0)
    luminance = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    smooth = _blur(_blur(luminance))

    # Dark silhouette contour: the inked outline of the drawing.
    mask = (alpha > 0.45).astype(np.float32)
    mask_blur = _blur(mask)
    silhouette = np.clip(_gradient(mask_blur) * 4.2, 0.0, 1.0)
    silhouette = np.clip(silhouette * 2.1, 0.0, 1.0)

    # Interior crease / facet lines from luminance steps.
    edges = _gradient(smooth)
    creases = np.clip((edges - 0.040) / 0.12, 0.0, 1.0)

    # Cross-hatching: darker facets get denser strokes in several directions.
    tone = np.clip((0.64 - smooth) / 0.46, 0.0, 1.0)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)

    def stroke(phase: np.ndarray, period: float, line: float,
               strength: np.ndarray) -> np.ndarray:
        wave = np.abs(((phase % period) / period) - 0.5) * period
        return np.clip((line * 0.5 - wave) * strength, 0.0, 1.0)

    hatch = np.zeros((height, width), dtype=np.float32)
    # Sparse diagonal for light shade, then crossing and denser strokes.
    hatch = np.maximum(hatch, stroke(xx + yy, 13.0, 1.6,
                                     np.clip((tone - 0.20) / 0.25, 0.0, 1.0)))
    hatch = np.maximum(hatch, stroke(xx - yy, 13.0, 1.6,
                                     np.clip((tone - 0.42) / 0.25, 0.0, 1.0)))
    hatch = np.maximum(hatch, stroke(xx * 0.52 + yy, 8.0, 1.5,
                                     np.clip((tone - 0.66) / 0.22, 0.0, 1.0)))
    # Vertical hatch on the deepest hollows.
    hatch = np.maximum(hatch, stroke(xx, 9.0, 1.4,
                                     np.clip((tone - 0.82) / 0.16, 0.0, 1.0)))

    ink = np.clip(silhouette * 1.1 + creases * 0.95 + hatch * 0.86, 0.0, 1.0)
    ink *= np.clip((alpha - 0.25) / 0.45, 0.0, 1.0)
    # Soft sepia wash under dense shading, like thinned ink on parchment.
    wash = np.clip(tone - 0.20, 0.0, 1.0) * 0.24 * opaque
    out_alpha = np.clip(ink + wash * (1.0 - ink * 0.9), 0.0, 1.0)

    # Slight paper-tooth speckle so lines feel drawn, not printed.
    speckle = 0.90 + 0.10 * np.sin(xx * 0.9 + yy * 1.3) * np.sin(yy * 0.7)
    out_alpha = np.clip(out_alpha * speckle, 0.0, 1.0)

    h, w = out_alpha.shape
    rgba = np.zeros((h, w, 4), dtype=np.uint8)
    rgba[..., 0] = INK[0]
    rgba[..., 1] = INK[1]
    rgba[..., 2] = INK[2]
    rgba[..., 3] = (out_alpha * 255.0).astype(np.uint8)
    out = pygame.image.frombuffer(rgba.tobytes(), (w, h), "RGBA").copy()
    return pygame.transform.smoothscale(out, (W, H))


def build_one(key: str, kind: str) -> pygame.Surface:
    """Sepia ink sketch of ``key``'s real 3D model on a transparent sheet."""
    return sketch_from_shaded(_render_shaded(key, kind))


def _all_items() -> list[tuple[str, str, str]]:
    from game.data.items import item_name

    items: list[tuple[str, str, str]] = []
    for key in WEAPONS:
        items.append((key, "weapon", item_name(key)))
    for key in ARMORS:
        if key != "none":
            items.append((key, "helm" if is_helm(key) else "armor", item_name(key)))
    for key in SHIELDS:
        items.append((key, "shield", item_name(key)))
    for key in CONSUMABLES:
        items.append((key, "consumable", item_name(key)))
    for key in KEYS:
        items.append((key, "key", item_name(key)))
    return items


def render_contact_sheet(items: list[tuple[str, str, str]],
                         images: dict[str, pygame.Surface]) -> pygame.Surface:
    """One labelled overview of every illustration on a parchment sheet."""
    cols = 13
    tile_w, tile_h = 160, 178
    rows = math.ceil(len(items) / cols)
    sheet = pygame.Surface((cols * tile_w + 24, rows * tile_h + 70))
    sheet.fill((214, 190, 142))
    # Subtle parchment streaks.
    for y in range(0, sheet.get_height(), 6):
        shade = 204 if (y // 6) % 2 else 220
        pygame.draw.line(sheet, (shade, shade - 24, shade - 72),
                         (0, y), (sheet.get_width(), y))
    pygame.draw.rect(sheet, (110, 82, 48), sheet.get_rect(), 4)
    font = pygame.font.Font(None, 19)
    title_font = pygame.font.Font(None, 40)
    title = title_font.render("Tárgyillusztrációk - tinta tusrajz stílus", True,
                              (74, 48, 24))
    sheet.blit(title, (22, 14))
    for index, (key, _kind, name) in enumerate(items):
        col, row = index % cols, index // cols
        x = 12 + col * tile_w
        y = 56 + row * tile_h
        tile = pygame.Rect(x + 4, y + 2, tile_w - 8, tile_h - 22)
        pygame.draw.rect(sheet, (226, 204, 158), tile)
        pygame.draw.rect(sheet, (150, 120, 78), tile, 1)
        image = images[key]
        fitted = pygame.transform.smoothscale(image, (124, 138))
        sheet.blit(fitted, (tile.x + (tile.width - 124) // 2,
                            tile.y + (tile.height - 138) // 2))
        label = name if len(name) <= 24 else name[:23] + "…"
        text = font.render(label, True, (66, 44, 24))
        sheet.blit(text, (tile.centerx - text.get_width() // 2,
                          tile.bottom - 18))
    return sheet


def main() -> int:
    from game import whip_settings

    pygame.init()
    out = illustration_dir()
    out.mkdir(parents=True, exist_ok=True)
    base_items = _all_items()
    items: list[tuple[str, str, str]] = []
    images: dict[str, pygame.Surface] = {}
    written = 0
    for key, kind, name in base_items:
        if key == "whip":
            # The whip ships three selectable variants, each with its own
            # ink illustration (whip_a.png, whip_b.png, whip_c.png).
            for letter in whip_settings.VARIANTS:
                whip_settings.set_whip_variant(letter)
                slug = f"whip_{letter.lower()}"
                surface = build_one(key, kind)
                images[slug] = surface
                pygame.image.save(surface, str(out / f"{slug}.png"))
                written += 1
                label = f"Ostor ({letter}) - {whip_settings.VARIANT_NAMES[letter]}"
                items.append((slug, kind, label))
            continue
        surface = build_one(key, kind)
        images[key] = surface
        pygame.image.save(surface, str(out / f"{key}.png"))
        written += 1
        items.append((key, kind, name))
    whip_settings.reset_whip_variant()
    legacy = out / "whip.png"
    if legacy.exists():
        legacy.unlink()
    sheet = render_contact_sheet(items, images)
    sheet_path = ROOT / "docs" / "item_illustrations_sheet.png"
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(sheet, str(sheet_path))
    print(f"{written} illustrations written to {out}")
    print(f"contact sheet: {sheet_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
