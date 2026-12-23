"""Refactored inventory screen: rotatable hero showcase + seven slots + grid.

The left character panel shows the live 3D hero.  Dragging on the stage turns
the hero; dragging an item from the right 5x6 (up to 5x30) grid onto a legal
slot equips it and the model updates on the very next draw.  Legal targets
glow pale lemon yellow while an item is dragged.  A two-handed weapon paints
a red X over the shield slot (and the Kensai class keeps its red X over the
armour and helmet slots).
"""

from __future__ import annotations

import math

import pygame

from game.core.dice_and_rules import STAT_KEYS, STAT_NAMES, ability_mod
from game.data.items import (
    ARMORS, CONSUMABLES, KEYS, SHIELDS, WEAPONS,
    curse_level, enchantment_of, gear_curse_visible, gear_fully_identified,
    gear_row_blue, gear_visible_upgrade, is_cursed, is_helm,
    item_display_color, item_display_name, item_tier, item_unknown_for_player,
    item_visual, split_upgrade, thrown_durability,
)
from game.render3d.preview import draw_character_preview
from game.ui import theme as T

UPGRADE_GREEN = (124, 224, 128)
LEGAL_SLOT_FILL = (252, 246, 166, 64)
LEGAL_SLOT_BORDER = (255, 250, 184)
# Cached white blink overlay per cell size (reused, never re-allocated).
_BLINK_OVERLAYS: dict[tuple[int, int], pygame.Surface] = {}


def _draw_blessed_ankh_blink(surface, cell: pygame.Rect) -> None:
    """White pulsing/blinking indicator over a blessed Ankh inventory cell."""
    pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 160.0)
    key = (cell.w, cell.h)
    overlay = _BLINK_OVERLAYS.get(key)
    if overlay is None:
        overlay = pygame.Surface((cell.w, cell.h), pygame.SRCALPHA)
        _BLINK_OVERLAYS[key] = overlay
    alpha = int(46 + 110 * pulse)
    overlay.fill((255, 255, 255, alpha))
    surface.blit(overlay, cell.topleft)
    white = int(210 + 45 * pulse)
    pygame.draw.rect(surface, (white, white, min(255, white + 6)),
                     cell.inflate(-2, -2), 2)
    radius = max(2, int(2 + 3 * pulse))
    pygame.draw.circle(surface, (255, 255, 255),
                       (cell.x + 9, cell.y + 9), radius)
    # Small white sparkle in the opposite corner.
    sx, sy = cell.right - 10, cell.bottom - 26
    pygame.draw.line(surface, (255, 255, 255), (sx - 3, sy), (sx + 3, sy), 1)
    pygame.draw.line(surface, (255, 255, 255), (sx, sy - 3), (sx, sy + 3), 1)
LEGAL_SLOT_HOVER = (255, 252, 202)
RED_X = (232, 58, 50)

EQUIP_SLOT_DEFS = (
    ("helm", "FEJ"),
    ("shield", "PAJZS"),
    ("armor", "PÁNCÉL"),
    ("weapon", "FEGYVER"),
    ("necklace", "NYAK"),
    ("ring_1", "GYŰRŰ 1"),
    ("ring_2", "GYŰRŰ 2"),
)
SLOT_DISPLAY_NAMES = {
    "helm": "Sisak",
    "shield": "Pajzs / bal kéz",
    "armor": "Páncél",
    "weapon": "Fegyver / jobb kéz",
    "necklace": "Nyaklánc",
    "ring_1": "Gyűrű 1",
    "ring_2": "Gyűrű 2",
}


def equipment_slot_kind(key: str | None) -> str | None:
    """Which of the seven slots a gear key belongs to."""
    if not key:
        return None
    base = split_upgrade(key)[0]
    if base in WEAPONS:
        return "weapon"
    if base in ARMORS:
        return "helm" if is_helm(base) else "armor"
    if base in SHIELDS:
        return "shield"
    return None


