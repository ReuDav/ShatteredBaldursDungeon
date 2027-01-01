"""Focused tests for the Scroll of Upgrade menu.

The menu path (``Game._open_upgrade_menu`` -> ``Game._apply_upgrade``) had a
stale ``note_consumed("upgrade_scroll")`` call, so picking a weapon raised a
``TypeError``.  No test walked this branch, which is why it shipped: the checks
below use the same tuple the HUD passes, and follow the key as the level grows.
"""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.data.items import MAX_UPGRADE, upgraded_key  # noqa: E402
from game.game import Game  # noqa: E402


class TestUpgradeScrollMenu(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=21)
        self.game.start_new_game("harcos", seed=21)
        self.player = self.game.player
        self.player.add_item("sword")
        self.player.equip("sword")
        self.player.add_item("chain")
        self.player.add_item("upgrade_scroll", 3)

    def use_scroll(self):
        """Open the menu, pick a row, and return the scroll count after."""
        self.game._open_upgrade_menu()
        self.assertTrue(self.game.upgrade_menu)
        kind = "weapon" if self.player.weapon_key else "armor"
        key = self.player.weapon_key or self.player.armor_key
        self.game._apply_upgrade((kind, key))
        self.assertFalse(self.game.upgrade_menu, "the menu must close")
        return self.player.item_count("upgrade_scroll")

    def test_picking_a_weapon_raises_its_level_and_spends_a_scroll(self):
        before = self.player.item_count("upgrade_scroll")
        self.assertEqual(self.use_scroll(), before - 1)
        # The upgraded piece gets a new key (sword+1), so follow the hero.
        self.assertEqual(self.player.weapon_key, upgraded_key("sword", 1))
        self.assertEqual(self.player.weapon_upgrade(self.player.weapon_key), 1)

    def test_the_same_weapon_may_be_upgraded_again_right_away(self):
        # Scrolls of upgrade start no wait at all: three scrolls, three steps.
        for expected in (1, 2, 3):
            self.use_scroll()
            self.assertEqual(self.player.weapon_key, upgraded_key("sword", expected))
            self.assertEqual(self.player.weapon_upgrade(self.player.weapon_key),
                             expected)
            self.assertEqual(self.player.use_cooldown, 0.0)
        self.assertEqual(self.player.item_count("upgrade_scroll"), 0)

    def test_the_consumable_wait_runs_while_the_backpack_is_open(self):
        # The 2 second wait is a UI rule: an open backpack freezes the world but
        # must not stop the clock, or a second scroll needs a close and reopen.
        self.game.show_inventory = True
        self.player.note_consumed("heal_potion")
        self.assertGreater(self.player.use_cooldown, 0.0)
        for _ in range(50):          # 50 * 0.05 s = 2.5 s of panel time
            self.game.update(0.05)
        self.assertEqual(self.player.use_cooldown, 0.0)
        self.assertEqual(self.player.consume_guard("upgrade_scroll"), "")

    def test_picking_armour_raises_its_level_and_spends_a_scroll(self):
        before = self.player.item_count("upgrade_scroll")
        self.game._open_upgrade_menu()
        self.game._apply_upgrade(("armor", "chain"))
        self.assertFalse(self.game.upgrade_menu)
        self.assertEqual(self.player.item_count("upgrade_scroll"), before - 1)
        self.assertEqual(self.player.armor_key, upgraded_key("chain", 1))
        self.assertEqual(self.player.armor_upgrade(self.player.armor_key), 1)

    def test_a_full_weapon_keeps_the_scroll(self):
        key = upgraded_key("sword", MAX_UPGRADE)
        self.player.add_item(key, 1)
        self.player.equip(key)
        before = self.player.item_count("upgrade_scroll")
        self.game._open_upgrade_menu()
        self.game._apply_upgrade(("weapon", key))
        self.assertEqual(self.player.item_count("upgrade_scroll"), before)
        self.assertEqual(self.player.weapon_upgrade(key), MAX_UPGRADE)


if __name__ == "__main__":
    unittest.main()
