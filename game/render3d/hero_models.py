"""The four playable classes, drawn to match armor_models and the weapons.

The rig is unchanged: torso, head, arms and legs keep their pivots, the palm
stays 0.47 below the shoulder and the head keeps the size the helmet was cut
for, so every animation, grip and helmet fits as before.

Under a suit of armour the torso itself is not drawn at all; only what shows
is: the skirt, and the class's gear on the back.  Colours come from
``classes.py`` (``color`` and ``accent``).
"""
from __future__ import annotations

from game.render3d.armor_models import _loft, _robes, _slab, _stud
from game.render3d.helmet_models import CLOSED
from game.render3d.hero_suits import GOWNS, LIMBS, dye
from game.render3d.geometry import Face, Mesh, shade

SKIN, SKIN_DARK = (222, 180, 140), (196, 150, 114)
LEATHER, LEATHER_DARK = (104, 72, 46), (62, 44, 32)
STEEL, STEEL_LIGHT = (164, 168, 178), (208, 212, 220)
GOLD = (206, 172, 72)
CUT = 0.045

SHOULDER = {-1: (-0.235, -0.01, 0.84), 1: (0.235, -0.01, 0.84)}
HIP = {-1: (-0.115, 0.0, 0.46), 1: (0.115, 0.0, 0.46)}

# hair, sleeve, bracer, glove, trousers, boots; None takes color / accent.
_LOOK = {
    "harcos": dict(hair=(46, 38, 40), bracer=STEEL, glove=LEATHER_DARK,
                   legs=(84, 72, 62), boots=(74, 54, 40), knee=STEEL),
    "koborlo": dict(hair=(82, 56, 38), bracer=LEATHER, glove=LEATHER_DARK,
                    legs=(92, 78, 56), boots=(82, 58, 38), knee=None),
    "varazslo": dict(hair=(206, 208, 220), bracer=GOLD, glove=SKIN,
                     legs=(58, 50, 84), boots=(70, 52, 86), knee=None),
    "zsivany": dict(hair=(48, 36, 32), bracer=(96, 62, 42), glove=(70, 48, 36),
                    legs=(66, 54, 46), boots=(52, 38, 30), knee=None),
}


def _quad(points, color, tone=1.0, glow=0.0) -> Mesh:
    return Mesh(list(points), [Face(tuple(range(len(points))),
                                    shade(color, tone), glow)])


# --- head --------------------------------------------------------------------

