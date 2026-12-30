"""Straight swords, daggers and everything that is shot or thrown, without steps.

The voxel weapons end in little staircases: a sword's point came out as three
blocks.  These recipes take their place, drawn with the lofting tools of
``forged_weapons``: ground bevels, a fuller and a point that really is one,
bows with bent limbs, crossbows with a sprung prod.

The frame is the old one, so hands, sheaths and the flight of a missile stay as
they were: z runs from the pommel (0) to the point, x is the width of the blade,
the front looks along -y.  Heights and guards match the models they replace.
"""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, panel, tube
from game.render3d.forged_weapons import (
    EDGE, FLAT, GOLD, GOLD_DARK, LEATHER, LEATHER_DARK, STEEL, STEEL_DARK, WOOD, WOOD_DARK, _axe, _block, _haft,
    _loft, _spike, _turned, _whole)
from game.render3d.geometry import Color, Face, Mesh, mix, shade

IRON: Color = (96, 98, 108)
STRING: Color = (232, 226, 208)
BONE: Color = (226, 216, 188)


# ---------------------------------------------------------------------------
# Blades
# ---------------------------------------------------------------------------
def _blade(z0: float, z1: float, half: float, thick: float, *, waist=1.0, belly=0.0, point=0.20, fuller=0.62,
           flat: Color = FLAT, core: Color = STEEL, edge: Color = EDGE, glow=0.0, wet: Color | None = None) -> Mesh:
    """Double-edged blade; ``fuller`` is the share that carries the groove.

    ``waist`` is the width at the end of the straight part, ``belly`` swells the
    middle and ``point`` the share of the length that draws in to the tip.
    """
    length = z1 - z0
    straight = 1.0 - point
    rows = []
    for i in range(6):
        t = i / 5
        rows.append((t * straight, (1.0 + (waist - 1.0) * t) * (1.0 + belly * math.sin(t * math.pi))))
    # An ogive: the edges leave the straight part without a corner and meet in a point.
    for i in range(1, 7):
        t = i / 6
        rows.append((straight + point * t, waist * math.cos(t * math.pi / 2) ** 0.85 if i < 6 else 0.0))
    rings = []
    for share, wide in rows:
        z, h = z0 + length * share, half * wide
        t = thick / 2 * min(1.0, 0.25 + 0.75 * wide / max(0.4, waist))
        if wide <= 0.0:
            t = 0.0
        groove = t * (0.45 if share < fuller else 1.0)
        rings.append([(-h, 0.0, z), (-h * 0.50, -t, z), (0.0, -groove, z), (h * 0.50, -t, z),
                      (h, 0.0, z), (h * 0.50, t, z), (0.0, groove, z), (-h * 0.50, t, z)])

    def paint(i, j):
        if wet is not None and i > 5:
            return shade(wet, 1.25) if j in (0, 3, 4, 7) else wet
        return edge if j in (0, 3, 4, 7) else (core if j in (1, 6) else flat)
    return _loft(rings, paint, glow=glow)


def _grip(z0: float, z1: float, radius: float, dark: Color = LEATHER_DARK, light: Color = LEATHER, turns=6) -> Mesh:
    """Leather wound round a slightly swelling grip."""
    rows = []
    for i in range(turns * 2 + 1):
        t = i / (turns * 2)
        rows.append((z0 + (z1 - z0) * t, radius * (0.90 + 0.16 * math.sin(t * math.pi)) * (1.07 if i % 2 else 0.95)))
    return _turned(rows, lambda i, _j: light if i % 2 else dark, flat=0.74)


def _pommel(z: float, size: float, metal: Color, gem: Color | None = None) -> list[Mesh]:
    parts = [_turned([(z, size * 0.45), (z + size * 0.35, size * 0.95), (z + size * 0.95, size), (z + size * 1.45, size * 0.55)], metal,
                     flat=0.72)]
    if gem:
        parts.append(ball((0.0, -size * 0.66, z + size * 0.80), size * 0.42, gem, ry=size * 0.24, segments=6, rings=3))
    return parts


def _guard(z: float, half: float, metal: Color, *, droop=0.0, tall=0.016, deep=0.018, knob=1.25) -> Mesh:
    """A bar across the grip, tapering and turning up or down at its ends."""
    rows = []
    for t in (-1.0, -0.90, -0.55, -0.16, 0.16, 0.55, 0.90, 1.0):
        far = abs(t)
        size = (knob if far > 0.85 else 1.0) * (1.28 - 0.42 * min(1.0, far * 1.3) if far < 0.85 else 0.90) * (0.55 if far == 1.0 else 1.0)
        rows.append(_block(t * half, deep * size, tall * size, z + droop * far * far, tall * 0.34 * size))
    return _loft(rows, lambda i, _j: shade(metal, 1.10) if i in (0, 3, 6) else metal)