def equipped_key_for_slot(player, slot: str) -> str | None:
    if player is None:
        return None
    if slot == "weapon":
        return getattr(player, "weapon_key", None) or None
    if slot == "armor":
        return getattr(player, "armor_key", None) or None
    if slot == "helm":
        return getattr(player, "helm_key", None) or None
    if slot == "shield":
        return getattr(player, "shield_key", None) or None
    if slot == "necklace":
        return getattr(player, "necklace_key", None) or None
    if slot == "ring_1":
        return getattr(player, "ring_key_1", None) or None
    if slot == "ring_2":
        return getattr(player, "ring_key_2", None) or None
    return None


def slot_allows_item(player, slot: str, kind: str | None, key: str) -> bool:
    """True when ``key`` can legally be dropped into ``slot`` right now."""
    if player is None or not key or slot not in SLOT_DISPLAY_NAMES:
        return False
    if not player.item_count(key):
        return False
    if equipment_slot_kind(key) != slot:
        return False
    try:
        if player.equip_block_reason(key):
            return False
    except Exception:
        return False
    return True


def _safe_full_id(player, key: str) -> bool:
    try:
        return bool(gear_fully_identified(key, player))
    except Exception:
        return False


def _fit_text(text: str, max_width: int, size: int) -> str:
    text = str(text)
    if T.text_width(text, size) <= max_width:
        return text
    while len(text) > 1 and T.text_width(text + "…", size) > max_width:
        text = text[:-1]
    return text + "…"


def _draw_red_x(surface, rect: pygame.Rect) -> None:
    cx, cy = rect.centerx, rect.centery
    half = min(rect.width, rect.height) // 2 - 6
    shadow = (72, 16, 14)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            pygame.draw.line(surface, shadow, (cx - half + dx, cy - half + dy),
                             (cx + half + dx, cy + half + dy), 4)
            pygame.draw.line(surface, shadow, (cx - half + dx, cy + half + dy),
                             (cx + half + dx, cy - half + dy), 4)
    pygame.draw.line(surface, RED_X, (cx - half, cy - half),
                     (cx + half, cy + half), 3)
    pygame.draw.line(surface, RED_X, (cx - half, cy + half),
                     (cx + half, cy - half), 3)


def _slot_rects(left: pygame.Rect) -> dict[str, pygame.Rect]:
    inner_w = left.width - 20
    row_w = (inner_w - 12) // 3
    xs = [left.x + 10, left.x + 16 + row_w, left.x + 22 + row_w * 2]
    helm_w = 100
    row2 = left.y + 278
    row3 = left.y + 328
    return {
        "helm": pygame.Rect(left.centerx - helm_w // 2, left.y + 228,
                            helm_w, 44),
        "shield": pygame.Rect(xs[0], row2, row_w, 44),
        "armor": pygame.Rect(xs[1], row2, row_w, 44),
        "weapon": pygame.Rect(xs[2], row2, row_w, 44),
        "necklace": pygame.Rect(xs[0], row3, row_w, 44),
        "ring_1": pygame.Rect(xs[1], row3, row_w, 44),
        "ring_2": pygame.Rect(xs[2], row3, row_w, 44),
    }


