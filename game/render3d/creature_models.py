"""Detailed humanoid creatures (stage 10 refactor).

Each builder keeps the creature's palette (its own ``color``/``accent`` plus
the fixed tones the old model used) but replaces block limbs with jointed,
tapered anatomy: bent knees and elbows, hands with fingers, boots, sculpted
heads, clothing layers and props.  All of them look down local +Y, the
direction the renderer turns to ``entity.facing``.

Body sections are separate editor parts (legs, torso, neck, each arm, head,
belt, then the creature's own extras) so the model editor can still move and
recolour them one by one.
"""

from __future__ import annotations

import math
import random

from game.render3d.detail_kit import (ball, boot, combine, eye_pair, fringe,
                                      glowing, hand, head, hloft, loft, panel,
                                      ribcage, shell, slab, spike, tube)
from game.render3d.geometry import Color, Face, Mesh, mix, shade

SKIN = (206, 176, 136)
METAL = (150, 152, 158)
WOOD = (96, 68, 40)
GOLD = (204, 164, 74)
LEATHER = (92, 64, 42)
BONE = (212, 204, 176)


# ---------------------------------------------------------------------------
# Shared jointed body
# ---------------------------------------------------------------------------

_ARM_POSES = {
    # (elbow, wrist, hand direction) relative to the shoulder, in body units.
    "down": ((0.035, -0.01, -0.21), (0.045, 0.04, -0.39), (0.0, 0.25, -1.0)),
    "hold": ((0.045, 0.00, -0.20), (0.04, 0.17, -0.25), (0.0, 1.0, -0.15)),
    "forward": ((0.0, 0.20, -0.04), (0.0, 0.40, -0.06), (0.0, 1.0, -0.05)),
    "reach": ((0.07, 0.10, -0.20), (0.06, 0.25, -0.38), (0.0, 0.55, -1.0)),
    "hang": ((0.06, 0.05, -0.24), (0.05, 0.11, -0.48), (0.0, 0.3, -1.0)),
}


def jointed_body(cloth: Color, pants: Color, skin: Color, height: float = 1.0,
                 width: float = 1.0, *, boots: Color | None = (58, 42, 30),
                 sleeves: str = "short", arm_l: str = "down",
                 arm_r: str = "down", hunch: float = 0.0, claws: Color | None = None,
                 head_kw: dict | None = None, belt: Color | None = None,
                 bare_chest: bool = False, toe: float = 0.0) -> tuple[Mesh, dict]:
    """Seven editor parts: legs, torso, neck, left arm, right arm, head, belt.

    Returns the mesh and a dict of anchor points (hands, chest, head top...)
    for the creature's own extras.
    """
    h, w = height, width
    mesh = Mesh()
    rig: dict = {}
    lean = hunch * 0.16  # forward (+Y) shift of the upper body
    # Legs: thigh, bent knee, shin and a boot or bare foot.
    legs = []
    for sign in (-1, 1):
        hip = (sign * 0.105 * w, 0.0, 0.44 * h)
        knee = (sign * 0.115 * w, 0.035 + hunch * 0.04, 0.235 * h)
        ankle = (sign * 0.12 * w, 0.0, 0.065 * h)
        legs.append(tube([hip, knee, ankle], [0.078 * w, 0.058 * w, 0.044 * w],
                         pants, sides=6, tones=(1.0, 0.9)))
        foot_color = boots if boots else skin
        legs.append(boot(ankle, foot_color, size=0.95 * w, toe=toe,
                         sole=shade(foot_color, 0.55) if boots else foot_color))
    mesh.add(combine(*legs))
    # Torso: hips, waist, ribcage and shoulders with a slight chest.
    top = cloth if not bare_chest else skin
    torso = loft([
        (0.40 * h, 0.175 * w, 0.115 * w, 0.0, 0.0),
        (0.50 * h, 0.160 * w, 0.110 * w, 0.0, lean * 0.3),
        (0.62 * h, 0.185 * w, 0.125 * w, 0.0, lean * 0.6 + 0.008),
        (0.74 * h, 0.215 * w, 0.135 * w, 0.0, lean * 0.85 + 0.012),
        (0.83 * h, 0.225 * w, 0.115 * w, 0.0, lean),
        (0.875 * h, 0.13 * w, 0.085 * w, 0.0, lean),
    ], top, sides=8, tones=(0.9, 0.95, 1.0, 1.04, 1.08))
    mesh.add(torso)
    # Neck with trapezius slope.
    neck_base = (0.0, lean, 0.85 * h)
    head_r = 0.142 * (h + w) * 0.5
    head_c = (0.0, lean + hunch * 0.10 + 0.01, 0.965 * h + head_r * 0.95)
    neck = [tube([neck_base, (0.0, head_c[1] - 0.01, head_c[2] - head_r * 0.75)],
                 [0.058 * w, 0.050 * w], skin, sides=6, caps=False)]
    mesh.add(combine(*neck))
    # Arms: shoulder ball, upper arm, elbow, forearm, hand.
    for sign, pose in ((-1, arm_l), (1, arm_r)):
        sh = (sign * 0.235 * w, lean, 0.825 * h)
        e_rel, w_rel, d = _ARM_POSES[pose]
        elbow = (sh[0] + sign * e_rel[0] * w, sh[1] + e_rel[1], sh[2] + e_rel[2] * h)
        wrist = (sh[0] + sign * w_rel[0] * w, sh[1] + w_rel[1], sh[2] + w_rel[2] * h)
        upper = cloth if sleeves in ("short", "long") and not bare_chest else skin
        lower = cloth if sleeves == "long" and not bare_chest else skin
        arm = [ball(sh, 0.068 * w, shade(upper, 1.06), segments=6, rings=2)]
        if upper == lower:
            arm.append(tube([sh, elbow, wrist], [0.058 * w, 0.046 * w, 0.034 * w],
                            upper, sides=6, tones=(1.0, 0.94)))
        else:
            arm.append(tube([sh, elbow], [0.058 * w, 0.046 * w], upper, sides=6))
            arm.append(tube([elbow, wrist], [0.046 * w, 0.034 * w], lower, sides=6))
        if sleeves == "short" and not bare_chest:
            arm.append(tube([sh, _lerp(sh, elbow, 0.75)], [0.070 * w, 0.064 * w],
                            shade(cloth, 0.92), sides=6))
        arm.append(hand(wrist, (d[0] * sign, d[1], d[2]), skin, size=1.05 * w,
                        claws=claws))
        mesh.add(combine(*arm))
        tip = (wrist[0] + d[0] * sign * 0.07 * w, wrist[1] + d[1] * 0.07,
               wrist[2] + d[2] * 0.07)
        rig["hand_l" if sign < 0 else "hand_r"] = tip
        rig["wrist_l" if sign < 0 else "wrist_r"] = wrist
        rig["elbow_l" if sign < 0 else "elbow_r"] = elbow
        rig["shoulder_l" if sign < 0 else "shoulder_r"] = sh
    kw = dict(head_kw or {})
    mesh.add(head(head_c, head_r, skin, **kw))
    # Belt with buckle (or a rope sash when ``belt`` is falsy).
    belt_color = belt or shade(pants, 0.7)
    belt_mesh = [loft([(0.485 * h, 0.168 * w, 0.118 * w, 0.0, lean * 0.3),
                       (0.545 * h, 0.172 * w, 0.120 * w, 0.0, lean * 0.35)],
                      belt_color, sides=8, cap_bottom=False, cap_top=False),
                 slab((0.0, lean * 0.35 + 0.122 * w, 0.515 * h), 0.06 * w, 0.02,
                      0.05 * h, GOLD)]
    mesh.add(combine(*belt_mesh))
    rig.update(head=head_c, head_r=head_r, chest=(0.0, lean + 0.135 * w, 0.72 * h),
               hip=(0.0, 0.0, 0.46 * h), back=(0.0, lean - 0.125 * w, 0.72 * h),
               lean=lean)
    return mesh, rig


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def _dagger(grip: tuple, direction: tuple, length: float, blade: Color = METAL,
            handle: Color = LEATHER) -> Mesh:
    """A short blade held at ``grip`` pointing along ``direction``."""
    dx, dy, dz = direction
    n = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    d = (dx / n, dy / n, dz / n)
    pommel = (grip[0] - d[0] * 0.05, grip[1] - d[1] * 0.05, grip[2] - d[2] * 0.05)
    guard = (grip[0] + d[0] * 0.04, grip[1] + d[1] * 0.04, grip[2] + d[2] * 0.04)
    tip = (guard[0] + d[0] * length, guard[1] + d[1] * length,
           guard[2] + d[2] * length)
    return combine(
        tube([pommel, guard], [0.016, 0.014], handle, sides=5),
        ball(pommel, 0.02, GOLD, segments=5, rings=3),
        tube([guard, (guard[0] + d[0] * 0.012, guard[1] + d[1] * 0.012,
                      guard[2] + d[2] * 0.012)], 0.035, shade(blade, 0.8),
             sides=4, flat=0.35),
        tube([guard, _lerp(guard, tip, 0.7), tip], [0.026, 0.020, 0.002],
             shade(blade, 1.1), sides=4, flat=0.25),
    )


# ---------------------------------------------------------------------------
# Creatures
# ---------------------------------------------------------------------------

def build_goblin(color: Color, accent: Color | None = None) -> Mesh:
    """Hunched goblin: green hide, long ears, hooked nose, rag tunic, knife."""
    accent = accent or shade(color, 0.72)
    hide = mix(color, (120, 150, 70), 0.35)
    cloth = mix(shade(color, 0.7), LEATHER, 0.55)
    mesh, rig = jointed_body(cloth, shade(accent, 0.9), hide, height=0.78,
                             width=0.82, boots=None, sleeves="none", arm_r="hold",
                             hunch=0.55, claws=(226, 214, 170), toe=0.03,
                             head_kw=dict(style="goblin", eyes=(240, 210, 90),
                                          pupil=(40, 20, 10), ears="long",
                                          nose=1.2, jaw_drop=0.01))
    # Extras after the seven body parts.
    mesh.add(fringe(0.40 * 0.78, 0.15, 0.11, 0.10, cloth, count=9, seed=2))
    mesh.add(_dagger(rig["hand_r"], (0.0, 0.6, 0.55), 0.17))
    # Leather shoulder strap and a pouch on the hip.
    mesh.add(tube([(-0.17, rig["lean"] + 0.09, 0.66), (0.0, rig["lean"] + 0.11, 0.52),
                   (0.13, 0.08, 0.40)], 0.014, LEATHER, sides=4))
    mesh.add(slab((-0.15, 0.04, 0.36), 0.07, 0.05, 0.07, shade(LEATHER, 1.1),
                  bevel=0.012))
    # Warts and a crooked tooth.
    hc, r = rig["head"], rig["head_r"]
    mesh.add(spike((hc[0] + 0.03, hc[1] + r * 0.70, hc[2] - r * 0.55),
                   (hc[0] + 0.035, hc[1] + r * 0.76, hc[2] - r * 0.30), 0.012,
                   (232, 222, 180), sides=3))
    return mesh


def build_ghoul(color: Color, accent: Color | None = None) -> Mesh:
    """Gaunt ghoul: hunched, bared ribs, long bone claws, red eyes, rags."""
    accent = accent or shade(color, 0.6)
    skin = (186, 180, 148)
    flesh = mix(skin, color, 0.35)
    mesh, rig = jointed_body(color, accent, flesh, height=0.96, width=0.92,
                             boots=None, sleeves="none", arm_l="reach",
                             arm_r="reach", hunch=0.8, claws=(204, 190, 158),
                             bare_chest=True, toe=0.035,
                             head_kw=dict(style="gaunt", eyes=(200, 40, 40),
                                          pupil=None, glow_eyes=True,
                                          jaw_drop=0.03, ears="none"))
    # Torn loincloth and shoulder rag in the creature colour.
    mesh.add(fringe(0.46 * 0.96, 0.17, 0.12, 0.16, color, count=10, seed=3))
    mesh.add(ribcage((0.0, rig["lean"] + 0.02, 0.66), 0.30, 0.20, shade(flesh, 0.82),
                     count=4))
    # Exposed spine ridge along the hunched back.
    mesh.add(combine(*[ball((0.0, rig["lean"] - 0.12 + i * 0.012, 0.58 + i * 0.07),
                            0.026, shade(flesh, 1.1), segments=4, rings=2)
                       for i in range(5)]))
    # Long bone talons (kept from the old model, now curved).
    for sign in (-1, 1):
        hx, hy, hz = rig["hand_l" if sign < 0 else "hand_r"]
        mesh.add(combine(*[tube([(hx + sign * k * 0.02, hy, hz),
                                 (hx + sign * k * 0.025, hy + 0.06, hz - 0.06),
                                 (hx + sign * k * 0.02, hy + 0.13, hz - 0.08)],
                                [0.012, 0.009, 0.002], (204, 190, 158), sides=4)
                           for k in (-1, 0, 1)]))
    # Matted hair strands.
    hc, r = rig["head"], rig["head_r"]
    mesh.add(fringe(hc[2] + r * 0.6, r * 0.8, r * 0.85, r * 0.9, (70, 66, 56),
                    count=8, cx=hc[0], cy=hc[1] - r * 0.15, seed=4))
    return mesh


