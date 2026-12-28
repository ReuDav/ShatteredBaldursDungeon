"""Hunched hyena raider for the Pygame polygon renderer, local +Y forward."""
from __future__ import annotations
import math
from game.render3d.geometry import Color, Mesh, shade
from game.render3d.detail_kit import ball, combine, fringe, glowing, hand, hloft, loft, panel, slab, spike, tube


# Molten red, shared by the gnoll brutes and the necromancer's skeleton.
RAGE_EYE: Color = (255, 46, 34)
# A brute that refused to die: nothing is left in them but white fire.
RISEN_EYE: Color = (255, 255, 255)


def build_gnoll(color: Color, accent: Color | None = None,
                eyes: Color | None = None, soldier: bool = False) -> Mesh:
    """``eyes``: the colour they burn in, plain black ones without it.

    ``soldier`` leaves out what boots, clothes and a helmet would cover.
    """
    fur = color
    dark = accent or shade(fur, .66)
    bone = (222, 208, 186)
    leather = (91, 65, 44)
    mesh = Mesh()
    # Each original editable part remains in the same semantic order: legs,
    # paws, claws (0-7), torso, shoulders, belt (8-10), arms/hands (11-14),
    # neck, head, muzzle, nose, ears/eyes, mane, spear, spearhead, grip.
    for sign in (-1, 1):
        hip=(sign*.125,-.015,.42); knee=(sign*.15,.04,.245)
        ankle=(sign*.135,-.025,.075)
        mesh.add(tube([hip,knee,ankle], [.078,.060,.043], shade(fur,.88),
                      sides=7,tones=(1.0,.91)))
        if soldier:
            continue
        mesh.add(hloft([(.16,.045,.029,sign*.135,.034),(.09,.082,.044,sign*.135,.045),
                        (-.04,.065,.049,sign*.135,.05)], shade(fur,.67), sides=7))
        for claw in (-1, 1):
            base=(sign*.135+claw*.034,.145,.027)
            mesh.add(spike(base,(base[0],.205,.013),.012,bone,sides=4))
    mesh.add(loft([(.36,.16,.11,0,-.02),(.47,.175,.12,0,0),(.62,.205,.135,0,.03),
                   (.72,.23,.135,0,.055),(.80,.15,.095,0,.065)],fur,sides=9,
                  tones=(.84,.93,1.03,1.06)))
    mesh.add(combine(ball((0,.027,.735),.205,shade(fur,.93),ry=.13,rz=.085,segments=8,rings=2),
                     ball((-.18,.03,.716),.079,shade(fur,.96),segments=5,rings=2),
                     ball((.18,.03,.716),.079,shade(fur,.96),segments=5,rings=2)))
    mesh.add(combine(loft([(.435,.179,.125,0,-.005),(.475,.185,.13,0,.003)],
                          leather,sides=9,cap_bottom=False,cap_top=False),
                     panel([(-.04,.125,.44),(.04,.125,.44),(.04,.128,.48),
                            (-.04,.128,.48)],(172,142,88),thickness=.006)))
    wrists = {}
    for sign in (-1, 1):
        sh=(sign*.22,.035,.72)
        elbow=(sign*.278,.045,.55)
        wrist=(sign*.30,.15,.44) if sign>0 else (sign*.30,.105,.37)
        mesh.add(tube([sh,elbow,wrist],[.070,.051,.039],shade(fur,.92),sides=7,
                      tones=(1.0,.9)))
        d=(0,.65,-.3) if sign>0 else (-.1,.3,-1)
        mesh.add(hand(wrist,d,fur,size=.85,claws=bone))
        wrists[sign]=wrist
    mesh.add(tube([(0,.067,.77),(0,.085,.89)],[.09,.073],shade(fur,.95),sides=7))
    mesh.add(hloft([(.23,.045,.055,0,.96),(.19,.105,.105,0,1.005),
                    (.09,.155,.135,0,1.015),(-.03,.145,.13,0,1.015),
                    (-.10,.08,.085,0,1.0)],shade(fur,1.10),sides=8,
                   tones=(1.16,1.08,1.0,.94)))
    mesh.add(combine(hloft([(.38,.050,.043,0,.925),(.33,.075,.059,0,.94),
                            (.21,.099,.07,0,.967),(.16,.105,.08,0,.974)],
                           shade(fur,1.20),sides=8),
                     hloft([(.36,.047,.018,0,.889),(.23,.085,.026,0,.898)],
                           shade(fur,.65),sides=6),
                     *[spike((x,.29,.915),(x,.31,.886),.009,bone,sides=3)
                       for x in (-.055,-.025,.025,.055)]))
    mesh.add(ball((0,.382,.937),.043,(34,30,28),ry=.025,rz=.025,segments=6,rings=3))
    for sign in (-1, 1):
        ear=[(sign*.085,.035,1.095),(sign*.18,.025,1.08),
             (sign*.157,.01,1.245),(sign*.105,.025,1.21)]
        if not soldier:
            mesh.add(combine(panel(ear,shade(fur,.90),thickness=.014),
                             panel([(sign*.106,.052,1.103),(sign*.158,.05,1.095),
                                    (sign*.145,.035,1.19)],shade(dark,1.05))))
        if eyes is not None:
            # Bigger, burning eyes under a heavy brow ridge.
            mesh.add(combine(glowing(ball((sign*.097,.182,1.03),.034,eyes,ry=.018,
                                          rz=.027,segments=6,rings=3),1.0),
                             tube([(sign*.045,.185,1.052),(sign*.145,.165,1.078)],
                                  .019,shade(dark,.8),sides=4)))
            continue
        mesh.add(combine(ball((sign*.097,.177,1.03),.028,(16,13,14),ry=.017,
                              rz=.022,segments=6,rings=3),
                         ball((sign*.104,.192,1.040),.006,(150,146,150),ry=.003,
                              rz=.006,segments=4,rings=2)))
    for index in range(0 if soldier else 4):
        z=1.09-index*.10
        y=-.08-index*.025
        mesh.add(spike((0,y,z),(0,y-.10,z+.10),.065,shade(dark,.92),sides=5))
    # Keep spear through the right hand and extend beyond the head.
    wr=wrists[1]; sx,sy=wr[0],wr[1]+.02
    mesh.add(tube([(sx,sy,.04),(sx,sy,1.37)],.022,(101,72,42),sides=7))
    mesh.add(combine(tube([(sx,sy,1.36),(sx,sy,1.43)],.032,(109,110,113),sides=6),
                     spike((sx,sy,1.43),(sx,sy,1.63),.057,(150,152,158),sides=5)))
    mesh.add(combine(*[tube([(sx,sy,z),(sx,sy,z+.014)],.026,leather,sides=6)
                       for z in (.40,.44,.48)]))
    if soldier:
        return mesh
    # Extra markings remain separate editable parts, after original IDs.
    mesh.add(combine(*[ball((x,y,z),.025,shade(dark,.95),ry=.009,rz=.021,
                            segments=4,rings=2)
                       for x,y,z in ((-.12,.140,.64),(.095,.160,.68),(-.065,.152,.56),
                                     (.11,.125,.54),(-.15,-.06,.69),(.13,-.06,.72))]))
    mesh.add(fringe(.445,.174,.12,.095,shade(dark,1.0),count=8,seed=21))
    return mesh


