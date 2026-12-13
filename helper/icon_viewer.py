"""Standalone shortcut-icon viewer for every item in the game.

The window shows exactly the icon the ``1-6`` quick bar and the inventory draw:
each cell calls the game's own ``resolve_shortcut_icon`` and the shared 3D item
preview, so a missing or fallback icon is visible here first.  A grid filter
(category + search), paging with a ``1/N`` marker, a detail view at shortcut and
enlarged sizes, and state-overlay tests (+level, curse, quantity, chaos 30 s)
make it easy to audit the whole item shelf.

Usage
-----
    python helper/icon_viewer.py
    python main.py --icon-viewer
    python helper/icon_viewer.py --check     # headless icon audit
    icon_viewer.exe --check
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

from game.data.items import (  # noqa: E402
    ARMORS, CONSUMABLES, KEYS, POTION_KEYS, SCROLL_KEYS, SHIELDS,
    THROWN_WEAPONS, WEAPONS, resolve_shortcut_icon,
)
from game.render3d.models import build_model, has_model  # noqa: E402
from game.render3d.preview import draw_item_preview  # noqa: E402

WINDOW_W, WINDOW_H = 1280, 800
HEADER_H = 62
TABS_Y = 66
TABS_H = 34
BODY_Y = 108
GRID_X = 20
GRID_Y = BODY_Y + 4
COLS, ROWS = 6, 4
CELL_W, CELL_H = 146, 146
CELL_GAP = 6
DETAIL_X = 938
DETAIL_Y = BODY_Y
DETAIL_W = 326
DETAIL_H = 656
PAGER_Y = 722
PER_PAGE = COLS * ROWS

BG = (14, 13, 12)
PANEL = (24, 22, 20)
PANEL_EDGE = (92, 78, 52)
TEXT = (228, 218, 198)
MUTED = (150, 140, 126)
ACCENT = (226, 186, 92)
ACTIVE = (72, 58, 36)
HOVER = (42, 36, 29)
MISSING = (214, 74, 62)
UPGRADE_GREEN = (124, 224, 128)
CURSE_RED = (210, 96, 86)
CHAOS_ORANGE = (238, 158, 76)

CATEGORIES = (
    "Mind", "Fegyverek", "Páncélok", "Dobófegyverek", "Bájitalok",
    "Tekercsek", "Egyéb / Kulcsok / Ételek",
)

# State-overlay test values: (upgrade, curse, quantity, chaos-seconds).
STATE_LABELS = ("+ szint", "Átok", "Mennyiség", "Káosz 30s")


# ---------------------------------------------------------------------------
# Catalog: one entry per item key, using the game's own icon resolver
# ---------------------------------------------------------------------------
def _make_entry(key: str, category: str, name: str) -> dict:
    sprite, tint = resolve_shortcut_icon(key)
    issue = ""
    faces = 0
    if not sprite:
        issue = "nincs sprite"
    elif not has_model(sprite):
        issue = f"nincs saját modell: {sprite}"
    else:
        try:
            mesh = build_model(sprite, tuple(tint))
            faces = len(mesh.faces)
            if not mesh.vertices or not faces:
                issue = "üres modell"
        except Exception as exc:  # pragma: no cover - defensive audit path
            issue = f"modell hiba: {exc}"
    if not issue and (len(tint) != 3
                      or not all(isinstance(channel, int) and 0 <= channel <= 255
                                 for channel in tint)):
        issue = f"hibás szín: {tint!r}"
    return {
        "key": key, "name": name, "category": category,
        "sprite": sprite, "tint": tuple(tint), "faces": faces,
        "issue": issue,
    }


def build_catalog() -> list[dict]:
    """Every item the game can put in a slot, once, with its shortcut icon."""
    buckets: dict[str, list[dict]] = {name: [] for name in CATEGORIES[1:]}
    for key, weapon in WEAPONS.items():
        category = "Dobófegyverek" if key in THROWN_WEAPONS else "Fegyverek"
        buckets[category].append(_make_entry(key, category, weapon.name))
    for table in (ARMORS, SHIELDS):
        for key, gear in table.items():
            buckets["Páncélok"].append(_make_entry(key, "Páncélok", gear.name))
    for key, consumable in CONSUMABLES.items():
        if key in POTION_KEYS:
            category = "Bájitalok"
        elif key in SCROLL_KEYS:
            category = "Tekercsek"
        else:
            category = "Egyéb / Kulcsok / Ételek"
        buckets[category].append(_make_entry(key, category, consumable.name))
    for key, key_item in KEYS.items():
        buckets["Egyéb / Kulcsok / Ételek"].append(
            _make_entry(key, "Egyéb / Kulcsok / Ételek", key_item.name))
    entries: list[dict] = []
    for category in CATEGORIES[1:]:
        entries.extend(sorted(buckets[category],
                              key=lambda entry: (entry["name"].lower(),
                                                 entry["key"])))
    return entries


def filter_entries(entries: list[dict], category: str,
                   query: str) -> list[dict]:
    """Category + free-text filter over name, key, sprite and category."""
    needle = (query or "").strip().lower()
    found = []
    for entry in entries:
        if category != "Mind" and entry["category"] != category:
            continue
        if needle:
            haystack = " ".join((entry["name"], entry["key"], entry["sprite"],
                                 entry["category"])).lower()
            if needle not in haystack:
                continue
        found.append(entry)
    return found


def page_count(total: int, per_page: int = PER_PAGE) -> int:
    return max(1, int(math.ceil(total / float(per_page))))


def audit() -> int:
    """Headless check: list the shelf and fail on any missing icon."""
    entries = build_catalog()
    by_category: dict[str, int] = {}
    broken = []
    for entry in entries:
        by_category[entry["category"]] = by_category.get(entry["category"], 0) + 1
        if entry["issue"]:
            broken.append(entry)
    print(f"Összes tárgy: {len(entries)}")
    for category in CATEGORIES[1:]:
        print(f"  {category}: {by_category.get(category, 0)}")
    if broken:
        print(f"HIÁNYZÓ / HIBÁS IKON: {len(broken)}")
        for entry in broken:
            print(f"  {entry['key']}: {entry['issue']}")
        return 1
    print("Minden tárgynak saját shortcut ikonja van.")
    return 0


# ---------------------------------------------------------------------------
# Drawing helpers (shared by the grid and the detail view)
# ---------------------------------------------------------------------------
def draw_state_overlays(surface, rect: pygame.Rect, state: dict,
                        font_small, font_tiny) -> None:
    """The same corner tags the quick bar paints over a shortcut icon."""
    upgrade = int(state.get("upgrade", 0))
    curse = int(state.get("curse", 0))
    quantity = int(state.get("quantity", 1))
    chaos = float(state.get("chaos", 0.0))
    if upgrade:
        label = font_small.render(f"{upgrade:+d}", True, UPGRADE_GREEN)
        surface.blit(label, (rect.right - label.get_width() - 3,
                             rect.bottom - label.get_height() - 1))
    if curse:
        label = font_small.render(f"-{abs(curse)}", True, CURSE_RED)
        y = rect.bottom - label.get_height() - 1
        if upgrade:
            y -= label.get_height() - 1
        surface.blit(label, (rect.right - label.get_width() - 3, y))
    if quantity > 1:
        label = font_small.render(f"x{quantity}", True, TEXT)
        surface.blit(label, (rect.x + 3, rect.bottom - label.get_height() - 1))
    if chaos > 0:
        text = f"{int(round(chaos))}s"
        label = font_tiny.render(text, True, (24, 17, 8))
        chip = pygame.Rect(rect.x + 2, rect.y + 2, label.get_width() + 8,
                           label.get_height() + 4)
        pygame.draw.rect(surface, CHAOS_ORANGE, chip, border_radius=3)
        surface.blit(label, (chip.x + 4, chip.y + 2))


def draw_icon(surface, rect: pygame.Rect, entry: dict, state: dict,
              angle: float, font_small, font_tiny) -> None:
    """One shortcut icon with its warning frame and state tags."""
    pygame.draw.rect(surface, (30, 27, 23), rect)
    if entry["issue"]:
        pygame.draw.rect(surface, MISSING, rect, 3)
        centre = rect.center
        pygame.draw.line(surface, MISSING, (centre[0] - 9, centre[1] - 9),
                         (centre[0] + 9, centre[1] + 9), 3)
        pygame.draw.line(surface, MISSING, (centre[0] + 9, centre[1] - 9),
                         (centre[0] - 9, centre[1] + 9), 3)
        if rect.height >= 64:
            label = font_tiny.render("HIÁNYZÓ IKON", True, MISSING)
            surface.blit(label, (rect.centerx - label.get_width() // 2,
                                 rect.bottom - label.get_height() - 4))
        return
    inner = rect.inflate(-10, -10)
    draw_item_preview(surface, inner, entry["sprite"], entry["tint"], angle)
    draw_state_overlays(surface, rect, state, font_small, font_tiny)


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


class IconViewer:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Shattered Baldurs' Dungeon - Ikonnéző")
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()
        self.font_tiny = pygame.font.SysFont("consolas", 12)
        self.font_small = pygame.font.SysFont("consolas", 14)
        self.font = pygame.font.SysFont("consolas", 17)
        self.font_big = pygame.font.SysFont("consolas", 25, bold=True)
        self.entries = build_catalog()
        self.category = "Mind"
        self.query = ""
        self.search_active = False
        self.page = 0
        self.selected_key = self.entries[0]["key"] if self.entries else ""
        self.state = {"upgrade": 0, "curse": 0, "quantity": 1, "chaos": 0.0}
        self.tab_rects: list[tuple[pygame.Rect, str]] = []
        self.cell_rects: list[tuple[pygame.Rect, dict]] = []
        self.search_rect = pygame.Rect(0, 0, 0, 0)
        self.nav_rects: list[tuple[pygame.Rect, int]] = []
        self.state_rects: list[tuple[pygame.Rect, int]] = []
        self.reset_rect = pygame.Rect(0, 0, 0, 0)

    # ------------------------------------------------------------------ state
    @property
    def filtered(self) -> list[dict]:
        return filter_entries(self.entries, self.category, self.query)

    @property
    def pages(self) -> int:
        return page_count(len(self.filtered))

    @property
    def current(self) -> dict | None:
        for entry in self.entries:
            if entry["key"] == self.selected_key:
                return entry
        filtered = self.filtered
        return filtered[0] if filtered else None

    def _clamp(self) -> None:
        self.page = max(0, min(self.page, self.pages - 1))
        filtered = self.filtered
        if filtered and all(entry["key"] != self.selected_key for entry in filtered):
            self.selected_key = filtered[0]["key"]
        if filtered and not self.selected_key:
            self.selected_key = filtered[0]["key"]

    def _set_category(self, category: str) -> None:
        if category == self.category:
            return
        self.category = category
        self.page = 0
        self._clamp()

    def _set_query(self, query: str) -> None:
        self.query = query
        self.page = 0
        self._clamp()

    def _step_page(self, delta: int) -> None:
        self.page = max(0, min(self.page + delta, self.pages - 1))

    def _on_grid_click(self, index: int) -> None:
        filtered = self.filtered
        position = self.page * PER_PAGE + index
        if 0 <= position < len(filtered):
            self.selected_key = filtered[position]["key"]

    def _cycle_state(self, index: int) -> None:
        if index == 0:
            self.state["upgrade"] = (int(self.state["upgrade"]) + 1) % 21
        elif index == 1:
            self.state["curse"] = 0 if int(self.state["curse"]) <= -3 else \
                int(self.state["curse"]) - 1
        elif index == 2:
            self.state["quantity"] = {1: 2, 2: 5, 5: 10, 10: 1}.get(
                int(self.state["quantity"]), 1)
        elif index == 3:
            self.state["chaos"] = 0.0 if self.state["chaos"] else 30.0

    def _reset_state(self) -> None:
        self.state = {"upgrade": 0, "curse": 0, "quantity": 1, "chaos": 0.0}

    # ----------------------------------------------------------------- events
    def handle(self, event) -> bool:
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.search_active:
                    self.search_active = False
                    return True
                return False
            if self.search_active:
                if event.key == pygame.K_BACKSPACE:
                    self._set_query(self.query[:-1])
                elif event.key == pygame.K_RETURN:
                    self.search_active = False
                elif event.unicode and event.unicode.isprintable():
                    self._set_query(self.query + event.unicode)
                return True
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self._step_page(-1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._step_page(1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                index = (CATEGORIES.index(self.category) - 1) % len(CATEGORIES)
                self._set_category(CATEGORIES[index])
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                index = (CATEGORIES.index(self.category) + 1) % len(CATEGORIES)
                self._set_category(CATEGORIES[index])
            elif pygame.K_1 <= event.key <= pygame.K_7:
                self._set_category(CATEGORIES[event.key - pygame.K_1])
            elif event.unicode and event.unicode.isprintable():
                self.search_active = True
                self._set_query(event.unicode)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            position = event.pos
            if self.search_rect.collidepoint(position):
                self.search_active = True
                return True
            self.search_active = False
            for rect, category in self.tab_rects:
                if rect.collidepoint(position):
                    self._set_category(category)
                    return True
            for index, (rect, _entry) in enumerate(self.cell_rects):
                if rect.collidepoint(position):
                    self._on_grid_click(index)
                    return True
            for rect, delta in self.nav_rects:
                if rect.collidepoint(position):
                    self._step_page(delta)
                    return True
            for rect, index in self.state_rects:
                if rect.collidepoint(position):
                    self._cycle_state(index)
                    return True
            if self.reset_rect.collidepoint(position):
                self._reset_state()
                return True
        if event.type == pygame.MOUSEWHEEL:
            self._step_page(-1 if event.y > 0 else 1)
        return True

    # ------------------------------------------------------------------- draw
    def draw(self) -> None:
        self._clamp()
        screen = self.screen
        screen.fill(BG)
        self._draw_header()
        self._draw_tabs()
        self._draw_grid()
        self._draw_pager()
        self._draw_detail()
        pygame.display.flip()

    def _draw_header(self) -> None:
        screen = self.screen
        pygame.draw.rect(screen, (20, 18, 16), (0, 0, WINDOW_W, HEADER_H))
        pygame.draw.line(screen, PANEL_EDGE, (0, HEADER_H - 1),
                         (WINDOW_W, HEADER_H - 1), 1)
        title = self.font_big.render("Ikonnéző - minden tárgy shortcut ikonja",
                                     True, ACCENT)
        screen.blit(title, (20, 10))
        missing = sum(1 for entry in self.entries if entry["issue"])
        subtitle = (f"{len(self.entries)} tárgy  ·  {self.pages} oldal a szűrt "
                    f"listában  ·  hiányzó ikon: {missing}")
        color = MISSING if missing else MUTED
        screen.blit(self.font_small.render(subtitle, True, color), (22, 37))

        self.search_rect = pygame.Rect(WINDOW_W - 420, 12, 400, 38)
        border = ACCENT if self.search_active else PANEL_EDGE
        pygame.draw.rect(screen, (28, 25, 21), self.search_rect)
        pygame.draw.rect(screen, border, self.search_rect, 2)
        text = self.query if self.query else "Keresés név / azonosító / típus…"
        color = TEXT if self.query else MUTED
        screen.blit(self.font.render(text, True, color),
                    (self.search_rect.x + 10, self.search_rect.y + 9))
        if self.search_active and (pygame.time.get_ticks() // 500) % 2 == 0:
            caret_x = self.search_rect.x + 10 + self.font.size(
                self.query)[0] + 1
            pygame.draw.line(screen, TEXT, (caret_x, self.search_rect.y + 9),
                             (caret_x, self.search_rect.bottom - 9), 2)

    def _draw_tabs(self) -> None:
        screen = self.screen
        self.tab_rects = []
        x = 20
        for category in CATEGORIES:
            width = self.font_small.size(category)[0] + 26
            rect = pygame.Rect(x, TABS_Y, width, TABS_H)
            active = category == self.category
            pygame.draw.rect(screen, ACTIVE if active else PANEL, rect,
                             border_radius=4)
            pygame.draw.rect(screen, ACCENT if active else PANEL_EDGE, rect, 1,
                             border_radius=4)
            label = self.font_small.render(category, True,
                                           ACCENT if active else TEXT)
            screen.blit(label, (rect.centerx - label.get_width() // 2,
                                rect.centery - label.get_height() // 2))
            self.tab_rects.append((rect, category))
            x += width + 6

    def _draw_grid(self) -> None:
        screen = self.screen
        self.cell_rects = []
        filtered = self.filtered
        start = self.page * PER_PAGE
        angle = pygame.time.get_ticks() / 1400.0
        for index, entry in enumerate(filtered[start:start + PER_PAGE]):
            col, row = index % COLS, index // COLS
            rect = pygame.Rect(GRID_X + col * (CELL_W + CELL_GAP),
                               GRID_Y + row * (CELL_H + CELL_GAP),
                               CELL_W, CELL_H)
            selected = entry["key"] == self.selected_key
            pygame.draw.rect(screen, (34, 30, 25) if selected else PANEL, rect)
            pygame.draw.rect(screen, ACCENT if selected else PANEL_EDGE, rect,
                             2 if selected else 1)
            icon = pygame.Rect(rect.x + 22, rect.y + 8, 102, 96)
            draw_icon(screen, icon, entry, self.state, angle,
                      self.font_tiny, self.font_tiny)
            name = entry["name"]
            while self.font_small.size(name)[0] > CELL_W - 10 and len(name) > 4:
                name = name[:-2]
            label = self.font_small.render(name, True,
                                           TEXT if not entry["issue"] else MISSING)
            screen.blit(label, (rect.centerx - label.get_width() // 2,
                                rect.y + 108))
            key_label = self.font_tiny.render(entry["key"], True, MUTED)
            screen.blit(key_label, (rect.centerx - key_label.get_width() // 2,
                                    rect.y + 125))
            if entry["issue"]:
                warn = self.font_tiny.render("!", True, MISSING)
                screen.blit(warn, (rect.right - 12, rect.y + 2))
            self.cell_rects.append((rect, entry))
        if not filtered:
            empty = self.font.render("Nincs találat erre a szűrésre.", True,
                                     MUTED)
            screen.blit(empty, (GRID_X + 20, GRID_Y + 40))

    def _draw_pager(self) -> None:
        screen = self.screen
        self.nav_rects = []
        pages = self.pages
        centre = (GRID_X + COLS * (CELL_W + CELL_GAP)) // 2
        label = self.font.render(f"{self.page + 1} / {pages}", True, ACCENT)
        screen.blit(label, (centre - label.get_width() // 2, PAGER_Y + 6))
        arrow_size = 34
        left = pygame.Rect(centre - 110, PAGER_Y, arrow_size, arrow_size)
        if self.page > 0:
            pygame.draw.rect(screen, PANEL, left, border_radius=4)
            pygame.draw.rect(screen, PANEL_EDGE, left, 1, border_radius=4)
            pygame.draw.polygon(screen, TEXT,
                                [(left.right - 10, left.y + 9),
                                 (left.x + 9, left.centery),
                                 (left.right - 10, left.bottom - 9)])
            self.nav_rects.append((left, -1))
        right = pygame.Rect(centre + 76, PAGER_Y, arrow_size, arrow_size)
        if self.page < pages - 1:
            pygame.draw.rect(screen, PANEL, right, border_radius=4)
            pygame.draw.rect(screen, PANEL_EDGE, right, 1, border_radius=4)
            pygame.draw.polygon(screen, TEXT,
                                [(right.x + 10, right.y + 9),
                                 (right.right - 9, right.centery),
                                 (right.x + 10, right.bottom - 9)])
            self.nav_rects.append((right, 1))

    def _draw_detail(self) -> None:
        screen = self.screen
        panel = pygame.Rect(DETAIL_X, DETAIL_Y, DETAIL_W, DETAIL_H)
        pygame.draw.rect(screen, PANEL, panel)
        pygame.draw.rect(screen, PANEL_EDGE, panel, 2)
        entry = self.current
        header = self.font.render("Részletnézet", True, ACCENT)
        screen.blit(header, (panel.x + 12, panel.y + 8))
        if entry is None:
            return
        y = panel.y + 36
        for line in _wrap(entry["name"], self.font, panel.width - 24)[:2]:
            screen.blit(self.font.render(line, True, TEXT), (panel.x + 12, y))
            y += 21
        screen.blit(self.font_small.render(f"azonosító: {entry['key']}", True,
                                           MUTED), (panel.x + 12, y))
        y += 18
        screen.blit(self.font_small.render(f"kategória: {entry['category']}",
                                           True, MUTED), (panel.x + 12, y))
        y += 18
        screen.blit(self.font_small.render(f"modell: {entry['sprite']}"
                                           f"  ({entry['faces']} lap)", True,
                                           MUTED), (panel.x + 12, y))
        y += 22
        if entry["issue"]:
            lines = _wrap("HIÁNYZÓ IKON: " + entry["issue"], self.font_small,
                          panel.width - 32)[:2]
            box_h = 12 + len(lines) * 15
            pygame.draw.rect(screen, (52, 22, 20),
                             (panel.x + 10, y, panel.width - 20, box_h),
                             border_radius=4)
            pygame.draw.rect(screen, MISSING,
                             (panel.x + 10, y, panel.width - 20, box_h), 2,
                             border_radius=4)
            for index, line in enumerate(lines):
                screen.blit(self.font_small.render(line, True, MISSING),
                            (panel.x + 16, y + 6 + index * 15))
            y += box_h + 8

        large = pygame.Rect(panel.x + 63, y, 200, 190)
        pygame.draw.rect(screen, (32, 29, 25), large)
        pygame.draw.rect(screen, PANEL_EDGE, large, 1)
        draw_icon(screen, large, entry, self.state,
                  pygame.time.get_ticks() / 1400.0, self.font_small,
                  self.font_tiny)
        y += 200

        sizes = (48, 32, 24)
        x = panel.x + 14
        for size in sizes:
            # Bottom-aligned so all three shortcut sizes share one baseline.
            rect = pygame.Rect(x, y + 48 - size, size, size)
            draw_icon(screen, rect, entry, self.state,
                      pygame.time.get_ticks() / 1400.0, self.font_tiny,
                      self.font_tiny)
            label = self.font_tiny.render(f"{size} px", True, MUTED)
            screen.blit(label, (rect.centerx - label.get_width() // 2,
                                y + 54))
            x += 60
        y += 74

        # State-overlay test buttons.
        self.state_rects = []
        labels = (
            f"+ szint: {int(self.state['upgrade'])}",
            f"Átok: -{abs(int(self.state['curse']))}",
            f"Mennyiség: {int(self.state['quantity'])}",
            f"Káosz: {int(round(float(self.state['chaos'])))}s",
        )
        for index, label in enumerate(labels):
            col, row = index % 2, index // 2
            rect = pygame.Rect(panel.x + 12 + col * 154, y + row * 40, 146, 34)
            pygame.draw.rect(screen, HOVER, rect, border_radius=4)
            pygame.draw.rect(screen, PANEL_EDGE, rect, 1, border_radius=4)
            text = self.font_small.render(label, True, TEXT)
            screen.blit(text, (rect.centerx - text.get_width() // 2,
                               rect.centery - text.get_height() // 2))
            self.state_rects.append((rect, index))
        y += 84
        self.reset_rect = pygame.Rect(panel.x + 12, y, panel.width - 24, 32)
        pygame.draw.rect(screen, PANEL, self.reset_rect, border_radius=4)
        pygame.draw.rect(screen, ACCENT, self.reset_rect, 1, border_radius=4)
        text = self.font_small.render("Állapot visszaállítása (0, 0, 1, –)",
                                      True, ACCENT)
        screen.blit(text, (self.reset_rect.centerx - text.get_width() // 2,
                           self.reset_rect.centery - text.get_height() // 2))
        hint = ("Bal klikk: kiválasztás · ←/→: lap · ↑/↓ vagy 1-7: kategória · "
                "gépelés: keresés · Esc: kilépés")
        for index, line in enumerate(_wrap(hint, self.font_tiny,
                                           panel.width - 20)):
            screen.blit(self.font_tiny.render(line, True, MUTED),
                        (panel.x + 10, self.reset_rect.bottom + 8 + index * 14))

    # -------------------------------------------------------------------- run
    def run(self) -> None:
        running = True
        while running:
            for event in pygame.event.get():
                running = self.handle(event)
                if not running:
                    break
            self.draw()
            self.clock.tick(60)
        pygame.quit()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Shortcut-icon viewer")
    parser.add_argument("--check", action="store_true",
                        help="headless audit of every item icon")
    args = parser.parse_args(argv)
    if args.check:
        return audit()
    IconViewer().run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