def build_zombie(color: Color, accent: Color | None = None) -> Mesh:
    """Shambling zombie: arms out, torn shirt, open wound, slack jaw."""
    accent = accent or shade(color, 0.72)
    skin = (150, 160, 130)
    mesh, rig = jointed_body(color, accent, skin, height=1.0, width=1.0,
                             boots=(62, 50, 40), sleeves="short",
                             arm_l="forward", arm_r="forward", hunch=0.25,
                             head_kw=dict(style="gaunt", eyes=(214, 214, 170),
                                          pupil=(60, 50, 40), jaw_drop=0.05,
                                          ears="round"))
    # Ragged shirt hem and torn sleeve ends.
    mesh.add(fringe(0.47, 0.19, 0.13, 0.13, shade(color, 0.92), count=11, seed=5))
    # Open wound with exposed ribs on the chest.
    mesh.add(combine(panel([(0.0, rig["lean"] + 0.142, 0.60), (0.10, rig["lean"] + 0.142, 0.62),
                            (0.12, rig["lean"] + 0.14, 0.70), (0.06, rig["lean"] + 0.14, 0.74),
                            (0.01, rig["lean"] + 0.14, 0.69)], (96, 30, 32),
                           thickness=0.01),
                     ribcage((0.06, rig["lean"] + 0.06, 0.67), 0.16, 0.10, BONE,
                             count=3, depth=0.55)))
    mesh.add(ball((-0.05, rig["lean"] + 0.13, 0.45), 0.045, (170, 40, 40),
                  ry=0.02, segments=5, rings=3))
    # Patchy hair and a tilted, sunken head is kept by the gaunt style.
    hc, r = rig["head"], rig["head_r"]
    mesh.add(fringe(hc[2] + r * 0.75, r * 0.7, r * 0.75, r * 0.5, (60, 56, 46),
                    count=7, cx=hc[0] - r * 0.1, cy=hc[1] - r * 0.1, seed=6))
    # One bare foot shows through a split boot.
    mesh.add(ball((0.12, 0.10, 0.03), 0.03, skin, ry=0.04, segments=5, rings=3))
    return mesh


def _dwarf(color: Color, accent: Color | None = None) -> tuple[Mesh, dict]:
    accent = accent or shade(color, 0.72)
    skin = (214, 184, 146)
    mesh, rig = jointed_body(color, accent, skin, height=0.82, width=1.08,
                             boots=(70, 50, 34), sleeves="short",
                             head_kw=dict(style="dwarf", eyes=(230, 224, 210),
                                          pupil=(40, 36, 60), nose=1.3,
                                          brow=(150, 110, 74)))
    beard = shade(color, 0.9)
    hc, r = rig["head"], rig["head_r"]
    front = hc[1] + r * 0.88
    mouth = hc[2] - r * 0.42
    # Big beard hanging from the jaw down over the chest, two gold-ringed braids.
    mesh.add(loft([(0.45, 0.05, 0.03, 0.0, front + 0.05),
                   (0.55, 0.12, 0.055, 0.0, front + 0.045),
                   (0.66, 0.15, 0.065, 0.0, front + 0.025),
                   (mouth - r * 0.30, r * 0.95, r * 0.50, 0.0, front - r * 0.15),
                   (mouth + r * 0.05, r * 0.80, r * 0.42, 0.0, front - r * 0.30)],
                  beard, sides=8, tones=(0.9, 0.95, 1.0, 1.05)))
    for sign in (-1, 1):
        mesh.add(combine(tube([(sign * 0.065, front + 0.03, 0.56),
                               (sign * 0.075, front + 0.05, 0.44),
                               (sign * 0.065, front + 0.04, 0.34)],
                              [0.026, 0.022, 0.014], shade(beard, 0.92), sides=5),
                         tube([(sign * 0.075, front + 0.05, 0.43),
                               (sign * 0.075, front + 0.05, 0.40)], 0.029, GOLD,
                              sides=6)))
    # Moustache sweeping over the mouth.
    mesh.add(tube([(-0.10, front - 0.02, mouth - r * 0.25),
                   (-0.04, front + 0.01, mouth + r * 0.05),
                   (0.04, front + 0.01, mouth + r * 0.05),
                   (0.10, front - 0.02, mouth - r * 0.25)],
                  [0.016, 0.024, 0.024, 0.016], shade(beard, 1.1), sides=5))
    # Leather apron, bracers and hair round the back of the bald crown.
    mesh.add(panel([(-0.13, 0.135, 0.52), (0.13, 0.135, 0.52), (0.11, 0.15, 0.22),
                    (-0.11, 0.15, 0.22)], shade(LEATHER, 1.05), thickness=0.012))
    for sign in (-1, 1):
        side = "l" if sign < 0 else "r"
        wr, el = rig["wrist_" + side], rig["elbow_" + side]
        mesh.add(tube([_lerp(el, wr, 0.35), _lerp(el, wr, 0.92)], [0.05, 0.044],
                      shade(LEATHER, 0.9), sides=6))
    mesh.add(shell([(hc[2] - r * 0.55, r * 0.92, r * 0.80, hc[0], hc[1] - r * 0.05),
                    (hc[2] + r * 0.05, r * 1.04, r * 0.98, hc[0], hc[1] - r * 0.06),
                    (hc[2] + r * 0.45, r * 0.90, r * 0.86, hc[0], hc[1] - r * 0.08)],
                   beard, opening=2.6, sides=6))
    return mesh, rig


def build_dwarf(color: Color, accent: Color | None = None) -> Mesh:
    """Stocky dwarf: braided beard, bracers, apron, iron-shod boots."""
    return _dwarf(color, accent)[0]


def build_ghoul_dwarf(color: Color, accent: Color | None = None) -> Mesh:
    """A dwarf turned ghoul: grey hide, bone claws, one burning red eye."""
    mesh, rig = _dwarf(color, accent or shade(color, 0.6))
    for sign in (-1, 1):
        hx, hy, hz = rig["hand_l" if sign < 0 else "hand_r"]
        mesh.add(combine(*[tube([(hx + k * 0.018, hy, hz + 0.01),
                                 (hx + k * 0.022, hy + 0.05, hz - 0.05),
                                 (hx + k * 0.018, hy + 0.11, hz - 0.07)],
                                [0.012, 0.009, 0.002], (204, 190, 158), sides=4)
                           for k in (-1, 0, 1)]))
    hc, r = rig["head"], rig["head_r"]
    front = hc[1] + r * 0.88
    mesh.add(glowing(ball((hc[0] + r * 0.34 * 1.12, front - r * 0.08, hc[2] + r * 0.08),
                          r * 0.2, (190, 40, 40), segments=5, rings=3)))
    # Torn flesh and exposed bone on the left forearm.
    el, wr = rig["elbow_l"], rig["wrist_l"]
    mesh.add(tube([_lerp(el, wr, 0.2), _lerp(el, wr, 0.6)], 0.03, BONE, sides=5))
    return mesh


def _robe(color: Color, z_top: float, r_hem: float, sides: int = 12,
          lean: float = 0.0, jag: float = 0.0) -> Mesh:
    """A flared robe with alternating light and shadow folds."""
    sections = [(0.0, r_hem, r_hem * 0.92, 0.0, 0.0),
                (z_top * 0.30, r_hem * 0.80, r_hem * 0.74, 0.0, lean * 0.3),
                (z_top * 0.62, r_hem * 0.62, r_hem * 0.52, 0.0, lean * 0.7),
                (z_top * 0.88, r_hem * 0.64, r_hem * 0.46, 0.0, lean),
                (z_top, r_hem * 0.36, r_hem * 0.30, 0.0, lean)]
    mesh = loft(sections, color, sides=sides, tones=(0.92, 0.98, 1.04, 1.08),
                jag=jag)
    # Fold ribs: thin dark creases down the skirt.
    folds = []
    for seg in range(0, sides, 2):
        a = math.tau * (seg + 0.5) / sides
        folds.append(tube([(math.cos(a) * r_hem * 0.98, math.sin(a) * r_hem * 0.9, 0.02),
                           (math.cos(a) * r_hem * 0.62, math.sin(a) * r_hem * 0.52,
                            z_top * 0.6)], [0.018, 0.008], shade(color, 0.78),
                          sides=3))
    return combine(mesh, *folds)


def _robed_arm(shoulder, wrist, hand_dir, robe: Color, skin: Color, sign: int,
               claws: Color | None = None) -> Mesh:
    elbow = _lerp(shoulder, wrist, 0.5)
    elbow = (elbow[0] + sign * 0.05, elbow[1] - 0.02, elbow[2] - 0.03)
    cuff = _lerp(elbow, wrist, 0.85)
    return combine(ball(shoulder, 0.075, shade(robe, 1.05), segments=6, rings=3),
                   tube([shoulder, elbow, cuff], [0.062, 0.066, 0.085], robe, sides=6),
                   loft_cuff(cuff, wrist, robe),
                   hand(wrist, hand_dir, skin, size=1.0, claws=claws))


def loft_cuff(cuff, wrist, robe):
    return tube([cuff, _lerp(cuff, wrist, 0.6)], [0.09, 0.075], shade(robe, 0.85),
                sides=6)


def build_cultist(color: Color, accent: Color | None = None,
                  eyes: Color = (214, 62, 62), eye_size: float = 0.022) -> Mesh:
    """Blood cultist: deep hood with glowing eyes, ritual knife, skull charm."""
    accent = accent or shade(color, 0.55)
    mesh = Mesh()
    mesh.add(_robe(color, 0.86, 0.34, sides=12, lean=0.02, jag=0.03))
    skin = (206, 186, 160)
    # Face deep inside the hood: only a pale chin and two burning eyes.
    face = combine(ball((0.0, 0.05, 0.95), 0.12, (24, 20, 26), ry=0.11, rz=0.13,
                        segments=7, rings=4),
                   ball((0.0, 0.10, 0.88), 0.07, skin, ry=0.05, rz=0.05,
                        segments=6, rings=3),
                   eye_pair((0.0, 0.135, 0.98), 0.045, eye_size, eyes,
                            pupil=None, glow=True))
    mesh.add(face)
    # Hood: a cowl with a peaked top and an open front.
    hood = combine(
        shell([(0.80, 0.22, 0.18, 0.0, 0.0), (0.92, 0.19, 0.17, 0.0, -0.01),
               (1.04, 0.16, 0.16, 0.0, -0.03), (1.14, 0.09, 0.10, 0.0, -0.06)],
              accent, opening=1.5, sides=8, tones=(0.9, 1.0, 1.05),
              inner=(26, 18, 24)),
        spike((0.0, -0.06, 1.12), (0.0, -0.14, 1.24), 0.07, accent, sides=5),
        tube([(-0.12, 0.14, 0.86), (-0.14, 0.15, 1.00), (-0.07, 0.15, 1.10),
              (0.0, 0.13, 1.13), (0.07, 0.15, 1.10), (0.14, 0.15, 1.00),
              (0.12, 0.14, 0.86)], 0.025, shade(accent, 1.15), sides=4))
    mesh.add(hood)
    # Mantle over the shoulders.
    mesh.add(loft([(0.66, 0.30, 0.22, 0.0, 0.0), (0.76, 0.27, 0.20, 0.0, 0.0),
                   (0.84, 0.17, 0.15, 0.0, 0.0)], shade(accent, 0.92), sides=12,
                  jag=-0.04, cap_bottom=False))
    for sign in (-1, 1):
        wrist = (sign * 0.27, 0.20, 0.56) if sign > 0 else (-0.20, 0.17, 0.58)
        mesh.add(_robed_arm((sign * 0.23, 0.0, 0.78), wrist,
                            (0.0, 1.0, -0.1) if sign > 0 else (0.5, 0.7, 0.0),
                            color, skin, sign))
    # Curved ritual knife held out in the right hand.
    mesh.add(combine(tube([(0.27, 0.22, 0.52), (0.27, 0.24, 0.62)], 0.018,
                          (120, 96, 64), sides=5),
                     tube([(0.27, 0.24, 0.63), (0.28, 0.30, 0.74), (0.27, 0.40, 0.78),
                           (0.25, 0.48, 0.76)], [0.03, 0.028, 0.018, 0.002],
                          (150, 146, 158), sides=4, flat=0.3)))
    # Rope belt with hanging tassels and the skull charm.
    mesh.add(combine(loft([(0.50, 0.235, 0.20, 0.0, 0.01), (0.535, 0.23, 0.198, 0.0, 0.01)],
                          (168, 54, 74), sides=12, cap_bottom=False, cap_top=False),
                     tube([(0.05, 0.20, 0.51), (0.07, 0.22, 0.40), (0.06, 0.23, 0.32)],
                          0.012, (168, 54, 74), sides=4)))
    skull = combine(ball((-0.07, 0.22, 0.43), 0.06, (220, 214, 196), ry=0.05,
                         rz=0.065, segments=6, rings=4),
                    slab((-0.07, 0.24, 0.39), 0.06, 0.04, 0.03, (206, 198, 178)),
                    eye_pair((-0.07, 0.262, 0.445), 0.022, 0.014, (30, 24, 24),
                             pupil=None))
    mesh.add(skull)
    # Blood rune on the chest.
    mesh.add(combine(slab((0.0, 0.165, 0.70), 0.02, 0.01, 0.12, (150, 30, 40)),
                     slab((0.0, 0.165, 0.72), 0.09, 0.01, 0.02, (150, 30, 40)),
                     panel([(-0.04, 0.17, 0.64), (0.04, 0.17, 0.64), (0.0, 0.17, 0.60)],
                           (150, 30, 40))))
    return mesh


def build_gnoll_shaman(color: Color, accent: Color | None = None) -> Mesh:
    """The cultist's robes, and the burning red eyes of the brutes."""
    return build_cultist(color, accent, (255, 46, 34), 0.032)


