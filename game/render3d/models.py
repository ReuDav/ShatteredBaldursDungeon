"""Procedural 3D model registry.

Every creature and prop is built from primitive meshes and cached by
``(sprite, colour)``.  Replacing a model is a one-line change here: drop a
``.obj``/``.glb`` loader in place of the builder (or edit the builder) and the
rest of the game keeps working, because the renderer only asks for a ``Mesh``.

The registry covers the whole bestiary plus the five bosses, including the huge
slimy Goo, the dwarf-city ghouls, Yog-Dzewa's eye and its four fists.
"""

from __future__ import annotations

import math
import sys

from game.data.items import (SCROLL_RUNES, THROWN_WEAPONS, item_visual,
                             split_upgrade)
from game.render3d.geometry import (
    Color, Face, Mesh, box, cone, cylinder, octahedron, ring, shade,
    sphere, wedge,
)

SKIN = (206, 176, 136)
BONE = (212, 204, 176)
METAL = (150, 152, 158)
WOOD = (96, 68, 40)
GOLD = (204, 164, 74)
EYE = (238, 232, 214)


def _legs(color: Color, xoff: float = 0.13, height: float = 0.42,
          width: float = 0.11) -> Mesh:
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(width, width * 1.15, height, shade(color, 0.8),
                     z0=0.0), offset=(sign * xoff, 0.0, 0.0))
    return mesh


def _humanoid(color: Color, accent: Color | None = None, skin: Color = SKIN,
              height: float = 1.0, width: float = 1.0) -> Mesh:
    accent = accent or shade(color, 0.72)
    mesh = Mesh()
    mesh.add(_legs(accent, 0.13 * width, 0.42 * height, 0.11 * width))
    mesh.add(box(0.40 * width, 0.25 * width, 0.48 * height, color, z0=0.40 * height),
             offset=(0.0, 0.0, 0.0))
    mesh.add(box(0.30 * width, 0.17 * width, 0.10 * height, shade(color, 0.7),
                 z0=0.82 * height))
    for sign in (-1, 1):
        mesh.add(box(0.10 * width, 0.12 * width, 0.40 * height,
                     shade(color, 0.88), z0=0.45 * height),
                 offset=(sign * 0.25 * width, 0.0, 0.0))
    # Six-sided head: 36 faces instead of 80, indistinguishable at game zoom.
    mesh.add(sphere(0.16 * width, 0.15 * width, 0.15 * height, skin,
                    segments=6, rings=3, z0=0.94 * height))
    # belt / cloth accent
    mesh.add(box(0.42 * width, 0.27 * width, 0.07 * height, accent,
                 z0=0.62 * height))
    return mesh


def _weapon(color: Color = METAL) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.035, 0.035, 0.62, shade(color, 0.8)), offset=(0.33, 0.0, 0.62))
    mesh.add(box(0.16, 0.05, 0.035, GOLD), offset=(0.33, 0.0, 0.58))
    return mesh


def _build_player(color: Color, accent: Color | None = None) -> Mesh:
    accent = accent or (66, 72, 100)
    mesh = _humanoid(color, accent, skin=SKIN, height=1.02)
    mesh.add(cone(0.30, 0.62, accent, segments=10, z0=0.24))
    mesh.add(sphere(0.155, 0.15, 0.14, SKIN, segments=8, rings=5, z0=0.96))
    mesh.add(_weapon())
    mesh.add(box(0.05, 0.30, 0.44, shade(accent, 0.7), z0=0.48),
             offset=(-0.26, 0.02, 0.0))
    return mesh


def _build_player_class(color: Color, accent: Color | None = None,
                        kind: str = "harcos") -> Mesh:
    accent = accent or (66, 72, 100)
    mesh = _humanoid(color, accent, skin=SKIN, height=1.02)
    mesh.add(sphere(0.155, 0.15, 0.14, SKIN, segments=8, rings=5, z0=0.96))
    if kind == "varazslo":
        mesh.add(cone(0.34, 0.95, accent, segments=12, z0=0.16))
        mesh.add(cone(0.30, 0.46, shade(accent, 1.15), segments=10, z0=1.02))
        mesh.add(box(0.045, 0.045, 1.35, WOOD, z0=0.0), offset=(0.34, 0.04, 0.0))
        mesh.add(sphere(0.10, 0.10, 0.10, (240, 170, 90), segments=7, rings=4,
                        z0=1.28), offset=(0.34, 0.04, 0.0))
    elif kind == "koborlo":
        mesh.add(cone(0.32, 0.46, accent, segments=10, z0=0.78))
        mesh.add(box(0.10, 0.16, 0.42, WOOD, z0=0.46), offset=(-0.03, 0.24, 0.0))
        mesh.add(box(0.05, 0.05, 0.86, shade(WOOD, 1.2), z0=0.30),
                 offset=(0.0, 0.34, 0.0))
        mesh.add(box(0.16, 0.10, 0.30, shade(accent, 0.8), z0=0.50),
                 offset=(-0.28, -0.18, 0.0))
    elif kind == "zsivany":
        mesh.add(cone(0.31, 0.42, accent, segments=10, z0=0.80))
        mesh.add(box(0.32, 0.16, 0.10, (28, 26, 24), z0=1.03),
                 offset=(0.0, 0.10, 0.0))
        for sign in (-1, 1):
            mesh.add(box(0.045, 0.045, 0.38, METAL, z0=0.46),
                     offset=(sign * 0.31, 0.08, 0.0))
    else:  # harcos
        mesh.add(sphere(0.17, 0.16, 0.13, METAL, segments=8, rings=4, z0=1.03))
        mesh.add(box(0.28, 0.10, 0.05, shade(METAL, 1.15), z0=1.00),
                 offset=(0.0, 0.14, 0.0))
        mesh.add(box(0.06, 0.30, 0.44, shade(accent, 0.78), z0=0.48),
                 offset=(-0.30, 0.08, 0.0))
        mesh.add(_weapon())
        mesh.add(sphere(0.10, 0.03, 0.10, (150, 44, 36), segments=7, rings=3,
                        z0=1.16), offset=(0.0, -0.02, 0.0))
    mesh.add(cone(0.31, 0.58, accent, segments=10, z0=0.22))
    return mesh


def _build_ghoul_dwarf(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _build_dwarf(color, accent or shade(color, 0.6))
    for sign in (-1, 1):
        mesh.add(box(0.08, 0.08, 0.30, (204, 190, 158), z0=0.42),
                 offset=(sign * 0.28, 0.16, 0.0))
    mesh.add(sphere(0.05, 0.05, 0.05, (190, 40, 40), segments=5, rings=3,
                    z0=0.86), offset=(0.0, 0.14, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# Worn armour: a second mesh layer over the class model
# ---------------------------------------------------------------------------

def _pauldrons(mesh: Mesh, color: Color, scale: float = 1.0,
               trim: Color = GOLD) -> Mesh:
    """Layered shoulder plates on both sides (never on cloth armour).

    Three stacked shells plus a rivet and a small spike read as articulated
    armour instead of a round blob, and the trim catches the torch light.
    """
    for sign in (-1, 1):
        mesh.add(box(0.20 * scale, 0.24 * scale, 0.085, shade(color, 1.08),
                     z0=0.80), offset=(sign * 0.255 * scale, 0.0, 0.0))
        mesh.add(box(0.22 * scale, 0.26 * scale, 0.030, trim, z0=0.845),
                 offset=(sign * 0.255 * scale, 0.0, 0.0))
        mesh.add(box(0.15 * scale, 0.18 * scale, 0.055,
                     shade(color, 0.88), z0=0.865),
                 offset=(sign * 0.300 * scale, 0.0, 0.0))
        mesh.add(sphere(0.030 * scale, 0.028 * scale, 0.028 * scale,
                        shade(trim, 1.12), segments=6, rings=3, z0=0.885),
                 offset=(sign * 0.295 * scale, -0.095 * scale, 0.0))
        mesh.add(cone(0.040 * scale, 0.085, shade(trim, 1.05), segments=5,
                      z0=0.885), offset=(sign * 0.345 * scale, 0.0, 0.0))
    return mesh


def _armor_robes() -> Mesh:
    cloth = (54, 48, 86)
    mesh = Mesh()
    mesh.add(cone(0.42, 0.74, cloth, segments=10, z0=0.10))
    mesh.add(box(0.46, 0.30, 0.08, shade(cloth, 1.22), z0=0.78))
    mesh.add(box(0.07, 0.03, 0.46, GOLD, z0=0.36), offset=(-0.10, -0.15, 0.0))
    mesh.add(box(0.07, 0.03, 0.46, GOLD, z0=0.36), offset=(0.10, -0.15, 0.0))
    return _pauldrons(mesh, cloth, 0.95, GOLD)


def _armor_leather() -> Mesh:
    hide = (118, 84, 48)
    mesh = Mesh()
    mesh.add(box(0.46, 0.30, 0.44, hide, z0=0.42))
    mesh.add(box(0.48, 0.31, 0.07, shade(hide, 0.74), z0=0.61))
    mesh.add(box(0.30, 0.20, 0.08, shade(hide, 1.18), z0=0.85))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.29, 0.10, shade(hide, 0.94), z0=0.47),
                 offset=(sign * 0.20, 0.0, 0.0))
        mesh.add(sphere(0.10, 0.08, 0.07, shade(hide, 1.08), segments=6, rings=3,
                        z0=0.78), offset=(sign * 0.24, 0.0, 0.0))
    mesh.add(box(0.06, 0.04, 0.40, shade(hide, 0.66), z0=0.44),
             offset=(0.0, -0.16, 0.0))
    return _pauldrons(mesh, hide, 0.92, (156, 128, 82))


def _armor_chain() -> Mesh:
    steel = (152, 154, 164)
    mesh = Mesh()
    mesh.add(box(0.46, 0.30, 0.46, steel, z0=0.41))
    for row in range(3):
        mesh.add(box(0.47, 0.31, 0.030, shade(steel, 0.78), z0=0.46 + row * 0.13))
    for sign in (-1, 1):
        mesh.add(sphere(0.12, 0.10, 0.09, shade(steel, 1.12), segments=7, rings=4,
                        z0=0.80), offset=(sign * 0.25, 0.0, 0.0))
    mesh.add(box(0.32, 0.20, 0.09, shade(steel, 1.06), z0=0.86))
    mesh.add(box(0.05, 0.02, 0.44, shade(steel, 1.25), z0=0.42),
             offset=(0.0, -0.16, 0.0))
    return _pauldrons(mesh, steel, 0.96, shade(steel, 0.78))


def _armor_plate() -> Mesh:
    steel = (188, 184, 176)
    mesh = Mesh()
    mesh.add(box(0.48, 0.32, 0.48, steel, z0=0.40))
    mesh.add(box(0.30, 0.05, 0.34, shade(steel, 1.20), z0=0.48),
             offset=(0.0, -0.17, 0.0))
    mesh.add(box(0.50, 0.33, 0.08, shade(steel, 0.86), z0=0.63))
    mesh.add(box(0.34, 0.22, 0.09, shade(steel, 1.10), z0=0.87))
    for sign in (-1, 1):
        mesh.add(sphere(0.14, 0.11, 0.10, shade(steel, 1.08), segments=7, rings=4,
                        z0=0.79), offset=(sign * 0.27, 0.0, 0.0))
        mesh.add(box(0.035, 0.035, 0.24, GOLD, z0=0.44),
                 offset=(sign * 0.16, -0.17, 0.0))
    mesh.add(sphere(0.04, 0.022, 0.05, (150, 60, 56), segments=5, rings=3,
                    z0=0.56), offset=(0.0, -0.175, 0.0))
    return _pauldrons(mesh, steel, 1.05, GOLD)


_ARMOR_BUILDERS = {
    "robes": _armor_robes,
    "leather": _armor_leather,
    "chain": _armor_chain,
    "plate": _armor_plate,
}


def _armor_builder(key: str | None):
    """Armour overlay for a base key; an upgraded copy reuses the base mesh."""
    base, _level = split_upgrade(key or "")
    return _ARMOR_BUILDERS.get(base)


def _armor_cloth() -> Mesh:
    """Patched linen and hide: no plates, just layers and rope."""
    cloth = (124, 112, 92)
    mesh = Mesh()
    mesh.add(box(0.44, 0.29, 0.42, cloth, z0=0.42))
    mesh.add(box(0.46, 0.30, 0.06, shade(cloth, 0.78), z0=0.60))
    for index in range(3):
        mesh.add(box(0.10, 0.30, 0.08, shade(cloth, 1.0 + index * 0.06),
                     z0=0.44 + index * 0.10), offset=(-0.14 + index * 0.14, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.09, 0.07, 0.06, shade(cloth, 1.12), segments=6, rings=3,
                        z0=0.80), offset=(sign * 0.24, 0.0, 0.0))
    mesh.add(box(0.05, 0.03, 0.42, (96, 80, 56), z0=0.42), offset=(0.0, -0.155, 0.0))
    return mesh


def _armor_studded() -> Mesh:
    """Leather plus an iron stud grid (the studs are the readable detail)."""
    hide = (110, 78, 44)
    stud = (176, 176, 184)
    mesh = Mesh()
    mesh.add(box(0.46, 0.30, 0.44, hide, z0=0.42))
    mesh.add(box(0.48, 0.31, 0.07, shade(hide, 0.76), z0=0.61))
    for row in range(2):
        for col in range(3):
            mesh.add(box(0.035, 0.02, 0.035, stud, z0=0.48 + row * 0.13),
                     offset=(-0.13 + col * 0.13, -0.16, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.29, 0.11, shade(hide, 0.94), z0=0.47),
                 offset=(sign * 0.20, 0.0, 0.0))
        mesh.add(sphere(0.10, 0.08, 0.07, shade(hide, 1.06), segments=6, rings=3,
                        z0=0.78), offset=(sign * 0.24, 0.0, 0.0))
    mesh.add(box(0.32, 0.20, 0.08, shade(hide, 1.14), z0=0.85))
    return _pauldrons(mesh, hide, 0.94, stud)


def _armor_scale() -> Mesh:
    """Overlapping metal scales on a leather backing."""
    backing = (96, 72, 46)
    scale = (168, 148, 108)
    mesh = Mesh()
    mesh.add(box(0.46, 0.30, 0.44, backing, z0=0.42))
    for row in range(3):
        for col in range(4):
            mesh.add(box(0.10, 0.02, 0.09,
                         shade(scale, 0.92 + 0.08 * ((row + col) % 2)),
                         z0=0.46 + row * 0.12),
                     offset=(-0.15 + col * 0.10, -0.16, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.13, 0.10, 0.09, shade(scale, 0.9), segments=7, rings=4,
                        z0=0.79), offset=(sign * 0.26, 0.0, 0.0))
    mesh.add(box(0.34, 0.22, 0.09, shade(scale, 1.02), z0=0.86))
    mesh.add(box(0.48, 0.31, 0.07, shade(scale, 0.8), z0=0.62))
    return _pauldrons(mesh, scale, 1.0, shade(scale, 0.72))


def _armor_hide() -> Mesh:
    """Thick, layered animal hide with a shaggy fur mantle."""
    hide = (118, 86, 52)
    fur = (152, 116, 74)
    dark = (82, 56, 34)
    mesh = Mesh()
    mesh.add(box(0.48, 0.31, 0.44, hide, z0=0.42))
    for row in range(3):
        mesh.add(box(0.50, 0.33, 0.055, shade(hide, 0.84 + row * 0.06),
                     z0=0.45 + row * 0.12))
    # Ragged fur collar and shoulder mantle.
    mesh.add(sphere(0.31, 0.25, 0.10, fur, segments=10, rings=4, z0=0.77))
    for index in range(7):
        angle = math.tau * index / 7.0
        mesh.add(box(0.075, 0.045, 0.085, shade(fur, 0.86 + 0.05 * (index % 3)),
                     z0=0.74),
                 offset=(math.cos(angle) * 0.28, math.sin(angle) * 0.22, 0.0))
    mesh.add(box(0.34, 0.22, 0.09, shade(fur, 1.04), z0=0.85))
    for sign in (-1, 1):
        mesh.add(box(0.11, 0.30, 0.12, shade(hide, 0.92), z0=0.47),
                 offset=(sign * 0.20, 0.0, 0.0))
        mesh.add(box(0.06, 0.04, 0.30, dark, z0=0.48),
                 offset=(sign * 0.20, -0.17, 0.0))
    mesh.add(box(0.06, 0.04, 0.38, dark, z0=0.44), offset=(0.0, -0.17, 0.0))
    return _pauldrons(mesh, hide, 0.94, fur)


def _armor_splint() -> Mesh:
    """Vertical steel splints riveted onto a leather backing."""
    hide = (98, 72, 46)
    steel = (172, 174, 182)
    light = (214, 216, 222)
    gold = (188, 158, 84)
    mesh = Mesh()
    mesh.add(box(0.46, 0.30, 0.44, hide, z0=0.42))
    # Five splints on the chest, each with its own highlight edge.
    for col in range(5):
        x = -0.18 + col * 0.09
        splint = steel if col % 2 == 0 else shade(steel, 0.90)
        mesh.add(box(0.062, 0.035, 0.40, splint, z0=0.44),
                 offset=(x, -0.16, 0.0))
        mesh.add(box(0.014, 0.040, 0.38, light, z0=0.45),
                 offset=(x, -0.175, 0.0))
        for z in (0.50, 0.78):
            mesh.add(sphere(0.015, 0.010, 0.015, gold, segments=5, rings=3,
                            z0=z), offset=(x, -0.182, 0.0))
    mesh.add(box(0.48, 0.31, 0.07, shade(hide, 0.76), z0=0.61))
    mesh.add(box(0.34, 0.22, 0.08, shade(steel, 1.02), z0=0.85))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.29, 0.11, shade(hide, 0.92), z0=0.47),
                 offset=(sign * 0.20, 0.0, 0.0))
        mesh.add(box(0.072, 0.03, 0.30, shade(steel, 1.06), z0=0.46),
                 offset=(sign * 0.20, -0.15, 0.0))
        mesh.add(sphere(0.10, 0.08, 0.07, shade(steel, 1.10), segments=6, rings=3,
                        z0=0.79), offset=(sign * 0.25, 0.0, 0.0))
    return _pauldrons(mesh, steel, 0.98, gold)


def _armor_full_plate() -> Mesh:
    """Full plate: domed breastplate, layered faulds and gold-trimmed lames."""
    steel = (198, 194, 184)
    light = (228, 226, 218)
    dark = (138, 134, 128)
    gold = (196, 162, 84)
    mesh = Mesh()
    mesh.add(box(0.48, 0.32, 0.40, shade(steel, 0.94), z0=0.44))
    # Domed breastplate over the torso.
    mesh.add(sphere(0.25, 0.17, 0.19, steel, segments=10, rings=4, z0=0.50))
    mesh.add(box(0.035, 0.34, 0.28, light, z0=0.50), offset=(0.0, -0.17, 0.0))
    # Layered faulds and tassets over the hips.
    for row in range(3):
        mesh.add(box(0.46 - row * 0.03, 0.31, 0.075,
                     shade(steel, 0.92 + row * 0.04), z0=0.30 + row * 0.05))
        mesh.add(box(0.47 - row * 0.03, 0.32, 0.012, gold, z0=0.30 + row * 0.05))
    # Gorget, belt and a ruby clasp.
    mesh.add(box(0.32, 0.22, 0.10, shade(steel, 1.10), z0=0.84))
    mesh.add(box(0.50, 0.34, 0.06, dark, z0=0.40))
    mesh.add(sphere(0.030, 0.018, 0.040, (156, 52, 58), segments=5, rings=3,
                    z0=0.50), offset=(0.0, -0.185, 0.0))
    for sign in (-1, 1):
        # Layered arm lames and spherical pauldrons.
        mesh.add(box(0.12, 0.30, 0.13, shade(steel, 0.96), z0=0.46),
                 offset=(sign * 0.21, 0.0, 0.0))
        mesh.add(box(0.16, 0.18, 0.055, light, z0=0.60),
                 offset=(sign * 0.22, 0.0, 0.0))
        mesh.add(box(0.14, 0.16, 0.055, dark, z0=0.38),
                 offset=(sign * 0.21, 0.0, 0.0))
    return _pauldrons(mesh, steel, 1.04, gold)


_ARMOR_BUILDERS.update({
    "cloth": _armor_cloth,
    "studded": _armor_studded,
    "scale": _armor_scale,
    "hide": _armor_hide,
    "splint": _armor_splint,
    "full_plate": _armor_full_plate,
})


def _shield_overlay(key: str | None) -> Mesh | None:
    key = split_upgrade(key or "")[0]
    if key == "buckler":
        wood = (128, 96, 60)
        mesh = Mesh()
        mesh.add(box(0.06, 0.30, 0.30, wood, z0=0.44), offset=(-0.33, 0.0, 0.0))
        mesh.add(box(0.08, 0.34, 0.06, (156, 144, 104), z0=0.57),
                 offset=(-0.33, 0.0, 0.0))
        mesh.add(sphere(0.055, 0.055, 0.055, GOLD, segments=6, rings=3,
                        z0=0.55), offset=(-0.37, 0.0, 0.0))
        return mesh
    if key == "kite":
        color = (116, 96, 148)
        mesh = Mesh()
        mesh.add(box(0.07, 0.34, 0.30, color, z0=0.48), offset=(-0.33, 0.0, 0.0))
        mesh.add(box(0.07, 0.24, 0.14, shade(color, 1.10), z0=0.34),
                 offset=(-0.33, 0.0, 0.0))
        mesh.add(box(0.07, 0.10, 0.08, shade(color, 0.86), z0=0.26),
                 offset=(-0.33, 0.0, 0.0))
        mesh.add(box(0.03, 0.05, 0.40, GOLD, z0=0.36),
                 offset=(-0.37, 0.0, 0.0))
        return mesh
    if key == "round_shield":
        # A real round shield, assembled around its own centre and only then
        # moved to the left forearm.  The old version rotated the disc before
        # translating it, which left the wooden face at the hero's feet.
        wood = (132, 104, 64)
        rim = (166, 154, 112)
        iron = (148, 144, 138)
        mesh = Mesh()
        # Disc: cylinder axis turned to X, centred on the origin.
        mesh.add(cylinder(0.205, 0.055, wood, segments=12, z0=-0.0275)
                 .rotated_y(math.pi / 2))
        # Raised rim on the outer face (facing -X, away from the body).
        mesh.add(ring(0.205, 0.022, rim, segments=12, z0=-0.036)
                 .rotated_y(math.pi / 2))
        mesh.add(ring(0.205, 0.022, shade(rim, 0.82), segments=12, z0=0.036)
                 .rotated_y(math.pi / 2))
        # Boss and the iron cross, every piece inside the 0.205 radius.
        mesh.add(sphere(0.075, 0.032, 0.075, iron, segments=8, rings=4,
                        z0=-0.075))
        mesh.add(box(0.030, 0.35, 0.045, iron, z0=-0.0225),
                 offset=(-0.040, 0.0, 0.0))
        mesh.add(box(0.030, 0.045, 0.35, iron, z0=-0.175),
                 offset=(-0.040, 0.0, 0.0))
        for ox, oz in ((-0.040, 0.150), (-0.040, -0.150),
                       (-0.040, 0.0)):
            mesh.add(sphere(0.022, 0.014, 0.022, GOLD, segments=5, rings=3,
                            z0=oz - 0.022), offset=(ox, 0.0, 0.0))
        # Leather arm straps on the back face.
        for oz in (-0.09, 0.09):
            mesh.add(box(0.020, 0.30, 0.035, (92, 66, 40), z0=oz - 0.0175),
                     offset=(0.042, 0.0, 0.0))
        return mesh.translated((-0.33, 0.0, 0.52))
    if key == "small_shield":
        wood = (130, 98, 60)
        rim = (168, 156, 120)
        iron = (150, 146, 140)
        mesh = Mesh()
        mesh.add(box(0.055, 0.28, 0.30, wood, z0=-0.15))
        mesh.add(box(0.070, 0.30, 0.030, rim, z0=0.135))
        mesh.add(box(0.070, 0.30, 0.030, shade(rim, 0.82), z0=-0.165))
        mesh.add(box(0.070, 0.028, 0.30, rim, z0=-0.15),
                 offset=(0.0, 0.136, 0.0))
        mesh.add(box(0.070, 0.028, 0.30, rim, z0=-0.15),
                 offset=(0.0, -0.136, 0.0))
        mesh.add(sphere(0.055, 0.035, 0.055, iron, segments=8, rings=4,
                        z0=-0.055), offset=(-0.030, 0.0, 0.0))
        mesh.add(box(0.022, 0.26, 0.035, (92, 66, 40), z0=-0.12),
                 offset=(0.040, 0.0, 0.0))
        return mesh.translated((-0.33, 0.0, 0.55))
    if key == "medium_shield":
        wood = (122, 98, 70)
        rim = (158, 148, 122)
        iron = (150, 146, 140)
        gold = (188, 158, 84)
        mesh = Mesh()
        mesh.add(box(0.060, 0.34, 0.38, wood, z0=-0.19))
        mesh.add(box(0.075, 0.36, 0.032, rim, z0=0.175))
        for sign in (-1, 1):
            mesh.add(box(0.075, 0.028, 0.38, rim, z0=-0.19),
                     offset=(0.0, sign * 0.166, 0.0))
            # A short taper closes the shield to a point.
            mesh.add(box(0.075, 0.20, 0.045, shade(wood, 0.90))
                     .rotated_y(sign * 0.62),
                     offset=(0.0, sign * 0.085, -0.245))
        mesh.add(box(0.030, 0.045, 0.36, gold, z0=-0.18),
                 offset=(-0.040, 0.0, 0.0))
        mesh.add(sphere(0.062, 0.038, 0.062, iron, segments=8, rings=4,
                        z0=-0.062), offset=(-0.045, 0.0, 0.0))
        for z in (-0.12, 0.10):
            mesh.add(box(0.024, 0.30, 0.030, (92, 66, 40), z0=z),
                     offset=(0.042, 0.0, 0.0))
        return mesh.translated((-0.33, 0.0, 0.58))
    if key == "large_shield":
        steel = (148, 144, 150)
        light = (188, 186, 178)
        gold = (188, 158, 84)
        leather = (92, 66, 40)
        mesh = Mesh()
        mesh.add(box(0.065, 0.40, 0.50, steel, z0=-0.25))
        mesh.add(box(0.082, 0.42, 0.040, light, z0=0.225))
        mesh.add(box(0.082, 0.42, 0.040, shade(steel, 0.82), z0=-0.265))
        mesh.add(box(0.082, 0.040, 0.50, light, z0=-0.25),
                 offset=(0.0, 0.19, 0.0))
        mesh.add(box(0.082, 0.040, 0.50, light, z0=-0.25),
                 offset=(0.0, -0.19, 0.0))
        for sign in (-1, 1):
            mesh.add(box(0.082, 0.24, 0.045, shade(steel, 0.94))
                     .rotated_y(sign * 0.58),
                     offset=(0.0, sign * 0.10, -0.315))
        mesh.add(box(0.032, 0.060, 0.46, gold, z0=-0.23),
                 offset=(-0.045, 0.0, 0.0))
        mesh.add(sphere(0.072, 0.042, 0.072, shade(gold, 1.12), segments=8,
                        rings=4, z0=-0.072), offset=(-0.050, 0.0, 0.0))
        for z in (-0.16, 0.0, 0.16):
            mesh.add(sphere(0.018, 0.012, 0.018, light, segments=5, rings=3,
                            z0=z), offset=(-0.045, 0.0, 0.0))
        for z in (-0.12, 0.12):
            mesh.add(box(0.024, 0.34, 0.042, leather, z0=z),
                     offset=(0.048, 0.0, 0.0))
        return mesh.translated((-0.33, 0.0, 0.56))
    if key == "greatshield":
        steel = (150, 146, 152)
        light = (196, 192, 184)
        gold = (188, 158, 84)
        leather = (94, 68, 42)
        mesh = Mesh()
        # The body is assembled around its own centre (z = 0), then moved to
        # the left arm: face, four rim strips, spine, boss, rivets and straps
        # all line up instead of floating apart.
        mesh.add(box(0.070, 0.48, 0.62, steel, z0=-0.31))
        mesh.add(box(0.086, 0.52, 0.050, light, z0=0.285))
        mesh.add(box(0.086, 0.52, 0.050, shade(steel, 0.80), z0=-0.335))
        mesh.add(box(0.086, 0.050, 0.62, light, z0=-0.31),
                 offset=(0.0, 0.235, 0.0))
        mesh.add(box(0.086, 0.050, 0.62, light, z0=-0.31),
                 offset=(0.0, -0.235, 0.0))
        mesh.add(box(0.030, 0.090, 0.58, gold, z0=-0.29),
                 offset=(-0.042, 0.0, 0.0))
        mesh.add(sphere(0.075, 0.050, 0.075, shade(gold, 1.15), segments=8,
                        rings=4, z0=-0.075), offset=(-0.052, 0.0, 0.0))
        for z in (-0.22, 0.0, 0.22):
            for y in (-0.21, 0.21):
                mesh.add(sphere(0.018, 0.012, 0.018, light, segments=5,
                                rings=3, z0=z - 0.018),
                         offset=(-0.045, y, 0.0))
        for z in (-0.14, 0.10):
            mesh.add(box(0.024, 0.34, 0.045, leather, z0=z - 0.0225),
                     offset=(0.050, 0.0, 0.0))
        return mesh.translated((-0.33, 0.0, 0.52))
    return None


_GEAR_CACHE: dict[tuple, Mesh] = {}


def build_player_geared(sprite: str, color: Color, accent: Color | None = None,
                        armor_key: str | None = None,
                        shield_key: str | None = None) -> Mesh:
    """Class model plus the currently worn armour (and shield) layer.

    The overlay is merged into one mesh so the renderer keeps its single
    transform/back-face path: changing ``armor_key`` (or taking the armour off)
    changes the silhouette on the very next frame.
    """
    key = (sprite, tuple(color), tuple(accent) if accent else None,
           armor_key, shield_key)
    cached = _GEAR_CACHE.get(key)
    if cached is not None:
        return cached
    mesh = Mesh()
    mesh.add(build_model(sprite, color, accent))
    builder = _armor_builder(armor_key)
    if builder is not None:
        mesh.add(builder())
    shield = _shield_overlay(shield_key)
    if shield is not None:
        mesh.add(shield)
    _GEAR_CACHE[key] = mesh
    return mesh


