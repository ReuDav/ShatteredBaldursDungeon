"""Standalone 3D viewer for every item and trap in the game.

The window shows one real game mesh, centred in the viewport.  Drag with the
left mouse button to turn it to any angle, use the wheel to zoom, and tick the
"Automatikus forgatás" box (or press T) to let it spin by itself.  A category
bar and a list on the left walk through every weapon, armour, shield, thrown
weapon, potion, scroll, key, food and trap.  Gear has four buttons (Sima, +1,
+2, +3, also the keys 0-3) that show how its upgraded model looks.

Usage
-----
    python helper/item_viewer.py
    python helper/item_viewer.py --check     # headless mesh audit
    python main.py --item-viewer
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

from game.data.crown import ARMOR_NAMES as HERO_ARMOR  # noqa: E402
from game.data.items import (  # noqa: E402
    ARMORS, CONSUMABLES, KEYS, POTION_KEYS, SCROLL_KEYS, SHIELDS,
    THROWN_WEAPONS, UNIQUE_GEAR_LOOKS, UNIQUE_LOOKS, WEAPONS, item_visual,
)
from game.data.traps import TRAP_TYPES, trap_color  # noqa: E402
from game.render3d.geometry import shade  # noqa: E402
from game.render3d.models import build_model, generic_item_mesh  # noqa: E402

WINDOW_W, WINDOW_H = 1280, 800
HEADER_H = 62
TABS_Y = 66
TABS_H = 34
BODY_Y = 108
LIST_W = 310
ROW_H = 23

BG = (14, 13, 12)
PANEL = (24, 22, 20)
PANEL_EDGE = (92, 78, 52)
TEXT = (228, 218, 198)
MUTED = (150, 140, 126)
ACCENT = (226, 186, 92)
ACTIVE = (72, 58, 36)
LIGHT = (0.42, -0.58, 0.72)
# One model unit is this many pixels for every item, so a dagger stays visibly
# shorter than a trident.  The scale is only reduced to keep the widest or
# tallest model inside the viewport, never raised per item.
ITEM_PIXELS_PER_UNIT = 440.0
#: The looks of a piece of gear: plain and the three upgraded ones.
LOOKS = ("Sima", "+1", "+2", "+3")


def has_looks(key: str) -> bool:
    """Gear whose model changes with its upgrades (legendary pieces do not)."""
    return (key in WEAPONS and key not in UNIQUE_LOOKS) or (
        (key in ARMORS or key in SHIELDS) and key not in UNIQUE_GEAR_LOOKS)


def sprite_of(entry: dict, look: int) -> str:
    return f"{entry['sprite']}@{look}" if look and has_looks(entry["key"]) else entry["sprite"]


def _gear_label(key: str, table, suffix: str = "") -> str:
    item = table[key]
    return f"{item.name}{suffix}"


def _weapon_stats(key: str) -> str:
    """The one-line stat row the wiki table gives each thrown weapon."""
    weapon = WEAPONS[key]
    strength = weapon.str_req if weapon.str_req else "–"
    uses = f"{weapon.durability} dobás" if weapon.durability else "végtelen"
    reach = f"{weapon.reach:g}".replace(".", ",")
    return (f"Tier {weapon.tier}  ·  STR {strength}  ·  "
            f"{uses}  ·  {reach} csempe")


def _build_catalog() -> list[tuple[str, list[dict]]]:
    """Return ``(category, entries)`` covering every item in the game."""
    weapons = [key for key in WEAPONS if key not in THROWN_WEAPONS]
    entries: list[tuple[str, list[dict]]] = [
        ("Fegyverek", [
            {"key": key, "label": _gear_label(key, WEAPONS),
             "sprite": item_visual(key), "color": WEAPONS[key].color,
             "desc": WEAPONS[key].description}
            for key in weapons
        ]),
        # Thrown weapons read as the wiki's ladder: tier first, then by name.
        ("Dobófegyverek", [
            {"key": key, "label": _gear_label(key, WEAPONS),
             "sprite": item_visual(key), "color": WEAPONS[key].color,
             "desc": WEAPONS[key].description, "stats": _weapon_stats(key)}
            for key in sorted((key for key in THROWN_WEAPONS if key in WEAPONS),
                              key=lambda name: (WEAPONS[name].tier,
                                                WEAPONS[name].name))
        ]),
        ("Páncélok", [
            {"key": key, "label": _gear_label(key, ARMORS),
             "sprite": item_visual(key), "color": ARMORS[key].color,
             "desc": ARMORS[key].description}
            for key in ARMORS
        ]),
        ("Pajzsok", [
            {"key": key, "label": _gear_label(key, SHIELDS),
             "sprite": item_visual(key), "color": SHIELDS[key].color,
             "desc": SHIELDS[key].description}
            for key in SHIELDS
        ]),
        ("Italok", [
            {"key": key, "label": CONSUMABLES[key].name,
             "sprite": item_visual(key), "color": CONSUMABLES[key].color,
             "desc": CONSUMABLES[key].description}
            for key in POTION_KEYS
        ]),
        ("Tekercsek", [
            {"key": key, "label": CONSUMABLES[key].name,
             "sprite": item_visual(key), "color": CONSUMABLES[key].color,
             "desc": CONSUMABLES[key].description}
            for key in SCROLL_KEYS
        ]),
        ("Egyéb tárgyak", [
            {"key": key, "label": CONSUMABLES[key].name,
             "sprite": item_visual(key), "color": CONSUMABLES[key].color,
             "desc": CONSUMABLES[key].description}
            for key in CONSUMABLES
            if key not in POTION_KEYS and key not in SCROLL_KEYS
        ]),
        ("Kulcsok", [
            {"key": key, "label": KEYS[key].name,
             "sprite": item_visual(key), "color": KEYS[key].color,
             "desc": KEYS[key].description}
            for key in KEYS
        ]),
        ("Hősi páncélok", [
            {"key": f"hero_{kind}", "label": label, "sprite": f"item_hero_{kind}",
             "color": (200, 170, 90), "desc": "A Törp Király koronája alakítja ilyenné a viselt páncélt."}
            for kind, label in HERO_ARMOR.items()
        ]),
        ("Csapdák", [
            {"key": key, "label": TRAP_TYPES[key].name,
             "sprite": f"trap_{key}", "color": trap_color(key),
             "desc": (f"{TRAP_TYPES[key].description} Kezdő szint: "
                      f"{TRAP_TYPES[key].min_depth}.")}
            for key in TRAP_TYPES
        ]),
    ]
    return [(name, items) for name, items in entries if items]


def _wrap(text: str, font, width: int) -> list[str]:
    words = str(text).split()
    lines: list[str] = []
    line = ""
    for word in words:
        candidate = f"{line} {word}".strip()
        if font.size(candidate)[0] <= width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


LOOK_KEYS = {getattr(pygame, f"K_{pad}{n}"): n for pad in ("", "KP") for n in range(len(LOOKS))}


class ItemViewer:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Shattered Baldurs' Dungeon - Tárgynéző")
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()
        self.font_small = pygame.font.SysFont("consolas", 14)
        self.font = pygame.font.SysFont("consolas", 17)
        self.font_big = pygame.font.SysFont("consolas", 24, bold=True)
        self.catalog = _build_catalog()
        self.category = 0
        self.index = 0
        self.yaw = 0.6
        self.pitch = 0.34
        self.zoom = 1.0
        self.spin = True
        self.dragging = False
        self.drag_pos = (0, 0)
        self.category_rects: list[tuple[pygame.Rect, int]] = []
        self.item_rects: list[tuple[pygame.Rect, int]] = []
        self.checkbox_rect = pygame.Rect(0, 0, 0, 0)
        self.list_scroll = 0
        self.look = 0                   # kept while stepping through the gear
        self.look_rects: list[tuple[pygame.Rect, int]] = []

    # ------------------------------------------------------------------ state
    @property
    def entries(self) -> list[dict]:
        return self.catalog[self.category][1]

    @property
    def current(self) -> dict:
        return self.entries[self.index % len(self.entries)]

    def _select_category(self, index: int) -> None:
        if 0 <= index < len(self.catalog):
            self.category = index
            self.index = 0
            self.list_scroll = 0

    def _step_item(self, delta: int) -> None:
        self.index = (self.index + delta) % len(self.entries)

    def _step_category(self, delta: int) -> None:
        self._select_category((self.category + delta) % len(self.catalog))

    # ----------------------------------------------------------------- event
    def handle(self, event) -> bool:
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self._step_item(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._step_item(1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._step_category(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._step_category(1)
            elif event.key in LOOK_KEYS:
                self.look = LOOK_KEYS[event.key]
            elif event.key == pygame.K_t:
                self.spin = not self.spin
            elif event.key == pygame.K_r:
                self.yaw, self.pitch, self.zoom = 0.6, 0.34, 1.0
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                pos = event.pos
                if self.checkbox_rect.collidepoint(pos):
                    self.spin = not self.spin
                    return True
                for rect, number in self.look_rects:
                    if rect.collidepoint(pos):
                        self.look = number
                        return True
                for rect, number in self.category_rects:
                    if rect.collidepoint(pos):
                        self._select_category(number)
                        return True
                for rect, number in self.item_rects:
                    if rect.collidepoint(pos):
                        self.index = number
                        return True
                if pos[0] >= LIST_W and pos[1] >= BODY_Y:
                    self.dragging = True
                    self.drag_pos = pos
            elif event.button == 4:
                if event.pos[0] < LIST_W:
                    self.list_scroll = max(0, self.list_scroll - 3)
                else:
                    self.zoom = min(3.2, self.zoom * 1.12)
            elif event.button == 5:
                if event.pos[0] < LIST_W:
                    self.list_scroll += 3
                else:
                    self.zoom = max(0.35, self.zoom / 1.12)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            dx = event.pos[0] - self.drag_pos[0]
            dy = event.pos[1] - self.drag_pos[1]
            self.yaw += dx * 0.012
            self.pitch = max(-1.35, min(1.35, self.pitch - dy * 0.010))
            self.drag_pos = event.pos
        return True

    # ------------------------------------------------------------------ draw
    def draw(self, dt: float) -> None:
        if self.spin and not self.dragging:
            self.yaw += dt * 0.65
        screen = self.screen
        screen.fill(BG)

        entry = self.current
        title = self.font_big.render("TÁRGYNÉZŐ", True, ACCENT)
        screen.blit(title, (20, 14))
        subtitle = self.font.render(
            f"{self.catalog[self.category][0]}  ·  {self.index + 1}/{len(self.entries)}",
            True, MUTED)
        screen.blit(subtitle, (20, 40))
        look = self.look if has_looks(entry["key"]) else 0
        name = self.font_big.render(entry["label"] + (f" +{look}" if look else ""), True, TEXT)
        screen.blit(name, (WINDOW_W - name.get_width() - 22, 18))
        if entry.get("stats"):
            stats = self.font_small.render(entry["stats"], True, ACCENT)
            screen.blit(stats, (WINDOW_W - stats.get_width() - 22, 46))

        # Category tabs.
        self.category_rects = []
        x = 14
        for number, (label, items_) in enumerate(self.catalog):
            width = self.font_small.size(f"{label} ({len(items_)})")[0] + 20
            rect = pygame.Rect(x, TABS_Y, width, TABS_H)
            active = number == self.category
            pygame.draw.rect(screen, ACTIVE if active else PANEL, rect, border_radius=5)
            pygame.draw.rect(screen, ACCENT if active else PANEL_EDGE, rect, 1,
                             border_radius=5)
            text = self.font_small.render(f"{label} ({len(items_)})", True,
                                          ACCENT if active else TEXT)
            screen.blit(text, (rect.x + (rect.width - text.get_width()) // 2,
                               rect.y + (rect.height - text.get_height()) // 2))
            self.category_rects.append((rect, number))
            x += width + 6

        # Item list, two columns.
        list_rect = pygame.Rect(0, BODY_Y, LIST_W, WINDOW_H - BODY_Y)
        pygame.draw.rect(screen, PANEL, list_rect)
        pygame.draw.line(screen, PANEL_EDGE, (LIST_W, BODY_Y), (LIST_W, WINDOW_H), 1)
        rows = max(1, (WINDOW_H - BODY_Y - 20) // ROW_H)
        per_column = rows
        visible = per_column * 2
        max_scroll = max(0, len(self.entries) - visible)
        self.list_scroll = max(0, min(max_scroll, self.list_scroll))
        self.item_rects = []
        for number in range(visible):
            source = number + self.list_scroll
            if source >= len(self.entries):
                break
            col = number // per_column
            row = number % per_column
            rect = pygame.Rect(12 + col * 148, BODY_Y + 8 + row * ROW_H, 140, ROW_H - 2)
            active = source == self.index
            if active:
                pygame.draw.rect(screen, ACTIVE, rect, border_radius=3)
            label = self.entries[source]["label"]
            text = self.font_small.render(label, True, ACCENT if active else TEXT)
            if text.get_width() > rect.width - 8:
                cut = label
                while cut and self.font_small.size(cut + "…")[0] > rect.width - 8:
                    cut = cut[:-1]
                text = self.font_small.render(cut + "…", True,
                                              ACCENT if active else TEXT)
            screen.blit(text, (rect.x + 4, rect.y + 3))
            self.item_rects.append((rect, source))
        if max_scroll:
            hint = self.font_small.render("görgess a listán", True, MUTED)
            screen.blit(hint, (12, WINDOW_H - 18))

        # Viewport.
        view = pygame.Rect(LIST_W, BODY_Y, WINDOW_W - LIST_W, WINDOW_H - BODY_Y)
        pygame.draw.rect(screen, (18, 17, 16), view)
        self._draw_mesh(view, entry)

        # Description and controls.
        desc_lines = _wrap(entry["desc"], self.font_small, view.width - 52)[:3]
        for line_no, line in enumerate(desc_lines):
            text = self.font_small.render(line, True, MUTED)
            screen.blit(text, (view.x + 26, view.y + 18 + line_no * 19))

        # Plain or upgraded: only for gear that changes its look.
        self.look_rects = []
        if has_looks(entry["key"]):
            x = view.right - 26 - 4 * 74 + 8
            for number, label in enumerate(LOOKS):
                rect = pygame.Rect(x + number * 74, view.bottom - 74, 66, 30)
                active = number == self.look
                pygame.draw.rect(screen, ACTIVE if active else (30, 27, 24), rect, border_radius=5)
                pygame.draw.rect(screen, ACCENT if active else PANEL_EDGE, rect, 2 if active else 1,
                                 border_radius=5)
                text = self.font.render(label, True, ACCENT if active else TEXT)
                screen.blit(text, text.get_rect(center=rect.center))
                self.look_rects.append((rect, number))
        elif entry["key"] in WEAPONS or entry["key"] in ARMORS or entry["key"] in SHIELDS:
            text = self.font_small.render("Egyedi darab: fejlesztve is ugyanilyen.", True, MUTED)
            screen.blit(text, (view.right - 26 - text.get_width(), view.bottom - 68))

        self.checkbox_rect = pygame.Rect(view.x + 26, view.bottom - 72, 220, 26)
        pygame.draw.rect(screen, (30, 27, 24), self.checkbox_rect, border_radius=4)
        box = pygame.Rect(self.checkbox_rect.x + 5, self.checkbox_rect.y + 4, 18, 18)
        pygame.draw.rect(screen, TEXT, box, 1, border_radius=2)
        if self.spin:
            pygame.draw.line(screen, ACCENT, (box.x + 3, box.y + 9),
                             (box.x + 7, box.y + 14), 3)
            pygame.draw.line(screen, ACCENT, (box.x + 7, box.y + 14),
                             (box.x + 15, box.y + 4), 3)
        check_label = self.font_small.render("Automatikus forgatás", True, TEXT)
        screen.blit(check_label, (box.right + 8, box.y))

        help_text = ("Húzás, T: forgatás  ·  Görgő: nagyítás  ·  ←/→ tárgy  ·  "
                     "↑/↓ kategória  ·  0–3: fejlesztés  ·  R: alap")
        help_surface = self.font_small.render(help_text, True, MUTED)
        screen.blit(help_surface, (view.x + 26, view.bottom - 32))

        pygame.display.flip()

    def _draw_mesh(self, view: pygame.Rect, entry: dict) -> None:
        mesh = build_model(sprite_of(entry, self.look), tuple(entry["color"]))
        screen = self.screen
        rotated: list[tuple[float, float, float]] = []
        ca, sa = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        for x, y, z in mesh.vertices:
            rx = x * ca - y * sa
            ry = x * sa + y * ca
            rotated.append((rx, ry, z))
        projected: list[tuple[float, float, float]] = []
        for rx, ry, z in rotated:
            sx = rx
            sy = ry * sp - z * cp
            depth = ry * cp + z * sp
            projected.append((sx, sy, depth))
        min_x = min(p[0] for p in projected)
        max_x = max(p[0] for p in projected)
        min_y = min(p[1] for p in projected)
        max_y = max(p[1] for p in projected)
        span_x = max(1e-4, max_x - min_x)
        span_y = max(1e-4, max_y - min_y)
        area_w = view.width - 120
        area_h = view.height - 150
        # Relative sizes: one model unit keeps the same pixel size for every
        # item, so a dagger is visibly shorter than a trident.  Long or wide
        # weapons (spear, trident, boomerang, hammer) shrink just enough to fit
        # instead of being cut off at the top or the sides.
        scale = ITEM_PIXELS_PER_UNIT * self.zoom
        if span_x * scale > area_w:
            scale = area_w / span_x
        if span_y * scale > area_h:
            scale = area_h / span_y
        mid_x = (min_x + max_x) * 0.5
        mid_y = (min_y + max_y) * 0.5
        center_x = view.centerx
        center_y = view.y + 90 + area_h * 0.48

        def project_point(point) -> tuple[int, int]:
            return (int(center_x + (point[0] - mid_x) * scale),
                    int(center_y + (point[1] - mid_y) * scale))

        # Soft contact shadow under the object.
        bottom = project_point((mid_x, max_y, 0.0))[1]
        shadow = pygame.Surface((view.width, view.height), pygame.SRCALPHA)
        radius = int(min(area_w, area_h) * 0.24 * self.zoom)
        pygame.draw.ellipse(shadow, (0, 0, 0, 78),
                            (center_x - radius, bottom - radius // 4,
                             radius * 2, radius // 2))
        screen.blit(shadow, (0, 0))

        faces = []
        for face in mesh.faces:
            if len(face.indices) < 3:
                continue
            verts = [rotated[i] for i in face.indices]
            ax, ay, az = verts[0]
            bx, by, bz = verts[1]
            cx2, cy2, cz2 = verts[2]
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = cx2 - ax, cy2 - ay, cz2 - az
            nx = uy * vz - uz * vy
            ny = uz * vx - ux * vz
            nz = ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = nx / length, ny / length, nz / length
            facing = abs(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2])
            factor = 0.52 + 0.62 * facing
            if face.glow:
                factor += face.glow * 0.55
            depth = sum(projected[i][2] for i in face.indices) / len(face.indices)
            points = [project_point(projected[i]) for i in face.indices]
            faces.append((depth, shade(face.color, min(1.7, factor)), points))
        faces.sort(key=lambda item_: item_[0], reverse=True)
        for _depth, color, points in faces:
            pygame.draw.polygon(screen, (12, 10, 9), points)
            pygame.draw.polygon(screen, color, points)


def _mesh_signature(mesh) -> tuple[int, float, float, float]:
    """Face count and bounding box: enough to spot two identical models."""
    xs = [vertex[0] for vertex in mesh.vertices]
    ys = [vertex[1] for vertex in mesh.vertices]
    zs = [vertex[2] for vertex in mesh.vertices]
    return (len(mesh.faces), round(max(xs) - min(xs), 3),
            round(max(ys) - min(ys), 3), round(max(zs) - min(zs), 3))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Item and trap 3D viewer")
    parser.add_argument("--check", action="store_true",
                        help="build every mesh headlessly and report it")
    args = parser.parse_args(argv)

    catalog = _build_catalog()
    if args.check:
        total = looks = 0
        failed = []
        # A model that cannot be built falls back to one generic weapon or to
        # the humanoid silhouette; both must be reported, not counted as OK.
        generic = _mesh_signature(generic_item_mesh())
        humanoid = _mesh_signature(build_model("__no_such_model__"))
        for category, entries in catalog:
            for entry in entries:
                try:
                    mesh = build_model(entry["sprite"], tuple(entry["color"]))
                    if not mesh.vertices or not mesh.faces:
                        failed.append(f"{category}/{entry['key']}")
                    elif _mesh_signature(mesh) == generic:
                        failed.append(f"{category}/{entry['key']}: "
                                      "általános fegyvermodellre esett vissza")
                    elif _mesh_signature(mesh) == humanoid:
                        failed.append(f"{category}/{entry['key']}: "
                                      "emberszerű tartalékmodellre esett vissza")
                    for look in range(1, len(LOOKS)) if has_looks(entry["key"]) else ():
                        dressed = build_model(sprite_of(entry, look), tuple(entry["color"]))
                        looks += 1
                        if not dressed.faces or [f.color for f in dressed.faces] == [f.color for f in mesh.faces]:
                            failed.append(f"{category}/{entry['key']} +{look}: nem különbözik a simától")
                except Exception as exc:  # pragma: no cover - diagnostic path
                    failed.append(f"{category}/{entry['key']}: {exc}")
                total += 1
        print(f"Tárgynéző: {len(catalog)} kategória, {total} tárgy, {looks} fejlesztett modell.")
        if failed:
            print("Hibás modellek:")
            for line in failed:
                print("  -", line)
            return 1
        print("Minden modell ép.")
        return 0

    viewer = ItemViewer()
    running = True
    while running:
        dt = min(0.05, viewer.clock.tick(60) / 1000.0)
        for event in pygame.event.get():
            if not viewer.handle(event):
                running = False
                break
        if running:
            viewer.draw(dt)
    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
