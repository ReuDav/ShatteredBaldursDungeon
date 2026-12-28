"""The almanac window: four collections and a floor-by-floor list."""

from __future__ import annotations

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.core.almanac import LASTING, PAGES, TITLES, by_floor
from game.data.items import (ARMORS, SHIELDS, WEAPONS, find_item, item_category,
                             item_display_name)
from game.data.item_lore import item_description
from game.ui import theme as T

TABS = (*PAGES, "floors")
CELL_W, CELL_H, GAP = 114, 74, 6


def draw_almanac_panel(hud, surface, game, mouse_pos) -> None:
    player, almanac, page = game.player, game.almanac, game.almanac_page
    dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 170))
    surface.blit(dim, (0, 0))
    panel = pygame.Rect(90, 24, LOGICAL_W - 180, LOGICAL_H - 48)
    T.panel(surface, panel, (28, 24, 20), T.GOLD, 3)
    T.text(surface, "Almanach", (panel.centerx, panel.y + 12), 24, T.GOLD_BRIGHT, bold=True,
           align="center")
    hud.almanac_rects = []
    width = (panel.width - 40 - 4 * 8) // 5
    for index, tab in enumerate(TABS):
        rect = pygame.Rect(panel.x + 20 + index * (width + 8), panel.y + 48, width, 34)
        chosen, hover = tab == page, rect.collidepoint(mouse_pos)
        T.panel(surface, rect, (66, 52, 30) if chosen else (44, 36, 26) if hover
                else (30, 26, 21), T.GOLD_BRIGHT if chosen or hover else T.GOLD_DIM,
                2 if chosen else 1, inner=False)
        label = TITLES[tab]
        if tab in PAGES:
            have, total = almanac.progress(player, tab)
            label += f"  {have}/{total}"
        T.text(surface, label, (rect.centerx, rect.y + 9), 13,
               T.GOLD_BRIGHT if chosen else T.PARCHMENT, bold=chosen, align="center")
        hud.almanac_rects.append((rect, ("page", tab)))
    note = ("Ezek a felfedezések minden futásban megmaradnak." if page in LASTING else
            "Az italok és a tekercsek minden futásban újra ismeretlenek." if page in PAGES
            else "Amit ezen az úton először vettél fel, szintenként.")
    T.text(surface, note, (panel.centerx, panel.y + 90), 12, T.PARCHMENT_DIM, align="center")
    area = pygame.Rect(panel.x + 20, panel.y + 112, panel.width - 40, panel.height - 166)
    surface.set_clip(area)
    tip = (_draw_floors if page == "floors" else _draw_page)(
        hud, surface, game, area, mouse_pos)
    surface.set_clip(None)
    close = pygame.Rect(panel.centerx - 80, panel.bottom - 44, 160, 32)
    hover = close.collidepoint(mouse_pos)
    T.panel(surface, close, (56, 44, 29) if hover else (38, 31, 23),
            T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
    T.text(surface, "Bezárás", (close.centerx, close.y + 7), 14, T.PARCHMENT, bold=True,
           align="center")
    hud.almanac_rects.append((close, ("close", "")))
    if tip is not None:
        _draw_tip(surface, mouse_pos, *tip)


def _scroll(game, content: int, view: int) -> int:
    game.almanac_scroll = max(0, min(game.almanac_scroll, max(0, content - view)))
    return game.almanac_scroll


def _icon(hud, surface, player, key: str, rect) -> None:
    kind = item_category(key)
    if key in ARMORS and ARMORS[key].slot == "helm":
        kind = "helm"
    hud._grid_icon(surface, kind, key, player, rect)


def _draw_page(hud, surface, game, area, mouse_pos):
    player, page = game.player, game.almanac_page
    known = game.almanac.known(player, page)
    columns = max(1, (area.width + GAP) // (CELL_W + GAP))
    left = area.x + (area.width - columns * (CELL_W + GAP) + GAP) // 2
    rows = (len(PAGES[page]) + columns - 1) // columns
    top = area.y - _scroll(game, rows * (CELL_H + GAP) - GAP, area.height)
    tip = None
    for index, key in enumerate(PAGES[page]):
        rect = pygame.Rect(left + index % columns * (CELL_W + GAP),
                           top + index // columns * (CELL_H + GAP), CELL_W, CELL_H)
        if not rect.colliderect(area):
            continue
        found = key in known
        now = key in (player.found_on if page in LASTING else player.learnt_on)
        hover = rect.collidepoint(mouse_pos) and area.collidepoint(mouse_pos)
        T.panel(surface, rect, (46, 39, 28) if found else (22, 20, 18),
                T.GOLD_BRIGHT if hover and found else T.GOLD if found and now
                else T.GOLD_DIM if found else (58, 53, 45), 1, inner=False)
        if not found:
            T.text(surface, "?", (rect.centerx, rect.y + 20), 26, (84, 77, 66), bold=True,
                   align="center", shadow=False)
            if hover:
                tip = ("Ismeretlen", "Ezzel még nem találkoztál." if page in LASTING else
                       "Ezt ezen az úton még nem ismerted fel.")
            continue
        _icon(hud, surface, player, key, pygame.Rect(rect.centerx - 20, rect.y + 2, 40, 40))
        name = find_item(key).name
        while T.text_width(name, 10) > CELL_W - 8:
            name = name[:-2].rstrip() + "…"
        T.text(surface, name, (rect.centerx, rect.y + 43), 10, T.PARCHMENT, align="center",
               shadow=False)
        where = f"{known[key]}. szint" if now or page not in LASTING else \
            f"régebben, {known[key]}. szint"
        T.text(surface, where, (rect.centerx, rect.y + 57), 9,
               T.GOLD if now else T.PARCHMENT_DIM, align="center", shadow=False)
        if hover:
            tip = (find_item(key).name, item_description(key))
    return tip


def _draw_floors(hud, surface, game, area, mouse_pos):
    player = game.player
    floors = by_floor(player)
    size, columns = 58, (area.width - 118) // 64
    heights = [((len(items) + columns - 1) // columns) * 64 + 10 for _floor, items in floors]
    y = area.y - _scroll(game, sum(heights), area.height)
    tip = None
    for (floor, items), height in zip(floors, heights):
        if y + height >= area.y and y <= area.bottom:
            T.text(surface, f"{floor}. szint", (area.x + 6, y + 12), 15, T.GOLD, bold=True)
            T.text(surface, f"{len(items)} új", (area.x + 6, y + 34), 11, T.PARCHMENT_DIM)
            for index, key in enumerate(items):
                rect = pygame.Rect(area.x + 112 + index % columns * 64,
                                   y + index // columns * 64, size, size)
                hover = rect.collidepoint(mouse_pos) and area.collidepoint(mouse_pos)
                gear = key in WEAPONS or key in ARMORS or key in SHIELDS
                T.panel(surface, rect, (46, 39, 28) if gear else (32, 29, 24),
                        T.GOLD_BRIGHT if hover else T.GOLD_DIM, 1, inner=False)
                _icon(hud, surface, player, key, rect)
                if hover:
                    # An unknown bottle stays unknown here as well.
                    title = find_item(key).name if gear else item_display_name(key, player)
                    tip = (title, item_description(key) if gear or player.knows_item(key)
                           else "Még nem tudod, mire való.")
            pygame.draw.line(surface, (58, 51, 40), (area.x, y + height - 5),
                             (area.right, y + height - 5), 1)
        y += height
    return tip


def _draw_tip(surface, mouse_pos, title: str, text: str) -> None:
    font = T.get_font(11)
    lines = T.wrap_text(text, font, 300)[:7]
    rect = pygame.Rect(0, 0, 324, 38 + len(lines) * 15)
    rect.x = min(mouse_pos[0] + 16, LOGICAL_W - rect.width - 8)
    rect.y = max(8, min(mouse_pos[1] + 12, LOGICAL_H - rect.height - 8))
    T.panel(surface, rect, (20, 17, 14), T.GOLD, 2)
    T.text(surface, title, (rect.x + 12, rect.y + 9), 14, T.GOLD_BRIGHT, bold=True)
    for index, line in enumerate(lines):
        T.text(surface, line, (rect.x + 12, rect.y + 30 + index * 15), 11, T.PARCHMENT,
               shadow=False)
