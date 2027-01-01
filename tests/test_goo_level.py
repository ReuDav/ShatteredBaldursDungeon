"""Floor 5: another map for every seed, and how Goo fights on it."""

import math
import os
import unittest

os.environ["SDL_VIDEODRIVER"] = os.environ["SDL_AUDIODRIVER"] = "dummy"

from game.config import TILE
from game.core import goo_level, skull_key
from game.core import tengu_fight as T
from game.core.combat_engine import CombatEngine
from game.core.combat_log import CombatLog
from game.core.dungeon_generator import DungeonGenerator
from game.core.pathfinding import find_path
from game.core.player import Player
from game.core.save_txt import _decode_floor_state, _encode_floor_state
from game.core.world import DOOR, WALL, WATER
from game.data.items import weapon_cuts


def start(seed=3, cls="harcos"):
    level = DungeonGenerator(seed).generate(5)
    player = Player(*level.start, cls)
    player.max_hp = player.hp = 9000
    level.entities.append(player)
    engine = CombatEngine(level, player, CombatLog(), seed=seed)
    return level, player, engine, level.boss


def put(level, player, tile):
    player.x, player.y = (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE
    level.update_fov(player.x, player.y, force=True)


def run(engine, seconds, until=lambda: False):
    for _ in range(int(round(seconds / 0.05))):
        engine.update(0.05)
        if until():
            return True
    return False


def hall_door(level):
    """A door of the hall and the first tile behind it."""
    hall = level.arena_room
    for ty in range(hall.y - 1, hall.y + hall.h + 1):
        for tx in range(hall.x - 1, hall.x + hall.w + 1):
            if level.tile(tx, ty) == DOOR and not hall.contains(tx, ty):
                ox = (tx >= hall.x + hall.w) - (tx < hall.x)
                oy = (ty >= hall.y + hall.h) - (ty < hall.y)
                return (tx, ty), (tx + ox, ty + oy), (tx - ox, ty - oy)
    raise AssertionError("the hall has no door")


class TestMap(unittest.TestCase):
    def test_every_seed_has_its_own(self):
        maps = [goo_level.build(seed) for seed in range(60)]
        self.assertNotIn(None, maps)
        self.assertEqual(len({spec.rows for spec in maps}), 60)
        self.assertEqual({spec.reference.split()[0] for spec in maps}, set(goo_level.HALLS))
        self.assertEqual(goo_level.build(7).rows, maps[7].rows)

    def test_the_way_down_leads_through_goos_hall(self):
        for seed in range(25):
            level = DungeonGenerator(seed).generate(5)
            hall, hero = level.arena_room, level.start
            gate = skull_key.before_gate(level)
            self.assertTrue(find_path(level, *hero, *gate, 11), seed)
            tx, ty = skull_key.gate_tile(level)
            self.assertEqual([level.tile(tx + ox, ty + oy) for ox, oy in ((-1, 0), (1, 0), (0, -1))], [WALL] * 3)
            self.assertTrue(level.is_water(level.boss.x, level.boss.y))
            self.assertTrue(level.can_stand(level.boss.x, level.boss.y, level.boss.radius))
            self.assertTrue(hall.contains(int(level.boss.x // TILE), int(level.boss.y // TILE)))
            self.assertFalse(hall.contains(int(hero[0] // TILE), int(hero[1] // TILE)))
            for y in range(hall.y, hall.y + hall.h):
                for x in range(hall.x, hall.x + hall.w):
                    level.tiles[y][x] = WALL
            level.topology_version += 1
            self.assertFalse(find_path(level, *hero, *gate, 11), seed)

    def test_an_old_game_keeps_its_old_map(self):
        from game.core.save_txt import apply_save, parse_save, serialize_game
        from game.game import Game
        game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=5)
        game.generator.old_goo_map = True               # as 1.13.0 had it
        game.load_floor(5)
        rows = [list(row) for row in game.level.tiles]
        text = serialize_game(game)
        self.assertNotIn("GOO_MAP", text)
        apply_save(game, parse_save(text))
        self.assertEqual(game.level.tiles, rows)
        game.start_new_game("harcos", seed=5)
        game.load_floor(5)
        rows = [list(row) for row in game.level.tiles]
        text = serialize_game(game)
        self.assertIn("GOO_MAP=2", text)
        apply_save(game, parse_save(text))
        self.assertEqual(game.level.tiles, rows)


class TestFight(unittest.TestCase):
    def test_no_corner_of_the_hall_is_safe(self):
        kinds = {}
        for seed in range(60):
            kinds.setdefault(goo_level.build(seed).reference.split()[0], []).append(seed)
        for seed in (seed for seeds in kinds.values() for seed in seeds[:3]):
            level = DungeonGenerator(seed).generate(5)
            goo, hall = level.boss, level.arena_room

            def middle(tile):
                return (tile[0] + 0.5) * TILE, (tile[1] + 0.5) * TILE
            first = int(goo.x // TILE), int(goo.y // TILE)
            places, queue = {first}, [first]
            while queue:
                x, y = queue.pop()
                for near in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if near not in places and level.can_stand(*middle(near), goo.radius):
                        places.add(near)
                        queue.append(near)
            for x in range(hall.x, hall.x + hall.w):
                for y in range(hall.y, hall.y + hall.h):
                    if level.can_stand(*middle((x, y)), 11):
                        self.assertTrue(any(math.dist(spot, (x, y)) <= goo.attack.reach + 0.3
                                            and level.has_los(middle(spot), middle((x, y))) for spot in places),
                                        (seed, goo_level.build(seed).reference, x - hall.x, y - hall.y))

    def test_it_reaches_the_hero_everywhere_in_its_hall(self):
        kinds = {}
        for seed in range(40):
            kinds.setdefault(goo_level.build(seed).reference.split()[0], seed)
        self.assertEqual(len(kinds), 4)
        for kind, seed in kinds.items():
            level, player, engine, goo = start(seed)
            hall = level.arena_room
            for corner in ((0, 0), (1, 1)):
                spots = [(x, y) for x in range(hall.x, hall.x + hall.w) for y in range(hall.y, hall.y + hall.h)
                         if level.can_stand((x + 0.5) * TILE, (y + 0.5) * TILE, 11)]
                goal = hall.x + corner[0] * hall.w, hall.y + corner[1] * hall.h
                put(level, player, min(spots, key=lambda s: math.dist(s, goal)))
                goo.alerted = goo.aggro = goo.provoked = True
                self.assertTrue(run(engine, 25.0, lambda: goo.distance_tiles(player) <= goo.attack.reach + 0.4),
                                (kind, corner))

    def test_behind_a_door_it_heals_twice_as_fast_in_the_water(self):
        level, player, engine, goo = start()
        _door, outside, inside = hall_door(level)
        put(level, player, inside)
        run(engine, 0.5)
        goo.alerted = True
        dry = next((x, y) for x in range(level.arena_room.x, level.arena_room.x + level.arena_room.w)
                   for y in range(level.arena_room.y, level.arena_room.y + level.arena_room.h)
                   if level.tile(x, y) != WATER and level.can_stand((x + 0.5) * TILE, (y + 0.5) * TILE, goo.radius))
        goo.x, goo.y, goo.hp = (dry[0] + 0.5) * TILE, (dry[1] + 0.5) * TILE, 60
        far = outside[0] + 2 * (outside[0] - inside[0]), outside[1] + 2 * (outside[1] - inside[1])
        player.x, player.y = (far[0] + 0.5) * TILE, (far[1] + 0.5) * TILE
        self.assertTrue(run(engine, 15.0, lambda: level.is_water(goo.x, goo.y)))
        self.assertTrue(goo.alone)
        hp = goo.hp
        run(engine, 5.0)
        self.assertAlmostEqual(goo.hp - hp, 10, delta=2)
        put(level, player, inside)                      # he is back: the hunt goes on
        run(engine, 0.1)
        self.assertFalse(goo.alone or goo.no_ai)

    def test_below_fifty_it_is_tough_and_fast(self):
        level, player, engine, goo = start()
        pause = goo.attack.cooldown
        for hp, dealt, ac, pace in ((60, 10, 4, 1.0), (49, 8, 2, 1.33)):
            goo.hp = hp
            goo.update_boss(0.01, engine)
            self.assertEqual(goo.ac, ac)
            self.assertAlmostEqual(goo.attack.cooldown, pause / pace)
            before = goo.hp
            engine.apply_damage(goo, 10, "physical", player)
            self.assertEqual(before - goo.hp, dealt)

    def test_only_edges_bite(self):
        goo = start()[3]
        for key in ("katana+2", "dagger", "battle_axe", "war_scythe", "throwing_knife", "sickle"):
            self.assertTrue(weapon_cuts(key), key)
            self.assertEqual(goo.weapon_share(key), 1.0)
        for key in ("mace", "spear", "rapier", "longbow", "shuriken", "", None):
            self.assertFalse(weapon_cuts(key), key)
            self.assertEqual(goo.weapon_share(key), 0.8)

    def test_thrown_weapons_stay_in_it_until_the_end(self):
        level, player, engine, goo = start()
        player.add_item("throwing_knife", 3)
        put(level, player, hall_door(level)[2])
        goo.evade_multiplier = 1.0
        player.x, player.y = goo.x + 3 * TILE, goo.y
        for _ in range(3):
            player.attack_cooldown, player.pending = 0.0, None
            player.facing = (-1.0, 0.0)
            goo.no_ai, goo.hp = True, 100
            self.assertTrue(engine.throw_weapon("throwing_knife", (goo.x, goo.y)))
            run(engine, 0.6)
        stuck = list(goo.lodged)
        self.assertGreaterEqual(len(stuck), 2)
        self.assertEqual([item for item in level.items if item.key in stuck], [])
        state = _decode_floor_state(_encode_floor_state(level.snapshot_state())[12:])
        fresh = DungeonGenerator(3).generate(5)
        fresh.apply_state(state)
        self.assertEqual(fresh.boss.lodged, stuck)
        goo.hp = 1
        engine.apply_damage(goo, 50, "physical", player)
        keys = [item.key for item in level.items]
        self.assertEqual(sorted(keys), sorted([*stuck, skull_key.KEY]))
        level.sanitize_boss_floor()
        self.assertEqual(len(level.items), len(keys))

    def test_a_miss_lies_on_the_floor_of_a_boss_hall(self):
        level, player, engine, goo = start()
        goo.x = goo.y = 3 * TILE
        player.add_item("throwing_knife", 1)
        player.x, player.y = level.start
        player.facing = (1.0, 0.0)
        engine.throw_weapon("throwing_knife", (player.x + TILE, player.y))
        run(engine, 1.0)
        self.assertEqual([item.key for item in level.items if item.key != skull_key.KEY], ["throwing_knife"])


class TestStuckInTheDoor(unittest.TestCase):
    """1.13.0: Tengu's door fell shut on the hero, who could not move any more."""

    def setUp(self):
        from game.game import Game
        self.game = game = Game(seed=5)
        self.addCleanup(game.audio.shutdown)
        game.start_new_game("harcos", seed=5)
        game.load_floor(10)
        game.transition = game.popup = None
        game.player.max_hp = game.player.hp = 9000

    def test_he_walks_in_and_can_go_on(self):
        game, level, hero = self.game, self.game.level, self.game.player
        skull_key.clear(level)
        hero.add_item(skull_key.KEY)
        put(level, hero, (10, 21))
        for _ in range(120):
            hero.move(level, 0.0, 1.0, 1 / 60)
            game.engine.update(1 / 60)
            if level.tengu_fight.state == "cell":
                break
        self.assertEqual(level.tengu_fight.state, "cell")
        self.assertTrue(level.can_stand(hero.x, hero.y, hero.radius))
        y = hero.y
        for _ in range(20):
            hero.move(level, 0.0, 1.0, 1 / 60)
        self.assertGreater(hero.y, y + 10)

    def test_a_stuck_save_frees_itself_and_the_log_stays_quiet(self):
        game, level, hero = self.game, self.game.level, self.game.player
        put(level, hero, (10, 25))
        game.engine.update(0.05)
        self.assertIn(T.CELL_DOOR, level.locked_doors)
        hero.x, hero.y = 10.5 * TILE, 24 * TILE + 2         # half in the door
        self.assertFalse(level.can_stand(hero.x, hero.y, hero.radius))
        game._set_path(T.middle((10, 27)))
        before = len(game.log.entries)
        for _ in range(30):
            game._move_player(1 / 60)
        self.assertTrue(level.can_stand(hero.x, hero.y, hero.radius))
        self.assertGreater(hero.y, 24.5 * TILE)
        told = [entry for entry in list(game.log.entries)[before:] if "Úticél" in str(getattr(entry, "text", entry))]
        self.assertEqual(told, [])

    def test_a_blocked_walk_gives_up(self):
        game = self.game
        plans = []
        real = game._set_path
        game._set_path = lambda *a, **k: (plans.append(1), real(*a, **k))
        game._free_from_masonry = lambda: None
        game.player.move = lambda *_a, **_k: False
        game._set_path(T.middle((10, 20)))
        for _ in range(60):
            game._move_player(1 / 60)
        self.assertLessEqual(len(plans), 6)
        self.assertEqual(game.path, [])


if __name__ == "__main__":
    unittest.main()
