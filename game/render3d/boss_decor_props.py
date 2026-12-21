"""Boss- és mini-boss-termi díszítőelemek voxel 3D modelljei (SPD 3.3.8).

Ez a modul KIZÁRÓLAG olyan új díszítőelemeket tartalmaz, amelyek a Shattered
Pixel Dungeon 3.3.8 boss-szintjein (5., 10., 15., 20., 25. és 26. szint)
vannak jelen, de a Shattered Baldurs' Dungeonból hiányoznak.  Minden elemből
három különböző példány készül (``v1``, ``v2``, ``v3``), hogy a felhasználó
kiválaszthassa a véglegest.

A meglévő modellfájlok (``models.py``, ``decor_props.py``, ``trap_models.py``,
``creature_models.py``, ...) érintetlenek: ez egy önálló új modul, és a
renderer sem hivatkozik még ezekre a kulcsokra.

A modellek a játék voxel 3D stílusát követik:
  * egy csempe = 1.0 egység, a tárgyak z = 0-ról indulnak,
  * a ``geometry`` primitívek (box, cylinder, cone, sphere, ring, wedge,
    octahedron) adják a tagolt, sok lapos felépítést,
  * a lángok, izzó részek ``glow`` értéket kapnak.

Minden példány legalább 200 face-ből áll; a
``helper/boss_decor_props_catalog.py`` ellenőrzi és számolja őket.
"""

from __future__ import annotations

import math

from game.render3d.geometry import (
    Color, Face, Mesh, box, cone, cylinder, octahedron, ring, shade, sphere, wedge,
)

# ---------------------------------------------------------------------------
# Anyagok
# ---------------------------------------------------------------------------
_IRON = (88, 90, 96)
_IRON_DARK = (56, 58, 64)
_IRON_LIGHT = (132, 134, 142)
_BRASS = (178, 144, 72)
_BRASS_DARK = (122, 96, 48)
_STONE = (132, 126, 114)
_STONE_DARK = (84, 80, 72)
_STONE_LIGHT = (162, 156, 142)
_STONE_COLD = (112, 118, 128)
_STONE_COLD_DARK = (70, 76, 86)
_WOOD = (112, 82, 48)
_WOOD_DARK = (76, 54, 32)
_WOOD_PALE = (152, 118, 72)
_HOOP_RUST = (132, 88, 54)
_BONE = (224, 216, 198)
_BONE_DARK = (150, 140, 122)
_WAX = (226, 212, 176)
_WAX_DARK = (176, 160, 126)
_FLAME_OUT = (236, 104, 34)
_FLAME_MID = (255, 158, 48)
_FLAME_IN = (255, 222, 112)
_OOZE = (74, 118, 66)
_OOZE_DARK = (40, 62, 42)
_OOZE_LIGHT = (128, 178, 96)
_OOZE_GLOW = (156, 226, 112)
_SLIME_EGG = (176, 206, 118)
_WATER = (98, 170, 190)
_WATER_DARK = (60, 104, 112)
_SPARK = (150, 232, 255)
_SPARK_DIM = (92, 150, 176)
_RUNE = (170, 120, 220)
_RUNE_GLOW = (206, 150, 255)
_FLESH = (150, 74, 78)
_FLESH_DARK = (96, 44, 52)
_FLESH_LIGHT = (196, 118, 112)
_MAW = (52, 20, 28)
_EYE_WHITE = (236, 226, 196)
_EYE_IRIS = (190, 60, 70)
_EYE_PUPIL = (24, 18, 22)
_CROWN_GOLD = (214, 176, 84)


def _glow(mesh: Mesh, amount: float = 0.55) -> Mesh:
    """Return the same geometry with every face marked as glowing."""
    return Mesh(list(mesh.vertices),
                [Face(f.indices, f.color, max(f.glow, amount)) for f in mesh.faces])


# ---------------------------------------------------------------------------
# Közös részletek
# ---------------------------------------------------------------------------

def _flame(mesh: Mesh, x: float, y: float, z: float, scale: float = 1.0) -> None:
    """Háromrétegű lángnyelv (külső, középső, belső mag), mind izzó."""
    mesh.add(_glow(cone(0.055 * scale, 0.16 * scale, _FLAME_OUT, segments=6, z0=0.0), 0.55),
             offset=(x, y, z))
    mesh.add(_glow(cone(0.038 * scale, 0.12 * scale, _FLAME_MID, segments=6, z0=0.01 * scale), 0.70),
             offset=(x, y, z))
    mesh.add(_glow(cone(0.022 * scale, 0.08 * scale, _FLAME_IN, segments=5, z0=0.02 * scale), 0.85),
             offset=(x, y, z))


def _candle(mesh: Mesh, x: float, y: float, z: float, height: float,
            radius: float = 0.032, color: Color = _WAX) -> None:
    """Egy viaszgyertya (8 oldalú henger) lánggal a tetején."""
    mesh.add(cylinder(radius, height, color, segments=8, z0=0.0), offset=(x, y, z))
    _flame(mesh, x, y, z + height, scale=0.85)


def _bolt(mesh: Mesh, x: float, y: float, z: float, radius: float = 0.025,
          height: float = 0.02, color: Color = _IRON_LIGHT) -> None:
    """Egy szegecs / csavarfej (6 oldalú rövid henger)."""
    mesh.add(cylinder(radius, height, color, segments=6, z0=0.0), offset=(x, y, z))


def _chain(mesh: Mesh, x: float, y: float, z_top: float, z_bottom: float,
           radius: float = 0.040, width: float = 0.014,
           color: Color = _IRON_DARK) -> None:
    """Függőleges lánc egymásba akadó, váltakozó irányú szemekkel."""
    span = max(0.0, (z_top - z_bottom) - 2.0 * radius)
    count = max(2, int(round(span / (radius * 1.4))) + 1)
    step = span / (count - 1)
    for index in range(count):
        link = ring(radius, width, color, segments=8, z0=0.0).rotated_x(math.pi / 2)
        if index % 2:
            link = link.rotated_z(math.pi / 2)
        mesh.add(link, offset=(x, y, z_top - radius - index * step))


def _tentacle(mesh: Mesh, x: float, y: float, z: float, height: float,
              radius: float, color: Color, tilt_x: float = 0.0,
              tilt_y: float = 0.0, segments: int = 6) -> None:
    """Kúp alakú csáp: a tövénél (origó) megdöntve, majd a helyére tolva."""
    piece = cone(radius, height, color, segments=segments, z0=0.0)
    if tilt_x:
        piece = piece.rotated_x(tilt_x)
    if tilt_y:
        piece = piece.rotated_y(tilt_y)
    mesh.add(piece, offset=(x, y, z))


def _skull(mesh: Mesh, x: float, y: float, z: float, size: float = 0.09,
           color: Color = _BONE) -> None:
    """Koponya: lapított gömb, két szemüreggel és állkapoccsal."""
    mesh.add(sphere(size, size * 0.88, size * 0.82, color, segments=8, rings=4, z0=0.0),
             offset=(x, y, z))
    for sign in (-1, 1):
        mesh.add(box(size * 0.34, size * 0.16, size * 0.30, _MAW, z0=0.0),
                 offset=(x + sign * size * 0.36, y - size * 0.72, z + size * 0.72))
    mesh.add(box(size * 0.62, size * 0.42, size * 0.28, shade(color, 0.86), z0=0.0),
             offset=(x, y - size * 0.30, z))


def _gear(mesh: Mesh, x: float, y: float, z: float, radius: float,
          color: Color = _BRASS, teeth: int = 6) -> None:
    """Fogaskerék: tárcsa, kerületi gyűrű és sugárirányú fogak."""
    mesh.add(cylinder(radius, 0.05, color, segments=12, z0=0.0), offset=(x, y, z))
    mesh.add(ring(radius * 1.12, radius * 0.20, shade(color, 0.82), segments=14, z0=0.05),
             offset=(x, y, z))
    for index in range(teeth):
        angle = math.tau * index / teeth
        tooth = box(radius * 0.34, radius * 0.24, 0.05, shade(color, 1.08), z0=0.0)
        tooth = tooth.rotated_z(angle)
        mesh.add(tooth, offset=(x + math.cos(angle) * radius * 1.16,
                                y + math.sin(angle) * radius * 1.16, z))


# ---------------------------------------------------------------------------
# 1. Goo-fészek (SewerBossLevel, GooBossRoom.GooNest, 4x4 / 5x5)
# ---------------------------------------------------------------------------

