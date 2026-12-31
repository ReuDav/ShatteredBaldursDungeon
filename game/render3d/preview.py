"""Small live 3D item preview used by the inventory hover tooltip.

The world renderer needs a dungeon, a light rig and a camera; a tooltip only
needs the object.  This module projects one mesh with a fixed isometric camera
and depth-sorts its faces with pygame polygons, so the tooltip can show the
real item model (rotating slowly) in a 100x100 box.
"""

from __future__ import annotations

from functools import lru_cache
import math

import pygame

from game.render3d.geometry import Color, Mesh, mix, shade
from game.data.items import weapon_look, worn_key
from game.render3d.models import (build_dressed_in_hand, build_model,
                                  build_player_geared)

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
    _AVATAR_MESH_CACHE.clear()


def preview_sprite_for(key: str, player=None) -> str:
    from game.data.items import item_visual
    return item_visual(key, player)


# ---------------------------------------------------------------------------
# Rotatable hero showcase for the inventory character panel
# ---------------------------------------------------------------------------

_CHARACTER_ANGLE_STEPS = 72
_AVATAR_MESH_CACHE: dict[tuple, Mesh] = {}


def avatar_mesh(sprite: str, color: Color, accent: Color | None,
                weapon_key: str | None, weapon_color: Color,
                armor_key: str | None, shield_key: str | None,
                helm_key: str | None) -> Mesh:
    """Worn hero mesh including the held weapon, cached by look."""
    key = (sprite, tuple(color), tuple(accent) if accent else None,
           weapon_key, tuple(weapon_color), armor_key, shield_key, helm_key)
    cached = _AVATAR_MESH_CACHE.get(key)
    if cached is not None:
        return cached
    mesh = Mesh()
    try:
        mesh.add(build_player_geared(sprite, color, accent,
                                     armor_key, shield_key, helm_key))
    except Exception:
        mesh.add(build_model(sprite, color, accent))
    if weapon_key:
        try:
            plain, _, look = weapon_key.partition("@")
            weapon = build_dressed_in_hand(plain, int(look or 0), weapon_color)
            # The hero's right hand sits at +X; the weapon mesh is already in
            # grip space, so one small offset puts it into the palm.
            mesh.add(weapon, offset=(0.32, -0.03, 0.53))
        except Exception:
            pass
    if len(_AVATAR_MESH_CACHE) > 128:
        _AVATAR_MESH_CACHE.clear()
    _AVATAR_MESH_CACHE[key] = mesh
    return mesh


@lru_cache(maxsize=128)
def _character_surface(width: int, height: int, sprite: str, color: Color,
                       accent: Color | None, weapon_key: str | None,
                       weapon_color: Color, armor_key: str | None,
                       shield_key: str | None, helm_key: str | None,
                       yaw: float, close: bool = False) -> pygame.Surface | None:
    mesh = avatar_mesh(sprite, color, accent, weapon_key, weapon_color,
                       armor_key, shield_key, helm_key)
    if not mesh.vertices or not mesh.faces:
        return None
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    _render_character_preview(surface, pygame.Rect(0, 0, width, height),
                              mesh, yaw, close)
    return surface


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
    armor_key = worn_key(getattr(player, "armor_key", None) or None, player)
    helm_key = worn_key(getattr(player, "helm_key", None) or None, player)
    cached = _character_surface(
        rect.width, rect.height, sprite, color, accent, weapon_key,
        weapon_color, armor_key, shield_key, helm_key, yaw, close)
    if cached is not None:
        surface.blit(cached, rect.topleft)
    return rect


_SEAMS: dict[int, tuple] = {}


