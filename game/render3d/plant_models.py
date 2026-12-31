"""Models of the plants and seeds, after their sprites in SPD.

Colours and habit follow ``terrain_features.png`` and ``items.png``; the shapes
are lathed or cut like the wands (:mod:`game.render3d.wand_models`).
"""
from __future__ import annotations

import math
from functools import lru_cache

from game.data.plants import PLANTS, SEED_PLANTS, SEED_PREFIX
from game.render3d.geometry import Face, Mesh, mix, shade
from game.render3d.wand_models import WHITE, _ball, _gem, _lathe

GREEN, DEEP, LIGHT = (34, 122, 52), (22, 84, 40), (74, 168, 78)


def _stalk(x0, y0, x1, y1, z1, color, r=0.022, z0=0.0, sides=5, bow=0.0) -> Mesh:
    """A round stem from the ground to a point, bowed outward if asked."""
    verts, faces, rows = [], [], 4
    for k in range(rows + 1):
        t = k / rows
        arch = math.sin(math.pi * t) * bow
        cx, cy = x0 + (x1 - x0) * t + arch * (x1 - x0), y0 + (y1 - y0) * t + arch * (y1 - y0)
        thick = r * (1.0 - 0.45 * t)
        for i in range(sides):
            a = math.tau * i / sides
            verts.append((cx + math.cos(a) * thick, cy + math.sin(a) * thick,
                          z0 + (z1 - z0) * t))
    for k in range(rows):
        for i in range(sides):
            j = (i + 1) % sides
            faces.append(Face((k * sides + i, k * sides + j, (k + 1) * sides + j,
                               (k + 1) * sides + i),
                              shade(color, 0.86 + 0.05 * k + 0.08 * math.cos(i))))
    return Mesh(verts, faces)


def _blade(angle, length, width, rise, color, tip=None, x=0.0, y=0.0, z=0.0,
           droop=0.0, glow=0.0) -> Mesh:
    """A folded leaf or petal: two sides along a rising (then drooping) spine."""
    tip = color if tip is None else tip
    ca, sa, steps = math.cos(angle), math.sin(angle), 4
    verts, faces = [], []
    for k in range(steps + 1):
        t = k / steps
        half = width * math.sin(math.pi * min(1.0, 0.16 + 0.84 * t)) * (1.0 - 0.15 * t)
        out, up = length * t, z + rise * math.sin(t * math.pi / 2) - droop * t * t
        for side, lift in ((-half, 0.0), (0.0, -width * 0.35), (half, 0.0)):
            verts.append((x + ca * out - sa * side, y + sa * out + ca * side,
                          max(0.004, up + lift)))
    for k in range(steps):
        tone = mix(color, tip, (k + 0.5) / steps)
        for s, shadow in ((0, 0.90), (1, 1.08)):
            a = 3 * k + s
            quad = (a, a + 1, a + 4, a + 3)
            faces.append(Face(quad, shade(tone, shadow), glow))
            faces.append(Face(quad[::-1], shade(tone, shadow * 0.72), glow))
    return Mesh(verts, faces)


def _ring(count, length, width, rise, color, tip=None, z=0.0, turn=0.0, droop=0.0,
          glow=0.0, x=0.0, y=0.0) -> list[Mesh]:
    return [_blade(turn + math.tau * k / count, length, width, rise, color, tip, x, y, z,
                   droop, glow) for k in range(count)]


def _sungrass():
    """A healing herb: broad leaves, a tall sun-shaped blossom, two young ones."""
    leaf, rib, sun = (30, 128, 48), (128, 214, 96), (255, 226, 92)
    petal, tip = (76, 214, 58), (206, 255, 132)
    parts = _ring(5, 0.44, 0.120, 0.17, leaf, rib, z=0.02, droop=0.13)
    parts += _ring(4, 0.29, 0.095, 0.27, (46, 156, 62), rib, z=0.03, turn=0.55, droop=0.08)
    for x, y, high, size in ((0.0, 0.0, 0.66, 1.0), (0.20, 0.10, 0.42, 0.56), (-0.17, 0.15, 0.36, 0.50)):
        parts.append(_stalk(x * 0.35, y * 0.35, x, y, high, GREEN, 0.026 * (0.6 + 0.4 * size)))
        # Two wreaths of petals round a warm heart that shines a little.
        parts += _ring(8 if size == 1.0 else 5, 0.25 * size, 0.062 * size, 0.09 * size, petal, tip, z=high, x=x, y=y, glow=0.25)
        if size == 1.0:
            parts += _ring(5, 0.16, 0.055, 0.13, tip, WHITE, z=high + 0.01, turn=0.39, x=x, y=y, glow=0.35)
        parts.append(_ball(0.062 * size, high + 0.045 * size, sun, x, y, 0.8, rz=0.045 * size, segments=6, rings=4))
    for a in (0.9, 3.0, 5.1):                   # dewy buds between the leaves
        parts.append(_ball(0.026, 0.20, tip, math.cos(a) * 0.23, math.sin(a) * 0.23, 0.55, segments=5, rings=3))
    return parts


