"""Eleven helmets cut from one kit of steel shells, wings, horns and plumes.

The local origin sits at hero z = 0.90, so a helmet placed at offset
``(0, 0, 0.90)`` wraps the head; the face looks towards -y.  The model on the
floor and in the backpack is the same mesh, lifted a little.  Every piece is a
named part for the model editor, and left and right pieces mirror each other.

Open helmets really are open: the shell stops at the brow and the cheeks, and a
dark lining closes the back, so an empty helmet on the floor is not see-through.
"""

from __future__ import annotations

import math

from game.render3d.geometry import Color, Face, Mesh, Vec3, box, octahedron, shade

STEEL: Color = (172, 178, 190)
LIGHT: Color = (218, 224, 234)
DARK: Color = (100, 106, 120)
LINING: Color = (30, 27, 30)
SLIT: Color = (14, 12, 15)
GOLD: Color = (214, 168, 66)
BONE: Color = (226, 208, 164)
RED: Color = (184, 34, 30)
RUST: Color = (146, 54, 34)

_GROUND_LIFT = 0.08
# Corners of the shell seen from above, 0 = the face.  The first two gaps are
# the mouth slot and the eye opening.
_ANGLES = (-180, -140, -100, -72, -46, -13, 13, 46, 72, 100, 140)
_CLOSED, _MOUTH, _EYES = 0, 1, 3         # front facets a row leaves out


def _add(mesh: Mesh, part_id: str, part: Mesh, offset: Vec3 = (0.0, 0.0, 0.0)) -> None:
    mesh.add(part, offset=offset)
    old, mesh.parts[-1].id = mesh.parts[-1].id, part_id
    mesh.face_parts = [part_id if pid == old else pid for pid in mesh.face_parts]


def _pair(mesh: Mesh, part_id: str, part: Mesh, offset: Vec3 = (0.0, 0.0, 0.0)) -> None:
    """Add a right-hand piece (+x) and its mirror image."""
    other = Mesh([(-x, y, z) for x, y, z in part.vertices],
                 [Face(tuple(reversed(f.indices)), f.color, f.glow) for f in part.faces])
    _add(mesh, f"{part_id}_r", part, offset)
    _add(mesh, f"{part_id}_l", other, (-offset[0], offset[1], offset[2]))


def _shell(rows, color: Color, cap: bool = True) -> Mesh:
    """Steel shell from ``(z, rx, ry, dy, open)`` rows, listed from the top.

    ``open`` belongs to the band below its row.
    """
    n = len(_ANGLES)
    turn = [math.radians(a) for a in _ANGLES]
    verts = [(rx * math.sin(a), dy - ry * math.cos(a), z)
             for z, rx, ry, dy, _open in rows for a in turn]
    faces = []
    for i in range(len(rows) - 1):
        slope = rows[i][1] < rows[i + 1][1] * 0.9
        for j in range(n):
            k = (j + 1) % n
            front = {5: 1, 4: 2, 6: 2}.get(j, 9)     # 1 mouth, 2 eyes, 9 never
            if front <= (rows[i][4] + 1) // 2:
                continue
            middle = math.radians((_ANGLES[j] + (_ANGLES[k] if k else 180)) / 2)
            tone = 0.90 + 0.10 * math.cos(middle) - 0.05 * abs(math.sin(middle)) + 0.10 * slope
            faces.append(Face((i * n + j, (i + 1) * n + j, (i + 1) * n + k, i * n + k),
                              shade(color, tone)))
    if cap:
        faces.append(Face(tuple(range(n)), shade(color, 1.10)))
    return Mesh(verts, faces)


def _lining(low: float, closed: bool = False, wide: float = 1.0) -> Mesh:
    """Dark inside of a helmet, seen through the face opening and from below."""
    turn = [math.radians(a) for a in ((0, 60, 120, 180, 240, 300) if closed
                                      else (60, 110, 180, 250, 300))]
    n = len(turn)
    rows = ((0.222, 0.092), (0.140, 0.138 * wide), (low + 0.006, 0.136 * wide))
    verts = [(r * math.sin(a), 0.006 - r * 1.03 * math.cos(a), z) for z, r in rows for a in turn]
    faces = []
    for i in range(len(rows) - 1):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            faces.append(Face((i * n + k, (i + 1) * n + k, (i + 1) * n + j, i * n + j),
                              shade(LINING, 0.9 + 0.2 * (j % 2))))
    faces.append(Face(tuple(range(n - 1, -1, -1)), shade(LINING, 0.7)))
    return Mesh(verts, faces)


