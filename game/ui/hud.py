"""Baldur's Gate 1 inspired HUD and overlays."""

from __future__ import annotations

import math

import pygame

from game.config import VIEW_H, VIEW_W, LOGICAL_W, LOGICAL_H, HUD_H, TILE
from game.core.combat_log import FILTER_OPTIONS
from game.core.dew import (
    DEW_VIAL_MAX, clamp_dew, dew_vial_heal_amount, dew_vial_stage,
)
from game.core.dice_and_rules import ability_mod
from game.core import amulet, class_talents
from game.core.talents import prep_level
from game.data.weights import burden
from game.data.plants import is_seed
from game.data.wands import is_wand, recharge_time, wand_lines, wand_summary
from game.ui.alchemy_panel import draw_alchemy_panel
from game.ui.talent_icons import draw_talent_icon
from game.ui.almanac_panel import draw_almanac_panel
from game.ui.talent_panel import draw_talent_panel
from game.core.keybinds import ACTION_LABELS, KEY_SECTIONS, SETTINGS_ACTIONS, key_name
from game.core.save_txt import list_slots, save_block_reason
from game.core.gladiator import (COMBO_DEFS, COMBO_TIMEOUT, unlocked_combos)
from game.data.abilities import ability_damage_text
from game.core import jewels
from game.data.jewelry import JEWELRY, is_ring
from game.data.strength import weak_grip_text
from game.data.items import (ARMORS, CONSUMABLES, KEYS, MAX_UPGRADE, strength_needed, upgrade_limit,
                            PROFICIENCY_CATEGORIES, PROFICIENCY_HINTS, PROFICIENCY_MAX,
                            proficiency_rank,
                            SHIELDS, WEAPONS, curse_level, weapon_damage_text,
                            enchantment_of, gear_curse_visible,
                            armor_value_known, gear_fully_identified, gear_row_blue,
                            gear_visible_upgrade,
                            split_tag, visible_enchantment, visible_key,
                            is_cursed, is_helm, is_potion, is_scroll,
                            is_thrown_weapon, item_buy_price, item_display_color,
                            item_display_name, item_name, item_tier,
                            item_unknown_for_player, item_visual,
                            protection_text, resolve_shortcut_icon, split_upgrade,
                            thrown_durability, upgrade_labels)
from game.data.item_lore import (item_description,
                                 unknown_potion_description)
from game.paths import save_dir
from game.render3d.preview import YAW as AMULET_YAW
from game.render3d.preview import draw_character_preview, draw_item_preview, face_pose
from game.ui import theme as T
from game.ui.inventory_panel import draw_inventory_panel
from game.ui.item_grid import ItemGrid, PagedGrid, item_category
from game.ui.living_portrait import LivingPortrait
from game.ui.portraits import class_portrait, portrait_or_badge

UPGRADE_GREEN = (124, 224, 128)
HIDDEN_UPGRADE_TEXT = "A fejlesztési szint rejtve"
# Pale lemon yellow: a legal equip target while dragging an item.
LEGAL_SLOT_FILL = (252, 246, 166, 64)
LEGAL_SLOT_BORDER = (255, 250, 184)
LEGAL_SLOT_HOVER = (255, 252, 202)
RED_X = (232, 58, 50)


def boss_bar_color(boss):
    """Grey while invulnerable, red while the boss can be hurt."""
    return T.INVULN_GREY if getattr(boss, "invulnerable", False) else T.BLOOD


def boss_bar_engaged(level, boss, player) -> bool:
    """True when the boss fight is joined and the HP bar should be shown."""
    if boss is None or not getattr(boss, "alive", False):
        return False
    # A dormant boss (DM-300 before any blue crystal enters the hero's
    # FOV/LOS) never shows the boss HP bar or a combat trigger.
    if getattr(boss, "dormant", False):
        return False
    engaged = bool(getattr(boss, "aggro", False)) \
        or boss.hp < boss.max_hp
    if not engaged and player is not None:
        try:
            engaged = (math.hypot(boss.x - player.x, boss.y - player.y)
                       <= 18 * 32 and
                       level.has_los((boss.x, boss.y), (player.x, player.y)))
        except (AttributeError, TypeError):
            engaged = True
    return bool(engaged)

# The seven visible equipment slots on the left character panel.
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

DAMAGE_TYPE_TEXT = {
    "physical": "fizikai",
    "fire": "tűz",
    "poison": "méreg",
    "cold": "hideg",
    "holy": "szent",
    "acid": "sav",
}

LOG_COLORS = {
    "combat": T.PARCHMENT,
    "damage": (226, 138, 116),
    "magic": (154, 196, 234),
    "boss": (224, 138, 222),
    "loot": (226, 198, 110),
    "warning": (238, 168, 74),
    "break": (240, 78, 70),
    "system": (164, 196, 156),
    "heal": (150, 228, 170),
    "item": (226, 198, 110),
    "status": (238, 190, 112),
}

