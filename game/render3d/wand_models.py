"""Models of the thirteen wands, after their sprites in Shattered Pixel Dungeon.

Every wand is a slim turned shaft with rounded parts; colours, banding and head
follow the original 16x16 icon (``items.png``, row 14).  Shapes are lathed
instead of voxelled, so the outline stays smooth in the hand and in the bag.
"""
from __future__ import annotations

import math
from functools import lru_cache

from game.data.wands import WAND_KEYS
from game.render3d.geometry import Face, Mesh, mix, shade

HEIGHT = 0.70
TOP = 0.50                          # where the shaft ends and the head begins
R = 0.021
GOLD, GOLD_DARK = (236, 206, 60), (172, 150, 14)
SILVER, WHITE = (190, 200, 202), (252, 252, 252)


def _lathe(rows, segments: int = 12, x: float = 0.0, y: float = 0.0,
           flat: float = 1.0) -> Mesh:
    """Turn ``(radius, z, colour[, glow])`` rows, bottom to top, into a solid.

    A band between two rows has the colour of the lower one.  ``flat``
    squashes the body along y.
    """
    verts, faces, starts = [], [], []
    for row in rows:
        starts.append(len(verts))
        r, z = row[0], row[1]
        if r <= 1e-6:
            verts.append((x, y, z))
            continue
        for i in range(segments):
            a = math.tau * (i + 0.5) / segments
            verts.append((x + math.cos(a) * r, y + math.sin(a) * r * flat, z))
    for k in range(len(rows) - 1):
        low, high = rows[k], rows[k + 1]
        a, b = starts[k], starts[k + 1]
        glow = low[3] if len(low) > 3 else 0.0
        run, rise = high[0] - low[0], high[1] - low[1]
        up = 1.0 - 0.16 * run / (math.hypot(run, rise) or 1.0)
        for i in range(segments):
            j = (i + 1) % segments
            side = math.tau * (i + 1.0) / segments
            tone = up * (0.93 + 0.10 * math.cos(side - 2.3))
            color = shade(low[2], tone)
            if low[0] <= 1e-6 and high[0] <= 1e-6:
                continue
            if low[0] <= 1e-6:
                faces.append(Face((a, b + j, b + i), color, glow))
            elif high[0] <= 1e-6:
                faces.append(Face((a + i, a + j, b), color, glow))
            else:
                faces.append(Face((a + i, a + j, b + j, b + i), color, glow))
    return Mesh(verts, faces)


def _ball(r, z, color, x=0.0, y=0.0, glow=0.0, rz=None, segments=12, rings=7,
          flat=1.0) -> Mesh:
    rz = r if rz is None else rz
    rows = [(max(0.0, math.sin(math.pi * k / rings)) * r if 0 < k < rings else 0.0,
             z - math.cos(math.pi * k / rings) * rz, color, glow)
            for k in range(rings + 1)]
    return _lathe(rows, segments, x, y, flat)


def _gem(r, low, waist, high, color, glow=0.3, x=0.0, y=0.0, sides=6) -> Mesh:
    """A cut crystal: pointed at both ends, one bright facet band."""
    band = waist + (high - waist) * 0.35
    return _lathe([(0.0, low, shade(color, 0.72), glow), (r, waist, color, glow),
                   (r * 0.86, band, mix(color, WHITE, 0.35), glow), (0.0, high, color)],
                  sides, x, y)


def _ribbon(color, dark, turns: float, low: float, high: float, radius: float = R,
            width: float = 0.026, start: float = 0.0, steps: int = 9) -> Mesh:
    """A band wound around the shaft like the stripes of the SPD icons."""
    verts, faces = [], []
    count = max(3, int(round(turns * steps)))
    for k in range(count + 1):
        t = k / count
        a = start + math.tau * turns * t
        z = low + (high - low - width) * t
        for r, dz in ((radius * 0.90, 0.0), (radius + 0.008, width * 0.2),
                      (radius + 0.008, width * 0.8), (radius * 0.90, width)):
            verts.append((math.cos(a) * r, math.sin(a) * r, z + dz))
    for k in range(count):
        a, b = 4 * k, 4 * k + 4
        for row, tone in ((0, dark), (1, color), (2, mix(color, WHITE, 0.25))):
            faces.append(Face((a + row, b + row, b + row + 1, a + row + 1), tone))
    return Mesh(verts, faces)


