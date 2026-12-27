"""Sewer sludge block and the 1/3 corridor shortening rules."""

from __future__ import annotations

import os
import unittest
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import (  # noqa: E402
    DungeonGenerator, shorten_corridor_length,
)
from game.core.entities import Entity  # noqa: E402
from game.core.world import (  # noqa: E402
    FLOOR, OPAQUE, SLUDGE, SOLID, WALKABLE, WALL, Level, Room,
)
from game.render3d.renderer3d import SLUDGE_COLORS  # noqa: E402


def open_level(tile=FLOOR) -> Level:
    tiles = [[WALL for _ in range(11)] for _ in range(11)]
    for ty in range(1, 10):
        for tx in range(1, 10):
            tiles[ty][tx] = tile
    return Level(1, SimpleNamespace(key="sewers"), tiles, [Room(1, 1, 9, 9)],
                 (5.5 * TILE, 5.5 * TILE), (8.5 * TILE, 8.5 * TILE), 1)


class TestSludgeAndCorridor(unittest.TestCase):
    def test_corridor_length_shortens_by_one_third_floor(self):
        for length in (3, 4, 5, 6, 8, 9, 12, 20):
            expected = max(1, length - length // 3)
            self.assertEqual(shorten_corridor_length(length), expected)
        self.assertEqual(shorten_corridor_length(2), 2)
        self.assertEqual(shorten_corridor_length(1), 1)

    def test_sludge_has_four_olive_variants(self):
        self.assertGreaterEqual(len(SLUDGE_COLORS), 4)
        for red, green, blue in SLUDGE_COLORS:
            self.assertGreaterEqual(green, red - 12)
            self.assertGreater(green + red, blue * 2)

    def test_sludge_is_walkable_but_never_solid_or_opaque(self):
        self.assertIn(SLUDGE, WALKABLE)
        self.assertNotIn(SLUDGE, SOLID)
        self.assertNotIn(SLUDGE, OPAQUE)
        level = open_level(SLUDGE)
        self.assertTrue(level.can_stand(5.5 * TILE, 5.5 * TILE, 4))
        self.assertFalse(level.blocks_sight(4, 4))

    def test_sludge_does_not_slow_steps(self):
        floor_level = open_level(FLOOR)
        sludge_level = open_level(SLUDGE)
        floor_entity = Entity(5.5 * TILE, 5.5 * TILE, name="a", team="player",
                              max_hp=10, speed=2.6, radius=3)
        sludge_entity = Entity(5.5 * TILE, 5.5 * TILE, name="b", team="player",
                               max_hp=10, speed=2.6, radius=3)
        start = 5.5 * TILE
        floor_entity.move(floor_level, 1.0, 0.0, 0.1)
        sludge_entity.move(sludge_level, 1.0, 0.0, 0.1)
        floor_step = floor_entity.x - start
        sludge_step = sludge_entity.x - start
        self.assertGreater(floor_step, 0)
        self.assertAlmostEqual(sludge_step, floor_step)

    def test_sludge_reduces_vision_radius(self):
        floor_level = open_level(FLOOR)
        sludge_level = open_level(SLUDGE)
        floor_level.update_fov(5.5 * TILE, 5.5 * TILE, radius=5, force=True)
        sludge_level.update_fov(5.5 * TILE, 5.5 * TILE, radius=5, force=True)
        self.assertLess(len(sludge_level.visible), len(floor_level.visible))

    def test_sewer_sludge_only_on_ordinary_sewer_floors(self):
        generator = DungeonGenerator(7)
        for floor in range(1, 27):
            level = generator.generate(floor)
            sludge = [(tx, ty) for ty in range(level.h)
                      for tx in range(level.w)
                      if level.tile(tx, ty) == SLUDGE]
            if level.zone.key == "sewers" and not level.boss_floor:
                self.assertGreater(len(sludge), 0, f"floor {floor}")
                for tx, ty in sludge:
                    self.assertNotIn((tx, ty), level.solid_props)
                    self.assertNotIn(level.tile(tx, ty), SOLID)
            else:
                self.assertEqual(sludge, [], f"floor {floor}")


if __name__ == "__main__":
    unittest.main()
