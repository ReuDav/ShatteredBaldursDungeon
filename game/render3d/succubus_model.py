"""The succubus of the halls: a tall, slender demoness in a short dark top and skirt."""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, combine, glowing, hand, loft, panel, shell, spike, tube
from game.render3d.geometry import Color, Mesh, shade
from game.render3d.mob_rig import Puppet

SKIN, CLOTH, WINE, LACE = (206, 190, 188), (38, 32, 46), (104, 34, 74), (186, 150, 92)
BLUE, COBALT, INK = (52, 92, 194), (86, 134, 230), (30, 52, 122)

#: The weight on one leg, one arm a little forward.
_STANCE = dict(hips=(0, 2, 0), chest=(2, -3, -8), head=(-2, 2, 7), armL=(6, 7, 0), foreL=(26, 0, 0),
               armR=(14, -8, 0), foreR=(40, 0, 0), legL=(9, 0, 3), shinL=(-12, 0, 0), legR=(-5, 0, -2),
               shinR=(-3, 0, 0))


#: The closed top: (height, half width, half depth, x, y).
_TOP = ((.764, .097, .084, 0, .009), (.800, .108, .098, 0, .019), (.838, .116, .108, 0, .023), (.872, .118, .096, 0, .013),
        (.908, .122, .078, 0, -.002), (.936, .112, .062, 0, -.012))


def _front(x: float, z: float) -> float:
    """How far forward the cloth lies at this place."""
    for low, high in zip(_TOP, _TOP[1:]):
        if z <= high[0]:
            break
    t = (z - low[0]) / (high[0] - low[0])
    wide, deep, _cx, y = (a + (b - a) * t for a, b in zip(low[1:], high[1:]))
    return y + deep * math.sqrt(max(0.0, 1.0 - (x / wide) ** 2))


