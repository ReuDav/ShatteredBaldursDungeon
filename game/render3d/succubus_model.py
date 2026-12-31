"""The succubus of the halls: full hips and a narrow waist, a short black laced top with golden hems."""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, combine, glowing, hand, loft, panel, shell, spike, tube
from game.render3d.geometry import Color, Face, Mesh, shade
from game.render3d.mob_rig import Puppet

SKIN, CLOTH, WINE, LACE = (206, 190, 188), (38, 32, 46), (104, 34, 74), (186, 150, 92)
BLACK, GEM = (24, 22, 26), (206, 46, 84)
BLUE, COBALT, INK = (52, 92, 194), (86, 134, 230), (30, 52, 122)

#: The weight on one leg, one arm a little forward.
_STANCE = dict(hips=(0, 2, 0), chest=(2, -3, -8), head=(-2, 2, 7), armL=(6, 7, 0), foreL=(26, 0, 0),
               armR=(14, -8, 0), foreR=(40, 0, 0), legL=(9, 0, 3), shinL=(-12, 0, 0), legR=(-5, 0, -2),
               shinR=(-3, 0, 0))


#: The body under the top: (height, half width, half depth, y).
_TORSO = ((.757, .0925, .082, .009), (.778, .100, .087, .012), (.800, .109, .090, .014), (.838, .119, .091, .014),
          (.872, .124, .086, .009), (.908, .126, .077, -.002), (.936, .117, .062, -.012), (.952, .082, .052, -.013))
#: The neckline: (height, half width); it starts low and opens towards the shoulders.
_NECK = ((.757, .013), (.791, .013), (.803, .002), (.826, .014), (.856, .029), (.898, .049), (.932, .065), (.952, .070))
_ROWS = (.757, .765, .775, .785, .803, .820, .838, .856, .876, .898, .918, .936, .952)
_ROWS_FAR = (.757, .766, .803, .846, .898, .952)
_CLOTH_LIFT = .003


def _at(table, z: float) -> list[float]:
    """The row of a table at this height."""
    z = min(max(z, table[0][0]), table[-1][0])
    for low, high in zip(table, table[1:]):
        if z <= high[0]:
            break
    t = (z - low[0]) / (high[0] - low[0])
    return [a + (b - a) * t for a, b in zip(low[1:], high[1:])]


def _surface(turn: float, z: float, lift: float = _CLOTH_LIFT) -> tuple[float, float, float]:
    """A place on the chest; ``turn`` is the angle away from straight ahead."""
    wide, deep, mid = _at(_TORSO, z)
    across, ahead = math.sin(turn), math.cos(turn)
    x, y = (wide + lift) * across, mid + (deep + lift) * ahead
    if ahead > 0:
        # Two round forms side by side with a valley between them.
        up = (z - .849) / (.068 if z < .849 else .086)
        out = (abs(x) - .061) / (.082 if abs(x) > .061 else .062)
        left = 1 - up * up - out * out
        if left > 0:
            y += .068 * left ** (.5 + .12 * max(0.0, up)) * min(1.0, ahead * 2.2)
    if ahead > -.25:
        # They are full towards the arms as well.
        up = (z - .846) / (.066 if z < .846 else .080)
        x += math.copysign(.013, across) * max(0.0, 1 - up * up) ** .6 * min(1.0, (across / .75) ** 2) * min(1.0, 1 + ahead / .25)
    return x, y, z


def _edge(z: float) -> float:
    """The angle at which the neckline lies."""
    return math.asin(_at(_NECK, z)[0] / (_at(_TORSO, z)[0] + _CLOTH_LIFT))