def head(kind: str, has_helm: bool = False, bulky: bool = False,
         closed: bool = False) -> Mesh:
    """Face plus headgear, always as two editor parts.

    ``bulky`` moves the sorceress's long hair out over a suit of armour.  Under
    a ``closed`` helmet only the neck is drawn: a face nobody can see would
    shine through between the plates.
    """
    look = _LOOK.get(kind, _LOOK["harcos"])
    hair = look["hair"]
    face = Mesh()
    face.add(_loft([(0.835, 0.052, 0.052), (0.915, 0.050, 0.050)], [SKIN_DARK],
                   top=False, bottom=False))
    if closed:
        whole = Mesh()
        whole.add(face)
        whole.add(Mesh())
        return whole
    # Skull; the band with the eyes is left open in front and tiled below.
    chin = 0.050 if kind == "varazslo" else 0.066
    # Mask, beard or stubble colours the jaw itself: a second shell laid over it
    # would let the chin shine through.
    jaw = {"zsivany": (104, 62, 42), "harcos": (156, 120, 98),
           "koborlo": hair}.get(kind, SKIN)
    face.add(_loft([(0.895, chin, 0.076, 0.0, -0.012), (0.950, 0.112, 0.112)],
                   [jaw], cut=CUT, top=False))
    face.add(_loft([(0.950, 0.112, 0.112), (1.035, 0.126, 0.122)], [SKIN],
                   cut=CUT, top=False, bottom=False, skip=(0,)))
    # No crown: hair, hat, hood or helmet always covers it, and a hidden skull
    # would only shine through between their faces.
    for sign in (-1, 1):
        # Half of the face front, then an eye and a brow centred on it, so the
        # painter's sort keeps the eye in front from every angle.
        low, high = sorted((0.0, sign * 0.067)), sorted((0.0, sign * 0.081))
        face.add(_quad([(low[0], -0.112, 0.950), (low[1], -0.112, 0.950),
                        (high[1], -0.122, 1.035), (high[0], -0.122, 1.035)],
                       SKIN, 0.96))
        x = sign * 0.044
        face.add(_quad([(x - 0.017, -0.124, 0.984), (x + 0.017, -0.124, 0.984),
                        (x + 0.017, -0.126, 1.008), (x - 0.017, -0.126, 1.008)],
                       (186, 104, 255) if kind == "varazslo" else (34, 28, 30),
                       glow=0.6 if kind == "varazslo" else 0.0))
        inner, outer = (-0.021, 0.021) if sign > 0 else (0.021, -0.021)
        brow = sorted(((x + inner, 1.014), (x + outer, 1.021)))
        face.add(_quad([(brow[0][0], -0.128, brow[0][1]),
                        (brow[1][0], -0.128, brow[1][1]),
                        (brow[1][0], -0.129, brow[1][1] + 0.011),
                        (brow[0][0], -0.129, brow[0][1] + 0.011)],
                       (92, 84, 104) if kind == "varazslo" else hair, 0.9))
    face.add(_loft([(0.962, 0.015, 0.014, 0.0, -0.124),
                    (1.008, 0.009, 0.006, 0.0, -0.121)], [SKIN_DARK],
                   bottom=False))
    if kind == "varazslo":
        # Lips, then two long locks falling over the chest.
        face.add(_quad([(-0.020, -0.114, 0.940), (0.020, -0.114, 0.940),
                        (0.015, -0.116, 0.951), (-0.015, -0.116, 0.951)],
                       (184, 82, 92)))
        out = 0.080 if bulky else 0.012
        for sign in (-1, 1):
            face.add(_loft([(0.640, 0.010, 0.008, sign * 0.060, -0.150 - out),
                            (0.740, 0.028, 0.018, sign * 0.066, -0.148 - out),
                            (0.870, 0.030, 0.022, sign * 0.082, -0.128 - out * 0.7),
                            (0.955, 0.022, 0.030, sign * 0.112, -0.080),
                            (1.046, 0.022, 0.034, sign * 0.112, -0.080)],
                           [shade(hair, 0.84), hair, shade(hair, 0.92), hair]))
            if not has_helm:
                # Long pointed ear, reaching out past the hood.
                face.add(_loft([(0.968, 0.026, 0.010, sign * 0.138, -0.050),
                                (1.004, 0.034, 0.012, sign * 0.170, -0.046),
                                (1.060, 0.004, 0.004, sign * 0.246, -0.010)],
                               [SKIN, SKIN]))
    elif kind == "zsivany":
        # Mask drawn up over the nose.
        face.add(_loft([(0.944, 0.119, 0.121), (0.980, 0.123, 0.126)],
                       [(122, 74, 48)], cut=CUT, top=False, bottom=False))
    elif kind == "koborlo":
        # Close-cropped beard and moustache.
        face.add(_loft([(0.880, 0.040, 0.030, 0.0, -0.082),
                        (0.915, 0.088, 0.052, 0.0, -0.068),
                        (0.958, 0.119, 0.062, 0.0, -0.058)], [hair, hair]))
    else:
        # Stubble along the jaw and an old scar on the cheek.
        face.add(_quad([(0.066, -0.121, 0.958), (0.073, -0.121, 0.960),
                        (0.060, -0.128, 1.012), (0.054, -0.128, 1.010)],
                       (166, 62, 54)))

    gear = Mesh()
    cap = _loft([(1.030, 0.134, 0.128, 0.0, 0.008), (1.105, 0.122, 0.118, 0.0,
                                                     0.010),
                 (1.158, 0.074, 0.074, 0.0, 0.014)], [hair, hair], cut=CUT)
    nape = _loft([(0.915, 0.086, 0.020, 0.0, 0.104),
                  (1.045, 0.126, 0.034, 0.0, 0.102)], [shade(hair, 0.86)])
    if has_helm:
        pass                            # the helmet covers the hair and the nape
    elif kind == "varazslo":
        _sorceress_hood(gear, hair)
    elif kind == "koborlo":
        _hood(gear, (74, 104, 60), (50, 72, 44), (120, 142, 88))
    elif kind == "zsivany":
        _hood(gear, (100, 72, 52), (72, 50, 38), None)
    else:
        # Short dark hair swept up at the front.
        gear.add(cap)
        gear.add(nape)
        for x, y, z in ((-0.062, -0.104, 1.165), (0.006, -0.112, 1.186),
                        (0.066, -0.098, 1.170)):
            gear.add(_loft([(1.075, 0.042, 0.036, x, y + 0.012),
                            (z, 0.010, 0.012, x * 1.1, y + 0.020)], [hair]))
    whole = Mesh()
    whole.add(face)
    whole.add(gear)
    return whole


