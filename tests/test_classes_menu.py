"""Tests for hero classes and the start menu flow."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.core.player import Player  # noqa: E402
from game.data.classes import CLASS_ORDER, HERO_CLASSES, SUBCLASSES  # noqa: E402
from game.game import Game  # noqa: E402


class TestHeroClasses(unittest.TestCase):
    def test_four_distinct_classes_with_gear(self):
        self.assertEqual(len(CLASS_ORDER), 4)
        self.assertEqual(set(CLASS_ORDER), set(HERO_CLASSES))
        hp = {HERO_CLASSES[key].max_hp for key in CLASS_ORDER}
        self.assertEqual(len(hp), 4)
        for key in CLASS_ORDER:
            cls = HERO_CLASSES[key]
            self.assertEqual(set(cls.stats), {"STR", "DEX", "CON", "INT", "WIS", "CHA"})
            self.assertTrue(cls.weapon)
            self.assertTrue(cls.armor)
            self.assertTrue(cls.weapons)

    def test_player_applies_class(self):
        mage = Player(0, 0, "varazslo")
        fighter = Player(0, 0, "harcos")
        self.assertEqual(mage.class_name, "Varázsló")
        self.assertEqual(mage.max_hp, HERO_CLASSES["varazslo"].max_hp)
        self.assertEqual(mage.weapon_key, "wand")
        self.assertEqual(mage.sprite, "player_varazslo")
        self.assertLess(mage.max_hp, fighter.max_hp)
        self.assertGreater(mage.stats["INT"], fighter.stats["INT"])

    def test_every_class_starts_with_str_10_and_cloth_armour(self):
        for key in (*CLASS_ORDER, "gladiator", "kensai"):
            cls = HERO_CLASSES.get(key) or SUBCLASSES[key]
            self.assertEqual(cls.stats["STR"], 10, key)
            hero = Player(0, 0, key)
            self.assertEqual(hero.stats["STR"], 10, key)
            if key == "kensai":
                # No armour, no helmet, no cloth tunic in the backpack.
                self.assertEqual(hero.armor_key, "", key)
                self.assertIsNone(hero.helm_key, key)
                self.assertEqual(hero.item_count("cloth"), 0, key)
            else:
                self.assertEqual(hero.armor_key, "cloth", key)
                self.assertEqual(hero.armor.name, "Vászon ruha", key)
                self.assertGreaterEqual(hero.item_count("cloth"), 1, key)

    def test_starting_weapons(self):
        expected = {
            "harcos": "worn_shortsword",
            "koborlo": "shortbow",
            "varazslo": "wand",
            "zsivany": "dagger",
            "gladiator": "worn_shortsword",
            "kensai": "worn_shortsword",
        }
        for key, weapon in expected.items():
            cls = HERO_CLASSES.get(key) or SUBCLASSES[key]
            self.assertEqual(cls.weapon, weapon, key)
            hero = Player(0, 0, key)
            self.assertEqual(hero.weapon_key, weapon, key)
            self.assertGreaterEqual(hero.item_count(weapon), 1, key)
            self.assertEqual(hero.item_count("poisoned_dagger"), 0, key)

    def test_wizard_keeps_his_robe_and_the_hat_swaps_with_the_helmet(self):
        from game.render3d.models import build_player_parts

        def head_faces(player):
            parts = build_player_parts(player.sprite, player.color,
                                       player.accent_color, player.armor_key,
                                       None, player.helm_key)
            return len(parts["head"][0].faces)

        game = Game(seed=42)
        game.start_new_game("varazslo", seed=42)
        mage = game.player
        self.assertEqual(mage.armor_key, "cloth")
        self.assertGreaterEqual(mage.item_count("robes"), 1)
        bare_head = head_faces(mage)
        # Put the deer helmet on: the purple hat goes under it, the robe stays.
        mage.add_item("horned_helmet", 1)
        self.assertEqual(mage.equip("horned_helmet"), "horned_helmet")
        self.assertEqual(mage.helm_key, "horned_helmet")
        self.assertEqual(mage.armor_key, "cloth")
        self.assertGreaterEqual(mage.item_count("robes"), 1)
        self.assertNotEqual(head_faces(mage), bare_head)
        # Take the helmet off again: the hat returns, the robe is untouched.
        self.assertTrue(game._drop_item("helm", "horned_helmet"))
        self.assertIsNone(mage.helm_key)
        self.assertEqual(mage.armor_key, "cloth")
        self.assertGreaterEqual(mage.item_count("robes"), 1)
        self.assertEqual(head_faces(mage), bare_head)
        # The kept robe can still be put on and taken off.
        self.assertEqual(mage.equip("robes"), "robes")
        self.assertEqual(mage.armor_key, "robes")
        self.assertEqual(mage.equip("cloth"), "cloth")
        self.assertEqual(mage.armor_key, "cloth")

    def test_unknown_class_falls_back_to_fighter(self):
        hero = Player(0, 0, "nemletezik")
        self.assertEqual(hero.hero_class, "harcos")

    def test_every_class_has_a_unique_ability_kit(self):
        kits = {}
        for key in CLASS_ORDER:
            hero = Player(0, 0, key)
            self.assertEqual(len(hero.abilities), 3, key)
            kits[key] = tuple(hero.abilities)
            for ability in hero.abilities.values():
                self.assertTrue(ability.name)
                self.assertTrue(ability.description)
                self.assertGreater(ability.cooldown, 0)
        seen = set()
        for kit in kits.values():
            for ability_key in kit:
                self.assertNotIn(ability_key, seen)
                seen.add(ability_key)
        self.assertEqual(len(seen), 12)


class TestMenuFlow(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=2024)
        self.game.draw()

    def _click(self, action):
        for rect, kind, payload in self.game.menu.hits:
            if kind == action:
                self.game._on_click(rect.center)
                return payload
        self.fail(f"no menu hit for {action}")

    def test_new_game_opens_classes_and_starts(self):
        game = self.game
        self.assertEqual(game.mode, "menu")
        self._click("new")
        game.draw()
        self.assertEqual(game.menu.state, "classes")
        self._click("class")
        game.draw()
        selected = game.menu.selected
        self._click("start")
        game.draw()
        self.assertEqual(game.mode, "playing")
        self.assertEqual(game.state, "playing")
        self.assertEqual(game.player.hero_class, selected)

    def test_menu_quit_shows_confirmation_then_exits(self):
        game = self.game
        game.running = True
        self._click("quit")
        # The main menu never closes instantly: it asks first.
        self.assertTrue(game.quit_confirm)
        self.assertTrue(game.running)
        game.draw()
        exit_rect = next(rect for rect, action in game.hud.quit_buttons
                         if action == "quit_exit")
        game._on_click(exit_rect.center, 1)
        self.assertFalse(game.quit_confirm)
        self.assertFalse(game.running)

    def test_window_close_request_opens_confirmation(self):
        import pygame
        game = self.game
        game.running = True
        pygame.event.post(pygame.event.Event(pygame.QUIT))
        game.handle_events()
        self.assertTrue(game.quit_confirm)
        self.assertTrue(game.running)


if __name__ == "__main__":
    unittest.main()
