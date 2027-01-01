"""SPD's rooms: shapes, junctions, special and secret rooms, and the budgets."""
import math
import os
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from game.config import TILE
from game.core import alchemy, room_shapes as rs
from game.core.combat_engine import CombatEngine
from game.core.dungeon_generator import (DungeonGenerator, ONE_WAY_ROOMS, SECRET_ROOM_TYPES,
                                         SPECIAL_ROOM_TYPES)
from game.core.combat_log import CombatLog
from game.core.map_profiles import (ENEMY_MULTIPLIER, LOOT_MULTIPLIER, RESPAWN_MULTIPLIER,
                                    ROOM_MULTIPLIER_RANGE, SPD_ITEMS, SPD_MOBS, SPD_ROOMS,
                                    spd_reference)
from game.core.player import Player
from game.core.save_txt import load_game_file, save_game
from game.core.world import CHASM, FLOOR, WALL
from game.data import spd_parity as parity
from game.game import Game

ORDINARY = [floor for floor in range(1, 25) if floor % 5]


def tile_of(thing):
    return int(thing.x // TILE), int(thing.y // TILE)


def reach(level):
    start = (int(level.start[0] // TILE), int(level.start[1] // TILE))
    seen, stack = {start}, [start]
    while stack:
        x, y = stack.pop()
        for tile in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if tile not in seen and level.in_bounds(*tile) and level.tile(*tile) != CHASM \
                    and not level.is_solid_tile(*tile):
                seen.add(tile)
                stack.append(tile)
    return seen


class TestPainters(unittest.TestCase):
    def test_all_34_shapes_and_5_junctions_have_a_painter(self):
        self.assertEqual(len(rs.SHAPES), 34)
        junctions = {key for table in rs.JUNCTIONS.values() for key in table}
        self.assertEqual(len(junctions), 5)
        self.assertEqual(set(rs.PAINTERS), set(rs.SHAPES) | junctions)
        self.assertEqual(set(rs.SIZES), set(rs.SHAPES))
        for table in rs.STAIR_SHAPES.values():
            self.assertLessEqual(set(table), set(rs.SHAPES))

    def test_every_doorway_joins_one_connected_room(self):
        rng = random.Random(8)
        for name in rs.PAINTERS:
            for _ in range(60):
                w, h = rs.pick_size(rng, name) if name in rs.SIZES else \
                    (rng.randint(5, 8), rng.randint(5, 8))
                rim = [(x, y) for x in range(w) for y in range(h)
                       if x in (0, w - 1) or y in (0, h - 1)]
                grid = rs.Grid(w, h, rng.sample(rim, rng.randint(1, 5)))
                rs.PAINTERS[name](grid, rng)
                rs.mend(grid)
                pockets = rs._pockets(grid)
                self.assertEqual(len(pockets), 1, (name, w, h))
                self.assertLessEqual(set(grid.mouths), pockets[0], name)

    def test_shapes_look_like_themselves(self):
        rng = random.Random(3)

        def letters(name, size=(11, 11)):
            total = Counter()
            for _ in range(20):
                grid = rs.Grid(*size, [(0, 5), (10, 4)])
                rs.PAINTERS[name](grid, rng)
                rs.mend(grid)
                total.update(letter for row in grid.cells for letter in row)
            return {key: count / sum(total.values()) for key, count in total.items()}

        self.assertGreater(letters("library_ring")["b"], 0.3)
        self.assertGreater(letters("water_bridge")["w"], 0.1)
        self.assertGreater(letters("circle_wall")["#"], 0.3)
        self.assertGreater(letters("skulls")["s"], 0.1)
        self.assertGreater(letters("striped")["g"], 0.3)
        self.assertGreater(letters("platform")["c"], 0.25)
        self.assertGreater(letters("burned")["e"], 0.4)
        self.assertGreater(letters("cave")["#"], 0.3)

    def test_regions_use_their_own_shapes_and_the_ten_common_ones(self):
        rng = random.Random(1)
        for zone, table in rs.REGION_SHAPES.items():
            seen = {rs.pick_shape(rng, zone) for _ in range(3000)}
            self.assertEqual(seen, set(table) | set(rs.COMMON_SHAPES), zone)


class TestFloors(unittest.TestCase):
    """Two seeds, all twenty ordinary floors."""

    @classmethod
    def setUpClass(cls):
        cls.levels = [(seed, floor, DungeonGenerator(seed).generate(floor))
                      for seed in (31, 32) for floor in ORDINARY]

    def test_rooms_follow_their_multipliers(self):
        low, high = ROOM_MULTIPLIER_RANGE
        self.assertEqual((low, high), (1.75 * 1.75, 2.0 * 2.0))
        for seed, floor, level in self.levels:
            base = spd_reference(SPD_ROOMS, floor)
            self.assertGreaterEqual(len(level.rooms), math.ceil(low * base), (seed, floor))
            self.assertLessEqual(len(level.rooms), high * base + 0.5, (seed, floor))

    def test_creatures_and_loot_follow_their_multipliers(self):
        mobs = [sum(e.team == "enemy" for e in level.entities) / spd_reference(SPD_MOBS, floor)
                for _s, floor, level in self.levels]
        loot = [DungeonGenerator.loot_units(level) / spd_reference(SPD_ITEMS, floor)
                for _s, floor, level in self.levels]
        self.assertAlmostEqual(sum(mobs) / len(mobs), ENEMY_MULTIPLIER, delta=0.08)
        self.assertAlmostEqual(sum(loot) / len(loot), LOOT_MULTIPLIER, delta=0.13)

    def test_everything_can_be_reached_on_foot(self):
        for seed, floor, level in self.levels:
            seen, where = reach(level), (seed, floor)
            self.assertIn((int(level.stairs[0] // TILE), int(level.stairs[1] // TILE)), seen,
                          where)
            for room in level.rooms:
                self.assertTrue(any((x, y) in seen for x in range(room.x, room.x + room.w)
                                    for y in range(room.y, room.y + room.h)),
                                (*where, room.shape))
            for thing in (*level.items, *level.chests, *level.bone_piles, *level.entities):
                # The chest across the weak floor asks for a potion of levitation.
                apart = [*level.secret_rooms, *([level.special_rooms["weak_floor"]]
                                                if "weak_floor" in level.special_rooms and thing in level.chests else [])]
                if not any(room.contains(*tile_of(thing)) for room in apart):
                    self.assertIn(tile_of(thing), seen, where)

    def test_rare_shapes_show_up(self):
        shapes = Counter(room.shape for _s, _f, level in self.levels for room in level.rooms)
        self.assertGreaterEqual(len(set(rs.SHAPES) & set(shapes)), 30)
        self.assertTrue(any(level.junctions for _s, _f, level in self.levels))

    def test_special_rooms_have_one_doorway_where_it_matters(self):
        seen = set()
        for seed, floor, level in self.levels:
            seen |= set(level.special_rooms)
            for key, room in level.special_rooms.items():
                self.assertNotIn(room, (level.start_room, level.stairs_room))
                if key in ONE_WAY_ROOMS:
                    doors = DungeonGenerator._room_passage_counts(level.tiles, [room])[0]
                    self.assertEqual(doors, 1, (seed, floor, key))
        self.assertGreaterEqual(len(seen), len(SPECIAL_ROOM_TYPES) - 2)

    def test_secret_rooms_are_sealed_until_found(self):
        kinds = set()
        for seed, floor, level in self.levels:
            seen = reach(level)
            self.assertEqual(len(level.secret_rooms), len(level.secret_doors))
            if floor == 1:
                self.assertEqual(level.secret_rooms, [])
            for room in level.secret_rooms:
                kinds.add(room.shape.removeprefix("secret_"))
                self.assertNotIn(room, level.rooms)
                self.assertFalse(any((x, y) in seen for x in range(room.x, room.x + room.w)
                                     for y in range(room.y, room.y + room.h)))
            for tx, ty in level.secret_doors:
                self.assertEqual(level.tile(tx, ty), WALL)
                level.tiles[ty][tx] = FLOOR
            opened = reach(level)
            for room in level.secret_rooms:
                self.assertTrue(any((x, y) in opened for x in range(room.x, room.x + room.w)
                                    for y in range(room.y, room.y + room.h)), (seed, floor))
            for tx, ty in level.secret_doors:
                level.tiles[ty][tx] = WALL
        self.assertLessEqual(kinds, set(SECRET_ROOM_TYPES))
        self.assertGreaterEqual(len(kinds), 6)

    def test_a_seed_rebuilds_the_same_floor(self):
        seed, floor, level = self.levels[7]
        again = DungeonGenerator(seed).generate(floor)
        self.assertEqual(level.tiles, again.tiles)
        self.assertEqual([room.shape for room in level.rooms],
                         [room.shape for room in again.rooms])
        self.assertEqual(level.secret_doors, again.secret_doors)

    def test_the_pot_still_stands_in_the_laboratory(self):
        for seed, floor, level in self.levels:
            wanted = floor == alchemy.lab_floor(seed, floor)
            self.assertEqual(len(alchemy.pots(level)), int(wanted), (seed, floor))


class TestSecretsInPlay(unittest.TestCase):
    def stage(self):
        for seed in range(20):
            level = DungeonGenerator(seed).generate(8)
            if level.secret_doors:
                break
        door = next(iter(level.secret_doors))
        spot = next((door[0] + ox, door[1] + oy) for ox, oy in
                    ((1, 0), (-1, 0), (0, 1), (0, -1))
                    if level.tile(door[0] + ox, door[1] + oy) != WALL
                    and not any(room.contains(door[0] + ox, door[1] + oy)
                                for room in level.secret_rooms))
        player = Player((spot[0] + 0.5) * TILE, (spot[1] + 0.5) * TILE, "harcos")
        level.entities[:] = [player]
        level.traps.clear()
        return level, player, CombatEngine(level, player, CombatLog(), seed=1), door

    def test_standing_near_finds_it_in_time(self):
        level, _player, engine, door = self.stage()
        for _ in range(int(120 / 0.05)):
            engine.update(0.05)
            if door not in level.secret_doors:
                break
        self.assertNotIn(door, level.secret_doors)
        self.assertEqual(level.tile(*door), FLOOR)

    def test_searching_finds_it_at_once_but_only_nearby(self):
        level, player, engine, door = self.stage()
        x, y = player.x, player.y
        player.x, player.y = level.stairs
        self.assertFalse(level.search(engine))
        player.x, player.y = x, y
        self.assertTrue(level.search(engine))
        self.assertIn(door, level.destroyed_walls)

    def test_magic_mapping_shows_it(self):
        level, player, engine, _door = self.stage()
        player.inventory["magic_mapping"] = 1
        self.assertTrue(engine.use_item("magic_mapping"))
        self.assertEqual(level.secret_doors, set())

    def test_found_doors_survive_a_save(self):
        seed = next(s for s in range(30) if DungeonGenerator(s).generate(2).secret_doors)
        game = Game(seed=seed)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=seed)
        game.load_floor(2)
        doors = sorted(game.level.secret_doors)
        game.level.open_secrets(doors[:1], game.engine)
        with tempfile.TemporaryDirectory() as folder:
            path = save_game(game, 1, Path(folder))
            other = Game(seed=1)
            self.addCleanup(other.audio.shutdown)
            load_game_file(other, path)
        self.assertEqual(other.level.tile(*doors[0]), FLOOR)
        self.assertEqual(other.level.secret_doors, set(doors[1:]))


class TestDangers(unittest.TestCase):
    def find(self, key):
        for seed in range(12):
            for floor in (2, 3, 4, 7, 8, 11):
                level = DungeonGenerator(seed).generate(floor)
                if key in level.special_rooms:
                    return level, level.special_rooms[key]
        self.fail(key)

    def test_weak_floor_is_an_open_abyss(self):
        level, room = self.find("weak_floor")
        self.assertTrue([(x, y) for x in range(room.x, room.x + room.w)
                         for y in range(room.y, room.y + room.h) if level.tile(x, y) == CHASM])

    def test_sentry_stays_put_and_shoots(self):
        level, room = self.find("sentry")
        turret = next(e for e in level.entities if e.name == "Őrszem")
        spot = (turret.x, turret.y)
        tile = next((x, y) for x in range(room.x, room.x + room.w)
                    for y in range(room.y, room.y + room.h)
                    if level.tile(x, y) == FLOOR and turret.distance_to(
                        ((x + 0.5) * TILE, (y + 0.5) * TILE)) > 2 * TILE
                    and level.has_los(spot, ((x + 0.5) * TILE, (y + 0.5) * TILE)))
        player = Player((tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE, "harcos")
        player.max_hp = player.hp = 5000
        level.entities[:] = [player, turret]
        level.traps.clear()
        engine = CombatEngine(level, player, CombatLog(), seed=1)
        for _ in range(400):
            engine.update(0.05)
        self.assertEqual((turret.x, turret.y), spot)
        self.assertLess(player.hp, 5000)

    def test_trap_run_and_pool_guard_a_chest(self):
        for key in ("trap_run", "pool"):
            level, room = self.find(key)
            self.assertTrue([c for c in level.chests if room.contains(*tile_of(c))], key)
        self.assertGreaterEqual(sum(e.template_key == "piranha" and room.contains(*tile_of(e))
                                    for e in level.entities), 1)


class TestRespawn(unittest.TestCase):
    def test_creatures_return_faster_than_in_spd(self):
        self.assertAlmostEqual(RESPAWN_MULTIPLIER, 1.5 * 1.25)
        self.assertAlmostEqual(parity.RESPAWN_COOLDOWN, parity.SPD_RESPAWN_COOLDOWN / RESPAWN_MULTIPLIER)
        level = DungeonGenerator(31).generate(2)
        player = Player(*level.start, "harcos")
        player.max_hp = player.hp = 10 ** 6
        level.entities[:] = [player]
        engine = CombatEngine(level, player, CombatLog(), seed=1)
        times = []
        for _ in range(int(110 / 0.05)):
            before = len(level.entities)
            engine.update(0.05)
            if len(level.entities) > before:
                times.append(engine.time)
        self.assertGreaterEqual(len(times), 3)
        self.assertAlmostEqual(times[0], 26.7, delta=0.5)
        self.assertAlmostEqual(times[1] - times[0], 26.7, delta=0.5)


if __name__ == "__main__":
    unittest.main()
