"""Focused tests for the shield rules.

* a miss against a shielded hero shows the KIVÉDVE block text and logs it,
* clicking the worn shield stows it, so a two-handed weapon can follow,
* a shield cannot be taken up again while a two-handed weapon is held,
* a thrown weapon with one hit left warns in orange before it breaks.
"""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.entities import AttackStyle  # noqa: E402
from game.data.items import WEAPONS, with_curse  # noqa: E402
from game.game import Game  # noqa: E402
from tests.test_throwing_and_consumables import (  # noqa: E402
    advance_until_landed, fresh_engine, stationary_dummy)


def swing_style() -> AttackStyle:
    return AttackStyle("Teszt csapás", WEAPONS["sword"].dice, 0.0, 0.0, 1.8)


class TestShieldBlock(unittest.TestCase):
    def _attacker(self, engine, player):
        return stationary_dummy(engine, player.x - 1.5 * TILE, player.y)

    def _swing_until(self, engine, attacker, player, text):
        """Swing until the wanted floating text appears (a miss is random)."""
        for _ in range(80):
            engine._melee_attack(attacker, player, swing_style())
            if any(item.text == text for item in engine.floating):
                return True
        return False

    def test_a_miss_against_a_shielded_hero_shows_kivedve(self):
        _level, player, engine = fresh_engine(seed=3)
        player.shield_key = "buckler"
        player.inventory.setdefault("buckler", 1)
        # Very hard to hit: almost every roll misses, the nat-20 retry covers
        # the rare automatic hit.
        player.ac = -40
        attacker = self._attacker(engine, player)

        self.assertTrue(self._swing_until(engine, attacker, player, "KIVÉDVE"),
                        "nem jelent meg a KIVÉDVE felirat")
        block = next(item for item in engine.floating if item.text == "KIVÉDVE")
        self.assertEqual(block.color, (206, 220, 238))
        self.assertTrue(any("a pajzsod kivédte" in entry.text.lower()
                            for entry in engine.log.entries))

    def test_a_miss_without_a_shield_stays_a_plain_miss(self):
        _level, player, engine = fresh_engine(seed=3)
        player.shield_key = None
        player.ac = -40
        attacker = self._attacker(engine, player)

        self.assertTrue(self._swing_until(engine, attacker, player, "MELLÉ"),
                        "nem jelent meg a MELLÉ felirat")
        self.assertFalse(any(item.text == "KIVÉDVE" for item in engine.floating))
        self.assertFalse(any("pajzsod kivédte" in entry.text.lower()
                             for entry in engine.log.entries))