def sword(height: float, guard: float, half: float, cross: float, *, metal: Color = GOLD, wrap=(LEATHER_DARK, LEATHER), droop=0.0,
          thick=0.030, gem: Color | None = None, grip=0.019, **blade) -> Mesh:
    size = 0.024 if height > 0.6 else 0.021
    return _whole(*_pommel(0.0, size, metal, gem), _grip(size * 1.35, guard - 0.010, grip, *wrap), _guard(guard, cross, metal, droop=droop),
                  _turned([(guard + 0.010, half * 0.80), (guard + 0.032, half * 0.62)], shade(metal, 0.84), flat=0.42),
                  _blade(guard + 0.018, height, half, thick, **blade))


def rapier() -> Mesh:
    """A needle behind a swept basket."""
    bow = [(0.0, 0.0), (0.038, 0.020), (0.049, 0.070), (0.040, 0.118), (0.010, 0.140)]
    ring = [(0.048 * math.cos(math.tau * i / 10), 0.034 * math.sin(math.tau * i / 10), 0.150 + 0.012 * math.cos(math.tau * i / 5)) for i in range(11)]
    return _whole(*_pommel(0.0, 0.021, GOLD), _grip(0.028, 0.135, 0.0165, (40, 34, 44), (84, 72, 92)), tube([(x, 0.0, z) for x, z in bow], 0.0065, GOLD, sides=5),
                  tube(ring, 0.0065, GOLD, sides=5), _guard(0.142, 0.052, GOLD, droop=0.018, tall=0.010, deep=0.012),
                  _blade(0.150, 0.74, 0.0145, 0.018, waist=0.62, point=0.16, fuller=0.35))


def sai() -> Mesh:
    """A blunt spike between two swept prongs."""
    parts = [_turned([(0.0, 0.014), (0.008, 0.022), (0.026, 0.021), (0.034, 0.014)], STEEL), _grip(0.032, 0.170, 0.0175, (104, 34, 34), (150, 56, 48)),
             _turned([(0.168, 0.024), (0.186, 0.022), (0.196, 0.015)], STEEL)]
    parts.append(_turned([(0.186, 0.0165), (0.300, 0.0145), (0.410, 0.0100), (0.455, 0.0060), (0.480, 0.0)], lambda _i, j: EDGE if j % 4 == 1 else STEEL))
    for side in (-1, 1):
        parts.append(tube([(0.0, 0.0, 0.180), (side * 0.080, 0.0, 0.184), (side * 0.128, 0.0, 0.220), (side * 0.132, 0.0, 0.290), (side * 0.158, 0.0, 0.350)],
                          [0.013, 0.012, 0.0105, 0.0085, 0.001], STEEL, sides=6, tones=(1.0, 1.06, 1.0, 1.15)))
    return _whole(*parts)


def throwing_knife() -> Mesh:
    rows = [(0.0, 0.010), (0.010, 0.016), (0.090, 0.012), (0.118, 0.015)]
    return _whole(_turned(rows, lambda i, _j: (LEATHER, LEATHER_DARK, GOLD_DARK)[i], flat=0.55), _blade(0.112, 0.360, 0.029, 0.013, waist=0.86, belly=0.10, point=0.42, fuller=0.0))


def kunai() -> Mesh:
    """Ring, wrapped handle and a leaf of black steel with bright edges."""
    circle = [(0.022 * math.cos(math.tau * i / 10), 0.0, 0.024 + 0.022 * math.sin(math.tau * i / 10)) for i in range(11)]
    rows = [(0.150, 0.012), (0.185, 0.040), (0.205, 0.050), (0.235, 0.046), (0.290, 0.029), (0.345, 0.011), (0.380, 0.0)]
    rings = []
    for z, half in rows:
        t = 0.012 * min(1.0, half / 0.03)
        rings.append([(-half, 0.0, z), (0.0, -t, z), (half, 0.0, z), (0.0, t, z)])
    return _whole(tube(circle, 0.0065, IRON, sides=5), _grip(0.046, 0.155, 0.013, (112, 30, 34), (164, 52, 48), turns=5),
                  _loft(rings, lambda i, j: (84, 88, 102) if (i + j) % 2 else (188, 194, 206)))


