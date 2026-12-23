"""Cursed gear rules: pickup versus equip, and the removal restriction."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.data.items import (  # noqa: E402
    gear_curse_visible, is_cursed, item_display_name, item_unknown_for_player,
    with_curse,
)
from game.game import Game  # noqa: E402


class TestCursedPickupRules(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=61)
        self.game.start_new_game("harcos", seed=61)
        self.player = self.game.player
        # The warrior no longer starts with a shield: give him one for the
        # cursed-shield rule below.
        self.player.add_item("buckler", 1)
        self.player.equip("buckler")

    def tearDown(self):
        self.game.audio.shutdown()

    def test_pickup_keeps_cursed_gear_in_the_backpack_until_equipped(self):
        player = self.game.player
        weapon_before = player.weapon_key
        hit_before = sum(player.hit_mods())
        cursed = with_curse("longsword", 2)

        log_start = len(self.game.log.entries)
        self.game._give_item(cursed)

        # Pickup: into the backpack, neutral feedback, no penalty or reveal yet.
        self.assertEqual(player.weapon_key, weapon_before)
        self.assertEqual(player.weapon_curse(), 0)
        self.assertEqual(sum(player.hit_mods()), hit_before)
        self.assertEqual(player.item_count(cursed), 1)
        self.assertTrue(is_cursed(cursed))
        label = item_display_name(cursed, player)
        self.assertEqual(self.game.toast_text, f"Hátizsákba került: {label}")
        self.assertNotIn("-2", self.game.toast_text)
        self.assertFalse(gear_curse_visible(cursed, player))
        self.assertTrue(item_unknown_for_player(cursed, player))
        new_texts = [entry.text for entry in self.game.log.entries[log_start:]]
        joined = " ".join(new_texts) + " " + self.game.toast_text
        self.assertNotIn("felszereléskor", joined)
        self.assertNotIn("átkozott", joined.lower())
        self.assertNotIn("rosszindulatú átoktól mentes", joined)
        self.assertTrue(any("Hátizsákba került" in text for text in new_texts))

        # A cursed copy lying in the backpack can still be dropped.
        self.assertTrue(self.game._drop_item("weapon", cursed))
        self.assertEqual(player.item_count(cursed), 0)
        self.assertEqual(player.weapon_key, weapon_before)

    def test_equipping_cursed_weapon_applies_penalty_and_blocks_removal(self):
        player = self.game.player
        clean = "longsword"
        self.game._give_item(clean)
        self.assertEqual(player.equip(clean), clean)
        clean_style = player.attack_style()
        clean_hit_total = sum(player.hit_mods())

        cursed = with_curse(clean, 2)
        self.game._give_item(cursed)
        self.game._equip_from_backpack(cursed)

        self.assertEqual(player.weapon_key, cursed)
        self.assertEqual(player.weapon_curse(), 2)
        # Both hit chance (-2) and damage roll bonus (-2) feel the curse.
        style = player.attack_style()
        self.assertEqual(style.hit_bonus, clean_style.hit_bonus - 2)
        self.assertEqual(style.dice.bonus, clean_style.dice.bonus - 2)
        self.assertEqual(sum(player.hit_mods()), clean_hit_total - 2)

        # Removal restriction: no swap, no replacement, no drop while worn.
        player.add_item("shortsword", 1)
        self.assertEqual(player.equip("shortsword"), "")
        self.assertIn("átok", player.last_equip_error.lower())
        self.assertEqual(player.weapon_key, cursed)
        swapped = player.swap_weapon()
        self.assertEqual(swapped, player.weapon.name)
        self.assertEqual(player.weapon_key, cursed)
        self.assertFalse(self.game._drop_item("weapon", cursed))
        self.assertEqual(player.weapon_key, cursed)
        self.assertEqual(player.item_count(cursed), 1)

    def test_equipping_cursed_armor_applies_penalty_and_blocks_removal(self):
        player = self.player
        armor_before = player.armor_key
        cursed = with_curse("leather", 2)

        self.game._give_item(cursed)
        self.assertEqual(player.armor_key, armor_before)
        self.assertEqual(player.armor_curse(), 0)

        self.game._equip_from_backpack(cursed)
        self.assertEqual(player.armor_key, cursed)
        self.assertEqual(player.armor_curse(), 2)
        self.assertIn("átok", player.equip_block_reason("robes").lower())
        self.assertEqual(player.equip("robes"), "")
        self.assertFalse(self.game._drop_item("armor", cursed))
        self.assertEqual(player.armor_key, cursed)

    def test_worn_cursed_shield_cannot_be_stowed(self):
        player = self.player
        clean = player.shield_key
        self.assertTrue(clean)
        cursed = with_curse(clean, 1)
        player.inventory[cursed] = player.inventory.pop(clean)
        player.shield_key = cursed

        # Clicking the worn shield must not take it off while cursed.
        self.game._use_slot(cursed)
        self.assertEqual(player.shield_key, cursed)
        self.assertTrue(any("átok" in entry.text.lower()
                            for entry in self.game.log.entries))
        # The API itself refuses too.
        self.assertIsNone(player.stow_shield())
        self.assertEqual(player.shield_key, cursed)
        self.assertIn("átok", player.last_equip_error.lower())


if __name__ == "__main__":
    unittest.main()
