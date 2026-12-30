"""Voxel models for every remaining weapon.

Same grid, mesher and conventions as ``voxel_weapons_t1`` (which must sit next
to this file).  Three weapons keep their own model on purpose: the flail, the
runic blade, and the whip, whose animated chain lives in whip.py.

Flat thrown weapons and angled arms are meshed straight on the grid and then
turned as a whole, so a diagonal costs no staircase faces.
"""
from __future__ import annotations

import math
from functools import lru_cache

from game.render3d.smooth_weapons import replace_in
from game.render3d.forged_weapons import RECIPES as _FORGED
from game.render3d.geometry import Face, Mesh, shade
from game.render3d.voxel_weapons_t1 import (_arc, _assemble, _bend, _Grid,
                                             _mesh, _prism, _sweep)

STEEL, STEEL_DARK = (180, 183, 190), (116, 119, 128)
CORE, GROOVE, EDGE = (194, 198, 208), (140, 146, 160), (244, 245, 249)
WOOD, WOOD_DARK, WRAP = (128, 91, 56), (94, 66, 42), (72, 52, 37)
GOLD, GOLD_DARK = (192, 160, 44), (134, 110, 30)
STONE, STONE_LIGHT = (142, 142, 138), (178, 176, 168)
CORD, FEATHER = (206, 190, 152), (222, 214, 190)


# --- shared pieces -----------------------------------------------------------

def _haft(g: _Grid, top: int, wrap=None, shoe=None, color=WOOD) -> None:
    g.part = "haft"
    g.fill((-1, 1), (-1, 1), (0, top), color)
    if shoe is not None:
        g.paint((-1, 1), (-1, 1), (0, 1), shoe)
    if wrap is not None:
        g.paint((-1, 1), (-1, 1), wrap, WRAP)


def _grip(g: _Grid, top: int, leather, metal, pommel=2) -> None:
    g.part = "pommel"
    g.fill((-pommel, pommel) if pommel > 1 else (-1, 1), (-2, 2), (0, 1), metal)
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (2, top), leather)


def _straight(g: _Grid, z0: int, top: int, half: int, point: int, core=CORE,
              edge=EDGE, groove=None, groove_top=0, glow=0.0) -> None:
    """Double-edged blade; every step of the point is ``point`` rows long."""
    g.part = "blade"
    body = top - half * point
    g.fill((-half, half), 0, (z0, body), edge)
    for step in range(1, half + 1):
        g.fill((-(half - step), half - step), 0,
               (body + (step - 1) * point + 1, body + step * point), edge)
    g.fill((-(half - 1), half - 1), (-1, 1), (z0, body - 1), core)
    if groove is not None:
        g.paint(0, (-1, 1), (z0, groove_top), groove, glow)


# --- swords and knives -------------------------------------------------------

def _dirk() -> Mesh:
    g = _Grid()
    iron, dark = (112, 114, 120), (74, 76, 82)
    _grip(g, 5, (50, 44, 42), dark, 1)
    g.paint((-1, 1), (-1, 1), (2, 3), (84, 60, 44))
    g.part = "guard"
    g.fill((-4, 4), (-2, 2), (6, 7), iron)
    g.paint((3, 4), (-2, 2), (6, 7), (150, 100, 46))
    g.paint((-4, -3), (-2, 2), (6, 7), (150, 100, 46))
    cell = 0.46 / 26
    # Straight sides, then one clean taper to a needle point.
    blade = _sweep([(0.0, 8 * cell), (0.0, 0.33), (0.0, 0.46)],
                   [0.092, 0.078], 0.036, (204, 207, 214), (172, 176, 186),
                   section="diamond")
    return _assemble(g, 8 * cell, 0.68, blade)


def _sword() -> Mesh:
    g = _Grid()
    amber = (204, 142, 70)
    _grip(g, 6, (92, 58, 40), (150, 100, 46), 1)
    g.part = "guard"
    g.fill((-7, 7), (-1, 1), 7, amber)
    g.both((6, 7), (-2, 2), (7, 8), amber)
    _straight(g, 8, 41, 2, 3, groove=GROOVE, groove_top=28)
    return _mesh(g, 0.80, 0.85)