# ---------------------------------------------------------------------------
# Bows, crossbows, sling
# ---------------------------------------------------------------------------
def _limb(path, sizes, front: Color, back: Color) -> Mesh:
    """A flat limb bent in the x-z plane: broad in y, thin in the bend."""
    rings = []
    for i, ((x, z), (wide, thin)) in enumerate(zip(path, sizes)):
        (ax, az), (bx, bz) = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        length = math.hypot(bx - ax, bz - az) or 1.0
        nx, nz = (bz - az) / length, -(bx - ax) / length
        rings.append([(x + nx * thin * u, wide * v, z + nz * thin * u) for u, v in
                      ((1.0, -0.6), (1.0, 0.6), (0.3, 1.0), (-1.0, 0.7), (-1.0, -0.7), (0.3, -1.0))])
    return _loft(rings, lambda _i, j: back if j in (0,) else front if j == 3 else mix(front, back, 0.5))


def bow(height: float, depth: float, *, front: Color, back: Color, recurve=0.0, horn: Color = BONE, wrap=(LEATHER_DARK, LEATHER),
        metal: Color | None = None, wide=0.021) -> Mesh:
    """The archer's side (the string) is at +x, the riser stands at x = 0."""
    mid, half = height / 2, height / 2
    parts = []
    tips = []
    for way in (1, -1):
        path, sizes = [], []
        for i in range(11):
            t = i / 10
            # The limb leaves the riser straight, bends, and a recurve flicks away again.
            x = depth * (t ** 1.9) - recurve * max(0.0, (t - 0.74) / 0.26) ** 1.6
            path.append((x, mid + way * half * (0.07 + 0.93 * math.sin(t * 1.35) / math.sin(1.35))))
            sizes.append((wide * (1.0 - 0.58 * t), 0.0135 * (1.0 - 0.52 * t)))
        parts.append(_limb(path, sizes, front, back))
        tx, tz = path[-1]
        tips.append((path[-2][0] + 0.012, path[-2][1]))
        parts.append(ball((tx, 0.0, tz), 0.0135, horn, rz=0.017, segments=6, rings=4))
        for k in (4, 7):                        # silk bindings
            x, z = path[k]
            parts.append(tube([(x, 0.0, z - 0.012), (x, 0.0, z + 0.012)], sizes[k][0] * 1.12, metal or shade(back, 0.55), sides=7, flat=0.86))
    parts.append(_loft([
        [(x * k, y * k, z) for x, y in ((0.020, -0.013), (0.020, 0.013), (0.0, 0.022), (-0.022, 0.012), (-0.022, -0.012), (0.0, -0.022))]
        for z, k in ((mid - 0.130, 0.70), (mid - 0.075, 1.0), (mid - 0.030, 0.86), (mid + 0.030, 0.90), (mid + 0.060, 1.08), (mid + 0.130, 0.70))],
        lambda i, _j: (back, wrap[0], wrap[1], wrap[0], back)[i]))
    parts.append(tube([(tips[1][0], 0.0, tips[1][1]), (tips[0][0], 0.0, tips[0][1])], 0.0038, STRING, sides=4))
    parts.append(tube([(tips[0][0], 0.0, mid - 0.040), (tips[0][0], 0.0, mid + 0.040)], 0.0065, shade(STRING, 0.62), sides=5))
    return _whole(*parts)


