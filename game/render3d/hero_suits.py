"""The crown of the dwarf king and the heroic armour it makes of a suit.

The four outfits follow the sixth-tier heroes of the original game: the
warrior in blue steel with golden shoulders, the mage in a long red robe with a
blue stone, the rogue in loose grey with a magenta scarf, the huntress in a
teal hooded cloak.  The eight paths, which have no armour of their own there,
are variations on the outfit of their class.  Everything is our own geometry in the space of
:mod:`armor_models` (feet at z = 0, front is -y); arms, legs and hood take the
colours of the outfit (``dye``).  They look the same at every upgrade level.
"""

from __future__ import annotations

import math
from functools import lru_cache

from game.render3d.armor_models import _collar, _loft, _slab, _stud, _torso
from game.render3d.geometry import Face, Mesh, shade

SKIN, SKIN_DARK = (222, 180, 140), (196, 150, 114)     # as in hero_models
# The palette of the original sprites.
STEEL, SKY, WHITE, NAVY = (84, 103, 129), (137, 171, 185), (226, 246, 250), (52, 56, 84)
SUN, ORANGE = (255, 200, 104), (232, 138, 44)
RED, BLOOD, WINE, GILT, SAPPHIRE = (195, 36, 8), (143, 35, 13), (96, 26, 16), (204, 153, 12), (51, 62, 255)
ASH, SLATE, SOOT, MAGENTA, PLUM = (122, 122, 124), (92, 92, 94), (52, 52, 54), (179, 0, 104), (116, 6, 72)
TEAL, LAGOON, DEEP, INK, MINT = (20, 140, 165), (16, 111, 147), (12, 72, 104), (4, 46, 76), (130, 202, 156)


def _pad(mesh: Mesh, color, edge, x=0.278, z=0.815, wide=0.086, deep=0.104, tall=0.085) -> None:
    """A short, square shoulder piece."""
    for sign in (-1, 1):
        mesh.add(_loft([(z, wide, deep, sign * x, 0.0), (z + 0.018, wide, deep, sign * x, 0.0),
                        (z + tall, wide * 0.80, deep * 0.82, sign * (x - 0.014), 0.0)], [edge, color]))


def harcos() -> Mesh:
    """Blue steel: two bright bands across the chest, golden shoulders."""
    mesh = Mesh()
    _torso(mesh, NAVY, STEEL, STEEL, 1.02)
    for side in (-1, 1):
        for z0, z1, y0, y1, wide in ((0.735, 0.822, 0.184, 0.160, 0.158), (0.590, 0.655, 0.166, 0.178, 0.150)):
            mesh.add(_loft([(z0, wide, 0.012, 0.0, side * y0), (z1, wide * 0.97, 0.012, 0.0, side * y1)], [WHITE]))
            for sign in (-1, 1):                # the bands dull towards the arms
                mesh.add(_loft([(z0, 0.022, 0.012, sign * (wide + 0.016), side * (y0 - 0.012)),
                                (z1, 0.022, 0.012, sign * (wide + 0.014), side * (y1 - 0.012))], [SKY]))
    mesh.add(_loft([(0.486, 0.234, 0.162), (0.540, 0.230, 0.160)], [NAVY], cut=0.055))
    mesh.add(_slab(-0.052, 0.052, -0.180, -0.160, 0.488, 0.538, WHITE))
    for sign in (-1, 1):                        # dark plates over the hips
        mesh.add(_loft([(0.318, 0.090, 0.146, sign * 0.122, 0.0), (0.336, 0.090, 0.146, sign * 0.122, 0.0),
                        (0.490, 0.094, 0.140, sign * 0.112, 0.0)], [SKY, STEEL]))
    _pad(mesh, SUN, ORANGE)
    _collar(mesh, STEEL, 0.050, 0.140)
    return mesh


def varazslo() -> Mesh:
    """A long red robe; a golden collar runs down to a blue stone."""
    mesh = Mesh()
    mesh.add(_loft([(0.065, 0.300, 0.262), (0.105, 0.296, 0.256), (0.480, 0.216, 0.164), (0.700, 0.238, 0.166),
                    (0.850, 0.208, 0.138)], [WINE, RED, RED, RED], cut=0.075))
    for side in (-1, 1):                        # a darker fold on either side of the middle
        for sign in (-1, 1):
            mesh.add(_loft([(0.110, 0.030, 0.010, sign * 0.150, side * 0.258), (0.480, 0.020, 0.010, sign * 0.112, side * 0.166)],
                           [BLOOD]))
    mesh.add(_loft([(0.470, 0.222, 0.170), (0.505, 0.220, 0.168)], [BLOOD], cut=0.055))
    for sign in (-1, 1):
        mesh.add(_loft([(0.685, 0.026, 0.010, sign * 0.022, -0.174), (0.790, 0.028, 0.010, sign * 0.084, -0.166),
                        (0.868, 0.030, 0.012, sign * 0.128, -0.126)], [GILT, GILT]))
        # Wide sleeves, hemmed with gold where the arms come out.
        mesh.add(_loft([(0.640, 0.088, 0.104, sign * 0.292, 0.0), (0.668, 0.087, 0.103, sign * 0.290, 0.0),
                        (0.850, 0.068, 0.092, sign * 0.252, 0.0), (0.910, 0.046, 0.064, sign * 0.232, 0.0)],
                       [GILT, RED, RED]))
    mesh.add(_loft([(0.664, 0.030, 0.012, 0.0, -0.186), (0.716, 0.030, 0.012, 0.0, -0.188)], [GILT]))
    mesh.add(_stud(0.0, -0.200, 0.690, 0.056, SAPPHIRE, glow=0.45))
    # The dark lining stands up behind the neck.
    mesh.add(_loft([(0.846, 0.142, 0.112, 0.0, 0.014), (0.935, 0.168, 0.126, 0.0, 0.034)], [WINE],
                   cut=0.045, top=False, bottom=False, skip=(0,)))
    _collar(mesh, WINE, 0.026, 0.128)
    return mesh