def _bastard_sword() -> Mesh:
    g = _Grid()
    brass = (196, 170, 96)
    _grip(g, 9, (70, 52, 42), (140, 118, 62), 1)
    g.paint((-1, 1), (-1, 1), (5, 6), (44, 34, 30))
    g.part = "guard"
    # Forward-swept quillons.
    g.fill((-5, 5), (-1, 1), 10, brass)
    g.both((5, 7), (-1, 1), 11, brass)
    _straight(g, 11, 44, 2, 4, (188, 192, 202), EDGE)
    return _mesh(g, 0.86, 0.85)


def _longsword() -> Mesh:
    g = _Grid()
    _grip(g, 9, (80, 56, 40), GOLD_DARK)
    g.part = "guard"
    g.fill((-8, 8), (-1, 1), (10, 11), GOLD)
    _straight(g, 12, 47, 2, 5, groove=GROOVE, groove_top=36)
    return _mesh(g, 0.88, 0.9)


def _broadsword() -> Mesh:
    g = _Grid()
    _grip(g, 8, (84, 58, 40), GOLD_DARK)
    g.part = "guard"
    g.fill((-6, 6), (-2, 2), (9, 10), GOLD)
    # The widest one-piece blade of the set, with a short blunt point.
    _straight(g, 11, 43, 3, 2, groove=GROOVE, groove_top=24)
    return _mesh(g, 0.88, 0.8)


def _assassins_blade() -> Mesh:
    g = _Grid()
    _grip(g, 5, (38, 32, 46), GOLD_DARK, 1)
    g.part = "guard"
    g.fill((-4, 4), (-2, 2), (6, 7), GOLD)
    g.both((3, 4), (-1, 1), 8, GOLD)
    cell = 0.56 / 32
    # Serpentine blade: two full waves that calm down toward the point.
    steps = 15
    path, widths = [], []
    for i in range(steps + 1):
        t = i / steps
        sway = 0.019 * (1.0 - 0.45 * t) * math.sin(math.tau * 2.0 * t)
        path.append((sway, 8 * cell + (0.56 - 8 * cell) * t))
        widths.append(0.072 - 0.036 * t)
    path[-1] = (0.0, 0.56)
    blade = _sweep(path, widths[:-1], 0.030, (66, 52, 98), (164, 128, 220),
                   bevel=0.24, section="hex", glow=0.15)
    return _assemble(g, 9 * cell, 0.72, blade)


def _scimitar() -> Mesh:
    g = _Grid()
    copper = (186, 124, 60)
    _grip(g, 5, (98, 62, 42), (136, 88, 44), 1)
    g.part = "guard"
    g.fill((-4, 4), (-2, 2), 6, copper)
    g.both(4, (-2, 2), 7, copper)
    cell = 0.68 / 38
    # Sweeps back in one curve and swells before the point.
    blade = _sweep(_bend(7 * cell, 0.68, -0.155, 8, 1.8),
                   [0.056, 0.058, 0.062, 0.068, 0.076, 0.080, 0.070, 0.044],
                   0.030, CORE, EDGE)
    return _assemble(g, 8 * cell, 0.8, blade)


def _katana_grip(z0: float, z1: float, diamonds: int, wrap=(26, 26, 28),
                 skin=(244, 244, 242)) -> Mesh:
    """Flat-sided grip whose wrap leaves pale diamonds open front and back."""
    x, y = 0.019, 0.014
    mesh = Mesh()

    def quad(points, color, tone):
        base = len(mesh.vertices)
        mesh.vertices.extend(points)
        mesh.faces.append(Face(tuple(range(base, base + len(points))),
                               shade(color, tone)))

    quad([(-x, y, z0), (x, y, z0), (x, -y, z0), (-x, -y, z0)], wrap, 0.62)
    quad([(-x, -y, z1), (x, -y, z1), (x, y, z1), (-x, y, z1)], wrap, 1.16)
    quad([(x, -y, z0), (x, y, z0), (x, y, z1), (x, -y, z1)], wrap, 1.02)
    quad([(-x, y, z0), (-x, -y, z0), (-x, -y, z1), (-x, y, z1)], wrap, 0.78)
    pitch = (z1 - z0) / diamonds
    for side, tone in ((-1, 0.94), (1, 0.84)):
        # Seen from outside, left is -x in front and +x behind.
        lx, sy = side * x, side * y
        for i in range(diamonds):
            lo, mid, hi = (z0 + pitch * i, z0 + pitch * (i + 0.5),
                           z0 + pitch * (i + 1))
            left, right = (lx, sy, mid), (-lx, sy, mid)
            low, high = (0.0, sy, lo), (0.0, sy, hi)
            quad([low, right, high, left], skin, tone)
            quad([(lx, sy, lo), low, left], wrap, tone)
            quad([low, (-lx, sy, lo), right], wrap, tone)
            quad([right, (-lx, sy, hi), high], wrap, tone)
            quad([high, (lx, sy, hi), left], wrap, tone)
    return mesh