def _banded(rows, bands) -> list:
    """Grow rounded ferrules ``(z, colour, height, rise)`` out of a profile.

    They are part of the same skin, so the renderer never sorts a band behind
    the shaft it sits on.
    """
    rows = list(rows)
    for z, color, h, rise in bands:
        def at(level):
            for low, high in zip(rows, rows[1:]):
                if low[1] <= level <= high[1] and high[1] > low[1]:
                    t = (level - low[1]) / (high[1] - low[1])
                    return low[0] + (high[0] - low[0]) * t, low
            return rows[-1][0], rows[-1]
        foot, _under = at(z)
        head, above = at(z + h)
        ring = [(foot, z, shade(color, 0.78)), (foot + rise, z + h * 0.25, color),
                (head + rise, z + h * 0.75, mix(color, WHITE, 0.25)),
                (head, z + h, *above[2:])]
        rows = [q for q in rows if q[1] < z] + ring + [q for q in rows if q[1] > z + h]
    return rows


def _shaft(foot, tip=None, r0: float = R + 0.003, r1: float = R - 0.003,
           top: float = TOP, steps: int = 11, bands=()) -> Mesh:
    """A tapering stick with a rounded foot, fading from ``foot`` to ``tip``."""
    tip = foot if tip is None else tip
    rows = [(0.0, 0.0, shade(foot, 0.75)), (r0 * 0.75, 0.004, shade(foot, 0.85)),
            (r0, 0.018, foot)]
    for k in range(1, steps + 1):
        t = k / steps
        rows.append((r0 + (r1 - r0) * t, 0.018 + (top - 0.018) * t, mix(foot, tip, t)))
    return _lathe(_banded(rows, bands) + [(0.0, top + 0.004, tip)])


def _hoop(radius, z, color, tube=0.016, segments=16, sides=6) -> Mesh:
    """An upright round ring facing the viewer (in the x-z plane)."""
    verts, faces = [], []
    for i in range(segments):
        a = math.tau * i / segments
        for k in range(sides):
            b = math.tau * k / sides
            r = radius + tube * math.cos(b)
            verts.append((math.cos(a) * r, tube * math.sin(b), z + math.sin(a) * r))
    for i in range(segments):
        n = (i + 1) % segments
        for k in range(sides):
            m = (k + 1) % sides
            tone = 0.92 + 0.16 * math.cos(math.tau * i / segments - 2.0)
            faces.append(Face((i * sides + k, i * sides + m, n * sides + m, n * sides + k),
                              shade(color, tone)))
    return Mesh(verts, faces)


def _magic_missile() -> list[Mesh]:
    """Bronze wood with silver windings; a red gem in a bronze setting."""
    wood, dark = (164, 128, 60), (112, 85, 32)
    z = TOP + 0.075
    return [_shaft(dark, wood), _ribbon(SILVER, (128, 132, 132), 2.6, 0.06, 0.47),
            _lathe([(R * 0.8, TOP - 0.02, dark), (0.046, TOP + 0.02, wood),
                    (0.064, z - 0.02, wood), (0.064, z + 0.012, mix(wood, WHITE, 0.2)),
                    (0.052, z + 0.022, dark), (0.0, z + 0.018, dark)]),
            _ball(0.047, z + 0.022, (238, 22, 22), glow=0.35),
            _ball(0.012, z + 0.055, WHITE, -0.018, -0.026, 0.7, segments=6, rings=4)]


