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




# ---------------------------------------------------------------------------
# Detailed rebuilds that keep the editor part order of earlier stages
# (rat, bat, spider, crab, golem, skeleton).  Part comments give the index.
# ---------------------------------------------------------------------------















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


