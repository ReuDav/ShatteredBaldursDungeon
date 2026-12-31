"""Jointed models of everything that walks on two legs.

Rest pose: feet on z = 0, arms hanging, face towards +Y, right hand at +X.
``q`` below 1 builds the lighter copy that is drawn from further away.
"""

from __future__ import annotations

import math

from game.render3d.detail_kit import ball, combine, glowing, loft, panel, shell, slab, spike, tube
from game.render3d.geometry import Color, Mesh, mix, shade
from game.render3d.mob_rig import Puppet
from game.render3d.elite_succubus_model import build_elite_succubus
from game.render3d.succubus_model import build_succubus

STEEL, GOLD, LEATHER = (206, 212, 222), (232, 182, 58), (86, 58, 40)


# ---------------------------------------------------------------------------
# Shared anatomy
# ---------------------------------------------------------------------------
class Body:
    """Joint positions of one figure and the parts every figure shares."""

    def __init__(self, p: Puppet, *, hip=.44, chest=.56, neck=.82, shoulder=(.185, .765), elbow=.585,
                 wrist=.41, legs=.085, knee=.245, ankle=.06) -> None:
        self.p, self.hip, self.neck, self.wrist, self.knee, self.ankle = p, hip, neck, wrist, knee, ankle
        self.sx, self.sz, self.elbow, self.legs = shoulder[0], shoulder[1], elbow, legs
        p.bone("hips", "root", (0, 0, hip)).bone("chest", "hips", (0, 0, chest))
        p.bone("head", "chest", (0, -.01, neck))
        for mark, side in (("L", -1), ("R", 1)):
            p.bone("arm" + mark, "chest", (side * self.sx, 0, self.sz))
            p.bone("fore" + mark, "arm" + mark, (side * (self.sx + .022), 0, elbow))
            p.bone("leg" + mark, "hips", (side * legs, 0, hip))
            p.bone("shin" + mark, "leg" + mark, (side * (legs + .008), .01, knee))
        p.bone("weapon", "foreR", (self.sx + .026, .02, wrist - .035))

    def arms(self, upper: Color, lower: Color, hand: Color, radii=(.062, .052, .040), claws=None,
             bulk=1.0) -> None:
        p, a, b, c = self.p, *radii
        for mark, side in (("L", -1), ("R", 1)):
            x, e = side * self.sx, side * (self.sx + .022)
            w = side * (self.sx + .026)
            p.put("arm" + mark, ball((x, 0, self.sz), a * 1.18 * bulk, upper, segments=p.sides(7), rings=4),
                  tube([(x, 0, self.sz), ((x + e) / 2, -.004, (self.sz + self.elbow) / 2), (e, 0, self.elbow - .01)],
                       [a, a * 1.02 * bulk, b], upper, sides=p.sides(7)))
            p.put("fore" + mark, ball((e, 0, self.elbow), b * 1.02, lower, segments=p.sides(6), rings=3),
                  tube([(e, 0, self.elbow), (w, .008, (self.elbow * .55 + self.wrist * .45)), (w, .014, self.wrist)],
                       [b, b * 1.05 * bulk, c], lower, sides=p.sides(7)))
            self.fist(mark, side, w, hand, c, claws)

    def fist(self, mark, side, x, color, size, claws=None) -> None:
        p, z = self.p, self.wrist
        palm = ball((x, .02, z - .035), size * 1.12, color, ry=size * 1.05, rz=size * 1.18, segments=p.sides(6),
                    rings=3)
        p.put("fore" + mark, palm)
        if claws:
            for i in range(3):
                dx = (i - 1) * size * .55
                p.put("fore" + mark, spike((x + dx, .035, z - .065), (x + dx * 1.3, .062, z - .145), size * .26,
                                           claws, sides=3))
        elif p.fine:
            p.put("fore" + mark, ball((x - side * size * .75, .045, z - .028), size * .42, shade(color, .94),
                                      segments=4, rings=2))

    def lower(self, thigh: Color, shin: Color, foot: Color, radii=(.078, .062, .046), foot_size=(.090, .165, .070),
              baggy=1.0, toes=None) -> None:
        p, a, b, c = self.p, *radii
        w, l, h = foot_size
        for mark, side in (("L", -1), ("R", 1)):
            x, k = side * self.legs, side * (self.legs + .008)
            p.put("leg" + mark, tube([(x, 0, self.hip + .02), (k, .008, (self.hip + self.knee) / 2), (k, .012, self.knee)],
                                     [a, a * baggy, b * baggy], thigh, sides=p.sides(7)))
            p.put("shin" + mark, ball((k, .012, self.knee), b * baggy, thigh, segments=p.sides(6), rings=3),
                  tube([(k, .012, self.knee), (k, -.004, self.knee * .6), (k, -.004, self.ankle)],
                       [b * baggy, b * .98, c], shin, sides=p.sides(7)),
                  loft([(.0, w * .54, l * .50, k, l * .20), (h * .45, w * .56, l * .52, k, l * .20),
                        (h * .95, w * .44, l * .34, k, l * .06), (h * 1.25, c * 1.02, c * 1.1, k, -.004)], foot,
                       sides=p.sides(8, 5), tones=(.82, 1.0, 1.06)))
            if toes:
                for i in (-1, 1):
                    p.put("shin" + mark, spike((k + i * w * .28, l * .62, h * .3), (k + i * w * .34, l * .62 + .045, .01),
                                               .013, toes, sides=3))

    def torso(self, sections, color: Color, tones=None, sides=10) -> None:
        self.p.put("chest", loft(sections, color, sides=self.p.sides(sides), tones=tones))


def face(p: Puppet, z: float, r: float, skin: Color, *, y=.0, eyes=(26, 20, 18), white=(238, 234, 222), glow=0.0,
         brow: Color | None = None, nose=1.0, wide=1.0, bone="head", jaw=True, mouth: Color | None = None,
         squint=1.0) -> None:
    """A round head with clear eyes, brow and nose; readable from far away."""
    p.put(bone, loft([(z - r * .98, r * .42 * wide, r * .46, 0, y + r * .12), (z - r * .66, r * .80 * wide, r * .80, 0, y + r * .06),
                      (z - r * .10, r * 1.0 * wide, r * .96, 0, y), (z + r * .42, r * .96 * wide, r * .94, 0, y - r * .02),
                      (z + r * .82, r * .66 * wide, r * .68, 0, y - r * .05), (z + r * 1.02, r * .22, r * .24, 0, y - r * .06)],
                     skin, sides=p.sides(9, 6), tones=(.88, .97, 1.02, 1.05, 1.08)))
    front = y + r * .90
    for side in (-1, 1):
        x = side * r * .40 * wide
        if white:
            p.put(bone, slab((x, front, z + r * .06), r * .34, r * .16, r * .30 * squint, white))
        pupil = slab((x + side * -r * .03, front + r * .07, z + r * .05), r * .18, r * .10, r * .22 * squint, eyes)
        p.put(bone, glowing(pupil, glow) if glow else pupil)
        if brow and p.fine:
            p.put(bone, slab((x, front + r * .03, z + r * .30), r * .46, r * .20, r * .13, brow, yaw=side * -.12,
                             pitch=0))
    if nose:
        p.put(bone, spike((0, front - r * .06, z + r * .02), (0, front + r * .34 * nose, z - r * .24), r * .17 * nose,
                          shade(skin, 1.04), sides=4))
    if mouth:
        p.put(bone, slab((0, front - r * .02, z - r * .46), r * .52 * wide, r * .14, r * .10, mouth))


def blade(p: Puppet, bone: str, grip, length: float, width: float, *, steel=STEEL, guard=GOLD, wrap=LEATHER,
          thick=.018, hilt=.075, cross=.075) -> None:
    """A straight sword along +Y: fullered, with a long tapering point."""
    x, y, z = grip
    p.put(bone, tube([(x, y - hilt, z), (x, y + .035, z)], .014, wrap, sides=p.sides(6, 4)),
          ball((x, y - hilt - .012, z), .024, guard, segments=p.sides(6, 4), rings=3),
          slab((x, y + .045, z), .030, .026, cross * 2, guard))
    a, b, tip = y + .055, y + .055 + length * .80, y + .055 + length
    half, t = width / 2, thick / 2
    light, dark = shade(steel, 1.12), shade(steel, .80)
    # Diamond section: two bright and two dark faces meet on the ridge.
    ring = lambda yy, h, tt: [(x - tt, yy, z), (x, yy, z + h), (x + tt, yy, z), (x, yy, z - h)]
    rows = [ring(a, half, t), ring(b, half * .86, t * .9)]
    for i, tone in ((0, light), (1, dark), (2, dark), (3, light)):
        j = (i + 1) % 4
        p.put(bone, panel_one([rows[0][i], rows[0][j], rows[1][j], rows[1][i]], tone),
              panel_one([rows[1][i], rows[1][j], (x, tip, z)], shade(tone, 1.05)))


def panel_one(points, color: Color) -> Mesh:
    """One face, both ways round (a thin blade seen from any side)."""
    return panel(points, color)


