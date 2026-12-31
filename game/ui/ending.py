"""The happy ending: out of the dungeon, up to the castle, a town at a feast.

Five scenes in the pixel art of the start menu (320x180, enlarged): sunrise at
the mouth of the dungeon, the amulet in the hero's hands, the road to the menu's own castle, the king's hall,
and the market square at night.  The feast goes on for as long as the end
screen stands over it.
"""

from __future__ import annotations

import datetime as _dt
import math
import random

import pygame

from game.core.amulet import STAGES
from game.data.classes import base_class_key
from game.render3d.amulet_models import STONES
from game.render3d.preview import YAW, draw_item_preview
from game.ui import theme as T
from game.ui.ending_people import GUARD, KING, QUEEN, SKINS, hero_look, person, townsfolk
from game.ui.menu_backdrop import _FIREWORK, H, W, MenuBackdrop, _mix

GREEN = STAGES[0].color
TURQUOISE, VIOLET, RED, LIME = STONES
GOLD, PALE, DARK_GOLD = (232, 184, 76), (255, 230, 144), (150, 104, 40)
FADE = 0.9
LIFT = 13
SCENES = (
    ("dawn", 11.0, "Huszonhét szint után újra érzed a szelet és a napfényt."),
    ("stones", 6.5, "Négy kő, amelynek fényét a mélység sem tudta kioltani."),
    ("road", 11.5, "Az Amulettel a kezedben elindulsz a király kastélyába."),
    ("hall", 13.5, "Yendor Amulettje végre jó kezekbe kerül."),
    ("feast", 14.0, "Azon az éjszakán az egész város téged ünnepel."),
)


