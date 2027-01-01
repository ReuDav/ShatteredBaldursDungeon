"""One model per body armour, shared by the item and the hero wearing it.

Every suit is drawn in the hero's own space (feet at z = 0, front is -y): the
torso covers z = 0.40 .. 0.86 and the arms hang at x = +-0.235.  The worn
layer uses it as is; the item is the same mesh set down on the floor, so what
lies in the chest is what the hero puts on.

Bodies are tapered eight-sided lofts, plates are four-sided lofts.  No sphere,
no texture and no extra dependency: a suit is 60-190 flat polygons.
"""
from __future__ import annotations

import math
from functools import lru_cache

from game.render3d.geometry import Face, Mesh, shade

GOLD, GOLD_DARK = (200, 166, 60), (142, 114, 38)
INSIDE = (30, 26, 26)
FLOOR = 0.06


# --- primitives --------------------------------------------------------------

def _tone(a, b, c) -> float:
    """Flat brightness of a face from its normal: lit from the top front."""
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2],
         u[0] * v[1] - u[1] * v[0])
    size = math.sqrt(sum(x * x for x in n)) or 1.0
    nx, ny, nz = (x / size for x in n)
    return 0.88 + 0.11 * nx - 0.07 * ny + 0.24 * nz


def _loft(levels, colors, cut: float = 0.0, top=None, bottom=True,
          glow=None, skip=()) -> Mesh:
    """Stack of sections (z, half_x, half_y[, cx, cy]).

    ``colors`` holds one colour per band; ``cut`` clips the corners into an
    octagon.  ``top`` recolours the lid (``False`` leaves it out) and ``skip``
    lists sides to leave open (0 is the front, 4 the back of an octagon).
    """
    verts, n = [], 8 if cut else 4
    for level in levels:
        z, x, y, cx, cy = (*level, 0.0, 0.0)[:5]
        c = min(cut, x * 0.6, y * 0.6)
        ring = ([(-x + c, -y), (x - c, -y), (x, -y + c), (x, y - c),
                 (x - c, y), (-x + c, y), (-x, y - c), (-x, -y + c)] if cut
                else [(-x, -y), (x, -y), (x, y), (-x, y)])
        verts += [(round(px + cx, 5), round(py + cy, 5), round(z, 5))
                  for px, py in ring]
    faces = []

    def face(ids, color, light=0.0):
        a, b, c = (verts[ids[i]] for i in (0, 1, 2))
        faces.append(Face(tuple(ids), shade(color, _tone(a, b, c)), light))

    if bottom:
        face(range(n - 1, -1, -1), colors[0])
    for i, color in enumerate(colors):
        light = glow[i] if glow else 0.0
        for j in range(n):
            if j in skip:
                continue
            k = (j + 1) % n
            face((i * n + j, i * n + k, i * n + n + k, i * n + n + j),
                 color, light)
    if top is not False:
        base = len(colors) * n
        face(range(base, base + n), top or colors[-1], glow[-1] if glow else 0)
    return Mesh(verts, faces)


def _slab(x0, x1, y0, y1, z0, z1, color, glow=0.0) -> Mesh:
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    return _loft([(z0, hx, hy, cx, cy), (z1, hx, hy, cx, cy)], [color],
                 glow=[glow])


def _columns(rows, colors, side=-1, glow=()) -> Mesh:
    """Tile a front (side -1) or back panel in upright columns.

    ``rows`` holds (z, y, seams) per level.  Inlays made this way are part of
    the surface, so the painter's sort cannot lose them behind it.
    """
    mesh = Mesh()
    for (z0, y0, low), (z1, y1, high) in zip(rows, rows[1:]):
        for j, color in enumerate(colors):
            ring = [(low[j], side * y0, z0), (low[j + 1], side * y0, z0),
                    (high[j + 1], side * y1, z1), (high[j], side * y1, z1)]
            if side > 0:
                ring.reverse()
            light = glow[j] if glow else 0.0
            mesh.add(Mesh(ring, [Face((0, 1, 2, 3), shade(
                color, _tone(*ring[:3])), light)]))
    return mesh