def _sorceress_hood(gear: Mesh, hair) -> None:
    cloth, dark = (108, 74, 164), (78, 54, 124)
    # Wide hood, open in front and closed above the brow.
    gear.add(_loft([(0.868, 0.140, 0.108, 0.0, 0.046),
                    (0.960, 0.166, 0.148, 0.0, 0.020),
                    (1.056, 0.162, 0.152, 0.0, 0.010)], [dark, cloth],
                   cut=0.055, skip=(0,), top=False, bottom=False))
    gear.add(_loft([(1.050, 0.164, 0.156, 0.0, 0.006),
                    (1.074, 0.162, 0.156, 0.0, 0.006),
                    (1.158, 0.112, 0.126, 0.0, 0.022),
                    (1.232, 0.020, 0.044, 0.0, 0.070)],
                   [dark, cloth, cloth], cut=0.052))
    # Hair parted under the brow, and a gold hem round the opening.
    gear.add(_loft([(1.024, 0.104, 0.012, 0.0, -0.118),
                    (1.054, 0.098, 0.012, 0.0, -0.118)], [hair]))
    gear.add(_loft([(1.050, 0.116, 0.010, 0.0, -0.156),
                    (1.072, 0.114, 0.010, 0.0, -0.158)], [GOLD]))
    for sign in (-1, 1):
        gear.add(_loft([(0.880, 0.011, 0.012, sign * 0.112, -0.078),
                        (0.960, 0.012, 0.013, sign * 0.134, -0.116),
                        (1.056, 0.013, 0.013, sign * 0.126, -0.136)],
                       [GOLD, GOLD]))


def _hood(gear: Mesh, cloth, dark, trim) -> None:
    """Deep pointed hood, open in front and closed above the brow."""
    gear.add(_loft([(0.880, 0.126, 0.112, 0.0, 0.034),
                    (0.960, 0.158, 0.146, 0.0, 0.012),
                    (1.036, 0.160, 0.156, 0.0, 0.004)],
                   [dark, cloth], cut=0.050, skip=(0,), top=False,
                   bottom=False))
    gear.add(_loft([(1.030, 0.162, 0.160, 0.0, 0.000),
                    (1.056, 0.160, 0.160, 0.0, 0.000),
                    (1.140, 0.118, 0.128, 0.0, 0.016),
                    (1.205, 0.030, 0.052, 0.0, 0.058)],
                   [dark, cloth, cloth], cut=0.050))
    edge = trim or dark
    if trim is not None:
        gear.add(_loft([(1.028, 0.114, 0.010, 0.0, -0.158),
                        (1.050, 0.112, 0.010, 0.0, -0.160)], [edge]))
    for sign in (-1, 1):
        gear.add(_loft([(0.905, 0.012, 0.014, sign * 0.092, -0.092),
                        (1.040, 0.012, 0.014, sign * 0.126, -0.130)], [edge]))


# --- limbs -------------------------------------------------------------------

def arm(kind: str, sign: int, color, accent) -> Mesh:
    """Arm hanging from its shoulder pivot; the palm is at z = -0.47."""
    look = _LOOK.get(kind, _LOOK["harcos"])
    sleeve = color if kind == "harcos" else accent
    mesh = Mesh()
    mesh.add(_loft([(-0.235, 0.045, 0.049), (-0.055, 0.057, 0.055),
                    (0.022, 0.036, 0.040, -0.014 * sign, 0.0)], [shade(sleeve, 0.94), sleeve]))
    if kind == "varazslo":
        # Wide bell sleeve with a gold hem.
        mesh.add(_loft([(-0.385, 0.066, 0.076), (-0.362, 0.065, 0.074),
                        (-0.200, 0.048, 0.050)], [GOLD, sleeve]))
    else:
        mesh.add(_loft([(-0.395, 0.041, 0.044), (-0.225, 0.053, 0.055)],
                       [look["bracer"]]))
        if kind == "harcos":
            mesh.add(_loft([(-0.248, 0.059, 0.061), (-0.216, 0.059, 0.061)],
                           [GOLD]))
    glove = look["glove"]
    mesh.add(_loft([(-0.475, 0.030, 0.036), (-0.435, 0.040, 0.046),
                    (-0.380, 0.034, 0.038)], [glove, glove]))
    return mesh


