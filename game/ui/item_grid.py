"""Scrolling, sorted item list: category tabs, section headings, icon cells.

The component owns layout, scrolling and hit boxes; the caller paints the
cells.  Only the visible part of a cell can be clicked, so nothing under the
heading or the frame reacts, and the scroll position is clamped again on every
draw, so using up or dropping the last items never leaves an empty view.
"""

from __future__ import annotations

import math

import pygame

from game.data.items import (ARMORS, CONSUMABLES, KEYS, SHIELDS,
                             is_thrown_weapon, item_visual)
from game.ui import theme as T

#: (category, short tab label, section heading)
CATEGORIES = (
    ("upgraded", "Fejlesztett", "Fejlesztett tárgyak"),
    ("weapon", "Fegyver", "Fegyverek"),
    ("thrown", "Dobó", "Dobófegyverek"),
    ("armor", "Páncél", "Páncélok, sisakok, pajzsok"),
    ("jewelry", "Ékszer", "Gyűrűk és nyakláncok"),
    ("potion", "Ital", "Italok"),
    ("scroll", "Tekercs", "Tekercsek"),
    ("wand", "Pálca", "Varázspálcák"),
    ("seed", "Mag", "Magok"),
    ("food", "Étel", "Ételek"),
    ("other", "Egyéb", "Kulcsok és egyéb"),
)
_HEADINGS = {key: heading for key, _tab, heading in CATEGORIES}


def item_category(base: str) -> str:
    """Kind of an item by its base key; upgrades are judged by the caller."""
    if base in ARMORS or base in SHIELDS:
        return "armor"
    if base in KEYS:
        return "other"
    entry = CONSUMABLES.get(base)
    if entry is None:
        return "thrown" if is_thrown_weapon(base) else "weapon"
    if entry.kind == "food":
        return "food"
    if entry.kind in ("ring", "necklace"):
        return "jewelry"
    if entry.kind in ("wand", "seed"):
        return entry.kind
    if str(item_visual(base)).startswith("item_scroll"):
        return "scroll"
    if base in ("ring_ward", "tengu_mask", "kings_crown"):
        return "other"
    return "potion"


