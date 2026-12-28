"""Low-poly floor mechanisms for the 31 Shattered Pixel Dungeon traps.

Every trap shares one forged frame (a flat, slightly raised iron/stone plate
with a bevel, a recessed inner plate and four rivets) and adds a unique
emblem built from the exact colours in :mod:`game.data.traps`.  The meshes
are flat by design: a trap is a floor mechanism, not a statue.
``models.build_model`` caches each finished mesh per trap key, so the game,
the 26-floor spectator and the item viewer all render the very same models at
no extra build cost.
"""

from __future__ import annotations

import math

from game.data.traps import TRAP_TYPES
from game.render3d.geometry import (
    Color, Face, Mesh, box, cone, cylinder, mix, octahedron, ring, shade, sphere,
    wedge,
)

# ---------------------------------------------------------------------------
# Shared frame: flat plate, bevelled rails, recessed bed and rivets
# ---------------------------------------------------------------------------
OUTER = 0.56
FRAME_TOP = 0.026
EMBLEM_Z = 0.044


def _bevel_rail(w: float, d: float, h: float, color: Color, z0: float) -> Mesh:
    """A single editable trapezoidal rail with a sloped outside profile."""
    x, y = w/2, d/2
    inset = min(0.010, x*0.30, y*0.30)
    vertices=[(-x,-y,z0),(x,-y,z0),(x,y,z0),(-x,y,z0),
              (-x+inset,-y+inset,z0+h),(x-inset,-y+inset,z0+h),
              (x-inset,y-inset,z0+h),(-x+inset,y-inset,z0+h)]
    faces=[Face((4,5,6,7),shade(color,1.18))]
    for i,tone in enumerate((0.96,1.03,0.85,0.80)):
        j=(i+1)%4
        faces.append(Face((i,j,4+j,4+i),shade(color,tone)))
    return Mesh(vertices,faces)


def _frame_mesh(frame: Color) -> Mesh:
    # The per-trap frame keeps its exact wiki colour; the raised rails,
    # rivets and lip use the common forged-iron range (#2B2D30..#4A4E54).
    steel = (74, 78, 84)
    dark = shade(frame, 0.55)
    accent = mix(frame, steel, 0.72)
    mesh = Mesh()
    # Bottom slab and recessed inner bed.
    mesh.add(box(OUTER, OUTER, FRAME_TOP, frame, z0=0.002))
    mesh.add(box(0.455, 0.455, 0.018, dark, z0=0.026))
    # Four bevelled rails, slightly proud of the slab.
    rail = 0.058
    span = OUTER - rail
    mesh.add(_bevel_rail(OUTER, rail, 0.034, accent, z0=0.024), offset=(0.0, span / 2, 0.0))
    mesh.add(_bevel_rail(OUTER, rail, 0.034, accent, z0=0.024), offset=(0.0, -span / 2, 0.0))
    mesh.add(_bevel_rail(rail, span, 0.034, accent, z0=0.024), offset=(span / 2, 0.0, 0.0))
    mesh.add(_bevel_rail(rail, span, 0.034, accent, z0=0.024), offset=(-span / 2, 0.0, 0.0))
    # Corner rivets and a thin steel lip.
    for sx in (-1, 1):
        for sy in (-1, 1):
            mesh.add(cylinder(0.016, 0.012, steel, segments=8, z0=0.055),
                     offset=(sx * 0.235, sy * 0.235, 0.0))
    mesh.add(ring(0.226, 0.008, steel, segments=18, z0=0.0441))
    return mesh


def _bar(mesh: Mesh, color: Color, length: float, width: float, angle: float,
         x: float = 0.0, y: float = 0.0, z: float = EMBLEM_Z,
         height: float = 0.018) -> None:
    mesh.add(box(length, width, height, color, z0=z).rotated_z(angle),
             offset=(x, y, 0.0))


def _dot(mesh: Mesh, color: Color, radius: float, x: float, y: float,
         z: float = EMBLEM_Z, height: float = 0.026) -> None:
    mesh.add(sphere(radius, radius, height, color, segments=8, rings=4, z0=z),
             offset=(x, y, 0.0))


