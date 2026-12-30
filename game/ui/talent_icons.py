"""Small vector icons of the skill tree, drawn like the quick bar's icons.

Every icon is designed on a 40 x 40 grid around the centre and drawn onto a
cached tile, so any size stays sharp.  A talent that is not learned yet uses
the same picture in grey.
"""

from __future__ import annotations

import math

import pygame

from game.ui import class_icons
from game.ui import theme as T

GRID = 40
STEEL, GOLD, BRIGHT = (206, 210, 220), (206, 168, 84), (248, 220, 130)
RED, GREEN, BLUE = (206, 62, 62), (126, 196, 96), (120, 178, 226)
SHADOW, SHADOW_DARK = (150, 136, 196), (74, 64, 108)
WIND, SKIN, WOOD = (126, 206, 170), (198, 164, 124), (150, 104, 62)
DARK = (24, 21, 18)

_cache: dict[tuple[str, int, bool], pygame.Surface] = {}


class _Pen:
    """Drawing calls in icon units (-20..20), scaled to the tile."""

    def __init__(self, surface: pygame.Surface, size: int) -> None:
        self.surface, self.k, self.c = surface, size / GRID, size / 2.0

    def at(self, x, y) -> tuple[int, int]:
        return round(self.c + x * self.k), round(self.c + y * self.k)

    def width(self, w) -> int:
        return max(1, round(w * self.k)) if w else 0

    def line(self, color, a, b, w=3) -> None:
        pygame.draw.line(self.surface, color, self.at(*a), self.at(*b), self.width(w))

    def poly(self, color, points, w=0) -> None:
        pygame.draw.polygon(self.surface, color, [self.at(*p) for p in points],
                            self.width(w))

    def dot(self, color, x, y, r, w=0) -> None:
        pygame.draw.circle(self.surface, color, self.at(x, y), max(1, round(r * self.k)),
                           self.width(w))

    def oval(self, color, x, y, rx, ry, w=0) -> None:
        left, top = self.at(x - rx, y - ry)
        pygame.draw.ellipse(self.surface, color,
                            (left, top, max(2, round(2 * rx * self.k)),
                             max(2, round(2 * ry * self.k))), self.width(w))

    def arc(self, color, x, y, r, start, stop, w=3) -> None:
        steps = 14
        points = [self.at(x + math.cos(start + (stop - start) * i / steps) * r,
                          y - math.sin(start + (stop - start) * i / steps) * r)
                  for i in range(steps + 1)]
        pygame.draw.lines(self.surface, color, False, points, self.width(w))

    def blade(self, tip, base, w=4, grip=GOLD) -> None:
        """A dagger from ``base`` (pommel) to ``tip``."""
        (tx, ty), (bx, by) = tip, base
        length = math.hypot(tx - bx, ty - by) or 1.0
        ux, uy = (tx - bx) / length, (ty - by) / length
        guard = (bx + ux * length * 0.32, by + uy * length * 0.32)
        self.line(WOOD, base, guard, w)
        self.poly(STEEL, ((guard[0] - uy * w * .7, guard[1] + ux * w * .7), tip,
                          (guard[0] + uy * w * .7, guard[1] - ux * w * .7)))
        self.line(grip, (guard[0] - uy * w * 1.5, guard[1] + ux * w * 1.5),
                  (guard[0] + uy * w * 1.5, guard[1] - ux * w * 1.5), 2.5)

    def hood(self, color, x=0, y=0, s=1.0) -> None:
        """A hooded head: the mark of everything stealthy."""
        self.poly(color, [(x + px * s, y + py * s) for px, py in
                          ((0, -15), (9, -9), (12, 4), (14, 14), (-14, 14), (-12, 4),
                           (-9, -9))])
        self.oval(DARK, x, y - 1 * s, 7 * s, 8 * s)


def _cached_rations(p):
    p.oval((186, 128, 62), 0, 2, 16, 11)
    p.oval((222, 168, 92), 0, -1, 14, 8)
    for x in (-7, 0, 7):
        p.line((160, 104, 48), (x - 2, -5), (x + 2, 2), 2)


def _thiefs_intuition(p):
    p.poly(WOOD, ((-15, 0), (15, 0), (15, 14), (-15, 14)))
    p.poly((176, 124, 74), ((-15, -2), (-11, -10), (11, -10), (15, -2)))
    for x in (-10, -4, 2, 8):
        p.poly(STEEL, ((x, -1), (x + 4, -1), (x + 2, 5)))
    p.dot(BRIGHT, -5, -6, 2)
    p.dot(BRIGHT, 5, -6, 2)


