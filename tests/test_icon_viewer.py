"""The icon viewer must list every item with its real shortcut icon."""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.init()

from game.data.items import (  # noqa: E402
    ARMORS, CONSUMABLES, KEYS, POTION_KEYS, SCROLL_KEYS, SHIELDS,
    THROWN_WEAPONS, WEAPONS,
)
from helper.icon_viewer import (  # noqa: E402
    CATEGORIES, PER_PAGE, build_catalog, filter_entries, page_count,
)


class TestIconCatalog(unittest.TestCase):
    def setUp(self):
        self.entries = build_catalog()
        self.by_key = {entry["key"]: entry for entry in self.entries}

    def test_every_item_key_is_listed_once(self):
        expected = (set(WEAPONS) | set(ARMORS) | set(SHIELDS)
                    | set(CONSUMABLES) | set(KEYS))
        self.assertEqual(set(self.by_key), expected)
        self.assertEqual(len(self.entries), len(expected))

    def test_every_entry_has_a_real_shortcut_icon(self):
        for entry in self.entries:
            with self.subTest(key=entry["key"]):
                self.assertEqual(entry["issue"], "")
                self.assertTrue(entry["sprite"].startswith("item"))
                self.assertEqual(len(entry["tint"]), 3)
                self.assertGreater(entry["faces"], 0)

    def test_the_levitation_potion_is_present(self):
        entry = self.by_key["levitation"]
        self.assertEqual(entry["category"], "Bájitalok")
        # Shuffle-eligible potions share the tintable flask mesh, so their
        # colour name, tint and model stay matched on every seed.
        self.assertEqual(entry["sprite"], "item_potion")
        self.assertEqual(entry["issue"], "")

    def test_all_scrolls_share_the_scroll_category(self):
        for key in SCROLL_KEYS:
            with self.subTest(key=key):
                self.assertEqual(self.by_key[key]["category"], "Tekercsek")

    def test_thrown_weapons_are_split_from_melee(self):
        for key in THROWN_WEAPONS:
            with self.subTest(key=key):
                self.assertEqual(self.by_key[key]["category"], "Dobófegyverek")

    def test_every_entry_has_a_known_category(self):
        for entry in self.entries:
            with self.subTest(key=entry["key"]):
                self.assertIn(entry["category"], CATEGORIES[1:])


class TestIconFilters(unittest.TestCase):
    def setUp(self):
        self.entries = build_catalog()

    def test_category_filter_keeps_only_that_shelf(self):
        potions = filter_entries(self.entries, "Bájitalok", "")
        self.assertTrue(potions)
        self.assertTrue(all(entry["category"] == "Bájitalok"
                            for entry in potions))
        self.assertEqual(len(potions), len(POTION_KEYS))

    def test_search_matches_name_key_and_type(self):
        self.assertTrue(filter_entries(self.entries, "Mind", "levit"))
        self.assertTrue(filter_entries(self.entries, "Mind", "battle_axe"))
        self.assertTrue(filter_entries(self.entries, "Mind", "tekercs"))
        self.assertEqual(filter_entries(self.entries, "Mind", "nincs ilyen"), [])

    def test_paging_math(self):
        self.assertEqual(page_count(0), 1)
        self.assertEqual(page_count(PER_PAGE), 1)
        self.assertEqual(page_count(PER_PAGE + 1), 2)
        self.assertEqual(page_count(PER_PAGE * 3), 3)


if __name__ == "__main__":
    unittest.main()