def _katana() -> Mesh:
    iron, dark = (92, 88, 92), (26, 26, 28)
    whole = Mesh()

    def slab(half_x, half_y, z0, z1, color):
        whole.add(_prism([(-half_x, -half_y), (half_x, -half_y),
                          (half_x, half_y), (-half_x, half_y)], z0, z1, color))

    slab(0.022, 0.017, 0.0, 0.018, dark)
    whole.add(_katana_grip(0.018, 0.214, 4))
    # Eight-sided guard, then the gold collar that seats the blade.
    corner = [math.radians(22.5 + 45 * i) for i in range(8)]
    whole.add(_prism([(0.076 * math.cos(a), 0.060 * math.sin(a))
                      for a in corner], 0.214, 0.231, iron, GOLD))
    slab(0.024, 0.014, 0.231, 0.262, GOLD)
    # Slim, evenly curved blade; the point is cut from the edge to the back.
    path = _bend(0.262, 0.812, -0.070, 8, 1.7)
    path.append((-0.094, 0.86))
    whole.add(_sweep(path, [0.041, 0.041, 0.040, 0.039, 0.038, 0.037, 0.036,
                            0.035, 0.032], 0.020, (150, 156, 172), EDGE,
                     bevel=0.42))
    return whole


def _sai() -> Mesh:
    g = _Grid()
    copper = (184, 122, 58)
    _grip(g, 5, (96, 40, 36), (130, 84, 42), 1)
    g.part = "guard"
    g.fill((-9, 9), (-1, 1), 6, copper)
    g.part = "prongs"
    g.both((9, 10), 0, (7, 14), STEEL)
    g.both(11, 0, (15, 17), EDGE)
    g.both(10, 0, 15, EDGE)
    g.part = "blade"
    g.fill((-1, 1), (-1, 1), (7, 21), CORE)
    g.fill(0, 0, (22, 29), EDGE)
    return _mesh(g, 0.48, 0.9)


def _sickle() -> Mesh:
    g = _Grid()
    _haft(g, 10, wrap=(2, 6), color=(116, 82, 50))
    g.part = "collar"
    g.fill((-2, 2), (-2, 2), (10, 12), STEEL_DARK)
    cell = 0.50 / 30
    # Most of a circle, sharpened on the inside and thinning to the hook.
    blade = _sweep(_arc(0.148, 0.312, 0.160, 219, -28, 9),
                   [0.048, 0.054, 0.056, 0.056, 0.054, 0.050, 0.044, 0.036,
                    0.024], 0.030, STEEL, EDGE, bevel=0.42)
    return _assemble(g, 13 * cell, 1.0, blade)


# --- hafted weapons ----------------------------------------------------------

def _spear() -> Mesh:
    g = _Grid()
    _haft(g, 63, shoe=STEEL_DARK)
    g.part = "socket"
    g.fill((-2, 2), (-2, 2), (62, 64), (168, 40, 34))
    g.part = "blade"
    # Broad leaf: wide at the shoulders, then a quick taper.
    g.fill((-4, 4), 0, (66, 69), EDGE)
    g.fill((-2, 2), 0, (70, 75), EDGE)
    g.fill(0, 0, (76, 79), EDGE)
    g.fill((-1, 1), (-1, 1), (65, 72), STEEL)
    return _mesh(g, 1.00, 1.0)


def _quarterstaff() -> Mesh:
    g = _Grid()
    _haft(g, 64, wrap=(26, 38), shoe=None)
    g.part = "caps"
    g.fill((-2, 2), (-2, 2), (0, 4), STEEL)
    g.fill((-2, 2), (-2, 2), (60, 64), STEEL)
    g.part = "rings"
    g.fill((-2, 2), (-2, 2), 25, GOLD_DARK)
    g.fill((-2, 2), (-2, 2), 39, GOLD_DARK)
    return _mesh(g, 0.98, 0.9)