def build_evoker(color: Color, accent: Color | None = None) -> Mesh:
    """Dwarf evoker: robed frame, braided beard, gem-clawed staff of fire."""
    accent = accent or (170, 130, 190)
    robe = (88, 66, 110)
    skin = (214, 184, 146)
    beard = (196, 154, 102)
    mesh = Mesh()
    mesh.add(_robe(robe, 0.66, 0.36, sides=12))
    # Leather jerkin over the robe, with accent trim.
    mesh.add(loft([(0.52, 0.22, 0.17), (0.64, 0.23, 0.17), (0.74, 0.20, 0.15),
                   (0.80, 0.12, 0.10)], (120, 90, 60), sides=10,
                  tones=(0.95, 1.02, 1.08)))
    mesh.add(loft([(0.555, 0.235, 0.18), (0.585, 0.235, 0.18)], accent, sides=10,
                  cap_bottom=False, cap_top=False))
    hc = (0.0, 0.02, 0.89)
    mesh.add(head(hc, 0.12, skin, style="dwarf", eyes=(250, 214, 130),
                  pupil=(120, 60, 20), glow_eyes=True, nose=1.3,
                  brow=(150, 110, 74)))
    front = hc[1] + 0.10
    mesh.add(loft([(0.50, 0.05, 0.035, 0.0, front + 0.05),
                   (0.60, 0.11, 0.055, 0.0, front + 0.04),
                   (0.72, 0.12, 0.055, 0.0, front + 0.01),
                   (0.81, 0.10, 0.045, 0.0, front - 0.03)], beard, sides=8,
                  tones=(0.92, 1.0, 1.06)))
    for ox in (-0.06, 0.06):
        mesh.add(combine(tube([(ox, front + 0.04, 0.56), (ox * 1.2, front + 0.06, 0.44),
                               (ox, front + 0.05, 0.36)], [0.022, 0.02, 0.014],
                              (150, 108, 66), sides=5),
                         tube([(ox * 1.2, front + 0.06, 0.45),
                               (ox * 1.2, front + 0.06, 0.42)], 0.026, accent, sides=6)))
    # Pointed hood thrown back, arms and the staff.
    mesh.add(loft([(0.86, 0.14, 0.12, 0.0, -0.08), (0.94, 0.12, 0.10, 0.0, -0.12),
                   (1.02, 0.05, 0.05, 0.0, -0.18)], robe, sides=8))
    mesh.add(_robed_arm((-0.22, 0.0, 0.72), (-0.14, 0.18, 0.56), (0.6, 0.8, 0.0),
                        robe, skin, -1))
    mesh.add(_robed_arm((0.22, 0.0, 0.72), (0.36, 0.0, 0.66), (0.0, 0.0, 1.0),
                        robe, skin, 1))
    staff = combine(tube([(0.38, -0.02, 0.0), (0.385, -0.02, 0.6), (0.38, -0.02, 1.12)],
                         [0.026, 0.022, 0.024], (92, 68, 42), sides=6),
                    *[spike((0.38 + math.cos(a) * 0.03, -0.02 + math.sin(a) * 0.03, 1.10),
                            (0.38 + math.cos(a) * 0.10, -0.02 + math.sin(a) * 0.10, 1.24),
                            0.012, GOLD, sides=3)
                      for a in (0.3, 2.4, 4.5)],
                    tube([(0.38, -0.02, 0.98), (0.38, -0.02, 1.02)], 0.032, accent,
                         sides=6))
    mesh.add(staff)
    mesh.add(glowing(ball((0.38, -0.02, 1.21), 0.11, (244, 150, 70), rz=0.12,
                          segments=7, rings=4), 0.9))
    mesh.add(glowing(ball((0.38, -0.02, 1.23), 0.055, (255, 224, 150),
                          segments=6, rings=3), 1.0))
    # Belt pouches and a hanging tome.
    mesh.add(combine(slab((-0.17, 0.12, 0.50), 0.08, 0.05, 0.08, LEATHER, bevel=0.012),
                     slab((0.16, 0.13, 0.48), 0.09, 0.03, 0.11, (70, 40, 80),
                          bevel=0.01),
                     slab((0.16, 0.146, 0.48), 0.05, 0.006, 0.03, GOLD)))
    return mesh


def build_shopkeeper(color: Color, accent: Color | None = None) -> Mesh:
    """Hooded merchant: layered robe, coin purse, lantern staff, ledger."""
    robe = (72, 58, 92)
    trim = (188, 156, 88)
    skin = (208, 178, 140)
    mesh = Mesh()
    mesh.add(_robe(robe, 0.78, 0.34, sides=12))
    mesh.add(loft([(0.60, 0.22, 0.17), (0.72, 0.23, 0.17), (0.84, 0.20, 0.14),
                   (0.92, 0.11, 0.09)], shade(robe, 1.1), sides=10,
                  tones=(0.95, 1.02, 1.08)))
    hc = (0.0, 0.03, 1.06)
    mesh.add(head(hc, 0.115, skin, eyes=(236, 230, 214), pupil=(50, 40, 30),
                  ears="none"))
    # Hood framing the face, with trim along the opening.
    mesh.add(combine(shell([(0.90, 0.17, 0.15, 0.0, -0.02), (1.02, 0.16, 0.15, 0.0, -0.03),
                            (1.14, 0.13, 0.13, 0.0, -0.05)], shade(robe, 0.82),
                           opening=1.6, sides=8),
                     spike((0.0, -0.05, 1.12), (0.0, -0.13, 1.21), 0.10,
                           shade(robe, 0.82), sides=6),
                     tube([(-0.12, 0.10, 0.92), (-0.13, 0.10, 1.05), (-0.07, 0.10, 1.13),
                           (0.0, 0.10, 1.15), (0.07, 0.10, 1.13), (0.13, 0.10, 1.05),
                           (0.12, 0.10, 0.92)], 0.016, trim, sides=4)))
    # Trimmed sash and a grey beard.
    mesh.add(combine(loft([(0.66, 0.225, 0.172), (0.70, 0.228, 0.174)], trim, sides=10,
                          cap_bottom=False, cap_top=False),
                     tube([(0.0, 0.17, 0.68), (0.03, 0.19, 0.56), (0.02, 0.20, 0.46)],
                          [0.02, 0.016, 0.012], trim, sides=4)))
    mesh.add(loft([(0.86, 0.02, 0.015, 0.0, 0.135), (0.92, 0.06, 0.035, 0.0, 0.13),
                   (0.985, 0.075, 0.04, 0.0, 0.115)], (176, 170, 160), sides=6))
    mesh.add(_robed_arm((-0.23, 0.0, 0.84), (-0.24, 0.16, 0.66), (0.4, 0.9, 0.0),
                        robe, skin, -1))
    mesh.add(_robed_arm((0.23, 0.0, 0.84), (0.30, 0.0, 0.78), (0.0, 0.0, 1.0),
                        robe, skin, 1))
    # Lantern on a short staff, glowing.
    mesh.add(combine(tube([(0.30, 0.0, 0.40), (0.30, 0.0, 1.00)], 0.016, (92, 68, 42),
                          sides=5),
                     tube([(0.30, 0.0, 1.00), (0.30, 0.06, 1.06), (0.30, 0.10, 1.04)],
                          0.008, METAL, sides=4)))
    lantern = combine(slab((0.30, 0.10, 0.96), 0.09, 0.09, 0.02, (196, 168, 96)),
                      slab((0.30, 0.10, 0.865), 0.10, 0.10, 0.02, (196, 168, 96)),
                      *[slab((0.30 + sx * 0.04, 0.10 + sy * 0.04, 0.91), 0.012, 0.012,
                             0.09, (150, 126, 70)) for sx in (-1, 1) for sy in (-1, 1)],
                      spike((0.30, 0.10, 0.97), (0.30, 0.10, 1.02), 0.04,
                            (196, 168, 96), sides=4))
    mesh.add(lantern)
    mesh.add(glowing(ball((0.30, 0.10, 0.912), 0.035, (255, 226, 150), rz=0.04,
                          segments=5, rings=3), 1.0))
    # Ledger held against the chest and a heavy coin purse.
    mesh.add(combine(slab((-0.18, 0.20, 0.70), 0.16, 0.035, 0.12, (110, 78, 44),
                          yaw=0.5, pitch=0.2, bevel=0.01),
                     slab((-0.18, 0.205, 0.70), 0.15, 0.03, 0.105, (226, 214, 180),
                          yaw=0.5, pitch=0.2)))
    mesh.add(combine(ball((0.12, 0.19, 0.58), 0.055, (118, 84, 46), rz=0.06,
                          segments=6, rings=3),
                     tube([(0.12, 0.19, 0.64), (0.12, 0.19, 0.67)], [0.03, 0.025],
                          trim, sides=5)))
    return mesh

# ---------------------------------------------------------------------------
# Undead and casters (stage 10b)
# ---------------------------------------------------------------------------

def _skull(center, r: float, bone: Color, socket: Color = (24, 20, 22),
           glow: Color | None = None, jaw_drop: float = 0.0,
           jaw: bool = True) -> Mesh:
    """A skull looking down +Y: cranium, cheekbones, sockets, nasal hole, jaw."""
    cx, cy, cz = center
    front = cy + r * 0.86
    parts = [loft([(cz - r * 0.55, r * 0.62, r * 0.66, cx, cy + r * 0.12),
                   (cz - r * 0.15, r * 0.90, r * 0.92, cx, cy),
                   (cz + r * 0.35, r * 0.96, r * 1.0, cx, cy - r * 0.06),
                   (cz + r * 0.80, r * 0.66, r * 0.74, cx, cy - r * 0.10),
                   (cz + r * 1.0, r * 0.20, r * 0.24, cx, cy - r * 0.10)],
                  bone, sides=8, tones=(0.86, 0.96, 1.04, 1.1)),
             slab((cx, front - r * 0.22, cz - r * 0.30), r * 1.05, r * 0.36,
                  r * 0.30, shade(bone, 0.92))]
    eyes = eye_pair((cx, front - r * 0.02, cz + r * 0.02), r * 0.36, r * 0.24,
                    glow or socket, pupil=None, glow=glow is not None)
    parts.append(eyes)
    parts.append(spike((cx, front - r * 0.02, cz - r * 0.34),
                       (cx, front + 0.004, cz - r * 0.12), r * 0.10, socket, sides=3))
    if jaw:
        jaw_z = cz - r * 0.62 - jaw_drop
        parts.append(loft([(jaw_z - r * 0.18, r * 0.42, r * 0.22, cx, front - r * 0.34),
                           (jaw_z + r * 0.08, r * 0.62, r * 0.30, cx, front - r * 0.42)],
                          shade(bone, 0.9), sides=6))
    for i in range(5):
        x = cx + (i - 2) * r * 0.16
        parts.append(slab((x, front - r * 0.20, cz - r * 0.50), r * 0.11, r * 0.06,
                          r * 0.14, shade(bone, 1.1)))
    return combine(*parts)


def _bone_limb(points, bone: Color, r: float = 0.022) -> Mesh:
    """A long bone with knobbly joints at both ends."""
    parts = [tube(points, r, bone, sides=5, caps=False)]
    for p in (points[0], points[-1]):
        parts.append(ball(p, r * 1.5, shade(bone, 1.05), segments=5, rings=2))
    return combine(*parts)



def build_wraith(color: Color, accent: Color | None = None) -> Mesh:
    """Floating wraith: slim shroud, wisp tail, cowl, glowing eyes, bony hands."""
    cloak = shade(color, 0.9)
    pale = (200, 220, 235)
    eye = (60, 220, 230)
    mesh = Mesh()
    # Slim shroud thinning into a wisp above the floor.
    mesh.add(loft([(0.14, 0.03, 0.03, 0.0, -0.10), (0.30, 0.15, 0.13, 0.0, -0.05),
                   (0.55, 0.21, 0.17), (0.78, 0.22, 0.17, 0.0, 0.02),
                   (0.92, 0.16, 0.13, 0.0, 0.02)], cloak, sides=10,
                  tones=(0.62, 0.8, 0.96, 1.06)))
    wisps = []
    for i in range(7):
        a = math.tau * i / 7 + 0.3
        r0, r1 = 0.17, 0.25 + 0.04 * (i % 3)
        wisps.append(tube([(math.cos(a) * r0, math.sin(a) * r0 * 0.85, 0.44),
                           (math.cos(a) * r1, math.sin(a) * r1 * 0.85, 0.30),
                           (math.cos(a + 0.5) * r1 * 0.9, math.sin(a + 0.5) * r1 * 0.8,
                            0.14 + 0.03 * (i % 2))],
                          [0.05, 0.03, 0.003], shade(cloak, 0.78), sides=4, caps=False))
    mesh.add(combine(*wisps))
    mesh.add(shell([(0.66, 0.27, 0.21), (0.78, 0.25, 0.19), (0.88, 0.17, 0.14)],
                   shade(cloak, 1.08), opening=0.7, sides=10, inner=shade(cloak, 0.5)))
    mesh.add(combine(shell([(0.86, 0.19, 0.16, 0.0, 0.0), (1.00, 0.17, 0.16, 0.0, -0.01),
                            (1.12, 0.13, 0.14, 0.0, -0.03)],
                           shade(cloak, 1.05), opening=1.4, sides=8, inner=(16, 18, 26)),
                     spike((0.0, -0.04, 1.10), (0.0, -0.12, 1.22), 0.08, shade(cloak, 1.05),
                           sides=5),
                     ball((0.0, 0.0, 1.00), 0.12, (18, 20, 30), segments=6, rings=3)))
    mesh.add(combine(_skull((0.0, 0.03, 0.99), 0.09, pale, glow=eye),
                     glowing(eye_pair((0.0, 0.11, 1.0), 0.032, 0.02, eye, pupil=None,
                                      glow=True), 1.0)))
    for sign in (-1, 1):
        sh = (sign * 0.20, 0.0, 0.84)
        wr = (sign * 0.24, 0.34, 0.80)
        mesh.add(combine(tube([sh, (sign * 0.25, 0.16, 0.81), wr],
                              [0.05, 0.055, 0.07], cloak, sides=6),
                         hand((sign * 0.24, 0.36, 0.80), (sign * 0.2, 1.0, -0.2), pale,
                              size=1.15, claws=pale)))
    # Spectral chain looped round the waist.
    mesh.add(combine(*[ball((math.cos(a) * 0.22, math.sin(a) * 0.18, 0.62 - 0.05 * math.sin(a)),
                            0.018, (150, 160, 170), segments=4, rings=2)
                       for a in [i * math.tau / 12 for i in range(12)]]))
    return mesh


