"""The elite succubus: pink hair, a black tiara, high heels and a long black whip."""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, glowing, hand, loft, panel, shell, spike, tube
from game.render3d.geometry import Color, Face, Mesh, shade
from game.render3d.lash import AT_REST, add_whip
from game.render3d.mob_rig import Puppet
from game.render3d.succubus_model import (_ROWS, _ROWS_FAR, _STANCE, BLACK, CLOTH, GEM, LACE, SKIN, WINE,
                                          _edge, _pull, _surface, _top)

PINK, ROSE, PLUM = (232, 104, 168), (250, 146, 198), (138, 44, 94)
LIPS, NAILS, BLUSH, SHOE = (196, 14, 46), (96, 12, 38), (222, 176, 174), (30, 27, 34)
#: Everything is built for flat feet and stands this much higher on its heels.
HEEL = .050

#: The foot on its heel: (height above the floor, half width, half depth, y).
_FOOT = ((0, .024, .036, .074), (.007, .0275, .040, .073), (.020, .028, .040, .064), (.038, .0265, .038, .046),
         (.060, .026, .036, .026), (.082, .026, .033, .009), (.104, .0262, .0295, -.003))
#: How high the shoe reaches: (y, height).
_SHOE_EDGE = ((-.060, .098), (-.016, .092), (-.002, .072), (.018, .050), (.045, .033), (.075, .029), (.130, .031))


def _mix(table, at: float) -> tuple[float, ...]:
    at = min(max(at, table[0][0]), table[-1][0])
    for low, high in zip(table, table[1:]):
        if at <= high[0]:
            break
    t = (at - low[0]) / (high[0] - low[0])
    return tuple(a + (b - a) * t for a, b in zip(low[1:], high[1:]))


def _foot(x: float, sides: int) -> Mesh:
    """Foot and pump in one skin; every column of faces changes colour at the edge of the shoe."""
    def place(turn, z, grow):
        wide, deep, y = _mix(_FOOT, z)
        ahead = max(0.0, math.sin(turn))
        wide *= 1 - .35 * ahead * ahead * max(0.0, 1 - z / .06)     # a pointed toe
        return x + (wide + grow) * math.cos(turn), y + (deep + grow) * math.sin(turn), z - HEEL

    verts, rings = [], []
    turns = [math.tau * i / sides for i in range(sides)]
    edges = []
    for turn in turns:
        low, high = .0, .104
        for _ in range(14):
            mid = (low + high) / 2
            low, high = (mid, high) if mid < _mix(_SHOE_EDGE, place(turn, mid, 0)[1])[0] else (low, mid)
        edges.append(low)
    for share, grow in ((0, .001), (.35, .002), (1, .002), (1, -.0016), (1.5, -.0016), (2, -.0016)):
        rings.append(range(len(verts), len(verts) + sides))
        verts += [place(turn, edge * share if share <= 1 else edge + (.104 - edge) * (share - 1), grow)
                  for turn, edge in zip(turns, edges)]
    faces = [Face(tuple(reversed(rings[0])), shade(SHOE, .6)), Face(tuple(rings[-1]), SKIN)]
    for band, (low, high) in enumerate(zip(rings, rings[1:])):
        tone = shade(SHOE, 1.0 if band == 0 else 1.25) if band < 3 else shade(SKIN, .97)
        faces += [Face((low[i], low[(i + 1) % sides], high[(i + 1) % sides], high[i]), tone) for i in range(sides)]
    return Mesh(verts, faces)


def _hem(z: float, wide: float, deep: float, y: float) -> tuple:
    """A ring of the long skirt drawn up to the middle of the thigh."""
    drop = max(0.0, .555 - z)
    return z + .27 * drop, wide * (1 - .40 * drop), deep * (1 - .40 * drop), 0, y


def _hang(z: float) -> float:
    """Longer hair: what hangs below the temples is drawn down."""
    return z - .52 * max(0.0, 1.160 - z)


