"""The inventory screen: worn gear around the hero on the left, the backpack,
the item in hand and the ground on the right.

Everything can be dragged: from the backpack or the ground onto a slot, onto
the hero himself, onto a quick place, and back.  Places that would take the
dragged item glow.  A two-handed weapon paints a red X over the shield slot;
a Kensai has one over his armour and helmet slots.
"""

from __future__ import annotations

import math
from functools import lru_cache

import pygame

from game.core import jewels
from game.core.dice_and_rules import STAT_KEYS
from game.data import weights
from game.data.items import (
    ARMORS, CONSUMABLES, KEYS, SHIELDS, WEAPONS, dice_range, upgrade_damage, gear_curse_visible,
    gear_fully_identified, gear_row_blue, gear_visible_upgrade, is_cursed, is_helm,
    is_thrown_weapon, item_display_name, item_tier, item_unknown_for_player, strength_missing,
    split_tag, split_upgrade, thrown_durability, visible_key,
)
from game.data.jewelry import FIELDS, is_jewel, is_ring, jewel_of, slot_fits
from game.data.strength import weak_grip_text
from game.render3d.preview import draw_character_preview
from game.ui import stone_frame as F
from game.ui import theme as T
from game.ui.item_examiner import examine_details, examine_kind
from game.ui.item_grid import item_category

UPGRADE_GREEN = (124, 224, 128)
LEGAL_SLOT_BORDER = (255, 250, 184)
RED_X = (232, 58, 50)
WARN = (244, 92, 72)
# Cached white blink overlay per cell size (reused, never re-allocated).
_BLINK_OVERLAYS: dict[tuple[int, int], pygame.Surface] = {}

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
#: Places that wait for gear the game does not have yet.
RESERVED_SLOTS = {"gloves": "Kesztyű", "cloak": "Köpeny", "boots": "Csizma", "belt": "Öv"}