def _top(rows, front: int, back: int) -> Mesh:
    """Cloth and bare skin as one closed surface: one column of edges runs along the neckline."""
    verts, faces, rings = [], [], []
    for z in rows:
        edge, side = _edge(z), math.radians(104)
        half = [edge / 2, edge] + [edge + (side - edge) * i / front for i in range(1, front + 1)]
        half += [side + (math.pi - side) * i / back for i in range(1, back)]
        turns = [math.pi, *reversed(half), 0.0, *(-t for t in half)]
        rings.append(range(len(verts), len(verts) + len(turns)))
        # The skin lies a little deeper than the hem.
        lift = .006 if z < .767 else _CLOTH_LIFT
        verts += [_surface(t, z, -.001 if abs(t) < edge * .9 and z > .803 else lift) for t in turns]
    count, middle = len(rings[0]), len(rings[0]) // 2
    bare = range(middle - 2, middle + 2)
    for low, high, z in zip(rings, rings[1:], rows):
        for i in range(count):
            j = (i + 1) % count
            if z == rows[0]:
                tone = LACE
            elif z >= .803 and i in bare:
                tone = SKIN
            else:
                tone = shade(BLACK, .86 if z < .803 else 1.0 if z < .85 else 1.12)
            faces.append(Face((low[i], low[j], high[j], high[i]), tone))
    # The shoulders close round the neck.
    verts.append((0, _at(_TORSO, rows[-1])[2], rows[-1]))
    for i in range(count):
        faces.append(Face((rings[-1][i], rings[-1][(i + 1) % count], len(verts) - 1), SKIN if i in bare else BLACK))
    faces.append(Face(tuple(reversed(rings[0])), shade(BLACK, .6)))
    return Mesh(verts, faces)


def _pull(x: float, y: float, z: float) -> dict[str, float]:
    """How far the legs take the front of the skirt along, so no thigh comes through it in a stride or a kick."""
    def ease(t):
        t = min(max(t, 0.0), 1.0)
        return t * t * (3 - 2 * t)
    front, right = ease((y + .05) / .10) * ease((.625 - z) / .060), ease(.5 + x / .07)
    return {"legR": front * right, "legL": front * (1 - right)}


