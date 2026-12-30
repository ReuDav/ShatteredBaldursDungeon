"""Voxel models for the ten tier 1 melee weapons.

Each weapon is a short voxel recipe on an integer grid.  ``_mesh`` keeps only
the outer surface and merges equal neighbours into large rectangles (greedy
meshing), because in this software renderer every face is one polygon per
frame.  The result is a closed mesh of flat-coloured quads: no texture, no
extra dependency, and the same length and grip height as the old models.

x is the blade width, y the thickness (front is -y), z points up; the pommel
stands on z = 0.  ``install`` swaps the builders in; it is called once at the
very end of models.py, so no older fitting wraps these meshes.
"""
from __future__ import annotations

import math
from functools import lru_cache

from game.render3d.smooth_weapons import replace_in
from game.render3d.geometry import Face, Mesh, shade

# Side tones, the same idea as geometry.box: (axis, sign) -> brightness.
_TONE = {(0, 1): 1.02, (0, -1): 0.78, (1, 1): 0.84, (1, -1): 0.94,
         (2, 1): 1.16, (2, -1): 0.62}


class _Grid:
    """Sparse voxel canvas: cell -> (colour, part name, glow)."""

    def __init__(self) -> None:
        self.cells: dict = {}
        self.part = "body"

    def fill(self, x, y, z, color, glow=0.0):
        """Fill inclusive ranges; a single number means one cell."""
        rx, ry, rz = (range(r[0], r[1] + 1) if isinstance(r, tuple)
                      else (r,) for r in (x, y, z))
        for i in rx:
            for j in ry:
                for k in rz:
                    self.cells[i, j, k] = (color, self.part, glow)
        return self

    def both(self, x, y, z, color, glow=0.0):
        """Fill a box and its mirror image across x = 0."""
        self.fill(x, y, z, color, glow)
        a, b = x if isinstance(x, tuple) else (x, x)
        return self.fill((-b, -a), y, z, color, glow)

    def cut(self, x, z):
        for key in [c for c in self.cells if c[0] == x and c[2] == z]:
            del self.cells[key]
        return self

    def paint(self, x, y, z, color, glow=0.0):
        """Recolour existing cells only."""
        for key, (_c, part, _g) in list(self.cells.items()):
            if all(r[0] <= v <= r[1] if isinstance(r, tuple) else r == v
                   for v, r in zip(key, (x, y, z))):
                self.cells[key] = (color, part, glow)
        return self


def _rects(cells: set, flip: bool) -> list:
    """Greedy rectangles covering ``cells``; ``flip`` grows along v first."""
    left = {(v, u) for u, v in cells} if flip else set(cells)
    out = []
    for u, v in sorted(left, key=lambda c: (c[1], c[0])):
        if (u, v) not in left:
            continue
        w = 1
        while (u + w, v) in left:
            w += 1
        h = 1
        while all((u + i, v + h) in left for i in range(w)):
            h += 1
        left.difference_update((u + i, v + j)
                               for i in range(w) for j in range(h))
        out.append((v, u, h, w) if flip else (u, v, w, h))
    return out


