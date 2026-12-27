"""Flasks for potions, brews and elixirs.

Every flask is one closed glass shell: the lower rings carry the colour of the
liquid, the upper ones are empty glass, then come the pale lip and the cork.
Nothing is pushed into anything else, so a flask costs about 60 faces.

* potions - conical flask, tinted by the draught; found on the floor, in chests
  and on monsters;
* brews and elixirs - models only for now, registered as ``item_brew_*`` and
  ``item_elixir_*``.  They become usable once alchemy adds items with those keys.
"""

from __future__ import annotations

import math
from functools import lru_cache

from game.render3d.geometry import Mesh, shade
from game.render3d.scenery_kit import Kit, rects

SIDES = 8
GLASS, GLASS_LIGHT, GLASS_DARK = (150, 176, 184), (226, 240, 244), (104, 128, 140)
LIP, LIP_DARK = (232, 238, 238), (164, 176, 180)
CORK, CORK_DARK, CORK_TOP = (174, 120, 62), (132, 86, 44), (204, 150, 84)

# Brightness around the flask: lit from the left, the front (-Y) in full colour.
_LIGHT = tuple(1.0 + 0.16 * math.cos(math.tau * (i + 1.0) / SIDES - math.radians(200))
               for i in range(SIDES))
_FRONT, _SHINE = 5, 4            # side facing -Y, side with the glint
_MARKED = (4, 1)                 # towards the viewer in the icons and in the world

# Outline: (height, radius) up to the surface of the liquid, then empty glass.
_CONE = (((0.030, 0.172), (0.115, 0.152), (0.200, 0.122)), ((0.300, 0.060),))
_ROUND = (((0.030, 0.085), (0.095, 0.158), (0.215, 0.162)), ((0.285, 0.090),))
_SMALL = (((0.030, 0.080), (0.080, 0.125), (0.190, 0.128)), ((0.250, 0.075),))
_FLAT = (((0.030, 0.150), (0.075, 0.172), (0.225, 0.172)), ((0.285, 0.150), (0.315, 0.072)))
_POINT = (((0.000, 0.024), (0.125, 0.128), (0.225, 0.172)), ((0.275, 0.140), (0.305, 0.068)))
_WIDE = (((0.000, 0.034), (0.110, 0.140), (0.205, 0.188)), ((0.260, 0.146), (0.295, 0.068)))
_JAR = (((0.030, 0.120), (0.090, 0.172), (0.225, 0.172)), ((0.290, 0.100),))
_VIAL = (((0.030, 0.082), (0.060, 0.092), (0.270, 0.092)), ((0.340, 0.092), (0.365, 0.062)))

_CROSS = ("lllll", "llcll", "lcccl", "llcll", "lllll")


def _ring(level):
    height, radius = level
    return [(radius * math.cos(math.tau * (i + 0.5) / SIDES),
             radius * math.sin(math.tau * (i + 0.5) / SIDES), height)
            for i in range(SIDES)]


def _band(kit, low, high, color, mark=None, glow=0.0) -> None:
    """Faces between two levels; ``color(side)`` picks the tone."""
    a, b = _ring(low), _ring(high)
    for i in range(SIDES):
        j = (i + 1) % SIDES
        quad = (a[i], a[j], b[j], b[i])
        if mark is None or i not in _MARKED:
            kit.face(quad, color(i), glow)
            continue
        rows, colors = mark[0], {**mark[1], "l": color(i)}
        height, width = len(rows), len(rows[0])

        def at(x, y):
            u, v = x / width, 1.0 - y / height
            return tuple((1 - v) * ((1 - u) * quad[0][k] + u * quad[1][k])
                         + v * ((1 - u) * quad[3][k] + u * quad[2][k]) for k in range(3))

        for x, y, w, h, char in rects([list(row) for row in rows]):
            kit.face((at(x, y + h), at(x + w, y + h), at(x + w, y), at(x, y)),
                     colors[char], glow)


def flask(shape, liquid, mark=None, glow: float = 0.0) -> Mesh:
    """``liquid`` is a colour, or one ``side -> colour`` function per band."""
    filled, empty = shape
    if not callable(liquid[0]):
        base = tuple(int(c) for c in liquid)

        def lower(side):
            return shade(base, 0.80 * _LIGHT[side])

        def upper(side):
            # One side keeps the exact colour: it names the draught.
            return base if side == _FRONT else shade(base, _LIGHT[side])

        liquid = (lower, upper)
    kit = Kit()
    _band(kit, filled[0], filled[1], liquid[0], glow=glow)
    _band(kit, filled[1], filled[2], liquid[1], mark, glow)
    kit.part()

    def glass(side):
        if side == _SHINE:
            return GLASS_LIGHT
        return shade(GLASS if side % 2 else GLASS_DARK, _LIGHT[side])

    neck = empty[-1][0]
    levels = (filled[2], *empty, (neck + 0.065, empty[-1][1] * 0.92))
    for low, high in zip(levels, levels[1:]):
        _band(kit, low, high, glass)
    kit.part()
    # Lip and cork continue the same shell.
    rim = levels[-1][0]
    wide = max(0.078, empty[-1][1] + 0.016)
    _band(kit, levels[-1], (rim + 0.012, wide), lambda side: LIP_DARK)
    _band(kit, (rim + 0.012, wide), (rim + 0.042, 0.054),
          lambda side: shade(LIP, _LIGHT[side]))
    kit.part()
    _band(kit, (rim + 0.042, 0.054), (rim + 0.092, 0.058),
          lambda side: shade(CORK if side % 2 else CORK_DARK, _LIGHT[side]))
    kit.face(_ring((rim + 0.092, 0.058)), CORK_TOP)
    return kit.done()


