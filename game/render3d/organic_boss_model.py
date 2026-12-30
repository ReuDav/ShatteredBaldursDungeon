"""Goo, built to stand clear of the floor; +Y is its front."""
from __future__ import annotations
import math
from game.render3d.detail_kit import ball, loft, tube
from game.render3d.geometry import Color, Face, Mesh, box, cone, cylinder, shade, sphere

def _original_build_goo(color: Color, accent: Color | None = None) -> Mesh:
    """Black, faintly translucent ooze: uneven lobes, silver rim, no eyes.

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
    # A dark mist skirt grounds the blob on its tile.
    mesh.add(cone(0.92, 0.12, (18, 17, 22), segments=14, z0=0.0))
    return mesh

def _ellipsoid_top(x, y, cx, cy, rx, ry, z0, rz):
    q = 1.0 - ((x - cx) / rx) ** 2 - ((y - cy) / ry) ** 2
    if q < 0:
        return -1.0
    return z0 + rz * (1.0 + math.sqrt(q))


def _goo_top(x, y):
    return max(_ellipsoid_top(x, y, 0, 0, .86, .86, .02, .40),
               _ellipsoid_top(x, y, -.30, .20, .50, .44, .18, .27),
               _ellipsoid_top(x, y, .34, -.18, .42, .38, .15, .23))


def _ribbon(mesh, points, width, tone, top):
    """A low-overhead, upward-facing organic surface line, one editable part."""
    verts = []
    for i, (x, y) in enumerate(points):
        prev = points[max(0, i - 1)]
        nxt = points[min(len(points) - 1, i + 1)]
        dx, dy = nxt[0] - prev[0], nxt[1] - prev[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        for sign in (1, -1):
            sx, sy = x + sign * nx, y + sign * ny
            verts.append((sx, sy, top(sx, sy) + 0.006))
    faces = [Face((2*i, 2*i+1, 2*i+3, 2*i+2), tone)
             for i in range(len(points)-1)]
    mesh.add(Mesh(verts, faces))


def build_goo(color: Color, accent: Color | None = None) -> Mesh:
    """Original translucent black Goo plus small, violet-grey slime details."""
    mesh = _original_build_goo(color, accent)
    # Small immersed bubbles, entirely within the original silhouette.
    for i in range(16):
        a = math.tau * i / 16 + .20
        r = .48 + .095 * (i % 3)
        x, y = math.cos(a) * r, math.sin(a) * r
        z = _goo_top(x, y)
        radius = .023 + .003 * (i % 3)
        tone = ((49, 46, 55), (55, 50, 61), (62, 55, 68))[i % 3]
        mesh.add(sphere(radius, radius*.80, radius*.45, tone,
                        segments=5, rings=3, z0=z-.010), offset=(x,y,0))
    # Tiny silver-violet wet glints; restrained like the original rim.
    for i in range(14):
        a = math.tau * (i + .45) / 14
        r = .39 + .08 * (i % 3)
        x, y = math.cos(a) * r, math.sin(a) * r
        z = _goo_top(x, y)
        size = .014 + .002 * (i % 3)
        mesh.add(sphere(size, size*.7, size*.35, (103, 94, 115),
                        segments=5, rings=3, z0=z-.004), offset=(x,y,0))
    # Shallow, curved surface ripples rather than detached props.
    for i in range(6):
        a0 = math.tau * i / 6 + .10
        r = .59 + .035 * (i % 2)
        points = [(math.cos(a0 + j*.065)*r, math.sin(a0 + j*.065)*r)
                  for j in range(7)]
        _ribbon(mesh, points, .009, (79, 72, 88), _goo_top)
    return mesh
