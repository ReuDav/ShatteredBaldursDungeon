"""3D seed viewer / live spectator for Shattered Baldurs' Dungeon.

This helper generates all 26 floors from one seed and renders the *real* game
meshes through the same ``Renderer3D`` the game uses.  The camera is a ghost:
it can orbit, pan and zoom through walls, and enemies keep moving until Space
freezes the simulation.  A floor chooser (G) and the anomaly audit are kept
from the earlier 2D tool.

Usage
-----
    python helper/seed_map_viewer.py            # 3D window
    python helper/seed_map_viewer.py --seed 42  # a specific seed
    python helper/seed_map_viewer.py --check    # headless audit, all floors
    python main.py --seed-viewer                # same 3D viewer

Controls
--------
    left drag            pan the spectator camera (through walls)
    right drag           orbit the camera
    wheel                zoom
    W A S D              move the spectator focus
    Space                pause / resume the live simulation
    F / B                next / previous floor
    G                    floor chooser (26 mini maps)
    C                    centre on the up-stairs
    R                    random seed and regenerate
    TAB                  edit the seed, Enter to apply
    F12                  screenshot into helper/screenshots/
    Esc                  quit (from the chooser: back to 3D)
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game.config import TILE, VIEW_H, VIEW_W  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator, WIDTH, HEIGHT  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.world import (  # noqa: E402
    CHASM, DOOR, FLOOR, LAVA, PILLAR, RUBBLE, STAIRS, STATUE, WALL, WATER,
)
from game.data.zones import boss_for  # noqa: E402
from game.render3d.renderer3d import Renderer3D  # noqa: E402

SCREEN_W, SCREEN_H = 1280, 800
PANEL_W = 330
MIN_ZOOM, MAX_ZOOM = 6.0, 42.0

COLORS = {
    "bg": (14, 13, 12),
    "panel": (24, 22, 20),
    "panel_edge": (96, 80, 52),
    "wall": (58, 52, 44),
    "floor": (74, 68, 55),
    "floor_alt": (66, 60, 49),
    "door": (150, 106, 54),
    "chasm": (8, 8, 12),
    "water": (40, 76, 84),
    "lava": (146, 58, 32),
    "stairs": (238, 188, 86),
    "stairs_up": (136, 216, 238),
    "carpet": (104, 32, 36),
    "statue": (146, 136, 118),
    "anomaly": (246, 64, 58),
    "text": (228, 218, 198),
    "muted": (152, 142, 126),
    "accent": (226, 186, 92),
}

GALLERY_PAGE = 13


# ---------------------------------------------------------------------------
# Audit (kept from the 2D tool: seed-quality checks)
# ---------------------------------------------------------------------------
def _reachable(level) -> set[tuple[int, int]]:
    sx, sy = int(level.start[0] // TILE), int(level.start[1] // TILE)
    if level.tile(sx, sy) not in (FLOOR, DOOR, STAIRS, WATER, LAVA):
        return set()
    seen = {(sx, sy)}
    queue = deque([(sx, sy)])
    while queue:
        x, y = queue.popleft()
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (x + ox, y + oy)
            if nxt in seen or not level.in_bounds(*nxt):
                continue
            if level.tile(*nxt) not in (FLOOR, DOOR, STAIRS, WATER, LAVA):
                continue
            seen.add(nxt)
            queue.append(nxt)
    return seen


def find_anomalies(level) -> list[dict]:
    issues: list[dict] = []

    def add(tx: int, ty: int, label: str, kind: str = "placement") -> None:
        issues.append({"tx": int(tx), "ty": int(ty), "label": label, "kind": kind})

    stairs = {level.stairs, getattr(level, "stairs_up", level.stairs)}
    stair_tiles = {(int(x // TILE), int(y // TILE)) for x, y in stairs}

    for tx, ty, _kind, _scale in getattr(level, "barricades", ()):
        if (tx, ty) in stair_tiles:
            add(tx, ty, "dísz a lépcsőn (barikád)")
    for tx, ty in getattr(level, "statues", ()):
        if (tx, ty) in stair_tiles:
            add(tx, ty, "szobor a lépcsőn")
    for (tx, ty) in getattr(level, "carpets", {}):
        if (tx, ty) in stair_tiles:
            add(tx, ty, "szőnyeg a lépcsőn")
    for veg in getattr(level, "vegetation", ()):
        if (veg.tx, veg.ty) in stair_tiles:
            add(veg.tx, veg.ty, "növényzet a lépcsőn")
    for shelf in getattr(level, "bookshelves", ()):
        if (shelf.tx, shelf.ty) in stair_tiles:
            add(shelf.tx, shelf.ty, "könyvespolc a lépcsőn")
    for torch_x, torch_y in level.torches:
        if (int(torch_x // TILE), int(torch_y // TILE)) in stair_tiles:
            add(int(torch_x // TILE), int(torch_y // TILE), "fáklya a lépcsőn")

    for ty in range(1, level.h - 1):
        for tx in range(1, level.w - 1):
            if level.tile(tx, ty) != DOOR:
                continue
            horizontal_open = (level.tile(tx - 1, ty) not in (WALL, PILLAR, RUBBLE, STATUE)
                               and level.tile(tx + 1, ty) not in (WALL, PILLAR, RUBBLE, STATUE))
            vertical_open = (level.tile(tx, ty - 1) not in (WALL, PILLAR, RUBBLE, STATUE)
                             and level.tile(tx, ty + 1) not in (WALL, PILLAR, RUBBLE, STATUE))
            partner = any(level.tile(tx + ox, ty + oy) == DOOR
                          for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            if horizontal_open and vertical_open and not partner:
                add(tx, ty, "rossz ajtótájolás (négy nyitott oldal)", "door")
            jambs = sum(1 for ox, oy in ((0, 1), (0, -1), (1, 0), (-1, 0))
                        if level.tile(tx + ox, ty + oy) in (WALL, PILLAR, RUBBLE, STATUE))
            if jambs == 0 and not partner:
                add(tx, ty, "ajtó keret nélkül", "door")

    for tx, ty in getattr(level, "statues", ()):
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if level.tile(tx + ox, ty + oy) == DOOR:
                add(tx, ty, "szobor ajtó előtt")
                break

    reachable = _reachable(level)
    dx, dy = int(level.stairs[0] // TILE), int(level.stairs[1] // TILE)
    if (dx, dy) not in reachable:
        add(dx, dy, "a lejárat nem érhető el", "route")
    for ty in range(1, level.h - 1):
        for tx in range(1, level.w - 1):
            if level.tile(tx, ty) == DOOR and (tx, ty) not in reachable:
                add(tx, ty, "blokkolt átjáró (ajtó)", "route")

    # Merchant chamber must be empty except for the keeper and his pedestals.
    shop_room = getattr(level, "shop_room", None)
    if shop_room is not None:
        shop = getattr(level, "shop", None) or {}
        keeper = shop.get("keeper")
        pedestals = {(int(entry["x"] // TILE), int(entry["y"] // TILE))
                     for entry in shop.get("stock", ())}
        for chest in level.chests:
            if shop_room.contains(int(chest.x // TILE), int(chest.y // TILE)):
                add(int(chest.x // TILE), int(chest.y // TILE), "láda a boltosban")
        for pile in level.bone_piles:
            if shop_room.contains(int(pile.x // TILE), int(pile.y // TILE)):
                add(int(pile.x // TILE), int(pile.y // TILE), "csonthalom a boltosban")
        for item in level.items:
            if shop_room.contains(int(item.x // TILE), int(item.y // TILE)):
                add(int(item.x // TILE), int(item.y // TILE), "loot a boltosban")
        for trap in level.traps:
            if shop_room.contains(int(trap.x // TILE), int(trap.y // TILE)):
                add(int(trap.x // TILE), int(trap.y // TILE), "csapda a boltosban")
        for entity in getattr(level, "entities", ()):
            if getattr(entity, "is_player", False):
                continue
            if shop_room.contains(int(entity.x // TILE), int(entity.y // TILE)):
                add(int(entity.x // TILE), int(entity.y // TILE),
                    "ellenség a boltosban")
        if keeper and not shop_room.contains(int(keeper[0] // TILE),
                                             int(keeper[1] // TILE)):
            add(int(keeper[0] // TILE), int(keeper[1] // TILE),
                "boltos a szobán kívül")
        if not pedestals and shop:
            add(shop_room.center[0], shop_room.center[1], "boltstandek hiányoznak")

    props: list[tuple[int, int, str]] = []
    for chest in level.chests:
        props.append((int(chest.x // TILE), int(chest.y // TILE), "láda"))
    for pile in level.bone_piles:
        props.append((int(pile.x // TILE), int(pile.y // TILE), "csonthalom"))
    for index, (tx, ty, label) in enumerate(props):
        for ox, oy, other in props[index + 1:]:
            if (tx, ty) == (ox, oy):
                add(tx, ty, f"egymásra került: {label} + {other}")

    unique = []
    seen = set()
    for issue in issues:
        key = (issue["tx"], issue["ty"], issue["label"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(issue)
    return unique[:40]


# ---------------------------------------------------------------------------
# Viewer
# ---------------------------------------------------------------------------
class SeedMapViewer:
    def __init__(self, seed: int = 1234, screen=None) -> None:
        pygame.init()
        pygame.display.set_caption("Shattered Baldurs' Dungeon - 3D Seed Viewer")
        if screen is None:
            screen = pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.RESIZABLE)
        self.screen = screen
        self.world = pygame.Surface((VIEW_W, VIEW_H))
        self.clock = pygame.time.Clock()
        self.seed = int(seed)
        self.levels: dict[int, object] = {}
        self.issues: dict[int, list[dict]] = {}
        self.players: dict[int, Player] = {}
        self.engines: dict[int, CombatEngine] = {}
        self.floor = 1
        self.mode = "3d"          # "3d" | "gallery"
        self.page = 0
        self.paused = False
        self.drag = None          # (button, start, origin) for mouse drags
        self.editing_seed = False
        self.seed_text = str(seed)
        self.gallery_rects: list[tuple[pygame.Rect, int]] = []
        self.status = ""
        self.running = True
        self.font = self._font(17)
        self.small = self._font(14)
        self.big = self._font(24)
        self.renderer = Renderer3D()
        self.renderer.set_spectator(True)
        self.renderer.camera.zoom(-4.0)
        self._generate_all()
        self._activate_floor(1)

    @staticmethod
    def _font(size: int):
        for name in ("segoeui", "arial", "dejavusans", "liberationsans"):
            try:
                font = pygame.font.SysFont(name, size)
                if font is not None:
                    return font
            except Exception:
                continue
        return pygame.font.Font(None, size)

    # --- data -------------------------------------------------------------
    def _generate_all(self) -> None:
        generator = DungeonGenerator(self.seed)
        self.levels = {}
        self.issues = {}
        self.players = {}
        self.engines = {}
        for floor in range(1, 27):
            level = generator.generate(floor)
            self.levels[floor] = level
            self.issues[floor] = find_anomalies(level)

    def regenerate(self) -> None:
        self._generate_all()
        self._activate_floor(min(26, max(1, self.floor)))

    def level(self):
        return self.levels[self.floor]

    def _activate_floor(self, floor: int) -> None:
        self.floor = max(1, min(26, int(floor)))
        level = self.level()
        if self.floor not in self.players:
            sx, sy = level.start
            player = Player(sx, sy, "harcos")
            player.godmode = True
            player.max_hp = max(player.max_hp, 9999)
            player.hp = player.max_hp
            player.z = 0.0
            if player not in level.entities:
                level.entities.append(player)
            self.players[self.floor] = player
            self.engines[self.floor] = CombatEngine(
                level, player, CombatLog(), seed=self.seed * 100 + self.floor)
        self.renderer.reset_level()
        self.renderer.camera.snap_to(level.start[0] / TILE, level.start[1] / TILE)
        self.renderer.camera.zoom(-4.0)
        self.renderer.camera.yaw = math.radians(-16.0)
        # The spectator sees the whole floor: no fog-of-war culling.
        every = {(tx, ty) for ty in range(level.h) for tx in range(level.w)}
        level.visible = set(every)
        level.explored = set(every)
        # The spectator is an inspection tool: every trap shows its discovered
        # 3D mechanism instead of fading into the floor.
        for trap in level.traps:
            trap.revealed = True

    # --- camera -----------------------------------------------------------
    def _pan_camera(self, dx: float, dy: float) -> None:
        camera = self.renderer.camera
        fx, fy = camera.forward_xz()
        rx, ry = camera.right_xz()
        step = 0.03
        camera.target[0] = max(0.5, min(self.level().w - 0.5,
                                        camera.target[0] - rx * dx * step + fx * dy * step))
        camera.target[1] = max(0.5, min(self.level().h - 0.5,
                                        camera.target[1] - ry * dx * step + fy * dy * step))
        camera._dirty = True

    def center_on_start(self) -> None:
        level = self.level()
        self.renderer.camera.snap_to(level.start[0] / TILE, level.start[1] / TILE)

    # --- events -----------------------------------------------------------
    def handle_event(self, event) -> None:
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.KEYDOWN:
            if self.editing_seed:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    try:
                        self.seed = int(self.seed_text or "0")
                    except ValueError:
                        self.status = "A seed csak szám lehet."
                        return
                    self.editing_seed = False
                    self.regenerate()
                    self.status = f"Seed: {self.seed}"
                elif event.key == pygame.K_ESCAPE:
                    self.editing_seed = False
                elif event.key == pygame.K_BACKSPACE:
                    self.seed_text = self.seed_text[:-1]
                elif event.unicode.isdigit() and len(self.seed_text) < 12:
                    self.seed_text += event.unicode
                return
            if event.key == pygame.K_ESCAPE:
                if self.mode == "gallery":
                    self.mode = "3d"
                else:
                    self.running = False
            elif event.key == pygame.K_g:
                self.mode = "gallery" if self.mode == "3d" else "3d"
            elif event.key == pygame.K_SPACE:
                self.paused = not self.paused
                self.status = "SZÜNET" if self.paused else "Szimuláció fut"
            elif event.key == pygame.K_TAB:
                self.editing_seed = True
                self.seed_text = str(self.seed)
            elif event.key == pygame.K_r:
                self.seed = random.randint(1, 999_999)
                self.regenerate()
                self.status = f"Új seed: {self.seed}"
            elif event.key in (pygame.K_f, pygame.K_RIGHT):
                self._activate_floor(min(26, self.floor + 1))
            elif event.key in (pygame.K_b, pygame.K_LEFT):
                self._activate_floor(max(1, self.floor - 1))
            elif event.key == pygame.K_c:
                self.center_on_start()
            elif event.key == pygame.K_F12:
                self.save_screenshot()
            elif event.key in (pygame.K_PAGEDOWN, pygame.K_PAGEUP):
                self.page = (self.page + (1 if event.key == pygame.K_PAGEDOWN else -1)) % 2
            return

        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button in (1, 3):
                if self.mode == "gallery":
                    if event.button == 1:
                        for rect, floor in self.gallery_rects:
                            if rect.collidepoint(event.pos):
                                self._activate_floor(floor)
                                self.mode = "3d"
                                break
                    return
                self.drag = (event.button, event.pos, list(self.renderer.camera.target))
            elif event.button == 4:
                self.renderer.camera.zoom(-1.2)
            elif event.button == 5:
                self.renderer.camera.zoom(1.2)
        elif event.type == pygame.MOUSEBUTTONUP:
            self.drag = None
        elif event.type == pygame.MOUSEMOTION:
            if self.drag is not None and self.mode == "3d":
                button, (sx, sy), _origin = self.drag
                dx = event.pos[0] - sx
                dy = event.pos[1] - sy
                if button == 1:
                    self._pan_camera(dx, dy)
                else:
                    self.renderer.camera.rotate(dx * 0.006)
                self.drag = (button, event.pos, _origin)
        elif event.type == pygame.MOUSEWHEEL:
            self.renderer.camera.zoom(-event.y * 1.1)

    # --- simulation -------------------------------------------------------
    def _simulate(self, dt: float) -> None:
        if self.paused or self.mode != "3d":
            return
        engine = self.engines.get(self.floor)
        if engine is None:
            return
        engine.update(dt)
        # CombatEngine rebuilds the FOV around the hero; the spectator always
        # wants every tile visible, including rooms behind closed doors.
        level = self.level()
        every = {(tx, ty) for ty in range(level.h) for tx in range(level.w)}
        level.visible = every
        level.explored = set(every)

    # --- drawing ----------------------------------------------------------
    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            self._simulate(min(0.05, dt))
            self._handle_keys(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()

    def _handle_keys(self, dt: float) -> None:
        if self.mode != "3d":
            return
        try:
            pressed = pygame.key.get_pressed()
        except pygame.error:
            return
        speed = 8.0 * dt
        if pressed[pygame.K_w]:
            self._pan_camera(0, -speed * TILE)
        if pressed[pygame.K_s]:
            self._pan_camera(0, speed * TILE)
        if pressed[pygame.K_a]:
            self._pan_camera(-speed * TILE, 0)
        if pressed[pygame.K_d]:
            self._pan_camera(speed * TILE, 0)
        self.renderer.camera.update_zoom(dt)

    def draw(self) -> None:
        if self.mode == "gallery":
            self.draw_gallery()
            return
        level = self.level()
        engine = self.engines[self.floor]
        player = self.players[self.floor]
        self.renderer.draw(self.world, level, engine, player)
        ww, wh = self.screen.get_size()
        scale = min(ww / VIEW_W, wh / VIEW_H)
        scaled = pygame.transform.smoothscale(
            self.world, (max(1, int(VIEW_W * scale)), max(1, int(VIEW_H * scale))))
        ox = (ww - scaled.get_width()) // 2
        oy = (wh - scaled.get_height()) // 2
        self.screen.fill(COLORS["bg"])
        self.screen.blit(scaled, (ox, oy))
        self.draw_panel()

    def draw_gallery(self) -> None:
        self.screen.fill(COLORS["bg"])
        self.gallery_rects = []
        title = f"Seed {self.seed} - mind a 26 szint  (oldal {self.page + 1}/2)"
        self.screen.blit(self.big.render(title, True, COLORS["text"]), (20, 14))
        self.screen.blit(self.small.render(
            "Kattints egy szintre a 3D nézethez  |  PageUp/PageDown oldal",
            True, COLORS["muted"]), (20, 46))
        floors = list(range(1, 27))[self.page * GALLERY_PAGE:(self.page + 1) * GALLERY_PAGE]
        view_w = self.screen.get_width() - PANEL_W
        cols, rows = 4, 4
        gap = 14
        cell_w = (view_w - gap * (cols + 1)) / cols
        cell_h = (self.screen.get_height() - 70 - gap * (rows + 1)) / rows
        for index, floor in enumerate(floors):
            col, row = index % cols, index // cols
            x = gap + col * (cell_w + gap)
            y = 70 + gap + row * (cell_h + gap)
            rect = pygame.Rect(int(x), int(y), int(cell_w), int(cell_h))
            pygame.draw.rect(self.screen, COLORS["panel"], rect)
            pygame.draw.rect(self.screen, COLORS["panel_edge"], rect, 1)
            floor_level = self.levels[floor]
            scale = min((rect.width - 8) / (floor_level.w * TILE),
                        (rect.height - 22) / (floor_level.h * TILE))
            ox = rect.x + (rect.width - floor_level.w * TILE * scale) / 2
            oy = rect.y + 18 + (rect.height - 18 - floor_level.h * TILE * scale) / 2
            for ty in range(floor_level.h):
                for tx in range(floor_level.w):
                    color = self._tile_color(floor_level, tx, ty)
                    pygame.draw.rect(self.screen, color,
                                     (int(ox + tx * TILE * scale),
                                      int(oy + ty * TILE * scale),
                                      max(1, int(TILE * scale) + 1),
                                      max(1, int(TILE * scale) + 1)))
            for pos, color in ((floor_level.stairs_up, COLORS["stairs_up"]),
                               (floor_level.stairs, COLORS["stairs"])):
                px = int(ox + pos[0] * scale)
                py = int(oy + pos[1] * scale)
                pygame.draw.circle(self.screen, color, (px, py), 3)
            for issue in self.issues.get(floor, ()):
                px = int(ox + (issue["tx"] + 0.5) * TILE * scale)
                py = int(oy + (issue["ty"] + 0.5) * TILE * scale)
                pygame.draw.circle(self.screen, COLORS["anomaly"], (px, py), 3, 1)
            label = f"{floor}. {floor_level.zone.name}"
            self.screen.blit(self.small.render(label, True, COLORS["text"]),
                             (rect.x + 6, rect.y + 3))
            if floor == self.floor:
                pygame.draw.rect(self.screen, COLORS["accent"], rect, 2)
            self.gallery_rects.append((rect, floor))
        self.draw_panel()

    def _tile_color(self, level, tx: int, ty: int):
        tile = level.tile(tx, ty)
        carpet = getattr(level, "carpets", {}).get((tx, ty))
        if tile == WALL:
            return COLORS["wall"]
        if tile == CHASM:
            return COLORS["chasm"]
        if tile == WATER:
            return COLORS["water"]
        if tile == LAVA:
            return COLORS["lava"]
        if tile == STAIRS:
            return COLORS["stairs"]
        if tile == STATUE:
            return COLORS["statue"]
        if tile == DOOR:
            return COLORS["door"]
        if tile == PILLAR:
            return (104, 96, 80)
        if tile == RUBBLE:
            return (86, 78, 64)
        if carpet:
            return COLORS["carpet"]
        return COLORS["floor"] if (tx + ty) % 2 else COLORS["floor_alt"]

    def draw_panel(self) -> None:
        w, h = self.screen.get_size()
        panel = pygame.Rect(w - PANEL_W, 0, PANEL_W, h)
        pygame.draw.rect(self.screen, COLORS["panel"], panel)
        pygame.draw.line(self.screen, COLORS["panel_edge"],
                         panel.topleft, panel.bottomleft, 2)
        x = panel.x + 16
        y = 14
        level = self.level()
        self.screen.blit(self.big.render(f"{self.floor}. szint",
                                         True, COLORS["accent"]), (x, y))
        y += 32
        engine = self.engines.get(self.floor)
        lines = [
            level.zone.name,
            f"Seed: {self.seed}" + ("  (TAB: átírás)" if not self.editing_seed else ""),
            f"Boss: {boss_for(self.floor) or '-'}",
            f"Szobák: {len(level.rooms)}",
            f"Ládák: {len(level.chests)}  Csonthalmok: {len(level.bone_piles)}",
            f"Csapdák: {len(level.traps)}  Szakadékok: {sum(row.count(CHASM) for row in level.tiles)}",
            f"Ellenségek: {sum(1 for e in level.entities if not e.is_player and e.alive)}",
            f"Állapot: {'SZÜNET' if self.paused else 'élő szimuláció'}",
            f"Kamera: {self.renderer.camera.target[0]:.1f}, "
            f"{self.renderer.camera.target[1]:.1f}",
        ]
        if engine is not None:
            lines.append(f"Lövedelmek: {len(engine.projectiles)}  "
                         f"Körök: {len(engine.circles)}")
        if self.editing_seed:
            lines.append(f"Seed beírása: {self.seed_text}_")
        for line in lines:
            self.screen.blit(self.font.render(line, True, COLORS["text"]), (x, y))
            y += 21
        y += 6
        pygame.draw.line(self.screen, COLORS["panel_edge"], (x, y),
                         (panel.right - 16, y), 1)
        y += 10
        issues = self.issues.get(self.floor, [])
        title = f"Gyanús helyek: {len(issues)}" if issues else "Nincs gyanús elhelyezés"
        color = COLORS["anomaly"] if issues else (128, 196, 124)
        self.screen.blit(self.font.render(title, True, color), (x, y))
        y += 26
        for issue in issues[:11]:
            marker = f"({issue['tx']},{issue['ty']})"
            self.screen.blit(self.small.render(f"• {marker} {issue['label']}",
                                               True, COLORS["text"]), (x, y))
            y += 19
        if len(issues) > 11:
            self.screen.blit(self.small.render(f"… és {len(issues) - 11} további",
                                               True, COLORS["muted"]), (x, y))
            y += 19
        y = h - 172
        pygame.draw.line(self.screen, COLORS["panel_edge"], (x, y),
                         (panel.right - 16, y), 1)
        y += 10
        help_lines = (
            "Bal húzás: kamera (falakon át)",
            "Jobb húzás: forgatás · görgő: zoom",
            "WASD: kamera mozgatása",
            "Space: szimuláció szünet",
            "F/B: szintváltás · G: galéria",
            "TAB: seed · R: random seed",
            "C: középre · F12: kép · Esc: kilépés",
        )
        for line in help_lines:
            self.screen.blit(self.small.render(line, True, COLORS["muted"]), (x, y))
            y += 18
        if self.status:
            self.screen.blit(self.small.render(self.status, True, COLORS["accent"]),
                             (x, h - 22))

    def save_screenshot(self) -> None:
        folder = ROOT / "helper" / "screenshots"
        folder.mkdir(parents=True, exist_ok=True)
        name = (f"seed_{self.seed}_floor_{self.floor:02d}"
                + ("" if self.mode == "3d" else "_gallery") + ".png")
        path = folder / name
        pygame.image.save(self.screen, str(path))
        self.status = f"Kép mentve: {path.name}"


# ---------------------------------------------------------------------------
# Headless audit / entry point
# ---------------------------------------------------------------------------
def audit(seed: int) -> int:
    generator = DungeonGenerator(seed)
    total = 0
    for floor in range(1, 27):
        level = generator.generate(floor)
        issues = find_anomalies(level)
        total += len(issues)
        print(f"{floor:2d} {level.zone.key:7s} rooms={len(level.rooms):2d} "
              f"carpets={len(level.carpets):3d} statues={len(level.statues):2d} "
              f"shelves={len(level.bookshelves):2d} veg={len(level.vegetation):3d} "
              f"shop_stock={len(level.shop['stock']) if level.shop else 0:2d} "
              f"anomalies={len(issues)}")
        for issue in issues[:5]:
            print(f"    ({issue['tx']},{issue['ty']}) {issue['label']}")
    print(f"Seed {seed}: {total} anomalies across 26 floors.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="3D seed viewer / live spectator")
    parser.add_argument("--seed", type=int, default=1234)
    parser.add_argument("--check", action="store_true",
                        help="headless audit of all 26 floors")
    args = parser.parse_args(argv)
    if args.check:
        return audit(args.seed)
    viewer = SeedMapViewer(seed=args.seed)
    viewer.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
