"""The two sealed chests, closed, open and as a mimic's disguise.

* gold (floor key): dark mahogany with a barrel lid, golden hoops and a round
  lock as big as a fist;
* diamond (diamond key): blue-veined stone with a faceted lid, silver edges
  and glowing crystals.

The front looks along -y, like every chest.  A disguise is a shade too warm
and its lid does not quite close.
"""

from __future__ import annotations

import math

from game.render3d.geometry import Color, Face, Mesh, box, mix, octahedron, shade, sphere

GOLD: Color = (222, 178, 74)
SILVER: Color = (196, 206, 220)
CRYSTAL: Color = (120, 226, 255)
DARK: Color = (24, 18, 16)
HINGE = (0.235, 0.36)                   # y and z of the lid's axis


def _solid(vertices, faces, color, tones=None) -> Mesh:
    """A convex body whose faces all look outward, whatever their order."""
    middle = [sum(v[i] for v in vertices) / len(vertices) for i in range(3)]
    out = []
    for index, ids in enumerate(faces):
        a, b, c = (vertices[i] for i in ids[:3])
        u, w = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        normal = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2],
                  u[0] * w[1] - u[1] * w[0])
        if sum(normal[i] * (a[i] - middle[i]) for i in range(3)) < 0:
            ids = tuple(reversed(ids))
        out.append(Face(tuple(ids), shade(color, tones[index]) if tones else color))
    return Mesh(list(vertices), out)


def _along(profile, x0: float, x1: float, color: Color, tones=None) -> Mesh:
    """A convex ``(y, z)`` profile drawn out from ``x0`` to ``x1``."""
    n = len(profile)
    vertices = [(x, y, z) for x in (x0, x1) for y, z in profile]
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces += [tuple(range(n)), tuple(range(n, 2 * n))]
    if tones is not None:
        tones = [*tones, *[1.0] * (len(faces) - len(tones))]
    return _solid(vertices, faces, color, tones)


def _barrel(grow: float = 0.0) -> list[tuple[float, float]]:
    """Half a barrel over the body."""
    ry, rz = 0.245 + grow, 0.200 + grow
    return [(math.cos(math.pi * i / 6) * ry, 0.36 + math.sin(math.pi * i / 6) * rz)
            for i in range(7)]


def _facets(grow: float = 0.0) -> list[tuple[float, float]]:
    """A cut-stone lid: steep sides, a slope and a flat table."""
    g = grow
    return [(0.245 + g, 0.36), (0.235 + g, 0.43 + g), (0.120 + g, 0.545 + g),
            (-0.120 - g, 0.545 + g), (-0.235 - g, 0.43 + g), (-0.245 - g, 0.36)]


def _swing(lid: Mesh, angle: float) -> Mesh:
    """Turn the lid about its hinge at the back."""
    y, z = HINGE
    return lid.translated((0.0, -y, -z)).rotated_x(angle).translated((0.0, y, z))


def _gem(size: float, x: float, y: float, z: float, glow: float = 0.55,
         color: Color = CRYSTAL) -> Mesh:
    mesh = octahedron(size, color, -1.55 * size).translated((x, y, z))
    return Mesh(mesh.vertices, [Face(f.indices, f.color, glow) for f in mesh.faces])


def _finish(mesh: Mesh, lid: Mesh, wood: Color, opened: bool, mimic: bool,
            filling) -> Mesh:
    if opened:
        mesh.add(box(0.62, 0.38, 0.02, DARK, z0=0.33))
        for part in filling:
            mesh.add(part)
        mesh.add(_swing(lid, -1.75))
        return mesh
    if mimic:
        # The lid rests a hair too high, on a row of blunt little teeth.
        mesh.add(box(0.66, 0.44, 0.030, DARK, z0=0.352))
        for index in range(6):
            mesh.add(box(0.030, 0.020, 0.030, (206, 192, 164), z0=0.352),
                     offset=(-0.25 + index * 0.10, -0.232, 0.0))
        lid = lid.translated((0.0, 0.0, 0.026))
    mesh.add(lid)
    return mesh


