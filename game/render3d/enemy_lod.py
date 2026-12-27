"""Render-only medium detail meshes for upgraded creatures.

The previous low-poly game models are retained here so recognizable shapes
remain visible between the near mesh and the existing far fallback.
"""
from __future__ import annotations

import math
from functools import lru_cache
from game.render3d.geometry import Color, Face, Mesh, box, cone, cylinder, octahedron, ring, shade, sphere, wedge
from game.render3d.models import GOLD, METAL, WOOD, _humanoid, _soft_box

def _build_ghoul_dwarf(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _build_dwarf(color, accent or shade(color, 0.6))
    for sign in (-1, 1):
        mesh.add(box(0.08, 0.08, 0.30, (204, 190, 158), z0=0.42),
                 offset=(sign * 0.28, 0.16, 0.0))
    mesh.add(sphere(0.05, 0.05, 0.05, (190, 40, 40), segments=5, rings=3,
                    z0=0.86), offset=(0.0, 0.14, 0.0))
    return mesh


def _build_rat(color: Color, accent: Color | None = None) -> Mesh:
    from game.render3d.rat_tail_low import VERTICES, FACES, COLORS
    mesh = Mesh()
    # The same two body parts, with additional low-poly facets.
    mesh.add(sphere(0.34, 0.22, 0.16, color, segments=10, rings=5, z0=0.12))
    mesh.add(sphere(0.16, 0.14, 0.13, shade(color, 1.1), segments=10, rings=4, z0=0.17),
             offset=(0.36, -0.02, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.07, 0.13, shade(color, 1.15), segments=7, z0=0.34),
                 offset=(0.32, sign * 0.10, 0.0))
        # Extend the original legs into the torso instead of leaving a gap.
        mesh.add(sphere(0.035, 0.035, 0.10, shade(color, 0.8), segments=5,
                        rings=3, z0=0.0), offset=(0.20 * sign, 0.12, 0.0))
    # Baked from the original tail with a local spine bend; one editor part.
    tail = Mesh(list(VERTICES), [Face(tuple(row[:3]), COLORS[row[3]]) for row in FACES])
    mesh.add(tail, offset=(-0.42, 0.0, 0.0))
    mesh.add(sphere(0.025, 0.025, 0.025, (20, 20, 20), segments=5, rings=3,
                    z0=0.285).translated((-0.04, -0.08, 0.0)), offset=(0.44, -0.06, 0.0))
    # Mirror the existing feet and eye only after the old parts, keeping IDs.
    for idx in (3, 5):
        part = mesh.parts[idx]
        mesh.add(part.mesh, offset=(part.offset[0], -part.offset[1], part.offset[2]))
    mesh.add(sphere(0.025, 0.025, 0.025, (20, 20, 20), segments=5, rings=3,
                    z0=0.285), offset=(0.40, 0.10, 0.0))
    # A short muzzle, overlapping the head, gives the rat a pointed face.
    mesh.add(sphere(0.08, 0.075, 0.06, shade(color, 1.06), segments=8, rings=4,
                    z0=0.20), offset=(0.47, -0.02, 0.0))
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


def _build_succubus_low(color: Color, accent: Color | None = None) -> Mesh:
    """Medium-detail succubus: same blue hair, dark dress and pale limbs with
    far fewer sides and rows than the full model."""
    from game.render3d.detail_kit import loft, panel, tube
    skin = (177, 172, 174)
    cloth = (32, 30, 37)
    hem = (57, 50, 67)
    blue = (49, 86, 184)
    cobalt = (69, 115, 219)
    mesh = Mesh()

    def add(part):
        mesh.add(part.rotated_z(math.pi))

    for side in (-1, 1):
        x = .099 * side
        add(loft([(.03, .055, .060, x, .015),
                  (.103, .052, .055, x, .013)], cloth, sides=5))
        add(tube([(x, .006, .144), (x + side * .003, .016, .26),
                  (side * .093, -.012, .414)], [.043, .054, .059], skin, sides=5))
    add(loft([(.408, .194, .147, 0, -.004),
              (.475, .176, .142, 0, -.023),
              (.563, .139, .105, 0, -.008)], cloth, sides=8,
             tones=(1.28, .95)))
    add(loft([(.548, .132, .099, 0, -.006), (.684, .133, .110),
              (.846, .167, .106), (.958, .060, .049, 0, -.016),
              (1.018, .051, .044, 0, -.010)], skin, sides=8,
             tones=(1.0, 1.0, 1.05, 1.0)))
    add(loft([(.684, .136, .112), (.846, .170, .108)], cloth, sides=8))
    for side in (-1, 1):
        sh = (side * .168, -.016, .899)
        el = (side * .222, -.010, .714)
        wr = (side * .229, .022, .549)
        add(tube([sh, el, wr], [.055, .033, .025], skin, sides=5))
        add(tube([(side * .229, .019, .574), wr], [.031, .028], hem, sides=5))
    add(loft([(.998, .043, .045, 0, .017), (1.081, .109, .101, 0, .003),
              (1.183, .122, .111, 0, -.002), (1.263, .048, .056, 0, -.019)],
             skin, sides=8))
    add(loft([(1.194, .132, .122, 0, -.010),
              (1.285, .136, .116, -.008, -.019),
              (1.340, .034, .046, -.026, -.022)], blue, sides=8,
             tones=(.98, 1.1), cap_bottom=False))
    add(panel([(-.133, .075, 1.266), (-.077, .123, 1.299),
               (.014, .138, 1.282), (.075, .126, 1.261),
               (.130, .101, 1.224), (.112, .131, 1.174),
               (.049, .148, 1.162), (-.054, .130, 1.203)],
              blue, thickness=.012))
    add(panel([(-.116, .122, 1.257), (-.071, .137, 1.282),
               (.009, .146, 1.262), (.065, .151, 1.227),
               (.112, .131, 1.174), (.007, .155, 1.230)], cobalt))
    for side in (-1, 1):
        add(panel([(side * .026, .115, 1.119), (side * .044, .120, 1.135),
                   (side * .079, .099, 1.139), (side * .065, .109, 1.117)],
                  (255, 255, 255)))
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
        mesh.add(_soft_box(0.34, 0.10, 0.05, shade(bone, 0.86),
                           z0=0.50 + index * 0.14, bevel=0.012))
    mesh.add(sphere(0.15, 0.14, 0.14, bone, segments=8, rings=4, z0=0.94))
    for sign in (-1, 1):
        mesh.add(sphere(0.035, 0.03, 0.03, (20, 20, 20), segments=5, rings=3,
                        z0=0.99), offset=(sign * 0.06, -0.13, 0.0))
    mesh.add(box(0.035, 0.035, 0.60, shade(METAL, 0.8)), offset=(0.31, 0.0, 0.55))
    # New parts append after the original editor IDs: hips, collar, feet,
    # jaw and the hand reaching the existing blade.
    mesh.add(_soft_box(0.34, 0.12, 0.09, shade(bone, 0.94), z0=0.40, bevel=0.015))
    mesh.add(_soft_box(0.54, 0.09, 0.065, shade(bone, 0.94), z0=0.83, bevel=0.015))
    for sign in (-1, 1):
        mesh.add(box(0.10, 0.16, 0.055, bone, z0=0.0),
                 offset=(sign * 0.13, -0.035, 0.0))
    mesh.add(box(0.16, 0.11, 0.06, shade(bone, 0.85), z0=0.95),
             offset=(0.0, -0.065, 0.0))
    mesh.add(box(0.12, 0.08, 0.08, bone, z0=0.51),
             offset=(0.275, 0.0, 0.0))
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
    from game.render3d.bat_wing_coarse import LEFT, RIGHT, FACES
    mesh = Mesh()
    mesh.add(sphere(0.16, 0.12, 0.12, color, segments=8, rings=5, z0=0.30))
    for vertices, ox, factor in ((LEFT, -0.42, 0.82), (RIGHT, 0.42, 0.72)):
        # The locally bent original wing remains one editable part and keeps
        # its original per-face shades for all color variants.
        original = wedge(0.70, 0.30, 0.02, shade(color, factor), z0=0.36)
        wing = Mesh(list(vertices), [Face(tuple(row[:3]), original.faces[row[3]].color)
                                     for row in FACES])
        mesh.add(wing, offset=(ox, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(cone(0.035, 0.09, shade(color, 1.2), segments=5, z0=0.49),
                 offset=(sign * 0.07, 0.0, 0.0))
    for sign in (-1, 1):
        mesh.add(sphere(0.018, 0.018, 0.018, shade(color, 0.35), segments=4,
                        rings=2, z0=0.42), offset=(sign * 0.06, 0.112, 0.0))
    return mesh


def _build_golem(color: Color, accent: Color | None = None) -> Mesh:
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(_soft_box(0.18, 0.22, 0.38, shade(color, 0.75), z0=0.0, bevel=0.025),
                 offset=(sign * 0.18, 0.0, 0.0))
        mesh.add(_soft_box(0.20, 0.22, 0.62, shade(color, 0.88), z0=0.40, bevel=0.025),
                 offset=(sign * 0.38, 0.0, 0.0))
    mesh.add(_soft_box(0.62, 0.36, 0.67, color, z0=0.36, bevel=0.045))
    mesh.add(_soft_box(0.30, 0.24, 0.24, shade(color, 1.18), z0=1.02, bevel=0.035))
    mesh.add(sphere(0.045, 0.04, 0.04, (240, 190, 90), segments=5, rings=3,
                    z0=1.14), offset=(-0.07, 0.14, 0.0))
    mesh.add(sphere(0.045, 0.04, 0.04, (240, 190, 90), segments=5, rings=3,
                    z0=1.14), offset=(0.07, 0.14, 0.0))
    # Stone shoulders and fists stay individually editable.
    for sign in (-1, 1):
        mesh.add(box(0.25, 0.29, 0.16, shade(color, 0.96), z0=0.87),
                 offset=(sign * 0.35, 0.0, 0.0))
        mesh.add(box(0.23, 0.25, 0.15, shade(color, 0.80), z0=0.37),
                 offset=(sign * 0.38, 0.0, 0.0))
    mesh.add(box(0.42, 0.035, 0.22, shade(color, 0.91), z0=0.68),
             offset=(0.0, 0.178, 0.0))
    mesh.add(box(0.36, 0.035, 0.15, shade(color, 1.04), z0=0.49),
             offset=(0.0, 0.178, 0.0))
    return mesh


def _build_spider(color: Color, accent: Color | None = None) -> Mesh:
    from game.render3d.spider_leg_data import UPPER, LOWER
    mesh = Mesh()
    mesh.add(sphere(0.34, 0.30, 0.20, color, segments=10, rings=5, z0=0.12))
    mesh.add(sphere(0.15, 0.12, 0.11, shade(color, 1.1), segments=8, rings=4,
                    z0=0.20), offset=(0.32, 0.0, 0.0))
    leg = box(0.42, 0.045, 0.045, shade(color, 0.7), z0=0.20)
    for index in range(8):
        # Reposed original leg, same editor part ID and zero origin.
        mesh.add(Mesh(list(UPPER[index]), list(leg.faces)))
    for index, dx in enumerate((-0.07, 0.02, 0.10)):
        y = (-0.065, 0.0, 0.065)[index]
        x = 0.465 if index == 1 else 0.445
        eye = sphere(0.025, 0.02, 0.02, (200, 220, 240), segments=5, rings=3,
                     z0=0.30).translated((x - 0.40, y - dx * 0.2, 0.0))
        mesh.add(eye, offset=(0.40, dx * 0.2, 0.0))
    # Lower segments append after the old parts and overlap their knees.
    for index in range(8):
        mesh.add(Mesh(list(LOWER[index]), list(leg.faces)))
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


def _build_crab(color: Color, accent: Color | None = None) -> Mesh:
    """Armoured crab: tall domed shell, eight legs, two pincers, eyestalks."""
    accent = accent or shade(color, 0.62)
    mesh = Mesh()
    # Body and a second, smaller dome for the shell ridge.
    mesh.add(sphere(0.36, 0.33, 0.26, color, segments=12, rings=6, z0=0.12))
    mesh.add(sphere(0.23, 0.20, 0.12, shade(color, 1.22), segments=10, rings=5,
                    z0=0.28))
    mesh.add(box(0.24, 0.34, 0.06, shade(accent, 1.06), z0=0.30),
             offset=(-0.02, 0.0, 0.0))
    # Repose each existing segment between shell, knee and floor.  The part
    # origins stay unchanged, so existing editor offsets retain their meaning.
    for index in range(4):
        sign = -1 if index % 2 else 1
        ox = 0.14 - (index // 2) * 0.24
        length = math.hypot(0.19, 0.06)
        upper = box(0.06, 0.06, length, shade(accent, 0.92), z0=-length/2)
        upper = upper.rotated_x(math.atan2(-sign * 0.19, -0.06))
        upper = upper.translated((0.0, -sign * 0.015, 0.23))
        mesh.add(upper, offset=(ox, sign * 0.34, 0.0))
        length = math.hypot(0.12, 0.17)
        lower = box(0.05, 0.05, length, shade(accent, 0.78), z0=-length/2)
        lower = lower.rotated_x(math.atan2(-sign * 0.12, -0.17))
        lower = lower.translated((0.0, -sign * 0.04, 0.115))
        mesh.add(lower, offset=(ox - 0.02, sign * 0.52, 0.0))
    # Pincers reaching past the shell: arm, palm and two closing fingers.
    for sign in (-1, 1):
        mesh.add(box(0.32, 0.15, 0.14, shade(color, 1.00), z0=0.14),
                 offset=(0.34, sign * 0.26, 0.0))
        mesh.add(sphere(0.16, 0.15, 0.13, shade(color, 1.16), segments=9,
                        rings=5, z0=0.16), offset=(0.54, sign * 0.30, 0.0))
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
    # Duplicate the existing joined leg segments for a full eight legs, after
    # every original part so their editor IDs and pivots remain stable.
    for idx in range(3, 11):
        part = mesh.parts[idx]
        dx = 0.12 if idx < 7 else -0.12
        mesh.add(part.mesh, offset=(part.offset[0] + dx, part.offset[1], part.offset[2]))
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

def _legacy_dwarf_king(color: Color, accent: Color | None = None) -> Mesh:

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

def _legacy_dm300(color: Color, accent: Color | None = None) -> Mesh:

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
    "demon": _build_demon,
    "blood_demon": lambda c, a=None: _build_demon((214, 52, 46), (92, 16, 22)),
    "evil_eye": _build_evil_eye,
    "dm100": _build_dm100,
    "dm200": _build_dm200,
    "dm201": _build_dm201,
    "elemental_fire": lambda c, a=None: _build_elemental(c, a, "fire"),
    "elemental_frost": lambda c, a=None: _build_elemental(c, a, "frost"),
    "elemental_shock": lambda c, a=None: _build_elemental(c, a, "shock"),
    "elemental_chaos": lambda c, a=None: _build_elemental(c, a, "chaos"),
    "crystal": _build_crystal,
    "fist_earth": lambda c, a=None: _build_fist((132, 104, 66)),
    "fist_fire": lambda c, a=None: _build_fist((176, 74, 32)),
    "fist_dark": lambda c, a=None: _build_fist((92, 66, 142)),
    "fist_hunger": lambda c, a=None: _build_fist((146, 50, 70)),
    "gnoll": _build_gnoll,
    "succubus": _build_succubus_low,
    "cultist": _build_cultist,
    "dwarf": _build_dwarf,
    "evoker": _build_evoker,
    "ghoul": _build_ghoul,
    "ghoul_dwarf": _build_ghoul_dwarf,
    "goblin": _build_goblin,
    "shopkeeper": _build_shopkeeper,
    "zombie": _build_zombie,
    "skeleton": _build_skeleton,
    "wraith": _build_wraith,
    "necromancer": _build_necromancer,
    "tengu": _build_tengu,
    "abyss_mage": _build_abyss_mage,
    "rat": _build_rat,
    "slime": _build_slime,
    "crawler": _build_crawler,
    "bat": _build_bat,
    "spider": _build_spider,
    "hellhound": _build_hellhound,
    "piranha": _build_piranha,
    "scorpio": _build_scorpio,
    "ripper": _build_ripper,
    "crab": _build_crab,
    "golem": _build_golem,
    "mimic": _build_mimic,
    "spawn": _build_yog_spawn,
}
# Align the older forward axes with the upgraded +Y versions.
_TURN_POS_X = frozenset(('gnoll', 'rat', 'crawler', 'spider', 'hellhound', 'piranha',
                         'scorpio', 'ripper', 'crab', 'spawn'))
_TURN_NEG_Y = frozenset(('demon', 'blood_demon', 'cultist', 'evoker', 'shopkeeper', 'skeleton'))
LOD_NEAR_PX = 128.0
LOD_FAR_PX = 60.0
LOD_SKIP_PX = 10.0


def select_enemy_mesh(sprite, color, accent, full, pixel_height):
    """Pick a render mesh; the editor and near view keep the full model."""
    if pixel_height < LOD_FAR_PX:
        from game.render3d.models import build_model
        return build_model('entity_lod', color, accent)
    if pixel_height >= LOD_NEAR_PX or sprite not in _BUILDERS:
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
