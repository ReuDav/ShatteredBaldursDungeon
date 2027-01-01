"""Boss halls, the final chamber and the merchant rooms.

Covers the guarantees the arena pass adds:

* no chasm on any boss floor,
* a hand-built, generous final hall with Yog-Dzewa always spawned and the two
  staircases far apart,
* a minimum size for every boss arena,
* boss-specific dressing (Goo water, Tengu traps, DM-300 pylons, the throne),
* merchant wares line the room edge at least 3 tiles from the keeper, with a
  biome floor style.
"""

import math
import unittest

from game.config import TILE
from game.core.dungeon_generator import DungeonGenerator
from game.core.world import CHASM, LAVA, WATER


class BossArenaTest(unittest.TestCase):
    SEEDS = (1, 4242, 777, 90210)

    def level(self, seed, floor):
        return DungeonGenerator(seed).generate(floor)

    def test_boss_floors_have_no_chasm_and_a_boss(self):
        for seed in self.SEEDS:
            for floor in (5, 10, 15, 20, 26):
                level = self.level(seed, floor)
                self.assertFalse(
                    any(CHASM in row for row in level.tiles),
                    f"chasm on boss floor {floor} (seed {seed})")
                if floor == 15:
                    # DM-300 spawns only after a blue crystal is seen.
                    self.assertIsNone(level.boss)
                    self.assertEqual(level.deferred_boss_key, "dm300")
                    self.assertTrue(level.boss_alive())
                else:
                    self.assertIsNotNone(level.boss, f"no boss on floor {floor}")
                    self.assertTrue(level.boss.alive)
                self.assertTrue(level.exit_locked)

    def test_boss_arena_minimum_size(self):
        for seed in self.SEEDS:
            for floor in (5, 10, 15):
                level = self.level(seed, floor)
                arena = level.arena_room
                self.assertIsNotNone(arena)
                self.assertGreaterEqual(arena.w, 15)
                self.assertGreaterEqual(arena.h, 11)

    def test_final_chamber_is_large_with_far_stairs(self):
        for seed in self.SEEDS:
            level = self.level(seed, 26)
            arena = level.arena_room
            self.assertIsNotNone(arena)
            self.assertGreaterEqual(arena.w, 40)
            self.assertGreaterEqual(arena.h, 26)
            distance = math.hypot(level.stairs[0] - level.stairs_up[0],
                                  level.stairs[1] - level.stairs_up[1]) / TILE
            self.assertGreaterEqual(distance, 25.0)
            boss = level.boss
            self.assertEqual(boss.boss_key, "yog_dzewa")
            self.assertTrue(level.can_stand(boss.x, boss.y, boss.radius))
            # The shrine dressing exists and the flanks carry lava.
            self.assertTrue(level.skull_pillars)
            self.assertTrue(level.dais)
            self.assertTrue(any(LAVA in row for row in level.tiles))

    def test_arena_dressing_by_boss(self):
        goo = self.level(4242, 5)
        self.assertTrue(any(WATER in row for row in goo.tiles),
                        "Goo arena needs water")
        self.assertTrue(goo.vegetation, "Goo arena needs grass")
        tengu = self.level(4242, 10)
        self.assertEqual(tengu.traps, [], "Tengu arena has zero traps")
        self.assertEqual(tengu.chests, [], "Tengu arena has zero chests")
        self.assertEqual([item.key for item in tengu.items], ["skull_key"],
                         "nothing but the key of Tengu's cell lies on his floor")
        dm = self.level(4242, 15)
        self.assertTrue(dm.pylons, "DM-300 arena needs corner pylons")
        king = self.level(4242, 20)
        self.assertIsNotNone(king.throne, "the Dwarf King needs his throne")

    def test_shop_wares_stay_three_to_five_tiles_away(self):
        for seed in self.SEEDS:
            for floor in (6, 11, 16, 21):
                level = self.level(seed, floor)
                self.assertIsNotNone(level.shop, f"no shop on floor {floor}")
                self.assertEqual(level.shop_style, level.zone.key)
                kx, ky = level.shop["keeper"]
                room = level.shop_room
                # Wares sit on the room edge, so the farthest legal spot is
                # the edge midpoint/corner distance of this room.
                max_distance = math.hypot(room.w / 2 + 0.5,
                                          room.h / 2 + 0.5) + 0.6
                for entry in level.shop["stock"]:
                    dx = entry["x"] - kx
                    dy = entry["y"] - ky
                    distance = math.hypot(dx, dy) / TILE
                    self.assertGreaterEqual(distance, 2.99,
                                            f"ware too close on {floor}/{seed}")
                    self.assertLessEqual(distance, max_distance,
                                         f"ware too far on {floor}/{seed}")
                    tx = int(entry["x"] // TILE)
                    ty = int(entry["y"] // TILE)
                    self.assertTrue(
                        tx in (room.x, room.x + room.w - 1)
                        or ty in (room.y, room.y + room.h - 1),
                        f"ware inside the room on {floor}/{seed}")
                self.assertGreaterEqual(level.shop_room.w, 6)


if __name__ == "__main__":
    unittest.main()