def _seams(mesh: Mesh) -> dict[int, set[int]]:
    """Edges inside one smooth plate: ``id(face)`` -> the sides without an outline."""
    sides: dict[tuple, list] = {}
    out: dict[int, set[int]] = {}
    for face in mesh.faces:
        if len(face.indices) < 3:
            continue
        p = [mesh.vertices[i] for i in face.indices]
        a, b = [p[1][k] - p[0][k] for k in range(3)], [p[2][k] - p[0][k] for k in range(3)]
        n = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
        size = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
        n = (n[0] / size, n[1] / size, n[2] / size)
        spots = [tuple(round(c * 2000) for c in q) for q in p]
        for i, spot in enumerate(spots):
            edge = tuple(sorted((spot, spots[(i + 1) % len(spots)])))
            sides.setdefault(edge, []).append((face, i, n))
        if size < 0.0005:                   # gems and fine lines would drown in ink
            out[id(face)] = set(range(len(p)))
    for near in sides.values():
        if len(near) != 2:
            continue
        (one, i, n), (two, j, m) = near
        if sum(x * y for x, y in zip(n, m)) > 0.97 and sum(abs(x - y) for x, y in zip(one.color, two.color)) < 40:
            out.setdefault(id(one), set()).add(i)
            out.setdefault(id(two), set()).add(j)
    return out


def _render_character_preview(surface, rect: pygame.Rect, mesh: Mesh,
                              yaw: float, close: bool = False) -> None:
    """Fixed-scale orthographic showcase so dragging never zooms the hero."""
    ca, sa = math.cos(yaw), math.sin(yaw)
    pitch = math.radians(16.0)
    cp, sp = math.cos(pitch), math.sin(pitch)
    raw: list[tuple[float, float, float]] = []
    for x, y, z in mesh.vertices:
        rx = x * ca - y * sa
        ry = x * sa + y * ca
        raw.append((rx, ry * sp - z * cp, ry * cp + z * sp))
    # One model unit keeps the same pixel size at every angle; the body is
    # centred around mid-height 0.62 so the pedestal never reaches the slots.
    mid_z = 0.62
    scale = min((rect.height - 16.0) / (1.45 * cp),
                (rect.width - 16.0) / (1.10 if close else 1.70))
    scale = max(4.0, scale)

    def to_screen(point) -> tuple[int, int]:
        return (int(rect.centerx + point[0] * scale),
                int(rect.centery + (point[1] + mid_z * cp) * scale + 2))

    floor_y = int(rect.centery + (mid_z * cp) * scale + 5)
    shadow_w = int(scale * 0.82)
    shadow_h = max(6, int(scale * 0.22))
    shadow = pygame.Surface((max(2, shadow_w + 8), max(2, shadow_h + 6)),
                            pygame.SRCALPHA)
    pygame.draw.ellipse(shadow, (0, 0, 0, 92),
                        (4, 3, max(2, shadow_w), max(2, shadow_h)))
    surface.blit(shadow, (rect.centerx - shadow.get_width() // 2,
                          floor_y - shadow.get_height() // 2))
    pygame.draw.ellipse(surface, (130, 104, 58),
                        (rect.centerx - shadow_w // 2, floor_y - 3,
                         shadow_w, 7), 1)

    known = _SEAMS.get(id(mesh))
    if known is None:
        if len(_SEAMS) > 32:
            _SEAMS.clear()
        known = _SEAMS[id(mesh)] = (mesh, _seams(mesh))      # the mesh stays alive with its id
    seams = known[1]
    faces = []
    for face in mesh.faces:
        if len(face.indices) < 3:
            continue
        verts = [raw[i] for i in face.indices]
        ax, ay, az = verts[0]
        bx, by, bz = verts[1]
        cx2, cy2, cz2 = verts[2]
        ux, uy, uz = bx - ax, by - ay, bz - az
        vx, vy, vz = cx2 - ax, cy2 - ay, cz2 - az
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx, ny, nz = nx / length, ny / length, nz / length
        facing = abs(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2])
        factor = 0.56 + 0.54 * facing
        if face.glow:
            factor += face.glow * 0.45
        depth = sum(v[2] for v in verts) / len(verts)
        if nz > 0.0:
            depth += AWAY_BIAS
        points = [to_screen(v) for v in verts]
        faces.append((depth, face.color, factor, points, seams.get(id(face), ())))
    faces.sort(key=lambda item: item[0], reverse=True)
    outline = (14, 12, 10)
    for _depth, base_color, factor, points, hidden in faces:
        rendered = shade(base_color, min(1.65, factor))
        pygame.draw.polygon(surface, rendered, points)
        for i, point in enumerate(points):
            if i not in hidden:
                pygame.draw.line(surface, outline, point, points[(i + 1) % len(points)])
