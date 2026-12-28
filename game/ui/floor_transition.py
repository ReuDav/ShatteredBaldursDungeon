"""The picture between two floors, after SPD's ``InterlevelScene``.

The new floor is already loaded when this starts; the world stands still while
the last frame melts into the cover of the region and the cover melts into the
new floor.  Descending sinks the picture, climbing lifts it, and a fall tears
downwards past it.  The first step into a region also tells its story and
waits for the player.
"""
from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import pygame

from game.ui import theme as T

COVER_FOLDER = ("assets", "ui", "region_covers")
#: Regions that share a picture with another one.
COVER_OF = {"final": "hell"}
FADE = 0.36
#: Seconds the cover stands still (SPD: 0.33 fast, 0.67 normal, 1.33 slow).
HOLD = {"fast": 0.45, "normal": 0.80, "region": 1.40}
LABELS = {"descend": "Lemész", "ascend": "Felmész", "fall": "Zuhansz!",
          "load": "Betöltés", "start": "Indul a kaland"}
OVERSCAN = 1.14
STORIES = {
    "sewers": "A város alatt a csatornák évszázadok óta nyelik a szennyet és a "
              "titkokat. Mostanában valami más is szivárog itt: lentről jövő, "
              "keserű mágia, amelytől a patkányok megnőttek, és a gnollok "
              "közelebb merészkednek.\n\nAz őrjáratok már nem jönnek vissza. "
              "Te most indulsz.",
    "prison": "Ezeket a katakombákat börtönnek ásták, a világ legveszélyesebb "
              "embereinek. Aztán a mélyből felkúszó suttogás előbb a rabokat, "
              "majd az őröket is elvitte.\n\nA kapukat kívülről zárták be. A "
              "csontok azóta is teljesítik a szolgálatot.",
    "caves": "A börtön alatt a hegy üreges. Törp bányászok vájták, gépeik még "
             "mindig járnak, pedig már senki sem fizeti a bérüket.\n\nA "
             "kristályok fényében gnollok táboroznak. A legnagyobb gép, a "
             "DM-300, senkit sem enged tovább.",
    "dwarven": "Itt állt a törpök büszkesége, arany és kő kiapadhatatlan "
               "városa. Egy napon a kapui bezárultak, és a király olyan erőt "
               "hívott segítségül, amelyért a népe fizetett.\n\nA trónterem "
               "még fényes. Az udvartartás már nem él.",
    "hell": "A város legmélyén a kő megolvadt, és a csarnokok már nem ennek a "
            "világnak engedelmeskednek. Itt nincs őr, nincs csapda, amit ember "
            "keze rakott.\n\nCsak éhség van. És valami, ami régóta figyeli, "
            "ahogy közeledsz.",
}
_covers: dict[tuple[str, int, int], pygame.Surface | None] = {}


def cover_dir() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        base = Path(__file__).resolve().parent.parent.parent
    return base.joinpath(*COVER_FOLDER)


def region_cover(zone_key: str, size: tuple[int, int]) -> pygame.Surface | None:
    """The region's picture, scaled to fill ``size`` (cropped, never stretched)."""
    key = (COVER_OF.get(zone_key, zone_key), int(size[0]), int(size[1]))
    if key not in _covers:
        _covers.clear()                 # one region at a time is enough
        try:
            image = pygame.image.load(str(cover_dir() / f"{key[0]}.jpg"))
            scale = max(size[0] / image.get_width(), size[1] / image.get_height())
            image = pygame.transform.smoothscale(
                image, (math.ceil(image.get_width() * scale),
                        math.ceil(image.get_height() * scale)))
            if pygame.display.get_surface() is not None:
                image = image.convert()
        except (pygame.error, FileNotFoundError, OSError):
            image = None
        _covers[key] = image
    return _covers[key]


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


