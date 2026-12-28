"""Smooth, lofted models: halberd, war hammer, wakizashi, ninjato, venom knife.

The other weapons stand on a voxel grid, which turns slants and curves into
stairs.  These five are lofted instead: a part is a list of rings, each ring
the same number of points, and neighbouring rings are joined by quads.  Hafts
come out round, blades keep a true curve and every edge is a ground bevel.

x is the blade width, y the thickness (front is -y), z points up; the pommel
stands on z = 0, as in ``voxel_weapons_t1``.
"""
from __future__ import annotations

import math

from game.render3d.geometry import Color, Face, Mesh, shade

STEEL: Color = (176, 180, 190)
STEEL_DARK: Color = (112, 116, 128)
FLAT: Color = (152, 158, 174)
EDGE: Color = (242, 244, 249)
WOOD: Color = (132, 92, 56)
WOOD_DARK: Color = (112, 77, 46)
LEATHER: Color = (78, 54, 38)
LEATHER_DARK: Color = (56, 39, 28)
GOLD: Color = (200, 166, 58)
GOLD_DARK: Color = (142, 114, 38)

# Brightness by the axis a face looks along: (+x, -x), (+y, -y), (+z, -z).
_TONES = ((1.02, 0.78), (0.84, 0.94), (1.16, 0.62))


def _normal(points):
    """Newell normal; its length is twice the area."""
    nx = ny = nz = 0.0
    for (ax, ay, az), (bx, by, bz) in zip(points, points[1:] + points[:1]):
        nx += (ay - by) * (az + bz)
        ny += (az - bz) * (ax + bx)
        nz += (ax - bx) * (ay + by)
    return nx, ny, nz


def _tone(points) -> float:
    normal = _normal(points)
    size = math.sqrt(sum(v * v for v in normal)) or 1.0
    return sum((v / size) ** 2 * pair[v < 0] for v, pair in zip(normal, _TONES))


def _loft(rings, color, caps=None, glow=0.0) -> Mesh:
    """Closed skin over ``rings``; ``color`` and ``glow`` may be f(row, side).

    Rings may shrink to a point.  The winding is turned outward at the end, so
    a recipe may list its points either way round.
    """
    paint = color if callable(color) else lambda _i, _j: color
    shine = glow if callable(glow) else lambda _i, _j: glow
    first, last = caps or (paint(0, 0), paint(len(rings) - 2, 0))
    verts, index, polygons = [], {}, []

    def polygon(points, tint, light):
        ids = []
        for point in points:
            point = tuple(round(v, 5) for v in point)
            if point not in index:
                index[point] = len(verts)
                verts.append(point)
            if index[point] not in ids:
                ids.append(index[point])
        if len(ids) > 2:
            polygons.append((ids, tint, light))

    n = len(rings[0])
    polygon(list(reversed(rings[0])), first, 0.0)
    for i, (low, high) in enumerate(zip(rings, rings[1:])):
        for j in range(n):
            k = (j + 1) % n
            polygon((low[j], low[k], high[k], high[j]), paint(i, j), shine(i, j))
    polygon(list(rings[-1]), last, 0.0)

    volume = 0.0
    for ids, _tint, _light in polygons:
        points = [verts[i] for i in ids]
        volume += sum(a * b for a, b in zip(_normal(points), points[0]))
    faces = []
    for ids, tint, light in polygons:
        if volume < 0.0:
            ids = ids[::-1]
        faces.append(Face(tuple(ids), shade(tint, _tone([verts[i] for i in ids])), light))
    return Mesh(verts, faces)


def _ring(z, rx, ry, sides=8, x=0.0):
    """Horizontal ring with a flat side towards the front."""
    return [(x + rx * math.cos(math.tau * (j + 0.5) / sides),
             ry * math.sin(math.tau * (j + 0.5) / sides), z) for j in range(sides)]


def _turned(rows, color, sides=8, caps=None, flat=1.0, x=0.0) -> Mesh:
    """Round piece from ``(z, radius)`` rows; ``flat`` squeezes the thickness."""
    return _loft([_ring(z, r, r * flat, sides, x) for z, r in rows], color, caps)