def _mesh(grid: _Grid, height: float, depth: float) -> Mesh:
    """Surface of the grid; ``depth`` is the y cell size relative to x and z."""
    cells = grid.cells
    zs = [c[2] for c in cells]
    z0 = min(zs)
    s = height / (max(zs) - z0 + 1)
    size = (s, s * depth, s)
    layers: dict = {}
    for cell, (color, part, glow) in cells.items():
        for axis in range(3):
            for sign in (1, -1):
                near = list(cell)
                near[axis] += sign
                if tuple(near) in cells:
                    continue
                u, v = [a for a in range(3) if a != axis]
                key = (part, axis, sign, cell[axis], color, glow)
                layers.setdefault(key, set()).add((cell[u], cell[v]))

    built: dict[str, tuple[Mesh, dict]] = {}
    for (part, axis, sign, level, color, glow), mask in layers.items():
        mesh, index = built.setdefault(part, (Mesh(), {}))
        u, v = [a for a in range(3) if a != axis]
        tone = shade(color, _TONE[axis, sign])
        quads = min(_rects(mask, False), _rects(mask, True), key=len)
        for a, b, w, h in quads:
            ring = [(a, b), (a + w, b), (a + w, b + h), (a, b + h)]
            # u x v points along +axis for x and z, along -axis for y.
            if (sign > 0) == (axis == 1):
                ring.reverse()
            ids = []
            for cu, cv in ring:
                corner = [0.0, 0.0, 0.0]
                corner[axis] = level + (0.5 if sign > 0 else -0.5)
                corner[u], corner[v] = cu - 0.5, cv - 0.5
                corner[2] += 0.5 - z0
                point = tuple(round(corner[i] * size[i], 5) for i in range(3))
                if point not in index:
                    index[point] = len(mesh.vertices)
                    mesh.vertices.append(point)
                ids.append(index[point])
            mesh.faces.append(Face(tuple(ids), tone, glow))
    whole = Mesh()
    for mesh, _index in built.values():
        whole.add(mesh)
    return whole


def _sweep(path, widths, thick: float, flat, edge, bevel: float = 0.35,
           section: str = "single", glow: float = 0.0) -> Mesh:
    """Smooth blade along ``path``, a list of (x, z) points ending in the tip.

    ``widths`` holds one signed width per point except the tip; the cutting
    edge lies on the right of the direction of travel, or on the left when the
    width is negative.  A single-edged section is a flat back, two flats and
    two bright bevels (5 faces a step), ``diamond`` a ridged double edge (4),
    ``hex`` a flat double-edged blade with bevels on both sides (6).  Curves stay curves here, so nothing turns into stairs.
    """
    half = thick / 2.0
    rings = []
    for i, width in enumerate(widths):
        (ax, az), (bx, bz) = path[max(i - 1, 0)], path[i + 1]
        length = math.hypot(bx - ax, bz - az)
        nx, nz = (bz - az) / length, -(bx - ax) / length
        x, z = path[i]

        def at(k, y):
            return (round(x + nx * width * k, 5), y, round(z + nz * width * k, 5))
        if section == "hex":
            inner = 0.5 - bevel
            rings.append([at(-0.5, 0.0), at(-inner, -half), at(inner, -half),
                          at(0.5, 0.0), at(inner, half), at(-inner, half)])
        elif section == "diamond":
            rings.append([at(-0.5, 0.0), at(0.0, -half), at(0.5, 0.0),
                          at(0.0, half)])
        else:
            rings.append([at(-0.5, half), at(-0.5, -half),
                          at(0.5 - bevel, -half), at(0.5, 0.0),
                          at(0.5 - bevel, half)])
    tip = (round(path[-1][0], 5), 0.0, round(path[-1][1], 5))
    n = len(rings[0])
    verts = [v for ring in rings for v in ring] + [tip]
    if section == "hex":
        paint = [(edge, 0.84), (flat, 0.94), (edge, 1.0), (edge, 0.92),
                 (flat, 0.84), (edge, 0.78)]
    elif section == "diamond":
        paint = [(edge, 0.90), (flat, 1.04), (flat, 0.94), (edge, 0.80)]
    else:
        paint = [(flat, 0.74), (flat, 0.94), (edge, 1.0), (edge, 0.92),
                 (flat, 0.84)]
    flip = widths[0] < 0
    faces = []

    def face(ids, color, light):
        faces.append(Face(tuple(reversed(ids)) if flip else tuple(ids),
                          color, light))

    face(range(n - 1, -1, -1), shade(flat, 0.62), 0.0)
    for i in range(len(rings)):
        last = i == len(rings) - 1
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            color, tone = paint[j]
            ids = (a, b, len(verts) - 1) if last else (a, b, b + n, a + n)
            face(ids, shade(color, tone), glow if color == edge else 0.0)
    return Mesh(verts, faces)


def _arc(cx, cz, radius, start, end, steps):
    """Points on a circle, angles in degrees, both ends included."""
    return [(cx + radius * math.cos(math.radians(start + (end - start) * i / steps)),
             cz + radius * math.sin(math.radians(start + (end - start) * i / steps)))
            for i in range(steps + 1)]