def _dome(color: Color, opening=_EYES, low=0.0, jaw=_MOUTH, wide: float = 1.0,
          tall: float = 1.0) -> Mesh:
    """Rounded skull, open at the eyes and narrower towards the mouth."""
    top = lambda z: 0.125 + (z - 0.125) * tall
    return _shell([(top(0.284), 0.050, 0.052, 0.006, 0), (top(0.262), 0.104, 0.108, 0.006, 0),
                   (top(0.212), 0.148 * wide, 0.152 * wide, 0.005, 0),
                   (0.140, 0.166 * wide, 0.172 * wide, 0.004, opening),
                   (0.064, 0.168 * wide, 0.174 * wide, 0.004, jaw),
                   (low, 0.154 * wide, 0.166 * wide, 0.008, jaw)], color)


def _band(z0: float, z1: float, rx: float, ry: float, color: Color, dy: float = 0.004) -> Mesh:
    """A raised hoop round the shell."""
    return _shell([(z1, rx * 0.985, ry * 0.985, dy, 0), (z1, rx, ry, dy, 0), (z0, rx, ry, dy, 0),
                   (z0, rx * 0.985, ry * 0.985, dy, 0)], color, cap=False)


def _tube(path, radii, colors, sides: int = 6) -> Mesh:
    """Round, tapering horn along a curve in the x-z plane."""
    verts, faces = [], []
    for i, ((x, y, z), r) in enumerate(zip(path, radii)):
        ax, _ay, az = path[max(0, i - 1)]
        bx, _by, bz = path[min(len(path) - 1, i + 1)]
        length = math.hypot(bx - ax, bz - az) or 1.0
        ux, uz = (bz - az) / length, -(bx - ax) / length
        for k in range(sides):
            a = math.tau * k / sides
            verts.append((x + ux * r * math.cos(a), y + r * math.sin(a), z + uz * r * math.cos(a)))
    for i in range(len(path) - 1):
        for k in range(sides):
            m = (k + 1) % sides
            tone = 0.96 - 0.16 * math.sin(math.tau * (k + 0.5) / sides)
            faces.append(Face((i * sides + k, i * sides + m, (i + 1) * sides + m,
                               (i + 1) * sides + k), shade(colors[i], tone)))
    last = (len(path) - 1) * sides
    faces.append(Face(tuple(last + k for k in range(sides)), shade(colors[-1], 1.1)))
    return Mesh(verts, faces)


