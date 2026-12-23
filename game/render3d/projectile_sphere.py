"""Cached shaded sphere sprites for flying projectiles.

Thrown weapons fly as a clean round projectile instead of their inventory
model.  One SRCALPHA sprite is made per ``(colour, radius)`` and then only
blitted, so a throw costs no mesh work.  The cache serves the world renderer
and the legacy 2D renderer.
"""

from __future__ import annotations

import math

import pygame

_SPHERE_CACHE: dict[tuple, pygame.Surface] = {}
_MAX_CACHE = 64


def sphere_sprite(color, radius: int) -> pygame.Surface:
    """Return the cached lit sphere sprite for ``color`` and ``radius``."""
    try:
        rgb = tuple(max(0, min(255, int(c))) for c in color[:3])
    except Exception:
        rgb = (220, 210, 190)
    radius = max(3, int(radius))
    key = (rgb, radius)
    cached = _SPHERE_CACHE.get(key)
    if cached is not None:
        return cached
    size = radius * 2 + 4
    sprite = pygame.Surface((size, size), pygame.SRCALPHA)
    centre = (size - 1) * 0.5
    outer = (radius + 1.35) / radius
    outer2 = outer * outer
    for py in range(size):
        ny = (py + 0.5 - centre) / radius
        for px in range(size):
            nx = (px + 0.5 - centre) / radius
            d2 = nx * nx + ny * ny
            if d2 <= 1.0:
                nz = math.sqrt(max(0.0, 1.0 - d2))
                # Key light from the upper-left front gives the ball volume.
                diffuse = max(0.0, nx * -0.42 + ny * -0.55 + nz * 0.72)
                factor = 0.40 + 0.82 * diffuse
                base = [min(255, int(c * factor)) for c in rgb]
                spec = max(0.0, nx * -0.34 + ny * -0.44 + nz * 0.83) ** 14
                if spec > 0.02:
                    blend = min(0.88, spec * 1.20)
                    base = [min(255, int(b + (255 - b) * blend)) for b in base]
                sprite.set_at((px, py), (base[0], base[1], base[2], 255))
            elif d2 <= outer2:
                # A thin dark rim keeps the sphere readable over light floors.
                sprite.set_at((px, py), (18, 13, 10, 165))
    if len(_SPHERE_CACHE) >= _MAX_CACHE:
        _SPHERE_CACHE.clear()
    _SPHERE_CACHE[key] = sprite
    return sprite


def draw_projectile_sphere(surface, x: int, y: int, color, radius: int) -> None:
    """Blit the cached sphere (with its soft ground shadow) at ``x, y``."""
    x, y, radius = int(x), int(y), max(3, int(radius))
    sprite = sphere_sprite(color, radius)
    pygame.draw.circle(surface, (20, 14, 10), (x + 2, y + 3), radius + 1)
    surface.blit(sprite, (x - sprite.get_width() // 2,
                          y - sprite.get_height() // 2))


def cached_sphere_count() -> int:
    """Number of cached sphere sprites (test/diagnostic helper)."""
    return len(_SPHERE_CACHE)
