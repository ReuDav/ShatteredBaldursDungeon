"""Tests for the close-camera / balance / content update.

Covers the closer zoom and continuous follow, the mimic spawn fix, Potions of
Strength behind the floor-key lock, pre-upgraded weapons, the expanded arsenal
and armour ladder, the prison dressing, the special floor modifiers and the
shops on floors 6/11/16/21.
"""

import math
import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE
from game.core.dungeon_generator import DungeonGenerator
from game.core.world import DOOR, Chest, FLOOR, WALL
from game.data.bestiary import make_mimic
from game.data.items import (
    ARMORS, SHIELDS, WEAPONS, gear_drop, item_category, item_name, item_sell_price,
    item_visual, split_upgrade,
)
from game.game import Game
from game.render3d.camera import Camera3D, MAX_DISTANCE, MIN_DISTANCE


def _all_chests(seeds=(4242, 77, 991), floors=range(1, 27)):
    for seed in seeds:
        generator = DungeonGenerator(seed=seed)
        for floor in floors:
            yield seed, floor, generator.generate(floor)


class TestCloseCamera(unittest.TestCase):
    def test_zoom_reaches_a_tight_close_up(self):
        self.assertLess(MIN_DISTANCE, 2.0)
        camera = Camera3D()
        camera.target_distance = MIN_DISTANCE
        for _ in range(90):
            camera.update_zoom(1 / 60)
        self.assertAlmostEqual(camera.distance, MIN_DISTANCE, places=2)
        self.assertLess(camera.height, 1.3)

    def test_camera_limits_stay_safe(self):
        camera = Camera3D()
        for _ in range(60):
            camera.zoom_in(5.0)
        self.assertGreaterEqual(camera.target_distance, MIN_DISTANCE)
        for _ in range(80):
            camera.zoom_out(5.0)
        self.assertLessEqual(camera.target_distance, MAX_DISTANCE)

    def test_every_tiny_step_recentres_the_camera(self):
        game = Game(seed=21)
        game.start_new_game("harcos", seed=21)
        camera = game.renderer.camera
        for _ in range(20):
            game.update(1 / 60)
        before = tuple(camera.target)
        game.player.x += 0.4
        game.renderer.camera.follow(game.player.x / TILE, game.player.y / TILE,
                                    game.level)
        self.assertNotEqual(tuple(camera.target), before)
        self.assertAlmostEqual(camera.target[0], game.player.x / TILE, places=3)


class TestMimicSpawn(unittest.TestCase):
    def test_about_one_percent_of_chests_are_flagged(self):
        flagged = total = 0
        # The generated chests now include the diamond-vault chest and the
        # more numerous rooms, so the sample is larger; twelve seeds keep the
        # 1% check stable against a single unlucky draw.
        for seed in (31337, 4242, 77, 991, 5050, 808, 13, 2024, 64, 777, 1024, 55):
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                level = generator.generate(floor)
                total += len(level.chests)
                flagged += sum(1 for chest in level.chests if chest.mimic)
        self.assertGreater(total, 400)
        rate = flagged / total
        self.assertGreater(rate, 0.003)
        self.assertLess(rate, 0.025)

    def test_mimic_appears_exactly_on_the_chest_position(self):
        game = Game(seed=8)
        game.start_new_game("harcos", seed=8)
        level = game.level
        level.entities = [entity for entity in level.entities if entity is game.player]
        chest = Chest(x=game.player.x + 48, y=game.player.y + 16,
                      loot=["bread"], gold=7, mimic=True)
        level.chests.append(chest)
        game._open_chest(chest)
        mimic = next(entity for entity in level.entities
                     if getattr(entity, "template_key", "") == "mimic")
        self.assertEqual((mimic.x, mimic.y), chest.global_position)
        self.assertTrue(chest.consumed)
        self.assertFalse(chest.loot)

    def test_mimic_is_deep_scaled_and_drops_the_upgrade_scroll(self):
        shallow = make_mimic(0, 0, 1)
        deep = make_mimic(0, 0, 20)
        self.assertGreater(deep.max_hp, shallow.max_hp)
        # Enemy XP is fixed; depth scales the mimic's body, not its reward.
        self.assertEqual(deep.xp, shallow.xp)
        self.assertGreater(deep.attack.dice.bonus, shallow.attack.dice.bonus)
        self.assertLessEqual(deep.ac, shallow.ac + 1)

        game = Game(seed=5)
        game.start_new_game("harcos", seed=5)
        level = game.level
        level.entities = [entity for entity in level.entities if entity is game.player]
        level.items = []
        chest = Chest(x=game.player.x + TILE, y=game.player.y, loot=["bread"],
                      gold=3, mimic=True)
        level.chests.append(chest)
        game._open_chest(chest)
        mimic = next(entity for entity in level.entities
                     if getattr(entity, "template_key", "") == "mimic")
        game.engine.apply_damage(mimic, 99999, "physical", game.player)
        keys = [item.key for item in level.items]
        self.assertIn("upgrade_scroll", keys)
        self.assertGreaterEqual(len(keys), 4)