# ------------------------------------------------------------------- layout
SIZE = 54
SLOT_POS = {
    "armor": (325, 62), "gloves": (385, 62), "helm": (445, 62), "necklace": (505, 62),
    "ring_1": (270, 300), "shield": (564, 200), "ring_2": (564, 300),
    "cloak": (356, 420), "boots": (416, 420), "belt": (476, 420), "weapon": (30, 182),
}
FIGURE = pygame.Rect(340, 134, 208, 270)
QUIVER = tuple(pygame.Rect(30 + i * 60, 90, SIZE, SIZE) for i in range(3))
QUICK_WEAPONS = tuple(pygame.Rect(88 + i * 58, 182, SIZE, SIZE) for i in range(3))
QUICK_ITEMS = tuple(pygame.Rect(30 + i % 3 * 60, 274 + i // 3 * 56, 52, 52) for i in range(6))
POWERS = tuple(pygame.Rect(30 + i * 58, 418, 52, 52) for i in range(4))
STATS = tuple(pygame.Rect(24 + i % 2 * 298, 484 + i // 2 * 92, 292, 84) for i in range(4))
ABILITIES = pygame.Rect(26, 672, 588, 28)
BAG = pygame.Rect(654, 62, 602, 260)
MESSAGE = pygame.Rect(654, 326, 600, 26)
PICTURE = pygame.Rect(662, 372, 170, 170)
DETAIL = pygame.Rect(850, 364, 404, 186)
GROUND = tuple(pygame.Rect(654 + i * 75, 600, 71, 71) for i in range(8))
GROUND_AREA = pygame.Rect(650, 560, 610, 146)
CLOSE = pygame.Rect(586, 22, 26, 26)
LOAD_BAR = pygame.Rect(1030, 34, 210, 14)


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


def equipment_slot_kind(key: str | None) -> str | None:
    """Which kind of place a piece of gear belongs to."""
    if not key:
        return None
    if is_jewel(key):
        return jewel_of(key).kind
    base = split_upgrade(key)[0]
    if base in WEAPONS:
        return "weapon"
    if base in ARMORS:
        return "helm" if is_helm(base) else "armor"
    if base in SHIELDS:
        return "shield"
    return None


def fits_slot(slot: str, key: str | None) -> bool:
    return slot_fits(slot, key) if is_jewel(key) else equipment_slot_kind(key) == slot


def equipped_key_for_slot(player, slot: str) -> str | None:
    if player is None or slot not in SLOT_DISPLAY_NAMES:
        return None
    return getattr(player, FIELDS.get(slot, f"{slot}_key"), None) or None


def slot_allows_item(player, slot: str, kind: str | None, key: str) -> bool:
    """True when ``key`` can legally be dropped into ``slot`` right now."""
    if player is None or not key or not fits_slot(slot, key) or not player.item_count(key):
        return False
    return not player.equip_block_reason(key)


def worn_copies(player, key: str) -> int:
    """How many copies the hero has on: they are not in the backpack."""
    if is_jewel(key):
        return jewels.worn_count(player, key)
    if key == player.weapon_key and is_thrown_weapon(key):
        return player.item_count(key)               # the whole bundle is in hand
    return int(key in (player.weapon_key, player.armor_key, player.helm_key, player.shield_key))


def quick_weapons(player) -> list[str]:
    """The next blades after the one in hand, in the order of the backpack."""
    return [key for key in player.weapons if key != player.weapon_key and player.item_count(key) > 0
            and not is_thrown_weapon(key)][:len(QUICK_WEAPONS)]


def quiver(player) -> list[str]:
    return [key for key in player.weapons
            if player.item_count(key) > 0 and is_thrown_weapon(key)][:len(QUIVER)]


def bag_entries(player) -> list[tuple[str, str]]:
    """(kind, key) of everything in the backpack, best gear first."""
    last = getattr(player, "last_upgraded_key", None)
    found = {"weapon": [], "gear": [], "other": []}
    for key in dict.fromkeys((*player.weapons, *sorted(player.inventory))):
        base = player.gear_base(key)
        if player.item_count(key) - worn_copies(player, key) <= 0 or base == "floor_key":
            continue
        kind = examine_kind(key)
        group = "weapon" if kind == "weapon" else "gear" if kind in ("armor", "helm", "shield") else "other"
        if group != "other" or base in CONSUMABLES or base in KEYS:
            found[group].append((kind, key))

    def order(pair):
        key = pair[1]
        return (key != last, -item_tier(key), split_upgrade(key)[0], -gear_visible_upgrade(key, player),
                visible_key(key, player), split_tag(key)[1])

    return sorted(found["weapon"], key=order) + sorted(found["gear"], key=order) \
        + sorted(found["other"], key=lambda pair: pair[1])


def _fit_text(text: str, max_width: int, size: int, bold: bool = False) -> str:
    text = str(text)
    if T.text_width(text, size, bold) <= max_width:
        return text
    while len(text) > 1 and T.text_width(text + "…", size, bold) > max_width:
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


# --------------------------------------------------------------- background
def _heading(surface, rect, text: str) -> None:
    F.tray(surface, rect)
    r = pygame.Rect(rect)
    T.text(surface, text, (r.centerx, r.centery - 9), 15, F.TEXT, bold=True, align="center")


@lru_cache(maxsize=1)
def _background() -> pygame.Surface:
    """Everything that never changes, painted once."""
    s = pygame.Surface((1280, 720))
    s.blit(F.rock(1280, 720, F.tone(F.WALL, 0.80), 2, 1.0, 46), (0, 0))
    F.raised(s, (10, 8, 620, 704), 11)
    F.raised(s, (638, 8, 632, 704), 12)
    F.tray(s, (26, 18, 588, 34))
    T.text(s, "Felszerelés", (120, 18), 25, F.TITLE, bold=True, align="center", title=True)
    for rect, text in (((26, 62, 232, 22), "Tegez"), ((26, 154, 232, 22), "Gyorsfegyver"),
                       ((26, 246, 232, 22), "Gyorstárgy (1–6)"), ((26, 390, 232, 22), "Szuperképesség")):
        _heading(s, rect, text)
    for rects, sign in ((QUIVER, "quiver"), (QUICK_WEAPONS, "weapon"), (QUICK_ITEMS, "item"), (POWERS, "power")):
        for rect in rects:
            s.blit(F.slot(rect.w, sign), rect)
    for slot, pos in SLOT_POS.items():
        s.blit(F.slot(SIZE, "ring" if slot.startswith("ring") else slot), pos)
    r = FIGURE
    s.blit(F.rock(r.w, r.h, F.tone(F.WALL, 0.86), 9, 0.8, 5), r)
    light = pygame.Surface(r.size, pygame.SRCALPHA)
    for i in range(24):
        pygame.draw.ellipse(light, (226, 190, 128, 4), pygame.Rect(0, 0, r.w, r.h).inflate(-r.w * i // 26, -r.h * i // 26))
    s.blit(light, r)
    F.gilded(s, r)
    for index, (rect, kind) in enumerate(zip(STATS, ("shield", "sun", "star", "ring"))):
        F.tray(s, (rect.x + 72, rect.y, rect.w - 72, rect.h), seed=20 + index)
        F.badge(s, (rect.x + 36, rect.centery), 26, kind)
    F.tray(s, ABILITIES)
    F.tray(s, (654, 18, 600, 34))
    T.text(s, "Hátizsák", (740, 18), 25, F.TITLE, bold=True, align="center", title=True)
    F.coins(s, 850, 40)
    F.tray(s, LOAD_BAR, cut=3)
    F.tray(s, MESSAGE)
    s.blit(F.rock(PICTURE.w, PICTURE.h, F.tone(F.WALL, 0.8), 9, 0.8), PICTURE)
    F.gilded(s, PICTURE, 7)
    F.tray(s, DETAIL)
    _heading(s, (654, 564, 600, 24), "Föld")
    for rect in GROUND:
        s.blit(F.slot(rect.w), rect)
    T.text(s, "Húzd a helyére, a hősre vagy a földre · Kattintás: felvétel, használat · "
              "Jobb klikk: eldobás · Shift: vizsgálat", (954, 685), 11, F.DIM, align="center")
    return s


# -------------------------------------------------------------------- parts
class _Painter:
    def __init__(self, hud, surface, game, mouse) -> None:
        self.hud, self.s, self.game, self.mouse = hud, surface, game, mouse
        self.player = game.player
        ptr = getattr(game, "_inv_ptr", None)
        moving = isinstance(ptr, dict) and ptr.get("mode") == "item" and ptr.get("key")
        self.drag = ptr if moving else None
        self.drag_key = ptr["key"] if moving else None
        self.hovered: str | None = None

    def item(self, rect, key: str, count: int = 0, tab: str = "") -> None:
        """Icon, wash and marks of one item in its place."""
        s, player, kind = self.s, self.player, examine_kind(key)
        gear = kind in ("weapon", "armor", "shield", "helm") or is_ring(key)
        unknown, level = item_unknown_for_player(key, player), gear_visible_upgrade(key, player)
        cursed = gear and is_cursed(key) and not unknown
        wash = (178, 38, 44, 122) if cursed else (150, 110, 214, 92) if unknown else \
            (65, 105, 225, 104) if gear and gear_row_blue(key, player) else None
        blocked = gear and bool(player.equip_block_reason(key)) and not cursed
        if blocked:
            wash = (170, 28, 30, 118)
        if wash:
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            layer.fill(wash)
            s.blit(layer, rect)
        self.hud._grid_icon(s, kind, key, player, rect.inflate(4, 4), front=True)
        if player.gear_base(key) == "ankh" and getattr(player, "ankh_blessed", False):
            _draw_blessed_ankh_blink(s, rect)
        if level:
            T.text(s, f"+{level}", (rect.right - 4, rect.y + 2), 12, UPGRADE_GREEN, bold=True, align="right")
        elif cursed and gear_curse_visible(key, player) and not gear_fully_identified(key, player):
            T.text(s, "!", (rect.right - 5, rect.y + 2), 13, (250, 150, 140), bold=True, align="right")
        if count > 1:
            T.text(s, count, (rect.right - 5, rect.bottom - 17), 12, (250, 232, 170), bold=True, align="right")
        if gear and strength_missing(key, player):
            # Too heavy for this hero: a red frame and the strength it takes.
            pygame.draw.rect(s, (214, 48, 40), rect.inflate(-2, -2), 2)
            tag = pygame.Rect(rect.x + 2, rect.bottom - 17, 40 if rect.w > 53 else 34, 15)
            pygame.draw.rect(s, (96, 14, 12), tag)
            pygame.draw.rect(s, (214, 48, 40), tag, 1)
            T.text(s, f"ERŐ {player.strength + strength_missing(key, player)}", tag.move(0, 1).midtop, 10 if rect.w > 53 else 9,
                   (255, 196, 180), bold=True, align="center")
        left, most = thrown_durability(key, player)
        if most and rect.w > 53:
            T.text(s, f"{left}/{most}", (rect.x + 4, rect.bottom - 14), 9,
                   (242, 118, 104) if left <= 1 else F.DIM)
        if tab:
            T.text(s, tab, (rect.x + 4, rect.y + 2), 11, F.DIM)
        if rect.collidepoint(self.mouse) and not self.drag:
            self.hovered = key
            pygame.draw.rect(s, T.GOLD_BRIGHT, rect, 1)

    def lit(self, rect) -> None:
        """This place would take the dragged item."""
        self.s.blit(F.halo(rect.w), (rect.x - 10, rect.y - 10))
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        layer.fill((*F.GLOW, 60))
        self.s.blit(layer, rect)
        pygame.draw.rect(self.s, LEGAL_SLOT_BORDER, rect, 2)

    # ------------------------------------------------------------ left half
    def worn(self) -> None:
        hud, player = self.hud, self.player
        for slot, _short in EQUIP_SLOT_DEFS:
            rect = pygame.Rect(SLOT_POS[slot], (SIZE, SIZE))
            hud.inventory_equip_slots.append((rect, slot))
            key = equipped_key_for_slot(player, slot)
            lifted = self.drag is not None and self.drag.get("slot") == slot
            if key and not lifted:
                self.s.blit(F.slot(SIZE), rect)
                self.item(rect, key, player.item_count(key) if is_thrown_weapon(key) else 0)
            if slot == "weapon":
                pygame.draw.rect(self.s, (236, 196, 92), rect, 2)
            if (slot in ("helm", "armor") and getattr(player, "is_kensai", False)) \
                    or (slot == "shield" and getattr(player, "two_handed", False)):
                _draw_red_x(self.s, rect)
                hud.inventory_x_slots.append(slot)
                if slot != "shield":
                    hud.kensai_slots.append((rect, "Sisak" if slot == "helm" else "Páncél"))
            if self.drag and not lifted and slot_allows_item(player, slot, None, self.drag_key):
                hud.inventory_legal_slots.append(slot)
                self.lit(rect)
        hud.inventory_reserved = [(pygame.Rect(SLOT_POS[slot], (SIZE, SIZE)), slot) for slot in RESERVED_SLOTS]

    def figure(self) -> None:
        self.hud.inventory_model_rect = FIGURE
        shadow = pygame.Surface(FIGURE.size, pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 100), (FIGURE.w * 0.18, FIGURE.h * 0.87, FIGURE.w * 0.64, FIGURE.h * 0.10))
        self.s.blit(shadow, FIGURE)
        draw_character_preview(self.s, FIGURE.inflate(-8, -6), self.player, self.hud.inventory_yaw, close=True)
        if self.drag and self.drag.get("source") != "slot" and self.game.inventory_figure_takes(self.drag_key):
            pygame.draw.rect(self.s, LEGAL_SLOT_BORDER, FIGURE.inflate(-2, -2), 2)

    def quick(self) -> None:
        hud, player, held = self.hud, self.player, self.drag_key
        for places, keys, name in ((QUIVER, quiver(player), "quiver"),
                                   (QUICK_WEAPONS, quick_weapons(player), "quick_weapon")):
            for index, rect in enumerate(places):
                key = keys[index] if index < len(keys) else None
                hud.inventory_quick.append((rect, name, index, key))
                if key:
                    self.s.blit(F.slot(rect.w), rect)
                    self.item(rect, key, player.item_count(key) if name == "quiver" else 0)
                    if key == player.weapon_key:
                        pygame.draw.rect(self.s, (236, 196, 92), rect, 2)
        for index, rect in enumerate(QUICK_ITEMS):
            key = player.quick_slots[index] if index < len(player.quick_slots) else ""
            hud.inventory_quick.append((rect, "quick_item", index, key))
            if key == "attack" or key in player.abilities:
                self.s.blit(F.slot(rect.w), rect)
                ability = player.abilities.get(key)
                hud._draw_icon(self.s, key, rect.inflate(-16, -16), True, ability.icon if ability else None)
                T.text(self.s, index + 1, (rect.x + 4, rect.y + 2), 11, F.DIM)
            elif key and player.item_count(key) > 0:
                self.s.blit(F.slot(rect.w), rect)
                self.item(rect, key, player.item_count(key), str(index + 1))
            else:
                T.text(self.s, index + 1, (rect.x + 4, rect.y + 2), 11, F.DIM)
            if held and self.game.quick_item_takes(held):
                self.lit(rect)
        if held and equipment_slot_kind(held) == "weapon" and self.drag.get("source") != "slot":
            for rect in QUIVER if is_thrown_weapon(held) else QUICK_WEAPONS:
                self.lit(rect)
        selected = getattr(self.game, "super_slot_selected", None)
        for index, key in enumerate(player.super_slots[:len(POWERS)]):
            rect, ability = POWERS[index], player.abilities.get(key)
            hud.super_slot_rects.append((rect, index))
            if ability is not None:
                self.s.blit(F.slot(rect.w), rect)
                hud._draw_icon(self.s, key, rect.inflate(-14, -14), True, ability.icon)
            if selected == index or rect.collidepoint(self.mouse):
                pygame.draw.rect(self.s, T.GOLD_BRIGHT, rect, 2)

    def numbers(self) -> None:
        """The four medallions, each with where its number comes from."""
        s, player = self.s, self.player
        T.text(s, f"{player.name} · {player.level}. szintű {player.class_name}", (574, 26), 15, F.TEXT, align="right")
        hot = CLOSE.collidepoint(self.mouse)
        T.text(s, "✕", (CLOSE.centerx, CLOSE.y + 2), 18, T.GOLD_BRIGHT if hot else F.DIM, bold=True, align="center")
        for rect, (values, lines) in zip(STATS, _numbers(player)):
            for index, value in enumerate(values):
                T.text(s, value, (rect.x + 36, rect.centery - (12 if len(values) == 1 else 19 - 19 * index)),
                       20 if len(values) == 1 else 15, (250, 240, 214), bold=True, align="center")
            for index, line in enumerate(lines[:4]):
                T.text(s, _fit_text(line, rect.w - 88, 13), (rect.x + 82, rect.y + 5 + index * 19),
                       14 if not index else 13, F.TITLE if not index else F.TEXT, bold=not index)
        for index, stat in enumerate(STAT_KEYS):
            value = player.strength if stat == "STR" else player.stats[stat]
            T.text(s, f"{STAT_LABELS.get(stat, stat)} {value}", (ABILITIES.x + 50 + index * 98, ABILITIES.y + 5),
                   14, F.TEXT, align="center")

    # ----------------------------------------------------------- right half
    def bag(self) -> None:
        hud, player, s = self.hud, self.player, self.s
        hud.inventory_grid_rect = BAG
        T.text(s, f"{player.gold} arany", (1006, 26), 15, F.TITLE, bold=True, align="right")
        load, limit = weights.load_of(player), weights.limit_of(player)
        over = weights.burden(player) > 0
        T.text(s, f"{weights.pounds(load)} / {limit} font", (LOAD_BAR.centerx, 17), 14,
               WARN if over else F.TEXT, align="center")
        fill = pygame.Rect(LOAD_BAR.x + 3, LOAD_BAR.y + 3, int((LOAD_BAR.w - 6) * min(1.0, load / limit)), 8)
        pygame.draw.rect(s, (176, 40, 34) if over else (150, 118, 52), fill)
        pygame.draw.rect(s, (240, 120, 96) if over else (236, 204, 120), (*fill.topleft, fill.w, 3))

        def tab(rect, label, active, hover) -> None:
            F.tray(s, rect, cut=3)
            if active or hover:
                pygame.draw.rect(s, F.TITLE if active else F.EDGE, rect, 1)
            T.text(s, _fit_text(label, rect.w - 4, 12), (rect.centerx, rect.y + 3), 12,
                   F.TITLE if active else F.DIM, bold=active, align="center")

        def cell(rect, _visible, payload, _hover) -> None:
            s.blit(F.slot(rect.w), rect)
            if payload is None:
                return
            kind, key = payload
            count = player.item_count(key) - worn_copies(player, key)
            if self.drag and self.drag.get("source") == "grid" and key == self.drag_key:
                count -= 1
                if count <= 0:
                    return
            self.item(rect, key, count)
            hud.inventory_rows.append((rect, kind, key, player.gear_base(key)))

        hud.bag_grid.draw(s, BAG, [
            (item_category(player.gear_base(key)), gear_visible_upgrade(key, player) > 0, (kind, key))
            for kind, key in bag_entries(player)], self.mouse, cell, draw_tab=tab)
        if self.drag and self.drag.get("source") in ("slot", "ground"):
            pygame.draw.rect(s, LEGAL_SLOT_BORDER, hud.bag_grid.view.inflate(6, 6), 2)

    def ground(self) -> None:
        for rect, item in zip(GROUND, self.game.items_at_feet()):
            self.hud.inventory_ground.append((rect, item))
            if self.drag is None or self.drag.get("item") is not item:
                self.item(rect, item.key)
        if self.drag and self.drag.get("source") != "ground":
            pygame.draw.rect(self.s, F.EDGE, GROUND_AREA, 2)

    def detail(self) -> None:
        """The item under the cursor, large and in words."""
        hud, s, player = self.hud, self.s, self.player
        key = self.drag_key or self.hovered
        if key:
            hud.inventory_focus = key
        key = hud.inventory_focus or player.weapon_key
        if not key:
            return
        kind = examine_kind(key)
        hud._grid_icon(s, kind, key, player, PICTURE.inflate(-4, -4), front=True)
        info = examine_details(self.game, kind, key)
        T.text(s, _fit_text(info["title"], DETAIL.w - 28, 18, True), (DETAIL.x + 14, DETAIL.y + 8), 18,
               F.TITLE, bold=True)
        rows = [(line, UPGRADE_GREEN) for line in _facts(player, key, info)][:4]
        missing = strength_missing(key, player)
        if missing:
            rows.insert(0, (f"Kevés az erőd (-{missing})! " + (
                weak_grip_text(missing).capitalize() if kind == "weapon" else f"Páncélosztály +{min(4, missing)}"), WARN))
        text = T.wrap_text((f"{jewel_of(key).effect} {jewel_of(key).text}" if is_ring(key) else jewel_of(key).text)
                           if is_jewel(key) else info["description"], T.get_font(13), DETAIL.w - 28)
        rows += [(line, F.TEXT) for line in text][:8 - len(rows)]
        for index, (line, color) in enumerate(rows):
            T.text(s, _fit_text(line, DETAIL.w - 28, 13), (DETAIL.x + 14, DETAIL.y + 34 + index * 18), 13, color)

    def message(self) -> None:
        player, color = self.player, F.TEXT
        burden = weights.burden(player)
        if self.drag:
            text, color = f"{item_display_name(self.drag_key, player)}: engedd el egy világító helyen.", F.TITLE
        elif burden:
            step = weights.BURDENS[burden]
            text, color = f"{step.name}: {step.text}", WARN
        elif self.game.toast_timer > 0 and self.game.toast_text:
            text = self.game.toast_text
        else:
            keys = ", ".join(f"{floor}." for floor in sorted(player.keys))
            synergy = ", ".join(rule.name for rule in player.gear_synergies())
            text = f"Szintkulcs: {keys or 'nincs'}" + (f" · Összhang: {synergy}" if synergy else "")
        T.text(self.s, _fit_text(text, MESSAGE.w - 24, 14), (MESSAGE.x + 12, MESSAGE.y + 4), 14, color)

    def ghost(self) -> None:
        """The dragged item hangs from the cursor."""
        if not self.drag:
            return
        rect = pygame.Rect(0, 0, 68, 68)
        rect.center = int(self.mouse[0]) - 6, int(self.mouse[1]) - 14
        rect.clamp_ip(pygame.Rect(0, 0, 1280, 720))
        shadow = pygame.Surface((68, 68), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 110), (10, 46, 50, 18))
        self.s.blit(shadow, rect.move(6, 8))
        self.hud._grid_icon(self.s, examine_kind(self.drag_key), self.drag_key, self.player, rect, front=True)


STAT_LABELS = {"STR": "ERŐ", "DEX": "ÜGY", "CON": "ÁLL", "INT": "INT", "WIS": "BÖL", "CHA": "KAR"}


def _signed(parts) -> str:
    return " · ".join(f"{name} {value:+d}" for name, value in parts if value) or "nincs módosító"


def _numbers(player) -> list[tuple[tuple, tuple]]:
    """Value(s) and explanation of armour class, life, THAC0 and damage."""
    ac = player.ac_parts()
    strength, proficiency, other = player.hit_mods()
    hidden = player.weapon_upgrade() - player.weapon_curse()
    shown = gear_visible_upgrade(player.weapon_key, player) if player.weapon_key else 0
    if player.weapon_key and gear_fully_identified(player.weapon_key, player):
        shown = hidden
    other += shown - hidden                         # an unknown +N or curse stays unknown
    low, high = dice_range(player.weapon.dice, upgrade_damage(player.weapon, shown), max(0, -shown))
    bonus = player.damage_bonus()
    if player.is_kensai:
        armour = ("Kensai: páncél nélkül véd",)
    else:
        armour = (_signed((("páncél", ac["armor"]), ("sisak", ac["helm"]), ("pajzs", ac["shield"]))),
                  _signed((("ügyesség", ac["dex"]), ("ékszer", ac["jewel"]), ("hatás", ac["status"]))),
                  _signed((("összhang", ac["gear"]), ("egyéb", ac["misc"] + ac.get("proficiency", 0)))))
    return [
        ((player.ac_eff,), (f"Páncélosztály {player.ac_eff} (alap 10)" if player.ac_eff == player.ac_raw else
                             f"Páncélosztály {player.ac_eff} (nyers {player.ac_raw})", *armour)),
        ((player.hp, player.max_hp), (
            f"Életerő {player.hp} / {player.max_hp}",
            f"ékszer {player.jewel_hp:+d}" if player.jewel_hp else "minden szintlépéskor nő",
            f"Stamina {int(player.stamina)} / {int(player.max_stamina)}",
            f"{player.hunger_label} {player.hunger_clock_text()}")),
        ((max(1, player.thac0 - strength - proficiency - other),), (
            f"THAC0 (alap {player.thac0})", _signed((("erő", -strength), ("gyakorlat", -proficiency))),
            _signed((("felszerelés", -other),)), "alacsonyabb a jobb")),
        ((max(1, low + bonus), max(1, high + bonus)), (
            f"Sebzés {max(1, low + bonus)}–{max(1, high + bonus)}",
            _fit_text(item_display_name(player.weapon_key, player) if player.weapon_key else "Puszta kéz", 200, 13),
            _signed((("erő, ékszer, összhang", bonus),)), f"hatótáv {player.weapon.reach:.1f} mező".replace(".", ","))),
    ]


def _facts(player, key: str, info: dict) -> list[str]:
    """The short, green lines: what the item does and what it weighs."""
    facts = [jewels.effect_text(key, player)] if is_jewel(key) else [
        line for line in info["stats"] if not line.startswith(("Típus", "Erőszint-követelmény (STR): nincs"))][:3]
    count, weight = player.item_count(key), weights.item_weight(key)
    line = f"Súly: {weights.pounds(weight)} font" if weight else "Nincs súlya"
    return facts + [line + (f" · {count} db: {weights.pounds(weight * count)}" if count > 1 and weight else "")]


def draw_inventory_panel(hud, surface, game, mouse_pos) -> None:
    hud.inventory_panel = pygame.Rect(0, 0, 1280, 720)
    hud.inventory_close_rect = CLOSE
    hud.inventory_quick, hud.inventory_ground = [], []
    surface.blit(_background(), (0, 0))
    paint = _Painter(hud, surface, game, mouse_pos)
    paint.figure()
    paint.worn()
    paint.quick()
    paint.numbers()
    paint.bag()
    paint.ground()
    paint.detail()
    paint.message()
    paint.ghost()
    # Layout diagnostics: no clipped or overlapping interactive controls.
    controls = ([rect for rect, _slot in hud.inventory_equip_slots]
                + [rect for rect, *_rest in hud.inventory_quick]
                + [rect for rect, _category in hud.bag_grid.tabs]
                + [rect for rect, *_rest in hud.inventory_rows]
                + [FIGURE, *POWERS, *GROUND])
    hud.last_inventory_layout = T.validate_layout(controls, hud.inventory_panel)