def _draw_equip_slot(hud, surface, player, rect: pygame.Rect, slot: str,
                     short: str, dragging: bool, drag_kind, drag_key,
                     mouse_pos) -> None:
    key = equipped_key_for_slot(player, slot)
    legal = bool(dragging and slot_allows_item(player, slot, drag_kind, drag_key))
    hovered = rect.collidepoint(mouse_pos) and not dragging
    if legal:
        hud.inventory_legal_slots.append(slot)
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        layer.fill(LEGAL_SLOT_FILL)
        surface.blit(layer, rect.topleft)
    else:
        pygame.draw.rect(surface, (42, 36, 28) if hovered else (30, 26, 21),
                         rect)
    cursed_slot = bool(key and is_cursed(key)
                       and gear_curse_visible(key, player))
    if legal:
        border = LEGAL_SLOT_HOVER if hovered else LEGAL_SLOT_BORDER
        width = 2
    elif cursed_slot:
        border, width = (214, 76, 66), 2
    elif hovered:
        border, width = T.GOLD_BRIGHT, 2
    else:
        border, width = T.GOLD_DIM, 1
    pygame.draw.rect(surface, border, rect, width)
    T.text(surface, short, (rect.x + 4, rect.y + 2), 9,
           LEGAL_SLOT_HOVER if legal else
           ((238, 132, 120) if cursed_slot else T.GOLD_DIM),
           shadow=False)
    if key:
        kind = equipment_slot_kind(key) or "consumable"
        icon_rect = pygame.Rect(rect.x + 3, rect.y + 13, 26, 26)
        try:
            hud._grid_icon(surface, kind, key, player, icon_rect)
        except Exception:
            pygame.draw.circle(surface, T.GOLD_DIM, icon_rect.center, 7)
        full = _safe_full_id(player, key)
        level = 0
        try:
            level = gear_visible_upgrade(key, player) or 0
        except Exception:
            level = 0
        if level:
            T.text(surface, f"+{level}", (rect.right - 4, rect.y + 2), 9,
                   UPGRADE_GREEN, bold=True, align="right", shadow=False)
        elif not full:
            T.text(surface, "?", (rect.right - 4, rect.y + 2), 9,
                   (214, 190, 232), bold=True, align="right", shadow=False)
        name = item_display_name(key, player)
        T.text(surface, _fit_text(name, rect.width - 38, 9),
               (rect.x + 32, rect.y + 21), 9,
               (238, 132, 120) if cursed_slot else T.PARCHMENT,
               shadow=False)
    else:
        T.text(surface, "üres", (rect.centerx, rect.y + 24), 9,
               (92, 84, 70), align="center", shadow=False)

    blocked = ((slot in ("helm", "armor") and getattr(player, "is_kensai", False))
               or (slot == "shield" and getattr(player, "two_handed", False)))
    if blocked:
        _draw_red_x(surface, rect)
        hud.inventory_x_slots.append(slot)
    if getattr(player, "is_kensai", False) and slot in ("helm", "armor"):
        hud.kensai_slots.append((rect, "Sisak" if slot == "helm" else "Páncél"))