def _build_humanoid(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _humanoid(color, accent)
    mesh.add(_weapon(shade(METAL, 0.8)))
    return mesh


def _build_rat(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(sphere(0.34, 0.22, 0.16, color, segments=8, rings=4, z0=0.12))
    mesh.add(sphere(0.16, 0.14, 0.13, shade(color, 1.1), segments=8, rings=4, z0=0.17),
             offset=(0.36, -0.02, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.07, 0.13, shade(color, 1.15), segments=6, z0=0.27),
                 offset=(0.32, sign * 0.10, 0.0))
        mesh.add(box(0.04, 0.04, 0.10, shade(color, 0.8), z0=0.0),
                 offset=(0.20 * sign, 0.12, 0.0))
    mesh.add(box(0.42, 0.035, 0.035, (160, 120, 100), z0=0.14),
             offset=(-0.42, 0.0, 0.0))
    mesh.add(sphere(0.025, 0.025, 0.025, (20, 20, 20), segments=5, rings=3,
                    z0=0.27), offset=(0.44, -0.06, 0.0))
    return mesh


def _build_slime(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(sphere(0.46, 0.46, 0.27, color, segments=12, rings=5, z0=0.03))
    mesh.add(sphere(0.16, 0.12, 0.10, shade(color, 1.3), segments=7, rings=4,
                    z0=0.22), offset=(-0.12, 0.20, 0.0))
    for ox, oy in ((-0.12, 0.30), (0.16, 0.22)):
        mesh.add(sphere(0.035, 0.035, 0.035, (30, 40, 20), segments=5, rings=3,
                        z0=0.22), offset=(ox, oy, 0.0))
    return mesh


def _build_goo(color: Color, accent: Color | None = None) -> Mesh:
    """Black, faintly translucent ooze: uneven lobes, silver rim, pale eyes.

    The boss passes its own near-black colour; the renderer draws the faces
    with alpha (``body_alpha``) so the mass stays slightly see-through.
    """
    body = color
    mesh = Mesh()
    mesh.add(sphere(0.86, 0.86, 0.40, body, segments=14, rings=6, z0=0.02))
    mesh.add(sphere(0.50, 0.44, 0.27, shade(body, 1.30), segments=10, rings=5,
                    z0=0.18), offset=(-0.30, 0.20, 0.0))
    mesh.add(sphere(0.42, 0.38, 0.23, shade(body, 1.42), segments=10, rings=5,
                    z0=0.15), offset=(0.34, -0.18, 0.0))
    # Dark smoke curls rising off the surface.
    for ox, oy, radius, z in ((-0.52, 0.16, 0.10, 0.40),
                              (-0.06, 0.34, 0.12, 0.50),
                              (0.46, 0.10, 0.09, 0.44),
                              (0.24, -0.36, 0.10, 0.42)):
        mesh.add(sphere(radius, radius * 0.80, radius * 1.20, (46, 42, 50),
                        segments=6, rings=4, z0=z), offset=(ox, oy, 0.0))
    # Faint silver-violet highlights along the rim (no green anywhere).
    for ox, oy, radius in ((-0.44, 0.48, 0.08), (0.10, 0.58, 0.10),
                           (0.50, 0.34, 0.07), (-0.10, -0.52, 0.07)):
        mesh.add(sphere(radius, radius, radius * 0.70, (150, 138, 164),
                        segments=6, rings=4, z0=0.38), offset=(ox, oy, 0.0))
    for ox in (-0.24, 0.24):
        mesh.add(sphere(0.090, 0.090, 0.090, (238, 234, 240), segments=6, rings=4,
                        z0=0.40), offset=(ox, 0.58, 0.0))
        mesh.add(sphere(0.034, 0.034, 0.030, (18, 16, 22), segments=5, rings=3,
                        z0=0.43), offset=(ox, 0.65, 0.0))
    # A dark mist skirt grounds the blob on its tile.
    mesh.add(cone(0.92, 0.12, (18, 17, 22), segments=14, z0=0.0))
    return mesh


def _build_crawler(color: Color, accent: Color | None = None) -> Mesh:
    """Segmented sewer snake: coiling tail, flat head and forked tongue."""
    mesh = Mesh()
    for index in range(6):
        radius = 0.16 - index * 0.018
        mesh.add(sphere(radius, radius * 0.80, radius * 0.70,
                        shade(color, 1.0 - 0.05 * index), segments=6, rings=3,
                        z0=0.05),
                 offset=(-0.30 - index * 0.16, math.sin(index) * 0.05, 0.0))
    mesh.add(sphere(0.23, 0.17, 0.15, color, segments=8, rings=4, z0=0.11))
    mesh.add(box(0.30, 0.22, 0.10, shade(color, 1.14), z0=0.15),
             offset=(0.28, 0.0, 0.0))
    mesh.add(box(0.16, 0.16, 0.03, shade(color, 0.70), z0=0.12),
             offset=(0.34, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.035, 0.030, 0.030, (238, 208, 84), segments=5,
                        rings=3, z0=0.20), offset=(0.32, sign * 0.07, 0.0))
        mesh.add(box(0.015, 0.015, 0.05, (232, 226, 206), z0=0.09),
                 offset=(0.44, sign * 0.06, 0.0))
    mesh.add(box(0.12, 0.014, 0.014, (190, 62, 72), z0=0.12),
             offset=(0.52, 0.0, 0.0))
    mesh.add(box(0.05, 0.014, 0.014, (190, 62, 72), z0=0.12),
             offset=(0.58, 0.03, 0.0))
    return mesh


def _build_cultist(color: Color, accent: Color | None = None) -> Mesh:
    """Blood cultist: hooded robe, shadowed face, ritual knife, skull charm."""
    accent = accent or shade(color, 0.55)
    mesh = Mesh()
    mesh.add(cone(0.33, 1.02, color, segments=12, z0=0.0))
    mesh.add(sphere(0.15, 0.14, 0.14, (206, 186, 160), segments=8, rings=4,
                    z0=0.86))
    mesh.add(cone(0.27, 0.32, accent, segments=10, z0=1.04))
    mesh.add(box(0.30, 0.10, 0.05, (24, 20, 26), z0=0.93),
             offset=(0.0, -0.12, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.028, 0.024, 0.024, (214, 62, 62), segments=5,
                        rings=3, z0=0.95), offset=(sign * 0.06, -0.13, 0.0))
    # Ritual knife held out to the side.
    mesh.add(box(0.36, 0.05, 0.06, (150, 146, 158), z0=0.56),
             offset=(0.34, 0.04, 0.0))
    mesh.add(box(0.06, 0.05, 0.14, (120, 96, 64), z0=0.48),
             offset=(0.34, 0.04, 0.0))
    # Skull charm on the belt.
    mesh.add(sphere(0.075, 0.065, 0.085, (220, 214, 196), segments=6, rings=3,
                    z0=0.42), offset=(0.0, -0.17, 0.0))
    mesh.add(box(0.09, 0.02, 0.02, (168, 54, 74), z0=0.38),
             offset=(0.0, -0.18, 0.0))
    return mesh


def _build_evoker(color: Color, accent: Color | None = None) -> Mesh:
    """Dwarf evoker: short robed frame, braided beard, staff with fire orb."""
    accent = accent or (170, 130, 190)
    mesh = Mesh()
    mesh.add(cone(0.36, 0.86, (88, 66, 110), segments=11, z0=0.0))
    mesh.add(box(0.42, 0.28, 0.18, (120, 90, 60), z0=0.60))
    mesh.add(box(0.44, 0.30, 0.05, accent, z0=0.58))
    mesh.add(sphere(0.145, 0.135, 0.135, (214, 184, 148), segments=8, rings=4,
                    z0=0.78))
    for sign in (-1, 1):
        mesh.add(box(0.035, 0.02, 0.025, (250, 214, 130), z0=0.81),
                 offset=(sign * 0.06, -0.135, 0.0))
    mesh.add(box(0.26, 0.16, 0.06, (196, 154, 102), z0=0.70),
             offset=(0.0, -0.10, 0.0))
    for ox in (-0.10, 0.0, 0.10):
        mesh.add(box(0.07, 0.04, 0.24, (150, 108, 66), z0=0.48),
                 offset=(ox, -0.15, 0.0))
    mesh.add(box(0.04, 0.04, 1.25, (92, 68, 42), z0=0.0),
             offset=(0.38, -0.02, 0.0))
    mesh.add(sphere(0.13, 0.13, 0.15, (244, 150, 70), segments=7, rings=4,
                    z0=1.14), offset=(0.38, -0.02, 0.0))
    mesh.add(sphere(0.06, 0.06, 0.07, (255, 224, 150), segments=6, rings=3,
                    z0=1.22), offset=(0.38, -0.02, 0.0))
    return mesh


def _build_skeleton(color: Color, accent: Color | None = None) -> Mesh:
    bone = color
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.075, 0.075, 0.46, bone, z0=0.0),
                 offset=(sign * 0.13, 0.0, 0.0))
        mesh.add(box(0.07, 0.07, 0.42, shade(bone, 0.9), z0=0.45),
                 offset=(sign * 0.24, 0.0, 0.0))
    mesh.add(box(0.09, 0.09, 0.52, bone, z0=0.42))
    for index in range(3):
        mesh.add(box(0.34, 0.06, 0.05, shade(bone, 0.86), z0=0.50 + index * 0.14))
    mesh.add(sphere(0.15, 0.14, 0.14, bone, segments=8, rings=4, z0=0.94))
    for sign in (-1, 1):
        mesh.add(sphere(0.035, 0.03, 0.03, (20, 20, 20), segments=5, rings=3,
                        z0=0.99), offset=(sign * 0.06, -0.13, 0.0))
    mesh.add(box(0.035, 0.035, 0.60, shade(METAL, 0.8)), offset=(0.31, 0.0, 0.55))
    return mesh


def _build_ghoul(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _humanoid(color, accent or shade(color, 0.6), skin=(186, 180, 148),
                     height=0.96, width=0.94)
    for sign in (-1, 1):
        mesh.add(box(0.08, 0.08, 0.34, (204, 190, 158), z0=0.48),
                 offset=(sign * 0.30, 0.14, 0.0))
    mesh.add(sphere(0.045, 0.045, 0.045, (190, 40, 40), segments=5, rings=3,
                    z0=1.04), offset=(0.0, 0.14, 0.0))
    return mesh


def _build_goblin(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _humanoid(color, accent, height=0.78, width=0.82)
    for sign in (-1, 1):
        mesh.add(cone(0.08, 0.22, shade(color, 1.12), segments=6, z0=0.86),
                 offset=(sign * 0.14, 0.0, 0.0))
    mesh.add(sphere(0.04, 0.03, 0.03, (240, 210, 90), segments=5, rings=3,
                    z0=0.96), offset=(-0.06, 0.12, 0.0))
    mesh.add(sphere(0.04, 0.03, 0.03, (240, 210, 90), segments=5, rings=3,
                    z0=0.96), offset=(0.06, 0.12, 0.0))
    return mesh


def _build_zombie(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _humanoid(color, accent, skin=(150, 160, 130), height=1.0)
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.34, 0.11, shade(color, 0.82), z0=0.68),
                 offset=(sign * 0.26, 0.18, 0.0))
    mesh.add(sphere(0.05, 0.04, 0.04, (170, 40, 40), segments=5, rings=3,
                    z0=0.42), offset=(0.0, 0.14, 0.0))
    return mesh


def _build_robed(color: Color, accent: Color | None = None) -> Mesh:
    accent = accent or shade(color, 0.55)
    mesh = Mesh()
    mesh.add(cone(0.35, 1.05, color, segments=12, z0=0.0))
    mesh.add(sphere(0.15, 0.14, 0.14, (206, 186, 160), segments=8, rings=4,
                    z0=0.88))
    mesh.add(cone(0.25, 0.30, accent, segments=10, z0=1.10),
             offset=(0.0, 0.0, 0.0))
    mesh.add(box(0.04, 0.04, 1.2, WOOD, z0=0.0), offset=(0.38, 0.06, 0.0))
    mesh.add(sphere(0.09, 0.09, 0.09, (240, 150, 70), segments=7, rings=4,
                    z0=1.24), offset=(0.38, 0.06, 0.0))
    return mesh


def _build_bat(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(sphere(0.16, 0.12, 0.12, color, segments=7, rings=4, z0=0.30))
    mesh.add(wedge(0.70, 0.30, 0.02, shade(color, 0.82), z0=0.36),
             offset=(-0.42, 0.0, 0.0))
    mesh.add(wedge(0.70, 0.30, 0.02, shade(color, 0.72), z0=0.36),
             offset=(0.42, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.035, 0.09, shade(color, 1.2), segments=5, z0=0.40),
                 offset=(sign * 0.07, 0.0, 0.0))
    return mesh


def _build_golem(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.18, 0.22, 0.38, shade(color, 0.75), z0=0.0),
                 offset=(sign * 0.18, 0.0, 0.0))
        mesh.add(box(0.20, 0.22, 0.62, shade(color, 0.88), z0=0.40),
                 offset=(sign * 0.38, 0.0, 0.0))
    mesh.add(box(0.62, 0.36, 0.62, color, z0=0.36))
    mesh.add(box(0.30, 0.24, 0.24, shade(color, 1.18), z0=1.02))
    mesh.add(sphere(0.045, 0.04, 0.04, (240, 190, 90), segments=5, rings=3,
                    z0=1.14), offset=(-0.07, 0.14, 0.0))
    mesh.add(sphere(0.045, 0.04, 0.04, (240, 190, 90), segments=5, rings=3,
                    z0=1.14), offset=(0.07, 0.14, 0.0))
    return mesh


def _build_spider(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(sphere(0.34, 0.30, 0.20, color, segments=9, rings=4, z0=0.12))
    mesh.add(sphere(0.15, 0.12, 0.11, shade(color, 1.1), segments=7, rings=4,
                    z0=0.20), offset=(0.32, 0.0, 0.0))
    for index in range(8):
        angle = math.pi * index / 4
        sign = -1 if index % 2 else 1
        leg = box(0.42, 0.045, 0.045, shade(color, 0.7), z0=0.20)
        mesh.add(leg.rotated_z(angle * sign), offset=(0.0, 0.0, 0.0))
    for dx in (-0.07, 0.02, 0.10):
        mesh.add(sphere(0.025, 0.02, 0.02, (200, 220, 240), segments=4, rings=2,
                        z0=0.30), offset=(0.40, dx * 0.2, 0.0))
    return mesh


def _build_wraith(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(cone(0.38, 1.1, shade(color, 0.9), segments=12, z0=0.10))
    mesh.add(sphere(0.16, 0.15, 0.16, (200, 220, 235), segments=8, rings=4,
                    z0=0.84))
    mesh.add(sphere(0.045, 0.04, 0.04, (60, 220, 230), segments=5, rings=3,
                    z0=1.02), offset=(-0.06, 0.13, 0.0))
    mesh.add(sphere(0.045, 0.04, 0.04, (60, 220, 230), segments=5, rings=3,
                    z0=1.02), offset=(0.06, 0.13, 0.0))
    return mesh


def _build_dwarf(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _humanoid(color, accent, skin=(214, 184, 146), height=0.82, width=1.08)
    mesh.add(box(0.30, 0.16, 0.30, shade(color, 0.9), z0=0.42),
             offset=(0.0, 0.16, 0.0))
    mesh.add(sphere(0.16, 0.15, 0.15, (222, 196, 162), segments=8, rings=4,
                    z0=0.78))
    return mesh


def _build_dwarf_king(color: Color, accent: Color | None = None) -> Mesh:
    """The dwarf king: plate, cape, braided beard, jewelled crown, warhammer."""
    accent = accent or shade(color, 0.70)
    mesh = Mesh()
    steel = shade(color, 1.12)
    # Boots and greaves.
    for sign in (-1, 1):
        mesh.add(box(0.18, 0.26, 0.14, (52, 44, 38), z0=0.0),
                 offset=(sign * 0.15, 0.02, 0.0))
        mesh.add(box(0.16, 0.20, 0.30, shade(steel, 0.86), z0=0.12),
                 offset=(sign * 0.15, 0.0, 0.0))
        mesh.add(box(0.17, 0.21, 0.035, GOLD, z0=0.36),
                 offset=(sign * 0.15, 0.0, 0.0))
    # Layered cuirass with a gold-trimmed belt and a ruby.
    mesh.add(box(0.52, 0.38, 0.34, steel, z0=0.40))
    mesh.add(box(0.44, 0.32, 0.06, shade(steel, 1.20), z0=0.60))
    mesh.add(box(0.54, 0.40, 0.07, GOLD, z0=0.36))
    mesh.add(box(0.10, 0.06, 0.09, (188, 38, 46), z0=0.35),
             offset=(0.0, -0.20, 0.0))
    mesh.add(box(0.30, 0.24, 0.04, shade(accent, 0.9), z0=0.48),
             offset=(0.0, -0.19, 0.0))
    # Cape falling behind the shoulders.
    mesh.add(box(0.46, 0.05, 0.52, shade(accent, 0.85), z0=0.28),
             offset=(0.0, 0.22, 0.0))
    mesh.add(box(0.36, 0.04, 0.30, shade(accent, 0.70), z0=0.08),
             offset=(0.0, 0.24, 0.0))
    # Pauldrons with gold spikes.
    for sign in (-1, 1):
        mesh.add(box(0.22, 0.28, 0.16, GOLD, z0=0.70),
                 offset=(sign * 0.30, 0.0, 0.0))
        mesh.add(cone(0.055, 0.16, shade(GOLD, 1.25), segments=5, z0=0.84),
                 offset=(sign * 0.34, 0.0, 0.0))
        # Arms: heavy plated forearms and gauntlets.
        mesh.add(box(0.15, 0.17, 0.34, shade(steel, 0.92), z0=0.38),
                 offset=(sign * 0.36, 0.0, 0.0))
        mesh.add(box(0.12, 0.13, 0.10, (120, 92, 60), z0=0.28),
                 offset=(sign * 0.36, -0.02, 0.0))
    # Head, nose, glowing eyes and a huge braided beard.
    mesh.add(sphere(0.16, 0.15, 0.15, (206, 164, 118), segments=8, rings=4,
                    z0=0.86))
    for sign in (-1, 1):
        mesh.add(box(0.035, 0.02, 0.025, (250, 214, 130), z0=0.89),
                 offset=(sign * 0.06, -0.145, 0.0))
    mesh.add(box(0.055, 0.05, 0.05, (188, 142, 96), z0=0.86),
             offset=(0.0, -0.15, 0.0))
    mesh.add(box(0.34, 0.20, 0.06, shade(color, 0.74), z0=0.78),
             offset=(0.0, -0.06, 0.0))
    for index, ox in enumerate((-0.12, 0.0, 0.12)):
        mesh.add(box(0.09, 0.05, 0.30 - index * 0.03,
                     (150, 108, 66) if index % 2 else (196, 154, 102), z0=0.50),
                 offset=(ox, -0.185, 0.0))
        mesh.add(box(0.05, 0.03, 0.035, GOLD, z0=0.42 - index * 0.02),
                 offset=(ox, -0.20, 0.0))
    # Crown: band, five spikes and jewel tips.
    mesh.add(cylinder(0.175, 0.07, GOLD, segments=9, z0=0.98))
    for index in range(5):
        angle = math.tau * index / 5
        ox = math.cos(angle) * 0.15
        oy = math.sin(angle) * 0.15
        height = 0.20 if index % 2 == 0 else 0.14
        mesh.add(cone(0.045, height, shade(GOLD, 1.2), segments=5, z0=1.05),
                 offset=(ox, oy, 0.0))
        mesh.add(sphere(0.028, 0.026, 0.028, (196, 44, 54), segments=5, rings=3,
                        z0=1.05 + height), offset=(ox, oy, 0.0))
    # Two-handed warhammer held at the right side.
    hammer = Mesh()
    hammer.add(cylinder(0.030, 0.72, WOOD, segments=6, z0=0.0))
    hammer.add(ring(0.038, 0.010, (92, 70, 44), segments=7, z0=0.24))
    hammer.add(box(0.26, 0.16, 0.20, (150, 148, 156), z0=0.58))
    hammer.add(box(0.28, 0.18, 0.04, GOLD, z0=0.70))
    for sign in (-1, 1):
        hammer.add(box(0.05, 0.05, 0.05, shade(GOLD, 1.2), z0=0.74),
                   offset=(sign * 0.11, 0.0, 0.0))
    mesh.add(hammer, offset=(0.46, -0.06, 0.0))
    return mesh


def _build_pylon(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.55, 0.55, 0.18, (52, 60, 62), z0=0.0))
    mesh.add(octahedron(0.34, color, z0=0.18))
    mesh.add(sphere(0.13, 0.13, 0.13, (230, 250, 255), segments=7, rings=4,
                    z0=1.00))
    return mesh


def _build_dm300(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.20, 0.26, 0.42, (68, 70, 74), z0=0.0),
                 offset=(sign * 0.36, 0.0, 0.0))
        mesh.add(box(0.13, 0.16, 0.20, (82, 84, 88), z0=0.44),
                 offset=(sign * 0.36, 0.0, 0.0))
    mesh.add(box(1.05, 0.62, 0.95, (74, 78, 82), z0=0.44))
    mesh.add(box(0.82, 0.50, 0.55, color, z0=0.58))
    mesh.add(cylinder(0.30, 0.22, shade(color, 1.1), segments=10, z0=1.38))
    mesh.add(sphere(0.12, 0.12, 0.12, (240, 190, 90), segments=8, rings=4,
                    z0=1.48))
    mesh.add(box(0.14, 0.05, 0.55, (52, 54, 58), z0=0.70),
             offset=(0.0, -0.34, 0.0))
    # Articulated plating, exhaust vents, rivets and a visible power core.
    for sign in (-1, 1):
        mesh.add(box(0.30, 0.10, 0.28, (92, 96, 100), z0=0.62),
                 offset=(sign * 0.44, -0.34, 0.0))
        mesh.add(box(0.10, 0.10, 0.34, (62, 64, 68), z0=0.08),
                 offset=(sign * 0.52, 0.24, 0.0))
        mesh.add(cylinder(0.055, 0.18, (48, 50, 54), segments=6, z0=0.84)
                 .rotated_z(sign * 0.5), offset=(sign * 0.34, 0.30, 0.0))
        for oz in (0.60, 0.86):
            for oy in (-0.30, 0.30):
                mesh.add(sphere(0.022, 0.014, 0.022, (150, 144, 130),
                                segments=5, rings=3, z0=oz),
                         offset=(sign * 0.50, oy, 0.0))
    mesh.add(box(0.60, 0.10, 0.10, (44, 46, 50), z0=1.20),
             offset=(0.0, -0.34, 0.0))
    mesh.add(cylinder(0.14, 0.10, (96, 150, 160), segments=8, z0=0.98),
             offset=(0.0, -0.34, 0.0))
    mesh.add(sphere(0.10, 0.05, 0.08, (190, 236, 240), segments=7, rings=4,
                    z0=1.00), offset=(0.0, -0.38, 0.0))
    mesh.add(box(0.76, 0.34, 0.06, (58, 60, 64), z0=0.34),
             offset=(0.0, -0.24, 0.0))
    return mesh


def _build_dm100(color: Color, accent: Color | None = None) -> Mesh:
    """DM-100: a thin, upright prison drone with a saw arm and a red visor.

    DM-300 is a wide, squat four-legged siege walker.  This guard drone keeps
    a narrow vertical body, one thin saw arm and a single red slit eye, so the
    two machines never read as the same model at different sizes.
    """
    shell = (88, 92, 96)
    dark = (52, 56, 60)
    light = (132, 138, 144)
    visor = (216, 62, 58)
    mesh = Mesh()
    # Two thin legs with flat feet and exposed knee joints.
    for sign in (-1, 1):
        mesh.add(box(0.16, 0.20, 0.05, shell, z0=0.0),
                 offset=(sign * 0.15, -0.02, 0.0))
        mesh.add(box(0.09, 0.11, 0.32, dark, z0=0.05),
                 offset=(sign * 0.15, 0.0, 0.0))
        mesh.add(box(0.11, 0.13, 0.09, light, z0=0.34),
                 offset=(sign * 0.15, 0.0, 0.0))
        mesh.add(box(0.08, 0.10, 0.28, shell, z0=0.42),
                 offset=(sign * 0.15, 0.0, 0.0))
    # Hip block, narrow waist, tall chest with vertical armour ribs.
    mesh.add(box(0.40, 0.24, 0.12, shell, z0=0.66))
    mesh.add(cylinder(0.10, 0.18, dark, segments=8, z0=0.76))
    mesh.add(box(0.42, 0.28, 0.46, shell, z0=0.92))
    mesh.add(box(0.32, 0.08, 0.38, light, z0=0.96), offset=(0.0, -0.17, 0.0))
    for index in range(3):
        mesh.add(box(0.05, 0.04, 0.32, dark, z0=0.99),
                 offset=(-0.11 + index * 0.11, -0.21, 0.0))
    # Head: a short hood, one red slit visor and a thin antenna.
    mesh.add(box(0.28, 0.24, 0.15, dark, z0=1.36))
    mesh.add(box(0.21, 0.04, 0.05, visor, z0=1.43), offset=(0.0, -0.11, 0.0))
    mesh.add(cylinder(0.012, 0.20, light, segments=4, z0=1.51))
    mesh.add(sphere(0.022, 0.022, 0.022, visor, segments=4, rings=2, z0=1.70))
    # Right arm: a short saw blade on a straight mount.
    mesh.add(box(0.16, 0.10, 0.10, dark, z0=1.06), offset=(0.27, 0.0, 0.0))
    mesh.add(cylinder(0.13, 0.04, light, segments=12, z0=0.0)
             .rotated_y(math.pi / 2), offset=(0.35, 0.0, 1.08))
    for index in range(8):
        angle = math.tau * index / 8
        mesh.add(box(0.05, 0.04, 0.04, (204, 206, 212), z0=0.0),
                 offset=(0.38, math.cos(angle) * 0.15, 1.08 + math.sin(angle) * 0.15))
    # Left arm: a small guard plate with two bolts.
    mesh.add(box(0.06, 0.22, 0.28, shell, z0=0.98), offset=(-0.27, -0.02, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.018, 0.014, 0.018, light, segments=4, rings=2, z0=1.10),
                 offset=(-0.30, sign * 0.06, 0.0))
    return mesh


def _build_dm200(color: Color, accent: Color | None = None) -> Mesh:
    """DM-200: a low mining crawler with a drill head and four splayed legs.

    Where DM-300 stands tall on thick legs, this machine hugs the floor: a
    long hull, a stepped rock drill at the front and two exhaust stacks at
    the back.
    """
    # Cool blue-grey steel, so the crawler never reads as pale stone.
    hull = (94, 102, 108)
    plate = (122, 130, 136)
    dark = (50, 54, 58)
    steel = (176, 182, 188)
    lamp = (86, 226, 222)
    mesh = Mesh()
    # Low hull, raised ore bin and the drill mount at the front.
    mesh.add(box(0.72, 0.56, 0.30, hull, z0=0.26))
    mesh.add(box(0.54, 0.40, 0.14, plate, z0=0.56),
             offset=(-0.04, 0.0, 0.0))
    mesh.add(box(0.40, 0.28, 0.08, dark, z0=0.58), offset=(-0.04, 0.0, 0.0))
    mesh.add(box(0.16, 0.44, 0.34, dark, z0=0.24), offset=(0.34, 0.0, 0.0))
    # Stepped drill: a collar, three shrinking rings and a sharp tip.
    mesh.add(cylinder(0.14, 0.05, steel, segments=10, z0=0.0)
             .rotated_y(math.pi / 2), offset=(0.42, 0.0, 0.41))
    for index, radius in enumerate((0.12, 0.09, 0.06)):
        mesh.add(cone(radius, 0.10, shade(steel, 1.0 - index * 0.06), segments=8, z0=0.0)
                 .rotated_y(-math.pi / 2), offset=(0.46 + index * 0.10, 0.0, 0.41))
    mesh.add(cone(0.035, 0.10, (224, 222, 210), segments=6, z0=0.0)
             .rotated_y(-math.pi / 2), offset=(0.72, 0.0, 0.41))
    # Four splayed legs: hip plate, thigh and a wide flat foot.
    for hx, hy in ((0.22, 0.28), (0.22, -0.28), (-0.22, 0.28), (-0.22, -0.28)):
        sign_y = 1 if hy > 0 else -1
        mesh.add(box(0.12, 0.12, 0.10, dark, z0=0.44), offset=(hx, hy, 0.0))
        mesh.add(box(0.09, 0.10, 0.26, hull, z0=0.20)
                 .rotated_x(-sign_y * 0.5), offset=(hx, hy + sign_y * 0.08, 0.0))
        mesh.add(box(0.20, 0.18, 0.06, shade(hull, 0.80), z0=0.0),
                 offset=(hx, hy + sign_y * 0.20, 0.0))
    # Rear exhaust stacks with dark tips and a small ore chute.
    for sign in (-1, 1):
        mesh.add(cylinder(0.05, 0.30, dark, segments=6, z0=0.0)
                 .rotated_x(sign * 0.24), offset=(-0.30, sign * 0.16, 0.50))
        mesh.add(cone(0.055, 0.05, (34, 36, 40), segments=6, z0=0.0)
                 .rotated_x(sign * 0.24), offset=(-0.35, sign * 0.20, 0.79))
    mesh.add(box(0.10, 0.24, 0.12, steel, z0=0.20), offset=(-0.38, 0.0, 0.0))
    # Front lamp in a small housing; two rivets on the hull flank.
    mesh.add(box(0.10, 0.12, 0.10, dark, z0=0.44), offset=(0.30, 0.0, 0.0))
    mesh.add(sphere(0.035, 0.030, 0.030, lamp, segments=5, rings=3, z0=0.50))
    for sign in (-1, 1):
        mesh.add(sphere(0.018, 0.014, 0.018, steel, segments=4, rings=2, z0=0.34),
                 offset=(0.06, sign * 0.29, 0.0))
    return mesh


def _build_dm201(color: Color, accent: Color | None = None) -> Mesh:
    """DM-201: a tripod cannon drone, taller than DM-200 and unlike DM-300.

    Three thin legs carry a round pedestal and a diamond-shaped carapace with
    two forward barrels and a magenta core lamp.
    """
    # Violet-tinted steel: the cannon drone separates from the blue-grey
    # crawler and the neutral grey prison drone by hue alone.
    shell = (104, 96, 124)
    plate = (132, 122, 154)
    dark = (48, 44, 60)
    steel = (172, 176, 186)
    glow = (224, 96, 236)
    mesh = Mesh()
    # Three splayed legs with round feet pads.
    for index in range(3):
        angle = math.tau * index / 3 + math.pi / 6
        ox, oy = math.cos(angle) * 0.20, math.sin(angle) * 0.20
        mesh.add(box(0.08, 0.08, 0.34, dark, z0=0.10)
                 .rotated_x(math.sin(angle) * 0.5)
                 .rotated_y(math.cos(angle) * 0.5), offset=(ox, oy, 0.0))
        mesh.add(cylinder(0.09, 0.05, shell, segments=8, z0=0.0),
                 offset=(ox * 1.9, oy * 1.9, 0.0))
        mesh.add(box(0.06, 0.14, 0.06, steel, z0=0.30)
                 .rotated_z(-angle), offset=(ox * 1.4, oy * 1.4, 0.0))
    # Pedestal column and the hover skirt above the legs.
    mesh.add(cylinder(0.14, 0.22, shell, segments=9, z0=0.44))
    mesh.add(cone(0.30, 0.18, dark, segments=10, z0=0.0)
             .rotated_x(math.pi), offset=(0.0, 0.0, 0.66))
    # Diamond carapace: two stacked rotated slabs, so the hull reads as a
    # faceted shell instead of the boss's rectangular block.
    mesh.add(box(0.56, 0.56, 0.22, shell, z0=0.64).rotated_z(math.pi / 4))
    mesh.add(box(0.42, 0.42, 0.16, plate, z0=0.84).rotated_z(math.pi / 4))
    mesh.add(box(0.30, 0.30, 0.10, dark, z0=0.98).rotated_z(math.pi / 4))
    # Cannon collar with two barrels pointing to the front.
    mesh.add(cylinder(0.15, 0.10, dark, segments=10, z0=0.98),
             offset=(0.10, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(cylinder(0.055, 0.34, steel, segments=7, z0=0.0)
                 .rotated_y(math.pi / 2), offset=(0.20, sign * 0.10, 1.04))
        mesh.add(cylinder(0.075, 0.06, dark, segments=7, z0=0.0)
                 .rotated_y(math.pi / 2), offset=(0.52, sign * 0.10, 1.04))
        mesh.add(box(0.04, 0.06, 0.06, glow, z0=0.0),
                 offset=(0.57, sign * 0.10, 1.04))
    # Core lamp, antenna and four hull vents.
    mesh.add(sphere(0.06, 0.06, 0.06, glow, segments=6, rings=3, z0=0.70),
             offset=(0.0, -0.24, 0.0))
    mesh.add(cylinder(0.010, 0.26, steel, segments=4, z0=1.04),
             offset=(-0.12, 0.10, 0.0))
    mesh.add(sphere(0.020, 0.020, 0.020, glow, segments=4, rings=2, z0=1.30),
             offset=(-0.12, 0.10, 0.0))
    for sign in (-1, 1):
        for oy in (-0.12, 0.12):
            mesh.add(box(0.05, 0.08, 0.06, dark, z0=0.66),
                     offset=(sign * 0.26, oy, 0.0))
    return mesh


def _build_tengu(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _build_robed(color, accent or (30, 30, 46))
    mesh.add(sphere(0.17, 0.15, 0.15, (206, 196, 172), segments=8, rings=4,
                    z0=1.00))
    mesh.add(cone(0.08, 0.24, (206, 60, 60), segments=6, z0=1.04),
             offset=(0.0, -0.10, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.05, 0.05, 0.34, METAL, z0=0.52),
                 offset=(sign * 0.34, 0.10, 0.0))
    return mesh


def _build_yog(color: Color, accent: Color | None = None) -> Mesh:
    """Yog-Dzewa: a fleshy eye-mound with layered iris, maw and six hands.

    Deliberately built from many small primitives: the boss is a single
    creature on screen, so its polygon budget can carry the detail that makes
    the eye read as an organ instead of a ball.
    """
    flesh = shade(color, 0.88)
    dark = shade(color, 0.62)
    vein = shade(color, 1.20)
    mesh = Mesh()
    # Base flesh mound: three overlapping masses plus a pustule ring.
    mesh.add(sphere(0.96, 0.96, 0.55, dark, segments=14, rings=6, z0=-0.18))
    mesh.add(sphere(0.78, 0.72, 0.66, flesh, segments=13, rings=6, z0=0.00))
    mesh.add(sphere(0.58, 0.52, 0.48, shade(color, 0.98), segments=11, rings=5,
                    z0=0.30))
    for index in range(10):
        angle = math.tau * index / 10
        radius = 0.86
        mesh.add(sphere(0.09, 0.08, 0.08, shade(color, 1.1 + 0.05 * (index % 3)),
                        segments=6, rings=3, z0=0.05 + 0.10 * (index % 2)),
                 offset=(math.cos(angle) * radius, math.sin(angle) * radius, 0.0))
    # Blood-red eye core inside a dark flesh rim: the shrine's centre reads as
    # a wound that stares, not as a pale human eye.
    mesh.add(cylinder(0.64, 0.10, (58, 14, 20), segments=16, z0=0.70))
    mesh.add(sphere(0.50, 0.42, 0.42, (206, 52, 62), segments=14, rings=7,
                    z0=0.78))
    mesh.add(sphere(0.36, 0.30, 0.32, (238, 96, 88), segments=12, rings=6,
                    z0=0.85), offset=(0.0, -0.20, 0.0))
    mesh.add(sphere(0.26, 0.21, 0.24, (132, 16, 28), segments=11, rings=6,
                    z0=0.90), offset=(0.0, -0.30, 0.0))
    mesh.add(sphere(0.22, 0.18, 0.22, shade(color, 0.66), segments=10, rings=5,
                    z0=0.92), offset=(0.0, -0.32, 0.0))
    mesh.add(sphere(0.10, 0.08, 0.10, (18, 8, 24), segments=8, rings=4,
                    z0=0.96), offset=(0.0, -0.38, 0.0))
    for ox, oy, oz, size in ((-0.16, -0.10, 1.02, 0.07), (0.13, -0.02, 0.98, 0.045)):
        mesh.add(sphere(size, size * 0.7, size, (255, 244, 255), segments=6,
                        rings=3, z0=oz), offset=(ox, oy, 0.0))
    # Bloodshot veins crawling from the socket across the flesh.
    for index in range(12):
        angle = math.tau * index / 12 + 0.15
        for step in range(2):
            radius = 0.55 + step * 0.22
            mesh.add(box(0.035, 0.035, 0.20, vein, z0=0.62 - step * 0.08)
                     .rotated_z(angle), offset=(math.cos(angle) * radius,
                                                math.sin(angle) * radius, 0.0))
    # Eyelid spikes.
    for index in range(7):
        angle = math.pi + math.pi * index / 6
        mesh.add(cone(0.06, 0.22, shade(flesh, 1.15), segments=5, z0=0.86),
                 offset=(math.cos(angle) * 0.46, -0.20, 0.0))
    # The maw under the eye: dark opening ringed with fangs.
    mesh.add(sphere(0.36, 0.18, 0.20, (26, 10, 28), segments=10, rings=4,
                    z0=0.42), offset=(0.0, -0.52, 0.0))
    for index in range(9):
        angle = math.pi + math.pi * index / 8
        mesh.add(cone(0.035, 0.13, (226, 212, 190), segments=4, z0=0.44),
                 offset=(math.cos(angle) * 0.30, -0.62, 0.0))
    # Six segmented tendrils with joint knobs and claw tips.
    for index in range(6):
        angle = math.tau * index / 6 + 0.25
        px = py = 0.0
        for step in range(4):
            fraction = (step + 1) / 4
            radius = 0.62 + fraction * 0.55
            px = math.cos(angle) * radius
            py = math.sin(angle) * radius
            z = 0.10 + fraction * 0.42 - 0.10 * fraction * fraction
            width = 0.13 - step * 0.022
            mesh.add(box(width, width, 0.24, shade(flesh, 1.0 - step * 0.05))
                     .rotated_z(angle), offset=(px, py, z))
            mesh.add(sphere(width * 0.85, width * 0.85, width * 0.85,
                            shade(vein, 1.05), segments=6, rings=3,
                            z0=z + 0.12), offset=(px, py, 0.0))
        for claw in (-1, 0, 1):
            mesh.add(cone(0.035, 0.16, (222, 206, 226), segments=4, z0=0.44),
                     offset=(px + claw * 0.06, py, 0.0))
    # Four hands on shorter stalks, claws spread toward the hero.
    for index in range(4):
        angle = math.tau * index / 4 + 0.8
        hx = math.cos(angle) * 0.62
        hy = math.sin(angle) * 0.62
        mesh.add(box(0.11, 0.11, 0.46, shade(flesh, 0.92), z0=0.34),
                 offset=(hx, hy, 0.0))
        mesh.add(box(0.22, 0.18, 0.10, shade(color, 1.05), z0=0.66),
                 offset=(hx, hy, 0.0))
        for finger in range(3):
            mesh.add(cone(0.030, 0.17, (216, 198, 214), segments=4, z0=0.70),
                     offset=(hx + (finger - 1) * 0.075, hy - 0.10, 0.0))
    # Crown of bone spikes around the top of the mound.
    for index in range(8):
        angle = math.tau * index / 8
        mesh.add(cone(0.05, 0.26, (206, 190, 204), segments=4, z0=0.56),
                 offset=(math.cos(angle) * 0.62, math.sin(angle) * 0.62, 0.0))
    return mesh


def _build_demon(color: Color, accent: Color | None = None) -> Mesh:
    """A winged, horned demon warrior with hooves, claws and a barbed tail."""
    accent = accent or shade(color, 0.68)
    mesh = Mesh()
    # Digitigrade legs and hooves.
    for sign in (-1, 1):
        mesh.add(box(0.15, 0.20, 0.30, shade(color, 0.86), z0=0.10),
                 offset=(sign * 0.16, 0.0, 0.0))
        mesh.add(box(0.13, 0.26, 0.14, shade(color, 0.78), z0=0.0),
                 offset=(sign * 0.16, -0.05, 0.0))
        mesh.add(box(0.14, 0.14, 0.06, (42, 32, 30), z0=0.0),
                 offset=(sign * 0.16, -0.14, 0.0))
    # Torso and rib plates.
    mesh.add(box(0.44, 0.30, 0.44, color, z0=0.38))
    for index in range(3):
        mesh.add(box(0.34 - index * 0.03, 0.05, 0.05, shade(accent, 1.1),
                     z0=0.50 + index * 0.09), offset=(0.0, -0.17, 0.0))
    mesh.add(box(0.30, 0.24, 0.05, shade(accent, 1.2), z0=0.40),
             offset=(0.0, -0.17, 0.0))
    # Arms with claws and spiked elbows.
    for sign in (-1, 1):
        mesh.add(box(0.13, 0.15, 0.36, shade(color, 0.92), z0=0.44),
                 offset=(sign * 0.30, 0.0, 0.0))
        mesh.add(cone(0.05, 0.13, shade(accent, 1.25), segments=4, z0=0.62),
                 offset=(sign * 0.36, 0.10, 0.0))
        for finger in range(3):
            mesh.add(cone(0.025, 0.11, (226, 210, 196), segments=4, z0=0.34),
                     offset=(sign * 0.33, -0.08 + finger * 0.06, 0.0))
    # Wings: bone spars with membranes.
    for sign in (-1, 1):
        mesh.add(box(0.34, 0.03, 0.42, shade(accent, 0.92), z0=0.62)
                 .rotated_y(sign * 0.5), offset=(sign * 0.30, 0.18, 0.0))
        mesh.add(box(0.26, 0.02, 0.30, shade(accent, 0.74), z0=0.50)
                 .rotated_y(sign * 0.9), offset=(sign * 0.46, 0.22, 0.0))
        for spar in range(2):
            mesh.add(box(0.03, 0.03, 0.44 - spar * 0.10, shade(accent, 1.2),
                         z0=0.52 + spar * 0.06),
                     offset=(sign * (0.32 + spar * 0.12), 0.16, 0.0))
    # Head, horns, burning eyes and a fanged mouth.
    mesh.add(sphere(0.16, 0.15, 0.16, shade(color, 1.02), segments=8, rings=4,
                    z0=0.84))
    for sign in (-1, 1):
        mesh.add(cone(0.055, 0.26, (206, 194, 176), segments=5, z0=1.00)
                 .rotated_z(sign * 0.45), offset=(sign * 0.12, 0.03, 0.0))
        mesh.add(box(0.045, 0.02, 0.025, (255, 220, 120), z0=0.88),
                 offset=(sign * 0.07, -0.14, 0.0))
    mesh.add(box(0.16, 0.06, 0.04, (40, 18, 18), z0=0.80),
             offset=(0.0, -0.15, 0.0))
    for index in range(4):
        mesh.add(cone(0.018, 0.05, (236, 226, 206), segments=4, z0=0.80),
                 offset=(-0.05 + index * 0.033, -0.17, 0.0))
    # Barbed tail.
    mesh.add(box(0.07, 0.07, 0.34, shade(accent, 0.95), z0=0.34)
             .rotated_y(0.9), offset=(0.0, 0.26, 0.0))
    mesh.add(octahedron(0.065, shade(accent, 0.8), z0=0.30),
             offset=(0.0, 0.46, 0.0))
    return mesh


def _build_hellhound(color: Color, accent: Color | None = None) -> Mesh:
    """A low, four-legged hellhound with a spiked spine and ember jaws."""
    accent = accent or shade(color, 0.66)
    mesh = Mesh()
    mesh.add(box(0.62, 0.30, 0.30, color, z0=0.24))
    mesh.add(box(0.22, 0.24, 0.22, shade(color, 1.06), z0=0.26),
             offset=(0.38, 0.0, 0.0))
    mesh.add(box(0.30, 0.22, 0.08, (46, 20, 16), z0=0.24),
             offset=(0.52, 0.0, 0.0))
    for index in range(4):
        mesh.add(cone(0.020, 0.06, (238, 226, 206), segments=4, z0=0.22),
                 offset=(0.62, -0.07 + index * 0.045, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.045, 0.16, (54, 40, 38), segments=5, z0=0.40),
                 offset=(0.36, sign * 0.10, 0.0))
        mesh.add(box(0.045, 0.02, 0.02, (255, 190, 90), z0=0.36),
                 offset=(0.45, sign * 0.07, 0.0))
    for ox, oy in ((0.24, 0.16), (0.24, -0.16), (-0.24, 0.16), (-0.24, -0.16)):
        mesh.add(box(0.09, 0.09, 0.26, shade(accent, 0.9), z0=0.0),
                 offset=(ox, oy, 0.0))
        mesh.add(box(0.12, 0.11, 0.05, (44, 36, 32), z0=0.0),
                 offset=(ox, oy, 0.0))
    for index in range(5):
        mesh.add(cone(0.05, 0.18, (208, 198, 184), segments=4, z0=0.44),
                 offset=(-0.24 + index * 0.14, 0.0, 0.0))
    mesh.add(box(0.10, 0.10, 0.30, shade(accent, 1.0), z0=0.34)
             .rotated_y(-0.7), offset=(-0.34, 0.0, 0.0))
    return mesh


def _build_yog_spawn(color: Color, accent: Color | None = None) -> Mesh:
    """A small eye-sprout of Yog-Dzewa."""
    mesh = Mesh()
    mesh.add(sphere(0.20, 0.18, 0.18, shade(color, 0.9), segments=8, rings=4,
                    z0=0.06))
    mesh.add(sphere(0.10, 0.08, 0.09, (238, 214, 238), segments=7, rings=4,
                    z0=0.16), offset=(0.0, -0.12, 0.0))
    mesh.add(sphere(0.045, 0.04, 0.045, (30, 10, 36), segments=6, rings=3,
                    z0=0.18), offset=(0.0, -0.18, 0.0))
    for index in range(3):
        angle = math.tau * index / 3
        mesh.add(box(0.04, 0.04, 0.20, shade(color, 0.8), z0=0.26)
                 .rotated_z(angle), offset=(0.0, 0.04, 0.0))
    return mesh


def _build_abyss_mage(color: Color, accent: Color | None = None) -> Mesh:
    """A hooded abyss mage: robe, horned hood, staff and floating embers."""
    accent = accent or shade(color, 0.62)
    mesh = _build_robed(color, accent)
    mesh.add(box(0.30, 0.22, 0.06, accent, z0=0.98))
    for sign in (-1, 1):
        mesh.add(cone(0.045, 0.20, (206, 188, 168), segments=4, z0=1.04)
                 .rotated_z(sign * 0.5), offset=(sign * 0.10, 0.04, 0.0))
    mesh.add(box(0.035, 0.035, 0.86, WOOD, z0=0.10),
             offset=(-0.34, -0.04, 0.0))
    mesh.add(sphere(0.10, 0.09, 0.09, color, segments=7, rings=4, z0=0.96),
             offset=(-0.34, -0.04, 0.0))
    for index in range(3):
        angle = math.tau * index / 3 + 0.6
        mesh.add(sphere(0.045, 0.04, 0.04, shade(color, 1.25), segments=5, rings=3,
                        z0=0.62 + index * 0.12),
                 offset=(math.cos(angle) * 0.36, math.sin(angle) * 0.36, 0.0))
    return mesh


def _build_fist(base: Color) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.95, 0.75, 0.75, base, z0=0.20))
    for index in range(4):
        mesh.add(box(0.19, 0.20, 0.24, shade(base, 1.18), z0=0.16),
                 offset=(-0.30 + index * 0.20, -0.40, 0.0))
    mesh.add(box(0.20, 0.22, 0.30, shade(base, 0.8), z0=0.34),
             offset=(0.48, 0.0, 0.0))
    mesh.add(sphere(0.13, 0.13, 0.13, (250, 235, 210), segments=7, rings=4,
                    z0=0.42), offset=(-0.18, 0.38, 0.0))
    return mesh


def _build_chest(opened: bool = False) -> Mesh:
    wood = (98, 62, 32)
    metal = (128, 116, 92)
    mesh = Mesh()
    mesh.add(box(0.72, 0.46, 0.34, wood, z0=0.0))
    mesh.add(box(0.76, 0.50, 0.06, shade(wood, 0.72), z0=0.34))
    for x in (-0.28, 0.0, 0.28):
        mesh.add(box(0.055, 0.48, 0.36, metal, z0=0.0), offset=(x, 0.0, 0.0))
    mesh.add(box(0.74, 0.06, 0.36, metal, z0=0.0), offset=(0.0, 0.0, 0.0))
    if opened:
        mesh.add(box(0.72, 0.44, 0.09, shade(wood, 1.16), z0=0.0),
                 offset=(0.0, -0.28, 0.52))
        mesh.add(box(0.60, 0.30, 0.05, (232, 188, 92), z0=0.0),
                 offset=(0.0, 0.0, 0.30))
    else:
        mesh.add(wedge(0.72, 0.46, 0.18, shade(wood, 1.1), z0=0.36))
        mesh.add(box(0.12, 0.10, 0.12, (196, 158, 74), z0=0.31),
                 offset=(0.0, -0.24, 0.0))
        mesh.add(sphere(0.035, 0.03, 0.035, (32, 26, 18), segments=5, rings=3,
                        z0=0.34), offset=(0.0, -0.30, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.08, 0.08, 0.16, shade(metal, 0.8), z0=0.0),
                 offset=(sign * 0.39, 0.0, 0.0))
        # Side handles and corner brackets.
        mesh.add(box(0.05, 0.14, 0.05, shade(metal, 1.12), z0=0.16),
                 offset=(sign * 0.385, 0.0, 0.0))
        mesh.add(box(0.10, 0.06, 0.20, shade(metal, 0.92), z0=0.0),
                 offset=(sign * 0.30, -0.24, 0.0))
        # Lid hinge barrels along the back edge, centred on their axis.
        mesh.add(cylinder(0.030, 0.10, shade(metal, 1.08), segments=6,
                          z0=-0.05).rotated_y(math.pi / 2),
                 offset=(sign * 0.26, 0.24, 0.36))
    # Iron lock plate with an actual keyhole and two rivets.
    mesh.add(box(0.14, 0.045, 0.16, (154, 132, 72), z0=0.10),
             offset=(0.0, -0.255, 0.0))
    mesh.add(box(0.035, 0.020, 0.055, (26, 20, 16), z0=0.15),
             offset=(0.0, -0.280, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.018, 0.010, 0.018, (206, 186, 130), segments=5,
                        rings=3, z0=0.20),
                 offset=(sign * 0.045, -0.272, 0.0))
    return mesh


def _build_chest_locked(color: Color, accent: Color | None = None) -> Mesh:
    """Locked vault chest: heavy iron bands, a padlock and a gold trim."""
    mesh = Mesh()
    wood = (86, 54, 30)
    iron = (104, 106, 112)
    mesh.add(box(0.74, 0.48, 0.36, wood, z0=0.0))
    mesh.add(wedge(0.76, 0.48, 0.20, shade(wood, 1.08), z0=0.36))
    for x in (-0.30, 0.0, 0.30):
        mesh.add(box(0.07, 0.50, 0.40, iron, z0=0.0), offset=(x, 0.0, 0.0))
    for z in (0.04, 0.30):
        mesh.add(box(0.80, 0.07, 0.07, iron, z0=z))
    # Padlock plate and the keyhole the floor key fits into.
    mesh.add(box(0.20, 0.08, 0.24, (188, 158, 78), z0=0.18),
             offset=(0.0, -0.26, 0.0))
    mesh.add(box(0.05, 0.09, 0.10, (28, 22, 16), z0=0.22),
             offset=(0.0, -0.30, 0.0))
    mesh.add(ring(0.09, 0.02, (214, 186, 96), segments=10, z0=0.34),
             offset=(0.0, -0.26, 0.0))
    return mesh


def _build_mimic_chest(color: Color, accent: Color | None = None) -> Mesh:
    """The *disguise*: an ordinary chest with a very faint reddish-brown grain.

    It must be possible to walk past it; only an attentive player notices the
    warm tint, the slightly uneven lid seam and the two dim pinprick eyes.
    """
    wood = (116, 84, 70)
    trim = (124, 92, 78)
    mesh = Mesh()
    mesh.add(box(0.72, 0.46, 0.34, wood, z0=0.0))
    mesh.add(wedge(0.72, 0.46, 0.18, shade(wood, 1.06), z0=0.36))
    for x in (-0.28, 0.0, 0.28):
        mesh.add(box(0.055, 0.48, 0.36, trim, z0=0.0), offset=(x, 0.0, 0.0))
    mesh.add(box(0.74, 0.06, 0.36, shade(trim, 0.9), z0=0.0))
    # Uneven lid seam: one corner sits a hair too high.
    mesh.add(box(0.20, 0.05, 0.03, shade(wood, 0.72), z0=0.35),
             offset=(-0.24, -0.20, 0.0))
    # Two dim eyes just under the lid, the only real tell.
    for x in (-0.10, 0.10):
        mesh.add(box(0.045, 0.02, 0.025, (168, 96, 82), z0=0.33),
                 offset=(x, -0.235, 0.0))
    mesh.add(box(0.12, 0.10, 0.10, (150, 122, 70), z0=0.31),
             offset=(0.0, -0.24, 0.0))
    return mesh


def _build_mimic(color: Color, accent: Color | None = None) -> Mesh:
    """A chest that is alive: faint reddish-brown wood, teeth and an eye."""
    wood = (116, 80, 66)          # deliberate, very faint reddish brown
    trim = (126, 92, 78)
    mesh = Mesh()
    mesh.add(box(0.74, 0.50, 0.34, wood, z0=0.0))
    mesh.add(wedge(0.76, 0.50, 0.20, trim, z0=0.36))
    for x in (-0.29, 0.29):
        mesh.add(box(0.07, 0.52, 0.38, shade(wood, 0.82), z0=0.0),
                 offset=(x, 0.0, 0.0))
    # The lid is open a crack: a dark maw lined with blunt teeth.
    mesh.add(box(0.66, 0.42, 0.07, (38, 22, 22), z0=0.40),
             offset=(0.0, -0.02, 0.0))
    for index in range(6):
        mesh.add(box(0.055, 0.06, 0.08, (226, 214, 186), z0=0.0),
                 offset=(-0.26 + index * 0.105, -0.20, 0.38))
    mesh.add(box(0.10, 0.06, 0.10, (232, 206, 120), z0=0.44),
             offset=(-0.16, -0.22, 0.0))
    mesh.add(sphere(0.035, 0.03, 0.035, (24, 18, 16), segments=5, rings=3,
                    z0=0.20), offset=(0.0, -0.30, 0.30))
    return mesh


def _build_well(color: Color, accent: Color | None = None) -> Mesh:
    """A small stone healing well with a bucket and a red-glowing basin."""
    stone = (118, 108, 96)
    mesh = Mesh()
    for index in range(8):
        angle = math.tau * index / 8
        mesh.add(box(0.24, 0.16, 0.34, shade(stone, 1.0 - 0.06 * (index % 2)),
                     z0=0.0),
                 offset=(math.cos(angle) * 0.34, math.sin(angle) * 0.34, 0.0))
    mesh.add(cylinder(0.34, 0.06, (44, 54, 56), segments=10, z0=0.30))
    mesh.add(cylinder(0.30, 0.02, (150, 44, 40), segments=10, z0=0.34))
    for sign in (-1, 1):
        mesh.add(box(0.06, 0.06, 0.62, (92, 66, 40), z0=0.34),
                 offset=(sign * 0.30, 0.0, 0.0))
    mesh.add(box(0.70, 0.08, 0.06, (92, 66, 40), z0=0.94))
    # Rope, pulley and a bucket hanging over the glowing basin.
    mesh.add(cylinder(0.04, 0.18, (150, 140, 120), segments=5, z0=0.82),
             offset=(0.0, 0.0, 0.0))
    mesh.add(box(0.018, 0.018, 0.26, (126, 106, 74), z0=0.68))
    mesh.add(cylinder(0.055, 0.10, (110, 82, 48), segments=7, z0=0.58))
    mesh.add(ring(0.058, 0.010, (168, 146, 94), segments=8, z0=0.67))
    # Roof shingles and moss on the windward stones.
    for index in range(3):
        mesh.add(box(0.68 - index * 0.10, 0.10, 0.045,
                     (96, 76, 52) if index % 2 else (78, 60, 42), z0=1.01),
                 offset=(0.0, -0.03 + index * 0.06, 0.0))
    for ox, oy in ((-0.32, 0.18), (0.28, -0.24), (0.12, 0.30)):
        mesh.add(box(0.10, 0.06, 0.03, (82, 102, 62), z0=0.30),
                 offset=(ox, oy, 0.0))
    return mesh


def _build_item_small_heal(color: Color, accent: Color | None = None) -> Mesh:
    """A pocket-sized red draught with a white cross on the glass."""
    mesh = _build_item_potion(shade(color, 1.06), accent)
    mesh.add(box(0.09, 0.012, 0.026, (246, 232, 232), z0=0.17),
             offset=(0.0, -0.155, 0.0))
    mesh.add(box(0.026, 0.012, 0.09, (246, 232, 232), z0=0.14),
             offset=(0.0, -0.155, 0.0))
    mesh.add(ring(0.11, 0.012, (236, 206, 210), segments=10, z0=0.20))
    return mesh


def _build_item_ankh(color: Color, accent: Color | None = None) -> Mesh:
    """An Egyptian ankh: gold loop, crossbar and stem with a small gem."""
    gold = (232, 196, 88)
    dark = (176, 138, 50)
    mesh = Mesh()
    mesh.add(ring(0.115, 0.032, gold, segments=14, z0=0.30))
    mesh.add(box(0.055, 0.048, 0.30, gold, z0=0.0))
    mesh.add(box(0.30, 0.048, 0.055, gold, z0=0.21))
    mesh.add(box(0.34, 0.038, 0.040, dark, z0=0.20))
    mesh.add(box(0.085, 0.052, 0.060, dark, z0=0.02))
    mesh.add(octahedron(0.055, (252, 240, 190), z0=0.31))
    mesh.add(sphere(0.036, 0.030, 0.034, (255, 230, 130), segments=6, rings=3,
                    z0=0.30), offset=(0.0, 0.0, 0.0))
    return mesh


def _build_green_backpack(color: Color, accent: Color | None = None) -> Mesh:
    """A slightly green canvas rucksack, the Ankh's loot bag."""
    canvas = (86, 128, 74)
    dark = (60, 92, 52)
    leather = (108, 84, 52)
    mesh = Mesh()
    mesh.add(box(0.52, 0.34, 0.46, canvas, z0=0.05))
    mesh.add(box(0.44, 0.26, 0.16, dark, z0=0.34), offset=(0.0, -0.03, 0.0))
    mesh.add(box(0.34, 0.20, 0.12, shade(canvas, 1.12), z0=0.20),
             offset=(0.0, -0.20, 0.0))
    mesh.add(box(0.10, 0.05, 0.24, leather, z0=0.30),
             offset=(-0.16, -0.20, 0.0))
    mesh.add(box(0.10, 0.05, 0.24, leather, z0=0.30),
             offset=(0.16, -0.20, 0.0))
    mesh.add(box(0.05, 0.05, 0.40, leather, z0=0.44),
             offset=(-0.14, 0.0, 0.0))
    mesh.add(box(0.05, 0.05, 0.40, leather, z0=0.44),
             offset=(0.14, 0.0, 0.0))
    mesh.add(box(0.12, 0.06, 0.08, (206, 178, 98), z0=0.16),
             offset=(0.0, -0.22, 0.0))
    return mesh


def _build_crystal(color: Color, accent: Color | None = None) -> Mesh:
    """DM-300's energy crystal: faceted spire on a cracked stone socket."""
    gem = (126, 224, 244)
    spark = (222, 250, 255)
    mesh = Mesh()
    for index in range(5):
        angle = math.tau * index / 5
        mesh.add(box(0.20, 0.16, 0.16, (96, 92, 88), z0=0.0),
                 offset=(math.cos(angle) * 0.20, math.sin(angle) * 0.20, 0.0))
    mesh.add(octahedron(0.30, gem, z0=0.10))
    mesh.add(octahedron(0.20, spark, z0=0.32))
    mesh.add(octahedron(0.11, (250, 254, 255), z0=0.52))
    for sign in (-1, 1):
        mesh.add(wedge(0.10, 0.26, 0.10, gem, z0=0.08),
                 offset=(sign * 0.20, 0.0, 0.0))
    return mesh


def _build_barricade(color: Color, accent: Color | None = None) -> Mesh:
    """A rough wooden barricade: crossed planks, two posts, iron nails."""
    wood = (120, 88, 52)
    dark = (86, 62, 38)
    iron = (108, 104, 98)
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.10, 0.86, dark, z0=0.0),
                 offset=(sign * 0.40, 0.0, 0.0))
    mesh.add(box(0.94, 0.11, 0.13, wood, z0=0.30))
    mesh.add(box(0.90, 0.10, 0.12, shade(wood, 0.86), z0=0.52)
             .rotated_z(0.018))
    mesh.add(box(0.98, 0.12, 0.12, wood, z0=0.10).rotated_z(-0.014))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.10, 0.90, shade(wood, 1.08), z0=0.0)
                 .rotated_z(sign * 0.32), offset=(0.0, -0.06, 0.0))
    for ox in (-0.34, 0.34):
        mesh.add(box(0.035, 0.035, 0.035, iron, z0=0.34), offset=(ox, -0.07, 0.0))
    return mesh


