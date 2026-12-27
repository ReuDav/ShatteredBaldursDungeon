"""Living pixel-art scene behind the start menu.

The picture is painted at 320x180 and enlarged four times.  It follows the
computer's clock: the hour sets the light, the date sets the season and the
holiday dressing, and the weather changes every two hours.  Nothing is stored
or downloaded.

Cost: sky and landscape are painted once a minute; a frame only moves the
clouds, a few flames and at most 150 weather pixels.  Every particle's place
is a function of time, so there is no particle list to update.
"""

from __future__ import annotations

import datetime as _dt
import math
import random

import pygame

W, H = 320, 180
_KEY = (255, 0, 255)

SEASONS = ("winter", "spring", "summer", "autumn")
WEATHERS = ("clear", "cloudy", "rain", "storm", "snow", "fog")
#: Odds of each weather, in the order of ``WEATHERS``.
_WEATHER_ODDS = {
    "winter": (28, 18, 0, 0, 44, 10),
    "spring": (42, 22, 24, 4, 0, 8),
    "summer": (54, 18, 10, 18, 0, 0),
    "autumn": (28, 20, 30, 4, 0, 18),
}
# Sunrise and sunset by month on the wall clock of Central Europe.
_SUN = ((7.4, 16.3), (6.8, 17.1), (5.9, 17.9), (5.9, 19.6), (5.0, 20.3),
        (4.7, 20.7), (5.0, 20.6), (5.7, 19.9), (6.4, 18.8), (7.1, 17.8),
        (6.8, 16.2), (7.4, 15.9))
# Light of the four parts of the day: sky top, sky bottom, land tint.
_LIGHT = {
    "night": ((8, 11, 30), (30, 38, 74), (0.34, 0.40, 0.66)),
    "dawn": ((44, 50, 96), (226, 150, 124), (0.80, 0.66, 0.70)),
    "day": ((58, 112, 176), (158, 200, 220), (0.98, 0.98, 0.94)),
    "dusk": ((48, 34, 82), (232, 122, 72), (0.86, 0.60, 0.56)),
}
_GRASS = {"winter": (206, 216, 230), "spring": (96, 146, 62),
          "summer": (82, 128, 52), "autumn": (134, 118, 56)}
_LEAVES = {"spring": ((238, 170, 196), (250, 206, 220), (214, 132, 168)),
           "summer": ((62, 122, 50), (92, 154, 62), (42, 90, 42)),
           "autumn": ((206, 104, 40), (232, 154, 52), (164, 62, 36))}
_FIREWORK = ((255, 214, 92), (255, 96, 88), (112, 220, 255), (150, 255, 140),
             (240, 140, 255), (255, 255, 235))
_TRICOLOR = ((206, 41, 57), (240, 240, 236), (71, 112, 80))

_HERO_ROWS = (
    "..hhhh..",
    ".hhhhhh.",
    ".hffffh.",
    ".hefefh.",
    "..ffff..",
    ".cccccc.",
    "ccbccbcc",
    "cccccccc",
    "s.bbbb.s",
    "..cccc..",
    "..k..k..",
)
# Hood/helm, cloth, belt of the warrior, ranger, sorceress and rogue.
_HEROES = (((186, 190, 198), (150, 154, 164), (176, 44, 40)),
           ((70, 124, 58), (134, 84, 46), (62, 92, 44)),
           ((132, 82, 190), (112, 66, 170), (222, 180, 82)),
           ((112, 72, 46), (92, 58, 38), (54, 40, 32)))


_SEASON_NAMES = {"winter": "Tél", "spring": "Tavasz", "summer": "Nyár",
                 "autumn": "Ősz"}
_PERIOD_NAMES = {"night": "Éjszaka", "dawn": "Hajnal", "day": "Nappal",
                 "dusk": "Alkony"}
_WEATHER_NAMES = {"clear": "Derült", "cloudy": "Felhős", "rain": "Eső",
                  "storm": "Zivatar", "snow": "Hó", "fog": "Köd"}


