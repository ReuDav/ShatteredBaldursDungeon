"""Small live 3D item preview used by the inventory hover tooltip.

The world renderer needs a dungeon, a light rig and a camera; a tooltip only
needs the object.  This module projects one mesh with a fixed isometric camera
and depth-sorts its faces with pygame polygons, so the tooltip can show the
real item model (rotating slowly) in a 100x100 box.
"""

from __future__ import annotations

from functools import lru_cache
import math

import numpy as np
import pygame

from game.render3d.geometry import Color, Mesh, mix, shade
from game.data.items import weapon_look, worn_key
from game.render3d.models import build_dressed_in_hand, build_model, build_player_parts

YAW = math.radians(38.0)
PITCH = math.radians(26.0)
LIGHT = (0.38, -0.52, 0.76)
# Model height the preview box can show at most, in model units.  Only used
# when a caller asks for relative sizes.
PREVIEW_SPAN = 1.05
#: How much farther a face turned away counts when the faces are sorted.
AWAY_BIAS = 0.04


# The HUD asks for the same spinning item icons every frame.  A rendered icon
# is cached per size/colour/angle step, so the 3D preview is built once per
# distinct frame instead of ~4 times per displayed frame.
_PREVIEW_CACHE_MAX = 512
_PREVIEW_ANGLE_STEPS = 64
_PREVIEW_SMOOTH = 2


@lru_cache(maxsize=_PREVIEW_CACHE_MAX)
def _preview_surface(width: int, height: int, sprite: str, color: Color,
                     accent: Color | None, angle: float, relative: bool,
                     enchant: Color | None, slant: bool = False):
    """Render (or fetch) the cached icon surface; None for an empty model."""
    mesh = build_model(sprite, color, accent)
    if not mesh.vertices or not mesh.faces:
        return None
    # Drawn larger and scaled down, so slanted edges come out smooth.
    k = _PREVIEW_SMOOTH
    surface = pygame.Surface((width * k, height * k), pygame.SRCALPHA)
    _render_item_preview(surface, pygame.Rect(0, 0, width * k, height * k),
                         mesh, angle, relative, enchant, slant, k)
    return pygame.transform.smoothscale(surface, (width, height))


def draw_item_preview(surface, rect: pygame.Rect, sprite: str,
                      color: Color = (200, 180, 120), angle: float = 0.0,
                      accent: Color | None = None,
                      relative: bool = False,
                      enchant: Color | None = None,
                      slant: bool = False) -> pygame.Rect:
    """Draw ``sprite``'s 3D mesh inside ``rect``; returns the used rect.

    By default the mesh is stretched to fill the box, which is what small icons
    want.  With ``relative`` one model unit keeps the same pixel size, so a
    dagger stays visibly shorter than a greatsword instead of both filling
    their preview.  ``slant`` lays a long item across the box corner to corner,
    which makes blades and shafts far larger in a small cell.
    """
    # Quantize the spin to 64 steps per full turn and wrap it: the visible
    # pose changes by less than a degree per step, and repeated turns hit the
    # cache instead of growing the angle without bound.
    step = math.tau / _PREVIEW_ANGLE_STEPS
    angle = round((angle % math.tau) / step) * step
    if angle >= math.tau:
        angle = 0.0
    cached = _preview_surface(
        rect.width, rect.height, sprite, tuple(color),
        None if accent is None else tuple(accent), angle, bool(relative),
        None if enchant is None else tuple(enchant), bool(slant))
    if cached is None:
        return rect
    surface.blit(cached, rect.topleft)
    return rect


#: Round shields are modelled looking along X, everything else along Y.
_SIDEWAYS = frozenset(("buckler", "round_shield", "epic_shield"))


def face_pose(stem: str, turn: float = 0.22) -> float:
    """The angle that shows the front of armour or a shield, turned a little."""
    return turn - YAW + (math.pi / 2 if stem in _SIDEWAYS else 0.0)