def _stud(x, y, z, size, color, side=-1, glow=0.0) -> Mesh:
    """Four-sided rivet on the front (side -1) or the back (+1)."""
    s, tip = size / 2, (x, y + side * size * 0.6, z)
    ring = [(x - s, y, z), (x, y, z - s), (x + s, y, z), (x, y, z + s)]
    if side > 0:
        ring.reverse()
    verts = ring + [tip]
    return Mesh(verts, [Face((i, (i + 1) % 4, 4),
                             shade(color, (0.86, 0.96, 1.12, 1.2)[i]), glow)
                        for i in range(4)])


def _grouped(mesh: Mesh, groups) -> Mesh:
    """Merge pieces into fewer editor parts.

    The model editor addresses parts by number, so suits that could already be
    edited keep the part count they always had.
    """
    pieces = [part.mesh for part in mesh.parts]
    assert sorted(i for g in groups for i in g) == list(range(len(pieces)))
    whole = Mesh()
    for group in groups:
        merged = Mesh()
        for index in group:
            merged.add(pieces[index])
        whole.add(merged)
    return whole


# --- shared pieces -----------------------------------------------------------

def _torso(mesh: Mesh, hem, waist, chest, wide: float = 1.0) -> None:
    """Hips, narrow waist, broad chest and sloping shoulders."""
    mesh.add(_loft([(0.40, 0.235 * wide, 0.152), (0.52, 0.212 * wide, 0.144),
                    (0.70, 0.246 * wide, 0.170), (0.85, 0.215 * wide, 0.140)],
                   [hem, waist, chest], cut=0.055))


def _collar(mesh: Mesh, color, height=0.05, size=0.135) -> None:
    mesh.add(_loft([(0.845, size, size * 0.82), (0.845 + height, size * 0.90,
                                                size * 0.74)],
                   [color], cut=0.04, top=INSIDE, bottom=False))


def _belt(mesh: Mesh, color, buckle=None, z=0.50, wide=1.0) -> None:
    mesh.add(_loft([(z, 0.226 * wide, 0.156), (z + 0.045, 0.226 * wide, 0.156)],
                   [color], cut=0.055))
    if buckle is not None:
        mesh.add(_slab(-0.032, 0.032, -0.172, -0.150, z - 0.006, z + 0.051,
                       buckle))


def _shoulders(mesh: Mesh, color, trim=None, low=0.806, size=1.0,
               layers=1) -> None:
    """Sloping plates over both arms; each layer sits higher and closer in."""
    for sign in (-1, 1):
        for i in range(layers):
            z = low + 0.040 * i
            x = sign * (0.292 - 0.026 * i) * (0.5 + size / 2)
            w, d = (0.088 - 0.010 * i) * size, (0.118 - 0.012 * i) * size
            tint = shade(color, 1.0 + 0.07 * i)
            levels = [(z, w, d, x, 0.0), (z + 0.022, w, d, x, 0.0),
                      (z + 0.080, w * 0.80, d * 0.80, x - sign * 0.020, 0.0),
                      (z + 0.112, w * 0.52, d * 0.55, x - sign * 0.032, 0.0)]
            mesh.add(_loft(levels, [trim or shade(color, 0.8), tint, tint]))


# --- suits -------------------------------------------------------------------

def _robes(cloth=(104, 90, 76), dark=(74, 63, 54), lining=(140, 58, 48),
           hood=True) -> Mesh:
    mesh = Mesh()
    # One long flaring coat with a red-lined opening and a shoulder cape.
    mesh.add(_loft([(0.10, 0.372, 0.352), (0.17, 0.360, 0.340),
                    (0.50, 0.232, 0.176), (0.84, 0.215, 0.140)],
                   [dark, cloth, cloth], cut=0.075))
    mesh.add(_loft([(0.66, 0.338, 0.200), (0.70, 0.342, 0.202),
                    (0.81, 0.336, 0.188),
                    (0.890, 0.304, 0.156),
                    (0.935, 0.150, 0.112)],
                   [GOLD_DARK] + [shade(cloth, 1.12)] * 3, cut=0.06, top=INSIDE))
    mesh.add(_loft([(0.12, 0.045, 0.012, 0.0, -0.350),
                    (0.17, 0.045, 0.012, 0.0, -0.342),
                    (0.50, 0.030, 0.012, 0.0, -0.178)], [lining, lining]))
    mesh.add(_loft([(0.49, 0.240, 0.184), (0.535, 0.236, 0.176)],
                   [(70, 48, 34)], cut=0.055))
    if not hood:
        # Worn by someone whose own hood is up.
        return mesh
    # Hood thrown back between the shoulders.
    mesh.add(_loft([(0.74, 0.075, 0.030, 0.0, 0.190),
                    (0.88, 0.120, 0.050, 0.0, 0.150),
                    (0.945, 0.115, 0.036, 0.0, 0.118)],
                   [dark, cloth], top=INSIDE))
    mesh.add(_stud(0.0, -0.194, 0.770, 0.050, GOLD))
    return _grouped(mesh, ((0,), (1, 5), (2,), (3,), (4,)))