# ---------------------------------------------------------------------------
# Elemental traps
# ---------------------------------------------------------------------------
def _burning(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(cylinder(0.155, 0.012, shade(p[1], 0.45), segments=16, z0=EMBLEM_Z))
    for angle in (0.0, 2.1, 4.2):
        mesh.add(wedge(0.18, 0.075, 0.070, p[0], z0=EMBLEM_Z + 0.004)
                 .rotated_z(angle), offset=(math.cos(angle) * 0.035,
                                            math.sin(angle) * 0.035, 0.0))
    mesh.add(wedge(0.105, 0.055, 0.105, p[1], z0=EMBLEM_Z + 0.006))
    _dot(mesh, p[0], 0.022, 0.0, 0.0, EMBLEM_Z + 0.095, 0.030)


def _blazing(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(cylinder(0.175, 0.012, shade(p[2], 0.40), segments=18, z0=EMBLEM_Z))
    for index, angle in enumerate((0.0, 1.25, 2.5, 3.75, 5.0)):
        mesh.add(wedge(0.20, 0.080, 0.090 + (index % 2) * 0.020,
                       p[index % 2], z0=EMBLEM_Z + 0.004).rotated_z(angle),
                 offset=(math.cos(angle) * 0.030, math.sin(angle) * 0.030, 0.0))
    mesh.add(cone(0.070, 0.135, p[1], segments=7, z0=EMBLEM_Z + 0.002))
    mesh.add(cone(0.040, 0.095, p[2], segments=6, z0=EMBLEM_Z + 0.014))
    _dot(mesh, p[0], 0.020, 0.0, 0.0, EMBLEM_Z + 0.120, 0.026)


def _chilling(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.175, 0.012, shade(p[1], 0.60), segments=18, z0=EMBLEM_Z))
    for angle in (0.0, math.pi / 3, -math.pi / 3):
        _bar(mesh, p[0], 0.34, 0.024, angle, z=EMBLEM_Z + 0.004)
    mesh.add(octahedron(0.045, p[1], z0=EMBLEM_Z + 0.004))
    for angle in (0.6, 2.7, 4.8):
        mesh.add(octahedron(0.030, p[0], z0=EMBLEM_Z + 0.006),
                 offset=(math.cos(angle) * 0.135, math.sin(angle) * 0.135, 0.0))


def _frost(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(cylinder(0.175, 0.012, shade(p[0], 0.42), segments=16, z0=EMBLEM_Z))
    for angle in (0.0, math.pi / 2, math.pi / 4, -math.pi / 4):
        _bar(mesh, shade(p[0], 0.82), 0.33, 0.020, angle,
             z=EMBLEM_Z + 0.004, height=0.016)
    crystals = ((0.0, 0.0, 0.060, 0.052), (0.12, 0.06, 0.042, 0.034),
                (-0.11, 0.07, 0.038, 0.030), (0.05, -0.12, 0.045, 0.032),
                (-0.08, -0.10, 0.034, 0.026))
    for x, y, size, height in crystals:
        mesh.add(octahedron(size, p[1], z0=EMBLEM_Z + 0.004),
                 offset=(x, y, 0.0))
        mesh.add(cone(size * 0.40, height, p[0], segments=5,
                      z0=EMBLEM_Z + 0.010), offset=(x, y, 0.0))


def _shocking(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.165, 0.012, shade(p[0], 0.55), segments=16, z0=EMBLEM_Z))
    _bar(mesh, p[0], 0.15, 0.026, 0.60, x=-0.075, y=0.052,
         z=EMBLEM_Z + 0.008, height=0.022)
    _bar(mesh, p[1], 0.15, 0.026, -0.60, x=0.010, y=0.0,
         z=EMBLEM_Z + 0.010, height=0.024)
    _bar(mesh, p[0], 0.15, 0.026, 0.60, x=0.095, y=-0.052,
         z=EMBLEM_Z + 0.008, height=0.022)
    _dot(mesh, p[1], 0.030, 0.145, -0.070, EMBLEM_Z + 0.012, 0.034)
    _dot(mesh, p[0], 0.026, -0.145, 0.070, EMBLEM_Z + 0.010, 0.030)


def _storm(mesh: Mesh, p: tuple[Color, ...]) -> None:
    cloud = mix(shade(p[0], 0.55), p[1], 0.30)
    for x, y, radius in ((-0.075, 0.085, 0.052), (0.035, 0.105, 0.060),
                         (0.115, 0.070, 0.040)):
        _dot(mesh, cloud, radius, x, y, EMBLEM_Z + 0.010, 0.024)
    _bar(mesh, p[0], 0.14, 0.024, 0.55, x=-0.055, y=-0.010,
         z=EMBLEM_Z + 0.012, height=0.020)
    _bar(mesh, p[1], 0.14, 0.024, -0.55, x=0.030, y=-0.035,
         z=EMBLEM_Z + 0.014, height=0.022)
    _bar(mesh, p[2], 0.14, 0.024, 0.55, x=0.110, y=-0.060,
         z=EMBLEM_Z + 0.012, height=0.020)
    mesh.add(ring(0.180, 0.010, shade(p[0], 0.58), segments=18, z0=EMBLEM_Z))


# ---------------------------------------------------------------------------
# Gas traps
# ---------------------------------------------------------------------------
def _confusion_gas(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.165, 0.014, p[0], segments=18, z0=EMBLEM_Z))
    mesh.add(ring(0.112, 0.012, p[1], segments=14, z0=EMBLEM_Z + 0.002))
    mesh.add(ring(0.062, 0.010, p[0], segments=10, z0=EMBLEM_Z + 0.004))
    _dot(mesh, p[1], 0.030, 0.065, 0.0, EMBLEM_Z + 0.006, 0.024)
    for angle in (0.4, 2.5, 4.6):
        _bar(mesh, p[0], 0.11, 0.016, angle,
             x=math.cos(angle) * 0.085, y=math.sin(angle) * 0.085,
             z=EMBLEM_Z + 0.008, height=0.018)