def _hooded_robe(robe: Color, hood: Color, hem: float = 0.38, height: float = 0.92,
                 jag: float = 0.04, inner: Color = (20, 16, 24)) -> Mesh:
    return combine(_robe(robe, height, hem, sides=12, jag=jag),
                   loft([(height * 0.72, 0.30, 0.24), (height * 0.84, 0.27, 0.21),
                         (height * 0.93, 0.17, 0.15)], shade(hood, 0.95), sides=12,
                        cap_bottom=False, jag=-0.035))


def _cowl(z: float, hood: Color, inner: Color = (20, 16, 24), peak: float = 0.10) -> Mesh:
    return combine(shell([(z, 0.20, 0.17, 0.0, 0.0), (z + 0.12, 0.18, 0.16, 0.0, -0.01),
                          (z + 0.24, 0.14, 0.14, 0.0, -0.03)], hood, opening=1.5,
                         sides=8, inner=inner),
                   spike((0.0, -0.04, z + 0.22), (0.0, -0.10 - peak * 0.3, z + 0.24 + peak),
                         0.09, hood, sides=5))


def build_necromancer(color: Color, accent: Color | None = None) -> Mesh:
    """Necromancer: tattered robe, skull face, bone staff and soul lights."""
    accent = accent or shade(color, 0.52)
    bone = (222, 214, 192)
    staff_bone = (206, 196, 168)
    soul = (150, 224, 186)
    mesh = Mesh()
    mesh.add(_hooded_robe(color, accent, hem=0.40, height=0.94, jag=0.05))
    mesh.add(fringe(0.06, 0.40, 0.37, 0.07, shade(color, 0.8), count=12, seed=10))
    mesh.add(combine(_cowl(0.86, accent, peak=0.12),
                     ball((0.0, 0.0, 0.98), 0.12, (26, 20, 32), segments=6, rings=3)))
    mesh.add(_skull((0.0, 0.03, 0.97), 0.115, bone, glow=soul))
    skin = bone
    mesh.add(_robed_arm((-0.24, 0.0, 0.80), (-0.22, 0.22, 0.62), (0.3, 1.0, 0.2),
                        color, skin, -1, claws=bone))
    mesh.add(_robed_arm((0.24, 0.0, 0.80), (0.34, 0.02, 0.70), (0.0, 0.0, 1.0),
                        color, skin, 1, claws=bone))
    # Bone staff of stacked vertebrae, crowned by a horned skull and green flame.
    staff = [tube([(0.36, 0.02, 0.0), (0.36, 0.02, 1.28)], 0.024, staff_bone, sides=6)]
    for i in range(6):
        staff.append(ball((0.36, 0.02, 0.86 + i * 0.07), 0.034, shade(staff_bone, 1.05),
                          rz=0.022, segments=6, rings=2))
    staff.append(_skull((0.36, 0.04, 1.36), 0.085, bone, glow=soul))
    for sign in (-1, 1):
        staff.append(tube([(0.36 + sign * 0.07, 0.02, 1.41), (0.36 + sign * 0.13, 0.0, 1.47),
                           (0.36 + sign * 0.12, -0.02, 1.54)], [0.02, 0.014, 0.003],
                          (90, 80, 70), sides=4, caps=False))
    mesh.add(combine(*staff))
    mesh.add(glowing(combine(ball((0.36, 0.02, 1.50), 0.07, soul, rz=0.09, segments=6, rings=3),
                             spike((0.36, 0.02, 1.54), (0.37, 0.0, 1.66), 0.04, soul, sides=4)),
                     1.0))
    # Sash with a bound grimoire and bone charms.
    mesh.add(combine(loft([(0.54, 0.25, 0.205, 0.0, 0.0), (0.58, 0.245, 0.20, 0.0, 0.0)],
                          shade(accent, 0.9), sides=12, cap_bottom=False, cap_top=False),
                     slab((-0.20, 0.13, 0.46), 0.12, 0.05, 0.15, (56, 40, 44), yaw=-0.5,
                          bevel=0.01),
                     slab((-0.20, 0.13, 0.46), 0.10, 0.055, 0.12, (210, 200, 176), yaw=-0.5),
                     *[tube([(x, 0.22, 0.55), (x, 0.23, 0.44)], 0.012, bone, sides=3)
                       for x in (0.05, 0.10)]))
    # Soul lights circling the caster.
    for index in range(3):
        angle = math.tau * index / 3
        p = (math.cos(angle) * 0.40, math.sin(angle) * 0.32, 1.04 + 0.08 * (index % 2))
        mesh.add(glowing(combine(ball(p, 0.045, soul, rz=0.05, segments=5, rings=3),
                                 spike((p[0], p[1], p[2] + 0.04), (p[0], p[1], p[2] + 0.13),
                                       0.03, shade(soul, 0.85), sides=4)), 0.9))
    return mesh


def build_tengu(color: Color, accent: Color | None = None) -> Mesh:
    """Tengu assassin: dark gi, crimson long-nosed mask, twin blades, topknot."""
    accent = accent or (30, 30, 46)
    mask = (206, 60, 60)
    face = (206, 196, 172)
    mesh, rig = jointed_body(color, shade(accent, 1.2), face, height=1.05, width=1.0,
                             boots=(40, 36, 40), sleeves="long", arm_l="hold",
                             arm_r="hold", belt=accent,
                             head_kw=dict(style="human", eyes=(240, 220, 120),
                                          pupil=(20, 10, 10), ears="none"))
    hc, r = rig["head"], rig["head_r"]
    front = hc[1] + r * 0.88
    # Long crimson tengu nose and heavy black brows.
    mesh.add(combine(tube([(hc[0], front - r * 0.05, hc[2] - r * 0.05),
                           (hc[0], front + r * 0.9, hc[2] - r * 0.25),
                           (hc[0], front + r * 1.5, hc[2] - r * 0.35)],
                          [r * 0.17, r * 0.10, r * 0.03], mask, sides=6),
                     *[slab((hc[0] + s * r * 0.35, front - r * 0.02, hc[2] + r * 0.30),
                            r * 0.42, r * 0.10, r * 0.10, (30, 26, 26), yaw=-s * 0.25)
                       for s in (-1, 1)]))
    # Topknot and a short cape-like haori.
    mesh.add(combine(ball((hc[0], hc[1] - r * 0.2, hc[2] + r * 1.05), r * 0.3, (30, 26, 30),
                          segments=6, rings=3),
                     shell([(hc[2] - r * 0.2, r * 1.0, r * 1.0, hc[0], hc[1] - r * 0.02),
                            (hc[2] + r * 0.8, r * 0.9, r * 0.9, hc[0], hc[1] - r * 0.06)],
                           (30, 26, 30), opening=2.4, sides=6)))
    mesh.add(shell([(0.50, 0.24, 0.17), (0.70, 0.25, 0.17), (0.86, 0.24, 0.14)],
                   shade(accent, 1.3), opening=1.2, sides=8))
    for side, sign in (("hand_l", -1), ("hand_r", 1)):
        g = rig[side]
        mesh.add(combine(tube([(g[0], g[1] - 0.02, g[2] - 0.05), (g[0], g[1] + 0.02, g[2] + 0.06)],
                              0.015, (40, 30, 36), sides=5),
                         tube([(g[0] - 0.03, g[1] + 0.03, g[2] + 0.06),
                               (g[0] + 0.03, g[1] + 0.03, g[2] + 0.06)], 0.02, GOLD, sides=6),
                         tube([(g[0], g[1] + 0.03, g[2] + 0.07),
                               (g[0] + sign * 0.02, g[1] + 0.20, g[2] + 0.28),
                               (g[0] + sign * 0.05, g[1] + 0.30, g[2] + 0.42)],
                              [0.022, 0.02, 0.002], METAL, sides=4, flat=0.3)))
    return mesh


def build_abyss_mage(color: Color, accent: Color | None = None) -> Mesh:
    """Abyss mage: layered robe, horned cowl, void staff and orbiting embers."""
    accent = accent or shade(color, 0.62)
    horn = (206, 188, 168)
    mesh = Mesh()
    mesh.add(_hooded_robe(color, accent, hem=0.37, height=0.92))
    mesh.add(combine(_cowl(0.86, accent, peak=0.06),
                     ball((0.0, 0.0, 0.98), 0.12, (20, 12, 26), segments=6, rings=3),
                     glowing(eye_pair((0.0, 0.11, 1.0), 0.04, 0.022, shade(color, 1.6),
                                      pupil=None, glow=True), 1.0)))
    for sign in (-1, 1):
        mesh.add(tube([(sign * 0.12, -0.02, 1.08), (sign * 0.22, -0.04, 1.16),
                       (sign * 0.26, -0.08, 1.28), (sign * 0.22, -0.12, 1.36)],
                      [0.04, 0.032, 0.02, 0.003], horn, sides=5, caps=False,
                      tones=(1.0, 0.9, 0.8)))
    mesh.add(_robed_arm((0.24, 0.0, 0.80), (0.22, 0.24, 0.66), (-0.3, 1.0, 0.3),
                        color, (150, 130, 150), 1, claws=horn))
    mesh.add(_robed_arm((-0.24, 0.0, 0.80), (-0.34, -0.02, 0.70), (0.0, 0.0, 1.0),
                        color, (150, 130, 150), -1, claws=horn))
    staff = combine(tube([(-0.34, -0.04, 0.10), (-0.345, -0.04, 0.60), (-0.34, -0.04, 0.96)],
                         [0.022, 0.02, 0.024], WOOD, sides=6),
                    *[tube([(-0.34, -0.04, 0.94), (-0.34 + math.cos(a) * 0.09, -0.04 + math.sin(a) * 0.09, 1.02),
                            (-0.34 + math.cos(a) * 0.05, -0.04 + math.sin(a) * 0.05, 1.13)],
                           [0.016, 0.012, 0.003], shade(WOOD, 1.2), sides=4, caps=False)
                      for a in (0.4, 2.5, 4.6)])
    mesh.add(staff)
    mesh.add(glowing(ball((-0.34, -0.04, 1.05), 0.08, color, segments=7, rings=4), 0.8))
    for index in range(3):
        angle = math.tau * index / 3 + 0.6
        p = (math.cos(angle) * 0.38, math.sin(angle) * 0.36, 0.66 + index * 0.12)
        mesh.add(glowing(combine(ball(p, 0.04, shade(color, 1.25), segments=5, rings=3),
                                 spike((p[0], p[1], p[2] + 0.03), (p[0], p[1], p[2] + 0.12),
                                       0.03, shade(color, 1.4), sides=4)), 0.9))
    # Rune-stitched sash.
    mesh.add(combine(loft([(0.52, 0.255, 0.21), (0.56, 0.25, 0.205)], accent, sides=12,
                          cap_bottom=False, cap_top=False),
                     *[slab((x, 0.215, 0.40 - abs(x) * 0.6), 0.03, 0.01, 0.06,
                            shade(color, 1.5)) for x in (-0.08, 0.0, 0.08)]))
    return mesh


# ---------------------------------------------------------------------------
# Beasts, vermin and oddities (stage 10c)
# ---------------------------------------------------------------------------

def _leg(points, radii, color: Color, sides: int = 5, claws: Color | None = None,
         toes: int = 0) -> Mesh:
    """A jointed limb ending in a paw with optional toes/claws (points top-down)."""
    parts = [tube(points, radii, color, sides=sides, caps=True)]
    foot = points[-1]
    for i in range(toes):
        dx = (i - (toes - 1) / 2) * radii[-1] * 0.9
        tip = (foot[0] + dx * 1.3, foot[1] + radii[-1] * 2.2, max(0.005, foot[2] - 0.01))
        parts.append(tube([(foot[0] + dx, foot[1], foot[2]), tip],
                          [radii[-1] * 0.45, radii[-1] * 0.3], color, sides=3,
                          caps=False))
        if claws is not None:
            parts.append(spike(tip, (tip[0] + dx * 0.3, tip[1] + radii[-1] * 1.0, 0.002),
                               radii[-1] * 0.22, claws, sides=3))
    return combine(*parts)



def build_slime(color: Color, accent: Color | None = None) -> Mesh:
    """Slime: wobbling dome with drips, a floating nucleus and bubbles."""
    mesh = Mesh()
    mesh.add(loft([(0.0, 0.48, 0.46), (0.05, 0.50, 0.48), (0.16, 0.46, 0.44, 0.0, 0.01),
                   (0.30, 0.36, 0.35, 0.02, 0.02), (0.42, 0.22, 0.22, 0.03, 0.02),
                   (0.50, 0.06, 0.06, 0.04, 0.02)], color, sides=14,
                  tones=(0.8, 0.95, 1.05, 1.12, 1.2)))
    mesh.add(ball((-0.10, 0.18, 0.34), 0.14, shade(color, 1.35), ry=0.10, rz=0.09,
                  segments=7, rings=3))
    mesh.add(combine(*[ball((math.cos(a) * 0.47, math.sin(a) * 0.45, 0.04), 0.07,
                            shade(color, 0.95), rz=0.045, segments=6, rings=2)
                       for a in [math.tau * i / 7 + 0.2 for i in range(7)]]))
    for ox, oy in ((-0.12, 0.33), (0.14, 0.31)):
        mesh.add(combine(ball((ox, oy + 0.07, 0.27), 0.055, (230, 240, 210), ry=0.03,
                              segments=6, rings=3),
                         ball((ox, oy + 0.10, 0.27), 0.028, (30, 40, 20), ry=0.01,
                              segments=5, rings=2)))
    mesh.add(combine(ball((0.0, 0.0, 0.22), 0.11, shade(color, 0.6), segments=6, rings=3),
                     *[ball((math.cos(a) * 0.24, math.sin(a) * 0.20,
                             0.30 + 0.06 * math.sin(a * 3)),
                            0.03 + 0.01 * (k % 2), shade(color, 1.45), segments=4, rings=2)
                       for k, a in enumerate((0.5, 1.9, 3.3, 4.6))]))
    mesh.add(slab((0.0, 0.43, 0.13), 0.24, 0.02, 0.05, shade(color, 0.45), bevel=0.02))
    return mesh