def _mace() -> Mesh:
    g = _Grid()
    _haft(g, 18, wrap=(2, 7), shoe=GOLD_DARK)
    g.part = "head"
    g.fill((-2, 2), (-2, 2), 18, GOLD)
    g.fill((-3, 3), (-3, 3), (19, 29), STEEL_DARK)
    g.fill((-1, 1), (-1, 1), (30, 33), EDGE)
    g.part = "flanges"
    # Four flanges with a bright striking corner halfway up.
    g.both((4, 5), (-1, 1), (19, 28), STEEL)
    g.fill((-1, 1), (4, 5), (19, 28), STEEL)
    g.fill((-1, 1), (-5, -4), (19, 28), STEEL)
    g.both(6, (-1, 1), (22, 25), EDGE)
    g.fill((-1, 1), 6, (22, 25), EDGE).fill((-1, 1), -6, (22, 25), EDGE)
    return _mesh(g, 0.60, 1.0)


def _morning_star() -> Mesh:
    g = _Grid()
    _haft(g, 27, wrap=(2, 7), shoe=STEEL_DARK, color=(104, 72, 48))
    g.part = "socket"
    g.fill((-2, 2), (-2, 2), (25, 27), GOLD_DARK)
    g.part = "ball"
    g.fill((-5, 5), (-4, 4), (29, 37), STEEL)
    g.fill((-4, 4), (-5, 5), (29, 37), STEEL)
    g.fill((-4, 4), (-4, 4), (28, 38), STEEL)
    g.part = "spikes"
    g.both((6, 7), (-1, 1), (32, 34), STEEL_DARK).both((8, 9), 0, 33, EDGE)
    for sign in (-1, 1):
        lo, hi = sorted((sign * 6, sign * 7))
        g.fill((-1, 1), (lo, hi), (32, 34), STEEL_DARK)
        lo, hi = sorted((sign * 8, sign * 9))
        g.fill(0, (lo, hi), 33, EDGE)
    g.fill((-1, 1), (-1, 1), (39, 40), STEEL_DARK).fill(0, 0, (41, 43), EDGE)
    return _mesh(g, 0.78, 1.0)


def _pickaxe() -> Mesh:
    g = _Grid()
    _haft(g, 42, wrap=(3, 8))
    g.part = "socket"
    g.fill((-2, 2), (-2, 2), (36, 41), STEEL_DARK)
    g.part = "head"
    # Two arms bending down to a point, like a real miner's pick.
    g.both((3, 9), (-1, 1), (37, 40), STEEL)
    g.both((10, 15), (-1, 1), (36, 38), STEEL)
    g.part = "points"
    g.both((16, 19), 0, (34, 37), EDGE)
    g.both((20, 21), 0, (33, 35), EDGE)
    return _mesh(g, 0.78, 1.0)


def _battle_axe() -> Mesh:
    g = _Grid()
    _haft(g, 45, wrap=(11, 16), shoe=GOLD_DARK)
    g.part = "socket"
    g.fill((-2, 2), (-2, 2), (34, 42), GOLD)
    g.part = "head"
    # One heavy bearded bit in front, a back spike to balance it.
    g.fill((-5, -3), (-1, 1), (35, 41), STEEL)
    g.fill((-8, -6), (-1, 1), (31, 43), STEEL)
    g.part = "edge"
    g.fill((-10, -9), 0, (27, 46), EDGE)
    g.fill(-11, 0, (30, 43), EDGE)
    g.part = "spike"
    g.fill((3, 4), (-1, 1), (37, 39), STEEL).fill((5, 6), 0, 38, EDGE)
    g.fill(0, 0, (46, 47), EDGE)
    return _mesh(g, 0.86, 1.0)


def _tomahawk() -> Mesh:
    g = _Grid()
    _haft(g, 27, wrap=(3, 7), color=(148, 108, 64))
    g.part = "head"
    g.fill((-2, 2), (-2, 2), (20, 23), STEEL_DARK)
    g.fill((-5, -3), (-1, 1), (19, 24), STEEL)
    g.fill((3, 5), 0, (21, 22), STEEL)
    g.part = "edge"
    g.fill((-7, -6), 0, (17, 25), EDGE)
    # A red feather tied under the head.
    g.part = "feather"
    g.fill(2, 0, (13, 19), (188, 54, 44))
    return _mesh(g, 0.50, 0.9)