def _toxic_gas(mesh: Mesh, p: tuple[Color, ...]) -> None:
    for y in (-0.10, 0.0, 0.10):
        _bar(mesh, shade(p[0], 0.52), 0.35, 0.035, 0.0, y=y,
             z=EMBLEM_Z + 0.006, height=0.020)
    mesh.add(cylinder(0.060, 0.028, shade(p[0], 0.44), segments=8,
                      z0=EMBLEM_Z + 0.020))
    for x, y, radius in ((0.0, 0.0, 0.050), (0.10, 0.07, 0.032),
                         (-0.11, 0.03, 0.028), (0.03, -0.10, 0.026)):
        _dot(mesh, p[0] if radius > 0.03 else p[1], radius, x, y,
             EMBLEM_Z + 0.022, radius * 0.62)
    mesh.add(ring(0.180, 0.010, shade(p[1], 0.62), segments=18, z0=EMBLEM_Z))


def _corrosive_gas(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(cylinder(0.160, 0.014, shine(p[0]), segments=18, z0=EMBLEM_Z))
    mesh.add(ring(0.170, 0.012, p[2], segments=18, z0=EMBLEM_Z + 0.004))
    for x, y, radius in ((0.0, 0.0, 0.045), (0.10, 0.06, 0.026),
                         (-0.09, 0.08, 0.022), (0.02, -0.11, 0.020)):
        _dot(mesh, p[1], radius, x, y, EMBLEM_Z + 0.008, radius * 0.55)
    _bar(mesh, p[2], 0.15, 0.018, 0.5, x=0.10, y=-0.09,
         z=EMBLEM_Z + 0.010, height=0.032)
    _bar(mesh, p[2], 0.12, 0.018, -0.7, x=-0.12, y=-0.04,
         z=EMBLEM_Z + 0.010, height=0.028)


def shine(color: Color) -> Color:
    """A slightly brighter wet/glowing version of a palette colour."""
    return mix(color, (255, 255, 255), 0.18)


# ---------------------------------------------------------------------------
# Alarm / summoning traps
# ---------------------------------------------------------------------------
def _flock(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.175, 0.010, p[1], segments=18, z0=EMBLEM_Z))
    for x, y, radius, color in ((-0.065, 0.035, 0.070, p[0]),
                                (0.060, 0.050, 0.060, p[2]),
                                (0.000, -0.075, 0.055, p[0])):
        _dot(mesh, color, radius, x, y, EMBLEM_Z + 0.006, radius * 0.50)
    _dot(mesh, p[1], 0.030, -0.160, 0.105, EMBLEM_Z + 0.014, 0.026)
    for sx in (-1, 1):
        mesh.add(cone(0.012, 0.045, p[1], segments=4, z0=EMBLEM_Z + 0.020)
                 .rotated_z(sx * 0.8), offset=(-0.160 + sx * 0.024, 0.115, 0.0))


