"""Tests for the named 1.5x room / 1.25x loot / 1.25x special-enemy multipliers."""

import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.core import dungeon_generator as dg  # noqa: E402
from game.core.dungeon_generator import (  # noqa: E402
    ROOM_COUNT_RANGES, DungeonGenerator, loot_scaled_amount, room_count_target,
)
from game.core.map_profiles import (  # noqa: E402
    ELITE_CHANCE, LOOT_MULTIPLIER, RARE_VARIANT_CHANCE, ROOM_MULTIPLIER,
    SPECIAL_ENEMY_MULTIPLIER,
)
from game.data.zones import zone_for  # noqa: E402


class TestNamedMultipliers(unittest.TestCase):
    def test_constants_are_named_and_reexported(self):
        self.assertEqual(ROOM_MULTIPLIER, 1.5)
        self.assertEqual(LOOT_MULTIPLIER, 1.25)
        self.assertEqual(SPECIAL_ENEMY_MULTIPLIER, 1.25)
        self.assertEqual(dg.ROOM_MULTIPLIER, ROOM_MULTIPLIER)
        self.assertEqual(dg.LOOT_MULTIPLIER, LOOT_MULTIPLIER)
        self.assertEqual(dg.SPECIAL_ENEMY_MULTIPLIER, SPECIAL_ENEMY_MULTIPLIER)
        self.assertEqual(dg.ROOM_COUNT_FACTOR, (ROOM_MULTIPLIER, ROOM_MULTIPLIER))

    def test_room_target_is_fixed_half_up_and_clamped(self):
        for floor in range(1, 26):
            zone = zone_for(floor)
            low, high = ROOM_COUNT_RANGES[zone.key]
            expected = max(low, min(high, int(zone.room_count * 1.5 + 0.5)))
            self.assertEqual(room_count_target(zone, 1, floor), expected)
            # Seed independent: every seed gets the same scaled target.
            self.assertEqual(room_count_target(zone, 987654, floor), expected)
        # Spot checks of the SPD reference counts.
        self.assertEqual(room_count_target(zone_for(1), 1, 1), 12)   # sewers 8 -> 12
        self.assertEqual(room_count_target(zone_for(6), 1, 6), 12)   # prison 8 -> 12
        self.assertEqual(room_count_target(zone_for(11), 1, 11), 17)  # caves 11 -> 17
        self.assertEqual(room_count_target(zone_for(16), 1, 16), 15)  # dwarven 10 -> 15
        self.assertEqual(room_count_target(zone_for(21), 1, 21), 17)  # hell 11 -> 17

    def test_loot_scaled_amount_has_exact_expectation(self):
        rng = random.Random(1234)
        values = [loot_scaled_amount(3, rng) for _ in range(4000)]
        self.assertTrue(set(values) <= {3, 4})
        self.assertAlmostEqual(sum(values) / len(values), 3.75, delta=0.05)
        values = [loot_scaled_amount(2, rng) for _ in range(4000)]
        self.assertTrue(set(values) <= {2, 3})
        self.assertAlmostEqual(sum(values) / len(values), 2.5, delta=0.05)
        values = [loot_scaled_amount(1, rng) for _ in range(4000)]
        self.assertTrue(set(values) <= {1, 2})
        self.assertAlmostEqual(sum(values) / len(values), 1.25, delta=0.05)
        self.assertEqual(loot_scaled_amount(0, rng), 0)
        self.assertEqual(loot_scaled_amount(2, rng, multiplier=1.0), 2)

    def test_special_enemy_chances_scale_by_their_own_multiplier(self):
        self.assertAlmostEqual(dg.scaled_elite_chance(), ELITE_CHANCE * 1.25)
        self.assertAlmostEqual(dg.scaled_elite_chance(), 0.15)
        self.assertAlmostEqual(dg.scaled_rare_chance(), RARE_VARIANT_CHANCE * 1.25)
        self.assertAlmostEqual(dg.scaled_rare_chance(), 0.025)
        # Deliberately decoupled from ROOM_MULTIPLIER: a 1.5x chance would be
        # 0.18 / 0.03, which is not what the special-enemy knob asks for.
        self.assertLess(dg.scaled_elite_chance(),
                        min(1.0, ELITE_CHANCE * ROOM_MULTIPLIER))
        self.assertLess(dg.scaled_rare_chance(),
                        min(1.0, RARE_VARIANT_CHANCE * ROOM_MULTIPLIER))
        self.assertEqual(dg.scaled_elite_chance(100.0), 1.0)
        self.assertEqual(dg.scaled_rare_chance(100.0), 1.0)

    def test_loot_deck_replay_stays_deterministic(self):
        first = DungeonGenerator(seed=7)
        second = DungeonGenerator(seed=7)
        for floor in (1, 7, 12, 21):
            self.assertEqual(first._floor_loot_deck(floor).snapshot(),
                             second._floor_loot_deck(floor).snapshot())
        levels_a = [DungeonGenerator(seed=7).generate(floor) for floor in (2, 8, 13)]
        levels_b = [DungeonGenerator(seed=7).generate(floor) for floor in (2, 8, 13)]
        for level_a, level_b in zip(levels_a, levels_b):
            self.assertEqual(len(level_a.rooms), len(level_b.rooms))
            self.assertEqual(len(level_a.items), len(level_b.items))
            self.assertEqual(len(level_a.chests), len(level_b.chests))
            self.assertEqual(len(level_a.entities), len(level_b.entities))

    def test_generated_rooms_and_special_enemies_match_scaled_budget(self):
        floors = (2, 3, 7, 8, 12, 13)
        seeds = range(1, 6)
        rooms_total = base_total = 0
        enemies_total = special_total = 0
        for seed in seeds:
            generator = DungeonGenerator(seed=seed)
            for floor in floors:
                level = generator.generate(floor)
                rooms_total += len(level.rooms)
                base_total += level.zone.room_count
                enemies = [e for e in level.entities
                           if getattr(e, "team", "") == "enemy"
                           and getattr(e, "alive", True)]
                enemies_total += len(enemies)
                special_total += sum(
                    1 for e in enemies
                    if getattr(e, "elite", False) or getattr(e, "rare_variant", False))
        # Rooms: 1.5x target plus the occasional extra vault/shop chamber.
        rooms_ratio = rooms_total / base_total
        self.assertGreaterEqual(rooms_ratio, 1.42)
        self.assertLessEqual(rooms_ratio, 1.68)
        # Special enemies: observed rate matches elite 0.15 + rare 0.025 of the
        # remaining 0.85 (~17.1% of all monsters), well above the old 13.8%.
        rate = special_total / max(1, enemies_total)
        expected = dg.scaled_elite_chance() + (
            1.0 - dg.scaled_elite_chance()) * dg.scaled_rare_chance()
        self.assertAlmostEqual(rate, expected, delta=0.06)
        self.assertGreater(rate, ELITE_CHANCE + (1 - ELITE_CHANCE) * RARE_VARIANT_CHANCE)


if __name__ == "__main__":
    unittest.main()