def build_elite_succubus(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("crack", "sweep", "snake", "backlash"), "smoke", quality=q,
               pace=1.1, stance={**_STANCE, "armR": (10, -10, 0), "foreR": (24, 0, 0), "lash": AT_REST})
    lift = (0.0, 0.0, HEEL)

    def put(bone, *meshes):
        p.put(bone, *(mesh.translated(lift) for mesh in meshes))

    def bone(name, parent, x, y, z):
        p.bone(name, parent, (x, y, z + HEEL))

    bone("hips", "root", 0, 0, .575)
    bone("chest", "hips", 0, 0, .690)
    bone("head", "chest", 0, -.012, 1.000)
    bone("robe", "hips", 0, 0, .640)
    for mark, side in (("L", -1), ("R", 1)):
        bone("arm" + mark, "chest", side * .148, -.012, .925)
        bone("fore" + mark, "arm" + mark, side * .197, -.010, .735)
        bone("leg" + mark, "hips", side * .080, 0, .575)
        bone("shin" + mark, "leg" + mark, side * .072, .012, .325)
    n = p.sides

    for mark, side in (("L", -1), ("R", 1)):
        # Bare legs down to black pumps with a strap round the ankle.
        put("leg" + mark, loft([(.318, .043, .045, side * .073, .010), (.360, .058, .062, side * .081, .008), (.425, .083, .080, side * .090, .004),
                                (.480, .070, .062, side * .086, -.002), (.540, .052, .048, side * .080, -.002)], SKIN, sides=n(12, 6), tones=(.94, .98, 1.0, .98)))
        put("shin" + mark, ball((side * .072, .010, .325), .043, SKIN, segments=n(9, 6), rings=5),
            loft([(.050, .0250, .0280, side * .072, -.004), (.090, .0257, .0295, side * .072, -.006), (.160, .035, .0415, side * .072, -.014), (.225, .0423, .0488, side * .072, -.014),
                  (.280, .0405, .0450, side * .072, -.003), (.325, .0405, .0420, side * .072, .009)], SKIN, sides=n(11, 6), tones=(.93, .95, .98, 1.0, 1.0)),
            _foot(side * .0725, n(12, 6)),
            loft([(z - HEEL, r, r, side * .0725, y) for z, r, y in ((0, .0062, -.034), (.006, .0052, -.034), (.045, .0065, -.030), (.072, .0120, -.020), (.088, .0165, -.013))], shade(SHOE, .85), sides=n(7, 4)),
            loft([(.067, .0282, .0322, side * .072, -.005), (.077, .0282, .0322, side * .072, -.005)], SHOE, sides=n(11, 6)))
        if p.fine:
            put("shin" + mark, ball((side * .100, -.005, .072), .0068, LACE, segments=5, rings=3))

    # Wide hips under a short skirt; the lining shows below its hem.
    put("hips", loft([(.525, .152, .113, 0, -.003), (.600, .124, .092, 0, -.001), (.650, .100, .079, 0, 0)], CLOTH, sides=n(14, 8)))
    folds = n(20, 8)
    skirt = loft([_hem(.395, .249, .207, -.017), _hem(.470, .227, .181, -.015), (.555, .2015, .150, 0, -.011), (.595, .154, .118, 0, -.005), (.612, .1244, .099, 0, -.002), (.640, .110, .087, 0, 0)],
                 CLOTH, sides=folds, tones=(.86, 1.0, 1.10, 1.14, 1.12), jag=.0365, cap_bottom=False)
    under = loft([_hem(.352, .235, .196, -.016), _hem(.402, .226, .1865, -.016), _hem(.470, .205, .160, -.015)], WINE, sides=folds, jag=.0365, phase=math.tau / folds,
                 cap_bottom=False, cap_top=False)
    for cloth in (under, skirt):
        p.drape("robe", cloth.translated(lift), lambda x, y, z: _pull(x, y, z - HEEL))
    put("robe", loft([(.622, .126, .101, 0, 0), (.654, .117, .094, 0, 0)], LACE, sides=n(14, 8)),
        ball((0, .102, .640), .020, GEM, segments=6, rings=4))

    # A narrow waist under the short laced top.
    put("chest", loft([(.655, .090, .0717, 0, .001), (.690, .0702, .0615, 0, .002), (.722, .0620, .0569, 0, .003), (.752, .0718, .0652, 0, .006), (.780, .089, .0755, 0, .008)], SKIN,
                      sides=n(16, 9), tones=(.92, .97, 1.0, 1.0)))
    rows = _ROWS if p.fine else _ROWS_FAR
    put("chest", _top(rows, 7 if p.fine else 4, 4 if p.fine else 2))
    for side in (-1, 1):
        put("chest", tube([_surface(side * _edge(z), z, .004) for z in rows if z >= .803], .0032, LACE, sides=4))
    if p.fine:
        def knot(x, z):
            return _surface(math.asin(x / .105), z, .005)
        for s in (-1, 1):
            put("chest", tube([knot(-.013 * s, .771), knot(0, .781), knot(.013 * s, .791)], .0022, LACE, sides=3),
                *[ball(knot(.014 * s, z), .0036, LACE, segments=5, rings=3) for z in (.771, .791)],
                # Collarbones.
                tube([(.010 * s, .0445, .940), (.034 * s, .0400, .945), (.066 * s, .0210, .951)], .0052, shade(SKIN, 1.05), sides=5))
        # A chain round the waist and a jewel in the navel.
        put("chest", tube([(-.056, .0410, .690), (-.0300, .0612, .679), (0, .0680, .674), (.0300, .0612, .679), (.056, .0410, .690)], .0032, LACE, sides=3),
            ball((0, .0640, .709), .0034, LACE, segments=5, rings=3), ball((0, .0655, .694), .0055, GEM, rz=.0075, segments=5, rings=4))
    put("chest", loft([(.942, .080, .050, 0, -.013), (.952, .066, .046, 0, -.013), (.985, .037, .036, 0, -.013), (1.030, .035, .035, 0, -.010)], SKIN, sides=n(12, 7), tones=(1.0, 1.02, .94)))

    for mark, side in (("L", -1), ("R", 1)):
        s, e, w = (side * .148, -.012, .925), (side * .197, -.010, .735), (side * .236, .012, .565)
        # Bare arms and long wine-red nails.
        put("arm" + mark, ball((side * .1386, -.012, .922), .0445, SKIN, rz=.041, segments=n(10, 6), rings=5),
            tube([s, (side * .1633, -.012, .872), (side * .1815, -.012, .800), e], [.041, .038, .0336, .0282], SKIN, sides=n(10, 6), tones=(1.02, 1.0, .97)))
        put("fore" + mark, ball(e, .0290, SKIN, segments=n(8, 5), rings=4),
            tube([e, (side * .2122, -.002, .675), w, (side * .2396, .016, .546)], [.0285, .0310, .0190, .0175], SKIN, sides=n(10, 6), tones=(1.0, 1.02, .98)),
            hand((side * .2396, .016, .548), (side * .05, .24, -1), SKIN, size=.60, claws=NAILS, fingers=3 if p.fine else 2, spread=.32))

    # The same oval face, made up: red lips, a little blush, long lashes.
    head = [(1.030, .030, .034, 0, .026), (1.052, .056, .062, 0, .022), (1.092, .083, .086, 0, .010), (1.135, .093, .096, 0, .000), (1.180, .092, .096, 0, -.006), (1.222, .072, .078, 0, -.012), (1.244, .030, .036, 0, -.014)]
    put("head", loft(head, SKIN, sides=n(14, 8), tones=(.92, .98, 1.02, 1.04, 1.06, 1.08)),
        loft([(1.090, .011, .010, 0, .098), (1.102, .013, .014, 0, .104), (1.134, .007, .007, 0, .097)], shade(SKIN, 1.04), sides=5),
        panel([(-.021, .087, 1.070), (-.008, .094, 1.075), (0, .096, 1.072), (.008, .094, 1.075), (.021, .087, 1.070), (0, .095, 1.062)], LIPS))

    def cheek(x, z):
        wide, deep, _x, y = _mix(head, z)
        return x, y + (deep + .0012) * math.sqrt(max(0.0, 1 - (x / (wide + .0012)) ** 2)), z

    for side in (-1, 1):
        eye = [(.018, .096, 1.124), (.034, .098, 1.138), (.060, .084, 1.142), (.068, .074, 1.134), (.050, .090, 1.121), (.034, .098, 1.118)]
        put("head", glowing(panel([(side * x, y + .004, z) for x, y, z in eye][::side], (255, 255, 255)), .9),
            tube([(side * .018, .099, 1.150), (side * .044, .099, 1.162), (side * .070, .076, 1.156)], [.003, .005, .002], PLUM, sides=3),
            tube([(side * .0165, .1015, 1.1250), (side * .034, .1035, 1.1392), (side * .060, .0895, 1.1435), (side * .0790, .0790, 1.1510)], [.0014, .0022, .0022, .0008], BLACK, sides=3))
        if p.fine:
            put("head", panel([cheek(side * (.054 + .015 * math.cos(a)), 1.099 + .010 * math.sin(a)) for a in (math.tau * i / 7 for i in range(7))][::side], BLUSH),
                *[spike(a, b, .0016, BLACK, sides=3) for a, b in (((side * .040, .1005, 1.1405), (side * .046, .1085, 1.1510)), ((side * .050, .0950, 1.1420), (side * .059, .1040, 1.1540)),
                                                                 ((side * .061, .0890, 1.1440), (side * .073, .0980, 1.1565)), ((side * .070, .0840, 1.1475), (side * .086, .0900, 1.1590)))])

    # Long pink hair with a swept fringe.
    put("head", shell([(_hang(z), *rest) for z, *rest in ((1.040, .088, .080, 0, -.022), (1.090, .112, .104, 0, -.020), (1.160, .116, .112, 0, -.016), (1.215, .104, .104, 0, -.014))], PINK, opening=2.0, sides=n(12, 7), tones=(.80, .96, 1.08), inner=PLUM),
        loft([(1.196, .108, .106, 0, -.012), (1.232, .098, .096, 0, -.014), (1.262, .066, .068, -.008, -.018), (1.274, .024, .030, -.012, -.018)], PINK, sides=n(12, 7), tones=(1.04, 1.08, 1.12), cap_bottom=False),
        panel([(-.098, .036, 1.216), (-.046, .078, 1.236), (.018, .092, 1.230), (.004, .110, 1.176), (-.044, .108, 1.158), (-.088, .080, 1.150)], PINK, thickness=.008),
        panel([(-.020, .092, 1.238), (.046, .084, 1.230), (.096, .044, 1.200), (.090, .066, 1.156), (.052, .102, 1.172), (.010, .112, 1.186)], ROSE, thickness=.008))
    for side in (-1, 1):
        put("head", tube([(side * x, y, _hang(z)) for x, y, z in ((.098, .030, 1.196), (.108, .042, 1.120), (.092, .056, 1.050), (.078, .062, 1.012))], [.018, .021, .016, .002], shade(PINK, 1.04 if side > 0 else .92), sides=n(6, 4)))

    # A black tiara: a band over the hair, five points, a red stone in the middle.
    def crown(turn, z, out=0.0):
        return (.104 + out) * math.sin(turn), -.014 + (.103 + out) * math.cos(turn), z
    turns = [math.radians(a) for a in ((-96, -64, -32, 0, 32, 64, 96) if p.fine else (-96, -40, 0, 40, 96))]
    put("head", tube([crown(a, 1.234 + .010 * math.cos(a)) for a in turns], .0062, BLACK, sides=n(5, 3)))
    for degrees, tall in ((0, .068), (-27, .046), (27, .046), (-54, .030), (54, .030)):
        a, half = math.radians(degrees), math.radians(9)
        base = 1.236 + .010 * math.cos(a)
        put("head", panel([crown(a - half, base), crown(a - half * .35, base + tall * .45), crown(a, base + tall, -.006), crown(a + half * .35, base + tall * .45), crown(a + half, base)], shade(BLACK, 1.2), thickness=.006))
    put("head", ball(crown(0, 1.262, .005), .0095, GEM, rz=.012, segments=n(6, 4), rings=4))

    # The whip: a short stiff handle in the right hand, the thong follows it.
    grip = (.2410, .0235, .513 + HEEL)
    p.put("foreR", tube([(.2400, -.026, .524 + HEEL), (.2405, .000, .518 + HEEL), grip, (.2420, .052, .505 + HEEL)], [.0100, .0085, .0085, .0125], shade(BLACK, 1.1), sides=n(6, 4)))
    add_whip(p, "foreR", (.2420, .052, .505 + HEEL), BLACK)
    return p.mesh()


__all__ = ["build_elite_succubus"]