def gold_chest(opened: bool = False, mimic: bool = False) -> Mesh:
    wood: Color = (104, 44, 32)
    gold = GOLD
    if mimic:
        wood, gold = mix(wood, (140, 84, 60), 0.35), mix(gold, (188, 120, 72), 0.30)
    mesh = Mesh()
    mesh.add(_along([(-0.225, 0.04), (0.225, 0.04), (0.240, 0.35), (-0.240, 0.35)],
                    -0.355, 0.355, wood, (0.6, 1.0, 1.0, 1.0)))
    for x in (-0.31, 0.31):
        for y in (-0.19, 0.19):
            mesh.add(sphere(0.052, 0.052, 0.045, shade(gold, 0.86), segments=7, rings=4,
                            z0=0.0), offset=(x, y, 0.0))
    # Golden rim, foot moulding and hoops.
    mesh.add(box(0.745, 0.510, 0.045, gold, z0=0.318))
    mesh.add(box(0.740, 0.485, 0.040, shade(gold, 0.82), z0=0.045))
    for x in (-0.335, 0.0, 0.335):
        mesh.add(_along([(-0.236, 0.06), (0.236, 0.06), (0.251, 0.34), (-0.251, 0.34)],
                        x - 0.030, x + 0.030, shade(gold, 0.94)))
    for x in (-0.17, 0.17):             # a carved panel between two hoops
        mesh.add(box(0.190, 0.012, 0.150, shade(wood, 1.35), z0=0.125),
                 offset=(x, -0.237, 0.0))
        mesh.add(box(0.130, 0.016, 0.090, shade(wood, 0.72), z0=0.155),
                 offset=(x, -0.239, 0.0))
    for side in (-1, 1):
        mesh.add(box(0.030, 0.150, 0.030, gold, z0=0.185), offset=(side * 0.378, 0.0, 0.0))
        for y in (-0.065, 0.065):
            mesh.add(box(0.030, 0.026, 0.060, shade(gold, 0.86), z0=0.190),
                     offset=(side * 0.366, y, 0.0))
    lid = Mesh()
    lid.add(_along(_barrel(), -0.355, 0.355, wood, (0.86, 1.02, 1.14, 1.14, 1.04, 0.92, 0.5)))
    for x in (-0.335, 0.0, 0.335):
        lid.add(_along(_barrel(0.013), x - 0.030, x + 0.030, gold,
                       (0.86, 1.0, 1.12, 1.12, 1.0, 0.9, 0.5)))
    # Round lock plate with the keyhole; it hangs from the lid.
    disc = [(math.cos(math.tau * i / 10) * 0.085, math.sin(math.tau * i / 10) * 0.085)
            for i in range(10)]
    plate = _solid([(x, y, 0.315 + z) for y in (-0.262, -0.290) for x, z in disc],
                   [tuple(range(10)), tuple(range(10, 20)),
                    *[(i, (i + 1) % 10, 10 + (i + 1) % 10, 10 + i) for i in range(10)]],
                   shade(gold, 1.12))
    lid.add(plate)
    lid.add(sphere(0.020, 0.010, 0.020, DARK, segments=6, rings=4, z0=0.312),
            offset=(0.0, -0.290, 0.0))
    lid.add(box(0.018, 0.012, 0.045, DARK, z0=0.278), offset=(0.0, -0.291, 0.0))
    lid.add(sphere(0.030, 0.030, 0.030, (196, 44, 52), segments=6, rings=4, z0=0.555),
            offset=(0.0, 0.0, 0.0))
    if mimic:                           # two dim pinpricks beside the lock
        for x in (-0.13, 0.13):
            lid.add(box(0.030, 0.012, 0.016, (196, 92, 66), z0=0.372),
                    offset=(x, -0.240, 0.0))
    heap = [sphere(0.27, 0.16, 0.085, GOLD, segments=8, rings=5, z0=0.27)]
    heap += [box(0.05, 0.05, 0.014, shade(GOLD, 1.0 + 0.06 * (i % 3)), z0=0.395 - 0.02 * (i % 3))
             .rotated_z(i * 0.9).translated((-0.20 + i * 0.08, 0.05 * (-1) ** i, 0.0))
             for i in range(6)]
    return _finish(mesh, lid, wood, opened, mimic, heap)


