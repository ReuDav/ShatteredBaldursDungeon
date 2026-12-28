"""The skill tree window: four class tiers and the Tengu-mask path."""

from __future__ import annotations

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.data.classes import SUBCLASSES, base_class_key, subclass_choices
from game.data.talents import (SUBCLASS_LEVELS, SUBCLASS_TIER, TALENTS, TIER_LEVELS,
                               class_tree, subclass_tree)
from game.ui import theme as T
from game.ui.talent_icons import draw_talent_icon

ACTIVE_COLOR = (126, 178, 226)
DOT = (248, 214, 92)
CARD_H = 92
ICON = 40


def tier_title(tier: int) -> str:
    if tier == SUBCLASS_TIER:
        return "Alkaszt"
    levels = TIER_LEVELS[tier]
    return f"{tier}. kör · {levels[0]}-{levels[-1]}. szint"


def draw_talent_panel(hud, surface, game, mouse_pos) -> None:
    """Draw the window and register its click areas on ``hud``."""
    player = game.player
    dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 170))
    surface.blit(dim, (0, 0))
    panel = pygame.Rect(90, 14, LOGICAL_W - 180, LOGICAL_H - 28)
    T.panel(surface, panel, (28, 24, 20), T.GOLD, 3)
    T.text(surface, f"Képességfa — {player.class_name}", (panel.centerx, panel.y + 10),
           22, T.GOLD_BRIGHT, bold=True, align="center")
    points = player.usable_talent_points()
    T.text(surface, f"{player.level}. szint · elkölthető pont: {points}",
           (panel.centerx, panel.y + 38), 13, T.GOLD if points else T.PARCHMENT_DIM,
           align="center")
    tree = class_tree(player.hero_class)
    y = panel.y + 60
    for tier in (*TIER_LEVELS, SUBCLASS_TIER):
        free = player.talent_points(tier)
        T.text(surface, tier_title(tier), (panel.x + 18, y), 12, T.GOLD, bold=True)
        T.text(surface, f"{free} pont", (panel.x + 18, y + 18), 12,
               DOT if free else T.PARCHMENT_DIM, bold=bool(free))
        entries = (subclass_tree(player.hero_class) if tier == SUBCLASS_TIER
                   else [talent for talent in tree if talent.tier == tier])
        if tier == SUBCLASS_TIER:
            T.text(surface, f"{SUBCLASS_LEVELS[0]}., 15., ... 30. szint",
                   (panel.x + 18, y + 36), 10, T.PARCHMENT_DIM)
        x = panel.x + 168
        width = (panel.right - 18 - x - 4 * 8) // 5
        for talent in entries:
            rect = pygame.Rect(x, y, width, CARD_H)
            _draw_card(surface, player, talent, rect, mouse_pos,
                       game.talent_selected == talent.key)
            hud.talent_rects.append((rect, talent.key))
            x += width + 8
        if not entries:
            T.text(surface, _empty_note(player, tier), (x, y + 36), 12, T.PARCHMENT_DIM)
        y += CARD_H + 10
    _draw_footer(hud, surface, game, panel, y, mouse_pos)
    if game.talent_tip is not None:
        _draw_tooltip(surface, player, *game.talent_tip)


def _empty_note(player, tier: int) -> str:
    if tier != SUBCLASS_TIER:
        return "Ennek a kasztnak a képességei még készülnek; a pontjaid megmaradnak."
    paths = subclass_choices(player.hero_class)
    if player.hero_class in SUBCLASSES:
        return "Ennek az útnak a képességei még készülnek; a pontjaid megmaradnak."
    if paths and class_tree(player.hero_class):
        return (f"Tengu maszkja nyitja meg: {paths[0].name} vagy {paths[1].name}. "
                "A pontjaid addig gyűlnek.")
    return "Tengu maszkja után nyílik meg."


def _draw_card(surface, player, talent, rect, mouse_pos, selected: bool) -> None:
    rank = player.talent(talent.key)
    can = player.can_learn(talent.key)
    hover = rect.collidepoint(mouse_pos)
    fill = (58, 46, 30) if selected else ((46, 38, 28) if hover else
                                          ((38, 33, 25) if rank else (27, 24, 20)))
    border = (T.GOLD_BRIGHT if selected or (can and hover) else
              (T.GOLD if can else (T.GOLD_DIM if rank else (64, 58, 46))))
    T.panel(surface, rect, fill, border, 2 if selected or can else 1, inner=False)
    lit = bool(rank or can)
    draw_talent_icon(surface, talent.key, pygame.Rect(rect.x + 7, rect.y + 7, ICON, ICON),
                     lit)
    left = rect.x + ICON + 14
    text = T.PARCHMENT if lit else (128, 118, 100)
    name = T.wrap_text(talent.name, T.get_font(13, True), rect.right - left - 6)[:2]
    for index, part in enumerate(name):
        T.text(surface, part, (left, rect.y + 6 + index * 15), 13, text, bold=True)
    T.text(surface, "aktív" if talent.active else "passzív", (left, rect.y + 37),
           10, ACTIVE_COLOR if talent.active else T.PARCHMENT_DIM)
    for index in range(talent.max_rank):
        centre = (rect.right - 12 - (talent.max_rank - 1 - index) * 14, rect.y + 43)
        pygame.draw.circle(surface, DOT if index < rank else (82, 72, 56), centre, 4,
                           0 if index < rank else 1)
    line = talent.ranks[max(0, rank - 1)]
    for index, part in enumerate(T.wrap_text(line, T.get_font(10), rect.width - 16)[:2]):
        T.text(surface, part, (rect.x + 8, rect.y + 57 + index * 14), 10, text)