def _throwing_club() -> Mesh:
    g = _Grid()
    _haft(g, 17, wrap=(1, 5), color=(142, 104, 62))
    g.part = "head"
    # A rough stone lashed on with two turns of hide.
    g.fill((-3, 3), (-3, 3), (18, 28), STONE)
    g.fill((-4, 4), (-2, 2), (20, 26), STONE)
    g.fill((-2, 2), (-4, 4), (20, 26), STONE)
    g.fill((-2, 2), (-2, 2), 29, STONE_LIGHT)
    g.part = "binding"
    g.fill((-2, 2), (-2, 2), (15, 17), WOOD_DARK)
    return _mesh(g, 0.52, 1.0)


# --- thrown poles and darts --------------------------------------------------

def _javelin() -> Mesh:
    g = _Grid()
    _haft(g, 55, wrap=(18, 26))
    g.part = "head"
    g.fill((-2, 2), (-2, 2), (54, 56), STEEL_DARK)
    g.fill((-1, 1), (-1, 1), (57, 64), EDGE)
    g.fill(0, 0, (65, 73), EDGE)
    return _mesh(g, 0.88, 1.0)


def _throwing_spear() -> Mesh:
    g = _Grid()
    _haft(g, 57, wrap=(18, 25), shoe=STEEL_DARK)
    g.part = "head"
    g.fill((-1, 1), (-1, 1), (58, 60), STEEL_DARK)
    g.fill((-3, 3), 0, (61, 65), EDGE)
    g.fill((-1, 1), 0, (66, 71), EDGE)
    g.fill(0, (-1, 1), (61, 67), STEEL)
    return _mesh(g, 0.86, 1.0)


def _fishing_spear() -> Mesh:
    g = _Grid()
    _haft(g, 54, wrap=(18, 25), color=(146, 112, 68))
    g.part = "head"
    g.fill((-1, 1), (-1, 1), (55, 57), CORD)
    g.fill(0, 0, (58, 69), EDGE)
    g.part = "barbs"
    # Barbs open backward, so a fish cannot slide off.
    g.both((1, 2), 0, (63, 64), EDGE)
    g.both((3, 4), 0, (59, 62), EDGE)
    return _mesh(g, 0.84, 1.0)


def _dart(coat=None, tip=None) -> Mesh:
    g = _Grid()
    g.part = "shaft"
    g.fill(0, 0, (0, 22), WOOD)
    g.part = "fletching"
    g.fill((-3, 3), 0, (1, 7), FEATHER)
    g.fill(0, (-3, 3), (1, 7), FEATHER)
    g.part = "head"
    if coat is None:
        g.fill((-1, 1), (-1, 1), (23, 27), STEEL)
        g.fill(0, 0, (28, 34), EDGE)
    else:
        g.fill((-1, 1), (-1, 1), (23, 27), coat, 0.25)
        g.fill(0, 0, (28, 34), tip, 0.25)
    return _mesh(g, 0.34, 1.0)


def _throwing_knife() -> Mesh:
    g = _Grid()
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (0, 7), (84, 60, 44))
    g.paint((-1, 1), (-1, 1), (0, 1), GOLD_DARK)
    g.part = "blade"
    # No guard: it has to leave the fingers cleanly.
    g.fill((-2, 2), 0, (8, 19), EDGE)
    g.fill((-1, 1), 0, (20, 24), EDGE)
    g.fill(0, 0, (25, 27), EDGE)
    g.fill((-1, 1), (-1, 1), (8, 16), CORE)
    return _mesh(g, 0.36, 0.85)


def _kunai() -> Mesh:
    g = _Grid()
    iron, dark = (128, 132, 142), (78, 82, 92)
    g.part = "ring"
    g.fill((-2, 2), 0, (0, 4), dark)
    for x in (-1, 0, 1):
        for z in (1, 2, 3):
            g.cut(x, z)
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (5, 12), (150, 48, 44))
    g.part = "blade"
    # Leaf blade: narrow neck, wide shoulders, long point.
    g.fill((-2, 2), 0, (13, 14), iron)
    g.fill((-4, 4), 0, (15, 19), EDGE)
    g.fill((-2, 2), 0, (20, 25), EDGE)
    g.fill(0, 0, (26, 29), EDGE)
    g.fill(0, (-1, 1), (13, 24), dark)
    return _mesh(g, 0.38, 1.0)