def _render_item_preview(surface, rect: pygame.Rect, mesh,
                         angle: float, relative: bool,
                         enchant: Color | None, slant: bool = False,
                         zoom: int = 1) -> None:
    ca, sa = math.cos(angle), math.sin(angle)
    cy, sy = math.cos(YAW), math.sin(YAW)
    cp, sp = math.cos(PITCH), math.sin(PITCH)

    projected: list[tuple[float, float, float]] = []
    for x, y, z in mesh.vertices:
        rx = x * ca - y * sa
        ry = x * sa + y * ca
        sx = rx * cy - ry * sy
        depth = rx * sy + ry * cy
        sy_screen = depth * sp - z * cp
        depth_out = depth * cp + z * sp
        projected.append((sx, sy_screen, depth_out))

    pad = 8 * zoom
    if slant:
        # Up becomes up-right; the steepness follows the shape of the box.
        turn = math.atan2(rect.width, rect.height)
        ct, st = math.cos(turn), math.sin(turn)
        projected = [(x * ct - y * st, x * st + y * ct, d)
                     for x, y, d in projected]
        pad = 3 * zoom
    min_x = min(p[0] for p in projected)
    max_x = max(p[0] for p in projected)
    min_y = min(p[1] for p in projected)
    max_y = max(p[1] for p in projected)
    span_x = max(1e-4, max_x - min_x)
    span_y = max(1e-4, max_y - min_y)
    scale = min((rect.width - pad * 2) / span_x, (rect.height - pad * 2) / span_y)
    if relative:
        scale = min(scale, (rect.height - pad * 2) / PREVIEW_SPAN)
    mid_x = (min_x + max_x) * 0.5
    mid_y = (min_y + max_y) * 0.5

    def to_screen(point) -> tuple[int, int]:
        return (int(rect.centerx + (point[0] - mid_x) * scale),
                int(rect.centery + (point[1] - mid_y) * scale))

    # soft contact shadow (drawn straight onto the transparent preview surface)
    pygame.draw.ellipse(surface, (0, 0, 0, 70),
                        (rect.x + rect.width * 0.22, rect.y + rect.height * 0.68,
                         rect.width * 0.56, rect.height * 0.20))

    faces = []
    for face in mesh.faces:
        if len(face.indices) < 3:
            continue
        verts = [projected[i] for i in face.indices]
        # face normal in the rotated preview space
        ax, ay, az = verts[0]
        bx, by, bz = verts[1]
        cx2, cy2, cz2 = verts[2]
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx2 - ax, cy2 - ay, cz2 - az
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / length, ny / length, nz / length
        facing = abs(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2])
        factor = 0.55 + 0.55 * facing
        if face.glow:
            factor += face.glow * 0.5
        depth = sum(v[2] for v in verts) / len(verts)
        # Two-sided parts (hoods, ears, rags) put a back face exactly on top
        # of its front face, and thin boards nearly so; draw the one turned
        # away well before, so it never covers what stands in front of it.
        if nz > 0.0:
            depth += AWAY_BIAS
        points = [to_screen(v) for v in verts]
        faces.append((depth, face.color, factor, points))

    faces.sort(key=lambda item: item[0], reverse=True)
    outline = (12, 10, 9)
    for _depth, base_color, factor, points in faces:
        rendered = shade(base_color, min(1.65, factor))
        if enchant is not None:
            # A faint moving coat instead of a glowing sphere: one diagonal
            # shimmer band travels across the faces of the model.
            cx = sum(p[0] for p in points) / len(points)
            cy = sum(p[1] for p in points) / len(points)
            wave = 0.5 + 0.5 * math.sin((cx + cy) * 0.09 / zoom - angle * 3.0)
            rendered = mix(rendered, tuple(enchant), 0.14 + 0.20 * wave)
        pygame.draw.polygon(surface, outline, points)
        pygame.draw.polygon(surface, rendered, points)


def clear_preview_caches() -> None:
    """Drop cached item and hero surfaces after inventory knowledge changes."""
    _preview_surface.cache_clear()
    _character_surface.cache_clear()


def preview_sprite_for(key: str, player=None) -> str:
    from game.data.items import item_visual
    return item_visual(key, player)


# ---------------------------------------------------------------------------
# Rotatable hero showcase for the inventory character panel
# ---------------------------------------------------------------------------

_CHARACTER_ANGLE_STEPS = 72
#: Painted this many times larger and scaled down: fine parts stay readable.
_FIGURE_SMOOTH = 3
_FIGURE_PITCH = math.radians(16.0)
#: Where the light comes from, seen from the viewer: (right, towards, up).
_FIGURE_KEY = (-0.42, 0.66, 0.62)


def _placed(mesh: Mesh, offset, basis, stretch: float = 1.0) -> tuple:
    """One part of the figure in body space, as arrays."""
    from game.render3d.renderer3d import _mesh_arrays
    verts, corners, counts, normals, centers, colors, glow = _mesh_arrays(mesh)
    turn = np.array(basis, dtype=np.float64).reshape(3, 3).T
    if stretch != 1.0:
        verts, centers = verts * (1.0, 1.0, stretch), centers * (1.0, 1.0, stretch)
        normals = normals * (1.0, 1.0, 1.0 / stretch)
    return verts @ turn + offset, corners, counts, normals @ turn, centers @ turn + offset, colors, glow


