"""Weapon-fit test harness: hilt annotation, self-harm cut detector, report.

Every weapon from the item database is posed with the real held mesh, the real
grip anchor / tilt, the real four-phase attack timeline and the default whip
variant (A - Fonott bőr ostor).  Its surface is tested against a dummy hero's
arm, wrist and hand colliders.  Only the annotated hilt zone may touch the
dummy; any blade, head, tine, limb or lash point deeper than ``grip_tolerance``
counts as a self-hit and drains the dummy's test HP.

Run:
    python helper/weapon_fit_harness.py --analyze
    python helper/weapon_fit_harness.py --gui
    python helper/weapon_fit_harness.py --smoke-test
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np  # noqa: E402

from game import whip_settings  # noqa: E402
from game.data.items import WEAPONS, split_upgrade  # noqa: E402
from game.render3d import weapon_pose as wp  # noqa: E402
from game.render3d import whip as whip_fx  # noqa: E402
from game.render3d.models import (  # noqa: E402
    build_player_parts, build_weapon_in_hand, two_handed_grip_delta,
)
from game.render3d.renderer3d import (  # noqa: E402
    _arm_ik, _held_basis, _mat_mul, _rot_x, _rot_y, hero_pose,
    two_handed_weapon_pose,
)

# ---------------------------------------------------------------------------
# Dummy rig and collision model
# ---------------------------------------------------------------------------

SHOULDER_R = (0.235, -0.01, 0.84)
SHOULDER_L = (-0.235, -0.01, 0.84)
ARM_LEN = 0.47
WRIST_FRAC = 0.44 / 0.47

# Collider radii in metres (hero arm box 0.095 x 0.11, hand sphere 0.055).
R_FOREARM = 0.064
R_WRIST = 0.060
R_HAND = 0.060
R_SHOULDER = 0.072

DUMMY_HP = 100.0
FRAME_COUNT = 30
IDLE_TIMES = (0.0, 0.9)
VARIANT_SUFFIXES = ("", "+1", "+3", "-1", "-3", "!curse1", "!curse3",
                    "+2!curse2")
EDGE_STEP = 0.030

# Baseline before the calibration fixes (filled from the measured first run).
BASELINE_BEFORE: dict[str, dict] = {
    'assassins_blade': {"self_hit_hp": 25.55, "max_penetration_mm": 34.11, "status": 'NEEDS_OFFSET'},
    'bastard_sword': {"self_hit_hp": 24.92, "max_penetration_mm": 31.85, "status": 'NEEDS_OFFSET'},
    'battle_axe': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'bolas': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'boomerang': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'bow': {"self_hit_hp": 29.73, "max_penetration_mm": 49.78, "status": 'NEEDS_OFFSET'},
    'broadsword': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'club': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'composite_longbow': {"self_hit_hp": 27.71, "max_penetration_mm": 44.57, "status": 'NEEDS_OFFSET'},
    'crossbow': {"self_hit_hp": 20.32, "max_penetration_mm": 15.43, "status": 'NEEDS_OFFSET'},
    'cudgel': {"self_hit_hp": 28.88, "max_penetration_mm": 45.99, "status": 'NEEDS_OFFSET'},
    'curare_dart': {"self_hit_hp": 28.14, "max_penetration_mm": 43.37, "status": 'NEEDS_OFFSET'},
    'dagger': {"self_hit_hp": 28.27, "max_penetration_mm": 43.82, "status": 'NEEDS_OFFSET'},
    'dart': {"self_hit_hp": 27.96, "max_penetration_mm": 43.01, "status": 'NEEDS_OFFSET'},
    'dirk': {"self_hit_hp": 27.19, "max_penetration_mm": 39.95, "status": 'NEEDS_OFFSET'},
    'fishing_spear': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'flail': {"self_hit_hp": 23.54, "max_penetration_mm": 26.92, "status": 'NEEDS_OFFSET'},
    'force_cube': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'glaive': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'greataxe': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'greatsword': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'hand_axe': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'heavy_boomerang': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'heavy_crossbow': {"self_hit_hp": 19.59, "max_penetration_mm": 12.82, "status": 'NEEDS_OFFSET'},
    'incendiary_dart': {"self_hit_hp": 28.14, "max_penetration_mm": 43.37, "status": 'NEEDS_OFFSET'},
    'javelin': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'katana': {"self_hit_hp": 24.68, "max_penetration_mm": 31.01, "status": 'NEEDS_OFFSET'},
    'knuckleduster': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'kunai': {"self_hit_hp": 30.23, "max_penetration_mm": 50.81, "status": 'NEEDS_OFFSET'},
    'light_crossbow': {"self_hit_hp": 24.1, "max_penetration_mm": 28.93, "status": 'NEEDS_OFFSET'},
    'longbow': {"self_hit_hp": 25.47, "max_penetration_mm": 38.81, "status": 'NEEDS_OFFSET'},
    'longsword': {"self_hit_hp": 25.31, "max_penetration_mm": 33.26, "status": 'NEEDS_OFFSET'},
    'mace': {"self_hit_hp": 28.61, "max_penetration_mm": 45.42, "status": 'NEEDS_OFFSET'},
    'mage_staff': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'morning_star': {"self_hit_hp": 29.24, "max_penetration_mm": 47.27, "status": 'NEEDS_OFFSET'},
    'pickaxe': {"self_hit_hp": 9.95, "max_penetration_mm": 13.95, "status": 'NEEDS_OFFSET'},
    'poisoned_dagger': {"self_hit_hp": 28.23, "max_penetration_mm": 43.68, "status": 'NEEDS_OFFSET'},
    'quarterstaff': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'rapier': {"self_hit_hp": 24.08, "max_penetration_mm": 28.84, "status": 'NEEDS_OFFSET'},
    'runic_blade': {"self_hit_hp": 24.15, "max_penetration_mm": 29.1, "status": 'NEEDS_OFFSET'},
    'sai': {"self_hit_hp": 23.35, "max_penetration_mm": 26.23, "status": 'NEEDS_OFFSET'},
    'scimitar': {"self_hit_hp": 26.05, "max_penetration_mm": 35.89, "status": 'NEEDS_OFFSET'},
    'shortbow': {"self_hit_hp": 23.21, "max_penetration_mm": 28.7, "status": 'NEEDS_OFFSET'},
    'shortsword': {"self_hit_hp": 24.34, "max_penetration_mm": 29.77, "status": 'NEEDS_OFFSET'},
    'shuriken': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'sickle': {"self_hit_hp": 24.28, "max_penetration_mm": 29.56, "status": 'NEEDS_OFFSET'},
    'sling': {"self_hit_hp": 28.9, "max_penetration_mm": 46.09, "status": 'NEEDS_OFFSET'},
    'spear': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'stone_gauntlet': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'sword': {"self_hit_hp": 24.46, "max_penetration_mm": 30.23, "status": 'NEEDS_OFFSET'},
    'throwing_club': {"self_hit_hp": 25.33, "max_penetration_mm": 33.33, "status": 'NEEDS_OFFSET'},
    'throwing_hammer': {"self_hit_hp": 28.95, "max_penetration_mm": 46.24, "status": 'NEEDS_OFFSET'},
    'throwing_knife': {"self_hit_hp": 30.0, "max_penetration_mm": 49.99, "status": 'NEEDS_OFFSET'},
    'throwing_spear': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'throwing_stone': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'tipped_dart': {"self_hit_hp": 28.14, "max_penetration_mm": 43.37, "status": 'NEEDS_OFFSET'},
    'tomahawk': {"self_hit_hp": 20.26, "max_penetration_mm": 15.22, "status": 'NEEDS_OFFSET'},
    'trident': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'wand': {"self_hit_hp": 21.46, "max_penetration_mm": 19.48, "status": 'NEEDS_OFFSET'},
    'war_hammer': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'war_scythe': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'whip': {"self_hit_hp": 0.0, "max_penetration_mm": 0.0, "status": 'PASS'},
    'worn_shortsword': {"self_hit_hp": 23.32, "max_penetration_mm": 26.15, "status": 'NEEDS_OFFSET'},
}


def _norm(v):
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-12:
        return (0.0, 0.0, 0.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _apply(basis, point, offset=(0.0, 0.0, 0.0), extra=(0.0, 0.0, 0.0)):
    x, y, z = point
    return (offset[0] + extra[0] + basis[0] * x + basis[1] * y + basis[2] * z,
            offset[1] + extra[1] + basis[3] * x + basis[4] * y + basis[5] * z,
            offset[2] + extra[2] + basis[6] * x + basis[7] * y + basis[8] * z)


def _mesh_samples(mesh) -> np.ndarray:
    """Dense surface sample points (vertices, subdivided edges, centroids)."""
    verts = np.asarray(mesh.vertices, dtype=np.float64)
    if len(verts) == 0:
        return verts.reshape(0, 3)
    chunks = [verts]
    sources = verts
    faces = mesh.faces
    edge_points: list[tuple[float, float, float]] = []
    centroids: list[tuple[float, float, float]] = []
    seen_edges = set()
    for face in faces:
        idx = face.indices
        count = len(idx)
        if count < 3:
            continue
        pts = [sources[i] for i in idx]
        acc = [0.0, 0.0, 0.0]
        for point in pts:
            acc[0] += point[0]
            acc[1] += point[1]
            acc[2] += point[2]
        centroids.append((acc[0] / count, acc[1] / count, acc[2] / count))
        for k in range(count):
            i0 = idx[k]
            i1 = idx[(k + 1) % count]
            key = (i0, i1) if i0 <= i1 else (i1, i0)
            if key in seen_edges:
                continue
            seen_edges.add(key)
            a, b = sources[i0], sources[i1]
            dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            length = math.sqrt(dx * dx + dy * dy + dz * dz)
            if length < 1e-6:
                continue
            steps = int(length / EDGE_STEP) + 1
            for s in range(1, steps):
                t = s / steps
                edge_points.append((a[0] + dx * t, a[1] + dy * t, a[2] + dz * t))
    if edge_points:
        chunks.append(np.asarray(edge_points, dtype=np.float64))
    if centroids:
        chunks.append(np.asarray(centroids, dtype=np.float64))
    return np.concatenate(chunks, axis=0)


_SAMPLE_CACHE: dict[tuple, np.ndarray] = {}


def _local_samples(key: str, tag: str = "body") -> np.ndarray:
    cache_key = (key, tag)
    cached = _SAMPLE_CACHE.get(cache_key)
    if cached is not None:
        return cached
    weight = WEAPONS[split_upgrade(key)[0]]
    if tag == "body":
        mesh = build_weapon_in_hand(key, weight.color)
    elif tag == "whip_handle":
        letter = whip_settings.normalize(whip_settings.whip_variant())
        mesh = whip_fx.get_chain(letter, 0, weight.color).handle
    else:  # whip lash segment
        letter = whip_settings.normalize(whip_settings.whip_variant())
        chain = whip_fx.get_chain(letter, 0, weight.color)
        mesh = chain.segments[int(tag.split(":")[1])]
    samples = _mesh_samples(mesh)
    _SAMPLE_CACHE[cache_key] = samples
    return samples


def _arm_colliders(shoulder, palm, side: str, stretch: float = 1.0):
    """Forearm, wrist, hand and shoulder colliders for one arm."""
    dx = palm[0] - shoulder[0]
    dy = palm[1] - shoulder[1]
    dz = palm[2] - shoulder[2]
    wrist = (shoulder[0] + dx * WRIST_FRAC,
             shoulder[1] + dy * WRIST_FRAC,
             shoulder[2] + dz * WRIST_FRAC)
    return (
        {"bone": f"{side}_forearm", "kind": "capsule", "a": shoulder,
         "b": wrist, "r": R_FOREARM},
        {"bone": f"{side}_wrist", "kind": "sphere", "a": wrist, "b": wrist,
         "r": R_WRIST},
        {"bone": f"{side}_hand", "kind": "capsule", "a": wrist, "b": palm,
         "r": R_HAND},
        {"bone": f"{side}_shoulder", "kind": "sphere", "a": shoulder,
         "b": shoulder, "r": R_SHOULDER},
    )


def _collision_stats(points: np.ndarray, hilt_mask: np.ndarray, colliders,
                     tolerance: float):
    """Worst non-hilt penetration over the colliders for one pose.

    Returns ``(depth, contact, normal, bone)`` or ``None``.
    """
    if len(points) == 0:
        return None
    active = ~hilt_mask
    if not np.any(active):
        return None
    pts = points[active]
    worst = None
    for col in colliders:
        a = np.asarray(col["a"], dtype=np.float64)
        b = np.asarray(col["b"], dtype=np.float64)
        seg = b - a
        seg_len2 = float(seg @ seg)
        if seg_len2 < 1e-12:
            closest = np.broadcast_to(a, pts.shape)
        else:
            t = np.clip(((pts - a) @ seg) / seg_len2, 0.0, 1.0)
            closest = a + t[:, None] * seg
        delta = pts - closest
        dist = np.sqrt(np.sum(delta * delta, axis=1))
        depth = col["r"] - dist
        idx = int(np.argmax(depth))
        best = float(depth[idx])
        if best <= tolerance:
            continue
        if worst is None or best > worst[0]:
            point = pts[idx]
            if dist[idx] > 1e-9:
                normal = tuple(float(v / dist[idx]) for v in delta[idx])
            else:
                normal = (0.0, 0.0, 1.0)
            worst = (best, tuple(float(v) for v in point), normal, col["bone"])
    return worst


def _whip_attack_progress(anim_progress, hit_fraction):
    """Same 0.70 internal crack remap the main renderer applies."""
    if anim_progress is None:
        return None
    if hit_fraction is None:
        return anim_progress
    if anim_progress <= hit_fraction:
        return 0.70 * (anim_progress / max(1e-6, hit_fraction))
    return 0.70 + 0.30 * ((anim_progress - hit_fraction)
                          / max(1e-6, 1.0 - hit_fraction))


def scene_pose(weapon_key: str, anim_progress: float | None = None,
               hit_fraction: float | None = None, time_s: float = 0.0
               ) -> dict:
    """Build the held weapon, arm poses and colliders for one pose.

    Uses the exact transforms of ``Renderer3D._append_player`` (one-handed
    carry, two-handed IK, fist wear, articulated whip chain, per-family attack
    timeline) without touching any save or game state.
    """
    spec = wp.grip_spec(weapon_key)
    family = spec["family"]
    weight = WEAPONS[split_upgrade(weapon_key)[0]]
    swing = (wp.attack_pose(family, anim_progress, hit_fraction)
             if anim_progress is not None else None)
    parts = []  # dicts: mesh, basis, offset, extra, stretch, role, hilt
    colliders = []
    info = {"weapon_key": weapon_key, "family": family, "spec": spec,
            "swing": swing, "time_s": time_s}

    two_hand_sep = two_handed_grip_delta(weapon_key)
    if two_hand_sep is not None:
        basis, origin, left_target = two_handed_weapon_pose(
            weapon_key, two_hand_sep, time_s, False, False,
            attack_progress=anim_progress, hit_fraction=hit_fraction)
        mesh = build_weapon_in_hand(weapon_key, weight.color)
        parts.append({"mesh": mesh, "basis": basis, "offset": origin,
                      "extra": (0.0, 0.0, 0.0), "stretch": 1.0,
                      "role": "weapon", "hilt": False})
        ik_r = _arm_ik(SHOULDER_R, origin)
        ik_l = _arm_ik(SHOULDER_L, left_target)
        colliders += _arm_colliders(SHOULDER_R, origin, "right", ik_r[2])
        colliders += _arm_colliders(SHOULDER_L, left_target, "left", ik_l[2])
        info["arm_r"] = {"pitch": ik_r[0], "roll": ik_r[1], "stretch": ik_r[2],
                         "palm": origin}
        info["arm_l"] = {"pitch": ik_l[0], "roll": ik_l[1], "stretch": ik_l[2],
                         "palm": left_target}
        info["weapon_basis"] = basis
        info["weapon_offset"] = origin
    else:
        fist_weapon = spec["family"] == "fist"
        grip_len = 0.36 if fist_weapon else 0.47
        angles, _bob = hero_pose(False, time_s, None)
        carry = wp.carry_arm_pitch(weapon_key)
        pitch = carry + (swing["arm"] if swing is not None else angles["arm_r"])
        hand = (SHOULDER_R[0],
                SHOULDER_R[1] + grip_len * math.sin(pitch),
                SHOULDER_R[2] - grip_len * math.cos(pitch))
        colliders += _arm_colliders(SHOULDER_R, hand, "right")
        info["arm_r"] = {"pitch": pitch, "roll": 0.0, "stretch": 1.0,
                         "palm": hand}
        info["arm_l"] = {"pitch": angles["arm_l"], "roll": 0.0,
                         "stretch": 1.0,
                         "palm": (SHOULDER_L[0],
                                  SHOULDER_L[1] + ARM_LEN * math.sin(
                                      angles["arm_l"]),
                                  SHOULDER_L[2] - ARM_LEN * math.cos(
                                      angles["arm_l"]))}
        if spec["family"] == "whip":
            letter = whip_settings.normalize(whip_settings.whip_variant())
            chain = whip_fx.get_chain(letter, 0, weight.color)
            pose = whip_fx.get_pose_pool(letter, 0, weight.color)
            whip_attack = _whip_attack_progress(anim_progress, hit_fraction)
            pose.update(time_s, False, False, whip_attack, letter)
            tilt_x, tilt_y = wp.weapon_hold_tilt(weapon_key)
            extra_pitch = swing["weapon_pitch"] if swing is not None else 0.0
            root_roll = swing["roll"] if swing is not None else 0.0
            root_yaw = swing["yaw"] if swing is not None else 0.0
            basis = _held_basis(pitch + extra_pitch, tilt_x, tilt_y,
                                root_roll, root_yaw)
            push = swing["forward"] if swing is not None else 0.0
            side = swing["side"] if swing is not None else 0.0
            lift = swing["lift"] if swing is not None else 0.0
            root_extra = (side, -push, lift)
            parts.append({"mesh": chain.handle, "basis": basis,
                          "offset": hand, "extra": root_extra, "stretch": 1.0,
                          "role": "handle", "hilt": True})
            info["weapon_basis"] = basis
            info["weapon_offset"] = (hand[0] + side, hand[1] - push,
                                     hand[2] + lift)
            for index, seg_mesh in enumerate(chain.segments):
                seg_basis = _mat_mul(basis, pose.bases[index])
                lx, ly, lz = pose.positions[index]
                wx = basis[0] * lx + basis[1] * ly + basis[2] * lz
                wy = basis[3] * lx + basis[4] * ly + basis[5] * lz
                wz = basis[6] * lx + basis[7] * ly + basis[8] * lz
                offset = (hand[0] + wx, hand[1] + root_extra[1] + wy,
                          hand[2] + wz)
                parts.append({"mesh": seg_mesh, "basis": seg_basis,
                              "offset": offset, "extra": (0.0, 0.0, 0.0),
                              "stretch": 1.0,
                              "role": f"lash:{index}", "hilt": False})
        elif fist_weapon:
            extra_pitch = swing["weapon_pitch"] if swing is not None else 0.0
            basis = _mat_mul(_rot_x(pitch + extra_pitch), _rot_y(math.pi))
            extra = (0.0, -swing["forward"], 0.0) if swing is not None else (
                0.0, 0.0, 0.0)
            mesh = build_weapon_in_hand(weapon_key, weight.color)
            parts.append({"mesh": mesh, "basis": basis, "offset": hand,
                          "extra": extra, "stretch": 1.0,
                          "role": "weapon", "hilt": False})
            info["weapon_basis"] = basis
            info["weapon_offset"] = (hand[0] + extra[0], hand[1] + extra[1],
                                     hand[2] + extra[2])
        else:
            tilt_x, tilt_y = wp.weapon_hold_tilt(weapon_key)
            if swing is not None:
                basis = _held_basis(pitch + swing["weapon_pitch"], tilt_x,
                                    tilt_y, swing["roll"], swing["yaw"])
                extra = (swing["side"], -swing["forward"], swing["lift"])
            else:
                basis = _held_basis(pitch, tilt_x, tilt_y)
                extra = (0.0, 0.0, 0.0)
            mesh = build_weapon_in_hand(weapon_key, weight.color)
            parts.append({"mesh": mesh, "basis": basis, "offset": hand,
                          "extra": extra, "stretch": 1.0,
                          "role": "weapon", "hilt": False})
            info["weapon_basis"] = basis
            info["weapon_offset"] = (hand[0] + extra[0], hand[1] + extra[1],
                                     hand[2] + extra[2])
    info["parts"] = parts
    info["colliders"] = colliders
    return info


def evaluate_scene(scene: dict):
    """Return worst self-hit for a scene or None."""
    spec = scene["spec"]
    bounds = spec["grip_bounds"]
    low, high = bounds["z_min"], bounds["z_max"]
    whole = bounds["whole"]
    tolerance = bounds["tolerance"]
    worst = None
    for part in scene["parts"]:
        role = part["role"]
        if role == "handle":
            tag = "whip_handle"
            samples = _local_samples(scene["weapon_key"], tag)
            hilt_mask = np.ones(len(samples), dtype=bool)
        elif role.startswith("lash:"):
            tag = role
            samples = _local_samples(scene["weapon_key"], tag)
            hilt_mask = np.zeros(len(samples), dtype=bool)
        else:
            samples = _local_samples(scene["weapon_key"], "body")
            if whole:
                hilt_mask = np.ones(len(samples), dtype=bool)
            else:
                zs = samples[:, 2]
                hilt_mask = (zs >= low - 1e-9) & (zs <= high + 1e-9)
        basis = part["basis"]
        pts = samples @ np.asarray(basis, dtype=np.float64).reshape(3, 3).T
        offset = part["offset"]
        extra = part["extra"]
        pts = pts + np.asarray((offset[0] + extra[0], offset[1] + extra[1],
                                offset[2] + extra[2]), dtype=np.float64)
        hit = _collision_stats(pts, hilt_mask, scene["colliders"], tolerance)
        if hit is not None and (worst is None or hit[0] > worst[0]):
            worst = hit
    return worst


def _timeline(key: str):
    spec = wp.grip_spec(key)
    duration = float(getattr(WEAPONS[split_upgrade(key)[0]], "windup", 0.25))
    total = duration + spec["recovery_s"]
    hit_fraction = duration / total
    return duration, total, hit_fraction


def phase_of(key: str, progress: float | None, hit_fraction: float) -> str:
    if progress is None:
        return "idle"
    return wp.attack_pose(wp.weapon_family(key), progress, hit_fraction)["phase"]


def run_weapon(key: str, variant: str | None = None,
               collect_events: bool = False) -> dict:
    """Run idle + full attack clip on one weapon and score self-hits."""
    base_key = key
    stem = split_upgrade(base_key)[0]
    old_variant = whip_settings.whip_variant()
    if variant is not None:
        whip_settings.set_whip_variant(variant)
    try:
        spec = wp.grip_spec(base_key)
        duration, total, hit_frac = _timeline(base_key)
        hp = DUMMY_HP
        last_hit_t = -1e9
        worst_depth = 0.0
        max_depth = 0.0
        collisions = []
        frames = 0

        def _score(progress, time_s, phase):
            nonlocal hp, last_hit_t, worst_depth, max_depth, frames
            scene = scene_pose(base_key, progress, hit_frac if progress is not None
                               else None, time_s)
            hit = evaluate_scene(scene)
            frames += 1
            if hit is None:
                return
            depth, point, normal, bone = hit
            if depth > max_depth:
                max_depth = depth
            # One wound when the arm was not already cut in the last 60 ms.
            if time_s - last_hit_t >= 0.06 or last_hit_t < 0:
                damage = 8.0 + 140.0 * depth
                hp = max(0.0, hp - damage)
                worst_depth = max(worst_depth, depth)
                last_hit_t = time_s
            if collect_events:
                collisions.append({
                    "weapon_id": base_key,
                    "variant": (variant or whip_settings.whip_variant()
                                if spec["family"] == "whip" else "base"),
                    "phase": phase,
                    "t_norm": round(float(progress), 4) if progress is not None
                    else None,
                    "penetration_depth": round(depth, 5),
                    "contact_point": [round(v, 4) for v in point],
                    "contact_normal": [round(v, 4) for v in normal],
                    "hand_bone": bone,
                })

        for idle_time in IDLE_TIMES:
            _score(None, idle_time, "idle")
        for i in range(FRAME_COUNT + 1):
            t = i / FRAME_COUNT
            phase = phase_of(base_key, t, hit_frac)
            _score(t, t * total, phase)
        return {
            "weapon_id": base_key,
            "name": WEAPONS[stem].name,
            "family": spec["family"],
            "two_handed": bool(spec["two_handed"]),
            "worn": bool(spec["worn"]),
            "variant": variant or (whip_settings.whip_variant()
                                   if spec["family"] == "whip" else "base"),
            "grip_bounds": spec["grip_bounds"],
            "hilt_segments": [dict(seg) for seg in spec["hilt_segments"]],
            "frames": frames,
            "self_hit_hp": round(DUMMY_HP - hp, 2),
            "max_penetration_mm": round(max_depth * 1000.0, 2),
            "status": "PASS" if max_depth <= 0.0 else "NEEDS_OFFSET",
            "collisions": collisions,
        }
    finally:
        if variant is not None:
            whip_settings.set_whip_variant(old_variant)


def analyze_all() -> dict:
    """Test every weapon in the database plus upgrade/curse variants."""
    rows = []
    all_collisions = []
    for key in WEAPONS:
        result = run_weapon(key, collect_events=True)
        collisions = result.pop("collisions")
        all_collisions.extend(collisions)
        # Upgrade / curse / blessed keys share the stem geometry; verify them
        # explicitly so every +N, -N, !curseN and combined key is covered.
        variant_ok = True
        for suffix in VARIANT_SUFFIXES[1:]:
            variant_key = key + suffix
            check = run_weapon(variant_key)
            if check["status"] != "PASS":
                variant_ok = False
        result["variants_checked"] = len(VARIANT_SUFFIXES)
        result["variants_status"] = "PASS" if variant_ok else "FAIL"
        rows.append(result)
    rows.sort(key=lambda r: (-r["self_hit_hp"], -r["max_penetration_mm"],
                             r["weapon_id"]))
    total = len(rows)
    passed = sum(1 for r in rows if r["status"] == "PASS")
    failing = sum(1 for r in rows if r["status"] != "PASS")
    report = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "whip_variant": whip_settings.whip_variant(),
        "dummy": {"hp": DUMMY_HP, "colliders": ["forearm", "wrist", "hand",
                                                "shoulder"],
                  "grip_tolerance_m": wp.GRIP_TOLERANCE_M},
        "frames_per_weapon": 2 * len(IDLE_TIMES) + FRAME_COUNT + 1,
        "summary": {
            "weapons": total,
            "pass": passed,
            "needs_offset": failing,
            "variant_checks": total * (len(VARIANT_SUFFIXES) - 1),
            "total_collisions": len(all_collisions),
        },
        "weapons": rows,
        "collisions": all_collisions,
    }
    return report


def attach_before(report: dict) -> None:
    """Add the stored before-calibration columns to a fresh report."""
    for row in report["weapons"]:
        before = BASELINE_BEFORE.get(row["weapon_id"], {})
        row["before_self_hit_hp"] = before.get("self_hit_hp", row["self_hit_hp"])
        row["before_max_penetration_mm"] = before.get(
            "max_penetration_mm", row["max_penetration_mm"])
        row["before_status"] = before.get("status", row["status"])


def write_reports(report: dict, out_dir: Path) -> tuple[Path, Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "weapon_fit_report.json"
    csv_path = out_dir / "weapon_fit_report.csv"
    txt_path = out_dir / "weapon_fit_report.txt"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False),
                         encoding="utf-8")
    fields = ("weapon_id", "name", "family", "variant", "status",
              "before_status", "self_hit_hp", "before_self_hit_hp",
              "max_penetration_mm", "before_max_penetration_mm",
              "two_handed", "worn", "variants_checked", "variants_status",
              "frames", "grip_z_min", "grip_z_max", "grip_tolerance_m")
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in report["weapons"]:
            bounds = row["grip_bounds"]
            writer.writerow({
                "weapon_id": row["weapon_id"], "name": row["name"],
                "family": row["family"], "variant": row["variant"],
                "status": row["status"],
                "before_status": row.get("before_status", row["status"]),
                "self_hit_hp": row["self_hit_hp"],
                "before_self_hit_hp": row.get("before_self_hit_hp",
                                              row["self_hit_hp"]),
                "max_penetration_mm": row["max_penetration_mm"],
                "before_max_penetration_mm": row.get(
                    "before_max_penetration_mm", row["max_penetration_mm"]),
                "two_handed": int(row["two_handed"]),
                "worn": int(row["worn"]),
                "variants_checked": row["variants_checked"],
                "variants_status": row["variants_status"],
                "frames": row["frames"],
                "grip_z_min": bounds["z_min"],
                "grip_z_max": bounds["z_max"],
                "grip_tolerance_m": bounds["tolerance"],
            })
    summary = report["summary"]
    lines = [
        "Weapon-fit harness - hilt annotation and self-harm cut report",
        f"Generated: {report['generated']}",
        f"Whip variant: {report['whip_variant']}",
        f"Weapons: {summary['weapons']} | PASS: {summary['pass']} | "
        f"NEEDS_OFFSET: {summary['needs_offset']} | "
        f"Variant checks: {summary['variant_checks']} | "
        f"Collisions: {summary['total_collisions']}",
        "",
        f"{'weapon_id':20s} {'family':17s} {'before HP':>9s} {'after HP':>8s} "
        f"{'before mm':>9s} {'after mm':>8s}  status",
    ]
    for row in report["weapons"]:
        lines.append(
            f"{row['weapon_id']:20s} {row['family']:17s} "
            f"{row.get('before_self_hit_hp', row['self_hit_hp']):9.1f} "
            f"{row['self_hit_hp']:8.1f} "
            f"{row.get('before_max_penetration_mm', row['max_penetration_mm']):9.2f} "
            f"{row['max_penetration_mm']:8.2f}  "
            f"{row.get('before_status', row['status'])} -> {row['status']}")
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, csv_path, txt_path


def default_report_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return ROOT


def print_summary(report: dict) -> None:
    s = report["summary"]
    print(f"Weapon-fit harness: {s['weapons']} weapons, PASS {s['pass']}, "
          f"NEEDS_OFFSET {s['needs_offset']}, "
          f"variant checks {s['variant_checks']}, "
          f"collisions {s['total_collisions']}")
    for row in report["weapons"]:
        if row["status"] != "PASS" or row.get("before_status", "PASS") != "PASS":
            print(f"  {row['weapon_id']:20s} {row['family']:15s} "
                  f"before={row.get('before_status', row['status'])} "
                  f"{row.get('before_self_hit_hp', 0):5.1f} HP / "
                  f"{row.get('before_max_penetration_mm', 0):6.2f} mm -> "
                  f"after={row['status']} {row['self_hit_hp']:5.1f} HP / "
                  f"{row['max_penetration_mm']:6.2f} mm")


def smoke_test() -> int:
    report = analyze_all()
    attach_before(report)
    out = default_report_dir()
    paths = write_reports(report, out)
    print_summary(report)
    print("reports:", ", ".join(str(p) for p in paths))
    ok = report["summary"]["needs_offset"] == 0
    print("smoke:", "OK" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Weapon-fit test harness")
    parser.add_argument("--analyze", action="store_true",
                        help="run the full self-harm analysis and write reports")
    parser.add_argument("--smoke-test", action="store_true",
                        help="headless analysis smoke test")
    parser.add_argument("--gui", action="store_true",
                        help="open the interactive visual debug view")
    parser.add_argument("--weapon", default=None,
                        help="start weapon key for --gui / single-weapon analysis")
    parser.add_argument("--variant", default=None,
                        help="whip variant A/B/C (default: game default A)")
    parser.add_argument("--report-dir", default=None)
    parser.add_argument("--capture", default=None,
                        help="headless PNG capture of one debug frame")
    parser.add_argument("--phase", default="snap",
                        choices=("idle", "windup", "snap", "follow",
                                 "recovery"))
    args = parser.parse_args(argv)
    if args.smoke_test:
        return smoke_test()
    if args.capture:
        from helper.weapon_fit_view import render_still
        return render_still(args.capture, args.weapon or "whip", args.phase,
                            args.variant)
    if args.gui or not args.analyze:
        return run_gui(args.weapon, args.variant)
    report = analyze_all()
    attach_before(report)
    out = Path(args.report_dir) if args.report_dir else default_report_dir()
    paths = write_reports(report, out)
    print_summary(report)
    print("reports:", ", ".join(str(p) for p in paths))
    return 0 if report["summary"]["needs_offset"] == 0 else 1


def run_gui(weapon_key: str | None = None, variant: str | None = None) -> int:
    from helper.weapon_fit_view import run_view
    return run_view(weapon_key, variant)


if __name__ == "__main__":
    raise SystemExit(main())