def _fireblast() -> list[Mesh]:
    """Red lacquer wound with gold; a glowing, flame-cut coral gem."""
    red, coral = (218, 14, 12), (255, 112, 96)
    return [_shaft((150, 2, 2), red), _ribbon(GOLD, GOLD_DARK, 3.0, 0.05, TOP),
            _lathe([(R, TOP - 0.02, GOLD_DARK), (0.044, TOP + 0.01, GOLD),
                    (0.050, TOP + 0.028, GOLD), (0.0, TOP + 0.030, GOLD_DARK)]),
            _gem(0.056, TOP + 0.015, TOP + 0.085, HEIGHT + 0.02, coral, 0.45, sides=8),
            _gem(0.026, TOP + 0.02, TOP + 0.07, TOP + 0.135, red, 0.45, 0.042, 0.0),
            _gem(0.026, TOP + 0.02, TOP + 0.07, TOP + 0.125, red, 0.45, -0.042, 0.0)]


def _frost() -> list[Mesh]:
    """One piece of teal ice that swells into a clear, round crystal."""
    deep, ice = (25, 118, 118), (46, 219, 219)
    z = TOP + 0.095
    return [_shaft(deep, (38, 184, 184), R - 0.001, R + 0.003),
            _lathe([(R, TOP - 0.03, (38, 184, 184)), (0.038, TOP + 0.015, ice, 0.1),
                    (0.0, TOP + 0.03, ice)]),
            _ball(0.066, z, ice, glow=0.22, segments=9, rings=6),
            _gem(0.018, z + 0.03, z + 0.07, z + 0.115, (150, 244, 244), 0.4),
            _gem(0.014, z + 0.02, z + 0.05, z + 0.085, (120, 236, 236), 0.4, 0.034, 0.0),
            _gem(0.014, z + 0.02, z + 0.05, z + 0.085, (120, 236, 236), 0.4, -0.034, 0.0),
            _ball(0.015, z + 0.035, WHITE, -0.026, -0.044, 0.7, segments=6, rings=4)]


def _lightning() -> list[Mesh]:
    """White metal with gold bands; a gold ring holding a storm-blue pearl."""
    z = TOP + 0.093
    bands = [(low, GOLD, 0.024, 0.010) for low in (0.10, 0.24, 0.38)]
    return [_shaft((158, 158, 160), (232, 232, 234),
                   bands=[*bands, (TOP - 0.04, GOLD, 0.034, 0.017)]), _hoop(0.070, z, GOLD, 0.018),
            _ball(0.040, z, (104, 146, 156), glow=0.25, segments=10, rings=6),
            _gem(0.013, z + 0.055, z + 0.10, z + 0.135, (255, 255, 120), 0.6),
            _ball(0.011, z + 0.018, WHITE, -0.014, -0.034, 0.7, segments=6, rings=4)]


def _disintegration() -> list[Mesh]:
    """A smooth black spike whose point burns violet."""
    night, violet = (16, 12, 34), (116, 88, 176)
    rows = [(0.0, 0.0, night), (0.022, 0.006, night), (0.027, 0.03, night),
            (0.025, 0.20, (22, 15, 44)), (0.024, 0.36, (36, 25, 64)),
            (0.028, 0.45, (54, 38, 92), 0.05), (0.031, 0.52, (80, 60, 130), 0.15),
            (0.026, 0.59, violet, 0.3), (0.014, 0.66, (160, 130, 224), 0.5),
            (0.0, HEIGHT, violet)]
    return [_lathe(_banded(rows, [(0.41, (68, 52, 109), 0.018, 0.007)])),
            _ribbon((93, 71, 143), (47, 33, 76), 1.6, 0.06, 0.36, 0.025, 0.012)]