class TestStrengthPotions(unittest.TestCase):
    def test_three_per_boss_floor_two_behind_the_key_lock(self):
        for floor in (5, 10, 15, 20, 25):
            level = DungeonGenerator(seed=4242).generate(floor)
            locked = [chest for chest in level.chests if chest.locked][0]
            in_chest = [key for key in locked.loot if key == "strength_potion"]
            on_floor = [item for item in level.items if item.key == "strength_potion"]
            self.assertEqual(len(in_chest), 2, f"floor {floor}")
            self.assertEqual(len(on_floor), 1, f"floor {floor}")
            self.assertEqual(len(in_chest) + len(on_floor), 3)

    def test_non_boss_cycle_floors_do_not_get_the_cache(self):
        for floor in (1, 2, 3, 6, 7, 11, 26):
            level = DungeonGenerator(seed=4242).generate(floor)
            locked = [chest for chest in level.chests if chest.locked][0]
            self.assertNotIn("strength_potion", locked.loot, f"floor {floor}")


class TestPreUpgradedWeapons(unittest.TestCase):
    def test_upgrade_names_categories_and_models(self):
        self.assertEqual(item_name("sword+2"), "Kard +2")
        self.assertEqual(item_category("sword+3"), "weapon")
        self.assertEqual(item_visual("sword+3"), "item_sword")
        self.assertEqual(split_upgrade("sword+3"), ("sword", 3))
        self.assertEqual(split_upgrade("sword"), ("sword", 0))

    def test_pre_upgrades_are_rare_but_present(self):
        rng = random.Random(2024)
        counts = {0: 0, 1: 0, 2: 0, 3: 0}
        for _ in range(6000):
            counts[split_upgrade(gear_drop("sword", rng, 10))[1]] += 1
        self.assertGreater(counts[1], 200)
        self.assertGreater(counts[2], 50)
        self.assertGreater(counts[3], 10)
        self.assertGreater(counts[0], 4000)

    def test_upgraded_weapons_stay_separate_from_plain_ones(self):
        game = Game(seed=4)
        game.start_new_game("harcos", seed=4)
        game._give_item("longsword+2")
        game._give_item("longsword+1")
        game._give_item("longsword")
        # +0, +1 and +2 are three distinct stacks, never folded together.
        self.assertIn("longsword", game.player.weapons)
        self.assertIn("longsword+1", game.player.weapons)
        self.assertIn("longsword+2", game.player.weapons)
        self.assertEqual(game.player.weapon_upgrade("longsword+2"), 2)
        self.assertEqual(game.player.weapon_upgrade("longsword"), 0)
        self.assertGreater(item_sell_price("longsword+2", 10),
                           item_sell_price("longsword", 10))