def _alarm(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.178, 0.014, p[2], segments=18, z0=EMBLEM_Z))
    mesh.add(cone(0.105, 0.095, p[0], segments=10, z0=EMBLEM_Z + 0.006))
    mesh.add(cylinder(0.026, 0.016, p[1], segments=7, z0=EMBLEM_Z + 0.096))
    _dot(mesh, p[2], 0.030, 0.0, 0.0, EMBLEM_Z + 0.006, 0.026)
    for sign in (-1, 1):
        _bar(mesh, p[1], 0.10, 0.016, sign * 0.55,
             x=sign * 0.145, y=0.085, z=EMBLEM_Z + 0.010, height=0.018)


def _guardian(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(box(0.170, 0.060, 0.090, p[0], z0=EMBLEM_Z))
    mesh.add(wedge(0.170, 0.060, 0.070, p[0], z0=EMBLEM_Z)
             .rotated_z(math.pi), offset=(0.0, -0.060, 0.0))
    mesh.add(ring(0.145, 0.012, p[2], segments=16, z0=EMBLEM_Z))
    _dot(mesh, p[1], 0.032, 0.0, 0.020, EMBLEM_Z + 0.012, 0.026)
    for sign in (-1, 1):
        _bar(mesh, p[1], 0.11, 0.014, sign * 0.9,
             x=sign * 0.115, y=-0.020, z=EMBLEM_Z + 0.006, height=0.016)


def _summoning(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.012, p[0], segments=18, z0=EMBLEM_Z))
    for index in range(5):
        _bar(mesh, p[1], 0.29, 0.016, index * (math.tau / 5) + 0.3,
             z=EMBLEM_Z + 0.006, height=0.018)
    mesh.add(octahedron(0.040, p[0], z0=EMBLEM_Z + 0.010))
    for index in range(5):
        angle = math.tau * index / 5 - math.pi / 2
        x, y = math.cos(angle) * 0.155, math.sin(angle) * 0.155
        mesh.add(cylinder(0.012, 0.030, p[1], segments=5,
                          z0=EMBLEM_Z + 0.006), offset=(x, y, 0.0))
        _dot(mesh, p[0], 0.010, x, y, EMBLEM_Z + 0.034, 0.014)


def _distortion(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.170, 0.010, shade(p[1], 0.65), segments=18, z0=EMBLEM_Z))
    _bar(mesh, p[0], 0.24, 0.020, 0.35, x=-0.050, y=0.045,
         z=EMBLEM_Z + 0.006, height=0.022)
    _bar(mesh, p[1], 0.20, 0.020, -0.55, x=0.070, y=-0.020,
         z=EMBLEM_Z + 0.010, height=0.026)
    _bar(mesh, p[2], 0.30, 0.016, 1.20, x=0.0, y=-0.090,
         z=EMBLEM_Z + 0.006, height=0.018)
    _dot(mesh, p[1], 0.026, 0.030, 0.070, EMBLEM_Z + 0.018, 0.030)
    _dot(mesh, p[0], 0.018, -0.110, -0.100, EMBLEM_Z + 0.010, 0.022)


# ---------------------------------------------------------------------------
# Teleportation traps
# ---------------------------------------------------------------------------
def _disarming(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.170, 0.012, shade(p[1], 0.68), segments=18, z0=EMBLEM_Z))
    _bar(mesh, p[0], 0.31, 0.024, 0.65, z=EMBLEM_Z + 0.008, height=0.020)
    _bar(mesh, p[1], 0.31, 0.024, -0.65, z=EMBLEM_Z + 0.012, height=0.024)
    _dot(mesh, p[0], 0.030, 0.0, 0.0, EMBLEM_Z + 0.012, 0.026)
    for sign in (-1, 1):
        _bar(mesh, p[1], 0.12, 0.032, 0.0, x=sign * 0.135, y=0.100,
             z=EMBLEM_Z + 0.010, height=0.026)
    _bar(mesh, p[0], 0.26, 0.030, 0.0, y=0.100, z=EMBLEM_Z + 0.010,
         height=0.026)


def _teleportation(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.014, p[0], segments=20, z0=EMBLEM_Z))
    mesh.add(ring(0.125, 0.012, p[1], segments=16, z0=EMBLEM_Z + 0.002))
    mesh.add(ring(0.070, 0.010, p[0], segments=12, z0=EMBLEM_Z + 0.004))
    mesh.add(octahedron(0.040, shine(p[1]), z0=EMBLEM_Z + 0.006))
    for sign in (-1, 1):
        _bar(mesh, p[1], 0.12, 0.014, sign * 1.1,
             x=sign * 0.120, y=0.0, z=EMBLEM_Z + 0.008, height=0.018)


