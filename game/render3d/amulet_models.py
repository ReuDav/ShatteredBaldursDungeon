"""Yendor's amulet in three designs; ``CHOSEN`` is the one the game shows.

All hang upright and face the viewer (-Y).  The gem takes the colour that is
passed in, so the same mesh shows every stage of the curse.
"""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, glowing, hloft, spike, tube
from game.render3d.geometry import Mesh, mix, shade

CHOSEN = 1

GOLD = (236, 188, 74)
BRIGHT = (255, 224, 132)
DEEP = (158, 110, 36)
BRONZE = (120, 78, 34)
STEEL = (196, 202, 214)


def _disc(z: float, rx: float, rz: float, front: float, back: float, color,
          sides: int = 20, bevel: float = 0.82) -> Mesh:
    """A coin standing on its edge, with a bevelled front."""
    return hloft([(back, rx * 0.94, rz * 0.94, 0.0, z), (front + 0.018, rx, rz, 0.0, z),
                  (front, rx * bevel, rz * bevel, 0.0, z)], color, sides=sides)


def _gem(z: float, rx: float, rz: float, y: float, color, sides: int = 8) -> Mesh:
    """A cut stone: a flat table, a slanted crown, light inside."""
    crown = hloft([(y + 0.040, rx, rz, 0.0, z), (y, rx * 0.88, rz * 0.88, 0.0, z),
                   (y - 0.030, rx * 0.52, rz * 0.52, 0.0, z)], color, sides=sides,
                  tones=(0.78, 1.10))
    mesh = glowing(crown, 0.55)
    mesh.add(glowing(hloft([(y - 0.026, rx * 0.40, rz * 0.40, 0.0, z),
                            (y - 0.034, rx * 0.30, rz * 0.30, 0.0, z)],
                           mix(color, (255, 255, 255), 0.45), sides=sides), 0.9))
    mesh.add(glowing(ball((-rx * 0.34, y - 0.030, z + rz * 0.42), rx * 0.13,
                          (255, 255, 255), segments=5, rings=3), 1.0))
    return mesh


def _chain(z: float, width: float, top: float, color=GOLD) -> Mesh:
    """The neck chain: links along a drop-shaped loop, slightly behind."""
    mesh = Mesh()
    links = 26
    for index in range(links):
        a = math.tau * (index + 0.5) / links
        x = -math.sin(a) * width * (0.62 - 0.38 * math.cos(a))
        height = z + (top - z) * (0.5 - 0.5 * math.cos(a))
        mesh.add(ball((x, 0.012, height), 0.0125, BRIGHT if index % 2 else color,
                      ry=0.010, rz=0.0145, segments=5, rings=3))
    return mesh


def sun(color, chain: bool = True) -> Mesh:
    """1: a sun disc with sixteen rays and a round stone."""
    mesh, z = Mesh(), 0.205
    for index in range(16):
        a = math.tau * index / 16
        far = 0.198 if index % 2 == 0 else 0.166
        mesh.add(spike((math.cos(a) * 0.118, 0.004, z + math.sin(a) * 0.118),
                       (math.cos(a) * far, 0.000, z + math.sin(a) * far),
                       0.022 if index % 2 == 0 else 0.017,
                       GOLD if index % 2 == 0 else DEEP, sides=4))
    mesh.add(_disc(z, 0.136, 0.136, -0.020, 0.030, GOLD, sides=24))
    mesh.add(_disc(z, 0.104, 0.104, -0.034, 0.010, DEEP, sides=24, bevel=0.90))
    for index in range(8):
        a = math.tau * (index + 0.5) / 8
        mesh.add(ball((math.cos(a) * 0.088, -0.036, z + math.sin(a) * 0.088), 0.011, BRIGHT,
                      segments=5, rings=3))
    mesh.add(_gem(z, 0.070, 0.070, -0.046, color, sides=12))
    mesh.add(tube([(0, 0.0, z + 0.186), (0, 0.0, z + 0.226)], (0.016, 0.022), BRIGHT, sides=6))
    if chain:
        mesh.add(_chain(z + 0.215, 0.155, z + 0.420))
    return mesh


