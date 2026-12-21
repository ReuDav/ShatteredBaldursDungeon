"""Interactive regional sign popup: centred panel and pooled star sparkles.

The panel takes the colours and inlay of the regional sign meshes
(``game.render3d.meshy_signs``).  Yellow four-armed stars float around the
sign while the panel is open and fade out slowly after closing; the fade
completes in ``CLOSE_SECONDS`` (1.15 s) and then every particle slot is
cleared.  Particle parameters, the dim layer, panel backgrounds and star
sprites are created once and reused, so a frame allocates no new objects for
the effect.
"""

from __future__ import annotations

import math
import random

import pygame

from game.config import LOGICAL_H, LOGICAL_W, TILE
from game.data.sign_tips import REGION_TITLES, TIP_COUNT, style_for, tips_for
from game.ui import theme as T

#: Four-armed yellow star sprites, cached by (radius, alpha level 0..15).
_STAR_SPRITES: dict[tuple[int, int], tuple[pygame.Surface, int]] = {}


def _star_sprite(radius: int, alpha: int):
    quant = max(0, min(15, int(alpha) // 16))
    if quant <= 0:
        return None, 0
    key = (radius, quant)
    cached = _STAR_SPRITES.get(key)
    if cached is not None:
        return cached
    r = max(2, min(12, int(radius)))
    half = r + 3
    sprite = pygame.Surface((half * 2, half * 2), pygame.SRCALPHA)
    c = half
    waist = r * 0.30
    points = (
        (c, c - r), (c + waist, c - waist), (c + r, c),
        (c + waist, c + waist), (c, c + r), (c - waist, c + waist),
        (c - r, c), (c - waist, c - waist),
    )
    a = min(255, quant * 16 + 8)
    pygame.draw.polygon(sprite, (255, 208, 52, a), points)
    pygame.draw.circle(sprite, (255, 248, 182, a), (c, c),
                       max(1, int(r * 0.26)))
    _STAR_SPRITES[key] = (sprite, half)
    return sprite, half


def _scale(color, factor: float) -> tuple[int, int, int]:
    return tuple(max(0, min(255, int(round(c * factor)))) for c in color)


def _mix(a, b, t: float) -> tuple[int, int, int]:
    return tuple(int(round(a[i] * (1.0 - t) + b[i] * t)) for i in range(3))


def _tile_screen_point(camera, tx: float, ty: float, z: float = 0.52):
    """Logical screen position of a tile-space point, or None."""
    point = camera.project((tx, ty, z))
    if point is None:
        return None
    scale = max(0.001, camera.render_scale)
    return point[0] / scale, point[1] / scale


def sign_screen_point(camera, sign: dict, z: float = 0.52):
    """Logical screen position of a sign anchor, or None when not visible."""
    return _tile_screen_point(camera, sign["ax"], sign["ay"], z)


class SignPopup:
    """State of the open sign tip, the panel and the pooled star effect."""

    PANEL = pygame.Rect(260, 165, 760, 390)     # centred on 1280 x 720
    CLOSE_RECT = pygame.Rect(260 + 760 - 62, 165 + 18, 44, 44)
    CLOSE_SECONDS = 1.15
    STAR_MIN_COUNT = 10
    STAR_MAX_COUNT = 30
    STAR_REACH_TILES = 0.5          # stars stay within +-0.5 tile of the sign
    DIM_ALPHA = 130

    def __init__(self) -> None:
        self._sign: dict | None = None
        self._region: str | None = None
        self._tip_index = 0
        self._tip_number = 0
        self._tip_text = ""
        self._tip_lines: list[str] = []
        self._content: pygame.Surface | None = None
        self._fx_time: float | None = None
        self._closing = False
        self._closing_elapsed = 0.0
        # Per-region draw bags: each tip is drawn once per run, without
        # replacement, and the bag refills only after all 15 tips were seen.
        self._tip_bags: dict[str, list[int]] = {}
        self._rng = random.Random()
        self._star_count = 0
        self._stars: tuple = ()
        self._dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        self._dim.fill((0, 0, 0, self.DIM_ALPHA))
        self._panel_cache: dict[str, pygame.Surface] = {}

    # ------------------------------------------------------------------
    @property
    def is_open(self) -> bool:
        return self._sign is not None and not self._closing

    @property
    def stars_alive(self) -> bool:
        return self._fx_time is not None

    @property
    def region(self) -> str | None:
        return self._region

    @property
    def sign(self) -> dict | None:
        return self._sign

    def active_star_count(self) -> int:
        """Slots still visible: the drawn count until the fade ends."""
        if self._fx_time is None or self._closing_elapsed >= self.CLOSE_SECONDS:
            return 0
        return self._star_count

    def reset_run(self) -> None:
        """Start a fresh run: every regional draw bag forgets its old tips."""
        self._tip_bags.clear()

    def reset(self) -> None:
        """Clear the panel and every particle slot at once."""
        self._sign = None
        self._region = None
        self._tip_index = 0
        self._tip_number = 0
        self._tip_text = ""
        self._tip_lines = []
        self._content = None
        self._fx_time = None
        self._closing = False
        self._closing_elapsed = 0.0
        self._stars = ()
        self._star_count = 0

    def _draw_tip(self, region: str) -> tuple[int, int]:
        """Draw one tip index from the region bag (no repeats in a run)."""
        tips = tips_for(region)
        bag = self._tip_bags.get(region)
        if not bag:
            bag = list(range(len(tips)))
            self._rng.shuffle(bag)
            self._tip_bags[region] = bag
        index = bag.pop()
        number = len(tips) - len(bag)
        return index, number

    def _make_stars(self) -> None:
        """One particle program per open: 10-30 tiny star slots."""
        count = self._rng.randint(self.STAR_MIN_COUNT, self.STAR_MAX_COUNT)
        tau = math.tau
        self._stars = tuple(
            (
                self._rng.uniform(0.0, tau),
                1.0 if i % 2 == 0 else -1.0,
                0.55 + self._rng.random() * 0.45,
                0.55 + self._rng.random() * 0.45,
                0.10 + self._rng.random() * 0.12,
                self._rng.uniform(0.0, tau),
                1.6 + self._rng.random() * 1.4,
                3 + self._rng.randint(0, 3),
            )
            for i in range(count)
        )
        self._star_count = count

    def open(self, sign: dict, zone_key: str | None = None) -> None:
        from game.render3d.regional_assets import ZONE_REGION
        region = sign.get("region") or ZONE_REGION.get(zone_key or "", "halls")
        tips = tips_for(region)
        stored = sign.get("tip_index")
        if isinstance(stored, int) and 0 <= stored < len(tips):
            # A sign always shows the advice it drew first: no rotation and
            # no new draw when the hero reads it again.
            index = stored
            number = int(sign.get("tip_number") or 1)
        else:
            index, number = self._draw_tip(region)
            sign["tip_index"] = index
            sign["tip_number"] = number
            sign["tip"] = number
        self._sign = sign
        self._region = region
        self._tip_index = index
        self._tip_number = number
        self._tip_text = tips[index]
        self._tip_lines = T.wrap_text(self._tip_text, T.get_font(26),
                                      self.PANEL.width - 120)
        self._content = self._compose_content(region, number, self._tip_text)
        self._make_stars()
        self._fx_time = 0.0
        self._closing = False
        self._closing_elapsed = 0.0

    def close(self) -> None:
        if not self.is_open:
            return
        self._closing = True
        self._closing_elapsed = 0.0

    def hit_close(self, pos) -> bool:
        return self.is_open and self.CLOSE_RECT.collidepoint(pos)

    def update(self, dt: float) -> None:
        if self._fx_time is None:
            return
        if dt > 0.0:
            self._fx_time += dt
        if self._closing:
            self._closing_elapsed += max(0.0, dt)
            if self._closing_elapsed >= self.CLOSE_SECONDS:
                self.reset()

    # ------------------------------------------------------------------
    def _panel_background(self, region: str) -> pygame.Surface:
        cached = self._panel_cache.get(region)
        if cached is not None:
            return cached
        style = style_for(region)
        w, h = self.PANEL.size
        surface = pygame.Surface((w, h))
        panel = style["panel"]
        frame = style["frame"]
        stud = style["stud"]
        mark = style["mark"]
        surface.fill(panel)
        # Three horizontal planks, exactly like the board's segmented backing.
        inset = 8
        plank_h = (h - 2 * inset) / 3.0
        for index in range(3):
            y0 = inset + int(index * plank_h)
            y1 = inset + int((index + 1) * plank_h)
            shade = (1.0, 0.95, 1.05)[index]
            pygame.draw.rect(surface, _scale(panel, shade),
                             (inset, y0, w - 2 * inset, max(1, y1 - y0 - 2)))
            pygame.draw.line(surface, _scale(panel, 1.18),
                             (inset, y0), (w - inset - 1, y0))
            pygame.draw.line(surface, _scale(panel, 0.62),
                             (inset, y1 - 1), (w - inset - 1, y1 - 1), 2)
        # Segmented border frame with bevel lines.
        for rect in ((0, 0, w, 10), (0, h - 10, w, 10),
                     (0, 0, 10, h), (w - 10, 0, 10, h)):
            pygame.draw.rect(surface, frame, rect)
        pygame.draw.rect(surface, _scale(frame, 1.34), (0, 0, w, h), 2)
        pygame.draw.rect(surface, _scale(frame, 0.6), (10, 10, w - 20, h - 20), 2)
        # Corner studs.
        for sx, sy in ((6, 6), (w - 22, 6), (6, h - 22), (w - 22, h - 22)):
            pygame.draw.rect(surface, _scale(frame, 0.55), (sx - 2, sy - 2, 20, 20))
            pygame.draw.rect(surface, stud, (sx, sy, 16, 16))
            pygame.draw.rect(surface, _scale(stud, 1.2), (sx + 2, sy + 2, 5, 5))
        # Regional inlay ornament above the title.
        cx = w // 2
        if style.get("inlay") == "bars":
            for i, height in enumerate((12, 16, 12)):
                x = cx + (i - 1) * 16 - 3
                pygame.draw.rect(surface, mark, (x, 14, 6, height))
        else:
            pygame.draw.line(surface, _scale(panel, 0.55),
                             (cx - 70, 18), (cx + 70, 18), 2)
            pygame.draw.line(surface, _scale(panel, 0.55),
                             (cx - 42, 24), (cx + 42, 24), 2)
        # Accent strip near the bottom frame.
        accent = style["accent"]
        pygame.draw.rect(surface, _mix(panel, accent, 0.55),
                         (34, h - 26, w - 68, 3))
        self._panel_cache[region] = surface
        return surface

    def _compose_content(self, region: str, tip_index: int,
                         tip_text: str) -> pygame.Surface:
        """Compose the static panel once per open, so a frame blits one image."""
        panel = self.PANEL
        style = style_for(region)
        content = self._panel_background(region).copy()
        local = pygame.Rect(0, 0, panel.width, panel.height)
        title = REGION_TITLES.get(region, "")
        T.text(content, title, (local.centerx, 36), 30,
               style["title"], bold=True, align="center")
        font = T.get_font(26)
        y = 116
        for line in T.wrap_text(tip_text, font, panel.width - 120):
            T.text(content, line, (local.centerx, y), 26, style["text"],
                   align="center")
            y += 40
        T.text(content, f"{max(1, tip_index)} / {TIP_COUNT}",
               (local.right - 52, local.bottom - 52), 18, style["accent"],
               bold=True, align="right")
        T.text(content, "Esc vagy X — bezárás",
               (local.x + 52, local.bottom - 50), 15, style["hint"])
        return content

    def _draw_panel(self, surface, mouse_pos) -> None:
        panel = self.PANEL
        style = style_for(self._region or "sewers")
        if self._content is not None:
            surface.blit(self._content, panel.topleft)
        else:
            surface.blit(self._panel_background(self._region or "sewers"), panel.topleft)
        # Close button: a real clickable square in the top-right corner.
        close = self.CLOSE_RECT
        hover = close.collidepoint(mouse_pos)
        fill = _scale(style["frame"], 1.55 if hover else 1.15)
        border = style["title"] if hover else style["stud"]
        pygame.draw.rect(surface, fill, close)
        pygame.draw.rect(surface, border, close, 2)
        T.text(surface, "X", (close.centerx, close.y + 6), 24,
               style["title"], bold=True, align="center")

    def _draw_stars(self, surface, camera, level) -> None:
        if self._fx_time is None or self._sign is None:
            return
        sign = self._sign
        if level is not None:
            try:
                if not level.is_visible_px(sign["ax"] * TILE, sign["ay"] * TILE):
                    return
            except Exception:
                pass
        center = sign_screen_point(camera, sign, 0.52)
        if center is None:
            return
        cx, cy = center
        # Screen-space reach of +-0.5 tile around the sign, projected with the
        # live camera so no star drifts farther than half a tile from the sign.
        half_tile = self.STAR_REACH_TILES
        hx = _tile_screen_point(camera, sign["ax"] + half_tile, sign["ay"], 0.52)
        hy = _tile_screen_point(camera, sign["ax"], sign["ay"] + half_tile, 0.52)
        reach_x = math.hypot(hx[0] - cx, hx[1] - cy) if hx is not None else 22.0
        reach_y = math.hypot(hy[0] - cx, hy[1] - cy) if hy is not None else 18.0
        reach_x = max(10.0, min(70.0, reach_x))
        reach_y = max(8.0, min(54.0, reach_y))
        fade = 1.0
        if self._closing:
            k = max(0.0, min(1.0, self._closing_elapsed / self.CLOSE_SECONDS))
            fade = (1.0 - k) ** 1.25
        if fade <= 0.02:
            return
        shrink = 0.35 + 0.65 * fade
        t = self._fx_time
        for star in self._stars:
            angle = star[0] + star[1] * t * star[2]
            pulse_ring = 1.0 + 0.10 * math.sin(t * 1.8 + star[5])
            ox = (math.cos(angle) * reach_x * star[3] * pulse_ring
                  + star[4] * reach_x * 0.14 * math.sin(t * star[6] + star[5])) * shrink
            oy = (math.sin(angle) * reach_y * star[4] * pulse_ring
                  + star[4] * reach_y * 0.14 * math.sin(t * star[6] * 0.9 + star[5])) * shrink
            x = cx + max(-reach_x, min(reach_x, ox))
            y = cy + max(-reach_y, min(reach_y, oy))
            pulse = 0.72 + 0.28 * math.sin(t * star[6] * 1.8 + star[5])
            alpha = int(255 * fade * pulse)
            if alpha <= 8:
                continue
            radius = max(2, int(round(star[7] * (0.65 + 0.35 * pulse) * shrink)))
            sprite, half = _star_sprite(radius, alpha)
            if sprite is not None:
                surface.blit(sprite, (int(x - half), int(y - half)))

    def draw(self, surface, mouse_pos, camera=None, level=None) -> None:
        if self.is_open:
            surface.blit(self._dim, (0, 0))
            self._draw_panel(surface, mouse_pos)
        if camera is not None and level is not None and self.stars_alive:
            self._draw_stars(surface, camera, level)
