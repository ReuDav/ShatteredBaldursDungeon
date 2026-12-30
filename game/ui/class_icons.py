"""Icons of the Harcos, Varázsló and Kóborló talents.

Painted with the pen of :mod:`game.ui.talent_icons` (40 x 40 grid around the
centre); the dictionary at the end joins that module's table.
"""

from __future__ import annotations

import math

STEEL, GOLD, BRIGHT = (206, 210, 220), (206, 168, 84), (248, 220, 130)
RED, GREEN, BLUE = (206, 62, 62), (126, 196, 96), (120, 178, 226)
WOOD, SKIN, DARK = (150, 104, 62), (198, 164, 124), (24, 21, 18)
FIRE, FLAME = (232, 104, 40), (255, 206, 96)
ARCANE, DEEP = (190, 150, 255), (92, 58, 150)
BONE, SOUL, LEAF = (230, 222, 200), (186, 86, 214), (92, 150, 60)
PAPER, ICE = (226, 208, 160), (170, 220, 246)


# --- shared pieces ----------------------------------------------------------
def _shield(p, x=0, y=0, s=1.0, fill=STEEL, rim=GOLD):
    shape = [(x + a * s, y + b * s) for a, b in
             ((0, -15), (12, -10), (11, 5), (0, 16), (-11, 5), (-12, -10))]
    p.poly(fill, shape)
    p.poly(rim, shape, 2)


def _bowl(p, color):
    p.poly(color, ((-13, 3), (13, 3), (8, 14), (-8, 14)))
    p.line(GOLD, (-15, 3), (15, 3), 3)


def _bow(p, x=0, y=0, r=15):
    p.arc(WOOD, x - r * 0.35, y, r, -1.25, 1.25, 3.5)
    dx, dy = math.cos(1.25) * r, math.sin(1.25) * r
    p.line(STEEL, (x - r * 0.35 + dx, y - dy), (x - r * 0.35 + dx, y + dy), 1.5)


def _arrow(p, a, b, head=STEEL, w=2.5):
    length = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    p.line(WOOD, a, (b[0] - ux * 5, b[1] - uy * 5), w)
    p.poly(head, (b, (b[0] - ux * 7 - uy * 4, b[1] - uy * 7 + ux * 4),
                  (b[0] - ux * 7 + uy * 4, b[1] - uy * 7 - ux * 4)))
    p.line(RED, a, (a[0] + ux * 4, a[1] + uy * 4), w + 2)


def _flame(p, x=0, y=0, s=1.0):
    p.poly(FIRE, [(x + a * s, y + b * s) for a, b in
                  ((0, -17), (6, -7), (10, -9), (11, 5), (5, 14), (-5, 14), (-11, 5),
                   (-8, -6), (-4, -3))])
    p.poly(FLAME, [(x + a * s, y + b * s) for a, b in
                   ((0, -5), (5, 4), (3, 12), (-3, 12), (-5, 4))])


def _skull(p, x=0, y=0, s=1.0, eye=DARK):
    p.dot(BONE, x, y - 3 * s, 10 * s)
    p.poly(BONE, ((x - 6 * s, y + 4 * s), (x + 6 * s, y + 4 * s), (x + 5 * s, y + 12 * s),
                  (x - 5 * s, y + 12 * s)))
    for side in (-1, 1):
        p.dot(eye, x + side * 4 * s, y - 2 * s, 2.8 * s)
    p.line(DARK, (x, y + 6 * s), (x, y + 11 * s), 1.4 * s)


def _bone(p, a, b, w=3.5):
    p.line(BONE, a, b, w)
    for x, y in (a, b):
        p.dot(BONE, x - 1.6, y - 1.2, w * 0.7)
        p.dot(BONE, x + 1.6, y + 1.2, w * 0.7)


def _leaf(p, x, y, s=1.0, turn=0.0, color=GREEN):
    c, d = math.cos(turn), math.sin(turn)
    shape = ((0, -10), (5, -3), (4, 5), (0, 10), (-4, 5), (-5, -3))
    p.poly(color, [(x + (a * c - b * d) * s, y + (a * d + b * c) * s) for a, b in shape])
    p.line(LEAF, (x + 10 * d * s, y - 10 * c * s), (x - 10 * d * s, y + 10 * c * s), 1.5)


def _star(p, color, x, y, r, points=4, inner=0.35):
    p.poly(color, [(x + math.sin(i * math.pi / points) * r * (inner if i % 2 else 1),
                    y - math.cos(i * math.pi / points) * r * (inner if i % 2 else 1))
                   for i in range(points * 2)])