def build_crawler(color: Color, accent: Color | None = None) -> Mesh:
    """Sewer snake: S-coiled scaled body, flat head, fangs, forked tongue."""
    belly = shade(color, 1.25)
    pts = []
    for i in range(12):
        t = i / 11
        pts.append((math.sin(t * 5.2) * 0.22 * (0.4 + t), 0.30 - t * 1.05,
                    0.07 + 0.03 * (1 - t)))
    radii = [0.075 + 0.04 * math.sin(math.pi * min(1, (i + 2) / 11)) - 0.06 * (i / 11) ** 2
             for i in range(12)]
    radii[-1] = 0.006
    mesh = Mesh()
    mesh.add(tube(pts, radii, color, sides=7, caps=False, flat=0.75,
                  tones=[1.0 if i % 2 else 0.88 for i in range(11)]))
    mesh.add(combine(*[slab((p[0], p[1], p[2] + r * 0.70), r * 0.9, 0.05, 0.012,
                            shade(color, 0.6))
                       for p, r in zip(pts[1:10:2], radii[1:10:2])]))
    mesh.add(tube([(p[0], p[1], p[2] - r * 0.55) for p, r in zip(pts[:10], radii[:10])],
                  [r * 0.6 for r in radii[:10]], belly, sides=5, caps=False, flat=0.4))
    head = [hloft([(0.56, 0.03, 0.025, 0.0, 0.14), (0.50, 0.09, 0.05, 0.0, 0.15),
                   (0.40, 0.13, 0.065, 0.0, 0.15), (0.30, 0.09, 0.07, 0.0, 0.12)],
                  shade(color, 1.1), sides=7)]
    for sign in (-1, 1):
        head.append(glowing(ball((sign * 0.085, 0.45, 0.19), 0.03, (238, 208, 84),
                                 segments=5, rings=2), 0.4))
        head.append(slab((sign * 0.085, 0.47, 0.19), 0.006, 0.01, 0.04, (20, 16, 10)))
        head.append(spike((sign * 0.05, 0.53, 0.115), (sign * 0.05, 0.535, 0.07), 0.01,
                          (232, 226, 206), sides=3))
        head.append(slab((sign * 0.09, 0.40, 0.21), 0.04, 0.1, 0.012, shade(color, 0.7)))
    head.append(tube([(0.0, 0.55, 0.12), (0.0, 0.63, 0.115)], 0.008, (190, 62, 72),
                     sides=3))
    for sign in (-1, 1):
        head.append(tube([(0.0, 0.63, 0.115), (sign * 0.025, 0.67, 0.12)],
                         [0.007, 0.002], (190, 62, 72), sides=3, caps=False))
    mesh.add(combine(*head))
    return mesh




def build_hellhound(color: Color, accent: Color | None = None) -> Mesh:
    """Hellhound: lean muscled hound, spined back, horns, ember eyes and jaws."""
    accent = accent or shade(color, 0.66)
    ember = (255, 190, 90)
    bone = (208, 198, 184)
    mesh = Mesh()
    mesh.add(hloft([(0.36, 0.10, 0.12, 0.0, 0.46), (0.26, 0.16, 0.17, 0.0, 0.40),
                    (0.06, 0.17, 0.17, 0.0, 0.40), (-0.14, 0.13, 0.12, 0.0, 0.42),
                    (-0.32, 0.12, 0.12, 0.0, 0.42), (-0.40, 0.06, 0.06, 0.0, 0.43)],
                   color, sides=9, tones=(1.06, 1.04, 0.98, 0.94, 0.9)))
    head = [hloft([(0.70, 0.04, 0.03, 0.0, 0.47), (0.62, 0.08, 0.06, 0.0, 0.50),
                   (0.50, 0.12, 0.11, 0.0, 0.54), (0.40, 0.10, 0.10, 0.0, 0.52)],
                  shade(color, 1.06), sides=8),
            hloft([(0.68, 0.035, 0.02, 0.0, 0.40), (0.52, 0.09, 0.035, 0.0, 0.43)],
                  shade(accent, 0.9), sides=6),
            glowing(slab((0.0, 0.58, 0.435), 0.13, 0.18, 0.03, (190, 70, 30)), 0.8)]
    for i in range(4):
        for sign in (-1, 1):
            y = 0.66 - i * 0.04
            head.append(spike((sign * (0.025 + i * 0.012), y, 0.46),
                              (sign * (0.025 + i * 0.012), y, 0.415), 0.009,
                              (238, 226, 206), sides=3))
    for sign in (-1, 1):
        head.append(tube([(sign * 0.08, 0.46, 0.62), (sign * 0.15, 0.40, 0.72),
                          (sign * 0.14, 0.30, 0.80)], [0.035, 0.024, 0.004],
                         (54, 40, 38), sides=5, caps=False))
        head.append(glowing(ball((sign * 0.07, 0.60, 0.555), 0.022, ember, ry=0.014,
                                 segments=5, rings=2), 1.0))
        ear = [(sign * 0.07, 0.42, 0.60), (sign * 0.12, 0.40, 0.62),
               (sign * 0.10, 0.38, 0.70)]
        head.append(panel(ear if sign > 0 else ear[::-1], shade(color, 0.9),
                          thickness=0.012))
    mesh.add(combine(*head))
    legs = []
    for y, z, front in ((0.26, 0.38, True), (-0.26, 0.40, False)):
        for sign in (-1, 1):
            if front:
                pts = [(sign * 0.12, y, z), (sign * 0.13, y + 0.02, 0.20),
                       (sign * 0.12, y + 0.04, 0.06)]
            else:
                pts = [(sign * 0.12, y, z), (sign * 0.14, y + 0.08, 0.24),
                       (sign * 0.13, y - 0.04, 0.12), (sign * 0.12, y, 0.04)]
            legs.append(_leg(pts, [0.07, 0.045, 0.032, 0.03][:len(pts)],
                             shade(accent, 0.95), toes=3, claws=(44, 36, 32)))
    mesh.add(combine(*legs))
    mesh.add(combine(*[spike((0.0, 0.26 - i * 0.13, 0.54 - 0.01 * i),
                             (0.0, 0.22 - i * 0.13, 0.70 - 0.02 * i), 0.04, bone, sides=4)
                       for i in range(5)]))
    mesh.add(combine(tube([(0.0, -0.38, 0.44), (0.0, -0.52, 0.48), (0.0, -0.62, 0.40),
                           (0.0, -0.70, 0.30)], [0.05, 0.04, 0.03, 0.006], accent,
                          sides=5, caps=False),
                     glowing(ball((0.0, -0.71, 0.29), 0.04, ember, segments=5, rings=2),
                             0.9)))
    return mesh


def build_piranha(color: Color, accent: Color | None = None) -> Mesh:
    """Piranha: deep silver body, red belly, forked tail, underbite of fangs."""
    accent = accent or shade(color, 0.70)
    red = (168, 46, 42)
    mesh = Mesh()
    mesh.add(hloft([(0.40, 0.04, 0.06, 0.0, 0.30), (0.32, 0.10, 0.17, 0.0, 0.32),
                    (0.12, 0.13, 0.26, 0.0, 0.34), (-0.12, 0.11, 0.22, 0.0, 0.34),
                    (-0.32, 0.05, 0.10, 0.0, 0.33), (-0.40, 0.025, 0.05, 0.0, 0.33)],
                   color, sides=10, tones=(1.15, 1.08, 1.0, 0.92, 0.88)))
    mesh.add(hloft([(0.30, 0.08, 0.06, 0.0, 0.17), (0.10, 0.11, 0.08, 0.0, 0.13),
                    (-0.12, 0.08, 0.06, 0.0, 0.16)], red, sides=6))
    fins = [panel([(0.0, -0.38, 0.33), (0.0, -0.58, 0.52), (0.0, -0.52, 0.34),
                   (0.0, -0.58, 0.14)], shade(accent, 1.05), thickness=0.012),
            panel([(0.0, 0.12, 0.58), (0.0, -0.16, 0.56), (0.0, -0.06, 0.70)],
                  shade(accent, 1.1), thickness=0.012),
            panel([(0.0, -0.05, 0.11), (0.0, -0.24, 0.15), (0.0, -0.22, 0.03)],
                  red, thickness=0.01)]
    for sign in (-1, 1):
        fin = [(sign * 0.12, 0.18, 0.26), (sign * 0.22, 0.05, 0.22), (sign * 0.13, 0.08, 0.30)]
        fins.append(panel(fin if sign > 0 else fin[::-1], shade(accent, 1.0)))
        fins.append(combine(ball((sign * 0.085, 0.27, 0.40), 0.04, (244, 226, 120),
                                 ry=0.03, segments=5, rings=2),
                            ball((sign * 0.10, 0.28, 0.40), 0.02, (20, 18, 18),
                                 ry=0.012, segments=4, rings=2)))
    mesh.add(combine(*fins))
    jaw = [hloft([(0.46, 0.06, 0.03, 0.0, 0.22), (0.34, 0.11, 0.05, 0.0, 0.22)],
                 shade(color, 1.1), sides=6),
           slab((0.0, 0.39, 0.27), 0.11, 0.08, 0.04, (60, 16, 20))]
    for i in range(5):
        x = (i - 2) * 0.028
        jaw.append(spike((x, 0.43 - abs(x) * 0.8, 0.245), (x, 0.44 - abs(x) * 0.8, 0.30),
                         0.01, (238, 234, 220), sides=3))
        if i < 4:
            x2 = x + 0.014
            jaw.append(spike((x2, 0.41 - abs(x2) * 0.8, 0.30),
                             (x2, 0.415 - abs(x2) * 0.8, 0.26), 0.009, (238, 234, 220),
                             sides=3))
    mesh.add(combine(*jaw))
    return mesh


def _arthro_leg(base, a: float, reach: float, height: float, color: Color,
                sign: int, r: float = 0.03) -> Mesh:
    dx, dy = math.cos(a), math.sin(a)
    knee = (base[0] + sign * reach * 0.45 * dx, base[1] + reach * 0.45 * dy, height)
    foot = (base[0] + sign * reach * dx, base[1] + reach * dy, 0.0)
    mid = ((knee[0] + foot[0]) / 2 + sign * 0.02, (knee[1] + foot[1]) / 2, height * 0.45)
    return tube([base, knee, mid, foot], [r, r * 0.85, r * 0.6, r * 0.2], color,
                sides=5, caps=False, tones=(1.0, 0.88, 0.8))


def _pincer(shoulder, color: Color, tip_color: Color, sign: int, size: float = 1.0) -> Mesh:
    elbow = (shoulder[0] + sign * 0.18 * size, shoulder[1] + 0.08 * size,
             shoulder[2] + 0.06 * size)
    wrist = (shoulder[0] + sign * 0.14 * size, shoulder[1] + 0.28 * size,
             shoulder[2] + 0.04 * size)
    return combine(
        tube([shoulder, elbow, wrist], [0.04 * size, 0.036 * size, 0.045 * size], color,
             sides=6),
        hloft([(wrist[1] + 0.16 * size, 0.012, 0.012, wrist[0], wrist[2] + 0.01),
               (wrist[1] + 0.06 * size, 0.07 * size, 0.055 * size, wrist[0], wrist[2]),
               (wrist[1] - 0.03 * size, 0.05 * size, 0.045 * size, wrist[0], wrist[2])],
              shade(color, 1.1), sides=7),
        tube([(wrist[0] - sign * 0.04 * size, wrist[1] + 0.02 * size, wrist[2]),
              (wrist[0] - sign * 0.07 * size, wrist[1] + 0.10 * size, wrist[2]),
              (wrist[0] - sign * 0.02 * size, wrist[1] + 0.17 * size, wrist[2])],
             [0.022 * size, 0.016 * size, 0.003], tip_color, sides=4, caps=False))


def build_scorpio(color: Color, accent: Color | None = None) -> Mesh:
    """Giant scorpion: plated body, eight legs, two pincers, arched sting."""
    accent = accent or shade(color, 0.66)
    mesh = Mesh()
    mesh.add(hloft([(0.36, 0.08, 0.05, 0.0, 0.20), (0.30, 0.16, 0.08, 0.0, 0.21),
                    (0.10, 0.20, 0.10, 0.0, 0.22), (-0.12, 0.22, 0.10, 0.0, 0.21),
                    (-0.30, 0.16, 0.08, 0.0, 0.20), (-0.36, 0.09, 0.06, 0.0, 0.21)],
                   color, sides=8, tones=(1.15, 1.08, 1.0, 0.95, 0.9)))
    mesh.add(combine(*[loft([(0.26, 0.21 - 0.012 * abs(i - 2), 0.012, 0.0, 0.22 - i * 0.12),
                             (0.32, 0.19 - 0.012 * abs(i - 2), 0.05, 0.0, 0.22 - i * 0.12)],
                            shade(color, 1.12 - 0.03 * i), sides=8) for i in range(5)]))
    for sign in (-1, 1):
        mesh.add(combine(*[_arthro_leg((sign * 0.16, 0.10 - k * 0.12, 0.22),
                                       0.8 - k * 0.45, 0.42, 0.34,
                                       shade(accent, 0.95 - 0.04 * k), sign, 0.026)
                           for k in range(4)]))
        mesh.add(_pincer((sign * 0.12, 0.30, 0.22), shade(color, 0.95),
                         shade(accent, 1.2), sign))
    mesh.add(combine(*[ball((sign * 0.04, 0.35, 0.27), 0.02, (30, 24, 20), segments=4,
                            rings=2) for sign in (-1, 1)],
                     *[spike((sign * 0.03, 0.38, 0.19), (sign * 0.015, 0.42, 0.17), 0.012,
                             shade(accent, 1.1), sides=3) for sign in (-1, 1)]))
    pts = [(0.0, -0.34, 0.22), (0.0, -0.50, 0.28), (0.0, -0.60, 0.42), (0.0, -0.60, 0.58),
           (0.0, -0.50, 0.70), (0.0, -0.36, 0.72)]
    mesh.add(combine(*[ball(p, 0.085 - i * 0.008, shade(accent, 0.92 + 0.04 * (i % 2)),
                            segments=7, rings=3) for i, p in enumerate(pts)],
                     tube(pts, [0.065 - i * 0.008 for i in range(6)], shade(accent, 0.85),
                          sides=6)))
    mesh.add(combine(ball((0.0, -0.28, 0.70), 0.06, (214, 196, 150), segments=6, rings=3),
                     tube([(0.0, -0.26, 0.70), (0.0, -0.20, 0.66), (0.0, -0.17, 0.58)],
                          [0.03, 0.018, 0.002], (214, 196, 150), sides=4, caps=False),
                     glowing(ball((0.0, -0.17, 0.555), 0.018, (140, 200, 120),
                                  segments=4, rings=2), 0.8)))
    return mesh


