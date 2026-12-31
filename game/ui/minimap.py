"""Minimap of explored tiles, stairs, boss, loot and nearby creatures.

The minimap is also an input surface: :meth:`tile_at` maps a click to a map
tile so the game can move the hero to an explored, physically walkable point.
Stairs are drawn with distinct up/down markers, but only once their tile has
actually been explored; Mind Vision deliberately reveals them through the fog
for its duration.

Layout and controls
-------------------
* **Size:** anchored to the top-right viewport corner.  The bottom-left corner
  is a resize grip; the bottom edge resizes height and the left edge resizes
  width.  ``cycle_size`` walks through the S / M / L / XL presets.
* **Zoom:** ``MIN_ZOOM`` .. ``MAX_ZOOM`` (1.0 = whole floor fits, 100%).  Mouse
  wheel over the map zooms; the ``-`` / ``+`` buttons (or keys) and the
  ``1:1`` reset button also work.
* **Pan:** drag with the left / middle / right mouse button inside the map.
  Dragging turns follow-lock off; the ``Köv`` button (or ``M``) re-centres on
  the hero and re-enables follow-lock.
* **Persistence:** :meth:`settings` returns the JSON-ready dict saved under
  ``settings.json`` -> ``"minimap"``:
  ``width``, ``height``, ``zoom``, ``pan_x``, ``pan_y`` (tile coordinates of
  the view centre), ``follow``.  :meth:`apply_settings` validates and clamps
  every value, so a stale or hand-edited setting can never push the map off
  the viewport.
"""

from __future__ import annotations

import math

import pygame

from game.config import TILE, VIEW_W, VIEW_H
from game.core.world import (
    CHASM, DOOR, FLOOR, LAVA, PILLAR, RUBBLE, SLUDGE, STAIRS, STATUE, WATER,
)
from game.ui import theme as T

STAIRS_DOWN_COLOR = (242, 190, 86)
STAIRS_UP_COLOR = (140, 218, 240)

DEFAULT_WIDTH = 320
DEFAULT_HEIGHT = 220
MIN_WIDTH = 200
MIN_HEIGHT = 140
MAX_WIDTH = 640
MAX_HEIGHT = 460
SIZE_PRESETS = ((220, 160), (320, 220), (420, 290), (520, 360))

MIN_ZOOM = 1.0
MAX_ZOOM = 4.0
ZOOM_STEP = 1.25

