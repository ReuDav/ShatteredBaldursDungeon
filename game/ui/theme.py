"""Baldur's Gate 1 inspired theme: deep shadows, stone, antique gold."""

from __future__ import annotations

import sys
from pathlib import Path

import pygame

from game.config import FONT_CANDIDATES
from game.paths import project_root

# --- palette -----------------------------------------------------------------
BLACK = (8, 7, 6)
INK = (18, 16, 14)
PANEL = (31, 27, 22)
PANEL_LIGHT = (45, 39, 31)
PANEL_DARK = (21, 18, 15)
STONE = (74, 68, 57)
GOLD = (196, 158, 82)
GOLD_DIM = (128, 100, 54)
GOLD_BRIGHT = (232, 200, 128)
COPPER = (150, 92, 46)
PARCHMENT = (214, 200, 170)
PARCHMENT_DIM = (160, 148, 122)
BLOOD = (154, 42, 36)
BLOOD_DARK = (88, 26, 24)
TEAL = (84, 158, 156)
ARCANE = (150, 110, 200)
GREEN = (116, 170, 96)
HP_GREEN = (96, 156, 72)
HP_RED = (164, 44, 38)
# Invulnerable boss HP fill (Dwarf King's throne shield, DM-300 supercharge).
INVULN_GREY = (132, 130, 136)
BLUE = (84, 122, 176)
SHADOW = (0, 0, 0)

_font_cache: dict[tuple[int, bool], pygame.font.Font] = {}
_title_cache: dict[int, pygame.font.Font] = {}
# Rendered text is cached: the HUD prints the same labels every frame and
# re-rasterising them was a measurable slice of the frame budget.
_text_cache: dict[tuple, pygame.Surface] = {}
_shade_cache: dict[tuple, pygame.Surface] = {}
_stone_cache: dict[tuple[tuple[int, int], tuple[int, int, int]], pygame.Surface] = {}
_width_cache: dict[tuple[str, int, bool], int] = {}
_wrap_cache: dict[tuple[int, str, int], list[str]] = {}


# Two faces, both under the SIL Open Font License (texts in assets/fonts):
#   * headings: Uncial Antiqua, in the manner of the Baldur's Gate box title;
#   * everything else: Jersey, a pixel face in the manner of Shattered Pixel
#     Dungeon.  It comes in three drawings with 10, 15 and 20 pixel tall
#     capitals, so each size uses the drawing closest to its own pixel grid.
FONT_DIR = project_root() / "assets" / "fonts"
if getattr(sys, "frozen", False):
    FONT_DIR = Path(getattr(sys, "_MEIPASS", project_root())) / "assets" / "fonts"
_TITLE_FILE = "UncialAntiqua-Regular.ttf"
_TITLE_FROM = 20
_NOT_IN_TITLE = frozenset("\u2190\u2191\u2192\u2193\u25b2\u25bc\u2715\u2736\u2713\u2212")


def _pixel_face(size: int) -> tuple[str, int]:
    """Font file and size whose letters are as big as ``size`` used to be."""
    if size <= 17:
        # 19 is where one drawn pixel is one screen pixel.
        return "Jersey10-SBD.ttf", 19 if 14 <= size <= 15 else round(size * 1.35)
    if size <= 23:
        return "Jersey15-SBD.ttf", 27 if 19 <= size <= 21 else round(size * 1.31)
    return "Jersey20-SBD.ttf", 34 if 24 <= size <= 27 else round(size * 1.25)


def _system_font(size: int, bold: bool) -> pygame.font.Font:
    path = None
    for name in FONT_CANDIDATES:
        try:
            path = pygame.font.match_font(name, bold=bold)
        except Exception:
            path = None
        if path:
            break
    try:
        return pygame.font.Font(path, size)
    except Exception:
        return pygame.font.Font(None, size)


def get_font(size: int, bold: bool = False) -> pygame.font.Font:
    """The pixel face at the visual size of a ``size`` px book face.

    ``bold`` is kept for the callers; the pixel face has a single weight.
    """
    key = (int(size), bool(bold))
    cached = _font_cache.get(key)
    if cached is not None:
        return cached
    name, pixels = _pixel_face(int(size))
    try:
        font = pygame.font.Font(str(FONT_DIR / name), pixels)
    except Exception:                   # missing file: any system face will do
        font = _system_font(int(size), bool(bold))
    _font_cache[key] = font
    return font