def zsivany() -> Mesh:
    """A loose grey garb with a pale buckle, and the magenta scarf."""
    mesh = Mesh()
    mesh.add(_loft([(0.300, 0.236, 0.172), (0.505, 0.212, 0.146), (0.700, 0.240, 0.164), (0.850, 0.212, 0.138)],
                   [SLATE, ASH, ASH], cut=0.060))
    for side in (-1, 1):                        # hanging folds
        for x, tone in ((-0.118, SLATE), (-0.030, shade(ASH, 1.12)), (0.082, SLATE)):
            mesh.add(_loft([(0.305, 0.020, 0.008, x * 1.15, side * 0.176), (0.500, 0.016, 0.008, x, side * 0.150),
                            (0.700, 0.018, 0.008, x, side * 0.168), (0.830, 0.014, 0.008, x * 0.9, side * 0.144)],
                           [tone, tone, tone]))
    mesh.add(_loft([(0.480, 0.222, 0.160), (0.528, 0.220, 0.158)], [SOOT], cut=0.055))
    mesh.add(_slab(-0.056, 0.034, -0.178, -0.158, 0.480, 0.528, (224, 224, 224)))
    _pad(mesh, ASH, SLATE, x=0.272, z=0.760, wide=0.086, deep=0.106, tall=0.120)
    mesh.add(_loft([(0.250, 0.178, 0.010, 0.0, 0.226), (0.600, 0.184, 0.010, 0.0, 0.196), (0.880, 0.148, 0.010, 0.0, 0.140)],
                   [SOOT, SLATE]))               # the short cape
    mesh.add(_loft([(0.834, 0.150, 0.126, 0.0, -0.004), (0.880, 0.158, 0.136, 0.0, -0.008), (0.930, 0.118, 0.110)],
                   [PLUM, MAGENTA], cut=0.045, top=PLUM))
    mesh.add(_loft([(0.690, 0.030, 0.008, -0.090, -0.186), (0.850, 0.036, 0.008, -0.068, -0.150)], [MAGENTA]))
    return mesh


def koborlo() -> Mesh:
    """The teal cloak: pale edges, dark inside, closed by a mint scarf."""
    mesh = Mesh()
    mesh.add(_loft([(0.300, 0.204, 0.142), (0.500, 0.176, 0.122), (0.700, 0.196, 0.136), (0.850, 0.176, 0.116)],
                   [INK, DEEP, DEEP], cut=0.050))
    mesh.add(_loft([(0.478, 0.186, 0.132), (0.518, 0.184, 0.130)], [TEAL], cut=0.045))
    # Narrow at the waist, wide at the shins, and open in front.
    mesh.add(_loft([(0.110, 0.316, 0.262, 0.0, 0.030), (0.160, 0.308, 0.254, 0.0, 0.028), (0.500, 0.250, 0.186, 0.0, 0.016),
                    (0.700, 0.262, 0.178), (0.850, 0.222, 0.146), (0.905, 0.150, 0.116)],
                   [TEAL, LAGOON, LAGOON, LAGOON, TEAL], cut=0.085, skip=(0,), bottom=False, top=INK))
    for sign in (-1, 1):                        # the edges of the opening catch the light
        mesh.add(_loft([(0.112, 0.016, 0.012, sign * 0.228, -0.238), (0.500, 0.016, 0.012, sign * 0.166, -0.172),
                        (0.700, 0.018, 0.012, sign * 0.150, -0.180), (0.865, 0.022, 0.014, sign * 0.092, -0.140)],
                       [TEAL, TEAL, TEAL]))
    _pad(mesh, LAGOON, TEAL, x=0.266, z=0.770, wide=0.080, deep=0.108, tall=0.118)
    mesh.add(_loft([(0.826, 0.140, 0.122, 0.0, -0.014), (0.872, 0.146, 0.130, 0.0, -0.014), (0.918, 0.112, 0.106)],
                   [shade(MINT, 0.82), MINT], cut=0.045, top=INK))
    mesh.add(_stud(0.0, -0.152, 0.846, 0.040, (255, 244, 128), glow=0.15))
    return mesh


# --- the eight paths -------------------------------------------------------------
# Each keeps the cut of its class and shows at a glance what has become of it.

def _robe(cloth, dark, lining, edge, hem=0.065) -> Mesh:
    """The mage's robe without its ornaments."""
    mesh = Mesh()
    mesh.add(_loft([(hem, 0.300, 0.262), (hem + 0.040, 0.296, 0.256), (0.480, 0.216, 0.164), (0.700, 0.238, 0.166),
                    (0.850, 0.208, 0.138)], [edge, cloth, cloth, cloth], cut=0.075))
    for side in (-1, 1):
        for sign in (-1, 1):
            mesh.add(_loft([(hem + 0.045, 0.030, 0.010, sign * 0.150, side * 0.258),
                            (0.480, 0.020, 0.010, sign * 0.112, side * 0.166)], [dark]))
    mesh.add(_loft([(0.470, 0.222, 0.170), (0.505, 0.220, 0.168)], [dark], cut=0.055))
    for sign in (-1, 1):
        mesh.add(_loft([(0.640, 0.088, 0.104, sign * 0.292, 0.0), (0.668, 0.087, 0.103, sign * 0.290, 0.0),
                        (0.850, 0.068, 0.092, sign * 0.252, 0.0), (0.910, 0.046, 0.064, sign * 0.232, 0.0)],
                       [edge, cloth, cloth]))
    _collar(mesh, lining, 0.026, 0.128)
    return mesh