def crossbow(size: float = 1.0, *, wood: Color = WOOD, metal: Color = STEEL, heavy=False) -> Mesh:
    """Stock, sprung steel prod, stirrup, trigger and a bolt on the rail."""
    dark = shade(wood, 0.66)
    stock = [(0.0, 0.030, 0.040, 0.012), (0.030, 0.034, 0.048, 0.010), (0.110, 0.028, 0.034, 0.004), (0.190, 0.022, 0.026, 0.0), (0.270, 0.026, 0.030, 0.0),
             (0.440, 0.026, 0.028, 0.0), (0.560, 0.020, 0.022, 0.0)]
    rings = [[(hx * u, y0 + hy * v, z) for u, v in ((-1, -0.5), (-0.6, -1), (0.6, -1), (1, -0.5), (1, 0.6), (0.5, 1), (-0.5, 1), (-1, 0.6))] for z, hx, hy, y0 in stock]
    parts = [_loft(rings, lambda i, j: (dark if i in (0, 3) else wood) if j not in (1,) else shade(wood, 1.16))]
    parts.append(_loft([[(x, y, z) for x, y in ((-0.009, -0.030), (0.009, -0.030), (0.009, -0.022), (-0.009, -0.022))] for z in (0.200, 0.585)], metal))
    span, layers = 0.25, 2 if heavy else 1
    for layer in range(layers):
        for side in (-1, 1):
            path = [(0.0, 0.530 + 0.012 * layer), (side * 0.080, 0.538 + 0.010 * layer), (side * 0.160, 0.520 + 0.006 * layer), (side * 0.215, 0.482), (side * span * (1 - 0.16 * layer), 0.440 + 0.05 * layer)]
            parts.append(tube([(x, -0.012 - 0.012 * layer, z) for x, z in path], [0.0185, 0.0175, 0.0145, 0.0110, 0.0060], metal if layer == 0 else IRON, sides=6, flat=1.35,
                              tones=(0.92, 1.06, 1.12, 1.0)))
    for side in (-1, 1):
        parts.append(ball((side * span, -0.012, 0.440), 0.012, GOLD, segments=6, rings=3))
        parts.append(tube([(side * span, -0.018, 0.442), (0.0, -0.034, 0.300)], 0.0036, STRING, sides=4))
        parts.append(tube([(side * 0.030, -0.012, 0.560), (side * 0.046, -0.010, 0.610), (side * 0.030, -0.008, 0.650), (0.0, -0.008, 0.660)], 0.0070, IRON, sides=5))
        parts.append(tube([(side * 0.028, 0.012, 0.505), (side * 0.026, -0.030, 0.555)], 0.0085, (180, 158, 116), sides=5))
    parts += [_turned([(0.285, 0.020), (0.315, 0.020)], IRON, flat=1.45), tube([(0.0, 0.026, 0.250), (0.0, 0.070, 0.225), (0.0, 0.080, 0.170)], [0.0085, 0.0075, 0.004], IRON, sides=5),
              _turned([(0.300, 0.0062), (0.640, 0.0058)], (190, 160, 112), sides=6).translated((0.0, -0.038, 0.0)), _spike(0.630, 0.720, 0.0165, 0.0085).translated((0.0, -0.038, 0.0))]
    for side in (-1, 1):
            parts.append(panel([(side * 0.004, -0.038, 0.305), (side * 0.026, -0.044, 0.300), (side * 0.026, -0.044, 0.340), (side * 0.004, -0.038, 0.375)], (206, 70, 58)))
    if heavy:
        parts += [tube([(-0.052, 0.020, 0.100), (0.052, 0.020, 0.100)], 0.016, IRON, sides=7), tube([(0.052, 0.020, 0.100), (0.066, -0.020, 0.080), (0.090, -0.022, 0.080)], 0.0075, IRON, sides=5),
                  tube([(-0.052, 0.020, 0.100), (-0.066, 0.058, 0.120), (-0.090, 0.060, 0.120)], 0.0075, IRON, sides=5), _turned([(0.375, 0.031), (0.400, 0.031)], IRON, flat=1.15)]
    else:
        parts.append(_turned([(0.120, 0.031), (0.138, 0.031)], GOLD_DARK, flat=1.15))
    return _whole(_whole(*parts).scaled(size))


def sling() -> Mesh:
    """Two cords, a leather cradle and the stone in it."""
    cord = (150, 118, 76)
    parts = [_turned([(0.0, 0.012), (0.012, 0.022), (0.070, 0.022), (0.082, 0.013)], LEATHER, flat=0.8)]
    for side in (-1, 1):
        path = [(side * 0.006, 0.0, 0.070), (side * 0.030, side * 0.006, 0.150), (side * 0.026, -side * 0.006, 0.230), (side * 0.052, 0.0, 0.330)]
        parts.append(tube(path, [0.0075, 0.0070, 0.0070, 0.0085], cord, sides=5, tones=(1.0, 0.82, 1.0)))
    cup = []
    for i in range(7):
        t = i / 6
        x = -0.070 + 0.140 * t
        deep = math.sin(t * math.pi)
        cup.append([(x, y * (0.012 + 0.036 * deep), 0.340 - 0.034 * deep + z) for y, z in ((-1.0, 0.010), (-0.6, -0.010), (0.6, -0.010), (1.0, 0.010), (0.6, 0.004), (-0.6, 0.004))])
    parts += [_loft(cup, lambda _i, j: shade(LEATHER, 1.35) if j > 2 else LEATHER), ball((0.0, 0.0, 0.366), 0.048, (150, 148, 142), rz=0.040, segments=8, rings=5),
              ball((0.014, -0.030, 0.382), 0.018, (178, 176, 168), segments=5, rings=3)]
    return _whole(*parts)


