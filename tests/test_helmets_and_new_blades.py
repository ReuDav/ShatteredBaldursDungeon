"""The eleven helmets, the merchant's helmet shelf and the five new weapon models."""

from __future__ import annotations

import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.data.strength import needed
from game.core.player import Player  # noqa: E402
from game.data.item_lore import ITEM_LORE  # noqa: E402
from game.data.items import (  # noqa: E402
    ARMORS, GEAR_POOLS, SHOP_HELMETS, WEAPONS, is_helm, is_thrown_weapon, item_base_price,
    item_buy_price, item_visual, shop_helmets, split_upgrade, weapon_category,
    weapon_is_two_handed)
from game.game import Game  # noqa: E402
from game.render3d.helmet_models import CLOSED, HELMETS  # noqa: E402
from game.render3d.models import build_model, build_player_parts  # noqa: E402

NEW_WEAPONS = ("light_hammer", "wakizashi", "ninjato", "poisoned_throwing_knife")


def outline(mesh):
    return {(round(x, 2), round(z, 2)) for x, _y, z in mesh.vertices}


class TestHelmets(unittest.TestCase):
    def test_every_helmet_protects_alike_and_anyone_may_wear_it(self):
        self.assertEqual(len(HELMETS), 11)
        for key in HELMETS:
            with self.subTest(helmet=key):
                entry = ARMORS[key]
                self.assertTrue(is_helm(key))
                self.assertEqual((entry.ac_mod, entry.str_req), (-1, needed(key, entry.tier)))
                self.assertIn("Védelem: 1.", entry.description)
                self.assertIn(key, ITEM_LORE)
                hero = Player(0, 0, "harcos")
                hero.stats["STR"] = 13          # enough for the closed ones too
                hero.add_item(key)
                self.assertEqual(hero.equip(key), key)
                self.assertEqual(hero.ac_parts()["helm"], -1)

    def test_models_are_symmetric_light_and_all_different(self):
        shapes = {}
        for key in HELMETS:
            with self.subTest(helmet=key):
                mesh = build_model(item_visual(key), ARMORS[key].color)
                points = {tuple(round(c, 5) for c in v) for v in mesh.vertices}
                self.assertTrue(all((round(-x, 5) + 0.0, y, z) in points
                                    or (-x, y, z) in points for x, y, z in points))
                self.assertLessEqual(len(mesh.faces), 280)
                self.assertGreater(min(v[2] for v in mesh.vertices), 0.0)
                self.assertEqual(len(mesh.face_parts), len(mesh.faces))
                shapes[key] = outline(mesh)
        keys = list(shapes)
        for i, first in enumerate(keys):
            for second in keys[i + 1:]:
                same = len(shapes[first] & shapes[second]) / len(shapes[first] | shapes[second])
                self.assertLess(same, 0.75, (first, second))

    def test_the_face_shows_only_in_open_helmets(self):
        def head(key):
            return build_player_parts("player_harcos", (170, 60, 50), None, "chain", None,
                                      key)["head"][0]

        for key, build in HELMETS.items():
            with self.subTest(helmet=key):
                skin = len(head(key).faces) - len(build().faces)
                if key in CLOSED:
                    self.assertLess(skin, 12)
                else:
                    self.assertGreater(skin, 12)


class TestHelmetShop(unittest.TestCase):
    def test_the_horned_helmet_is_the_cheapest(self):
        prices = {key: item_base_price(key) for key in HELMETS}
        self.assertEqual(min(prices, key=prices.get), "horned_helmet")
        self.assertEqual(len(set(prices.values())), len(prices))
        self.assertLess(item_buy_price("horned_helmet", 6), item_buy_price("steel_cap", 6))

    def test_the_shelf_mixes_the_kinds(self):
        seen = set()
        for seed in range(60):
            offer = shop_helmets(random.Random(seed))
            self.assertEqual(len(set(offer)), SHOP_HELMETS)
            self.assertEqual(offer[0], "horned_helmet")
            seen.update(offer)
        self.assertEqual(seen, set(HELMETS))

    def test_every_shop_offers_three_kinds(self):
        for seed in (11, 77):
            game = Game(seed=seed)
            game.start_new_game("harcos", seed=seed)
            for floor in (6, 11, 16, 21):
                with self.subTest(seed=seed, floor=floor):
                    game.load_floor(floor)
                    helms = {split_upgrade(e["key"])[0]: e["price"]
                             for e in game.level.shop["stock"] if is_helm(e["key"])}
                    self.assertGreaterEqual(len(helms), 3)
                    self.assertEqual(min(helms, key=helms.get), "horned_helmet")


class TestNewWeapons(unittest.TestCase):
    def test_roles(self):
        self.assertFalse(weapon_is_two_handed("light_hammer"))
        self.assertTrue(weapon_is_two_handed("war_hammer"))
        self.assertEqual(WEAPONS["war_hammer"].tier, 5)
        self.assertEqual(weapon_category("light_hammer"), "blunt")
        self.assertEqual(weapon_category("wakizashi"), "blade")
        self.assertEqual(weapon_category("ninjato"), "blade")
        self.assertTrue(is_thrown_weapon("poisoned_throwing_knife"))
        self.assertEqual(WEAPONS["poisoned_throwing_knife"].status_key, "poison")
        found = {key for pool in GEAR_POOLS.values() for key in pool}
        for key in (*NEW_WEAPONS, *HELMETS):
            self.assertIn(key, found)
        for key in NEW_WEAPONS:
            self.assertIn(key, ITEM_LORE)

    def test_the_halberd_has_a_blade_a_hook_and_a_spike(self):
        vertices = build_model("item_glaive").vertices
        head = [v for v in vertices if v[2] > 0.60]
        self.assertLess(min(v[0] for v in head), -0.17)         # axe blade
        self.assertGreater(max(v[0] for v in head), 0.12)       # hook
        top = [v for v in vertices if v[2] > 0.95]
        self.assertTrue(top and all(abs(v[0]) < 0.02 for v in top))

    def test_the_throwing_knife_is_green(self):
        colors = [f.color for f in build_model("item_poisoned_throwing_knife").faces]
        self.assertTrue(all(g > r and g > b for r, g, b in colors))


if __name__ == "__main__":
    unittest.main()
