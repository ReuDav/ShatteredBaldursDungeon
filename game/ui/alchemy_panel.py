"""The alchemy pot's window: three places, the carried seeds, the odds."""

from __future__ import annotations

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.core import alchemy
from game.data.items import item_display_name, item_name
from game.data.plants import PLANTS, plant_of
from game.ui import theme as T

SLOT, CELL, GAP = 84, 74, 10
COLUMNS = 6
BREW = (128, 214, 104)


def draw_alchemy_panel(hud, surface, game, mouse_pos) -> None:
    """Draw the window; click areas go to ``hud.alchemy_rects``."""
    player, slots = game.player, game.alchemy_slots
    rects = hud.alchemy_rects
    dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 170))
    surface.blit(dim, (0, 0))
    panel = pygame.Rect(LOGICAL_W // 2 - 470, 84, 940, 552)
    T.panel(surface, panel, (26, 26, 21), T.GOLD, 3)
    T.text(surface, "Alkímiai üst", (panel.centerx, panel.y + 12), 26, T.GOLD_BRIGHT,
           bold=True, align="center")
    T.text(surface, "Tegyél bele három magot, és italt főzhetsz belőlük.",
           (panel.centerx, panel.y + 48), 14, T.PARCHMENT_DIM, align="center")

    # --- left: the three places and the seeds ------------------------------
    left = panel.x + 34
    y = panel.y + 84
    for index in range(alchemy.SEEDS_NEEDED):
        rect = pygame.Rect(left + index * (SLOT + 38), y, SLOT, SLOT)
        key = slots[index] if index < len(slots) else None
        hover = key is not None and rect.collidepoint(mouse_pos)
        T.panel(surface, rect, (40, 46, 34) if key else (24, 24, 20),
                T.GOLD_BRIGHT if hover else BREW if key else T.GOLD_DIM, 2)
        if key:
            hud._grid_icon(surface, "consumable", key, player, rect)
            rects.append((rect, ("remove", index)))
        else:
            T.text(surface, str(index + 1), (rect.centerx, rect.y + 28), 22, T.STONE,
                   align="center")
        if index < alchemy.SEEDS_NEEDED - 1:
            T.text(surface, "+", (rect.right + 19, rect.y + 26), 24, T.GOLD_DIM,
                   align="center")
    y += SLOT + 26
    T.text(surface, "Magjaid", (left, y), 16, T.GOLD, bold=True)
    y += 28
    seeds = alchemy.carried_seeds(player)
    tip = None
    for number, key in enumerate(seeds):
        rect = pygame.Rect(left + number % COLUMNS * (CELL + GAP),
                           y + number // COLUMNS * (CELL + GAP), CELL, CELL)
        free = player.item_count(key) - slots.count(key)
        hover = rect.collidepoint(mouse_pos)
        T.panel(surface, rect, (52, 48, 34) if hover and free else (34, 30, 24),
                T.GOLD_BRIGHT if hover and free else T.GOLD_DIM, 2)
        hud._grid_icon(surface, "consumable", key, player, rect.inflate(-6, -10))
        if free <= 0:
            shade = pygame.Surface(rect.size, pygame.SRCALPHA)
            shade.fill((10, 10, 8, 150))
            surface.blit(shade, rect)
        T.text(surface, f"×{free}", (rect.right - 6, rect.bottom - 20), 14,
               T.PARCHMENT if free else T.PARCHMENT_DIM, align="right")
        if hover:
            tip = key
        rects.append((rect, ("add", key)))
    if not seeds:
        T.text(surface, "Nincs nálad mag. A magas fűben és a zsákmányban találsz.",
               (left, y + 8), 15, T.PARCHMENT_DIM)
    if tip is not None:
        T.text(surface, f"3 × {PLANTS[plant_of(tip)].name} magja = "
                        f"{item_name(alchemy.RECIPES[tip])}",
               (left, panel.bottom - 98), 14, T.PARCHMENT)

    # --- right: what may come out --------------------------------------------
    side = pygame.Rect(panel.right - 340, panel.y + 84, 306, 356)
    T.panel(surface, side, (21, 20, 17), T.GOLD_DIM, 2)
    T.text(surface, "Mi főhet ki belőle", (side.x + 16, side.y + 12), 16, T.GOLD, bold=True)
    chances = alchemy.odds(slots, player.brewed_healing)
    if chances:
        row = side.y + 42
        shown = list(chances.items())
        for key, chance in shown[:9]:
            percent = f"{chance * 100:.0f}%" if chance >= 0.005 else "<1%"
            bar = pygame.Rect(side.x + 16, row + 19, int(274 * chance), 4)
            pygame.draw.rect(surface, (52, 60, 44), (side.x + 16, row + 19, 274, 4))
            pygame.draw.rect(surface, BREW, bar)
            T.text(surface, item_name(key), (side.x + 16, row), 14, T.PARCHMENT)
            T.text(surface, percent, (side.right - 16, row), 14, T.GOLD_BRIGHT,
                   align="right")
            row += 28
        rest = sum(chance for _key, chance in shown[9:])
        if rest > 0.0:
            T.text(surface, f"Más ital: {rest * 100:.0f}%", (side.x + 16, row), 13,
                   T.PARCHMENT_DIM)
        if len(set(slots)) == 1:
            T.text(surface, "Az italt fel is ismered.", (side.x + 16, side.bottom - 28),
                   14, BREW)
    else:
        lines = ("3 egyforma mag: biztos ital, fel is ismered",
                 "2 fajta: negyed eséllyel véletlen ital",
                 "3 fajta: fél eséllyel véletlen ital",
                 "Minden főzött gyógyital után a következő",
                 "10%-kal ritkább.")
        for number, line in enumerate(lines):
            T.text(surface, line, (side.x + 16, side.y + 46 + number * 26), 13,
                   T.PARCHMENT_DIM)
    if game.alchemy_result:
        T.text(surface, f"Elkészült: {item_display_name(game.alchemy_result, player)}",
               (left, panel.bottom - 74), 16, BREW, bold=True)

    # --- buttons ---------------------------------------------------------------
    ready = alchemy.valid(slots)
    for label, action, x, live in (
            ("Főzés", "brew", panel.right - 340, ready),
            ("Kiürítés", "clear", panel.right - 230, bool(slots)),
            ("Bezárás", "close", panel.right - 120, True)):
        rect = pygame.Rect(x, panel.bottom - 58, 100, 38)
        hover = live and rect.collidepoint(mouse_pos)
        T.panel(surface, rect, (58, 66, 40) if hover else (36, 34, 26),
                T.GOLD_BRIGHT if hover else T.GOLD if live else T.STONE, 2)
        T.text(surface, label, (rect.centerx, rect.y + 9), 16,
               T.PARCHMENT if live else T.STONE, bold=True, align="center")
        rects.append((rect, (action, None)))