# ---------------------------------------------------------------------------
# Thrown
# ---------------------------------------------------------------------------
def dart(height=0.34, tip: Color = STEEL, wet: Color | None = None, feather: Color = (222, 214, 196)) -> Mesh:
    parts = [_turned([(0.0, 0.0050), (0.012, 0.0072), (height * 0.62, 0.0070)], WOOD, sides=6), _turned([(height * 0.56, 0.0110), (height * 0.60, 0.0135), (height * 0.68, 0.0120), (height * 0.71, 0.0080)], wet or IRON, sides=7)]
    parts.append(_loft([[(x * r, y * r, z) for x, y in ((1, 0), (0, 1), (-1, 0), (0, -1))] for z, r in ((height * 0.70, 0.0070), (height * 0.78, 0.0155), (height * 0.86, 0.0105), (height, 0.0))],
                       lambda i, j: (shade(wet, 1.25) if wet else EDGE) if (i + j) % 2 else (wet or tip), glow=0.35 if wet else 0.0))
    for i in range(3):
        a = math.tau * i / 3 + 0.5
        c, s = math.cos(a), math.sin(a)
        parts.append(panel([(c * 0.006, s * 0.006, 0.020), (c * 0.034, s * 0.034, 0.004), (c * 0.034, s * 0.034, 0.060), (c * 0.006, s * 0.006, 0.100)], shade(feather, 1.0 - 0.13 * i)))
    return _whole(*parts)


def javelin(height=0.88, *, wrap: Color = (150, 48, 42), head=0.17, half=0.030, tail=False) -> Mesh:
    grip = (height * 0.40, height * 0.54)
    parts = [_haft(0.0, height - head * 0.80, 0.0125, grip, 6), _turned([(height - head * 1.02, 0.0165), (height - head * 0.92, 0.0185), (height - head * 0.76, 0.0130)], GOLD_DARK),
             _blade(height - head * 0.86, height, half, 0.020, waist=0.55, belly=0.42, point=0.55, fuller=0.0)]
    parts.append(_turned([(height - head * 1.12, 0.0150), (height - head * 1.04, 0.0150)], wrap))
    if tail:
        for s in (-1, 1):
            parts.append(panel([(s * 0.012, 0.0, height - head * 1.10), (s * 0.060, 0.004, height - head * 1.42), (s * 0.034, 0.0, height - head * 1.30), (s * 0.014, 0.0, height - head * 1.34)], wrap))
    return _whole(*parts)


def fishing_spear() -> Mesh:
    parts = [_haft(0.0, 0.700, 0.0125, (0.33, 0.45), 5), _turned([(0.660, 0.018), (0.700, 0.019), (0.712, 0.012)], (170, 152, 110))]
    for side in (-1, 1):
        parts.append(tube([(0.0, 0.0, 0.690), (side * 0.034, 0.0, 0.730), (side * 0.036, 0.0, 0.790), (side * 0.030, 0.0, 0.840)], [0.010, 0.0095, 0.0085, 0.0005], STEEL, sides=5, tones=(0.9, 1.05, 1.2)))
        parts.append(_hook([(side * 0.036, 0.800), (side * 0.020, 0.786), (side * 0.010, 0.768)], [(0.006, 0.004), (0.005, 0.003), (0.0005, 0.0005)]))
    parts.append(_spike(0.700, 0.838, 0.0105, 0.0085))
    return _whole(*parts)


def _hook(path, sizes) -> Mesh:
    return tube([(x, 0.0, z) for x, z in path], [half for half, _t in sizes], EDGE, sides=4)


def trident() -> Mesh:
    parts = [_haft(0.0, 0.690, 0.0135, (0.34, 0.47), 6), _turned([(0.640, 0.019), (0.668, 0.024), (0.692, 0.020), (0.706, 0.013)], GOLD)]
    for side in (-1, 1):
        parts.append(tube([(0.0, 0.0, 0.692), (side * 0.050, 0.0, 0.700), (side * 0.072, 0.0, 0.738), (side * 0.066, 0.0, 0.830)], [0.0125, 0.0120, 0.0105, 0.0090], STEEL, sides=6))
        parts.append(_blade(0.815, 0.895, 0.0185, 0.012, point=0.72, fuller=0.0).translated((side * 0.066, 0.0, 0.0)))
    parts += [_turned([(0.700, 0.0125), (0.825, 0.0100)], STEEL), _blade(0.805, 0.920, 0.0225, 0.014, point=0.70, fuller=0.0)]
    return _whole(*parts)