def _smooth(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def _part(time: float, start: float, seconds: float) -> float:
    return _smooth((time - start) / seconds)


def _roundel(size: int) -> pygame.Surface:
    """The four-stone disc, set pixel by pixel so that it stays clear when tiny."""
    disc = pygame.Surface((size, size), pygame.SRCALPHA)
    middle, radius = (size - 1) / 2.0, size / 2.0
    bar = 1 if size >= 18 else 0.5              # half the width of the cross
    for py in range(size):
        for px in range(size):
            dx, dy = px - middle, py - middle
            far = math.hypot(dx, dy)
            if far > radius:
                continue
            if far > radius - max(1.2, size * 0.11):
                color = PALE if dx + dy < -radius * 0.5 else DARK_GOLD if dx + dy > radius * 0.6 else GOLD
            elif abs(dx) <= bar or abs(dy) <= bar:
                color = PALE if min(dx, dy) < -bar and max(dx, dy) < bar else GOLD
            else:
                stone = (VIOLET if dx < 0 else TURQUOISE) if dy < 0 else (RED if dx < 0 else LIME)
                corner = (dx % radius) + (dy % radius)      # light from the upper left
                color = _mix(stone, (255, 255, 255), 0.45) if corner < radius * 0.75 else \
                    _mix(stone, (20, 10, 40), 0.30) if corner > radius * 1.25 else stone
            disc.set_at((px, py), color)
    return disc


class _Castle(MenuBackdrop):
    """The menu's castle on a clear summer morning, its gate thrown open."""

    def __init__(self) -> None:
        super().__init__(clock=lambda: _dt.datetime(2026, 6, 14, 9, 30), weather="clear")

    def _ground_dressing(self, land, rng) -> None:
        lit = self._lit
        for _ in range(60):
            x, y = rng.randrange(W), rng.randrange(148, 178)
            land.fill(lit((56, 108, 44)), (x, y + 1, 1, 2))
            land.fill(lit(((244, 214, 92), (236, 240, 244), (226, 104, 120))[rng.randrange(3)]),
                      (x, y, 1, 1))
        for row in range(23):               # daylight and a carpet behind the arch
            half = 8 if row > 7 else int(math.sqrt(max(0, 64 - (8 - row) ** 2)))
            land.fill(_mix((92, 60, 40), (236, 178, 92), row / 23.0), (274 - half, 118 + row, half * 2 + 1, 1))
        land.fill((168, 44, 44), (271, 132, 7, 10))

    def paint(self, canvas, time: float) -> None:
        self._refresh(time)
        canvas.blit(self._sky, (0, 0))
        for cloud, x, y, speed in self._clouds:
            canvas.blit(cloud, (int((x + time * speed) % (W + 80)) - 79, y))
        canvas.blit(self._land, (0, 0))
        for x, y in ((253, 47), (300, 38)):
            canvas.fill(self._lit((120, 92, 64)), (x, y, 1, 12))
            self._flag(canvas, time, x, y, ((196, 44, 44), (240, 200, 92), (196, 44, 44)), 12)
        canvas.blit(_roundel(13), (270, 98))        # the king's sign over the gate


class Ending:
    def __init__(self, hero_class: str) -> None:
        self.hero = hero_look(base_class_key(hero_class))
        self.index = 0
        self.time = 0.0             # in the scene
        self.age = 0.0              # since the beginning
        self.done = False
        self.over_for = 0.0
        self._canvas = pygame.Surface((W, H))
        self._ray_sheet = pygame.Surface((W, H))
        self._castle = _Castle()
        self._sheets: dict[str, pygame.Surface] = {}
        self._lights: dict[tuple, pygame.Surface] = {}
        self._gem: dict[int, pygame.Surface] = {}
        rng = random.Random(27)
        self._crowd = self._roll_crowd(rng)
        self._walkers = [townsfolk(rng) for _ in range(16)]
        self._court = [townsfolk(rng) for _ in range(6)]
        for look in self._court:
            look.pop("small", None)
            look["flag"] = False
        self._confetti = [(rng.random() * W, rng.random() * H, rng.uniform(14, 30), rng.uniform(0, 6),
                           _FIREWORK[rng.randrange(len(_FIREWORK))]) for _ in range(90)]

    # ----------------------------------------------------------------- time
    @property
    def scene(self) -> str:
        return SCENES[self.index][0]

    def update(self, dt: float) -> None:
        dt = max(0.0, min(0.05, dt))
        self.time += dt
        self.age += dt
        if self.done:
            self.over_for += dt
        elif self.time >= SCENES[self.index][1]:
            self._next()

    def _next(self) -> None:
        if self.index + 1 < len(SCENES):
            self.index += 1
            self.time = 0.0
        else:
            self.done = True

    def press(self) -> None:
        """A key or a click goes on to the next scene, never past a fade."""
        if self.time >= FADE and not self.done:
            self._next()

    # -------------------------------------------------------------- drawing
    def draw(self, surface) -> None:
        canvas = self._canvas
        getattr(self, "_" + self.scene)(canvas, self.time)
        if self.scene != "feast":
            canvas.scroll(0, -LIFT)             # clear of the lower film bar
        size = surface.get_size()
        surface.blit(pygame.transform.scale(canvas, size), (0, 0))
        _name, seconds, caption = SCENES[self.index]
        dark = 1.0 - _part(self.time, 0.0, FADE)
        if self.scene != "feast":
            dark = max(dark, _part(self.time, seconds - FADE, FADE))
        self._words(surface, caption, _part(self.time, 0.8, 0.8)
                    * (1.0 - _part(self.time, seconds - 1.4, 0.8)))
        if dark > 0.0:
            veil = pygame.Surface(size)
            veil.set_alpha(int(255 * dark))
            surface.blit(veil, (0, 0))

    def _words(self, surface, caption: str, shown: float) -> None:
        """Film bars, the caption and how to go on."""
        if self.done:
            return
        w, h = surface.get_size()
        bar = int(h * 0.085)
        surface.fill((8, 7, 8), (0, 0, w, bar))
        surface.fill((8, 7, 8), (0, h - bar, w, bar))
        k = h / 720.0
        if shown > 0.0:
            line = pygame.Surface((w, bar), pygame.SRCALPHA)
            T.text(line, caption, (w // 2, int(14 * k)), int(24 * k), T.GOLD_BRIGHT, bold=True,
                   align="center")
            line.set_alpha(int(255 * shown))
            surface.blit(line, (0, h - bar))
        T.text(surface, "Szóköz: tovább", (w - int(150 * k), int(20 * k)), int(14 * k), T.PARCHMENT_DIM)

    def _light(self, canvas, x, y, radius: int, color, power: float) -> None:
        """An additive disc that fades to nothing at its edge."""
        level = max(0, min(20, int(power * 20)))
        if not level:
            return
        glow = self._lights.get((radius, color, level))
        if glow is None:
            glow = pygame.Surface((radius * 2, radius * 2))
            for size in range(radius, 0, -max(1, radius // 14)):
                fall = (1.0 - size / radius) ** 1.6 * level / 20.0
                pygame.draw.circle(glow, tuple(int(c * fall) for c in color), (radius, radius), size)
            self._lights[(radius, color, level)] = glow
        canvas.blit(glow, (int(x) - radius, int(y) - radius), special_flags=pygame.BLEND_RGB_ADD)

    def _amulet(self, canvas, x: float, y: float, size: int, time: float, power: float = 1.0) -> None:
        """The amulet the player has carried, shining over the hands."""
        pulse = 0.82 + 0.18 * math.sin(time * 3.2)
        self._light(canvas, x, y, size * 2, GREEN, 0.55 * power * pulse)
        gem = self._gem.get(size)
        if gem is None:
            gem = self._gem[size] = _roundel(size)
        canvas.blit(gem, (int(x) - size // 2, int(y) - size // 2))
        for index in range(8):                  # two sparks from every stone
            a = time * 0.9 + index * math.tau / 8
            reach = size * (0.74 + 0.16 * math.sin(time * 2.0 + index))
            canvas.fill(_mix(STONES[index % 4], (255, 255, 255), 0.4),
                        (int(x + math.cos(a) * reach), int(y + math.sin(a) * reach), 1, 1))

    def _rays(self, canvas, x: float, y: float, time: float, reach: int, power: float) -> None:
        """Four slowly turning fans of light, one in the colour of each stone."""
        if power <= 0.0:
            return
        sheet = self._ray_sheet
        sheet.fill((0, 0, 0))
        for index in range(12):
            a = time * 0.22 + index * math.tau / 12
            for step in range(9, 0, -1):        # brighter towards the middle
                far = step / 9.0
                tone = tuple(int(c * power * 0.52 * (1.0 - far + 0.06) ** 1.3) for c in STONES[index % 4])
                pygame.draw.polygon(sheet, tone, [(x, y)] + [
                    (x + math.cos(a + side) * reach * far, y + math.sin(a + side) * reach * far)
                    for side in (-0.11, 0.11)])
        canvas.blit(sheet, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    def _sheet(self, name: str, painter) -> pygame.Surface:
        sheet = self._sheets.get(name)
        if sheet is None:
            sheet = self._sheets[name] = painter()
        return sheet

    # ------------------------------------------------------- 1: the surface
    def _dawn_land(self) -> pygame.Surface:
        land = pygame.Surface((W, H))
        land.fill((255, 0, 255))
        land.set_colorkey((255, 0, 255))
        rng = random.Random(8)
        for base, height, color, step in ((112, 26, (128, 98, 122), 0.021), (120, 16, (92, 78, 100), 0.036)):
            for x in range(W):
                top = int(base - height * (0.5 + 0.3 * math.sin(x * step + base) + 0.2 * math.sin(x * step * 2.7)))
                land.fill(color, (x, top, 1, H - top))
        # The castle far away, on its own hill.
        tone, lit = (74, 62, 82), (112, 88, 100)
        for x in range(208, 292):
            land.fill(tone, (x, 104 + int(abs(x - 250) ** 1.5 * 0.05), 1, 60))
        for x, top, width in ((238, 82, 24), (233, 74, 8), (259, 70, 9), (267, 90, 6)):
            land.fill(tone, (x, top, width, 26))
            land.fill(lit, (x, top, 1, 26))
            for col in range(x, x + width, 3):
                land.fill(tone, (col, top - 2, 2, 2))
        for x, top, half in ((237, 72, 5), (263, 68, 5)):
            for row in range(half + 2):
                land.fill((104, 50, 58), (x - row * half // (half + 2), top - half - 2 + row,
                                          2 * row * half // (half + 2) + 1, 1))
        for x, y in ((244, 90), (252, 90), (236, 82), (262, 78)):
            land.fill((255, 214, 130), (x, y, 1, 2))
        for x in range(W):                      # the dark line of the forest
            rise = 124 - int(6 * abs(math.sin(x * 0.33)) + 5 * abs(math.sin(x * 0.121 + 1)))
            land.fill((44, 54, 58), (x, rise, 1, H - rise))
        for x in range(W):                      # the meadow in front
            top = 136 + int(3 * math.sin(x * 0.024) + 2 * math.sin(x * 0.07))
            land.fill((74, 104, 54), (x, top, 1, H - top))
            land.fill((132, 158, 78), (x, top, 1, 1))
            land.fill((52, 78, 44), (x, top + 26, 1, H))
        for _ in range(420):
            x, y = rng.randrange(W), rng.randrange(140, H)
            land.fill(rng.choice(((56, 84, 44), (98, 130, 62), (120, 146, 74))), (x, y, 1, 2))
        for _ in range(46):
            x, y = rng.randrange(W), rng.randrange(144, H - 4)
            land.fill(rng.choice(((250, 220, 110), (240, 240, 244), (226, 120, 140))), (x, y, 2, 2))
        for step in range(60):                  # the path towards the castle
            u = step / 59.0
            wide = int(20 * (1.0 - u) + 3)
            land.fill((150, 122, 86), (int(112 + 108 * u) - wide // 2, int(170 - 33 * u), wide, 1))
        # The mouth of the dungeon: a ruined arch in a grassy mound.
        for x in range(8, 124):
            top = 136 - int(46 * math.sin((x - 8) / 116.0 * math.pi) ** 0.62)
            land.fill((66, 92, 50), (x, top, 1, 170 - top - abs(x - 66) // 8))
            land.fill((124, 150, 76), (x, top, 1, 2))
        for _ in range(200):
            x, y = rng.randrange(14, 118), rng.randrange(100, 160)
            land.fill(rng.choice(((54, 78, 42), (90, 120, 58))), (x, y, 2, 1))
        stone, lite, deep = (124, 116, 112), (160, 150, 140), (82, 76, 80)
        for row in range(64):
            half = 27 if row > 24 else int(math.sqrt(max(0, 27 ** 2 - (27 - row) ** 2)))
            land.fill(stone if row % 8 else deep, (66 - half - 6, 104 + row, half * 2 + 13, 1))
            land.fill(lite, (66 - half - 6, 104 + row, 2, 1))
        for row in range(58):
            half = 21 if row > 20 else int(math.sqrt(max(0, 21 ** 2 - (21 - row) ** 2)))
            land.fill((14, 12, 18), (66 - half, 110 + row, half * 2 + 1, 1))
        for step in range(6):                   # the last steps of the stairway
            wide = 26 + step * 3
            tone = _mix((40, 36, 42), (146, 136, 126), step / 5.0)
            land.fill(tone, (66 - wide // 2, 144 + step * 4, wide, 4))
            land.fill(_mix(tone, (255, 255, 255), 0.25), (66 - wide // 2, 144 + step * 4, wide, 1))
        for x, y, w in ((30, 160, 9), (98, 164, 11), (104, 158, 6), (22, 166, 6)):
            land.fill(stone, (x, y, w, 5))
            land.fill(lite, (x, y, w, 1))
        for x in (41, 52, 81, 90):              # ivy over the stones
            for y in range(106, 118 + x % 9):
                land.fill((62, 102, 48), (x + (y % 3 == 0), y, 2, 1))
        return land

    def _dawn(self, canvas, t: float) -> None:
        rise = _part(t, 0.0, 9.0)
        top = _mix((44, 46, 88), (88, 142, 200), rise)
        low = _mix((214, 118, 92), (252, 214, 154), rise)
        for row in range(0, 132, 2):
            canvas.fill(_mix(top, low, (row / 131.0) ** 1.3), (0, row, W, 2))
        sun_x, sun_y = 196, 112 - 44 * rise
        self._light(canvas, sun_x, sun_y, 90, (255, 176, 96), 0.75)
        for ray in range(9):                    # slow, soft rays
            a = -math.pi * (ray + 0.5) / 9 + 0.05 * math.sin(t * 0.4)
            for far in range(18, 110, 3):
                tone = int(24 * (1.0 - far / 110.0) * rise)
                canvas.fill((tone, tone * 3 // 4, tone // 3),
                            (int(sun_x + math.cos(a) * far), int(sun_y + math.sin(a) * far), 3, 3),
                            special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(canvas, (255, 236, 182), (sun_x, int(sun_y)), 11)
        pygame.draw.circle(canvas, (255, 250, 226), (sun_x, int(sun_y)), 8)
        for index in range(4):
            x = (index * 97 + t * (2.0 + index * 0.6)) % (W + 70) - 60
            for part, wide in enumerate((26, 44, 34)):
                canvas.fill(_mix(low, (255, 246, 236), 0.6),
                            (int(x + (44 - wide) / 2), 22 + index * 13 % 40 + part * 3, wide, 3))
        for index in range(7):                  # birds
            x = (t * 13 + index * 9 + (index % 3) * 5) % (W + 40) - 20
            y = 44 + index % 3 * 7 + 3 * math.sin(t + index)
            flap = int(1.6 * math.sin(t * 9 + index))
            canvas.fill((44, 40, 56), (int(x), int(y), 1, 1))
            canvas.fill((44, 40, 56), (int(x) - 2, int(y) - 1 + flap, 2, 1))
            canvas.fill((44, 40, 56), (int(x) + 1, int(y) - 1 + flap, 2, 1))
        canvas.blit(self._sheet("dawn", self._dawn_land), (0, 0))
        out, walk = _part(t, 0.8, 3.2), _part(t, 8.2, 3.2)
        x, foot = 66 + 62 * walk, 172 - 0.0 * walk
        depth = int(34 * (1.0 - out))           # still below the top step
        clip = pygame.Rect(40, 0, 180, 170)
        pose = "walk" if t < 4.0 or t > 8.2 else "raise" if t > 5.2 else "stand"
        self._rays(canvas, x + 11, foot - 62, t, 84, _part(t, 5.2, 0.9))
        canvas.set_clip(clip if depth else None)
        person(canvas, self.hero, x, foot + depth, pose, t, scale=2)
        canvas.set_clip(None)
        if depth:                               # the shadow of the vault lies on him
            shade = pygame.Surface((54, 60), pygame.SRCALPHA)
            shade.fill((10, 8, 16, int(170 * (1.0 - out))))
            canvas.blit(shade, (40, 112))
        if t > 5.2:
            lift = _part(t, 5.2, 0.9)
            self._amulet(canvas, x + 11, foot - 48 - 14 * lift, 19, t, lift)
        for index in range(18):                 # seeds of dandelion in the wind
            u = (t * 0.07 + index * 0.137) % 1.0
            canvas.fill((255, 250, 230), (int(u * W * 1.1), int(128 + 34 * math.sin(index * 2.1 + t * 0.6 + u * 6) * 0.6), 1, 1))

    # ------------------------------------------------ 2: the amulet, close up
    def _stones(self, canvas, t: float) -> None:
        """It hangs over the hero's open hands against the morning sky."""
        for row in range(0, H, 2):
            canvas.fill(_mix((70, 92, 156), (250, 196, 148), row / H), (0, row, W, 2))
        for index in range(5):
            x = (index * 83 + t * (3.0 + index)) % (W + 110) - 100
            y = 44 + index * 27 % 96
            for part, wide in enumerate((44, 78, 60)):
                canvas.fill(_mix(_mix((70, 92, 156), (250, 196, 148), y / H), (255, 246, 236), 0.35),
                            (int(x + (78 - wide) / 2), y + part * 4, wide, 4))
        come = _part(t, 0.2, 1.8)
        x, y = W / 2, 92 + 26 * (1.0 - come) + 2.0 * math.sin(t * 1.5)
        self._light(canvas, x, y + 10, 120, (255, 236, 190), 0.6 * come)
        self._rays(canvas, x, y + 10, t, 190, 1.5 * come)
        self._hands(canvas, 150 + 14 * (1.0 - come))
        view = self._sheet("close", self._close_up)
        canvas.blit(view, (int(x) - view.get_width() // 2, int(y) - view.get_height() // 2))
        for index, stone in enumerate((VIOLET, TURQUOISE, LIME, RED)):  # they light up in turn
            flash = max(0.0, 1.0 - abs(t - 2.2 - index * 0.55) / 0.5)
            side, down = (-1, 1, 1, -1)[index], (-1, -1, 1, 1)[index]
            sx, sy = x + side * 15, y + 18 + down * 14
            self._light(canvas, sx, sy, 34, stone, 0.95 * flash)
            for reach in range(1, int(9 * flash) + 1):
                tone = _mix((255, 255, 255), stone, reach / 10.0)
                for ox, oy in ((reach, 0), (-reach, 0), (0, reach), (0, -reach)):
                    canvas.fill(tone, (int(sx + ox), int(sy + oy), 1, 1))
        for index in range(20):
            u = (t * 0.16 + index * 0.137) % 1.0
            a = index * 2.4
            canvas.fill(_mix(STONES[index % 4], (255, 255, 255), 0.5),
                        (int(x + math.cos(a) * (26 + 74 * u)), int(y + 16 + math.sin(a) * (22 + 50 * u) - 18 * u),
                         1 + (u < 0.4), 1 + (u < 0.4)))

    @staticmethod
    def _close_up() -> pygame.Surface:
        """The real model with its chain, brought down to the scene's pixels."""
        big = pygame.Surface((520, 560), pygame.SRCALPHA)
        draw_item_preview(big, big.get_rect(), "item_amulet", GREEN, -YAW)
        return pygame.transform.smoothscale(big, (104, 112))

    def _hands(self, canvas, y: float) -> None:
        """Two open hands reach in from below, in the hero's own sleeves."""
        skin = SKINS[self.hero["skin"]]
        shade, light = _mix(skin, (60, 24, 20), 0.28), _mix(skin, (255, 255, 255), 0.25)
        cloth, trim = self.hero["cloth"], self.hero["trim"]
        for side in (-1, 1):
            def spot(dx, dy, s=side):
                return (W / 2 + s * dx, y + dy)
            pygame.draw.polygon(canvas, cloth, [spot(62, 12), spot(84, 2), spot(128, 40), spot(84, 44)])
            pygame.draw.polygon(canvas, _mix(cloth, (0, 0, 0), 0.3), [spot(66, 18), spot(84, 24), spot(112, 44), spot(80, 44)])
            pygame.draw.polygon(canvas, trim, [spot(56, 9), spot(80, -2), spot(86, 3), spot(62, 15)])
            pygame.draw.polygon(canvas, shade, [spot(12, 14), spot(20, 21), spot(48, 20), spot(64, 12), spot(60, 4)])
            pygame.draw.polygon(canvas, skin, [spot(14, 11), spot(24, 16), spot(46, 15), spot(66, 6), spot(58, -2), spot(38, 5)])
            for finger in range(4):             # curled towards the middle
                fx, fy = 8 + finger * 4, 13 - finger * 2
                pygame.draw.line(canvas, shade, spot(fx + 14, fy + 3), spot(fx, fy - 2), 4)
                pygame.draw.line(canvas, light if finger == 3 else skin, spot(fx + 14, fy + 2), spot(fx, fy - 3), 3)
            pygame.draw.line(canvas, skin, spot(48, 0), spot(36, -10), 5)      # the thumb
            pygame.draw.line(canvas, light, spot(47, -2), spot(37, -11), 1)

    # ------------------------------------------- 3: to the castle of the menu
    def _road(self, canvas, t: float) -> None:
        self._castle.paint(canvas, t + 30.0)
        u = 0.04 + 0.90 * _part(t, 0.4, 10.0)
        for index, look in enumerate(self._walkers[:10]):       # behind the path
            v = 0.02 + 0.078 * index
            pose = "cheer" if abs(u - v) < 0.24 else "wave" if index % 3 else "stand"
            person(canvas, look, 141 + 122 * v ** 0.8 - 16 * (1.0 - v), 167 - 27 * v, pose,
                   t + index * 0.37)
        x, foot = 150 + 122 * u ** 0.8, 179 - 38 * u
        if u < 0.90:
            person(canvas, self.hero, x, foot, "walk", t, rate=7.0)
            self._amulet(canvas, x + 8, foot - 21, 10, t)
        else:                                   # he walks into the light of the gate
            fade = 1.0 - (u - 0.90) / 0.04
            if fade > 0.0:
                person(canvas, self.hero, x, foot, "walk", t, rate=7.0)
                self._amulet(canvas, x + 8, foot - 21, 10, t, fade)
        for index, look in enumerate(self._walkers[10:]):       # and in front of it
            person(canvas, look, 232 + 17 * index, 178 - index % 2 * 4,
                   "cheer" if index % 2 else "wave", t + index * 0.53, flip=True)
        self._petals(canvas, t, 40)

    def _petals(self, canvas, t: float, count: int) -> None:
        for x, y, speed, phase, color in self._confetti[:count]:
            canvas.fill(_mix(color, (255, 255, 255), 0.35),
                        (int(x + 6 * math.sin(t * 1.4 + phase)) % W, int(y + t * speed * 0.7) % H, 2, 1))

    # ------------------------------------------------------ 4: the king's hall
    def _hall_walls(self) -> pygame.Surface:
        hall = pygame.Surface((W, H))
        for row in range(H):
            hall.fill(_mix((70, 58, 66), (112, 92, 88), row / H), (0, row, W, 1))
        for row in range(0, 128, 9):
            for col in range((row // 9 % 2) * 9, W, 18):
                hall.fill((62, 52, 60), (col, row, 17, 1))
                hall.fill((62, 52, 60), (col, row, 1, 8))
        for x in (34, 94, 154, 214, 274):       # tall windows full of sky
            for row in range(62):
                half = 9 if row > 9 else int(math.sqrt(max(0, 81 - (9 - row) ** 2)))
                hall.fill((48, 40, 46), (x - half - 2, 22 + row, half * 2 + 5, 1))
                hall.fill(_mix((132, 188, 232), (252, 232, 184), row / 62.0), (x - half, 22 + row, half * 2 + 1, 1))
            hall.fill((56, 46, 52), (x, 22, 1, 62))
            for bar in (40, 58, 74):
                hall.fill((56, 46, 52), (x - 9, bar, 19, 1))
        for x in (4, 64, 124, 184, 244, 304):   # columns with banners
            hall.fill((138, 122, 112), (x, 12, 14, 118))
            hall.fill((168, 152, 138), (x + 1, 12, 3, 118))
            hall.fill((96, 84, 82), (x + 11, 12, 3, 118))
            hall.fill((160, 142, 126), (x - 3, 8, 20, 6))
            hall.fill((120, 104, 98), (x - 3, 124, 20, 7))
            hall.fill((158, 38, 44), (x + 3, 26, 8, 40))
            hall.fill((236, 196, 92), (x + 3, 26, 8, 2))
            hall.blit(_roundel(8), (x + 3, 42))
            for tip in range(4):
                hall.fill((158, 38, 44), (x + 3 + tip, 66 + tip, 8 - tip * 2, 1))
        for row in range(128, H):               # polished floor, red carpet
            tone = _mix((96, 78, 72), (138, 116, 100), (row - 128) / 52.0)
            hall.fill(tone, (0, row, W, 1))
        for row in range(132, H, 11):
            hall.fill((92, 74, 70), (0, row, W, 1))
        for col in range(-60, W + 60, 34):
            pygame.draw.line(hall, (92, 74, 70), (160 + (col - 160) * 0.7, 128), (col, H))
        hall.fill((150, 32, 40), (0, 148, 246, 18))
        hall.fill((232, 190, 88), (0, 148, 246, 1))
        hall.fill((232, 190, 88), (0, 165, 246, 1))
        for step in range(3):                   # the dais and the throne
            hall.fill(_mix((150, 132, 118), (196, 178, 156), step / 2.0), (226 + step * 8, 156 - step * 6, 94, 26))
            hall.fill((216, 200, 176), (226 + step * 8, 156 - step * 6, 94, 1))
        hall.fill((150, 32, 40), (242, 144, 40, 3))
        hall.fill((198, 150, 58), (262, 82, 30, 62))
        hall.fill((240, 200, 96), (262, 82, 30, 3))
        hall.fill((150, 34, 46), (266, 88, 22, 42))
        for x in (261, 275, 289):
            pygame.draw.circle(hall, (250, 214, 110), (x + 1, 80), 4)
        hall.fill((174, 128, 48), (258, 122, 38, 5))
        hall.blit(_roundel(15), (270, 92))      # above the king's head
        return hall

    def _hall(self, canvas, t: float) -> None:
        canvas.blit(self._sheet("hall", self._hall_walls), (0, 0))
        for index, x in enumerate((34, 94, 154, 214, 274)):     # sun through the windows
            beam = 10 + int(3 * math.sin(t * 0.7 + index))
            points = [(x - 9, 30), (x + 9, 30), (x - 26, 150), (x - 62, 150)]
            shaft = self._sheet(f"beam{index}-{beam}", lambda p=points, b=beam: self._beam(p, b))
            canvas.blit(shaft, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        joy = t > 9.4
        self._rays(canvas, 247, 94, t, 230, 1.2 * _part(t, 8.2, 0.8))    # over the king's hand
        for index, look in enumerate(self._court):              # the court behind
            person(canvas, look, 14 + index * 31, 146 + index % 2 * 2,
                   ("cheer" if index % 2 else "clap") if joy else "stand", t + index * 0.31, scale=2)
        person(canvas, QUEEN, 304, 144, "clap" if joy else "stand", t, scale=2, flip=True)
        person(canvas, GUARD, 206, 147, "stand", t, scale=2)
        walk = _part(t, 0.3, 4.2)
        hero_x = -16 + 210 * walk
        kneel = 4.9 < t < 9.6
        pose = "walk" if t < 4.5 else "kneel" if kneel else "raise" if t > 11.0 else "stand"
        rises = _part(t, 8.2, 0.8)              # the king comes down to him
        king_x = 276 - 40 * _part(t, 5.4, 1.6)
        person(canvas, KING, king_x, 144 + 14 * _part(t, 5.4, 1.6),
               "walk" if 5.4 < t < 7.0 else "raise" if rises > 0.6 else "hold" if t > 7.0 else "stand",
               t, scale=2, flip=rises <= 0.6)
        person(canvas, self.hero, hero_x, 170, pose, t, scale=2)
        give = _part(t, 6.9, 1.4)
        if t < 4.9:
            spot = (hero_x + 15, 126.0)
        else:
            start = (hero_x + 14, 146 - 22 * _part(t, 4.9, 0.8))
            hands = (king_x + 11, 158 - 48 - 16 * rises)
            spot = (start[0] + (hands[0] - start[0]) * give,
                    start[1] + (hands[1] - start[1]) * give - 16 * math.sin(math.pi * give))
        flash = max(0.0, 1.0 - abs(t - 9.2) / 1.1)
        self._light(canvas, *spot, 130, (255, 244, 214), 0.5 * flash)
        self._amulet(canvas, *spot, 19, t, 0.7 + 0.5 * rises)
        if joy:
            self._petals(canvas, t, 70)

    @staticmethod
    def _beam(points, strength: int) -> pygame.Surface:
        shaft = pygame.Surface((W, H))
        pygame.draw.polygon(shaft, (strength * 2, int(strength * 1.7), strength), points)
        return shaft

    # ------------------------------------------------------ 5: the whole town
    @staticmethod
    def _roll_crowd(rng) -> list[tuple]:
        people = []
        for row, (foot, gap) in enumerate(((140, 11), (150, 12), (161, 13), (173, 14))):
            x = rng.uniform(0, gap)
            while x < W + 6:
                people.append((foot + rng.randint(-1, 1), x, townsfolk(rng),
                               rng.choice(("cheer", "cheer", "wave", "clap")), rng.uniform(0, 6),
                               rng.random() < 0.5))
                x += gap + rng.uniform(-2, 3)
        # Room for the stage in the middle of the back rows.
        people = [one for one in people if not (one[0] < 156 and 112 < one[1] < 208)]
        return sorted(people, key=lambda one: one[0])

    def _square(self) -> pygame.Surface:
        town = pygame.Surface((W, H))
        for row in range(H):
            town.fill(_mix((14, 16, 44), (74, 54, 96), min(1.0, row / 120.0)), (0, row, W, 1))
        rng = random.Random(5)
        for _ in range(90):
            tone = rng.randrange(120, 240)
            town.fill((tone, tone, min(255, tone + 20)), (rng.randrange(W), rng.randrange(84), 1, 1))
        stone, lite, deep = (72, 66, 88), (98, 90, 110), (50, 46, 66)
        for x, top, width in ((118, 46, 84), (106, 28, 20), (194, 22, 22), (148, 34, 24)):
            town.fill(stone, (x, top, width, 110))
            town.fill(lite, (x, top, 2, 110))
            town.fill(deep, (x + width - 4, top, 4, 110))
            for col in range(x - 1, x + width, 5):
                town.fill(stone, (col, top - 4, 3, 4))
            for row in range(top + 6, 120, 7):
                for col in range(x + 4 + row // 7 % 2 * 5, x + width - 5, 11):
                    town.fill(deep, (col, row, 4, 1))
        for x, top, half in ((116, 24, 12), (205, 18, 13)):
            for row in range(half + 4):
                town.fill((112, 46, 58), (x - row * half // (half + 4), top - half - 4 + row,
                                          2 * (row * half // (half + 4)) + 1, 1))
        for x, y in ((113, 40), (113, 62), (203, 36), (203, 60), (132, 62), (184, 62), (157, 46), (132, 82), (184, 82)):
            town.fill((40, 34, 46), (x - 1, y - 1, 6, 9))
            town.fill((255, 206, 112), (x, y, 4, 7))
        # Timbered houses on both sides of the square.
        for x, top, width, wall in ((-8, 78, 40, (150, 126, 104)), (30, 90, 34, (166, 140, 112)),
                                    (62, 84, 36, (140, 116, 100)), (222, 86, 36, (158, 132, 106)),
                                    (256, 78, 36, (142, 120, 102)), (290, 88, 40, (168, 142, 114))):
            wall = _mix(wall, (40, 34, 70), 0.42)
            beam = (52, 38, 44)
            town.fill(wall, (x, top, width, 60))
            for col in (x, x + width // 2, x + width - 2):
                town.fill(beam, (col, top, 2, 60))
            for row in (top, top + 20):
                town.fill(beam, (x, row, width, 2))
            peak = width // 2 + 3
            for row in range(peak):
                town.fill(_mix((120, 52, 48), (40, 30, 66), 0.3 + 0.2 * (row % 3 == 0)),
                          (x + width // 2 - row - 1, top - peak + row, row * 2 + 2, 1))
            for col, row in ((x + 6, top + 6), (x + width - 12, top + 6), (x + 6, top + 26), (x + width - 12, top + 26)):
                town.fill((255, 196, 96), (col, row, 6, 8))
                town.fill(beam, (col + 3, row, 1, 8))
        for row in range(128, H):               # cobbles
            town.fill(_mix((66, 56, 74), (92, 76, 82), (row - 128) / 52.0), (0, row, W, 1))
        for _ in range(500):
            x, y = rng.randrange(W), rng.randrange(130, H)
            town.fill(rng.choice(((56, 48, 66), (108, 90, 92))), (x, y, 3, 1))
        # The stage under the castle, with a carpet.
        town.fill((110, 76, 54), (116, 134, 88, 18))
        town.fill((158, 114, 76), (116, 134, 88, 3))
        for col in range(118, 204, 9):
            town.fill((84, 56, 42), (col, 138, 1, 14))
        town.fill((168, 40, 46), (130, 133, 60, 3))
        for x in (116, 202):
            town.fill((120, 88, 58), (x, 84, 2, 52))
        for x in range(116, 204):               # its canopy
            dip = int(5 * math.sin((x - 116) / 88.0 * math.pi))
            town.fill((176, 42, 48) if x // 8 % 2 else (238, 214, 150), (x, 80 + dip, 1, 8 + (x % 8 > 3)))
        return town

    def _feast(self, canvas, t: float) -> None:
        now = self.age
        canvas.blit(self._sheet("square", self._square), (0, 0))
        self._fireworks(canvas, now)
        for x, y in ((110, 6), (204, 0)):       # flags on the two towers
            canvas.fill((120, 92, 64), (x + 6, y, 1, 11))
            for col in range(12):
                wave = int(round(math.sin(now * 5.0 - col * 0.7) * min(1.4, col * 0.3)))
                canvas.fill((206, 50, 50) if col < 9 else (240, 200, 92), (x + 7 + col, y + wave, 1, 6))
        for side in ((0, 72, 116, 84), (204, 84, 320, 70), (0, 100, 116, 96), (204, 96, 320, 98)):
            self._garland(canvas, now, *side)
        for x in (40, 96, 226, 282):            # torches along the square
            canvas.fill((92, 66, 48), (x, 118, 2, 22))
            self._light(canvas, x, 114, 30, (255, 150, 60), 0.42 + 0.08 * math.sin(now * 9 + x))
            for row in range(7):
                sway = math.sin(now * 9 + x + row) * row * 0.25
                wide = max(1, 5 - row * 2 // 3)
                canvas.fill((255, 236, 150) if row < 2 else (255, 170, 60) if row < 5 else (222, 84, 38),
                            (int(x + 1 + sway) - wide // 2, 117 - row, wide, 1))
        self._light(canvas, 160, 104, 70, (255, 190, 110), 0.38)
        self._rays(canvas, 156, 101, now, 78, 1.0)
        person(canvas, GUARD, 124, 134, "stand", now)
        person(canvas, GUARD, 196, 134, "stand", now, flip=True)
        person(canvas, QUEEN, 180, 134, "wave", now, rate=4.0, flip=True)
        person(canvas, KING, 166, 134, "raise", now, flip=True)
        person(canvas, self.hero, 146, 134, "cheer", now, rate=5.0)
        self._amulet(canvas, 156, 101 + math.sin(now * 1.6), 17, now, 1.1)
        for foot, x, look, pose, phase, flip in self._crowd:
            hop = 2 * abs(math.sin(now * 4.4 + phase)) if pose == "cheer" else 0
            person(canvas, look, x, foot - hop, pose, now + phase, flip=flip)
        for x, y, speed, phase, color in self._confetti:
            canvas.fill(color, (int(x + 7 * math.sin(now * 1.7 + phase)) % W, int(y + now * speed) % H,
                                2 if math.sin(now * 6 + phase) > 0 else 1, 2))

    @staticmethod
    def _garland(canvas, now: float, x0: int, y0: int, x1: int, y1: int) -> None:
        """Paper lanterns and pennants on a slack rope."""
        for x in range(x0, x1):
            u = (x - x0) / (x1 - x0)
            y = int(y0 + (y1 - y0) * u + 9 * math.sin(math.pi * u) + 0.8 * math.sin(now * 1.3 + x * 0.05))
            canvas.fill((44, 34, 48), (x, y, 1, 1))
            if x % 14 == 5:
                color = _FIREWORK[(x // 14 + y0) % len(_FIREWORK)]
                glow = 0.75 + 0.25 * math.sin(now * 2.6 + x)
                canvas.fill(tuple(int(c * glow) for c in color), (x - 1, y + 1, 3, 4))
            elif x % 14 == 12:
                for row in range(4):
                    canvas.fill(_mix(_FIREWORK[(x // 14 + 3) % len(_FIREWORK)], (30, 24, 50), 0.35),
                                (x - 1, y + 1 + row, 4 - row, 1))

    def _fireworks(self, canvas, now: float) -> None:
        for lane in range(6):
            local = now * 0.42 + lane * 0.37
            shot, u = int(local), local % 1.0
            rng = random.Random(shot * 11 + lane)
            x, top = rng.randrange(14, W - 14), rng.randrange(14, 58)
            color = _mix(STONES[(shot + lane) % 4], (255, 255, 255), 0.15) if lane % 2 else \
                _FIREWORK[rng.randrange(len(_FIREWORK))]
            if u < 0.28:
                y = int(120 - (120 - top) * (u / 0.28) ** 0.7)
                canvas.fill((255, 224, 160), (x, y, 1, 3))
                canvas.fill((160, 110, 90), (x, y + 3, 1, 3))
                continue
            v = (u - 0.28) / 0.72
            if v < 0.35:
                self._light(canvas, x, top, 44, color, 0.5 * (1.0 - v / 0.35))
            reach = 30 * (1.0 - (1.0 - v) ** 2.6)
            for ring, rays in ((1.0, 26), (0.62, 16), (0.3, 8)):
                for ray in range(rays):
                    if v > 0.6 and (ray + int(now * 14)) % 3 == 0:
                        continue
                    a = ray * math.tau / rays + lane
                    canvas.fill(_mix(color, (40, 34, 74), max(0.0, v * 1.15 - 0.3)),
                                (int(x + math.cos(a) * reach * ring),
                                 int(top + math.sin(a) * reach * ring + v * v * 13), 1 + (v < 0.5), 1))


__all__ = ["Ending", "SCENES"]
