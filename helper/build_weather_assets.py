"""Build the BG1-palette main-menu weather sprite sheets + manifest.

The pixelfx weather category is used only as a behaviour/sprite-sheet
reference.  Every exported sheet is procedurally pixel-art drawn (no raw
neon colours, no side-view cartoon shapes) and restricted to the muted BG1
palette below.  Colour and additive light channels are exported separately:

  extracted_bg1_ee_gfx/mainmenu_weather/<effect>_color.png   normal alpha
  extracted_bg1_ee_gfx/mainmenu_weather/<effect>_light.png   additive RGBA

Run: python helper/build_weather_assets.py
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

OUT_DIR = ROOT / "extracted_bg1_ee_gfx" / "mainmenu_weather"
MANIFEST_PATH = ROOT / "extracted_bg1_ee_gfx" / "mainmenu_weather_manifest.json"

# Muted, painted BG1-inspired weather palette (deep blue-greys, warm ash,
# tomb greens, aged gold).  No saturated/neon colours.
BG1_WEATHER_PALETTE: tuple[tuple[int, int, int], ...] = (
    (34, 42, 48),      # 0 deep slate
    (52, 64, 72),      # 1 rain slate
    (72, 86, 94),      # 2 pale rain grey
    (94, 108, 114),    # 3 mist grey-blue
    (116, 126, 126),   # 4 ash grey
    (138, 146, 140),   # 5 pale ash
    (162, 168, 158),   # 6 snow shadow
    (186, 190, 178),   # 7 snow light
    (108, 100, 86),    # 8 fog brown-grey
    (132, 124, 106),   # 9 warm fog
    (154, 146, 126),   # 10 pale fog
    (78, 96, 86),      # 11 distant green-grey
    (96, 118, 104),    # 12 muted aurora green
    (132, 146, 118),   # 13 pale aurora
    (118, 108, 78),    # 14 aged gold
    (150, 138, 96),    # 15 dim candle gold
    (106, 122, 134),   # 16 cold flash grey
    (152, 166, 176),   # 17 pale lightning
    (58, 52, 44),      # 18 dark earth
    (42, 38, 34),      # 19 shadow
)
PALETTE_SET = frozenset(BG1_WEATHER_PALETTE)
PALETTE_HASH = hashlib.sha256(
    json.dumps(BG1_WEATHER_PALETTE, separators=(",", ":")).encode("ascii")
).hexdigest()

PAL = BG1_WEATHER_PALETTE


def _c(index: int, alpha: int = 255) -> tuple[int, int, int, int]:
    r, g, b = PAL[index]
    return (r, g, b, max(0, min(255, int(alpha))))


def _dither_frame(size: tuple[int, int]) -> pygame.Surface:
    surf = pygame.Surface(size, pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    return surf


def _thin_line(surf, color, p0, p1, width=1):
    pygame.draw.line(surf, color, (int(p0[0]), int(p0[1])),
                     (int(p1[0]), int(p1[1])), width)


def _rain_frames(cell: int = 48, count: int = 8):
    color, light = [], []
    for frame in range(count):
        c = _dither_frame((cell, cell))
        l = _dither_frame((cell, cell))
        # Slanted muted rain streaks, deterministic per frame; pixel steps of 2.
        for i in range(11):
            x = (i * 11 + frame * 3) % cell
            y = (i * 17 + frame * 7) % cell
            length = 5 + (i + frame) % 4
            for step in range(length):
                px = (x - step // 2) % cell
                py = (y + step) % cell
                if (px + py + i) % 2 == 0:
                    c.set_at((px, py), _c(3 if step % 3 else 2,
                                          132 + (i * 9 + step * 5) % 58))
        # light channel: sparse glints on wet highlights (additive).
        for i in range(4):
            gx = (i * 13 + frame * 5) % cell
            gy = (i * 19 + frame * 9) % cell
            l.set_at((gx, gy), _c(6, 58))
            for dx, dy in ((1, 0), (0, 1)):
                if gx + dx < cell and gy + dy < cell:
                    l.set_at((gx + dx, gy + dy), _c(3, 36))
        color.append(c)
        light.append(l)
    return color, light


def _snow_frames(cell: int = 48, count: int = 8):
    color, light = [], []
    for frame in range(count):
        c = _dither_frame((cell, cell))
        l = _dither_frame((cell, cell))
        # Soft painted flakes: 2-3 px muted snow clusters with a dim light
        # glint every few flakes.  Palette stays inside the BG1 set.
        for i in range(20):
            x = (i * 13 + frame * 2 + (i % 3)) % cell
            y = (i * 17 + frame * 4) % cell
            size = 1 + (i + frame) % 3
            c.set_at((x, y), _c(7 if i % 2 == 0 else 6, 214 if i % 4 else 172))
            if size >= 2:
                for dx, dy in ((1, 0), (0, 1), (-1, 0)):
                    if i % 3 == 0 or (dx + dy) < 0:
                        c.set_at(((x + dx) % cell, (y + dy) % cell),
                                 _c(6, 156))
            if size >= 3:
                c.set_at(((x + 1) % cell, (y + 1) % cell), _c(5, 124))
            if i % 3 == 0:
                l.set_at((x, y), _c(7, 92))
                l.set_at(((x + 1) % cell, y), _c(5, 44))
        color.append(c)
        light.append(l)
    return color, light


def _fog_frames(cell_w: int = 128, cell_h: int = 64, count: int = 6):
    color, light = [], []
    for frame in range(count):
        c = _dither_frame((cell_w, cell_h))
        l = _dither_frame((cell_w, cell_h))
        # Soft mist banks (cool grey-blue) with solid low-alpha cores and a
        # dithered rim, so the painted background stays visible underneath.
        for puff in range(5):
            cx = int((puff * 31 + frame * 11) % cell_w)
            cy = int(16 + (puff * 11 + frame * 3) % 30)
            rx = 28 + (puff * 5) % 14
            ry = 11 + (puff * 3) % 7
            for dy in range(-ry, ry + 1):
                y = max(0, min(cell_h - 1, cy + dy))
                for dx in range(-rx, rx + 1):
                    x = max(0, min(cell_w - 1, cx + dx))
                    dist = (dx * dx) / float(rx * rx) + (dy * dy) / float(ry * ry)
                    if dist > 1.0:
                        continue
                    if dist > 0.72 and ((x + y + frame + puff) & 1) != 0:
                        continue
                    base = 46 + 68 * (1.0 - dist)
                    alpha = int(base * (0.72 + 0.055 * puff))
                    color_idx = 4 if dist < 0.34 else (3 if dist < 0.66 else 2)
                    c.set_at((x, y), _c(color_idx, max(16, min(108, alpha))))
                    # Smooth faint additive glow (no dotted grid) for the
                    # separate light channel; alpha stays very low.
                    if dist < 0.55:
                        l.set_at((x, y), _c(5, 6))
        color.append(c)
        light.append(l)
    return color, light


def _blizzard_frames(cell: int = 48, count: int = 8):
    color, light = [], []
    for frame in range(count):
        c = _dither_frame((cell, cell))
        l = _dither_frame((cell, cell))
        # Wind-driven snow: mostly diagonal streaks + small flakes.
        for i in range(18):
            x = (i * 9 + frame * 7) % cell
            y = (i * 13 + frame * 11) % cell
            length = 3 + (i + frame) % 4
            for step in range(length):
                px = (x - step * 2) % cell
                py = (y + step) % cell
                if (px + py) % 2 == 0:
                    c.set_at((px, py), _c(7 if i % 5 == 0 else 5,
                                          150 if step == 0 else 100))
            if i % 4 == 0:
                l.set_at((x, y), _c(6, 54))
        color.append(c)
        light.append(l)
    return color, light


def _aurora_frames(cell_w: int = 128, cell_h: int = 64, count: int = 4):
    color, light = [], []
    for frame in range(count):
        c = _dither_frame((cell_w, cell_h))
        l = _dither_frame((cell_w, cell_h))
        for ribbon in range(3):
            base_y = 20 + ribbon * 10
            for x in range(8, cell_w - 8):
                wy = base_y + int(6 * __import__("math").sin(
                    (x + frame * 14) / 19.0 + ribbon * 1.3))
                if (x + ribbon) % 2 == 0:
                    c.set_at((x, max(0, min(cell_h - 1, wy))),
                             _c(12 if ribbon != 1 else 11, 30 + ribbon * 5))
                if x % 4 == 0:
                    l.set_at((x, max(0, min(cell_h - 1, wy - 1))),
                             _c(13 if ribbon == 1 else 12, 22))
        color.append(c)
        light.append(l)
    return color, light


def _lightning_frames(cell_w: int = 128, cell_h: int = 64, count: int = 4):
    color, light = [], []
    for frame in range(count):
        c = _dither_frame((cell_w, cell_h))
        l = _dither_frame((cell_w, cell_h))
        # 0: distant cloud flash; 1: thin far bolt; 2: afterglow; 3: dim rest.
        if frame in (0, 1, 2):
            strength = (0.8, 0.62, 0.30)[frame]
            bolt = [(58, 6), (66, 14), (61, 22), (70, 31),
                    (64, 40), (73, 50), (69, 58)]
            if frame == 1:
                for i in range(len(bolt) - 1):
                    p0, p1 = bolt[i], bolt[i + 1]
                    _thin_line(c, _c(17, int(178 * strength)), p0, p1, 2)
                    _thin_line(l, _c(16, int(104 * strength)),
                               (p0[0] + 1, p0[1]), (p1[0] + 1, p1[1]), 2)
                # dim branch fork
                _thin_line(c, _c(17, int(128 * strength)), (61, 22),
                           (52, 32), 1)
                _thin_line(l, _c(16, int(64 * strength)), (62, 22),
                           (53, 32), 1)
                # faint far horizon glow, never neon.
                for x in range(12, cell_w - 12, 2):
                    l.set_at((x, cell_h - 12), _c(16, 38))
            else:
                for i in range(10):
                    cx = 56 + (i * 7) % 24
                    cy = 8 + i * 2
                    l.set_at((cx, cy), _c(17, int(96 * strength)))
        color.append(c)
        light.append(l)
    return color, light


EFFECT_BUILDERS = {
    "rain": {
        "build": _rain_frames, "cell": (48, 48), "grid": [4, 2],
        "frame_count": 8, "seed": 2026001, "blend_mode": "normal",
        "light_blend_mode": "additive", "anchor": "ambient",
    },
    "snow": {
        "build": _snow_frames, "cell": (48, 48), "grid": [4, 2],
        "frame_count": 8, "seed": 2026002, "blend_mode": "normal",
        "light_blend_mode": "additive", "anchor": "ambient",
    },
    "fog": {
        "build": _fog_frames, "cell": (128, 64), "grid": [3, 2],
        "frame_count": 6, "seed": 2026003, "blend_mode": "normal",
        "light_blend_mode": "additive", "anchor": "ambient",
    },
    "blizzard": {
        "build": _blizzard_frames, "cell": (48, 48), "grid": [4, 2],
        "frame_count": 8, "seed": 2026004, "blend_mode": "normal",
        "light_blend_mode": "additive", "anchor": "ambient",
    },
    "aurora": {
        "build": _aurora_frames, "cell": (128, 64), "grid": [2, 2],
        "frame_count": 4, "seed": 2026005, "blend_mode": "normal",
        "light_blend_mode": "additive", "anchor": "ambient",
    },
    "lightning": {
        "build": _lightning_frames, "cell": (128, 64), "grid": [2, 2],
        "frame_count": 4, "seed": 2026006, "blend_mode": "normal",
        "light_blend_mode": "additive", "anchor": "ambient",
    },
}


def _check_palette(surface: pygame.Surface, name: str) -> None:
    w, h = surface.get_size()
    for y in range(h):
        for x in range(w):
            r, g, b, a = surface.get_at((x, y))
            if a == 0:
                continue
            if (r, g, b) not in PALETTE_SET:
                raise ValueError(f"{name}: non-palette pixel {(r, g, b, a)}")


def _sheet(frames: list[pygame.Surface], grid: list[int],
           cell: tuple[int, int]) -> pygame.Surface:
    cols, rows = grid
    sheet = pygame.Surface((cell[0] * cols, cell[1] * rows), pygame.SRCALPHA)
    sheet.fill((0, 0, 0, 0))
    for index, frame in enumerate(frames):
        col, row = index % cols, index // cols
        sheet.blit(frame, (col * cell[0], row * cell[1]))
    return sheet


def build() -> dict:
    pygame.init()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": 1,
        "generator": "helper/build_weather_assets.py",
        "reference": "https://patch-gg.github.io/pixelfx/#weather (behaviour/sheet reference only; redrawn to BG1 palette)",
        "palette": [list(color) for color in BG1_WEATHER_PALETTE],
        "palette_hash": PALETTE_HASH,
        "channel_layout": {
            "color": "transparent dithered BG1-palette RGBA sheet, normal alpha blit",
            "light": "separate RGBA glow/glint sheet, additive blend",
        },
        "effects": [],
    }
    for effect_id, spec in EFFECT_BUILDERS.items():
        frames_color, frames_light = spec["build"]()
        assert len(frames_color) == spec["frame_count"]
        assert len(frames_light) == spec["frame_count"]
        color_sheet = _sheet(frames_color, spec["grid"], spec["cell"])
        light_sheet = _sheet(frames_light, spec["grid"], spec["cell"])
        _check_palette(color_sheet, f"{effect_id}_color")
        _check_palette(light_sheet, f"{effect_id}_light")
        color_path = OUT_DIR / f"{effect_id}_color.png"
        light_path = OUT_DIR / f"{effect_id}_light.png"
        pygame.image.save(color_sheet, str(color_path))
        pygame.image.save(light_sheet, str(light_path))
        manifest["effects"].append({
            "effect_id": effect_id,
            "frame_count": spec["frame_count"],
            "grid": spec["grid"],
            "cell": list(spec["cell"]),
            "palette_hash": PALETTE_HASH,
            "blend_mode": spec["blend_mode"],
            "light_blend_mode": spec["light_blend_mode"],
            "seed": spec["seed"],
            "channels": {
                "color": {
                    "file": f"mainmenu_weather/{color_path.name}",
                    "blend_mode": spec["blend_mode"],
                    "size": list(color_sheet.get_size()),
                },
                "light": {
                    "file": f"mainmenu_weather/{light_path.name}",
                    "blend_mode": spec["light_blend_mode"],
                    "size": list(light_sheet.get_size()),
                },
            },
        })
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2,
                                        ensure_ascii=False) + "\n",
                             encoding="utf-8")
    return manifest


def main() -> int:
    manifest = build()
    print(f"Weather manifest: {MANIFEST_PATH.relative_to(ROOT)}")
    print(f"Palette hash: {manifest['palette_hash'][:16]}… "
          f"({len(manifest['palette'])} BG1 colours)")
    for entry in manifest["effects"]:
        print(f"  {entry['effect_id']}: {entry['frame_count']} frames, "
              f"grid={entry['grid']}, blend={entry['blend_mode']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
