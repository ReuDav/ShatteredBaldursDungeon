"""The three keys: gold for chests, a cut diamond, and a skull in old bronze.

They stand upright with the bit at the bottom, the bow at the top and their
face towards -Y, like every other item of the floor and the bag.
"""

from __future__ import annotations

import math

from game.render3d.geometry import Face, Mesh, shade

_TAU = math.tau


def _tube(mesh: Mesh, path, radius: float, color, sides: int = 6, closed: bool = False, flat: float = 1.0) -> None:
    """A round bar along ``path`` (points of the X-Z plane, y = 0)."""
    rings, n = [], len(path)
    for i, (x, z) in enumerate(path):
        a = path[(i - 1) % n] if closed or i else path[i]
        b = path[(i + 1) % n] if closed or i < n - 1 else path[i]
        dx, dz = b[0] - a[0], b[1] - a[1]
        size = math.hypot(dx, dz) or 1.0
        nx, nz = -dz / size, dx / size
        rings.append([(x + nx * radius * math.cos(_TAU * k / sides), radius * flat * math.sin(_TAU * k / sides),
                       z + nz * radius * math.cos(_TAU * k / sides)) for k in range(sides)])
    _skin(mesh, rings, color, closed, caps=not closed)


def _skin(mesh: Mesh, rings, color, closed: bool = False, caps: bool = True) -> None:
    sides, base, part = len(rings[0]), 0, Mesh()
    part.vertices = [point for ring in rings for point in ring]
    for i in range(len(rings) if closed else len(rings) - 1):
        j = (i + 1) % len(rings)
        for k in range(sides):
            m = (k + 1) % sides
            tone = color(i, k) if callable(color) else shade(color, 0.90 + 0.16 * ((k * 2 + i) % 3) / 2)
            part.faces.append(Face((base + i * sides + k, base + i * sides + m, base + j * sides + m, base + j * sides + k), tone))
    if caps:
        tone = color(0, 0) if callable(color) else color
        part.faces.append(Face(tuple(range(sides))[::-1], tone))
        part.faces.append(Face(tuple((len(rings) - 1) * sides + k for k in range(sides)), tone))
    mesh.add(_outward(part))


def _outward(part: Mesh) -> Mesh:
    """Turn every face of a closed part so that it looks away from the middle line."""
    count = len(part.vertices)
    middle = [sum(v[i] for v in part.vertices) / count for i in range(3)]
    volume = 0.0
    for face in part.faces:
        p = [[part.vertices[i][k] - middle[k] for k in range(3)] for i in face.indices]
        for b, c in zip(p[1:], p[2:]):
            a = p[0]
            volume += a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
    if volume < 0.0:
        part.faces = [Face(face.indices[::-1], face.color, face.glow) for face in part.faces]
    return part


def _lathe(mesh: Mesh, profile, color, sides: int = 8, at=(0.0, 0.0)) -> None:
    """A turned part: ``(height, radius)`` from the bottom up."""
    _skin(mesh, [[(at[0] + r * math.cos(_TAU * k / sides), at[1] + r * math.sin(_TAU * k / sides), z)
                  for k in range(sides)] for z, r in profile], color)


def _slab(mesh: Mesh, outline, thick: float, color, bevel: float = 0.0) -> None:
    """A plate cut along ``outline`` (X-Z), ``thick`` deep, with an optional bevel."""
    cx = sum(p[0] for p in outline) / len(outline)
    cz = sum(p[1] for p in outline) / len(outline)
    inner = [(cx + (x - cx) * (1.0 - bevel), cz + (z - cz) * (1.0 - bevel)) for x, z in outline]
    half = thick / 2
    rings = ([[(x, -half, z) for x, z in inner]] if bevel else []) + [
        [(x, -half * (0.55 if bevel else 1.0), z) for x, z in outline],
        [(x, half * (0.55 if bevel else 1.0), z) for x, z in outline]] + (
        [[(x, half, z) for x, z in inner]] if bevel else [])
    if bevel:
        _skin(mesh, rings, color)
        return
    # A bit has notches: its two faces are cut into triangles.
    part, n = Mesh(), len(outline)
    _skin(part, rings, color, caps=False)
    tone = color(0, 0) if callable(color) else color
    turned = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) < 0.0
    for base, flip in ((0, turned), (n, not turned)):
        part.faces += [Face(tuple(base + i for i in (tri[::-1] if flip else tri)), tone) for tri in _ears(outline)]
    mesh.add(part)