class FloorTransition:
    """One change of floor: fade in, hold (or story), fade out."""

    def __init__(self, mode: str, zone_key: str, zone_name: str, floor: int,
                 before: pygame.Surface | None = None, pace: str = "normal",
                 story: bool = False) -> None:
        self.mode, self.zone_key, self.zone_name = mode, zone_key, zone_name
        self.floor = int(floor)
        self.before = before
        self.story = STORIES.get(zone_key) if story else None
        self.hold = HOLD[pace]
        self.phase, self.timer, self.age = "in", 0.0, 0.0
        self.done = False
        self.button = pygame.Rect(0, 0, 0, 0)
        rng = random.Random(self.floor * 31 + 5)
        self.streaks = [(rng.random(), rng.random(), rng.uniform(0.5, 1.6))
                        for _ in range(46)] if mode == "fall" else []

    # -- time and input ------------------------------------------------------
    @property
    def span(self) -> float:
        return FADE * 2 + self.hold

    def update(self, dt: float) -> None:
        """Advance; a long loading frame must not swallow the picture."""
        dt = max(0.0, min(0.05, dt))
        self.timer += dt
        self.age += dt
        if self.phase == "in" and self.timer >= FADE:
            self.phase, self.timer = "hold", 0.0
        elif self.phase == "hold" and self.story is None and self.timer >= self.hold:
            self.leave()
        elif self.phase == "out" and self.timer >= FADE:
            self.done = True

    def leave(self) -> None:
        if self.phase != "out":
            self.phase, self.timer = "out", 0.0

    def press(self) -> None:
        """Any key or click moves on, but never before the cover is seen."""
        if self.phase == "hold":
            self.leave()

    # -- drawing ---------------------------------------------------------------
    def _alpha(self) -> float:
        if self.phase == "in":
            return _ease(self.timer / FADE)
        if self.phase == "out":
            return 1.0 - _ease(self.timer / FADE)
        return 1.0

    def _offset(self, spare: int) -> int:
        """Top edge of the visible window inside the taller picture."""
        if self.mode == "fall":
            return int(spare * _ease(self.age / max(0.1, self.span)))
        drift = _ease(min(1.0, self.age / (self.span if self.story is None else 6.0)))
        if self.mode == "ascend":
            drift = 1.0 - drift
        elif self.mode not in ("descend", "start"):
            drift = 0.5
        return int(spare * drift)

    def _picture(self, size) -> pygame.Surface:
        w, h = size
        layer = pygame.Surface(size)
        big = region_cover(self.zone_key, (int(w * OVERSCAN), int(h * OVERSCAN)))
        if big is None:
            layer.fill((12, 11, 10))
        else:
            x = (big.get_width() - w) // 2
            y = self._offset(big.get_height() - h)
            if self.mode == "fall":         # wind and tumbling
                x += int(math.sin(self.age * 31.0) * w * 0.004)
                y = max(0, min(big.get_height() - h,
                               y + int(math.sin(self.age * 43.0) * h * 0.006)))
            layer.blit(big, (-x, -y))
        for along, start, speed in self.streaks:
            sx = int(along * w)
            sy = int((1.3 - (start + self.age * speed * 2.4) % 1.6) * h)
            length = int(h * 0.16 * speed)
            pygame.draw.line(layer, (190, 200, 206), (sx, sy), (sx, sy + length),
                             1 if speed < 1.1 else 2)
        return layer

    def _shade(self, layer) -> None:
        """Darken the lower edge so the lettering is readable on any cover."""
        w, h = layer.get_size()
        band = pygame.Surface((1, 32), pygame.SRCALPHA)
        for y in range(32):
            band.set_at((0, y), (0, 0, 0, int(205 * (y / 31.0) ** 1.4)))
        layer.blit(pygame.transform.smoothscale(band, (w, h // 3)), (0, h - h // 3))

    def _lettering(self, layer) -> None:
        w, h = layer.get_size()
        k = h / 720.0
        T.text(layer, self.zone_name, (int(44 * k), int(h - 104 * k)), int(40 * k),
               T.GOLD_BRIGHT, bold=True, title=True)
        T.text(layer, f"{self.floor}. szint", (int(46 * k), int(h - 52 * k)),
               int(22 * k), T.PARCHMENT)
        dots = "." * (1 + int(self.age * 4) % 3) if self.mode != "fall" else ""
        label = LABELS.get(self.mode, "")
        T.text(layer, label + dots, (int(w - 60 * k) - T.text_width(label + "...",
               int(24 * k)), int(h - 54 * k)), int(24 * k),
               (240, 170, 130) if self.mode == "fall" else T.PARCHMENT)

    def _story_panel(self, layer, mouse) -> None:
        w, h = layer.get_size()
        k = h / 720.0
        font = T.get_font(int(21 * k))
        width = int(620 * k)
        lines = []
        for paragraph in self.story.split("\n\n"):
            lines += T.wrap_text(paragraph, font, width - int(64 * k)) + [""]
        step = int(27 * k)
        box = pygame.Rect(0, 0, width, step * (len(lines) - 1) + int(134 * k))
        box.center = (w // 2, int(h * 0.42))
        glass = pygame.Surface(box.size, pygame.SRCALPHA)
        glass.fill((14, 12, 10, 214))
        layer.blit(glass, box)
        pygame.draw.rect(layer, T.GOLD_DIM, box, max(1, int(2 * k)))
        y = box.y + int(28 * k)
        for line in lines:
            T.text(layer, line, (box.x + int(32 * k), y), int(21 * k), T.PARCHMENT)
            y += step
        self.button = pygame.Rect(0, 0, int(190 * k), int(42 * k))
        self.button.midbottom = (box.centerx, box.bottom - int(20 * k))
        hot = mouse is not None and self.button.collidepoint(mouse)
        T.panel(layer, self.button, T.PANEL_LIGHT if hot else T.PANEL,
                T.GOLD_BRIGHT if hot else T.GOLD, 2, inner=False)
        T.text(layer, "Folytatás", (self.button.centerx, self.button.y + int(9 * k)),
               int(22 * k), T.GOLD_BRIGHT, align="center")

    def draw(self, canvas: pygame.Surface, mouse=None) -> None:
        """Cover ``canvas`` (which already shows the new floor)."""
        size = canvas.get_size()
        alpha = self._alpha()
        if self.phase == "in":
            self._draw_before(canvas, alpha)
        layer = self._picture(size)
        self._shade(layer)
        self._lettering(layer)
        if self.story is not None:
            self._story_panel(layer, mouse)
        if alpha < 1.0:
            layer.set_alpha(int(255 * alpha))
        canvas.blit(layer, (0, 0))

    def _draw_before(self, canvas, alpha: float) -> None:
        """The floor being left; during a fall it rushes towards the eye."""
        size = canvas.get_size()
        if self.before is None:
            canvas.fill((0, 0, 0))
            return
        image = self.before
        if self.mode == "fall":
            zoom = 1.0 + 1.6 * alpha * alpha
            w, h = image.get_size()
            view = pygame.Rect(0, 0, max(2, int(w / zoom)), max(2, int(h / zoom)))
            view.center = (w // 2, int(h * 0.42 + (h * 0.08) * alpha))
            image = image.subsurface(view.clamp(image.get_rect()))
        if image.get_size() != size:
            image = pygame.transform.scale(image, size)
        canvas.blit(image, (0, 0))
