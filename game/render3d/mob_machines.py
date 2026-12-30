"""The mine's machines: DM-100 on its long legs, DM-200 and DM-201 on tracks."""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, combine, glowing, hloft, loft, slab, spike, tube
from game.render3d.geometry import Color, Mesh, mix, shade
from game.render3d.mob_rig import Puppet

IRON, SOOT, BRASS, LAMP = (92, 94, 100), (38, 38, 44), (170, 134, 74), (255, 226, 60)


def _rivets(p: Puppet, bone: str, spots, color: Color, size=.013) -> None:
    if p.fine:
        for spot in spots:
            p.put(bone, ball(spot, size, color, segments=5, rings=3))


def dm100(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """One great lamp for an eye in a hooded pod, slung between four long legs."""
    p = Puppet("machine", ("stomp", "ram"), "wreck", ranged=("spark",), quality=q)
    hood = mix(color, (206, 204, 194), .55)
    n = p.sides(12, 7)
    p.bone("body", "root", (0, 0, .62)).bone("lids", "body", (0, .20, .80)).bone("coil", "body", (0, -.10, 1.02))
    # Black works under a pale hood that is open in front.
    p.put("body", loft([(.44, .070, .070), (.50, .150, .140), (.60, .190, .180), (.72, .200, .190)], SOOT, sides=n, tones=(.8, 1.1, 1.3)),
          ball((0, 0, .43), .060, IRON, segments=p.sides(8, 5), rings=4),
          loft([(.66, .235, .215, 0, -.010), (.78, .245, .225, 0, -.010), (.92, .225, .205, 0, -.015), (1.02, .165, .150, 0, -.025), (1.07, .070, .070, 0, -.035)], hood, sides=n,
               tones=(.92, 1.0, 1.08, 1.16)),
          loft([(.635, .250, .230, 0, -.010), (.675, .252, .232, 0, -.010)], shade(hood, .66), sides=n))
    # The lamp: brass ring, black well, yellow light.
    p.put("body", hloft([(.150, .150, .150, 0, .80), (.232, .142, .142, 0, .80), (.262, .124, .124, 0, .80)], BRASS, sides=n, tones=(.8, 1.1)),
          hloft([(.240, .110, .110, 0, .80), (.268, .106, .106, 0, .80)], SOOT, sides=n),
          glowing(ball((0, .240, .80), .092, LAMP, ry=.060, segments=p.sides(10, 6), rings=5), .95),
          glowing(ball((-.030, .288, .832), .024, (255, 255, 224), ry=.012, segments=5, rings=3), 1.0))
    p.put("lids", hloft([(.180, .160, .050, 0, .925), (.300, .126, .030, 0, .905)], shade(hood, .80), sides=p.sides(8, 5)))
    # A spark gap on top.
    for side in (-1, 1):
        p.put("coil", tube([(side * .050, -.040, 1.04), (side * .066, -.040, 1.15), (side * .036, -.040, 1.20)], [.013, .012, .007], BRASS, sides=p.sides(6, 4)))
    p.put("coil", glowing(ball((0, -.040, 1.205), .024, (150, 214, 255), segments=6, rings=4), .9))
    _rivets(p, "body", [(math.cos(a) * .246, math.sin(a) * .226 - .010, .70) for a in (math.tau * i / 10 + 2.2 for i in range(7))], IRON)
    # Long legs: up to a high knee, then down to a double claw.
    for i, y in enumerate((.100, -.130)):
        for mark, side in (("L", -1), ("R", 1)):
            leg, shin = f"leg{i}{mark}", f"shin{i}{mark}"
            fan = .16 if i == 0 else -.17
            hip, knee, foot = (side * .180, y, .600), (side * .360, y + fan * .5, .720), (side * .500, y + fan * 1.25, .030)
            p.bone(leg, "body", hip).bone(shin, leg, knee)
            p.put(leg, ball(hip, .050, IRON, segments=p.sides(7, 5), rings=4), tube([hip, knee], [.032, .028], SOOT, sides=p.sides(7, 4), tones=(1.2,)))
            mid = tuple(a + (b - a) * .52 for a, b in zip(knee, foot))
            p.put(shin, ball(knee, .046, hood, segments=p.sides(8, 5), rings=4), tube([knee, mid], [.040, .046], hood, sides=p.sides(7, 4)), tube([mid, foot], [.030, .017], SOOT, sides=p.sides(6, 4), tones=(1.3,)),
                  spike((foot[0], foot[1], .060), (foot[0] + side * .055, foot[1] + .040, .0), .020, IRON, sides=4), spike((foot[0], foot[1], .060), (foot[0] + side * .040, foot[1] - .055, .0), .020, IRON, sides=4))
    return p.mesh()


def _tank(p: Puppet, hull: Color, eyes: Color, trim: Color, tall: float) -> None:
    n = p.sides(12, 7)
    dark = shade(hull, .55)
    p.bone("body", "root", (0, 0, .24)).bone("jaw", "body", (0, .30, .40))
    p.bone("armR", "body", (.345, .040, .50)).bone("fistR", "armR", (.385, .300, .44))
    p.bone("armL", "body", (-.345, .040, .50)).bone("fistL", "armL", (-.385, .300, .44))
    # Tracks: a closed belt, road wheels that turn, a skirt plate.
    for mark, side in (("L", -1), ("R", 1)):
        x = side * .255
        belt = [(-.40, .115), (-.33, .205), (.33, .205), (.40, .115), (.31, .012), (-.31, .012)]
        for (y0, z0), (y1, z1) in zip(belt, belt[1:] + belt[:1]):
            p.put("root", tube([(x, y0, z0 + .004), (x, y1, z1 + .004)], .030, SOOT, sides=4, flat=2.6))
        count = 14 if p.fine else 6
        for i in range(count):                  # cleats
            y = -.33 + .66 * i / (count - 1)
            p.put("root", slab((x, y, .012), .176, .026, .024, IRON))
        for i, y in enumerate((-.245, -.082, .082, .245)):
            bone = f"wheel{i}{mark}"
            p.bone(bone, "root", (x, y, .110))
            p.put(bone, tube([(x - .062, y, .110), (x + .062, y, .110)], .074, IRON, sides=p.sides(8, 5)), tube([(x + side * .060, y, .110), (x + side * .074, y, .110)], .032, trim, sides=5),
                  slab((x + side * .066, y, .110), .012, .124, .018, shade(IRON, .6)))
        p.put("root", slab((x, -.010, .232), .205, .720, .034, dark))
    p.put("root", slab((0, 0, .130), .340, .600, .150, SOOT))
    # A great dome of plates, bright above and worn below.
    h = tall
    p.put("body", loft([(.215, .330, .345), (.300, .375, .385), (.300 + .30 * h, .372, .380), (.300 + .52 * h, .310, .318, 0, -.012), (.300 + .68 * h, .205, .210, 0, -.026), (.300 + .75 * h, .080, .085, 0, -.034)], hull,
                        sides=n, tones=(.70, .92, 1.0, 1.08, 1.15)),
          loft([(.292, .388, .398), (.332, .390, .400)], trim, sides=n), loft([(.292 + .30 * h, .383, .391), (.324 + .30 * h, .376, .384)], dark, sides=n))
    # Two slit eyes under a brow, a grille below.
    z = .300 + .43 * h
    p.put("body", hloft([(.215, .205, .062, 0, z), (.352, .178, .052, 0, z)], SOOT, sides=p.sides(8, 6)), hloft([(.215, .232, .044, 0, z + .062), (.385, .204, .024, 0, z + .052)], dark, sides=p.sides(8, 6)))
    for side in (-1, 1):
        p.put("body", glowing(combine(slab((side * .078, .352, z), .096, .024, .038, eyes)), .95))
    p.put("jaw", hloft([(.300, .150, .070, 0, .400), (.418, .128, .060, 0, .395)], trim, sides=p.sides(8, 6)))
    for i in range(4 if p.fine else 2):
        p.put("jaw", slab((0, .420, .362 + (.024 if p.fine else .05) * i), .190, .018, .011, SOOT))
    _rivets(p, "body", [(math.cos(a) * .392, math.sin(a) * .402, .312) for a in (math.tau * (i + .5) / 12 for i in range(12))], shade(trim, 1.3), .015)


def _fist(p: Puppet, mark: str, side: int, plate: Color, size: float) -> None:
    arm, fist = "arm" + mark, "fist" + mark
    shoulder, elbow = (side * .345, .040, .50), (side * .400, .180, .445)
    p.put(arm, ball(shoulder, .105 * size, shade(plate, .82), segments=p.sides(9, 6), rings=5), tube([shoulder, elbow, (side * .385, .300, .440)], [.060, .058, .066], SOOT, sides=p.sides(7, 5), tones=(1.4, 1.1)),
          tube([(side * .400, .130, .455), (side * .392, .240, .442)], .078 * size, IRON, sides=p.sides(8, 5)))
    s, c = size, (side * .382, .400, .435)
    p.put(fist, hloft([(.285, .088 * s, .088 * s, c[0], c[2]), (.330, .125 * s, .120 * s, c[0], c[2]), (.440, .132 * s, .126 * s, c[0], c[2]), (.500, .108 * s, .104 * s, c[0], c[2])], plate, sides=p.sides(9, 6), tones=(.8, 1.0, 1.1)))
    p.put(fist, tube([(side * .390, .060, .452), (side * .383, .300, .438)], .040, shade(IRON, 1.5), sides=p.sides(7, 4)))      # the piston
    for i in range(4 if p.fine else 2):         # knuckles
        z = c[2] + (.075 - .050 * i if p.fine else .05 - .10 * i) * s
        p.put(fist, tube([(c[0] - .080 * s, .500, z), (c[0] + .080 * s, .500, z)], .027 * s, shade(plate, .84 if i % 2 else 1.10), sides=p.sides(6, 4)))


def dm200(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A pale dome on tracks with two fists; gas comes out of its grille."""
    p = Puppet("machine", ("fist", "ram", "fistL"), "wreck", ranged=("vent",), quality=q)
    hull = mix(color, (214, 206, 180), .60)
    _tank(p, hull, LAMP, BRASS, .82)
    _fist(p, "R", 1, mix(hull, (128, 108, 104), .55), 1.12)
    _fist(p, "L", -1, mix(hull, (128, 108, 104), .55), .92)
    for side in (-1, 1):                        # exhausts
        p.put("body", tube([(side * .150, -.300, .560), (side * .165, -.355, .820), (side * .165, -.400, .880)], [.036, .034, .040], IRON, sides=p.sides(8, 5), tones=(1.0, .7)))
    return p.mesh()


def dm201(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """The heavier sister: dark plates, acid in the tanks and a mortar on top."""
    p = Puppet("machine", ("ram", "fistL", "fist"), "wreck", ranged=("vent",), quality=q)
    hull, acid = mix(color, (118, 112, 104), .70), (196, 226, 62)
    _tank(p, hull, (255, 120, 44), (134, 104, 58), .92)
    _fist(p, "R", 1, (104, 98, 100), 1.16)
    _fist(p, "L", -1, (104, 98, 100), 1.16)
    p.bone("coil", "body", (0, -.10, .92))
    p.put("coil", tube([(0, -.150, .900), (0, .030, 1.020)], [.105, .098], IRON, sides=p.sides(9, 6)), tube([(0, .020, 1.012), (0, .062, 1.040)], [.112, .112], BRASS, sides=p.sides(9, 6)), glowing(ball((0, .062, 1.040), .076, acid, segments=p.sides(8, 5), rings=4), .7))
    for side in (-1, 1):
        p.put("body", tube([(side * .200, -.340, .420), (side * .200, -.350, .700)], .078, shade(hull, .7), sides=p.sides(9, 6)), glowing(tube([(side * .200, -.352, .470), (side * .200, -.360, .640)], .081, acid, sides=p.sides(9, 6)), .45),
              ball((side * .200, -.350, .705), .076, BRASS, rz=.040, segments=p.sides(8, 5), rings=4))
        if p.fine:
            p.put("body", tube([(side * .200, -.340, .730), (side * .160, -.260, .850), (side * .060, -.170, .900)], .018, SOOT, sides=5))
    return p.mesh()


BUILDERS = {"dm100": dm100, "dm200": dm200, "dm201": dm201}

__all__ = ["BUILDERS"]
