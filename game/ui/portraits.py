"""Generated class portrait loading with a procedural fallback.

The four painted portraits live in ``assets/portraits/<class>.jpg``.  If a file
is missing the caller draws its procedural portrait instead, so the game still
runs from a bare checkout.
"""

from __future__ import annotations

from pathlib import Path

import pygame

PORTRAIT_DIR = Path(__file__).resolve().parents[2] / "assets" / "portraits"
_PORTRAIT_CACHE: dict[tuple[str, int, str], pygame.Surface] = {}


def _portrait_key(hero_class: str) -> str:
    """Subclasses (Gladiator / Kensai) keep their parent Warrior portrait."""
    from game.data.classes import SUBCLASSES
    entry = SUBCLASSES.get(hero_class or "")
    if entry is not None and entry.parent:
        return entry.parent
    return hero_class


def portrait_path(hero_class: str) -> Path:
    return PORTRAIT_DIR / f"{_portrait_key(hero_class)}.jpg"


def has_portrait(hero_class: str) -> bool:
    return portrait_path(hero_class).exists()


def cover_surface(image: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """Scale an image to cover a rect, centre-cropping the overflow."""
    target_w, target_h = max(1, size[0]), max(1, size[1])
    source_w, source_h = image.get_size()
    scale = max(target_w / source_w, target_h / source_h)
    width = max(1, int(source_w * scale))
    height = max(1, int(source_h * scale))
    scaled = pygame.transform.smoothscale(image, (width, height))
    out = pygame.Surface((target_w, target_h))
    out.blit(scaled, ((target_w - width) // 2, (target_h - height) // 2))
    return out


def fit_surface(image: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """Letterbox an image inside a rect, showing the full portrait."""
    target_w, target_h = max(1, size[0]), max(1, size[1])
    source_w, source_h = image.get_size()
    scale = min(target_w / source_w, target_h / source_h)
    width = max(1, int(source_w * scale))
    height = max(1, int(source_h * scale))
    scaled = pygame.transform.smoothscale(image, (width, height))
    out = pygame.Surface((target_w, target_h))
    out.fill((16, 14, 12))
    out.blit(scaled, ((target_w - width) // 2, (target_h - height) // 2))
    return out


def class_portrait(hero_class: str, size: tuple[int, int],
                   mode: str = "cover") -> pygame.Surface | None:
    """Return a cached portrait surface or None."""
    key = (hero_class, int(size[0]), int(size[1]), mode)
    cached = _PORTRAIT_CACHE.get(key)
    if cached is not None:
        return cached
    path = portrait_path(hero_class)
    if not path.exists():
        return None
    try:
        image = pygame.image.load(str(path)).convert()
    except (pygame.error, OSError):
        return None
    surface = cover_surface(image, size) if mode == "cover" else fit_surface(image, size)
    _PORTRAIT_CACHE[key] = surface
    return surface


def class_badge(hero_class: str, size: tuple[int, int]) -> pygame.Surface:
    """Small painted-class emblem used when no portrait file is present."""
    width, height = max(1, int(size[0])), max(1, int(size[1]))
    key = ("badge", hero_class, width, height)
    cached = _PORTRAIT_CACHE.get(key)
    if cached is not None:
        return cached
    from game.data.classes import hero_class as lookup

    cls = lookup(hero_class)
    surface = pygame.Surface((width, height))
    surface.fill(tuple(max(0, c // 3) for c in cls.accent))
    for index in range(8):
        band = pygame.Rect(0, height * index // 8, width, height // 8 + 1)
        tint = tuple(max(0, min(255, c + index * 3)) for c in cls.portrait)
        pygame.draw.rect(surface, tint, band)
    radius = max(8, int(min(width, height) * 0.30))
    pygame.draw.circle(surface, cls.accent, (width // 2, height // 2 + 4), radius)
    pygame.draw.circle(surface, cls.color, (width // 2, height // 2 + 4), radius, 2)
    try:
        font = pygame.font.Font(None, max(16, int(radius * 1.35)))
        glyph = font.render(cls.name[:1], True, cls.color)
        surface.blit(glyph, (width // 2 - glyph.get_width() // 2,
                             height // 2 + 4 - glyph.get_height() // 2))
    except (pygame.error, AttributeError):  # pragma: no cover - font fallback
        pass
    _PORTRAIT_CACHE[key] = surface
    return surface


def portrait_or_badge(hero_class: str, size: tuple[int, int],
                      mode: str = "contain") -> pygame.Surface:
    """Always return a portrait-sized surface: photo if present, else emblem."""
    image = class_portrait(hero_class, size, mode=mode)
    if image is not None:
        return image
    return fit_surface(class_badge(hero_class, size), size)