def _cloth() -> Mesh:
    linen, dark, rope = (150, 134, 106), (114, 99, 76), (196, 172, 120)
    mesh = Mesh()
    _torso(mesh, dark, linen, linen, 0.96)
    _belt(mesh, rope, z=0.505, wide=0.96)
    # Loose rope end, one honest patch and a dark open neck.
    mesh.add(_slab(0.050, 0.072, -0.168, -0.152, 0.40, 0.52, rope))
    mesh.add(_slab(-0.150, -0.070, -0.176, -0.160, 0.61, 0.69, (128, 88, 66)))
    for sign in (-1, 1):
        mesh.add(_loft([(0.690, 0.076, 0.098, sign * 0.278, 0.0),
                        (0.850, 0.066, 0.092, sign * 0.250, 0.0),
                        (0.922, 0.048, 0.064, sign * 0.238, 0.0)],
                       [linen, linen]))
    _collar(mesh, dark, 0.03)
    return mesh


def _leather() -> Mesh:
    hide, dark, light = (138, 94, 54), (92, 60, 36), (170, 122, 74)
    mesh = Mesh()
    _torso(mesh, dark, hide, hide)
    _belt(mesh, (66, 44, 30), GOLD_DARK)
    # Front flap laced shut with three pale thongs.
    mesh.add(_loft([(0.56, 0.044, 0.010, 0.0, -0.160),
                    (0.70, 0.050, 0.010, 0.0, -0.178),
                    (0.84, 0.044, 0.010, 0.0, -0.150)], [dark, dark]))
    for z, y in ((0.605, -0.180), (0.675, -0.189), (0.745, -0.184)):
        mesh.add(_slab(-0.040, 0.040, y, y + 0.012, z, z + 0.018, light))
    _shoulders(mesh, hide, dark)
    _collar(mesh, light, 0.04)
    return _grouped(mesh, ((0,), (1, 2), (3, 4, 5, 6), (7, 8), (9,)))


def _studded() -> Mesh:
    hide, dark, iron = (104, 74, 50), (68, 47, 34), (196, 198, 206)
    mesh = Mesh()
    _torso(mesh, dark, hide, hide)
    _belt(mesh, (50, 36, 28), iron)
    for side in (-1, 1):
        # Rivets follow the taper of the chest, front and back.
        for z, y in ((0.600, 0.156), (0.690, 0.169), (0.780, 0.154)):
            for x in (-0.125, 0.0, 0.125):
                mesh.add(_stud(x, side * y, z, 0.038, iron, side))
    _shoulders(mesh, hide, iron)
    _collar(mesh, dark, 0.04)
    return _grouped(mesh, ((0,), (1,), (2,), *((i, i + 1, i + 2) for i in range(3, 21, 3)),
                           (21, 22), (23,)))


def _hide() -> Mesh:
    hide, dark = (126, 90, 56), (84, 58, 38)
    fur, pale, bone = (164, 128, 86), (194, 160, 114), (228, 218, 190)
    mesh = Mesh()
    _torso(mesh, dark, hide, hide)
    # Uneven pelts hang below the belt.
    for x, low, tint in ((-0.150, 0.31, dark), (-0.050, 0.27, hide),
                         (0.055, 0.33, dark), (0.150, 0.29, hide)):
        for side in (-1, 1):
            mesh.add(_loft([(low, 0.026, 0.012, x, side * 0.166),
                            (0.50, 0.050, 0.012, x, side * 0.150)], [tint]))
    _belt(mesh, (62, 42, 30), bone)
    # Heavy fur mantle in two shaggy tiers.
    mesh.add(_loft([(0.690, 0.350, 0.205), (0.750, 0.366, 0.214),
                    (0.880, 0.300, 0.176)], [shade(fur, 0.82), fur], cut=0.08))
    mesh.add(_loft([(0.850, 0.280, 0.180), (0.885, 0.285, 0.184),
                    (0.945, 0.135, 0.112)], [fur, pale], cut=0.07, top=INSIDE))
    for x in (-0.040, 0.040):
        mesh.add(_loft([(0.700, 0.010, 0.010, x, -0.222),
                        (0.765, 0.020, 0.012, x, -0.212)], [bone]))
    return mesh