def _sucker_punch(p):
    p.poly(SKIN, ((-14, -4), (4, -8), (10, -3), (10, 7), (-2, 10), (-14, 7)))
    for y in (-3, 1, 5):
        p.line((150, 112, 78), (2, y), (10, y), 1.5)
    for a, b in (((13, -8), (18, -13)), ((14, 1), (20, 1)), ((13, 9), (18, 14))):
        p.line(BRIGHT, a, b, 2.5)


def _roll(p):
    p.arc(BLUE, 0, 1, 12, 0.7, 5.6, 4)
    p.poly(BRIGHT, ((14, -13), (2, -8), (12, -1)))
    p.dot(SKIN, 0, 1, 4)


def _protective_shadows(p):
    p.poly(SHADOW_DARK, ((0, -17), (14, -11), (12, 6), (0, 17), (-12, 6), (-14, -11)))
    p.poly(BLUE, ((0, -17), (14, -11), (12, 6), (0, 17), (-12, 6), (-14, -11)), 2)
    p.hood(SHADOW, 0, 1, 0.62)


def _mystical_meal(p):
    p.poly((206, 72, 66), ((-13, 2), (13, 2), (8, 13), (-8, 13)))
    p.line(GOLD, (-15, 2), (15, 2), 3)
    for x in (-7, 0, 7):
        p.arc(SHADOW, x, -6, 4, -1.2, 2.2, 2)
    p.dot(BRIGHT, 0, -14, 2)


def _inscribed_stealth(p):
    p.poly((226, 208, 160), ((-11, -13), (11, -13), (11, 13), (-11, 13)))
    for y in (-14, 14):
        p.line(WOOD, (-14, y), (14, y), 4)
    p.hood(SHADOW_DARK, 0, 1, 0.6)


def _silent_steps(p):
    for x, y in ((-7, 5), (7, -6)):
        p.oval(SHADOW, x, y, 4.5, 7)
        p.oval(SHADOW, x, y + 10, 3.5, 3)
    p.line(RED, (-15, -14), (15, 15), 2.5)


def _knife_fan(p):
    for tip, base in (((-15, -13), (-3, 14)), ((0, -17), (0, 14)), ((15, -13), (3, 14))):
        p.blade(tip, base, 3)


def _poisoner(p):
    p.poly((94, 150, 70), ((-4, -6), (4, -6), (12, 9), (8, 15), (-8, 15), (-12, 9)))
    p.poly(GREEN, ((-8, 4), (8, 4), (11, 10), (7, 14), (-7, 14), (-11, 10)))
    p.line(STEEL, (-4, -10), (-4, -5), 2)
    p.line(STEEL, (4, -10), (4, -5), 2)
    p.line(WOOD, (0, -15), (0, -10), 6)
    for x, y in ((-3, 8), (4, 10), (1, 5)):
        p.dot((216, 244, 176), x, y, 1.6)


def _quick_hands(p):
    p.blade((16, -12), (-4, 8), 4)
    for y, x in ((-6, -16), (1, -18), (8, -16)):
        p.line(WIND, (x, y), (x + 9, y), 2.5)


def _keen_eye(p):
    p.poly((236, 230, 214), ((-17, 0), (-8, -8), (8, -8), (17, 0), (8, 8), (-8, 8)))
    p.dot(RED, 0, 0, 7)
    p.dot(DARK, 0, 0, 3)
    p.line(GOLD, (0, -17), (0, -11), 2.5)
    p.line(GOLD, (0, 11), (0, 17), 2.5)


def _decoy(p):
    for x, tint in ((8, (92, 106, 134)), (-6, (188, 206, 232))):
        p.dot(tint, x, -8, 6)
        p.poly(tint, ((x - 8, 15), (x - 6, 0), (x + 6, 0), (x + 8, 15)))


def _death_mark(p):
    p.dot(RED, 0, 0, 16, 2.5)
    p.dot((232, 226, 210), 0, -2, 8)
    p.poly((232, 226, 210), ((-4, 4), (4, 4), (4, 10), (-4, 10)))
    p.dot(DARK, -3, -2, 2.4)
    p.dot(DARK, 3, -2, 2.4)


def _ghost_form(p):
    p.poly((190, 206, 232), ((-11, 15), (-11, -4), (-7, -13), (0, -16), (7, -13),
                             (11, -4), (11, 15), (5, 10), (0, 15), (-5, 10)))
    p.dot(DARK, -4, -4, 2.4)
    p.dot(DARK, 4, -4, 2.4)


def _thousand_blades(p):
    for index in range(6):
        angle = index * math.tau / 6 - math.pi / 2
        c, s = math.cos(angle), math.sin(angle)
        p.poly(STEEL, ((c * 17, s * 17), (c * 5 - s * 3, s * 5 + c * 3),
                       (c * 5 + s * 3, s * 5 - c * 3)))
    p.dot(GOLD, 0, 0, 4)


