"""Dungeon generator tests for all 26 floors."""

import unittest
from collections import deque

from game.config import TILE
from game.core.dungeon_generator import DungeonGenerator
from game.core.world import PILLAR, RUBBLE, WALL, WALKABLE
from game.data.zones import BOSS_FLOORS, ZONES, zone_for


def reachable(level, start, goal):
    sx, sy = int(start[0] // TILE), int(start[1] // TILE)
    gx, gy = int(goal[0] // TILE), int(goal[1] // TILE)
    seen = {(sx, sy)}
    queue = deque([(sx, sy)])
    while queue:
        x, y = queue.popleft()
        if (x, y) == (gx, gy):
            return True
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + ox, y + oy
            if (nx, ny) in seen or not level.in_bounds(nx, ny):
                continue
            if level.tile(nx, ny) in (WALL, PILLAR, RUBBLE):
                continue
            seen.add((nx, ny))
            queue.append((nx, ny))
    return False


class TestZones(unittest.TestCase):
    def test_zones_cover_all_floors(self):
        for floor in range(1, 27):
            zone = zone_for(floor)
            self.assertIn(floor, range(zone.start_floor, zone.end_floor + 1))
        self.assertEqual(zone_for(5).key, "sewers")
        self.assertEqual(zone_for(10).key, "prison")
        self.assertEqual(zone_for(15).key, "caves")
        self.assertEqual(zone_for(20).key, "dwarven")
        self.assertEqual(zone_for(26).key, "final")
        self.assertEqual(len(ZONES), 6)


class TestGeneration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gen = DungeonGenerator(seed=4242)
        cls.levels = {floor: cls.gen.generate(floor) for floor in range(1, 27)}

    def test_floor_size_and_tiles(self):
        for floor, level in self.levels.items():
            self.assertEqual(level.floor, floor)
            self.assertEqual(len(level.tiles), level.h)
            self.assertTrue(all(len(row) == level.w for row in level.tiles))
            self.assertTrue(level.explored)

    def test_start_and_stairs_are_walkable(self):
        for floor, level in self.levels.items():
            level.open_exit_wall()          # floor 26: sealed until the boss dies
            sx = int(level.start[0] // TILE)
            sy = int(level.start[1] // TILE)
            gx = int(level.stairs[0] // TILE)
            gy = int(level.stairs[1] // TILE)
            self.assertIn(level.tile(sx, sy), WALKABLE, f"floor {floor} start")
            self.assertIn(level.tile(gx, gy), WALKABLE, f"floor {floor} stairs")
            self.assertTrue(reachable(level, level.start, level.stairs),
                            f"floor {floor} stairs unreachable")

    def test_boss_floors(self):
        for floor, key in BOSS_FLOORS.items():
            level = self.levels[floor]
            if floor == 15:
                # Deferred spawn: DM-300 is not instantiated until a blue
                # crystal enters the hero's FOV/LOS.
                self.assertIsNone(level.boss)
                self.assertEqual(level.deferred_boss_key, "dm300")
            else:
                self.assertIsNotNone(level.boss, f"missing boss on {floor}")
                self.assertEqual(level.boss.boss_key, key)
            self.assertTrue(level.exit_locked)
            if floor != 26:
                extras = [entity for entity in level.entities
                          if getattr(entity, "team", "") == "enemy"
                          and entity is not level.boss
                          and not getattr(entity, "is_crystal", False)]
                self.assertEqual(extras, [],
                                 f"ordinary enemies on boss floor {floor}")
                if floor == 15:
                    # Exactly four blue corner crystals guard DM-300.
                    crystals = [e for e in level.entities
                                if getattr(e, "is_crystal", False)]
                    self.assertEqual(len(crystals), 4)
        for floor in range(1, 27):
            if floor not in BOSS_FLOORS:
                self.assertIsNone(self.levels[floor].boss)

    def test_rooms_doors_and_population(self):
        for floor, level in self.levels.items():
            self.assertGreaterEqual(len(level.rooms), 4)
            self.assertGreater(len(level.entities), 0, f"no monsters on {floor}")
            self.assertTrue(level.torches, f"no torches on {floor}")

    def test_water_on_sewer_boss_floor(self):
        level = self.levels[5]
        from game.core.world import WATER
        water_tiles = sum(row.count(WATER) for row in level.tiles)
        self.assertGreater(water_tiles, 0)

    def test_traps_exist(self):
        total = sum(len(level.traps) for level in self.levels.values())
        self.assertGreater(total, 20)

    def test_loot_exists(self):
        total = sum(len(level.items) for level in self.levels.values())
        self.assertGreater(total, 20)

    def test_determinism(self):
        again = DungeonGenerator(seed=4242).generate(5)
        self.assertEqual(self.levels[5].tiles, again.tiles)
        # Goo's floor is another one for every seed, like the ordinary ones;
        # the other boss floors follow one fixed layout.
        other = DungeonGenerator(seed=99).generate(5)
        self.assertNotEqual(self.levels[5].tiles, other.tiles)
        self.assertEqual(DungeonGenerator(seed=4242).generate(20).tiles,
                         DungeonGenerator(seed=99).generate(20).tiles)
        self.assertNotEqual(DungeonGenerator(seed=4242).generate(4).tiles,
                            DungeonGenerator(seed=99).generate(4).tiles)


if __name__ == "__main__":
    unittest.main()