def _build_stone_column(color: Color, accent: Color | None = None) -> Mesh:
    """A short, broken stone column used to close a wide opening visually."""
    stone = (138, 128, 112)
    mesh = Mesh()
    mesh.add(box(0.54, 0.54, 0.12, shade(stone, 0.82), z0=0.0))
    mesh.add(cylinder(0.20, 0.62, stone, segments=10, z0=0.10))
    mesh.add(box(0.44, 0.44, 0.11, shade(stone, 1.08), z0=0.70))
    mesh.add(box(0.30, 0.26, 0.10, shade(stone, 0.92), z0=0.78),
             offset=(0.03, 0.02, 0.0))
    for index in range(4):
        angle = math.tau * index / 4
        mesh.add(box(0.10, 0.10, 0.14, shade(stone, 0.9), z0=0.0),
                 offset=(math.cos(angle) * 0.30, math.sin(angle) * 0.30, 0.0))
    return mesh


def _build_dwarf_statue(color: Color, accent: Color | None = None) -> Mesh:
    """A small carved dwarf on a plinth: solid, but open enough to see past.

    The statue occupies its tile for movement only; the silhouette is narrow
    (an axe, a bearded head) so line of sight still passes between the parts.
    """
    stone = (132, 126, 114)
    dark = shade(stone, 0.70)
    gold = (150, 126, 80)
    mesh = Mesh()
    # Plinth and a cracked base course.
    mesh.add(box(0.66, 0.66, 0.18, dark, z0=0.0))
    mesh.add(box(0.58, 0.58, 0.06, shade(stone, 1.08), z0=0.18))
    mesh.add(box(0.12, 0.05, 0.10, shade(stone, 0.62), z0=0.0),
             offset=(0.22, -0.26, 0.0))
    # Stout legs and boots.
    for sign in (-1, 1):
        mesh.add(box(0.15, 0.20, 0.26, shade(stone, 0.86), z0=0.22),
                 offset=(sign * 0.13, 0.02, 0.0))
        mesh.add(box(0.18, 0.24, 0.08, dark, z0=0.22),
                 offset=(sign * 0.13, 0.0, 0.0))
    # Robe, cuirass and a gold belt.
    mesh.add(cone(0.28, 0.34, shade(stone, 0.92), segments=8, z0=0.44))
    mesh.add(box(0.42, 0.28, 0.28, stone, z0=0.60))
    mesh.add(box(0.44, 0.30, 0.06, gold, z0=0.58))
    mesh.add(box(0.20, 0.05, 0.16, shade(stone, 1.12), z0=0.66),
             offset=(0.0, -0.16, 0.0))
    # Shoulders and arms gripping a stone axe.
    for sign in (-1, 1):
        mesh.add(box(0.17, 0.22, 0.13, shade(stone, 0.90), z0=0.80),
                 offset=(sign * 0.25, 0.0, 0.0))
        mesh.add(box(0.11, 0.14, 0.28, shade(stone, 0.84), z0=0.54),
                 offset=(sign * 0.27, -0.02, 0.0))
        mesh.add(sphere(0.065, 0.060, 0.060, shade(stone, 0.96), segments=6,
                        rings=3, z0=0.48), offset=(sign * 0.27, -0.06, 0.0))
    mesh.add(box(0.045, 0.045, 0.80, shade(stone, 0.72), z0=0.02),
             offset=(0.28, -0.10, 0.0))
    mesh.add(box(0.26, 0.06, 0.20, shade(stone, 1.10), z0=0.68),
             offset=(0.40, -0.10, 0.0))
    mesh.add(box(0.12, 0.05, 0.16, shade(stone, 0.78), z0=0.70),
             offset=(0.52, -0.10, 0.0))
    # Head, helmet, braided beard and a carved eye line.
    mesh.add(sphere(0.145, 0.135, 0.125, shade(stone, 1.02), segments=8,
                    rings=4, z0=0.88))
    mesh.add(cone(0.17, 0.16, shade(stone, 0.90), segments=7, z0=1.02))
    mesh.add(box(0.22, 0.10, 0.03, gold, z0=1.06), offset=(0.0, -0.08, 0.0))
    mesh.add(box(0.22, 0.06, 0.26, shade(stone, 0.80), z0=0.66),
             offset=(0.0, -0.16, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.035, 0.24, shade(stone, 0.84), z0=0.46),
                 offset=(sign * 0.055, -0.19, 0.0))
        mesh.add(box(0.032, 0.02, 0.020, dark, z0=0.96),
                 offset=(sign * 0.050, -0.132, 0.0))
    # Weathering: a chipped shoulder and a moss stain.
    mesh.add(box(0.10, 0.08, 0.06, shade(stone, 0.66), z0=0.88),
             offset=(-0.29, 0.02, 0.0))
    mesh.add(box(0.16, 0.03, 0.10, (78, 92, 60), z0=0.24),
             offset=(0.10, -0.30, 0.0))
    return mesh


def _build_bookshelf(color: Color, accent: Color | None = None) -> Mesh:
    """A tall dwarven bookcase: frame, three shelves and rows of book spines."""
    wood = (82, 58, 38)
    dark = shade(wood, 0.72)
    gold = (156, 128, 78)
    spines = ((126, 46, 42), (54, 78, 104), (92, 106, 58), (124, 96, 54),
              (78, 58, 94), (146, 126, 92))
    mesh = Mesh()
    mesh.add(box(0.92, 0.20, 1.42, dark, z0=0.08))
    mesh.add(box(0.98, 0.24, 0.10, wood, z0=0.0))
    mesh.add(box(0.98, 0.26, 0.08, wood, z0=1.48))
    mesh.add(box(0.86, 0.06, 0.04, gold, z0=1.40),
             offset=(0.0, -0.11, 0.0))
    for index, z in enumerate((0.18, 0.56, 0.94, 1.30)):
        mesh.add(box(0.92, 0.24, 0.045, wood, z0=z))
        # Five fat, readable spines per shelf; one gold ribbon marks the row.
        x = -0.38
        for row in range(5):
            width = 0.090 + 0.026 * ((row * 5 + index) % 3)
            height = 0.23 + 0.040 * ((row * 7 + index) % 4)
            mesh.add(box(width, 0.10, height,
                         spines[(row + index * 2) % len(spines)], z0=z + 0.045),
                     offset=(x + width * 0.5, -0.065, 0.0))
            x += width + 0.035
        mesh.add(box(0.74, 0.012, 0.022, gold, z0=z + 0.20),
                 offset=(0.0, -0.122, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.06, 0.26, 1.34, wood, z0=0.12),
                 offset=(sign * 0.46, 0.0, 0.0))
        mesh.add(box(0.08, 0.28, 0.10, shade(wood, 1.08), z0=1.42),
                 offset=(sign * 0.46, 0.0, 0.0))
    mesh.add(box(0.46, 0.06, 0.08, gold, z0=0.02),
             offset=(0.0, -0.10, 0.0))
    return mesh


def _build_bookshelf_burning(color: Color, accent: Color | None = None) -> Mesh:
    """The same bookcase, alight: charred frame and licking flames."""
    mesh = _build_bookshelf(color, accent)
    ember = (72, 46, 34)
    mesh.add(box(0.70, 0.16, 0.34, ember, z0=0.62),
             offset=(0.0, -0.04, 0.0))
    for index in range(7):
        ox = -0.34 + index * 0.11
        oz = 0.72 + 0.16 * (index % 3)
        height = 0.20 + 0.08 * ((index * 3) % 3)
        mesh.add(cone(0.055, height, (228, 118, 44), segments=4, z0=oz),
                 offset=(ox, -0.10, 0.0))
        mesh.add(cone(0.028, height * 0.62, (250, 198, 96), segments=4,
                      z0=oz + 0.04), offset=(ox, -0.12, 0.0))
    return mesh


def build_tall_grass(color: Color, height: float = 1.05) -> Mesh:
    """Character-high grass: a dense clump of tapered blades.

    Built at unit height and scaled by the caller, so one cached mesh serves
    every block on the floor without a per-tile mesh allocation.  The blade
    tips carry no separate seed-head boxes any more: at 0.026 tiles wide they
    were sub-pixel past a couple of tiles but cost five boxes (25 of the old
    60 faces) on every single block, and a cave floor is full of them.
    """
    mesh = Mesh()
    tones = (0.78, 0.88, 1.02)
    for index in range(5):
        angle = math.tau * index / 5
        radius = 0.06 + 0.29 * ((index * 7) % 11) / 11.0
        ox = math.cos(angle) * radius
        oy = math.sin(angle) * radius
        blade_h = 0.78 + 0.28 * ((index * 5) % 9) / 9.0
        width = 0.036 + 0.020 * ((index * 3) % 4) / 4.0
        mesh.add(cone(width, blade_h, shade(color, tones[index % 3]),
                      segments=3, z0=0.0),
                 offset=(ox, oy, 0.0))
    for index in range(1):
        angle = math.tau * index + 0.3
        mesh.add(box(0.040, 0.040, 0.20, shade(color, 0.70), z0=0.0),
                 offset=(math.cos(angle) * 0.18, math.sin(angle) * 0.18, 0.0))
    return mesh.scaled(1.0, 1.0, height)


def _build_item_diamond_key(color: Color, accent: Color | None = None) -> Mesh:
    """A key cut from a single diamond: faceted bow, slim shaft, two teeth."""
    gem = (198, 234, 248)
    spark = (244, 252, 255)
    mesh = Mesh()
    mesh.add(octahedron(0.13, gem, z0=0.12))
    mesh.add(octahedron(0.075, spark, z0=0.18), offset=(0.0, -0.03, 0.0))
    mesh.add(box(0.030, 0.030, 0.34, shade(gem, 0.95), z0=0.0))
    mesh.add(box(0.10, 0.024, 0.030, gem, z0=0.06), offset=(0.05, 0.0, 0.0))
    mesh.add(box(0.07, 0.024, 0.030, gem, z0=0.06), offset=(0.04, 0.0, 0.10))
    mesh.add(sphere(0.030, 0.026, 0.030, spark, segments=6, rings=3, z0=0.0))
    return mesh


def _build_item_floor_key(color: Color, accent: Color | None = None) -> Mesh:
    steel = (206, 178, 96)
    mesh = Mesh()
    mesh.add(ring(0.10, 0.025, steel, segments=10, z0=0.10))
    mesh.add(box(0.035, 0.035, 0.26, steel, z0=0.0), offset=(0.0, 0.0, 0.10))
    mesh.add(box(0.10, 0.03, 0.04, steel, z0=0.06), offset=(0.06, 0.0, 0.0))
    mesh.add(box(0.07, 0.03, 0.04, steel, z0=0.06), offset=(0.05, 0.0, 0.06))
    mesh.add(sphere(0.04, 0.03, 0.03, (232, 206, 138), segments=5, rings=3,
                    z0=0.0), offset=(0.10, 0.0, 0.02))
    return mesh


def _build_bone_pile(color: Color, accent: Color | None = None) -> Mesh:
    bone = (206, 198, 170)
    mesh = Mesh()
    mesh.add(sphere(0.38, 0.30, 0.10, shade(bone, 0.6), segments=9, rings=4, z0=0.0))
    mesh.add(sphere(0.16, 0.15, 0.16, bone, segments=8, rings=4, z0=0.10),
             offset=(-0.16, 0.02, 0.0))
    mesh.add(sphere(0.14, 0.13, 0.14, shade(bone, 0.92), segments=8, rings=4,
                    z0=0.08), offset=(0.18, 0.10, 0.0))
    for angle, ox, oy in ((-0.4, -0.34, -0.18), (0.5, 0.30, -0.20),
                          (0.1, 0.05, 0.26), (-0.9, 0.36, 0.12),
                          (1.2, -0.30, 0.20)):
        mesh.add(box(0.34, 0.045, 0.045, shade(bone, 0.9), z0=0.06)
                 .rotated_z(angle), offset=(ox, oy, 0.0))
    mesh.add(box(0.30, 0.06, 0.05, bone, z0=0.16), offset=(0.0, 0.0, 0.0))
    for x in (-0.09, 0.0, 0.09):
        mesh.add(box(0.035, 0.035, 0.20, bone, z0=0.0),
                 offset=(x, 0.10, 0.0))
    mesh.add(sphere(0.035, 0.03, 0.03, (30, 24, 18), segments=5, rings=3,
                    z0=0.17), offset=(-0.20, 0.02, 0.0))
    mesh.add(sphere(0.035, 0.03, 0.03, (30, 24, 18), segments=5, rings=3,
                    z0=0.17), offset=(-0.10, 0.02, 0.0))
    return mesh