def get_title_font(size: int) -> pygame.font.Font:
    """The uncial heading face."""
    cached = _title_cache.get(int(size))
    if cached is not None:
        return cached
    try:
        font = pygame.font.Font(str(FONT_DIR / _TITLE_FILE), int(size))
    except Exception:
        font = _system_font(int(size), True)
    _title_cache[int(size)] = font
    return font


def _face(message: str, size: int, bold: bool,
          title: bool | None = None) -> pygame.font.Font:
    """Heading face for large bold wording, pixel face for the rest."""
    if title is None:
        title = bold and size >= _TITLE_FROM and any(
            letter.isalpha() for letter in message)
    if title and _NOT_IN_TITLE.isdisjoint(message):
        return get_title_font(size)
    return get_font(size, bold)


def text(surface, message: str, pos, size: int = 16, color=PARCHMENT,
         bold: bool = False, align: str = "left", shadow: bool = True,
         title: bool | None = None) -> pygame.Rect:
    message = str(message)
    font = _face(message, int(size), bool(bold), title)
    key = (message, id(font), tuple(color))
    image = _text_cache.get(key)
    if image is None:
        image = font.render(message, True, color)
        if len(_text_cache) > 4000:
            _text_cache.clear()
        _text_cache[key] = image
    rect = image.get_rect()
    if align == "center":
        rect.midtop = pos
    elif align == "right":
        rect.topright = pos
    elif align == "midleft":
        rect.midleft = pos
    else:
        rect.topleft = pos
    if align != "midleft":
        # Layouts were measured with a book face whose baseline lies at 0.917
        # of the size: keep every line of text sitting on that baseline.
        rect.y -= font.get_ascent() - round(size * 0.917)
    if shadow:
        shade_key = (message, id(font))
        shade = _shade_cache.get(shade_key)
        if shade is None:
            shade = font.render(message, True, (0, 0, 0))
            if len(_shade_cache) > 4000:
                _shade_cache.clear()
            _shade_cache[shade_key] = shade
        surface.blit(shade, (rect.x + 1, rect.y + 2))
    surface.blit(image, rect)
    return rect


# The command tab asks for a real monospace face.  Consolas is the first
# choice (it ships with Windows); the list also covers Linux and macOS.
MONO_CANDIDATES = ("consolas", "cascadiamono", "couriernew", "courier",
                   "dejavusansmono", "liberationmono", "menlo")
_mono_cache: dict[tuple[int, bool], pygame.font.Font] = {}


def get_mono_font(size: int = 15, bold: bool = False) -> pygame.font.Font:
    key = (int(size), bool(bold))
    cached = _mono_cache.get(key)
    if cached is not None:
        return cached
    path = None
    for name in MONO_CANDIDATES:
        try:
            path = pygame.font.match_font(name, bold=bold)
        except Exception:
            path = None
        if path:
            break
    try:
        font = pygame.font.Font(path, size) if path else pygame.font.Font(None, size)
    except Exception:
        font = pygame.font.Font(None, size)
    _mono_cache[key] = font
    return font


def text_width(message: str, size: int = 16, bold: bool = False) -> int:
    """Cached ``font.size()[0]``: the HUD measures the same labels every frame."""
    message = str(message)
    key = (message, int(size), bool(bold))
    width = _width_cache.get(key)
    if width is None:
        width = _face(message, int(size), bool(bold)).size(message)[0]
        if len(_width_cache) > 4000:
            _width_cache.clear()
        _width_cache[key] = width
    return width


def wrap_text(message: str, font: pygame.font.Font, width: int) -> list[str]:
    message = str(message)
    key = (id(font), message, int(width))
    cached = _wrap_cache.get(key)
    if cached is not None:
        return cached
    words = message.split(" ")
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if font.size(candidate)[0] <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    if len(_wrap_cache) > 4000:
        _wrap_cache.clear()
    _wrap_cache[key] = lines
    return lines


def panel(surface, rect, fill=PANEL, border=GOLD_DIM, width: int = 2,
          inner: bool = True, alpha: int = 255) -> None:
    rect = pygame.Rect(rect)
    if alpha < 255:
        overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
        overlay.fill((*fill, alpha))
        surface.blit(overlay, rect.topleft)
    else:
        pygame.draw.rect(surface, fill, rect)
        pygame.draw.rect(surface, PANEL_DARK, rect.inflate(-6, -6), 1)
    pygame.draw.rect(surface, border, rect, width)
    if inner:
        pygame.draw.rect(surface, PANEL_DARK, rect.inflate(-4, -4), 1)
    # corner studs
    for corner in (rect.topleft, rect.topright, rect.bottomleft, rect.bottomright):
        pygame.draw.rect(surface, border, (corner[0] - 2, corner[1] - 2, 5, 5))


