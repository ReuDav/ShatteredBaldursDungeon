"""Standalone 3D viewer for every enemy, boss and NPC in the game.

The fourth viewer executable.  It uses the same real game meshes as the
dungeon renderer: every bestiary monster, the five bosses (Goo, Tengu,
DM-300, the Dwarf King and Yog-Dzewa), the bosses' own parts (the four fists
and the energy crystals) and the merchant NPC.

Drag with the left mouse button to turn the model to any angle, use the wheel
to zoom, press 1-5 for preset views, and toggle the pedestal, shadow, hitbox
ring and ground grid with P / B / H / G.

Usage
-----
    python helper/entity_viewer.py
    python helper/entity_viewer.py --check     # headless mesh audit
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

from game.render3d.geometry import shade  # noqa: E402
from game.render3d.models import build_model  # noqa: E402

WINDOW_W, WINDOW_H = 1280, 800
TABS_Y = 66
TABS_H = 34
BODY_Y = 108
LIST_W = 330
ROW_H = 23

BG = (12, 12, 15)
PANEL = (22, 22, 28)
PANEL_EDGE = (86, 72, 96)
TEXT = (228, 220, 214)
MUTED = (150, 142, 140)
ACCENT = (228, 176, 92)
ACTIVE = (64, 48, 60)
LIGHT = (0.42, -0.58, 0.72)

# Preset camera angles: (yaw, pitch), named for the toolbar.
PRESETS = (
    ("Elöl", 0.0, 0.28),
    ("Oldal", math.pi / 2, 0.30),
    ("Hátul", math.pi, 0.28),
    ("3/4", 0.6, 0.34),
    ("Felül", 0.4, 1.20),
)


def _entry(key, label, sprite, color, radius, stats) -> dict:
    return {"key": key, "label": label, "sprite": sprite,
            "color": tuple(color), "radius": radius, "stats": stats}


def _build_catalog() -> list[tuple[str, list[dict]]]:
    """Return ``(category, entries)`` covering bosses, monsters and the NPC."""
    from game.bosses import spawn_boss
    from game.bosses.dm300 import Crystal
    from game.bosses.yog_dzewa import FIST_CLASSES
    from game.data.bestiary import TEMPLATES

    bosses: list[dict] = []
    for key, floor in (("goo", 5), ("tengu", 10), ("dm300", 15),
                       ("dwarf_king", 20), ("yog_dzewa", 26)):
        boss = spawn_boss(key, 0.0, 0.0, floor)
        bosses.append(_entry(
            key, boss.name, boss.sprite, boss.color, boss.radius,
            f"BOSS · {boss.max_hp} HP · AC {boss.ac} · {boss.speed:g} sebzés"))

    parts: list[dict] = []
    for name, cls in FIST_CLASSES.items():
        fist = cls(0.0, 0.0, 26)
        parts.append(_entry(
            f"fist_{name}", fist.display_name, fist.fist_key, fist.color,
            fist.radius,
            f"BOSS RÉSZ · {fist.max_hp} HP · AC {fist.ac} szint 26"))
    crystal = Crystal(0.0, 0.0, 0, 15)
    parts.append(_entry(
        "crystal", crystal.name, crystal.sprite, crystal.color,
        crystal.radius, f"BOSS RÉSZ · {crystal.max_hp} HP · AC {crystal.ac}"))

    monsters: list[dict] = []
    for key, template in TEMPLATES.items():
        monsters.append(_entry(
            key, template.name, template.sprite, template.color,
            max(6, int(11 * template.scale)),
            f"{template.hp} HP · AC {template.ac} · {template.speed:g} sebzés"))

    npcs = [_entry(
        "shopkeeper", "Boltos", "shopkeeper", (100, 88, 120), 12,
        "NPC · kereskedő · 6. / 11. / 16. / 21. szint")]

    return [("Bossok", bosses), ("Boss részek", parts),
            ("Ellenségek", monsters), ("NPC-k", npcs)]


class EntityViewer:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Shattered Baldurs' Dungeon - Ellenségnéző")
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
        self.show_shadow = True
        self.show_pedestal = True
        self.show_hitbox = True
        self.show_grid = True
        self.dragging = False
        self.drag_pos = (0, 0)
        self.category_rects: list[tuple[pygame.Rect, int]] = []
        self.entity_rects: list[tuple[pygame.Rect, int]] = []
        self.preset_rects: list[tuple[pygame.Rect, int]] = []
        self.checkbox_rect = pygame.Rect(0, 0, 0, 0)
        self.list_scroll = 0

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

    def _step_entity(self, delta: int) -> None:
        self.index = (self.index + delta) % len(self.entries)

    def _step_category(self, delta: int) -> None:
        self._select_category((self.category + delta) % len(self.catalog))

    def _apply_preset(self, index: int) -> None:
        _name, yaw, pitch = PRESETS[index % len(PRESETS)]
        self.yaw, self.pitch = yaw, pitch
        self.spin = False

    # ----------------------------------------------------------------- event
    def handle(self, event) -> bool:
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self._step_entity(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._step_entity(1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._step_category(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._step_category(1)
            elif event.key == pygame.K_t:
                self.spin = not self.spin
            elif event.key == pygame.K_r:
                self.yaw, self.pitch, self.zoom = 0.6, 0.34, 1.0
            elif event.key == pygame.K_g:
                self.show_grid = not self.show_grid
            elif event.key == pygame.K_h:
                self.show_hitbox = not self.show_hitbox
            elif event.key == pygame.K_p:
                self.show_pedestal = not self.show_pedestal
            elif event.key == pygame.K_b:
                self.show_shadow = not self.show_shadow
            elif pygame.K_1 <= event.key <= pygame.K_5:
                self._apply_preset(event.key - pygame.K_1)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                pos = event.pos
                if self.checkbox_rect.collidepoint(pos):
                    self.spin = not self.spin
                    return True
                for rect, number in self.preset_rects:
                    if rect.collidepoint(pos):
                        self._apply_preset(number)
                        return True
                for rect, number in self.category_rects:
                    if rect.collidepoint(pos):
                        self._select_category(number)
                        return True
                for rect, number in self.entity_rects:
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
                    self.zoom = min(3.5, self.zoom * 1.12)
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
            self.yaw += dt * 0.6
        screen = self.screen
        screen.fill(BG)

        entry = self.current
        title = self.font_big.render("ELLENSÉGNÉZŐ", True, ACCENT)
        screen.blit(title, (20, 14))
        subtitle = self.font.render(
            f"{self.catalog[self.category][0]}  ·  {self.index + 1}/{len(self.entries)}",
            True, MUTED)
        screen.blit(subtitle, (20, 40))
        name = self.font_big.render(entry["label"], True, TEXT)
        screen.blit(name, (WINDOW_W - name.get_width() - 22, 18))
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

        # Entity list, two columns.
        list_rect = pygame.Rect(0, BODY_Y, LIST_W, WINDOW_H - BODY_Y)
        pygame.draw.rect(screen, PANEL, list_rect)
        pygame.draw.line(screen, PANEL_EDGE, (LIST_W, BODY_Y), (LIST_W, WINDOW_H), 1)
        rows = max(1, (WINDOW_H - BODY_Y - 20) // ROW_H)
        visible = rows * 2
        max_scroll = max(0, len(self.entries) - visible)
        self.list_scroll = max(0, min(max_scroll, self.list_scroll))
        self.entity_rects = []
        for number in range(visible):
            source = number + self.list_scroll
            if source >= len(self.entries):
                break
            col = number // rows
            row = number % rows
            rect = pygame.Rect(12 + col * 156, BODY_Y + 8 + row * ROW_H, 148, ROW_H - 2)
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
            self.entity_rects.append((rect, source))
        if max_scroll:
            hint = self.font_small.render("görgess a listán", True, MUTED)
            screen.blit(hint, (12, WINDOW_H - 18))

        # Viewport.
        view = pygame.Rect(LIST_W, BODY_Y, WINDOW_W - LIST_W, WINDOW_H - BODY_Y)
        pygame.draw.rect(screen, (16, 16, 20), view)
        self._draw_mesh(view, entry)

        # View presets.
        self.preset_rects = []
        px = view.x + 26
        for number, (label, _yaw, _pitch) in enumerate(PRESETS):
            rect = pygame.Rect(px, view.y + 58, 78, 24)
            pygame.draw.rect(screen, PANEL, rect, border_radius=4)
            pygame.draw.rect(screen, PANEL_EDGE, rect, 1, border_radius=4)
            text = self.font_small.render(f"{number + 1} {label}", True, TEXT)
            screen.blit(text, (rect.x + (rect.width - text.get_width()) // 2,
                               rect.y + (rect.height - text.get_height()) // 2))
            self.preset_rects.append((rect, number))
            px += 84

        self.checkbox_rect = pygame.Rect(view.x + 26, view.bottom - 74, 250, 26)
        pygame.draw.rect(screen, (26, 24, 30), self.checkbox_rect, border_radius=4)
        box = pygame.Rect(self.checkbox_rect.x + 5, self.checkbox_rect.y + 4, 18, 18)
        pygame.draw.rect(screen, TEXT, box, 1, border_radius=2)
        if self.spin:
            pygame.draw.line(screen, ACCENT, (box.x + 3, box.y + 9),
                             (box.x + 7, box.y + 14), 3)
            pygame.draw.line(screen, ACCENT, (box.x + 7, box.y + 14),
                             (box.x + 15, box.y + 4), 3)
        check_label = self.font_small.render("Automatikus forgatás", True, TEXT)
        screen.blit(check_label, (box.right + 8, box.y))

        toggles = (f"Talapzat {'be' if self.show_pedestal else 'ki'} · "
                   f"Árnyék {'be' if self.show_shadow else 'ki'} · "
                   f"Hitbox {'be' if self.show_hitbox else 'ki'} · "
                   f"Rács {'be' if self.show_grid else 'ki'}")
        toggle_text = self.font_small.render(toggles, True, MUTED)
        screen.blit(toggle_text, (view.x + 26, view.bottom - 44))

        help_text = ("Húzás: forgatás · Görgő: nagyítás · ←/→ entitás · "
                     "↑/↓ kategória · P/B/H/G kapcsolók · 1-5 nézet · R alap · Esc")
        help_surface = self.font_small.render(help_text, True, MUTED)
        screen.blit(help_surface, (view.x + 26, view.bottom - 22))

        pygame.display.flip()

    def _draw_mesh(self, view: pygame.Rect, entry: dict) -> None:
        mesh = build_model(entry["sprite"], tuple(entry["color"]))
        screen = self.screen
        ca, sa = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)

        def transform(point):
            x, y, z = point
            rx = x * ca - y * sa
            ry = x * sa + y * ca
            return rx, ry * sp - z * cp, ry * cp + z * sp

        rotated = [transform(vertex) for vertex in mesh.vertices]
        projected = [(p[0], p[1], p[2]) for p in rotated]
        min_x = min(p[0] for p in projected)
        max_x = max(p[0] for p in projected)
        min_y = min(p[1] for p in projected)
        max_y = max(p[1] for p in projected)
        span_x = max(1e-4, max_x - min_x)
        span_y = max(1e-4, max_y - min_y)
        area_w = view.width - 150
        area_h = view.height - 210
        # Every model is fitted to the viewport, so a huge boss (Yog-Dzewa,
        # DM-300) and the merchant are both fully visible.
        # One model unit is 320 px at 100% zoom (same idea as the item
        # viewer); the scale is only reduced to keep the whole model inside.
        scale = 320.0 * self.zoom
        if span_x * scale > area_w:
            scale = area_w / span_x
        if span_y * scale > area_h:
            scale = area_h / span_y
        mid_x = (min_x + max_x) * 0.5
        mid_y = (min_y + max_y) * 0.5
        center_x = view.centerx
        center_y = view.y + 150 + area_h * 0.45

        def project_point(point) -> tuple[int, int]:
            return (int(center_x + (point[0] - mid_x) * scale),
                    int(center_y + (point[1] - mid_y) * scale))

        base_x, base_y = project_point((mid_x, max_y, 0.0))
        # Ground grid / pedestal ring drawn around the model's own footprint.
        radius_units = max(0.30, float(entry.get("radius", 12)) / 32.0)
        ring_points = []
        for step in range(25):
            angle = math.tau * step / 24
            point = transform((math.cos(angle) * radius_units,
                               math.sin(angle) * radius_units, 0.0))
            ring_points.append(project_point(point))
        if self.show_grid:
            for ring_scale, alpha in ((1.0, 70), (1.8, 42), (2.6, 26)):
                layer = pygame.Surface((view.width, view.height), pygame.SRCALPHA)
                pts = []
                for step in range(33):
                    angle = math.tau * step / 32
                    point = transform((math.cos(angle) * radius_units * ring_scale,
                                       math.sin(angle) * radius_units * ring_scale,
                                       0.0))
                    px, py = project_point(point)
                    pts.append((px, py))
                if len(pts) >= 3:
                    pygame.draw.lines(layer, (150, 138, 190, alpha), True, pts, 1)
                screen.blit(layer, (0, 0))
        if self.show_pedestal:
            if len(ring_points) >= 3:
                pygame.draw.polygon(screen, (44, 40, 48), ring_points)
                pygame.draw.lines(screen, (120, 104, 84), True, ring_points, 2)
        if self.show_shadow:
            radius = int(min(area_w, area_h) * 0.24 * self.zoom)
            shadow = pygame.Surface((view.width, view.height), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (0, 0, 0, 78),
                                (base_x - radius, base_y - radius // 4,
                                 radius * 2, radius // 2))
            screen.blit(shadow, (0, 0))
        if self.show_hitbox and len(ring_points) >= 3:
            pygame.draw.lines(screen, (196, 88, 88), True, ring_points, 2)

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
            pygame.draw.polygon(screen, (10, 9, 12), points)
            pygame.draw.polygon(screen, color, points)


def _mesh_signature(mesh) -> tuple[int, float, float, float]:
    xs = [vertex[0] for vertex in mesh.vertices]
    ys = [vertex[1] for vertex in mesh.vertices]
    zs = [vertex[2] for vertex in mesh.vertices]
    return (len(mesh.faces), round(max(xs) - min(xs), 3),
            round(max(ys) - min(ys), 3), round(max(zs) - min(zs), 3))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Enemy, boss and NPC 3D viewer")
    parser.add_argument("--check", action="store_true",
                        help="build every mesh headlessly and report it")
    args = parser.parse_args(argv)

    catalog = _build_catalog()
    if args.check:
        total = 0
        failed = []
        humanoid = _mesh_signature(build_model("__no_such_model__"))
        for category, entries in catalog:
            for entry in entries:
                try:
                    mesh = build_model(entry["sprite"], tuple(entry["color"]))
                    if not mesh.vertices or not mesh.faces:
                        failed.append(f"{category}/{entry['key']}")
                    elif _mesh_signature(mesh) == humanoid:
                        failed.append(f"{category}/{entry['key']}: "
                                      "emberszerű tartalékmodellre esett vissza")
                except Exception as exc:  # pragma: no cover - diagnostic path
                    failed.append(f"{category}/{entry['key']}: {exc}")
                total += 1
        print(f"Ellenségnéző: {len(catalog)} kategória, {total} modell.")
        if failed:
            print("Hibás modellek:")
            for line in failed:
                print("  -", line)
            return 1
        print("Minden modell ép.")
        return 0

    viewer = EntityViewer()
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