def _enhanced_lethality(p):
    p.dot((226, 218, 200), 0, -4, 11)
    p.poly((226, 218, 200), ((-6, 5), (6, 5), (5, 13), (-5, 13)))
    p.dot(RED, -4, -4, 3)
    p.dot(RED, 4, -4, 3)
    p.line(DARK, (-2, 6), (-2, 12), 1.5)
    p.line(DARK, (2, 6), (2, 12), 1.5)


def _assassins_reach(p):
    p.hood(SHADOW, -9, 2, 0.62)
    for x in (2, 7):
        p.dot(SHADOW, x, 2, 1.6)
    p.blade((19, -10), (9, 9), 3)


def _bounty_hunter(p):
    p.poly(WOOD, ((-5, -8), (5, -8), (13, 7), (8, 15), (-8, 15), (-13, 7)))
    p.line(GOLD, (-6, -9), (6, -9), 3)
    p.dot(BRIGHT, 0, 5, 5.5)
    p.dot(GOLD, 0, 5, 5.5, 1.5)
    p.line(GOLD, (0, 2), (0, 8), 2)


def _vanish(p):
    p.hood(SHADOW_DARK, 0, 0, 0.9)
    for x, y, r in ((-12, 10, 5), (0, 14, 6), (12, 10, 5), (-6, 6, 4), (7, 6, 4)):
        p.dot((132, 132, 146), x, y, r)


def _evasive_armor(p):
    p.poly((142, 100, 62), ((-12, -13), (-5, -10), (5, -10), (12, -13), (10, 13),
                            (-10, 13)))
    p.line(GOLD, (0, -10), (0, 13), 2)
    p.arc(WIND, 0, 0, 17, -0.9, 0.9, 2.5)
    p.arc(WIND, 0, 0, 17, math.pi - 0.9, math.pi + 0.9, 2.5)


def _projectile_momentum(p):
    p.blade((17, -11), (0, 3), 3.5)
    for a, b in (((-3, 6), (-14, 14)), ((-8, 0), (-17, 6)), ((3, 11), (-6, 18))):
        p.line(WIND, a, b, 2.5)


def _speedy_stealth(p):
    p.hood(SHADOW, 5, 0, 0.8)
    for y in (-6, 2, 10):
        p.line(WIND, (-18, y), (-9, y), 2.5)


def _blade_rush(p):
    p.line(WIND, (-18, 9), (12, -6), 2.5)
    p.poly(WIND, ((18, -9), (8, -9), (12, -1)))
    p.blade((-2, -16), (-7, 5), 3)
    p.blade((9, 0), (4, 18), 3)


def _shadow_cloak(p):
    p.poly(SHADOW_DARK, ((0, -17), (14, 15), (0, 10), (-14, 15)))
    p.poly(SHADOW, ((0, -17), (14, 15), (0, 10), (-14, 15)), 2)
    p.oval(DARK, 0, -5, 5, 6)


def _freerun(p):
    for y, length in ((-9, 16), (0, 24), (9, 14)):
        p.line(WIND, (-16, y), (-16 + length, y), 3)
    p.poly(BRIGHT, ((18, 0), (9, -8), (9, 8)))


ICONS = {name[1:]: painter for name, painter in list(globals().items())
         if name.startswith("_") and callable(painter)
         and getattr(painter, "__code__", None) is not None}
ICONS.update(class_icons.ICONS)


def talent_icon(key: str, size: int, lit: bool = True) -> pygame.Surface | None:
    """The finished tile of one icon (grey when ``lit`` is false)."""
    painter = ICONS.get(key)
    if painter is None:
        return None
    cached = _cache.get((key, size, lit))
    if cached is None:
        # Drawn at three times the size and reduced: smooth edges.
        big = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
        painter(_Pen(big, size * 3))
        cached = pygame.transform.smoothscale(big, (size, size))
        if not lit:
            alpha = pygame.surfarray.array_alpha(cached)
            rgb = pygame.surfarray.array3d(cached).mean(axis=2) * 0.62
            grey = pygame.surfarray.pixels3d(cached)
            grey[:] = rgb[:, :, None]
            del grey
            view = pygame.surfarray.pixels_alpha(cached)
            view[:] = alpha
            del view
        _cache[(key, size, lit)] = cached
    return cached


def draw_talent_icon(surface, key: str, rect: pygame.Rect, lit: bool = True,
                     frame: bool = True) -> bool:
    """Draw an icon centred in ``rect``; False when the key has none."""
    icon = talent_icon(key, min(rect.width, rect.height) - (6 if frame else 0), lit)
    if icon is None:
        return False
    if frame:
        pygame.draw.rect(surface, (18, 16, 13), rect)
        pygame.draw.rect(surface, T.GOLD_DIM if lit else (64, 58, 46), rect, 1)
    surface.blit(icon, icon.get_rect(center=rect.center))
    return True
