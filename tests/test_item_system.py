"""Checks for the item examiner, grids, lore, identification and horned helm."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.data.item_lore import (  # noqa: E402
    UNKNOWN_POTION_TEMPLATE, class_restriction_text, item_description,
    unknown_potion_description,
)
from game.data.items import (  # noqa: E402
    ARMORS, CONSUMABLES, KEYS, POTION_KEYS, SHIELDS, WEAPONS,
    gear_curse_visible, gear_row_blue, is_cursed, item_display_name,
    item_buy_price, item_unknown_for_player, item_visual, potion_color_for,
    with_curse,
)
from game.game import Game  # noqa: E402
from game.render3d import models  # noqa: E402
from game.ui.item_examiner import ItemExaminer, examine_details  # noqa: E402
from game.ui.item_illustrations import (  # noqa: E402
    fallback_illustration, illustration_dir, illustration_path, load_illustration,
)


def _all_base_keys():
    keys = list(WEAPONS)
    keys += [key for key in ARMORS if key != "none"]
    keys += list(SHIELDS)
    keys += list(CONSUMABLES)
    keys += list(KEYS)
    return list(dict.fromkeys(keys))


class TestItemSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(seed=4242)

    def setUp(self):
        self.game.start_new_game("harcos", seed=4242)

    def test_every_item_has_a_multi_sentence_hungarian_description(self):
        keys = _all_base_keys()
        self.assertGreaterEqual(len(keys), 125)
        for key in keys:
            with self.subTest(key=key):
                text = item_description(key)
                self.assertGreaterEqual(text.count(".") + text.count("!") +
                                        text.count("?"), 2, text)
                self.assertTrue(any(ch in text for ch in "áéíóöőúüű"), text)

    def test_unknown_potion_uses_the_exact_template(self):
        player = self.game.player
        for key in POTION_KEYS:
            with self.subTest(key=key):
                colour = potion_color_for(key, player).lower()
                expected = UNKNOWN_POTION_TEMPLATE.format(color=colour)
                self.assertEqual(unknown_potion_description(key, player), expected)
                self.assertTrue(expected.startswith("Ebben a "))
                self.assertTrue(expected.endswith(
                    "nem tudod egyelőre mi történik kibontás és az elfogyasztása után."))

    def test_class_restrictions_default_and_kensai(self):
        for key in ("sword", "dagger", "kite"):
            self.assertEqual(class_restriction_text(key), "Minden kaszt")
        for key in ("leather", "horned_helmet", "chain"):
            text = class_restriction_text(key)
            self.assertIn("Kensai", text)
            self.assertIn("nem viselhet páncélt és sisakot", text)

    def test_every_item_has_an_illustration_file_and_clear_fallback(self):
        folder = illustration_dir()
        self.assertEqual(folder.name, "item_illustrations")
        for key in _all_base_keys():
            with self.subTest(key=key):
                self.assertTrue(illustration_path(key).is_file(), key)
                image = load_illustration(key, (300, 340))
                self.assertIsNotNone(image)
        self.assertIsNone(load_illustration("__missing_item__", (300, 340)))
        fallback = fallback_illustration("Hiányzó tárgy", (300, 340))
        self.assertEqual(fallback.get_size(), (300, 340))

    def test_shop_stocks_clean_horned_helmet_variants_and_ankh_without_curses(self):
        for floor in (6, 11, 16, 21):
            with self.subTest(floor=floor):
                self.game.load_floor(floor)
                shop = self.game.level.shop
                stock = [entry["key"] for entry in shop["stock"]]
                self.assertGreaterEqual(len(stock), 14)
                self.assertGreaterEqual(len(set(stock)), 14)
                self.assertIn("ankh", stock)
                for variant in ("horned_helmet", "horned_helmet+1",
                                "horned_helmet+2", "horned_helmet+3"):
                    self.assertIn(variant, stock)
                # Generated shop stock is ALWAYS clean, Horned Helmet included.
                self.assertFalse(any(is_cursed(key) for key in stock), stock)
                self.assertTrue(all(not entry.get("cursed")
                                    and not entry.get("sold_by_player")
                                    for entry in shop["stock"]))
                self.assertTrue(any("+" in key for key in stock))

    def test_generated_shop_never_contains_cursed_gear_for_any_seed(self):
        from game.core.dungeon_generator import DungeonGenerator
        for seed in (1, 2, 4242, 77):
            generator = DungeonGenerator(seed=seed)
            for floor in (6, 11, 16, 21):
                with self.subTest(seed=seed, floor=floor):
                    level = generator.generate(floor)
                    keys = [entry["key"] for entry in level.shop["stock"]]
                    self.assertIn("ankh", keys)
                    self.assertFalse(any(is_cursed(key) for key in keys), keys)

    def test_ankh_is_in_the_shop_grid_with_price_icon_and_examiner(self):
        self.game.load_floor(6)
        shop = self.game.level.shop
        entry = next(row for row in shop["stock"] if row["key"] == "ankh")
        self.assertGreater(entry["price"], 0)
        self.assertEqual(entry["price"], item_buy_price("ankh", 6))
        self.assertEqual(item_visual("ankh"), "item_ankh")
        self.assertIsNotNone(models.build_model("item_ankh"))
        # Open the 5 x 6 paged shop grid and check Ankh is on offer.
        self.game.player.x, self.game.player.y = shop["keeper"]
        self.game._update_shop()
        self.assertTrue(self.game.shop_open)
        self.game.draw()
        offered = [self.game._shop_entry(payload)["key"]
                   for _rect, tag, payload in self.game.hud.shop_rows
                   if tag == "buy"]
        self.assertIn("ankh", offered)
        self.assertLessEqual(len(self.game.hud.shop_rows), self.game.hud.GRID_PER_PAGE * 2)
        self.game._close_shop(log=False)
        # An owned-free shop ware opens in the fullscreen examiner.
        self.assertEqual(self.game.player.item_count("ankh"), 0)
        self.game.examine_item("key", "ankh")
        self.assertTrue(self.game.examiner.is_open)
        self.game.draw()
        details = self.game.examiner.last_details
        self.assertEqual(details["title"], "Ankh")
        description = details["description"]
        self.assertGreaterEqual(description.count(".") + description.count("!") +
                                description.count("?"), 2)
        self.game.examiner.close()

    def test_horned_helmet_is_in_loot_tables(self):
        from game.data.items import ZONE_LOOT, GEAR_POOLS
        for zone_key, pool in ZONE_LOOT.items():
            flat = [item for item in pool if isinstance(item, str)]
            if zone_key in ("prison", "caves", "dwarven"):
                self.assertIn("horned_helmet", flat)
        for zone_key in ("prison", "caves", "dwarven"):
            self.assertIn("horned_helmet", GEAR_POOLS[zone_key])

    def test_examiner_details_and_modal_open_close(self):
        player = self.game.player
        player.add_item("sword", 1)
        player.known_gear.update({"sword", "leather", "horned_helmet"})
        weapon = examine_details(self.game, "weapon", "sword")
        joined = " ".join(weapon["stats"])
        self.assertIn("THAC0", joined)
        self.assertIn("STR", joined)
        self.assertIn("Sebzés", joined)
        self.assertEqual(weapon["restriction"], "Kaszt-megkötés: Minden kaszt")
        armor = examine_details(self.game, "armor", "leather")
        self.assertIn("AC:", " ".join(armor["stats"]))
        helm = examine_details(self.game, "helm", "horned_helmet")
        self.assertIn("Kensai", helm["restriction"])
        # Opening through the game pauses gameplay and Esc closes the overlay.
        self.game.examine_item("weapon", "sword")
        self.assertTrue(self.game.examiner.is_open)
        self.assertTrue(self.game.modal_active())
        self.game.draw()
        self.assertEqual(self.game.examiner.last_details["title"],
                         item_display_name("sword", player))
        self.game._on_key(pygame.K_ESCAPE)
        self.assertFalse(self.game.examiner.is_open)
        self.assertFalse(self.game.modal_active())

    def test_pickup_is_neutral_even_for_blue_clean_gear(self):
        player = self.game.player
        key = "battle_axe"
        self.assertEqual(player.item_count(key), 0)
        log_start = len(self.game.log.entries)
        self.game._give_item(key)
        self.assertEqual(player.item_count(key), 1)
        # Pickup does not reveal the piece as clean or mark it as seen.
        self.assertNotIn(key, player.equipped_gear_seen)
        self.assertFalse(gear_curse_visible(key, player))
        self.assertTrue(item_unknown_for_player(key, player))
        joined = " ".join(entry.text for entry in self.game.log.entries[log_start:])
        joined += " " + self.game.toast_text
        self.assertNotIn("rosszindulatú átoktól mentes", joined)
        self.assertNotIn("mentes", joined)
        self.assertIn("Hátizsákba került", self.game.toast_text)
        # Force the blue-row state (seen but not fully identified), then pick
        # up another copy: still no clean-curse line at pickup.
        player.equipped_gear_seen.add(key)
        self.assertTrue(gear_row_blue(key, player))
        log_start = len(self.game.log.entries)
        self.game._give_item(key)
        joined = " ".join(entry.text for entry in self.game.log.entries[log_start:])
        joined += " " + self.game.toast_text
        self.assertNotIn("rosszindulatú átoktól mentes", joined)
        self.assertNotIn("mentes", joined)

    def test_inventory_draw_has_no_missing_gear_fully_identified_name(self):
        player = self.game.player
        cursed = with_curse("longsword", 2)
        self.game._give_item(cursed)
        # Visible hidden curse: the row evaluates gear_fully_identified().
        player.equipped_gear_seen.add(cursed)
        self.assertTrue(gear_curse_visible(cursed, player))
        self.game.show_inventory = True
        self.game.draw()
        keys = [key for _rect, _kind, key, _name in self.game.hud.inventory_rows]
        self.assertIn(cursed, keys)

    def test_inventory_is_a_paged_5_by_6_icon_grid(self):
        player = self.game.player
        for key in list(WEAPONS)[:44]:
            player.add_item(key, 1)
        expected = len(WORDS := [key for key in player.inventory
                                 if player.item_count(key) > 0])
        self.assertGreater(expected, 30)
        self.game.show_inventory = True
        self.game.draw()
        hud = self.game.hud
        self.assertEqual(len(hud.inventory_rows), 30)
        self.assertGreaterEqual(hud.inventory_pages, 2)
        panel = hud.inventory_panel
        for rect, _kind, _key, _name in hud.inventory_rows:
            self.assertGreaterEqual(rect.x, panel.x + 24 + 300)
        page_one = [key for _rect, _kind, key, _name in hud.inventory_rows]
        hud.inventory_page = 1
        self.game.draw()
        self.assertGreater(len(hud.inventory_rows), 0)
        page_two = [key for _rect, _kind, key, _name in hud.inventory_rows]
        self.assertTrue(set(page_one).isdisjoint(page_two))
        self.assertLessEqual(len(set(page_one) | set(page_two)), expected)
        self.assertLessEqual(hud.inventory_pages, hud.GRID_MAX_PAGES)

    def test_upgrade_menu_lists_worn_gear_first(self):
        player = self.game.player
        player.add_item("upgrade_scroll", 1)
        player.add_item("dagger+1", 1)
        player.add_item("horned_helmet", 1)
        self.game._open_upgrade_menu()
        self.assertTrue(self.game.upgrade_menu)
        self.game.draw()
        worn = {key for key in (player.weapon_key, player.armor_key,
                                player.helm_key, player.shield_key) if key}
        rows = [payload for _rect, payload in self.game.hud.upgrade_rows]
        self.assertGreaterEqual(len(rows), len(worn))
        # The menu uses two columns: weapons and the rest.  Inside every
        # column each worn piece precedes every carried piece.
        for weapon_column in (True, False):
            keys = [key for kind, key in rows
                    if (kind == "weapon") == weapon_column]
            worn_here = [index for index, key in enumerate(keys) if key in worn]
            loose_here = [index for index, key in enumerate(keys) if key not in worn]
            if worn_here and loose_here:
                self.assertLess(max(worn_here), min(loose_here), keys)

    def test_wizard_helmet_hides_the_purple_hat(self):
        bare = models._hero_head("varazslo", has_helm=False)
        helmeted = models._hero_head("varazslo", has_helm=True)
        self.assertGreater(len(bare.vertices), len(helmeted.vertices))
        geared = models.build_player_geared(
            "player_varazslo", (90, 60, 140), (60, 40, 100),
            helm_key="horned_helmet")
        again = models.build_player_geared(
            "player_varazslo", (90, 60, 140), (60, 40, 100),
            helm_key="horned_helmet")
        self.assertIs(geared, again)


if __name__ == "__main__":
    unittest.main()