def _bend(z0, z1, lean, steps, power=2.0):
    """A blade rising from z0 to z1 and leaning by ``lean`` along x."""
    return [(lean * (i / steps) ** power, z0 + (z1 - z0) * i / steps)
            for i in range(steps + 1)]


def _prism(outline, z0: float, z1: float, color, top=None) -> Mesh:
    """Upright prism over a counter-clockwise (x, y) outline."""
    n = len(outline)
    verts = [(x, y, z) for z in (z0, z1) for x, y in outline]
    faces = [Face(tuple(range(n - 1, -1, -1)), shade(color, 0.62)),
             Face(tuple(range(n, 2 * n)), shade(top or color, 1.16))]
    for i in range(n):
        j = (i + 1) % n
        nx, ny = outline[j][1] - outline[i][1], outline[i][0] - outline[j][0]
        tone = 0.88 + (0.12 * nx - 0.06 * ny) / math.hypot(nx, ny)
        faces.append(Face((i, j, n + j, n + i), shade(color, tone)))
    return Mesh(verts, faces)


def _assemble(grid: _Grid, height: float, depth: float, blade: Mesh) -> Mesh:
    """Voxel hilt plus a swept blade, as editor parts of one mesh."""
    whole = _mesh(grid, height, depth)
    whole.add(blade)
    return whole


# --- recipes ---------------------------------------------------------------

def _hilt(g: _Grid, grip_top: int, grip, wrap, metal, metal_dark,
          span: int, wraps=()) -> int:
    """Pommel, wrapped grip and crossguard; returns the first blade row."""
    g.part = "pommel"
    g.fill((-1, 1), (-2, 2), (0, 1), metal_dark)
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (2, grip_top), grip)
    for z in wraps:
        g.paint((-1, 1), (-1, 1), z, wrap)
    g.part = "guard"
    z = grip_top + 1
    g.fill((-span, span), (-2, 2), z, metal)
    return z + 1


def _blade(g: _Grid, z0: int, z1: int, steel, edge, groove=None,
           groove_top=0) -> None:
    """Five cells wide: a raised core between bright edges, long stepped point."""
    g.part = "blade"
    g.fill((-2, 2), 0, (z0, z1 - 5), edge)
    g.fill((-1, 1), 0, (z1 - 4, z1 - 2), edge)
    g.fill(0, 0, (z1 - 1, z1), edge)
    g.fill((-1, 1), (-1, 1), (z0, z1 - 6), steel)
    if groove is not None:
        g.paint(0, (-1, 1), (z0, groove_top), groove)


def _worn_shortsword() -> Mesh:
    g = _Grid()
    z = _hilt(g, 6, (86, 70, 52), (56, 44, 32), (112, 106, 42), (74, 70, 26),
              5, wraps=(4,))
    _blade(g, z, 28, (176, 176, 162), (226, 226, 218))
    # Years of parrying: chips knocked out of both edges and a patch of rust.
    g.cut(2, 16).cut(-2, 20)
    g.paint((-1, 0), (-1, 1), (10, 12), (146, 106, 74))
    return _mesh(g, 0.52, 0.72)


def _dagger(poison: bool = False) -> Mesh:
    g = _Grid()
    z = _hilt(g, 4, (72, 56, 42), (72, 56, 42), (150, 140, 24), (104, 97, 14), 4)
    # Guard tips curl up toward the blade.
    g.both(5, (-2, 2), (z - 1, z), (150, 140, 24))
    _blade(g, z, 23, (200, 203, 210), (246, 246, 250), (150, 155, 166), 14)
    if poison:
        venom, bright = (98, 164, 68), (178, 236, 124)
        # Steel body; only the point is coated, with one run down the edge.
        g.paint((-1, 1), (-1, 1), (16, 17), venom, 0.15)
        g.paint((-2, 2), 0, (18, 23), bright, 0.2)
        g.paint(2, 0, (14, 17), bright, 0.2)
    return _mesh(g, 0.46, 0.68)