def _goo_nest_v1(color: Color = _OOZE, accent: Color | None = None) -> Mesh:
    """Alacsony nyálkadomb bugyborékoló gömbökkel, kőperemmel és csontokkal."""
    mesh = Mesh()
    mesh.add(sphere(0.46, 0.42, 0.16, _OOZE_DARK, segments=12, rings=6, z0=0.0))
    mesh.add(sphere(0.30, 0.28, 0.10, _OOZE, segments=10, rings=5, z0=0.10))
    bubbles = ((0.00, 0.00, 0.24, 0.15), (-0.22, 0.10, 0.18, 0.11),
               (0.20, 0.14, 0.18, 0.10), (0.16, -0.20, 0.17, 0.12),
               (-0.16, -0.18, 0.16, 0.09), (0.02, 0.26, 0.15, 0.08))
    for bx, by, bz, br in bubbles:
        mesh.add(_glow(sphere(br, br, br * 0.72, _OOZE_LIGHT, segments=8, rings=4, z0=0.0), 0.22),
                 offset=(bx, by, bz))
    for index in range(8):
        angle = math.tau * index / 8 + 0.3
        stone = box(0.16, 0.12, 0.09, _STONE_DARK if index % 2 else _STONE, z0=0.0)
        stone = stone.rotated_z(angle)
        mesh.add(stone, offset=(math.cos(angle) * 0.46, math.sin(angle) * 0.46, 0.0))
    for bx, by, spin in ((-0.30, 0.24, 0.5), (0.32, -0.10, -0.4), (0.10, 0.34, 0.9)):
        bone = box(0.22, 0.045, 0.045, _BONE, z0=0.0).rotated_z(spin)
        mesh.add(bone, offset=(bx, by, 0.05))
    for dx, dy in ((-0.34, -0.26), (0.36, 0.28)):
        mesh.add(cone(0.05, 0.12, _OOZE, segments=6, z0=0.0), offset=(dx, dy, 0.02))
    return mesh


def _goo_nest_v2(color: Color = _OOZE, accent: Color | None = None) -> Mesh:
    """Kráterszerű fészek nyálkatóval, kőgyűrűvel és négy petével."""
    mesh = Mesh()
    mesh.add(_glow(cylinder(0.40, 0.05, _OOZE_DARK, segments=16, z0=0.0), 0.10))
    mesh.add(_glow(cylinder(0.30, 0.02, _OOZE, segments=14, z0=0.05), 0.18))
    for index in range(10):
        angle = math.tau * index / 10
        stone = box(0.18, 0.14, 0.11 + 0.03 * (index % 3), _STONE if index % 2 else _STONE_DARK,
                    z0=0.0).rotated_z(angle)
        mesh.add(stone, offset=(math.cos(angle) * 0.44, math.sin(angle) * 0.44, 0.0))
    eggs = ((0.00, 0.00, 0.07), (-0.20, 0.14, 0.06), (0.20, 0.12, 0.06), (0.02, -0.22, 0.06))
    for ex, ey, ez in eggs:
        mesh.add(_glow(sphere(0.11, 0.11, 0.13, _SLIME_EGG, segments=10, rings=5, z0=0.0), 0.16),
                 offset=(ex, ey, ez))
    for bx, by in ((-0.28, -0.16), (0.30, -0.20), (-0.10, 0.30), (0.26, 0.28)):
        mesh.add(_glow(sphere(0.05, 0.05, 0.04, _OOZE_LIGHT, segments=6, rings=3, z0=0.0), 0.25),
                 offset=(bx, by, 0.06))
    for bx, by, spin in ((-0.34, 0.06, 0.7), (0.34, 0.02, -0.5)):
        mesh.add(box(0.20, 0.04, 0.04, _BONE, z0=0.0).rotated_z(spin), offset=(bx, by, 0.06))
    return mesh


def _goo_nest_v3(color: Color = _OOZE, accent: Color | None = None) -> Mesh:
    """Magas nyálkadomb központi oszloppal, csápokkal és koponyával."""
    mesh = Mesh()
    mesh.add(sphere(0.40, 0.38, 0.22, _OOZE_DARK, segments=12, rings=6, z0=0.0))
    mesh.add(cylinder(0.14, 0.28, _OOZE, segments=10, z0=0.18))
    mesh.add(_glow(sphere(0.18, 0.18, 0.14, _OOZE_LIGHT, segments=10, rings=5, z0=0.42), 0.22))
    for index, (tx, ty, tilt_x, tilt_y) in enumerate((
            (0.26, 0.10, 0.55, 0.0), (-0.24, 0.16, 0.50, 0.0), (0.04, -0.28, -0.55, 0.0))):
        _tentacle(mesh, tx, ty, 0.10, 0.30, 0.07, _OOZE, tilt_x=tilt_x, tilt_y=tilt_y)
    for bx, by, bz, br in ((0.00, 0.00, 0.56, 0.07), (-0.30, -0.12, 0.14, 0.06),
                           (0.32, -0.16, 0.13, 0.055), (-0.10, 0.34, 0.12, 0.05),
                           (0.22, 0.30, 0.11, 0.045)):
        mesh.add(_glow(sphere(br, br, br * 0.8, _OOZE_GLOW, segments=6, rings=3, z0=0.0), 0.30),
                 offset=(bx, by, bz))
    _skull(mesh, -0.26, -0.22, 0.10, size=0.085)
    for index in range(4):
        angle = math.tau * index / 4 + 0.6
        stone = box(0.16, 0.12, 0.09, _STONE_DARK, z0=0.0).rotated_z(angle)
        mesh.add(stone, offset=(math.cos(angle) * 0.44, math.sin(angle) * 0.44, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# 2. Csatorna-boss kijárat (SewerBossExitRoom.SewerExit + SewerExitOverhang)
# ---------------------------------------------------------------------------

def _sewer_exit_v1(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Kerek vaskarikás csatornafedél keresztráccsal, rivetekkel és állvánnyal."""
    mesh = Mesh()
    mesh.add(ring(0.42, 0.06, _IRON, segments=20, z0=0.0))
    mesh.add(cylinder(0.36, 0.06, _IRON_DARK, segments=16, z0=0.0))
    mesh.add(cylinder(0.26, 0.03, _IRON, segments=16, z0=0.06))
    mesh.add(box(0.62, 0.07, 0.03, _IRON_LIGHT, z0=0.09))
    mesh.add(box(0.07, 0.62, 0.03, _IRON_LIGHT, z0=0.09))
    for index in range(8):
        angle = math.tau * index / 8 + 0.2
        _bolt(mesh, math.cos(angle) * 0.33, math.sin(angle) * 0.33, 0.09)
    mesh.add(box(0.16, 0.08, 0.10, _IRON_DARK, z0=0.0), offset=(-0.46, 0.0, 0.0))
    mesh.add(box(0.16, 0.08, 0.10, _IRON_DARK, z0=0.0), offset=(0.46, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.08, 0.08, 0.70, _STONE_DARK, z0=0.0), offset=(sign * 0.44, 0.34, 0.0))
    mesh.add(box(1.02, 0.12, 0.10, _STONE, z0=0.70), offset=(0.0, 0.34, 0.0))
    for rung in range(3):
        mesh.add(box(0.34, 0.05, 0.04, _IRON_LIGHT, z0=0.0), offset=(0.0, -0.36, 0.10 + rung * 0.14))
    mesh.add(ring(0.08, 0.02, _IRON_LIGHT, segments=10, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.30, 0.30))
    return mesh


def _sewer_exit_v2(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Négyzetes rácsfedél zárókerékkel, rivetekkel és kifolyó csővel."""
    mesh = Mesh()
    mesh.add(box(0.86, 0.86, 0.05, _STONE_DARK, z0=0.0))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.86, 0.08, _IRON, z0=0.05), offset=(sign * 0.38, 0.0, 0.0))
        mesh.add(box(0.86, 0.10, 0.08, _IRON, z0=0.05), offset=(0.0, sign * 0.38, 0.0))
    for index in range(6):
        mesh.add(box(0.06, 0.70, 0.05, _IRON_DARK, z0=0.05),
                 offset=(-0.25 + index * 0.10, 0.0, 0.0))
    mesh.add(box(0.70, 0.06, 0.04, _IRON_LIGHT, z0=0.10))
    mesh.add(box(0.70, 0.06, 0.04, _IRON_LIGHT, z0=0.10), offset=(0.0, 0.0, 0.0))
    mesh.add(ring(0.10, 0.025, _BRASS, segments=12, z0=0.14))
    for index in range(4):
        angle = math.tau * index / 4
        mesh.add(box(0.16, 0.025, 0.025, _BRASS, z0=0.14).rotated_z(angle))
    mesh.add(cylinder(0.04, 0.03, _BRASS_DARK, segments=8, z0=0.14))
    for index in range(8):
        angle = math.tau * index / 8 + 0.4
        _bolt(mesh, math.cos(angle) * 0.38, math.sin(angle) * 0.38, 0.13)
    mesh.add(cylinder(0.05, 0.35, _IRON, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.50, 0.14))
    for py in (-0.36, -0.64):
        mesh.add(cylinder(0.08, 0.03, _IRON_LIGHT, segments=8, z0=0.0).rotated_x(math.pi / 2),
                 offset=(0.0, py, 0.14))
    mesh.add(_glow(cylinder(0.03, 0.22, _WATER, segments=6, z0=0.0).rotated_x(math.pi / 2), 0.20),
             offset=(0.0, -0.74, 0.10))
    return mesh


def _sewer_exit_v3(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Boltíves csatornakijárat ráccsal és szelepkerékkel (kék víztócsa nélkül)."""
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.16, 0.20, 0.40, _STONE_DARK, z0=0.0), offset=(sign * 0.40, 0.0, 0.0))
        mesh.add(box(0.20, 0.24, 0.12, _STONE, z0=0.40), offset=(sign * 0.40, 0.0, 0.0))
    mesh.add(box(0.96, 0.22, 0.12, _STONE, z0=0.52))
    mesh.add(box(0.70, 0.18, 0.10, _STONE_LIGHT, z0=0.64))
    for index in range(8):
        mesh.add(cylinder(0.025, 0.50, _IRON_DARK, segments=6, z0=0.0),
                 offset=(-0.28 + index * 0.08, 0.0, 0.0))
    mesh.add(box(0.62, 0.05, 0.05, _IRON, z0=0.16))
    mesh.add(box(0.62, 0.05, 0.05, _IRON, z0=0.38))
    mesh.add(ring(0.12, 0.03, _BRASS, segments=14, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.14, 0.30))
    for index in range(4):
        angle = math.tau * index / 4
        mesh.add(box(0.20, 0.025, 0.025, _BRASS, z0=0.0).rotated_z(angle),
                 offset=(0.0, -0.14, 0.30))
    mesh.add(cylinder(0.05, 0.04, _BRASS_DARK, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.14, 0.30))
    _chain(mesh, 0.34, -0.14, 0.52, 0.34, radius=0.035, width=0.012)
    for index in range(4):
        angle = math.tau * index / 4 + 0.5
        _bolt(mesh, math.cos(angle) * 0.40, -0.12, 0.44)
    return mesh


# ---------------------------------------------------------------------------
# 3. Börtön-boss kijárat (PrisonBossLevel.ExitVisual / ExitVisualWalls)
# ---------------------------------------------------------------------------

def _prison_exit_gate_v1(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Vaskapus (portcullis): kőpillérek, hegyes rácsrudak, zárlemez, lánc."""
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.18, 0.24, 0.50, _STONE_COLD_DARK, z0=0.0), offset=(sign * 0.44, 0.0, 0.0))
        mesh.add(box(0.22, 0.28, 0.14, _STONE_COLD, z0=0.50), offset=(sign * 0.44, 0.0, 0.0))
    mesh.add(box(1.10, 0.26, 0.14, _STONE_COLD, z0=0.64))
    mesh.add(box(0.86, 0.20, 0.10, _STONE_COLD_DARK, z0=0.78))
    for index in range(7):
        bx = -0.33 + index * 0.11
        mesh.add(cylinder(0.03, 0.62, _IRON_DARK, segments=6, z0=0.0), offset=(bx, 0.0, 0.0))
        mesh.add(cone(0.045, 0.10, _IRON, segments=5, z0=0.0), offset=(bx, 0.0, -0.10))
    mesh.add(box(0.76, 0.06, 0.06, _IRON, z0=0.14))
    mesh.add(box(0.76, 0.06, 0.06, _IRON, z0=0.44))
    mesh.add(box(0.16, 0.08, 0.16, _BRASS, z0=0.28), offset=(0.0, -0.06, 0.0))
    mesh.add(box(0.05, 0.03, 0.08, _MAW, z0=0.32), offset=(0.0, -0.11, 0.0))
    for index in range(6):
        _bolt(mesh, -0.40 + index * 0.16, -0.14, 0.70)
    _chain(mesh, 0.44, -0.16, 0.64, 0.36, radius=0.035, width=0.012)
    return mesh


