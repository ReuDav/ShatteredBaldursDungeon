"""Rings and necklaces, each built from a metal, a stone and a shape."""

from __future__ import annotations

import math

from game.data.jewelry import JEWELRY
from game.render3d.amulet_models import _gem
from game.render3d.detail_kit import ball, glowing, slab, spike, tube
from game.render3d.geometry import Face, Mesh, mix, shade

GOLD, SILVER, COPPER, IRON = (236, 188, 74), (206, 214, 228), (206, 124, 72), (104, 106, 122)
PEARL, FANG, WHITE = (238, 232, 220), (232, 222, 196), (255, 255, 255)

#: key -> metal and crest; the stone takes the item's own colour.
_RINGS = {"ring_accuracy": (GOLD, "eye"), "ring_arcana": (SILVER, "star"), "ring_elements": (COPPER, "four"),
          "ring_energy": (GOLD, "bolt"), "ring_evasion": (SILVER, "moon"), "ring_force": (IRON, "knuckle"),
          "ring_furor": (IRON, "thorns"), "ring_haste": (SILVER, "wings"), "ring_might": (GOLD, "crown"),
          "ring_sharpshooting": (COPPER, "arrow"), "ring_tenacity": (IRON, "shield"), "ring_wealth": (GOLD, "coins")}
_NECKLACES = {"necklace_bulwark": (GOLD, "gem"), "necklace_pilgrim": (PEARL, "pearls"),
              "necklace_hunter": (COPPER, "fangs"), "necklace_sun": (GOLD, "sun")}


def _cut(x: float, z: float, wide: float, high: float, stone, sides: int = 6, y: float = 0.0) -> Mesh:
    """A cut stone standing on its point, lit from inside."""
    gem = Mesh()
    gem.add(spike((x, y, z + high * 0.18), (x, y, z + high), wide, mix(stone, WHITE, 0.20), sides=sides))
    gem.add(spike((x, y, z + high * 0.20), (x, y, z - high * 0.25), wide, shade(stone, 0.78), sides=sides))
    return glowing(gem, 0.6)