def leg(kind: str, sign: int, color, accent) -> Mesh:
    """Leg from its hip pivot; the sole rests just above the floor."""
    look = _LOOK.get(kind, _LOOK["harcos"])
    boots = look["boots"]
    mesh = Mesh()
    mesh.add(_loft([(-0.250, 0.050, 0.056), (0.0, 0.062, 0.070)],
                   [look["legs"]], bottom=False))
    mesh.add(_loft([(-0.400, 0.050, 0.056), (-0.225, 0.061, 0.068)], [boots],
                   bottom=False))
    mesh.add(_loft([(-0.452, 0.056, 0.088, 0.0, -0.026),
                    (-0.425, 0.056, 0.086, 0.0, -0.026),
                    (-0.370, 0.046, 0.054, 0.0, -0.002)],
                   [shade(boots, 0.6), boots]))
    if look["knee"] is not None:
        mesh.add(_loft([(-0.270, 0.036, 0.014, 0.0, -0.066),
                        (-0.215, 0.048, 0.016, 0.0, -0.072),
                        (-0.165, 0.030, 0.012, 0.0, -0.064)],
                       [look["knee"], STEEL_LIGHT]))
    else:
        mesh.add(_loft([(-0.248, 0.066, 0.073), (-0.215, 0.066, 0.073)],
                       [shade(boots, 1.35)]))
    return mesh


# --- torso -------------------------------------------------------------------

def _tunic(mesh: Mesh, kind: str, color, accent) -> None:
    """The class's own clothes, worn when no armour covers them."""
    main = color if kind == "harcos" else accent
    levels = [(0.400, 0.196, 0.128), (0.530, 0.174, 0.114),
              (0.710, 0.204, 0.134), (0.850, 0.172, 0.108)]
    if kind == "varazslo":
        levels = [(0.400, 0.190, 0.128), (0.530, 0.150, 0.106),
                  (0.710, 0.180, 0.128), (0.850, 0.158, 0.102)]
    tints = [shade(main, 0.86), main, main]
    # The front is tiled in columns: ``seams`` gives the x of each seam at
    # every level.  Straps and panels are cut into the cloth, so they cannot
    # sink behind it when the hero turns.
    if kind == "harcos":
        seams = ((0.118, 0.150), (0.062, 0.112), (-0.026, 0.026),
                 (-0.112, -0.060))
        columns = (main, LEATHER, main)
    elif kind == "koborlo":
        seams = ((-0.036, 0.036), (-0.034, 0.034), (-0.044, 0.044),
                 (-0.066, 0.066))
        columns = (LEATHER, shade(main, 1.25), LEATHER)
    elif kind == "varazslo":
        seams = ((-0.044, -0.030, 0.030, 0.044), (-0.040, -0.026, 0.026, 0.040),
                 (-0.054, -0.038, 0.038, 0.054), (-0.076, -0.058, 0.058, 0.076))
        columns = (main, GOLD, (44, 38, 74), GOLD, main)
    else:
        # Jacket wrapped across the chest.
        seams = ((0.040, 0.064), (0.026, 0.050), (-0.020, 0.004),
                 (-0.084, -0.060))
        columns = (main, LEATHER_DARK, shade(main, 1.18))
    mesh.add(_loft(levels, tints, cut=0.045, skip=(0,)))
    front = Mesh()
    for i in range(3):
        rows = []
        for (z, x, y), cuts in zip(levels[i:i + 2], seams[i:i + 2]):
            edge = x - 0.045
            rows.append([(q, -y, z) for q in (-edge, *cuts, edge)])
        for j, tint in enumerate(columns):
            front.add(_quad([rows[0][j], rows[0][j + 1], rows[1][j + 1],
                             rows[1][j]], tint, (0.90, 0.92, 1.0)[i]))
    mesh.add(front)
    slim = 0.026 if kind == "varazslo" else 0.0
    mesh.add(_loft([(0.500, 0.188 - slim, 0.128), (0.545, 0.186 - slim, 0.126)],
                   [GOLD if slim else LEATHER_DARK], cut=0.045))
    mesh.add(_slab(-0.028, 0.028, -0.142, -0.124, 0.496, 0.549,
                   (190, 120, 255) if slim else GOLD))
    if kind == "harcos":
        mesh.add(_stud(0.0, -0.140, 0.700, 0.052, STEEL_LIGHT))
    elif kind == "varazslo":
        # Short gold-hemmed cape over the shoulders, open in front.
        for sign in (-1, 1):
            mesh.add(_loft([(0.735, 0.108, 0.140, sign * 0.206, 0.012),
                            (0.752, 0.107, 0.139, sign * 0.206, 0.012),
                            (0.858, 0.080, 0.112, sign * 0.176, 0.010),
                            (0.900, 0.042, 0.070, sign * 0.124, 0.012)],
                           [GOLD, main, main]))
    elif kind == "zsivany":
        for x in (0.052, 0.096, 0.140):
            mesh.add(_loft([(0.610, 0.004, 0.006, x, -0.142),
                            (0.680, 0.014, 0.008, x, -0.150),
                            (0.725, 0.009, 0.008, x, -0.146)],
                           [STEEL_LIGHT, LEATHER_DARK]))
    mesh.add(_loft([(0.840, 0.108, 0.092), (0.880, 0.094, 0.082)],
                   [shade(main, 0.72)], cut=0.035, bottom=False))


