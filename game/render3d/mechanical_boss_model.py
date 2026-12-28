"""DM-300 and the crystals that feed it.

``_build_crystal`` keeps every original part_N ID and face; DM-300 is a new
model from the shared detail toolkit.
Coordinates are tiles; z is up.  Faces use the game's existing Mesh toolkit.
"""
from __future__ import annotations

import math
from game.render3d.detail_kit import ball, combine, glowing, loft, panel, slab, spike, tube
from game.render3d.geometry import Color, Face, Mesh, box, octahedron, shade, wedge


def _build_dm300(color: Color, accent: Color | None = None) -> Mesh:
    """DM-300: a hunched mining colossus, drill on one arm, claw on the other.

    Modelled looking along +Y like every toolkit creature and turned at the
    end, because the renderer expects this boss to face -Y.
    """
    hull = color
    dark = (46, 48, 54)
    steel = (112, 118, 126)
    warn = (214, 160, 44)
    core = (120, 226, 255)
    mesh = Mesh()
    # Legs: clawed feet, shin armour, exposed pistons and thigh blocks.
    for sign in (-1, 1):
        x = sign * 0.34
        parts = [slab((x, 0.03, 0.07), 0.30, 0.44, 0.14, dark, bevel=0.05),
                 loft([(0.12, 0.125, 0.145, x, 0.0), (0.20, 0.145, 0.165, x, 0.01),
                       (0.40, 0.115, 0.130, x, 0.03)], shade(hull, 0.92), sides=8),
                 ball((x, 0.05, 0.44), 0.105, steel, segments=8, rings=4),
                 loft([(0.45, 0.120, 0.130, x * 0.95, 0.02),
                       (0.62, 0.150, 0.160, x * 0.85, -0.02)], shade(hull, 0.8), sides=8),
                 tube([(x + sign * 0.13, -0.08, 0.16), (x + sign * 0.10, -0.10, 0.58)],
                      0.028, steel, sides=6)]
        for toe in (-1, 0, 1):
            parts.append(spike((x + toe * 0.09, 0.22, 0.06), (x + toe * 0.10, 0.36, 0.02),
                               0.045, steel, sides=4))
        mesh.add(combine(*parts))
    # Pelvis and the hazard-striped belt.
    mesh.add(loft([(0.54, 0.34, 0.24), (0.66, 0.42, 0.29), (0.74, 0.40, 0.28)], dark, sides=10))
    stripes = []
    for index in range(16):
        a0, a1 = math.tau * index / 16, math.tau * (index + 1) / 16
        stripes.append(panel([(math.cos(a0) * 0.435, math.sin(a0) * 0.305, 0.655),
                              (math.cos(a1) * 0.435, math.sin(a1) * 0.305, 0.655),
                              (math.cos(a1) * 0.435, math.sin(a1) * 0.305, 0.725),
                              (math.cos(a0) * 0.435, math.sin(a0) * 0.305, 0.725)],
                             warn if index % 2 else (34, 33, 36)))
    mesh.add(combine(*stripes))
    # Barrel chest leaning forward, with plated ribs.
    mesh.add(loft([(0.73, 0.40, 0.29, 0.0, 0.0), (0.88, 0.52, 0.37, 0.0, 0.03),
                   (1.08, 0.60, 0.42, 0.0, 0.05), (1.26, 0.56, 0.38, 0.0, 0.05),
                   (1.38, 0.38, 0.27, 0.0, 0.04)], hull, sides=12,
                  tones=(0.78, 0.94, 1.08, 1.16)))
    mesh.add(combine(*[slab((sign * 0.31, 0.415, z), 0.24, 0.05, 0.055,
                            shade(steel, 0.9), yaw=-sign * 0.42)
                       for sign in (-1, 1) for z in (0.90, 1.00, 1.10)]))
    # Reactor: a thick ring around the glowing core.
    ring = []
    for index in range(10):
        a = math.tau * index / 10
        ring.append(slab((math.cos(a) * 0.155, 0.475, 1.03 + math.sin(a) * 0.155),
                         0.085, 0.09, 0.085, steel if index % 2 else dark))
    mesh.add(combine(*ring))
    mesh.add(glowing(ball((0.0, 0.47, 1.03), 0.125, core, ry=0.065, segments=10, rings=5), 1.0))
    # Low armoured head between the shoulders with a single visor slit.
    mesh.add(combine(loft([(1.33, 0.20, 0.19, 0.0, 0.20), (1.44, 0.215, 0.215, 0.0, 0.22),
                           (1.56, 0.17, 0.17, 0.0, 0.19), (1.61, 0.08, 0.09, 0.0, 0.17)],
                          shade(hull, 1.12), sides=8, tones=(0.9, 1.0, 1.1)),
                     slab((0.0, 0.40, 1.37), 0.26, 0.09, 0.07, dark, bevel=0.02)))
    mesh.add(glowing(slab((0.0, 0.425, 1.475), 0.27, 0.05, 0.05, (255, 96, 44)), 1.0))
    mesh.add(combine(tube([(0.12, 0.12, 1.56), (0.15, 0.06, 1.80)], [0.014, 0.007], steel,
                          sides=4),
                     glowing(ball((0.15, 0.06, 1.81), 0.028, (255, 96, 44), segments=6,
                                  rings=3), 1.0)))
    # Pauldrons: layered plates with a hazard rim and rivets.
    for sign in (-1, 1):
        parts = [ball((sign * 0.62, 0.02, 1.27), 0.235, shade(hull, 1.05), ry=0.27, rz=0.20,
                      segments=10, rings=5),
                 loft([(1.12, 0.215, 0.245, sign * 0.645, 0.02),
                       (1.17, 0.250, 0.285, sign * 0.640, 0.02)], warn, sides=10,
                      cap_top=False)]
        for index in range(5):
            a = math.tau * index / 5 + 0.3
            parts.append(ball((sign * 0.62 + math.cos(a) * 0.17, 0.02 + math.sin(a) * 0.20,
                               1.385), 0.024, steel, segments=5, rings=2))
        mesh.add(combine(*parts))
    # Right arm: a heavy rotary drill.
    mesh.add(combine(tube([(0.66, 0.02, 1.16), (0.76, 0.08, 0.88)], [0.095, 0.085], dark, sides=7),
                     ball((0.76, 0.08, 0.86), 0.115, steel, segments=8, rings=4),
                     tube([(0.76, 0.10, 0.86), (0.74, 0.46, 0.76)], [0.135, 0.155],
                          shade(hull, 0.95), sides=9),
                     tube([(0.74, 0.44, 0.765), (0.739, 0.50, 0.75)], 0.175, warn, sides=9)))
    drill = [spike((0.738, 0.50, 0.75), (0.725, 0.94, 0.63), 0.135, steel, sides=8)]
    for step in range(4):
        y = 0.55 + step * 0.085
        r = 0.135 * (1.0 - (y - 0.50) / 0.46) + 0.022
        z = 0.75 - (y - 0.50) * 0.27
        drill.append(tube([(0.737, y, z), (0.735, y + 0.03, z - 0.008)], [r, r * 0.86],
                          shade(steel, 0.72 if step % 2 else 1.18), sides=8))
    mesh.add(combine(*drill))
    # Left arm: a three-fingered crushing claw.
    mesh.add(combine(tube([(-0.66, 0.02, 1.16), (-0.78, 0.06, 0.86)], [0.095, 0.085], dark, sides=7),
                     ball((-0.78, 0.06, 0.84), 0.115, steel, segments=8, rings=4),
                     tube([(-0.78, 0.08, 0.84), (-0.76, 0.36, 0.66)], [0.125, 0.150],
                          shade(hull, 0.95), sides=9)))
    claw = [ball((-0.758, 0.39, 0.64), 0.13, dark, segments=8, rings=4)]
    for index in range(3):
        a = math.tau * index / 3 + math.pi / 2
        ox, oz = math.cos(a), math.sin(a)
        claw.append(tube([(-0.758 + ox * 0.09, 0.42, 0.64 + oz * 0.09),
                          (-0.756 + ox * 0.17, 0.56, 0.58 + oz * 0.17),
                          (-0.752 + ox * 0.07, 0.72, 0.52 + oz * 0.07)],
                         [0.052, 0.045, 0.008], steel, sides=5))
    mesh.add(combine(*claw))
    # Back: boiler, two exhaust stacks and power cables.
    mesh.add(combine(ball((0.0, -0.36, 1.08), 0.29, dark, ry=0.17, rz=0.30, segments=10, rings=5),
                     *[slab((0.0, -0.53, 0.96 + 0.075 * k), 0.30, 0.03, 0.035, steel)
                       for k in range(4)]))
    for sign in (-1, 1):
        mesh.add(combine(tube([(sign * 0.24, -0.32, 1.20), (sign * 0.27, -0.40, 1.64)],
                              [0.070, 0.062], dark, sides=8),
                         tube([(sign * 0.267, -0.39, 1.60), (sign * 0.274, -0.41, 1.69)], 0.085,
                              steel, sides=8),
                         glowing(ball((sign * 0.275, -0.412, 1.69), 0.052, (255, 140, 52),
                                      rz=0.018, segments=7, rings=3), 0.8)))
        mesh.add(tube([(sign * 0.18, -0.44, 0.92), (sign * 0.44, -0.40, 0.78),
                       (sign * 0.42, -0.14, 0.62)], 0.030, (150, 62, 40), sides=5))
    return mesh.rotated_z(math.pi)