def _block(x, half_y, half_z, z, cut):
    """Chamfered rectangle across the x axis."""
    a, b = half_y - cut, half_z - cut
    return [(x, -half_y, z - b), (x, -half_y, z + b), (x, -a, z + half_z),
            (x, a, z + half_z), (x, half_y, z + b), (x, half_y, z - b),
            (x, a, z - half_z), (x, -a, z - half_z)]


def _haft(z0, z1, radius, wrap=None, turns=5) -> Mesh:
    """Slightly swelling round shaft, with leather wound round the grip."""
    rows = [(z0, radius * 0.94)]
    leather = set()
    if wrap is not None:
        low, high = wrap
        rows.append((low, radius))
        for i in range(turns):
            leather.add(len(rows))
            rows.append((low + (high - low) * i / turns, radius * 1.13))
        leather.add(len(rows) - 1)
        rows += [(high, radius * 1.13), (high, radius)]
    rows += [((rows[-1][0] + z1) / 2, radius * 1.02), (z1, radius * 0.94)]

    def paint(i, j):
        if i in leather:
            return LEATHER if i % 2 else LEATHER_DARK
        return WOOD if j % 3 else WOOD_DARK
    return _turned(rows, paint)


def _spike(z0, z1, half_x, half_y, x=0.0) -> Mesh:
    """Four-sided thrusting point on a short waist."""
    def ring(z, k):
        return [(x + half_x * k, 0.0, z), (x, half_y * k, z), (x - half_x * k, 0.0, z),
                (x, -half_y * k, z)]
    length = z1 - z0
    return _loft([ring(z0, 0.62), ring(z0 + length * 0.22, 1.0), ring(z0 + length * 0.60, 0.62),
                  ring(z1, 0.0)], lambda i, j: EDGE if (i + j) % 2 else STEEL)


def _hook(path, sizes) -> Mesh:
    """Beak tapering along ``path`` in the x-z plane; ends in a point."""
    rings = []
    for i, ((x, z), (half, thick)) in enumerate(zip(path, sizes)):
        (ax, az), (bx, bz) = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        length = math.hypot(bx - ax, bz - az)
        nx, nz = -(bz - az) / length, (bx - ax) / length
        # Blunt back, ridged flanks and a sharp inner edge.
        rings.append([(x + nx * half * u, thick * v, z + nz * half * u)
                      for u, v in ((1.0, -0.55), (1.0, 0.55), (0.1, 1.0), (-1.0, 0.0),
                                   (0.1, -1.0))])
    last = len(rings) - 2
    return _loft(rings, lambda i, j: EDGE if j in (2, 3) or i == last else STEEL)


def _axe(root, waist, edge, thick) -> Mesh:
    """Axe blade: three curves of (x, z) points from its foot to its horn.

    ``root`` sits in the socket, ``waist`` is where the grinding starts and
    ``edge`` is the cutting edge.
    """
    rings = []
    for (rx, rz), (wx, wz), (ex, ez) in zip(root, waist, edge):
        bx, bz = wx + (ex - wx) * 0.52, wz + (ez - wz) * 0.52
        half, mid, thin = thick / 2, thick * 0.34, thick * 0.17
        rings.append([(rx, -half, rz), (wx, -mid, wz), (bx, -thin, bz), (ex, 0.0, ez),
                      (bx, thin, bz), (wx, mid, wz), (rx, half, rz)])
    tint = (STEEL, FLAT, EDGE, EDGE, FLAT, STEEL, STEEL_DARK)
    return _loft(rings, lambda _i, j: tint[j], caps=(STEEL_DARK, STEEL))


def _sabre(spine, widths, thick, flat, temper, edge=EDGE) -> Mesh:
    """Single-edged blade: dull back, ridge, tempered band, bright edge.

    ``spine`` runs along the back from the collar to the point and ``widths``
    are measured across to the cutting edge (+x); a zero width ends the blade.
    """
    rings = []
    half = thick / 2
    for i, ((x, z), width) in enumerate(zip(spine, widths)):
        (ax, az), (bx, bz) = spine[max(i - 1, 0)], spine[min(i + 1, len(spine) - 1)]
        length = math.hypot(bx - ax, bz - az)
        nx, nz = (bz - az) / length, -(bx - ax) / length
        k = min(1.0, width / (widths[0] * 0.6))      # the point thins out too
        rings.append([(x + nx * width * u, half * v * k, z + nz * width * u)
                      for u, v in ((0.0, 0.55), (0.0, -0.55), (0.34, -1.0), (0.70, -0.52),
                                   (1.0, 0.0), (0.70, 0.52), (0.34, 1.0))])
    tint = (shade(flat, 0.8), flat, temper, edge, edge, temper, flat)
    return _loft(rings, lambda _i, j: tint[j])