def eye(color, chain: bool = True) -> Mesh:
    """2: the shut-up eye of the abyss, held by two wings."""
    mesh, z = Mesh(), 0.185
    # The almond frame, the white inside it and the slit pupil.
    top = [(-0.200, 0.0, z)] + [(-0.200 + 0.400 * t, 0.0, z + 0.098 * math.sin(math.pi * t) ** 0.85)
                               for t in (0.12, 0.28, 0.5, 0.72, 0.88)] + [(0.200, 0.0, z)]
    low = [(x, y, 2 * z - h) for x, y, h in top]
    radii = (0.010, 0.017, 0.021, 0.024, 0.021, 0.017, 0.010)
    mesh.add(hloft([(0.022, 0.172, 0.082, 0.0, z), (0.000, 0.158, 0.070, 0.0, z)],
                   BRONZE, sides=18))
    mesh.add(tube(top, radii, GOLD, sides=6))
    mesh.add(tube(low, radii, GOLD, sides=6))
    mesh.add(_gem(z, 0.072, 0.072, -0.012, color, sides=14))
    mesh.add(hloft([(-0.030, 0.012, 0.056, 0.0, z), (-0.050, 0.006, 0.040, 0.0, z)],
                   (16, 20, 18), sides=6))
    for side in (-1, 1):                                # three feathers a side
        for index, (length, rise) in enumerate(((0.150, 0.150), (0.130, 0.085), (0.104, 0.030))):
            root = (side * 0.150, 0.010, z + 0.040 - index * 0.026)
            tip = (side * (0.150 + length), 0.014, z + 0.040 + rise - index * 0.020)
            mesh.add(spike(root, tip, 0.022, (GOLD, BRIGHT, DEEP)[index], sides=4))
        mesh.add(ball((side * 0.203, -0.004, z), 0.017, BRIGHT, segments=6, rings=3))
    for x, drop in ((-0.070, 0.030), (0.0, 0.048), (0.070, 0.030)):     # hanging tears
        base = z - 0.084 if x else z - 0.104
        mesh.add(spike((x, 0.0, base), (x, 0.0, base - drop), 0.013, GOLD, sides=5))
    mesh.add(tube([(0, 0.0, z + 0.100), (0, 0.0, z + 0.142)], (0.016, 0.022), BRIGHT, sides=6))
    if chain:
        mesh.add(_chain(z + 0.130, 0.150, z + 0.350))
    return mesh


def rune(color, chain: bool = True) -> Mesh:
    """3: a dark iron hexagon with a golden Y that clasps a tall crystal."""
    mesh, z = Mesh(), 0.200
    iron = (62, 60, 76)
    mesh.add(_disc(z, 0.172, 0.188, -0.004, 0.034, iron, sides=6, bevel=0.88))
    corners = [(math.cos(math.tau * (i + 0.5) / 6) * 0.180, -0.004, z + math.sin(math.tau * (i + 0.5) / 6) * 0.196)
               for i in range(7)]
    for a, b in zip(corners, corners[1:]):
        mesh.add(tube([a, b], (0.015, 0.015), GOLD, sides=5))
        mesh.add(ball(a, 0.023, BRIGHT, segments=6, rings=3))
    hub = (0.0, -0.022, z)
    for x, h in ((-0.110, 0.128), (0.110, 0.128), (0.0, -0.160)):       # the arms of the Y
        mesh.add(tube([hub, (x * 0.6, -0.026, z + h * 0.6), (x, -0.014, z + h)],
                      (0.026, 0.022, 0.012), GOLD, sides=5))
    core = Mesh()
    core.add(spike((0, -0.052, z), (0, -0.052, z + 0.108), 0.047, color, sides=6))
    core.add(spike((0, -0.052, z), (0, -0.052, z - 0.108), 0.047, shade(color, 0.82), sides=6))
    mesh.add(glowing(core, 0.75))
    for angle in (0.15, 0.85):                          # two claws over the stone
        a = math.pi * angle
        mesh.add(tube([(math.cos(a) * 0.075, -0.020, z + 0.02), (math.cos(a) * 0.052, -0.070, z + 0.01),
                       (math.cos(a) * 0.020, -0.098, z)], (0.012, 0.010, 0.004), BRIGHT, sides=4))
    for x in (-0.055, 0.055):                           # small runes light up below
        mesh.add(glowing(hloft([(-0.002, 0.008, 0.020, x, z - 0.092), (-0.012, 0.006, 0.016, x, z - 0.092)],
                               color, sides=4), 0.8))
    mesh.add(tube([(0, 0.0, z + 0.190), (0, 0.0, z + 0.226)], (0.016, 0.022), STEEL, sides=6))
    if chain:
        mesh.add(_chain(z + 0.214, 0.150, z + 0.415, STEEL))
    return mesh


DESIGNS = {1: sun, 2: eye, 3: rune}


def build(color, accent=None) -> Mesh:
    return DESIGNS[CHOSEN](color)


def charm(color, accent=None) -> Mesh:
    """Without its chain: larger and clearer in a small icon."""
    return DESIGNS[CHOSEN](color, chain=False)


__all__ = ["CHOSEN", "DESIGNS", "build", "charm", "eye", "rune", "sun"]
