"""Level-up firework star: rises straight up and spins around its own vertical axis.

The star lives in ``engine.level_up_fx`` (x, y, age, life).  This module draws
it in 3D with the active camera: the centre climbs straight up above the
hero, while the five-pointed star rotates around its own middle vertical
(geometric) axis and fades out over two seconds.
"""

from __future__ import annotations

import math

import pygame

from game.config import TILE


def _star_visible(level, effect) -> bool:
    try:
        return level.is_visible_px(effect["x"], effect["y"])
    except Exception:
        return True


def draw_level_up_stars(surface, level, engine, camera) -> None:
    """Draw every active level-up star as a rising, vertical-axis firework."""
    for effect in getattr(engine, "level_up_fx", ()):
        if not _star_visible(level, effect):
            continue
        age = float(effect.get("age", 0.0))
        life = max(0.01, float(effect.get("life", 2.0)))
        progress = max(0.0, min(1.0, age / life))
        alpha = int(255 * max(0.0, 1.0 - progress))
        if alpha <= 3:
            continue
        ex = float(effect["x"]) / TILE
        ey = float(effect["y"]) / TILE
        # Straight up like a firework: the horizontal position never changes.
        z0 = 0.55 + 2.25 * progress
        spin = age * 2.1                 # rotation around the star's vertical axis
        tilt = age * 1.15                # keeps the five points facing the camera
        radius = int(42 + 8 * math.sin(progress * math.pi))
        scale = radius / TILE * 0.72
        points: list[tuple[float, float]] = []
        for index in range(10):
            theta = tilt + index * math.tau / 10.0
            r = scale if index % 2 == 0 else scale * 0.44
            # Star plane contains the vertical axis: vertical = sin(theta),
            # horizontal = cos(theta), then rotate that horizontal vector
            # around the vertical axis through the star's centre.
            vertical = math.sin(theta) * r
            horizontal = math.cos(theta) * r
            wx = ex + math.cos(spin) * horizontal
            wy = ey + math.sin(spin) * horizontal
            wz = z0 + vertical
            projected = camera.project((wx, wy, wz))
            if projected is None:
                points = []
                break
            points.append((float(projected[0]), float(projected[1])))
        if len(points) != 10:
            continue
        center = camera.project((ex, ey, z0))
        if center is None:
            continue
        cx, cy = float(center[0]), float(center[1])
        min_x = int(min(p[0] for p in points) - 16)
        min_y = int(min(p[1] for p in points) - 16)
        max_x = int(max(p[0] for p in points) + 16)
        max_y = int(max(p[1] for p in points) + 16)
        width = max(8, max_x - min_x)
        height = max(8, max_y - min_y)
        layer = pygame.Surface((width, height), pygame.SRCALPHA)
        local = [(px - min_x, py - min_y) for px, py in points]
        pygame.draw.circle(layer, (255, 214, 64, max(0, alpha // 5)),
                           (int(cx - min_x), int(cy - min_y)), radius + 10)
        pygame.draw.polygon(layer, (255, 214, 64, alpha), local)
        pygame.draw.polygon(layer, (255, 248, 190, alpha), local, 2)
        surface.blit(layer, (min_x, min_y))
