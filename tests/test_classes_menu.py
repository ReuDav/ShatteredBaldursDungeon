"""Tests for hero classes and the start menu flow."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.core.player import Player  # noqa: E402
from game.data.classes import CLASS_ORDER, HERO_CLASSES  # noqa: E402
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