def _fadeleaf():
    leaf, vein = (58, 122, 78), (150, 176, 164)
    parts = [_lathe([(0.0, 0.0, vein), (0.085, 0.01, (176, 196, 186)), (0.06, 0.12, vein),
                     (0.0, 0.18, vein)], 8)]
    parts += _ring(6, 0.40, 0.095, 0.30, leaf, vein, z=0.06, droop=0.20)
    parts += _ring(4, 0.24, 0.085, 0.40, LIGHT, vein, z=0.08, turn=0.5, droop=0.05)
    return parts


def _icecap():
    ice, pale = (96, 172, 255), (190, 228, 255)
    parts = _ring(6, 0.34, 0.07, 0.10, GREEN, LIGHT, droop=0.05)
    for x, y, r, h in ((0.0, 0.0, 0.165, 0.30), (0.20, 0.07, 0.095, 0.24),
                       (-0.17, 0.12, 0.075, 0.18)):
        parts += [_stalk(x, y, x, y, h * 0.8, pale, 0.045),
                  _lathe([(0.0, h * 0.70, shade(ice, 0.7)), (r, h * 0.74, ice, 0.15),
                          (r * 0.92, h, pale, 0.2), (r * 0.55, h + r * 0.55, ice, 0.2),
                          (0.0, h + r * 0.75, pale)], 11, x, y),
                  _ball(r * 0.16, h + r * 0.30, WHITE, x - r * 0.45, y - r * 0.5, 0.5,
                        segments=5, rings=4)]
    return parts


def _firebloom():
    fire, hot = (240, 74, 8), (255, 214, 80)
    return [_stalk(0, 0, 0, 0, 0.30, GREEN, 0.03),
            *_ring(4, 0.24, 0.06, 0.08, DEEP, GREEN, droop=0.02),
            *_ring(7, 0.32, 0.085, 0.20, (255, 138, 24), fire, z=0.24, glow=0.35),
            *_ring(5, 0.17, 0.07, 0.26, hot, (255, 150, 30), z=0.26, turn=0.4, glow=0.5),
            _ball(0.055, 0.33, (255, 238, 150), glow=0.7, segments=8, rings=5)]


def _sorrowmoss():
    violet, lilac = (92, 62, 214), (206, 134, 252)
    return [_stalk(0, 0, 0, 0, 0.26, GREEN, 0.028),
            *_ring(5, 0.36, 0.05, 0.12, DEEP, GREEN, droop=0.03),
            *_ring(6, 0.33, 0.045, 0.24, lilac, violet, z=0.20, glow=0.12),
            *_ring(6, 0.20, 0.040, 0.30, (232, 178, 255), violet, z=0.22, turn=0.52,
                   glow=0.15),
            _ball(0.04, 0.30, (246, 214, 255), glow=0.45, segments=7, rings=5)]


def _swiftthistle():
    parts = _ring(7, 0.28, 0.05, 0.12, DEEP, GREEN, droop=0.03)
    for x, y, h in ((0.0, 0.05, 0.56), (0.18, -0.07, 0.46), (-0.18, -0.03, 0.49)):
        parts += [_stalk(x * 0.2, y * 0.2, x, y, h, GREEN, 0.024, bow=0.25),
                  _ball(0.052, h, LIGHT, x, y, rz=0.042, segments=8, rings=5),
                  *_ring(7, 0.085, 0.026, 0.09, (255, 246, 60), (232, 196, 10), z=h + 0.01,
                         glow=0.2, x=x, y=y)]
    return parts


def _blindweed():
    white, grey = (250, 250, 252), (198, 200, 212)
    parts = _ring(6, 0.32, 0.075, 0.18, DEEP, GREEN, droop=0.06)
    for x, y, h in ((-0.10, 0.10, 0.52), (0.19, 0.02, 0.44), (-0.05, -0.17, 0.33)):
        parts += [_stalk(x * 0.2, y * 0.2, x, y, h, GREEN, 0.024, bow=0.2),
                  *_ring(5, 0.125, 0.060, 0.07, white, grey, z=h, glow=0.3, x=x, y=y),
                  _ball(0.03, h + 0.035, (255, 244, 178), x, y, 0.6, segments=6, rings=4)]
    return parts