def build_ripper(color: Color, accent: Color | None = None) -> Mesh:
    """Ripper: a horned, spined demon lump with a fang-ringed maw."""
    accent = accent or shade(color, 0.62)
    mesh = Mesh()
    mesh.add(loft([(0.06, 0.26, 0.24), (0.18, 0.42, 0.40, 0.0, -0.02),
                   (0.36, 0.44, 0.42, 0.0, -0.04), (0.56, 0.36, 0.34, 0.0, -0.06),
                   (0.70, 0.18, 0.18, 0.0, -0.08), (0.76, 0.04, 0.04, 0.0, -0.08)],
                  color, sides=12, tones=(0.78, 0.92, 1.02, 1.08, 1.12)))
    maw = [hloft([(0.46, 0.21, 0.17, 0.0, 0.34), (0.40, 0.16, 0.13, 0.0, 0.34)],
                 (28, 12, 26), sides=10),
           tube([(math.cos(a) * 0.22, 0.43, 0.34 + math.sin(a) * 0.18)
                 for a in [i * math.tau / 12 for i in range(13)]], 0.03,
                (120, 40, 46), sides=4, caps=False)]
    for i in range(10):
        a = math.tau * i / 10
        maw.append(spike((math.cos(a) * 0.19, 0.45, 0.34 + math.sin(a) * 0.15),
                         (math.cos(a) * 0.08, 0.49, 0.34 + math.sin(a) * 0.06), 0.022,
                         (232, 220, 198), sides=3))
    mesh.add(combine(*maw))
    spikes = []
    for row, y in enumerate((-0.25, -0.05, 0.15)):
        for x in (-0.22, 0.0, 0.22):
            spikes.append(spike((x * 0.9, y, 0.66 - abs(x) * 0.3),
                                (x * 1.3, y - 0.08, 0.90 - abs(x) * 0.5 - row * 0.03),
                                0.05, shade(accent, 1.16), sides=4))
    mesh.add(combine(*spikes))
    legs = []
    for y in (0.18, -0.18):
        for sign in (-1, 1):
            legs.append(_leg([(sign * 0.26, y, 0.24), (sign * 0.34, y + 0.04, 0.12),
                              (sign * 0.30, y + 0.06, 0.03)], [0.07, 0.05, 0.04],
                             shade(accent, 0.9), toes=3, claws=(226, 212, 196)))
    mesh.add(combine(*legs))
    for sign in (-1, 1):
        mesh.add(combine(tube([(sign * 0.12, 0.22, 0.66), (sign * 0.26, 0.26, 0.80),
                               (sign * 0.30, 0.16, 0.92)], [0.05, 0.03, 0.004],
                              shade(accent, 1.2), sides=5, caps=False),
                         glowing(ball((sign * 0.14, 0.40, 0.56), 0.035, (250, 200, 96),
                                      ry=0.02, segments=5, rings=2), 0.8)))
    return mesh




def build_mimic(color: Color, accent: Color | None = None, wood: Color = (116, 80, 66),
                trim: Color = (126, 92, 78), iron: Color = (82, 78, 80),
                rank: int = 0) -> Mesh:
    """Mimic: a living chest; open lid with fangs, tongue, eye and stubby legs.

    ``rank`` 1 and 2 wear the gold and the diamond chest they were posing as.
    """
    teeth = (226, 214, 186) if rank < 2 else (206, 240, 255)
    mesh = Mesh()
    box_parts = [slab((0.0, 0.0, 0.17), 0.74, 0.50, 0.32, wood, bevel=0.02)]
    for k in range(3):
        box_parts.append(slab((0.0, 0.252, 0.06 + k * 0.105), 0.70, 0.006, 0.006,
                              shade(wood, 0.6)))
    for x in (-0.30, 0.30):
        box_parts.append(slab((x, 0.0, 0.18), 0.07, 0.53, 0.37, iron, bevel=0.01))
    mesh.add(combine(*box_parts))
    lid = [hloft([(0.23, 0.38, 0.02, 0.0, 0.38), (0.16, 0.38, 0.10, 0.0, 0.50),
                  (-0.04, 0.38, 0.16, 0.0, 0.58), (-0.26, 0.38, 0.10, 0.0, 0.52),
                  (-0.31, 0.38, 0.02, 0.0, 0.44)], trim, sides=4)]
    for x in (-0.30, 0.30):
        lid.append(slab((x, -0.05, 0.51), 0.075, 0.50, 0.18, iron, pitch=-0.45))
    mesh.add(combine(*lid))
    maw = [slab((0.0, 0.05, 0.36), 0.64, 0.40, 0.04, (38, 22, 22)),
           hloft([(0.30, 0.04, 0.03, 0.0, 0.40), (0.18, 0.11, 0.035, 0.03, 0.40),
                  (0.0, 0.08, 0.03, 0.0, 0.40)], (170, 70, 80), sides=6)]
    for i in range(7):
        x = -0.27 + i * 0.09
        maw.append(spike((x, 0.24, 0.33), (x, 0.25, 0.44), 0.025, teeth, sides=3))
        maw.append(spike((x + 0.045, 0.18, 0.50), (x + 0.045, 0.20, 0.40), 0.022, teeth,
                         sides=3))
    mesh.add(combine(*maw))
    mesh.add(combine(slab((0.0, 0.26, 0.26), 0.10, 0.04, 0.12, (232, 206, 120), bevel=0.02),
                     ball((0.0, 0.285, 0.24), 0.02, (60, 40, 20), segments=4, rings=2)))
    mesh.add(combine(ball((0.0, 0.10, 0.64), 0.07, (240, 226, 200), segments=6, rings=3),
                     ball((0.0, 0.165, 0.65), 0.035, (24, 18, 16), ry=0.012, segments=5,
                          rings=2)))
    mesh.add(combine(*[_leg([(x, y, 0.06), (x * 1.2, y * 1.15, 0.03),
                             (x * 1.3, y * 1.3, 0.0)], [0.04, 0.03, 0.02],
                            shade(wood, 0.8), toes=2, claws=teeth)
                       for x in (-0.28, 0.28) for y in (-0.18, 0.18)]))
    if rank == 1:
        # Horns of twisted gold and a second row of golden tusks.
        for sign in (-1, 1):
            mesh.add(combine(tube([(sign * 0.32, -0.04, 0.58), (sign * 0.42, 0.02, 0.70),
                                   (sign * 0.38, 0.10, 0.84)], [0.045, 0.035, 0.006], iron,
                                  sides=6),
                             spike((sign * 0.36, 0.22, 0.30), (sign * 0.42, 0.34, 0.46),
                                   0.045, iron, sides=5)))
    elif rank == 2:
        # Crystals have grown through the lid.
        shards = []
        for x, y, z, high in ((-0.26, -0.10, 0.56, 0.24), (-0.10, -0.16, 0.58, 0.32),
                              (0.10, -0.14, 0.58, 0.27), (0.27, -0.08, 0.56, 0.21)):
            shards.append(glowing(spike((x, y, z - 0.04), (x * 1.25, y - 0.05, z + high),
                                        0.060, (120, 226, 255), sides=5), 0.6))
        mesh.add(combine(*shards))
        for sign in (-1, 1):
            mesh.add(glowing(spike((sign * 0.36, 0.18, 0.26), (sign * 0.44, 0.32, 0.44), 0.05,
                                   (150, 236, 255), sides=5), 0.5))
    return mesh


def build_mimic_gold(color: Color, accent: Color | None = None) -> Mesh:
    return build_mimic(color, accent, (116, 48, 34), (130, 56, 38), (222, 178, 74), 1)


def build_mimic_diamond(color: Color, accent: Color | None = None) -> Mesh:
    return build_mimic(color, accent, (66, 88, 126), (78, 104, 146), (196, 206, 220), 2)


def build_yog_spawn(color: Color, accent: Color | None = None) -> Mesh:
    """Spawn of Yog: a fleshy bulb with one huge staring eye and tendrils."""
    flesh = shade(color, 0.9)
    mesh = Mesh()
    mesh.add(loft([(0.04, 0.16, 0.15), (0.12, 0.22, 0.21), (0.26, 0.21, 0.20),
                   (0.38, 0.14, 0.14), (0.46, 0.04, 0.04)], flesh, sides=10,
                  tones=(0.82, 1.0, 1.06, 1.1)))
    mesh.add(combine(ball((0.0, 0.14, 0.26), 0.12, (238, 214, 238), ry=0.09, segments=8,
                          rings=4),
                     ball((0.0, 0.215, 0.27), 0.06, (150, 50, 120), ry=0.02, segments=7,
                          rings=2),
                     ball((0.0, 0.23, 0.27), 0.03, (30, 10, 36), ry=0.012, segments=5,
                          rings=2),
                     shell([(0.17, 0.15, 0.14, 0.0, 0.02), (0.27, 0.16, 0.16, 0.0, 0.03),
                            (0.37, 0.13, 0.13, 0.0, 0.02)], shade(flesh, 1.1),
                           opening=1.6, sides=7)))
    tendrils = []
    for i in range(5):
        a = math.tau * i / 5 + 0.6
        pts = [(math.cos(a) * 0.15, math.sin(a) * 0.15, 0.30),
               (math.cos(a) * 0.30, math.sin(a) * 0.30, 0.40),
               (math.cos(a + 0.4) * 0.40, math.sin(a + 0.4) * 0.40, 0.30),
               (math.cos(a + 0.7) * 0.44, math.sin(a + 0.7) * 0.44, 0.12)]
        tendrils.append(tube(pts, [0.045, 0.035, 0.022, 0.004], shade(color, 0.8),
                             sides=5, caps=False))
    mesh.add(combine(*tendrils))
    mesh.add(combine(*[ball((math.cos(a) * 0.18, math.sin(a) * 0.17, 0.10), 0.03,
                            shade(color, 1.3), segments=4, rings=2)
                       for a in (1.0, 2.6, 4.2)]))
    return mesh


# ---------------------------------------------------------------------------
# Detailed rebuilds that keep the editor part order of earlier stages
# (rat, bat, spider, crab, golem, skeleton).  Part comments give the index.
# ---------------------------------------------------------------------------

def _split_leg(base, a: float, reach: float, height: float, color: Color, sign: int,
               r: float = 0.03) -> tuple[Mesh, Mesh]:
    """An arthropod leg as (upper, lower) meshes meeting at the knee."""
    dx, dy = math.cos(a), math.sin(a)
    knee = (base[0] + sign * reach * 0.45 * dx, base[1] + reach * 0.45 * dy, height)
    foot = (base[0] + sign * reach * dx, base[1] + reach * dy, 0.0)
    mid = ((knee[0] + foot[0]) / 2 + sign * 0.02, (knee[1] + foot[1]) / 2, height * 0.45)
    upper = combine(tube([base, knee], [r, r * 0.85], color, sides=5),
                    ball(knee, r * 1.05, shade(color, 1.1), segments=5, rings=2))
    lower = tube([knee, mid, foot], [r * 0.8, r * 0.6, r * 0.15], shade(color, 0.86),
                 sides=5, caps=False)
    return upper, lower