class TestArsenal(unittest.TestCase):
    REQUIRED = {
        "worn_shortsword": "Kopott rövidkard", "dagger": "Tőr",
        "poisoned_dagger": "Mérgezett tőr", "rapier": "Tőrkard",
        "cudgel": "Bunkó", "mage_staff": "Máguspálca",
        "shortsword": "Rövidkard", "hand_axe": "Kézicsatak",
        "spear": "Lándzsa", "dirk": "Tőrkés", "quarterstaff": "Hosszúbot",
        "sword": "Kard", "mace": "Buzogány", "scimitar": "Szablya",
        "whip": "Ostor", "longsword": "Hosszúkard",
        "battle_axe": "Csatabárd", "flail": "Láncos buzogány",
        "runic_blade": "Rúnapenge", "crossbow": "Számszeríj",
        "katana": "Katana", "greatsword": "Nagykard",
        "war_hammer": "Hadikalapács", "glaive": "Alabárd",
        "greataxe": "Nagy csatabárd", "war_scythe": "Háborús kasza",
        "bow": "Vadász íj", "knuckleduster": "Vasököl", "pickaxe": "Csákány",
        "dart": "Dárda", "incendiary_dart": "Gyújtódárda",
        "shuriken": "Shuriken", "curare_dart": "Curare dárda",
        "javelin": "Hajítólándzsa", "tomahawk": "Hajítóbalta",
        "boomerang": "Bumeráng",
    }

    def test_every_requested_weapon_exists(self):
        for key, name in self.REQUIRED.items():
            self.assertIn(key, WEAPONS)
            self.assertEqual(WEAPONS[key].name, name)

    def test_round_and_great_shields_exist(self):
        self.assertIn("round_shield", SHIELDS)
        self.assertIn("greatshield", SHIELDS)
        self.assertLess(SHIELDS["greatshield"].ac_mod, SHIELDS["round_shield"].ac_mod)

    def test_six_armour_tiers_with_str_requirements(self):
        tiers = ["cloth", "leather", "studded", "chain", "scale", "plate"]
        last_ac = 1
        for key in tiers:
            armor = ARMORS[key]
            self.assertLess(armor.ac_mod, last_ac, key)
            last_ac = armor.ac_mod
        self.assertEqual(ARMORS["plate"].str_req, 15)
        self.assertGreater(ARMORS["scale"].str_req, 0)

    def test_heavy_armor_below_strength_worsens_ac(self):
        game = Game(seed=2)
        game.start_new_game("varazslo", seed=2)
        player = game.player
        player.equip("plate")
        self.assertGreater(player.armor_strength_penalty(), 0)
        base = player.ac_parts()["armor"]
        player.stats["STR"] = 18
        self.assertLess(player.ac_parts()["armor"], base)

    def test_every_item_has_its_own_mesh(self):
        from game.render3d.models import _BUILDERS
        for table in (WEAPONS, ARMORS, SHIELDS):
            for key in table:
                model = item_visual(key)
                self.assertIn(model, _BUILDERS, key)
                mesh = _BUILDERS[model](WEAPONS[key].color
                                        if key in WEAPONS else table[key].color, None)
                self.assertGreater(len(mesh.faces), 0, key)


class TestDoorsAndPrison(unittest.TestCase):
    def _door(self, game):
        for ty in range(game.level.h):
            for tx in range(game.level.w):
                if game.level.tile(tx, ty) == DOOR:
                    return tx, ty
        return None

    def test_doors_open_and_close_again(self):
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        tile = self._door(game)
        self.assertIsNotNone(tile)
        tx, ty = tile
        game.player.x, game.player.y = (tx + 0.5) * TILE, (ty + 1.5) * TILE
        self.assertTrue(game._toggle_nearby_door())
        self.assertIn(tile, game.level.opened_doors)
        game.player.x, game.player.y = (tx + 0.5) * TILE, (ty + 1.5) * TILE
        self.assertTrue(game._toggle_nearby_door())
        self.assertNotIn(tile, game.level.opened_doors)
        # A closed door blocks sight again; the opened one does not.
        self.assertTrue(game.level.blocks_sight(tx, ty))

    def test_open_door_leaf_is_rotated_a_full_90_degrees(self):
        from game.render3d.models import build_model
        closed = build_model("door")
        opened = build_model("door_open")
        # The closed leaf fills the doorway (wide in X, thin in Y).
        closed_x = [v[0] for v in closed.vertices]
        closed_y = [v[1] for v in closed.vertices]
        self.assertGreater(max(closed_x) - min(closed_x), 0.6)
        self.assertLess(max(closed_y) - min(closed_y), 0.6)
        # The opened leaf stands perpendicular: thin in X, long in Y, hinged
        # on the right jamb (+X side of the frame).
        leaf = [v for v in opened.vertices if v[0] > 0.30]
        self.assertTrue(leaf)
        leaf_x = [v[0] for v in leaf]
        leaf_y = [v[1] for v in leaf]
        self.assertLess(max(leaf_x) - min(leaf_x), 0.25)
        self.assertGreater(max(leaf_y) - min(leaf_y), 0.6)
        self.assertGreaterEqual(min(leaf_x), 0.30)

    def test_prison_has_hanging_skeletons_and_small_torches(self):
        for floor in range(6, 11):
            level = DungeonGenerator(seed=4242).generate(floor)
            self.assertTrue(level.small_torches, floor)
            self.assertGreaterEqual(len(level.hanging_skeletons), 1, floor)
        sewer = DungeonGenerator(seed=4242).generate(2)
        self.assertFalse(sewer.small_torches)
        self.assertEqual(sewer.hanging_skeletons, [])


