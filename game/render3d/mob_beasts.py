"""Jointed models of beasts, blobs, spirits and elementals.

The same conventions as :mod:`mob_people`: feet on z = 0, face towards +Y,
``q`` below 1 is the lighter copy for the distance.
"""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, glowing, hloft, loft, panel, slab, spike, tube
from game.render3d.geometry import Color, Face, Mesh, mix, shade
from game.render3d.mob_rig import Puppet

BONE = (236, 230, 208)


def _eye(p: Puppet, bone: str, at, r: float, color: Color, white: Color | None = None, glow=0.0) -> None:
    x, y, z = at
    if white:
        p.put(bone, ball(at, r, white, segments=p.sides(6, 4), rings=3))
        y += r * .62
        r *= .62
    dot = ball((x, y, z), r, color, segments=p.sides(5, 4), rings=3)
    p.put(bone, glowing(dot, glow) if glow else dot)


# ---------------------------------------------------------------------------
# Rat, hellhound
# ---------------------------------------------------------------------------
def rat(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("beast", ("pounce", "gnaw"), "flip", quality=q)
    fur, belly, pink = color, mix(color, (236, 220, 200), .45), (222, 150, 146)
    albino = sum(color) > 600
    p.bone("body", "root", (0, -.02, .20)).bone("head", "body", (0, .22, .25)).bone("jaw", "head", (0, .28, .205)).bone("tail", "body", (0, -.30, .19))
    p.put("body", hloft([(.27, .082, .086, 0, .245), (.18, .126, .124, 0, .235), (.02, .162, .158, 0, .222), (-.16, .172, .164, 0, .214), (-.28, .116, .116, 0, .196), (-.34, .044, .050, 0, .186)],
                        fur, sides=p.sides(10, 6), tones=(1.02, 1.05, 1.0, .94, .88)),
          hloft([(.16, .080, .040, 0, .128), (-.05, .116, .050, 0, .094), (-.22, .090, .042, 0, .096)], belly, sides=p.sides(7, 5)))
    for i in range(4 if p.fine else 0):
        p.put("body", spike((0, .10 - i * .10, .375 - .012 * i), (0, .04 - i * .11, .428 - .014 * i), .030, shade(fur, .74), sides=4))
    p.put("head", hloft([(.495, .024, .024, 0, .216), (.45, .050, .046, 0, .222), (.37, .086, .078, 0, .242), (.28, .110, .104, 0, .262), (.19, .092, .094, 0, .262)], fur, sides=p.sides(9, 6),
                        tones=(1.05, 1.04, 1.0, .96)), ball((0, .502, .220), .022, pink, segments=5, rings=3))
    p.put("jaw", hloft([(.44, .026, .012, 0, .192), (.34, .052, .024, 0, .188), (.27, .050, .026, 0, .194)], belly, sides=p.sides(6, 4)))
    for side in (-1, 1):
        p.put("head", spike((side * .012, .478, .204), (side * .012, .484, .164), .012, BONE, sides=4))
        _eye(p, "head", (side * .066, .375, .286), .022, (226, 40, 48) if albino else (18, 14, 16), glow=.6 if albino else 0)
        if not albino:
            p.put("head", ball((side * .072, .392, .294), .007, (250, 250, 250), segments=4, rings=2))
        ear = [(side * .062, .250, .330), (side * .138, .236, .352), (side * .150, .226, .418), (side * .098, .232, .444), (side * .056, .246, .404)]
        p.put("head", panel(ear if side < 0 else ear[::-1], pink, thickness=.012))
        for j in range(3 if p.fine else 0):
            p.put("head", tube([(side * .034, .462, .214), (side * (.120 + .01 * j), .440, .200 + .022 * j)], [.004, .001], (232, 226, 216), sides=3))
        mark = "L" if side < 0 else "R"
        p.bone("leg" + mark, "body", (side * .098, .150, .180)).bone("hind" + mark, "body", (side * .112, -.180, .180))
        p.put("leg" + mark, tube([(side * .100, .150, .185), (side * .118, .178, .095), (side * .112, .160, .030)], [.042, .030, .020], fur, sides=p.sides(6, 4)),
              loft([(0, .026, .046, side * .114, .190), (.026, .020, .032, side * .114, .180)], pink, sides=p.sides(6, 4)))
        p.put("hind" + mark, tube([(side * .108, -.180, .200), (side * .150, -.140, .120), (side * .134, -.215, .050)], [.078, .050, .024], fur, sides=p.sides(7, 4)),
              loft([(0, .030, .068, side * .134, -.170), (.028, .022, .040, side * .134, -.190)], pink, sides=p.sides(6, 4)))
        for i in range(3 if p.fine else 0):
            p.put("leg" + mark, spike((side * .114 + (i - 1) * .016, .228, .014), (side * .114 + (i - 1) * .020, .254, .004), .006, BONE, sides=3))
    p.put("tail", tube([(0, -.32, .186), (.030, -.42, .150), (-.020, -.54, .110), (-.050, -.64, .120), (-.010, -.73, .160)], [.030, .024, .018, .012, .004], pink, sides=p.sides(6, 4),
                       tones=(.9, 1.0, .92, 1.0)))
    return p.mesh()


def hellhound(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("beast", ("pounce", "gnaw"), "flip", quality=q)
    hide, dark, fire = mix(color, (70, 34, 28), .55), (44, 28, 28), (255, 150, 40)
    p.bone("body", "root", (0, -.05, .46)).bone("head", "body", (0, .34, .58)).bone("jaw", "head", (0, .44, .55)).bone("tail", "body", (0, -.42, .52))
    p.put("body", hloft([(.36, .110, .130, 0, .580), (.24, .162, .186, 0, .520), (.06, .170, .188, 0, .500), (-.16, .130, .144, 0, .510), (-.34, .134, .146, 0, .500), (-.44, .070, .084, 0, .510)], hide,
                        sides=p.sides(10, 6), tones=(1.05, 1.0, .94, .9, .86)))
    for i in range(7 if p.fine else 4):
        y = .30 - i * (.11 if p.fine else .19)
        p.put("body", glowing(spike((0, y, .665), (0, y - .070, .800 - .012 * i), .040, mix(fire, (220, 60, 20), i / 7), sides=4), .9))
    for side in (-1, 1):
        for y in (.18, -.02, -.20):
            p.put("body", glowing(slab((side * .160, y, .50), .016, .090, .014, fire, yaw=0, pitch=.5), .8))
    p.put("head", hloft([(.665, .050, .042, 0, .600), (.56, .076, .066, 0, .610), (.45, .112, .108, 0, .640), (.34, .104, .110, 0, .640)], hide, sides=p.sides(9, 6), tones=(.95, 1.0, 1.05)),
          ball((0, .670, .615), .024, dark, segments=5, rings=3))
    p.put("jaw", hloft([(.630, .040, .020, 0, .540), (.50, .066, .034, 0, .540), (.42, .062, .036, 0, .556)], dark, sides=p.sides(7, 4)))
    for side in (-1, 1):
        mark = "L" if side < 0 else "R"
        _eye(p, "head", (side * .070, .500, .680), .022, (255, 220, 70), glow=1.0)
        p.put("head", spike((side * .070, .370, .720), (side * .110, .300, .860), .044, hide, sides=4),
              tube([(side * .050, .400, .740), (side * .090, .340, .840), (side * .070, .400, .930)], [.026, .020, .002], BONE, sides=p.sides(5, 4)))
        for y in (.62, .56):
            p.put("head", spike((side * .042, y, .575), (side * .044, y + .004, .526), .012, BONE, sides=3))
            p.put("jaw", spike((side * .036, y - .02, .550), (side * .038, y - .016, .596), .010, BONE, sides=3))
        p.bone("leg" + mark, "body", (side * .120, .240, .46)).bone("hind" + mark, "body", (side * .110, -.340, .46))
        p.put("leg" + mark, tube([(side * .120, .240, .48), (side * .140, .220, .27), (side * .132, .250, .06)], [.076, .044, .034], hide, sides=p.sides(7, 4)),
              loft([(0, .046, .076, side * .132, .290), (.050, .036, .046, side * .132, .262)], dark, sides=p.sides(7, 4)))
        p.put("hind" + mark, tube([(side * .110, -.340, .50), (side * .150, -.270, .30), (side * .140, -.400, .18), (side * .136, -.360, .05)], [.092, .056, .036, .030], hide, sides=p.sides(7, 4)),
              loft([(0, .044, .076, side * .136, -.320), (.050, .034, .044, side * .136, -.350)], dark, sides=p.sides(7, 4)))
        for i in range(3 if p.fine else 0):
            p.put("leg" + mark, spike((side * .132 + (i - 1) * .026, .350, .024), (side * .132 + (i - 1) * .030, .392, .006), .012, BONE, sides=3))
    p.put("tail", tube([(0, -.42, .52), (0, -.56, .56), (0, -.66, .68)], [.040, .028, .016], hide, sides=p.sides(6, 4)), glowing(spike((0, -.655, .670), (0, -.70, .830), .046, fire, sides=5), 1.0))
    return p.mesh()


# ---------------------------------------------------------------------------
# Crabs, scorpions, spiders
# ---------------------------------------------------------------------------
def _side_legs(p: Puppet, color: Color, *, count: int, root: float, z: float, y0: float, dy: float, reach: float, knee: float, thick: float, tip: Color, fan: float = .5) -> None:
    for i in range(count):
        y = y0 - dy * i
        a = fan * (1 - 2 * i / max(1, count - 1))
        for mark, side in (("L", -1), ("R", 1)):
            name = f"leg{i}{mark}"
            p.bone(name, "body", (side * root, y, z))
            c, s = math.cos(a) * reach, math.sin(a) * reach
            k = (side * (root + c * .52), y + s * .52, z + knee)
            e = (side * (root + c * .86), y + s * .86, z * .46)
            f = (side * (root + c), y + s, .004)
            p.put(name, tube([(side * root, y, z), k, e], [thick, thick * .84, thick * .66], color, sides=p.sides(6, 3), tones=(1.08, .92)),
                  tube([e, f], [thick * .66, .003], tip, sides=p.sides(5, 3)))
            if p.fine:
                p.put(name, ball(k, thick * .98, shade(color, 1.14), segments=5, rings=3))


def _claw(p: Puppet, mark: str, side: int, shoulder, elbow, palm, size: float, color: Color, tip: Color) -> None:
    """An arm that ends in two curved fingers."""
    name = "claw" + mark
    p.bone(name, "body", shoulder)
    p.put(name, tube([shoulder, elbow, palm], [size * .34, size * .32, size * .40], shade(color, .9), sides=p.sides(6, 4)))
    x, y, z = palm
    p.put(name, ball((x, y + size * .45, z), size * .62, color, ry=size * .80, rz=size * .46, segments=p.sides(8, 5), rings=4))
    for s, out in ((1, .62), (-1, .40)):
        base = (x + side * s * size * .36, y + size * .95, z)
        mid = (x + side * s * size * (out + .16), y + size * 1.55, z + size * .04)
        end = (x + side * s * size * .10, y + size * 2.25, z)
        p.put(name, tube([base, mid, end], [size * .34, size * .26, size * .02], color if s > 0 else shade(color, .88), sides=p.sides(6, 4), tones=(1.0, 1.06)))
        if p.fine:
            p.put(name, spike((x + side * s * size * .34, y + size * 1.55, z), (x + side * s * size * .12, y + size * 1.62, z), size * .10, tip, sides=3))


def _crab(p: Puppet, color: Color, shell: Color | None) -> Mesh:
    dark, pale = shade(color, .66), mix(color, (250, 226, 196), .55)
    p.bone("body", "root", (0, 0, .16))
    p.put("body", loft([(.085, .210, .160, 0, 0), (.140, .315, .235, 0, 0), (.215, .335, .245, 0, -.006), (.285, .250, .180, 0, -.020), (.325, .110, .080, 0, -.030)], color, sides=p.sides(12, 7),
                       tones=(.70, .94, 1.06, 1.14)),
          loft([(.090, .200, .150, 0, .010), (.150, .270, .200, 0, .040), (.170, .200, .130, 0, .060)], pale, sides=p.sides(10, 6)))
    for i in range(7 if p.fine else 0):
        a = math.pi * (.16 + .68 * i / 6)
        p.put("body", spike((math.cos(a) * .318, math.sin(a) * .232, .205), (math.cos(a) * .366, math.sin(a) * .272, .222), .022, pale, sides=4))
    if p.fine:
        for x, y in ((-.10, .03), (.09, .05), (.0, -.09), (-.15, -.08), (.15, -.07)):
            p.put("body", ball((x, y, .290 - abs(x) * .12), .026, shade(color, 1.24), rz=.014, segments=5, rings=3))
    for side in (-1, 1):
        p.put("body", tube([(side * .072, .190, .250), (side * .088, .232, .350)], [.020, .015], dark, sides=p.sides(5, 3)))
        _eye(p, "body", (side * .090, .238, .372), .034, (14, 12, 16), (248, 246, 236))
        p.put("body", tube([(side * .034, .236, .150), (side * .050, .270, .120), (side * .020, .280, .104)], [.016, .013, .004], dark, sides=4))
    _side_legs(p, color, count=4, root=.250, z=.150, y0=.110, dy=.090, reach=.300, knee=.110, thick=.030, tip=dark)
    _claw(p, "R", 1, (.215, .170, .170), (.340, .290, .180), (.290, .370, .175), .118, color, pale)
    _claw(p, "L", -1, (-.215, .170, .170), (-.320, .270, .175), (-.270, .345, .170), .092, color, pale)
    if shell:
        # The hermit's borrowed house: a spiral of rings leaning back.
        a, rings = .0, []
        path = [(0, -.040, .30), (.020, -.150, .42), (.030, -.250, .50), (.010, -.330, .56), (-.020, -.390, .62)]
        p.put("body", tube(path, [.215, .200, .140, .080, .010], shell, sides=p.sides(10, 6), tones=(.96, 1.10, .92, 1.10)))
        for k, (pt, r) in enumerate(zip(path[1:4], (.206, .146, .086))):
            p.put("body", ball(pt, r, shade(shell, .72 if k % 2 == 0 else 1.2), ry=r * .30, segments=p.sides(10, 6), rings=4))
    return p.mesh()


def crab(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    return _crab(Puppet("shell", ("pinch", "crush", "pinchL"), "flip", quality=q), mix(color, (214, 62, 40), .45), None)


def hermit_crab(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    return _crab(Puppet("shell", ("crush", "pinchL", "pinch"), "acid", quality=q), mix(color, (196, 120, 76), .4), (206, 184, 146))


def scorpio(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Low and broad: armoured rings, two huge sickle claws, a lantern sting."""
    p = Puppet("shell", ("sting", "whip"), "acid", quality=q)
    acid = color[1] > color[0]
    plate = (118, 168, 44) if acid else (230, 132, 26)
    dark, light = shade(plate, .50), mix(plate, (255, 240, 130), .55)
    bulb = (206, 255, 96) if acid else (255, 220, 84)
    p.bone("body", "root", (0, 0, .17)).bone("tail1", "body", (0, -.36, .20)).bone("tail2", "tail1", (0, -.56, .40)).bone("tail3", "tail2", (0, -.52, .62)).bone("sting", "tail3", (0, -.32, .78))
    n = p.sides(10, 7)
    # Overlapping armour rings, each with a bright rim.
    for i, (y, rx, rz) in enumerate(((.135, .205, .128), (.030, .236, .146), (-.080, .240, .148), (-.185, .210, .132), (-.280, .160, .106))):
        z = .170
        tone = plate if i % 2 == 0 else shade(plate, .88)
        p.put("body", hloft([(y + .085, rx * .82, rz * .78, 0, z), (y + .045, rx * .98, rz * .98, 0, z), (y - .040, rx * 1.04, rz * 1.05, 0, z), (y - .062, rx * 1.02, rz * 1.02, 0, z)], tone, sides=n, tones=(1.06, 1.0, .74)))
        if p.fine:
            p.put("body", ball((0, y, z + rz * 1.0), .034, light, ry=.030, rz=.024, segments=6, rings=3))
            for side in (-1, 1):
                p.put("body", ball((side * rx * .62, y, z + rz * .80), .020, light, rz=.014, segments=5, rings=3))
    p.put("body", hloft([(.330, .110, .076, 0, .150), (.28, .170, .108, 0, .158), (.19, .196, .124, 0, .166)], shade(plate, 1.12), sides=n, tones=(1.0, 1.06)),
          hloft([(.16, .180, .040, 0, .070), (-.25, .150, .036, 0, .070)], light, sides=p.sides(8, 5)))
    for side in (-1, 1):
        p.put("body", ball((side * .064, .280, .246), .042, dark, segments=p.sides(7, 5), rings=4))
        _eye(p, "body", (side * .068, .306, .262), .028, (232, 24, 24), glow=1.0)
        p.put("body", tube([(side * .052, .318, .136), (side * .088, .386, .118), (side * .040, .428, .104)], [.034, .028, .004], dark, sides=p.sides(6, 4)))
        if p.fine:
            _eye(p, "body", (side * .116, .268, .226), .014, (232, 24, 24), glow=1.0)
    # A heavy tail of four beads, then the lantern and its hook.
    chain = [("tail1", ((0, -.375, .205), .098), ((0, -.490, .275), .092)), ("tail2", ((0, -.565, .390), .086), ((0, -.575, .515), .080)), ("tail3", ((0, -.525, .630), .074), ((0, -.430, .720), .068))]
    last = (0, -.300, .180)
    for name, *beads in chain:
        for spot, rad in beads:
            p.put(name, tube([last, spot], [rad * .74, rad * .74], dark, sides=p.sides(7, 4)), ball(spot, rad, plate, segments=p.sides(8, 5), rings=5),
                  spike((spot[0], spot[1] - rad * .55, spot[2] + rad * .50), (spot[0], spot[1] - rad * 1.45, spot[2] + rad * 1.10), rad * .38, light, sides=4))
            last = spot
    p.put("sting", tube([(0, -.430, .720), (0, -.310, .775)], [.050, .052], dark, sides=p.sides(6, 4)), glowing(ball((0, -.215, .785), .118, bulb, ry=.130, segments=p.sides(10, 6), rings=6), .70),
          glowing(ball((-.040, -.170, .850), .030, (255, 255, 226), segments=5, rings=3), 1.0), tube([(0, -.110, .795), (0, -.020, .775), (0, .040, .690), (0, .046, .630)], [.052, .036, .018, .001], dark, sides=p.sides(6, 4)))
    _side_legs(p, shade(plate, .78), count=4, root=.200, z=.150, y0=.120, dy=.105, reach=.330, knee=.095, thick=.036, tip=dark, fan=.60)
    for mark, side in (("R", 1), ("L", -1)):
        name = "claw" + mark
        p.bone(name, "body", (side * .170, .240, .160))
        elbow, wrist = (side * .360, .330, .185), (side * .345, .470, .175)
        p.put(name, tube([(side * .170, .240, .160), elbow, wrist], [.052, .056, .066], shade(plate, .84), sides=p.sides(7, 5)), ball(elbow, .066, plate, segments=p.sides(7, 5), rings=4),
              ball((side * .345, .555, .180), .128, plate, ry=.140, rz=.098, segments=p.sides(10, 6), rings=5))
        for s, wide in ((1, .150), (-1, .110)):
            x = side * .345
            pts = [(x + side * s * .070, .640, .180), (x + side * s * wide, .760, .190), (x + side * s * wide * .74, .880, .186), (x + side * s * .012, .955, .176)]
            p.put(name, tube(pts, [.066, .056, .034, .002], light if s > 0 else plate, sides=p.sides(7, 5), tones=(.90, 1.04, 1.12)))
            for k in range(2 if p.fine else 0):
                p.put(name, spike((x + side * s * (wide * .72), .730 + k * .070, .186), (x + side * s * (wide * .38), .740 + k * .070, .184), .016, BONE, sides=3))
    return p.mesh()


def spider(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """The spinner: a bloated mossy sac on eight bright legs."""
    p = Puppet("shell", ("rear", "gnaw"), "swell", ranged=("spit",), quality=q)
    sac, leg, spot = mix(color, (84, 140, 96), .60), mix(color, (138, 214, 160), .65), mix(color, (50, 86, 62), .7)
    p.bone("body", "root", (0, .04, .26)).bone("tail", "body", (0, -.04, .30)).bone("head", "body", (0, .16, .27)).bone("jaw", "head", (0, .28, .23))
    p.put("tail", hloft([(.02, .110, .110, 0, .300), (-.08, .238, .222, 0, .350), (-.24, .286, .262, 0, .372), (-.40, .228, .214, 0, .356), (-.50, .110, .110, 0, .330), (-.545, .030, .034, 0, .318)], sac,
                        sides=p.sides(12, 7), tones=(.92, 1.02, 1.06, .96, .84)))
    for i, (a, y, r) in enumerate(((.5, -.12, .044), (1.2, -.20, .052), (1.9, -.13, .040), (2.6, -.24, .046), (.9, -.34, .040), (2.1, -.36, .046), (1.55, -.29, .034), (.2, -.26, .040), (2.95, -.12, .034))[:9 if p.fine else 5]):
        k = math.sqrt(max(.05, 1 - ((y + .24) / .30) ** 2))
        p.put("tail", ball((math.cos(a) * .272 * k, y, .372 + math.sin(a) * .250 * k), r, spot if i % 3 else shade(leg, .9), ry=r, rz=r * .55, segments=6, rings=3))
    p.put("body", hloft([(.20, .110, .090, 0, .260), (.10, .150, .118, 0, .268), (-.02, .110, .096, 0, .280)], shade(sac, .80), sides=p.sides(9, 6)))
    p.put("head", hloft([(.335, .060, .050, 0, .256), (.27, .106, .086, 0, .270), (.18, .100, .084, 0, .272)], sac, sides=p.sides(8, 6), tones=(1.05, 1.0)))
    for side in (-1, 1):
        _eye(p, "head", (side * .046, .322, .292), .030, (12, 12, 14), (250, 250, 244))
        for x, z, r in ((.088, .300, .016), (.066, .342, .014), (.024, .346, .013)) if p.fine else ():
            _eye(p, "head", (side * x, .285, z), r, (14, 12, 16))
        p.put("jaw", tube([(side * .032, .325, .236), (side * .050, .372, .206), (side * .026, .384, .140)], [.024, .020, .002], (250, 246, 226), sides=p.sides(5, 4)))
    _side_legs(p, leg, count=4, root=.110, z=.270, y0=.130, dy=.058, reach=.500, knee=.250, thick=.027, tip=shade(leg, .7), fan=1.02)
    return p.mesh()


# ---------------------------------------------------------------------------
# Bat, snake, piranha
# ---------------------------------------------------------------------------
def bat(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("flyer", ("swoop", "rake"), "drop", quality=q, air=.62)
    fur, skin, dark = mix(color, (44, 36, 48), .62), (124, 28, 40), (30, 24, 32)
    z = .70
    p.bone("body", "root", (0, 0, z)).bone("jaw", "body", (0, .10, z + .06)).bone("legL", "body", (-.045, -.04, z - .13)).bone("legR", "body", (.045, -.04, z - .13))
    p.put("body", ball((0, -.02, z - .03), .115, fur, ry=.110, rz=.150, segments=p.sides(9, 6), rings=5), ball((0, .050, z + .110), .096, fur, segments=p.sides(8, 6), rings=5),
          loft([(z - .10, .060, .030, 0, .080), (z + .04, .070, .030, 0, .090)], mix(fur, (150, 120, 110), .4), sides=6), spike((0, .125, z + .100), (0, .165, z + .112), .030, (92, 60, 66), sides=4))
    p.put("jaw", ball((0, .112, z + .056), .040, skin, rz=.016, segments=5, rings=3))
    for side in (-1, 1):
        mark = "L" if side < 0 else "R"
        _eye(p, "body", (side * .042, .126, z + .136), .019, (255, 48, 40), glow=1.0)
        p.put("body", spike((side * .052, .030, z + .170), (side * .088, .010, z + .330), .040, fur, sides=4), spike((side * .055, .044, z + .178), (side * .084, .028, z + .296), .022, skin, sides=3),
              spike((side * .020, .130, z + .074), (side * .021, .134, z + .034), .009, BONE, sides=3))
        p.put("leg" + mark, tube([(side * .045, -.04, z - .14), (side * .050, -.02, z - .220)], [.018, .012], dark, sides=4))
        for i in range(3 if p.fine else 1):
            p.put("leg" + mark, spike((side * .050, -.02, z - .215), (side * .050 + (i - 1) * .022, .020, z - .262), .008, BONE, sides=3))
        s, wing, tip = side, "wing" + mark, "tip" + mark
        p.bone(wing, "body", (s * .090, -.02, z + .030)).bone(tip, wing, (s * .360, -.02, z + .110))
        root, w, a = (s * .080, .010, z + .050), (s * .360, -.010, z + .130), (s * .380, -.110, z - .120)
        b, hind, mid = (s * .700, -.060, z + .100), (s * .090, -.090, z - .120), (s * .230, -.130, z - .150)
        f1, f2, f3 = (s * .690, -.080, z - .010), (s * .560, -.120, z - .130), (s * .460, -.120, z - .070)
        def sheet(*pts, tone=1.0):
            return panel(list(pts) if s > 0 else list(pts)[::-1], shade(skin, tone))
        p.put(wing, sheet(root, hind, mid, a, w, tone=.92), tube([root, w], [.022, .016], dark, sides=4), tube([w, a], [.010, .003], dark, sides=3), tube([root, mid], [.010, .003], dark, sides=3),
              spike(w, (w[0], w[1] + .02, w[2] + .060), .012, BONE, sides=3))
        p.put(tip, sheet(w, a, f3, f2, tone=.82), sheet(w, f2, f1, b, tone=1.02), tube([w, b], [.014, .003], dark, sides=4), tube([w, f2], [.009, .002], dark, sides=3), tube([w, f1], [.009, .002], dark, sides=3))
    return p.mesh()


def snake(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Coiled, with the front third raised to strike."""
    p = Puppet("snake", ("strike", "sidewind"), "limp", quality=q)
    skin, belly, band = mix(color, (96, 168, 84), .4), mix(color, (236, 232, 176), .65), shade(color, .56)
    p.bone("body", "root", (0, 0, 0)).bone("tail", "body", (-.18, -.20, .06)).bone("neck1", "body", (.02, .06, .12)).bone("neck2", "neck1", (0, .12, .34)).bone("head", "neck2", (0, .16, .52)).bone("jaw", "head", (0, .20, .50))
    n = 15 if p.fine else 10
    coil = [(math.cos(a) * r, math.sin(a) * r * .86 - .04, .070 + h) for a, r, h in
            ((-2.5 + 7.0 * i / (n - 1), .30 - .12 * (i / (n - 1)), .10 * max(0.0, i / (n - 1) - .45) / .55) for i in range(n))]
    coil.append((.02, .06, .150))
    p.put("body", tube(coil, [.050 + .030 * math.sin(min(1.0, i / 6) * math.pi / 2) for i in range(len(coil))], skin, sides=p.sides(8, 5), tones=[(1.0, .74)[i % 2] for i in range(len(coil) - 1)]))
    t0 = coil[0]
    p.put("tail", tube([t0, (t0[0] - .060, t0[1] + .090, .050), (t0[0] - .150, t0[1] + .110, .042), (t0[0] - .230, t0[1] + .050, .060)], [.050, .038, .024, .004], skin, sides=p.sides(6, 4), tones=(1.0, .74, 1.0)))
    p.put("neck1", tube([(.02, .06, .130), (0, .070, .240), (0, .120, .350)], [.080, .074, .066], skin, sides=p.sides(9, 5), tones=(1.0, .74)),
          tube([(.02, .110, .150), (0, .122, .240), (0, .164, .340)], [.050, .048, .044], belly, sides=p.sides(6, 4)))
    p.put("neck2", tube([(0, .120, .340), (0, .160, .440), (0, .170, .525)], [.066, .076, .060], skin, sides=p.sides(9, 5), tones=(1.0, .80)),
          tube([(0, .164, .345), (0, .210, .440), (0, .206, .505)], [.044, .050, .036], belly, sides=p.sides(6, 4)))
    p.put("head", hloft([(.400, .032, .024, 0, .512), (.33, .068, .044, 0, .524), (.23, .098, .064, 0, .538), (.14, .070, .056, 0, .532), (.10, .040, .040, 0, .524)], skin, sides=p.sides(9, 6), tones=(1.08, 1.08, 1.0, .9)),
          slab((0, .24, .598), .060, .130, .014, band))
    p.put("jaw", hloft([(.380, .030, .012, 0, .488), (.28, .062, .022, 0, .486), (.18, .056, .024, 0, .492)], belly, sides=p.sides(7, 4)),
          tube([(0, .360, .494), (0, .450, .490)], [.007, .005], (220, 34, 48), sides=3), tube([(0, .450, .490), (-.024, .494, .498)], [.005, .001], (220, 34, 48), sides=3),
          tube([(0, .450, .490), (.024, .494, .498)], [.005, .001], (220, 34, 48), sides=3))
    for side in (-1, 1):
        _eye(p, "head", (side * .070, .280, .562), .022, (16, 12, 12), (255, 214, 50))
        p.put("head", spike((side * .030, .368, .504), (side * .030, .372, .456), .010, BONE, sides=3))
    return p.mesh()


def piranha(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("fish", ("snap", "roll"), "flip", quality=q)
    back, belly, fin = mix(color, (54, 96, 150), .4), (214, 62, 48), (168, 42, 44)
    p.bone("body", "root", (0, 0, .26)).bone("tail", "body", (0, -.26, .28)).bone("jaw", "body", (0, .20, .20))
    p.put("body", hloft([(.33, .060, .066, 0, .300), (.24, .108, .130, 0, .300), (.08, .138, .194, 0, .290), (-.10, .110, .164, 0, .290), (-.26, .044, .072, 0, .290)], back, sides=p.sides(11, 7),
                        tones=(1.08, 1.02, .96, .88)), hloft([(.22, .078, .060, 0, .200), (.06, .112, .076, 0, .160), (-.12, .080, .064, 0, .176), (-.22, .030, .030, 0, .230)], belly, sides=p.sides(8, 5)))
    p.put("jaw", hloft([(.340, .052, .026, 0, .204), (.26, .086, .040, 0, .188), (.16, .080, .044, 0, .190)], shade(back, .74), sides=p.sides(8, 5), tones=(1.0, .9)))
    for i in range(7 if p.fine else 4):
        x = (i - (3 if p.fine else 1.5)) * (.022 if p.fine else .036)
        y = .345 - abs(x) * .8
        p.put("jaw", spike((x, y, .216), (x, y + .008, .270), .012, (252, 250, 240), sides=3))
        p.put("body", spike((x, y - .008, .262), (x, y, .214), .011, (252, 250, 240), sides=3))
    for side in (-1, 1):
        _eye(p, "body", (side * .096, .236, .340), .030, (14, 12, 14), (255, 206, 60))
        f = [(side * .120, .100, .220), (side * .240, .010, .150), (side * .210, -.060, .200), (side * .126, .020, .250)]
        p.put("body", panel(f if side > 0 else f[::-1], fin))
    p.put("body", panel([(0, .100, .470), (0, -.060, .600), (0, -.150, .560), (0, -.150, .430)], fin), panel([(0, -.060, .130), (0, -.180, .070), (0, -.190, .210)], fin))
    p.put("tail", hloft([(-.22, .044, .066, 0, .290), (-.33, .024, .050, 0, .290)], back, sides=p.sides(7, 4)), panel([(0, -.310, .310), (0, -.500, .450), (0, -.430, .290)], fin),
          panel([(0, -.310, .275), (0, -.430, .290), (0, -.500, .130)], shade(fin, .86)))
    return p.mesh()


# ---------------------------------------------------------------------------
# Slime, evil eye, larva
# ---------------------------------------------------------------------------
def slime(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A glossy drop with a darker heart."""
    p = Puppet("blob", ("hop", "lash"), "puddle", quality=q)
    jelly = mix(color, (40, 190, 40), .45)
    p.bone("body", "root", (0, 0, 0)).bone("eyes", "body", (0, .20, .26))
    n = p.sides(14, 8)
    p.put("body", loft([(0, .385, .385), (.035, .405, .405), (.130, .385, .385), (.250, .315, .315), (.350, .205, .205), (.405, .080, .080)], jelly, sides=n, tones=(.50, .74, .94, 1.10, 1.24)))
    for x, y, z, r in ((-.150, .150, .318, .046), (-.090, .070, .372, .026), (.160, -.120, .310, .030)):
        p.put("body", glowing(ball((x, y, z), r, mix(jelly, (240, 255, 220), .75), rz=r * .45, segments=5, rings=3), .5))
    for i in range(8 if p.fine else 5):
        a = math.tau * i / (8 if p.fine else 5) + .3
        p.put("body", ball((math.cos(a) * .375, math.sin(a) * .375, .030), .056 + .018 * (i % 3), shade(jelly, .70), rz=.030, segments=6, rings=3))
    for side in (-1, 1):
        _eye(p, "eyes", (side * .098, .272, .245), .046, (16, 30, 12), (238, 255, 226))
    p.put("eyes", slab((0, .345, .165), .110, .020, .020, shade(jelly, .38)))
    return p.mesh()


def demon_spawner(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A floating ball of raw flesh with a black hole that something looks out of."""
    p = Puppet("orb", ("hop", "lash"), "swell", quality=q, air=.36, blood=(150.0, 10.0, 12.0))
    z, r = .74, .300
    p.bone("body", "root", (0, 0, z)).bone("shell", "body", (0, 0, z)).bone("crust", "body", (0, 0, z)).bone("hole", "body", (0, 0, z))
    n = p.sides(16, 9)
    p.put("body", ball((0, 0, z), r * .90, shade(color, .62), segments=n, rings=11 if p.fine else 6))
    # Two coats of ragged flesh turn against each other.
    for bone, count, reach, wide, tone in (("shell", 64, .150, .085, 1.0), ("crust", 46, .105, .105, .78)):
        count = count if p.fine else count // 3
        for i in range(count):
            up = 1.0 - 2.0 * (i + .5) / count
            turn, flat = i * 2.39996 + (.9 if bone == "crust" else 0), math.sqrt(1.0 - up * up)
            d = (math.cos(turn) * flat, math.sin(turn) * flat, up)
            if d[1] > .80:
                continue                        # the mouth of the hole stays open
            long = r * .86 + reach * (.62 + .38 * math.sin(i * 5.1))
            base = tuple(v * r * .80 + c for v, c in zip(d, (0, 0, z)))
            tip = tuple(v * long + c for v, c in zip((d[0] - d[1] * .25, d[1] + d[0] * .25, d[2]), (0, 0, z)))
            hue = mix(shade(color, tone * (.82 + .30 * ((i * 7) % 5) / 4)), (255, 96, 60), .10 * (i % 3))
            p.put(bone, spike(base, tip, wide * (1.0 if p.fine else 1.7), hue, sides=5 if p.fine else 3))
    for ring, col, y, glow in ((.200, (108, 12, 14), .235, 0), (.155, (58, 6, 10), .262, 0), (.105, (16, 2, 4), .284, 0)):
        disc = [(math.cos(math.tau * k / n) * ring * (1 + .10 * math.sin(k * 3.1)), y, z + math.sin(math.tau * k / n) * ring * (1 + .10 * math.sin(k * 2.3))) for k in range(n)]
        p.put("hole", panel(disc[::-1], col))
    for side in (-1, 1):                        # the ripper that waits inside
        p.put("hole", glowing(ball((side * .038, .290, z + .012), .017, (255, 150, 40), segments=5, rings=3), 1.0))
    if p.fine:
        for i in range(7):                      # threads of blood hang from it
            a = i * .9
            x, y = math.cos(a) * .15, math.sin(a) * .15
            p.put("body", tube([(x, y, z - .22), (x * 1.1, y * 1.1, z - .34), (x * 1.05, y * 1.05, z - .42 - .04 * (i % 3))], [.020, .012, .003], shade(color, .55), sides=4))
    return p.mesh()


def _lid(center, r: float, start: float, end: float, color: Color, sides: int, rings: int) -> Mesh:
    """Part of a ball around ``center`` that opens towards +Y (an eyelid)."""
    cx, cy, cz = center
    verts, faces = [], []
    for i in range(rings + 1):
        up = start + (end - start) * i / rings          # latitude, from the front
        for j in range(sides + 1):
            turn = math.pi * j / sides                  # right corner to left corner
            verts.append((cx + math.cos(turn) * r, cy + math.sin(turn) * math.cos(up) * r, cz + math.sin(turn) * math.sin(up) * r))
    for i in range(rings):
        for j in range(sides):
            k = i * (sides + 1) + j
            quad = (k, k + 1, k + sides + 2, k + sides + 1)
            if end < start:
                quad = quad[::-1]
            tone = shade(color, .92 + .16 * (i % 2) + .10 * i / rings)
            faces += [Face(quad, tone), Face(quad[::-1], shade(color, .6))]
    return Mesh(verts, faces)


def evil_eye(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """One huge eye in a purple hide, a wide grin and writhing feelers."""
    p = Puppet("floater", ("gaze", "lash"), "deflate", ranged=("gaze",), quality=q, air=.22)
    skin, dark, tip = mix(color, (126, 66, 196), .55), (74, 38, 122), (244, 236, 214)
    z, r = .62, .310
    ey, ez = .110, z + .050                 # middle of the eyeball
    p.bone("body", "root", (0, 0, z)).bone("lids", "body", (0, ey, ez)).bone("jaw", "body", (0, .100, z - .130))
    n = p.sides(14, 9)
    p.put("body", ball((0, -.030, z), r, skin, ry=.290, segments=n, rings=9 if p.fine else 6))
    # Only the part between the lids exists, nothing can poke through the hide.
    white = _lid((0, ey, ez), .238, -.95, .85, (246, 242, 234), p.sides(12, 7), 6 if p.fine else 4)
    p.put("body", Mesh(white.vertices, white.faces[::2]))
    front = ey + .238
    for ring, col, y, glow in ((.112, (150, 14, 22), .000, .3), (.092, (232, 44, 34), .010, .6), (.066, (255, 128, 50), .018, .8), (.044, (18, 6, 10), .026, 0)):
        disc = [(math.cos(math.tau * k / n) * ring, front + y - .020 * (ring / .112) ** 2, ez - .010 + math.sin(math.tau * k / n) * ring) for k in range(n)]
        plate = panel(disc[::-1], col)
        p.put("body", glowing(plate, glow) if glow else plate)
    p.put("body", glowing(panel([(-.050, front + .034, ez + .060), (-.018, front + .034, ez + .066), (-.014, front + .034, ez + .034), (-.046, front + .034, ez + .030)], (255, 255, 255)), 1.0))
    for a in (.35, .95, 2.2, 2.8, 3.7, 4.4, 5.2, 5.8) if p.fine else ():
        at = lambda t, m: (math.cos(t) * m, ey + math.sqrt(max(.0, .242 ** 2 - m * m)), ez + math.sin(t) * m)
        p.put("body", tube([at(a, .205), at(a + .16, .172), at(a, .140), at(a - .10, .122)], [.008, .006, .005, .002], (214, 70, 74), sides=3))
    # Heavy lids; they blink and narrow while it takes aim.
    p.put("lids", _lid((0, ey, ez), .254, .52, 1.75, shade(skin, 1.10), p.sides(9, 6), 3 if p.fine else 2), _lid((0, ey, ez), .252, -.62, -1.60, shade(skin, .82), p.sides(9, 6), 3 if p.fine else 2))
    for i in range(5 if p.fine else 3):
        t = math.pi * (i + 1) / (6 if p.fine else 4)
        base = (math.cos(t) * .250, ey + math.sin(t) * .220, ez + .126 * math.sin(t))
        p.put("lids", spike(base, (base[0] * 1.22, base[1] + .070, base[2] + .070), .018, dark, sides=4))
    # The grin: a dark gash below the eye, teeth above and below.
    p.put("body", loft([(z - .235, .120, .070, 0, .150), (z - .195, .190, .110, 0, .140), (z - .160, .205, .120, 0, .135)], (46, 12, 40), sides=p.sides(11, 7)))
    p.put("jaw", loft([(z - .300, .110, .080, 0, .110), (z - .240, .200, .140, 0, .108), (z - .215, .214, .154, 0, .106)], shade(skin, .74), sides=p.sides(11, 7), tones=(.86, 1.05)))
    count = 9 if p.fine else 6
    for i in range(count):
        t = math.pi * (i + 1) / (count + 1)
        x, y = math.cos(t) * .190, .118 + math.sin(t) * .132
        p.put("body", spike((x, y, z - .158), (x * .98, y + .006, z - .212), .020, tip, sides=4))
        p.put("jaw", spike((x * 1.04, y + .010, z - .222), (x, y + .014, z - .172), .018, shade(tip, .92), sides=4))
    # Feelers sprout from the back of the body; every one has its own joint.
    spots = ((.62, .95), (1.25, 1.10), (1.89, 1.10), (2.52, .95), (3.35, .72), (-.21, .72), (4.05, .62), (-.91, .62))[:8 if p.fine else 6]
    for i, (a, long) in enumerate(spots):
        d = (math.cos(a), -.42, math.sin(a))
        k = math.sqrt(sum(v * v for v in d))
        d = tuple(v / k for v in d)
        base = tuple(o + v * r * .90 for o, v in zip((0, -.030, z), d))
        m1 = tuple(o + v * r * (1.0 + .34 * long) for o, v in zip((0, -.030, z), d))
        m2 = (m1[0] + d[0] * .090 * long, m1[1] + .030, m1[2] + .080 * long)
        end = (m2[0] + d[0] * .040, m2[1] + .070, m2[2] + .060 * long)
        name = f"feeler{i}"
        p.bone(name, "body", base)
        p.put(name, tube([base, m1, m2, end], [.044, .034, .024, .018], dark, sides=p.sides(6, 4), tones=(.9, 1.05, 1.15)), ball(end, .030, tip, segments=p.sides(6, 4), rings=3))
    return p.mesh()


def larva(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Yog's spawn: a segmented grub that is mostly mouth."""
    p = Puppet("beast", ("gnaw", "pounce"), "swell", quality=q)
    flesh, dark = mix(color, (190, 90, 120), .4), (86, 24, 60)
    p.bone("body", "root", (0, 0, .16)).bone("head", "body", (0, .16, .22)).bone("jaw", "head", (0, .22, .16)).bone("tail", "body", (0, -.16, .16))
    for i, (y, r, z) in enumerate(((.10, .172, .190), (-.02, .178, .180), (-.14, .158, .162))):
        p.put("body", ball((0, y, z), r, flesh if i % 2 == 0 else shade(flesh, .82), ry=.100, segments=p.sides(10, 6), rings=5))
    for i, (y, r) in enumerate(((-.25, .122), (-.34, .084), (-.41, .046))):
        p.put("tail", ball((0, y, .130 - .02 * i), r, shade(flesh, .82) if i % 2 == 0 else flesh, ry=.070, segments=p.sides(8, 5), rings=4))
    p.put("head", ball((0, .20, .230), .180, flesh, ry=.140, segments=p.sides(11, 7), rings=6), ball((0, .300, .215), .120, dark, ry=.050, segments=p.sides(9, 6), rings=4))
    for i in range(9 if p.fine else 6):
        a = math.tau * i / (9 if p.fine else 6)
        base = (math.cos(a) * .122, .325, .215 + math.sin(a) * .118)
        p.put("jaw" if math.sin(a) < -.3 else "head", spike(base, (math.cos(a) * .050, .375, .215 + math.sin(a) * .046), .022, BONE, sides=3))
    for x, z, r in ((-.095, .350, .026), (.095, .350, .026), (0, .398, .022), (-.150, .280, .018), (.150, .280, .018)):
        _eye(p, "head", (x, .255, z), r, (255, 214, 60), glow=1.0)
    for side in (-1, 1):
        mark = "L" if side < 0 else "R"
        p.bone("leg" + mark, "body", (side * .130, .080, .120)).bone("hind" + mark, "body", (side * .130, -.080, .120))
        p.put("leg" + mark, tube([(side * .130, .080, .120), (side * .230, .110, .120), (side * .250, .120, .006)], [.030, .022, .003], dark, sides=p.sides(5, 3)))
        p.put("hind" + mark, tube([(side * .130, -.080, .120), (side * .225, -.100, .110), (side * .240, -.120, .006)], [.028, .020, .003], dark, sides=p.sides(5, 3)))
    return p.mesh()


# ---------------------------------------------------------------------------
# Wraith and the four elementals
# ---------------------------------------------------------------------------
def wraith(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("floater", ("swipe", "lash"), "smoke", ranged=("flare",), quality=q)
    cloth, inner = mix(color, (30, 32, 44), .72), (10, 10, 16)
    p.bone("body", "root", (0, 0, .62)).bone("head", "body", (0, 0, .80)).bone("tail", "body", (0, -.02, .46)).bone("armL", "body", (-.165, 0, .70)).bone("armR", "body", (.165, 0, .70))
    p.put("body", loft([(.42, .110, .090, 0, -.020), (.54, .150, .118, 0, 0), (.68, .195, .130, 0, 0), (.78, .120, .096, 0, 0)], cloth, sides=p.sides(10, 6), tones=(.80, 1.0, 1.10)))
    p.put("tail", tube([(0, -.02, .50), (.030, -.060, .34), (-.030, -.130, .22), (.020, -.230, .14), (.090, -.320, .15)], [.126, .100, .066, .036, .003], cloth, sides=p.sides(9, 5), tones=(.94, .86, .78, .70)))
    for i in range(6 if p.fine else 3):
        a = math.tau * i / (6 if p.fine else 3)
        p.put("tail", spike((math.cos(a) * .100, -.03 + math.sin(a) * .080, .47), (math.cos(a) * .170, -.08 + math.sin(a) * .130, .24 + .05 * (i % 2)), .044, shade(cloth, .8), sides=3))
    p.put("head", ball((0, 0, .885), .140, cloth, segments=p.sides(10, 6), rings=6), ball((0, .046, .880), .112, inner, segments=p.sides(9, 6), rings=5),
          spike((0, -.060, .970), (0, -.190, 1.080), .080, cloth, sides=p.sides(6, 4)))
    for side in (-1, 1):
        mark = "L" if side < 0 else "R"
        _eye(p, "head", (side * .046, .142, .895), .024, (255, 255, 255), glow=1.0)
        p.put("arm" + mark, tube([(side * .165, 0, .70), (side * .235, .060, .60), (side * .240, .170, .58)], [.064, .060, .074], cloth, sides=p.sides(7, 4), tones=(1.0, .84)))
        for i in range(3):
            p.put("arm" + mark, tube([(side * .240 + (i - 1) * .026, .185, .570), (side * .245 + (i - 1) * .036, .250, .560), (side * .240 + (i - 1) * .038, .290, .500)], [.013, .011, .002],
                                     mix(color, (220, 232, 240), .5), sides=3))
    return p.mesh()


_ELEMENTS = {"fire": ((255, 104, 24), (255, 196, 48), (255, 246, 190), (196, 40, 16)), "frost": ((112, 190, 240), (180, 232, 255), (246, 254, 255), (50, 104, 184)),
             "shock": ((250, 214, 50), (255, 244, 140), (255, 255, 240), (176, 116, 20)), "chaos": ((176, 70, 216), (120, 226, 160), (250, 226, 255), (92, 26, 130))}


def elemental(color: Color, accent: Color | None = None, q: float = 1.0, kind: str = "fire") -> Mesh:
    """A living flame, crystal, spark or tear in the world: bright heart, dark eyes."""
    p = Puppet("floater", ("swipe", "flare", "lash"), "snuff", ranged=("flare",), quality=q)
    outer, middle, heart, deep = _ELEMENTS[kind]
    p.bone("body", "root", (0, 0, .46)).bone("ring", "body", (0, 0, .46)).bone("armL", "body", (-.190, .02, .54)).bone("armR", "body", (.190, .02, .54)).bone("tail", "body", (0, 0, .30))

    def lit(mesh, amount=.75):
        return glowing(mesh, amount)

    n = p.sides(10, 6)
    if kind == "frost":
        p.put("body", lit(loft([(.28, .110, .100, 0, 0), (.42, .210, .185, 0, 0), (.62, .230, .200, 0, 0), (.80, .120, .110, 0, 0), (.92, .020, .020, 0, 0)], outer, sides=6, tones=(.76, .94, 1.08, 1.2)), .35))
        for i, (a, z, out, up) in enumerate(((.3, .60, .20, .26), (2.8, .62, .20, .28), (.15, .74, .12, .30), (3.0, .74, .12, .28), (4.2, .60, .18, .24), (5.2, .58, .18, .22))):
            x, y = math.cos(a) * .160, math.sin(a) * .130
            p.bone(f"flame{i}", "body", (x, y, z))
            p.put(f"flame{i}", lit(spike((x, y, z), (x + math.cos(a) * out, y + math.sin(a) * out * .7, z + up), .060, middle, sides=5), .45))
        p.put("tail", lit(spike((0, 0, .34), (0, -.03, .02), .110, deep, sides=6), .3))
    else:
        # Tongues of fire: twisted lofts that end in points.
        p.put("body", lit(loft([(.20, .120, .110, 0, 0), (.32, .215, .190, 0, 0), (.50, .235, .205, 0, 0), (.66, .165, .150, 0, -.010), (.82, .085, .080, .020, -.020), (.98, .008, .008, .040, -.020)], outer, sides=n,
                               tones=(.72, .92, 1.0, 1.08, 1.16))))
        for i in range(7 if p.fine else 4):
            a = math.pi * (.80 + 1.40 * i / (6 if p.fine else 3))        # none before the face
            x, y = math.cos(a) * .165, math.sin(a) * .145
            tall = .22 + .08 * (i % 3)
            name = f"flame{i}"
            p.bone(name, "body", (x, y, .46))
            p.put(name, lit(tube([(x, y, .46), (x * 1.42, y * 1.42, .60), (x * 1.30, y * 1.30, .60 + tall * .6), (x * 1.16, y * 1.16, .60 + tall)], [.074, .058, .032, .002], middle if i % 2 else outer, sides=p.sides(6, 4), tones=(.9, 1.0, 1.14))))
        p.put("tail", lit(tube([(0, 0, .30), (.04, -.03, .18), (-.03, -.05, .08), (.02, -.08, .01)], [.120, .080, .044, .003], deep, sides=p.sides(7, 4))))
    p.put("body", lit(ball((0, .120, .52), .150, heart if kind != "chaos" else middle, ry=.125, rz=.155, segments=n, rings=5), .95))
    for side in (-1, 1):
        mark = "L" if side < 0 else "R"
        dark = (52, 14, 10) if kind == "fire" else (16, 34, 78) if kind == "frost" else (74, 40, 6) if kind == "shock" else (30, 6, 44)
        eye = [(side * .020, .272, .560), (side * .100, .246, .608), (side * .096, .254, .530), (side * .040, .276, .518)]
        p.put("body", panel(eye if side < 0 else eye[::-1], dark))
        p.put("arm" + mark, lit(tube([(side * .180, .02, .54), (side * .290, .070, .50), (side * .320, .180, .52)], [.066, .056, .062], outer, sides=p.sides(6, 4))),
              lit(ball((side * .322, .200, .525), .068, middle, segments=p.sides(7, 5), rings=4), .9))
        for i in range(3 if p.fine else 2):
            t = i - (1 if p.fine else .5)
            p.put("arm" + mark, lit(spike((side * .322 + t * .034, .240, .530), (side * .322 + t * .060, .330, .560), .024, heart, sides=4), .9))
    p.put("body", panel([(-.054, .262, .462), (0, .268, .432), (.054, .262, .462), (.028, .268, .480), (-.028, .268, .480)], (60, 16, 12) if kind == "fire" else shade(deep, .5)))
    count = 6 if p.fine else 4
    for i in range(count):
        a = math.tau * i / count
        x, y, z = math.cos(a) * .400, math.sin(a) * .400, .46 + .10 * math.sin(a * 3)
        if kind == "shock":
            b = (math.cos(a + .55) * .390, math.sin(a + .55) * .390, z + .06)
            m = ((x + b[0]) / 2, (y + b[1]) / 2, z + .12)
            p.put("ring", lit(tube([(x, y, z), m, (m[0], m[1], z), b], [.012, .010, .010, .003], heart, sides=3), 1.0))
        elif kind == "frost":
            p.put("ring", lit(spike((x, y, z - .04), (x, y, z + .100), .034, heart, sides=5), .6), lit(spike((x, y, z - .04), (x, y, z - .110), .034, middle, sides=5), .6))
        else:
            tone = (outer, middle, heart)[i % 3] if kind == "fire" else ((255, 90, 160), (90, 230, 170), (250, 220, 90))[i % 3]
            p.put("ring", lit(ball((x, y, z), .030 + .012 * (i % 2), tone, segments=5, rings=3), .95))
    return p.mesh()


def _element(kind: str):
    def build(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
        return elemental(color, accent, q, kind)
    return build


BUILDERS = {"rat": rat, "hellhound": hellhound, "crab": crab, "hermit_crab": hermit_crab, "scorpio": scorpio, "spider": spider, "bat": bat, "crawler": snake, "piranha": piranha,
            "slime": slime, "evil_eye": evil_eye, "demon_spawner": demon_spawner, "spawn": larva, "wraith": wraith, **{f"elemental_{kind}": _element(kind) for kind in _ELEMENTS}}

__all__ = ["BUILDERS"]
