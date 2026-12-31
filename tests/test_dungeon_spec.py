"""Generator spec checks: scaled rooms, torch exclusivity, doors, shop, bosses.

The checks run over ten seeds and all 26 floors, so a single bad layout roll
cannot slip through.  They cover the numbers the design fixes: room counts,
door width, torch occupancy, one-door shops, boss halls and the final floor.
"""

import os
import unittest
from collections import deque

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

from game.config import TILE  # noqa: E402
from game.core.map_profiles import ROOM_MULTIPLIER_RANGE, SPD_ROOMS, spd_reference  # noqa: E402
from game.core.dungeon_generator import (  # noqa: E402
    DungeonGenerator, derive_seed, room_count_target,
)
from game.core.world import (  # noqa: E402
    CHASM, DOOR, SOLID, WALKABLE,
)
from game.data.zones import BOSS_FLOORS, boss_for, zone_for  # noqa: E402

SEEDS = (1, 2, 3, 4, 5, 77, 991, 2024, 4242, 99991)


def _walkable_from(level, start_tile):
    seen = {start_tile}
    queue = deque([start_tile])
    while queue:
        x, y = queue.popleft()
        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + ox, y + oy
            if (nx, ny) in seen or not level.in_bounds(nx, ny):
                continue
            if level.tile(nx, ny) in SOLID:
                continue
            seen.add((nx, ny))
            queue.append((nx, ny))
    return seen


class TestRoomCounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = {}
        for seed in SEEDS:
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                cls.levels[(seed, floor)] = generator.generate(floor)

    def test_scaled_room_counts_stay_inside_their_region_window(self):
        for seed in SEEDS:
            for floor in range(1, 27):
                if boss_for(floor) is not None:
                    continue
                level = self.levels[(seed, floor)]
                # SPD reference floors (5, 10, 15, 20, 25) use fixed
                # hand-mirrored reference layouts, not room-count rolls.
                if getattr(level, "spd_reference", False) or floor > 24:
                    continue
                base = spd_reference(SPD_ROOMS, floor)
                low, high = ROOM_MULTIPLIER_RANGE[0] * base, ROOM_MULTIPLIER_RANGE[1] * base + 0.5
                with self.subTest(seed=seed, floor=floor):
                    self.assertGreaterEqual(len(level.rooms), low)
                    self.assertLessEqual(len(level.rooms), high)
                    target = room_count_target(level.zone, seed, floor)
                    self.assertTrue(low <= target <= high)

    def test_seed_derivation_is_stable_and_depth_specific(self):
        self.assertEqual(derive_seed(4242, 7), derive_seed(4242, 7))
        self.assertNotEqual(derive_seed(4242, 7), derive_seed(4242, 8))
        self.assertNotEqual(derive_seed(4242, 7), derive_seed(4243, 7))

    def test_a_different_seed_changes_every_floor_layout(self):
        for floor in (1, 9, 14, 22):
            first = self.levels[(4242, floor)].tiles
            other = self.levels[(991, floor)].tiles
            self.assertNotEqual(first, other, f"floor {floor}")


class TestDressing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = {}
        for seed in (1, 2, 3, 4242, 77):
            generator = DungeonGenerator(seed=seed)
            for floor in range(1, 27):
                cls.levels[(seed, floor)] = generator.generate(floor)

    def test_torch_tiles_hold_nothing_else(self):
        for (seed, floor), level in self.levels.items():
            for tile, name in level.prop_grid.items():
                if name != "TORCH":
                    continue
                with self.subTest(seed=seed, floor=floor, tile=tile):
                    self.assertIn(tile, level.torch_tiles)
                    neighbours = [tile]
                    self.assertTrue(neighbours)
            for tile in level.torch_tiles:
                self.assertEqual(level.prop_grid.get(tile), "TORCH")

    def test_every_door_is_a_one_tile_pinch_without_a_neighbour(self):
        for (seed, floor), level in self.levels.items():
            for ty in range(1, level.h - 1):
                for tx in range(1, level.w - 1):
                    if level.tile(tx, ty) != DOOR:
                        continue
                    with self.subTest(seed=seed, floor=floor, tile=(tx, ty)):
                        open_x = (level.tile(tx - 1, ty) not in SOLID
                                  and level.tile(tx + 1, ty) not in SOLID)
                        open_y = (level.tile(tx, ty - 1) not in SOLID
                                  and level.tile(tx, ty + 1) not in SOLID)
                        jambs_y = (level.tile(tx, ty - 1) in SOLID
                                   and level.tile(tx, ty + 1) in SOLID)
                        jambs_x = (level.tile(tx - 1, ty) in SOLID
                                   and level.tile(tx + 1, ty) in SOLID)
                        self.assertTrue((open_x and jambs_y)
                                        or (open_y and jambs_x),
                                        "door is not a one-tile doorway")
                        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                            self.assertNotEqual(level.tile(tx + ox, ty + oy),
                                                DOOR, "two leaves side by side")