def build_gnoll_brute(color: Color, accent: Color | None = None) -> Mesh:
    """The common gnoll's bigger cousin with burning red eyes."""
    return build_gnoll(color, accent, eyes=RAGE_EYE)


def build_gnoll_brute_risen(color: Color, accent: Color | None = None) -> Mesh:
    return build_gnoll(color, accent, eyes=RISEN_EYE)


LACQUER: Color = (52, 54, 62)
CLOTH: Color = (172, 32, 36)
GOLD: Color = (214, 174, 88)


def _ring_plates(z, rx, ry, cy, height, color, count, start, end, flare=1.12):
    """One row of overlapping plates along a part of an ellipse."""
    parts = []
    for index in range(count):
        a, b = (start + (end - start) * (index + k) / count for k in (-.04, 1.04))
        tone = shade(color, 1.12 if index % 2 else .94)
        parts.append(panel([(math.cos(a)*rx, cy+math.sin(a)*ry, z),
                            (math.cos(a)*rx*flare, cy+math.sin(a)*ry*flare, z-height),
                            (math.cos(b)*rx*flare, cy+math.sin(b)*ry*flare, z-height),
                            (math.cos(b)*rx, cy+math.sin(b)*ry, z)], tone, thickness=.010))
    return parts


def _kabuto() -> list[Mesh]:
    """Ribbed bowl, peak, flared neck guard and a golden crescent."""
    cy = .045
    bowl = [(1.070,.182,.178,0,cy), (1.130,.176,.170,0,cy), (1.195,.138,.132,0,cy),
            (1.238,.070,.066,0,cy)]
    parts = [combine(loft(bowl, LACQUER, sides=12, tones=(1.0,1.18,1.36), cap_bottom=False),
                     ball((0,cy,1.245), .030, GOLD, rz=.022, segments=6, rings=3))]
    ribs = []
    for index in range(6):
        a = math.tau*(index+.5)/6
        ribs.append(tube([(math.cos(a)*rx*1.02, cy+math.sin(a)*ry*1.02, z)
                          for z, rx, ry, _x, _y in bowl], .008, shade(LACQUER, 1.75), sides=3, caps=False))
    parts.append(combine(*ribs))
    # The rim, and a peak over the burning eyes.
    parts.append(loft([(1.056,.190,.186,0,cy),(1.082,.190,.186,0,cy)], CLOTH, sides=12,
                      cap_bottom=False, cap_top=False))
    peak = [(math.radians(a), r) for a, r in ((35,1.0),(62,1.36),(90,1.48),(118,1.36),(145,1.0))]
    parts.append(panel([(math.cos(a)*.186*r, cy+math.sin(a)*.182*r, 1.076-.035*(r-1.0))
                        for a, r in peak], shade(LACQUER, 1.25), thickness=.014))
    # Neck guard: three widening rows from ear to ear behind the head.
    for row in range(3):
        grow = 1.0 + .13*row
        parts.append(combine(*_ring_plates(1.066-.052*row, .204*grow, .200*grow, cy, .060,
                                           (LACQUER, CLOTH, LACQUER)[row], 6,
                                           math.radians(152), math.radians(388))))
    for sign in (-1, 1):
        # Blades turned back beside the face, then the crescent on the brow.
        parts.append(panel([(sign*.176,.110,1.070),(sign*.262,.128,1.030),
                            (sign*.270,.136,1.110),(sign*.190,.116,1.128)][::sign],
                           CLOTH, thickness=.012))
        parts.append(tube([(sign*.012,.222,1.128),(sign*.085,.232,1.165),
                           (sign*.142,.226,1.255),(sign*.150,.214,1.370)],
                          [.020,.026,.020,.004], GOLD, sides=5, flat=.45))
    parts.append(ball((0,.226,1.130), .034, shade(GOLD, 1.08), ry=.016, segments=8, rings=3))
    return parts