def _ears(outline) -> list[tuple[int, int, int]]:
    """Triangles of a simple polygon that may have notches."""
    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    sign = 1.0 if sum(cross((0.0, 0.0), a, b) for a, b in zip(outline, outline[1:] + outline[:1])) > 0 else -1.0
    left, found = list(range(len(outline))), []
    while len(left) > 3:
        for k in range(len(left)):
            i, j, m = left[k - 1], left[k], left[(k + 1) % len(left)]
            a, b, c = outline[i], outline[j], outline[m]
            if sign * cross(a, b, c) <= 1e-12 or any(
                    min(sign * cross(a, b, p), sign * cross(b, c, p), sign * cross(c, a, p)) >= 0.0
                    for p in (outline[o] for o in left if o not in (i, j, m))):
                continue
            found.append((i, j, m))
            left.pop(k)
            break
        else:
            break
    return [*found, tuple(left)]


def _circle(x: float, z: float, r: float, count: int = 12, start: float = 0.0):
    return [(x + r * math.cos(start + _TAU * i / count), z + r * math.sin(start + _TAU * i / count)) for i in range(count)]


def gold_key(_color=None, _accent=None) -> Mesh:
    """Clover bow with a ruby, a turned collar and a warded bit."""
    gold, pale, deep = (232, 184, 62), (255, 226, 128), (176, 124, 34)
    mesh = Mesh()
    _lathe(mesh, [(0.0, 0.010), (0.012, 0.020), (0.030, 0.016), (0.150, 0.016), (0.158, 0.022), (0.166, 0.016),
                  (0.262, 0.017), (0.270, 0.032), (0.282, 0.036), (0.292, 0.024), (0.300, 0.034), (0.312, 0.030), (0.322, 0.016)], gold)
    for x, z, r in ((-0.052, 0.368, 0.040), (0.052, 0.368, 0.040), (0.0, 0.440, 0.043)):      # the clover
        _tube(mesh, _circle(x, z, r, 12), 0.0125, gold, closed=True)
        _lathe(mesh, [(z - 0.008, 0.002), (z, 0.010), (z + 0.008, 0.002)], pale, 6, (x, 0.0))
    _slab(mesh, _circle(0.0, 0.385, 0.030, 8), 0.030, deep, 0.25)
    ruby = (214, 30, 46)
    for side in (-1, 1):
        _skin(mesh, [[(x, side * 0.014, z) for x, z in _circle(0.0, 0.385, 0.019, 6)],
                     [(x, side * 0.024, z) for x, z in _circle(0.0, 0.385, 0.011, 6)]], lambda i, k: shade(ruby, 0.8 + 0.1 * k))
    _lathe(mesh, [(0.480, 0.010), (0.490, 0.015), (0.502, 0.006)], pale, 6)
    # The bit: a plate with a notch above, one below and a cross cut in it.
    _slab(mesh, [(0.012, 0.028), (0.098, 0.028), (0.098, 0.052), (0.074, 0.052), (0.074, 0.070), (0.104, 0.070), (0.104, 0.098),
                 (0.080, 0.098), (0.080, 0.112), (0.098, 0.112), (0.098, 0.134), (0.012, 0.134)], 0.024, gold)
    for z in (0.040, 0.084, 0.123):
        _slab(mesh, [(0.030, z - 0.006), (0.062, z - 0.006), (0.062, z + 0.006), (0.030, z + 0.006)], 0.030, deep)
    return mesh