def _wrapped_grip(z0, z1, half_x, half_y, diamonds, wrap, skin) -> Mesh:
    """Six-sided grip; the crossing cords leave diamonds open front and back."""
    mesh = Mesh()
    side = half_x * 0.62

    def add(points, color):
        base = len(mesh.vertices)
        mesh.vertices.extend(points)
        mesh.faces.append(Face(tuple(range(base, base + len(points))),
                               shade(color, _tone(points))))

    pitch = (z1 - z0) / diamonds
    for front in (1, -1):               # turning by half a circle gives the back
        def at(x, y, z):
            return (x * front, y * front, z)
        for i in range(diamonds):
            lo, mid, hi = z0 + pitch * i, z0 + pitch * (i + 0.5), z0 + pitch * (i + 1)
            y = -half_y
            low, high = at(0.0, y, lo), at(0.0, y, hi)
            left, right = at(-side, y, mid), at(side, y, mid)
            add([low, right, high, left], skin)
            add([at(-side, y, lo), low, left], wrap)
            add([low, at(side, y, lo), right], shade(wrap, 1.18))
            add([right, at(side, y, hi), high], wrap)
            add([high, at(-side, y, hi), left], shade(wrap, 1.18))
            for a, b, tone in ((lo, mid, 1.0), (mid, hi, 1.22)):
                add([at(side, y, a), at(half_x, 0.0, a), at(half_x, 0.0, b), at(side, y, b)],
                    shade(wrap, tone))
                add([at(half_x, 0.0, a), at(side, -y, a), at(side, -y, b), at(half_x, 0.0, b)],
                    shade(wrap, 2.22 - tone))
    return mesh


def _disc(z0, z1, rx, ry, color, rim, sides=12, power=1.0) -> Mesh:
    """Bevelled guard plate; ``power`` below 1 squares an oval off."""
    def ring(z, k):
        points = []
        for j in range(sides):
            a = math.tau * (j + 0.5) / sides
            c, s = math.cos(a), math.sin(a)
            points.append((rx * k * math.copysign(abs(c) ** power, c),
                           ry * k * math.copysign(abs(s) ** power, s), z))
        return points
    step = (z1 - z0) * 0.3
    return _loft([ring(z0, 0.90), ring(z0 + step, 1.0), ring(z1 - step, 1.0), ring(z1, 0.90)],
                 rim, caps=(color, color))


def _ribbon(path, widths, color) -> Mesh:
    """Strip of cloth along ``path`` with a notched, swallow-tailed end."""
    rings = []
    for i, ((x, y, z), half) in enumerate(zip(path, widths)):
        (ax, _ay, az), (bx, _by, bz) = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        length = math.hypot(bx - ax, bz - az)
        nx, nz = -(bz - az) / length, (bx - ax) / length
        # The middle of the last ring is drawn back, which cuts the notch.
        back = half * 0.9 if i == len(path) - 1 else 0.0
        middle = (x - nz * back, z + nx * back)
        rings.append([(x + nx * half, y - 0.0016, z + nz * half), (middle[0], y - 0.0022, middle[1]),
                      (x - nx * half, y - 0.0016, z - nz * half),
                      (x - nx * half, y + 0.0016, z - nz * half), (middle[0], y + 0.0022, middle[1]),
                      (x + nx * half, y + 0.0016, z + nz * half)])
    return _loft(rings, lambda i, _j: shade(color, 1.0 if i % 2 else 1.14))


def _whole(*parts) -> Mesh:
    mesh = Mesh()
    for part in parts:
        mesh.add(part)
    return mesh


# --- recipes ------------------------------------------------------------------

