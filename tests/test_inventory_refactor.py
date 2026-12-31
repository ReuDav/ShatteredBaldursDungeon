"""Tests for the refactored inventory: hero stage, seven slots, drag & drop."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from game.config import LOGICAL_H, LOGICAL_W
from game.data.items import WEAPONS
from game.game import Game
from game.render3d.preview import draw_character_preview
from game.ui.inventory_panel import (
    EQUIP_SLOT_DEFS,
    LEGAL_SLOT_BORDER,
    SLOT_DISPLAY_NAMES,
    equipment_slot_kind,
    slot_allows_item,
)


def _draw_hud(game, mouse=(0, 0)):
    surface = pygame.Surface((LOGICAL_W, LOGICAL_H))
    game.hud.draw(surface, game, mouse)
    return surface


def _slot(game, name):
    for rect, slot in game.hud.inventory_equip_slots:
        if slot == name:
            return rect
    raise AssertionError(f"missing slot {name}")


def _row(game, key):
    for rect, kind, row_key, _name in game.hud.inventory_rows:
        if row_key == key:
            return rect, kind
    raise AssertionError(f"missing row for {key}")


def _drag_from_grid_to(game, key, slot_name):
    row_rect, _kind = _row(game, key)
    slot_rect = _slot(game, slot_name)
    game._inventory_pointer_down(row_rect.center, 1)
    game._inventory_pointer_move((row_rect.centerx + 14, row_rect.centery))
    game._inventory_pointer_up(slot_rect.center, 1)


class TestInventoryRefactor(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=21)
        self.addCleanup(self.game.audio.shutdown)
        self.game.start_new_game("harcos", seed=21)
        self.game.level.entities = [self.game.player]
        self.game.player.inventory = {"cloth": 1,
                                      "worn_shortsword": 1}
        self.game.player.weapons = ["worn_shortsword"]
        self.game.player.weapon_key = "worn_shortsword"
        self.game.player.armor_key = "cloth"
        self.game.player.shield_key = None
        self.game.player.helm_key = None
        self.game.show_inventory = True
        self.game.draw()

    def test_left_panel_has_seven_slots_and_model_stage(self):
        hud = self.game.hud
        slots = {slot for _rect, slot in hud.inventory_equip_slots}
        self.assertEqual(slots, {slot for slot, _label in EQUIP_SLOT_DEFS})
        self.assertEqual(len(hud.inventory_equip_slots), 7)
        self.assertGreater(hud.inventory_model_rect.width, 100)
        self.assertGreater(hud.inventory_model_rect.height, 100)
        for rect, _kind, _key, _name in hud.inventory_rows:
            self.assertGreaterEqual(rect.x, hud.inventory_panel.centerx)
        self.assertEqual(SLOT_DISPLAY_NAMES["shield"], "Pajzs / bal kéz")

    def test_hero_stage_drag_rotates_the_model(self):
        hud = self.game.hud
        stage = hud.inventory_model_rect
        before = hud.inventory_yaw
        self.assertTrue(self.game._inventory_pointer_down(stage.center, 1))
        self.assertEqual(self.game._inv_ptr["mode"], "rotate")
        self.game._inventory_pointer_move((stage.centerx + 36, stage.centery))
        self.assertNotAlmostEqual(hud.inventory_yaw, before)
        self.game._inventory_pointer_up((stage.centerx + 36, stage.centery), 1)
        self.assertIsNone(self.game._inv_ptr)
        # Spin by 180 degrees and confirm the showcase itself changes.
        a = pygame.Surface((220, 150), pygame.SRCALPHA)
        b = pygame.Surface((220, 150), pygame.SRCALPHA)
        draw_character_preview(a, a.get_rect(), self.game.player, 0.0)
        draw_character_preview(b, b.get_rect(), self.game.player, 3.14)
        self.assertNotEqual(pygame.image.tostring(a, "RGBA"),
                            pygame.image.tostring(b, "RGBA"))

    def test_drag_weapon_to_weapon_slot_equips_and_updates_model(self):
        player = self.game.player
        player.add_item("glaive", 1)
        self.game.draw()
        before = pygame.Surface((220, 150), pygame.SRCALPHA)
        draw_character_preview(before, before.get_rect(), player, 0.4)
        _drag_from_grid_to(self.game, "glaive", "weapon")
        self.assertEqual(player.weapon_key, "glaive")
        after = pygame.Surface((220, 150), pygame.SRCALPHA)
        draw_character_preview(after, after.get_rect(), player, 0.4)
        self.assertNotEqual(pygame.image.tostring(before, "RGBA"),
                            pygame.image.tostring(after, "RGBA"))

    def test_legal_target_glows_pale_lemon_and_wrong_slot_refuses_drop(self):
        player = self.game.player
        player.add_item("plate", 1)
        self.game.draw()
        row_rect, _kind = _row(self.game, "plate")
        self.game._inventory_pointer_down(row_rect.center, 1)
        self.game._inventory_pointer_move((row_rect.centerx + 14,
                                           row_rect.centery))
        self.assertEqual(self.game._inv_ptr["mode"], "item")
        surface = _draw_hud(self.game)
        hud = self.game.hud
        self.assertEqual(hud.inventory_legal_slots, ["armor"])
        self.assertTrue(slot_allows_item(player, "armor", "armor", "plate"))
        self.assertEqual(equipment_slot_kind("plate"), "armor")
        armor_rect = _slot(self.game, "armor")
        pixel = surface.get_at((armor_rect.centerx, armor_rect.y + 1))
        self.assertGreaterEqual(pixel[0], 235)
        self.assertGreaterEqual(pixel[1], 230)
        self.assertGreater(pixel[2], 120)
        self.assertEqual(tuple(LEGAL_SLOT_BORDER), (255, 250, 184))
        weapon_rect = _slot(self.game, "weapon")
        self.game._inventory_pointer_up(weapon_rect.center, 1)
        self.assertNotEqual(player.armor_key, "plate")
        self.assertIsNone(self.game._inv_ptr)
        # Same drag onto the correct slot equips it at once.
        self.game.draw()
        _drag_from_grid_to(self.game, "plate", "armor")
        self.assertEqual(player.armor_key, "plate")

    def test_two_handed_weapon_paints_red_x_over_shield_slot(self):
        player = self.game.player
        player.add_item("greatsword", 1)
        self.game.draw()
        _drag_from_grid_to(self.game, "greatsword", "weapon")
        self.assertEqual(player.weapon_key, "greatsword")
        self.assertTrue(player.two_handed)
        self.game.draw()
        self.assertIn("shield", self.game.hud.inventory_x_slots)
        self.assertNotIn("weapon", self.game.hud.inventory_x_slots)
        # A one-handed weapon clears the red X again.
        player.equip("worn_shortsword")
        self.game.draw()
        self.assertNotIn("shield", self.game.hud.inventory_x_slots)

    def test_drag_helmet_from_slot_back_to_grid_unequips(self):
        player = self.game.player
        player.add_item("horned_helmet", 1)
        self.game.draw()
        _drag_from_grid_to(self.game, "horned_helmet", "helm")
        self.assertEqual(player.helm_key, "horned_helmet")
        self.game.draw()
        helm_rect = _slot(self.game, "helm")
        grid_rect = self.game.hud.inventory_grid_rect
        self.game._inventory_pointer_down(helm_rect.center, 1)
        self.game._inventory_pointer_move((helm_rect.centerx + 40,
                                           helm_rect.centery))
        self.game._inventory_pointer_up(grid_rect.center, 1)
        self.assertIsNone(player.helm_key)

    def _kinds(self):
        self.game.draw()
        return {kind for _rect, kind, _key, _name in self.game.hud.inventory_rows}

    def test_category_tabs_filter_the_backpack(self):
        self.game.player.add_item("plate", 1)
        self.game.player.add_item("dagger", 1)
        self.game.player.add_item("heal_potion", 1)
        self.game.draw()
        tabs = {category: rect for rect, category in self.game.hud.bag_grid.tabs}
        self.game._on_click(tabs["weapon"].center, 1)
        self.assertEqual(self._kinds(), {"weapon"})
        self.game._on_click(tabs["armor"].center, 1)
        self.assertTrue(self._kinds() <= {"armor", "helm", "shield"})
        self.game._on_click(tabs["potion"].center, 1)
        self.assertEqual(self._kinds(), {"consumable"})

    def test_scrolled_item_can_still_be_dragged_onto_its_slot(self):
        for key in list(WEAPONS)[:40]:
            self.game.player.add_item(key, 1)
        self.game.player.add_item("plate", 1)
        self.game.draw()
        self.game.hud.bag_grid.scroll_to(True)
        for _ in range(30):
            self.game.draw()
        row_rect, _kind = _row(self.game, "plate")
        self.game._inventory_pointer_down(row_rect.center, 1)
        self.game._inventory_pointer_move((row_rect.centerx - 60, row_rect.centery))
        self.game._inventory_pointer_up(_slot(self.game, "armor").center, 1)
        self.assertEqual(self.game.player.armor_key, "plate")

    def test_closing_inventory_clears_any_pointer_drag(self):
        self.game.player.add_item("plate", 1)
        self.game.draw()
        row_rect, _kind = _row(self.game, "plate")
        self.game._inventory_pointer_down(row_rect.center, 1)
        self.assertIsNotNone(self.game._inv_ptr)
        self.game._on_key(pygame.K_ESCAPE)
        self.assertFalse(self.game.show_inventory)
        self.assertIsNone(self.game._inv_ptr)


class TestShopRequirements(unittest.TestCase):
    def test_shopkeeper_always_faces_the_shop_door(self):
        import math
        from game.config import TILE
        from game.core.dungeon_generator import DungeonGenerator
        for seed in (21, 99):
            generator = DungeonGenerator(seed=seed)
            for floor in (6, 11, 16, 21):
                level = generator.generate(floor)
                shop = level.shop
                self.assertIsNotNone(shop)
                door = shop.get("door") or getattr(level, "shop_door", None)
                self.assertIsNotNone(door)
                kx, ky = shop["keeper"]
                dx = (door[0] + 0.5) * TILE - kx
                dy = (door[1] + 0.5) * TILE - ky
                length = math.hypot(dx, dy)
                self.assertGreater(length, 1.0)
                fx, fy = shop["keeper_facing"]
                self.assertAlmostEqual(math.hypot(fx, fy), 1.0, places=3)
                dot = (fx * dx + fy * dy) / length
                self.assertGreater(dot, 0.99)

    def test_clicking_the_keeper_opens_the_shop_immediately(self):
        from game.config import TILE
        game = Game(seed=4242)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(6, intro=False)
        self.assertFalse(game.shop_open)
        shop = game.level.shop
        kx, ky = shop["keeper"]
        # From outside, through the wall, the keeper cannot be reached.
        game.renderer.camera.snap_to_target(kx / TILE, ky / TILE)
        projected = game.renderer.camera.project((kx / TILE, ky / TILE, 0.55))
        self.assertFalse(game._shop_keeper_at(
            game._ui_mouse((projected[0], projected[1]))))
        fx, fy = shop["keeper_facing"]
        game.player.x, game.player.y = game.level.snap_to_floor(
            kx + fx * 2 * TILE, ky + fy * 2 * TILE, game.player.radius)
        game.level.update_fov(game.player.x, game.player.y, force=True)
        camera = game.renderer.camera
        camera.snap_to_target(kx / TILE, ky / TILE)
        projected = camera.project((kx / TILE, ky / TILE, 0.55))
        self.assertIsNotNone(projected)
        ui_pos = game._ui_mouse((projected[0], projected[1]))
        self.assertTrue(game._shop_keeper_at(ui_pos))
        game._on_click(ui_pos, 1)
        self.assertTrue(game.shop_open)
        self.assertTrue(game.paused)


if __name__ == "__main__":
    unittest.main()