def _eye(p, iris, y=0):
    p.poly((236, 230, 214), ((-17, y), (-8, y - 8), (8, y - 8), (17, y), (8, y + 8),
                             (-8, y + 8)))
    p.dot(iris, 0, y, 6.5)
    p.dot(DARK, 0, y, 2.8)


def _axe(p, x=0, y=0):
    p.line(WOOD, (x - 8, y + 15), (x + 4, y - 14), 3.5)
    p.poly(STEEL, ((x + 1, y - 14), (x + 14, y - 14), (x + 15, y - 2), (x + 4, y - 3)))


# --- Harcos -----------------------------------------------------------------
def _hearty_meal(p):
    _bowl(p, (176, 96, 52))
    p.oval((206, 138, 78), 0, -3, 11, 6)
    p.line(RED, (0, -17), (0, -9), 3)
    p.line(RED, (-4, -13), (4, -13), 3)


def _veterans_intuition(p):
    p.blade((8, -16), (-10, 10), 4)
    p.dot(BLUE, 6, 5, 8, 3)
    p.line(WOOD, (12, 11), (18, 17), 4)


def _provoked_anger(p):
    _shield(p, -4, 1, 0.85, (150, 158, 176))
    for a, b in (((4, -6), (18, -16)), ((6, 1), (19, 1)), ((4, 8), (17, 17))):
        p.line(FIRE, a, b, 3)


def _charge(p):
    for y in (-8, 0, 8):
        p.line((214, 160, 96), (-18, y), (-6, y), 2.5)
    _shield(p, 5, 0, 0.9)
    p.dot(GOLD, 5, 0, 3.5)


def _iron_stomach(p):
    p.poly(STEEL, ((-11, -13), (11, -13), (13, 4), (7, 15), (-7, 15), (-13, 4)))
    p.dot((132, 138, 152), 0, 2, 7)
    p.line(GOLD, (-11, -13), (11, -13), 3)
    for x in (-8, 8):
        p.dot(DARK, x, -7, 1.6)


def _liquid_willpower(p):
    p.poly((106, 158, 206), ((-4, -8), (4, -8), (11, 8), (7, 15), (-7, 15), (-11, 8)))
    p.line(WOOD, (0, -16), (0, -9), 6)
    _shield(p, 0, 6, 0.42, BRIGHT)


def _lethal_momentum(p):
    p.arc(GOLD, 0, 0, 15, 0.6, 5.2, 3)
    p.poly(GOLD, ((15, -14), (4, -13), (12, -4)))
    p.blade((6, -9), (-7, 10), 3.5)


def _improvised_throw(p):
    p.poly(WOOD, ((0, -8), (10, -8), (12, 5), (-2, 5)))
    p.line(GOLD, (-1, -3), (11, -3), 2)
    p.line(GOLD, (-2, 2), (12, 2), 2)
    for y, x in ((-6, -17), (0, -18), (6, -15)):
        p.line(BRIGHT, (x, y + 4), (x + 11, y), 2)
    _star(p, BRIGHT, 13, 11, 6)


def _ground_slam(p):
    p.line(WOOD, (0, -17), (0, 0), 4)
    p.poly(STEEL, ((-10, -4), (10, -4), (10, 5), (-10, 5)))
    for a, b, c in (((-3, 7), (-8, 12), (-17, 14)), ((0, 7), (1, 13), (-2, 18)),
                    ((3, 7), (9, 11), (17, 15))):
        p.line(FIRE, a, b, 2.5)
        p.line(FIRE, b, c, 2)


def _hold_fast(p):
    p.poly((120, 112, 104), ((-15, 16), (15, 16), (11, 9), (-11, 9)))
    _shield(p, 0, -3, 0.8)
    p.line(GOLD, (0, -13), (0, 7), 2)


def _strongman(p):
    p.poly(SKIN, ((-15, 12), (-13, -8), (-7, -11), (-4, -3), (4, -7), (14, 1), (13, 10),
                  (2, 14)))
    p.dot(SKIN, -9, -11, 5)
    p.arc((150, 112, 78), 4, 2, 6, 0.3, 2.6, 2)


def _warlord(p):
    p.line(WOOD, (-8, -17), (-8, 17), 3)
    p.poly(RED, ((-7, -16), (15, -13), (9, -5), (15, 3), (-7, 3)))
    _star(p, BRIGHT, 1, -6, 6, 5, 0.45)