def _stormvine():
    storm, crest = (28, 74, 112), (74, 146, 190)
    parts = _ring(7, 0.26, 0.05, 0.10, DEEP, GREEN, droop=0.02)
    for k in range(8):                      # tendrils that hang on the air
        a = math.tau * k / 8 + 0.2
        reach, h = 0.20 + 0.07 * (k % 2), 0.50 + 0.08 * (k % 3)
        x, y = math.cos(a) * reach, math.sin(a) * reach
        parts += [_stalk(x * 0.3, y * 0.3, x, y, h, storm, 0.030, bow=0.55),
                  _ball(0.026, h + 0.01, crest, x, y, 0.2, segments=6, rings=4),
                  _blade(a + 0.9, 0.10, 0.022, 0.05, crest, storm, x * 1.1, y * 1.1,
                         h * 0.62)]
    return parts


def _earthroot():
    bark, dark = (150, 122, 76), (98, 76, 44)
    parts = [_lathe([(0.0, 0.10, dark), (0.13, 0.13, bark), (0.12, 0.22, bark),
                     (0.05, 0.27, dark), (0.0, 0.28, dark)], 9)]
    for k in range(5):                      # roots arching back into the floor
        a = math.tau * k / 5 + 0.3
        for near, far, z0, z1 in ((0.08, 0.24, 0.19, 0.15), (0.24, 0.33, 0.15, 0.0)):
            parts.append(_beam((math.cos(a) * near, math.sin(a) * near, z0),
                               (math.cos(a) * far, math.sin(a) * far, z1), 0.045, bark))
    parts += _ring(5, 0.20, 0.065, 0.26, GREEN, LIGHT, z=0.24, turn=0.6, droop=0.04)
    return parts


def _beam(a, b, r, color, sides=6) -> Mesh:
    """A straight rounded bar between two points."""
    dx, dy, dz = (b[i] - a[i] for i in range(3))
    size = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    f = (dx / size, dy / size, dz / size)
    flat = math.hypot(f[0], f[1]) or 1.0
    s = (-f[1] / flat, f[0] / flat, 0.0)
    u = (f[1] * s[2] - f[2] * s[1], f[2] * s[0] - f[0] * s[2], f[0] * s[1] - f[1] * s[0])
    verts = [tuple(p[i] + (s[i] * math.cos(t) + u[i] * math.sin(t)) * r for i in range(3))
             for p in (a, b) for t in (math.tau * k / sides for k in range(sides))]
    faces = [Face((k, (k + 1) % sides, sides + (k + 1) % sides, sides + k),
                  shade(color, 0.92 + 0.12 * math.sin(math.tau * k / sides)))
             for k in range(sides)]
    faces += [Face(tuple(reversed(range(sides))), shade(color, 0.8)),
              Face(tuple(range(sides, 2 * sides)), color)]
    return Mesh(verts, faces)


def _mageroyal():
    pink, rose = (255, 96, 214), (190, 22, 142)
    return [_stalk(0, 0, 0, 0, 0.26, GREEN, 0.03),
            *_ring(6, 0.34, 0.06, 0.12, DEEP, GREEN, droop=0.03),
            *_ring(5, 0.32, 0.080, 0.22, rose, pink, z=0.20, glow=0.12),
            *_ring(5, 0.20, 0.070, 0.30, pink, (255, 176, 238), z=0.22, turn=0.6, glow=0.2),
            _ball(0.045, 0.32, (255, 222, 246), glow=0.4, segments=7, rings=5)]


def _starflower():
    night, edge = (26, 26, 32), (74, 74, 84)
    return [_stalk(0.05, 0.05, 0, 0, 0.36, GREEN, 0.026),
            *_ring(3, 0.24, 0.06, 0.10, DEEP, GREEN, droop=0.02),
            *_ring(8, 0.30, 0.075, 0.12, night, edge, z=0.32),
            *_ring(8, 0.18, 0.055, 0.17, edge, night, z=0.34, turn=0.39),
            _ball(0.045, 0.40, WHITE, glow=0.9, segments=8, rings=5),
            *_ring(4, 0.15, 0.018, 0.02, WHITE, WHITE, z=0.41, glow=0.9)]


def _dewcatcher():
    stem, dew = (24, 118, 104), (150, 250, 246)
    parts = _ring(6, 0.24, 0.04, 0.10, DEEP, stem, droop=0.02)
    for k in range(9):
        a, r = k * 2.4, 0.09 + 0.022 * k
        x, y, h = math.cos(a) * r, math.sin(a) * r, 0.36 + 0.06 * (k % 4)
        parts += [_stalk(x * 0.55, y * 0.55, x, y, h, stem, 0.017),
                  _ball(0.026, h + 0.02, dew, x, y, 0.5, rz=0.034, segments=6, rings=5)]
    return parts