def halberd() -> Mesh:
    """Crescent axe blade, long spike and rear hook on a round ash pole."""
    n = 8
    root, waist, edge = [], [], []
    for i in range(n + 1):
        t = i / n
        u = 2 * t - 1
        root.append((-0.020, 0.730 + 0.090 * t))
        waist.append((-0.088 - 0.012 * u * u, 0.712 + 0.128 * t + 0.010 * u ** 3))
        # The edge bulges in the middle and leans forward towards the horn.
        edge.append((-0.196 + 0.040 * u * u - 0.010 * u, 0.624 + 0.290 * t))
    return _whole(
        _turned([(0.0, 0.010), (0.012, 0.021), (0.040, 0.021), (0.046, 0.017)], GOLD_DARK),
        _haft(0.040, 0.690, 0.0180, wrap=(0.300, 0.410), turns=6),
        # Steel straps, the gilded collar and the socket.
        _loft([_block(x, 0.0065, 0.060, 0.620, 0.004) for x in (-0.0215, 0.0215)], STEEL_DARK),
        _turned([(0.668, 0.019), (0.674, 0.027), (0.688, 0.027), (0.694, 0.020)], GOLD),
        _turned([(0.690, 0.021), (0.712, 0.025), (0.836, 0.024), (0.862, 0.015)], STEEL_DARK,
                caps=(STEEL_DARK, STEEL)),
        _axe(root, waist, edge, 0.030),
        _hook([(0.018, 0.782), (0.062, 0.786), (0.102, 0.772), (0.134, 0.738), (0.152, 0.684)],
              [(0.030, 0.012), (0.024, 0.011), (0.020, 0.009), (0.013, 0.006), (0.0, 0.0)]),
        _spike(0.852, 1.0, 0.0165, 0.011),
    )


def light_hammer() -> Mesh:
    """One-handed war hammer: a crowned striking face and a curved beak."""
    z = 0.455
    head = [_block(x, y, h, z, c) for x, y, h, c in (
        (0.040, 0.020, 0.030, 0.007), (0.026, 0.027, 0.038, 0.009),
        (-0.030, 0.027, 0.038, 0.009), (-0.044, 0.019, 0.027, 0.007),
        (-0.072, 0.019, 0.027, 0.007), (-0.082, 0.034, 0.045, 0.011),
        (-0.112, 0.036, 0.048, 0.012), (-0.121, 0.029, 0.040, 0.010))]
    tints = (STEEL_DARK, STEEL_DARK, STEEL_DARK, STEEL, FLAT, STEEL, EDGE)
    return _whole(
        _turned([(0.0, 0.013), (0.008, 0.025), (0.026, 0.025), (0.034, 0.020)], STEEL_DARK),
        _haft(0.028, 0.430, 0.0200, wrap=(0.050, 0.200), turns=7),
        _turned([(0.320, 0.0215), (0.330, 0.0245), (0.425, 0.0245)], STEEL_DARK),
        _loft(head, lambda i, _j: tints[i], caps=(STEEL_DARK, EDGE)),
        _hook([(0.030, z + 0.004), (0.072, z + 0.006), (0.112, z - 0.006), (0.146, z - 0.034),
               (0.166, z - 0.076)],
              [(0.026, 0.017), (0.022, 0.015), (0.017, 0.012), (0.011, 0.008), (0.0, 0.0)]),
        _turned([(0.488, 0.022), (0.500, 0.015)], STEEL_DARK),
        _spike(0.498, 0.580, 0.0135, 0.0135),
    )


def _curve(z0, z1, lean, steps, power=1.7, x=0.0):
    return [(x + lean * (i / steps) ** power, z0 + (z1 - z0) * i / steps)
            for i in range(steps + 1)]


