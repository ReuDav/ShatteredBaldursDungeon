from __future__ import annotations

import math

from game.render3d.detail_kit import ball, boot, combine, glowing, hand, loft, panel, shell, tube
from game.render3d.geometry import Color, Face, Mesh, shade


def build_succubus(color: Color, accent: Color | None = None) -> Mesh:
    """Blue-haired adult succubus. Parts are built in +Y then turned to -Y."""
    skin = (177, 172, 174)
    cloth = (32, 30, 37)
    hem = (57, 50, 67)
    blue = (49, 86, 184)
    cobalt = (69, 115, 219)
    ink = (31, 54, 123)
    mesh = Mesh()

    def add(part):
        mesh.add(part.rotated_z(math.pi))

    for side in (-1, 1):
        x = .099 * side
        add(combine(boot((x, .013, .103), cloth, size=.77),
                    loft([(.055,.051,.062,x,.017),(.123,.053,.056,x,.006),
                          (.179,.057,.054,x,.001)], cloth, sides=8, tones=(.89,1.02)),
                    loft([(.171,.058,.055,x,.001),(.191,.057,.054,x,.001)], hem, sides=8)))
        add(tube([(x,.006,.144),(x + side*.003,.016,.26),(side*.093,-.012,.414)],
                 [.043,.054,.059], skin, sides=7))

    # The skirt has a soft rear curve and broad faceted pleats on the lower rows.
    skirt = loft([(.408,.194,.147,0,-.004),(.428,.192,.148,0,-.007),
                  (.475,.176,.142,0,-.023),(.531,.149,.111,0,-.014),
                  (.563,.139,.105,0,-.008)], cloth, sides=16,
                 tones=(1.28,1.09,.95,1.43))
    add(Mesh([(x*(1 + .05*(-1)**i*max(0.,(.532-z)/.124)),
               y*(1 + .04*(-1)**i*max(0.,(.532-z)/.124)),z)
              for i,(x,y,z) in enumerate(skirt.vertices)], skirt.faces))

    # Midriff and upper torso share the same gray base as the face and limbs.
    torso = loft([(.548,.132,.099,0,-.006),(.606,.117,.087),(.660,.124,.101),
                  (.684,.133,.110),(.728,.150,.110),(.796,.165,.110),
                  (.846,.167,.106),(.880,.159,.101),(.929,.140,.072,0,-.014),
                  (.958,.060,.049,0,-.016),(1.018,.051,.044,0,-.010)], skin, sides=16)
    bands = [skin,skin,shade(cloth,1.30),cloth,cloth,shade(cloth,.98),
             shade(cloth,1.06),skin,skin,skin]
    # Replace the dark center wedge above the top with the same skin color;
    # the lower front band stays black to preserve coverage.
    torso_faces = []
    for i, face in enumerate(torso.faces):
        band, seg = divmod(i, 16)
        base = bands[band] if band < len(bands) else skin
        if band in (5, 6) and seg in (3, 4):
            base = skin
        torso_faces.append(Face(face.indices, base, face.glow))
    add(Mesh(torso.vertices, torso_faces))
    # Paired rounded forms: upper faces use the same skin color as the rest
    # of the body, with the lower half kept covered by the black top.
    for side in (-1, 1):
        bust = ball((side*.102,.111,.789), .100, cloth, segments=14, rings=8)
        colored = [Face(f.indices, skin if sum(bust.vertices[i][2] for i in f.indices)
                        / len(f.indices) >= .789 else cloth, f.glow)
                   for f in bust.faces]
        add(Mesh(bust.vertices, colored))
    for side in (-1, 1):
        sh=(side*.168,-.016,.899); el=(side*.222,-.010,.714); wr=(side*.229,.022,.549)
        add(tube([sh,(side*.199,-.012,.832),el,(side*.231,.005,.635),wr],
                 [.055,.047,.033,.035,.025], skin, sides=7))
        add(tube([sh,(side*.199,-.012,.832)],[.065,.056],cloth,sides=8))
        add(combine(tube([(side*.229,.019,.574),wr],[.031,.028],hem,sides=6),
                    hand(wr,(-side*.10,.24,-1),skin,size=.62,fingers=3,spread=.15)))

    # Faceted cheeks and chin, white eye shapes with no lashes or brows.
    add(loft([(.998,.043,.045,0,.017),(1.028,.077,.073,0,.016),
              (1.081,.109,.101,0,.003),(1.131,.123,.114),
              (1.183,.122,.111,0,-.002),(1.229,.103,.094,0,-.010),
              (1.263,.048,.056,0,-.019)], skin, sides=12, phase=math.pi/12))
    add(loft([(1.069,.019,.012,0,.112),(1.083,.022,.018,0,.125),
              (1.126,.010,.008,0,.112)],skin,sides=6))
    for side in (-1,1):
        eye=[(.026,.115,1.119),(.044,.120,1.135),(.079,.099,1.139),
             (.084,.093,1.131),(.065,.109,1.117),(.045,.121,1.114)]
        add(glowing(panel([(side*x,y+.007,z) for x,y,z in eye],(255,255,255)),.36))
    add(panel([(-.028,.109,1.049),(-.011,.118,1.055),(0,.121,1.051),
               (.011,.118,1.055),(.028,.109,1.049),(0,.121,1.040)], (159,59,80)))

    # Choppy blue emo cut: swept fringe across the forehead, one long pointed
    # side lock, and a short, segmented nape. A lighter streak follows the sweep.
    add(loft([(1.194,.132,.122,0,-.010),(1.245,.145,.129,.003,-.014),
              (1.285,.136,.116,-.008,-.019),(1.323,.097,.087,-.020,-.023),
              (1.340,.034,.046,-.026,-.022)], blue,sides=12,
             tones=(.94,1.05,1.14,1.2),cap_bottom=False))
    add(shell([(1.026,.118,.100,-.001,-.030),(1.087,.151,.128,-.003,-.028),
               (1.181,.155,.134,-.002,-.024),(1.258,.137,.120,-.003,-.019)],
              blue,opening=2.05,sides=11,tones=(.81,.97,1.08),inner=ink))
    add(panel([(-.133,.075,1.266),(-.077,.123,1.299),(.014,.138,1.282),
               (.075,.126,1.261),(.130,.101,1.224),(.151,.084,1.127),
               (.129,.097,1.052),(.101,.122,1.154),(.049,.148,1.162),
               (-.008,.148,1.179),(-.054,.130,1.203),(-.095,.112,1.208),
               (-.143,.087,1.178)],blue,thickness=.012))
    for points,tone in [([(-.116,.122,1.257),(-.071,.137,1.282),(.009,.146,1.262),
                          (.065,.151,1.227),(.112,.131,1.174),(.068,.154,1.199),
                          (.007,.155,1.230)],cobalt),
                        ([(.104,.128,1.230),(.136,.112,1.205),(.148,.102,1.143),
                          (.129,.114,1.091),(.126,.126,1.151)],shade(cobalt,.86)),
                        ([(-.136,.028,1.237),(-.155,.043,1.157),(-.113,.075,1.105),
                          (-.130,.082,1.172)],ink)]:
        add(panel(points,tone))
    return mesh