# ---------------------------------------------------------------------------
# The Dwarf King
# ---------------------------------------------------------------------------
def dwarf_king(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Crown, great white beard, bare arms, red breeches and the long sword."""
    p = Puppet("man", ("slash", "chop", "stab", "kick"), "petrify", ranged=("summon",), quality=q, weapon=True, pace=.8,
               stance=dict(armR=(26, -10, 0), foreR=(26, 0, 0), weapon=(-34, 0, -8), armL=(10, 12, 0), foreL=(34, 0, 0),
                           legL=(8, 0, 6), legR=(-8, 0, -6)))
    skin, dark = (150, 92, 62), (112, 66, 46)
    beard, beard_dark = (240, 238, 230), (206, 204, 200)
    red, wine, gold = (176, 26, 26), (118, 16, 24), GOLD
    b = Body(p, hip=.40, chest=.50, neck=.80, shoulder=(.235, .735), elbow=.545, wrist=.365, legs=.105, knee=.22)
    p.bone("jaw", "head", (0, .05, .80)).bone("cape", "chest", (0, -.12, .76))
    # Breeches, boots and the golden belt.
    b.lower(red, (74, 44, 34), (58, 36, 30), radii=(.108, .092, .060), foot_size=(.125, .205, .085), baggy=1.10)
    p.put("hips", loft([(.33, .165, .125, 0, 0), (.42, .205, .150, 0, 0), (.50, .200, .148, 0, 0)], red,
                       sides=p.sides(10), tones=(.86, 1.0)),
          loft([(.475, .212, .158, 0, 0), (.535, .214, .160, 0, 0)], gold, sides=p.sides(10), tones=(1.0,)),
          slab((0, .165, .505), .105, .030, .092, shade(gold, 1.12), bevel=.02),
          ball((0, .186, .505), .026, (214, 44, 52), segments=6, rings=3))
    # A broad bare trunk, heavier in the shoulders.
    b.torso([(.52, .195, .145, 0, 0), (.60, .205, .152, 0, .004), (.70, .232, .150, 0, .002), (.765, .215, .128, 0, -.006),
             (.815, .120, .092, 0, -.012)], skin, tones=(.92, 1.0, 1.05, 1.02))
    b.arms(skin, skin, skin, radii=(.082, .068, .052), bulk=1.10)
    for mark, side in (("L", -1), ("R", 1)):
        x = side * (b.sx + .026)
        p.put("fore" + mark, tube([(x, .010, .475), (x, .013, .385)], [.074, .062], gold, sides=p.sides(8, 5)),
              tube([(x, .010, .492), (x, .010, .474)], .080, shade(gold, .78), sides=p.sides(8, 5)))
        # Layered golden shoulder plates over a wine-red strap.
        for i, (r, z) in enumerate(((.118, .765), (.098, .715))):
            p.put("arm" + mark, loft([(z - .030, r, r * .92, side * (b.sx + .012), 0), (z + .012, r * .92, r * .86, side * (b.sx + .008), 0),
                                      (z + .046, r * .50, r * .50, side * (b.sx - .010), 0)], shade(gold, 1.0 - .16 * i),
                                     sides=p.sides(8, 5), tones=(.86, 1.05), cap_bottom=False))
        if p.fine:
            p.put("arm" + mark, ball((side * (b.sx + .075), .070, .765), .022, (214, 44, 52), segments=5, rings=3))
    # Fur collar and the cape.
    p.put("chest", loft([(.770, .195, .150, 0, -.016), (.800, .212, .164, 0, -.018), (.838, .150, .118, 0, -.018)], beard,
                        sides=p.sides(12, 7), tones=(.86, 1.04)))
    if p.fine:
        for i in range(9):
            a = math.pi * (1.06 + i * .11)
            p.put("chest", ball((math.cos(a) * .205, math.sin(a) * .158 - .018, .800), .012, (44, 38, 40), segments=4, rings=2))
    n = 6 if p.fine else 4
    rows = []
    for z, w, y in ((.80, .165, -.125), (.60, .205, -.185), (.36, .235, -.215), (.12, .262, -.235)):
        rows.append([(w * (2 * i / n - 1), y + .030 * math.cos((2 * i / n - 1) * 1.5) * -1 + .014 * (-1) ** i,
                      z + (.020 * (i % 2) if z < .2 else 0)) for i in range(n + 1)])
    for r in range(3):
        for i in range(n):
            quad = [rows[r + 1][i], rows[r][i], rows[r][i + 1], rows[r + 1][i + 1]]
            p.put("cape", panel(list(reversed(quad)), shade(wine, (1.0, 1.16)[i % 2] * (1.06, 1.0, .92)[r])))
    for i in range(n):
        p.put("cape", panel([rows[3][i + 1], rows[3][i], tuple(v + d for v, d in zip(rows[3][i], (0, -.004, -.035))),
                             tuple(v + d for v, d in zip(rows[3][i + 1], (0, -.004, -.035)))], gold))
    # Head: heavy brows, broad nose, a beard down to the belt, the crown.
    z, r = .925, .118
    face(p, z, r, skin, eyes=(30, 20, 16), brow=beard, nose=1.25, wide=1.06, squint=.85)
    p.put("jaw", loft([(.545, .030, .022, 0, .172), (.600, .078, .046, 0, .168), (.690, .118, .070, 0, .140),
                       (.790, .134, .092, 0, .080), (.872, .126, .104, 0, .034)], beard, sides=p.sides(9, 6),
                      tones=(.86, .94, 1.0, 1.02)))
    for side in (-1, 1):
        p.put("jaw", tube([(side * .012, .150, .886), (side * .075, .148, .862), (side * .128, .120, .800), (side * .138, .110, .752)],
                          [.026, .030, .022, .008], beard, sides=p.sides(5, 4)))
        if p.fine:
            p.put("jaw", tube([(side * .050, .190, .720), (side * .046, .206, .640), (side * .030, .200, .575)],
                              [.026, .022, .008], beard_dark, sides=4))
            p.put("jaw", tube([(side * .050, .200, .672), (side * .049, .205, .650)], .028, gold, sides=6))
        # Hair over the ears and the ears themselves.
        p.put("head", loft([(z - .100, .030, .070, side * .116, -.030), (z + .010, .036, .078, side * .114, -.026),
                            (z + .070, .024, .062, side * .100, -.030)], beard_dark, sides=p.sides(6, 4)))
    p.put("head", loft([(z - .090, .110, .050, 0, -.090), (z + .020, .118, .052, 0, -.082), (z + .080, .090, .040, 0, -.070)],
                       beard_dark, sides=p.sides(8, 5)),
          slab((0, .118, z - .070), .050, .018, .014, (96, 34, 34)))
    base = z + .066
    p.put("head", loft([(base, .118, .112, 0, -.006), (base + .050, .124, .118, 0, -.006)], gold, sides=p.sides(12, 8),
                       tones=(1.0,)),
          loft([(base + .034, .112, .106, 0, -.006), (base + .078, .060, .058, 0, -.006)], wine, sides=p.sides(8, 6),
               tones=(1.1,)))
    for i in range(7):
        a = math.pi / 2 + math.tau * i / 7
        x, y = math.cos(a) * .118, math.sin(a) * .112 - .006
        tall = .118 if i == 0 else .092
        p.put("head", spike((x, y, base + .044), (x * 1.12, y * 1.12, base + .044 + tall), .030, shade(gold, 1.08), sides=4),
              ball((x * 1.12, y * 1.12, base + .050 + tall), .014, (250, 232, 170), segments=4, rings=2))
        if i in (0, 2, 5) or p.fine:
            p.put("head", ball((x * 1.05, y * 1.05, base + .024), .016, (214, 44, 52) if i % 2 == 0 else (66, 128, 214),
                               segments=5, rings=3))
    blade(p, "weapon", (b.sx + .026, .02, b.wrist - .035), .64, .092, thick=.026, hilt=.095, cross=.088, wrap=(120, 26, 30))
    if p.fine:
        p.put("weapon", ball((b.sx + .026 + .018, .068, b.wrist - .035), .014, (66, 128, 214), segments=5, rings=3),
              ball((b.sx + .026 - .018, .068, b.wrist - .035), .014, (66, 128, 214), segments=5, rings=3))
    return p.mesh()


# ---------------------------------------------------------------------------
# The dead: ghoul, zombie, skeleton
# ---------------------------------------------------------------------------
_HUNCH = dict(chest=(-24, 0, 0), head=(20, 0, 0), armL=(34, 6, 0), foreL=(18, 0, 0), armR=(34, -6, 0), foreR=(18, 0, 0),
              legL=(10, 0, 4), shinL=(-16, 0, 0), legR=(4, 0, -4), shinR=(-14, 0, 0), root=(0, 0, 0, 0, 0, -.015))


def ghoul(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Bald, bone-white and stooped, with a black maw and long blue hands."""
    p = Puppet("man", ("claw", "bite", "clawL"), "crumple", quality=q, stance=_HUNCH, stride=1.1)
    skin = mix((206, 214, 214), color, .16)
    dark, blue, rags = shade(skin, .66), mix((112, 134, 150), color, .14), (104, 64, 34)
    b = Body(p, hip=.43, chest=.54, neck=.80, shoulder=(.185, .745), elbow=.545, wrist=.335, legs=.082, knee=.235)
    p.bone("jaw", "head", (0, .03, .855))
    b.lower(rags, skin, blue, radii=(.076, .058, .040), foot_size=(.085, .160, .055), baggy=1.05, toes=dark)
    for mark, side in (("L", -1), ("R", 1)):
        x = side * .092
        for i in range(p.sides(6, 4)):
            a = math.tau * i / p.sides(6, 4)
            p.put("leg" + mark, spike((x + math.cos(a) * .058, .012 + math.sin(a) * .058, .255),
                                      (x + math.cos(a) * .066, .014 + math.sin(a) * .066, .175 + .03 * (i % 2)), .030,
                                      shade(rags, .82 + .16 * (i % 2)), sides=3))
    p.put("hips", loft([(.37, .135, .100, 0, 0), (.46, .150, .110, 0, 0), (.505, .140, .102, 0, 0)], rags,
                       sides=p.sides(9, 6), tones=(.86, 1.05)),
          loft([(.482, .148, .110, 0, 0), (.512, .146, .108, 0, 0)], (58, 38, 26), sides=p.sides(9, 6)))
    b.torso([(.50, .118, .086, 0, 0), (.585, .108, .078, 0, -.004), (.665, .158, .112, 0, -.004), (.745, .176, .108, 0, -.018),
             (.800, .082, .066, 0, -.014)], skin, tones=(.80, .92, 1.0, 1.03), sides=10)
    if p.fine:
        for i in range(3):
            for side in (-1, 1):
                p.put("chest", tube([(side * .030, .104, .690 - i * .040), (side * .096, .086, .700 - i * .042),
                                     (side * .134, .030, .712 - i * .042)], [.007, .010, .006], dark, sides=3))
        for i in range(5):
            p.put("chest", spike((0, -.108 - .010 * math.sin(i), .580 + i * .042), (0, -.140, .592 + i * .042), .016, dark, sides=4))
    b.arms(skin, skin, blue, radii=(.052, .044, .036), claws=(60, 66, 76))
    z, r = .905, .116
    face(p, z, r, skin, eyes=(12, 10, 12), white=(26, 24, 28), brow=shade(skin, .82), nose=0, wide=.98)
    if p.fine:
        for side in (-1, 1):
            p.put("head", glowing(slab((side * .047, .116, z + .008), .014, .010, .014, (236, 240, 226)), .9))
    p.put("head", slab((0, .104, z - .018), .026, .018, .030, (70, 74, 80)))
    # The hanging black jaw with two rows of teeth.
    p.put("jaw", loft([(.768, .050, .040, 0, .058), (.812, .078, .070, 0, .036), (.850, .082, .080, 0, .022)], (54, 52, 58),
                      sides=p.sides(8, 5), tones=(.8, 1.0)))
    for i in range(5 if p.fine else 3):
        x = (i - (2 if p.fine else 1)) * (.022 if p.fine else .036)
        p.put("jaw", spike((x, .100 - abs(x) * .4, .842), (x, .104 - abs(x) * .4, .870), .009, (236, 232, 210), sides=3))
        p.put("head", spike((x, .104 - abs(x) * .4, .862), (x, .106 - abs(x) * .4, .834), .009, (236, 232, 210), sides=3))
    for side in (-1, 1):
        p.put("head", ball((side * .114, -.004, z - .01), .024, dark, ry=.030, rz=.038, segments=5, rings=3))
    return p.mesh()


def zombie(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A rotting prisoner: striped rags, a broken shackle, one arm of bare bone."""
    p = Puppet("man", ("bite", "claw", "slam"), "topple", quality=q, pace=.55, stride=.8,
               stance=dict(chest=(-10, 0, 8), head=(6, 12, 0), armL=(74, 0, 0), foreL=(8, 0, 0), armR=(58, 0, 0), foreR=(14, 0, 0)))
    skin, rag, bone = mix(color, (120, 146, 98), .5), (150, 146, 128), (222, 214, 190)
    b = Body(p, hip=.44, chest=.55, neck=.81, shoulder=(.180, .755), elbow=.575, wrist=.40)
    p.bone("jaw", "head", (0, .03, .865))
    b.lower(rag, skin, shade(skin, .8), radii=(.082, .068, .046), foot_size=(.09, .16, .055))
    p.put("hips", loft([(.38, .140, .104, 0, 0), (.50, .150, .110, 0, 0)], rag, sides=p.sides(9, 6)))
    b.torso([(.48, .146, .106, 0, 0), (.555, .140, .102, 0, 0), (.62, .150, .106, 0, 0), (.69, .164, .108, 0, 0), (.76, .160, .100, 0, -.008),
             (.81, .076, .062, 0, -.01)], rag, tones=(.62, 1.05, .62, 1.05, .62))
    b.arms(rag, skin, skin, radii=(.056, .046, .038), claws=shade(skin, .5))
    p.put("foreL", tube([(-.206, .012, .455), (-.206, .014, .425)], .060, (96, 98, 106), sides=p.sides(8, 5)))
    if p.fine:
        for i in range(3):
            p.put("foreL", ball((-.206, -.030, .400 - i * .036), .015, (120, 122, 130), segments=4, rings=2))
        p.put("chest", slab((.070, .104, .640), .052, .018, .070, (150, 48, 44)), slab((.070, .112, .648), .040, .010, .010, bone),
              slab((.070, .112, .626), .040, .010, .010, bone))
    z, r = .915, .112
    face(p, z, r, skin, eyes=(24, 26, 18), white=(222, 214, 120), brow=shade(skin, .72), nose=.6)
    p.put("jaw", loft([(.790, .052, .044, 0, .046), (.838, .082, .070, 0, .032)], shade(skin, .84), sides=p.sides(7, 5)),
          slab((0, .092, .846), .078, .040, .016, (84, 26, 28)))
    p.put("head", loft([(z + .036, .122, .118, 0, -.024), (z + .124, .070, .070, 0, -.022)], (62, 54, 44), sides=p.sides(7, 5), jag=.02))
    return p.mesh()


def skeleton(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A big skull on thin bones, as in the prison of old."""
    p = Puppet("man", ("hook", "claw", "hookL", "kick"), "bones", quality=q,
               stance=dict(chest=(-8, 0, 0), head=(4, 0, 0), armL=(16, 10, 0), foreL=(36, 0, 0), armR=(24, -10, 0), foreR=(42, 0, 0),
                           legL=(12, 0, 0), shinL=(-20, 0, 0), legR=(-4, 0, 0), shinR=(-8, 0, 0)))
    bone = mix(color, (236, 232, 216), .55)
    joint, dark = shade(bone, .86), (26, 22, 26)
    b = Body(p, hip=.44, chest=.52, neck=.79, shoulder=(.165, .745), elbow=.565, wrist=.40, legs=.070, knee=.245)
    p.bone("jaw", "head", (0, .02, .855))
    for mark, side in (("L", -1), ("R", 1)):
        x, k = side * .070, side * .078
        n = p.sides(5, 4)
        p.put("leg" + mark, tube([(x, 0, .44), (k, .006, .35), (k, .010, .255)], [.026, .017, .026], bone, sides=n))
        p.put("shin" + mark, ball((k, .012, .245), .030, joint, segments=p.sides(6, 4), rings=3),
              tube([(k, .008, .235), (k, -.002, .14), (k, -.004, .045)], [.024, .015, .021], bone, sides=n),
              loft([(0, .034, .066, k, .034), (.030, .028, .050, k, .022), (.046, .020, .022, k, 0)], joint, sides=p.sides(6, 4)))
        s, e, w = side * .165, side * .187, side * .191
        p.put("arm" + mark, ball((s, 0, .745), .034, joint, segments=p.sides(6, 4), rings=3),
              tube([(s, 0, .745), (e, 0, .655), (e, 0, .565)], [.024, .016, .023], bone, sides=n))
        p.put("fore" + mark, ball((e, 0, .565), .026, joint, segments=p.sides(5, 4), rings=3),
              tube([(e + side * .008, 0, .560), (w + side * .008, .010, .405)], [.013, .011], bone, sides=n - 1),
              tube([(e - side * .009, 0, .560), (w - side * .007, .010, .405)], [.012, .010], joint, sides=n - 1),
              ball((w, .016, .385), .028, joint, segments=p.sides(5, 4), rings=3))
        for i in range(4 if p.fine else 2):
            dx = (i - (1.5 if p.fine else .5)) * (.013 if p.fine else .026)
            p.put("fore" + mark, tube([(w + dx, .022, .372), (w + dx * 1.3, .038, .338), (w + dx * 1.2, .054, .312)],
                                      [.0075, .0065, .003], bone, sides=3))
    p.put("hips", loft([(.395, .050, .046, 0, 0), (.435, .098, .066, 0, 0), (.480, .108, .062, 0, -.004)], joint, sides=p.sides(8, 5),
                       tones=(.8, 1.0)), tube([(0, -.010, .47), (0, -.012, .53)], .024, bone, sides=5))
    p.put("chest", tube([(0, -.030, .52), (0, -.048, .64), (0, -.036, .80)], [.022, .026, .020], bone, sides=p.sides(5, 4)),
          tube([(0, -.036, .79), (0, -.014, .87)], [.021, .023], joint, sides=p.sides(5, 4)),
          slab((0, .080, .675), .034, .018, .130, joint),
          tube([(-.165, 0, .752), (0, .050, .766), (.165, 0, .752)], [.014, .017, .014], bone, sides=4))
    for i in range(4 if p.fine else 3):
        zz, wide = .742 - i * (.048 if p.fine else .064), .136 - .010 * i
        for side in (-1, 1):
            p.put("chest", tube([(side * .016, -.050, zz + .012), (side * wide * .92, -.026, zz + .004), (side * wide, .034, zz - .010),
                                 (side * .020, .084, zz - .018)], [.013, .014, .013, .010], bone, sides=3))
    # The skull: deep sockets, a nose hole, teeth and a jaw of its own.
    z, r = .925, .134
    p.put("head", loft([(z - .080, .058, .062, 0, .026), (z - .046, .092, .098, 0, .012), (z + .010, .128, .128, 0, -.004), (z + .066, .124, .126, 0, -.012),
                        (z + .110, .086, .090, 0, -.016), (z + .128, .034, .036, 0, -.016)], bone, sides=p.sides(10, 7),
                       tones=(.84, .96, 1.02, 1.05, 1.08)))
    for side in (-1, 1):
        p.put("head", loft([(z - .034, .020, .014, side * .049, .112), (z - .006, .034, .020, side * .051, .112),
                            (z + .030, .028, .016, side * .050, .110)], dark, sides=p.sides(6, 5)),
              glowing(ball((side * .050, .130, z), .009, (236, 88, 60), segments=4, rings=2), .9))
        p.put("head", slab((side * .080, .082, z - .040), .036, .044, .022, joint))
    p.put("head", spike((0, .118, z - .050), (0, .128, z - .018), .014, dark, sides=3),
          slab((0, .092, z - .072), .092, .034, .022, shade(bone, 1.05)))
    p.put("jaw", loft([(z - .134, .046, .036, 0, .050), (z - .110, .066, .056, 0, .040), (z - .092, .070, .060, 0, .034)], joint, sides=p.sides(8, 5),
                      tones=(.86, 1.0)))
    for i in range(5 if p.fine else 0):
        p.put("jaw", slab(((i - 2) * .017, .094 - abs(i - 2) * .006, z - .086), .005, .010, .020, dark))
    return p.mesh()


def goblin(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A small raider with bat ears and a notched knife."""
    p = Puppet("man", ("stab", "slash", "bite"), "thrown", quality=q, weapon=True, pace=1.2,
               stance=dict(chest=(-16, 0, -8), head=(12, 0, 6), armL=(26, 12, 0), foreL=(50, 0, 0), armR=(20, -10, 0), foreR=(62, 0, 0), weapon=(-30, 0, 0),
                           legL=(16, 0, 0), shinL=(-26, 0, 0), shinR=(-20, 0, 0)))
    skin, hide = mix(color, (112, 150, 62), .5), (96, 66, 44)
    b = Body(p, hip=.36, chest=.45, neck=.68, shoulder=(.150, .620), elbow=.465, wrist=.320, legs=.072, knee=.20)
    p.bone("jaw", "head", (0, .03, .74))
    b.lower(hide, skin, shade(skin, .72), radii=(.066, .050, .036), foot_size=(.080, .155, .050), toes=(230, 222, 196))
    b.torso([(.40, .118, .092, 0, 0), (.50, .126, .098, 0, 0), (.60, .146, .096, 0, 0), (.655, .100, .072, 0, -.006)], hide, tones=(.84, 1.0, 1.1))
    p.put("hips", loft([(.31, .118, .092, 0, 0), (.42, .124, .096, 0, 0)], shade(hide, .8), sides=p.sides(8, 5), jag=.03))
    b.arms(skin, skin, skin, radii=(.046, .040, .032))
    z, r = .785, .116
    face(p, z, r, skin, eyes=(30, 20, 12), white=(250, 224, 90), nose=1.9, brow=shade(skin, .7), wide=1.05)
    p.put("jaw", slab((0, .096, z - .058), .084, .020, .014, (70, 26, 24)), spike((.026, .104, z - .056), (.028, .110, z - .024), .010, (240, 234, 210), sides=3))
    for side in (-1, 1):
        p.put("head", spike((side * .104, -.004, z + .010), (side * .260, -.050, z + .070), .046, shade(skin, .94), sides=4))
    blade(p, "weapon", (b.sx + .026, .02, b.wrist - .035), .26, .054, thick=.016, hilt=.045, cross=.026, guard=(110, 96, 90))
    return p.mesh()


# ---------------------------------------------------------------------------
# The dwarven city: monks, warlock, guard
# ---------------------------------------------------------------------------
_FIGHTER = dict(chest=(-8, 0, -16), head=(4, 0, 14), armL=(48, 4, 12), foreL=(88, 0, 0), armR=(36, -4, -12), foreR=(98, 0, 0),
                legL=(22, 0, 8), shinL=(-30, 0, 0), legR=(-14, 0, -10), shinR=(-22, 0, 0), root=(0, 0, 0, 0, 0, -.03))


def _monk(p: Puppet, skin: Color, cloth: Color, hair: Color | None) -> Mesh:
    wrap, black = shade(cloth, 1.12), (28, 24, 28)
    b = Body(p, hip=.43, chest=.54, neck=.81, shoulder=(.195, .755), elbow=.575, wrist=.405, legs=.090, knee=.235)
    b.lower(cloth, cloth, shade(skin, .74), radii=(.096, .088, .054), foot_size=(.090, .150, .050), baggy=1.10)
    for mark, side in (("L", -1), ("R", 1)):
        p.put("shin" + mark, tube([(side * .098, -.002, .118), (side * .098, -.004, .068)], [.060, .056], (240, 232, 214), sides=p.sides(7, 5)))
    p.put("hips", loft([(.37, .150, .112, 0, 0), (.46, .168, .122, 0, 0), (.51, .156, .114, 0, 0)], cloth, sides=p.sides(10, 6), tones=(.88, 1.04)),
          loft([(.485, .164, .121, 0, 0), (.535, .158, .116, 0, 0)], black, sides=p.sides(10, 6)))
    # The belt's loose ends swing with the hips.
    p.put("hips", panel([(-.030, .128, .500), (-.074, .134, .330), (-.034, .138, .322), (.004, .130, .500)], black),
          panel([(-.002, .128, .500), (.010, .140, .356), (.046, .136, .372), (.030, .128, .500)], shade(black, 1.5)))
    b.torso([(.53, .142, .102, 0, 0), (.60, .150, .108, 0, .002), (.68, .186, .122, 0, .004), (.755, .186, .112, 0, -.006), (.810, .080, .068, 0, -.010)],
            skin, tones=(.90, .98, 1.04, 1.02))
    if p.fine:
        for side in (-1, 1):
            p.put("chest", loft([(.665, .064, .020, side * .074, .110), (.712, .070, .024, side * .076, .108), (.748, .050, .014, side * .074, .098)],
                                shade(skin, 1.06), sides=7))
        p.put("chest", tube([(-.150, -.060, .800), (-.060, .108, .700), (.070, .116, .590), (.140, .040, .540)], [.018, .022, .022, .018], black, sides=4))
        for i in range(5):
            p.put("chest", ball((-.090 + i * .045, .094 + .020 * math.sin(i / 4 * math.pi), .800 - .050 * math.sin(i / 4 * math.pi)), .019,
                                (146, 78, 40), segments=5, rings=3))
    b.arms(skin, wrap, wrap, radii=(.064, .056, .048), bulk=1.05)
    for mark, side in (("L", -1), ("R", 1)):
        x = side * (b.sx + .026)
        p.put("fore" + mark, tube([(x, .012, .440), (x, .016, .392)], [.066, .060], shade(wrap, 1.1), sides=p.sides(7, 5)))
    z, r = .920, .118
    face(p, z, r, skin, eyes=(18, 14, 16), brow=black if hair else shade(skin, .7), nose=.8, squint=.7)
    p.put("head", loft([(.795, .040, .034, 0, .082), (.838, .074, .058, 0, .062), (.880, .092, .066, 0, .050), (.900, .072, .046, 0, .062)], black,
                       sides=p.sides(8, 5), tones=(.9, 1.1, 1.0)))
    if hair:
        p.put("head", loft([(z - .060, .134, .086, 0, -.064), (z + .040, .150, .134, 0, -.026), (z + .104, .130, .126, 0, -.020), (z + .150, .060, .060, 0, -.020)],
                           hair, sides=p.sides(9, 6), tones=(.86, 1.0, 1.25)),
              tube([(0, -.100, z + .070), (0, -.150, z + .040), (0, -.165, z - .080), (0, -.150, z - .180)], [.026, .030, .022, .006], hair, sides=p.sides(5, 4)),
              ball((0, -.140, z + .046), .030, cloth, segments=5, rings=3))
    for side in (-1, 1):
        p.put("head", ball((side * .120, 0, z), .022, shade(skin, .9), ry=.028, rz=.036, segments=5, rings=3))
    return p.mesh()


def monk(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Bare chest, orange trousers, black hair and a black mask."""
    p = Puppet("man", ("punch", "jab", "kick", "hookL"), "crumple", quality=q, stance=_FIGHTER, stride=1.2, pace=1.2)
    return _monk(p, (216, 214, 208), (232, 98, 34), (30, 26, 32))


def senior_monk(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """The bald master in gold."""
    p = Puppet("man", ("kick", "jab", "punch", "hook", "kick"), "crumple", quality=q, stance=_FIGHTER, stride=1.2, pace=1.25)
    return _monk(p, (196, 202, 200), (238, 152, 40), None)


def warlock(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Horned white helm, brown beard, pale robe over a purple skirt."""
    p = Puppet("man", ("hook", "bite"), "crumple", ranged=("zap", "summon"), quality=q, stride=.7,
               stance=dict(chest=(-8, 0, 0), head=(4, 0, 0), armL=(24, 10, 0), foreL=(52, 0, 0), armR=(34, -10, 0), foreR=(64, 0, 0)))
    pale, purple, skin, beard = mix((198, 214, 198), color, .08), (104, 44, 158), (150, 180, 158), (116, 70, 32)
    b = Body(p, hip=.40, chest=.52, neck=.80, shoulder=(.190, .745), elbow=.570, wrist=.405, legs=.075, knee=.22)
    p.bone("robe", "hips", (0, 0, .46))
    b.lower(purple, purple, (72, 104, 84), radii=(.060, .054, .044), foot_size=(.085, .150, .060))
    p.put("robe", loft([(.045, .225, .195, 0, .004), (.16, .205, .176, 0, .004), (.30, .182, .150, 0, 0), (.47, .160, .120, 0, 0)], purple,
                       sides=p.sides(12, 7), tones=(.78, .96, 1.10), jag=.016),
          loft([(.052, .230, .200, 0, .004), (.085, .222, .194, 0, .004)], (232, 200, 92), sides=p.sides(12, 7), jag=.016, cap_bottom=False, cap_top=False))
    if p.fine:
        for i in range(5):
            a = math.pi * (.18 + .16 * i)
            p.put("robe", panel([(math.cos(a) * .162, math.sin(a) * .124, .45), (math.cos(a) * .222, math.sin(a) * .194, .08),
                                 (math.cos(a + .10) * .222, math.sin(a + .10) * .194, .08)], shade(purple, .66)))
    b.torso([(.44, .166, .126, 0, 0), (.52, .158, .118, 0, 0), (.62, .170, .122, 0, 0), (.70, .194, .124, 0, 0), (.765, .176, .110, 0, -.008), (.815, .090, .076, 0, -.01)],
            pale, tones=(.80, .92, 1.0, 1.05, 1.02))
    p.put("hips", loft([(.440, .174, .134, 0, 0), (.482, .172, .132, 0, 0)], (232, 200, 92), sides=p.sides(10, 6)),
          ball((0, .134, .462), .030, (176, 96, 240), segments=6, rings=3))
    b.arms(pale, pale, skin, radii=(.064, .064, .040))
    for mark, side in (("L", -1), ("R", 1)):
        x = side * (b.sx + .026)
        p.put("fore" + mark, tube([(x, .006, .50), (x, .010, .425), (x, .014, .395)], [.058, .082, .092], pale, sides=p.sides(8, 5), tones=(1.0, .86)))
    p.put("foreR", glowing(ball((b.sx + .026, .070, .340), .034, (190, 92, 255), segments=6, rings=4), .95))
    z, r = .915, .114
    face(p, z, r, skin, eyes=(20, 12, 24), white=(240, 236, 220), brow=beard, nose=1.1, squint=.8)
    p.put("head", loft([(.640, .026, .018, 0, .134), (.720, .070, .044, 0, .122), (.800, .104, .070, 0, .082), (.880, .106, .084, 0, .040)], beard,
                       sides=p.sides(8, 5), tones=(.80, .95, 1.08)))
    helm = (238, 238, 232)
    p.put("head", loft([(z - .064, .124, .080, 0, -.048), (z + .034, .128, .126, 0, -.008), (z + .090, .112, .112, 0, -.010), (z + .138, .050, .052, 0, -.012)],
                       helm, sides=p.sides(10, 6), tones=(.82, 1.0, 1.06)),
          loft([(z + .030, .134, .132, 0, -.008), (z + .056, .133, .131, 0, -.008)], (150, 154, 160), sides=p.sides(10, 6)),
          slab((0, .124, z + .010), .026, .020, .070, (150, 154, 160)))
    for side in (-1, 1):
        p.put("head", tube([(side * .112, -.006, z + .058), (side * .172, 0, z + .078), (side * .192, .012, z + .142), (side * .170, .024, z + .200)],
                           [.032, .028, .018, .003], (172, 172, 172), sides=p.sides(6, 4), tones=(.86, 1.0, 1.15)))
    return p.mesh()


def dwarf_guard(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A dwarven guard in plate with a two-edged axe."""
    p = Puppet("man", ("chop", "slash", "kick"), "topple", quality=q, weapon=True, pace=.9,
               stance=dict(armR=(30, -8, 0), foreR=(40, 0, 0), weapon=(20, 0, 0), armL=(20, 10, 0), foreL=(40, 0, 0)))
    metal, trim, skin, beard = (136, 142, 156), mix(color, GOLD, .4), (196, 142, 108), (176, 88, 40)
    b = Body(p, hip=.38, chest=.48, neck=.77, shoulder=(.215, .710), elbow=.530, wrist=.360, legs=.098, knee=.21)
    b.lower(shade(color, .62), metal, (64, 56, 56), radii=(.092, .080, .058), foot_size=(.115, .190, .080))
    p.put("hips", loft([(.30, .185, .142, 0, 0), (.40, .180, .136, 0, 0), (.47, .176, .130, 0, 0)], shade(color, .8), sides=p.sides(10, 6), jag=.02),
          loft([(.44, .186, .140, 0, 0), (.488, .184, .138, 0, 0)], (74, 48, 34), sides=p.sides(10, 6)), slab((0, .142, .464), .070, .022, .058, trim))
    b.torso([(.47, .180, .134, 0, 0), (.56, .200, .152, 0, .004), (.66, .216, .150, 0, .002), (.73, .196, .122, 0, -.006), (.785, .100, .080, 0, -.01)], metal,
            tones=(.84, 1.0, 1.08, 1.0))
    p.put("chest", slab((0, .150, .600), .040, .018, .190, trim), slab((0, .144, .660), .210, .018, .034, trim))
    b.arms(shade(color, .8), metal, skin, radii=(.068, .064, .046))
    for mark, side in (("L", -1), ("R", 1)):
        p.put("arm" + mark, loft([(.655, .100, .098, side * .226, 0), (.715, .098, .094, side * .220, 0), (.768, .048, .050, side * .206, 0)], metal,
                                 sides=p.sides(8, 5), tones=(.88, 1.1), cap_bottom=False))
    z, r = .890, .114
    face(p, z, r, skin, brow=beard, nose=1.3)
    p.put("head", loft([(.590, .030, .022, 0, .150), (.680, .090, .056, 0, .130), (.780, .116, .080, 0, .076), (.856, .110, .090, 0, .038)], beard,
                       sides=p.sides(8, 5), tones=(.82, .96, 1.08)),
          loft([(z + .020, .128, .126, 0, -.006), (z + .090, .112, .112, 0, -.008), (z + .140, .040, .042, 0, -.01)], metal, sides=p.sides(10, 6), tones=(1.0, 1.12)),
          loft([(z + .014, .136, .134, 0, -.006), (z + .046, .134, .132, 0, -.006)], trim, sides=p.sides(10, 6)), slab((0, .130, z - .004), .026, .022, .076, trim))
    x, zz = b.sx + .026, b.wrist - .035
    p.put("weapon", tube([(x, -.120, zz), (x, .420, zz)], .017, (110, 72, 44), sides=p.sides(6, 4)), ball((x, .430, zz), .026, trim, segments=6, rings=3))
    for side in (-1, 1):
        p.put("weapon", panel([(x, .300, zz + side * .020), (x, .260, zz + side * .125), (x, .360, zz + side * .150), (x, .462, zz + side * .125), (x, .405, zz + side * .020)],
                              STEEL), panel([(x, .260, zz + side * .125), (x, .360, zz + side * .166), (x, .462, zz + side * .125), (x, .360, zz + side * .148)], (240, 244, 250)))
    return p.mesh()


# ---------------------------------------------------------------------------
# Cloaks and hoods
# ---------------------------------------------------------------------------
def _hood(p: Puppet, z: float, cloth: Color, *, deep=1.0, peak=.04, width=.136) -> None:
    """An open cowl with a dark inside, on the head bone."""
    p.put("head", shell([(z - .130, width * 1.02, .118, 0, -.010), (z - .060, width * 1.06, .134, 0, .004), (z + .020, width * 1.02, .138, 0, .008),
                         (z + .090, width * .82, .118, 0, .000), (z + .132, width * .36, .060, 0, -.030)], cloth, opening=1.45 * deep,
                        sides=p.sides(9, 6), tones=(.86, .98, 1.06, 1.14), inner=shade(cloth, .34)),
          loft([(z + .112, width * .50, .070, 0, -.020), (z + .140, width * .20, .032, 0, -.050 - peak)], shade(cloth, 1.1), sides=p.sides(7, 5)))


def _thief(p: Puppet, cloth: Color, mask: bool) -> Mesh:
    skin, dark, pants = (176, 146, 126), shade(cloth, .62), (58, 48, 44)
    b = Body(p, hip=.40, chest=.50, neck=.76, shoulder=(.160, .690), elbow=.525, wrist=.375, legs=.074, knee=.22)
    p.bone("robe", "hips", (0, 0, .44)).bone("face", "head", (0, .02, .84)).bone("cape", "chest", (0, -.10, .72))
    b.lower(pants, pants, (44, 34, 32), radii=(.066, .058, .046), foot_size=(.080, .150, .060))
    p.put("robe", loft([(.10, .185, .160, 0, 0), (.24, .172, .142, 0, 0), (.44, .140, .108, 0, 0)], cloth, sides=p.sides(11, 7), tones=(.84, 1.0), jag=.030))
    b.torso([(.42, .144, .112, 0, 0), (.54, .150, .114, 0, 0), (.66, .168, .112, 0, 0), (.72, .150, .098, 0, -.006), (.775, .086, .070, 0, -.01)], cloth,
            tones=(.90, 1.0, 1.06, 1.0))
    p.put("hips", loft([(.430, .152, .118, 0, 0), (.468, .150, .116, 0, 0)], (62, 42, 30), sides=p.sides(9, 6)), slab((.040, .118, .450), .040, .020, .040, GOLD))
    p.put("hips", ball((-.120, .072, .400), .046, (124, 84, 48), rz=.052, segments=p.sides(6, 4), rings=3),
          tube([(-.120, .072, .438), (-.120, .072, .462)], [.018, .030], (92, 60, 36), sides=5))
    p.put("cape", loft([(.13, .185, .030, 0, -.150), (.42, .165, .034, 0, -.130), (.72, .120, .034, 0, -.092)], dark, sides=p.sides(8, 5), jag=.03, tones=(.9, 1.1)))
    p.put("chest", loft([(.655, .188, .140, 0, -.004), (.720, .176, .130, 0, -.006), (.790, .100, .086, 0, -.008)], shade(cloth, 1.12), sides=p.sides(10, 6), jag=.026))
    b.arms(cloth, cloth, skin, radii=(.054, .050, .038))
    z, r = .855, .106
    face(p, z, r, skin, bone="face", eyes=(28, 20, 24), white=(246, 244, 236), nose=.9, brow=shade(skin, .6), squint=.9)
    if mask:
        p.put("face", loft([(.752, .056, .050, 0, .050), (.800, .090, .078, 0, .032), (.836, .098, .092, 0, .018)], (40, 26, 44), sides=p.sides(8, 5)))
    else:
        p.put("face", slab((0, .098, z - .050), .044, .014, .012, (92, 48, 44)))
    _hood(p, z + .004, cloth, peak=.05)
    # Knife in the fist, a second one on the belt for the bandit.
    blade(p, "weapon", (b.sx + .026, .02, b.wrist - .035), .24, .044, thick=.014, hilt=.045, cross=.030, guard=(96, 88, 92))
    if mask and p.fine:
        blade(p, "hips", (.110, .060, .430), .16, .034, thick=.012, hilt=.040, cross=.024, guard=(96, 88, 92))
    return p.mesh()


_SNEAK = dict(chest=(-16, 0, -10), head=(12, 0, 10), armL=(24, 12, 0), foreL=(60, 0, 0), armR=(18, -10, 0), foreR=(66, 0, 0), weapon=(-34, 0, 0),
              legL=(16, 0, 0), shinL=(-24, 0, 0), legR=(-6, 0, 0), shinR=(-18, 0, 0), root=(0, 0, 0, 0, 0, -.018))


def thief(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("stab", "slash", "jab"), "hood", quality=q, stance=_SNEAK, pace=1.25, stride=1.2, weapon=True)
    return _thief(p, (36, 122, 54), False)


def bandit(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("slash", "stab", "kick"), "hood", quality=q, stance=_SNEAK, pace=1.25, stride=1.2, weapon=True)
    return _thief(p, (124, 34, 108), True)


def _robed(p: Puppet, cloth: Color, trim: Color, skin: Color, *, eyes: Color, bare_face=False, horns: Color | None = None,
           orb: Color | None = None, staff: Color | None = None) -> Mesh:
    dark = shade(cloth, .58)
    b = Body(p, hip=.44, chest=.55, neck=.82, shoulder=(.170, .755), elbow=.575, wrist=.405, legs=.070, knee=.24)
    p.bone("robe", "hips", (0, 0, .50)).bone("face", "head", (0, .02, .90))
    b.lower(dark, dark, shade(dark, .7), radii=(.054, .048, .040), foot_size=(.072, .130, .050))
    p.put("robe", loft([(.015, .250, .215, 0, -.006), (.12, .215, .184, 0, -.004), (.30, .176, .144, 0, 0), (.50, .142, .108, 0, 0)], cloth, sides=p.sides(12, 7),
                       tones=(.76, .94, 1.08), jag=.024))
    for i in range(6 if p.fine else 0):
        a = math.tau * (i + .5) / 6
        p.put("robe", panel([(math.cos(a) * .146, math.sin(a) * .112, .48), (math.cos(a - .10) * .236, math.sin(a - .10) * .204, .055),
                             (math.cos(a + .10) * .236, math.sin(a + .10) * .204, .055)], dark))
    b.torso([(.47, .146, .112, 0, 0), (.58, .148, .110, 0, 0), (.69, .172, .114, 0, 0), (.765, .160, .104, 0, -.008), (.825, .084, .072, 0, -.012)], cloth,
            tones=(.88, 1.0, 1.08, 1.0))
    p.put("hips", loft([(.480, .152, .118, 0, 0), (.516, .150, .116, 0, 0)], trim, sides=p.sides(10, 6)),
          panel([(-.022, .122, .500), (-.034, .190, .200), (.034, .190, .200), (.022, .122, .500)], trim))
    p.put("chest", loft([(.700, .196, .140, 0, -.006), (.765, .184, .132, 0, -.008), (.842, .096, .084, 0, -.012)], shade(cloth, 1.16), sides=p.sides(10, 6), jag=.028))
    b.arms(cloth, cloth, skin, radii=(.056, .058, .032), claws=shade(skin, .6))
    for mark, side in (("L", -1), ("R", 1)):
        x = side * (b.sx + .026)
        p.put("fore" + mark, tube([(x, .004, .52), (x, .008, .42), (x, .010, .380)], [.056, .084, .100], cloth, sides=p.sides(8, 5), tones=(1.0, .80)))
        if orb:
            p.put("fore" + mark, glowing(ball((x, .060, .345), .026, orb, segments=5, rings=3), .95))
    z, r = .925, .104
    if bare_face:
        face(p, z, r, skin, bone="face", eyes=eyes, white=(238, 232, 214), nose=1.0, brow=shade(skin, .6), glow=.7)
    else:
        p.put("face", ball((0, .010, z - .006), r * .96, shade(cloth, .22), segments=p.sides(8, 6), rings=5))
        for side in (-1, 1):
            p.put("face", glowing(slab((side * .040, .106, z + .004), .032, .012, .018, eyes), 1.0))
    _hood(p, z, cloth, deep=.92, peak=.06)
    if horns:
        for side in (-1, 1):
            p.put("head", tube([(side * .080, .010, z + .096), (side * .150, .006, z + .150), (side * .172, .030, z + .236), (side * .140, .060, z + .300)],
                               [.030, .026, .017, .003], horns, sides=p.sides(6, 4)))
    if staff:
        x, zz = b.sx + .026, b.wrist - .035
        p.put("weapon", tube([(x, .02, zz - .30), (x, .02, zz + .10), (x + .006, .02, zz + .56)], [.014, .017, .015], (96, 70, 50), sides=p.sides(5, 4)),
              glowing(ball((x + .006, .02, zz + .625), .050, staff, segments=p.sides(7, 5), rings=4), .9))
        for i in range(3):
            a = math.tau * i / 3
            p.put("weapon", tube([(x, .02, zz + .54), (x + math.cos(a) * .070, .02 + math.sin(a) * .070, zz + .60), (x + math.cos(a) * .040, .02 + math.sin(a) * .040, zz + .70)],
                                 [.012, .012, .003], (120, 90, 60), sides=3))
    return p.mesh()


_CASTER = dict(chest=(-6, 0, 0), head=(2, 0, 0), armL=(22, 10, 0), foreL=(58, 0, 0), armR=(26, -10, 0), foreR=(58, 0, 0))


def necromancer(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A black cowl with two white eyes; the ghostly one is pale blue."""
    p = Puppet("man", ("hook", "summon"), "hood", ranged=("summon", "zap"), quality=q, stance=_CASTER, stride=.6)
    ghost = sum(color) > 520
    cloth = mix((94, 132, 164), color, .4) if ghost else (40, 36, 46)
    return _robed(p, cloth, (170, 206, 230) if ghost else (92, 74, 120), (190, 214, 226) if ghost else (196, 192, 184),
                  eyes=(255, 255, 255), orb=(150, 220, 255) if ghost else (196, 255, 214))


def cultist(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("stab", "hook"), "hood", ranged=("zap", "summon"), quality=q, stance=_CASTER, stride=.7)
    return _robed(p, mix(color, (150, 30, 44), .5), (226, 190, 90), (206, 160, 136), eyes=(255, 150, 60), bare_face=True, orb=(255, 130, 50))


def abyss_mage(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("chop", "stab"), "smoke", ranged=("summon", "zap"), quality=q, weapon=True, stride=.6,
               stance=dict(_CASTER, foreR=(20, 0, 0), armR=(18, -14, 0), weapon=(-38, 0, 0)))
    return _robed(p, mix(color, (70, 30, 110), .55), (226, 120, 60), (150, 120, 170), eyes=(255, 120, 60), horns=(214, 200, 176), staff=(255, 120, 60))


# ---------------------------------------------------------------------------
# The halls: ripper, succubus, demons
# ---------------------------------------------------------------------------
def ripper(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A lean grey hunter in a torn red coat, a fan of white blades on each arm."""
    p = Puppet("man", ("claw", "stab", "clawL", "bite"), "crumple", quality=q, pace=1.4, stride=1.25,
               stance=dict(chest=(-34, 0, 0), head=(30, 0, 0), armL=(46, 20, 0), foreL=(52, 0, 0), armR=(46, -20, 0), foreR=(52, 0, 0),
                           legL=(36, 0, 8), shinL=(-58, 0, 0), legR=(10, 0, -8), shinR=(-44, 0, 0), root=(0, 0, 0, 0, 0, -.07), cape=(24, 0, 0)))
    red, black, skin, claw = (178, 20, 24), (38, 36, 42), (134, 138, 146), (246, 246, 242)
    b = Body(p, hip=.46, chest=.57, neck=.85, shoulder=(.205, .800), elbow=.595, wrist=.395, legs=.088, knee=.25)
    p.bone("jaw", "head", (0, .04, .895)).bone("cape", "hips", (0, -.070, .50))
    b.lower(black, black, skin, radii=(.086, .062, .040), foot_size=(.084, .190, .055), toes=claw)
    for mark, side in (("L", -1), ("R", 1)):
        p.put("shin" + mark, tube([(side * .096, .006, .200), (side * .096, -.002, .090)], [.060, .050], (92, 14, 18), sides=p.sides(7, 5)))
    p.put("hips", loft([(.39, .134, .100, 0, 0), (.52, .138, .100, 0, 0)], black, sides=p.sides(10, 6)),
          loft([(.490, .150, .110, 0, 0), (.532, .146, .108, 0, 0)], (150, 128, 70), sides=p.sides(10, 6)), ball((0, .112, .510), .030, claw, segments=6, rings=3))
    # Grey chest and ribs show between the open halves of the coat.
    b.torso([(.52, .112, .084, 0, 0), (.62, .112, .086, 0, 0), (.72, .164, .112, 0, .002), (.805, .172, .104, 0, -.012), (.862, .074, .062, 0, -.012)], skin,
            tones=(.80, .92, 1.04, 1.0))
    for i in range(3 if p.fine else 2):
        for side in (-1, 1):
            p.put("chest", tube([(side * .018, .108, .735 - i * .044), (side * .078, .104, .728 - i * .044), (side * .118, .070, .742 - i * .044)], [.010, .012, .008], shade(skin, 1.22), sides=3))
    coat = [(.50, .150, .112, 0, -.012), (.62, .146, .110, 0, -.012), (.73, .196, .134, 0, -.010), (.815, .204, .124, 0, -.022), (.880, .112, .088, 0, -.022)]
    p.put("chest", shell(coat, red, opening=1.30, sides=p.sides(12, 7), tones=(.80, .95, 1.08, 1.04), inner=(84, 10, 14)))
    p.put("chest", shell([(.840, .140, .108, 0, -.026), (.925, .168, .130, 0, -.040)], shade(red, .78), opening=1.7, sides=p.sides(9, 6), inner=(66, 8, 12)))
    for i, x in enumerate((-.105, -.036, .036, .105)):
        p.put("cape", panel([(x - .040, -.110, .520), (x + .040, -.110, .520), (x * 1.5 + .030, -.180, .270 - .030 * (i % 2)), (x * 1.5, -.196, .180 - .040 * (i % 2)), (x * 1.5 - .030, -.180, .250)][::-1],
                            shade(red, (.92, .74)[i % 2])))
    b.arms(red, skin, skin, radii=(.062, .048, .036))
    for mark, side in (("L", -1), ("R", 1)):
        x = side * (b.sx + .026)
        p.put("arm" + mark, loft([(.590, .064, .064, side * .226, 0), (.650, .072, .070, side * .222, 0)], shade(red, .72), sides=p.sides(8, 5), jag=.03),
              spike((side * .235, 0, .850), (side * .318, -.020, .945), .040, (196, 190, 184), sides=5), spike((side * .262, 0, .800), (side * .345, -.010, .850), .030, (196, 190, 184), sides=5))
        p.put("fore" + mark, tube([(x, .008, .530), (x, .014, .420)], [.054, .060], black, sides=p.sides(8, 5)), slab((x, .066, .470), .100, .020, .034, (150, 128, 70)))
        # Three long sabres strapped over the knuckles.
        for i in range(3):
            dx = (i - 1) * .040
            pts = [(x + dx, .060, .420), (x + dx * 1.25, .092, .300), (x + dx * 1.5, .150, .180), (x + dx * 1.6, .240, .110)]
            p.put("fore" + mark, tube(pts, [.017, .018, .013, .001], claw, sides=p.sides(4, 3), flat=.45, tones=(.86, 1.0, 1.08)))
    z, r = .955, .120
    p.put("head", loft([(z - .110, .052, .062, 0, .036), (z - .070, .088, .094, 0, .022), (z - .010, .112, .118, 0, .004), (z + .050, .118, .124, 0, -.014), (z + .100, .092, .104, 0, -.030), (z + .128, .036, .050, 0, -.040)],
                       skin, sides=p.sides(10, 7), tones=(.80, .94, 1.0, 1.06, 1.12)),
          loft([(z + .012, .120, .040, 0, .078), (z + .046, .108, .040, 0, .074)], shade(skin, .74), sides=p.sides(8, 5)),
          spike((0, .108, z - .016), (0, .136, z - .044), .020, shade(skin, .86), sides=4))
    for side in (-1, 1):
        eye = [(side * .022, .128, z - .008), (side * .088, .100, z + .020), (side * .086, .106, z - .010), (side * .046, .126, z - .022)]
        p.put("head", glowing(panel(eye if side < 0 else eye[::-1], (255, 146, 30)), 1.0), slab((side * .066, .092, z - .052), .050, .040, .020, shade(skin, .82)))
        for i in range(2 if p.fine else 1):
            p.put("head", spike((side * (.060 + .034 * i), -.050, z + .090 - .030 * i), (side * (.092 + .050 * i), -.190, z + .150 - .060 * i), .028, (92, 94, 104), sides=4))
    p.put("jaw", loft([(z - .150, .040, .036, 0, .070), (z - .108, .070, .064, 0, .046), (z - .082, .078, .074, 0, .034)], shade(skin, .72), sides=p.sides(8, 5)))
    for i in range(6 if p.fine else 4):
        x = (i - (2.5 if p.fine else 1.5)) * (.020 if p.fine else .030)
        p.put("jaw", spike((x, .106 - abs(x) * .5, z - .092), (x, .114 - abs(x) * .5, z - .056), .009, claw, sides=3))
        p.put("head", spike((x, .110 - abs(x) * .5, z - .060), (x, .114 - abs(x) * .5, z - .094), .009, claw, sides=3))
    return p.mesh()


def _demon(p: Puppet, skin: Color, horn: Color, brand: Color) -> Mesh:
    """Goat legs, a barrel chest with glowing cracks, great horns and wings."""
    dark, light = shade(skin, .58), mix(skin, (255, 176, 120), .26)
    b = Body(p, hip=.47, chest=.58, neck=.89, shoulder=(.262, .835), elbow=.610, wrist=.400, legs=.108, knee=.29)
    p.bone("jaw", "head", (0, .05, .925)).bone("wingL", "chest", (-.080, -.130, .800)).bone("wingR", "chest", (.080, -.130, .800)).bone("cape", "hips", (0, -.100, .47))
    for mark, side in (("L", -1), ("R", 1)):
        x = side * .108
        p.put("leg" + mark, tube([(x, 0, .500), (x + side * .014, .034, .400), (x + side * .012, .044, .290)], [.112, .104, .070], skin, sides=p.sides(9, 5)))
        k = x + side * .012
        fur = shade(skin, .44)
        p.put("shin" + mark, ball((k, .044, .290), .070, skin, segments=p.sides(7, 5), rings=4), tube([(k, .044, .290), (k, -.060, .175), (k, -.010, .060)], [.068, .050, .048], fur, sides=p.sides(8, 5)),
              loft([(0, .070, .090, k, .024), (.040, .066, .080, k, .018), (.078, .046, .050, k, -.004)], (40, 32, 36), sides=p.sides(8, 5), tones=(.8, 1.1)), slab((k, .110, .034), .010, .050, .064, (12, 10, 12)))
        for i in range(5 if p.fine else 3):
            a = math.tau * i / (5 if p.fine else 3)
            p.put("shin" + mark, spike((k + math.cos(a) * .040, -.040 + math.sin(a) * .040, .200), (k + math.cos(a) * .062, -.040 + math.sin(a) * .062, .090), .030, fur, sides=3))
    p.put("hips", loft([(.380, .172, .132, 0, 0), (.530, .170, .124, 0, 0)], (66, 40, 34), sides=p.sides(10, 6), jag=.040),
          loft([(.500, .180, .134, 0, 0), (.545, .176, .130, 0, 0)], (170, 128, 62), sides=p.sides(10, 6)), ball((0, .132, .522), .042, (228, 220, 200), ry=.030, segments=7, rings=4))
    for side in (-1, 1):
        p.put("hips", slab((side * .014, .160, .526), .013, .010, .013, (20, 14, 16)))
    b.torso([(.545, .160, .118, 0, 0), (.620, .168, .122, 0, .004), (.720, .236, .156, 0, .010), (.810, .262, .156, 0, -.002), (.870, .200, .120, 0, -.022), (.905, .100, .086, 0, -.018)], skin,
            tones=(.82, .94, 1.04, 1.08, 1.0), sides=11)
    for side in (-1, 1):
        p.put("chest", loft([(.690, .092, .030, side * .100, .142), (.752, .106, .042, side * .104, .142), (.812, .080, .024, side * .104, .124)], light, sides=p.sides(8, 5), tones=(.88, 1.08)))
        for i in range(3 if p.fine else 0):
            p.put("chest", loft([(.560 + i * .044, .044, .012, side * .046, .118 + i * .006), (.594 + i * .044, .044, .012, side * .046, .120 + i * .006)], light, sides=6))
    # Cracks of fire run over the chest and the arms.
    for pts in ([(-.150, .152, .800), (-.070, .186, .762), (-.024, .180, .700), (.010, .150, .640)], [(.160, .146, .790), (.086, .188, .770), (.030, .182, .716)]) + (([(-.070, .186, .762), (-.100, .176, .690)],) if p.fine else ()):
        p.put("chest", glowing(tube(pts, [.004] + [.010] * (len(pts) - 2) + [.003], brand, sides=3), 1.0))
    b.arms(skin, skin, dark, radii=(.100, .084, .060), claws=(30, 24, 28), bulk=1.12)
    for mark, side in (("L", -1), ("R", 1)):
        x = side * (b.sx + .026)
        p.put("fore" + mark, tube([(x, .008, .520), (x, .012, .440)], [.098, .086], (70, 56, 58), sides=p.sides(9, 5)))
        for i in range(3 if p.fine else 2):
            p.put("fore" + mark, spike((x + side * .070, .010, .510 - i * .034), (x + side * .142, .004, .534 - i * .034), .018, horn, sides=4))
        p.put("arm" + mark, spike((side * .290, 0, .900), (side * .372, -.030, 1.010), .046, horn, sides=5), spike((side * .335, 0, .852), (side * .430, -.020, .905), .036, horn, sides=5))
        s = side
        root, a, c, d, e, f = (s * .080, -.130, .830), (s * .360, -.230, 1.250), (s * .700, -.290, 1.080), (s * .660, -.280, .800), (s * .500, -.250, .600), (s * .250, -.200, .520)
        for tri, tone in (((root, a, c), 1.0), ((root, c, d), .88), ((root, d, e), .78), ((root, e, f), .68)):
            p.put("wing" + mark, panel(list(tri if s > 0 else tri[::-1]), shade((126, 22, 26), tone)))
        p.put("wing" + mark, tube([root, a, c], [.032, .024, .005], dark, sides=5), *[tube([a, end], [.014, .004], dark, sides=3) for end in (d, e, f)], spike(a, (a[0] + s * .02, a[1], a[2] + .100), .024, horn, sides=4))
    p.put("cape", tube([(0, -.110, .470), (0, -.230, .320), (0, -.380, .250), (0, -.500, .330), (.030, -.560, .430)], [.044, .036, .026, .017, .010], skin, sides=p.sides(7, 4)),
          panel([(.030, -.545, .420), (-.050, -.600, .500), (.034, -.610, .590), (.110, -.590, .500)], dark, thickness=.016))
    z = 1.000
    p.put("head", loft([(z - .100, .066, .070, 0, .022), (z - .050, .108, .108, 0, .010), (z + .020, .126, .122, 0, -.004), (z + .080, .110, .108, 0, -.014), (z + .120, .056, .060, 0, -.020)], skin,
                       sides=p.sides(10, 7), tones=(.84, .96, 1.04, 1.08)),
          loft([(z - .070, .060, .040, 0, .104), (z - .020, .066, .050, 0, .100), (z + .020, .040, .030, 0, .108)], light, sides=p.sides(7, 5)),
          loft([(z + .024, .116, .036, 0, .092), (z + .060, .112, .040, 0, .080)], dark, sides=p.sides(8, 5)))
    for side in (-1, 1):
        eye = [(side * .024, .142, z + .018), (side * .088, .116, z + .040), (side * .084, .124, z + .008), (side * .044, .142, z + .000)]
        p.put("head", glowing(panel(eye if side < 0 else eye[::-1], (255, 222, 70)), 1.0), slab((side * .020, .150, z - .040), .014, .010, .012, (20, 10, 12)),
              tube([(side * .092, .010, z + .070), (side * .190, .010, z + .090), (side * .262, .050, z + .180), (side * .236, .120, z + .290), (side * .170, .160, z + .330)], [.050, .046, .034, .018, .002], horn,
                   sides=p.sides(8, 5), tones=(.74, .92, .84, 1.08)), spike((side * .124, -.010, z + .010), (side * .226, -.060, z + .040), .034, skin, sides=4))
    p.put("jaw", loft([(z - .160, .046, .040, 0, .070), (z - .112, .086, .076, 0, .046), (z - .080, .098, .092, 0, .030)], shade(skin, .78), sides=p.sides(9, 5)), spike((0, .100, z - .140), (0, .130, z - .230), .030, dark, sides=4))
    for i in (-1, 1):
        p.put("jaw", spike((i * .054, .104, z - .096), (i * .064, .122, z - .020), .017, (244, 236, 214), sides=4))
        for x in (.018, .036) if p.fine else (.026,):
            p.put("head", spike((i * x, .144, z - .066), (i * x, .146, z - .096), .010, (244, 236, 214), sides=3))
    return p.mesh()


def demon(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("claw", "slam", "clawL", "bite"), "sit", quality=q, pace=.9,
               stance=dict(chest=(-12, 0, 0), head=(8, 0, 0), armL=(16, 14, 0), foreL=(34, 0, 0), armR=(16, -14, 0), foreR=(34, 0, 0), legL=(10, 0, 4), shinL=(-16, 0, 0), shinR=(-14, 0, 0)))
    return _demon(p, mix(color, (156, 40, 40), .55), (232, 220, 192), (255, 150, 40))


def blood_demon(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    p = Puppet("man", ("hook", "claw", "slam", "kick"), "sit", quality=q, pace=1.0,
               stance=dict(chest=(-12, 0, 0), head=(8, 0, 0), armL=(24, 14, 0), foreL=(44, 0, 0), armR=(24, -14, 0), foreR=(44, 0, 0), legL=(12, 0, 4), shinL=(-20, 0, 0), shinR=(-14, 0, 0)))
    return _demon(p, (208, 26, 30), (62, 44, 48), (255, 226, 90))


# ---------------------------------------------------------------------------
# Golem and gnoll shaman
# ---------------------------------------------------------------------------
def golem(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """Slabs of dark rock around a line of glowing runes."""
    p = Puppet("man", ("slam", "hook", "punch"), "rubble", ranged=("summon",), quality=q, pace=.55, stride=.7,
               stance=dict(chest=(-6, 0, 0), armL=(8, 8, 0), foreL=(12, 0, 0), armR=(8, -8, 0), foreR=(12, 0, 0)))
    rock, dark, light, rune = (92, 80, 76), (58, 50, 50), (128, 112, 104), (255, 196, 44)
    b = Body(p, hip=.36, chest=.46, neck=.86, shoulder=(.300, .800), elbow=.540, wrist=.270, legs=.125, knee=.18)
    s8 = p.sides(7, 5)
    for mark, side in (("L", -1), ("R", 1)):
        x = side * .125
        p.put("leg" + mark, loft([(.17, .092, .088, side * .133, 0), (.28, .100, .096, x, 0), (.39, .086, .084, x, 0)], dark, sides=s8, tones=(.9, 1.1)))
        p.put("shin" + mark, loft([(.0, .124, .140, side * .140, .024), (.07, .128, .140, side * .140, .020), (.12, .104, .106, side * .137, 0), (.20, .092, .090, side * .133, 0)], rock,
                                  sides=s8, tones=(.80, 1.0, 1.1)))
        s = side * .300
        p.put("arm" + mark, loft([(.70, .118, .112, side * .318, 0), (.79, .140, .134, side * .312, 0), (.88, .110, .108, side * .296, 0), (.93, .050, .056, side * .280, 0)], light, sides=s8,
                                 tones=(.80, 1.0, 1.10)),
              loft([(.53, .078, .080, side * .326, 0), (.72, .092, .092, side * .318, 0)], dark, sides=s8))
        p.put("fore" + mark, loft([(.31, .120, .124, side * .330, .010), (.42, .128, .128, side * .330, .006), (.52, .100, .100, side * .326, 0), (.57, .066, .070, side * .324, 0)], rock, sides=s8,
                                  tones=(.90, 1.06, 1.10)),
              loft([(.17, .100, .108, side * .330, .016), (.25, .126, .130, side * .330, .014), (.32, .108, .112, side * .330, .010)], shade(rock, .86), sides=s8, tones=(.84, 1.06)))
        for i in range(3):
            p.put("fore" + mark, slab((side * .330 + (i - 1) * .062, .110, .200), .050, .060, .090, light, bevel=.012))
        p.put("fore" + mark, glowing(slab((side * .330, .134, .420), .022, .012, .100, rune), .9))
    p.put("hips", loft([(.31, .170, .140, 0, 0), (.40, .196, .158, 0, 0), (.48, .170, .136, 0, 0)], dark, sides=p.sides(8, 6), tones=(.86, 1.06)))
    p.put("chest", loft([(.45, .176, .146, 0, 0), (.56, .236, .184, 0, .006), (.72, .290, .204, 0, .004), (.84, .270, .176, 0, -.010), (.92, .140, .110, 0, -.014)], rock, sides=p.sides(9, 6),
                        tones=(.78, .94, 1.04, 1.12)))
    for i in range(6 if p.fine else 4):
        zz = .50 + i * (.062 if p.fine else .095)
        y = .158 + .052 * math.sin(min(1.0, (zz - .46) / .3) * math.pi / 2)
        p.put("chest", glowing(slab((0, y + .004, zz), .030, .020, .032, rune), 1.0))
    if p.fine:
        for x, y, zz, s in ((-.17, .140, .77, .075), (.18, .130, .70, .066), (.10, -.170, .78, .080), (-.13, -.170, .66, .070)):
            p.put("chest", slab((x, y, zz), s, s * .8, s, light, yaw=x * 4, pitch=.2, bevel=.014))
        for x, zz in ((-.20, .90), (-.12, .92), (.22, .88)):
            p.put("chest", spike((x, -.03, zz - .02), (x * 1.1, -.04, zz + .050), .040, (84, 116, 60), sides=5))
    p.put("head", loft([(.840, .080, .080, 0, .020), (.900, .110, .104, 0, .030), (.980, .106, .098, 0, .020), (1.030, .068, .066, 0, .010)], light, sides=p.sides(7, 5), tones=(.80, 1.0, 1.1)),
          slab((0, .116, .972), .190, .050, .036, dark), slab((0, .110, .886), .120, .050, .040, dark))
    for side in (-1, 1):
        p.put("head", glowing(slab((side * .044, .130, .935), .038, .014, .022, rune), 1.0))
    return p.mesh()


def gnoll_shaman(color: Color, accent: Color | None = None, q: float = 1.0) -> Mesh:
    """A gnoll behind a red war mask, with feathers and bone charms."""
    p = Puppet("man", ("hook", "stab"), "sit", ranged=("zap", "summon"), quality=q, weapon=True,
               stance=dict(chest=(-14, 0, 0), head=(10, 0, 0), armL=(26, 10, 0), foreL=(50, 0, 0), armR=(20, -12, 0), foreR=(26, 0, 0), weapon=(-32, 0, 0), legL=(12, 0, 0), shinL=(-24, 0, 0),
                           shinR=(-18, 0, 0)))
    fur, belly, dark = mix(color, (128, 100, 66), .5), (230, 214, 184), (62, 44, 34)
    red, orange, bone = (206, 48, 30), (240, 150, 50), (232, 222, 196)
    b = Body(p, hip=.42, chest=.53, neck=.79, shoulder=(.180, .735), elbow=.560, wrist=.395, legs=.082, knee=.235)
    b.lower(fur, shade(fur, .8), dark, radii=(.080, .060, .042), foot_size=(.084, .165, .055), toes=bone)
    p.put("hips", loft([(.26, .150, .118, 0, 0), (.38, .150, .112, 0, 0), (.48, .148, .108, 0, 0)], (122, 82, 50), sides=p.sides(9, 6), jag=.05, tones=(.86, 1.05)),
          loft([(.460, .156, .116, 0, 0), (.496, .154, .114, 0, 0)], red, sides=p.sides(9, 6)))
    b.torso([(.48, .142, .106, 0, 0), (.58, .150, .112, 0, .002), (.67, .178, .118, 0, 0), (.745, .166, .108, 0, -.012), (.800, .096, .084, 0, -.012)], fur, tones=(.86, .98, 1.06, 1.0))
    p.put("chest", loft([(.50, .084, .018, 0, .098), (.60, .096, .024, 0, .104), (.71, .070, .014, 0, .108)], belly, sides=p.sides(7, 5)))
    for i in range(7 if p.fine else 4):
        a = math.pi * (.12 + .76 * i / (6 if p.fine else 3))
        p.put("chest", spike((math.cos(a) * .150, math.sin(a) * .116, .770), (math.cos(a) * .160, math.sin(a) * .136, .716), .013, bone, sides=3))
    p.put("chest", loft([(.752, .164, .124, 0, -.010), (.812, .122, .110, 0, -.016)], shade(fur, .72), sides=p.sides(9, 6), jag=.03))
    b.arms(fur, shade(fur, .92), dark, radii=(.058, .050, .040), claws=bone)
    z, r = .900, .112
    p.put("head", loft([(z - .100, .070, .070, 0, 0), (z - .040, .106, .108, 0, -.006), (z + .040, .110, .110, 0, -.012), (z + .100, .066, .070, 0, -.016)], fur, sides=p.sides(8, 6),
                       tones=(.84, .98, 1.05)),
          tube([(0, .080, z - .040), (0, .176, z - .062)], [.056, .038], belly, sides=p.sides(7, 5)), ball((0, .186, z - .050), .022, (26, 20, 22), segments=5, rings=3))
    # The mask lies over brow and cheeks, with black eye slits.
    p.put("head", loft([(z - .050, .094, .040, 0, .080), (z + .010, .122, .052, 0, .074), (z + .090, .112, .050, 0, .058), (z + .128, .060, .036, 0, .040)], red, sides=p.sides(9, 6),
                       tones=(.86, 1.02, 1.1)),
          slab((0, .124, z + .072), .150, .014, .022, orange), slab((0, .128, z - .010), .030, .020, .080, orange))
    for side in (-1, 1):
        p.put("head", slab((side * .054, .126, z + .034), .056, .012, .026, (18, 12, 14)), glowing(slab((side * .052, .134, z + .034), .016, .008, .014, (255, 40, 32)), 1.0),
              spike((side * .080, -.020, z + .070), (side * .126, -.040, z + .176), .036, shade(fur, .8), sides=4))
    for i, tone in enumerate((red, orange, (60, 130, 120), orange, red)):
        x = (i - 2) * .040
        p.put("head", panel([(x - .012, .030, z + .110), (x * 1.5 - .020, .006, z + .210), (x * 1.7, -.006, z + .270), (x * 1.5 + .020, .006, z + .210), (x + .012, .030, z + .110)], tone))
    x, zz = b.sx + .026, b.wrist - .035
    p.put("weapon", tube([(x, .02, zz - .26), (x, .02, zz + .12), (x - .008, .02, zz + .46)], [.013, .016, .013], (110, 78, 48), sides=p.sides(5, 4)),
          ball((x - .008, .02, zz + .510), .050, bone, ry=.056, segments=p.sides(7, 5), rings=4))
    for side in (-1, 1):
        p.put("weapon", slab((x - .008 + side * .020, .072, zz + .512), .020, .012, .022, (24, 18, 20)))
        p.put("weapon", panel([(x, .02, zz + .44), (x + side * .050, .010, zz + .340), (x + side * .020, .010, zz + .330)], red if side < 0 else orange))
    return p.mesh()


BUILDERS = {"dwarf_king": dwarf_king, "ghoul": ghoul, "ghoul_warden": ghoul, "ghoul_dwarf": ghoul, "zombie": zombie,
            "goblin": goblin, "skeleton": skeleton, "bone_skeleton": skeleton, "monk": monk, "senior_monk": senior_monk, "evoker": warlock,
            "dwarf": dwarf_guard, "dwarf_guard": dwarf_guard, "thief": thief, "bandit": bandit, "necromancer": necromancer,
            "cultist": cultist, "abyss_mage": abyss_mage, "ripper": ripper, "succubus": build_succubus, "elite_succubus": build_elite_succubus, "demon": demon,
            "blood_demon": blood_demon, "golem": golem, "gnoll_shaman": gnoll_shaman}

__all__ = ["BUILDERS"]
