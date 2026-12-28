"""Unknown gear gives nothing away; the shop, the almanac and searching."""

import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core import almanac as al  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.save_txt import parse_save, serialize_game  # noqa: E402
from game.core.world import make_trap  # noqa: E402
from game.data.items import (  # noqa: E402
    enchantment_of, gear_drop, is_cursed, item_buy_price, item_display_name,
    item_is_equipment, split_enchant, split_tag, split_upgrade, visible_key, with_tag,
)
from game.game import Game  # noqa: E402
from game.ui.item_examiner import examine_details  # noqa: E402


def new_game(seed=5):
    game = Game(seed=seed)
    game.start_new_game("harcos", seed=seed)
    game.show_covers = False
    return game


SPECIAL = ("sword?aa", "sword+2?ab", "sword!curse2?ac", "sword+1~blazing!curse1?ad")
ARMOR = ("scale?ba", "scale+2?bb", "scale!curse2?bc", "scale+1~chilling!curse1?bd")


class TestUnknownGear(unittest.TestCase):
    def setUp(self):
        self.game = new_game()
        self.player = self.game.player

    def test_all_copies_look_the_same_until_worn(self):
        self.player.mark_gear_known("sword")        # even beside a known plain one
        self.player.mark_gear_known("scale")
        for group in (SPECIAL, ARMOR):
            looks = set()
            for key in group:
                self.player.add_item(key)
                details = examine_details(self.game, None, key)
                looks.add((item_display_name(key, self.player), visible_key(key, self.player),
                           self.game._shop_sell_price(key), str(details["stats"]),
                           str(details["notes"]), details["description"]))
            self.assertEqual(len(looks), 1, looks)

    def test_only_the_ancient_kind_shows(self):
        key = "sword+2~eldritch!curse1?ee"
        self.assertEqual(item_display_name(key, self.player), "Ősi Kard")
        self.assertEqual(visible_key(key, self.player), "sword~eldritch")
        self.assertGreater(self.game._shop_sell_price(key),
                           self.game._shop_sell_price("sword?e1"))

    def test_wearing_it_tells_the_curse_and_the_real_armour(self):
        key = "scale!curse2?c1"
        self.player.add_item(key)
        self.assertIn("körül", examine_details(self.game, None, key)["stats"][0])
        self.assertTrue(self.player.equip(key))
        self.assertIn("(átkozott)", item_display_name(key, self.player))
        real = self.player.armor_ac_mod(key)
        self.assertIn(f"AC: {real:+d} (", examine_details(self.game, None, key)["stats"][0])
        self.assertEqual(self.player.armor_ac_mod("scale") + 2, real)

    def test_the_level_stays_hidden_after_an_upgrade_scroll(self):
        self.player.add_item("sword+1?d1")
        self.player.add_item("upgrade_scroll")
        self.game._apply_upgrade(("weapon", "sword+1?d1"))
        self.assertIn("sword+2?d1", self.player.inventory)
        self.assertEqual(item_display_name("sword+2?d1", self.player), "Kard")
        self.assertFalse(any("+2" in entry.text for entry in self.game.log.entries))

    def test_identify_scroll_works_on_gear(self):
        self.player.add_item("sword+2?f1")
        self.player.add_item("identify")
        self.assertIn("sword+2?f1", self.game._unidentified_items())
        self.game._apply_identification("sword+2?f1")
        self.assertEqual(item_display_name("sword+2?f1", self.player), "Kard +2")

    def test_found_gear_has_its_own_serial(self):
        rng = random.Random(3)
        keys = [gear_drop("sword", rng, 4) for _ in range(300)]
        self.assertEqual(len({split_tag(key)[1] for key in keys}), 300)
        self.assertEqual(split_tag(gear_drop("dart", rng, 4))[1], "")   # darts stack
        self.assertEqual(split_upgrade("sword+2~blazing!curse1?zz"), ("sword", 2))
        self.assertEqual(split_enchant("sword+2~blazing!curse1?zz")[1], "blazing")
        self.assertTrue(is_cursed("sword!curse1?zz"))
        self.assertEqual(with_tag("sword", "club"), "sword")

    def test_serials_do_not_change_what_a_seed_rolls(self):
        a, b = random.Random(9), random.Random(9)
        with patch("game.data.items.tag_found", side_effect=lambda key, rng: key):
            plain = [gear_drop("sword", a, 4) for _ in range(50)]
        tagged = [split_tag(gear_drop("sword", b, 4))[0] for _ in range(50)]
        self.assertEqual(plain, tagged)


