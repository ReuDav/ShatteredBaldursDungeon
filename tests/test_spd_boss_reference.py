"""SPD 3.3.8 boss-floor reference layouts and the solo-miniboss rule."""

from __future__ import annotations

import unittest

from game.bosses.goo import Goo
from game.core.dungeon_generator import DungeonGenerator
from game.core.world import (CHASM, DOOR, FLOOR, PILLAR, STAIRS, STATUE, WALL,
                             WATER)
from game.data.spd_boss_layouts import BOSS_LAYOUTS


def _tile_category(value: int) -> str:
    if value in (WALL, CHASM):
        return "W"
    if value == WATER:
        return "A"
    if value == DOOR:
        return "D"
    if value in (PILLAR, STATUE):
        return "P"
    return "F"


def _ref_category(char: str) -> str:
    if char in "WCB":
        return "W"
    if char == "A":
        return "A"
    if char == "D":
        return "D"
    if char in "PT":
        return "P"
    return "F"


class TestSPDBossReference(unittest.TestCase):
    def test_100_seed_layouts_match_the_reference_masks(self):
        for seed in range(1, 101):
            generator = DungeonGenerator(seed)
            for floor, spec in BOSS_LAYOUTS.items():
                level = generator.generate(floor)
                with self.subTest(seed=seed, floor=floor):
                    self.assertEqual((level.w, level.h),
                                     (spec.width, spec.height))
                    def tile_ok(x: int, y: int) -> bool:
                        actual = _tile_category(level.tile(x, y))
                        expected = _ref_category(spec.rows[y][x])
                        if actual == expected:
                            return True
                        # DM-300's reference arena seeds water blocks, gold ore
                        # and exposed wires on valid floor cells per run; a
                        # water tile is therefore allowed where the fixed mask
                        # has plain floor.
                        if (spec.boss_key == "dm300" and expected == "F"
                                and actual == "A"):
                            return True
                        # Floor 25 (depth_25 HallsBossLevel) is a normal Demon
                        # Halls floor: seeded water pools replace plain floor
                        # cells per seed, so water on a floor cell is allowed.
                        if (spec.boss_key == "halls" and expected == "F"
                                and actual == "A"):
                            return True
                        return False

                    matched = sum(
                        1 for y in range(spec.height)
                        for x in range(spec.width)
                        if tile_ok(x, y))
                    ratio = matched / (spec.width * spec.height)
                    self.assertGreaterEqual(ratio, 0.98)

    def test_only_the_boss_is_present_on_each_miniboss_floor(self):
        for seed in (1, 77, 4242):
            generator = DungeonGenerator(seed)
            for floor in (5, 10, 15, 20):
                level = generator.generate(floor)
                with self.subTest(seed=seed, floor=floor):
                    enemies = [entity for entity in level.entities
                               if getattr(entity, "team", "") == "enemy"]
                    crystals = [e for e in enemies if getattr(e, "is_crystal", False)]
                    if floor == 15:
                        # Deferred spawn: DM-300 is absent until a crystal is
                        # seen; only the four blue corner crystals exist now.
                        self.assertIsNone(level.boss)
                        self.assertEqual(level.deferred_boss_key, "dm300")
                        self.assertEqual(len(crystals), 4)
                        self.assertEqual(
                            [e for e in enemies if e not in crystals], [])
                    else:
                        self.assertIsNotNone(level.boss)
                        self.assertEqual(enemies, [level.boss])
                    if floor in (5, 15, 20):
                        self.assertEqual(level.traps, [],
                                         f"zero-trap rule on floor {floor}")
                    self.assertFalse(any(CHASM in row for row in level.tiles))
                    self.assertTrue(level.exit_locked)
                    self.assertTrue(generator._connected(
                        level, level.start, level.stairs))
                    self.assertEqual(level.scaled_spawn_budget(5), 5)
            # Floor 25 no longer carries a boss: it is a normal Halls floor.
            level25 = generator.generate(25)
            self.assertIsNone(level25.boss)
            self.assertFalse(level25.exit_locked)
            self.assertFalse(level25.boss_floor)
            self.assertTrue(generator._connected(
                level25, level25.start, level25.stairs))

    def test_goo_anchor_uses_surface_plus_clearance(self):
        goo = Goo(100, 100)
        self.assertEqual(goo.body_sink, 0.0)
        self.assertGreater(goo.base_clearance, 0.0)
        self.assertGreaterEqual(goo.ground_anchor_z(), goo.base_clearance)
        level = DungeonGenerator(4242).generate(5)
        goo.x, goo.y = level.boss.x, level.boss.y
        self.assertTrue(level.is_water(goo.x, goo.y))
        self.assertGreaterEqual(goo.ground_anchor_z(level),
                                goo.base_clearance)


if __name__ == "__main__":
    unittest.main()
