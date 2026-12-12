"""Focused checks for the three strict dressing rules.

1. Every door is a single leaf in a one-tile gap; two leaves never touch.
2. A torch tile carries no other decoration (prop, trap, loot, plant, carpet).
3. The merchant chamber is walled on every side with exactly one one-tile door.

The checks run on ten different seeds, over floors from every region and a
merchant floor, so a lucky layout cannot hide a broken rule.
"""

import os
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.init()

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.world import DOOR, FLOOR, SOLID, WALL, WALKABLE  # noqa: E402

SEEDS = (1, 2, 3, 13, 77, 991, 1234, 2024, 4242, 508850)
FLOORS = (1, 6, 10, 11, 15, 16, 20, 21, 25, 26)
SHOP_FLOORS = (6, 11, 16, 21)


def levels(floors):
    """One fresh generator per seed, shared across its floors."""
    cache = {}
    for seed in SEEDS:
        generator = DungeonGenerator(seed=seed)
        for floor in floors:
            cache[(seed, floor)] = generator.generate(floor)
    return cache


class TestDoors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = levels(FLOORS)

    def test_no_double_wing_and_every_door_is_a_one_tile_pinch(self):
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
                            self.assertNotEqual(
                                level.tile(tx + ox, ty + oy), DOOR,
                                "two door leaves share an edge")


class TestTorchExclusivity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = levels(FLOORS)

    @staticmethod
    def decorations(level):
        """Every non-torch decoration as a set of (tile, name) pairs."""
        found = set()
        for tx, ty in level.statues:
            found.add(((tx, ty), "statue"))
        for tx, ty in level.pylons:
            found.add(((tx, ty), "pylon"))
        for tx, ty in level.skull_pillars:
            found.add(((tx, ty), "skull_pillar"))
        for shelf in level.bookshelves:
            found.add(((shelf.tx, shelf.ty), "bookshelf"))
        for tx, ty, _kind, _scale in level.barricades:
            found.add(((tx, ty), "barricade"))
        for tx, ty, _count in level.mushroom_blocks:
            found.add(((tx, ty), "mushroom"))
        for tile in level.carpets:
            found.add((tile, "carpet"))
        for plant in level.vegetation:
            found.add(((plant.tx, plant.ty), "plant"))
        for trap in level.traps:
            found.add(((int(trap.x // TILE), int(trap.y // TILE)), "trap"))
        for obj in level.chests + level.bone_piles:
            found.add(((int(obj.x // TILE), int(obj.y // TILE)), "loot"))
        for item in level.items:
            found.add(((int(item.x // TILE), int(item.y // TILE)), "item"))
        return found

    def test_a_torch_tile_carries_no_other_decoration(self):
        for (seed, floor), level in self.levels.items():
            decorated = self.decorations(level)
            for tile in level.torch_tiles:
                with self.subTest(seed=seed, floor=floor, tile=tile):
                    self.assertEqual(level.prop_grid.get(tile), "TORCH")
                    sharing = sorted(name for spot, name in decorated
                                     if spot == tile)
                    self.assertEqual(sharing, [],
                                     f"decoration on a torch tile: {sharing}")
                    self.assertNotEqual(level.tile(*tile), DOOR,
                                        "a door cannot sit on a torch tile")

    def test_legend_never_hides_a_second_prop_under_a_torch(self):
        for (seed, floor), level in self.levels.items():
            for tile in level.torch_tiles:
                with self.subTest(seed=seed, floor=floor, tile=tile):
                    self.assertEqual(
                        [name for spot, name in level.prop_grid.items()
                         if spot == tile], ["TORCH"])


class TestShopRoomDoor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.levels = levels(SHOP_FLOORS)

    def test_exactly_one_one_tile_door_and_walls_everywhere_else(self):
        for (seed, floor), level in self.levels.items():
            room = level.shop_room
            with self.subTest(seed=seed, floor=floor):
                self.assertIsNotNone(room)
                ring = []
                for tx in range(room.x - 1, room.x + room.w + 1):
                    ring.append((tx, room.y - 1))
                    ring.append((tx, room.y + room.h))
                for ty in range(room.y, room.y + room.h):
                    ring.append((room.x - 1, ty))
                    ring.append((room.x + room.w, ty))
                mouths = [(tx, ty) for tx, ty in ring
                          if level.in_bounds(tx, ty)
                          and level.tile(tx, ty) in WALKABLE
                          and any(room.contains(tx + ox, ty + oy)
                                  for ox, oy in ((1, 0), (-1, 0),
                                                 (0, 1), (0, -1)))]
                doors = [tile for tile in mouths if level.tile(*tile) == DOOR]
                self.assertEqual(len(mouths), 1,
                                 f"the chamber has {len(mouths)} openings: {mouths}")
                self.assertEqual(len(doors), 1,
                                 f"the chamber has {len(doors)} doors: {doors}")
                # Every other ring tile that touches the chamber is solid
                # masonry, never an open arch.  Corner tiles sit diagonally
                # outside the wall and are not part of the enclosure.
                for tx, ty in ring:
                    if (tx, ty) in mouths or not level.in_bounds(tx, ty):
                        continue
                    if not any(room.contains(tx + ox, ty + oy)
                               for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                        continue
                    self.assertEqual(level.tile(tx, ty), WALL,
                                     f"ring tile {(tx, ty)} is not a WALL")


if __name__ == "__main__":
    unittest.main()