def _shortsword() -> Mesh:
    g = _Grid()
    gold = (142, 108, 42)
    z = _hilt(g, 5, (88, 60, 42), (54, 40, 30), gold, (92, 68, 26),
              5, wraps=(3,))
    # Down-turned guard ends.
    g.both(6, (-2, 2), (z - 2, z - 1), gold)
    _blade(g, z, 29, (198, 203, 214), (250, 250, 252), (150, 157, 172), 20)
    return _mesh(g, 0.55, 0.72)


def _rapier() -> Mesh:
    g = _Grid()
    gold, dark = (172, 158, 38), (108, 100, 18)
    g.part = "pommel"
    g.fill((-1, 1), (-1, 1), (0, 1), dark)
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (2, 8), (52, 48, 46))
    g.part = "guard"
    # Square cup guard and a knuckle bow swept back to the pommel.
    g.fill((-3, 3), (-3, 3), 9, gold)
    g.fill((-2, 2), (-2, 2), 10, dark)
    g.fill(4, 0, (2, 9), gold)
    g.fill((2, 3), 0, 1, gold)
    g.part = "blade"
    # Cross section: one bright flat blade with a slim raised rib.
    g.fill((-1, 1), 0, (11, 40), (240, 241, 246))
    g.fill(0, (-1, 1), (11, 30), (180, 185, 196))
    g.fill(0, 0, (41, 47), (250, 250, 252))
    return _mesh(g, 0.74, 0.85)


def _cudgel() -> Mesh:
    g = _Grid()
    wood, dark, bark = (146, 107, 64), (112, 80, 46), (94, 67, 40)
    iron = (164, 162, 166)
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (0, 14), dark)
    g.paint((-1, 1), (-1, 1), (2, 6), (72, 53, 38))
    g.part = "head"
    # A log cut from a branch: octagonal section, bark rim, pale sawn top.
    g.fill((-3, 3), (-2, 2), (15, 29), wood)
    g.fill((-2, 2), (-3, 3), (15, 29), wood)
    g.paint((-3, 3), (-3, 3), (15, 16), bark)
    g.fill((-2, 2), (-2, 2), (30, 31), (190, 148, 96))
    g.part = "studs"
    for z in (20, 26):
        g.both(4, 0, z, iron).fill(0, -4, z, iron).fill(0, 4, z, iron)
    return _mesh(g, 0.84, 1.0)


def _club() -> Mesh:
    g = _Grid()
    wood, dark = (150, 111, 66), (90, 64, 40)
    iron, light = (134, 132, 134), (208, 204, 194)
    g.part = "haft"
    g.fill((-1, 1), (-1, 1), (0, 21), wood)
    g.paint((-1, 1), (-1, 1), (1, 6), dark)
    g.part = "head"
    # Tapered block held by an iron socket below and an iron cap above.
    g.fill((-2, 2), (-2, 2), (22, 30), wood)
    g.fill((-3, 3), (-3, 3), (21, 22), iron)
    g.fill((-3, 3), (-3, 3), (29, 32), iron)
    g.fill((-2, 2), (-2, 2), (33, 34), light)
    g.part = "spikes"
    g.both(4, 0, (30, 31), light)
    g.fill(0, -4, (30, 31), light).fill(0, 4, (30, 31), light)
    g.both(3, 0, (25, 26), light)
    g.fill(0, -3, (25, 26), light).fill(0, 3, (25, 26), light)
    return _mesh(g, 0.70, 1.0)


