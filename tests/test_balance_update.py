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
from concurrent.futures import ProcessPoolExecutor

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE
from game.core.dungeon_generator import DungeonGenerator
from game.core.world import DOOR, Chest, FLOOR, WALL
from game.data.bestiary import make_mimic
from game.core.player import Player
from game.data.items import (
    ARMORS, SHIELDS, WEAPONS, gear_drop, item_category, item_display_name,
    item_name, item_sell_price, item_visual, split_upgrade,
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
    def test_spd_one_in_twenty_chests_are_flagged(self):
        # SPD 3.3.8 parity: the base Mimic chance is 1/20 (5%) per generated
        # chest.  The locked floor-key chest and the diamond chest are never
        # mimics, so the overall rate stays slightly below 5%.
        flagged = total = 0
        for seed in (31337, 4242, 77, 991, 5050, 808, 13, 2024, 64, 777, 1024, 55):
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                level = generator.generate(floor)
                total += len(level.chests)
                flagged += sum(1 for chest in level.chests if chest.mimic)
        self.assertGreater(total, 400)
        rate = flagged / total
        self.assertGreater(rate, 0.025)
        self.assertLess(rate, 0.09)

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

    def test_mimic_is_deep_scaled_and_drops_no_ground_only_item(self):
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
        # Ground-only rule: no Mimic may drop an upgrade scroll or strength
        # potion.  Its richer loot is other consumables and gear.
        self.assertNotIn("upgrade_scroll", keys)
        self.assertNotIn("strength_potion", keys)
        self.assertGreaterEqual(len(keys), 4)


class TestStrengthPotions(unittest.TestCase):
    def test_exactly_two_strength_potions_per_five_floor_region(self):
        # SPD parity (Dungeon.LimitedDrops.posNeeded): 2 Potions of Strength
        # per 5-floor region, spread over two floors of the region.
        from game.core.dungeon_generator import region_quota_plan
        generator = DungeonGenerator(seed=4242)
        for region in ((1, 5), (6, 10), (11, 15), (16, 20), (21, 25)):
            total = 0
            for floor in range(region[0], region[1] + 1):
                level = generator.generate(floor)
                on_floor = [item for item in level.items
                            if item.key == "strength_potion"]
                in_chests = sum(1 for chest in level.chests
                                for key in chest.loot if key == "strength_potion")
                self.assertEqual(in_chests, 0, f"floor {floor}")
                self.assertEqual(len(on_floor),
                                 region_quota_plan(4242, floor)["strength_potion"],
                                 f"floor {floor}")
                total += len(on_floor)
            self.assertEqual(total, 2, f"region {region}")

    def test_strength_draught_never_hides_behind_the_key_lock(self):
        from game.data.zones import boss_for
        for floor in (1, 2, 3, 5, 6, 7, 11, 26):
            level = DungeonGenerator(seed=4242).generate(floor)
            if boss_for(floor) is not None:
                self.assertEqual(level.chests, [], f"floor {floor}")
                self.assertEqual(level.items, [], f"floor {floor}")
                continue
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
        "boomerang": "Bumeráng", "light_hammer": "Harci kalapács",
        "wakizashi": "Vakizasi", "ninjato": "Nindzsató",
        "poisoned_throwing_knife": "Mérgezett hajítókés",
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
        self.assertEqual(ARMORS["plate"].str_req, 16)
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
        # Outside the prison only a crypt has shackled dead on its walls.
        crypt = sewer.special_rooms.get("crypt")
        for tx, ty in sewer.hanging_skeletons:
            self.assertIsNotNone(crypt)
            self.assertTrue(crypt.x - 1 <= tx <= crypt.x + crypt.w
                            and crypt.y - 1 <= ty <= crypt.y + crypt.h, (tx, ty))


def _special_floors(seed: int) -> tuple[int, int, int]:
    """(floors, lush ones, oversized ones) of one dungeon; runs in a worker."""
    generator = DungeonGenerator(seed=seed)
    levels = [generator.generate(floor) for floor in range(1, 27)]
    return len(levels), sum(bool(level.lush) for level in levels), sum(level.room_scale > 1.0 for level in levels)


class TestSpecialLevels(unittest.TestCase):
    def test_lush_and_oversized_rates(self):
        with ProcessPoolExecutor(4) as pool:
            rows = list(pool.map(_special_floors, range(9000, 9040)))
        total, lush, big = (sum(column) for column in zip(*rows))
        self.assertEqual(total, 40 * 26)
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


class TestGearIdentificationAndUpgradeTop(unittest.TestCase):
    def test_identifying_text_is_gone_and_gear_id_range_is_150_300(self):
        from game.ui import hud
        from game.data.spd_parity import GEAR_ID_MIN_STEPS, GEAR_ID_MAX_STEPS
        self.assertFalse(hasattr(hud, "IDENTIFYING_TEXT"))
        self.assertEqual((GEAR_ID_MIN_STEPS, GEAR_ID_MAX_STEPS), (150, 300))
        player = Player(0, 0, "harcos")
        key = "longsword+2"
        player.add_item(key, 1)
        self.assertTrue(player.equip(key))
        threshold = player.gear_id_threshold(key)
        self.assertGreaterEqual(threshold, 150)
        self.assertLessEqual(threshold, 300)
        self.assertNotIn("+2", item_display_name(key, player))
        player.tick_gear_identification(149)
        self.assertFalse(player.gear_fully_identified(key))
        player.tick_gear_identification(threshold - 149)
        self.assertTrue(player.gear_fully_identified(key))
        self.assertIn("+2", item_display_name(key, player))

    def test_cursed_and_plain_gear_are_identified_after_150_to_300_steps(self):
        from game.data.items import gear_visible_upgrade, with_curse
        from game.data.spd_parity import GEAR_ID_MIN_STEPS, GEAR_ID_MAX_STEPS
        cases = (("longsword+2", "leather+1"),
                 (with_curse("sword+1", 2), with_curse("leather+1", 1)))
        for weapon_key, armor_key in cases:
            player = Player(0, 0, "harcos")
            player.add_item(weapon_key, 1)
            player.add_item(armor_key, 1)
            self.assertEqual(player.equip(weapon_key), weapon_key)
            self.assertEqual(player.equip(armor_key), armor_key)
            for key in (weapon_key, armor_key):
                self.assertFalse(player.gear_fully_identified(key))
                threshold = player.gear_id_threshold(key)
                self.assertGreaterEqual(threshold, GEAR_ID_MIN_STEPS)
                self.assertLessEqual(threshold, GEAR_ID_MAX_STEPS)
            player.tick_gear_identification(GEAR_ID_MAX_STEPS)
            for key in (weapon_key, armor_key):
                self.assertTrue(player.gear_fully_identified(key))
                self.assertEqual(gear_visible_upgrade(key, player),
                                 split_upgrade(key)[1])
                self.assertIn(f"+{split_upgrade(key)[1]}",
                              item_display_name(key, player))

    def test_blue_background_disappears_after_full_identification(self):
        import pygame
        from game.data.items import gear_row_blue
        from game.ui.hud import HUD
        player = Player(0, 0, "harcos")
        key = "longsword+2"
        player.add_item(key, 1)
        self.assertTrue(player.equip(key))

        def sample():
            surface = pygame.Surface((160, 24))
            surface.fill((0, 0, 0))
            HUD._inventory_row_fill(
                surface, pygame.Rect(0, 0, 160, 24), 0, False, False, None,
                cursed=False, blue=gear_row_blue(key, player))
            return surface.get_at((40, 10))[:3]

        before = sample()
        self.assertGreater(before[2], before[0], "worn gear starts with blue wash")
        player.tick_gear_identification(player.gear_id_threshold(key))
        self.assertTrue(player.gear_fully_identified(key))
        after = sample()
        self.assertLess(after[2], 60, "identified gear must lose the blue wash")
        self.assertLessEqual(after[2], after[0])

    def test_scroll_of_upgrade_keeps_every_weapon_detail(self):
        from game.data.items import (
            enchantment_of, gear_visible_upgrade, with_curse,
            with_enchantment,
        )
        game = Game(seed=41)
        game.start_new_game("harcos", seed=41)
        player = game.player
        old = with_enchantment("longsword+2", "blazing")
        player.add_item(old, 1)
        self.assertEqual(player.equip(old), old)
        player.tick_gear_identification(300)
        self.assertTrue(player.gear_fully_identified(old))
        before_name = item_display_name(old, player)
        before_walk = player.gear_walk.get(old, 0.0)
        before_threshold = player.gear_id_threshold(old)
        player.add_item("upgrade_scroll", 1)
        game._apply_upgrade(("weapon", old))
        new = player.last_upgraded_key
        self.assertEqual(new, with_enchantment("longsword+3", "blazing"))
        self.assertEqual(player.weapon_key, new)
        self.assertEqual(player.weapon_upgrade(new), 3)
        self.assertEqual(enchantment_of(new).key, "blazing")
        self.assertTrue(player.gear_fully_identified(new))
        self.assertEqual(gear_visible_upgrade(new, player), 3)
        after_name = item_display_name(new, player)
        self.assertIn("+3", after_name)
        self.assertIn("Lángoló", after_name)
        self.assertEqual(after_name, before_name.replace("+2", "+3"))
        self.assertEqual(player.gear_walk.get(new, 0.0), before_walk)
        self.assertEqual(player.gear_id_threshold(new), before_threshold)
        self.assertEqual(player.gear_walk.get(new), player.gear_walk.get(new))
        # A cursed weapon keeps its curse, enchantment and known state too.
        cursed = with_curse(with_enchantment("sword+1", "shocking"), 2)
        player.add_item(cursed, 1)
        player.equip(cursed)
        player.tick_gear_identification(300)
        level = player.upgrade_weapon(cursed)
        upgraded = player.last_upgraded_key
        self.assertEqual(level, 2)
        self.assertEqual(upgraded, with_curse(with_enchantment("sword+2", "shocking"), 2))
        self.assertEqual(enchantment_of(upgraded).key, "shocking")
        self.assertTrue(player.gear_fully_identified(upgraded))
        self.assertIn("+2", item_display_name(upgraded, player))
        self.assertIn("átkozott -2", item_display_name(upgraded, player))
        # Armour upgraded by the scroll keeps its known state and full name.
        armor = player.armor_key
        before_armor = item_display_name(armor, player)
        player.add_item("upgrade_scroll", 1)
        game._apply_upgrade(("armor", armor))
        new_armor = player.last_upgraded_key
        self.assertEqual(player.armor_key, new_armor)
        self.assertTrue(player.gear_fully_identified(new_armor))
        self.assertIn("+1", item_display_name(new_armor, player))
        self.assertEqual(item_display_name(new_armor, player),
                         before_armor.replace("+", "+1") if "+" in before_armor
                         else before_armor + " +1")

    def test_last_upgraded_item_is_the_first_backpack_row(self):
        game = Game(seed=31)
        game.start_new_game("harcos", seed=31)
        player = game.player
        player.add_item("dagger+1", 1)
        player.add_item("upgrade_scroll", 1)
        player.add_item("greatsword", 1)     # better, yet it stays behind
        game._apply_upgrade(("weapon", "dagger+1"))
        upgraded = player.last_upgraded_key
        self.assertTrue(upgraded)
        game.show_inventory = True
        game.draw()
        weapon_keys = [key for _row, kind, key, _name in game.hud.inventory_rows
                       if kind == "weapon"]
        self.assertEqual(weapon_keys[0], upgraded)


if __name__ == "__main__":
    unittest.main()