# --- flat thrown weapons -----------------------------------------------------

def _throwing_stone() -> Mesh:
    g = _Grid()
    # Overlapping blocks, each pushed off centre: a split rock, not a pyramid.
    g.fill((-6, 5), (-4, 5), (0, 3), STONE)
    g.fill((-3, 7), (-5, 2), (0, 2), STONE)
    g.fill((-5, 2), (-3, 5), (4, 5), STONE)
    g.fill((-5, -1), (-1, 5), 6, STONE_LIGHT)
    # A darker vein across the top facet, so the rock reads as split stone.
    g.paint((-4, -2), (0, 1), 6, STONE)
    g.paint((-3, -1), (-3, -3), 6, (166, 164, 156))
    g.paint((-5, -5), (2, 4), 6, STONE)
    g.paint((-2, -2), (-1, 1), 6, STONE)
    return _mesh(g, 0.155, 1.0)


def _shuriken() -> Mesh:
    g = _Grid()
    g.part = "hub"
    g.fill((-3, 3), (-3, 3), 0, STEEL_DARK)
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            del g.cells[x, y, 0]
    g.part = "points"
    # Each point leans the same way, so the star has a direction of spin.
    for turn in range(4):
        for a, b, lo, hi in ((4, 6, -2, 1), (7, 9, -2, -1), (10, 10, -2, -2)):
            for u in range(a, b + 1):
                for v in range(lo, hi + 1):
                    x, y = u, v
                    for _ in range(turn):
                        x, y = -y, x
                    g.cells[x, y, 0] = (EDGE, "points", 0.0)
    return _mesh(g, 0.0172, 1.0)


def _boomerang(heavy: bool = False) -> Mesh:
    g = _Grid()
    wood = (140, 100, 58) if heavy else (166, 124, 74)
    dark = WOOD_DARK
    width, high = (4, 2) if heavy else (3, 1)
    long = 21
    g.part = "arms"
    g.fill((0, long), (0, width), (0, high), wood)
    g.fill((0, width), (0, long), (0, high), wood)
    band = STONE if heavy else dark
    for span in ((long - 2, long), (long - 8, long - 7), (2, 3)):
        g.paint(span, (0, width), (0, high), band)
        g.paint((0, width), span, (0, high), band)
    if heavy:
        # Stone weight pegged onto the elbow.
        g.part = "weight"
        g.fill((1, 5), (1, 5), high + 1, STONE_LIGHT)
    s = 0.0186 if heavy else 0.0176
    flat = _mesh(g, s * (high + 1 + heavy), 1.0)
    # The right angle lies along the grid; turning it opens the V to +x.
    whole = Mesh()
    for part in flat.parts:
        whole.add(part.mesh.translated((-s, -s, 0.0)).rotated_z(-math.pi / 4.0))
    return whole


def _bolas() -> Mesh:
    whole = Mesh()
    knot = _Grid()
    knot.fill((-1, 1), (-1, 1), (0, 2), WOOD_DARK)
    whole.add(_mesh(knot, 0.045, 1.0))
    arm = _Grid()
    arm.part = "cord"
    arm.fill((2, 13), 0, 1, CORD)
    arm.part = "stone"
    arm.fill((14, 18), (-2, 2), (0, 4), STONE)
    arm.fill((15, 17), (-1, 1), 5, STONE_LIGHT)
    mesh = _mesh(arm, 0.086, 1.0)
    for index in range(3):
        whole.add(mesh.rotated_z(math.tau * index / 3.0 + 0.4))
    return whole


# --- bows, crossbows, sling, wand --------------------------------------------

