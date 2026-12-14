"""Low-poly winged demon for the game's painter renderer; faces local +Y."""
from __future__ import annotations
from game.render3d.geometry import Color, Mesh, shade
from game.render3d.detail_kit import ball, boot, combine, glowing, hand, head, loft, panel, spike, tube


def build_demon(color: Color, accent: Color | None = None) -> Mesh:
    dark = accent or shade(color,.62)
    bone = (226,210,196)
    mesh = Mesh()
    for side in (-1,1):
        hip=(side*.12,-.02,.43); knee=(side*.15,.045,.24); ankle=(side*.15,-.01,.06)
        mesh.add(combine(tube([hip,knee,ankle],[.09,.065,.05],shade(color,.9),sides=7),
                         boot(ankle,shade(color,.64),size=.95,sole=(42,32,30)),
                         *[spike((side*.15 + k*.035,.12,.03),
                                 (side*.15 + k*.037,.18,.012), .011,bone,sides=3)
                           for k in (-1,0,1)]))
    mesh.add(loft([(.38,.17,.12),(.49,.18,.13),(.62,.215,.15),(.75,.24,.15),
                   (.83,.205,.12),(.89,.12,.09)],color,sides=9,
                  tones=(.85,.94,1.01,1.06,1.03)))
    # Three armour-like rib bands, just like the original, now contoured.
    mesh.add(combine(*[tube([(-.16 + i*.012,.135,.53+i*.09),
                            (0,.17,.51+i*.09),(.16-i*.012,.135,.53+i*.09)],
                           [.018,.022,.018],shade(dark,1.1),sides=5)
                       for i in range(3)]))
    for side in (-1,1):
        sh=(side*.23,0,.80); el=(side*.29,.03,.60); wr=(side*.32,.11,.43)
        mesh.add(combine(ball(sh,.072,shade(color,1.04),segments=6,rings=3),
                         tube([sh,el,wr],[.068,.052,.04],shade(color,.94),sides=7),
                         hand(wr,(side*.16,.5,-1),color,size=.95,claws=bone),
                         spike((side*.31,.03,.60),(side*.38,-.03,.70),.039,
                               shade(dark,1.25),sides=4)))
    # Wing membranes are two-sided to survive backface culling. Ribs and
    # scalloped edges are kept in one editable part per wing.
    for side in (-1,1):
        base=(side*.16,-.13,.78); joint=(side*.40,-.17,1.00)
        tip=(side*.75,-.20,1.18)
        fingers=[(side*.72,-.22,.97),(side*.70,-.20,.76),
                 (side*.55,-.17,.58),(side*.26,-.14,.54)]
        wing=[tube([base,joint,tip],[.041,.028,.008],shade(dark,1.18),sides=5)]
        for pt in fingers:
            wing.append(tube([joint,pt],[.018,.004],shade(dark,1.12),sides=4,
                             caps=False))
        points=[tip]+fingers+[base]
        for a,b in zip(points,points[1:]):
            wing.append(panel([joint,a,b],shade(dark,.78)))
        mesh.add(combine(*wing))
    mesh.add(tube([(0,0,.84),(0,.025,.96)],[.072,.06],color,sides=7))
    mesh.add(head((0,.025,1.04),.145,shade(color,1.02),style='gaunt',
                  eyes=(255,220,120),pupil=None,glow_eyes=True,
                  jaw_drop=.016,ears='none'))
    for side in (-1,1):
        mesh.add(combine(tube([(side*.105,.015,1.13),(side*.18,-.015,1.24),
                               (side*.21,-.065,1.37),(side*.15,-.10,1.45)],
                              [.05,.041,.025,.003],bone,sides=6,caps=False),
                         spike((side*.11,.07,1.15),(side*.17,.10,1.22),.025,
                               shade(dark,1.2),sides=4)))
    mesh.add(combine(*[spike((x,.153,.985),(x,.16,.954),.011,bone,sides=3)
                       for x in (-.055,-.018,.018,.055)]))
    mesh.add(combine(tube([(0,-.13,.43),(0,-.30,.40),(.06,-.46,.45),(.12,-.57,.52)],
                          [.045,.036,.025,.013],shade(dark,.95),sides=6,caps=False),
                     spike((.12,-.57,.52),(.17,-.66,.59),.045,shade(dark,.8),sides=4)))
    return mesh