def shuriken() -> Mesh:
    """Four curved points around a ring; it lies flat."""
    mesh = Mesh()
    parts = []
    for k in range(4):
        a = math.tau * k / 4
        rows = []
        for r, half, bend in ((0.034, 0.030, 0.0), (0.070, 0.036, 0.05), (0.115, 0.026, 0.13), (0.155, 0.012, 0.22), (0.180, 0.0, 0.28)):
            c, s = math.cos(a + bend), math.sin(a + bend)
            t = 0.010 * min(1.0, half / 0.02 + 0.1)
            rows.append([(c * r - s * half, s * r + c * half, 0.010), (c * r, s * r, 0.010 + t), (c * r + s * half, s * r - c * half, 0.010), (c * r, s * r, 0.010 - t)])
        parts.append(_loft(rows, lambda _i, j: EDGE if j in (0, 3) else FLAT))
    circle = [(0.030 * math.cos(math.tau * i / 12), 0.030 * math.sin(math.tau * i / 12), 0.010) for i in range(13)]
    parts.append(tube(circle, 0.0105, IRON, sides=6))
    for part in parts:
        mesh.add(part)
    return mesh


def boomerang(heavy=False) -> Mesh:
    """Two carved arms with painted bands (or iron tips)."""
    wood, band = ((140, 92, 50), (222, 204, 160)) if not heavy else ((112, 78, 52), STEEL)
    path = []
    for i in range(13):
        t = i / 6 - 1.0
        path.append((0.255 - 0.275 * abs(t) ** 1.35, 0.270 * t))
    rings = []
    for i, (x, y) in enumerate(path):
        (ax, ay), (bx, by) = path[max(0, i - 1)], path[min(12, i + 1)]
        length = math.hypot(bx - ax, by - ay)
        nx, ny = (by - ay) / length, -(bx - ax) / length
        end = min(1.0, 0.55 + 0.45 * min(i, 12 - i) / 1.5)
        half, thick = (0.040 if heavy else 0.034) * end, (0.018 if heavy else 0.014) * end
        rings.append([(x + nx * half * u, y + ny * half * u, 0.020 + thick * v) for u, v in ((1.0, 0.0), (0.45, 1.0), (-0.45, 1.0), (-1.0, 0.0), (-0.45, -1.0), (0.45, -1.0))])
    return _whole(_loft(rings, lambda i, j: band if i in ((0, 1, 10, 11) if heavy else (1, 4, 7, 10)) else shade(wood, 1.14 if j == 1 else 1.0)))


def tomahawk() -> Mesh:
    root = [(-0.010, 0.375), (-0.010, 0.415), (-0.010, 0.455)]
    waist = [(-0.055, 0.352), (-0.062, 0.415), (-0.055, 0.474)]
    edge = [(-0.108, 0.318), (-0.132, 0.412), (-0.112, 0.500)]
    return _whole(_haft(0.0, 0.480, 0.0155, (0.030, 0.150), 5), _axe(root, waist, edge, 0.030), _turned([(0.372, 0.022), (0.380, 0.026), (0.450, 0.026), (0.458, 0.020)], IRON),
                  _loft([_block(x, y, z, 0.415, c) for x, y, z, c in ((0.018, 0.016, 0.022, 0.004), (0.058, 0.013, 0.018, 0.004), (0.096, 0.002, 0.003, 0.0005))], STEEL_DARK),
                  tube([(0.010, -0.018, 0.350), (0.034, -0.026, 0.290), (0.026, -0.022, 0.240)], [0.004, 0.012, 0.001], (206, 60, 48), sides=4, flat=0.3),
                  tube([(-0.006, -0.018, 0.350), (-0.014, -0.028, 0.300), (-0.020, -0.024, 0.256)], [0.004, 0.011, 0.001], (238, 232, 214), sides=4, flat=0.3))


def bolas() -> Mesh:
    parts = [ball((0.0, 0.0, 0.040), 0.026, LEATHER_DARK, segments=7, rings=4)]
    for k, r in enumerate((0.235, 0.225, 0.245)):
        a = math.tau * k / 3 + 0.35
        x, y = math.cos(a) * r, math.sin(a) * r
        parts.append(tube([(0.0, 0.0, 0.040), (x * 0.5 + y * 0.10, y * 0.5 - x * 0.10, 0.034), (x * 0.86, y * 0.86, 0.042)], 0.0075, (178, 150, 104), sides=5, tones=(1.0, 0.84)))
        parts.append(ball((x, y, 0.045), 0.045, (132, 132, 128), segments=8, rings=5))
        parts.append(tube([(x * 0.80, y * 0.80, 0.045), (x * 0.90, y * 0.90, 0.045)], 0.018, IRON, sides=6))
    return _whole(*parts)


