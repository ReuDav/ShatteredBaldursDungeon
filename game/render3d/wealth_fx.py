"""The flare of the ring of wealth: rays of light turning over a lucky find."""

from __future__ import annotations

import math

import pygame

TAU = math.tau


def _tone(color, light: float, strength: float):
    """Colour of light to add: ``light`` whitens it, ``strength`` dims it."""
    return tuple(min(255, int((c + (255 - c) * light) * strength)) for c in color)


def _flare(stage, fx, x, y, u):
    """Rays that turn like a wheel, a warm core and sparks that rise and go out."""
    color, grade = fx["color"], int(fx.get("grade", 0))
    middle = stage.at(x, y, 0.32)
    if middle is None:
        return
    size = stage.scale(x, y, 0.32)
    # In at once, steady, out during the last third.
    strength = min(1.0, u / 0.06) * min(1.0, (1.0 - u) / 0.35)
    if strength <= 0.01:
        return
    beat = 0.93 + 0.07 * math.sin(u * TAU * 5.0)
    rays, reach = 6 + grade, size * (0.85 + 0.12 * grade) * beat
    half = int(reach * 1.1) + 4
    layer = pygame.Surface((half * 2, half * 2))            # black adds nothing
    cx = cy = half
    for radius, share in ((0.62, 0.10), (0.44, 0.17), (0.28, 0.30)):        # the glow around it
        pygame.draw.circle(layer, _tone(color, 0.05, share * strength), (cx, cy), int(reach * radius))
    for turn, wide, light, force in ((u * TAU * 0.70, 0.150, 0.0, 0.42), (-u * TAU * 0.45 + 0.3, 0.085, 0.45, 0.60)):
        for length, share in ((1.0, 0.45), (0.74, 0.75), (0.48, 1.0)):      # brighter towards the middle
            for i in range(rays):
                a, tip = turn + TAU * i / rays, reach * length
                pygame.draw.polygon(layer, _tone(color, light + 0.25 * (1.0 - length), force * share * strength), (
                    (cx, cy), (cx + math.cos(a - wide) * tip, cy + math.sin(a - wide) * tip),
                    (cx + math.cos(a + wide) * tip, cy + math.sin(a + wide) * tip)))
    pygame.draw.circle(layer, _tone(color, 0.70, 0.75 * strength), (cx, cy), max(2, int(size * 0.10 * beat)))
    pygame.draw.circle(layer, _tone(color, 0.95, strength), (cx, cy), max(1, int(size * 0.055 * beat)))
    stage.surface.blit(layer, (middle[0] - half, middle[1] - half), special_flags=pygame.BLEND_RGB_ADD)
    sparks = []
    for i in range(10 + 4 * grade):
        phase = (u * 1.6 + i * 0.618) % 1.0
        a, r = i * 2.399 + u * 1.5, 0.12 + 0.34 * ((i * 0.37) % 1.0)
        spot = stage.at(x + math.cos(a) * r, y + math.sin(a) * r, 0.15 + 1.25 * phase)
        sparks.append(((*_tone(color, 0.6, 1.0), int(235 * strength * math.sin(math.pi * phase))), spot,
                       max(1.0, size * 0.024 * (1.4 - phase))))
    stage.glass(sparks)


DRAW = {"wealth_flare": _flare}

__all__ = ["DRAW"]