def draw_inventory_panel(hud, surface, game, mouse_pos) -> None:
    player = game.player
    dim = pygame.Surface((1280, 720), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 150))
    surface.blit(dim, (0, 0))
    panel = pygame.Rect(226, 78, 828, 584)
    hud.inventory_panel = panel
    T.panel(surface, panel, (28, 24, 20), T.GOLD, 3)
    T.text(surface, "Felszerelés és hátizsák", (panel.centerx, panel.y + 14),
           24, T.GOLD_BRIGHT, bold=True, align="center")
    T.text(surface, "I vagy Esc: bezárás", (panel.right - 18, panel.y + 20),
           12, T.PARCHMENT_DIM, align="right")
    synergies = player.gear_synergies()
    if synergies:
        labels = []
        for rule in synergies:
            effects = []
            if rule.ac:
                effects.append(f"{rule.ac:+d} AC")
            if rule.hit:
                effects.append(f"{rule.hit:+d} találat")
            if rule.damage:
                effects.append(f"{rule.damage:+d} sebzés")
            labels.append(f"{rule.name} ({', '.join(effects)})")
        T.text(surface, f"Különleges bónusz: {', '.join(labels)[:62]}",
               (panel.right - 18, panel.y + 42), 10, (150, 200, 140),
               align="right", shadow=False)

    left = pygame.Rect(panel.x + 24, panel.y + 94, 300, 438)
    T.panel(surface, left, (22, 19, 16), T.GOLD_DIM, 2)
    right = pygame.Rect(left.right + 18, panel.y + 94,
                        panel.width - left.width - 66, 438)
    hud.inventory_grid_rect = right

    # ------------------------------------------------------------------
    # Left: rotatable 3D hero stage + seven equip slots
    # ------------------------------------------------------------------
    T.text(surface, player.name, (left.x + 12, left.y + 8), 16, T.GOLD,
           bold=True)
    T.text(surface, f"{player.level}. szintű {player.class_name}",
           (left.x + 12, left.y + 27), 11, T.PARCHMENT_DIM)
    T.text(surface,
           f"AC {player.ac_eff} · HP {player.hp}/{player.max_hp} · "
           f"STR {player.stats['STR']} ({ability_mod(player.stats['STR']):+d})",
           (left.x + 12, left.y + 41), 10, T.PARCHMENT)

    stage = pygame.Rect(left.x + 10, left.y + 60, left.width - 20, 158)
    hud.inventory_model_rect = stage
    T.panel(surface, stage, (16, 15, 17), T.GOLD_DIM, 1, inner=False)
    # Soft stage spotlight behind the rotatable hero doll.
    glow_rect = pygame.Rect(stage.centerx - 74, stage.y + 18, 148, 118)
    pygame.draw.ellipse(surface, (27, 24, 31), glow_rect)
    try:
        draw_character_preview(surface, stage.inflate(-4, -2), player,
                               hud.inventory_yaw)
    except Exception:
        T.text(surface, "A hősmodell nem rajzolható", (stage.centerx, stage.centery),
               12, T.PARCHMENT_DIM, align="center")
    T.text(surface, "Húzd a hőst: 360° forgatás",
           (stage.x + 6, stage.bottom - 15), 9, T.PARCHMENT_DIM, shadow=False)

    ptr = getattr(game, "_inv_ptr", None)
    dragging = False
    drag_kind = drag_key = None
    if (isinstance(ptr, dict) and ptr.get("mode") == "item"
            and ptr.get("source") == "grid"):
        dragging = True
        drag_kind = ptr.get("kind")
        drag_key = ptr.get("key")

    slot_rects = _slot_rects(left)
    hover_slot: tuple[str, str, str] | None = None
    for slot, short in EQUIP_SLOT_DEFS:
        rect = slot_rects[slot]
        hud.inventory_equip_slots.append((rect, slot))
        _draw_equip_slot(hud, surface, player, rect, slot, short, dragging,
                         drag_kind, drag_key, mouse_pos)
        key = equipped_key_for_slot(player, slot)
        if (not dragging and key and rect.collidepoint(mouse_pos)
                and slot not in hud.inventory_x_slots):
            hover_slot = (equipment_slot_kind(key) or "consumable", key,
                          SLOT_DISPLAY_NAMES.get(slot, slot))

    y = left.y + 380
    for row in range(2):
        for col in range(3):
            index = row * 3 + col
            if index >= len(STAT_KEYS):
                continue
            stat = STAT_KEYS[index]
            value = player.stats[stat]
            T.text(surface, f"{stat} {value} ({ability_mod(value):+d})",
                   (left.x + 12 + col * 93, y + row * 20), 10, T.PARCHMENT,
                   shadow=False)
    keys = ", ".join(f"{floor}. szint" for floor in sorted(player.keys))
    T.text(surface, _fit_text(f"Szintkulcs: {keys or 'nincs'}", 276, 9),
           (left.x + 12, left.bottom - 22), 9, (214, 186, 110), shadow=False)

    # ------------------------------------------------------------------
    # Right: 5 x 6 paged grid (up to 5 x 30) + filter button
    # ------------------------------------------------------------------
    T.panel(surface, right, (22, 19, 16), T.GOLD_DIM, 2)
    T.text(surface, "Hátizsák", (right.x + 12, right.y + 9), 13, T.GOLD,
           bold=True)
    filter_index = hud.inventory_filter_index % len(hud.inventory_filters)
    filter_name, filter_mode = hud.inventory_filters[filter_index]
    filter_rect = pygame.Rect(right.right - 116, right.y + 7, 104, 24)
    hud.inventory_filter_rect = filter_rect
    f_hover = filter_rect.collidepoint(mouse_pos)
    T.panel(surface, filter_rect, (54, 44, 30) if f_hover else (32, 27, 22),
            T.GOLD_BRIGHT if f_hover else T.GOLD_DIM, 1)
    T.text(surface, f"Szűrő: {filter_name}", (filter_rect.centerx,
                                              filter_rect.y + 5), 10,
           T.GOLD_BRIGHT if f_hover else T.PARCHMENT, align="center")
    def upgrade_of(key: str) -> int:
        return gear_visible_upgrade(key, player)

    equipped_keys = {player.weapon_key, player.armor_key,
                     player.helm_key, player.shield_key}
    equipped_keys.discard(None)
    last_upgraded = getattr(player, "last_upgraded_key", None)
    weapons: list[tuple[str, str]] = []
    gear_rows: list[tuple[str, str]] = []
    consumables: list[tuple[str, str]] = []
    for weapon_key in player.weapons:
        if player.item_count(weapon_key) > 0:
            weapons.append(("weapon", weapon_key))
    for key in sorted(player.inventory):
        if player.item_count(key) <= 0:
            continue
        base = player.gear_base(key)
        if base in ARMORS or base in SHIELDS:
            kind = ("helm" if is_helm(base) else
                    ("armor" if base in ARMORS else "shield"))
            gear_rows.append((kind, key))
    for key in sorted(player.inventory):
        if player.item_count(key) <= 0:
            continue
        base = player.gear_base(key)
        if base in CONSUMABLES or (base in KEYS and base != "floor_key"):
            consumables.append(("consumable" if base in CONSUMABLES else "key",
                                key))

    def gear_order(pair):
        key = pair[1]
        return (0 if key == last_upgraded else 1,
                0 if key in equipped_keys else 1,
                -item_tier(key), split_upgrade(key)[0], key)

    weapons.sort(key=gear_order)
    gear_rows.sort(key=gear_order)
    consumables.sort(key=lambda pair: pair[1])
    entries = weapons + gear_rows + consumables
    if filter_mode == "weapon":
        entries = [e for e in entries if e[0] == "weapon"]
    elif filter_mode == "gear":
        entries = [e for e in entries if e[0] in ("armor", "helm", "shield")]
    elif filter_mode == "item":
        entries = [e for e in entries if e[0] not in
                   ("weapon", "armor", "helm", "shield")]

    per_page = hud.GRID_PER_PAGE
    pages = max(1, min(hud.GRID_MAX_PAGES,
                       -(-len(entries) // per_page) if entries else 1))
    hud.inventory_pages = pages
    hud.inventory_page = max(0, min(pages - 1, hud.inventory_page))
    page_entries = entries[hud.inventory_page * per_page:
                           (hud.inventory_page + 1) * per_page]
    area = pygame.Rect(right.x + 10, right.y + 38,
                       right.width - 20, right.height - 38 - 36)
    cells = hud._grid_cells(area)
    hovered: tuple[str, str] | None = None
    for index, (kind, key) in enumerate(page_entries):
        if index >= len(cells):
            break
        cell = cells[index]
        hover = cell.collidepoint(mouse_pos) and not dragging
        level = upgrade_of(key)
        equipped = ((key == player.weapon_key) if kind == "weapon" else
                    (key == player.armor_key) if kind == "armor" else
                    (key == player.helm_key) if kind == "helm" else
                    (key == player.shield_key) if kind == "shield" else False)
        unknown = item_unknown_for_player(key, player)
        is_gear = kind in ("weapon", "armor", "shield", "helm")
        hud._inventory_row_fill(
            surface, cell, level, unknown, hover,
            UPGRADE_GREEN if level else
            (T.GOLD_BRIGHT if equipped else
             (T.GOLD_DIM if hover else (52, 46, 38))),
            cursed=is_gear and is_cursed(key) and not unknown,
            blue=is_gear and not unknown and gear_row_blue(key, player))
        hud._grid_icon(surface, kind, key, player, cell)
        if (is_gear is False and player.gear_base(key) == "ankh"
                and getattr(player, "ankh_blessed", False)):
            _draw_blessed_ankh_blink(surface, cell)
        if equipped:
            T.text(surface, "X", (cell.x + 5, cell.y + 3), 12,
                   T.GOLD_BRIGHT, bold=True, shadow=False)
        if level:
            T.text(surface, f"+{level}", (cell.right - 4, cell.y + 2), 11,
                   UPGRADE_GREEN, bold=True, align="right", shadow=False)
        elif (is_gear and is_cursed(key)
              and gear_curse_visible(key, player)
              and not _safe_full_id(player, key)):
            T.text(surface, "!", (cell.right - 5, cell.y + 2), 12,
                   (250, 150, 140), bold=True, align="right", shadow=False)
        count = player.item_count(key)
        if count > 1:
            T.text(surface, f"x{count}", (cell.right - 4, cell.bottom - 15),
                   11, T.PARCHMENT, bold=True, align="right", shadow=False)
        dur_left, dur_max = thrown_durability(key, player)
        if dur_max:
            T.text(surface, f"{dur_left}/{dur_max}",
                   (cell.x + 4, cell.bottom - 14), 9,
                   (242, 118, 104) if dur_left <= 1 else T.PARCHMENT_DIM,
                   shadow=False)
        if player.is_kensai and kind in ("armor", "helm"):
            red = (226, 54, 48)
            cx, cy = cell.x + 12, cell.centery
            pygame.draw.line(surface, red, (cx - 6, cy - 6), (cx + 6, cy + 6), 2)
            pygame.draw.line(surface, red, (cx - 6, cy + 6), (cx + 6, cy - 6), 2)
        entry = None
        if kind == "weapon":
            entry = WEAPONS.get(player.gear_base(key))
        elif kind in ("armor", "helm"):
            entry = ARMORS.get(player.gear_base(key))
        elif kind == "shield":
            entry = SHIELDS.get(player.gear_base(key))
        else:
            entry = (CONSUMABLES.get(player.gear_base(key))
                     or KEYS.get(player.gear_base(key)))
        name = entry.name if entry is not None else player.gear_base(key)
        hud.inventory_rows.append((cell, kind, key, name))
        if hover:
            hovered = (kind, key)
    if not entries:
        T.text(surface, "Üres." if not filter_mode else "Nincs ilyen tárgy.",
               (right.centerx, right.y + 120), 14, T.PARCHMENT_DIM,
               align="center")
    elif len(entries) > hud.GRID_MAX_PAGES * per_page:
        T.text(surface, "A hátizsák megtelt - a további tárgyak nem férnek el.",
               (right.centerx, right.y + 22), 10, (226, 138, 116),
               align="center")
    hud.inventory_nav += hud._draw_pager(
        surface, mouse_pos, right.centerx, right.bottom - 28,
        hud.inventory_page, pages)

    # Dragged item ghost under the cursor (and slot target cue).
    if dragging and drag_key:
        ghost = pygame.Rect(int(mouse_pos[0]) + 12, int(mouse_pos[1]) + 10,
                            46, 46)
        ghost.clamp_ip(pygame.Rect(0, 0, 1280, 720))
        T.panel(surface, ghost, (38, 34, 26), LEGAL_SLOT_BORDER, 2,
                inner=False)
        try:
            hud._grid_icon(surface, drag_kind or "consumable", drag_key,
                           player, ghost)
        except Exception:
            pass
        target_slot = hud.inventory_slot_at(mouse_pos)
        if target_slot is not None:
            T.text(surface, SLOT_DISPLAY_NAMES.get(target_slot, ""),
                   (ghost.centerx, ghost.bottom + 3), 10, LEGAL_SLOT_HOVER,
                   align="center", bold=True)

    if hover_slot is not None:
        hud._item_tooltip(surface, game, mouse_pos, hover_slot[0],
                          hover_slot[1],
                          footer=f"{hover_slot[2]} · Bal klikk: vizsgálat")
    elif hovered is not None and not dragging:
        hud._item_tooltip(surface, game, mouse_pos, hovered[0], hovered[1])
    T.text(surface, "Húzd a tárgyat a slotra: felszerelés · Bal klikk: használat · "
                    "Jobb klikk: eldobás · Shift/középső: vizsgálat · "
                    "G: eldobás · 1-6 hosszan: gyorshely",
           (panel.centerx, panel.bottom - 26), 10, T.PARCHMENT_DIM,
           align="center")
    # Layout diagnostics: no clipped or overlapping interactive controls.
    controls = ([rect for rect, _slot in hud.inventory_equip_slots]
                + [filter_rect]
                + [rect for rect, _delta in hud.inventory_nav]
                + [rect for rect, _kind, _key, _name in hud.inventory_rows])
    hud.last_inventory_layout = T.validate_layout(controls, panel)