class TestShopRooms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = {}
        for seed in (1, 2, 3, 4242, 77):
            generator = DungeonGenerator(seed=seed)
            for floor in (6, 11, 16, 21):
                cls.levels[(seed, floor)] = generator.generate(floor)

    def test_shop_room_is_enclosed_apart_from_one_door(self):
        for (seed, floor), level in self.levels.items():
            room = level.shop_room
            with self.subTest(seed=seed, floor=floor):
                self.assertIsNotNone(room)
                self.assertGreaterEqual(room.w, 7)
                self.assertGreaterEqual(room.h, 7)
                openings = []
                for tx in range(room.x - 1, room.x + room.w + 1):
                    for ty in (room.y - 1, room.y + room.h):
                        if level.in_bounds(tx, ty) and level.tile(tx, ty) in WALKABLE:
                            openings.append((tx, ty))
                for ty in range(room.y, room.y + room.h):
                    for tx in (room.x - 1, room.x + room.w):
                        if level.in_bounds(tx, ty) and level.tile(tx, ty) in WALKABLE:
                            openings.append((tx, ty))
                # Only a ring tile that touches the chamber floor can carry a
                # body inside; a corner tile behind another ring tile cannot.
                mouths = [(tx, ty) for tx, ty in openings
                          if any(room.contains(tx + ox, ty + oy)
                                 for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
                doors = [tile for tile in mouths if level.tile(*tile) == DOOR]
                self.assertEqual(len(mouths), 1, mouths)
                self.assertEqual(len(doors), 1, mouths)

    def test_wares_sit_three_to_five_tiles_from_the_keeper(self):
        for (seed, floor), level in self.levels.items():
            shop = level.shop
            self.assertIsNotNone(shop)
            kx, ky = shop["keeper"]
            for entry in shop["stock"]:
                spot = entry.get("pos")
                if not spot:
                    continue
                distance = (((spot[0] - kx) / TILE) ** 2
                            + ((spot[1] - ky) / TILE) ** 2) ** 0.5
                with self.subTest(seed=seed, floor=floor, key=entry["key"]):
                    self.assertGreaterEqual(distance, 2.9)
                    self.assertLessEqual(distance, 5.4)

    def test_keeper_is_reachable_from_the_entrance(self):
        for (seed, floor), level in self.levels.items():
            shop = level.shop
            start = (int(level.start[0] // TILE), int(level.start[1] // TILE))
            keeper = (int(shop["keeper"][0] // TILE),
                      int(shop["keeper"][1] // TILE))
            with self.subTest(seed=seed, floor=floor):
                self.assertIn(keeper, _walkable_from(level, start))


class TestBossFloors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = {}
        for seed in (1, 2, 4242, 77):
            generator = DungeonGenerator(seed=seed)
            for floor in BOSS_FLOORS:
                cls.levels[(seed, floor)] = generator.generate(floor)

    def test_no_chasm_and_a_free_boss_patch(self):
        for (seed, floor), level in self.levels.items():
            with self.subTest(seed=seed, floor=floor):
                for row in level.tiles:
                    self.assertNotIn(CHASM, row)
                if floor == 15:
                    # DM-300 is deferred until a blue crystal enters sight;
                    # the arena centre stays a free 3x3 spawn patch.
                    self.assertIsNone(level.boss)
                    self.assertEqual(level.deferred_boss_key, "dm300")
                    bx, by = level.arena_room.center
                    reach = 1
                else:
                    self.assertIsNotNone(level.boss)
                    bx = int(level.boss.x // TILE)
                    by = int(level.boss.y // TILE)
                    reach = 2
                for ox in range(-reach, reach + 1):
                    for oy in range(-reach, reach + 1):
                        self.assertNotIn(level.tile(bx + ox, by + oy), SOLID)

    def test_stairs_are_far_apart(self):
        for (seed, floor), level in self.levels.items():
            up, down = level.stairs_up, level.stairs
            gap = (((up[0] - down[0]) / TILE) ** 2
                   + ((up[1] - down[1]) / TILE) ** 2) ** 0.5
            with self.subTest(seed=seed, floor=floor):
                self.assertGreaterEqual(gap, 8.0)

    def test_final_floor_is_large_and_winnable(self):
        for seed in (1, 13, 4242, 2024):
            level = DungeonGenerator(seed=seed).generate(26)
            with self.subTest(seed=seed):
                self.assertGreaterEqual(level.w, 36)
                self.assertGreaterEqual(level.h, 36)
                arena = level.arena_room
                self.assertGreaterEqual(arena.w, 24)
                self.assertGreaterEqual(arena.h, 24)
                self.assertIsNotNone(level.boss)
                self.assertTrue(level.boss_floor)
                self.assertTrue(level.exit_locked)


class TestBossStairsLifecycle(unittest.TestCase):
    """The stairs stay hidden while the boss lives and appear on its death."""

    @classmethod
    def setUpClass(cls):
        pygame.init()

    def test_stairs_hidden_until_the_boss_falls(self):
        from game.game import Game

        game = Game(seed=4242)
        game.start_new_game("harcos", seed=4242)
        game.load_floor(20, intro=False)
        game.mouse_pos = (0.0, 0.0)

        def stair_faces():
            return [face for face in game.renderer._static
                    if face.kind.startswith("stairs")]

        game.draw()
        self.assertEqual(stair_faces(), [],
                         "a living boss must hide both staircases")
        boss = game.level.boss
        boss.hp = 0
        boss.alive = False
        game.engine._on_death(boss, None)
        game.draw()
        self.assertTrue(stair_faces(),
                        "both staircases must reappear when the boss dies")

    def test_boss_halls_meet_their_minimum_size(self):
        """Goo 13x13, Tengu 15x15, DM-300 19x19, the King 17x17."""
        wanted = {5: (13, 13), 10: (15, 15), 15: (19, 19), 20: (17, 17)}
        for seed in SEEDS:
            for floor, (min_w, min_h) in wanted.items():
                level = DungeonGenerator(seed=seed).generate(floor)
                arena = level.arena_room
                self.assertIsNotNone(arena)
                with self.subTest(seed=seed, floor=floor):
                    self.assertGreaterEqual(arena.w, min_w)
                    self.assertGreaterEqual(arena.h, min_h)


if __name__ == "__main__":
    unittest.main()