def _mage_staff() -> Mesh:
    g = _Grid()
    wood, dark, gold = (114, 85, 53), (72, 53, 35), (196, 166, 40)
    g.part = "shaft"
    g.fill((-1, 1), (-1, 1), (0, 52), wood)
    # Metal shoe, a leather grip at the palm, a gold ring under the head.
    g.paint((-1, 1), (-1, 1), (0, 1), gold)
    g.paint((-1, 1), (-1, 1), (10, 17), dark)
    g.paint((-1, 1), (-1, 1), (40, 41), gold)
    g.part = "head"
    g.fill((-3, 3), (-2, 2), (52, 53), gold)
    # Two horns curve up and close around the stone.
    g.both(4, (-1, 1), (54, 61), gold)
    g.both(3, (-1, 1), (62, 63), (228, 200, 88))
    g.part = "gem"
    g.fill((-2, 2), (-2, 2), (55, 60), (88, 204, 140), 0.45)
    g.fill((-1, 1), (-1, 1), (61, 63), (178, 246, 202), 0.6)
    g.fill((-1, 1), (-1, 1), 54, (62, 150, 104), 0.3)
    return _mesh(g, 0.98, 1.0)


def _hand_axe() -> Mesh:
    g = _Grid()
    wood, wrap = (134, 95, 57), (80, 57, 38)
    steel, edge, dark = (166, 168, 173), (236, 238, 242), (108, 110, 117)
    g.part = "haft"
    g.fill((-1, 1), (-1, 1), (0, 31), wood)
    g.paint((-1, 1), (-1, 1), (2, 7), wrap)
    g.part = "head"
    # Socket with a hammer poll behind it and a flaring bit in front (-x).
    g.fill((-2, 3), (-2, 2), (23, 28), dark)
    g.fill((-4, -3), (-1, 1), (23, 28), steel)
    g.fill((-6, -5), (-1, 1), (21, 29), steel)
    g.part = "edge"
    g.fill(-7, 0, (18, 31), edge)
    g.fill(-8, 0, (20, 29), edge)
    g.fill(-6, 0, (18, 20), edge).fill(-6, 0, (30, 31), edge)
    return _mesh(g, 0.58, 0.85)


def _knuckleduster() -> Mesh:
    g = _Grid()
    base, mid, dark = (156, 160, 168), (112, 118, 128), (72, 76, 84)
    light, stud = (198, 204, 214), (240, 243, 250)
    g.part = "cuff"
    g.fill((-4, 4), (-3, 3), (0, 4), dark)
    g.fill((-5, 5), (-4, 4), (5, 6), light)
    g.part = "fist"
    # The back of the hand, with an armour plate riveted over it.
    g.fill((-5, 5), (-3, 3), (7, 18), base)
    g.fill((-3, 3), 4, (9, 15), mid)
    g.part = "fingers"
    # Four curled fingers with dark seams between them.
    for x in (-5, -2, 1, 4):
        g.fill((x, x + 1), (-6, -4), (10, 16), light)
    for x in (-3, 0, 3):
        g.fill(x, (-5, -4), (10, 15), dark)
    g.part = "thumb"
    g.fill((-4, 1), (-6, -4), (7, 9), mid)
    g.part = "spikes"
    for x in (-5, -2, 1, 4):
        g.fill((x, x + 1), -7, (14, 15), stud)
    return _mesh(g, 0.42, 1.0)


_RECIPES = {
    "worn_shortsword": _worn_shortsword,
    "dagger": _dagger,
    "poisoned_dagger": lambda: _dagger(True),
    "rapier": _rapier,
    "cudgel": _cudgel,
    "club": _club,
    "mage_staff": _mage_staff,
    "shortsword": _shortsword,
    "hand_axe": _hand_axe,
    "knuckleduster": _knuckleduster,
}
_RECIPES = replace_in(_RECIPES)
STEMS = tuple(_RECIPES)


@lru_cache(maxsize=None)
def template(stem: str) -> Mesh:
    """The meshed recipe, built once per process."""
    return _RECIPES[stem]()


def _builder(stem: str):
    def build(color, accent=None) -> Mesh:
        # A fresh copy: callers may append to or override their own mesh.
        source = template(stem)
        mesh = Mesh()
        for part in source.parts:
            mesh.add(part.mesh)
        return mesh
    return build


def install(models) -> None:
    """Replace the tier 1 melee builders."""
    for stem in STEMS:
        builder = _builder(stem)
        models._BUILDERS[f"item_{stem}"] = builder
        if stem in models._CRAFTED_WEAPONS:
            models._CRAFTED_WEAPONS[stem] = builder
