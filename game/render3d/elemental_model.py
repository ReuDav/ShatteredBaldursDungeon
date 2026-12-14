"""Isolated elemental draft for the game's plain-Python low-poly Mesh.

Parts 0..14 reproduce the current builder and therefore retain the existing
model-editor IDs, transforms, colors and semantics.  Additional swept bands
and elemental accents are independently editable parts appended after them.
The unused accent argument and unknown-kind fire fallback mirror the original.
"""
from __future__ import annotations

import math

from game.render3d.geometry import Color, Face, Mesh, cone, octahedron, shade, sphere


def _spiral(start: float, kind: str, color: Color, index: int) -> Mesh:
    """A short, faceted raised flow line over the original ellipsoid.

    Four vertices per section and eight sections keep it a legible, low-poly
    stroke; the path and tiny cross-section remain within the original pose.
    """
    sections = 9
    vertices = []
    faces = []
    for i in range(sections):
        t = i / (sections - 1)
        if kind == "frost":
            # Glacial flow: a relatively straight, stepped angular sweep.
            angle = start + 1.10 * t + (0.075 if i % 2 else -0.075)
        elif kind == "shock":
            # Alternating offsets produce a genuinely zigzag lightning trace.
            angle = start + 1.35 * t + (0.08 if i % 2 else -0.08)
        elif kind == "chaos":
            # Alternating handedness creates a tangled vortex around the core.
            angle = start + (-1.65 if index % 2 else 1.65) * t
        else:
            # Flames lean and curl as they climb.
            angle = start + 1.65 * t + 0.12 * math.sin(math.pi * t)
        z = 0.265 + 0.39 * t + (index % 2) * 0.015
        # The main body's ellipsoid: center z=.52 and radii (.36,.32,.34).
        r = math.sqrt(max(0.05, 1.0 - ((z - 0.52) / 0.34) ** 2))
        ca, sa = math.cos(angle), math.sin(angle)
        # Slightly raised above the faceted sphere, rather than hidden within it.
        x, y = 0.365 * r * ca, 0.325 * r * sa
        # Horizontal radial basis and transverse basis perpendicular to the
        # approximate local path.  Different sizes taper both ends of a wisp.
        nx, ny = ca, sa
        twist = 1.1 if kind == "frost" else 1.6
        if kind == "chaos" and index % 2:
            twist = -twist
        horizontal = 0.345 * r * twist
        vertical = 0.39
        length = math.hypot(horizontal, vertical)
        bx, by, bz = -sa * vertical / length, ca * vertical / length, -horizontal / length
        taper = 0.35 + 0.65 * math.sin(math.pi * t) ** 0.6
        half_width = (0.020 if kind == "shock" else 0.026) * taper
        depth = 0.008 * taper
        for k in range(4):
            a = k * math.pi / 2
            vertices.append((x + nx * depth * math.cos(a) + bx * half_width * math.sin(a),
                             y + ny * depth * math.cos(a) + by * half_width * math.sin(a),
                             z + bz * half_width * math.sin(a)))
    for i in range(sections - 1):
        tone = 0.88 + 0.16 * (i % 3) / 2.0
        for k in range(4):
            nxt = (k + 1) % 4
            faces.append(Face((4 * i + k, 4 * i + nxt,
                               4 * (i + 1) + nxt, 4 * (i + 1) + k),
                              shade(color, tone)))
    faces.append(Face((3, 2, 1, 0), shade(color, 0.75)))
    last = 4 * (sections - 1)
    faces.append(Face((last, last + 1, last + 2, last + 3), color))
    return Mesh(vertices, faces)


def _bolt(color: Color, angle: float, z0: float) -> Mesh:
    """Small 3D zigzag: narrow four-sided bars with angular lightning bends."""
    # A set of individual short prisms in the orbit tangent/vertical plane.
    tx, ty = -math.sin(angle), math.cos(angle)
    ux, uy = math.cos(angle), math.sin(angle)
    points = [(-0.020, z0), (0.017, z0 + 0.045), (-0.015, z0 + 0.085),
              (0.022, z0 + 0.13)]
    verts = []
    faces = []
    for tangent, z in points:
        for dt, dr in ((-0.008, -0.006), (0.008, -0.006),
                       (0.008, 0.006), (-0.008, 0.006)):
            verts.append((tx * (tangent + dt) + ux * dr,
                          ty * (tangent + dt) + uy * dr, z))
    for i in range(3):
        for k in range(4):
            nxt = (k + 1) % 4
            faces.append(Face((4 * i + nxt, 4 * i + k,
                               4 * (i + 1) + k, 4 * (i + 1) + nxt),
                              shade(color, 0.87 + 0.05 * k)))
    faces.extend((Face((0, 1, 2, 3), color), Face((15, 14, 13, 12), color)))
    return Mesh(verts, faces)


def build_elemental(color: Color, accent: Color | None = None,
                    kind: str = "fire") -> Mesh:
    """Build fire, frost, shock or chaos with the original game palette.

    Editable part IDs 0..14 are intentionally the unchanged original meshes.
    Six added flow lines are parts 15..20; parts 21..25 are element-specific
    peripheral details.  Original color shades and placement are retained.
    """
    core = shade(color, 1.42)
    dark = shade(color, 0.70)
    mesh = Mesh()
    mesh.add(cone(0.46, 0.30, dark, segments=12, z0=0.0))
    mesh.add(sphere(0.36, 0.32, 0.34, color, segments=10, rings=5, z0=0.18))
    mesh.add(sphere(0.20, 0.18, 0.22, core, segments=8, rings=4, z0=0.32))
    mesh.add(sphere(0.11, 0.10, 0.12, shade(core, 1.20), segments=6, rings=3,
                    z0=0.40))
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
        else:
            mesh.add(cone(0.070, 0.20, shade(core, 1.08), segments=5, z0=z),
                     offset=(ox, oy, 0.0))
    for ox, oy, z in ((-0.24, 0.10, 0.52), (0.18, -0.24, 0.48)):
        mesh.add(sphere(0.030, 0.030, 0.030, core, segments=4, rings=2, z0=z),
                 offset=(ox, oy, 0.0))

    # These do not depend on a texture or pixels: each is its own editable mesh.
    flow_color = shade(color, 1.18)
    for index in range(6):
        mesh.add(_spiral(math.tau * index / 6 + 0.14, kind, flow_color, index))
    for index in range(5):
        angle = math.tau * index / 5 + 0.63
        ox, oy = 0.40 * math.cos(angle), 0.37 * math.sin(angle)
        z = 0.11 + 0.04 * (index % 3)
        if kind == "frost":
            part = octahedron(0.040, shade(core, 1.04), z0=0.0).scaled(0.75, 0.75, 1.4)
        elif kind == "shock":
            part = _bolt(shade(core, 1.08), angle, 0.0)
        elif kind == "chaos":
            part = sphere(0.032, 0.032, 0.032, shade(core, 1.08),
                          segments=5, rings=3, z0=0.0)
        else:
            part = cone(0.035, 0.14, shade(core, 1.06), segments=5, z0=0.0)
        mesh.add(part, offset=(ox, oy, z))
    return mesh