def build_succubus(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("claw", "kick", "clawL", "hook"), "smoke", ranged=("zap",), quality=q,
               pace=1.1, stance=_STANCE)
    p.bone("hips", "root", (0, 0, .575)).bone("chest", "hips", (0, 0, .690))
    p.bone("head", "chest", (0, -.012, 1.000)).bone("robe", "hips", (0, 0, .640))
    for mark, side in (("L", -1), ("R", 1)):
        p.bone("arm" + mark, "chest", (side * .142, -.012, .925)).bone("fore" + mark, "arm" + mark, (side * .172, -.010, .735))
        p.bone("leg" + mark, "hips", (side * .066, 0, .575)).bone("shin" + mark, "leg" + mark, (side * .072, .012, .325))
    n = p.sides

    for mark, side in (("L", -1), ("R", 1)):
        # Long legs: full thigh, narrow knee, a calf that sits high and behind, a fine ankle.
        p.put("leg" + mark, loft([(.318, .041, .043, side * .072, .010), (.360, .047, .050, side * .071, .008), (.430, .060, .063, side * .069, .006),
                                  (.485, .069, .071, side * .068, .003), (.540, .052, .058, side * .064, .002)], SKIN, sides=n(11, 6), tones=(.94, .98, 1.0, .98)))
        boot = shade(CLOTH, 1.05)
        p.put("shin" + mark, ball((side * .072, .010, .325), .043, SKIN, segments=n(9, 6), rings=5),
              loft([(.250, .044, .049, side * .072, -.010), (.300, .040, .043, side * .072, .002), (.325, .041, .043, side * .072, .009)], SKIN, sides=n(11, 6)),
              loft([(.050, .025, .028, side * .072, -.004), (.090, .027, .031, side * .072, -.006), (.160, .038, .045, side * .072, -.014), (.225, .046, .053, side * .072, -.014),
                    (.268, .048, .052, side * .072, -.008)], boot, sides=n(11, 6), tones=(.90, .96, 1.06, 1.10)),
              loft([(.258, .050, .054, side * .072, -.008), (.278, .051, .055, side * .072, -.007)], WINE, sides=n(11, 6)),
              # A pointed boot on a slim heel.
              loft([(.0, .026, .058, side * .074, .066), (.014, .030, .066, side * .074, .062), (.034, .027, .050, side * .073, .042), (.060, .025, .030, side * .072, .002)], boot, sides=n(9, 5),
                   tones=(.72, 1.0, 1.10)), tube([(side * .072, -.030, .052), (side * .072, -.034, .0)], [.015, .008], shade(boot, .7), sides=n(6, 4)))
        if p.fine:
            for i in range(4):
                z = .095 + i * .040
                p.put("shin" + mark, tube([(side * .072 - .020, .024 - .004 * i, z), (side * .072 + .020, .024 - .004 * i, z + .016)], .0035, LACE, sides=3))

    # Hips and the skirt: close at the hips, a flared skirt with a pointed hem.
    p.put("hips", loft([(.525, .112, .092, 0, 0), (.600, .108, .084, 0, 0), (.650, .100, .079, 0, 0)], CLOTH, sides=n(14, 8)))
    skirt = loft([(.395, .196, .176, 0, -.012), (.470, .172, .150, 0, -.010), (.555, .146, .120, 0, -.006), (.640, .110, .087, 0, 0)], CLOTH, sides=n(16, 8), tones=(.86, 1.0, 1.12), jag=.050,
                 cap_bottom=False)
    under = loft([(.352, .190, .170, 0, -.012), (.402, .180, .160, 0, -.012)], WINE, sides=n(16, 8), jag=.050, phase=math.pi / n(16, 8),
                 cap_bottom=False, cap_top=False)
    p.put("robe", under, skirt, loft([(.622, .126, .101, 0, 0), (.654, .117, .094, 0, 0)], LACE, sides=n(14, 8)),
          ball((0, .102, .640), .020, (206, 46, 84), segments=6, rings=4))

    # A bare, slim waist under a short closed top; straight shoulders.
    p.put("chest", loft([(.655, .093, .073, 0, .001), (.690, .082, .067, 0, .002), (.722, .077, .064, 0, .003), (.752, .084, .071, 0, .006), (.790, .097, .080, 0, .008)], SKIN,
                        sides=n(16, 9), tones=(.92, .97, 1.0, 1.0)))
    black = shade(CLOTH, 1.05)
    top = loft([(z, *rest) for z, *rest in _TOP], black, sides=n(16, 9), tones=(.94, 1.06, 1.02, .90, .88))
    p.put("chest", top, loft([(.759, .100, .087, 0, .010), (.768, .1025, .0895, 0, .011)], LACE, sides=n(16, 9)))
    for side in (-1, 1):
        # Two soft panels shape the front of the top.
        p.put("chest", ball((side * .052, .066, .832), .060, shade(black, 1.12), ry=.058, rz=.056, segments=n(12, 7), rings=6 if p.fine else 4))
        # The golden line of a heart is sewn on; the cloth goes on above it.
        line = [(0, .846), (.022, .872), (.054, .886), (.088, .876), (.108, .850)]
        p.put("chest", tube([(side * x, _front(x, z) + .003, z) for x, z in line], .0038, LACE, sides=4))
    # A dark panel down the middle with crossed golden laces.
    rows = (.780, .802, .824, .842)
    p.put("chest", tube([(0, _front(0, z) - .006, z) for z in rows], .017, shade(CLOTH, .72), sides=n(6, 4)))
    if p.fine:
        for low, high in zip(rows, rows[1:]):
            for s in (-1, 1):
                p.put("chest", tube([(-.017 * s, _front(0, low) + .005, low), (0, _front(0, (low + high) / 2) + .013, (low + high) / 2), (.017 * s, _front(0, high) + .005, high)], .0030, LACE, sides=3))
        # The navel and a fine chain round the waist.
        p.put("chest", ball((0, .0695, .700), .0055, shade(SKIN, .62), ry=.003, rz=.008, segments=5, rings=3),
              tube([(-.066, .044, .690), (-.034, .066, .679), (0, .073, .674), (.034, .066, .679), (.066, .044, .690)], .0032, LACE, sides=3))
    # Collar, neck, collarbones.
    p.put("chest", loft([(.942, .080, .050, 0, -.013), (.952, .066, .046, 0, -.013), (.985, .037, .036, 0, -.013), (1.030, .035, .035, 0, -.010)], SKIN, sides=n(12, 7), tones=(1.0, 1.02, .94)),
          loft([(.908, .131, .086, 0, -.003), (.916, .1295, .0845, 0, -.0045)], LACE, sides=n(16, 9), cap_top=False),
          loft([(.914, .130, .085, 0, -.004), (.942, .116, .068, 0, -.011), (.952, .080, .054, 0, -.012)], CLOTH, sides=n(16, 9), cap_top=False),
          loft([(.992, .040, .039, 0, -.012), (1.010, .039, .038, 0, -.012)], CLOTH, sides=n(10, 6)), ball((0, .030, .999), .011, (206, 46, 84), segments=6, rings=3))

    for mark, side in (("L", -1), ("R", 1)):
        s, e, w = (side * .142, -.012, .925), (side * .172, -.010, .735), (side * .180, .012, .565)
        # A round shoulder runs into a slim upper arm; long wine-red gloves.
        p.put("arm" + mark, ball((side * .134, -.012, .922), .038, SKIN, rz=.038, segments=n(10, 6), rings=5),
              tube([s, (side * .152, -.012, .872), (side * .163, -.012, .800), e], [.035, .032, .028, .024], SKIN, sides=n(10, 6), tones=(1.02, 1.0, .97)),
              tube([(side * .157, -.012, .842), (side * .164, -.011, .796)], [.0385, .0370], WINE, sides=n(10, 6)))
        p.put("fore" + mark, ball(e, .027, shade(CLOTH, 1.1), segments=n(8, 5), rings=4), tube([e, (side * .176, -.002, .675), w], [.027, .029, .019], shade(CLOTH, 1.1), sides=n(10, 6), tones=(1.0, 1.06)),
              tube([w, (side * .181, .015, .545)], [.022, .021], LACE, sides=n(8, 5)),
              hand((side * .181, .016, .548), (-side * .10, .24, -1), SKIN, size=.60, claws=(92, 26, 62), fingers=3 if p.fine else 2, spread=.32))

    # An oval face: high cheeks, a fine chin, white burning eyes.
    head = [(1.030, .030, .034, 0, .026), (1.052, .056, .062, 0, .022), (1.092, .083, .086, 0, .010), (1.135, .093, .096, 0, .000), (1.180, .092, .096, 0, -.006), (1.222, .072, .078, 0, -.012), (1.244, .030, .036, 0, -.014)]
    p.put("head", loft(head, SKIN, sides=n(14, 8), tones=(.92, .98, 1.02, 1.04, 1.06, 1.08)),
          loft([(1.090, .011, .010, 0, .098), (1.102, .013, .014, 0, .104), (1.134, .007, .007, 0, .097)], shade(SKIN, 1.04), sides=5),
          panel([(-.021, .087, 1.070), (-.008, .094, 1.075), (0, .096, 1.072), (.008, .094, 1.075), (.021, .087, 1.070), (0, .095, 1.062)], (176, 34, 66)))
    for side in (-1, 1):
        eye = [(.018, .096, 1.124), (.034, .098, 1.138), (.060, .084, 1.142), (.068, .074, 1.134), (.050, .090, 1.121), (.034, .098, 1.118)]
        p.put("head", glowing(panel([(side * x, y + .004, z) for x, y, z in eye][::side], (255, 255, 255)), .9),
              tube([(side * .018, .099, 1.150), (side * .044, .099, 1.162), (side * .070, .076, 1.156)], [.003, .005, .002], INK, sides=3))

    # A bob with a swept fringe, longer towards the chin.
    p.put("head", shell([(1.040, .088, .080, 0, -.022), (1.090, .112, .104, 0, -.020), (1.160, .116, .112, 0, -.016), (1.215, .104, .104, 0, -.014)], BLUE, opening=2.0, sides=n(12, 7), tones=(.80, .96, 1.08), inner=INK),
          loft([(1.196, .108, .106, 0, -.012), (1.232, .098, .096, 0, -.014), (1.262, .066, .068, -.008, -.018), (1.274, .024, .030, -.012, -.018)], BLUE, sides=n(12, 7), tones=(1.08, 1.16, 1.24), cap_bottom=False))
    fringe = [([(-.098, .036, 1.216), (-.046, .078, 1.236), (.018, .092, 1.230), (.004, .110, 1.176), (-.044, .108, 1.158), (-.088, .080, 1.150)], BLUE),
              ([(-.020, .092, 1.238), (.046, .084, 1.230), (.096, .044, 1.200), (.090, .066, 1.156), (.052, .102, 1.172), (.010, .112, 1.186)], COBALT)]
    for points, tone in fringe:
        p.put("head", panel(points, tone, thickness=.008))
    for side in (-1, 1):
        p.put("head", tube([(side * .098, .030, 1.196), (side * .108, .042, 1.120), (side * .092, .056, 1.050), (side * .078, .062, 1.012)], [.018, .021, .016, .002], shade(BLUE, 1.06 if side > 0 else .92), sides=n(6, 4)))
    if p.fine:
        p.put("head", combine(*[spike((side * .080, .020, 1.076), (side * .080, .022, 1.040), .006, LACE, sides=4) for side in (-1, 1)]))
    return p.mesh()


__all__ = ["build_succubus"]