def _layered(dark, middle, light):
    """Liquid that brightens towards its surface."""
    return (lambda side: shade(_mix(dark, middle), _LIGHT[side]),
            lambda side: shade(light if side in (_SHINE, _FRONT - 2) else middle,
                               _LIGHT[side]))


def _mix(a, b):
    return tuple((x + y) // 2 for x, y in zip(a, b))


_RAINBOW = ((226, 52, 60), (240, 138, 44), (244, 214, 64), (92, 200, 84),
            (52, 190, 206), (66, 104, 220), (138, 72, 206), (214, 66, 168))

# key: (outline, liquid, glow)
BREWS = {
    "brew_infernal": (_ROUND, _layered((176, 44, 28), (244, 98, 34), (255, 176, 96)), 0.20),
    "brew_blizzard": (_ROUND, _layered((44, 112, 140), (96, 178, 200), (196, 240, 246)), 0.08),
    "brew_shocking": (_POINT, _layered((176, 140, 20), (244, 220, 50), (255, 250, 184)), 0.24),
    "brew_caustic": (_WIDE, _layered((18, 74, 52), (30, 142, 82), (88, 226, 128)), 0.10),
    "brew_aqua": (_SMALL, _layered((44, 56, 150), (72, 104, 206), (132, 178, 240)), 0.0),
    "brew_unstable": (_ROUND, (
        lambda side: shade(_RAINBOW[(side + 3) % 8], 0.86),
        lambda side: _RAINBOW[side]), 0.18),
}
ELIXIRS = {
    "elixir_honey": (_POINT, _layered((164, 92, 12), (232, 158, 34), (255, 222, 122)), 0.06),
    "elixir_aqua": (_WIDE, _layered((18, 60, 92), (32, 150, 178), (92, 236, 246)), 0.06),
    "elixir_might": (_FLAT, _layered((78, 8, 14), (156, 16, 22), (214, 50, 44)), 0.0),
    "elixir_dragon": (_FLAT, _layered((214, 72, 14), (250, 128, 34), (255, 200, 92)), 0.18),
    "elixir_toxic": (_FLAT, _layered((78, 112, 18), (146, 186, 34), (200, 230, 74)), 0.08),
    "elixir_icy": (_FLAT, _layered((58, 138, 158), (122, 200, 214), (208, 246, 250)), 0.06),
    "elixir_arcane": (_FLAT, _layered((24, 22, 30), (62, 58, 74), (128, 120, 150)), 0.0),
    "elixir_feather": (_FLAT, _layered((122, 124, 128), (176, 178, 182), (232, 234, 238)), 0.0),
}

_WHITE, _GOLD = {"c": (250, 240, 236)}, {"c": (255, 216, 110)}
# Draughts whose look never changes; every other potion takes its run colour.
FIXED = {
    "small_heal": (_SMALL, (214, 58, 54), (_CROSS, _WHITE)),
    "heal_potion": (_CONE, (188, 40, 44), (_CROSS, _WHITE)),
    "greater_heal": (_JAR, (228, 84, 120), (_CROSS, _GOLD)),
    "antidote": (_VIAL, (86, 176, 78), None),
    "strength_potion": (_CONE, (226, 148, 62), None),
    "levitation": (_CONE, (176, 146, 226), None),
    "holy_water": (_CONE, (196, 220, 252), None),
    "ward_draught": (_CONE, (104, 168, 214), None),
}


@lru_cache(maxsize=128)
def potion(color) -> Mesh:
    return flask(_CONE, color)


def install(models) -> None:
    """Replace the flask builders; call once from the end of ``models.py``."""
    builders = models._BUILDERS
    old = builders["item_potion"]

    def tinted(color, accent=None):
        return potion(tuple(color))

    for key, builder in list(builders.items()):
        if builder is old:
            builders[key] = tinted

    def fixed(shape, liquid, mark=None, glow=0.0):
        mesh = flask(shape, liquid, mark, glow)
        return lambda color, accent=None: mesh

    for key, (shape, liquid, mark) in FIXED.items():
        builders[f"item_{key}"] = fixed(shape, liquid, mark)
    for key, (shape, liquid, glow) in {**BREWS, **ELIXIRS}.items():
        builders[f"item_{key}"] = fixed(shape, liquid, None, glow)
