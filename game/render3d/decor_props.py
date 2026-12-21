"""Hiányzó Shattered Pixel Dungeon 3.3.8 díszítőelemek voxel 3D modelljei.

Ez a modul KIZÁRÓLAG új díszítőelemeket tartalmaz, elemenként három
különböző példánnyal (``v1``, ``v2``, ``v3``).  Egyetlen korábbi
modellfájl (models.py, trap_models.py, creature_models.py, ...) sem
módosul: a meglévő modellek érintetlenek maradnak, és a renderer sem
hivatkozik még ezekre a kulcsokra.

A modellek a játék voxel 3D stílusát követik:
  * egy csempe = 1.0 egység, a tárgyak z = 0-ról indulnak,
  * a ``geometry`` primitívek (box, cylinder, cone, sphere, ring, wedge,
    octahedron) adják a tagolt, sok lapos felépítést,
  * a lángok, izzó részek ``glow`` értéket kapnak.

Minden példány legalább 200 face-ből áll (a katalógus generátor
``helper/decor_props_catalog.py`` ellenőrzi és számolja őket).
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
_COPPER = (168, 104, 62)
_GLASS = (126, 196, 214)
_STONE = (132, 126, 114)
_STONE_DARK = (84, 80, 72)
_STONE_LIGHT = (162, 156, 142)
_MOSS = (84, 104, 62)
_MOSS_DARK = (56, 72, 42)
_WOOD = (112, 82, 48)
_WOOD_DARK = (76, 54, 32)
_BONE = (224, 216, 198)
_BONE_DARK = (150, 140, 122)
_BREW = (88, 170, 96)
_BREW_GLOW = (140, 232, 122)
_COAL = (54, 42, 38)
_COAL_GLOW = (196, 84, 40)
_FLAME_OUT = (236, 104, 34)
_FLAME_MID = (255, 158, 48)
_FLAME_IN = (255, 222, 112)
_GOLD_ORE = (232, 190, 72)
_CRYSTAL = (116, 192, 232)
_CRYSTAL_LIGHT = (190, 230, 248)
_CLOTH_RED = (150, 42, 46)
_CLOTH_RED_DARK = (106, 28, 34)
_CLOTH_GOLD = (202, 166, 82)
_PIPE = (98, 102, 106)
_PIPE_DARK = (62, 66, 70)
_PIPE_LIGHT = (142, 146, 150)
_WATER = (98, 170, 190)
_WATER_DARK = (60, 104, 112)
_SILVER_ORE = (206, 212, 222)


def _glow(mesh: Mesh, amount: float = 0.55) -> Mesh:
    """Return the same geometry with every face marked as glowing."""
    return Mesh(list(mesh.vertices),
                [Face(f.indices, f.color, max(f.glow, amount)) for f in mesh.faces])


def _tint(color: Color, accent: Color | None, amount: float = 0.30) -> Color:
    """Mix the caller's colour into a base material (accent wins when set)."""
    if accent is not None:
        return tuple(int(color[i] * (1.0 - amount) + accent[i] * amount) for i in range(3))  # type: ignore[return-value]
    return color


def _chain(mesh: Mesh, x: float, y: float, z_top: float, z_bottom: float,
           radius: float = 0.040, width: float = 0.014,
           color: Color = _IRON_DARK) -> None:
    """Vertical chain of interlocked, alternating links touching both ends."""
    span = max(0.0, (z_top - z_bottom) - 2.0 * radius)
    count = max(2, int(round(span / (radius * 1.4))) + 1)
    step = span / (count - 1)
    for index in range(count):
        link = ring(radius, width, color, segments=8, z0=0.0).rotated_x(math.pi / 2)
        if index % 2:
            link = link.rotated_z(math.pi / 2)
        mesh.add(link, offset=(x, y, z_top - radius - index * step))


def _rock_point(center: tuple[float, float, float],
                radii: tuple[float, float, float],
                azimuth: float, elevation: float,
                sink: float = 0.86) -> tuple[float, float, float]:
    """Point on an ellipsoid rock, pulled ``sink`` of the way to its centre."""
    ce, se = math.cos(elevation), math.sin(elevation)
    return (center[0] + radii[0] * ce * math.cos(azimuth) * sink,
            center[1] + radii[1] * ce * math.sin(azimuth) * sink,
            center[2] + radii[2] * se * sink)


def _ore_piece(kind: str, size: float, color: Color) -> Mesh:
    """One ore chunk centred on the origin; kinds: cube, octa, plate, wedge."""
    if kind == "octa":
        mesh = octahedron(size, color, z0=-size * 1.55)
    elif kind == "plate":
        mesh = box(size * 1.5, size * 0.7, size * 0.40, color, z0=-size * 0.20)
    elif kind == "wedge":
        mesh = wedge(size, size * 0.8, size * 0.9, color, z0=-size * 0.45)
    else:
        mesh = box(size, size * 0.8, size * 0.75, color, z0=-size * 0.375)
    return _glow(mesh, 0.32)


def _stud_ore(mesh: Mesh, center: tuple[float, float, float],
              radii: tuple[float, float, float],
              pieces: tuple[tuple[str, float, float, float, float], ...],
              color: Color = _GOLD_ORE, sink: float = 1.0) -> None:
    """Embed ore chunks into a rock: (kind, azimuth, elevation, size, spin)."""
    for kind, azimuth, elevation, size, spin in pieces:
        chunk = _ore_piece(kind, size, color).rotated_z(spin)
        mesh.add(chunk, offset=_rock_point(center, radii, azimuth, elevation, sink))


def _moss_dabs(mesh: Mesh, spots: tuple[tuple[float, float, float, float], ...]) -> None:
    """Low moss cushions: (x, y, z0, radius)."""
    for mx, my, mz, mr in spots:
        mesh.add(sphere(mr, mr, mr * 0.55, _MOSS, segments=6, rings=2, z0=mz),
                 offset=(mx, my, 0.0))


# ---------------------------------------------------------------------------
# 1. Alkimiai katlan (Terrain.ALCHEMY, LaboratoryRoom)
# ---------------------------------------------------------------------------

