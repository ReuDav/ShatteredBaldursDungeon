"""The stone inventory: dragging everywhere, jewellery, weight and pages."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.config import TILE
from game.core import jewels
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dungeon_generator import DungeonGenerator
from game.core.player import Player
from game.core.save_txt import load_game_file, save_game
from game.data import weights
from game.data.classes import CLASS_ORDER
from game.data.items import ARMORS, CONSUMABLES, KEYS, SHIELDS, WEAPONS
from game.data.jewelry import JEWELRY, is_jewel
from game.game import Game
from game.ui import inventory_panel as panel


class Screen(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.game = Game(seed=21)
        cls.game.audio.muted = True

    @classmethod
    def tearDownClass(cls) -> None:
        cls.game.audio.shutdown()

    def setUp(self) -> None:
        self.game.start_new_game("harcos", seed=21)
        self.game.transition = None
        self.player = self.game.player
        self.player.inventory = {"cloth": 1, "worn_shortsword": 1, "dew_vial": 1}
        self.player.weapons = ["worn_shortsword"]
        self.player.weapon_key, self.player.armor_key = "worn_shortsword", "cloth"
        self.player.shield_key = self.player.helm_key = None
        self.game.level.items.clear()
        self.game.hud.bag_grid.reset()
        self.game.show_inventory = True

    def draw(self) -> None:
        self.game.hud.draw(self.game.canvas, self.game, (0, 0))

    def drag(self, start, end) -> None:
        self.game._inventory_pointer_down(start, 1)
        self.game._inventory_pointer_move(end)
        self.draw()
        self.game._inventory_pointer_up(end, 1)
        self.draw()

    def slot(self, name):
        return next(rect.center for rect, slot in self.game.hud.inventory_equip_slots if slot == name)

    def row(self, key):
        return next(rect.center for rect, _k, row, _n in self.game.hud.inventory_rows if row == key)

    def shown(self) -> set[str]:
        return {key for _r, _k, key, _n in self.game.hud.inventory_rows}

    def give(self, *keys) -> None:
        for key in keys:
            self.player.add_item(key)
        self.draw()


class TestDragging(Screen):
    def test_worn_gear_leaves_the_bag_and_the_old_piece_returns(self):
        self.give("sword")
        self.drag(self.row("sword"), self.slot("weapon"))
        self.assertEqual(self.player.weapon_key, "sword")
        self.assertNotIn("sword", self.shown())
        self.assertIn("worn_shortsword", self.shown())

    def test_rings_and_necklace(self):
        self.give("ring_evasion", "ring_force", "necklace_sun")
        self.drag(self.row("ring_evasion"), self.slot("ring_2"))
        self.assertEqual((self.player.ring_key_1, self.player.ring_key_2), (None, "ring_evasion"))
        self.drag(self.row("ring_force"), panel.FIGURE.center)      # onto the hero: the empty finger
        self.assertEqual(self.player.ring_key_1, "ring_force")
        self.drag(self.slot("ring_1"), self.slot("ring_2"))
        self.assertEqual((self.player.ring_key_1, self.player.ring_key_2), ("ring_evasion", "ring_force"))
        self.drag(self.row("necklace_sun"), self.slot("ring_1"))    # refused
        self.assertIsNone(self.player.necklace_key)
        self.assertIn("nem tehető ide", self.game.toast_text)
        self.drag(self.row("necklace_sun"), self.slot("necklace"))
        self.assertEqual(self.player.necklace_key, "necklace_sun")
        self.drag(self.slot("necklace"), panel.BAG.center)
        self.assertIsNone(self.player.necklace_key)
        self.assertIn("necklace_sun", self.shown())

    def test_ground_both_ways(self):
        self.give("ring_might", "bread")
        self.player.equip("ring_might")
        self.draw()
        self.drag(self.row("bread"), panel.GROUND[4].center)
        self.assertEqual([item.key for item in self.game.level.items], ["bread"])
        self.drag(self.slot("ring_1"), panel.GROUND[5].center)      # straight off the finger
        self.assertIsNone(self.player.ring_key_1)
        self.assertEqual(self.player.jewel_hp, 0)
        spot = next(rect.center for rect, item in self.game.hud.inventory_ground if item.key == "ring_might")
        self.drag(spot, self.slot("ring_2"))
        self.assertEqual(self.player.ring_key_2, "ring_might")
        spot = next(rect.center for rect, item in self.game.hud.inventory_ground if item.key == "bread")
        self.drag(spot, panel.BAG.center)
        self.assertEqual((self.player.item_count("bread"), self.game.level.items), (1, []))

    def test_ground_shows_only_what_is_near(self):
        self.game.level.drop_item("bread", "consumable", self.player.x + 6 * TILE, self.player.y, dropped=True)
        self.assertEqual(self.game.items_at_feet(), [])

    def test_quick_places(self):
        self.give("sword", "mace", "heal_potion", "javelin")
        self.drag(self.row("heal_potion"), panel.QUICK_ITEMS[5].center)
        self.assertEqual(self.player.quick_slots[5], "heal_potion")
        self.assertEqual(panel.quick_weapons(self.player), ["sword", "mace"])
        self.drag(self.row("mace"), panel.QUICK_WEAPONS[0].center)
        self.assertEqual(panel.quick_weapons(self.player), ["mace", "sword"])
        before = list(self.player.weapons)
        self.drag(self.row("mace"), panel.QUIVER[1].center)         # no throwing weapon
        self.assertEqual(self.player.weapons, before)
        self.assertEqual(panel.quiver(self.player), ["javelin"])
        self.game._on_click(panel.QUICK_WEAPONS[0].center, 1)
        self.assertEqual(self.player.weapon_key, "mace")

    def test_food_and_potion_on_the_hero(self):
        self.give("bread")
        self.player.hunger = 100.0
        self.drag(self.row("bread"), panel.FIGURE.center)
        self.assertEqual(self.player.item_count("bread"), 0)
        self.assertLess(self.player.hunger, 100.0)

    def test_spare_places_and_curses(self):
        self.give("bread", "sword")
        for rect, _slot in self.game.hud.inventory_reserved:
            self.drag(self.row("bread"), rect.center)
            self.assertIn("még nincs", self.game.toast_text)
        self.assertEqual(self.player.item_count("bread"), 1)
        self.player.add_item("horned_helmet!curse2")
        self.player.equip("horned_helmet!curse2")
        self.draw()
        self.drag(self.slot("helm"), panel.BAG.center)
        self.assertEqual(self.player.helm_key, "horned_helmet!curse2")

    def test_closing_button(self):
        self.draw()
        self.game._on_click(panel.CLOSE.center, 1)
        self.assertFalse(self.game.show_inventory)


class TestPages(Screen):
    def test_a_hundred_items_all_have_a_page(self):
        keys = (list(WEAPONS) + [key for key in ARMORS if key != "none"] + list(JEWELRY))[:100]
        self.give(*keys)
        grid, seen = self.game.hud.bag_grid, set()
        self.assertGreater(grid.max_scroll, 2)
        for _ in range(int(grid.max_scroll) + 1):
            self.assertLessEqual(len(self.game.hud.inventory_rows), 24)
            seen |= self.shown()
            self.game._wheel_zoom(-1)
            self.draw()
        self.assertLessEqual({k for k in keys if self.player.item_count(k) > panel.worn_copies(self.player, k)}, seen)

    def test_no_control_overlaps_for_any_class(self):
        for hero in CLASS_ORDER:
            self.game.start_new_game(hero, seed=4)
            self.game.transition = None
            self.game.show_inventory = True
            for key in JEWELRY:
                self.game.player.add_item(key)
            self.draw()
            self.assertTrue(self.game.hud.last_inventory_layout["ok"], (hero, self.game.hud.last_inventory_layout))


class TestJewels(unittest.TestCase):
    def hero(self, *keys) -> Player:
        player = Player(0, 0, "harcos")
        for key in keys:
            player.add_item(key)
            player.equip(key)
        return player

    def test_effects(self):
        plain = self.hero()
        self.assertEqual(self.hero("ring_might", "necklace_bulwark").max_hp, plain.max_hp + 16)
        self.assertEqual(self.hero("necklace_bulwark").ac_eff, plain.ac_eff - 1)
        for key, field, wanted in (("necklace_hunter", "regen", 2.0),
                                   ("necklace_pilgrim", "hunger", 2 / 3),
                                   ("necklace_sun", "poison", 0.5)):
            self.assertAlmostEqual(jewels.share(self.hero(key), field), wanted)

    def test_clocks_and_wounds(self):
        slow, plain = self.hero("necklace_pilgrim"), self.hero()
        slow.tick_hunger(30.0)
        plain.tick_hunger(30.0)
        self.assertAlmostEqual(slow.hunger, plain.hunger * 2 / 3)
        level = DungeonGenerator(3).generate(1)
        for key, kind in (("necklace_sun", "poison"),):
            player = self.hero(key)
            player.hp = player.max_hp = 500
            level.entities[:] = [player]
            CombatEngine(level, player, CombatLog(), seed=1).apply_damage(player, 40, kind, None)
            self.assertEqual(player.hp, 480, key)

    def test_equal_rings_need_two_copies(self):
        player = self.hero("ring_force")
        self.assertEqual(player.equip("ring_force"), "")
        self.assertIn("1 darab", player.last_equip_error)
        player.add_item("ring_force")
        self.assertEqual(player.equip("ring_force"), "ring_force")
        self.assertEqual(jewels.power(player, "force"), 2)
        player.remove_item("ring_force")
        self.assertEqual(jewels.worn_count(player, "ring_force"), 1)

    def test_taking_the_ring_of_life_off_never_kills(self):
        player = self.hero("ring_might")
        whole = player.max_hp
        player.hp = 3
        jewels.take_off(player, "ring_1")
        self.assertEqual((player.hp, player.max_hp), (3, whole - 6))
        player.equip("ring_might")
        self.assertEqual((player.hp, player.max_hp), (3, whole))

    def test_using_a_ring_never_uses_it_up(self):
        player = self.hero("ring_evasion")
        level = DungeonGenerator(3).generate(1)
        level.entities[:] = [player]
        CombatEngine(level, player, CombatLog(), seed=1).use_item("ring_evasion")
        self.assertEqual(player.item_count("ring_evasion"), 1)


class TestWeight(unittest.TestCase):
    def test_every_item_has_a_sensible_weight(self):
        for key in (*WEAPONS, *ARMORS, *SHIELDS, *CONSUMABLES, *KEYS):
            self.assertTrue(0.0 <= weights.item_weight(key) <= 40.0, key)
        self.assertEqual(weights.item_weight("sword+3"), weights.item_weight("sword"))
        for key in ("amulet", "ankh", "floor_key", "tengu_mask", "upgrade_scroll"):
            self.assertEqual(weights.item_weight(key), 0.0)

    def test_capacity_grows_with_strength(self):
        limits = [weights.capacity(value) for value in range(1, 26)]
        self.assertEqual(limits, sorted(limits))
        for hero in CLASS_ORDER:
            limits = [weights.capacity(value, hero) for value in range(10, 26)]
            self.assertEqual(limits, sorted(set(limits)), hero)
        self.assertEqual([weights.capacity(10, hero) for hero in CLASS_ORDER], [100, 90, 70, 80])

    def test_starting_kits_fit(self):
        for hero in CLASS_ORDER:
            self.assertEqual(weights.burden(Player(0, 0, hero)), 0, hero)

    def test_every_step_of_the_burden_costs_more(self):
        player = Player(0, 0, "harcos")
        free, pace, hit = player.speed_multiplier, player.attack_style().cooldown, sum(player.hit_mods())
        self.assertTrue(player.can_sprint())
        for index, step in enumerate(weights.BURDENS[1:], start=1):
            while weights.burden(player) < index:
                player.add_item("bread")
            self.assertGreaterEqual(weights.load_of(player), step.share * weights.limit_of(player))
            self.assertAlmostEqual(player.speed_multiplier, free * step.speed)
            self.assertAlmostEqual(player.attack_style().cooldown, pace / step.attack)
            self.assertEqual(sum(player.hit_mods()), hit + step.hit)
            self.assertFalse(player.can_sprint())
        self.assertEqual(player.speed_multiplier, 0.0)
        player.godmode = True
        self.assertAlmostEqual(player.speed_multiplier, free)


class TestLootAndSave(Screen):
    def test_every_region_hides_a_jewel_and_the_rest_stays(self):
        for seed in (4, 5):
            for region in range(5):
                found = 0
                for floor in range(region * 5 + 1, region * 5 + 5):
                    level = DungeonGenerator(seed).generate(floor)
                    found += sum(is_jewel(key) for chest in level.chests for key in chest.loot)
                    found += sum(is_jewel(item.key) for item in level.items)
                self.assertGreaterEqual(found, 1, (seed, region))

    def test_save_round_trip_and_old_saves(self):
        self.give("ring_might", "ring_evasion", "necklace_bulwark")
        for key in ("ring_might", "ring_evasion", "necklace_bulwark"):
            self.player.equip(key)
        whole = self.player.max_hp
        with tempfile.TemporaryDirectory() as folder:
            path = save_game(self.game, 1, directory=Path(folder))
            self.game.start_new_game("zsivany", seed=3)
            self.assertIsNone(self.game.player.ring_key_1)
            load_game_file(self.game, path)
            hero = self.game.player
            self.assertEqual((hero.ring_key_1, hero.ring_key_2, hero.necklace_key),
                             ("ring_might", "ring_evasion", "necklace_bulwark"))
            self.assertEqual((hero.max_hp, hero.jewel_hp), (whole, 16))
            for slot in ("ring_1", "ring_2", "necklace"):
                jewels.take_off(hero, slot)
            path = save_game(self.game, 2, directory=Path(folder))     # no jewel lines, as in older saves
            load_game_file(self.game, path)
            self.assertEqual((self.game.player.max_hp, self.game.player.jewel_hp), (whole - 16, 0))


if __name__ == "__main__":
    unittest.main()
