"""Isolated low-poly DM robot drafts; original primitive parts remain first."""
from __future__ import annotations
import math
from game.render3d.geometry import Color, Face, Mesh, box, cone, cylinder, sphere, shade

def _base_dm100(color: Color, accent: Color | None = None) -> Mesh:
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


def _base_dm200(color: Color, accent: Color | None = None) -> Mesh:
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


def _base_dm201(color: Color, accent: Color | None = None) -> Mesh:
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


# Each addition is an independent top-level Mesh.add part.  The original
# parts and face order above are intentionally untouched for editor overrides.
def _brace(a, b, width, depth, color):
    """Low-poly rectangular strut joining two 3D points, as one editor part."""
    d = tuple(b[i] - a[i] for i in range(3))
    length = math.sqrt(sum(v*v for v in d))
    w = tuple(v / length for v in d)
    # All braces here are non-horizontal; horizontal reference gives a stable frame.
    u0 = (-w[1], w[0], 0.0)
    ul = math.sqrt(sum(v*v for v in u0))
    u = tuple(v / ul for v in u0) if ul > 1e-9 else (1.0, 0.0, 0.0)
    v = (w[1]*u[2]-w[2]*u[1], w[2]*u[0]-w[0]*u[2], w[0]*u[1]-w[1]*u[0])
    verts = []
    for p in (a, b):
        for sx, sy in ((-1,-1), (1,-1), (1,1), (-1,1)):
            verts.append(tuple(p[i] + sx*width*.5*u[i] + sy*depth*.5*v[i] for i in range(3)))
    faces = [Face((4,5,6,7), shade(color,1.18)), Face((0,1,5,4), shade(color,.92)),
             Face((1,2,6,5), shade(color,1.02)), Face((2,3,7,6), shade(color,.82)),
             Face((3,0,4,7), shade(color,.74)), Face((3,2,1,0), shade(color,.72))]
    return Mesh(verts, faces)