def build_rat(color: Color, accent: Color | None = None) -> Mesh:
    """Sewer rat facing +Y; parts keep the stage-7 order (tail asset is part 6)."""
    from game.render3d.rat_tail_low import COLORS, FACES, VERTICES
    fur = color
    pink = mix(color, (214, 150, 150), 0.6)
    mesh = Mesh()
    # The far tail beyond the baked asset joins the body part, so the
    # stage-7 count of 12 parts stays unchanged.
    pts = []
    for i in range(7):
        t = i / 6
        pts.append((math.sin(t * 3.0) * 0.12 * t, -0.60 - t * 0.40,
                    0.155 - 0.12 * t + 0.03 * math.sin(t * 6)))
    tail_end = tube(pts, [0.03 - 0.026 * (i / 6) for i in range(7)], pink, sides=5,
                    caps=False)
    # 0 body with pale belly.
    mesh.add(combine(tail_end, hloft([(0.22, 0.13, 0.12, 0.0, 0.22), (0.02, 0.19, 0.16, 0.0, 0.21),
                            (-0.18, 0.18, 0.15, 0.0, 0.19), (-0.31, 0.09, 0.08, 0.0, 0.15)],
                           fur, sides=9, tones=(1.02, 0.97, 0.92)),
                     hloft([(0.18, 0.10, 0.06, 0.0, 0.14), (0.0, 0.15, 0.07, 0.0, 0.11),
                            (-0.18, 0.13, 0.06, 0.0, 0.10)], shade(fur, 1.18), sides=6)))
    # 1 head and snout.
    mesh.add(hloft([(0.47, 0.012, 0.012, 0.0, 0.16), (0.42, 0.045, 0.045, 0.0, 0.17),
                    (0.32, 0.095, 0.09, 0.0, 0.205), (0.20, 0.14, 0.13, 0.0, 0.22),
                    (0.14, 0.13, 0.12, 0.0, 0.22)], shade(fur, 1.06), sides=9,
                   tones=(1.1, 1.08, 1.04, 1.0)))
    ears, legs = {}, {}
    for sign in (-1, 1):
        ear = [(sign * 0.07, 0.24, 0.29), (sign * 0.13, 0.22, 0.33),
               (sign * 0.14, 0.24, 0.40), (sign * 0.09, 0.26, 0.40)]
        ears[sign] = combine(panel(ear if sign > 0 else ear[::-1], pink, thickness=0.012),
                             loft([(0.28, 0.03, 0.02, sign * 0.10, 0.245),
                                   (0.33, 0.035, 0.015, sign * 0.11, 0.24)], fur, sides=5))
        # Legs are built around their foot so the part offset is the foot spot.
        fx, fy = sign * 0.13, 0.25
        legs[('f', sign)] = (_leg([(0.0, -0.09, 0.16), (0.0, -0.03, 0.08), (0.0, 0.0, 0.02)],
                                  [0.04, 0.025, 0.018], fur, toes=3, claws=pink),
                             (fx, fy, 0.0))
        hx, hy = sign * 0.16, -0.12
        legs[('h', sign)] = (_leg([(-sign * 0.01, -0.04, 0.18), (sign * 0.01, 0.02, 0.08),
                                   (0.0, -0.06, 0.03), (0.0, 0.0, 0.015)],
                                  [0.07, 0.045, 0.025, 0.02], fur, toes=3, claws=pink),
                              (hx, hy, 0.0))
    mesh.add(ears[-1])                                    # 2 ear L
    mesh.add(legs[('f', -1)][0], offset=legs[('f', -1)][1])  # 3 front foot L
    mesh.add(ears[1])                                     # 4 ear R
    mesh.add(legs[('f', 1)][0], offset=legs[('f', 1)][1])    # 5 front foot R
    # 6 the baked tail asset, turned to trail behind (-Y) the +Y-facing body.
    mesh.add(Mesh([(-v[1], v[0], v[2]) for v in VERTICES],
                  [Face(tuple(row[:3]), COLORS[row[3]]) for row in FACES]),
             offset=(0.0, -0.42, 0.0))
    eye = lambda s: combine(ball((s * 0.055, 0.36, 0.245), 0.022, (18, 16, 16),
                                 segments=5, rings=2),
                            ball((s * 0.06, 0.37, 0.255), 0.007, (230, 230, 230),
                                 segments=3, rings=2))
    mesh.add(eye(-1))                                     # 7 eye L
    mesh.add(legs[('h', -1)][0], offset=legs[('h', -1)][1])  # 8 hind foot L
    mesh.add(legs[('h', 1)][0], offset=legs[('h', 1)][1])    # 9 hind foot R
    mesh.add(eye(1))                                      # 10 eye R
    # 11 muzzle: nose, incisors and whiskers.
    muzzle = [ball((0.0, 0.475, 0.165), 0.018, (190, 110, 120), segments=5, rings=2),
              slab((0.0, 0.445, 0.115), 0.03, 0.012, 0.04, (236, 210, 140)),
              hloft([(0.46, 0.03, 0.03, 0.0, 0.15), (0.38, 0.06, 0.05, 0.0, 0.15)],
                    shade(fur, 1.15), sides=6)]
    for sign in (-1, 1):
        for k in (-1, 0, 1):
            muzzle.append(tube([(sign * 0.03, 0.44, 0.17),
                                (sign * 0.16, 0.46 + k * 0.02, 0.17 + k * 0.025)],
                               [0.003, 0.001], (220, 210, 200), sides=3, caps=False))
    mesh.add(combine(*muzzle))
    return mesh


def build_bat(color: Color, accent: Color | None = None) -> Mesh:
    """Cave bat; parts keep the stage-8 order: body, wings, ears, eyes."""
    membrane = shade(color, 0.72)
    bone = shade(color, 1.25)
    mesh = Mesh()
    body = [loft([(0.24, 0.05, 0.05), (0.30, 0.12, 0.10), (0.40, 0.13, 0.11),
                  (0.48, 0.09, 0.08)], color, sides=8, tones=(0.85, 1.0, 1.05)),
            ball((0.0, 0.07, 0.53), 0.085, shade(color, 1.05), ry=0.08, rz=0.07,
                 segments=7, rings=3),
            hloft([(0.20, 0.02, 0.02, 0.0, 0.51), (0.13, 0.05, 0.045, 0.0, 0.52)],
                  shade(color, 0.95), sides=6)]
    for sign in (-1, 1):
        body.append(spike((sign * 0.015, 0.19, 0.49), (sign * 0.015, 0.19, 0.455), 0.006,
                          (240, 236, 220), sides=3))
        body.append(_leg([(sign * 0.06, -0.02, 0.26), (sign * 0.07, -0.04, 0.17)],
                         [0.02, 0.012], shade(color, 0.8), toes=3,
                         claws=(230, 220, 200)))
    mesh.add(combine(*body))                              # 0 body
    for sign in (-1, 1):                                  # 1 wing L, 2 wing R
        sh = (sign * 0.10, 0.02, 0.44)
        el = (sign * 0.30, 0.06, 0.54)
        wr = (sign * 0.48, 0.02, 0.50)
        tips = [(sign * 0.74, 0.0, 0.58), (sign * 0.80, -0.05, 0.42),
                (sign * 0.64, -0.08, 0.30)]
        wing = [tube([sh, el, wr], [0.022, 0.018, 0.012], bone, sides=4, caps=False)]
        for tip in tips:
            wing.append(tube([wr, tip], [0.010, 0.003], bone, sides=3, caps=False))
        fan = [el] + tips + [(sign * 0.40, -0.06, 0.32), (sign * 0.14, -0.02, 0.32), sh]
        for a, b in zip(fan, fan[1:]):
            wing.append(panel([wr, a, b] if sign > 0 else [wr, b, a], membrane))
        wing.append(spike(wr, (sign * 0.50, 0.06, 0.58), 0.012, bone, sides=3))
        mesh.add(combine(*wing))
    for sign in (-1, 1):                                  # 3, 4 ears
        ear = [(sign * 0.03, 0.06, 0.58), (sign * 0.10, 0.05, 0.56),
               (sign * 0.10, 0.07, 0.72)]
        mesh.add(panel(ear if sign > 0 else ear[::-1], shade(color, 1.15), thickness=0.01))
    for sign in (-1, 1):                                  # 5, 6 eyes
        mesh.add(glowing(ball((sign * 0.04, 0.145, 0.55), 0.014, (220, 60, 50),
                              segments=4, rings=2), 0.6))
    return mesh


def build_spider(color: Color, accent: Color | None = None) -> Mesh:
    """Cave spider; parts keep the stage-8 order: body, head, 8 upper legs,
    3 eye groups, 8 lower legs."""
    dark = shade(color, 0.72)
    mesh = Mesh()
    mesh.add(combine(                                     # 0 abdomen and thorax
        hloft([(-0.08, 0.10, 0.08, 0.0, 0.24), (-0.22, 0.28, 0.22, 0.0, 0.30),
               (-0.40, 0.30, 0.24, 0.0, 0.32), (-0.58, 0.20, 0.17, 0.0, 0.30),
               (-0.68, 0.04, 0.04, 0.0, 0.27)], color, sides=10,
              tones=(1.0, 1.06, 1.0, 0.9)),
        hloft([(0.18, 0.14, 0.10, 0.0, 0.24), (0.04, 0.16, 0.11, 0.0, 0.24),
               (-0.08, 0.10, 0.08, 0.0, 0.23)], shade(color, 1.1), sides=8),
        *[slab((0.0, -0.30 - i * 0.09, 0.54 - i * 0.03), 0.12 - 0.02 * i, 0.04, 0.012,
               shade(color, 1.6), pitch=0.2 * i) for i in range(3)]))
    head = [hloft([(0.26, 0.06, 0.05, 0.0, 0.22), (0.16, 0.11, 0.09, 0.0, 0.24)],
                  shade(color, 1.15), sides=8)]
    for sign in (-1, 1):
        head.append(tube([(sign * 0.04, 0.24, 0.20), (sign * 0.045, 0.30, 0.14),
                          (sign * 0.02, 0.31, 0.08)], [0.03, 0.022, 0.003], dark,
                         sides=5, caps=False))
        head.append(tube([(sign * 0.09, 0.22, 0.20), (sign * 0.14, 0.32, 0.18),
                          (sign * 0.12, 0.36, 0.12)], [0.018, 0.014, 0.008],
                         shade(color, 0.9), sides=4))
    mesh.add(combine(*head))                              # 1 head, fangs, palps
    lowers = []
    for k in range(4):                                    # 2..9 upper legs
        for sign in (-1, 1):
            upper, lower = _split_leg((sign * 0.10, 0.12 - k * 0.07, 0.25),
                                      0.55 - k * 0.38, 0.52, 0.46,
                                      shade(color, 0.92 - 0.04 * k), sign, 0.03)
            mesh.add(upper)
            lowers.append(lower)
    eye_white = (200, 220, 240)                           # 10..12 eye groups
    mesh.add(combine(*[ball((s * 0.035, 0.24, 0.31), 0.025, eye_white, segments=5, rings=2)
                       for s in (-1, 1)]))
    mesh.add(combine(*[ball((s * 0.08, 0.21, 0.30), 0.018, eye_white, segments=5, rings=2)
                       for s in (-1, 1)]))
    mesh.add(combine(*[ball((s * x, 0.21, 0.28), r, eye_white, segments=4, rings=2)
                       for s in (-1, 1) for x, r in ((0.10, 0.013), (0.05, 0.014))]))
    for lower in lowers:                                  # 13..20 lower legs
        mesh.add(lower)
    return mesh


def build_crab(color: Color, accent: Color | None = None) -> Mesh:
    """Giant crab; parts keep the stage-7 order (shell, ridge, plate, legs 3-10,
    pincers 11-18, eyes 19-24, mouth 25, legs 26-33)."""
    accent = accent or shade(color, 0.7)
    mesh = Mesh()
    mesh.add(loft([(0.10, 0.30, 0.24, 0.0, 0.0), (0.20, 0.40, 0.30, 0.0, 0.02),
                   (0.30, 0.38, 0.28, 0.0, 0.0), (0.36, 0.26, 0.18, 0.0, -0.02)],
                  color, sides=12, tones=(0.82, 0.98, 1.1)))          # 0 shell
    mesh.add(combine(*[spike((math.cos(a) * 0.40, math.sin(a) * 0.30 + 0.02, 0.22),
                             (math.cos(a) * 0.48, math.sin(a) * 0.36 + 0.02, 0.24), 0.03,
                             shade(color, 1.15), sides=3)
                       for a in (0.3, 0.8, 2.34, 2.84)]))            # 1 rim spines
    mesh.add(combine(*[ball((x, y, 0.35), 0.03, shade(color, 1.2), rz=0.015, segments=5,
                            rings=2)
                       for x, y in ((-0.12, 0.05), (0.10, -0.06), (0.0, 0.12),
                                    (0.16, 0.08), (-0.16, -0.08))]))  # 2 shell bumps
    legs = []
    for k in range(4):
        for sign in (-1, 1):
            legs.append(_split_leg((sign * 0.30, 0.12 - k * 0.09, 0.18), 0.4 - k * 0.4,
                                   0.40, 0.30, shade(accent, 1.0 - 0.04 * k), sign, 0.03))
    for upper, lower in legs[:4]:                         # 3..10
        mesh.add(upper)
        mesh.add(lower)
    for sign in (-1, 1):                                  # 11..14 L, 15..18 R pincer
        size = 1.35 if sign > 0 else 0.95
        sh = (sign * 0.22, 0.20, 0.20)
        elbow = (sh[0] + sign * 0.18 * size, sh[1] + 0.08 * size, sh[2] + 0.06 * size)
        wrist = (sh[0] + sign * 0.14 * size, sh[1] + 0.28 * size, sh[2] + 0.04 * size)
        shell_c = shade(color, 1.05)
        mesh.add(tube([sh, elbow, wrist], [0.04 * size, 0.036 * size, 0.045 * size],
                      shell_c, sides=6))
        mesh.add(hloft([(wrist[1] + 0.12 * size, 0.04 * size, 0.035 * size, wrist[0],
                         wrist[2]),
                        (wrist[1] + 0.06 * size, 0.07 * size, 0.055 * size, wrist[0],
                         wrist[2]),
                        (wrist[1] - 0.03 * size, 0.05 * size, 0.045 * size, wrist[0],
                         wrist[2])], shade(shell_c, 1.1), sides=7))
        tip = (60, 40, 36)
        mesh.add(tube([(wrist[0] + sign * 0.02 * size, wrist[1] + 0.10 * size, wrist[2]),
                       (wrist[0] + sign * 0.03 * size, wrist[1] + 0.18 * size, wrist[2]),
                       (wrist[0] - sign * 0.005, wrist[1] + 0.25 * size, wrist[2])],
                      [0.03 * size, 0.02 * size, 0.003], shade(shell_c, 1.2), sides=4,
                      caps=False))
        mesh.add(tube([(wrist[0] - sign * 0.03 * size, wrist[1] + 0.08 * size, wrist[2]),
                       (wrist[0] - sign * 0.04 * size, wrist[1] + 0.15 * size, wrist[2]),
                       (wrist[0] - sign * 0.005, wrist[1] + 0.21 * size, wrist[2])],
                      [0.022 * size, 0.016 * size, 0.003], tip, sides=4, caps=False))
    for sign in (-1, 1):                                  # 19..24 eyestalks
        mesh.add(tube([(sign * 0.08, 0.24, 0.32), (sign * 0.10, 0.28, 0.48)], 0.02,
                      shade(color, 0.84), sides=4))
        mesh.add(ball((sign * 0.10, 0.28, 0.50), 0.04, (238, 236, 226), segments=5,
                      rings=3))
        mesh.add(ball((sign * 0.10, 0.31, 0.51), 0.018, (24, 20, 20), segments=4,
                      rings=2))
    mesh.add(combine(slab((0.0, 0.29, 0.14), 0.16, 0.04, 0.06, (52, 34, 30)),
                     *[tube([(x, 0.30, 0.12), (x, 0.33, 0.07)], [0.01, 0.002],
                            (90, 60, 50), sides=3, caps=False)
                       for x in (-0.04, 0.0, 0.04)]))     # 25 mouth
    for upper, lower in legs[4:]:                         # 26..33
        mesh.add(upper)
        mesh.add(lower)
    return mesh