def _cloak(cloth, edge, inside, ink, low=0.110) -> Mesh:
    """The huntress's cloak over its dark tunic, open in front."""
    mesh = Mesh()
    mesh.add(_loft([(0.300, 0.204, 0.142), (0.500, 0.176, 0.122), (0.700, 0.196, 0.136), (0.850, 0.176, 0.116)],
                   [ink, inside, inside], cut=0.050))
    mesh.add(_loft([(low, 0.316, 0.262, 0.0, 0.030), (low + 0.050, 0.308, 0.254, 0.0, 0.028),
                    (0.500, 0.250, 0.186, 0.0, 0.016), (0.700, 0.262, 0.178), (0.850, 0.222, 0.146), (0.905, 0.150, 0.116)],
                   [edge, cloth, cloth, cloth, edge], cut=0.085, skip=(0,), bottom=False, top=ink))
    for sign in (-1, 1):
        mesh.add(_loft([(low + 0.002, 0.016, 0.012, sign * 0.228, -0.238), (0.500, 0.016, 0.012, sign * 0.166, -0.172),
                        (0.700, 0.018, 0.012, sign * 0.150, -0.180), (0.865, 0.022, 0.014, sign * 0.092, -0.140)],
                       [edge, edge, edge]))
    return mesh


def _wrap(mesh: Mesh, low, high, inside) -> None:
    """A scarf wound round the neck."""
    mesh.add(_loft([(0.834, 0.150, 0.126, 0.0, -0.004), (0.880, 0.158, 0.136, 0.0, -0.008), (0.930, 0.118, 0.110)],
                   [low, high], cut=0.045, top=inside))


def gladiator() -> Mesh:
    """Gilded breastplate, one mighty pauldron, a champion's belt and leather strips."""
    hide = (126, 74, 40)
    mesh = Mesh()
    _torso(mesh, NAVY, STEEL, STEEL, 1.02)
    for side in (-1, 1):                        # the two halves of a muscled plate
        for sign in (-1, 1):
            mesh.add(_loft([(0.660, 0.074, 0.016, sign * 0.082, side * 0.168), (0.745, 0.080, 0.024, sign * 0.082, side * 0.180),
                            (0.822, 0.070, 0.014, sign * 0.078, side * 0.156)], [ORANGE, SUN]))
            mesh.add(_loft([(0.566, 0.056, 0.012, sign * 0.060, side * 0.156), (0.648, 0.062, 0.014, sign * 0.064, side * 0.168)], [SUN]))
    for i in range(9):                          # strips of leather tipped with metal
        t = math.tau * i / 9 - math.pi / 2
        x, y = math.cos(t) * 0.205, math.sin(t) * 0.150
        mesh.add(_loft([(0.290, 0.030, 0.014, x * 1.12, y * 1.14), (0.318, 0.032, 0.014, x * 1.10, y * 1.12),
                        (0.480, 0.034, 0.014, x, y)], [SUN, hide]))
    mesh.add(_loft([(0.474, 0.242, 0.172), (0.556, 0.238, 0.168)], [hide], cut=0.055))
    mesh.add(_loft([(0.462, 0.040, 0.016, 0.0, -0.182), (0.515, 0.074, 0.018, 0.0, -0.182), (0.568, 0.040, 0.016, 0.0, -0.182)],
                   [SUN, SUN]))
    mesh.add(_stud(0.0, -0.200, 0.515, 0.058, (226, 52, 30), glow=0.3))
    # His sword arm is free; the other side carries three heavy plates.
    for i in range(3):
        mesh.add(_loft([(0.742 + 0.058 * i, 0.112 - 0.012 * i, 0.136 - 0.012 * i, -0.304 + 0.024 * i, 0.0),
                        (0.764 + 0.058 * i, 0.110 - 0.012 * i, 0.134 - 0.012 * i, -0.302 + 0.024 * i, 0.0),
                        (0.828 + 0.050 * i, 0.072 - 0.010 * i, 0.096 - 0.010 * i, -0.276 + 0.022 * i, 0.0)], [ORANGE, SUN]))
    mesh.add(_loft([(0.800, 0.060, 0.082, 0.262, 0.0), (0.880, 0.048, 0.066, 0.240, 0.0)], [hide]))
    _collar(mesh, hide, 0.040, 0.138)
    return mesh


#: The Kensai's trousers, tucked into his boots.
TROUSERS = (62, 58, 68)


