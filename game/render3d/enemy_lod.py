"""Render-only medium detail meshes for upgraded creatures.

The previous low-poly game models are retained here so recognizable shapes
remain visible between the near mesh and the existing far fallback.
"""
from __future__ import annotations

import math
from functools import lru_cache
from game.render3d.geometry import Color, Face, Mesh, box, cone, cylinder, octahedron, ring, shade, sphere, wedge
from game.render3d.mob_models import MOB_BUILDERS, build_far
from game.render3d.models import (GOLD, METAL, WOOD)  # noqa: E402,F401









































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

    # Neck, hyena cranium, long muzzle, black nose, ears and black eyes.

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

        mesh.add(sphere(0.032, 0.028, 0.028, (16, 13, 14), segments=5,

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

_BUILDERS = {
    "crystal": _build_crystal,
    "gnoll": _build_gnoll,
    "shopkeeper": _build_shopkeeper,
    "mimic": _build_mimic,
}
# Align the older forward axes with the upgraded +Y versions.
_TURN_POS_X = frozenset(('gnoll', 'rat', 'crawler', 'spider', 'hellhound', 'piranha',
                         'scorpio', 'ripper', 'crab', 'spawn'))
_TURN_NEG_Y = frozenset(('demon', 'blood_demon', 'cultist', 'evoker', 'shopkeeper', 'skeleton'))
LOD_NEAR_PX = 128.0
LOD_FAR_PX = 60.0
LOD_SKIP_PX = 10.0
#: A king is always worth his full model.
_ALWAYS_FULL = frozenset(("dwarf_king",))


def select_enemy_mesh(sprite, color, accent, full, pixel_height):
    """Pick a render mesh; the editor and near view keep the full model."""
    if pixel_height < LOD_FAR_PX:
        from game.render3d.models import build_model
        return build_model('entity_lod', color, accent)
    if pixel_height >= LOD_NEAR_PX or sprite in _ALWAYS_FULL or (sprite not in _BUILDERS and sprite not in MOB_BUILDERS):
        return full
    if _has_editor_override(sprite, full):
        return full
    return _medium(sprite, tuple(color), tuple(accent) if accent else None, full)


@lru_cache(maxsize=256)
def _has_editor_override(sprite, full):
    # Key by the full mesh too: the editor creates a fresh full mesh on reload.
    from game.render3d.overrides import load_overrides
    return bool(load_overrides().get(sprite))


@lru_cache(maxsize=256)
def _medium(sprite, color, accent, full):
    if sprite in MOB_BUILDERS:
        return build_far(sprite, color, accent)     # keeps its joints
    mesh = _BUILDERS[sprite](color, accent)
    if len(mesh.faces) >= 0.85 * len(full.faces):
        return full  # Not enough savings to justify the change in appearance.
    if sprite in _TURN_POS_X:
        mesh = mesh.rotated_z(math.pi / 2)
    elif sprite in _TURN_NEG_Y:
        mesh = mesh.rotated_z(math.pi)
    # Match the height and foot level; do not stretch the silhouette sideways.
    z0, z1 = _z_range(mesh)
    target0, target1 = _z_range(full)
    if z1 > z0:
        factor = (target1 - target0) / (z1 - z0)
        mesh = mesh.scaled(factor).translated((0.0, 0.0, target0 - z0 * factor))
    return mesh


def _z_range(mesh):
    return min(v[2] for v in mesh.vertices), max(v[2] for v in mesh.vertices)
