"""Voxel models for the tier 5 weapons.

Same grid, mesher and conventions as ``voxel_weapons_t1`` (which must sit next
to this file): closed, flat-coloured, greedily merged quads at the length,
grip height and origin the old models had.

war_hammer, glaive, stone_gauntlet, trident, throwing_hammer and force_cube
are tier 5 in items.py.  greatsword, greataxe and war_scythe are tier 5 on the
Shattered Pixel Dungeon wiki and tier 4 here; delete their line in
``_RECIPES`` to keep the previous model.
"""
from __future__ import annotations

from functools import lru_cache

from game.render3d.geometry import Mesh
from game.render3d.voxel_weapons_t1 import (_assemble, _Grid, _mesh,
                                             _sweep)

STEEL, STEEL_DARK = (178, 181, 188), (118, 121, 130)
EDGE = (242, 243, 247)
WOOD, WRAP = (124, 88, 54), (74, 53, 37)
GOLD, GOLD_DARK = (196, 164, 40), (138, 112, 28)


def _haft(g: _Grid, top: int, wraps=(), shoe=GOLD_DARK) -> None:
    """Three-cell haft with a metal shoe and leather where the hands close."""
    g.part = "haft"
    g.fill((-1, 1), (-1, 1), (0, top), WOOD)
    g.paint((-1, 1), (-1, 1), (0, 1), shoe)
    for span in wraps:
        g.paint((-1, 1), (-1, 1), span, WRAP)


def _greatsword() -> Mesh:
    g = _Grid()
    guard, dark = (150, 78, 60), (100, 52, 42)
    g.part = "pommel"
    g.fill((-2, 2), (-2, 2), (0, 2), dark)
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (3, 15), (78, 58, 44))
    g.paint((-1, 1), (-1, 1), (8, 10), (52, 38, 30))
    g.part = "guard"
    g.fill((-9, 9), (-1, 1), (16, 17), guard)
    g.both((8, 9), (-1, 1), (14, 15), guard)
    g.part = "blade"
    # Seven cells wide, a deep fuller and a long three-step point.
    g.fill((-3, 3), 0, (18, 47), EDGE)
    g.fill((-2, 2), 0, (48, 50), EDGE)
    g.fill((-1, 1), 0, (51, 53), EDGE)
    g.fill(0, 0, (54, 55), EDGE)
    g.fill((-2, 2), (-1, 1), (18, 45), (194, 198, 208))
    g.paint(0, (-1, 1), (18, 38), (136, 142, 156))
    return _mesh(g, 1.00, 0.85)


def _greataxe() -> Mesh:
    g = _Grid()
    _haft(g, 51, wraps=((13, 18),))
    g.part = "socket"
    g.fill((-2, 2), (-2, 2), (38, 47), (190, 104, 24))
    g.fill((-1, 1), (-1, 1), (52, 53), EDGE).fill(0, 0, (54, 55), EDGE)
    g.part = "head"
    # Two solid crescents that grow out of the socket, not beside it.
    g.both((3, 5), (-1, 1), (39, 46), STEEL)
    g.both((6, 9), (-1, 1), (36, 49), STEEL)
    g.part = "edge"
    g.both((10, 12), 0, (32, 53), EDGE)
    g.both(13, 0, (36, 49), EDGE)
    return _mesh(g, 1.02, 0.95)


def _war_hammer() -> Mesh:
    g = _Grid()
    _haft(g, 38, wraps=((11, 15),))
    g.part = "head"
    # A forged block between two gilded striking faces, bound to the haft.
    g.fill((-5, 5), (-2, 2), (31, 37), STEEL)
    g.fill((-1, 1), (-3, 3), (30, 38), STEEL_DARK)
    g.part = "faces"
    g.both((6, 7), (-3, 3), (30, 38), GOLD)
    g.part = "crown"
    g.fill((-1, 1), (-1, 1), (39, 41), GOLD)
    return _mesh(g, 0.84, 1.0)


def _glaive() -> Mesh:
    """Fixed bayonet: a long straight double-edged blade socketed on a pole."""
    g = _Grid()
    _haft(g, 41, wraps=((25, 32),))
    g.paint((-1, 1), (-1, 1), (36, 39), (176, 38, 32))
    g.part = "socket"
    g.fill((-2, 2), (-2, 2), (40, 43), STEEL_DARK)
    # Short crossbar with raised ends stops the blade from running through.
    g.fill((-7, 7), (-1, 1), (44, 45), GOLD)
    g.both((6, 7), (-1, 1), (46, 47), GOLD)
    g.part = "blade"
    g.fill((-3, 3), 0, (46, 67), EDGE)
    g.fill((-2, 2), 0, (68, 72), EDGE)
    g.fill((-1, 1), 0, (73, 76), EDGE)
    g.fill(0, 0, (77, 79), EDGE)
    g.fill((-1, 1), (-1, 1), (46, 69), (138, 164, 182))
    return _mesh(g, 1.00, 1.0)


