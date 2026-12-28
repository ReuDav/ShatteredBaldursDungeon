"""Interactive regional sign popup and star swarms.

A sign is read by clicking on it: the board itself or the eight tiles next to
it.  Unread signs in view carry a swarm of 10-30 tiny yellow four-armed stars
that hover and dart around the board like flies and never leave a half-tile
reach.  The first click opens the centred tip panel and switches the swarm off
at once: there is no fade.  Star sprites, the dim layer and the panel
backgrounds are cached; swarm parameters are plain tuples made once per sign.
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

#: Camera near plane (game.render3d.camera.NEAR) as a plain local constant.
_NEAR_DEPTH = 0.16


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


def star_offset(star, t: float) -> tuple[float, float, float]:
    """Tile-space offset (x, y, z) of one swarm star at time ``t``.

    The orbit is irregular like a fly around a lamp: the angle wobbles with two
    harmonics, the orbit radius breathes, a small dart crosses the path and the
    height wanders.  The returned x and y stay inside +-0.5 tile of the sign.
    """
    phase = star[0]
    speed = star[1]
    swirl = star[2]
    angle = (phase + swirl * speed * t
             + 1.35 * math.sin(t * 2.3 * speed + phase * 1.7)
             + 0.55 * math.sin(t * 5.1 * speed + phase))
    radius = (star[3] + star[4] * math.sin(t * star[5] + phase * 2.3)
              + 0.05 * math.sin(t * star[5] * 3.7 + phase))
    if radius < 0.06:
        radius = 0.06
    elif radius > 0.48:
        radius = 0.48
    ox = (math.cos(angle) * radius
          + star[8] * math.sin(t * star[9] + star[10]))
    oy = (math.sin(angle) * radius
          + star[8] * math.cos(t * star[9] * 0.83 + star[10] * 1.4))
    if ox < -0.5:
        ox = -0.5
    elif ox > 0.5:
        ox = 0.5
    if oy < -0.5:
        oy = -0.5
    elif oy > 0.5:
        oy = 0.5
    z = (0.44 + star[6] * math.sin(t * star[7] + phase * 1.3)
         + 0.07 * math.sin(t * star[7] * 2.9 + phase))
    return ox, oy, z


class SignPopup:
    """State of the open sign tip, the panel and the star swarms."""

    PANEL = pygame.Rect(260, 165, 760, 390)     # centred on 1280 x 720
    CLOSE_RECT = pygame.Rect(260 + 760 - 62, 165 + 18, 44, 44)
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
        self._clock = 0.0
        # Per-region draw bags: each tip is drawn once per run, without
        # replacement, and the bag refills only after all 15 tips were seen.
        self._tip_bags: dict[str, list[int]] = {}
        self._rng = random.Random()
        # Star swarms: one slot per unread sign, dropped when read.
        self._swarms: dict[tuple[int, int], dict] = {}
        self._read: set[tuple[int, int]] = set()
        self._dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        self._dim.fill((0, 0, 0, self.DIM_ALPHA))
        self._panel_cache: dict[str, pygame.Surface] = {}
        # Star layer ordering: stars draw on the world surface before every
        # UI layer, then the sign board silhouette restores the world pixels
        # over them so stars are always behind the board from any angle.
        self._sign_mesh_cache: dict[tuple, tuple] = {}
        self._star_snapshot: pygame.Surface | None = None
        self._star_mask: pygame.Surface | None = None
        self._star_restore: pygame.Surface | None = None
        self.last_layer_info: dict = {
            "stars_drawn": 0, "sign_mask_faces": 0,
            "draw_order": [], "behind_ui": True,
            "behind_sign_mesh": True,
        }

    # ------------------------------------------------------------------
    @property
    def is_open(self) -> bool:
        return self._sign is not None

    @property
    def stars_alive(self) -> bool:
        """True while at least one unread sign still carries its swarm."""
        return bool(self._swarms)

    @property
    def region(self) -> str | None:
        return self._region

    @property
    def sign(self) -> dict | None:
        return self._sign

    def active_star_count(self) -> int:
        """Slots still visible around the unread signs."""
        return sum(slot["count"] for slot in self._swarms.values())

    def star_count_for(self, sign: dict) -> int:
        slot = self._swarms.get((sign["tx"], sign["ty"]))
        return int(slot["count"]) if slot is not None else 0

    def stars_for_sign(self, sign: dict) -> tuple:
        slot = self._swarms.get((sign["tx"], sign["ty"]))
        return slot["stars"] if slot is not None else ()

    def reset_run(self) -> None:
        """Start a fresh run: every regional draw bag forgets its old tips."""
        self._tip_bags.clear()

    def _clear_panel(self) -> None:
        self._sign = None
        self._region = None
        self._tip_index = 0
        self._tip_number = 0
        self._tip_text = ""
        self._tip_lines = []
        self._content = None

    def reset(self) -> None:
        """Clear the panel and switch every star swarm off at once."""
        self._clear_panel()
        self._swarms.clear()
        self._read.clear()

    # --- star swarms ---------------------------------------------------
    def _make_swarm(self, sign: dict) -> dict:
        """Make one swarm slot (10-30 stars) for an unread sign."""
        key = (sign["tx"], sign["ty"])
        rng = random.Random((key[0] * 73856093) ^ (key[1] * 19349663) ^ 0x5BD1)
        count = rng.randint(self.STAR_MIN_COUNT, self.STAR_MAX_COUNT)
        tau = math.tau
        stars = tuple(
            (
                rng.uniform(0.0, tau),               # phase
                rng.uniform(0.55, 1.45),             # angular speed
                1.0 if rng.random() < 0.72 else -1.0,  # swirl direction
                0.16 + rng.random() * 0.18,          # base orbit radius
                0.05 + rng.random() * 0.10,          # radius wobble
                rng.uniform(1.4, 3.4),               # radius wobble speed
                rng.uniform(0.10, 0.22),             # height wobble
                rng.uniform(1.6, 4.2),               # height wobble speed
                rng.uniform(0.04, 0.10),             # dart amplitude
                rng.uniform(3.0, 7.5),               # dart speed
                rng.uniform(0.0, tau),               # dart phase
                rng.randint(3, 5),                   # star radius in pixels
            )
            for _ in range(count)
        )
        return {"sign": sign, "key": key, "stars": stars,
                "count": count, "active": True}

    def deactivate_swarm(self, sign: dict) -> None:
        """Switch the sign's stars off at once."""
        key = (sign["tx"], sign["ty"])
        self._read.add(key)
        self._swarms.pop(key, None)

    def _slot_for(self, sign: dict) -> dict:
        key = (sign["tx"], sign["ty"])
        slot = self._swarms.get(key)
        if slot is None:
            slot = self._make_swarm(sign)
            self._swarms[key] = slot
        return slot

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

    def open(self, sign: dict, zone_key: str | None = None) -> None:
        from game.render3d.regional_assets import ZONE_REGION
        # The click that opens the panel also switches the sign's swarm off:
        # no star stays behind and no fade-out starts.
        self.deactivate_swarm(sign)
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

    def close(self) -> None:
        """Close the panel at once; the read sign never gets its stars back."""
        if self._sign is None:
            return
        self._clear_panel()

    def hit_close(self, pos) -> bool:
        return self.is_open and self.CLOSE_RECT.collidepoint(pos)

    def update(self, dt: float) -> None:
        if dt > 0.0:
            self._clock += dt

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

    def _sign_board_faces(self, zone_key: str, sign: dict):
        """Cached world-space vertices and face indices of a sign mesh."""
        from game.render3d import regional_assets as RA
        yaw = math.atan2(-sign["ox"], sign["oy"])
        cache_key = (zone_key, int(sign["variant"]), round(yaw, 4))
        cached = self._sign_mesh_cache.get(cache_key)
        if cached is None:
            mesh = RA.sign_mesh(zone_key, int(sign["variant"])).rotated_z(yaw)
            vertices = tuple(mesh.vertices)
            faces = tuple(tuple(face.indices) for face in mesh.faces)
            cached = (vertices, faces)
            self._sign_mesh_cache[cache_key] = cached
        return cached

    def _mask_sign_boards(self, surface, camera, signs, level) -> int:
        """Build a silhouette mask and restore world pixels over sign boards."""
        size = surface.get_size()
        if (self._star_snapshot is None
                or self._star_snapshot.get_size() != size):
            self._star_snapshot = pygame.Surface(size)
            self._star_mask = pygame.Surface(size, pygame.SRCALPHA)
            self._star_restore = pygame.Surface(size, pygame.SRCALPHA)
        mask = self._star_mask
        restore = self._star_restore
        zone_key = getattr(level.zone, "key", "")
        outlines = []
        white = (255, 255, 255, 255)
        for sign in signs:
            vertices, faces = self._sign_board_faces(zone_key, sign)
            ax, ay = sign["ax"], sign["ay"]
            projected = []
            for vx, vy, vz in vertices:
                projected.append(camera.project((ax + vx, ay + vy, vz)))
            for indices in faces:
                points = []
                ok = True
                for index in indices:
                    point = projected[index]
                    if point is None:
                        ok = False
                        break
                    points.append((int(point[0]), int(point[1])))
                if ok and len(points) >= 3:
                    outlines.append(points)
        if outlines:
            # Only the part of the picture the boards cover is restored.
            xs = [x for points in outlines for x, _y in points]
            ys = [y for points in outlines for _x, y in points]
            area = pygame.Rect(min(xs), min(ys), max(xs) - min(xs) + 1,
                               max(ys) - min(ys) + 1).clip(surface.get_rect())
            if area.width and area.height:
                mask.fill((0, 0, 0, 0), area)
                for points in outlines:
                    pygame.draw.polygon(mask, white, points)
                restore.blit(self._star_snapshot, area.topleft, area)
                restore.blit(mask, area.topleft, area,
                             special_flags=pygame.BLEND_RGBA_MULT)
                surface.blit(restore, area.topleft, area)
        return len(outlines)

    def draw_stars(self, surface, camera, level, canvas_to_ui=None) -> dict:
        """Draw star swarms on the world layer, behind sign boards.

        Call this right after the 3D world render and before the HUD/menus/
        inventory/tooltips.  The world snapshot lets the sign board hide any
        star pixel that overlaps the board from the current camera angle.
        """
        signs = getattr(level, "signs", None) or ()
        info = {"stars_drawn": 0, "sign_mask_faces": 0,
                "draw_order": [], "behind_ui": True,
                "behind_sign_mesh": True}
        self.last_layer_info = info
        if not signs:
            return info
        visible_signs = []
        for sign in signs:
            key = (sign["tx"], sign["ty"])
            if key in self._read:
                continue
            try:
                if not level.is_visible_px(sign["ax"] * TILE,
                                           sign["ay"] * TILE):
                    continue
            except Exception:
                pass
            visible_signs.append(sign)
        if not visible_signs:
            return info
        size = surface.get_size()
        if (self._star_snapshot is None
                or self._star_snapshot.get_size() != size):
            self._star_snapshot = pygame.Surface(size)
            self._star_mask = pygame.Surface(size, pygame.SRCALPHA)
            self._star_restore = pygame.Surface(size, pygame.SRCALPHA)
        self._star_snapshot.blit(surface, (0, 0))
        camera._ensure()
        px, py, pz = camera._position
        lx, ly, lz = camera._look
        rx, ry, rz = camera._right
        ux, uy, uz = camera._up
        focal = camera._focal
        cx0 = camera.center_x
        cy0 = camera.center_y
        inv_scale = 1.0 / max(0.001, camera.render_scale)
        t = self._clock
        drawn = 0
        for sign in visible_signs:
            slot = self._slot_for(sign)
            ax = sign["ax"]
            ay = sign["ay"]
            for star in slot["stars"]:
                ox, oy, z = star_offset(star, t)
                dx = ax + ox - px
                dy = ay + oy - py
                dz = z - pz
                depth = dx * lx + dy * ly + dz * lz
                if depth <= _NEAR_DEPTH:
                    continue
                sx = (cx0 + (dx * rx + dy * ry + dz * rz) / depth * focal) * inv_scale
                sy = (cy0 - (dx * ux + dy * uy + dz * uz) / depth * focal) * inv_scale
                if canvas_to_ui is not None:
                    sx, sy = canvas_to_ui((sx, sy))
                # Twinkle: bright enough to mark the sign, never fully dark.
                pulse = 0.68 + 0.32 * math.sin(t * star[1] * 2.6 + star[0] * 3.0)
                alpha = int(25 + 230 * pulse)
                radius = max(2, int(round(star[11] * (0.7 + 0.3 * pulse))))
                sprite, half = _star_sprite(radius, alpha)
                if sprite is not None:
                    surface.blit(sprite, (int(sx - half), int(sy - half)))
                    drawn += 1
        mask_faces = self._mask_sign_boards(
            surface, camera, visible_signs, level)
        info["stars_drawn"] = drawn
        info["sign_mask_faces"] = mask_faces
        info["draw_order"] = (["renderer", "sign_stars", "sign_board_mask"]
                              if drawn else ["renderer"])
        info["behind_sign_mesh"] = bool(drawn == 0 or mask_faces > 0)
        return info

    def draw(self, surface, mouse_pos, camera=None, level=None,
             canvas_to_ui=None) -> None:
        if camera is not None and level is not None:
            self.draw_stars(surface, camera, level, canvas_to_ui)
        if self.is_open:
            surface.blit(self._dim, (0, 0))
            self._draw_panel(surface, mouse_pos)