def _skirt(mesh: Mesh, kind: str, color, accent) -> None:
    if kind == "varazslo":
        # Long robe: gold hem and a dark, gold-edged front panel.
        mesh.add(_loft([(0.110, 0.268, 0.246), (0.150, 0.262, 0.240),
                        (0.300, 0.212, 0.172),
                        (0.440, 0.180, 0.128)], [GOLD, accent, accent],
                       cut=0.070))
        mesh.add(_loft([(0.150, 0.058, 0.008, 0.0, -0.244),
                        (0.300, 0.046, 0.008, 0.0, -0.176),
                        (0.440, 0.036, 0.008, 0.0, -0.132)], [GOLD, GOLD]))
        mesh.add(_loft([(0.158, 0.040, 0.008, 0.0, -0.250),
                        (0.300, 0.031, 0.008, 0.0, -0.182),
                        (0.440, 0.023, 0.008, 0.0, -0.138)],
                       [(44, 38, 74)] * 2))
    elif kind == "harcos":
        # Pleated war skirt under a row of studded leather strips.
        mesh.add(_loft([(0.285, 0.212, 0.158), (0.440, 0.190, 0.126)],
                       [accent], cut=0.050))
        for x in (-0.110, 0.0, 0.110):
            for side in (-1, 1):
                mesh.add(_loft([(0.262, 0.032, 0.008, x, side * 0.168),
                                (0.440, 0.036, 0.008, x, side * 0.132)],
                               [LEATHER]))
    elif kind == "koborlo":
        mesh.add(_loft([(0.300, 0.216, 0.160), (0.330, 0.210, 0.154),
                        (0.440, 0.190, 0.126)], [shade(accent, 0.72), accent],
                       cut=0.050))
    else:
        # Short jacket tails, longer on one side.
        mesh.add(_loft([(0.330, 0.200, 0.142), (0.440, 0.190, 0.126)],
                       [accent], cut=0.050))
        mesh.add(_loft([(0.190, 0.040, 0.010, 0.120, -0.158),
                        (0.440, 0.066, 0.010, 0.104, -0.136)],
                       [shade(accent, 0.74)]))


