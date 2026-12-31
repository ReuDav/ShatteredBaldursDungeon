"""Carved stone, gilded frames and engraved signs for full-screen windows.

Everything is painted here from noise and polygons and cached; a window blits
its finished background, so the detail costs nothing while it is open.
"""

from __future__ import annotations

import math
import random
from functools import lru_cache

import pygame

try:
    import numpy as np
except Exception:  # pragma: no cover - exercised only without numpy
    np = None

WALL = (92, 78, 58)             # the raised stone
TRAY = (33, 25, 19)             # sunken plates behind text and slots
ROCK = (50, 42, 32)             # the floor of a slot
EDGE = (132, 104, 60)
SIGN = (116, 92, 56)            # engraved pictures in empty slots
TITLE = (240, 204, 120)
TEXT = (222, 208, 176)
DIM = (160, 146, 118)
GLOW = (250, 220, 140)


def tone(color, factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(c * factor))) for c in color)


def _noise(w: int, h: int, cell: int, rng):
    grid = rng.random((h // cell + 3, w // cell + 3))
    x, y = np.arange(w) / cell, np.arange(h) / cell
    xi, yi = x.astype(int), y.astype(int)
    fx, fy = x - xi, y - yi
    fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
    top = grid[yi][:, xi] * (1 - fx) + grid[yi][:, xi + 1] * fx
    low = grid[yi + 1][:, xi] * (1 - fx) + grid[yi + 1][:, xi + 1] * fx
    return top * (1 - fy) + low * fy


@lru_cache(maxsize=96)
def rock(w: int, h: int, color, seed: int = 1, rough: float = 1.0, cracks: int = 0) -> pygame.Surface:
    """Weathered stone: layered noise lit from the upper left, with fine cracks."""
    surface = pygame.Surface((w, h))
    if np is None:
        surface.fill(color)
    else:
        rng, height = np.random.default_rng(seed), np.zeros((h, w))
        for cell, share in ((90, 0.9), (38, 0.8), (15, 0.55), (6, 0.34), (2, 0.16)):
            height += _noise(w, h, cell, rng) * share
        dy, dx = np.gradient(height)
        shade = 0.80 + 0.24 * (height - height.mean()) + rough * 2.1 * (-dx - dy)
        pixels = np.clip(np.array(color)[None, None, :] * shade[:, :, None], 0, 255).astype(np.uint8)
        pygame.surfarray.blit_array(surface, pixels.swapaxes(0, 1))
    dice = random.Random(seed)
    for _ in range(cracks):
        x, y, a = dice.uniform(0, w), dice.uniform(0, h), dice.uniform(0, math.tau)
        for _step in range(dice.randint(10, 30)):
            nx, ny = x + math.cos(a) * dice.uniform(3, 9), y + math.sin(a) * dice.uniform(3, 9)
            pygame.draw.line(surface, tone(color, 0.42), (x, y), (nx, ny))
            pygame.draw.line(surface, tone(color, 1.28), (x + 1, y + 1), (nx + 1, ny + 1))
            x, y, a = nx, ny, a + dice.uniform(-0.6, 0.6)
    return surface


def bevel(surface, rect, color, depth: int = 4, sunk: bool = False, cut: int = 8) -> None:
    """Chamfered edge lines: light above and left, dark below and right."""
    for i in range(depth):
        r = pygame.Rect(rect).inflate(-2 * i, -2 * i)
        light, dark = 1.55 - 0.16 * i, 0.34 + 0.10 * i
        if sunk:
            light, dark = dark, 1.35 - 0.12 * i
        c = max(1, cut - i)
        x0, y0, x1, y1 = r.x, r.y, r.right - 1, r.bottom - 1
        pygame.draw.lines(surface, tone(color, light), False,
                          [(x0, y1 - c), (x0, y0 + c), (x0 + c, y0), (x1 - c, y0)])
        pygame.draw.lines(surface, tone(color, dark), False,
                          [(x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c)])


def _inlay(surface, texture, rect, cut: int) -> None:
    w, h = rect.size
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.polygon(layer, (255, 255, 255), [
        (cut, 0), (w - cut - 1, 0), (w - 1, cut), (w - 1, h - cut - 1),
        (w - cut - 1, h - 1), (cut, h - 1), (0, h - cut - 1), (0, cut)])
    layer.blit(texture, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surface.blit(layer, rect)


def raised(surface, rect, seed: int = 3, cut: int = 10) -> None:
    """A slab of stone standing out of the wall."""
    r = pygame.Rect(rect)
    shadow = pygame.Surface(r.inflate(10, 10).size, pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 90), shadow.get_rect(), border_radius=10)
    surface.blit(shadow, r.inflate(10, 10).move(2, 4))
    _inlay(surface, rock(r.w, r.h, tone(WALL, 1.08), seed, 1.1, max(1, r.w * r.h // 26000)), r, cut)
    bevel(surface, r, WALL, 4, cut=cut)


def tray(surface, rect, seed: int = 5, cut: int = 6) -> None:
    """A sunken dark plate for text and slots."""
    r = pygame.Rect(rect)
    bevel(surface, r.inflate(6, 6), WALL, 3, sunk=True, cut=cut + 3)
    _inlay(surface, rock(r.w, r.h, TRAY, seed, 1.4), r, cut)
    for i in range(5):
        line = pygame.Surface((max(1, r.w - 2 * cut), 1), pygame.SRCALPHA)
        line.fill((0, 0, 0, 120 - 22 * i))
        surface.blit(line, (r.x + cut, r.y + i))


def gilded(surface, rect, width: int = 9) -> None:
    """A worn golden frame around ``rect``, drawn outside of it."""
    r, dice = pygame.Rect(rect), random.Random(pygame.Rect(rect).w)
    profile = ((70, 44, 14), (168, 116, 38), (246, 208, 112), (255, 238, 170), (214, 160, 62),
               (150, 100, 34), (96, 62, 22), (48, 30, 12), (20, 14, 8))
    for i in range(width):
        ring = r.inflate(2 * (width - i), 2 * (width - i))
        pygame.draw.rect(surface, profile[i * len(profile) // width], ring, 1, border_radius=5)
    for _ in range(r.w // 3):                       # nicks and scratches
        side, off, along = dice.randrange(4), dice.randrange(2, width - 2), dice.random()
        x = r.x + along * r.w if side < 2 else (r.x - off if side == 2 else r.right + off - 1)
        y = r.y + along * r.h if side > 1 else (r.y - off if side == 0 else r.bottom + off - 1)
        pygame.draw.line(surface, (120, 78, 28), (x, y), (x + 3 * (side < 2), y + 3 * (side > 1)))
    for x in (r.x - 3, r.right + 2):
        for y in (r.y - 3, r.bottom + 2):
            for radius, color in ((8, (60, 38, 14)), (7, (178, 124, 42)), (5, (246, 208, 112)),
                                  (2, (255, 244, 200))):
                pygame.draw.circle(surface, color, (x, y), radius)


# ------------------------------------------------------------ engraved signs
def _arc(cx, cy, rx, ry, start, end, steps=14):
    return [(cx + rx * math.cos(math.radians(start + (end - start) * i / steps)),
             cy + ry * math.sin(math.radians(start + (end - start) * i / steps))) for i in range(steps + 1)]


#: kind -> filled shapes and lines, in a unit square with y pointing down.
_SIGNS = {
    "armor": ([[(.26, .18), (.40, .24), (.60, .24), (.74, .18), (.88, .34), (.76, .44), (.74, .84),
                (.26, .84), (.24, .44), (.12, .34)]], [[(.5, .26), (.5, .84)], [(.30, .52), (.70, .52)]]),
    "gloves": ([[(.26, .30), (.34, .24), (.40, .44), (.44, .20), (.52, .20), (.54, .42), (.60, .22),
                 (.68, .25), (.66, .48), (.76, .42), (.82, .50), (.64, .68), (.62, .86), (.34, .86), (.32, .64)]],
               [[(.33, .74), (.63, .74)]]),
    "helm": ([_arc(.5, .50, .30, .34, 180, 360) + [
        (.80, .80), (.62, .84), (.60, .58), (.54, .54), (.54, .76), (.46, .76), (.46, .54), (.40, .58),
        (.38, .84), (.20, .80)]], [[(.5, .16), (.5, .50)]]),
    "necklace": ([[(.5, .62), (.60, .74), (.5, .90), (.40, .74)]],
                 [_arc(.5, .36, .30, .26, 150, 390, 22), [(.24, .49), (.5, .64), (.76, .49)]]),
    "ring": ([], [_arc(.5, .60, .26, .24, 0, 360, 24), _arc(.5, .60, .18, .16, 0, 360, 24),
                  [(.40, .36), (.5, .18), (.60, .36), (.40, .36)]]),
    "shield": ([[(.5, .12), (.82, .22), (.80, .56), (.5, .88), (.20, .56), (.18, .22)]],
               [[(.5, .14), (.5, .86)], [(.20, .42), (.80, .42)]]),
    "cloak": ([[(.40, .16), (.60, .16), (.70, .30), (.86, .86), (.62, .80), (.5, .88), (.38, .80),
                (.14, .86), (.30, .30)]], [[(.44, .34), (.36, .80)], [(.56, .34), (.64, .80)]]),
    "boots": ([[(.22, .16), (.42, .16), (.42, .60), (.50, .74), (.48, .84), (.20, .84)],
               [(.54, .16), (.74, .16), (.74, .60), (.88, .74), (.86, .84), (.54, .84)]],
              [[(.22, .28), (.42, .28)], [(.54, .28), (.74, .28)]]),
    "belt": ([[(.40, .40), (.62, .40), (.62, .66), (.40, .66)]],
             [_arc(.5, .50, .38, .20, 0, 360, 26), _arc(.5, .58, .38, .20, 10, 170)]),
    "weapon": ([[(.5, .10), (.56, .20), (.55, .62), (.45, .62), (.44, .20)],
                [(.28, .62), (.72, .62), (.72, .69), (.28, .69)],
                [(.46, .69), (.54, .69), (.55, .90), (.45, .90)]], []),
    "quiver": ([[(.34, .34), (.66, .28), (.72, .84), (.44, .90)]],
               [[(.40, .34), (.34, .10)], [(.50, .32), (.48, .08)], [(.60, .30), (.62, .08)]]),
    "item": ([[(.42, .18), (.58, .18), (.57, .38), (.74, .62), (.68, .84), (.32, .84), (.26, .62), (.43, .38)]],
             [[(.32, .62), (.68, .62)]]),
    "power": ([[(.56, .10), (.26, .54), (.46, .54), (.40, .90), (.74, .42), (.54, .42)]], []),
}


@lru_cache(maxsize=128)
def slot(size: int, sign: str = "") -> pygame.Surface:
    """An empty place; the engraving tells what belongs there."""
    surface = rock(size, size, ROCK, 17 + len(sign) * 3, 2.6).copy()
    fills, lines = _SIGNS.get(sign, ((), ()))
    if sign:
        n = size * 3
        big = pygame.Surface((n, n), pygame.SRCALPHA)
        for shift, color, alpha in ((-2, tone(SIGN, 0.35), 220), (3, tone(SIGN, 1.35), 150), (0, SIGN, 235)):
            for shape in fills:
                pygame.draw.polygon(big, (*color, alpha), [(x * n + shift, y * n + shift) for x, y in shape])
            ink = color if shift or not fills else tone(SIGN, 0.55)
            for line in lines:
                pygame.draw.lines(big, (*ink, alpha), False, [(x * n + shift, y * n + shift) for x, y in line], 8)
        surface.blit(pygame.transform.smoothscale(big, (size, size)), (0, 0))
    for i in range(4):
        pygame.draw.rect(surface, tone(ROCK, 0.34 + 0.13 * i), (i, i, size - 2 * i, size - 2 * i), 1)
    pygame.draw.lines(surface, EDGE, False, [(0, size - 1), (size - 1, size - 1), (size - 1, 0)])
    pygame.draw.lines(surface, tone(EDGE, 0.62), False, [(0, size - 1), (0, 0), (size - 1, 0)])
    return surface


_OUTLINES = {
    "shield": ((-.86, -.86), (-.3, -.80), (0, -1.08), (.3, -.80), (.86, -.86), (.92, .1), (.55, .74),
               (0, 1.14), (-.55, .74), (-.92, .1)),
    "star": ((0, -1.36), (.16, -.86), (.80, -.80), (.86, -.16), (1.36, 0), (.86, .16), (.80, .80), (.16, .86),
             (0, 1.36), (-.16, .86), (-.80, .80), (-.86, .16), (-1.36, 0), (-.86, -.16), (-.80, -.80), (-.16, -.86)),
}


@lru_cache(maxsize=16)
def _badge(radius: int, kind: str) -> pygame.Surface:
    k = 4
    n = (radius * 2 + 24) * k
    big, middle, r = pygame.Surface((n, n), pygame.SRCALPHA), n / 2, radius * k
    outline = _OUTLINES.get(kind) or [(math.cos(math.tau * i / 60), math.sin(math.tau * i / 60)) for i in range(60)]
    if kind == "sun":
        for i in range(8):
            a, far = math.tau * i / 8, 1.42 if i % 2 == 0 else 1.26
            pygame.draw.polygon(big, (206, 154, 58), [
                (middle + math.cos(a + side) * r * reach, middle + math.sin(a + side) * r * reach)
                for side, reach in ((-0.12, 1.0), (0.0, far), (0.12, 1.0))])
    for size, color in ((1.04, (44, 28, 10)), (1.0, (150, 100, 34)), (0.95, (250, 216, 120)),
                        (0.89, (206, 152, 56)), (0.83, (120, 78, 26)), (0.78, (16, 14, 18))):
        pygame.draw.polygon(big, color, [(middle + x * r * size, middle + y * r * size) for x, y in outline])
    return pygame.transform.smoothscale(big, (n // k, n // k))


def badge(surface, center, radius: int, kind: str) -> None:
    """A golden medallion for one number: shield, sun, star or ring."""
    image = _badge(radius, kind)
    surface.blit(image, image.get_rect(center=center))


@lru_cache(maxsize=16)
def halo(size: int) -> pygame.Surface:
    """The glow around a place that would take the dragged item."""
    surface = pygame.Surface((size + 20, size + 20), pygame.SRCALPHA)
    for i in range(10):
        edge = pygame.Surface((size + 2 * i, size + 2 * i), pygame.SRCALPHA)
        pygame.draw.rect(edge, (*GLOW, 66 - 6 * i), edge.get_rect(), 2, border_radius=3 + i)
        surface.blit(edge, (10 - i, 10 - i))
    return surface


def coins(surface, x: int, y: int) -> None:
    dice = random.Random(3)
    for dx, count in ((0, 3), (16, 6), (33, 9), (49, 5), (64, 2)):
        for k in range(count):
            coin = pygame.Rect(x + dx + dice.randint(-1, 1), y - k * 3, 20, 8)
            pygame.draw.ellipse(surface, (92, 58, 16), coin.move(0, 2))
            pygame.draw.ellipse(surface, (206, 152, 50), coin)
            pygame.draw.ellipse(surface, (250, 216, 118), coin.inflate(-6, -3))


__all__ = ["DIM", "EDGE", "GLOW", "ROCK", "TEXT", "TITLE", "TRAY", "WALL", "badge", "bevel", "coins",
           "gilded", "halo", "raised", "rock", "slot", "tone", "tray"]