def _shield_wall(p):
    for x in (-10, 10, 0):
        _shield(p, x, 0 if x else 2, 0.78, (170, 178, 196) if x else STEEL)


def _last_bastion(p):
    p.poly((142, 138, 146), ((-13, 16), (-13, -6), (-15, -6), (-15, -14), (-8, -14),
                             (-8, -10), (-4, -10), (-4, -14), (4, -14), (4, -10),
                             (8, -10), (8, -14), (15, -14), (15, -6), (13, -6), (13, 16)))
    p.poly(DARK, ((-4, 16), (-4, 6), (0, 2), (4, 6), (4, 16)))
    p.dot(RED, 0, -3, 3)


def _armor_break(p):
    p.poly(STEEL, ((-13, -12), (-5, -9), (5, -9), (13, -12), (10, 14), (-10, 14)))
    for a, b in (((1, -9), (-3, -2)), ((-3, -2), (3, 4)), ((3, 4), (-2, 14))):
        p.line(DARK, a, b, 2.5)
    p.blade((4, 2), (17, -15), 2.5)


def _heroic_leap(p):
    p.arc(GOLD, 0, 8, 15, 0.3, 2.85, 3)
    p.poly(GOLD, ((18, 9), (8, 5), (15, -3)))
    p.dot(SKIN, 0, -11, 3.5)
    p.poly(RED, ((-4, -7), (4, -7), (6, 3), (-7, 2)))


def _bleeding_momentum(p):
    _axe(p, -1, 0)
    for x, y, r in ((8, 4, 3), (11, 11, 2.4), (4, 12, 2)):
        p.dot(RED, x, y, r)
    p.arc(RED, 0, 0, 17, 2.2, 4.4, 2.5)


def _lethal_defense(p):
    _shield(p, 0, 1, 1.0, (120, 130, 156))
    _skull(p, 0, 0, 0.62)


def _enhanced_combo(p):
    for index, color in enumerate((GOLD, FIRE, RED)):
        x = -10 + index * 9
        p.blade((x + 6, -14 + index), (x - 3, 13), 3, color)


def _arena_king(p):
    p.poly(GOLD, ((-14, 9), (-16, -9), (-7, -1), (0, -14), (7, -1), (16, -9), (14, 9)))
    p.line(BRIGHT, (-14, 12), (14, 12), 4)
    for x in (-15, 0, 15):
        p.dot(RED, x, -11 if x else -15, 2.4)


def _glowing_blade(p):
    p.line((120, 24, 20), (-9, 13), (10, -15), 10)
    p.line(FIRE, (-8, 12), (10, -15), 6)
    p.line(FLAME, (-7, 10), (9, -14), 2.5)
    p.line(GOLD, (-13, 7), (-3, 14), 3)


def _sword_wind(p):
    for r, color in ((17, (120, 150, 176)), (12, BLUE), (7, (236, 246, 255))):
        p.arc(color, -6, 0, r, -1.0, 1.0, 3)


def _flowing_stance(p):
    p.dot(SKIN, 0, -12, 4)
    p.poly((186, 60, 52), ((-4, -7), (4, -7), (8, 14), (-8, 14)))
    p.arc(BLUE, 0, 2, 16, 0.6, 2.4, 2.5)
    p.arc(BLUE, 0, 2, 16, 3.7, 5.6, 2.5)


def _first_strike(p):
    p.blade((12, -14), (-10, 12), 4)
    _star(p, BRIGHT, 11, -11, 8, 4, 0.25)
    p.line(BRIGHT, (-14, -13), (-14, -3), 3)


# --- Varázsló ---------------------------------------------------------------
def _empowering_meal(p):
    _bowl(p, (92, 74, 150))
    _star(p, ARCANE, 0, -7, 9)


def _scroll(p):
    p.poly(PAPER, ((-11, -13), (11, -13), (11, 13), (-11, 13)))
    for y in (-14, 14):
        p.line(WOOD, (-14, y), (14, y), 4)


def _scholars_intuition(p):
    _scroll(p)
    p.dot(BLUE, 0, 0, 7)
    p.dot(PAPER, 0, 0, 4)
    p.dot(DARK, 0, 0, 1.8)


def _lingering_magic(p):
    p.blade((9, -15), (-9, 11), 4)
    for x, y, r in ((12, 2, 3), (5, 10, 2.4), (-12, -8, 2.6), (14, 12, 2)):
        p.dot(ARCANE, x, y, r)


