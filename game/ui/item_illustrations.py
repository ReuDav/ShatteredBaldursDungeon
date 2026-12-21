"""Item illustration loading for the fullscreen examiner overlay.

Illustrations live in their own folder: ``assets/ui/item_illustrations/``.
A file is named after the item's base key (``horned_helmet.png``,
``sword.png`` ...).  When a file is missing, the examiner shows a clear
procedural fallback card instead of an empty hole, so a new item never
breaks the view.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pygame

from game.data.items import split_upgrade

ILLUSTRATION_FOLDER = ("assets", "ui", "item_illustrations")
_IMAGE_CACHE: dict[tuple[str, int, int], pygame.Surface] = {}
_FALLBACK_CACHE: dict[tuple[str, int, int], pygame.Surface] = {}


def illustration_dir() -> Path:
    """Folder that holds the painted item illustrations."""
    if getattr(sys, "frozen", False):
        bundle = getattr(sys, "_MEIPASS", None)
        base = Path(bundle) if bundle else Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent.parent.parent
    return base.joinpath(*ILLUSTRATION_FOLDER)


def illustration_path(key: str) -> Path:
    base = split_upgrade(key or "")[0]
    safe = "".join(ch for ch in base if ch.isalnum() or ch in "_-")
    if safe == "whip":
        from game import whip_settings
        return illustration_dir() / f"{whip_settings.whip_illustration_name()}.png"
    return illustration_dir() / f"{safe}.png"


def _fit(image: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    iw, ih = image.get_size()
    if iw <= 0 or ih <= 0:
        return image
    scale = min(size[0] / iw, size[1] / ih)
    target = (max(1, int(iw * scale)), max(1, int(ih * scale)))
    return pygame.transform.smoothscale(image, target)


def load_illustration(key: str, size: tuple[int, int]) -> pygame.Surface | None:
    """Painted illustration for ``key`` fitted into ``size``, or ``None``."""
    path = illustration_path(key)
    cache_key = (str(path), int(size[0]), int(size[1]))
    cached = _IMAGE_CACHE.get(cache_key)
    if cached is not None:
        return cached
    if not path.is_file():
        return None
    try:
        image = pygame.image.load(str(path)).convert_alpha()
    except (pygame.error, FileNotFoundError):
        return None
    fitted = _fit(image, size)
    _IMAGE_CACHE[cache_key] = fitted
    return fitted


def fallback_illustration(name: str, size: tuple[int, int]) -> pygame.Surface:
    """Clear placeholder card when the illustration file is missing."""
    cache_key = (name, int(size[0]), int(size[1]))
    cached = _FALLBACK_CACHE.get(cache_key)
    if cached is not None:
        return cached
    w, h = max(16, int(size[0])), max(16, int(size[1]))
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    # A faded parchment card with a hand-drawn question mark and a caption.
    surface.fill((214, 194, 152, 235))
    pygame.draw.rect(surface, (128, 102, 66), (0, 0, w - 1, h - 1), 2)
    cx, cy = w // 2, h // 2 - 12
    radius = max(18, min(w, h) // 4)
    pygame.draw.circle(surface, (150, 122, 84), (cx, cy), radius, 3)
    pygame.draw.circle(surface, (150, 122, 84), (cx - radius // 3, cy - radius // 4), 3)
    pygame.draw.circle(surface, (150, 122, 84), (cx + radius // 3, cy - radius // 4), 3)
    pygame.draw.arc(surface, (150, 122, 84),
                    (cx - radius // 2, cy, radius, radius // 2), 0.3, 2.8, 3)
    try:
        font = pygame.font.Font(None, 20)
        caption = font.render("Illusztracio helyettesito", True, (86, 62, 38))
        surface.blit(caption, (max(4, (w - caption.get_width()) // 2), h - 28))
        label = font.render(name[:26], True, (70, 50, 30))
        surface.blit(label, (max(4, (w - label.get_width()) // 2), h - 48))
    except pygame.error:
        pass
    _FALLBACK_CACHE[cache_key] = surface
    return surface