def build_golem(color: Color, accent: Color | None = None) -> Mesh:
    """Stone golem; parts keep the stage-9 order (legs/arms 0-3, torso 4,
    head 5, eyes 6-7, shoulders/fists 8-11, chest plates 12-13)."""
    rune = (240, 190, 90)
    mesh = Mesh()
    for sign in (-1, 1):                                  # 0 leg L, 1 arm L, 2/3 R
        mesh.add(combine(slab((sign * 0.19, 0.0, 0.20), 0.20, 0.24, 0.40,
                              shade(color, 0.75), bevel=0.05),
                         slab((sign * 0.20, 0.05, 0.05), 0.26, 0.32, 0.10,
                              shade(color, 0.68), bevel=0.06),
                         slab((sign * 0.18, 0.01, 0.34), 0.23, 0.26, 0.12,
                              shade(color, 0.85), yaw=0.2 * sign, bevel=0.04)))
        mesh.add(combine(slab((sign * 0.40, 0.0, 0.72), 0.22, 0.22, 0.34,
                              shade(color, 0.88), bevel=0.05),
                         slab((sign * 0.43, 0.04, 0.52), 0.18, 0.20, 0.16,
                              shade(color, 0.84), yaw=-0.2 * sign, bevel=0.05)))
    mesh.add(combine(slab((0.0, 0.0, 0.70), 0.62, 0.38, 0.62, color, bevel=0.10),
                     slab((0.0, 0.01, 0.46), 0.50, 0.32, 0.16, shade(color, 0.9),
                          bevel=0.06)))                   # 4 torso
    mesh.add(combine(slab((0.0, 0.03, 1.12), 0.30, 0.26, 0.24, shade(color, 1.18),
                          bevel=0.06),
                     slab((0.0, 0.10, 1.20), 0.32, 0.12, 0.06, shade(color, 1.0),
                          bevel=0.02),
                     slab((0.0, 0.0, 1.00), 0.16, 0.14, 0.06, shade(color, 0.9))))  # 5 head
    for x in (-0.07, 0.07):                               # 6, 7 eyes
        mesh.add(glowing(slab((x, 0.165, 1.13), 0.07, 0.02, 0.035, rune), 0.9))
    for sign in (-1, 1):                                  # 8 shoulder/9 fist L, 10/11 R
        mesh.add(slab((sign * 0.38, 0.0, 0.94), 0.26, 0.30, 0.20, shade(color, 0.96),
                      yaw=0.15 * sign, bevel=0.06))
        mesh.add(combine(slab((sign * 0.44, 0.08, 0.34), 0.26, 0.28, 0.18,
                              shade(color, 0.80), bevel=0.07),
                         *[slab((sign * 0.44 + k * 0.06, 0.23, 0.30), 0.05, 0.03, 0.08,
                                shade(color, 0.72)) for k in (-1, 0, 1)]))
    mesh.add(combine(slab((0.0, 0.17, 0.80), 0.40, 0.08, 0.24, shade(color, 1.06),
                          bevel=0.04),
                     glowing(combine(slab((0.0, 0.215, 0.80), 0.03, 0.01, 0.20, rune),
                                     slab((0.0, 0.215, 0.84), 0.16, 0.01, 0.03, rune)),
                             0.9)))                       # 12 chest plate
    mesh.add(combine(slab((0.0, 0.17, 0.58), 0.34, 0.07, 0.14, shade(color, 1.0),
                          bevel=0.03),
                     glowing(panel([(-0.06, 0.207, 0.62), (0.06, 0.207, 0.62),
                                    (0.0, 0.207, 0.56)], rune), 0.9)))  # 13 belly plate
    moss = (86, 110, 64)                                  # 14 moss and crown shards
    mesh.add(combine(slab((-0.20, -0.06, 1.03), 0.22, 0.30, 0.04, moss, yaw=0.3),
                     slab((0.36, -0.02, 1.045), 0.18, 0.24, 0.035, shade(moss, 0.9)),
                     *[spike((x, -0.02, 1.24), (x * 1.2, -0.06, 1.34), 0.04,
                             shade(color, 1.2), sides=4) for x in (-0.10, 0.0, 0.11)]))
    return mesh


def build_bone_skeleton(color: Color, accent: Color | None = None) -> Mesh:
    """The necromancer's servant: a skeleton with burning red eyes."""
    from game.render3d.gnoll_model import RAGE_EYE
    return build_skeleton(color, accent, glow=RAGE_EYE, eye_size=0.036)


def build_swarm(color: Color, accent: Color | None = None) -> Mesh:
    """A buzzing cloud of fat flies around one dark, seething core."""
    shell_tones = ((58, 66, 60), (46, 58, 72), (72, 66, 48))
    wing = (190, 202, 206)
    eye = (196, 44, 36)
    mesh = Mesh()
    rng = random.Random(41)

    def fly(center, yaw: float, size: float, tone: Color, spread: float) -> Mesh:
        """One fly looking along +Y before it is turned by ``yaw``."""
        parts = [hloft([(0.095, 0.040, 0.038, 0.0, 0.0), (0.03, 0.062, 0.058, 0.0, 0.006),
                        (-0.07, 0.074, 0.062, 0.0, -0.004), (-0.17, 0.028, 0.026, 0.0, -0.020)],
                       tone, sides=6, tones=(1.2, 1.0, 0.8)),
                 ball((0.0, 0.115, 0.004), 0.042, shade(tone, 0.8), segments=5, rings=2)]
        for sign in (-1, 1):
            parts.append(glowing(ball((sign * 0.032, 0.135, 0.018), 0.025, eye,
                                      segments=5, rings=2), 0.45))
            root = (sign * 0.03, 0.02, 0.055)
            tip = [(sign * 0.20, 0.03, 0.055 + spread), (sign * 0.235, -0.07, 0.05 + spread),
                   (sign * 0.13, -0.13, 0.055 + spread * 0.5)]
            blade = [root] + tip
            blade = blade if sign < 0 else blade[::-1]
            parts.append(panel(blade, wing))
            parts.append(panel(blade[::-1], shade(wing, 0.75)))
            for step in (-0.04, 0.03):
                parts.append(tube([(sign * 0.04, step, -0.035), (sign * 0.085, step, -0.075)],
                                  0.007, (30, 30, 32), sides=3, caps=False))
        return combine(*parts).scaled(size).rotated_z(yaw).translated(center)

    # Three flies fill the core, eleven circle around it at different heights.
    spots = [((0.0, 0.06, 0.86), 0.2, 1.45), ((-0.12, -0.10, 0.70), 2.3, 1.25),
             ((0.14, -0.04, 1.02), -1.7, 1.25)]
    for index in range(11):
        angle = index * 2.399
        reach = 0.26 + 0.20 * rng.random()
        spots.append(((math.cos(angle) * reach, math.sin(angle) * reach,
                       0.42 + 0.92 * ((index * 5) % 11) / 11.0),
                      angle + math.pi * (0.35 + 0.3 * rng.random()),
                      0.85 + 0.35 * rng.random()))
    for index, (center, yaw, size) in enumerate(spots):
        mesh.add(fly(center, yaw, size, shell_tones[index % 3],
                     0.10 if index % 2 else -0.01))
    return mesh


def build_skeleton(color: Color, accent: Color | None = None,
                   glow: Color = (120, 200, 230),
                   eye_size: float = 0.02) -> Mesh:
    """Risen skeleton; parts keep the stage-9 order (legs/arms 0-3, spine 4,
    ribs 5-7, skull 8, eyes 9-10, sword 11, hips 12, collar 13, feet 14-15,
    jaw 16, sword hand 17) with the off hand and buckler appended."""
    bone = color
    mesh = Mesh()
    wrists = {}
    for sign in (-1, 1):                                  # 0 leg L, 1 arm L, 2/3 R
        hip, knee, ankle = ((sign * 0.10, 0.0, 0.44), (sign * 0.115, 0.04, 0.24),
                            (sign * 0.12, 0.0, 0.06))
        mesh.add(combine(_bone_limb([hip, knee], bone, 0.026),
                         _bone_limb([knee, ankle], bone, 0.022)))
        sh = (sign * 0.23, -0.01, 0.84)
        if sign > 0:
            el, wr = (0.27, 0.02, 0.64), (0.27, 0.18, 0.58)
        else:
            el, wr = (-0.29, 0.02, 0.63), (-0.27, 0.16, 0.50)
        mesh.add(combine(ball(sh, 0.04, bone, segments=5, rings=2),
                         _bone_limb([sh, el], bone, 0.022),
                         _bone_limb([el, wr], bone, 0.018)))
        wrists[sign] = wr
    mesh.add(combine(*[ball((0.0, -0.03, 0.46 + i * 0.055), 0.03, shade(bone, 1.02),
                            ry=0.028, rz=0.022, segments=5, rings=2)
                       for i in range(8)],
                     tube([(0.0, -0.03, 0.44), (0.0, -0.03, 0.92)], 0.014,
                          shade(bone, 0.9), sides=4)))      # 4 spine
    mesh.add(ribcage((0.0, -0.02, 0.74), 0.34, 0.20, bone, count=5))  # 5 ribs
    mesh.add(tube([(0.0, 0.10, 0.84), (0.0, 0.12, 0.66)], 0.022, shade(bone, 1.05),
                  sides=4))                                 # 6 sternum
    mesh.add(fringe(0.47, 0.17, 0.10, 0.16, accent or (78, 66, 52), count=8,
                    seed=7))                                # 7 loincloth
    mesh.add(_skull((0.0, 0.02, 1.02), 0.135, bone, jaw=False))  # 8 skull
    for sign in (-1, 1):                                  # 9, 10 eye lights
        mesh.add(glowing(ball((sign * 0.048, 0.137, 1.025), eye_size, glow, ry=eye_size / 2,
                              segments=5, rings=2), 1.0))
    g = wrists[1]
    mesh.add(combine(tube([(g[0], g[1] - 0.02, g[2] - 0.06), (g[0], g[1] + 0.02, g[2] + 0.05)],
                          0.016, (92, 64, 42), sides=5),
                     tube([(g[0] - 0.07, g[1] + 0.03, g[2] + 0.06),
                           (g[0] + 0.07, g[1] + 0.03, g[2] + 0.06)], 0.014,
                          shade(METAL, 0.7), sides=4),
                     tube([(g[0], g[1] + 0.03, g[2] + 0.06), (g[0], g[1] + 0.10, g[2] + 0.40),
                           (g[0], g[1] + 0.14, g[2] + 0.62)], [0.032, 0.028, 0.003],
                          shade(METAL, 0.8), sides=4, flat=0.25),
                     slab((g[0], g[1] + 0.07, g[2] + 0.24), 0.04, 0.012, 0.06,
                          (130, 70, 40))))                  # 11 sword
    mesh.add(loft([(0.38, 0.16, 0.09), (0.45, 0.18, 0.10), (0.50, 0.10, 0.07)],
                  shade(bone, 0.94), sides=8))              # 12 pelvis
    mesh.add(tube([(-0.24, -0.01, 0.84), (0.0, 0.03, 0.86), (0.24, -0.01, 0.84)], 0.02,
                  bone, sides=4))                           # 13 collar
    for sign in (-1, 1):                                  # 14, 15 feet
        mesh.add(combine(slab((sign * 0.12, 0.05, 0.025), 0.075, 0.15, 0.045,
                              shade(bone, 0.95), bevel=0.02),
                         *[tube([(sign * 0.12 + t * 0.022, 0.12, 0.02),
                                 (sign * 0.12 + t * 0.026, 0.17, 0.01)], 0.009, bone,
                                sides=3, caps=False) for t in (-1, 0, 1)]))
    r = 0.135                                             # 16 jaw
    front = 0.02 + r * 0.86
    jaw_z = 1.02 - r * 0.62 - 0.02
    mesh.add(loft([(jaw_z - r * 0.18, r * 0.42, r * 0.22, 0.0, front - r * 0.34),
                   (jaw_z + r * 0.08, r * 0.62, r * 0.30, 0.0, front - r * 0.42)],
                  shade(bone, 0.9), sides=6))
    mesh.add(hand(wrists[1], (0.0, 1.0, -0.1), bone, size=0.95))   # 17 sword hand
    mesh.add(hand(wrists[-1], (0.2, 0.7, -0.6), bone, size=0.95))  # 18 off hand
    l = wrists[-1]                                        # 19 buckler
    mesh.add(combine(tube([(l[0] - 0.05, l[1] - 0.06, l[2] + 0.08),
                           (l[0] - 0.07, l[1] - 0.06, l[2] + 0.08)], 0.12,
                          (110, 82, 52), sides=10),
                     tube([(l[0] - 0.07, l[1] - 0.06, l[2] + 0.08),
                           (l[0] - 0.09, l[1] - 0.06, l[2] + 0.08)], [0.04, 0.02],
                          shade(METAL, 0.75), sides=6),
                     tube([(l[0] - 0.072, l[1] - 0.06, l[2] + 0.08),
                           (l[0] - 0.076, l[1] - 0.06, l[2] + 0.08)], 0.125,
                          shade(METAL, 0.6), sides=10, caps=False)))
    return mesh