def _spark_spray(p):
    p.line(WOOD, (-17, 13), (-8, 5), 4)
    for a, b in (((-5, 2), (8, -14)), ((-4, 4), (15, -5)), ((-4, 6), (16, 7)),
                 ((-6, 8), (8, 15))):
        p.line(FIRE, a, b, 3)
        p.dot(FLAME, b[0], b[1], 2.6)


def _backup_barrier(p):
    p.dot((58, 84, 132), 0, 0, 15)
    p.dot(ICE, 0, 0, 15, 2.5)
    p.arc((236, 248, 255), 0, 0, 10, 1.8, 3.0, 2.5)


def _energizing_meal(p):
    _bowl(p, (62, 108, 158))
    p.poly(BRIGHT, ((3, -18), (-6, -6), (-1, -6), (-3, 1), (6, -10), (1, -10)))


def _inscribed_power(p):
    _scroll(p)
    p.poly(DEEP, ((0, -10), (9, 6), (-9, 6)), 2.5)
    p.dot(ARCANE, 0, 1, 3)


def _arcane_vision(p):
    p.line((104, 98, 96), (-16, -13), (16, -13), 3)
    p.line((104, 98, 96), (-16, 13), (16, 13), 3)
    _eye(p, ARCANE)


def _blink(p):
    _star(p, DEEP, -9, 8, 9)
    _star(p, ARCANE, 8, -7, 12)
    for t in (0.25, 0.5, 0.75):
        p.dot((226, 210, 255), -9 + 17 * t, 8 - 15 * t, 1.6)


def _mana_shield(p):
    _shield(p, 0, 0, 1.0, (56, 92, 172), ICE)
    p.poly((206, 232, 255), ((0, -9), (6, 2), (0, 9), (-6, 2)))


def _desperate_power(p):
    p.poly(RED, ((0, 14), (-13, 0), (-12, -8), (-6, -11), (0, -6), (6, -11), (12, -8),
                 (13, 0)))
    p.poly(BRIGHT, ((2, -13), (-6, 1), (-1, 1), (-3, 12), (6, -3), (1, -3)))


def _elemental_master(p):
    _flame(p, -8, -6, 0.62)
    _star(p, ICE, 9, -7, 9, 6, 0.4)
    p.poly(BRIGHT, ((3, 0), (-6, 10), (-1, 10), (-3, 18), (6, 7), (1, 7)))


def _gravity_well(p):
    for r, start in ((16, 0.0), (11, 2.1), (6, 4.2)):
        p.arc(ARCANE, 0, 0, r, start, start + 3.6, 3)
    p.dot(DARK, 0, 0, 4)


def _spell_echo(p):
    for x, r, color in ((-9, 5, ARCANE), (0, 9, (146, 108, 210)), (5, 13, DEEP)):
        p.arc(color, x, 0, r, -1.1, 1.1, 3)
    p.dot((240, 230, 255), -12, 0, 4)


def _meteor(p):
    for a, b in (((-2, -2), (14, -17)), ((-6, -5), (6, -18)), ((3, 2), (18, -9))):
        p.line(FIRE, a, b, 4)
    p.dot(FLAME, -5, 5, 11)
    p.dot((112, 66, 46), -5, 5, 8)
    p.dot((78, 46, 34), -7, 7, 2.5)


def _arcane_body(p):
    p.dot(ARCANE, 0, -11, 5)
    p.poly(ARCANE, ((-9, -4), (9, -4), (6, 15), (-6, 15)))
    p.line((240, 230, 255), (0, -4), (0, 13), 2)
    p.arc(DEEP, 0, 0, 17, 0.4, 2.7, 2)
    p.arc(DEEP, 0, 0, 17, 3.6, 5.8, 2)


def _raise_skeleton(p):
    p.poly((86, 66, 50), ((-16, 16), (16, 16), (11, 8), (-11, 8)))
    _skull(p, 0, -5, 0.9, SOUL)


def _bone_army(p):
    for x, y, s in ((-10, -3, 0.55), (10, -3, 0.55), (0, 4, 0.75)):
        _skull(p, x, y, s)


def _soul_servants(p):
    p.poly((150, 196, 214), ((-10, 15), (-10, -4), (-6, -13), (0, -15), (6, -13), (10, -4),
                             (10, 15), (5, 10), (0, 15), (-5, 10)))
    p.dot(SOUL, -4, -4, 2.6)
    p.dot(SOUL, 4, -4, 2.6)