def diamond_chest(opened: bool = False, mimic: bool = False) -> Mesh:
    stone: Color = (62, 84, 122)
    silver, gem = SILVER, CRYSTAL
    if mimic:
        stone, silver = mix(stone, (118, 88, 104), 0.35), mix(silver, (190, 164, 160), 0.35)
        gem = mix(gem, (236, 150, 190), 0.35)
    mesh = Mesh()
    mesh.add(_along([(-0.190, 0.05), (0.190, 0.05), (0.240, 0.17), (0.240, 0.35),
                     (-0.240, 0.35), (-0.240, 0.17)], -0.350, 0.350, stone,
                    (0.55, 0.8, 1.0, 1.0, 1.0, 0.82)))
    mesh.add(box(0.640, 0.400, 0.050, shade(silver, 0.72), z0=0.0))
    mesh.add(box(0.735, 0.505, 0.040, silver, z0=0.322))
    for side in (-1, 1):
        for y in (-0.237, 0.237):
            mesh.add(box(0.050, 0.050, 0.215, silver, z0=0.140),
                     offset=(side * 0.340, y, 0.0))
            mesh.add(_gem(0.038, side * 0.345, y * 1.06, 0.135, 0.45, gem))
        mesh.add(_gem(0.045, side * 0.362, 0.0, 0.245, 0.45, gem))
    for x in (-0.19, 0.19):             # pale veins in the stone
        mesh.add(_solid([(x - 0.075, -0.243, 0.20), (x - 0.050, -0.243, 0.20),
                         (x + 0.075, -0.243, 0.315), (x + 0.050, -0.243, 0.315),
                         (x, -0.236, 0.25)],
                        [(0, 1, 2, 3)], shade(stone, 1.55)))
    lid = Mesh()
    lid.add(_along(_facets(), -0.350, 0.350, stone, (0.95, 1.12, 1.30, 1.12, 0.95, 0.5)))
    for x in (-0.325, 0.325):
        lid.add(_along(_facets(0.014), x - 0.032, x + 0.032, silver,
                       (0.95, 1.05, 1.15, 1.05, 0.95, 0.5)))
    for x, size in ((-0.17, 0.045), (0.0, 0.062), (0.17, 0.045)):
        lid.add(_gem(size, x, 0.0, 0.560, 0.6, gem))
    # The lock is one great cut stone in a silver setting.
    lid.add(box(0.170, 0.030, 0.170, silver, z0=-0.085).rotated_y(math.pi / 4)
            .translated((0.0, -0.258, 0.330)))
    lid.add(_gem(0.085, 0.0, -0.272, 0.330, 0.75, gem))
    if mimic:
        for x in (-0.16, 0.16):
            lid.add(box(0.030, 0.012, 0.016, (222, 96, 128), z0=0.372),
                    offset=(x, -0.243, 0.0))
    heap = [_gem(0.10, -0.12, 0.0, 0.36, 0.5), _gem(0.12, 0.09, 0.03, 0.37, 0.5),
            _gem(0.07, 0.22, -0.04, 0.36, 0.5), _gem(0.06, -0.01, -0.09, 0.36, 0.5, WHITE)]
    return _finish(mesh, lid, stone, opened, mimic, heap)


WHITE: Color = (232, 244, 255)

BUILDERS = {
    "chest_locked": lambda _c=None, _a=None: gold_chest(),
    "chest_gold_open": lambda _c=None, _a=None: gold_chest(opened=True),
    "mimic_chest_gold": lambda _c=None, _a=None: gold_chest(mimic=True),
    "chest_diamond": lambda _c=None, _a=None: diamond_chest(),
    "chest_diamond_open": lambda _c=None, _a=None: diamond_chest(opened=True),
    "mimic_chest_diamond": lambda _c=None, _a=None: diamond_chest(mimic=True),
}


_TURNED: dict[int, tuple[Mesh, Mesh]] = {}


def facing_camera(mesh: Mesh) -> Mesh:
    """The same chest with its lock towards the usual side of the camera."""
    known = _TURNED.get(id(mesh))
    if known is None or known[0] is not mesh:
        if len(_TURNED) > 32:
            _TURNED.clear()
        known = _TURNED[id(mesh)] = (mesh, mesh.rotated_z(math.pi))
    return known[1]


def chest_model(chest) -> str:
    """Model name of one chest on the floor."""
    kind = chest.rank
    if chest.opened:
        return ("chest_open", "chest_gold_open", "chest_diamond_open")[kind]
    if chest.mimic:
        return ("mimic_chest", "mimic_chest_gold", "mimic_chest_diamond")[kind]
    return ("chest", "chest_locked", "chest_diamond")[kind]