def diamond_key(_color=None, _accent=None) -> Mesh:
    """One great brilliant in silver claws; shaft and teeth are ice-clear crystal."""
    ice, light, blue, silver = (176, 226, 248), (244, 253, 255), (104, 178, 226), (204, 212, 224)

    def facets(i, k):
        return (light, ice, blue, ice, light, blue)[(i * 2 + k) % 6]

    mesh = Mesh()
    # Six-sided shaft that narrows, with a pointed end.
    _lathe(mesh, [(0.0, 0.002), (0.030, 0.019), (0.140, 0.016), (0.255, 0.021), (0.275, 0.012)], facets, 6)
    _lathe(mesh, [(0.258, 0.022), (0.268, 0.036), (0.282, 0.030), (0.296, 0.040), (0.306, 0.022)], silver, 8)
    # The stone: pavilion, girdle, crown and table, standing on its point.
    for turn, zs in ((0.0, ((0.302, 0.006), (0.390, 0.086), (0.404, 0.088), (0.446, 0.052), (0.450, 0.050))),):
        _lathe(mesh, [(z, r) for z, r in zs], facets, 10)
    for i in range(4):                                              # claws
        a = _TAU * (i + 0.5) / 4
        x, y = math.cos(a), math.sin(a)
        claw = Mesh()
        _lathe(claw, [(0.0, 0.007), (0.085, 0.006), (0.105, 0.003)], silver, 5)
        lean = [(vx + x * (0.020 + 0.78 * vz), vy + y * (0.020 + 0.78 * vz), vz + 0.302) for vx, vy, vz in claw.vertices]
        mesh.add(Mesh(lean, claw.faces))
    for x, z in ((0.0, 0.486), (-0.052, 0.466), (0.052, 0.466)):    # sparks above it
        _lathe(mesh, [(z - 0.016, 0.001), (z, 0.009), (z + 0.016, 0.001)], lambda i, k: light, 4, (x, 0.0))
    # Teeth like splinters of the same stone.
    for z, reach, tall in ((0.050, 0.098, 0.026), (0.092, 0.074, 0.020), (0.128, 0.104, 0.024)):
        _slab(mesh, [(0.008, z - tall / 2), (reach - 0.018, z - tall / 2), (reach, z), (reach - 0.018, z + tall / 2), (0.008, z + tall / 2)],
              0.030, facets, 0.30)
    return mesh


def skull_key(_color=None, _accent=None) -> Mesh:
    """Old bronze gone green in the corners; a skull grins on the bow."""
    bronze, worn, green, dark = (150, 104, 58), (186, 138, 82), (84, 120, 96), (52, 36, 26)

    def aged(i, k):
        pick = (i * 7 + k * 3) % 11
        return green if pick in (2, 9) else worn if pick in (4, 7) else shade(bronze, 0.84 + 0.05 * (pick % 5))

    mesh = Mesh()
    _lathe(mesh, [(0.0, 0.014), (0.014, 0.022), (0.060, 0.018), (0.092, 0.020), (0.150, 0.017), (0.205, 0.020), (0.250, 0.018),
                  (0.258, 0.030), (0.276, 0.033), (0.288, 0.024)], aged, 7)
    for side in (-1, 1):                                            # two bones crossed behind the jaw
        bar = [(-side * 0.074, 0.292), (side * 0.074, 0.372)]
        _tube(mesh, bar, 0.0115, worn, 6)
        for x, z in bar:
            for ox, oz in ((0.010, 0.008), (-0.008, -0.010)):
                _lathe(mesh, [(z + oz - 0.013, 0.004), (z + oz, 0.014), (z + oz + 0.013, 0.004)], bronze, 6, (x + ox, 0.0))
    from game.render3d.hero_death import skull_mesh
    skull = skull_mesh()
    tones = {}
    for face in skull.faces:
        light = sum(face.color) / 3.0
        tones[id(face)] = dark if light < 40 else shade(bronze, 0.62 + 0.62 * light / 205.0)
    faces = []
    for index, face in enumerate(skull.faces):
        tone = tones[id(face)]
        faces.append(Face(face.indices, green if tone is not dark and index % 9 == 4 else tone, 0.0))
    size, up = 0.78, 0.392
    mesh.add(Mesh([(x * size, y * size - 0.006, z * size + up) for x, y, z in skull.vertices], faces))
    _tube(mesh, _circle(0.0, 0.506, 0.026, 10), 0.0085, aged, closed=True)      # the loop it hung on
    # The bit: two heavy teeth, one of them chipped.
    _slab(mesh, [(0.012, 0.020), (0.092, 0.020), (0.096, 0.040), (0.084, 0.054), (0.060, 0.054), (0.060, 0.074), (0.102, 0.074),
                 (0.102, 0.108), (0.088, 0.120), (0.012, 0.120)], 0.026, aged)
    _slab(mesh, [(0.030, 0.084), (0.050, 0.084), (0.050, 0.104), (0.030, 0.104)], 0.031, dark)
    return mesh


__all__ = ["diamond_key", "gold_key", "skull_key"]