HEADER_H = 22
FOOTER_H = 22
PAD = 6
GRIP = 16


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _number(value, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(fallback)


class Minimap:
    def __init__(self) -> None:
        self.width = DEFAULT_WIDTH
        self.height = DEFAULT_HEIGHT
        self.rect = pygame.Rect(0, 0, self.width, self.height)
        self.view_rect = pygame.Rect(0, 0, self.width - 2 * PAD,
                                     self.height - HEADER_H - FOOTER_H)
        self.cell = 0.0
        self.origin = (0.0, 0.0)
        self.map_size = (0, 0)
        self.zoom = 1.0
        self.follow = True
        self.pan = (0.0, 0.0)
        # Largest allowed size on the current viewport (updated by
        # clamp_to_viewport on load and on every resolution change).
        self.max_width = MAX_WIDTH
        self.max_height = MAX_HEIGHT
        # Pointer interaction: {"mode": "pan"|"resize", "button", "origin",
        # "last", "moved", "edge", "width0", "height0", "start"}.
        self.drag: dict | None = None
        self.buttons: dict[str, pygame.Rect] = {}
        # Explored-tile layer: rebuilt only when the map view state changes.
        self._tile_layer: pygame.Surface | None = None
        self._tile_key = None
        self._clip_backup = None

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------
    def settings(self) -> dict:
        """JSON-ready settings snapshot for ``settings.json``."""
        pan_x, pan_y = self.pan
        return {
            "width": int(self.width),
            "height": int(self.height),
            "zoom": round(float(self.zoom), 3),
            "pan_x": round(float(pan_x), 2),
            "pan_y": round(float(pan_y), 2),
            "follow": bool(self.follow),
        }

    def apply_settings(self, data, view_width: int = VIEW_W,
                       view_height: int = VIEW_H) -> None:
        """Load saved settings and clamp them to the current viewport."""
        data = data if isinstance(data, dict) else {}
        self.max_width, self.max_height = self._size_limits(view_width, view_height)
        width = int(round(_number(data.get("width", DEFAULT_WIDTH), DEFAULT_WIDTH)))
        height = int(round(_number(data.get("height", DEFAULT_HEIGHT), DEFAULT_HEIGHT)))
        self.width = int(_clamp(width, MIN_WIDTH, self.max_width))
        self.height = int(_clamp(height, MIN_HEIGHT, self.max_height))
        self.zoom = _clamp(_number(data.get("zoom", 1.0), 1.0), MIN_ZOOM, MAX_ZOOM)
        self.follow = bool(data.get("follow", True))
        pan_x = _number(data.get("pan_x", 0.0), 0.0)
        pan_y = _number(data.get("pan_y", 0.0), 0.0)
        if math.isfinite(pan_x) and math.isfinite(pan_y):
            self.pan = (_clamp(pan_x, -10000.0, 10000.0),
                        _clamp(pan_y, -10000.0, 10000.0))
        else:
            self.pan = (0.0, 0.0)
        self._sync_rect_size()

    @staticmethod
    def _size_limits(view_width: int, view_height: int) -> tuple[int, int]:
        avail_w = max(MIN_WIDTH, int(view_width) - 32)
        avail_h = max(MIN_HEIGHT, int(view_height) - 28)
        return min(MAX_WIDTH, avail_w), min(MAX_HEIGHT, avail_h)

    def clamp_to_viewport(self, view_width: int = VIEW_W,
                          view_height: int = VIEW_H) -> None:
        """Keep the panel inside the viewport after a resolution change."""
        self.max_width, self.max_height = self._size_limits(view_width, view_height)
        self.width = int(_clamp(self.width, MIN_WIDTH, self.max_width))
        self.height = int(_clamp(self.height, MIN_HEIGHT, self.max_height))
        self.zoom = _clamp(self.zoom, MIN_ZOOM, MAX_ZOOM)
        self._sync_rect_size()

    def _sync_rect_size(self) -> None:
        self.rect.size = (self.width, self.height)
        self._tile_key = None
        self._tile_layer = None

    # ------------------------------------------------------------------
    # Geometry helpers
    # ------------------------------------------------------------------
    def _clamp_pan(self, player=None) -> None:
        map_w, map_h = self.map_size
        if map_w <= 0 or map_h <= 0 or self.cell <= 0:
            return
        if self.follow and player is not None:
            self.pan = (player.x / TILE, player.y / TILE)
        cx, cy = self.pan
        view_w = self.view_rect.w / self.cell
        view_h = self.view_rect.h / self.cell
        if view_w >= map_w:
            cx = map_w / 2.0
        else:
            cx = _clamp(cx, view_w / 2.0, map_w - view_w / 2.0)
        if view_h >= map_h:
            cy = map_h / 2.0
        else:
            cy = _clamp(cy, view_h / 2.0, map_h - view_h / 2.0)
        self.pan = (cx, cy)

    # ------------------------------------------------------------------
    # Public zoom / pan / size controls
    # ------------------------------------------------------------------
    def zoom_by(self, steps: float, anchor=None, player=None) -> bool:
        """Zoom by ``steps`` wheel notches (positive = closer)."""
        new_zoom = _clamp(self.zoom * (ZOOM_STEP ** float(steps)),
                          MIN_ZOOM, MAX_ZOOM)
        if abs(new_zoom - self.zoom) < 1e-6:
            return False
        anchor_tile = None
        if (anchor is not None and not self.follow and self.cell > 0
                and self.view_rect.collidepoint(anchor)):
            anchor_tile = ((anchor[0] - self.origin[0]) / self.cell,
                           (anchor[1] - self.origin[1]) / self.cell)
        self.zoom = new_zoom
        if anchor_tile is not None:
            map_w, map_h = self.map_size
            if map_w > 0 and map_h > 0:
                fit = min(self.view_rect.w / map_w, self.view_rect.h / map_h)
                new_cell = fit * self.zoom
                self.follow = False
                self.pan = (
                    anchor_tile[0] - (anchor[0] - self.view_rect.centerx) / new_cell,
                    anchor_tile[1] - (anchor[1] - self.view_rect.centery) / new_cell,
                )
        if player is not None and self.follow:
            self.pan = (player.x / TILE, player.y / TILE)
        self._recompute_from_pan()
        return True

    def _recompute_from_pan(self) -> None:
        if self.cell <= 0 or not self.map_size[0]:
            return
        # Keep the same fit basis when only the zoom changed.
        map_w, map_h = self.map_size
        fit = min(self.view_rect.w / map_w, self.view_rect.h / map_h)
        self.cell = max(0.01, fit * self.zoom)
        self._clamp_pan()
        cx, cy = self.pan
        self.origin = (self.view_rect.centerx - cx * self.cell,
                       self.view_rect.centery - cy * self.cell)

    def reset_zoom(self, player=None) -> None:
        """Back to 100% (the whole floor fits the frame)."""
        self.zoom = MIN_ZOOM
        if player is not None and self.follow:
            self.pan = (player.x / TILE, player.y / TILE)
        self._recompute_from_pan()

    def toggle_follow(self, player=None) -> bool:
        """Toggle follow-lock; turning it on re-centres on the hero."""
        self.follow = not self.follow
        if self.follow and player is not None:
            self.pan = (player.x / TILE, player.y / TILE)
        self._clamp_pan(player)
        self._recompute_from_pan()
        return self.follow

    def cycle_size(self, view_width: int = VIEW_W,
                   view_height: int = VIEW_H) -> tuple[int, int]:
        """Step to the next larger size preset (wraps back to the smallest)."""
        self.clamp_to_viewport(view_width, view_height)
        presets = [(w, h) for w, h in SIZE_PRESETS
                   if w <= self.max_width and h <= self.max_height]
        if not presets:
            presets = [(self.max_width, self.max_height)]
        current = (self.width, self.height)
        if current in presets:
            index = (presets.index(current) + 1) % len(presets)
        else:
            bigger = [p for p in presets if p[0] * p[1] > current[0] * current[1]]
            index = presets.index(bigger[0]) if bigger else 0
        self.width, self.height = presets[index]
        self._sync_rect_size()
        return self.width, self.height

    def handle_wheel(self, pos, direction: float, player=None) -> bool:
        """Mouse wheel over the minimap zooms the minimap (not the camera)."""
        if direction == 0 or not self.rect.collidepoint(pos):
            return False
        steps = 1 if direction > 0 else -1
        return self.zoom_by(steps, anchor=pos, player=player)

    # ------------------------------------------------------------------
    # On-map buttons and pointer gestures
    # ------------------------------------------------------------------
    def hit_button(self, pos) -> str | None:
        for name, rect in self.buttons.items():
            if rect.collidepoint(pos):
                return name
        return None

    def hit_resize(self, pos) -> str | None:
        """Return "corner", "left" or "bottom" when ``pos`` grabs a handle."""
        if not self.rect.collidepoint(pos):
            return None
        left = pos[0] <= self.rect.x + GRIP and pos[1] >= self.rect.y + HEADER_H
        bottom = pos[1] >= self.rect.bottom - GRIP
        if left and bottom:
            return "corner"
        if left:
            return "left"
        if bottom:
            return "bottom"
        return None

    def begin_pointer(self, pos, button: int = 1):
        """Start a minimap gesture.

        Returns ``("button", action)`` for a button click, ``("pan", None)``
        or ``("resize", edge)`` for a drag, or ``None`` when the pointer is
        outside the panel.
        """
        if not self.rect.collidepoint(pos):
            return None
        if button == 1:
            action = self.hit_button(pos)
            if action is not None:
                return ("button", action)
        edge = self.hit_resize(pos)
        if edge is not None:
            self.drag = {
                "mode": "resize", "edge": edge, "button": button,
                "start": pos, "last": pos, "moved": False,
                "width0": self.width, "height0": self.height,
            }
            return ("resize", edge)
        if button not in (1, 2, 3):
            return None
        if not self.view_rect.collidepoint(pos):
            return None
        self.drag = {
            "mode": "pan", "edge": None, "button": button,
            "start": pos, "last": pos, "moved": False,
        }
        return ("pan", None)

    def pointer_motion(self, pos) -> bool:
        """Continue the active drag; returns True when the view changed."""
        drag = self.drag
        if drag is None:
            return False
        start_x, start_y = drag["start"]
        moved = drag["moved"] or math.hypot(pos[0] - start_x,
                                            pos[1] - start_y) > 3.0
        drag["moved"] = moved
        if drag["mode"] == "resize":
            dx = pos[0] - start_x
            dy = pos[1] - start_y
            width = drag["width0"]
            height = drag["height0"]
            if drag["edge"] in ("corner", "left"):
                width = drag["width0"] - dx
            if drag["edge"] in ("corner", "bottom"):
                height = drag["height0"] + dy
            new_w = int(_clamp(width, MIN_WIDTH, self.max_width))
            new_h = int(_clamp(height, MIN_HEIGHT, self.max_height))
            if (new_w, new_h) != (self.width, self.height):
                self.width, self.height = new_w, new_h
                self._sync_rect_size()
                drag["last"] = pos
                return True
            drag["last"] = pos
            return False
        # Pan: the map content follows the pointer, so the view centre moves
        # the opposite way.
        last_x, last_y = drag["last"]
        dx, dy = pos[0] - last_x, pos[1] - last_y
        drag["last"] = pos
        if not moved or self.cell <= 0:
            return False
        if self.follow:
            self.follow = False
        cx, cy = self.pan
        self.pan = (cx - dx / self.cell, cy - dy / self.cell)
        self._clamp_pan()
        self._recompute_from_pan()
        return dx != 0 or dy != 0

    def end_pointer(self, pos, button: int) -> dict:
        """Finish a drag started by :meth:`begin_pointer`."""
        drag = self.drag
        if drag is None or drag["button"] != button:
            return {"consumed": False, "click": False, "changed": False}
        self.drag = None
        was_click = drag["mode"] == "pan" and not drag["moved"] and button == 1
        changed = bool(drag["moved"])
        if changed and drag["mode"] == "resize":
            self._clamp_pan()
        return {"consumed": True, "click": was_click, "changed": changed}

    # ------------------------------------------------------------------
    # Tile picking
    # ------------------------------------------------------------------
    def tile_at(self, pos) -> tuple[int, int] | None:
        """Map a screen click on the minimap to a ``(tile_x, tile_y)`` cell."""
        if self.cell <= 0 or not self.view_rect.collidepoint(pos):
            return None
        tx = int((pos[0] - self.origin[0]) / self.cell)
        ty = int((pos[1] - self.origin[1]) / self.cell)
        if 0 <= tx < self.map_size[0] and 0 <= ty < self.map_size[1]:
            return tx, ty
        return None

    # ------------------------------------------------------------------
    # Drawing helpers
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

    def _tile_color(self, level, tx: int, ty: int) -> tuple[int, int, int]:
        tile = level.tile(tx, ty)
        if tile == FLOOR or tile == STAIRS:
            return (104, 96, 78)
        if tile == DOOR:
            return (104, 96, 78) if (tx, ty) in getattr(level, "opened_doors", set()) \
                else (176, 124, 62)
        if tile == WATER:
            return (48, 104, 122)
        if tile == LAVA:
            return (190, 76, 38)
        if tile == SLUDGE:
            return (122, 130, 58)
        if tile == CHASM:
            return (24, 22, 30)
        if tile == PILLAR:
            return (142, 134, 114)
        if tile == STATUE:
            return (166, 152, 126)
        if tile == RUBBLE:
            return (86, 78, 64)
        return (62, 57, 49)  # wall

    # ------------------------------------------------------------------
    def draw(self, surface, level, player, top_right=(12, 12), marker=None) -> None:
        self.map_size = (level.w, level.h)
        if self.follow and player is not None:
            self.pan = (player.x / TILE, player.y / TILE)
        self.rect = pygame.Rect(top_right[0] - self.width, top_right[1],
                                self.width, self.height)
        self.view_rect = pygame.Rect(
            self.rect.x + PAD, self.rect.y + HEADER_H,
            max(1, self.width - 2 * PAD),
            max(1, self.height - HEADER_H - FOOTER_H))
        fit = min(self.view_rect.w / level.w, self.view_rect.h / level.h)
        self.cell = max(0.01, fit * self.zoom)
        self._clamp_pan()
        cx, cy = self.pan
        self.origin = (self.view_rect.centerx - cx * self.cell,
                       self.view_rect.centery - cy * self.cell)
        inner = self.view_rect

        T.panel(surface, self.rect, (20, 18, 16), T.GOLD_DIM, 2)
        # Tile layer (cached by view state, clipped to the map viewport).
        offset_x, offset_y = self.origin
        cell = self.cell
        key = (id(level), level.w, level.h, len(level.explored),
               tuple(sorted(getattr(level, "opened_doors", ()))),
               inner.size, round(offset_x, 2), round(offset_y, 2),
               round(cell, 4))
        layer = self._tile_layer
        if key != self._tile_key or layer is None or layer.get_size() != inner.size:
            layer = pygame.Surface(inner.size)
            layer.fill((10, 10, 9))
            size = max(1, int(math.ceil(cell)))
            for (tx, ty) in level.explored:
                sx = offset_x + tx * cell - inner.x
                sy = offset_y + ty * cell - inner.y
                if sx + cell < 0 or sy + cell < 0 or sx > inner.w or sy > inner.h:
                    continue
                pygame.draw.rect(layer, self._tile_color(level, tx, ty),
                                 (int(sx), int(sy), size, size))
            self._tile_layer = layer
            self._tile_key = key
        surface.blit(layer, inner.topleft)

        # Everything below is clipped to the map viewport so markers never
        # spill over the header, footer or panel border.
        previous_clip = surface.get_clip()
        surface.set_clip(inner)

        def map_px(x: float, y: float) -> tuple[int, int]:
            return (int(offset_x + (x / TILE) * cell),
                    int(offset_y + (y / TILE) * cell))

        # Loot / containers on explored tiles (remembered, never in fog).
        for chest in getattr(level, "chests", ()):
            tx, ty = int(chest.x // TILE), int(chest.y // TILE)
            if (tx, ty) not in level.explored or getattr(chest, "opened", False):
                continue
            px, py = map_px(chest.x, chest.y)
            pygame.draw.rect(surface, (14, 12, 10),
                             pygame.Rect(px - 3, py - 3, 7, 7))
            pygame.draw.rect(surface, (244, 196, 78),
                             pygame.Rect(px - 2, py - 2, 5, 5))
        for pile in getattr(level, "bone_piles", ()):
            tx, ty = int(pile.x // TILE), int(pile.y // TILE)
            if (tx, ty) not in level.explored:
                continue
            px, py = map_px(pile.x, pile.y)
            pygame.draw.circle(surface, (226, 218, 198), (px, py), 2)
        for item in getattr(level, "items", ()):
            tx, ty = int(item.x // TILE), int(item.y // TILE)
            if (tx, ty) not in level.explored:
                continue
            px, py = map_px(item.x, item.y)
            pygame.draw.circle(surface, (250, 226, 140), (px, py), 2)
        # Special room furniture hints: altars / wells / conspicuous props.
        for (tx, ty) in list(getattr(level, "altars", ()))[:24]:
            if (tx, ty) not in level.explored:
                continue
            px, py = map_px((tx + 0.5) * TILE, (ty + 0.5) * TILE)
            pygame.draw.polygon(surface, (196, 120, 220),
                                [(px, py - 3), (px + 3, py), (px, py + 3), (px - 3, py)])
        well = getattr(level, "well", None)
        if well is not None and (int(well[0] // TILE), int(well[1] // TILE)) in level.explored:
            px, py = map_px(well[0], well[1])
            pygame.draw.circle(surface, (96, 150, 255) if level.well_kind == "wisdom"
                               else (236, 96, 100), (px, py), 4, 1)

        mind_vision = player.statuses.has("mind_vision") or getattr(level, "all_seen", False)
        boss = level.boss
        if boss is not None and getattr(boss, "alive", False) \
                and not getattr(boss, "concealed", False) \
                and (mind_vision or (int(boss.x // 32), int(boss.y // 32)) in level.visible):
            bx, by = map_px(boss.x, boss.y)
            pygame.draw.circle(surface, (220, 80, 220), (bx, by), 5)
            pygame.draw.circle(surface, (255, 200, 255), (bx, by), 5, 1)
        for entity in level.entities:
            if entity is player or not entity.alive \
                    or getattr(entity, "concealed", False):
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
            ex, ey = map_px(entity.x, entity.y)
            if mind_vision and not seen:
                pygame.draw.circle(surface, (118, 216, 214), (ex, ey), 2)
            else:
                elite = getattr(entity, "elite", False) or getattr(entity, "rare_variant", False)
                color = (246, 142, 62) if elite else (206, 74, 62)
                if entity.team == player.team:      # wards, guardian, corrupted
                    elite, color = False, (110, 210, 122)
                pygame.draw.circle(surface, color, (ex, ey), 3)
                if elite:
                    pygame.draw.circle(surface, (255, 224, 150), (ex, ey), 3, 1)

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
            cx, cy = map_px(crystal.x, crystal.y)
            # The map never gives away which crystal is live before it is seen.
            active = not getattr(crystal, "shielded", True) \
                and (cx_t, cy_t) in level.visible
            color = (150, 244, 255) if active else (84, 122, 156)
            size = 6 if active else 4
            pygame.draw.polygon(surface, color,
                                [(cx, cy - size), (cx + size, cy),
                                 (cx, cy + size), (cx - size, cy)])
            if active:
                pygame.draw.polygon(surface, (236, 254, 255),
                                    [(cx, cy - size), (cx + size, cy),
                                     (cx, cy + size), (cx - size, cy)], 1)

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
            mx, my = map_px(marker[0], marker[1])
            bright = (126, 255, 146)
            dark = (24, 150, 58)
            pygame.draw.line(surface, dark, (mx - 7, my), (mx + 7, my), 4)
            pygame.draw.line(surface, dark, (mx, my - 7), (mx, my + 7), 4)
            pygame.draw.line(surface, bright, (mx - 6, my), (mx + 6, my), 2)
            pygame.draw.line(surface, bright, (mx, my - 6), (mx, my + 6), 2)

        # Hero: bright disc with a dark ring and a pale viewing wedge.
        hp_x, hp_y = map_px(player.x, player.y)
        pygame.draw.circle(surface, (16, 16, 16), (hp_x, hp_y), 5)
        pygame.draw.circle(surface, (246, 246, 228), (hp_x, hp_y), 4)
        pygame.draw.circle(surface, (20, 20, 20), (hp_x, hp_y), 4, 1)
        surface.set_clip(previous_clip)

        # Header: floor number and stair legend.
        T.text(surface, f"{level.floor}. szint", (self.rect.centerx, self.rect.y + 4),
               size=13, color=T.GOLD, bold=True, align="center")
        T.text(surface, "le / fel", (self.rect.right - 6, self.rect.y + 5),
               size=10, color=(176, 164, 132), align="right")

        # Footer: zoom buttons, reset (1:1), follow-lock and size preset.
        footer_y = self.rect.bottom - FOOTER_H + 2
        self.buttons = {}
        btn_h = 17
        x = self.rect.x + PAD
        specs = (
            ("zoom_out", "−", 20, "Minimap kicsinyítés"),
            ("zoom_in", "+", 20, "Minimap nagyítás"),
            ("reset", "1:1", 30, "Minimap 100% (teljes szint)"),
            ("follow", "Köv", 30, "Követés / középre a hősre"),
            ("size", "Mér", 30, "Minimap méretpreset"),
        )
        for name, label, w, _tip in specs:
            rect = pygame.Rect(x, footer_y, w, btn_h)
            active = (name == "follow" and self.follow)
            fill = (96, 76, 36) if active else (44, 38, 30)
            pygame.draw.rect(surface, fill, rect, border_radius=3)
            pygame.draw.rect(surface, T.GOLD if active else T.GOLD_DIM,
                             rect, 1, border_radius=3)
            T.text(surface, label, (rect.centerx, rect.y + 3), size=11,
                   color=T.GOLD_BRIGHT if active else T.PARCHMENT,
                   bold=True, align="center", shadow=False)
            self.buttons[name] = rect
            x += w + 3
        zoom_text = f"{int(round(self.zoom * 100))}%"
        T.text(surface, zoom_text, (self.rect.right - PAD - 2, footer_y + 3),
               size=10, color=(196, 186, 164), align="right", shadow=False)

        # Resize grip: diagonal lines in the bottom-left corner.
        gx, gy = self.rect.x + 2, self.rect.bottom - 2
        for off in (4, 8, 12):
            pygame.draw.line(surface, T.GOLD_DIM, (gx, gy - off),
                             (gx + off, gy), 1)