def wakizashi() -> Mesh:
    """Short curved companion blade: straw-coloured wrap and a red tassel."""
    straw, dark, red = (176, 166, 84), (58, 54, 30), (190, 38, 34)
    spine = _curve(0.186, 0.520, -0.052, 9, x=-0.021)
    widths = [0.042, 0.0425, 0.043, 0.043, 0.043, 0.0425, 0.042, 0.041, 0.040, 0.039]
    # The point: the edge rounds up to meet the back.
    spine += [(-0.0812, 0.542), (-0.0855, 0.562), (-0.0905, 0.580)]
    widths += [0.033, 0.021, 0.0]
    return _whole(
        _turned([(0.0, 0.012), (0.005, 0.021), (0.016, 0.0225), (0.022, 0.020)], GOLD_DARK,
                flat=0.76),
        # A silk scarf tied round the neck of the pommel, two tails flying.
        _turned([(0.018, 0.0225), (0.024, 0.0275), (0.032, 0.0275), (0.038, 0.0215)], red,
                flat=0.80),
        _loft([_block(x, y, h, 0.028, c) for x, y, h, c in (
            (0.022, 0.007, 0.007, 0.002), (0.029, 0.011, 0.012, 0.004),
            (0.038, 0.009, 0.010, 0.003), (0.043, 0.004, 0.005, 0.001))], shade(red, 1.12)),
        _ribbon([(0.038, -0.004, 0.030), (0.056, -0.010, 0.038), (0.076, -0.006, 0.034),
                 (0.096, -0.012, 0.022), (0.114, -0.007, 0.020)],
                [0.005, 0.009, 0.011, 0.012, 0.013], red),
        _ribbon([(0.038, 0.004, 0.026), (0.052, 0.010, 0.022), (0.066, 0.006, 0.010),
                 (0.080, 0.011, 0.004)],
                [0.005, 0.008, 0.010, 0.011], shade(red, 0.82)),
        _wrapped_grip(0.020, 0.150, 0.0205, 0.0145, 4, dark, straw),
        _disc(0.148, 0.162, 0.056, 0.045, GOLD_DARK, GOLD),
        _turned([(0.160, 0.0245), (0.186, 0.0230)], GOLD, flat=0.52),
        _sabre(spine, widths, 0.019, (128, 136, 156), (188, 194, 208)),
    )


def ninjato() -> Mesh:
    """Straight blade cut off at a slant, square guard, night-blue hilt."""
    night, violet, iron = (40, 38, 70), (112, 104, 172), (82, 80, 100)
    spine = [(-0.024, 0.226 + 0.072 * i) for i in range(7)] + [(-0.024, 0.690), (-0.024, 0.720)]
    widths = [0.048] * 7 + [0.030, 0.0]
    return _whole(
        _turned([(0.0, 0.015), (0.005, 0.0225), (0.018, 0.0225), (0.022, 0.020)], iron,
                flat=0.78),
        _wrapped_grip(0.020, 0.192, 0.0205, 0.0145, 5, night, violet),
        _disc(0.190, 0.205, 0.054, 0.042, iron, (132, 128, 158), power=0.42),
        _turned([(0.203, 0.0265), (0.228, 0.0255)], (146, 140, 176), flat=0.50),
        _sabre(spine, widths, 0.020, (112, 114, 140), (174, 176, 198)),
    )


def venom_knife() -> Mesh:
    """Leaf-shaped throwing knife, wet with venom from the point to the waist."""
    cord, dark = (52, 88, 46), (30, 54, 30)
    venom, wet, drop = (76, 146, 60), (156, 214, 104), (194, 244, 138)
    grip = [(0.0, 0.007), (0.006, 0.014), (0.016, 0.015)]
    grip += [(0.016 + 0.012 * i, 0.0128 if i % 2 else 0.0148) for i in range(1, 7)]
    grip += [(0.100, 0.0105)]
    # A smooth leaf: narrow waist, full belly, needle point.
    rows = [(0.098, 0.0110), (0.114, 0.0175), (0.136, 0.0235), (0.162, 0.0265),
            (0.192, 0.0262), (0.224, 0.0232), (0.258, 0.0182), (0.294, 0.0118),
            (0.330, 0.0052), (0.360, 0.0)]
    rings = []
    for z, half in rows:
        thick = 0.0085 * min(1.0, half / 0.016)
        rings.append([(-half, 0.0, z), (-half * 0.42, -thick * 0.8, z), (0.0, -thick, z),
                      (half * 0.42, -thick * 0.8, z), (half, 0.0, z),
                      (half * 0.42, thick * 0.8, z), (0.0, thick, z),
                      (-half * 0.42, thick * 0.8, z)])

    def coat(i, j):
        if j in (0, 3, 4, 7):
            return drop if i > 5 else wet
        return wet if i > 5 else venom
    return _whole(
        _turned(grip, lambda i, _j: cord if i % 2 else dark, flat=0.72),
        _loft(rings, coat, glow=lambda i, _j: 0.16 if i > 5 else 0.06),
    )


RECIPES = {
    "glaive": halberd,
    "light_hammer": light_hammer,
    "wakizashi": wakizashi,
    "ninjato": ninjato,
    "poisoned_throwing_knife": venom_knife,
}