def throwing_stone() -> Mesh:
    stone = ball((0.0, 0.0, 0.075), 0.105, (140, 138, 130), ry=0.082, rz=0.074, segments=9, rings=6)
    verts = [(x * (1 + 0.07 * math.sin(i * 2.7)), y * (1 + 0.08 * math.cos(i * 1.9)), z + 0.006 * math.sin(i * 3.1)) for i, (x, y, z) in enumerate(stone.vertices)]
    return _whole(Mesh(verts, stone.faces))


def throwing_club() -> Mesh:
    rows = [(0.0, 0.016), (0.012, 0.022), (0.030, 0.018), (0.180, 0.021), (0.260, 0.032), (0.330, 0.052), (0.390, 0.060), (0.440, 0.052), (0.468, 0.026)]
    parts = [_turned(rows, lambda i, j: LEATHER if i == 2 else (WOOD if j % 3 else WOOD_DARK), sides=9)]
    for i in range(8):
        a, z = math.tau * i / 8 + (0.4 if i % 2 else 0.0), 0.350 + 0.052 * (i % 2)
        base = (math.cos(a) * 0.050, math.sin(a) * 0.050, z)
        parts.append(tube([base, (base[0] * 1.62, base[1] * 1.62, z + 0.008)], [0.012, 0.0005], STEEL, sides=5))
    return _whole(*parts)


def throwing_hammer() -> Mesh:
    head = [(-0.092, 0.036, 0.042, 0.010), (-0.080, 0.046, 0.054, 0.010), (-0.050, 0.046, 0.054, 0.010), (-0.040, 0.034, 0.040, 0.008), (0.040, 0.034, 0.040, 0.008), (0.050, 0.046, 0.054, 0.010),
            (0.080, 0.046, 0.054, 0.010), (0.092, 0.036, 0.042, 0.010)]
    return _whole(_turned([(0.0, 0.018), (0.012, 0.023), (0.026, 0.018)], IRON), _haft(0.020, 0.420, 0.0165, (0.040, 0.170), 5),
                  _loft([_block(x, y, z, 0.375, c) for x, y, z, c in head], lambda i, _j: STEEL if i in (0, 1, 5, 6) else (GOLD if i == 3 else STEEL_DARK)), _turned([(0.408, 0.022), (0.432, 0.020), (0.440, 0.010)], GOLD_DARK))


def force_cube() -> Mesh:
    """A dark cube with ground edges; the force inside shines through its seams."""
    dark, seam, h, mid = (52, 48, 60), (255, 142, 52), 0.105, 0.125
    def layer(z, k, cut):
        a, b = h * k, h * k - cut
        return [(-a, -b, z), (-b, -a, z), (b, -a, z), (a, -b, z), (a, b, z), (b, a, z), (-b, a, z), (-a, b, z)]
    rows = [layer(mid + h * z, k, 0.022) for z, k in ((-1.0, 0.80), (-0.80, 1.0), (-0.13, 1.0), (-0.09, 0.90), (0.09, 0.90), (0.13, 1.0), (0.80, 1.0), (1.0, 0.80))]
    parts = [_loft(rows, lambda i, j: seam if i == 3 else shade(dark, 1.35) if i in (0, 6) or j % 2 == 0 else dark, glow=lambda i, _j: 0.85 if i == 3 else 0.0)]
    for x, y in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        for up in (-1, 1):                      # a glowing eye in the middle of each half
            at = (x * h * 0.98, y * h * 0.98, mid + up * h * 0.47)
            core = ball(at, 0.026 if y else 0.010, seam, ry=0.010 if y else 0.026, rz=0.026, segments=6, rings=4)
            parts.append(Mesh(core.vertices, [Face(f.indices, f.color, 0.85) for f in core.faces]))
    parts.append(_turned([(mid + h * 0.99, 0.036), (mid + h * 1.07, 0.028)], seam, sides=8))
    return _whole(*parts)


def _sized(mesh: Mesh, size: float, flat=False) -> Mesh:
    """Scaled to its true length (or, lying flat, to its footprint), standing on the floor."""
    low = min(v[2] for v in mesh.vertices)
    span = max(max(v[i] for v in mesh.vertices) - min(v[i] for v in mesh.vertices) for i in (0, 1)) if flat else \
        max(v[2] for v in mesh.vertices) - low
    k = size / span
    return _whole(mesh.translated((0.0, 0.0, -low)).scaled(k))


_BLUE, _CRIMSON, _BLACK = ((34, 46, 84), (62, 82, 138)), ((74, 24, 28), (128, 44, 44)), ((26, 24, 30), (62, 58, 70))
_RUST = (136, 122, 108)