def _warping(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.185, 0.014, p[0], segments=20, z0=EMBLEM_Z)
             .rotated_x(0.18))
    mesh.add(ring(0.130, 0.012, p[1], segments=16, z0=EMBLEM_Z + 0.010)
             .rotated_x(-0.22))
    mesh.add(ring(0.075, 0.010, p[2], segments=12, z0=EMBLEM_Z + 0.018))
    _dot(mesh, p[2], 0.025, 0.0, 0.0, EMBLEM_Z + 0.022, 0.028)
    for angle in (0.4, 2.5, 4.6):
        _bar(mesh, p[1], 0.10, 0.014, angle,
             x=math.cos(angle) * 0.095, y=math.sin(angle) * 0.095,
             z=EMBLEM_Z + 0.012, height=0.016)


# ---------------------------------------------------------------------------
# Mechanical traps
# ---------------------------------------------------------------------------
def _gripping(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.014, p[1], segments=18, z0=EMBLEM_Z))
    for index in range(4):
        angle = math.tau * index / 4 + 0.4
        wedge_mesh = wedge(0.17, 0.060, 0.085, p[0], z0=EMBLEM_Z + 0.004)
        mesh.add(wedge_mesh.rotated_z(angle + math.pi),
                 offset=(math.cos(angle) * 0.055, math.sin(angle) * 0.055, 0.0))
        _bar(mesh, p[2], 0.08, 0.014, angle + math.pi / 2,
             x=math.cos(angle) * 0.150, y=math.sin(angle) * 0.150,
             z=EMBLEM_Z + 0.012, height=0.018)
    _dot(mesh, p[2], 0.030, 0.0, 0.0, EMBLEM_Z + 0.006, 0.024)


def _flashing(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.175, 0.014, p[2], segments=18, z0=EMBLEM_Z))
    mesh.add(cylinder(0.062, 0.016, p[0], segments=10, z0=EMBLEM_Z + 0.006))
    for index in range(8):
        angle = math.tau * index / 8
        _bar(mesh, p[1] if index % 2 else p[0], 0.090, 0.015, angle,
             x=math.cos(angle) * 0.105, y=math.sin(angle) * 0.105,
             z=EMBLEM_Z + 0.004, height=0.016)
    mesh.add(ring(0.108, 0.008, p[2], segments=14, z0=EMBLEM_Z + 0.004))


def _gateway(mesh: Mesh, p: tuple[Color, ...]) -> None:
    # Gilt arch and rim use the palette's own gold (#FACC15), not an
    # off-palette approximation.
    for sign in (-1, 1):
        mesh.add(box(0.055, 0.070, 0.110, p[0], z0=EMBLEM_Z),
                 offset=(sign * 0.145, 0.0, 0.0))
    mesh.add(box(0.345, 0.070, 0.040, p[0], z0=EMBLEM_Z + 0.108))
    mesh.add(box(0.235, 0.012, 0.100, p[2], z0=EMBLEM_Z + 0.006))
    mesh.add(ring(0.095, 0.010, p[0], segments=14, z0=EMBLEM_Z + 0.010))
    _dot(mesh, p[1], 0.022, 0.0, 0.0, EMBLEM_Z + 0.014, 0.030)
    mesh.add(ring(0.225, 0.008, p[0], segments=16, z0=EMBLEM_Z + 0.002))


# ---------------------------------------------------------------------------
# Aimed / projectile / lethal traps
# ---------------------------------------------------------------------------
def _worn_dart(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.172, 0.010, shade(p[2], 0.70), segments=16, z0=EMBLEM_Z))
    _bar(mesh, p[1], 0.30, 0.026, 0.0, z=EMBLEM_Z + 0.006, height=0.018)
    mesh.add(cone(0.040, 0.095, p[0], segments=6, z0=EMBLEM_Z + 0.004)
             .rotated_x(-math.pi / 2), offset=(0.185, 0.0, 0.012))
    for sign in (-1, 1):
        mesh.add(wedge(0.080, 0.030, 0.060, p[2], z0=EMBLEM_Z + 0.004)
                 .rotated_z(sign * 0.6), offset=(-0.135, sign * 0.025, 0.0))
    _dot(mesh, p[0], 0.018, 0.115, 0.0, EMBLEM_Z + 0.010, 0.022)


