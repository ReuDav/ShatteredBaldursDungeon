"""Focused regression tests for throwing and consumable timing.

These cover the behaviour added for the quick bar update:
* a throwing weapon leaves the pack and flies as its own item model,
* it lands where it was aimed and can be picked up again,
* every landed hit wears it down, and the last hit breaks it,
* food and potions share a 2 second cooldown,
* harmful draughts are drunk once while unknown, then become thrown area
  attacks which also hurt the hero.
"""

import math
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.combat_engine import CombatEngine  # noqa: E402
from game.core.combat_log import CombatLog  # noqa: E402
from game.core.entities import Monster  # noqa: E402
from game.core.player import Player  # noqa: E402
from game.core.world import FLOOR, WALL, WATER, Level  # noqa: E402
from game.data.items import WEAPONS  # noqa: E402
from game.data.zones import zone_for  # noqa: E402


def open_level():
    """A 24x24 walled room with a wide, monster-free floor."""
    tiles = [[WALL for _ in range(24)] for _ in range(24)]
    for y in range(6, 18):
        for x in range(3, 21):
            tiles[y][x] = FLOOR
    return Level(1, zone_for(1), tiles, [], (5 * TILE, 10 * TILE),
                 (18 * TILE, 10 * TILE), 1)


def fresh_engine(seed=7):
    level = open_level()
    player = Player(*level.start)
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine


def stationary_dummy(engine, x, y):
    monster = Monster(x, y, name="Gyakorlóbábú", team="enemy", max_hp=9999,
                      ac=10, thac0=20, attack=None, ai_kind="stationary",
                      sprite="dummy")
    engine.level.entities.append(monster)
    return monster


def advance_until_landed(engine):
    for _ in range(80):
        engine.update(0.02)
        if not engine.projectiles:
            return True
    return False


def pick_up_landed(game):
    """Stand the hero on the thrown weapon on the floor and reclaim it."""
    item = next(item for item in game.level.items if item.dropped)
    game.player.x, game.player.y = item.x, item.y
    assert game._pickup_dropped_nearby(), "a földön fekvő fegyvert nem vette fel"
    assert item not in game.level.items, "a felvett fegyver a földön maradt"
    return item


