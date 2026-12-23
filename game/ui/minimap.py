"""Minimap of explored tiles, stairs, boss and nearby creatures.

The minimap is also an input surface: :meth:`tile_at` maps a click to a map
tile so the game can move the hero to an explored, physically walkable point.
Stairs are drawn with distinct up/down markers, but only once their tile has
actually been explored; Mind Vision deliberately reveals them through the fog
for its duration.
"""

from __future__ import annotations

import math

import pygame

from game.config import TILE
from game.core.world import DOOR, FLOOR, LAVA, PILLAR, SLUDGE, STAIRS, STATUE, WATER
from game.ui import theme as T

STAIRS_DOWN_COLOR = (242, 190, 86)
STAIRS_UP_COLOR = (140, 218, 240)


class Minimap:
    def __init__(self) -> None:
        self.rect = pygame.Rect(0, 0, 224, 156)
        self.cell = 0.0
        self.origin = (0.0, 0.0)
        self.map_size = (0, 0)
        # Explored-tile layer: rebuilt only when the map state changes.
        self._tile_layer: pygame.Surface | None = None
        self._tile_key = None

    # ------------------------------------------------------------------
    def tile_at(self, pos) -> tuple[int, int] | None:
        """Map a screen click on the minimap to a ``(tile_x, tile_y)`` cell."""
        if self.cell <= 0 or not self.rect.collidepoint(pos):
            return None
        tx = int((pos[0] - self.origin[0]) / self.cell)
        ty = int((pos[1] - self.origin[1]) / self.cell)
        if 0 <= tx < self.map_size[0] and 0 <= ty < self.map_size[1]:
            return tx, ty
        return None

    # ------------------------------------------------------------------
    def _stairs_marker(self, surface, level, pos, color, up: bool,
                       force: bool = False) -> None:
        tx, ty = int(pos[0] // TILE), int(pos[1] // TILE)
        if (tx, ty) not in level.explored and not force:
            return
        px = int(self.origin[0] + (pos[0] / TILE) * self.cell)
        py = int(self.origin[1] + (pos[1] / TILE) * self.cell)
        pygame.draw.circle(surface, (10, 9, 8), (px, py), 6)
        pygame.draw.circle(surface, color, (px, py), 6, 1)
        if up:
            pygame.draw.polygon(surface, color,
                                [(px, py - 4), (px - 4, py + 2), (px + 4, py + 2)])
            pygame.draw.line(surface, color, (px, py + 1), (px, py + 4), 1)
        else:
            pygame.draw.polygon(surface, color,
                                [(px, py + 4), (px - 4, py - 2), (px + 4, py - 2)])
            pygame.draw.line(surface, color, (px, py - 1), (px, py - 4), 1)

    # ------------------------------------------------------------------
    def draw(self, surface, level, player, top_right=(12, 12), marker=None) -> None:
        self.rect = pygame.Rect(top_right[0] - self.rect.width, top_right[1],
                                self.rect.width, self.rect.height)
        T.panel(surface, self.rect, (20, 18, 16), T.GOLD_DIM, 2)
        inner = self.rect.inflate(-12, -12)
        self.cell = min(inner.width / level.w, inner.height / level.h)
        self.origin = (inner.x + (inner.width - level.w * self.cell) / 2,
                       inner.y + (inner.height - level.h * self.cell) / 2)
        self.map_size = (level.w, level.h)
        cell = self.cell
        offset_x, offset_y = self.origin

        # The explored-tile layer changes only when a tile or a door does, so
        # it is rasterised once to its own surface and blitted afterwards.
        key = (id(level), level.w, level.h, len(level.explored),
               tuple(sorted(getattr(level, "opened_doors", ()))))
        layer = self._tile_layer
        if key != self._tile_key or layer is None or layer.get_size() != inner.size:
            layer = pygame.Surface(inner.size)
            layer.fill((10, 10, 9))
            for (tx, ty) in level.explored:
                tile = level.tile(tx, ty)
                if tile == FLOOR or tile == STAIRS:
                    color = (74, 68, 54)
                elif tile == DOOR:
                    color = (74, 68, 54) if (tx, ty) in getattr(level, "opened_doors", set()) \
                        else (120, 86, 46)
                elif tile == WATER:
                    color = (40, 76, 82)
                elif tile == LAVA:
                    color = (140, 56, 30)
                elif tile == SLUDGE:
                    color = (112, 116, 52)
                elif tile == PILLAR:
                    color = (96, 90, 76)
                elif tile == STATUE:
                    color = (126, 116, 98)
                else:
                    color = (38, 34, 28)
                rect = (offset_x + tx * cell - inner.x,
                        offset_y + ty * cell - inner.y,
                        max(1, cell), max(1, cell))
                pygame.draw.rect(layer, color, rect)
            self._tile_layer = layer
            self._tile_key = key
        surface.blit(layer, inner.topleft)

        mind_vision = player.statuses.has("mind_vision")
        boss = level.boss
        if boss is not None and getattr(boss, "alive", False) \
                and (mind_vision or (int(boss.x // 32), int(boss.y // 32)) in level.visible):
            bx = offset_x + (boss.x / 32) * cell
            by = offset_y + (boss.y / 32) * cell
            pygame.draw.circle(surface, (220, 80, 220), (int(bx), int(by)), 4)
            pygame.draw.circle(surface, (255, 200, 255), (int(bx), int(by)), 4, 1)
        for entity in level.entities:
            if entity is player or not entity.alive:
                continue
            # Only creatures currently in line of sight: remembered positions
            # would leak enemy rings through the fog of war.  Mind Vision is
            # the deliberate exception: for its duration every living enemy
            # pulses on the map, even behind a wall.  A newly respawned enemy
            # therefore stays off the explored minimap until the hero sees it
            # (or casts Mind Vision).
            seen = (int(entity.x // 32), int(entity.y // 32)) in level.visible
            if not seen and not mind_vision:
                continue
            if not mind_vision \
                    and math.hypot(entity.x - player.x, entity.y - player.y) > 14 * 32:
                continue
            ex = offset_x + (entity.x / 32) * cell
            ey = offset_y + (entity.y / 32) * cell
            if mind_vision and not seen:
                pygame.draw.circle(surface, (118, 216, 214),
                                   (int(ex), int(ey)), 2)
            else:
                pygame.draw.circle(surface, (200, 70, 60), (int(ex), int(ey)), 2)

        # DM-300's four blue corner crystals: the active (vulnerable) one is
        # a bright cyan diamond, the shielded ones stay dim blue.
        crystals = (getattr(boss, "crystals", ()) if boss is not None
                    else tuple(getattr(level, "crystals", ()) or ()))
        for index, crystal in enumerate(crystals):
            if not crystal.alive:
                continue
            cx_t, cy_t = int(crystal.x // 32), int(crystal.y // 32)
            if (cx_t, cy_t) not in level.explored:
                continue
            cx = offset_x + (crystal.x / 32) * cell
            cy = offset_y + (crystal.y / 32) * cell
            active = not getattr(crystal, "shielded", True)
            color = (150, 244, 255) if active else (84, 122, 156)
            size = 5 if active else 3
            pygame.draw.polygon(surface, color,
                                [(int(cx), int(cy) - size),
                                 (int(cx) + size, int(cy)),
                                 (int(cx), int(cy) + size),
                                 (int(cx) - size, int(cy))])
            if active:
                pygame.draw.polygon(surface, (236, 254, 255),
                                    [(int(cx), int(cy) - size),
                                     (int(cx) + size, int(cy)),
                                     (int(cx), int(cy) + size),
                                     (int(cx) - size, int(cy))], 1)

        # Stairs: gold arrow down = descent, teal arrow up = ascent.  Both are
        # hidden until the tile has been explored.  The descent stays hidden
        # while the floor's boss is alive.
        if not level.boss_alive():
            self._stairs_marker(surface, level, level.stairs, STAIRS_DOWN_COLOR,
                                up=False, force=mind_vision)
        self._stairs_marker(surface, level, level.stairs_up, STAIRS_UP_COLOR,
                            up=True, force=mind_vision)

        # Green cross: the click-to-walk destination, shared with the world
        # marker, so the minimap never looks like a teleport.
        if marker is not None:
            mx = int(offset_x + (marker[0] / 32) * cell)
            my = int(offset_y + (marker[1] / 32) * cell)
            bright = (126, 255, 146)
            dark = (24, 150, 58)
            pygame.draw.line(surface, dark, (mx - 6, my), (mx + 6, my), 4)
            pygame.draw.line(surface, dark, (mx, my - 6), (mx, my + 6), 4)
            pygame.draw.line(surface, bright, (mx - 5, my), (mx + 5, my), 2)
            pygame.draw.line(surface, bright, (mx, my - 5), (mx, my + 5), 2)

        px = offset_x + (player.x / 32) * cell
        py = offset_y + (player.y / 32) * cell
        pygame.draw.circle(surface, (240, 240, 220), (int(px), int(py)), 3)
        pygame.draw.circle(surface, (20, 20, 20), (int(px), int(py)), 3, 1)

        T.text(surface, f"{level.floor}. szint", (self.rect.centerx, self.rect.y + 4),
               size=13, color=T.GOLD, bold=True, align="center")
        T.text(surface, "▼ le · ▲ fel", (self.rect.right - 6, self.rect.y + 5),
               size=10, color=(176, 164, 132), align="right")
