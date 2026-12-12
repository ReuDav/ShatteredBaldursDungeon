"""1-6 quick slots: 2.5 s hold, pager and one icon per item."""

import os
import sys
import time
import unittest
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.init()

from game.game import Game  # noqa: E402
from game.data.items import (ARMORS, CONSUMABLES, KEYS, SHIELDS, WEAPONS,  # noqa: E402
                            is_scroll, is_thrown_weapon, resolve_shortcut_icon)


def make_game(seed=5):
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    game.state = "playing"
    return game


class FakeKeys:
    def __init__(self, held):
        self.held = set(held)

    def __getitem__(self, key):
        return key in self.held


class TestQuickHold(unittest.TestCase):
    def test_hold_duration_is_two_and_a_half_seconds(self):
        self.assertEqual(Game.HOLD_DURATION_SEC, 2.5)

    def test_short_hold_does_not_open_the_swapper(self):
        game = make_game()
        game._quick_hold[1] = (time.perf_counter() - 1.0, False)
        with mock.patch.object(pygame.key, "get_pressed",
                               lambda: FakeKeys({pygame.K_2})):
            game._tick_quick_hold()
        self.assertIsNone(game.quick_swap_slot)
        self.assertGreater(game.quick_hold_ratio(1), 0.3)
        self.assertLess(game.quick_hold_ratio(1), 0.5)

    def test_full_hold_opens_the_swapper(self):
        game = make_game()
        game._quick_hold[1] = (time.perf_counter() - 2.6, False)
        with mock.patch.object(pygame.key, "get_pressed",
                               lambda: FakeKeys({pygame.K_2})):
            game._tick_quick_hold()
        self.assertEqual(game.quick_swap_slot, 1)
        self.assertTrue(game.show_inventory)

    def test_key_repeat_never_restarts_the_clock(self):
        game = make_game()
        game._on_key(pygame.K_3)
        started = game._quick_hold[2][0]
        time.sleep(0.02)
        game._on_key(pygame.K_3)
        self.assertEqual(game._quick_hold[2][0], started)


class TestQuickSwapPager(unittest.TestCase):
    def test_pages_and_hides_the_right_arrow_on_the_last_page(self):
        game = make_game()
        keys = list(WEAPONS) + list(CONSUMABLES) + list(KEYS)
        for key in keys:
            game.player.add_item(key, 1)
        game.quick_swap_slot = 0
        game.show_inventory = True
        game.draw()
        hud = game.hud
        self.assertGreaterEqual(hud.swap_pages, 2)
        self.assertEqual(hud.swap_page, 0)
        self.assertIn(1, [delta for _rect, delta in hud.swap_nav])

        hud.swap_page = hud.swap_pages - 1
        game.draw()
        self.assertNotIn(1, [delta for _rect, delta in hud.swap_nav])
        self.assertIn(-1, [delta for _rect, delta in hud.swap_nav])

    def test_pager_clicks_turn_the_page(self):
        game = make_game()
        for key in list(WEAPONS) + list(CONSUMABLES) + list(KEYS):
            game.player.add_item(key, 1)
        game.quick_swap_slot = 0
        game.show_inventory = True
        game.draw()
        right = [rect for rect, delta in game.hud.swap_nav if delta == 1]
        self.assertTrue(right)
        game._on_click(right[0].center, 1)
        self.assertEqual(game.hud.swap_page, 1)


class TestShortcutIcons(unittest.TestCase):
    def test_every_item_kind_has_a_shortcut_icon(self):
        thrown = next(key for key in WEAPONS if is_thrown_weapon(key))
        scroll = next(key for key in CONSUMABLES if is_scroll(key))
        samples = [next(iter(WEAPONS)), next(iter(ARMORS)), next(iter(SHIELDS)),
                   thrown, "heal_potion", scroll, next(iter(KEYS))]
        for key in samples:
            sprite, color = resolve_shortcut_icon(key)
            with self.subTest(key=key):
                self.assertTrue(sprite.startswith("item"))
                self.assertEqual(len(color), 3)

    def test_unknown_key_still_gets_the_generic_icon(self):
        sprite, color = resolve_shortcut_icon("no_such_item")
        self.assertTrue(sprite.startswith("item"))
        self.assertEqual(len(color), 3)

    def test_slot_bar_draws_each_kind_without_error(self):
        game = make_game()
        thrown = next(key for key in WEAPONS if is_thrown_weapon(key))
        for index, key in enumerate((next(iter(WEAPONS)), next(iter(ARMORS)),
                                     thrown, "heal_potion",
                                     next(iter(KEYS)), "attack")):
            game.player.add_item(key, 1)
            game.player.set_quick_slot(index, key)
        game.draw()
        self.assertEqual(len(game.hud.slot_rects), 6)

    def test_swap_panel_shows_an_icon_for_each_row(self):
        game = make_game()
        for key in list(WEAPONS)[:4] + list(CONSUMABLES)[:4]:
            game.player.add_item(key, 1)
        game.quick_swap_slot = 0
        game.show_inventory = True
        game.draw()
        self.assertGreater(len(game.hud.quick_swap_item_rows), 3)


if __name__ == "__main__":
    unittest.main()
