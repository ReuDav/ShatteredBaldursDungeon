"""Focused checks for the three strict dressing rules.

1. Every door is a single leaf in a one-tile gap; two leaves never touch.
2. A torch tile carries no other decoration (prop, trap, loot, plant, carpet).
3. The merchant chamber is walled on every side with exactly one one-tile door.

The checks run on ten different seeds, over floors from every region and a
merchant floor, so a lucky layout cannot hide a broken rule.
"""

import os
import random
import sys
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.init()

from game.config import TILE  # noqa: E402
from game.core.dice_and_rules import Dice  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.world import (  # noqa: E402
    BonePile, CHASM, DOOR, FLOOR, LAVA, PILLAR, RUBBLE, SLUDGE, SOLID, STATUE,
    Trap, WALKABLE, WATER, WALL,
)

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


class TestLayoutSafetyRules(unittest.TestCase):
    """Focused checks for the new layout, decor and collision rules.

    1. Traps never sit on water, lava or a chasm tile.
    2. A room holds at most one bone pile.
    3. No decoration sits on a door or its entry/exit tile.
    4. Solid floor props block movement and sight like walls.
    """

    @classmethod
    def setUpClass(cls):
        cls.levels = levels(FLOORS)

    @staticmethod
    def _decor_tiles(level):
        found = {}
        for tx, ty in level.solid_props:
            found[(tx, ty)] = "solid_prop"
        for tx, ty, *_rest in level.barricades:
            found.setdefault((tx, ty), "barricade")
        for tx, ty, *_rest in level.decor_props:
            found.setdefault((tx, ty), "decor_prop")
        for tx, ty in level.pylons:
            found.setdefault((tx, ty), "pylon")
        for tx, ty in level.skull_pillars:
            found.setdefault((tx, ty), "skull_pillar")
        for tx, ty in level.altars:
            found.setdefault((tx, ty), "altar")
        for tx, ty in level.statues:
            found.setdefault((tx, ty), "statue")
        for plant in level.vegetation:
            found.setdefault((plant.tx, plant.ty), "plant")
        for tx, ty, _count in level.mushroom_blocks:
            found.setdefault((tx, ty), "mushroom")
        if level.throne is not None:
            found.setdefault(level.throne, "throne")
        return found

    @staticmethod
    def _door_tiles(level):
        protected = set()
        for ty in range(level.h):
            for tx in range(level.w):
                if level.tile(tx, ty) != DOOR:
                    continue
                protected.add((tx, ty))
                up_down = (level.tile(tx, ty - 1) in SOLID
                           and level.tile(tx, ty + 1) in SOLID)
                left_right = (level.tile(tx - 1, ty) in SOLID
                              and level.tile(tx + 1, ty) in SOLID)
                if up_down and not left_right:
                    entries = ((tx - 1, ty), (tx + 1, ty))
                elif left_right and not up_down:
                    entries = ((tx, ty - 1), (tx, ty + 1))
                else:
                    entries = tuple(
                        (tx + ox, ty + oy)
                        for ox, oy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if level.tile(tx + ox, ty + oy) not in SOLID)
                for spot in entries:
                    if level.in_bounds(*spot):
                        protected.add(spot)
        return protected

    def test_traps_never_on_fluid_tiles(self):
        for (seed, floor), level in self.levels.items():
            for trap in level.traps:
                tx, ty = int(trap.x // TILE), int(trap.y // TILE)
                with self.subTest(seed=seed, floor=floor, trap=trap.key,
                                  tile=(tx, ty)):
                    self.assertNotIn(level.tile(tx, ty),
                                     (WATER, LAVA, CHASM))

        fluid_types = {}
        for (seed, floor), level in self.levels.items():
            for ty in range(level.h):
                for tx in range(level.w):
                    tile = level.tile(tx, ty)
                    if tile in (WATER, LAVA, CHASM) and tile not in fluid_types:
                        fluid_types[tile] = (seed, floor, level, tx, ty)
            if len(fluid_types) == 3:
                break
        self.assertEqual(set(fluid_types), {WATER, LAVA, CHASM},
                         "test levels must contain water, lava and a chasm")
        for fluid, (seed, floor, level, tx, ty) in fluid_types.items():
            saved = list(level.traps)
            try:
                bad = Trap(x=(tx + 0.5) * TILE, y=(ty + 0.5) * TILE,
                           key="spike", name="Spike trap",
                           dice=Dice(1, 4), save_dc=10)
                floor_tile = next(
                    ((fx, fy)
                     for fy in range(1, level.h - 1)
                     for fx in range(1, level.w - 1)
                     if level.tile(fx, fy) == FLOOR
                     and (fx, fy) not in level.solid_props), None)
                self.assertIsNotNone(floor_tile)
                keep = Trap(x=(floor_tile[0] + 0.5) * TILE,
                            y=(floor_tile[1] + 0.5) * TILE,
                            key="spike", name="Spike trap",
                            dice=Dice(1, 4), save_dc=10)
                level.traps.extend([bad, keep])
                DungeonGenerator._remove_fluid_traps(level)
                with self.subTest(seed=seed, floor=floor, fluid=fluid):
                    # Fluid traps are relocated onto dry FLOOR (never left on
                    # water/lava/chasm/sludge); the mechanism is preserved.
                    self.assertIn(bad, level.traps)
                    self.assertNotIn(
                        level.tile(int(bad.x // TILE), int(bad.y // TILE)),
                        (WATER, LAVA, CHASM, SLUDGE))
                    for trap in level.traps:
                        self.assertNotIn(
                            level.tile(int(trap.x // TILE), int(trap.y // TILE)),
                            (WATER, LAVA, CHASM, SLUDGE))
                    self.assertIn(keep, level.traps)
            finally:
                level.traps[:] = saved

    def test_at_most_one_bone_pile_per_room(self):
        for (seed, floor), level in self.levels.items():
            for room in level.rooms:
                inside = [pile for pile in level.bone_piles
                          if room.contains(int(pile.x // TILE),
                                          int(pile.y // TILE))]
                with self.subTest(seed=seed, floor=floor,
                                  room=(room.x, room.y)):
                    self.assertLessEqual(len(inside), 1)

        seed, floor = next(iter(self.levels))
        level = self.levels[(seed, floor)]
        saved = list(level.bone_piles)
        try:
            room = max(level.rooms, key=lambda r: r.w * r.h)
            cx = (room.center[0] + 0.5) * TILE
            cy = (room.center[1] + 0.5) * TILE
            level.bone_piles.extend([BonePile(x=cx, y=cy),
                                     BonePile(x=cx, y=cy)])
            DungeonGenerator(level.seed)._limit_bone_piles(
                random.Random(7), level)
            for other in level.rooms:
                count = sum(1 for pile in level.bone_piles
                            if other.contains(int(pile.x // TILE),
                                              int(pile.y // TILE)))
                self.assertLessEqual(count, 1,
                                     f"room {(other.x, other.y)} kept {count} piles")
        finally:
            level.bone_piles[:] = saved

    def test_no_decoration_on_door_or_entry_tiles(self):
        for (seed, floor), level in self.levels.items():
            protected = self._door_tiles(level)
            decor = self._decor_tiles(level)
            for spot in sorted(protected):
                with self.subTest(seed=seed, floor=floor, tile=spot):
                    self.assertNotIn(spot, decor,
                                     f"{decor.get(spot)} sits on a door/entry tile")
                    self.assertNotIn(level.tile(*spot),
                                     (PILLAR, RUBBLE, STATUE),
                                     "tile decoration blocks a door entry")

    def test_solid_decor_blocks_movement_and_sight(self):
        sight_pairs = 0
        for (seed, floor), level in self.levels.items():
            for tx, ty, *_rest in level.barricades:
                self.assertIn((tx, ty), level.solid_props,
                              "barricade must be a solid prop")
            for tx, ty, *_rest in level.decor_props:
                self.assertIn((tx, ty), level.solid_props,
                              "decor prop must be a solid prop")
            # Floor 15's corner sockets carry blue Crystal entities instead
            # of static sand-coloured pylon props/colliders.
            for tx, ty in level.pylons:
                self.assertNotIn((tx, ty), level.solid_props,
                                 "crystal socket must stay walkable floor")
            for tx, ty in level.skull_pillars:
                self.assertIn((tx, ty), level.solid_props,
                              "skull pillar must be a solid prop")
            if level.throne is not None:
                # The shielded Dwarf King stands on the throne tile itself,
                # so the throne is a walkable dais, not a solid blocker.
                self.assertNotIn(level.throne, level.solid_props,
                                 "throne must stay walkable for the king")

            for tx, ty in sorted(level.solid_props):
                cx, cy = (tx + 0.5) * TILE, (ty + 0.5) * TILE
                with self.subTest(seed=seed, floor=floor, prop=(tx, ty)):
                    self.assertEqual(level.tile(tx, ty), FLOOR)
                    self.assertTrue(level.is_solid_tile(tx, ty))
                    self.assertTrue(level.is_solid_px(cx, cy))
                    self.assertFalse(level.can_stand(cx, cy, 11))
                    self.assertLess(level.ground_height(cx, cy), 0.0)
                    self.assertTrue(level.blocks_sight(tx, ty))
                    self.assertTrue(level.is_cover(tx, ty))

                for (ax, ay), (bx, by) in (((tx - 1, ty), (tx + 1, ty)),
                                           ((tx, ty - 1), (tx, ty + 1))):
                    if not (level.in_bounds(ax, ay)
                            and level.in_bounds(bx, by)):
                        continue
                    if (level.tile(ax, ay) != FLOOR
                            or level.tile(bx, by) != FLOOR):
                        continue
                    if ((ax, ay) in level.solid_props
                            or (bx, by) in level.solid_props):
                        continue
                    self.assertFalse(level.has_los(
                        ((ax + 0.5) * TILE, (ay + 0.5) * TILE),
                        ((bx + 0.5) * TILE, (by + 0.5) * TILE)),
                        "solid decor must block the sight line")
                    sight_pairs += 1
                    break
        self.assertGreater(sight_pairs, 0,
                           "no open sight-line sample found around a solid prop")


if __name__ == "__main__":
    unittest.main()