def _chain() -> Mesh:
    steel, dark, light = (152, 157, 168), (108, 113, 125), (186, 191, 201)
    mesh = Mesh()
    # Rows of mail in alternating light, all the way round.
    zs = (0.40, 0.475, 0.55, 0.625, 0.70, 0.775, 0.85)
    size = ((0.242, 0.158), (0.226, 0.150), (0.222, 0.150), (0.236, 0.162),
            (0.248, 0.172), (0.238, 0.160), (0.212, 0.138))
    mesh.add(_loft([(z, *wd) for z, wd in zip(zs, size)],
                   [steel, dark] * 3, cut=0.055))
    # Dagged hem.
    for side in (-1, 1):
        for x in (-0.150, -0.050, 0.050, 0.150):
            mesh.add(_loft([(0.330, 0.012, 0.010, x, side * 0.144),
                            (0.405, 0.046, 0.012, x, side * 0.146)], [dark]))
    for sign in (-1, 1):
        mesh.add(_loft([(0.665, 0.076, 0.100, sign * 0.290, 0.0),
                        (0.740, 0.074, 0.098, sign * 0.278, 0.0),
                        (0.840, 0.076, 0.096, sign * 0.262, 0.0),
                        (0.922, 0.048, 0.064, sign * 0.238, 0.0)],
                       [dark, steel, light]))
    _belt(mesh, (84, 58, 38), GOLD, z=0.495)
    _collar(mesh, light, 0.06, 0.145)
    return _grouped(mesh, ((0,), (1, 2), (3, 4), (5, 6), (7, 8), (9,), (10,),
                           (11,), (12,), (13,)))


def _scale() -> Mesh:
    bronze, pale, dark = (176, 146, 88), (206, 178, 116), (124, 98, 56)
    leather = (88, 62, 42)
    mesh = Mesh()
    mesh.add(_loft([(0.40, 0.205, 0.136), (0.60, 0.186, 0.118),
                    (0.72, 0.218, 0.160), (0.85, 0.202, 0.136)],
                   [leather] * 3, cut=0.055))
    courses, front, back = [], [], []
    # Four overlapping courses; each one flares over the course below it.
    for i, z in enumerate((0.385, 0.485, 0.585, 0.685)):
        low = (0.246, 0.242, 0.248, 0.256)[i]
        high = low - 0.030
        base = (dark, bronze, dark, bronze)[i]
        cut = 0.055
        courses.append(_loft([(z, low, low * 0.70),
                              (z + 0.120, high, high * 0.70)], [base],
                             cut=cut, skip=(0, 4)))
        # Front and back are tiled with pointed scales and the shadow between
        # the points.  They are cut from the surface instead of lying on it,
        # so the painter's sort can never lose one behind the body.
        count = 4 if i % 2 else 3
        for side in (-1, 1):
            def at(u, t):
                x = (low + (high - low) * t - cut) * (2.0 * u / count - 1.0)
                y = side * (low + (high - low) * t) * 0.70
                return (round(x, 5), round(y, 5), round(z + 0.120 * t, 5))

            for n in range(count):
                verts = [at(n, 1.0), at(n, 0.42), at(n + 0.5, 0.0),
                         at(n + 1, 0.42), at(n + 1, 1.0), at(n, 0.0),
                         at(n + 1, 0.0)]
                lit = ((1.04 if (n + i) % 2 else 0.90)
                       * (1.0 if side < 0 else 0.86))
                faces = [((0, 1, 2, 3, 4), shade(pale, lit)),
                         ((1, 5, 2), shade(base, 0.62)),
                         ((2, 6, 3), shade(base, 0.62))]
                (front if side < 0 else back).append(Mesh(verts, [
                    Face(ids if side < 0 else tuple(reversed(ids)), tint)
                    for ids, tint in faces]))
    for piece in courses + back:
        mesh.add(piece)
    _shoulders(mesh, bronze, dark)
    _collar(mesh, leather, 0.05)
    for piece in front:
        mesh.add(piece)
    # 0 backing, 1-4 courses, 5-18 back scales, 19-21 trim, 22-35 front scales.
    return _grouped(mesh, ((0,), (1,), (2,), (3,), (4,), tuple(range(5, 12)),
                           tuple(range(12, 19)), (19,), (20,), (21,),
                           (22, 23, 24), *((i,) for i in range(25, 36))))