def kensai() -> Mesh:
    """No armour: a sleeveless red vest over the bare chest, silver on the shoulders."""
    red, dark, silver = (160, 26, 32), (104, 17, 24), (156, 164, 180)
    mesh = Mesh()
    # Broad chest and narrow waist; the skin shows where the vest stands open.
    mesh.add(_loft([(0.400, 0.186, 0.126), (0.520, 0.176, 0.122), (0.700, 0.226, 0.150), (0.800, 0.222, 0.146), (0.860, 0.150, 0.108)],
                   [TROUSERS, SKIN, SKIN, SKIN], cut=0.050))
    for sign in (-1, 1):                        # chest and belly, lightly modelled
        mesh.add(_loft([(0.700, 0.046, 0.010, sign * 0.050, -0.150), (0.745, 0.050, 0.018, sign * 0.052, -0.154),
                        (0.800, 0.044, 0.008, sign * 0.050, -0.144)], [SKIN_DARK, SKIN]))
        for z in (0.580, 0.630):
            mesh.add(_loft([(z, 0.024, 0.008, sign * 0.028, -0.136), (z + 0.034, 0.024, 0.010, sign * 0.028, -0.142)], [shade(SKIN, 0.94)]))
        # Each half of the vest: front, side and a flap that parts over the thigh.
        mesh.add(_loft([(0.520, 0.062, 0.016, sign * 0.136, -0.138), (0.700, 0.066, 0.018, sign * 0.158, -0.158),
                        (0.805, 0.056, 0.016, sign * 0.150, -0.150), (0.872, 0.040, 0.016, sign * 0.118, -0.112)], [red, red, red]))
        mesh.add(_loft([(0.520, 0.010, 0.018, sign * 0.076, -0.146), (0.700, 0.010, 0.020, sign * 0.094, -0.166),
                        (0.805, 0.010, 0.018, sign * 0.096, -0.156), (0.872, 0.010, 0.016, sign * 0.084, -0.118)], [dark, dark, dark]))
        mesh.add(_loft([(0.520, 0.016, 0.134, sign * 0.198, 0.0), (0.700, 0.018, 0.152, sign * 0.238, 0.0), (0.768, 0.014, 0.136, sign * 0.226, 0.0)],
                       [red, red]))
        mesh.add(_loft([(0.262, 0.074, 0.014, sign * 0.136, -0.170), (0.284, 0.074, 0.014, sign * 0.136, -0.168), (0.500, 0.072, 0.014, sign * 0.112, -0.138)],
                       [dark, red]))
        mesh.add(_loft([(0.276, 0.014, 0.116, sign * 0.222, 0.010), (0.298, 0.014, 0.116, sign * 0.221, 0.010), (0.500, 0.014, 0.110, sign * 0.192, 0.0)],
                       [dark, red]))
        # A pointed silver plate over each shoulder.
        mesh.add(_loft([(0.836, 0.082, 0.088, sign * 0.262, 0.0), (0.858, 0.080, 0.086, sign * 0.262, 0.0), (0.906, 0.046, 0.054, sign * 0.240, 0.0)],
                       [shade(silver, 0.74), silver]))
        mesh.add(_loft([(0.840, 0.012, 0.050, sign * 0.340, 0.0), (0.874, 0.016, 0.030, sign * 0.366, 0.0), (0.884, 0.002, 0.004, sign * 0.412, 0.0)],
                       [silver, silver]))
    mesh.add(_loft([(0.520, 0.190, 0.018, 0.0, 0.132), (0.700, 0.234, 0.020, 0.0, 0.162), (0.805, 0.216, 0.018, 0.0, 0.156), (0.880, 0.126, 0.018, 0.0, 0.112)],
                   [red, red, red]))
    mesh.add(_loft([(0.262, 0.206, 0.014, 0.0, 0.176), (0.284, 0.205, 0.014, 0.0, 0.174), (0.500, 0.182, 0.014, 0.0, 0.130)], [dark, red]))
    # A stitched seam runs round the vest where its two parts meet.
    mesh.add(_loft([(0.692, 0.180, 0.006, 0.0, 0.182), (0.708, 0.180, 0.006, 0.0, 0.182)], [dark]))
    for sign in (-1, 1):
        mesh.add(_loft([(0.692, 0.052, 0.006, sign * 0.160, -0.176), (0.708, 0.052, 0.006, sign * 0.160, -0.176)], [dark]))
    hide = (98, 62, 36)
    mesh.add(_loft([(0.474, 0.208, 0.150), (0.536, 0.204, 0.148)], [hide], cut=0.055))
    mesh.add(_slab(-0.040, 0.040, -0.170, -0.148, 0.470, 0.540, (206, 172, 84)))
    for x in (-0.118, 0.106):                   # pouches on the belt
        mesh.add(_slab(x - 0.026, x + 0.026, -0.184, -0.146, 0.462, 0.524, shade(hide, 1.25)))
    return mesh


def kensai_arm(sign: int) -> Mesh:
    """A swordmaster's bare arm: shoulder, biceps, forearm, black bracer."""
    black = (38, 36, 42)
    mesh = Mesh()
    mesh.add(_loft([(-0.120, 0.060, 0.062, 0.006 * sign, 0.0), (-0.040, 0.082, 0.080, 0.010 * sign, 0.0), (0.020, 0.062, 0.064, -0.006 * sign, 0.0),
                    (0.040, 0.030, 0.034, -0.016 * sign, 0.0)], [SKIN, shade(SKIN, 1.04), SKIN], cut=0.022))
    mesh.add(_loft([(-0.240, 0.046, 0.050), (-0.165, 0.068, 0.074, 0.004 * sign, -0.006), (-0.100, 0.060, 0.064, 0.004 * sign, 0.0)],
                   [SKIN_DARK, SKIN], cut=0.020))
    mesh.add(_loft([(-0.300, 0.058, 0.060), (-0.262, 0.064, 0.066), (-0.222, 0.048, 0.052)], [SKIN, SKIN], cut=0.018))
    mesh.add(_loft([(-0.400, 0.046, 0.050), (-0.384, 0.050, 0.054), (-0.302, 0.061, 0.064), (-0.284, 0.064, 0.067)],
                   [(90, 92, 102), black, (90, 92, 102)], cut=0.016))
    mesh.add(_loft([(-0.475, 0.032, 0.038), (-0.435, 0.043, 0.049), (-0.390, 0.038, 0.042)], [SKIN_DARK, SKIN]))
    return mesh