def _alchemy_pot_v1(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Alkimiai katlan: kőgyűrűn álló vastag falú üst bugyborékoló főzettel."""
    iron = _tint(_IRON, accent, 0.15)
    mesh = Mesh()
    # Kőalap: nyolc határoló kő a katlan körül.
    for i in range(8):
        a = math.tau * i / 8 + 0.2
        mesh.add(box(0.16, 0.13, 0.10, shade(_STONE, 0.86 + 0.05 * (i % 3)), z0=0.0),
                 offset=(math.cos(a) * 0.33, math.sin(a) * 0.33, 0.0))
    # Katlan test: hasas gömb, alsó és felső övvel.
    mesh.add(sphere(0.33, 0.33, 0.27, iron, segments=12, rings=6, z0=0.10))
    mesh.add(ring(0.335, 0.030, _IRON_DARK, segments=16, z0=0.34))
    # Perem és a fortyogó főzet.
    mesh.add(cylinder(0.30, 0.07, _IRON_DARK, segments=14, z0=0.60))
    mesh.add(_glow(cylinder(0.255, 0.02, _tint(_BREW, accent, 0.25),
                            segments=14, z0=0.64), 0.35))
    # Buborékok a főzeten (öt darab, különböző méretben).
    bubbles = ((0.10, 0.05, 0.070), (-0.12, 0.08, 0.055), (0.02, -0.13, 0.062),
               (-0.08, -0.07, 0.045), (0.15, -0.04, 0.050))
    for bx, by, br in bubbles:
        mesh.add(_glow(sphere(br, br, br * 0.85, _tint(_BREW_GLOW, accent, 0.20),
                              segments=6, rings=3, z0=0.66), 0.5), offset=(bx, by, 0.0))
    # Három láb.
    for i in range(3):
        a = math.tau * i / 3 + 0.5
        mesh.add(cylinder(0.045, 0.14, _IRON_DARK, segments=6, z0=0.0),
                 offset=(math.cos(a) * 0.24, math.sin(a) * 0.24, 0.0))
    # Két fül a peremen.
    for sign in (-1, 1):
        hx = sign * 0.33
        mesh.add(box(0.06, 0.05, 0.10, _IRON_DARK, z0=0.52), offset=(hx, 0.0, 0.0))
        mesh.add(box(0.05, 0.16, 0.05, _IRON_DARK, z0=0.62), offset=(hx + sign * 0.02, 0.0, 0.0))
        mesh.add(box(0.05, 0.05, 0.08, _IRON_DARK, z0=0.56), offset=(hx + sign * 0.02, 0.07, 0.0))
    # Gőzfoszlányok.
    for sx, sz, sr in ((-0.08, 0.70, 0.05), (0.06, 0.74, 0.045), (0.0, 0.78, 0.035)):
        mesh.add(_glow(cone(sr, 0.14, (206, 214, 204), segments=5, z0=sz), 0.18),
                 offset=(sx, 0.0, 0.0))
    return mesh


def _alchemy_pot_v2(color: Color = _COPPER, accent: Color | None = None) -> Mesh:
    """Laboratóriumi lepárló: rézüst fapadon, lepárlócsővel és lombikkal."""
    mesh = Mesh()
    # Fapad: lap, négy láb, két merevítő.
    mesh.add(box(0.74, 0.56, 0.08, _WOOD, z0=0.14))
    mesh.add(box(0.78, 0.60, 0.03, _WOOD_DARK, z0=0.20))
    for sx in (-0.30, 0.30):
        for sy in (-0.22, 0.22):
            mesh.add(box(0.07, 0.07, 0.14, _WOOD_DARK, z0=0.0), offset=(sx, sy, 0.0))
    mesh.add(box(0.62, 0.04, 0.04, _WOOD_DARK, z0=0.06))
    # Rézüst: henger + has + fedél.
    mesh.add(cylinder(0.21, 0.26, _tint(_COPPER, accent, 0.20), segments=12, z0=0.20))
    mesh.add(sphere(0.23, 0.23, 0.10, _COPPER, segments=12, rings=4, z0=0.36))
    mesh.add(ring(0.225, 0.022, _BRASS, segments=14, z0=0.44))
    mesh.add(sphere(0.17, 0.17, 0.08, _BRASS, segments=12, rings=4, z0=0.50))
    # Hattyúnyak: három rövid csőszakasz és a függőleges hűtő.
    neck = cylinder(0.035, 0.22, _BRASS, segments=8, z0=0.0)
    mesh.add(neck.rotated_x(math.radians(68.0)).translated((0.14, -0.06, 0.56)))
    mesh.add(cylinder(0.050, 0.26, _BRASS, segments=8, z0=0.26))
    mesh.add(cylinder(0.036, 0.12, _BRASS_DARK, segments=8, z0=0.14),
             offset=(0.20, -0.10, 0.0))
    mesh.add(cone(0.045, 0.08, _BRASS, segments=6, z0=0.08),
             offset=(0.20, -0.10, 0.0))
    # Két lombik a padon.
    for lx, ly, lz in ((0.28, 0.10, 0.22), (-0.26, 0.12, 0.22)):
        mesh.add(sphere(0.075, 0.075, 0.095, _GLASS, segments=8, rings=4, z0=lz),
                 offset=(lx, ly, 0.0))
        mesh.add(cylinder(0.028, 0.07, _GLASS, segments=6, z0=lz + 0.17),
                 offset=(lx, ly, 0.0))
        mesh.add(_glow(sphere(0.045, 0.045, 0.035, _BREW, segments=6, rings=2,
                              z0=lz + 0.02), 0.30), offset=(lx, ly, 0.0))
    # Szelepkerék és nyomásmérő a csövön.
    mesh.add(cylinder(0.040, 0.028, _BRASS_DARK, segments=10, z0=0.0)
             .rotated_x(math.pi / 2).translated((0.14, -0.18, 0.48)))
    mesh.add(ring(0.070, 0.016, _BRASS, segments=10, z0=0.0)
             .rotated_x(math.radians(84.0)).translated((0.14, -0.20, 0.48)))
    # Gőz és szikrák.
    for gx, gz, gr in ((-0.05, 0.66, 0.04), (0.05, 0.70, 0.035), (0.0, 0.74, 0.03)):
        mesh.add(_glow(cone(gr, 0.12, (206, 214, 204), segments=5, z0=gz), 0.16),
                 offset=(gx, 0.0, 0.0))
    return mesh


def _alchemy_pot_v3(color: Color = _IRON_DARK, accent: Color | None = None) -> Mesh:
    """Kőtalapzatos rúnás üst: sarokoszlopok, vésett talapzat, merőkanál."""
    mesh = Mesh()
    # Lépcsős kőtalapzat.
    mesh.add(box(0.80, 0.80, 0.10, shade(_STONE, 0.86), z0=0.0))
    mesh.add(box(0.66, 0.66, 0.10, _STONE, z0=0.10))
    mesh.add(box(0.58, 0.58, 0.04, _STONE_LIGHT, z0=0.20))
    # Négy sarokoszlop rúnákkal.
    for sx in (-0.34, 0.34):
        for sy in (-0.34, 0.34):
            mesh.add(cylinder(0.060, 0.34, _STONE, segments=6, z0=0.02),
                     offset=(sx, sy, 0.0))
            mesh.add(box(0.11, 0.11, 0.05, _STONE_DARK, z0=0.36), offset=(sx, sy, 0.0))
            mesh.add(_glow(box(0.035, 0.035, 0.06, _BREW_GLOW, z0=0.18), 0.4),
                     offset=(sx, sy, 0.0))
    # Üst: alsó has, felső henger, perem.
    mesh.add(sphere(0.27, 0.27, 0.16, _IRON, segments=12, rings=5, z0=0.18))
    mesh.add(cylinder(0.25, 0.20, _IRON_DARK, segments=14, z0=0.40))
    mesh.add(ring(0.27, 0.028, _BRASS_DARK, segments=16, z0=0.58))
    mesh.add(_glow(cylinder(0.215, 0.02, _BREW, segments=14, z0=0.605), 0.35))
    # Négy buborék.
    for bx, by, br in ((0.09, 0.05, 0.055), (-0.10, 0.07, 0.048),
                       (0.0, -0.11, 0.052), (-0.07, -0.06, 0.040)):
        mesh.add(_glow(sphere(br, br, br * 0.85, _BREW_GLOW, segments=6, rings=3,
                              z0=0.62), 0.5), offset=(bx, by, 0.0))
    # Merőkanál: nyél és kanál.
    mesh.add(cylinder(0.022, 0.50, _WOOD, segments=6, z0=0.0)
             .rotated_y(math.radians(28.0)).translated((0.10, -0.06, 0.64)))
    mesh.add(sphere(0.070, 0.070, 0.045, _IRON_LIGHT, segments=8, rings=3, z0=0.60),
             offset=(-0.12, -0.04, 0.0))
    # Két oldalfül.
    for sign in (-1, 1):
        mesh.add(box(0.05, 0.16, 0.08, _BRASS_DARK, z0=0.46),
                 offset=(sign * 0.28, 0.0, 0.0))
        mesh.add(box(0.05, 0.05, 0.12, _BRASS_DARK, z0=0.42),
                 offset=(sign * 0.31, 0.0, 0.0))
    # Két gőzcsóva.
    for gx, gz, gr in ((-0.06, 0.66, 0.045), (0.07, 0.70, 0.035)):
        mesh.add(_glow(cone(gr, 0.13, (206, 214, 204), segments=5, z0=gz), 0.16),
                 offset=(gx, 0.0, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# 2. Csatornacső (SewerPipeRoom, SewerLevel REGION_DECO)
# ---------------------------------------------------------------------------

def _wall_slab(mesh: Mesh, height: float = 0.78, width: float = 0.86,
               y: float = 0.34) -> None:
    """Stone-brick wall slab the pipes come out of (stands on the ground)."""
    mesh.add(box(width, 0.10, height, _STONE_DARK, z0=0.0), offset=(0.0, y, 0.0))
    mesh.add(box(width + 0.06, 0.15, 0.05, _STONE_LIGHT, z0=height),
             offset=(0.0, y, 0.0))
    rows, cols = 4, 4
    brick_w = (width - 0.06) / cols - 0.018
    brick_h = (height - 0.06) / rows - 0.022
    for row in range(rows):
        shift = 0.0 if row % 2 == 0 else (brick_w + 0.018) / 2
        for col in range(cols):
            bx = -width / 2 + 0.03 + brick_w / 2 + col * (brick_w + 0.018) + shift
            if bx + brick_w / 2 > width / 2 - 0.02:
                continue
            tone = shade(_STONE, 0.84 + 0.08 * ((row + col) % 3))
            mesh.add(box(brick_w, 0.030, brick_h, tone,
                         z0=0.03 + row * (brick_h + 0.022)),
                     offset=(bx, y - 0.055, 0.0))


def _wall_pipe(mesh: Mesh, x: float, z_center: float, radius: float,
               y_wall: float = 0.34, length: float = 0.42) -> float:
    """Horizontal pipe sticking out of the wall towards the viewer (-y).

    Returns the mouth's y coordinate.
    """
    start_y = y_wall + 0.06
    mouth_y = start_y - length
    mesh.add(cylinder(radius, length, _PIPE, segments=12, z0=0.0)
             .rotated_x(math.pi / 2), offset=(x, start_y, z_center))
    for fy, color, size in ((y_wall - 0.04, _PIPE_DARK, radius + 0.040),
                            (mouth_y + 0.045, _PIPE_DARK, radius + 0.030),
                            (mouth_y, _PIPE_LIGHT, radius + 0.016)):
        mesh.add(ring(size, 0.022, color, segments=12, z0=0.0).rotated_x(math.pi / 2),
                 offset=(x, fy, z_center))
    for i in range(4):
        a = math.tau * i / 4 + math.pi / 4
        mesh.add(box(0.024, 0.024, 0.024, _PIPE_LIGHT,
                     z0=z_center + math.sin(a) * (radius + 0.040) - 0.012),
                 offset=(x + math.cos(a) * (radius + 0.040), y_wall - 0.04, 0.0))
    # Konzol a cső alatt, a falból kiindulva.
    back_y = y_wall - 0.05
    front_y = mouth_y + 0.02
    mesh.add(box(0.07, back_y - front_y, 0.045, _IRON_DARK,
                 z0=z_center - radius - 0.035),
             offset=(x, (back_y + front_y) / 2, 0.0))
    return mouth_y


def _water_stream(mesh: Mesh, x: float, mouth_y: float, mouth_z: float,
                  floor_z: float = 0.02, stub_radius: float = 0.045,
                  color: Color = _WATER) -> None:
    """Water pouring out of the pipe mouth and falling down to ``floor_z``."""
    mesh.add(_glow(cylinder(stub_radius, 0.075, color, segments=8, z0=0.0)
                   .rotated_x(math.pi / 2), 0.25),
             offset=(x, mouth_y + 0.015, mouth_z - 0.020))
    top = mouth_z - 0.020
    fall_y = mouth_y - 0.060
    mesh.add(_glow(cylinder(stub_radius * 0.93, top - floor_z, color, segments=8,
                            z0=floor_z), 0.25), offset=(x, fall_y, 0.0))
    mesh.add(_glow(cylinder(stub_radius * 1.55, 0.10, color, segments=8,
                            z0=floor_z), 0.25), offset=(x, fall_y, 0.0))


def _sewer_pipe_v1(color: Color = _PIPE, accent: Color | None = None) -> Mesh:
    """Falból oldalra kiálló cső, kifolyó vízsugárral és tócsával."""
    mesh = Mesh()
    _wall_slab(mesh)
    mouth_y = _wall_pipe(mesh, 0.0, 0.50, 0.085)
    _water_stream(mesh, 0.0, mouth_y, 0.50, floor_z=0.02)
    mesh.add(cylinder(0.27, 0.03, _WATER_DARK, segments=14, z0=0.0),
             offset=(0.0, mouth_y - 0.075, 0.0))
    for dx, dy in ((0.075, -0.02), (-0.070, 0.010)):
        mesh.add(_glow(sphere(0.030, 0.030, 0.022, _WATER, segments=6, rings=2,
                              z0=0.02), 0.25), offset=(dx, mouth_y - 0.06 + dy, 0.0))
    _moss_dabs(mesh, ((0.34, 0.27, 0.0, 0.075), (-0.33, 0.27, 0.0, 0.065),
                      (-0.30, 0.30, 0.76, 0.060), (0.14, -0.09, 0.0, 0.050)))
    return mesh


def _sewer_pipe_v2(color: Color = _PIPE, accent: Color | None = None) -> Mesh:
    """Falból kiálló cső kőmedencébe folyó vízzel és szelepkerékkel."""
    mesh = Mesh()
    _wall_slab(mesh, height=0.74)
    mouth_y = _wall_pipe(mesh, 0.0, 0.46, 0.080)
    # Szelepkerék a cső tetején: szár, agy és négy küllő.
    wheel_y, wheel_z = -0.14, 0.560
    mesh.add(cylinder(0.032, 0.045, _BRASS_DARK, segments=8, z0=0.52),
             offset=(0.0, wheel_y, 0.0))
    mesh.add(ring(0.095, 0.020, _BRASS, segments=12, z0=wheel_z),
             offset=(0.0, wheel_y, 0.0))
    for i in range(4):
        a = math.tau * i / 4 + 0.4
        mesh.add(box(0.090, 0.022, 0.018, _BRASS_DARK, z0=wheel_z - 0.004).rotated_z(a),
                 offset=(0.0, wheel_y, 0.0))
    # Kőmedence a talpon, a vízsugár alatt.
    basin_y = mouth_y - 0.06
    mesh.add(cylinder(0.21, 0.09, _STONE_DARK, segments=12, z0=0.0),
             offset=(0.0, basin_y, 0.0))
    mesh.add(cylinder(0.15, 0.025, _WATER_DARK, segments=12, z0=0.075),
             offset=(0.0, basin_y, 0.0))
    mesh.add(ring(0.225, 0.040, _STONE, segments=14, z0=0.085),
             offset=(0.0, basin_y, 0.0))
    _water_stream(mesh, 0.0, mouth_y, 0.46, floor_z=0.08)
    _moss_dabs(mesh, ((0.33, 0.27, 0.0, 0.070), (-0.32, 0.27, 0.0, 0.060),
                      (0.30, 0.28, 0.72, 0.055), (-0.19, basin_y + 0.06, 0.0, 0.050)))
    return mesh


def _sewer_pipe_v3(color: Color = _PIPE, accent: Color | None = None) -> Mesh:
    """Két falból kiálló cső (nagy és kicsi) kővályúba folyó vízzel."""
    mesh = Mesh()
    _wall_slab(mesh, height=0.80)
    big_mouth = _wall_pipe(mesh, -0.17, 0.54, 0.075)
    _wall_pipe(mesh, 0.17, 0.36, 0.050)
    # Alacsony kővályú a talpon: keret, benne a víz, tetején a perem.
    trough_y = -0.20
    for sx in (-0.22, 0.0, 0.22):
        mesh.add(box(0.22, 0.05, 0.06, _STONE_DARK, z0=0.0),
                 offset=(sx, trough_y - 0.145, 0.0))
        mesh.add(box(0.22, 0.05, 0.06, _STONE_DARK, z0=0.0),
                 offset=(sx, trough_y + 0.145, 0.0))
        mesh.add(box(0.22, 0.05, 0.07, _STONE, z0=0.06),
                 offset=(sx, trough_y - 0.145, 0.0))
        mesh.add(box(0.22, 0.05, 0.07, _STONE, z0=0.06),
                 offset=(sx, trough_y + 0.145, 0.0))
    for sx in (-0.305, 0.305):
        mesh.add(box(0.05, 0.24, 0.06, _STONE_DARK, z0=0.0), offset=(sx, trough_y, 0.0))
        mesh.add(box(0.05, 0.24, 0.07, _STONE, z0=0.06), offset=(sx, trough_y, 0.0))
    mesh.add(box(0.56, 0.24, 0.05, _WATER_DARK, z0=0.06), offset=(0.0, trough_y, 0.0))
    _water_stream(mesh, -0.17, big_mouth, 0.54, floor_z=0.095, stub_radius=0.045)
    _water_stream(mesh, 0.17, big_mouth, 0.36, floor_z=0.095, stub_radius=0.030)
    _moss_dabs(mesh, ((0.34, 0.27, 0.0, 0.070), (-0.34, 0.27, 0.0, 0.060),
                      (0.31, -0.35, 0.0, 0.050), (-0.28, 0.29, 0.77, 0.055)))
    return mesh


# ---------------------------------------------------------------------------
# 3. Barlangi cseppkő (Caves REGION_DECO, CavesFissureRoom)
# ---------------------------------------------------------------------------

def _stalagmite_v1(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Fő cseppkő két kísérővel, kőtörmelékkel és mohával."""
    rock = _tint((118, 110, 102), accent, 0.18)
    mesh = Mesh()
    # Fő cseppkő: alap, törzs, közbülső gyűrű, csúcs.
    mesh.add(cylinder(0.17, 0.10, shade(rock, 0.78), segments=10, z0=0.0))
    mesh.add(cone(0.155, 0.40, rock, segments=10, z0=0.08))
    mesh.add(cylinder(0.105, 0.22, shade(rock, 0.94), segments=10, z0=0.34))
    mesh.add(cone(0.100, 0.34, shade(rock, 1.06), segments=8, z0=0.54))
    mesh.add(cone(0.055, 0.22, shade(rock, 1.14), segments=6, z0=0.82))
    # Két oldalsó cseppkő.
    for sx, sy, h, r in ((0.26, 0.10, 0.36, 0.085), (-0.22, 0.18, 0.30, 0.075)):
        mesh.add(cylinder(r * 1.25, 0.06, shade(rock, 0.78), segments=8, z0=0.0),
                 offset=(sx, sy, 0.0))
        mesh.add(cone(r, h, shade(rock, 0.92), segments=8, z0=0.05),
                 offset=(sx, sy, 0.0))
        mesh.add(cone(r * 0.55, h * 0.60, shade(rock, 1.10), segments=6, z0=0.05 + h * 0.80),
                 offset=(sx, sy, 0.0))
    # Kis cseppkő a hátsó sarokban.
    mesh.add(cylinder(0.055, 0.05, shade(rock, 0.80), segments=6, z0=0.0),
             offset=(-0.06, -0.22, 0.0))
    mesh.add(cone(0.05, 0.20, shade(rock, 0.96), segments=6, z0=0.04),
             offset=(-0.06, -0.22, 0.0))
    # Kőtörmelék és mohapamacsok.
    for px, py, pw, ph in ((0.10, -0.26, 0.11, 0.06), (-0.30, -0.06, 0.09, 0.05),
                           (0.34, -0.12, 0.08, 0.05)):
        mesh.add(box(pw, pw * 0.8, ph, shade(rock, 0.84), z0=0.0), offset=(px, py, 0.0))
    for mx, my, mr in ((0.20, -0.14, 0.060), (-0.18, 0.10, 0.050)):
        mesh.add(sphere(mr, mr, mr * 0.5, _MOSS, segments=6, rings=2, z0=0.01),
                 offset=(mx, my, 0.0))
    return mesh


def _stalagmite_v2(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Kristálymagos cseppkőfürt: hét talpig érő cseppkő, kristályokkal."""
    rock = _tint((112, 106, 100), accent, 0.18)
    mesh = Mesh()
    # Három nagy cseppkő: talpgyűrű és egyetlen, a talajtól a csúcsig érő kúp.
    for sx, sy, h, r in ((0.0, 0.0, 0.86, 0.150), (0.24, 0.12, 0.64, 0.115),
                         (-0.20, -0.14, 0.52, 0.100)):
        mesh.add(cylinder(r * 1.35, 0.08, shade(rock, 0.78), segments=9, z0=0.0),
                 offset=(sx, sy, 0.0))
        mesh.add(cone(r, h, rock, segments=9, z0=0.0), offset=(sx, sy, 0.0))
        # Vállperem: a nagykúpba olvadó, kicsit kiugró felső kúp.
        mesh.add(cone(r * 0.62, h * 0.55, shade(rock, 1.08), segments=7, z0=h * 0.40),
                 offset=(sx, sy, 0.0))
    # Négy kis cseppkő, mind a talajról indul.
    for sx, sy, h, r in ((0.34, -0.10, 0.30, 0.058), (-0.32, 0.10, 0.26, 0.052),
                         (0.06, -0.30, 0.22, 0.048), (-0.08, 0.32, 0.28, 0.050)):
        mesh.add(cylinder(r * 1.35, 0.05, shade(rock, 0.80), segments=7, z0=0.0),
                 offset=(sx, sy, 0.0))
        mesh.add(cone(r, h, shade(rock, 0.94), segments=7, z0=0.0), offset=(sx, sy, 0.0))
    # Kristályok a cseppkövek tövébe ágyazva, a talpon állva.
    for cx, cy, cr, spin in ((0.11, 0.05, 0.062, 0.0), (-0.09, -0.06, 0.052, 0.5),
                             (0.20, -0.02, 0.045, 0.9), (-0.04, 0.12, 0.040, 0.3)):
        crystal = octahedron(cr, _CRYSTAL if cr > 0.05 else _CRYSTAL_LIGHT, z0=0.0)
        mesh.add(_glow(crystal.rotated_z(spin), 0.45), offset=(cx, cy, 0.0))
    # Törmelék a talpon.
    for px, py in ((0.12, 0.26), (-0.28, -0.18), (0.26, 0.20)):
        mesh.add(box(0.09, 0.08, 0.05, shade(rock, 0.82), z0=0.0), offset=(px, py, 0.0))
    return mesh


def _stalagmite_v3(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Lapos kőtalpon álló cseppkőcsoport hat cseppkővel."""
    rock = _tint((122, 114, 104), accent, 0.18)
    mesh = Mesh()
    # Lapos kőplatform és szegélykövek.
    mesh.add(box(0.80, 0.74, 0.07, shade(rock, 0.74), z0=0.0))
    for i in range(6):
        a = math.tau * i / 6 + 0.3
        mesh.add(box(0.13, 0.10, 0.08, shade(rock, 0.86 + 0.04 * (i % 2)), z0=0.05),
                 offset=(math.cos(a) * 0.34, math.sin(a) * 0.32, 0.0))
    # Hat cseppkő (különböző magasságokkal).
    spikes = ((0.0, 0.0, 0.46, 0.12), (0.20, 0.10, 0.34, 0.09),
              (-0.18, 0.14, 0.32, 0.085), (-0.16, -0.16, 0.28, 0.08),
              (0.18, -0.16, 0.26, 0.075), (0.02, 0.24, 0.22, 0.07))
    for sx, sy, h, r in spikes:
        mesh.add(cylinder(r * 1.30, 0.05, shade(rock, 0.80), segments=6, z0=0.06),
                 offset=(sx, sy, 0.0))
        mesh.add(cone(r, h * 0.66, shade(rock, 0.94), segments=7, z0=0.10),
                 offset=(sx, sy, 0.0))
        mesh.add(cone(r * 0.58, h * 0.40, shade(rock, 1.10), segments=5,
                      z0=0.10 + h * 0.60), offset=(sx, sy, 0.0))
    # Kőpúp a fő cseppkő tövén.
    mesh.add(sphere(0.10, 0.09, 0.07, shade(rock, 0.88), segments=8, rings=3, z0=0.06),
             offset=(-0.20, 0.02, 0.0))
    # Moha és kavicsok.
    for mx, my, mr in ((0.26, 0.02, 0.055), (-0.26, -0.04, 0.050)):
        mesh.add(sphere(mr, mr, mr * 0.5, _MOSS, segments=6, rings=2, z0=0.09),
                 offset=(mx, my, 0.0))
    for px, py in ((0.30, 0.22), (-0.28, 0.24), (0.04, -0.30)):
        mesh.add(box(0.07, 0.06, 0.04, shade(rock, 0.86), z0=0.07), offset=(px, py, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# 4. Bányakőzet ércerekkel (MiningLevel MINE_BOULDER / MINE_CRYSTAL)
# ---------------------------------------------------------------------------

def _mine_boulder_v1(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Aranyérces nagykőzet hét különböző aranyércdarabbal."""
    rock = _tint((112, 106, 98), accent, 0.18)
    mesh = Mesh()
    center, radii = (0.0, 0.0, 0.33), (0.33, 0.30, 0.27)
    # Alap és a fő kőtömb.
    mesh.add(cylinder(0.40, 0.06, shade(rock, 0.72), segments=12, z0=0.0))
    mesh.add(sphere(radii[0], radii[1], radii[2], rock, segments=12, rings=6, z0=0.06))
    mesh.add(sphere(0.20, 0.18, 0.17, shade(rock, 0.90), segments=9, rings=4, z0=0.34),
             offset=(0.13, 0.06, 0.0))
    mesh.add(sphere(0.16, 0.15, 0.13, shade(rock, 0.82), segments=8, rings=4, z0=0.10),
             offset=(-0.20, -0.10, 0.0))
    # Hét aranyércdarab: más-más nagyság, forma és pozíció.
    _stud_ore(mesh, center, radii, (
        ("cube", math.radians(-135), 0.785, 0.095, 0.25),
        ("octa", math.radians(-105), 0.26, 0.075, 0.0),
        ("plate", math.radians(-165), 0.785, 0.080, 0.70),
        ("cube", math.radians(-75), 0.26, 0.065, 0.95),
        ("wedge", math.radians(-135), 0.26, 0.085, 0.15),
        ("octa", math.radians(-105), 0.785, 0.055, 0.0),
        ("plate", math.radians(-165), 0.26, 0.070, 1.20),
    ))
    # Szilánkok és törmelék a talpon.
    for px, py, pw in ((0.32, -0.20, 0.10), (-0.30, 0.22, 0.09), (0.16, 0.30, 0.08),
                       (-0.06, -0.34, 0.07)):
        mesh.add(wedge(pw, pw * 0.8, 0.07, shade(rock, 0.86), z0=0.06),
                 offset=(px, py, 0.0))
    for px, py in ((-0.32, -0.24), (0.34, 0.16)):
        mesh.add(box(0.08, 0.07, 0.05, shade(rock, 0.80), z0=0.06), offset=(px, py, 0.0))
    return mesh


def _mine_boulder_v2(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Kristálykibúvásos kőzet ragyogó kristályokkal és hat aranyércdarabbal."""
    rock = _tint((104, 100, 96), accent, 0.18)
    mesh = Mesh()
    center, radii = (0.0, 0.0, 0.31), (0.31, 0.28, 0.25)
    mesh.add(cylinder(0.38, 0.06, shade(rock, 0.72), segments=12, z0=0.0))
    mesh.add(sphere(radii[0], radii[1], radii[2], rock, segments=12, rings=6, z0=0.06))
    mesh.add(sphere(0.19, 0.18, 0.16, shade(rock, 0.88), segments=9, rings=4, z0=0.30),
             offset=(-0.12, 0.08, 0.0))
    # Kristálykibúvások a kő felületébe ágyazva.
    _stud_ore(mesh, center, radii, (
        ("octa", math.radians(-165), 0.26, 0.070, 0.0),
        ("wedge", math.radians(-75), 0.785, 0.060, 0.4),
        ("octa", math.radians(-120), 1.05, 0.058, 0.0),
        ("octa", math.radians(-90), 1.05, 0.050, 0.0),
        ("wedge", math.radians(-150), 1.05, 0.050, 0.8),
    ), color=_CRYSTAL)
    # Hat aranyércdarab: más-más nagyság, forma és pozíció.
    _stud_ore(mesh, center, radii, (
        ("cube", math.radians(-135), 0.26, 0.085, 0.30),
        ("plate", math.radians(-105), 0.785, 0.072, 0.90),
        ("octa", math.radians(-165), 0.785, 0.068, 0.0),
        ("cube", math.radians(-75), 0.26, 0.060, 0.55),
        ("wedge", math.radians(-135), 0.785, 0.076, 0.20),
        ("plate", math.radians(-105), 0.26, 0.062, 1.10),
    ))
    # Törmelék és szilánkok a talpon.
    for px, py in ((0.30, -0.18), (-0.30, 0.20), (0.12, 0.30), (-0.10, -0.32)):
        mesh.add(wedge(0.09, 0.08, 0.06, shade(rock, 0.86), z0=0.06),
                 offset=(px, py, 0.0))
    for px, py in ((0.34, 0.14), (-0.34, -0.20)):
        mesh.add(box(0.07, 0.07, 0.05, shade(rock, 0.80), z0=0.06), offset=(px, py, 0.0))
    return mesh


def _mine_boulder_v3(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Hasított bányakőzet csákányütés-nyomokkal, ezüst- és aranyércekkel."""
    rock = _tint((118, 110, 100), accent, 0.18)
    mesh = Mesh()
    center, radii = (0.0, 0.0, 0.32), (0.32, 0.29, 0.26)
    mesh.add(cylinder(0.40, 0.06, shade(rock, 0.72), segments=12, z0=0.0))
    mesh.add(sphere(radii[0], radii[1], radii[2], rock, segments=12, rings=6, z0=0.06))
    mesh.add(sphere(0.18, 0.17, 0.16, shade(rock, 0.92), segments=9, rings=4, z0=0.34),
             offset=(-0.10, 0.04, 0.0))
    mesh.add(sphere(0.15, 0.14, 0.13, shade(rock, 0.84), segments=8, rings=4, z0=0.12),
             offset=(0.20, -0.10, 0.0))
    # Hasítási sík: sötét ék a kőfelületbe ültetve.
    mesh.add(wedge(0.16, 0.16, 0.20, shade(rock, 0.58), z0=-0.02),
             offset=_rock_point(center, radii, math.radians(-135), 0.10, 1.0))
    # Négy ezüstércdarab.
    _stud_ore(mesh, center, radii, (
        ("cube", math.radians(-75), 0.785, 0.062, 0.35),
        ("plate", math.radians(-120), 1.05, 0.054, 0.80),
        ("octa", math.radians(-90), 1.05, 0.048, 0.0),
        ("cube", math.radians(-150), 1.05, 0.044, 0.60),
    ), color=_SILVER_ORE)
    # Hét aranyércdarab: más-más nagyság, forma és pozíció.
    _stud_ore(mesh, center, radii, (
        ("cube", math.radians(-135), 0.26, 0.090, 0.45),
        ("octa", math.radians(-105), 0.785, 0.080, 0.0),
        ("wedge", math.radians(-165), 0.785, 0.072, 0.20),
        ("plate", math.radians(-75), 0.26, 0.076, 1.00),
        ("cube", math.radians(-135), 0.785, 0.056, 0.75),
        ("octa", math.radians(-105), 0.26, 0.052, 0.0),
        ("plate", math.radians(-165), 0.26, 0.064, 0.40),
    ))
    # Laza kövek és hengeres szilánkok a talpon.
    for px, py in ((0.32, -0.22), (-0.32, 0.20), (0.14, 0.32), (-0.12, -0.34)):
        mesh.add(wedge(0.09, 0.08, 0.06, shade(rock, 0.86), z0=0.06),
                 offset=(px, py, 0.0))
    for px, py in ((0.36, 0.06), (-0.36, -0.20)):
        mesh.add(cylinder(0.045, 0.06, shade(rock, 0.80), segments=6, z0=0.06),
                 offset=(px, py, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# 5. Lógó ketrec (PrisonBossLevel.addCagesToCells, Prison REGION_DECO)
# ---------------------------------------------------------------------------

def _cage_hanger(mesh: Mesh, crown_top: float) -> None:
    """Ceiling plate with a staple and an interlocked chain to the crown."""
    plate_z = crown_top + 0.24
    mesh.add(box(0.26, 0.26, 0.05, _IRON_DARK, z0=plate_z))
    for sx in (-0.09, 0.09):
        for sy in (-0.09, 0.09):
            mesh.add(cylinder(0.020, 0.022, _IRON_LIGHT, segments=6, z0=plate_z - 0.022),
                     offset=(sx, sy, 0.0))
    staple_z = plate_z - 0.030
    mesh.add(ring(0.044, 0.016, _IRON, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, 0.0, staple_z))
    _chain(mesh, 0.0, 0.0, staple_z, crown_top + 0.02, radius=0.042, width=0.015)


def _cage_body(mesh: Mesh, bars: int = 8) -> float:
    """Cage on its floor plate: bars, bands and crown.  Returns the crown top."""
    mesh.add(cylinder(0.22, 0.06, _IRON_DARK, segments=12, z0=0.02))
    mesh.add(ring(0.235, 0.030, _IRON, segments=12, z0=0.08))
    for i in range(bars):
        a = math.tau * i / bars + 0.2
        mesh.add(box(0.030, 0.030, 0.58, _IRON, z0=0.08),
                 offset=(math.cos(a) * 0.20, math.sin(a) * 0.20, 0.0))
    for band_z in (0.28, 0.46, 0.62):
        mesh.add(ring(0.212, 0.024, _IRON_DARK, segments=12, z0=band_z))
    mesh.add(cylinder(0.225, 0.055, _IRON_DARK, segments=12, z0=0.64))
    mesh.add(cone(0.215, 0.14, _IRON, segments=10, z0=0.69))
    crown_top = 0.83
    mesh.add(ring(0.036, 0.014, _IRON_DARK, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, 0.0, crown_top + 0.015))
    return crown_top


def _hanging_cage_v1(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Mennyezeti lemezen lógó ketrec láncon, csontvázzal a belsejében."""
    mesh = Mesh()
    crown_top = _cage_body(mesh, bars=8)
    _cage_hanger(mesh, crown_top)
    # Csontváz a ketrec alján állva: lábak, medence, gerinc, bordák, karok, koponya.
    for sx in (-0.045, 0.045):
        mesh.add(box(0.028, 0.028, 0.15, _BONE, z0=0.08), offset=(sx, 0.0, 0.0))
    mesh.add(box(0.13, 0.055, 0.05, _BONE_DARK, z0=0.21))
    mesh.add(box(0.035, 0.035, 0.25, _BONE_DARK, z0=0.25))
    for i in range(4):
        mesh.add(box(0.17 - i * 0.018, 0.050, 0.026, _BONE, z0=0.29 + i * 0.050),
                 offset=(0.0, 0.010, 0.0))
    mesh.add(box(0.23, 0.045, 0.032, _BONE, z0=0.47))
    for sx in (-0.105, 0.105):
        mesh.add(box(0.024, 0.024, 0.20, _BONE, z0=0.28), offset=(sx, 0.0, 0.0))
    mesh.add(sphere(0.056, 0.052, 0.062, _BONE, segments=8, rings=4, z0=0.49))
    for sx in (-0.022, 0.022):
        mesh.add(box(0.022, 0.016, 0.018, (26, 22, 20), z0=0.555), offset=(sx, -0.044, 0.0))
    return mesh


def _hanging_cage_v2(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Üres ketrec láncon, lakattal és belül dőlt rúddal."""
    mesh = Mesh()
    crown_top = _cage_body(mesh, bars=8)
    _cage_hanger(mesh, crown_top)
    # Belül dőlt rúd: a talpon áll és a felső zárólemeznek támaszkodik.
    mesh.add(box(0.028, 0.028, 0.58, _IRON_LIGHT, z0=0.08).rotated_x(0.11),
             offset=(0.10, -0.03, 0.0))
    # Lakat a ketrec oldalán, ráfogva a rúdra és az abroncsra.
    mesh.add(box(0.075, 0.050, 0.090, _BRASS_DARK, z0=0.40), offset=(0.0, -0.19, 0.0))
    mesh.add(ring(0.038, 0.013, _IRON_LIGHT, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.19, 0.50))
    return mesh


def _hanging_cage_v3(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Széles ketrec láncon, belső függőlánccal, bilinccsel és koponyával."""
    mesh = Mesh()
    crown_top = _cage_body(mesh, bars=10)
    _cage_hanger(mesh, crown_top)
    # Belső rövid lánc a korona aljától a bilincsig.
    _chain(mesh, 0.0, 0.0, 0.70, 0.44, radius=0.032, width=0.012)
    mesh.add(ring(0.052, 0.016, _IRON_LIGHT, segments=10, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, 0.0, 0.41))
    # Koponya a ketrec alján, a bilincs alatt.
    mesh.add(sphere(0.060, 0.055, 0.064, _BONE, segments=8, rings=4, z0=0.08))
    for sx in (-0.022, 0.022):
        mesh.add(box(0.022, 0.016, 0.018, (26, 22, 20), z0=0.150), offset=(sx, -0.047, 0.0))
    # Lakat az ajtón.
    mesh.add(box(0.080, 0.050, 0.095, _BRASS_DARK, z0=0.38), offset=(0.0, -0.195, 0.0))
    mesh.add(ring(0.042, 0.014, _IRON_LIGHT, segments=8, z0=0.0).rotated_x(math.pi / 2),
             offset=(0.0, -0.195, 0.49))
    return mesh


# ---------------------------------------------------------------------------
# 6. Tüzes braziér / lángmedence (StatuesRoom REGION_DECO_ALT, RitualRoom EMBERS)
# ---------------------------------------------------------------------------

def _flaming_brazier_v1(color: Color = _IRON, accent: Color | None = None) -> Mesh:
    """Háromlábú lángmedence izzó parázson, három lángnyelvvel."""
    mesh = Mesh()
    # Három láb és a keresztmerevítő gyűrű.
    for i in range(3):
        a = math.tau * i / 3 + 0.5
        lx, ly = math.cos(a) * 0.19, math.sin(a) * 0.19
        mesh.add(cylinder(0.030, 0.34, _IRON_DARK, segments=6, z0=0.0),
                 offset=(lx, ly, 0.0))
        mesh.add(box(0.09, 0.09, 0.04, _IRON_DARK, z0=0.0), offset=(lx, ly, 0.0))
    mesh.add(ring(0.145, 0.026, _IRON_DARK, segments=10, z0=0.14))
    # Medence: gömb alj és perem.
    mesh.add(sphere(0.24, 0.24, 0.14, _tint(_IRON, accent, 0.15), segments=12,
                    rings=5, z0=0.32))
    mesh.add(ring(0.26, 0.030, _BRASS_DARK, segments=14, z0=0.45))
    # Izzó parázs hat gömbbel.
    for i in range(6):
        a = math.tau * i / 6
        mesh.add(_glow(sphere(0.050, 0.050, 0.045,
                              shade(_COAL_GLOW, 0.85 + 0.05 * (i % 3)),
                              segments=6, rings=2, z0=0.455),
                 0.55), offset=(math.cos(a) * 0.11, math.sin(a) * 0.11, 0.0))
    # Négy lángnyelv (külső és belső mag).
    for fx, fy, fh, fr in ((0.0, 0.0, 0.20, 0.105), (0.10, 0.03, 0.14, 0.070),
                           (-0.09, 0.04, 0.15, 0.072), (0.01, -0.10, 0.13, 0.066)):
        mesh.add(_glow(cone(fr, fh, _FLAME_MID, segments=6, z0=0.48), 0.75),
                 offset=(fx, fy, 0.0))
        mesh.add(_glow(cone(fr * 0.55, fh * 0.62, _FLAME_IN, segments=5, z0=0.50),
                       0.85), offset=(fx, fy, 0.0))
    # Szikrák.
    for sx, sy, sz in ((0.10, 0.06, 0.66), (-0.08, -0.04, 0.70), (0.02, 0.10, 0.72)):
        mesh.add(_glow(octahedron(0.024, _FLAME_IN, z0=sz), 0.85), offset=(sx, sy, 0.0))
    return mesh


def _flaming_brazier_v2(color: Color = _STONE, accent: Color | None = None) -> Mesh:
    """Kőtalapzatos tüzes medence, négy sarokoszloppal és láncokkal."""
    mesh = Mesh()
    # Lépcsős kőtalapzat és oszlop.
    mesh.add(box(0.52, 0.52, 0.12, shade(_STONE, 0.86), z0=0.0))
    mesh.add(box(0.42, 0.42, 0.08, _STONE, z0=0.12))
    mesh.add(cylinder(0.15, 0.30, _STONE_LIGHT, segments=10, z0=0.18))
    mesh.add(box(0.44, 0.44, 0.07, _STONE_DARK, z0=0.46))
    # Négy sarokoszlop.
    for sx in (-0.20, 0.20):
        for sy in (-0.20, 0.20):
            mesh.add(box(0.06, 0.06, 0.22, _STONE, z0=0.50), offset=(sx, sy, 0.0))
            mesh.add(box(0.08, 0.08, 0.04, _STONE_LIGHT, z0=0.72), offset=(sx, sy, 0.0))
    # Négy láncszem a sarkokról a medence felé.
    for sx, sy in ((-0.16, -0.16), (0.16, -0.16), (-0.16, 0.16), (0.16, 0.16)):
        for i in range(2):
            mesh.add(ring(0.024, 0.009, _IRON_DARK, segments=6,
                          z0=0.58 + i * 0.05), offset=(sx * 0.7, sy * 0.7, 0.0))
    # Medence és izzó ágy.
    mesh.add(cylinder(0.25, 0.09, _IRON_DARK, segments=14, z0=0.52))
    mesh.add(_glow(cylinder(0.20, 0.03, _COAL_GLOW, segments=12, z0=0.60), 0.55))
    mesh.add(ring(0.28, 0.028, _BRASS_DARK, segments=14, z0=0.56))
    # Lángok.
    for fx, fy, fh, fr in ((0.0, 0.0, 0.22, 0.10), (0.09, 0.04, 0.15, 0.065),
                           (-0.09, 0.03, 0.16, 0.068)):
        mesh.add(_glow(cone(fr, fh, _FLAME_MID, segments=7, z0=0.62), 0.75),
                 offset=(fx, fy, 0.0))
        mesh.add(_glow(cone(fr * 0.5, fh * 0.6, _FLAME_IN, segments=5, z0=0.64),
                       0.85), offset=(fx, fy, 0.0))
    mesh.add(_glow(sphere(0.06, 0.06, 0.05, _FLAME_OUT, segments=6, rings=2,
                          z0=0.60), 0.7))
    # Szikrák.
    for sx, sy, sz in ((0.06, -0.06, 0.78), (-0.05, 0.07, 0.80), (0.02, 0.0, 0.84)):
        mesh.add(_glow(octahedron(0.022, _FLAME_IN, z0=sz), 0.85), offset=(sx, sy, 0.0))
    return mesh


def _flaming_brazier_v3(color: Color = _BRASS, accent: Color | None = None) -> Mesh:
    """Magas templomi lángállvány széles tállal és öt lángnyelvvel."""
    mesh = Mesh()
    # Lépcsős talp, sarokkövek.
    mesh.add(box(0.60, 0.60, 0.09, shade(_STONE, 0.86), z0=0.0))
    mesh.add(box(0.46, 0.46, 0.08, _STONE, z0=0.09))
    mesh.add(box(0.34, 0.34, 0.06, _STONE_LIGHT, z0=0.17))
    for sx in (-0.26, 0.26):
        for sy in (-0.26, 0.26):
            mesh.add(box(0.08, 0.08, 0.13, _STONE_DARK, z0=0.0),
                     offset=(sx, sy, 0.0))
    # Oszlop két gyűrűvel.
    mesh.add(cylinder(0.095, 0.52, _BRASS_DARK, segments=12, z0=0.23))
    mesh.add(ring(0.115, 0.026, _BRASS, segments=12, z0=0.32))
    mesh.add(ring(0.115, 0.026, _BRASS, segments=12, z0=0.60))
    # Oszlopfej és tál.
    mesh.add(box(0.26, 0.26, 0.06, _BRASS_DARK, z0=0.75))
    mesh.add(sphere(0.25, 0.25, 0.11, _tint(_BRASS, accent, 0.2), segments=12,
                    rings=4, z0=0.74))
    mesh.add(ring(0.27, 0.030, _BRASS_DARK, segments=14, z0=0.86))
    # Izzó parázs és lángok.
    mesh.add(_glow(cylinder(0.20, 0.03, _COAL_GLOW, segments=12, z0=0.87), 0.55))
    for i in range(4):
        a = math.tau * i / 4 + 0.4
        mesh.add(_glow(sphere(0.050, 0.050, 0.040, _COAL_GLOW, segments=6,
                              rings=2, z0=0.88),
                 0.5), offset=(math.cos(a) * 0.11, math.sin(a) * 0.11, 0.0))
    for fx, fy, fh, fr in ((0.0, 0.0, 0.24, 0.11), (0.11, 0.02, 0.16, 0.070),
                           (-0.10, 0.05, 0.17, 0.072), (0.02, -0.11, 0.15, 0.068),
                           (-0.02, 0.11, 0.14, 0.062)):
        mesh.add(_glow(cone(fr, fh, _FLAME_MID, segments=6, z0=0.90), 0.75),
                 offset=(fx, fy, 0.0))
        mesh.add(_glow(cone(fr * 0.52, fh * 0.60, _FLAME_IN, segments=5, z0=0.92),
                       0.85), offset=(fx, fy, 0.0))
    for sx, sy, sz in ((0.08, 0.05, 1.10), (-0.07, -0.03, 1.14), (0.0, 0.09, 1.16)):
        mesh.add(_glow(octahedron(0.024, _FLAME_IN, z0=sz), 0.85), offset=(sx, sy, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# 7. Fali zászló (City/Halls WALL_DECO, RitualSiteRoom RitualMarker)
# ---------------------------------------------------------------------------

def _ritual_banner_v1(color: Color = _CLOTH_RED, accent: Color | None = None) -> Mesh:
    """Vörös-arany díszzászló rúdon, bojtokkal és kör alakú jelvénnyel."""
    cloth = _tint((150, 42, 46), accent, 0.25)
    mesh = Mesh()
    # Rúd, két végdísz, két akasztógyűrű.
    mesh.add(cylinder(0.034, 0.74, _WOOD, segments=8, z0=0.0)
             .rotated_y(math.pi / 2).translated((-0.37, 0.0, 1.26)))
    for sign in (-1, 1):
        mesh.add(sphere(0.045, 0.045, 0.045, _CLOTH_GOLD, segments=6, rings=3,
                        z0=1.24), offset=(sign * 0.39, 0.0, 0.0))
        mesh.add(cone(0.035, 0.08, _CLOTH_GOLD, segments=5, z0=0.0)
                 .rotated_y(sign * math.pi / 2).translated((sign * 0.41, 0.0, 1.26)))
        mesh.add(ring(0.035, 0.012, _BRASS_DARK, segments=8, z0=1.24),
                 offset=(sign * 0.26, 0.0, 0.0))
    # Szövet: hat sor, mindegyik három redővel.
    for row in range(6):
        z = 1.18 - row * 0.15
        w = 0.58 - row * 0.012
        mesh.add(box(w, 0.035, 0.135, shade(cloth, 0.92 + 0.06 * (row % 2)), z0=z))
        for sign in (-1, 1):
            mesh.add(box(0.075, 0.050, 0.135, shade(cloth, 0.80), z0=z),
                     offset=(sign * (w * 0.5 - 0.060), -0.012, 0.0))
    # Arany szegély és jelvény.
    mesh.add(box(0.50, 0.020, 0.030, _CLOTH_GOLD, z0=1.15))
    mesh.add(box(0.46, 0.020, 0.030, _CLOTH_GOLD, z0=0.30))
    mesh.add(ring(0.095, 0.022, _CLOTH_GOLD, segments=12, z0=0.0)
             .rotated_x(math.pi / 2).translated((0.0, -0.035, 0.74)))
    mesh.add(octahedron(0.055, _CLOTH_GOLD, z0=0.68).scaled(1.0, 0.35, 1.0)
             .translated((0.0, -0.04, 0.0)))
    # Négy bojt és két zsinór.
    for tx in (-0.24, -0.10, 0.10, 0.24):
        mesh.add(box(0.020, 0.020, 0.075, _CLOTH_GOLD, z0=0.16),
                 offset=(tx, -0.01, 0.0))
        mesh.add(cone(0.038, 0.10, _CLOTH_GOLD, segments=5, z0=0.045),
                 offset=(tx, -0.01, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.022, 0.022, 0.12, _CLOTH_RED_DARK, z0=0.64),
                 offset=(sign * 0.17, -0.03, 0.0))
    return mesh


def _ritual_banner_v2(color: Color = _CLOTH_RED, accent: Color | None = None) -> Mesh:
    """Szakadt, rúnás fali zászló konzolokkal, foszlányokkal és felfestett rúnával."""
    cloth = _tint((132, 44, 50), accent, 0.25)
    mesh = Mesh()
    # Rúd és két fali konzol.
    mesh.add(cylinder(0.034, 0.72, _WOOD_DARK, segments=8, z0=0.0)
             .rotated_y(math.pi / 2).translated((-0.36, 0.0, 1.26)))
    for sign in (-1, 1):
        mesh.add(box(0.07, 0.09, 0.07, _STONE_DARK, z0=1.26),
                 offset=(sign * 0.36, 0.03, 0.0))
        mesh.add(sphere(0.042, 0.042, 0.042, _BRASS_DARK, segments=6, rings=3,
                        z0=1.24), offset=(sign * 0.40, 0.0, 0.0))
    # Szövet öt sorban, három redővel és szakadt véggel.
    for row in range(5):
        z = 1.18 - row * 0.15
        w = 0.56 - row * 0.016
        mesh.add(box(w, 0.035, 0.135, shade(cloth, 0.90 + 0.06 * (row % 2)), z0=z))
        for sign in (-1, 1):
            mesh.add(box(0.075, 0.050, 0.135, shade(cloth, 0.78), z0=z),
                     offset=(sign * (w * 0.5 - 0.058), -0.012, 0.0))
    for sx, sw, sh in ((-0.18, 0.10, 0.14), (0.02, 0.08, 0.10), (0.18, 0.11, 0.16)):
        mesh.add(box(sw, 0.030, sh, shade(cloth, 0.84), z0=0.46 - sh),
                 offset=(sx, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(wedge(0.08, 0.03, 0.07, shade(cloth, 0.82), z0=0.0)
                 .translated((sign * 0.25, 0.0, 0.46)))
    # Rúna: három vékony arany csík, kör és oktaéder.
    mesh.add(box(0.030, 0.020, 0.30, _CLOTH_GOLD, z0=0.56), offset=(0.0, -0.030, 0.0))
    mesh.add(box(0.16, 0.020, 0.028, _CLOTH_GOLD, z0=0.78), offset=(0.0, -0.032, 0.0))
    mesh.add(box(0.13, 0.020, 0.028, _CLOTH_GOLD, z0=0.68), offset=(0.020, -0.032, 0.0))
    mesh.add(ring(0.070, 0.018, _CLOTH_GOLD, segments=10, z0=0.0)
             .rotated_x(math.pi / 2).translated((0.0, -0.04, 0.60)))
    mesh.add(octahedron(0.040, _CLOTH_GOLD, z0=0.58).scaled(1.0, 0.35, 1.0)
             .translated((0.0, -0.04, 0.0)))
    # Arany szegély, foszlányok, bojtok, lyukak.
    mesh.add(box(0.48, 0.020, 0.028, _CLOTH_GOLD, z0=1.155))
    for tx in (-0.22, 0.0, 0.22):
        mesh.add(box(0.020, 0.020, 0.06, _CLOTH_GOLD, z0=0.20), offset=(tx, -0.01, 0.0))
        mesh.add(cone(0.036, 0.09, _CLOTH_GOLD, segments=5, z0=0.09),
                 offset=(tx, -0.01, 0.0))
    for hx, hz in ((-0.10, 1.03), (0.12, 0.88), (-0.04, 0.74)):
        mesh.add(box(0.045, 0.020, 0.040, _CLOTH_RED_DARK, z0=hz),
                 offset=(hx, -0.035, 0.0))
    return mesh


def _ritual_banner_v3(color: Color = _CLOTH_RED, accent: Color | None = None) -> Mesh:
    """Hosszú, koponyás hadizászló két végcsúccsal, keresztbe tett csontokkal."""
    cloth = _tint((122, 36, 42), accent, 0.25)
    mesh = Mesh()
    # Rúd, végcsúcsok, gyűrűk.
    mesh.add(cylinder(0.034, 0.72, _WOOD_DARK, segments=8, z0=0.0)
             .rotated_y(math.pi / 2).translated((-0.36, 0.0, 1.30)))
    for sign in (-1, 1):
        mesh.add(cone(0.040, 0.09, _BRASS, segments=6, z0=0.0)
                 .rotated_y(sign * math.pi / 2).translated((sign * 0.36, 0.0, 1.30)))
        mesh.add(ring(0.032, 0.012, _IRON_DARK, segments=8, z0=1.30),
                 offset=(sign * 0.24, 0.0, 0.0))
    # Szövet hét sorban, két-két redővel.
    for row in range(7):
        z = 1.24 - row * 0.145
        w = 0.52 - row * 0.010
        mesh.add(box(w, 0.035, 0.132, shade(cloth, 0.88 + 0.07 * (row % 2)), z0=z))
        for sign in (-1, 1):
            mesh.add(box(0.060, 0.048, 0.132, shade(cloth, 0.76), z0=z),
                     offset=(sign * (w * 0.5 - 0.045), -0.010, 0.0))
    # V-alakú kivágás a zászló végén.
    mesh.add(wedge(0.12, 0.03, 0.09, shade(cloth, 0.84), z0=0.0)
             .translated((0.0, 0.0, 0.19)))
    # Két függőleges és két vízszintes arany szegély.
    for sign in (-1, 1):
        mesh.add(box(0.026, 0.020, 0.94, _CLOTH_GOLD, z0=0.26),
                 offset=(sign * 0.235, -0.025, 0.0))
    mesh.add(box(0.47, 0.020, 0.028, _CLOTH_GOLD, z0=1.22))
    mesh.add(box(0.44, 0.020, 0.028, _CLOTH_GOLD, z0=0.30))
    # Koponya a zászló közepén.
    mesh.add(sphere(0.070, 0.060, 0.070, _BONE, segments=8, rings=3, z0=0.78))
    for sign in (-1, 1):
        mesh.add(box(0.024, 0.018, 0.024, (26, 22, 20), z0=0.82),
                 offset=(sign * 0.026, -0.058, 0.0))
    mesh.add(box(0.070, 0.030, 0.024, _BONE_DARK, z0=0.745))
    # Keresztbe tett csontok a koponya alatt.
    for sign in (-1, 1):
        mesh.add(box(0.17, 0.020, 0.022, _BONE, z0=-0.011)
                 .rotated_y(sign * 0.55).translated((0.0, -0.035, 0.70)))
        mesh.add(sphere(0.026, 0.022, 0.022, _BONE, segments=6, rings=2, z0=0.678),
                 offset=(sign * 0.072, -0.035, 0.0))
    # Négy bojt és két zsinór.
    for tx in (-0.22, -0.075, 0.075, 0.22):
        mesh.add(box(0.020, 0.020, 0.065, _CLOTH_GOLD, z0=0.22), offset=(tx, -0.01, 0.0))
        mesh.add(cone(0.036, 0.095, _CLOTH_GOLD, segments=5, z0=0.115),
                 offset=(tx, -0.01, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.022, 0.022, 0.10, _CLOTH_RED_DARK, z0=0.56),
                 offset=(sign * 0.16, -0.03, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# Regisztráció és katalógus
# ---------------------------------------------------------------------------
#: kulcs -> építő függvény.  A kulcsok a ``decor_<elem>_v<1..3>`` sémát követik.
DECOR_PROP_BUILDERS = {
    "decor_alchemy_pot_v1": _alchemy_pot_v1,
    "decor_alchemy_pot_v2": _alchemy_pot_v2,
    "decor_alchemy_pot_v3": _alchemy_pot_v3,
    "decor_sewer_pipe_v1": _sewer_pipe_v1,
    "decor_sewer_pipe_v2": _sewer_pipe_v2,
    "decor_sewer_pipe_v3": _sewer_pipe_v3,
    "decor_stalagmite_v1": _stalagmite_v1,
    "decor_stalagmite_v2": _stalagmite_v2,
    "decor_stalagmite_v3": _stalagmite_v3,
    "decor_mine_boulder_v1": _mine_boulder_v1,
    "decor_mine_boulder_v2": _mine_boulder_v2,
    "decor_mine_boulder_v3": _mine_boulder_v3,
    "decor_hanging_cage_v1": _hanging_cage_v1,
    "decor_hanging_cage_v2": _hanging_cage_v2,
    "decor_hanging_cage_v3": _hanging_cage_v3,
    "decor_flaming_brazier_v1": _flaming_brazier_v1,
    "decor_flaming_brazier_v2": _flaming_brazier_v2,
    "decor_flaming_brazier_v3": _flaming_brazier_v3,
    "decor_ritual_banner_v1": _ritual_banner_v1,
    "decor_ritual_banner_v2": _ritual_banner_v2,
    "decor_ritual_banner_v3": _ritual_banner_v3,
}

#: kulcs -> (elem, régió/szoba, SPD-forrás, variáns leírás)
DECOR_PROP_INFO = {
    "decor_alchemy_pot_v1": (
        "alkímiai katlan", "LaboratoryRoom / rejtett labor (minden régió)",
        "Terrain.ALCHEMY (28), FLAT_ALCHEMY_POT, LaboratoryRoom.paint()",
        "Vastag falú vaskatlan kőgyűrűn, zöld főzettel és öt buborékkal."),
    "decor_alchemy_pot_v2": (
        "alkímiai katlan", "LaboratoryRoom / rejtett labor (minden régió)",
        "Terrain.ALCHEMY (28), FLAT_ALCHEMY_POT, LaboratoryRoom.paint()",
        "Fapados rézlepárló hattyúnyakkal, lombikokkal és szelepkerékkel."),
    "decor_alchemy_pot_v3": (
        "alkímiai katlan", "LaboratoryRoom / rejtett labor (minden régió)",
        "Terrain.ALCHEMY (28), FLAT_ALCHEMY_POT, LaboratoryRoom.paint()",
        "Rúnás kőtalapzat sarokoszlopokkal, merőkanállal és izzó rúnákkal."),
    "decor_sewer_pipe_v1": (
        "csatornacső", "SewerLevel / SewerPipeRoom (csatorna)",
        "Terrain.REGION_DECO, SewerPipeRoom, SewerPainter.decorate()",
        "Falból oldalra kiálló cső kifolyó vízsugárral, tócsával és mohával."),
    "decor_sewer_pipe_v2": (
        "csatornacső", "SewerLevel / SewerPipeRoom (csatorna)",
        "Terrain.REGION_DECO, SewerPipeRoom, SewerPainter.decorate()",
        "Falból kiálló cső szelepkerékkel, kőmedencébe folyó vízzel."),
    "decor_sewer_pipe_v3": (
        "csatornacső", "SewerLevel / SewerPipeRoom (csatorna)",
        "Terrain.REGION_DECO, SewerPipeRoom, SewerPainter.decorate()",
        "Két falból kiálló cső kővályúba folyó vízzel, mohával."),
    "decor_stalagmite_v1": (
        "barlangi cseppkő", "CavesLevel / CavesFissureRoom (barlang)",
        "Terrain.REGION_DECO, CavesFissureRoom, CavesPainter.decorate()",
        "Fő cseppkő három szinten két kísérővel, kőtörmelékkel."),
    "decor_stalagmite_v2": (
        "barlangi cseppkő", "CavesLevel / CavesFissureRoom (barlang)",
        "Terrain.REGION_DECO, CavesFissureRoom, CavesPainter.decorate()",
        "Hét talpig érő cseppkő a tövükbe ágyazott kristályokkal."),
    "decor_stalagmite_v3": (
        "barlangi cseppkő", "CavesLevel / CavesFissureRoom (barlang)",
        "Terrain.REGION_DECO, CavesFissureRoom, CavesPainter.decorate()",
        "Lapos kőtalpon álló hat cseppkőből álló csoport."),
    "decor_mine_boulder_v1": (
        "bányakőzet (érces szikla)", "MiningLevel / Caves (bánya, kovács-küldetés)",
        "Terrain.MINE_BOULDER (36), Terrain.MINE_CRYSTAL (35), MiningLevelPainter",
        "Aranyérces nagykőzet hét különböző aranyércdarabbal."),
    "decor_mine_boulder_v2": (
        "bányakőzet (érces szikla)", "MiningLevel / Caves (bánya, kovács-küldetés)",
        "Terrain.MINE_BOULDER (36), Terrain.MINE_CRYSTAL (35), MiningLevelPainter",
        "Kristálykibúvásos kőzet kristályokkal és hat aranyércdarabbal."),
    "decor_mine_boulder_v3": (
        "bányakőzet (érces szikla)", "MiningLevel / Caves (bánya, kovács-küldetés)",
        "Terrain.MINE_BOULDER (36), Terrain.MINE_CRYSTAL (35), MiningLevelPainter",
        "Hasított kőzet ezüst- és hét aranyércdarabbal."),
    "decor_hanging_cage_v1": (
        "lógó ketrec", "PrisonBossLevel / Prison (börtön, Tengu-cellák)",
        "PrisonBossLevel.addCagesToCells() -> Terrain.REGION_DECO (max. 5 db)",
        "Mennyezeti lemezen lógó ketrec láncon, csontvázzal."),
    "decor_hanging_cage_v2": (
        "lógó ketrec", "PrisonBossLevel / Prison (börtön, Tengu-cellák)",
        "PrisonBossLevel.addCagesToCells() -> Terrain.REGION_DECO (max. 5 db)",
        "Üres ketrec láncon, lakattal és belül dőlt rúddal."),
    "decor_hanging_cage_v3": (
        "lógó ketrec", "PrisonBossLevel / Prison (börtön, Tengu-cellák)",
        "PrisonBossLevel.addCagesToCells() -> Terrain.REGION_DECO (max. 5 db)",
        "Széles ketrec láncon, belső függőlánccal és koponyával."),
    "decor_flaming_brazier_v1": (
        "tüzes braziér / lángmedence", "StatuesRoom, RitualRoom, HallsBossLevel",
        "Terrain.REGION_DECO_ALT (33/34), Terrain.EMBERS (9), Terrain.PEDESTAL",
        "Háromlábú lángmedence izzó parázson, négy lángnyelvvel."),
    "decor_flaming_brazier_v2": (
        "tüzes braziér / lángmedence", "StatuesRoom, RitualRoom, HallsBossLevel",
        "Terrain.REGION_DECO_ALT (33/34), Terrain.EMBERS (9), Terrain.PEDESTAL",
        "Kőtalapzatos tüzes medence négy sarokoszloppal és láncokkal."),
    "decor_flaming_brazier_v3": (
        "tüzes braziér / lángmedence", "StatuesRoom, RitualRoom, HallsBossLevel",
        "Terrain.REGION_DECO_ALT (33/34), Terrain.EMBERS (9), Terrain.PEDESTAL",
        "Magas templomi lángállvány széles tállal és öt lángnyelvvel."),
    "decor_ritual_banner_v1": (
        "fali zászló / rítusjelvény", "CityLevel, HallsLevel, RitualSiteRoom",
        "Terrain.WALL_DECO (12), RitualSiteRoom (RitualMarker custom tilemap)",
        "Vörös-arany díszzászló rúdon, bojtokkal és kör jelvénnyel."),
    "decor_ritual_banner_v2": (
        "fali zászló / rítusjelvény", "CityLevel, HallsLevel, RitualSiteRoom",
        "Terrain.WALL_DECO (12), RitualSiteRoom (RitualMarker custom tilemap)",
        "Szakadt, rúnás zászló konzolokkal, foszlányokkal és arany rúnával."),
    "decor_ritual_banner_v3": (
        "fali zászló / rítusjelvény", "CityLevel, HallsLevel, RitualSiteRoom",
        "Terrain.WALL_DECO (12), RitualSiteRoom (RitualMarker custom tilemap)",
        "Hosszú, koponyás hadizászló keresztbe tett csontokkal, V-kivágással."),
}

#: elem -> a három variáns kulcsa (a katalógus és a válogatás sorrendje).
DECOR_PROP_GROUPS = {
    "alchemy_pot": ("decor_alchemy_pot_v1", "decor_alchemy_pot_v2", "decor_alchemy_pot_v3"),
    "sewer_pipe": ("decor_sewer_pipe_v1", "decor_sewer_pipe_v2", "decor_sewer_pipe_v3"),
    "stalagmite": ("decor_stalagmite_v1", "decor_stalagmite_v2", "decor_stalagmite_v3"),
    "mine_boulder": ("decor_mine_boulder_v1", "decor_mine_boulder_v2", "decor_mine_boulder_v3"),
    "hanging_cage": ("decor_hanging_cage_v1", "decor_hanging_cage_v2", "decor_hanging_cage_v3"),
    "flaming_brazier": ("decor_flaming_brazier_v1", "decor_flaming_brazier_v2", "decor_flaming_brazier_v3"),
    "ritual_banner": ("decor_ritual_banner_v1", "decor_ritual_banner_v2", "decor_ritual_banner_v3"),
}

MIN_FACES = 200


def has_decor_prop(key: str) -> bool:
    """True when ``key`` is one of the generated decoration models."""
    return key in DECOR_PROP_BUILDERS


def build_decor_prop(key: str, color: Color = (180, 160, 130),
                     accent: Color | None = None) -> Mesh:
    """Build one generated decoration mesh by key (raises KeyError if unknown)."""
    builder = DECOR_PROP_BUILDERS[key]
    return builder(color, accent)


def face_count(key: str, color: Color = (180, 160, 130),
               accent: Color | None = None) -> int:
    """Number of faces in one generated variant."""
    return len(build_decor_prop(key, color, accent).faces)


def catalog(color: Color = (180, 160, 130),
            accent: Color | None = None) -> list[dict]:
    """Return one metadata record per generated model (order = groups)."""
    records: list[dict] = []
    for element, keys in DECOR_PROP_GROUPS.items():
        for index, key in enumerate(keys, start=1):
            element_hu, room, source, desc = DECOR_PROP_INFO[key]
            mesh = build_decor_prop(key, color, accent)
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
    "DECOR_PROP_BUILDERS", "DECOR_PROP_INFO", "DECOR_PROP_GROUPS", "MIN_FACES",
    "has_decor_prop", "build_decor_prop", "face_count", "catalog",
]