def easter_sunday(year: int) -> _dt.date:
    """Gregorian Easter (Anonymous algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return _dt.date(year, month, day + 1)


def season_of(date: _dt.date) -> str:
    return SEASONS[date.month % 12 // 3]


def holiday_of(date: _dt.date) -> str | None:
    """Holiday whose dressing the scene wears on ``date``, or None."""
    day = (date.month, date.day)
    if day in ((12, 31), (1, 1)):
        return "newyear"
    if day in ((12, 5), (12, 6)):
        return "mikulas"
    if day >= (12, 7) or day <= (1, 6):
        return "christmas"
    if day == (2, 14):
        return "valentine"
    if day in ((3, 15), (10, 23)):
        return "national"
    if day == (8, 20):
        return "august20"
    if day == (5, 1):
        return "mayday"
    if (10, 25) <= day <= (10, 31):
        return "halloween"
    if day in ((11, 1), (11, 2)):
        return "allsaints"
    if -2 <= (date - easter_sunday(date.year)).days <= 1:
        return "easter"
    return None


def light_of(now: _dt.datetime) -> dict[str, float]:
    """Weights (sum 1) of night, dawn, day and dusk at ``now``."""
    hour = now.hour + now.minute / 60.0
    rise, fall = _SUN[now.month - 1]
    keys = ((rise - 1.1, "night"), (rise, "dawn"), (rise + 1.3, "day"),
            (fall - 1.3, "day"), (fall, "dusk"), (fall + 1.1, "night"))
    if hour <= keys[0][0] or hour >= keys[-1][0]:
        return {"night": 1.0}
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t0 <= hour <= t1:
            u = (hour - t0) / (t1 - t0)
            return {a: 1.0} if a == b else {a: 1.0 - u, b: u}
    return {"day": 1.0}


def weather_of(now: _dt.datetime) -> str:
    """Weather of the current two-hour spell; the same all through it."""
    holiday = holiday_of(now.date())
    if holiday in ("newyear", "august20"):
        return "clear"                  # nobody rains on the fireworks
    if (now.month, now.day) in ((12, 24), (12, 25), (12, 26)):
        return "snow"
    rng = random.Random(now.toordinal() * 12 + now.hour // 2)
    if holiday == "halloween":
        return rng.choice(("clear", "fog", "fog", "cloudy"))
    return rng.choices(WEATHERS, _WEATHER_ODDS[season_of(now.date())])[0]


def _mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


class MenuBackdrop:
    """``draw(surface, time)`` paints the scene over the whole surface."""

    def __init__(self, clock=None, weather: str | None = None) -> None:
        self._clock = clock or _dt.datetime.now
        self._forced_weather = weather
        self._stamp = None
        self._canvas = None
        self._shade = None
        self._shade_size = None
        self._checked = -1e9
        self.auto = True                # weather of the date and hour
        self.amount = 1.0               # rain and snow, 1.0 = as designed

    # -- state ---------------------------------------------------------
    def set_weather(self, auto: bool, amount: float) -> None:
        """Settings page: automatic weather on/off, strength of the fall."""
        if auto != self.auto:
            self.auto = auto
            self._stamp = None          # repaint sky and light
        self.amount = max(0.0, min(1.5, amount))

    def label(self) -> str:
        """Season, time of day and weather in words, for the settings page."""
        self._refresh(self._checked)
        light = light_of(self.now)
        period = max(light, key=light.get)
        names = (_SEASON_NAMES[self.season], _PERIOD_NAMES[period],
                 _WEATHER_NAMES[self.weather])
        return " · ".join(names)

    def _refresh(self, time: float) -> None:
        if self._stamp is not None and 0.0 <= time - self._checked < 1.0:
            return
        self._checked = time
        now = self._clock()
        stamp = (now.year, now.month, now.day, now.hour, now.minute)
        if stamp == self._stamp:
            return
        self._stamp = stamp
        self.now = now
        self.season = season_of(now.date())
        self.holiday = holiday_of(now.date())
        self.weather = self._forced_weather or (
            weather_of(now) if self.auto else "clear")
        light = light_of(now)
        self.dark = light.get("night", 0.0) + 0.45 * (
            light.get("dusk", 0.0) + light.get("dawn", 0.0))
        blend = [[0.0] * 3 for _ in range(3)]
        for name, weight in light.items():
            for slot, values in zip(blend, _LIGHT[name]):
                for axis in range(3):
                    slot[axis] += values[axis] * weight
        top, bottom, tint = blend
        gloom = {"clear": 0.0, "cloudy": 0.45, "snow": 0.55, "fog": 0.60,
                 "rain": 0.75, "storm": 0.95}[self.weather]
        if gloom:
            for sky, level in ((top, 0.70), (bottom, 0.82)):
                grey = sum(sky) / 3.0 * level
                for axis, cast in enumerate((0.94, 1.0, 1.10)):
                    sky[axis] += (grey * cast - sky[axis]) * gloom
            tint = [t * (1.0 - 0.24 * gloom) for t in tint]
        self._tint = tuple(tint)
        self._top, self._bottom = tuple(top), tuple(bottom)
        self._paint_sky()
        self._paint_land()
        self._paint_clouds()
        self._glows = {}
        haze = _mix(self._bottom, (190, 196, 206), 0.35 if self.dark < 0.6 else 0.10)
        self._haze = []
        if self.weather == "fog" or self.holiday in ("halloween", "allsaints"):
            for index in range(3):
                band = pygame.Surface((W * 2, 34), pygame.SRCALPHA)
                rng = random.Random(70 + index)
                for _ in range(26):
                    width = rng.randint(40, 120)
                    x, y = rng.randrange(W), rng.randrange(4, 26)
                    for shift in (0, W):
                        band.fill((*haze, 46 if self.weather == "fog" else 24),
                                  (x + shift, y, width, rng.randint(3, 6)))
                self._haze.append(band)

    def _lit(self, color, extra: float = 1.0):
        return tuple(min(255, max(0, int(c * t * extra)))
                     for c, t in zip(color, self._tint))

    # -- painted once a minute -----------------------------------------
    def _paint_sky(self) -> None:
        sky = pygame.Surface((W, H))
        steps = 30
        for y in range(0, 136):
            value = y / 135.0 * steps
            band = int(value)
            sky.fill(_mix(self._top, self._bottom, (band / steps) ** 1.25),
                     (0, y, W, 1))
            if value - band > 0.5:      # chequered seam between two bands
                seam = _mix(self._top, self._bottom,
                            ((band + 1) / steps) ** 1.25)
                for x in range(y % 2, W, 2):
                    sky.fill(seam, (x, y, 1, 1))
        rng = random.Random(5)
        self._stars = []
        if self.dark > 0.5 and self.weather in ("clear", "fog", "cloudy"):
            count = {"clear": 90, "cloudy": 34, "fog": 24}[self.weather]
            for _ in range(count):
                self._stars.append((rng.randrange(W), int(rng.random() ** 1.4 * 104),
                                    rng.random() * 6.28, rng.random()))
        overcast = self.weather in ("rain", "storm", "snow")
        hour = self.now.hour + self.now.minute / 60.0
        rise, fall = _SUN[self.now.month - 1]
        if rise - 0.4 <= hour <= fall + 0.4 and not overcast:
            along = (hour - rise) / (fall - rise)
            x, y = int(20 + along * 280), int(104 - 88 * math.sin(max(0.0, min(1.0, along)) * math.pi))
            low = 1.0 - min(1.0, (104 - y) / 60.0)
            core = _mix((255, 246, 196), (255, 176, 92), low)
            for radius, power in ((17, 0.16), (12, 0.34)):
                self._disc(sky, x, y, radius, core, power)
            self._disc(sky, x, y, 8, core, 1.0)
        elif not overcast:
            span = 24.0 - (fall - rise)
            along = ((hour - fall) % 24.0) / span
            self._moon(sky, int(24 + along * 272),
                       int(84 - 62 * math.sin(along * math.pi)))
        self._sky = sky

    @staticmethod
    def _disc(target, x, y, radius, color, power) -> None:
        for dy in range(-radius, radius + 1):
            half = int(math.sqrt(radius * radius - dy * dy) + 0.3)
            for dx in range(-half, half + 1):
                px, py = x + dx, y + dy
                if 0 <= px < W and 0 <= py < H:
                    shade = color if power >= 1.0 else _mix(
                        target.get_at((px, py))[:3], color, power)
                    target.fill(shade, (px, py, 1, 1))

    def _moon(self, sky, x, y) -> None:
        """The real phase of the night, within about a day."""
        age = ((self.now - _dt.datetime(2000, 1, 6, 18, 14)).total_seconds()
               / 86400.0) % 29.530588
        phase = age / 29.530588
        radius = 8
        self._disc(sky, x, y, 14, (150, 164, 206), 0.14)
        edge = math.cos(phase * math.tau)
        for dy in range(-radius, radius + 1):
            half = math.sqrt(radius * radius - dy * dy)
            for dx in range(-int(half + 0.3), int(half + 0.3) + 1):
                px, py = x + dx, y + dy
                if not (0 <= px < W and 0 <= py < H):
                    continue
                if phase < 0.5:
                    lit = dx >= edge * half
                else:
                    lit = dx <= -edge * half
                crater = (dx, dy) in ((-3, -2), (-2, -2), (-3, -1), (2, 3),
                                      (3, 3), (3, -4), (0, 1))
                base = (236, 234, 214) if not crater else (204, 202, 188)
                back = sky.get_at((px, py))[:3]
                sky.fill(base if lit else _mix(back, base, 0.10), (px, py, 1, 1))

    def _paint_clouds(self) -> None:
        self._clouds = []
        count = {"clear": 3, "cloudy": 9, "rain": 12, "storm": 14, "snow": 11,
                 "fog": 5}[self.weather]
        rng = random.Random(self.now.toordinal() + self.now.hour // 2)
        light = _mix(self._bottom, (255, 255, 255), 0.42 * (1.0 - self.dark))
        if self.weather in ("rain", "storm"):
            light = _mix(light, (40, 44, 58), 0.45)
        shade = _mix(light, self._top, 0.45)
        for _ in range(count):
            width = rng.randint(34, 78)
            cloud = pygame.Surface((width, 20))
            cloud.fill(_KEY)
            cloud.set_colorkey(_KEY)
            puffs = [(rng.randint(8, width - 9), rng.randint(8, 12),
                      rng.randint(5, 8)) for _ in range(width // 8)]
            for tone, drop in ((shade, 2), (light, 0)):
                for cx, cy, radius in puffs:
                    for dy in range(-radius, radius + 1):
                        if not 0 <= cy + dy + drop < 17 + drop:
                            continue
                        half = int(math.sqrt(radius * radius - dy * dy))
                        left = max(0, cx - half)
                        cloud.fill(tone, (left, min(19, cy + dy + drop),
                                          min(width, cx + half + 1) - left, 1))
            self._clouds.append((cloud, rng.randrange(W + 80),
                                 rng.randint(2, 52 if count > 5 else 34),
                                 rng.uniform(1.4, 4.2)))

    def _ridge(self, land, seed, base, height, color, snow) -> None:
        rng = random.Random(seed)
        waves = [(rng.uniform(0.012, 0.06), rng.random() * 6.28, rng.random())
                 for _ in range(5)]
        total = sum(w[2] for w in waves)
        for x in range(W):
            lift = sum(abs(math.sin(x * f + p)) * a for f, p, a in waves) / total
            top = int(base - height * lift)
            land.fill(color, (x, top, 1, 150 - top))
            if snow and lift > 0.52:
                depth = int((lift - 0.52) * 34) + (x * 7 + seed) % 3
                land.fill(snow, (x, top, 1, max(1, depth)))
            elif x % 3 == seed % 3:
                land.fill(_mix(color, (0, 0, 0), 0.16), (x, top + 2, 1, 7))

    def _paint_land(self) -> None:
        land = pygame.Surface((W, H))
        land.fill(_KEY)
        land.set_colorkey(_KEY)
        winter = self.season == "winter"
        white = self._lit((232, 238, 248))
        far = _mix(self._lit((88, 98, 128)), self._bottom, 0.42)
        near = _mix(self._lit((58, 70, 84)), self._bottom, 0.16)
        cap = _mix(white, self._bottom, 0.30)
        self._ridge(land, 3, 126, 62, far, cap if self.season != "summer" else None)
        self._ridge(land, 11, 132, 34, near, cap if winter else None)
        grass = self._lit(_GRASS[self.season])
        dark = _mix(grass, (0, 0, 0), 0.20)
        self._ground = []
        rng = random.Random(21)
        for x in range(W):
            top = int(141 - 3 * math.sin(x * 0.021 + 0.6) - 2 * math.sin(x * 0.053)
                      - max(0, x - 236) * 0.10)
            self._ground.append(top)
            land.fill(grass, (x, top, 1, H - top))
            land.fill(_mix(grass, (255, 255, 255), 0.16), (x, top, 1, 1))
        # Trodden path from the lower middle to the gate.
        dirt = self._lit((148, 118, 84) if not winter else (176, 178, 190))
        for step in range(90):
            u = step / 89.0
            x = 150 + 122 * u ** 0.8
            y = 179 - 38 * u
            width = 24 * (1.0 - u) + 9
            land.fill(dirt, (int(x - width / 2), int(y), int(width), 1))
            for side in (-1, 1):
                if (step + side) % 3 == 0:
                    land.fill(_mix(dirt, (0, 0, 0), 0.2),
                              (int(x + side * width / 2), int(y), 2, 1))
        for _ in range(240):
            x, y = rng.randrange(W), rng.randrange(146, H)
            land.fill(dark if rng.random() < 0.6 else
                      _mix(grass, (255, 255, 255), 0.12),
                      (x, y, 1 if not winter else 2, 2 if not winter else 1))
        self._castle(land, winter, white)
        self._tree(land, rng, white)
        self._ground_dressing(land, rng)
        self._land = land

    def _castle(self, land, winter, white) -> None:
        stone = self._lit((122, 118, 116))
        lite = self._lit((150, 146, 140))
        deep = self._lit((84, 82, 86))
        self._windows = []
        # (left, top, width) of the keep, two towers and a broken one.
        for x, top, width in ((256, 84, 40), (246, 70, 14), (292, 62, 16),
                              (308, 98, 12)):
            land.fill(stone, (x, top, width, 142 - top))
            land.fill(lite, (x, top, 2, 142 - top))
            land.fill(deep, (x + width - 3, top, 3, 142 - top))
            for row in range(top + 5, 140, 6):
                for col in range(x + 3 + (row // 6 % 2) * 4, x + width - 4, 8):
                    land.fill(deep, (col, row, 3, 1))
            for col in range(x - 1, x + width if x < 308 else x, 4):
                land.fill(stone, (col, top - 3, 2, 3))
                if winter:
                    land.fill(white, (col, top - 4, 2, 1))
            if winter:
                land.fill(white, (x, top, width, 1))
        roof = self._lit((112, 52, 48))
        for x, top, width in ((246, 67, 14), (292, 59, 16)):
            for row in range(width // 2 + 2):
                half = int(row * 0.95)
                y = top - width // 2 - 2 + row
                land.fill(white if winter and row < 6 else roof,
                          (x + width // 2 - half, y, half * 2 + 1, 1))
        for x, y in ((308, 93), (309, 91), (314, 94)):     # broken crown
            land.fill(stone, (x, y, 2, 98 - y))
        for x, y in ((251, 82), (299, 74), (299, 92), (264, 96), (284, 96)):
            land.fill((20, 18, 26), (x - 1, y - 1, 4, 6))
            self._windows.append((x, y))
        # The gate of the dungeon: an arch that swallows all light.
        for row in range(24):
            half = 9 if row > 8 else int(math.sqrt(max(0, 81 - (9 - row) ** 2)))
            land.fill(lite, (274 - half - 2, 116 + row, half * 2 + 5, 1))
        for row in range(23):
            half = 8 if row > 7 else int(math.sqrt(max(0, 64 - (8 - row) ** 2)))
            land.fill((10, 8, 14), (274 - half, 118 + row, half * 2 + 1, 1))
        for bar in range(268, 282, 4):
            land.fill((52, 48, 50), (bar, 118, 1, 9))
        for x in (259, 288):
            land.fill(self._lit((84, 58, 38)), (x, 123, 2, 7))

    def _tree(self, land, rng, white) -> None:
        bark, side = self._lit((92, 66, 48)), self._lit((64, 46, 38))
        for y in range(84, 152):
            width = 6 + (max(0, y - 140) // 3) - (1 if y < 100 else 0)
            land.fill(bark, (22 - width // 2, y, width, 1))
            land.fill(side, (22 + width // 2 - 2, y, 2, 1))
        tips = []
        for x1, y1, x2, y2 in ((22, 96, 4, 72), (22, 90, 40, 66), (21, 88, 16, 54),
                               (23, 104, 48, 86), (21, 106, 2, 94), (22, 86, 30, 50)):
            for step in range(25):
                u = step / 24.0
                x, y = int(x1 + (x2 - x1) * u), int(y1 + (y2 - y1) * u ** 0.8)
                size = 3 if u < 0.4 else 2 if u < 0.75 else 1
                land.fill(bark, (x, y, size, size))
                if self.season == "winter" and u > 0.15:
                    land.fill(white, (x, y - 1, size, 1))
            tips.append((x2, y2))
        leaves = _LEAVES.get(self.season)
        if leaves:
            tones = [self._lit(c) for c in leaves]
            sparse = 0.45 if self.season == "autumn" and self.now.month == 11 else 1.0
            for cx, cy in tips + [(22, 70), (12, 80), (34, 78)]:
                for _ in range(int(120 * sparse)):
                    angle, reach = rng.random() * math.tau, rng.random() ** 0.6
                    x = int(cx + math.cos(angle) * reach * 15)
                    y = int(cy + math.sin(angle) * reach * 11)
                    tone = tones[1] if y < cy - 3 else tones[2] if y > cy + 4 else tones[0]
                    land.fill(tone, (x, y, 2, 2))

    def _sprite(self, target, rows, colors, x, y) -> None:
        for dy, row in enumerate(rows):
            for dx, mark in enumerate(row):
                color = colors.get(mark)
                if color is not None:
                    target.fill(color, (x + dx, y + dy, 1, 1))

    def _ground_dressing(self, land, rng) -> None:
        lit = self._lit
        if self.season in ("spring", "summer"):
            colors = ((244, 214, 92), (236, 240, 244), (226, 104, 120))
            for _ in range(34):
                x, y = rng.randrange(W), rng.randrange(148, 178)
                land.fill(lit((56, 108, 44)), (x, y + 1, 1, 2))
                land.fill(lit(colors[rng.randrange(3)]), (x, y, 1, 1))
        elif self.season == "autumn":
            for _ in range(110):
                x, y = rng.randrange(W), rng.randrange(146, 179)
                land.fill(lit(_LEAVES["autumn"][rng.randrange(3)]), (x, y, 2, 1))
        else:                           # a snowman keeps watch at the path
            snow, shade = lit((238, 243, 250)), lit((186, 198, 218))
            for cx, cy, radius in ((124, 170, 6), (124, 161, 4), (124, 155, 3)):
                self._disc(land, cx, cy, radius, shade, 1.0)
                self._disc(land, cx - 1, cy - 1, radius - 1, snow, 1.0)
            land.fill(lit((40, 38, 44)), (120, 151, 9, 1))
            land.fill(lit((40, 38, 44)), (122, 147, 5, 4))
            for x, y in ((122, 154), (125, 154), (123, 160), (123, 163)):
                land.fill((30, 28, 34), (x, y, 1, 1))
            land.fill(lit((236, 130, 44)), (123, 155, 4, 1))
        # Log seats and the four heroes around the fire.
        log = lit((104, 72, 48))
        for x, y in ((46, 163), (82, 163)):
            land.fill(log, (x, y, 16, 4))
            land.fill(lit((150, 110, 74)), (x, y, 2, 4))
        skin = lit((222, 176, 138), 1.1)
        for index, (hood, cloth, belt) in enumerate(_HEROES):
            x = (45, 55, 81, 91)[index]
            warm = 1.15 if self.dark > 0.5 else 1.0
            colors = {"h": lit(hood, warm), "c": lit(cloth, warm),
                      "b": lit(belt, warm), "f": skin, "s": skin,
                      "e": (26, 22, 28), "k": lit((54, 40, 32))}
            self._sprite(land, _HERO_ROWS, colors, x, 154)
            if index == 0:              # the warrior's horns
                horn = lit((226, 206, 158))
                for hx, hy in ((x, 153), (x, 152), (x + 7, 153), (x + 7, 152)):
                    land.fill(horn, (hx, hy, 1, 2))
        for x, y, w in ((66, 170, 11), (68, 168, 7)):
            land.fill(lit((92, 62, 42)), (x, y, w, 2))
        self._holiday_dressing(land, rng)

    def _holiday_dressing(self, land, rng) -> None:
        lit, holiday = self._lit, self.holiday
        self._bulbs = []
        if holiday == "christmas":
            for tier, (top, half, rows) in enumerate(((100, 7, 15), (110, 10, 18),
                                                      (122, 14, 22))):
                for row in range(rows):
                    wide = int(half * (row + 1) / rows)
                    tone = lit((34, 96, 58) if (row + tier) % 4 else (52, 124, 72))
                    land.fill(tone, (230 - wide, top + row, wide * 2 + 1, 1))
                land.fill(lit((232, 240, 248)), (230 - half + 2, top + rows - 2, 5, 1))
                land.fill(lit((232, 240, 248)), (230 + half - 8, top + rows - 3, 5, 1))
            land.fill(lit((92, 62, 42)), (228, 144, 5, 8))
            for row in range(5):
                for col in range(4 + row):
                    reach = 2 + row * 5 // 2
                    self._bulbs.append((230 - reach + col * 2 * reach
                                        // (3 + row), 108 + row * 8 + col % 2))
            for x, color, ribbon in ((215, (196, 54, 52), (240, 210, 96)),
                                     (235, (64, 104, 190), (236, 240, 244)),
                                     (243, (76, 150, 84), (214, 64, 60))):
                land.fill(lit(color), (x, 146, 8, 7))
                land.fill(lit(ribbon), (x + 3, 146, 2, 7))
                land.fill(lit(ribbon), (x + 2, 144, 4, 2))
        elif holiday == "mikulas":
            for x in (262, 284):        # polished boots by the gate
                land.fill(lit((170, 40, 40)), (x, 138, 4, 7))
                land.fill(lit((170, 40, 40)), (x, 143, 7, 3))
                land.fill(lit((240, 240, 240)), (x - 1, 137, 6, 2))
                land.fill(lit((236, 170, 60)), (x + 1, 135, 2, 2))
        elif holiday == "halloween":
            self._pumpkins = ((250, 143), (290, 141), (112, 158), (206, 166))
            for x, y in self._pumpkins:
                self._disc(land, x + 5, y + 4, 5, lit((216, 110, 34)), 1.0)
                for line in (2, 5, 8):
                    land.fill(lit((172, 78, 26)), (x + line, y + 1, 1, 7))
                land.fill(lit((70, 104, 48)), (x + 5, y - 3, 1, 3))
        elif holiday == "allsaints":
            self._candles = [(104 + i * 9 + rng.randrange(4), 150 + rng.randrange(20))
                             for i in range(14)]
            for x, y in self._candles:
                land.fill(lit((168, 40, 40)), (x, y, 3, 4))
        elif holiday == "easter":
            for _ in range(13):
                x, y = rng.randrange(100, 240), rng.randrange(150, 172)
                color = lit(((232, 92, 96), (96, 160, 226), (244, 206, 88),
                             (170, 112, 208))[rng.randrange(4)])
                land.fill(color, (x + 1, y, 3, 6))
                land.fill(color, (x, y + 2, 5, 3))
                land.fill(lit((250, 248, 240)), (x, y + 3, 5, 1))
            fur, ear = lit((238, 230, 220)), lit((236, 170, 176))
            for x, y in ((118, 150), (222, 156)):
                land.fill(fur, (x, y, 2, 6))
                land.fill(fur, (x + 4, y, 2, 6))
                land.fill(ear, (x, y + 1, 1, 4))
                land.fill(fur, (x - 1, y + 5, 8, 5))
                land.fill(fur, (x - 2, y + 9, 10, 7))
                land.fill((30, 24, 28), (x, y + 7, 1, 1))
                land.fill((30, 24, 28), (x + 5, y + 7, 1, 1))
                land.fill(ear, (x + 2, y + 8, 2, 1))
        elif holiday == "mayday":
            land.fill(lit((196, 160, 112)), (230, 92, 2, 62))
            for row in range(12):
                land.fill(lit((70, 136, 62)), (230 - row // 2, 82 + row, row + 2, 1))

    # -- painted every frame -------------------------------------------
    def _glow(self, canvas, x, y, radius, color, power) -> None:
        """Additive disc of light, cached by size and strength."""
        level = max(1, int(power * 12))
        key = (radius, color, level)
        glow = self._glows.get(key)
        if glow is None:
            glow = pygame.Surface((radius * 2 + 1, radius * 2 + 1))
            glow.fill((0, 0, 0))
            rings = 4 if radius < 20 else 9
            for part in range(rings):
                size = radius * (rings - part) // rings
                tone = tuple(int(c * level / 12 * (part + 1) / rings) for c in color)
                pygame.draw.circle(glow, tone, (radius, radius), size)
            self._glows[key] = glow
        canvas.blit(glow, (int(x) - radius, int(y) - radius),
                    special_flags=pygame.BLEND_RGB_ADD)

    def _flame(self, canvas, time, x, y, size, seed) -> None:
        for row in range(size):
            u = row / size
            sway = math.sin(time * 9.0 + seed + row * 0.9) * u * 1.6
            wide = max(1, int((1.0 - u) * size * 0.62
                              * (0.85 + 0.25 * math.sin(time * 13.0 + seed * 2 + row))))
            color = (255, 236, 150) if u < 0.30 else (255, 170, 60) if u < 0.62 \
                else (222, 84, 38)
            canvas.fill(color, (int(x + sway) - wide // 2, y - row, wide, 1))

    def draw(self, surface, time: float) -> None:
        self._refresh(time)
        if self._canvas is None:
            self._canvas = pygame.Surface((W, H))
        canvas = self._canvas
        canvas.blit(self._sky, (0, 0))
        for x, y, phase, bright in self._stars:
            glint = 0.5 + 0.5 * math.sin(time * (0.8 + bright) + phase)
            tone = int((70 + 150 * bright * glint) * self.dark) + 30
            canvas.fill((tone, tone, min(255, tone + 18)), (x, y, 1, 1))
        if self._stars and self.weather == "clear" and time % 17.0 < 0.55:
            u = time % 17.0 / 0.55
            sx = 60 + int(time // 17.0) * 83 % 180
            for tail in range(9):
                canvas.fill(_mix((255, 255, 255), self._top, tail / 9.0),
                            (int(sx + u * 60) - tail * 2, int(14 + u * 26) - tail, 2, 1))
        for cloud, x, y, speed in self._clouds:
            span = W + 80
            canvas.blit(cloud, (int((x + time * speed) % span) - 79, y))
        if self.holiday in ("newyear", "august20") and self.dark > 0.4:
            self._draw_fireworks(canvas, time)
        if self.holiday in ("mikulas", "christmas") and self.dark > 0.4:
            self._draw_sleigh(canvas, time)
        flash = self._lightning(canvas, time) if self.weather == "storm" else 0.0
        canvas.blit(self._land, (0, 0))
        self._draw_living_land(canvas, time)
        if self.season == "winter" and self.weather != "snow" and self.auto:
            self._fall(canvas, time, "snow", int(26 * self.amount))
        self._draw_weather(canvas, time)
        self._draw_ambient(canvas, time)
        if flash > 0.0:
            tone = int(120 * flash)
            canvas.fill((tone, tone, tone + 12), special_flags=pygame.BLEND_RGB_ADD)
        size = surface.get_size()
        if self._shade is None or self._shade_size != size:
            self._shade, self._shade_size = self._reading_shade(size), size
        surface.blit(pygame.transform.scale(canvas, size), (0, 0))
        surface.blit(self._shade, (0, 0))

    @staticmethod
    def _reading_shade(size) -> pygame.Surface:
        """Darkens the title's part of the sky, so gold reads on a noon sky."""
        width, height = size
        shade = pygame.Surface((width, height // 2), pygame.SRCALPHA)
        step = max(1, height // H)
        for row in range(0, height // 2, step):
            v = row / height
            power = 150 if v < 0.24 else max(0.0, 150 * (1.0 - (v - 0.24) / 0.22))
            if power <= 1:
                break
            shade.fill((10, 9, 16, int(power)), (0, row, width, step))
        return shade

    def _draw_living_land(self, canvas, time) -> None:
        glow = 0.12 + 0.88 * self.dark
        if self.dark > 0.3 or self.weather in ("storm", "rain", "fog"):
            for index, (x, y) in enumerate(self._windows):
                if self.holiday != "halloween" and index == 2 and self.now.hour in range(1, 6):
                    continue
                warm = 0.86 + 0.14 * math.sin(time * 3.1 + index * 2.0)
                color = (int(250 * warm), int(186 * warm), 84)
                if self.holiday == "halloween":
                    color = (int(130 * warm), int(240 * warm), 96)
                canvas.fill(color, (x, y, 2, 4))
        for index, x in enumerate((259, 288)):
            self._glow(canvas, x + 1, 120, 13, (120, 66, 22),
                       glow * (0.8 + 0.2 * math.sin(time * 11 + index * 3)))
            self._flame(canvas, time, x + 1, 123, 6, index * 4.0)
        self._glow(canvas, 71, 163, 34, (84, 42, 12),
                   glow * (0.82 + 0.18 * math.sin(time * 8.3)))
        self._flame(canvas, time, 71, 168, 13, 1.7)
        for index in range(6):          # sparks over the camp fire
            u = (time * 0.55 + index / 6.0) % 1.0
            canvas.fill((255, 190, 90) if u < 0.6 else (150, 74, 40),
                        (int(71 + math.sin(index * 2.4 + u * 5) * 7), int(158 - u * 34), 1, 1))
        for index in range(5):          # chimney smoke of the keep
            u = (time * 0.09 + index / 5.0) % 1.0
            size = 2 + int(u * 4)
            tone = _mix(self._lit((168, 166, 172)), self._bottom, 0.35 + u * 0.55)
            canvas.fill(tone, (int(278 + u * 20 + math.sin(u * 7) * 2),
                               int(80 - u * 34), size, max(1, size - 1)))
        colors = None
        if self.holiday in ("national", "august20"):
            colors = _TRICOLOR
        for x, y in ((253, 47), (300, 38)):
            canvas.fill(self._lit((120, 92, 64)), (x, y, 1, 12))
            self._flag(canvas, time, x, y, colors or ((168, 40, 40),) * 3)
        if colors:
            for x in (216, 232):
                canvas.fill(self._lit((120, 92, 64)), (x, 122, 1, 34))
                self._flag(canvas, time, x, 122, colors, 12)
        self._draw_holiday(canvas, time)

    def _flag(self, canvas, time, x, y, colors, length: int = 9) -> None:
        for col in range(length):
            wave = int(round(math.sin(time * 5.0 - col * 0.7) * min(1.4, col * 0.3)))
            for row in range(6):
                canvas.fill(self._lit(colors[row // 2]), (x + 1 + col, y + row + wave, 1, 1))

    def _draw_holiday(self, canvas, time) -> None:
        holiday = self.holiday
        if holiday == "christmas":
            for index, (x, y) in enumerate(self._bulbs):
                on = (int(time * 1.6) + index) % 3
                color = _FIREWORK[(index * 2 + 1) % 5]
                canvas.fill(color if on else _mix(color, (24, 60, 40), 0.7), (x, y, 1, 1))
                if on and self.dark > 0.4 and index % 5 == 0:
                    self._glow(canvas, x, y, 4, tuple(c // 5 for c in color), 1.0)
            pulse = 0.75 + 0.25 * math.sin(time * 2.4)
            self._glow(canvas, 230, 98, 9, (120, 100, 30), pulse)
            for x, y, w, h in ((230, 94, 1, 9), (226, 98, 9, 1), (229, 96, 3, 5)):
                canvas.fill((255, 232, 120), (x, y, w, h))
        elif holiday == "halloween":
            for index, (x, y) in enumerate(self._pumpkins):
                warm = 0.75 + 0.25 * math.sin(time * 7.0 + index * 1.9)
                self._glow(canvas, x + 5, y + 5, 10, (110, 60, 12), warm * (0.4 + self.dark * 0.6))
                color = (255, int(214 * warm), 80)
                for dx, dy, w in ((2, 2, 2), (7, 2, 2), (3, 5, 5), (4, 6, 1), (6, 6, 1)):
                    canvas.fill(color, (x + dx, y + dy, w, 1))
            for index in range(7):
                u = (time * (0.05 + index * 0.006) + index * 0.37) % 1.0
                x = int(-10 + u * (W + 20))
                y = int(66 + index * 7 % 34 + math.sin(time * 1.4 + index * 2) * 9)
                wing = 1 if math.sin(time * 15 + index) > 0 else -1
                for dx, dy in ((-3, wing), (-2, 0), (-1, 0), (0, 1), (1, 0), (2, 0), (3, wing)):
                    canvas.fill((22, 16, 30), (x + dx, y + dy, 1, 1))
        elif holiday == "allsaints":
            for index, (x, y) in enumerate(self._candles):
                self._glow(canvas, x + 1, y - 1, 7, (100, 60, 18),
                           0.7 + 0.3 * math.sin(time * 6 + index * 2.1))
                canvas.fill((255, 224, 130), (x + 1, y - 2 - (int(time * 7 + index) % 2), 1, 2))
        elif holiday == "mayday":
            for index in range(6):
                color = self._lit(_FIREWORK[index])
                for step in range(26):
                    x = 230 + math.sin(step * 0.16 + time * 1.1 + index * 1.05) * step * 0.55
                    canvas.fill(color, (int(x), 94 + step, 1, 1))

    def _draw_sleigh(self, canvas, time) -> None:
        u = time % 38.0 / 16.0
        if u >= 1.0:
            return
        x = int(W + 20 - u * (W + 70))
        y = int(52 - math.sin(u * math.pi) * 16)
        dark = (18, 16, 28)
        for index in range(3):
            dx, dy = x + index * 9, y + int(math.sin(time * 6 + index) * 1.5)
            canvas.fill(dark, (dx, dy, 6, 2))
            canvas.fill(dark, (dx - 1, dy - 2, 2, 2))
            canvas.fill(dark, (dx - 1, dy - 4, 1, 2))
            leg = int(time * 8 + index) % 2
            canvas.fill(dark, (dx + leg, dy + 2, 1, 2))
            canvas.fill(dark, (dx + 5 - leg, dy + 2, 1, 2))
        canvas.fill((240, 60, 50), (x - 2, y - 1, 1, 1))
        canvas.fill(dark, (x + 27, y, 6, 1))
        canvas.fill(dark, (x + 32, y - 1, 11, 4))
        canvas.fill((150, 34, 34), (x + 35, y - 5, 4, 4))
        canvas.fill((226, 222, 220), (x + 35, y - 5, 1, 2))
        for index in range(12):
            glint = (time * 2 + index * 0.31) % 1.0
            if glint < 0.6:
                canvas.fill((255, 226, 130), (x + 46 + index * 3,
                                              y + int(math.sin(index * 2.2) * 4), 1, 1))

    def _draw_fireworks(self, canvas, time) -> None:
        for lane in range(4):
            local = time * 0.55 + lane * 0.27
            shot, u = int(local), local % 1.0
            rng = random.Random(shot * 7 + lane)
            x, top = rng.randrange(30, W - 30), rng.randrange(22, 72)
            color = _FIREWORK[rng.randrange(len(_FIREWORK))]
            if self.holiday == "august20":
                color = ((240, 70, 70), (250, 250, 246), (96, 214, 120))[shot % 3]
            if u < 0.3:
                y = int(136 - (136 - top) * (u / 0.3) ** 0.7)
                canvas.fill((255, 224, 160), (x, y, 1, 3))
                continue
            v = (u - 0.3) / 0.7
            reach = 27 * (1.0 - (1.0 - v) ** 2.4)
            for ring, rays in ((1.0, 22), (0.55, 12)):
                for ray in range(rays):
                    if v > 0.65 and (ray + int(time * 16)) % 3 == 0:
                        continue
                    angle = ray * math.tau / rays + lane
                    canvas.fill(_mix(color, self._top, max(0.0, v * 1.1 - 0.25)),
                                (int(x + math.cos(angle) * reach * ring),
                                 int(top + math.sin(angle) * reach * ring + v * v * 12), 1, 1))
            if v < 0.25:
                self._glow(canvas, x, top, 24, tuple(c // 4 for c in color), 1.0 - v * 4)

    def _lightning(self, canvas, time) -> float:
        local = time / 6.5
        since = (local % 1.0) * 6.5
        if since > 0.45:
            return 0.0
        rng = random.Random(int(local) + 900)
        if since < 0.22:
            x, y = rng.randrange(40, W - 40), 14
            while y < 124:
                nx, ny = x + rng.randint(-7, 7), y + rng.randint(6, 13)
                pygame.draw.line(canvas, (236, 240, 255), (x, y), (nx, ny), 1)
                if rng.random() < 0.25:
                    pygame.draw.line(canvas, (170, 180, 226), (nx, ny),
                                     (nx + rng.randint(-14, 14), ny + 10), 1)
                x, y = nx, ny
        # Two quick soft pulses; no hard strobing.
        return 0.55 * max(0.0, 1.0 - since / 0.16) if since < 0.2 else \
            0.35 * max(0.0, 1.0 - (since - 0.2) / 0.25)

    def _fall(self, canvas, time, kind, count) -> None:
        if kind == "rain":
            tone = _mix(self._bottom, (190, 210, 240), 0.55)
            for i in range(count):
                speed = 150 + i * 37 % 70
                x = (i * 71.3 + time * -34) % W
                y = (i * 47.9 + time * speed) % (H + 12) - 6
                canvas.fill(tone, (int(x), int(y), 1, 3 + i % 3))
                if i % 4 == 0:          # splashes
                    u = (time * 2.6 + i * 0.17) % 1.0
                    sx, sy = (i * 53 + int(time * 2.6 + i * 0.17) * 97) % W, 146 + i * 13 % 33
                    canvas.fill(tone, (sx - int(u * 2), sy - 1, 1, 1))
                    canvas.fill(tone, (sx + int(u * 2), sy - 1, 1, 1))
        elif kind == "snow":
            tone = _mix((250, 252, 255), self._lit((250, 252, 255)), 0.45)
            for i in range(count):
                speed = 9 + i * 29 % 15
                x = (i * 67.7 + time * 3 + math.sin(time * 0.9 + i) * 5) % W
                y = (i * 43.1 + time * speed) % H
                size = 2 if i % 5 == 0 else 1
                canvas.fill(tone, (int(x), int(y), size, size))
        else:                           # leaves, petals, hearts
            if kind == "heart":
                tones = ((232, 72, 104), (248, 128, 158))
            else:
                tones = _LEAVES["spring" if kind == "petal" else "autumn"]
            for i in range(count):
                speed = 8 + i * 31 % 9
                x = (i * 59.3 + time * 11 + math.sin(time * 1.3 + i * 1.7) * 8) % W
                y = (i * 41.9 + time * speed) % H
                tone = self._lit(tones[i % len(tones)])
                flat = math.sin(time * 4 + i) > 0
                if kind == "heart":
                    for dx, dy, w in ((0, 0, 1), (2, 0, 1), (0, 1, 3), (1, 2, 1)):
                        canvas.fill(tone, (int(x) + dx, int(y) + dy, w, 1))
                else:
                    canvas.fill(tone, (int(x), int(y), 2 if flat else 1, 1 if flat else 2))

    def _draw_weather(self, canvas, time) -> None:
        if self.weather in ("rain", "storm"):
            self._fall(canvas, time, "rain", int(
                (110 if self.weather == "rain" else 150) * self.amount))
        elif self.weather == "snow":
            self._fall(canvas, time, "snow", int(130 * self.amount))
        for index, band in enumerate(self._haze):
            shift = int(time * (3 + index * 2)) % W
            canvas.blit(band, (-shift, 92 + index * 26))

    def _draw_ambient(self, canvas, time) -> None:
        wet = self.weather in ("rain", "storm")
        if self.holiday == "valentine":
            self._fall(canvas, time, "heart", 22)
        elif self.season == "spring" and not wet:
            self._fall(canvas, time, "petal", 34)
        elif self.season == "autumn":
            self._fall(canvas, time, "leaf", 30 if not wet else 16)
        elif self.season == "summer" and not wet:
            if self.dark > 0.5:         # fireflies
                for i in range(22):
                    blink = math.sin(time * 1.7 + i * 2.3)
                    if blink < -0.1:
                        continue
                    x = (i * 47 + math.sin(time * 0.5 + i) * 13) % W
                    y = 132 + i * 19 % 42 + math.sin(time * 0.8 + i * 1.3) * 6
                    canvas.fill((int(130 + 110 * max(0.0, blink)), 240, 110),
                                (int(x), int(y), 1, 1))
            else:                       # butterflies
                for i in range(5):
                    x = int((i * 73 + time * (5 + i)) % (W + 10)) - 5
                    y = int(146 + i * 7 % 24 + math.sin(time * 2 + i * 2) * 5)
                    tone = _FIREWORK[(i * 2 + 5) % 6]
                    if math.sin(time * 14 + i) > 0:
                        canvas.fill(tone, (x - 1, y - 1, 1, 2))
                        canvas.fill(tone, (x + 1, y - 1, 1, 2))
                    canvas.fill((40, 34, 40), (x, y - 1, 1, 2))