def _build_stairs_up(color: Color, accent: Color | None = None) -> Mesh:
    stone = (132, 116, 86)
    mesh = Mesh()
    for index in range(5):
        mesh.add(box(0.86 - index * 0.10, 0.80 - index * 0.08, 0.16,
                     shade(stone, 1.0 - index * 0.05), z0=index * 0.16),
                 offset=(0.0, index * 0.06, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.06, 0.90, 0.20, shade(stone, 0.72), z0=0.0),
                 offset=(sign * 0.43, 0.0, 0.0))
        mesh.add(sphere(0.055, 0.055, 0.08, GOLD, segments=6, rings=3, z0=0.70),
                 offset=(sign * 0.43, -0.38, 0.0))
    return mesh


def _build_stairs_down(color: Color, accent: Color | None = None) -> Mesh:
    """A real descending stairwell: steps sink below the floor into a shaft."""
    stone = (112, 98, 74)
    mesh = Mesh()
    # Shaft walls and a dark bottom far below the walkable surface.
    for sign in (-1, 1):
        mesh.add(box(0.07, 0.92, 1.00, shade(stone, 0.62), z0=-0.92),
                 offset=(sign * 0.46, 0.0, 0.0))
        mesh.add(box(0.92, 0.07, 1.00, shade(stone, 0.58), z0=-0.92),
                 offset=(0.0, sign * 0.46, 0.0))
    mesh.add(box(0.86, 0.86, 0.05, (10, 9, 8), z0=-0.96))
    # Five steps, each lower and further back: the last is well under the map.
    for index in range(5):
        z = -0.02 - index * 0.19
        mesh.add(box(0.78, 0.17, 0.19, shade(stone, 0.92 - index * 0.08), z0=z),
                 offset=(0.0, -0.30 + index * 0.155, 0.0))
        mesh.add(box(0.80, 0.03, 0.04, shade(stone, 1.10), z0=z + 0.19),
                 offset=(0.0, -0.30 + index * 0.155, 0.0))
    # Rim and two warning braziers make the hole readable from a distance.
    for sign in (-1, 1):
        mesh.add(box(0.05, 0.92, 0.24, shade(stone, 0.74), z0=0.0),
                 offset=(sign * 0.44, 0.0, 0.0))
        mesh.add(sphere(0.05, 0.05, 0.07, (196, 120, 64), segments=6, rings=3,
                        z0=0.26), offset=(sign * 0.44, 0.34, 0.0))
    return mesh


def _build_item_potion(color: Color, accent: Color | None = None) -> Mesh:
    """A classic round potion flask: liquid body, glass neck and cork.

    No crystal shards and no gold pedestal ring - the silhouette is the one
    every adventurer recognises: a bulging bottle, a narrow neck, a glass lip
    and a wooden stopper, tinted by the draught inside.
    """
    glass = (188, 220, 226)
    glass_rim = (146, 182, 190)
    cork = (150, 104, 56)
    mesh = Mesh()
    # Rounded liquid body and its shoulder.
    mesh.add(sphere(0.155, 0.155, 0.160, color, segments=10, rings=6, z0=0.035))
    mesh.add(sphere(0.112, 0.112, 0.105, shade(color, 1.12), segments=9, rings=4,
                    z0=0.145))
    # Glass neck, lip and the wooden stopper.
    mesh.add(cylinder(0.052, 0.170, glass, segments=8, z0=0.240))
    mesh.add(cylinder(0.064, 0.030, glass_rim, segments=8, z0=0.400))
    mesh.add(cylinder(0.050, 0.060, cork, segments=8, z0=0.425))
    # A single bright highlight makes the glass read as glass.
    mesh.add(sphere(0.040, 0.040, 0.070, (228, 242, 246), segments=6, rings=3,
                    z0=0.090), offset=(-0.075, 0.075, 0.0))
    return mesh


def _build_item_levitation(color: Color, accent: Color | None = None) -> Mesh:
    """The lavender draught in the same flask as every other potion.

    The lavender liquid fills a bulging glass bottle with a narrow neck and a
    wooden stopper.  A soft glow bead floats above the cork to hint at the
    magic, but the silhouette stays a potion bottle.
    """
    mesh = _build_item_potion((176, 146, 226))
    # A tiny lavender sparkle floats inside the liquid; the bottle outline is
    # exactly the flask every other potion uses.
    mesh.add(sphere(0.030, 0.030, 0.030, (228, 212, 254), segments=6, rings=3,
                    z0=0.075), offset=(0.015, 0.010, 0.0))
    return mesh


def _build_item_scroll(color: Color, accent: Color | None = None) -> Mesh:
    """A standing parchment sheet with a rolled cylinder at both ends.

    A scroll never borrows a creature or character model: the flat page and
    its two rollers are the whole item, both in the world and in the tooltip
    preview.
    """
    return _add_scroll_rolls(_scroll_page())


def _scroll_page(glyph: tuple[str, ...] | None = None,
                 ink: Color = (92, 54, 32)) -> Mesh:
    """The parchment sheet, its faces split into the rune's own cells.

    A scroll is a sheet only 0.020 thick, and the software renderer sorts
    whole faces by their average depth: one large paper face would let the
    rune on the far side show straight through the sheet.  Splitting the
    front and back into matching cells keeps the far rune exactly behind
    the near paper, so only the rune facing the camera is visible.  The
    rune is painted flush on both faces, the back one mirrored, so it also
    reads the right way round from behind.
    """
    paper = (228, 213, 173)
    edge = shade(paper, 0.84)
    wax = (150, 52, 44)
    front_y, back_y = -0.010, 0.010
    xs = (-0.15, -0.093, -0.031, 0.031, 0.093, 0.15)
    zs = (0.400, 0.348, 0.308, 0.268, 0.228, 0.188, 0.148, 0.080)
    mesh = Mesh()

    def sheet_quad(x0: float, z0: float, x1: float, z1: float, y: float,
                   color: Color, flip: bool = False) -> Mesh:
        """A flat piece of the sheet in the x/z plane at height ``y``."""
        verts = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        if flip:
            verts.reverse()
        return Mesh(verts, [Face((0, 1, 2, 3), color)])

    for row in range(len(zs) - 1):
        for col in range(len(xs) - 1):
            x0, x1 = xs[col], xs[col + 1]
            z1, z0 = zs[row], zs[row + 1]
            base = edge if col in (0, len(xs) - 2) else paper
            # The wax stamp sits in the sheet's lower corner on both sides.
            corner = col == len(xs) - 2 and row == len(zs) - 2
            tone = wax if corner else base
            front = back = tone
            if glyph is not None and 1 <= col <= 3 and 1 <= row <= 5:
                gcol, grow = col - 1, row - 1
                front = ink if glyph[grow][gcol] == "1" else base
                back = ink if glyph[grow][2 - gcol] == "1" else base
            mesh.add(sheet_quad(x0, z0, x1, z1, front_y, front))
            mesh.add(sheet_quad(x0, z0, x1, z1, back_y, back, flip=True))
    # Close the sheet's rim so it stays a solid slab from every angle.
    rim = shade(paper, 0.78)
    mesh.add(Mesh([(-0.15, front_y, 0.080), (-0.15, front_y, 0.400),
                    (-0.15, back_y, 0.400), (-0.15, back_y, 0.080)],
                   [Face((0, 1, 2, 3), rim)]))
    mesh.add(Mesh([(0.15, front_y, 0.400), (0.15, front_y, 0.080),
                    (0.15, back_y, 0.080), (0.15, back_y, 0.400)],
                   [Face((0, 1, 2, 3), rim)]))
    mesh.add(Mesh([(0.15, front_y, 0.080), (-0.15, front_y, 0.080),
                    (-0.15, back_y, 0.080), (0.15, back_y, 0.080)],
                   [Face((0, 1, 2, 3), rim)]))
    mesh.add(Mesh([(-0.15, front_y, 0.400), (0.15, front_y, 0.400),
                    (0.15, back_y, 0.400), (-0.15, back_y, 0.400)],
                   [Face((0, 1, 2, 3), rim)]))
    return mesh


def _add_scroll_rolls(mesh: Mesh) -> Mesh:
    """Clamp a rolled cylinder and brass caps on the sheet's top and bottom."""
    roller = (150, 112, 68)
    brass = (198, 168, 112)
    roll_radius = 0.038
    roll_length = 0.34
    # ``cylinder`` grows along +z, and ``rotated_y`` turns that +z into +x,
    # so the roll must start at -length/2 or it would hang off to one side
    # of the sheet instead of spanning its whole width.
    roll = cylinder(roll_radius, roll_length, roller, segments=9,
                    z0=-roll_length / 2.0).rotated_y(math.pi / 2)
    for z in (0.042, 0.400):
        mesh.add(roll, offset=(0.0, 0.0, z))
    # Brass end caps, aligned with the roll ends (one capped outward each way).
    for sign in (-1, 1):
        cap = cylinder(roll_radius + 0.003, 0.026, brass, segments=9,
                       z0=-0.013).rotated_y(sign * math.pi / 2)
        for z in (0.042, 0.400):
            mesh.add(cap, offset=(sign * 0.177, 0.0, z))
    return mesh


# A 3x5 bitmap for every scroll rune.  Each lit cell becomes a tiny raised
# inlay on the scroll's paper, so two scroll types never look alike on the
# floor even while their real effect is still unknown.
_RUNE_GLYPHS: dict[str, tuple[str, ...]] = {
    "YNGVI": ("101", "010", "101", "001", "001"),
    "RAIDO": ("110", "101", "110", "101", "001"),
    "LAGUZ": ("001", "010", "101", "101", "010"),
    "NAUDIZ": ("010", "101", "010", "101", "010"),
    "GYFU": ("101", "101", "010", "101", "101"),
    "SOWILO": ("010", "010", "010", "010", "010"),
    "MANNAZ": ("101", "111", "101", "101", "101"),
    "KAUNAN": ("110", "101", "110", "100", "100"),
    "ISAZ": ("010", "010", "010", "010", "010"),
    "BERKANAN": ("110", "101", "110", "101", "110"),
    "ODAL": ("101", "111", "101", "111", "101"),
    "TIWAZ": ("101", "101", "010", "010", "010"),
    "ALGIZ": ("010", "101", "111", "010", "010"),
    "SKULL": ("111", "101", "010", "101", "111"),
}


def _build_item_scroll_rune(rune: str):
    """Return a builder that paints one rune on both faces of the sheet."""
    glyph = _RUNE_GLYPHS.get(rune, _RUNE_GLYPHS["YNGVI"])
    ink = (172, 38, 36) if rune == "SKULL" else (92, 54, 32)

    def builder(color: Color, accent: Color | None = None) -> Mesh:
        return _add_scroll_rolls(_scroll_page(glyph, ink))

    return builder


def _build_item_weapon(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.055, 0.035, 0.62, shade(color, 1.1), z0=0.12))
    mesh.add(box(0.24, 0.055, 0.045, GOLD, z0=0.10))
    mesh.add(box(0.055, 0.05, 0.15, (74, 50, 30), z0=0.0))
    mesh.add(sphere(0.045, 0.045, 0.045, GOLD, segments=6, rings=3, z0=0.0))
    return mesh


def _build_item_armor(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.34, 0.16, 0.38, color, z0=0.08))
    mesh.add(box(0.42, 0.12, 0.08, shade(color, 1.15), z0=0.36))
    for sign in (-1, 1):
        mesh.add(sphere(0.11, 0.10, 0.10, shade(color, 1.1), segments=7, rings=4,
                        z0=0.28), offset=(sign * 0.22, 0.0, 0.0))
    mesh.add(box(0.05, 0.02, 0.30, GOLD, z0=0.12), offset=(0.0, -0.10, 0.0))
    return mesh


def _build_item_shield(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.34, 0.06, 0.40, color, z0=0.05))
    mesh.add(box(0.16, 0.03, 0.12, shade(color, 1.2), z0=0.24))
    mesh.add(sphere(0.06, 0.03, 0.06, GOLD, segments=6, rings=3, z0=0.24))
    for sign in (-1, 1):
        mesh.add(box(0.04, 0.03, 0.36, shade(color, 0.7), z0=0.06),
                 offset=(sign * 0.15, 0.0, 0.0))
    return mesh


def _build_item_wand(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.045, 0.045, 0.52, WOOD, z0=0.02))
    mesh.add(sphere(0.09, 0.09, 0.09, color, segments=7, rings=4, z0=0.52))
    mesh.add(sphere(0.04, 0.04, 0.04, (255, 245, 220), segments=5, rings=3,
                    z0=0.56))
    mesh.add(ring(0.06, 0.012, GOLD, segments=10, z0=0.48))
    return mesh


def _build_item_food(color: Color, accent: Color | None = None) -> Mesh:
    bread = (184, 132, 70)
    mesh = Mesh()
    mesh.add(sphere(0.19, 0.13, 0.11, bread, segments=9, rings=4, z0=0.06))
    for x in (-0.08, 0.0, 0.08):
        mesh.add(box(0.03, 0.16, 0.02, shade(bread, 0.7), z0=0.15),
                 offset=(x, 0.0, 0.0))
    mesh.add(box(0.20, 0.06, 0.04, (206, 190, 140), z0=0.06),
             offset=(0.12, 0.10, 0.0))
    return mesh


def _build_item_ring(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(ring(0.13, 0.035, GOLD, segments=16, z0=0.06))
    mesh.add(sphere(0.055, 0.055, 0.045, color, segments=7, rings=3, z0=0.10))
    return mesh


def _build_item(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(octahedron(0.15, color, z0=0.10))
    mesh.add(octahedron(0.07, (255, 250, 230), z0=0.16))
    return mesh


def _build_entity_lod(color: Color, accent: Color | None = None) -> Mesh:
    """Cheap 26-face silhouette used for distant creatures."""
    mesh = Mesh()
    mesh.add(box(0.42, 0.30, 0.80, color, z0=0.42))
    mesh.add(box(0.32, 0.26, 0.42, shade(color, 0.78), z0=0.0))
    mesh.add(box(0.10, 0.10, 0.34, shade(color, 0.90), z0=0.46),
             offset=(0.26, 0.0, 0.0))
    mesh.add(octahedron(0.19, shade(color, 1.12), z0=1.20))
    return mesh


def _build_corpse(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.55, 0.18, 0.06, BONE, z0=0.02))
    mesh.add(box(0.32, 0.10, 0.05, shade(BONE, 0.8), z0=0.06),
             offset=(0.10, 0.10, 0.0))
    mesh.add(sphere(0.13, 0.12, 0.10, BONE, segments=7, rings=4, z0=0.04),
             offset=(-0.36, 0.0, 0.0))
    return mesh


def _build_torch(color: Color, accent: Color | None = None) -> Mesh:
    # Cheap torch: the flame is carried by the additive glow halo, so the mesh
    # itself is a stick and a four-sided flame (10 faces).
    mesh = Mesh()
    mesh.add(box(0.08, 0.08, 0.58, WOOD, z0=0.0))
    mesh.add(cone(0.12, 0.22, (255, 168, 70), segments=4, z0=0.56))
    return mesh


def _build_item_lod(color: Color, accent: Color | None = None) -> Mesh:
    """Distant ground item: an upright ink-bottle silhouette (12 faces)."""
    mesh = Mesh()
    mesh.add(box(0.26, 0.26, 0.22, shade(color, 0.9), z0=0.02))
    mesh.add(box(0.12, 0.12, 0.10, shade(color, 1.2), z0=0.24))
    return mesh


def _build_stairs(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    for index in range(4):
        mesh.add(box(0.84 - index * 0.16, 0.84 - index * 0.16, 0.16,
                     shade(color, 1.0 - index * 0.07), z0=index * 0.14))
    return mesh


def _build_wall(color: Color, accent: Color | None = None) -> Mesh:
    """Stacked masonry courses with a plinth and a projecting cornice."""
    mesh = Mesh()
    z = 0.0
    for index, height in enumerate((0.46, 0.44, 0.45)):
        tint = shade(color, (0.88, 1.0, 0.93)[index])
        mesh.add(box(1.0, 1.0, height, tint, z0=z))
        z += height + 0.014
    mesh.add(box(1.04, 1.04, 0.10, shade(color, 0.76), z0=0.0))
    mesh.add(box(1.06, 1.06, 0.10, shade(color, 1.14), z0=z))
    return mesh


def _build_door(color: Color, accent: Color | None = None) -> Mesh:
    """A closed plank door sitting inside its own stone-framed doorway.

    The leaf is built around the doorway plane (thin in Y) and the frame is a
    separate two-post + lintel structure, so the closed and the opened mesh
    share exactly the same doorway and the swing reads as a real 90 degree
    rotation instead of a slab that changes place.
    """
    stone = (108, 96, 78)
    mesh = Mesh()
    # Doorway frame: two posts and a lintel around the opening.
    for sign in (-1, 1):
        mesh.add(box(0.14, 0.24, 1.42, stone, z0=0.0), offset=(sign * 0.46, 0.0, 0.0))
        mesh.add(box(0.18, 0.28, 0.10, shade(stone, 1.12), z0=0.0),
                 offset=(sign * 0.46, 0.0, 0.0))
    mesh.add(box(1.06, 0.26, 0.14, shade(stone, 1.05), z0=1.30))
    # Threshold slab.
    mesh.add(box(0.90, 0.26, 0.04, shade(stone, 0.82), z0=0.0))
    # Closed leaf: three planks with two iron bands and a ring handle.
    for index in range(3):
        mesh.add(box(0.26, 0.13, 1.20, shade(WOOD, 0.94 + index * 0.04), z0=0.04),
                 offset=(-0.27 + index * 0.27, 0.0, 0.0))
    for band_z in (0.28, 0.92):
        mesh.add(box(0.82, 0.15, 0.055, (92, 90, 96), z0=band_z))
    # Two iron studs per band and a riveted handle plate; the pair reads as a
    # studded door without eight tiny boxes per leaf.
    for band_z in (0.28, 0.92):
        for col in (-0.24, 0.24):
            mesh.add(box(0.035, 0.02, 0.035, (150, 148, 154), z0=band_z + 0.05),
                     offset=(col, -0.085, 0.0))
    mesh.add(box(0.16, 0.02, 0.20, (104, 102, 108), z0=0.56),
             offset=(0.22, -0.075, 0.0))
    mesh.add(box(0.05, 0.03, 0.10, (60, 50, 36), z0=0.60),
             offset=(0.26, -0.09, 0.0))
    # Worn threshold stones and a small latch bolt on the inside.
    mesh.add(box(0.34, 0.06, 0.05, shade(stone, 1.16), z0=1.28),
             offset=(0.0, -0.10, 0.0))
    mesh.add(box(0.10, 0.04, 0.03, (74, 70, 64), z0=0.66),
             offset=(-0.38, -0.085, 0.0))
    return mesh


def _build_door_double(hinge_sign: int, is_open: bool) -> Mesh:
    """One leaf of a two-tile gate, hinged on the outer jamb.

    Each tile carries only its *outer* post and a full-width lintel; the two
    leaves meet in the middle with no frame column between them, and the leaf
    itself spans the whole tile so the closed gate is a solid wooden wall.
    """
    stone = (108, 96, 78)
    mesh = Mesh()
    post_x = hinge_sign * 0.46
    mesh.add(box(0.14, 0.24, 1.42, stone, z0=0.0), offset=(post_x, 0.0, 0.0))
    mesh.add(box(0.18, 0.28, 0.10, shade(stone, 1.12), z0=0.0),
             offset=(post_x, 0.0, 0.0))
    mesh.add(box(1.06, 0.26, 0.14, shade(stone, 1.05), z0=1.30))
    mesh.add(box(0.90, 0.26, 0.04, shade(stone, 0.82), z0=0.0))
    if is_open:
        # Leaf swung 90 degrees, flat against the wall on the hinge side.
        mesh.add(box(0.13, 0.98, 1.20, WOOD, z0=0.04),
                 offset=(post_x - hinge_sign * 0.02, 0.49, 0.0))
        for band_y in (0.18, 0.84):
            mesh.add(box(0.15, 0.90, 0.055, (92, 90, 96), z0=0.30),
                     offset=(post_x - hinge_sign * 0.02, 0.49, 0.0))
        mesh.add(ring(0.055, 0.014, GOLD, segments=10, z0=0.62),
                 offset=(post_x - hinge_sign * 0.10, 0.88, 0.0))
        for hinge_z in (0.26, 0.96):
            mesh.add(box(0.10, 0.16, 0.07, (108, 106, 112), z0=hinge_z),
                     offset=(post_x, 0.0, 0.0))
        return mesh
    # Closed leaf: full tile width from the outer post to the middle seam.
    mesh.add(box(0.94, 0.13, 1.20, shade(WOOD, 0.96), z0=0.04),
             offset=(hinge_sign * 0.01, 0.0, 0.0))
    for index in range(3):
        mesh.add(box(0.30, 0.135, 1.20, shade(WOOD, 0.92 + index * 0.04),
                     z0=0.04), offset=(hinge_sign * (0.30 - index * 0.30), 0.0, 0.0))
    for band_z in (0.28, 0.92):
        mesh.add(box(0.96, 0.15, 0.055, (92, 90, 96), z0=band_z))
        for col in (-0.26, 0.26):
            mesh.add(box(0.035, 0.02, 0.035, (150, 148, 154),
                         z0=band_z + 0.05), offset=(col, -0.085, 0.0))
    mesh.add(box(0.16, 0.02, 0.20, (104, 102, 108), z0=0.56),
             offset=(hinge_sign * 0.24, -0.075, 0.0))
    # The meeting edge has a slim iron lip, but no post and no column.
    mesh.add(box(0.05, 0.10, 1.20, (96, 92, 88), z0=0.04),
             offset=(-hinge_sign * 0.47, 0.0, 0.0))
    return mesh


def _build_door_double_left(color: Color, accent: Color | None = None) -> Mesh:
    return _build_door_double(-1, False)


def _build_door_double_right(color: Color, accent: Color | None = None) -> Mesh:
    return _build_door_double(1, False)


def _build_door_open_double_left(color: Color, accent: Color | None = None) -> Mesh:
    return _build_door_double(-1, True)


def _build_door_open_double_right(color: Color, accent: Color | None = None) -> Mesh:
    return _build_door_double(1, True)


def _build_door_open(color: Color, accent: Color | None = None) -> Mesh:
    """The same doorway with its leaf swung exactly 90 degrees open.

    The hinge sits on the right jamb: the leaf's short edge touches the post and
    the plank body lies perpendicular to the doorway, flat against the wall, so
    the opening stays clear while the door remains on the map forever.
    """
    stone = (108, 96, 78)
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.14, 0.24, 1.42, stone, z0=0.0), offset=(sign * 0.46, 0.0, 0.0))
        mesh.add(box(0.18, 0.28, 0.10, shade(stone, 1.12), z0=0.0),
                 offset=(sign * 0.46, 0.0, 0.0))
    mesh.add(box(1.06, 0.26, 0.14, shade(stone, 1.05), z0=1.30))
    mesh.add(box(0.90, 0.26, 0.04, shade(stone, 1.02), z0=0.0))
    # Hinge post: two iron straps wrapping the jamb.
    for hinge_z in (0.26, 0.96):
        mesh.add(box(0.10, 0.16, 0.07, (108, 106, 112), z0=hinge_z),
                 offset=(0.42, 0.0, 0.0))
        mesh.add(box(0.12, 0.05, 0.05, (146, 144, 150), z0=hinge_z + 0.04),
                 offset=(0.42, 0.0, 0.0))
    # The leaf, rotated 90 degrees: 0.13 thick in X, 0.98 long in Y.
    for index in range(3):
        mesh.add(box(0.13, 0.30, 1.20, shade(WOOD, 0.92 + index * 0.05), z0=0.04),
                 offset=(0.44, 0.17 + index * 0.31, 0.0))
    for band_y in (0.18, 0.86):
        mesh.add(box(0.15, 0.92, 0.055, (92, 90, 96), z0=0.30),
                 offset=(0.44, 0.50, 0.0))
    for band_y in (0.18, 0.86):
        for row in (-0.32, 0.0, 0.32):
            mesh.add(box(0.02, 0.035, 0.035, (150, 148, 154), z0=0.35),
                     offset=(0.36, 0.50 + row, 0.0))
    mesh.add(ring(0.055, 0.014, GOLD, segments=10, z0=0.62),
             offset=(0.36, 0.90, 0.0))
    mesh.add(box(0.03, 0.05, 0.10, (60, 50, 36), z0=0.60),
             offset=(0.36, 0.90, 0.0))
    return mesh


def _build_pillar(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.66, 0.66, 0.16, shade(color, 0.8), z0=0.0))
    mesh.add(cylinder(0.28, 1.35, color, segments=10, z0=0.16))
    mesh.add(box(0.64, 0.64, 0.16, shade(color, 1.15), z0=1.48))
    return mesh


# ---------------------------------------------------------------------------
# Dedicated item meshes: one distinct low-poly model per item key
# ---------------------------------------------------------------------------







def _bar_between(p0, p1, width: float, depth: float, color: Color) -> Mesh:
    """A thin beam between two XZ points (used for the curved bow limbs)."""
    dx = p1[0] - p0[0]
    dz = p1[2] - p0[2]
    length = math.hypot(dx, dz) or 0.001
    angle = math.atan2(dx, dz)
    bar = box(width, depth, length, color, z0=-length / 2.0).rotated_y(angle)
    return bar.translated(((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0,
                           (p0[2] + p1[2]) / 2.0))


_BOW_SPECS: dict[str, dict] = {
    # span is the half length of the stave: the model stands 1.9 * span tall.
    "shortbow": dict(span=0.42, depth=0.145, thickness=0.92,
                     wood=(158, 120, 66), horn=(212, 192, 146), backed=False),
    "longbow": dict(span=0.58, depth=0.195, thickness=0.96,
                    wood=(136, 96, 54), horn=(216, 198, 152), backed=False),
    "composite_longbow": dict(span=0.62, depth=0.235, thickness=1.0,
                              wood=(120, 84, 46), horn=(226, 206, 150),
                              backed=True),
}


def _bow_mesh(span: float = 0.60, depth: float = 0.165, thickness: float = 1.0,
              wood: Color = (150, 108, 58), horn: Color = (206, 188, 140),
              backed: bool = False) -> Mesh:
    """A recurve bow: two curved limbs, a wrapped grip and a taut string.

    Built around the grip at the origin: the limbs arc away from the archer,
    end in recurved tips, and the string joins the two nocks.  The same mesh is
    used for the ground item and for the hand, so the bow never changes shape
    between loot and combat.  ``span`` sets the half length, ``depth`` how far
    the limbs bend away from the string, and ``backed`` adds horn laminations
    for the composite bow.
    """
    bark = shade(wood, 0.72)
    mesh = Mesh()
    grip_h = max(0.18, span * 0.40)
    grip_r = 0.045 * thickness
    # Grip: leather-wrapped handle with two gold bands.
    mesh.add(cylinder(grip_r, grip_h, (86, 58, 32), segments=8,
                      z0=-grip_h / 2.0))
    for z in (-grip_h * 0.42, grip_h * 0.36):
        mesh.add(ring(grip_r + 0.010, 0.016 * thickness, GOLD, segments=10,
                      z0=z))
    prof_x = (0.0, 0.212, 0.515, 0.818, 1.0, 0.818)
    prof_z = (0.20, 0.416, 0.616, 0.783, 0.900, 1.0)
    for sign in (1, -1):
        points = [(depth * fx, 0.0, sign * span * fz)
                  for fx, fz in zip(prof_x, prof_z)]
        for index in range(len(points) - 1):
            color = shade(wood, 1.0 - index * 0.05)
            mesh.add(_bar_between(points[index], points[index + 1],
                                  (0.042 - index * 0.005) * thickness,
                                  0.030 * thickness, color))
        # Recurved nock tip and a horn overlay on the belly.
        tip = points[-1]
        mesh.add(_bar_between(points[-2], tip, 0.030 * thickness,
                              0.026 * thickness, shade(bark, 1.10)))
        mesh.add(sphere(0.026 * thickness, 0.020 * thickness,
                        0.026 * thickness, horn, segments=5, rings=3, z0=0.0),
                 offset=(tip[0], tip[1], tip[2]))
        for fx, fz in ((0.23, 0.24), (0.50, 0.60), (0.73, 0.87)):
            mesh.add(_bar_between((depth * fx, 0.0, sign * span * (fz - 0.10)),
                                  (depth * (fx + 0.08), 0.0, sign * span * fz),
                                  0.014 * thickness, 0.040 * thickness,
                                  shade(wood, 0.78)))
        if backed:
            # Horn strips laminated to the limbs of a composite bow.
            for index in range(len(points) - 1):
                mesh.add(_bar_between(
                    (points[index][0] + 0.008, 0.016,
                     points[index][2]),
                    (points[index + 1][0] + 0.008, 0.016,
                     points[index + 1][2]),
                    0.012, 0.020, shade(horn, 0.94 + 0.04 * (index % 2))))
    # String: a taut line from nock to nock, with a served middle.
    nock_x = depth * 0.818
    mesh.add(_bar_between((nock_x, 0.0, -span), (nock_x, 0.0, span),
                          0.010, 0.010, (226, 218, 190)))
    mesh.add(box(0.018, 0.016, span * 0.10, (196, 184, 150), z0=-span * 0.05),
             offset=(nock_x, 0.0, 0.0))
    return mesh


def _bow_item(mesh: Mesh, span: float) -> Mesh:
    """Stand a grip-centred bow on the floor for the item and icon view."""
    return mesh.translated((0.0, 0.0, span + 0.01))


def _build_item_bow(color: Color, accent: Color | None = None) -> Mesh:
    # Ground loot stands on the floor; the hand version is grip-centred.
    return _bow_item(
        _bow_mesh(wood=(150, 108, 58), horn=(206, 188, 140)), 0.60)


def _build_item_shortbow(color: Color, accent: Color | None = None) -> Mesh:
    return _bow_item(_bow_mesh(**_BOW_SPECS["shortbow"]),
                     _BOW_SPECS["shortbow"]["span"])


def _build_item_longbow(color: Color, accent: Color | None = None) -> Mesh:
    return _bow_item(_bow_mesh(**_BOW_SPECS["longbow"]),
                     _BOW_SPECS["longbow"]["span"])


def _build_item_composite_longbow(color: Color, accent: Color | None = None) -> Mesh:
    return _bow_item(_bow_mesh(**_BOW_SPECS["composite_longbow"]),
                     _BOW_SPECS["composite_longbow"]["span"])










def _build_item_robes(color: Color, accent: Color | None = None) -> Mesh:
    cloth = (52, 46, 76) if color[2] > color[0] else color
    mesh = Mesh()
    mesh.add(cone(0.26, 0.46, cloth, segments=10, z0=0.0))
    mesh.add(box(0.26, 0.17, 0.28, shade(cloth, 1.15), z0=0.40))
    mesh.add(sphere(0.11, 0.10, 0.10, shade(cloth, 1.25), segments=7, rings=4,
                    z0=0.64))
    mesh.add(box(0.28, 0.06, 0.05, GOLD, z0=0.42))
    mesh.add(sphere(0.03, 0.03, 0.025, (228, 214, 150), segments=5, rings=3,
                    z0=0.52), offset=(0.0, -0.09, 0.0))
    return mesh


def _build_item_leather(color: Color, accent: Color | None = None) -> Mesh:
    hide = color if color != (180, 160, 130) else (122, 88, 52)
    mesh = Mesh()
    mesh.add(box(0.36, 0.18, 0.40, hide, z0=0.06))
    mesh.add(box(0.30, 0.14, 0.10, shade(hide, 1.2), z0=0.44))
    mesh.add(box(0.05, 0.04, 0.42, shade(hide, 0.7), z0=0.06),
             offset=(-0.10, -0.10, 0.0))
    mesh.add(box(0.05, 0.04, 0.42, shade(hide, 0.7), z0=0.06),
             offset=(0.10, -0.10, 0.0))
    mesh.add(box(0.10, 0.03, 0.08, GOLD, z0=0.26), offset=(0.0, -0.10, 0.0))
    return mesh


def _build_item_chain(color: Color, accent: Color | None = None) -> Mesh:
    steel = (160, 162, 172)
    mesh = Mesh()
    mesh.add(box(0.34, 0.16, 0.34, steel, z0=0.10))
    mesh.add(box(0.28, 0.12, 0.10, shade(steel, 1.15), z0=0.42))
    for row in range(3):
        for col in range(2):
            mesh.add(ring(0.045, 0.012, shade(steel, 0.82), segments=8,
                          z0=0.14 + row * 0.09),
                     offset=(-0.09 + col * 0.18, -0.09, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.10, 0.09, 0.09, shade(steel, 1.1), segments=7, rings=4,
                        z0=0.34), offset=(sign * 0.22, 0.0, 0.0))
    return mesh


def _build_item_plate(color: Color, accent: Color | None = None) -> Mesh:
    steel = (184, 180, 172)
    mesh = Mesh()
    mesh.add(box(0.34, 0.20, 0.36, steel, z0=0.10))
    mesh.add(box(0.26, 0.16, 0.10, shade(steel, 1.18), z0=0.44))
    mesh.add(box(0.10, 0.03, 0.26, GOLD, z0=0.14), offset=(0.0, -0.11, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.13, 0.11, 0.10, shade(steel, 1.08), segments=8, rings=4,
                        z0=0.36), offset=(sign * 0.22, 0.0, 0.0))
        mesh.add(box(0.03, 0.03, 0.03, GOLD, z0=0.30),
                 offset=(sign * 0.22, -0.10, 0.0))
    mesh.add(sphere(0.035, 0.02, 0.05, (150, 60, 56), segments=5, rings=3,
                    z0=0.30), offset=(0.0, -0.11, 0.0))
    return mesh


def _round_shield_mesh(radius: float = 0.30, face: Color = (130, 100, 60),
                       rim: Color = (162, 158, 150),
                       iron: Color = (146, 142, 136),
                       boss: Color = GOLD, studs: bool = True) -> Mesh:
    """A round shield standing upright, sized by its own radius.

    Every part is placed relative to ``radius``: the disc, its rim rings, the
    iron cross, the boss and the stud ring all grow with the shield, so a
    buckler, a round shield and the epic disc read as three clear sizes.
    """
    depth = 0.055 + radius * 0.06
    mesh = Mesh()
    mesh.add(cylinder(radius, depth, face, segments=16)
             .rotated_y(math.pi / 2))
    # Wooden planks across the front, spaced with the radius.
    for step in (-0.55, 0.0, 0.55):
        span = math.sqrt(max(0.04, 1.0 - step * step)) * radius * 1.7
        mesh.add(box(depth * 0.94, span, 0.012, shade(face, 0.86),
                     z0=step * radius * 0.72 - 0.006))
    for side in (-0.5, 0.5):
        mesh.add(ring(radius, depth * 0.55, rim if side > 0 else shade(rim, 0.82),
                      segments=16, z0=side * depth * 0.70)
                 .rotated_y(math.pi / 2))
    mesh.add(sphere(radius * 0.30, depth * 0.52, radius * 0.30, iron,
                    segments=9, rings=4, z0=-depth * 0.90))
    mesh.add(box(depth * 0.5, radius * 1.6, depth * 0.20, iron, z0=-depth * 0.75),
             offset=(-depth * 0.55, 0.0, 0.0))
    mesh.add(box(depth * 0.5, depth * 0.20, radius * 1.6, iron, z0=-radius * 0.80),
             offset=(-depth * 0.55, 0.0, 0.0))
    if studs:
        for index in range(8 if radius > 0.34 else 6):
            angle = math.tau * index / (8 if radius > 0.34 else 6)
            mesh.add(sphere(radius * 0.065, depth * 0.22, radius * 0.065, boss,
                            segments=5, rings=3, z0=-depth * 0.80),
                     offset=(-depth * 0.20,
                             math.cos(angle) * radius * 0.70,
                             math.sin(angle) * radius * 0.70))
    for oy in (-radius * 0.55, radius * 0.55):
        mesh.add(box(depth * 1.9, radius * 0.16, 0.10, shade(face, 0.70), z0=0.0),
                 offset=(0.06, oy, 0.0))
    # Centre height equals the radius, so the rim just touches the floor.
    return mesh.translated((0.0, 0.0, radius + 0.012))


def _build_item_buckler(color: Color, accent: Color | None = None) -> Mesh:
    """A small fist shield: the smallest round disc, one iron boss."""
    return _round_shield_mesh(0.20, (126, 94, 58), (156, 146, 118),
                              (150, 146, 140), studs=False)


def _build_item_kite(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.36, 0.06, 0.30, color, z0=0.18))
    mesh.add(wedge(0.36, 0.06, 0.22, shade(color, 1.1), z0=0.0).rotated_z(math.pi / 2),
             offset=(0.0, 0.0, 0.30))
    mesh.add(box(0.05, 0.02, 0.40, GOLD, z0=0.12), offset=(0.0, -0.04, 0.0))
    mesh.add(sphere(0.045, 0.03, 0.04, GOLD, segments=6, rings=3, z0=0.30))
    for sign in (-1, 1):
        mesh.add(box(0.04, 0.03, 0.44, shade(color, 0.7), z0=0.06),
                 offset=(sign * 0.17, 0.0, 0.0))
    return mesh