def _dark_bond(p):
    _skull(p, 0, -6, 0.6)
    for x in (-10, 0, 10):
        p.oval(SOUL, x, 11, 6, 3.6, 2.5)


def _bone_blast(p):
    _star(p, FIRE, 0, 0, 18, 8, 0.5)
    _bone(p, (-9, 8), (8, -8))
    _bone(p, (-8, -8), (9, 8))


def _soul_siphon(p):
    p.poly(RED, ((-6, 9), (-14, 1), (-13, -5), (-9, -7), (-6, -4), (-3, -7), (1, -5), (2, 1)))
    for i in range(4):
        p.dot(SOUL, 4 + i * 4, 2 - i * 4, 3.4 - i * 0.5)


def _soul_eater(p):
    p.dot(SOUL, 0, 0, 14)
    p.poly(DARK, ((-11, -1), (11, -1), (7, 9), (-7, 9)))
    for x in (-8, -3, 2, 7):
        p.poly(BONE, ((x - 2, -1), (x + 3, -1), (x + 0.5, 4)))
    p.dot(BRIGHT, -5, -7, 2)
    p.dot(BRIGHT, 5, -7, 2)


def _blood_pact(p):
    p.poly(RED, ((0, -16), (9, 1), (8, 9), (0, 14), (-8, 9), (-9, 1)))
    p.poly((120, 20, 34), ((0, -5), (6, 7), (-6, 7)), 2)


def _hex(p):
    p.dot(SOUL, 0, 0, 16, 2.5)
    points = [(math.sin(i * math.tau * 2 / 5) * 14, -math.cos(i * math.tau * 2 / 5) * 14)
              for i in range(6)]
    for a, b in zip(points, points[1:]):
        p.line(SOUL, a, b, 2)
    p.dot(RED, 0, 0, 3)


# --- Kóborló ----------------------------------------------------------------
def _natures_bounty(p):
    for x, y in ((-6, 5), (5, 7), (0, -2)):
        p.dot((196, 48, 72), x, y, 6)
        p.dot((250, 170, 180), x - 2, y - 2, 1.6)
    _leaf(p, 7, -11, 0.7, 0.9)


def _survivalists_intuition(p):
    _bow(p, -4, 0, 15)
    p.dot(BRIGHT, 9, 4, 6.5, 3)
    p.line(WOOD, (13, 9), (18, 15), 3.5)


def _followup_strike(p):
    _arrow(p, (-17, -4), (6, -14))
    p.blade((15, 1), (-6, 14), 3.5)


def _evasive_hop(p):
    p.arc(GREEN, -2, 8, 13, 0.4, 2.8, 3)
    p.poly(GREEN, ((-18, 9), (-8, 6), (-14, -3)))
    _arrow(p, (0, -10), (18, -14))


def _natures_aid(p):
    _shield(p, 0, 0, 1.0, (122, 86, 52), LEAF)
    _leaf(p, 0, 0, 0.9, 0.4)


def _invigorating_meal(p):
    _bowl(p, (92, 142, 70))
    for x in (-9, -1, 7):
        p.poly(BRIGHT, ((x, -14), (x + 7, -8), (x, -2)))


def _durable_projectiles(p):
    p.blade((-4, -15), (-10, 13), 3)
    p.blade((7, -15), (1, 13), 3)
    _shield(p, 10, 8, 0.5, BRIGHT)


def _heightened_senses(p):
    p.poly(SKIN, ((-6, -12), (3, -14), (8, -6), (4, 2), (3, 11), (-3, 13), (-6, 5)))
    p.arc((150, 112, 78), 0, -5, 4, -1.4, 1.8, 2)
    for r in (10, 15):
        p.arc(GREEN, 4, -2, r, -0.8, 0.8, 2.5)


def _triple_shot(p):
    for end in ((16, -13), (18, 0), (16, 13)):
        _arrow(p, (-15, 0), end, STEEL, 2)


def _seer_shot(p):
    _eye(p, (72, 190, 188), 5)
    _arrow(p, (0, -19), (0, -5), BRIGHT)


def _strong_string(p):
    _bow(p, 2, 0, 17)
    p.line(BRIGHT, (1, -16), (1, 16), 2.5)
    _star(p, BRIGHT, 1, 0, 6)


def _born_hunter(p):
    p.poly((150, 118, 82), ((-14, -14), (-7, -8), (7, -8), (14, -14), (12, 2), (5, 10),
                            (0, 15), (-5, 10), (-12, 2)))
    p.dot(BRIGHT, -5, -1, 2.6)
    p.dot(BRIGHT, 5, -1, 2.6)
    p.dot(DARK, 0, 12, 2.6)