def _poison_dart(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.172, 0.010, shade(p[0], 0.55), segments=16, z0=EMBLEM_Z))
    _bar(mesh, shade(p[0], 0.70), 0.30, 0.026, 0.0,
         z=EMBLEM_Z + 0.006, height=0.018)
    mesh.add(cone(0.042, 0.100, p[1], segments=6, z0=EMBLEM_Z + 0.004)
             .rotated_x(-math.pi / 2), offset=(0.185, 0.0, 0.012))
    for sign in (-1, 1):
        mesh.add(wedge(0.080, 0.030, 0.060, p[0], z0=EMBLEM_Z + 0.004)
                 .rotated_z(sign * 0.6), offset=(-0.135, sign * 0.025, 0.0))
    _dot(mesh, p[1], 0.022, 0.205, 0.020, EMBLEM_Z + 0.006, 0.026)
    _dot(mesh, shade(p[1], 0.65), 0.014, 0.205, 0.065, EMBLEM_Z + 0.006, 0.020)


def _disintegration(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.178, 0.012, shade(p[2], 0.70), segments=18, z0=EMBLEM_Z))
    for sign in (-1, 1):
        mesh.add(wedge(0.22, 0.060, 0.070, p[0], z0=EMBLEM_Z + 0.004)
                 .rotated_z(sign * 0.55), offset=(sign * 0.070, 0.0, 0.0))
    mesh.add(cylinder(0.055, 0.018, shine(p[1]), segments=10,
                      z0=EMBLEM_Z + 0.010))
    mesh.add(ring(0.105, 0.010, p[2], segments=14, z0=EMBLEM_Z + 0.006))
    _dot(mesh, p[1], 0.022, 0.0, 0.0, EMBLEM_Z + 0.024, 0.032)


def _grim(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.014, p[2], segments=18, z0=EMBLEM_Z))
    _dot(mesh, p[1], 0.072, -0.045, 0.010, EMBLEM_Z + 0.008, 0.050)
    mesh.add(box(0.115, 0.050, 0.050, p[1], z0=EMBLEM_Z + 0.006),
             offset=(-0.045, -0.045, 0.0))
    for sign in (-1, 1):
        _dot(mesh, p[2], 0.020, -0.045 + sign * 0.030, -0.015,
             EMBLEM_Z + 0.030, 0.022)
    mesh.add(box(0.028, 0.020, 0.020, p[2], z0=EMBLEM_Z + 0.006),
             offset=(-0.045, -0.075, 0.0))
    _bar(mesh, p[0], 0.35, 0.026, 0.60, x=0.100, y=-0.065,
         z=EMBLEM_Z + 0.010, height=0.024)
    mesh.add(cone(0.055, 0.085, p[0], segments=5, z0=EMBLEM_Z + 0.006)
             .rotated_z(1.2), offset=(0.200, -0.115, 0.0))


# ---------------------------------------------------------------------------
# Other traps
# ---------------------------------------------------------------------------
def _explosive(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.014, p[2], segments=20, z0=EMBLEM_Z))
    _dot(mesh, p[0], 0.070, 0.0, 0.0, EMBLEM_Z + 0.004, 0.070)
    mesh.add(ring(0.088, 0.010, p[1], segments=14, z0=EMBLEM_Z + 0.032))
    for index in range(8):
        angle = math.tau * index / 8
        mesh.add(box(0.055, 0.014, 0.018, p[1], z0=EMBLEM_Z + 0.010)
                 .rotated_z(angle),
                 offset=(math.cos(angle) * 0.130, math.sin(angle) * 0.130, 0.0))
        _dot(mesh, p[1] if index % 2 else p[2], 0.014,
             math.cos(angle) * 0.165, math.sin(angle) * 0.165,
             EMBLEM_Z + 0.012, 0.018)


def _geyser(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.014, shade(p[1], 0.70), segments=18, z0=EMBLEM_Z))
    mesh.add(cylinder(0.060, 0.024, shade(p[1], 0.55), segments=9,
                      z0=EMBLEM_Z + 0.006))
    for radius in (0.090, 0.135, 0.180):
        mesh.add(ring(radius, 0.012, p[0] if radius < 0.18 else p[1],
                      segments=16, z0=EMBLEM_Z + 0.010))
    _dot(mesh, p[2], 0.040, 0.0, 0.0, EMBLEM_Z + 0.028, 0.040)
    for angle in (0.5, 2.5, 4.5):
        _dot(mesh, p[2], 0.018, math.cos(angle) * 0.145,
             math.sin(angle) * 0.145, EMBLEM_Z + 0.014, 0.022)