def _bow(half: int, steps, wood, tip, height: float, backed=None) -> Mesh:
    """Recurve bow around its grip; ``steps`` are (x, z0, z1) limb blocks.

    The string stands one cell inside the nocks, on the archer's side (+x),
    exactly where the old model had it.
    """
    g = _Grid()
    g.part = "grip"
    grip = steps[0][1] - 1
    g.fill((-2, 1), (-1, 1), (-grip, grip), WRAP)
    for sign in (1, -1):
        g.part = "limb"
        for x, a, b in steps:
            lo, hi = sorted((sign * a, sign * b))
            g.fill((x - 1, x), (-1, 1), (lo, hi), wood)
            if backed is not None:
                g.fill(x - 2, 0, (lo, hi), backed)
        g.part = "nock"
        x = steps[-1][0]
        lo, hi = sorted((sign * (steps[-1][2] + 1), sign * half))
        g.fill((x - 1, x), (-1, 1), (lo, hi), tip)
    g.part = "string"
    x = steps[-1][0] + 1
    g.fill(x, 0, (-half + 1, half - 1), (232, 226, 206))
    return _mesh(g, height, 1.0)


_BOWS = {
    "bow": lambda: _bow(
        31, ((0, 7, 12), (2, 12, 17), (5, 17, 22), (7, 22, 29)),
        (150, 108, 58), (212, 194, 146), 1.255),
    "shortbow": lambda: _bow(
        22, ((0, 5, 8), (2, 8, 12), (4, 12, 16), (6, 16, 20)),
        (164, 124, 68), (218, 200, 152), 0.89),
    "longbow": lambda: _bow(
        31, ((1, 7, 12), (3, 12, 17), (6, 17, 22), (9, 22, 29)),
        (134, 92, 50), (222, 206, 160), 1.214),
    "composite_longbow": lambda: _bow(
        31, ((2, 7, 13), (5, 13, 18), (8, 18, 23), (10, 23, 29)),
        (112, 74, 42), GOLD, 1.296, backed=(226, 208, 158)),
}


def _crossbow(height: float, stock, heavy: bool = False) -> Mesh:
    g = _Grid()
    dark = WOOD_DARK
    g.part = "stock"
    g.fill((-2, 2), (-2, 2), (0, 3), dark)
    g.fill((-1, 1), (-2, 1), (4, 35), stock)
    g.part = "trigger"
    g.fill(0, (2, 3), (9, 12), STEEL_DARK)
    g.part = "prod"
    # Steel bow, highest over the stock and swept back at the tips.
    g.fill((-5, 5), (-1, 1), (31, 33), STEEL)
    g.both((6, 10), (-1, 1), (30, 32), STEEL)
    g.both((11, 14), (-1, 1), (28, 30), STEEL_DARK)
    g.part = "string"
    # Cocked: the string runs back in two steps to the nut.
    g.both((8, 14), -2, 27, FEATHER)
    g.both((2, 7), -2, 26, FEATHER)
    g.part = "nut"
    g.fill((-1, 1), -3, (23, 25), STEEL_DARK)
    g.both(1, -2, 26, FEATHER)
    g.part = "bolt"
    g.fill(0, -3, (26, 37), (170, 122, 70))
    g.fill(0, -3, (38, 40), EDGE)
    if heavy:
        g.part = "windlass"
        g.both(2, (-1, 1), (8, 26), STEEL_DARK)
        g.fill((-4, 4), (3, 5), (3, 6), STEEL)
        g.both((5, 7), 4, (4, 5), WOOD)
    return _mesh(g, height, 1.0)


def _sling() -> Mesh:
    g = _Grid()
    leather, dark = (134, 96, 58), (88, 60, 38)
    g.part = "grip"
    g.fill((-1, 1), (-1, 1), (0, 9), leather)
    g.paint((-1, 1), (-1, 1), (6, 7), dark)
    g.part = "cords"
    g.both(1, 0, (10, 13), CORD)
    g.both(2, 0, (13, 16), CORD)
    g.both(3, 0, (16, 19), CORD)
    g.both(4, 0, (19, 22), CORD)
    g.part = "pouch"
    g.fill((-5, 5), (-2, 2), (23, 25), leather)
    g.fill((-3, 3), (-2, 2), 22, dark)
    g.part = "stone"
    g.fill((-2, 2), (-1, 1), (26, 28), STONE_LIGHT)
    return _mesh(g, 0.44, 0.9)


def _wand(color) -> Mesh:
    g = _Grid()
    _haft(g, 36, wrap=(4, 11), shoe=GOLD_DARK, color=(112, 78, 48))
    g.part = "claw"
    g.fill((-3, 3), (-3, 3), (36, 37), GOLD)
    g.both(4, 0, (38, 43), GOLD)
    g.part = "stone"
    # The spark stone keeps the colour the item asks for.
    g.fill((-3, 3), (-3, 3), (38, 44), color, 0.35)
    g.fill((-1, 1), (-1, 1), (45, 46), (255, 245, 220), 0.6)
    return _mesh(g, 0.70, 1.0)


