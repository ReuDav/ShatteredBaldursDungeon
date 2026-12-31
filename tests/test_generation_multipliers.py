"""The named multipliers of the generator and the telemetry they leave."""

import math
import os
import random
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.core import dungeon_generator as dg  # noqa: E402
from game.core.dungeon_generator import (  # noqa: E402
    DungeonGenerator, loot_scaled_amount, room_count_target,
)
from game.core.map_profiles import (  # noqa: E402
    ELITE_CHANCE, ENEMY_MULTIPLIER, LOOT_MULTIPLIER, RARE_VARIANT_CHANCE,
    ROOM_MULTIPLIER_RANGE, SPD_MOBS, SPD_ROOMS, SPECIAL_ENEMY_MULTIPLIER,
    spd_reference,
)
from game.data.zones import boss_for, zone_for  # noqa: E402


class TestNamedMultipliers(unittest.TestCase):
    def test_constants(self):
        # What 1.9.0 had, times the growth of 1.10.0.
        self.assertEqual(ROOM_MULTIPLIER_RANGE, (1.75 * 1.75, 2.0 * 2.0))
        self.assertAlmostEqual(LOOT_MULTIPLIER, 1.25 * 1.35)
        self.assertAlmostEqual(ENEMY_MULTIPLIER, 1.35 * 1.25)
        self.assertEqual(SPECIAL_ENEMY_MULTIPLIER, 1.25)
        self.assertEqual(dg.LOOT_MULTIPLIER, LOOT_MULTIPLIER)
        self.assertEqual(dg.ENEMY_MULTIPLIER, ENEMY_MULTIPLIER)

    def test_room_target_lies_between_the_two_multiples(self):
        for floor in (f for f in range(1, 25) if f % 5):
            base = spd_reference(SPD_ROOMS, floor)
            targets = {room_count_target(zone_for(floor), seed, floor) for seed in range(60)}
            self.assertGreaterEqual(min(targets), ROOM_MULTIPLIER_RANGE[0] * base)
            self.assertLessEqual(max(targets), ROOM_MULTIPLIER_RANGE[1] * base)
            self.assertGreaterEqual(len(targets), 2, floor)
            self.assertEqual(room_count_target(zone_for(floor), 5, floor),
                             room_count_target(zone_for(floor), 5, floor))

    def test_loot_scaled_amount_has_exact_expectation(self):
        rng = random.Random(1234)
        for base in (3, 2, 1):
            values = [loot_scaled_amount(base, rng) for _ in range(4000)]
            self.assertAlmostEqual(sum(values) / len(values), base * LOOT_MULTIPLIER, delta=0.05)
            self.assertLessEqual(max(values) - min(values), 1)
        self.assertEqual(loot_scaled_amount(0, rng), 0)
        self.assertEqual(loot_scaled_amount(2, rng, multiplier=1.0), 2)

    def test_special_enemy_chances_scale_by_their_own_multiplier(self):
        self.assertAlmostEqual(dg.scaled_elite_chance(), ELITE_CHANCE * 1.25)
        self.assertAlmostEqual(dg.scaled_rare_chance(), RARE_VARIANT_CHANCE * 1.25)
        self.assertEqual(dg.scaled_elite_chance(100.0), 1.0)
        self.assertEqual(dg.scaled_rare_chance(100.0), 1.0)

    def test_loot_deck_replay_stays_deterministic(self):
        first, second = DungeonGenerator(seed=7), DungeonGenerator(seed=7)
        for floor in (1, 7, 12, 21):
            self.assertEqual(first._floor_loot_deck(floor).snapshot(),
                             second._floor_loot_deck(floor).snapshot())
        for floor in (2, 8, 13):
            a, b = first.generate(floor), second.generate(floor)
            for name in ("rooms", "items", "chests", "entities"):
                self.assertEqual(len(getattr(a, name)), len(getattr(b, name)))


class TestGeneratorTelemetry(unittest.TestCase):
    def test_telemetry_fields_on_every_floor(self):
        generator = DungeonGenerator(seed=3)
        for floor in (1, 2, 5, 12, 15, 20, 25, 26):
            level = generator.generate(floor)
            self.assertEqual(sorted(level.room_ids), list(range(1, len(level.rooms) + 1)))
            for enemy in level.entities:
                if getattr(enemy, "team", "") == "enemy" and not enemy.is_boss \
                        and not getattr(enemy, "is_crystal", False):
                    self.assertTrue(hasattr(enemy, "origin_room_id"))
            if boss_for(floor) is not None:
                # Boss floors carry 0 chests and 0 ground loot.
                self.assertEqual((level.chests, level.items, level.bone_piles), ([], [], []))
                self.assertEqual((level.scaled_loot_count, level.baseline_loot_count), (0, 0))
            elif not level.room_rule_exempt:
                base = spd_reference(SPD_ROOMS, floor)
                self.assertEqual(level.baseline_room_count, round(base))
                self.assertEqual(level.target_min_room_count, math.ceil(ROOM_MULTIPLIER_RANGE[0] * base))
                self.assertGreaterEqual(len(level.rooms), level.target_min_room_count)
                self.assertGreaterEqual(level.room_increase_pct, 200.0)
                self.assertEqual(level.scaled_loot_count, DungeonGenerator.loot_units(level))
                self.assertEqual(level.target_enemy_count // 1,
                                 level.target_enemy_count)
                self.assertAlmostEqual(level.target_enemy_count,
                                       ENEMY_MULTIPLIER * spd_reference(SPD_MOBS, floor), delta=1.0)


if __name__ == "__main__":
    unittest.main()