def _ooze(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(cylinder(0.180, 0.012, shade(p[1], 0.48), segments=18,
                      z0=EMBLEM_Z))
    for x, y, radius, color in ((0.0, 0.0, 0.075, p[0]),
                                (0.100, 0.060, 0.045, p[2]),
                                (-0.105, 0.040, 0.038, p[1]),
                                (0.020, -0.115, 0.034, p[0])):
        _dot(mesh, color, radius, x, y, EMBLEM_Z + 0.006, radius * 0.40)
    for x, y in ((0.115, -0.060), (-0.055, -0.130), (0.045, 0.130)):
        _dot(mesh, p[2], 0.016, x, y, EMBLEM_Z + 0.014, 0.030)


def _pitfall(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(box(0.360, 0.360, 0.012, p[0], z0=EMBLEM_Z))
    for sign in (-1, 1):
        _bar(mesh, p[1], 0.340, 0.040, 0.0, y=sign * 0.190,
             z=EMBLEM_Z + 0.010, height=0.026)
        _bar(mesh, p[1], 0.340, 0.040, math.pi / 2, x=sign * 0.190,
             z=EMBLEM_Z + 0.010, height=0.026)
    for index, angle in enumerate((0.35, -0.45, 1.15)):
        _bar(mesh, shade(p[1], 0.72), 0.18, 0.030, angle,
             x=(index - 1) * 0.075, y=(index % 2) * 0.055 - 0.020,
             z=EMBLEM_Z + 0.014, height=0.020)
    mesh.add(box(0.145, 0.020, 0.014, shade(p[1], 1.20),
                 z0=EMBLEM_Z + 0.016), offset=(0.0, -0.130, 0.0))


def _rockfall(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.012, shade(p[1], 0.72), segments=18, z0=EMBLEM_Z))
    for x, y, radius, color in ((-0.060, 0.045, 0.070, p[0]),
                                (0.080, 0.060, 0.050, p[1]),
                                (0.010, -0.100, 0.040, p[2])):
        _dot(mesh, color, radius, x, y, EMBLEM_Z + 0.006, radius * 0.52)
    _bar(mesh, shade(p[1], 0.55), 0.20, 0.014, 0.7, x=0.025, y=0.020,
         z=EMBLEM_Z + 0.020, height=0.016)
    _bar(mesh, shade(p[1], 0.55), 0.14, 0.012, -0.8, x=-0.090, y=-0.080,
         z=EMBLEM_Z + 0.018, height=0.014)


def _cursing(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.180, 0.014, p[2], segments=18, z0=EMBLEM_Z))
    mesh.add(ring(0.120, 0.010, p[1], segments=14, z0=EMBLEM_Z + 0.002))
    for index in range(4):
        angle = math.tau * index / 4 + 0.4
        mesh.add(cone(0.026, 0.085, p[0], segments=5,
                      z0=EMBLEM_Z + 0.006).rotated_z(angle),
                 offset=(math.cos(angle) * 0.145, math.sin(angle) * 0.145, 0.0))
    for angle in (0.0, 1.05, 2.10):
        _bar(mesh, p[1], 0.15, 0.014, angle, z=EMBLEM_Z + 0.010,
             height=0.018)
    _dot(mesh, p[2], 0.026, 0.0, 0.0, EMBLEM_Z + 0.012, 0.030)


def _weakening(mesh: Mesh, p: tuple[Color, ...]) -> None:
    mesh.add(ring(0.175, 0.012, shade(p[0], 0.55), segments=18, z0=EMBLEM_Z))
    _bar(mesh, p[1], 0.19, 0.024, 0.42, x=-0.055, y=0.045,
         z=EMBLEM_Z + 0.006, height=0.020)
    _bar(mesh, p[1], 0.19, 0.024, -0.42, x=0.055, y=0.045,
         z=EMBLEM_Z + 0.006, height=0.020)
    _bar(mesh, p[0], 0.22, 0.020, math.pi / 2, y=-0.050,
         z=EMBLEM_Z + 0.010, height=0.022)
    _bar(mesh, shade(p[0], 0.62), 0.12, 0.014, 0.0, y=-0.165,
         z=EMBLEM_Z + 0.010, height=0.016)
    _dot(mesh, p[1], 0.018, 0.0, -0.190, EMBLEM_Z + 0.010, 0.022)