# --- registry ----------------------------------------------------------------

_RECIPES = {
    "dirk": _dirk,
    "sword": _sword,
    "bastard_sword": _bastard_sword,
    "longsword": _longsword,
    "broadsword": _broadsword,
    "assassins_blade": _assassins_blade,
    "scimitar": _scimitar,
    "katana": _katana,
    **{stem: recipe for stem, recipe in _FORGED.items() if stem != "glaive"},
    "sai": _sai,
    "sickle": _sickle,
    "spear": _spear,
    "quarterstaff": _quarterstaff,
    "mace": _mace,
    "morning_star": _morning_star,
    "pickaxe": _pickaxe,
    "battle_axe": _battle_axe,
    "tomahawk": _tomahawk,
    "throwing_club": _throwing_club,
    "javelin": _javelin,
    "throwing_spear": _throwing_spear,
    "fishing_spear": _fishing_spear,
    "dart": _dart,
    "tipped_dart": lambda: _dart((206, 62, 48), (238, 132, 118)),
    "incendiary_dart": lambda: _dart((236, 126, 44), (252, 196, 96)),
    "curare_dart": lambda: _dart((92, 176, 78), (168, 228, 144)),
    "throwing_knife": _throwing_knife,
    "kunai": _kunai,
    "throwing_stone": _throwing_stone,
    "shuriken": _shuriken,
    "boomerang": _boomerang,
    "heavy_boomerang": lambda: _boomerang(True),
    "bolas": _bolas,
    **_BOWS,
    "crossbow": lambda: _crossbow(0.72, (150, 104, 58)),
    "light_crossbow": lambda: _crossbow(0.56, (184, 142, 86)),
    "heavy_crossbow": lambda: _crossbow(0.84, (118, 80, 48), True),
    "sling": _sling,
    "wand": _wand,
}
_RECIPES = replace_in(_RECIPES)
STEMS = tuple(_RECIPES)
#: Weapons that never had an older model to replace.
_NEW = frozenset(("wakizashi", "ninjato", "light_hammer", "poisoned_throwing_knife"))
_USES_COLOR = frozenset(("wand",))


@lru_cache(maxsize=64)
def template(stem: str, color=None) -> Mesh:
    """The meshed recipe, built once per process (and per wand colour)."""
    if stem in _USES_COLOR:
        return _RECIPES[stem](color or (222, 196, 160))
    return _RECIPES[stem]()


def _copy(source: Mesh, lift: float = 0.0) -> Mesh:
    """A fresh mesh: callers may append to or override their own copy."""
    mesh = Mesh()
    for part in source.parts:
        mesh.add(part.mesh, offset=(0.0, 0.0, lift))
    return mesh


def _builder(stem: str):
    def build(color, accent=None) -> Mesh:
        key = tuple(color) if stem in _USES_COLOR and color else None
        # Bows stand a hair above the floor, as they always did.
        return _copy(template(stem, key), 0.004 if stem in _BOWS else 0.0)
    return build


def install(models) -> None:
    """Replace the builders and the bow-in-hand path; call once, last."""
    for stem in STEMS:
        builder = _builder(stem)
        models._BUILDERS[f"item_{stem}"] = builder
        if stem in models._CRAFTED_WEAPONS or stem in _NEW:
            models._CRAFTED_WEAPONS[stem] = builder

    original = models.build_weapon_in_hand

    def weapon_in_hand(weapon_key, color):
        stem, _upgrade = models.split_upgrade(str(weapon_key))
        if stem not in _BOWS:
            return original(weapon_key, color)
        key = (str(weapon_key), tuple(color))
        cached = models._HAND_CACHE.get(key)
        if cached is None:
            # Grip-centred: the palm closes on the middle of the stave.
            bow = _copy(template(stem))
            middle = max(v[2] for v in bow.vertices) / 2.0
            cached = (bow.translated((0.0, 0.0, -middle))
                      .scaled(0.70 if "long" in stem else 0.62)
                      .translated((0.0, 0.0, -0.05)))
            models._HAND_CACHE[key] = cached
        return cached

    models.build_weapon_in_hand = weapon_in_hand
