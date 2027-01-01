"""Software 3D world renderer.

Why software?  The game must run natively on Linux and Windows without extra
drivers or engines, and it must stay testable in a headless SDL session.  This
renderer builds a real 3D scene (meshes in tile space, a perspective camera,
depth sorting, per-face dynamic lighting and ground-projected shadows) and
rasterises it with pygame polygons.  It is intentionally low-poly: dark fantasy
silhouettes, torch light and fog do the atmosphere work.

Render order per frame:
    background -> static dungeon geometry -> shadows -> entities/props
    -> spell effects -> light halos -> fog/vignette -> floating combat text
The HUD is drawn afterwards by ``game/ui/hud.py``.
"""

from __future__ import annotations

import math
from collections import deque
from itertools import count, islice, repeat
import operator
import time
import traceback
from dataclasses import dataclass, replace
from functools import lru_cache
from types import SimpleNamespace

import pygame

try:  # Optional vectorised static projection; the Python path stays as fallback.
    import numpy as np
except Exception:  # pragma: no cover - exercised only without numpy
    np = None

from game import whip_settings
from game.config import TILE, VIEW_H, VIEW_W
from game.core import amulet, amulet_hall
from game.core import stairwell, wands
from game.core.world import (
    BOOKSHELF_BURN_SECONDS, CHASM, DOOR, FLOOR, LAVA, PILLAR, RUBBLE, SLUDGE,
    STAIRS, STATUE, WALL, WATER,
)
from game.data.items import (enchantment_of, visible_enchantment, find_item, item_display_color,
                             item_visual, split_upgrade, weapon_category, weapon_look, worn_key)
from game.render3d.camera import EYES, NEAR, Camera3D
from game.render3d.decor_placement import (
    place_boss_room_decor, place_region_decors, place_regional_signs,
    place_sewer_barrels,
)
from game.render3d.geometry import (
    Color, Face, Mesh, box, cone, cylinder, mix, octahedron, ring, shade, sphere,
)
from game.render3d.chest_models import chest_model, facing_camera
from game.render3d import gpu_painter, way_down
from game.render3d.load_guard import LoadGuard
from game.render3d.scenery_speed import OPEN_MODELS
from game.render3d.enemy_lod import LOD_FAR_PX, LOD_NEAR_PX, LOD_SKIP_PX, select_enemy_mesh
from game.render3d import mob_fx, mob_moves
from game.render3d.mob_models import MOB_BUILDERS
from game.render3d.mob_rig import added, blend
from game.render3d.models import (
    build_dressed_in_hand, build_model, build_player_parts, build_tall_grass, build_weapon_in_hand,
    RISEN_SPRITES, model_for_entity, torch_flame_z, two_handed_grip_delta,
)
from game.render3d import ability_fx, boss_fx, enemy_anim, fist_fx, gore_fx, hero_anim, surprise_fx
from game.render3d import regional_assets as RA
from game.render3d import weapon_pose as weapon_fx
from game.render3d import whip as whip_fx
from game.render3d.bookshelf_pilot_v2 import build_bookshelf
from game.render3d.overrides import (
    apply_overrides, has_overrides, overrides_signature,
)


# The 10 Hz static shading refresh is split into this many groups: each
# frame refreshes one group, so a light change costs 1/N of a full pass and
# never lands as a 20-30 ms spike on a single frame.
_SHADE_GROUPS = 3
# Tile faces are drawn in full detail near the camera focus and as a coarse
# Base proxy farther away: floors as 4 colour cells, walls as an 8x3 colour
# grid per exposed side plus the top cap.  The full native geometry stays in
# _static and in the near grid; only the far grid uses the proxy.  The detail
# radius is in tiles and grows as the camera zooms in.
_DETAIL_NEAR_BASE = 3.4
_DETAIL_NEAR_ZOOM = 5.0
_DETAIL_NEAR_MIN = 1.2
# Depth fog: starts at _FOG_START view depth, rises linearly over _FOG_SPAN
# and stops at _FOG_MAX.  Shared by the static fast path and _apply_fog.
_FOG_START = 9.0
_FOG_SPAN = 26.0
_FOG_MAX = 0.7
_FOG_MIN_AMOUNT = 0.01
_FIRST_ITEM = operator.itemgetter(0)


@lru_cache(maxsize=80)
def _bookshelf_visual(variant: int, state: str, frame: int):
    """Cached bookshelf pilot mesh with the existing per-part overrides."""
    mesh = build_bookshelf(variant, state, frame / 10.0)
    if state != "ash":
        try:
            mesh = apply_overrides(
                "bookshelf_burning" if state == "burning" else "bookshelf", mesh)
        except Exception:
            pass
    return mesh


def _plants_of(level):
    """Plants and Lotuses as ``(tile, model key)``."""
    yield from getattr(level, "plants", {}).items()
    for lotus in getattr(level, "lotuses", ()):
        yield (lotus["tx"], lotus["ty"]), "lotus"


def _well_state(level):
    """``(tile, model, glow)`` of the floor's well, or None."""
    if getattr(level, "well", None) is None:
        return None
    tile = int(level.well[0] // TILE), int(level.well[1] // TILE)
    glow = 0.0 if level.well_used else 0.25
    if level.well_kind != "wisdom":
        return tile, "well", glow
    step = math.ceil(level.well_fill * WELL_STEPS - 1e-6)
    return tile, "well_wisdom" if step >= WELL_STEPS else f"well_wisdom_{step}", glow


def _joined(entries) -> tuple:
    """Several entries of ``_np_tile_entry`` as one."""
    width = max(entry[1].shape[1] for entry in entries)
    offset, corners, weights = 0, [], []
    for entry in entries:
        index, weight, lack = entry[1], entry[3], width - entry[1].shape[1]
        if lack:
            index = np.concatenate((index, np.repeat(index[:, -1:], lack, axis=1)), axis=1)
            weight = np.concatenate((weight, np.zeros((len(weight), lack))), axis=1)
        corners.append(index + offset)
        weights.append(weight)
        offset += len(entry[0])
    whole = \
        [None if k in (1, 3) else np.concatenate(column) for k, column in enumerate(zip(*entries))]
    whole[1], whole[3] = np.concatenate(corners), np.concatenate(weights)
    return tuple(whole)


def _carpet_field(bucket):
    """The colour of the plain cloth of a tile that a carpet covers entirely."""
    areas: dict = {}
    for face in bucket:
        if face.kind == "carpet":
            areas[face.color] = areas.get(face.color, 0.0) + Renderer3D._face_area(face)
    return max(areas, key=areas.get) if sum(areas.values()) > 0.98 else None


def _shelf_signature(shelf):
    variant = 1 + ((shelf.tx * 37 + shelf.ty * 61) % 3)
    if shelf.charred:
        return variant, "ash", 0
    if shelf.burning > 0:
        elapsed = max(0.0, BOOKSHELF_BURN_SECONDS - shelf.burning)
        return variant, "burning", int(elapsed * 10.0) % 24
    return variant, "normal", 0

try:  # pragma: no cover - only used for the optional torch glow surfaces
    from game.ui import theme as T
except Exception:  # pragma: no cover
    T = None

# Paint order: flat ground (floor, water, carpet) can never hide anything that
# stands on it, so it is painted first, then the shadows, then all the rest.
# These only shift the sort key; fog and light keep the true depth.
GROUND_RANK = 500.0
#: Thin things lying on the stones (soot, glowing cracks) come right after them.
COVER_RANK, COVER_Z = 350.0, 0.02
SHADOW_RANK = 250.0
GROUND_MAX_Z = 0.03


def is_ground_face(normal, center) -> bool:
    """A level face that lies on the floor plane."""
    return abs(normal[2]) > 0.99 and abs(center[2]) <= GROUND_MAX_Z


HERO_INVISIBLE_ALPHA = 64            # 0.25 opacity
KEY_DIR = (-0.38, -0.46, 0.80)




def hero_yaw(facing: tuple[float, float]) -> float:
    """Yaw that turns the hero rig's face onto ``facing``.

    The rig is modelled looking down local -Y (eyes, nose and mouth sit at
    negative Y), so the old ``atan2(facing) - pi/2`` made the hero walk and
    attack backwards.  Adding half a turn points the face, the held weapon
    and the shield along the movement/aim direction.
    """
    return math.atan2(facing[1], facing[0]) + math.pi / 2


# A handful of legacy builders are deliberately kept in their original local
# axes so editor part transforms remain valid. Turn those meshes at render time.
_ENTITY_FORWARD_NEG_Y = frozenset(('sheep', 'dm300',
                                   'yog', 'fist_burning', 'fist_soiled', 'fist_rotting',
                                   'fist_rusted', 'fist_bright', 'fist_dark'))
_ENTITY_FORWARD_POS_X = frozenset()


def _corpse_body(corpse):
    """The jointed ghoul behind a corpse; ``None`` for creatures without bones."""
    body = getattr(corpse, "body", None)
    if body is None:
        from game.data.bestiary import TEMPLATES, make_monster
        template = TEMPLATES.get(corpse.monster_key)
        if template is None or template.sprite not in MOB_BUILDERS:
            return None
        body = corpse.body = make_monster(corpse.monster_key, corpse.x, corpse.y, corpse.floor)
        body.facing = tuple(getattr(corpse, "facing", (0.6, 0.8)))
    return body


def entity_yaw(sprite: str, facing: tuple[float, float]) -> float:
    """Map the model's actual local forward direction to the entity facing."""
    angle = math.atan2(facing[1], facing[0]) - math.pi / 2
    if sprite in _ENTITY_FORWARD_NEG_Y:
        return angle + math.pi
    if sprite in _ENTITY_FORWARD_POS_X:
        return angle + math.pi / 2
    return angle


def hero_pose(moving: bool, time: float,
              attack_progress: float | None = None,
              sprint: bool = False
              ) -> tuple[dict[str, float], float]:
    """Limb pitches and vertical bob for the articulated hero rig.

    The walk cycle only runs while the hero is actually moving: standing
    still snaps both legs back to 0 rad (a true idle pose) and the only
    motion left is a slow breathing sway in the arms.  Sprinting drives the
    same cycle faster and a little wider, so the legs and arms visibly run
    instead of walking quickly.
    """
    amplitude = (0.74 if sprint else 0.62) if moving else 0.0
    rate = 12.6 if sprint else 9.0
    cycle = math.sin(time * rate)
    swing = cycle * amplitude
    breathe = 0.0 if moving else math.sin(time * 1.7) * 0.02
    angles = {"arm_l": -swing * 0.85 - breathe,
              "arm_r": swing * 0.85 + breathe,
              "leg_l": swing, "leg_r": -swing}
    if attack_progress is not None:
        attack = math.sin(min(1.0, max(0.0, attack_progress)) * math.pi)
        angles["arm_r"] = -1.65 * attack + swing * 0.15
        angles["arm_l"] = 0.35 * attack
        angles["leg_l"] *= 0.35
        angles["leg_r"] *= 0.35
    bob = abs(cycle) * (0.040 if sprint else 0.028) if moving else 0.0
    return angles, bob


ARM_LENGTH = 0.47
_TWO_HAND_BASE_PITCH = 0.34
_TWO_HAND_BASE_YAW = 0.48
_TWO_HAND_GUESS = (0.085, -0.350, 0.610)


def _mat_mul(a, b):
    """Multiply two row-major 3x3 rotation matrices."""
    return tuple(
        a[row * 3] * b[col] + a[row * 3 + 1] * b[3 + col]
        + a[row * 3 + 2] * b[6 + col]
        for row in range(3) for col in range(3))


def _rot_x(angle: float):
    c, s = math.cos(angle), math.sin(angle)
    return (1.0, 0.0, 0.0, 0.0, c, -s, 0.0, s, c)


def _rot_y(angle: float):
    c, s = math.cos(angle), math.sin(angle)
    return (c, 0.0, s, 0.0, 1.0, 0.0, -s, 0.0, c)


def _rot_z(angle: float):
    c, s = math.cos(angle), math.sin(angle)
    return (c, -s, 0.0, s, c, 0.0, 0.0, 0.0, 1.0)


def _held_basis(arm_pitch: float, tilt_x: float, tilt_y: float,
                roll: float = 0.0, yaw: float = 0.0):
    """Rotation of a one-handed weapon: arm swing, carry tilt, roll and yaw."""
    basis = _mat_mul(_rot_z(roll + yaw), _rot_x(arm_pitch))
    basis = _mat_mul(basis, _rot_y(tilt_y))
    return _mat_mul(basis, _rot_x(tilt_x))


def weapon_hold_tilt(weapon_key: str | None) -> tuple[float, float]:
    """Carry angle of a weapon in the palm: (forward, outward).

    Delegates to the shared per-family grip calibration in
    :mod:`game.render3d.weapon_pose`.
    """
    return weapon_fx.weapon_hold_tilt(weapon_key)


def _arm_ik(shoulder, target, arm_len: float = ARM_LENGTH):
    """Pitch, roll and length scale that put a straight arm's palm on target."""
    dx = target[0] - shoulder[0]
    dy = target[1] - shoulder[1]
    dz = target[2] - shoulder[2]
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    if dist <= 1e-6:
        return 0.0, 0.0, 1.0
    across = math.hypot(dx, dy)
    pitch = math.atan2(across, -dz)
    roll = math.atan2(-dx, dy) if across > 1e-9 else 0.0
    return pitch, roll, dist / arm_len


_SHOULDER_R = (0.235, -0.01, 0.84)
_SHOULDER_L = (-0.235, -0.01, 0.84)
#: How far the painted arm may stretch or fold to reach a supporting grip.
_ARM_REACH = (0.72, 1.16)


def _support_ik(target):
    """Left arm reaching for a grip, never longer than an arm can be."""
    pitch, roll, stretch = _arm_ik(_SHOULDER_L, target)
    return pitch, roll, min(_ARM_REACH[1], max(_ARM_REACH[0], stretch))


#: Height of the hips the upper body leans and twists around.
_HIP = 0.46
_WEAPON_TIPS: dict[int, tuple] = {}


def one_handed_weapon_pose(weapon_key: str | None, arm_swing: float = 0.0,
                           swing: dict | None = None, roll: float = 0.0):
    """Body-space hold of any weapon that has no second grip on its haft.

    Returns ``(basis, palm, right_arm, left_arm)``: the weapon's rotation, the
    palm it sits in, and ``(pitch, roll, stretch)`` of the arms.  ``left_arm``
    is None unless the free hand helps (crossbow stock, bow string).  The
    weapon is always emitted exactly at the palm, so it cannot leave the hand.
    """
    family = weapon_fx.weapon_family(weapon_key)
    lift, across, lean, outward = weapon_fx.one_handed_hold(
        weapon_key, arm_swing, swing)
    reach = 0.36 if family == "fist" else ARM_LENGTH
    dx = -math.sin(lift) * math.sin(across)
    dy = -math.sin(lift) * math.cos(across)
    dz = -math.cos(lift)
    palm = (_SHOULDER_R[0] + dx * reach, _SHOULDER_R[1] + dy * reach,
            _SHOULDER_R[2] + dz * reach)
    right = _arm_ik(_SHOULDER_R, palm, reach)
    if family in ("fist", "unarmed"):
        # A worn weapon follows the forearm itself: cuff on the wrist,
        # knuckles away from the shoulder.
        basis = _mat_mul(_mat_mul(_rot_z(-across), _rot_x(-lift)),
                         _rot_y(math.pi))
        return basis, palm, right, None
    # A shot goes straight ahead however the arms are folded around it.
    aimed = family in ("bow", "crossbow")
    basis = _held_basis(0.0, lean, outward, 0.0 if aimed else -across)
    basis = _mat_mul(basis, _rot_z(weapon_fx.weapon_twist(weapon_key) + roll))
    left = None
    if family == "crossbow":
        left = _support_ik((palm[0] + basis[2] * 0.10,
                            palm[1] + basis[5] * 0.10,
                            palm[2] + basis[8] * 0.10))
    elif family == "bow" and swing is not None:
        draw = max(swing["windup"], min(1.0, swing["strike"] * 1.6)
                   if swing["phase"] != "recovery" else 0.0)
        # From hanging at the side up to the string, then back to the cheek.
        pull = 0.16 * swing["windup"]
        nock = (palm[0] - 0.03, palm[1] + 0.09 + pull, palm[2] + 0.02)
        rest = (_SHOULDER_L[0], _SHOULDER_L[1], _SHOULDER_L[2] - ARM_LENGTH)
        left = _support_ik(tuple(a + (b - a) * draw
                                 for a, b in zip(rest, nock)))
    return basis, palm, right, left


@lru_cache(maxsize=512)
def edge_roll(weapon_key: str, second_grip_z: float | None, move) -> float:
    """Turn of the wrist that makes the cutting side lead through this blow.

    The tip is followed through the strike; the edge then points where the tip
    goes on average.  Thrusts and blunt heads keep their hold.
    """
    side = weapon_fx.cutting_side(weapon_key)
    if side is None:
        return 0.0
    family = weapon_fx.weapon_family(weapon_key)
    along = [0.0, 0.0]
    travel, before = 0.0, None
    for step in range(25):
        progress = 0.20 + 0.40 * step / 24
        swing = weapon_fx.attack_pose(family, progress, 0.55)
        if second_grip_z is not None:
            basis, palm = two_handed_weapon_pose(
                weapon_key, second_grip_z, 0.0, attack_progress=progress,
                hit_fraction=0.55, move=move)[:2]
        else:
            if move.wind is not None:
                swing["wind_key"], swing["hit_key"] = move.wind, move.hit
            basis, palm = one_handed_weapon_pose(weapon_key, 0.0, swing)[:2]
        body = hero_anim.body_pose(move, family, swing["windup"], swing["strike"])
        m = _mat_mul(_rot_z(body[1]), _rot_x(body[0]))
        basis = _mat_mul(m, basis)
        x, y, z = palm[0], palm[1], palm[2] - _HIP
        tip = (m[0] * x + m[1] * y + m[2] * z + basis[2] * 0.8,
               m[3] * x + m[4] * y + m[5] * z + basis[5] * 0.8 - body[3],
               m[6] * x + m[7] * y + m[8] * z + basis[8] * 0.8)
        if before is not None and swing["strike"] > 0.0:
            dx, dy, dz = (a - b for a, b in zip(tip, before))
            travel += math.sqrt(dx * dx + dy * dy + dz * dz)
            along[0] += basis[0] * dx + basis[3] * dy + basis[6] * dz
            along[1] += basis[1] * dx + basis[4] * dy + basis[7] * dz
        before = tip
    if travel < 1e-6 or math.hypot(*along) < 0.45 * travel:
        return 0.0                              # the point goes first
    roll = math.atan2(along[1], along[0]) + (math.pi if side < 0 else 0.0)
    if side == 0:                               # either edge will do: the nearer one
        return math.remainder(roll, math.pi)
    return math.remainder(roll, math.tau)


@lru_cache(maxsize=128)
def _eye_lift(weapon_key: str, second_grip_z: float | None) -> float:
    """How far the arms come up so that the resting weapon shows in his own view."""
    if second_grip_z is not None:
        palm = two_handed_weapon_pose(weapon_key, second_grip_z, 0.0)[1]
    elif weapon_key and weapon_fx.weapon_family(weapon_key) != "whip":
        palm = one_handed_weapon_pose(weapon_key)[1]
    else:
        palm = (_SHOULDER_R[0], _SHOULDER_R[1], _SHOULDER_R[2] - ARM_LENGTH)
    down = math.atan2(_SHOULDER_R[1] - palm[1], _SHOULDER_R[2] - palm[2])
    return max(0.0, 1.20 - down)


def two_handed_weapon_pose(weapon_key: str, second_grip_z: float, time: float,
                           moving: bool = False, sprint: bool = False,
                           attack_progress: float | None = None,
                           hit_fraction: float | None = None, move=None,
                           roll: float = 0.0):
    """Body-space rotation, palm point and left grip of a two-handed weapon.

    The weapon rotates around the chest while both hands keep their exact
    distance from their shoulders.  The palm is projected onto the circle
    where both straight arms can hold the two grips, so neither arm stretches
    or lets go in idle, walk, sprint or attack.
    """
    pitch = _TWO_HAND_BASE_PITCH
    yaw = _TWO_HAND_BASE_YAW
    gx, gy, gz = _TWO_HAND_GUESS
    if moving:
        phase = time * (12.6 if sprint else 9.0)
        amp = 0.035 if sprint else 0.028
        pitch += math.sin(phase) * amp * 0.35
        yaw += math.sin(phase * 0.5) * 0.04
        gx += math.sin(phase) * 0.006
        gz += abs(math.sin(phase)) * 0.010
    else:
        breathe = math.sin(time * 1.7) * 0.02
        pitch += breathe * 0.45
        gz += breathe * 0.015
    if attack_progress is not None:
        family = weapon_fx.weapon_family(weapon_key)
        pose = weapon_fx.attack_pose(family, attack_progress, hit_fraction)
        # Heave the head up and back over the right shoulder, then bring it
        # down (or, for sweeping poles, across) in front of the hero.
        wind, hit, follow = pose["windup"], pose["strike"], pose["follow"]
        sweep = family == "sweep_polearm"
        if move is not None and move.both_wind is not None:
            a, b = move.both_wind, move.both_hit
            pitch += wind * a[0] + hit * b[0] + follow * 0.14
            yaw += wind * a[1] + hit * b[1] + follow * 0.10 * (b[1] - a[1])
            gy += wind * a[2] + hit * b[2]
            gz += wind * a[3] + hit * b[3]
        else:
            pitch += wind * (-0.35 if sweep else -0.85) \
                + hit * (1.10 if sweep else 0.95) + follow * 0.14
            yaw += wind * (0.45 if sweep else 0.10) \
                - hit * (1.05 if sweep else 0.62) - follow * 0.12
            gx += wind * 0.05 - hit * 0.08
            gy -= hit * 0.10
            gz += wind * 0.30 + hit * 0.06
    basis = _mat_mul(_rot_y(yaw), _rot_x(pitch))
    # Turning around its own axis leads with the edge and moves neither grip.
    basis = _mat_mul(basis, _rot_z(weapon_fx.weapon_twist(weapon_key) + roll))
    # Up direction of the weapon in body space is the local +Z column.
    ux, uy, uz = basis[2], basis[5], basis[8]
    right_shoulder = (0.235, -0.01, 0.84)
    left_shoulder = (-0.235, -0.01, 0.84)
    # The left palm must touch origin + u * second_grip_z.  Both palms stay
    # exactly one arm length from their shoulders: the palm is a point on the
    # intersection circle of the two shoulder spheres.  Choose the point on
    # that circle nearest the desired right-front hold point (gx, gy, gz).
    c2x = left_shoulder[0] - ux * second_grip_z
    c2y = left_shoulder[1] - uy * second_grip_z
    c2z = left_shoulder[2] - uz * second_grip_z
    dx, dy, dz = c2x - right_shoulder[0], c2y - right_shoulder[1], c2z - right_shoulder[2]
    span = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    half = span * 0.5
    radius = math.sqrt(max(0.0, ARM_LENGTH * ARM_LENGTH - half * half))
    midx = (right_shoulder[0] + c2x) * 0.5
    midy = (right_shoulder[1] + c2y) * 0.5
    midz = (right_shoulder[2] + c2z) * 0.5
    ax, ay, az = dx / span, dy / span, dz / span
    # In-plane basis: e1 leans toward "forward" (-Y), e2 completes it.
    fwd_dot = -ay
    e1x, e1y, e1z = -ax * fwd_dot, -1.0 - ay * fwd_dot, -az * fwd_dot
    e1_len = math.sqrt(e1x * e1x + e1y * e1y + e1z * e1z)
    if e1_len < 1e-6:
        e1x, e1y, e1z, e1_len = 1.0, 0.0, 0.0, 1.0
    e1x, e1y, e1z = e1x / e1_len, e1y / e1_len, e1z / e1_len
    e2x = ay * e1z - az * e1y
    e2y = az * e1x - ax * e1z
    e2z = ax * e1y - ay * e1x
    relx, rely, relz = gx - midx, gy - midy, gz - midz
    rx = relx * e1x + rely * e1y + relz * e1z
    ry = relx * e2x + rely * e2y + relz * e2z
    angle = math.atan2(ry, rx)
    ca, sa = math.cos(angle) * radius, math.sin(angle) * radius
    px = midx + ca * e1x + sa * e2x
    py = midy + ca * e1y + sa * e2y
    pz = midz + ca * e1z + sa * e2z
    origin = (px, py, pz)
    left_target = (px + ux * second_grip_z,
                   py + uy * second_grip_z,
                   pz + uz * second_grip_z)
    return basis, origin, left_target


def play_weapon_attack_anim(category: str, progress_t: float) -> dict[str, float]:
    """Detailed multi-phase attack pose for a weapon category or family.

    Delegates to :func:`game.render3d.weapon_pose.attack_pose` (windup ->
    snap/release -> follow-through + hit-stop -> recovery).  The returned dict
    keeps the established keys (arm, weapon_pitch, forward, roll) and adds
    yaw, side, lift and the active phase name.
    """
    return weapon_fx.play_weapon_attack_anim(category, progress_t)

# Static walls are made of three masonry courses.  Only the faces that point at
# open tiles are generated at build time, which removes the hidden interiors
# that used to eat most of the frame budget.
WALL_COURSES = ((0.0, 0.68, 0.88), (0.694, 0.674, 1.0))
WALL_TOP = 1.368
SHADE_REFRESH_HZ = 10.0
_BLURRED = frozenset(("bookshelf", "door", "door_open"))
#: What the hero remembers but does not see lies under a black veil this dense,
#: lit evenly beforehand so that every place he has been to can still be made out.
DARKNESS = 0.80
MEMORY_LIGHT = 1.7
FLAME_BEAT = 0.125      # seconds between two pictures of a burning shelf
#: Burning shelves rebuilt in one frame.
FLAMES_AT_ONCE = 3
WELL_STEPS = 40                      # see scenery.WELL_STEPS
_LIGHT_TINT = (1.02, 0.99, 0.92)     # warm torchlight
# The finest dressing (ore veins, stalactites, embers, grates, runes) fades
# out sooner than the rest of the scenery; everything else shares one radius.
FINE_DETAIL_KINDS = frozenset(("ore", "stalactite", "ember", "grate", "rune"))

# Draw-record flags: a frame tests integers instead of comparing kind strings.
_FINE = 1
_STAIRS = 2
_DOOR = 4
_DOOR_OPEN = 8
_ANIM_WATER = 16
_ANIM_LAVA = 32
_ANIM_FALL = 64
_ANIM_WELL = 128
_FIELD = 256
_ANIM_MASK = _ANIM_WATER | _ANIM_LAVA | _ANIM_FALL | _ANIM_WELL
_ANIM_FLAGS = {"water": _ANIM_WATER, "lava": _ANIM_LAVA,
               "waterfall": _ANIM_FALL, "well": _ANIM_WELL}

# Four olive / yellow-green sewer sludge variants, picked deterministically
# per tile so a patch reads as thick muck rather than a flat colour.
SLUDGE_COLORS = ((128, 132, 52), (118, 126, 46), (142, 140, 60),
                 (108, 116, 44))
SLUDGE_GLOSS = ((150, 152, 66), (140, 146, 60), (162, 160, 72),
                (130, 136, 56))

_GLOW_CACHE: dict[int, pygame.Surface] = {}
_ENCHANT_GLOW_CACHE: dict[tuple[int, tuple[int, int, int]], pygame.Surface] = {}
_FOG_CACHE: dict[tuple[int, int, int], pygame.Surface] = {}
_LOD_CACHE: dict[tuple[str, tuple[int, int, int]], Mesh] = {}
_FACE_DATA: dict[int, tuple[Mesh, list]] = {}
_FACE_RECORDS: dict[int, tuple[Mesh, list]] = {}
_MESH_ARRAYS: dict[int, tuple[Mesh, tuple]] = {}
_FACE_CACHE_LIMIT = 512


def _face_cache_put(cache: dict, mesh: Mesh, value: list) -> None:
    """Store a mesh reference so its id cannot be reused by a new mesh."""
    if len(cache) >= _FACE_CACHE_LIMIT:
        for key in list(cache)[: _FACE_CACHE_LIMIT // 2]:
            cache.pop(key, None)
    cache[id(mesh)] = (mesh, value)


def _mesh_face_data(mesh: Mesh) -> list:
    """Local-space normals and centres, computed once per cached mesh."""
    cached = _FACE_DATA.get(id(mesh))
    if cached is not None and cached[0] is mesh:
        return cached[1]
    data = []
    for face in mesh.faces:
        verts = tuple(mesh.vertices[index] for index in face.indices)
        data.append(_normal_and_center(verts))
    _face_cache_put(_FACE_DATA, mesh, data)
    return data


def _mesh_face_records(mesh: Mesh) -> list:
    """Per-face (indices, normal, centre, colour, glow) for the hot loop."""
    cached = _FACE_RECORDS.get(id(mesh))
    if cached is not None and cached[0] is mesh:
        return cached[1]
    normals = _mesh_face_data(mesh)
    cached = []
    for index, face in enumerate(mesh.faces):
        normal, center = normals[index]
        cached.append((face.indices, normal, center, face.color, face.glow))
    _face_cache_put(_FACE_RECORDS, mesh, cached)
    return cached


def _mesh_arrays(mesh: Mesh) -> tuple:
    """A mesh as arrays: vertices, corners, corner counts, face data."""
    cached = _MESH_ARRAYS.get(id(mesh))
    if cached is not None and cached[0] is mesh:
        return cached[1]
    records = _mesh_face_records(mesh)
    count = len(records)
    width = max((len(record[0]) for record in records), default=3)
    corners = np.empty((count, width), dtype=np.int32)
    for row, record in zip(corners, records):
        row[:len(record[0])] = record[0]
        row[len(record[0]):] = record[0][-1]
    value = (np.array(mesh.vertices, dtype=np.float64).reshape(-1, 3), corners,
             np.array([len(record[0]) for record in records], dtype=np.int32),
             np.array([record[1] for record in records], dtype=np.float64).reshape(-1, 3),
             np.array([record[2] for record in records], dtype=np.float64).reshape(-1, 3),
             np.array([record[3][:3] for record in records],
                      dtype=np.float64).reshape(-1, 3),
             np.array([record[4] for record in records], dtype=np.float64))
    _face_cache_put(_MESH_ARRAYS, mesh, value)
    return value


#: A moving face whose width and height in pixels add up to no more than this
#: is a speck that its neighbours cover.
SPECK = 2


def _hidden_backs(verts, corners, counts, normals, centers) -> np.ndarray:
    """Which faces of a mesh lying on the floor can never show their back.

    True for the parts that are closed, or open only underneath, with every
    face looking outwards.  Rings, puddles and other single sheets are seen
    from both sides and stay False.
    """
    outlines = [row[:count] for row, count in zip(corners.tolist(), counts.tolist())]
    part = list(range(len(verts)))

    def root(index: int) -> int:
        while part[index] != index:
            index = part[index]
        return index

    for outline in outlines:
        for index in outline[1:]:
            part[root(index)] = root(outline[0])
    parts: dict[int, list[int]] = {}
    for face, outline in enumerate(outlines):
        parts.setdefault(root(outline[0]), []).append(face)
    hidden = np.zeros(len(outlines), dtype=bool)
    for faces in parts.values():
        used = sorted({index for face in faces for index in outlines[face]})
        middle, floor = verts[used].mean(axis=0), verts[used, 2].min() + 1e-6
        if ((centers[faces] - middle) * normals[faces]).sum(axis=1).min() < -1e-9:
            continue
        edges: dict[frozenset, int] = {}
        for face in faces:
            outline = outlines[face]
            for a, b in zip(outline, outline[1:] + outline[:1]):
                key = frozenset((a, b))
                edges[key] = edges.get(key, 0) + 1
        hidden[faces] = all(count == 2 or all(verts[i, 2] <= floor for i in edge)
                            for edge, count in edges.items()) \
            and verts[used, 2].max() > floor
    return hidden


def _join_pieces(pieces) -> tuple:
    """Several placed meshes as one: the columns of ``_add_solid``."""
    width = max(piece[3].shape[1] for piece in pieces)
    corners, first = [], 0
    for piece in pieces:
        own = piece[3]
        if own.shape[1] < width:
            own = np.pad(own, ((0, 0), (0, width - own.shape[1])), mode="edge")
        corners.append(own + first)
        first += len(piece[0])
    columns = list(zip(*pieces))
    return (*map(np.concatenate, columns[:3]), np.concatenate(corners),
            *map(np.concatenate, columns[4:]))


def _ground_item(key: str, player) -> tuple:
    """Mesh arrays of an item as it lies on the floor, and whether it is open."""
    try:
        color = item_display_color(key, player)
    except KeyError:
        color = (220, 180, 90)
    sprite = item_visual(key, player)
    return _mesh_arrays(build_model(sprite, color)), sprite.partition("@")[0] in OPEN_MODELS


#: What the death scene borrows from this module.
_DEATH_TOOLS = SimpleNamespace(build_parts=build_player_parts, mesh_arrays=_mesh_arrays,
                               item=_ground_item, yaw=hero_yaw)


def _vegetation_mesh(color: Color) -> Mesh:
    """Two low-poly algae/moss tufts (8 faces total)."""
    cached = _LOD_CACHE.get(("plant", tuple(color)))
    if cached is not None:
        return cached
    mesh = Mesh()
    for ox, oy, height in ((-0.16, 0.12, 0.28), (0.14, -0.14, 0.22)):
        mesh.add(cone(0.075, height, shade(color, 1.0 + oy * 0.5),
                      segments=3, z0=0.0),
                 offset=(ox, oy, 0.0))
    _LOD_CACHE[("plant", tuple(color))] = mesh
    return mesh


def _vine_mesh() -> Mesh:
    """Hanging creeper: two strands with leaves (5 thin boxes, 30 faces)."""
    cached = _LOD_CACHE.get("vine", None)
    if cached is not None:
        return cached
    from game.render3d.geometry import box
    mesh = Mesh()
    for ox, length, tint in ((-0.20, 0.58, 0.9), (0.18, 0.76, 1.05)):
        color = shade((64, 100, 52), tint)
        mesh.add(box(0.045, 0.045, length, color, z0=-length), offset=(ox, 0.0, 0.0))
        mesh.add(box(0.13, 0.025, 0.07, shade(color, 1.2), z0=0.0),
                 offset=(ox + 0.06, -0.03, -length * 0.55))
    mesh.add(box(0.09, 0.02, 0.05, shade((64, 100, 52), 1.15), z0=0.0),
             offset=(-0.10, -0.03, -0.16))
    _LOD_CACHE[("vine", None)] = mesh
    return mesh


def _waterfall_mesh() -> Mesh:
    """A narrow three-stream waterfall with a foam ledge at its foot."""
    cached = _LOD_CACHE.get("waterfall", None)
    if cached is not None:
        return cached
    from game.render3d.geometry import box
    mesh = Mesh()
    for ox, width, height, tint in ((-0.18, 0.20, 1.16, 1.0),
                                    (0.02, 0.26, 1.24, 0.94),
                                    (0.19, 0.16, 0.92, 0.84)):
        mesh.add(box(width, 0.040, height, shade((116, 168, 186), tint), z0=0.0),
                 offset=(ox, 0.0, 0.12))
    mesh.add(box(0.70, 0.32, 0.05, (156, 196, 206), z0=0.0), offset=(0.0, 0.03, 0.0))
    mesh.add(box(0.38, 0.20, 0.04, (208, 232, 238), z0=0.0), offset=(-0.08, 0.02, 0.05))
    for ox, oy in ((-0.26, 0.06), (0.22, -0.02)):
        mesh.add(box(0.09, 0.07, 0.035, (194, 224, 232), z0=0.0),
                 offset=(ox, oy, 0.05))
    _LOD_CACHE[("waterfall", None)] = mesh
    return mesh


def _ore_vein_mesh(color: Color) -> Mesh:
    """Gold embedded in quartz: a rock matrix with several faceted nuggets."""
    cached = _LOD_CACHE.get(("ore", tuple(color)))
    if cached is not None:
        return cached
    from game.render3d.geometry import box
    mesh = Mesh()
    # Dark host rock so the gold reads as a vein, not floating cubes.
    mesh.add(box(0.34, 0.06, 0.30, (66, 60, 50), z0=0.0))
    for ox, oz, size, tilt in ((-0.16, 0.18, 0.055, 0.4),
                               (0.05, 0.30, 0.080, -0.2),
                               (0.16, 0.12, 0.050, 0.7),
                               (-0.02, 0.52, 0.045, 0.1)):
        mesh.add(octahedron(size, shade(color, 0.92 + oz * 0.6), z0=oz)
                 .rotated_z(tilt), offset=(ox, -0.02, 0.0))
    for ox, oz in ((-0.10, 0.24), (0.02, 0.14)):
        mesh.add(box(0.030, 0.020, 0.030, (232, 204, 136), z0=0.0),
                 offset=(ox, -0.05, oz))
    _LOD_CACHE[("ore", tuple(color))] = mesh
    return mesh


def _mushroom_silhouette() -> Mesh:
    """Two crossed seven-point silhouettes for the dense part of a clump.

    A cave block can carry ten mushrooms; at shoulder distance only the cap
    outline and stem read, so this costs two faces instead of eleven.
    """
    cached = _LOD_CACHE.get("mushroom_silhouette", None)
    if cached is not None:
        return cached
    profile = ((-0.055, 0.0), (0.055, 0.0), (0.052, 0.175),
               (0.145, 0.175), (0.0, 0.295), (-0.145, 0.175), (-0.052, 0.175))
    verts = [(x, 0.0, z) for x, z in profile]
    verts += [(0.0, x, z) for x, z in profile]
    mesh = Mesh(verts, [
        Face(tuple(range(7)), (126, 174, 100)),
        Face(tuple(range(7, 14)), (104, 150, 84)),
    ])
    _LOD_CACHE["mushroom_silhouette"] = mesh
    return mesh


def _mushroom_mesh(detail: bool = True) -> Mesh:
    """A pale cave mushroom.

    A block carries 3-10 mushrooms, so only the first one in a clump pays for
    the gilled cap, ring and spots; the rest use a two-face crossed silhouette.
    Drawing
    ten fully detailed mushrooms per tile used to cost ~35k faces per cave.
    """
    key = ("mushroom", bool(detail))
    cached = _LOD_CACHE.get(key, None)
    if cached is not None:
        return cached
    from game.render3d.geometry import box
    mesh = Mesh()
    if not detail:
        mesh.add(box(0.050, 0.050, 0.18, (198, 190, 162), z0=0.0))
        mesh.add(cone(0.13, 0.11, (122, 178, 96), segments=5, z0=0.17))
        _LOD_CACHE[key] = mesh
        return mesh
    mesh.add(cylinder(0.050, 0.22, (206, 198, 170), segments=6, z0=0.0))
    mesh.add(ring(0.115, 0.050, (186, 178, 150), segments=8, z0=0.19))
    mesh.add(cone(0.145, 0.115, (116, 180, 96), segments=8, z0=0.21))
    mesh.add(cone(0.085, 0.075, (154, 208, 118), segments=6, z0=0.28),
             offset=(0.06, 0.02, 0.0))
    for ox, oy, oz, size in ((-0.05, -0.06, 0.26, 0.020),
                             (0.045, -0.03, 0.29, 0.016)):
        mesh.add(box(size, size, 0.010, (228, 240, 190), z0=0.0),
                 offset=(ox, oy, oz))
    _LOD_CACHE[key] = mesh
    return mesh


def _stalactite_mesh() -> Mesh:
    """Three limestone spikes hanging from the ceiling (mesh built downward)."""
    cached = _LOD_CACHE.get("stalactite", None)
    if cached is not None:
        return cached
    mesh = Mesh()
    for ox, oy, length, width in ((-0.16, 0.05, 0.42, 0.075),
                                  (0.10, -0.10, 0.62, 0.095),
                                  (0.22, 0.14, 0.30, 0.055)):
        mesh.add(cone(width, length, (128, 118, 102), segments=5, z0=-length),
                 offset=(ox, oy, 0.0))
    _LOD_CACHE["stalactite"] = mesh
    return mesh


def _rune_strip_mesh() -> Mesh:
    """Dwarven gold band with three carved runes."""
    cached = _LOD_CACHE.get("rune", None)
    if cached is not None:
        return cached
    from game.render3d.geometry import box
    mesh = Mesh()
    mesh.add(box(0.62, 0.035, 0.08, (198, 158, 70), z0=0.0))
    for ox, height in ((-0.18, 0.10), (0.0, 0.16), (0.18, 0.09)):
        mesh.add(box(0.035, 0.02, height, (232, 206, 128), z0=0.0),
                 offset=(ox, -0.02, 0.05))
    _LOD_CACHE["rune"] = mesh
    return mesh


def _lod_mesh(kind: str, color: Color) -> Mesh:
    """Simplified prop mesh for distant chests and bone piles."""
    key = (kind, tuple(color))
    cached = _LOD_CACHE.get(key)
    if cached is not None:
        return cached
    from game.render3d.geometry import box
    mesh = Mesh()
    if kind == "chest":
        mesh.add(box(0.74, 0.50, 0.40, color, z0=0.0))
        mesh.add(box(0.78, 0.54, 0.08, shade(color, 1.12), z0=0.40))
    else:
        mesh.add(box(0.62, 0.50, 0.16, color, z0=0.0))
        mesh.add(box(0.34, 0.30, 0.14, shade(color, 1.1), z0=0.14),
                 offset=(0.10, -0.02, 0.0))
    _LOD_CACHE[key] = mesh
    return mesh


@lru_cache(maxsize=32)
def _soft_glow(radius: int, color: Color, power: int) -> pygame.Surface:
    """An additive disc of light that really fades out; ``power`` in tenths."""
    glow = pygame.Surface((radius * 2, radius * 2))
    for size in range(radius, 0, -2):
        fall = (1.0 - size / radius) ** 2 * power / 10.0
        pygame.draw.circle(glow, tuple(int(c * fall) for c in color), (radius, radius), size)
    return glow


def _tinted_glow(radius: int, color) -> pygame.Surface:
    """Soft radial halo in any colour, used by the enchantment ground aura."""
    radius = max(8, int(radius))
    key = (radius, tuple(color))
    cached = _ENCHANT_GLOW_CACHE.get(key)
    if cached is not None:
        return cached
    surface = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for index in range(14, 0, -1):
        frac = index / 14.0
        alpha = int(78 * (1.0 - frac) ** 1.35)
        pygame.draw.circle(surface, (*color, alpha), (radius, radius),
                           int(radius * frac))
    _ENCHANT_GLOW_CACHE[key] = surface
    return surface


_DM300_PROP_MESHES: dict[str, Mesh] = {}
_DM300_GATE_ARRAYS = None


def _clip_polygon_z(vertices, z_floor: float = 0.0):
    """Clip a world-space polygon against the floor plane z >= z_floor.

    The descending DM-300 gates may never show geometry below the ground:
    every face is cut exactly at z = 0 and the underground pieces are dropped.
    """
    if not vertices:
        return []
    out = []
    px, py, pz = vertices[-1]
    prev_in = pz >= z_floor
    for cx, cy, cz in vertices:
        cur_in = cz >= z_floor
        if cur_in != prev_in:
            dz = cz - pz
            t = (z_floor - pz) / dz if abs(dz) > 1e-12 else 0.0
            out.append((px + (cx - px) * t, py + (cy - py) * t, z_floor))
        if cur_in:
            out.append((cx, cy, cz))
        px, py, pz = cx, cy, cz
        prev_in = cur_in
    return out


def _dm300_prop_mesh(kind: str) -> Mesh:
    """Cached static meshes for DM-300's reference arena props."""
    cached = _DM300_PROP_MESHES.get(kind)
    if cached is not None:
        return cached
    mesh = Mesh()
    if kind == "gate":
        iron = (78, 82, 92)
        dark = (52, 56, 64)
        brass = (182, 148, 78)
        for sx in (-0.44, 0.44):
            mesh.add(box(0.10, 0.16, 1.32, iron), offset=(sx, 0.0, 0.0),
                     _record=False)
            mesh.add(box(0.16, 0.22, 0.10, dark), offset=(sx, 0.0, 0.0),
                     _record=False)
            mesh.add(box(0.14, 0.20, 0.08, brass), offset=(sx, 0.0, 0.40),
                     _record=False)
            mesh.add(box(0.14, 0.20, 0.08, brass), offset=(sx, 0.0, 1.02),
                     _record=False)
        mesh.add(box(0.98, 0.12, 0.10, dark), offset=(0.0, 0.0, 0.62),
                 _record=False)
        mesh.add(box(0.98, 0.12, 0.10, dark), offset=(0.0, 0.0, 1.08),
                 _record=False)
        mesh.add(box(0.98, 0.16, 0.08, brass), offset=(0.0, 0.0, 1.28),
                 _record=False)
        for bx in (-0.30, -0.15, 0.0, 0.15, 0.30):
            mesh.add(box(0.055, 0.10, 1.16, iron), offset=(bx, 0.0, 0.06),
                     _record=False)
            mesh.add(box(0.09, 0.12, 0.14, brass), offset=(bx, 0.0, 1.26),
                     _record=False)
    elif kind == "vent":
        base = (58, 62, 70)
        slot = (20, 22, 26)
        slat = (116, 120, 130)
        mesh.add(box(0.74, 0.74, 0.055, base), _record=False)
        mesh.add(box(0.60, 0.60, 0.02, slot, z0=0.055), _record=False)
        for off in (-0.24, -0.08, 0.08, 0.24):
            mesh.add(box(0.60, 0.06, 0.035, slat, z0=0.075),
                     offset=(0.0, off, 0.0), _record=False)
    elif kind == "wire":
        dark = (46, 52, 62)
        copper = (212, 176, 92)
        mesh.add(box(0.70, 0.70, 0.02, dark), _record=False)
        for angle in (math.pi / 4, -math.pi / 4):
            bar = box(0.84, 0.09, 0.055, copper, z0=0.02).rotated_z(angle)
            mesh.add(bar, _record=False)
    _DM300_PROP_MESHES[kind] = mesh
    return mesh


def _enchant_color(key: str | None) -> tuple[int, int, int] | None:
    """Colour of an enchanted piece, or ``None`` when the piece is plain."""
    enchant = enchantment_of(key) if key else None
    return tuple(enchant.color) if enchant is not None else None


_KAI_COAT = (255, 56, 40)


def _enchant_coat(face_color, coat, center, now) -> tuple[int, int, int]:
    """One faint coloured sheen sliding across an enchanted face.

    The same maths drives a sword on the floor and the gear in the hero's
    hands, so every enchanted piece shimmers alike.
    """
    wave = 0.5 + 0.5 * math.sin(
        (center[0] + center[1] + center[2]) * 3.1 + now * 2.4)
    return mix(face_color, tuple(coat), 0.16 + 0.22 * wave)


def _enchant_coats(colors, coat, centers, now) -> np.ndarray:
    """``_enchant_coat`` for every face of a mesh at once."""
    wave = 0.5 + 0.5 * np.sin(centers.sum(axis=1) * 3.1 + now * 2.4)
    share = (0.16 + 0.22 * wave)[:, None]
    return np.floor(colors + (np.array(coat[:3]) - colors) * share)


def _glow_surface(radius: int) -> pygame.Surface:
    radius = max(8, int(radius))
    cached = _GLOW_CACHE.get(radius)
    if cached is not None:
        return cached
    surface = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for index in range(14, 0, -1):
        frac = index / 14.0
        alpha = int(52 * (1.0 - frac) ** 1.5)
        pygame.draw.circle(surface, (255, 176, 96, alpha),
                           (radius, radius), int(radius * frac))
    _GLOW_CACHE[radius] = surface
    return surface


@dataclass
class StaticFace:
    verts: tuple[tuple[float, float, float], ...]
    color: Color
    normal: tuple[float, float, float]
    center: tuple[float, float, float]
    tile: tuple[int, int]
    kind: str = "wall"
    glow: float = 0.0
    # Flat, single-sided panels (floor quads, the void inside a chasm, crossed
    # foliage silhouettes) are visible from either side: the back-face test
    # must never reject them.  Closed meshes leave this False and get culled.
    two_sided: bool = False


@dataclass
class Light:
    x: float
    y: float
    z: float
    intensity: float
    radius: float
    color: Color = (255, 214, 160)


def _normal_and_center(verts) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    ax, ay, az = verts[0]
    bx, by, bz = verts[1]
    cx, cy, cz = verts[2]
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    count = len(verts)
    center = (sum(v[0] for v in verts) / count,
              sum(v[1] for v in verts) / count,
              sum(v[2] for v in verts) / count)
    return (nx / length, ny / length, nz / length), center


def _paint_run(surface, colors, outlines) -> None:
    """Fill many polygons without a Python loop around the calls."""
    deque(map(pygame.draw.polygon, repeat(surface), colors, outlines), maxlen=0)


@lru_cache(maxsize=256)
def _furrowed(mesh: Mesh) -> Mesh:
    """Grass a Kóborló has ploughed through: grey, lower and a little askew."""
    grey = Mesh()
    grey.add(mesh, scale=(1.18, 1.18, 0.62))
    pale = []
    for face in grey.faces:
        light = 0.88 * (sum(face.color[:3]) / 3.0 * 0.95 + 74)
        pale.append(Face(face.indices, tuple(min(255, int(0.12 * c + light)) for c in face.color[:3]), face.glow))
    grey.faces = pale
    return grey


class Renderer3D:
    def __init__(self) -> None:
        self.camera = Camera3D()
        self.time = 0.0
        # Active weapon swing timeline: (family, start_time, total, hit_frac).
        # Kept across the pending attack so the follow-through and recovery
        # still play after the hit has resolved.
        self._swing_track = None
        self._swing_move = hero_anim.Move()
        self._swing_seen = None         # the attack the current move belongs to
        self._swing_count = 0
        self._streaks: list = []
        self._static: list[StaticFace] = []
        self._dynamic_quick = self._dynamic_quick_for = self._dynamic_calm = None
        self._flames_drawn = -1.0
        self._trampled_info = self._trampled_level = None
        self._light_rows = self._eye = None
        self._static_level = None
        # Boss state changes hide or reveal the staircases, and DM-300's wall
        # breaking changes tiles, so a change has to rebuild the cached static
        # geometry of the same level.
        self._static_boss_alive = None
        self._static_topo = -1
        self._static_faces_by_tile: dict[tuple[int, int], list] = {}
        self._static_grid: dict[tuple[int, int], tuple] = {}
        self._static_grid_far: dict[tuple[int, int], tuple] = {}
        # Vectorised static path: near tiles full detail, far tiles proxy.
        self._np_tile_cache: dict[tuple[int, int], object] = {}
        self._np_tile_cache_far: dict[tuple[int, int], object] = {}
        self._np_tile_cache_lod: dict[tuple[int, int], object] = {}
        self._np_tile_cache_muted: dict[tuple[int, int], object] = {}
        self._np_memory_blocks: dict[tuple[int, int], tuple] = {}
        self._active_room_key = None
        self._active_room_cache = frozenset()
        self._render_tiles_key = None
        self._render_tiles = frozenset()
        self._frame_active_tiles = frozenset()
        self._frame_boss_fog = False
        self._frame_cutscene_override = False
        self._cutscene_tiles_key = None
        self._cutscene_arena_key = None
        self._cutscene_arena_tiles = frozenset()
        self._cutscene_tiles = frozenset()
        self.last_gate_clip_info: dict | None = None
        self.last_prewarm_ms = 0.0
        self.last_frame_ms = 0.0
        self._visibility_diag_key = None
        self.last_visibility_info = None
        self.last_trampled_info = None
        self._trampled_diag_version = -1
        self._np_view_key = None
        self._np_view = None
        self._np_light_sig = None
        self._np_lit = None
        self._np_proj_key = None
        self._np_proj = None
        self._np_opened_key = None
        self._np_opened_mask = None
        self._dynamic_cache_state: dict = {}
        self._asset_flags: dict[str, bool] = {}
        self._overrides_sig = overrides_signature()
        # Static projection cache: a turn-based hero stands still most frames,
        # so unanimated tile geometry is projected once per camera/state.
        self._static_version = 0
        self._ground_colors: dict[tuple[int, int], Color | None] = {}
        self._ground_colors_version = -1
        self.last_trampled_info = None
        self._trampled_diag_version = -1
        self._static_proj_key = None
        self._static_proj_faces: list = []
        self._static_proj_fine: list = []
        self._static_proj_anim: list = []
        self._last_clock = time.perf_counter()
        # Shading cache for moving props/creatures: the light rig only changes
        # meaningfully a few times per second, so their colours are recomputed
        # at SHADE_REFRESH_HZ instead of every frame.
        self._dyn_shade: dict[tuple[int, int], tuple[int, bool, Color]] = {}
        # Placed geometry of the visible and of the remembered traps.
        self._trap_backs: dict[int, tuple] = {}     # per mesh: faces that hide their back
        self._trap_cache: tuple | None = None
        self._frame_alpha = False
        self._stamp = 0
        self._frame_phase = 0
        self._static_light_sig = None
        self._shade_vis_sig = None
        self._vis_src = None
        self._vis_len = -1
        self._vis_ver = -1
        self._vis_level = None
        self._vis_sig = None
        self._explored_src = None
        self._explored_len = -1
        self._explored_ver = -1
        self._explored_level = None
        self._explored_sig = None
        # Reusable small alpha layer for translucent creatures (mirror copies,
        # the Goo): only the creature's bounding box is blended and blitted.
        self._alpha_surface = None
        self._alpha_ox = 0
        self._alpha_oy = 0
        self._proj_sorted = None
        self._proj_dirty = [True] * _SHADE_GROUPS
        # Cached far part of the static scene (see draw): far faces never
        # interleave with dynamic objects, so they are drawn once into an
        # image and blitted while the camera and the lighting stay fixed.
        # The image buffer is kept for reuse; _bg_cache holds the tuple
        # (source list, depth cut, face count, surface size, bg colour).
        self._bg_surface = None
        self._bg_cache = None
        self._halo_canvas = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        # Cached alpha layer for the dark descent corridor (DM-300 exit).
        self._dark_surface = None
        self._dark_key = None
        self._dark_rect = None
        self._fog_level = None
        # The 3D pass can run below the logical resolution and is upscaled to
        # the canvas afterwards, which keeps the HUD, menu and minimap sharp.
        # It stays at 1.0 until a frame is genuinely fill-rate bound; the
        # adaptive decor distance below is what protects the cave halls.
        self.render_scale = 1.0
        self.load = LoadGuard()
        self.gpu: gpu_painter.GpuPainter | None = None      # the running game sets it
        self._card_frame, self._solids = False, []
        self._hero_batch: list | None = None
        self._props_kept: tuple | None = None
        self._override_checks = 0
        self.heavy, self._usual_time = False, 0.02      # was this frame slower than most?
        self._low_surface = pygame.Surface((int(VIEW_W * self.render_scale),
                                           int(VIEW_H * self.render_scale)))
        self._halo_canvas = pygame.Surface((int(VIEW_W * self.render_scale),
                                           int(VIEW_H * self.render_scale)),
                                          pygame.SRCALPHA)
        self._halo_size = self._halo_canvas.get_size()
        self.camera.set_render_scale(self.render_scale)
        self._canvas_target = None
        # Adaptive decor distance.  Walls and floors always keep their full
        # range; the dense fine dressing (mushroom clumps, tall grass, ore,
        # vines) shortens its draw distance on a slow frame and grows back on
        # a fast one.  This keeps software rendering above 40 FPS in the big
        # open cave halls without changing the level geometry.
        self._detail_scale = 1.0
        # Spectator mode (seed viewer): no follow camera, no fog-of-war cull,
        # every tile and every creature is drawn from any angle.
        self.spectator = False
        # Ground loot rest geometry, rebuilt only when the floor changes.
        self._item_cache: dict[bool, tuple] = {}
        self._item_level = None
        # Cached full static scene surface (used on a still camera) plus the
        # dynamic face groups of the current frame for depth-correct patches.
        self._scene_cache: dict | None = None
        self._frame_groups: list[tuple[int, int]] = []
        self._baked_carpets: set[tuple[int, int]] = set()
        self.static_light_anchor = None

    def set_spectator(self, enabled: bool = True) -> None:
        self.spectator = bool(enabled)

    def _refresh_overrides(self) -> bool:
        """Drop cached meshes and static geometry when the override file changes."""
        if self.gpu is not None:                # a running game: twice a second will do
            self._override_checks += 1
            if self._override_checks % 30:
                return False
        sig = overrides_signature()
        if sig == self._overrides_sig:
            return False
        self._overrides_sig = sig
        from game.render3d import models
        models._MODEL_CACHE.clear()
        _bookshelf_visual.cache_clear()
        return True

    def reset_level(self) -> None:
        """Drop cached geometry/lighting when the active floor changes."""
        self._detail_scale = 1.0
        self._static = []
        self._static_level = None
        self._static_boss_alive = None
        self._static_faces_by_tile = {}
        self._static_grid = {}
        self._static_grid_far = {}
        self._np_tile_cache = {}
        self._np_tile_cache_far = {}
        self._np_tile_cache_lod = {}
        self._np_tile_cache_muted = {}
        self._active_room_key = None
        self._active_room_cache = frozenset()
        self._render_tiles_key = None
        self._render_tiles = frozenset()
        self._frame_active_tiles = frozenset()
        self._frame_boss_fog = False
        self._frame_cutscene_override = False
        self._cutscene_tiles_key = None
        self._cutscene_arena_key = None
        self._cutscene_arena_tiles = frozenset()
        self._cutscene_tiles = frozenset()
        self.last_gate_clip_info: dict | None = None
        self.last_prewarm_ms = 0.0
        self.last_frame_ms = 0.0
        self._visibility_diag_key = None
        self.last_visibility_info = None
        self.last_trampled_info = None
        self._trampled_diag_version = -1
        self._np_view_key = None
        self._np_view = None
        self._np_light_sig = None
        self._np_lit = None
        self._np_proj_key = None
        self._np_proj = None
        self._np_opened_key = None
        self._np_opened_mask = None
        self._dynamic_cache_state = {}
        self._static_version += 1
        self._static_proj_key = None
        self._static_proj_faces = []
        self._static_proj_fine = []
        self._static_proj_anim = []
        self._dyn_shade.clear()
        self._trap_cache = None
        self._fog_level = None
        self._static_light_sig = None
        self._shade_vis_sig = None
        self._vis_src = None
        self._vis_len = -1
        self._vis_ver = -1
        self._vis_level = None
        self._vis_sig = None
        self._explored_src = None
        self._explored_len = -1
        self._explored_ver = -1
        self._explored_level = None
        self._explored_sig = None
        self._proj_sorted = None
        self._proj_dirty = [True] * _SHADE_GROUPS
        self._bg_cache = None
        self._scene_cache = None
        self._dojo_props_cache = None
        self._frame_groups = []
        self._baked_carpets = set()
        self._ground_ring_buffer = [None] * 30
        self.static_light_anchor = None
        self._item_cache.clear()
        self._item_level = None

    # ------------------------------------------------------------------
    def _active_room_tiles(self, level, player) -> frozenset:
        """What the hero sees now: the tiles in sight and the walls round them.

        Everything else he knows lies in the dark (``DARKNESS``), his own room
        behind a corner or a shelf included.
        """
        tx, ty = int(player.x // TILE), int(player.y // TILE)
        topo = getattr(level, "topology_version", 0)
        key = (id(level), "corridor", tx, ty,
               getattr(level, "fov_version", 0), topo)
        if key == self._active_room_key:
            return self._active_room_cache
        seen = set(level.visible)
        for x, y in level.visible:
            if level.tile(x, y) not in (WALL, DOOR):
                # The line of sight misses the odd corner of a wall.
                seen.update((x + ox, y + oy) for ox in (-1, 0, 1) for oy in (-1, 0, 1)
                            if level.tile(x + ox, y + oy) == WALL)
        tiles = frozenset(seen)
        self._active_room_key = key
        self._active_room_cache = tiles
        return tiles

    def _render_tiles_for(self, level, explored, active_tiles, hero_tile,
                          explored_sig, room_key) -> frozenset:
        """Active room + discovered tiles near the hero; nothing unexplored."""
        reach = self.load.thrift.reach
        key = (id(level), hero_tile, room_key, explored_sig, reach)
        if key == self._render_tiles_key:
            return self._render_tiles
        hx, hy = hero_tile
        tiles = set(active_tiles)
        for tile in explored:
            tx, ty = tile
            if abs(tx - hx) <= reach and abs(ty - hy) <= reach:
                tiles.add(tile)
        self._render_tiles_key = key
        self._render_tiles = frozenset(tiles)
        return self._render_tiles

    def _cutscene_render_tiles(self, level, visible) -> frozenset:
        """Arena floor/wall blocks plus visible corridor for the death shot."""
        topo = getattr(level, "topology_version", 0)
        arena_key = (id(level), topo)
        if arena_key != self._cutscene_arena_key:
            tiles = set()
            room = getattr(level, "arena_room", None)
            if room is not None:
                for ty in range(max(0, room.y - 1),
                                min(level.h, room.y + room.h + 1)):
                    for tx in range(max(0, room.x - 1),
                                    min(level.w, room.x + room.w + 1)):
                        tiles.add((tx, ty))
            stairs_tx = int(getattr(level, "stairs", (0, 0))[0] // TILE)
            gate_row = min((gy for _gx, gy in
                            (getattr(level, "boss_gate_tiles", ()) or ())),
                           default=0)
            top_y = max(0, room.y - 2) if room is not None else 0
            for ty in range(0, min(level.h, gate_row + 2)):
                for tx in range(max(0, stairs_tx - 5),
                                min(level.w, stairs_tx + 6)):
                    tiles.add((tx, ty))
            if not tiles:
                tiles = {(x, y) for y in range(top_y, level.h)
                         for x in range(level.w)}
            self._cutscene_arena_key = arena_key
            self._cutscene_arena_tiles = frozenset(tiles)
        vis_sig = frozenset(visible or ())
        key = (arena_key, vis_sig)
        if key != self._cutscene_tiles_key:
            self._cutscene_tiles_key = key
            self._cutscene_tiles = self._cutscene_arena_tiles | vis_sig
        return self._cutscene_tiles

    def _tile_is_active(self, tile) -> bool:
        return self.spectator or tile in self._frame_active_tiles

    def _tile_is_discovered(self, level, tile) -> bool:
        if self._frame_boss_fog:
            # Boss floors render only FOV-visible tiles; everything else is
            # pure-black fog, never coarse explored geometry.
            return tile in self._frame_active_tiles
        return tile in self._frame_active_tiles or tile in level.explored

    def _note_visibility(self, level, engine, active_tiles, render_tiles,
                         background, boss_fog: bool = False,
                         cutscene_override: bool = False) -> None:
        """Log the render visibility states when they change.

        Boss floors use the pure-black override: only FOV-visible tiles are
        rendered and every occluded/out-of-FOV tile stays hidden over the
        #000000 background.  During the DM-300 post-death cutscene the
        override is disabled: every arena floor and wall tile renders at full
        detail with readable lighting over a non-black background.  Normal
        floors keep their active-room/discovered low-res/unexplored rule.
        """
        if render_tiles is None:
            render_tiles = active_tiles
        unexplored_exists = len(level.explored) < level.w * level.h
        discovered_exists = len(render_tiles) > len(active_tiles)
        room_key = self._active_room_key
        if room_key is not None and len(room_key) > 1 and room_key[1] == "corridor":
            room_key = None
        key = (id(level), bool(active_tiles), discovered_exists,
               unexplored_exists, tuple(background), room_key, bool(boss_fog),
               bool(cutscene_override))
        if key == self._visibility_diag_key:
            return
        self._visibility_diag_key = key
        discovered = render_tiles - active_tiles
        unexplored_rendered = discovered - level.explored
        active_missing = active_tiles - render_tiles
        active_states = {"full"} if active_tiles and not active_missing else set()
        if cutscene_override:
            lowres_states = set()
            black_states = set()
            discovered_tiles = 0
            unexplored_rendered = set()
            background = tuple(background)
        elif boss_fog:
            # Classic black shading: explored but non-visible tiles are black,
            # never coarse colour geometry.
            nonvisible = set(level.explored) - set(active_tiles)
            lowres_states = set()
            black_states = {"black"} if (nonvisible or unexplored_exists) else set()
            discovered_tiles = len(nonvisible)
            background = (0, 0, 0)
        else:
            lowres_states = ({"lowres_muted"}
                             if discovered and not unexplored_rendered else set())
            black_states = {"black"} if unexplored_exists else set()
            discovered_tiles = len(discovered)
        info = {"active_states": active_states,
                "lowres_states": lowres_states,
                "black_states": black_states,
                "background": tuple(background),
                "boss_fog_override": bool(boss_fog),
                "cutscene_override": bool(cutscene_override),
                "active_tiles": len(active_tiles),
                "discovered_tiles": discovered_tiles,
                "nonvisible_blacked": discovered_tiles if boss_fog else 0,
                "unexplored_rendered": len(unexplored_rendered),
                "active_missing": len(active_missing),
                "cutscene_black_tiles": len(black_states),
                "cutscene_fogged_tiles": len(lowres_states),
                "cutscene_missing_tiles": len(active_missing) if cutscene_override else 0}
        self.last_visibility_info = info
        if engine is not None:
            from game.core import boss_diag
            if cutscene_override:
                boss_diag.verify_dm300_cutscene_visibility(info, engine)
            else:
                boss_diag.verify_render_visibility(info, engine)
            if (self.last_trampled_info is not None
                    and self._trampled_diag_version != self._static_version):
                self._trampled_diag_version = self._static_version
                boss_diag.verify_trampled_proxy(self.last_trampled_info, engine)

    def focus(self, player) -> None:
        self.camera.snap_to_target(player.x / TILE, player.y / TILE)

    def screen_to_world(self, pos) -> tuple[float, float]:
        return self.camera.screen_to_world(pos[0], pos[1])

    # ------------------------------------------------------------------
    # Vectorised full-detail static path (gameplay view)
    # ------------------------------------------------------------------
    def _np_tile_entry(self, tile, far: bool = False, muted: bool = False):
        """Cache a tile's faces as NumPy arrays for the hot path.

        ``muted`` builds the coarse discovered/occluded proxy; active-room
        tiles keep the unmuted full-detail path.
        """
        cache = (self._np_tile_cache_muted if muted
                 else (self._np_tile_cache_lod if far else self._np_tile_cache))
        cached = cache.get(tile, ...)
        if cached is not ...:
            return cached
        if muted:
            packed = (self._static_grid_far.get(tile)
                      or self._static_grid.get(tile))
        else:
            packed = (self._static_grid_far if far else self._static_grid).get(tile)
            if not packed and far:
                packed = self._static_grid.get(tile)
        if not packed:
            cache[tile] = None
            return None
        tile_verts, bucket = packed
        if muted:
            # The undercoat already has the plain cloth of a carpet in its own
            # colour; only the woven pattern goes on top.
            bucket = [record for record in bucket if not record[4] & _FIELD]
        if not tile_verts or not bucket:
            cache[tile] = None
            return None
        V = np.asarray(tile_verts, dtype=np.float64)
        count = len(bucket)
        width = 4
        for record in bucket:
            if len(record[0]) > width:
                width = len(record[0])
        I = np.empty((count, width), dtype=np.int32)
        M = np.ones((count, width), dtype=np.float64)
        L = np.empty(count, dtype=np.int32)
        NRM = np.empty((count, 3), dtype=np.float64)
        CEN = np.empty((count, 3), dtype=np.float64)
        TWO = np.empty(count, dtype=bool)
        GLOW = np.empty(count, dtype=np.float64)
        COL = np.empty((count, 3), dtype=np.float64)
        FLG = np.empty(count, dtype=np.int32)
        MUTE = np.full(count, bool(muted), dtype=bool)
        TID = np.full(count, tile[0] * 4096 + tile[1], dtype=np.int32)
        for k, record in enumerate(bucket):
            indices, normal, center, two_sided, flags, glow, base_color, _slot = record
            ln = len(indices)
            I[k, :ln] = indices
            if ln < width:
                I[k, ln:] = indices[-1]
                M[k, ln:] = 0.0
            L[k] = ln
            NRM[k] = normal
            CEN[k] = center
            TWO[k] = two_sided
            GLOW[k] = glow
            COL[k] = base_color
            FLG[k] = flags
        entry = (V, I, L, M, NRM, CEN, TWO, GLOW, COL, FLG, TID, MUTE)
        cache[tile] = entry
        return entry

    def _np_prepare_view(self, visible_tiles, key, focus=None,
                         active_tiles=None, render_tiles=None,
                         far_beyond: int | None = None):
        """Assemble the visible tiles' arrays into one batch.

        Active-room tiles keep the native mesh near the hero; discovered or
        occluded tiles outside the room use the coarse muted Base proxy.
        ``far_beyond`` uses the coarse full-colour proxy for active tiles
        beyond that radius (crowded boss floors and zoomed-out rooms), so the
        near ring keeps native detail while the moving camera stays fast.
        """
        if self._np_view_key == key and self._np_view is not None:
            return self._np_view
        if active_tiles is None:
            active_tiles = frozenset(visible_tiles or ())
        if render_tiles is None:
            render_tiles = active_tiles | frozenset(visible_tiles or ())
        entries = []
        width = 4
        memory: dict[tuple[int, int], list] = {}
        for tile in sorted(render_tiles):
            is_active = tile in active_tiles
            use_far = bool(
                is_active and far_beyond is not None and focus is not None
                and max(abs(tile[0] - focus[0]), abs(tile[1] - focus[1]))
                > far_beyond)
            entry = self._np_tile_entry(tile, far=use_far, muted=not is_active)
            if entry is None:
                continue
            # Lit tiles in small blocks, remembered ones in larger ones.
            spot = (tile[0] // 6, tile[1] // 6) if not is_active else (tile[0] // 3, tile[1] // 3, use_far)
            memory.setdefault(spot, []).append(entry)
        # Remembered tiles hardly ever change: they come in ready-made blocks,
        # so a step of the hero does not join a thousand small arrays again.
        for spot, parts in memory.items():
            known = self._np_memory_blocks.get(spot)
            if known is None or len(known[0]) != len(parts) \
                    or any(a is not b for a, b in zip(known[0], parts)):
                known = self._np_memory_blocks[spot] = parts, _joined(parts)
            entries.append(known[1])
        width = max([width, *(entry[1].shape[1] for entry in entries)])
        vparts = []
        iparts = []
        lparts = []
        mparts = []
        nparts = []
        cparts = []
        tparts = []
        gparts = []
        colparts = []
        fparts = []
        tidparts = []
        muteparts = []
        offset = 0
        for entry in entries:
            V, I, L, M, NRM, CEN, TWO, GLOW, COL, FLG, TID, MUTE = entry
            if len(V) == 0:
                continue
            vparts.append(V)
            if I.shape[0]:
                if I.shape[1] < width:
                    pad = width - I.shape[1]
                    I = np.concatenate(
                        (I, np.repeat(I[:, -1:], pad, axis=1)), axis=1)
                    M = np.concatenate(
                        (M, np.zeros((I.shape[0], pad), dtype=np.float64)),
                        axis=1)
                iparts.append(I + offset)
                lparts.append(L)
                mparts.append(M)
                nparts.append(NRM)
                cparts.append(CEN)
                tparts.append(TWO)
                gparts.append(GLOW)
                colparts.append(COL)
                fparts.append(FLG)
                tidparts.append(TID)
                muteparts.append(MUTE)
            offset += len(V)
        if vparts:
            V = np.concatenate(vparts, axis=0)
        else:
            V = np.empty((0, 3), dtype=np.float64)
        if iparts:
            I = np.concatenate(iparts, axis=0)
            L = np.concatenate(lparts, axis=0)
            M = np.concatenate(mparts, axis=0)
            NRM = np.concatenate(nparts, axis=0)
            CEN = np.concatenate(cparts, axis=0)
            TWO = np.concatenate(tparts, axis=0)
            GLOW = np.concatenate(gparts, axis=0)
            COL = np.concatenate(colparts, axis=0)
            FLG = np.concatenate(fparts, axis=0)
            TID = np.concatenate(tidparts, axis=0)
            MUTE = np.concatenate(muteparts, axis=0)
        else:
            I = np.empty((0, 4), dtype=np.int32)
            L = np.empty(0, dtype=np.int32)
            M = np.empty((0, 4), dtype=np.float64)
            NRM = np.empty((0, 3), dtype=np.float64)
            CEN = np.empty((0, 3), dtype=np.float64)
            TWO = np.empty(0, dtype=bool)
            GLOW = np.empty(0, dtype=np.float64)
            COL = np.empty((0, 3), dtype=np.float64)
            FLG = np.empty(0, dtype=np.int32)
            TID = np.empty(0, dtype=np.int32)
            MUTE = np.empty(0, dtype=bool)
        view = {
            "V": V, "I": I, "L": L, "M": M,
            "NRM": NRM, "CEN": CEN, "TWO": TWO,
            "GLOW": GLOW, "COL": COL, "FLG": FLG, "TID": TID,
            "MUTE": MUTE,
            "GROUND": ((np.abs(NRM[:, 2]) > 0.99)
                       & (np.abs(CEN[:, 2]) <= GROUND_MAX_Z)),
            "I_cols4": [I[:, 0], I[:, 1], I[:, 2], I[:, 3]],
            "long_rows": np.flatnonzero(L > 4),
        }
        self._np_view_key = key
        self._np_view = view
        self._np_light_sig = None
        self._np_lit = None
        self._np_opened_key = None
        self._np_opened_mask = None
        return view

    def _np_refresh_lit(self, view, lights, light_sig):
        """Vectorised equivalent of _shade_lit for plain static faces."""
        if self._np_light_sig == light_sig and self._np_lit is not None:
            return False
        NRM = view["NRM"]
        CEN = view["CEN"]
        GLOW = view["GLOW"]
        COL = view["COL"]
        if len(NRM) == 0:
            self._np_lit = np.empty((0, 3), dtype=np.int32)
            self._np_light_sig = light_sig
            return True
        nx = NRM[:, 0]
        ny = NRM[:, 1]
        nz = NRM[:, 2]
        brightness = 0.34 + 0.18 * np.abs(nz)
        key = nx * KEY_DIR[0] + ny * KEY_DIR[1] + nz * KEY_DIR[2]
        brightness = brightness + np.maximum(key, 0.0) * 0.24
        cx = CEN[:, 0]
        cy = CEN[:, 1]
        cz = CEN[:, 2]
        for light in lights:
            dx = light.x - cx
            dy = light.y - cy
            dz = light.z - cz
            d2 = dx * dx + dy * dy + dz * dz
            radius = light.radius
            ok = (d2 < radius * radius) & (d2 > 1e-6)
            distance = np.sqrt(np.where(ok, d2, 1.0))
            atten = (1.0 - distance / radius) ** 2 * light.intensity
            dot = (nx * dx + ny * dy + nz * dz) / distance
            add = np.where(dot > 0.0, atten * (0.35 + 0.75 * dot),
                           atten * 0.35)
            brightness = brightness + np.where(ok, add, 0.0)
        brightness = np.minimum(2.1, brightness + GLOW * 0.55)
        if getattr(self, "_frame_cutscene_override", False):
            # Full readable lighting for every cutscene floor and wall tile.
            brightness = np.maximum(brightness, 0.82)
        muted = view.get("MUTE")
        if muted is not None:
            # Remembered: evenly lit, then veiled in ``_np_compute_colors``.
            brightness = np.where(muted, np.maximum(brightness, MEMORY_LIGHT), brightness)
        r = np.minimum(255, (COL[:, 0] * brightness * 1.02).astype(np.int32))
        g = np.minimum(255, (COL[:, 1] * brightness * 0.99).astype(np.int32))
        b = np.minimum(255, (COL[:, 2] * brightness * 0.92).astype(np.int32))
        self._np_lit = np.stack((r, g, b), axis=1)
        self._np_light_sig = light_sig
        return True

    def _np_compute_colors(self, view, order, depth, fog, now, indices=None):
        """Fog blend plus animated water/lava/waterfall/well tint."""
        if indices is not None:
            order = order[indices]
            depth = depth[indices]
        lit = self._np_lit[order]
        if getattr(self, "_frame_cutscene_override", False):
            # No depth fog / occlusion darkening during the death cutscene.
            blend = np.zeros(len(order), dtype=np.float64)
        else:
            amt = (depth - _FOG_START) / _FOG_SPAN
            amt = np.minimum(amt, _FOG_MAX)
            amt = np.maximum(amt, 0.0)
            active = amt > _FOG_MIN_AMOUNT
            blend = np.where(active, amt, 0.0)
        fr, fg, fb = fog
        colors = np.stack((
            lit[:, 0] + (fr - lit[:, 0]) * blend,
            lit[:, 1] + (fg - lit[:, 1]) * blend,
            lit[:, 2] + (fb - lit[:, 2]) * blend,
        ), axis=1).astype(np.int32)
        flags = view["FLG"][order]
        anim = flags & _ANIM_MASK
        if np.any(anim):
            cen = view["CEN"][order]
            mask = (anim == _ANIM_WATER)
            if np.any(mask):
                factor = 1.0 + 0.02 * np.sin(now * 2.0 + cen[mask, 0] * 1.7)
                selected = colors[mask].astype(np.float64)
                mul = factor[:, None] if selected.ndim == 2 else factor
                colors[mask] = np.clip(selected * mul, 0.0, 255.0).astype(np.int32)
            mask = (anim == _ANIM_LAVA)
            if np.any(mask):
                factor = 1.0 + 0.08 * (0.5 + 0.5 * np.sin(
                    now * 3.0 + cen[mask, 0]))
                selected = colors[mask].astype(np.float64)
                mul = factor[:, None] if selected.ndim == 2 else factor
                colors[mask] = np.clip(selected * mul, 0.0, 255.0).astype(np.int32)
            mask = (anim == _ANIM_FALL)
            if np.any(mask):
                factor = 1.0 + 0.10 * (0.5 + 0.5 * np.sin(
                    now * 5.5 - cen[mask, 1] * 4.0))
                selected = colors[mask].astype(np.float64)
                mul = factor[:, None] if selected.ndim == 2 else factor
                colors[mask] = np.clip(selected * mul, 0.0, 255.0).astype(np.int32)
            mask = (anim == _ANIM_WELL)
            if np.any(mask):
                factor = 1.0 + 0.10 * (0.5 + 0.5 * np.sin(now * 2.4))
                colors[mask] = np.clip(
                    colors[mask].astype(np.float64) * factor,
                    0.0, 255.0).astype(np.int32)
        muted = view.get("MUTE")
        if muted is not None:
            veiled = muted[order]
            colors[veiled] = (colors[veiled] * (1.0 - DARKNESS)).astype(np.int32)
        # Packed 0xRRGGBB ints: pygame accepts them directly and they avoid
        # thousands of per-face colour lists on every projected frame.
        r = np.clip(colors[:, 0], 0, 255).astype(np.int32)
        g = np.clip(colors[:, 1], 0, 255).astype(np.int32)
        b = np.clip(colors[:, 2], 0, 255).astype(np.int32)
        packed = r * 65536 + g * 256 + b
        return packed if self._card_frame else packed.tolist()

    def _np_animate_colors(self, view, np_static, fog, now) -> None:
        """Re-tint only the animated static faces; the rest stay cached."""
        anim_idx = np_static.get("anim_idx")
        if anim_idx is None or len(anim_idx) == 0:
            return
        packed = self._np_compute_colors(
            view, np_static["order"], np_static["depth_arr"], fog, now,
            anim_idx)
        colors = np_static["colors"]
        for pos, val in zip(anim_idx.tolist(), packed):
            colors[pos] = val

    def _too_small(self, view, fi):
        """Size up to which a face is left out, one by one (see ``load_guard``)."""
        thrift, limit = self.load.thrift, None
        if thrift.far_speck:
            tx, ty = self._thrift_focus
            centers = view["CEN"][fi]
            away = np.hypot(centers[:, 0] - tx, centers[:, 1] - ty)
            limit = thrift.speck + thrift.far_speck * np.maximum(away - 3.0, 0.0)
        return np.where(view["MUTE"][fi], thrift.dark_speck, thrift.speck if limit is None else limit)

    def _np_project(self, view, fog, opened_doors, boss_stairs_hidden, now):
        """Project, cull, shade, fog and depth-sort all visible static faces."""
        cam = self.camera
        cpx, cpy, cpz = cam._position
        blx, bly, blz = cam._look
        brx, bry, brz = cam._right
        bux, buy, buz = cam._up
        focal = cam._focal
        ccx, ccy = cam.center_x, cam.center_y
        V = view["V"]
        I = view["I"]
        FLG = view["FLG"]
        empty = {"depths": [], "rank": np.empty(0), "depth_arr": np.empty(0),
                 "colors": [], "pts": [], "order": np.empty(0, dtype=np.int32),
                 # The painter of the graphics card reads these two.
                 "flat": (np.empty(0), np.empty(0)), "long": {},
                 "order_list": [], "has_anim": False,
                 "anim_idx": np.empty(0, dtype=np.int32)}
        if len(V) == 0 or len(I) == 0:
            return empty
        seen = (V - (cpx, cpy, cpz)) @ np.array(((blx, brx, bux), (bly, bry, buy),
                                                 (blz, brz, buz)))
        vd = seen[:, 0]
        near = vd > NEAR
        scale = focal / np.where(near, vd, 1.0)
        sx = (ccx + seen[:, 1] * scale).astype(np.int32)
        sy = (ccy - seen[:, 2] * scale).astype(np.int32)
        CEN = view["CEN"]
        NRM = view["NRM"]
        front = (NRM[:, 0] * (cpx - CEN[:, 0]) + NRM[:, 1] * (cpy - CEN[:, 1])
                 + NRM[:, 2] * (cpz - CEN[:, 2])) > 0.0
        valid = view["TWO"] | front
        if boss_stairs_hidden:
            valid &= (FLG & _STAIRS) == 0
        if opened_doors:
            TID = view["TID"]
            doors_key = (id(view), frozenset(opened_doors))
            if self._np_opened_key != doors_key:
                self._np_opened_key = doors_key
                self._np_opened_mask = np.isin(
                    TID, [tx * 4096 + ty for tx, ty in opened_doors])
            opened_face = self._np_opened_mask
            valid &= ~(((FLG & _DOOR) != 0) & opened_face)
            valid &= ~(((FLG & _DOOR_OPEN) != 0) & ~opened_face)
        else:
            valid &= (FLG & _DOOR_OPEN) == 0
        # Everything below only looks at the faces turned to the camera.
        # Screen-space frustum culling: a moving cutscene camera otherwise
        # sends thousands of off-screen polygons through the draw loop.
        fi = np.flatnonzero(valid)
        corners = I[fi].T               # short faces repeat their last corner
        fx, fy = sx[corners], sy[corners]
        min_x, max_x = fx.min(axis=0), fx.max(axis=0)
        min_y, max_y = fy.min(axis=0), fy.max(axis=0)
        margin = 24
        sw = float(cam.viewport_w)
        sh = float(cam.viewport_h)
        fi = fi[near[corners].all(axis=0)
                & (max_x >= -margin) & (min_x <= sw + margin)
                & (max_y >= -margin) & (min_y <= sh + margin)
                # A speck of a pixel or two cannot be told from its neighbours.
                # Under the veil of memory that goes for small stones as well.
                & ((max_x - min_x) + (max_y - min_y) > self._too_small(view, fi))]
        if len(fi) == 0:
            return empty
        c0, c1, c2, c3 = view["I_cols4"]
        depth = 0.25 * (vd[c0[fi]] + vd[c1[fi]] + vd[c2[fi]] + vd[c3[fi]])
        odd = np.flatnonzero(view["L"][fi] != 4)
        if len(odd):
            rows = fi[odd]
            depth[odd] = np.einsum("ij,ij->i", vd[I[rows]], view["M"][rows]) \
                / view["L"][rows]
        # The undercoat (scenery_speed) goes first; its real depth sets its fog.
        rank = depth + np.where(fi >= view.get("UNDER", len(I)), 1000.0,
                                np.where(view["GROUND"][fi], np.where(
                                    view["CEN"][fi, 2] > COVER_Z, COVER_RANK, GROUND_RANK), 0.0))
        by_rank = np.argsort(-rank, kind="stable")
        order = fi[by_rank]
        rank = rank[by_rank]
        depth_arr = depth[by_rank]
        colors = self._np_compute_colors(view, order, depth_arr, fog, now)
        # Outlines as two flat columns: the paint loop strings them together on
        # the fly.  Only a face with more than four corners needs real lists.
        flat = I[order, :4].ravel()
        static = {"flat": (sx[flat], sy[flat]), "pts": None, "long": {}}
        lengths = view["L"][order]
        if len(view["long_rows"]):
            screen = np.stack((sx, sy), axis=1)
            for k in np.flatnonzero(lengths > 4).tolist():
                static["long"][k] = screen[I[order[k], :lengths[k]]].tolist()
        anim_idx = np.flatnonzero(FLG[order] & _ANIM_MASK)
        has_anim = bool(len(anim_idx))
        return {"depths": rank.tolist(), "rank": rank, "depth_arr": depth_arr,
                "colors": colors, **static, "order": order,
                "order_list": order.tolist(), "has_anim": has_anim,
                "anim_idx": anim_idx}

    # ------------------------------------------------------------------
    # Full static-scene cache for a still camera
    # ------------------------------------------------------------------
    _SCENE_CELL = 24

    def _frame_group_boxes(self, faces) -> list[tuple[float, int, int, int, int]]:
        """Depth/screen box of each dynamic object group in this frame."""
        out = []
        for start, end in self._frame_groups:
            if end <= start or end > len(faces):
                continue
            chunk = faces[start:end]
            max_depth = max(face[0] for face in chunk)
            gx0 = gy0 = 1 << 30
            gx1 = gy1 = -(1 << 30)
            for _depth, points, _color in chunk:
                for px_, py_ in points:
                    if px_ < gx0:
                        gx0 = px_
                    if px_ > gx1:
                        gx1 = px_
                    if py_ < gy0:
                        gy0 = py_
                    if py_ > gy1:
                        gy1 = py_
            if gx1 >= gx0 and gy1 >= gy0:
                out.append((max_depth, int(gx0), int(gy0),
                            int(gx1), int(gy1)))
        return out

    @staticmethod
    def _outline_stream(np_static):
        """The painted outlines one after the other, made on the fly."""
        xs, ys = np_static["flat"]
        points = zip(xs.tolist(), ys.tolist())
        quads = zip(points, points, points, points)
        # The few faces with more corners replace the quad of their place.
        return map(np_static["long"].get, count(), quads) if np_static["long"] else quads

    def _static_outlines(self, np_static) -> list:
        """The same outlines as a list, kept for a still camera."""
        if np_static["pts"] is None:
            np_static["pts"] = list(self._outline_stream(np_static))
        return np_static["pts"]

    def _paint_merged(self, surface, np_static, faces) -> None:
        """Paint the sorted static list with the sorted moving faces between.

        The static faces between two moving ones go to pygame in one run.
        A face without an outline is the translucent layer of a creature.
        """
        card = self.gpu
        if card is None or self.render_scale < 0.999:
            self._paint_by_hand(surface, np_static, faces)
            return
        started, on_card = time.perf_counter(), card.wanted
        if on_card:
            try:
                on_card = self._paint_on_card(card, surface, np_static, faces)
            except Exception:
                # The card only saves time: without it the game goes on as before.
                traceback.print_exc()
                card.close()
                self.gpu, on_card = None, False
        if not on_card:
            if self._solids:
                self._unpack_solids(faces)
                faces.sort(key=_FIRST_ITEM, reverse=True)
            self._paint_by_hand(surface, np_static, faces)
        card.note(on_card, time.perf_counter() - started)

    def _paint_on_card(self, card, surface, np_static, faces) -> bool:
        """The same picture from the graphics card; False when it cannot."""
        layer = next((i for i, face in enumerate(faces) if face[1] is None), None)
        behind = faces if layer is None else faces[:layer]
        if layer is None:
            return card.paint(surface, surface.get_clip(), *gpu_painter.merge(np_static, faces, self._solids))
        # What lies in front of a translucent layer is painted after it.
        cut = int(np.searchsorted(-np_static["rank"], -faces[layer][0], side="right"))
        front = {**np_static, "flat": tuple(axis[cut * 4:] for axis in np_static["flat"]),
                 "colors": np_static["colors"][cut:], "rank": np_static["rank"][cut:], "pts": None, "quads": None,
                 "long": {row - cut: line for row, line in np_static["long"].items() if row >= cut}}
        back = {**np_static, "flat": tuple(axis[:cut * 4] for axis in np_static["flat"]),
                "colors": np_static["colors"][:cut], "rank": np_static["rank"][:cut], "quads": None,
                "long": {row: line for row, line in np_static["long"].items() if row < cut}}
        if not card.paint(surface, surface.get_clip(), *gpu_painter.merge(back, behind)):
            return False
        surface.blit(faces[layer][2], (self._alpha_ox, self._alpha_oy))
        self._paint_by_hand(surface, front, faces[layer + 1:])
        return True

    def _unpack_solids(self, faces) -> None:
        """The meshes meant for the card as ordinary faces (three or four corners)."""
        for depths, quads, paints in self._solids:
            colors = zip((paints >> 16).tolist(), (paints >> 8 & 255).tolist(), (paints & 255).tolist())
            faces.extend(zip(depths.tolist(), quads.astype(np.int32).tolist(), colors))
        self._solids = []

    def _paint_by_hand(self, surface, np_static, faces) -> None:
        """pygame paints the faces one after the other on the processor."""
        polygon = pygame.draw.polygon
        outlines = np_static["pts"]
        if outlines is None:
            outlines = self._outline_stream(np_static)
        # Pulling this iterator paints: no Python code runs between two calls.
        colors = np_static["colors"]
        stream = map(polygon, repeat(surface), colors if isinstance(colors, list) else colors.tolist(), outlines)
        done = 0
        if faces:
            cuts = np.searchsorted(-np_static["rank"],
                                   -np.array([face[0] for face in faces]),
                                   side="right").tolist()
            for cut, (_depth, points, color) in zip(cuts, faces):
                if cut > done:
                    deque(islice(stream, cut - done), maxlen=0)
                    done = cut
                if points is None:
                    surface.blit(color, (self._alpha_ox, self._alpha_oy))
                else:
                    polygon(surface, color, points)
        deque(stream, maxlen=0)

    def _build_scene_cache(self, view, np_static, s_colors, size, bg_color,
                           polygon):
        """Bake every static face once; animated faces stay per-frame."""
        s_pts = self._static_outlines(np_static)
        s_order = np_static["order_list"]
        FLG = view["FLG"]
        slen = len(s_order)
        bg = self._bg_surface
        if bg is None or bg.get_size() != size:
            bg = pygame.Surface(size)
        bg.fill(bg_color)
        anim: list[int] = []
        for index in range(slen):
            if FLG[s_order[index]] & _ANIM_MASK:
                anim.append(index)
        baked = set(anim)
        _paint_run(bg, [c for i, c in enumerate(s_colors) if i not in baked],
                   [p for i, p in enumerate(s_pts) if i not in baked])
        self._bg_surface = bg
        bboxes = []
        for points in s_pts:
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            bboxes.append((min(xs), min(ys), max(xs), max(ys)))
        cell = self._SCENE_CELL
        anim_set = set(anim)
        grid: dict[tuple[int, int], list[int]] = {}
        min_cx = min_cy = 1 << 30
        max_cx = max_cy = -(1 << 30)
        for si, (x0, y0, x1, y1) in enumerate(bboxes):
            if si in anim_set:
                continue
            for cx in range(x0 // cell, x1 // cell + 1):
                if cx < min_cx:
                    min_cx = cx
                if cx > max_cx:
                    max_cx = cx
                for cy in range(y0 // cell, y1 // cell + 1):
                    if cy < min_cy:
                        min_cy = cy
                    if cy > max_cy:
                        max_cy = cy
                    key = (cx, cy)
                    bucket = grid.get(key)
                    if bucket is None:
                        grid[key] = [si]
                    else:
                        bucket.append(si)
        if not grid:
            min_cx = min_cy = max_cx = max_cy = 0
        cache = {"np_static": np_static, "lit": self._np_lit, "size": size,
                 "bg_color": bg_color, "grid": grid, "bboxes": bboxes,
                 "bg": bg, "anim": anim,
                 "bounds": (min_cx, min_cy, max_cx, max_cy)}
        self._scene_cache = cache
        return cache

    def _draw_scene_cache(self, surface, view, np_static, s_colors, faces,
                          groups, polygon, cache) -> None:
        """Draw dynamic and animated faces over the baked static scene."""
        s_depths = np_static["depths"]
        s_pts = self._static_outlines(np_static)
        bboxes = cache["bboxes"]
        grid = cache["grid"]
        anim = cache["anim"]
        cell = self._SCENE_CELL
        bmin_cx, bmin_cy, bmax_cx, bmax_cy = cache["bounds"]
        occ: set[int] = set()
        queries = list(groups)
        for si in anim:
            bx0, by0, bx1, by1 = bboxes[si]
            queries.append((s_depths[si], bx0, by0, bx1, by1))
        for max_depth, gx0, gy0, gx1, gy1 in queries:
            if gx1 < gx0 or gy1 < gy0:
                continue
            cx0 = max(gx0 // cell, bmin_cx)
            cx1 = min(gx1 // cell, bmax_cx)
            if cx0 > cx1:
                continue
            cy0 = max(gy0 // cell, bmin_cy)
            cy1 = min(gy1 // cell, bmax_cy)
            if cy0 > cy1:
                continue
            for cx in range(cx0, cx1 + 1):
                for cy in range(cy0, cy1 + 1):
                    bucket = grid.get((cx, cy))
                    if not bucket:
                        continue
                    for si in bucket:
                        if si in occ or s_depths[si] >= max_depth:
                            continue
                        bx0, by0, bx1, by1 = bboxes[si]
                        if (bx1 < gx0 or bx0 > gx1
                                or by1 < gy0 or by0 > gy1):
                            continue
                        occ.add(si)
        if not occ and not anim:
            for _depth, points, color in faces:
                polygon(surface, color, points)
            return
        combined = list(faces)
        for index in (*sorted(occ), *anim):
            combined.append((s_depths[index], s_pts[index], s_colors[index]))
        combined.sort(key=_FIRST_ITEM, reverse=True)
        for _depth, points, color in combined:
            polygon(surface, color, points)

    # ------------------------------------------------------------------
    def draw(self, surface, level, engine, player, hover=None,
             marker=None) -> None:
        now = time.perf_counter()
        dt = min(0.2, max(0.0, now - self._last_clock))
        self._last_clock = now
        self.time = engine.time
        self.camera.set_render_scale(self.render_scale)
        if dt > 1.0 / 48.0:
            self._detail_scale = max(0.22, self._detail_scale - 0.07)
        elif dt < 1.0 / 56.0:
            self._detail_scale = min(1.0, self._detail_scale + 0.02)
        # The game updates the camera once per tick (follow, free pan or
        # spectator); the renderer only refreshes the cached basis.
        self.camera._ensure()
        boss_alive = level.boss_alive()
        gate_cs = getattr(level, "gate_cutscene", None) or {}
        cutscene_override = bool(
            getattr(level, "floor", 0) == 15 and (
                getattr(level, "cutscene_full_visibility", False)
                or (gate_cs and not gate_cs.get("done"))))
        self._frame_cutscene_override = cutscene_override
        topo_version = getattr(level, "topology_version", 0)
        if self._refresh_overrides():
            self._static_level = None
        if self._static_level is not level:
            self._ensure_static(level)
        elif getattr(self, "_static_topo", -1) != topo_version:
            # A DM-300 wall break changes one tile.  Rebuild only that tile
            # and its wall neighbours instead of the whole level geometry,
            # which used to freeze the frame for ~600 ms per break.
            self._sync_topology(level, topo_version)
            self._sync_dynamic_cache(level)
            self._sync_level_visuals(level)
        else:
            self._sync_dynamic_cache(level)
            self._sync_level_visuals(level)

        self._eye = None                # the camera has settled for this frame
        # Meshes go to the card as arrays, never as lists of points.
        self._card_frame = bool(self.gpu is not None and self.gpu.settled and self.render_scale >= 0.999
                                and not self.spectator)
        surface = self._begin_3d_frame(surface)
        surface.set_clip(pygame.Rect(0, 0, surface.get_width(),
                                    surface.get_height()))
        fog = level.zone.fog
        # Unexplored space is pure black (#000000); only discovered areas get
        # geometry, so no unvisited tile can glow through the fog of war.
        cutscene_bg = (30, 25, 22)
        if cutscene_override:
            bg_color = cutscene_bg
        elif not self.spectator:
            bg_color = (0, 0, 0)
        else:
            bg_color = tuple(max(0, int(c * 0.35)) for c in fog)
        surface.fill(bg_color)

        self._streaks.clear()
        self._engine = engine
        lights = self._lights(level, engine, player)
        static_lights = self._lights(level, engine, player, flicker=False,
                                     anchor=self.static_light_anchor,
                                     static_only=True)
        # Static faces only need new lighting when the light rig or their
        # visibility changes; fog is applied every frame from the cached lit
        # colour, so the camera orbit position, target and zoom never force
        # a re-light.  The light values already include the zoom-scaled
        # torches and the hero light, so they capture target/zoom changes.
        if self.load.level > 1:                 # the hero's own light moves in small steps
            static_lights = [replace(light, x=round(light.x * 4) / 4, y=round(light.y * 4) / 4)
                             for light in static_lights]
        light_sig = tuple(
            (round(light.x, 1), round(light.y, 1), round(light.z, 1),
             round(light.intensity, 1), round(light.radius, 1))
            for light in static_lights
        )
        if light_sig != self._static_light_sig:
            self._static_light_sig = light_sig
            self._proj_dirty = [True] * _SHADE_GROUPS
        sig_obj = self._static_light_sig
        faces: list[tuple[float, list[tuple[int, int]], Color]] = []
        if self.spectator:
            px, py = self.camera.target
        else:
            px, py = player.x / TILE, player.y / TILE
        cam_x, cam_y, cam_z = self.camera.position
        stamp = int(self.time * SHADE_REFRESH_HZ)
        self._stamp = stamp
        shade_phase = self._frame_phase
        self._frame_phase = (shade_phase + 1) % _SHADE_GROUPS
        if self.spectator:
            visible_tiles = None
            explored = None
            vis_sig = None
            explored_sig = None
        else:
            visible_tiles = level.visible
            explored = level.explored
            # Content snapshots, not id/len: a same-length swap of visible
            # cells (or an in-place edit with a recycled set id) must still
            # invalidate the projection cache and the static shading cache.
            # The FOV updater bumps its version and edits the set in place, so
            # an unchanged mask reuses the cached snapshot with zero alloc.
            vis_ver = getattr(level, "fov_version", 0)
            vis_len = len(visible_tiles)
            if (self._vis_level is level and self._vis_src is visible_tiles
                    and self._vis_len == vis_len and self._vis_ver == vis_ver):
                vis_sig = self._vis_sig
            else:
                vis_sig = frozenset(visible_tiles)
                self._vis_level = level
                self._vis_src = visible_tiles
                self._vis_len = vis_len
                self._vis_ver = vis_ver
                self._vis_sig = vis_sig
            explored_ver = getattr(level, "explored_version", 0)
            explored_len = len(explored)
            if (self._explored_level is level and self._explored_src is explored
                    and self._explored_len == explored_len
                    and self._explored_ver == explored_ver):
                explored_sig = self._explored_sig
            else:
                explored_sig = frozenset(explored)
                self._explored_level = level
                self._explored_src = explored
                self._explored_len = explored_len
                self._explored_ver = explored_ver
                self._explored_sig = explored_sig

        if self.spectator:
            active_tiles = frozenset()
            render_tiles = None
            room_key = None
            self._frame_active_tiles = active_tiles
            self._frame_boss_fog = False
        else:
            from game.data.zones import boss_for
            boss_floor = (boss_for(getattr(level, "floor", 0)) is not None
                          or bool(getattr(level, "boss_floor", False)))
            boss_fog = boss_floor and not cutscene_override
            self._frame_boss_fog = boss_fog
            if cutscene_override:
                # Post-death cutscene: no black fog, no muted proxies.  Every
                # arena floor and wall tile renders at full detail with full
                # readable lighting on a non-black background.
                active_tiles = self._cutscene_render_tiles(
                    level, vis_sig if vis_sig is not None else visible_tiles)
                self._frame_active_tiles = active_tiles
                hero_tile = (int(player.x // TILE), int(player.y // TILE))
                room_key = (id(level), "cutscene", hero_tile)
                self._active_room_key = room_key
                render_tiles = active_tiles
                bg_color = cutscene_bg
            elif boss_fog:
                # Boss-floor override: FOV/LOS frustum culling only.  Any
                # non-visible tile (occluded or out of FOV) is pure black.
                active_tiles = frozenset(vis_sig or ())
                self._frame_active_tiles = active_tiles
                hero_tile = (int(player.x // TILE), int(player.y // TILE))
                room_key = (id(level), "boss_fog", hero_tile)
                self._active_room_key = room_key
                render_tiles = active_tiles
                bg_color = (0, 0, 0)
            else:
                active_tiles = self._active_room_tiles(level, player)
                self._frame_active_tiles = active_tiles
                hero_tile = (int(player.x // TILE), int(player.y // TILE))
                room_key = self._active_room_key
                render_tiles = self._render_tiles_for(
                    level, explored, active_tiles, hero_tile, explored_sig, room_key)
            self._note_visibility(level, engine, active_tiles, render_tiles,
                                  bg_color, boss_fog=boss_fog,
                                  cutscene_override=cutscene_override)

        opened_doors = getattr(level, "opened_doors", ())
        # A boss floor hides the descent until its boss falls: the stair model
        # is skipped entirely, not merely dimmed.  Floor 15 also hides it while
        # DM-300 is still deferred (not spawned yet).
        boss_stairs_hidden = (boss_alive or
                              (getattr(level, "deferred_boss_key", None) == "dm300"
                               and not getattr(level, "boss_defeated", False)))
        # Crowded boss-floor arena: after wall breaks the visible FOV can grow
        # past 150 tiles.  Keep the near ring at native detail and draw only
        # the distant visible tiles with the coarse full-colour proxy so a
        # moving cutscene camera still holds 60 FPS.
        zoom = self.camera.zoom_ratio
        lod_beyond = None
        if cutscene_override:
            # Keep the gate/hero red-carpet zone at native detail; distant
            # arena tiles use the opaque full-colour coarse proxy (same lit
            # floor/wall colours, no fog) so the whole arena stays readable
            # and the cutscene camera holds 60 FPS over ~960 tiles.
            lod_beyond = 3
        elif self._frame_boss_fog and len(active_tiles) > 72:
            lod_beyond = 2 if len(active_tiles) > 120 else 4
        elif (not self.spectator and not self._frame_boss_fog
              and zoom < 0.55 and len(active_tiles) > 64):
            # Zoomed-out non-boss room: active tiles beyond 5 tiles from the
            # hero use the coarse full-colour proxy; the near ring keeps full
            # native detail.  Large halls drop more than half their static
            # faces while the floor/wall colours stay identical.
            lod_beyond = 4
        thrift = self.load.thrift
        if thrift.carving is not None and not self.spectator:
            lod_beyond = min(lod_beyond or 99, thrift.carving)
        self._thrift_focus = (px, py)
        detail_limit = (5.2 if zoom < 0.35 else 6.5) * self._detail_scale
        scenery_limit = 8.0 + 3.5 * zoom
        focus_t = (int(px), int(py))
        cache_key = (
            id(level), self._static_version,
            cam_x, cam_y, cam_z, self.camera.yaw, self.camera.pitch_deg, tuple(self.camera._look),
            self.camera.distance, tuple(self.camera.offset),
            tuple(self.camera.target), self.render_scale, self.spectator,
            self.camera.viewport_w, self.camera.viewport_h,
            boss_stairs_hidden,
            vis_sig,
            explored_sig,
            room_key,
            focus_t,
            tuple(sorted(opened_doors)),
            cutscene_override,
            self.load.level,
        )
        use_np = np is not None and not self.spectator
        np_static = None
        refreshed = False
        use_lod = self.spectator
        if use_np:
            lod_focus = focus_t
            if lod_beyond is not None and (cutscene_override or self._frame_boss_fog):
                target = self.camera.target
                lod_focus = (int(round(target[0])), int(round(target[1])))
            view_key = (self._static_version, vis_sig, explored_sig, room_key,
                        focus_t, lod_beyond, lod_focus, cutscene_override,
                        self.load.thrift.reach)
            view = self._np_prepare_view(visible_tiles, view_key, lod_focus,
                                         active_tiles=active_tiles,
                                         render_tiles=render_tiles,
                                         far_beyond=lod_beyond)
            lit_changed = self._np_refresh_lit(
                view, static_lights, (sig_obj, cutscene_override))
            proj_hit = (cache_key == self._static_proj_key
                        and self._np_proj is not None)
            if proj_hit:
                np_static = self._np_proj
                if lit_changed:
                    np_static["colors"] = self._np_compute_colors(
                        view, np_static["order"], np_static["depth_arr"],
                        fog, self.time)
                    self._bg_cache = None
                    refreshed = True
                elif np_static.get("has_anim"):
                    self._np_animate_colors(view, np_static, fog, self.time)
            else:
                np_static = self._np_project(
                    view, fog, opened_doors, boss_stairs_hidden, self.time)
                self._np_proj = np_static
                self._static_proj_key = cache_key
                self._bg_cache = None
                self._scene_cache = None
                refreshed = True
        else:
            proj_hit = cache_key == self._static_proj_key
            if proj_hit:
                projected_faces = self._static_proj_faces
                fine_faces = self._static_proj_fine
                animated_faces = self._static_proj_anim
            else:
                projected_faces = []
                fine_faces = []
                animated_faces = []
                if use_lod:
                    detail_r = max(_DETAIL_NEAR_MIN,
                                   _DETAIL_NEAR_BASE - _DETAIL_NEAR_ZOOM * zoom)
                    detail_r2 = detail_r * detail_r
                    reach = int(8.5 + 4.0 * zoom) + 2
                    tx0, tx1 = int(px) - reach, int(px) + reach + 1
                    ty0, ty1 = int(py) - reach, int(py) + reach + 1
                    tile_iter = ((tx, ty)
                                 for ty in range(max(0, ty0), min(level.h, ty1))
                                 for tx in range(max(0, tx0), min(level.w, tx1)))
                elif render_tiles is not None:
                    tile_iter = sorted(render_tiles)
                else:
                    tile_iter = sorted(visible_tiles)
                in_view = self.camera.in_view
                # Camera basis unpacked once for the inlined per-vertex projection.
                cam_obj = self.camera
                cpx, cpy, cpz = cam_obj._position
                blx, bly, blz = cam_obj._look
                brx, bry, brz = cam_obj._right
                bux, buy, buz = cam_obj._up
                focal = cam_obj._focal
                ccx, ccy = cam_obj.center_x, cam_obj.center_y
                for tile in tile_iter:
                    tx, ty = tile
                    if use_lod:
                        # Spectator/legacy LOD: near focus detail, far proxy.
                        dx_t = tx + 0.5 - px
                        dy_t = ty + 0.5 - py
                        if dx_t * dx_t + dy_t * dy_t <= detail_r2:
                            packed = self._static_grid.get(tile)
                        else:
                            packed = self._static_grid_far.get(tile)
                    elif active_tiles is not None and tile not in active_tiles:
                        # Discovered/occluded area: coarse proxy, muted tint.
                        packed = self._static_grid_far.get(tile) or self._static_grid.get(tile)
                    else:
                        # Active room: every tile at full native detail.
                        packed = self._static_grid.get(tile)
                    if not packed:
                        continue
                    tile_verts, bucket = packed
                    if not bucket:
                        continue
                    is_active = self.spectator or active_tiles is None or tile in active_tiles
                    if not is_active and (explored is None or tile not in explored):
                        continue
                    if not in_view((tx + 0.5, ty + 0.5, 0.7), 1.8):
                        continue
                    is_visible = is_active
                    door_opened = tile in opened_doors
                    tile_pts = [None] * len(tile_verts)
                    tile_dep = [0.0] * len(tile_verts)
                    for (indices, normal, center, two_sided, flags, glow,
                         base_color, slot) in bucket:
                        if flags & _STAIRS and boss_stairs_hidden:
                            continue
                        if flags & _DOOR and door_opened:
                            continue
                        if flags & _DOOR_OPEN and not door_opened:
                            continue
                        if use_lod:
                            limit = ((6.5 if zoom >= 0.35 else 5.2) if flags & _FINE
                                     else scenery_limit)
                            if (abs(center[0] - px) > limit
                                    or abs(center[1] - py) > limit):
                                continue
                        if not two_sided:
                            nx, ny, nz = normal
                            if (nx * (cam_x - center[0]) +
                                    ny * (cam_y - center[1]) +
                                    nz * (cam_z - center[2])) <= 0.0:
                                continue
                        ok = True
                        points = []
                        total = 0.0
                        for vi in indices:
                            point = tile_pts[vi]
                            if point is None:
                                vx, vy, vz = tile_verts[vi]
                                dx = vx - cpx
                                dy = vy - cpy
                                dz = vz - cpz
                                vd = dx * blx + dy * bly + dz * blz
                                if vd <= NEAR:
                                    tile_pts[vi] = False
                                    ok = False
                                    break
                                point = (int(ccx + (dx * brx + dy * bry + dz * brz)
                                             / vd * focal),
                                         int(ccy - (dx * bux + dy * buy + dz * buz)
                                             / vd * focal))
                                tile_pts[vi] = point
                                tile_dep[vi] = vd
                            elif point is False:
                                ok = False
                                break
                            points.append(point)
                            total += tile_dep[vi]
                        if not ok:
                            continue
                        depth = total / len(indices)
                        entry = (depth, points, normal, center, is_visible,
                                 glow, base_color, slot)
                        anim = flags & _ANIM_MASK
                        if flags & _FINE:
                            fine_faces.append(entry)
                        elif anim:
                            animated_faces.append((*entry, anim))
                        else:
                            projected_faces.append(entry)
                self._static_proj_key = cache_key
                self._static_proj_faces = projected_faces
                self._static_proj_fine = fine_faces
                self._static_proj_anim = animated_faces
                self._proj_sorted = None

            append = faces.append
            shade_lit = self._shade_lit
            apply_fog = self._apply_fog
            if self._proj_sorted is None:
                if vis_sig != self._shade_vis_sig:
                    self._shade_vis_sig = vis_sig
                    self._proj_dirty = [True] * _SHADE_GROUPS
            dirty_group = self._proj_dirty[shade_phase]
            if not proj_hit or dirty_group:
                for depth, points, normal, center, is_visible, glow, base_color, slot in projected_faces:
                    if ((not proj_hit or slot[3] == shade_phase)
                            and (slot[0] is not sig_obj or slot[1] is not is_visible)):
                        slot[4] = shade_lit(base_color, normal, center, lights,
                                            is_visible, glow)
                        slot[0] = sig_obj
                        slot[1] = is_visible
                        slot[5] = None
                        refreshed = True
                    if depth != slot[5]:
                        slot[2] = apply_fog(slot[4], depth, fog)
                        slot[5] = depth
                if dirty_group:
                    self._proj_dirty[shade_phase] = False
            if refreshed:
                self._bg_cache = None
            proj_sorted = self._proj_sorted
            if proj_sorted is None:
                proj_sorted = sorted(
                    ((depth + GROUND_RANK if is_ground_face(normal, center)
                      else depth, points, slot) for depth, points, normal, center,
                     is_visible, glow, base_color, slot in projected_faces),
                    key=_FIRST_ITEM, reverse=True)
                self._proj_sorted = proj_sorted
            for depth, points, normal, center, is_visible, glow, base_color, slot in fine_faces:
                if (use_lod and (abs(center[0] - px) > detail_limit
                                 or abs(center[1] - py) > detail_limit)):
                    continue
                if slot[0] is not sig_obj or slot[1] is not is_visible:
                    slot[4] = shade_lit(base_color, normal, center, lights,
                                        is_visible, glow)
                    slot[0] = sig_obj
                    slot[1] = is_visible
                    slot[5] = None
                if depth != slot[5]:
                    slot[2] = self._apply_fog(slot[4], depth, fog)
                    slot[5] = depth
                if is_ground_face(normal, center):
                    depth += GROUND_RANK
                append((depth, points, slot[2]))
            for (depth, points, normal, center, is_visible, glow, base_color,
                 slot, anim) in animated_faces:
                if slot[0] is not sig_obj or slot[1] is not is_visible:
                    slot[4] = shade_lit(base_color, normal, center, lights,
                                        is_visible, glow)
                    slot[0] = sig_obj
                    slot[1] = is_visible
                    slot[5] = None
                if depth != slot[5]:
                    slot[2] = self._apply_fog(slot[4], depth, fog)
                    slot[5] = depth
                color = slot[2]
                if anim == _ANIM_WATER:
                    ripple = 0.02 * math.sin(self.time * 2.0 + center[0] * 1.7)
                    color = shade(color, 1.0 + ripple)
                elif anim == _ANIM_LAVA:
                    pulse = 0.08 * (0.5 + 0.5 * math.sin(self.time * 3.0 + center[0]))
                    color = shade(color, 1.0 + pulse)
                elif anim == _ANIM_FALL:
                    flow = 0.10 * (0.5 + 0.5 * math.sin(self.time * 5.5 - center[1] * 4.0))
                    color = shade(color, 1.0 + flow)
                else:
                    pulse = 0.10 * (0.5 + 0.5 * math.sin(self.time * 2.4))
                    color = shade(color, 1.0 + pulse)
                if is_ground_face(normal, center):
                    depth += GROUND_RANK
                append((depth, points, color))

        self._frame_groups = []
        self._frame_alpha = False
        self._solids = []
        self._add_shadows(faces, level, player, lights, fog)
        self._add_entities(faces, level, engine, player, lights, fog, hover)
        self._add_items(faces, level, player, lights, fog)
        self._add_corpses(faces, level, player, lights, fog)
        self._add_props(faces, level, player, lights, fog)
        self._add_gates(faces, level, player, lights, fog)
        if (cutscene_override and engine is not None
                and self.last_gate_clip_info is not None):
            clip_info = self.last_gate_clip_info
            bucket = (int(float(clip_info.get("gate_sink", 0.0)) * 8),
                      bool(clip_info.get("finished")))
            if bucket != getattr(self, "_gate_clip_log_bucket", None):
                self._gate_clip_log_bucket = bucket
                from game.core import boss_diag as _bd
                _bd.verify_gate_floor_clipping(clip_info, engine)
        self._add_traps(faces, level, player, lights, fog)
        # The per-group screen boxes are only used by the cached-static patch
        # path; the normal moving-camera merge path ignores them, so skip the
        # per-vertex scan when no scene cache can be used this frame.
        has_clear = self._frame_alpha
        groups = []
        if (np_static is not None and not refreshed and not has_clear and not self._card_frame
                and not (surface.get_flags() & pygame.SRCALPHA)):
            cache = self._scene_cache
            cache_ok = (cache is not None and cache["np_static"] is np_static
                        and cache["lit"] is self._np_lit
                        and cache["size"] == surface.get_size()
                        and cache["bg_color"] == bg_color)
            if cache_ok or proj_hit:
                groups = self._frame_group_boxes(faces)

        if self._solids and (has_clear or np_static is None):
            self._unpack_solids(faces)
        if np_static is not None and not self._card_frame and not isinstance(np_static["colors"], list):
            np_static["colors"] = np_static["colors"].tolist()
        faces.sort(key=_FIRST_ITEM, reverse=True)
        polygon = pygame.draw.polygon
        # Faintly translucent creatures (the black Goo) carry RGBA faces.
        # Their faces blend on one overlay that is inserted at the creature's
        # own depth, so nearer geometry still draws over the ooze.  A scene
        # without RGBA faces (the usual case) merges the already sorted static
        # list with the dynamic list instead of re-sorting everything.
        if np_static is not None:
            s_colors = np_static["colors"]
            if not has_clear:
                cached = False
                if (not refreshed and not self._card_frame
                        and not (surface.get_flags() & pygame.SRCALPHA)):
                    size = surface.get_size()
                    cache = self._scene_cache
                    if (cache is not None and cache["np_static"] is np_static
                            and cache["lit"] is self._np_lit
                            and cache["size"] == size
                            and cache["bg_color"] == bg_color):
                        surface.blit(cache["bg"], (0, 0))
                        self._draw_scene_cache(surface, view, np_static,
                                               s_colors, faces, groups,
                                               polygon, cache)
                        cached = True
                    elif proj_hit:
                        cache = self._build_scene_cache(
                            view, np_static, s_colors, size, bg_color, polygon)
                        surface.blit(cache["bg"], (0, 0))
                        self._draw_scene_cache(surface, view, np_static,
                                               s_colors, faces, groups,
                                               polygon, cache)
                        cached = True
                if not cached:
                    self._paint_merged(surface, np_static, faces)
            else:
                # Translucent creatures: keep the pre-sorted static/dynamic
                # merge instead of rebuilding and re-sorting every static
                # face.  The alpha faces blend on a small clipped layer that
                # is inserted at the same depth as the old overlay.
                clear = []
                opaque = []
                for face in faces:
                    col = face[2]
                    if (isinstance(col, (tuple, list)) and len(col) == 4):
                        clear.append(face)
                    else:
                        opaque.append(face)
                layer = self._prepare_alpha_overlay(surface, clear)
                cut = max(face[0] for face in clear)
                if layer is not None:
                    at = sum(1 for face in opaque if face[0] >= cut)
                    opaque.insert(at, (cut, None, layer))
                self._paint_merged(surface, np_static, opaque)
        elif not has_clear:
            start = 0
            if (proj_hit and not refreshed
                    and not (surface.get_flags() & pygame.SRCALPHA)):
                # Every dynamic face is at depth <= dmax.  Static faces at
                # depth >= dmax are always drawn before all dynamic faces,
                # so on a still camera that prefix is kept as a prepared
                # image: one blit replaces thousands of polygon calls.
                size = surface.get_size()
                dmax = faces[0][0] if faces else 0.0
                bg = self._bg_surface
                cache = self._bg_cache
                if (cache is not None and cache[0] is proj_sorted
                        and cache[1] >= dmax and cache[3] == size
                        and cache[4] == bg_color):
                    start = cache[2]
                else:
                    count = 0
                    for entry in proj_sorted:
                        if entry[0] < dmax:
                            break
                        count += 1
                    if count:
                        if bg is None or bg.get_size() != size:
                            bg = pygame.Surface(size)
                        bg.fill(bg_color)
                        for index in range(count):
                            s = proj_sorted[index]
                            try:
                                polygon(bg, s[2][2], s[1])
                            except (TypeError, ValueError):  # pragma: no cover
                                pass
                        self._bg_surface = bg
                        self._bg_cache = (proj_sorted, dmax, count, size, bg_color)
                        start = count
                    else:
                        self._bg_cache = None
                if start:
                    surface.blit(bg, (0, 0))
            si = start
            slen = len(proj_sorted)
            di = 0
            dlen = len(faces)
            while si < slen or di < dlen:
                if di >= dlen or (si < slen and proj_sorted[si][0] >= faces[di][0]):
                    s = proj_sorted[si]
                    si += 1
                    try:
                        polygon(surface, s[2][2], s[1])
                    except (TypeError, ValueError):  # pragma: no cover
                        pass
                else:
                    d = faces[di]
                    di += 1
                    try:
                        polygon(surface, d[2], d[1])
                    except (TypeError, ValueError):  # pragma: no cover
                        pass
        else:
            if proj_sorted:
                combined = [(d, p, s[2]) for d, p, s in proj_sorted]
                combined.extend(faces)
                combined.sort(key=_FIRST_ITEM, reverse=True)
            else:
                combined = faces
            clear = [face for face in combined if len(face[2]) == 4]
            opaque = [face for face in combined if len(face[2]) != 4]
            overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            for _depth, points, color in clear:
                polygon(overlay, color, points)
            cut = max(face[0] for face in clear)
            inserted = False
            for _depth, points, color in opaque:
                if not inserted and _depth < cut:
                    surface.blit(overlay, (0, 0))
                    inserted = True
                try:
                    polygon(surface, color, points)
                except (TypeError, ValueError):  # pragma: no cover - degenerate
                    continue
            if not inserted:
                surface.blit(overlay, (0, 0))

        self._draw_effects(surface, level, engine)
        self._draw_life_links(surface, level)
        self._draw_dm300_electric(surface, level, engine)
        self._draw_summon_omens(surface, level)
        self._draw_mind_vision(surface, level, player)
        boss_fx.draw(self, surface, level)
        fist_fx.draw(self, surface, level)
        mob_fx.draw(self, surface, level, player)
        ability_fx.draw(self, surface, level, engine, self._streaks)
        self._draw_ground_effects(surface, level, engine)
        self._draw_descent_darkness(surface, level, player)
        self._draw_fire_smoke(surface, level, player)
        self._draw_quakes(surface, level, engine)
        self._draw_ankh_rain(surface, level, engine)
        self._draw_dewdrop_fx(surface, level, engine)
        self._draw_chasm_falls(surface, level, engine)
        self._draw_dojo_props(surface, level, engine)
        self._draw_blessed_ankh_fx(surface, level, engine)
        self._draw_well_particles(surface, level)
        self._draw_chasm_particles(surface, level, player)
        self._draw_heal_effects(surface, engine)
        self._draw_level_up_stars(surface, level, engine)
        self._draw_curse_effects(surface, engine, player)
        self._draw_burning_hero(surface, player)
        self._draw_bleeding(surface, player)
        self._draw_halos(surface, level, engine, player, lights)
        self._draw_enchant_auras(surface, level, player)
        self._draw_fog(surface, level)
        self._draw_entity_bars(surface, level, player)
        if marker is not None:
            self._draw_move_marker(surface, marker)
        self._draw_floating(surface, level, engine)
        if hover is not None and getattr(hover, "alive", False):
            self._draw_hover(surface, hover, level)
        surface.set_clip(None)
        self._end_3d_frame(surface)
        spent = time.perf_counter() - now
        self.heavy = spent > 1.15 * self._usual_time
        self._usual_time += 0.05 * (min(spent, 0.05) - self._usual_time)

    def _begin_3d_frame(self, target):
        """Render this frame into the low-resolution 3D surface."""
        self._canvas_target = target
        if self.render_scale >= 0.999:
            return target
        width, height = self._low_surface.get_size()
        if (width, height) != (self.camera.view_w, self.camera.view_h):
            self._low_surface = pygame.Surface(
                (self.camera.view_w, self.camera.view_h))
        return self._low_surface

    def _end_3d_frame(self, surface) -> None:
        """Upscale the low-resolution scene onto the logical canvas."""
        target = self._canvas_target
        if target is None or target is surface:
            return
        if surface.get_size() == target.get_size():
            target.blit(surface, (0, 0))
            return
        pygame.transform.scale(surface, target.get_size(), target)

    def _prepare_alpha_overlay(self, surface, clear):
        """Draw translucent faces into a small reusable SRCALPHA layer.

        Blending every translucent polygon on a full-screen overlay and
        blitting that overlay cost several milliseconds per frame while two
        mirror copies were alive.  The layer is clipped to the creatures'
        screen bounding box and its surface is reused across frames.
        """
        min_x = min_y = 1.0e9
        max_x = max_y = -1.0e9
        for _depth, points, _color in clear:
            for px, py in points:
                if px < min_x:
                    min_x = px
                if px > max_x:
                    max_x = px
                if py < min_y:
                    min_y = py
                if py > max_y:
                    max_y = py
        sw, sh = surface.get_size()
        if max_x < 0 or max_y < 0 or min_x >= sw or min_y >= sh:
            return None
        ox = max(0, int(min_x) - 1)
        oy = max(0, int(min_y) - 1)
        w = min(sw, int(max_x) + 2) - ox
        h = min(sh, int(max_y) + 2) - oy
        if w <= 0 or h <= 0:
            return None
        layer = self._alpha_surface
        if layer is None or layer.get_width() < w or layer.get_height() < h:
            alloc_w = max(w, 1)
            alloc_h = max(h, 1)
            # Quantise the reusable layer so a moving camera does not create
            # a new surface every frame.
            alloc_w = min(sw, ((alloc_w + 127) // 128) * 128)
            alloc_h = min(sh, ((alloc_h + 127) // 128) * 128)
            layer = pygame.Surface((alloc_w, alloc_h), pygame.SRCALPHA)
            self._alpha_surface = layer
        else:
            layer.fill((0, 0, 0, 0))
        polygon = pygame.draw.polygon
        for _depth, points, color in clear:
            polygon(layer, color, [(px - ox, py - oy) for px, py in points])
        self._alpha_ox = ox
        self._alpha_oy = oy
        return layer

    # ------------------------------------------------------------------
    # Static geometry
    # ------------------------------------------------------------------
    @staticmethod
    def _pack_static(bucket):
        """Pack a tile's faces into shared-vertex draw records.

        A Meshy tile repeats the same corner point across many faces, so the
        per-tile vertex table cuts the per-frame projections by ~3x: every
        unique vertex is projected once and its screen point reused by all
        faces that touch it.  ``slot`` is the shared shading cache cell:
        [light_sig, is_visible, display_color, refresh_group, lit_color,
        last_depth].
        """
        verts = []
        index_of = {}
        records = []
        field = _carpet_field(bucket)
        for face in bucket:
            kind = face.kind
            flags = _ANIM_FLAGS.get(kind, 0)
            if kind == "carpet" and face.color == field:
                flags |= _FIELD
            if kind in FINE_DETAIL_KINDS:
                flags |= _FINE
            elif kind in ("stairs", "stairs_down"):
                flags |= _STAIRS
            elif kind == "door":
                flags |= _DOOR
            elif kind == "door_open":
                flags |= _DOOR_OPEN
            indices = []
            for vert in face.verts:
                index = index_of.get(vert)
                if index is None:
                    index = len(verts)
                    index_of[vert] = index
                    verts.append(vert)
                indices.append(index)
            records.append((tuple(indices), face.normal, face.center,
                            face.two_sided, flags, face.glow, face.color,
                            [-1, None, face.color, len(records) % _SHADE_GROUPS,
                             face.color, None]))
        return tuple(verts), records

    @staticmethod
    def _face_area(face: StaticFace) -> float:
        """Approximate 3D area of a (convex) face polygon."""
        verts = face.verts
        ax, ay, az = verts[0]
        total = 0.0
        for i in range(1, len(verts) - 1):
            bx, by, bz = verts[i]
            cx, cy, cz = verts[i + 1]
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = cx - ax, cy - ay, cz - az
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            total += math.sqrt(nx * nx + ny * ny + nz * nz) * 0.5
        return total

    @staticmethod
    def _avg_color(acc, offset: int) -> Color:
        """Rounding helper: acc[offset] is the weight, then r/g/b sums."""
        weight = acc[offset]
        return (int(acc[offset + 1] / weight + 0.5),
                int(acc[offset + 2] / weight + 0.5),
                int(acc[offset + 3] / weight + 0.5))

    @staticmethod
    def _uncovered(bucket) -> list:
        """The faces of a tile without what is never seen.

        That is the flagstones under a carpet and the masonry behind a shelf.
        """
        area, books = 0.0, {}
        for face in bucket:
            if face.kind == "carpet":
                area += Renderer3D._face_area(face)
            elif face.kind == "bookshelf":
                side = (round(face.normal[0]), round(face.normal[1]))
                books[side] = books.get(side, 0) + 1
        hidden = {side for side, count in books.items() if count >= 8 and side != (0, 0)}
        if area <= 0.99 and not hidden:
            return bucket
        return [face for face in bucket if not (
            face.kind == "floor" and area > 0.99
            or face.kind == "wall" and (round(face.normal[0]), round(face.normal[1])) in hidden)]

    @classmethod
    def _coarse_shelves(cls, bucket, tile) -> list:
        """Books and door leaves from afar: three rows of two blurred colours.

        A city floor has hundreds of shelves; without this every library the
        hero has ever seen kept all its books.  Flames and ash stay as they are.
        """
        out, sides = [], {}
        for face in bucket:
            nx, ny, nz = face.normal
            if face.kind not in _BLURRED or face.glow > 0.0 or abs(nz) > 0.3:
                out.append(face)
                continue
            nx, ny = round(nx), round(ny)
            # A leaf hangs behind its frame: the two stay apart.
            layer = 0 if face.kind == "bookshelf" else round(face.center[0 if nx else 1] * 25)
            sides.setdefault((face.kind, nx, ny, layer), []).append(face)
        for (kind, nx, ny, _layer), faces in sides.items():
            if len(faces) < 8 or bool(nx) == bool(ny):
                out.extend(faces)
                continue
            along = 1 if nx else 0              # the axis the case runs along
            deep = 1 - along
            spots = [v for face in faces for v in face.verts]
            low, high = min(v[along] for v in spots), max(v[along] for v in spots)
            floor, top = min(v[2] for v in spots), max(v[2] for v in spots)
            plane = (max if nx + ny > 0 else min)(v[deep] for v in spots)
            if sum(map(cls._face_area, faces)) < 0.9 * (high - low) * (top - floor):
                out.extend(faces)               # a frame round an opening
                continue
            cells = [[0.0] * 4 for _ in range(6)]
            for face in faces:
                weight = cls._face_area(face)
                col = min(1, int(2 * (face.center[along] - low) / (high - low)))
                row = min(2, int(3 * (face.center[2] - floor) / (top - floor)))
                cell = cells[row * 2 + col]
                cell[0] += weight
                for i in range(3):
                    cell[i + 1] += weight * face.color[i]
            for index, cell in enumerate(cells):
                if cell[0] <= 0.0:
                    continue
                a0, a1 = (low + (high - low) * (index % 2 + k) / 2 for k in (0, 1))
                z0, z1 = (floor + (top - floor) * (index // 2 + k) / 3 for k in (0, 1))

                def at(a, z):
                    return (plane, a, z) if along else (a, plane, z)
                ring = (at(a0, z0), at(a1, z0), at(a1, z1), at(a0, z1))
                out.append(StaticFace(ring, cls._avg_color(cell, 0), (float(nx), float(ny), 0.0),
                                      at((a0 + a1) / 2, (z0 + z1) / 2), tile, kind))
        return out

    @classmethod
    def _coarse_faces(cls, bucket, tile) -> list:
        """Build the far Base proxy of one tile from its native faces.

        Floor tiles become a 2x2 grid of flat quads in the area-weighted
        colour of each cell; wall tiles keep an 8x3 colour grid per exposed
        side plus the top cap.  Every other face (doors, vines, props, decor)
        is kept unchanged, so nothing but tiny masonry detail disappears.
        Sparse legacy tiles (a single floor quad, a few wall courses) are
        already cheaper than a proxy and stay at full geometry.
        """
        bucket = cls._uncovered(bucket)
        floor_faces = [face for face in bucket if face.kind == "floor"]
        wall_faces = [face for face in bucket if face.kind == "wall"]
        statue_faces = [face for face in bucket if face.kind == "statue"]
        if any(face.kind in _BLURRED for face in bucket):
            bucket = cls._coarse_shelves(bucket, tile)
        if not floor_faces and not wall_faces and not statue_faces:
            return bucket
        tx, ty = tile
        out = [face for face in bucket
               if face.kind not in ("floor", "wall", "statue")]
        if statue_faces:
            # A carved statue carries ~220 faces: far away it becomes a
            # low-poly silhouette (plinth, body, beard, axe) in the same
            # stone tones, while the hero's neighbourhood keeps the detail.
            from game.render3d.models import build_dwarf_statue_lod
            mesh = build_dwarf_statue_lod()
            face_data = _mesh_face_data(mesh)
            cx, cy = tx + 0.5, ty + 0.5
            for face, (normal, local_center) in zip(mesh.faces, face_data):
                verts = tuple((cx + mesh.vertices[i][0], cy + mesh.vertices[i][1],
                               mesh.vertices[i][2]) for i in face.indices)
                center = (cx + local_center[0], cy + local_center[1], local_center[2])
                out.append(StaticFace(verts, face.color, normal, center, tile,
                                      "statue"))
        if len(floor_faces) <= 8:
            out.extend(floor_faces)
            floor_faces = []
        if len(wall_faces) <= 16:
            out.extend(wall_faces)
            wall_faces = []
        if floor_faces:
            acc = [0.0] * 4
            for face in floor_faces:
                weight = cls._face_area(face)
                if weight <= 0.0:
                    continue
                r, g, b = face.color
                acc[0] += weight
                acc[1] += weight * r
                acc[2] += weight * g
                acc[3] += weight * b
            if acc[0] > 0.0:
                color = cls._avg_color(acc, 0)
                verts = ((tx, ty, 0.0), (tx + 1.0, ty, 0.0),
                         (tx + 1.0, ty + 1.0, 0.0), (tx, ty + 1.0, 0.0))
                out.append(StaticFace(verts, color, (0.0, 0.0, 1.0),
                                      (tx + 0.5, ty + 0.5, 0.0), tile,
                                      "floor", two_sided=True))
        if wall_faces:
            zmin = min(v[2] for face in wall_faces for v in face.verts)
            zmax = max(v[2] for face in wall_faces for v in face.verts)
            zspan = zmax - zmin or 1.0
            # Side keys: 0=-X, 1=+X, 2=-Y, 3=+Y.  Each side keeps a 4x2
            # colour grid: four columns preserve the main rib / recess rhythm
            # and two rows keep the base and top course tones.
            cols, rows = 4, 2
            cell_count = cols * rows
            side_acc: dict[int, list] = {}
            top = [0.0] * 4
            for face in wall_faces:
                weight = cls._face_area(face)
                if weight <= 0.0:
                    continue
                r, g, b = face.color
                nx, ny, nz = face.normal
                if nz > 0.7:
                    top[0] += weight
                    top[1] += weight * r
                    top[2] += weight * g
                    top[3] += weight * b
                    continue
                cx, cy, cz = face.center
                if abs(nx) >= abs(ny):
                    side = 0 if nx < 0.0 else 1
                    u = cy - ty
                else:
                    side = 2 if ny < 0.0 else 3
                    u = cx - tx
                col = min(cols - 1, max(0, int(u * cols)))
                row = min(rows - 1, max(0, int((cz - zmin) / zspan * rows)))
                acc = side_acc.get(side)
                if acc is None:
                    acc = [0.0] * (cell_count * 4)
                    side_acc[side] = acc
                offset = (row * cols + col) * 4
                acc[offset] += weight
                acc[offset + 1] += weight * r
                acc[offset + 2] += weight * g
                acc[offset + 3] += weight * b
            if top[0] > 0.0:
                color = cls._avg_color(top, 0)
                verts = ((tx, ty, zmax), (tx + 1.0, ty, zmax),
                         (tx + 1.0, ty + 1.0, zmax), (tx, ty + 1.0, zmax))
                out.append(StaticFace(verts, color, (0.0, 0.0, 1.0),
                                      (tx + 0.5, ty + 0.5, zmax), tile, "wall"))
            side_normals = ((-1.0, 0.0, 0.0), (1.0, 0.0, 0.0),
                            (0.0, -1.0, 0.0), (0.0, 1.0, 0.0))
            for side, acc in side_acc.items():
                normal = side_normals[side]
                for row in range(rows):
                    z0 = zmin + zspan * row / rows
                    z1 = zmin + zspan * (row + 1) / rows
                    zm = (z0 + z1) * 0.5
                    for col in range(cols):
                        offset = (row * cols + col) * 4
                        if acc[offset] <= 0.0:
                            continue
                        color = cls._avg_color(acc, offset)
                        if side == 0 or side == 1:
                            x = tx + (0.002 if side == 0 else 0.998)
                            y0 = ty + col / cols
                            y1 = ty + (col + 1) / cols
                            verts = ((x, y0, z0), (x, y1, z0),
                                     (x, y1, z1), (x, y0, z1))
                            center = (x, ty + (col + 0.5) / cols, zm)
                        else:
                            y = ty + (0.002 if side == 2 else 0.998)
                            x0 = tx + col / cols
                            x1 = tx + (col + 1) / cols
                            verts = ((x0, y, z0), (x1, y, z0),
                                     (x1, y, z1), (x0, y, z1))
                            center = (tx + (col + 0.5) / cols, y, zm)
                        out.append(StaticFace(verts, color, normal, center,
                                              tile, "wall"))
        return out

    @staticmethod
    def _dynamic_states(level) -> dict:
        """Per-tile visual state of the animated assets (shelves, grass)."""
        states: dict[tuple[int, int], list] = {}
        for shelf in getattr(level, "bookshelves", ()):
            tile = (shelf.tx, shelf.ty)
            states.setdefault(tile, []).append(
                ("shelf", (shelf.ox, shelf.oy, _shelf_signature(shelf))))
        for veg in getattr(level, "vegetation", ()):
            tile = (veg.tx, veg.ty)
            state = ("charred" if veg.charred else
                     "burning" if veg.burning > 0 else
                     "trampled" if getattr(veg, "trampled", False) else
                     "furrowed" if getattr(veg, "furrowed", False) else "live")
            states.setdefault(tile, []).append(
                ("veg", (round(float(veg.height), 3), state)))
        for tile, ember in getattr(level, "burned_decor", {}).items():
            states.setdefault(tile, []).append(("burned", (bool(ember),)))
        for tile, key in _plants_of(level):
            states.setdefault(tile, []).append(("plant", (key,)))
        well = _well_state(level)
        if well is not None:
            states.setdefault(well[0], []).append(("well", well[1:]))
        return {
            tile: (level.tile(*tile),
                   tuple(sorted(items, key=lambda item: (item[0], str(item[1])))))
            for tile, items in states.items()
        }

    def _append_bookshelf(self, faces, shelf) -> None:
        variant, state, frame = _shelf_signature(shelf)
        mesh = _bookshelf_visual(variant, state, frame)
        if shelf.ox > 0:
            mesh = mesh.rotated_z(math.pi / 2)
        elif shelf.ox < 0:
            mesh = mesh.rotated_z(-math.pi / 2)
        elif shelf.oy > 0:
            mesh = mesh.rotated_z(math.pi)
        # Ash belongs to the original wall cell, not the wall-mounted offset.
        if state == "ash":
            x, y = shelf.tx + 0.5, shelf.ty + 0.5
        else:
            wx, wy = shelf.world
            x, y = wx / TILE, wy / TILE
        self._append_mesh(faces, mesh, (shelf.tx, shelf.ty), (x, y, 0.0),
                          "bookshelf", glow=0.55 if state == "burning" else 0.0)

    def _append_floor_tile(self, faces, level, tx: int, ty: int, zone,
                           tile_key) -> bool:
        """High-detail regional floor mesh (always >= 50 native faces)."""
        if zone.key not in RA.ZONE_REGION:
            return False
        variant = RA.select_floor(zone.key, tx, ty)
        decorated = RA.decorated_floor_at(level, tx, ty)
        mesh = RA.floor_mesh(zone.key, variant, decorated)
        start = len(faces)
        self._append_mesh(faces, mesh, tile_key, (tx + 0.5, ty + 0.5, 0.0),
                          "floor", two_sided=True)
        # The brick blocks of the floor mesh are closed solids: their vertical
        # and steep side faces can be back-face culled like any other masonry.
        # Only the up-facing surfaces stay two-sided, so a tile never vanishes.
        # ``_static`` keeps every face; the flag only affects the draw path.
        for face in faces[start:]:
            if abs(face.normal[2]) < 0.55:
                face.two_sided = False
        return True

    def _stairs_mesh(self, zone, direction: str, tile_key):
        if not self._asset_flags.get("stairs_" + direction):
            if zone.key in RA.ZONE_REGION:
                return RA.stairs_mesh(zone.key, direction,
                                      RA.variant_at(*tile_key))
        return build_model("stairs_" + direction, (150, 128, 86))

    def _append_well(self, faces, level) -> None:
        x, y = level.well
        model, glow = _well_state(level)[1:]
        self._append_mesh(faces, build_model(model), (int(x // TILE), int(y // TILE)),
                          (x / TILE, y / TILE, 0.0), "well", glow=glow)

    def _append_embers(self, faces, tile) -> None:
        """Coals where furniture burnt down (scenery swaps in the mesh)."""
        self._append_mesh(faces, Mesh(), tile, (tile[0] + 0.5, tile[1] + 0.5, 0.0),
                          "ember", glow=0.24)

    def _append_plant(self, faces, tile, key: str) -> None:
        turn = (tile[0] * 7 + tile[1] * 13) % 8 * math.pi / 4
        mesh = build_model(f"plant_{key}", (120, 160, 90)).rotated_z(turn)
        self._append_mesh(faces, mesh, tile, (tile[0] + 0.5, tile[1] + 0.5, 0.0), "plant")

    def _append_vegetation(self, faces, veg, zone) -> None:
        tile = (veg.tx, veg.ty)
        variant = RA.variant_at(veg.tx, veg.ty)
        # Trampled state is authoritative for every zone and every LOD: a
        # flattened clump never falls back to the tall high-grass mesh.
        if veg.charred:
            if zone.key in RA.ZONE_REGION:
                mesh = RA.ash_mesh(zone.key, variant)
            else:
                from game.render3d.geometry import box
                mesh = Mesh()
                mesh.add(box(0.46, 0.40, 0.025, (46, 40, 34), z0=0.004))
                mesh.add(box(0.22, 0.14, 0.018, (74, 62, 48), z0=0.026),
                         offset=(0.10, -0.06, 0.0))
            self._append_mesh(faces, mesh, tile,
                              (veg.tx + 0.5, veg.ty + 0.5, 0.0), "broken")
            return
        if veg.burning <= 0 and getattr(veg, "trampled", False):
            mesh = RA.trampled_mesh(zone.key, variant)
            self._append_mesh(faces, mesh, tile,
                              (veg.tx + 0.5, veg.ty + 0.5, 0.0), "grass")
            return
        if zone.key in RA.ZONE_REGION:
            mesh = RA.tall_vegetation_mesh(zone.key, variant, veg.height)
            if veg.furrowed and veg.burning <= 0:
                mesh = _furrowed(mesh)
            self._append_mesh(faces, mesh, tile,
                              (veg.tx + 0.5, veg.ty + 0.5, 0.0), "grass")
            return
        color = (74, 104, 54) if zone.key != "hell" else (92, 82, 58)
        color = shade(color, 0.92 + 0.12 * ((veg.tx + veg.ty) % 3))
        mesh = build_tall_grass(color, veg.height)
        if veg.furrowed and veg.burning <= 0:
            mesh = _furrowed(mesh)
        self._append_mesh(faces, mesh, tile,
                          (veg.tx + 0.5, veg.ty + 0.5, 0.0), "grass")

    def _capture_visual_state(self, level) -> None:
        """Remember the boss/carpet state baked into the static buckets."""
        self._static_boss_alive = level.boss_alive()
        self._baked_carpets = set(getattr(level, "carpets", ()) or ())

    def _sync_level_visuals(self, level) -> None:
        """Add/remove only staircase and unlocked carpet tiles locally."""
        boss_alive = level.boss_alive()
        old_alive = self._static_boss_alive
        carpets = getattr(level, "carpets", {}) or {}
        current_carpets = set(carpets.keys())
        old_carpets = self._baked_carpets
        carpet_changed = current_carpets != old_carpets
        stairs_changed = old_alive is not None and bool(old_alive) != bool(boss_alive)
        if not (carpet_changed or stairs_changed):
            return
        buckets = self._static_faces_by_tile
        dirty: set[tuple[int, int]] = set()
        if carpet_changed:
            for tx, ty in old_carpets ^ current_carpets:
                tile = (tx, ty)
                old = buckets.get(tile, [])
                built = [f for f in old if f.kind != "carpet"]
                variant = carpets.get(tile)
                if variant is not None:
                    self._append_carpet(built, tx, ty, variant, tile)
                if built:
                    buckets[tile] = built
                else:
                    buckets.pop(tile, None)
                dirty.add(tile)
        if stairs_changed and not getattr(level, "dojo_no_stairs", False):
            up_x, up_y = level.stairs_up
            down_x, down_y = level.stairs
            up_key = (int(up_x // TILE), int(up_y // TILE))
            down_key = (int(down_x // TILE), int(down_y // TILE))
            for tile in (up_key, down_key):
                if tile in buckets:
                    buckets[tile] = [f for f in buckets[tile]
                                     if f.kind not in ("stairs_up", "stairs_down")]
                dirty.add(tile)
            if not boss_alive:
                built = []
                self._append_mesh(built, self._stairs_mesh(level.zone, "up", up_key),
                                  up_key, (up_x / TILE, up_y / TILE, 0.0),
                                  "stairs_up", glow=0.2)
                if down_key != up_key and level.stairwell is None:
                    self._append_mesh(built,
                                      self._stairs_mesh(level.zone, "down", down_key),
                                      down_key, (down_x / TILE, down_y / TILE, 0.0),
                                      "stairs_down", glow=0.15)
                for face in built:
                    buckets.setdefault(face.tile, []).append(face)
        for tile in dirty:
            bucket = buckets.get(tile, [])
            if bucket:
                self._static_grid[tile] = self._pack_static(self._uncovered(bucket))
                self._static_grid_far[tile] = self._pack_static(
                    self._coarse_faces(bucket, tile))
            else:
                self._static_grid.pop(tile, None)
                self._static_grid_far.pop(tile, None)
            self._np_tile_cache.pop(tile, None)
            self._np_tile_cache_far.pop(tile, None)
            self._np_tile_cache_lod.pop(tile, None)
            self._np_tile_cache_muted.pop(tile, None)
        self._np_view_key = None
        self._np_view = None
        self._np_light_sig = None
        self._np_lit = None
        self._np_proj = None
        self._bg_cache = None
        self._scene_cache = None
        self._static = None          # flattened again when somebody asks
        self._static_version += 1
        self._static_proj_key = None
        self._proj_sorted = None
        self._baked_carpets = current_carpets
        self._static_boss_alive = boss_alive

    @property
    def _static(self) -> list[StaticFace]:
        """Every static face in one list (tools and tests; not the paint loop)."""
        if self._static_flat is None:
            self._static_flat = [face for bucket in self._static_faces_by_tile.values()
                                 for face in bucket]
        return self._static_flat

    @_static.setter
    def _static(self, faces) -> None:
        self._static_flat = faces

    @property
    def last_trampled_info(self):
        level, self._trampled_level = self._trampled_level, None
        if level is not None:
            self._audit_trampled(level)
        return self._trampled_info

    @last_trampled_info.setter
    def last_trampled_info(self, info) -> None:
        self._trampled_info, self._trampled_level = info, None

    def _refresh_trampled_diag(self, level) -> None:
        self._trampled_level = level        # counted when somebody asks

    def _audit_trampled(self, level) -> None:
        """Audit that every trampled clump stays low in the muted/FOV proxy.

        Runs only when static geometry or a grass state changes, never per
        frame.  ``max_z`` under 0.15 means flattened blades, not tall grass
        (whose living blades rise to 0.22+ even at minimum height).
        """
        tall_limit = 0.15
        trampled_tiles = []
        for veg in getattr(level, "vegetation", ()) or ():
            if level.tile(veg.tx, veg.ty) != FLOOR:
                continue
            if veg.charred or veg.burning > 0 or not getattr(veg, "trampled", False):
                continue
            trampled_tiles.append((veg.tx, veg.ty))
        bad = []
        for tile in trampled_tiles:
            packed = self._static_grid_far.get(tile) or self._static_grid.get(tile)
            if not packed or not packed[0]:
                continue
            max_z = max((v[2] for v in packed[0]), default=0.0)
            if max_z >= tall_limit:
                bad.append((tile, round(max_z, 3)))
        info = {
            "trampled_tiles": len(trampled_tiles),
            "tall_outside_fov": len(bad),
            "tall_tiles": bad,
            "max_z": max((max((v[2] for v in (self._static_grid_far.get(t) or
                                             self._static_grid.get(t) or ((), ()))[0]),
                              default=0.0) for t in trampled_tiles), default=0.0),
            "ok": len(bad) == 0,
        }
        self.last_trampled_info = info

    def _sync_dynamic_cache(self, level) -> None:
        """Refresh only changed shelf/grass buckets and wall-floor topology."""
        old = self._dynamic_cache_state
        tiles = level.tiles
        quick = (id(level),
                 [(v.tx, v.ty, v.height, v.charred, v.burning > 0,
                   getattr(v, "trampled", False), v.furrowed, tiles[v.ty][v.tx])
                  for v in getattr(level, "vegetation", ())],
                 # Only fire and ash change a shelf; it never moves.
                 [(shelf.charred, shelf.burning > 0 and _shelf_signature(shelf),
                   tiles[shelf.ty][shelf.tx])
                  for shelf in getattr(level, "bookshelves", ())],
                 dict(getattr(level, "burned_decor", {})), list(_plants_of(level)),
                 _well_state(level))
        if quick == self._dynamic_quick and old is self._dynamic_quick_for:
            return
        # Every shelf burns in its own rhythm.  A whole library on fire would
        # rebuild the scene in every frame: flames wait for the next beat,
        # whatever else changes is shown at once.
        calm = (quick[0], quick[1], [(ash, bool(fire), tile) for ash, fire, tile in quick[2]], *quick[3:])
        if calm == self._dynamic_calm and old is self._dynamic_quick_for \
                and 0.0 <= self.time - self._flames_drawn < FLAME_BEAT:
            return
        only_flames = calm == self._dynamic_calm and old is self._dynamic_quick_for
        self._dynamic_calm, self._flames_drawn = calm, self.time
        new = self._dynamic_states(level)
        self._dynamic_quick = quick
        self._dynamic_quick_for = old if old == new else new
        if old == new:
            return
        changed = {tile for tile in old.keys() | new.keys()
                   if old.get(tile) != new.get(tile)}
        if only_flames and len(changed) > FLAMES_AT_ONCE:
            # A burning library: a few shelves per frame, those in sight first.
            seen = getattr(level, "visible", ())
            waiting = sorted(changed, key=lambda tile: (tile not in seen, tile))[FLAMES_AT_ONCE:]
            for tile in waiting:
                changed.discard(tile)
                if tile in old:
                    new[tile] = old[tile]
                else:
                    new.pop(tile, None)
            if any(tile in seen for tile in waiting):
                self._dynamic_quick, self._flames_drawn = None, -99.0      # go on in the next frame
        buckets = self._static_faces_by_tile
        dirty: set[tuple[int, int]] = set()

        def replace(tile, kinds, replacements):
            previous = buckets.get(tile, [])
            buckets[tile] = [f for f in previous if f.kind not in kinds] + replacements
            dirty.add(tile)

        shelves_by_tile: dict[tuple[int, int], list] = {}
        for shelf in getattr(level, "bookshelves", ()):
            shelves_by_tile.setdefault((shelf.tx, shelf.ty), []).append(shelf)
        veg_by_tile: dict[tuple[int, int], list] = {}
        for veg in getattr(level, "vegetation", ()):
            veg_by_tile.setdefault((veg.tx, veg.ty), []).append(veg)
        for tile in changed:
            replacements = []
            for shelf in shelves_by_tile.get(tile, ()):
                self._append_bookshelf(replacements, shelf)
            for veg in veg_by_tile.get(tile, ()):
                if level.tile(veg.tx, veg.ty) == FLOOR and tile not in level.carpets:
                    self._append_vegetation(replacements, veg, level.zone)
            for _kind, value in new.get(tile, (0, ()))[1]:
                if _kind == "plant":
                    self._append_plant(replacements, tile, value[0])
                elif _kind == "well":
                    self._append_well(replacements, level)
            kinds = {"bookshelf", "grass", "broken", "plant", "well"}
            ember = getattr(level, "burned_decor", {}).get(tile)
            if ember is not None:
                # Burnt furniture: the piece is gone, coals may glow instead.
                kinds |= {"sewer_barrel", "ritual_banner", "barricade", "ember"}
                if ember:
                    self._append_embers(replacements, tile)
            replace(tile, kinds, replacements)

        topology = {tile for tile in changed if tile in old and tile in new
                    and old[tile][0] != new[tile][0]
                    and {old[tile][0], new[tile][0]} == {WALL, FLOOR}}
        wall_tiles = set(topology)
        for tx, ty in topology:
            wall_tiles.update(((tx - 1, ty), (tx + 1, ty), (tx, ty - 1), (tx, ty + 1)))
        for tx, ty in wall_tiles:
            if not (0 <= tx < level.w and 0 <= ty < level.h):
                continue
            tile = (tx, ty)
            built = []
            if level.tile(tx, ty) == WALL and self._wall_visible(level, tx, ty):
                self._append_wall_tile(built, level, tx, ty, level.zone, tile)
            replace(tile, {"wall"}, built)
        for tx, ty in topology:
            tile = (tx, ty)
            built = []
            if level.tile(tx, ty) == FLOOR:
                self._append_floor_tile(built, level, tx, ty, level.zone, tile)
            replace(tile, {"floor"}, built)
        for tile in dirty:
            bucket = buckets[tile]
            self._static_grid[tile] = self._pack_static(self._uncovered(bucket))
            self._static_grid_far[tile] = self._pack_static(
                self._coarse_faces(bucket, tile))
            self._np_tile_cache.pop(tile, None)
            self._np_tile_cache_far.pop(tile, None)
            self._np_tile_cache_lod.pop(tile, None)
            # The muted discovered/occluded proxy cache must drop the old
            # tall-grass geometry too, or a trampled tile outside FOV keeps
            # drawing as untrampled high grass.
            self._np_tile_cache_muted.pop(tile, None)
        self._np_view_key = None
        self._np_view = None
        self._np_light_sig = None
        self._np_lit = None
        self._np_proj = None
        self._bg_cache = None
        self._scene_cache = None
        self._static = None          # flattened again when somebody asks
        self._static_version += 1
        self._static_proj_key = None
        self._dynamic_cache_state = new
        self._refresh_trampled_diag(level)

    def _sync_topology(self, level, topo_version: int) -> None:
        """Incrementally rebuild tiles changed by a boss wall break."""
        broken = set(getattr(level, "destroyed_walls", ()) or ())
        if not broken or any(not (0 <= tx < level.w and 0 <= ty < level.h)
                             for tx, ty in broken):
            self._ensure_static(level)
            return
        buckets = self._static_faces_by_tile
        zone = level.zone
        dirty: set[tuple[int, int]] = set()
        wall_tiles: set[tuple[int, int]] = set()
        for tx, ty in broken:
            wall_tiles.update(((tx - 1, ty), (tx + 1, ty),
                               (tx, ty - 1), (tx, ty + 1)))
        for tx, ty in wall_tiles:
            if not (0 <= tx < level.w and 0 <= ty < level.h):
                continue
            tile = (tx, ty)
            previous = buckets.get(tile, [])
            kept = [face for face in previous if face.kind != "wall"]
            built: list[StaticFace] = []
            if level.tile(tx, ty) == WALL and self._wall_visible(level, tx, ty):
                self._append_wall_tile(built, level, tx, ty, zone, tile)
            buckets[tile] = kept + built
            if not buckets[tile]:
                buckets.pop(tile, None)
            dirty.add(tile)
        for tx, ty in broken:
            tile = (tx, ty)
            previous = buckets.get(tile, [])
            # A dried-up pool loses its water sheet as well.
            kept = [face for face in previous if face.kind not in ("wall", "water")]
            built = []
            current = level.tile(tx, ty)
            if current == FLOOR:
                color = shade(zone.floor if (tx + ty) % 2 else zone.floor_alt,
                              0.94 + 0.08 * ((tx * 13 + ty * 7) % 3))
                shop_room = getattr(level, "shop_room", None)
                if shop_room is not None and shop_room.contains(tx, ty):
                    color = self._shop_floor_color(level, zone, tx, ty, color)
                if (level.tile(tx + 1, ty) == WATER
                        or level.tile(tx - 1, ty) == WATER
                        or level.tile(tx, ty + 1) == WATER
                        or level.tile(tx, ty - 1) == WATER):
                    color = mix(shade(color, 0.9), zone.water, 0.24)
                if not self._append_floor_tile(built, level, tx, ty, zone, tile):
                    self._append_quad(built, tx, ty, 0.0, color, tile, "floor")
                carpets = getattr(level, "carpets", None) or {}
                carpet = carpets.get(tile)
                if carpet is not None:
                    self._append_carpet(built, tx, ty, carpet, tile)
            elif current == WALL and self._wall_visible(level, tx, ty):
                self._append_wall_tile(built, level, tx, ty, zone, tile)
            buckets[tile] = kept + built
            if not buckets[tile]:
                buckets.pop(tile, None)
            dirty.add(tile)
        for tile in dirty:
            bucket = buckets.get(tile, [])
            if bucket:
                self._static_grid[tile] = self._pack_static(self._uncovered(bucket))
                self._static_grid_far[tile] = self._pack_static(
                    self._coarse_faces(bucket, tile))
            else:
                self._static_grid.pop(tile, None)
                self._static_grid_far.pop(tile, None)
            self._np_tile_cache.pop(tile, None)
            self._np_tile_cache_far.pop(tile, None)
            self._np_tile_cache_lod.pop(tile, None)
            self._np_tile_cache_muted.pop(tile, None)
        self._np_view_key = None
        self._np_view = None
        self._np_light_sig = None
        self._np_lit = None
        self._np_proj = None
        self._bg_cache = None
        self._scene_cache = None
        self._static = None          # flattened again when somebody asks
        self._static_version += 1
        self._static_proj_key = None
        self._proj_sorted = None
        self._static_topo = int(topo_version)
        self._capture_visual_state(level)

    def _ensure_static(self, level) -> None:
        """Build/pack static geometry once per floor (or topology change)."""
        topo_version = int(getattr(level, "topology_version", 0))
        self._static = self._build_static(level)
        # Pack every face into a draw record once per floor: the hot loop
        # then unpacks a tuple and tests integer flags instead of reading
        # dataclass fields and comparing kind strings ~1500 times a frame.
        # ``_static`` itself stays for the public shape and the tests.
        self._static_faces_by_tile = {}
        for face in self._static:
            self._static_faces_by_tile.setdefault(face.tile, []).append(face)
        self._static_grid = {tile: self._pack_static(self._uncovered(bucket))
                             for tile, bucket in self._static_faces_by_tile.items()}
        self._static_grid_far = {
            tile: self._pack_static(self._coarse_faces(bucket, tile))
            for tile, bucket in self._static_faces_by_tile.items()}
        self._static_level = level
        self._static_topo = topo_version
        self._capture_visual_state(level)
        self._dynamic_cache_state = self._dynamic_states(level)
        self._static_version += 1
        self._static_proj_key = None
        self._proj_sorted = None
        self._np_tile_cache = {}
        self._np_tile_cache_far = {}
        self._np_tile_cache_lod = {}
        self._np_tile_cache_muted = {}
        self._np_view_key = None
        self._np_view = None
        self._np_light_sig = None
        self._np_lit = None
        self._np_proj = None
        self._bg_cache = None
        self._scene_cache = None
        self.last_trampled_info = None
        self._refresh_trampled_diag(level)

    def _prewarm_models(self, level) -> None:
        """Build creatures and flames before the first one comes in sight."""
        if getattr(level, "bookshelves", None):
            for variant in (1, 2, 3):       # kept for the whole run of the game
                for frame in range(24):
                    _bookshelf_visual(variant, "burning", frame)
        # Whatever wanders in or is summoned later, and brutes that get up again.
        from game.data.bestiary import make_monster
        coming = [make_monster(key, 0.0, 0.0, level.floor)
                  for key, *_weight in getattr(level.zone, "monsters", ())]
        for monster in list(coming):
            if monster.sprite in RISEN_SPRITES:
                risen = make_monster(monster.template_key, 0.0, 0.0, level.floor)
                risen.raging = True
                coming.append(risen)
        for entity in (*level.entities, *coming):
            if getattr(entity, "is_player", False):
                continue
            mesh, _scale = model_for_entity(entity)
            for height in (LOD_FAR_PX - 1.0, LOD_FAR_PX, 10_000.0):
                _mesh_face_records(select_enemy_mesh(
                    getattr(entity, "sprite", "humanoid"), entity.color,
                    getattr(entity, "accent_color", None), mesh, height))

    def prewarm_level(self, level, player=None) -> float:
        """Pre-warm static geometry, tile proxies and boss VFX resources.

        Called on floor load so the first crystal sight, toxic-cloud cast or
        DM-300 spawn never pays the mesh/proxy build cost on the main thread.
        """
        import time as _time
        started = _time.perf_counter()
        try:
            if (self._static_level is not level
                    or getattr(self, "_static_topo", -1) != int(
                        getattr(level, "topology_version", 0))):
                self._ensure_static(level)
            # Build every NumPy tile batch now (full + coarse) for all tiles
            # that carry geometry, so later FOV changes reuse cached arrays.
            for tile in self._static_faces_by_tile:
                self._np_tile_entry(tile, muted=False)
                self._np_tile_entry(tile, muted=True)
                self._np_tile_entry(tile, far=True, muted=False)
            self._prewarm_models(level)
            if int(getattr(level, "floor", 0)) == 15:
                # Warm the boss/effect models used by crystal sight, arcs and
                # the toxic cloud without adding geometry to the floor.
                try:
                    from game.render3d import models as _models
                    for name in ("dm300", "crystal", "toxic_cloud"):
                        try:
                            _models.build_model(name)
                        except Exception:
                            pass
                except Exception:
                    pass
            if player is not None:
                self._frame_boss_fog = True
                view_key = (self._static_version, None, None, None,
                            (int(player.x // TILE), int(player.y // TILE)))
                self._np_prepare_view(
                    frozenset(getattr(level, "visible", ())), view_key,
                    active_tiles=frozenset(getattr(level, "visible", ())),
                    render_tiles=frozenset(getattr(level, "visible", ())))
        except Exception:
            pass
        self.last_prewarm_ms = (_time.perf_counter() - started) * 1000.0
        return self.last_prewarm_ms

    def _build_static(self, level) -> list[StaticFace]:
        faces: list[StaticFace] = []
        zone = level.zone
        # Existing user part overrides keep their legacy models untouched.
        self._asset_flags = {name: has_overrides(name) for name in (
            "barricade", "stairs_up", "stairs_down", "door", "door_open")}
        for ty in range(level.h):
            for tx in range(level.w):
                tile = level.tile(tx, ty)
                tile_key = (tx, ty)
                if tile == WALL:
                    if not self._wall_visible(level, tx, ty):
                        continue
                    self._append_wall_tile(faces, level, tx, ty, zone, tile_key)
                    continue

                if tile == CHASM:
                    self._append_chasm_tile(faces, level, tx, ty, zone, tile_key)
                    continue
                carpet = level.carpets.get((tx, ty)) if hasattr(level, "carpets") else None
                if tile == WATER:
                    # A special aquarium reads as water in every region: the
                    # hell zone's rusty water would otherwise vanish into the
                    # red flagstones.
                    aquarium = level.special_rooms.get("aquarium")
                    if aquarium is not None and aquarium.contains(tx, ty):
                        base = (68, 132, 150)
                    else:
                        base = zone.water
                    color = shade(base, 1.0 if (tx + ty) % 2 else 0.92)
                    kind = "water"
                elif tile == LAVA:
                    color = (188, 74, 34)
                    kind = "lava"
                elif tile == SLUDGE:
                    variant = (tx * 7 + ty * 13) % len(SLUDGE_COLORS)
                    color = shade(SLUDGE_COLORS[variant],
                                  0.94 + 0.06 * ((tx * 5 + ty * 3) % 3))
                    kind = "sludge"
                else:
                    base = zone.floor if (tx + ty) % 2 else zone.floor_alt
                    color = shade(base, 0.94 + 0.08 * ((tx * 13 + ty * 7) % 3))
                    kind = "floor"
                    shop_room = getattr(level, "shop_room", None)
                    if shop_room is not None and shop_room.contains(tx, ty):
                        color = self._shop_floor_color(level, zone, tx, ty, color)
                    # Wet stone: floor next to water gets a cool, slick sheen.
                    if (level.tile(tx + 1, ty) == WATER or level.tile(tx - 1, ty) == WATER
                            or level.tile(tx, ty + 1) == WATER
                            or level.tile(tx, ty - 1) == WATER):
                        color = mix(shade(color, 0.9), zone.water, 0.24)
                # A stair tile is a hole in the floor: the stairwell mesh owns
                # it, so no floor covers the descending steps.
                if tile != STAIRS:
                    if (tile in (FLOOR, DOOR, STATUE, PILLAR, RUBBLE)
                            and self._append_floor_tile(
                                faces, level, tx, ty, zone, tile_key)):
                        pass
                    else:
                        self._append_quad(faces, tx, ty, 0.0, color, tile_key, kind)
                if tile == SLUDGE:
                    variant = (tx * 7 + ty * 13) % len(SLUDGE_GLOSS)
                    self._append_inset_quad(
                        faces, tx, ty, 0.24 + 0.05 * ((tx + ty) % 3), 0.012,
                        SLUDGE_GLOSS[variant], tile_key, kind="sludge_gloss")
                if carpet is not None:
                    self._append_carpet(faces, tx, ty, carpet, tile_key)

                if tile == STATUE:
                    # Solid for movement, open for sight: the carved dwarf is
                    # narrow enough that the room behind stays visible.
                    mesh = build_model("dwarf_statue", zone.wall)
                    self._append_mesh(faces, mesh, tile_key,
                                      (tx + 0.5, ty + 0.5, 0.0), "statue")
                    continue

                if tile == STAIRS:
                    mesh = (way_down.flight(level, tile_key) if level.stairwell is not None
                            else self._stairs_mesh(zone, "down", tile_key))
                    self._append_mesh(faces, mesh, tile_key, (tx + 0.5, ty + 0.5, 0.0),
                                      "stairs", glow=0.1)
                elif tile == DOOR:
                    # Both states are pre-built; the draw loop picks the one
                    # matching ``level.opened_doors`` so opening a door never
                    # needs a geometry rebuild and the frame stays in place.
                    # The whole doorway is turned 90 degrees when the passage
                    # itself runs along X, so the frame sits in the wall gap
                    # and the leaf swings along the wall instead of across it.
                    hinge = self._door_double_hinge(level, tx, ty)
                    if hinge is not None:
                        # Two-tile gate: each tile is one half with only its
                        # outer post, so no frame or column runs down the
                        # middle and the closed leaves meet seamlessly.
                        door = build_model(f"door_double_{hinge}")
                        door_open = build_model(f"door_open_double_{hinge}")
                    elif zone.key in RA.ZONE_REGION and not (
                            self._asset_flags.get("door")
                            or self._asset_flags.get("door_open")):
                        # Regional single leaf; the two-tile gate stays legacy.
                        variant = RA.variant_at(tx, ty)
                        door = RA.door_mesh(zone.key, "closed", variant)
                        door_open = RA.door_mesh(zone.key, "open", variant)
                    else:
                        door = build_model("door")
                        door_open = build_model("door_open")
                    if self._door_sideways(level, tx, ty):
                        door = door.rotated_z(math.pi / 2)
                        door_open = door_open.rotated_z(math.pi / 2)
                    self._append_mesh(faces, door, tile_key,
                                      (tx + 0.5, ty + 0.5, 0.0), "door")
                    self._append_mesh(faces, door_open, tile_key,
                                      (tx + 0.5, ty + 0.5, 0.0), "door_open")
                elif tile == PILLAR:
                    mesh = build_model("pillar", zone.wall)
                    self._append_mesh(faces, mesh, tile_key, (tx + 0.5, ty + 0.5, 0.0),
                                      "pillar")
                elif tile == RUBBLE:
                    from game.render3d.geometry import box
                    mesh = Mesh()
                    mesh.add(box(0.4, 0.3, 0.24, shade(zone.wall, 0.85), z0=0.0),
                             offset=(-0.18, -0.1, 0.0))
                    mesh.add(box(0.28, 0.32, 0.18, shade(zone.wall, 1.0), z0=0.0),
                             offset=(0.2, 0.12, 0.0))
                    mesh.add(box(0.18, 0.18, 0.12, shade(zone.wall, 1.15), z0=0.18),
                             offset=(0.02, -0.02, 0.0))
                    self._append_mesh(faces, mesh, tile_key, (tx + 0.5, ty + 0.5, 0.0),
                                      "rubble")

        torch_model = "torch_small" if getattr(level, "small_torches", False) else "torch"
        for torch_x, torch_y in level.torches:
            tile_key = (int(torch_x // TILE), int(torch_y // TILE))
            if level.tile(*tile_key) == WALL:
                continue
            mesh = build_model(torch_model)
            # Standing on the floor, not floating at chest height.
            self._append_mesh(faces, mesh, tile_key,
                              (torch_x / TILE, torch_y / TILE, 0.0), "torch", glow=0.65)

        # Algae / moss tufts at the water's edge and scattered cave growth.
        # The cap keeps the extra greenery off the frame budget: every tuft is
        # a six-face mesh that is only ever shaded when its tile is nearby.
        # A lush floor (10%) is overgrown; the prison keeps its halls bare.
        lush = bool(getattr(level, "lush", False))
        prison = zone.key == "prison"
        # A lush floor is overgrown in every region, the bare prison included.
        plant_cap = 132 if lush else (36 if prison else 76)
        vine_cap = 36 if lush else (8 if prison else 24)
        fall_cap = 10 if lush else (4 if prison else 6)
        placed = 0
        for ty in range(level.h):
            if placed >= plant_cap:
                break
            for tx in range(level.w):
                if placed >= plant_cap:
                    break
                if (tx * 7 + ty * 13) % 4:
                    continue
                if level.tile(tx, ty) != FLOOR or (tx, ty) in level.carpets:
                    continue
                wet = any(level.tile(tx + ox, ty + oy) == WATER
                          for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                cave = (zone.key in ("caves", "prison", "sewers") or lush) \
                    and (not prison or lush)
                # A lush floor grows denser clumps, so it stays greener than
                # a wet normal sewer even without water tiles beside it.
                growth_step = 2 if lush else 5
                if not wet and not (cave and (tx * 11 + ty * 3) % growth_step == 0):
                    continue
                color = (62, 104, 58) if wet else (84, 92, 56)
                mesh = _vegetation_mesh(shade(color, 0.9 + 0.2 * ((tx + ty) % 3)))
                self._append_mesh(faces, mesh, (tx, ty),
                                  (tx + 0.5, ty + 0.5, 0.0), "plant")
                placed += 1

        # Creeping vines hanging down exposed wall faces (cheap thin boxes).
        vines = 0
        for ty in range(level.h):
            if vines >= vine_cap:
                break
            for tx in range(level.w):
                if vines >= vine_cap:
                    break
                if level.tile(tx, ty) != WALL or (tx * 17 + ty * 11) % 5:
                    continue
                if not self._wall_visible(level, tx, ty):
                    continue
                open_dirs = [(ox, oy) for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                             if level.tile(tx + ox, ty + oy) == FLOOR]
                if not open_dirs:
                    continue
                ox, oy = open_dirs[(tx * 5 + ty * 3) % len(open_dirs)]
                self._append_mesh(faces, _vine_mesh(), (tx, ty),
                                  (tx + 0.5 + ox * 0.47, ty + 0.5 + oy * 0.47, 1.28),
                                  "vine")
                vines += 1

        # Small water trickles running down damp masonry (max seven).  Wet and
        # cave zones get them, dry hell floors do not.
        falls = 0
        damp = zone.key in ("sewers", "prison", "caves") or zone.has_water or lush
        if damp:
            for ty in range(level.h):
                if falls >= fall_cap:
                    break
                for tx in range(level.w):
                    if falls >= fall_cap:
                        break
                    if level.tile(tx, ty) != WALL or (tx * 5 + ty * 3) % 9:
                        continue
                    if not self._wall_visible(level, tx, ty):
                        continue
                    floor_dirs = [(ox, oy) for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                                  if level.tile(tx + ox, ty + oy) == FLOOR]
                    if not floor_dirs:
                        continue
                    ox, oy = floor_dirs[(tx + ty * 3) % len(floor_dirs)]
                    self._append_mesh(faces, _waterfall_mesh(), (tx, ty),
                                      (tx + 0.5 + ox * 0.46, ty + 0.5 + oy * 0.46, 0.0),
                                      "waterfall", glow=0.12)
                    falls += 1

        # Region identity: ore veins and mushrooms in the caves, runes in the
        # dwarven city, ember cracks in hell, grates in the prison.
        self._append_region_decor(faces, level, zone)

        # Character-high vegetation: regional tall grass, low trampled clumps
        # after the hero walks through and regional ash once burned away.
        for veg in getattr(level, "vegetation", ()):
            if level.tile(veg.tx, veg.ty) != FLOOR or (veg.tx, veg.ty) in level.carpets:
                continue
            self._append_vegetation(faces, veg, zone)
        for tile, key in _plants_of(level):
            self._append_plant(faces, tile, key)
        for tile, ember in getattr(level, "burned_decor", {}).items():
            if ember:
                self._append_embers(faces, tile)

        # Prison dressing: shackled skeletons hang upside down under the
        # ceiling (the mesh is built downwards from its anchor).  The anchor is
        # pushed 0.42 tiles towards the open floor, so the chain and the skull
        # sit on the wall face the hero can actually see instead of inside the
        # masonry, and the top ring meets the ceiling exactly.
        for tx, ty in getattr(level, "hanging_skeletons", ()):
            if level.tile(tx, ty) != WALL:
                continue
            ox = oy = 0.0
            for nx, ny in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                if level.tile(tx + nx, ty + ny) in (FLOOR, DOOR, WATER):
                    ox, oy = nx * 0.42, ny * 0.42
                    break
            # Ceiling plate sits exactly under the 1.368-high wall top.
            self._append_mesh(faces, build_model("hanging_skeleton"), (tx, ty),
                              (tx + 0.5 + ox, ty + 0.5 + oy, 1.31),
                              "skeleton_hang")

        # The small well (2% healing, 2% wisdom per floor) stands in the middle of its room.
        well = getattr(level, "well", None)
        if well is not None:
            self._append_well(faces, level)

        # While the boss lives neither staircase exists on a boss floor: the
        # way up vanishes when the fight starts and both reappear, with a burst
        # from the engine, the moment the boss dies.
        if not level.boss_alive() and not getattr(level, "dojo_no_stairs", False):
            # The up-stairs model is placed separately because the spawn tile
            # is walkable floor, not a STAIRS tile.
            up_x, up_y = level.stairs_up
            up_key = (int(up_x // TILE), int(up_y // TILE))
            self._append_mesh(faces, self._stairs_mesh(zone, "up", up_key), up_key,
                              (up_x / TILE, up_y / TILE, 0.0), "stairs_up", glow=0.2)
            down_x, down_y = level.stairs
            down_key = (int(down_x // TILE), int(down_y // TILE))
            if down_key != up_key and level.stairwell is None:
                self._append_mesh(faces, self._stairs_mesh(zone, "down", down_key),
                                  down_key, (down_x / TILE, down_y / TILE, 0.0),
                                  "stairs_down", glow=0.15)
        self._append_arena_decor(faces, level)
        return faces

    @staticmethod
    def _shop_floor_color(level, zone, tx: int, ty: int, color) -> tuple[int, int, int]:
        """A shop floor always wears its own biome's stone."""
        style = level.shop_style or zone.key
        if style == "dwarven":
            # Gold-inlaid checkerboard of the dwarven city.
            if (tx + ty) % 2:
                return mix(shade(color, 1.18), (198, 160, 82), 0.28)
            return shade(color, 1.10)
        if style == "caves":
            # Rough mine slabs of uneven tone.
            return shade(color, 1.10 if (tx * 3 + ty) % 4 else 0.88)
        if style == "prison":
            # Cold, dressed catacomb flagstones.
            return mix(color, (58, 60, 72), 0.24) if (tx + ty) % 2 else shade(color, 1.06)
        if style == "hell":
            return mix(color, (188, 74, 34), 0.16)
        return color

    def _append_arena_decor(self, faces, level) -> None:
        """Draw the boss-hall props: throne, skull columns, dais steps.

        DM-300's four corner crystals are real blue Crystal entities (drawn
        through the dynamic entity pass); the old sand-coloured static pylon
        meshes and socket colliders are gone.
        """
        from game.render3d.geometry import box
        # DM-300 reference arena: fixed vents + gate, seeded wires.
        for tx, ty in getattr(level, "vents", ()) or ():
            if level.tile(tx, ty) == FLOOR:
                self._append_mesh(faces, _dm300_prop_mesh("vent"), (tx, ty),
                                  (tx + 0.5, ty + 0.5, 0.0), "vent", glow=0.08)
        for tx, ty in getattr(level, "exposed_wires", ()) or ():
            if level.tile(tx, ty) == FLOOR:
                self._append_mesh(faces, _dm300_prop_mesh("wire"), (tx, ty),
                                  (tx + 0.5, ty + 0.5, 0.0), "wire", glow=0.10)
        # The sealing gates and the unlocked boss carpet are drawn per frame
        # in _add_gates so the sinking cutscene never rebuilds static tiles.
        if level.throne is not None:
            tx, ty = level.throne
            self._append_mesh(faces, build_model("throne"), (tx, ty),
                              (tx + 0.5, ty + 0.5, 0.0), "throne", glow=0.28)
        for tx, ty in level.skull_pillars:
            self._append_mesh(faces, build_model("skull_pillar"), (tx, ty),
                              (tx + 0.5, ty + 0.5, 0.0), "skull_pillar", glow=0.12)
        for tx, ty, step in level.dais:
            mesh = Mesh()
            # A step must be tall enough to read from the game camera: the old
            # 7 cm ledges looked like flat floor with a black outline.
            mesh.add(box(1.0, 1.0, 0.10 + 0.09 * step,
                         shade(level.zone.floor, 1.22)))
            self._append_mesh(faces, mesh, (tx, ty),
                              (tx + 0.5, ty + 0.5, 0.0), "dais")
        # Altar-room shrines: a carved pedestal with a cold, violet glow.  The
        # pedestal stands on the top step, not sunk into it.
        for tx, ty in getattr(level, "altars", ()):
            self._append_mesh(faces, build_model("pedestal"), (tx, ty),
                              (tx + 0.5, ty + 0.5, 0.28), "altar",
                              glow=0.42)
        place_boss_room_decor(self, faces, level)
        place_sewer_barrels(self, faces, level)
        place_region_decors(self, faces, level)
        place_regional_signs(self, faces, level)

    def _append_chasm_tile(self, faces, level, tx: int, ty: int, zone, tile_key) -> None:
        """A real hole in the floor: a full-tile black mouth, no rim or frame."""
        x0, y0, x1, y1 = tx, ty, tx + 1, ty + 1
        depth = -0.02
        void = ((x0, y0, depth), (x1, y0, depth),
                (x1, y1, depth), (x0, y1, depth))
        normal, center = _normal_and_center(void)
        faces.append(StaticFace(void, (10, 9, 13), normal, center, tile_key,
                                "chasm", two_sided=True))

    def _append_region_decor(self, faces, level, zone) -> None:
        """Per-region 3D identity (caves, dwarven city, hell, prison)."""
        key = zone.key
        if key not in ("caves", "dwarven", "hell", "prison"):
            return
        open_dirs = ((1, 0), (-1, 0), (0, 1), (0, -1))

        def face_dir(tx, ty):
            for ox, oy in open_dirs:
                if level.tile(tx + ox, ty + oy) in (FLOOR, DOOR, WATER, CHASM):
                    return ox, oy
            return None

        if key == "caves":
            # Gold ore scattered unevenly through the rock faces.  Every vein
            # is tilted by a real 45-70 degree angle (a deterministic seed per
            # tile), so they read as protruding nuggets instead of a flat
            # wallpaper pattern.
            placed = 0
            for ty in range(1, level.h - 1):
                if placed >= 30:
                    break
                for tx in range(1, level.w - 1):
                    if placed >= 30:
                        break
                    if level.tile(tx, ty) != WALL or (tx * 7 + ty * 13) % 7:
                        continue
                    direction = face_dir(tx, ty)
                    if direction is None or not self._wall_visible(level, tx, ty):
                        continue
                    ox, oy = direction
                    mesh = _ore_vein_mesh((216, 172, 68))
                    tilt = math.radians(45.0 + ((tx * 29 + ty * 17) % 26))
                    mesh = mesh.rotated_z(tilt + (math.pi / 2 if ox else 0.0))
                    protrusion = 0.40 + 0.05 * ((tx * 3 + ty * 5) % 4)
                    self._append_mesh(faces, mesh, (tx, ty),
                                      (tx + 0.5 + ox * protrusion,
                                       ty + 0.5 + oy * protrusion,
                                       0.16 + ((tx * 3 + ty) % 3) * 0.20),
                                      "ore", glow=0.14)
                    placed += 1
            # Green cave mushrooms grow in corner clusters: 3-10 per block,
            # varied sizes, never a bishop-like diagonal file.  The generator
            # stores each block so dense (8+) clumps can hide the hero.
            for tx, ty, count in getattr(level, "mushroom_blocks", ()):
                if level.tile(tx, ty) != FLOOR:
                    continue
                pattern = ((-0.24, -0.20), (0.20, -0.25), (-0.25, 0.18),
                           (0.24, 0.20), (0.0, -0.02), (-0.10, 0.30),
                           (0.30, -0.04), (0.02, 0.26), (-0.32, 0.0),
                           (0.12, 0.08))
                for index in range(min(10, max(1, count))):
                    ox, oy = pattern[index]
                    size = 0.62 + 0.12 * ((index * 7 + tx) % 4)
                    # One detailed cap per cluster; the rest are silhouettes.
                    base = _mushroom_mesh(True) if index == 0 else _mushroom_silhouette()
                    mesh = base.scaled(size)
                    # Only the detailed first cap is a closed mesh; the rest are
                    # two crossed silhouettes that stay visible from both sides.
                    self._append_mesh(faces, mesh, (tx, ty),
                                      (tx + 0.5 + ox, ty + 0.5 + oy, 0.0),
                                      "mushroom", glow=0.10,
                                      two_sided=index > 0)
            # Stalactites hanging from the ceiling edge.
            placed = 0
            for ty in range(1, level.h - 1):
                if placed >= 22:
                    break
                for tx in range(1, level.w - 1):
                    if placed >= 22:
                        break
                    if level.tile(tx, ty) != WALL or (tx * 5 + ty * 3) % 5:
                        continue
                    direction = face_dir(tx, ty)
                    if direction is None:
                        continue
                    ox, oy = direction
                    self._append_mesh(faces, _stalactite_mesh(), (tx, ty),
                                      (tx + 0.5 + ox * 0.30, ty + 0.5 + oy * 0.30,
                                       1.34), "stalactite")
                    placed += 1
        elif key == "dwarven":
            # Carved gold bands with runes on the dressed stone.
            placed = 0
            for ty in range(1, level.h - 1):
                if placed >= 28:
                    break
                for tx in range(1, level.w - 1):
                    if placed >= 28:
                        break
                    if level.tile(tx, ty) != WALL or (tx * 3 + ty * 7) % 6:
                        continue
                    direction = face_dir(tx, ty)
                    if direction is None:
                        continue
                    ox, oy = direction
                    mesh = _rune_strip_mesh()
                    if ox:
                        mesh = mesh.rotated_z(math.pi / 2)
                    self._append_mesh(faces, mesh, (tx, ty),
                                      (tx + 0.5 + ox * 0.47, ty + 0.5 + oy * 0.47,
                                       0.44), "rune", glow=0.16)
                    placed += 1
            # Library shelves: animated pilot geometry with the original part
            # IDs so saved shelf overrides still apply.
            for shelf in getattr(level, "bookshelves", ()):
                self._append_bookshelf(faces, shelf)
            # Deliberately broken masonry: dark, varied chips in the wall face.
            for tx, ty, variant in getattr(level, "broken_walls", ()):
                direction = face_dir(tx, ty)
                if direction is None:
                    continue
                ox, oy = direction
                from game.render3d.geometry import box
                seed = (tx * 37 + ty * 61) % 7
                mesh = Mesh()
                if variant in ("gap", "missing"):
                    mesh.add(box(0.26, 0.05, 0.34 + 0.08 * seed,
                                 (24, 22, 20), z0=0.30),
                             offset=(-0.12 + 0.04 * seed, 0.0, 0.0))
                    mesh.add(box(0.16, 0.04, 0.18, (42, 38, 32), z0=0.62),
                             offset=(0.18, 0.0, 0.0))
                elif variant == "crack":
                    mesh.add(box(0.035, 0.035, 0.62, (30, 28, 24), z0=0.18)
                             .rotated_z(-0.16), offset=(-0.06, 0.0, 0.0))
                    mesh.add(box(0.030, 0.030, 0.34, (38, 34, 28), z0=0.20)
                             .rotated_z(0.32), offset=(0.10, 0.0, 0.0))
                else:
                    for index in range(3):
                        mesh.add(box(0.10 + 0.03 * index, 0.045, 0.10,
                                     (36, 32, 26), z0=0.26 + index * 0.22),
                                 offset=(-0.16 + index * 0.15, 0.0, 0.0))
                if ox:
                    mesh = mesh.rotated_z(math.pi / 2)
                self._append_mesh(faces, mesh, (tx, ty),
                                  (tx + 0.5 + ox * 0.47,
                                   ty + 0.5 + oy * 0.47, 0.0), "broken")
        elif key == "hell":
            # Corrupted floor: glowing ember cracks between the flagstones.
            from game.render3d.geometry import box
            placed = 0
            for ty in range(1, level.h - 1):
                if placed >= 32:
                    break
                for tx in range(1, level.w - 1):
                    if placed >= 32:
                        break
                    if level.tile(tx, ty) != FLOOR or (tx * 13 + ty * 7) % 6:
                        continue
                    mesh = Mesh()
                    mesh.add(box(0.52, 0.05, 0.014, (148, 40, 30), z0=0.0)
                             .rotated_z(0.5 + ((tx + ty) % 3) * 0.3))
                    mesh.add(box(0.22, 0.04, 0.012, (226, 92, 44), z0=0.0),
                             offset=(0.16, -0.10, 0.0))
                    self._append_mesh(faces, mesh, (tx, ty),
                                      (tx + 0.5, ty + 0.5, 0.018), "ember",
                                      glow=0.24)
                    placed += 1
        elif key == "prison":
            # Iron grates over a few cell windows.
            from game.render3d.geometry import box
            placed = 0
            for ty in range(1, level.h - 1):
                if placed >= 24:
                    break
                for tx in range(1, level.w - 1):
                    if placed >= 24:
                        break
                    if level.tile(tx, ty) != WALL or (tx * 9 + ty * 5) % 8:
                        continue
                    direction = face_dir(tx, ty)
                    if direction is None:
                        continue
                    ox, oy = direction
                    mesh = Mesh()
                    for index in range(3):
                        mesh.add(box(0.035, 0.035, 0.62, (88, 86, 84), z0=0.0),
                                 offset=(-0.17 + index * 0.17, 0.0, 0.60))
                    mesh.add(box(0.58, 0.045, 0.045, (76, 74, 72), z0=0.0),
                             offset=(0.0, 0.0, 0.94))
                    if ox:
                        mesh = mesh.rotated_z(math.pi / 2)
                    self._append_mesh(faces, mesh, (tx, ty),
                                      (tx + 0.5 + ox * 0.47, ty + 0.5 + oy * 0.47,
                                       0.28), "grate")
                    placed += 1

    @staticmethod
    def _wall_visible(level, tx: int, ty: int) -> bool:
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if level.tile(tx + ox, ty + oy) != WALL:
                return True
        return False

    @staticmethod
    def _solid_tile(level, tx: int, ty: int) -> bool:
        return level.tile(tx, ty) in (WALL, PILLAR, RUBBLE)

    def _append_wall_tile(self, faces, level, tx: int, ty: int, zone, tile_key) -> None:
        """Build one wall tile from *exposed* faces only.

        A classic closed box mesh needs 30 faces per tile, most of them hidden
        inside neighbouring masonry.  Emitting only the four sides that face an
        open tile (and one top cap) cuts the static face count by ~75% while
        keeping the three masonry courses and their tonality.
        """
        if zone.key in RA.ZONE_REGION:
            mask = 0
            if not self._solid_tile(level, tx, ty - 1):
                mask |= RA.SIDE_NORTH
            if not self._solid_tile(level, tx, ty + 1):
                mask |= RA.SIDE_SOUTH
            if not self._solid_tile(level, tx - 1, ty):
                mask |= RA.SIDE_WEST
            if not self._solid_tile(level, tx + 1, ty):
                mask |= RA.SIDE_EAST
            if not mask:
                return
            mesh = RA.wall_mesh(zone.key, RA.variant_at(tx, ty), mask)
            self._append_mesh(faces, mesh, tile_key,
                              (tx + 0.5, ty + 0.5, 0.0), "wall")
            return
        base = shade(zone.wall, (0.94, 1.0, 0.90)[(tx * 7 + ty * 11) % 3])
        x0, y0, x1, y1 = tx, ty, tx + 1, ty + 1
        sides = []
        if not self._solid_tile(level, tx, ty - 1):
            sides.append(((x0, y0, 0.0), (x1, y0, 0.0), (0.0, -1.0, 0.0)))
        if not self._solid_tile(level, tx, ty + 1):
            sides.append(((x1, y1, 0.0), (x0, y1, 0.0), (0.0, 1.0, 0.0)))
        if not self._solid_tile(level, tx - 1, ty):
            sides.append(((x0, y1, 0.0), (x0, y0, 0.0), (-1.0, 0.0, 0.0)))
        if not self._solid_tile(level, tx + 1, ty):
            sides.append(((x1, y0, 0.0), (x1, y1, 0.0), (1.0, 0.0, 0.0)))
        if not sides:
            return
        for corner_a, corner_b, normal in sides:
            for z0, height, tint in WALL_COURSES:
                verts = (corner_a, corner_b,
                         (corner_b[0], corner_b[1], z0 + height),
                         (corner_a[0], corner_a[1], z0 + height))
                faces.append(StaticFace(verts, shade(base, tint), normal,
                                        ((verts[0][0] + verts[1][0]) * 0.5,
                                         (verts[0][1] + verts[1][1]) * 0.5,
                                         z0 + height * 0.5),
                                        tile_key, "wall", 0.0))
        top = ((x0, y0, WALL_TOP), (x1, y0, WALL_TOP),
               (x1, y1, WALL_TOP), (x0, y1, WALL_TOP))
        faces.append(StaticFace(top, shade(base, 0.76), (0.0, 0.0, 1.0),
                                (tx + 0.5, ty + 0.5, WALL_TOP),
                                tile_key, "wall", 0.0))

    def _append_quad(self, faces, tx, ty, z, color, tile_key, kind, glow=0.0) -> None:
        verts = ((tx, ty, z), (tx + 1, ty, z), (tx + 1, ty + 1, z), (tx, ty + 1, z))
        normal, center = _normal_and_center(verts)
        faces.append(StaticFace(verts, color, normal, center, tile_key, kind,
                                glow, two_sided=True))

    def _append_inset_quad(self, faces, tx, ty, inset, z, color, tile_key,
                           kind="carpet", glow=0.0) -> None:
        verts = ((tx + inset, ty + inset, z),
                 (tx + 1 - inset, ty + inset, z),
                 (tx + 1 - inset, ty + 1 - inset, z),
                 (tx + inset, ty + 1 - inset, z))
        normal, center = _normal_and_center(verts)
        faces.append(StaticFace(verts, color, normal, center, tile_key, kind,
                                glow, two_sided=True))

    def _append_carpet(self, faces, tx, ty, variant, tile_key) -> None:
        """Deep burgundy carpet with a gold border, laid over the flagstones.

        Two stacked quads make the border: a full gold tile under a slightly
        smaller red field.  A third, tiny gold motif breaks up the middle of
        the richer ``hall`` carpets so they read as woven, not painted.
        """
        field = (96, 30, 34) if variant == "hall" else (84, 26, 30)
        gold = (178, 140, 72)
        # Two quads: gold border under a red field.  Keeping the carpet to two
        # faces per tile matters, because an ornate hall covers a hundred tiles
        # and every one of them is close enough to draw at the entrance.
        self._append_quad(faces, tx, ty, 0.012, gold, tile_key, "carpet")
        self._append_inset_quad(faces, tx, ty, 0.060, 0.018, field,
                                tile_key, "carpet")
        if variant == "hall":
            self._append_inset_quad(faces, tx, ty, 0.30, 0.022,
                                    (120, 42, 44), tile_key, "carpet")
        else:
            # A narrow gold thread down the centre of the runner.
            verts = ((tx + 0.46, ty + 0.08, 0.022),
                     (tx + 0.54, ty + 0.08, 0.022),
                     (tx + 0.54, ty + 0.92, 0.022),
                     (tx + 0.46, ty + 0.92, 0.022))
            normal, center = _normal_and_center(verts)
            faces.append(StaticFace(verts, gold, normal, center, tile_key,
                                    "carpet", two_sided=True))

    @classmethod
    def _door_double_hinge(cls, level, tx: int, ty: int) -> str | None:
        """Return 'left'/'right' for a two-tile gate's leaf, else None.

        The hinge sits on the outer jamb: the leaf whose partner is on its
        local +X side uses the left-hinged model (and vice versa).  The local
        axis is the doorway's own before the 90-degree turn is applied.
        """
        sideways = cls._door_sideways(level, tx, ty)
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if level.tile(tx + ox, ty + oy) != DOOR:
                continue
            local = oy if sideways else ox
            return "left" if local > 0 else "right"
        return None

    @staticmethod
    def _door_sideways(level, tx: int, ty: int) -> bool:
        """True when the doorway runs along X and the whole frame must turn.

        The orientation follows the passage the door fills: a door between
        walls above and below spans Y, so the default mesh (posts at +-X) must
        be turned 90 degrees.  A door with walls on its left and right fills a
        vertical passage and keeps the default orientation.

        A two-leaf gate has a partner leaf on one side instead of masonry, so
        the pair's axis decides: leaves stacked along Y span Y (rotated),
        leaves side by side along X stay in the default pose.
        """
        solid = (WALL, PILLAR, RUBBLE)

        # The partner leaf decides first: a gate's two halves must always be
        # turned the same way, whatever masonry happens to sit beside one of
        # them.  Leaves stacked along Y span Y (rotated); leaves side by side
        # along X keep the default pose.
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if level.tile(tx + ox, ty + oy) == DOOR:
                return oy != 0

        def passage(nx, ny):
            return level.tile(nx, ny) not in solid

        along_x = passage(tx - 1, ty) or passage(tx + 1, ty)
        along_y = passage(tx, ty - 1) or passage(tx, ty + 1)
        # A passage running along X means the frame spans Y and must turn.  A
        # corner (open or walled on both axes) has no passage to follow, so the
        # default pose is the safe pick.
        return along_x and not along_y

    def _append_mesh(self, faces, mesh: Mesh, tile_key, offset, kind: str,
                     glow: float = 0.0, two_sided: bool = False) -> None:
        ox, oy, oz = offset
        world = [(vx + ox, vy + oy, vz + oz) for vx, vy, vz in mesh.vertices]
        for face in mesh.faces:
            verts = tuple(world[index] for index in face.indices)
            if len(verts) < 3:
                continue
            normal, center = _normal_and_center(verts)
            faces.append(StaticFace(verts, face.color, normal, center, tile_key,
                                    kind, max(glow, face.glow), two_sided))

    # ------------------------------------------------------------------
    # Lighting
    # ------------------------------------------------------------------
    def _lights(self, level, engine, player, flicker: bool = True,
                anchor=None, static_only: bool = False) -> list[Light]:
        if anchor is not None:
            px_t, py_t = anchor
        else:
            px_t, py_t = player.x / TILE, player.y / TILE
        lights = [Light(px_t, py_t, 1.15, 1.15, 10.5,
                        (255, 216, 168))]
        # A pulled-back camera shows whole halls at once: dozens of overlapping
        # torch halos would drown the map in glow, so torch light fades out with
        # the zoom.  zoom_ratio 0..1 is the camera's 1.55..23 tile orbit, so the
        # 0.45..0.70 band starts at ~11 tiles (just past the default 9.5) and
        # ends at ~17 tiles, where whole halls are visible.  The tiny flame dot
        # stays, it is the torch itself rather than the light it casts.
        zoom = self.camera.zoom_ratio
        torch_glow = min(1.0, max(0.0, (0.70 - zoom) / 0.25))
        # The light sits on the flame cone centre of the torch mesh, so the
        # baked shading and the halo can never drift from the torch art.
        flame_z = torch_flame_z(getattr(level, "small_torches", False))
        torch_lights: list[Light] = []
        for torch_x, torch_y in (level.torches if torch_glow > 0 else ()):
            tx, ty = torch_x / TILE, torch_y / TILE
            tile = (int(torch_x // TILE), int(torch_y // TILE))
            # Fog of war: torches in unexplored rooms must not light anything.
            if tile not in level.explored:
                continue
            if abs(tx - px_t) > 20 or abs(ty - py_t) > 20:
                continue
            if flicker:
                flame = 0.9 + 0.1 * math.sin(self.time * 9.0 + torch_x)
            else:
                # Stable torch intensity for the baked static scene: dynamic
                # objects keep the flame shimmer without rebaking every frame.
                flame = 0.9
            torch_lights.append(Light(tx, ty, flame_z, 0.95 * flame * torch_glow,
                                      6.0, (255, 176, 96)))
        # Only the closest torches contribute: distant ones are invisible under
        # the fog anyway and every extra light costs per-face shading.
        if len(torch_lights) > 6:
            torch_lights.sort(key=lambda light: (light.x - px_t) ** 2 +
                              (light.y - py_t) ** 2)
            del torch_lights[6:]
        lights.extend(torch_lights)
        if level.floor >= amulet.HALL:          # the candles around the amulet
            tx, ty = amulet_hall.AMULET_TILE
            lights.append(Light(tx + 0.5, ty + 0.5, 2.6, 0.7, 7.0, (170, 255, 176)))
        if not static_only:
            # Moving lights only shade dynamic objects; putting a moving boss
            # or projectile into the static light rig rebaked the whole scene
            # every frame and dropped the boss fight to ~45 FPS.
            for projectile in engine.projectiles:
                lights.append(Light(projectile.x / TILE, projectile.y / TILE, 0.65,
                                    0.65, 2.8, projectile.color))
            boss = getattr(level, "boss", None)
            if boss is not None and getattr(boss, "alive", False) and \
                    (int(boss.x // TILE), int(boss.y // TILE)) in level.explored:
                lights.append(Light(boss.x / TILE, boss.y / TILE, 1.4, 0.9, 8.0,
                                    getattr(boss, "color", (220, 130, 220))))
            for fist in fist_fx.fists_of(level):
                if fist.kind in fist_fx.GLOW:
                    glow, power, reach = fist_fx.GLOW[fist.kind]
                    lights.append(Light(fist.x / TILE, fist.y / TILE, 1.0, power, reach, glow))
        # Burning shelves and grass cast a small, warm local light.
        fire_lights: list[Light] = []
        for shelf in getattr(level, "bookshelves", ()):
            if shelf.burning <= 0 or (shelf.tx, shelf.ty) not in level.explored:
                continue
            wx, wy = shelf.world
            fire_lights.append(Light(wx / TILE, wy / TILE, 1.0, 0.80, 4.2,
                                     (255, 142, 62)))
        for veg in getattr(level, "vegetation", ()):
            if veg.burning <= 0 or (veg.tx, veg.ty) not in level.explored:
                continue
            fire_lights.append(Light(veg.tx + 0.5, veg.ty + 0.5, 0.6, 0.55, 3.0,
                                     (244, 126, 52)))
        if len(fire_lights) > 4:
            fire_lights.sort(key=lambda light: (light.x - px_t) ** 2 +
                             (light.y - py_t) ** 2)
            del fire_lights[4:]
        lights.extend(fire_lights)
        return lights

    def _shade_dynamic(self, owner, index: int, base: Color, normal, center,
                       lights: list[Light], fog: Color, visible: bool,
                       glow: float, depth: float) -> Color:
        """Shading cache for moving props/creatures (refreshed at 10 Hz)."""
        key = (id(owner), index)
        cached = self._dyn_shade.get(key)
        if cached is not None and cached[0] == self._stamp and cached[1] == visible:
            return cached[2]
        color = self._shade(base, normal, center, lights, fog, visible, glow, depth)
        if len(self._dyn_shade) > 8000:
            self._dyn_shade.clear()
        self._dyn_shade[key] = (self._stamp, visible, color)
        return color

    def _shade_lit(self, base: Color, normal, center, lights: list[Light],
                   visible: bool, glow: float) -> Color:
        """Lighting and visibility colour without the depth-based fog."""
        nx, ny, nz = normal
        brightness = 0.34 + 0.18 * abs(nz)
        key = nx * KEY_DIR[0] + ny * KEY_DIR[1] + nz * KEY_DIR[2]
        if key > 0.0:
            brightness += key * 0.24
        cx, cy, cz = center
        sqrt = math.sqrt
        for light in lights:
            dx = light.x - cx
            dy = light.y - cy
            dz = light.z - cz
            d2 = dx * dx + dy * dy + dz * dz
            radius = light.radius
            # Squared-distance reject before the (costly) square root: most
            # torches are out of range for any given face.
            if d2 >= radius * radius or d2 <= 1e-6:
                continue
            distance = sqrt(d2)
            atten = (1.0 - distance / radius) ** 2 * light.intensity
            dot = (nx * dx + ny * dy + nz * dz) / distance
            if dot > 0.0:
                brightness += atten * (0.35 + 0.75 * dot)
            else:
                brightness += atten * 0.35
        brightness = min(2.1, brightness + glow * 0.55)
        if getattr(self, "_frame_cutscene_override", False):
            brightness = max(brightness, 0.82)
        if not visible:
            brightness = max(brightness, MEMORY_LIGHT)
        r = min(255, int(base[0] * brightness * 1.02))
        g = min(255, int(base[1] * brightness * 0.99))
        b = min(255, int(base[2] * brightness * 0.92))
        if not visible:
            r, g, b = (int(value * (1.0 - DARKNESS)) for value in (r, g, b))
        return (r, g, b)

    def _apply_fog(self, color: Color, depth: float, fog: Color) -> Color:
        if getattr(self, "_frame_cutscene_override", False):
            return color
        fog_amount = (depth - _FOG_START) / _FOG_SPAN
        if fog_amount > _FOG_MAX:
            fog_amount = _FOG_MAX
        elif fog_amount < 0.0:
            fog_amount = 0.0
        if fog_amount > _FOG_MIN_AMOUNT:
            r, g, b = color
            fr, fg, fb = fog
            r = int(r + (fr - r) * fog_amount)
            g = int(g + (fg - g) * fog_amount)
            b = int(b + (fb - b) * fog_amount)
            return (r, g, b)
        return color

    def _shade(self, base: Color, normal, center, lights: list[Light], fog: Color,
               visible: bool, glow: float, depth: float) -> Color:
        return self._apply_fog(
            self._shade_lit(base, normal, center, lights, visible, glow),
            depth, fog)

    # ------------------------------------------------------------------
    # Dynamic scene parts
    # ------------------------------------------------------------------
    def _ground_color(self, tile) -> Color | None:
        """Mean colour of a tile's ground (stone, water, carpet, slime...)."""
        if self._ground_colors_version != self._static_version:
            self._ground_colors_version = self._static_version
            self._ground_colors = {}
        if tile not in self._ground_colors:
            total, size = [0.0, 0.0, 0.0], 0.0
            for face in self._static_faces_by_tile.get(tile, ()):
                if not is_ground_face(face.normal, face.center):
                    continue
                xs = [vert[0] for vert in face.verts]
                ys = [vert[1] for vert in face.verts]
                area = (max(xs) - min(xs)) * (max(ys) - min(ys))
                size += area
                for channel in range(3):
                    total[channel] += face.color[channel] * area
            self._ground_colors[tile] = (
                tuple(int(value / size) for value in total) if size else None)
        return self._ground_colors[tile]

    @staticmethod
    def _clip_to_tile(verts, tx, ty) -> list:
        """The part of a flat convex outline that lies on one tile."""
        for axis, limit, sign in ((0, tx, 1), (0, tx + 1, -1),
                                  (1, ty, 1), (1, ty + 1, -1)):
            out = []
            for index, point in enumerate(verts):
                previous = verts[index - 1]
                a = (previous[axis] - limit) * sign
                b = (point[axis] - limit) * sign
                if (a < 0.0) != (b < 0.0):
                    t = a / (a - b)
                    out.append(tuple(p + (q - p) * t
                                     for p, q in zip(previous, point)))
                if b >= 0.0:
                    out.append(point)
            verts = out
            if len(verts) < 3:
                return []
        return verts

    def _add_shadows(self, faces, level, player, lights=(), fog=(0, 0, 0)) -> None:
        """Ground shadows: a darker patch of whatever each tile is made of."""
        visible = level.visible
        shadowed = sorted((e for e in level.entities if e.alive and
                           (int(e.x // TILE), int(e.y // TILE)) in visible),
                          key=lambda e: (e.x - player.x) ** 2 + (e.y - player.y) ** 2)[:8]
        for entity in shadowed:
            start = len(faces)
            if not entity.alive:
                continue
            tile = (int(entity.x // TILE), int(entity.y // TILE))
            # Nothing in an unseen room may cast a shadow through the fog.
            if tile not in visible:
                continue
            if abs(entity.x / TILE - player.x / TILE) > 17 or \
                    abs(entity.y / TILE - player.y / TILE) > 17:
                continue
            radius = max(0.28, entity.radius / TILE * 1.05)
            offset = (0.34, 0.42)
            cx = entity.x / TILE + offset[0]
            cy = entity.y / TILE + offset[1]
            verts = []
            for index in range(10):
                angle = math.tau * index / 10
                verts.append((cx + math.cos(angle) * radius,
                              cy + math.sin(angle) * radius * 0.62,
                              0.018))
            xs = [vert[0] for vert in verts]
            ys = [vert[1] for vert in verts]
            for ty in range(int(min(ys)), int(max(ys)) + 1):
                for tx in range(int(min(xs)), int(max(xs)) + 1):
                    # No shadow in the fog, on a wall or over a chasm.
                    if (tx, ty) not in visible or level.is_solid_tile(tx, ty) \
                            or level.tile(tx, ty) in (CHASM, STAIRS):
                        continue
                    base = self._ground_color((tx, ty))
                    part = self._clip_to_tile(verts, tx, ty) if base else ()
                    projected = self.camera.project_face(part) if part else None
                    if projected is None:
                        continue
                    points, depth = projected
                    color = self._shade(base, (0.0, 0.0, 1.0),
                                        (tx + 0.5, ty + 0.5, 0.0), lights, fog,
                                        True, 0.0, depth)
                    faces.append((depth + SHADOW_RANK, points, shade(color, 0.45)))
            if len(faces) > start:
                self._frame_groups.append((start, len(faces)))

    def _add_entities(self, faces, level, engine, player, lights, fog, hover) -> None:
        anchor_x, anchor_y = ((self.camera.target[0], self.camera.target[1])
                              if self.spectator
                              else (player.x / TILE, player.y / TILE))
        batch: dict[bool, list] = {True: [], False: []}     # in sight, remembered
        for entity in level.entities:
            if not entity.alive or entity is player \
                    or getattr(entity, "concealed", False):
                continue
            # Active room: every enemy in it is full detail.  Discovered
            # areas outside the room or behind shadows: low-res coarse LOD
            # with a muted tint.  Unexplored: not rendered (pure black).
            tile = (int(entity.x // TILE), int(entity.y // TILE))
            active = self._tile_is_active(tile)
            if not active and not self._tile_is_discovered(level, tile):
                continue
            if abs(entity.x / TILE - anchor_x) > 18 or \
                    abs(entity.y / TILE - anchor_y) > 18:
                continue
            self._append_entity(faces, entity, level, lights, fog,
                                active=active, batch=batch[bool(active)])
        # All creatures go through the numbers together, and a plain hero too.
        self._hero_batch = batch[True] if self._card_frame else None
        single: list = []
        self._append_entity(single, player, level, lights, fog, active=True)
        self._hero_batch = None
        pieces = batch[True] + batch[False]
        if pieces:
            start = len(faces)
            sizes = [len(piece[3]) for piece in pieces]
            painted = self._add_solid(
                faces, *_join_pieces(pieces), lights, fog,
                np.arange(sum(sizes)) < sum(sizes[:len(batch[True])]))
            self._note_groups(start, painted, sizes)
        start = len(faces)
        faces.extend(single)
        if len(faces) > start:
            self._frame_groups.append((start, len(faces)))
        start = len(faces)
        ability_fx.add_faces(self, level, self._engine, faces)
        boss_fx.add_faces(self, faces, level, lights, fog)
        way_down.add_gates(self, faces, level, lights, fog)
        if level.bolts:
            surprise_fx.add_bolts(self, faces, level, lights, fog)
        if len(faces) > start:
            self._frame_groups.append((start, len(faces)))

    @staticmethod
    def _entity_surface_y(level, entity) -> float:
        """Top of the tile surface beneath an entity (floor or water sheet)."""
        from game.core.world import WATER
        if level is not None:
            tile = (int(entity.x // TILE), int(entity.y // TILE))
            if level.stairwell is not None and level.tile(*tile) == STAIRS:
                return stairwell.height_at(level, entity.x, entity.y)
            if level.tile(*tile) == WATER:
                return float(getattr(level, "water_surface_y", 0.0))
        return float(getattr(level, "floor_surface_y", 0.0)) if level is not None else 0.0

    def _light_arrays(self, lights) -> tuple:
        """This frame's lights as columns (one light per row)."""
        if self._light_rows is None or self._light_rows[0] is not lights \
                or self._light_rows[1] != len(lights):
            rows = np.array([(light.x, light.y, light.z, light.intensity, light.radius)
                             for light in lights], dtype=np.float64).reshape(-1, 5)
            self._light_rows = (lights, len(lights), rows)
        return self._light_rows[2]

    def _add_solid(self, faces, vertices, normals, centers, corners, counts,
                   colors, glow, lights, fog, visible, finish=None,
                   alpha: int = 0, cull=True) -> np.ndarray:
        """Cull, project and light a closed moving mesh in one go.

        ``finish(face, colour, centre)`` may tint single faces afterwards.
        ``visible`` may be one answer for all or one per face.
        ``cull`` may also name the faces, one by one, that hide their back.
        Returns the numbers of the faces that were added.
        """
        camera = self.camera
        if self._eye is None or self._eye[0] is not camera._position:
            self._eye = (camera._position, np.array(camera._position),
                         np.array((camera._look, camera._right, camera._up)).T)
        _key, eye, basis = self._eye
        if cull is False:
            shown = np.arange(len(centers))
        else:
            front = ((eye - centers) * normals).sum(axis=1) > 0.0
            shown = np.flatnonzero(front if cull is True else front | ~cull)
        if not len(shown):
            return shown
        seen = (vertices - eye) @ basis
        depths = seen[:, 0]
        ids = corners[shown]
        if depths.min() <= NEAR:
            near = depths > NEAR
            keep = near[ids].all(axis=1)
            shown, ids = shown[keep], ids[keep]
            if not len(shown):
                return shown
            depths = np.where(near, depths, 1.0)
        screen = seen[:, 1:] * (camera._focal / depths)[:, None]
        screen *= (1.0, -1.0)
        screen += (camera.center_x, camera.center_y)
        screen = screen.astype(np.int32)
        # Specks change nothing in the picture: drop them before the lighting.
        across, down = screen.T[:, ids.T]
        large = np.flatnonzero(across.max(axis=0) - across.min(axis=0)
                               + down.max(axis=0) - down.min(axis=0)
                               > max(SPECK, self.load.thrift.speck - 1))
        if len(large) < len(shown):
            shown, ids = shown[large], ids[large]
            if not len(shown):
                return shown
        counts = counts[shown]
        corner_depths = depths[ids]
        depth = corner_depths.mean(axis=1)
        width = ids.shape[1]
        short = np.flatnonzero(counts != width)
        if len(short):
            held = np.arange(width) < counts[short][:, None]
            depth[short] = (corner_depths[short] * held).sum(axis=1) / counts[short]
        # The same light as ``_shade_lit``, for all faces and lights at once.
        n, c = normals[shown], centers[shown]
        light = 0.34 + 0.18 * np.abs(n[:, 2]) + 0.24 * np.maximum(n @ np.array(KEY_DIR), 0.0)
        rows = self._light_arrays(lights)
        if len(rows):
            middle = c[0]
            size = np.abs(c - middle).max() * 1.8
            rows = rows[((rows[:, :3] - middle) ** 2).sum(axis=1)
                        < (rows[:, 4] + size) ** 2]
        if len(rows):
            away = rows[:, None, :3] - c[None]
            distance = np.sqrt(np.einsum("lfi,lfi->lf", away, away))
            radius = rows[:, 4:5]
            reach = np.maximum(1.0 - distance / radius, 0.0) ** 2 * rows[:, 3:4]
            reach[distance <= 1e-3] = 0.0
            facing = np.einsum("lfi,fi->lf", away, n) / np.maximum(distance, 1e-3)
            light += (reach * (0.35 + 0.75 * np.maximum(facing, 0.0))).sum(axis=0)
        light = np.minimum(2.1, light + glow[shown] * 0.55)
        cutscene = self._frame_cutscene_override
        if cutscene:
            light = np.maximum(light, 0.82)
        dark = None if visible is True else \
            np.ones(len(shown), dtype=bool) if visible is False else ~visible[shown]
        if dark is not None:
            light = np.where(dark, np.maximum(light, MEMORY_LIGHT), light)
        shade_of = np.minimum(255.0, np.floor(colors[shown] * light[:, None] * _LIGHT_TINT))
        if not cutscene:
            amount = np.clip((depth - _FOG_START) / _FOG_SPAN, 0.0, _FOG_MAX)
            amount[amount <= _FOG_MIN_AMOUNT] = 0.0
            shade_of += (np.array(fog[:3]) - shade_of) * amount[:, None]
        if dark is not None:
            shade_of[dark] *= 1.0 - DARKNESS
        if self._card_frame and finish is None and not alpha:
            whole = np.maximum(shade_of, 0.0).astype(np.int64)
            quads, owner = gpu_painter.fan_rows(screen, ids, counts)
            self._solids.append((depth[owner], quads,
                                 (whole[:, 0] << 16 | whole[:, 1] << 8 | whole[:, 2])[owner]))
            return shown
        painted = map(tuple, np.maximum(shade_of, 0.0).astype(np.int32).tolist())
        if finish is not None:
            painted = [finish(face, color, center) for face, color, center
                       in zip(shown.tolist(), painted, c.tolist())]
        if alpha:
            self._frame_alpha = True
            painted = [(*color[:3], alpha) for color in painted]
        outlines = screen[ids].tolist()
        for row in short.tolist():
            del outlines[row][counts[row]:]
        faces.extend(zip(depth.tolist(), outlines, painted))
        return shown

    def _append_entity(self, faces, entity, level, lights, fog,
                       active: bool = True, batch: list | None = None) -> None:
        if getattr(entity, "is_player", False):
            self._append_player(faces, entity, level, lights, fog)
            return
        mesh, scale = model_for_entity(entity)
        # Vertical anchor: model-space ground is the top of the tile surface
        # (floor or water sheet), never a lowered mesh vertex.  Goo adds its
        # own base clearance so the whole blob stands above the water blocks.
        sink = float(getattr(entity, "body_sink", 0.0) or 0.0)
        base_clearance = float(getattr(entity, "base_clearance", 0.0) or 0.0)
        surface_y = self._entity_surface_y(level, entity)
        anchor_z = surface_y + base_clearance
        ex, ey = entity.x / TILE, entity.y / TILE
        if not self.camera.in_view((ex, ey, 0.9 * scale), 1.0 + scale):
            return
        # Preserve the existing far/skip thresholds and insert a sprite-specific
        # medium band. Model scale, gameplay, and the editor are unchanged.
        probe = self.camera.project((ex, ey, 0.9 * scale))
        if probe is None:
            return
        pixel_height = 1.7 * scale * self.camera.focal / max(1.0, probe[2])
        if not active and pixel_height < LOD_SKIP_PX:
            return
        lod_height = pixel_height
        if not active:
            # Discovered/occluded proxy: force the coarse low-poly mesh.
            lod_height = min(lod_height, LOD_FAR_PX - 1.0)
        elif not self.spectator:
            # Active room: keep at least the medium mesh; the full mesh is
            # reserved for genuinely large on-screen sprites (zoomed-in view)
            # so a zoomed-out room of many enemies stays cheap.
            lod_height = max(lod_height, LOD_FAR_PX)
        mesh = select_enemy_mesh(getattr(entity, "sprite", "humanoid"),
                                 entity.color, getattr(entity, "accent_color", None),
                                 mesh, lod_height)
        if mesh.rig is not None:
            self._append_jointed(faces, entity, mesh, scale, anchor_z, lights, fog, active, batch)
            return
        sprite = getattr(entity, "sprite", "")
        elapsed = float(getattr(entity, "attack_anim_elapsed", -1.0))
        # A creature stepping away right after its blow finishes the blow first.
        aimed = entity.attack_facing if elapsed >= 0.0 else entity.facing
        length = math.hypot(aimed[0], aimed[1])
        fx, fy = ((aimed[0] / length, aimed[1] / length) if length > 1e-6
                  else (1.0, 0.0))
        angle = entity_yaw(sprite, (fx, fy))
        is_ooze = (sprite == "goo"
                   or "ooze" in (getattr(entity, "traits", ()) or ()))
        posed = None
        if elapsed >= 0.0 and active:
            windup = float(entity.attack_anim_windup)
            total = float(entity.attack_anim_total)
            w, s = enemy_anim.attack_weights(elapsed, windup, total)
            count = int(getattr(entity, "attack_anim_count", 0))
            mirror = bool(count % 2)
            posed = enemy_anim.pose_arrays(sprite, mesh, _mesh_face_records(mesh),
                                           entity_yaw(sprite, (0.0, 1.0)),
                                           w, s, self.time, mirror, count)
            if posed is not None:
                # Posed geometry looks along +y; only the facing is left.
                angle = math.atan2(fy, fx) - math.pi / 2
                if s > 0.05 and elapsed < windup + 0.07 and pixel_height > 40:
                    self._add_creature_streak(entity, mesh, elapsed, windup, total,
                                              mirror, angle, scale, sink - anchor_z)
        elif active and getattr(entity, "moving", False):
            posed = enemy_anim.walk_arrays(sprite, mesh, _mesh_face_records(mesh),
                                           entity_yaw(sprite, (0.0, 1.0)), self.time)
            if posed is not None:
                angle = math.atan2(fy, fx) - math.pi / 2
        elif active and sprite.startswith("fist_"):
            posed = enemy_anim.idle_arrays(sprite, mesh, _mesh_face_records(mesh),
                                           entity_yaw(sprite, (0.0, 1.0)), self.time)
            if posed is not None:
                angle = math.atan2(fy, fx) - math.pi / 2
        angle = self._turned(entity, angle)
        ca, sa = math.cos(angle), math.sin(angle)
        ex_anim, ey_anim, anim_lean, anim_lift = ex, ey, 0.0, 0.0
        use_scale = scale
        flinch = 1.0 - (self.time - float(getattr(entity, "hurt_time", -99.0))) / 0.22
        if 0.0 < flinch <= 1.0 and elapsed < 0.0:
            # A wound knocks the creature back for a moment.
            ex_anim -= fx * 0.10 * flinch
            ey_anim -= fy * 0.10 * flinch
            anim_lean = 0.0 if is_ooze else 0.22 * flinch
        verts, corners, counts, normals, centers, colors, glow = _mesh_arrays(mesh)
        if posed is not None:
            verts, normals, centers = posed
        turn = np.array(((ca, sa, 0.0), (-sa, ca, 0.0), (0.0, 0.0, 1.0)))
        ground = -sink + anchor_z + anim_lift

        def placed(points):
            """Turn, lean along the facing, scale and move into the world."""
            out = points @ turn
            if anim_lean:
                out[:, 2] += anim_lean * (out[:, 0] * fx + out[:, 1] * fy)
            out *= use_scale
            out += (ex_anim, ey_anim, ground)
            return out

        world = placed(verts)
        if sink:
            above = (world[:, 2] > 0.02)[corners].any(axis=1)
            if not above.all():         # the rest is buried under the floor
                corners, counts, normals, centers, colors, glow = (
                    part[above] for part in (corners, counts, normals, centers,
                                             colors, glow))
        if is_ooze:
            # Never let a tilted/pulsing vertex dip under the surface.
            np.maximum(world[:, 2], anchor_z, out=world[:, 2])
        alpha = int(getattr(entity, "body_alpha", None) or 0)
        piece = (world, normals @ turn, placed(centers), corners, counts, colors, glow)
        if batch is not None and not alpha:
            if len(corners):
                batch.append(piece)
            return
        start = len(faces)
        self._add_solid(faces, *piece, lights, fog, bool(active), alpha=alpha)
        if len(faces) > start and batch is not None:
            self._frame_groups.append((start, len(faces)))

    def _turned(self, entity, angle: float) -> float:
        """Creatures turn quickly, but they do not jump from one heading to another."""
        before = getattr(entity, "shown_angle", None)
        gap = self.time - float(getattr(entity, "shown_time", -99.0))
        if before is not None and 0.0 <= gap < 0.5:
            swing = (angle - before + math.pi) % math.tau - math.pi
            angle = before + swing * min(1.0, gap * 14.0)
        entity.shown_angle, entity.shown_time = angle, self.time
        return angle

    def _append_jointed(self, faces, entity, mesh, scale, anchor_z, lights, fog,
                        active: bool, batch: list | None) -> None:
        """A creature with bones: it breathes, walks, strikes and gets up again."""
        rig = mesh.rig
        elapsed = float(getattr(entity, "attack_anim_elapsed", -1.0))
        aimed = entity.attack_facing if elapsed >= 0.0 else entity.facing
        angle = self._turned(entity, math.atan2(aimed[1], aimed[0]) - math.pi / 2)
        now = self.time + (getattr(entity, "uid", None) or id(entity) // 64) % 97 * 0.13
        fall = None
        rising = (self.time - float(getattr(entity, "rise_time", -99.0))) / 0.8
        if 0.0 <= rising < 1.0:
            fall = mob_moves.dying(rig, 1.0 - rising)
            pose = fall.pose
        elif active:
            step = float(getattr(entity, "walk_share", 0.0))
            goal = 1.0 if getattr(entity, "moving", False) else 0.0
            step += max(-0.2, min(0.2, goal - step))
            entity.walk_share = step
            pose = mob_moves.stance(rig, now, step > 0.5)
            if 0.0 < step < 1.0:
                other = mob_moves.stance(rig, now, step <= 0.5)
                pose = blend(pose, other, step if step <= 0.5 else 1.0 - step)
            if elapsed >= 0.0:
                pose = mob_moves.striking(
                    rig, pose, elapsed, float(entity.attack_anim_windup),
                    float(entity.attack_anim_total),
                    int(getattr(entity, "attack_anim_count", 0)),
                    getattr(entity, "attack_anim_kind", "melee") == "ranged")
        else:
            pose = mob_moves.stance(rig, 0.0, False)
        flinch = 1.0 - (self.time - float(getattr(entity, "hurt_time", -99.0))) / 0.22
        push = 0.0
        if 0.0 < flinch <= 1.0 and elapsed < 0.0 and fall is None:
            push = -0.10 * flinch
            pose = added(pose, {"root": (13.0 * flinch, 0.0, 0.0)})
        alpha = int(getattr(entity, "body_alpha", None) or 0)
        piece = self._jointed_piece(mesh, pose, fall, scale, angle, (
            entity.x / TILE - math.sin(angle) * push, entity.y / TILE + math.cos(angle) * push,
            anchor_z))
        if batch is not None and not alpha:
            batch.append(piece)
            return
        start = len(faces)
        self._add_solid(faces, *piece, lights, fog, bool(active), alpha=alpha)
        if len(faces) > start and batch is not None:
            self._frame_groups.append((start, len(faces)))

    @staticmethod
    def _jointed_piece(mesh, pose, fall, scale: float, angle: float, place) -> tuple:
        """One bent creature in the world, ready for ``_add_solid``."""
        arrays = _mesh_arrays(mesh)
        _verts, corners, counts, _normals, _centers, colors, glow = arrays
        flat, wide = (fall.flat, fall.wide) if fall is not None else (1.0, 1.0)
        verts, normals, centers = mob_moves.bend(mesh.rig, pose, arrays, flat, wide)
        if fall is not None:
            np.maximum(verts[:, 2], 0.012, out=verts[:, 2])
            colors, glow = mob_moves.stain(fall, colors, glow)
        ca, sa = math.cos(angle), math.sin(angle)
        turn = np.array(((ca, sa, 0.0), (-sa, ca, 0.0), (0.0, 0.0, 1.0)))
        return (verts @ turn * scale + place, normals @ turn, centers @ turn * scale + place,
                corners, counts, colors, glow)

    def _add_fallen(self, faces, level, player, lights, fog) -> None:
        """Enemies that are dying right now, and the ghouls that lie in wait."""
        shown = [(fallen.entity, fallen.share, fallen.fade)
                 for fallen in getattr(self._engine, "fallen", ())]
        shown += [(body, 1.0, 1.0) for body in map(_corpse_body, level.corpses)
                  if body is not None and not any(
                      entity.x == body.x and entity.y == body.y for entity, *_rest in shown)]
        for entity, share, fade in shown:
            tile = (int(entity.x // TILE), int(entity.y // TILE))
            active = self._tile_is_active(tile)
            if not active and not self._tile_is_discovered(level, tile):
                continue
            ex, ey = entity.x / TILE, entity.y / TILE
            if abs(ex - player.x / TILE) > 14 or abs(ey - player.y / TILE) > 14 \
                    or not self.camera.in_view((ex, ey, 0.4), 1.6):
                continue
            found = self._fallen_piece(level, entity, share)
            if found is None:
                continue
            piece, left = found
            fade *= left
            if fade < 0.04:
                continue
            start = len(faces)
            self._add_solid(faces, *piece, lights, fog, bool(active),
                            alpha=0 if fade > 0.98 else max(1, int(255 * fade)))
            if len(faces) > start:
                self._frame_groups.append((start, len(faces)))

    def _fallen_piece(self, level, entity, share: float):
        """``(arrays, fade)`` of a creature ``share`` of the way through its fall."""
        ex, ey = entity.x / TILE, entity.y / TILE
        full, scale = model_for_entity(entity)
        probe = self.camera.project((ex, ey, 0.9 * scale))
        # Out of the picture the plain model will do.
        height = 1.7 * scale * self.camera.focal / max(1.0, probe[2]) if probe is not None else 0.0
        sprite = getattr(entity, "sprite", "humanoid")
        mesh = select_enemy_mesh(sprite, entity.color, getattr(entity, "accent_color", None),
                                 full, max(height, LOD_FAR_PX))
        facing = entity.facing
        place = (ex, ey, self._entity_surface_y(level, entity))
        if mesh.rig is not None:
            fall = mob_moves.dying(mesh.rig, share)
            angle = float(getattr(entity, "shown_angle", None)
                          or math.atan2(facing[1], facing[0]) - math.pi / 2)
            return self._jointed_piece(mesh, fall.pose, fall, scale, angle, place), fall.fade
        _v, corners, counts, _n, _c, colors, glow = _mesh_arrays(mesh)
        verts, normals, centers, fall = enemy_anim.death_arrays(
            sprite, mesh, _mesh_face_records(mesh), entity_yaw(sprite, (0.0, 1.0)), share)
        angle = math.atan2(facing[1], facing[0]) - math.pi / 2
        ca, sa = math.cos(angle), math.sin(angle)
        turn = np.array(((ca, sa, 0.0), (-sa, ca, 0.0), (0.0, 0.0, 1.0)))
        colors, glow = mob_moves.stain(fall, colors, glow)
        return (verts @ turn * scale + place, normals @ turn,
                centers @ turn * scale + place, corners, counts, colors, glow), fall.fade

    def _add_creature_streak(self, entity, mesh, elapsed, windup, total, mirror,
                             angle, scale, sink) -> None:
        """Remember the path of a claw or blade for the last few hundredths."""
        ca, sa = math.cos(angle), math.sin(angle)
        ex, ey = entity.x / TILE, entity.y / TILE
        for path in enemy_anim.streaks(mesh, elapsed, windup, total, mirror):
            self._streaks.append(([tuple(
                (ex + (x * ca - y * sa) * scale, ey + (x * sa + y * ca) * scale,
                 z * scale - sink) for x, y, z in pair) for pair in path],
                (244, 236, 220)))

    def _begin_move(self, key, family: str, identity) -> None:
        """Choose the choreography once per attack; blows in a row alternate."""
        if identity is self._swing_seen:
            return
        recent = self._swing_track is not None or \
            self.time - getattr(self, "_swing_last", -99.0) < 1.6
        self._swing_seen = identity
        self._swing_last = self.time
        if key is None:
            self._swing_count = self._swing_count + 1 if recent else 0
        self._swing_move = hero_anim.move_for(key, family, self._swing_count, self._swing_weapon)

    def _append_player(self, faces, player, level, lights, fog) -> None:
        """Draw the hero as an articulated rig (swinging limbs + weapon)."""
        show = getattr(player, "death_show", None)
        if show is not None and not player.alive:
            show.add_faces(self, faces, lights, fog, _DEATH_TOOLS)
            return
        parts = build_player_parts(player.sprite, player.color,
                                   getattr(player, "accent_color", None),
                                   worn_key(getattr(player, "armor_key", None), player, armor=True),
                                   worn_key(getattr(player, "active_shield_key", None), player),
                                   worn_key(getattr(player, "helm_key", None), player))
        weapon_key = getattr(player, "weapon_key", "sword")
        weapon_color = getattr(getattr(player, "weapon", None), "color", (210, 205, 185))
        if self._engine is not None:
            weapon_key = wands.in_hand(self._engine, player) or weapon_key
        weapon = None
        if weapon_key:
            try:
                weapon = build_dressed_in_hand(weapon_key, weapon_look(weapon_key, player), weapon_color)
            except Exception:  # pragma: no cover - a bad item must never blank the hero
                weapon = build_weapon_in_hand("sword", (210, 205, 185))
        two_hand_sep = (two_handed_grip_delta(weapon_key)
                        if weapon is not None else None)

        ex, ey = player.x / TILE, player.y / TILE
        scale = max(0.55, min(4.5, getattr(player, "radius", 11) / 11.0))
        own_eyes = self.camera.view == "eyes"
        if own_eyes:
            ex, ey = self.camera.target
        yaw = hero_yaw(tuple(self.camera.forward) if own_eyes else player.facing)
        ca, sa = math.cos(yaw), math.sin(yaw)

        moving = bool(getattr(player, "moving", False))
        sprinting = bool(getattr(player, "sprinting", False))
        pending = getattr(player, "pending", None)
        attack_progress = pending.progress if pending is not None else None
        # Runtime attack timeline: the pending windup covers windup + snap
        # (the hit resolves at the end of the snap); the family's recovery is
        # appended so follow-through and recovery play after the hit too.
        family = weapon_fx.weapon_family(weapon_key) if weapon_key else "unarmed"
        self._swing_weapon = split_upgrade(str(weapon_key))[0] if weapon_key else None
        carry_pitch = (weapon_fx.carry_arm_pitch(weapon_key)
                       if weapon is not None else 0.0)
        anim_progress = attack_progress
        hit_fraction = None
        combo = getattr(player, "combo_move", None)
        if pending is not None:
            duration = float(getattr(pending, "duration", 0.0) or 0.0)
            self._begin_move(getattr(pending, "ability", "") or None, family, pending)
            if duration > 0.0:
                rec = (self._swing_move.recovery
                       or weapon_fx.recovery_seconds(family, weapon_key))
                total = duration + rec
                hit_fraction = duration / total
                start = self.time - attack_progress * duration
                elapsed = self.time - start
                if -0.25 <= elapsed <= total + 0.5:
                    anim_progress = min(1.0, max(0.0, elapsed / total))
                    self._swing_track = (family, start, total, hit_fraction)
                else:
                    self._swing_track = None
        elif combo is not None and combo is not self._swing_seen \
                and 0.0 <= self.time - combo[1] < 0.5:
            # Gladiator combos and throws take effect at once: play the blow
            # with a very short draw so that it still reads as one movement.
            self._begin_move(combo[0], family, combo)
            total = hero_anim.COMBO_WINDUP + self._swing_move.recovery
            self._swing_track = (family, combo[1], total,
                                 hero_anim.COMBO_WINDUP / total)
        if pending is None and self._swing_track is not None:
            fam, start, total, hit_frac = self._swing_track
            elapsed = self.time - start
            if 0.0 <= elapsed < total:
                family = fam
                anim_progress = elapsed / total
                hit_fraction = hit_frac
            else:
                self._swing_track = None
                anim_progress = None
        angles, bob = hero_pose(
            moving, self.time, anim_progress, sprint=sprinting)
        # Every weapon family swings its own way; the arm pitch comes from the
        # phase-based move set instead of one generic sine arc.  A shared
        # forward carry bend keeps the wrist behind the palm clear of the
        # upright weapon (two-handed weapons are posed by their own IK).
        move = self._swing_move
        own_keys = move.wind is not None and not (
            family in ("bow", "crossbow") and move is hero_anim.MOVES["aimed_shot"])

        edge = edge_roll(weapon_key, two_hand_sep, move) if anim_progress is not None and weapon_key else 0.0

        def hold_at(progress):
            """Weapon hold, attack weights and body at one moment."""
            swing = None
            roll = 0.0
            if progress is not None:
                swing = weapon_fx.attack_pose(family, progress, hit_fraction)
                roll = edge * min(1.0, swing["windup"] + swing["strike"])
                if own_keys:
                    swing["wind_key"], swing["hit_key"] = move.wind, move.hit
            if two_hand_sep is not None:
                held = two_handed_weapon_pose(
                    weapon_key, two_hand_sep, self.time, moving,
                    sprint=sprinting, attack_progress=progress,
                    hit_fraction=hit_fraction, move=move, roll=roll)
            elif family != "whip":
                held = one_handed_weapon_pose(
                    weapon_key, 0.0 if swing is not None else angles["arm_r"], swing, roll)
            else:
                held = None
            if swing is None:
                return swing, held, None, 0.0
            w, s = swing["windup"], swing["strike"]
            body = hero_anim.body_pose(move, family, w, s)
            turn = 0.0
            if move.spin:
                # One full turn, begun in the draw and closed in the recovery.
                hit = hit_fraction if hit_fraction is not None else 0.55
                u = (progress - hit * 0.5) / max(1e-6, hit + (1.0 - hit) * 0.55 - hit * 0.5)
                u = min(1.0, max(0.0, u))
                turn = -math.tau * move.spin * u * u * (3.0 - 2.0 * u)
            return swing, held, body, turn

        def to_world(point, body, turn):
            """Body space to world, through lean, twist, step and spin."""
            x, y, z = point
            if body is not None:
                m = _mat_mul(_rot_z(body[1]), _rot_x(body[0]))
                z -= _HIP
                x, y, z = (m[0] * x + m[1] * y + m[2] * z,
                           m[3] * x + m[4] * y + m[5] * z - body[3],
                           m[6] * x + m[7] * y + m[8] * z + _HIP + body[4])
            c, s = math.cos(yaw + turn), math.sin(yaw + turn)
            return (ex + (x * c - y * s) * scale, ey + (x * s + y * c) * scale,
                    z * scale + stairwell.height_at(level, player.x, player.y))

        swing, held, body, turn = hold_at(anim_progress)
        one_hand = held if two_hand_sep is None else None
        if family == "whip":
            angles["arm_r"] = carry_pitch + (swing["arm"] if swing is not None
                                             else angles["arm_r"])
        idle = math.sin(self.time * 1.7) * 0.012
        two_hand_data = None
        if two_hand_sep is not None:
            basis, origin, left_target = held
            two_hand_data = (basis, origin, _arm_ik(parts["arm_l"][1], left_target),
                             _arm_ik(parts["arm_r"][1], origin))
        free_arm = None
        upper = None
        if swing is not None:
            ca, sa = math.cos(yaw + turn), math.sin(yaw + turn)
            lean, twist, stance, step, rise = body
            drop = _HIP * (1.0 - math.cos(stance))
            upper = (_mat_mul(_rot_z(twist), _rot_x(lean)), step, rise - drop)
            # A lunge: the striking side steps forward, the other leg stays.
            loose = 0.35 if moving else 1.0
            angles["leg_r"] = angles["leg_r"] * 0.6 - stance * loose
            angles["leg_l"] = angles["leg_l"] * 0.6 + stance * loose
            keys = hero_anim.left_arm(move, swing["windup"], swing["strike"],
                                      0.0) if two_hand_sep is None else None
            if keys is not None and (own_keys or one_hand is None or one_hand[3] is None):
                lift, across = keys
                free_arm = _arm_ik(_SHOULDER_L, (
                    _SHOULDER_L[0] + math.sin(lift) * math.sin(across) * ARM_LENGTH,
                    _SHOULDER_L[1] - math.sin(lift) * math.cos(across) * ARM_LENGTH,
                    _SHOULDER_L[2] - math.cos(lift) * ARM_LENGTH))
            if held is not None and weapon is not None and family not in (
                    "bow", "crossbow", "fist", "unarmed") and swing["strike"] > 0.03 \
                    and swing["phase"] in ("snap", "hit-stop"):
                self._add_hero_streak(weapon, hold_at, to_world, anim_progress, move,
                                      _enchant_color(weapon_key))

        tile = (int(player.x // TILE), int(player.y // TILE))
        visible = True
        self.camera._ensure()
        time_now = self.time
        frozen = player.statuses.has("freeze")
        # Potion of Invisibility: the hero fades to a quarter of the opacity.
        ghost = HERO_INVISIBLE_ALPHA if player.statuses.has("invisible") else 0

        weapon_coat = _enchant_color(weapon_key)
        kai_glow = bool(player.statuses.has("kai"))
        if kai_glow:
            # Kensai Kai: the weapon in hand burns bright red for 10 seconds.
            weapon_coat = _KAI_COAT
        armor_coat = _enchant_color(getattr(player, "armor_key", None))
        shield_coat = _enchant_color(getattr(player, "active_shield_key", None))

        lower = (parts["leg_l"][0], parts["leg_r"][0])
        gaze_turn = _rot_x(math.radians(self.camera.gaze)) if own_eyes else None
        raised = {"by": None}
        arm_lift = _rot_x(-_eye_lift(weapon_key if weapon is not None else "", two_hand_sep)) if own_eyes else None
        pieces: list[tuple] = []        # painted together at the end
        finishers: list = []
        facing = np.array(((ca, sa, 0.0), (-sa, ca, 0.0), (0.0, 0.0, 1.0)))

        def emit(mesh: Mesh, offset, pitch: float = 0.0,
                 extra=(0.0, 0.0, 0.0), roll: float = 0.0,
                 coat: tuple[int, int, int] | None = None,
                 basis=None, stretch: float = 1.0,
                 whip_tint=None) -> None:
            if upper is not None and mesh not in lower:
                # Everything above the hips leans, twists and steps as one.
                if basis is None:
                    basis = _mat_mul(_rot_z(roll), _rot_x(pitch))
                turn_u, step_u, rise_u = upper
                x, y = offset[0] + extra[0], offset[1] + extra[1]
                z = offset[2] + extra[2] - _HIP
                offset = (turn_u[0] * x + turn_u[1] * y + turn_u[2] * z,
                          turn_u[3] * x + turn_u[4] * y + turn_u[5] * z - step_u,
                          turn_u[6] * x + turn_u[7] * y + turn_u[8] * z + _HIP + rise_u)
                extra = (0.0, 0.0, 0.0)
                basis = _mat_mul(turn_u, basis)
            elif upper is not None:
                offset = (offset[0], offset[1] - upper[1], offset[2] + upper[2])
            if basis is None:
                basis = _mat_mul(_rot_z(roll), _rot_x(pitch))
            if own_eyes:
                # Seen from between his eyes: the arms are held up in front of
                # him, turned around the shoulders, and go wherever he looks.
                up = raised["by"]
                x, y, z = (offset[0] + extra[0], offset[1] + extra[1] - _SHOULDER_R[1],
                           offset[2] + extra[2] - _SHOULDER_R[2])
                y, z = (up[4] * y + up[5] * z + _SHOULDER_R[1] - 0.04,
                        up[7] * y + up[8] * z + _SHOULDER_R[2] + 0.07 - EYES)
                basis = _mat_mul(up, basis)
                offset = (x, gaze_turn[4] * y + gaze_turn[5] * z, gaze_turn[7] * y + gaze_turn[8] * z + EYES)
                extra = (0.0, 0.0, 0.0)
                basis = _mat_mul(gaze_turn, basis)
            local = np.array(basis).reshape(3, 3).T @ facing
            place = (np.array((offset[0] + extra[0], offset[1] + extra[1],
                               offset[2] + extra[2] + bob)) @ facing) * scale \
                + (ex, ey, stairwell.height_at(level, player.x, player.y))
            verts, corners, counts, normals, centers, colors, glow = _mesh_arrays(mesh)
            if stretch != 1.0:
                verts, centers = verts * (1.0, 1.0, stretch), centers * (1.0, 1.0, stretch)
                normals = normals * (1.0, 1.0, 1.0 / stretch)

            def finish(_face, color, center):
                if coat == _KAI_COAT and kai_glow:
                    # Strong, pulsing red heat over every face of the weapon.
                    wave = 0.5 + 0.5 * math.sin(center[2] * 4.0 + time_now * 7.0)
                    color = mix(color, _KAI_COAT, 0.58 + 0.24 * wave)
                    color = (min(255, int(color[0] * 1.15) + 30),
                             int(color[1] * 0.8), int(color[2] * 0.8))
                elif coat is not None:
                    color = _enchant_coat(color, coat, center, time_now)
                if whip_tint is not None:
                    color = mix(color, whip_tint[0], whip_tint[1])
                if frozen:
                    # Glassy blue ice: every part of the rig takes the tint.
                    color = (int(color[0] * 0.32 + 44),
                             int(color[1] * 0.55 + 96),
                             min(255, int(color[2] * 0.60 + 150)))
                return color

            plain = coat is None and whip_tint is None and not frozen
            pieces.append((verts @ local * scale + place, normals @ local,
                           centers @ local * scale + place, corners, counts,
                           colors, glow))
            finishers.append(None if plain else finish)

        # Torso, head and both legs.
        for name in () if own_eyes else ("torso", "head", "leg_l", "leg_r"):
            mesh, offset = parts[name]
            pitch = angles.get(name, 0.0)
            if name == "head":
                emit(mesh, offset, idle * 0.6)
            else:
                emit(mesh, offset, pitch,
                     coat=armor_coat if name == "torso" else None)
        # Left arm carries the shield (or the lower grip), right arm carries
        # the weapon.
        for name in ("arm_l", "arm_r"):
            mesh, offset = parts[name]
            if own_eyes:
                alone = name == "arm_l" and two_hand_data is None and free_arm is None \
                    and (one_hand is None or one_hand[3] is None)
                if alone and not getattr(player, "active_shield_key", None):
                    continue                    # an idle hand hangs out of the picture
                raised["by"] = _rot_x(-0.95) if alone else arm_lift
            if name == "arm_l" and free_arm is not None:
                emit(mesh, offset, free_arm[0], roll=free_arm[1], coat=shield_coat,
                     stretch=free_arm[2])
            elif two_hand_data is not None:
                ik = two_hand_data[2] if name == "arm_l" else two_hand_data[3]
                emit(mesh, offset, ik[0], roll=ik[1],
                     coat=shield_coat if name == "arm_l" else None,
                     stretch=ik[2])
            elif one_hand is not None and one_hand[
                    3 if name == "arm_l" else 2] is not None:
                ik = one_hand[3 if name == "arm_l" else 2]
                emit(mesh, offset, ik[0], roll=ik[1],
                     coat=shield_coat if name == "arm_l" else None,
                     stretch=ik[2])
            else:
                emit(mesh, offset, angles[name],
                     coat=shield_coat if name == "arm_l" else None)

        # The arm hangs along -Z from its shoulder pivot; rotating that point
        # by the same pitch as the arm keeps the whip exactly in the hand.
        arm_offset = parts["arm_r"][1]
        pitch = angles["arm_r"]
        hand = (arm_offset[0],
                arm_offset[1] + ARM_LENGTH * math.sin(pitch),
                arm_offset[2] - ARM_LENGTH * math.cos(pitch))
        # Emitting the cached weapon mesh with the arm's pitch and the hand
        # offset keeps the palm point in the hand without allocating a new
        # Mesh on every frame.  An empty weapon key means bare hands after
        # throwing the last weapon.
        if weapon is not None:
            if family == "whip":
                # Articulated whip: handle plus a chain of tapered segments.
                # Every joint follows a phase-shifted wave; the pose pool is
                # preallocated and the segment meshes are cached, so a frame
                # allocates no new mesh or surface.
                whip_letter = whip_settings.whip_variant()
                whip_chain = whip_fx.get_chain(whip_letter, 0, weapon_color)
                whip_pose = whip_fx.get_pose_pool(whip_letter, 0, weapon_color)
                whip_attack = attack_progress
                if swing is not None and anim_progress is not None:
                    if hit_fraction is not None:
                        # The lash cracks at internal 0.70; the pending attack
                        # ends there (the hit) and recovery fills the rest.
                        if anim_progress <= hit_fraction:
                            whip_attack = 0.70 * (anim_progress
                                                  / max(1e-6, hit_fraction))
                        else:
                            whip_attack = 0.70 + 0.30 * (
                                (anim_progress - hit_fraction)
                                / max(1e-6, 1.0 - hit_fraction))
                    else:
                        whip_attack = anim_progress
                whip_pose.update(
                    time_now, moving, sprinting, whip_attack, whip_letter)
                tilt_x, tilt_y = weapon_hold_tilt(weapon_key)
                extra_pitch = swing["weapon_pitch"] if swing is not None else 0.0
                root_roll = swing["roll"] if swing is not None else 0.0
                root_yaw = swing["yaw"] if swing is not None else 0.0
                root_basis = _held_basis(pitch + extra_pitch, tilt_x, tilt_y,
                                         root_roll, root_yaw)
                push = swing["forward"] if swing is not None else 0.0
                side = swing["side"] if swing is not None else 0.0
                lift = swing["lift"] if swing is not None else 0.0
                root_extra = (side, -push, lift)
                tint = whip_fx.visual_signature(weapon_key, player)
                emit(whip_chain.handle, hand, extra=root_extra,
                     basis=root_basis, coat=weapon_coat, whip_tint=tint)
                hx, hy, hz = hand
                rb0, rb1, rb2, rb3, rb4, rb5, rb6, rb7, rb8 = root_basis
                for seg_index, seg_mesh in enumerate(whip_chain.segments):
                    lb = whip_pose.bases[seg_index]
                    lx, ly, lz = whip_pose.positions[seg_index]
                    seg_basis = whip_fx.mat_mul(root_basis, lb)
                    wx = rb0 * lx + rb1 * ly + rb2 * lz
                    wy = rb3 * lx + rb4 * ly + rb5 * lz
                    wz = rb6 * lx + rb7 * ly + rb8 * lz
                    emit(seg_mesh,
                         (hx + wx, hy + root_extra[1] + wy, hz + wz),
                         basis=seg_basis, coat=weapon_coat, whip_tint=tint)
            elif two_hand_data is not None:
                emit(weapon, two_hand_data[1], basis=two_hand_data[0],
                     coat=weapon_coat)
            elif one_hand is not None:
                emit(weapon, one_hand[1], basis=one_hand[0],
                     coat=weapon_coat)
        finish_face = None
        if any(finishers):
            owner = [part for part, piece in zip(finishers, pieces)
                     for _ in range(len(piece[3]))]

            def finish_face(face, color, center):
                part = owner[face]
                return color if part is None else part(face, color, center)

        if self._hero_batch is not None and finish_face is None and not ghost and visible is True:
            self._hero_batch.extend(pieces)
            return
        self._add_solid(faces, *_join_pieces(pieces), lights, fog, visible,
                        finish_face, ghost)

    def _add_hero_streak(self, weapon, hold_at, to_world, progress, move, coat) -> None:
        """The arc the weapon has just cut, sampled from the pose itself.

        Taking it from the pose instead of from earlier frames makes the arc
        equally smooth at 10 and at 60 frames per second.
        """
        tip = _WEAPON_TIPS.get(id(weapon))
        if tip is None or tip[0] is not weapon:
            highest = max(weapon.vertices, key=lambda v: v[2])
            tip = _WEAPON_TIPS[id(weapon)] = (weapon, highest[2])
        length = tip[1]
        if length < 0.12:
            return
        total = self._swing_track[1:3] if self._swing_track is not None else (0.0, 0.5)
        pairs = []
        for index in range(7):
            _swing, held, body, turn = hold_at(max(0.0, progress - index * 0.016 / total[1]))
            basis, palm = held[0], held[1]
            axis = (basis[2], basis[5], basis[8])
            low = length * (0.62 - 0.22 * min(1.6, move.wide))
            pairs.append(tuple(to_world(tuple(p + a * reach for p, a in zip(palm, axis)),
                                        body, turn)
                               for reach in (low, length * (0.94 + 0.10 * move.wide))))
        self._streaks.append((pairs, move.trail or coat or (240, 240, 232)))

    def _add_items(self, faces, level, player, lights, fog) -> None:
        """Ground loot, bobbing gently; one pass per visibility."""
        if self._item_level is not level:
            self._item_cache.clear()
            self._item_level = level
        camera = self.camera
        camera._ensure()
        groups = {True: [], False: []}
        for item in level.items:
            tile = (int(item.x // TILE), int(item.y // TILE))
            active = self._tile_is_active(tile)
            if not active and not self._tile_is_discovered(level, tile):
                continue
            if abs(item.x - player.x) > 12 * TILE or abs(item.y - player.y) > 12 * TILE:
                continue
            if camera.in_view((item.x / TILE, item.y / TILE, 0.4), 0.7):
                groups[bool(active)].append(item)
        for active, items in groups.items():
            if items:
                self._paint_items(faces, items, player, active, lights, fog)

    def _paint_items(self, faces, items, player, active: bool, lights, fog) -> None:
        key = tuple((id(item), item.key, item.x, item.y) for item in items)
        cached = self._item_cache.get(active)
        if cached is None or cached[0] != key:
            pieces = []
            for item in items:
                try:
                    color = item_display_color(item.key, player)
                except KeyError:
                    color = (220, 180, 90)
                sprite = item_visual(item.key, player)
                if not active:
                    # Remembered loot is only a coarse, muted shape.
                    sprite = whip_fx.lod_sprite(sprite) or "item_lod"
                verts, corners, counts, normals, centers, colors, glow = \
                    _mesh_arrays(build_model(sprite, color))
                place = (item.x / TILE, item.y / TILE, 0.16)
                shine = 0.6
                if item.key == amulet.KEY:          # it floats over its pedestal, front to us
                    # Mirrored, not turned: world y grows towards the viewer.
                    turned = np.array((1.7, -1.7, 1.7))
                    verts, centers, normals = verts * turned, centers * turned, normals * (1, -1, 1)
                    place, shine = (*place[:2], 0.86), 0.0
                    colors = colors * 0.62          # the candles stand very close
                if sprite.partition("@")[0] in OPEN_MODELS:
                    # Seen from both sides: every face twice, once per side.
                    corners = np.concatenate((corners, corners))
                    counts, colors, glow, centers = (np.concatenate((part, part)) for part in (
                        counts, colors, glow, centers))
                    normals = np.concatenate((normals, -normals))
                pieces.append((verts + place, normals, centers + place, corners,
                               counts, colors, np.full(len(glow), shine)))
            sizes = [len(piece[3]) for piece in pieces]
            ends = np.cumsum(sizes).tolist()
            coats = []
            for item, size, end in zip(items, sizes, ends):
                enchant = visible_enchantment(item.key, player)
                if enchant is not None:
                    coats.append((slice(end - size, end), enchant.color))
            # The items are kept so that an id cannot be reused.
            cached = self._item_cache[active] = (
                key, _join_pieces(pieces), [len(piece[0]) for piece in pieces],
                sizes, coats, list(items))
        _key, (world, normals, centers, corners, counts, colors, glow), points, \
            sizes, coats, _items = cached
        world = world.copy()
        world[:, 2] += np.repeat([0.06 * math.sin(self.time * 3.0 + item.x)
                                  for item in items], points)
        if coats:
            colors = colors.copy()
            for part, coat in coats:
                colors[part] = _enchant_coats(colors[part], coat, centers[part], self.time)
        start = len(faces)
        painted = self._add_solid(faces, world, normals, centers, corners, counts,
                                  colors, glow, lights, fog, active)
        self._note_groups(start, painted, sizes)

    def _note_groups(self, start: int, painted, sizes) -> None:
        """Every object of a batch stays its own group for the still-camera cache."""
        first = 0
        for end in np.searchsorted(painted, np.cumsum(sizes)).tolist():
            if end > first:
                self._frame_groups.append((start + first, start + end))
            first = end

    def _add_corpses(self, faces, level, player, lights, fog) -> None:
        self._add_fallen(faces, level, player, lights, fog)
        if getattr(self._engine, "remains", None):
            gore_fx.add_faces(self, faces, level, lights, fog)
        px, py = player.x / TILE, player.y / TILE
        for corpse in level.corpses:
            if _corpse_body(corpse) is not None:
                continue                # drawn as the fallen ghoul itself
            tile = (int(corpse.x // TILE), int(corpse.y // TILE))
            active = self._tile_is_active(tile)
            if not active and not self._tile_is_discovered(level, tile):
                continue
            ox, oy = corpse.x / TILE, corpse.y / TILE
            if abs(ox - px) > 17 or abs(oy - py) > 17:
                continue
            if not self.camera.in_view((ox, oy, 0.3), 0.9):
                continue
            mesh = build_model("corpse")
            if not active:
                base = mesh.faces[0].color if mesh.faces else (120, 90, 60)
                mesh = _lod_mesh("pile", base)
            world = [(ox + vx, oy + vy, vz) for vx, vy, vz in mesh.vertices]
            face_data = _mesh_face_data(mesh)
            start = len(faces)
            for face_index, face in enumerate(mesh.faces):
                verts = tuple(world[i] for i in face.indices)
                normal, local_center = face_data[face_index]
                center = (ox + local_center[0], oy + local_center[1], local_center[2])
                projected = self.camera.project_face(verts)
                if projected is None:
                    continue
                points, depth = projected
                faces.append((depth, points,
                              self._shade_dynamic(corpse, face_index, face.color,
                                                  normal, center, lights, fog, active,
                                                  0.0, depth)))
            if len(faces) > start:
                self._frame_groups.append((start, len(faces)))

    def _add_props(self, faces, level, player, lights, fog) -> None:
        px, py = player.x / TILE, player.y / TILE
        pieces: list[tuple] = []

        def append(owner, mesh, ox, oy, scale, tile, glow=0.0, lod="chest",
                   z_offset=0.0):
            active = self._tile_is_active(tile)
            if not active and not self._tile_is_discovered(level, tile):
                return
            if abs(ox - px) > 17 or abs(oy - py) > 17:
                return
            # Discovered/occluded legacy props use a two-box silhouette;
            # active-room props and regional assets keep their full mesh.
            if lod and not active:
                base = mesh.faces[0].color if mesh.faces else (120, 90, 60)
                mesh = _lod_mesh(lod, base)
            if mesh.faces:
                pieces.append((mesh, ox, oy, z_offset, scale, glow, bool(active)))

        for chest in level.chests:
            if getattr(chest, "consumed", False):
                # A mimic ate the chest: only the creature is left standing.
                continue
            tile = (int(chest.x // TILE), int(chest.y // TILE))
            mesh = facing_camera(build_model(chest_model(chest)))
            append(chest, mesh, chest.x / TILE, chest.y / TILE, 1.0, tile,
                   glow=0.18 if not chest.opened else 0.0, lod="chest")
        for pile in level.bone_piles:
            tile = (int(pile.x // TILE), int(pile.y // TILE))
            mesh = build_model("bone_pile")
            append(pile, mesh, pile.x / TILE, pile.y / TILE,
                   0.72 if pile.disturbed else 1.0, tile, glow=0.05, lod="pile")
        # The Ankh's green rucksack: closed with a soft green glow, opened as a
        # slumped sack after the hero empties it.
        for backpack in getattr(level, "backpacks", ()):
            tile = (int(backpack.x // TILE), int(backpack.y // TILE))
            mesh = build_model("green_backpack")
            append(backpack, mesh, backpack.x / TILE, backpack.y / TILE,
                   0.92 if backpack.opened else 1.0, tile,
                   glow=0.0 if backpack.opened else 0.24, lod="pile")
        # Barricades and short columns at wide openings (visual only).
        for tx, ty, kind, scale in getattr(level, "barricades", ()):
            if (kind == "barricade" and not self._asset_flags.get("barricade")
                    and level.zone.key in RA.ZONE_REGION):
                # Regional barricade (75 faces); never reduced to a far LOD.
                mesh = RA.barricade_mesh(level.zone.key, RA.variant_at(tx, ty))
                append((tx, ty, kind), mesh, tx + 0.5, ty + 0.5, scale,
                       (tx, ty), glow=0.04, lod=None)
                continue
            model = "barricade" if kind == "barricade" else "stone_column"
            append((tx, ty, kind), build_model(model), tx + 0.5, ty + 0.5,
                   scale, (tx, ty), glow=0.04, lod="pile")

        # Shop floor: the keeper behind his counter, the pedestals around him
        # and whatever is still unsold on top of them.
        shop = getattr(level, "shop", None)
        if shop:
            kx, ky = shop["keeper"]
            facing = shop.get("keeper_facing")
            if facing is None:
                door = shop.get("door") or getattr(level, "shop_door", None)
                if door is not None:
                    dx = (door[0] + 0.5) * TILE - kx
                    dy = (door[1] + 0.5) * TILE - ky
                    length = math.hypot(dx, dy) or 1.0
                    facing = (dx / length, dy / length)
                else:
                    facing = (0.0, 1.0)
            keeper_mesh = build_model("shopkeeper").rotated_z(
                entity_yaw("shopkeeper", facing))
            append(shop, keeper_mesh, kx / TILE, ky / TILE, 1.0,
                   (int(kx // TILE), int(ky // TILE)), glow=0.35, lod="pile")
            from game.data.items import item_visual
            for entry in shop.get("stock", ()):
                # Virtual second-hand entries (sold by the hero when no
                # pedestal was free) live only in the paged shop grid.
                if entry.get("x") is None or entry.get("y") is None:
                    continue
                # Local names must not reuse the caller's ``px``/``py``: the
                # ``append`` closure reads the hero's position from them.
                sx, sy = entry["x"] / TILE, entry["y"] / TILE
                tile = (int(sx), int(sy))
                append(entry, build_model("pedestal"), sx, sy, 1.0, tile,
                       glow=0.12, lod="pile")
                far_whip = not self._tile_is_active(tile)
                if entry.get("sold"):
                    # A sold ware is put out on a pedestal emptied by a
                    # purchase, so the keeper's second-hand stock is visible.
                    display = entry.get("display_key")
                    if not display:
                        continue
                    sprite = item_visual(display, player)
                    if far_whip:
                        sprite = whip_fx.lod_sprite(sprite) or sprite
                    mesh = build_model(sprite,
                                       item_display_color(display, player))
                    append(entry, mesh, sx, sy, 0.85, tile, glow=0.18,
                           lod="pile", z_offset=0.70)
                    continue
                stock_key = entry["key"]
                sprite = item_visual(stock_key, player)
                if far_whip:
                    sprite = whip_fx.lod_sprite(sprite) or sprite
                mesh = build_model(sprite,
                                   item_display_color(stock_key, player))
                append(entry, mesh, sx, sy, 0.85, tile, glow=0.22, lod="pile",
                       z_offset=0.70)
        if pieces:
            # They stand still: the joined arrays serve until one of them changes.
            if self._props_kept is None or self._props_kept[0] != pieces:
                placed, seen = [], []
                for mesh, ox, oy, z_offset, scale, glow, active in pieces:
                    verts, corners, counts, normals, centers, colors, own = _mesh_arrays(mesh)
                    place = np.array((ox, oy, z_offset))
                    placed.append((verts * scale + place, normals, centers * scale + place, corners,
                                   counts, colors, np.full(len(own), glow)))
                    seen.append(np.full(len(own), active))
                self._props_kept = (pieces, _join_pieces(placed), np.concatenate(seen),
                                    [len(piece[3]) for piece in placed])
            _same, joined, seen, sizes = self._props_kept
            start = len(faces)
            painted = self._add_solid(faces, *joined, lights, fog, seen)
            self._note_groups(start, painted, sizes)

    def _add_gates(self, faces, level, player, lights, fog) -> None:
        """Draw DM-300's sealing gates sliding smoothly into the ground.

        Every face is clipped against the floor plane z = 0, so no part of
        the gate can ever render below the ground.  Motion uses the exact
        continuous sink value (not 8 coarse steps) for an even descent.
        """
        gate_tiles = getattr(level, "boss_gate_tiles", ()) or ()
        sink = float(getattr(level, "gate_sink", 0.0) or 0.0)
        leftover = len(gate_tiles)
        if not (gate_tiles and getattr(level, "exit_locked", False)
                and sink < 1.0):
            finished = bool(sink >= 1.0 or not getattr(level, "exit_locked", False))
            self.last_gate_clip_info = {
                "active": False, "finished": finished, "gate_sink": sink,
                "floor_clip_z": 0.0, "min_visible_z": 0.0,
                "visible_faces": 0, "clipped_faces": 0,
                "underground_faces": 0, "underground_geometry_visible": 0,
                "leftover_blocks": leftover, "gates_remaining": leftover,
                "colliders_remaining": leftover,
                "ok": (sink >= 1.0 and leftover == 0) if finished else True,
            }
            return
        cam = self.camera
        flags = tuple((self._tile_is_active(t),
                       self._tile_is_discovered(level, t))
                      for t in gate_tiles)
        px, py = player.x / TILE, player.y / TILE
        mesh = _dm300_prop_mesh("gate")
        z_off = -2.6 * sink
        shade_dynamic = self._shade_dynamic
        project = cam.project_face
        clipped_count = 0
        underground_faces = 0
        underground_visible = 0
        min_visible_z = None
        visible_count = 0
        tiles = tuple(gate_tiles)
        if np is not None:
            arrays = _DM300_GATE_ARRAYS
            if arrays is None:
                face_data = _mesh_face_data(mesh)
                colors = tuple(face.color for face in mesh.faces)
                V = np.asarray(mesh.vertices, dtype=np.float64)
                F = np.asarray([face.indices for face in mesh.faces],
                               dtype=np.int32)
                NRM = np.asarray([item[0] for item in face_data],
                                 dtype=np.float64)
                LC = np.asarray([item[1] for item in face_data],
                                dtype=np.float64)
                arrays = (V, F, NRM, LC, colors,
                          tuple(tuple(v) for v in mesh.vertices),
                          tuple(tuple(n) for n in NRM.tolist()),
                          tuple(tuple(c) for c in LC.tolist()),
                          F.tolist())
                globals()["_DM300_GATE_ARRAYS"] = arrays
            V, F, NRM, LC, colors, local_verts, nrm_list, lc_list, F_list = arrays
            offsets = np.asarray([(t[0] + 0.5, t[1] + 0.5, z_off)
                                  for t in tiles], dtype=np.float64)
            Vw = V[None, :, :] + offsets[:, None, :]
            cpx, cpy, cpz = cam._position
            dx = Vw[:, :, 0] - cpx
            dy = Vw[:, :, 1] - cpy
            dz = Vw[:, :, 2] - cpz
            lx, ly, lz = cam._look
            rx, ry, rz = cam._right
            ux, uy, uz = cam._up
            focal = cam._focal
            depths = dx * lx + dy * ly + dz * lz
            near_vert = depths > NEAR
            safe = np.where(near_vert, depths, 1.0)
            sx = (cam.center_x + (dx * rx + dy * ry + dz * rz)
                  / safe * focal).astype(np.int32).tolist()
            sy = (cam.center_y - (dx * ux + dy * uy + dz * uz)
                  / safe * focal).astype(np.int32).tolist()
            face_depth = depths[:, F].mean(axis=2).tolist()
            near_face = near_vert[:, F].all(axis=2).tolist()
            zfaces = Vw[:, :, 2][:, F]
            minz = zfaces.min(axis=2).tolist()
            maxz = zfaces.max(axis=2).tolist()
            centers = LC[None, :, :] + offsets[:, None, :]
            to_cam = np.asarray([cpx, cpy, cpz])[None, None, :] - centers
            front = ((to_cam * NRM[None, :, :]).sum(axis=2) > 0.0).tolist()
            face_count = len(F_list)
            for ti, tile in enumerate(tiles):
                tx, ty = tile
                ox, oy = tx + 0.5, ty + 0.5
                tile_faces: list = []
                active, discovered = flags[ti]
                if (abs(ox - px) <= 17 and abs(oy - py) <= 17
                        and (active or discovered)):
                    sxl = sx[ti]
                    syl = sy[ti]
                    front_t = front[ti]
                    minz_t = minz[ti]
                    maxz_t = maxz[ti]
                    depth_t = face_depth[ti]
                    near_t = near_face[ti]
                    for face_index in range(face_count):
                        mx = maxz_t[face_index]
                        if mx <= 0.0:
                            underground_faces += 1
                            continue
                        if not front_t[face_index]:
                            continue
                        mn = minz_t[face_index]
                        if mn >= 0.0:
                            if not near_t[face_index]:
                                continue
                            idx4 = F_list[face_index]
                            points = [
                                (sxl[idx4[0]], syl[idx4[0]]),
                                (sxl[idx4[1]], syl[idx4[1]]),
                                (sxl[idx4[2]], syl[idx4[2]]),
                                (sxl[idx4[3]], syl[idx4[3]]),
                            ]
                            depth = depth_t[face_index]
                            lc = lc_list[face_index]
                            center = (ox + lc[0], oy + lc[1], lc[2] + z_off)
                        else:
                            raw = [(ox + local_verts[i][0],
                                    oy + local_verts[i][1],
                                    local_verts[i][2] + z_off)
                                   for i in F_list[face_index]]
                            verts = _clip_polygon_z(raw, 0.0)
                            if len(verts) < 3:
                                underground_faces += 1
                                continue
                            clipped_count += 1
                            if any(v[2] < -1e-6 for v in verts):
                                underground_visible += 1
                            nv = len(verts)
                            sx_ = sy_ = sz_ = 0.0
                            mn2 = 0.0
                            for v_i, v in enumerate(verts):
                                sx_ += v[0]
                                sy_ += v[1]
                                sz_ += v[2]
                                if v_i == 0 or v[2] < mn2:
                                    mn2 = v[2]
                            center = (sx_ / nv, sy_ / nv, sz_ / nv)
                            mn = mn2
                            projected = project(verts)
                            if projected is None:
                                continue
                            points, depth = projected
                        if min_visible_z is None or mn < min_visible_z:
                            min_visible_z = mn
                        color = shade_dynamic(
                            tile, face_index, colors[face_index],
                            nrm_list[face_index], center, lights,
                            fog, active, 0.05, depth)
                        tile_faces.append((depth, points, color))
                        visible_count += 1
                if tile_faces:
                    start = len(faces)
                    faces.extend(tile_faces)
                    self._frame_groups.append((start, len(faces)))
        else:
            face_data = _mesh_face_data(mesh)
            for ti, tile in enumerate(tiles):
                tx, ty = tile
                ox, oy = tx + 0.5, ty + 0.5
                tile_faces = []
                active, discovered = flags[ti]
                if (abs(ox - px) <= 17 and abs(oy - py) <= 17
                        and (active or discovered)):
                    world = [(ox + vx, oy + vy, vz + z_off)
                             for vx, vy, vz in mesh.vertices]
                    for face_index, face in enumerate(mesh.faces):
                        verts = _clip_polygon_z(
                            tuple(world[i] for i in face.indices), 0.0)
                        if len(verts) < 3:
                            underground_faces += 1
                            continue
                        clipped_count += 1
                        if any(v[2] < -1e-6 for v in verts):
                            underground_visible += 1
                        low_z = min(v[2] for v in verts)
                        if min_visible_z is None or low_z < min_visible_z:
                            min_visible_z = low_z
                        projected = project(verts)
                        if projected is None:
                            continue
                        points, depth = projected
                        normal, local_center = face_data[face_index]
                        center = (ox + local_center[0], oy + local_center[1],
                                  local_center[2] + z_off)
                        color = shade_dynamic(
                            tile, face_index, face.color, normal, center,
                            lights, fog, active, 0.05, depth)
                        tile_faces.append((depth, points, color))
                        visible_count += 1
                if tile_faces:
                    start = len(faces)
                    faces.extend(tile_faces)
                    self._frame_groups.append((start, len(faces)))
        if min_visible_z is None:
            min_visible_z = 0.0
        self.last_gate_clip_info = {
            "active": True, "finished": False, "gate_sink": sink,
            "floor_clip_z": 0.0, "min_visible_z": min_visible_z,
            "visible_faces": visible_count, "clipped_faces": clipped_count,
            "underground_faces": underground_faces,
            "underground_geometry_visible": underground_visible,
            "leftover_blocks": leftover, "gates_remaining": leftover,
            "colliders_remaining": leftover,
            "ok": min_visible_z >= -1e-6 and underground_visible == 0,
        }

    def _draw_move_marker(self, surface, marker) -> None:
        """The click-to-move target cross, turned 45 degrees on the ground.

        Both arms lie on the floor plane and are rotated by deg_to_rad(45),
        so the green cross reads as an X aligned with the isometric tiles
        instead of a flat plus painted over the 3D scene.
        """
        x, y = marker
        center = self.camera.project((x / TILE, y / TILE, 0.035))
        if center is None:
            return
        cx, cy = int(center[0]), int(center[1])
        angle = math.radians(45.0)
        reach = 0.48
        ends = []
        for offset in (0.0, math.pi / 2):
            for sign in (-1, 1):
                ox = math.cos(angle + offset) * reach * sign
                oy = math.sin(angle + offset) * reach * sign
                projected = self.camera.project((x / TILE + ox, y / TILE + oy, 0.035))
                if projected is None:
                    return
                ends.append((int(projected[0]), int(projected[1])))
        pulse = 0.75 + 0.25 * math.sin(self.time * 6.0)
        outer = tuple(int(c * pulse) for c in (24, 190, 64))
        inner = (176, 255, 178)
        for index in (0, 2):
            start = ends[index]
            end = ends[index + 1]
            pygame.draw.line(surface, outer, start, end, 9)
            pygame.draw.line(surface, inner, start, end, 3)
        pygame.draw.circle(surface, (120, 255, 140), (cx, cy), 4)
        pygame.draw.circle(surface, (40, 210, 80), (cx, cy), 12, 1)

    def _add_traps(self, faces, level, player, lights, fog) -> None:
        """Draw each trap as a flat, forged 3D floor mechanism.

        All 31 types share the low iron/stone frame from ``trap_models.py`` and
        add a unique emblem.  The three states are unmistakable:
        ``undiscovered`` sinks into the floor (dim, no glow), ``discovered``
        pulses softly, and ``triggered`` flashes hard while its timer runs.
        """
        px, py = player.x / TILE, player.y / TILE
        camera = self.camera
        camera._ensure()
        groups = {True: [], False: []}          # by visibility
        fight = getattr(level, "tengu_fight", None)
        for trap in (*level.traps, *(fight.shown_traps(player) if fight else ())):
            tile = (int(trap.x // TILE), int(trap.y // TILE))
            active = self._tile_is_active(tile)
            if not active and not self._tile_is_discovered(level, tile):
                continue
            ox, oy = trap.x / TILE, trap.y / TILE
            if abs(ox - px) > 9 or abs(oy - py) > 9:
                continue
            if not camera.in_view((ox, oy, 0.25), 0.6):
                continue
            state = trap.state
            if state == "undiscovered":
                # Barely lifted, dim and without glow: part of the floor.
                lift, dim, glow = 0.72, 0.58, -0.24
            elif state == "discovered":
                lift, dim = 1.0, 1.0
                glow = 0.20 + 0.10 * math.sin(self.time * 4.0 + ox + oy)
            else:  # triggered
                lift = 1.0
                flash = max(0.0, trap.trigger_anim / 0.75)
                dim = 1.0 if flash else 0.86
                glow = 1.9 * flash if flash else -0.08
            groups[bool(active)].append((trap, lift, dim, glow))
        shown = groups[True] + groups[False]
        if shown:
            self._paint_traps(faces, shown, len(groups[True]), lights, fog)

    def _paint_traps(self, faces, traps, in_sight: int, lights, fog) -> None:
        """All traps in a single pass, the ``in_sight`` ones first."""
        from game.data.traps import REGION_FRAMES, TRAP_TYPES, TRAP_YAW, trap_color
        from game.render3d.boss_models import dart_trap
        from game.render3d.trap_models import FRAME_FACES

        # The geometry only changes when a trap comes in sight or is found.
        key = tuple((id(trap), lift) for trap, lift, _dim, _glow in traps)
        cached = self._trap_cache
        if cached is None or cached[0] != key:
            pieces, hidden = [], []
            for trap, lift, _dim, _glow in traps:
                look = getattr(trap, "tengu_look", None)
                mesh = dart_trap(look) if look is not None else \
                    build_model(f"trap_{trap.key}", trap_color(trap.key))
                # A per-trap yaw derived from the key and its tile keeps a room
                # of identical mechanisms from looking stamped.
                tx, ty = int(trap.x / TILE), int(trap.y / TILE)
                yaw = TRAP_YAW.get(trap.key, 0.0) + (tx * 7 + ty * 3) * 0.41
                ca, sa = math.cos(yaw), math.sin(yaw)
                turn = np.array(((ca, sa, 0.0), (-sa, ca, 0.0), (0.0, 0.0, 1.0)))
                verts, corners, counts, normals, centers, colors, glow = _mesh_arrays(mesh)
                if look is None and trap.key in TRAP_TYPES:
                    # The frame is made of what the region builds with.
                    stone, share = REGION_FRAMES[self._static_level.zone.key]
                    colors = colors.copy()
                    frame = colors[:FRAME_FACES]
                    tone = frame.mean(axis=1, keepdims=True) / 78.0
                    frame += (np.minimum(255.0, np.array(stone) * tone) - frame) * share
                place = (trap.x / TILE, trap.y / TILE, 0.0)
                backs = self._trap_backs.get(id(mesh))
                if backs is None or backs[0] is not mesh:
                    hides = _hidden_backs(verts, corners, counts, normals, centers)
                    # The camera is always above: undersides never show.
                    kept = ~hides | (normals[:, 2] > -0.99)
                    backs = self._trap_backs[id(mesh)] = (mesh, hides[kept], kept)
                hidden.append(backs[1])
                corners, counts, normals, centers, colors, glow = (
                    part[backs[2]] for part in (corners, counts, normals, centers,
                                                colors, glow))
                pieces.append((verts @ turn * (1.0, 1.0, lift) + place, normals @ turn,
                               centers @ turn * (1.0, 1.0, lift) + place,
                               corners, counts, colors, glow))
            # The trap objects are kept so that an id cannot be reused.
            cached = (key, _join_pieces(pieces), [len(piece[3]) for piece in pieces],
                      np.concatenate(hidden), [trap for trap, *_rest in traps])
            self._trap_cache = cached
        world, normals, centers, corners, counts, colors, _glow = cached[1]
        sizes = cached[2]
        dims = np.repeat([dim for _t, _l, dim, _g in traps], sizes)
        glows = np.repeat([glow for *_rest, glow in traps], sizes)
        start = len(faces)
        painted = self._add_solid(faces, world, normals, centers, corners, counts,
                                  colors * dims[:, None], glows, lights, fog,
                                  np.arange(len(dims)) < sum(sizes[:in_sight]),
                                  cull=cached[3])
        self._note_groups(start, painted, sizes)

    # ------------------------------------------------------------------
    # 2D overlays for gameplay clarity
    # ------------------------------------------------------------------
    def _draw_fire_smoke(self, surface, level, player) -> None:
        """Restrained smoke: two soft puffs per burning source, no wall of fog.

        The puffs rise a couple of tiles, widen slowly and fade into the zone
        fog colour; nothing is drawn for sources the hero has not discovered.
        """
        px, py = player.x / TILE, player.y / TILE
        fog = level.zone.fog
        sources: list[tuple[float, float, float]] = []
        for shelf in getattr(level, "bookshelves", ()):
            if shelf.burning > 0 and (shelf.tx, shelf.ty) in level.explored:
                wx, wy = shelf.world
                sources.append((wx / TILE, wy / TILE, 1.30))
        for veg in getattr(level, "vegetation", ()):
            if veg.burning > 0 and (veg.tx, veg.ty) in level.explored:
                sources.append((veg.tx + 0.5, veg.ty + 0.5, 0.80))
        for sx, sy, base_z in sources:
            if abs(sx - px) > 12 or abs(sy - py) > 12:
                continue
            for index in range(2):
                phase = (self.time * (0.55 + 0.12 * index) + index * 0.5) % 1.0
                z = base_z + phase * 1.05
                point = self.camera.project((sx, sy, z))
                if point is None:
                    continue
                radius = int(2 + phase * 5 + index)
                tint = mix(fog, (150, 146, 138), 0.28 + 0.20 * phase)
                pygame.draw.circle(surface, tint,
                                   (int(point[0]), int(point[1])), radius)

    def _draw_quakes(self, surface, level, engine) -> None:
        """Dust rings and rising grit for DM-300's ground slams."""
        for quake in getattr(engine, "quakes", ()):
            if not level.is_visible_px(quake["x"], quake["y"]):
                continue
            life = max(0.01, float(quake.get("life", 0.7)))
            age = float(quake.get("age", 0.0)) - float(quake.get("delay", 0.0))
            if age < 0.0:
                continue
            progress = min(1.0, age / life)
            fade = max(0.0, 1.0 - progress)
            line_width = int(quake.get("width", 2))
            color = tuple(int(c * (0.45 + 0.55 * fade))
                          for c in quake.get("color", (206, 170, 96)))
            base = float(quake.get("radius", 2.4 * TILE)) / TILE
            radius = base * (0.28 + 0.95 * progress)
            points = []
            for index in range(26):
                angle = math.tau * index / 26
                projected = self.camera.project((
                    quake["x"] / TILE + math.cos(angle) * radius,
                    quake["y"] / TILE + math.sin(angle) * radius,
                    0.035))
                if projected is None:
                    points = []
                    break
                points.append((int(projected[0]), int(projected[1])))
            if len(points) >= 3:
                pygame.draw.lines(surface, color, True, points, line_width)
                inner = []
                for index in range(26):
                    angle = math.tau * index / 26
                    projected = self.camera.project((
                        quake["x"] / TILE + math.cos(angle) * radius * 0.55,
                        quake["y"] / TILE + math.sin(angle) * radius * 0.55,
                        0.04))
                    if projected is None:
                        inner = []
                        break
                    inner.append((int(projected[0]), int(projected[1])))
                if len(inner) >= 3:
                    pygame.draw.lines(surface, color, True, inner, 1)
            for index in range(7):
                angle = math.tau * index / 7 + progress * 1.2
                height = 0.08 + progress * 0.55
                point = self.camera.project((
                    quake["x"] / TILE + math.cos(angle) * radius * 0.8,
                    quake["y"] / TILE + math.sin(angle) * radius * 0.8,
                    height))
                if point is None:
                    continue
                size = max(1, int(4 * fade) + 1)
                pygame.draw.circle(surface, color, (int(point[0]), int(point[1])),
                                   size)

    def _draw_ankh_rain(self, surface, level, engine) -> None:
        """Golden rain and sparkles around an Ankh revival."""
        if getattr(engine, "ankh_rain_timer", 0.0) <= 0.0:
            return
        x, y = getattr(engine, "ankh_rain_pos", (0.0, 0.0))
        if not level.is_visible_px(x, y):
            return
        strength = min(1.0, engine.ankh_rain_timer / 1.2)
        for index in range(30):
            phase = (self.time * 1.7 + index / 30.0) % 1.0
            angle = index * 2.399 + self.time * 0.4
            radius = 0.25 + 1.15 * ((index * 37) % 11) / 10.0
            z = 2.6 * (1.0 - phase) + 0.10
            point = self.camera.project((
                x / TILE + math.cos(angle) * radius,
                y / TILE + math.sin(angle) * radius, z))
            if point is None:
                continue
            color = (255, 226, 132) if index % 3 else (255, 248, 206)
            color = tuple(int(c * (0.55 + 0.45 * strength)) for c in color)
            length = max(2, int(10 * strength))
            pygame.draw.line(surface, color, (int(point[0]), int(point[1])),
                             (int(point[0]), int(point[1]) + length), 2)
            if index % 4 == 0 and phase < 0.35:
                pygame.draw.circle(surface, (255, 244, 190),
                                   (int(point[0]), int(point[1])), 2)

    def _fx_overlay_surface(self, surface, used=None):
        """Reusable SRCALPHA overlay for short-lived 3D pickup/revive FX."""
        overlay = getattr(self, "_fx_overlay", None)
        if overlay is None or overlay.get_size() != surface.get_size():
            overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            self._fx_overlay = overlay
        overlay.fill((0, 0, 0, 0), (0, 0, *(used or surface.get_size())))
        return overlay

    def _draw_fx_model(self, surface, sprite: str, wx: float, wy: float,
                       wz: float, scale: float, alpha: float,
                       rotation: float = 0.0, color=None) -> None:
        """Project one cached 3D mesh at tile coords (wx, wy) + height wz."""
        if alpha <= 0.01:
            return
        mesh = build_model(sprite) if color is None else build_model(sprite, color)
        verts, corners, counts, _normals, _centers, colors, glow = _mesh_arrays(mesh)
        cos_r, sin_r = math.cos(rotation), math.sin(rotation)
        camera = self.camera
        camera._ensure()
        world = verts @ np.array(((cos_r, sin_r, 0.0), (-sin_r, cos_r, 0.0),
                                  (0.0, 0.0, 1.0))) * scale + (wx, wy, wz)
        seen = (world - camera._position) @ np.array(
            (camera._look, camera._right, camera._up)).T
        near = seen[:, 0] > NEAR
        zoom = camera._focal / np.where(near, seen[:, 0], 1.0)
        screen = np.stack((camera.center_x + seen[:, 1] * zoom,
                           camera.center_y - seen[:, 2] * zoom), axis=1).astype(np.int32)
        shown = np.flatnonzero(near[corners].all(axis=1))
        if not len(shown):
            return
        points = screen[corners[shown]]
        low, high = points.min(axis=(0, 1)).tolist(), points.max(axis=(0, 1)).tolist()
        area = pygame.Rect(low[0], low[1], high[0] - low[0] + 1,
                           high[1] - low[1] + 1).clip(surface.get_rect())
        if area.width <= 0 or area.height <= 0:
            return
        held = np.arange(corners.shape[1]) < counts[shown][:, None]
        depth = (seen[:, 0][corners[shown]] * held).sum(axis=1) / counts[shown]
        order = np.argsort(-depth, kind="stable")
        shown, points = shown[order], points[order] - area.topleft
        shine = glow[shown][:, None]
        tint = np.minimum(255, (colors[shown] * (0.78 + 0.22 * np.minimum(1.0, shine + 0.35))
                                + 46 * shine).astype(np.int32))
        a = max(0, min(255, int(255 * alpha)))
        # Painted on a transparent sheet first, so its own faces never blend.
        overlay = self._fx_overlay_surface(surface, area.size)
        for color, outline in zip(tint.tolist(), points.tolist()):
            pygame.draw.polygon(overlay, (*color, a), outline)
        surface.blit(overlay, area.topleft, (0, 0, *area.size))

    def _draw_dojo_props(self, surface, level, engine) -> None:
        """Dojo keeper NPC + light supply containers (no physical racks)."""
        # Step 6.1/6.2: the mass weapon-rack army is gone.  Only the shopkeeper
        # model and the four pooled supply containers stay on the floor.
        camera = self.camera
        props = []
        keeper = getattr(level, "dojo_shopkeeper", None)
        if keeper is not None:
            wx, wy = keeper.x / TILE, keeper.y / TILE
            if camera.in_view((wx, wy, 0.7), 1.2):
                props.append(("shopkeeper", wx, wy, 0.0, 1.0, 1.0))
        # Dojo supply containers: chests, barrels, crates and urns (one item each).
        for container in getattr(level, "dojo_containers", ()):
            wx, wy = container.x / TILE, container.y / TILE
            if not camera.in_view((wx, wy, 0.4), 1.2):
                continue
            kind = getattr(container, "kind", "chest")
            opened = bool(getattr(container, "opened", False))
            if kind == "chest":
                model = "chest_open" if opened else "chest"
                alpha = 1.0
            else:
                model = kind if kind in ("barrel", "urn", "crate") else "chest"
                alpha = 0.72 if opened else 1.0
            props.append((model, wx, wy, 0.0, 1.0, alpha))
        # These props never animate: with a still camera and unchanged open
        # state, reuse the composed image instead of projecting ~1000 faces
        # per frame (about 9 ms at 1280x720).
        cam_key = (
            surface.get_size(), camera.viewport_w, camera.viewport_h,
            self.render_scale,
            tuple(round(v, 6) for v in camera._position),
            tuple(round(v, 6) for v in camera._look),
            tuple(round(v, 6) for v in camera._right),
            tuple(round(v, 6) for v in camera._up),
            round(camera._focal, 6), round(camera.center_x, 6),
            round(camera.center_y, 6),
        )
        prop_key = tuple(
            (model, round(wx, 4), round(wy, 4), round(wz, 4),
             round(scale, 4), round(alpha, 4))
            for model, wx, wy, wz, scale, alpha in props
        )
        key = (id(level), cam_key, prop_key)
        cached = self._dojo_props_cache
        if cached is not None and cached[0] == key:
            if cached[1] is not None:
                surface.blit(cached[1], cached[2])
            return
        if not props:
            self._dojo_props_cache = (key, None, (0, 0))
            return
        layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        for model, wx, wy, wz, scale, alpha in props:
            self._draw_fx_model(layer, model, wx, wy, wz, scale, alpha)
        bounds = layer.get_bounding_rect(min_alpha=1)
        if bounds.width > 0 and bounds.height > 0:
            patch = layer.subsurface(bounds).copy()
            origin = bounds.topleft
        else:
            patch = None
            origin = (0, 0)
        self._dojo_props_cache = (key, patch, origin)
        if patch is not None:
            surface.blit(patch, origin)

    def _draw_chasm_falls(self, surface, level, engine) -> None:
        """Chasm fall animation: shrink, drop, rotation, dust puff, fade."""
        falls = getattr(level, "chasm_falls", None)
        if not falls:
            return
        player = getattr(engine, "player", None)
        from game.data.items import item_display_color, item_visual
        for record in list(falls):
            key = record.get("key", "")
            age = float(record.get("age", 0.0))
            life = max(0.05, float(record.get("life", 0.9)))
            t = max(0.0, min(1.0, age / life))
            wx = float(record.get("x", 0.0)) / TILE
            wy = float(record.get("y", 0.0)) / TILE
            try:
                sprite = item_visual(key, player)
            except Exception:
                sprite = "item_lod"
            if not isinstance(sprite, str) or not sprite:
                sprite = "item_lod"
            # Shadow shrinks and fades under the falling item.
            shadow = self.camera.project((wx, wy, 0.03))
            if shadow is not None:
                radius = max(2, int((16 - 10 * t) * self.render_scale))
                color = (int(26 * (1.0 - t)), int(22 * (1.0 - t)),
                         int(18 * (1.0 - t)))
                pygame.draw.ellipse(surface, color,
                                    (int(shadow[0]) - radius * 2,
                                     int(shadow[1]) - radius // 2,
                                     radius * 4, max(2, radius)))
            scale = max(0.22, 1.0 - 0.62 * t)
            wz = 0.18 - 1.55 * (t * t)
            alpha = max(0.0, 1.0 - t * t)
            self._draw_fx_model(surface, sprite, wx, wy, wz, scale, alpha,
                                rotation=t * 2.8)
            # Dust puff rising from the lip of the chasm.
            dust = self.camera.project((wx, wy, 0.10 + 0.22 * t))
            if dust is not None and t < 0.75:
                overlay = self._fx_overlay_surface(surface)
                fade = int(150 * (1.0 - t / 0.75))
                for index in range(4):
                    angle = index * 1.5708 + 0.4
                    dx = math.cos(angle) * (4 + 10 * t)
                    dy = math.sin(angle) * (2 + 5 * t)
                    r = 2 + int(4 * t)
                    pygame.draw.circle(overlay, (176, 164, 146, fade),
                                       (int(dust[0] + dx), int(dust[1] + dy)), r)
                surface.blit(overlay, (0, 0))

    def _draw_dewdrop_fx(self, surface, level, engine) -> None:
        """Collected Dewdrops float up; floor Dewdrops stay visible."""
        floor_drops = getattr(level, "floor_dewdrops", None)
        if floor_drops:
            pulse = 0.75 + 0.25 * math.sin(self.time * 4.0)
            for item in floor_drops:
                wx = float(item.get("tx", 0)) + 0.5
                wy = float(item.get("ty", 0)) + 0.5
                if (int(wx), int(wy)) not in level.explored:
                    continue
                variant = max(0, min(2, int(item.get("variant", 0))))
                self._draw_fx_model(surface, f"dewdrop_{variant + 1}", wx, wy,
                                    0.22, 0.9, 0.65 + 0.35 * pulse)
                point = self.camera.project((wx, wy, 0.42))
                if point is not None:
                    pygame.draw.circle(surface, (190, 244, 252),
                                       (int(point[0]), int(point[1])), 2)
        effects = getattr(engine, "dewdrop_fx", None)
        if not effects:
            return
        for effect in effects:
            x, y = effect.get("x", 0.0), effect.get("y", 0.0)
            if not level.is_visible_px(x, y):
                continue
            age = float(effect.get("age", 0.0))
            life = max(0.05, float(effect.get("life", 0.55)))
            t = max(0.0, min(1.0, age / life))
            alpha = 1.0 - t * t
            wx, wy = x / TILE, y / TILE
            z = 0.35 + 1.05 * t
            variant = max(0, min(2, int(effect.get("variant", 0))))
            self._draw_fx_model(surface, f"dewdrop_{variant + 1}", wx, wy,
                                z, 1.0, alpha)
            if t < 0.65:
                point = self.camera.project((wx, wy, z + 0.1))
                if point is not None:
                    pygame.draw.circle(surface, (226, 250, 255),
                                       (int(point[0]), int(point[1])), 2)

    def _draw_blessed_ankh_fx(self, surface, level, engine) -> None:
        """Rising Blessed Ankh above the hero's head: 2 s float and fade."""
        effect = getattr(engine, "blessed_ankh_fx", None)
        if effect is None:
            return
        x, y = float(effect.get("x", 0.0)), float(effect.get("y", 0.0))
        if not level.is_visible_px(x, y):
            return
        age = float(effect.get("age", 0.0))
        life = max(0.05, float(effect.get("life", 2.0)))
        t = max(0.0, min(1.0, age / life))
        rise = float(effect.get("rise_tiles", 1.9))
        alpha = 1.0 - t * t
        wx, wy = x / TILE, y / TILE
        z = 1.45 + rise * t
        pulse = 0.88 + 0.12 * math.sin(self.time * 12.0)
        # Luminous white/gold particles drifting around the rising Ankh.
        for index in range(16):
            phase = (t * 1.7 + index / 16.0) % 1.0
            angle = index * 2.399 + self.time * 1.1
            radius = 0.16 + 0.40 * ((index * 7) % 5) / 4.0
            p = self.camera.project((
                wx + math.cos(angle) * radius,
                wy + math.sin(angle) * radius,
                z + 0.20 + phase * 0.95))
            if p is None:
                continue
            strength = alpha * (1.0 - phase)
            if strength <= 0.05:
                continue
            col = ((255, 252, 232) if index % 2
                   else (255, 230, 154))
            col = tuple(int(c * (0.55 + 0.45 * strength)) for c in col)
            pygame.draw.circle(surface, col, (int(p[0]), int(p[1])),
                               2 if phase < 0.5 else 1)
        self._draw_fx_model(surface, "item_ankh_blessed", wx, wy, z,
                            1.25 * pulse, alpha)

    def _draw_well_particles(self, surface, level) -> None:
        """Red '+' motes float up from a healing well that still has power."""
        well = getattr(level, "well", None)
        if well is None or getattr(level, "well_used", False):
            return
        if (int(well[0] // TILE), int(well[1] // TILE)) not in level.visible:
            return
        for index in range(6):
            phase = (self.time * 0.55 + index / 6.0) % 1.0
            angle = math.tau * (index / 6.0) + self.time * 0.6
            radius = 0.30 + 0.10 * math.sin(self.time * 1.7 + index)
            point = self.camera.project((well[0] / TILE + math.cos(angle) * radius,
                                         well[1] / TILE + math.sin(angle) * radius,
                                         0.42 + phase * 0.85))
            if point is None:
                continue
            cx, cy = int(point[0]), int(point[1])
            size = max(2, int(6 - 3 * phase))
            if level.well_kind == "wisdom":
                T.text(surface, "?", (cx, cy - 16), 28 - int(6 * phase),
                       (96, 168, 255) if phase < 0.6 else (150, 200, 255), bold=True,
                       align="center")
                continue
            color = (236, 74, 78) if phase < 0.5 else (196, 44, 52)
            pygame.draw.line(surface, color, (cx - size, cy), (cx + size, cy), 2)
            pygame.draw.line(surface, color, (cx, cy - size), (cx, cy + size), 2)

    def _draw_chasm_particles(self, surface, level, player) -> None:
        """Tiny grey motes drifting up out of every chasm near the hero.

        They rise slowly, fade as they climb and vanish exactly at the ceiling
        line.  Only the nearest handful of chasm tiles are processed, which
        keeps the effect cheap enough for the 40+ FPS target.
        """
        px, py = player.x / TILE, player.y / TILE
        drawn_tiles = 0
        for ty in range(int(py) - 8, int(py) + 9):
            if drawn_tiles >= 12:
                break
            for tx in range(int(px) - 8, int(px) + 9):
                if drawn_tiles >= 12:
                    break
                if level.tile(tx, ty) != CHASM:
                    continue
                if (tx, ty) not in level.visible:
                    continue
                drawn_tiles += 1
                for index in range(3):
                    phase = (self.time * 0.16 + index / 3.0 +
                             ((tx * 7 + ty * 11) % 10) / 10.0) % 1.0
                    ox = 0.18 * math.sin(self.time * 0.8 + index * 2.1 + tx)
                    oy = 0.18 * math.cos(self.time * 0.7 + index * 1.7 + ty)
                    z = 0.05 + phase * 1.28
                    projected = self.camera.project((tx + 0.5 + ox, ty + 0.5 + oy, z))
                    if projected is None:
                        continue
                    x, y = int(projected[0]), int(projected[1])
                    fade = max(0.0, 1.0 - phase)
                    if fade <= 0.04:
                        continue
                    tone = int(96 + 96 * fade)
                    color = (tone, tone, min(255, tone + 6))
                    size = 2 if phase < 0.5 else 1
                    surface.fill(color, pygame.Rect(x, y, size, size))

    def _draw_heal_effects(self, surface, engine) -> None:
        """Red '+' motes rising around a healed creature, then fading out."""
        budget = 14     # hard cap on plus-signs per frame (heal effects stack)
        for burst in getattr(engine, "heal_bursts", ()):
            if budget <= 0:
                break
            progress = burst.progress
            fade = max(0.0, 1.0 - progress)
            if fade <= 0.02:
                continue
            base_z = 0.65 + progress * 0.95
            count = min(budget, 3 + int(2 * min(2.0, burst.strength)))
            budget -= count
            for index in range(count):
                angle = math.tau * index / count + progress * 0.6
                radius = 0.34 + 0.10 * math.sin(progress * 4.0 + index)
                z = base_z + 0.10 * math.sin(index * 1.3 + progress * 3.0)
                projected = self.camera.project((
                    burst.x / TILE + math.cos(angle) * radius,
                    burst.y / TILE + math.sin(angle) * radius, z))
                if projected is None:
                    continue
                x, y = int(projected[0]), int(projected[1])
                color = tuple(int(c * (0.45 + 0.55 * fade)) for c in (244, 76, 86))
                size = max(2, int(5 * fade) + 1)
                pygame.draw.line(surface, color, (x - size, y), (x + size, y), 2)
                pygame.draw.line(surface, color, (x, y - size), (x, y + size), 2)
                if fade > 0.55:
                    pygame.draw.circle(surface, (255, 150, 150), (x, y), 1)

    def _draw_level_up_stars(self, surface, level, engine) -> None:
        """Big yellow five-pointed star: rises from the hero, spins, fades."""
        for effect in getattr(engine, "level_up_fx", ()):
            if not level.is_visible_px(effect["x"], effect["y"]):
                continue
            age = float(effect.get("age", 0.0))
            life = max(0.01, float(effect.get("life", 2.0)))
            progress = max(0.0, min(1.0, age / life))
            alpha = int(255 * max(0.0, 1.0 - progress))
            if alpha <= 3:
                continue
            # Start at the hero's centre and climb about two tiles in 2 s.
            ex = float(effect["x"]) / TILE
            ey = float(effect["y"]) / TILE
            projected = self.camera.project((ex, ey, 0.55 + 2.0 * progress))
            if projected is None:
                continue
            # Large star with a soft golden halo; medium-slow spin.
            radius = int(40 + 8 * math.sin(progress * math.pi))
            angle = -math.pi / 2 + age * 1.6
            extent = radius + 14
            layer = pygame.Surface((extent * 2, extent * 2), pygame.SRCALPHA)
            points = []
            for index in range(10):
                r = radius if index % 2 == 0 else radius * 0.44
                theta = angle + index * math.tau / 10.0
                points.append((extent + math.cos(theta) * r,
                               extent + math.sin(theta) * r))
            pygame.draw.circle(layer, (255, 214, 64, max(0, alpha // 5)),
                               (extent, extent), radius + 10)
            pygame.draw.polygon(layer, (255, 214, 64, alpha), points)
            pygame.draw.polygon(layer, (255, 248, 190, alpha), points, 2)
            surface.blit(layer, (int(projected[0]) - extent,
                                 int(projected[1]) - extent))

    def _draw_curse_effects(self, surface, engine, player) -> None:
        """Black curse smoke sinking into the hero, white smoke leaving it.

        Both effects live on the engine (``curse_fx``) and last 1-2 seconds;
        the black version converges on the chest and vanishes, the white one
        rises from above the head and fades away.
        """
        for effect in getattr(engine, "curse_fx", ()):
            progress = max(0.0, min(1.0, effect.get("age", 0.0)
                                    / max(0.001, effect.get("life", 1.8))))
            cx = float(effect.get("x", 0.0)) / TILE
            cy = float(effect.get("y", 0.0)) / TILE
            fade = max(0.0, 1.0 - progress)
            if fade <= 0.02:
                continue
            if effect.get("mode") == "out":
                # Bright white smoke climbing out of the broken curse.
                for index in range(12):
                    angle = math.tau * index / 12.0 + progress * 1.4
                    spread = 0.16 + 0.55 * progress
                    z = 1.45 + 1.15 * progress + 0.08 * (index % 3)
                    projected = self.camera.project((
                        cx + math.cos(angle) * spread,
                        cy + math.sin(angle) * spread, z))
                    if projected is None:
                        continue
                    x, y = int(projected[0]), int(projected[1])
                    radius = max(1, int(7 * fade) + 2)
                    tone = int(210 + 45 * fade)
                    pygame.draw.circle(surface, (tone, tone, tone), (x, y), radius)
                    pygame.draw.circle(surface, (255, 255, 250), (x, y),
                                       max(1, radius // 2))
            else:
                # Black smoke spirals inward and is swallowed by the hero.
                for index in range(14):
                    angle = math.tau * index / 14.0 + progress * 2.2
                    ring = (1.05 * (1.0 - progress) ** 1.3) + 0.10
                    z = 0.45 + 0.95 * (1.0 - progress) + 0.10 * (index % 2)
                    projected = self.camera.project((
                        cx + math.cos(angle) * ring,
                        cy + math.sin(angle) * ring, z))
                    if projected is None:
                        continue
                    x, y = int(projected[0]), int(projected[1])
                    radius = max(1, int(9 * fade) + 2)
                    pygame.draw.circle(surface, (22, 19, 24), (x, y), radius)
                    if radius > 3:
                        pygame.draw.circle(surface, (46, 40, 50), (x, y),
                                           max(1, radius // 2))

    def _draw_effects(self, surface, level, engine) -> None:
        for circle in engine.circles:
            # Telegraphs in unexplored rooms never leak through the fog.
            if not level.is_visible_px(circle.x, circle.y):
                continue
            points = []
            for index in range(28):
                angle = math.tau * index / 28
                projected = self.camera.project((circle.x / TILE + math.cos(angle) * circle.radius / TILE,
                                                 circle.y / TILE + math.sin(angle) * circle.radius / TILE,
                                                 0.03))
                if projected is None:
                    points = []
                    break
                points.append((int(projected[0]), int(projected[1])))
            if len(points) < 3:
                continue
            pulse = 0.55 + 0.45 * math.sin(self.time * 8)
            color = tuple(min(255, int(c * (0.6 + 0.4 * pulse))) for c in circle.color)
            pygame.draw.lines(surface, color, True, points, 2)
            if not circle.fired:
                inner = []
                ratio = max(0.05, 1.0 - circle.progress)
                for index in range(28):
                    angle = math.tau * index / 28
                    projected = self.camera.project((
                        circle.x / TILE + math.cos(angle) * circle.radius / TILE * ratio,
                        circle.y / TILE + math.sin(angle) * circle.radius / TILE * ratio,
                        0.031))
                    if projected is None:
                        inner = []
                        break
                    inner.append((int(projected[0]), int(projected[1])))
                if len(inner) >= 3:
                    pygame.draw.lines(surface, color, True, inner, 1)

        for beam in engine.beams:
            # The death ray warns even when its eye is lost in the dark.
            if not level.is_visible_px(beam.x, beam.y) \
                    and not getattr(beam.source, "final_boss", False):
                continue
            start = self.camera.project((beam.x / TILE, beam.y / TILE, 0.18))
            end = self.camera.project((beam.end[0] / TILE, beam.end[1] / TILE, 0.18))
            if start is None or end is None:
                continue
            a = (int(start[0]), int(start[1]))
            b = (int(end[0]), int(end[1]))
            if beam.phase == "telegraph":
                # Charging laser: a wide, pulsing danger lane plus dotted
                # markers along the whole line, so stepping out of it (or
                # ducking behind a pillar) is a readable, dodgeable choice.
                pulse = 0.55 + 0.45 * math.sin(self.time * 14.0)
                lane = tuple(int(c * (0.30 + 0.30 * pulse)) for c in beam.color)
                pygame.draw.line(surface, lane, a, b, max(6, beam.width // 2))
                pygame.draw.line(surface, beam.color, a, b, 2)
                length = math.hypot(b[0] - a[0], b[1] - a[1])
                if length > 1:
                    steps = max(3, int(length // 42))
                    for step in range(1, steps + 1):
                        ratio = step / steps
                        px = int(a[0] + (b[0] - a[0]) * ratio)
                        py = int(a[1] + (b[1] - a[1]) * ratio)
                        pygame.draw.circle(surface, beam.color, (px, py), 3)
                pygame.draw.circle(surface, (255, 244, 255), a, 6)
                pygame.draw.circle(surface, beam.color, b, 6, 2)
            else:
                pygame.draw.line(surface, shade(beam.color, 0.55), a, b,
                                 max(4, beam.width + 12))
                pygame.draw.line(surface, beam.color, a, b, max(3, beam.width))
                pygame.draw.line(surface, (255, 250, 245), a, b,
                                 max(2, beam.width // 3))

        # The necromancer's purple healing ray, and the bone sparks of a
        # summoning circle still being drawn.
        for ray in getattr(engine, "heal_beams", ()):
            life = float(ray.get("life", 0.35)) or 0.35
            fade = max(0.0, 1.0 - float(ray.get("age", 0.0)) / life)
            if fade <= 0.0:
                continue
            start = self.camera.project((ray["x"] / TILE, ray["y"] / TILE, 0.62))
            end = self.camera.project((ray["tx"] / TILE, ray["ty"] / TILE, 0.46))
            if start is None or end is None:
                continue
            a = (int(start[0]), int(start[1]))
            b = (int(end[0]), int(end[1]))
            glow = (int(120 * fade), int(60 * fade), int(190 * fade))
            core = (int(200 * fade + 40), int(140 * fade + 50), 240)
            pygame.draw.line(surface, glow, a, b, 10)
            pygame.draw.line(surface, core, a, b, 3)
            pygame.draw.circle(surface, core, a, 4)
            pygame.draw.circle(surface, core, b, 4)
        for ritual in getattr(engine, "bone_rituals", ()):
            life = float(ritual.get("life", 0.6)) or 0.6
            fade = max(0.0, 1.0 - float(ritual.get("age", 0.0)) / life)
            if fade <= 0.0:
                continue
            projected = self.camera.project((ritual["x"] / TILE,
                                             ritual["y"] / TILE,
                                             0.05 + 0.35 * (1.0 - fade)))
            if projected is None:
                continue
            bone = (int(226 * fade + 20), int(220 * fade + 20), int(200 * fade + 20))
            px, py = int(projected[0]), int(projected[1])
            pygame.draw.line(surface, bone, (px - 3, py), (px + 3, py), 2)
            pygame.draw.line(surface, bone, (px, py - 3), (px, py + 3), 2)

        # Signature super-ability rune rings: expand, dim and vanish.
        for burst in getattr(engine, "visuals", ()):
            if not level.is_visible_px(burst.x, burst.y):
                continue
            progress = burst.progress
            radius = burst.radius * (0.35 + 0.85 * progress)
            fade = max(0.0, 1.0 - progress)
            color = tuple(int(c * (0.35 + 0.65 * fade)) for c in burst.color)
            for ring_index, factor in ((0, 1.0), (1, 0.62)):
                points = []
                for index in range(32):
                    angle = math.tau * index / 32
                    projected = self.camera.project((
                        burst.x / TILE + math.cos(angle) * radius * factor,
                        burst.y / TILE + math.sin(angle) * radius * factor,
                        0.05 + ring_index * 0.01))
                    if projected is None:
                        points = []
                        break
                    points.append((int(projected[0]), int(projected[1])))
                if len(points) < 3:
                    continue
                width = max(1, int(4 * fade) + ring_index)
                pygame.draw.lines(surface, color, True, points, width)
            if fade > 0.15:
                center = self.camera.project((burst.x / TILE, burst.y / TILE, 0.08))
                if center is not None:
                    for spoke in range(8):
                        angle = math.tau * spoke / 8 + progress * 1.6
                        projected = self.camera.project((
                            burst.x / TILE + math.cos(angle) * radius * 0.85,
                            burst.y / TILE + math.sin(angle) * radius * 0.85,
                            0.07))
                        if projected is None:
                            continue
                        pygame.draw.line(surface, color,
                                         (int(center[0]), int(center[1])),
                                         (int(projected[0]), int(projected[1])), 1)

        self._draw_projectiles_3d(surface, level, engine)

    def _draw_life_links(self, surface, level) -> None:
        """Pink necromancer-like Life Link beams from the Dwarf King."""
        boss = getattr(level, "boss", None)
        if boss is None or not getattr(boss, "alive", False):
            return
        links = getattr(boss, "life_links", None)
        if not links:
            return
        if not level.is_visible_px(boss.x, boss.y):
            return
        bx, by = boss.x / TILE, boss.y / TILE
        entities = level.entities
        for index, target in enumerate(links):
            if target is None or not getattr(target, "alive", False):
                continue
            if target not in entities:
                continue
            if not level.is_visible_px(target.x, target.y):
                continue
            start = self.camera.project((bx, by, 0.86))
            end = self.camera.project((target.x / TILE, target.y / TILE, 0.62))
            if start is None or end is None:
                continue
            a = (int(start[0]), int(start[1]))
            b = (int(end[0]), int(end[1]))
            pulse = 0.5 + 0.5 * math.sin(self.time * 7.0 + index * 1.7)
            # Translucent, pulsing outer halo + soft magenta body + pale core.
            outer = (int(96 + 30 * pulse), int(14 + 20 * pulse),
                     int(84 + 28 * pulse))
            pygame.draw.line(surface, outer, a, b, int(10 + 5 * pulse))
            mid = (int(224 + 24 * pulse), int(64 + 42 * pulse),
                   int(190 + 30 * pulse))
            pygame.draw.line(surface, mid, a, b, 5)
            pygame.draw.line(surface, (255, 190, 242), a, b, 2)
            # Small cached glow sprites at both ends (no per-frame
            # surface).  Kept small so the beam stays a beam and not a blob.
            for px, py, size in ((a[0], a[1], 11), (b[0], b[1], 9)):
                glow = _tinted_glow(size, (255, 96, 220))
                glow.set_alpha(int(55 + 55 * pulse))
                surface.blit(glow, (px - size, py - size),
                             special_flags=pygame.BLEND_RGBA_ADD)
            # Drifting soul motes along the beam.
            for k in range(3):
                t = (self.time * (0.9 + 0.15 * index) + k / 3.0
                     + index * 0.21) % 1.0
                mx = int(a[0] + (b[0] - a[0]) * t)
                my = int(a[1] + (b[1] - a[1]) * t
                         - 6 * math.sin(t * math.pi))
                pygame.draw.circle(surface, (255, 236, 250), (mx, my), 2)
                pygame.draw.circle(surface, (255, 130, 224), (mx, my), 4, 1)

    def _draw_dm300_electric(self, surface, level, engine) -> None:
        """Pulsing blue lightning over electrified wires and water tiles."""
        boss = getattr(level, "boss", None)
        if boss is None or not getattr(boss, "alive", False):
            return
        if not getattr(boss, "supercharged", False):
            return
        player = getattr(engine, "player", None)
        if player is None:
            return
        px, py = player.x / TILE, player.y / TILE
        wires = getattr(level, "exposed_wires", ()) or ()
        visible = level.visible
        candidates: list[tuple[int, int]] = [
            tile for tile in wires
            if tile in visible and abs(tile[0] + 0.5 - px) <= 10
            and abs(tile[1] + 0.5 - py) <= 10
        ]
        if len(candidates) < 34:
            for ty in range(max(0, int(py) - 8), min(level.h, int(py) + 9)):
                for tx in range(max(0, int(px) - 8), min(level.w, int(px) + 9)):
                    if (tx, ty) in visible and level.tile(tx, ty) == WATER \
                            and (tx, ty) not in wires:
                        candidates.append((tx, ty))
                        if len(candidates) >= 44:
                            break
                if len(candidates) >= 44:
                    break
        crystal = getattr(boss, "active_crystal", None)
        for tx, ty in candidates[:44]:
            base = self.camera.project((tx + 0.5, ty + 0.5, 0.06))
            if base is None:
                continue
            pulse = 0.55 + 0.45 * math.sin(self.time * 9.0 + tx * 1.7 + ty * 2.3)
            bolt = (int(110 + 120 * pulse), int(210 + 40 * pulse), 255)
            if (tx, ty) in wires:
                pygame.draw.circle(surface, bolt,
                                   (int(base[0]), int(base[1])), 6, 2)
            if crystal is None:
                continue
            # Short sparks crawl over the tile toward the crystal that feeds
            # the machine; following them is how the hero finds it.
            dx, dy = crystal.x / TILE - tx - 0.5, crystal.y / TILE - ty - 0.5
            length = math.hypot(dx, dy) or 1.0
            ux, uy = dx / length, dy / length
            for k in range(3):
                phase = (self.time * 1.15 + k / 3.0 + ((tx * 7 + ty * 13) % 10) / 10.0) % 1.0
                side = (k - 1) * 0.17
                cx = tx + 0.5 + ux * (phase - 0.5) * 1.1 - uy * side
                cy = ty + 0.5 + uy * (phase - 0.5) * 1.1 + ux * side
                points = []
                for step in range(4):
                    jag = 0.05 * math.sin(self.time * 31.0 + step * 2.6 + k + tx)
                    back = 0.10 * step
                    point = self.camera.project((cx - ux * back - uy * jag,
                                                 cy - uy * back + ux * jag, 0.10))
                    if point is None:
                        break
                    points.append((int(point[0]), int(point[1])))
                if len(points) < 4:
                    continue
                fade = math.sin(phase * math.pi)
                pygame.draw.lines(surface, (30, int(70 + 60 * fade), 160), False,
                                  points, 4)
                pygame.draw.lines(surface, bolt, False, points, 2)
                pygame.draw.circle(surface, (236, 250, 255), points[0],
                                   1 + int(2 * fade))

    def _draw_mind_vision(self, surface, level, player) -> None:
        """Potion of Mind Vision: living enemies glow through the walls."""
        if player is None:
            return
        everyone = player.statuses.has("mind_vision")
        for entity in level.entities if everyone else player.t.sensed:
            if entity is player or not entity.alive \
                    or getattr(entity, "team", "") != "enemy" \
                    or level.is_visible_px(entity.x, entity.y):
                continue
            ex, ey = entity.x / TILE, entity.y / TILE
            if not self.camera.in_view((ex, ey, 0.5), 1.0):
                continue
            foot = self.camera.project((ex, ey, 0.05))
            top = self.camera.project((ex, ey, 0.95))
            if foot is None or top is None:
                continue
            height = max(8, int(abs(foot[1] - top[1])))
            size = max(8, height // 2 + 4)
            pulse = 0.5 + 0.5 * math.sin(self.time * 4.0 + entity.x)
            middle = (int((foot[0] + top[0]) / 2), int((foot[1] + top[1]) / 2))
            glow = _tinted_glow(size, (118, 216, 214))
            glow.set_alpha(int(120 + 90 * pulse))
            surface.blit(glow, (middle[0] - size, middle[1] - size),
                         special_flags=pygame.BLEND_RGBA_ADD)
            body = pygame.Rect(0, 0, max(5, height // 3), max(6, height * 2 // 3))
            body.midbottom = (int(foot[0]), int(foot[1]))
            pygame.draw.ellipse(surface, (118, 216, 214), body, 2)
            pygame.draw.circle(surface, (190, 246, 240),
                               (body.centerx, body.top), max(2, height // 8), 2)

    def _draw_summon_omens(self, surface, level) -> None:
        """What the Dwarf King is about to call, shown on its own tile.

        Bones hop out of the ground for a ghoul, poison-green lights rise for
        a monk and a black curse swirls for a warlock.
        """
        for omen in getattr(getattr(level, "boss", None), "summon_omens", ()) or ():
            if not level.is_visible_px(omen["x"], omen["y"]):
                continue
            ox, oy = omen["x"] / TILE, omen["y"] / TILE
            if not self.camera.in_view((ox, oy, 0.4), 1.0):
                continue
            grow = min(1.0, omen["age"] / max(0.01, omen["delay"]))
            kind = omen["key"]
            color = {"royal_ghoul": (222, 210, 180), "dwarf_monk": (96, 236, 72),
                     }.get(kind, (22, 12, 30))
            ring = []
            for index in range(20):
                angle = math.tau * index / 20
                point = self.camera.project((ox + math.cos(angle) * 0.46,
                                             oy + math.sin(angle) * 0.46, 0.03))
                if point is None:
                    break
                ring.append((int(point[0]), int(point[1])))
            if len(ring) < 20:
                continue
            if kind == "dwarf_warlock":
                pygame.draw.polygon(surface, (10, 6, 14), ring)
                pygame.draw.lines(surface, (126, 52, 170), True, ring, 2)
            else:
                pygame.draw.lines(surface, shade(color, 0.7), True, ring,
                                  2 + int(2 * grow))
            for index in range(9):
                angle = index * 2.399
                reach = 0.12 + 0.28 * ((index * 31) % 10) / 10.0
                if kind == "royal_ghoul":
                    # Bones jump up, turn over and fall back.
                    hop = (self.time * 1.5 + index * 0.37) % 1.0
                    z = 0.05 + (0.35 + 0.45 * grow) * 4.0 * hop * (1.0 - hop)
                    turn = self.time * 6.0 + index
                    bx, by = ox + math.cos(angle) * reach, oy + math.sin(angle) * reach
                    a = self.camera.project((bx - 0.08 * math.cos(turn), by,
                                             z - 0.08 * math.sin(turn)))
                    b = self.camera.project((bx + 0.08 * math.cos(turn), by,
                                             z + 0.08 * math.sin(turn)))
                    if a is None or b is None:
                        continue
                    pa, pb = (int(a[0]), int(a[1])), (int(b[0]), int(b[1]))
                    pygame.draw.line(surface, (92, 80, 62), pa, pb, 5)
                    pygame.draw.line(surface, color, pa, pb, 3)
                    pygame.draw.circle(surface, color, pa, 3)
                    pygame.draw.circle(surface, color, pb, 3)
                    continue
                rise = (self.time * (0.7 + 0.3 * grow) + index / 9.0) % 1.0
                swirl = angle + self.time * (3.0 if kind == "dwarf_warlock" else 0.6)
                point = self.camera.project((
                    ox + math.cos(swirl) * reach, oy + math.sin(swirl) * reach,
                    0.05 + rise * (0.6 + 0.6 * grow)))
                if point is None:
                    continue
                at = (int(point[0]), int(point[1]))
                size = max(2, int((7 if kind == "dwarf_warlock" else 5) * (1.0 - rise)))
                if kind == "dwarf_warlock":
                    pygame.draw.circle(surface, (126, 52, 170), at, size + 2)
                    pygame.draw.circle(surface, color, at, size + 1)
                else:
                    glow = _tinted_glow(size * 2 + 4, color)
                    glow.set_alpha(170)
                    surface.blit(glow, (at[0] - size * 2 - 4, at[1] - size * 2 - 4),
                                 special_flags=pygame.BLEND_RGBA_ADD)
                    pygame.draw.circle(surface, (206, 255, 180), at, max(1, size // 2))

    def _draw_projectiles_3d(self, surface, level, engine) -> None:
        """Draw flying projectiles.

        A thrown weapon (``model_key``) flies as its own model, bow, crossbow
        and sling ammunition as its small arrow or stone, a spell as a comet.
        """
        for projectile in engine.projectiles:
            if not level.is_visible_px(projectile.x, projectile.y):
                continue
            if projectile.model_key or projectile.ammo_key:
                self._draw_thrown_weapon(surface, projectile)
                continue
            ability_fx.draw_spell(self, surface, projectile)

    def _draw_thrown_weapon(self, surface, projectile) -> None:
        """Draw a hurled weapon as its own model, about as big as in the hand.

        Spears, darts and kunai fly point first, stars and boomerangs spin
        flat, axes, clubs, knives and stones go end over end.
        """
        cache = getattr(self, "_thrown_mesh_cache", None)
        if cache is None:
            cache = {}
            self._thrown_mesh_cache = cache
        model_key = projectile.model_key or projectile.ammo_key
        thrower = getattr(self._engine, "player", None) if getattr(projectile, "team", "") == "player" else None
        look = weapon_look(projectile.model_key, thrower) if projectile.model_key else 0
        key = (f"{model_key}@{look}" if look else model_key, tuple(projectile.color))
        entry = cache.get(key)
        if entry is None:
            try:
                if projectile.model_key:
                    from game.data.items import find_item, item_visual
                    color = getattr(find_item(projectile.model_key), "color",
                                    projectile.color)
                    mesh = build_model(item_visual(projectile.model_key, thrower), color)
                else:
                    # Ammunition names its own mesh directly (item_dart,
                    # item_sling_stone) and is never an inventory item.
                    mesh = build_model(str(projectile.ammo_key),
                                       projectile.color)
            except Exception:
                mesh = build_model("item_dart", projectile.color)
            lows = [min(v[axis] for v in mesh.vertices) for axis in range(3)]
            highs = [max(v[axis] for v in mesh.vertices) for axis in range(3)]
            middle = [(low + high) * 0.5 for low, high in zip(lows, highs)]
            longest = max(high - low for low, high in zip(lows, highs))
            style = weapon_fx.flight_style(model_key)
            size = min(0.85, max(0.62, 0.52 / max(0.01, longest)))
            # Shafts thinner than a pixel would break up in flight.
            girth = 1.0
            if style == "point":
                size *= 1.15
                girth = 1.7 if longest < 0.45 else 1.25
            widths = (size * girth, size * girth, size)
            # Turns happen around the middle of the model, not its pommel.
            local = tuple(tuple((v[axis] - middle[axis]) * widths[axis]
                                for axis in range(3)) for v in mesh.vertices)
            entry = (local, _mesh_face_records(mesh), style, longest * size)
            cache[key] = entry
        local, records, style, length = entry
        px, py, pz = projectile.x / TILE, projectile.y / TILE, 0.50
        if not self.camera.in_view((px, py, pz), 0.7):
            return
        heading = math.atan2(projectile.vy, projectile.vx)
        ch, sh = math.cos(heading), math.sin(heading)
        if style == "spin":
            basis = _mat_mul(_rot_y(0.16), _rot_z(self.time * 20.0))
        elif style == "point":
            # Local +Z (the tip) lies along the flight; slow roll around it.
            basis = _mat_mul(_rot_y(math.pi / 2), _rot_z(self.time * 7.0))
        else:
            basis = _rot_y(self.time * 15.0)
        r00, r01, r02, r10, r11, r12, r20, r21, r22 = basis
        # Shadow: a thin sliver on the floor, as long as the weapon.
        half = length * (0.30 if style == "tumble" else 0.42)
        shadow = []
        for along, side in ((-half, 0.0), (0.0, 0.05), (half, 0.0), (0.0, -0.05)):
            point = self.camera.project((px + along * ch - side * sh,
                                         py + along * sh + side * ch, 0.02))
            if point is not None:
                shadow.append((int(point[0]), int(point[1])))
        if len(shadow) == 4:
            pygame.draw.polygon(surface, (24, 20, 16), shadow)
        world = []
        projected = []
        for vx, vy, vz in local:
            fx = r00 * vx + r01 * vy + r02 * vz
            fy = r10 * vx + r11 * vy + r12 * vz
            fz = r20 * vx + r21 * vy + r22 * vz
            spot = (px + fx * ch - fy * sh, py + fx * sh + fy * ch, pz + fz)
            point = self.camera.project(spot)
            if point is None:
                return
            world.append(spot)
            projected.append((int(point[0]), int(point[1]), point[2]))
        if style == "point":
            # A line under the model keeps a hair-thin shaft unbroken.
            ends = [self.camera.project((px + along * ch, py + along * sh, pz))
                    for along in (-length * 0.42, length * 0.38)]
            if None not in ends:
                pygame.draw.line(surface, (112, 78, 48),
                                 (int(ends[0][0]), int(ends[0][1])),
                                 (int(ends[1][0]), int(ends[1][1])), 2)
        eye = self.camera.position
        faces = []
        for indices, normal, _center, base, glow in records:
            nx, ny, nz = normal
            fx = r00 * nx + r01 * ny + r02 * nz
            fy = r10 * nx + r11 * ny + r12 * nz
            nz = r20 * nx + r21 * ny + r22 * nz
            nx, ny = fx * ch - fy * sh, fx * sh + fy * ch
            corner = world[indices[0]]
            if (nx * (eye[0] - corner[0]) + ny * (eye[1] - corner[1])
                    + nz * (eye[2] - corner[2])) <= 0.0:
                continue
            light = 1.0 if glow else 0.74 + 0.26 * nz + 0.10 * nx
            color = tuple(min(255, max(0, int(c * light))) for c in base[:3])
            points = [projected[index] for index in indices]
            depth = sum(point[2] for point in points) / len(points)
            faces.append((depth, [(point[0], point[1]) for point in points],
                          color))
        faces.sort(key=lambda entry: entry[0], reverse=True)
        for _depth, points, color in faces:
            pygame.draw.polygon(surface, color, points)

    def _draw_descent_darkness(self, surface, level, player) -> None:
        """DM-300 exit: black tiles with escalating opacity into darkness.

        Active once the boss is dead and the gate has opened: each corridor
        tile toward the stairs gets a darker black block, so the way out
        reads as a descent into the dark toward Dwarf City.
        """
        darkness = getattr(level, "descent_darkness", None)
        if (not darkness or getattr(level, "exit_locked", False)
                or getattr(self, "_frame_cutscene_override", False)):
            self._dark_key = None
            self._dark_rect = None
            return
        px = player.x / TILE if player is not None else 0.0
        py = player.y / TILE if player is not None else 0.0
        size = surface.get_size()
        cam = self.camera
        key = (id(darkness), id(level), size,
               getattr(level, "explored_version", 0),
               getattr(level, "fov_version", 0),
               cam._position, cam._look, cam._right, cam._up,
               cam._focal, cam.center_x, cam.center_y,
               int(px * 4), int(py * 4), self.render_scale)
        if key == self._dark_key:
            rect = self._dark_rect
            if rect is not None:
                surface.blit(self._dark_surface, rect.topleft, rect)
            return
        self._dark_key = key
        self._dark_rect = None
        overlay = self._dark_surface
        if overlay is None or overlay.get_size() != size:
            overlay = self._dark_surface = pygame.Surface(size, pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 0))
        explored = level.explored
        drew = False
        minx, miny = size[0], size[1]
        maxx = maxy = 0
        for (tx, ty), opacity in darkness.items():
            if (tx, ty) not in explored and not level.is_visible_px(
                    (tx + 0.5) * TILE, (ty + 0.5) * TILE):
                continue
            if abs(tx + 0.5 - px) > 14 or abs(ty + 0.5 - py) > 18:
                continue
            points = []
            for cx_, cy_ in ((tx, ty), (tx + 1, ty),
                             (tx + 1, ty + 1), (tx, ty + 1)):
                projected = cam.project((cx_, cy_, 0.035))
                if projected is None:
                    points = []
                    break
                points.append((int(projected[0]), int(projected[1])))
            if len(points) < 4:
                continue
            alpha = int(max(0, min(255, float(opacity) * 255.0)))
            if alpha <= 0:
                continue
            pygame.draw.polygon(overlay, (0, 0, 0, alpha), points)
            for pt in points:
                if pt[0] < minx:
                    minx = pt[0]
                elif pt[0] > maxx:
                    maxx = pt[0]
                if pt[1] < miny:
                    miny = pt[1]
                elif pt[1] > maxy:
                    maxy = pt[1]
            drew = True
        if drew:
            x0 = max(0, minx)
            y0 = max(0, miny)
            x1 = min(size[0], maxx + 1)
            y1 = min(size[1], maxy + 1)
            if x1 > x0 and y1 > y0:
                rect = pygame.Rect(x0, y0, x1 - x0, y1 - y0)
                self._dark_rect = rect
                surface.blit(overlay, rect.topleft, rect)

    def _draw_ground_effects(self, surface, level, engine) -> None:
        """Lingering pools left by thrown harmful draughts.

        Fire burns brightly and dies out in under three seconds; the toxic and
        paralytic clouds hang on much longer.  Everything inside the pool is
        affected, the hero included, and the puffs rise from the floor.
        """
        for effect in getattr(engine, "ground_effects", ()):
            if effect["kind"] == "trap_field":
                ability_fx.draw_field(self, surface, level, effect)
                continue
            if effect["kind"] != "fire":
                ability_fx.draw_gas(self, surface, level, effect)
                continue
            if not level.is_visible_px(effect["x"], effect["y"]):
                continue
            ex = float(effect["x"]) / TILE
            ey = float(effect["y"]) / TILE
            radius = float(effect["radius"]) / TILE
            # Frustum cull the whole cloud before projecting its rings/puffs.
            if not self.camera.in_view((ex, ey, 0.4), radius + 1.0):
                continue
            life = max(0.01, float(effect["life"]))
            progress = min(1.0, float(effect.get("age", 0.0)) / life)
            fade = 1.0 - 0.55 * progress
            color, inner = (242, 138, 54), (255, 198, 98)
            ring_buffer = self._ground_ring_buffer
            for ring_index, factor in ((0, 1.0), (1, 0.62)):
                ok = True
                for index in range(30):
                    angle = math.tau * index / 30
                    projected = self.camera.project((
                        ex + math.cos(angle) * radius * factor,
                        ey + math.sin(angle) * radius * factor,
                        0.04 + ring_index * 0.012))
                    if projected is None:
                        ok = False
                        break
                    ring_buffer[index] = (int(projected[0]), int(projected[1]))
                if not ok:
                    continue
                tint = tuple(int(c * (0.35 + 0.65 * fade)) for c in color)
                pygame.draw.lines(surface, tint, True, ring_buffer,
                                  2 + ring_index)
            # Licking flame tongues over the pool.
            for index in range(6):
                angle = index * math.tau / 6.0 + self.time * 0.8
                distance = radius * (0.24 + 0.26 * ((index * 37) % 10) / 10.0)
                bx = ex + math.cos(angle) * distance
                by = ey + math.sin(angle) * distance
                height = 0.62 + 0.42 * abs(math.sin(self.time * 5.0 + index))
                base = self.camera.project((bx, by, 0.04))
                tip = self.camera.project((bx, by, height))
                side = 0.07 + 0.03 * math.sin(self.time * 7.0 + index)
                left = self.camera.project((bx - side, by, 0.10))
                right = self.camera.project((bx + side, by, 0.10))
                if None in (base, tip, left, right):
                    continue
                pygame.draw.polygon(surface, (242, 112, 36),
                                    [(int(left[0]), int(left[1])),
                                     (int(right[0]), int(right[1])),
                                     (int(tip[0]), int(tip[1]))])
                pygame.draw.polygon(surface, (255, 218, 112),
                                    [(int((left[0] + base[0]) / 2),
                                      int((left[1] + base[1]) / 2)),
                                     (int((right[0] + base[0]) / 2),
                                      int((right[1] + base[1]) / 2)),
                                     (int((tip[0] + base[0]) / 2),
                                      int((tip[1] + base[1]) / 2))])
            for index in range(14):
                phase = (self.time * (0.55 + (index % 3) * 0.12) + index / 14.0) % 1.0
                angle = index * 2.399 + self.time * 0.35
                distance = radius * (0.22 + 0.55 * ((index * 29) % 10) / 10.0)
                z = 0.08 + phase * 0.60
                projected = self.camera.project((
                    ex + math.cos(angle) * distance,
                    ey + math.sin(angle) * distance, z))
                if projected is None:
                    continue
                size = max(1, int(5 * (1.0 - phase)))
                tint = tuple(int(c * (0.45 + 0.55 * (1.0 - phase))) for c in inner)
                pygame.draw.circle(surface, tint,
                                   (int(projected[0]), int(projected[1])), size)

    def _draw_burning_hero(self, surface, player) -> None:
        """Licking flames around a hero who is on fire."""
        if player is None or not getattr(player, "alive", False):
            return
        if not player.statuses.has("burn"):
            return
        cx, cy = player.x / TILE, player.y / TILE
        for index in range(7):
            angle = index * math.tau / 7.0 + self.time * 1.8
            distance = 0.20 + 0.07 * math.sin(self.time * 5.0 + index)
            bx = cx + math.cos(angle) * distance
            by = cy + math.sin(angle) * distance
            height = 0.58 + 0.28 * abs(math.sin(self.time * 6.0 + index * 1.7))
            tip = self.camera.project((bx, by, height))
            left = self.camera.project((bx - 0.055, by, 0.06))
            right = self.camera.project((bx + 0.055, by, 0.06))
            if None in (tip, left, right):
                continue
            pygame.draw.polygon(surface, (240, 112, 36),
                                [(int(left[0]), int(left[1])),
                                 (int(right[0]), int(right[1])),
                                 (int(tip[0]), int(tip[1]))])
            mid = self.camera.project((bx, by, height * 0.62))
            if mid is not None:
                pygame.draw.circle(surface, (255, 220, 120),
                                   (int(mid[0]), int(mid[1])), 2)

    def _draw_bleeding(self, surface, player) -> None:
        """Pulsing blood at the hero's feet below 5 HP (visual warning only)."""
        hp = getattr(player, "hp", 0)
        if hp <= 0 or hp >= 5:
            return
        pulse = 0.55 + 0.45 * math.sin(self.time * 7.0)
        cx = player.x / TILE
        cy = player.y / TILE
        blood = tuple(int(c * (0.65 + 0.35 * pulse)) for c in (138, 20, 24))
        dark = tuple(int(c * (0.55 + 0.25 * pulse)) for c in (96, 14, 18))
        for radius, color, width in ((0.42 + 0.06 * pulse, dark, 0),
                                     (0.30 + 0.04 * pulse, blood, 0)):
            points = []
            for index in range(18):
                angle = math.tau * index / 18
                projected = self.camera.project((
                    cx + math.cos(angle) * radius * 0.82,
                    cy + math.sin(angle) * radius,
                    0.028))
                if projected is None:
                    points = []
                    break
                points.append((int(projected[0]), int(projected[1])))
            if len(points) >= 3:
                pygame.draw.polygon(surface, color, points, width)
        # Drips that trail behind the moving hero.
        for index in range(4):
            angle = self.time * 2.4 + index * 1.7
            offset = 0.34 + 0.10 * index
            projected = self.camera.project((
                cx - player.facing[0] * 0.30 + math.cos(angle) * offset * 0.6,
                cy - player.facing[1] * 0.30 + math.sin(angle) * offset * 0.5,
                0.035))
            if projected is None:
                continue
            radius = max(1, int(3 * pulse) + 1)
            pygame.draw.circle(surface, dark, (int(projected[0]), int(projected[1])),
                               radius)

    def _draw_halos(self, surface, level, engine, player, lights) -> None:
        halo_size = (self.camera.view_w, self.camera.view_h)
        if halo_size != self._halo_size:
            self._halo_canvas = pygame.Surface(halo_size, pygame.SRCALPHA)
            self._halo_size = halo_size
        warm = self._halo_canvas
        project = self.camera.project
        glows = []
        left = top = 1 << 30
        right = bottom = -(1 << 30)
        for light in lights:
            if light.radius < 3.0:
                continue
            projected = project((light.x, light.y, light.z))
            if projected is None:
                continue
            x, y, depth = projected
            if depth > 26.0:
                continue
            if not (-160 < x < self.camera.view_w + 160
                    and -160 < y < self.camera.view_h + 160):
                continue
            radius = int(light.radius * 9.0 / max(1.0, depth) * 8.0)
            radius = max(18, min(200, radius))
            alpha = max(20, min(150, int(light.intensity * 90)))
            glows.append((int(x - radius), int(y - radius), radius, alpha))
            left = min(left, int(x - radius))
            top = min(top, int(y - radius))
            right = max(right, int(x + radius) + 1)
            bottom = max(bottom, int(y + radius) + 1)
        if not glows:
            return
        # Only the area the glows actually touch is cleared and composited;
        # the rest of the canvas is transparent and a full-surface blit used
        # to cost more than the glow drawing itself.
        area = pygame.Rect(left, top, right - left, bottom - top).clip(
            warm.get_rect())
        if area.width <= 0 or area.height <= 0:
            return
        warm.fill((0, 0, 0, 0), area)
        for gx, gy, radius, alpha in glows:
            glow = _glow_surface(radius)
            glow.set_alpha(alpha)
            warm.blit(glow, (gx, gy), special_flags=pygame.BLEND_RGBA_ADD)
        surface.blit(warm, area.topleft, area)

        px_t, py_t = player.x / TILE, player.y / TILE
        flame_z = torch_flame_z(getattr(level, "small_torches", False))
        for torch_x, torch_y in level.torches:
            if (int(torch_x // TILE), int(torch_y // TILE)) not in level.explored:
                continue
            if abs(torch_x / TILE - px_t) > 15 or abs(torch_y / TILE - py_t) > 15:
                continue
            projected = self.camera.project((torch_x / TILE, torch_y / TILE,
                                             flame_z))
            if projected is None:
                continue
            x, y = int(projected[0]), int(projected[1])
            if 0 <= x < self.camera.view_w and 0 <= y < self.camera.view_h:
                pulse = 0.7 + 0.3 * math.sin(self.time * 11 + torch_x)
                pygame.draw.circle(surface, (255, 190, 110),
                                   (x, y), max(2, int(4 * pulse)))
                pygame.draw.circle(surface, (255, 244, 200),
                                   (x, y), max(1, int(2 * pulse)))

    def _draw_amulet_glow(self, surface, level, item) -> None:
        """Its green light is seen from far down the bridge."""
        spot = self.camera.project((item.x / TILE, item.y / TILE, 1.25))
        if spot is None or (int(item.x // TILE), int(item.y // TILE)) not in level.visible:
            return
        pulse = 0.5 + 0.5 * math.sin(self.time * 2.2)
        glow = _soft_glow(110, amulet.STAGES[0].color, 3 + round(2 * pulse))
        surface.blit(glow, (int(spot[0]) - 110, int(spot[1]) - 110),
                     special_flags=pygame.BLEND_RGB_ADD)

    def _draw_enchant_auras(self, surface, level, player) -> None:
        """Pulsing coloured halo under every enchanted item on the floor."""
        for item in level.items:
            if item.key == amulet.KEY:
                self._draw_amulet_glow(surface, level, item)
                continue
            enchant = visible_enchantment(item.key, player)
            if enchant is None:
                continue
            tile = (int(item.x // TILE), int(item.y // TILE))
            if tile not in level.visible:
                continue
            projected = self.camera.project((item.x / TILE, item.y / TILE, 0.03))
            if projected is None:
                continue
            x, y, depth = projected
            if depth > 24.0:
                continue
            pulse = 0.5 + 0.5 * math.sin(self.time * 3.1 + item.x * 0.07)
            radius = max(16, min(64, int((30 + 20 * pulse) // 4 * 4)))
            glow = _tinted_glow(radius, enchant.color)
            glow.set_alpha(int(70 + 60 * pulse))
            surface.blit(glow, (int(x - radius), int(y - radius)),
                         special_flags=pygame.BLEND_RGBA_ADD)

    def _draw_fog(self, surface, level) -> None:
        if getattr(self, "_frame_cutscene_override", False):
            return
        fog = tuple(level.zone.fog)
        width, height = self.camera.view_w, self.camera.view_h
        cache_key = (fog, width, height)
        overlay = _FOG_CACHE.get(cache_key)
        if overlay is None:
            overlay = pygame.Surface((width, height), pygame.SRCALPHA)
            for index in range(12):
                alpha = 4 + index * 2
                pygame.draw.rect(overlay, (*fog, alpha),
                                 (0, 0, width, height), 16 - index)
            _FOG_CACHE[cache_key] = overlay
        # The vignette lives only in the outer 16 px frame; compositing the
        # four bands is pixel-identical to the full-surface blit and skips
        # the transparent interior.
        width, height = overlay.get_size()
        band = 16
        if height > 2 * band and width > 2 * band:
            surface.blit(overlay, (0, 0), (0, 0, width, band))
            surface.blit(overlay, (0, height - band),
                         (0, height - band, width, band))
            surface.blit(overlay, (0, band), (0, band, band, height - 2 * band))
            surface.blit(overlay, (width - band, band),
                         (width - band, band, band, height - 2 * band))
        else:
            surface.blit(overlay, (0, 0))

    def _draw_entity_bars(self, surface, level, player) -> None:
        for entity in level.entities:
            if not entity.alive or entity is player \
                    or getattr(entity, "concealed", False):
                continue
            if getattr(entity, "pumping", False):
                # The Goo's danger mark: "!!!" above the swelling body.
                tile = (int(entity.x // TILE), int(entity.y // TILE))
                if tile in level.visible:
                    spot = self.camera.project(
                        (entity.x / TILE, entity.y / TILE,
                         1.15 + 0.22 * max(0.8, entity.radius / 11.0)))
                    if spot is not None:
                        font = T.get_font(22, True) if T else pygame.font.Font(None, 26)
                        image = font.render("!!!", True, (236, 76, 62))
                        image.set_alpha(255)
                        surface.blit(image, (int(spot[0] - image.get_width() / 2),
                                             int(spot[1] - image.get_height())))
            if entity.hp >= entity.max_hp and not entity.statuses.effects:
                continue
            tile = (int(entity.x // TILE), int(entity.y // TILE))
            if tile not in level.visible:
                continue
            projected = self.camera.project((entity.x / TILE, entity.y / TILE,
                                             1.35 * max(0.8, entity.radius / 11.0)))
            if projected is None:
                continue
            x, y = int(projected[0]), int(projected[1])
            if not (0 <= x <= self.camera.view_w
                    and 0 <= y <= self.camera.view_h):
                continue
            width = 34 if entity.radius < 20 else 58
            rect = pygame.Rect(x - width // 2, y - 8, width, 5)
            pygame.draw.rect(surface, (36, 22, 20), rect)
            fill = int(width * entity.hp_ratio)
            if getattr(entity, "invulnerable", False):
                color = (136, 134, 140)
            elif entity.team != "player":
                color = (168, 52, 42)
            else:
                color = (92, 156, 74)
            if fill:
                pygame.draw.rect(surface, color, (rect.x, rect.y, fill, rect.h))
            pygame.draw.rect(surface, (128, 100, 54), rect, 1)
            dot_x = rect.x
            for effect in list(entity.statuses.effects.values())[:5]:
                pygame.draw.circle(surface, effect.color, (dot_x, rect.y - 5), 2)
                dot_x += 6

    def _draw_floating(self, surface, level, engine) -> None:
        for item in engine.floating:
            if not level.is_visible_px(item.x, item.y):
                continue
            projected = self.camera.project((item.x / TILE, item.y / TILE, 1.5))
            if projected is None:
                continue
            alpha = 255
            if item.age > item.life * 0.6:
                alpha = int(255 * (1 - (item.age - item.life * 0.6) / (item.life * 0.4)))
            font = T.get_font(15, True) if T else pygame.font.Font(None, 18)
            image = font.render(item.text, True, item.color)
            image.set_alpha(max(0, min(255, alpha)))
            x = int(projected[0] - image.get_width() / 2)
            y = int(projected[1])
            if item.text == "KIVÉDVE":
                # A small shield beside the word shows how the blow was saved.
                self._draw_shield_glyph(surface, (x - 12, y + 3), item.color)
            surface.blit(image, (x + 1, y + 1))
            surface.blit(image, (x, y))

    @staticmethod
    def _draw_shield_glyph(surface, topleft, color) -> None:
        """Tiny heater-shield icon used by the KIVÉDVE text."""
        x, y = int(topleft[0]), int(topleft[1])
        points = [(x, y), (x + 9, y), (x + 9, y + 7), (x + 4, y + 12),
                  (x, y + 7)]
        # A solid pale shield with a dark cross reads at a glance, while an
        # outline only looked like a stray bracket at 15 px text size.
        pygame.draw.polygon(surface, (18, 16, 14),
                            [(px, py + 1) for px, py in points])
        pygame.draw.polygon(surface, color, points)
        pygame.draw.line(surface, (34, 30, 26), (x + 4, y + 2),
                         (x + 4, y + 9), 1)
        pygame.draw.line(surface, (34, 30, 26), (x + 2, y + 5),
                         (x + 7, y + 5), 1)

    def _draw_hover(self, surface, entity, level=None) -> None:
        if level is not None and not level.is_visible_px(entity.x, entity.y):
            return
        from game.render3d.geometry import ring
        mesh = ring(max(0.3, entity.radius / TILE + 0.12), 0.045,
                    (232, 200, 128), segments=18, z0=0.035)
        ox, oy = entity.x / TILE, entity.y / TILE
        points = []
        for vertex in mesh.vertices:
            projected = self.camera.project((ox + vertex[0], oy + vertex[1], vertex[2]))
            if projected is None:
                return
            points.append((int(projected[0]), int(projected[1])))
        pygame.draw.polygon(surface, (232, 200, 128), points, 1)


# Voxel scenery: floors, walls, doors, stairs, furniture and ornaments.
import sys
from game.render3d.scenery import install as _install_scenery
_install_scenery(sys.modules[__name__])
del _install_scenery