def figure_pieces(sprite: str, color: Color, accent: Color | None, weapon_key: str | None, weapon_color: Color,
                  armor_key: str | None, shield_key: str | None, helm_key: str | None,
                  armor_coat: Color | None = None) -> list[tuple]:
    """The hero of the game itself, standing still: ``(arrays, coat)`` per part.

    Limbs, weapon and both hands come from the rig of the world renderer, so
    whatever he carries sits in the palm exactly as it does in the dungeon.
    """
    from game import whip_settings
    from game.render3d import renderer3d as rig, weapon_pose, whip
    parts = build_player_parts(sprite, color, accent, armor_key, shield_key, helm_key)
    still = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
    pieces = [(_placed(*parts[name], still), armor_coat if name == "torso" else None)
              for name in ("torso", "head", "leg_l", "leg_r")]
    plain, _, look = (weapon_key or "").partition("@")
    weapon = build_dressed_in_hand(plain, int(look or 0), weapon_color) if plain else None
    family = weapon_pose.weapon_family(plain) if plain else "unarmed"
    coat = rig._enchant_color(plain) if plain else None
    arms, hold = {"arm_l": None, "arm_r": None}, None
    second = rig.two_handed_grip_delta(plain) if plain else None
    if second is not None:
        basis, palm, left = rig.two_handed_weapon_pose(plain, second, 0.0)
        hold = (basis, palm)
        arms = {"arm_l": rig._arm_ik(parts["arm_l"][1], left), "arm_r": rig._arm_ik(parts["arm_r"][1], palm)}
    elif weapon is not None and family != "whip":
        basis, palm, arms["arm_r"], arms["arm_l"] = rig.one_handed_weapon_pose(plain)
        hold = (basis, palm)
    swing = weapon_pose.carry_arm_pitch(plain) if family == "whip" else 0.0
    for name, reach in arms.items():
        mesh, offset = parts[name]
        pitch, roll, stretch = reach or (swing if name == "arm_r" else 0.0, 0.0, 1.0)
        pieces.append((_placed(mesh, offset, rig._mat_mul(rig._rot_z(roll), rig._rot_x(pitch)), stretch), None))
    if hold is not None:
        pieces.append((_placed(weapon, hold[1], hold[0]), coat))
    elif family == "whip":
        letter = whip_settings.whip_variant()
        chain, pose = whip.get_chain(letter, 0, weapon_color), whip.get_pose_pool(letter, 0, weapon_color)
        pose.update(0.0, False, False, None, letter)
        root = rig._held_basis(swing, *weapon_pose.weapon_hold_tilt(plain))
        x, y, z = parts["arm_r"][1]
        hand = np.array((x, y + rig.ARM_LENGTH * math.sin(swing), z - rig.ARM_LENGTH * math.cos(swing)))
        pieces.append((_placed(chain.handle, hand, root), coat))
        turn = np.array(root).reshape(3, 3)
        for index, part in enumerate(chain.segments):
            pieces.append((_placed(part, hand + turn @ np.array(pose.positions[index]),
                                   rig._mat_mul(root, pose.bases[index])), coat))
    return pieces


@lru_cache(maxsize=128)
def _character_surface(width: int, height: int, sprite: str, color: Color,
                       accent: Color | None, weapon_key: str | None,
                       weapon_color: Color, armor_key: str | None,
                       shield_key: str | None, helm_key: str | None,
                       yaw: float, close: bool = False,
                       armor_coat: Color | None = None) -> pygame.Surface | None:
    pieces = figure_pieces(sprite, color, accent, weapon_key, weapon_color, armor_key, shield_key,
                           helm_key, armor_coat)
    k = _FIGURE_SMOOTH
    surface = pygame.Surface((width * k, height * k), pygame.SRCALPHA)
    _render_figure(surface, pieces, yaw, close, k)
    return pygame.transform.smoothscale(surface, (width, height))


