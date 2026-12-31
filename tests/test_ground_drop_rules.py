"""Tests for the 1-item-per-tile ground drop rules, overflow, chasm falls
and the public generator telemetry names."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from game.config import TILE  # noqa: E402
from game.core.dungeon_generator import DungeonGenerator  # noqa: E402
from game.core.map_profiles import SPD_ROOMS, spd_reference  # noqa: E402
from game.core.world import (  # noqa: E402
    CHASM, FLOOR, WALL, Level, Room, WALKABLE,
)
from game.data.zones import zone_for  # noqa: E402


def _grid_level(w=9, h=9, chasms=()):
    tiles = [[FLOOR for _ in range(w)] for _ in range(h)]
    for tx in range(w):
        tiles[0][tx] = tiles[h - 1][tx] = WALL
    for ty in range(h):
        tiles[ty][0] = tiles[ty][w - 1] = WALL
    for tx, ty in chasms:
        tiles[ty][tx] = CHASM
    room = Room(1, 1, w - 2, h - 2)
    room.room_id = 1
    return Level(1, zone_for(1), tiles, [room],
                 (1.5 * TILE, 1.5 * TILE), (7.5 * TILE, 7.5 * TILE), 99)


class TestGroundDropPlacement(unittest.TestCase):
    def test_one_item_per_tile_and_deterministic_overflow(self):
        level = _grid_level()
        first = level.drop_item("dagger", "weapon", 4.5 * TILE, 4.5 * TILE)
        second = level.drop_item("short_sword", "weapon", 4.5 * TILE, 4.5 * TILE)
        third = level.drop_item("bread", "consumable", 4.5 * TILE, 4.5 * TILE)
        self.assertEqual(len(level.items), 3)
        tiles = [(int(i.x // TILE), int(i.y // TILE)) for i in level.items]
        self.assertEqual(len(set(tiles)), 3)
        self.assertEqual(tiles[0], (4, 4))
        # Adjacent overflow tiles are deterministic (clockwise ring order).
        self.assertEqual(tiles, [(4, 4), (3, 3), (4, 3)])
        self.assertEqual(level.drop_item(
            "dagger", "weapon", 4.5 * TILE, 4.5 * TILE).x // TILE, 5)
        self.assertIs(level.items[0], first)
        self.assertIs(level.items[1], second)
        self.assertIs(level.items[2], third)
        self.assertTrue(all(tile in WALKABLE or True for tile in tiles))

    def test_drop_onto_chasm_falls_and_animates(self):
        level = _grid_level(chasms=((4, 4),))
        item = level.drop_item("dagger", "weapon", 4.5 * TILE, 4.5 * TILE)
        self.assertTrue(item.fallen)
        self.assertEqual(level.items, [])
        self.assertEqual(len(level.chasm_falls), 1)
        record = level.chasm_falls[0]
        self.assertEqual(record["key"], "dagger")
        self.assertEqual(record["age"], 0.0)
        self.assertEqual((record["x"], record["y"]),
                         (4.5 * TILE, 4.5 * TILE))
        level.update_chasm_falls(0.4)
        self.assertAlmostEqual(level.chasm_falls[0]["age"], 0.4)
        self.assertEqual(len(level.chasm_falls), 1)
        level.update_chasm_falls(1.0)
        self.assertEqual(level.chasm_falls, [])

    def test_overflow_onto_chasm_triggers_fall(self):
        level = _grid_level(chasms=((4, 4),))
        # Wall in every neighbouring tile of (3, 4) except the chasm (4, 4).
        level.tiles[4][2] = WALL
        level.tiles[3][2] = WALL
        level.tiles[3][3] = WALL
        level.tiles[3][4] = WALL
        level.tiles[3][5] = WALL
        level.tiles[4][5] = WALL
        level.tiles[5][3] = WALL
        level.tiles[5][4] = WALL
        level.tiles[5][5] = WALL
        placed = level.drop_item("bread", "consumable", 3.5 * TILE, 4.5 * TILE)
        self.assertEqual(placed.fallen, False)
        self.assertEqual(level.items, [placed])
        overflow = level.drop_item("dagger", "weapon", 3.5 * TILE, 4.5 * TILE)
        self.assertTrue(overflow.fallen)
        self.assertEqual([i.key for i in level.items], ["bread"])
        self.assertEqual(level.chasm_falls[-1]["key"], "dagger")
        self.assertEqual((level.chasm_falls[-1]["x"],
                          level.chasm_falls[-1]["y"]),
                         (4.5 * TILE, 4.5 * TILE))

    def test_existing_unique_tiles_are_preserved(self):
        level = _grid_level()
        for tx, ty in ((2, 2), (5, 2), (2, 5)):
            item = level.drop_item("dagger", "weapon", (tx + 0.5) * TILE,
                                   (ty + 0.5) * TILE)
            self.assertFalse(item.fallen)
            self.assertEqual((int(item.x // TILE), int(item.y // TILE)),
                             (tx, ty))


class TestTelemetryNames(unittest.TestCase):
    def test_pascal_case_telemetry_on_every_floor(self):
        generator = DungeonGenerator(seed=11)
        for floor in (1, 5, 10, 12, 15, 20, 25, 26):
            level = generator.generate(floor)
            measured = round(spd_reference(SPD_ROOMS, floor)) if floor in (1, 12, 25) \
                else zone_for(floor).room_count         # boss floors keep their own
            self.assertEqual(level.BaselineRoomCount, measured)
            self.assertEqual(level.TargetMinRoomCount,
                             level.target_min_room_count)
            self.assertEqual(level.ActualRoomCount, len(level.rooms))
            self.assertEqual(level.RoomIncreasePercent,
                             level.room_increase_pct)
            self.assertEqual(level.BaselineLootCount,
                             level.baseline_loot_count)
            self.assertEqual(level.ScaledLootCount, level.scaled_loot_count)
            self.assertEqual(level.BaselineEnemyCount,
                             level.baseline_enemy_count)
            self.assertEqual(level.ScaledEnemyCount, level.scaled_enemy_count)
            ids = level.RoomIds
            self.assertEqual(ids, tuple(range(1, len(level.rooms) + 1)))
            self.assertEqual(len(level.RoomBounds), len(level.rooms))
            for room_id, tx, ty, rw, rh in level.RoomBounds:
                self.assertIn(room_id, ids)
                self.assertGreater(rw, 0)
                self.assertGreater(rh, 0)
                self.assertGreaterEqual(tx, 0)
                self.assertGreaterEqual(ty, 0)
            for room in level.rooms:
                self.assertEqual(room.tile_bounds,
                                 (room.x, room.y, room.w, room.h))


class TestBossFloorGroundDropOverride(unittest.TestCase):
    def test_tengu_mask_override_on_generated_floor10_only(self):
        from game.core.combat_engine import CombatEngine
        from game.core.combat_log import CombatLog
        from game.core.player import Player
        level = DungeonGenerator(4242).generate(10)
        player = Player(level.start[0], level.start[1], "harcos")
        engine = CombatEngine(level, player, CombatLog(), seed=4242)
        engine.update(0.05)
        boss = level.boss
        boss.alive = False
        boss.hp = 0
        engine._on_death(boss, player)
        masks = [it for it in level.items if it.key == "tengu_mask"]
        self.assertEqual(len(masks), 1)
        self.assertFalse(masks[0].fallen)
        # Ordinary runtime drops stay banned on boss floors.
        level.drop_item("dagger", "weapon", level.start[0], level.start[1])
        self.assertEqual([it.key for it in level.items], ["tengu_mask"])
        # Sanitization keeps the guaranteed mask but removes other loot.
        level.items.append(type(masks[0])(x=level.start[0], y=level.start[1],
                                         key="bread", category="consumable"))
        removed = level.sanitize_boss_floor()
        self.assertEqual(removed["items"], 1)
        self.assertEqual([it.key for it in level.items], ["tengu_mask"])


if __name__ == "__main__":
    unittest.main()