def _prison_exit_gate_v2(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Kétszárnyú nehéz börtönkapu vasabroncsokkal, szegélyszögekkel és koponyával."""
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.34, 0.12, 0.72, _WOOD_DARK, z0=0.0), offset=(sign * 0.18, 0.0, 0.0))
        mesh.add(box(0.36, 0.14, 0.08, _IRON_DARK, z0=0.10), offset=(sign * 0.18, 0.0, 0.0))
        mesh.add(box(0.36, 0.14, 0.08, _IRON_DARK, z0=0.34), offset=(sign * 0.18, 0.0, 0.0))
        mesh.add(box(0.36, 0.14, 0.08, _IRON_DARK, z0=0.58), offset=(sign * 0.18, 0.0, 0.0))
        mesh.add(ring(0.08, 0.02, _BRASS, segments=10, z0=0.0).rotated_x(math.pi / 2),
                 offset=(sign * 0.10, -0.10, 0.36))
    for sign in (-1, 1):
        mesh.add(box(0.16, 0.22, 0.50, _STONE_COLD_DARK, z0=0.0), offset=(sign * 0.46, 0.0, 0.0))
        mesh.add(box(0.20, 0.26, 0.12, _STONE_COLD, z0=0.50), offset=(sign * 0.46, 0.0, 0.0))
    mesh.add(box(1.12, 0.24, 0.14, _STONE_COLD, z0=0.62))
    for index in range(5):
        for sign in (-1, 1):
            mesh.add(_glow(sphere(0.025, 0.025, 0.025, _IRON_LIGHT, segments=6, rings=3, z0=0.0), 0.10),
                     offset=(sign * 0.18, -0.09, 0.14 + index * 0.12))
    for sign in (-1, 1):
        mesh.add(box(0.05, 0.05, 0.14, _IRON_DARK, z0=0.0), offset=(sign * 0.34, -0.06, 0.12))
        mesh.add(box(0.05, 0.05, 0.14, _IRON_DARK, z0=0.0), offset=(sign * 0.34, -0.06, 0.56))
    _skull(mesh, 0.0, -0.10, 0.66, size=0.075)
    return mesh


def _prison_exit_gate_v3(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Sérült börtönkapu: elgörbült rácsrudak, omladék, lánc és koponya."""
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.18, 0.24, 0.46, _STONE_COLD_DARK, z0=0.0), offset=(sign * 0.44, 0.0, 0.0))
        mesh.add(box(0.22, 0.28, 0.12, _STONE_COLD, z0=0.46), offset=(sign * 0.44, 0.0, 0.0))
    mesh.add(box(0.60, 0.24, 0.12, _STONE_COLD, z0=0.58), offset=(-0.22, 0.0, 0.0))
    mesh.add(wedge(0.34, 0.22, 0.16, _STONE_COLD_DARK, z0=0.58).rotated_z(math.pi),
             offset=(0.30, 0.0, 0.0))
    for index in range(3):
        bx = -0.30 + index * 0.14
        mesh.add(cylinder(0.03, 0.56, _IRON_DARK, segments=6, z0=0.0), offset=(bx, 0.0, 0.0))
        mesh.add(cone(0.045, 0.10, _IRON, segments=5, z0=0.0), offset=(bx, 0.0, -0.10))
    mesh.add(box(0.36, 0.05, 0.05, _IRON, z0=0.0).rotated_z(0.55), offset=(0.18, 0.0, 0.30))
    mesh.add(box(0.32, 0.05, 0.05, _IRON, z0=0.0).rotated_z(-0.70), offset=(0.30, 0.0, 0.14))
    for rx, ry, rz, spin in ((-0.16, -0.14, 0.0, 0.3), (0.10, -0.18, 0.0, -0.5),
                             (0.30, -0.10, 0.0, 0.8), (-0.32, 0.10, 0.0, 0.2)):
        mesh.add(box(0.16, 0.12, 0.10, _STONE_COLD_DARK, z0=0.0).rotated_z(spin),
                 offset=(rx, ry, rz))
    _chain(mesh, 0.44, -0.16, 0.58, 0.20, radius=0.038, width=0.013)
    _skull(mesh, -0.08, -0.20, 0.02, size=0.08)
    for index in range(4):
        _bolt(mesh, -0.36 + index * 0.16, -0.14, 0.62)
    return mesh


# ---------------------------------------------------------------------------
# 4. Barlangi boss-kapu (CavesBossLevel.gate, 5x1 CUSTOM_DECO)
# ---------------------------------------------------------------------------