def hp_bar(surface, rect, ratio: float, color=HP_GREEN, back=(44, 24, 22)) -> None:
    rect = pygame.Rect(rect)
    pygame.draw.rect(surface, back, rect)
    fill = max(0, min(rect.width, int(rect.width * ratio)))
    if fill:
        pygame.draw.rect(surface, color, (rect.x, rect.y, fill, rect.height))
        pygame.draw.rect(surface, tuple(min(255, c + 28) for c in color),
                         (rect.x, rect.y, fill, 2))
    pygame.draw.rect(surface, GOLD_DIM, rect, 1)


def bar(surface, rect, ratio: float, color=BLUE) -> None:
    rect = pygame.Rect(rect)
    pygame.draw.rect(surface, PANEL_DARK, rect)
    fill = max(0, min(rect.width, int(rect.width * ratio)))
    if fill:
        pygame.draw.rect(surface, color, (rect.x, rect.y, fill, rect.height))
    pygame.draw.rect(surface, GOLD_DIM, rect, 1)


def cooldown_wedge(surface, rect: pygame.Rect, ratio: float, color=(0, 0, 0, 165)) -> None:
    """Darken the still-cooling part of a square slot."""
    if ratio <= 0:
        return
    overlay = pygame.Surface(rect.size, pygame.SRCALPHA)
    height = int(rect.height * ratio)
    overlay.fill(color, (0, 0, rect.width, height))
    surface.blit(overlay, rect.topleft)


def stone_background(surface, rect, base=PANEL) -> None:
    rect = pygame.Rect(rect)
    key = (rect.size, tuple(base))
    cached = _stone_cache.get(key)
    if cached is None:
        cached = pygame.Surface(rect.size)
        cached.fill(base)
        # subtle stone block pattern
        block = 32
        for y in range(0, rect.height, block):
            offset = (block // 2) if (y // block) % 2 else 0
            for x in range(-block + offset, rect.width, block):
                cell = pygame.Rect(x, y, block - 1, block - 1)
                if cell.right < 0 or cell.x > rect.width:
                    continue
                shade = 3 if ((x // block + y // block) % 3 == 0) else -3
                pygame.draw.rect(cached,
                                 tuple(max(0, min(255, c + shade)) for c in base),
                                 cell, 1)
        _stone_cache[key] = cached
    surface.blit(cached, rect.topleft)


def clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def validate_layout(rects, bounds=None, allow_overlap: bool = False) -> dict:
    """Check control rectangles for clipping and accidental overlap.

    Returns ``{ok, clipped, overlaps, count, bounds}``; used by UI layout
    diagnostics and tests to assert zero clipped/overlapping controls.
    """
    if bounds is None:
        from game.config import LOGICAL_H, LOGICAL_W
        bounds = pygame.Rect(0, 0, LOGICAL_W, LOGICAL_H)
    else:
        bounds = pygame.Rect(bounds)
    items = [pygame.Rect(rect) for rect in rects]
    clipped = [index for index, rect in enumerate(items)
               if not bounds.contains(rect)]
    overlaps: list[tuple[int, int]] = []
    if not allow_overlap:
        for i in range(len(items)):
            a = items[i]
            for j in range(i + 1, len(items)):
                if a.colliderect(items[j]):
                    overlaps.append((i, j))
    return {"ok": not clipped and not overlaps, "clipped": clipped,
            "overlaps": overlaps, "count": len(items),
            "bounds": tuple(bounds)}


def draw_scrollbar(surface, track, offset: int, content: int, view: int) -> None:
    """Slim scroll indicator for a clipped scroll container."""
    track = pygame.Rect(track)
    pygame.draw.rect(surface, (24, 21, 17), track)
    pygame.draw.rect(surface, GOLD_DIM, track, 1)
    if content <= view or view <= 0:
        return
    ratio = max(0.1, view / float(content))
    thumb_h = max(18, int(track.height * ratio))
    span = max(1, track.height - thumb_h)
    max_scroll = max(1, content - view)
    thumb_y = track.y + int(span * clamp01(offset / max_scroll))
    pygame.draw.rect(surface, GOLD_DIM, (track.x + 2, thumb_y,
                                         track.width - 4, thumb_h))
    pygame.draw.rect(surface, GOLD_BRIGHT, (track.x + 3, thumb_y + 1,
                                            max(1, track.width - 6), thumb_h - 2), 1)


def roman(number: int) -> str:
    values = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
    out = ""
    for value, numeral in values:
        while number >= value:
            out += numeral
            number -= value
    return out