class ItemGrid:
    """One scrolling list; keep a single instance per window."""

    HEADING = 22
    GAP = 6
    CELL_H = 56
    BAR = 10

    def __init__(self, columns: int = 5, cell_height: int = CELL_H) -> None:
        self.CELL_H = cell_height
        self.columns = columns
        self.category = "all"
        self.scroll = 0.0
        self._target = 0.0
        self.max_scroll = 0
        self.view = pygame.Rect(0, 0, 0, 0)
        self.track = pygame.Rect(0, 0, 0, 0)
        self.thumb = pygame.Rect(0, 0, 0, 0)
        self.tabs: list[tuple[pygame.Rect, str]] = []
        self._grab: int | None = None
        self._order: list[str] = ["all"]

    # -- input ---------------------------------------------------------
    def reset(self) -> None:
        self.category = "all"
        self.scroll = self._target = 0.0
        self._grab = None

    def scroll_by(self, pixels: float) -> None:
        self._target = max(0.0, min(float(self.max_scroll), self._target + pixels))

    def scroll_rows(self, rows: float) -> None:
        self.scroll_by(rows * (self.CELL_H + self.GAP))

    def scroll_to(self, end: bool) -> None:
        self._target = float(self.max_scroll) if end else 0.0

    def page(self, direction: int) -> None:
        self.scroll_by(direction * max(1, self.view.height - self.CELL_H))

    def set_category(self, category: str) -> None:
        self.category = category
        self.scroll = self._target = 0.0

    def cycle_category(self, direction: int) -> None:
        """Next / previous tab that has something in it."""
        index = self._order.index(self.category) if self.category in self._order else 0
        self.set_category(self._order[(index + direction) % len(self._order)])

    def press(self, pos) -> bool:
        """Left button on a tab or on the scroll bar; True when consumed."""
        for rect, category in self.tabs:
            if rect.collidepoint(pos):
                self.set_category(category)
                return True
        if self.max_scroll and self.track.inflate(8, 0).collidepoint(pos):
            if self.thumb.collidepoint(pos):
                self._grab = pos[1] - self.thumb.y
            else:
                self._grab = self.thumb.height // 2
            self._follow(pos[1])
            return True
        return False

    def release(self) -> None:
        self._grab = None

    @property
    def dragging(self) -> bool:
        return self._grab is not None

    def _follow(self, mouse_y: int) -> None:
        room = max(1, self.track.height - self.thumb.height)
        share = (mouse_y - (self._grab or 0) - self.track.y) / room
        self.scroll = self._target = max(0.0, min(1.0, share)) * self.max_scroll

    # -- drawing -------------------------------------------------------
    def draw(self, surface, area: pygame.Rect, entries, mouse_pos, draw_cell,
             empty: str = "Üres.") -> object | None:
        """Paint ``entries`` = [(category, upgraded, payload)] inside ``area``.

        ``draw_cell(cell, visible, payload, hover)`` paints one item and
        registers its hit box ``visible``.  Returns the hovered payload.
        """
        counts = {key: 0 for key, _tab, _heading in CATEGORIES}
        for category, upgraded, _payload in entries:
            counts[category] += 1
            if upgraded:
                counts["upgraded"] += 1
        self._order = ["all"] + [key for key, _t, _h in CATEGORIES if counts[key]]
        if self.category not in self._order:    # its last item is gone
            self.set_category("all")
        top = self._draw_tabs(surface, area, counts, len(entries), mouse_pos)
        self.view = pygame.Rect(area.x, top, area.width - self.BAR - 6,
                                area.bottom - top)

        sections: list[tuple[str, list]] = []
        if self.category == "all":
            # Upgraded gear has its own section and is not repeated below.
            for key, _tab, heading in CATEGORIES:
                if key == "upgraded":
                    chosen = [p for _c, up, p in entries if up]
                else:
                    chosen = [p for c, up, p in entries if c == key and not up]
                if chosen:
                    sections.append((heading, chosen))
        else:
            chosen = [p for c, up, p in entries
                      if (up if self.category == "upgraded" else c == self.category)]
            sections.append((_HEADINGS[self.category], chosen))

        step = self.CELL_H + self.GAP
        total = 0
        for _heading, chosen in sections:
            total += self.HEADING + -(-len(chosen) // self.columns) * step + 4
        self.max_scroll = max(0, total - self.GAP - self.view.height)
        self._target = max(0.0, min(float(self.max_scroll), self._target))
        self._draw_bar(surface, total, mouse_pos)
        # Glide towards the wheel's target; settle exactly on whole pixels.
        self.scroll += (self._target - self.scroll) * 0.45
        if abs(self._target - self.scroll) < 1.0:
            self.scroll = self._target
        if not entries:
            T.text(surface, empty, (self.view.centerx, self.view.y + 80), 14,
                   T.PARCHMENT_DIM, align="center")
            return None

        hovered = None
        previous = surface.get_clip()
        surface.set_clip(self.view.clip(previous))
        width = (self.view.width - self.GAP * (self.columns - 1)) // self.columns
        y = self.view.y - int(round(self.scroll))
        for heading, chosen in sections:
            if y + self.HEADING > self.view.y and y < self.view.bottom:
                T.text(surface, heading, (self.view.x + 2, y + 3), 12, T.GOLD,
                       bold=True)
                start = self.view.x + 12 + T.text_width(heading, 12, True)
                pygame.draw.line(surface, (74, 62, 42), (start, y + 11),
                                 (self.view.right - 2, y + 11), 1)
            y += self.HEADING
            for index, payload in enumerate(chosen):
                cell = pygame.Rect(
                    self.view.x + index % self.columns * (width + self.GAP),
                    y + index // self.columns * step, width, self.CELL_H)
                if cell.bottom <= self.view.y or cell.y >= self.view.bottom:
                    continue
                visible = cell.clip(self.view)
                hover = not self.dragging and visible.collidepoint(mouse_pos)
                draw_cell(cell, visible, payload, hover)
                if hover:
                    hovered = payload
            y += -(-len(chosen) // self.columns) * step + 4
        surface.set_clip(previous)
        return hovered

    def _draw_tabs(self, surface, area, counts, total, mouse_pos) -> int:
        self.tabs = []
        labels = [("all", "Mind", total)] + [
            (key, tab, counts[key]) for key, tab, _heading in CATEGORIES
            if counts[key]]
        x, y = area.x, area.y
        for key, label, count in labels:
            text = f"{label} {count}"
            width = T.text_width(text, 11, True) + 14
            if x + width > area.right and x > area.x:
                x, y = area.x, y + 25
            rect = pygame.Rect(x, y, width, 22)
            active = key == self.category
            hover = rect.collidepoint(mouse_pos)
            pygame.draw.rect(surface, (66, 50, 28) if active else
                             (42, 35, 27) if hover else (29, 25, 21), rect)
            pygame.draw.rect(surface, T.GOLD_BRIGHT if active else
                             T.GOLD_DIM if hover else (70, 60, 44), rect, 1)
            T.text(surface, text, (rect.centerx, rect.y + 5), 11,
                   T.GOLD_BRIGHT if active else T.PARCHMENT_DIM, bold=True,
                   align="center", shadow=False)
            self.tabs.append((rect, key))
            x += width + 4
        return y + 28

    def _draw_bar(self, surface, total, mouse_pos) -> None:
        self.track = pygame.Rect(self.view.right + 6, self.view.y, self.BAR,
                                 self.view.height)
        if not self.max_scroll:
            self.thumb = pygame.Rect(self.track.x, self.track.y, self.BAR, 0)
            self._grab = None
            return
        height = max(28, int(self.track.height * self.view.height / total))
        room = self.track.height - height
        self.thumb = pygame.Rect(self.track.x, self.track.y, self.BAR, height)
        if self._grab is not None:
            self._follow(mouse_pos[1])
        self.thumb.y = self.track.y + int(round(room * self.scroll / self.max_scroll))
        pygame.draw.rect(surface, (17, 15, 13), self.track)
        pygame.draw.rect(surface, (58, 50, 38), self.track, 1)
        hot = self.dragging or self.thumb.collidepoint(mouse_pos)
        pygame.draw.rect(surface, T.GOLD if hot else T.GOLD_DIM,
                         self.thumb.inflate(-2, -2))


class PagedGrid(ItemGrid):
    """Whole pages of equal slots; the empty ones show too.

    ``scroll`` and ``max_scroll`` count pages here, so the wheel, the keys and
    the bar of the scrolling list work on it unchanged.
    """

    def __init__(self, columns: int, rows: int, cell: int, gap: int = 4) -> None:
        super().__init__(columns, cell)
        self.rows, self.GAP = rows, gap

    def scroll_rows(self, rows: float) -> None:
        self.scroll_by(math.copysign(max(1, round(abs(rows))), rows) if rows else 0)

    def page(self, direction: int) -> None:
        self.scroll_by(direction)

    def _follow(self, mouse_y: int) -> None:
        super()._follow(mouse_y)
        self.scroll = self._target = float(round(self.scroll))

    def draw(self, surface, area: pygame.Rect, entries, mouse_pos, draw_cell,
             empty: str = "", draw_tab=None, tab_height: int = 24) -> object | None:
        counts = {key: 0 for key, _tab, _heading in CATEGORIES}
        for category, upgraded, _payload in entries:
            counts[category] += 1
            counts["upgraded"] += bool(upgraded)
        self._order = ["all"] + [key for key, _t, _h in CATEGORIES if counts[key]]
        if self.category not in self._order:        # its last item is gone
            self.set_category("all")
        labels = {"all": "Mind", **{key: tab for key, tab, _h in CATEGORIES}, "upgraded": "Fejlett"}
        self.tabs, width = [], area.width / len(self._order)
        for index, key in enumerate(self._order):
            rect = pygame.Rect(int(area.x + index * width), area.y, int(width) - 3, tab_height - 2)
            self.tabs.append((rect, key))
            draw_tab(rect, labels[key], key == self.category, rect.collidepoint(mouse_pos))

        if self.category == "all":
            chosen = [p for _c, up, p in entries if up]
            for key, _tab, _heading in CATEGORIES:
                chosen += [p for c, up, p in entries if c == key and not up]
        else:
            chosen = [p for c, up, p in entries
                      if (up if self.category == "upgraded" else c == self.category)]
        size, step = self.columns * self.rows, self.CELL_H + self.GAP
        self.view = pygame.Rect(area.x, area.y + tab_height + 6, self.columns * step - self.GAP,
                                self.rows * step - self.GAP)
        self.max_scroll = max(0, -(-len(chosen) // size) - 1)
        self._target = max(0.0, min(float(self.max_scroll), self._target))
        self.scroll = self._target
        self._draw_bar(surface, (self.max_scroll + 1) * self.view.height, mouse_pos)
        first, hovered = int(self.scroll) * size, None
        for index in range(size):
            cell = pygame.Rect(self.view.x + index % self.columns * step,
                               self.view.y + index // self.columns * step, self.CELL_H, self.CELL_H)
            payload = chosen[first + index] if first + index < len(chosen) else None
            hover = payload is not None and not self.dragging and cell.collidepoint(mouse_pos)
            draw_cell(cell, cell, payload, hover)
            hovered = payload if hover else hovered
        return hovered