def _cave_gate_v1(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Ép törpe fémkapu-lemez rivetekkel, fogaskerékkel és rúnazárral."""
    mesh = Mesh()
    mesh.add(box(0.90, 0.30, 0.10, _STONE_DARK, z0=0.0))
    mesh.add(box(0.80, 0.22, 1.00, _IRON_DARK, z0=0.10))
    mesh.add(box(0.90, 0.30, 0.10, _STONE, z0=1.10))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.26, 1.00, _IRON, z0=0.10), offset=(sign * 0.40, 0.0, 0.0))
    for row in range(5):
        for col in range(2):
            _bolt(mesh, -0.26 + col * 0.52, -0.13, 0.20 + row * 0.20)
    mesh.add(box(0.34, 0.05, 0.26, _BRASS_DARK, z0=0.50), offset=(0.0, -0.12, 0.0))
    for index in range(4):
        mesh.add(_glow(box(0.05, 0.03, 0.16, _RUNE_GLOW, z0=0.0), 0.45),
                 offset=(-0.11 + index * 0.075, -0.15, 0.55))
    _gear(mesh, 0.0, -0.14, 0.86, 0.13, _BRASS, teeth=6)
    mesh.add(box(0.52, 0.06, 0.07, _IRON_LIGHT, z0=0.0), offset=(0.0, -0.14, 0.36))
    return mesh


def _cave_gate_v2(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Repedt törpe kapu két fogaskerékkel, csővezetékkel és karral."""
    mesh = Mesh()
    mesh.add(box(0.90, 0.30, 0.10, _STONE_DARK, z0=0.0))
    mesh.add(box(0.80, 0.22, 1.00, _IRON_DARK, z0=0.10))
    mesh.add(box(0.90, 0.30, 0.10, _STONE, z0=1.10))
    for cx, cy, spin in ((-0.22, -0.12, 0.4), (0.10, -0.12, -0.3), (0.28, -0.12, 0.9)):
        mesh.add(wedge(0.10, 0.04, 0.26, _MAW, z0=0.0).rotated_z(spin), offset=(cx, cy, 0.28))
    _gear(mesh, -0.18, -0.14, 0.70, 0.12, _BRASS, teeth=6)
    _gear(mesh, 0.16, -0.14, 0.52, 0.10, _BRASS_DARK, teeth=6)
    for row in range(4):
        for col in range(2):
            _bolt(mesh, -0.30 + col * 0.60, -0.13, 0.16 + row * 0.24)
    for sign in (-1, 1):
        mesh.add(cylinder(0.035, 0.50, _IRON, segments=8, z0=0.0),
                 offset=(sign * 0.34, -0.16, 0.20))
    for index in range(3):
        mesh.add(_glow(box(0.06, 0.03, 0.14, _RUNE_GLOW, z0=0.0), 0.45),
                 offset=(-0.08 + index * 0.08, -0.15, 0.86))
    mesh.add(box(0.06, 0.06, 0.22, _IRON_LIGHT, z0=0.0).rotated_x(0.5), offset=(0.30, -0.20, 0.30))
    mesh.add(_glow(sphere(0.04, 0.04, 0.04, _SPARK, segments=6, rings=3, z0=0.0), 0.5),
             offset=(0.30, -0.26, 0.50))
    return mesh


def _cave_gate_v3(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Letört kapudarab: szakadt lemez, kiálló vasak, omladék és fogaskerék."""
    mesh = Mesh()
    mesh.add(box(0.90, 0.30, 0.10, _STONE_DARK, z0=0.0))
    mesh.add(box(0.80, 0.22, 0.56, _IRON_DARK, z0=0.10))
    for index in range(4):
        mesh.add(wedge(0.20, 0.22, 0.18 + 0.04 * (index % 2), _IRON_DARK, z0=0.0),
                 offset=(-0.30 + index * 0.20, 0.0, 0.66))
    for rx, ry, spin in ((-0.26, -0.12, 0.5), (-0.06, -0.12, -0.4),
                         (0.14, -0.12, 0.8), (0.30, -0.12, -0.7)):
        mesh.add(box(0.05, 0.05, 0.30, _IRON, z0=0.0).rotated_z(spin), offset=(rx, ry, 0.50))
    for rx, ry, rz, spin in ((-0.30, -0.18, 0.0, 0.3), (-0.10, -0.22, 0.0, -0.6),
                             (0.14, -0.20, 0.0, 0.9), (0.32, -0.16, 0.0, 0.2),
                             (0.02, -0.28, 0.0, -0.2)):
        mesh.add(box(0.16, 0.12, 0.10, _STONE_DARK, z0=0.0).rotated_z(spin),
                 offset=(rx, ry, rz))
    for row in range(3):
        for col in range(2):
            _bolt(mesh, -0.26 + col * 0.52, -0.13, 0.16 + row * 0.18)
    _gear(mesh, 0.20, -0.14, 0.18, 0.11, _BRASS, teeth=6)
    mesh.add(_glow(box(0.10, 0.03, 0.12, _RUNE_GLOW, z0=0.0), 0.45), offset=(-0.24, -0.15, 0.20))
    mesh.add(_glow(octahedron(0.06, _SPARK, z0=0.0), 0.55), offset=(0.02, -0.18, 0.62))
    return mesh


# ---------------------------------------------------------------------------
# 5. Pilon-energia vezetékcsomópont (CavesBossLevel.ArenaVisuals, INACTIVE_TRAP)
# ---------------------------------------------------------------------------

def _pylon_conduit_v1(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Padlóba süllyesztett tekercs-nódus négy kábellel és szigetelőkkel."""
    mesh = Mesh()
    mesh.add(box(0.72, 0.72, 0.06, _STONE_DARK, z0=0.0))
    mesh.add(cylinder(0.16, 0.14, _BRASS_DARK, segments=12, z0=0.06))
    mesh.add(cylinder(0.10, 0.08, _BRASS, segments=12, z0=0.20))
    mesh.add(_glow(octahedron(0.08, _SPARK, z0=0.0), 0.55), offset=(0.0, 0.0, 0.28))
    for index in range(4):
        angle = math.tau * index / 4 + math.pi / 4
        cable = box(0.30, 0.06, 0.04, _IRON_DARK, z0=0.0).rotated_z(angle)
        mesh.add(cable, offset=(math.cos(angle) * 0.28, math.sin(angle) * 0.28, 0.06))
        px, py = math.cos(angle) * 0.30, math.sin(angle) * 0.30
        mesh.add(cylinder(0.04, 0.16, _IRON, segments=8, z0=0.0), offset=(px, py, 0.06))
        mesh.add(_glow(sphere(0.05, 0.05, 0.05, _SPARK_DIM, segments=6, rings=3, z0=0.0), 0.25),
                 offset=(px, py, 0.22))
        _bolt(mesh, px * 0.72, py * 0.72, 0.06)
    return mesh


def _pylon_conduit_v2(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Elosztódoboz három kábellel, műszerrel, karral és szellőzőkkel."""
    mesh = Mesh()
    mesh.add(box(0.60, 0.45, 0.35, _IRON_DARK, z0=0.0))
    mesh.add(box(0.66, 0.50, 0.06, _IRON, z0=0.35))
    for index in range(3):
        cx = -0.18 + index * 0.18
        mesh.add(cylinder(0.05, 0.35, _IRON, segments=8, z0=0.0).rotated_x(math.pi / 2),
                 offset=(cx, -0.40, 0.18))
        mesh.add(cylinder(0.08, 0.03, _IRON_LIGHT, segments=8, z0=0.0).rotated_x(math.pi / 2),
                 offset=(cx, -0.24, 0.18))
    mesh.add(cylinder(0.09, 0.04, _BRASS, segments=12, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.24, 0.22))
    mesh.add(box(0.02, 0.02, 0.10, _MAW, z0=0.0).rotated_z(0.6), offset=(0.0, -0.27, 0.22))
    mesh.add(box(0.06, 0.06, 0.22, _IRON_LIGHT, z0=0.0).rotated_x(0.5), offset=(0.24, -0.26, 0.22))
    mesh.add(_glow(sphere(0.04, 0.04, 0.04, _SPARK, segments=6, rings=3, z0=0.0), 0.5),
             offset=(0.24, -0.32, 0.42))
    for row in range(2):
        for col in range(4):
            _bolt(mesh, -0.24 + col * 0.16, -0.23, 0.08 + row * 0.22)
    for index in range(4):
        mesh.add(box(0.08, 0.03, 0.03, _MAW, z0=0.0), offset=(-0.18 + index * 0.12, -0.23, 0.30))
    mesh.add(_glow(octahedron(0.05, _SPARK, z0=0.0), 0.55), offset=(-0.22, 0.0, 0.42))
    return mesh


def _pylon_conduit_v3(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Repedt padlónódus kristálymaggal, négy vezetékkel és bilincsekkel."""
    mesh = Mesh()
    mesh.add(cylinder(0.36, 0.06, _STONE_DARK, segments=14, z0=0.0))
    mesh.add(_glow(octahedron(0.14, _SPARK, z0=0.0), 0.50), offset=(0.0, 0.0, 0.10))
    for index in range(3):
        angle = math.tau * index / 3 + 0.4
        mesh.add(_glow(octahedron(0.06, _SPARK_DIM, z0=0.0), 0.40),
                 offset=(math.cos(angle) * 0.18, math.sin(angle) * 0.18, 0.08))
    for index in range(4):
        angle = math.tau * index / 4
        wire = box(0.28, 0.05, 0.04, _IRON_DARK, z0=0.0).rotated_z(angle)
        mesh.add(wire, offset=(math.cos(angle) * 0.26, math.sin(angle) * 0.26, 0.06))
        px, py = math.cos(angle) * 0.30, math.sin(angle) * 0.30
        mesh.add(box(0.10, 0.08, 0.06, _IRON, z0=0.0), offset=(px, py, 0.06))
        mesh.add(cylinder(0.035, 0.14, _IRON_LIGHT, segments=8, z0=0.0), offset=(px, py, 0.10))
        mesh.add(_glow(sphere(0.045, 0.045, 0.045, _SPARK_DIM, segments=6, rings=3, z0=0.0), 0.25),
                 offset=(px, py, 0.24))
        _bolt(mesh, px * 0.66, py * 0.66, 0.06)
    for cx, cy, spin in ((-0.20, -0.16, 0.5), (0.18, -0.20, -0.4)):
        mesh.add(wedge(0.10, 0.04, 0.20, _MAW, z0=0.0).rotated_z(spin), offset=(cx, cy, 0.06))
    return mesh


# ---------------------------------------------------------------------------
# 6. Törp Király idéző talapzata (CityBossLevel.pedestals[4], PEDESTAL)
# ---------------------------------------------------------------------------

def _summoning_pedestal_v1(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Kétlépcsős kőtalapzat rúnagyűrűvel, gömbmaggal és négy gyertyával."""
    mesh = Mesh()
    mesh.add(box(0.70, 0.70, 0.08, _STONE_DARK, z0=0.0))
    mesh.add(box(0.56, 0.56, 0.08, _STONE, z0=0.08))
    mesh.add(cylinder(0.20, 0.42, _STONE_LIGHT, segments=12, z0=0.16))
    mesh.add(box(0.52, 0.52, 0.08, _STONE, z0=0.58))
    mesh.add(_glow(ring(0.24, 0.04, _RUNE, segments=16, z0=0.67), 0.35))
    mesh.add(_glow(sphere(0.10, 0.10, 0.10, _RUNE_GLOW, segments=10, rings=5, z0=0.70), 0.40))
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            mesh.add(box(0.08, 0.08, 0.20, _STONE_DARK, z0=0.0),
                     offset=(sign_x * 0.28, sign_y * 0.28, 0.0))
            _candle(mesh, sign_x * 0.28, sign_y * 0.28, 0.20, 0.10)
    return mesh


def _summoning_pedestal_v2(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Törpe faragású talapzat négy koponyával, láncokkal és rúnakoronggal."""
    mesh = Mesh()
    mesh.add(box(0.76, 0.76, 0.10, _STONE_DARK, z0=0.0))
    mesh.add(box(0.60, 0.60, 0.12, _STONE, z0=0.10))
    mesh.add(cylinder(0.18, 0.38, _STONE_LIGHT, segments=12, z0=0.22))
    mesh.add(box(0.56, 0.56, 0.10, _STONE, z0=0.60))
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            mesh.add(box(0.10, 0.10, 0.34, _STONE_DARK, z0=0.0),
                     offset=(sign_x * 0.30, sign_y * 0.30, 0.0))
            _skull(mesh, sign_x * 0.30, sign_y * 0.30, 0.34, size=0.07)
    for index in range(4):
        angle = math.tau * index / 4 + math.pi / 4
        mesh.add(_glow(box(0.06, 0.03, 0.16, _RUNE_GLOW, z0=0.0), 0.45),
                 offset=(math.cos(angle) * 0.20, math.sin(angle) * 0.20, 0.34))
    _chain(mesh, -0.36, -0.36, 0.44, 0.16, radius=0.032, width=0.011)
    _chain(mesh, 0.36, -0.36, 0.44, 0.16, radius=0.032, width=0.011)
    mesh.add(_glow(octahedron(0.10, _RUNE_GLOW, z0=0.0), 0.45), offset=(0.0, 0.0, 0.72))
    mesh.add(_glow(ring(0.22, 0.03, _RUNE, segments=14, z0=0.70), 0.35))
    return mesh


def _summoning_pedestal_v3(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Obeliszk-talapzat rúnaplakettekkel, csúcsdísszel és négy gyertyával."""
    mesh = Mesh()
    mesh.add(box(0.70, 0.70, 0.10, _STONE_DARK, z0=0.0))
    mesh.add(box(0.56, 0.56, 0.08, _STONE, z0=0.10))
    mesh.add(box(0.34, 0.34, 0.80, _STONE_LIGHT, z0=0.18))
    mesh.add(cone(0.26, 0.24, _STONE, segments=4, z0=0.98))
    for index in range(4):
        angle = math.tau * index / 4
        mesh.add(_glow(box(0.14, 0.03, 0.30, _RUNE_GLOW, z0=0.0), 0.40).rotated_z(angle),
                 offset=(math.cos(angle) * 0.18, math.sin(angle) * 0.18, 0.40))
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            mesh.add(box(0.08, 0.08, 0.16, _STONE_DARK, z0=0.0),
                     offset=(sign_x * 0.28, sign_y * 0.28, 0.0))
            _candle(mesh, sign_x * 0.28, sign_y * 0.28, 0.16, 0.12)
    mesh.add(_glow(sphere(0.07, 0.07, 0.07, _RUNE_GLOW, segments=8, rings=4, z0=0.0), 0.45),
             offset=(0.0, 0.0, 1.22))
    return mesh


# ---------------------------------------------------------------------------
# 7. Yog-Dzewa központi szentély (HallsBossLevel.CenterPieceVisuals/Walls)
# ---------------------------------------------------------------------------

def _yog_shrine_v1(color: Color = _FLESH, accent: Color | None = None) -> Mesh:
    """Húsos oltárdomb csápokkal, központi szemmel, bordákkal és gyertyákkal."""
    mesh = Mesh()
    mesh.add(sphere(0.48, 0.44, 0.14, _FLESH_DARK, segments=12, rings=6, z0=0.0))
    mesh.add(box(0.56, 0.44, 0.10, _FLESH, z0=0.20))
    for tx, ty, tilt_x, tilt_y in ((0.30, 0.16, 0.55, 0.0), (-0.30, 0.16, 0.55, 0.0),
                                   (0.30, -0.16, -0.55, 0.0), (-0.30, -0.16, -0.55, 0.0)):
        _tentacle(mesh, tx, ty, 0.10, 0.36, 0.07, _FLESH_LIGHT, tilt_x=tilt_x, tilt_y=tilt_y)
    mesh.add(sphere(0.14, 0.14, 0.14, _EYE_WHITE, segments=10, rings=5, z0=0.30))
    mesh.add(sphere(0.06, 0.06, 0.06, _EYE_PUPIL, segments=8, rings=4, z0=0.38))
    for index in range(4):
        mesh.add(box(0.06, 0.30, 0.06, _BONE_DARK, z0=0.0).rotated_z(-0.4 + index * 0.27),
                 offset=(-0.18 + index * 0.12, 0.0, 0.30))
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            _candle(mesh, sign_x * 0.38, sign_y * 0.32, 0.06, 0.14)
    for sign in (-1, 1):
        _tentacle(mesh, sign * 0.24, 0.0, 0.30, 0.20, 0.05, _FLESH_LIGHT,
                  tilt_x=0.0, tilt_y=sign * 0.6, segments=5)
    return mesh


def _yog_shrine_v2(color: Color = _FLESH, accent: Color | None = None) -> Mesh:
    """Kőszentély csáposzlopokkal, rúnagyűrűvel, szemmel és láncokkal."""
    mesh = Mesh()
    mesh.add(box(0.80, 0.80, 0.10, _STONE_DARK, z0=0.0))
    mesh.add(box(0.64, 0.64, 0.08, _STONE, z0=0.10))
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            px, py = sign_x * 0.30, sign_y * 0.30
            mesh.add(cylinder(0.07, 0.50, _FLESH_DARK, segments=8, z0=0.0), offset=(px, py, 0.18))
            _tentacle(mesh, px, py, 0.68, 0.16, 0.07, _FLESH_LIGHT, segments=6)
    mesh.add(box(0.50, 0.40, 0.12, _STONE_LIGHT, z0=0.18))
    mesh.add(sphere(0.13, 0.13, 0.13, _EYE_WHITE, segments=10, rings=5, z0=0.30))
    mesh.add(sphere(0.055, 0.055, 0.055, _EYE_PUPIL, segments=8, rings=4, z0=0.37))
    mesh.add(_glow(ring(0.30, 0.04, _RUNE, segments=16, z0=0.18), 0.35))
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            _candle(mesh, sign_x * 0.40, sign_y * 0.40, 0.10, 0.12)
    _chain(mesh, -0.42, 0.0, 0.60, 0.30, radius=0.035, width=0.012)
    _chain(mesh, 0.42, 0.0, 0.60, 0.30, radius=0.035, width=0.012)
    return mesh


def _yog_shrine_v3(color: Color = _FLESH, accent: Color | None = None) -> Mesh:
    """Élő hústömeg öt csáppal, fogakkal teli szájjal és szemmel."""
    mesh = Mesh()
    mesh.add(sphere(0.46, 0.42, 0.26, _FLESH_DARK, segments=12, rings=6, z0=0.0))
    for index in range(5):
        angle = math.tau * index / 5 + 0.3
        _tentacle(mesh, math.cos(angle) * 0.32, math.sin(angle) * 0.32, 0.10, 0.40, 0.08,
                  _FLESH_LIGHT, tilt_x=math.sin(angle) * 0.55, tilt_y=-math.cos(angle) * 0.55)
    mesh.add(sphere(0.16, 0.14, 0.12, _MAW, segments=10, rings=5, z0=0.40))
    for index in range(6):
        angle = math.tau * index / 6
        mesh.add(cone(0.03, 0.08, _BONE, segments=5, z0=0.0),
                 offset=(math.cos(angle) * 0.11, math.sin(angle) * 0.11, 0.50))
    mesh.add(sphere(0.10, 0.10, 0.10, _EYE_WHITE, segments=8, rings=4, z0=0.56))
    mesh.add(sphere(0.045, 0.045, 0.045, _EYE_PUPIL, segments=6, rings=3, z0=0.62))
    for cx, cy in ((-0.34, -0.26), (0.36, -0.22), (0.0, 0.38)):
        _candle(mesh, cx, cy, 0.06, 0.12)
    for bx, by, spin in ((-0.20, -0.34, 0.5), (0.24, -0.32, -0.6)):
        mesh.add(box(0.20, 0.04, 0.04, _BONE, z0=0.0).rotated_z(spin), offset=(bx, by, 0.06))
    return mesh


# ---------------------------------------------------------------------------
# 8. Amulett-gyertyakör (LastLevel.CustomFloor, CANDLES 7x7)
# ---------------------------------------------------------------------------

def _candle_cluster_v1(color: Color = _WAX, accent: Color | None = None) -> Mesh:
    """Hét különböző magasságú gyertya viasztalpon, viaszcseppekkel."""
    mesh = Mesh()
    mesh.add(box(0.60, 0.60, 0.05, _WAX_DARK, z0=0.0))
    mesh.add(cylinder(0.20, 0.03, _WAX, segments=12, z0=0.05))
    spots = ((0.00, 0.00, 0.22), (-0.18, 0.10, 0.16), (0.18, 0.12, 0.18),
             (0.14, -0.18, 0.14), (-0.16, -0.16, 0.20), (0.02, 0.24, 0.12),
             (-0.24, -0.02, 0.10))
    for cx, cy, ch in spots:
        _candle(mesh, cx, cy, 0.08, ch)
    for dx, dy, spin in ((-0.26, 0.18, 0.4), (0.28, -0.06, -0.5), (0.06, -0.28, 0.8),
                         (-0.10, 0.30, -0.3), (0.24, 0.24, 0.6)):
        mesh.add(cone(0.03, 0.08, _WAX, segments=5, z0=0.0).rotated_z(spin),
                 offset=(dx, dy, 0.05))
    for sx, sy, spin in ((-0.30, -0.24, 0.3), (0.32, 0.20, -0.4), (0.0, 0.34, 0.7)):
        mesh.add(box(0.10, 0.08, 0.05, _STONE_DARK, z0=0.0).rotated_z(spin),
                 offset=(sx, sy, 0.0))
    return mesh


def _candle_cluster_v2(color: Color = _WAX, accent: Color | None = None) -> Mesh:
    """Háromágú gyertyatartó öt gyertyával, viaszcseppekkel és talpgyűrűvel."""
    mesh = Mesh()
    mesh.add(cylinder(0.22, 0.06, _BRASS_DARK, segments=12, z0=0.0))
    mesh.add(cylinder(0.05, 0.45, _BRASS, segments=8, z0=0.06))
    mesh.add(ring(0.12, 0.02, _BRASS, segments=12, z0=0.06))
    for sign in (-1, 1):
        mesh.add(box(0.26, 0.05, 0.05, _BRASS, z0=0.0), offset=(sign * 0.13, 0.0, 0.42))
        mesh.add(cylinder(0.06, 0.04, _BRASS_DARK, segments=8, z0=0.0), offset=(sign * 0.26, 0.0, 0.46))
        _candle(mesh, sign * 0.26, 0.0, 0.50, 0.14)
    mesh.add(cylinder(0.06, 0.04, _BRASS_DARK, segments=8, z0=0.0), offset=(0.0, 0.0, 0.50))
    _candle(mesh, 0.0, 0.0, 0.54, 0.18)
    for sign in (-1, 1):
        mesh.add(cylinder(0.05, 0.04, _BRASS_DARK, segments=8, z0=0.0),
                 offset=(0.0, sign * 0.16, 0.30))
        _candle(mesh, 0.0, sign * 0.16, 0.34, 0.10)
    for dx, dy, spin in ((-0.20, -0.10, 0.4), (0.20, 0.12, -0.5), (0.06, -0.20, 0.8),
                         (-0.08, 0.22, -0.3)):
        mesh.add(cone(0.03, 0.09, _WAX, segments=5, z0=0.0).rotated_z(spin),
                 offset=(dx, dy, 0.06))
    return mesh


def _candle_cluster_v3(color: Color = _WAX, accent: Color | None = None) -> Mesh:
    """Rituális gyertyakör kőlapon rúnagyűrűvel, koponyával és viasztócsával."""
    mesh = Mesh()
    mesh.add(box(0.80, 0.80, 0.06, _STONE_DARK, z0=0.0))
    mesh.add(_glow(ring(0.32, 0.04, _RUNE, segments=18, z0=0.06), 0.30))
    for index in range(6):
        angle = math.tau * index / 6 + 0.2
        _candle(mesh, math.cos(angle) * 0.30, math.sin(angle) * 0.30, 0.06, 0.12 + 0.03 * (index % 2))
    _skull(mesh, 0.0, 0.0, 0.06, size=0.09)
    mesh.add(cylinder(0.16, 0.03, _WAX_DARK, segments=12, z0=0.06), offset=(0.0, -0.16, 0.0))
    for index in range(4):
        angle = math.tau * index / 4 + 0.4
        mesh.add(_glow(box(0.05, 0.03, 0.10, _RUNE_GLOW, z0=0.0), 0.40),
                 offset=(math.cos(angle) * 0.20, math.sin(angle) * 0.20, 0.06))
    return mesh


# ---------------------------------------------------------------------------
# 9. Csatorna-hordó (SewerLevel regionális díszlet: "Storage barrel")
# ---------------------------------------------------------------------------

def _barrel_body(mesh: Mesh, radius: float = 0.25, bulge: float = 0.29,
                 height: float = 0.70) -> None:
    """Háromrészes, domború hordótörzs (alsó, középső, felső henger)."""
    low = height * 0.30
    mid = height * 0.40
    mesh.add(cylinder(radius, low, _WOOD, segments=14, z0=0.0))
    mesh.add(cylinder(bulge, mid, _WOOD, segments=14, z0=low))
    mesh.add(cylinder(radius, height - low - mid, _WOOD, segments=14, z0=low + mid))


def _barrel_hoops(mesh: Mesh, specs, bolts: int = 6) -> None:
    """Vaspántok ring(segments=18) gyűrűkkel és hatszögletű rivetekkel."""
    for index, (hr, hz) in enumerate(specs):
        color = _HOOP_RUST if index == 1 else _IRON_DARK
        mesh.add(ring(hr, 0.04, color, segments=18, z0=hz))
        for k in range(bolts):
            angle = math.tau * k / bolts + index * 0.37
            _bolt(mesh, math.cos(angle) * (hr - 0.015),
                  math.sin(angle) * (hr - 0.015), hz + 0.01,
                  radius=0.022, height=0.025)


def _sewer_barrel_v1(color: Color = _WOOD, accent: Color | None = None) -> Mesh:
    """Álló raktárhordó dongákkal, három vaspánttal, rivetekkel és csappal."""
    mesh = Mesh()
    _barrel_body(mesh, 0.25, 0.29, 0.70)
    mesh.add(cylinder(0.24, 0.05, _WOOD_DARK, segments=14, z0=0.70))
    mesh.add(ring(0.26, 0.03, _WOOD_PALE, segments=14, z0=0.72))
    mesh.add(cylinder(0.06, 0.04, _WOOD_DARK, segments=8, z0=0.75), offset=(0.11, 0.0, 0.0))
    _barrel_hoops(mesh, ((0.29, 0.05), (0.295, 0.31), (0.29, 0.57)), bolts=6)
    mesh.add(cylinder(0.035, 0.12, _IRON, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.30, 0.14))
    mesh.add(box(0.05, 0.03, 0.12, _BRASS_DARK, z0=0.0), offset=(0.0, -0.42, 0.16))
    mesh.add(box(0.16, 0.05, 0.03, _IRON_LIGHT, z0=0.0), offset=(0.0, -0.40, 0.30))
    return mesh


def _sewer_barrel_v2(color: Color = _WOOD, accent: Color | None = None) -> Mesh:
    """Nyitott hordó félrebillent fedéllel, vaspántokkal, kötéltekerccsel és csappal."""
    mesh = Mesh()
    _barrel_body(mesh, 0.25, 0.29, 0.64)
    mesh.add(cylinder(0.21, 0.04, _MAW, segments=14, z0=0.64))
    _barrel_hoops(mesh, ((0.29, 0.05), (0.295, 0.29), (0.29, 0.53)), bolts=6)
    # Fedél: a hordó mellé döntve, vasabronccsal, dugóval és rivetekkel.
    lid = Mesh()
    lid.add(cylinder(0.23, 0.05, _WOOD_DARK, segments=14, z0=0.0))
    lid.add(ring(0.24, 0.035, _IRON_DARK, segments=16, z0=0.045))
    lid.add(cylinder(0.05, 0.03, _WOOD_PALE, segments=8, z0=0.05))
    for k in range(6):
        angle = math.tau * k / 6 + 0.3
        _bolt(lid, math.cos(angle) * 0.20, math.sin(angle) * 0.20, 0.05,
              radius=0.02, height=0.02)
    mesh.add(lid.rotated_x(-1.20), offset=(0.27, -0.16, 0.22))
    # Kötéltekercs a hordó lábánál.
    for index in range(2):
        mesh.add(ring(0.11 - index * 0.02, 0.025, _WAX_DARK, segments=12,
                      z0=0.02 + index * 0.03), offset=(-0.34, 0.10, 0.0))
    # Csap a hordó elején.
    mesh.add(cylinder(0.032, 0.11, _IRON, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.30, 0.12))
    mesh.add(box(0.04, 0.03, 0.10, _BRASS_DARK, z0=0.0), offset=(0.0, -0.41, 0.13))
    return mesh


def _sewer_barrel_v3(color: Color = _WOOD, accent: Color | None = None) -> Mesh:
    """Törött, megdőlt hordó kifolyt tartalommal, szétszórt dongákkal és tócsával."""
    mesh = Mesh()
    body = Mesh()
    _barrel_body(body, 0.25, 0.285, 0.66)
    _barrel_hoops(body, ((0.285, 0.05), (0.29, 0.33)), bolts=5)
    for k in range(6):
        angle = math.tau * k / 6 + 0.2
        body.add(wedge(0.14, 0.12, 0.10 + 0.05 * (k % 2), _WOOD_DARK, z0=0.62).rotated_z(angle),
                 offset=(math.cos(angle) * 0.19, math.sin(angle) * 0.19, 0.0))
    mesh.add(body.rotated_x(0.22), offset=(0.0, 0.05, 0.05))
    # Kifolyt tartalom tócsája.
    mesh.add(cylinder(0.26, 0.02, _WATER_DARK, segments=12, z0=0.0), offset=(0.05, -0.38, 0.0))
    mesh.add(cylinder(0.16, 0.025, _WATER, segments=10, z0=0.0), offset=(0.02, -0.36, 0.0))
    # Szétszórt dongák.
    for sx, sy, sz, ang in ((0.34, -0.10, 0.04, 0.35), (0.30, -0.30, 0.06, -0.55),
                            (-0.34, -0.18, 0.04, 0.90), (-0.26, -0.38, 0.03, -0.20),
                            (0.10, -0.56, 0.05, 1.25)):
        mesh.add(box(0.34, 0.08, 0.045, _WOOD_PALE, z0=0.0).rotated_z(ang),
                 offset=(sx, sy, sz))
    # Elgörbült pánt a földön és szétszórt szegek.
    mesh.add(ring(0.22, 0.035, _HOOP_RUST, segments=16, z0=0.03).rotated_x(0.12),
             offset=(0.12, -0.50, 0.0))
    for bx, by in ((-0.30, -0.42), (0.36, -0.36), (0.42, -0.02), (-0.40, 0.05)):
        _bolt(mesh, bx, by, 0.0, radius=0.022, height=0.02)
    return mesh


# ---------------------------------------------------------------------------
# Regisztráció és katalógus
# ---------------------------------------------------------------------------
#: kulcs -> építő függvény.  A kulcsok a ``boss_decor_<elem>_v<1..3>`` sémát követik.
BOSS_DECOR_PROP_BUILDERS = {
    "boss_decor_goo_nest_v1": _goo_nest_v1,
    "boss_decor_goo_nest_v2": _goo_nest_v2,
    "boss_decor_goo_nest_v3": _goo_nest_v3,
    "boss_decor_sewer_exit_v1": _sewer_exit_v1,
    "boss_decor_sewer_exit_v2": _sewer_exit_v2,
    "boss_decor_sewer_exit_v3": _sewer_exit_v3,
    "boss_decor_prison_exit_gate_v1": _prison_exit_gate_v1,
    "boss_decor_prison_exit_gate_v2": _prison_exit_gate_v2,
    "boss_decor_prison_exit_gate_v3": _prison_exit_gate_v3,
    "boss_decor_cave_gate_v1": _cave_gate_v1,
    "boss_decor_cave_gate_v2": _cave_gate_v2,
    "boss_decor_cave_gate_v3": _cave_gate_v3,
    "boss_decor_pylon_conduit_v1": _pylon_conduit_v1,
    "boss_decor_pylon_conduit_v2": _pylon_conduit_v2,
    "boss_decor_pylon_conduit_v3": _pylon_conduit_v3,
    "boss_decor_summoning_pedestal_v1": _summoning_pedestal_v1,
    "boss_decor_summoning_pedestal_v2": _summoning_pedestal_v2,
    "boss_decor_summoning_pedestal_v3": _summoning_pedestal_v3,
    "boss_decor_yog_shrine_v1": _yog_shrine_v1,
    "boss_decor_yog_shrine_v2": _yog_shrine_v2,
    "boss_decor_yog_shrine_v3": _yog_shrine_v3,
    "boss_decor_candle_cluster_v1": _candle_cluster_v1,
    "boss_decor_candle_cluster_v2": _candle_cluster_v2,
    "boss_decor_candle_cluster_v3": _candle_cluster_v3,
    "boss_decor_sewer_barrel_v1": _sewer_barrel_v1,
    "boss_decor_sewer_barrel_v2": _sewer_barrel_v2,
    "boss_decor_sewer_barrel_v3": _sewer_barrel_v3,
}

#: kulcs -> (elem, régió/szoba, SPD-forrás, variáns leírás)
BOSS_DECOR_PROP_INFO = {
    "boss_decor_goo_nest_v1": (
        "Goo-fészek", "5. szint - SewerBossLevel, GooBossRoom (GooNest 4x4/5x5)",
        "GooBossRoom.GooNest (CustomTilemap, sewer_boss.png), setupGooNest()",
        "Alacsony nyálkadomb hat bugyborékoló gömbbel, kőperemmel és csontokkal."),
    "boss_decor_goo_nest_v2": (
        "Goo-fészek", "5. szint - SewerBossLevel, GooBossRoom (GooNest 4x4/5x5)",
        "GooBossRoom.GooNest (CustomTilemap, sewer_boss.png), setupGooNest()",
        "Kráterszerű fészek nyálkatóval, tíz kőből álló peremmel és négy petével."),
    "boss_decor_goo_nest_v3": (
        "Goo-fészek", "5. szint - SewerBossLevel, GooBossRoom (GooNest 4x4/5x5)",
        "GooBossRoom.GooNest (CustomTilemap, sewer_boss.png), setupGooNest()",
        "Magas nyálkadomb központi oszloppal, három csáppal és koponyával."),
    "boss_decor_sewer_exit_v1": (
        "csatorna-boss kijárat", "5. szint - SewerBossLevel, SewerBossExitRoom",
        "SewerBossExitRoom.SewerExit (3x3) + SewerExitOverhang (3x2), LOCKED_EXIT",
        "Kerek vaskarikás fedél keresztráccsal, nyolc rivettel és állvánnyal."),
    "boss_decor_sewer_exit_v2": (
        "csatorna-boss kijárat", "5. szint - SewerBossLevel, SewerBossExitRoom",
        "SewerBossExitRoom.SewerExit (3x3) + SewerExitOverhang (3x2), LOCKED_EXIT",
        "Négyzetes rácsfedél zárókerékkel, rivetekkel és kifolyó csővel."),
    "boss_decor_sewer_exit_v3": (
        "csatorna-boss kijárat", "5. szint - SewerBossLevel, SewerBossExitRoom",
        "SewerBossExitRoom.SewerExit (3x3) + SewerExitOverhang (3x2), LOCKED_EXIT",
        "Boltíves csatornakijárat ráccsal és szelepkerékkel."),
    "boss_decor_prison_exit_gate_v1": (
        "börtön-boss kijárat", "10. szint - PrisonBossLevel (ExitVisual 14x11)",
        "PrisonBossLevel.ExitVisual + ExitVisualWalls (prison_exit.png), setMapEnd()",
        "Vaskapus kőpillérekkel, hét hegyes rácsrúddal, zárlemezzel és lánccal."),
    "boss_decor_prison_exit_gate_v2": (
        "börtön-boss kijárat", "10. szint - PrisonBossLevel (ExitVisual 14x11)",
        "PrisonBossLevel.ExitVisual + ExitVisualWalls (prison_exit.png), setMapEnd()",
        "Kétszárnyú nehéz kapu vasabroncsokkal, szegélyszögekkel és koponyával."),
    "boss_decor_prison_exit_gate_v3": (
        "börtön-boss kijárat", "10. szint - PrisonBossLevel (ExitVisual 14x11)",
        "PrisonBossLevel.ExitVisual + ExitVisualWalls (prison_exit.png), setMapEnd()",
        "Sérült kapu elgörbült rácsrudakkal, omladékkal, lánccal és koponyával."),
    "boss_decor_cave_gate_v1": (
        "barlangi boss-kapu", "15. szint - CavesBossLevel.gate (5x1 CUSTOM_DECO)",
        "CavesBossLevel.gate Rect(14,13,19,14), ArenaVisuals gate tiles 32-44",
        "Ép törpe fémkapu-lemez tíz rivettel, fogaskerékkel és rúnazárral."),
    "boss_decor_cave_gate_v2": (
        "barlangi boss-kapu", "15. szint - CavesBossLevel.gate (5x1 CUSTOM_DECO)",
        "CavesBossLevel.gate Rect(14,13,19,14), ArenaVisuals gate tiles 32-44",
        "Repedt törpe kapu két fogaskerékkel, csővezetékkel és karral."),
    "boss_decor_cave_gate_v3": (
        "barlangi boss-kapu", "15. szint - CavesBossLevel.gate (5x1 CUSTOM_DECO)",
        "CavesBossLevel.gate Rect(14,13,19,14), ArenaVisuals gate tiles 32-44",
        "Letört kapudarab szakadt lemezzel, kiálló vasakkal, omladékkal és fogaskerékkel."),
    "boss_decor_pylon_conduit_v1": (
        "pilon-vezeték csomópont", "15. szint - CavesBossLevel (INACTIVE_TRAP / PylonEnergy)",
        "CavesBossLevel.ArenaVisuals (wires tile 37), PylonEnergy, DM300.move()",
        "Padlóba süllyesztett tekercs-nódus négy kábellel és szigetelőkkel."),
    "boss_decor_pylon_conduit_v2": (
        "pilon-vezeték csomópont", "15. szint - CavesBossLevel (INACTIVE_TRAP / PylonEnergy)",
        "CavesBossLevel.ArenaVisuals (wires tile 37), PylonEnergy, DM300.move()",
        "Elosztódoboz három kábellel, műszerrel, karral és szellőzőkkel."),
    "boss_decor_pylon_conduit_v3": (
        "pilon-vezeték csomópont", "15. szint - CavesBossLevel (INACTIVE_TRAP / PylonEnergy)",
        "CavesBossLevel.ArenaVisuals (wires tile 37), PylonEnergy, DM300.move()",
        "Repedt padlónódus kristálymaggal, négy vezetékkel és bilincsekkel."),
    "boss_decor_summoning_pedestal_v1": (
        "idézõ talapzat", "20. szint - CityBossLevel.pedestals[4] (PEDESTAL)",
        "CityBossLevel.pedestals, getSummoningPos(), CustomGroundVisuals (13*8+4)",
        "Kétlépcsős kőtalapzat rúnagyűrűvel, gömbmaggal és négy gyertyával."),
    "boss_decor_summoning_pedestal_v2": (
        "idézõ talapzat", "20. szint - CityBossLevel.pedestals[4] (PEDESTAL)",
        "CityBossLevel.pedestals, getSummoningPos(), CustomGroundVisuals (13*8+4)",
        "Törpe faragású talapzat négy koponyával, láncokkal és rúnakoronggal."),
    "boss_decor_summoning_pedestal_v3": (
        "idézõ talapzat", "20. szint - CityBossLevel.pedestals[4] (PEDESTAL)",
        "CityBossLevel.pedestals, getSummoningPos(), CustomGroundVisuals (13*8+4)",
        "Obeliszk-talapzat rúnaplakettekkel, csúcsdísszel és négy gyertyával."),
    "boss_decor_yog_shrine_v1": (
        "Yog-Dzewa-szentély", "25. szint - HallsBossLevel (CenterPieceVisuals 9x8)",
        "HallsBossLevel.CenterPieceVisuals + CenterPieceWalls (halls_special.png)",
        "Húsos oltárdomb négy csáppal, központi szemmel, bordákkal és gyertyákkal."),
    "boss_decor_yog_shrine_v2": (
        "Yog-Dzewa-szentély", "25. szint - HallsBossLevel (CenterPieceVisuals 9x8)",
        "HallsBossLevel.CenterPieceVisuals + CenterPieceWalls (halls_special.png)",
        "Kőszentély csáposzlopokkal, rúnagyűrűvel, szemmel és láncokkal."),
    "boss_decor_yog_shrine_v3": (
        "Yog-Dzewa-szentély", "25. szint - HallsBossLevel (CenterPieceVisuals 9x8)",
        "HallsBossLevel.CenterPieceVisuals + CenterPieceWalls (halls_special.png)",
        "Élő hústömeg öt csáppal, fogakkal teli szájjal és szemmel."),
    "boss_decor_candle_cluster_v1": (
        "amulett-gyertyakör", "26. szint - LastLevel (CustomFloor, CANDLES 7x7)",
        "LastLevel.CustomFloor CANDLES, AMULET_POS = 12*WIDTH + MID",
        "Hét különböző magasságú gyertya viasztalpon, viaszcseppekkel."),
    "boss_decor_candle_cluster_v2": (
        "amulett-gyertyakör", "26. szint - LastLevel (CustomFloor, CANDLES 7x7)",
        "LastLevel.CustomFloor CANDLES, AMULET_POS = 12*WIDTH + MID",
        "Háromágú gyertyatartó öt gyertyával, viaszcseppekkel és talpgyűrűvel."),
    "boss_decor_candle_cluster_v3": (
        "amulett-gyertyakör", "26. szint - LastLevel (CustomFloor, CANDLES 7x7)",
        "LastLevel.CustomFloor CANDLES, AMULET_POS = 12*WIDTH + MID",
        "Rituális gyertyakör kőlapon rúnagyűrűvel, koponyával és viasztócsával."),
    "boss_decor_sewer_barrel_v1": (
        "csatorna-hordó", "Csatorna (sewers) - regionális díszlet (SPD Storage barrel)",
        "SewerLevel regionális díszlet: levels.sewerlevel.region_deco_name = Storage barrel",
        "Álló raktárhordó dongákkal, három vaspánttal, rivetekkel és csappal."),
    "boss_decor_sewer_barrel_v2": (
        "csatorna-hordó", "Csatorna (sewers) - regionális díszlet (SPD Storage barrel)",
        "SewerLevel regionális díszlet: levels.sewerlevel.region_deco_name = Storage barrel",
        "Nyitott hordó félrebillent fedéllel, vaspántokkal, kötéltekerccsel és csappal."),
    "boss_decor_sewer_barrel_v3": (
        "csatorna-hordó", "Csatorna (sewers) - regionális díszlet (SPD Storage barrel)",
        "SewerLevel regionális díszlet: levels.sewerlevel.region_deco_name = Storage barrel",
        "Törött, megdőlt hordó kifolyt tócsával, szétszórt dongákkal és pánttal."),
}

#: elem -> a három variáns kulcsa (a katalógus és a válogatás sorrendje).
BOSS_DECOR_PROP_GROUPS = {
    "goo_nest": ("boss_decor_goo_nest_v1", "boss_decor_goo_nest_v2", "boss_decor_goo_nest_v3"),
    "sewer_exit": ("boss_decor_sewer_exit_v1", "boss_decor_sewer_exit_v2", "boss_decor_sewer_exit_v3"),
    "prison_exit_gate": ("boss_decor_prison_exit_gate_v1", "boss_decor_prison_exit_gate_v2",
                         "boss_decor_prison_exit_gate_v3"),
    "cave_gate": ("boss_decor_cave_gate_v1", "boss_decor_cave_gate_v2", "boss_decor_cave_gate_v3"),
    "pylon_conduit": ("boss_decor_pylon_conduit_v1", "boss_decor_pylon_conduit_v2",
                      "boss_decor_pylon_conduit_v3"),
    "summoning_pedestal": ("boss_decor_summoning_pedestal_v1", "boss_decor_summoning_pedestal_v2",
                           "boss_decor_summoning_pedestal_v3"),
    "yog_shrine": ("boss_decor_yog_shrine_v1", "boss_decor_yog_shrine_v2", "boss_decor_yog_shrine_v3"),
    "candle_cluster": ("boss_decor_candle_cluster_v1", "boss_decor_candle_cluster_v2",
                       "boss_decor_candle_cluster_v3"),
    "sewer_barrel": ("boss_decor_sewer_barrel_v1", "boss_decor_sewer_barrel_v2",
                     "boss_decor_sewer_barrel_v3"),
}

MIN_FACES = 200
#: Elemek, amelyeknél a felhasználó magasabb face-korlátot kért.
MIN_FACES_BY_ELEMENT = {"sewer_barrel": 250}


def min_faces_for(element: str) -> int:
    """Face lower bound of one element group (200, or 250 for the barrel)."""
    return MIN_FACES_BY_ELEMENT.get(element, MIN_FACES)


def has_boss_decor_prop(key: str) -> bool:
    """True when ``key`` is one of the generated boss-room decoration models."""
    return key in BOSS_DECOR_PROP_BUILDERS


def build_boss_decor_prop(key: str, color: Color = (180, 160, 130),
                          accent: Color | None = None) -> Mesh:
    """Build one generated boss-room decoration mesh by key (raises KeyError if unknown)."""
    builder = BOSS_DECOR_PROP_BUILDERS[key]
    return builder(color, accent)


def face_count(key: str, color: Color = (180, 160, 130),
               accent: Color | None = None) -> int:
    """Number of faces in one generated variant."""
    return len(build_boss_decor_prop(key, color, accent).faces)


def catalog(color: Color = (180, 160, 130),
            accent: Color | None = None) -> list[dict]:
    """Return one metadata record per generated model (order = groups)."""
    records: list[dict] = []
    for element, keys in BOSS_DECOR_PROP_GROUPS.items():
        for index, key in enumerate(keys, start=1):
            element_hu, room, source, desc = BOSS_DECOR_PROP_INFO[key]
            mesh = build_boss_decor_prop(key, color, accent)
            records.append({
                "key": key,
                "element": element,
                "element_hu": element_hu,
                "variant": index,
                "room": room,
                "source": source,
                "description": desc,
                "faces": len(mesh.faces),
                "vertices": len(mesh.vertices),
            })
    return records


__all__ = [
    "BOSS_DECOR_PROP_BUILDERS", "BOSS_DECOR_PROP_INFO", "BOSS_DECOR_PROP_GROUPS", "MIN_FACES",
    "MIN_FACES_BY_ELEMENT", "min_faces_for",
    "has_boss_decor_prop", "build_boss_decor_prop", "face_count", "catalog",
]
