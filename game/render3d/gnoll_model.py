"""Hunched hyena raider for the Pygame polygon renderer, local +Y forward."""
from __future__ import annotations
import math
from game.render3d.geometry import Color, Mesh, shade
from game.render3d.detail_kit import ball, combine, fringe, glowing, hand, hloft, loft, panel, spike, tube


# Molten red, shared by the gnoll brutes and the necromancer's skeleton.
RAGE_EYE: Color = (255, 46, 34)


def build_gnoll(color: Color, accent: Color | None = None,
                rage_eyes: bool = False) -> Mesh:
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
        mesh.add(combine(panel(ear,shade(fur,.90),thickness=.014),
                         panel([(sign*.106,.052,1.103),(sign*.158,.05,1.095),
                                (sign*.145,.035,1.19)],shade(dark,1.05))))
        if rage_eyes:
            # Bigger, burning eyes under a heavy brow ridge.
            mesh.add(combine(glowing(ball((sign*.097,.182,1.03),.034,RAGE_EYE,ry=.018,
                                          rz=.027,segments=6,rings=3),1.0),
                             tube([(sign*.045,.185,1.052),(sign*.145,.165,1.078)],
                                  .019,shade(dark,.8),sides=4)))
            continue
        mesh.add(combine(ball((sign*.097,.177,1.03),.026,(242,206,92),ry=.016,
                              rz=.022,segments=6,rings=3),
                         ball((sign*.098,.192,1.03),.011,(34,30,28),ry=.005,
                              rz=.013,segments=4,rings=2)))
    for index in range(4):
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
    # Extra markings remain separate editable parts, after original IDs.
    mesh.add(combine(*[ball((x,y,z),.025,shade(dark,.95),ry=.009,rz=.021,
                            segments=4,rings=2)
                       for x,y,z in ((-.12,.140,.64),(.095,.160,.68),(-.065,.152,.56),
                                     (.11,.125,.54),(-.15,-.06,.69),(.13,-.06,.72))]))
    mesh.add(fringe(.445,.174,.12,.095,shade(dark,1.0),count=8,seed=21))
    return mesh


def build_gnoll_brute(color: Color, accent: Color | None = None) -> Mesh:
    """The common gnoll's bigger cousin with burning red eyes."""
    return build_gnoll(color, accent, rage_eyes=True)


def build_armored_brute(color: Color, accent: Color | None = None) -> Mesh:
    """A gnoll brute in scale mail: overlapping steel scales, straps, pauldrons."""
    mesh = build_gnoll((158, 118, 76), accent, rage_eyes=True)
    steel = (134, 142, 154)
    leather = (84, 58, 38)
    # Torso ellipses of build_gnoll, swollen just enough to sit over the fur.
    rows = ((.455,.205,.150,.0), (.525,.212,.160,.012), (.595,.226,.168,.026),
            (.665,.246,.172,.044), (.735,.250,.170,.058))
    parts = [loft([(.40,.200,.145,0,-.008),(.52,.198,.143,0,.01),(.66,.232,.155,0,.042),
                   (.775,.215,.145,0,.062)],shade(steel,.62),sides=10,
                  cap_bottom=False,cap_top=False)]
    count = 14
    for row, (z, rx, ry, cy) in enumerate(rows):
        for index in range(count):
            a = math.tau*(index + .5*(row % 2))/count
            half = math.pi/count*1.06
            def at(angle, height, swell):
                return (math.cos(angle)*rx*swell, cy+math.sin(angle)*ry*swell, height)
            tone = shade(steel, (.86,1.0,1.14)[(index*5+row*3) % 3])
            # A rounded scale: wide at the top, pointed at its free lower edge.
            parts.append(panel([at(a-half,z+.045,1.0),at(a-half*.8,z-.022,1.05),
                                at(a,z-.052,1.08),at(a+half*.8,z-.022,1.05),
                                at(a+half,z+.045,1.0)][::1],tone))
    mesh.add(combine(*parts))
    pads = []
    for sign in (-1,1):
        for step in range(3):
            pads.append(ball((sign*(.215+.030*step),.036,.775-.052*step),
                             .098-.006*step,shade(steel,1.12-.13*step),ry=.105,rz=.046,
                             segments=8,rings=3))
        pads.append(tube([(sign*.10,.19,.80),(sign*.155,.215,.60),(sign*.14,.17,.47)],
                         .016,leather,sides=4))
    mesh.add(combine(*pads))
    mesh.add(combine(loft([(.425,.212,.156,0,-.003),(.468,.214,.158,0,.002)],leather,
                          sides=10,cap_bottom=False,cap_top=False),
                     panel([(-.045,.166,.425),(.045,.166,.425),(.045,.168,.475),
                            (-.045,.168,.475)],(206,170,92),thickness=.012)))
    # Mail skirt of hanging splints below the belt.
    mesh.add(fringe(.425,.205,.150,.13,shade(steel,.9),count=12,seed=5))
    # Bracers.
    mesh.add(combine(*[tube([(sign*.283,.062,.535),(sign*.297,.12,.455 if sign>0 else .40)],
                            [.062,.052],shade(steel,.95),sides=7) for sign in (-1,1)]))
    return mesh