def _facet_inset(radius: float, z0: float, base_color: Color) -> Mesh:
    """Small, slightly raised triangular highlight on each original facet."""
    h = radius * 1.55
    ring = [(radius, 0., z0 + h), (0., radius, z0 + h),
            (-radius, 0., z0 + h), (0., -radius, z0 + h)]
    verts = []
    faces = []
    for upper in (False, True):
        apex = (0., 0., z0 + 2 * h if upper else z0)
        for i in range(4):
            a, b, c = apex, ring[i], ring[(i + 1) % 4]
            # Interior barycentric triangle, offset toward the outside.
            tri = []
            for weights in ((0.62, 0.22, 0.16), (0.23, 0.61, 0.16), (0.23, 0.22, 0.55)):
                p = [weights[0] * a[j] + weights[1] * b[j] + weights[2] * c[j] for j in range(3)]
                radial_x = (b[0] + c[0]) * 0.5 / radius
                radial_y = (b[1] + c[1]) * 0.5 / radius
                p[0] += 0.0015 * radial_x
                p[1] += 0.0015 * radial_y
                p[2] += 0.001 if upper else -0.001
                tri.append(tuple(p))
            k = len(verts)
            verts.extend(tri)
            # Match the outward winding of game.geometry.octahedron.
            faces.append(Face((k, k + 2, k + 1) if not upper else (k, k + 1, k + 2),
                              shade(base_color, (1.06, 0.94, 1.10, 0.90)[i])))
    return Mesh(verts, faces)


