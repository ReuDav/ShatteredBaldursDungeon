"""Editable Goo and Yog drafts, extending the original game meshes.

Original part numbering and face data are deliberately kept unchanged. New
parts are appended; no registry, animation, entity, alpha or sink changes.
The game uses +Y for Goo's eyes; Yog's eye and maw remain at -Y.
"""
from __future__ import annotations
import math
from game.render3d.geometry import Color, Face, Mesh, box, cone, cylinder, shade, sphere

def _original_build_goo(color: Color, accent: Color | None = None) -> Mesh:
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

def _original_build_yog(color: Color, accent: Color | None = None) -> Mesh:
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

def _ellipsoid_top(x, y, cx, cy, rx, ry, z0, rz):
    q = 1.0 - ((x - cx) / rx) ** 2 - ((y - cy) / ry) ** 2
    if q < 0:
        return -1.0
    return z0 + rz * (1.0 + math.sqrt(q))


def _goo_top(x, y):
    return max(_ellipsoid_top(x, y, 0, 0, .86, .86, .02, .40),
               _ellipsoid_top(x, y, -.30, .20, .50, .44, .18, .27),
               _ellipsoid_top(x, y, .34, -.18, .42, .38, .15, .23))


def _yog_mound_top(x, y):
    return max(_ellipsoid_top(x, y, 0, 0, .96, .96, -.18, .55),
               _ellipsoid_top(x, y, 0, 0, .78, .72, 0, .66),
               _ellipsoid_top(x, y, 0, 0, .58, .52, .30, .48))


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


def build_yog(color: Color, accent: Color | None = None) -> Mesh:
    """Original Yog with restrained eye capillaries and flesh granulation."""
    mesh = _original_build_yog(color, accent)
    eye_top = lambda x,y: _ellipsoid_top(x,y,0,0,.50,.42,.78,.42)
    # Fine red capillaries on the visible eye perimeter, not across the pupil.
    for i in range(12):
        a = math.tau*i/12 + .10
        points = []
        for j in range(5):
            r = .29 + j*.035
            t = a + .032*math.sin(j*.9+i)
            points.append((r*math.cos(t), r*.84*math.sin(t)))
        _ribbon(mesh, points, .008, (151, 26, 37), eye_top)
    # Small raised flecks around the socket; all remain on the old mound.
    for i in range(12):
        a = math.tau*(i+.4)/12
        r = .68 + .045*(i % 2)
        x, y = math.cos(a)*r, math.sin(a)*r
        z = _yog_mound_top(x,y)
        s = .025 + .004*(i % 3)
        mesh.add(sphere(s,s*.85,s*.40,shade(color,1.10 + .04*(i%2)),
                        segments=5,rings=3,z0=z-.010),offset=(x,y,0))
    # Subtle radial folds crossing only the exposed outer mound.
    for i in range(8):
        a = math.tau*(i+.2)/8
        points=[]
        for j in range(5):
            r=.70+j*.035
            t=a+.03*math.sin(j+i)
            points.append((math.cos(t)*r,math.sin(t)*r))
        _ribbon(mesh, points, .012, shade(color,.80), _yog_mound_top)
    return mesh
