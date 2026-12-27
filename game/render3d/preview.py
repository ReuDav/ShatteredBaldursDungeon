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

from game.render3d.geometry import Color, mix, shade
from game.render3d.models import build_model

YAW = math.radians(38.0)
PITCH = math.radians(26.0)
LIGHT = (0.38, -0.52, 0.76)
# Model height the preview box can show at most, in model units.  Only used
# when a caller asks for relative sizes.
PREVIEW_SPAN = 1.05


# The HUD asks for the same spinning item icons every frame.  A rendered icon
# is cached per size/colour/angle step, so the 3D preview is built once per
# distinct frame instead of ~4 times per displayed frame.
_PREVIEW_CACHE_MAX = 512
_PREVIEW_ANGLE_STEPS = 64


@lru_cache(maxsize=_PREVIEW_CACHE_MAX)
def _preview_surface(width: int, height: int, sprite: str, color: Color,
                     accent: Color | None, angle: float, relative: bool,
                     enchant: Color | None, slant: bool = False):
    """Render (or fetch) the cached icon surface; None for an empty model."""
    mesh = build_model(sprite, color, accent)
    if not mesh.vertices or not mesh.faces:
        return None
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    _render_item_preview(surface, pygame.Rect(0, 0, width, height),
                         mesh, angle, relative, enchant, slant)
    return surface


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
    # Quantize the spin to 64 steps per full turn: the visible pose changes by
    # less than a degree per step, and repeated poses hit the cache.
    step = math.tau / _PREVIEW_ANGLE_STEPS
    angle = round(angle / step) * step
    cached = _preview_surface(
        rect.width, rect.height, sprite, tuple(color),
        None if accent is None else tuple(accent), angle, bool(relative),
        None if enchant is None else tuple(enchant), bool(slant))
    if cached is None:
        return rect
    surface.blit(cached, rect.topleft)
    return rect


def _render_item_preview(surface, rect: pygame.Rect, mesh,
                         angle: float, relative: bool,
                         enchant: Color | None, slant: bool = False) -> None:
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

    pad = 8
    if slant:
        # Up becomes up-right; the steepness follows the shape of the box.
        turn = math.atan2(rect.width, rect.height)
        ct, st = math.cos(turn), math.sin(turn)
        projected = [(x * ct - y * st, x * st + y * ct, d)
                     for x, y, d in projected]
        pad = 3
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
        # of its front face; draw the one turned away first so it never
        # covers its twin.  Real depth differences dwarf this tiny bias.
        if nz > 0.0:
            depth += 1e-4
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
            wave = 0.5 + 0.5 * math.sin((cx + cy) * 0.09 - angle * 3.0)
            rendered = mix(rendered, tuple(enchant), 0.14 + 0.20 * wave)
        pygame.draw.polygon(surface, outline, points)
        pygame.draw.polygon(surface, rendered, points)


def preview_sprite_for(key: str, player=None) -> str:
    from game.data.items import item_visual
    return item_visual(key, player)