def _build_crystal(color: Color, accent: Color | None = None) -> Mesh:
    # Original mesh intentionally ignores color/accent; leave this semantics
    # unchanged because game shield/active status already works that way.
    gem = (126, 224, 244)
    spark = (222, 250, 255)
    mesh = Mesh()
    for index in range(5):
        angle = math.tau * index / 5
        mesh.add(box(0.20, 0.16, 0.16, (96, 92, 88), z0=0.0), offset=(math.cos(angle) * 0.20, math.sin(angle) * 0.20, 0.0))
    mesh.add(octahedron(0.30, gem, z0=0.10))
    mesh.add(octahedron(0.20, spark, z0=0.32))
    mesh.add(octahedron(0.11, (250, 254, 255), z0=0.52))
    for sign in (-1, 1):
        mesh.add(wedge(0.10, 0.26, 0.10, gem, z0=0.08), offset=(sign * 0.20, 0.0, 0.0))

    # Narrow cracks on each existing socket stone: these stay on the top,
    # not outside its footprint. Original spires retain their exact outlines.
    for index in range(5):
        angle = math.tau * index / 5
        x, y = math.cos(angle) * 0.20, math.sin(angle) * 0.20
        for dy, width in ((-0.035, 0.12), (0.035, 0.085)):
            mesh.add(box(width, 0.014, 0.006, (65, 63, 61), z0=0.160), offset=(x, y + dy, 0))
    mesh.add(_facet_inset(0.30, 0.10, (154, 231, 244)))
    mesh.add(_facet_inset(0.20, 0.32, (214, 247, 253)))
    return mesh