def kensai_leg(sign: int) -> Mesh:
    """Dark trousers in a heavy boot whose top is folded over."""
    hide = (106, 66, 44)
    mesh = Mesh()
    mesh.add(_loft([(-0.205, 0.056, 0.062), (-0.090, 0.072, 0.080), (0.0, 0.066, 0.074)], [shade(TROUSERS, 0.9), TROUSERS], bottom=False))
    mesh.add(_loft([(-0.235, 0.050, 0.056), (-0.190, 0.058, 0.066, 0.0, -0.004)], [shade(TROUSERS, 0.8)], bottom=False))
    mesh.add(_loft([(-0.400, 0.054, 0.060), (-0.228, 0.062, 0.068)], [hide], bottom=False))
    # The cuff: wider than the shaft, cut in points.
    mesh.add(_loft([(-0.292, 0.080, 0.088), (-0.214, 0.072, 0.078)], [shade(hide, 1.34)], cut=0.024, top=shade(hide, 0.6)))
    for x, y in ((-0.050, -0.076), (0.0, -0.090), (0.050, -0.076), (-0.050, 0.076), (0.050, 0.076), (-0.082, 0.0), (0.082, 0.0)):
        mesh.add(_loft([(-0.326, 0.003, 0.003, x, y), (-0.288, 0.022, 0.012, x, y)], [shade(hide, 1.22)]))
    mesh.add(_loft([(-0.452, 0.062, 0.094, 0.0, -0.028), (-0.428, 0.062, 0.092, 0.0, -0.028), (-0.366, 0.052, 0.060, 0.0, -0.004)],
                   [(42, 28, 22), hide]))
    mesh.add(_loft([(-0.392, 0.064, 0.072, 0.0, -0.006), (-0.376, 0.064, 0.072, 0.0, -0.006)], [shade(hide, 0.72)]))
    return mesh


#: Outfits that bring their own limbs instead of dyeing the everyday ones.
LIMBS = {"hero_kensai": (kensai_arm, kensai_leg)}


def bergyilkos() -> Mesh:
    """Black and violet, a masked scarf, knives across the chest, a split cape."""
    night, dusk, violet = (44, 42, 54), (64, 60, 78), (112, 72, 168)
    mesh = Mesh()
    mesh.add(_loft([(0.320, 0.222, 0.160), (0.505, 0.204, 0.140), (0.700, 0.236, 0.162), (0.850, 0.210, 0.136)],
                   [night, dusk, dusk], cut=0.060))
    for sign in (-1, 1):
        mesh.add(_loft([(0.535, 0.024, 0.009, sign * 0.120, -0.154), (0.700, 0.024, 0.009, sign * 0.016, -0.176),
                        (0.845, 0.024, 0.009, sign * -0.092, -0.140)], [violet, violet]))
        for z, x in ((0.575, 0.096), (0.640, 0.054)):
            mesh.add(_loft([(z - 0.040, 0.002, 0.005, sign * (x + 0.012), -0.186), (z + 0.012, 0.014, 0.006, sign * x, -0.190),
                            (z + 0.018, 0.006, 0.008, sign * x, -0.190), (z + 0.046, 0.006, 0.008, sign * (x - 0.008), -0.190)],
                           [(210, 214, 226), (210, 214, 226), night]))
        mesh.add(_loft([(0.130, 0.090, 0.010, sign * 0.120, 0.246), (0.560, 0.094, 0.010, sign * 0.100, 0.204),
                        (0.880, 0.074, 0.010, sign * 0.074, 0.144)], [night, dusk]))
    mesh.add(_loft([(0.480, 0.214, 0.154), (0.530, 0.212, 0.152)], [(28, 26, 36)], cut=0.055))
    mesh.add(_slab(-0.030, 0.030, -0.172, -0.152, 0.478, 0.532, violet))
    _pad(mesh, dusk, violet, x=0.270, z=0.790, wide=0.080, deep=0.100, tall=0.100)
    _wrap(mesh, PLUM, MAGENTA, PLUM)
    return mesh


def szabadfuto() -> Mesh:
    """Light and short: pale wraps, green sash, a scarf that flies behind him."""
    cloth, pale, green, leaf = (150, 156, 152), (204, 208, 200), (48, 140, 104), (92, 196, 148)
    mesh = Mesh()
    mesh.add(_loft([(0.400, 0.204, 0.144), (0.520, 0.188, 0.130), (0.700, 0.222, 0.152), (0.850, 0.200, 0.130)],
                   [cloth, cloth, cloth], cut=0.055))
    for z in (0.590, 0.650, 0.710):             # wrapped bands, one over the other
        mesh.add(_loft([(z, 0.212 + (z - 0.59) * 0.10, 0.146 + (z - 0.59) * 0.09), (z + 0.026, 0.214 + (z - 0.59) * 0.10, 0.148 + (z - 0.59) * 0.09)],
                       [pale], cut=0.055))
    mesh.add(_loft([(0.472, 0.202, 0.144), (0.540, 0.200, 0.142)], [green], cut=0.055))
    mesh.add(_loft([(0.250, 0.030, 0.008, 0.150, -0.170), (0.490, 0.026, 0.008, 0.112, -0.146)], [leaf]))
    for sign in (-1, 1):
        mesh.add(_loft([(0.790, 0.060, 0.080, sign * 0.258, 0.0), (0.880, 0.046, 0.064, sign * 0.238, 0.0)], [green]))
    _wrap(mesh, green, leaf, green)
    for x0, x1, low, far in ((-0.070, -0.150, 0.560, 0.420), (0.040, 0.030, 0.480, 0.360)):
        mesh.add(_loft([(low, 0.030, 0.008, x1, far), (0.700, 0.040, 0.008, (x0 + x1) / 2, 0.280), (0.880, 0.046, 0.008, x0, 0.138)],
                       [leaf, green]))
    return mesh