def _standing_shield(width: float, height: float, face: Color, trim: Color,
                     boss: Color = GOLD) -> Mesh:
    """A heater shield standing on the floor: stacked bands, rim, spine, boss.

    The body is four horizontal bands that narrow towards the bottom, so the
    silhouette is a heater shield rather than a flat door.  The bands share one
    centre line, every rim strip follows the band it caps, and the finished
    shield is set on z = 0 with its two leather straps on the back.
    """
    mesh = Mesh()
    bands = ((0.30, 1.00), (0.22, 0.98), (0.18, 0.90),
             (0.14, 0.76), (0.10, 0.56), (0.06, 0.32))
    z = 0.0
    for index, (fraction, width_factor) in enumerate(reversed(bands)):
        band_h = height * fraction
        color = shade(face, 0.92) if index == 0 else face
        band_w = width * width_factor
        mesh.add(box(band_w, 0.060, band_h, color, z0=z))
        # A rim strip caps every band, following its own width.
        mesh.add(box(band_w + 0.022, 0.066, 0.024, trim, z0=z + band_h - 0.024))
        z += band_h
    # Side rims on the tall upper half, central spine and boss.
    upper_h = height * (bands[0][0] + bands[1][0] + bands[2][0])
    lower_h = height * (bands[3][0] + bands[4][0] + bands[5][0])
    for sign in (-1, 1):
        mesh.add(box(0.028, 0.066, upper_h, trim, z0=lower_h),
                 offset=(sign * width / 2.0, 0.0, 0.0))
    mesh.add(box(width * 0.10, 0.075, height * 0.78, trim,
                 z0=height * 0.10))
    mesh.add(sphere(width * 0.15, 0.040, width * 0.15, boss, segments=8,
                    rings=4, z0=height * 0.55))
    for z in (height * 0.30, height * 0.66):
        mesh.add(box(width * 0.60, 0.030, 0.040, (92, 66, 40), z0=z),
                 offset=(0.0, 0.050, 0.0))
    return mesh


def _build_item_sling_stone(color: Color, accent: Color | None = None) -> Mesh:
    """The sling's ammunition: a small, bright white-grey stone."""
    stone = (238, 236, 228)
    mesh = Mesh()
    mesh.add(sphere(0.075, 0.070, 0.068, stone, segments=7, rings=4, z0=0.02))
    mesh.add(sphere(0.045, 0.040, 0.038, shade(stone, 0.86), segments=6,
                    rings=3, z0=0.03), offset=(0.030, 0.020, 0.0))
    return mesh


def _build_item_small_shield(color: Color, accent: Color | None = None) -> Mesh:
    wood = (130, 98, 60)
    return _standing_shield(0.30, 0.40, wood, (168, 156, 120),
                            (150, 146, 140))


def _build_item_medium_shield(color: Color, accent: Color | None = None) -> Mesh:
    wood = (122, 98, 70)
    return _standing_shield(0.36, 0.52, wood, (158, 148, 122),
                            (150, 146, 140))


def _build_item_large_shield(color: Color, accent: Color | None = None) -> Mesh:
    return _standing_shield(0.42, 0.64, (148, 144, 150), (188, 186, 178),
                            (188, 158, 84))


def _build_item_hide(color: Color, accent: Color | None = None) -> Mesh:
    """Layered animal hide: thick body, fur collar, laced seams."""
    hide = (118, 86, 52)
    fur = (152, 116, 74)
    mesh = _build_item_leather((118, 86, 52))
    for row in range(3):
        mesh.add(box(0.40, 0.18, 0.055, shade(hide, 0.86 + row * 0.05),
                     z0=0.10 + row * 0.11))
    mesh.add(sphere(0.20, 0.15, 0.060, fur, segments=9, rings=4, z0=0.45))
    for index in range(6):
        angle = math.tau * index / 6.0
        mesh.add(box(0.055, 0.035, 0.060, shade(fur, 0.9 + 0.04 * (index % 2)),
                     z0=0.44),
                 offset=(math.cos(angle) * 0.17, math.sin(angle) * 0.11, 0.0))
    mesh.add(box(0.06, 0.03, 0.34, (82, 56, 34), z0=0.08),
             offset=(-0.12, -0.10, 0.0))
    return mesh


def _build_item_splint(color: Color, accent: Color | None = None) -> Mesh:
    """Leather body with five riveted vertical steel splints."""
    hide = (98, 72, 46)
    steel = (172, 174, 182)
    light = (214, 216, 222)
    gold = (188, 158, 84)
    mesh = Mesh()
    mesh.add(box(0.36, 0.18, 0.42, hide, z0=0.06))
    for col in range(5):
        x = -0.14 + col * 0.07
        mesh.add(box(0.050, 0.035, 0.38, steel if col % 2 == 0 else shade(steel, 0.9),
                     z0=0.08), offset=(x, -0.10, 0.0))
        mesh.add(box(0.012, 0.040, 0.36, light, z0=0.09),
                 offset=(x, -0.110, 0.0))
        for z in (0.14, 0.40):
            mesh.add(sphere(0.012, 0.008, 0.012, gold, segments=5, rings=3,
                            z0=z), offset=(x, -0.118, 0.0))
    mesh.add(box(0.38, 0.19, 0.07, shade(hide, 0.76), z0=0.30))
    mesh.add(box(0.28, 0.14, 0.10, shade(steel, 1.04), z0=0.44))
    for sign in (-1, 1):
        mesh.add(sphere(0.10, 0.09, 0.09, shade(steel, 1.10), segments=7, rings=4,
                        z0=0.34), offset=(sign * 0.22, 0.0, 0.0))
    return mesh


def _build_item_full_plate(color: Color, accent: Color | None = None) -> Mesh:
    """Domed breastplate, layered faulds and a gold belt: the full harness."""
    steel = (198, 194, 184)
    light = (228, 226, 218)
    gold = (196, 162, 84)
    mesh = Mesh()
    mesh.add(box(0.36, 0.20, 0.36, shade(steel, 0.94), z0=0.10))
    mesh.add(sphere(0.19, 0.12, 0.14, steel, segments=9, rings=4, z0=0.16))
    mesh.add(box(0.030, 0.22, 0.18, light, z0=0.18), offset=(0.0, -0.115, 0.0))
    for row in range(3):
        mesh.add(box(0.36 - row * 0.02, 0.19, 0.060,
                     shade(steel, 0.92 + row * 0.04), z0=0.06 + row * 0.035))
        mesh.add(box(0.37 - row * 0.02, 0.20, 0.010, gold, z0=0.06 + row * 0.035))
    mesh.add(box(0.38, 0.22, 0.05, gold, z0=0.09))
    mesh.add(box(0.24, 0.15, 0.09, shade(steel, 1.12), z0=0.46))
    for sign in (-1, 1):
        mesh.add(sphere(0.11, 0.10, 0.10, shade(steel, 1.08), segments=8, rings=4,
                        z0=0.36), offset=(sign * 0.21, 0.0, 0.0))
        mesh.add(box(0.07, 0.16, 0.10, light, z0=0.24),
                 offset=(sign * 0.20, 0.0, 0.0))
    return mesh


def _build_item_strength_potion(color: Color, accent: Color | None = None) -> Mesh:
    liquid = (226, 148, 62)
    glass = (212, 232, 236)
    mesh = Mesh()
    mesh.add(sphere(0.16, 0.16, 0.16, liquid, segments=9, rings=5, z0=0.05))
    mesh.add(sphere(0.09, 0.09, 0.09, (246, 196, 118), segments=7, rings=4,
                    z0=0.10), offset=(-0.04, 0.07, 0.0))
    mesh.add(cylinder(0.05, 0.13, glass, segments=7, z0=0.27))
    mesh.add(cylinder(0.07, 0.05, (120, 82, 44), segments=7, z0=0.40))
    mesh.add(box(0.13, 0.045, 0.045, (170, 126, 70), z0=0.30))
    mesh.add(box(0.045, 0.045, 0.11, (170, 126, 70), z0=0.27))
    return mesh


def _build_item_heal_potion(color: Color, accent: Color | None = None) -> Mesh:
    liquid = (188, 40, 44)
    glass = (210, 232, 236)
    mesh = Mesh()
    mesh.add(sphere(0.15, 0.15, 0.15, liquid, segments=9, rings=5, z0=0.05))
    mesh.add(sphere(0.09, 0.09, 0.09, (240, 150, 140), segments=7, rings=4,
                    z0=0.10), offset=(-0.04, 0.07, 0.0))
    mesh.add(cylinder(0.05, 0.14, glass, segments=7, z0=0.26))
    mesh.add(cylinder(0.068, 0.05, (146, 100, 54), segments=7, z0=0.40))
    mesh.add(ring(0.16, 0.016, GOLD, segments=12, z0=0.20))
    return mesh


def _build_item_greater_heal(color: Color, accent: Color | None = None) -> Mesh:
    liquid = (228, 84, 120)
    mesh = Mesh()
    mesh.add(cylinder(0.11, 0.30, (206, 226, 232), segments=9, z0=0.08))
    mesh.add(sphere(0.105, 0.105, 0.09, liquid, segments=9, rings=4, z0=0.10))
    mesh.add(cylinder(0.055, 0.12, (208, 228, 234), segments=7, z0=0.38))
    mesh.add(cylinder(0.075, 0.05, GOLD, segments=7, z0=0.50))
    mesh.add(ring(0.10, 0.014, (240, 210, 140), segments=10, z0=0.34))
    mesh.add(sphere(0.02, 0.02, 0.02, (255, 240, 230), segments=5, rings=3,
                    z0=0.20), offset=(0.05, 0.05, 0.0))
    return mesh


def _build_item_antidote(color: Color, accent: Color | None = None) -> Mesh:
    liquid = (86, 176, 78)
    mesh = Mesh()
    mesh.add(cylinder(0.06, 0.36, liquid, segments=8, z0=0.04))
    mesh.add(cone(0.09, 0.10, shade(liquid, 0.8), segments=8, z0=0.40))
    mesh.add(cylinder(0.035, 0.08, (166, 140, 96), segments=6, z0=0.48))
    mesh.add(ring(0.072, 0.012, (208, 196, 140), segments=10, z0=0.24))
    mesh.add(sphere(0.018, 0.018, 0.018, (220, 255, 200), segments=5, rings=3,
                    z0=0.14), offset=(0.02, 0.045, 0.0))
    return mesh


def _build_item_holy_water(color: Color, accent: Color | None = None) -> Mesh:
    liquid = (196, 220, 252)
    mesh = Mesh()
    mesh.add(box(0.20, 0.20, 0.06, (150, 140, 112), z0=0.03))
    mesh.add(box(0.15, 0.15, 0.26, liquid, z0=0.09))
    mesh.add(box(0.17, 0.17, 0.04, (176, 166, 132), z0=0.35))
    mesh.add(cylinder(0.04, 0.08, (214, 200, 150), segments=6, z0=0.39))
    mesh.add(ring(0.12, 0.014, (240, 226, 170), segments=12, z0=0.10))
    mesh.add(sphere(0.028, 0.02, 0.04, (255, 250, 224), segments=5, rings=3,
                    z0=0.18))
    return mesh


def _build_item_ward_draught(color: Color, accent: Color | None = None) -> Mesh:
    crystal = (104, 168, 214)
    mesh = Mesh()
    mesh.add(octahedron(0.13, crystal, z0=0.04))
    mesh.add(octahedron(0.07, (188, 224, 244), z0=0.16))
    mesh.add(cylinder(0.04, 0.10, (170, 190, 200), segments=6, z0=0.30))
    mesh.add(cylinder(0.055, 0.04, GOLD, segments=6, z0=0.40))
    mesh.add(ring(0.10, 0.012, (150, 210, 240), segments=10, z0=0.08))
    return mesh


def _build_item_healing_scroll(color: Color, accent: Color | None = None) -> Mesh:
    """Healing scroll: the shared parchment with its ALGIZ rune."""
    return _build_item_scroll_rune("ALGIZ")(color, accent)


def _build_item_upgrade_scroll(color: Color, accent: Color | None = None) -> Mesh:
    """Upgrade scroll: the shared parchment with its RAIDO rune."""
    return _build_item_scroll_rune("RAIDO")(color, accent)


def _build_item_ration(color: Color, accent: Color | None = None) -> Mesh:
    bread = (186, 134, 72)
    mesh = Mesh()
    mesh.add(sphere(0.20, 0.14, 0.11, bread, segments=9, rings=4, z0=0.05))
    for x in (-0.08, 0.0, 0.08):
        mesh.add(box(0.03, 0.17, 0.02, shade(bread, 0.7), z0=0.15),
                 offset=(x, 0.0, 0.0))
    mesh.add(box(0.14, 0.10, 0.05, (208, 190, 138), z0=0.05),
             offset=(0.14, 0.08, 0.0))
    mesh.add(box(0.12, 0.06, 0.02, (200, 170, 110), z0=0.10),
             offset=(0.14, 0.08, 0.0))
    return mesh


def _build_item_bread(color: Color, accent: Color | None = None) -> Mesh:
    """A plain loaf: bread only, with no cheese wedge beside it."""
    bread = (198, 158, 92)
    crust = (168, 124, 66)
    mesh = Mesh()
    mesh.add(sphere(0.21, 0.15, 0.12, bread, segments=9, rings=4, z0=0.05))
    mesh.add(sphere(0.16, 0.12, 0.09, crust, segments=8, rings=3, z0=0.09),
             offset=(-0.03, 0.03, 0.0))
    for x in (-0.09, 0.0, 0.09):
        mesh.add(box(0.030, 0.180, 0.022, shade(crust, 0.82), z0=0.155),
                 offset=(x, 0.0, 0.0))
    return mesh


def _build_item_meat(color: Color, accent: Color | None = None) -> Mesh:
    """Roast with the bone lying beside the meat, not stuck through it."""
    meat = (156, 78, 62)
    bone = (222, 210, 184)
    mesh = Mesh()
    mesh.add(sphere(0.22, 0.16, 0.13, meat, segments=9, rings=4, z0=0.06))
    mesh.add(sphere(0.17, 0.12, 0.10, shade(meat, 1.16), segments=8, rings=3,
                    z0=0.10), offset=(-0.04, 0.02, 0.0))
    # The bone stands on the floor next to the roast, clear of the meat sphere.
    mesh.add(cylinder(0.032, 0.30, bone, segments=6, z0=0.0),
             offset=(0.40, -0.06, 0.0))
    mesh.add(sphere(0.044, 0.044, 0.044, bone, segments=6, rings=3, z0=0.0),
             offset=(0.40, -0.06, 0.30))
    mesh.add(sphere(0.040, 0.040, 0.040, bone, segments=6, rings=3, z0=0.0),
             offset=(0.40, -0.06, -0.01))
    return mesh


def _build_item_fruit(color: Color, accent: Color | None = None) -> Mesh:
    red = (186, 62, 78)
    mesh = Mesh()
    mesh.add(sphere(0.17, 0.17, 0.16, red, segments=9, rings=5, z0=0.06))
    mesh.add(sphere(0.10, 0.10, 0.09, shade(red, 1.22), segments=7, rings=4,
                    z0=0.13), offset=(-0.05, 0.04, 0.0))
    mesh.add(cylinder(0.018, 0.09, (96, 72, 40), segments=5, z0=0.20))
    mesh.add(box(0.10, 0.05, 0.012, (88, 146, 74), z0=0.24),
             offset=(0.05, 0.0, 0.0))
    return mesh