def _splint() -> Mesh:
    hide, steel, light = (102, 72, 48), (170, 174, 184), (206, 210, 218)
    brass = (190, 158, 84)
    mesh = Mesh()
    levels = [(0.40, 0.235, 0.158), (0.52, 0.212, 0.150),
              (0.70, 0.246, 0.178), (0.85, 0.215, 0.146)]
    mesh.add(_loft(levels, [hide] * 3, cut=0.055, skip=(0, 4)))
    # Four long steel strips let into the leather, front and back.
    parts = (-1.0, -0.94, -0.54, -0.46, -0.04, 0.04, 0.46, 0.54, 0.94, 1.0)
    rows = [(z, y, [u * (x - 0.055) for u in parts]) for z, x, y in levels]
    for side in (-1, 1):
        mesh.add(_columns(rows, (hide, light, hide, steel, hide, light, hide,
                                 steel, hide), side))
    # Two riveted brass-edged bands hold the strips.
    for z, x, y in ((0.505, 0.224, 0.168), (0.735, 0.250, 0.186)):
        mesh.add(_loft([(z, x, y), (z + 0.034, x, y)], [brass], cut=0.055))
    _shoulders(mesh, steel, brass, layers=2)
    _collar(mesh, hide, 0.05)
    return mesh


def _plate() -> Mesh:
    steel, light, dark = (186, 188, 194), (222, 224, 228), (118, 121, 130)
    mesh = Mesh()
    _torso(mesh, dark, dark, steel)
    # Breastplate: two bevelled halves meeting in a raised keel.
    for side in (-1, 1):
        mesh.add(_loft([(0.545, 0.150, 0.014, 0.0, side * 0.150),
                        (0.705, 0.196, 0.020, 0.0, side * 0.178),
                        (0.835, 0.150, 0.014, 0.0, side * 0.142)],
                       [steel, light]))
    mesh.add(_loft([(0.560, 0.010, 0.010, 0.0, -0.170),
                    (0.705, 0.018, 0.014, 0.0, -0.204),
                    (0.820, 0.010, 0.010, 0.0, -0.164)], [light, light]))
    _belt(mesh, GOLD_DARK, GOLD, z=0.495)
    # Two hip plates.
    for sign in (-1, 1):
        mesh.add(_loft([(0.330, 0.066, 0.014, sign * 0.115, -0.176),
                        (0.480, 0.086, 0.014, sign * 0.115, -0.160)], [steel]))
    _shoulders(mesh, steel, GOLD, layers=2, size=1.08)
    _collar(mesh, light, 0.06, 0.145)
    return mesh


def _full_plate() -> Mesh:
    steel, light, dark = (194, 192, 186), (232, 230, 224), (126, 124, 124)
    mesh = Mesh()
    _torso(mesh, dark, steel, steel)
    for side in (-1, 1):
        mesh.add(_loft([(0.550, 0.156, 0.016, 0.0, side * 0.152),
                        (0.715, 0.204, 0.024, 0.0, side * 0.182),
                        (0.840, 0.150, 0.014, 0.0, side * 0.142)],
                       [steel, light]))
    # Gold keel with a ruby at its heart.
    mesh.add(_loft([(0.565, 0.010, 0.010, 0.0, -0.176),
                    (0.715, 0.020, 0.014, 0.0, -0.212),
                    (0.825, 0.010, 0.010, 0.0, -0.166)], [GOLD, GOLD]))
    mesh.add(_stud(0.0, -0.226, 0.715, 0.062, (206, 44, 52), glow=0.2))
    # Three flaring skirt lames, each edged in gold.
    for i, z in enumerate((0.465, 0.400, 0.335)):
        x, y = 0.232 + 0.014 * i, 0.160 + 0.010 * i
        mesh.add(_loft([(z, x + 0.012, y + 0.010), (z + 0.014, x + 0.010, y + 0.008),
                        (z + 0.075, x - 0.006, y - 0.006)],
                       [GOLD, shade(steel, 1.06 - 0.10 * i)], cut=0.055))
    _shoulders(mesh, steel, GOLD, layers=3, size=1.12, low=0.765)
    _collar(mesh, light, 0.075, 0.150)
    return mesh


