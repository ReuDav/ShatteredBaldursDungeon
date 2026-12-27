"""Tests for the 2.75x room / 1.35x loot / 1.55x enemy generator rules."""

import math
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
    ELITE_CHANCE, ENEMY_MULTIPLIER, LOOT_MULTIPLIER, RARE_VARIANT_CHANCE,
    ROOM_EXTRA_COMPENSATION, ROOM_MULTIPLIER, SPECIAL_ENEMY_MULTIPLIER,
)
from game.data.zones import boss_for, zone_for  # noqa: E402


class TestNamedMultipliers(unittest.TestCase):
    def test_constants_are_named_and_reexported(self):
        self.assertEqual(ROOM_MULTIPLIER, 2.75)
        self.assertEqual(ROOM_EXTRA_COMPENSATION, 0.0)
        self.assertEqual(LOOT_MULTIPLIER, 1.35)
        self.assertEqual(ENEMY_MULTIPLIER, 1.55)
        self.assertEqual(SPECIAL_ENEMY_MULTIPLIER, 1.25)
        self.assertEqual(dg.ROOM_MULTIPLIER, ROOM_MULTIPLIER)
        self.assertEqual(dg.LOOT_MULTIPLIER, LOOT_MULTIPLIER)
        self.assertEqual(dg.ENEMY_MULTIPLIER, ENEMY_MULTIPLIER)
        self.assertEqual(dg.SPECIAL_ENEMY_MULTIPLIER, SPECIAL_ENEMY_MULTIPLIER)
        self.assertEqual(dg.ROOM_COUNT_FACTOR, (ROOM_MULTIPLIER, ROOM_MULTIPLIER))

    def test_room_target_is_ceil_of_baseline_times_2_75_and_clamped(self):
        for floor in range(1, 26):
            zone = zone_for(floor)
            low, high = ROOM_COUNT_RANGES[zone.key]
            expected = max(low, min(high, int(math.ceil(zone.room_count * 2.75))))
            self.assertEqual(room_count_target(zone, 1, floor), expected)
            # Seed independent: every seed gets the same scaled target.
            self.assertEqual(room_count_target(zone, 987654, floor), expected)
        # +175% room count: ceil(baseline * 2.75).
        self.assertEqual(room_count_target(zone_for(1), 1, 1), 22)   # sewers 8
        self.assertEqual(room_count_target(zone_for(6), 1, 6), 22)   # prison 8
        self.assertEqual(room_count_target(zone_for(11), 1, 11), 31)  # caves 11
        self.assertEqual(room_count_target(zone_for(16), 1, 16), 28)  # dwarven 10
        self.assertEqual(room_count_target(zone_for(21), 1, 21), 31)  # hell 11

    def test_loot_scaled_amount_has_exact_expectation(self):
        rng = random.Random(1234)
        values = [loot_scaled_amount(3, rng) for _ in range(4000)]
        self.assertTrue(set(values) <= {4, 5})
        self.assertAlmostEqual(sum(values) / len(values), 4.05, delta=0.05)
        values = [loot_scaled_amount(2, rng) for _ in range(4000)]
        self.assertTrue(set(values) <= {2, 3})
        self.assertAlmostEqual(sum(values) / len(values), 2.70, delta=0.05)
        values = [loot_scaled_amount(1, rng) for _ in range(4000)]
        self.assertTrue(set(values) <= {1, 2})
        self.assertAlmostEqual(sum(values) / len(values), 1.35, delta=0.05)
        self.assertEqual(loot_scaled_amount(0, rng), 0)
        self.assertEqual(loot_scaled_amount(2, rng, multiplier=1.0), 2)

    def test_special_enemy_chances_scale_by_their_own_multiplier(self):
        self.assertAlmostEqual(dg.scaled_elite_chance(), ELITE_CHANCE * 1.25)
        self.assertAlmostEqual(dg.scaled_elite_chance(), 0.15)
        self.assertAlmostEqual(dg.scaled_rare_chance(), RARE_VARIANT_CHANCE * 1.25)
        self.assertAlmostEqual(dg.scaled_rare_chance(), 0.025)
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