def _war_scythe() -> Mesh:
    g = _Grid()
    _haft(g, 53, wraps=((21, 26),))
    g.part = "socket"
    g.fill((-2, 2), (-2, 2), (48, 53), STEEL_DARK)
    # One long curve: dark back above, the bright edge on the inside.
    path = [((1 - t) ** 2 * 0.030 + 2 * t * (1 - t) * 0.270 + t * t * 0.415,
             (1 - t) ** 2 * 0.875 + 2 * t * (1 - t) * 1.010 + t * t * 0.660)
            for t in (i / 8 for i in range(9))]
    blade = _sweep(path, [0.078, 0.080, 0.080, 0.077, 0.071, 0.062, 0.049,
                          0.029], 0.034, (150, 146, 160), EDGE, bevel=0.42)
    return _assemble(g, 54 * 0.96 / 56, 1.0, blade)


def _stone_gauntlet() -> Mesh:
    g = _Grid()
    stone, light, dark = (176, 176, 174), (216, 216, 212), (116, 116, 116)
    orange, red = (178, 76, 20), (132, 34, 14)
    g.part = "cuff"
    g.fill((-6, 6), (-4, 4), (0, 1), red)
    g.fill((-6, 6), (-4, 4), (2, 5), dark)
    g.fill((-7, 7), (-5, 5), (6, 7), orange)
    g.part = "fist"
    g.fill((-7, 7), (-4, 4), (8, 19), stone)
    # Heavy slab across the back of the hand.
    g.fill((-5, 5), (5, 6), (10, 17), light)
    g.part = "fingers"
    # Four stone fingers; the middle two stand proud, as on the sprite.
    for x, top in ((-7, 19), (-3, 21), (1, 21), (5, 19)):
        g.fill((x, x + 2), (-8, -5), (12, top), light)
    g.fill((-6, 6), (-6, -5), (13, 17), orange)
    g.part = "thumb"
    g.fill((8, 9), (-6, 0), (9, 14), light)
    return _mesh(g, 0.44, 1.0)


def _trident() -> Mesh:
    g = _Grid()
    _haft(g, 55, wraps=((16, 23),), shoe=STEEL_DARK)
    g.part = "head"
    g.fill((-5, 5), (-1, 1), (56, 58), STEEL)
    g.part = "tines"
    g.fill((-1, 1), 0, (59, 70), EDGE).fill(0, 0, (71, 74), EDGE)
    g.both((4, 5), 0, (59, 67), EDGE)
    g.both(5, 0, (68, 71), EDGE)
    return _mesh(g, 0.92, 1.0)


def _throwing_hammer() -> Mesh:
    g = _Grid()
    _haft(g, 33, wraps=((4, 9),), shoe=STEEL_DARK)
    g.part = "head"
    g.fill((-6, 6), (-3, 3), (23, 31), STEEL)
    g.fill((-1, 1), (-3, 3), (32, 33), GOLD_DARK)
    g.part = "faces"
    g.both((7, 8), (-4, 4), (22, 32), EDGE)
    g.part = "crown"
    g.fill((-1, 1), (-1, 1), (34, 36), GOLD)
    return _mesh(g, 0.56, 1.0)


def _force_cube() -> Mesh:
    g = _Grid()
    body, post, rune = (84, 80, 90), (54, 50, 58), (238, 132, 62)
    g.part = "core"
    g.fill((-5, 5), (-5, 5), (0, 10), body)
    # Glowing seams run round the waist and cross on the lid.
    g.paint((-5, 5), (-5, 5), (5, 6), rune, 0.45)
    g.part = "posts"
    for x in ((-6, -4), (4, 6)):
        for y in ((-6, -4), (4, 6)):
            g.fill(x, y, (0, 11), post)
    g.part = "rune"
    g.fill((-2, 2), (-2, 2), 11, rune, 0.45)
    return _mesh(g, 0.384, 1.0)


_RECIPES = {
    "war_hammer": _war_hammer,
    "glaive": _glaive,
    "stone_gauntlet": _stone_gauntlet,
    "trident": _trident,
    "throwing_hammer": _throwing_hammer,
    "force_cube": _force_cube,
    "greatsword": _greatsword,
    "greataxe": _greataxe,
    "war_scythe": _war_scythe,
}
STEMS = tuple(_RECIPES)


@lru_cache(maxsize=None)
def template(stem: str) -> Mesh:
    """The meshed recipe, built once per process."""
    return _RECIPES[stem]()


def _builder(stem: str):
    def build(color, accent=None) -> Mesh:
        # A fresh copy: callers may append to or override their own mesh.
        mesh = Mesh()
        for part in template(stem).parts:
            mesh.add(part.mesh)
        return mesh
    return build


def install(models) -> None:
    """Replace the tier 5 builders; call once at the very end of models.py."""
    for stem in STEMS:
        builder = _builder(stem)
        models._BUILDERS[f"item_{stem}"] = builder
        if stem in models._CRAFTED_WEAPONS:
            models._CRAFTED_WEAPONS[stem] = builder