def build_succubus(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("claw", "kick", "clawL", "hook"), "smoke", ranged=("zap",), quality=q,
               pace=1.1, stance=_STANCE)
    p.bone("hips", "root", (0, 0, .575)).bone("chest", "hips", (0, 0, .690))
    p.bone("head", "chest", (0, -.012, 1.000)).bone("robe", "hips", (0, 0, .640))
    for mark, side in (("L", -1), ("R", 1)):
        p.bone("arm" + mark, "chest", (side * .148, -.012, .925)).bone("fore" + mark, "arm" + mark, (side * .197, -.010, .735))
        p.bone("leg" + mark, "hips", (side * .080, 0, .575)).bone("shin" + mark, "leg" + mark, (side * .072, .012, .325))
    n = p.sides

    for mark, side in (("L", -1), ("R", 1)):
        # Strong legs: a round, full thigh (slimmer where the skirt hides it, so a stride stays under the cloth), narrow knee, a calf that sits high and behind, a fine ankle.
        p.put("leg" + mark, loft([(.318, .043, .045, side * .073, .010), (.360, .058, .062, side * .081, .008), (.420, .080, .076, side * .089, .004),
                                  (.480, .070, .062, side * .086, -.002), (.540, .052, .048, side * .080, -.002)], SKIN, sides=n(12, 6), tones=(.94, .98, 1.0, .98)))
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

    # Wide hips; the wine-red lining reaches up inside the skirt. The skirt swells over them right below the belt and ends in a pointed hem.
    p.put("hips", loft([(.525, .152, .113, 0, -.003), (.600, .124, .092, 0, -.001), (.650, .100, .079, 0, 0)], CLOTH, sides=n(14, 8)))
    folds = n(20, 8)
    skirt = loft([(.395, .249, .207, 0, -.017), (.470, .227, .181, 0, -.015), (.555, .2015, .150, 0, -.011), (.595, .154, .118, 0, -.005), (.612, .1244, .099, 0, -.002), (.640, .110, .087, 0, 0)],
                 CLOTH, sides=folds, tones=(.86, 1.0, 1.10, 1.14, 1.12), jag=.050, cap_bottom=False)
    under = loft([(.352, .235, .196, 0, -.016), (.402, .226, .1865, 0, -.016), (.470, .205, .160, 0, -.015)], WINE, sides=folds, jag=.050, phase=math.tau / folds,
                 cap_bottom=False, cap_top=False)
    for cloth in (under, skirt):
        p.drape("robe", cloth, _pull)
    p.put("robe", loft([(.622, .126, .101, 0, 0), (.654, .117, .094, 0, 0)], LACE, sides=n(14, 8)),
          ball((0, .102, .640), .020, GEM, segments=6, rings=4))

    # A bare, narrow waist under the short laced top.
    p.put("chest", loft([(.655, .090, .0717, 0, .001), (.690, .0746, .0634, 0, .002), (.722, .0678, .0594, 0, .003), (.752, .0764, .0672, 0, .006), (.780, .090, .076, 0, .008)], SKIN,
                        sides=n(16, 9), tones=(.92, .97, 1.0, 1.0)))
    rows = _ROWS if p.fine else _ROWS_FAR
    p.put("chest", _top(rows, 7 if p.fine else 4, 4 if p.fine else 2))
    # A thin golden hem along the deep neckline.
    hem = [z for z in rows if z >= .803]
    for side in (-1, 1):
        p.put("chest", tube([_surface(side * _edge(z), z, .004) for z in hem], .0032, LACE, sides=4))
    if p.fine:
        # One crossed lace below the neckline.
        def knot(x, z):
            return _surface(math.asin(x / .105), z, .005)
        for s in (-1, 1):
            p.put("chest", tube([knot(-.013 * s, .771), knot(0, .781), knot(.013 * s, .791)], .0022, LACE, sides=3),
                  *[ball(knot(.014 * s, z), .0036, LACE, segments=5, rings=3) for z in (.771, .791)])
        # The navel and a fine chain round the waist.
        p.put("chest", ball((0, .0655, .700), .0055, shade(SKIN, .62), ry=.003, rz=.008, segments=5, rings=3),
              tube([(-.060, .0416, .690), (-.0316, .0632, .679), (0, .0703, .674), (.0316, .0632, .679), (.060, .0416, .690)], .0032, LACE, sides=3))
    # Collar, neck, collarbones.
    p.put("chest", loft([(.942, .080, .050, 0, -.013), (.952, .066, .046, 0, -.013), (.985, .037, .036, 0, -.013), (1.030, .035, .035, 0, -.010)], SKIN, sides=n(12, 7), tones=(1.0, 1.02, .94)),
          loft([(.992, .040, .039, 0, -.012), (1.010, .039, .038, 0, -.012)], CLOTH, sides=n(10, 6)), ball((0, .030, .999), .011, LACE, segments=6, rings=3))

    for mark, side in (("L", -1), ("R", 1)):
        s, e, w = (side * .148, -.012, .925), (side * .197, -.010, .735), (side * .236, .012, .565)
        # A round shoulder runs into a full upper arm with a black band; long dark gloves, held clear of the skirt.
        p.put("arm" + mark, ball((side * .1386, -.012, .922), .0445, SKIN, rz=.041, segments=n(10, 6), rings=5),
              tube([s, (side * .1633, -.012, .872), (side * .1815, -.012, .800), e], [.041, .038, .0336, .0282], SKIN, sides=n(10, 6), tones=(1.02, 1.0, .97)),
              tube([(side * .171, -.012, .842), (side * .183, -.011, .796)], [.0458, .0444], BLACK, sides=n(10, 6)))
        p.put("fore" + mark, ball(e, .0318, shade(CLOTH, 1.1), segments=n(8, 5), rings=4), tube([e, (side * .2122, -.002, .675), w], [.0318, .0334, .020], shade(CLOTH, 1.1), sides=n(10, 6), tones=(1.0, 1.06)),
              tube([w, (side * .240, .015, .545)], [.023, .022], LACE, sides=n(8, 5)),
              hand((side * .2396, .016, .548), (side * .05, .24, -1), SKIN, size=.60, claws=(92, 26, 62), fingers=3 if p.fine else 2, spread=.32))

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