def _build_item_ring_ward(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    mesh.add(ring(0.14, 0.032, GOLD, segments=18, z0=0.06))
    mesh.add(sphere(0.06, 0.06, 0.05, (206, 186, 126), segments=8, rings=4,
                    z0=0.10))
    mesh.add(sphere(0.025, 0.025, 0.025, (250, 244, 214), segments=6, rings=3,
                    z0=0.13))
    mesh.add(box(0.06, 0.02, 0.02, (120, 100, 60), z0=0.03), offset=(0.13, 0.0, 0.0))
    return mesh


# ---------------------------------------------------------------------------
# Weapon arsenal: one parametric builder per weapon family
# ---------------------------------------------------------------------------















def _build_item_cudgel(color: Color, accent: Color | None = None) -> Mesh:
    wood = (136, 100, 60)
    mesh = Mesh()
    mesh.add(cylinder(0.038, 0.44, shade(wood, 0.86), segments=7, z0=0.0))
    mesh.add(cylinder(0.085, 0.34, wood, segments=8, z0=0.40))
    mesh.add(sphere(0.086, 0.086, 0.070, shade(wood, 1.12), segments=8, rings=4,
                    z0=0.70))
    for index in range(5):
        angle = math.tau * index / 5
        mesh.add(box(0.022, 0.022, 0.030, (150, 148, 152), z0=0.0),
                 offset=(math.cos(angle) * 0.082, math.sin(angle) * 0.082, 0.52))
    mesh.add(ring(0.045, 0.012, (96, 78, 52), segments=9, z0=0.30))
    return mesh




















def _fit_height(mesh: Mesh, target: float) -> Mesh:
    """Scale a hand-built model to the length its sprite is allotted."""
    zs = [v[2] for v in mesh.vertices]
    low, high = min(zs), max(zs)
    if high - low <= 0.0:
        return mesh
    mesh = mesh.scaled(target / (high - low))
    return mesh.translated((0.0, 0.0, -low * target / (high - low)))


# Thrown weapons are hand-built too: every shape lives in the section below
# (ring-pommelled blades, darts, spears, clubs, hammers and the haftless
# objects that lie flat).  Their sprites still ship in assets/weapons/thrown
# for the wiki parity checks, but no model is traced from a picture any more.


def _build_item_crossbow(color: Color, accent: Color | None = None) -> Mesh:
    """Crossbow as the sprite draws it, stood up: gold stock, steel prod.

    The enriched silhouette leaves no doubt about the weapon: butt, rail,
    two swept limbs, a taut string, a nocked bolt, trigger and stirrup.
    """
    gold = (183, 156, 20)
    bright = (208, 180, 43)
    dark_gold = (139, 130, 28)
    steel = (158, 158, 166)
    dark = (83, 83, 83)
    string = (232, 224, 198)
    mesh = Mesh()
    # Butt and the straight stock that carries the rail.
    mesh.add(box(0.120, 0.120, 0.090, dark_gold, z0=0.0))
    mesh.add(box(0.090, 0.090, 0.560, gold, z0=0.030))
    # Curved steel prod: five segments sweep up from the tips to the centre,
    # so the bow reads as a bent spring, not as a straight iron bar.
    prod = [(-0.260, 0.0, 0.555), (-0.140, 0.0, 0.598),
            (0.0, 0.0, 0.616), (0.140, 0.0, 0.598),
            (0.260, 0.0, 0.555)]
    for index in range(len(prod) - 1):
        mesh.add(_bar_between(prod[index], prod[index + 1], 0.046, 0.050,
                              steel if index % 2 == 0 else shade(steel, 1.12)))
    for tip in (prod[0], prod[-1]):
        mesh.add(sphere(0.026, 0.024, 0.026, shade(steel, 1.20),
                        segments=5, rings=3, z0=0.0), offset=tip)
    # Cocked string: drawn back from both nocks to the nut, so it forms the
    # bent V of a loaded crossbow instead of one straight line.
    nut = (0.0, -0.078, 0.470)
    for nock in (prod[0], prod[-1]):
        mesh.add(_bar_between((nock[0], 0.0, nock[2]), nut,
                              0.011, 0.011, string))
    # The loaded bolt lies on the rail, its head over the prod.
    mesh.add(box(0.022, 0.022, 0.300, bright, z0=0.440),
             offset=(0.0, -0.060, 0.0))
    mesh.add(octahedron(0.032, steel, z0=0.0), offset=(0.0, -0.060, 0.700))
    for sign in (-1, 1):
        mesh.add(box(0.050, 0.008, 0.070, (206, 198, 176), z0=0.450),
                 offset=(sign * 0.026, -0.060, 0.0))
    # Trigger under the stock, stirrup at the butt.
    mesh.add(box(0.045, 0.060, 0.060, dark, z0=0.0), offset=(0.0, -0.080, 0.110))
    mesh.add(box(0.170, 0.030, 0.030, steel, z0=0.0), offset=(0.0, -0.020, 0.012))
    return _fit_height(mesh, 0.72)












def _build_item_light_crossbow(color: Color, accent: Color | None = None) -> Mesh:
    """The light crossbow: the same stock and prod, made visibly smaller."""
    return _fit_height(_build_item_crossbow((198, 170, 88)), 0.56)


def _build_item_heavy_crossbow(color: Color, accent: Color | None = None) -> Mesh:
    """The heavy crossbow: long stock, thick steel prod and a windlass block."""
    mesh = _build_item_crossbow((150, 122, 70))
    # Heavier steel: two side plates and a crank block behind the stock.
    for sign in (-1, 1):
        mesh.add(box(0.030, 0.070, 0.300, (126, 126, 134), z0=0.120),
                 offset=(sign * 0.070, 0.0, 0.0))
    mesh.add(box(0.190, 0.110, 0.110, (104, 104, 112), z0=0.030),
             offset=(0.0, 0.060, 0.0))
    mesh.add(cylinder(0.026, 0.150, (86, 86, 94), segments=6, z0=0.060)
             .rotated_y(math.pi / 2), offset=(0.0, 0.060, 0.030))
    return _fit_height(mesh, 0.84)


def _build_item_mace(color: Color, accent: Color | None = None) -> Mesh:
    """Mace: brown-gold haft and a flanged steel head with a crown spike."""
    steel = (153, 153, 153)
    light = (204, 204, 204)
    dark = (102, 102, 102)
    gold = (192, 143, 67)
    bright = (216, 163, 81)
    mesh = Mesh()
    mesh.add(cylinder(0.024, 0.320, gold, segments=7, z0=0.0))
    mesh.add(cylinder(0.027, 0.140, (84, 60, 40), segments=7, z0=0.0))
    for z in (0.060, 0.130):
        mesh.add(ring(0.029, 0.006, bright, segments=8, z0=z))
    mesh.add(ring(0.030, 0.007, dark, segments=8, z0=0.300))
    mesh.add(sphere(0.088, 0.088, 0.090, steel, segments=8, rings=4, z0=0.300))
    # Six flanges around the head, so the silhouette is a star, not a ball.
    for index in range(6):
        angle = math.tau * index / 6
        mesh.add(box(0.030, 0.030, 0.175, light, z0=0.296),
                 offset=(math.cos(angle) * 0.082, math.sin(angle) * 0.082, 0.0))
    mesh.add(cone(0.034, 0.085, light, segments=5, z0=0.475))
    return _fit_height(mesh, 0.60)


def _build_item_flail(color: Color, accent: Color | None = None) -> Mesh:
    """Flail: gold haft, a short chain and the spiked head hanging beside it."""
    steel = (201, 201, 201)
    light = (224, 224, 228)
    gold = (183, 156, 20)
    bright = (208, 180, 43)
    dark_gold = (139, 130, 28)
    mesh = Mesh()
    mesh.add(cylinder(0.021, 0.580, gold, segments=7, z0=0.0))
    mesh.add(cylinder(0.026, 0.160, (84, 60, 40), segments=7, z0=0.0))
    for z in (0.055, 0.150):
        mesh.add(ring(0.028, 0.006, bright, segments=8, z0=z))
    mesh.add(box(0.050, 0.050, 0.045, dark_gold, z0=0.575))
    mesh.add(ring(0.032, 0.008, dark_gold, segments=8, z0=0.618))
    # Six overlapping links stepping from the eyelet down to the head.
    for index in range(6):
        mesh.add(box(0.046, 0.028, 0.015, steel, z0=0.0)
                 .rotated_y(0.55 * (-1) ** index),
                 offset=(0.022 + index * 0.024, 0.0, 0.596 - index * 0.028))
    # Spiked head, hanging clear of the haft so the chain reads.
    mesh.add(sphere(0.078, 0.078, 0.074, steel, segments=7, rings=4, z0=0.318),
             offset=(0.166, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.020, 0.052, light, segments=4, z0=0.462),
                 offset=(0.166, 0.0, 0.0))
        mesh.add(cone(0.020, 0.048, light, segments=4, z0=0.0)
                 .rotated_y(math.pi),
                 offset=(0.166, 0.0, 0.318))
        mesh.add(cone(0.020, 0.048, light, segments=4, z0=0.0)
                 .rotated_y(sign * math.pi / 2),
                 offset=(0.166 + sign * 0.076, 0.0, 0.392))
    return _fit_height(mesh, 0.72)


# --- hand-built blade family ------------------------------------------------
# A 24-cell relief reduces every dagger, sword and axe to the same staircase
# blade, so these are laid out from one parameterised weapon instead: pommel,
# wrapped grip, guard and a blade whose width, curve, guard span and point come
# from the weapon's own sprite.  Lengths stay the ones in ``SPRITE_LENGTHS``.


def _blade_grip(spec: dict) -> float:
    """Where the palm closes on a hand-built blade, in model units."""
    return spec["pommel"] * 1.196 + spec["grip_length"] * 0.55


def _hand_blade(spec: dict) -> Mesh:
    """Build one dagger, sword or bladed haft from its spec."""
    mesh = Mesh()
    pommel = spec["pommel"]
    pommel_h = pommel * 1.30
    mesh.add(sphere(pommel, pommel, pommel * 0.62, spec["guard_dark"],
                    segments=6, rings=3, z0=0.0))
    grip_z = pommel_h * 0.92
    mesh.add(cylinder(0.019, spec["grip_length"], spec["grip"],
                      segments=7, z0=grip_z))
    for index in range(3):
        mesh.add(ring(0.022, 0.004, spec["guard_dark"], segments=8,
                      z0=grip_z + spec["grip_length"] * (0.18 + 0.32 * index)))
    guard_z = grip_z + spec["grip_length"]
    if spec.get("disc_guard"):
        # Katana and rapier: a round disc instead of a crossbar.
        mesh.add(cylinder(spec["guard_span"] * 0.5, 0.016, spec["guard"],
                          segments=10, z0=guard_z))
        mesh.add(box(0.040, 0.040, 0.034, spec["guard_dark"], z0=guard_z))
    else:
        mesh.add(box(spec["guard_span"], 0.048, 0.030, spec["guard"],
                     z0=guard_z))
        for sign in (-1, 1):
            mesh.add(box(0.034, 0.052, 0.042, spec["guard_dark"],
                         z0=guard_z - 0.006),
                     offset=(sign * spec["guard_span"] * 0.5, 0.0, 0.0))
        mesh.add(box(0.046, 0.046, 0.026, spec["guard_dark"],
                     z0=guard_z + 0.020))
    blade_z = guard_z + (0.026 if spec.get("disc_guard") else 0.028)
    blade_len = spec["height"] - blade_z - spec["tip"]
    width, depth = spec["blade_width"], 0.028
    curve = spec.get("curve", 0.0)
    segments = spec.get("segments", 1) if curve else 1
    slope = -2.0 * curve / blade_len
    for index in range(segments):
        t = (index + 0.5) / segments
        segment_len = blade_len / segments
        x = -curve * t * t
        tilt = math.atan(slope * t)
        mesh.add(box(width, depth, segment_len * 1.05, spec["blade"],
                     z0=-segment_len / 2.0, top=spec["blade"])
                 .rotated_y(tilt),
                 offset=(x, 0.0, blade_z + t * blade_len))
        # A central fuller on straight blades, a sharpened edge on curved ones.
        mesh.add(box(max(0.010, width * 0.16), depth * 1.20,
                     segment_len * 0.96, spec["edge"],
                     z0=-segment_len * 0.48)
                 .rotated_y(tilt),
                 offset=(x - width * (0.30 if curve else 0.0), 0.0,
                         blade_z + t * blade_len))
    poison = spec.get("poison_tip")
    # The point: rotated at its own centre so it follows the curve without
    # swinging away from the blade.  A poisoned blade keeps its steel body and
    # only the point is venom-green.
    mesh.add(wedge(width, depth, spec["tip"], poison[1] if poison else spec["edge"])
             .rotated_y(math.atan(slope)),
             offset=(-curve * 0.96, 0.0, spec["height"] - spec["tip"]))
    if poison:
        # A coating over the last quarter of the edge, plus one bead that is
        # about to drip, so the venom reads as something applied to the blade.
        coat_len = blade_len * 0.26
        coat_z = spec["height"] - spec["tip"] - coat_len
        mesh.add(box(width * 1.18, depth * 1.22, coat_len, poison[0], z0=0.0),
                 offset=(-curve * 0.95, 0.0, coat_z))
        mesh.add(box(max(0.008, width * 0.22), depth * 1.34, coat_len * 0.92,
                     poison[1], z0=0.0),
                 offset=(-curve * 0.95 - width * 0.26, 0.0, coat_z))
        mesh.add(sphere(0.010, 0.010, 0.015, poison[1], segments=6, rings=2,
                        z0=coat_z - 0.006),
                 offset=(-curve * 0.95 + width * 0.34, 0.0, 0.0))
    prong = spec.get("prong", 0.0)
    if prong:
        # The sai's two side prongs, springing clear of the blade.
        for sign in (-1, 1):
            mesh.add(box(0.016, 0.020, prong, spec["blade"])
                     .rotated_y(sign * 0.35),
                     offset=(sign * 0.105, 0.0, guard_z + 0.020))
    return _fit_height(mesh, spec["height"])


def _hand_axe(spec: dict) -> Mesh:
    """Single- or double-bit axe: haft, socket and crescent head."""
    mesh = Mesh()
    haft_top = spec["height"] * 0.88
    mesh.add(cylinder(0.024, haft_top, spec["haft"], segments=7, z0=0.0))
    for z in (0.080, 0.180):
        mesh.add(ring(0.028, 0.006, spec["band"], segments=8, z0=z))
    socket_z = spec["height"] * spec.get("socket", 0.70)
    mesh.add(box(0.076, 0.076, 0.090, spec["band"], z0=socket_z))
    head_z = socket_z + 0.020
    head_h = spec["head_height"]
    span = spec["head_span"]
    for sign in ((-1, 1) if spec.get("double") else (-1,)):
        plate_x = sign * span * 0.5
        mesh.add(box(0.050, 0.050, head_h, spec["steel"]),
                 offset=(plate_x, 0.0, head_z))
        mesh.add(box(0.012, 0.052, head_h * 0.94, spec["edge"]),
                 offset=(plate_x + sign * span * 0.18, 0.0,
                         head_z + head_h * 0.03))
        # Horns running back toward the haft close the crescent.
        mesh.add(box(span * 0.42, 0.045, 0.045, spec["steel"]),
                 offset=(sign * span * 0.32, 0.0, head_z + head_h - 0.045))
        mesh.add(box(span * 0.36, 0.045, 0.042, spec["steel"]),
                 offset=(sign * span * 0.30, 0.0, head_z))
    if spec.get("spike"):
        # Battle axe: a back spike opposite the bit.
        mesh.add(cone(0.030, 0.085, spec["steel"], segments=4)
                 .rotated_y(math.pi / 2),
                 offset=(span * 0.12, 0.0, head_z + head_h * 0.55))
    elif not spec.get("double"):
        mesh.add(box(0.060, 0.055, 0.080, spec["band"]),
                 offset=(span * 0.55, 0.0, socket_z + 0.020))
    mesh.add(cone(0.028, 0.050, spec["band"], segments=5, z0=haft_top))
    return _fit_height(mesh, spec["height"])


def _shaft_mesh(top: float, radius: float, wood: Color, band: Color,
                bands=()) -> Mesh:
    """A plain shaft with metal bands: the base of every polearm."""
    mesh = Mesh()
    mesh.add(cylinder(radius, top, wood, segments=7, z0=0.0))
    for z in bands:
        mesh.add(ring(radius + 0.004, 0.007, band, segments=8, z0=z))
    return mesh


def _arc_blade(mesh: Mesh, x0: float, z0: float, seg_len: float, count: int,
               start_tilt: float, turn: float, width: float, depth: float,
               color: Color, edge: Color) -> None:
    """A blade following an arc: sickle hooks, glaive tips and scythe crescents.

    Each segment steps along ``start_tilt``, then the angle turns by ``turn``,
    so the same helper covers a gentle sabre curve and a scythe's half circle.
    """
    x, z, tilt = x0, z0, start_tilt
    for _index in range(count):
        cx = x + math.sin(tilt) * seg_len / 2.0
        cz = z + math.cos(tilt) * seg_len / 2.0
        mesh.add(box(width, depth, seg_len * 1.10, color,
                     z0=-seg_len / 2.0, top=color).rotated_y(tilt),
                 offset=(cx, 0.0, cz))
        mesh.add(box(max(0.010, width * 0.18), depth * 1.20,
                     seg_len * 0.98, edge, z0=-seg_len * 0.49)
                 .rotated_y(tilt),
                 offset=(cx - width * 0.33, 0.0, cz))
        x += math.sin(tilt) * seg_len
        z += math.cos(tilt) * seg_len
        tilt += turn
    mesh.add(wedge(width, depth, seg_len * 0.90, edge)
             .rotated_y(tilt - turn), offset=(x, 0.0, z))


def _build_item_mage_staff(color: Color, accent: Color | None = None) -> Mesh:
    """Banded staff ending in a green focus stone held by three prongs."""
    mesh = _shaft_mesh(0.860, 0.020, (96, 72, 44), (183, 156, 20),
                       bands=(0.120, 0.340, 0.560))
    mesh.add(box(0.075, 0.075, 0.040, (183, 156, 20), z0=0.850))
    mesh.add(sphere(0.062, 0.062, 0.070, (110, 200, 140), segments=7,
                    rings=4, z0=0.885))
    for index in range(3):
        angle = math.tau * index / 3
        mesh.add(box(0.020, 0.020, 0.060, (150, 120, 60)),
                 offset=(math.cos(angle) * 0.070, math.sin(angle) * 0.070,
                         0.930))
    return _fit_height(mesh, 0.98)


def _build_item_spear(color: Color, accent: Color | None = None) -> Mesh:
    """Long shaft, red tassel and a leaf-shaped steel spearhead."""
    mesh = _shaft_mesh(0.800, 0.019, (140, 104, 62), (183, 156, 20),
                       bands=(0.140, 0.780))
    mesh.add(box(0.060, 0.030, 0.030, (150, 44, 40), z0=0.782))
    mesh.add(box(0.058, 0.026, 0.115, (201, 201, 201), z0=0.805))
    for sign in (-1, 1):
        mesh.add(box(0.040, 0.022, 0.045, (174, 174, 174))
                 .rotated_y(sign * 0.55),
                 offset=(sign * 0.042, 0.0, 0.825))
    mesh.add(wedge(0.058, 0.026, 0.085, (240, 240, 244), z0=0.920))
    return _fit_height(mesh, 1.00)


def _build_item_quarterstaff(color: Color, accent: Color | None = None) -> Mesh:
    """One straight stave: iron ferrules flush on both ends, leather grip.

    The old body was a square block at one end and rings floating off the
    shaft.  Every part now shares the same axis and radius: the ferrules cap
    the same cylinder the shaft is built from, and the grip sits exactly
    between its two end rings.
    """
    wood = (120, 86, 52)
    band = (150, 120, 60)
    steel = (140, 140, 146)
    radius = 0.022
    mesh = _shaft_mesh(0.960, radius, wood, band, bands=(0.080, 0.880))
    for z in (0.0, 0.915):
        mesh.add(cylinder(radius + 0.006, 0.045, steel, segments=8, z0=z))
    grip_z, grip_h = 0.380, 0.200
    mesh.add(cylinder(radius + 0.005, grip_h, (74, 56, 42), segments=8,
                      z0=grip_z))
    for z in (grip_z, grip_z + grip_h):
        mesh.add(ring(radius + 0.010, 0.007, band, segments=9, z0=z))
    return _fit_height(mesh, 0.98)


def _build_item_club(color: Color, accent: Color | None = None) -> Mesh:
    """A simple war club: tapered wooden haft and a knotted, iron-bound head."""
    wood = (138, 102, 60)
    dark = (96, 68, 40)
    iron = (150, 146, 140)
    light = (192, 188, 178)
    mesh = _shaft_mesh(0.560, 0.024, wood, dark, bands=(0.090, 0.180))
    # Head: a thicker wooden block with knots, its socket bound in iron.
    mesh.add(cylinder(0.060, 0.150, shade(wood, 1.04), segments=9, z0=0.500))
    mesh.add(ring(0.066, 0.014, iron, segments=9, z0=0.495))
    mesh.add(ring(0.066, 0.014, iron, segments=9, z0=0.635))
    for index in range(5):
        angle = math.tau * index / 5.0
        mesh.add(sphere(0.020, 0.016, 0.016, dark, segments=5, rings=3,
                        z0=0.540 + 0.012 * (index % 2)),
                 offset=(math.cos(angle) * 0.058, math.sin(angle) * 0.058, 0.0))
    mesh.add(box(0.070, 0.070, 0.035, light, z0=0.620))
    return _fit_height(mesh, 0.70)


def _build_item_morning_star(color: Color, accent: Color | None = None) -> Mesh:
    """Spiked iron ball on a wrapped haft, with a collar under the head."""
    steel = (162, 162, 170)
    light = (214, 214, 222)
    dark_steel = (112, 112, 120)
    grip = (74, 56, 42)
    gold = (188, 158, 84)
    mesh = _shaft_mesh(0.560, 0.020, (120, 86, 52), gold, bands=(0.110, 0.240))
    mesh.add(cylinder(0.026, 0.190, grip, segments=8, z0=0.080))
    mesh.add(sphere(0.100, 0.100, 0.092, steel, segments=9, rings=5, z0=0.545))
    mesh.add(ring(0.085, 0.020, dark_steel, segments=9, z0=0.545))
    # Eight spikes along the ball's equator.
    for index in range(8):
        angle = math.tau * index / 8.0
        spike = cone(0.022, 0.085, light, segments=4).rotated_y(math.pi / 2)
        mesh.add(spike.rotated_z(angle),
                 offset=(math.cos(angle) * 0.088, math.sin(angle) * 0.088,
                         0.592))
    # Crown spike and its underside point.
    mesh.add(cone(0.026, 0.085, light, segments=5, z0=0.630))
    mesh.add(cone(0.022, 0.070, light, segments=4, z0=0.0)
             .rotated_y(math.pi), offset=(0.0, 0.0, 0.545))
    return _fit_height(mesh, 0.78)


def _build_item_sling(color: Color, accent: Color | None = None) -> Mesh:
    """Leather sling: a wrapped handle, two cords and the stone in its pouch."""
    leather = (126, 92, 56)
    dark = (86, 60, 36)
    cord = (196, 178, 140)
    stone = (140, 140, 136)
    mesh = Mesh()
    mesh.add(cylinder(0.020, 0.150, leather, segments=7, z0=0.0))
    for z in (0.030, 0.110):
        mesh.add(ring(0.025, 0.008, dark, segments=8, z0=z))
    mesh.add(_bar_between((0.010, 0.0, 0.140), (0.090, 0.0, 0.330),
                          0.009, 0.009, cord))
    mesh.add(_bar_between((-0.010, 0.0, 0.140), (-0.090, 0.0, 0.330),
                          0.009, 0.009, cord))
    mesh.add(sphere(0.088, 0.034, 0.055, leather, segments=8, rings=4,
                    z0=0.320))
    mesh.add(box(0.110, 0.040, 0.030, dark, z0=0.360))
    mesh.add(sphere(0.036, 0.026, 0.030, stone, segments=7, rings=3,
                    z0=0.348))
    return _fit_height(mesh, 0.44)


def _build_item_sickle(color: Color, accent: Color | None = None) -> Mesh:
    """Short wrapped handle with a hooked harvesting blade."""
    mesh = Mesh()
    mesh.add(cylinder(0.024, 0.180, (110, 78, 46), segments=7, z0=0.0))
    mesh.add(cylinder(0.028, 0.100, (74, 56, 42), segments=7, z0=0.0))
    for z in (0.085, 0.150):
        mesh.add(ring(0.028, 0.006, (150, 120, 60), segments=8, z0=z))
    mesh.add(box(0.070, 0.060, 0.045, (150, 146, 140), z0=0.172))
    _arc_blade(mesh, 0.0, 0.205, 0.070, 5, 0.15, 0.34,
               0.048, 0.022, (201, 201, 201), (240, 240, 244))
    return _fit_height(mesh, 0.50)


def _build_item_whip(color: Color, accent: Color | None = None) -> Mesh:
    """Wrapped handle under three stacked coils of leather thong."""
    leather = (110, 76, 44)
    dark = (78, 54, 34)
    gold = (183, 156, 20)
    mesh = Mesh()
    mesh.add(sphere(0.030, 0.030, 0.024, gold, segments=6, rings=3, z0=0.0))
    mesh.add(cylinder(0.019, 0.240, dark, segments=7, z0=0.020))
    mesh.add(ring(0.024, 0.006, gold, segments=8, z0=0.240))
    for index, (coil_z, radius) in enumerate(((0.340, 0.150),
                                              (0.470, 0.115),
                                              (0.600, 0.085))):
        ring_color = leather if index % 2 == 0 else dark
        steps = 12
        segment = math.tau * radius / steps * 1.15
        for step in range(steps):
            angle = math.tau * step / steps
            mesh.add(box(segment, 0.024, 0.018, ring_color)
                     .rotated_y(-(angle + math.pi / 2)),
                     offset=(math.cos(angle) * radius, 0.0,
                             coil_z + math.sin(angle) * radius))
    mesh.add(box(0.028, 0.022, 0.110, leather), offset=(0.020, 0.0, 0.690))
    return _fit_height(mesh, 0.80)


def _build_item_war_hammer(color: Color, accent: Color | None = None) -> Mesh:
    """Heavy squared hammer head on a short haft."""
    wood = (110, 78, 46)
    steel = (170, 172, 178)
    light = (214, 216, 222)
    gold = (183, 156, 20)
    mesh = _shaft_mesh(0.700, 0.026, wood, gold, bands=(0.100, 0.240))
    mesh.add(box(0.280, 0.130, 0.150, steel, z0=0.680))
    for sign in (-1, 1):
        mesh.add(box(0.030, 0.150, 0.164, light, z0=0.672),
                 offset=(sign * 0.150, 0.0, 0.0))
    mesh.add(box(0.090, 0.100, 0.050, gold, z0=0.825))
    mesh.add(cone(0.035, 0.070, light, segments=5, z0=0.865))
    return _fit_height(mesh, 0.84)


def _build_item_glaive(color: Color, accent: Color | None = None) -> Mesh:
    """Long shaft carrying a slightly curved single-edged blade."""
    mesh = _shaft_mesh(0.720, 0.022, (120, 86, 52), (183, 156, 20),
                       bands=(0.120, 0.700))
    mesh.add(box(0.060, 0.055, 0.060, (183, 156, 20), z0=0.700))
    _arc_blade(mesh, 0.0, 0.745, 0.078, 5, 0.10, 0.13,
               0.060, 0.024, (201, 201, 201), (240, 240, 244))
    return _fit_height(mesh, 1.00)


def _build_item_war_scythe(color: Color, accent: Color | None = None) -> Mesh:
    """Long snath with the scythe's crescent sweeping sideways at the top."""
    mesh = _shaft_mesh(0.800, 0.024, (110, 78, 46), (183, 156, 20),
                       bands=(0.140, 0.620))
    mesh.add(box(0.070, 0.060, 0.070, (120, 120, 126), z0=0.765))
    _arc_blade(mesh, 0.0, 0.815, 0.085, 5, 1.30, 0.34,
               0.062, 0.024, (201, 201, 201), (240, 240, 244))
    return _fit_height(mesh, 0.96)


_BLADE_SPECS: dict[str, dict] = {
    # --- daggers ---------------------------------------------------------- 
    "dagger": dict(
        height=0.46, blade_width=0.092, guard_span=0.175, grip_length=0.085,
        pommel=0.030, tip=0.055,
        blade=(204, 204, 204), edge=(245, 245, 248),
        guard=(130, 123, 0), guard_dark=(96, 90, 10), grip=(66, 54, 40)),
    "poisoned_dagger": dict(
        height=0.46, blade_width=0.088, guard_span=0.175, grip_length=0.085,
        pommel=0.030, tip=0.055,
        blade=(204, 204, 204), edge=(242, 242, 246),
        guard=(130, 123, 0), guard_dark=(96, 90, 10), grip=(66, 54, 40),
        # Only the point carries the venom: a green coated tip on a steel blade.
        poison_tip=((132, 186, 96), (196, 240, 148))),
    "dirk": dict(
        height=0.46, blade_width=0.058, guard_span=0.120, grip_length=0.120,
        pommel=0.026, tip=0.065,
        blade=(204, 204, 204), edge=(247, 247, 250),
        guard=(128, 128, 128), guard_dark=(86, 86, 86), grip=(52, 44, 38)),
    "sai": dict(
        height=0.48, blade_width=0.040, guard_span=0.200, grip_length=0.095,
        pommel=0.026, tip=0.050, prong=0.200,
        blade=(204, 204, 204), edge=(245, 245, 248),
        guard=(192, 143, 67), guard_dark=(150, 104, 40), grip=(48, 40, 36)),
    "assassins_blade": dict(
        height=0.56, blade_width=0.055, guard_span=0.140, grip_length=0.120,
        pommel=0.026, tip=0.050, curve=0.060, segments=7,
        blade=(28, 20, 48), edge=(96, 88, 130),
        guard=(183, 156, 20), guard_dark=(120, 100, 16), grip=(34, 28, 38)),
    # --- swords ----------------------------------------------------------- 
    "worn_shortsword": dict(
        height=0.52, blade_width=0.072, guard_span=0.170, grip_length=0.115,
        pommel=0.028, tip=0.055,
        blade=(180, 182, 170), edge=(231, 231, 227),
        guard=(89, 85, 27), guard_dark=(66, 62, 20), grip=(86, 70, 52)),
    "shortsword": dict(
        height=0.55, blade_width=0.082, guard_span=0.195, grip_length=0.105,
        pommel=0.030, tip=0.060,
        blade=(201, 201, 201), edge=(248, 248, 250),
        guard=(99, 75, 28), guard_dark=(72, 54, 20), grip=(70, 54, 40)),
    "sword": dict(
        height=0.80, blade_width=0.105, guard_span=0.240, grip_length=0.135,
        pommel=0.036, tip=0.068,
        blade=(201, 201, 201), edge=(240, 240, 244),
        guard=(216, 163, 81), guard_dark=(176, 128, 57), grip=(74, 56, 42)),
    "bastard_sword": dict(
        # A long grip and a broad blade: between a sword and a longsword.
        height=0.86, blade_width=0.100, guard_span=0.250, grip_length=0.200,
        pommel=0.034, tip=0.072,
        blade=(204, 206, 214), edge=(246, 246, 250),
        guard=(196, 168, 92), guard_dark=(148, 120, 56), grip=(68, 52, 38)),
    "longsword": dict(
        height=0.88, blade_width=0.098, guard_span=0.260, grip_length=0.195,
        pommel=0.034, tip=0.078,
        blade=(201, 201, 201), edge=(240, 240, 244),
        guard=(173, 156, 22), guard_dark=(132, 132, 23), grip=(72, 58, 40)),
    "scimitar": dict(
        height=0.68, blade_width=0.070, guard_span=0.165, grip_length=0.115,
        pommel=0.028, tip=0.050, curve=0.130, segments=7,
        blade=(201, 201, 201), edge=(246, 246, 250),
        guard=(192, 143, 67), guard_dark=(140, 100, 42), grip=(88, 64, 46)),
    "rapier": dict(
        height=0.74, blade_width=0.042, guard_span=0.110, grip_length=0.145,
        pommel=0.026, tip=0.070, disc_guard=True,
        blade=(204, 204, 204), edge=(248, 248, 250),
        guard=(130, 123, 0), guard_dark=(96, 90, 10), grip=(37, 38, 34)),
    "katana": dict(
        # A katana is a long, slender sabre: the blade gets 38% more length
        # than before at a much narrower width, so the silhouette reads as a
        # drawn katana instead of a shortsword.
        height=0.86, blade_width=0.040, guard_span=0.150, grip_length=0.205,
        pommel=0.026, tip=0.070, curve=0.075, segments=9, disc_guard=True,
        blade=(204, 204, 204), edge=(250, 250, 252),
        guard=(183, 156, 20), guard_dark=(120, 104, 16), grip=(44, 40, 38)),
    "broadsword": dict(
        height=0.88, blade_width=0.105, guard_span=0.240, grip_length=0.150,
        pommel=0.034, tip=0.075,
        blade=(201, 201, 201), edge=(248, 248, 250),
        guard=(173, 156, 22), guard_dark=(120, 106, 16), grip=(74, 56, 42)),
    "runic_blade": dict(
        height=0.84, blade_width=0.085, guard_span=0.200, grip_length=0.140,
        pommel=0.030, tip=0.070,
        blade=(56, 195, 195), edge=(180, 240, 235),
        guard=(44, 100, 100), guard_dark=(30, 70, 70), grip=(36, 48, 48)),
    "greatsword": dict(
        height=1.00, blade_width=0.125, guard_span=0.300, grip_length=0.240,
        pommel=0.036, tip=0.090,
        blade=(201, 201, 201), edge=(250, 250, 252),
        guard=(137, 70, 54), guard_dark=(96, 48, 38), grip=(72, 56, 42)),
}

_AXE_SPECS: dict[str, dict] = {
    "hand_axe": dict(
        height=0.58, head_span=0.200, head_height=0.155, grip=0.100,
        steel=(201, 201, 201), edge=(245, 245, 248),
        haft=(153, 120, 56), band=(99, 75, 28)),
    "battle_axe": dict(
        height=0.86, head_span=0.320, head_height=0.270, socket=0.74,
        spike=True, grip=0.090,
        steel=(174, 174, 174), edge=(212, 212, 216),
        haft=(183, 156, 20), band=(139, 130, 28)),
    "greataxe": dict(
        height=1.02, head_span=0.340, head_height=0.300, double=True,
        socket=0.68, grip=0.140,
        steel=(191, 191, 191), edge=(250, 250, 250),
        haft=(110, 78, 46), band=(191, 103, 15)),
    # A throwing axe is the same object as a hand axe, only lighter and shorter.
    "tomahawk": dict(
        height=0.50, head_span=0.185, head_height=0.150, grip=0.085,
        steel=(186, 188, 194), edge=(236, 238, 242),
        haft=(150, 112, 66), band=(120, 92, 52)),
}


def _spec_builder(factory, spec: dict):
    """Wrap a spec into the two-argument builder shape the registry expects."""
    def builder(color: Color, accent: Color | None = None) -> Mesh:
        return factory(spec)
    return builder


_BLADE_BUILDERS = {key: _spec_builder(_hand_blade, spec)
                   for key, spec in _BLADE_SPECS.items()}
_AXE_BUILDERS = {key: _spec_builder(_hand_axe, spec)
                 for key, spec in _AXE_SPECS.items()}

# ---------------------------------------------------------------------------
# Thrown weapons: hand-built meshes
# ---------------------------------------------------------------------------
# The hurled family used to be voxel reliefs of their sprites.  It is now built
# from the same primitives as the melee weapons: a shaft is a cylinder, a head
# is a box/wedge/cone, and a haftless object (a star, a stone, a bolas, a
# boomerang, a force cube) is assembled flat on the floor plane.  The shapes
# are deliberately coarse -- at game zoom a spear has to read as a shaft with
# a point, not as a three-hundred-face carving.
_THROW_STEEL = (201, 201, 201)
_THROW_EDGE = (240, 240, 244)
_THROW_IRON = (150, 152, 158)
_THROW_WOOD = (150, 112, 66)
_THROW_WOOD_DARK = (112, 82, 48)
_THROW_BAND = (176, 150, 84)
_THROW_STONE = (140, 140, 136)
_THROW_STONE_LIGHT = (176, 174, 166)


def _fit_footprint(mesh: Mesh, target: float) -> Mesh:
    """Scale a flat object so its longest side on the floor is ``target``."""
    xs = [v[0] for v in mesh.vertices]
    ys = [v[1] for v in mesh.vertices]
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    if span <= 0.0:
        return mesh
    mesh = mesh.scaled(target / span)
    return mesh.translated((0.0, 0.0, -min(v[2] for v in mesh.vertices)))


# --- knives: a ring pommel, a wrapped grip, a straight tapered blade -------
_THROWN_BLADE_SPECS: dict[str, dict] = {
    "throwing_knife": dict(
        height=0.36, blade_width=0.046, grip=0.070, ring=0.020, leaf=False,
        blade=_THROW_STEEL, edge=_THROW_EDGE, wrap=(66, 54, 40),
        band=_THROW_BAND),
    "kunai": dict(
        height=0.38, blade_width=0.080, grip=0.055, ring=0.028, leaf=True,
        blade=(176, 178, 186), edge=(226, 228, 234), wrap=(52, 48, 44),
        band=(132, 130, 124)),
}


def _hand_throwing_blade(spec: dict) -> Mesh:
    """Ring-pommelled throwing blade: the shape a knife or kunai is drawn in."""
    mesh = Mesh()
    height = spec["height"]
    ring_r = spec["ring"]
    # The pommel ring stands in the blade's own plane, like a kunai's.
    mesh.add(ring(ring_r, max(0.004, ring_r * 0.32), spec["band"],
                       segments=10).rotated_x(math.pi / 2.0),
             offset=(0.0, 0.0, ring_r + 0.004))
    grip = spec["grip"]
    grip_z = ring_r * 2.0 + 0.006
    mesh.add(cylinder(0.013, grip, spec["wrap"], segments=7, z0=grip_z))
    for index in range(2):
        mesh.add(ring(0.017, 0.004, spec["band"], segments=8,
                           z0=grip_z + grip * (0.28 + 0.44 * index)))
    blade_z = grip_z + grip
    mesh.add(box(0.052, 0.026, 0.014, shade(spec["band"], 0.88), z0=blade_z))
    blade_z += 0.014
    width = spec["blade_width"]
    blade_len = height - blade_z - 0.032
    mesh.add(box(width, 0.018, blade_len, spec["blade"], z0=blade_z))
    mesh.add(box(max(0.010, width * 0.20), 0.022, blade_len * 0.90,
                 spec["edge"], z0=blade_z + blade_len * 0.04),
             offset=(-width * 0.30, 0.0, 0.0))
    if spec.get("leaf"):
        # Kunai: the blade swells in the middle and narrows at the socket.
        mesh.add(box(width * 1.55, 0.024, blade_len * 0.46, spec["blade"],
                     z0=blade_z + blade_len * 0.12))
        mesh.add(box(width * 1.62, 0.018, 0.012, spec["edge"],
                     z0=blade_z + blade_len * 0.22))
    mesh.add(wedge(width, 0.018, 0.034, spec["edge"]),
             offset=(0.0, 0.0, height - 0.034))
    return _fit_height(mesh, height)


# --- darts: a thin shaft, a socketed head, three vanes ---------------------
_DART_HEADS = {
    "dart": dict(bulb=None, tip=_THROW_STEEL),
    "incendiary_dart": dict(bulb=(238, 132, 62), tip=(252, 186, 96)),
    "curare_dart": dict(bulb=(132, 190, 110), tip=(176, 226, 150)),
    "tipped_dart": dict(bulb=(198, 84, 60), tip=(240, 148, 120)),
}


def _build_item_dart_head(spec: dict) -> Mesh:
    """One dart; only the head changes between the plain and tipped versions."""
    bulb: Color | None = spec["bulb"]
    tip: Color = spec["tip"]
    mesh = Mesh()
    height = 0.34
    shaft_top = height * 0.62
    mesh.add(cylinder(0.0065, shaft_top, _THROW_WOOD, segments=6, z0=0.0))
    mesh.add(cylinder(0.0095, 0.014, _THROW_IRON, segments=6, z0=shaft_top))
    head_z = shaft_top + 0.014
    if bulb is None:
        mesh.add(cone(0.010, height - head_z, tip, segments=6, z0=head_z))
    else:
        mesh.add(sphere(0.016, 0.016, 0.019, bulb, segments=7, rings=3,
                        z0=head_z))
        mesh.add(cone(0.007, height - head_z - 0.024, tip, segments=6,
                      z0=head_z + 0.024))
    # Three vanes: wider than the shaft, which is what makes a dart visible
    # in flight at all.
    for index in range(3):
        angle = math.tau * index / 3.0
        vane = Mesh()
        vane.add(box(0.005, 0.056, 0.062, (214, 206, 186), z0=0.010))
        mesh.add(vane.rotated_z(angle),
                 offset=(math.cos(angle) * 0.008, math.sin(angle) * 0.008, 0.0))
    return _fit_height(mesh, height)


# --- spears: shaft plus one of four heads ---------------------------------
_THROWN_POLE_SPECS: dict[str, dict] = {
    "fishing_spear": dict(height=0.84, shaft=0.012, head="barbed",
                          blade=(198, 200, 206), edge=_THROW_EDGE),
    "throwing_spear": dict(height=0.86, shaft=0.014, head="leaf",
                           blade=_THROW_STEEL, edge=_THROW_EDGE),
    "javelin": dict(height=0.88, shaft=0.014, head="socket",
                    blade=(206, 208, 214), edge=(246, 246, 250)),
    "trident": dict(height=0.92, shaft=0.015, head="trident",
                    blade=(190, 194, 202), edge=_THROW_EDGE),
}


def _hand_thrown_pole(spec: dict) -> Mesh:
    """A thrown spear: wooden shaft, bound grip and a head that names it."""
    height = spec["height"]
    style = spec["head"]
    head_len = 0.24 if style == "trident" else 0.16
    shaft_top = height - head_len
    blade, edge = spec["blade"], spec["edge"]
    mesh = _shaft_mesh(shaft_top, spec["shaft"], _THROW_WOOD, _THROW_BAND,
                       bands=(shaft_top * 0.26, shaft_top * 0.80))
    mesh.add(ring(spec["shaft"] + 0.004, 0.008, _THROW_WOOD_DARK,
                       segments=8, z0=shaft_top * 0.44))
    if style == "trident":
        mesh.add(box(0.135, 0.030, 0.030, _THROW_IRON, z0=shaft_top))
        for sign, length in ((-1, 0.150), (0, 0.215), (1, 0.150)):
            x = sign * 0.055
            mesh.add(box(0.026, 0.022, length, blade, z0=shaft_top + 0.026),
                     offset=(x, 0.0, 0.0))
            mesh.add(wedge(0.026, 0.022, 0.040, edge),
                     offset=(x, 0.0, shaft_top + 0.026 + length))
            mesh.add(box(0.018, 0.024, 0.020, _THROW_IRON,
                         z0=shaft_top + 0.040),
                     offset=(x, 0.0, 0.0))
    elif style == "barbed":
        mesh.add(box(0.030, 0.030, 0.050, _THROW_IRON, z0=shaft_top))
        mesh.add(box(0.022, 0.016, head_len * 0.60, blade,
                     z0=shaft_top + 0.050))
        for sign in (-1, 1):
            mesh.add(box(0.062, 0.012, 0.013, blade, z0=0.0)
                     .rotated_y(sign * 0.62),
                     offset=(sign * 0.026, 0.0, shaft_top + 0.080))
        mesh.add(wedge(0.022, 0.016, 0.040, edge),
                 offset=(0.0, 0.0, height - 0.040))
    elif style == "socket":
        mesh.add(cone(0.030, 0.070, _THROW_IRON, segments=7, z0=shaft_top))
        mesh.add(box(0.026, 0.016, head_len - 0.100, blade,
                     z0=shaft_top + 0.070))
        mesh.add(box(0.034, 0.022, 0.014, edge,
                     z0=shaft_top + 0.100))
        mesh.add(wedge(0.026, 0.016, 0.050, edge),
                 offset=(0.0, 0.0, height - 0.050))
    else:
        mesh.add(box(0.052, 0.034, 0.044, _THROW_IRON, z0=shaft_top))
        mesh.add(box(0.056, 0.016, head_len * 0.55, blade,
                     z0=shaft_top + 0.044))
        mesh.add(box(0.018, 0.020, head_len * 0.40, edge,
                     z0=shaft_top + 0.074))
        mesh.add(wedge(0.036, 0.014, 0.055, edge),
                 offset=(0.0, 0.0, height - 0.055))
    return _fit_height(mesh, height)


# --- clubs and hammers ----------------------------------------------------
def _build_item_throwing_club(color: Color, accent: Color | None = None) -> Mesh:
    """A stone head lashed to a short stick."""
    mesh = Mesh()
    mesh.add(cylinder(0.016, 0.300, _THROW_WOOD, segments=7, z0=0.0))
    for z in (0.060, 0.130):
        mesh.add(ring(0.020, 0.006, _THROW_WOOD_DARK, segments=8, z0=z))
    mesh.add(sphere(0.070, 0.070, 0.086, _THROW_STONE, segments=8, rings=4,
                    z0=0.290))
    for index in range(4):
        angle = math.tau * index / 4.0
        mesh.add(box(0.030, 0.030, 0.024, _THROW_STONE_LIGHT,
                     z0=0.330 + 0.010 * index),
                 offset=(math.cos(angle) * 0.052, math.sin(angle) * 0.052, 0.0))
    mesh.add(ring(0.052, 0.011, _THROW_WOOD_DARK, segments=9, z0=0.272))
    return _fit_height(mesh, 0.52)


def _build_item_throwing_hammer(color: Color, accent: Color | None = None) -> Mesh:
    """A squared steel head on a short haft, built to be thrown."""
    mesh = _shaft_mesh(0.330, 0.015, _THROW_WOOD, _THROW_BAND,
                       bands=(0.080, 0.280))
    mesh.add(box(0.200, 0.100, 0.130, _THROW_IRON, z0=0.330))
    for sign in (-1, 1):
        mesh.add(box(0.028, 0.116, 0.146, (214, 216, 222), z0=0.322),
                 offset=(sign * 0.108, 0.0, 0.0))
    mesh.add(box(0.070, 0.078, 0.034, _THROW_BAND, z0=0.460))
    mesh.add(box(0.044, 0.052, 0.026, shade(_THROW_IRON, 1.18), z0=0.494))
    return _fit_height(mesh, 0.56)


# --- haftless objects: assembled flat on the floor plane -------------------
def _build_item_shuriken(color: Color, accent: Color | None = None) -> Mesh:
    """Four folded steel points around a small open hub."""
    mesh = Mesh()
    mesh.add(ring(0.040, 0.016, _THROW_IRON, segments=10, z0=0.0))
    for index in range(4):
        arm = Mesh()
        arm.add(box(0.100, 0.044, 0.016, _THROW_STEEL), offset=(0.078, 0.0, 0.0))
        arm.add(box(0.030, 0.030, 0.014, _THROW_EDGE, z0=0.001)
                 .rotated_z(math.pi / 4.0), offset=(0.132, 0.0, 0.0))
        arm.add(box(0.060, 0.008, 0.018, (120, 122, 128)), offset=(0.070, 0.0, 0.0))
        mesh.add(arm.rotated_z(math.tau * index / 4.0))
    return _fit_footprint(mesh, 0.36)


def _build_item_throwing_stone(color: Color, accent: Color | None = None) -> Mesh:
    """A sanded pebble: one flat body with a few chipped facets."""
    mesh = Mesh()
    mesh.add(sphere(0.075, 0.062, 0.032, _THROW_STONE, segments=8, rings=3,
                    z0=0.0))
    mesh.add(sphere(0.030, 0.026, 0.020, _THROW_STONE_LIGHT, segments=6,
                    rings=3, z0=0.012), offset=(0.026, -0.018, 0.0))
    for index in range(3):
        angle = math.tau * index / 3.0 + 0.5
        mesh.add(box(0.028, 0.028, 0.012, _THROW_STONE_LIGHT, z0=0.004),
                 offset=(math.cos(angle) * 0.055, math.sin(angle) * 0.046, 0.0))
    mesh.add(ring(0.026, 0.007, (120, 120, 116), segments=7, z0=0.030))
    return _fit_footprint(mesh, 0.32)


def _build_item_bolas(color: Color, accent: Color | None = None) -> Mesh:
    """Three stones on cords, knotted at the middle."""
    mesh = Mesh()
    mesh.add(sphere(0.022, 0.022, 0.020, _THROW_WOOD_DARK, segments=6, rings=3,
                    z0=0.0))
    mesh.add(ring(0.026, 0.007, (120, 92, 56), segments=8, z0=0.006))
    for index in range(3):
        angle = math.tau * index / 3.0 + 0.4
        cord = Mesh()
        cord.add(box(0.190, 0.012, 0.012, (108, 84, 54), z0=0.018),
                 offset=(0.105, 0.0, 0.0))
        mesh.add(cord.rotated_z(angle))
        mesh.add(sphere(0.040, 0.040, 0.034, _THROW_STONE, segments=7, rings=3,
                        z0=0.0),
                 offset=(math.cos(angle) * 0.232, math.sin(angle) * 0.232, 0.0))
        mesh.add(box(0.020, 0.020, 0.010, _THROW_STONE_LIGHT, z0=0.030),
                 offset=(math.cos(angle) * 0.232, math.sin(angle) * 0.232, 0.0))
    return _fit_footprint(mesh, 0.52)


def _boomerang_mesh(span: float, thickness: float, wood: Color,
                    band: Color) -> Mesh:
    """Two slim arms meeting at a bend: the throwing-return shape."""
    mesh = Mesh()
    length = span * 0.60
    depth = 0.038 * thickness
    for sign in (-1, 1):
        arm = Mesh()
        arm.add(box(length, depth, 0.024 * thickness, wood),
                offset=(length * 0.5, 0.0, 0.0))
        # The underside stays a shade darker, the way a carved blade reads.
        arm.add(box(length * 0.88, depth * 0.34, 0.028 * thickness,
                    shade(wood, 0.78)),
                offset=(length * 0.5, depth * 0.34, 0.0))
        arm.add(box(0.026, depth * 1.10, 0.030 * thickness, band),
                offset=(length * 0.86, 0.0, 0.0))
        arm.add(box(0.030, depth * 0.80, 0.024 * thickness, shade(wood, 1.12))
                 .rotated_z(math.pi / 4.0), offset=(length * 0.99, 0.0, 0.0))
        mesh.add(arm.rotated_z(sign * 0.62))
    mesh.add(box(0.042, depth * 1.15, 0.030 * thickness, band),
             offset=(0.006, 0.0, 0.0))
    mesh.add(box(0.020, depth * 0.45, 0.022 * thickness, (60, 44, 30)),
             offset=(-0.012, 0.0, 0.006))
    return _fit_footprint(mesh, span)


def _build_item_boomerang(color: Color, accent: Color | None = None) -> Mesh:
    return _boomerang_mesh(0.54, 1.0, (150, 116, 72), (120, 92, 52))


def _build_item_heavy_boomerang(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _boomerang_mesh(0.58, 1.9, (132, 96, 58), (146, 142, 130))
    for sign in (-1, 1):
        band = Mesh()
        band.add(box(0.022, 0.024, 0.036, (146, 142, 130)),
                 offset=(0.170, 0.0, 0.030))
        band.add(box(0.022, 0.024, 0.036, (118, 114, 104)),
                 offset=(0.116, 0.0, 0.030))
        mesh.add(band.rotated_z(sign * 0.62))
    return mesh


def _build_item_force_cube(color: Color, accent: Color | None = None) -> Mesh:
    """A heavy squared core with glowing seams and corner studs."""
    body = (74, 70, 78)
    rune = (238, 132, 62)
    mesh = Mesh()
    mesh.add(box(0.230, 0.230, 0.200, body, z0=0.0))
    mesh.add(box(0.170, 0.170, 0.024, shade(body, 1.35), z0=0.200))
    for sign in (-1, 1):
        mesh.add(box(0.026, 0.150, 0.026, rune, z0=0.055),
                 offset=(sign * 0.116, 0.0, 0.0))
        mesh.add(box(0.150, 0.026, 0.026, rune, z0=0.055),
                 offset=(0.0, sign * 0.116, 0.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            mesh.add(box(0.048, 0.048, 0.230, shade(body, 0.72)),
                     offset=(sx * 0.098, sy * 0.098, 0.0))
    mesh.add(box(0.090, 0.090, 0.030, rune, z0=0.206))
    return _fit_footprint(mesh, 0.42).translated((0.0, 0.0, 0.0))


_THROWN_BUILDERS = {
    key: _spec_builder(_hand_throwing_blade, spec)
    for key, spec in _THROWN_BLADE_SPECS.items()
}
_THROWN_BUILDERS.update({
    key: _spec_builder(_hand_thrown_pole, spec)
    for key, spec in _THROWN_POLE_SPECS.items()
})
for _dart_key, _dart_spec in _DART_HEADS.items():
    _THROWN_BUILDERS[_dart_key] = _spec_builder(
        _build_item_dart_head, dict(bulb=_dart_spec["bulb"], tip=_dart_spec["tip"]))
for _thrown_key, _thrown_builder in {
    "throwing_club": _build_item_throwing_club,
    "throwing_hammer": _build_item_throwing_hammer,
    "shuriken": _build_item_shuriken,
    "throwing_stone": _build_item_throwing_stone,
    "bolas": _build_item_bolas,
    "boomerang": _build_item_boomerang,
    "heavy_boomerang": _build_item_heavy_boomerang,
    "force_cube": _build_item_force_cube,
}.items():
    _THROWN_BUILDERS[_thrown_key] = _thrown_builder


def _build_item_round_shield(color: Color, accent: Color | None = None) -> Mesh:
    """Mid-sized wooden round shield with an iron cross and boss."""
    return _round_shield_mesh(0.28, (130, 100, 60), (162, 158, 150),
                              (146, 142, 136))


def _build_item_greatshield(color: Color, accent: Color | None = None) -> Mesh:
    """A tall battle shield, assembled face-first around its own centre."""
    return _standing_shield(0.46, 0.86, (150, 146, 154), (196, 192, 184),
                            (188, 158, 84))


def _build_item_cloth(color: Color, accent: Color | None = None) -> Mesh:
    cloth = (126, 114, 94)
    mesh = Mesh()
    mesh.add(box(0.46, 0.20, 0.40, cloth, z0=0.06))
    mesh.add(box(0.50, 0.16, 0.10, shade(cloth, 1.14), z0=0.42))
    mesh.add(box(0.30, 0.10, 0.10, shade(cloth, 0.86), z0=0.52))
    mesh.add(box(0.06, 0.02, 0.36, (96, 82, 60), z0=0.08), offset=(0.0, -0.10, 0.0))
    return mesh


def _build_item_studded(color: Color, accent: Color | None = None) -> Mesh:
    hide = (112, 80, 46)
    stud = (172, 172, 180)
    mesh = _build_item_leather(color, accent)
    for row in range(2):
        for col in range(3):
            mesh.add(box(0.032, 0.02, 0.032, stud, z0=0.22 + row * 0.14),
                     offset=(-0.12 + col * 0.12, -0.09, 0.0))
    return mesh


def _build_item_scale(color: Color, accent: Color | None = None) -> Mesh:
    scale = (168, 148, 108)
    mesh = _build_item_chain(color, accent)
    for row in range(3):
        for col in range(4):
            mesh.add(box(0.085, 0.02, 0.070,
                         shade(scale, 0.94 + 0.06 * ((row + col) % 2)),
                         z0=0.18 + row * 0.10),
                     offset=(-0.13 + col * 0.088, -0.09, 0.0))
    return mesh


def _build_hanging_skeleton(color: Color, accent: Color | None = None) -> Mesh:
    """Prison dressing: a skeleton shackled upside down on the wall.

    Built downwards from its anchor (z = 0 at the chain), so the renderer can
    hang it just under the ceiling: skull at the bottom, ribs and loose arms.
    """
    bone = (196, 190, 166)
    iron = (108, 106, 112)
    mesh = Mesh()
    # Ceiling plate, chain links, collar: anchored exactly at the top.
    mesh.add(box(0.14, 0.14, 0.03, (86, 84, 90), z0=-0.015))
    mesh.add(ring(0.050, 0.012, iron, segments=8, z0=-0.10))
    mesh.add(box(0.020, 0.020, 0.22, iron, z0=-0.28))
    for link_z in (-0.12, -0.22, -0.32):
        mesh.add(ring(0.036, 0.011, shade(iron, 1.08), segments=8, z0=link_z))
    mesh.add(box(0.075, 0.075, 0.035, shade(iron, 0.92), z0=-0.375))
    # Ribcage then pelvis (upside down: pelvis above, ribs below).
    mesh.add(box(0.20, 0.10, 0.09, bone, z0=-0.42))
    for index in range(3):
        z = -0.50 - index * 0.055
        mesh.add(box(0.20 - index * 0.02, 0.09, 0.018, shade(bone, 0.94),
                     z0=0.0), offset=(0.0, 0.0, z))
    mesh.add(box(0.035, 0.035, 0.22, bone, z0=-0.64))
    for sign in (-1, 1):
        mesh.add(box(0.030, 0.030, 0.28, shade(bone, 0.9), z0=0.0)
                 .rotated_y(0.0), offset=(sign * 0.11, 0.0, -0.62))
        mesh.add(box(0.030, 0.030, 0.24, shade(bone, 0.86), z0=0.0),
                 offset=(sign * 0.16, 0.0, -0.86))
        mesh.add(ring(0.030, 0.009, iron, segments=8, z0=0.0),
                 offset=(sign * 0.16, 0.0, -0.88))
    mesh.add(sphere(0.075, 0.070, 0.070, bone, segments=7, rings=4, z0=-0.72))
    for sign in (-1, 1):
        mesh.add(sphere(0.018, 0.014, 0.014, (26, 20, 18), segments=5, rings=3,
                        z0=0.0), offset=(sign * 0.032, 0.062, -0.74))
    mesh.add(box(0.070, 0.030, 0.020, shade(bone, 0.8), z0=0.0),
             offset=(0.0, 0.070, -0.79))
    return mesh


def _build_shopkeeper(color: Color, accent: Color | None = None) -> Mesh:
    """A hooded merchant behind a low counter, lantern in hand."""
    robe = (72, 58, 92)
    trim = (188, 156, 88)
    mesh = Mesh()
    mesh.add(cone(0.34, 0.96, robe, segments=10, z0=0.04))
    mesh.add(box(0.36, 0.24, 0.30, shade(robe, 1.1), z0=0.66))
    mesh.add(sphere(0.125, 0.118, 0.115, (208, 178, 140), segments=7, rings=4,
                    z0=0.98))
    mesh.add(cone(0.20, 0.30, shade(robe, 0.82), segments=8, z0=1.02))
    mesh.add(box(0.30, 0.10, 0.06, trim, z0=0.72), offset=(0.0, -0.14, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.075, 0.085, 0.30, shade(robe, 0.9), z0=0.44),
                 offset=(sign * 0.24, -0.02, 0.0))
    # Lantern on a short staff.
    mesh.add(box(0.028, 0.028, 0.60, (92, 68, 42), z0=0.40),
             offset=(0.30, -0.06, 0.0))
    mesh.add(box(0.10, 0.10, 0.13, (196, 168, 96), z0=0.98),
             offset=(0.30, -0.06, 0.0))
    mesh.add(sphere(0.035, 0.035, 0.050, (255, 226, 150), segments=5, rings=3,
                    z0=1.01), offset=(0.30, -0.06, 0.0))
    mesh.add(box(0.34, 0.16, 0.10, (110, 78, 44), z0=0.70),
             offset=(-0.30, 0.10, 0.0))
    return mesh


def _build_throne(color: Color, accent: Color | None = None) -> Mesh:
    """A dwarven throne: stepped dais, carved seat, gold trim and crest."""
    stone = (96, 84, 76)
    gold = (196, 158, 74)
    mesh = Mesh()
    mesh.add(box(0.96, 0.96, 0.10, shade(stone, 0.86), z0=0.0))
    mesh.add(box(0.74, 0.74, 0.12, stone, z0=0.10))
    mesh.add(box(0.48, 0.44, 0.34, shade(stone, 1.12), z0=0.22))
    mesh.add(box(0.52, 0.12, 0.64, shade(stone, 0.96), z0=0.56),
             offset=(0.0, 0.20, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.09, 0.09, 0.36, gold, z0=0.22),
                 offset=(sign * 0.27, -0.16, 0.0))
        mesh.add(cone(0.055, 0.20, gold, segments=4, z0=0.92),
                 offset=(sign * 0.21, 0.22, 0.0))
    mesh.add(box(0.56, 0.10, 0.08, gold, z0=0.62), offset=(0.0, 0.10, 0.0))
    mesh.add(box(0.36, 0.06, 0.24, shade(gold, 0.9), z0=0.30),
             offset=(0.0, -0.26, 0.0))
    return mesh


def _build_skull_pillar(color: Color, accent: Color | None = None) -> Mesh:
    """A tower-high column of stacked skulls with a bone crown."""
    bone = (224, 216, 198)
    shadow = (118, 106, 94)
    mesh = Mesh()
    mesh.add(box(0.48, 0.48, 0.14, shade(shadow, 0.9), z0=0.0))
    z = 0.14
    for index in range(5):
        width = 0.30 - 0.018 * index
        mesh.add(sphere(width, width * 0.92, width * 0.82,
                        shade(bone, 0.92 + 0.05 * (index % 3)),
                        segments=7, rings=3, z0=z))
        for sign in (-1, 1):
            mesh.add(box(0.055, 0.04, 0.045, (28, 22, 20), z0=z + width * 0.55),
                     offset=(sign * width * 0.30, -width * 0.66, 0.0))
        mesh.add(box(width * 1.1, width * 0.26, width * 0.18,
                     shade(bone, 0.84), z0=z + width * 0.10),
                 offset=(0.0, -width * 0.30, 0.0))
        z += width * 1.08
    mesh.add(cone(0.11, 0.52, shade(bone, 1.06), segments=6, z0=z))
    return mesh


def _build_torch_small(color: Color, accent: Color | None = None) -> Mesh:
    """Prison torch: a short bracket and a small flame (7 faces)."""
    mesh = Mesh()
    mesh.add(box(0.06, 0.06, 0.34, WOOD, z0=0.0))
    mesh.add(cone(0.085, 0.16, (255, 172, 78), segments=4, z0=0.32))
    mesh.add(ring(0.045, 0.010, (96, 92, 96), segments=8, z0=0.06))
    return mesh


def _build_pedestal(color: Color, accent: Color | None = None) -> Mesh:
    """A shop display stand: stone column with a glowing gold top plate."""
    stone = (96, 88, 78)
    mesh = Mesh()
    mesh.add(box(0.42, 0.42, 0.10, shade(stone, 0.88), z0=0.0))
    mesh.add(cylinder(0.15, 0.52, stone, segments=8, z0=0.10))
    mesh.add(box(0.38, 0.38, 0.08, shade(stone, 1.14), z0=0.62))
    mesh.add(box(0.30, 0.30, 0.020, (188, 158, 86), z0=0.70))
    return mesh


def _build_item_knuckleduster(color: Color, accent: Color | None = None) -> Mesh:
    """Iron fist: riveted steel knuckles, a grey cuff and bright studs.

    The stone gauntlet keeps its grey stone plates and orange band; this glove
    is bare forged iron, so the two fists no longer share a leather look.
    """
    base = (150, 154, 162)
    mid = (112, 118, 128)
    dark = (74, 78, 86)
    light = (188, 194, 204)
    stud = (232, 236, 244)
    mesh = Mesh()
    # Wrist cuff with a rolled leather rim.
    mesh.add(box(0.260, 0.170, 0.085, dark, z0=0.0))
    mesh.add(box(0.275, 0.185, 0.025, light, z0=0.075))
    # A rounded fist, so the glove reads as a hand and not as a crate.
    mesh.add(sphere(0.135, 0.115, 0.105, base, segments=8, rings=4, z0=0.095))
    mesh.add(box(0.215, 0.035, 0.050, mid, z0=0.205), offset=(0.0, -0.095, 0.0))
    # Four fingers over the front of the fist, white studs flush in the leather.
    for index in range(4):
        x = -0.081 + index * 0.054
        mesh.add(box(0.048, 0.070, 0.075, mid if index % 2 else base, z0=0.185),
                 offset=(x, -0.115, 0.0))
        mesh.add(box(0.034, 0.012, 0.030, stud, z0=0.205),
                 offset=(x, -0.152, 0.0))
    # Thumb folded across the side of the fist.
    mesh.add(box(0.060, 0.090, 0.090, mid, z0=0.130), offset=(0.145, -0.020, 0.0))
    return _fit_height(mesh, 0.42)


def _build_item_pickaxe(color: Color, accent: Color | None = None) -> Mesh:
    """Double-headed pick from the sprite: wooden haft, steel head, light edge."""
    wood = (129, 93, 58)
    light_wood = (177, 132, 88)
    steel = (204, 204, 204)
    dark_steel = (150, 150, 150)
    mesh = Mesh()
    mesh.add(cylinder(0.026, 0.700, wood, segments=7, z0=0.0))
    for z in (0.070, 0.140):
        mesh.add(ring(0.030, 0.008, shade(wood, 0.78), segments=8, z0=z))
    # Haft socket and the two pick heads, angled down from the socket.
    mesh.add(box(0.085, 0.080, 0.110, dark_steel, z0=0.660))
    mesh.add(box(0.090, 0.055, 0.030, light_wood, z0=0.630))
    hub_x, hub_z, tip_x, tip_z = 0.030, 0.700, 0.255, 0.755
    for sign in (-1, 1):
        dx, dz = tip_x - hub_x, tip_z - hub_z
        length = math.hypot(dx, dz)
        angle = math.atan2(dz, dx)
        mesh.add(box(length, 0.050, 0.062, steel, z0=0.0)
                 .rotated_y(sign * angle),
                 offset=(sign * (hub_x + dx / 2.0), 0.0, hub_z + dz / 2.0))
        mesh.add(box(0.080, 0.052, 0.062, shade(steel, 1.12), z0=0.0),
                 offset=(sign * tip_x, 0.0, tip_z))
        # Pointed end, so the head reads as a pick and not as a hammer.
        mesh.add(cone(0.030, 0.10, shade(steel, 1.18), segments=4, z0=0.0)
                 .rotated_y(sign * (angle + math.pi / 2)),
                 offset=(sign * (tip_x + 0.045), 0.0, tip_z + 0.020))
    return _fit_height(mesh, 0.78)


















def _build_item_epic_armor(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _build_item_plate((168, 152, 198))
    for sign in (-1, 1):
        mesh.add(box(0.12, 0.06, 0.10, (128, 200, 238), z0=0.42),
                 offset=(sign * 0.16, -0.10, 0.0))
    mesh.add(box(0.30, 0.02, 0.08, (206, 178, 104), z0=0.28),
             offset=(0.0, -0.11, 0.0))
    return mesh


def _build_item_epic_shield(color: Color, accent: Color | None = None) -> Mesh:
    """The largest round disc, ringed with cold blue runes."""
    radius = 0.38
    mesh = _round_shield_mesh(radius, (108, 96, 142), (176, 168, 200),
                              (170, 166, 190), (188, 206, 238))
    top = radius + 0.012
    mesh.add(ring(radius * 0.42, 0.014, (132, 206, 242), segments=14,
                  z0=top + radius * 0.02))
    for index in range(4):
        angle = math.tau * index / 4
        mesh.add(sphere(0.024, 0.016, 0.024, (214, 236, 255), segments=5,
                        rings=3, z0=top + radius * 0.02),
                 offset=(math.cos(angle) * radius * 0.62, 0.0,
                         math.sin(angle) * radius * 0.62))
    return mesh


# ---------------------------------------------------------------------------
# The rest of the weapon ladder: every sprite of the Shattered Pixel Dungeon
# wiki now has a matching low-poly model (shape and palette follow the sprite).
# ---------------------------------------------------------------------------







def _build_item_stone_gauntlet(color: Color, accent: Color | None = None) -> Mesh:
    """Stone gauntlet from the sprite: grey plates, orange band, dark red cuff."""
    stone = (174, 174, 174)
    light = (206, 206, 206)
    bright = (232, 232, 232)
    dark = (115, 115, 115)
    orange = (170, 68, 14)
    red = (128, 30, 10)
    mesh = Mesh()
    # Cuff, red trim, orange band, then a fist wrapped in grey stone cloth.
    mesh.add(box(0.300, 0.180, 0.085, dark, z0=0.0))
    mesh.add(box(0.315, 0.190, 0.030, red, z0=0.080))
    mesh.add(box(0.305, 0.185, 0.030, orange, z0=0.110))
    mesh.add(sphere(0.135, 0.115, 0.100, stone, segments=8, rings=4, z0=0.130))
    # Heavy plate riveted across the back of the hand.
    mesh.add(box(0.240, 0.165, 0.045, light, z0=0.230))
    for index in range(3):
        mesh.add(box(0.022, 0.022, 0.018, orange, z0=0.272),
                 offset=(-0.070 + index * 0.070, -0.045, 0.0))
    # Four plated fingers in their own columns, bright plates on the front.
    for index in range(4):
        x = -0.081 + index * 0.054
        mesh.add(box(0.048, 0.075, 0.080, stone, z0=0.200),
                 offset=(x, -0.115, 0.0))
        mesh.add(box(0.038, 0.012, 0.032, bright, z0=0.232),
                 offset=(x, -0.155, 0.0))
    # Thumb plate on the side.
    mesh.add(box(0.075, 0.100, 0.100, light, z0=0.145), offset=(0.150, -0.030, 0.0))
    return _fit_height(mesh, 0.44)


























def _build_gnoll(color: Color, accent: Color | None = None) -> Mesh:
    """Gnoll raider: hunched frame, spotted hide, mane and a hyena head."""
    accent = accent or shade(color, 0.66)
    fur = color
    mesh = Mesh()
    # Legs and clawed feet.
    for sign in (-1, 1):
        mesh.add(box(0.13, 0.15, 0.40, shade(fur, 0.84), z0=0.0),
                 offset=(sign * 0.14, 0.0, 0.0))
        mesh.add(box(0.16, 0.20, 0.08, (70, 56, 42), z0=0.0),
                 offset=(sign * 0.14, -0.05, 0.0))
        for claw in (-1, 1):
            mesh.add(cone(0.020, 0.06, (222, 208, 186), segments=4, z0=0.0),
                     offset=(sign * 0.14 + claw * 0.04, -0.17, 0.0))
    # Hunched torso and heavy shoulders.
    mesh.add(box(0.42, 0.28, 0.40, fur, z0=0.36))
    mesh.add(box(0.50, 0.32, 0.12, shade(fur, 0.92), z0=0.68))
    mesh.add(box(0.38, 0.24, 0.05, shade(accent, 1.02), z0=0.40))
    for sign in (-1, 1):
        mesh.add(box(0.12, 0.14, 0.36, shade(fur, 0.90), z0=0.40),
                 offset=(sign * 0.29, 0.0, 0.0))
        mesh.add(sphere(0.07, 0.06, 0.06, shade(fur, 1.08), segments=5,
                        rings=3, z0=0.30), offset=(sign * 0.30, -0.02, 0.0))
    # Neck, hyena cranium, long muzzle, black nose, ears and amber eyes.
    mesh.add(box(0.16, 0.16, 0.14, shade(fur, 0.96), z0=0.76),
             offset=(0.06, 0.0, 0.0))
    mesh.add(sphere(0.19, 0.17, 0.16, shade(fur, 1.12), segments=8, rings=4,
                    z0=0.84), offset=(0.10, 0.0, 0.0))
    mesh.add(box(0.26, 0.16, 0.12, shade(fur, 1.22), z0=0.84),
             offset=(0.30, 0.0, 0.0))
    mesh.add(sphere(0.038, 0.048, 0.038, (34, 30, 28), segments=5, rings=3,
                    z0=0.88), offset=(0.43, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.060, 0.17, shade(fur, 0.88), segments=5, z0=0.98),
                 offset=(0.07, sign * 0.12, 0.0))
        mesh.add(sphere(0.032, 0.028, 0.028, (242, 206, 92), segments=5,
                        rings=3, z0=0.93), offset=(0.24, sign * 0.075, 0.0))
    # Spotted mane running down the spine.
    for index in range(4):
        mesh.add(cone(0.075, 0.15, shade(accent, 0.92), segments=5,
                      z0=0.60 + index * 0.07),
                 offset=(-0.21 - index * 0.02, 0.0, 0.0))
    # Spear held upright in the right hand.
    mesh.add(cylinder(0.022, 1.36, shade(WOOD, 1.05), segments=6, z0=0.0),
             offset=(0.36, -0.04, 0.0))
    mesh.add(cone(0.055, 0.22, METAL, segments=5, z0=1.36),
             offset=(0.36, -0.04, 0.0))
    mesh.add(box(0.10, 0.10, 0.05, accent, z0=0.46),
             offset=(0.31, -0.04, 0.0))
    return mesh


def _build_crab(color: Color, accent: Color | None = None) -> Mesh:
    """Armoured crab: tall domed shell, eight legs, two pincers, eyestalks."""
    accent = accent or shade(color, 0.62)
    mesh = Mesh()
    # Body and a second, smaller dome for the shell ridge.
    mesh.add(sphere(0.36, 0.33, 0.26, color, segments=11, rings=5, z0=0.12))
    mesh.add(sphere(0.23, 0.20, 0.12, shade(color, 1.22), segments=9, rings=4,
                    z0=0.28))
    mesh.add(box(0.24, 0.34, 0.06, shade(accent, 1.06), z0=0.30),
             offset=(-0.02, 0.0, 0.0))
    # Eight legs: upper joint out, lower joint down to the floor.
    for index in range(4):
        sign = -1 if index % 2 else 1
        angle = sign * (0.45 + 0.30 * (index // 2))
        ox = 0.14 - (index // 2) * 0.24
        mesh.add(box(0.30, 0.06, 0.06, shade(accent, 0.92), z0=0.18)
                 .rotated_z(angle), offset=(ox, sign * 0.34, 0.0))
        mesh.add(box(0.22, 0.05, 0.05, shade(accent, 0.78), z0=0.04)
                 .rotated_z(angle * 1.5), offset=(ox - 0.02, sign * 0.52, 0.0))
    # Pincers reaching past the shell: arm, palm and two closing fingers.
    for sign in (-1, 1):
        mesh.add(box(0.32, 0.15, 0.14, shade(color, 1.00), z0=0.14),
                 offset=(0.34, sign * 0.26, 0.0))
        mesh.add(sphere(0.16, 0.15, 0.13, shade(color, 1.16), segments=7,
                        rings=4, z0=0.16), offset=(0.54, sign * 0.30, 0.0))
        mesh.add(wedge(0.30, 0.12, 0.10, shade(accent, 1.30), z0=0.18)
                 .rotated_z(sign * 0.30), offset=(0.70, sign * 0.38, 0.0))
        mesh.add(wedge(0.26, 0.10, 0.09, shade(accent, 1.12), z0=0.18)
                 .rotated_z(-sign * 0.30), offset=(0.70, sign * 0.21, 0.0))
    # Stalked eyes rising above the shell.
    for sign in (-1, 1):
        mesh.add(box(0.05, 0.05, 0.28, shade(color, 0.84), z0=0.34),
                 offset=(0.14, sign * 0.12, 0.0))
        mesh.add(sphere(0.062, 0.062, 0.062, (238, 236, 226), segments=6,
                        rings=3, z0=0.58), offset=(0.14, sign * 0.12, 0.0))
        mesh.add(sphere(0.028, 0.028, 0.028, (24, 20, 20), segments=5, rings=3,
                        z0=0.60), offset=(0.18, sign * 0.12, 0.0))
    # Mouth plates under the front rim.
    mesh.add(box(0.18, 0.14, 0.07, (52, 34, 30), z0=0.10),
             offset=(0.42, 0.0, 0.0))
    return mesh


def _build_necromancer(color: Color, accent: Color | None = None) -> Mesh:
    """Necromancer: tattered robe, skull face, bone staff and three soul lights."""
    accent = accent or shade(color, 0.52)
    mesh = _humanoid(color, accent, skin=(226, 218, 198), height=1.0)
    mesh.add(cone(0.40, 1.16, color, segments=12, z0=0.0))
    mesh.add(cone(0.30, 0.34, accent, segments=10, z0=0.92))
    mesh.add(box(0.34, 0.12, 0.04, (26, 20, 32), z0=0.92),
             offset=(0.0, -0.13, 0.0))
    # Skull face inside the hood.
    mesh.add(sphere(0.125, 0.115, 0.120, (222, 214, 192), segments=7, rings=4,
                    z0=0.94), offset=(0.0, -0.09, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.030, 0.030, 0.030, (32, 28, 34), segments=5, rings=3,
                        z0=0.98), offset=(0.055, -0.16 + sign * 0.055, 0.0))
    # Bone staff crowned with a skull and a necrotic flame.
    mesh.add(cylinder(0.026, 1.34, (206, 196, 168), segments=6, z0=0.0),
             offset=(0.36, -0.04, 0.0))
    mesh.add(sphere(0.10, 0.095, 0.095, (222, 214, 192), segments=7, rings=3,
                    z0=1.30), offset=(0.36, -0.04, 0.0))
    mesh.add(sphere(0.085, 0.075, 0.10, (146, 206, 168), segments=6, rings=3,
                    z0=1.40), offset=(0.36, -0.04, 0.0))
    mesh.add(box(0.34, 0.05, 0.06, shade(accent, 0.9), z0=0.56),
             offset=(0.20, 0.02, 0.0))
    # Soul lights circling the caster.
    for index in range(3):
        angle = math.tau * index / 3
        mesh.add(sphere(0.045, 0.045, 0.050, (150, 224, 186), segments=5,
                        rings=3, z0=1.00 + 0.08 * (index % 2)),
                 offset=(math.cos(angle) * 0.38, math.sin(angle) * 0.30, 0.0))
    return mesh


def _build_elemental(color: Color, accent: Color | None = None,
                     kind: str = "fire") -> Mesh:
    """A living element: bright core, swirling skirt, shards and two wisps.

    One body for all four variants; ``kind`` decides the debris that orbits
    the core (flames, ice shards, sparks or chaos motes).
    """
    core = shade(color, 1.42)
    dark = shade(color, 0.70)
    mesh = Mesh()
    mesh.add(cone(0.46, 0.30, dark, segments=12, z0=0.0))
    mesh.add(sphere(0.36, 0.32, 0.34, color, segments=10, rings=5, z0=0.18))
    mesh.add(sphere(0.20, 0.18, 0.22, core, segments=8, rings=4, z0=0.32))
    mesh.add(sphere(0.11, 0.10, 0.12, shade(core, 1.20), segments=6, rings=3,
                    z0=0.40))
    # Two arm wisps curling up and out.
    for sign in (-1, 1):
        mesh.add(cone(0.14, 0.38, shade(color, 1.15), segments=7, z0=0.34)
                 .rotated_z(sign * 0.55), offset=(0.10, sign * 0.34, 0.0))
        mesh.add(sphere(0.08, 0.08, 0.08, core, segments=6, rings=3, z0=0.62),
                 offset=(0.22, sign * 0.44, 0.0))
    for index in range(5):
        angle = math.tau * index / 5 + 0.3
        ox = math.cos(angle) * 0.46
        oy = math.sin(angle) * 0.42
        z = 0.10 + 0.10 * (index % 3)
        if kind == "frost":
            mesh.add(octahedron(0.075, shade(core, 1.05), z0=z), offset=(ox, oy, 0.0))
        elif kind == "shock":
            mesh.add(cone(0.030, 0.22, shade(core, 1.15), segments=4, z0=z)
                     .rotated_z(angle), offset=(ox, oy, 0.0))
        elif kind == "chaos":
            mesh.add(sphere(0.055, 0.055, 0.055,
                            shade(core, 1.0 + 0.12 * (index % 2)), segments=5,
                            rings=3, z0=z), offset=(ox, oy, 0.0))
        else:  # fire
            mesh.add(cone(0.070, 0.20, shade(core, 1.08), segments=5, z0=z),
                     offset=(ox, oy, 0.0))
    for ox, oy, z in ((-0.24, 0.10, 0.52), (0.18, -0.24, 0.48)):
        mesh.add(sphere(0.030, 0.030, 0.030, core, segments=4, rings=2, z0=z),
                 offset=(ox, oy, 0.0))
    return mesh


def _build_succubus(color: Color, accent: Color | None = None) -> Mesh:
    """Succubus: horned demoness with bat wings, a whip tail and clawed hands."""
    accent = accent or shade(color, 0.60)
    skin = shade(color, 1.16)
    mesh = Mesh()
    # Legs with dark hooves.
    for sign in (-1, 1):
        mesh.add(box(0.12, 0.14, 0.42, shade(skin, 0.92), z0=0.0),
                 offset=(sign * 0.13, 0.0, 0.0))
        mesh.add(box(0.10, 0.18, 0.09, (54, 38, 46), z0=0.0),
                 offset=(sign * 0.13, -0.06, 0.0))
    # Hips, torso, collar.
    mesh.add(sphere(0.24, 0.19, 0.14, shade(skin, 0.96), segments=8, rings=4,
                    z0=0.38))
    mesh.add(box(0.34, 0.22, 0.34, skin, z0=0.48))
    mesh.add(box(0.36, 0.24, 0.06, accent, z0=0.72))
    # Arms with clawed fingers.
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.12, 0.36, shade(skin, 0.94), z0=0.44),
                 offset=(sign * 0.26, 0.0, 0.0))
        mesh.add(box(0.08, 0.11, 0.10, shade(skin, 1.10), z0=0.32),
                 offset=(sign * 0.26, -0.03, 0.0))
        for finger in range(3):
            mesh.add(cone(0.018, 0.09, (234, 218, 210), segments=4, z0=0.22),
                     offset=(sign * 0.26, -0.08 + finger * 0.05, 0.0))
    # Head, long hair fall, horns and ember eyes.
    mesh.add(sphere(0.16, 0.15, 0.16, skin, segments=8, rings=4, z0=0.80))
    mesh.add(box(0.20, 0.24, 0.30, shade(accent, 0.80), z0=0.62),
             offset=(-0.14, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.045, 0.20, (222, 208, 190), segments=5, z0=0.92)
                 .rotated_z(sign * 0.42), offset=(sign * 0.09, 0.04, 0.0))
        mesh.add(box(0.040, 0.020, 0.018, (250, 190, 120), z0=0.85),
                 offset=(0.11, sign * 0.055, 0.0))
    # Bat wings: two membranes per side on an upright bone spar.
    for sign in (-1, 1):
        mesh.add(box(0.40, 0.04, 0.30, shade(accent, 1.08), z0=0.66),
                 offset=(sign * 0.30, 0.16, 0.0))
        mesh.add(box(0.30, 0.035, 0.22, shade(accent, 0.82), z0=0.50),
                 offset=(sign * 0.50, 0.18, 0.0))
        mesh.add(box(0.035, 0.045, 0.44, shade(accent, 1.24), z0=0.62),
                 offset=(sign * 0.36, 0.16, 0.0))
        mesh.add(cone(0.030, 0.14, shade(accent, 1.15), segments=4, z0=0.92)
                 .rotated_z(sign * 0.5), offset=(sign * 0.44, 0.16, 0.0))
    # Whip tail with a spade tip.
    for index in range(2):
        mesh.add(box(0.06, 0.06, 0.22, shade(accent, 0.96), z0=0.40 + index * 0.10)
                 .rotated_y(0.7), offset=(-0.04, 0.26 + index * 0.10, 0.0))
    mesh.add(octahedron(0.065, shade(accent, 0.82), z0=0.58),
             offset=(-0.06, 0.48, 0.0))
    return mesh


def _build_evil_eye(color: Color, accent: Color | None = None) -> Mesh:
    """Evil eye: a big bloodshot eyeball on a tentacled, fleshy base."""
    accent = accent or shade(color, 0.66)
    mesh = Mesh()
    # Tentacled base under the globe.
    mesh.add(sphere(0.44, 0.44, 0.20, shade(color, 0.80), segments=11, rings=4,
                    z0=0.02))
    for index in range(5):
        angle = math.tau * index / 5 + 0.4
        ox = math.cos(angle) * 0.40
        oy = math.sin(angle) * 0.40
        mesh.add(box(0.12, 0.12, 0.26, shade(accent, 0.92 + 0.05 * index), z0=0.02)
                 .rotated_z(angle), offset=(ox, oy, 0.0))
        mesh.add(cone(0.045, 0.16, shade(accent, 1.20), segments=4, z0=0.0),
                 offset=(ox * 1.18, oy * 1.18, 0.0))
    # Flesh rim and the white of the eye, both high enough to be seen
    # from the game camera.
    mesh.add(ring(0.42, 0.12, shade(color, 1.04), segments=12, z0=0.24))
    mesh.add(sphere(0.34, 0.34, 0.28, (240, 234, 222), segments=12, rings=5,
                    z0=0.26))
    # Dark veins crawling over the top of the white, laid flat on the dome.
    for index in range(7):
        angle = math.tau * index / 7
        mesh.add(box(0.22, 0.022, 0.018, (198, 66, 66), z0=0.72)
                 .rotated_z(angle), offset=(math.cos(angle) * 0.16,
                                            math.sin(angle) * 0.16, 0.0))
    # Iris and pupil as flat discs on the top-front of the globe, so the eye
    # stares up at the hero from the game's high camera.
    mesh.add(cylinder(0.150, 0.05, (178, 58, 150), segments=12, z0=0.75),
             offset=(0.12, 0.0, 0.0))
    mesh.add(cylinder(0.075, 0.04, (22, 8, 22), segments=9, z0=0.80),
             offset=(0.12, 0.0, 0.0))
    mesh.add(sphere(0.026, 0.026, 0.020, (250, 246, 250), segments=5, rings=3,
                    z0=0.84), offset=(0.16, 0.05, 0.0))
    # Fleshy lashes around the rim.
    for index in range(6):
        angle = math.tau * index / 6
        mesh.add(cone(0.045, 0.18, shade(color, 1.14), segments=4, z0=0.44),
                 offset=(math.cos(angle) * 0.40, math.sin(angle) * 0.40, 0.0))
    return mesh


def _build_scorpio(color: Color, accent: Color | None = None) -> Mesh:
    """Giant scorpion: plated segments, eight legs, two claws and a raised stinger."""
    accent = accent or shade(color, 0.66)
    mesh = Mesh()
    for index in range(3):
        mesh.add(sphere(0.26 - index * 0.03, 0.22 - index * 0.02, 0.16,
                        shade(color, 0.94 + index * 0.05), segments=8, rings=4,
                        z0=0.10), offset=(-0.30 + index * 0.18, 0.0, 0.0))
    mesh.add(box(0.26, 0.26, 0.14, shade(color, 1.16), z0=0.16),
             offset=(0.24, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.035, 0.030, 0.030, (30, 24, 20), segments=5, rings=3,
                        z0=0.26), offset=(0.34, sign * 0.07, 0.0))
    # Eight legs, two joints each, angled outward.
    for index in range(4):
        sign = -1 if index % 2 else 1
        ox = -0.28 + (index // 2) * 0.30
        angle = sign * (0.75 + 0.25 * (index // 2))
        mesh.add(box(0.30, 0.055, 0.055, shade(accent, 0.92), z0=0.14)
                 .rotated_z(angle), offset=(ox, sign * 0.26, 0.0))
        mesh.add(box(0.22, 0.045, 0.045, shade(accent, 0.80), z0=0.02)
                 .rotated_z(angle * 1.4), offset=(ox - 0.02, sign * 0.46, 0.0))
    # Pincers at the front.
    for sign in (-1, 1):
        mesh.add(box(0.24, 0.10, 0.09, shade(color, 0.92), z0=0.16),
                 offset=(0.38, sign * 0.22, 0.0))
        mesh.add(sphere(0.12, 0.10, 0.08, shade(color, 1.10), segments=7,
                        rings=3, z0=0.16), offset=(0.54, sign * 0.26, 0.0))
        mesh.add(wedge(0.20, 0.08, 0.05, shade(accent, 1.14), z0=0.18)
                 .rotated_z(sign * 0.35), offset=(0.64, sign * 0.31, 0.0))
        mesh.add(wedge(0.18, 0.07, 0.04, shade(accent, 1.0), z0=0.18)
                 .rotated_z(-sign * 0.35), offset=(0.64, sign * 0.20, 0.0))
    # Tail: four segments arching up and over, tipped with a venom sting.
    for index in range(4):
        fraction = (index + 1) / 4
        mesh.add(sphere(0.13 - index * 0.012, 0.12 - index * 0.010, 0.11,
                        shade(accent, 0.92 + index * 0.05), segments=7, rings=3,
                        z0=0.18), offset=(-0.34 - fraction * 0.34,
                                          0.0, 0.0))
        mesh.add(sphere(0.12 - index * 0.010, 0.11 - index * 0.010, 0.10,
                        shade(accent, 0.96), segments=6, rings=3,
                        z0=0.28 + fraction * 0.42),
                 offset=(-0.64 - fraction * 0.10, 0.0, 0.0))
    mesh.add(cone(0.075, 0.24, (214, 196, 150), segments=5, z0=0.66),
             offset=(-0.68, 0.0, 0.0))
    mesh.add(sphere(0.030, 0.030, 0.030, (140, 200, 120), segments=4, rings=2,
                    z0=0.86), offset=(-0.68, 0.0, 0.0))
    return mesh


def _build_ripper(color: Color, accent: Color | None = None) -> Mesh:
    """Ripper: a spiked demon lump with a tooth-ringed maw and stubby legs."""
    accent = accent or shade(color, 0.62)
    mesh = Mesh()
    mesh.add(sphere(0.44, 0.42, 0.34, color, segments=11, rings=5, z0=0.16))
    mesh.add(sphere(0.30, 0.26, 0.20, shade(color, 0.86), segments=9, rings=4,
                    z0=0.04))
    # Maw: dark pit ringed with fangs, facing forward.
    mesh.add(sphere(0.20, 0.20, 0.12, (28, 12, 26), segments=9, rings=4,
                    z0=0.24), offset=(0.36, 0.0, 0.0))
    for index in range(8):
        angle = math.tau * index / 8
        mesh.add(cone(0.028, 0.11, (232, 220, 198), segments=4, z0=0.26)
                 .rotated_y(-math.pi / 2), offset=(0.46,
                                                   math.cos(angle) * 0.17,
                                                   0.24 + math.sin(angle) * 0.15))
    # Spikes over the back.
    for index in range(6):
        angle = math.pi * index / 5
        mesh.add(cone(0.05, 0.24, shade(accent, 1.16), segments=4, z0=0.44),
                 offset=(-0.16 + math.cos(angle) * 0.30,
                         math.sin(angle) * 0.34, 0.0))
    # Four short legs with claws.
    for ox, oy in ((0.16, 0.26), (0.16, -0.26), (-0.16, 0.26), (-0.16, -0.26)):
        mesh.add(box(0.09, 0.09, 0.20, shade(accent, 0.9), z0=0.0),
                 offset=(ox, oy, 0.0))
        for claw in (-1, 1):
            mesh.add(cone(0.020, 0.07, (226, 212, 196), segments=4, z0=0.0),
                     offset=(ox + 0.05, oy + claw * 0.03, 0.0))
    # Two horns and a pair of small eyes.
    for sign in (-1, 1):
        mesh.add(cone(0.040, 0.18, shade(accent, 1.2), segments=4, z0=0.46)
                 .rotated_z(sign * 0.4), offset=(0.08, sign * 0.14, 0.0))
        mesh.add(sphere(0.030, 0.028, 0.028, (250, 200, 96), segments=5,
                        rings=3, z0=0.34), offset=(0.30, sign * 0.16, 0.0))
    return mesh


def _build_piranha(color: Color, accent: Color | None = None) -> Mesh:
    """Piranha: flat silver fish, high fins, red jaws and two rows of teeth."""
    accent = accent or shade(color, 0.70)
    mesh = Mesh()
    mesh.add(sphere(0.34, 0.20, 0.26, color, segments=10, rings=5, z0=0.20))
    mesh.add(sphere(0.20, 0.15, 0.17, shade(color, 1.14), segments=8, rings=4,
                    z0=0.22), offset=(0.22, 0.0, 0.0))
    # Forked tail fin.
    mesh.add(wedge(0.24, 0.20, 0.03, shade(accent, 1.05), z0=0.24)
             .rotated_y(-0.5), offset=(-0.46, 0.0, 0.0))
    mesh.add(wedge(0.22, 0.18, 0.03, shade(accent, 0.90), z0=0.20)
             .rotated_y(0.5), offset=(-0.46, 0.0, 0.0))
    # Dorsal and belly fins.
    mesh.add(wedge(0.30, 0.22, 0.03, shade(accent, 1.10), z0=0.44))
    mesh.add(wedge(0.22, 0.16, 0.03, shade(accent, 0.92), z0=0.06))
    for sign in (-1, 1):
        mesh.add(wedge(0.16, 0.20, 0.02, shade(accent, 1.0), z0=0.22)
                 .rotated_z(sign * 0.7), offset=(0.06, sign * 0.16, 0.0))
    # Jaws: a dark mouth, red gums and a row of needle teeth.
    mesh.add(box(0.20, 0.18, 0.10, (128, 34, 38), z0=0.20),
             offset=(0.34, 0.0, 0.0))
    for index in range(3):
        mesh.add(cone(0.018, 0.07, (238, 234, 220), segments=4, z0=0.20),
                 offset=(0.42, -0.06 + index * 0.06, 0.0))
        mesh.add(cone(0.018, 0.06, (238, 234, 220), segments=4, z0=0.30),
                 offset=(0.42, -0.06 + index * 0.06, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.042, 0.042, 0.042, (244, 226, 120), segments=5,
                        rings=3, z0=0.30), offset=(0.22, sign * 0.11, 0.0))
        mesh.add(sphere(0.020, 0.020, 0.020, (20, 18, 18), segments=4, rings=2,
                        z0=0.32), offset=(0.24, sign * 0.11, 0.0))
    return mesh


_BUILDERS = {
    "player": _build_player,
    "player_harcos": lambda c, a=None: _build_player_class(c, a, "harcos"),
    "player_koborlo": lambda c, a=None: _build_player_class(c, a, "koborlo"),
    "player_varazslo": lambda c, a=None: _build_player_class(c, a, "varazslo"),
    "player_zsivany": lambda c, a=None: _build_player_class(c, a, "zsivany"),
    "humanoid": _build_humanoid,
    "rat": _build_rat,
    "slime": _build_slime,
    "goo": _build_goo,
    "skeleton": _build_skeleton,
    "ghoul": _build_ghoul,
    "ghoul_warden": _build_ghoul,
    "ghoul_dwarf": _build_ghoul_dwarf,
    "goblin": _build_goblin,
    "zombie": _build_zombie,
    "cultist": _build_cultist,
    "evoker": _build_evoker,
    "abyss_mage": _build_abyss_mage,
    "bat": _build_bat,
    "golem": _build_golem,
    "spider": _build_spider,
    "crawler": _build_crawler,
    "gnoll": _build_gnoll,
    "crab": _build_crab,
    "necromancer": _build_necromancer,
    "elemental_fire": lambda c, a=None: _build_elemental(c, a, "fire"),
    "elemental_frost": lambda c, a=None: _build_elemental(c, a, "frost"),
    "elemental_shock": lambda c, a=None: _build_elemental(c, a, "shock"),
    "elemental_chaos": lambda c, a=None: _build_elemental(c, a, "chaos"),
    "succubus": _build_succubus,
    "evil_eye": _build_evil_eye,
    "scorpio": _build_scorpio,
    "ripper": _build_ripper,
    "piranha": _build_piranha,
    "wraith": _build_wraith,
    "demon": _build_demon,
    "blood_demon": lambda c, a=None: _build_demon((214, 52, 46), (92, 16, 22)),
    "hellhound": _build_hellhound,
    "spawn": _build_yog_spawn,
    "dwarf": _build_dwarf,
    "dwarf_guard": _build_dwarf,
    "dwarf_king": _build_dwarf_king,
    "pylon": _build_pylon,
    "dm300": _build_dm300,
    "dm100": _build_dm100,
    "dm200": _build_dm200,
    "dm201": _build_dm201,
    "tengu": _build_tengu,
    "yog": _build_yog,
    "fist_earth": lambda c, a=None: _build_fist((132, 104, 66)),
    "fist_fire": lambda c, a=None: _build_fist((176, 74, 32)),
    "fist_dark": lambda c, a=None: _build_fist((92, 66, 142)),
    "fist_hunger": lambda c, a=None: _build_fist((146, 50, 70)),
    "item": _build_item,
    "item_potion": _build_item_potion,
    "item_levitation": _build_item_levitation,
    "item_scroll": _build_item_scroll,
    "item_weapon": _build_item_weapon,
    "item_armor": _build_item_armor,
    "item_shield": _build_item_shield,
    "item_wand": _build_item_wand,
    "item_food": _build_item_food,
    "item_ring": _build_item_ring,
    # dedicated per-item meshes
    "item_bow": _build_item_bow,
    "item_cudgel": _build_item_cudgel,
    "item_crossbow": _build_item_crossbow,
    "item_light_crossbow": _build_item_light_crossbow,
    "item_heavy_crossbow": _build_item_heavy_crossbow,
    "item_sling_stone": _build_item_sling_stone,
    "item_round_shield": _build_item_round_shield,
    "item_greatshield": _build_item_greatshield,
    "item_cloth": _build_item_cloth,
    "item_studded": _build_item_studded,
    "item_scale": _build_item_scale,
    "item_strength_potion": _build_item_strength_potion,
    "item_knuckleduster": _build_item_knuckleduster,
    "item_pickaxe": _build_item_pickaxe,
    "item_stone_gauntlet": _build_item_stone_gauntlet,
    "item_epic_armor": _build_item_epic_armor,
    "item_epic_shield": _build_item_epic_shield,
    "item_robes": _build_item_robes,
    "item_leather": _build_item_leather,
    "item_chain": _build_item_chain,
    "item_plate": _build_item_plate,
    "item_buckler": _build_item_buckler,
    "item_kite": _build_item_kite,
    "item_small_shield": _build_item_small_shield,
    "item_medium_shield": _build_item_medium_shield,
    "item_large_shield": _build_item_large_shield,
    "item_hide": _build_item_hide,
    "item_splint": _build_item_splint,
    "item_full_plate": _build_item_full_plate,
    "item_heal_potion": _build_item_heal_potion,
    "item_greater_heal": _build_item_greater_heal,
    "item_antidote": _build_item_antidote,
    "item_holy_water": _build_item_holy_water,
    "item_ward_draught": _build_item_ward_draught,
    "item_healing_scroll": _build_item_healing_scroll,
    "item_upgrade_scroll": _build_item_upgrade_scroll,
    "item_ration": _build_item_ration,
    "item_bread": _build_item_bread,
    "item_meat": _build_item_meat,
    "item_fruit": _build_item_fruit,
    "item_ring_ward": _build_item_ring_ward,
    "entity_lod": _build_entity_lod,
    "chest": lambda c, a=None: _build_chest(False),
    "chest_open": lambda c, a=None: _build_chest(True),
    "chest_locked": _build_chest_locked,
    "mimic_chest": _build_mimic_chest,
    "mimic": _build_mimic,
    "well": _build_well,
    "shopkeeper": _build_shopkeeper,
    "throne": _build_throne,
    "skull_pillar": _build_skull_pillar,
    "pedestal": _build_pedestal,
    "hanging_skeleton": _build_hanging_skeleton,
    "torch_small": _build_torch_small,
    "item_floor_key": _build_item_floor_key,
    "item_diamond_key": _build_item_diamond_key,
    "item_ankh": _build_item_ankh,
    "green_backpack": _build_green_backpack,
    "crystal": _build_crystal,
    "barricade": _build_barricade,
    "stone_column": _build_stone_column,
    "dwarf_statue": _build_dwarf_statue,
    "bookshelf": _build_bookshelf,
    "bookshelf_burning": _build_bookshelf_burning,
    "item_small_heal": _build_item_small_heal,
    "item_lod": _build_item_lod,
    "bone_pile": _build_bone_pile,
    "stairs_up": _build_stairs_up,
    "stairs_down": _build_stairs_down,
    "corpse": _build_corpse,
    "torch": _build_torch,
    "stairs": _build_stairs,
    "door": _build_door,
    "door_open": _build_door_open,
    "door_double_left": _build_door_double_left,
    "door_double_right": _build_door_double_right,
    "door_open_double_left": _build_door_open_double_left,
    "door_open_double_right": _build_door_open_double_right,
    "wall": _build_wall,
    "pillar": _build_pillar,
}

# ---------------------------------------------------------------------------
# Every thrown weapon model comes from its sprite: each PNG/GIF in
# ``assets/weapons/thrown/`` is turned into a voxel relief whose front view
# *is* the sprite.  Melee weapons and the compact icons override that with
# hand-built geometry.  The assets ship with the game; if one is ever missing
# the generic weapon silhouette stands in for it.
# ---------------------------------------------------------------------------
from game.render3d.sprite_meshes import (  # noqa: E402
    FLAT_WEAPONS, SPRITE_WEAPONS, grip_height, mesh_from_sprite, sprite_height)


def _sprite_weapon(relative: str, height: float, flat: bool = False):
    """Builder that draws one weapon from its own sprite."""
    def builder(color: Color, accent: Color | None = None) -> Mesh:
        mesh = mesh_from_sprite(relative, height, flat)
        if mesh is None:
            # Never silent: the generic silhouette is a visible bug (every
            # thrown weapon would look like the same sword).
            print(f"[model] hiányzó sprite: {relative} -> általános fegyvermodell",
                  file=sys.stderr)
            return _build_item_weapon(color, accent)
        return mesh
    return builder


def generic_item_mesh(color: Color = (190, 186, 176)) -> Mesh:
    """The stand-in a sprite relief falls back to when its picture is missing."""
    return _build_item_weapon(tuple(color))


# ---------------------------------------------------------------------------
# Model-choice rule
# ---------------------------------------------------------------------------
# Melee weapons keep hand geometry: a dagger, a sword, an axe and a staff are
# seen in the hand all run long, so they need real volume at the length in
# ``sprite_height``.  The hurled family is the opposite case: it is seen for a
# second in flight and must match its sprite exactly, so every thrown weapon is
# built by the relief path below from its own picture.
#
# The haftless hurled objects (a shuriken, a stone, a force cube, a bolas and a
# boomerang) are also laid flat instead of stood on a pommel they do not have:
# their picture is the top face, the way they rest on the floor and in the palm.
#
# Adding a hand-built weapon means adding its key to one of the groups and
# its builder to the dict.
BLADE_MODELS = (
    "dagger", "poisoned_dagger", "dirk", "sai", "assassins_blade",
    "worn_shortsword", "shortsword", "sword", "bastard_sword", "longsword",
    "broadsword", "greatsword", "scimitar", "rapier", "katana", "runic_blade",
    "hand_axe", "battle_axe", "greataxe",
)
HAFTED_MODELS = ("mace", "flail", "club", "morning_star")
BOW_MODELS = ("shortbow", "longbow", "composite_longbow", "sling")
POLE_MODELS = ("mage_staff", "spear", "quarterstaff", "sickle", "whip",
               "war_hammer", "glaive", "war_scythe")
COMPACT_HAND_MODELS = ("knuckleduster", "stone_gauntlet", "crossbow",
                       "light_crossbow", "heavy_crossbow", "pickaxe")
THROWN_MODELS = tuple(THROWN_WEAPONS)
_CRAFTED_WEAPONS = {
    **_BLADE_BUILDERS,
    **_AXE_BUILDERS,
    **_THROWN_BUILDERS,
    "mace": _build_item_mace,
    "flail": _build_item_flail,
    "club": _build_item_club,
    "morning_star": _build_item_morning_star,
    "shortbow": _build_item_shortbow,
    "longbow": _build_item_longbow,
    "composite_longbow": _build_item_composite_longbow,
    "sling": _build_item_sling,
    "mage_staff": _build_item_mage_staff,
    "spear": _build_item_spear,
    "quarterstaff": _build_item_quarterstaff,
    "sickle": _build_item_sickle,
    "whip": _build_item_whip,
    "war_hammer": _build_item_war_hammer,
    "glaive": _build_item_glaive,
    "war_scythe": _build_item_war_scythe,
    "knuckleduster": _build_item_knuckleduster,
    "stone_gauntlet": _build_item_stone_gauntlet,
    "crossbow": _build_item_crossbow,
    "light_crossbow": _build_item_light_crossbow,
    "heavy_crossbow": _build_item_heavy_crossbow,
    "pickaxe": _build_item_pickaxe,
}

# Reliefs are the sprite weapons that are not hand-built: today that is the
# whole thrown family.  Deriving one set from the other subtraction keeps a key
# from being both at once.
RELIEF_WEAPONS = frozenset(SPRITE_WEAPONS) - frozenset(_CRAFTED_WEAPONS)
for _sprite_key in sorted(RELIEF_WEAPONS):
    _BUILDERS[f"item_{_sprite_key}"] = _sprite_weapon(
        SPRITE_WEAPONS[_sprite_key], sprite_height(_sprite_key),
        _sprite_key in FLAT_WEAPONS)
for _crafted_key, _crafted_builder in _CRAFTED_WEAPONS.items():
    _BUILDERS[f"item_{_crafted_key}"] = _crafted_builder

# Every potion without a bespoke silhouette shares the classic flask, tinted by
# its own liquid colour.  Before this, unknown keys fell through to the
# humanoid fallback, which made a potion look like a person.
for _potion_key in (
    "experience", "frost", "haste", "invisibility", "liquid_flame",
    "mind_vision", "paralytic_gas", "purity", "toxic_gas", "corrosive_gas",
    "might",
):
    _BUILDERS.setdefault(f"item_{_potion_key}", _build_item_potion)

# One rune-carved mesh per scroll type (the model cache keys on the sprite name).
for _scroll_key, _scroll_rune in SCROLL_RUNES.items():
    _BUILDERS[f"item_scroll_{_scroll_key}"] = _build_item_scroll_rune(_scroll_rune)

# Every trap gets its own recognisable floor model.
from game.render3d.trap_models import TRAP_BUILDERS  # noqa: E402

for _trap_key, _trap_builder in TRAP_BUILDERS.items():
    _BUILDERS[f"trap_{_trap_key}"] = _trap_builder

_MODEL_CACHE: dict[tuple[str, Color, Color | None], Mesh] = {}


def has_model(sprite: str) -> bool:
    """True when ``sprite`` has its own builder instead of the fallback."""
    return sprite in _BUILDERS


def build_model(sprite: str, color: Color = (180, 160, 130),
                accent: Color | None = None) -> Mesh:
    """Return a cached mesh for a sprite name (never None)."""
    key = (sprite, tuple(color), tuple(accent) if accent else None)  # type: ignore[arg-type]
    cached = _MODEL_CACHE.get(key)  # type: ignore[arg-type]
    if cached is not None:
        return cached
    builder = _BUILDERS.get(sprite, _build_humanoid)
    try:
        mesh = builder(tuple(color), accent)  # type: ignore[arg-type]
    except TypeError:  # pragma: no cover - defensive, builders accept two args
        mesh = _build_humanoid(tuple(color))  # type: ignore[arg-type]
    if not isinstance(mesh, Mesh):
        mesh = _build_humanoid(tuple(color))  # type: ignore[arg-type]
    _MODEL_CACHE[key] = mesh  # type: ignore[index]
    return mesh


def model_for_entity(entity) -> tuple[Mesh, float]:
    """Return the mesh and a world scale for an entity."""
    sprite = getattr(entity, "sprite", "humanoid")
    color = getattr(entity, "color", (180, 160, 130))
    accent = getattr(entity, "accent_color", None)
    if getattr(entity, "is_player", False):
        mesh = build_player_geared(sprite, color, accent,
                                   getattr(entity, "armor_key", None),
                                   getattr(entity, "active_shield_key", None))
    else:
        mesh = build_model(sprite, color, accent)
    scale = max(0.55, min(4.5, getattr(entity, "radius", 11) / 11.0))
    if sprite == "goo":
        # A fixed, modest size: the wide hitbox (radius 30 px) and the visible
        # body have to agree, so the blob is ~2 tiles across, not four.  The
        # pump-up charge swells it by up to a third on top of that.
        scale = 1.60 * (1.0 + 0.35 * float(getattr(entity, "pump_charge", 0.0) or 0.0))
    elif sprite == "yog":
        scale *= 1.05
    elif sprite in ("fist_earth", "fist_fire", "fist_dark", "fist_hunger"):
        scale *= 1.35
    elif sprite == "slime":
        scale *= 0.9
    return mesh, scale


def light_anchor(entity) -> tuple[float, float, float]:
    """A point around which the renderer places an entity's glow."""
    return (entity.x / 32.0, entity.y / 32.0, 0.9)


# ---------------------------------------------------------------------------
# Articulated hero rig
# ---------------------------------------------------------------------------
# The hero is not one frozen block: torso, head, both arms and both legs are
# separate meshes.  Arms and legs are built around their own shoulder/hip
# pivot at the origin, so the renderer can swing them for walking, running and
# attacks.  The weapon is a separate mesh anchored to the right hand, which
# means it inherits exactly the same swing as the arm that holds it.

_PARTS_CACHE: dict[tuple, dict[str, tuple[Mesh, tuple[float, float, float]]]] = {}
_HAND_CACHE: dict[tuple[str, Color], Mesh] = {}


# Palm height on each weapon's own haft (model units, before the 0.62 rig
# scale).  Swords are gripped just above the guard; polearms and hafts lower.
# Sprite reliefs measure it from the pommel end of their own art; hand-built
# weapons carry the grip their own geometry was laid out around.
_GRIP_HEIGHTS = {
    "cudgel": 0.110, "wand": 0.100,
    "mace": 0.080, "flail": 0.110,
    "club": 0.075, "morning_star": 0.075, "sling": 0.055,
    "mage_staff": 0.200, "spear": 0.300, "quarterstaff": 0.320,
    "sickle": 0.090, "whip": 0.100, "war_hammer": 0.140,
    "glaive": 0.320, "war_scythe": 0.300,
}
_GRIP_HEIGHTS.update({key: _blade_grip(spec)
                      for key, spec in _BLADE_SPECS.items()})
_GRIP_HEIGHTS.update({key: spec["grip"]
                      for key, spec in _AXE_SPECS.items()})
# Thrown weapons measure the palm from their own pommel end: a knife is held
# just above its ring, a spear a hand's width up the shaft.
_GRIP_HEIGHTS.update({
    "dart": 0.030, "incendiary_dart": 0.030, "curare_dart": 0.030,
    "tipped_dart": 0.030, "throwing_knife": 0.034, "kunai": 0.040,
    "fishing_spear": 0.220, "throwing_spear": 0.220, "javelin": 0.220,
    "trident": 0.240, "throwing_club": 0.075, "throwing_hammer": 0.085,
})


def _hero_head(kind: str) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.085, 0.085, 0.075, shade(SKIN, 0.85), z0=0.855))
    mesh.add(sphere(0.145, 0.138, 0.128, SKIN, segments=8, rings=4, z0=0.90))
    for sign in (-1, 1):
        mesh.add(box(0.030, 0.012, 0.016, (36, 30, 26), z0=0.995),
                 offset=(sign * 0.052, -0.128, 0.0))
    mesh.add(box(0.045, 0.022, 0.018, (150, 112, 84), z0=0.965),
             offset=(0.0, -0.132, 0.0))
    if kind == "varazslo":
        mesh.add(cone(0.30, 0.42, (52, 44, 84), segments=10, z0=1.02))
        mesh.add(box(0.62, 0.62, 0.035, (44, 38, 72), z0=1.02))
        mesh.add(sphere(0.032, 0.020, 0.032, (236, 208, 140), segments=5,
                        rings=3, z0=1.06), offset=(0.0, -0.14, 0.0))
    elif kind == "koborlo":
        mesh.add(cone(0.19, 0.24, (58, 76, 46), segments=8, z0=1.00))
        mesh.add(box(0.34, 0.30, 0.03, (72, 92, 56), z0=1.01))
    elif kind == "zsivany":
        mesh.add(box(0.32, 0.20, 0.055, (40, 36, 32), z0=1.00),
                 offset=(0.0, 0.05, 0.0))
        mesh.add(box(0.24, 0.055, 0.045, (60, 54, 46), z0=0.955),
                 offset=(0.0, -0.13, 0.0))
    else:  # harcos
        mesh.add(sphere(0.165, 0.155, 0.115, METAL, segments=8, rings=4,
                        z0=1.00))
        mesh.add(box(0.26, 0.09, 0.05, shade(METAL, 1.14), z0=0.97),
                 offset=(0.0, 0.13, 0.0))
        mesh.add(box(0.035, 0.16, 0.11, (146, 46, 38), z0=1.06),
                 offset=(0.0, 0.0, 0.0))
    return mesh


def _hero_arm(sign: int, color: Color, accent: Color) -> Mesh:
    mesh = Mesh()
    mesh.add(sphere(0.075, 0.075, 0.065, shade(accent, 1.08), segments=6,
                    rings=3, z0=-0.06))
    mesh.add(box(0.095, 0.11, 0.34, shade(color, 0.92), z0=-0.36))
    mesh.add(box(0.082, 0.095, 0.10, SKIN, z0=-0.44))
    mesh.add(sphere(0.055, 0.050, 0.050, SKIN, segments=6, rings=3, z0=-0.47))
    return mesh


def _hero_leg(sign: int, color: Color, accent: Color) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.115, 0.135, 0.40, shade(accent, 0.82), z0=-0.40))
    mesh.add(box(0.125, 0.155, 0.09, (58, 46, 34), z0=-0.45))
    mesh.add(box(0.10, 0.04, 0.05, shade(accent, 0.70), z0=-0.30),
             offset=(0.0, -0.02, 0.0))
    return mesh


def _hero_torso(kind: str, color: Color, accent: Color,
                armor_key: str | None) -> Mesh:
    mesh = Mesh()
    mesh.add(box(0.36, 0.22, 0.32, color, z0=0.46))
    mesh.add(box(0.42, 0.26, 0.12, accent, z0=0.40))
    mesh.add(box(0.28, 0.19, 0.06, shade(color, 0.82), z0=0.78))
    # Cloth / cloak skirt hanging over the hips.
    mesh.add(cone(0.30, 0.30, shade(accent, 0.94), segments=10, z0=0.26))
    if kind == "varazslo":
        mesh.add(cone(0.34, 0.64, accent, segments=12, z0=0.14))
        mesh.add(box(0.05, 0.02, 0.42, GOLD, z0=0.44),
                 offset=(0.0, -0.115, 0.0))
    elif kind == "koborlo":
        mesh.add(box(0.10, 0.14, 0.30, WOOD, z0=0.44),
                 offset=(-0.04, 0.20, 0.0))
        mesh.add(box(0.045, 0.045, 0.78, shade(WOOD, 1.2), z0=0.28),
                 offset=(0.0, 0.26, 0.0))
        mesh.add(box(0.15, 0.09, 0.24, shade(accent, 0.82), z0=0.48),
                 offset=(-0.25, -0.14, 0.0))
    elif kind == "zsivany":
        for index in range(3):
            mesh.add(box(0.045, 0.03, 0.30, (58, 54, 46), z0=0.48),
                     offset=(-0.16 + index * 0.10, -0.125, 0.0))
    else:
        mesh.add(box(0.05, 0.30, 0.40, shade(accent, 0.78), z0=0.46),
                 offset=(-0.27, 0.06, 0.0))
    builder = _armor_builder(armor_key)
    if builder is not None:
        mesh.add(builder())
    return mesh


def build_player_parts(sprite: str, color: Color, accent: Color | None = None,
                       armor_key: str | None = None,
                       shield_key: str | None = None) -> dict[str, tuple[Mesh, tuple[float, float, float]]]:
    """Return the hero's rig: named meshes plus their body-space attachment."""
    key = (sprite, tuple(color), tuple(accent) if accent else None,
           armor_key, shield_key)
    cached = _PARTS_CACHE.get(key)
    if cached is not None:
        return cached
    kind = sprite[7:] if sprite.startswith("player_") else "harcos"
    accent = accent or (66, 72, 100)
    parts: dict[str, tuple[Mesh, tuple[float, float, float]]] = {}
    parts["torso"] = (_hero_torso(kind, color, accent, armor_key), (0.0, 0.0, 0.0))
    parts["head"] = (_hero_head(kind), (0.0, 0.0, 0.0))
    parts["arm_l"] = (_hero_arm(-1, color, accent), (-0.235, -0.01, 0.84))
    parts["arm_r"] = (_hero_arm(1, color, accent), (0.235, -0.01, 0.84))
    parts["leg_l"] = (_hero_leg(-1, color, accent), (-0.115, 0.0, 0.46))
    parts["leg_r"] = (_hero_leg(1, color, accent), (0.115, 0.0, 0.46))
    shield = _shield_overlay(shield_key)
    if shield is not None:
        # The shield rides the left forearm: convert its body-space overlay
        # into the left arm's local space so it swings with that arm.
        local = shield.translated((0.235, 0.0, -0.84))
        arm = parts["arm_l"][0]
        arm.add(local)
    _PARTS_CACHE[key] = parts
    return parts


def build_weapon_in_hand(weapon_key: str, color: Color) -> Mesh:
    """Return the hero's weapon mesh in grip space (origin = the palm).

    Ground models are built standing on z = 0 with the haft rising from the
    floor.  A hand does not hold a weapon by its pommel: the mesh is shifted
    down by the point on the haft the palm closes around, then tilted a few
    degrees outward so the blade clears the forearm during a swing.
    """
    key = (str(weapon_key), tuple(color))
    cached = _HAND_CACHE.get(key)
    if cached is not None:
        return cached
    stem, _upgrade = split_upgrade(str(weapon_key))
    if stem in ("bow", "shortbow", "longbow", "composite_longbow"):
        # Every bow is grip-centred, so it needs no pommel offset.
        bow = (_bow_mesh() if stem == "bow"
               else _bow_mesh(**_BOW_SPECS[stem]))
        mesh = bow.scaled(0.62).translated((0.0, 0.0, -0.05))
    else:
        builder = _BUILDERS.get(item_visual(weapon_key))
        mesh = builder(tuple(color), None) if builder is not None else \
            _build_item_weapon(tuple(color))
        mesh = mesh.scaled(0.62)
        if stem in FLAT_WEAPONS:
            # A rock, a star or a boomerang has no pommel to close around: the
            # palm takes it under its middle, and it keeps the flat pose it
            # was drawn and thrown in instead of being stood up like a blade.
            mesh = mesh.translated((0.0, 0.0, -0.02))
            mesh = mesh.rotated_x(math.radians(-16.0))
            mesh = mesh.rotated_y(0.35)
            mesh = mesh.translated((0.03, -0.02, 0.03))
        else:
            # Where the palm closes on the haft, in the model's own units.
            # Relief models measure it from the sprite itself (the pommel end
            # of the art); hand-built models carry the grip their geometry was
            # laid out around.
            sprite_grip = (grip_height(sprite_height(stem))
                           if stem in RELIEF_WEAPONS else None)
            grip = sprite_grip if sprite_grip is not None else \
                _GRIP_HEIGHTS.get(stem, 0.075)
            mesh = mesh.translated((0.0, 0.0, -grip * 0.62))
            # The blade stands a little over 70 degrees above the floor and
            # leans forward (toward the rig's -Y) in a ready stance, not back
            # across the shoulder.  The rotation happens around the grip
            # origin, so the haft stays exactly in the palm instead of
            # floating near the forearm.
            mesh = mesh.rotated_x(math.radians(20.0))
            mesh = mesh.rotated_y(0.12)
            mesh = mesh.translated((0.032, -0.018, 0.0))
    _HAND_CACHE[key] = mesh
    return mesh


__all__ = ["build_model", "has_model", "build_player_geared", "build_player_parts",
           "build_weapon_in_hand", "build_tall_grass", "model_for_entity",
           "light_anchor", "BLADE_MODELS", "BOW_MODELS", "COMPACT_HAND_MODELS",
           "HAFTED_MODELS", "POLE_MODELS", "RELIEF_WEAPONS", "THROWN_MODELS",
           "SKIN", "BONE",
           "METAL", "WOOD", "GOLD", "EYE"]