def _build_dm100(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _base_dm100(color, accent)
    shell, dark, light, visor = (88, 92, 96), (52, 56, 60), (132, 138, 144), (216, 62, 58)
    # Reinforced boots, articulated knees and contrasting leg armor.
    for sign in (-1, 1):
        x = sign * 0.15
        mesh.add(box(0.14, 0.08, 0.035, light, z0=0.035), offset=(x, -0.085, 0))
        mesh.add(box(0.075, 0.027, 0.20, shell, z0=0.12), offset=(x, -0.066, 0))
        mesh.add(box(0.082, 0.025, 0.045, light, z0=0.105), offset=(x, -0.079, 0))
        mesh.add(cylinder(0.045, 0.025, dark, segments=7)
                 .rotated_x(math.pi / 2), offset=(x, -0.074, 0.385))
        mesh.add(cylinder(0.022, 0.028, light, segments=6)
                 .rotated_x(math.pi / 2), offset=(x, -0.098, 0.385))
        mesh.add(box(0.066, 0.025, 0.19, light, z0=0.46), offset=(x, -0.061, 0))
        mesh.add(box(0.12, 0.025, 0.035, dark, z0=0.69), offset=(x, -0.129, 0))
    # Chest borders frame the original three black vertical ribs.
    for x in (-0.195, 0.195):
        mesh.add(box(0.028, 0.035, 0.39, dark, z0=0.96), offset=(x, -0.153, 0))
        mesh.add(box(0.032, 0.033, 0.025, light, z0=1.29), offset=(x, -0.172, 0))
    for z in (0.955, 1.325):
        mesh.add(box(0.36, 0.032, 0.028, shell, z0=z), offset=(0, -0.215, 0))
    mesh.add(box(0.30, 0.07, 0.22, dark, z0=1.04), offset=(0, 0.16, 0))
    for z in (1.08, 1.14, 1.20):
        mesh.add(box(0.23, 0.025, 0.020, light, z0=z), offset=(0, 0.205, 0))
    # Helmet trim leaves the characteristic red slit visible.
    mesh.add(box(0.26, 0.035, 0.025, light, z0=1.475), offset=(0, -0.119, 0))
    for x in (-0.125, 0.125):
        mesh.add(box(0.022, 0.04, 0.09, shell, z0=1.38), offset=(x, -0.123, 0))
    mesh.add(box(0.05, 0.04, 0.018, light, z0=1.40), offset=(0, -0.136, 0))
    mesh.add(box(0.19, 0.018, 0.043, visor, z0=1.43), offset=(0, -0.14, 0))
    # Layered saw hub. The blade remains on the drone's original right arm.
    mesh.add(cylinder(0.082, 0.025, dark, segments=10)
             .rotated_y(math.pi / 2), offset=(0.391, 0, 1.08))
    mesh.add(cylinder(0.041, 0.028, light, segments=8)
             .rotated_y(math.pi / 2), offset=(0.414, 0, 1.08))
    mesh.add(cylinder(0.018, 0.009, dark, segments=6)
             .rotated_y(math.pi / 2), offset=(0.441, 0, 1.08))
    # Narrow left guard with a border and a visible joint, not a second saw.
    mesh.add(box(0.025, 0.19, 0.045, light, z0=1.21), offset=(-0.308, -0.02, 0))
    mesh.add(box(0.025, 0.19, 0.045, dark, z0=0.99), offset=(-0.308, -0.02, 0))
    mesh.add(cylinder(0.047, 0.03, light, segments=6)
             .rotated_y(-math.pi / 2), offset=(-0.303, 0.0, 1.12))
    return mesh


def _build_dm200(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _base_dm200(color, accent)
    hull, plate, dark = (94, 102, 108), (122, 130, 136), (50, 54, 58)
    steel, lamp = (176, 182, 188), (86, 226, 222)
    # Layered, low-profile flank plates and stepped mining bin.
    for sign in (-1, 1):
        mesh.add(box(0.48, 0.026, 0.17, plate, z0=0.32), offset=(-0.04, sign * 0.287, 0))
        mesh.add(box(0.40, 0.025, 0.028, dark, z0=0.34), offset=(-0.04, sign * 0.306, 0))
        for x in (-0.20, 0.12):
            mesh.add(sphere(0.021, 0.012, 0.021, steel, segments=6, rings=3, z0=0.41),
                     offset=(x, sign * 0.305, 0))
        mesh.add(box(0.40, 0.035, 0.04, steel, z0=0.66), offset=(-0.04, sign * 0.19, 0))
    for x in (-0.18, -0.07, 0.04, 0.15):
        mesh.add(box(0.026, 0.25, 0.025, plate, z0=0.655), offset=(x, 0, 0))
    # Each of four legs retains its own knee, foot and armored shin pieces.
    for hx, hy in ((0.22, 0.28), (0.22, -0.28), (-0.22, 0.28), (-0.22, -0.28)):
        sign = 1 if hy > 0 else -1
        mesh.add(cylinder(0.055, 0.035, steel, segments=7)
                 .rotated_x(-sign * math.pi / 2), offset=(hx, hy + sign * 0.07, 0.42))
        mesh.add(box(0.12, 0.085, 0.10, plate, z0=0.18), offset=(hx, hy + sign * 0.16, 0))
        mesh.add(box(0.14, 0.045, 0.025, steel, z0=0.053), offset=(hx, hy + sign * 0.25, 0))
        mesh.add(box(0.026, 0.12, 0.018, dark, z0=0.071), offset=(hx, hy + sign * 0.20, 0))
        mesh.add(_brace((hx, hy + sign * 0.05, 0.40),
                        (hx, hy + sign * 0.20, 0.06), 0.065, 0.065, dark))
    # Exposed drill collars and a genuinely forward-pointing bit beyond the
    # original backward-facing cones.  The stepped drill stays the main form.
    for x, radius in ((0.47, 0.12), (0.57, 0.09), (0.67, 0.06)):
        mesh.add(cylinder(radius, 0.025, dark, segments=8)
                 .rotated_y(math.pi / 2), offset=(x, 0, 0.41))
    mesh.add(cone(0.038, 0.105, (224, 222, 210), segments=6)
             .rotated_y(math.pi / 2), offset=(0.715, 0, 0.41))
    # Rear vents and visibly forward-facing cyan work lights.
    for sign in (-1, 1):
        mesh.add(cylinder(0.058, 0.035, steel, segments=6, z0=0.55),
                 offset=(-0.30, sign * 0.16, 0))
        mesh.add(box(0.018, 0.075, 0.075, dark, z0=0.47), offset=(0.427, sign * 0.16, 0))
        mesh.add(box(0.018, 0.045, 0.045, lamp, z0=0.485), offset=(0.440, sign * 0.16, 0))
    mesh.add(box(0.022, 0.18, 0.045, dark, z0=0.25), offset=(-0.437, 0, 0))
    return mesh


def _build_dm201(color: Color, accent: Color | None = None) -> Mesh:
    mesh = _base_dm201(color, accent)
    shell, plate, dark = (104, 96, 124), (132, 122, 154), (48, 44, 60)
    steel, glow = (172, 176, 186), (224, 96, 236)
    # Highlight the triangular stance with separate ankle armor and collars.
    for index in range(3):
        angle = math.tau * index / 3 + math.pi / 6
        x, y = math.cos(angle) * 0.20, math.sin(angle) * 0.20
        mesh.add(cylinder(0.072, 0.035, dark, segments=8, z0=0.045),
                 offset=(x * 1.9, y * 1.9, 0))
        mesh.add(cylinder(0.045, 0.055, steel, segments=7, z0=0.08),
                 offset=(x * 1.75, y * 1.75, 0))
        mesh.add(box(0.08, 0.12, 0.12, plate, z0=0.20).rotated_z(angle - math.pi / 2),
                 offset=(x * 1.38, y * 1.38, 0))
        mesh.add(cylinder(0.060, 0.040, steel, segments=7, z0=0.39),
                 offset=(x * 1.10, y * 1.10, 0))
        mesh.add(_brace((x * 0.65, y * 0.65, 0.47),
                        (x * 1.85, y * 1.85, 0.07), 0.055, 0.055, shell))
    # Layered circular bearing above the tripod.
    mesh.add(cylinder(0.18, 0.055, steel, segments=9, z0=0.46))
    mesh.add(cylinder(0.20, 0.035, shell, segments=10, z0=0.52))
    # Armored edges on the four sides of the diamond deck.
    for angle in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4):
        x, y = math.cos(angle) * 0.258, math.sin(angle) * 0.258
        mesh.add(box(0.30, 0.035, 0.045, steel, z0=0.805).rotated_z(angle + math.pi / 2),
                 offset=(x, y, 0))
        mesh.add(box(0.19, 0.025, 0.035, dark, z0=0.865).rotated_z(angle + math.pi / 2),
                 offset=(x * 0.77, y * 0.77, 0))
    # Cannon collars and recessed-looking dark end faces, while retaining the
    # existing twin-barrel placement and pink muzzle markers.
    for sign in (-1, 1):
        y = sign * 0.10
        mesh.add(cylinder(0.066, 0.045, dark, segments=8).rotated_y(math.pi / 2),
                 offset=(0.245, y, 1.04))
        mesh.add(cylinder(0.061, 0.026, plate, segments=8).rotated_y(math.pi / 2),
                 offset=(0.43, y, 1.04))
        mesh.add(cylinder(0.035, 0.018, glow, segments=7).rotated_y(math.pi / 2),
                 offset=(0.57, y, 1.04))
    # Original core was embedded inside the diamond. Present a visible pink
    # lens on its negative-Y prow, with a dark mounting bezel.
    mesh.add(sphere(0.075, 0.026, 0.075, dark, segments=8, rings=3, z0=0.69),
             offset=(0, -0.395, 0))
    mesh.add(sphere(0.046, 0.025, 0.046, glow, segments=7, rings=3, z0=0.72),
             offset=(0, -0.424, 0))
    mesh.add(box(0.14, 0.07, 0.035, plate, z0=1.06).rotated_z(math.pi / 4),
             offset=(-0.11, 0.10, 0))
    return mesh


ROBOT_BUILDERS = {"dm100": _build_dm100, "dm200": _build_dm200, "dm201": _build_dm201}