def _plate(points, thick: float, color: Color, rim: Color | None = None) -> Mesh:
    """Flat piece standing in the x-z plane; every point is ``(x, y, z)``."""
    n = len(points)
    area = sum(points[i][0] * points[(i + 1) % n][2] - points[(i + 1) % n][0] * points[i][2]
               for i in range(n))
    if area < 0:                        # counter-clockwise as seen from the face
        points = list(reversed(points))
    verts = [(x, y - thick / 2, z) for x, y, z in points] + \
            [(x, y + thick / 2, z) for x, y, z in points]
    faces = [Face(tuple(range(n)), color), Face(tuple(range(2 * n - 1, n - 1, -1)),
                                                shade(color, 0.80))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(Face((i, n + i, n + j, j), shade(rim or color, 0.92)))
    return Mesh(verts, faces)


def _brush(a0: float, a1: float, steps: int, inner, outer, half: float, colors,
           ry: float = 0.170, rz: float = 0.150, z: float = 0.132) -> Mesh:
    """Hair standing along the crown; degrees run from the brow (-90) back."""
    mesh = Mesh()
    ring = []
    for i in range(steps + 1):
        t = i / steps
        a = math.radians(a0 + (a1 - a0) * t)
        low, high = inner(t), outer(t)
        ring.append([(math.sin(a) * (ry + d), z + math.cos(a) * (rz + d)) for d in (low, high)])
    for i in range(steps):
        (l0, h0), (l1, h1) = ring[i], ring[i + 1]
        color = colors[i % len(colors)]
        base = len(mesh.vertices)
        mesh.vertices += [(s * half, y, zz) for s in (-1, 1) for y, zz in (l0, h0, h1, l1)]
        quads = [((0, 1, 2, 3), 0.86), ((7, 6, 5, 4), 0.94), ((1, 5, 6, 2), 1.12)]
        if i == 0:
            quads.append(((0, 4, 5, 1), 1.0))
        if i == steps - 1:
            quads.append(((3, 2, 6, 7), 0.8))
        mesh.faces += [Face(tuple(base + q for q in ids), shade(color, tone))
                       for ids, tone in quads]
    return mesh


def _puff(x: float, y: float, z: float, r: float, height: float, colors) -> Mesh:
    """Round plume of upright feathers."""
    rows = ((0.0, 0.55), (0.30, 1.0), (0.68, 0.92), (0.92, 0.55))
    n = 8
    verts = [(x + r * k * math.sin(math.tau * (j + 0.5) / n), y - r * k * math.cos(
        math.tau * (j + 0.5) / n), z + height * t) for t, k in rows for j in range(n)]
    verts.append((x, y, z + height))
    faces = []
    for i in range(len(rows) - 1):
        faces += [Face((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n,
                        (i + 1) * n + j), shade(colors[j % len(colors)], 0.88 + 0.08 * i))
                  for j in range(n)]
    top = (len(rows) - 1) * n
    faces += [Face((top + j, top + (j + 1) % n, len(verts) - 1),
                   shade(colors[j % len(colors)], 1.16)) for j in range(n)]
    return Mesh(verts, faces)


# --- shared fittings --------------------------------------------------------

def _brow(mesh: Mesh, color: Color, wide: float = 1.0, z: float = 0.138) -> None:
    _add(mesh, "brow_band", _band(z, z + 0.026, 0.172 * wide, 0.178 * wide, color))


def _nasal(mesh: Mesh, color: Color, low: float = 0.050, width: float = 0.026,
           y: float = -0.176) -> None:
    _add(mesh, "nasal", box(width, 0.020, 0.150 - low, color), (0.0, y, low))


def _horns(mesh: Mesh, size: float = 1.0, base: Vec3 = (0.150, 0.0, 0.170),
           bone: Color = BONE) -> None:
    x, y, z = base
    path = [(x, y, z), (x + 0.040 * size, y, z + 0.012 * size),
            (x + 0.078 * size, y, z + 0.052 * size), (x + 0.100 * size, y, z + 0.112 * size),
            (x + 0.102 * size, y, z + 0.180 * size)]
    _pair(mesh, "horn", _tube(path, [0.034 * size, 0.032 * size, 0.025 * size, 0.016 * size,
                                     0.004], [shade(bone, 0.78), shade(bone, 0.88), bone,
                                              shade(bone, 1.06)]))
    _pair(mesh, "socket", _tube([(x - 0.022, y, z - 0.006), (x + 0.012, y, z + 0.004)],
                                [0.044 * size, 0.040 * size], [DARK]))


def _membrane_wings(mesh: Mesh, y: float = 0.030) -> None:
    """Bat wings: three pale spines with dark red skin between them."""
    root, elbow = (0.146, y, 0.170), (0.142, y, 0.232)
    tips = [(0.232, y + 0.020, 0.420), (0.306, y + 0.030, 0.298), (0.290, y + 0.030, 0.186)]
    dips = [(0.232, y + 0.022, 0.300), (0.246, y + 0.024, 0.214)]
    _pair(mesh, "wing_skin_0", _plate([elbow, tips[0], dips[0], tips[1], root], 0.010, RED,
                                      shade(RED, 0.7)))
    _pair(mesh, "wing_skin_1", _plate([root, tips[1], dips[1], tips[2]], 0.010,
                                      shade(RED, 0.80), shade(RED, 0.6)))
    for i, tip in enumerate(tips):
        start = elbow if i == 0 else root
        _pair(mesh, f"wing_spine_{i}", _tube([start, tip], [0.013, 0.004], [LIGHT], 4))


def _closed_face(mesh: Mesh, color: Color, trim: Color | None) -> None:
    """A pointed visor over the whole face, with one dark slit for the eyes."""
    front = _shell([(0.284, 0.050, 0.052, 0.006, 0), (0.262, 0.104, 0.108, 0.006, 0),
                    (0.212, 0.148, 0.152, 0.005, 0), (0.140, 0.166, 0.174, 0.004, 0),
                    (0.112, 0.168, 0.177, 0.004, 0), (0.086, 0.168, 0.178, 0.004, 0),
                    (0.010, 0.160, 0.176, 0.004, 0), (-0.044, 0.118, 0.158, 0.004, 0)],
                   color)
    n = len(_ANGLES)
    slit = [i for i, f in enumerate(front.faces) if min(f.indices) // n == 4
            and all(-0.13 < front.vertices[v][0] < 0.13 and front.vertices[v][1] < -0.10
                    for v in f.indices)]
    front.faces = [Face(f.indices, SLIT) if i in slit else f for i, f in enumerate(front.faces)]
    _add(mesh, "visor", front)
    # The keel splits the slit in two and runs down to the chin.
    _add(mesh, "keel", _plate_yz([(-0.176, 0.150), (-0.192, 0.112), (-0.196, 0.030),
                                  (-0.172, -0.044), (-0.150, -0.044), (-0.160, 0.150)], 0.020,
                                 trim or shade(color, 1.12)))


def _plate_yz(points, thick: float, color: Color) -> Mesh:
    """Flat piece on the middle line; ``points`` are ``(y, z)``."""
    n = len(points)
    area = sum(points[i][0] * points[(i + 1) % n][1] - points[(i + 1) % n][0] * points[i][1]
               for i in range(n))
    if area < 0:
        points = list(reversed(points))
    verts = [(s * thick / 2, y, z) for s in (1, -1) for y, z in points]
    faces = [Face(tuple(range(n)), shade(color, 1.0)),
             Face(tuple(range(2 * n - 1, n - 1, -1)), shade(color, 0.88))]
    for i in range(n):
        j = (i + 1) % n
        faces.append(Face((i, n + i, n + j, j), shade(color, 1.06)))
    return Mesh(verts, faces)


# --- the helmets --------------------------------------------------------------

def horned_helmet() -> Mesh:
    """The plain one: a steel cap, a nose bar and two upturned horns."""
    mesh = Mesh()
    _add(mesh, "dome", _dome(STEEL))
    _brow(mesh, LIGHT)
    _nasal(mesh, LIGHT)
    _add(mesh, "ridge", _brush(-72, 72, 5, lambda t: -0.008, lambda t: 0.012, 0.013, (LIGHT,)))
    _horns(mesh)
    _add(mesh, "neck", _neck(DARK))
    _add(mesh, "lining", _lining(0.0))
    return mesh


def _neck(color: Color, flare: float = 0.022) -> Mesh:
    """Flared plates over the nape; the front stays free."""
    rows = [(0.040, 0.166, 0.172), (-0.026, 0.166 + flare * 0.5, 0.172 + flare)]
    turn = [math.radians(a) for a in (100, 140, 180, 220, 260)]
    verts = [(rx * math.sin(a), 0.006 - ry * math.cos(a), z) for z, rx, ry in rows for a in turn]
    n, faces = len(turn), []
    for j in range(n - 1):
        faces.append(Face((j, n + j, n + j + 1, j + 1), shade(color, 1.0 - 0.06 * (j in (0, 3)))))
        faces.append(Face((j + 1, n + j + 1, n + j, j), LINING))
    return Mesh(verts, faces)


def steel_cap() -> Mesh:
    """Small round cap: short nose bar, long cheek plates."""
    mesh = Mesh()
    steel = (142, 147, 160)
    _add(mesh, "dome", _dome(steel, low=0.010, jaw=_EYES, wide=0.985, tall=0.94))
    _brow(mesh, shade(steel, 1.18), 0.985)
    _nasal(mesh, shade(steel, 1.24), 0.086, 0.030, -0.173)
    _add(mesh, "knob", octahedron(0.018, shade(steel, 1.2)), (0.0, 0.006, 0.264))
    _add(mesh, "lining", _lining(0.01, wide=0.985))
    return mesh


def open_helm() -> Mesh:
    """Angular helmet: a sharp keel, a V-shaped brow and guarded nape."""
    mesh = Mesh()
    steel = (180, 187, 200)
    _add(mesh, "dome", _dome(steel, low=-0.034, jaw=_MOUTH))
    _add(mesh, "ridge", _brush(-88, 84, 6, lambda t: -0.010, lambda t: 0.020 + 0.012 * math.sin(
        math.pi * t), 0.012, (LIGHT,)))
    _pair(mesh, "brow", _plate([(0.0, -0.186, 0.128), (0.0, -0.186, 0.160), (0.118, -0.142, 0.196),
                                (0.126, -0.134, 0.164)], 0.016, LIGHT))
    _nasal(mesh, LIGHT, 0.040, 0.024, -0.182)
    _add(mesh, "neck", _neck(shade(steel, 0.8), 0.036))
    _add(mesh, "lining", _lining(-0.034))
    return mesh


def crested_helm() -> Mesh:
    """T-shaped face opening under a tall brush of rust-red horsehair."""
    mesh = Mesh()
    steel = (150, 157, 172)
    _add(mesh, "dome", _dome(steel, low=-0.048, jaw=_MOUTH))
    _brow(mesh, shade(steel, 1.24))
    _nasal(mesh, shade(steel, 1.24), 0.036)
    _add(mesh, "crest_rail", _brush(-66, 96, 6, lambda t: -0.010, lambda t: 0.018, 0.016, (GOLD,)))
    _add(mesh, "crest", _brush(-62, 100, 9, lambda t: 0.018,
                               lambda t: 0.060 + 0.062 * math.sin(math.pi * min(1.0, 0.25 + t)),
                               0.022, (RUST, shade(RUST, 1.28), shade(RUST, 0.82))))
    _add(mesh, "neck", _neck(shade(steel, 0.8)))
    _add(mesh, "lining", _lining(-0.048))
    return mesh


def watch_helm() -> Mesh:
    """Guardsman's helmet: little horns either side of a red feather tuft."""
    mesh = Mesh()
    steel = (142, 142, 170)
    _add(mesh, "dome", _dome(steel, low=-0.024, jaw=_MOUTH))
    _brow(mesh, shade(steel, 1.3))
    _nasal(mesh, shade(steel, 1.34), 0.044)
    _horns(mesh, 0.66, (0.140, -0.030, 0.196))
    _add(mesh, "plume_cup", box(0.072, 0.072, 0.030, GOLD), (0.0, -0.010, 0.270))
    for i, (x, lean) in enumerate(((0.0, 0.0), (0.024, 0.016))):
        part = _plate([(x - 0.012, -0.012, 0.298), (x + 0.012, -0.012, 0.298),
                       (x + 0.018 + lean, -0.010, 0.392 - 0.014 * i),
                       (x - 0.010 + lean, -0.010, 0.400 - 0.014 * i)], 0.056 - 0.012 * i,
                      RED if i == 0 else shade(RED, 0.76))
        if i:
            _pair(mesh, "feather", part)
        else:
            sides = part.vertices       # the middle feather is its own mirror
            top = max(v[2] for v in sides)
            part.vertices = [(v[0] if v[2] < 0.3 else math.copysign(0.014, v[0]), v[1],
                              v[2] if v[2] < 0.3 else top) for v in sides]
            _add(mesh, "feather", part)
    _add(mesh, "lining", _lining(-0.024))
    return mesh


def winged_helm() -> Mesh:
    """Southern soldier's cap: a pointed skull and fans of steel feathers."""
    mesh = Mesh()
    steel, feather = (172, 180, 178), (164, 172, 150)
    _add(mesh, "dome", _dome(steel, low=0.078, jaw=_EYES, tall=1.10))
    _brow(mesh, shade(feather, 1.16))
    _add(mesh, "spike", _tube([(0.0, 0.006, 0.290), (0.0, 0.006, 0.352)], [0.022, 0.004],
                              [GOLD], 6))
    # Four overlapping feathers a side, the top one longest.
    for i in range(4):
        a = math.radians(66 - 27 * i)
        long, half = 0.180 - 0.020 * i, 0.020
        x, z, y = 0.158, 0.196 - 0.018 * i, 0.012 + 0.012 * i
        ux, uz = math.cos(a), math.sin(a)
        _pair(mesh, f"feather_{i}", _plate(
            [(x + uz * half * 0.6, y, z - ux * half * 0.6), (x - uz * half * 0.6, y,
                                                             z + ux * half * 0.6),
             (x + ux * long * 0.8 - uz * half, y + 0.02, z + uz * long * 0.8 + ux * half),
             (x + ux * long, y + 0.024, z + uz * long),
             (x + ux * long * 0.8 + uz * half, y + 0.02, z + uz * long * 0.8 - ux * half)],
            0.012, shade(feather, 1.16 - 0.10 * i), shade(feather, 0.7)))
    _pair(mesh, "boss", octahedron(0.030, GOLD), (0.166, 0.004, 0.166))
    _add(mesh, "lining", _lining(0.078))
    return mesh


def bat_helm() -> Mesh:
    """Open helmet with two taut red wings and a brow jewel."""
    mesh = Mesh()
    steel = (196, 194, 198)
    _add(mesh, "dome", _dome(steel, low=0.030, jaw=_EYES))
    _brow(mesh, LIGHT)
    _membrane_wings(mesh)
    _add(mesh, "crest", _puff(0.0, -0.020, 0.262, 0.030, 0.074, (GOLD, shade(GOLD, 0.78))))
    _add(mesh, "jewel", octahedron(0.022, (226, 60, 44)), (0.0, -0.182, 0.152))
    _add(mesh, "lining", _lining(0.03))
    return mesh


def dwarven_helm() -> Mesh:
    """Deep, thick-walled helmet; two slabs of steel stand up like wings."""
    mesh = Mesh()
    steel = (138, 142, 150)
    _add(mesh, "dome", _dome(steel, low=-0.050, jaw=_MOUTH, wide=1.05, tall=0.96))
    _add(mesh, "brow_band", _band(0.134, 0.172, 0.182, 0.188, shade(steel, 1.26)))
    _nasal(mesh, shade(steel, 1.3), 0.026, 0.036, -0.186)
    _add(mesh, "ridge", _brush(-78, 90, 5, lambda t: -0.012, lambda t: 0.022, 0.022,
                               (shade(steel, 1.2),)))
    for i, (long, y, tone) in enumerate(((0.420, 0.000, 1.22), (0.366, 0.026, 1.02),
                                         (0.310, 0.052, 0.86))):
        x = 0.172 + 0.010 * i
        _pair(mesh, f"wing_{i}", _plate([(x, y, 0.140), (x + 0.030, y, 0.150),
                                         (x + 0.054, y, long - 0.060), (x + 0.040, y, long),
                                         (x + 0.012, y, long - 0.080)], 0.022,
                                        shade(steel, tone), shade(steel, 0.8)))
    _pair(mesh, "rivet", octahedron(0.018, GOLD), (0.100, -0.158, 0.153))
    _add(mesh, "neck", _neck(shade(steel, 0.8), 0.030))
    _add(mesh, "lining", _lining(-0.05, wide=1.05))
    return mesh


def great_helm() -> Mesh:
    """Bucket of flat plates: an eye slit, a brass cross and breathing holes."""
    mesh = Mesh()
    steel = (150, 155, 168)
    rows = [(0.276, 0.112, 0.116, 0.004, 0), (0.252, 0.148, 0.154, 0.004, 0),
            (0.112, 0.166, 0.178, 0.004, 0), (0.088, 0.166, 0.180, 0.004, 0),
            (-0.052, 0.150, 0.172, 0.004, 0)]
    shell = _shell(rows, steel)
    _add(mesh, "bucket", shell)
    _add(mesh, "crown_rim", _band(0.240, 0.258, 0.154, 0.160, shade(steel, 1.24)))
    _add(mesh, "base_rim", _band(-0.056, -0.036, 0.156, 0.179, shade(steel, 1.24)))
    # The slit lies on the plates; the cross covers the seam between them.
    _pair(mesh, "slit", _plate([(0.016, -0.180, 0.088), (0.114, -0.132, 0.088),
                                (0.114, -0.132, 0.112), (0.016, -0.180, 0.112)], 0.010, SLIT))
    # In three lengths, each lying on its own row of plates.
    for i, ((y0, z0), (y1, z1)) in enumerate((((-0.180, -0.036), (-0.188, 0.092)),
                                              ((-0.188, 0.092), (-0.186, 0.134)),
                                              ((-0.186, 0.134), (-0.168, 0.240)))):
        _add(mesh, f"cross_upright_{i}", _plate_yz(
            [(y0, z0), (y1, z1), (y1 + 0.012, z1), (y0 + 0.012, z0)], 0.028, GOLD))
    _pair(mesh, "cross_arm", _plate([(0.013, -0.186, 0.114), (0.122, -0.132, 0.114),
                                     (0.122, -0.132, 0.134), (0.013, -0.186, 0.134)], 0.014, GOLD))
    for i, (x, z) in enumerate(((0.040, 0.050), (0.076, 0.050), (0.040, 0.016), (0.076, 0.016))):
        _pair(mesh, f"hole_{i}", box(0.012, 0.010, 0.012, SLIT),
              (x, -0.183 + 0.62 * max(0.0, x - 0.030), z))
    _add(mesh, "lining", _lining(-0.052, True, 1.06))
    return mesh


def plumed_helm() -> Mesh:
    """Closed parade helmet: gilded visor, short horns, one round red plume."""
    mesh = Mesh()
    steel = (188, 196, 210)
    _closed_face(mesh, steel, GOLD)
    _brow(mesh, GOLD, 1.01, 0.140)
    _horns(mesh, 0.72, (0.144, -0.010, 0.192))
    _add(mesh, "plume_cup", box(0.070, 0.070, 0.026, GOLD), (0.0, 0.006, 0.272))
    _add(mesh, "plume", _puff(0.0, 0.006, 0.292, 0.076, 0.112, (RED, shade(RED, 1.28))))
    _add(mesh, "chin_rim", _band(-0.050, -0.034, 0.126, 0.166, GOLD))
    _add(mesh, "lining", _lining(-0.03, True, wide=0.86))
    return mesh


def royal_helm() -> Mesh:
    """Everything at once: gilded visor, red wings and a swept-back plume."""
    mesh = Mesh()
    steel = (200, 206, 220)
    _closed_face(mesh, steel, GOLD)
    _brow(mesh, GOLD, 1.01, 0.140)
    _membrane_wings(mesh)
    _add(mesh, "crest", _brush(-44, 112, 8, lambda t: 0.004,
                               lambda t: 0.050 + 0.070 * math.sin(math.pi * min(1.0, 0.2 + t)),
                               0.026, (RED, shade(RED, 1.3), shade(RED, 0.82))))
    _add(mesh, "jewel", octahedron(0.022, (92, 170, 240)), (0.0, -0.186, 0.156))
    _add(mesh, "chin_rim", _band(-0.050, -0.034, 0.126, 0.166, GOLD))
    _add(mesh, "lining", _lining(-0.03, True, wide=0.86))
    return mesh


HELMETS = {build.__name__: build for build in (
    horned_helmet, steel_cap, open_helm, crested_helm, watch_helm, winged_helm, bat_helm,
    dwarven_helm, great_helm, plumed_helm, royal_helm)}
#: These hide the whole face, so the head under them is not drawn.
CLOSED = frozenset(("great_helm", "plumed_helm", "royal_helm"))


def ground_model(key: str):
    """Model builder of the same helmet, standing just off the floor."""
    def build(_color=None, _accent=None) -> Mesh:
        source, mesh = HELMETS[key](), Mesh()
        for part in source.parts:
            x, y, z = part.offset
            _add(mesh, part.id, part.mesh, (x, y, z + _GROUND_LIFT))
        return mesh
    return build