def _epic() -> Mesh:
    metal, light, dark = (112, 96, 160), (164, 146, 214), (62, 52, 98)
    rune = (120, 232, 255)
    mesh = Mesh()
    # The chest is left open where the breastplate covers it, so nothing can
    # be painted over the runes.
    mesh.add(_loft([(0.40, 0.235, 0.152), (0.52, 0.212, 0.144),
                    (0.60, 0.227, 0.156)], [dark, dark], cut=0.055))
    mesh.add(_loft([(0.60, 0.227, 0.156), (0.70, 0.246, 0.170),
                    (0.85, 0.215, 0.140)], [dark, metal], cut=0.055,
                   skip=(0, 4), bottom=False))
    plate = [(0.540, 0.120, 0.016), (0.715, 0.206, 0.024), (0.840, 0.150, 0.014)]
    for side in (-1, 1):
        mesh.add(_loft([(z, x, y, 0.0, side * (0.182 if y > 0.02 else 0.152 if
                                               z < 0.6 else 0.142))
                        for z, x, y in plate], [metal, light],
                       skip=(0,) if side < 0 else ()))
    # Glowing seams run from the heart stone to the shoulders.
    mesh.add(_columns([(0.540, 0.168, (-0.120, 0.120)),
                       (0.715, 0.206, (-0.206, 0.206))], (metal,)))
    mesh.add(_columns(
        [(0.715, 0.206, (-0.206, -0.052, -0.026, 0.026, 0.052, 0.206)),
         (0.840, 0.156, (-0.150, -0.124, -0.098, 0.098, 0.124, 0.150))],
        (light, rune, light, rune, light), glow=(0, 0.6, 0, 0.6, 0)))
    mesh.add(_stud(0.0, -0.206, 0.690, 0.090, rune, glow=0.7))
    _belt(mesh, GOLD, z=0.495)
    # Pointed skirt plates with a rune edge.
    for sign in (-1, 1):
        for side in (-1, 1):
            mesh.add(_loft([(0.290, 0.020, 0.012, sign * 0.120, side * 0.182),
                            (0.380, 0.080, 0.014, sign * 0.115, side * 0.174),
                            (0.485, 0.090, 0.014, sign * 0.115, side * 0.160)],
                           [GOLD, metal]))
    _shoulders(mesh, metal, GOLD, layers=2, size=1.12)
    # Swept crystal fins on the shoulders.
    for sign in (-1, 1):
        mesh.add(_loft([(0.865, 0.022, 0.060, sign * 0.268, 0.0),
                        (0.985, 0.006, 0.014, sign * 0.372, 0.030)],
                       [rune], glow=[0.45]))
    _collar(mesh, light, 0.075, 0.150)
    return mesh


_SUITS = {
    "robes": _robes,
    "cloth": _cloth,
    "leather": _leather,
    "studded": _studded,
    "hide": _hide,
    "chain": _chain,
    "scale": _scale,
    "splint": _splint,
    "plate": _plate,
    "full_plate": _full_plate,
    "epic_armor": _epic,
}
STEMS = tuple(_SUITS)


@lru_cache(maxsize=None)
def template(stem: str) -> Mesh:
    """The finished suit, built once per process."""
    if stem not in _SUITS:                      # heroic armour, touched by the crown
        from game.render3d.hero_suits import suit
        return suit(stem)
    return _SUITS[stem]()


def _worn(stem: str):
    def build() -> Mesh:
        mesh = Mesh()
        for part in template(stem).parts:
            mesh.add(part.mesh)
        return mesh
    return build


def _item(stem: str):
    def build(color, accent=None) -> Mesh:
        source = template(stem)
        drop = FLOOR - min(v[2] for v in source.vertices)
        mesh = Mesh()
        for part in source.parts:
            mesh.add(part.mesh, offset=(0.0, 0.0, drop))
        return mesh
    return build


def install(models) -> None:
    """Swap in the item and the worn layer of every suit; call once, last."""
    from game.data.crown import ARMOR_NAMES
    for stem in (*STEMS, *(f"hero_{kind}" for kind in ARMOR_NAMES)):
        models._BUILDERS[f"item_{stem}"] = _item(stem)
        models._ARMOR_BUILDERS[stem] = _worn(stem)