# ---------------------------------------------------------------------------
# Legacy boss spike (Tengu) — deliberately outside the 31-floor table
# ---------------------------------------------------------------------------
def _build_legacy(_color: Color | None = None,
                  _accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(_frame_mesh((46, 42, 41)))
    for index in range(4):
        angle = math.tau * index / 4 + 0.35
        mesh.add(cone(0.038, 0.120, (198, 202, 208), segments=5,
                      z0=EMBLEM_Z + 0.004),
                 offset=(math.cos(angle) * 0.085, math.sin(angle) * 0.085, 0.0))
    mesh.add(cone(0.046, 0.140, (220, 224, 230), segments=6,
                  z0=EMBLEM_Z + 0.004))
    return mesh


_EMBLEMS = {
    "burning": _burning,
    "blazing": _blazing,
    "chilling": _chilling,
    "frost": _frost,
    "shocking": _shocking,
    "storm": _storm,
    "confusion_gas": _confusion_gas,
    "toxic_gas": _toxic_gas,
    "corrosive_gas": _corrosive_gas,
    "flock": _flock,
    "alarm": _alarm,
    "guardian": _guardian,
    "summoning": _summoning,
    "distortion": _distortion,
    "disarming": _disarming,
    "teleportation": _teleportation,
    "warping": _warping,
    "gripping": _gripping,
    "flashing": _flashing,
    "gateway": _gateway,
    "worn_dart": _worn_dart,
    "poison_dart": _poison_dart,
    "disintegration": _disintegration,
    "grim": _grim,
    "explosive": _explosive,
    "geyser": _geyser,
    "ooze": _ooze,
    "pitfall": _pitfall,
    "rockfall": _rockfall,
    "cursing": _cursing,
    "weakening": _weakening,
}


def _make_builder(key: str, frame: Color, palette: tuple[Color, ...]):
    emblem = _EMBLEMS[key]

    def build(_color: Color | None = None, _accent: Color | None = None) -> Mesh:
        mesh = Mesh()
        mesh.add(_frame_mesh(frame))
        emblem(mesh, palette)
        return mesh

    return build


TRAP_BUILDERS = {
    key: _make_builder(key, data.frame, data.palette)
    for key, data in TRAP_TYPES.items()
}
TRAP_BUILDERS["spike"] = _build_legacy

#: The forged frame comes first in every trap mesh: the renderer tints exactly
#: these faces with the stone or metal of the region.
FRAME_FACES = len(_frame_mesh((60, 60, 60)).faces)


def build_sheep(color: Color | None = None, _accent: Color | None = None) -> Mesh:
    """The woolly guest of a flock trap, looking along -y."""
    wool, face = color or (236, 230, 216), (58, 48, 44)
    mesh = Mesh()
    for x in (-0.11, 0.11):
        for y in (-0.16, 0.17):
            mesh.add(box(0.06, 0.06, 0.20, face), offset=(x, y, 0.0))
    mesh.add(sphere(0.25, 0.32, 0.21, wool, segments=9, rings=6, z0=0.14))
    for x, y, z, r in ((-0.12, -0.10, 0.36, 0.11), (0.12, -0.04, 0.38, 0.11),
                       (0.0, 0.12, 0.38, 0.13), (0.0, -0.18, 0.40, 0.10)):
        mesh.add(sphere(r, r, r * 0.8, shade(wool, 1.05), segments=7, rings=4, z0=z),
                 offset=(x, y, 0.0))
    mesh.add(box(0.15, 0.17, 0.17, face, z0=0.38), offset=(0.0, -0.36, 0.0))
    mesh.add(sphere(0.085, 0.07, 0.05, wool, segments=7, rings=4, z0=0.52),
             offset=(0.0, -0.32, 0.0))
    for side in (-1, 1):
        mesh.add(box(0.09, 0.04, 0.045, shade(face, 1.25), z0=0.48),
                 offset=(side * 0.11, -0.32, 0.0))
        mesh.add(box(0.028, 0.012, 0.030, (240, 238, 230), z0=0.485),
                 offset=(side * 0.045, -0.448, 0.0))
    return mesh