class TestSpecialLevels(unittest.TestCase):
    def test_lush_and_oversized_rates(self):
        lush = big = total = 0
        for seed in range(40):
            generator = DungeonGenerator(seed=9000 + seed)
            for floor in range(1, 27):
                level = generator.generate(floor)
                total += 1
                lush += bool(level.lush)
                big += level.room_scale > 1.0
        self.assertGreater(lush / total, 0.06)
        self.assertLess(lush / total, 0.15)
        self.assertGreater(big / total, 0.02)
        self.assertLess(big / total, 0.08)

    def test_lush_floor_renders_extra_greenery(self):
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        counts = {}
        for floor in range(1, 27):
            game.load_floor(floor, intro=False)
            game.draw()
            kinds = [face.kind for face in game.renderer._static]
            if game.level.lush:
                counts.setdefault("lush", kinds.count("plant"))
            else:
                counts.setdefault("normal", kinds.count("plant"))
            if "lush" in counts and "normal" in counts:
                break
        self.assertIn("lush", counts)
        self.assertIn("normal", counts)
        self.assertGreater(counts["lush"], counts["normal"])


class TestShop(unittest.TestCase):
    def test_shops_exist_only_on_6_11_16_21(self):
        for seed in (4242, 77):
            generator = DungeonGenerator(seed=seed)
            floors = [floor for floor in range(1, 27)
                      if getattr(generator.generate(floor), "shop", None)]
            self.assertEqual(floors, [6, 11, 16, 21], seed)

    def test_shop_stock_is_varied_and_priced(self):
        level = DungeonGenerator(seed=4242).generate(6)
        stock = level.shop["stock"]
        self.assertGreaterEqual(len(stock), 14)
        keys = [entry["key"] for entry in stock]
        # The counter deliberately keeps two bottles of each potion, but no
        # item is stocked more than twice and every gear piece is unique.
        for key in set(keys):
            self.assertLessEqual(keys.count(key), 2, key)
        gear = [key for key in keys
                if item_category(key) in ("weapon", "armor", "shield")]
        self.assertEqual(len(gear), len(set(gear)))
        for entry in stock:
            self.assertGreater(entry["price"], 0)
            self.assertFalse(entry["sold"])

    def test_walking_up_opens_the_shop_and_buying_works(self):
        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(6, intro=False)
        keeper = game.level.shop["keeper"]
        game.player.x, game.player.y = keeper[0] + 12, keeper[1]
        game._update_shop()
        self.assertTrue(game.shop_open)
        game.draw()
        self.assertTrue(game.hud.shop_rows)
        game.player.gold = 1000
        index = 0
        price = game.level.shop["stock"][index]["price"]
        self.assertTrue(game._shop_buy(index))
        self.assertTrue(game.level.shop["stock"][index]["sold"])
        self.assertEqual(game.player.gold, 1000 - price)

    def test_selling_a_backpack_item_pays_gold(self):
        game = Game(seed=11)
        game.start_new_game("harcos", seed=11)
        game.player.add_item("dagger")
        before = game.player.gold
        self.assertTrue(game._shop_sell("dagger"))
        self.assertGreater(game.player.gold, before)

    def test_sold_stock_survives_the_floor_snapshot(self):
        level = DungeonGenerator(seed=4242).generate(11)
        level.shop["stock"][0]["sold"] = True
        state = level.snapshot_state()
        fresh = DungeonGenerator(seed=4242).generate(11)
        fresh.apply_state(state)
        self.assertTrue(fresh.shop["stock"][0]["sold"])
        self.assertFalse(fresh.shop["stock"][1]["sold"])


if __name__ == "__main__":
    unittest.main()