def _heater_shield(x: float, y: float, z: float) -> list[Mesh]:
    """A medium shield on the left forearm, facing forward."""
    outline = [(-.170,.215),(.170,.215),(.176,.020),(.112,-.140),(0,-.245),(-.112,-.140),
               (-.176,.020)]
    def plate(scale, depth, color, thick):
        return panel([(x-u*scale, y+depth-abs(u)*.16, z+v*scale) for u, v in outline],
                     color, thickness=thick)
    cross = [panel([(x-a*w-b*.022,y+.040,z+.17),(x-a*w+b*.022,y+.040,z+.17),
                    (x-a*w+b*.022,y+.040,z-.19),(x-a*w-b*.022,y+.040,z-.19)][::-1],
                   GOLD, thickness=.008) for a, w, b in ((0,0,1),)]
    return [combine(plate(1.0,.0,shade(LACQUER,1.5),.024), plate(.86,.020,CLOTH,.012)),
            combine(*cross, ball((x,y+.045,z+.02),.052,GOLD,ry=.030,segments=8,rings=3))]


def build_armored_brute(color: Color, accent: Color | None = None,
                        eyes: Color = RAGE_EYE) -> Mesh:
    """A gnoll soldier: red clothes, boots, kabuto, medium shield and spear."""
    mesh = build_gnoll((158, 118, 76), accent, eyes=eyes, soldier=True)
    dark = shade(CLOTH, .66)
    # Wide red trousers tucked into laced boots.
    for sign in (-1, 1):
        mesh.add(tube([(sign*.120,-.012,.44),(sign*.150,.035,.27),(sign*.140,.0,.185)],
                      [.098,.098,.074], CLOTH, sides=8, tones=(1.0,.88)))
        mesh.add(loft([(.030,.074,.080,sign*.137,-.008),(.13,.080,.086,sign*.141,.002),
                       (.235,.096,.098,sign*.146,.014)], (64,44,32), sides=8,
                      tones=(.95,1.15)))
        mesh.add(combine(hloft([(.175,.052,.034,sign*.137,.040),(.10,.070,.050,sign*.137,.052),
                                (-.02,.070,.062,sign*.137,.064),(-.085,.052,.050,sign*.137,.052)],
                               (64,44,32), sides=8),
                         loft([(0.0,.074,.138,sign*.137,.045),(.020,.074,.138,sign*.137,.045)],
                              (30,24,22), sides=8),
                         *[tube([(sign*.139-.040,.082,h),(sign*.139+.040,.082,h)], .008,
                                (186,150,96), sides=4) for h in (.105,.140,.175)]))
    # Tunic with a crossed collar, a sash and a split skirt.
    mesh.add(loft([(.405,.200,.148,0,-.008),(.50,.206,.152,0,.006),(.62,.236,.168,0,.032),
                   (.735,.262,.176,0,.050),(.822,.170,.126,0,.060)], CLOTH, sides=12,
                  tones=(.84,.95,1.05,1.12), cap_bottom=False))
    mesh.add(combine(*[tube([(sign*.125,.165,.800),(sign*.045,.226,.700),(-sign*.060,.206,.585)],
                            [.020,.022,.018], (232,214,184) if sign > 0 else dark, sides=4,
                            flat=.5) for sign in (1,-1)]))
    mesh.add(combine(loft([(.425,.204,.150,0,-.004),(.492,.202,.150,0,.004)], LACQUER, sides=12,
                          cap_bottom=False, cap_top=False),
                     ball((0,.156,.458), .038, GOLD, ry=.018, segments=8, rings=3)))
    for sign in (-1, 1):
        for front in (1, -1):
            a = .012
            rows = [(.430,.186,.140),(.300,.214,.176),(.215,.226,.196)]
            for (z1,rx1,ry1), (z2,rx2,ry2) in zip(rows, rows[1:]):
                points = [(sign*a, front*ry1-.005, z1), (sign*rx1*.92, front*ry1*.30, z1),
                          (sign*rx2*.92, front*ry2*.34, z2), (sign*.035, front*ry2-.005, z2)]
                mesh.add(panel(points if sign*front < 0 else points[::-1],
                               shade(CLOTH, .92 if z1 > .4 else .78), thickness=.010))
    # Lamellar cuirass over the tunic, laced in gold.
    for row in range(3):
        z = .735-.070*row
        swell = (.272,.258,.242)[row]
        mesh.add(combine(*_ring_plates(z, swell, .186-.005*row, .052-.014*row, .078,
                                       LACQUER, 4, math.radians(22), math.radians(158), 1.03),
                         *_ring_plates(z, swell, .186-.005*row, .052-.014*row, .078,
                                       LACQUER, 4, math.radians(202), math.radians(338), 1.03)))
    mesh.add(combine(*[tube([(x,.248-abs(x)*.35,.735),(x,.222-abs(x)*.35,.525)], .007, GOLD,
                            sides=4) for x in (-.09,0,.09)]))
    # Hanging shoulder guards and red sleeves.
    for sign in (-1, 1):
        plates = []
        for row in range(4):
            z, out = .790-.060*row, sign*(.232+.022*row)
            plates.append(slab((out,.040,z-.024), .026, .190+.008*row, .062,
                               (LACQUER, CLOTH)[row % 2], yaw=0.0, pitch=0.0, bevel=.006))
        mesh.add(combine(ball((sign*.215,.038,.785), .072, shade(LACQUER,1.3), ry=.092, rz=.036,
                              segments=8, rings=3)))
        mesh.add(combine(*plates))
        wrist = (.287,.120,.468) if sign > 0 else (.290,.088,.415)
        mesh.add(tube([(sign*.222,.036,.715),(sign*.278,.046,.555),(sign*wrist[0],*wrist[1:])],
                      [.082,.070,.060], CLOTH, sides=8, tones=(1.05,.9)))
        mesh.add(tube([(sign*wrist[0]*.985,wrist[1]*.80,wrist[2]+.035),(sign*wrist[0]*1.01,*wrist[1:])],
                      [.066,.060], LACQUER, sides=8))
    for part in _kabuto():
        mesh.add(part)
    for part in _heater_shield(-.330, .215, .520):
        mesh.add(part)
    return mesh


def build_armored_brute_risen(color: Color, accent: Color | None = None) -> Mesh:
    return build_armored_brute(color, accent, RISEN_EYE)