def _paginate_lines(lines: list, row_h: int, available: int) -> tuple[int, list]:
    """Split mixed header/row lines into pages that fit ``available`` pixels.

    The pages are then balanced, so a second page never holds one lone row.
    """
    if not lines:
        return 1, [[]]
    pages: list[list] = [[]]
    used = 0
    for line in lines:
        height = 14 if line[0] == "header" else row_h
        if pages[-1] and used + height > available:
            pages.append([])
            used = 0
        pages[-1].append(line)
        used += height
    count = max(1, len(pages))
    chunk = -(-len(lines) // count)
    return count, [lines[i:i + chunk] for i in range(0, len(lines), chunk)]


def _gear_kind(player, key: str) -> str | None:
    """Which tooltip an item key needs: weapon, armour, helm, shield or none."""
    base = player.gear_base(key)
    if base in WEAPONS:
        return "weapon"
    if base in ARMORS:
        return "helm" if is_helm(base) else "armor"
    if base in SHIELDS:
        return "shield"
    return None


def _gear_fully_identified(key: str, player) -> bool:
    """Safe fallback wrapper so a malformed player can never crash the HUD."""
    try:
        return bool(gear_fully_identified(key, player))
    except Exception:
        return True


#: The three cameras of the running game.
CAMERA_NAMES = {"follow": "Követő", "first": "Belső", "free": "Szabad"}


class HUD:
    def __init__(self) -> None:
        self.living_portrait = LivingPortrait()
        self.slot_rects: list[tuple[pygame.Rect, str]] = []
        self.inventory_rows: list[tuple[pygame.Rect, str, str, str]] = []
        self.top_buttons: list[tuple[pygame.Rect, str]] = []
        self.almanac_rects: list = []
        self.game_menu_buttons: list[tuple[pygame.Rect, str]] = []
        self.quit_buttons: list[tuple[pygame.Rect, str]] = []
        self.end_screen_buttons: list[tuple[pygame.Rect, str]] = []
        self.upgrade_rows: list[tuple[pygame.Rect, str]] = []
        self.upgrade_cancel_rect: pygame.Rect | None = None
        self.curse_rows: list[tuple[pygame.Rect, str]] = []
        self.curse_cancel_rect: pygame.Rect | None = None
        self.identify_rows: list[tuple[pygame.Rect, str]] = []
        self.identify_cancel_rect: pygame.Rect | None = None
        self.throw_rows: list[tuple[pygame.Rect, str]] = []
        self.throw_cancel_rect: pygame.Rect | None = None
        self.shop_rows: list[tuple[pygame.Rect, str, object]] = []
        self.shop_panel = pygame.Rect(0, 0, 0, 0)
        self.shop_close_rect = pygame.Rect(0, 0, 0, 0)
        self.save_slot_buttons: list[tuple[pygame.Rect, int]] = []
        self.save_slot_actions: list[tuple[pygame.Rect, str]] = []
        self.popup_buttons: list[tuple[pygame.Rect, str]] = []
        self.log_rect = pygame.Rect(800, 560, 468, 152)
        # Combat log dropdown filter (Hungarian options, immediate filtering).
        self.log_filter_rect = pygame.Rect(0, 0, 0, 0)
        self.log_dropdown_rect = pygame.Rect(0, 0, 0, 0)
        self.log_dropdown_items: list[tuple[pygame.Rect, str]] = []
        self.log_dropdown_open = False
        self.inventory_panel = pygame.Rect(0, 0, 0, 0)
        # Separate super ability panel under the backpack, plus the 1-6
        # hold-to-swap selector overlay.
        self.inventory_close_rect = pygame.Rect(0, 0, 0, 0)
        # (rect, place, index, key) of quiver, quick weapons and quick items;
        # (rect, item) on the ground; (rect, slot) of places without gear yet.
        self.inventory_quick: list[tuple] = []
        self.inventory_ground: list[tuple] = []
        self.inventory_reserved: list[tuple] = []
        self.inventory_focus: str | None = None     # the item described on the right
        self.super_slot_rects: list[tuple[pygame.Rect, int]] = []
        self.quick_swap_slot_rects: list[tuple[pygame.Rect, int]] = []
        self.quick_swap_item_rows: list[tuple[pygame.Rect, str]] = []
        self.quick_swap_close_rect = pygame.Rect(0, 0, 0, 0)
        # Scroll offsets for the three long panels (pixels, clamped by their
        # draw methods).  The wheel scrolls whichever panel is open.
        # Character panel: seven slot hit boxes, the rotatable model stage and
        # the right-hand grid area (target for slot-to-grid unequip).
        self.inventory_equip_slots: list[tuple[pygame.Rect, str]] = []
        self.inventory_legal_slots: list[str] = []
        self.inventory_x_slots: list[str] = []
        self.inventory_model_rect = pygame.Rect(0, 0, 0, 0)
        self.inventory_grid_rect = pygame.Rect(0, 0, 0, 0)
        self.inventory_yaw = 0.42               # turned a little: the weapon hand shows
        # The backpack and both halves of the counter scroll by category.
        self.bag_grid = PagedGrid(8, 3, 69)
        self.shop_buy_grid = ItemGrid(5, cell_height=64)
        self.shop_sell_grid = ItemGrid(5, cell_height=64)
        self.shop_hover: tuple[str | None, str] | None = None
        self.upgrade_page = 0
        self.upgrade_pages = 1
        self.upgrade_nav: list[tuple[pygame.Rect, int]] = []
        # The 1-6 slot swapper pages its item list the same way.
        self.swap_page = 0
        self.swap_pages = 1
        self.swap_nav: list[tuple[pygame.Rect, int]] = []
        self.curse_scroll = 0
        self.curse_scroll_max = 0
        self.identify_scroll = 0
        self.identify_scroll_max = 0
        self.keybind_rows: list[tuple[pygame.Rect, str]] = []
        self.keybind_headers: list[tuple[pygame.Rect, str]] = []
        self.keybind_close_rect = pygame.Rect(0, 0, 0, 0)
        self.keybind_scroll = 0.0
        self.keybind_scroll_max = 0.0
        self.keybind_collapsed: set[str] = set()
        self.last_keybind_layout = {"ok": True, "clipped": [], "overlaps": [],
                                    "count": 0}
        self.last_inventory_layout = {"ok": True, "clipped": [], "overlaps": [],
                                      "count": 0}
        self.last_shop_layout = {"ok": True, "clipped": [], "overlaps": [],
                                 "count": 0}
        # Gladiator combo bar slots (1-7), Kensai armour/helmet block slots and
        # the proficiency allocation popup rows.
        self.combo_rects: list[tuple[pygame.Rect, int]] = []
        self.kensai_slots: list[tuple[pygame.Rect, str]] = []
        self.proficiency_rows: list[tuple[pygame.Rect, str]] = []
        self.proficiency_close_rect = pygame.Rect(0, 0, 0, 0)
        self.talent_rects: list[tuple[pygame.Rect, str]] = []
        self.talent_badge_rect = pygame.Rect(0, 0, 0, 0)
        self.talent_learn_rect = pygame.Rect(0, 0, 0, 0)
        self.talent_close_rect = pygame.Rect(0, 0, 0, 0)
        self.proficiency_page = 0

    # ------------------------------------------------------------------
    def refresh_inventory(self) -> None:
        """Forget transient row/slot hit boxes before the next HUD draw.

        Called after item knowledge changes (for example the debug
        'experienced' command) so the equipment slots, backpack rows, hover
        tooltip and rotatable doll are rebuilt from the live player state.
        """
        for attr in ("slot_rects", "inventory_rows", "inventory_equip_slots",
                     "inventory_legal_slots", "inventory_x_slots",
                     "shop_rows", "quick_swap_item_rows"):
            value = getattr(self, attr, None)
            if isinstance(value, list):
                value.clear()
        self.shop_hover = None

    def slot_at(self, pos):
        for rect, key in self.slot_rects:
            if rect.collidepoint(pos):
                return key
        return None

    def inventory_row_at(self, pos):
        for rect, kind, key, _label in self.inventory_rows:
            if rect.collidepoint(pos):
                return kind, key
        return None

    def inventory_slot_at(self, pos):
        """Equipment slot id under the cursor, or None."""
        for rect, slot in self.inventory_equip_slots:
            if rect.collidepoint(pos):
                return slot
        return None

    def inventory_quick_at(self, pos):
        """(place, index, key) of a quiver, quick weapon or quick item place."""
        return next((row[1:] for row in self.inventory_quick if row[0].collidepoint(pos)), None)

    def inventory_ground_at(self, pos):
        return next((item for rect, item in self.inventory_ground if rect.collidepoint(pos)), None)

    def super_slot_at(self, pos):
        for rect, index in self.super_slot_rects:
            if rect.collidepoint(pos):
                return index
        return None

    def bag_key(self, key: int) -> bool:
        """Keyboard control of the backpack list; True when used."""
        grid = self.bag_grid
        if key == pygame.K_TAB:
            grid.cycle_category(-1 if pygame.key.get_mods() & pygame.KMOD_SHIFT else 1)
        elif key in (pygame.K_PAGEUP, pygame.K_PAGEDOWN):
            grid.page(1 if key == pygame.K_PAGEDOWN else -1)
        elif key in (pygame.K_HOME, pygame.K_END):
            grid.scroll_to(key == pygame.K_END)
        elif key in (pygame.K_UP, pygame.K_DOWN):
            grid.scroll_rows(1 if key == pygame.K_DOWN else -1)
        else:
            return False
        return True

    def end_screen_button_at(self, pos):
        for rect, action in self.end_screen_buttons:
            if rect.collidepoint(pos):
                return action
        return None

    @staticmethod
    def _inventory_row_fill(surface, rect, level: int, unknown: bool,
                            hover: bool, border=None, cursed: bool = False,
                            blue: bool = False) -> None:
        """Paint the inventory row: violet unknown, red cursed, blue clean gear.

        Unidentified gear stays pale violet until it is equipped.  Once worn
        or held, a cursed piece turns red and a clean piece turns blue while
        its exact level is still hidden (150-300 walked blocks).  After full
        identification the blue wash is gone.
        """
        if cursed or unknown or blue or level:
            if cursed:
                color, alpha = (178, 38, 44), 122
            elif unknown:
                color, alpha = (196, 164, 228), 96
            else:
                color, alpha = (65, 105, 225), 118
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            layer.fill((*color, alpha))
            surface.blit(layer, rect.topleft)
        else:
            pygame.draw.rect(surface, (40, 34, 27) if hover else (28, 24, 20),
                             rect)
        if border is not None:
            pygame.draw.rect(surface, border, rect, 1)

    def _grid_icon(self, surface, kind: str, key: str, player, rect: pygame.Rect,
                   front: bool = False) -> None:
        """Draw only the item icon inside a grid cell (cached 3D preview).

        ``front`` turns armour, shields and jewellery towards the viewer.
        """
        base = player.gear_base(key)
        if kind == "weapon":
            entry = WEAPONS.get(base)
            color = entry.color if entry is not None else T.GOLD
        elif kind in ("armor", "shield", "helm"):
            entry = (ARMORS if kind in ("armor", "helm") else SHIELDS).get(base)
            color = entry.color if entry is not None else T.GOLD
        else:
            color = item_display_color(key, player)
        sprite = item_visual(key, player)
        inner = rect.inflate(-10, -10)
        if inner.width < 6 or inner.height < 6:
            return
        try:
            # A fixed pose keeps the lru_cache of the preview hot: 30 icons
            # cost 30 cached blits, never 30 mesh renders per frame.
            # A fully identified whip shows its blessed golden or cursed
            # crimson sheen; unidentified pieces never leak the modifier.
            coat = None
            if kind == "weapon":
                enchant = visible_enchantment(key, player)
                if enchant is not None:
                    coat = enchant.color
                else:
                    from game.render3d.whip import visual_signature
                    signature = visual_signature(key, player)
                    if signature is not None:
                        coat = signature[0]
            pose = -0.2 if kind == "helm" else 0.55
            if kind in ("armor", "shield"):
                pose = face_pose(base, 0.22 if front else 0.45)
            elif base in JEWELRY or base == "amulet":
                pose = -0.42
            draw_item_preview(surface, inner, sprite, color, pose,
                              enchant=coat, slant=(kind == "weapon"))
        except Exception:
            pygame.draw.circle(surface, color, inner.center,
                               max(4, min(inner.width, inner.height) // 3))

    def turn_upgrade_page(self, delta: int) -> None:
        self.upgrade_page = max(0, min(self.upgrade_pages - 1,
                                       self.upgrade_page + delta))

    def upgrade_nav_at(self, pos):
        """-1 / +1 for the upgrade-scroll arrow under the cursor."""
        for rect, delta in self.upgrade_nav:
            if rect.collidepoint(pos):
                return delta
        return None

    @property
    def shop_grids(self) -> tuple[ItemGrid, ItemGrid]:
        return self.shop_buy_grid, self.shop_sell_grid

    def release_grids(self) -> None:
        """No scroll bar stays grabbed once the button is up."""
        for grid in (self.bag_grid, *self.shop_grids):
            grid.release()

    def turn_swap_page(self, delta: int) -> None:
        self.swap_page = max(0, min(self.swap_pages - 1, self.swap_page + delta))

    def _draw_pager(self, surface, mouse_pos, center_x: int, y: int,
                    page: int, pages: int, tag: tuple = ()) -> list:
        """Left/right page arrows with a ``1/2`` counter between them.

        An arrow is only drawn when a page exists that way, so the last page
        never shows a dead right arrow.  Every arrow becomes a nav entry
        ``(rect, *tag, delta)``, ready for the click handler.
        """
        nav: list = []
        if pages <= 1:
            return nav
        for delta in (-1, 1):
            if not 0 <= page + delta < pages:
                continue
            rect = pygame.Rect(center_x + delta * 74 - 15, y, 30, 22)
            hover = rect.collidepoint(mouse_pos)
            T.panel(surface, rect, (52, 42, 30) if hover else (30, 26, 21),
                    T.GOLD_BRIGHT if hover else T.GOLD_DIM, 1)
            # A polygon arrow instead of a ←/→ glyph: the UI font does not
            # carry those code points, so text rendered as empty boxes.
            tip_x = rect.centerx + delta * 5
            back_x = rect.centerx - delta * 4
            pygame.draw.polygon(
                surface, T.GOLD_BRIGHT if hover else T.PARCHMENT,
                [(tip_x, rect.centery), (back_x, rect.centery - 6),
                 (back_x, rect.centery + 6)])
            nav.append((rect, *tag, delta))
        T.text(surface, f"{page + 1}/{pages}", (center_x, y + 3), 13, T.GOLD,
               bold=True, align="center")
        return nav

    def keybind_row_at(self, pos):
        for rect, action in self.keybind_rows:
            if rect.collidepoint(pos):
                return action
        return None

    def keybind_header_at(self, pos):
        for rect, section_id in self.keybind_headers:
            if rect.collidepoint(pos):
                return section_id
        return None

    def toggle_keybind_section(self, section_id: str) -> None:
        if section_id in self.keybind_collapsed:
            self.keybind_collapsed.discard(section_id)
        else:
            self.keybind_collapsed.add(section_id)

    def scroll_keybinds(self, step: float) -> None:
        self.keybind_scroll = max(0.0, min(self.keybind_scroll_max,
                                           self.keybind_scroll + step * 42.0))

    def keybind_close_at(self, pos) -> bool:
        return self.keybind_close_rect.collidepoint(pos)

    def quick_swap_at(self, pos):
        if self.quick_swap_close_rect.collidepoint(pos):
            return ("close", None)
        for rect, delta in self.swap_nav:
            if rect.collidepoint(pos):
                return ("page", delta)
        for rect, index in self.quick_swap_slot_rects:
            if rect.collidepoint(pos):
                return ("slot", index)
        for rect, key in self.quick_swap_item_rows:
            if rect.collidepoint(pos):
                return ("item", key)
        return None

    def top_button_at(self, pos):
        for rect, action in self.top_buttons:
            if rect.collidepoint(pos):
                return action
        return None

    def game_menu_at(self, pos):
        for rect, action in self.game_menu_buttons:
            if rect.collidepoint(pos):
                return action
        return None

    def quit_button_at(self, pos):
        for rect, action in self.quit_buttons:
            if rect.collidepoint(pos):
                return action
        return None

    def upgrade_row_at(self, pos):
        for rect, key in self.upgrade_rows:
            if rect.collidepoint(pos):
                return key
        return None

    def upgrade_cancel_at(self, pos) -> bool:
        return self.upgrade_cancel_rect is not None and \
            self.upgrade_cancel_rect.collidepoint(pos)

    def curse_row_at(self, pos):
        for rect, key in self.curse_rows:
            if rect.collidepoint(pos):
                return key
        return None

    def curse_cancel_at(self, pos) -> bool:
        return self.curse_cancel_rect is not None and \
            self.curse_cancel_rect.collidepoint(pos)

    def scroll_curses(self, direction: int) -> None:
        self.curse_scroll = max(0, min(self.curse_scroll_max,
                                       self.curse_scroll + direction * 24))

    def identify_row_at(self, pos):
        for rect, key in self.identify_rows:
            if rect.collidepoint(pos):
                return key
        return None

    def identify_cancel_at(self, pos) -> bool:
        return self.identify_cancel_rect is not None and \
            self.identify_cancel_rect.collidepoint(pos)

    def scroll_identifies(self, direction: int) -> None:
        self.identify_scroll = max(0, min(self.identify_scroll_max,
                                          self.identify_scroll + direction * 24))

    def throw_row_at(self, pos):
        for rect, key in self.throw_rows:
            if rect.collidepoint(pos):
                return key
        return None

    def throw_cancel_at(self, pos) -> bool:
        return self.throw_cancel_rect is not None and \
            self.throw_cancel_rect.collidepoint(pos)

    def shop_row_at(self, pos):
        """("buy", index) or ("sell", item_key) under the cursor."""
        for rect, action, payload in self.shop_rows:
            if rect.collidepoint(pos):
                return action, payload
        return None

    def shop_close_at(self, pos) -> bool:
        return self.shop_close_rect.collidepoint(pos)

    def popup_button_at(self, pos):
        """Action of the clicked popup answer (None when outside them)."""
        for rect, action in self.popup_buttons:
            if rect.collidepoint(pos):
                return action
        return None

    def combo_slot_at(self, pos):
        for rect, index in self.combo_rects:
            if rect.collidepoint(pos):
                return index
        return None

    def kensai_slot_at(self, pos):
        for rect, label in self.kensai_slots:
            if rect.collidepoint(pos):
                return label
        return None

    def proficiency_row_at(self, pos):
        for rect, category in self.proficiency_rows:
            if rect.collidepoint(pos):
                return category
        return None

    def proficiency_close_at(self, pos) -> bool:
        return self.proficiency_close_rect.collidepoint(pos)

    def save_slot_at(self, pos):
        """Return ("slot", n) or ("action", name) for the save menu."""
        # Modal buttons first: the overwrite dialog sits on top of the third
        # card, so its buttons must win over the card underneath.
        for rect, action in self.save_slot_actions:
            if rect.collidepoint(pos):
                return ("action", action)
        for rect, slot in self.save_slot_buttons:
            if rect.collidepoint(pos):
                return ("slot", slot)
        return None

    def draw_quit_confirm(self, surface, game, mouse_pos) -> None:
        """Draw the exit dialog on its own (also used over the main menu)."""
        self.quit_buttons = []
        self._draw_quit_confirm(surface, game, mouse_pos)

    # ------------------------------------------------------------------
    def draw(self, surface, game, mouse_pos) -> None:
        self.slot_rects = []
        self.inventory_rows = []
        self.inventory_equip_slots = []
        self.inventory_legal_slots = []
        self.inventory_x_slots = []
        self.end_screen_buttons = []
        self.top_buttons = []
        self.game_menu_buttons = []
        self.quit_buttons = []
        self.upgrade_rows = []
        self.upgrade_cancel_rect = None
        self.curse_rows = []
        self.curse_cancel_rect = None
        self.identify_rows = []
        self.identify_cancel_rect = None
        self.throw_rows = []
        self.throw_cancel_rect = None
        self.shop_rows = []
        self.keybind_rows = []
        self.keybind_headers = []
        self.save_slot_buttons = []
        self.save_slot_actions = []
        self.popup_buttons = []
        self.super_slot_rects = []
        self.quick_swap_slot_rects = []
        self.quick_swap_item_rows = []
        self.swap_nav = []
        self.combo_rects = []
        self.kensai_slots = []
        self.proficiency_rows = []
        self.proficiency_close_rect = pygame.Rect(0, 0, 0, 0)
        self.alchemy_rects = []
        self.talent_rects = []
        self.talent_badge_rect = self.talent_learn_rect = \
            self.talent_close_rect = pygame.Rect(0, 0, 0, 0)
        if not game.show_inventory:             # it covers all of this
            self._draw_viewport_overlays(surface, game, mouse_pos)
            self._bottom_bar(surface, game, mouse_pos)
        if game.state == "playing" and getattr(game.player, "is_gladiator", False):
            self._draw_combo_bar(surface, game, mouse_pos)
        if game.debug:
            self._draw_debug(surface, game)
        if game.show_inventory:
            self._draw_inventory(surface, game, mouse_pos)
        if getattr(game, "quick_swap_slot", None) is not None:
            self._draw_quick_swap(surface, game, mouse_pos)
        if getattr(game, "shop_open", False):
            self._draw_shop(surface, game, mouse_pos)
        if game.show_help:
            self._draw_help(surface)
        if game.show_menu and game.state == "playing":
            self._draw_game_menu(surface, game, mouse_pos)
        if getattr(game, "show_keys", False):
            self._draw_keybinds(surface, game, mouse_pos)
        if game.toast_timer > 0 and game.toast_text and not game.show_inventory:
            self._draw_toast(surface, game)
        if game.popup is not None:
            self._draw_popup(surface, game, mouse_pos)
        if getattr(game, "upgrade_menu", False):
            self._draw_upgrade_menu(surface, game, mouse_pos)
        if getattr(game, "curse_menu", False):
            self._draw_curse_menu(surface, game, mouse_pos)
        if getattr(game, "identify_menu", False):
            self._draw_identify_menu(surface, game, mouse_pos)
        if getattr(game, "throw_menu", False):
            self._draw_throw_menu(surface, game, mouse_pos)
        if getattr(game, "proficiency_menu", False):
            self._draw_proficiency_menu(surface, game, mouse_pos)
        if getattr(game, "alchemy_open", False):
            draw_alchemy_panel(self, surface, game, mouse_pos)
        if getattr(game, "almanac_open", False):
            draw_almanac_panel(self, surface, game, mouse_pos)
        if getattr(game, "talent_menu", False):
            draw_talent_panel(self, surface, game, mouse_pos)
        if getattr(game, "throw_aim", None) is not None:
            self._draw_throw_aim(surface, game)
        if getattr(game, "save_slot_menu", None):
            self._draw_save_slots(surface, game, mouse_pos)
        if getattr(game, "quit_confirm", False):
            self._draw_quit_confirm(surface, game, mouse_pos)
        if getattr(game, "show_console", False):
            self._draw_console(surface, game)
        show = getattr(game, "death_show", None)
        if game.state == "dead" and (show is None or show.finished):
            self._draw_end_screen(surface, game, victory=False, mouse_pos=mouse_pos,
                                  shown=99.0 if show is None else show.over_for)
        elif game.state == "victory":
            self._draw_end_screen(surface, game, victory=True, mouse_pos=mouse_pos)
        elif game.state == "escaped":
            self._draw_end_screen(surface, game, victory=True, escaped=True,
                                  mouse_pos=mouse_pos)

    # ------------------------------------------------------------------
    # Developer command tab (0 key): a Consolas pane at the screen bottom.
    # ------------------------------------------------------------------
    def _draw_console(self, surface, game) -> None:
        console = getattr(game, "console", None)
        if console is None:
            return
        height = 218
        rect = pygame.Rect(0, LOGICAL_H - height, LOGICAL_W, height)
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill((10, 9, 14, 238))
        surface.blit(panel, rect.topleft)
        pygame.draw.line(surface, T.GOLD, (0, rect.y), (LOGICAL_W, rect.y), 2)
        font = T.get_mono_font(15)
        small = T.get_mono_font(12)
        hint = ("PARANCSOK · Enter: futtatás (üres sor: bezárás) · Tab / Shift+Tab: "
                "találatok · PageUp / PageDown: lapozás · Esc: bezárás")
        surface.blit(small.render(hint, True, T.GOLD_DIM), (14, rect.y + 6))
        # Last answers, oldest first, just above the input line.
        lines = console.rows()
        line_y = rect.y + 26
        for row in lines:
            image = font.render(str(row), True, T.PARCHMENT)
            surface.blit(image, (14, line_y))
            line_y += 17
        input_y = rect.bottom - 44
        prompt = font.render("> ", True, T.GREEN)
        surface.blit(prompt, (14, input_y))
        buffer = str(getattr(console, "buffer", ""))
        typed = font.render(buffer, True, T.GOLD_BRIGHT)
        surface.blit(typed, (34, input_y))
        if int(pygame.time.get_ticks() / 450) % 2 == 0:
            caret_x = 34 + font.size(buffer)[0]
            pygame.draw.rect(surface, T.GOLD_BRIGHT, (caret_x, input_y, 8, 16))
        # The matches for the name being typed; the chosen one stands out and
        # the row slides along with it.
        choices, chosen = console.shown_matches(getattr(game, "player", None))
        x, y = 14, rect.bottom - 22
        first = max(0, chosen - 1)
        if first:
            x += surface.blit(small.render("… ", True, T.TEAL), (x, y)).width
        for index in range(first, len(choices)):
            image = small.render(choices[index], True, (20, 18, 14) if index == chosen else T.TEAL)
            if x + image.get_width() > LOGICAL_W - 90:
                surface.blit(small.render(f"… +{len(choices) - index}", True, T.GOLD_DIM), (x, y))
                break
            if index == chosen:
                pygame.draw.rect(surface, T.GOLD_BRIGHT, (x - 4, y - 2, image.get_width() + 8, 18))
            surface.blit(image, (x, y))
            x += image.get_width() + 16

    # ------------------------------------------------------------------
    def _draw_viewport_overlays(self, surface, game, mouse_pos) -> None:
        level = game.level
        player = game.player
        T.panel(surface, (16, 12, 262, 54), (24, 21, 17), T.GOLD_DIM, 2)
        T.text(surface, f"{level.floor}. szint / 27", (28, 18), 12, T.PARCHMENT_DIM)
        T.text(surface, level.zone.name, (28, 34), 19, T.GOLD, bold=True)

        if (game.paused and game.state == "playing"
                and not (game.show_menu or game.show_keys)):
            T.text(surface, "SZÜNET", (VIEW_W // 2, 18), 30,
                   T.GOLD_BRIGHT, bold=True, align="center")
            sub = "Space: folytatás · a parancsok sorba állnak"
            if game.queued_orders:
                sub = f"{len(game.queued_orders)} parancs vár feloldásra · Space: folytatás"
            T.text(surface, sub, (VIEW_W // 2, 52), 14, T.PARCHMENT, align="center")

        boss = level.boss
        if boss is not None and getattr(boss, "alive", False):
            # The boss bar appears only once the fight is joined: either the
            # boss is wounded, it has noticed the hero, or the two can see
            # each other.  A boss behind a closed door stays hidden.
            if boss_bar_engaged(level, boss, player):
                bar_rect = pygame.Rect(VIEW_W // 2 - 270, VIEW_H - 58, 540, 16)
                invulnerable = bool(getattr(boss, "invulnerable", False))
                T.text(surface, boss.name, (bar_rect.centerx, bar_rect.y - 22), 17,
                       T.GOLD_BRIGHT, bold=True, align="center")
                # Invulnerable bosses (Dwarf King's throne shield, DM-300
                # supercharge) show a grey bar; vulnerable again -> red.
                T.hp_bar(surface, bar_rect, boss.hp_ratio, boss_bar_color(boss))
                label = f"{boss.hp} / {boss.max_hp}"
                if hasattr(boss, "phase_label"):
                    label += f"   ·   {boss.phase_label()}"
                elif hasattr(boss, "phase"):
                    label += f"   ·   {boss.phase}. fázis"
                if invulnerable:
                    label += "   ·   SEBEZHETETLEN"
                elif boss.damage_multiplier() < 1.0:
                    label += "   ·   PAJZS AKTÍV"
                T.text(surface, label, (bar_rect.centerx, bar_rect.bottom + 2), 12,
                       T.PARCHMENT if not invulnerable else T.INVULN_GREY,
                       align="center")

        # Already looted bone heaps carry a small, permanent label so the
        # player can tell at a glance that there is nothing left to search.
        camera = getattr(game.renderer, "camera", None)
        if camera is not None:
            scale = max(0.001, camera.render_scale)
            for pile in getattr(level, "bone_piles", ()):
                if not pile.disturbed:
                    continue
                point = camera.project((pile.x / 32, pile.y / 32, 0.9))
                if point is None:
                    continue
                sx, sy = point[0] / scale, point[1] / scale
                if not (-40 <= sx <= VIEW_W + 40 and -20 <= sy <= VIEW_H):
                    continue
                T.text(surface, "ÁTKUTATVA", (int(sx), int(sy) - 4), 8,
                       (150, 140, 120), align="center", shadow=False)

        target = game.hover_target
        if target is not None and target.alive:
            panel = pygame.Rect(16, 74, 262, 64)
            T.panel(surface, panel, (24, 21, 17), T.GOLD_DIM, 2)
            T.text(surface, target.name, (28, 80), 15, T.PARCHMENT, bold=True)
            T.hp_bar(surface, (28, 100, 168, 10), target.hp_ratio,
                     T.INVULN_GREY if getattr(target, "invulnerable", False)
                     else T.BLOOD)
            T.text(surface, f"{target.hp}/{target.max_hp}", (204, 97), 11, T.PARCHMENT)
            T.text(surface, f"AC {target.ac_eff}  ·  THAC0 {target.thac0}  ·  "
                            f"{target.distance_tiles(player):.1f} csempe",
                   (28, 116), 11, T.PARCHMENT_DIM)

        carried = amulet.ascent_of(player) is not None and player.item_count(amulet.KEY) > 0
        self._draw_status_chips(surface, player, (364 if carried else 298, 18))
        if carried:
            self._draw_amulet_badge(surface, game, mouse_pos, (290, 12))
        self._draw_top_buttons(surface, game, mouse_pos)

    def _draw_top_buttons(self, surface, game, mouse_pos) -> None:
        # A dead/dying hero cannot be saved: the button is drawn dimmed and
        # clicking it only reports why (no slot picker, no file).
        blocked = save_block_reason(game) is not None
        modal = game.modal_active()
        camera_label = CAMERA_NAMES.get(getattr(game, "camera_mode", "follow"), "Követő")
        entries = (
            ("search", f"Keresés [{key_name(game.keybinds.key('search'))}]", False),
            ("almanac", f"Almanach [{key_name(game.keybinds.key('almanac'))}]", False),
            ("camera", camera_label, False),
            ("save", "Mentés", blocked),
            ("menu", "Menü", False),
        )
        left = x = VIEW_W - 336
        # Keep the camera/save/menu row under the minimap whatever height it
        # has (the minimap is resizable and its height is persisted).
        top = 176
        minimap = getattr(game, "minimap", None)
        if minimap is not None:
            top = max(top, minimap.rect.bottom + 8)
        for action, label, disabled in entries:
            wide = action in ("search", "almanac")
            if action == "camera":          # second row
                x, top = left, top + 30
            rect = pygame.Rect(x, top, 160 if wide else 104, 24)
            hover = rect.collidepoint(mouse_pos) and not disabled
            T.panel(surface, rect, (44, 36, 26) if hover else (28, 24, 19),
                    T.GOLD_BRIGHT if hover else
                    ((64, 58, 46) if disabled else T.GOLD_DIM), 1, inner=False)
            T.text(surface, label, (rect.centerx, rect.y + 4), 12,
                   (126, 116, 100) if disabled else
                   (T.GOLD_BRIGHT if hover else T.PARCHMENT), align="center")
            if disabled:
                T.text(surface, "✕", (rect.right - 10, rect.y + 4), 12,
                       (150, 92, 82), align="right")
            # An active overlay (or a death screen) owns the input: the buttons
            # stay visible but are not registered, so a click can never reach
            # them through the panel above.
            if not modal:
                self.top_buttons.append((rect, action))
            x += rect.width + 8

    def _draw_amulet_badge(self, surface, game, mouse_pos, pos) -> None:
        """The amulet in the colour of its curse, and the enemies still owed."""
        player = game.player
        stage = amulet.STAGES[amulet.ascent_of(player).stage]
        calm, left = amulet.calm_floor(game.floor), amulet.left_to_kill(player, game.floor)
        rect = pygame.Rect(*pos, 58, 74)
        T.panel(surface, rect, (24, 21, 18), stage.color, 2, inner=False)
        for size in range(26, 8, -2):               # the curse shines behind it
            glow = tuple(int(base + (tone - base) * 0.55 * (1.0 - size / 28.0))
                         for base, tone in zip((24, 21, 18), stage.color))
            pygame.draw.circle(surface, glow, (rect.centerx, rect.y + 29), size)
        draw_item_preview(surface, pygame.Rect(rect.x + 1, rect.y + 1, 56, 56), "amulet_charm",
                          stage.color, -AMULET_YAW)
        done = amulet.QUOTA - left
        label = "pihen" if calm else "kész" if not left else f"{done}/{amulet.QUOTA}"
        T.text(surface, label, (rect.centerx, rect.bottom - 19), 13,
               T.PARCHMENT_DIM if calm else (150, 226, 140) if not left else T.PARCHMENT,
               bold=True, align="center")
        if rect.collidepoint(mouse_pos):
            task = ("Itt pihen az átok." if calm else
                    "Ezen a szinten megvan a 3 ellenség." if not left else
                    f"Győzz le még {left} ellenséget, mielőtt továbbmész.")
            self._tooltip(surface, mouse_pos, f"Yendor Amulettje: {stage.name}",
                          f"{stage.effect} {task}", True)

    def _draw_status_chips(self, surface, player, pos) -> None:
        x, y = pos
        # Hunger chip: the 5-5-5 clock is always visible, colour-coded.
        state = player.hunger_state
        hunger_color = {"satiated": (148, 196, 112), "hungry": (226, 190, 96),
                        "starving": (224, 84, 64)}[state]
        if getattr(player, "godmode", False):
            # No hunger clock and no satiety bookkeeping while God Mode is on.
            hunger_color = (255, 226, 132)
            hunger_label = "GOD MODE"
        else:
            hunger_label = f"{player.hunger_label} {player.hunger_clock_text()}"
        width = T.text_width(hunger_label, 12) + 14
        rect = pygame.Rect(x, y, width, 20)
        T.panel(surface, rect, (30, 26, 22), hunger_color, 1, inner=False)
        T.text(surface, hunger_label, (rect.centerx, rect.y + 3), 12, hunger_color,
               align="center")
        x += width + 6
        for label, color in self._talent_chips(player):
            width = T.text_width(label, 12) + 14
            rect = pygame.Rect(x, y, width, 20)
            T.panel(surface, rect, (30, 26, 22), color, 1, inner=False)
            T.text(surface, label, (rect.centerx, rect.y + 3), 12, color, align="center")
            x += width + 6
        for effect in list(player.statuses.effects.values())[:6]:
            label = f"{effect.name} {effect.remaining:.0f}s"
            width = T.text_width(label, 12) + 14
            rect = pygame.Rect(x, y, width, 20)
            T.panel(surface, rect, (30, 26, 22), effect.color, 1, inner=False)
            T.text(surface, label, (rect.centerx, rect.y + 3), 12, effect.color, align="center")
            x += width + 6

    @staticmethod
    def _talent_chips(player) -> list[tuple[str, tuple[int, int, int]]]:
        """Shield points, preparation and momentum beside the status effects."""
        chips = []
        if burden(player):
            chips.append(("Túlterhelve", (236, 110, 84)))
        if getattr(player, "barrier", 0.0) >= 1.0:
            chips.append((f"Pajzspont {int(player.barrier)}", (150, 206, 240)))
        level = prep_level(player)
        if level:
            chips.append((f"Felkészülés {level}/4", (178, 164, 224)))
        if getattr(player, "hero_class", "") == "szabadfuto":
            if player.freerun_left > 0.0:
                chips.append((f"Szabadfutás {player.freerun_left:.0f}s",
                              (126, 206, 170)))
            elif player.momentum >= 1.0:
                chips.append((f"Lendület {int(player.momentum)}/10", (126, 206, 170)))
        if hasattr(player, "t"):
            chips += class_talents.chips(player)
        return chips

    # ------------------------------------------------------------------
    #: The running game sets it: an unchanged bar is drawn 20 times a second.
    keep_bar = False
    _bar_kept: tuple | None = None
    _BAR_LISTS = ("slot_rects", "super_slot_rects", "quick_swap_slot_rects", "top_buttons", "combo_rects",
                  "kensai_slots")

    def _bottom_bar(self, surface, game, mouse_pos) -> None:
        """The bar below the view: drawn afresh, or the picture of a moment ago."""
        player, area = game.player, pygame.Rect(0, VIEW_H, LOGICAL_W, HUD_H)
        if not self.keep_bar or mouse_pos[1] >= VIEW_H - 4 or game.state != "playing":
            self._bar_kept = None               # under the mouse it must answer at once
            self._draw_bottom_bar(surface, game, mouse_pos)
            return
        state = (id(game.level), player.hp, player.max_hp, player.level, player.weapon_key,
                 player.usable_talent_points(), surface.get_size())
        kept = self._bar_kept
        # A frame that is slow already leaves the bar to the next one.
        due = kept is None or kept[0] != state or kept[1] <= (-6 if game.renderer.heavy else 0)
        if due:
            before = {name: len(getattr(self, name)) for name in self._BAR_LISTS}
            self._draw_bottom_bar(surface, game, mouse_pos)
            made = {name: getattr(self, name)[count:] for name, count in before.items()}
            picture = kept[2] if kept is not None and kept[2].get_size() == area.size else surface.subsurface(area).copy()
            picture.blit(surface, (0, 0), area)
            self._bar_kept = [state, 2, picture, made, self.talent_badge_rect]
            return
        kept[1] -= 1
        surface.blit(kept[2], area.topleft)
        for name, rows in kept[3].items():
            getattr(self, name).extend(rows)
        self.talent_badge_rect = kept[4]

    def _draw_bottom_bar(self, surface, game, mouse_pos) -> None:
        player = game.player
        T.stone_background(surface, (0, VIEW_H, LOGICAL_W, HUD_H), T.PANEL)
        pygame.draw.line(surface, T.GOLD, (0, VIEW_H), (LOGICAL_W, VIEW_H), 2)
        pygame.draw.line(surface, T.PANEL_DARK, (0, VIEW_H + 3), (LOGICAL_W, VIEW_H + 3), 1)

        self._draw_portrait(surface, player, game)
        points = player.usable_talent_points()
        if points:
            # Unspent talent points: a gold badge on the portrait, clickable.
            badge = pygame.Rect(18, 564, 46, 22)
            hover = badge.collidepoint(mouse_pos)
            T.panel(surface, badge, (92, 68, 24) if hover else (66, 48, 18),
                    T.GOLD_BRIGHT, 2, inner=False)
            T.text(surface, f"+{points}", (badge.centerx, badge.y + 3), 14,
                   (255, 236, 150), bold=True, align="center")
            self.talent_badge_rect = badge
            if hover:
                self._tooltip(surface, mouse_pos, "Képességpont",
                              f"{points} elkölthető pont. Kattints, vagy nyomd meg a "
                              f"{key_name(game.keybinds.key('talents'))} gombot.", True)
        self._draw_stats(surface, player)
        self._draw_slots(surface, game, mouse_pos)
        self._draw_log(surface, game, mouse_pos)

    def _draw_portrait(self, surface, player, game=None) -> None:
        frame = pygame.Rect(12, 560, 118, 150)
        T.panel(surface, frame, (18, 16, 13), T.GOLD, 2)
        inner = pygame.Rect(20, 566, 102, 102)
        T.panel(surface, inner, (36, 30, 24), T.GOLD_DIM, 1, inner=False)
        level = getattr(game, "level", None)
        image = self.living_portrait.surface(
            player, pygame.time.get_ticks() / 1000.0, inner.size,
            on_water=level is not None and level.is_water(player.x, player.y))
        if image is None:
            image = class_portrait(getattr(player, "hero_class", "harcos"), inner.size,
                                   mode="contain")
        if image is not None:
            surface.blit(image, inner.topleft)
            pygame.draw.rect(surface, T.GOLD_DIM, inner, 1)
            level = player.level
            badge = pygame.Rect(inner.right - 30, inner.bottom - 28, 34, 34)
            pygame.draw.circle(surface, T.PANEL_DARK, badge.center, 18)
            pygame.draw.circle(surface, T.GOLD, badge.center, 18, 2)
            T.text(surface, str(level), (badge.centerx, badge.centery - 8), 17,
                   T.GOLD_BRIGHT, bold=True, align="center")
            T.text(surface, getattr(player, "class_title", "Vándor"),
                   (frame.centerx, 674), 12, T.PARCHMENT_DIM, align="center")
            T.text(surface, f"{player.hp}/{player.max_hp} HP", (frame.centerx, 690), 12,
                   T.PARCHMENT, align="center")
            return
        cx, cy = inner.centerx, inner.centery + 8
        # shoulders / cloak
        pygame.draw.ellipse(surface, (46, 48, 62), (cx - 44, cy + 4, 88, 74))
        pygame.draw.ellipse(surface, (30, 32, 42), (cx - 34, cy + 12, 68, 56))
        # hood behind the face
        pygame.draw.ellipse(surface, (40, 35, 30), (cx - 31, cy - 44, 62, 78))
        pygame.draw.ellipse(surface, (58, 51, 42), (cx - 25, cy - 38, 50, 64))
        # face
        pygame.draw.circle(surface, (184, 156, 120), (cx, cy - 8), 21)
        pygame.draw.circle(surface, (120, 96, 68), (cx, cy - 8), 21, 1)
        # hair / hood rim
        pygame.draw.arc(surface, (34, 29, 24), (cx - 25, cy - 32, 50, 40), math.pi, math.tau, 8)
        # eyes, nose, mouth
        pygame.draw.line(surface, (42, 34, 26), (cx - 10, cy - 12), (cx - 4, cy - 12), 2)
        pygame.draw.line(surface, (42, 34, 26), (cx + 4, cy - 12), (cx + 10, cy - 12), 2)
        pygame.draw.line(surface, (130, 100, 70), (cx, cy - 9), (cx - 2, cy), 1)
        pygame.draw.line(surface, (108, 76, 56), (cx - 6, cy + 6), (cx + 6, cy + 6), 2)
        pygame.draw.line(surface, T.GOLD_DIM, (cx - 26, cy + 18), (cx + 26, cy + 18), 2)
        level = player.level
        badge = pygame.Rect(inner.right - 30, inner.bottom - 28, 34, 34)
        pygame.draw.circle(surface, T.PANEL_DARK, badge.center, 18)
        pygame.draw.circle(surface, T.GOLD, badge.center, 18, 2)
        T.text(surface, str(level), (badge.centerx, badge.centery - 8), 17, T.GOLD_BRIGHT,
               bold=True, align="center")
        T.text(surface, getattr(player, "class_title", "Vándor"),
               (frame.centerx, 674), 12, T.PARCHMENT_DIM, align="center")
        T.text(surface, f"{player.hp}/{player.max_hp} HP", (frame.centerx, 690), 12, T.PARCHMENT,
               align="center")

    def _draw_stats(self, surface, player) -> None:
        T.text(surface, player.name, (144, 558), 18, T.GOLD_BRIGHT, bold=True)
        next_xp = player.next_level_xp()
        xp_line = f"{player.xp} XP" if next_xp is None else f"{player.xp} XP · következő szintig {next_xp}"
        T.text(surface, xp_line, (144, 580), 12, T.PARCHMENT_DIM)

        T.hp_bar(surface, (144, 596, 276, 16), player.hp_ratio,
                 T.HP_GREEN if player.hp_ratio > 0.35 else T.HP_RED)
        T.text(surface, f"HP {player.hp} / {player.max_hp}", (282, 597), 12, (245, 240, 226),
               align="right")

        # Stamina bar (Shift sprint): drains while running, refills while not.
        stamina_color = {"ready": (92, 190, 168), "winded": (226, 190, 96),
                         "exhausted": (206, 84, 64)}[player.stamina_state]
        T.hp_bar(surface, (144, 616, 276, 10), player.stamina_ratio, stamina_color,
                 back=(18, 30, 30))
        stamina_text = f"ST {int(player.stamina)}/{player.max_stamina}"
        if player.sprinting:
            stamina_text += " · FUTÁS"
        elif player.stamina_state == "exhausted":
            stamina_text += " · KIFÁRADT"
        elif player.stamina < player.max_stamina and player.stamina_delay <= 0.0:
            stamina_text += " · TÖLTÉS"
        T.text(surface, stamina_text, (412, 615), 10, (242, 240, 230), align="right")
        if player.statuses.effects:
            names = ", ".join(player.statuses.describe())
            T.text(surface, names[:44], (144, 629), 10, (214, 156, 120))

        str_mod = ability_mod(player.strength)
        _, prof, misc = player.hit_mods()
        xp_ratio = 0.0
        if next_xp:
            from game.core.dice_and_rules import LEVEL_XP
            span = LEVEL_XP[player.level] - player.xp
            prev = LEVEL_XP[player.level - 1] if player.level - 1 < len(LEVEL_XP) else 0
            xp_ratio = 1.0 - span / max(1, LEVEL_XP[player.level] - prev)
        T.bar(surface, (144, 676, 276, 5), xp_ratio, T.TEAL)
        T.text(surface, f"AC {player.ac_eff}", (144, 642), 15, T.GOLD, bold=True)
        T.text(surface, f"THAC0 {player.thac0}", (218, 643), 15, T.PARCHMENT)
        T.text(surface, f"Tám +{str_mod + prof + misc}", (306, 643), 14, T.PARCHMENT_DIM)
        T.text(surface, f"STR {player.strength}  DEX {player.stats['DEX']}  "
                        f"CON {player.stats['CON']}", (144, 659), 11, T.PARCHMENT_DIM)
        T.text(surface, f"{player.gold} arany", (420, 684), 12, T.GOLD, align="right")
        hunger_color = {"satiated": (148, 196, 112), "hungry": (226, 190, 96),
                        "starving": (224, 84, 64)}[player.hunger_state]
        hunger_text = f"{player.hunger_label} {player.hunger_clock_text()}"
        if getattr(player, "godmode", False):
            hunger_color = (255, 226, 132)
            hunger_text = "GOD MODE"
        T.text(surface, hunger_text, (420, 659), 11, hunger_color, align="right")
        pygame.draw.rect(surface, T.GOLD_DIM, (144, 692, 276, 1))

    @staticmethod
    def _slot_defs(player):
        """The six editable quick slots (1-6).

        Every slot may hold an attack, a class ability, a weapon or any
        backpack item; the labels and tooltips read the live slot contents.
        """
        defs = []
        for index, key in enumerate(player.quick_slots[:6]):
            hotkey = str(index + 1)
            ability = player.abilities.get(key)
            base = split_upgrade(key)[0]
            if key == "attack":
                defs.append((key, "Támadás", hotkey,
                             "Kardcsapás a kijelölt célpontra."))
            elif ability is not None:
                damage = ability_damage_text(ability, player.stats)
                description = ability.description
                if damage:
                    description = f"{damage}. {description}"
                defs.append((key, ability.name, hotkey, description))
            elif base in WEAPONS:
                if is_thrown_weapon(key):
                    hint = (" Gyorshelyről eldobható: gömb repül a cél felé, "
                            "találatonként kopik, és ha bírja, a földre esik.")
                else:
                    hint = " Gyorshelyről felszerelhető."
                defs.append((key, item_display_name(key, player), hotkey,
                             WEAPONS[base].description + hint))
            elif base in ARMORS or base in SHIELDS:
                entry = (ARMORS if base in ARMORS else SHIELDS)[base]
                defs.append((key, item_display_name(key, player), hotkey,
                             entry.description + " Gyorshelyről felszerelhető."))
            elif base in CONSUMABLES or base in KEYS:
                entry = CONSUMABLES.get(base) or KEYS[base]
                defs.append((key, item_display_name(key, player), hotkey,
                             wand_summary(key) if is_wand(key)
                             else entry.description))
            else:
                defs.append((key, key, hotkey, "Üres gyorshely."))
        return defs

    def _ability_state(self, game, key):
        player = game.player
        if key == "attack":
            cooldown = player.attack_cooldown
            total = max(0.01, player.weapon.cooldown)
            return player.attack_cooldown <= 0 and player.pending is None, cooldown / total, ""
        ability = player.abilities.get(key)
        if ability is not None:
            cooldown = player.cooldowns.get(key, 0.0)
            total = max(0.01, ability.cooldown)
            return cooldown <= 0, cooldown / total, f"{cooldown:.1f}s" if cooldown else ""
        count = player.item_count(key)
        if is_wand(key) and count:
            left = player.wand_charge.get(key, 0.0)
            return (left <= 0.0, left / recharge_time(key),
                    f"{left:.1f}s" if left > 0.0 else "")
        return count > 0, 0.0, str(count) if count else "0"

    def _draw_slots(self, surface, game, mouse_pos) -> None:
        player = game.player
        x0, y0, size, gap = 444, 568, 54, 6
        for index, (key, label, hotkey, description) in enumerate(self._slot_defs(player)):
            rect = pygame.Rect(x0 + index * (size + gap), y0, size, size)
            ready, ratio, extra = self._ability_state(game, key)
            T.panel(surface, rect, (36, 31, 25) if ready else (25, 22, 19), T.GOLD_DIM, 2)
            pygame.draw.rect(surface, (22, 19, 16), rect.inflate(-8, -8))
            ability = player.abilities.get(key)
            self._draw_icon(surface, key, rect.inflate(-12, -12), ready,
                            ability.icon if ability is not None else None, player=player)
            held = getattr(game, "quick_hold_ratio", lambda _i: 0.0)(index)
            if held > 0:
                pygame.draw.arc(surface, T.GOLD_BRIGHT, rect.inflate(-5, -5),
                                1.5708 - 6.2832 * held, 1.5708, 3)
            if ratio > 0:
                T.cooldown_wedge(surface, rect.inflate(-4, -4), min(1.0, ratio))
            if extra:
                if extra.endswith("s"):
                    T.text(surface, extra, (rect.centerx, rect.centery - 8), 16, T.PARCHMENT,
                           bold=True, align="center")
                else:
                    T.text(surface, f"x{extra}", (rect.right - 5, rect.bottom - 17), 13,
                           T.PARCHMENT, bold=True, align="right")
            T.text(surface, hotkey, (rect.x + 4, rect.y + 2), 12, T.GOLD_BRIGHT, bold=True)
            pygame.draw.rect(surface, T.GOLD_DIM, rect, 1)
            self.slot_rects.append((rect, key))
            if rect.collidepoint(mouse_pos):
                self._tooltip(surface, mouse_pos, label, description, ready)

        held = item_display_name(player.weapon_key, player) if player.weapon_key else "puszta kéz"
        T.text(surface, f"Fegyver: {held}", (444, 630), 12,
               (232, 96, 86) if player.weapon_curse() else T.PARCHMENT_DIM)
        T.text(surface, "1-6: gyorshely (2,5 mp nyomva: csere) · Shift: futás",
               (444, 646), 11, T.PARCHMENT_DIM)
        T.text(surface, "Space: szünet · I: hátizsák · F1: súgó",
               (444, 661), 11, T.PARCHMENT_DIM)
        if game.paused:
            T.text(surface, "SZÜNET", (444, 679), 15, T.GOLD_BRIGHT, bold=True)
        else:
            T.text(surface, f"{game.fps:.0f} FPS", (444, 681), 11, (104, 98, 82))

    def _tooltip(self, surface, mouse_pos, title, description, ready) -> None:
        font = T.get_font(12)
        lines = T.wrap_text(description, font, 244)[:7]
        width = max(T.text_width(title, 12),
                    *(T.text_width(line, 12) for line in lines)) + 22
        width = min(286, max(140, width))
        height = 24 + len(lines) * 15
        x = min(mouse_pos[0] + 12, LOGICAL_W - width - 8)
        y = max(8, min(mouse_pos[1] - height - 18, LOGICAL_H - height - 8))
        rect = pygame.Rect(x, y, width, height)
        T.panel(surface, rect, (20, 18, 15), T.GOLD, 2)
        T.text(surface, title, (rect.x + 8, rect.y + 5), 13,
               T.GOLD_BRIGHT if ready else (200, 120, 100), bold=True)
        for index, line in enumerate(lines):
            T.text(surface, line, (rect.x + 8, rect.y + 22 + index * 15), 12, T.PARCHMENT)

    def _draw_icon(self, surface, key, rect, ready, icon=None, player=None) -> None:
        color = T.GOLD_BRIGHT if ready else (120, 106, 84)
        cx, cy = rect.center
        if draw_talent_icon(surface, key, rect, ready, frame=False):
            return
        if key == "attack":
            pygame.draw.line(surface, (220, 220, 226), (cx - 12, cy + 12), (cx + 10, cy - 12), 3)
            pygame.draw.line(surface, T.GOLD, (cx - 16, cy + 4), (cx - 4, cy + 14), 3)
            pygame.draw.circle(surface, T.GOLD_DIM, (cx + 10, cy - 12), 3)
        elif key == "heal_potion":
            pygame.draw.rect(surface, T.COPPER, (cx - 4, cy - 16, 8, 8))
            pygame.draw.circle(surface, (190, 50, 50), (cx, cy + 6), 12)
            pygame.draw.circle(surface, (240, 140, 130), (cx - 4, cy + 3), 3)
        elif icon == "strike":
            pygame.draw.arc(surface, color, (cx - 16, cy - 16, 32, 32), -0.8, 2.6, 3)
            pygame.draw.line(surface, color, (cx - 2, cy + 14), (cx + 12, cy + 6), 3)
            pygame.draw.line(surface, T.GOLD_BRIGHT, (cx + 12, cy - 14), (cx - 6, cy + 6), 2)
        elif icon == "bash":
            pygame.draw.polygon(surface, (110, 160, 206),
                                [(cx, cy - 16), (cx + 13, cy - 7), (cx + 9, cy + 10),
                                 (cx, cy + 16), (cx - 9, cy + 10), (cx - 13, cy - 7)])
            pygame.draw.line(surface, T.GOLD_BRIGHT, (cx - 8, cy - 4), (cx + 10, cy - 4), 3)
        elif icon == "cry":
            for radius in (6, 11, 16):
                pygame.draw.arc(surface, color, (cx - radius, cy - radius, radius * 2,
                                                 radius * 2), 0.5, 2.6, 2)
            pygame.draw.circle(surface, T.GOLD_BRIGHT, (cx - 8, cy), 3)
        elif icon == "shot":
            pygame.draw.line(surface, (200, 200, 190), (cx - 15, cy + 12), (cx + 14, cy - 12), 2)
            pygame.draw.polygon(surface, color,
                                [(cx + 16, cy - 14), (cx + 6, cy - 10), (cx + 10, cy - 4)])
            pygame.draw.line(surface, color, (cx - 15, cy + 12), (cx - 9, cy + 6), 2)
        elif icon == "trap":
            pygame.draw.circle(surface, color, (cx, cy + 4), 12, 2)
            for angle in range(0, 360, 45):
                dx = math.cos(math.radians(angle)) * 14
                dy = math.sin(math.radians(angle)) * 14
                pygame.draw.line(surface, color, (cx, cy + 4),
                                 (cx + dx, cy + 4 + dy), 2)
        elif icon == "mark":
            pygame.draw.circle(surface, color, (cx, cy), 13, 2)
            pygame.draw.line(surface, color, (cx - 18, cy), (cx - 9, cy), 2)
            pygame.draw.line(surface, color, (cx + 9, cy), (cx + 18, cy), 2)
            pygame.draw.line(surface, color, (cx, cy - 18), (cx, cy - 9), 2)
            pygame.draw.line(surface, color, (cx, cy + 9), (cx, cy + 18), 2)
            pygame.draw.circle(surface, T.GOLD_BRIGHT, (cx, cy), 3)
        elif icon == "missile":
            pygame.draw.circle(surface, (170, 130, 234), (cx + 4, cy - 3), 9)
            pygame.draw.circle(surface, (236, 220, 255), (cx + 1, cy - 6), 4)
            for offset in (0, 5, 10):
                pygame.draw.line(surface, (150, 112, 220), (cx - 4 - offset, cy + 6 + offset),
                                 (cx - 10 - offset, cy + 12 + offset), 2)
        elif icon == "frost":
            for angle in (0, 60, 120):
                rad = math.radians(angle)
                dx, dy = math.cos(rad) * 15, math.sin(rad) * 15
                pygame.draw.line(surface, color, (cx - dx, cy - dy), (cx + dx, cy + dy), 2)
            pygame.draw.circle(surface, (210, 240, 255), (cx, cy), 3)
        elif icon == "chain":
            pygame.draw.lines(surface, color, False,
                              [(cx - 15, cy - 12), (cx - 5, cy - 2), (cx - 11, cy + 2),
                               (cx + 2, cy + 12), (cx - 2, cy + 2), (cx + 9, cy - 2),
                               (cx + 15, cy - 10)], 2)
        elif icon == "backstab":
            pygame.draw.line(surface, (206, 206, 214), (cx - 12, cy + 14), (cx + 12, cy - 14), 3)
            pygame.draw.line(surface, T.GOLD, (cx - 14, cy + 6), (cx - 6, cy + 16), 3)
            pygame.draw.circle(surface, (176, 44, 44), (cx + 14, cy - 16), 3)
        elif icon == "smoke":
            for ox, oy, radius in ((-8, 4, 8), (2, -4, 9), (10, 6, 7), (-2, 10, 6)):
                pygame.draw.circle(surface, (120, 120, 130), (cx + ox, cy + oy), radius)
            pygame.draw.circle(surface, color, (cx + 2, cy - 4), 5, 1)
        elif icon == "step":
            pygame.draw.ellipse(surface, color, (cx - 14, cy - 12, 10, 16))
            pygame.draw.ellipse(surface, color, (cx + 3, cy - 2, 10, 16))
            pygame.draw.line(surface, T.GOLD_BRIGHT, (cx + 12, cy - 16), (cx + 2, cy - 8), 2)
        elif icon == "kai":
            # Small pixel-style red triquetra: three interlaced petals, kept
            # coarse and tiny to match the other shortcut icons.
            red = (226, 44, 42) if ready else (120, 60, 58)
            bright = (244, 92, 84) if ready else (104, 64, 62)
            for petal in range(3):
                angle = -math.pi / 2 + petal * (2 * math.pi / 3)
                ux, uy = math.cos(angle), math.sin(angle)
                px, py = -uy, ux
                pts = []
                for side in (1, -1):
                    for step in range(0, 7):
                        t = step / 6.0
                        reach = 15.0 * t
                        bulge = side * 5.5 * math.sin(math.pi * t)
                        pts.append((int(cx + ux * reach + px * bulge),
                                    int(cy + uy * reach + py * bulge)))
                pts.append((cx, cy))
                pygame.draw.lines(surface, red, False, pts, 2)
                pygame.draw.circle(surface, bright, (int(cx + ux * 14),
                                                     int(cy + uy * 14)), 1)
            pygame.draw.circle(surface, bright, (cx, cy), 2)
        else:
            # Every item gets its own 3D model as the shortcut icon; an
            # unknown key still falls back to the generic item mesh.
            sprite, tint = resolve_shortcut_icon(key, player)
            draw_item_preview(surface, rect, sprite, tint,
                              pygame.time.get_ticks() / 900.0)
            _base, level = split_upgrade(key)
            if level and player is not None and not player.gear_fully_identified(key):
                level = 0
            if level:
                T.text(surface, f"{level:+d}", (rect.right - 1, rect.bottom - 13), 10,
                       UPGRADE_GREEN if level > 0 else (210, 96, 86), bold=True,
                       align="right")

    # ------------------------------------------------------------------
    def log_filter_click(self, pos, log) -> bool:
        """Open/close the dropdown or apply a Hungarian filter option."""
        if self.log_dropdown_open:
            for row, key in self.log_dropdown_items:
                if row.collidepoint(pos):
                    log.set_filter(key)
                    self.log_dropdown_open = False
                    return True
            if self.log_filter_rect.collidepoint(pos):
                self.log_dropdown_open = False
                return True
            if self.log_dropdown_rect.collidepoint(pos):
                return True
            self.log_dropdown_open = False
            return False
        if self.log_filter_rect.collidepoint(pos):
            self.log_dropdown_open = True
            return True
        return False

    def _draw_log(self, surface, game, mouse_pos=None) -> None:
        log = game.log
        rect = self.log_rect
        self.log_dropdown_items = []
        self.log_dropdown_rect = pygame.Rect(0, 0, 0, 0)
        if getattr(game, "modal_active", lambda: False)():
            self.log_dropdown_open = False
        T.panel(surface, rect, (22, 19, 16), T.GOLD_DIM, 2)
        header = pygame.Rect(rect.x + 3, rect.y + 3, rect.width - 6, 22)
        pygame.draw.rect(surface, (36, 30, 24), header)
        T.text(surface, "Harci napló", (rect.x + 10, rect.y + 6), 13, T.GOLD, bold=True)
        # Dropdown filter button (Hungarian label + caret).
        label = log.filter_label()
        btn_w = max(86, T.text_width(label, 11, bold=True) + 30)
        btn = pygame.Rect(rect.right - 10 - btn_w, rect.y + 5, btn_w, 18)
        hover = bool(mouse_pos) and btn.collidepoint(mouse_pos)
        active = self.log_dropdown_open
        T.panel(surface, btn,
                (62, 50, 30) if active else ((44, 36, 27) if hover else (28, 24, 20)),
                T.GOLD_BRIGHT if active or hover else T.GOLD_DIM, 1, inner=False)
        T.text(surface, label, (btn.centerx - 5, btn.y + 2), 11,
               T.GOLD_BRIGHT if active or hover else T.PARCHMENT,
               bold=True, align="center", shadow=False)
        # Vector caret (the bundled serif fonts have no triangle glyph).
        caret_x = btn.right - 12
        caret_y = btn.centery
        caret_color = T.GOLD_BRIGHT if active or hover else T.PARCHMENT_DIM
        if active:
            pygame.draw.polygon(surface, caret_color,
                                [(caret_x - 4, caret_y + 2),
                                 (caret_x + 4, caret_y + 2),
                                 (caret_x, caret_y - 3)])
        else:
            pygame.draw.polygon(surface, caret_color,
                                [(caret_x - 4, caret_y - 2),
                                 (caret_x + 4, caret_y - 2),
                                 (caret_x, caret_y + 3)])
        self.log_filter_rect = btn
        inner = pygame.Rect(rect.x + 8, rect.y + 30, rect.width - 16, rect.height - 38)
        surface.set_clip(inner)
        entries = log.visible()
        if log.scroll:
            entries = entries[:-log.scroll] if log.scroll < len(entries) else []
        font = T.get_font(12)
        lines = []
        for entry in reversed(entries):
            wrapped = T.wrap_text(entry.text, font, inner.width - 4)
            for line in reversed(wrapped):
                lines.append((line, LOG_COLORS.get(entry.category, T.PARCHMENT)))
            if len(lines) > 40:
                break
        line_height = 14
        y = inner.bottom - line_height
        for line, color in lines:
            if y < inner.y:
                break
            T.text(surface, line, (inner.x, y), 12, color, shadow=False)
            y -= line_height
        surface.set_clip(None)
        if log.scroll:
            T.text(surface, f"+{log.scroll} sor", (rect.right - 10, rect.bottom - 15), 11,
                   T.GOLD_DIM, align="right")
        if self.log_dropdown_open:
            # Opens upward from the log panel so it never leaves the screen.
            row_h = 20
            box_w = max(170, btn_w + 46)
            box_h = len(FILTER_OPTIONS) * row_h + 4
            box = pygame.Rect(rect.right - box_w, max(4, rect.y - box_h - 2),
                              box_w, box_h)
            T.panel(surface, box, (26, 22, 18), T.GOLD, 2)
            row_y = box.y + 2
            for key, option in FILTER_OPTIONS:
                row = pygame.Rect(box.x + 2, row_y, box.width - 4, row_h)
                chosen = key == log.filter
                row_hover = bool(mouse_pos) and row.collidepoint(mouse_pos)
                if chosen or row_hover:
                    pygame.draw.rect(surface, (54, 43, 30) if row_hover
                                     else (42, 35, 27), row)
                T.text(surface, ("● " if chosen else "  ") + option,
                       (row.x + 6, row.y + 4), 11,
                       T.GOLD_BRIGHT if chosen else
                       (T.PARCHMENT if row_hover else T.PARCHMENT_DIM),
                       bold=chosen, shadow=False)
                self.log_dropdown_items.append((row, key))
                row_y += row_h
            self.log_dropdown_rect = box

    # ------------------------------------------------------------------
    def _draw_inventory(self, surface, game, mouse_pos) -> None:
        draw_inventory_panel(self, surface, game, mouse_pos)

    def _draw_quick_swap(self, surface, game, mouse_pos) -> None:
        """1-6 hold selector: replace one quick slot with a backpack item."""
        player = game.player
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 180))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(226, 72, 828, 600)
        T.panel(surface, panel, (28, 24, 20), T.GOLD, 3)
        T.text(surface, "GYORSSELY-CSERE", (panel.centerx, panel.y + 12), 23,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "Válassz gyorshelyet, majd kattints a tárgyra.",
               (panel.centerx, panel.y + 42), 12, T.PARCHMENT_DIM, align="center")
        selected = int(getattr(game, "quick_swap_slot", 0) or 0)
        x0 = panel.x + 24
        for index in range(6):
            rect = pygame.Rect(x0 + index * 128, panel.y + 66, 118, 46)
            hover = rect.collidepoint(mouse_pos)
            active = index == selected
            T.panel(surface, rect, (54, 42, 28) if active else
                    ((40, 34, 26) if hover else (30, 26, 21)),
                    T.GOLD_BRIGHT if active or hover else T.GOLD_DIM, 2)
            key = player.quick_slots[index] if index < len(player.quick_slots) else ""
            if key == "attack":
                label = "Támadás"
            elif key in player.inventory:
                label = item_display_name(key, player)
            elif key in player.abilities:
                label = player.abilities[key].name
            else:
                label = key or "üres"
            if key:
                icon_rect = pygame.Rect(rect.x + 4, rect.y + 8, 30, 30)
                if key == "attack" or key in player.abilities:
                    ability = player.abilities.get(key)
                    self._draw_icon(surface, key, icon_rect, True,
                                    ability.icon if ability is not None else None)
                else:
                    sprite, tint = resolve_shortcut_icon(key, player)
                    draw_item_preview(surface, icon_rect, sprite, tint, 0.0)
            T.text(surface, f"{index + 1}. {label[:11]}", (rect.x + 38, rect.y + 16), 11,
                   T.GOLD_BRIGHT if active else T.PARCHMENT)
            pygame.draw.rect(surface, T.GOLD_DIM, rect, 1)
            self.quick_swap_slot_rects.append((rect, index))

        T.text(surface, "Elérhető tárgyak és képességek", (panel.x + 24, panel.y + 128),
               13, T.GOLD, bold=True)
        entries: list[str] = []
        entries.extend(key for key in player.abilities if key not in entries)
        entries.extend(key for key in player.weapons if player.item_count(key) > 0)
        for key in sorted(player.inventory):
            if player.item_count(key) > 0 and key not in entries:
                entries.append(key)
        col_w = (panel.width - 66) // 3
        row_h = 32
        rows = max(1, (panel.bottom - 70 - (panel.y + 150)) // row_h)
        self.swap_pages = max(1, -(-len(entries) // (rows * 3)))
        self.swap_page = min(self.swap_page, self.swap_pages - 1)
        start = self.swap_page * rows * 3
        for index, key in enumerate(entries[start:start + rows * 3]):
            col, row_index = index % 3, index // 3
            rect = pygame.Rect(panel.x + 24 + col * (col_w + 6),
                               panel.y + 150 + row_index * row_h, col_w, row_h - 3)
            hover = rect.collidepoint(mouse_pos)
            pygame.draw.rect(surface, (46, 38, 28) if hover else (30, 26, 21), rect)
            pygame.draw.rect(surface, T.GOLD_BRIGHT if hover else (56, 50, 40), rect, 1)
            icon = pygame.Rect(rect.x + 3, rect.y + 1, 27, 27)
            if key in player.abilities:
                label = player.abilities[key].name
                self._draw_icon(surface, key, icon, True,
                                player.abilities[key].icon)
            else:
                label = (f"{item_display_name(key, player)} x{player.item_count(key)}"
                         if key in player.inventory else key)
                sprite, tint = resolve_shortcut_icon(key, player)
                draw_item_preview(surface, icon, sprite, tint,
                                  pygame.time.get_ticks() / 900.0)
            T.text(surface, label[:min(30, max(6, (rect.width - 40) // 6))],
                   (rect.x + 33, rect.y + 8), 11, T.PARCHMENT)
            self.quick_swap_item_rows.append((rect, key))
        self.swap_nav += self._draw_pager(surface, mouse_pos, panel.x + 120,
                                         panel.bottom - 42, self.swap_page,
                                         self.swap_pages)
        close = pygame.Rect(panel.centerx - 80, panel.bottom - 42, 160, 32)
        self.quick_swap_close_rect = close
        hover = close.collidepoint(mouse_pos)
        T.panel(surface, close, (54, 42, 30) if hover else (34, 29, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Mégse (Esc)", (close.centerx, close.y + 6), 13,
               T.PARCHMENT, bold=True, align="center")

    @staticmethod
    def _dice_text(dice, upgrade: int = 0) -> str:
        bonus = dice.bonus + upgrade
        return f"{dice.count}d{dice.sides}{bonus:+d}"

    # ------------------------------------------------------------------
    def _draw_shop(self, surface, game, mouse_pos) -> None:
        """Keeper's counter: buy from the pedestals, sell from the backpack.

        The window is deliberately tall: the merchant room stocks a wide range
        of wares and every one of them needs a readable row.  A visible Close
        button sits in the top-right corner next to the Esc hint, and clicking
        the dimmed background also leaves the counter.
        """
        player = game.player
        shop = getattr(game.level, "shop", None) if game.level is not None else None
        if player is None or not shop:
            return
        # Every weapon and armour on the counter is fully identified, plain or
        # upgraded alike; mark them here too so an early HUD draw can never
        # show a shop ware as unknown.
        game.mark_shop_wares_known()
        self.shop_rows = []
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 150))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(196, 40, 888, 650)
        self.shop_panel = panel
        T.panel(surface, panel, (26, 22, 18), T.GOLD, 3)
        T.text(surface, "A boltos pultja", (panel.x + 24, panel.y + 10), 24,
               T.GOLD_BRIGHT, bold=True)
        T.text(surface, f"Arany: {player.gold}", (panel.x + 26, panel.y + 40), 15,
               T.GOLD, bold=True)
        close = pygame.Rect(panel.right - 150, panel.y + 16, 126, 32)
        self.shop_close_rect = close
        hover = close.collidepoint(mouse_pos)
        T.panel(surface, close, (74, 40, 32) if hover else (46, 32, 26),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Bezárás (Esc)", (close.centerx, close.y + 7), 13,
               T.PARCHMENT, bold=True, align="center")
        pygame.draw.line(surface, T.GOLD_DIM, (panel.x + 18, panel.y + 66),
                         (panel.right - 18, panel.y + 66), 1)

        half = (panel.width - 54) // 2
        left = pygame.Rect(panel.x + 18, panel.y + 76, half, panel.height - 116)
        right = pygame.Rect(left.right + 18, panel.y + 76, half, panel.height - 116)
        T.panel(surface, left, (22, 19, 16), T.GOLD_DIM, 2)
        T.panel(surface, right, (22, 19, 16), T.GOLD_DIM, 2)
        T.text(surface, "Megvásárolható", (left.x + 12, left.y + 8), 14, T.GOLD,
               bold=True)
        T.text(surface, "Eladható holmid", (right.x + 12, right.y + 8), 14, T.GOLD,
               bold=True)
        self.shop_rows = []
        self.shop_hover = None

        def upgrade_of(key: str) -> int:
            return gear_visible_upgrade(key, player)

        # Both halves of the counter use the backpack's scrolling categories:
        # wares on the left, the hero's sellable goods on the right.
        available: list[tuple[int, dict]] = []
        displayed: list[tuple[int, dict]] = []
        for index, entry in enumerate(shop["stock"]):
            if entry.get("sold"):
                # Second-hand wares the hero sold to the keeper.  They keep
                # their sold_by_player / cursed flags and stay buyable.
                if entry.get("display_key"):
                    displayed.append((index, entry))
                continue
            available.append((index, entry))
        available.sort(key=lambda pair: (
            -upgrade_of(pair[1]["key"]),
            pair[0]))
        buy_entries = [("buy", index, entry) for index, entry in available]
        buy_entries += [("resale", index, entry) for index, entry in displayed]

        def draw_ware(cell, visible, payload, hover) -> None:
            tag, index, entry = payload
            key = entry["key"] if tag == "buy" else entry["display_key"]
            kind = _gear_kind(player, key) or "consumable"
            if tag == "buy":
                price = int(entry["price"])
            else:
                price = int(entry.get("display_price") or 0)
                if price <= 0:
                    price = int(item_buy_price(visible_key(key, player), game.floor))
            affordable = player.gold >= price
            if tag == "resale":
                self._inventory_row_fill(
                    surface, cell, upgrade_of(key), False, hover,
                    UPGRADE_GREEN if upgrade_of(key) else
                    (T.GOLD_BRIGHT if hover else (70, 96, 76)),
                    cursed=is_cursed(visible_key(key, player)))
            else:
                self._inventory_row_fill(
                    surface, cell, upgrade_of(key), False, hover,
                    UPGRADE_GREEN if upgrade_of(key) else
                    (T.GOLD_BRIGHT if hover else (56, 50, 40)),
                    cursed=is_cursed(key) and gear_curse_visible(key, player))
            self._grid_icon(surface, kind, key, player, pygame.Rect(
                cell.x, cell.y - 1, cell.width, cell.height - 11))
            if tag == "resale":
                T.text(surface, "vissza", (cell.x + 4, cell.y + 3), 9,
                       (150, 196, 156), shadow=False)
            T.text(surface, f"{price} ar." if price > 0 else "Ingyen", (cell.centerx, cell.bottom - 16), 11,
                   (150, 214, 132) if price <= 0 else
                   T.GOLD_BRIGHT if affordable else (196, 104, 92),
                   align="center", shadow=False)
            self.shop_rows.append((visible, tag, index))
            if hover:
                self.shop_hover = (
                    kind, key,
                    "Bal klikk: visszavásárlás · Jobb klikk: vizsgálat"
                    if tag == "resale" else
                    "Bal klikk: vásárlás · Jobb klikk: vizsgálat")
        self.shop_buy_grid.draw(
            surface, pygame.Rect(left.x + 10, left.y + 30,
                                 left.width - 20, left.height - 40),
            [(item_category(player.gear_base(ware)), upgrade_of(ware) > 0,
              (tag, index, entry))
             for tag, index, entry in buy_entries
             for ware in (entry["key"] if tag == "buy" else entry["display_key"],)],
            mouse_pos, draw_ware, "Minden elfogyott - gyere vissza később.")

        sell_entries: list[tuple[str, str]] = []
        worn = {player.weapon_key, player.armor_key,
                player.helm_key, player.shield_key}
        for key in player.weapons:
            if player.item_count(key) > 0:
                sell_entries.append(("weapon", key))
        for key in sorted(player.inventory):
            if player.item_count(key) <= 0:
                continue
            base = player.gear_base(key)
            if base in ARMORS or base in SHIELDS:
                if any(existing == key for _k, existing in sell_entries):
                    continue
                kind = ("helm" if is_helm(base) else
                        ("armor" if base in ARMORS else "shield"))
                sell_entries.append((kind, key))
            elif base in CONSUMABLES or base in KEYS:
                sell_entries.append(("consumable", key))
        sell_entries.sort(key=lambda pair: (
            -upgrade_of(pair[1]), 0 if pair[1] in worn else 1,
            visible_key(pair[1], player), split_tag(pair[1])[1]))

        def draw_goods(cell, visible, payload, hover) -> None:
            kind, key = payload
            count = player.item_count(key)
            equipped = ((key == player.weapon_key and count <= 1)
                        or (key == player.armor_key and count <= 1)
                        or (key == player.helm_key and count <= 1)
                        or (key == player.shield_key and count <= 1))
            price = game._shop_sell_price(key)
            hover = hover and not equipped
            self._inventory_row_fill(
                surface, cell, upgrade_of(key), False, hover,
                UPGRADE_GREEN if upgrade_of(key) else
                (T.GOLD_BRIGHT if hover else (56, 50, 40)),
                cursed=is_cursed(key) and gear_curse_visible(key, player))
            self._grid_icon(surface, kind, key, player, pygame.Rect(
                cell.x, cell.y - 1, cell.width, cell.height - 11))
            if equipped:
                T.text(surface, "X", (cell.x + 5, cell.y + 3), 12,
                       T.GOLD_BRIGHT, bold=True, shadow=False)
            T.text(surface, "viselt" if equipped else
                   f"+{price}" if price > 0 else "leadás",
                   (cell.centerx, cell.bottom - 16), 11,
                   (140, 126, 112) if equipped else T.GOLD_BRIGHT,
                   align="center", shadow=False)
            if not equipped:
                self.shop_rows.append((visible, "sell", key))
                if hover:
                    self.shop_hover = (kind, key,
                                       "Bal klikk: eladás · Jobb klikk: vizsgálat")
        self.shop_sell_grid.draw(
            surface, pygame.Rect(right.x + 10, right.y + 30,
                                 right.width - 20, right.height - 40),
            [(item_category(player.gear_base(key)), upgrade_of(key) > 0, (kind, key))
             for kind, key in sell_entries],
            mouse_pos, draw_goods, "Nincs eladható tárgy a hátizsákban.")

        T.text(surface, "Esc / Bezárás / háttér: kilépés.",
               (panel.centerx, panel.bottom - 22), 11, T.PARCHMENT_DIM,
               align="center")
        # Tooltips last: the hero's own goods and the counter stock both stay
        # above the shop panel, never behind it.
        if self.shop_hover is not None:
            self._item_tooltip(surface, game, mouse_pos, *self.shop_hover[:2],
                               footer=self.shop_hover[2])
        controls = ([rect for rect, _tag, _index in self.shop_rows]
                    + [close])
        self.last_shop_layout = T.validate_layout(controls, panel)


    @staticmethod
    def _enchant_badge(surface, rect: pygame.Rect, enchant, cursed: bool) -> None:
        """Tiny effect icon on the model: shape and colour name the magic."""
        effect = getattr(enchant, "effect", "tempered") if enchant else "curse"
        tint = (196, 62, 56) if cursed else tuple(getattr(enchant, "color",
                                                         (232, 220, 150)))
        pygame.draw.rect(surface, (18, 16, 14), rect, border_radius=4)
        pygame.draw.rect(surface, tint, rect, 2, border_radius=4)
        cx, cy = rect.centerx, rect.centery
        if cursed:
            # Skull: a pale head with two dark eye sockets and a jaw.
            pygame.draw.circle(surface, (238, 232, 220), (cx, cy - 2), 6)
            pygame.draw.circle(surface, (30, 24, 22), (cx - 2, cy - 3), 2)
            pygame.draw.circle(surface, (30, 24, 22), (cx + 2, cy - 3), 2)
            pygame.draw.line(surface, (30, 24, 22), (cx, cy + 2),
                             (cx, cy + 5), 1)
        elif effect == "burn":
            pygame.draw.polygon(surface, tint, [(cx, cy - 7), (cx + 5, cy + 5),
                                                (cx - 5, cy + 5)])
            pygame.draw.polygon(surface, (250, 238, 190),
                                [(cx, cy - 1), (cx + 2, cy + 5),
                                 (cx - 2, cy + 5)])
        elif effect in ("poison", "vampiric"):
            pygame.draw.polygon(surface, tint, [(cx, cy - 7), (cx + 5, cy + 1),
                                                (cx, cy + 6), (cx - 5, cy + 1)])
        elif effect == "chill":
            for dx, dy in ((0, -7), (0, 7), (-6, -3), (6, 3), (-6, 3), (6, -3)):
                pygame.draw.line(surface, tint, (cx, cy), (cx + dx, cy + dy), 1)
        elif effect == "shock":
            pygame.draw.lines(surface, tint, False,
                              [(cx + 3, cy - 7), (cx - 3, cy), (cx + 2, cy),
                               (cx - 3, cy + 7)], 2)
        elif effect in ("stun", "lucky"):
            for index in range(4):
                angle = math.tau * index / 4.0
                pygame.draw.line(surface, tint,
                                 (cx + math.cos(angle) * 7,
                                  cy + math.sin(angle) * 7),
                                 (cx - math.cos(angle) * 7,
                                  cy - math.sin(angle) * 7), 2)
        elif effect == "eldritch":
            pygame.draw.ellipse(surface, tint, (cx - 7, cy - 4, 14, 8), 2)
            pygame.draw.circle(surface, tint, (cx, cy), 2)
        elif effect == "grim":
            pygame.draw.arc(surface, tint, (cx - 7, cy - 7, 14, 14),
                            math.radians(200), math.radians(340), 2)
            pygame.draw.line(surface, (238, 232, 220), (cx + 4, cy - 4),
                             (cx + 8, cy - 1), 2)
        elif effect == "unstable":
            pygame.draw.circle(surface, tint, (cx, cy), 6, 1)
            pygame.draw.circle(surface, tint, (cx, cy), 2)
        else:
            pygame.draw.polygon(surface, tint, [(cx, cy - 7), (cx + 6, cy),
                                                (cx, cy + 7), (cx - 6, cy)])

    def _item_tooltip(self, surface, game, mouse_pos, kind: str, key: str,
                      footer: str = "Kattints: felszerelés / használat") -> None:
        """Hover tooltip with the live 3D model; never overflows the screen."""
        player = game.player
        base = player.gear_base(key)
        upgrade = (player.weapon_upgrade(key) if kind == "weapon"
                   else player.armor_upgrade(key))
        if kind == "weapon":
            entry = WEAPONS.get(base)
            if entry is None:
                return
            color = entry.color
            title = item_display_name(key, player)
            description = item_description(key)
            dur_left, dur_max = thrown_durability(key, player)
            if dur_max:
                warn = " (hamarosan eltörik!)" if dur_left <= 1 else ""
                description = (f"Tartósság: {dur_left}/{dur_max} találat"
                               f"{warn}. " + description)
            enchant = visible_enchantment(key, player)
            if enchant is not None:
                description = f"{enchant.name} bűvölet: {enchant.description} {description}"
            full = player.gear_fully_identified(key)
            # The hidden -N curse number is only named after identification;
            # the red row wash still warns the hero before that.
            curse = curse_level(key) if full else 0
            if curse:
                description = (f"Átkozott: -{curse} sebzés, találat és hatótáv. "
                               f"Átoktörő vagy fejlesztési tekercs oldhatja. "
                               + description)
            owned = player.item_count(key)
            if not full:
                stat_line = HIDDEN_UPGRADE_TEXT
                if owned:
                    stat_line += f" · készlet {owned}"
            else:
                hit = entry.hit_bonus + upgrade - curse
                thac0 = max(1, player.thac0 - player.proficiency_thac0_bonus(key) - hit)
                stat_line = (f"THAC0 {thac0} · {weapon_damage_text(entry, upgrade, curse)} · "
                             f"támadás {hit:+d} · "
                             f"hatótáv {max(1.0, entry.reach - min(0.2, 0.1 * curse)):.1f}")
                if owned:
                    stat_line += f" · készlet {owned}"
                required, missing = strength_needed(key), player.weapon_missing(key)
                if required:
                    stat_line += f" · STR {required}"
                    if missing:
                        stat_line += f" (hiányzik {missing}: {weak_grip_text(missing)})"
        elif kind in ("armor", "shield", "helm"):
            entry = (ARMORS if kind in ("armor", "helm") else SHIELDS).get(base)
            if entry is None:
                return
            color = entry.color
            title = item_display_name(key, player)
            description = item_description(key)
            enchant = visible_enchantment(key, player)
            if enchant is not None:
                description = f"{enchant.name} bűvölet: {enchant.description} {description}"
            full = player.gear_fully_identified(key)
            curse = curse_level(key) if full else 0
            if curse:
                description = (f"Átkozott: -{curse} védelem. Átoktörő vagy "
                               f"fejlesztési tekercs oldhatja. " + description)
            equipped = ((key == player.armor_key) if kind == "armor" else
                        (key == player.helm_key) if kind == "helm" else
                        (key == player.shield_key))
            owned = player.item_count(key)
            status = (("felszerelve" if equipped else "a hátizsákban") if owned
                      else "megvásárolható")
            if not armor_value_known(key, player):
                # Nobody knows yet: only what this kind usually offers.
                stat_line = f"{protection_text(entry.ac_mod, 0)} körül, felvéve derül ki"
                if owned:
                    stat_line += f" · készlet {owned}"
                stat_line += f" · {status}"
            else:
                if kind == "armor":
                    ac, req = player.armor_ac_mod(key), player.armor_str_req(key)
                elif kind == "helm":
                    ac, req = player.helm_ac_mod(key), player.helm_str_req(key)
                else:
                    ac = (int(entry.ac_mod) - min(MAX_UPGRADE, upgrade) + curse)
                    req = player.shield_str_req(key)
                stat_line = f"{protection_text(ac, 0)} · "
                if owned:
                    stat_line += f"készlet {owned} · "
                stat_line += status
                if req:
                    stat_line += f" · STR {req}"
                if kind == "armor" and equipped and player.armor_strength_penalty():
                    stat_line += f" ({player.armor_strength_penalty():+d} AC)"
                if kind == "helm" and equipped and player.helm_strength_penalty():
                    stat_line += f" ({player.helm_strength_penalty():+d} AC)"
        else:
            entry = CONSUMABLES.get(base) or KEYS.get(base)
            if entry is None:
                return
            color = item_display_color(key, player)
            title = item_display_name(key, player)
            description = item_description(key)
            if is_wand(key):
                description = f"{wand_summary(key)} {description}"
            if is_potion(key) and not player.knows_item(key):
                description = unknown_potion_description(key, player)
            elif is_scroll(key) and not player.knows_item(key):
                description = ("Ismeretlen tekercs. A felirata még nem "
                               "olvasható, a hatása az első felolvasásig rejtve marad.")
            stat_line = f"Készlet: {player.item_count(key)}"
            blessed_ankh = (base == "ankh"
                            and getattr(player, "ankh_blessed", False))
            if blessed_ankh:
                stat_line = (f"MEGÁLDOTT: {player.blessed_ankhs} · "
                             f"készlet {player.item_count(key)}")
            elif base == "dew_vial":
                charge = clamp_dew(getattr(player, "dew_charge", 0))
                stat_line = (f"Töltet: {charge}/{DEW_VIAL_MAX} "
                             f"({dew_vial_stage(charge)}) · gyógyítás: "
                             f"+{dew_vial_heal_amount(player.max_hp, charge)} HP")
                if charge >= DEW_VIAL_MAX:
                    stat_line += " · 20/20: Ankh megáldható"
            upgrade = 0

        width = 404
        font = T.get_font(11)
        stat_lines = T.wrap_text(stat_line, font, width - 150)[:2]
        desc_lines = T.wrap_text(description, font, width - 150)[:6]
        height = 46 + len(stat_lines) * 14 + len(desc_lines) * 14 + 20
        height = min(210, max(120, height))
        x = mouse_pos[0] + 18
        if x + width > LOGICAL_W - 8:
            x = mouse_pos[0] - width - 18
        x = max(8, x)
        # Stay above the combat log (bottom right) as well as inside the screen.
        y = max(8, min(mouse_pos[1] - height // 2,
                       min(LOGICAL_H - height - 8, self.log_rect.top - height - 8)))
        rect = pygame.Rect(x, y, width, height)
        T.panel(surface, rect, (20, 17, 14), T.GOLD, 2)

        preview = pygame.Rect(rect.x + 10, rect.y + 10, 112, height - 20)
        T.panel(surface, preview, (11, 10, 9), T.GOLD_DIM, 1, inner=False)
        enchant = visible_enchantment(key, player)
        curse = curse_level(visible_key(key, player))
        upgrade = gear_visible_upgrade(key, player) if kind != "consumable" else 0
        preview_coat = enchant.color if enchant is not None else None
        if preview_coat is None and split_upgrade(key)[0] == "whip":
            from game.render3d.whip import visual_signature
            signature = visual_signature(key, player)
            if signature is not None:
                preview_coat = signature[0]
        draw_item_preview(surface, preview.inflate(-8, -8), item_visual(key, player), color,
                          pygame.time.get_ticks() / 900.0,
                          relative=split_upgrade(key)[0] in WEAPONS,
                          enchant=preview_coat)
        blessed_ankh_row = (split_upgrade(key)[0] == "ankh"
                            and getattr(player, "ankh_blessed", False))
        blink_pulse = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() / 160.0)
        if blessed_ankh_row:
            # Pulsing white halo around the preview while the Ankh is blessed.
            halo_w = int(160 + 95 * blink_pulse)
            pygame.draw.rect(surface, (halo_w, halo_w, min(255, halo_w + 6)),
                             preview.inflate(4, 4), 2)
            glow_c = (255, 255, 255)
            pygame.draw.circle(surface, glow_c, (preview.right - 14, preview.y + 14),
                               max(2, int(2 + 3 * blink_pulse)))
        if enchant is not None or curse:
            # A small badge in the model's bottom-right corner: green/coloured
            # for a blessing, blood red for a curse.
            badge = pygame.Rect(preview.right - 24, preview.bottom - 24, 22, 22)
            self._enchant_badge(surface, badge, enchant, bool(curse))

        tx = preview.right + 14
        max_text_w = rect.right - tx - 10
        # Shorten the title with an ellipsis instead of cutting a letter.
        shown_title = title
        while shown_title and T.text_width(shown_title, 15) > max_text_w:
            shown_title = shown_title[:-1]
        if shown_title != title:
            shown_title = shown_title[:-1] + "…"
        title_color = UPGRADE_GREEN if upgrade else T.GOLD_BRIGHT
        if blessed_ankh_row:
            white_w = int(205 + 50 * blink_pulse)
            title_color = (white_w, white_w, min(255, white_w + 8))
        T.text(surface, shown_title, (tx, rect.y + 8), 15,
               title_color, bold=True)
        line_y = rect.y + 32
        for line in stat_lines:
            # The wrapper already fits the width; a hard slice cut words.
            T.text(surface, line, (tx, line_y), 11, T.PARCHMENT)
            line_y += 14
        for line in desc_lines:
            # Keep the footer line clear: stop one text line above it.
            if line_y > rect.bottom - 34:
                break
            T.text(surface, line, (tx, line_y), 11, T.PARCHMENT_DIM, shadow=False)
            line_y += 14
        T.text(surface, footer, (tx, rect.bottom - 16), 10, (128, 118, 98),
               shadow=False)
        return rect

    # ------------------------------------------------------------------
    def _draw_upgrade_menu(self, surface, game, mouse_pos) -> None:
        player = game.player
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 175))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 410, 84, 820, 566)
        T.panel(surface, panel, (28, 24, 19), T.GOLD, 3)
        T.text(surface, "FEJLESZTÉSI TEKERCS", (panel.centerx, panel.y + 14), 24,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "Fegyver vagy páncél: +1 szint, jobb sebzés/védelem, "
                        "kisebb erőigény, helyreállított állapot.",
               (panel.centerx, panel.y + 45), 12, T.PARCHMENT_DIM, align="center")
        columns = (("Fegyverek és varázspálcák",
                    [(key, "weapon") for key in player.weapons]
                    + [(key, "wand") for key in sorted(player.inventory)
                       if is_wand(key)]),
                   ("Páncélok, pajzsok és gyűrűk", []))
        for key in sorted(player.inventory):
            base = player.gear_base(key)
            if player.item_count(key) > 0 and (base in ARMORS or base in SHIELDS):
                columns[1][1].append((key, "helm" if is_helm(base) else
                                      ("armor" if base in ARMORS else "shield")))
            elif player.item_count(key) > 0 and is_ring(key):
                columns[1][1].append((key, "ring"))
        last_upgraded = getattr(player, "last_upgraded_key", None)
        worn = {player.weapon_key, player.armor_key, player.helm_key,
                player.shield_key, player.ring_key_1, player.ring_key_2}
        worn.discard(None)
        for _title, entries in columns:
            # Worn / equipped pieces always sit at the very top of the grid,
            # above every carried item, then the last upgraded piece.
            entries.sort(key=lambda pair: (0 if pair[0] in worn else 1,
                                           0 if pair[0] == last_upgraded else 1,
                                           visible_key(pair[0], player),
                                           split_tag(pair[0])[1]))
        col_w = (panel.width - 78) // 2
        revealed = (panel.bottom - 74) - (panel.y + 98)
        per_page = max(1, revealed // 42)
        rows_total = max((len(entries) for _title, entries in columns), default=0)
        self.upgrade_pages = max(1, (rows_total + per_page - 1) // per_page)
        self.upgrade_page = min(self.upgrade_page, self.upgrade_pages - 1)
        start = self.upgrade_page * per_page
        # The clip starts above the column headers so they are never cut.
        surface.set_clip(pygame.Rect(panel.x + 18, panel.y + 72, panel.width - 36,
                                     panel.height - 152))
        for col, (title, entries) in enumerate(columns):
            x = panel.x + 26 + col * (col_w + 26)
            T.text(surface, title, (x, panel.y + 76), 14, T.GOLD, bold=True)
            y = panel.y + 98
            for key, kind in entries[start:start + per_page]:
                rect = pygame.Rect(x, y, col_w, 38)
                hover = rect.collidepoint(mouse_pos)
                is_worn = key in worn
                T.panel(surface, rect, (66, 52, 30) if is_worn else
                        ((48, 40, 29) if hover else (30, 26, 21)),
                        T.GOLD_BRIGHT if (is_worn or hover) else T.GOLD_DIM, 2)
                level = gear_visible_upgrade(key, player)
                name = item_display_name(key, player)
                T.text(surface, name[:24], (rect.x + 10, rect.y + 4), 13,
                       UPGRADE_GREEN if level else T.PARCHMENT, bold=True)
                if is_worn:
                    T.text(surface, "VISELT", (rect.right - 8, rect.y + 4), 9,
                           T.GOLD_BRIGHT, bold=True, align="right")
                base = player.gear_base(key)
                curse = curse_level(key) if gear_curse_visible(key, player) else 0
                if kind == "wand":
                    detail = (f"{wand_lines(key)[0]} · töltés "
                              f"{recharge_time(key):.2f} mp")
                elif kind == "ring":
                    detail = jewels.effect_text(key, player)
                elif kind == "weapon":
                    weapon = WEAPONS[base]
                    detail = (f"{weapon_damage_text(weapon, level, curse)} · "
                              f"támadás +{weapon.hit_bonus + level - curse}")
                else:
                    entry = (ARMORS if kind in ("armor", "helm") else SHIELDS)[base]
                    detail = (f"{protection_text(entry.ac_mod, level, curse)} · "
                              f"STR {strength_needed(key if level else base)}")
                if level >= upgrade_limit(base):
                    detail += " · MAX"
                T.text(surface, detail, (rect.x + 10, rect.y + 22), 10,
                       T.PARCHMENT_DIM)
                enchant = visible_enchantment(key, player)
                if enchant is not None or curse:
                    self._enchant_badge(
                        surface, pygame.Rect(rect.right - 24, rect.y + 10, 18, 18),
                        enchant, bool(curse))
                self.upgrade_rows.append((rect, (kind, key)))
                y += 42
            if not entries:
                T.text(surface, "Nincs fejleszthető tárgy.", (x, y), 11,
                       T.PARCHMENT_DIM)
        surface.set_clip(None)
        self.upgrade_nav = self._draw_pager(surface, mouse_pos,
                                           panel.centerx - 240,
                                           panel.bottom - 48,
                                           self.upgrade_page,
                                           self.upgrade_pages)

        cancel = pygame.Rect(panel.centerx - 90, panel.bottom - 48, 180, 34)
        self.upgrade_cancel_rect = cancel
        hover = cancel.collidepoint(mouse_pos)
        T.panel(surface, cancel, (52, 42, 30) if hover else (34, 29, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Mégse", (cancel.centerx, cancel.y + 5), 14, T.PARCHMENT,
               bold=True, align="center")
        hint = "Esc: mégse · a tekercs egy kiválasztott tárgyra hat"
        if self.upgrade_pages > 1:
            hint = "Nyilak: lapok · " + hint
        T.text(surface, hint, (panel.centerx, panel.y + 62), 10,
               (128, 118, 98), align="center")

    def _draw_curse_menu(self, surface, game, mouse_pos) -> None:
        """Scroll of Remove Curse: pick one cursed piece to free."""
        player = game.player
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 175))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 400, 96, 800, 540)
        T.panel(surface, panel, (28, 24, 19), T.GOLD, 3)
        T.text(surface, "ÁTOKTÖRÉS TEKERCS", (panel.centerx, panel.y + 14), 24,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "Válassz egy átkozott tárgyat: az átok lefoszik, a "
                        "-N büntetés +N fejlesztéssé fordul, a tárgy a hátizsákba "
                        "kerül.",
               (panel.centerx, panel.y + 45), 12, T.PARCHMENT_DIM,
               align="center")
        entries = game._cursed_items()
        surface.set_clip(pygame.Rect(panel.x + 18, panel.y + 92,
                                     panel.width - 36, panel.height - 172))
        y = panel.y + 100 - self.curse_scroll
        for kind, key in entries:
            if y + 46 > panel.bottom - 74 or y < panel.y + 92:
                y += 48
                continue
            rect = pygame.Rect(panel.x + 26, y, panel.width - 52, 42)
            hover = rect.collidepoint(mouse_pos)
            T.panel(surface, rect, (58, 30, 28) if hover else (38, 24, 22),
                    (214, 92, 84) if hover else (128, 62, 58), 2)
            name = item_display_name(key, player)
            T.text(surface, name[:44], (rect.x + 12, rect.y + 4), 14,
                   (246, 176, 168), bold=True)
            curse = curse_level(key)
            base = split_upgrade(key)[0]
            upgrade = gear_visible_upgrade(key, player)
            level = max(upgrade, curse)
            if kind == "ring":
                detail = jewels.effect_text(key, player)
            elif kind == "weapon":
                entry = WEAPONS[base]
                detail = (f"{weapon_damage_text(entry, upgrade, curse)} · "
                          f"támadás +{entry.hit_bonus + upgrade - curse}")
            else:
                entry = (ARMORS if kind in ("armor", "helm") else SHIELDS)[base]
                detail = protection_text(entry.ac_mod, upgrade, curse)
            T.text(surface, f"Átok -{curse} → +{level} fejlesztés · {detail}",
                   (rect.x + 12, rect.y + 23), 10, T.PARCHMENT_DIM)
            self._enchant_badge(surface, pygame.Rect(rect.right - 26, rect.y + 11,
                                                    20, 20),
                                enchantment_of(key), True)
            self.curse_rows.append((rect, (kind, key)))
            y += 48
        surface.set_clip(None)
        content = len(entries) * 48 + 6
        visible = (panel.bottom - 74) - (panel.y + 100)
        self.curse_scroll_max = max(0, content - visible)
        self.curse_scroll = min(self.curse_scroll, self.curse_scroll_max)
        if not entries:
            T.text(surface, "Nincs átkozott felszerelés.",
                   (panel.centerx, panel.y + 130), 14, T.PARCHMENT_DIM,
                   align="center")
        cancel = pygame.Rect(panel.centerx - 90, panel.bottom - 48, 180, 34)
        self.curse_cancel_rect = cancel
        hover = cancel.collidepoint(mouse_pos)
        T.panel(surface, cancel, (52, 42, 30) if hover else (34, 29, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Mégse", (cancel.centerx, cancel.y + 5), 14, T.PARCHMENT,
               bold=True, align="center")
        hint = "Esc: mégse · a tekercs egy kiválasztott tárgyra hat"
        if self.curse_scroll_max:
            hint = "Görgő: lista · " + hint
        T.text(surface, hint, (panel.centerx, panel.y + 62), 10,
               (128, 118, 98), align="center")

    # ------------------------------------------------------------------
    def _draw_identify_menu(self, surface, game, mouse_pos) -> None:
        """Scroll of Identify: pick one unknown item to unveil."""
        player = game.player
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 175))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 400, 96, 800, 540)
        T.panel(surface, panel, (26, 22, 32), T.GOLD, 3)
        T.text(surface, "AZONOSÍTÁS TEKERCSE", (panel.centerx, panel.y + 14), 24,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "Kiválasztott tárgy valódi neve és hatása felfedül. Egy "
                        "tekercsfajta minden példánya egyszerre lesz ismert.",
               (panel.centerx, panel.y + 45), 12, T.PARCHMENT_DIM,
               align="center")
        entries = game._unidentified_items()
        surface.set_clip(pygame.Rect(panel.x + 18, panel.y + 92,
                                     panel.width - 36, panel.height - 172))
        y = panel.y + 100 - self.identify_scroll
        for key in entries:
            if y + 46 > panel.bottom - 74 or y < panel.y + 92:
                y += 48
                continue
            rect = pygame.Rect(panel.x + 26, y, panel.width - 52, 42)
            hover = rect.collidepoint(mouse_pos)
            T.panel(surface, rect, (46, 36, 60) if hover else (34, 28, 42),
                    (182, 154, 222) if hover else (112, 94, 150), 2)
            name = item_display_name(key, player)
            T.text(surface, name[:44], (rect.x + 12, rect.y + 4), 14,
                   (218, 202, 240), bold=True)
            base = split_upgrade(key)[0]
            if base in CONSUMABLES:
                hint = ("első korty felfedi" if is_potion(base)
                        else "első felolvasás felfedi")
            else:
                hint = "felszerelés felfedi a bűvöletet"
            T.text(surface, f"Ismeretlen · {hint}", (rect.x + 12, rect.y + 23),
                   10, T.PARCHMENT_DIM)
            self.identify_rows.append((rect, key))
            y += 48
        surface.set_clip(None)
        content = len(entries) * 48 + 6
        visible = (panel.bottom - 74) - (panel.y + 100)
        self.identify_scroll_max = max(0, content - visible)
        self.identify_scroll = min(self.identify_scroll, self.identify_scroll_max)
        if not entries:
            T.text(surface, "Nincs ismeretlen tárgy a hátizsákban.",
                   (panel.centerx, panel.y + 130), 14, T.PARCHMENT_DIM,
                   align="center")
        cancel = pygame.Rect(panel.centerx - 90, panel.bottom - 48, 180, 34)
        self.identify_cancel_rect = cancel
        hover = cancel.collidepoint(mouse_pos)
        T.panel(surface, cancel, (52, 42, 30) if hover else (34, 29, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Mégse", (cancel.centerx, cancel.y + 5), 14, T.PARCHMENT,
               bold=True, align="center")
        hint = "Esc: mégse · a tekercs egy kiválasztott tárgyra hat"
        if self.identify_scroll_max:
            hint = "Görgő: lista · " + hint
        T.text(surface, hint, (panel.centerx, panel.y + 62), 10,
               (128, 118, 98), align="center")

    def _draw_throw_menu(self, surface, game, mouse_pos) -> None:
        """Harmful draughts: pick one to hurl as a lingering area attack."""
        player = game.player
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 175))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 390, 126, 780, 440)
        T.panel(surface, panel, (30, 24, 18), T.GOLD, 3)
        T.text(surface, "ÁRTALMAS ITAL ELDOBÁSA", (panel.centerx, panel.y + 14),
               24, T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "Az ital a földhöz csapódik, és egy ideig mindenkit sebez, "
                        "aki a területén áll - téged is.",
               (panel.centerx, panel.y + 45), 12, T.PARCHMENT_DIM,
               align="center")
        entries = game._harmful_items()
        y = panel.y + 96
        for key in entries:
            if y + 52 > panel.bottom - 74:
                break
            rect = pygame.Rect(panel.x + 30, y, panel.width - 60, 46)
            hover = rect.collidepoint(mouse_pos)
            T.panel(surface, rect, (66, 40, 26) if hover else (42, 30, 22),
                    (232, 158, 96) if hover else (150, 106, 70), 2)
            base = split_upgrade(key)[0]
            tint = (item_display_color(key, player) if base in CONSUMABLES
                    else T.PARCHMENT)
            T.text(surface, item_display_name(key, player)[:46],
                   (rect.x + 12, rect.y + 4), 15, tint, bold=True)
            if base == "liquid_flame":
                detail = "2,5 csempe láng · mindenkit megéget, 10 mp égés"
            elif base == "paralytic_gas":
                detail = "2,8 csempe gáz · aki benne áll, megbénul"
            elif base == "corrosive_gas":
                detail = ("2,8 csempe maró felhő · folyamatos savsebzés, "
                           "kilépve 3 mp maró nyálka")
            else:
                detail = ("2,8 csempe felhő · 10 mp mérgezés, "
                           "kilépve 3 mp méreg")
            T.text(surface, f"{detail} · nálad: {player.item_count(key)}",
                   (rect.x + 12, rect.y + 25), 10, T.PARCHMENT_DIM)
            self.throw_rows.append((rect, key))
            y += 52
        if not entries:
            T.text(surface, "Nincs nálad ártalmas ital.",
                   (panel.centerx, panel.y + 140), 14, T.PARCHMENT_DIM,
                   align="center")
        cancel = pygame.Rect(panel.centerx - 90, panel.bottom - 48, 180, 34)
        self.throw_cancel_rect = cancel
        hover = cancel.collidepoint(mouse_pos)
        T.panel(surface, cancel, (52, 42, 30) if hover else (34, 29, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Mégse", (cancel.centerx, cancel.y + 5), 14, T.PARCHMENT,
               bold=True, align="center")
        T.text(surface, "Esc: mégse · utána kattints a földre, ahová dobni akarsz",
               (panel.centerx, panel.y + 62), 10, (128, 118, 98),
               align="center")

    @staticmethod
    def _draw_seed_tile(surface, game, world) -> None:
        """The whole tile a seed would land on, coloured by what becomes of it."""
        from game.core.plants import seed_target
        (tx, ty), fate = seed_target(game.level, game.player, world)
        color = {"grows": (112, 226, 92), "lies": (240, 196, 84), "no": (226, 72, 58)}[fate]
        corners = [game.renderer.camera.project((tx + ox, ty + oy, 0.03))
                   for ox, oy in ((0, 0), (1, 0), (1, 1), (0, 1))]
        if None in corners:
            return
        points = [(int(p[0]), int(p[1])) for p in corners]
        box = pygame.Rect(min(p[0] for p in points), min(p[1] for p in points), 1, 1)
        box.width = max(p[0] for p in points) - box.x + 1
        box.height = max(p[1] for p in points) - box.y + 1
        if box.width < 600 and box.height < 600:
            glass = pygame.Surface(box.size, pygame.SRCALPHA)
            pygame.draw.polygon(glass, (*color, 84), [(x - box.x, y - box.y) for x, y in points])
            surface.blit(glass, box.topleft)
        pygame.draw.polygon(surface, color, points, 2)

    def _draw_throw_aim(self, surface, game) -> None:
        """Preview the blast radius under the cursor while aiming a throw."""
        player = game.player
        world = game._world_at(game.mouse_pos) or (player.x, player.y)
        camera = game.renderer.camera
        color = (240, 186, 96)
        # The fire pool is a little tighter than the two gas clouds.
        wand, seed = is_wand(game.throw_aim), is_seed(game.throw_aim)
        if seed:
            self._draw_seed_tile(surface, game, world)
        radius = 0.45 if wand or seed else (2.5 if game.throw_aim == "liquid_flame" else 2.8)
        points = []
        for index in range(32):
            angle = math.tau * index / 32
            projected = camera.project((
                world[0] / TILE + math.cos(angle) * radius,
                world[1] / TILE + math.sin(angle) * radius, 0.05))
            if projected is None:
                points = []
                break
            points.append((int(projected[0]), int(projected[1])))
        if len(points) >= 3 and not seed:
            pygame.draw.lines(surface, color, True, points, 2)
        T.text(surface, ("Kattints a célra: a pálca oda sül el · Esc: mégse" if wand
                         else "Zöld mező: itt kinő · sárga: a földön marad · piros: "
                              "nem dobható. Magadra kattintva alád ülteted · Esc: mégse" if seed
                         else "Kattints a célmezőre: az ital a földhöz csapódik · "
                              "Esc: mégse"), (VIEW_W // 2, VIEW_H - 96), 14,
               (246, 214, 150), align="center")

    # ------------------------------------------------------------------
    def _draw_save_slots(self, surface, game, mouse_pos) -> None:
        """Slot picker with a full summary (class, level, zone, portrait)."""
        menu = game.save_slot_menu or {}
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 175))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 400, 70, 800, 566)
        T.panel(surface, panel, (28, 24, 19), T.GOLD, 3)
        T.text(surface, "JÁTÉK MENTÉSE — VÁLASSZ SLOTOT",
               (panel.centerx, panel.y + 16), 24, T.GOLD_BRIGHT, bold=True,
               align="center")
        T.text(surface, f"Mentés helye: {save_dir()}",
               (panel.centerx, panel.y + 48), 11, T.PARCHMENT_DIM, align="center")

        if getattr(game, "player", None) is not None:
            player = game.player
            stats = (f"{player.class_name} · {player.level}. szint · "
                     f"{getattr(game, 'floor', 1)}. szint — "
                     f"{game.level.zone.name if game.level else ''}")
            T.text(surface, stats, (panel.centerx, panel.y + 66), 11, T.GOLD,
                   align="center")

        # The picker fills its slot list when it opens, so a redraw must not
        # decrypt every slot again on each frame.
        slots = menu.get("slots") or list_slots()
        y = panel.y + 88
        for index, meta in enumerate(slots[:3]):
            slot_no = index + 1
            card = pygame.Rect(panel.x + 24, y, panel.width - 48, 108)
            hover = card.collidepoint(mouse_pos)
            filled = meta is not None and meta.valid
            T.panel(surface, card,
                    (46, 38, 27) if hover else (30, 26, 21),
                    T.GOLD_BRIGHT if hover else (T.GOLD_DIM if filled else
                                                 (64, 58, 46)), 2)
            T.text(surface, f"{slot_no}. slot", (card.x + 112, card.y + 8), 15,
                   T.GOLD, bold=True)
            portrait = pygame.Rect(card.x + 12, card.y + 12, 84, 84)
            T.panel(surface, portrait, (16, 14, 12), T.GOLD_DIM, 1, inner=False)
            if filled:
                surface.blit(portrait_or_badge(meta.hero_class, portrait.size,
                                               mode="contain"), portrait.topleft)
            else:
                T.text(surface, "üres", (portrait.centerx, portrait.centery - 6), 12,
                       (108, 100, 86), align="center")
            pygame.draw.rect(surface, T.GOLD_DIM, portrait, 1)
            if not filled:
                T.text(surface, "Üres slot - mentés ide", (card.x + 112, card.y + 38),
                       15, (144, 136, 120))
            else:
                T.text(surface, f"{meta.class_name} · {meta.level}. szint",
                       (card.x + 112, card.y + 32), 17, T.PARCHMENT, bold=True)
                T.text(surface, f"{meta.floor}. szint — {meta.zone_name}",
                       (card.x + 112, card.y + 54), 12, T.PARCHMENT_DIM)
                T.text(surface, f"HP {meta.hp}/{meta.max_hp}",
                       (card.x + 112, card.y + 72), 11, T.PARCHMENT_DIM)
                items = [f"{item_name(key)} x{qty}" for key, qty in
                         sorted(meta.items.items()) if qty][:4]
                upgrades = upgrade_labels(meta.upgrades)
                summary = " · ".join(items)
                if upgrades:
                    summary += ("  |  " if summary else "") + " · ".join(upgrades)
                if summary:
                    T.text(surface, summary[:78], (card.x + 250, card.y + 72), 10,
                           (168, 156, 128), shadow=False)
                saved = (meta.saved_at or "").replace("T", " ")
                T.text(surface, saved, (card.right - 14, card.y + 10), 10,
                       (128, 118, 98), align="right")
            self.save_slot_buttons.append((card, slot_no))
            y += 116

        cancel = pygame.Rect(panel.centerx - 90, panel.bottom - 54, 180, 38)
        self.save_slot_actions.append((cancel, "cancel"))
        hover = cancel.collidepoint(mouse_pos)
        T.panel(surface, cancel, (52, 42, 30) if hover else (34, 29, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Mégse", (cancel.centerx, cancel.y + 7), 15, T.PARCHMENT,
               bold=True, align="center")

        confirm = int(menu.get("confirm", 0) or 0)
        if confirm:
            box = pygame.Rect(LOGICAL_W // 2 - 260, 250, 520, 210)
            T.panel(surface, box, (34, 28, 22), (232, 176, 96), 3)
            T.text(surface, "FELÜLÍRÁS", (box.centerx, box.y + 16), 22,
                   T.GOLD_BRIGHT, bold=True, align="center")
            T.text(surface, f"A(z) {confirm}. slot már foglalt. Felülírod?",
                   (box.centerx, box.y + 56), 15, T.PARCHMENT, align="center")
            T.text(surface, "A régi mentés véglegesen elvész.",
                   (box.centerx, box.y + 80), 12, T.PARCHMENT_DIM, align="center")
            yes = pygame.Rect(box.centerx - 180, box.bottom - 62, 168, 42)
            no = pygame.Rect(box.centerx + 12, box.bottom - 62, 168, 42)
            for rect, action, label in ((yes, "confirm_yes", "Felülírás"),
                                        (no, "confirm_no", "Mégse")):
                hover = rect.collidepoint(mouse_pos)
                T.panel(surface, rect, (60, 46, 28) if hover else (38, 31, 23),
                        T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
                T.text(surface, label, (rect.centerx, rect.y + 8), 15,
                       T.PARCHMENT, bold=True, align="center")
                self.save_slot_actions.append((rect, action))

    # ------------------------------------------------------------------
    def _draw_quit_confirm(self, surface, game, mouse_pos) -> None:
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 180))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 310, 228, 620, 236)
        T.panel(surface, panel, (30, 26, 20), T.GOLD, 3)
        T.text(surface, "KILÉPÉS", (panel.centerx, panel.y + 20), 26, T.GOLD_BRIGHT,
               bold=True, align="center")
        T.text(surface, "Biztosan ki akarsz lépni a játékból?",
               (panel.centerx, panel.y + 60), 14, T.PARCHMENT, align="center")
        T.text(surface, "A nem mentett előrehaladás elveszik.",
               (panel.centerx, panel.y + 80), 12, T.PARCHMENT_DIM, align="center")

        entries = (
            ("quit_cancel", "Mégse", False),
            ("quit_save", "Játék mentése", True),
            ("quit_exit", "Kilépés", False),
        )
        width, gap = 172, 26
        total = len(entries) * width + (len(entries) - 1) * gap
        x = panel.centerx - total // 2
        y = panel.bottom - 76
        for action, label, primary in entries:
            rect = pygame.Rect(x, y, width, 46)
            hover = rect.collidepoint(mouse_pos)
            fill = (78, 58, 30) if primary and hover else (
                (52, 40, 24) if primary else ((54, 43, 30) if hover else (32, 27, 22)))
            T.panel(surface, rect, fill, T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
            T.text(surface, label, (rect.centerx, rect.y + 9), 17,
                   T.GOLD_BRIGHT if hover or primary else T.PARCHMENT, bold=True,
                   align="center")
            self.quit_buttons.append((rect, action))
            x += width + gap
        note = ("A Játék mentése felnyitja a slotválasztót (1-3. slot). "
                "Esc: mégse")
        if game.player is None:
            note = "Főmenü: nincs menthető játék. Esc: mégse"
        T.text(surface, note, (panel.centerx, panel.bottom - 22), 10,
               (128, 118, 98), align="center")

    # ------------------------------------------------------------------
    def _draw_game_menu(self, surface, game, mouse_pos) -> None:
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 170))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 260, 42, 520, 638)
        T.panel(surface, panel, (29, 25, 20), T.GOLD, 3)
        T.text(surface, "JÁTÉKMENÜ", (panel.centerx, panel.y + 12), 27,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, f"{game.player.class_name} · {game.player.level}. szint · "
                        f"{game.floor}. szint — {game.level.zone.name}",
               (panel.centerx, panel.y + 46), 12, T.PARCHMENT_DIM, align="center")
        T.text(surface, "A játék áll, amíg ez a menü nyitva van.",
               (panel.centerx, panel.y + 64), 11, T.PARCHMENT_DIM, align="center")

        camera = game.renderer.camera
        mode_label = CAMERA_NAMES.get(getattr(game, "camera_mode", "follow"), "Követő")
        fullscreen_on = bool(getattr(game, "fullscreen", False))
        entries = (
            ("resume", "Folytatás"),
            ("save_pick", "Mentés — slot választása"),
            ("camera_toggle", f"Kamera mód: {mode_label}"),
            ("fullscreen_toggle", f"Teljes képernyő: {'Be' if fullscreen_on else 'Ki'}"),
            ("keybinds", "Billentyűkiosztás"),
            ("main_menu", "Főmenü"),
            ("quit_game", "Kilépés a játékból"),
        )
        y = panel.y + 84
        for action, label in entries:
            rect = pygame.Rect(panel.x + 46, y, panel.width - 92, 34)
            hover = rect.collidepoint(mouse_pos)
            T.panel(surface, rect, (56, 44, 29) if hover else (36, 30, 23),
                    T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
            T.text(surface, label, (rect.centerx, rect.y + 6), 16,
                   T.GOLD_BRIGHT if hover else T.PARCHMENT, bold=True,
                   align="center", title=True)
            self.game_menu_buttons.append((rect, action))
            y += 40

        volume = int(round(float(getattr(game.audio, "volume", 0.55)) * 100))
        if getattr(game.audio, "muted", False):
            volume_label = "némítva"
        else:
            volume_label = f"{volume}%"
        sfx_volume = int(round(float(getattr(game.audio, "sfx_volume", 0.8)) * 100))
        if getattr(game.audio, "sfx_muted", False):
            sfx_label = "némítva"
        else:
            sfx_label = f"{sfx_volume}%"
        pairs = (
            ("Kamera zoom", "camzoom_out", "camzoom_in", f"{camera.base_distance:.1f}"),
            ("Egérérzékenység", "sens_down", "sens_up",
             f"{getattr(game, 'mouse_sensitivity', 1.0):.1f}×"),
            ("Zene hangereje", "volume_down", "volume_up", volume_label),
            ("Effektek hangereje", "sfx_down", "sfx_up", sfx_label),
        )
        for label, minus, plus, value in pairs:
            row = pygame.Rect(panel.x + 46, y, panel.width - 92, 28)
            # The two step buttons own the two ends of the row; the label sits
            # between them and the value stays on the middle axis, so a long
            # label can never slide under the "−" button or get clipped.  A
            # label wider than its lane shrinks by one point until it fits.
            down = pygame.Rect(row.x, row.y - 2, 30, 26)
            up = pygame.Rect(row.right - 30, row.y - 2, 30, 26)
            label_x = down.right + 8
            lane = row.centerx - 20 - label_x
            size = 12
            while size > 8 and T.text_width(label, size) > lane:
                size -= 1
            T.text(surface, label, (label_x, row.y + 5 + (12 - size) // 2), size,
                   T.PARCHMENT)
            T.text(surface, value, (row.centerx, row.y + 5), 11, T.GOLD,
                   align="center")
            for action, text, rect in ((minus, "−", down), (plus, "+", up)):
                hover = rect.collidepoint(mouse_pos)
                T.panel(surface, rect, (58, 46, 30) if hover else (34, 29, 23),
                        T.GOLD_BRIGHT if hover else T.GOLD_DIM, 1)
                T.text(surface, text, (rect.centerx, rect.y + 2), 15, T.PARCHMENT,
                       bold=True, align="center")
                self.game_menu_buttons.append((rect, action))
            y += 34
        # SFX mute switch: a full-width button below the volume rows.
        sfx_muted = bool(getattr(game.audio, "sfx_muted", False))
        mute_rect = pygame.Rect(panel.x + 46, y, panel.width - 92, 26)
        hover = mute_rect.collidepoint(mouse_pos)
        T.panel(surface, mute_rect, (56, 44, 29) if hover else (36, 30, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        mute_label = "Effektek némítása: BE" if sfx_muted else "Effektek némítása: KI"
        T.text(surface, mute_label, (mute_rect.centerx, mute_rect.y + 4), 13,
               (214, 136, 112) if sfx_muted else (T.GOLD_BRIGHT if hover else T.PARCHMENT),
               bold=True, align="center")
        self.game_menu_buttons.append((mute_rect, "toggle_sfx_mute"))
        y += 32
        # The footer keeps a clear gap above the panel's bottom frame: the
        # text is measured, not guessed, so it never hangs over the edge.
        footer = "Esc: vissza a játékba · minden gomb átállítható"
        foot_size = 11
        while foot_size > 8 and T.text_width(footer, foot_size) > panel.width - 40:
            foot_size -= 1
        foot_y = panel.bottom - 8 - T.get_font(foot_size).get_height()
        T.text(surface, footer, (panel.centerx, foot_y), foot_size, T.PARCHMENT_DIM,
               align="center")

    def _draw_keybinds(self, surface, game, mouse_pos) -> None:
        """In-game key remapping: collapsible sections, scrolling, conflicts."""
        self.keybind_rows = []
        self.keybind_headers = []
        ticks = pygame.time.get_ticks()
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 185))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(220, 48, 840, 624)
        T.panel(surface, panel, (28, 24, 19), T.GOLD, 3)
        T.text(surface, "BILLENTYŰKIOSZTÁS", (panel.centerx, panel.y + 10), 26,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "Kattints a gombra, majd nyomd le az újat · azonnal mentődik",
               (panel.centerx, panel.y + 42), 11, T.PARCHMENT_DIM, align="center")
        feedback = getattr(game, "keybind_feedback", None)
        fb_y = panel.y + 60
        if isinstance(feedback, dict) and ticks < int(feedback.get("until", 0)):
            T.text(surface, str(feedback.get("message", ""))[:110],
                   (panel.centerx, fb_y), 11,
                   (150, 212, 140) if feedback.get("ok", True)
                   else (226, 130, 112), align="center")
        elif getattr(game, "_capture_action", None):
            action = game._capture_action
            T.text(surface, f"Nyomj új gombot ehhez: {ACTION_LABELS.get(action, action)}",
                   (panel.centerx, fb_y), 11, T.GOLD_BRIGHT, align="center")
        else:
            T.text(surface, "Szekció: kattintás · görgő: lista · Esc: vissza",
                   (panel.centerx, fb_y), 11, T.PARCHMENT_DIM, align="center")

        viewport = pygame.Rect(panel.x + 20, panel.y + 82,
                               panel.width - 60, panel.height - 160)
        T.panel(surface, viewport, (20, 18, 15), T.GOLD_DIM, 1, inner=False)
        content_w = viewport.width - 16
        col_w = (content_w - 14) // 2
        total_h = 0
        for section_id, _title, actions in KEY_SECTIONS:
            total_h += 30
            if section_id not in self.keybind_collapsed:
                total_h += ((len(actions) + 1) // 2) * 26 + 8
        self.keybind_scroll_max = max(0.0, float(total_h - viewport.height + 8))
        self.keybind_scroll = max(0.0, min(self.keybind_scroll_max,
                                           self.keybind_scroll))
        old_clip = surface.get_clip()
        surface.set_clip(viewport)
        y = viewport.y + 4 - int(self.keybind_scroll)
        for section_id, title, actions in KEY_SECTIONS:
            header = pygame.Rect(viewport.x + 2, y, content_w, 26)
            collapsed = section_id in self.keybind_collapsed
            h_hover = header.collidepoint(mouse_pos)
            if header.bottom >= viewport.y and header.y <= viewport.bottom:
                T.panel(surface, header, (42, 35, 27) if h_hover else (30, 26, 21),
                        T.GOLD_BRIGHT if h_hover else T.GOLD_DIM, 1, inner=False)
                arrow = "+" if collapsed else "−"
                T.text(surface, arrow, (header.x + 8, header.y + 4), 13,
                       T.GOLD_BRIGHT, bold=True, shadow=False)
                T.text(surface, f"{title}  ({len(actions)})",
                       (header.x + 26, header.y + 6), 12, T.GOLD, bold=True,
                       shadow=False)
                if viewport.contains(header):
                    self.keybind_headers.append((header, section_id))
            y += 30
            if collapsed:
                continue
            for index, action in enumerate(actions):
                col = index % 2
                row = index // 2
                rect = pygame.Rect(viewport.x + 4 + col * (col_w + 14),
                                   y + row * 26, col_w, 23)
                if rect.bottom < viewport.y or rect.y > viewport.bottom:
                    continue
                key_rect = pygame.Rect(rect.right - 142, rect.y, 138, 22)
                label_rect = pygame.Rect(rect.x + 4, rect.y, rect.width - 154, 23)
                active = getattr(game, "_capture_action", None) == action
                hover = key_rect.collidepoint(mouse_pos)
                T.panel(surface, key_rect,
                        (64, 52, 30) if active else
                        ((46, 38, 28) if hover else (24, 21, 17)),
                        T.GOLD_BRIGHT if active or hover else T.GOLD_DIM, 1,
                        inner=False)
                label = ACTION_LABELS.get(action, action)
                size = 11
                while size > 9 and T.text_width(label, size) > label_rect.width:
                    size -= 1
                T.text(surface, label, (label_rect.x, label_rect.y + 4), size,
                       T.PARCHMENT, shadow=False)
                value = "Nyomj gombot…" if active else key_name(game.keybinds.key(action))
                T.text(surface, value, (key_rect.centerx, key_rect.y + 4), 10,
                       T.GOLD_BRIGHT if active else T.PARCHMENT, align="center",
                       shadow=False)
                if viewport.contains(key_rect):
                    self.keybind_rows.append((key_rect, action))
            y += ((len(actions) + 1) // 2) * 26 + 8
        surface.set_clip(old_clip)
        track = pygame.Rect(viewport.right + 6, viewport.y, 12, viewport.height)
        T.draw_scrollbar(surface, track, int(self.keybind_scroll),
                         int(total_h + 8), viewport.height)
        close = pygame.Rect(panel.centerx - 90, panel.bottom - 46, 180, 34)
        self.keybind_close_rect = close
        hover = close.collidepoint(mouse_pos)
        T.panel(surface, close, (52, 42, 30) if hover else (34, 29, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Vissza", (close.centerx, close.y + 6), 14, T.PARCHMENT,
               bold=True, align="center")
        controls = ([rect for rect, _action in self.keybind_rows]
                    + [rect for rect, _sid in self.keybind_headers] + [close])
        self.last_keybind_layout = T.validate_layout(
            controls, pygame.Rect(0, 0, LOGICAL_W, LOGICAL_H))

    def _draw_combo_bar(self, surface, game, mouse_pos) -> None:
        """Gladiator combo counter (..X), 7.5 s timer and the 1-7 combo bar."""
        player = game.player
        stacks = int(player.combo_stacks)
        timer = max(0.0, float(player.combo_timer))
        unlocked = unlocked_combos(stacks)
        width, height = 560, 38
        bar = pygame.Rect(VIEW_W // 2 - width // 2, VIEW_H - 140, width, height)
        T.panel(surface, bar, (24, 20, 17), T.GOLD_DIM, 2)
        T.text(surface, f"..{stacks}", (bar.x + 12, bar.y + 6), 18,
               T.GOLD_BRIGHT, bold=True)
        T.text(surface, f"{timer:.1f} mp", (bar.x + 62, bar.y + 9), 11,
               T.PARCHMENT if stacks else T.PARCHMENT_DIM)
        if stacks:
            # Remaining time bar; empties exactly at the 7.5 s deadline.
            T.hp_bar(surface, (bar.x + 12, bar.y + 29, 82, 4),
                     min(1.0, timer / COMBO_TIMEOUT), T.GOLD_BRIGHT,
                     back=(40, 34, 28))
        x = bar.x + 108
        slot_w, gap = 61, 3
        for index, (key, name, description, color) in enumerate(COMBO_DEFS):
            rect = pygame.Rect(x + index * (slot_w + gap), bar.y + 5, slot_w, 28)
            ready = index < unlocked
            hover = rect.collidepoint(mouse_pos)
            fill = (58, 44, 28) if ready and hover else (
                (44, 34, 24) if ready else (26, 22, 19))
            border = (T.GOLD_BRIGHT if hover and ready else
                      (color if ready else (70, 62, 50)))
            T.panel(surface, rect, fill, border, 1, inner=False)
            T.text(surface, str(index + 1), (rect.x + 4, rect.y + 1), 11,
                   T.GOLD_BRIGHT if ready else (110, 100, 84), bold=True)
            T.text(surface, name[:7], (rect.centerx, rect.y + 9), 9,
                   T.PARCHMENT if ready else (104, 96, 82), align="center")
            if ready:
                pygame.draw.circle(surface, color, (rect.right - 5, rect.y + 5), 2)
            self.combo_rects.append((rect, index))
            if hover:
                need = 3 * (index + 1)
                title = f"{index + 1} — {name}"
                text = description
                if not ready:
                    text = f"Még {max(0, need - stacks)} találat (..{need}). " + text
                self._tooltip(surface, mouse_pos, title, text, ready)
        T.text(surface, "Kombó: 1-7", (bar.right - 8, bar.y - 14), 10,
               T.PARCHMENT_DIM, align="right")

    def _draw_proficiency_menu(self, surface, game, mouse_pos) -> None:
        """Kensai weapon proficiency popup with small yellow dots."""
        player = game.player
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(LOGICAL_W // 2 - 330, 88, 660, 548)
        T.panel(surface, panel, (28, 24, 20), T.GOLD, 3)
        T.text(surface, "Fegyver-járatosság", (panel.centerx, panel.y + 14), 24,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "Kattints kategóriára: +1 pont (max 5)",
               (panel.centerx, panel.y + 46), 12, T.PARCHMENT_DIM, align="center")
        points = int(getattr(player, "proficiency_points", 0))
        T.text(surface, f"Elosztható pont: {points}", (panel.centerx, panel.y + 66),
               14, T.GOLD if points else T.PARCHMENT_DIM, bold=True, align="center")
        yellow = (248, 214, 92)
        y = panel.y + 96
        for category, name in PROFICIENCY_CATEGORIES:
            level = int(player.weapon_proficiency.get(category, 0))
            rect = pygame.Rect(panel.x + 26, y, panel.width - 52, 44)
            hover = rect.collidepoint(mouse_pos) and points > 0 and level < PROFICIENCY_MAX
            T.panel(surface, rect, (48, 38, 26) if hover else (32, 28, 22),
                    T.GOLD_BRIGHT if hover else T.GOLD_DIM, 1, inner=False)
            T.text(surface, name, (rect.x + 10, rect.y + 5), 14,
                   T.PARCHMENT if level or points else T.PARCHMENT_DIM)
            T.text(surface, PROFICIENCY_HINTS[category], (rect.x + 10, rect.y + 27), 10, T.PARCHMENT_DIM)
            # Five small yellow dots: filled = invested point.
            dots_x = rect.right - 236
            for dot in range(PROFICIENCY_MAX):
                centre = (dots_x + dot * 18, rect.y + 14)
                if dot < level:
                    pygame.draw.circle(surface, yellow, centre, 5)
                    pygame.draw.circle(surface, (255, 244, 180), (centre[0] - 1, centre[1] - 1), 1)
                else:
                    pygame.draw.circle(surface, (82, 72, 56), centre, 5, 1)
            rank = proficiency_rank(level)
            T.text(surface, rank, (rect.right - 10, rect.y + 6), 12,
                   yellow if level else (120, 108, 88), align="right")
            self.proficiency_rows.append((rect, category))
            y += 48
        close = pygame.Rect(panel.centerx - 96, panel.bottom - 44, 192, 34)
        self.proficiency_close_rect = close
        can_close = points <= 0
        hover = close.collidepoint(mouse_pos) and can_close
        T.panel(surface, close, (52, 42, 30) if hover else
                ((40, 34, 26) if can_close else (28, 24, 20)),
                T.GOLD_BRIGHT if hover else (T.GOLD_DIM if can_close else (64, 58, 46)), 2)
        T.text(surface, "Elosztás kész", (close.centerx, close.y + 8), 14,
               T.PARCHMENT if can_close else (110, 102, 88), bold=True, align="center")

    def _draw_toast(self, surface, game) -> None:
        font = T.get_font(14, True)
        text = game.toast_text
        width = min(760, T.text_width(text, 14, True) + 40)
        # The green sale/purchase toast must never cover the merchant's rows:
        # while the counter is open it moves to the bottom edge instead.
        toast_y = LOGICAL_H - 42 if getattr(game, "shop_open", False) else 194
        if game.show_inventory or game.show_menu or game.show_help:
            toast_y = 8                 # above the window, not over its items
        rect = pygame.Rect(LOGICAL_W // 2 - width // 2, toast_y, width, 30)
        T.panel(surface, rect, (24, 30, 22), T.GOLD, 1, inner=False)
        T.text(surface, text[:110], (rect.centerx, rect.y + 6), 14,
               (206, 226, 190), bold=True, align="center")

    # ------------------------------------------------------------------
    def _draw_help(self, surface) -> None:
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 160))
        surface.blit(dim, (0, 0))
        panel = pygame.Rect(230, 80, 820, 560)
        T.panel(surface, panel, (28, 24, 20), T.GOLD, 3)
        T.text(surface, "Súgó — Shattered Baldurs' Dungeon", (panel.centerx, panel.y + 14), 24,
               T.GOLD_BRIGHT, bold=True, align="center")
        T.text(surface, "F1: bezárás", (panel.right - 18, panel.y + 20), 12, T.PARCHMENT_DIM,
               align="right")

        left_lines = [
            ("Irányítás", T.GOLD),
            ("WASD / nyilak — folyamatos mozgás", T.PARCHMENT),
            ("Bal egér — támadás a célpontra", T.PARCHMENT),
            ("1 — támadás az egérrel jelölt helyre", T.PARCHMENT),
            ("1-6 rövid nyomás — a gyorshely használata", T.PARCHMENT),
            ("1-6 2,5 mp nyomvatartás — gyorshely cseréje", T.PARCHMENT),
            ("7 — ellenméreg ital", T.PARCHMENT),
            ("G / jobb klikk a hátizsákban — tárgy eldobása", T.PARCHMENT),
            ("F — eldobott tárgy felvétele (csak ez veszi fel)", T.PARCHMENT),
            ("Minimap: ▼ lejárat · ▲ feljárat", T.PARCHMENT),
            ("Minimap kattintás: séta a járható pontra", T.PARCHMENT),
            ("Space — aktív szünet", T.PARCHMENT),
            ("Szünetben a parancsok sorba állnak", T.PARCHMENT_DIM),
            ("Ctrl — ajtó nyitása, csukása · láda · ghoul-tetem", T.PARCHMENT),
            ("I — hátizsák · K — képességfa · L — naplószűrő", T.PARCHMENT),
            ("R — keresés (rejtett ajtók, csapdák) · J — almanach", T.PARCHMENT),
            ("B vagy Ctrl+Q — ajtó bereteszelése / kinyitása", T.PARCHMENT),
            ("Görgő — zoom, egészen a hős szeméig (Ctrl+görgő: napló)", T.PARCHMENT),
            ("Home — fókusz/alap · Középső duplaklikk — alap", T.PARCHMENT),
            ("Jobb gomb nyomva húzás — kamera a hős körül, fel-le is", T.PARCHMENT),
            ("V — követő, belső vagy szabad nézet", T.PARCHMENT),
            ("Q / E nyomva tartva — a nézet balra / jobbra fordul", T.PARCHMENT),
            ("Esc — játékmenü (mentés, főmenü)", T.PARCHMENT),
            ("Bal/jobb kattintás — mozgás, zöld kereszt", T.PARCHMENT),
            ("Kattints tárgyra/ládára/csontra — odamegy", T.PARCHMENT),
            ("PageUp/PageDown — zoom", T.PARCHMENT),
            ("HUD Mentés gomb — mentési slot választása", T.PARCHMENT),
        ]
        right_lines = [
            ("Szabályok", T.GOLD),
            ("Az erősebb karakter nagyobbat sebez és", T.PARCHMENT),
            ("könnyebben talál; az ügyesség a védelemben segít.", T.PARCHMENT_DIM),
            ("Alacsonyabb AC = jobb védelem.", T.PARCHMENT),
            ("A fejlesztett fegyver és páncél külön tárgy:", T.PARCHMENT),
            ("drágább a boltban, és külön sorban jelenik meg.", T.PARCHMENT_DIM),
            ("Minden mentődobás kiírja, mi ellen szólt,", T.PARCHMENT),
            ("és hogy sikerült-e vagy sem.", T.PARCHMENT_DIM),
            ("Átkozott tárgy felvéve a hátizsákba kerül;", T.PARCHMENT),
            ("a sújtás és a levételi tilalom felszereléskor lép be.", T.PARCHMENT_DIM),
            ("", T.PARCHMENT),
            ("Veszélyek", T.GOLD),
            ("A víz lemossa a Goo maró nyálkáját", T.PARCHMENT),
            ("A lézer és a lövedék oszlop mögé rejtve", T.PARCHMENT),
            ("elkerülhető, a körökből ki kell lépni.", T.PARCHMENT),
            ("A ghoul egyszer kel fel: a második", T.PARCHMENT),
            ("halál végleges, többé nem támad fel.", T.PARCHMENT),
            ("5-5-5 perc: jóllakott / éhes / éhező.", T.PARCHMENT),
            ("Jóllakott: +1 HP / 10-15 mp; éhes: / 30-45 mp.", T.PARCHMENT),
            ("Éhező: -1 HP / 15-20 mp - egyél, mielőtt kifogysz.", T.PARCHMENT),
            ("DM-300-nál csak az aktív pilon sebezhető.", T.PARCHMENT),
            ("Az Ankh halálkor 2 tárggyal éleszt fel; 20/20", T.PARCHMENT),
            ("Harmatfoliával megáldva a szint érintetlen marad.", T.PARCHMENT),
            ("", T.PARCHMENT),
            ("Debug (F2)", T.GOLD),
            ("F3 — gyógyítás · F4 — +500 XP", T.PARCHMENT),
            ("F5 — 1. szint · F6 — 5. szint", T.PARCHMENT),
            ("F7 — 10. · F8 — 15. · F9 — 20.", T.PARCHMENT),
            ("F10 — 26. szint (Yog-Dzewa)", T.PARCHMENT),
            ("F11 — THAC0 / Attack Bonus mód", T.PARCHMENT),
            ("F12 — teszt-felszerelés és italok", T.PARCHMENT),
        ]
        for column, lines in enumerate((left_lines, right_lines)):
            x = panel.x + 30 + column * 400
            y = panel.y + 62
            for message, color in lines:
                if message:
                    T.text(surface, message, (x, y), 11, color)
                y += 16

    # ------------------------------------------------------------------
    def _draw_debug(self, surface, game) -> None:
        engine = game.engine
        level = game.level
        lines = [
            f"DEBUG  FPS {game.fps:.0f}  seed {game.seed}",
            f"floor {level.floor}  zone {level.zone.key}  pos {game.player.x/32:.1f},{game.player.y/32:.1f}",
            f"entities {len(level.entities)}  projectiles {len(engine.projectiles)}  "
            f"telegraphs {len(engine.circles)}/{len(engine.beams)}",
            f"hazards {len(level.hazards)}  corpses {len(level.corpses)}  traps {len(level.traps)}",
            f"rules: {engine.rules['attack_mode']}  crit x{engine.rules['crit_multiplier']}  "
            f"AC {game.player.ac_eff}  THAC0 {game.player.thac0}",
            f"kills {engine.kills}  dealt {engine.damage_dealt}  taken {engine.damage_taken}",
        ]
        rect = pygame.Rect(16, VIEW_H - 128, 460, 116)
        T.panel(surface, rect, (0, 0, 0), (120, 160, 120), 1, alpha=170)
        y = rect.y + 8
        for line in lines:
            T.text(surface, line, (rect.x + 10, y), 11, (180, 230, 180), shadow=False)
            y += 16

    # ------------------------------------------------------------------
    def _draw_popup(self, surface, game, mouse_pos) -> None:
        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 165))
        surface.blit(dim, (0, 0))
        font = T.get_font(14)
        wide = max(560, 178 * len(game.popup.get("buttons") or ()) + 40)
        lines = [line for part in game.popup["text"].split("\n")
                 for line in T.wrap_text(part, font, wide - 60)]
        height = max(230, 146 + 20 * len(lines))
        panel = pygame.Rect(LOGICAL_W // 2 - wide // 2, 351 - height // 2, wide, height)
        T.panel(surface, panel, (30, 26, 20), T.GOLD, 3)
        T.text(surface, game.popup["title"], (panel.centerx, panel.y + 22), 24,
               T.GOLD_BRIGHT, bold=True, align="center")
        y = panel.y + 72
        for line in lines:
            T.text(surface, line, (panel.centerx, y), 14, T.PARCHMENT, align="center")
            y += 20
        buttons = game.popup.get("buttons") or []
        if buttons:
            # Two-answer modal (Igen / Mégse): both are real, clickable buttons.
            width, gap = 150, 28
            total = len(buttons) * width + (len(buttons) - 1) * gap
            bx = panel.centerx - total // 2
            by = panel.bottom - 58
            for index, (action, label) in enumerate(buttons):
                rect = pygame.Rect(bx, by, width, 38)
                hover = rect.collidepoint(mouse_pos)
                primary = index == 0
                fill = ((72, 56, 30) if hover else (48, 38, 24)) if primary else \
                       ((54, 43, 30) if hover else (34, 29, 23))
                T.panel(surface, rect, fill, T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
                T.text(surface, label, (rect.centerx, rect.y + 7), 16,
                       T.GOLD_BRIGHT if hover or primary else T.PARCHMENT,
                       bold=True, align="center")
                self.popup_buttons.append((rect, action))
                bx += width + gap
            return
        rect = pygame.Rect(panel.centerx - 80, panel.bottom - 58, 160, 38)
        hover = rect.collidepoint(mouse_pos)
        T.panel(surface, rect, (56, 44, 29) if hover else (38, 31, 23),
                T.GOLD_BRIGHT if hover else T.GOLD_DIM, 2)
        T.text(surface, "Rendben", (rect.centerx, rect.y + 7), 15, T.PARCHMENT,
               bold=True, align="center")

    def draw_crowned(self, surface, game, mouse_pos, shown: float) -> None:
        """The end screen over the feast, once the amulet has reached the king."""
        self.end_screen_buttons = []
        self._draw_end_screen(surface, game, victory=True, mouse_pos=mouse_pos, shown=shown)

    def _draw_end_screen(self, surface, game, victory: bool, escaped: bool = False,
                         mouse_pos=(0, 0), shown: float = 99.0) -> None:
        """``shown`` seconds after the end: dark, title, words, then the buttons."""
        def ease(start: float, seconds: float) -> float:
            part = min(1.0, max(0.0, (shown - start) / seconds))
            return part * part * (3.0 - 2.0 * part)

        dim = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
        depth = 120 if game.state == "crowned" else 190     # the feast stays in sight
        dim.fill((0, 0, 0, int(depth * ease(0.0, 0.9))))
        surface.blit(dim, (0, 0))
        if shown < 2.0:
            # The same screen, drawn once and brought in piece by piece.
            sheet = pygame.Surface((LOGICAL_W, LOGICAL_H), pygame.SRCALPHA)
            self._end_words(sheet, game, victory, escaped)
            title = sheet.subsurface((0, 222, LOGICAL_W, 66))
            grown = ease(0.25, 0.55)
            if grown > 0.0:
                size = 1.0 + 0.9 * (1.0 - grown)
                big = pygame.transform.smoothscale(
                    title, (int(LOGICAL_W * size), int(66 * size)))
                big.set_alpha(int(255 * grown))
                surface.blit(big, big.get_rect(center=(LOGICAL_W // 2, 255)))
            for top, height, start in ((288, 30, 0.75), (320, 30, 0.95)):
                part = ease(start, 0.35)
                line = sheet.subsurface((0, top, LOGICAL_W, height))
                line.set_alpha(int(255 * part))
                surface.blit(line, (0, top + int(10 * (1.0 - part))))
        else:
            self._end_words(surface, game, victory, escaped)
        for index, (rect, action, label) in enumerate(self._end_buttons()):
            part = ease(1.15 + 0.15 * index, 0.40)
            if part <= 0.0:
                continue
            ready = part >= 1.0
            hover = ready and rect.collidepoint(mouse_pos)
            card = pygame.Surface(rect.size, pygame.SRCALPHA) if not ready else surface
            box = pygame.Rect((0, 0), rect.size) if not ready else rect
            T.panel(card, box, (72, 56, 30) if hover else (44, 36, 24),
                    T.GOLD_BRIGHT if hover else T.GOLD, 2)
            T.text(card, label, (box.centerx, box.y + 8), 19,
                   T.GOLD_BRIGHT if hover else T.PARCHMENT, bold=True,
                   align="center")
            if ready:
                self.end_screen_buttons.append((rect, action))
            else:
                card.set_alpha(int(255 * part))
                surface.blit(card, (rect.x, rect.y + int(46 * (1.0 - part))))
        if ease(1.7, 0.2) > 0.0:
            T.text(surface, "R — új játék · Esc — kilépés", (LOGICAL_W // 2, 446), 12,
                   T.PARCHMENT_DIM, align="center")

    @staticmethod
    def _end_words(surface, game, victory: bool, escaped: bool) -> None:
        color = T.GOLD_BRIGHT if victory else (200, 70, 60)
        title = "MEGMENKÜLTÉL" if escaped else ("GYŐZELEM" if victory else "MEGHALTÁL")
        T.text(surface, title, (LOGICAL_W // 2, 230), 48, color, bold=True, align="center")
        if game.state == "crowned":
            subtitle = "Yendor Amulettje a királyé, a mélység örökre elcsendesült."
        elif escaped:
            subtitle = "A felfelé vezető kapu kinyílt. Elhagytad a mélységet."
        elif victory:
            subtitle = "Yendor Amulettje a tiéd. Itt véget ér a történeted."
        else:
            subtitle = "A vándor teste a mélyben maradt."
        T.text(surface, subtitle, (LOGICAL_W // 2, 292), 17, T.PARCHMENT, align="center")
        stats = (f"{game.player.level}. szint · {game.player.xp} XP · {game.engine.kills} ölés · "
                 f"{game.player.gold} arany · {game.elapsed:.0f} mp")
        T.text(surface, stats, (LOGICAL_W // 2, 326), 14, T.PARCHMENT_DIM, align="center")

    @staticmethod
    def _end_buttons() -> list[tuple[pygame.Rect, str, str]]:
        # Two real buttons on one centred row: a fresh run, or leave the
        # dungeon for the main menu.  The row is laid out from the logical
        # canvas centre, so no window size can make the two overlap.
        buttons = (("new_game", "Új játék"), ("exit", "Kilépés"))
        width, gap = 176, 26
        x = LOGICAL_W // 2 - (len(buttons) * width + (len(buttons) - 1) * gap) // 2
        return [(pygame.Rect(x + index * (width + gap), 386, width, 44), action, label)
                for index, (action, label) in enumerate(buttons)]