class TestShop(unittest.TestCase):
    def test_stock_is_plain_clean_and_known(self):
        for seed in (1, 5, 77):
            for floor in (6, 11, 16, 21):
                stock = DungeonGenerator(seed).generate(floor).shop["stock"]
                self.assertGreaterEqual(len(stock), 10)
                for entry in stock:
                    key = entry["key"]
                    self.assertEqual(split_upgrade(key)[1], 0, key)
                    self.assertFalse(is_cursed(key), key)
                    self.assertIsNone(enchantment_of(key), key)
                    self.assertEqual(split_tag(key)[1], "", key)
                    self.assertEqual(entry["price"], item_buy_price(key, floor))

    def test_the_counter_names_every_bottle(self):
        game = new_game()
        game.load_floor(6, intro=False)
        self.assertFalse(game.player.knows_item("magic_mapping"))
        game.shop_open = True
        game.mark_shop_wares_known()
        for entry in game.level.shop["stock"]:
            self.assertTrue(game.player.knows_item(entry["key"]), entry["key"])
            if item_is_equipment(entry["key"]):
                self.assertTrue(game.player.gear_fully_identified(entry["key"]))


class TestAlmanac(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        path = Path(self.folder.name) / "almanac.json"
        patcher = patch.object(al.Almanac, "path", staticmethod(lambda: path))
        patcher.start()
        self.addCleanup(self.folder.cleanup)
        self.addCleanup(patcher.stop)
        self.game = new_game()
        self.player = self.game.player

    def test_finds_carry_their_floor(self):
        self.player.add_item("katana+1?x1")
        self.game.almanac.note(self.player, 7)
        self.player.add_item("katana")
        self.game.almanac.note(self.player, 9)
        self.assertEqual(self.game.almanac.known(self.player, "weapons")["katana"], 7)
        self.assertIn("katana", dict(al.by_floor(self.player))[7])

    def test_gear_outlives_the_hero_and_potions_do_not(self):
        self.player.add_item("katana")
        self.player.identify_potion("haste")
        self.game.almanac.note(self.player, 4)
        other = new_game(6)
        self.assertIn("katana", other.almanac.known(other.player, "weapons"))
        self.assertNotIn("haste", other.almanac.known(other.player, "potions"))
        self.assertIn("haste", self.game.almanac.known(self.player, "potions"))

    def test_a_full_page_pops_up_once(self):
        for key in al.PAGES["potions"]:
            self.player.identify_potion(key)
        self.game._update_almanac(1.0)
        self.assertEqual(self.game.popup["title"], al.COMPLETE["potions"][0])
        self.game.popup = None
        self.game._update_almanac(1.0)
        self.assertIsNone(self.game.popup)
        for key in al.PAGES["weapons"]:
            self.player.add_item(key)
        self.game._update_almanac(1.0)
        self.assertEqual(self.game.popup["title"], al.COMPLETE["weapons"][0])
        self.assertIn("weapons", al.Almanac().done)

    def test_every_page_can_be_finished(self):
        self.assertEqual(set(al.PAGES), set(al.COMPLETE))
        for page, items in al.PAGES.items():
            self.assertEqual(len(items), len(set(items)), page)
            self.assertGreater(len(items), 10)

    def test_window_draws_all_tabs(self):
        self.game._open_almanac()
        self.assertTrue(self.game.modal_active())
        for page in (*al.PAGES, "floors"):
            self.game.almanac_page = page
            self.game.draw()
            self.assertTrue(self.game.hud.almanac_rects)
        self.game._close_almanac()
        self.assertFalse(self.game.modal_active())

    def test_serials_and_pages_survive_a_save(self):
        self.player.add_item("scale+1!curse2?q7")
        self.player.identify_potion("haste")
        self.game.almanac.note(self.player, 3)
        data = parse_save(serialize_game(self.game))
        self.assertIn("scale+1!curse2?q7", data.items)
        self.assertEqual(data.found_on["scale"], 3)
        self.assertEqual(data.learnt_on["haste"], 3)


class TestSearch(unittest.TestCase):
    def test_search_uncovers_traps_and_makes_hungry(self):
        game = new_game()
        level, player = game.level, game.player
        level.traps[:] = [make_trap("alarm", player.x + TILE, player.y),
                          make_trap("alarm", player.x + 9 * TILE, player.y)]
        hunger = player.hunger
        self.assertTrue(game._search())
        self.assertEqual([trap.revealed for trap in level.traps], [True, False])
        self.assertEqual(player.hunger, hunger + game.SEARCH_HUNGER)
        self.assertFalse(game._search())        # two seconds have to pass

    def test_both_buttons_are_on_the_screen(self):
        game = new_game()
        game.draw()
        actions = [action for _rect, action in game.hud.top_buttons]
        self.assertEqual(actions, ["search", "almanac", "camera", "save", "menu"])


if __name__ == "__main__":
    unittest.main()