def _back(mesh: Mesh, kind: str, accent, back: float, cape: bool,
          scarf: bool = True) -> None:
    """Gear behind the shoulders; ``back`` is the surface it rests on."""
    if kind == "harcos" and scarf:
        # Red scarf wrapped round the neck.
        wide = 0.030 if back > 0.2 else 0.0
        mesh.add(_loft([(0.846, 0.136 + wide, 0.122 + wide, 0.0, -0.004),
                        (0.884, 0.146 + wide, 0.132 + wide, 0.0, -0.006),
                        (0.926, 0.112 + wide, 0.104 + wide)],
                       [(140, 40, 34), (172, 54, 44)], cut=0.045,
                       top=(70, 26, 26)))
    if kind == "harcos" and cape:
        red = (156, 46, 38)
        mesh.add(_loft([(0.330, 0.200, 0.009, 0.0, back + 0.075),
                        (0.360, 0.198, 0.009, 0.0, back + 0.068),
                        (0.700, 0.176, 0.009, 0.0, back + 0.012),
                        (0.880, 0.120, 0.009, 0.0, back - 0.050)],
                       [GOLD, red, red]))
    elif kind == "koborlo":
        if cape:
            cloak = shade(accent, 0.86)
            mesh.add(_loft([(0.200, 0.205, 0.009, 0.0, back + 0.092),
                            (0.700, 0.178, 0.009, 0.0, back + 0.012),
                            (0.880, 0.124, 0.009, 0.0, back - 0.050)],
                           [cloak, accent]))
        # Quiver slung toward the draw hand, three fletched arrows in it.
        y = back + 0.062
        mesh.add(_loft([(0.480, 0.036, 0.034, -0.030, y + 0.016),
                        (0.800, 0.048, 0.042, 0.080, y),
                        (0.835, 0.053, 0.047, 0.092, y)],
                       [LEATHER, (150, 108, 66)], top=(40, 30, 26)))
        for dx, dy, h in ((-0.022, -0.012, 0.955), (0.020, 0.012, 0.985),
                          (0.018, -0.018, 0.940)):
            mesh.add(_loft([(h - 0.075, 0.005, 0.016, 0.106 + dx, y + dy),
                            (h, 0.005, 0.016, 0.124 + dx, y + dy)],
                           [(226, 220, 200) if dy < 0 else (196, 62, 44)]))
    elif kind == "zsivany":
        # Scarf end and two short blades crossed over the belt.
        if cape:
            mesh.add(_loft([(0.560, 0.030, 0.007, -0.070, back + 0.070),
                            (0.720, 0.044, 0.007, -0.046, back + 0.026),
                            (0.890, 0.056, 0.007, 0.0, back - 0.046)],
                           [(92, 52, 40), (112, 64, 48)]))
        for sign in (-1, 1):
            y = back + 0.012 + 0.012 * (sign > 0)
            mesh.add(_loft([(0.400, 0.012, 0.009, sign * 0.120, y),
                            (0.540, 0.020, 0.010, sign * -0.020, y)],
                           [LEATHER_DARK]))
            mesh.add(_loft([(0.540, 0.012, 0.009, sign * -0.022, y),
                            (0.605, 0.010, 0.009, sign * -0.086, y)],
                           [STEEL_LIGHT]))


def torso(models, kind: str, color, accent, armor_key) -> Mesh:
    mesh = Mesh()
    builder = models._armor_builder(armor_key)
    stem, look = models.worn_stem(armor_key)
    coat = stem in GOWNS
    if not coat:
        # A long coat hides whatever would hang at the hips.
        _skirt(mesh, kind, color, accent)
    if builder is None:
        _tunic(mesh, kind, color, accent)
        _back(mesh, kind, accent, 0.146, True)
    else:
        if stem == "robes" and kind == "varazslo" and not look:
            # She wears the travelling coat in her own colours.
            mesh.add(_robes(shade(accent, 1.06), shade(accent, 0.72),
                            (44, 38, 74), hood=False))
        else:
            mesh.add(builder())
        # Fur and the travelling coat close too high for a scarf; heroic
        # armour brings a back of its own and leaves only the quiver.
        if not stem.startswith("hero_"):
            _back(mesh, kind, accent, 0.226, not coat, stem not in ("robes", "hide"))
        elif kind == "koborlo":
            _back(mesh, kind, accent, 0.250, False)
    return mesh


# --- registry ----------------------------------------------------------------