def _draw_footer(hud, surface, game, panel, y, mouse_pos) -> None:
    player = game.player
    T.text(surface, "Bal klikk: kiválasztás · jobb klikk: részletek · az elköltött pont "
                    "végleges", (panel.centerx, y + 8), 12, T.PARCHMENT_DIM,
           align="center")
    chosen = game.talent_selected
    can = bool(chosen) and player.can_learn(chosen)
    learn = pygame.Rect(panel.centerx - 250, panel.bottom - 46, 240, 34)
    close = pygame.Rect(panel.centerx + 10, panel.bottom - 46, 240, 34)
    label = f"Pont elköltése: {TALENTS[chosen].name}" if can else "Pont elköltése"
    for rect, text, on in ((learn, label, can), (close, "Bezárás", True)):
        hover = on and rect.collidepoint(mouse_pos)
        T.panel(surface, rect, (54, 42, 30) if hover else
                ((40, 34, 26) if on else (28, 24, 20)),
                T.GOLD_BRIGHT if hover else (T.GOLD_DIM if on else (64, 58, 46)), 2)
        T.text(surface, text, (rect.centerx, rect.y + 9), 13,
               T.PARCHMENT if on else (110, 102, 88), bold=True, align="center")
    hud.talent_learn_rect = learn
    hud.talent_close_rect = close


def _draw_tooltip(surface, player, key: str, pos) -> None:
    """Everything about one talent, pinned where it was right-clicked."""
    talent = TALENTS[key]
    rank = player.talent(key)
    width, pad = 372, 14
    font = T.get_font(12)
    rows: list[tuple[str, tuple[int, int, int], bool]] = []
    for line in T.wrap_text(talent.description, font, width - 2 * pad):
        rows.append((line, T.PARCHMENT, False))
    rows.append(("", T.PARCHMENT, False))
    for index, effect in enumerate(talent.ranks):
        if index < rank:
            color, note = DOT, " (megvan)" if index == rank - 1 else ""
        elif index == rank:
            color, note = T.PARCHMENT, " (következő)"
        else:
            color, note = T.PARCHMENT_DIM, ""
        for number, line in enumerate(T.wrap_text(f"+{index + 1}: {effect}{note}", font,
                                                  width - 2 * pad)):
            rows.append(((" " * 5 if number else "") + line, color, index == rank - 1))
    rows.append(("", T.PARCHMENT, False))
    if talent.cooldown:
        rows.append((f"Várakozás fokozatonként: {talent.cooldown}", ACTIVE_COLOR, False))
    for line in T.wrap_text(_status_line(player, talent, rank), font, width - 2 * pad):
        rows.append((line, T.GOLD if player.can_learn(key) else T.PARCHMENT_DIM, False))
    height = 64 + sum(8 if not text else 17 for text, _color, _bold in rows) + 10
    x = min(pos[0] + 12, LOGICAL_W - width - 10)
    y = max(10, min(pos[1] + 10, LOGICAL_H - height - 10))
    box = pygame.Rect(x, y, width, height)
    T.panel(surface, box, (20, 18, 15), T.GOLD_BRIGHT, 2)
    draw_talent_icon(surface, key, pygame.Rect(box.x + pad, box.y + 11, 44, 44),
                     bool(rank or player.can_learn(key)))
    T.text(surface, talent.name, (box.x + pad + 54, box.y + 12), 16, T.GOLD_BRIGHT,
           bold=True)
    T.text(surface, f"{'aktív' if talent.active else 'passzív'} · "
                    f"{rank}/{talent.max_rank} fokozat · {tier_title(talent.tier)}",
           (box.x + pad + 54, box.y + 35), 11,
           ACTIVE_COLOR if talent.active else T.PARCHMENT_DIM)
    line_y = box.y + 64
    for text, color, bold in rows:
        if text:
            T.text(surface, text, (box.x + pad, line_y), 12, color, bold=bold)
        line_y += 17 if text else 8


def _status_line(player, talent, rank: int) -> str:
    if rank >= talent.max_rank:
        return "Teljesen kifejlesztve."
    free = player.talent_points(talent.tier)
    if free:
        return f"Fejleszthető: {free} szabad pont ebben a körben."
    levels = (SUBCLASS_LEVELS if talent.tier == SUBCLASS_TIER
              else TIER_LEVELS[talent.tier])
    upcoming = next((level for level in levels if level > player.level), None)
    if upcoming is None:
        return "Ebben a körben már nincs több pont."
    return f"Nincs szabad pont. A következő a {upcoming}. szinten jár."