class TestGeneratorTelemetry(unittest.TestCase):
    def test_telemetry_fields_on_every_floor(self):
        generator = DungeonGenerator(seed=3)
        for floor in (1, 2, 5, 12, 15, 20, 25, 26):
            level = generator.generate(floor)
            zone = zone_for(floor)
            boss = boss_for(floor) is not None
            self.assertEqual(level.baseline_room_count, zone.room_count)
            self.assertEqual(level.target_min_room_count,
                             max(ROOM_COUNT_RANGES[zone.key][0],
                                 min(ROOM_COUNT_RANGES[zone.key][1],
                                     math.ceil(zone.room_count * 2.75))))
            self.assertTrue(hasattr(level, "room_increase_pct"))
            self.assertEqual(len(level.room_ids), len(level.rooms))
            self.assertEqual(sorted(level.room_ids),
                             list(range(1, len(level.rooms) + 1)))
            self.assertTrue(all(room.room_id >= 1 for room in level.rooms))
            self.assertTrue(hasattr(level, "baseline_loot_count"))
            self.assertTrue(hasattr(level, "scaled_loot_count"))
            self.assertTrue(hasattr(level, "baseline_enemy_count"))
            self.assertTrue(hasattr(level, "scaled_enemy_count"))
            for enemy in level.entities:
                if (getattr(enemy, "team", "") == "enemy"
                        and not getattr(enemy, "is_boss", False)
                        and not getattr(enemy, "is_crystal", False)
                        and getattr(enemy, "alive", True)):
                    self.assertTrue(hasattr(enemy, "origin_room_id"))
                    self.assertTrue(hasattr(enemy, "spawn_x"))
                    self.assertTrue(hasattr(enemy, "spawn_y"))
            if boss:
                # Hard override: boss floors carry 0 chests and 0 ground loot.
                self.assertEqual(len(level.chests), 0, f"floor {floor}")
                self.assertEqual(len(level.items), 0, f"floor {floor}")
                self.assertEqual(len(level.bone_piles), 0, f"floor {floor}")
                self.assertEqual(level.scaled_loot_count, 0)
                self.assertEqual(level.baseline_loot_count, 0)
            elif not level.room_rule_exempt:
                # Standard floors: hard minimum ceil(baseline * 2.75).
                self.assertGreaterEqual(len(level.rooms),
                                        level.target_min_room_count,
                                        f"floor {floor}")
                self.assertGreaterEqual(level.room_increase_pct, 175.0)
                self.assertGreater(level.scaled_loot_count, 0)
                ratio = level.scaled_loot_count / max(1, level.baseline_loot_count)
                self.assertGreater(ratio, 1.20)
                self.assertLess(ratio, 1.50)

    def test_generated_rooms_loot_and_enemies_match_scaled_budget(self):
        floors = (2, 3, 7, 8, 12, 13)
        seeds = range(1, 6)
        rooms_total = base_total = 0
        loot_scaled = loot_base = 0
        enemies_total = enemy_base = 0
        enemies_budget = 0
        special_total = 0
        for seed in seeds:
            generator = DungeonGenerator(seed=seed)
            for floor in floors:
                level = generator.generate(floor)
                rooms_total += len(level.rooms)
                base_total += level.zone.room_count
                self.assertGreaterEqual(len(level.rooms),
                                        level.target_min_room_count)
                loot_scaled += level.scaled_loot_count
                loot_base += level.baseline_loot_count
                enemies = [e for e in level.entities
                           if getattr(e, "team", "") == "enemy"
                           and getattr(e, "alive", True)
                           and not getattr(e, "is_boss", False)]
                enemies_total += len(enemies)
                enemy_base += level.baseline_enemy_count
                enemies_budget += level.target_enemy_count
                special_total += sum(
                    1 for e in enemies
                    if getattr(e, "elite", False) or getattr(e, "rare_variant", False))
                self.assertGreaterEqual(len(enemies),
                                        int(math.floor(0.9 * level.baseline_enemy_count * 1.55)))
        # Rooms: at least +175% (>= 2.75x) on every seed.
        rooms_ratio = rooms_total / base_total
        self.assertGreaterEqual(rooms_ratio, 2.75)
        self.assertLessEqual(rooms_ratio, 3.6)
        # Loot: 1.35x baseline.
        self.assertAlmostEqual(loot_scaled / loot_base, 1.35, delta=0.06)
        # Enemies: 1.55x budget, realized at or above the 90% floor.
        self.assertAlmostEqual(enemies_budget / enemy_base, 1.55, delta=0.10)
        self.assertGreaterEqual(enemies_total / enemy_base, 1.45)
        rate = special_total / max(1, enemies_total)
        expected = dg.scaled_elite_chance() + (
            1.0 - dg.scaled_elite_chance()) * dg.scaled_rare_chance()
        self.assertAlmostEqual(rate, expected, delta=0.10)


if __name__ == "__main__":
    unittest.main()