class TestShieldStowToggle(unittest.TestCase):
    def setUp(self):
        self.game = Game(seed=61)
        self.game.start_new_game("harcos", seed=61)
        self.player = self.game.player
        # The warrior no longer starts with a shield: put one in hand.
        self.player.add_item("buckler", 1)
        self.player.equip("buckler")
        self.assertTrue(self.player.shield_key)

    def tearDown(self):
        self.game.audio.shutdown()

    def test_clicking_the_worn_shield_stows_it_and_frees_the_hands(self):
        player = self.player
        shield = player.shield_key

        self.game._use_slot(shield)
        self.assertIsNone(player.shield_key)
        self.assertIsNone(player.active_shield_key)
        self.assertTrue(any("pajzs levenve" in entry.text.lower()
                            for entry in self.game.log.entries))

        # A stowed shield can be picked up again with one more click.
        self.game._use_slot(shield)
        self.assertEqual(player.shield_key, shield)
        self.game._use_slot(shield)
        self.assertIsNone(player.shield_key)

        # Now the two-handed weapon fits, and the shield is refused.
        player.add_item("greatsword", 1)
        self.game._use_slot("greatsword")
        self.assertEqual(player.weapon_key, "greatsword")
        self.assertTrue(player.two_handed)

        self.game._use_slot(shield)
        self.assertIsNone(player.shield_key)
        self.assertIn("kétkezes", player.last_equip_error.lower())
        self.assertTrue(any("kétkezes" in entry.text.lower()
                            for entry in self.game.log.entries))

    def test_every_two_handed_weapon_stows_the_clean_shield(self):
        player = self.player
        shield = player.shield_key
        for key in ("bow", "shortbow", "longbow", "composite_longbow",
                    "crossbow", "light_crossbow", "heavy_crossbow",
                    "quarterstaff", "greatsword"):
            with self.subTest(weapon=key):
                player.add_item(key, 1)
                self.assertEqual(player.equip(key), key, key)
                self.assertFalse(player.last_equip_error, key)
                self.assertIsNone(player.shield_key, key)
                self.assertTrue(player.two_handed, key)
                self.assertIn("pajzs", player.last_equip_note.lower(), key)
                # The shield is only on the back: still one copy in the pack.
                self.assertEqual(player.item_count(shield), 1, key)
                # Put the hands back for the next weapon.
                player.equip("sword")
                player.equip(shield)
                self.assertEqual(player.shield_key, shield, key)

    def test_a_cursed_shield_blocks_the_two_handed_grip(self):
        player = self.player
        clean = player.shield_key
        cursed = with_curse(clean, 1)
        player.inventory[cursed] = player.inventory.pop(clean)
        player.shield_key = cursed
        player.add_item("greatsword", 1)

        self.assertEqual(player.equip("greatsword"), "")
        self.assertIn("átok", player.last_equip_error.lower())
        self.assertEqual(player.shield_key, cursed)
        self.assertFalse(player.two_handed)

        # The click path also opens a popup: a refused grip is never silent.
        self.game._use_slot("greatsword")
        self.assertIsNotNone(self.game.popup)
        self.assertIn("átkozott", self.game.popup["title"].lower())
        self.assertTrue(any("átok" in entry.text.lower()
                            for entry in self.game.log.entries))

    def test_the_worn_clean_shield_can_be_dropped(self):
        player = self.player
        shield = player.shield_key
        self.assertTrue(self.game._drop_item("shield", shield))
        self.assertIsNone(player.shield_key)
        self.assertIsNone(player.active_shield_key)
        self.assertEqual(player.item_count(shield), 0)
        self.assertTrue(any(getattr(item, "key", None) == shield
                            for item in self.game.level.items))

    def test_a_cursed_shield_cannot_be_dropped(self):
        player = self.player
        clean = player.shield_key
        cursed = with_curse(clean, 1)
        player.inventory[cursed] = player.inventory.pop(clean)
        player.shield_key = cursed
        self.assertFalse(self.game._drop_item("shield", cursed))
        self.assertEqual(player.shield_key, cursed)
        self.assertNotIn(cursed, [getattr(item, "key", None)
                                  for item in self.game.level.items])
        self.assertTrue(any("átok" in entry.text.lower()
                            for entry in self.game.log.entries))

    def test_the_one_handed_sling_keeps_the_shield(self):
        player = self.player
        shield = player.shield_key
        player.add_item("sling", 1)
        self.assertTrue(player.equip("sling"))
        self.assertEqual(player.shield_key, shield)
        self.assertFalse(player.two_handed)
        self.assertEqual(player.active_shield_key, shield)


class TestAlmostBrokenWarning(unittest.TestCase):
    def test_one_hit_left_warns_in_orange(self):
        _level, player, engine = fresh_engine(seed=13)
        dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
        player.add_item("dart", 1)
        # Two hits left: the first landed hit leaves exactly one.
        player.thrown_uses["dart"] = 2

        self.assertTrue(engine.throw_weapon("dart", (dummy.x, dummy.y)))
        self.assertTrue(advance_until_landed(engine))

        self.assertEqual(player.thrown_uses.get("dart"), 1)
        warning = next(item for item in engine.floating
                       if item.text == "HAMAROSAN ELTÖRIK")
        self.assertEqual(warning.color, (236, 150, 62))
        self.assertTrue(any(entry.category == "warning"
                            and "hamarosan el fog törni" in entry.text.lower()
                            for entry in engine.log.entries))


if __name__ == "__main__":
    unittest.main()