def _seedpod():
    parts = _ring(6, 0.28, 0.06, 0.10, DEEP, GREEN, droop=0.03)
    colors = [PLANTS[key].color for key in ("firebloom", "swiftthistle", "mageroyal",
                                            "icecap", "sungrass")]
    for x, y, h, r in ((0.0, 0.04, 0.48, 0.13), (0.21, -0.06, 0.30, 0.085),
                       (-0.20, -0.05, 0.32, 0.085)):
        parts += [_stalk(x * 0.3, y * 0.3, x, y, h, GREEN, 0.03),
                  _lathe([(0.0, h - r * 0.4, DEEP), (r * 0.8, h, GREEN), (r, h + r * 0.55, LIGHT),
                          (r * 0.78, h + r * 0.75, GREEN), (0.0, h + r * 0.55, DEEP)], 10, x, y)]
        for k, tone in enumerate(colors):
            a = math.tau * k / 5
            parts.append(_ball(r * 0.21, h + r * 0.72, tone, x + math.cos(a) * r * 0.45,
                               y + math.sin(a) * r * 0.45, 0.2, segments=6, rings=4))
    return parts


def _lotus():
    gold, amber = (252, 214, 50), (206, 146, 10)
    return [_lathe([(0.0, 0.0, DEEP), (0.34, 0.01, GREEN), (0.32, 0.035, LIGHT),
                    (0.0, 0.04, GREEN)], 12),
            *_ring(9, 0.38, 0.10, 0.18, amber, gold, z=0.04, glow=0.2),
            *_ring(8, 0.27, 0.09, 0.30, amber, gold, z=0.05, turn=0.35, glow=0.28),
            *_ring(6, 0.15, 0.07, 0.36, gold, (255, 240, 150), z=0.06, turn=0.7, glow=0.4),
            _ball(0.07, 0.20, (255, 246, 190), glow=0.7, segments=8, rings=5)]


_RECIPES = {
    "sungrass": _sungrass, "fadeleaf": _fadeleaf, "icecap": _icecap,
    "firebloom": _firebloom, "sorrowmoss": _sorrowmoss, "swiftthistle": _swiftthistle,
    "blindweed": _blindweed, "stormvine": _stormvine, "earthroot": _earthroot,
    "mageroyal": _mageroyal, "starflower": _starflower, "dewcatcher": _dewcatcher,
    "seedpod": _seedpod, "lotus": _lotus,
}


@lru_cache(maxsize=None)
def plant_mesh(key: str) -> Mesh:
    mesh = Mesh()
    for part in _RECIPES[key]():
        mesh.add(part)
    return mesh


@lru_cache(maxsize=None)
def seed_mesh(key: str) -> Mesh:
    """A plump seed lying on its side: bright above, darker below, one seam."""
    color = PLANTS[key].color
    light, dark = mix(color, WHITE, 0.30), shade(color, 0.62)
    body = _ball(0.15, 0.0, color, rz=0.24, segments=14, rings=10, flat=0.72)
    body = body.rotated_y(math.radians(62)).translated((0.0, 0.0, 0.16))
    low = min(v[2] for v in body.vertices)
    span = max(v[2] for v in body.vertices) - low
    faces = []
    for face in body.faces:
        height = (sum(body.vertices[i][2] for i in face.indices) / len(face.indices)
                  - low) / span
        tone = light if height > 0.66 else color if height > 0.36 else dark
        faces.append(Face(face.indices, shade(tone, 0.90 + 0.16 * height), face.glow))
    mesh = Mesh()
    mesh.add(Mesh(body.vertices, faces))
    mesh.add(_gem(0.020, 0.0, 0.03, 0.07, shade(dark, 0.7), 0.0).rotated_y(
        math.radians(62)).translated((0.205, 0.0, 0.265)))
    mesh.add(_ball(0.026, 0.265, mix(color, WHITE, 0.75), -0.02, -0.075, 0.35, segments=6,
                   rings=4))
    # Ground size; turned so that icons show its long side.
    small = Mesh()
    small.add(mesh.scaled(0.52).rotated_z(math.radians(58)))
    return small


def install(models) -> None:
    def builder(source, key):
        def build(color, accent=None) -> Mesh:
            mesh = Mesh()
            for part in source(key).parts:
                mesh.add(part.mesh)
            return mesh
        return build

    for key in _RECIPES:
        models._BUILDERS[f"plant_{key}"] = builder(plant_mesh, key)
    for key in SEED_PLANTS:
        models._BUILDERS[f"item_{SEED_PREFIX}{key}"] = builder(seed_mesh, key)