def _render_figure(surface, pieces, yaw: float, close: bool, k: int) -> None:
    """Light, sort and paint the parts; one body unit keeps its size at every angle."""
    from game.render3d.renderer3d import _enchant_coat
    width, height = surface.get_size()
    c, s = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(_FIGURE_PITCH), math.sin(_FIGURE_PITCH)
    # Columns: to the right, down the screen, away from the viewer.  He faces -Y.
    view = np.array(((c, s * sp, s * cp), (-s, c * sp, c * cp), (0.0, -cp, sp)))
    view[:, 2] *= (1.0, 1.0, -1.0)
    toward = -view[:, 2]
    key = np.array((c, -s, 0.0)) * _FIGURE_KEY[0] + np.array((-s, -c, 0.0)) * _FIGURE_KEY[1] \
        + np.array((0.0, 0.0, 1.0)) * _FIGURE_KEY[2]
    key /= np.linalg.norm(key)
    seen = [arrays[0] @ view for arrays, _coat in pieces]
    mid = 0.62 * cp
    scale = min((height - 16.0 * k) / (1.45 * cp), (width - 16.0 * k) / (1.10 if close else 1.70))
    # A long weapon may make him a little smaller, never tiny.
    top = -min(float(points[:, 1].min()) for points in seen) - mid
    scale = max(4.0, min(scale, max(0.80 * scale, (height * 0.5 - 6.0 * k) / max(0.1, top))))
    middle = np.array((width * 0.5, height * 0.5 + mid * scale + 2 * k))

    floor = height * 0.5 + mid * scale + 5 * k
    shade_w, shade_h = scale * 0.82, max(6.0 * k, scale * 0.22)
    pygame.draw.ellipse(surface, (0, 0, 0, 92), (width * 0.5 - shade_w * 0.5, floor - shade_h * 0.5, shade_w, shade_h))
    pygame.draw.ellipse(surface, (130, 104, 58), (width * 0.5 - shade_w * 0.5, floor - 3 * k, shade_w, 7 * k), k)

    order = []
    for (arrays, coat), points in zip(pieces, seen):
        _verts, corners, counts, normals, centers, colors, glow = arrays
        size = np.linalg.norm(normals, axis=1)
        normals = normals / np.maximum(size, 1e-9)[:, None]
        front = np.flatnonzero(normals @ toward > 0.0)
        light = 0.50 + 0.14 * np.abs(normals[:, 2]) + 0.56 * np.maximum(normals @ key, 0.0) \
            + 0.24 * np.maximum(normals @ toward, 0.0) + 0.45 * glow
        flat = (points[:, :2] * scale + middle).astype(np.int32)
        depth = points[:, 2]
        for face in front.tolist():
            row = corners[face][:counts[face]]
            paint = colors[face] * min(1.7, light[face])
            paint = tuple(int(min(255.0, value)) for value in paint)
            if coat is not None:
                paint = tuple(int(v) for v in _enchant_coat(paint, coat, tuple(centers[face]), 0.0))[:3]
            order.append((float(depth[row].mean()), paint, flat[row].tolist()))
    order.sort(key=lambda item: -item[0])
    polygon = pygame.draw.polygon
    for _depth, paint, outline in order:
        polygon(surface, paint, outline)


def draw_character_preview(surface, rect: pygame.Rect, player,
                           yaw: float = 0.0, close: bool = False) -> pygame.Rect:
    """Draw the live, rotatable hero model inside ``rect``.

    The cache key includes every equipped slot, so equipping, swapping or
    removing a piece changes the silhouette on the very next draw.  The yaw
    is quantised to 72 steps so a full turn costs at most 72 cached views.
    """
    if player is None or rect.width < 8 or rect.height < 8:
        return rect
    step = math.tau / _CHARACTER_ANGLE_STEPS
    yaw = round(float(yaw) / step) * step
    sprite = getattr(player, "sprite", "player_harcos")
    color = tuple(getattr(player, "color", (150, 132, 108)))
    accent_raw = getattr(player, "accent_color", None)
    accent = tuple(accent_raw) if accent_raw is not None else None
    weapon_key = getattr(player, "weapon_key", None) or None
    look = weapon_look(weapon_key, player)
    if look:                    # part of the cache key as well
        weapon_key = f"{weapon_key}@{look}"
    weapon = getattr(player, "weapon", None)
    weapon_color = getattr(weapon, "color", (210, 205, 185))
    if not isinstance(weapon_color, (tuple, list)):
        weapon_color = (210, 205, 185)
    weapon_color = tuple(weapon_color)
    try:
        shield_key = player.active_shield_key
    except Exception:
        shield_key = getattr(player, "shield_key", None)
    shield_key = worn_key(shield_key, player)
    from game.render3d.renderer3d import _enchant_color
    armor_coat = _enchant_color(getattr(player, "armor_key", None))
    armor_key = worn_key(getattr(player, "armor_key", None) or None, player, armor=True)
    helm_key = worn_key(getattr(player, "helm_key", None) or None, player)
    cached = _character_surface(
        rect.width, rect.height, sprite, color, accent, weapon_key,
        weapon_color, armor_key, shield_key, helm_key, yaw, close, armor_coat)
    if cached is not None:
        surface.blit(cached, rect.topleft)
    return rect
