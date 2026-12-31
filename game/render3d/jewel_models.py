"""Rings and necklaces, each built from a metal, a stone and a shape."""

from __future__ import annotations

import math

from game.data.jewelry import JEWELRY
from game.render3d.amulet_models import _gem
from game.render3d.detail_kit import ball, glowing, spike, tube
from game.render3d.geometry import Mesh, mix, shade

GOLD, SILVER, COPPER, IRON = (236, 188, 74), (206, 214, 228), (206, 124, 72), (104, 106, 122)
PEARL, FANG, WHITE = (238, 232, 220), (232, 222, 196), (255, 255, 255)

#: key -> metal and shape; the stone takes the item's own colour.
_RINGS = {"ring_guard": (SILVER, "round"), "ring_sharp_eye": (GOLD, "square"), "ring_wrath": (IRON, "star"),
          "ring_life": (GOLD, "round"), "ring_wind": (SILVER, "plain"), "ring_salamander": (COPPER, "star")}
_NECKLACES = {"necklace_bulwark": (GOLD, "gem"), "necklace_pilgrim": (PEARL, "pearls"),
              "necklace_hunter": (COPPER, "fangs"), "necklace_sun": (GOLD, "sun")}


def _ring(metal, stone, cut: str) -> Mesh:
    mesh, z, radius, steps = Mesh(), 0.17, 0.135, 20
    for i in range(steps):
        a, b = math.tau * i / steps, math.tau * (i + 1) / steps
        width = 0.020 + 0.010 * max(0.0, math.sin((a + b) / 2))
        mesh.add(tube([(math.cos(a) * radius, 0, z + math.sin(a) * radius),
                       (math.cos(b) * radius, 0, z + math.sin(b) * radius)], (width, width),
                      shade(metal, 1.0 + 0.22 * math.sin(a + 0.8)), sides=6))
    top = z + radius + 0.012
    mesh.add(ball((0, 0, top), 0.074, shade(metal, 0.86), ry=0.055, rz=0.036, segments=8, rings=4))
    if cut == "plain":                      # a bare band with beads of light
        for i in range(-2, 3):
            a = math.pi / 2 + i * 0.34
            mesh.add(ball((math.cos(a) * radius, -0.022, z + math.sin(a) * radius), 0.013,
                          mix(metal, WHITE, 0.5), segments=5, rings=3))
        return mesh
    sides, height = {"round": (10, 0.105), "square": (4, 0.105), "star": (6, 0.140)}[cut]
    jewel = Mesh()
    jewel.add(spike((0, 0, top + 0.020), (0, 0, top + height), 0.078, mix(stone, WHITE, 0.18), sides=sides))
    jewel.add(spike((0, 0, top + 0.022), (0, 0, top - 0.02), 0.078, shade(stone, 0.8), sides=sides))
    mesh.add(glowing(jewel, 0.6))
    for side in (-1, 1):
        mesh.add(tube([(side * 0.070, -0.016, top - 0.004), (side * 0.084, -0.016, top + 0.036),
                       (side * 0.052, -0.016, top + 0.064)], (0.011, 0.009, 0.004), metal, sides=4))
    mesh.add(glowing(ball((-0.020, -0.045, top + 0.058), 0.011, WHITE, segments=5, rings=3), 1.0))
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