def _flat(points, color, front: float = -0.030, deep: float = 0.034, glow: float = 0.0) -> Mesh:
    """A plate cut along an outline (x, z), seen from the front, with bevelled looks."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]]))
    points = list(points) if area > 0 else list(reversed(points))
    n, cx = len(points), sum(p[0] for p in points) / len(points)
    cz = sum(p[1] for p in points) / len(points)
    verts = [(x, front, z) for x, z in points] + [(x, front + deep, z) for x, z in points] + [(cx, front - 0.012, cz)]
    faces = []
    for i in range(n):
        k = (i + 1) % n
        tone = 1.0 + 0.9 * (points[k][0] - points[i][0]) * -1.2
        faces.append(Face((i, k, 2 * n), shade(color, max(0.72, min(1.25, tone))), glow))
        faces.append(Face((k, i, n + i, n + k), shade(color, 0.70), 0.0))
    faces.append(Face(tuple(range(2 * n - 1, n - 1, -1)), shade(color, 0.6)))
    return Mesh(verts, faces)


def _ring(metal, stone, crest: str) -> Mesh:
    mesh, z, radius, steps = Mesh(), 0.17, 0.135, 20
    thick = {"knuckle": 0.030, "wings": 0.015, "arrow": 0.018}.get(crest, 0.021)
    for i in range(steps):
        a, b = math.tau * i / steps, math.tau * (i + 1) / steps
        width = thick + 0.010 * max(0.0, math.sin((a + b) / 2))
        mesh.add(tube([(math.cos(a) * radius, 0, z + math.sin(a) * radius),
                       (math.cos(b) * radius, 0, z + math.sin(b) * radius)], (width, width),
                      shade(metal, 1.0 + 0.22 * math.sin(a + 0.8)), sides=6))
    top = z + radius + 0.012
    light, dark = mix(metal, WHITE, 0.35), shade(metal, 0.80)
    if crest not in ("wings", "moon", "arrow", "coins"):
        mesh.add(ball((0, 0, top), 0.074, shade(metal, 0.86), ry=0.052, rz=0.034, segments=8, rings=4))
    if crest == "eye":                      # an almond of amber with a slit pupil
        lid = [(-0.105, 0.045), (-0.060, 0.085), (0.0, 0.100), (0.060, 0.085), (0.105, 0.045), (0.060, 0.008),
               (0.0, -0.006), (-0.060, 0.008)]
        mesh.add(_flat([(x, top + h) for x, h in lid], metal))
        mesh.add(glowing(ball((0, -0.040, top + 0.047), 0.040, stone, ry=0.022, segments=10, rings=5), 0.55))
        mesh.add(ball((0, -0.062, top + 0.047), 0.009, (30, 22, 20), ry=0.006, rz=0.030, segments=5, rings=4))
    elif crest == "star":
        for i in range(6):
            a = math.tau * i / 6 + math.pi / 2
            mesh.add(spike((math.cos(a) * 0.030, -0.004, top + 0.062 + math.sin(a) * 0.030),
                           (math.cos(a) * 0.100, -0.004, top + 0.062 + math.sin(a) * 0.100), 0.016, light, sides=4))
        mesh.add(_cut(0, top + 0.030, 0.046, 0.070, stone, 6, -0.022))
    elif crest == "four":
        for x, high, tint in ((-0.066, 0.030, (240, 80, 44)), (0.0, 0.072, (84, 164, 250)), (0.066, 0.030, (120, 210, 80)),
                              (0.0, 0.000, (250, 224, 90))):
            mesh.add(ball((x, -0.020, top + high + 0.012), 0.036, dark, ry=0.020, segments=7, rings=4))
            mesh.add(glowing(ball((x, -0.036, top + high + 0.014), 0.026, tint, segments=7, rings=4), 0.6))
    elif crest == "bolt":
        bolt = [(0.030, 0.165), (-0.052, 0.062), (-0.006, 0.066), (-0.034, -0.010), (0.056, 0.092), (0.008, 0.088)]
        mesh.add(glowing(_flat([(x, top + h) for x, h in bolt], stone, -0.040, 0.028), 0.65))
    elif crest == "moon":
        outer = [(math.cos(a) * 0.088, math.sin(a) * 0.088) for a in (math.radians(d) for d in range(-150, 151, 30))]
        inner = [(0.030 + math.cos(a) * 0.066, math.sin(a) * 0.066) for a in (math.radians(d) for d in range(130, -131, -26))]
        ring = [(-x, z) for x, z in outer], [(-x, z) for x, z in inner]
        mid = top + 0.072
        for (a, b), (c, d) in zip(zip(ring[0], ring[0][1:]), zip(ring[1][::-1], ring[1][::-1][1:])):
            mesh.add(_flat([(p[0], mid + p[1]) for p in (a, b, d, c)], light, -0.022, 0.030))
        mesh.add(glowing(ball((-0.012, -0.022, mid), 0.030, stone, segments=9, rings=5), 0.6))
    elif crest == "knuckle":
        for x in (-0.075, -0.025, 0.025, 0.075):
            mesh.add(slab((x, -0.004, top + 0.030), 0.046, 0.074, 0.060, light if abs(x) < 0.05 else metal, bevel=0.012))
        mesh.add(_cut(-0.025, top + 0.052, 0.026, 0.040, stone, 4))
        mesh.add(_cut(0.025, top + 0.052, 0.026, 0.040, stone, 4))
    elif crest == "thorns":
        for side in (-1, 1):
            mesh.add(tube([(side * 0.050, 0, top), (side * 0.098, 0, top + 0.055), (side * 0.060, 0, top + 0.160)],
                          (0.022, 0.017, 0.002), light, sides=5))
            mesh.add(spike((side * 0.108, 0, z + 0.075), (side * 0.180, 0, z + 0.125), 0.018, metal, sides=5))
        mesh.add(_cut(0, top + 0.022, 0.048, 0.085, stone, 6))
    elif crest == "wings":
        for side in (-1, 1):
            for n, (reach, rise) in enumerate(((0.150, 0.110), (0.140, 0.062), (0.110, 0.022))):
                feather = [(side * 0.020, top + 0.010 + n * -0.004), (side * reach * 0.6, top + rise + 0.026),
                           (side * reach, top + rise), (side * reach * 0.55, top + rise - 0.020)]
                mesh.add(_flat(feather, (light, metal, dark)[n], -0.014 - 0.006 * n, 0.012))
        mesh.add(glowing(ball((0, -0.024, top + 0.026), 0.034, stone, segments=9, rings=5), 0.6))
    elif crest == "crown":
        for i in range(8):
            a = math.tau * i / 8
            mesh.add(spike((math.cos(a) * 0.060, math.sin(a) * 0.044, top + 0.006),
                           (math.cos(a) * 0.082, math.sin(a) * 0.060, top + 0.082), 0.014, light, sides=4))
        mesh.add(_cut(0, top + 0.026, 0.056, 0.100, stone, 9))
    elif crest == "arrow":
        mesh.add(tube([(0, -0.004, top - 0.020), (0, -0.004, top + 0.060)], (0.016, 0.013), dark, sides=6))
        head = [(0.0, 0.190), (-0.062, 0.050), (0.0, 0.082), (0.062, 0.050)]
        mesh.add(glowing(_flat([(x, top + h) for x, h in head], stone, -0.034, 0.030), 0.5))
        for side in (-1, 1):
            mesh.add(spike((side * 0.018, -0.004, top + 0.006), (side * 0.072, -0.004, top - 0.004), 0.013, light, sides=4))
    elif crest == "shield":
        plate = [(-0.078, 0.120), (0.0, 0.136), (0.078, 0.120), (0.070, 0.040), (0.0, -0.022), (-0.070, 0.040)]
        mesh.add(_flat([(x, top + h) for x, h in plate], light, -0.024, 0.030))
        mesh.add(glowing(_flat([(x * 0.62, top + 0.024 + h * 0.62) for x, h in plate], stone, -0.044, 0.020), 0.45))
    else:                                   # coins, one of them standing
        for n, x in enumerate((-0.030, 0.026, -0.004)):
            mesh.add(ball((x, 0, top + 0.012 + n * 0.022), 0.062, (light, metal)[n % 2], ry=0.050, rz=0.013, segments=10, rings=4))
        mesh.add(ball((0, -0.030, top + 0.105), 0.056, light, ry=0.014, segments=12, rings=5))
        mesh.add(glowing(ball((0, -0.046, top + 0.105), 0.028, stone, ry=0.010, segments=4, rings=3), 0.4))
    if crest in ("eye", "star", "crown", "thorns"):
        mesh.add(glowing(ball((-0.016, -0.062, top + 0.060), 0.008, WHITE, segments=5, rings=3), 1.0))
    return mesh


def _necklace(metal, stone, kind: str) -> Mesh:
    mesh, z, wide, links = Mesh(), 0.36, 0.17, 27
    for i in range(links):
        t = math.tau * (i + 0.5) / links
        x = math.sin(t) * wide * (1.0 - 0.28 * max(0.0, -math.cos(t)) ** 2)
        height = z + math.cos(t) * 0.17
        if kind == "pearls":
            mesh.add(ball((x, 0, height), 0.021 if height < z else 0.015, metal, segments=7, rings=4))
        else:
            mesh.add(ball((x, 0, height), 0.012, metal if i % 2 else shade(metal, 0.8), ry=0.009,
                          segments=5, rings=3))
    low = z - 0.17
    if kind == "gem":
        mesh.add(ball((0, -0.004, low - 0.055), 0.056, metal, ry=0.018, rz=0.066, segments=10, rings=4))
        mesh.add(_gem(low - 0.055, 0.040, 0.050, -0.024, stone, sides=8))
    elif kind == "pearls":
        mesh.add(glowing(ball((0, -0.01, low - 0.045), 0.034, stone, rz=0.044, segments=9, rings=5), 0.45))
    elif kind == "fangs":
        for x, length in ((-0.055, 0.09), (0.0, 0.14), (0.055, 0.09)):
            root = low + abs(x) * 0.5
            mesh.add(spike((x, 0, root), (x * 1.1, -0.01, root - length), 0.022, FANG, sides=6))
            mesh.add(ball((x, 0, root), 0.021, stone, segments=6, rings=3))
    else:
        middle = low - 0.06
        for i in range(8):
            a = math.tau * i / 8
            mesh.add(spike((math.cos(a) * 0.03, 0, middle + math.sin(a) * 0.03),
                           (math.cos(a) * 0.085, 0, middle + math.sin(a) * 0.085), 0.014, metal, sides=4))
        mesh.add(ball((0, -0.004, middle), 0.044, shade(metal, 0.9), ry=0.016, segments=10, rings=4))
        mesh.add(_gem(middle, 0.028, 0.028, -0.02, stone, sides=8))
    return mesh


def build(key: str, color=None) -> Mesh:
    stone = color or JEWELRY[key].color
    if key in _RINGS:
        return _ring(_RINGS[key][0], stone, _RINGS[key][1])
    return _necklace(_NECKLACES[key][0], stone, _NECKLACES[key][1])


#: Entries for the model table: item sprite -> builder.
BUILDERS = {f"item_{key}": (lambda color, accent=None, key=key: build(key, color)) for key in JEWELRY}

__all__ = ["BUILDERS", "build"]