def _prismatic_light() -> list[Mesh]:
    """Plain, polished white from foot to tip."""
    rows = [(0.0, 0.0, (196, 196, 198)), (0.022, 0.006, (206, 206, 208)),
            (0.028, 0.03, (244, 244, 246), 0.12), (0.026, 0.24, (236, 236, 238), 0.12),
            (0.024, 0.45, (222, 222, 226), 0.12), (0.024, 0.60, (208, 208, 214), 0.15),
            (0.021, 0.665, WHITE, 0.5), (0.012, 0.69, WHITE, 0.6), (0.0, HEIGHT, WHITE)]
    ring = (216, 216, 222)
    return [_lathe(_banded(rows, [(0.055, ring, 0.018, 0.006), (0.59, ring, 0.018, 0.006)]))]


def _corrosion() -> list[Mesh]:
    """Ash-grey wood clutching a lump of raw copper."""
    ash, copper = (183, 176, 165), (214, 126, 79)
    parts = [_shaft((120, 115, 110), ash, R + 0.005, R),
             _lathe([(R, TOP - 0.05, ash), (0.034, TOP - 0.01, (134, 129, 126)),
                     (0.0, TOP + 0.01, ash)]),
             _lathe([(0.0, TOP - 0.03, (149, 88, 55)), (0.036, TOP + 0.01, copper, 0.1),
                     (0.050, TOP + 0.06, copper, 0.1),
                     (0.040, TOP + 0.11, (232, 146, 98), 0.1),
                     (0.030, TOP + 0.15, copper, 0.1),
                     (0.0, HEIGHT, copper)], 7)]
    for side in (0.6, 2.7, 4.8):                # three wooden claws
        x, y = math.cos(side) * 0.046, math.sin(side) * 0.046
        parts.append(_gem(0.013, TOP - 0.03, TOP + 0.02, TOP + 0.085, ash, 0.0, x, y))
    return parts


def _living_earth() -> list[Mesh]:
    """A stout brown branch, gold near the foot and below the knob."""
    bark, light, dark = (112, 76, 6), (142, 96, 8), (62, 44, 10)
    rows = [(0.0, 0.0, dark), (0.026, 0.008, dark), (0.031, 0.04, bark),
            (0.026, 0.14, light), (0.030, 0.22, bark), (0.025, 0.31, light),
            (0.029, 0.41, bark), (0.027, 0.50, light), (0.030, 0.59, bark),
            (0.038, 0.63, dark), (0.034, 0.675, bark), (0.0, HEIGHT, dark)]
    return [_lathe(_banded(rows, [(0.075, GOLD, 0.032, 0.008), (0.55, GOLD, 0.034, 0.009)]), 9),
            _gem(0.012, 0.25, 0.29, 0.34, light, 0.0, 0.030, 0.006),
            _gem(0.012, 0.42, 0.46, 0.50, light, 0.0, -0.029, -0.006)]


def _blast_wave() -> list[Mesh]:
    """Black and white with gold bands under a heavy, shining black ball."""
    black, z = (32, 32, 34), TOP + 0.105
    return [_shaft(black, (44, 44, 46),
                   bands=[(0.17, GOLD, 0.026, 0.011), (0.33, GOLD, 0.026, 0.011)]),
            _ribbon((232, 232, 234), (150, 150, 152), 2.0, 0.03, 0.44, width=0.040),
            _lathe([(R, TOP - 0.04, GOLD_DARK), (0.040, TOP - 0.01, GOLD),
                    (0.046, TOP + 0.03, GOLD_DARK), (0.0, TOP + 0.05, GOLD_DARK)]),
            _ball(0.076, z, (26, 26, 28), segments=14, rings=9),
            _ball(0.022, z + 0.036, WHITE, -0.030, -0.046, 0.6, segments=8, rings=5)]