def _thorn_net(p):
    p.arc(LEAF, 0, 0, 14, 0, math.tau, 3)
    for i in range(8):
        a = i * math.tau / 8
        c, s = math.cos(a), math.sin(a)
        p.poly(GREEN, ((c * 19, s * 19), (c * 11 - s * 3, s * 11 + c * 3),
                       (c * 11 + s * 3, s * 11 - c * 3)))
    p.line(LEAF, (-10, -10), (10, 10), 2)
    p.line(LEAF, (10, -10), (-10, 10), 2)


def _arrow_rain(p):
    for x, y in ((-11, 2), (-2, 10), (7, 4), (14, 13)):
        _arrow(p, (x + 4, y - 18), (x, y), STEEL, 2)
    p.line(WOOD, (-16, 16), (17, 16), 2)


def _piercing_shot(p):
    for x in (-5, 5):
        p.oval((150, 78, 70), x, 0, 3.6, 12, 3)
    _arrow(p, (-18, 0), (19, 0), BRIGHT)


def _predator(p):
    for x in (-9, 0, 9):
        p.line(RED, (x + 5, -15), (x - 4, 15), 4)
        p.line((250, 140, 120), (x + 4, -12), (x, 2), 1.5)


def _overgrowth(p):
    for x, h, lean in ((-13, 14, -3), (-8, 24, -2), (-2, 30, 1), (4, 25, 3), (9, 28, 5),
                       (14, 16, 4)):
        p.poly(GREEN if x % 2 else LEAF, ((x - 3, 16), (x + 3, 16), (x + lean, 16 - h)))


def _barkskin(p):
    p.poly((122, 84, 50), ((-11, -16), (11, -16), (13, 16), (-13, 16)))
    for x in (-7, 0, 7):
        p.line((78, 52, 32), (x, -15), (x + 1, 15), 2)
    p.oval((78, 52, 32), 2, 2, 4, 6, 2)


def _shielding_dew(p):
    p.poly(ICE, ((0, -16), (9, 1), (8, 9), (0, 14), (-8, 9), (-9, 1)))
    _shield(p, 0, 5, 0.48, (72, 130, 180), (236, 248, 255))


def _durable_tips(p):
    _arrow(p, (-15, 13), (13, -13), GREEN, 3)
    for x, y in ((14, -2), (8, 6)):
        p.dot(GREEN, x, y, 2.4)


def _forest_wrath(p):
    p.line(WOOD, (0, 16), (0, -2), 5)
    p.line(WOOD, (0, 2), (-9, -7), 3)
    p.line(WOOD, (0, 2), (9, -7), 3)
    for x, y in ((-10, -9), (10, -9), (0, -12)):
        p.dot(GREEN, x, y, 6.5)
    p.dot(RED, -3, -11, 1.8)
    p.dot(RED, 4, -11, 1.8)


def _farsight(p):
    p.poly(GOLD, ((-16, 9), (-13, 14), (3, 5), (0, -1)))
    p.poly(WOOD, ((0, -2), (4, 5), (17, -4), (12, -12)))
    p.dot(ICE, 14, -8, 3.6)


def _shared_enchantment(p):
    _bow(p, -7, 0, 14)
    p.blade((13, -14), (7, 12), 3)
    _star(p, ARCANE, 3, -1, 6)


def _steady_breath(p):
    p.dot(GREEN, 0, 0, 15, 2)
    p.dot(GREEN, 0, 0, 8, 2)
    p.dot(BRIGHT, 0, 0, 3)
    for y in (-4, 4):
        p.arc(ICE, -14, y, 5, -1.0, 2.0, 2)


def _headshot(p):
    _skull(p, 0, 0, 0.85)
    p.dot(RED, 0, -3, 15, 2)
    for a, b in (((0, -20), (0, -11)), ((0, 5), (0, 14)), ((-18, -3), (-9, -3)),
                 ((9, -3), (18, -3))):
        p.line(RED, a, b, 2)


_PARTS = {"_shield", "_bowl", "_bow", "_arrow", "_flame", "_skull", "_bone", "_leaf",
          "_star", "_eye", "_axe", "_scroll"}
ICONS = {name[1:]: painter for name, painter in list(globals().items())
         if name.startswith("_") and name not in _PARTS and callable(painter)
         and getattr(painter, "__module__", "") == __name__}