def nekromanta() -> Mesh:
    """A robe of grave cloth under ribs and shoulders of bone."""
    cloth, dark, bone, glow = (72, 64, 104), (48, 42, 72), (222, 214, 188), (128, 244, 150)
    mesh = _robe(cloth, dark, dark, (36, 30, 54))
    for z, wide in ((0.580, 0.092), (0.632, 0.112), (0.684, 0.124), (0.736, 0.116)):
        for sign in (-1, 1):                    # ribs bend down and outwards
            mesh.add(_loft([(z - 0.026, 0.012, 0.012, sign * wide, -0.152), (z + 0.004, 0.016, 0.014, sign * wide * 0.92, -0.166)], [bone]))
            mesh.add(_loft([(z, wide * 0.44, 0.010, sign * wide * 0.50, -0.176), (z + 0.024, wide * 0.42, 0.010, sign * wide * 0.48, -0.178)], [bone]))
    mesh.add(_loft([(0.560, 0.012, 0.014, 0.0, -0.178), (0.790, 0.016, 0.014, 0.0, -0.172)], [shade(bone, 0.9)]))
    mesh.add(_loft([(0.440, 0.026, 0.016, 0.0, -0.182), (0.470, 0.040, 0.022, 0.0, -0.186), (0.525, 0.044, 0.022, 0.0, -0.186)],
                   [shade(bone, 0.86), bone]))
    for x in (-0.018, 0.018):
        mesh.add(_stud(x, -0.209, 0.494, 0.022, glow, glow=0.9))
    for sign in (-1, 1):                        # a claw of bone on either shoulder
        for i, (dx, tall) in enumerate(((0.000, 0.120), (0.052, 0.085), (0.098, 0.050))):
            mesh.add(_loft([(0.852 - 0.030 * i, 0.022, 0.034, sign * (0.222 + dx), 0.0),
                            (0.852 - 0.030 * i + tall * 0.6, 0.014, 0.020, sign * (0.240 + dx * 1.20), 0.004),
                            (0.852 - 0.030 * i + tall, 0.002, 0.003, sign * (0.232 + dx * 1.15), 0.010)], [shade(bone, 0.9), bone]))
    return mesh


def warlock() -> Mesh:
    """Black and blood-red, a horned collar, runes that burn in the cloth."""
    cloth, dark, blood, fire = (70, 22, 42), (44, 14, 30), (176, 20, 52), (255, 84, 150)
    mesh = _robe(cloth, dark, dark, blood)
    mesh.add(_loft([(0.110, 0.044, 0.010, 0.0, -0.264), (0.480, 0.036, 0.010, 0.0, -0.172)], [blood]))
    for z, y in ((0.190, -0.266), (0.275, -0.244), (0.360, -0.222), (0.440, -0.202)):
        mesh.add(_stud(0.0, y, z, 0.040, fire, glow=0.9))
    for sign in (-1, 1):
        mesh.add(_loft([(0.560, 0.012, 0.008, sign * 0.050, -0.172), (0.690, 0.012, 0.008, sign * 0.120, -0.172),
                        (0.830, 0.012, 0.008, sign * 0.066, -0.148)], [blood, blood]))
        # The collar sweeps up into two horns.
        mesh.add(_loft([(0.850, 0.026, 0.060, sign * 0.150, 0.050), (0.960, 0.018, 0.044, sign * 0.206, 0.066),
                        (1.060, 0.003, 0.006, sign * 0.240, 0.040)], [dark, blood]))
        mesh.add(_loft([(0.820, 0.090, 0.100, sign * 0.280, 0.0), (0.842, 0.088, 0.098, sign * 0.278, 0.0),
                        (0.910, 0.050, 0.060, sign * 0.250, 0.0)], [blood, dark]))
    mesh.add(_loft([(0.846, 0.140, 0.014, 0.0, 0.116), (0.970, 0.176, 0.012, 0.0, 0.140)], [dark]))
    mesh.add(_stud(0.0, -0.190, 0.694, 0.072, fire, glow=0.9))
    return mesh


def vador() -> Mesh:
    """The cloak grown over: leaves in three rows, moss, and antlers on the shoulders."""
    moss, leaf, young, bark, earth = (54, 104, 56), (78, 142, 66), (136, 186, 82), (104, 74, 46), (48, 62, 40)
    mesh = _cloak(moss, leaf, earth, (36, 46, 32))
    mesh.add(_loft([(0.476, 0.188, 0.134), (0.520, 0.186, 0.132)], [bark], cut=0.045))
    for row, (z, wide, deep, count) in enumerate(((0.250, 0.300, 0.246, 6), (0.420, 0.276, 0.212, 5), (0.600, 0.262, 0.188, 5))):
        for i in range(count):                  # leaves over the back and the sides
            a = math.pi * (0.06 + 0.88 * i / (count - 1))
            x, y = math.cos(a) * wide, 0.024 + math.sin(a) * deep
            mesh.add(_loft([(z - 0.085, 0.004, 0.006, x * 1.07, y * 1.07), (z - 0.010, 0.052, 0.016, x * 1.03, y * 1.04),
                            (z + 0.080, 0.030, 0.014, x * 0.96, y * 0.97)], [(leaf, young, leaf)[(i + row) % 3], (moss, leaf, young)[(i + row) % 3]]))
    for sign in (-1, 1):
        mesh.add(_loft([(0.776, 0.082, 0.108, sign * 0.268, 0.0), (0.798, 0.080, 0.106, sign * 0.266, 0.0),
                        (0.890, 0.056, 0.076, sign * 0.244, 0.0)], [young, moss]))
        mesh.add(_loft([(0.860, 0.016, 0.016, sign * 0.250, 0.010), (0.940, 0.012, 0.012, sign * 0.318, 0.014),
                        (1.030, 0.003, 0.003, sign * 0.330, -0.004)], [bark, (156, 122, 84)]))
        mesh.add(_loft([(0.926, 0.010, 0.010, sign * 0.306, 0.012), (0.990, 0.002, 0.002, sign * 0.374, 0.020)], [(156, 122, 84)]))
    _wrap(mesh, leaf, young, moss)
    mesh.add(_stud(0.0, -0.152, 0.846, 0.046, (255, 236, 120), glow=0.25))
    return mesh


