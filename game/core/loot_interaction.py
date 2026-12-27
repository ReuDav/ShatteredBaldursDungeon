"""Unified hover + click interaction layer for every lootable Dojo object.

``LootInteractable`` wraps any loot source (the shopkeeper NPC, chests,
barrels, urns, crates and ground loot) with the same projected hitbox,
reach check, availability test and thin light-blue hover outline.
``LootInteractionController`` owns the shared hover/click selection so every
lootable element uses exactly the same behaviour.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Protocol, runtime_checkable

import pygame

from game.config import TILE

#: Thin BG1-style light-blue hover contour (no neon pulse, no thick glow).
LOOT_OUTLINE_COLOR = (146, 222, 255)
LOOT_OUTLINE_WIDTH = 2
LOOT_OUTLINE_RADIUS = 5


@runtime_checkable
class ILootable(Protocol):
    """Common interface for a single lootable world object."""

    def loot_available(self) -> bool:  # pragma: no cover - protocol
        ...

    def loot_once(self, game, interactable=None):  # pragma: no cover
        ...


def _projected_rect(camera, x: float, y: float,
                    half_w: float, half_d: float,
                    z_low: float, z_high: float) -> pygame.Rect | None:
    """Project a tile-space bounding box to a canvas rectangle."""
    world_x, world_y = x / TILE, y / TILE
    points: list[tuple[float, float]] = []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            for z in (z_low, z_high):
                point = camera.project((world_x + sx * half_w,
                                        world_y + sy * half_d, z))
                if point is not None:
                    points.append((float(point[0]), float(point[1])))
    if not points:
        return None
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    left, top = int(min(xs)), int(min(ys))
    right, bottom = int(max(xs)) + 1, int(max(ys)) + 1
    return pygame.Rect(left, top, max(1, right - left),
                       max(1, bottom - top))


@dataclass
class LootInteractable:
    """One hover/click lootable element with a shared screen hitbox."""

    kind: str
    target: object
    name: str
    x: float
    y: float
    half_w: float = 0.24
    half_d: float = 0.20
    z_low: float = 0.02
    z_high: float = 0.62
    reach: float = 1.9 * TILE
    hit_min: int = 28
    has_item_fn: Callable[[object], bool] = field(
        default=lambda _target: True, repr=False)
    loot_fn: Callable[[object, "LootInteractable"], object] = field(
        default=lambda _game, _target: None, repr=False)
    key: str = ""

    # -- availability ---------------------------------------------------
    def is_available(self) -> bool:
        try:
            return bool(self.has_item_fn(self.target))
        except Exception:
            return False

    def loot_available(self) -> bool:
        return self.is_available()

    def loot_once(self, game, interactable=None):
        if not self.is_available():
            return None
        return self.loot_fn(game, interactable or self)

    # -- shared hover hitbox + outline ---------------------------------
    def outline_rect(self, camera) -> pygame.Rect | None:
        """Projected model contour in canvas coordinates."""
        return _projected_rect(camera, self.x, self.y, self.half_w,
                               self.half_d, self.z_low, self.z_high)

    def screen_rect(self, camera) -> pygame.Rect | None:
        """Coordinated click/hover hitbox (padded to a minimum size)."""
        rect = self.outline_rect(camera)
        if rect is None:
            return None
        if rect.width < self.hit_min:
            grow = (self.hit_min - rect.width + 1) // 2
            rect = rect.inflate(grow * 2, 0)
        if rect.height < self.hit_min:
            grow = (self.hit_min - rect.height + 1) // 2
            rect = rect.inflate(0, grow * 2)
        return rect

    def contains_point(self, canvas_pos, camera) -> bool:
        rect = self.screen_rect(camera)
        return bool(rect is not None and rect.collidepoint(canvas_pos[0],
                                                           canvas_pos[1]))

    def draw_hover_outline(self, surface, camera) -> bool:
        """Draw only the thin light-blue contour; never pulses or glows."""
        if not self.is_available():
            return False
        rect = self.outline_rect(camera)
        if rect is None:
            return False
        rect = rect.inflate(2, 2)
        try:
            pygame.draw.rect(surface, LOOT_OUTLINE_COLOR, rect,
                             LOOT_OUTLINE_WIDTH,
                             border_radius=LOOT_OUTLINE_RADIUS)
        except (TypeError, ValueError):
            pygame.draw.rect(surface, LOOT_OUTLINE_COLOR, rect,
                             LOOT_OUTLINE_WIDTH)
        return True


class LootInteractionController:
    """Shared hover + click controller for all Dojo lootables."""

    def __init__(self) -> None:
        self.targets: list[LootInteractable] = []
        self.hovered: LootInteractable | None = None

    def set_targets(self, targets) -> None:
        self.targets = list(targets)

    def target_at(self, canvas_pos, camera,
                  available_only: bool = False) -> LootInteractable | None:
        """Smallest projected hitbox under the cursor, then nearest centre."""
        px, py = float(canvas_pos[0]), float(canvas_pos[1])
        candidates = []
        for target in self.targets:
            if available_only and not target.is_available():
                continue
            rect = target.screen_rect(camera)
            if rect is None or not rect.collidepoint(px, py):
                continue
            centre_x = rect.x + rect.width * 0.5
            centre_y = rect.y + rect.height * 0.5
            candidates.append((rect.width * rect.height,
                               (px - centre_x) ** 2 + (py - centre_y) ** 2,
                               target))
        if not candidates:
            return None
        # Nearest projected hitbox centre wins first (adjacent small props
        # overlap at small zoom); smaller area breaks ties against big frames.
        candidates.sort(key=lambda entry: (entry[1], entry[0]))
        return candidates[0][2]

    def refresh_hover(self, canvas_pos, camera,
                      enabled: bool = True) -> LootInteractable | None:
        """Select the hovered lootable; empty elements never stay hovered."""
        if not enabled:
            self.hovered = None
            return None
        target = self.target_at(canvas_pos, camera, available_only=False)
        if target is None or not target.is_available():
            self.hovered = None
        else:
            self.hovered = target
        return self.hovered

    def draw_hover(self, surface, camera) -> bool:
        if self.hovered is None or not self.hovered.is_available():
            return False
        return self.hovered.draw_hover_outline(surface, camera)