SMOOTH = {
    "worn_shortsword": lambda: sword(0.52, 0.130, 0.032, 0.088, metal=(120, 104, 62), point=0.24, flat=_RUST, core=(116, 112, 108), edge=(188, 184, 172), wrap=((52, 44, 38), (82, 70, 58))),
    "dagger": lambda: sword(0.46, 0.110, 0.030, 0.078, metal=GOLD, point=0.46, waist=0.86, fuller=0.36, droop=0.012),
    "poisoned_dagger": lambda: sword(0.46, 0.110, 0.030, 0.078, metal=GOLD, point=0.46, waist=0.86, fuller=0.36, droop=0.012, wet=(96, 196, 66)),
    "dirk": lambda: sword(0.46, 0.115, 0.023, 0.058, metal=IRON, point=0.72, waist=0.74, fuller=0.25, wrap=_BLACK),
    "shortsword": lambda: sword(0.55, 0.115, 0.034, 0.098, metal=(188, 134, 52), point=0.24, droop=0.014),
    "sword": lambda: sword(0.80, 0.150, 0.037, 0.120, metal=(196, 122, 52), point=0.17, droop=-0.016, waist=0.86),
    "bastard_sword": lambda: sword(0.86, 0.200, 0.035, 0.128, metal=(196, 168, 88), point=0.18, waist=0.82, droop=0.020, wrap=_BLACK),
    "longsword": lambda: sword(0.88, 0.180, 0.034, 0.142, metal=GOLD, point=0.16, waist=0.84, gem=(196, 44, 52)),
    "broadsword": lambda: sword(0.88, 0.180, 0.052, 0.120, metal=GOLD, point=0.15, waist=0.94, thick=0.034, droop=-0.020, wrap=_BLUE, gem=(66, 118, 214)),
    "greatsword": lambda: sword(1.00, 0.280, 0.050, 0.160, metal=(154, 60, 46), point=0.15, waist=0.86, thick=0.036, droop=0.026, wrap=_CRIMSON, grip=0.021),
    "rapier": rapier, "sai": sai, "throwing_knife": throwing_knife, "kunai": kunai,
    "bow": lambda: bow(1.26, 0.165, front=(120, 78, 42), back=(176, 128, 74)),
    "shortbow": lambda: bow(0.89, 0.150, front=(142, 100, 52), back=(202, 158, 92), recurve=0.040),
    "longbow": lambda: bow(1.22, 0.195, front=(104, 58, 34), back=(158, 98, 58), horn=(60, 50, 44)),
    "composite_longbow": lambda: bow(1.30, 0.235, front=(84, 42, 34), back=(214, 182, 120), recurve=0.090, metal=GOLD, horn=GOLD, wide=0.024, wrap=_CRIMSON),
    "crossbow": lambda: crossbow(1.0), "light_crossbow": lambda: crossbow(0.78, wood=(172, 128, 74)),
    "heavy_crossbow": lambda: crossbow(1.17, wood=(98, 66, 44), heavy=True), "sling": sling,
    "dart": dart, "incendiary_dart": lambda: dart(wet=(246, 128, 34), feather=(236, 178, 120)), "curare_dart": lambda: dart(wet=(76, 176, 62), feather=(196, 214, 170)),
    "tipped_dart": lambda: dart(wet=(206, 48, 46), feather=(226, 184, 178)),
    "javelin": javelin, "throwing_spear": lambda: javelin(0.86, wrap=(62, 96, 150), half=0.034, tail=True), "fishing_spear": fishing_spear, "trident": trident,
    "spear": lambda: javelin(1.00, wrap=(196, 44, 40), head=0.20, half=0.040, tail=True),
    "shuriken": shuriken, "boomerang": boomerang, "heavy_boomerang": lambda: boomerang(True), "tomahawk": tomahawk, "bolas": lambda: _sized(bolas(), 0.52, flat=True), "throwing_stone": lambda: _sized(throwing_stone(), 0.32, flat=True),
    "throwing_club": lambda: _sized(throwing_club(), 0.52), "throwing_hammer": lambda: _sized(throwing_hammer(), 0.56), "force_cube": lambda: _sized(force_cube(), 0.42, flat=True),
}


def replace_in(recipes: dict) -> dict:
    """The registry of a voxel module with the smooth models in their place."""
    return {stem: SMOOTH.get(stem, recipe) for stem, recipe in recipes.items()}


__all__ = ["SMOOTH", "replace_in"]