class TestThrownWeaponFlight(unittest.TestCase):
    def test_throw_uses_the_item_model_and_leaves_the_pack(self):
        _level, player, engine = fresh_engine()
        player.add_item("dart", 1)
        before = player.item_count("dart")
        target = (player.x + 4 * TILE, player.y)
        self.assertTrue(engine.throw_weapon("dart", target))

        self.assertEqual(player.item_count("dart"), before - 1)
        self.assertEqual(len(engine.projectiles), 1)
        projectile = engine.projectiles[0]
        self.assertEqual(projectile.model_key, "dart")
        self.assertAlmostEqual(projectile.limit, 4 * TILE, delta=1.0)

    def test_throw_lands_at_the_aim_point_and_stays_there(self):
        level, player, engine = fresh_engine()
        player.add_item("dart", 1)
        target = (player.x + 4 * TILE, player.y)
        self.assertTrue(engine.throw_weapon("dart", target))
        self.assertTrue(advance_until_landed(engine))

        landed = [item for item in level.items if item.key == "dart"]
        self.assertEqual(len(landed), 1)
        self.assertTrue(landed[0].dropped)
        self.assertLessEqual(math.hypot(landed[0].x - target[0],
                                        landed[0].y - target[1]), TILE)
        # A clean floor throw costs no durability: only hits wear it down.
        self.assertEqual(player.thrown_uses.get("dart"), WEAPONS["dart"].durability)

    def test_the_landed_weapon_can_be_picked_back_up_and_thrown_again(self):
        from game.game import Game

        game = Game(seed=41)
        game.start_new_game("harcos", seed=41)
        game.level.entities = [e for e in game.level.entities if e is game.player]
        player = game.player
        player.add_item("dart", 1)
        target = (player.x + 4 * TILE, player.y)
        self.assertTrue(game.engine.throw_weapon("dart", target))
        self.assertTrue(advance_until_landed(game.engine))

        pick_up_landed(game)
        self.assertEqual(player.item_count("dart"), 1)
        # The reclaimed copy is a real weapon again, not just a backpack entry.
        self.assertTrue(game.engine.throw_weapon("dart", target))
        self.assertEqual(player.item_count("dart"), 0)

    def test_a_picked_up_weapon_keeps_the_hits_it_has_left(self):
        from game.game import Game

        game = Game(seed=43)
        game.start_new_game("harcos", seed=43)
        player = game.player
        game.level.entities = [e for e in game.level.entities if e is player]
        tx, ty = int(player.x // TILE), int(player.y // TILE)
        for x in range(tx - 1, tx + 6):         # a clear lane on any layout
            for y in range(ty - 1, ty + 2):
                game.level.tiles[y][x] = FLOOR
        game.level.solid_props.clear()
        start = (player.x, player.y)
        dummy = stationary_dummy(game.engine, player.x + 3 * TILE, player.y)
        durability = WEAPONS["dart"].durability
        player.add_item("dart", 1)

        for remaining in range(durability - 1, 0, -1):
            player.x, player.y = start
            self.assertTrue(game.engine.throw_weapon("dart", (dummy.x, dummy.y)))
            self.assertTrue(advance_until_landed(game.engine))
            pick_up_landed(game)
            # Reclaiming the dart keeps its remaining hits; it never resets.
            self.assertEqual(player.thrown_uses.get("dart"), remaining)

        # The last hit breaks it: nothing lands and the budget is gone.
        player.x, player.y = start
        self.assertTrue(game.engine.throw_weapon("dart", (dummy.x, dummy.y)))
        self.assertTrue(advance_until_landed(game.engine))
        self.assertIsNone(player.thrown_uses.get("dart"))
        # Only the thrown copy matters here: the floor may already hold a
        # generated dart that was never in the air.
        self.assertEqual([item for item in game.level.items
                          if item.key == "dart" and item.dropped], [])
        self.assertIn("eltört", " ".join(entry.text.lower()
                                         for entry in game.engine.log.entries))

    def test_quick_slot_throw_does_not_equip_the_weapon(self):
        from game.game import Game

        game = Game(seed=123)
        game.start_new_game("harcos", seed=123)
        game.player.add_item("dart", 2)
        game.player.quick_slots[0] = "dart"
        equipped_before = game.player.weapon_key
        before = game.player.item_count("dart")
        game.mouse_pos = (0.0, 0.0)
        game._use_quick_slot(0)

        self.assertEqual(game.player.weapon_key, equipped_before)
        self.assertEqual(game.player.item_count("dart"), before - 1)
        self.assertTrue(any(projectile.model_key == "dart"
                            for projectile in game.engine.projectiles))


class TestThrownWeaponDurability(unittest.TestCase):
    def test_a_landed_hit_wears_the_weapon_down(self):
        _level, player, engine = fresh_engine(seed=11)
        dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
        player.add_item("dart", 1)
        self.assertTrue(engine.throw_weapon("dart", (dummy.x, dummy.y)))
        self.assertTrue(advance_until_landed(engine))

        self.assertLess(dummy.hp, dummy.max_hp)
        self.assertEqual(player.thrown_uses.get("dart"),
                         WEAPONS["dart"].durability - 1)

    def test_the_weapon_breaks_on_the_last_hit_and_is_not_dropped(self):
        level, player, engine = fresh_engine(seed=13)
        dummy = stationary_dummy(engine, player.x + 3 * TILE, player.y)
        durability = WEAPONS["dart"].durability

        for _ in range(durability):
            player.add_item("dart", 1)
            self.assertTrue(engine.throw_weapon("dart", (dummy.x, dummy.y)))
            self.assertTrue(advance_until_landed(engine))

        self.assertIsNone(player.thrown_uses.get("dart"))
        # The earlier throws are lying on the floor; the breaking hit leaves
        # no extra dart behind.
        self.assertEqual(sum(1 for item in level.items if item.key == "dart"),
                         durability - 1)
        self.assertIn("eltört", " ".join(entry.text.lower()
                                         for entry in engine.log.entries))


class TestConsumableCooldown(unittest.TestCase):
    def test_food_has_a_two_second_cooldown(self):
        _level, player, engine = fresh_engine(seed=17)
        player.add_item("bread", 3)
        before = player.item_count("bread")
        self.assertTrue(engine.use_item("bread"))
        self.assertEqual(player.item_count("bread"), before - 1)
        self.assertAlmostEqual(player.use_cooldown, 2.0)

        # The second bite is refused before anything is consumed.
        self.assertFalse(engine.use_item("bread"))
        self.assertEqual(player.item_count("bread"), before - 1)

        player.tick_cooldowns(1.99)
        self.assertFalse(engine.use_item("bread"))
        player.tick_cooldowns(0.02)
        # The same food may be eaten again once the wait has passed.
        self.assertTrue(engine.use_item("bread"))
        self.assertEqual(player.item_count("bread"), before - 2)
        player.tick_cooldowns(2.0)
        player.add_item("meat", 1)
        self.assertTrue(engine.use_item("meat"))

    def test_food_and_potion_share_the_same_cooldown(self):
        _level, player, engine = fresh_engine(seed=19)
        player.add_item("bread", 2)
        player.add_item("heal_potion", 2)
        player.hp = 1
        self.assertTrue(engine.use_item("bread"))
        hp_after_bread = player.hp
        potions = player.item_count("heal_potion")

        self.assertFalse(engine.use_item("heal_potion"))
        self.assertEqual(player.item_count("heal_potion"), potions)
        self.assertEqual(player.hp, hp_after_bread)

        player.tick_cooldowns(2.0)
        self.assertTrue(engine.use_item("heal_potion"))
        self.assertGreater(player.hp, hp_after_bread)
        self.assertEqual(player.item_count("heal_potion"), potions - 1)

    def test_known_harmful_use_does_not_start_the_cooldown(self):
        _level, player, engine = fresh_engine(seed=23)
        player.add_item("toxic_gas", 1)
        player.identified_potions.add("toxic_gas")
        self.assertFalse(engine.use_item("toxic_gas"))
        self.assertEqual(player.use_cooldown, 0.0)


class TestUnknownHarmfulDraughts(unittest.TestCase):
    def test_an_unknown_draught_is_drunk_identified_and_takes_effect(self):
        expected = {"liquid_flame": "burn", "toxic_gas": "poison",
                    "corrosive_gas": "corrosion", "paralytic_gas": "stun"}
        for key, status in expected.items():
            _level, player, engine = fresh_engine(seed=29)
            player.add_item(key, 2)
            self.assertNotIn(key, player.identified_potions)
            self.assertTrue(engine.use_item(key))
            self.assertEqual(player.item_count(key), 1)
            self.assertIn(key, player.identified_potions)
            self.assertTrue(player.statuses.has(status), key)
            player.tick_cooldowns(2.0)
            # Once known, it is throw-only again; a second use is refused.
            self.assertFalse(engine.use_item(key))
            self.assertEqual(player.item_count(key), 1)

    def test_unknown_fire_draught_burns_for_ten_seconds_and_water_stops_it(self):
        level, player, engine = fresh_engine(seed=41)
        player.add_item("liquid_flame", 1)
        self.assertTrue(engine.use_item("liquid_flame"))
        burn = player.statuses.get("burn")
        self.assertIsNotNone(burn)
        self.assertAlmostEqual(burn.duration, 10.0)
        # Step onto a water tile: the washable burn is extinguished.
        level.tiles[int(player.y // TILE)][int(player.x // TILE)] = WATER
        engine.update(0.05)
        self.assertFalse(player.statuses.has("burn"))

    def test_throwing_an_unknown_bottle_is_refused_without_consuming_it(self):
        _level, player, engine = fresh_engine(seed=43)
        player.add_item("corrosive_gas", 1)
        self.assertFalse(engine.throw_potion("corrosive_gas", player.x, player.y))
        self.assertEqual(player.item_count("corrosive_gas"), 1)


class TestHarmfulPotionThrowing(unittest.TestCase):
    def test_known_harmful_potions_become_thrown_areas(self):
        _level, player, engine = fresh_engine(seed=29)
        expected = {
            "liquid_flame": ("fire", (2.0, 3.0)),
            "paralytic_gas": ("paralytic", None),
            "toxic_gas": ("toxic", (9.0, 11.0)),
            "corrosive_gas": ("corrosive", (7.0, 9.0)),
        }
        for key, (kind, life_range) in expected.items():
            player.add_item(key, 1)
            player.identified_potions.add(key)
            before = player.item_count(key)
            self.assertFalse(engine.use_item(key))
            self.assertEqual(player.item_count(key), before)
            target = (player.x + 5 * TILE, player.y + 3 * TILE)
            self.assertTrue(engine.throw_potion(key, *target))
            self.assertEqual(player.item_count(key), before - 1)
            effect = engine.ground_effects[-1]
            self.assertEqual(effect["kind"], kind)
            if life_range is not None:
                self.assertTrue(life_range[0] <= effect["life"] <= life_range[1])
            self.assertAlmostEqual(effect["x"], target[0])
            self.assertAlmostEqual(effect["y"], target[1])

    def test_the_hero_is_hurt_by_their_own_cloud_and_poisoned_on_leaving(self):
        _level, player, engine = fresh_engine(seed=31)
        player.add_item("toxic_gas", 1)
        player.identified_potions.add("toxic_gas")
        hp_before = player.hp
        self.assertTrue(engine.throw_potion("toxic_gas", player.x, player.y))

        for _ in range(40):
            engine.update(0.05)
            if player.hp < hp_before:
                break
        self.assertLess(player.hp, hp_before)
        poison = player.statuses.get("poison")
        self.assertIsNotNone(poison)
        self.assertAlmostEqual(poison.duration, 10.0)
        self.assertGreater(poison.remaining, 9.3)

        # Step well outside the cloud: the lingering poison is capped at 3 s.
        player.x += 10 * TILE
        engine.update(0.05)
        self.assertTrue(player.statuses.has("poison"))
        poison = player.statuses.get("poison")
        self.assertLessEqual(poison.remaining, 3.05)
        self.assertGreaterEqual(poison.remaining, 2.8)

    def test_corrosive_cloud_also_hurts_and_leaves_short_corrosion(self):
        _level, player, engine = fresh_engine(seed=33)
        player.add_item("corrosive_gas", 1)
        player.identified_potions.add("corrosive_gas")
        hp_before = player.hp
        self.assertTrue(engine.throw_potion("corrosive_gas", player.x, player.y))
        for _ in range(40):
            engine.update(0.05)
            if player.hp < hp_before:
                break
        self.assertLess(player.hp, hp_before)
        self.assertTrue(player.statuses.has("corrosion"))
        player.x += 10 * TILE
        engine.update(0.05)
        corrosion = player.statuses.get("corrosion")
        self.assertIsNotNone(corrosion)
        self.assertLessEqual(corrosion.remaining, 3.05)

    def test_no_log_line_reports_a_target_count(self):
        _level, player, engine = fresh_engine(seed=37)
        player.add_item("liquid_flame", 1)
        player.identified_potions.add("liquid_flame")
        target = (player.x + 4 * TILE, player.y)
        stationary_dummy(engine, target[0], target[1] - 20)
        stationary_dummy(engine, target[0], target[1] + 20)
        self.assertTrue(engine.throw_potion("liquid_flame", *target))
        text = " ".join(entry.text.lower() for entry in engine.log.entries)
        self.assertNotRegex(text, r"\d+\s*(?:ellenfél|ellenség|élőlény)")


if __name__ == "__main__":
    unittest.main()