def mesterlovesz() -> Mesh:
    """A marksman's half cloak: gilded leather, a belt of bolts, one covered shoulder."""
    hide, dark = (122, 82, 44), (78, 52, 32)
    mesh = Mesh()
    mesh.add(_loft([(0.330, 0.226, 0.164), (0.505, 0.202, 0.140), (0.700, 0.236, 0.160), (0.850, 0.208, 0.134)],
                   [DEEP, DEEP, DEEP], cut=0.058))
    for side in (-1, 1):
        mesh.add(_loft([(0.560, 0.132, 0.012, 0.0, side * 0.150), (0.700, 0.158, 0.014, 0.0, side * 0.166), (0.822, 0.124, 0.012, 0.0, side * 0.142)],
                       [hide, hide]))
    for z in (0.600, 0.672, 0.744):
        mesh.add(_slab(-0.050, 0.050, -0.190, -0.172, z, z + 0.014, GILT))
    mesh.add(_loft([(0.478, 0.212, 0.152), (0.532, 0.210, 0.150)], [dark], cut=0.055))
    mesh.add(_slab(-0.034, 0.034, -0.172, -0.150, 0.474, 0.536, GILT))
    for i in range(5):                          # bolts within reach of the hand
        x = 0.066 + 0.026 * i
        mesh.add(_loft([(0.440, 0.008, 0.010, x, -0.170 + 0.006 * i), (0.550, 0.008, 0.010, x, -0.170 + 0.006 * i), (0.580, 0.002, 0.002, x, -0.170 + 0.006 * i)],
                       [MINT, (214, 220, 230)]))
    # The half cloak falls over the bow arm's shoulder and down the back.
    mesh.add(_loft([(0.150, 0.230, 0.012, -0.040, 0.262), (0.176, 0.228, 0.012, -0.040, 0.258), (0.600, 0.206, 0.012, -0.020, 0.204),
                    (0.890, 0.154, 0.012, 0.0, 0.142)], [GILT, LAGOON, TEAL]))
    mesh.add(_loft([(0.560, 0.104, 0.136, -0.300, 0.014), (0.582, 0.103, 0.135, -0.299, 0.014), (0.800, 0.080, 0.112, -0.268, 0.008),
                    (0.905, 0.050, 0.070, -0.236, 0.0)], [GILT, LAGOON, TEAL]))
    mesh.add(_loft([(0.800, 0.066, 0.086, 0.266, 0.0), (0.820, 0.065, 0.085, 0.265, 0.0), (0.890, 0.046, 0.062, 0.242, 0.0)], [GILT, hide]))
    _wrap(mesh, LAGOON, MINT, INK)
    return mesh


#: What a class usually wears, part by part, in the colours of ``hero_models``.
_WEAR = {
    "harcos": dict(bracer=(164, 168, 178), band=(206, 172, 72), glove=(62, 44, 32), legs=(84, 72, 62),
                   boots=(74, 54, 40), sole=(44, 32, 24), knee=(208, 212, 220)),
    "varazslo": dict(hood=(108, 74, 164), hood_dark=(78, 54, 124), legs=(58, 50, 84), boots=(70, 52, 86),
                     sole=(42, 31, 52), band=(206, 172, 72)),
    "zsivany": dict(hood=(100, 72, 52), hood_dark=(72, 50, 38), bracer=(96, 62, 42), legs=(66, 54, 46),
                    boots=(52, 38, 30), sole=(31, 23, 18), mask=(122, 74, 48), jaw=(104, 62, 42)),
    "koborlo": dict(hood=(74, 104, 60), hood_dark=(50, 72, 44), trim=(120, 142, 88), bracer=(104, 72, 46),
                    legs=(92, 78, 56), boots=(82, 58, 38), sole=(49, 35, 23)),
}


def _dyes(kind: str, **now) -> tuple:
    return tuple((_WEAR[kind][part], color) for part, color in now.items())


