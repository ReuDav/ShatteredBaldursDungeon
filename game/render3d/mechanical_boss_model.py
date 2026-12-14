"""Isolated, registry-compatible visual drafts for DM-300 and its crystal.

Append-only primitive construction preserves every original part_N ID and
face exactly.  This module does not change registry entries or game behavior.
To integrate, register _build_dm300 and _build_crystal as the two builders.
Coordinates are tiles; z is up.  Faces use the game's existing Mesh toolkit.
"""
from __future__ import annotations

import math
from game.render3d.geometry import Color, Face, Mesh, box, cylinder, octahedron, shade, sphere, wedge


def _build_dm300(color: Color, accent: Color | None = None) -> Mesh:
    # Authoritative base: same primitive order, placements and colors.
    mesh = Mesh()
    for sign in (-1, 1):
        mesh.add(box(0.20, 0.26, 0.42, (68, 70, 74), z0=0.0), offset=(sign * 0.36, 0.0, 0.0))
        mesh.add(box(0.13, 0.16, 0.20, (82, 84, 88), z0=0.44), offset=(sign * 0.36, 0.0, 0.0))
    mesh.add(box(1.05, 0.62, 0.95, (74, 78, 82), z0=0.44))
    mesh.add(box(0.82, 0.50, 0.55, color, z0=0.58))
    mesh.add(cylinder(0.30, 0.22, shade(color, 1.1), segments=10, z0=1.38))
    mesh.add(sphere(0.12, 0.12, 0.12, (240, 190, 90), segments=8, rings=4, z0=1.48))
    mesh.add(box(0.14, 0.05, 0.55, (52, 54, 58), z0=0.70), offset=(0.0, -0.34, 0.0))
    for sign in (-1, 1):
        mesh.add(box(0.30, 0.10, 0.28, (92, 96, 100), z0=0.62), offset=(sign * 0.44, -0.34, 0.0))
        mesh.add(box(0.10, 0.10, 0.34, (62, 64, 68), z0=0.08), offset=(sign * 0.52, 0.24, 0.0))
        mesh.add(cylinder(0.055, 0.18, (48, 50, 54), segments=6, z0=0.84).rotated_z(sign * 0.5), offset=(sign * 0.34, 0.30, 0.0))
        for oz in (0.60, 0.86):
            for oy in (-0.30, 0.30):
                mesh.add(sphere(0.022, 0.014, 0.022, (150, 144, 130), segments=5, rings=3, z0=oz), offset=(sign * 0.50, oy, 0.0))
    mesh.add(box(0.60, 0.10, 0.10, (44, 46, 50), z0=1.20), offset=(0.0, -0.34, 0.0))
    mesh.add(cylinder(0.14, 0.10, (96, 150, 160), segments=8, z0=0.98), offset=(0.0, -0.34, 0.0))
    mesh.add(sphere(0.10, 0.05, 0.08, (190, 236, 240), segments=7, rings=4, z0=1.00), offset=(0.0, -0.38, 0.0))
    mesh.add(box(0.76, 0.34, 0.06, (58, 60, 64), z0=0.34), offset=(0.0, -0.24, 0.0))

    # Detail is on the existing silhouette: armor seams, vent slats, bolt
    # heads and piston covers. The original cyan core remains unobstructed.
    gunmetal = (52, 54, 58)
    steel = (108, 112, 116)
    highlight = (150, 144, 130)
    for sign in (-1, 1):
        # Existing front shoulder plates: contrasting dark recessed slats.
        for z in (0.66, 0.71, 0.76, 0.81):
            mesh.add(box(0.17, 0.012, 0.017, gunmetal, z0=z), offset=(sign * 0.43, -0.396, 0))
        # A raised line at each outer side of the front face.
        mesh.add(box(0.022, 0.012, 0.26, steel, z0=0.62), offset=(sign * 0.555, -0.396, 0))
        for z in (0.64, 0.85):
            mesh.add(box(0.030, 0.014, 0.030, highlight, z0=z), offset=(sign * 0.555, -0.398, 0))
        # Lower leg face: narrow shin armor and three track ridges.
        mesh.add(box(0.14, 0.016, 0.25, (82, 84, 88), z0=0.10), offset=(sign * 0.36, -0.135, 0))
        for z in (0.14, 0.21, 0.28):
            mesh.add(box(0.11, 0.012, 0.018, gunmetal, z0=z), offset=(sign * 0.36, -0.146, 0))
        # Side hull armor is deliberately within original maximum x extent.
        mesh.add(box(0.018, 0.33, 0.36, (86, 90, 94), z0=0.74), offset=(sign * 0.530, 0.02, 0))
        for y in (-0.09, 0.03, 0.15):
            mesh.add(box(0.012, 0.025, 0.26, gunmetal, z0=0.79), offset=(sign * 0.545, y, 0))
        for y in (-0.12, 0.16):
            for z in (0.76, 1.04):
                mesh.add(box(0.013, 0.025, 0.025, highlight, z0=z), offset=(sign * 0.547, y, 0))
        # Front bar seam and rivets. Avoid the power core immediately below.
        mesh.add(box(0.19, 0.014, 0.025, steel, z0=1.26), offset=(sign * 0.20, -0.397, 0))
        for x in (0.12, 0.25):
            mesh.add(box(0.023, 0.012, 0.023, highlight, z0=1.215), offset=(sign * x, -0.399, 0))
        # Rear maintenance plate, seams and rivets.
        mesh.add(box(0.29, 0.016, 0.38, (88, 92, 96), z0=0.74), offset=(sign * 0.25, 0.315, 0))
        for z in (0.80, 0.90, 1.00):
            mesh.add(box(0.23, 0.012, 0.018, gunmetal, z0=z), offset=(sign * 0.25, 0.328, 0))
        for x in (0.15, 0.35):
            mesh.add(box(0.024, 0.012, 0.024, highlight, z0=1.075), offset=(sign * x, 0.329, 0))
        # Small covers in the base apron, respecting its original dimensions.
        mesh.add(box(0.23, 0.012, 0.035, steel, z0=0.35), offset=(sign * 0.23, -0.416, 0))
        # Two subtle fasteners in the exposed upper hull on each side.
        for z in (1.12, 1.34):
            mesh.add(box(0.022, 0.012, 0.022, highlight, z0=z), offset=(sign * 0.46, -0.318, 0))
    return mesh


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