def _corruption() -> list[Mesh]:
    """A charred black rod crowned with a white skull."""
    coal, bone, z = (48, 48, 50), (232, 230, 224), TOP + 0.110
    dark = (12, 10, 14)
    return [_shaft((20, 20, 22), coal, R + 0.004, R + 0.001,
                   bands=[(TOP - 0.035, (70, 70, 72), 0.026, 0.010)]),
            _ribbon((74, 74, 78), (24, 24, 26), 1.7, 0.06, 0.44, width=0.018),
            _lathe([(0.0, TOP - 0.004, (190, 188, 182)), (0.034, TOP + 0.002, bone),
                    (0.044, TOP + 0.055, bone), (0.0, TOP + 0.075, bone)], 10, flat=0.9),
            _ball(0.068, z, bone, rz=0.062, segments=14, rings=8),
            _ball(0.019, z - 0.004, dark, 0.027, -0.054, segments=8, rings=5),
            _ball(0.019, z - 0.004, dark, -0.027, -0.054, segments=8, rings=5),
            _gem(0.008, z - 0.044, z - 0.036, z - 0.020, dark, 0.0, 0.0, -0.058, 4),
            *[_ball(0.0045, TOP + 0.020, dark, x, -0.036, rz=0.014, segments=5, rings=4)
              for x in (-0.018, 0.0, 0.018)]]


def _warding() -> list[Mesh]:
    """Grey stone with lilac ends; a violet crystal floats above the tip."""
    ash, lilac, violet = (183, 176, 165), (176, 156, 238), (170, 30, 236)
    top = 0.40
    return [_shaft((126, 121, 118), ash, top=top, bands=[(0.020, lilac, 0.032, 0.008)]),
            _lathe([(R, top - 0.03, lilac), (0.036, top - 0.005, lilac, 0.15),
                    (0.030, top + 0.014, WHITE, 0.4), (0.0, top + 0.034, WHITE)]),
            _gem(0.036, top + 0.055, top + 0.15, HEIGHT + 0.01, violet, 0.5),
            _gem(0.013, top + 0.07, top + 0.10, top + 0.14, (204, 51, 255), 0.5, 0.050, 0.0),
            _gem(0.013, top + 0.09, top + 0.12, top + 0.16, (204, 51, 255), 0.5, -0.050, 0.0)]


def _regrowth() -> list[Mesh]:
    """A pale green shoot wound with gold; two leaves and a bud at the tip."""
    pale, green, moss = (184, 229, 161), (124, 197, 118), (89, 128, 89)
    parts = [_shaft(moss, green, top=TOP + 0.06),
             _ribbon((255, 245, 104), (171, 160, 0), 3.0, 0.04, TOP + 0.02),
             _lathe([(0.0, TOP + 0.03, moss), (0.034, TOP + 0.075, green),
                     (0.037, TOP + 0.11, pale, 0.1), (0.022, TOP + 0.165, green, 0.1),
                     (0.0, HEIGHT, pale)], 10)]
    for side in (1.0, -1.0):
        leaf = _gem(0.028, 0.0, 0.055, 0.125, pale, 0.05, sides=8).scaled(1.0, 0.32, 1.0)
        parts.append(leaf.rotated_y(side * 0.85).translated((side * 0.012, 0.0, TOP + 0.02)))
    return parts


def _transfusion() -> list[Mesh]:
    """Magenta wound with gold; a rose head with one dark, glinting eye."""
    rose, wine, z = (212, 62, 114), (142, 4, 88), TOP + 0.098
    return [_shaft((102, 24, 72), wine), _ribbon(GOLD, GOLD_DARK, 3.0, 0.05, 0.47),
            _lathe([(R, TOP - 0.03, GOLD_DARK), (0.044, TOP + 0.005, GOLD),
                    (0.052, TOP + 0.030, GOLD), (0.0, TOP + 0.045, GOLD_DARK)]),
            _ball(0.070, z, rose, glow=0.1, segments=12, rings=8),
            _ball(0.036, z, (24, 14, 22), 0.0, -0.046, segments=10, rings=6),
            _ball(0.012, z + 0.018, WHITE, -0.012, -0.076, 0.7, segments=6, rings=4)]