#: Outfit -> (colour the class usually wears there, colour it takes now).
DYES = {
    "hero_harcos": _dyes("harcos", bracer=STEEL, band=SUN, glove=(206, 150, 108), legs=NAVY, boots=(30, 32, 52),
                         sole=(18, 18, 30), knee=SKY),
    "hero_gladiator": _dyes("harcos", bracer=ORANGE, band=SUN, glove=(204, 164, 130), legs=NAVY, boots=(126, 74, 40),
                            sole=(62, 36, 20), knee=SUN),
    "hero_varazslo": _dyes("varazslo", hood=RED, hood_dark=BLOOD, legs=WINE, boots=(58, 18, 12), sole=(32, 10, 8), band=GILT),
    "hero_nekromanta": _dyes("varazslo", hood=(72, 64, 104), hood_dark=(48, 42, 72), legs=(40, 36, 60), boots=(34, 30, 48),
                             sole=(20, 18, 28), band=(206, 198, 172)),
    "hero_warlock": _dyes("varazslo", hood=(70, 22, 42), hood_dark=(44, 14, 30), legs=(40, 14, 28), boots=(34, 12, 24),
                          sole=(18, 8, 14), band=(176, 20, 52)),
    "hero_zsivany": _dyes("zsivany", hood=ASH, hood_dark=SLATE, bracer=SLATE, legs=SLATE, boots=SOOT, sole=(30, 30, 32),
                          mask=MAGENTA, jaw=PLUM),
    "hero_bergyilkos": _dyes("zsivany", hood=(64, 60, 78), hood_dark=(40, 38, 50), bracer=(112, 72, 168), legs=(48, 46, 58),
                             boots=(32, 30, 40), sole=(18, 16, 24), mask=MAGENTA, jaw=PLUM),
    "hero_szabadfuto": _dyes("zsivany", hood=(150, 156, 152), hood_dark=(108, 116, 112), bracer=(204, 208, 200),
                             legs=(112, 120, 116), boots=(48, 140, 104), sole=(28, 74, 56), mask=(92, 196, 148), jaw=(48, 140, 104)),
    "hero_koborlo": _dyes("koborlo", hood=LAGOON, hood_dark=INK, trim=TEAL, bracer=DEEP, legs=DEEP, boots=INK, sole=(2, 28, 48)),
    "hero_vador": _dyes("koborlo", hood=(54, 104, 56), hood_dark=(36, 62, 38), trim=(136, 186, 82), bracer=(104, 74, 46),
                        legs=(70, 66, 44), boots=(74, 52, 34), sole=(40, 28, 20)),
    "hero_mesterlovesz": _dyes("koborlo", hood=DEEP, hood_dark=INK, trim=GILT, bracer=(122, 82, 44), legs=INK, boots=(78, 52, 32),
                               sole=(40, 28, 20)),
}
DYES["hero_kensai"] = ()                        # see LIMBS
SLEEVES = {"hero_harcos": STEEL, "hero_gladiator": (204, 164, 130),
           "hero_varazslo": RED, "hero_nekromanta": (72, 64, 104), "hero_warlock": (70, 22, 42),
           "hero_zsivany": ASH, "hero_bergyilkos": (64, 60, 78), "hero_szabadfuto": (150, 156, 152),
           "hero_koborlo": LAGOON, "hero_vador": (54, 104, 56), "hero_mesterlovesz": LAGOON}


#: The warrior's glove: on his boots this brown is only a dark sole.
_GLOVE = (62, 44, 32)


def dye(mesh: Mesh, stem: str, sleeve=None, legs: bool = False) -> Mesh:
    """``mesh`` of the hero's own body in the colours of the outfit.

    Every face is a lighter or darker shade of some base colour; it becomes the
    same shade of the new one.  What belongs to nobody (skin, hair) stays.
    """
    pairs = DYES[stem] + (((tuple(sleeve[:3]), SLEEVES[stem]),) if sleeve else ())
    if legs:
        pairs = tuple(pair for pair in pairs if pair[0] != _GLOVE)
    low, high = (0.30, 1.80) if legs else (0.55, 1.45)
    faces = []
    for face in mesh.faces:
        best, found = 0.022, None
        size = math.sqrt(sum(v * v for v in face.color)) or 1.0
        for old, new in pairs:
            length = math.sqrt(sum(v * v for v in old))
            gap = math.dist([v / size for v in face.color], [v / length for v in old])
            tone = size / length
            if low <= tone <= high and gap + abs(tone - 1.0) * 0.02 < best:
                best, found = gap + abs(tone - 1.0) * 0.02, shade(new, tone)
        faces.append(Face(face.indices, found or face.color, face.glow))
    out = Mesh(list(mesh.vertices), faces, list(mesh.uvs))
    out.face_parts, out.parts, out.rig = list(mesh.face_parts), list(mesh.parts), mesh.rig
    return out


def crown(_color=None, _accent=None) -> Mesh:
    """Seven points over a broad dwarven band, red velvet inside, lying upright."""
    mesh, gold, pale = Mesh(), (226, 180, 66), (250, 220, 124)
    sides, r, z = 14, 0.205, 0.05
    mesh.add(_loft([(z + 0.02, r * 0.76, r * 0.76), (z + 0.115, r * 0.74, r * 0.74), (z + 0.155, r * 0.48, r * 0.48)],
                   [(118, 22, 34), (146, 30, 42)], cut=0.055, top=(160, 36, 48)))
    for i in range(sides):
        a, b = math.tau * i / sides, math.tau * (i + 1) / sides
        mid, tall = (a + b) / 2, i % 2 == 0
        cx, cy = math.cos(mid) * r, math.sin(mid) * r
        half = r * math.tan(math.pi / sides) + 0.002
        plate = Mesh()
        plate.add(_slab(-half, half, -0.014, 0.014, z, z + 0.030, pale))
        plate.add(_slab(-half, half, -0.010, 0.010, z + 0.030, z + 0.095, gold if tall else shade(gold, 0.88)))
        plate.add(_slab(-half, half, -0.014, 0.014, z + 0.095, z + 0.116, pale))
        if tall:
            plate.add(_loft([(z + 0.116, half * 0.95, 0.010, 0.0, 0.0), (z + 0.200, half * 0.42, 0.009, 0.0, 0.0),
                             (z + 0.262, 0.004, 0.004, 0.0, 0.0)], [gold, pale]))
            stone = ((220, 40, 54), (60, 120, 240), (52, 200, 110))[i // 2 % 3]
            plate.add(_stud(0.0, -0.016, z + 0.062, 0.040, stone, glow=0.35))
            plate.add(_stud(0.0, 0.0, z + 0.262, 0.026, (244, 240, 226), glow=0.25))
        mesh.add(plate.rotated_z(mid + math.pi / 2).translated((cx, cy, 0.0)))
    return mesh


SUITS = {f"hero_{build.__name__}": build for build in (
    harcos, gladiator, kensai, varazslo, nekromanta, warlock, zsivany, bergyilkos, szabadfuto,
    koborlo, vador, mesterlovesz)}
#: Whole outfits: nothing of the everyday clothes may hang out at the hips.
GOWNS = frozenset(("robes", *SUITS))


@lru_cache(maxsize=None)
def suit(stem: str) -> Mesh:
    return SUITS[stem]()