def install(models) -> None:
    """Swap the hero rig in; call once, after the armour."""
    fallback = (66, 72, 100)
    parts_cache, gear_cache = {}, {}

    def hero_head(kind, has_helm=False):
        return head(kind, has_helm)

    def hero_arm(sign, color, accent, kind="harcos"):
        return arm(kind, sign, color, accent)

    def hero_leg(sign, color, accent, kind="harcos"):
        return leg(kind, sign, color, accent)

    def hero_torso(kind, color, accent, armor_key):
        return torso(models, kind, color, accent, armor_key)

    def build_player_parts(sprite, color, accent=None, armor_key=None,
                           shield_key=None, helm_key=None):
        """Return the hero's rig: named meshes plus their attachment points."""
        key = (sprite, tuple(color), tuple(accent) if accent else None,
               armor_key, shield_key, helm_key)
        cached = parts_cache.get(key)
        if cached is not None:
            return cached
        kind = sprite[7:] if sprite.startswith("player_") else "harcos"
        if kind not in _LOOK:
            kind = "harcos"
        accent = accent or fallback
        armored = models._armor_builder(armor_key) is not None
        skull = head(kind, bool(helm_key), armored,
                     models.worn_stem(helm_key)[0] in CLOSED)
        helm = models._helm_builder(helm_key)
        if helm is not None:
            skull.add(helm(), offset=(0.0, 0.0, 0.90))
        left = arm(kind, -1, color, accent)
        shield = models._shield_overlay(shield_key)
        if shield is not None:
            # The shield rides the left forearm and swings with it.
            left.add(shield.translated((0.235, 0.0, -0.84)))
        parts = {
            "torso": (torso(models, kind, color, accent, armor_key),
                      (0.0, 0.0, 0.0)),
            "head": (skull, (0.0, 0.0, 0.0)),
            "arm_l": (left, SHOULDER[-1]),
            "arm_r": (arm(kind, 1, color, accent), SHOULDER[1]),
            "leg_l": (leg(kind, -1, color, accent), HIP[-1]),
            "leg_r": (leg(kind, 1, color, accent), HIP[1]),
        }
        outfit = models.worn_stem(armor_key)[0]
        if outfit.startswith("hero_") and armored:
            sleeve = color if kind == "harcos" else accent
            own_arm, own_leg = LIMBS.get(outfit, (None, None))
            if own_arm is not None:
                left = own_arm(-1)
                if shield is not None:
                    left.add(shield.translated((0.235, 0.0, -0.84)))
                for name, mesh in (("arm_l", left), ("arm_r", own_arm(1)), ("leg_l", own_leg(-1)), ("leg_r", own_leg(1))):
                    parts[name] = mesh, parts[name][1]
            for name, (mesh, place) in list(parts.items()) if own_arm is None else ():
                if name == "head" and helm is None:
                    parts[name] = dye(mesh, outfit), place
                elif name != "torso" and (name != "arm_l" or shield is None):
                    parts[name] = dye(mesh, outfit, None if name.startswith("leg") else sleeve, name.startswith("leg")), place
            if shield is not None and own_arm is None:              # the shield keeps its own colours
                left = dye(arm(kind, -1, color, accent), outfit, sleeve)
                left.add(shield.translated((0.235, 0.0, -0.84)))
                parts["arm_l"] = left, parts["arm_l"][1]
        parts_cache[key] = parts
        return parts

    def build_player_geared(sprite, color, accent=None, armor_key=None,
                            shield_key=None, helm_key=None):
        """The same rig in its rest pose, merged into one mesh."""
        key = (sprite, tuple(color), tuple(accent) if accent else None,
               armor_key, shield_key, helm_key)
        cached = gear_cache.get(key)
        if cached is None:
            cached = Mesh()
            for mesh, offset in build_player_parts(
                    sprite, color, accent, armor_key, shield_key,
                    helm_key).values():
                cached.add(mesh, offset=offset)
            gear_cache[key] = cached
        return cached

    def static(sprite):
        def build(color, accent=None):
            mesh = Mesh()
            for part, offset in build_player_parts(sprite, color,
                                                   accent).values():
                mesh.add(part, offset=offset)
            return mesh
        return build

    models._hero_head, models._hero_torso = hero_head, hero_torso
    models._hero_arm, models._hero_leg = hero_arm, hero_leg
    models.build_player_parts = build_player_parts
    models.build_player_geared = build_player_geared
    for name in ("harcos", "gladiator", "kensai", "koborlo", "varazslo",
                 "zsivany", "bergyilkos", "szabadfuto"):
        models._BUILDERS[f"player_{name}"] = static(f"player_{name}")