_RECIPES = {
    "wand_magic_missile": _magic_missile, "wand_fireblast": _fireblast,
    "wand_frost": _frost, "wand_lightning": _lightning,
    "wand_disintegration": _disintegration, "wand_prismatic_light": _prismatic_light,
    "wand_corrosion": _corrosion, "wand_living_earth": _living_earth,
    "wand_blast_wave": _blast_wave, "wand_corruption": _corruption,
    "wand_warding": _warding, "wand_regrowth": _regrowth,
    "wand_transfusion": _transfusion,
}


def _ward_builder(tier: int):
    """Tier 1-3: a hovering crystal that gains shards; 4-6: a stone sentry."""
    stone, pale = (126, 121, 118), (183, 176, 165)
    lilac, violet, bright = (176, 156, 238), (170, 30, 236), (204, 51, 255)

    def ring(count, reach, low, size, turn=0.0):
        return [_gem(size, low, low + size * 2.2, low + size * 5.0, bright, 0.5,
                     math.cos(turn + k * math.tau / count) * reach,
                     math.sin(turn + k * math.tau / count) * reach) for k in range(count)]

    def build(color=None, accent=None) -> Mesh:
        if tier <= 3:
            size = 0.075 + 0.022 * tier
            low = 0.42 - 0.03 * tier
            parts = [_lathe([(0.0, 0.004, lilac, 0.2), (0.10 + 0.03 * tier, 0.008, lilac, 0.2),
                             (0.0, 0.018, violet, 0.3)], 12),
                     _gem(size, low, low + size * 1.9, low + size * 4.4, violet, 0.55)]
            if tier >= 2:
                parts += ring(tier, size + 0.10, low + 0.06, 0.028)
        else:
            big = tier - 4              # 0, 1, 2
            top = 0.34 + 0.07 * big
            wide = 0.23 + 0.02 * big
            parts = [_lathe([(0.0, 0.0, stone), (wide, 0.01, stone), (wide, 0.08, pale),
                             (wide * 0.62, 0.12, stone), (wide * 0.50, top - 0.10, pale),
                             (wide * 0.72, top - 0.04, lilac, 0.15),
                             (wide * 0.72, top, lilac, 0.25), (0.0, top + 0.02, WHITE)], 8),
                     _gem(0.15 + 0.02 * big, top + 0.06, top + 0.34 + 0.03 * big,
                          top + 0.68 + 0.08 * big, violet, 0.55)]
            parts += ring(3 + big, 0.24 + 0.02 * big, top + 0.12, 0.036)
            if big:                     # stone fingers holding the crystal
                for k in range(3 + big):
                    angle = (k + 0.5) * math.tau / (3 + big)
                    parts.append(_gem(0.032, top - 0.06, top + 0.10, top + 0.30 + 0.06 * big,
                                      pale, 0.0, math.cos(angle) * wide * 0.78,
                                      math.sin(angle) * wide * 0.78, 4))
            if big == 2:
                parts += ring(4, 0.12, top + 0.86, 0.022, 0.4)
        mesh = Mesh()
        for part in parts:
            mesh.add(part)
        return mesh
    return build


@lru_cache(maxsize=None)
def template(key: str) -> tuple[Mesh, ...]:
    return tuple(_RECIPES[key]())


def install(models) -> None:
    def builder(key):
        def build(color, accent=None) -> Mesh:
            mesh = Mesh()
            for part in template(key):
                mesh.add(part)
            return mesh
        return build

    for tier in range(1, 7):
        models._BUILDERS[f"wand_ward_{tier}"] = _ward_builder(tier)
    models._BUILDERS["wand_ward"] = _ward_builder(4)
    for key in WAND_KEYS:
        models._BUILDERS[f"item_{key}"] = builder(key)
        models._GRIP_HEIGHTS[key] = 0.115
